"""Who is free for an activity of a special timetable. Pure: reads no files. why_not is written twice, here and in static/specials-free.js
(the page asks while a block is being dragged); tests/free_vectors.json holds the cases both must answer the same."""
from relief import free as _free
from relief import lessons as _lessons
from specials import rules
from specials.overlay import lay_on

NOT_AVAILABLE = "not available"


def day_people(pub, settings, records, links, sp, others, cal, iso, staff) -> dict:
    """{name: dict(levels, main=[dict(p, n, classes, subject)], other=[dict(p, n, name)], off=[periods])} for each of staff (entries of
    people.people) on the date: levels, whose classes they teach; main, their main lessons, and other, their special lessons of others
    (the other special timetables laid), both as they run with sp left out; off, the periods relief's own check keeps them from
    (away, on duty, giving relief, blocked out, outside their hours), never why. The planned absences sp itself made in relief are
    not counted, nor are the "never give relief" list and being left out of relief for some dates: those are about relief alone"""
    main = getattr(pub, "main", pub)
    model = main["model"]
    laid = lay_on(main, others, cal, iso) if others else main
    d = rules.day_index(model, cal, iso)
    if d is None:
        return {}
    date, day, NP = _free._date(iso), model["days"][d], model["NP"]
    bnds, block_outs = _free.bounds(model), _free.day_rules(model.get("setup"))
    level = {c["name"]: c.get("level") for c in model.get("classes") or []}
    mine = lambda r: isinstance(r.get("exams"), dict) and r["exams"].get("kind") == "special" and r["exams"].get("id") == sp.get("id")
    near = [r for r in records if not r.get("cancelled") and not mine(r)
            and (iso in [_free._iso(x) for x in r.get("dates") or []] or any(_free._iso(x["date"]) == iso for x in r.get("lessons") or []))]
    teaches, on = {}, {}
    for x in model.get("lessons") or []:
        for t in x.get("teachers") or []:
            teaches.setdefault(t, set()).update(level.get(c) for c in x.get("classes") or [])
    for x in laid["model"].get("lessons") or []:
        if x["d"] == d:
            for t in x.get("teachers") or []:
                on.setdefault(t, []).append(x)
    out = {}
    for who in staff:
        name = who["name"]
        me = dict(levels=[lv for lv in model.get("levels") or [] if lv in teaches.get(name, ())], main=[], other=[], off=[])
        for x in _lessons.on_date(laid, cal, name, date) if name in on else ():
            if x.get("special"):
                me["other"].append(dict(p=x["p"], n=x["n"], name=x["subject"]))
            elif links is None or not links.stopped(x):
                me["main"].append(dict(p=x["p"], n=x["n"], classes=x["classes"], subject=x["subject"]))
        for p in range(NP):
            got = _free.kept_out(settings, near, links, block_outs, who, day, date, p, 1, bnds)
            if got["why"] or got["silent"]:
                me["off"].append(p)
        out[name] = me
    return out


def _meet(a, b) -> bool:
    return a["p"] < b["p"] + b["n"] and b["p"] < a["p"] + a["n"]


def _outside(person, blocks, empty, b) -> str:
    """why the person is not free for all of b, its other activities apart; "" when they are. empty: {class: [periods]} with no lesson then"""
    for x in person["main"]:
        for q in range(max(x["p"], b["p"]), min(x["p"] + x["n"], b["p"] + b["n"])):
            if not all(q in (empty.get(c) or ()) or any(c in y["classes"] and y["p"] <= q < y["p"] + y["n"] for y in blocks) for c in x["classes"]):
                return "teaching %s %s" % (", ".join(x["classes"][:3]) + (" and others" if len(x["classes"]) > 3 else ""), x["subject"])
    for x in person["other"]:
        if _meet(x, b):
            return "at " + x["name"]
    return NOT_AVAILABLE if any(b["p"] <= q < b["p"] + b["n"] for q in person["off"]) else ""


def why_not(person, name, blocks, i, parents, empty=None) -> str:
    """why name (person: their day_people) is not free for the whole of blocks[i], among the date's blocks; "" when they are. A main lesson
    runs in a period unless every class of it is on a block then. On another activity: named on it, or there as a Class Parent (a
    Class Parent of two activities at once is at the first)"""
    b, empty = blocks[i], empty or {}
    out = _outside(person, blocks, empty, b)
    if out:
        return out
    is_parent = lambda x: bool(x.get("cps")) and any(name in (parents.get(c) or ()) for c in x["classes"])
    for j, x in enumerate(blocks):
        if j == i or x.get("kind") or not _meet(x, b):
            continue
        if name in x["teachers"]:
            return "at " + x["name"]
        if is_parent(x) and not (is_parent(b) and i < j) and not _outside(person, blocks, empty, x):
            return "at " + x["name"]
    return ""


def free_for(sp, people, parents, fresh=()):
    """the free(iso, name, block, blocks) that blocks.set_days asks, from {date: day_people}; someone it does not know is free. fresh: the
    classes about to start again from their usual lessons"""
    empty = empties(sp, fresh)

    def free(iso, name, b, bs):
        person = (people.get(iso) or {}).get(name)
        return person is None or not why_not(person, name, bs, next(i for i, x in enumerate(bs) if x is b), parents, empty.get(iso))
    return free


def empties(sp, fresh=()) -> dict:
    """{date: {class: [the changed periods no row of it holds]}}: nothing runs there, whatever block is moved"""
    out = {}
    for iso, row in (sp.get("changed") or {}).items():
        held = {(c, q) for x in sp.get("lessons") or [] if x["date"] == iso for c in x["classes"] for q in range(x["p"], x["p"] + x["n"])}
        stays = sp.get("start") == "empty"      # its cells never go back to the main lesson, so a held one is empty too once its block moves
        got = {c: [q for q in qs if stays or (c, q) not in held] for c, qs in row.items() if stays or c not in fresh}
        out[iso] = {c: qs for c, qs in got.items() if qs}
    return out
