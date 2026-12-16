"""Friday's everyday-life tools: tasks, repeating reminders, snooze, deliveries,
expenses, habits and meetings (all local SQLite, no network)."""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta

import pytest

from friday.server import assistant_tools, friday_safety, life_tools


@pytest.fixture(autouse=True)
def local_db(tmp_path, monkeypatch):
    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "friday.db")


def test_tasks_add_list_complete_and_only_on_request():
    assert life_tools.run("add_task", {"title": "x"}, "what's the weather").startswith(
        "Only"
    )
    assert "due" in life_tools.run(
        "add_task", {"title": "Submit report", "due": "today"}, "add task submit report"
    )
    life_tools.run("add_task", {"title": "Buy milk"}, "add buy milk to my to-do list")
    life_tools.run(
        "add_task",
        {"title": "Old thing", "due": "2020-01-01"},
        "add task old thing due 2020-01-01",  # a past date only when the user says it
    )
    assert life_tools.run(
        "add_task", {"title": "x", "due": "someday"}, "add task x"
    ).startswith("I couldn't read “someday” as a date.")

    today = life_tools.run("list_tasks", {"when": "today"}, "")
    assert (
        "Submit report" in today
        and "Old thing (overdue)" in today
        and "Buy milk" not in today
    )
    assert life_tools.run("list_tasks", {}, "").startswith("3 open tasks")

    assert life_tools.run(
        "complete_task", {"id_or_text": "milk"}, "show tasks"
    ).startswith("Only")
    assert (
        life_tools.run("complete_task", {"id_or_text": "milk"}, "I finished buy milk")
        == "Done: Buy milk."
    )
    assert "Buy milk" not in life_tools.run("list_tasks", {}, "")


def test_next_time_follows_the_repeat_rule():
    fri = datetime(2026, 12, 18, 10, 0)  # a Friday
    assert life_tools.next_time("weekday 09:00", fri) == datetime(
        2026, 12, 21, 9, 0
    )  # skips the weekend
    assert life_tools.next_time("day 09:00", fri) == datetime(2026, 12, 19, 9, 0)
    assert life_tools.next_time("friday 11:30", fri) == datetime(2026, 12, 18, 11, 30)
    assert life_tools.next_time("monday 08:00", fri) == datetime(2026, 12, 21, 8, 0)


def test_repeating_reminder_fires_and_rearms(monkeypatch):
    said = "remind me to stretch every weekday at 9"
    assert "Repeat must be" in assistant_tools.run(
        "set_reminder", {"text": "s", "at": "09:00", "repeat": "often"}, said
    )
    reply = assistant_tools.run(
        "set_reminder", {"text": "stretch", "at": "09:00", "repeat": "weekday"}, said
    )
    assert reply.startswith("Reminder set every weekday at 9:00 AM")
    [item] = assistant_tools.run("list_reminders", {}, "")["reminders"]
    assert item["repeats"] == "every weekday at 9:00 AM"

    fired = []
    monkeypatch.setattr(
        assistant_tools, "push_event", lambda kind, text: fired.append((kind, text))
    )
    monkeypatch.setattr(assistant_tools, "_telegram", lambda text: None)
    monkeypatch.setattr(
        life_tools, "meeting_alerts", lambda: ["Standup starts in 5 minutes."]
    )
    monkeypatch.setenv("FRIDAY_BRIEF_TIME", "")
    with friday_safety.db() as con:  # pretend it's due now
        con.execute("UPDATE reminders SET due=?", (time.time() - 1,))
    assistant_tools._tick()
    # Concurrent scheduler ticks must still fire just once.
    assert fired.count(("reminder", "Reminder: stretch")) == 1
    assert ("meeting", "Standup starts in 5 minutes.") in fired
    with friday_safety.db() as con:
        due, done = con.execute("SELECT due, done FROM reminders").fetchone()
    assert (
        done == 0 and due > time.time()
    )  # re-armed for the next weekday, not finished


def test_snooze_the_reminder_that_just_went_off():
    with friday_safety.db() as con:
        con.execute(
            "INSERT INTO reminders (due, text, done) VALUES (?,?,1)",
            (time.time() - 60, "call mom"),
        )
    assert life_tools.run("snooze_reminder", {"minutes": 10}, "open chrome").startswith(
        "Only"
    )
    assert (
        life_tools.run("snooze_reminder", {"minutes": 10}, "snooze it")
        == "Snoozed 'call mom' for 10 minutes."
    )
    with friday_safety.db() as con:
        due, done = con.execute("SELECT due, done FROM reminders").fetchone()
    assert done == 0 and 540 < due - time.time() <= 600


