"""What the main site shows of exams: read only from the approved copies (schedules.on_site()). Pure: reads no files.

Every function takes `scheds`, the approved copies. What a student code may see is cut here, not in the routes: with
full=False there are no teacher names, duty rooms, roster or prints, and a class's room leaves out students with an
access arrangement of their own room, a reader or a scribe.
"""
import datetime as _datetime

from exams import approval as _approval
from exams import days as _days
from exams import papers as _papers
from exams import printouts as _printouts
from exams import programme as _programme
from exams import schedules as _schedules
from exams import seating as _seating

PRINTS = ("seating", "roster-day", "roster-teacher", "timetable")
SEP = " · "
EVENT_ROLE = "At event"


def _event(s):
    return s.get("kind") == "event"


_place = _schedules.place   # where an event is (a programme: how many activities over how many days)


def _row_place(row, s, model, only_class=None):
    """where a programme row is: its rooms (with, for one class, only that class's home room when Own classrooms is ticked), then
    the typed place, joined with commas"""
    if only_class is None:
        rooms = _programme.row_rooms(row, s, model)
    else:
        home = next((c.get("home") for c in model.get("classes") or [] if c["name"] == only_class), None)
        rooms = list(row.get("rooms") or []) + ([home] if row.get("own_rooms") and home else [])
    return ", ".join(dict.fromkeys(rooms + ([row["place"]] if row.get("place") else [])))


def _prog_rows(s, date):
    """the rows of a programme event on a date (none outside the event's dates), in the order every sentence uses"""
    return _programme.rows_in_order(s, date) if s["start"] <= date <= s["end"] else []


def _first_last(win):
    """(first start, last end) over every class's spans of a day: the one stretch an event holds"""
    return min(sp[0][0] for sp in win.values()), max(sp[-1][1] for sp in win.values())


def _ev_dates(pub, cal, s):
    """[(date, {class: [(start, end), ...]})] of an event: the school dates (every date when cal is None) with classes on"""
    model = pub["model"]
    bnds = _days.bounds(model)
    out = []
    d, last = _days._date(s["start"]), _days._date(s["end"])
    while d <= last:
        iso = d.isoformat()
        if cal is None or _days.school_day(cal, model["days"], d) is not None:
            win = _days.spans(s, iso, model, bnds)
            if win:
                out.append((iso, win))
        d += _datetime.timedelta(days=1)
    return out


def _duty_text(s, name):
    return ", ".join(("%s %s" % (d.get("duty") or "", d.get("time") or "")).strip() for d in s.get("duties") or [] if d.get("who") == name)


def _span(a, b, bnds):
    return dict(p=pos(bnds, a), n=round(pos(bnds, b) - pos(bnds, a), 3))


def pos(bnds, m) -> float:
    """period position: the period's number plus the fraction of it gone, 0..len(bnds), to 3 places"""
    if not bnds or m <= bnds[0][0]:
        return 0.0
    for i, (a, b) in enumerate(bnds):
        if m < a:
            return round(float(i), 3)
        if m < b:
            return round(i + (m - a) / (b - a), 3)
    return round(float(len(bnds)), 3)


def _order(scheds):
    return sorted(scheds, key=lambda s: (s.get("start") or "", s.get("name") or ""))


def _active(scheds, today):
    return [s for s in _order(scheds) if today.isoformat() <= _approval.last_date(s)]


def _counts(s, date):
    return s["start"] <= date <= s["end"] or any(p.get("date") == date for p in s.get("papers") or [])


def _made(s):
    return s.get("made") or {}


def _papers_at(s):
    """{sitting key: [paper]} of the made sittings, in paper order"""
    by_id = {p["id"]: p for p in s.get("papers") or []}
    return {x["key"]: [by_id[i] for i in x["papers"] if i in by_id] for x in _seating.sittings(s)}


def _label(ps):
    return SEP.join(_papers.label(p) for p in ps)


def _hm(m):
    return _days.hhmm(m)


