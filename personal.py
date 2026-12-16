"""Personal Time: one hour a week for each teacher, as rows of the setup's teacher-only periods named "Personal Time".

Pure functions on a setup (`spec`), a model's placed lessons (dicts with d = index into `days`, p = first period 0-based, n = periods,
teachers = full names) and `days` (day names: "Mon" for a one-week school, else "Odd Mon", "Even Tues" ...).

An hour is as many whole periods in a row as cover 60 minutes, inside lesson time of some level, never on the teacher's lesson, a
"Not available" block-out (any strength), another teacher-only period, or a day ticked "Never on" (setup key personal_off). The same weekday and time in every week when the teacher has such
an hour, else one per week. Teachers with the fewest possible hours are placed first (ties: name). Each takes the candidate with, in order:
no recess period of any level; the fewest teachers already on Personal Time in its busiest period; the most teachers free in its tightest
period; the earlier weekday; the earlier time. No random choice."""
import collections

import sync
from ttgen.spec import staff_rows, staff_items, staff_faults, staff_day, _clock_min

NAME = "Personal Time"
WD = ("Mon", "Tue", "Wed", "Thu", "Fri")
MODES = ("afresh", "clash", "missing")
OFF_KEY = "personal_off"
WHY_OFF = "a day Personal Time is not given"
_WHY = ("lesson", "not available", "teacher-only period", "not lesson time", WHY_OFF)


def is_personal(row):
    """a teacher-only periods row named Personal Time (spaces around allowed) for exactly one named teacher"""
    if not isinstance(row, dict) or not isinstance(row.get("name"), str) or row["name"].strip() != NAME or row.get("all") is True or row.get("depts"): return False
    ts = row.get("teachers")
    return isinstance(ts, list) and len(ts) == 1 and isinstance(ts[0], str)


