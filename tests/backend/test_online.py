"""The online demo over HTTP: open to anyone, free to answer, and quiet about what was asked."""

import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.online import app, build_service
from backend.web import MAX_BODY, SECURITY_HEADERS, create_app

ROOT = Path(__file__).parents[2]
DEPLOY = ROOT / "deploy" / "vercel"
QUESTION = "Why did revenue drop in March?"


@pytest.fixture
def client():
    return TestClient(app, base_url="https://ask-your-kpis.example")


def ask(client, question=QUESTION, **more):
    body = {"question": question, "session_id": "one-tab"}
    return client.post("/api/ask", json=body, **more)


def test_it_answers_without_a_model_or_a_database(client):
    answer = ask(client).json()
    assert answer["facts"]["focus"] == {"period": "2026-03", "value": 863884.29}
    assert answer["hypothesis"] and answer["followup"] and answer["sql"].startswith("SELECT")
    health = client.get("/api/health").json()
    assert (health["writer"], health["db"], health["model"]) == ("rules", "ok", "ok")


def test_a_follow_up_runs_on_a_server_that_never_saw_the_question(client):
    followup = ask(client).json()["followup"]
    # The host may send the second request to another copy of the app.
    from backend.online import build_service
    from backend.web import create_app

    other = TestClient(create_app(build_service(), local_only=False))
    path = f"/api/followups/{followup['id']}/run"
    answer = other.post(path, json={"session_id": "one-tab"}).json()
    assert answer["question"] == followup["question"]
    assert answer["facts"]


@pytest.mark.parametrize("made_up", ["nonsense", "a" * 400, "..%2F..%2Fetc%2Fpasswd", "%00"])
def test_a_made_up_follow_up_is_refused(client, made_up):
    reply = client.post(f"/api/followups/{made_up}/run", json={"session_id": "one-tab"})
    assert reply.status_code in (404, 405, 410)
    assert reply.json()["message"]


@pytest.mark.parametrize("path", ["/api/health", "/api/none", "/", "/api/ask"])
def test_every_reply_carries_the_security_headers(client, path):
    headers = client.get(path).headers
    assert {name: headers[name] for name in SECURITY_HEADERS} == SECURITY_HEADERS
    if path.startswith("/api/"):
        assert headers["cache-control"] == "no-store"


def test_a_returning_visitor_gets_the_new_page_after_an_update(tmp_path):
    """The host gives every file the same old date, and the page keeps its size from one build to
    the next. So the browser kept the old page, which asks for files that are gone."""
    (tmp_path / "assets").mkdir()
    page = tmp_path / "index.html"
    client = TestClient(create_app(build_service(), tmp_path, local_only=False))

    def publish(name):
        (tmp_path / "assets" / f"{name}.js").write_text(name)
        page.write_text(name)
        for file in (page, tmp_path / "assets" / f"{name}.js"):
            os.utime(file, (1_540_000_000, 1_540_000_000))

    publish("old")
    first = client.get("/")
    assert first.headers["cache-control"] == "no-store"
    publish("new")
    seen = {
        "If-None-Match": first.headers.get("etag", '"kept"'),
        "If-Modified-Since": "Sat, 20 Oct 2018 01:46:40 GMT",
    }
    again = client.get("/", headers=seen)
    assert (again.status_code, again.text) == (200, "new")
    assert not {"etag", "last-modified"} & set(again.headers)


def test_a_very_long_body_is_turned_away_unread(client):
    assert ask(client, "x" * MAX_BODY).status_code == 413
    lines = (part for part in (b'{"question": ', b'"hi"}'))  # sent without a length
    assert client.post("/api/ask", content=lines).status_code == 413
    assert ask(client, "x" * 501).status_code == 422


@pytest.mark.parametrize("length", ["0" * 5000, "9" * 5000, "-1", "ten"])
def test_an_absurd_length_is_turned_away_with_the_apps_own_reply(client, length):
    reply = client.get("/api/health", headers={"Content-Length": length})
    assert reply.status_code == 413
    assert reply.json()["code"] == "invalid_question"
    assert reply.headers["x-frame-options"] == "DENY"


def test_other_sites_get_no_permission_to_read_replies(client):
    reply = ask(client, headers={"Origin": "https://elsewhere.example"})
    assert not [name for name in reply.headers if name.startswith("access-control")]


def test_a_question_is_never_logged(client, caplog):
    with caplog.at_level(logging.DEBUG, logger="ask_your_kpis"):
        ask(client, "Why did Zanzibar revenue drop in March?")
        ask(client, "")
    assert "Zanzibar" not in caplog.text


def test_nothing_else_is_served(client):
    for path in ("/docs", "/openapi.json", "/.env", "/backend/online.py", "/..%2f.env"):
        assert client.get(path).status_code == 404


def test_it_starts_with_only_the_packages_the_host_installs():
    """No model library, no MySQL driver, no .env reader, and none of the files build.sh drops."""
    dropped = re.findall(r"\b((?:backend|db)/\w+)\.py", (DEPLOY / "build.sh").read_text())
    assert len(dropped) == 7
    blocked = [name.replace("/", ".") for name in dropped]
    blocked += ["openai", "pymysql", "cryptography", "pydantic_settings", "dotenv", "uvicorn"]
    script = (
        f"import sys; sys.modules.update(dict.fromkeys({blocked})); import backend.online;"
        f"print(backend.online.build_service().ask({QUESTION!r}, 's').facts.focus.value)"
    )
    done = subprocess.run(  # noqa: S603 - our own interpreter and script
        [sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert done.stdout.strip() == "863884.29", done.stderr


def test_the_host_installs_the_versions_these_tests_ran_with():
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    lines = (DEPLOY / "requirements.txt").read_text().splitlines()
    for name, _, version in (line.partition("==") for line in lines if line[0] != "#"):
        assert f'name = "{name}"\nversion = "{version}"' in lock


def test_the_host_sends_the_same_security_headers():
    rules = json.loads((DEPLOY / "vercel.json").read_text())["headers"]
    assert [rule["source"] for rule in rules] == ["/(.*)"]
    assert {each["key"]: each["value"] for each in rules[0]["headers"]} == SECURITY_HEADERS
