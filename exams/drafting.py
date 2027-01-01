"""Give the papers of an exam their times. Pure: reads and writes no file, and never changes the exam it is given.

What a draft keeps is what papers.findings says: a time it gives adds no line there and breaks no wish that must hold. Board
(exams/drafting_rules.py) holds those rules for one exam and says why a paper cannot be somewhere; the solver, the last fill
and the reasons on the page (exams/drafting_why.py) all ask it, and draft() has the check itself say the last word before anything is given back."""
import copy
import hashlib
import itertools
import json
import random
import threading
import time
from collections import Counter, defaultdict

from exams import days as _days
from exams import papers as _papers
from exams import schedules as _schedules
from exams import wishes as _wishes
from exams.drafting_rules import Board, free_of, items_of, rules_of, timed
from exams.drafting_why import reasons  # noqa: F401   (part of this module for its callers)

NO_STUDENTS = "The published timetable has no students yet."
NO_PAPERS = "Add the papers first."
NO_STARTS = "Set the usual start times first."


LATE = "late"                       # the solver ran out of time with no answer, which proves nothing


class Failed(Exception):
    """the draft would add a line to the check: it is thrown away"""


class Halt:
    """stops a draft from another thread"""
    def __init__(self):
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()

    def stopped(self) -> bool:
        return self._stop.is_set()


# ---------------------------------------------------------------- putting a draft in
def put(sched, got) -> None:
    """edit in place: what a draft found, got: dict(times {id: (date, start)}, out [ids], given {id: dict(date, start)}). The
    papers in times get them as suggested; those in out go back to what the person gave them, a date or a start or nothing"""
    given = dict(sched.get("given") or {})
    marks = [i for i in sched.get("suggested") or [] if i not in got["out"]]
    for p in sched["papers"]:
        if p["id"] in got["times"]:
            p["date"], p["start"] = got["times"][p["id"]]
            if p["id"] not in marks:
                marks.append(p["id"])
        elif p["id"] in got["out"]:
            was = given.get(p["id"]) or {}
            p.update(date=was.get("date"), start=was.get("start"))
    sched["suggested"] = marks
    if given or got["given"]:
        sched["given"] = dict(given, **copy.deepcopy(got["given"]))
    _schedules.clean_suggested(sched)


def applied(sched, got) -> dict:
    """a copy of the exam with a draft's result in it, as the step that saves it leaves it"""
    out = copy.deepcopy(sched)
    put(out, got)
    return out


def mark(sched, pub, cal, xset) -> str:
    """a hash of all a draft reads: the same after a draft means that nothing changed since"""
    model = pub["model"]
    used = {k: sched.get(k) for k in ("papers", "days", "start", "end", "levels", "classes")}
    if sched.get("rough"):                                      # only when there is one: the hash stored with every exam from before stays as it was
        used["rough"] = sched["rough"]
    used.update(suggested=sorted(sched.get("suggested") or []), given=sched.get("given") or {}, wishes=sched.get("wishes") or [],
                times={k: v for k, v in (sched.get("times") or {}).items() if k != "report"},
                access=sorted((a.get("student"), a.get("extra") or 0) for a in sched.get("access") or []), rules=rules_of(xset),
                bounds=_days.bounds(model), school=[d["date"] for d in _days.dates(sched, cal, model) if d["day"] is not None],
                sits=[_papers.who_sits(p, model) for p in sched["papers"]])
    return hashlib.sha256(json.dumps(used, sort_keys=True, default=str).encode()).hexdigest()[:16]


def need(sched, pub) -> str:
    """why a draft cannot be worked out now, or "" """
    if not pub["model"].get("students"):
        return NO_STUDENTS
    if not sched.get("papers"):
        return NO_PAPERS
    return "" if _days.usual_starts(sched) else NO_STARTS


