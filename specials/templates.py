"""Templates for the special timetable planner: the ready ones, and those people keep (one JSON file each under DATA/special_templates).
A template has no dates: days is a list of days, each a list of activities (specials.blocks), whose levels (whole ones) and classes
(the rest) are kept apart, so a level's classes next year are next year's. fill puts one on a special timetable's own dates."""
import copy
import os
import secrets
import threading

import store
from exams.days import bounds, hhmm, nice
from specials import rules
from specials.blocks import blocks_of
from specials.files import _now

DIR = os.path.join(store.DATA, "special_templates")
_LOCK = threading.RLock()
NAME_MOST, EACH_MOST = 60, 100
NO_NAME = "Give the template a name."
EMPTY = "There is nothing in it to keep yet: put in an activity first."
TOO_MANY = "That is a lot of templates: delete one you no longer use first."
NOT_YOURS = "Only the person who made a template, or the Events committee, can change it."
GONE = "That template is not there any more."

ALL, LOW, HIGH, FIRST, MIDDLE, LAST = "all", "low", "high", "first", "middle", "last"


def _r(who, start, minutes, name, kind="", own=False, places=()):
    return dict(who=who, start=start, minutes=minutes, name=name, kind=kind, own=own, places=list(places))


def _own(who, start, minutes, name): return _r(who, start, minutes, name, own=True)
def _hall(who, start, minutes, name): return _r(who, start, minutes, name, places=["Hall"])
def _break(who, start, name="Recess"): return _r(who, start, 40, name, kind=rules.BREAK)
def _home(who, start): return _r(who, start, None, rules.HOME_NAME, kind=rules.HOME)


# times in minutes after midnight, levels by where they stand: the same for any school
READY = [
    dict(id="long-assembly", name="Long assembly", note="A talk in the Hall first thing, then normal lessons", days=[[_hall(ALL, 480, 60, "Talk")]]),
    dict(id="half-day", name="Half day", note="Class time and an activity, dismissal at 11.40", days=[[
        _own(ALL, 480, 60, "Class time"), _hall(LOW, 540, 60, "Activity"), _break(HIGH, 540), _break(LOW, 600), _own(HIGH, 580, 60, "Class time"),
        _own(LOW, 640, 60, "Class time"), _hall(HIGH, 640, 60, "Activity"), _home(ALL, 700)]]),
    dict(id="orientation", name="Orientation", note="Three days, each level with its own programme", days=[
        [_hall(ALL, 480, 40, "Welcome"), _own(FIRST, 520, 60, "Ice breakers"), _own(MIDDLE, 520, 60, "Getting to know you"), _hall(LAST, 520, 60, "Year head briefing"),
         _break(FIRST, 580), _break(MIDDLE, 580), _break(LAST, 580), _own(ALL, 620, 60, "Goal setting"), _r(FIRST, 680, 80, "School tour"), _hall(MIDDLE, 680, 80, "House matters"),
         _own(LAST, 680, 80, "Class time"), _home(ALL, 760)],
        [_r(FIRST, 480, 120, "Team games"), _break(FIRST, 600), _own(MIDDLE, 480, 120, "Workshop"), _break(MIDDLE, 600), _hall(LAST, 480, 120, "Workshop"), _break(LAST, 600)],
        [_hall(FIRST, 480, 40, "Briefing"), _own(FIRST, 520, 80, "Class time"), _break(FIRST, 600)]])]


# ------------------------------------------------------------------------------------------------ on disk
def _path(id):
    if not str(id).isalnum():
        raise ValueError(GONE)
    return os.path.join(DIR, f"{id}.json")


def _saved() -> list:
    out = []
    if os.path.isdir(DIR):
        for f in sorted(os.listdir(DIR)):
            t = store.read_json(os.path.join(DIR, f), None) if f.endswith(".json") else None
            if isinstance(t, dict) and t.get("id") and isinstance(t.get("days"), list):
                out.append(t)
    return sorted(out, key=lambda t: str(t.get("name") or "").casefold())


def visible(name) -> list:
    """what name may use, the ready ones first: dict(id, name, note, days, ready, school, mine)"""
    ready = [dict(t, ready=True, school=False, mine=False) for t in READY]
    return ready + [dict(id=t["id"], name=t["name"], note="", days=t["days"], ready=False, school=bool(t.get("school")), mine=t.get("by") == name, by=t.get("by"))
                    for t in _saved() if t.get("school") or t.get("by") == name]


def find(id, name) -> dict:
    got = next((t for t in visible(name) if t["id"] == id), None)
    if got is None:
        raise ValueError(GONE)
    return got


def save(sp, model, name, by) -> dict:
    """keep the special timetable's activities as by's template (one of theirs with that name is written over)"""
    if not isinstance(name, str):
        raise ValueError(NO_NAME)
    name = " ".join(name.split())[:NAME_MOST]
    if not name:
        raise ValueError(NO_NAME)
    levels = {}
    for c in model.get("classes") or []:
        levels.setdefault(c.get("level"), []).append(c["name"])
    days = []
    for iso in sorted(sp["days"]):
        day = []
        for b in blocks_of(sp, iso):
            whole = [lv for lv, cs in levels.items() if all(c in b["classes"] for c in cs)]
            day.append({**{k: copy.deepcopy(b[k]) for k in ("p", "n", "name", "kind", "own", "places", "cps", "teachers", "group")}, "levels": whole,
                        "classes": [c for c in b["classes"] if not any(c in levels[lv] for lv in whole)]})
        days.append(day)
    while days and not days[-1]:
        days.pop()
    if not days:
        raise ValueError(EMPTY)
    with _LOCK:
        mine = [t for t in _saved() if t.get("by") == by]
        old = next((t for t in mine if t["name"].casefold() == name.casefold()), None)
        if old is None and len(mine) >= EACH_MOST:
            raise ValueError(TOO_MANY)
        t = dict(id=old["id"] if old else secrets.token_hex(6), name=name, by=by, school=bool(old and old.get("school")), saved_at=_now(), days=days)
        os.makedirs(DIR, exist_ok=True)
        store.write_json(_path(t["id"]), t)
    return t


