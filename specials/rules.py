"""Special timetables: the record and its rules. Pure: reads no files and no clock (callers pass now and today).

A special timetable is made by a teacher for some classes, dates and periods, approved by the Events committee,
and laid over the main timetable. Dates are ISO strings, periods are 0-based in the record and 1-based in sentences."""
import copy
import datetime
import hashlib
import json
import re
import secrets

from exams.days import nice
from relief.calendar import school_day
from ttgen.spec import single_rooms
from timetables import clean_name

LABELS = dict(draft="Draft", waiting="Waiting for the Events committee", approved="Approved · laid on top",
              changes="Approved · changes waiting", withdrawn="Withdrawn")
CLASS_TWICE = "{cls} has two special lessons at once ({date}, period {p})."
TEACHER_TWICE = "{teacher} is in two special lessons at once ({date}, period {p})."
ROOM_TWICE = "{room} has two special lessons at once ({date}, period {p})."
OVERLAP = "{cls} is already in {other} then ({date}, period {p})."
OUTSIDE = "{cls} is not in this special timetable on {date}, period {p}."
NOT_LESSON = "{cls} has no lesson time in period {p} on {date}."
LESSON_THERE = "{name} is there: delete it first."
NO_CLASSES = "Pick at least one level or class."
NO_SCHOOL_DAY = "None of these dates is a school day."
BAD_PERIODS = "Pick periods the day has."
CHANGED_SINCE_SENT = "This special timetable changed after it was sent. Ask the teacher in charge to send it again."
NEEDS_NOTE = "Say what to change."
WITHDRAW_FIRST = "Withdraw it first."
# not in the plan's Words, needed by the states and the lessons
NOTHING_WAITING = "There is nothing waiting for approval."
NOT_LAID = "It is not laid on top."
NOTHING_CHANGED = "Nothing has changed since it was approved."      # M8: Send on an approved one (nothing waiting) that is what was approved
NO_NAME_LESSON = "Give the lesson a name."
NO_LESSON = "There is no such lesson."
NO_IN_CHARGE = "Pick the teacher in charge."
ENTIRE = "Entire Class"
HOME_NAME = "Dismissal"
BREAK, HOME, FREE = "break", "home", "free"   # a row's kind when it is not a lesson: Recess or Lunch, the class goes home, nothing then
LOOSE = (HOME, FREE)      # they take what lesson time there is in their periods
JOIN = " / "              # several places as one text
SCHOOL_DAYS = "{n} school days"
SCHOOL_DAY = "1 school day"
TEXT_MAX = 120          # a special lesson's name (the page's box holds 120), a teacher's, its room and its group
TEACHERS_MAX = 200      # teachers at one special lesson: every teacher of a school fits


# ------------------------------------------------------------------------------------------------ who and when
def _date(iso):
    try:
        return datetime.date.fromisoformat(str(iso))
    except ValueError:
        return None


def _who(who) -> dict:
    who = who if isinstance(who, dict) else {}
    return dict(whole=bool(who.get("whole")), levels=[str(x) for x in who.get("levels") or []],
                classes=[str(x) for x in who.get("classes") or []])


def who_classes(model, who) -> list:
    """the classes the form's who covers, in model order; ValueError(NO_CLASSES) when none"""
    w = _who(who)
    out = [c["name"] for c in model.get("classes") or []
           if w["whole"] or c.get("level") in w["levels"] or c["name"] in w["classes"]]
    if not out:
        raise ValueError(NO_CLASSES)
    return out


def _level(model, cls):
    c = (model.get("class_ix") or {}).get(cls)
    if c is None:
        c = next((x for x in model.get("classes") or [] if x["name"] == cls), None)
    return c.get("level") if c else None


def _dayix(model, cal, iso):
    """the index in model["days"] of that date's timetable day, or None when it is not a school day"""
    d = _date(iso)
    name = school_day(cal, model["days"], d) if d else None
    return model["days"].index(name) if name is not None else None


