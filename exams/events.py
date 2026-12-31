"""Events: who goes, the lessons an event stops, the rooms it frees and what it clashes with. Pure: reads no files except
the accounts' staff list (as invigilate.candidates does)."""
import store
from accounts import people as _accounts
from exams import approval as _approval
from exams import days as _days
from exams import invigilate as _inv
from exams import programme as _prog
from exams.relief_links import key_of as _key_of
from exams import schedules as _sched
from exams import seating as _seat

FREE = dict(never=[], backups=[], rules=dict(max_per_day=None))


def _people(pub):
    """the published teachers and the staff added in the accounts, with step 4's departments (as the pages see them)"""
    return _accounts.listing(pub)


def on_dates(pub, cal, s) -> list:
    """the dates of the event that are school days with classes on, in date order, with that day's window"""
    model = pub["model"]
    bnds = _days.bounds(model)
    out = []
    for e in _days.dates(s, cal, model):
        if e["day"] is None:
            continue
        classes = list(_days.spans(s, e["date"], model, bnds))
        if classes:
            out.append(dict(date=e["date"], day=e["day"], classes=classes, start=e["start"], end=e["end"]))
    return out


def _views(pub, cal, s):
    return [(e, _days.day_view(pub, cal, s, e["date"])) for e in on_dates(pub, cal, s)]


def _event_classes(pub, s):
    model = pub["model"]
    levels, chosen = _days.levels_of(s, model), set(s.get("classes") or [])
    return [c for c in model.get("classes") or [] if c["level"] in levels and (not chosen or c["name"] in chosen)]


def fill(pub, cal, s, way, dept="", names=(), classes=()) -> list:
    """the names a way of filling the going list gives that are not going yet and are on the timetable or staff list.
    A programme event fills "form teachers" and "teachers then" for the classes picked (classes), never for all"""
    if way not in _sched.GOING_BY:
        raise ValueError(_sched.EVENT_WRONG)
    people = _people(pub)
    known = [p["name"] for p in people]
    mine = _event_classes(pub, s)
    pick = None
    if _prog.is_programme(s) and way in ("form teachers", "teachers then"):
        pick = {c["name"] for c in mine} & set(classes or ())
        if not pick:
            raise ValueError("Pick which classes.")
        mine = [c for c in mine if c["name"] in pick]
    if way == "form teachers":
        got = [n for c in mine for n in c.get("parents") or []]
    elif way == "teachers then":
        seen = {}
        for e, view in _views(pub, cal, s):
            for l in view["lessons"]:
                if l["stopped"] and (pick is None or pick & set(l["classes"])):
                    for n in l["teachers"]:
                        seen.setdefault(n, (e["date"], l["stopped"][0][0], l["row"]))
        got = sorted(seen, key=seen.get)
    elif way == "department":
        if not str(dept or "").strip():
            raise ValueError("Pick a department.")
        got = [p["name"] for p in people if dept in p["depts"]]
    else:
        got = list(names)
    out, have = [], set(s.get("going") or [])
    for n in got:
        if n in known and n not in have and n not in out:
            out.append(n)
    return out


def _spans(view, name, start, end):
    return [(l, sp) for l in view["lessons"] if name in l["teachers"] for sp in l["running"] if sp[0] < end and sp[1] > start]


def going(pub, cal, s, elsewhere) -> list:
    views = _views(pub, cal, s)
    many = len(views) > 1
    parents = {}
    for c in _event_classes(pub, s):
        for n in c.get("parents") or []:
            parents.setdefault(n, []).append(c["name"])
    out = []
    for name in s.get("going") or []:
        tags = (["teacher in charge"] if name == s.get("in_charge") else []) + ["%s form teacher" % c for c in parents.get(name, [])]
        why, lessons, stops, marks = [], [], [], []
        for e, view in views:
            suffix = " (%s)" % _days.nice(e["date"]) if many else ""
            reason, _ = _inv._free(name, view, e["start"], e["end"], [], FREE, elsewhere=elsewhere)
            if reason:
                why.append(reason + suffix)
                continue
            mark = _inv.marked(name, view, e["start"], e["end"])
            if mark and mark not in marks:
                marks.append(mark)
            for l, sp in sorted(_spans(view, name, e["start"], e["end"]), key=lambda x: x[1][0]):
                lessons.append("teaches %s %s %s–%s%s" % (", ".join(l["classes"]), l["subject"], _days.hhmm(sp[0]), _days.hhmm(sp[1]), suffix))
            for l in view["lessons"]:
                if name in l["teachers"] and l["stopped"]:
                    for c in l["classes"]:
                        if c not in stops:
                            stops.append(c)
        if why:
            status, text = "not_free", why[0]
        elif lessons:
            status, text = "backup", "; ".join(lessons) + " → backup"
        elif marks:
            status, text = "period", "; ".join(marks)
        else:
            status, text = "free", "free then: lessons with %s stop" % ", ".join(stops) if stops else "free then"
        out.append(dict(name=name, tag=" · ".join(tags), status=status, text=text))
    return out