def test_parcels_keep_the_latest_status_per_shipment():
    mails = [  # newest first
        (
            "Amazon.in <shipment-tracking@amazon.in>",
            "Out for delivery: Your Amazon order #403-1234567",
        ),
        (
            "Amazon.in <shipment-tracking@amazon.in>",
            "Shipped: Your Amazon order #403-1234567",
        ),
        ("Delhivery <noreply@delhivery.com>", "Your Nykaa order has been shipped"),
        ("Friend <a@b.com>", "Lunch tomorrow?"),
    ]
    found = life_tools.parcels(mails)
    assert [(p["shop"], p["status"]) for p in found] == [
        ("Amazon", "out for delivery"),
        ("Nykaa", "shipped"),
    ]


def test_expenses_totals_by_category_and_undo():
    assert life_tools.run(
        "log_expense", {"amount": 250}, "what's 250 times 2"
    ).startswith("Only")
    assert (
        life_tools.run(
            "log_expense",
            {"amount": 250, "category": "Food", "note": "lunch"},
            "I spent 250 on lunch",
        )
        == "Noted ₹250 on food (lunch)."
    )
    life_tools.run(
        "log_expense", {"amount": 99.5, "category": "travel"}, "paid 99.5 for the auto"
    )
    life_tools.run(
        "log_expense", {"amount": 1000, "category": "fun"}, "I spent 1000 on a movie"
    )
    assert (
        life_tools.run("undo_expense", {}, "that was wrong, delete it")
        == "Deleted the last expense: ₹1,000 on fun."
    )
    assert life_tools.run("spending", {"period": "today"}, "") == (
        "You spent ₹349.50 today across 2 entries: food ₹250, travel ₹99.50."
    )
    assert life_tools.run(
        "spending", {"period": "week", "category": "travel"}, ""
    ).startswith("You spent ₹99.50")
    assert life_tools.run("log_expense", {"amount": -5}, "I spent -5").startswith(
        "That amount"
    )


def test_habit_streaks_count_consecutive_days():
    with friday_safety.db() as con:
        con.executescript(life_tools._SCHEMA)
        for n in (1, 2, 3, 7):  # yesterday and the two days before, plus an older one
            con.execute(
                "INSERT INTO habits VALUES ('reading', ?)",
                ((date.today() - timedelta(n)).isoformat(),),
            )
    assert "reading: 3-day streak, best 3, not yet today" in life_tools.run(
        "habit_streaks", {}, ""
    )
    assert (
        life_tools.run("log_habit", {"habit": "Reading"}, "I did my reading today")
        == "Logged reading. Streak: 4 days."
    )
    assert life_tools.run("log_habit", {"habit": "x"}, "what's the time").startswith(
        "Only"
    )


def test_meeting_alerts_once_and_join_opens_the_live_link(monkeypatch):
    now = datetime.now().astimezone()
    meeting = {
        "uid": "u1",
        "title": "Standup",
        "start": now + timedelta(minutes=4),
        "end": now + timedelta(minutes=19),
        "link": "https://meet.google.com/abc-defg-hij",
    }
    old = {
        **meeting,
        "uid": "u0",
        "title": "Earlier call",
        "start": now - timedelta(hours=2),
        "end": now - timedelta(hours=1),
    }
    monkeypatch.setenv("GOOGLE_CALENDAR_ICS", "https://example.invalid/basic.ics")
    monkeypatch.setattr(
        life_tools, "meetings_between", lambda start, end: [old, meeting]
    )
    first = life_tools.meeting_alerts(now)
    assert first == ["Standup starts in 4 minutes. Say 'join the meeting' to open it."]
    assert life_tools.meeting_alerts(now) == []  # each meeting is announced once

    opened = []
    monkeypatch.setattr(life_tools.webbrowser, "open", opened.append)
    assert life_tools.run("join_meeting", {}, "join the meeting") == "Opening Standup."
    assert opened == [
        "https://meet.google.com/abc-defg-hij"
    ]  # not the call that already ended


def test_a_broken_calendar_pauses_meeting_alerts(monkeypatch):
    calls = []
    monkeypatch.setenv("GOOGLE_CALENDAR_ICS", "https://example.invalid/basic.ics")
    monkeypatch.setattr(life_tools, "_ALERTS_PAUSED", {"until": 0.0})
    monkeypatch.setattr(
        life_tools, "meetings_between", lambda s, e: calls.append(1) or 1 / 0
    )
    assert life_tools.meeting_alerts() == [] and life_tools.meeting_alerts() == []
    assert calls == [1]  # the second check waits out the 5-minute pause