def day_index(model, cal, iso):
    """the index in model["days"] of that date's timetable day, or None when it is not a school day"""
    return _dayix(model, cal, iso)


def lesson_slots(model, cls, d) -> set:
    """the periods of day index d that are lesson time for cls: its level's grid says L or A and its own grid does not say R;
    every period when the level has no grid"""
    NP = model["NP"]
    row = (model.get("grid") or {}).get(_level(model, cls))
    own = (model.get("cgrid") or {}).get(cls)
    lunch = lambda q: row[d][q] == "U" and own is not None and own[d][q] == "L"   # a day this class has no lunch
    return {q for q in range(NP) if (row is None or row[d][q] in "LA" or lunch(q)) and not (own is not None and own[d][q] == "R")}


def day_codes(model, cls, d):
    """the letters of cls's own day d (its own grid, else its level's); None when it has neither"""
    rows = (model.get("cgrid") or {}).get(cls) or (model.get("grid") or {}).get(_level(model, cls))
    return rows[d] if rows and d < len(rows) else None


def place_slots(model, cls, d) -> set:
    """where a special timetable may put something for cls on day index d: its lesson time and its recess and lunch, never assembly
    nor after its day ends"""
    row = day_codes(model, cls, d) or ""
    return lesson_slots(model, cls, d) | {q for q, ch in enumerate(row[:model["NP"]]) if ch in "RU"}


def lesson_rows(sp) -> list:
    """the record's special lessons: not its breaks, "goes home" and "nothing then" rows"""
    return [x for x in sp.get("lessons") or [] if not x.get("kind")]


def goes_home(sp, cls=None) -> bool:
    """does cls (None: any class) go home early on one of its days?"""
    return any(x.get("kind") == HOME and (cls is None or cls in x["classes"]) for x in sp.get("lessons") or [])


def row_cells(sc, x) -> list:
    """the cells (date, class, period) a row takes, sc being the date's space(place=True): each of its periods; for a class that goes
    home, or has nothing then, those of them it has"""
    loose = x.get("kind") in LOOSE
    return [(x["date"], c, q) for c in x["classes"] for q in range(x["p"], x["p"] + x["n"]) if not loose or q in sc.get(c, ())]


def _school_dates(model, cal, first, last) -> list:
    a, b = _date(first), _date(last)
    if a is None or b is None:
        return []
    out = []
    for i in range((b - a).days + 1):
        iso = (a + datetime.timedelta(days=i)).isoformat()
        if _dayix(model, cal, iso) is not None:
            out.append(iso)
    return out


def school_dates(model, cal, first, last) -> list:
    """the school days from first to last (ISO), in order; none when a date cannot be read"""
    return _school_dates(model, cal, first, last)


def school_days_text(n) -> str:
    return SCHOOL_DAY if n == 1 else SCHOOL_DAYS.format(n=n)


def who_text(who) -> str:
    """"Whole school", "Sec 3" / "Sec 3, Sec 4", or "3A, 3B": the levels when it has any, else the classes"""
    w = _who(who)
    if w["whole"]:
        return "Whole school"
    return ", ".join(w["levels"] + w["classes"])


def periods_text(sp, NP) -> str:
    """"whole days" or "periods 1 to 6" (1-based); "periods differ by day" when the dates differ"""
    rngs = {tuple(v) for v in (sp.get("days") or {}).values()}
    if len(rngs) > 1:
        return "periods differ by day"
    a, b = next(iter(rngs), (0, NP - 1))
    return "whole days" if (a, b) == (0, NP - 1) else "periods %d to %d" % (a + 1, b + 1)


def _periods(model, periods) -> list:
    NP = model["NP"]
    if periods is None:
        return [0, NP - 1]
    ok = (isinstance(periods, (list, tuple)) and len(periods) == 2
          and all(isinstance(x, int) and not isinstance(x, bool) for x in periods) and 0 <= periods[0] <= periods[1] <= NP - 1)
    if not ok:
        raise ValueError(BAD_PERIODS)
    return [periods[0], periods[1]]


