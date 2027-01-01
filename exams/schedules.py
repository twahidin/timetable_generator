"""Exam and test schedules: make, check, save, list. One JSON file each under DATA/exams/schedules."""
import datetime, os, secrets, threading
from zoneinfo import ZoneInfo

import store
from accounts import people as _accounts
from exams import approval as _approval
from exams import days as _days
from exams import papers as _papers
from exams import programme as _programme
from exams import wishes as _wishes

DIR = os.path.join(store.DATA, "exams", "schedules")
_LOCK = threading.RLock()   # one process (gunicorn: one worker, threads): held by a route from loading a schedule to saving it
WRONG = "Check the exam and try again."
EVENT_WRONG = "Check the event and try again."
NO_CALENDAR = "Set the school calendar in Relief settings first: exams need it to know which timetable day a date is."


def editing():
    """the lock a route holds from loading a schedule to saving it (and the delete), so two saves at once never undo each
    other: an approve during a Make is not lost when the Make saves the copy it loaded before"""
    return _LOCK


def _path(id):
    id = str(id)
    if not id.isalnum(): raise ValueError(WRONG)
    return os.path.join(DIR, f"{id}.json")


def _now():
    """the school's date and time, for the stamps (made, saved, sent, approved, replaced), which pages show as they are: the
    live server runs on UTC, 8 hours behind. No offset, as every stamp saved before"""
    return datetime.datetime.now(ZoneInfo(os.environ.get("SCHOOL_TZ") or "Asia/Singapore")).replace(tzinfo=None).isoformat(timespec="seconds")


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _texts(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


KINDS = ("exam", "test")
MOST_STARTS = 6
EVENT = "event"
GOING_BY = ("form teachers", "teachers then", "department", "people")
SUPERVISION = ("invigilators", "lesson")
WHO = ("level", "groups", "students")
SEATING = dict(order=("class", "name"), shared=("levels", "papers", "blocks"), spacing=("every", "gap"), home_rooms=(True, False))


def _time_or_none(v, sentence):
    """a stored time: None, or 24-hour HH:MM"""
    if v in (None, ""):
        return None
    try:
        return _days.hhmm(_days.minutes(v))
    except ValueError:
        raise ValueError(sentence)


def _read_all():
    """-> (every saved schedule, whether a file there could not be read as one)"""
    out, bad = [], False
    if os.path.isdir(DIR):
        for f in os.listdir(DIR):
            if f.endswith(".json"):
                path = os.path.join(DIR, f)
                s = store.read_json(path, None)
                if isinstance(s, dict) and s.get("id"): out.append(s)
                elif os.path.exists(path): bad = True          # (one deleted since it was listed is simply gone)
    return out, bad


def _all():
    return _read_all()[0]


def new(kind, name, levels, start, end, by, pub=None) -> dict:
    pub = pub if pub is not None else store.published()
    students = {s["id"] for s in ((pub or {}).get("model") or {}).get("students") or []}
    access = []
    mine = [s for s in _all() if s.get("access")]
    if mine:
        latest = max(mine, key=lambda s: s.get("created_at") or "")
        access = [dict(a) for a in latest["access"] if isinstance(a, dict) and a.get("student") in students]
    test = kind == "test"
    return dict(id=secrets.token_hex(4), kind=kind, name=name, levels=list(levels), classes=[], start=start, end=end, days={},
                times=dict(report="07:30", min_break=20, max_papers=2), papers=[], access=access,
                seating=dict(order="class", shared="levels", spacing="every", home_rooms=True),
                supervision="lesson" if test else "invigilators", scripts="", pins=dict(rooms={}, duties={}), use_anyway=[], made=None,
                status="draft", log=[], approved=None, note="", created_at=_now(), created_by=by, saved_at=None, saved_by=None)


def new_event(name, levels, classes, start, end, by, in_charge, runs="block", programme=None, stand_ins=None) -> dict:
    """a new event: a schedule of kind "event" (no papers, seats or duties of its own); reads no file"""
    return dict(id=secrets.token_hex(4), kind=EVENT, name=name, levels=list(levels), classes=list(classes), start=start, end=end,
                days={}, in_charge=in_charge, where="", venues=[], going=[], going_by="people", duties=[], runs=runs, programme=dict(programme or {}), stand_ins=dict(stand_ins or {}), made=None,
                status="draft", log=[], approved=None, note="", created_at=_now(), created_by=by, saved_at=None, saved_by=None)


def place(s, cal=None, model=None) -> str:
    """where an event is: the words typed, else its venues, else nothing; a programme says how many activities over how many days
    (with cal and model, the school days only)"""
    if _programme.is_programme(s):
        days = _programme.dates_with_rows(s, cal, model)
        n = sum(len(_programme.rows_on(s, d)) for d in days)
        return "Programme: %s over %s" % ("1 activity" if n == 1 else "%d activities" % n, "1 day" if len(days) == 1 else "%d days" % len(days))
    return str(s.get("where") or "").strip() or ", ".join(s.get("venues") or [])


def _named(s, noun):
    """the name must not be empty"""
    if not s["name"].strip(): raise ValueError("Give the %s a name." % noun)


def _lists_and_pick(s):
    if not _texts(s["levels"]) or not _texts(s["classes"]): raise ValueError(WRONG)
    if not s["levels"] and not s["classes"]: raise ValueError("Pick at least one level or class.")


def _when(s, model, noun):
    """the dates, the days and the levels and classes against the published timetable: shared by exams and events"""
    try:
        a, b = datetime.date.fromisoformat(s["start"]), datetime.date.fromisoformat(s["end"])
    except ValueError: raise ValueError(WRONG)
    if b < a: raise ValueError("Check the dates: the last day is before the first.")
    if (b - a).days + 1 > 31: raise ValueError("An %s can cover at most 31 days." % noun)
    bnds = _days.bounds(model)
    starts, ends = {x for x, _ in bnds}, {y for _, y in bnds}
    for date, e in s["days"].items():
        if not isinstance(e, dict): raise ValueError(WRONG)
        try: datetime.date.fromisoformat(date)
        except (TypeError, ValueError): raise ValueError(WRONG)
        if e.get("levels") is not None and not _texts(e["levels"]): raise ValueError(WRONG)
        if not isinstance(e.get("whole", True), bool): raise ValueError(WRONG)
        if e.get("whole", True):
            for k in ("from", "to"):   # not used on a whole day; kept only as a 24-hour time
                try: e[k] = _days.hhmm(_days.minutes(e[k])) if e.get(k) not in (None, "") else None
                except ValueError: e[k] = None
            continue
        try: f, t = _days.minutes(e.get("from")), _days.minutes(e.get("to"))
        except ValueError: raise ValueError(WRONG)
        if f not in starts: raise ValueError(f"{_days.hhmm(f)} is not the start of a period.")
        if t not in ends: raise ValueError(f"{_days.hhmm(t)} is not the end of a period.")
        if t <= f: raise ValueError(f"On {date} the end is before the start.")
        e["from"], e["to"] = _days.hhmm(f), _days.hhmm(t)   # one format everywhere: 24-hour HH:MM
    levels = set(model.get("levels") or [])
    for lv in s["levels"] + [x for e in s["days"].values() for x in (e.get("levels") or [])]:
        if lv not in levels: raise ValueError(f"{lv} is not a level of the published timetable.")
    classes = {c["name"] for c in model.get("classes") or []}
    for c in s["classes"]:
        if c not in classes: raise ValueError(f"{c} is not a class of the published timetable.")


def _check_event(s, pub):
    """an event's check: the exam sentence for a malformed request is worded for an event"""
    try: _check_event_body(s, pub)
    except ValueError as e:
        if str(e) == WRONG: raise ValueError(EVENT_WRONG) from None
        raise


def _check_event_body(s, pub):
    model = ((pub or {}).get("model") or {})
    for k, d in (("runs", "block"), ("programme", {}), ("stand_ins", {})):   # an old event, or a page save copying None: a block
        if s.get(k) is None: s[k] = d
    for k, typ in (("name", str), ("levels", list), ("classes", list), ("days", dict), ("start", str), ("end", str),
                   ("in_charge", str), ("where", str), ("venues", list), ("going", list), ("duties", list),
                   ("runs", str), ("programme", dict), ("stand_ins", dict)):
        if not isinstance(s.get(k), typ): raise ValueError(WRONG)
    if not s["name"].strip(): raise ValueError("Give the event a name.")
    if s.get("going_by") not in GOING_BY: raise ValueError(WRONG)
    _lists_and_pick(s)
    if not _texts(s["venues"]) or not _texts(s["going"]): raise ValueError(WRONG)
    for d in s["duties"]:
        if not isinstance(d, dict): raise ValueError(WRONG)
        for k in ("duty", "who", "time"):
            if d.get(k) is None: d[k] = ""
            if not isinstance(d[k], str): raise ValueError(WRONG)
        if len(d["duty"]) > 120 or len(d["time"]) > 60: raise ValueError("A duty can be at most 120 characters and its time at most 60.")
    if len(s["where"]) > 120: raise ValueError("Where can be at most 120 characters.")
    _when(s, model, "event")
    rooms = {r["name"] for r in model.get("rooms") or []}
    for v in s["venues"]:
        if v not in rooms: raise ValueError(f"{v} is not a room of the published timetable.")
    known = {p["name"] for p in _accounts.listing(pub)}   # the published teachers and the staff added in the accounts
    for n in s["going"]:
        if n not in known: raise ValueError(f"{n} is not on the published timetable or the staff list.")
    s["going"] = list(dict.fromkeys(s["going"]))
    _programme.check(s, model, known)
    # an event holds no exam items: whatever came with it is emptied, so a forged copy puts none on the main site
    s.update(made=None, papers=[], access=[], times={}, seating={}, supervision="", scripts="", pins=dict(rooms={}, duties={}), use_anyway=[])


def _check(s, pub):
    if not isinstance(s, dict): raise ValueError(WRONG)
    if s.get("kind") == EVENT: return _check_event(s, pub)
    model = ((pub or {}).get("model") or {})
    for k, typ in (("name", str), ("levels", list), ("classes", list), ("days", dict), ("papers", list), ("access", list),
                   ("start", str), ("end", str)):
        if not isinstance(s.get(k), typ): raise ValueError(WRONG)
    if not isinstance(s.get("scripts", ""), str): raise ValueError(WRONG)
    _named(s, "exam")
    if s.get("kind") not in KINDS or s.get("supervision") not in SUPERVISION: raise ValueError(WRONG)
    _lists_and_pick(s)
    seating = s.get("seating")
    if not isinstance(seating, dict): raise ValueError(WRONG)
    for k, allowed in SEATING.items():
        v = seating.get(k)
        if (k == "home_rooms" and not isinstance(v, bool)) or v not in allowed: raise ValueError(WRONG)
    times = s.get("times")
    if not isinstance(times, dict): raise ValueError(WRONG)
    times["report"] = _time_or_none(times.get("report"), "Give the report time as a time such as 07:30.")
    for k, lo, sentence in (("min_break", 0, "Give a whole number of minutes between two papers."),
                            ("max_papers", 1, "Give a whole number for the most papers a day.")):
        if not _int(times.get(k)): raise ValueError(WRONG)
        if times[k] < lo: raise ValueError(sentence)
    _starts(times)
    _when(s, model, "exam")
    ids = set()
    for p in s["papers"]:
        if not isinstance(p, dict): raise ValueError(WRONG)
        for k in ("paper", "together"):   # an empty paper name or "sits with" may come as null
            if p.get(k) is None: p[k] = ""
        if not (isinstance(p.get("id"), str) and p["id"] and p["id"] not in ids): raise ValueError(WRONG)
        ids.add(p["id"])
        if not _int(p.get("minutes")) or p["minutes"] < 1: raise ValueError(f"Give {_papers.label(p)} a length in minutes.")
        if not all(isinstance(p.get(k), str) for k in ("level", "subject", "paper", "together")): raise ValueError(WRONG)
        if p.get("who") not in WHO or not _texts(p.get("students")): raise ValueError(WRONG)
        if p.get("date") in (None, ""): p["date"] = None
        else:
            try: datetime.date.fromisoformat(p["date"])
            except (TypeError, ValueError): raise ValueError(WRONG)
        p["start"] = _time_or_none(p.get("start"), f"Give {_papers.label(p)} a start time such as 08:00.")
    if "suggested" in s and not (isinstance(s["suggested"], list) and all(isinstance(i, str) for i in s["suggested"])):
        raise ValueError(WRONG)
    _planned(s)
    students = {x["id"] for x in model.get("students") or []}
    for x in s["access"]:
        if not isinstance(x, dict): raise ValueError(WRONG)
        ex = x.get("extra")
        if not isinstance(ex, (int, float)) or isinstance(ex, bool) or not 0 <= ex <= 100:
            raise ValueError(f"Extra time for {x.get('student')} must be 0 to 100 percent.")
        if x.get("student") not in students: raise ValueError(f"{x.get('student')} is not on the published timetable.")


def _starts(times):
    """edit in place: the usual start times as sorted HH:MM, each once; an exam without them stays without"""
    if times.get("starts") is None:
        times.pop("starts", None)
        return
    if not isinstance(times["starts"], list): raise ValueError(WRONG)
    sentence = "Give a time such as 08:00."
    out = {_time_or_none(t, sentence) for t in times["starts"] if isinstance(t, str)}
    if None in out or any(not isinstance(t, str) for t in times["starts"]): raise ValueError(sentence)
    if len(out) > MOST_STARTS: raise ValueError(f"Set at most {MOST_STARTS} usual start times.")
    times["starts"] = sorted(out)


def _planned(s):
    """edit in place: what the exam planner keeps, each only when it is there: wishes, given ({paper id: the date or the start
    the person fixed on a paper whose other part a draft chose}), rough ({paper id: the date, the start or both that a document
    gave a paper whose time may move}) and drafted (what the last draft left, as a hash)"""
    for k in ("wishes", "given", "rough", "drafted"):
        if s.get(k) is None: s.pop(k, None)
    if "wishes" in s:
        if not isinstance(s["wishes"], list): raise ValueError(WRONG)
        if len(s["wishes"]) > _wishes.MOST: raise ValueError(f"An exam can hold at most {_wishes.MOST} wishes.")
        s["wishes"] = [_wishes.shape(w) for w in s["wishes"]]
        if len({w["id"] for w in s["wishes"]}) < len(s["wishes"]): raise ValueError(WRONG)
    for k in ("given", "rough"):
        if k not in s: continue
        if not isinstance(s[k], dict): raise ValueError(WRONG)
        for i, g in s[k].items():
            if not isinstance(g, dict): raise ValueError(WRONG)
            date, start = g.get("date"), _time_or_none(g.get("start"), WRONG)
            if not (date or start) or (k == "given" and date and start): raise ValueError(WRONG)
            if date:
                try: datetime.date.fromisoformat(date)
                except (TypeError, ValueError): raise ValueError(WRONG)
            s[k][i] = dict(date=date or None, start=start)
    if "drafted" in s and not (isinstance(s["drafted"], str) and len(s["drafted"]) <= 64): raise ValueError(WRONG)


def clean_suggested(sched) -> None:
    """edit in place: suggested is the distinct ids of papers that exist, in order. A missing or non-list value becomes [].
    given, when there is one, keeps only papers still suggested: a paper the person moved, agreed or took out is theirs. rough
    keeps those and the papers with no time yet"""
    have = {p.get("id") for p in sched.get("papers") or [] if isinstance(p, dict)}
    out = []
    for i in sched.get("suggested") if isinstance(sched.get("suggested"), list) else []:
        if i in have and i not in out: out.append(i)
    sched["suggested"] = out
    if isinstance(sched.get("given"), dict): sched["given"] = {i: g for i, g in sched["given"].items() if i in out}
    if isinstance(sched.get("rough"), dict):
        open_ = {p.get("id") for p in sched.get("papers") or [] if isinstance(p, dict) and not (p.get("date") and p.get("start"))}
        sched["rough"] = {i: g for i, g in sched["rough"].items() if i in out or i in open_}
        if not sched["rough"]: sched.pop("rough")


def rev_of(s) -> int:
    """the revision a stored schedule is at: 0 when it has none (saved before revisions) or is not there"""
    r = (s or {}).get("rev")
    return r if isinstance(r, int) and not isinstance(r, bool) else 0


def save(sched, pub, cal, by, check=True) -> dict:
    """check the schedule against the published timetable and write it at once. check=False: an approval action (approve,
    send back, withdraw, someone is away), which changes none of what the timetable is checked for, so a schedule
    approved before a new publish can still be withdrawn"""
    if check:
        _check(sched, pub)
        if sched.get("kind") != EVENT: clean_suggested(sched)
    out = dict(sched, saved_at=_now(), saved_by=by)
    with _LOCK:
        out["rev"] = rev_of(load(out["id"])) + 1   # every save raises it: a page started from an older copy can be told
        os.makedirs(DIR, exist_ok=True)
        store.write_json(_path(out["id"]), out)
    return out


def load(id):
    try: s = store.read_json(_path(id), None)
    except ValueError: return None
    return s if isinstance(s, dict) else None


def all_saved() -> list:
    """every saved schedule, as stored"""
    return _all()


def listing(today, published_at=None, kinds=None, in_charge=None, cal=None, model=None) -> list:
    """one row per schedule, newest first; today (the caller's: app._exams_today) gives the label's 'Ended', published_at
    the 'retimed' flag (or a function of the schedule that gives its own stamp); kinds keeps only those kinds, in_charge only the events whose teacher in charge that is. An event
    row adds in_charge, where (a programme's days counted on the school days of cal when given), classes and n_going, and is
    'retimed' only when it is a programme (a one-block event has no times of its own)"""
    rows = []
    for s in _all():
        if kinds is not None and s.get("kind") not in kinds:
            continue
        if in_charge is not None and (s.get("kind") != EVENT or s.get("in_charge") != in_charge):
            continue
        st = s.get("status") or "draft"
        ap = s.get("approved")
        read = ap if st in ("approved", "changes") and ap else s
        event = s.get("kind") == EVENT
        more = dict(in_charge=s.get("in_charge"), where=place(s, cal, model), classes=list(s.get("classes") or []), n_going=len(s.get("going") or [])) if event else {}
        rows.append(dict(more, id=s["id"], kind=s.get("kind"), name=s.get("name"), levels=s.get("levels"), start=s.get("start"), end=s.get("end"),
                         papers=len(s.get("papers") or []), status=s.get("status"), saved_at=s.get("saved_at"), label=_approval.label(s, today),
                         note=s.get("note") or "", sent_by=s.get("sent_by"), sent_at=s.get("sent_at"), approved_at=s.get("approved_at"),
                         on_site=[ap["start"], ap["end"]] if ap else None,
                         retimed=(not event or _programme.is_programme(read)) and st in ("waiting", "approved", "changes") and _approval.retimed(read, published_at(s) if callable(published_at) else published_at), _c=s.get("created_at") or ""))
    rows.sort(key=lambda r: r["saved_at"] or r["_c"], reverse=True)
    for r in rows: r.pop("_c")
    return rows


def delete(id):
    with _LOCK:
        try: os.remove(_path(id))
        except (FileNotFoundError, ValueError): pass


def on_site() -> list:
    """the approved copy (as a schedule) of every schedule that has one"""
    return read_on_site()[0]


def read_on_site():
    """-> (on_site's, whether a schedule's file could not be read)"""
    rows, bad = _read_all()
    return [a for a in (_approval.as_schedule(s) for s in rows) if a], bad


def copies(id) -> list:
    """for every other stored schedule, the copy the main site shows or may soon show: waiting: the working copy; approved:
    the approved copy; changes waiting: both (the approved first); draft and withdrawn: none. Each has status "waiting" or
    "approved"."""
    out = []
    for s in _all():
        if s["id"] == id:
            continue
        st = s.get("status") or "draft"
        if st == "waiting":
            out.append(dict(s, status="waiting"))
        elif st in ("approved", "changes") and s.get("approved"):
            out.append(dict(_approval.as_schedule(s), status="approved"))
            if st == "changes":
                out.append(dict(s, status="waiting"))
    return out


def event_busy(copy, model) -> list:
    """what an event holds on each date from its start to its end with classes on: the people going (one busy, with the
    classes), then each venue. Nothing when the timetable has no periods."""
    bnds = _days.bounds(model) if model else []
    if not bnds:
        return []
    from exams import programme
    if programme.is_programme(copy):   # no calendar here: rows on a date that is no longer a school day stay busy (see programme.busies)
        return programme.busies(copy, model)
    out = []
    d, last = _days._date(copy["start"]), _days._date(copy["end"])
    while d <= last:
        iso = d.isoformat()
        win = _days.spans(copy, iso, model, bnds)
        d += datetime.timedelta(days=1)
        if not win:
            continue
        # one-block events: every class shares one window; programme events get their own busies (Task 4: programme.busies)
        a, b = min(sp[0][0] for sp in win.values()), max(sp[-1][1] for sp in win.values())
        base = dict(id=copy["id"], name=copy.get("name"), status=copy["status"], date=iso, start=a, end=b, kind=EVENT)
        if copy.get("going"):
            out.append(dict(base, room="", names=list(copy["going"]), classes=list(win)))
        for v in copy.get("venues") or []:
            out.append(dict(base, room=v, names=[], classes=[]))
    return out


def _duty_busy(copy):
    return [dict(id=copy["id"], name=copy.get("name"), status=copy["status"], date=d["date"], start=d["start"], end=d["end"],
                 room=d["room"], names=list(d.get("names") or [])) for d in (copy.get("made") or {}).get("duties") or []]


def busies(copies, model) -> list:
    """the busy list of some copies: an exam gives one per made duty, an event what event_busy gives. A waiting copy leaves
    out the busies equal (date, start, end, room, names) to one of the approved copy of the same schedule."""
    key = lambda b: (b["date"], b["start"], b["end"], b["room"], tuple(b["names"]), tuple(b.get("classes") or []))
    mine = [(c, event_busy(c, model) if c.get("kind") == EVENT else _duty_busy(c)) for c in copies]
    held = {c["id"]: {key(b) for b in bs} for c, bs in mine if c["status"] == "approved"}
    return [b for c, bs in mine for b in bs if not (c["status"] == "waiting" and key(b) in held.get(c["id"], ()))]


def elsewhere(id, model=None, own=None) -> list:
    """what the other schedules hold (see busies), and relief (relief_busy); own: the copy of schedule id being worked on
    (the working copy, or the approved one when someone is replaced on it; None: the saved working copy); model None: the
    published timetable's"""
    if model is None:
        pub = store.published()
        model = pub["model"] if pub else None
    return busies(copies(id), model) + relief_busy(model, id, own)


def relief_busy(model, id=None, own=None) -> list:
    """relief's own busies (people away, people approved to cover relief) on the published timetable, less the covers of
    lessons that the copy own of schedule id (None: its saved working copy) or another approved schedule stops; the schedules
    are read only when someone is approved to cover. Imported here because exams.relief_links imports this module"""
    if not model:
        return []
    from exams import relief_links
    from relief import absences

    def scheds():
        mine = own if own is not None else (load(id) if id else None)
        return [s for s in on_site() if s.get("id") != id] + ([mine] if mine else [])
    return relief_links.relief_busies(model, absences.all_records(), scheds)


def shared_line(model, s, tag, date, start, end, classes) -> str:
    """"{other} ({status}) has {classes} on {date} too.": the classes of s, among the other's classes, whose window on that
    date overlaps start..end; "" when none. The one sentence behind the exam review and the event clashes."""
    bnds = _days.bounds(model)
    win = _days.spans(s, date, model, bnds)
    if isinstance(classes, dict):   # the other's spans per class: compared exactly with ours, start and end unused
        both = [c for c in win if c in classes and any(a < z2 and z > a2 for a, z in win[c] for a2, z2 in classes[c])]
    else:
        both = [c for c in win if c in classes and any(a < end and z > start for a, z in win[c])]
    return "%s has %s on %s too." % (tag, ", ".join(both), _days.nice(date)) if both else ""
