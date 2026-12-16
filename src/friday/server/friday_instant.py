"""Instant commands: everyday sentences answered without a model call.

Each entry in _INSTANT is (regex, action). The regex must match the whole sentence
(after _FILLER strips "hey Friday", "please" and the like). The action returns:
  - a reply string,
  - a (tool_name, args) tuple, which runs that tool through friday_brain._run_tool
    (so it is gated, redacted and logged like a model's tool call), or
  - None: "not mine after all", and the next pattern or the model handles it.
They take about 0.1 s and work offline.
"""

from __future__ import annotations

import ast
import operator
import os
import random
import re
import socket
import time
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from friday.server.life_tools import DATE_WORDS


def _brain():
    """friday_brain imports this module, so reach back into it only at call time."""
    from friday.server import friday_brain

    return friday_brain


# Simple one-step commands skip the model entirely (~0.1 s instead of ~1-4 s).
# A local LLM was measured slower than the cloud here (2.6 s vs 0.8 s to first
# word on a GTX 1650), so plain pattern matching is the fast path. Patterns are
# anchored to the whole sentence: anything longer or compound goes to the cloud.
_FILLER = re.compile(
    r"^\W*((hey|ok|okay)\s+)?(friday\W+)?(please\s+|can you\s+|could you\s+)?"
    r"|(?:,\s*friday|\s+(?:please|sir))?[.!?,\s]*$",
    re.I,
)
_N = r"(\d{1,3})\s*(%|percent)?"
_DUE = r"today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{4}-\d{2}-\d{2}"
_VOICE_SETUP = {"at": 0.0}  # the Friday window opens its voice setup when this moves


def _voice_setup() -> str:
    _VOICE_SETUP["at"] = time.time()
    return "Opening the voice setup. Read each sentence on screen when you're ready."


def _forget_voice() -> str:
    from friday import voice_id

    if voice_id.forget():
        return "Done. I'll answer any voice again."
    return "I haven't learned your voice yet, so there's nothing to forget."


_MATH_WORDS = (
    (r",(?=\d{3}\b)", ""),  # 1,200 -> 1200
    (r"\b(?:the )?square root of (\d+(?:\.\d+)?)", r"(\1)**0.5"),
    (r"(\d(?:\.\d+)?) ?(?:%|percent) of\b", r"\1/100*"),
    (r"\bto the power of\b", "**"),
    (r"\bsquared\b", "**2"),
    (r"\bmultiplied by\b|\btimes\b|\bx\b|×", "*"),
    (r"\bdivided by\b|\bover\b|÷", "/"),
    (r"\bplus\b", "+"),
    (r"\bminus\b", "-"),
)
_MATH_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _math(node: ast.AST) -> float:
    """Numbers and + - * / ** only: no names, calls or attributes, so nothing can run."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _MATH_OPS:
        return _MATH_OPS[type(node.op)](_math(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _MATH_OPS:
        left, right = _math(node.left), _math(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e6):
            raise ValueError("too big")
        return _MATH_OPS[type(node.op)](left, right)
    raise ValueError("not arithmetic")


def _calc(m: re.Match[str]) -> str | None:
    """'what's 250 times 2' answered instantly; None lets anything else reach the model."""
    said = m["e"].strip()
    expr = said.lower()
    for pat, rep in _MATH_WORDS:
        expr = re.sub(pat, rep, expr)
    if not re.fullmatch(r"[\d.\s+\-*/()]+", expr) or not re.search(
        r"[\d)]\s*(?:[-+/]|\*\*?)\s*[\d(.-]", expr
    ):
        return None
    try:
        value = _math(ast.parse(expr, mode="eval").body)
    except ZeroDivisionError:
        return "You can't divide by zero."
    except (ValueError, SyntaxError, OverflowError, TypeError):
        return None
    if isinstance(value, complex):
        return None
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = int(value)
    return (
        f"{said} is {value:,}."
        if isinstance(value, int)
        else f"{said} is {round(value, 6):,}."
    )


def _weather_now(m: re.Match[str]) -> str | None:
    """Common weather questions answered from the data directly: well under a second instead of a model call."""
    place = (m["p"] or os.environ.get("FRIDAY_HOME_CITY", "")).strip(" ,.")
    if not place or re.search(r"\b(and|or|but|should|if|so|vs)\b", place, re.I):
        return None  # no city, or more than a weather question: the model handles it
    try:
        w = _brain().get_weather(place)
    except httpx.HTTPError:
        return None
    if "error" in w:
        return f"I couldn't find the weather for {place}."
    name = w["place"].split(",")[0]
    when = (m["w"] or m["w2"] or "").lower()
    day = w["tomorrow"] if when == "tomorrow" else w["today"]
    rain = day.get("rain_chance_pct")
    if m["rain"]:
        if rain is None:
            return None
        return f"{rain}% chance of rain {when or 'today'} in {name}." + (
            " Take an umbrella." if rain >= 50 else ""
        )
    if when == "tomorrow":
        out = f"Tomorrow in {name}: {day['sky']}"
    else:
        now = w["now"]
        out = f"It's {now['temp_c']:.0f}°C and {now['sky']} in {name}, feels like {now['feels_like_c']:.0f}°C"
    if day.get("max_c") is not None and day.get("min_c") is not None:
        out += f". High {day['max_c']:.0f}°C, low {day['min_c']:.0f}°C"
    return out + (f", {rain}% chance of rain." if rain is not None else ".")


