"""One-day room changes: a lesson in another room on one date, the weekly timetable as it was.

The school's hub asks for them (app.hub_room_change, app.hub_room_undo): its timetable committee moves a lesson to a free room,
or swaps the rooms of two. They are kept in DATA/dayrooms.json, every one ever made (one put back is marked undone), and laid
on the week they fall in by store.Timetables.on, after any special timetable, so every page, relief and the hub's own reads show
the lesson where it is that day.

A change names its lesson by relief's key (date, day, periods, classes, subject, group) and the room it had. One that matches no
lesson any more (a new publish, a special timetable) is skipped, never an error: the lesson is where the timetable says.
A lesson moved already is put back first, never moved again. Two lessons swapped are one change, written at once."""
import datetime
import hashlib
import os
import threading

import store

PATH = os.path.join(store.DATA, "dayrooms.json")
_LOCK = threading.RLock()     # one process: held from reading the file to writing it

GONE = "That lesson has changed since you looked. Look at the day again."
MOVED = "That lesson is in another room that day already. Put it back first."
PASSED = "That day has passed."
NO_DAY = "The timetable cannot be changed on that day."
NO_ROOM = "{room} is not one of the timetable's rooms."
TAKEN = "{room} is taken then ({what}, {start} to {end})."
NOT_THERE = "There is no such room change."
UNREADABLE = "The room changes could not be read, so nothing was changed."
_KINDS = {"duty": "a duty", "exam": "an exam", "event": "an event"}


class Refused(ValueError):
    """a change that cannot be made; its message is for the person who asked"""


class Unreadable(Exception):
    """the file is there and cannot be read: nothing is written over it"""


def stamp():
    """the file's time, for the published timetable's cache; None when there is none"""
    try: return os.stat(PATH).st_mtime_ns
    except OSError: return None


def _read() -> list:
    if not os.path.exists(PATH): return []
    got = store.read_json(PATH, None)
    rows = got.get("changes") if isinstance(got, dict) else None
    if not isinstance(rows, list): raise Unreadable()
    return rows


def every() -> list:
    """every change ever made, those put back too; [] when the file cannot be read (a page never fails for it)"""
    try: return _read()
    except Unreadable:
        print("WARNING: the one-day room changes could not be read; lessons show their usual rooms")
        return []


def active(rows=None) -> list:
    return [c for c in (every() if rows is None else rows) if not c.get("undone")]


_kept = dict(stamp=None, rows=[])


def current(key, room) -> str:
    """the room a lesson kept elsewhere (an absence's copy of it: its key and the room it had then) is in now"""
    at = stamp()
    if at is None: return room or ""
    if _kept["stamp"] != at: _kept.update(rows=every(), stamp=at)
    mine = [(c, m) for c in _kept["rows"] for m in c["moves"] if m["key"] == key]
    was = next((m["was"] for c, m in reversed(mine) if room in (m["was"], m["room"])), room)
    return next((m["room"] for c, m in mine if m["was"] == was and not c.get("undone")), was) or ""


def key_of(x, iso, day) -> str:
    from relief import lessons as _lessons      # here, not at the top: the store imports this module, and relief the store
    return _lessons._key(iso, day, int(x["p"]), int(x.get("n") or 1), list(x.get("classes") or []), x.get("subject") or "", x.get("group") or "")


def handle(key, room) -> str:
    """what the hub calls a lesson by: says nothing of it, and is another once the lesson or its room is"""
    return hashlib.sha256(f"{key}|{room}".encode()).hexdigest()[:16]


def what(x) -> str:
    return " ".join(v for v in (", ".join(x.get("classes") or []), str(x.get("subject") or "")) if v) or "a lesson"


