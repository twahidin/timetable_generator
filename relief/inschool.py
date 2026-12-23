"""A teacher's scheduled hours, the times they are in school: which slot applies on a date, whether they are in for a whole
stretch of time, and the record of who was asked, what they sent and what the relief team confirmed. No Flask. The rules are pure:
only the record functions, at the end, touch a file (DATA/relief/school_hours.json).

slot = dict(kind="school" | "out" | "in", start="07:30" | "", end="13:00" | ""): start and end only for "in", "" = the start / end of school
hours = dict(two=False, week={"Mon": slot, ... "Fri": slot}, dates={"2027-02-16": slot}), with two: keys "Odd Mon" ... "Even Fri"
settings["in_hours"] = dict(people={teacher name: {term id: hours}}, unread=False), the confirmed hours only
entry = dict(asked=dict(by, at), sent=dict(hours, by, at) | None, confirmed=dict(hours, by, at) | None, back=dict(note, by, at) | None,
             change=dict(note, by, at) | None, opened=dict(by, at) | None, kept=dict(by, at) | None)
file = {"people": {teacher name: {term id: entry}}}
"""
import copy, datetime, json, os, re, threading

import store
from relief import calendar as _calendar

KINDS = ("school", "out", "in")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
UNREAD = "The hours could not be read. Reload the page and try again."
_TIME = re.compile(r"\A([01]\d|2[0-3]):[0-5]\d\Z", re.ASCII)
_ISO = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z", re.ASCII)
PATH = os.path.join(store.DATA, "relief", "school_hours.json")
_LOCK = threading.Lock()
DAMAGED = "The scheduled hours could not be read. Tell the timetable committee."
NOT_ASKED = "The relief team has not asked for these hours."
LOCKED = "Your hours are with the relief team. Ask to change them first."
MOVED = "These hours were changed while you were looking. Check them again."
NOT_WAITING = "These hours are not waiting to be confirmed."
MAX_NOTE = 300


def _keys(two): return [f"{w} {d}" for w in ("Odd", "Even") for d in WEEKDAYS] if two else list(WEEKDAYS)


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
    out = dict(two=both, week={k: _clean_slot(week.get(k, _slot()), k) for k in _keys(both)}, dates={})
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


def slot_words(slot) -> str:
    """a stored slot as people read it"""
    slot = _sound(slot)
    if slot["kind"] != "in": return "Not in" if slot["kind"] == "out" else "School hours"
    a, b = slot["start"], slot["end"]
    return f"In {a} to {b}" if a and b else f"In from {a}" if a else f"In until {b}"


def with_hours(settings, name, term_id, hours) -> dict:
    """a copy of settings in which these count as name's confirmed hours for the term; settings itself is not changed"""
    out = copy.deepcopy(settings)
    was = _in(out, "in_hours")
    people = _in(was, "people")
    people[name] = dict(_in(people, name), **{term_id: copy.deepcopy(hours)})
    out["in_hours"] = dict(people=people, unread=was.get("unread", False))
    return out


# ------------------------------------------------------------------------------------------------ the record

def _sound_hours(h) -> bool:
    """stored hours can be read right through: every weekday there, every slot and date"""
    if not (isinstance(h, dict) and isinstance(h.get("two"), bool) and isinstance(h.get("week"), dict) and isinstance(h.get("dates"), dict)): return False
    return (all(k in h["week"] for k in _keys(h["two"])) and all(_date(k) for k in h["dates"])
            and all(_sound(v) is not None for v in (*h["week"].values(), *h["dates"].values())))


def _stamp(v) -> bool:
    if not (isinstance(v, dict) and isinstance(v.get("by"), str) and isinstance(v.get("at"), str)): return False
    try: datetime.datetime.fromisoformat(v["at"])
    except ValueError: return False
    return True


def _noted(v) -> bool: return _stamp(v) and isinstance(v.get("note"), str)