# unit -> (kind, factor to the base unit). Temperatures are handled separately.
_UNITS: dict[str, tuple[str, float]] = {}
for _kind, _table in {
    "length": {
        "mm": 0.001,
        "millimeter": 0.001,
        "cm": 0.01,
        "centimeter": 0.01,
        "m": 1,
        "meter": 1,
        "km": 1000,
        "kilometer": 1000,
        "inch": 0.0254,
        "in": 0.0254,
        "foot": 0.3048,
        "feet": 0.3048,
        "ft": 0.3048,
        "yard": 0.9144,
        "yd": 0.9144,
        "mile": 1609.344,
        "mi": 1609.344,
    },
    "weight": {
        "mg": 1e-6,
        "milligram": 1e-6,
        "g": 0.001,
        "gram": 0.001,
        "kg": 1,
        "kilo": 1,
        "kilogram": 1,
        "ounce": 0.028349523125,
        "oz": 0.028349523125,
        "pound": 0.45359237,
        "lb": 0.45359237,
        "ton": 1000,
        "tonne": 1000,
    },
    "volume": {
        "ml": 0.001,
        "milliliter": 0.001,
        "l": 1,
        "liter": 1,
        "litre": 1,
        "cup": 0.24,
        "gallon": 3.785411784,
        "gal": 3.785411784,
        "teaspoon": 0.005,
        "tsp": 0.005,
        "tablespoon": 0.015,
        "tbsp": 0.015,
    },
    "speed": {"kmh": 1, "kph": 1, "km/h": 1, "mph": 1.609344},
}.items():
    for _name, _factor in _table.items():
        _UNITS[_name] = (_kind, _factor)
_TEMPS = {
    "c": "c",
    "celsius": "c",
    "centigrade": "c",
    "f": "f",
    "fahrenheit": "f",
    "k": "k",
    "kelvin": "k",
}


def _unit(word: str) -> str:
    word = (
        word.lower()
        .replace("degrees ", "")
        .replace("degree ", "")
        .replace("°", "")
        .strip(" .")
    )
    word = {
        "metre": "meter",
        "kilometre": "kilometer",
        "centimetre": "centimeter",
        "millimetre": "millimeter",
        "inches": "inch",
        "lbs": "lb",
    }.get(word, word)
    if word in _UNITS or word in _TEMPS:
        return word
    return word[:-1] if word.endswith("s") and word[:-1] in _UNITS else word


