"""What the chat beside the special timetable planner does to the days: activities put in, changed, taken out and taken back, and the
days as the AI is shown them. Pure: no files, no clock, no Flask. Each call works on the record it is given as it stands now, through
the planner's own rules (specials.blocks.set_days), one activity at a time: what cannot be is a sentence in "left", and the rest goes in.

No item can name a teacher. An activity changed keeps its teachers; one put in has nobody, or its classes' Class Parents (cps).
free (here and below): None, or a function that is given the record and returns the free(iso, name, block, blocks) set_days asks.

A result is dict(parts, done, left, notes, lines): parts {"<date>:<number>": [before, after]}, a block as the planner sends it or None;
done, the activities in words; notes, what was put otherwise than asked; lines, the numbers of a document's lines that gave something."""
import re

from exams.days import bounds, hhmm, nice
from specials import blocks as _blocks
from specials import rules as _rules

KINDS = dict(lesson="", dismissal=_rules.HOME, nothing=_rules.FREE)
KINDS["break"] = _rules.BREAK
WORDS = {v: k for k, v in KINDS.items()}
NO_DATE = "{day} is not a date of this special timetable."
NO_ID = "There is no activity {id} on {day}."
NO_WHO = "it does not say which classes."
NOT_OURS = "{who} {are} not in this special timetable."
NOT_TIME = "{said} is not a time."
NO_END = "say when it ends."
BACKWARDS = "give a time that ends after it starts."
OUT_OF_DAY = "The school day is {a} to {b}."
NO_ROOM = "{name}: {said} {are} not a room of the timetable, so {it} not put in as a place."
NOTHING_NEW = "nothing in that changes it."
NO_START = "say when it starts."
LONG_NAME = f"its name is too long: {_rules.TEXT_MAX} letters at most."
NOT_SO = "it cannot be put so."


def _and(xs) -> str:
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def _key(x) -> str:
    return "".join(str(x or "").split()).casefold()


def _sent(sp, iso) -> list:
    return [{k: v for k, v in b.items() if k != "rows"} for b in _blocks.blocks_of(sp, iso)]


def _levels(sp, model) -> dict:
    """{level: its classes in this special timetable}, in the timetable's order"""
    level = {c["name"]: c.get("level") for c in model.get("classes") or []}
    out = {lv: [c for c in sp["classes"] if level.get(c) == lv] for lv in model.get("levels") or []}
    return {lv: cs for lv, cs in out.items() if cs}


def who_words(sp, model, classes) -> str:
    """classes in words: a level whose every class here is among them by its name"""
    whole = {lv: cs for lv, cs in _levels(sp, model).items() if set(cs) <= set(classes)}
    rest = [c for c in classes if not any(c in cs for cs in whole.values())]
    return _and(list(whole) + rest)


# ------------------------------------------------------------------------------------------------ times, classes and places
def _minutes(said):
    m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*", said) if isinstance(said, str) else None
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError(NOT_TIME.format(said=str(said)[:40]))
    return int(m[1]) * 60 + int(m[2])


def _near(at, edges, late) -> int:
    """the index of the edge nearest to at; of two as near the later one when late, else the earlier"""
    return min(range(len(edges)), key=lambda i: (abs(edges[i] - at), -i if late else i))


def snap(start, end, model) -> tuple:
    """(first period, how many, what was made of it or "") for clock times; end None: to the end of the day"""
    bnds = bounds(model)
    a, b = _minutes(start), bnds[-1][1] if end is None else _minutes(end)
    if b <= a:
        raise ValueError(BACKWARDS)
    if a >= bnds[-1][1] or b <= bnds[0][0]:
        raise ValueError(OUT_OF_DAY.format(a=hhmm(bnds[0][0]), b=hhmm(bnds[-1][1])))
    p = _near(a, [x[0] for x in bnds], False)
    n = max(_near(b, [x[1] for x in bnds], True) + 1 - p, 1)
    got = (bnds[p][0], bnds[p + n - 1][1])
    return p, n, "" if got == (a, b) else f"{hhmm(a)} to {hhmm(b)} became {hhmm(got[0])} to {hhmm(got[1])}."