def test_instant_phrases_answer_without_a_model(monkeypatch):
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)
    life_tools.run(
        "add_task", {"title": "Pay rent", "due": "tomorrow"}, "add task pay rent"
    )
    assert friday_brain._instant(
        "t", "Friday, show my tasks for tomorrow"
    ) == "1 open task: 1. Pay rent (due " + (
        (date.today() + timedelta(1)).isoformat() + ")."
    )
    assert (
        friday_brain._instant("t", "how much did I spend this month?")
        == "No spending recorded this month."
    )
    assert friday_brain._instant("t", "how are my streaks").startswith(
        "No habits logged yet"
    )
    assert friday_brain._instant("t", "snooze for 5 minutes").startswith(
        "No reminder went off"
    )
    assert friday_brain._instant("t", "join the meeting").startswith(
        ("Calendar isn't connected", "I don't see")
    )
    assert (
        friday_brain._instant("t", "what's the plan for my trip") is None
    )  # the model's job


def test_offline_instant_writes(monkeypatch):
    """Everyday writes should work without a model call."""
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)
    say = lambda text: friday_brain._instant("t", text)  # noqa: E731
    assert (
        say("Add task pay rent due tomorrow.")
        == f"Added task 1: pay rent, due {date.today() + timedelta(1)}."
    )
    assert say("add buy milk to my to-do list") == "Added task 2: buy milk."
    assert say("complete task 2") == "Done: buy milk."
    assert say("Friday, remind me to drink water every weekday at 11 am").startswith(
        "Reminder set every weekday at 11:00 AM"
    )
    assert say("remind me to call home every sunday at 6:30 pm").startswith(
        "Reminder set every sunday at 6:30 PM"
    )
    assert say("I spent 120 rupees on coffee") == "Noted ₹120 on food (coffee)."
    assert (
        say("I paid ₹450.50 for the uber to college")
        == "Noted ₹450.50 on travel (the uber to college)."
    )
    assert say("log my workout") == "Logged workout. Streak: 1 day."
    assert say("I did my meditation yesterday") == "Logged meditation. Streak: 1 day."
    assert say("mark reading as done") == "Logged reading. Streak: 1 day."
    assert say("log out of chrome") is None
    assert say("how much did I spend today").startswith("You spent ₹570.50 today")


def test_monthly_reminders_use_the_last_day_in_short_months():
    assert life_tools.next_time(
        "month-1 10:00", datetime(2026, 12, 16, 9, 0)
    ) == datetime(2027, 1, 1, 10, 0)
    assert life_tools.next_time("month-31 09:00", datetime(2027, 2, 1)) == datetime(
        2027, 2, 28, 9, 0
    )
    assert life_tools.next_time(
        "month-16 23:00", datetime(2026, 12, 16, 9, 0)
    ) == datetime(2026, 12, 16, 23, 0)
    assert (
        life_tools.repeat_label("month-1 10:00") == "every month on the 1st at 10:00 AM"
    )
    assert (
        life_tools.repeat_label("month-22 18:30")
        == "every month on the 22nd at 6:30 PM"
    )
    said = "remind me to pay rent every month"
    assert (
        assistant_tools.run(
            "set_reminder",
            {"text": "rent", "at": "10:00", "repeat": "month", "day_of_month": 40},
            said,
        )
        == "Which day of the month (1-31)?"
    )
    assert assistant_tools.run(
        "set_reminder",
        {"text": "pay rent", "at": "10:00", "repeat": "month", "day_of_month": 1},
        said,
    ).startswith("Reminder set every month on the 1st at 10:00 AM")


def test_notes_save_search_and_delete():
    assert life_tools.run("take_note", {"text": "x"}, "what's the weather").startswith(
        "Only"
    )
    assert "don't store" in life_tools.run(
        "take_note", {"text": "wifi password: hunter22"}, "take a note"
    )
    assert (
        life_tools.run(
            "take_note", {"text": "Gift idea: headphones for Amma"}, "take a note"
        )
        == "Saved note 1."
    )
    life_tools.run(
        "take_note", {"text": "Read about vector databases"}, "jot this down"
    )
    assert life_tools.run("search_notes", {"query": "gift"}, "").startswith(
        "1. Gift idea"
    )
    assert "Read about" in life_tools.run(
        "search_notes", {}, ""
    ) and "Gift" in life_tools.run("search_notes", {}, "")
    assert (
        life_tools.run("search_notes", {"query": "cricket"}, "")
        == "No notes about cricket."
    )
    assert (
        life_tools.run("delete_note", {"id_or_text": "1"}, "delete note 1")
        == "Deleted the note."
    )
    assert "Gift" not in life_tools.run("search_notes", {}, "")


