"""A confirmation question that went unanswered must not be approved later."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("fastapi")

from friday.server import assistant_tools, friday_brain  # noqa: E402


@pytest.fixture
def approved(monkeypatch):
    """Run one "yes" turn against a pending action; returns the approval calls."""
    calls = []

    def chat_stream(_convo):
        yield "Yes what?"
        return {"content": "Yes what?"}

    monkeypatch.setattr(friday_brain, "_instant", lambda conv, said: None)
    monkeypatch.setattr(friday_brain, "_prefetch", lambda conv, said: None)
    monkeypatch.setattr(friday_brain, "_chat_stream", chat_stream)
    monkeypatch.setattr(
        friday_brain, "_approved", lambda *a: calls.append(a) or "Done."
    )
    monkeypatch.setattr(assistant_tools, "memory_facts", lambda: [])
    friday_brain._DRAFTS.clear()

    def say_yes(age: float):
        friday_brain._DRAFTS["c"] = {"kind": "pc", "ts": time.time() - age}
        list(friday_brain.reply_events("c", [{"role": "user", "content": "yes"}]))
        return calls

    return say_yes


def test_recent_question_can_be_approved(approved):
    assert approved(5)


def test_old_question_is_dropped(approved):
    assert not approved(friday_brain.PENDING_SECONDS + 1)
    assert "c" not in friday_brain._DRAFTS


def test_hud_served_by_the_server_itself_is_same_origin():
    """The HUD the server serves itself reaches its routes; foreign pages don't."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from friday.server import friday_brain

    app = FastAPI()
    app.include_router(friday_brain.friday_router)
    own = TestClient(app, base_url="http://127.0.0.1:8765")
    url = "/v1/friday/events"
    assert own.get(url, headers={"Origin": "http://127.0.0.1:8765"}).status_code == 200
    assert own.get(url, headers={"Origin": "http://evil.com"}).status_code == 403
    rebound = TestClient(app, base_url="http://evil.com:8765")  # DNS rebinding
    evil = {"Origin": "http://evil.com:8765"}
    assert rebound.get(url, headers=evil).status_code == 403
