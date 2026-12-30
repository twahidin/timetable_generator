"""What a special timetable does to the main one, for the person who approves it, and what a new main publish does to an
approved one. Pure: reads no files and no clock, and writes nothing. Periods are 0-based in the answers and 1-based in sentences."""
from exams.days import bounds, hhmm, last_stamp, nice
from specials import rules
from specials.overlay import day_lessons, lay_on, week_of
from ttgen.spec import single_rooms

RELIEF_NEEDED = "{teacher}: {name} with {classes} in period {p}, and {main} on the main timetable then: relief needed."
ROOM_USED = "{room}: {name} in period {p}, and {main} uses it on the main timetable then."
FREE = "{cls} has nothing in period {p}: the class is free then."
FREE_SPAN = "{cls} has nothing in periods {a} to {b}: the class is free then."      # M5: free periods in a row, one line
# W3/R41: a changed cell whose special lessons there are all for groups leaves some of the class with nothing: the students of a
# group whose main lesson made way there, or (a whole-class lesson made way) everyone not in those groups. Periods in a row: one line
GROUP_FREE = "{cls}: students in {group} have nothing in period {p}: they are free then."
GROUP_FREE_SPAN = "{cls}: students in {group} have nothing in periods {a} to {b}: they are free then."
REST_FREE = "{cls}: students not in {groups} have nothing in period {p}: they are free then."
REST_FREE_SPAN = "{cls}: students not in {groups} have nothing in periods {a} to {b}: they are free then."
HOME = "{classes} {go} home at {time}."
NO_BREAK = "{classes} {have} no recess or lunch on this day."
NOT_THERE = "{teacher}: not available in period {p}, and is with {name}."
NOBODY = "{name} in period {p}: nobody is with {classes}."
CUT = "{cls} {subject}, periods {a} to {b}: only {runs} {verb}."
MADE_WAY = "{n} main lessons make way."
MADE_WAY_ONE = "1 main lesson makes way."
FREE_THEN = " Free then: {teachers}."
CHECKED_AGAIN = "Checked again for the timetable published on {stamp}:"
CLASS_GONE = "{name} on {date}, period {p}: {cls} is no longer on the timetable."
NOT_LESSON_NOW = "{name} on {date}, period {p}: no longer lesson time for {cls}."


def _names(items) -> str:
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else (items[0] if items else "")


def _main(y) -> str:
    """a main lesson as the sentences name it: its classes then its subject ("3B Maths")"""
    return "%s %s" % (_names(list(y["classes"])), y["subject"])


def _runs(qs) -> list:
    """sorted periods as (first, last) of each run in a row: [0, 1, 3] -> [(0, 1), (3, 3)]"""
    out = []
    for q in qs:
        if out and q == out[-1][1] + 1:
            out[-1][1] = q
        else:
            out.append([q, q])
    return [tuple(r) for r in out]


def made_way_line(n, freed) -> str:
    """"1 main lesson makes way." / "3 main lessons make way. Free then: Mr A and Ms B." (the second sentence only when someone is freed)"""
    return (MADE_WAY_ONE if n == 1 else MADE_WAY.format(n=n)) + (FREE_THEN.format(teachers=_names(list(freed))) if freed else "")


def cut_line(cls, subject, a, b, runs) -> str:
    """a, b and runs are 1-based periods: "3A Maths, periods 7 to 9: only periods 7 and 9 run." """
    word = "period %d" % runs[0] if len(runs) == 1 else "periods " + _names(["%d" % q for q in runs])
    return CUT.format(cls=cls, subject=subject, a=a, b=b, runs=word, verb="runs" if len(runs) == 1 else "run")


def _span(x) -> range:
    return range(x["p"], x["p"] + (x.get("n") or 1))


def _both(x, y) -> list:
    """the periods two lessons share"""
    return sorted(set(_span(x)) & set(_span(y)))


def _whole(group) -> bool:
    """"Entire Class" and an empty group both mean the whole class"""
    return not group or group == rules.ENTIRE


