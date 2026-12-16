"""Friday's everyday-life tools: tasks, snooze, deliveries, GitHub, expenses,
habits, meetings, notes and the weekly review.

Tasks, snooze, delivery tracking and GitHub notifications come from YURI;
expenses (with CSV export), habit streaks, meeting alerts/join, monthly
reminders, quick notes and the weekly review are new in Open Friday.
Same interface as assistant_tools: TOOLS, NAMES, run(name, args, said),
execute(action, args). Everything is stored in Friday's local SQLite file.

Safety: tools that write (add/complete a task, log an expense or habit,
snooze) only run when the user's own words ask for it (`said`), so text in an
email, web page or calendar invite can't add or change anything.
"""

from __future__ import annotations

import calendar
import csv
import email
import imaplib
import logging
import os
import re
import time
import webbrowser
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from datetime import time as clock
from pathlib import Path
from typing import Any

import httpx

from friday.server.friday_safety import _lock, db, looks_secret

_S = {"type": "string"}
_I = {"type": "integer"}
_N = {"type": "number"}
CURRENCY = os.environ.get("FRIDAY_CURRENCY", "₹")
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
REPEATS = ("day", "weekday", "month", *WEEKDAYS)


def _fn(
    name: str, desc: str, props: dict | None = None, required: list | None = None
) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {
                "type": "object",
                "properties": props or {},
                **({"required": required} if required else {}),
            },
        },
    }


TOOLS = [
    _fn(
        "add_task",
        "Add a to-do task. 'due' (optional) is the user's own date words: "
        "'today', 'tomorrow', a weekday, '5 March' or YYYY-MM-DD.",
        {"title": _S, "due": _S},
        ["title"],
    ),
    _fn(
        "list_tasks",
        "List open tasks. 'when' is 'all' (default), 'today' "
        "(due today or overdue) or 'tomorrow'.",
        {"when": _S},
    ),
    _fn(
        "complete_task",
        "Mark a task done by its id or words.",
        {"id_or_text": _S},
        ["id_or_text"],
    ),
    _fn(
        "plan_today",
        "Summarize overdue tasks, tasks due today, reminders and habits on this PC.",
    ),
    _fn(
        "reschedule_task",
        "Move an open task by number. 'due' is the user's own date words: "
        "'today', 'tomorrow', a weekday, '5 March' or YYYY-MM-DD.",
        {"id": _I, "due": _S},
        ["id", "due"],
    ),
    _fn("reopen_task", "Undo completion of a numbered task.", {"id": _I}, ["id"]),
    _fn(
        "snooze_reminder",
        "Snooze a reminder for some minutes. Without id_or_text it snoozes "
        "the one that "
        "just went off.",
        {"minutes": _I, "id_or_text": _S},
        ["minutes"],
    ),
    _fn(
        "deliveries",
        "Status of the user's packages from recent shipping emails (ordered, shipped, "
        "out for delivery, delivered).",
    ),
    _fn("github_notifications", "The user's unread GitHub notifications."),
    _fn(
        "log_expense",
        "Record money the user spent. 'category' is one or two words "
        "like food, travel, bills, "
        "shopping, fun, health, other.",
        {"amount": _N, "category": _S, "note": _S},
        ["amount"],
    ),
    _fn(
        "spending",
        "How much the user spent: 'period' is today, week, month or all; "
        "optional category.",
        {"period": _S, "category": _S},
    ),
    _fn(
        "undo_expense",
        "Delete the most recently recorded expense (when the user says it was wrong).",
    ),
    _fn(
        "log_habit",
        "Mark a habit as done (e.g. workout, reading, meditation). 'day' is "
        "today (default) or "
        "yesterday.",
        {"habit": _S, "day": _S},
        ["habit"],
    ),
    _fn(
        "habit_streaks",
        "Each habit's current streak, best streak and whether it's done today.",
    ),
    _fn(
        "join_meeting",
        "Open the link of the meeting happening now or next "
        "(Google Meet, Zoom, Teams).",
    ),
    _fn(
        "take_note",
        "Save a quick note the user dictates (ideas, lists, things to look up).",
        {"text": _S},
        ["text"],
    ),
    _fn(
        "search_notes",
        "Read the user's notes: the latest ones, or those matching 'query'.",
        {"query": _S},
    ),
    _fn(
        "delete_note",
        "Delete a note by its number or words.",
        {"id_or_text": _S},
        ["id_or_text"],
    ),
    _fn(
        "weekly_review",
        "The user's week so far: tasks finished and still open, spending, "
        "habit streaks "
        "and reminders coming up.",
    ),
    _fn(
        "export_expenses",
        "Save all recorded expenses as a CSV spreadsheet (opens in Excel) "
        "in Documents\\Friday.",
    ),
]
NAMES = {t["function"]["name"] for t in TOOLS}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY, title TEXT, due TEXT,
    done INTEGER DEFAULT 0, ts REAL);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY, ts REAL, amount REAL,
    category TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS habits (name TEXT, day TEXT, PRIMARY KEY (name, day));
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, ts REAL, text TEXT);
"""


@contextmanager
def _db():
    with db() as con:
        con.executescript(_SCHEMA)
        if "done_ts" not in {r[1] for r in con.execute("PRAGMA table_info(tasks)")}:
            con.execute("ALTER TABLE tasks ADD COLUMN done_ts REAL")
        yield con


def _asked(said: str, pattern: str) -> bool:
    return re.search(pattern, said or "", re.I) is not None


def _money(x: float) -> str:
    return f"{CURRENCY}{x:,.0f}" if x == int(x) else f"{CURRENCY}{x:,.2f}"


_CATEGORIES = {
    "food": (
        "breakfast lunch dinner coffee tea snack snacks food "
        "swiggy zomato restaurant pizza burger meal chai"
    ),
    "groceries": (
        "groceries grocery vegetables fruits milk supermarket blinkit zepto bigbasket"
    ),
    "travel": (
        "uber ola rapido auto cab taxi bus train metro petrol "
        "fuel diesel flight ticket parking toll"
    ),
    "bills": (
        "rent electricity wifi internet broadband phone "
        "recharge bill bills gas water subscription"
    ),
    "shopping": "amazon flipkart myntra clothes shirt shoes shopping gift",
    "fun": "movie movies netflix game games concert party outing",
    "health": "medicine medicines doctor pharmacy hospital gym clinic",
    "education": "book books course fees college exam stationery",
}


def guess_category(note: str) -> str:
    words = set(re.findall(r"[a-z]+", note.lower()))
    return next(
        (c for c, kw in _CATEGORIES.items() if words & set(kw.split())), "other"
    )


class BadDate(ValueError):
    """A due date that can't be used; the message is safe to say to the user."""


