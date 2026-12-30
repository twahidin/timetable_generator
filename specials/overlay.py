"""Special timetables laid on the main timetable, one calendar week at a time. Pure: reads no files and no clock.

lay_on(pub, copies, cal, d) gives the main published timetable with every approved copy laid on each school date of d's
calendar week, each on the cycle day that date falls on (a calendar week holds a cycle day at most once). In a changed cell
the class leaves the main lesson there: a lesson some classes left keeps running for the rest, same teachers and room, in
the periods someone is still in it; the special lessons come in as model lessons. Periods are 0-based model indices."""
import datetime

from relief.calendar import school_day
from specials import rules
from ttgen.export import PALETTE, abbrev, check_model, untagged

ID_BASE = 1_000_000   # laid ids (the new spans of split lessons, then the special lessons) start here: main ids are far below


def _date(d):
    if isinstance(d, datetime.datetime):
        return d.date()
    if isinstance(d, datetime.date):
        return d
    return datetime.date.fromisoformat(str(d)[:10])


def week_of(d) -> list:
    """Monday to Friday of d's calendar week (d a date or an ISO date)"""
    d = _date(d)
    monday = d - datetime.timedelta(days=d.weekday())
    return [monday + datetime.timedelta(days=i) for i in range(5)]


class _Ids:
    """ID_BASE, ID_BASE + 1, ... skipping any id a main lesson holds"""
    def __init__(self, taken):
        self.taken, self.next = taken, ID_BASE

    def take(self) -> int:
        while self.next in self.taken:
            self.next += 1
        self.next += 1
        return self.next - 1


def lay_on(pub, copies, cal, d) -> dict:
    """pub itself when no copy has a school date in d's week; else a new dict(meta, model, codes, views) with the copies laid
    on that week (copies: specials.rules.as_approved copies)"""
    if not copies:
        return pub
    dates = week_of(d)
    week = [x.isoformat() for x in dates]
    copies = sorted((c for c in copies if c), key=lambda c: str(c.get("id")))
    hit = [x for x, iso in zip(dates, week) if any(iso in (c.get("days") or {}) for c in copies)]
    model = pub["model"]
    days = model["days"]
    if not any(school_day(cal or {}, days, x) is not None for x in hit):
        return pub
    names = {iso: school_day(cal or {}, days, x) for x, iso in zip(dates, week)}
    laid = [(iso, days.index(names[iso]), [c for c in copies if iso in (c.get("days") or {})]) for iso in week if names[iso] is not None]
    laid = [x for x in laid if x[2]]
    ids = _Ids({x["id"] for x in model["lessons"]})
    touch = {}
    lessons, made = _make_way(model, laid, names, ids, copies, touch)
    news = _special_lessons(model, laid, ids, copies)
    own = _own_days(model, laid, news)
    m = _model(dict(model, cgrid=own) if own is not None else model, lessons + news, news)
    m["touched"] = _touched(model, laid, news, touch)    # W2: the page's day line; only a laid model has it
    on_week = [c for c in copies if any(c is y for _, _, cs in laid for y in cs)]
    meta = dict(pub.get("meta") or {})
    meta["published_at"] = (meta.get("published_at") or "") + "".join(" + %s, approved %s" % (c["name"], c.get("approved_at") or "") for c in on_week)
    meta["specials"] = {iso: [dict(id=c["id"], name=c["name"], classes=list(c.get("classes") or []), periods=list(c["days"][iso])) for c in cs]
                        for iso, _, cs in laid}
    meta["made_way"] = made
    meta["week"] = names   # every date of the week -> its cycle day (None: not a school day), for day_lessons
    return dict(meta=meta, model=m, codes=pub.get("codes"), views={})


def _own_days(model, laid, news):
    """the classes' own days (the model's cgrid) with this week's breaks as they are then: a special lesson on a recess or lunch makes it
    lesson time, a placed break is a break, and a class that goes home has no day after. None when no class's day differs"""
    out, base = None, model.get("cgrid") or {}

    def put(cls, dix, qs, to, only=None):
        nonlocal out
        row = rules.day_codes(dict(model, cgrid=out if out is not None else base), cls, dix)
        if row is None:
            return
        new = "".join(to if q in qs and (only is None or ch in only) else ch for q, ch in enumerate(row))
        if new != row:
            if out is None:
                out = dict(base)
            level = (model.get("grid") or {}).get(rules._level(model, cls))
            rows = list(out.get(cls) or level)
            rows[dix] = new
            out[cls] = rows
    for iso, dix, cs in laid:
        rows = [x for c in cs for x in c.get("lessons") or [] if x.get("date") == iso and x.get("kind") in (rules.HOME, rules.BREAK)]
        for x in sorted(rows, key=lambda x: x["kind"] != rules.HOME):     # going home first: what another special timetable has after it shows
            for cls in x.get("classes") or []:
                if x["kind"] == rules.HOME:
                    put(cls, dix, range(x["p"], model["NP"]), ".")
                else:
                    put(cls, dix, set(range(x["p"], x["p"] + x["n"])) & rules.place_slots(model, cls, dix), "U" if x["name"].lower().startswith("lunch") else "R")
    for x in news:
        for cls in x["classes"]:
            put(cls, x["d"], range(x["p"], x["p"] + x["n"]), "L", "RU.")
    return out


