"""The online demo over HTTP: open to anyone, free to answer, and quiet about what was asked."""

import logging

import pytest
from fastapi.testclient import TestClient

from backend.online import app
from backend.web import MAX_BODY, SECURITY_HEADERS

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


def test_a_very_long_body_is_turned_away_unread(client):
    assert ask(client, "x" * MAX_BODY).status_code == 413
    lines = (part for part in (b'{"question": ', b'"hi"}'))  # sent without a length
    assert client.post("/api/ask", content=lines).status_code == 413
    assert ask(client, "x" * 501).status_code == 422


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