# ---------------------------------------------------------------- the solver
def _greedy(board, items, now, rnd=None, loose=()) -> dict:
    """a first draft without the solver: what stands stays where it can, the rest at the first place that takes it, nearest to
    what a document gave it, largest first.
    rnd: those in loose do not stay but go to any place that takes them, another than now where there is one. The board is left with it"""
    got, order = {}, sorted(range(len(items)), key=lambda i: -_size(items[i]))
    if rnd:
        rnd.shuffle(order)
    for i in order:
        if i not in loose and now[i] in items[i].places and board.why_not(items[i], now[i]) is None:
            got[i] = now[i]
            board.place(items[i], now[i])
    for i in order:
        if i in got or items[i].never:
            continue
        fits = [c for c in (rnd.sample(items[i].places, len(items[i].places)) if rnd else items[i].places) if board.why_not(items[i], c) is None]
        if fits:
            got[i] = next((c for c in fits if c != now[i]), fits[0]) if rnd else max(fits, key=lambda c: board.as_written(items[i], c))
            board.place(items[i], got[i])
    return got


def _other(board, items, now, rnd, least, differ) -> dict:
    """a start for another draft: as many papers moved as still leaves at least `least` with a time and moves at least `differ`,
    so that the solver begins with a whole draft and never ends with less; {} when no try gave one. board(): a fresh Board"""
    have, fresh = [i for i, c in enumerate(now) if c], board()
    there = [i for i in have if fresh.as_written(items[i], now[i])]                                 # these move only when the others are too few
    for share in (1, .8, .6, .4, .3, .25):
        most = min(len(have), max(differ, int(len(have) * share)))
        rest = [i for i in have if i not in there]
        loose = set(rnd.sample(rest, min(len(rest), most)))
        loose |= set(rnd.sample(there, max(0, min(differ, len(have)) - len(loose))))
        got = _greedy(board(), items, now, rnd, loose)
        if sum(len(items[i].papers) for i in got) >= least and sum(got.get(i) != now[i] for i in have) >= differ:
            return got
    return {}


def _size(item) -> int:
    return sum(p["minutes"] for p in item.papers) * len(item.who)


def _pairs_apart(board, items):
    """(wish, i, j) of the wishes to keep apart between two items, each once"""
    where = {p["id"]: i for i, it in enumerate(items) for p in it.papers}
    seen = set()
    for i, it in enumerate(items):
        for p in it.papers:
            for w, q in board.apart[p["id"]]:
                j = where.get(q)
                if j is not None and i < j and (w["id"], i, j) not in seen:
                    seen.add((w["id"], i, j))
                    yield w, i, j


