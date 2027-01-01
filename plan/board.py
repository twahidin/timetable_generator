"""An exam as the calendar of the exam planner shows it: view() is the whole of it, spots() the places one paper could go. Every
colour and reason comes from the app's own check (papers.findings) and the wishes. Reads no files and changes nothing."""
from functools import wraps

from exams import approval as _approval
from exams import days as _days
from exams import drafting as _drafting
from exams import papers as _papers
from exams import schedules as _schedules
from exams import wishes as _wishes
from plan import facts as _facts
from plan import steps as _steps
from plan.steps import Refused

ALL_TIMED = "Every paper has a time."
RANK = {"red": 2, "amber": 1, "": 0}


def _timed(p) -> bool:
    return bool(p.get("date") and p.get("start"))


def _name(p) -> str:
    return str(p.get("together") or "").strip()


def _join(names) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


class _Read:
    """an exam with what view and spots both need, worked out once: who sits each paper, the dates, the rows of each"""
    def __init__(self, sched, pub, cal, xset):
        if not (pub or {}).get("model"):
            raise Refused(_facts.NO_PUB)
        if not (cal or {}).get("terms"):
            raise Refused(_schedules.NO_CALENDAR)
        self.sched, self.model, self.cal, self.rules = sched, pub["model"], cal, (xset or {}).get("rules") or {}
        self.papers = sched.get("papers") or []
        self.sits = {p["id"]: frozenset(_papers.who_sits(p, self.model)) for p in self.papers}
        self.bnds, self.starts = _days.bounds(self.model), _days.usual_starts(sched)
        self.dates = _days.dates(sched, cal, self.model)
        for iso in sorted({p["date"] for p in self.papers if p.get("date")} - {d["date"] for d in self.dates}):     # a make-up after the exam
            self.dates += [dict(_days.dates(dict(sched, start=iso, end=iso), cal, self.model)[0], levels=[], outside=True)]
        self.dates.sort(key=lambda d: d["date"])

    def rows(self, day) -> list:
        """the starts shown on a date: the usual ones it has room for, and every start in use"""
        usual = _days.day_starts(day, self.starts, self.bnds, self.rules.get("arrive") or 0) if day["day"] is not None and not day.get("outside") else []
        return sorted(set(usual) | {_days.minutes(p["start"]) for p in self.papers if p.get("date") == day["date"] and p.get("start")})

    def lines(self, sched, cuts=False) -> tuple:
        """(the check's lines, the wishes that do not hold) of the exam or a copy of it"""
        return (_papers.findings(sched, self.model, self.cal, self.rules, sits=self.sits, cuts=cuts),
                _wishes.broken(sched, self.model, self.cal, sits=self.sits))


def _rough(g) -> str:
    """what a document said of a paper whose time may move, in words"""
    clock = "%d.%02d" % divmod(_days.minutes(g["start"]), 60) if g and g.get("start") else ""
    return "The document says " + ", ".join(x for x in (_days.nice(g["date"]) if g.get("date") else "", clock) if x) if g else ""


def _colour(id, found, broken) -> tuple:
    """(colour, why) of a card that has a time: its errors, then its warnings and the must-wishes it breaks"""
    red = [f["text"] for f in found if f["kind"] == "error" and id in f["papers"]]
    amber = [f["text"] for f in found if f["kind"] != "error" and id in f["papers"]] + [b["text"] for b in broken if b["must"] and id in b["papers"]]
    said = red + amber
    if not said:
        return "", ""
    return "red" if red else "amber", said[0] + (f" And {len(said) - 1} more." if len(said) > 1 else "")


def _readable(f):
    """an exam the app cannot read gives one sentence, never a fault"""
    @wraps(f)
    def inner(*a, **k):
        try:
            return f(*a, **k)
        except Refused:
            raise
        except _facts.ODD:
            raise Refused(_facts.COULD_NOT) from None
    return inner


@_readable
def view(sched, pub, cal, xset, today) -> dict:
    """the calendar: the exam, its levels and days with their rows, a card for each paper, why the ones left cannot be placed,
    the wishes, what sits together, the check's lines, and what may be done now with the sentence for each thing that may not"""
    return _view(_Read(sched, pub, cal, xset), pub, xset, today)