def _classes(sp, model, levels, classes) -> list:
    """the classes of this special timetable that the levels and classes named mean; ValueError for one it does not have"""
    by = {_key(lv): cs for lv, cs in _levels(sp, model).items()}
    one = {_key(c): [c] for c in sp["classes"]}
    got, no = set(), []
    for said, known in [(x, by) for x in levels or []] + [(x, one) for x in classes or []]:
        found = known.get(_key(said)) or (one if known is by else by).get(_key(said))
        if found:
            got.update(found)
        else:
            no.append(str(said)[:40])
    if no:
        raise ValueError(NOT_OURS.format(who=_and(no), are="is" if len(no) == 1 else "are"))
    if not got:
        raise ValueError(NO_WHO)
    return [c for c in sp["classes"] if c in got]


def _places(model, said) -> tuple:
    """(the rooms of the timetable the words mean, the words that mean none)"""
    by = {}
    for n in [r["name"] for r in model.get("rooms") or []] + list(model.get("room_parts") or {}):
        by.setdefault(_key(n), n)
    got, no = [], []
    for x in said or []:
        room = by.get(_key(x)) or by.get(_key(re.sub(r"^\s*the\s+", "", str(x), flags=re.I)))
        (got if room else no).append(room or str(x).strip()[:60])
    return list(dict.fromkeys(got)), [x for x in no if x]


def words(sp, model, iso, b) -> str:
    """an activity in words: "Hall talk (Sec 3, Mon 5 Oct, 08:00 to 10:00, Hall)" """
    bnds = bounds(model)
    when = f"from {hhmm(bnds[b['p']][0])}" if b["kind"] == _rules.HOME else f"{hhmm(bnds[b['p']][0])} to {hhmm(bnds[b['p'] + b['n'] - 1][1])}"
    where = "own classrooms" if b["own"] else ", ".join(b["places"])
    return f"{b['name']} ({', '.join(x for x in (who_words(sp, model, b['classes']), nice(iso), when, where) if x)})"


# ------------------------------------------------------------------------------------------------ one change after another
def _run(sp, model, cal, items, one) -> dict:
    """one(item, out) for each item; a ValueError from it is that item's sentence. Then the parts: what each date has now against before"""
    was = {iso: _sent(sp, iso) for iso in sp["days"]}
    out = dict(parts={}, done=[], left=[], notes=[], lines=set(), tied=[])
    for x in items:
        one(x, out)
    for iso, had in was.items():
        a, b = {x["id"]: x for x in had}, {x["id"]: x for x in _sent(sp, iso)}
        for k in list(a) + [k for k in b if k not in a]:
            if a.get(k) != b.get(k):
                out["parts"][f"{iso}:{k}"] = [a.get(k), b.get(k)]
    out["tied"] = _tied(out["tied"], out["parts"])
    return out


def _tied(pairs, parts) -> list:
    """the keys one activity had, from pairs (the one before, the one after), as groups of those among parts"""
    out = []
    for a, b in pairs:
        ks = next((ks for ks in out if ks[-1] == a), None)
        if ks is None:
            out.append([a, b])
        else:
            ks.append(b)
    out = [[k for k in dict.fromkeys(ks) if k in parts] for ks in out]
    return [ks for ks in out if len(ks) > 1]


def _save(sp, model, cal, days, free) -> dict:
    try:
        return _blocks.set_days(sp, model, cal, days, (), free(sp) if free else None)
    except TypeError:                                           # more places than an activity may have, say: that item's sentence, and the rest goes in
        raise ValueError(NOT_SO) from None


def _name(x) -> str:
    if len(x) > _rules.TEXT_MAX:
        raise ValueError(LONG_NAME)
    return x