def _seat_of(s, key):
    """{student id: (room, seat)} of one sitting"""
    return {sid: (room, seat) for room, rows in (_made(s).get("seats") or {}).get(key, {}).items() for sid, seat in rows}


def _class_items(pub, s, date, bnds):
    model = pub["model"]
    cls = {x["id"]: x.get("cls") for x in model.get("students") or []}
    access = {a["student"]: a for a in s.get("access") or [] if isinstance(a, dict) and a.get("student")}
    held = _papers_at(s)
    out = {}
    if _event(s):
        bnds = _days.bounds(model)
        if _programme.is_programme(s):
            for r in _prog_rows(s, date):
                a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
                for c in _programme.row_classes(r, s, model):
                    out.setdefault(c, []).append(dict(start=r["from"], end=r["to"], label=r["what"], room=_row_place(r, s, model, c), seat_note="",
                                                      exam=s["name"], kind="event", **_span(a, b, bnds)))
            return out
        for c, sp in _days.spans(s, date, model, bnds).items():
            for a, b in sp:
                out.setdefault(c, []).append(dict(start=_hm(a), end=_hm(b), label=s["name"], room=_place(s), seat_note="", exam=s["name"], kind="event",
                                                  **_span(a, b, bnds)))
        return out
    for sit in _seating.sittings(s):
        if sit["date"] != date:
            continue
        ps = [p for p in held.get(sit["key"], []) if p.get("who") in ("level", "groups")]
        sat = _seat_of(s, sit["key"])
        by_class = {}
        for p in ps:
            for sid in _papers.who_sits(p, model):
                by_class.setdefault(cls.get(sid), {}).setdefault(p["id"], []).append(sid)
        for c, mine in by_class.items():
            if not c:
                continue
            chosen = [p for p in ps if p["id"] in mine]
            end = max(sit["start"] + p["minutes"] for p in chosen)
            rooms = {}
            for sid in {x for v in mine.values() for x in v}:
                a = access.get(sid) or {}
                if a.get("own_room") or a.get("reader") or a.get("scribe") or sid not in sat:
                    continue
                rooms[sat[sid][0]] = rooms.get(sat[sid][0], 0) + 1
            order = sorted(rooms, key=lambda r: (-rooms[r], r))
            others = sorted(order[1:])
            out.setdefault(c, []).append(dict(
                start=_hm(sit["start"]), end=_hm(end), label=_label(chosen), room=order[0] if order else "",
                seat_note="also " + ", ".join(others) if others else "", exam=s["name"],
                p=pos(bnds, sit["start"]), n=round(pos(bnds, end) - pos(bnds, sit["start"]), 3)))
    return out


def _all_duties(s):
    held = _papers_at(s)
    for d in _made(s).get("duties") or []:
        yield d, held.get(d["key"], [])


def _duties_on(s, date):
    return ((d, ps) for d, ps in _all_duties(s) if d["date"] == date)