def lay(pub, changes, cal, d) -> dict:
    """pub itself when no change finds its lesson in d's week, else a new dict(meta, model, codes, views) with those lessons in
    their rooms of the day: each a new dict (the main timetable's own are never written to) in its old place in the list, with
    was_room and room_change (the change's id)"""
    from relief.calendar import school_day
    from specials.overlay import week_of
    week = {x.isoformat(): x for x in week_of(d)}
    mine = [c for c in changes if c["date"] in week]
    if not mine: return pub
    model = pub["model"]
    lessons, said = list(model["lessons"]), {}
    for iso in sorted({c["date"] for c in mine}):
        day = school_day(cal or {}, model["days"], week[iso])
        if day is None: continue
        to = {(m["key"], m["was"]): (m["room"], c["id"]) for c in mine if c["date"] == iso for m in c["moves"]}
        for i, x in enumerate(model["lessons"]):
            if model["days"][x["d"]] != day or x.get("rooms"): continue
            got = to.get((key_of(x, iso, day), x["room"]))
            if got:
                lessons[i] = dict(x, room=got[0], was_room=x["room"], room_change=got[1])
                line = dict(what=what(x), classes=list(x["classes"]), was=x["room"], room=got[0])
                if line not in said.setdefault(iso, []): said[iso].append(line)
    if not said: return pub
    meta = dict(pub.get("meta") or {})
    ids = hashlib.sha256(",".join(sorted(c["id"] for c in mine)).encode()).hexdigest()[:8]
    meta["published_at"] = (meta.get("published_at") or "") + " + room changes " + ids     # a page left open reloads (app._laid_stamp)
    meta["room_changes"] = said
    return dict(pub, meta=meta, model=dict(model, lessons=lessons), views={})


def line(meta, cls=None) -> str:
    """"Room changes: Tue 12 Jan, 3A Art is in LT2, not 3-01." for the page of a week that has any; cls: a student's class, told only its own"""
    from exams.days import nice
    out = [f"{nice(iso)}, {x['what']} is in {x['room']}, not {x['was']}" for iso, xs in sorted((meta.get("room_changes") or {}).items())
           for x in xs if cls is None or cls in x["classes"]]
    return "Room changes: " + "; ".join(out) + "." if out else ""


def _clashes(pub, cal, copies, d, groups, back=False):
    """raise Refused when a moved lesson shares a room with anything else then; groups: {its place in the model's lessons: which
    move it is in} (lessons moved together may share their room, as they did). back: they go to their own rooms, where whatever
    else the timetable itself has there shared it all along"""
    import hubrooms
    from exams.days import hhmm
    rows, lessons = hubrooms.rows(pub, cal, copies, d), pub.on(d)["model"]["lessons"]
    for a in rows:
        if a["row"] not in groups or a["wet"]: continue
        for b in rows:
            if b["room"] != a["room"] or b["end"] <= a["start"] or b["start"] >= a["end"] or groups.get(b["row"]) == groups[a["row"]]: continue
            if back and b["what"] == "lesson" and not lessons[b["row"]].get("was_room"): continue
            raise Refused(TAKEN.format(room=a["room"], start=hhmm(b["start"]), end=hhmm(b["end"]),
                                       what=what(b) if b["what"] == "lesson" else _KINDS[b["what"]]))


def _trial(pub, changes):
    return store.Timetables(pub.main, pub.copies, pub.cal, rooms=changes)


def _on(pub, cal, iso, today):
    """(the date, its timetable, its cycle day); Refused for a day that has passed, is no school day or cannot be laid"""
    from relief.calendar import school_day
    d = datetime.date.fromisoformat(iso)
    if d < today: raise Refused(PASSED)
    shown = pub.on(d)
    day = school_day(cal, shown["model"]["days"], d)
    if day is None or pub.unlaid(d): raise Refused(NO_DAY)
    return d, shown, day


