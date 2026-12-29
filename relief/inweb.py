"""The routes of teachers' scheduled hours (relief.inschool has the rules and the record): the relief team asks a teacher, the
teacher sends their hours, the team confirms them. Registered from app.py after init(has=..., me=..., need=..., note=...), as
relief/web.py is, whose gate and refusals these use: 401 not signed in by name, 409 nothing published, 403 without the right,
400 {"error": sentence} on any other refusal.

Everything but the GET is the relief team's (relief.team), and for one's own hours once asked for them: send, ask-change, look,
form.csv and read-csv. A teacher, and management who only plan relief, reach nobody else's: another's name is a 403, and no answer
of theirs holds the list, the reliefs, the shared lessons or a count. Names travel in the body, never the address. The term is one
of the school calendar's, by its mark, not over. Every change answers with what the GET answers for its term, and writes one
History line: who, for whom and which term, never the hours or a note; then relief.tell is asked what the teacher has to hear. look,
form.csv, read-csv and report.pdf save nothing; the report (the team's) has its History line all the same."""
import datetime, io, re
from functools import wraps
from types import SimpleNamespace

from flask import Blueprint, current_app, jsonify, request, send_file

import store
from exams.days import bounds, hhmm
from relief import absences as _absences
from relief import cover as _cover
from relief import free as _free
from relief import incsv as _incsv
from relief import inpdf as _inpdf
from relief import inschool as _inschool
from relief import lessons as _lessons
from relief import settings as _settings
from relief import web as _web
from relief import words as _words
from relief.people import people as _people
from ttgen.database import _split_day

bp = Blueprint("relief_inweb", __name__)
URL = "/api/relief/school-hours"
NO_TERM = "Add the term in Relief settings first."
CHOOSE = "Choose a teacher and a term."
OWN_ONLY = "You can only ask to change your own hours."
NOT_SENT = "No hours have been sent yet."
OLD_PAGE = "Reload the page, then fill the hours in again."
OLD_REMOVE = "Reload the page, then take them off again."
NO_SUCH_DEPT = "None of those teachers is in that department."
NO_FILE = "Choose a file."
TOO_BIG = "This file is too large. The form is a small file."
BAD_FILE = "The file could not be read, so nothing was filled in."
MAX_CSV = 64 * 1024
_has = _need = _note = _school = None
_GUARDS = set()        # every right list a route here names, checked by app.py's need() in init


class NotYours(Exception):
    """refused with a 403: the sentence"""


def init(has, me, need, note=None, school=None):
    """as relief/web.py's init; who is signed in (me) is asked through that module's _gate, which has it already. school():
    the school's name as the app shows it, for the report's head"""
    global _has, _need, _note, _school
    _has, _need, _note, _school = has, need, note, school
    for names in _GUARDS: need(*names)


def need(*names):
    """the route needs one of these rights, as in relief/web.py"""
    _GUARDS.add(names)
    def deco(f):
        @wraps(f)
        def inner(*a, **k): return _need(*names)(f)(*a, **k)
        inner._need = names
        return inner
    return deco


# ---- who asks, for whom, for which term
def _route(gate, do):
    """do(c) behind the gate (relief/web.py's _gate), its refusals answered; c: pub, me, team (whether me is the relief team),
    settings and every (the calendar's terms in order, each with its mark)"""
    pub, me, err = _web._gate(*gate)
    if err: return err
    _settings.ensure_term_ids(pub)               # before a term is chosen: nothing is filed under one without a mark
    settings = _settings.load(pub)
    every = sorted((tm for tm in settings["calendar"].get("terms") or [] if tm.get("id")), key=lambda tm: tm["start"])
    try: return do(SimpleNamespace(pub=pub, me=me, team=_has("relief.team"), settings=settings, every=every))
    except NotYours as e: return {"error": str(e)}, 403
    except ValueError as e: return _web._refusal(e)


def _open_terms(every):
    """the terms that are not over"""
    today = _lessons.today().isoformat()
    return [tm for tm in every if tm["end"] >= today]


