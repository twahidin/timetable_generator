"""What the school's hub is told about rooms: which rooms the timetable holds on which dates and times, which terms are open
for booking, and which dates it cannot vouch for. Pure: writes no file and logs nothing.

A room is held by a lesson that runs (its room and its wet-weather rooms; one an approved exam or event stops runs for none
of its periods there), a teacher-only period whose place is one of the timetable's rooms, an approved exam's duty rooms and
an approved event's venues. A room of a combined venue and the venue hold each other. The answer names rooms, dates and times,
and of a lesson its classes and subject, which the hub shows staff on its rooms page: never a teacher, student, exam, event or
duty. A lesson's own room also carries what a one-day room change needs: its handles (dayrooms.handle) or, moved already, the
room it had and the change's id. A teacher-only period's place is typed freely and can name a
person ("Mr Tan's office"), so one that is not a room of the timetable is never sent, and holds nothing.
"""
import datetime
import hashlib
import json

import dayrooms
import store
from exams import days as _days
from exams import schedules as _schedules
from exams.seating import _related
from relief.calendar import school_day
from ttgen.export import _split_list
from ttgen.spec import staff_day_indexes, staff_items


def key(name) -> str:
    """the name as the hub compares it: every white space gone, upper-cased"""
    return "".join(str(name or "").split()).upper()


def _terms(cal):
    return [dict(name=t.get("name"), start=t.get("start"), end=t.get("end"), open=bool(t.get("open"))) for t in (cal or {}).get("terms") or []]


def _rooms(names, parts):
    """the rooms each of names holds: itself, the combined venues it is in and the rooms it is made of; no room and TBC hold none"""
    out = []
    for n in names:
        if n and n != "TBC":
            out += [r for r in _related(n, parts) if r not in out]
    return out


def _merged(spans):
    """[(date, room, start, end, what, whose, handles)] with overlapping or touching spans of one (date, room, what, whose) made one,
    with the handles of them all, sorted by (date, room, start). whose: a lesson's (classes, subject, wet, was, change), () for
    anything else, so two classes back to back are two rows"""
    out = []
    for r in sorted(spans, key=lambda r: (r[0], r[1], r[4], r[5], r[2], r[3])):
        last = out[-1] if out else None
        if last and last[:2] == r[:2] and last[4:6] == r[4:6] and r[2] <= last[3]:
            out[-1] = (last[0], last[1], last[2], max(last[3], r[3]), *last[4:6], tuple(dict.fromkeys(last[6] + r[6])))
        else:
            out.append(r)
    return sorted(out)


def _row(date, room, start, end, what, whose, handles) -> dict:
    out = dict(date=date, room=room, start=_days.hhmm(start), end=_days.hhmm(end), what=what)
    if whose:
        out.update(classes=list(whose[0]), subject=whose[1], wet=whose[2])
        if whose[3]:
            out.update(was=whose[3], change=whose[4])
        elif handles:
            out.update(lessons=list(handles))
    return out


def known(m) -> dict:
    """the timetable's own rooms by key: its rooms, then the names in its room_parts (each whole, then its parts), once each
    (compared through key), in a stable order. No room and TBC are none of them"""
    names = [r.get("name") for r in m.get("rooms") or []]
    for whole, parts in (m.get("room_parts") or {}).items():
        names += ([] if whole in (m.get("joined") or {}) else [whole]) + list(parts or [])
    out = {}
    for n in names:
        n = str(n or "").strip()
        if n and n != "TBC":
            out.setdefault(key(n), n)
    return out


def _venues(main) -> list:
    """every place the main timetable can hold: its own rooms (known). A teacher-only period's place is not one unless it is
    one of these: it is typed freely and is never sent as it was typed"""
    return list(known(main).values())


def _parts(main) -> dict:
    """the combined venues: {each: the rooms it is made of}. A lesson in one holds the others, which the hub must know before
    it puts a lesson over a booking"""
    joined = main.get("joined") or {}
    return {k: list(v) for k, v in (main.get("room_parts") or {}).items() if k not in joined}