def _with_places(b, x, model, notes):
    """the block's places, own classrooms and Class Parents as an item says them; what it does not say stays"""
    if x.get("places"):
        got, no = _places(model, x["places"])
        if no:
            notes.append(NO_ROOM.format(name=b["name"], said=_and(no), are="is" if len(no) == 1 else "are", it="it was" if len(no) == 1 else "they were"))
        if got:
            b.update(own=False, places=got)
    if x.get("own_classrooms") is not None and not (x.get("places") and not x["own_classrooms"]):
        if x["own_classrooms"]:
            b.update(own=True, places=[], cps=b["cps"] or not b["teachers"])
        else:
            b["own"] = False
    if x.get("class_parents") is not None:
        b["cps"] = bool(x["class_parents"])


def put(sp, model, cal, items, free=None) -> dict:
    """the activities of items go in: dict(dates, start, end or None, name, kind, levels, classes, places, own_classrooms, class_parents, lines)"""
    def one(x, out):
        name = str(x.get("name") or "").strip() or {"dismissal": _rules.HOME_NAME, "nothing": _blocks.FREE_NAME, "break": "Break"}.get(x.get("kind"), "Activity")
        try:
            kind = KINDS[x.get("kind") or "lesson"]
            _name(name)
            if x.get("start") is None:
                raise ValueError(NO_START)
            if x.get("end") is None and kind != _rules.HOME:
                raise ValueError(NO_END)
            classes = _classes(sp, model, x.get("levels"), x.get("classes"))
            p, n, moved = snap(x.get("start"), None if kind == _rules.HOME else x["end"], model)
        except ValueError as e:
            out["left"].append(f"{name[:60]}{'...' if len(name) > 60 else ''}: {e}")
            return
        b, notes = dict(id=None, p=p, n=n, name=name, kind=kind, own=False, places=[], cps=False, teachers=[], classes=classes, group=_rules.ENTIRE), []
        if not kind:
            _with_places(b, x, model, notes)
        some = False
        for iso in dict.fromkeys(x.get("dates") or []):
            if iso not in sp["days"]:
                out["left"].append(f"{name}: {NO_DATE.format(day=nice(iso))}")
                continue
            have = _sent(sp, iso)
            same = next((y for y in have if (_key(y["name"]), y["kind"], y["p"], y["n"], y["classes"]) == (_key(_rules.HOME_NAME if kind == _rules.HOME else name), kind, p, n, classes)), None)
            if same:
                some = True
                out["left"].append(f"{words(sp, model, iso, same)} is there already.")
                continue
            try:
                number = _save(sp, model, cal, {iso: have + [b]}, free)[iso][-1]
            except ValueError as e:
                out["left"].append(f"{words(sp, model, iso, b)}: {e}")
                continue
            some = True
            out["done"].append(words(sp, model, iso, next(y for y in _sent(sp, iso) if y["id"] == number)))
        if some:
            out["lines"].update(i for i in x.get("lines") or [] if isinstance(i, int))
            out["notes"] += ([f"{name}: {moved}"] if moved else []) + notes
    return _run(sp, model, cal, items, one)


def _found(sp, x):
    """(the date's blocks, the one an item means), or ValueError"""
    iso = x.get("date")
    if iso not in sp["days"]:
        raise ValueError(NO_DATE.format(day=nice(iso)))
    have = _sent(sp, iso)
    b = next((y for y in have if y["id"] == x.get("id")), None)
    if b is None:
        raise ValueError(NO_ID.format(id=x.get("id"), day=nice(iso)))
    return have, b


