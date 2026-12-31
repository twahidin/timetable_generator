"""Absences with no relief: the EAS staff's (the role Executive, with no lessons on the published timetable), and anybody else's while
they have nothing to cover then (taught: True; relief/awaylessons.py). Nothing is ever arranged for one, so it is kept apart from the relief requests (relief/absences.py), and no count, pick, report or answer of relief
can come across it. The lead's designs: docs/superpowers/specs/2026-12-31-eas-absence-form-design.md and 2026-12-31-daily-absence-email-design.md.

One is DATA/relief/away/<id>.json: dict(id, teacher, dates: the days as ISO dates, a long leave as its weekdays; start, end: "HH:MM",
or None for the whole day; reason, reason_text, remarks, reporting_officer, by, at, changed_at, changes: what it was before each,
[dict(at, by, why, dates, start, end)], cancelled: dict(at, by, why) or None). Every write holds absences._LOCK. who is a heads.Who:
the person themselves, their reporting officer and the relief team submit; they and whoever entered it change it; heads.may_read says
who reads why (view), one rule for both kinds."""
import datetime, logging, os, re, secrets

import store
from accounts import people as _accounts
from relief import absences as _absences
from relief import awaylessons as _awaylessons
from relief import lessons as _lessons
from relief import settings as _settings

DIR = os.path.join(store.DATA, "relief", "away")
MOST_DAYS, MOST_MONTHS = 20, 6
WRONG = _absences.WRONG
DAYS = f"Choose up to {MOST_DAYS} days, today or later."
RANGE = "Choose a first and a last day, today or later."
TOO_LONG = f"A leave can be at most {MOST_MONTHS} months long."
WEEKDAYS = "Choose days from Monday to Friday."
TIMES = "Choose a time from and a later time to."
REASON = "Choose a reason; for Other, say why in a line."
OFFICER = "Choose your reporting officer."
TWICE = "{name} has an absence then already: change that one."
NOTHING = "Nothing was changed."
HAS_LESSONS = "There are lessons or duties to cover then: ask for relief instead."
HAS_NOW = "There are lessons or duties to cover then. Cancel this absence and ask for relief."
NOT_SCHOOL = "{day} is not a school day in the calendar."
NO_TIMETABLE = "The timetable is not published yet. Try again later."
NOT_RO = "You can submit an absence only for staff you are the reporting officer of."
STALE = (_absences.LOOKED, _absences.CANCELLED, _absences.PAST_ABSENCE)          # refused because it is not what the page showed: read it again
_log = logging.getLogger("relief.away")
_odd = set()
_HM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


# ---- the store
def _path(id):
    id = str(id)
    if not id.isascii() or not id.isalnum(): raise ValueError(WRONG)
    return os.path.join(DIR, f"{id}.json")


def _whole(r, id) -> bool:
    """r is a record as _save keeps one: whoever reads one may take its fields as they are"""
    text = lambda v: isinstance(v, str) and v != ""
    def days(v):
        try: return isinstance(v, list) and v != [] and all(_date(d) for d in v)
        except ValueError: return False
    if not isinstance(r, dict) or r.get("id") != id or not all(text(r.get(k)) for k in ("teacher", "by", "at")) or not days(r.get("dates")): return False
    if not all(r.get(k) is None or isinstance(r[k], str) for k in ("start", "end", "reason", "reason_text", "remarks", "reporting_officer", "changed_at")): return False
    steps = r.get("changes") or []
    return isinstance(steps, list) and all(isinstance(c, dict) and text(c.get("at")) and days(c.get("dates")) for c in steps) \
        and (r.get("cancelled") is None or (isinstance(r["cancelled"], dict) and text(r["cancelled"].get("at"))))


def load(id):
    """the record, or None; one that is not whole is passed over, and logged once: it may not stop a page for everybody"""
    try: r = store.read_json(_path(id), None)
    except ValueError: return None
    if r is None or _whole(r, str(id)): return r
    if id not in _odd: _odd.add(id); _log.warning("an absence with no relief is not as it should be: %s", id)
    return None