def lesson_lists(pub, cal, s) -> dict:
    out = dict(none=[], backup=[], runs=[])
    goes = set(s.get("going") or [])
    prog = _prog.is_programme(s)
    for e, view in _views(pub, cal, s):
        busy = _prog.busy_spans(s, e["date"], pub["model"]) if prog else {}
        for l in view["lessons"]:
            def item(span, note):
                return dict(date=e["date"], start=_days.hhmm(span[0]), end=_days.hhmm(span[1]), classes=list(l["classes"]),
                            subject=l["subject"], teachers=list(l["teachers"]), room=l["room"], note=note)
            for sp in l["stopped"]:
                out["none"].append(item(sp, "shortened" if l["running"] else ""))
            for sp in l["running"]:
                notes = {}
                if prog:   # at the programme over the hours (the team) or over their own rows (a leader)
                    for t in l["teachers"]:
                        hit = next(((a, b, w) for a, b, w in busy.get(t, ()) if sp[0] < b and sp[1] > a), None)
                        if hit:
                            notes[t] = "%s is at %s%s" % (t, s["name"], ": " + hit[2] if hit[2] else "")
                else:
                    whos = [t for t in l["teachers"] if t in goes] if sp[0] < e["end"] and sp[1] > e["start"] else []   # one per person going
                    notes = {t: "%s is at %s" % (t, s["name"]) for t in whos}
                whos = list(notes)
                for who in whos:
                    out["backup"].append(dict(item(sp, notes[who]), teacher=who,
                                              key=_key_of(store.at(pub, e["date"])["model"], l["row"], e["date"], e["day"])))
                if not whos:
                    out["runs"].append(item(sp, ""))
    return out


def _taken(pub, s):
    parts = pub["model"].get("room_parts") or {}
    out = set()
    if _prog.is_programme(s):   # a programme's venues are unused: its rows hold the rooms
        return out
    for v in s.get("venues") or []:
        out.update(_seat._related(v, parts))
    return out


def _rains(l) -> list:
    """the wet-weather rooms of a lesson: the published model joins several with ", " """
    return [x.strip() for x in str(l.get("rain") or "").split(",") if x.strip()]


def freed(pub, cal, s, elsewhere=()) -> list:
    parts = pub["model"].get("room_parts") or {}
    taken = _taken(pub, s)
    out = []
    for e, view in _views(pub, cal, s):
        used = set(taken)
        for r in _prog.rows_on(s, e["date"]) if _prog.is_programme(s) else ():
            for x in _prog.row_rooms(r, s, pub["model"]):
                used.update(_seat._related(x, parts))
        for b in elsewhere:   # a room another schedule's duty or venue uses then
            if b.get("room") and b["date"] == e["date"] and b["start"] < e["end"] and b["end"] > e["start"]:
                used.update(_seat._related(b["room"], parts))
        for l in view["lessons"]:
            if any(sp[0] < e["end"] and sp[1] > e["start"] for sp in l["running"]):
                for r in _days.places(l["room"]) + _rains(l):
                    if r:
                        used.update(_seat._related(r, parts))
        rooms = sorted({l["room"] for l in view["lessons"] if l["stopped"] and l["room"] and not used & set(_days.places(l["room"]))})
        if rooms:
            out.append(dict(date=e["date"], start=_days.hhmm(e["start"]), end=_days.hhmm(e["end"]), rooms=rooms))
    return out