def day(pub, cal, scheds, date, full, only=None) -> dict:
    """only: with full False, the one teacher whose own duties and events are kept (no rooms): a plain teacher's page"""
    model = pub["model"]
    bnds = _days.bounds(model)
    counted = [s for s in _order(scheds) if _counts(s, date)]
    merged = _days.merged_view(pub, cal, counted, date)
    empty = dict(classes={}, stopped=[], shortened=[], teachers={}, rooms={}, banner="")
    if merged["day"] is None:
        return dict(date=date, day=None, exams=empty)
    stopped, shortened = [], []
    for r in merged["lessons"]:
        if r["stopped"]:
            stopped.append(r["row"])
            shortened += [[r["row"], _hm(a), _hm(b)] for a, b in r["running"]]
    classes, teachers, rooms = {}, {}, {}
    for s in counted:
        for c, items in _class_items(pub, s, date, bnds).items():
            classes.setdefault(c, []).extend(items)
        if not full and only is None:
            continue
        if _event(s) and _programme.is_programme(s):
            rows = _prog_rows(s, date)
            if rows:
                h = _programme.hours(s, date)
                team = _programme.team_on(s, date)
                for n in team:
                    if not full and n != only: continue
                    teachers.setdefault(n, []).append(dict(start=_hm(h[0]), end=_hm(h[1]), label=s["name"], room="Programme", role=EVENT_ROLE,
                                                           duty=_duty_text(s, n), exam=s["name"], kind="event", **_span(h[0], h[1], bnds)))
                for r in rows:
                    a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
                    span = dict(start=r["from"], end=r["to"], label="%s, %s" % (s["name"], r["what"]))
                    for n in _programme.leaders_on(r, s, date, model):
                        if n in team or (not full and n != only): continue
                        teachers.setdefault(n, []).append(dict(span, room=_row_place(r, s, model), role=EVENT_ROLE, duty="", exam=s["name"], kind="event",
                                                               **_span(a, b, bnds)))
                    for v in _programme.row_rooms(r, s, model) if full else []:
                        rooms.setdefault(v, []).append(dict(span, exam=s["name"], kind="event", **_span(a, b, bnds)))
            continue
        if _event(s):
            day_win = _days.spans(s, date, model, bnds)
            if day_win:
                a, b = _first_last(day_win)
                span = dict(start=_hm(a), end=_hm(b), label=s["name"])
                pn = _span(a, b, bnds)
                for n in s.get("going") or []:
                    if not full and n != only: continue
                    teachers.setdefault(n, []).append(dict(span, room=_place(s), role=EVENT_ROLE, duty=_duty_text(s, n), exam=s["name"], kind="event", **pn))
                for v in (s.get("venues") or []) if full else []:
                    rooms.setdefault(v, []).append(dict(span, exam=s["name"], kind="event", **pn))
            continue
        for d, ps in _duties_on(s, date):
            lab = _label(ps)
            span = dict(start=_hm(d["start"]), end=_hm(d["end"]), label=lab)
            pn = dict(p=pos(bnds, d["start"]), n=round(pos(bnds, d["end"]) - pos(bnds, d["start"]), 3))
            if full: rooms.setdefault(d["room"], []).append(dict(span, exam=s["name"], **pn))
            for n in d.get("names") or []:
                if not full and n != only: continue
                teachers.setdefault(n, []).append(dict(span, room=d["room"], role="Chief invigilator" if d.get("chief") == n else "Invigilate",
                                                       exam=s["name"], **pn))
    for lst in list(classes.values()) + list(teachers.values()) + list(rooms.values()):
        lst.sort(key=lambda x: x["start"])
    exams = dict(classes=classes, stopped=stopped, shortened=shortened, teachers=teachers, rooms=rooms,
                 banner=SEP.join(s["name"] for s in counted))
    return dict(date=date, day=merged["day"], exams=exams)


def _banner(shown, today):
    parts = []
    for s in shown:
        if (_days._date(s["start"]) - today).days <= 7:
            span = _days.nice(s["start"]) if s["start"] == s["end"] else "%s–%s" % (_days.nice(s["start"]), _days.nice(s["end"]))
            parts.append("%s: %s." % (s["name"], span))
    return " ".join(parts) or None


def _event_row(pub, cal, s, full):
    model = pub["model"]
    dates = _ev_dates(pub, cal, s)
    seen = {c for _, win in dates for c in win}
    bnds = _days.bounds(model)
    row = dict(id=s["id"], name=s["name"], kind="event", start=s["start"], end=s["end"], classes=[c["name"] for c in model.get("classes") or [] if c["name"] in seen],
               where=_place(s), days=[dict(date=iso, start=_hm(_first_last(win)[0]), end=_hm(_first_last(win)[1])) for iso, win in dates])
    if full:
        row.update(in_charge=s.get("in_charge"), going=list(s.get("going") or []), duties=[dict(duty=d.get("duty"), who=d.get("who"), time=d.get("time")) for d in s.get("duties") or []])
    return row