def change(id, name, every, school=None) -> None:
    """delete a template (school None), or make it the school's or not (the Events committee, every)"""
    with _LOCK:
        t = next((t for t in _saved() if t["id"] == id), None)
        if t is None:
            raise ValueError(GONE)
        if not every and (school is not None or t.get("by") != name or t.get("school")):
            raise ValueError(NOT_YOURS)
        if school is None:
            os.remove(_path(id))
        else:
            store.write_json(_path(id), dict(t, school=bool(school)))


def rename_teachers(pairs) -> None:
    """as specials.files.rename_teachers, for the templates"""
    m = {str(o): str(n) for o, n in pairs or [] if o != n}
    with _LOCK:
        for t in _saved() if m else ():
            out = copy.deepcopy(t)
            out["by"] = m.get(t.get("by"), t.get("by"))
            for b in (b for day in out["days"] for b in day):
                b["teachers"] = list(dict.fromkeys(m.get(x, x) for x in b.get("teachers") or []))
            if out != t:
                store.write_json(_path(t["id"]), out)


# ------------------------------------------------------------------------------------------------ onto a special timetable
def _levels(who, levels) -> list:
    half = (len(levels) + 1) // 2
    return {ALL: levels, LOW: levels[:half], HIGH: levels[half:], FIRST: levels[:1], LAST: levels[1:][-1:], MIDDLE: levels[1:-1]}[who]


def _at(b, bnds):
    """(first period, how many) of a ready template's activity; None when the school day has no such time"""
    end = bnds[-1][1] if b["minutes"] is None else b["start"] + b["minutes"]
    qs = [q for q, (x, y) in enumerate(bnds) if x < end and b["start"] < y]
    return (qs[0], len(qs)) if qs else None


def fill(t, sp, model, cal, isos) -> dict:
    """dict(days={date: [blocks]}, gone=[sentences]) of template t on these dates in order: its levels are those of the special
    timetable. Whatever is no longer on the timetable (a class, a room, a teacher) or does not fit the day is in gone. Saves nothing"""
    level, order = {c["name"]: c.get("level") for c in model.get("classes") or []}, model.get("levels") or []
    mine = [lv for lv in order if any(level.get(c) == lv for c in sp["classes"])]
    rooms = {r["name"] for r in model.get("rooms") or []} | set(model.get("room_parts") or {})
    staff = {x["name"] for x in model.get("teachers") or []}
    bnds, out, gone = bounds(model), {}, []
    say = lambda b, text: gone.append("%s: %s" % (b["name"], text))
    for k, day in enumerate(t["days"][len(isos):], len(isos) + 1):
        gone.append("Day %d of the template was not used: no date is left for it." % k)
    for day, iso in zip(t["days"], isos):
        sc, blocks = rules.space(sp, model, cal, iso, place=True), []
        for b in day:
            b = copy.deepcopy(b)
            if "who" in b:      # a ready one: a room it names is only a suggestion
                at = _at(b, bnds)
                levels = _levels(b["who"], mine)
                if at is None or not levels:
                    continue
                b = dict(b, p=at[0], n=at[1], levels=levels, classes=[], cps=b["own"], teachers=[], group=rules.ENTIRE, places=[x for x in b["places"] if x in rooms])
            for c in b["classes"]:
                if c not in level:
                    say(b, "%s is not on the timetable now." % c)
            for x in b["levels"]:
                if x not in order:
                    say(b, "%s is not on the timetable now." % x)
            for x in b["places"]:
                if x not in rooms:
                    say(b, "%s is not a room on the timetable now." % x)
            for x in b["teachers"]:
                if x not in staff:
                    say(b, "%s is not on the timetable now." % x)
            classes = [c for c in sp["classes"] if c in level and (c in b["classes"] or level[c] in b["levels"])]
            if not classes:
                continue
            can = set.union(*(sc.get(c, set()) for c in classes)) if b["kind"] in rules.LOOSE else set.intersection(*(sc.get(c, set()) for c in classes))
            qs = [q for q in range(b["p"], b["p"] + b["n"]) if q in can]
            if not qs or (b["kind"] not in rules.LOOSE and qs[-1] - qs[0] + 1 != len(qs)):
                say(b, "does not fit the day at %s, so it was left out." % hhmm(bnds[min(b["p"], len(bnds) - 1)][0]))
                continue
            p, n = (qs[0], len(bnds) - qs[0] if b["kind"] == rules.HOME else qs[-1] - qs[0] + 1)
            blocks.append(dict(id=None, p=p, n=n, name=b["name"], kind=b["kind"], own=b["own"], places=[x for x in b["places"] if x in rooms], cps=b["cps"],
                               teachers=[x for x in b["teachers"] if x in staff], classes=classes, group=b.get("group") or rules.ENTIRE))
        if blocks:
            out[iso] = blocks
        else:       # never an empty day in place of what is there
            gone.append("%s stays as it was: nothing of the template goes on it." % nice(iso))
    return dict(days=out, gone=list(dict.fromkeys(gone)))