def _convert(m: re.Match[str]) -> str | None:
    """'convert 5 km to miles', '100 fahrenheit in celsius'; None when the units don't fit."""
    n = float(m["n"].replace(",", ""))
    a, b = _unit(m["a"]), _unit(m["b"])
    if a in _TEMPS and b in _TEMPS:
        a, b = _TEMPS[a], _TEMPS[b]
        c = {"c": n, "f": (n - 32) * 5 / 9, "k": n - 273.15}[a]
        out = {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[b]
    elif a in _UNITS and b in _UNITS and _UNITS[a][0] == _UNITS[b][0]:
        out = n * _UNITS[a][1] / _UNITS[b][1]
    else:
        return None
    shown = (
        f"{out:,.0f}"
        if abs(out) >= 1000
        else f"{out:,.4g}"
        if abs(out) < 1
        else f"{round(out, 2):,}"
    )
    return f"{m['n']} {m['a'].strip()} is {shown.removesuffix('.0')} {m['b'].strip()}."


def _city_time(m: re.Match[str]) -> str | None:
    """'what time is it in London': the city's timezone comes from the same geocoder as weather."""
    city = (m["city"] or m["city2"]).strip(" ,.?")
    if re.search(r"\b(and|or|vs|if)\b", city, re.I):
        return None
    try:
        place = _brain().geocode(city)
        zone = ZoneInfo(place["timezone"]) if place else None
    except (httpx.HTTPError, KeyError, ZoneInfoNotFoundError):
        return None
    if zone is None:
        return f"I couldn't find {city}."
    there = datetime.now(zone)
    when = f"{there.hour % 12 or 12}:{there:%M %p}"
    day = "" if there.date() == date.today() else f" on {there:%A}"
    return f"It's {when}{day} in {place['name']}."


_HOLIDAYS = {
    "christmas": (12, 25),
    "new year": (1, 1),
    "new year's day": (1, 1),
    "new years": (1, 1),
    "valentine's day": (2, 14),
    "valentines day": (2, 14),
    "halloween": (10, 31),
    "independence day": (8, 15),
    "republic day": (1, 26),
}  # the last two: India


def _days_until(m: re.Match[str]) -> str | None:
    """'how many days until Christmas / 25 December / 2027-03-01'; None if it isn't a date."""
    said = (m["d"] or m["d2"]).strip(" ?.")
    raw = said.lower().removeprefix("the ")
    today = date.today()
    target = None
    if raw in _HOLIDAYS:
        target = date(today.year, *_HOLIDAYS[raw])
    else:
        text = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw).replace(" of ", " ")
        for fmt in (
            "%Y-%m-%d",
            "%d %B %Y",
            "%B %d %Y",
            "%d %b %Y",
            "%b %d %Y",
            "%d %B",
            "%B %d",
            "%d %b",
            "%b %d",
        ):
            try:
                parsed = datetime.strptime(text, fmt).date()
            except ValueError:
                continue
            target = parsed if "%Y" in fmt else parsed.replace(year=today.year)
            break
        if target is None:
            return None
    if target < today and (raw in _HOLIDAYS or not re.search(r"\d{4}", raw)):
        target = target.replace(year=today.year + 1)  # the next one
    days = (target - today).days
    label = said
    if days == 0:
        return f"{label.capitalize()} is today!"
    if days < 0:
        return f"{label} was {-days} day{'s' * (days != -1)} ago."
    return f"{days} day{'s' * (days != 1)} until {label} ({target:%A}, {target.day} {target:%B %Y})."


def _chance(m: re.Match[str]) -> str:
    if m["coin"]:
        return f"It's {random.choice(('heads', 'tails'))}."
    if m["dice"]:
        n = min(
            int(m["dn"])
            if m["dn"] and m["dn"].isdigit()
            else {"two": 2, "three": 3}.get(m["dn"] or "", 1),
            6,
        )
        rolls = [random.randint(1, 6) for _ in range(n)]
        return (
            f"You rolled {rolls[0]}."
            if n == 1
            else f"You rolled {', '.join(map(str, rolls))}: {sum(rolls)} in total."
        )
    lo, hi = sorted((int(m["lo"] or 1), int(m["hi"] or 100)))
    return f"Your number is {random.randint(lo, hi)}."


def _spell(m: re.Match[str]) -> str:
    word = m["w"]
    return f"{word}: {'-'.join(word.upper())}."


def _define(m: re.Match[str]) -> str | None:
    """A dictionary definition (dictionaryapi.dev, free, no key). Anything unusual goes to the model."""
    word = (m["w"] or m["w2"]).lower()
    try:
        r = _brain()._WEB.get(
            f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}", timeout=6
        )
    except httpx.HTTPError:
        return None
    if r.status_code == 404:
        return f"I couldn't find a definition for {word}."
    try:
        meaning = r.json()[0]["meanings"][0]
        text = meaning["definitions"][0]["definition"]
    except (ValueError, KeyError, IndexError, TypeError):
        return None
    return f"{word.capitalize()} ({meaning.get('partOfSpeech', 'word')}): {text}"


def _site_up(m: re.Match[str]) -> str | None:
    """'is youtube down?', 'is my internet working?'"""
    site = (m["site"] or "").lower()
    if m["net"]:
        url, name = "https://www.google.com/generate_204", "Your internet"
    elif site in ("it", "this", "that", "everything", "the", "my"):
        return None
    else:
        name = site if "." in site else f"{site}.com"
        url = f"https://{name}"
    start = time.monotonic()
    try:
        r = _brain()._WEB.head(url, timeout=6, follow_redirects=True)
    except httpx.HTTPError:
        if m["net"]:
            return "Your internet looks down: I can't reach Google."
        return f"I can't reach {name}. It may be down, or the name may be wrong."
    took = time.monotonic() - start
    if r.status_code >= 500:
        return f"{name} is answering with server errors ({r.status_code}), so it looks down."
    return (
        "Your internet is working."
        if m["net"]
        else f"{name} is up. It answered in {took:.1f} seconds."
    )


def _speed_test(m: re.Match[str]) -> str:
    """Download 10 MB from Cloudflare's public speed-test endpoint and time it."""
    size, start = 0, time.monotonic()
    try:
        with _brain()._WEB.stream(
            "GET", "https://speed.cloudflare.com/__down?bytes=10000000", timeout=30
        ) as r:
            r.raise_for_status()
            for chunk in r.iter_bytes():
                size += len(chunk)
    except httpx.HTTPError:
        return "The speed test couldn't connect. Your internet may be down."
    mbps = size * 8 / max(time.monotonic() - start, 0.001) / 1e6
    return f"Your download speed is about {mbps:.0f} megabits per second."


