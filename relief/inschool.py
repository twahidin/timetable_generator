"""A teacher's scheduled hours, the times they are in school: which slot applies on a date, and whether they are in for a whole
stretch of time. Pure: no Flask, no files.

slot = dict(kind="school" | "out" | "in", start="07:30" | "", end="13:00" | ""): start and end only for "in", "" = the start / end of school
hours = dict(two=False, week={"Mon": slot, ... "Fri": slot}, dates={"2027-02-16": slot}), with two: keys "Odd Mon" ... "Even Fri"
settings["in_hours"] = dict(people={teacher name: {term id: hours}}, unread=False), the confirmed hours only
"""
import copy, datetime, re

from relief import calendar as _calendar

KINDS = ("school", "out", "in")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
UNREAD = "The hours could not be read. Reload the page and try again."
_TIME = re.compile(r"\A([01]\d|2[0-3]):[0-5]\d\Z")
_ISO = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")


def _slot(kind="school", start="", end=""): return dict(kind=kind, start=start, end=end)


def _nice(date) -> str: return f"{date:%a} {date.day} {date:%b}"


def _date(iso):
    """the date of a text like 2027-02-16; None for any other"""
    if not (isinstance(iso, str) and _ISO.match(iso)): return None
    try: return datetime.date.fromisoformat(iso)
    except ValueError: return None


def date_why(iso, term, cal, days) -> str:
    """the sentence why a different date cannot be given for term, "" when it can"""
    date = _date(iso)
    if date is None: return f"{iso} is not a date."
    if not term["start"] <= iso <= term["end"]: return f"{_nice(date)} is not in {term['name']}."
    if _calendar.school_day(cal, days, date) is None: return f"{_nice(date)} is not a school day in the calendar."
    return ""


def _clean_slot(slot, on) -> dict:
    """slot as it is kept; on names its day for the sentence. "in" with neither time is school hours"""
    if not isinstance(slot, dict) or slot.get("kind") not in KINDS: raise ValueError(UNREAD)
    if slot["kind"] != "in": return _slot(slot["kind"])
    start, end = slot.get("start", ""), slot.get("end", "")
    for v in (start, end):
        if not isinstance(v, str): raise ValueError(UNREAD)
        if v and not _TIME.match(v): raise ValueError(f"On {on}, {v} is not a time like 15:00.")
    if start and end and start >= end: raise ValueError(f"On {on}, the from time must be before the to time.")
    return _slot("in", start, end) if start or end else _slot()


def clean(hours, term, cal, days, two, keep=()) -> dict:
    """hours as they are kept, every weekday filled in; ValueError(one sentence) on the first thing wrong. days: the published
    model's. two: the timetable has odd and even weeks. keep: dates already on record, taken whether or not they are still
    school days of term"""
    if not isinstance(hours, dict): raise ValueError(UNREAD)
    both, week, dates = hours.get("two", False), hours.get("week", {}), hours.get("dates", {})
    if not (isinstance(both, bool) and isinstance(week, dict) and isinstance(dates, dict)): raise ValueError(UNREAD)
    if both and not two: raise ValueError("The timetable has no odd and even weeks.")
    keys = [f"{w} {d}" for w in ("Odd", "Even") for d in WEEKDAYS] if both else WEEKDAYS
    out = dict(two=both, week={k: _clean_slot(week.get(k, _slot()), k) for k in keys}, dates={})
    for iso, slot in dates.items():
        date = _date(iso)
        if date is None or iso not in keep:
            why = date_why(iso, term, cal, days)
            if why: raise ValueError(why)
        out["dates"][iso] = _clean_slot(slot, _nice(date))
    return out


def slot_on(hours, cal, date) -> dict:
    """the slot of hours that applies on date: the different date if there is one, else the weekday of that week by the
    calendar. A day the hours say nothing of is school hours"""
    iso = date.isoformat()
    if iso in hours["dates"]: return hours["dates"][iso]
    if date.weekday() > 4: return _slot()
    day = WEEKDAYS[date.weekday()]
    if hours.get("two"): day = f"{_calendar.odd_even(cal, date)} {day}"
    return hours["week"].get(day, _slot())


def _sound(slot):
    """a stored slot with all three keys (only "in" has times, "" when left out); None when it cannot be read"""
    if not isinstance(slot, dict) or slot.get("kind") not in KINDS: return None
    if slot["kind"] != "in": return _slot(slot["kind"])
    start, end = slot.get("start", ""), slot.get("end", "")
    if not all(v == "" or (isinstance(v, str) and _TIME.match(v)) for v in (start, end)): return None
    return _slot("in", start, end)


def _in(d, key) -> dict:
    """d[key] when d and it are both dicts, else an empty one"""
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, dict) else {}


def of(settings, name, date):
    """the slot of name's confirmed hours on date; None when there are none for the term of date, or they cannot be read"""
    term = _calendar.term_of(_in(settings, "calendar"), date)
    if term is None or not term.get("id"): return None
    hours = _in(_in(_in(_in(settings, "in_hours"), "people"), name), term["id"])
    if not (isinstance(hours.get("week"), dict) and isinstance(hours.get("dates"), dict)): return None
    return _sound(slot_on(hours, settings["calendar"], date))


def why_out(slot, start, end) -> str:
    """why the slot does not have someone in for all of start to end (minutes after midnight); "" when it does"""
    if slot["kind"] == "out": return "Not in school that day"
    if slot["kind"] != "in": return ""
    a, b = slot["start"], slot["end"]
    mins = lambda v: int(v[:2]) * 60 + int(v[3:])
    if (not a or mins(a) <= start) and (not b or end <= mins(b)): return ""
    said = f"{a} to {b}" if a and b else f"from {a}" if a else f"until {b}"
    return f"Not in school then (in {said})"


def with_hours(settings, name, term_id, hours) -> dict:
    """a copy of settings in which these count as name's confirmed hours for the term; settings itself is not changed"""
    out = copy.deepcopy(settings)
    was = _in(out, "in_hours")
    people = _in(was, "people")
    people[name] = dict(_in(people, name), **{term_id: copy.deepcopy(hours)})
    out["in_hours"] = dict(people=people, unread=was.get("unread", False))
    return out
