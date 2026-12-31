"""The planner's activities ("blocks") as rows of a special timetable, and back. Pure: reads no files and no clock.

A block is dict(id, p, n, name, kind, own, places, cps, teachers, classes, group): one activity of some classes on one date. kind is ""
(a lesson) or rules.BREAK, HOME or FREE. own: each class in its home room, a row a class; else one row in its places. cps: with
its classes' Class Parents, those free then; teachers: the ones added by name. Its rows share a block number; a row without one
(made on the class page) is a block of its own. The planner saves whole days, so every change is one call: set_days."""
import copy

from exams.days import nice
from specials import rules

KINDS = ("", rules.BREAK, rules.HOME, rules.FREE)
BLOCKS_MOST, DATES_MOST, PLACES_MOST = 200, 14, 12
HOME_NAME, FREE_NAME = rules.HOME_NAME, "Nothing then"
TOO_MANY = "That is too many activities for one day."


def parents_of(model) -> dict:
    """{class: its Class Parents}"""
    return {c["name"]: list(c.get("parents") or []) for c in model.get("classes") or []}


def homes_of(model) -> dict:
    """{class: its home room, "" for none}"""
    return {c["name"]: c.get("home") or "" for c in model.get("classes") or []}


# ------------------------------------------------------------------------------------------------ rows -> blocks
def blocks_of(sp, iso) -> list:
    """the date's blocks, by first period then number"""
    by = {}
    for x in sp.get("lessons") or []:
        if x["date"] == iso:
            by.setdefault(x["block"] if x.get("block") is not None else x["id"], []).append(x)
    out = []
    for number, rows in by.items():
        x, own = rows[0], bool(rows[0].get("own"))
        cps = bool(x.get("cps"))
        named = [t for r in rows for t in (r.get("named") or []) if cps] if cps else [t for r in rows for t in r["teachers"]]
        out.append(dict(id=number, p=x["p"], n=x["n"], name=HOME_NAME if x.get("kind") == rules.HOME else x["name"], kind=x.get("kind") or "", own=own,
                        places=[] if own else list(x.get("rooms") or ([x["room"]] if x["room"] else [])), cps=cps,
                        teachers=list(dict.fromkeys(named)), classes=[c for c in sp["classes"] if any(c in r["classes"] for r in rows)],
                        group=x.get("group") or rules.ENTIRE,
                        rows=[dict(classes=list(r["classes"]), teachers=list(r["teachers"]), room=r["room"]) for r in rows]))
    return sorted(out, key=lambda b: (b["p"], b["id"]))


# ------------------------------------------------------------------------------------------------ blocks -> rows
def _names(got, most) -> list:
    if not isinstance(got, list) or len(got) > most:
        raise TypeError("not a list of names")
    return list(dict.fromkeys(t for t in (rules._text(x).strip() for x in got) if t))


def _clean(sp, model, iso, b) -> dict:
    """the block as sent, checked: a TypeError for a shape no page sends, else a ValueError with the rules' sentence"""
    if not isinstance(b, dict):
        raise TypeError("not an activity")
    kind = b.get("kind") or ""
    if kind not in KINDS:
        raise TypeError("not a kind")
    number = b.get("id")
    if number is not None and (not isinstance(number, int) or isinstance(number, bool)):
        raise TypeError("not a number")
    name = HOME_NAME if kind == rules.HOME else rules._text(b.get("name") or "").strip() or (FREE_NAME if kind == rules.FREE else "")
    if not name:
        raise ValueError(rules.NO_NAME_LESSON)
    p, n = b.get("p"), b.get("n")
    if kind == rules.HOME and isinstance(p, int) and not isinstance(p, bool) and 0 <= p < model["NP"]:
        n = model["NP"] - p
    p, n = rules._span(model, p, n)
    asked = rules._classes(b.get("classes") if b.get("classes") is not None else [], sp, iso, p)
    if not asked:
        raise ValueError(rules.OUTSIDE.format(cls="No class", date=nice(iso), p=p + 1))
    out = dict(id=number, p=p, n=n, name=name, kind=kind, classes=[c for c in sp["classes"] if c in asked], own=False, places=[], cps=False,
               teachers=[], group=rules._text(b.get("group") or rules.ENTIRE))
    if kind:
        return out
    teachers = _names(b.get("teachers") or [], rules.TEACHERS_MAX)
    out.update(own=bool(b.get("own")), cps=bool(b.get("cps")), teachers=teachers)
    if not out["own"]:
        out["places"] = _names(b.get("places") or [], PLACES_MOST)
        if len(rules.JOIN.join(out["places"])) > 4 * rules.TEXT_MAX:
            raise TypeError("too long")
    return out