def _touch(touch, iso, sid, teachers, room, groups):
    """notes, for the day line (W2), that a special timetable (sid) touches these teachers, this room and these (class, group) pairs on iso"""
    t = touch.setdefault((iso, sid), dict(teachers=set(), rooms=set(), groups=set()))
    t["teachers"].update(teachers)
    if room:
        t["rooms"].add(room)
    t["groups"].update(groups)


def _touched(model, laid, news, touch) -> dict:
    """{iso: [dict(name, classes, teachers, rooms, groups)] for each copy laid on that date}: whom it touches that day, for the page's day
    line (W2/R40): the classes in its space; the teachers and rooms of its special lessons and of the main lessons that made way for it,
    wholly or in part; and [class, group] for the students of each class that left such a lesson or is in such a special lesson"""
    on = {dix: iso for iso, dix, _ in laid}
    for x in news:
        for r in x.get("rooms") or [x["room"]]:
            _touch(touch, on[x["d"]], x["special"], x["teachers"], r, [(k, x["group"]) for k in x["classes"]])
    known = {c["name"] for c in model.get("classes") or []}
    out = {}
    for iso, _, cs in laid:
        out[iso] = []
        for c in cs:
            t = touch.get((iso, c["id"])) or dict(teachers=(), rooms=(), groups=())
            out[iso].append(dict(name=c["name"], classes=[k for k in c.get("classes") or [] if k in known], teachers=sorted(t["teachers"]),
                                 rooms=sorted(t["rooms"]), groups=[list(g) for g in sorted(t["groups"])]))
    return out


def _make_way(model, laid, names, ids, copies, touch=None):
    """(the main lessons with each changed cell's class taken out of the lesson there, {iso: the made-way entries}); touch, when given,
    gets whom each copy's made-way lessons touch (_touch)"""
    from exams.relief_links import key_of   # here, not at the top: relief_links' imports read store's names, and the store imports this module
    took = {}   # (cycle day, class, period) -> the copy whose changed cell it is
    for iso, dix, cs in laid:
        for c in cs:
            for cls, qs in ((c.get("changed") or {}).get(iso) or {}).items():
                for q in qs:
                    took.setdefault((dix, cls, q), c)
    on = {dix: iso for iso, dix, _ in laid}
    made = {iso: [] for iso, _, _ in laid}
    rows = []    # per main row: (row, lesson, iso, still, runs); runs None when it is kept as it is
    spans = {}   # (main id, cycle day) -> the spans (p, n) of all its rows that day, cut or not (a band's rows share one id)
    for row, x in enumerate(model["lessons"]):
        iso = on.get(x["d"])
        if iso is None:
            rows.append((row, x, None, None, None))
            continue
        span = range(x["p"], x["p"] + x["n"])
        still = [[c for c in x["classes"] if (x["d"], c, q) not in took] for q in span]   # per period, the classes still in it
        got = spans.setdefault((x["id"], x["d"]), [])
        if all(len(s) == len(x["classes"]) for s in still):
            got.append((x["p"], x["n"]))
            rows.append((row, x, iso, None, None))
            continue
        runs = []   # consecutive periods with the same classes still in it
        for q, s in zip(span, still):
            if not s:
                continue
            if runs and runs[-1]["p"] + runs[-1]["n"] == q and runs[-1]["classes"] == s:
                runs[-1]["n"] += 1
            else:
                runs.append(dict(p=q, n=1, classes=s))
        got.extend((r["p"], r["n"]) for r in runs)
        rows.append((row, x, iso, still, runs))
    # each span of one id that day gets one id (a class view draws an id as one cell): the earliest, then longest, keeps the main
    # id; every other span takes a new one, shared by the rows that have it, in the main lessons' order then run order
    keeps = {k: min(v, key=lambda sp: (sp[0], -sp[1])) for k, v in spans.items() if v}
    new_ids = {}   # (main id, cycle day, p, n) -> its new id
    out = []
    for row, x, iso, still, runs in rows:
        if runs is None:
            out.append(x)
            continue
        for r in runs:
            y = dict(x, p=r["p"], n=r["n"], classes=r["classes"])
            y.pop("left", None)
            gone = [c for c in x["classes"] if c not in r["classes"]]
            if gone:
                y["left"] = gone   # keeps those classes' students off it (ttgen.export.student_rows)
            if (r["p"], r["n"]) != keeps[(x["id"], x["d"])]:
                key = (x["id"], x["d"], r["p"], r["n"])
                if key not in new_ids:
                    new_ids[key] = ids.take()
                y["id"] = new_ids[key]
            out.append(y)
        span = range(x["p"], x["p"] + x["n"])
        by = {took[(x["d"], c, q)]["id"] for c in x["classes"] for q in span if (x["d"], c, q) in took}
        if touch is not None:
            for sid in by:     # the teachers, the room and the students of the classes that left it for that copy
                gone = [c for c in x["classes"] if any(took.get((x["d"], c, q), {}).get("id") == sid for q in span)]
                _touch(touch, iso, sid, x["teachers"], x["room"], [(c, x["group"]) for c in gone])
        made[iso].append(dict(key=key_of(model, row, iso, names[iso]), p=x["p"], n=x["n"], classes=list(x["classes"]),
                              subject=x["subject"], group=x["group"], teachers=list(x["teachers"]),
                              left=[c for c in x["classes"] if any((x["d"], c, q) in took for q in span)],
                              runs=[q for q, s in zip(span, still) if s], whole=not runs,
                              special=" and ".join(c["name"] for c in copies if c["id"] in by)))
    return out, made