def _view(r, pub, xset, today) -> dict:
    sched, marks = r.sched, set(r.sched.get("suggested") or [])
    found, broken = r.lines(sched, cuts=True)
    papers = []
    for p in r.papers:
        colour, why = _colour(p["id"], found, broken) if _timed(p) else ("", "")
        papers.append(dict(id=p["id"], label=_papers.label(p), level=p["level"], subject=p["subject"], paper=p.get("paper") or "", minutes=p["minutes"],
                           date=p.get("date") or None, start=p.get("start") or None, end=_days.hhmm(_days.minutes(p["start"]) + p["minutes"]) if p.get("start") else None,
                           suggested=p["id"] in marks, rough=_rough((sched.get("rough") or {}).get(p["id"])), makeup=p.get("who") == "students", together=_name(p), count=len(r.sits[p["id"]]), colour=colour, why=why))
    groups = {}
    for p in r.papers:
        if _name(p):
            groups.setdefault(_name(p), []).append(_papers.label(p))
    untimed = {p["id"] for p in r.papers if not _timed(p)}
    levels = list(dict.fromkeys(_days.levels_of(sched, r.model) + [p["level"] for p in r.papers]))
    no = _steps.editable(sched, today)
    cannot = no or _drafting.need(sched, pub) or ("" if untimed or marks else ALL_TIMED)
    off = {b["wish"] for b in broken}
    return dict(
        exam=dict(id=sched["id"], name=sched.get("name"), kind=sched.get("kind"), status=_approval.label(sched, today), rev=_schedules.rev_of(sched),
                  start=sched["start"], end=sched["end"], link="/exams/" + sched["id"]),
        levels=levels,
        days=[dict(date=d["date"], nice=_days.nice(d["date"]), school=d["day"] is not None, outside=bool(d.get("outside")), levels=list(d["levels"]),
                   whole=(d["start"], d["end"]) == (r.bnds[0][0], r.bnds[-1][1]), window=[_days.hhmm(d["start"]), _days.hhmm(d["end"])],
                   starts=[_days.hhmm(m) for m in r.rows(d)]) for d in r.dates],
        papers=papers, waiting=_drafting.reasons(sched, pub, r.cal, xset, sits=r.sits) if untimed else {},
        wishes=[dict(id=w["id"], text=_wishes.text(w), must=w["must"], broken=w["id"] in off,
                     none=not all(_wishes.matches(w[k], sched) for k in ("who", "other") if k in w)) for w in sched.get("wishes") or []],
        together=[dict(name=n, text=_join(ls) + " sit together") for n, ls in groups.items() if len(ls) > 1],
        starts=[_days.hhmm(_days.minutes(t)) for t in (sched.get("times") or {}).get("starts") or []],
        checks={k + "s": [f["text"] for f in found if f["kind"] == k and not (f["papers"] and set(f["papers"]) <= untimed)] for k in ("error", "warning")},
        can=dict(change=not no, draft=not cannot, why_change=no, why_draft=cannot))


@_readable
def spots(sched, pub, cal, xset, paper_id) -> list:
    """every place a paper could be put, in order: [dict(date, start, colour, why)], one for each row of each school day its level
    sits. The colour and reason are those its card would have there, with all it sits with moved along; when one of those would
    be worse off than the card itself, theirs. "green": nothing to say"""
    r = _Read(sched, pub, cal, xset)
    mine = next((p for p in r.papers if p["id"] == paper_id), None)
    if mine is None:
        raise Refused(_steps.NO_PAPER)
    moved = [mine] + [p for p in r.papers if p is not mine and _name(mine) and _name(p) == _name(mine)]
    ids, out = {p["id"] for p in moved}, []
    for d in r.dates:
        if d["day"] is None or d.get("outside") or (mine.get("who") != "students" and mine["level"] not in d["levels"]):
            continue
        for start in r.rows(d):
            place = dict(date=d["date"], start=_days.hhmm(start))
            there = [dict(p, **place) if p["id"] in ids else p for p in r.papers]
            # the check looks at a date by itself, so only the papers of this one are read; the wishes look across dates
            found = r.lines(dict(sched, papers=[p for p in there if p.get("date") == d["date"] and p.get("start")], wishes=[]))[0]
            broken = _wishes.broken(dict(sched, papers=there), r.model, r.cal, sits=r.sits)
            colour, why = max((_colour(p["id"], found, broken) for p in moved), key=lambda c: RANK[c[0]])
            out.append(dict(place, colour=colour or "green", why=why))
    return out