def change(pub, cal, copies, *, id, date, moves, by, reason, today, now) -> dict:
    """make one change: moves [(handles of the lessons, the room they go to)]. Returns it as kept; the same id again returns the
    one made before, so a call sent twice changes nothing twice"""
    import hubrooms
    with _LOCK:
        try: rows = _read()
        except Unreadable: raise Refused(UNREADABLE)
        had = next((c for c in rows if c["id"] == id), None)
        if had and had.get("undone"): raise Refused(NOT_THERE)
        if had: return had
        pub = _trial(pub, active(rows))            # the file as it is now, whatever the caller's copy was made from
        d, shown, day = _on(pub, cal, date, today)
        known, model = hubrooms.known(pub["model"]), shown["model"]
        at = {}
        for i, x in enumerate(model["lessons"]):
            if model["days"][x["d"]] == day and not x.get("rooms"): at.setdefault(handle(key_of(x, date, day), x["room"]), []).append(i)
        made, groups = [], {}
        for n, (handles, room) in enumerate(moves):
            to = known.get(hubrooms.key(room))
            if to is None: raise Refused(NO_ROOM.format(room=room))
            for h in handles:
                if h not in at: raise Refused(GONE)
                for i in at[h]:
                    x = model["lessons"][i]
                    if x.get("was_room"): raise Refused(MOVED)
                    if x["room"] == to or i in groups: raise Refused(GONE)
                    groups[i] = n
                x = model["lessons"][at[h][0]]
                made.append(dict(key=key_of(x, date, day), what=what(x), was=x["room"], room=to))
        new = dict(id=id, date=date, moves=made, by=by, reason=reason, at=now, undone=None)
        _clashes(_trial(pub, active(rows) + [new]), cal, copies, d, groups)
        store.write_json(PATH, dict(changes=rows + [new]))
        return new


def undo(pub, cal, copies, *, id, by, today, now) -> dict:
    """put one change back. A change whose lesson is no longer there is marked undone all the same; one undone already is given back"""
    with _LOCK:
        try: rows = _read()
        except Unreadable: raise Refused(UNREADABLE)
        had = next((c for c in rows if c["id"] == id), None)
        if had is None: raise Refused(NOT_THERE)
        if had.get("undone"): return had
        pub = _trial(pub, active(rows))
        d, shown, _ = _on(pub, cal, had["date"], today)
        back = {i: x["was_room"] for i, x in enumerate(shown["model"]["lessons"]) if x.get("room_change") == id}
        _clashes(_trial(pub, [c for c in active(rows) if c["id"] != id]), cal, copies, d, back, back=True)
        done = dict(had, undone=dict(by=by, at=now))
        store.write_json(PATH, dict(changes=[done if c["id"] == id else c for c in rows]))
        return done


def stop(pub, cal, copies, *, id, by, today, now):
    """the hub heard no answer to a change: undo it if it was made, and if it was not, keep its id as put back already, so a call
    still on its way makes nothing. Returns the change undone, None when none was made"""
    with _LOCK:
        try: rows = _read()
        except Unreadable: raise Refused(UNREADABLE)
        if any(c["id"] == id and c["moves"] for c in rows): return undo(pub, cal, copies, id=id, by=by, today=today, now=now)
        if not any(c["id"] == id for c in rows):
            store.write_json(PATH, dict(changes=rows + [dict(id=id, date="", moves=[], by=by, reason="", at=now, undone=dict(by=by, at=now))]))
        return None


def people(pub, done) -> set:
    """the teachers a change is told to: those of its lessons, and the relief teachers sent to them"""
    from relief import absences, cover
    d, keys = datetime.date.fromisoformat(done["date"]), {m["key"] for m in done["moves"]}
    model = store.at(pub, d)["model"]
    day = done["moves"][0]["key"].split("/")[1]
    out = {t for x in model["lessons"] if model["days"][x["d"]] == day and key_of(x, done["date"], day) in keys
           and {x["room"], x.get("was_room")} & {v for m in done["moves"] for v in (m["was"], m["room"])} for t in x["teachers"]}
    for r in absences.all_records():
        for x in r.get("lessons") or []:
            if x.get("key") in keys:
                out |= {c["relief"] for c in cover.covers(x) if cover.state(r, x, c) in cover.APPROVED and cover.sent_out(c)}
    return out