def space(sp, model, cal, iso, place=False) -> dict:
    """per class, the lesson-time periods of the space that date (empty when the date is not in the special timetable); place: also
    its recess and lunch, where a special lesson may go"""
    rng = (sp.get("days") or {}).get(iso)
    d = _dayix(model, cal, iso) if rng else None
    if d is None:
        return {}
    known = {c["name"] for c in model.get("classes") or []}   # a class the model no longer has is not in the space
    slots = place_slots if place else lesson_slots
    return {c: {q for q in slots(model, c, d) if rng[0] <= q <= rng[1]} for c in sp["classes"] if c in known}


def _cells(sp, model, cal, place=False) -> set:
    return {(iso, c, q) for iso in sp.get("days") or {} for c, ps in space(sp, model, cal, iso, place).items() for q in ps}


def _put_changed(sp, cells) -> None:
    ch = sp.setdefault("changed", {})
    for iso, c, q in cells:
        row = ch.setdefault(iso, {}).setdefault(c, [])
        if q not in row:
            row.append(q)
            row.sort()


def _tidy(sp) -> None:
    ch = sp.get("changed") or {}
    for iso in list(ch):
        for c in list(ch[iso]):
            if not ch[iso][c]:
                del ch[iso][c]
        if not ch[iso]:
            del ch[iso]


# ------------------------------------------------------------------------------------------------ making and changing
def new(name, who, first, last, periods, start, by, in_charge, model, cal, now) -> dict:
    name = clean_name(name)
    w = _who(who)
    classes = who_classes(model, w)
    rng = _periods(model, periods)
    dates = _school_dates(model, cal, first, last)
    if not dates:
        raise ValueError(NO_SCHOOL_DAY)
    sp = dict(id=secrets.token_hex(6), kind="special", name=name, in_charge=in_charge, created_by=by, created_at=now, who=w,
              classes=classes, first=first, last=last, days={d: list(rng) for d in dates},
              start="main" if start == "main" else "empty", changed={}, lessons=[], next_id=1, status="draft", approved=None, approved_at="",
              approved_by="", sent_at="", sent_by="", sent_fp="", note="", log=[], checked={}, saved_at=None, saved_by=None, rev=0)
    if sp["start"] == "empty":
        _put_changed(sp, _cells(sp, model, cal))
    return sp


def _fit_lessons(sp, cells) -> int:
    fits = lambda x, c: (any if x.get("kind") in LOOSE else all)((x["date"], c, q) in cells for q in range(x["p"], x["p"] + x["n"]))
    keep = [x for x in sp["lessons"] if all(fits(x, c) for c in x["classes"])]
    gone = len(sp["lessons"]) - len(keep)
    sp["lessons"] = keep
    return gone


def _reshape(sp, model, cal, before) -> int:
    """after the space changed (before: its cells then): cells that arrived join changed when the timetable started empty, cells
    and lessons that fell outside are dropped; returns how many lessons went"""
    now = _cells(sp, model, cal)
    if sp.get("start") == "empty":
        _put_changed(sp, now - before)
    now = _cells(sp, model, cal, place=True)
    ch = sp.get("changed") or {}
    for iso in list(ch):
        for c in list(ch[iso]):
            ch[iso][c] = [q for q in ch[iso][c] if (iso, c, q) in now]
    _tidy(sp)
    return _fit_lessons(sp, now)


