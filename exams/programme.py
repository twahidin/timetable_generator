"""The programme of an event: the day-by-day rows (time, activity, who it is for, where, who leads), their checks, and what is
worked out from them (each class's spans, the programme hours, the team and a row's leaders on a date). Pure: reads no files.

Times are whole minutes after midnight in the answers; rows store 24-hour "HH:MM". Period times come only from days.bounds."""
import datetime
import secrets

from exams import days as _days

RUNS = ("block", "programme")
LOW, HIGH = 6 * 60, 20 * 60
MAX_ROWS, MAX_TEXT = 40, 80


def is_programme(s) -> bool:
    return s.get("runs") == "programme"


def _wrong():
    from exams import schedules   # function-level: schedules imports this module
    return ValueError(schedules.EVENT_WRONG)


def _texts(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _bool(v):
    return isinstance(v, bool)


def _event_classes(s, model):
    """the classes of the event (its chosen classes, else the classes of its levels), in the model's order"""
    levels, chosen = _days.levels_of(s, model), s.get("classes") or []
    return [c for c in model.get("classes") or [] if c["level"] in levels and (not chosen or c["name"] in chosen)]


def _row_shape(r):
    """a row's keys, defaulted and typed; the times written HH:MM. Anything malformed is refused"""
    if not isinstance(r, dict):
        raise _wrong()
    for k, d in (("place", ""), ("rooms", []), ("own_rooms", False), ("leaders", []), ("form_teachers", False)):
        if r.get(k) is None:
            r[k] = d
    if r.get("what") is None:
        r["what"] = ""
    if not r.get("id"):
        r["id"] = secrets.token_hex(3)
    if not (isinstance(r["id"], str) and isinstance(r["what"], str) and isinstance(r["place"], str) and _texts(r["rooms"])
            and _texts(r["leaders"]) and _bool(r["own_rooms"]) and _bool(r["form_teachers"])):
        raise _wrong()
    for k in ("from", "to"):
        try:
            r[k] = _days.hhmm(_days.minutes(r.get(k)))
        except ValueError:
            raise _wrong()
    f = r.get("for")
    if not isinstance(f, dict) or len(f) != 1:
        raise _wrong()
    if f.get("all") is True:
        r["for"] = {"all": True}
    elif "levels" in f or "classes" in f:
        k = "levels" if "levels" in f else "classes"
        if not (_texts(f[k]) and f[k]):
            raise _wrong()
        r["for"] = {k: list(dict.fromkeys(f[k]))}
    else:
        raise _wrong()
    r["rooms"] = list(dict.fromkeys(r["rooms"]))
    r["leaders"] = list(dict.fromkeys(r["leaders"]))
    return r


def check(s, model, known) -> None:
    """check and normalise runs, programme and stand_ins of an event (the three keys are there: the caller defaulted them).
    The rows are sorted by (from, what) and given the keys they lack. While the event runs as a block the rows are kept and
    only their shape is checked"""
    if s["runs"] not in RUNS or not isinstance(s["programme"], dict) or not isinstance(s["stand_ins"], dict):
        raise _wrong()
    for date, by in s["stand_ins"].items():
        if not (isinstance(date, str) and isinstance(by, dict) and all(isinstance(a, str) and isinstance(b, str) for a, b in by.items())):
            raise _wrong()
    live = is_programme(s)
    classes = {c["name"] for c in _event_classes(s, model)}
    levels = set(_days.levels_of(s, model)) if not s.get("levels") else set(s["levels"])
    rooms = {r["name"] for r in model.get("rooms") or []}
    ids = set()
    out = {}
    for date, rows in s["programme"].items():
        if not isinstance(date, str) or not isinstance(rows, list):
            raise _wrong()
        try:
            datetime.date.fromisoformat(date)
        except ValueError:
            raise _wrong()
        rows = [_row_shape(r) for r in rows]
        for r in rows:
            if r["id"] in ids:
                raise _wrong()
            ids.add(r["id"])
        if live:
            if not s["start"] <= date <= s["end"]:
                raise ValueError("%s is not a date of the event." % _days.nice(date))
            if len(rows) > MAX_ROWS:
                raise ValueError("A day can have at most %d activities." % MAX_ROWS)
            for r in rows:
                if not r["what"].strip():
                    raise ValueError("Give each activity a name.")
                if len(r["what"]) > MAX_TEXT:
                    raise ValueError("An activity name can be at most %d characters." % MAX_TEXT)
                if len(r["place"]) > MAX_TEXT:
                    raise ValueError("Where can be at most %d characters." % MAX_TEXT)
                a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
                if not (LOW <= a <= HIGH and LOW <= b <= HIGH):
                    raise ValueError("Programme times are between 06:00 and 20:00.")
                if b <= a:
                    raise ValueError("On %s, %s ends before it starts." % (_days.nice(date), r["what"]))
                f = r["for"]
                for lv in f.get("levels") or []:
                    if lv not in levels:
                        raise ValueError("%s is not in this event." % lv)
                for c in f.get("classes") or []:
                    if c not in classes:
                        raise ValueError("%s is not in this event." % c)
                for x in r["rooms"]:
                    if x not in rooms:
                        raise ValueError("%s is not a room of the published timetable." % x)
                for n in r["leaders"]:
                    if n not in known:
                        raise ValueError("%s is not on the published timetable or the staff list." % n)
        rows.sort(key=lambda r: (_days.minutes(r["from"]), r["what"]))
        if rows:
            out[date] = rows
    s["programme"] = out


def rows_on(s, date) -> list:
    return list((s.get("programme") or {}).get(date) or [])


def row_classes(row, s, model) -> list:
    """the classes a row is for, in the model's class order"""
    f = row.get("for") or {}
    mine = _event_classes(s, model)
    if f.get("all"):
        return [c["name"] for c in mine]
    return [c["name"] for c in mine if c["level"] in (f.get("levels") or []) or c["name"] in (f.get("classes") or [])]


def _merge(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _by_class(s, date, model, widen=None):
    out = {}
    if not (s["start"] <= date <= s["end"]):
        return out
    for r in rows_on(s, date):
        a, b = _days.minutes(r["from"]), _days.minutes(r["to"])
        if widen is not None:
            a, b = widen(a, b)
        for c in row_classes(r, s, model):
            out.setdefault(c, []).append((a, b))
    order = [c["name"] for c in model["classes"]]
    return {c: _merge(out[c]) for c in order if c in out}


def class_spans(s, date, model) -> dict:
    """{class: [(start, end), ...]}: each class's exact spans on a date, sorted, overlapping or touching ones merged"""
    return _by_class(s, date, model)


def stop_spans(s, date, model, bnds) -> dict:
    """where lessons stop: the same, each row widened to the period edges (a start inside a period moves to its start, an end
    inside one to its end; a time outside every period stays), then merged"""
    def edge(a, b):
        for p, q in bnds:
            if p <= a < q:
                a = p
                break
        for p, q in bnds:
            if p < b <= q:
                b = q
                break
        return a, b
    return _by_class(s, date, model, edge)


def hours(s, date):
    """(first start, last end) of the day's rows, or None when it has none"""
    rows = rows_on(s, date)
    if not rows:
        return None
    return min(_days.minutes(r["from"]) for r in rows), max(_days.minutes(r["to"]) for r in rows)


def _stand(s, date, names):
    by = (s.get("stand_ins") or {}).get(date) or {}
    return list(dict.fromkeys(by.get(n, n) for n in names))


def team_on(s, date) -> list:
    """the programme team on a date: going, a stand-in for that date taking the place of who is away"""
    return _stand(s, date, s.get("going") or [])


def leaders_on(row, s, date, model) -> list:
    """who leads a row on a date: the names, then the row classes' form teachers when ticked, stand-ins applied, no repeats"""
    names = list(row.get("leaders") or [])
    if row.get("form_teachers"):
        homes = {c["name"]: c.get("parents") or [] for c in model.get("classes") or []}
        for c in row_classes(row, s, model):
            names += homes.get(c, [])
    return _stand(s, date, names)


def row_rooms(row, s, model) -> list:
    """the row's rooms, then the home rooms of its classes when ticked"""
    out = list(row.get("rooms") or [])
    if row.get("own_rooms"):
        homes = {c["name"]: c.get("home") for c in model.get("classes") or []}
        out += [homes[c] for c in row_classes(row, s, model) if homes.get(c)]
    return list(dict.fromkeys(out))


def row_text(row, s, model, with_what=True) -> str:
    """a row in one line: `{what} {from}–{to} for {for}[ in {place}][, led by {leaders}]`"""
    f = row.get("for") or {}
    who = "everyone" if f.get("all") else ", ".join(f.get("levels") or f.get("classes") or [])
    text = "%s–%s for %s" % (row["from"], row["to"], who)
    if with_what:
        text = "%s %s" % (row["what"], text)
    place = list(row.get("rooms") or []) + (["own classrooms"] if row.get("own_rooms") else []) + ([row["place"]] if row.get("place") else [])
    if place:
        text += " in " + ", ".join(place)
    led = list(row.get("leaders") or []) + (["the form teachers"] if row.get("form_teachers") else [])
    if led:
        text += ", led by " + ", ".join(led)
    return text