def all_records() -> list:
    """the newest first"""
    got = [load(f[:-5]) for f in os.listdir(DIR) if f.endswith(".json")] if os.path.isdir(DIR) else []
    return sorted((r for r in got if r), key=lambda r: r["at"], reverse=True)


def unread() -> int:
    """how many files here all_records passes over"""
    return sum(load(f[:-5]) is None for f in os.listdir(DIR) if f.endswith(".json")) if os.path.isdir(DIR) else 0


def _save(r):
    global _seen
    os.makedirs(DIR, exist_ok=True)
    store.write_json(_path(r["id"]), r)
    _seen = (None, [])


_seen = (None, [])          # (the folder as it was, time_off of it): asked for every person of every lesson, so read once until a file comes, goes or changes


def time_off() -> list:
    """the absences of people who teach (taught), not cancelled, as relief's own records say when somebody is away: dict(teacher, dates,
    periods, lessons: none). They are nobody's relief, and are not in relief's records: whoever asks who is away adds these (free,
    day, morning, exams.relief_links)"""
    global _seen
    try: now = (DIR, os.stat(DIR).st_mtime_ns)
    except OSError: return []
    if _seen[0] != now:
        _seen = (now, [dict(id=r["id"], teacher=r["teacher"], dates=r["dates"], periods=r.get("periods"), lessons=[]) for r in all_records()
                       if r.get("taught") and not r.get("cancelled") and r.get("periods") != []])
    return _seen[1]


# ---- whose
def eas(pub, data=None) -> list:
    """the EAS staff, by name: Executives who teach nothing on the published timetable"""
    return sorted(p["name"] for p in _accounts.staff(pub, data) if is_eas(p))


def is_eas(p) -> bool:
    return bool(p) and p.get("group") == "executive" and not p.get("teaches") and not p.get("off")


def own_form(p, pub) -> bool:
    """Submit absence is p's own form: EAS staff, and school leaders, HODs and SHs who teach nothing on the published timetable"""
    return is_eas(p) or (bool(pub and p) and p.get("group") in _accounts.MANAGEMENT and not p.get("teaches") and not p.get("off"))


def with_no_lessons(pub, data=None) -> list:
    """whose own form it is, by name"""
    return sorted(p["name"] for p in _accounts.staff(pub, data) if own_form(p, pub))


def _nothing_to_cover(p, data, dates, start, end, pub, links, no):
    """dates, once it is known that p has nothing to cover then; no: the sentence when they have. For somebody who teaches they are
    school days: of a first and last day, those in between; one chosen that is not is refused"""
    if is_eas(p): return dates
    if not pub: raise ValueError(NO_TIMETABLE)
    settings, today = _settings.load(pub), _lessons.today().isoformat()
    if not own_form(p, pub):
        off = [d for d in dates if d >= today and not _awaylessons.is_school_day(pub, settings, d)]
        if off and data.get("first") is None: raise ValueError(NOT_SCHOOL.format(day=_absences._say(datetime.date.fromisoformat(off[0]))))
        dates = [d for d in dates if d not in off]
        if not any(d >= today for d in dates): raise ValueError(NOT_SCHOOL.format(day=_absences._say(datetime.date.fromisoformat(off[0]))))
    ahead, records = [d for d in dates if d >= today], _absences.all_records()
    if any(r.get("teacher") == p["name"] and not r.get("cancelled") and not r.get("exams") and r.get("periods") is None and set(ahead) & set(r.get("dates") or []) for r in records):
        raise ValueError(TWICE.format(name=p["name"]))                    # a relief request for the whole of that day says it already
    if _awaylessons.dates_to_cover(p["name"], ahead, start, end, pub, settings, links, records): raise ValueError(no)
    return dates


# ---- what is sent
def _date(v):
    if not isinstance(v, str): raise ValueError
    return datetime.date.fromisoformat(v)