def flags(pub, cal, s) -> list:
    parts = pub["model"].get("room_parts") or {}
    taken = _taken(pub, s)
    rows = []
    for e, view in _views(pub, cal, s):
        for l in view["lessons"]:
            for sp in l["running"]:
                if not (sp[0] < e["end"] and sp[1] > e["start"]):
                    continue
                if any(x in taken for x in _days.places(l["room"])):
                    room, wet = next(x for x in _days.places(l["room"]) if x in taken), ""
                elif any(x in taken for x in _rains(l)):
                    room, wet = next(x for x in _rains(l) if x in taken), " in wet weather"
                else:
                    continue
                rows.append((e["date"], sp[0], room, "%s %s–%s: %s with %s uses %s%s then." % (
                    _days.nice(e["date"]), _days.hhmm(sp[0]), _days.hhmm(sp[1]), l["subject"], ", ".join(l["classes"]), room, wet)))
    if _prog.is_programme(s):   # each row's rooms, over that row
        for e, view in _views(pub, cal, s):
            for r in _prog.rows_on(s, e["date"]):
                a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
                held = set()
                for x in _prog.row_rooms(r, s, pub["model"]):
                    held.update(_seat._related(x, parts))
                for l in view["lessons"]:
                    for sp in l["running"]:
                        if not (sp[0] < b and sp[1] > a):
                            continue
                        if any(x in held for x in _days.places(l["room"])):
                            room, wet = next(x for x in _days.places(l["room"]) if x in held), ""
                        elif any(x in held for x in _rains(l)):
                            room, wet = next(x for x in _rains(l) if x in held), " in wet weather"
                        else:
                            continue
                        line = (e["date"], sp[0], room, "%s %s–%s: %s with %s uses %s%s then." % (
                            _days.nice(e["date"]), _days.hhmm(sp[0]), _days.hhmm(sp[1]), l["subject"], ", ".join(l["classes"]), room, wet))
                        if line not in rows:
                            rows.append(line)
    return [r[3] for r in sorted(rows)]


def cuts(pub, cal, s) -> list:
    if _prog.is_programme(s):
        return _prog.cut_lines(s, pub["model"], _days.bounds(pub["model"]), cal)
    out = []
    for e, view in _views(pub, cal, s):
        n = _days.edge_cuts(view)
        if n:
            out.append("On %s the event time ends in the middle of %s." % (_days.nice(e["date"]), "1 lesson" if n == 1 else "%d lessons" % n))
    return out


def people_lines(pub, cal, s, elsewhere) -> list:
    """each person going who is not free for the event on a date, with why"""
    views = _views(pub, cal, s)
    prog = _prog.is_programme(s)
    names = list(dict.fromkeys(n for e, _v in views for n in _prog.team_on(s, e["date"]))) if prog else s.get("going") or []
    out = []
    for name in names:
        for e, view in views:
            if prog and name not in _prog.team_on(s, e["date"]):
                continue
            why, _ = _inv._free(name, view, e["start"], e["end"], [], FREE, elsewhere=elsewhere)
            if why:
                out.append("%s, %s %s–%s: %s." % (name, _days.nice(e["date"]), _days.hhmm(e["start"]), _days.hhmm(e["end"]), why))
    return out


def leader_lines(pub, cal, s, elsewhere) -> list:
    """each row leader (not on the team, who is checked over the hours) who is not free for their row, with why"""
    if not _prog.is_programme(s):
        return []
    out = []
    for e, view in _views(pub, cal, s):
        team = _prog.team_on(s, e["date"])
        for r in _prog.rows_in_order(s, e["date"]):
            a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
            for name in _prog.leaders_on(r, s, e["date"], pub["model"]):
                if name in team:
                    continue
                why, _ = _inv._free(name, view, a, b, [], FREE, elsewhere=elsewhere)
                if why:
                    out.append("%s, %s %s–%s (%s): %s." % (name, _days.nice(e["date"]), r["from"], r["to"], r["what"], why))
    return out


