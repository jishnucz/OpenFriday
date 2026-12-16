"""Task due dates: impossible or unstated past dates never change a saved task.

Regression for the QA finding where "Move task 1 to the 31st of February" reached
the model, which moved the task to a past date it made up.
"""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest

from friday.server import friday_brain, friday_safety, life_tools

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture(autouse=True)
def local_db(tmp_path, monkeypatch):
    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "friday.db")
    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)


@pytest.fixture
def no_model(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("a task command with a date must not reach the model")

    monkeypatch.setattr(friday_brain._LOOP, "post", forbidden)
    monkeypatch.setattr(friday_brain._LOOP, "stream", forbidden)


def due(tid: int = 1) -> str | None:
    with life_tools._db() as con:
        return con.execute("SELECT due FROM tasks WHERE id=?", (tid,)).fetchone()[0]


def say(text: str) -> str | None:
    return friday_brain._instant("t", text)


def test_february_31_is_rejected_by_the_direct_command(no_model):
    assert say("Add task QA submit report due tomorrow").startswith("Added task 1")
    before = due()
    for text in (
        "Move task 1 to the 31st of February",
        "move task 1 to February 31st.",
        "Reschedule task 1 to 31 Feb",
    ):
        reply = say(text)
        assert reply == "February 31 isn't a real date. Task 1 is unchanged.", text
        assert due() == before


def test_unreadable_date_is_rejected_without_the_model(no_model):
    say("Add task QA submit report due tomorrow")
    reply = say("Move task 1 to blursday")
    assert reply.startswith("I couldn't read “blursday” as a date.")
    assert reply.endswith("Task 1 is unchanged.")
    assert due() == TOMORROW


def test_leap_days_and_a_normal_move(no_model):
    say("Add task QA submit report")
    assert say("Move task 1 to February 29, 2028") == "Moved task 1 to 2028-02-29."
    assert due() == "2028-02-29"
    for invalid in ("Move task 1 to 29 February 2027", "Move task 1 to 2027-02-29"):
        assert "isn't a real date" in say(invalid), invalid
        assert due() == "2028-02-29"
    assert say("Move task 1 to tomorrow") == f"Moved task 1 to {TOMORROW}."
    assert due() == TOMORROW


def test_add_task_with_an_impossible_date_adds_nothing(no_model):
    reply = say("Add task QA submit report due the 31st of February")
    assert reply == "February 31 isn't a real date. I didn't add the task."
    with life_tools._db() as con:
        assert con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_model_tool_call_cannot_apply_a_made_up_date(monkeypatch):
    """The model turns "31st of February" into a real date; the tool refuses it."""
    say("Add task QA submit report due tomorrow")
    replies = iter(
        [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "reschedule_task",
                                "arguments": {"id": 1, "due": "2026-02-28"},
                            }
                        }
                    ],
                }
            },
            {"message": {"content": "I couldn't move it."}},
        ]
    )
    sent = []

    def cloud_down(*args, **kwargs):
        raise httpx.ConnectError("no cloud in tests")

    def ollama(url, json=None, timeout=None, **kwargs):
        if "/api/chat" not in url:
            cloud_down()
        sent.append(json)

        class Resp:
            def raise_for_status(self):
                pass

            def json(self):
                return next(replies)

        return Resp()

    monkeypatch.setenv("OMNIROUTE_LOCAL_FALLBACK", "qwen3.5:2b")
    monkeypatch.setattr(friday_brain, "_prefetch", lambda conv, said: None)
    monkeypatch.setattr(friday_brain._LOOP, "stream", cloud_down)
    monkeypatch.setattr(friday_brain._LOOP, "post", ollama)

    said = "Is it possible to move task 1 to the 31st of February?"
    friday_brain.reply("t", [{"role": "user", "content": said}])

    assert len(sent) == 2, "the model path was not exercised"
    tool_result = sent[1]["messages"][-1]["content"]
    assert "isn't a real date" in tool_result and "unchanged" in tool_result
    assert due() == TOMORROW


def test_past_dates_need_the_user_to_say_them():
    life_tools.run("add_task", {"title": "QA report", "due": "tomorrow"}, "add task")
    # A model picking an earlier day from vague words must not backdate the task.
    reply = life_tools.run(
        "reschedule_task", {"id": 1, "due": "2020-01-01"}, "move task 1 to earlier"
    )
    assert reply == "2020-01-01 has already passed. Task 1 is unchanged."
    assert due() == TOMORROW
    assert life_tools.run(
        "add_task", {"title": "Old", "due": "2020-01-01"}, "add task old thing"
    ).endswith("has already passed. I didn't add the task.")
    # A date the user states is kept, including past ones (overdue tracking).
    assert (
        life_tools.run(
            "reschedule_task",
            {"id": 1, "due": "2020-01-01"},
            "move task 1 to 2020-01-01",
        )
        == "Moved task 1 to 2020-01-01."
    )
    assert life_tools.run(
        "add_task",
        {"title": "Rent", "due": "1 March 2021"},
        "add task rent due 1 March 2021",
    ).endswith("due 2021-03-01.")
    assert "Rent (overdue)" in life_tools.run("list_tasks", {"when": "today"}, "")


def test_due_day_is_strict():
    today = date(2026, 12, 17)
    assert life_tools.due_day("5 March", today) == "2027-03-05"
    assert life_tools.due_day("the 17th of December", today) == "2026-12-17"
    assert life_tools.due_day("Feb 29", today) == "2028-02-29"  # the next real one
    assert life_tools.due_day("yesterday", today) == "2026-12-16"
    for raw, message in (
        ("2027-02-30", "2027-02-30 isn't a real date."),
        ("February 30", "February 30 isn't a real date."),
        ("13 Smarch", "I couldn't read “13 smarch” as a date."),
        ("20270205", "I couldn't read “20270205” as a date."),  # fromisoformat takes it
        ("2027-W05", "I couldn't read “2027-w05” as a date."),
    ):
        with pytest.raises(life_tools.BadDate) as err:
            life_tools.due_day(raw, today)
        assert str(err.value).startswith(message), raw


def test_dashboard_planner_api_only_takes_today_or_tomorrow():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.include_router(friday_brain.friday_router)
    with TestClient(app, base_url="http://127.0.0.1") as http:
        add = {"action": "add", "title": "QA submit report", "due": "tomorrow"}
        assert http.post("/v1/friday/today", json=add).status_code == 200
        for bad in ("2027-02-31", "the 31st of February", "2020-01-01", "someday"):
            move = {"action": "move", "id": 1, "due": bad}
            assert http.post("/v1/friday/today", json=move).status_code == 422, bad
            assert due() == TOMORROW
        move = {"action": "move", "id": 1, "due": "today"}
        assert http.post("/v1/friday/today", json=move).status_code == 200
        assert due() == date.today().isoformat()