def _term(c, id):
    """the term with this mark; ValueError when there is none to choose, it is over, or it is not one of them"""
    terms = _open_terms(c.every)
    if not terms: raise ValueError(NO_TERM)
    for tm in c.every:
        if tm["id"] == id:
            if tm not in terms: raise ValueError(f"{tm['name']} is over.")
            return tm
    raise ValueError(_web.TERM)


def _name(b):
    """the body's name, None when it has none"""
    name = b.get("name")
    if name is not None and not (isinstance(name, str) and name): raise ValueError(CHOOSE)
    return name


def _asked(c, b):
    """-> (name, term, entry) of the hours a body is about: one's own, or for the relief team another's. Another's name without
    the right, and one's own hours that nobody asked for, are a 403; a record that cannot be read is said before either"""
    name = _name(b) or c.me
    if name != c.me and not c.team: raise NotYours(_web.TEAM_ONLY)
    term = _term(c, b.get("term"))
    people, unread = _inschool.read()
    if unread: raise ValueError(_inschool.DAMAGED)
    entry = people.get(name, {}).get(term["id"])
    if entry is None: raise (NotYours if name == c.me else ValueError)(_inschool.NOT_ASKED)
    return name, term, entry


def _two(pub): return int((pub["model"].get("school") or {}).get("weeks") or 1) == 2     # as relief settings says it


def _days(pub): return pub["model"].get("days") or []


def _kept(entry):
    """the different dates on record already: one the calendar no longer allows does not stop a save"""
    return {iso for k in ("sent", "confirmed") if entry[k] for iso in entry[k]["hours"]["dates"]}


def _names(b):
    """the body's names, each once, in its order"""
    names = b.get("names")
    if not (isinstance(names, list) and names and all(isinstance(n, str) and n for n in names)): raise ValueError(CHOOSE)
    return list(dict.fromkeys(names))


def _file(text, ext) -> str:
    """text as a download's file name"""
    return " ".join(re.sub(r"[^\w .-]", " ", text).split()) + f".{ext}"


def _clean(c, hours, term, entry):
    return _inschool.clean(hours, term, c.settings["calendar"], _days(c.pub), _two(c.pub), keep=_kept(entry))


# ---- what hours say and leave out
def lessons_out(pub, hours, name, you=False):
    """one sentence for each weekly lesson of name's (the main timetable's) that the week of hours leaves out, in the order of
    the week: "on Wed", or "on Odd Wed" when it is left out in one week only. you: said to name, not about them"""
    model = pub["model"]
    days, bnds, found = _days(pub), bounds(model), {}
    for x in model.get("lessons") or []:
        if name not in (x.get("teachers") or []): continue
        week, day = _split_day(days[x["d"]])
        day, p, n = day[:3].title(), int(x["p"]), int(x.get("n") or 1)
        if day not in _inschool.WEEKDAYS: continue
        start, end = _free.span(p, n, bnds)
        for w in (week,) if week or not hours["two"] else ("Odd", "Even"):      # a one-week timetable's lesson is in both weeks
            slot = _inschool._sound(hours["week"][f"{w} {day}" if hours["two"] else day])
            if not _inschool.why_out(slot, start, end): continue
            at = f", {hhmm(start)} to {hhmm(end)}" if p < len(bnds) else ""
            found.setdefault((_inschool.WEEKDAYS.index(day), p, n, _words.class_group(x), at), set()).add(w)
    who, they = ("You teach", "you are") if you else (f"{name} teaches", "they are")
    out = []
    for (d, _, _, title, at), weeks in sorted(found.items()):
        week = f"{min(weeks)} " if len(weeks) == 1 and "" not in weeks else ""
        out.append(f"{who} {title} on {week}{_inschool.WEEKDAYS[d]}{at}, when {they} not in")
    return out