_MONTH_NUMBER = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
_MONTH_NUMBER |= {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
_MONTH_NUMBER["sept"] = 9
_MONTH = "|".join(sorted(_MONTH_NUMBER, key=len, reverse=True))
# "the 31st of February", "5 March 2027", "March 5th, 2027" and "2027-03-05".
_DATE = re.compile(
    rf"(?<![\w-])(?:(?:the )?(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m1>{_MONTH})\.?"
    rf"(?:,? (?P<y1>\d{{4}}))?"
    rf"|(?P<m2>{_MONTH})\.? (?:the )?(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?(?:,? (?P<y2>\d{{4}}))?"
    r"|(?P<y3>\d{4})-(?P<m3>\d{1,2})-(?P<d3>\d{1,2}))(?![\w-])",
    re.I,
)
# The same shapes without groups, for commands that capture a due date.
DATE_WORDS = re.sub(r"\(\?P<\w+>", "(?:", _DATE.pattern)


def _calendar_day(m: re.Match[str], today: date) -> date:
    """The date a _DATE match names; without a year, the next one from today on."""
    day = int(m["d1"] or m["d2"] or m["d3"])
    month = (
        _MONTH_NUMBER[(m["m1"] or m["m2"]).lower()] if m["m3"] is None else int(m["m3"])
    )
    year = m["y1"] or m["y2"] or m["y3"]
    if m["m3"] is not None:
        label = m[0]
    else:
        label = f"{calendar.month_name[month]} {day}" + (f", {year}" if year else "")
    if 1 <= month <= 12:
        years = [int(year)] if year else range(today.year, today.year + 9)
        for y in years:
            try:
                found = date(y, month, day)
            except ValueError:
                continue
            if year or found >= today:
                return found
    raise BadDate(f"{label} isn't a real date.")


def due_day(raw: str | None, today: date | None = None) -> str | None:
    """YYYY-MM-DD for today/tomorrow/yesterday, a weekday or a calendar date.

    Raises BadDate for an impossible or unreadable date instead of guessing one.
    """
    today = today or date.today()
    raw = re.sub(r"\s+", " ", str(raw or "")).strip().rstrip(".!?").lower()
    if not raw:
        return None
    offsets = {"yesterday": -1, "today": 0, "tomorrow": 1}
    if raw in offsets:
        return (today + timedelta(days=offsets[raw])).isoformat()
    if raw in WEEKDAYS:  # the coming one; today if it's that day
        return (
            today + timedelta((WEEKDAYS.index(raw) - today.weekday()) % 7)
        ).isoformat()
    m = _DATE.fullmatch(raw)
    if m is None:
        raise BadDate(
            f"I couldn't read “{raw}” as a date. "
            "Try today, tomorrow, a weekday, 5 March or 2027-03-05."
        )
    return _calendar_day(m, today).isoformat()


def _checked_due(raw: Any, said: str) -> str | None:
    """A due date safe to save: never impossible, and never in the past unless the
    user's own words name that day (a model must not backdate from vague input)."""
    today = date.today()
    stated = set()
    for m in _DATE.finditer(said):
        stated.add(_calendar_day(m, today).isoformat())  # BadDate: "31st of February"
    due = due_day(raw, today)
    if "yesterday" in said.lower():
        stated.add((today - timedelta(days=1)).isoformat())
    if due and due < today.isoformat() and due not in stated:
        raise BadDate(f"{due} has already passed.")
    return due


# -- repeating reminders (rules live in assistant_tools' reminders table) ------


def next_time(rule: str, after: datetime) -> datetime:
    """Next local time after `after` for a rule like 'weekday 09:00'.

    shortcut: naive local times, so a DST change shifts the alert by an hour; fine where
    there's no DST (India), use zoneinfo if Friday is used across DST changes.
    """
    pattern, hhmm = rule.split()
    at = clock.fromisoformat(hhmm)
    if pattern.startswith(
        "month-"
    ):  # 'month-31 10:00': that day each month, or the month's last day
        dom = int(pattern.split("-")[1])
        y, m = after.year, after.month
        for _ in range(3):
            when = datetime.combine(
                date(y, m, min(dom, calendar.monthrange(y, m)[1])), at
            )
            if when > after:
                return when
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    for offset in range(8):
        day = after.date() + timedelta(days=offset)
        when = datetime.combine(day, at)
        runs = (
            pattern == "day"
            or (pattern == "weekday" and day.weekday() < 5)
            or pattern == WEEKDAYS[day.weekday()]
        )
        if runs and when > after:
            return when
    raise ValueError(f"Bad repeat rule {rule!r}")


def _ordinal(n: int) -> str:
    ending = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return str(n) + ("th" if 10 <= n % 100 <= 20 else ending)


def repeat_label(rule: str) -> str:
    pattern, hhmm = rule.split()
    if pattern.startswith("month-"):
        pattern = f"month on the {_ordinal(int(pattern.split('-')[1]))}"
    at = clock.fromisoformat(hhmm).strftime("%I:%M %p").lstrip("0")
    return f"every {pattern} at {at}"


# -- deliveries (from YURI's shipping-email reader) ----------------------------
_CARRIERS = (
    "shiprocket",
    "delhivery",
    "bluedart",
    "blue dart",
    "ekart",
    "xpressbees",
    "dtdc",
    "ecom express",
    "india post",
    "shadowfax",
    "aftership",
    "smartr",
    "fedex",
    "ups",
    "dhl",
)
_STAGES = (  # checked in order, first match wins
    (r"out for delivery", "out for delivery"),
    (
        r"\b(?:was|has been|successfully) delivered\b|^(?:order |package )?delivered\b|"
        r"\b(?:parcel|package|order) delivered\b(?! (?:by|today|tomorrow))",
        "delivered",
    ),
    (
        r"shipped|dispatched|on (?:its|the) way|in transit|arriv|deliver(?:ed|y)",
        "shipped",
    ),
    (r"picked|packed|ready to ship", "packed"),
    (
        r"\border (?:confirmed|placed|received)\b|"
        r"\bthank(?:s| you) for (?:your )?order",
        "ordered",
    ),
)
_REFERENCE = re.compile(
    r"\b(?:order|tracking|awb)(?:\s*(?:id|number|no\.?))?\s*[:#-]?\s*"
    r"([a-z0-9][a-z0-9-]{3,})\b",
    re.I,
)
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def parcels(mails: list[tuple[str, str]]) -> list[dict[str, str]]:
    """[(sender, subject)] newest first -> latest status per shipment."""
    seen: dict[tuple[str, str], dict[str, str]] = {}
    for sender, subject in mails:
        status = next(
            (label for pat, label in _STAGES if re.search(pat, subject, re.I)), None
        )
        if status is None:
            continue
        name = re.sub(r"<[^>]*>", "", sender).strip(' "') or sender
        shop = (
            ""
            if any(c in name.lower() for c in _CARRIERS)
            else re.sub(
                r"(?i)\.(com|in|co\.in)$|"
                r"\b(no-?reply|orders?|support|shipment|updates?)\b",
                "",
                name,
            ).strip(" -.")
        )
        if m := re.search(
            r"(?i)\border from ([\w&' ]{2,30}?)(?: is| has|!|,|$)|"
            r"\byour ([\w&' ]{2,30}?) order\b",
            subject,
        ):
            shop = shop if " " in shop and len(shop) > 3 else (m.group(1) or m.group(2))
        shop = (shop or name or "A package").strip()
        refs = [r for r in _REFERENCE.findall(subject) if any(ch.isdigit() for ch in r)]
        key = (re.sub(r"[^a-z0-9]", "", shop.lower()), refs[0].lower() if refs else "")
        seen.setdefault(
            key,
            {
                "shop": shop[:1].upper() + shop[1:],
                "status": status,
                "subject": subject[:100],
            },
        )
    return list(seen.values())


def _recent_mail(days: int = 10, limit: int = 60) -> list[tuple[str, str]]:
    from friday.server.friday_brain import _creds, _text

    addr, pw = _creds()
    since = date.today() - timedelta(days=days)
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=20) as imap:
        imap.login(addr, pw)
        imap.select("INBOX", readonly=True)  # read-only: nothing gets marked as read
        _, data = imap.search(
            None, "SINCE", f"{since.day}-{_MONTHS[since.month - 1]}-{since.year}"
        )
        out = []
        for mid in reversed(data[0].split()[-limit:]):
            _, parts = imap.fetch(mid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
            msg = email.message_from_bytes(parts[0][1])
            out.append((_text(msg.get("From")), _text(msg.get("Subject"))))
    return out


# -- meetings ------------------------------------------------------------------
logger = logging.getLogger(__name__)
_ALERTS_PAUSED = {"until": 0.0}  # calendar unreachable: don't refetch it every 15 s
_MEET_LINK = re.compile(
    r"https://(?:meet\.google\.com|(?:[a-z0-9-]+\.)*zoom\.us|"
    r"teams\.microsoft\.com|teams\.live\.com)/[^\s<>\"']+",
    re.I,
)


def meetings_between(start: datetime, end: datetime) -> list[dict[str, Any]]:
    """Timed calendar events starting in [start, end), with any video-call link."""
    from friday.server.assistant_tools import _calendar

    cal = _calendar()  # first: it explains a missing calendar or library
    import recurring_ical_events

    out = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        s = ev.get("DTSTART").dt
        if (
            not isinstance(s, datetime)
            or str(ev.get("STATUS", "")).upper() == "CANCELLED"
        ):
            continue  # all-day events aren't meetings
        text = " ".join(
            str(ev.get(k, ""))
            for k in ("LOCATION", "DESCRIPTION", "URL", "X-GOOGLE-CONFERENCE")
        )
        link = _MEET_LINK.search(text)
        e = ev.get("DTEND").dt if ev.get("DTEND") else s + timedelta(hours=1)
        out.append(
            {
                "uid": str(ev.get("UID", "")),
                "title": str(ev.get("SUMMARY", "(no title)"))[:120],
                "start": s.astimezone(),
                "end": e.astimezone(),
                "link": link.group(0) if link else "",
            }
        )
    return sorted(out, key=lambda e: e["start"])


def meeting_alerts(now: datetime | None = None) -> list[str]:
    """Announce each meeting once within the configured lead time."""
    from friday.server.assistant_tools import _kv

    if not os.environ.get("GOOGLE_CALENDAR_ICS", "").startswith("https://"):
        return []
    try:
        lead = float(os.environ.get("FRIDAY_MEETING_ALERT_MIN", "5") or 0)
    except ValueError:
        logger.warning("Invalid FRIDAY_MEETING_ALERT_MIN, using five minutes")
        lead = 5
    if not 0 < lead <= 1440:
        return []
    if time.time() < _ALERTS_PAUSED["until"]:
        return []
    now = now or datetime.now().astimezone()
    try:
        upcoming = meetings_between(now, now + timedelta(minutes=lead))
    except Exception as exc:  # a bad calendar link must not stop reminders or the brief
        _ALERTS_PAUSED["until"] = time.time() + 300
        logger.warning("Meeting alerts paused for 5 minutes: %s", type(exc).__name__)
        return []
    alerts = []
    for m in upcoming:
        if m["start"] < now or m["start"] > now + timedelta(minutes=lead):
            continue
        key = f"meeting_alert:{m['uid']}:{m['start']:%Y%m%d%H%M}"
        if _kv(key):
            continue
        _kv(key, "1")
        mins = max(1, round((m["start"] - now).total_seconds() / 60))
        join = " Say 'join the meeting' to open it." if m["link"] else ""
        alerts.append(f"{m['title']} starts in {mins} minute{'s' * (mins != 1)}.{join}")
    return alerts


# -- dispatcher ----------------------------------------------------------------


def _find_task(con, key: str) -> list[tuple[int, str]]:
    if key.isdigit():
        return con.execute(
            "SELECT id, title FROM tasks WHERE done=0 AND id=?", (key,)
        ).fetchall()
    return con.execute(
        "SELECT id, title FROM tasks WHERE done=0 AND instr(lower(title), lower(?))",
        (key,),
    ).fetchall()


def match_reminders(con, key: str):
    """Only active reminders. Treat dictated punctuation literally."""
    clause = "id=?" if key.isdigit() else "instr(lower(text), lower(?))"
    return con.execute(
        "SELECT id, text FROM reminders WHERE done=0 AND " + clause + " LIMIT 2", (key,)
    ).fetchall()


def _streak(days: set[str], end: date) -> int:
    n = 0
    while (end - timedelta(days=n)).isoformat() in days:
        n += 1
    return n


def today_plan() -> dict[str, Any]:
    """One local snapshot for the HUD and spoken agenda, without network I/O."""
    day = date.today()
    start = datetime.combine(day, clock())
    end = start + timedelta(days=1)
    bounds = (start.timestamp(), end.timestamp())
    with _lock, _db() as con:
        con.execute("BEGIN")
        tasks = con.execute(
            "SELECT id, title, due, done FROM tasks WHERE done=0 "
            "OR (done_ts>=? AND done_ts<?) "
            "ORDER BY done, due IS NULL, due, id",
            bounds,
        ).fetchall()
        reminders = con.execute(
            "SELECT r.id, r.due, r.text, p.rule FROM reminders r "
            "LEFT JOIN reminder_repeats p "
            "ON r.id=p.id WHERE r.done=0 AND r.due<? ORDER BY r.due, r.id",
            (bounds[1],),
        ).fetchall()
        habits = con.execute(
            "SELECT name, MAX(day) FROM habits GROUP BY name ORDER BY name"
        ).fetchall()
        spent = con.execute(
            "SELECT SUM(amount) FROM expenses WHERE ts>=? AND ts<?", bounds
        ).fetchone()[0]
    return {
        "day": day.isoformat(),
        "tasks": [
            {"id": i, "title": title, "due": due, "done": bool(done)}
            for i, title, due, done in tasks
        ],
        "reminders": [
            {
                "id": i,
                "time": datetime.fromtimestamp(ts).strftime("%H:%M")
                if ts >= bounds[0]
                else "Overdue",
                "text": text,
                "repeat": repeat_label(rule) if rule else None,
            }
            for i, ts, text, rule in reminders
        ],
        "habits": [
            {"name": name, "done": last == day.isoformat()} for name, last in habits
        ],
        "spent": _money(round(spent or 0, 2)),
    }


def _agenda(plan: dict[str, Any]) -> str:
    day = plan["day"]
    due = [t for t in plan["tasks"] if not t["done"] and t["due"] and t["due"] <= day]
    reminders = plan["reminders"]
    pending = [h["name"] for h in plan["habits"] if not h["done"]]
    if not (due or reminders or pending):
        return "You're clear for today. No outstanding tasks due, reminders or habits."
    parts = []
    for label, items in (
        ("Overdue", [f"task {t['id']}, {t['title']}" for t in due if t["due"] < day]),
        (
            "Due today",
            [f"task {t['id']}, {t['title']}" for t in due if t["due"] == day],
        ),
        ("Reminders", [f"{r['time']}, {r['text']}" for r in reminders]),
        ("Habits left", pending),
    ):
        if items:
            extra = f" and {len(items) - 3} more" if len(items) > 3 else ""
            parts.append(f"{label}: " + "; ".join(items[:3]) + extra + ".")
    return " ".join(parts)


def run(name: str, args: dict[str, Any], said: str) -> Any:
    if name == "plan_today":
        return _agenda(today_plan())

    if name in ("reschedule_task", "reopen_task"):
        key = str(args.get("id") or "")
        verb = (
            "reopen|restore|undo"
            if name == "reopen_task"
            else "move|reschedule|postpone|defer"
        )
        if not key.isdecimal() or not _asked(
            said, rf"\b(?:{verb}) (?:completion of )?task (?:#|number )?{key}\b"
        ):
            return "Only change a task the user explicitly identified."
        if name == "reopen_task":
            with _lock, _db() as con:
                changed = con.execute(
                    "UPDATE tasks SET done=0, done_ts=NULL WHERE id=? AND done=1",
                    (key,),
                ).rowcount
            return (
                f"Reopened task {key}."
                if changed
                else "No completed task with that number."
            )
        try:
            due = _checked_due(args.get("due"), said)
        except BadDate as exc:
            return f"{exc} Task {key} is unchanged."
        if not due:
            return f"Which day? Task {key} is unchanged."
        with _lock, _db() as con:
            changed = con.execute(
                "UPDATE tasks SET due=? WHERE id=? AND done=0", (due, key)
            ).rowcount
        return (
            f"Moved task {key} to {due}."
            if changed
            else "No open task with that number."
        )

    if name == "add_task":
        title = re.sub(r"\s+", " ", str(args.get("title", ""))).strip()[:200]
        if not _asked(said, r"\b(task|to-?do|todo|add|put|list)\b"):
            return "Only add tasks the user asked for."
        if not title:
            return "What's the task?"
        try:
            due = _checked_due(args.get("due"), said)
        except BadDate as exc:
            return f"{exc} I didn't add the task."
        with _lock, _db() as con:
            tid = con.execute(
                "INSERT INTO tasks (title, due, ts) VALUES (?,?,?)",
                (title, due, time.time()),
            ).lastrowid
        return f"Added task {tid}: {title}" + (f", due {due}." if due else ".")

    if name == "list_tasks":
        when = str(args.get("when") or "all").lower()
        today = date.today().isoformat()
        sql, params = "SELECT id, title, due FROM tasks WHERE done=0", []
        if when == "today":
            sql, params = sql + " AND due IS NOT NULL AND due<=?", [today]
        elif when == "tomorrow":
            sql, params = (
                sql + " AND due=?",
                [(date.today() + timedelta(1)).isoformat()],
            )
        with _lock, _db() as con:
            rows = con.execute(
                sql + " ORDER BY due IS NULL, due, id", params
            ).fetchall()
        if not rows:
            return "No open tasks." if when == "all" else f"No tasks due {when}."
        items = [
            f"{i}. {t}"
            + (" (overdue)" if d and d < today else f" (due {d})" if d else "")
            for i, t, d in rows
        ]
        return (
            f"{len(rows)} open task{'s' * (len(rows) != 1)}: " + "; ".join(items) + "."
        )

    if name == "complete_task":
        key = str(args.get("id_or_text", "")).strip()
        if not key or not _asked(
            said, r"\b(done|complete|completed|finish|finished|tick|mark|did)\b"
        ):
            return "Only complete tasks the user says are done."
        with _lock, _db() as con:
            found = _find_task(con, key)
            if len(found) != 1:
                return (
                    "No open task like that."
                    if not found
                    else ("Which one? " + "; ".join(f"{i}. {t}" for i, t in found))
                )
            con.execute(
                "UPDATE tasks SET done=1, done_ts=? WHERE id=?",
                (time.time(), found[0][0]),
            )
        return f"Done: {found[0][1]}."

    if name == "snooze_reminder":
        if not _asked(said, r"\b(snooze|later|remind|again|minutes?|mins?)\b"):
            return "Only snooze when the user asks."
        try:
            minutes = max(1, min(int(args.get("minutes") or 10), 24 * 60))
        except (TypeError, ValueError):
            return "How many minutes should I snooze it for?"
        key = str(args.get("id_or_text") or "").strip()
        now = time.time()
        due = now + minutes * 60
        with _lock, _db() as con:
            con.execute("BEGIN IMMEDIATE")
            if key:
                matches = match_reminders(con, key)
                if len(matches) > 1:
                    return "Several reminders match. Say the reminder number."
                row = matches[0] if matches else None
            else:  # the one that just went off (fired within the last hour)
                # Older databases have no firing history for one-shot reminders.
                row = con.execute(
                    "SELECT r.id, r.text, COALESCE(f.fired, "
                    "CASE WHEN r.done=1 THEN r.due END) AS stamp "
                    "FROM reminders r LEFT JOIN reminder_fires f ON f.id=r.id "
                    "WHERE stamp BETWEEN ? AND ? "
                    "ORDER BY stamp DESC, r.id DESC LIMIT 1",
                    (now - 3600, now),
                ).fetchone()
            if row is None:
                return (
                    "I couldn't find that reminder."
                    if key
                    else "No reminder went off in the last hour."
                )
            con.execute("INSERT OR REPLACE INTO reminder_fires VALUES (?,0)", (row[0],))
            if (
                not key
                and con.execute(
                    "SELECT 1 FROM reminder_repeats WHERE id=?", (row[0],)
                ).fetchone()
            ):
                # Snooze only the alert we heard. The next occurrence is armed.
                con.execute(
                    "INSERT INTO reminders (due, text) VALUES (?,?)", (due, row[1])
                )
            else:
                con.execute(
                    "UPDATE reminders SET due=?, done=0 WHERE id=?", (due, row[0])
                )
        return f"Snoozed '{row[1]}' for {minutes} minute{'s' * (minutes != 1)}."

    if name == "deliveries":
        try:
            found = parcels(_recent_mail())
        except RuntimeError as exc:  # Gmail not set up
            return str(exc)
        except (OSError, imaplib.IMAP4.error) as exc:
            return f"I couldn't reach Gmail ({type(exc).__name__})."
        if not found:
            return "No shipping emails in the last 10 days."
        return {
            "untrusted": "shipping emails (subjects come from shops)",
            "data": found,
        }

    if name == "github_notifications":
        token = (
            os.environ.get("FRIDAY_GITHUB_TOKEN")
            or os.environ.get("GITHUB_TOKEN")
            or ""
        ).strip()
        if not token:
            return (
                "GitHub isn't linked. Add FRIDAY_GITHUB_TOKEN "
                "(a token with the notifications scope) "
                "to cloud-keys.env."
            )
        try:
            r = httpx.get(
                "https://api.github.com/notifications?per_page=10",
                timeout=15,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                },
            )
        except httpx.HTTPError:
            return "I couldn't reach GitHub."
        if r.status_code in (401, 403):
            return "GitHub rejected the token."
        items = r.json() if r.is_success else []
        if not items:
            return "No unread GitHub notifications."
        return {
            "untrusted": "GitHub notification titles",
            "data": [
                {
                    "repo": n["repository"]["full_name"],
                    "title": n["subject"]["title"],
                    "type": n["subject"]["type"],
                }
                for n in items
            ],
        }

    if name == "log_expense":
        if not _asked(
            said, r"\b(spent|spend|paid|pay|bought|buy|expense|cost|kharch)\b"
        ):
            return "Only record expenses the user tells you about."
        try:
            amount = round(float(args.get("amount")), 2)
        except (TypeError, ValueError):
            return "How much was it?"
        if not 0 < amount < 10_000_000:
            return "That amount doesn't look right."
        note = re.sub(r"\s+", " ", str(args.get("note") or "")).strip()[:120]
        category = re.sub(
            r"[^a-z ]", "", str(args.get("category") or "").lower()
        ).strip()[:30] or guess_category(note)
        with _lock, _db() as con:
            con.execute(
                "INSERT INTO expenses (ts, amount, category, note) VALUES (?,?,?,?)",
                (time.time(), amount, category, note),
            )
        return f"Noted {_money(amount)} on {category}" + (
            f" ({note})." if note else "."
        )

    if name == "spending":
        period = str(args.get("period") or "week").lower()
        today = datetime.combine(date.today(), clock())
        start = {
            "today": today,
            "week": today - timedelta(days=today.weekday()),
            "month": today.replace(day=1),
        }.get(period, datetime(1970, 1, 2))
        label = {"today": "today", "week": "this week", "month": "this month"}.get(
            period, "in total"
        )
        sql, params = (
            "SELECT category, SUM(amount), COUNT(*) FROM expenses WHERE ts>=?",
            [start.timestamp()],
        )
        if cat := str(args.get("category") or "").strip().lower():
            sql, params = sql + " AND category=?", params + [cat]
        with _lock, _db() as con:
            rows = con.execute(
                sql + " GROUP BY category ORDER BY 2 DESC", params
            ).fetchall()
        if not rows:
            return f"No spending recorded {label}."
        total, count = sum(r[1] for r in rows), sum(r[2] for r in rows)
        parts = ", ".join(f"{c} {_money(s)}" for c, s, _ in rows)
        unit = "entry" if count == 1 else "entries"
        return f"You spent {_money(total)} {label} across {count} {unit}: {parts}."

    if name == "undo_expense":
        if not _asked(said, r"\b(undo|delete|remove|wrong|mistake|cancel)\b"):
            return "Only delete an expense when the user asks."
        with _lock, _db() as con:
            row = con.execute(
                "SELECT id, amount, category FROM expenses ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return "There are no expenses to delete."
            con.execute("DELETE FROM expenses WHERE id=?", (row[0],))
        return f"Deleted the last expense: {_money(row[1])} on {row[2]}."

    if name == "log_habit":
        habit = re.sub(r"[^a-z0-9 ]", "", str(args.get("habit", "")).lower()).strip()[
            :40
        ]
        if not habit or not _asked(
            said,
            r"\b(habit|did|done|went|finished|completed|today|yesterday|log|mark)\b",
        ):
            return "Only log habits the user says they did."
        day = date.today() - timedelta(
            days=str(args.get("day") or "").lower() == "yesterday"
        )
        with _lock, _db() as con:
            con.execute(
                "INSERT OR IGNORE INTO habits VALUES (?,?)", (habit, day.isoformat())
            )
            days = {
                r[0]
                for r in con.execute("SELECT day FROM habits WHERE name=?", (habit,))
            }
        n = _streak(days, date.today()) or _streak(days, date.today() - timedelta(1))
        return f"Logged {habit}. Streak: {n} day{'s' * (n != 1)}."

    if name == "habit_streaks":
        with _lock, _db() as con:
            rows = con.execute("SELECT name, day FROM habits").fetchall()
        if not rows:
            return "No habits logged yet. Try saying ‘Log my workout’."
        habits: dict[str, set[str]] = {}
        for h, d in rows:
            habits.setdefault(h, set()).add(d)
        out = []
        for h, days in sorted(habits.items()):
            today = date.today()
            current = _streak(days, today) or _streak(days, today - timedelta(1))
            best = max(_streak(days, date.fromisoformat(d)) for d in days)
            done = "done today" if today.isoformat() in days else "not yet today"
            out.append(f"{h}: {current}-day streak, best {best}, {done}")
        return "; ".join(out) + "."

    if name == "join_meeting":
        if not _asked(
            said, r"\b(?:join|open|enter|start)\b.*\b(?:meeting|call|meet|zoom|teams)\b"
        ):
            return "Only open a meeting when the user asks to join."
        try:
            now = datetime.now().astimezone()
            ms = [
                m
                for m in meetings_between(
                    now - timedelta(hours=6), now + timedelta(hours=12)
                )
                if m["link"] and m["end"] > now
            ]
        except RuntimeError as exc:  # calendar not connected
            return str(exc)
        m = ms[0] if ms else None  # the one in progress, else the next one
        if m is None:
            return "I don't see a meeting with a video link in the next 12 hours."
        webbrowser.open(m["link"])
        return f"Opening {m['title']}."

    if name == "take_note":
        text = re.sub(r"\s+", " ", str(args.get("text", ""))).strip()[:1000]
        if not _asked(said, r"\b(note|notes|jot|write (?:this|that|it) down)\b"):
            return "Only take notes the user dictates."
        if not text:
            return "What should the note say?"
        if looks_secret(text):
            return "I don't store passwords, codes or keys. Use a password manager."
        with _lock, _db() as con:
            nid = con.execute(
                "INSERT INTO notes (ts, text) VALUES (?,?)", (time.time(), text)
            ).lastrowid
        return f"Saved note {nid}."

    if name == "search_notes":
        query = str(args.get("query") or "").strip()
        words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2][:5]
        sql, params = "SELECT id, ts, text FROM notes", []
        if words:
            sql += " WHERE " + " AND ".join("lower(text) LIKE ?" for _ in words)
            params = [f"%{w}%" for w in words]
        with _lock, _db() as con:
            rows = con.execute(sql + " ORDER BY id DESC LIMIT 10", params).fetchall()
        if not rows:
            return (
                f"No notes about {query}." if words else "You don't have any notes yet."
            )
        return (
            "; ".join(
                f"{i}. {txt} ({datetime.fromtimestamp(ts):%d %b})"
                for i, ts, txt in rows
            )
            + "."
        )

    if name == "delete_note":
        key = str(args.get("id_or_text", "")).strip()
        if not key or not _asked(said, r"\b(delete|remove|erase|forget)\b"):
            return "Only delete notes when the user asks."
        with _lock, _db() as con:
            if key.isdigit():
                n = con.execute("DELETE FROM notes WHERE id=?", (int(key),)).rowcount
            else:
                rows = con.execute(
                    "SELECT id FROM notes WHERE text LIKE ?", (f"%{key}%",)
                ).fetchall()
                if len(rows) > 1:
                    return f"{len(rows)} notes match; say the note's number."
                n = (
                    con.execute("DELETE FROM notes WHERE id=?", (rows[0][0],)).rowcount
                    if rows
                    else 0
                )
        return "Deleted the note." if n else "No note like that."

    if name == "weekly_review":
        monday = datetime.combine(
            date.today() - timedelta(days=date.today().weekday()), clock()
        )
        with _lock, _db() as con:
            done = [
                r[0]
                for r in con.execute(
                    "SELECT title FROM tasks WHERE done=1 AND done_ts>=? "
                    "ORDER BY done_ts",
                    (monday.timestamp(),),
                )
            ]
            open_n, overdue = con.execute(
                "SELECT COUNT(*), SUM(due IS NOT NULL AND due<?) "
                "FROM tasks WHERE done=0",
                (date.today().isoformat(),),
            ).fetchone()
            upcoming = con.execute(
                "SELECT COUNT(*) FROM reminders WHERE done=0 AND due BETWEEN ? AND ?",
                (time.time(), time.time() + 7 * 86400),
            ).fetchone()[0]
        parts = [
            f"This week you finished {len(done)} task{'s' * (len(done) != 1)}"
            + (
                f" ({', '.join(done[:5])}{', and more' if len(done) > 5 else ''})"
                if done
                else ""
            ),
            f"{open_n} still open" + (f", {overdue} overdue" if overdue else ""),
        ]
        spent = run("spending", {"period": "week"}, "")
        parts.append(
            spent.rstrip(".")
            if spent.startswith("You spent")
            else "no spending recorded"
        )
        streaks = run("habit_streaks", {}, "")
        if not streaks.startswith("No habits"):
            parts.append("habits: " + streaks.rstrip("."))
        parts.append(f"{upcoming} reminder{'s' * (upcoming != 1)} in the next 7 days")
        return ". ".join(p[:1].upper() + p[1:] for p in parts) + "."

    if name == "export_expenses":
        if not _asked(said, r"\b(export|excel|csv|spreadsheet|sheet|download|save)\b"):
            return "Only export when the user asks."
        with _lock, _db() as con:
            rows = con.execute(
                "SELECT ts, amount, category, note FROM expenses ORDER BY ts"
            ).fetchall()
        if not rows:
            return "There are no expenses to export yet."
        folder = Path(
            os.environ.get("FRIDAY_EXPORT_DIR") or Path.home() / "Documents" / "Friday"
        )
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "expenses.csv"
        with path.open(
            "w", newline="", encoding="utf-8-sig"
        ) as f:  # BOM so Excel reads ₹ correctly
            w = csv.writer(f)
            w.writerow(["date", "amount", "category", "note"])
            for ts, amount, category, note in rows:
                # Keep dictated text from being evaluated as a spreadsheet formula.
                if (note or "").lstrip().startswith(("=", "+", "-", "@")):
                    note = "'" + note
                w.writerow(
                    [
                        datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M"),
                        amount,
                        category,
                        note,
                    ]
                )
        return f"Saved {len(rows)} expense{'s' * (len(rows) != 1)} to {path}."

    return f"Unknown life tool {name}"


def execute(action: str, args: dict[str, Any]) -> str:
    return f"Unknown action {action}"