def _months_on(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    first = datetime.date(d.year + y, m + 1, 1)
    last = (first.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
    return first.replace(day=min(d.day, last.day))


def _dates(data, today, had=()):
    """the days as sorted ISO dates, from dates (up to MOST_DAYS) or first and last. had: the days it has now; those already past stay,
    and only they may be past"""
    past = {d for d in had if d < today.isoformat()}
    if data.get("first") is not None or data.get("last") is not None:
        try: a, b = _date(data.get("first")), _date(data.get("last"))
        except ValueError: raise ValueError(RANGE)
        if b < a or b < today or (a < today and a.isoformat() not in past): raise ValueError(RANGE)
        if b > _months_on(a, MOST_MONTHS): raise ValueError(TOO_LONG)
        days = [a + datetime.timedelta(days=i) for i in range((b - a).days + 1)]
        days = [d for d in days if d.weekday() < 5 and (d >= today or d.isoformat() in past)]
        if not any(d >= today for d in days): raise ValueError(WEEKDAYS)
    else:
        v = data.get("dates")
        try: days = [_date(x) for x in v] if isinstance(v, list) and v else None
        except ValueError: days = None
        if not days or any(d < today and d.isoformat() not in past for d in days) or len({d for d in days if d >= today}) > MOST_DAYS or all(d < today for d in days): raise ValueError(DAYS)
        if any(d.weekday() > 4 for d in days): raise ValueError(WEEKDAYS)
    return sorted({d.isoformat() for d in days} | past)


def _times(data):
    a, b = data.get("start") or None, data.get("end") or None
    if a is None and b is None: return None, None
    if not all(isinstance(x, str) and _HM.fullmatch(x) for x in (a, b)) or a >= b: raise ValueError(TIMES)
    return a, b


def _line(v, most, no):
    v = v if v is not None else ""
    if not isinstance(v, str) or len(v.strip()) > most: raise ValueError(no)
    return v.strip()


def _no_twice(r):
    """refused when another absence of theirs is on one of its days still to come, at the same time"""
    a, b, today = r["start"] or "00:00", r["end"] or "24:00", _lessons.today().isoformat()
    days = {d for d in r["dates"] if d >= today}
    for o in all_records():
        if o["id"] == r["id"] or o.get("teacher") != r["teacher"] or o.get("cancelled") or not days & set(o.get("dates") or []): continue
        if a < (o.get("end") or "24:00") and (o.get("start") or "00:00") < b: raise ValueError(TWICE.format(name=r["teacher"]))


def new(data, pub, who, links=None) -> dict:
    """the absence, saved, by who.me: for themselves (teacher left out or their own name) or for somebody of theirs. Its hours are start and
    end, or periods as a relief request has them. links: what approved exams and events mean (exams.relief_links), or None"""
    if not isinstance(data, dict): raise ValueError(WRONG)
    people = _accounts.staff(pub)
    name = data.get("teacher") or who.me
    p = next((p for p in people if p["name"] == name), None)
    if p is None: raise ValueError(WRONG)
    if not who.may_submit_for(name): raise PermissionError(NOT_RO)
    if p["off"]: raise ValueError(WRONG)
    dates, (start, end) = _dates(data, _lessons.today()), _awaylessons.hours_of(pub, data["periods"]) if data.get("periods") is not None else _times(data)
    reason, text = data.get("reason"), _line(data.get("reason_text"), 200, REASON)
    if reason not in _absences.REASONS or (reason == "Other" and not text): raise ValueError(REASON)
    remarks = _line(data.get("remarks"), 300, "Keep the remarks under 300 characters.")
    here = {x["name"] for x in people if not x["off"]} - {name}
    officer = who.officer(name) or data.get("reporting_officer") or ""
    if not isinstance(officer, str) or officer not in here:
        if name == who.me: raise ValueError(OFFICER)
        officer = ""
    with _absences._LOCK:
        dates = _nothing_to_cover(p, data, dates, start, end, pub, links, HAS_LESSONS)
        r = dict(id=secrets.token_hex(6), teacher=name, dates=dates, start=start, end=end, reason=reason, reason_text=text if reason == "Other" else "", remarks=remarks,
                 reporting_officer=officer, by=who.me, at=_absences._now(), changed_at=None, changes=[], cancelled=None)
        if not is_eas(p): r.update(taught=True, periods=_awaylessons.periods_of(pub, start, end))
        _no_twice(r)
        _save(r)
    return r


def may_change(r, who) -> bool:
    """who may change or cancel it, days apart: the person, whoever entered it, the relief team"""
    return who.team or who.me in (r.get("teacher"), r.get("by"))


def live(r) -> bool:
    """it is not cancelled and its last day is not over"""
    return not r.get("cancelled") and bool(r.get("dates")) and max(r["dates"]) >= _lessons.today().isoformat()


def _editable(id, who, seen):
    """seen: how many changes it had when the page showed it (None: not said)"""
    r = load(id)
    if r is None or not may_change(r, who): raise PermissionError(_absences.NOT_YOURS)
    if r.get("cancelled"): raise ValueError(_absences.CANCELLED)
    if not live(r): raise ValueError(_absences.PAST_ABSENCE)
    if seen is not None and seen != len(r.get("changes") or []): raise ValueError(_absences.LOOKED)
    return r


def change(id, data, who, pub=None, links=None) -> dict:
    """other days or times; the days already past stay"""
    if not isinstance(data, dict): raise ValueError(WRONG)
    why = _line(data.get("why"), 200, _absences.WHY_LONG)
    with _absences._LOCK:
        r = _editable(id, who, data.get("seen"))
        dates, (start, end) = _dates(data, _lessons.today(), r["dates"]), _times(data)
        p = next((p for p in _accounts.staff(pub) if p["name"] == r["teacher"]), None)
        if r.get("taught") and p: dates = _nothing_to_cover(p, data, dates, start, end, pub, links, HAS_NOW)
        if (dates, start, end) == (r["dates"], r["start"], r["end"]): raise ValueError(NOTHING)
        at = _absences._now()
        r["changes"] = (r.get("changes") or []) + [dict(at=at, by=who.me, why=why, dates=r["dates"], start=r["start"], end=r["end"])]
        r.update(dates=dates, start=start, end=end, changed_at=at)
        if r.get("taught"): r["periods"] = _awaylessons.periods_of(pub, start, end)
        _no_twice(r)
        _save(r)
    return r


def cancel(id, why, who, seen=None) -> dict:
    """the whole of it, for a reason or none"""
    why = _line(why, 200, _absences.WHY_LONG)
    with _absences._LOCK:
        r = _editable(id, who, seen)
        r["cancelled"] = dict(at=_absences._now(), by=who.me, why=why)
        _save(r)
    return r


def view(r, who) -> dict:
    """as it is sent to who.me: without why, chosen or typed, for whoever may not read it, who gets private: True"""
    v = dict(r, eas=True, may_change=live(r) and may_change(r, who))
    if who.may_read(r): return v
    bare = lambda d: {k: x for k, x in d.items() if k != "why"} if isinstance(d, dict) else d
    for k in ("reason", "reason_text", "remarks"): v.pop(k, None)
    return dict(v, private=True, changes=[bare(c) for c in v.get("changes") or []], cancelled=bare(v.get("cancelled")))


def rename(moves) -> int:
    """people whose names changed at a publish (moves: {old: new}) -> how many records changed"""
    n = 0
    with _absences._LOCK:
        for r in all_records():
            new = dict(r, **{k: moves.get(r.get(k), r.get(k)) for k in ("teacher", "by", "reporting_officer") if r.get(k)})
            if new == r: continue
            try: _save(new); n += 1
            except OSError as e: _log.error("an absence with no relief could not be renamed (%s)", type(e).__name__)
    return n


# ---- in words (its days: words.days)
def times(r) -> str:
    return f"{r['start']} to {r['end']}" if r.get("start") else "whole day"