def changes(settings, pub, term, entry, hours):
    """what hours change from those in force (school hours while none are confirmed): [{day, was, now}], the weekdays ("Odd Wed"
    when the weeks differ), then the different dates of either ("Tue 16 Feb") but those that do nothing now"""
    cal, now = settings["calendar"], hours
    was = entry["confirmed"]["hours"] if entry["confirmed"] else dict(two=False, week={}, dates={})
    out = []
    def add(day, a, b):
        if a != b: out.append(dict(day=day, was=a, now=b))
    for day in _inschool.WEEKDAYS:
        odd, even = ([_inschool.slot_words(h["week"].get(f"{w} {day}" if h["two"] else day, _inschool._slot())) for h in (was, now)] for w in ("Odd", "Even"))
        if odd == even: add(day, *odd)
        else: add(f"Odd {day}", *odd); add(f"Even {day}", *even)
    for iso in sorted({*was["dates"], *now["dates"]}):
        if _inschool.date_why(iso, term, cal, _days(pub)): continue
        date = datetime.date.fromisoformat(iso)
        add(_inschool._nice(date), *(_inschool.slot_words(_inschool.slot_on(h, cal, date)) for h in (was, now)))
    return out


def _idle(c, term, hours) -> dict:
    """{date: why} for the different dates of hours that do nothing now, in order"""
    said = ((iso, _inschool.date_why(iso, term, c.settings["calendar"], _days(c.pub))) for iso in sorted(hours["dates"]))
    return {iso: why for iso, why in said if why}


def _mine(c, entry, term):
    """a teacher's own entry with lessons (those the hours in their form leave out: the sent ones, else the confirmed) and idle
    (the different dates of those hours that do nothing now: outside the term, or not a school day)"""
    held = entry["sent"] or entry["confirmed"]
    hours = held["hours"] if held else None
    return dict(entry, lessons=lessons_out(c.pub, hours, c.me, you=True) if hours else [], idle=list(_idle(c, term, hours)) if hours else [])


def _ruled_out(c, name, term, hours):
    """what is on record from today to the end of the term that hours, once confirmed, would leave out: reliefs (the covers that
    book name; new_pick: as the new pick of a request to change, which waits for the team) and shared (the lessons the app marked
    not needed since name is there; key: the lesson's, to ask for its relief all the same), by date and period. A lesson an approved
    exam or event stops is in neither; one that cannot be read is passed over, and its kind of error logged"""
    then = _inschool.with_hours(c.settings, name, term["id"], hours)
    links = _web._links_or_none(c.pub, c.settings["calendar"])
    first, reliefs, shared = max(_lessons.today().isoformat(), term["start"]), [], []
    def hold(x, r):
        if not first <= x["date"] <= term["end"] or _cover.stopped(links, x): return
        date = datetime.date.fromisoformat(x["date"])
        dated = store.at(c.pub, date)
        def left_out(y): return _free.not_in(then, name, date, int(y["p"]), int(y.get("n") or 1), bounds(dated["model"]))
        about = dict(date=x["date"], classes=list(x.get("classes") or []), subject=x.get("subject") or "", absent=r["teacher"], id=r["id"])
        if x.get("needed"):
            for y in _cover.covers(x):
                if name not in _cover.booked(y) or not left_out(y): continue
                a, b = _words.times(dated, x, y)
                row = dict(about, periods=_words.periods_text(y), time=f"{a}–{b}" if a and b else "", state=_cover.state(r, x, y))
                if name != y.get("relief"): row["new_pick"] = True          # booked as the new pick of someone else's request to change
                reliefs.append((x["date"], int(y["p"]), row))
        elif (x.get("not_needed") or {}).get("by") == "app" and name in (x.get("others") or []) and left_out(x):
            shared.append((x["date"], int(x["p"]), dict(about, periods=_words.periods_text(x), key=x["key"])))
    for r in _absences.all_records():
        if r.get("cancelled"): continue
        for x in r.get("lessons") or []:
            try: hold(x, r)
            except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:      # changed by hand: the others are still looked at
                current_app.logger.error("relief: a lesson could not be held against scheduled hours (%s)", type(e).__name__)
    return tuple([v for _, _, v in sorted(found, key=lambda f: f[:2])] for found in (reliefs, shared))


# ---- the answers
def _waiting(people, id) -> int:
    """how many entries of the term wait to be confirmed or ask to change"""
    return sum(1 for held in people.values() if id in held and (_inschool.waiting(held[id]) or held[id]["change"]))