def change(sp, model, cal, items, free=None) -> dict:
    """the activities of items are changed: dict(date, id) and any of to_date, start, end, name, levels, classes, places, own_classrooms,
    class_parents. A start alone keeps its length; an end alone its start"""
    bnds = bounds(model)

    def one(x, out):
        try:
            have, b = _found(sp, x)
        except ValueError as e:
            out["left"].append(str(e))
            return
        iso, to, new, notes, called = x["date"], x.get("to_date") or x["date"], dict(b), [], words(sp, model, x["date"], b)
        try:
            if to not in sp["days"]:
                raise ValueError(NO_DATE.format(day=nice(to)))
            if str(x.get("name") or "").strip() and b["kind"] != _rules.HOME:
                new["name"] = _name(str(x["name"]).strip())
            if x.get("levels") or x.get("classes"):
                new["classes"] = _classes(sp, model, x.get("levels"), x.get("classes"))
            if x.get("start") is not None or x.get("end") is not None:
                start = x.get("start") if x.get("start") is not None else hhmm(bnds[b["p"]][0])
                long = bnds[b["p"] + b["n"] - 1][1] - bnds[b["p"]][0]
                end = None if b["kind"] == _rules.HOME else x["end"] if x.get("end") is not None else hhmm(_minutes(start) + long)
                new["p"], new["n"], moved = snap(start, end, model)
                notes += [f"{new['name']}: {moved}"] if moved else []
            if not b["kind"]:
                _with_places(new, x, model, notes)
            if new == b and to == iso:
                raise ValueError(NOTHING_NEW)
            if to == iso:
                number = _save(sp, model, cal, {iso: [new if y is b else y for y in have]}, free)[iso][have.index(b)]
            else:
                number = _save(sp, model, cal, {iso: [y for y in have if y is not b], to: _sent(sp, to) + [dict(new, id=None)]}, free)[to][-1]
        except ValueError as e:
            out["left"].append(f"{called} stays as it is: {e}")
            out["notes"] += [x for x in notes if "not a room" in x]
            return
        if to != iso or number != b["id"]:
            out["tied"].append((f"{iso}:{b['id']}", f"{to}:{number}"))
        out["done"].append(words(sp, model, to, next(y for y in _sent(sp, to) if y["id"] == number)))
        out["notes"] += notes
    return _run(sp, model, cal, items, one)


def remove(sp, model, cal, items, free=None) -> dict:
    """the activities of items (dict(date, id)) are taken out: the normal lessons of their time are back"""
    def one(x, out):
        try:
            have, b = _found(sp, x)
            _save(sp, model, cal, {x["date"]: [y for y in have if y is not b]}, free)
        except ValueError as e:
            out["left"].append(str(e))
            return
        out["done"].append(words(sp, model, x["date"], b))
    return _run(sp, model, cal, items, one)


# ------------------------------------------------------------------------------------------------ taken back
def back(sp, model, cal, parts, free=None, tied=()) -> dict:
    """the parts still as a change left them are put back as they were before it -> dict(back=[their keys], stay=[the others in words], n, all:
    how many of how many activities, moved={key: the key it has now}): an activity that was taken out has another number when it is there
    again. tied: the keys of one activity that got another date or number, which go back together or not at all"""
    days, out = {}, dict(back=[], stay=[], moved={})
    groups = [[k for k in ks if k in parts] for ks in tied]
    groups += [[k] for k in parts if not any(k in ks for ks in groups)]

    def place(key):
        iso, _, number = key.partition(":")
        now = days.setdefault(iso, _sent(sp, iso)) if iso in sp["days"] else []
        return iso, now, next((i for i, b in enumerate(now) if str(b["id"]) == number), None)

    def same(key):
        iso, now, at = place(key)
        return iso in sp["days"] and (now[at] if at is not None else None) == parts[key][1]
    groups = [ks for ks in groups if ks]
    for ks in groups:
        if not all(map(same, ks)):
            k = next((k for k in ks if parts[k][1]), ks[0])     # where it was left
            out["stay"].append(f"{(parts[k][1] or parts[k][0])['name']} ({nice(k.partition(':')[0])})")
            continue
        for key in ks:
            before, (iso, now, at) = parts[key][0], place(key)
            now[len(now) if at is None else at:len(now) if at is None else at + 1] = [before] if before else []
            out["back"].append(key)
    touched = [iso for iso in days if any(k.startswith(iso + ":") for k in out["back"])]
    for i in range(0, len(touched), _blocks.DATES_MOST):        # as many dates as one save takes; the record is written once, after all of them
        some = {iso: days[iso] for iso in touched[i:i + _blocks.DATES_MOST]}
        numbers = _save(sp, model, cal, some, free)
        for iso, bs in some.items():
            out["moved"].update({f"{iso}:{b['id']}": f"{iso}:{n}" for b, n in zip(bs, numbers[iso]) if b["id"] != n})
    return dict(out, n=len(groups) - len(out["stay"]), all=len(groups))