def left_out(cls, qs, mine, way) -> list:
    """W3/R41: (first period, sentence) for the students of cls left with nothing in its changed periods qs: in a period where the
    special lessons of cls (mine: the laid special lessons) are all for groups, the students of each group whose main lesson made way
    there (way: the made-way entries) and is not one of them, and, when a whole-class main lesson made way there, everyone not in those
    groups. A period with no special lesson for cls is not said here (FREE says it). Periods in a row are one line"""
    missing = {}   # ("group", group) or ("rest", groups) -> periods
    for q in qs:
        here = [x for x in mine if cls in x["classes"] and q in _span(x)]
        groups = sorted({x.get("group") or rules.ENTIRE for x in here})
        if not here or any(_whole(g) for g in groups):
            continue
        for e in way:
            if cls not in e["left"] or not e["p"] <= q < e["p"] + e["n"]:
                continue
            g = e.get("group") or rules.ENTIRE
            key = ("rest", tuple(groups)) if _whole(g) else ("group", g) if g not in groups else None
            if key and q not in missing.setdefault(key, []):
                missing[key].append(q)
    out = []
    for (kind, g), got in missing.items():
        for a, b in _runs(sorted(got)):
            if kind == "group":
                text = GROUP_FREE.format(cls=cls, group=g, p=a + 1) if a == b else GROUP_FREE_SPAN.format(cls=cls, group=g, a=a + 1, b=b + 1)
            else:
                names = _names(list(g))
                text = REST_FREE.format(cls=cls, groups=names, p=a + 1) if a == b else REST_FREE_SPAN.format(cls=cls, groups=names, a=a + 1, b=b + 1)
            out.append((a, text))
    return sorted(out, key=lambda r: r[0])


def _day_lines(sp, model, laid, cal, iso) -> list:
    """(first period, order, sentence): who goes home when, and the classes of its rows that day left with no recess or lunch at all"""
    rows = [x for x in sp.get("lessons") or [] if x["date"] == iso]
    out, at, bnds = [], {}, bounds(model)
    for x in rows:
        if x.get("kind") == rules.HOME:
            at.setdefault(x["p"], []).extend(x["classes"])
    for p, classes in sorted(at.items()):
        out.append((p, 0, HOME.format(classes=_names(classes), go="goes" if len(classes) == 1 else "go", time=hhmm(bnds[p][0]))))
    d = rules.day_index(model, cal, iso)
    has = lambda m, c: bool(set(rules.day_codes(m, c, d) or "") & set("RU"))
    named = {c for x in rows for c in x["classes"]}
    none = [c for c in sp.get("classes") or [] if c in named and d is not None and has(model, c) and not has(laid["model"], c)]
    if none:
        out.append((-1, 1, NO_BREAK.format(classes=_names(none), have="has" if len(none) == 1 else "have")))
    return out