def set_space(sp, model, cal, name=None, who=None, first=None, last=None, periods=None) -> int:
    """the form's fields again (None keeps a field). Dates that stay keep their periods unless periods is given (then every date
    has them); a date taken out by set_day stays out; a date new to the range gets periods, or the whole day"""
    before = _cells(sp, model, cal)
    new_name = clean_name(name) if name is not None else sp["name"]
    new_who = _who(who) if who is not None else sp["who"]
    classes = who_classes(model, new_who)
    rng = _periods(model, periods) if periods is not None else None
    f, l = first or sp["first"], last or sp["last"]
    days = {}
    for iso in _school_dates(model, cal, f, l):
        if rng is not None:
            days[iso] = list(rng)
        elif iso in sp["days"]:
            days[iso] = list(sp["days"][iso])
        elif not (sp["first"] <= iso <= sp["last"]):
            days[iso] = [0, model["NP"] - 1]
    if not days:
        raise ValueError(NO_SCHOOL_DAY)
    sp.update(name=new_name, who=new_who, classes=classes, first=f, last=l, days=days)
    return _reshape(sp, model, cal, before)


def set_day(sp, model, cal, iso, periods) -> int:
    """one date's periods ([from, to]), or None for "not on this day"; returns how many lessons went"""
    before = _cells(sp, model, cal)
    if periods is None:
        if iso not in sp["days"]:
            return 0
        if len(sp["days"]) == 1:
            raise ValueError(NO_SCHOOL_DAY)
        del sp["days"][iso]
    else:
        rng = _periods(model, periods)
        if _dayix(model, cal, iso) is None or not (sp["first"] <= iso <= sp["last"]):
            raise ValueError(NO_SCHOOL_DAY)
        sp["days"][iso] = rng
        sp["days"] = dict(sorted(sp["days"].items()))
    return _reshape(sp, model, cal, before)


def _check_cells(sp, model, cal, wanted) -> None:
    """raise the refusal for the first of (iso, cls, p) that is not a cell of the space a special lesson may be in"""
    spaces = {}
    for iso, c, q in wanted:
        sc = spaces.get(iso)
        if sc is None:
            sc = spaces[iso] = space(sp, model, cal, iso, place=True)
        if c in sc and q in sc[c]:
            continue
        rng = (sp.get("days") or {}).get(iso)
        inside = c in sc and rng and rng[0] <= q <= rng[1]
        raise ValueError((NOT_LESSON if inside else OUTSIDE).format(cls=c, date=nice(iso), p=q + 1))


def set_cells(sp, model, cal, iso, cls, periods, kept) -> None:
    """make cells of a class kept (the main timetable's lesson stays) or changed; a cell a special lesson holds cannot be kept"""
    periods = sorted(set(periods))
    _check_cells(sp, model, cal, [(iso, cls, q) for q in periods])
    if kept:
        for x in sp["lessons"]:
            if x["date"] == iso and cls in x["classes"] and any(x["p"] <= q < x["p"] + x["n"] for q in periods):
                raise ValueError(LESSON_THERE.format(name=x["name"]))
        row = sp["changed"].get(iso, {}).get(cls, [])
        if row:
            sp["changed"][iso][cls] = [q for q in row if q not in periods]
    else:
        _put_changed(sp, [(iso, cls, q) for q in periods])
    _tidy(sp)


def _text(x, most=TEXT_MAX) -> str:
    """x when it is a string of at most `most` characters, else a TypeError: a request no page sends (the route answers it with its
    "could not be read" sentence)"""
    if not isinstance(x, str) or len(x) > most:
        raise TypeError("not a short text")
    return x


def _span(model, p, n):
    """p, n when both are plain whole numbers (not True or False) with 0 <= p, 1 <= n and p + n <= NP; else BAD_PERIODS"""
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (p, n)) or p < 0 or n < 1 or p + n > model["NP"]:
        raise ValueError(BAD_PERIODS)
    return p, n


def _classes(asked, sp, date, p) -> list:
    """the classes asked for (a list of strings), each once, in the order asked; one the special timetable does not hold is
    OUTSIDE, so what follows is never larger than its classes"""
    if not isinstance(asked, list) or not all(isinstance(c, str) for c in asked):
        raise TypeError("not a list of classes")
    asked = list(dict.fromkeys(asked))
    for c in asked:
        if c not in sp["classes"]:
            raise ValueError(OUTSIDE.format(cls=c, date=nice(date), p=p + 1))
    return asked