def test_weekly_review_and_expense_export(tmp_path, monkeypatch):
    life_tools.run("add_task", {"title": "Finish slides"}, "add task finish slides")
    life_tools.run(
        "add_task",
        {"title": "Old thing", "due": "2020-01-01"},
        "add task old thing due 2020-01-01",  # a past date only when the user says it
    )
    life_tools.run("complete_task", {"id_or_text": "slides"}, "I finished the slides")
    life_tools.run(
        "log_expense",
        {"amount": 200, "category": "food", "note": "pizza, large"},
        "I spent 200 on pizza",
    )
    review = life_tools.run("weekly_review", {}, "")
    assert review.startswith(
        "This week you finished 1 task (Finish slides). 1 still open, 1 overdue. "
        "You spent ₹200"
    )
    assert review.endswith("0 reminders in the next 7 days.")

    monkeypatch.setenv("FRIDAY_EXPORT_DIR", str(tmp_path / "out"))
    assert life_tools.run("export_expenses", {}, "show my spending").startswith("Only")
    assert life_tools.run("export_expenses", {}, "export my expenses").startswith(
        "Saved 1 expense to"
    )
    lines = (
        (tmp_path / "out" / "expenses.csv").read_text(encoding="utf-8-sig").splitlines()
    )
    assert lines[0] == "date,amount,category,note" and lines[1].endswith(
        ',200.0,food,"pizza, large"'
    )


def test_instant_phrases_for_notes_review_and_monthly(monkeypatch, tmp_path):
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)
    monkeypatch.setenv("FRIDAY_EXPORT_DIR", str(tmp_path / "out"))
    say = lambda text: friday_brain._instant("t", text)  # noqa: E731
    assert say("take a note that the lab is moved to room 204") == "Saved note 1."
    assert say("jot down buy a new charger") == "Saved note 2."
    assert say("search my notes for lab").startswith("1. the lab is moved to room 204")
    assert say("read my notes").startswith("2. buy a new charger")
    assert say("remind me to pay rent every month on the 1st at 10 am").startswith(
        "Reminder set every month on the 1st at 10:00 AM"
    )
    assert say("remind me to pay the wifi bill every month on the 5th").startswith(
        "Reminder set every month on the 5th at 9:00 AM"
    )
    assert say("how was my week?").startswith("This week you finished 0 tasks")
    assert say("export my expenses to excel") == "There are no expenses to export yet."


def test_natural_list_phrasing_and_weekday_due():
    out = life_tools.run(
        "add_task",
        {"title": "book dentist", "due": "Friday"},
        "hey can you put 'book dentist' on my list for Friday?",
    )
    due = date.fromisoformat(out.rsplit("due ", 1)[1].rstrip("."))
    assert due.weekday() == 4 and 0 <= (due - date.today()).days < 7


def test_gate_refusal_reaches_the_model_as_not_done(monkeypatch):
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)
    assert friday_brain._run_tool(
        "t", "add_task", {"title": "x"}, "what's the weather"
    ).startswith("NOT DONE")


@pytest.mark.parametrize(
    "said, answer",
    [
        ("what's 250 times 2", "250 times 2 is 500."),
        ("Friday, what is 15% of 2,000?", "15% of 2,000 is 300."),
        ("calculate (12 + 8) * 3", "(12 + 8) * 3 is 60."),
        ("what is the square root of 144", "the square root of 144 is 12."),
        ("7 over 2", "7 over 2 is 3.5."),
        ("what's 10 divided by 0", "You can't divide by zero."),
    ],
)
def test_quick_maths_is_instant(said, answer):
    from friday.server import friday_brain

    assert friday_brain._instant("t", said) == answer


@pytest.mark.parametrize(
    "said",
    [
        "who won the 2024 T20 world cup",
        "what's 5",
        "what is covid 19",
        "2 + import os",
        "9 ** 9 ** 9",
        "__import__('os')",
    ],
)
def test_not_maths_goes_to_the_model(said):
    from friday.server import friday_brain

    assert friday_brain._instant("t", said) is None