def _held(v) -> bool: return _stamp(v) and _sound_hours(v.get("hours"))


_PARTS = dict(asked=_stamp, sent=_held, confirmed=_held, back=_noted, change=_noted, opened=_stamp, kept=_stamp)


def _sound_file(data) -> bool:
    """the whole record is as it was written: one damaged part must never read as a teacher in school all day"""
    if not (isinstance(data, dict) and isinstance(data.get("people"), dict)): return False
    for name, terms in data["people"].items():
        if not (name and isinstance(terms, dict) and terms): return False
        for term_id, e in terms.items():
            if not (term_id and isinstance(e, dict) and all(k in e for k in _PARTS) and e["asked"] is not None): return False
            if not all(e[k] is None or ok(e[k]) for k, ok in _PARTS.items()): return False
    return True


def _load():
    """(the file as it is, whether it cannot be read); no file yet is an empty record"""
    try:
        with open(PATH, encoding="utf-8") as f: data = json.load(f)
    except FileNotFoundError: return dict(people={}), False
    except (OSError, ValueError, RecursionError): return dict(people={}), True
    return (data, False) if _sound_file(data) else (dict(people={}), True)


def read():
    """(people: {name: {term id: entry}}, unread): a damaged file gives ({}, True), never a part of what it holds"""
    data, unread = _load()
    return data["people"], unread


def confirmed() -> dict:
    """settings["in_hours"]: the confirmed hours only"""
    people, unread = read()
    found = {name: {t: e["confirmed"]["hours"] for t, e in terms.items() if e["confirmed"]} for name, terms in people.items()}
    return dict(people={name: terms for name, terms in found.items() if terms}, unread=unread)


def waiting(entry) -> bool:
    """hours are sent, and neither sent back nor opened for changes since"""
    return bool(entry["sent"]) and not entry["back"] and not entry["opened"]


def may_send(entry) -> bool:
    """the teacher may send: nothing sent or confirmed yet, or sent back, or opened. Else the hours are locked"""
    return bool(entry["back"] or entry["opened"]) or not (entry["sent"] or entry["confirmed"])


def _change(act):
    """act(people) under the lock, then the file written; a file that cannot be read is left as it is"""
    with _LOCK:
        data, unread = _load()
        if unread: raise ValueError(DAMAGED)
        before = copy.deepcopy(data)
        out = act(data["people"])
        if data != before:
            if not _sound_file(data): raise ValueError(UNREAD)     # never write what read() would call damaged
            os.makedirs(os.path.dirname(PATH), exist_ok=True)
            store.write_json(PATH, data)
        return out


def _on(name, term_id, act):
    """act(entry) on the entry of someone asked, as _change does"""
    def found(people):
        entry = people.get(name, {}).get(term_id)
        if entry is None: raise ValueError(NOT_ASKED)
        return act(entry)
    return _change(found)


def _note(note, empty) -> str:
    note = note.strip() if isinstance(note, str) else ""
    if not note: raise ValueError(empty)
    if len(note) > MAX_NOTE: raise ValueError(f"Keep it under {MAX_NOTE} characters.")
    try: note.encode("utf-8")                    # half of a pair, "\ud800": the file could not be written
    except UnicodeEncodeError: raise ValueError("The note has a character that cannot be saved. Type it again.")
    return note


def ask(names, term_id, by, at) -> list:
    """asks each name for the term's hours -> those newly asked; someone asked already keeps their record"""
    names = list(dict.fromkeys(names))
    if not (term_id and isinstance(term_id, str) and all(n and isinstance(n, str) for n in names)): raise ValueError("Choose a teacher and a term.")
    def act(people):
        new = [n for n in names if term_id not in people.get(n, {})]
        for n in new:
            people.setdefault(n, {})[term_id] = dict(dict.fromkeys(_PARTS), asked=dict(by=by, at=at))
        return new
    return _change(act)