def other_lines(pub, cal, s, elsewhere, others) -> list:
    """the other schedules (copies) holding the event's classes at the same time, and using a venue it takes"""
    model = pub["model"]
    bnds = _days.bounds(model)
    parts = model.get("room_parts") or {}
    taken = _taken(pub, s)
    dates = on_dates(pub, cal, s)
    elsewhere = [b for b in elsewhere if b.get("kind") != "relief"]
    tags = sorted({(o["name"], o["status"]) for o in others} | {(b["name"], b["status"]) for b in elsewhere})
    shares, uses = [], []
    for tag in tags:
        label = "%s (%s)" % tag
        for e in dates:
            for o in (o for o in others if (o["name"], o["status"]) == tag):
                win = _days.spans(o, e["date"], model, bnds)
                line = _sched.shared_line(model, s, label, e["date"], e["start"], e["end"], win)   # exact spans, class by class
                if line and line not in shares:
                    shares.append(line)
            rooms = []
            holds = [(taken, e["start"], e["end"])]
            if _prog.is_programme(s):   # each row holds its rooms over its own time
                holds = []
                for r in _prog.rows_on(s, e["date"]):
                    held = set()
                    for x in _prog.row_rooms(r, s, model):
                        held.update(_seat._related(x, parts))
                    holds.append((held, _days.minutes(r["from"]), _days.minutes(r["to"])))
            for b in (b for b in elsewhere if (b["name"], b["status"]) == tag and b["date"] == e["date"] and b["room"]):
                if any(b["start"] < z and b["end"] > a and b["room"] in held for held, a, z in holds) and b["room"] not in rooms:
                    rooms.append(b["room"])
            uses += ["%s uses %s on %s too." % (label, r, _days.nice(e["date"])) for r in rooms]
    return shares + uses


def clashes(pub, cal, s, elsewhere, others) -> list:
    if _prog.is_programme(s):
        return (people_lines(pub, cal, s, elsewhere) + leader_lines(pub, cal, s, elsewhere) + _prog.inside_clashes(s, pub["model"], cal)
                + other_lines(pub, cal, s, elsewhere, others))
    return people_lines(pub, cal, s, elsewhere) + other_lines(pub, cal, s, elsewhere, others)


def send_errors(pub, cal, s, elsewhere, others) -> list:
    """what stops an event from being sent, in order (the name and the classes are checked on every save)"""
    out = []
    if not on_dates(pub, cal, s):
        out.append("Pick at least one school day for the event.")
    going = s.get("going") or []
    if not going:
        out.append("Add at least one person to the programme team." if _prog.is_programme(s) else "Add at least one person going with the classes.")
    doing = set(going)
    if _prog.is_programme(s):   # the team or any row leader
        for date in _prog.dates_with_rows(s):
            doing.update(_prog.busy_spans(s, date, pub["model"]))
            doing.update(n for r in _prog.rows_on(s, date) for n in r.get("leaders") or [])
    if any(d.get("who") not in doing for d in s.get("duties") or []):
        out.append("Pick a person going for every duty.")
    if _prog.is_programme(s):   # rows on a date that the calendar no longer has as a school day do nothing: they are taken off first
        out += _prog.vanished(s, pub["model"], [p["name"] for p in _people(pub)], cal)
        out += ["%s: not a school day now. Take its activities off on the Programme tab." % _days.nice(d) for d in _prog.off_dates(s, cal, pub["model"])]
    found = clashes(pub, cal, s, elsewhere, others)
    if found:
        out.append("Fix the clashes first: %s" % found[0])
    return out


def who_free(pub, cal, s, elsewhere, away=None, dates=()) -> dict:
    """everyone relief knows who is not going and is free for the whole event: freed (a lesson of theirs stops then) or free, or period (free, with a teacher-only period then: a mark).
    A programme event with away and dates: free over each busy span the person away has in the programme on those dates (a stand-in
    already chosen ignored), and not in the programme (team or any leader) on those dates"""
    model = pub["model"]
    if _prog.is_programme(s) and away and dates:
        skip, checks = {away}, []
        bare = dict(s, stand_ins={})
        for date in dates:
            skip.update(_prog.busy_spans(s, date, model))
            spans = _prog.busy_spans(bare, date, model).get(away, [])
            if spans:
                view = _days.day_view(pub, cal, s, date)
                checks += [(view, a, b) for a, b, _w in spans]
    else:
        skip = set(s.get("going") or [])
        checks = [(view, e["start"], e["end"]) for e, view in _views(pub, cal, s)]
    freed, free, period = [], [], []
    for p in sorted(_people(pub), key=lambda p: p["name"]):
        name = p["name"]
        if name in skip:
            continue
        stops, ok, marks = [], True, []
        for view, a, b in checks:
            why, _ = _inv._free(name, view, a, b, [], FREE, elsewhere=elsewhere)
            if why or _spans(view, name, a, b):
                ok = False
                break
            mark = _inv.marked(name, view, a, b)
            if mark and mark not in marks:
                marks.append(mark)
            for l in view["lessons"]:
                if name in l["teachers"] and any(sp[0] < b and sp[1] > a for sp in l["stopped"]):
                    stops += [c for c in l["classes"] if c not in stops]
        if not ok:
            continue
        if marks:
            period.append(dict(name=name, reason="; ".join(marks)))
        elif stops:
            freed.append(dict(name=name, reason="freed: lessons with %s stop" % ", ".join(stops)))
        else:
            free.append(dict(name=name, reason="free then"))
    return dict(freed=freed, free=free, period=period)