def _special_lessons(model, laid, ids, copies):
    """the copies' lessons on the laid dates as model lessons (copies in id order, then lesson id order). A class the model no
    longer has is dropped from its lesson; a lesson left with no class, or on a period that is neither lesson time nor a break for one
    of its classes (rule 9), is left out. Breaks, going home and "nothing then" are no lessons (_own_days)"""
    level = {c["name"]: c.get("level") or "" for c in model.get("classes") or []}
    slots = {}
    out = []
    for c in copies:
        dix_of = {iso: dix for iso, dix, cs in laid if any(c is y for y in cs)}
        for x in sorted(c.get("lessons") or [], key=lambda x: x["id"]):
            dix = dix_of.get(x.get("date"))
            if dix is None or x.get("kind"):
                continue
            p, n = x["p"], x.get("n") or 1
            classes = [k for k in dict.fromkeys(x.get("classes") or []) if k in level]
            for k in classes:
                if (k, dix) not in slots:
                    slots[(k, dix)] = rules.place_slots(model, k, dix)
            if not classes or any(q not in slots[(k, dix)] for k in classes for q in range(p, p + n)):
                continue
            out.append(dict(id=ids.take(), d=dix, p=p, n=n, level=level[classes[0]], block="", classes=classes, subject=x["name"],
                            group=x.get("group") or rules.ENTIRE, teachers=list(x.get("teachers") or []), room=x.get("room") or "",
                            ext=False, rain="", new=True, special=c["id"]))
            if x.get("rooms"):
                out[-1]["rooms"] = list(x["rooms"])
    return out


def _model(model, lessons, news):
    """dict(main model, lessons=...) with the teachers, rooms and subjects the special lessons name and the main lacks added
    (as ttgen.export._model adds a lesson's), the indexes rebuilt and the checks made again when the main has them"""
    m = dict(model, lessons=lessons)
    teachers = list(model.get("teachers") or [])
    have = {t["name"] for t in teachers}
    for x in news:
        for t in x["teachers"]:
            if t not in have:
                have.add(t)
                teachers.append(dict(name=t, short=t, dept="", allowance="", other=""))
    rooms = list(model.get("rooms") or [])
    have = {r["name"] for r in rooms}
    joined = {}      # several places as one text -> their single rooms: never a room of its own
    for x in news:
        if x.get("rooms"):
            joined[x["room"]] = rules.rooms_of(model, x)
        for name in x.get("rooms") or [x["room"]]:
            if name and name not in have:
                have.add(name)
                rooms.append(dict(name=name, kind="to be confirmed" if name == "TBC" else "other", capacity="", parts=[], equipment=[],
                                  configuration=""))
    if joined:
        m.update(joined=joined, room_parts=dict(model.get("room_parts") or {}, **joined))
    subjects = dict(model.get("subjects") or {})
    depts = list(dict.fromkeys(v.get("dept") or untagged(k) for k, v in subjects.items()))   # the departments in their colour order
    for x in news:
        s = x["subject"]
        if s not in subjects:
            k = untagged(s)
            if k not in depts:
                depts.append(k)
            subjects[s] = dict(short=abbrev(s), dept="", color=depts.index(k) % len(PALETTE))
    m.update(teachers=teachers, rooms=rooms, subjects=subjects)
    if "class_ix" in model:
        m["class_ix"] = {c["name"]: c for c in m.get("classes") or []}
    if "teacher_ix" in model:
        m["teacher_ix"] = {t["name"]: t for t in teachers}
    if "room_ix" in model:
        m["room_ix"] = {r["name"]: r for r in rooms}   # every room, combined venues and their rooms alike (as _model)
    if "checks" in model:
        m["checks"] = check_model(m)
    return m


def day_lessons(laid, iso, cal=None) -> list:
    """the laid model's lessons on that date's cycle day (for tests and review). A laid timetable knows its week; for anything
    else (the main timetable itself) pass cal. A date outside the laid week is refused"""
    model = laid["model"]
    week = (laid.get("meta") or {}).get("week")
    if week is not None:
        if iso not in week:
            raise ValueError("%s is not in the week this timetable was laid for." % iso)
        name = week[iso]
    else:
        name = school_day(cal or {}, model["days"], _date(iso))
    if name is None:
        return []
    d = model["days"].index(name)
    return [x for x in model["lessons"] if x["d"] == d]
