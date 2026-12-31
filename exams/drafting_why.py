"""Why a paper has no time, and the one change that would make room for it. Pure."""
import datetime
from collections import Counter

from exams import days as _days
from exams import wishes as _wishes
from exams.drafting_rules import Board, items_of, timed
from relief.calendar import school_day

NOBODY = "Nobody sits this in the published timetable. Check who sits it."


def reasons(sched, pub, cal, xset, sits=None) -> dict:
    """{paper id: dict(why, help)} of the papers with no full time that fit nowhere as the exam stands, and of those nobody
    sits. help: the one change that would make room, or "" """
    board = Board(sched, pub, cal, xset, sits=sits)
    left = [p for p in sched["papers"] if p.get("who") != "students" and not timed(p)]
    out = {p["id"]: dict(why=NOBODY, help="") for p in left if not board.sits[p["id"]]} if pub["model"].get("students") else {}
    if not board.starts or not pub["model"].get("students"):
        return out
    free = {p["id"] for p in left if p["id"] not in out}
    stood = lambda b: [b.stand(p, p["date"], _days.minutes(p["start"])) for p in sched["papers"] if timed(p)] and b or b
    stood(board)
    eased = {}                                                  # each change once, for all the papers left

    def with_(key):
        if key not in eased:
            t, s = dict(sched["times"]), dict(sched)
            if key == "most":
                s["times"] = dict(t, max_papers=board.most + 1)
            elif key == "break":
                s["times"] = dict(t, min_break=10)
            else:
                s["end"] = key
            b = stood(Board(s, pub, cal, xset, sits=board.sits))
            eased[key] = b, {frozenset(p["id"] for p in it.papers): it for it in items_of(b, free)}
        return eased[key]

    def makes_room(key, item):
        b, its = with_(key)
        it = its[frozenset(p["id"] for p in item.papers)]
        return any(b.why_not(it, c) is None for c in it.places)
    more = _next_day(sched, pub, cal)
    for item in items_of(board, free):
        no = [board.why_not(item, c) for c in item.places]
        if None in no:
            continue
        helps = "" if item.never else next((text for key, text in (
            ("most", "One more paper a day would make room."), ("break" if board.min_break > 10 else None, "A 10-minute break would make room."),
            (more, f"One more exam day, {_days.nice(more)}, would make room.")) if key and makes_room(key, item)), "")
        for p in item.papers:
            out[p["id"]] = dict(why=item.never or _why(board, item, no), help=helps)
    return out


def _next_day(sched, pub, cal):
    """the first school day after the exam's last, when the exam may still grow to it; or None"""
    first, d = datetime.date.fromisoformat(sched["start"]), datetime.date.fromisoformat(sched["end"])
    for _ in range(14):
        d += datetime.timedelta(days=1)
        if (d - first).days + 1 > 31:
            return None
        if school_day(cal, pub["model"]["days"], d) is not None:
            return d.isoformat()
    return None


def _why(board, item, no) -> str:
    if not no:
        given = [p for p in item.papers if p.get("date") or (board.sched.get("given") or {}).get(p["id"])]
        level = item.papers[0]["level"]
        return f"{level} does not sit on the date it was given." if given or item.at else f"{level} has no exam day it can be on."
    kinds = Counter(k for k, _ in no)
    if set(kinds) == {"time"}:
        return "It does not fit the exam time of any day it can be on."
    if set(kinds) <= {"time", "extra"}:
        return "With a student's extra time, it does not fit the exam time of any day it can be on."
    if set(kinds) == {"wish"}:
        return f"The wish “{_wishes.text(no[0][1])}” leaves no place for it."
    said = dict(clash="{} have another paper", many="{} would have %d papers that day" % (board.most + 1), wish="a wish is against it",
                time="it does not fit the exam time", extra="a student's extra time does not fit the exam time", **{"break": "{} would have less than %d minutes between papers" % board.min_break})
    parts = []
    for n, (k, c) in enumerate(kinds.most_common()):
        text = said[k].format("they" if any("students" in x for x in parts) else "its students")
        at = "At its only start" if len(no) == 1 else f"At all {c} starts" if c == len(no) else f"At {c} of {len(no)} starts"
        parts.append(f"{at} {text}" if n == 0 else f"at {c} {text}")
    return "; ".join(parts) + "."