def test_timers_are_reminders(monkeypatch):
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)
    assert (
        friday_brain._instant("t", "set a timer for 10 minutes")
        == "10 minute timer started."
    )
    assert (
        friday_brain._instant("t", "start a 30 second timer")
        == "30 second timer started."
    )
    with friday_safety.db() as con:
        due = sorted(d for (d,) in con.execute("SELECT due FROM reminders"))
    assert 25 < due[0] - time.time() <= 30 and 595 < due[1] - time.time() <= 600


_WX = {
    "place": "Leeds, England, United Kingdom",
    "now": {"temp_c": 26.4, "feels_like_c": 28.7, "sky": "clear"},
    "today": {"max_c": 34.1, "min_c": 24.0, "rain_chance_pct": 60},
    "tomorrow": {
        "max_c": 33.0,
        "min_c": 23.2,
        "sky": "light rain",
        "rain_chance_pct": 80,
    },
}


@pytest.mark.parametrize(
    "said, answer",
    [
        (
            "what's the weather",
            "It's 26°C and clear in Leeds, feels like 29°C. "
            "High 34°C, low 24°C, 60% chance of rain.",
        ),
        (
            "weather tomorrow",
            "Tomorrow in Leeds: light rain. High 33°C, low 23°C, 80% chance of rain.",
        ),
        (
            "is it going to rain today",
            "60% chance of rain today in Leeds. Take an umbrella.",
        ),
    ],
)
def test_weather_is_instant(monkeypatch, said, answer):
    from friday.server import friday_brain

    monkeypatch.setenv("FRIDAY_HOME_CITY", "Leeds")
    asked = []
    monkeypatch.setattr(friday_brain, "get_weather", lambda p: asked.append(p) or _WX)
    assert friday_brain._instant("t", said) == answer
    assert asked == ["Leeds"]


@pytest.mark.parametrize(
    "said",
    [
        "what's the weather in Paris and should I take a jacket",
        "weather in paris and london",
    ],
)
def test_bigger_weather_questions_go_to_the_model(monkeypatch, said):
    from friday.server import friday_brain

    monkeypatch.setattr(friday_brain, "get_weather", lambda p: pytest.fail("no lookup"))
    assert friday_brain._instant("t", said) is None


def test_weather_without_a_city_goes_to_the_model(monkeypatch):
    from friday.server import friday_brain

    monkeypatch.delenv("FRIDAY_HOME_CITY", raising=False)
    assert friday_brain._instant("t", "what's the weather") is None


@pytest.mark.parametrize(
    "said, answer",
    [
        ("convert 5 km to miles", "5 km is 3.11 miles."),
        ("what's 100 fahrenheit in celsius", "100 fahrenheit is 37.78 celsius."),
        ("10 pounds in kg", "10 pounds is 4.54 kg."),
        ("1,500 grams to kg", "1,500 grams is 1.5 kg."),
        ("0 kelvin to celsius", "0 kelvin is -273.15 celsius."),
    ],
)
def test_unit_conversion_is_instant(said, answer):
    from friday.server import friday_brain

    assert friday_brain._instant("t", said) == answer


@pytest.mark.parametrize(
    "said", ["5 km to kg", "translate hello to hindi", "convert this pdf to word"]
)
def test_non_conversions_go_to_the_model(said):
    from friday.server import friday_brain

    assert friday_brain._instant("t", said) is None


def test_help_lists_commands():
    from friday.server import friday_brain

    for said in ("what can you do?", "Friday, help", "what can I say"):
        assert friday_brain._instant("t", said).startswith(
            "Here's some of what I can do"
        )
    assert friday_brain._instant("t", "help me write an email to my boss") is None


def test_calendar_without_the_optional_libraries(monkeypatch):
    """A minimal install (no friday-desktop extra) gets setup advice, not a crash."""
    import sys

    monkeypatch.setitem(sys.modules, "icalendar", None)  # None makes import fail
    monkeypatch.setitem(sys.modules, "recurring_ical_events", None)
    monkeypatch.delenv("GOOGLE_CALENDAR_ICS", raising=False)
    with pytest.raises(RuntimeError, match="isn't connected"):
        life_tools.meetings_between(datetime.now(), datetime.now())
    monkeypatch.setenv("GOOGLE_CALENDAR_ICS", "https://example.com/cal.ics")
    with pytest.raises(RuntimeError, match="friday-desktop extra"):
        assistant_tools.calendar_events()