def listing(pub, scheds, today, full, cal=None) -> dict:
    shown = _active(scheds, today)
    rows = []
    for s in shown:
        if _event(s):
            rows.append(_event_row(pub, cal, s, full))
            continue
        levels = {}
        for p in sorted(s.get("papers") or [], key=lambda p: (p.get("date") or "", p.get("start") or "")):
            if p.get("who") in ("level", "groups") and p.get("date") and p.get("start"):
                a = _days.minutes(p["start"])
                levels.setdefault(p["level"], []).append(dict(date=p["date"], start=_hm(a), end=_hm(a + p["minutes"]), label=_papers.label(p)))
        row = dict(id=s["id"], name=s["name"], kind=s.get("kind"), start=s["start"], end=s["end"], levels=levels)
        if full:
            held = _papers_at(s)
            row["roster"] = [dict(date=d["date"], start=_hm(d["start"]), end=_hm(d["end"]), room=d["room"], label=_label(held.get(d["key"], [])),
                                  names=list(d.get("names") or []), chief=d.get("chief"))
                             for d in sorted(_made(s).get("duties") or [], key=lambda d: (d["date"], d["start"], d["room"]))]
            row["prints"] = [[_printouts.TITLES[w], "/api/published/exams/%s/print/%s.pdf" % (s["id"], w)] for w in PRINTS]
        rows.append(row)
    return dict(schedules=rows, banner=_banner(shown, today))


def my_duties(pub, cal, scheds, name, today) -> dict:
    """a teacher's duties on the approved copies, and the lessons of theirs that don't happen on those exams' dates (with
    or without a duty)"""
    out, dates = [], set()
    for s in _active(scheds, today):
        d0, d1 = _days._date(s["start"]), _days._date(s["end"])
        while d0 <= d1:
            dates.add(d0.isoformat())
            d0 += _datetime.timedelta(days=1)
        if _event(s) and _programme.is_programme(s):
            model = pub["model"]
            rows = []
            for iso in _programme.dates_with_rows(s):
                team = name in _programme.team_on(s, iso)
                for r in _prog_rows(s, iso):
                    if team or name in _programme.leaders_on(r, s, iso, model):
                        rows.append(dict(date=iso, start=r["from"], end=r["to"], duty=r["what"], room=_row_place(r, s, model),
                                         **{"for": _programme.for_text(r)}))
            if rows:
                out.append(dict(id=s["id"], name=s["name"], kind="event", where=_place(s), in_charge=s.get("in_charge"),
                                minutes=sum(_days.minutes(d["end"]) - _days.minutes(d["start"]) for d in rows), duties=rows))
            continue
        if _event(s):
            if name in (s.get("going") or []):
                spans = [(iso,) + _first_last(win) for iso, win in _ev_dates(pub, cal, s)]
                out.append(dict(id=s["id"], name=s["name"], kind="event", where=_place(s), in_charge=s.get("in_charge"),
                                minutes=sum(b - a for _, a, b in spans),
                                duties=[dict(date=iso, start=_hm(a), end=_hm(b), duty=_duty_text(s, name)) for iso, a, b in spans]))
            continue
        mine = [(d, ps) for d, ps in _all_duties(s) if name in (d.get("names") or [])]
        if not mine:
            continue
        mine.sort(key=lambda x: (x[0]["date"], x[0]["start"], x[0]["room"]))
        rows = []
        for d, ps in mine:
            seated = ((_made(s).get("seats") or {}).get(d["key"]) or {}).get(d["room"]) or []
            chief = d.get("chief")
            rows.append(dict(date=d["date"], start=_hm(d["start"]), end=_hm(d["end"]), room=d["room"], label=_label(ps), students=len(seated),
                             others=[n for n in d.get("names") or [] if n != name], chief=chief if chief and chief != name else None,
                             role="Chief invigilator" if chief == name else "Invigilate"))
        out.append(dict(id=s["id"], name=s["name"], kind=s.get("kind"), scripts=s.get("scripts") or "", minutes=sum(d["end"] - d["start"] for d, _ in mine), duties=rows))
    lessons = []
    for iso in sorted(dates):
        for r in _days.merged_view(pub, cal, scheds, iso)["lessons"]:
            if name in r["teachers"]:
                lessons += [dict(date=iso, start=_hm(a), end=_hm(b), classes=list(r["classes"]), subject=r["subject"]) for a, b in r["stopped"]]
    lessons.sort(key=lambda x: (x["date"], x["start"]))
    return dict(schedules=out, lessons=lessons)