def put_lesson(sp, model, cal, lesson, frees=None) -> int:
    """add (no id) or replace (with id) a special lesson; its cells become changed, and so do the cells frees names (a main
    lesson moved here). Returns the lesson's id. What it is given is checked before any cell is made (I3): the periods
    (BAD_PERIODS), then the shapes and lengths (a TypeError), then the classes (OUTSIDE)"""
    if not isinstance(lesson, dict) or (frees is not None and not isinstance(frees, dict)):
        raise TypeError("not a lesson")
    name = lesson.get("name")
    name = _text(name).strip() if name is not None else ""
    if not name:
        raise ValueError(NO_NAME_LESSON)
    p, n = _span(model, lesson.get("p"), 1 if lesson.get("n") is None else lesson.get("n"))
    date = _text(lesson.get("date"), 10)
    teachers = lesson.get("teachers") if lesson.get("teachers") is not None else []
    if not isinstance(teachers, list) or len(teachers) > TEACHERS_MAX:
        raise TypeError("not a list of teachers")
    teachers = list(dict.fromkeys(_text(x).strip() for x in teachers if _text(x).strip()))
    room = _text(lesson.get("room") or "").strip()
    group = _text(lesson.get("group") or ENTIRE)
    lid = lesson.get("id")
    if lid is not None and (not isinstance(lid, int) or isinstance(lid, bool)):
        raise ValueError(NO_LESSON)
    fp = fn = None
    if frees:
        fp, fn = _span(model, frees.get("p"), frees.get("n"))
        fdate = _text(frees.get("date"), 10)
    asked = _classes(lesson.get("classes") if lesson.get("classes") is not None else [], sp, date, p)
    classes = [c for c in sp["classes"] if c in asked]
    if not classes:
        raise ValueError(OUTSIDE.format(cls="No class", date=nice(date), p=p + 1))
    free = []
    if frees:
        free = [(fdate, c, q) for c in _classes(frees.get("classes"), sp, fdate, fp) for q in range(fp, fp + fn)]
    cells = [(date, c, q) for c in classes for q in range(p, p + n)]
    _check_cells(sp, model, cal, cells + free)
    if lid is not None and not any(x["id"] == lid for x in sp["lessons"]):
        raise ValueError(NO_LESSON)
    if lid is None:
        lid = _take_id(sp)
    row = dict(id=lid, date=date, p=p, n=n, name=name, classes=classes, teachers=teachers, room=room, group=group)
    old = next((x for x in sp["lessons"] if x["id"] == lid), None)
    kind = lesson.get("kind") if "kind" in lesson else (old or {}).get("kind")
    if kind not in (None, "", BREAK, HOME, FREE):
        raise TypeError("not a kind")
    if kind:
        row.update(kind=kind, teachers=[], room="")
    if old:
        if old.get("rooms") and old["room"] == row["room"]:
            row["rooms"] = list(old["rooms"])
        if not kind and old["classes"] == classes:      # what the planner knows of it stays, where this did not change it
            if old.get("own") and old["room"] == row["room"]:
                row["own"] = True
            if old.get("cps") and old["teachers"] == teachers:
                row.update({k: old[k] for k in ("cps", "named") if old.get(k)})
        number = lambda x: x["block"] if x.get("block") is not None else x["id"]
        if any(x is not old and number(x) == number(old) for x in sp["lessons"]):
            row["block"] = _take_id(sp)       # changed on its own: no longer one with the rest of its activity
        elif old.get("block") is not None:
            row["block"] = old["block"]
    if lesson.get("id") is None:
        sp["lessons"].append(row)
    else:
        sp["lessons"] = [row if x["id"] == lid else x for x in sp["lessons"]]
    _put_changed(sp, cells + free)
    return lid


