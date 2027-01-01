"""What a person wants of the paper times, kept with the exam: what a wish is, its plain words, which papers it is for and
whether it holds. Pure: reads no files. A wish names a level, subject or paper by its words, never by an id, so it still
stands after the paper list is uploaded again. Make-up papers are never meant by one."""
import datetime
import math
import re
import secrets

from exams import days as _days
from exams import papers as _papers

WRONG = "Check the wish and try again."
WHICH = "Say which papers this is for."
A_DAY = "Pick at least one day."
A_TIME = "Give a time such as 08:00."
A_DATE = "Give a date such as 2026-10-05."
TOO_LONG = "Keep it under 120 characters."
MOST, LONGEST, FAR = 60, 120, 14                       # wishes in an exam, letters in a name, days apart
KINDS = ("days", "before", "after", "early", "start", "apart")
RULES = ("morning", "afternoon", "at", "from")
NOON = 12 * 60
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
PARTS = ("level", "subject", "paper")


def _fold(t) -> str:
    return " ".join(str(t or "").split()).casefold()


def _key(part, t) -> str:
    return _papers.paper_key(t) if part == "paper" else _fold(t)


def _who(v) -> dict:
    if not isinstance(v, dict):
        raise ValueError(WRONG)
    out = {}
    for k in PARTS:
        x = v.get(k)
        if x is not None and not isinstance(x, str):
            raise ValueError(WRONG)
        out[k] = " ".join((x or "").split())
        if len(out[k]) > LONGEST:
            raise ValueError(TOO_LONG)
    if not any(out.values()):
        raise ValueError(WHICH)
    return out


def _date(v) -> str:
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError
        return datetime.date.fromisoformat(v).isoformat()
    except (TypeError, ValueError):
        raise ValueError(A_DATE) from None


def _int(v, lo, hi) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise ValueError(WRONG)
    return v


def shape(w) -> dict:
    """the wish with only its own kind's keys, each checked; ValueError with a sentence when it is not one"""
    if not isinstance(w, dict) or w.get("kind") not in KINDS or not isinstance(w.get("must"), bool):
        raise ValueError(WRONG)
    id = w.get("id")
    if id is None:
        id = secrets.token_hex(4)
    if not isinstance(id, str) or not re.fullmatch(r"[A-Za-z0-9]{1,24}", id):
        raise ValueError(WRONG)
    kind = w["kind"]
    out = dict(id=id, kind=kind, must=w["must"], who=_who(w.get("who")))
    if kind == "days":
        dates, weekdays = w.get("dates"), w.get("weekdays")
        if not isinstance(w.get("only"), bool) or not isinstance(dates, list) or not isinstance(weekdays, list) or len(dates) > 31:
            raise ValueError(WRONG)
        out.update(only=w["only"], dates=sorted({_date(d) for d in dates}), weekdays=sorted({_int(d, 0, 6) for d in weekdays}))
        if not out["dates"] and not out["weekdays"]:
            raise ValueError(A_DAY)
    elif kind in ("before", "after"):
        out["date"] = _date(w.get("date"))
    elif kind == "start":
        if w.get("rule") not in RULES:
            raise ValueError(WRONG)
        out["rule"] = w["rule"]
        if out["rule"] in ("at", "from"):
            try:
                out["time"] = _days.hhmm(_days.minutes(w.get("time")))
            except ValueError:
                raise ValueError(A_TIME) from None
    elif kind == "apart":
        out.update(other=_who(w.get("other")), days=_int(w.get("days"), 0, FAR))
    return out


def same(a, b) -> bool:
    """two wishes ask the same of the same papers"""
    def bare(w):
        return {k: {p: _key(p, v[p]) for p in PARTS} if k in ("who", "other") else v for k, v in w.items() if k not in ("id", "must")}
    return bare(a) == bare(b)


# ---------------------------------------------------------------- its words
def name(who) -> str:
    return " ".join(who[k] for k in PARTS if who[k])


