"""The one door to the model."""

import logging
import time
from typing import Literal, Protocol, TypeVar

import openai
from pydantic import BaseModel, ValidationError

from backend.contracts import Usage
from backend.errors import AppError, ErrorCode, Rejected
from backend.settings import Settings

log = logging.getLogger("ask_your_kpis.llm")

T = TypeVar("T", bound=BaseModel)
ModelStatus = Literal["ok", "down", "not_configured"]

# A cold local model is first read from disk, then has to write up to 700 tokens.
CALL_TIMEOUT = openai.Timeout(180, connect=5)
STATUS_TIMEOUT = openai.Timeout(3)


class BadModelOutput(Rejected):
    """The model answered, but not with the JSON we asked for. The tokens still count."""

    def __init__(self, reason: str, usage: Usage) -> None:
        super().__init__(reason)
        self.usage = usage


class LLMClient(Protocol):
    def complete_json(
        self, system: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage]:
        """One call, no retry. Raises BadModelOutput, or AppError when there is no answer."""

    def status(self) -> ModelStatus:
        """Whether the configured model can be reached. Costs no tokens."""


class OpenAICompatibleClient:
    def __init__(self, settings: Settings, http_client: object | None = None) -> None:
        self._model = settings.llm_model.strip()
        base_url = settings.llm_base_url.strip()
        self._client: openai.OpenAI | None = None
        if self._model and base_url:
            self._client = openai.OpenAI(
                base_url=base_url,
                # Ollama ignores the key, but the SDK insists on one.
                api_key=settings.llm_api_key.get_secret_value().strip() or "none",
                max_retries=0,
                timeout=CALL_TIMEOUT,
                http_client=http_client,
            )

    def complete_json(
        self, system: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage]:
        if self._client is None:
            raise AppError("not_configured")
        started = time.monotonic()
        usage = Usage()
        outcome = "error"
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                max_tokens=max_tokens,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema.__name__,
                        "schema": schema.model_json_schema(),
                        "strict": True,
                    },
                },
            )
            if response.usage:
                usage = Usage(
                    prompt_tokens=response.usage.prompt_tokens or 0,
                    completion_tokens=response.usage.completion_tokens or 0,
                )
            result = _read(response, schema, usage)
            outcome = "ok"
            return result, usage
        except openai.OpenAIError as error:
            outcome = _code(error)
            raise AppError(outcome) from None
        except BadModelOutput:
            outcome = "bad_model_output"
            raise
        finally:
            # Never the prompt, the reply or the error text: they can hold the question.
            log.info(
                "model call schema=%s outcome=%s prompt_tokens=%d completion_tokens=%d ms=%d",
                schema.__name__,
                outcome,
                usage.prompt_tokens,
                usage.completion_tokens,
                (time.monotonic() - started) * 1000,
            )

    def status(self) -> ModelStatus:
        if self._client is None:
            return "not_configured"
        try:
            names = {model.id for model in self._client.models.list(timeout=STATUS_TIMEOUT)}
        except openai.NotFoundError:
            return "ok"  # reachable, but this provider does not list its models
        except openai.OpenAIError as error:
            return "not_configured" if _code(error) == "not_configured" else "down"
        return "ok" if names & {self._model, f"{self._model}:latest"} else "not_configured"


def _code(error: openai.OpenAIError) -> ErrorCode:
    if isinstance(error, openai.RateLimitError):
        return "rate_limited"
    if isinstance(error, openai.APIStatusError) and error.status_code < 500:
        return "not_configured"  # bad key, unknown model, or a request this model cannot take
    return "model_down"


def _read[T: BaseModel](response: object, schema: type[T], usage: Usage) -> T:
    choices = getattr(response, "choices", None)
    if not choices or not choices[0].message.content:
        raise BadModelOutput("the reply was empty", usage)
    if choices[0].finish_reason == "length":
        raise BadModelOutput("the reply was too long and was cut off; be shorter", usage)
    try:
        return schema.model_validate_json(choices[0].message.content)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, item['loc'])) or 'reply'}: {item['msg']}"
            for item in error.errors(include_url=False, include_input=False)[:3]
        )
        raise BadModelOutput(f"the JSON was not valid ({problems})", usage) from None