def _take_id(sp) -> int:
    """the next lesson id: only goes up, so an id is never reused (approved copies and relief key lessons by it). A record without
    next_id starts above every id in its lessons and its approved copy"""
    n = sp.get("next_id")
    if not isinstance(n, int) or isinstance(n, bool):
        ids = [x["id"] for x in sp["lessons"]] + [x["id"] for x in (sp.get("approved") or {}).get("lessons") or []]
        n = 1 + max(ids or [0])
    sp["next_id"] = n + 1
    return n


def drop_lesson(sp, lesson_id, model=None, cal=None) -> None:
    """its cells stay changed, now empty; with the model and the calendar, a recess or lunch it held is the usual one again"""
    gone = [x for x in sp["lessons"] if x["id"] == lesson_id]
    sp["lessons"] = [x for x in sp["lessons"] if x["id"] != lesson_id]
    if model is not None:
        _breaks_back(sp, model, cal, {x["date"] for x in gone})


def _breaks_back(sp, model, cal, dates) -> None:
    """on these dates, a changed cell on a usual recess or lunch that nothing holds is not changed any more"""
    for iso in dates:
        row, held = (sp.get("changed") or {}).get(iso) or {}, set()
        if not row:
            continue
        sc, slots = space(sp, model, cal, iso, place=True), space(sp, model, cal, iso)
        for x in sp["lessons"]:
            if x["date"] == iso:
                held.update((c, q) for _, c, q in row_cells(sc, x))
        for c in list(row):
            row[c] = [q for q in row[c] if q in slots.get(c, ()) or (c, q) in held]
    _tidy(sp)


def copy_day(sp, model, cal, src, dests) -> None:
    """each destination date gets the source's changed cells and lessons (new ids); what it had is replaced. Refused, with
    nothing changed, when a lesson does not fit the destination's space"""
    if src not in sp["days"]:
        raise ValueError(NO_SCHOOL_DAY)
    dests = [d for d in dict.fromkeys(dests) if d != src]
    for d in dests:
        if d not in sp["days"]:
            raise ValueError(NO_SCHOOL_DAY)
    mine = [x for x in sp["lessons"] if x["date"] == src]
    for d in dests:
        _check_cells(sp, model, cal, [cell for x in mine for cell in row_cells(space(sp, model, cal, d, place=True), dict(x, date=d))])
    for d in dests:
        sc, block = space(sp, model, cal, d, place=True), {}
        sp["lessons"] = [x for x in sp["lessons"] if x["date"] != d]
        sp["changed"][d] = {c: [q for q in qs if q in sc.get(c, ())] for c, qs in (sp["changed"].get(src) or {}).items()}
        for x in mine:
            y = dict(copy.deepcopy(x), id=_take_id(sp), date=d)
            if x.get("block") is not None:
                y["block"] = block.setdefault(x["block"], y["id"])      # the copy is its own activity
            sp["lessons"].append(y)
    _tidy(sp)


# ------------------------------------------------------------------------------------------------ what is refused
def _lesson_cells(x):
    return [(x["date"], q) for q in range(x["p"], x["p"] + x["n"])]


def rooms_of(model, x) -> list:
    """the single rooms a row is in (a combined venue is each of its rooms; several places are all of theirs); none when it has no room"""
    parts = model.get("room_parts") or {}
    places = x.get("rooms") or ([x["room"]] if x.get("room") else [])
    return list(dict.fromkeys(r for place in places for r in single_rooms(place, parts)))