def _view(c, term=None):
    """what the GET answers for term. None: the term now, else the next; for a teacher who was asked, not on the relief team, the
    first term they were asked for. Each of terms says whether me was asked for it and, to the relief team, how many wait in it"""
    people, unread = _inschool.read()
    own, terms = people.get(c.me, {}), _open_terms(c.every)
    if term is None: term = next((tm for tm in terms if tm["id"] in own and not c.team), terms[0] if terms else None)
    id = term["id"] if term else None
    entry = own.get(id)
    listed = [dict({k: tm[k] for k in ("id", "name", "start", "end")}, asked=tm["id"] in own) for tm in terms]
    if c.team:
        for tm in listed: tm["waiting"] = _waiting(people, tm["id"])
    out = dict(terms=listed, term=id, two=_two(c.pub),
               mine=_mine(c, entry, term) if entry else None, unread=unread)
    if c.team:
        staff, fat_role = _people(c.pub, []), c.settings.get("fat_role") or ""
        known = {p["name"] for p in staff}
        out.update(list=[dict(name=name, entry=terms[id], gone=name not in known) for name, terms in sorted(people.items()) if id in terms],
                   people=[dict(name=p["name"], depts=p["depts"]) for p in staff],
                   fat=[p["name"] for p in staff if fat_role and p["role"] == fat_role], fat_role=fat_role)
    return jsonify(out)


def counts(name, team, pub) -> dict:
    """for /api/relief/me: hours_asked, whether name was asked for the hours of a term not over; for the relief team also
    hours_waiting, how many wait to be confirmed or ask to change in all those terms. The whole Relief page opens on it: a calendar
    that cannot be read is logged, and nobody is asked and nothing waits"""
    asked, waits = False, 0
    try:
        terms = {tm["id"] for tm in _open_terms(_settings.calendar(pub).get("terms") or []) if tm.get("id")}
        people, _ = _inschool.read()
        asked, waits = any(id in terms for id in people.get(name, {})), sum(_waiting(people, id) for id in terms)
    except Exception as e: current_app.logger.error("relief: the scheduled hours asked for could not be counted (%s)", type(e).__name__)
    return dict(hours_asked=asked, **(dict(hours_waiting=waits) if team else {}))


def _line(term, what, who, words):
    """the History line "Scheduled hours for Term 1, <who>: <words>"; one that cannot be made never fails what was done"""
    if _note is not None:
        try: _note(what, f"Scheduled hours for {term['name']}, {who}: {words}")
        except Exception as e: current_app.logger.error("relief: the history entry for %s could not be made (%s)", what, type(e).__name__)


def _in_step(c):
    """after the hours in force change, their lock released, as after a change of an absence (relief/web.py's _after_change): the
    backups of approved exams and events first (a shared lesson whose co-teacher is no longer in school then needs one), then the
    picks. Neither fails the save"""
    _web._sync_exams(c.pub)
    _web._soon()


def _saved(c, term, what, who, words, after=None):
    """after a save: its History line, then after(c), then what there is to say on Telegram (relief/tell.py), then the GET answer"""
    _line(term, what, who, words)
    if after: after(c)
    _web._tell_soon()
    return _view(c, term)


@bp.get(URL)
@need("relief")
def school_hours():
    """the hours for ?term= (left out: as _view chooses): one's own, and for the relief team everyone's"""
    def do(c):
        id = request.args.get("term")
        return _view(c, _term(c, id) if id else None)
    return _route(("relief",), do)


# ---- the relief team's
@bp.post(f"{URL}/ask")
@need("relief")
def ask():
    """asks the published teachers named for the term's hours; someone asked already keeps their record"""
    def do(c):
        b = _web._body()
        term, names = _term(c, b.get("term")), _names(b)
        known = {p["name"] for p in _people(c.pub, [])}
        for n in names:
            if n not in known: raise ValueError(f"{n} is not on the published timetable.")
        new = _inschool.ask(names, term["id"], c.me, _absences._now())
        return _saved(c, term, "hours asked", ", ".join(new), "asked for") if new else _view(c, term)
    return _route(_web.TEAM, do)