def moved(parts, to) -> dict:
    """the parts of another change under the numbers their activities have now"""
    def one(b, key):
        return dict(b, id=int(to[key].partition(":")[2])) if b and key in to else b
    return {to.get(k, k): [one(b, k) for b in pair] for k, pair in parts.items()}


# ------------------------------------------------------------------------------------------------ what the AI reads
def _runs(periods, bnds) -> list:
    out = []
    for q in sorted(periods):
        if out and out[-1][1] == q:
            out[-1][1] = q + 1
        else:
            out.append([q, q + 1])
    return [f"{hhmm(bnds[a][0])} to {hhmm(bnds[b - 1][1])}" for a, b in out]


CLASHES = 20                                        # said of them at most; the days show them all


def clashes(said, model) -> list:
    """the rules' sentences on clashes, each said once with its times and not once for each period"""
    got, bnds = {}, bounds(model)
    for text in said:
        m = re.search(r"\bperiod (\d+)\b", text)
        p = int(m.group(1)) - 1 if m else -1
        if 0 <= p < len(bnds):
            got.setdefault((text[:m.start()], text[m.end():]), []).append(p)
        else:
            got[(text, None)] = []
    out = [a if b is None else a + _and(_runs(ps, bnds)) + b for (a, b), ps in got.items()]
    more = len(out) - CLASHES
    return out if more <= 0 else out[:CLASHES] + [f"There {'is 1 more clash' if more == 1 else f'are {more} more clashes'}, shown on the days."]


def read(sp, model, cal, dates=None) -> dict:
    """the special timetable as the AI is shown it: its dates, each with its activities by number, its levels, the rooms and the times. Of
    teachers only how many are on an activity: never a name, who is free, or who is in charge"""
    bnds, levels = bounds(model), _levels(sp, model)
    out = dict(name=sp["name"], classes=levels, day_starts=hhmm(bnds[0][0]), day_ends=hhmm(bnds[-1][1]), times=[hhmm(a) for a, _ in bnds], dates=[],
               rooms=[r["name"] for r in model.get("rooms") or []] + [r for r in model.get("room_parts") or {} if r not in {x["name"] for x in model.get("rooms") or []}])
    for iso in sorted(sp["days"]):
        if dates and iso not in dates:
            continue
        d, sc = _rules.day_index(model, cal, iso), _rules.space(sp, model, cal, iso, place=True)
        code = lambda cs, ch: [q for q, x in enumerate((_rules.day_codes(model, cs[0], d) or "")[:len(bnds)]) if x in ch] if d is not None else []
        rows = []
        for b in _blocks.blocks_of(sp, iso):
            rows.append(dict(id=b["id"], name=b["name"], kind=WORDS[b["kind"]], start=hhmm(bnds[b["p"]][0]), end=hhmm(bnds[b["p"] + b["n"] - 1][1]),
                             classes=who_words(sp, model, b["classes"]), places=b["places"], own_classrooms=b["own"], class_parents=b["cps"],
                             teachers=len({t for r in b["rows"] for t in r["teachers"]})))
        out["dates"].append(dict(date=iso, day=nice(iso), activities=rows,
                                 usual_breaks={lv: got for lv, cs in levels.items() if (got := _runs(code(cs, "RU"), bnds))},
                                 cannot_have={lv: got for lv, cs in levels.items() if (got := _runs(set(range(len(bnds))) - set.union(*(set(sc.get(c, ())) for c in cs)), bnds))}))
    return out