def refusals(sp, model, cal, others) -> list:
    """the sentences that stop it being sent or approved, by date then period; others: each other special timetable's approved
    copy (or its record while waiting)"""
    out = []   # (date, period, order, text)

    def add(order, iso, q, text):
        out.append((iso, q, order, text))

    by = {}
    spaces = {iso: space(sp, model, cal, iso, place=True) for iso in {x["date"] for x in sp["lessons"]}}
    for x in sp["lessons"]:
        for iso, c, q in row_cells(spaces[x["date"]], x):
            by.setdefault(("c", iso, q, c), []).append(x)
        for iso, q in _lesson_cells(x):
            for tname in x["teachers"]:
                by.setdefault(("t", iso, q, tname), []).append(x)
            for r in rooms_of(model, x):
                by.setdefault(("r", iso, q, r), []).append(x)
    for (kind, iso, q, who), xs in by.items():
        if len(xs) > 1:
            if kind == "c":
                add(0, iso, q, CLASS_TWICE.format(cls=who, date=nice(iso), p=q + 1))
            elif kind == "t":
                add(1, iso, q, TEACHER_TWICE.format(teacher=who, date=nice(iso), p=q + 1))
            else:
                add(2, iso, q, ROOM_TWICE.format(room=who, date=nice(iso), p=q + 1))
    for o in others or []:
        if o.get("id") == sp.get("id"):
            continue
        for iso, row in (sp.get("changed") or {}).items():
            for c, qs in row.items():
                for q in set(qs) & set(((o.get("changed") or {}).get(iso) or {}).get(c) or []):
                    add(3, iso, q, OVERLAP.format(cls=c, other=o.get("name"), date=nice(iso), p=q + 1))
        for x in sp["lessons"]:
            for y in o.get("lessons") or []:
                if x["date"] != y["date"]:
                    continue
                for q in sorted(set(range(x["p"], x["p"] + x["n"])) & set(range(y["p"], y["p"] + y["n"]))):
                    for tname in x["teachers"]:
                        if tname in y["teachers"]:
                            add(1, x["date"], q, TEACHER_TWICE.format(teacher=tname, date=nice(x["date"]), p=q + 1))
                    for r in rooms_of(model, x):
                        if r in rooms_of(model, y):
                            add(2, x["date"], q, ROOM_TWICE.format(room=r, date=nice(x["date"]), p=q + 1))
    for x in sp["lessons"]:
        sc = spaces[x["date"]]
        rng = (sp.get("days") or {}).get(x["date"])
        for c in x["classes"]:
            if x.get("kind") in LOOSE and sc.get(c):
                continue
            for q in range(x["p"], x["p"] + x["n"]):
                if c in sc and q in sc[c]:
                    continue
                inside = c in sc and rng and rng[0] <= q <= rng[1]
                add(4, x["date"], q, (NOT_LESSON if inside else OUTSIDE).format(cls=c, date=nice(x["date"]), p=q + 1))
    seen, got = set(), []
    for _, _, _, text in sorted(out, key=lambda r: r[:3]):
        if text not in seen:
            seen.add(text)
            got.append(text)
    return got


# ------------------------------------------------------------------------------------------------ the copy laid on top
LINK_MOST, LINK_WRONG = 1000, "A link starts with https:// or http://, with no spaces in it."
PUBLIC = ("name", "who", "classes", "first", "last", "days", "start", "changed", "lessons")


def public(sp) -> dict:
    """what is approved and laid on top: a deep copy of PUBLIC (not in_charge: handing over needs no new approval)"""
    out = {k: copy.deepcopy(sp.get(k)) for k in PUBLIC}
    return dict(out, link=sp["link"]) if sp.get("link") else out      # only when there is one: the others' fingerprints stay as they were


def set_link(sp, link, by, now) -> None:
    """the programme's link, shown with the timetable once approved ("" takes it off)"""
    link = _text(link, LINK_MOST).strip()
    if link and (not re.fullmatch(r"https?://[^\s<>\"\x00-\x1f]+", link, re.I)):
        raise ValueError(LINK_WRONG)
    if link != (sp.get("link") or ""):
        sp["link"] = link
        log(sp, by, "programme link " + ("set" if link else "taken off"), "", now)


def fp(sp) -> str:
    return hashlib.sha256(json.dumps(public(sp), sort_keys=True, default=str).encode()).hexdigest()[:16]