def run_length(school):
    """periods in one hour: as many whole periods as cover 60 minutes"""
    return -(-60 // int(school["period_minutes"]))


def _wk(d): return d.split()[0] if " " in d else "Both"
def _wd(d): return staff_day(d.split()[-1]) if d.split() else None


def _rule_on(d, r):
    return r.get("week") in (None, "", "Both", _wk(d)) and (r.get("day") in (None, "", "All") or _wd(d) == staff_day(str(r.get("day"))))


def _whole(x, default):
    """a period number from a rule: a number or numeric text ("3", 3.0, "3.0") as its whole number; anything else (blank, words) as absent"""
    try: return int(float(x)) if x not in (None, "") and not isinstance(x, bool) else default
    except (TypeError, ValueError, OverflowError): return default


def off_days(spec, days, off=None):
    """the ticked "Never on" days: `off` when given, else the setup's saved ticks; only a list counts, only names found in `days`, each once, in `days` order"""
    got = off if off is not None else spec.get(OFF_KEY)
    if not isinstance(got, list): return []
    return [d for d in days if d in got]


def _ctx(spec, lessons, days, off=None):
    """everything the rule reads, once (`off`: ticked Never on days, default the saved ones): grids of lesson time, recess, who is busy with what, and the Personal Time rows sorted into kinds"""
    sc = spec["school"]; P = int(sc["periods_per_day"]); pl = int(sc["period_minutes"]); ds = spec.get("day_structure") or {}
    names = []
    for t in spec.get("teachers") or []:
        nm = str(t.get("name") or "").strip() if isinstance(t, dict) else ""
        if nm and nm not in names: names.append(nm)
    code = lambda d, p, c: any((ds[lv].get(d) or "")[p:p + 1] == c for lv in ds)
    lesson = {d: [code(d, p, "L") for p in range(P)] for d in days}
    recess = {d: [code(d, p, "R") for p in range(P)] for d in days}
    weeks = list(dict.fromkeys(_wk(d) for d in days))
    day_of = {(_wk(d), _wd(d)): d for d in days}
    grid = lambda: {n: {d: [False] * P for d in days} for n in names}
    lb, nb, sb = grid(), grid(), grid()                              # busy with a lesson / a block-out / a non-Personal-Time teacher-only period
    for l in lessons:
        if isinstance(l.get("d"), int) and 0 <= l["d"] < len(days):
            for who in l.get("teachers") or []:
                if who.strip() in lb:
                    for p in range(l["p"], l["p"] + l["n"]):
                        if 0 <= p < P: lb[who.strip()][days[l["d"]]][p] = True
    for r in spec.get("rules") or []:
        who = str(r.get("target") or "").strip() if isinstance(r, dict) else ""                  # spaces around the name (an uploaded workbook) still match
        if isinstance(r, dict) and r.get("rule") == "Not available" and r.get("scope") == "Teacher" and who in nb and "staff" not in r:
            a = _whole(r.get("from"), 0); b = _whole(r.get("to"), P - 1)
            for d in days:
                if _rule_on(d, r):
                    for p in range(max(0, a), min(b, P - 1) + 1): nb[who][d][p] = True
    rows = staff_rows(spec); pers = {i for i, r in enumerate(rows) if is_personal(r)}
    cells = lambda x: [(d, p) for d in days if _wd(d) == x["day"] and x["week"] in ("Both", _wk(d)) and x["periods"] for p in range(x["periods"][0], x["periods"][1] + 1)]
    by_row = collections.defaultdict(list); who_has = collections.defaultdict(set)         # row index -> its items; (teacher, day, period) -> row indexes
    for x in staff_items(spec):
        by_row[x["row"]].append(x)
        for d, p in cells(x):
            who_has[(x["teacher"], d, p)].add(x["row"])
            if x["row"] not in pers and x["teacher"] in sb: sb[x["teacher"]][d][p] = True
    return _Ctx(spec=spec, P=P, pl=pl, st=_clock_min(str(sc["start_time"])), run=run_length(sc), days=days, names=names, lesson=lesson, recess=recess, weeks=weeks,
                day_of=day_of, off=set(off_days(spec, days, off)), lb=lb, nb=nb, sb=sb, rows=rows, pers=pers, by_row=by_row, who_has=who_has, cells=cells)


class _Ctx:
    def __init__(self, **kw): self.__dict__.update(kw)

    def clock(self, p):
        m = self.st + p * self.pl
        return f"{m // 60:02d}:{m % 60:02d}"

    def why(self, i):
        """why the Personal Time row i falls on something, or None: lesson, not available, teacher-only period, not lesson time, a day Personal Time is not given (ticked)"""
        row = self.rows[i]; who = row["teachers"][0].strip(); found = set()
        for x in self.by_row[i]:
            cs = self.cells(x)
            if not cs or x["periods"] is None or x["before"] or x["after"]: found.add("not lesson time")
            for d, p in cs:
                if self.lb[who][d][p]: found.add("lesson")
                if self.nb[who][d][p]: found.add("not available")
                if self.who_has[(who, d, p)] - {i}: found.add("teacher-only period")
                if not self.lesson[d][p]: found.add("not lesson time")
                if d in self.off: found.add(WHY_OFF)
        return next((w for w in _WHY if w in found), None)

    def sorted_rows(self):
        """(gone, valid): ids of Personal Time rows whose teacher is not on step 4; [dict(i, id, teacher, why)] for the rows that are usable.
        A row with a hard fault (no days, bad times ...) is in neither: it is left as it is and is not an hour."""
        gone, valid = [], []
        for i in sorted(self.pers):
            row = self.rows[i]; who = row["teachers"][0].strip()
            if who not in self.names:
                if row.get("_id"): gone.append(row["_id"])
            elif not any(h for h, _ in staff_faults(self.spec, row)): valid.append(dict(i=i, id=row.get("_id"), teacher=who, why=self.why(i)))
        return gone, valid


def clashes(spec, lessons, days, off=None):
    """[dict(id, teacher, why)] for each Personal Time row that falls on a lesson, a block-out, another teacher-only period, a time that is no
    lesson time for any level, a ticked "Never on" day (`off`, default the saved ticks), or whose teacher is no longer on step 4. Rows with a hard fault are not listed."""
    c = _ctx(spec, lessons, days, off); ok = {r["i"]: r for r in c.sorted_rows()[1]}; out = []
    for i in sorted(c.pers):
        row = c.rows[i]; who = row["teachers"][0].strip()
        if who not in c.names: out.append(dict(id=row.get("_id"), teacher=who, why="not on step 4"))
        elif i in ok and ok[i]["why"]: out.append(dict(id=row.get("_id"), teacher=who, why=ok[i]["why"]))
    return out


def together(spec, lessons, days):
    """the most teachers on Personal Time in any one period, with the rows as saved"""
    c = _ctx(spec, lessons, days); occ = collections.defaultdict(set)
    for i in c.pers:
        for x in c.by_row[i]:
            for cell in c.cells(x): occ[cell].add(x["teacher"])
    return max((len(v) for v in occ.values()), default=0)


def _norm_week(w): return w if w in ("Odd", "Even") else "Both"


def choose(spec, lessons, days, mode, off=None):
    """the proposal for `mode`: afresh (every teacher again), clash (only teachers whose hour falls on something), missing (those, and teachers with no
    hour). picks hold only rows that are new (id None) or change (id and was); remove the row ids to delete (rows of teachers no longer on step 4, and
    a second row that one now makes unnecessary); none the teachers with no possible hour, whose rows stay as they are."""
    if mode not in MODES: raise ValueError(f"mode must be one of {MODES}")
    c = _ctx(spec, lessons, days, off); P, run, weeks, day_of, names = c.P, c.run, c.weeks, c.day_of, c.names
    gone, valid = c.sorted_rows(); remove = list(gone)
    mine = collections.defaultdict(list)
    for r in valid: mine[r["teacher"]].append(r)
    avail = {n: {d: [c.lesson[d][p] and not (c.lb[n][d][p] or c.nb[n][d][p] or c.sb[n][d][p]) for p in range(P)] for d in days} for n in names}   # really free, ticked day or not
    free = {n: {d: [d not in c.off and avail[n][d][p] for p in range(P)] for d in days} for n in names}                                         # may be given an hour
    lcells = [(d, p) for d in days for p in range(P) if c.lesson[d][p]]
    pool = {x: sum(avail[n][x[0]][x[1]] for n in names) for x in lcells}              # teachers free with no Personal Time at all
    row_weeks = lambda r: [k for k in weeks if any(x["week"] in ("Both", k) for x in c.by_row[r["i"]])]
    targets = {}                                                                     # teacher -> (weeks to cover, rows replaced)
    for n in names:
        rs = mine.get(n, []); bad = [r for r in rs if r["why"]]
        if mode == "afresh": targets[n] = (list(weeks), rs)
        elif bad: targets[n] = ([k for k in weeks if any(k in row_weeks(r) for r in bad)], bad)
        elif mode == "missing" and not rs: targets[n] = (list(weeks), [])
    replaced = {r["i"] for _, rs in targets.values() for r in rs}
    occ = collections.defaultdict(set); hours = []                                  # cell -> teachers on Personal Time; (teacher, weeks, weekday, minutes)
    mark = collections.defaultdict(set)                                              # teacher -> cells of rows that stay
    for r in valid:
        if r["i"] not in replaced:
            for x in c.by_row[r["i"]]:
                hours.append((r["teacher"], list(weeks) if x["week"] == "Both" else [x["week"]], x["day"], tuple(x["minutes"])))
                for cell in c.cells(x): occ[cell].add(r["teacher"]); mark[r["teacher"]].add(cell)

    def ok(n, d, p): return p + run <= P and all(free[n][d][p + i] and (d, p + i) not in mark[n] for i in range(run))
    def both(n, ks): return [(w, p) for w in WD for p in range(P) if all((k, w) in day_of and ok(n, day_of[(k, w)], p) for k in ks)]
    def one(n, k): return [(w, p) for w in WD for p in range(P) if (k, w) in day_of and ok(n, day_of[(k, w)], p)]
    def cost(ks):
        def f(x):
            w, p = x; cs = [(day_of[(k, w)], p + i) for k in ks for i in range(run)]
            return (any(c.recess[d][q] for d, q in cs), max(len(occ[y]) for y in cs), -min(pool[y] for y in cs), WD.index(w), p)
        return f

    picks, none, with_row = [], [], collections.defaultdict(list)
    for n in sorted(targets, key=lambda n: (len(both(n, targets[n][0])), n)):
        ks, rs = targets[n]; cand = both(n, ks)
        plan = [(ks, min(cand, key=cost(ks)))] if cand else [([k], min(o, key=cost([k]))) for k in ks for o in [one(n, k)] if o]
        if not plan: none.append(n); continue
        for kk, (w, p) in plan:
            for k in kk:
                for i in range(run): occ[(day_of[(k, w)], p + i)].add(n)
            hours.append((n, list(kk), w, (c.st + p * c.pl, c.st + (p + run) * c.pl)))
        for j, (kk, (w, p)) in enumerate(plan):
            new = dict(week="Both" if len(kk) == len(weeks) else kk[0], days=[w], times=[c.clock(p), c.clock(p + run)])
            if j >= len(rs): picks.append(dict(teacher=n, week=new["week"], day=w, times=new["times"], id=None, was=None)); continue
            row = c.rows[rs[j]["i"]]
            was = dict(week=_norm_week(row.get("week")), days=list(row.get("days") or []), times=list(row.get("times") or []))
            if was != new: picks.append(dict(teacher=n, week=new["week"], day=w, times=new["times"], id=row.get("_id"), was=was))
        remove += [r["id"] for r in rs[len(plan):] if r["id"]]
    none.sort()
    mark_changed = {p["teacher"] for p in picks if p["id"]} | {r["teacher"] for r in valid if r["id"] in remove}
    after = {x: sum(1 for n in names if avail[n][x[0]][x[1]] and n not in occ[x]) for x in lcells}
    low = min(after, key=lambda x: after[x]) if after else None
    mins = collections.defaultdict(lambda: collections.defaultdict(set)); wdays = collections.defaultdict(set)
    for n, ks, w, m in hours:
        mins[n][(w, m)].update(ks); wdays[n].add(w)
    stats = dict(teachers=len(names), with_hour=len(mins), same_slot=sum(1 for n in mins if any(set(ks) >= set(weeks) for ks in mins[n].values())),
                 most_together=max((len(v) for v in occ.values()), default=0), free_now=min(pool.values(), default=0), free_after=after[low] if low else 0,
                 tightest=dict(day=low[0], time=c.clock(low[1])) if low else None, by_day={w: sum(1 for n in wdays if w in wdays[n]) for w in WD},
                 changed=len(mark_changed))
    used = off_days(spec, days, off)
    return dict(picks=picks, remove=remove, none=none, stats=stats, off=used, off_changed=used != off_days(spec, days))


def ops(spec, proposal):
    """the sync operations that save a proposal: set for a changed row, add (appended after the last row) for a new one, del for remove"""
    out = []; have = [r["_id"] for r in staff_rows(spec) if r.get("_id")]; after = have[-1] if have else ""
    for p in proposal["picks"]:
        if p["id"]:
            was = p.get("was") or {}
            for f, v in (("week", p["week"]), ("days", [p["day"]]), ("times", list(p["times"]))):
                if was.get(f) != v: out.append(["set", "staff_periods", p["id"], f, v])
    for p in proposal["picks"]:
        if not p["id"]:
            rid = sync.new_id()
            out.append(["add", "staff_periods", dict(_id=rid, name=NAME, all=False, depts=[], teachers=[p["teacher"]], week=p["week"], days=[p["day"]], times=list(p["times"]), place=""), after])
            after = rid
    out += [["del", "staff_periods", rid] for rid in proposal["remove"]]
    if proposal.get("off_changed"): out.append(["top", OFF_KEY, proposal["off"] or None])
    return out


def remove_all(spec):
    """del operations for every Personal Time row"""
    return [["del", "staff_periods", r["_id"]] for r in staff_rows(spec) if is_personal(r) and r.get("_id")]
