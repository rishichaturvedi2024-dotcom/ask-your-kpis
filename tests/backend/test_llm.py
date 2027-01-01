"""The real SDK against an in-memory transport. No sockets."""

import json
import logging

import httpx2 as httpx
import openai
import pytest

from backend.contracts import HypothesisDraft
from backend.errors import AppError
from backend.llm import BadModelOutput, OpenAICompatibleClient
from backend.settings import Settings

GOOD = {"text": "West may explain it.", "confidence": "low", "followup_question": None}


def completion(content, finish="stop"):
    if not isinstance(content, str | None):
        content = json.dumps(content)
    return httpx.Response(
        200,
        json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": finish,
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
        },
    )  # fmt: skip


class Server:
    def __init__(self, reply):
        self.reply = reply
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def client(server, **settings):
    values = {"llm_model": "m:7b", "llm_base_url": "http://model.test/v1"} | settings
    return OpenAICompatibleClient(
        Settings(_env_file=None, **values),
        http_client=openai.DefaultHttpxClient(transport=httpx.MockTransport(server)),
    )


def call(server, **settings):
    return client(server, **settings).complete_json("sys", "SECRET QUESTION", HypothesisDraft, 700)


def test_a_valid_reply_is_parsed_and_the_request_is_bounded():
    server = Server(completion(GOOD))
    draft, usage = call(server)
    assert draft.text == GOOD["text"]
    assert (usage.prompt_tokens, usage.completion_tokens) == (7, 3)
    body = json.loads(server.requests[0].content)
    assert (body["model"], body["temperature"], body["max_tokens"]) == ("m:7b", 0, 700)
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["schema"] == HypothesisDraft.model_json_schema()


@pytest.mark.parametrize(
    "reply",
    [
        completion("not json"),
        completion({"text": "x"}),
        completion(GOOD | {"confidence": "high"}),
        completion(GOOD, finish="length"),
        completion(None),
        completion(""),
    ],
)
def test_bad_output_keeps_its_token_count(reply):
    with pytest.raises(BadModelOutput) as error:
        call(Server(reply))
    assert error.value.usage.prompt_tokens == 7


@pytest.mark.parametrize(
    ("reply", "code"),
    [
        (httpx.Response(404, json={"error": {"message": "model not found"}}), "not_configured"),
        (httpx.Response(401, json={}), "not_configured"),
        (httpx.Response(400, json={}), "not_configured"),
        (httpx.Response(429, json={}), "rate_limited"),
        (httpx.Response(500, json={}), "model_down"),
        (httpx.Response(503, json={}), "model_down"),
        (httpx.ConnectError("refused"), "model_down"),
        (httpx.ReadTimeout("slow"), "model_down"),
    ],
)
def test_failures_map_to_codes_without_sdk_retries(reply, code):
    server = Server(reply)
    with pytest.raises(AppError) as error:
        call(server)
    assert error.value.code == code
    assert len(server.requests) == 1


@pytest.mark.parametrize("blank", ["llm_model", "llm_base_url"])
def test_blank_settings_are_not_configured(blank):
    server = Server(completion(GOOD))
    with pytest.raises(AppError) as error:
        call(server, **{blank: " "})
    assert error.value.code == "not_configured"
    assert client(server, **{blank: ""}).status() == "not_configured"
    assert server.requests == []


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        (httpx.Response(200, json={"object": "list", "data": [{"id": "m:7b"}]}), "ok"),
        (httpx.Response(200, json={"object": "list", "data": [{"id": "other"}]}),
         "not_configured"),
        (httpx.Response(200, json={"object": "list", "data": None}), "not_configured"),
        (httpx.Response(401, json={}), "not_configured"),
        (httpx.Response(404, json={}), "ok"),
        (httpx.Response(500, json={}), "down"),
        (httpx.ConnectError("refused"), "down"),
    ],
)  # fmt: skip
def test_status(reply, status):
    assert client(Server(reply)).status() == status


def test_logs_hold_counts_and_never_content(caplog):
    with caplog.at_level(logging.DEBUG, logger="ask_your_kpis"):
        call(Server(completion(GOOD)), llm_api_key="sk-private")
        with pytest.raises(BadModelOutput):
            call(Server(completion("SECRET REPLY")))
        with pytest.raises(AppError):
            call(Server(httpx.Response(400, json={"error": {"message": "SECRET QUESTION"}})))
    own = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("ask_your_kpis"))
    assert "prompt_tokens=7 completion_tokens=3" in own
    assert "SECRET" not in own and "sk-private" not in own and "West" not in own