def as_laid(sp) -> dict:
    """the current record shaped like an approved copy (what a review lays to see the effect of the changes waiting)"""
    return dict(public(sp), id=sp["id"], kind="special", approved_at="", in_charge=sp["in_charge"])


def as_approved(sp):
    """the approved copy with its id, kind, when it was approved and the teacher in charge now; None when there is none"""
    ap = sp.get("approved")
    if not ap:
        return None
    return dict(copy.deepcopy(ap), id=sp["id"], kind="special", approved_at=sp.get("approved_at") or "", in_charge=sp["in_charge"])


def last_date(ap) -> str:
    return max(list((ap.get("days") or {}).keys()) or [ap.get("last") or ""])


# ------------------------------------------------------------------------------------------------ states
def log(sp, by, what, detail, now) -> None:
    sp.setdefault("log", []).append(dict(at=now, by=by, what=what, detail=detail))


def label(sp, today) -> str:
    st = sp.get("status") or "draft"
    ap = sp.get("approved")
    if st in ("approved", "changes") and ap and str(today)[:10] > last_date(ap):
        return "Ended"
    if st == "draft" and sp.get("note"):
        return "Sent back"
    return LABELS.get(st, LABELS["draft"])


def send(sp, by, now, refused) -> None:
    """send it for approval; an approved one (laid, nothing waiting) whose public part is what was approved has nothing to send
    (NOTHING_CHANGED), and nothing is written. One with changes waiting is sent again whatever it holds: changes undone after
    they were sent leave a stale sent_fp, which only a new send clears (Approve answers CHANGED_SINCE_SENT until then)"""
    if refused:
        raise ValueError(refused[0])
    st = sp.get("status") or "draft"
    if sp.get("approved") and st == "approved" and fp(sp) == fp(sp["approved"]):
        raise ValueError(NOTHING_CHANGED)
    if sp.get("approved") and st in ("approved", "changes"):
        sp["status"] = "changes"
        log(sp, by, "changes sent", "", now)
    else:
        sp["status"] = "waiting"
        log(sp, by, "sent again" if st == "waiting" else "sent", "", now)
    sp["sent_at"], sp["sent_by"], sp["sent_fp"], sp["note"] = now, by, fp(sp), ""


def approve(sp, by, now, refused) -> None:
    st = sp.get("status")
    if st not in ("waiting", "changes"):
        raise ValueError(NOTHING_WAITING)
    if refused:
        raise ValueError(refused[0])
    if fp(sp) != sp.get("sent_fp"):
        raise ValueError(CHANGED_SINCE_SENT)
    sp["approved"] = public(sp)
    sp["approved_at"], sp["approved_by"], sp["note"] = now, by, ""
    sp["status"] = "approved"
    log(sp, by, "approved" if st == "waiting" else "changes approved", "", now)


def send_back(sp, note, by, now) -> None:
    note = str(note or "").strip()
    if not note:
        raise ValueError(NEEDS_NOTE)
    st = sp.get("status")
    if st not in ("waiting", "changes"):
        raise ValueError(NOTHING_WAITING)
    sp["status"] = "approved" if sp.get("approved") else "draft"
    sp["note"] = note
    log(sp, by, "changes sent back" if st == "changes" else "sent back", note, now)


def withdraw(sp, by, now) -> None:
    if not sp.get("approved"):
        raise ValueError(NOT_LAID)
    sp["approved"] = None
    sp["status"] = "withdrawn"
    log(sp, by, "withdrawn", "", now)


def set_in_charge(sp, name, by, now) -> None:
    """hand it over: no new approval is needed (in_charge is not in public)"""
    name = str(name or "").strip()
    if not name:
        raise ValueError(NO_IN_CHARGE)
    log(sp, by, "handed over", "%s → %s" % (sp.get("in_charge") or "no one", name), now)
    sp["in_charge"] = name
