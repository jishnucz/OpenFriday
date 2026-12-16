"""Everyday instant commands seen in other assistants (OVOS, Leon). No real network."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from friday.server import friday_brain, friday_instant, friday_safety


@pytest.fixture(autouse=True)
def local_db(tmp_path, monkeypatch):
    monkeypatch.setattr(friday_safety, "DB_PATH", tmp_path / "friday.db")
    monkeypatch.setattr(friday_brain, "log_action", lambda *a: None)


class _Resp:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def test_time_in_another_city(monkeypatch):
    monkeypatch.setattr(
        friday_brain,
        "geocode",
        lambda p: (
            {"name": "London", "timezone": "Europe/London"} if p == "London" else None
        ),
    )
    out = friday_brain._instant("t", "what time is it in London")
    assert out.startswith("It's ") and out.endswith(" in London.")
    assert (
        friday_brain._instant("t", "time in Zzqxville") == "I couldn't find Zzqxville."
    )


def test_days_until_holidays_and_dates():
    today = date.today()
    xmas = date(today.year, 12, 25)
    xmas = xmas if xmas >= today else xmas.replace(year=today.year + 1)
    days = (xmas - today).days
    out = friday_brain._instant("t", "how many days until Christmas?")
    assert out == "Christmas is today!" if days == 0 else out.startswith(f"{days} day")
    assert "until 2099-01-01" in friday_brain._instant(
        "t", "how many days until 2099-01-01"
    )
    assert (
        friday_brain._instant("t", "how many days until my exam") is None
    )  # the model asks


def test_coin_dice_and_random_numbers(monkeypatch):
    monkeypatch.setattr(friday_instant.random, "choice", lambda xs: xs[0])
    monkeypatch.setattr(friday_instant.random, "randint", lambda lo, hi: hi)
    assert friday_brain._instant("t", "flip a coin") == "It's heads."
    assert (
        friday_brain._instant("t", "roll two dice") == "You rolled 6, 6: 12 in total."
    )
    assert (
        friday_brain._instant("t", "pick a random number between 1 and 10")
        == "Your number is 10."
    )


def test_spelling():
    assert (
        friday_brain._instant("t", "how do you spell rhythm") == "rhythm: R-H-Y-T-H-M."
    )


def test_definitions(monkeypatch):
    entry = [
        {
            "meanings": [
                {
                    "partOfSpeech": "adjective",
                    "definitions": [{"definition": "Lasting a very short time."}],
                }
            ]
        }
    ]
    monkeypatch.setattr(
        friday_brain._WEB,
        "get",
        lambda url, **k: (
            _Resp(200, entry) if url.endswith("/ephemeral") else _Resp(404)
        ),
    )
    assert friday_brain._instant("t", "what does ephemeral mean") == (
        "Ephemeral (adjective): Lasting a very short time."
    )
    assert (
        friday_brain._instant("t", "define qwzxv")
        == "I couldn't find a definition for qwzxv."
    )


def test_is_it_down(monkeypatch):
    def head(url, **k):
        if "nosuchsite" in url:
            raise httpx.ConnectError("no route")
        return _Resp(200)

    monkeypatch.setattr(friday_brain._WEB, "head", head)
    assert friday_brain._instant("t", "is youtube down?").startswith(
        "youtube.com is up."
    )
    assert friday_brain._instant("t", "is nosuchsite.org down").startswith(
        "I can't reach nosuchsite.org"
    )
    assert (
        friday_brain._instant("t", "is my internet working")
        == "Your internet is working."
    )
    assert friday_brain._instant("t", "is it down") is None


def test_timer_left_and_cancel():
    assert (
        friday_brain._instant("t", "how long left on my timer")
        == "You don't have a timer running."
    )
    assert (
        friday_brain._instant("t", "set a timer for 5 minutes")
        == "5 minute timer started."
    )
    left = friday_brain._instant("t", "how much time is left on my timer")
    assert left.endswith("left on your 5 minute timer.") and left.startswith(
        "4 minutes"
    )
    assert friday_brain._instant("t", "cancel the timer") == "Timer cancelled."
    assert (
        friday_brain._instant("t", "cancel the timer")
        == "You don't have a timer running."
    )


def test_on_this_day(monkeypatch):
    events = {"selected": [{"year": 1773, "text": "The Boston Tea Party took place."}]}
    monkeypatch.setattr(friday_brain._WEB, "get", lambda url, **k: _Resp(200, events))
    assert friday_brain._instant("t", "on this day in history") == (
        "On this day: in 1773, The Boston Tea Party took place."
    )


def test_help_mentions_the_new_commands():
    assert "days until a date" in friday_brain._instant("t", "what can you do")


def test_speed_test(monkeypatch):
    import contextlib

    class _Stream:
        def raise_for_status(self):
            pass

        def iter_bytes(self):
            yield b"x" * 1_000_000

    monkeypatch.setattr(
        friday_brain._WEB, "stream", lambda *a, **k: contextlib.nullcontext(_Stream())
    )
    assert friday_brain._instant("t", "run a speed test").startswith(
        "Your download speed is about "
    )
    assert friday_brain._instant("t", "how fast is my internet").endswith(
        "megabits per second."
    )
