"""Regression coverage for Friday's shared voice and HUD planner."""

from __future__ import annotations

import csv
import sqlite3
import time
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from friday.server import assistant_tools, friday_brain, friday_safety, life_tools  # noqa: E402

URL = "/v1/friday/today"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setenv("FRIDAY_EXPORT_DIR", str(tmp_path))
    monkeypatch.setenv("FRIDAY_BRIEF_TIME", "")
    monkeypatch.delenv("GOOGLE_CALENDAR_ICS", raising=False)
    monkeypatch.setattr(assistant_tools, "_telegram", lambda _: None)
    monkeypatch.setattr(assistant_tools, "push_event", lambda *a: None)


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(friday_brain.friday_router)
    with TestClient(app, base_url="http://127.0.0.1") as http:
        yield http


def say(text):
    return friday_brain._instant("test", text)


def test_voice_and_planner_share_state(client):
    assert say("Friday, plan my day").startswith("You're clear")
    assert say("Add task rent due 2020-01-01").startswith("Added")
    assert say("add task invoice due Friday.").endswith(
        f"due {date.today() + timedelta((4 - date.today().weekday()) % 7)}."
    )
    say("log my reading yesterday")
    say("I spent 50 on coffee")
    added = client.post(
        URL, json={"action": "add", "title": "Call Ana", "due": "today"}
    )
    assert added.status_code == 200
    data = added.json()["plan"]
    assert data["spent"].endswith("50")
    assert data["habits"] == [{"name": "reading", "done": False}]
    assert len(data["tasks"]) == 3
    agenda = say("What's on my agenda today?")
    assert agenda.startswith("Overdue: task 1, rent.")
    assert "Call Ana" in agenda and "reading" in agenda
    assert say("move task 1 to tomorrow").startswith("Moved")
    assert (
        client.post(URL, json={"action": "complete", "id": 3}).json()["message"]
        == "Done: Call Ana."
    )
    assert "Call Ana" not in say("plan my day")
    assert say("reopen task 3") == "Reopened task 3."
    assert client.post(
        URL, json={"action": "move", "id": 3, "due": "tomorrow"}
    ).is_success
    assert "Call Ana" in say("show my tasks for tomorrow")
    say("complete task 1")
    assert client.post(URL, json={"action": "reopen", "id": 1}).is_success
    client.post(URL, json={"action": "habit", "title": "reading"})
    snapshot = client.get(URL)
    assert snapshot.headers["cache-control"] == "no-store"
    assert snapshot.json()["habits"][0]["done"]
    assert not any(t["done"] for t in snapshot.json()["tasks"])
    assert "finished 0 tasks" in say("how was my week?")


def test_planner_rejects_unrelated_actions_and_origins(client):
    assert client.get(URL, headers={"Host": "example.invalid"}).status_code == 403
    body = {"action": "add", "title": "test"}
    for path, data in [(URL, body), ("/v1/friday/local", {"messages": []})]:
        assert (
            client.post(
                path, headers={"Origin": "https://example.invalid"}, json=data
            ).status_code
            == 403
        )
    for invalid in [
        {"action": "send_email"},
        {"action": "complete"},
        {"action": "add", "title": " "},
        {"action": "move", "id": 1},
        {"action": "move", "id": True, "due": "today"},
    ]:
        assert client.post(URL, json=invalid).status_code == 422
    assert client.get(URL).json()["tasks"] == []