def _spread(b, parents, free) -> list:
    """[(classes, teachers, named)] for the block's rows. Own classrooms: a row a class; a Class Parent goes with their first class and
    a named teacher with their own class, else the first class with nobody, else the first class"""
    if b["kind"]:
        return [(b["classes"], [], [])]
    cps = {c: [t for t in parents.get(c) or [] if b["cps"] and free(t)] for c in b["classes"]}
    if not b["own"]:
        with_them = list(dict.fromkeys([t for c in b["classes"] for t in cps[c]] + b["teachers"]))
        return [(b["classes"], with_them, [t for t in b["teachers"]])]
    out, used = [], set()
    for c in b["classes"]:
        got = [t for t in cps[c] if t not in used]
        used.update(got)
        out.append(([c], got, []))
    for t in b["teachers"]:
        if t in used:
            continue
        used.add(t)
        row = (next((r for r in out if t in (parents.get(r[0][0]) or [])), None) or next((r for r in out if not r[1]), None) or out[0])
        row[1].append(t)
        row[2].append(t)
    return out


def _rows(b, iso, parents, homes, free) -> list:
    """the block's rows without their ids"""
    out = []
    for classes, teachers, named in _spread(b, parents, free):
        room = homes.get(classes[0]) or "" if b["own"] else rules.JOIN.join(b["places"])
        x = dict(date=iso, p=b["p"], n=b["n"], name=b["name"], classes=list(classes), teachers=list(teachers), room=room, group=b["group"])
        if b["kind"]:
            x["kind"] = b["kind"]
        if b["own"]:
            x["own"] = True
        if b["cps"]:
            x["cps"] = True
            if named:
                x["named"] = list(named)
        if len(b["places"]) > 1:
            x["rooms"] = list(b["places"])
        out.append(x)
    return out


def set_days(sp, model, cal, days, fresh=(), free=None) -> dict:
    """each date of days ({ISO date: [block]}) holds these blocks and no others. A cell an old row of the date held shows its main lesson
    again (nothing, when the timetable started empty), and so does every cell of the classes in fresh; then the blocks' cells are changed.
    A row of the same block and classes keeps its id. free(iso, name, block, blocks) says whether a Class Parent is free for a block
    (None: they all are). Returns {date: [each block's number, in the order sent]}; nothing changes when anything is refused"""
    if not isinstance(days, dict) or not days or len(days) > DATES_MOST or not isinstance(fresh, (list, tuple)):
        raise TypeError("not days of activities")
    out, parents, homes, numbers = copy.deepcopy(sp), parents_of(model), homes_of(model), {}
    number_of = lambda x: x["block"] if x.get("block") is not None else x["id"]
    for iso in sorted(days):
        blocks = days[iso]
        if not isinstance(blocks, list):
            raise TypeError("not a list of activities")
        if len(blocks) > BLOCKS_MOST:
            raise ValueError(TOO_MANY)
        if iso not in out["days"]:
            raise ValueError(rules.NO_SCHOOL_DAY)
        blocks = [_clean(out, model, iso, b) for b in blocks]
        sc, slots = rules.space(out, model, cal, iso, place=True), rules.space(out, model, cal, iso)
        old = [x for x in out["lessons"] if x["date"] == iso]
        back = {(c, q) for x in old for _, c, q in rules.row_cells(sc, x)} | {(c, q) for c in rules._classes(list(fresh), out, iso, 0) for q in sc.get(c, ())}
        row = out["changed"].get(iso) or {}
        for c in list(row):
            row[c] = [q for q in row[c] if (c, q) not in back or (out.get("start") == "empty" and q in slots.get(c, ()))]
        before = [x for x in (out.get("approved") or {}).get("lessons") or [] if x["date"] == iso]      # taken out and put back: what was approved again
        kept = {(number_of(x), tuple(x["classes"])): x["id"] for x in before + old}
        out["lessons"] = [x for x in out["lessons"] if x["date"] != iso]
        numbers[iso], seen = [], set()
        for b in blocks:
            number = b["id"] if b["id"] is not None and b["id"] not in seen and any(k[0] == b["id"] for k in kept) else None
            for x in _rows(b, iso, parents, homes, lambda t: free is None or free(iso, t, b, blocks)):
                rules._check_cells(out, model, cal, rules.row_cells(sc, x) or [(iso, c, b["p"]) for c in x["classes"]])
                x["id"] = kept.get((number, tuple(x["classes"]))) if number is not None else None
                if x["id"] is None:
                    x["id"] = rules._take_id(out)
                if number is None:
                    number = x["id"]
                if number != x["id"]:
                    x["block"] = number
                out["lessons"].append(x)
                rules._put_changed(out, rules.row_cells(sc, x))
            seen.add(number)
            numbers[iso].append(number)
    out["lessons"].sort(key=lambda x: x["id"])      # the order they were made in, as the class page keeps it: putting a day back is no change
    rules._tidy(out)
    sp.clear()
    sp.update(out)
    return numbers