def _team(what, words, act, after=None):
    """a relief team route for one person: act(name, term id, body, me, at), then its History line and after(c); neither when act
    says False, that there was nothing to do"""
    def do(c):
        b = _web._body()
        term, name = _term(c, b.get("term")), _name(b)
        if name is None: raise ValueError(CHOOSE)
        if act(name, term["id"], b, c.me, _absences._now()) is False: return _view(c, term)
        return _saved(c, term, what, name, words, after)
    return _route(_web.TEAM, do)


@bp.post(f"{URL}/open")
@need("relief")
def open_up():
    return _team("hours opened", "opened for changes", lambda name, id, b, me, at: _inschool.open_up(name, id, me, at))


@bp.post(f"{URL}/keep")
@need("relief")
def keep():
    return _team("hours kept", "kept as they are", lambda name, id, b, me, at: _inschool.keep(name, id, me, at))


@bp.post(f"{URL}/confirm")
@need("relief")
def confirm():
    """only the hours sent at sent_at, those the page showed; exam relief and the picks follow at once (_in_step)"""
    return _team("hours confirmed", "confirmed", lambda name, id, b, me, at: _inschool.confirm(name, id, b.get("sent_at"), me, at), _in_step)


@bp.post(f"{URL}/send-back")
@need("relief")
def send_back():
    return _team("hours sent back", "sent back", lambda name, id, b, me, at: _inschool.send_back(name, id, b.get("sent_at"), b.get("note"), me, at))


@bp.post(f"{URL}/remove")
@need("relief")
def remove():
    """with the sent hours the page showed (sent_at, their stamp, or null for none) and no others"""
    def act(name, id, b, me, at):
        if "sent_at" not in b: raise ValueError(OLD_REMOVE)
        _inschool.remove(name, id, b["sent_at"])
    return _team("hours removed", "taken off the list", act, _in_step)


def _report_row(c, term, name, entry, staff) -> dict:
    """one teacher's row of the report: the hours waiting, those confirm will confirm, else the confirmed ones"""
    waits, person = _inschool.waiting(entry), staff.get(name) or {}
    held = entry["sent"] if waits else entry["confirmed"]
    return dict(name=name, depts=person.get("depts") or [_inpdf.NO_DEPT], role=person.get("role") or "", sent_at=held["at"], sent_by=held["by"],
                hours=held["hours"], waiting=waits, lessons=lessons_out(c.pub, held["hours"], name),
                changes=changes(c.settings, c.pub, term, entry, held["hours"]) if waits and entry["confirmed"] else None,
                idle=_idle(c, term, held["hours"]))


@bp.post(f"{URL}/report.pdf")
@need("relief")
def report_pdf():
    """the report the heads of department check and sign, for the names given: {term, names, dept?}; dept: that department's
    teachers only, on its pages. Refused when one of them has neither hours waiting nor confirmed ones. Nothing is saved"""
    def do(c):
        b = _web._body()
        term, names, dept = _term(c, b.get("term")), _names(b), b.get("dept")
        people, unread = _inschool.read()
        if unread: raise ValueError(_inschool.DAMAGED)
        entries = {n: people.get(n, {}).get(term["id"]) for n in names}
        for n, entry in entries.items():
            if entry is None: raise ValueError(f"{n} is not on the list for {term['name']}.")
        none = [n for n, entry in entries.items() if not (_inschool.waiting(entry) or entry["confirmed"])]
        if none: raise ValueError(f"There are no hours to report for {', '.join(none)}: nothing is waiting or confirmed.")
        staff = {p["name"]: p for p in _people(c.pub, [])}
        rows = [_report_row(c, term, n, entry, staff) for n, entry in entries.items()]
        if dept is not None:
            rows = [dict(row, depts=[dept]) for row in rows if dept in row["depts"]]
            if not rows: raise ValueError(NO_SUCH_DEPT)
        out = io.BytesIO()
        _inpdf.report(_school() if _school else "", term, rows, _absences._now(), out)
        out.seek(0)
        _line(term, "hours reported", f"{len(rows)} teacher{'' if len(rows) == 1 else 's'}", "report made for the heads of department")
        return send_file(out, mimetype="application/pdf", as_attachment=True, download_name=_file(f"scheduled hours {term['name']} {dept or 'all'}", "pdf"))
    return _route(_web.TEAM, do)