def test_local_shortcuts_never_ask_a_model_or_web_search(client, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected model or web request")

    for attr in ("_prefetch", "_chat_stream", "_local", "_chat"):
        monkeypatch.setattr(friday_brain, attr, forbidden)

    def shortcut(text):
        return client.post(
            "/v1/friday/local", json={"messages": [{"role": "user", "content": text}]}
        ).text

    assert shortcut("add task homework due today").startswith("Added")
    assert "homework" in shortcut("plan my day")
    assert shortcut("remind me to stretch in 15 minutes").startswith("Reminder set")
    assert shortcut("remind me in 1 hour to walk").endswith("walk")
    assert shortcut("remind me to read at 7 pm").startswith("Reminder set")
    assert shortcut("remind me to read at 25:45").startswith("I need")
    assert shortcut("remind me to nap every day at 13 pm").startswith("I need")
    assert "8:00 AM tomorrow" in shortcut("remind me to exercise tomorrow at 8 am")
    assert len(assistant_tools.run("list_reminders", {}, "")["reminders"]) == 4


def test_local_chat_skips_cloud_and_web(client, monkeypatch):
    monkeypatch.setattr(friday_brain, "LOCAL_URL", "http://127.0.0.1:11434")
    monkeypatch.setattr(
        friday_brain,
        "_local",
        lambda messages, local_only=False: {"content": "Local" if local_only else "?"},
    )
    body = {"messages": [{"role": "user", "content": "write a haiku"}]}
    assert client.post("/v1/friday/local", json=body).text == "Local"
    monkeypatch.setattr(friday_brain, "LOCAL_URL", "https://example.invalid")
    assert client.post("/v1/friday/local", json=body).status_code == 409


def test_snooze_after_recurring_alert_keeps_original_schedule():
    say("remind me to stretch every weekday at 7 am")
    with friday_safety.db() as con:
        con.execute("UPDATE reminders SET due=?", (time.time() - 7200,))
    assistant_tools._tick()
    with friday_safety.db() as con:
        next_due = con.execute("SELECT due FROM reminders").fetchone()[0]
    assert say("snooze for 10 minutes") == "Snoozed 'stretch' for 10 minutes."
    assert say("snooze").startswith("No reminder")
    with friday_safety.db() as con:
        rows = con.execute("SELECT due, done FROM reminders ORDER BY id").fetchall()
        assert rows[0] == (next_due, 0)
        assert 590 <= rows[1][0] - time.time() <= 600
        assert con.execute("SELECT id FROM reminder_repeats").fetchall() == [(1,)]


def test_no_blank_or_ambiguous_cancellation():
    say("remind me to pay rent in 10 minutes")
    say("remind me to pay tax in 20 minutes")

    def cancel(key, said="cancel reminder"):
        return assistant_tools.run("cancel_reminder", {"id_or_text": key}, said)

    assert cancel("1", "show reminders").startswith("Only")
    assert cancel("").startswith("Which")
    assert cancel("pay").startswith("Several")
    assert cancel("%").startswith("No matching")
    assert len(assistant_tools.run("list_reminders", {}, "")["reminders"]) == 2
    assert say("cancel reminder 2").startswith("Cancelled")
    assert say("snooze").startswith("No reminder")
    assert "pay tax" not in str(assistant_tools.run("list_reminders", {}, ""))


def test_formula_like_notes_are_text_in_csv(tmp_path):
    life_tools.run("log_expense", {"amount": 10, "note": "=1+2"}, "spent 10")
    say("export my expenses to excel")
    with (tmp_path / "expenses.csv").open(encoding="utf-8-sig") as f:
        assert list(csv.reader(f))[1][-1] == "'=1+2"


def test_only_real_meeting_hosts_and_direct_join_requests():
    assert not life_tools._MEET_LINK.search("https://pretendzoom.us/foo")
    assert life_tools._MEET_LINK.search("https://us02web.zoom.us/j/123")
    assert life_tools.run("join_meeting", {}, "show my calendar").startswith("Only")


def test_database_rolls_back_and_releases_the_file():
    with pytest.raises(RuntimeError), friday_safety.db() as con:
        con.execute("INSERT INTO memory (fact) VALUES ('unfinished')")
        raise RuntimeError("interrupted")
    with pytest.raises(sqlite3.ProgrammingError):
        con.execute("SELECT 1")
    with friday_safety.db() as con:
        assert not con.execute("SELECT * FROM memory").fetchall()


def test_empty_cloud_stream_stays_local_for_follow_up(monkeypatch):
    requests = []

    class EmptyStream:
        def __enter__(self):
            requests.append("cloud")
            return self

        def __exit__(self, *exc):
            pass

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield "data: [DONE]"

    def local(messages, tools):
        requests.append("ollama")
        if messages[-1]["role"] == "tool":
            return {"content": "You have no tasks."}
        return {
            "tool_calls": [
                {"id": "1", "function": {"name": "list_tasks", "arguments": "{}"}}
            ]
        }

    monkeypatch.setattr(friday_brain._LOOP, "stream", lambda *a, **kw: EmptyStream())
    monkeypatch.setattr(friday_brain, "_local", local)
    text, _ = friday_brain.reply(
        "test", [{"role": "user", "content": "Any work on my list?"}]
    )
    assert text == "You have no tasks."
    assert requests == ["cloud", "ollama", "ollama"]


def test_malformed_model_action_is_skipped(monkeypatch):
    def malformed(messages):
        yield from ()
        return {
            "tool_calls": [{"function": {"name": "undo_expense", "arguments": "[]"}}]
        }

    monkeypatch.setattr(friday_brain, "_chat_stream", malformed)
    say("I spent 10 on coffee")
    text, _ = friday_brain.reply(
        "test", [{"role": "user", "content": "that expense was wrong"}]
    )
    assert "skipped" in text
    assert "10" in say("how much did I spend today")