def _put(entry, hours, by, at):
    """hours as the new sent; its stamp is always later than the one it replaces, since confirm compares them"""
    if entry["sent"]:
        was = datetime.datetime.fromisoformat(entry["sent"]["at"])
        if datetime.datetime.fromisoformat(at) <= was: at = (was + datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
    entry.update(sent=dict(hours=copy.deepcopy(hours), by=by, at=at), back=None, change=None, opened=None, kept=None)


def _sent_at(entry):
    """the stamp of the hours sent, None for none: what the page showed is held against it"""
    return entry["sent"]["at"] if entry["sent"] else None


def send(name, term_id, hours, by, at):
    """the teacher's own hours, as clean() gave them; they are locked once sent"""
    def act(entry):
        if not may_send(entry): raise ValueError(LOCKED)
        _put(entry, hours, by, at)
    _on(name, term_id, act)


def fill_in(name, term_id, hours, sent_at, by, at):
    """the team's: locked or not, these replace what was sent and wait to be confirmed like any other. sent_at: the stamp of the sent
    hours the team was shown, None for none; refused when the record holds others now"""
    def act(entry):
        if _sent_at(entry) != sent_at: raise ValueError(MOVED)
        _put(entry, hours, by, at)
    _on(name, term_id, act)


def ask_change(name, term_id, note, by, at):
    """the teacher asks for locked hours to be opened; nothing in force changes"""
    note = _note(note, "Say what will change.")
    def act(entry):
        if may_send(entry): raise ValueError("You can change your hours now: change them and send them.")
        entry.update(change=dict(note=note, by=by, at=at), kept=None)
    _on(name, term_id, act)


def open_up(name, term_id, by, at):
    """the team lets the hours be changed, asked or not; what was sent stays in the form but is no longer waiting. Hours open already
    (may_send) stay as they are, with no new stamp: the teacher is told once. A request still standing on them is answered.
    -> whether they were opened now"""
    def act(entry):
        locked = not may_send(entry)
        if locked: entry.update(opened=dict(by=by, at=at), kept=None)
        entry.update(change=None)
        return locked
    return _on(name, term_id, act)


def keep(name, term_id, by, at):
    """the team turns down a request to change: the hours stay locked"""
    def act(entry):
        if not entry["change"]: raise ValueError("There is no request to change these hours.")
        entry.update(change=None, kept=dict(by=by, at=at))
    _on(name, term_id, act)


def _shown(entry, sent_at):
    """refuses unless the hours waiting are the ones sent at sent_at, those the team looked at"""
    if not waiting(entry): raise ValueError(NOT_WAITING)
    if entry["sent"]["at"] != sent_at: raise ValueError(MOVED)


def confirm(name, term_id, sent_at, by, at):
    """the hours sent at sent_at come into force; a request to change them stays standing"""
    def act(entry):
        _shown(entry, sent_at)
        entry.update(confirmed=dict(hours=entry["sent"]["hours"], by=by, at=at), sent=None, back=None, opened=None)
    _on(name, term_id, act)


def send_back(name, term_id, sent_at, note, by, at):
    """the hours sent at sent_at go back with a note; the teacher's form keeps them, the confirmed hours stay in force, and a
    request to change is answered by it: they can change them now"""
    note = _note(note, "Say what to change.")
    def act(entry):
        _shown(entry, sent_at)
        entry.update(back=dict(note=note, by=by, at=at), change=None)
    _on(name, term_id, act)


def remove(name, term_id, sent_at):
    """takes name off the term's list, confirmed hours and all. sent_at: as in fill_in; refused when the record holds other sent hours
    now, which nobody has seen"""
    def act(people):
        if term_id not in people.get(name, {}): raise ValueError(NOT_ASKED)
        if _sent_at(people[name][term_id]) != sent_at: raise ValueError(MOVED)
        del people[name][term_id]
        if not people[name]: del people[name]
    _change(act)