def _what(pub, cal, s) -> dict:
    model = pub["model"]
    dts = on_dates(pub, cal, s)
    inside = {c for e in dts for c in e["classes"]}
    entry = lambda date: (s.get("days") or {}).get(date) or {}
    venues = [dict(room=v, dates=len(dts), start=_days.hhmm(min(e["start"] for e in dts)), end=_days.hhmm(max(e["end"] for e in dts)))
              for v in sorted(s.get("venues") or []) if dts and not _prog.is_programme(s)]
    if _prog.is_programme(s):   # each room the rows hold, over the rows that hold it
        held = {}
        for e in dts:
            for r in _prog.rows_on(s, e["date"]):
                for x in _prog.row_rooms(r, s, model):
                    h = held.setdefault(x, dict(dates=set(), start=_days.minutes(r["from"]), end=_days.minutes(r["to"])))
                    h["dates"].add(e["date"])
                    h["start"], h["end"] = min(h["start"], _days.minutes(r["from"])), max(h["end"], _days.minutes(r["to"]))
        venues = [dict(room=x, dates=len(h["dates"]), start=_days.hhmm(h["start"]), end=_days.hhmm(h["end"])) for x, h in sorted(held.items())]
    ll = lesson_lists(pub, cal, s)
    return dict(kind="event", classes=[c["name"] for c in model.get("classes") or [] if c["name"] in inside],
                levels=_days.levels_of(s, model), start=s.get("start"), end=s.get("end"),
                days=[dict(date=e["date"], whole=bool(entry(e["date"]).get("whole", True)) and not _prog.is_programme(s),
                           window=[_days.hhmm(e["start"]), _days.hhmm(e["end"])]) for e in dts],
                where=_sched.place(s, cal, model), in_charge=s.get("in_charge"), stopped=len(ll["none"]), going=len(s.get("going") or []),
                backups=len(ll["backup"]), venues=venues, flagged=len(flags(pub, cal, s)),
                **(dict(programme=True) if _prog.is_programme(s) else {}))


def review(pub, cal, sched, elsewhere, others) -> dict:
    """what the timetable committee sees before approving an event: the copy reviewed (the approved one when approved, else
    the working copy), a summary, three checks, the change list and the replacements done without a new approval"""
    ap = _approval.as_schedule(sched) if sched.get("status") == "approved" else None
    s = ap or sched
    lines = lambda found, ok: found or [ok]
    going, vs, oth = people_lines(pub, cal, s, elsewhere), flags(pub, cal, s), other_lines(pub, cal, s, elsewhere, others)
    if _prog.is_programme(s):
        going += (leader_lines(pub, cal, s, elsewhere) + _prog.inside_clashes(s, pub["model"], cal)
                  + _prog.vanished(s, pub["model"], [p["name"] for p in _people(pub)], cal))
    checks = [dict(key="going", ok=not going, lines=lines(going, "Everyone going is free then.")),
              dict(key="venues", ok=not vs, lines=lines(vs, "No running lesson uses the venues taken.")),
              dict(key="others", ok=not oth, lines=lines(oth, "No clash with other schedules."))]
    return dict(copy="approved" if ap else "working", what=_what(pub, cal, s), checks=checks,
                changes=_approval.changes(sched, pub["model"]) if sched.get("status") == "changes" else [],
                done_without=_approval.done_without(sched))