def review(sp, pub, cal, others, people=None) -> dict:
    """dict(lessons, made_way, freed, relief, rooms, told, refused) for sp as it is now, laid with the other special timetables'
    approved copies (others) on each calendar week of its dates:
    lessons: how many special lessons it has; made_way: main lessons that make way (some or all of a lesson); freed: {date: the
    teachers whose lesson does not run at all then and who are not in a special lesson then}; relief: each teacher at a special
    lesson whose own main lesson runs then, dict(teacher, date, p, n, classes, subject) of that main lesson; rooms: the rooms a
    special lesson takes from a main lesson that runs; told: {date: sentences in period order}; refused: specials.rules.refusals.
    people ({date: specials.people.day_people}) also tells who is with a special lesson and not available then"""
    main = getattr(pub, "main", pub)
    model = main["model"]
    copies = [rules.as_laid(sp)] + list(others or [])
    weeks, told, freed, relief, rooms, total = {}, {}, {}, [], [], 0
    known = {c["name"] for c in model.get("classes") or []}
    parts = model.get("room_parts") or {}
    for iso in sorted(sp.get("days") or {}):
        monday = week_of(iso)[0].isoformat()
        if monday not in weeks:
            weeks[monday] = lay_on(main, copies, cal, iso)
        laid = weeks[monday]
        day = day_lessons(laid, iso, cal)
        mine = sorted((x for x in day if x.get("special") == sp["id"]), key=lambda x: (x["p"], x["id"]))
        mains = [x for x in day if not x.get("special")]
        changed = (sp.get("changed") or {}).get(iso) or {}
        # the main lessons that made way for this special timetable: the made-way entries holding a cell it changed
        way = [e for e in ((laid.get("meta") or {}).get("made_way") or {}).get(iso, [])
               if any(q in (changed.get(c) or ()) for c in e["left"] for q in range(e["p"], e["p"] + e["n"]))]
        total += len(way)
        lines = []   # (period, order, text)
        out = set()
        for e in way:
            if not e["whole"]:
                continue
            for name in e["teachers"]:
                if not any(name in y["teachers"] and _both(e, y) for y in day):
                    out.add(name)
        if out:
            freed[iso] = sorted(out)
        if way:
            lines.append((-1, 0, made_way_line(len(way), freed.get(iso, []))))
        for x in mine:
            for name in x["teachers"]:
                for y in mains:
                    if name in y["teachers"] and _both(x, y):
                        key = (name, iso, y["p"], y["n"], y["subject"], tuple(y["classes"]))
                        if not any(key == (r["teacher"], r["date"], r["p"], r["n"], r["subject"], tuple(r["classes"])) for r in relief):
                            relief.append(dict(teacher=name, date=iso, p=y["p"], n=y["n"], classes=list(y["classes"]), subject=y["subject"]))
                            q = _both(x, y)[0]
                            lines.append((q, 1, RELIEF_NEEDED.format(teacher=name, name=x["subject"], classes=_names(x["classes"]),
                                                                    p=q + 1, main=_main(y))))
                off = [q for q in ((people or {}).get(iso) or {}).get(name, {}).get("off", ()) if q in _span(x)]
                if off:
                    lines.append((off[0], 1, NOT_THERE.format(teacher=name, p=off[0] + 1, name=x["subject"])))
            used = set(rules.rooms_of(model, x))
            for y in mains:
                shared = [r for r in single_rooms(y["room"], parts) if r in used] if y["room"] and used else []
                if shared and _both(x, y):
                    if shared[0] not in rooms:
                        rooms.append(shared[0])
                    lines.append((_both(x, y)[0], 2, ROOM_USED.format(room=shared[0], name=x["subject"], p=_both(x, y)[0] + 1, main=_main(y))))
        for x in sorted((x for x in sp.get("lessons") or [] if x["date"] == iso and x.get("cps") and not x["teachers"]), key=lambda x: x["id"]):
            lines.append((x["p"], 3, NOBODY.format(name=x["name"], p=x["p"] + 1, classes=_names(x["classes"]))))
        lines += _day_lines(sp, model, laid, cal, iso)
        slots = rules.space(sp, model, cal, iso)
        away = {(c, q) for x in sp.get("lessons") or [] if x["date"] == iso and x.get("kind") in (rules.HOME, rules.BREAK) for c in x["classes"] for q in _span(x)}
        for cls in sp.get("classes") or []:
            if cls not in known:
                continue
            free = [q for q in sorted(changed.get(cls) or []) if q in slots.get(cls, ()) and (cls, q) not in away
                    and not any(cls in y["classes"] and q in _span(y) for y in day)]
            for a, b in _runs(free):      # periods in a row are one line, at its first period
                lines.append((a, 3, FREE.format(cls=cls, p=a + 1) if a == b else FREE_SPAN.format(cls=cls, a=a + 1, b=b + 1)))
            for a, text in left_out(cls, sorted(changed.get(cls) or []), mine, way):    # W3: some of the class with nothing
                lines.append((a, 3, text))
        for e in way:
            span = list(range(e["p"], e["p"] + e["n"]))
            if e["whole"] or e["runs"] == span:
                continue
            for cls in e["left"]:
                kept = [q for q in span if q not in (changed.get(cls) or ())]
                if kept and kept != span:
                    lines.append((e["p"], 4, cut_line(cls, e["subject"], e["p"] + 1, e["p"] + e["n"], [q + 1 for q in kept])))
        told[iso] = list(dict.fromkeys(text for _, _, text in sorted(lines, key=lambda r: r[:2])))
    relief.sort(key=lambda r: (r["date"], r["p"], r["teacher"]))
    return dict(lessons=len(rules.lesson_rows(sp)), made_way=total, freed=freed, relief=relief, rooms=rooms, told=told,
                refused=rules.refusals(sp, model, cal, others))


def checked_again(sp, pub, cal) -> list:
    """what no longer fits when the approved copy is laid on the new main timetable pub: the CHECKED_AGAIN line, then a line for each
    class the model no longer has and each lesson whose period is no longer lesson time for a class (the overlay leaves such a
    lesson out); [] when it all fits or there is no approved copy. A room or teacher no longer in the setup is kept as written"""
    ap = rules.as_approved(sp)
    if not ap:
        return []
    main = getattr(pub, "main", pub)
    model = main["model"]
    known = {c["name"] for c in model.get("classes") or []}
    out = []
    for x in sorted(ap.get("lessons") or [], key=lambda x: (x["date"], x["p"], x["id"])):
        d = rules.day_index(model, cal, x["date"]) if x["date"] in (ap.get("days") or {}) else None
        if d is None:
            continue
        for c in x.get("classes") or []:
            if c not in known:
                out.append(CLASS_GONE.format(name=x["name"], date=nice(x["date"]), p=x["p"] + 1, cls=c))
                continue
            slots = rules.place_slots(model, c, d)
            bad = [q for q in range(x["p"], x["p"] + (x.get("n") or 1)) if q not in slots]
            if bad and not (x.get("kind") in rules.LOOSE and len(bad) < (x.get("n") or 1)):
                out.append(NOT_LESSON_NOW.format(name=x["name"], date=nice(x["date"]), p=bad[0] + 1, cls=c))
    if not out:
        return []
    stamp = nice(last_stamp((main.get("meta") or {}).get("published_at")))
    return [CHECKED_AGAIN.format(stamp=stamp)] + list(dict.fromkeys(out))