def _solve(board, items, now, hint, halt, until, seed, moving, differ, least):
    """(the solver, {item index: place}) of the best draft found before `until` with at least `least` papers placed, None when there
    is none, or LATE. The order of what counts: papers placed, wishes
    if possible, papers where a document has them, papers left where they are (moving: this does not count, and at least
    `differ` of them must move), students with two papers in a day; then, all that held, large papers early, and last each start as early in its day as it can be"""
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    x = {(i, c): m.NewBoolVar("") for i, it in enumerate(items) for c in it.places if board.why_not(it, c) is None}
    mine = defaultdict(list)                                    # item -> its places that are left
    on_day = defaultdict(list)                                  # (item, day) -> its variables
    for i, c in x:
        mine[i].append(c)
        on_day[i, c[0]].append(x[i, c])
    for i in mine:
        m.AddAtMostOne(x[i, c] for c in mine[i])
    for i, j in itertools.combinations(sorted(mine), 2):
        if halt.stopped():                                      # a big exam takes a while to set up, too
            return None
        both = items[i].who.keys() & items[j].who.keys()
        if both:
            after_i, after_j = max(items[i].who[s] for s in both) + board.min_break, max(items[j].who[s] for s in both) + board.min_break
            for (k, a), (h, b) in itertools.product(mine[i], mine[j]):
                if k == h and not (b - a >= after_i or a - b >= after_j):
                    m.AddBoolOr(x[i, (k, a)].Not(), x[j, (h, b)].Not())
    soft = [len(board.allowed(items[i], c, must=False)) * v for (i, c), v in x.items() if board.allowed(items[i], c, must=False)]
    for i in mine:                                              # an apart wish, if possible, against a paper that stands
        for p in items[i].papers:
            for w, q in board.apart[p["id"]]:
                if not w["must"] and q in board.date:
                    soft += [x[i, c] for c in mine[i] if _wishes.near(w, board.days[c[0]]["date"], board.date[q])]
    for w, i, j in _pairs_apart(board, items):
        miss = None if w["must"] else m.NewBoolVar("")
        for k, h in itertools.product(range(len(board.days)), repeat=2):
            if on_day.get((i, k)) and on_day.get((j, h)) and _wishes.near(w, board.days[k]["date"], board.days[h]["date"]):
                m.Add(sum(on_day[i, k]) + sum(on_day[j, h]) <= (1 if miss is None else 1 + miss))
        if miss is not None:
            soft.append(miss)
    alike, sat = Counter(), defaultdict(list)                   # students alike: the same items, and as many papers standing each day
    for i in mine:
        for s in items[i].who:
            sat[s].append(i)
    for s, its in sat.items():
        alike[tuple(its), tuple(len(board.busy[d["date"]].get(s, ())) for d in board.days)] += 1
    two = []
    for (its, stand), n in alike.items():
        if halt.stopped():
            return None
        for k, f in enumerate(stand):
            here = [v for i in its for v in on_day.get((i, k), ())]
            room = board.most - f
            if not here or f > 1:                               # on a full day no place is left; two or more there: a third changes no count
                if here and len(here) > room:
                    m.Add(sum(here) <= room)
                continue
            if f + len(here) >= 2 and room >= 1:
                b = m.NewBoolVar("")
                m.Add(sum(here) <= (1 - f) + (room - (1 - f)) * b)
                two.append(n * b)
    placed = sum(len(items[i].papers) * v for (i, c), v in x.items())
    stays = [i for i in mine if now[i] in mine[i]]
    kept = sum(len(items[i].papers) * x[i, now[i]] for i in stays)
    if least:
        if isinstance(placed, int):                             # nothing fits anywhere
            return None
        m.Add(placed >= least)
    if moving and stays:
        m.Add(sum(x[i, now[i]] for i in stays) <= len(stays) - differ)
    w_kept = 1 + len(sat) * len(board.days)
    near = [board.as_written(items[i], c) * v for (i, c), v in x.items() if board.as_written(items[i], c)]
    w_near = w_kept * (1 + (0 if moving else sum(len(items[i].papers) for i in stays)))
    w_soft = w_near * (1 + 2 * sum(len(items[i].rough) for i in mine))
    w_placed = w_soft * (1 + sum(len(board.wishes) * len(it.papers) for it in items) + len(soft))
    m.Maximize(w_placed * placed - w_soft * sum(soft) + w_near * sum(near) + (0 if moving else w_kept * kept) - sum(two))
    for (i, c), v in x.items():
        m.AddHint(v, int(hint.get(i) == c))
    got = _run(m, x, halt, time.monotonic() + (until - time.monotonic()) * .75, seed)
    if got in (None, LATE) or halt.stopped():
        return got
    val = lambda terms: sum(terms) if terms else 0
    sol, best = got
    for part, up in ((placed, True), (val(soft), False), (val(near), True), (0 if moving else kept, True), (val(two), False)):
        if not isinstance(part, int):
            v = sol.Value(part)
            m.Add(part >= v) if up else m.Add(part <= v)
    m.ClearHints()
    for key, v in x.items():
        m.AddHint(v, int(best.get(key[0]) == key[1]))
    nth = {(i, c): sum(k == c[0] and at < c[1] for k, at in items[i].places) for i, c in x}      # how many starts of that day come before it
    w_day = 1 + sum(max(nth[i, c] for c in mine[i]) for i in mine)
    m.Minimize(sum((w_day * max(1, _size(items[i]) // 100) * c[0] + nth[i, c]) * v for (i, c), v in x.items()))
    best = _run(m, x, halt, until, seed)
    return got if best in (None, LATE) else best


def _run(m, x, halt, until, seed):
    """solve until the time or a stop: (the solver, {item: place}), None when there is none, or LATE when none was found in time"""
    from ortools.sat.python import cp_model
    s = cp_model.CpSolver()
    s.parameters.num_workers, s.parameters.random_seed = 1, seed
    s.parameters.max_time_in_seconds = max(.05, until - time.monotonic())
    done = threading.Event()

    def watch():
        while not done.wait(.1):
            if halt.stopped():
                s.stop_search()
    th = threading.Thread(target=watch, daemon=True)
    th.start()
    try:
        said = s.Solve(m)
    finally:
        done.set()
        th.join()
    if said in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return s, {i: c for (i, c), v in x.items() if s.Value(v)}
    return None if said == cp_model.INFEASIBLE else LATE


# ---------------------------------------------------------------- a draft
def draft(sched, pub, cal, xset, another=False, halt=None, seconds=12.0) -> dict:
    """times for the papers that have none, moving suggested ones when that helps: dict(times {id: (date, start)}, out [ids whose
    suggested time goes], given {id: dict(date, start)}: the part the person set, placed: papers of the draft with a time, same:
    nothing to change, late: only because the time ran out, stopped). another: a different draft, no worse in papers placed. Raises Failed when the check would say
    anything it does not say of the fixed papers alone"""
    halt, until = halt or Halt(), time.monotonic() + seconds
    nothing = lambda **kw: dict(dict(times={}, out=[], given={}, placed=0, same=False, late=False, stopped=False), **kw)
    if not another and sched.get("drafted") and sched["drafted"] == mark(sched, pub, cal, xset):
        return nothing(same=True)
    base = Board(sched, pub, cal, xset)
    free = free_of(sched, base.sits)

    def board():
        b = Board(sched, pub, cal, xset, sits=base.sits)
        for p in sched["papers"]:
            if timed(p) and p["id"] not in free:
                b.stand(p, p["date"], _days.minutes(p["start"]))
        return b
    items = items_of(base, free)
    now = [(base.index.get(it.papers[0]["date"]), _days.minutes(it.papers[0]["start"])) if len({(p.get("date"), p.get("start")) for p in it.papers}) == 1 and timed(it.papers[0]) else None for it in items]
    was = sum(len(it.papers) for it, c in zip(items, now) if c)
    seed = 1 + int((sched.get("drafted") or "0")[:7], 16) if another else 1
    count = lambda got: sum(len(items[i].papers) for i in got)
    stays = sum(1 for c in now if c)
    got, late = None, False
    for differ in dict.fromkeys((max(1, stays // 4), 1)) if another else (0,):
        hint = _other(board, items, now, random.Random(seed), was, differ) if another else _greedy(board(), items, now)
        found = _solve(board(), items, now, hint, halt, until if differ < 2 else time.monotonic() + (until - time.monotonic()) * .7, seed, another, differ, was if another else 0) if items else None
        if halt.stopped():
            return nothing(stopped=True)
        got, late = (hint, found == LATE) if found in (None, LATE) else (found[1], False)
        if not another or count(got) >= was:
            break
    full = board()                                              # whatever is out and still fits somewhere goes in
    for i in got:
        full.place(items[i], got[i])
    for i, it in enumerate(items):
        if i not in got and not it.never:
            fits = [c for c in it.places if full.why_not(it, c) is None]
            if fits:
                fit = max(fits, key=lambda c: full.as_written(it, c))
                got[i] = fit
                full.place(it, fit)
    if another and count(got) < was:
        return nothing(same=True, late=late, placed=was)
    out = nothing(placed=count(got))
    for i, it in enumerate(items):
        for p in it.papers:
            if i in got:
                out["times"][p["id"]] = (base.days[got[i][0]]["date"], _days.hhmm(got[i][1]))
                part = (sched.get("given") or {}).get(p["id"]) or ({} if timed(p) else p)
                if part.get("date") or part.get("start"):
                    out["given"][p["id"]] = dict(date=part.get("date") or None, start=part.get("start") or None)
            elif timed(p):
                out["out"].append(p["id"])
    _checked(sched, applied(sched, out), free, pub, cal, xset, base.sits)
    if not out["out"] and all((p["date"], p["start"]) == out["times"].get(p["id"], (p["date"], p["start"])) for p in sched["papers"]):
        return nothing(same=True, late=late, placed=out["placed"])
    return out


def _checked(sched, after, free, pub, cal, xset, sits):
    """the app's own check says nothing of the draft that it does not say of the papers that stand without it, and no wish
    that must hold is broken by a paper of the draft; else Failed"""
    model, rules = pub["model"], (xset or {}).get("rules")
    bare = dict(sched, papers=[dict(p, date=None, start=None) if p["id"] in free else p for p in sched["papers"]])
    said = [Counter(f["text"] for f in _papers.findings(s, model, cal, rules, sits=sits, cuts=False)) for s in (after, bare)]
    broken = [b for b in _wishes.broken(after, model, cal, sits=sits) if b["must"] and free & set(b["papers"])]
    if said[0] - said[1] or broken:
        raise Failed("; ".join(list(said[0] - said[1])[:3] + [b["text"] for b in broken[:3]]))