def _programme_days(s, model, bnds, cls):
    """a class's rows of a programme, one item each; the note says lessons run again when a whole period lies between a row's end and
    the class's next row (or the last period's end) and the class is not held in it"""
    out = []
    for iso in _programme.dates_with_rows(s):
        mine = [r for r in _prog_rows(s, iso) if cls in _programme.row_classes(r, s, model)]
        held = _programme.stop_spans(s, iso, model, bnds).get(cls, [])
        for i, r in enumerate(mine):
            end = _days.minutes(r["to"])
            nxt = _days.minutes(mine[i + 1]["from"]) if i + 1 < len(mine) else (bnds[-1][1] if bnds else end)
            free = any(end <= p and q <= nxt and not any(a < q and p < b for a, b in held) for p, q in bnds)
            out.append(dict(date=iso, start=r["from"], end=r["to"], label=r["what"], where=_row_place(r, s, model, cls),
                            note="then lessons as usual" if free else ""))
    return out


def my_exams(pub, cal, scheds, sid, today) -> dict:
    model = pub["model"]
    bnds = _days.bounds(model)
    out = []
    cls = next((x.get("cls") for x in model.get("students") or [] if x["id"] == sid), None)
    for s in _active(scheds, today):
        if _event(s) and _programme.is_programme(s):
            days = _programme_days(s, model, bnds, cls)
            if days:
                out.append(dict(id=s["id"], name=s["name"], kind="event", where=_place(s), papers=[], days=days))
            continue
        if _event(s):
            days = [dict(date=iso, start=_hm(win[cls][0][0]), end=_hm(win[cls][-1][1]),
                         note="then lessons from %s" % _hm(win[cls][-1][1]) if bnds and win[cls][-1][1] < bnds[-1][1] else "")
                    for iso, win in _ev_dates(pub, cal, s) if cls in win]
            if days:
                out.append(dict(id=s["id"], name=s["name"], kind="event", where=_place(s), papers=[], days=days))
            continue
        access = {a["student"]: a for a in s.get("access") or [] if isinstance(a, dict) and a.get("student")}
        mine = [p for p in s.get("papers") or [] if p.get("date") and p.get("start") and sid in _papers.who_sits(p, model)]
        if not mine:
            continue
        mine.sort(key=lambda p: (p["date"], _days.minutes(p["start"])))
        seats = {}
        rows = []
        last = {}
        for i, p in enumerate(mine):
            last[p["date"]] = i
        first = {}
        for i, p in enumerate(mine):
            first.setdefault(p["date"], i)
        for i, p in enumerate(mine):
            key = "%s %s" % (p["date"], _days.hhmm(_days.minutes(p["start"])))
            if key not in seats:
                seats[key] = _seat_of(s, key)
            room, seat = seats[key].get(sid, ("", ""))
            w0, w1 = _days._window(s, p["date"], bnds) if bnds else (0, 0)
            rep = (s.get("times") or {}).get("report")
            rows.append(dict(date=p["date"], report=rep if first[p["date"]] == i and bnds and w0 == bnds[0][0] else None,
                             start=_hm(_days.minutes(p["start"])), end=_hm(_papers.ends(p, sid, access)), label=_papers.label(p), room=room,
                             seat=seat, note="then lessons from %s" % _hm(w1) if last[p["date"]] == i and bnds and w1 < bnds[-1][1] else ""))
        out.append(dict(id=s["id"], name=s["name"], kind=s.get("kind"), papers=rows))
    return dict(schedules=out)