def _when(w) -> str:
    kind = w["kind"]
    if kind == "days":
        return ("only on " if w["only"] else "not on ") + ", ".join(["a " + WEEKDAYS[d] for d in w["weekdays"]] + [_days.nice(d) for d in w["dates"]])
    if kind in ("before", "after"):
        return "%s %s" % (kind, _days.nice(w["date"]))
    if kind == "early":
        return "early in the exam"
    if kind == "start":
        return {"morning": "in the morning", "afternoon": "in the afternoon", "at": "at %s" % w.get("time"), "from": "at %s or later" % w.get("time")}[w["rule"]]
    if not w["days"]:
        return "not on one day for the same student"
    return "at least %d %s between" % (w["days"], "day" if w["days"] == 1 else "days")


def text(w) -> str:
    """the wish in plain words; one that must hold says nothing more"""
    who = name(w["who"])
    if w["kind"] == "apart":
        other = name(w["other"])
        who = who + " papers" if _fold(who) == _fold(other) else "%s and %s" % (who, other)
    return "%s: %s%s" % (who, _when(w), "" if w["must"] else ", if possible")


# ---------------------------------------------------------------- which papers, and does it hold
def is_for(who, paper) -> bool:
    return paper.get("who") != "students" and all(not who[k] or _key(k, who[k]) == _key(k, paper.get(k)) for k in PARTS)


def matches(who, sched) -> list:
    """the papers of the exam that these words name, make-ups left out"""
    return [p for p in sched.get("papers") or [] if is_for(who, p)]


def allows(w, date, start, school_days) -> bool:
    """a paper of this wish may be on that date at that minute; school_days: the exam's school days in order. For every
    kind but "apart", which is about two papers"""
    kind = w["kind"]
    if kind == "days":
        listed = date in w["dates"] or datetime.date.fromisoformat(date).weekday() in w["weekdays"]
        return listed == w["only"]
    if kind == "before":
        return date < w["date"]
    if kind == "after":
        return date > w["date"]
    if kind == "early":
        return date in school_days[:math.ceil(len(school_days) / 3)]
    if kind == "start":
        t = _days.minutes(w["time"]) if "time" in w else NOON
        return {"morning": start < t, "afternoon": start >= t, "at": start == t, "from": start >= t}[w["rule"]]
    return True


def near(w, a, b) -> bool:
    """two dates are too near each other for an "apart" wish"""
    return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days) <= w["days"]


def school_days(sched, model, cal) -> list:
    return [d["date"] for d in _days.dates(sched, cal, model) if d["day"] is not None]


def pairs(w, sched, sits) -> list:
    """the pairs of papers an "apart" wish is about: one named by each side, with a student who sits both"""
    out = []
    left, right = matches(w["who"], sched), matches(w["other"], sched)
    for p in left:
        for q in right:
            if p is not q and not any(p is b and q is a for a, b in out) and sits(p) & sits(q):
                out.append((p, q))
    return out


def broken(sched, model, cal, sits=None) -> list:
    """the wishes that do not hold now: [dict(wish id, must, text, papers [ids])], over the papers with a date and a start"""
    wishes = sched.get("wishes") or []
    if not wishes:
        return []
    given, days, out = dict(sits or {}), school_days(sched, model, cal), []

    def who_sits(p):
        if p["id"] not in given:
            given[p["id"]] = set(_papers.who_sits(p, model))
        return given[p["id"]]
    timed = lambda p: bool(p.get("date") and p.get("start"))
    for w in wishes:
        if w["kind"] == "apart":
            bad = [x for p, q in pairs(w, sched, who_sits) if timed(p) and timed(q) and near(w, p["date"], q["date"]) for x in (p, q)]
        else:
            bad = [p for p in matches(w["who"], sched) if timed(p) and not allows(w, p["date"], _days.minutes(p["start"]), days)]
        if bad:
            out.append(dict(wish=w["id"], must=w["must"], text=text(w), papers=list(dict.fromkeys(p["id"] for p in bad))))
    return out