def _my_ip(m: re.Match[str]) -> str:
    """Local address without sending anything (a UDP connect only picks a route)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            local = s.getsockname()[0]
        except OSError:
            local = None
    try:
        public = _brain()._WEB.get("https://api.ipify.org", timeout=4).text.strip()
    except httpx.HTTPError:
        public = None
    parts = ([f"local IP is {local}"] if local else []) + (
        [f"public IP is {public}"] if public else []
    )
    return (
        f"Your {' and your '.join(parts)}."
        if parts
        else "I can't find an IP address; are you connected?"
    )


def _timers() -> list[tuple[int, float, str]]:
    from friday.server.friday_safety import db

    with db() as con:
        return con.execute(
            "SELECT id, due, text FROM reminders WHERE done=0 AND due>? "
            "AND text LIKE 'Your % timer is done' ORDER BY due",
            (time.time(),),
        ).fetchall()


def _timer_left(m: re.Match[str]) -> str:
    timers = _timers()
    if not timers:
        return "You don't have a timer running."
    out = []
    for _, due, text in timers[:3]:
        left = max(0, int(due - time.time()))
        mins, secs = divmod(left, 60)
        span = (
            f"{mins} minute{'s' * (mins != 1)} {secs} second{'s' * (secs != 1)}"
            if mins
            else f"{secs} seconds"
        )
        out.append(
            f"{span} left on your {text.removeprefix('Your ').removesuffix(' is done')}"
        )
    return "; ".join(out) + "."


def _timer_cancel(m: re.Match[str]) -> str | tuple[str, dict[str, Any]]:
    timers = _timers()
    if not timers:
        return "You don't have a timer running."
    return "cancel_reminder", {
        "id_or_text": str(timers[0][0])
    }  # the one that rings next


def _on_this_day(m: re.Match[str]) -> str | None:
    today = date.today()
    try:
        r = _brain()._WEB.get(
            f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{today:%m}/{today:%d}",
            headers={
                "User-Agent": "OpenFriday/1.0 (https://github.com/jishnucz/OpenFriday)"
            },
            timeout=8,
        )
        events = r.json().get("selected") or []
    except (httpx.HTTPError, ValueError):
        return None
    picks = random.sample(events, min(2, len(events)))
    if not picks:
        return None
    return "On this day: " + " Also, ".join(
        f"in {e['year']}, {e['text'].rstrip('.')}." for e in picks
    )


_HELP = (
    'Here\'s some of what I can do. Tasks: "add task pay rent due Friday", "show my tasks". '
    'Reminders: "remind me to stretch every weekday at 9 am", "set a timer for 10 minutes". '
    'Money: "I spent 250 on groceries", "how much did I spend this week". '
    'Habits: "I did my workout", "show my streaks". Notes: "note down …", "search my notes for …". '
    "Also weather, the time in any city, days until a date, quick maths, unit conversion, definitions, "
    '"is YouTube down", "flip a coin", "how was my week", opening apps, media and volume control, '
    "and anything else you ask me."
)


def _timer(m: re.Match[str]) -> tuple[str, dict[str, Any]]:
    """A timer is a reminder N minutes from now, so it rings, speaks and pushes like one.

    shortcut: the scheduler ticks every 15 s, so a timer can ring up to 15 s late; fine for
    cooking and breaks, tick faster if second-accurate timers are wanted.
    """
    n = m["n"] or m["n2"]
    n = 1 if n.lower() in ("a", "an", "one") else int(n)
    unit = (m["u"] or m["u2"]).lower()
    minutes = n / 60 if unit.startswith("s") else n * 60 if unit.startswith("h") else n
    word = (
        "second"
        if unit.startswith("s")
        else "hour"
        if unit.startswith("h")
        else "minute"
    )
    return "set_reminder", {
        "text": f"Your {n} {word} timer is done",
        "in_minutes": minutes,
    }


def _clock_text(m: re.Match[str]) -> str:
    """'HH:MM' from a spoken time like '11', '6:30 pm', '9 a.m.'."""
    h, mi = int(m["h"]), int(m["mi"] or 0)
    ap = (m["ap"] or "").lower()
    if h > 23 or mi > 59 or (ap and not 1 <= h <= 12):
        return ""
    if ap.startswith("p") and h < 12:
        h += 12
    elif ap.startswith("a") and h == 12:
        h = 0
    return f"{h:02d}:{mi:02d}"


_INSTANT: list[tuple[re.Pattern[str], Any]] = [
    (
        re.compile(r"(please )?(forget|delete|reset) my voice( please)?[.!]?", re.I),
        lambda m: _forget_voice(),
    ),
    (
        re.compile(
            r"(please )?(learn|train on|record|set up|remember) my voice( please)?[.!]?",
            re.I,
        ),
        lambda m: _voice_setup(),
    ),
    (
        re.compile(
            r"(what('?s| is) the )?time( is it)?( now)?|what time is it( now)?|time kya hai",
            re.I,
        ),
        lambda m: f"It's {datetime.now():%I:%M %p}.".replace(" 0", " "),
    ),
    (
        re.compile(
            r"what('?s| is) (the )?(date|day)( today)?|what day is (it|today)|today'?s date",
            re.I,
        ),
        lambda m: f"Today is {datetime.now():%A, %d %B %Y}.",
    ),
    (
        re.compile(rf"(set )?(the )?volume (to |at )?{_N}", re.I),
        lambda m: ("media_control", {"action": "set_volume", "level": int(m.group(4))}),
    ),
    (
        re.compile(
            r"(turn )?(the )?volume (up|down)|(increase|raise) (the )?volume|(decrease|lower|reduce) (the )?volume",
            re.I,
        ),
        lambda m: (
            "media_control",
            {
                "action": "volume_down"
                if re.search(r"down|decrease|lower|reduce", m.group(0), re.I)
                else "volume_up"
            },
        ),
    ),
    (
        re.compile(r"(un)?mute( the)?( sound| audio| volume)?", re.I),
        lambda m: ("media_control", {"action": "mute"}),
    ),
    (
        re.compile(r"(pause|play|resume)( the)?( music| song| video| media)?", re.I),
        lambda m: ("media_control", {"action": "play_pause"}),
    ),
    (
        re.compile(
            r"(next|skip)( the)?( song| track| video)?|play (the )?next( song| track)?",
            re.I,
        ),
        lambda m: ("media_control", {"action": "next"}),
    ),
    (
        re.compile(
            r"(previous|last)( song| track| video)|play (the )?previous( song| track)?",
            re.I,
        ),
        lambda m: ("media_control", {"action": "previous"}),
    ),
    (
        re.compile(rf"(set )?(the )?(screen )?brightness (to |at )?{_N}", re.I),
        lambda m: ("set_brightness", {"level": int(m.group(5))}),
    ),
    (
        re.compile(r"lock (my |the )?(pc|computer|laptop|screen|system)", re.I),
        lambda m: ("lock_pc", {}),
    ),
    (
        re.compile(
            r"(what('?s| is) on|describe|read|look at|check) (my |the )?screen( right now| now)?"
            r"|what am i (looking at|seeing)( right now)?",
            re.I,
        ),
        lambda m: ("read_screen", {"question": "What is on this screen?"}),
    ),
    (
        # Any short request naming the humanoid look ("change to humanoid", "humanoid version please",
        # "turn off sentinel", "back to the orb"); questions about it go to the model.
        re.compile(
            r"(?!.*\b(what|why|how|who|when|is|are|does|do|can|explain|tell me about)\b)"
            r"(?=.*\b(sentinel|humanoid|hologram|human (form|version|mode|look|avatar)|orb)\b).{0,70}",
            re.I,
        ),
        lambda m: (
            "sentinel_mode",
            {
                "on": not re.search(
                    r"\b(off|close|stop|exit|quit|leave|disable|deactivate|hide|back)\b|\borb\b",
                    m.group(0),
                    re.I,
                )
            },
        ),
    ),
    # Everyday-life shortcuts (tasks, meetings, snooze, spending, habits): plain-text answers, no model.
    (
        re.compile(
            r"plan my day|(?:show|read|give)(?: me)? (?:my |today'?s )(?:agenda|plan|day)(?: for today)?"
            r"|what(?:'s| is) (?:on )?my (?:agenda|plan|schedule)(?: for)? today"
            r"|what(?:'s| is) due today|what do i (?:have|need) to do today",
            re.I,
        ),
        lambda m: ("plan_today", {}),
    ),
    (
        re.compile(
            r"(?:show|list|read|tell)(?: me)? (?:all )?my (?:tasks|to-?dos?|to-?do list)(?: for)?(?: (?P<w>today|tomorrow))?"
            r"|what(?: are|'s| is) (?:on )?my (?:tasks|to-?dos?|to-?do list)(?: for)?(?: (?P<w2>today|tomorrow))?"
            r"|my (?:tasks|to-?dos?)(?: for)?(?: (?P<w3>today|tomorrow))?",
            re.I,
        ),
        lambda m: (
            "list_tasks",
            {"when": (m["w"] or m["w2"] or m["w3"] or "all").lower()},
        ),
    ),
    # Direct commands keep working even with no model installed.
    (
        re.compile(
            r"(?:add|create|new) (?:a )?(?:task|to-?do)s?[.:,]? (?:to )?(?P<t>.+?)"
            rf"(?: due (?P<d>{_DUE}|yesterday|{DATE_WORDS}))?"
            r"|add (?P<t2>.+?) to my (?:tasks|task list|to-?do list)",
            re.I,
        ),
        lambda m: ("add_task", {"title": m["t"] or m["t2"], "due": m["d"] or ""}),
    ),
    (
        re.compile(
            r"(?:complete|finish|tick off|mark) task (?:#|number )?(\d{1,6})(?: (?:as )?done)?",
            re.I,
        ),
        lambda m: ("complete_task", {"id_or_text": m.group(1)}),
    ),
    (
        re.compile(
            # Any date text: the tool validates it, so a bad date never reaches the model.
            r"(?:move|reschedule|postpone|defer) task (?:#|number )?(\d{1,9}) (?:to|until|for) (.+)",
            re.I,
        ),
        lambda m: ("reschedule_task", {"id": int(m[1]), "due": m[2]}),
    ),
    (
        re.compile(
            r"(?:reopen|restore|undo(?: completion of)?) task (?:#|number )?(\d{1,9})",
            re.I,
        ),
        lambda m: ("reopen_task", {"id": int(m[1])}),
    ),
    (
        re.compile(
            r"remind me to (.+?) in (\d{1,5}) (minutes?|mins?|hours?|hrs?)", re.I
        ),
        lambda m: (
            "set_reminder",
            {
                "text": m[1],
                "in_minutes": int(m[2]) * (60 if m[3].lower().startswith("h") else 1),
            },
        ),
    ),
    (
        re.compile(
            r"remind me in (\d{1,5}) (minutes?|mins?|hours?|hrs?) to (.+)", re.I
        ),
        lambda m: (
            "set_reminder",
            {
                "text": m[3],
                "in_minutes": int(m[1]) * (60 if m[2].lower().startswith("h") else 1),
            },
        ),
    ),
    (
        re.compile(
            rf"remind me to (?!.*\b(?:every|next)\b)(?P<t>.+?) (?:on )?(?P<day>{_DUE}) at "
            r"(?P<h>\d{1,2})(?::(?P<mi>\d{2}))? ?(?P<ap>[ap]\.? ?m\.?)?",
            re.I,
        ),
        lambda m: (
            "set_reminder",
            {"text": m["t"], "at": f"{m['day']} {_clock_text(m)}"},
        ),
    ),
    (
        re.compile(
            rf"remind me to (?!.*\b(?:every|next|{_DUE})\b)(?P<t>.+?) at "
            r"(?P<h>\d{1,2})(?::(?P<mi>\d{2}))? ?(?P<ap>[ap]\.? ?m\.?)?",
            re.I,
        ),
        lambda m: ("set_reminder", {"text": m["t"], "at": _clock_text(m)}),
    ),
    (
        re.compile(r"(?:cancel|delete|remove) reminder (?:#|number )?(\d{1,9})", re.I),
        lambda m: ("cancel_reminder", {"id_or_text": m[1]}),
    ),
    (
        re.compile(
            r"remind me to (?P<t>.+?) every (?P<r>day|weekday|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
            r" at (?P<h>\d{1,2})(?::(?P<mi>\d{2}))? ?(?P<ap>[ap]\.? ?m\.?)?",
            re.I,
        ),
        lambda m: (
            "set_reminder",
            {"text": m["t"], "repeat": m["r"].lower(), "at": _clock_text(m)},
        ),
    ),
    (
        re.compile(
            r"remind me to (?P<t>.+?) every month on the (?P<dd>\d{1,2})(?:st|nd|rd|th)?"
            r"(?: at (?P<h>\d{1,2})(?::(?P<mi>\d{2}))? ?(?P<ap>[ap]\.? ?m\.?)?)?",
            re.I,
        ),
        lambda m: (
            "set_reminder",
            {
                "text": m["t"],
                "repeat": "month",
                "day_of_month": int(m["dd"]),
                "at": _clock_text(m) if m["h"] else "09:00",
            },
        ),
    ),
    (
        re.compile(
            r"(?:take|make|add) a note(?: that)?[,:]? (?P<n>.+)|(?:jot|note) (?:this |that )?down[,:]? (?P<n2>.+)",
            re.I,
        ),
        lambda m: ("take_note", {"text": m["n"] or m["n2"]}),
    ),
    (
        re.compile(
            r"(?:read|show|list)(?: me)? (?:all )?my (?:latest |recent )?notes", re.I
        ),
        lambda m: ("search_notes", {}),
    ),
    (
        re.compile(r"(?:search|find|check) my notes (?:for|about) (?P<q>.+)", re.I),
        lambda m: ("search_notes", {"query": m["q"]}),
    ),
    (
        re.compile(
            r"(?:how was|how's|review) my week(?: so far)?|(?:give me )?(?:a |my )?weekly review|my week in review",
            re.I,
        ),
        lambda m: ("weekly_review", {}),
    ),
    (
        re.compile(r"(?:undo|delete|remove) (?:my |the )?last expense", re.I),
        lambda m: ("undo_expense", {}),
    ),
    (
        re.compile(
            r"export my expenses(?: to excel| as (?:a )?csv| to (?:a )?spreadsheet| to (?:a )?file)?",
            re.I,
        ),
        lambda m: ("export_expenses", {}),
    ),
    (
        re.compile(
            r"i (?:just )?(?:spent|paid) (?:rs\.? ?|₹ ?|inr ?)?(?P<a>\d+(?:\.\d{1,2})?)(?: ?(?:rupees|rs|bucks|inr))?"
            r" (?:on|for) (?P<n>.{2,60})",
            re.I,
        ),
        lambda m: ("log_expense", {"amount": float(m["a"]), "note": m["n"]}),
    ),
    (
        re.compile(
            # "log my workout", "mark reading as done", "I did my meditation today" (not "log out").
            r"(?:log my (?P<h>[a-z][a-z ]{1,30}?)|(?:log|mark) (?:my )?(?!(?:this|that|it|the|these|those|all|everything)\b)(?P<h1>[a-z][a-z ]{1,30}?) (?:as )?(?:done|habit)"
            r"|i (?:did|finished|completed) my (?P<h2>[a-z][a-z ]{1,30}?))(?: (?P<d>today|yesterday))?",
            re.I,
        ),
        lambda m: (
            "log_habit",
            {"habit": m["h"] or m["h1"] or m["h2"], "day": (m["d"] or "today").lower()},
        ),
    ),
    (
        re.compile(r"join (?:the |my )?(?:meeting|call)(?: now)?", re.I),
        lambda m: ("join_meeting", {}),
    ),
    (
        re.compile(
            r"snooze(?: it| that| the reminder)?(?:(?: for)? (\d{1,4}) ?(?:minutes?|mins?))?",
            re.I,
        ),
        lambda m: ("snooze_reminder", {"minutes": int(m.group(1) or 10)}),
    ),
    (
        re.compile(
            r"how much (?:have i|did i) spen[dt](?: money)?(?: (?P<p>today|this week|this month))?",
            re.I,
        ),
        lambda m: ("spending", {"period": (m["p"] or "this week").split()[-1]}),
    ),
    (
        re.compile(
            r"(?:show )?(?:me )?my (?:habit )?streaks|how are my (?:habits|streaks)(?: going)?",
            re.I,
        ),
        lambda m: ("habit_streaks", {}),
    ),
    (
        re.compile(
            r"(?:(?:what(?:'s| is)|how(?:'s| is)) (?:the )?(?:weather|temperature)(?: like)?"
            r"|(?:the )?weather(?: report| forecast)?"
            r"|(?P<rain>(?:is it|will it)(?: going to)? rain(?:ing)?))"
            r"(?: (?P<w>today|tomorrow|now|right now|outside))?"
            r"(?: (?:in|at|for) (?P<p>[a-z][a-z.'-]*(?: [a-z][a-z.'-]*){0,3}?))?"
            r"(?: (?P<w2>today|tomorrow|now|right now))?",
            re.I,
        ),
        _weather_now,
    ),
    (
        re.compile(
            r"(?:set |start )?(?:a |an )?(?P<n>\d{1,4}|an?|one)[ -]?(?P<u>seconds?|secs?|minutes?|mins?|hours?|hrs?) timer"
            r"|(?:set |start )?(?:a |the )?timer (?:for |of )?(?P<n2>\d{1,4}|an?|one) ?(?P<u2>seconds?|secs?|minutes?|mins?|hours?|hrs?)",
            re.I,
        ),
        _timer,
    ),
    (
        re.compile(
            r"(?:what(?:'s| is) the )?time(?: is it| now)?(?: right now)? in (?P<city>[a-z][a-z .'-]{1,40})"
            r"|what time is it(?: right now| now)? in (?P<city2>[a-z][a-z .'-]{1,40})",
            re.I,
        ),
        _city_time,
    ),
    (
        re.compile(
            r"how many (?:days|sleeps) (?:until|till|til|to|before|left (?:until|till|to|before)) (?P<d>[a-z0-9 ,'-]{3,40})"
            r"|how (?:long|far) (?:is it )?(?:until|till|to) (?P<d2>[a-z0-9 ,'-]{3,40})",
            re.I,
        ),
        _days_until,
    ),
    (
        re.compile(
            r"(?P<coin>(?:flip|toss) a coin|heads or tails)"
            r"|(?P<dice>roll (?:a |the )?(?:(?P<dn>\d|two|three) )?(?:dice|die))"
            r"|(?:pick |give me |choose )?(?:a )?random number(?: (?:between|from) (?P<lo>\d{1,9}) (?:and|to) (?P<hi>\d{1,9}))?",
            re.I,
        ),
        _chance,
    ),
    (
        re.compile(
            r"(?:how do (?:you|i) spell|spell(?: the word)?) (?P<w>[a-z][a-z'-]{0,29})",
            re.I,
        ),
        _spell,
    ),
    (
        re.compile(
            r"(?:define|definition of|(?:what(?:'s| is) the )?meaning of) (?:the word )?(?P<w>[a-z][a-z-]{1,29})"
            r"|what does (?:the word )?(?P<w2>[a-z][a-z-]{1,29}) mean",
            re.I,
        ),
        _define,
    ),
    (
        re.compile(
            r"(?:is|are) (?P<net>(?:my |the )?(?:internet|wi-?fi|connection)) (?:down|up|working|ok|okay)(?: right now)?"
            r"|is (?P<site>[a-z0-9][a-z0-9.-]{1,60}) (?:down|up|working|online|offline)(?: right now| for everyone)?",
            re.I,
        ),
        _site_up,
    ),
    (
        re.compile(
            r"(?:run |do |start )?(?:an? )?(?:internet )?speed ?test|how fast is my (?:internet|wi-?fi|connection)"
            r"|(?:check|test) (?:my )?(?:internet|wi-?fi|connection) speed",
            re.I,
        ),
        _speed_test,
    ),
    (
        re.compile(
            r"what(?:'s| is) my (?:public |local )?ip(?: address)?|my ip(?: address)?",
            re.I,
        ),
        _my_ip,
    ),
    (
        re.compile(
            r"how (?:much time|long) (?:is )?left(?: on (?:the|my) timers?)?|(?:check|show) (?:the |my )?timers?"
            r"|time left on (?:the|my) timers?",
            re.I,
        ),
        _timer_left,
    ),
    (
        re.compile(r"(?:cancel|stop|delete|clear) (?:the |my )?timers?", re.I),
        _timer_cancel,
    ),
    (
        re.compile(
            r"(?:what happened |tell me what happened )?(?:on )?this day in history|today in history"
            r"|what happened on this day(?: in history)?",
            re.I,
        ),
        _on_this_day,
    ),
    (
        re.compile(
            r"(?:what can you do|what (?:all )?can i (?:ask|say)(?: you)?|help(?: me)?|what are your (?:features|commands)"
            r"|how do i use you|show (?:me )?(?:the )?commands)",
            re.I,
        ),
        lambda m: _HELP,
    ),
    (
        re.compile(
            r"(?:convert |what(?:'s| is) |how much is |how many )?(?P<n>-?\d[\d,]*(?:\.\d+)?) ?"
            r"(?P<a>(?:degrees? )?[a-z°/]+) (?:to|in|into) (?P<b>(?:degrees? )?[a-z°/]+)",
            re.I,
        ),
        _convert,
    ),
    (
        re.compile(
            r"(?:what(?:'s| is) |calculate |compute |how much is )?(?P<e>[\w(.][\w\s.,+\-*/()%×÷]{0,80}?)\s*[?=]?",
            re.I,
        ),
        _calc,
    ),
    (
        re.compile(r"(open|launch|start) ([a-z][a-z ]{1,30})", re.I),
        lambda m: ("open_app", {"name": m.group(2).strip()}),
    ),
]


def _instant(conv: str, said: str) -> str | None:
    text = _FILLER.sub("", said.strip())
    for pat, act in _INSTANT:
        m = pat.fullmatch(text)
        if not m:
            continue
        out = act(m)
        if (
            out is None
        ):  # not this pattern's job after all (e.g. "what's 2024 T20 ..." isn't maths)
            continue
        if isinstance(out, str):
            return out
        name, args = out
        if name == "open_app":
            from friday.server import pc_control

            key = args["name"].lower()
            # Only well-known apps; anything else ("open wikipedia and press F12") needs the model.
            if (
                key not in pc_control._ALIASES
                and key not in pc_control._start_menu_shortcuts()
            ):
                return None
        result = _brain()._run_tool(conv, name, args, said)
        if act is _timer_cancel and result.startswith("Cancelled"):
            result = "Timer cancelled."
        if act is _timer and result.startswith(
            "Reminder set"
        ):  # "10 minute timer started."
            result = (
                args["text"].removeprefix("Your ").removesuffix(" is done").capitalize()
                + " started."
            )
        return _brain()._FINAL.pop(conv, result)  # read_screen's private answer
    return None