def rows(pub, cal, copies, d: datetime.date, kept=None):
    """what holds a room on d, before rows are merged: None when d is no school day, else one dict a span: room, start, end (minutes),
    what, wet, and of a lesson row (its place in the model's lessons; None for anything else), classes, subject, was, change and
    handle ("" but in its own room). kept: a dict a caller reading many dates passes each time (what is read once a model)"""
    kept = {} if kept is None else kept
    iso = d.isoformat()
    m = store.at(pub, d)["model"]
    day = school_day(cal, m["days"], d)
    if day is None:
        return None
    out = []
    joined = m.get("joined") or {}      # a special lesson in several places holds each of them, never their joined text
    parts = {k: v for k, v in (m.get("room_parts") or {}).items() if k not in joined}
    for r in _days.merged_view(pub, cal, copies, iso)["lessons"]:
        x = m["lessons"][r["row"]]
        dry = _rooms(joined.get(r["room"], [r["room"]]), parts)
        wet = [n for n in _rooms(_split_list(r["rain"]), parts) if n not in dry]
        classes, subject = tuple(r["classes"] or ()), str(r["subject"] or "")
        for n in dry + wet:
            own = n == r["room"] and not x.get("rooms")
            was = x.get("was_room") or "" if own else ""
            hand = dayrooms.handle(dayrooms.key_of(x, iso, day), n) if own and not was else ""
            out += [dict(room=n, start=a, end=b, what="lesson", wet=n in wet, row=r["row"], classes=classes, subject=subject, was=was,
                         change=x.get("room_change") or "" if was else "", handle=hand) for a, b in r["running"]]
    bare = lambda n, a, b, what: dict(room=n, start=a, end=b, what=what, wet=False, row=None)
    if ("staff", id(m)) not in kept:
        setup = m.get("setup") if isinstance(m.get("setup"), dict) else {}
        places = known(m)      # a place that is one of the rooms, under the room's own name; any other place is left out
        kept["staff", id(m)] = [(it, places[key(it["place"])]) for it in staff_items(setup) if key(it["place"]) in places]
    for it, room in kept["staff", id(m)]:
        if m["days"].index(day) in staff_day_indexes(m["days"], it):
            out += [bare(n, *it["minutes"], "duty") for n in _rooms([room], parts)]
    if ("busy", id(m)) not in kept:     # read against this date's own timetable: a whole day ends where its day ends
        kept["busy", id(m)] = _schedules.busies(copies, m)
    for b in kept["busy", id(m)]:
        if b["date"] == iso and b.get("room"):
            out += [bare(n, b["start"], b["end"], "event" if b.get("kind") == _schedules.EVENT else "exam") for n in _rooms([b["room"]], parts)]
    return out


def holds(pub, cal, copies, start: datetime.date, end: datetime.date) -> dict:
    """for start..end: venues (every place the main timetable can hold: _venues), parts (its combined venues: _parts), terms (name, start, end, open), taken (one dict a held span: date, room,
    start and end "HH:MM", what: lesson, duty, exam or event; a lesson's also classes, subject and wet, True for a room it takes
    only on a wet day, and in its own room lessons, its handles, or when a one-day change put it there was and change) and unsure
    (the ISO school dates whose special timetable could not
    be laid, so nothing is said of them). copies: the approved copies of the exams and events (schedules.on_site()); pub None:
    nothing published, so the terms alone"""
    out = dict(venues=[], parts={}, terms=_terms(cal), taken=[], unsure=[])
    if pub is None:
        return out
    out["venues"], out["parts"] = _venues(pub["model"]), _parts(pub["model"])
    found, kept = [], {}
    for i in range((end - start).days + 1):
        d = start + datetime.timedelta(days=i)
        iso = d.isoformat()
        if school_day(cal, store.at(pub, d)["model"]["days"], d) is None:
            continue
        if store.unlaid(pub, d):
            out["unsure"].append(iso)
            continue
        for r in rows(pub, cal, copies, d, kept):
            whose = (r["classes"], r["subject"], r["wet"], r["was"], r["change"]) if r["what"] == "lesson" else ()
            found.append((iso, r["room"], r["start"], r["end"], r["what"], whose, (r["handle"],) if r.get("handle") else ()))
    out["taken"] = [_row(*r) for r in _merged(found)]
    return out


_READ = ("days", "NP", "times", "school", "lessons", "rooms", "room_parts", "classes", "levels", "setup")   # what holds reads of a model


def stamp(pub, cal, copies) -> str:
    """16 hex characters that change whenever holds could: made from the calendar, the copies, what holds reads of the main
    timetable, and the special timetables and one-day room changes laid on it"""
    model = (pub or {}).get("model") or {}
    what = dict(cal=cal, copies=list(copies), model={k: model.get(k) for k in _READ}, specials=getattr(pub, "copies", []), rooms=getattr(pub, "rooms", []))
    return hashlib.sha256(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:16]