# ---- one's own, and the team for another
@bp.post(f"{URL}/send")
@need("relief")
def send():
    """one's own hours (the relief team's too): sent, refused while locked. The team for another: filled in, locked or not, over
    the sent hours the page showed (sent_at, their stamp, or null for none) and no others. Both wait to be confirmed"""
    def do(c):
        b = _web._body()
        name, term, entry = _asked(c, b)
        own = name == c.me
        if not own and "sent_at" not in b: raise ValueError(OLD_PAGE)
        hours = _clean(c, b.get("hours"), term, entry)
        if own: _inschool.send(name, term["id"], hours, c.me, _absences._now())
        else: _inschool.fill_in(name, term["id"], hours, b["sent_at"], c.me, _absences._now())
        return _saved(c, term, "hours sent" if own else "hours filled in", name, "sent" if own else "filled in for them")
    return _route(("relief",), do)


@bp.post(f"{URL}/ask-change")
@need("relief")
def ask_change():
    def do(c):
        b = _web._body()
        if _name(b) not in (None, c.me): raise NotYours(OWN_ONLY)
        name, term, _ = _asked(c, b)
        _inschool.ask_change(name, term["id"], b.get("note"), c.me, _absences._now())
        return _saved(c, term, "hours change asked", name, "asked to change them")
    return _route(("relief",), do)


@bp.post(f"{URL}/look")
@need("relief")
def look():
    """what the hours given (left out: those sent) leave out: lessons; for the relief team also reliefs, shared and changes"""
    def do(c):
        b = _web._body()
        name, term, entry = _asked(c, b)
        if b.get("hours") is not None: hours = _clean(c, b["hours"], term, entry)
        elif entry["sent"]: hours = entry["sent"]["hours"]
        else: raise ValueError(NOT_SENT)
        out = dict(lessons=lessons_out(c.pub, hours, name, you=name == c.me))
        if c.team:
            out["reliefs"], out["shared"] = _ruled_out(c, name, term, hours)
            out["changes"] = changes(c.settings, c.pub, term, entry, hours)
        return jsonify(out)
    return _route(("relief",), do)


@bp.post(f"{URL}/form.csv")
@need("relief")
def form_csv():
    """the CSV form with the hours given filled in"""
    def do(c):
        b = _web._body()
        _, term, entry = _asked(c, b)
        text = _incsv.form(_clean(c, b.get("hours"), term, entry))          # its byte-order mark is in it
        return send_file(io.BytesIO(text.encode("utf-8")), mimetype="text/csv", as_attachment=True,
                         download_name=_file(f"scheduled hours {term['name']}", "csv"))
    return _route(("relief",), do)


@bp.post(f"{URL}/read-csv")
@need("relief")
def read_csv():
    """a filled form read back -> {hours}, for the page to show; a file with bad rows is a 400 with rows: [{row, text}]"""
    def do(c):
        if (request.content_length or 0) > MAX_CSV + _web.SLACK: raise ValueError(TOO_BIG)      # before any of it is read
        _, term, entry = _asked(c, request.form)
        f = request.files.get("file")
        if f is None or not f.filename: raise ValueError(NO_FILE)
        raw = f.stream.read(MAX_CSV + 1)
        if len(raw) > MAX_CSV: raise ValueError(TOO_BIG)
        kept, cal = _kept(entry), c.settings["calendar"]
        date_ok = lambda iso: "" if iso in kept else _inschool.date_why(iso, term, cal, _days(c.pub))
        try: return jsonify(hours=_incsv.read(raw, _two(c.pub), date_ok))
        except _incsv.Unreadable as e: return {"error": BAD_FILE, "rows": [dict(row=n, text=text) for n, text in e.rows]}, 400
    return _route(("relief",), do)
