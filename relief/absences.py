"""Absence records: a teacher's absence (asked by them or planned by someone else), its lessons, work and relief.
One JSON file each under DATA/relief/absences."""
import copy, datetime, os, secrets, shutil, threading
from zoneinfo import ZoneInfo

import store
from accounts import people as _accounts
from relief import combine as _combine    # it reads free, as this module does
from relief import cover as _cover        # cover imports this module too: neither reads the other's names at import
from relief import files as _files
from relief import free as _free
from relief import lessons as _lessons
from relief import settings as _settings

DIR = os.path.join(store.DATA, "relief", "absences")
_LOCK = threading.Lock()
REASONS = (
    "EAS Only - Annual Leave",
    "Personal - Child Care Leave (w/o MC)",
    "Personal - Child Care Leave (with MC)",
    "Personal - Maternity / Paternity Leave",
    "Personal - Medical Leave / Hospitalisation Leave",
    "Personal - Parent Care Leave",
    "Personal - Planned Time off (capped at 2 hours without affecting official duties)",
    "Personal - Reservist",
    "Personal - Urgent Private Affairs Leave (Principal's approval to be obtained beforehand)",
    "Professional - Consultation with Student(s)",
    "Professional - Courses / Briefings",
    "Professional - Learning Journeys / Competitions",
    "Professional - Meeting with Parents / External Parties",
    "Other",
)          # the school's own list, in the order the forms offer it (static/relief-form.js has the same); "Other" is offered as "Others", with a line to type
OLD_REASONS = ("Medical", "Child sick", "Course")          # offered until this list: on absences sent before, and from a page or a talk opened before
CHANGED = "Your timetable has changed since you opened this page. Open it again."
WRONG = "Check the absence and try again."
NOT_YOURS = "You cannot change this absence."
CANCELLED = "This absence was cancelled."
NO_FILES_YET = "Add files after the absence is sent."
SAY_WHY = "Say why in a line."
WHY_LONG = "Keep the reason under 200 characters."
PAST_LESSON = "This lesson is in the past."
PAST_ABSENCE = "This absence is in the past."
SELF_STUDY = "Self-study"
CHOOSE_ONLY = "Only management and the relief team choose relief teachers."
ACKED = "This was acknowledged already."
NO_NEED = "This lesson does not need relief."
APPROVED_ALREADY = "This lesson's relief is approved already: ask the relief team to change it."
DAY_OF = "Only the relief team chooses on the day itself: ask them."
IS_SPLIT = "This lesson is split: the relief team chooses for each part."
STARTED = "This lesson has started: ask the relief team to change it."
NO_LESSONS = "There are no lessons to cover in that time."
SHARED_ONLY = "There are no lessons to cover in that time: a co-teacher is there for each. Tick “Ask for relief anyway” to ask for relief."
OVER = "This lesson is over."
TOO_MANY = "A lesson can have at most 5 files."
BACKUP = "This relief follows the exam or event schedule: change the duty instead."
NOTHING = "Nothing changes: choose other dates or times."
LOOKED = "The request has changed since you looked: look again before saving."
CHANGED_WHY = "The request changed."     # the history line of a relief a change ends, when no reason is given
MAX_DATES, MAX_TEXT, MAX_LINK = 20, 2000, 500
COVER = ("relief", "relief_by", "pick", "approved", "sent_out", "ack", "change", "history", "parts", "combined")     # a lesson's cover (relief.cover), moved whole


def _path(id):
    id = str(id)
    if not id.isalnum(): raise ValueError(WRONG)
    return os.path.join(DIR, f"{id}.json")


def _now():
    return datetime.datetime.now(ZoneInfo(os.environ.get("SCHOOL_TZ") or "Asia/Singapore")).isoformat(timespec="seconds")


def _say(d):
    return f"{d:%a} {d.day} {d:%b}"


def load(id):
    try: p = _path(id)
    except ValueError: return None
    r = store.read_json(p, None)
    return r if isinstance(r, dict) and r.get("id") else None


def all_records():
    out = []
    if os.path.isdir(DIR):
        for f in os.listdir(DIR):
            if f.endswith(".json"):
                r = store.read_json(os.path.join(DIR, f), None)
                if isinstance(r, dict) and r.get("id"): out.append(r)
    out.sort(key=lambda r: r.get("at") or "", reverse=True)
    return out


def for_teacher(name):
    return [r for r in all_records() if r.get("teacher") == name]


def planned_by(name):
    return [r for r in all_records() if r.get("how") == "planned" and r.get("by") == name]


def _save(r):
    os.makedirs(DIR, exist_ok=True)
    store.write_json(_path(r["id"]), r)


def _pub(pub):
    return pub if pub is not None else store.published()


def _check_work(work, allow_files=False):
    """-> clean dict(text, link, files); files are checked by the caller"""
    work = work if isinstance(work, dict) else {}
    text, link = work.get("text") or "", work.get("link") or ""
    if not isinstance(text, str) or not isinstance(link, str): raise ValueError(WRONG)
    text, link = text.strip(), link.strip()
    if link and (not link.lower().startswith(("http://", "https://")) or len(link) > MAX_LINK):
        raise ValueError("A link starts with http:// or https://.")
    if len(text) > MAX_TEXT: raise ValueError("Keep the work under 2000 characters.")
    files = work.get("files") or []
    if not isinstance(files, list): raise ValueError(WRONG)
    return dict(text=text, link=link, files=files)


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _iso_dates(v, today):
    bad = ValueError("Choose up to 20 school days, today or later.")
    if not isinstance(v, (list, tuple)) or not v or len(v) > MAX_DATES: raise bad
    out = []
    for x in v:
        try: d = x if isinstance(x, datetime.date) else datetime.date.fromisoformat(str(x))
        except ValueError: raise bad
        if not isinstance(x, (str, datetime.date)) or d < today: raise bad
        if d not in out: out.append(d)
    return sorted(out)


def self_study(x):
    """the lesson has no relief teacher and the class works on its own (set_self_study): it is not needed, and stays on the day's list"""
    nn = x.get("not_needed") if isinstance(x, dict) else None
    return not x.get("needed") and isinstance(nn, dict) and nn.get("self_study") is True


def _no_overlap(records, teacher, lessons):
    """refuse when another absence of the teacher, not cancelled, has a needed (or self-study) lesson overlapping one of lessons (dicts with ISO
    dates); a backup (exams) never refuses: the teacher's own absence takes its lessons over (_take_over)"""
    for r in records:
        if r.get("cancelled") or r.get("exams") or r.get("teacher") != teacher: continue
        for old in r["lessons"]:
            if not old.get("needed") and not self_study(old): continue
            for x in lessons:
                if x["date"] == old["date"] and _free._overlap(x["p"], x["n"], old["p"], old["n"]):
                    raise ValueError(f"{r['by']} has already sent an absence for {teacher} on {_say(datetime.date.fromisoformat(x['date']))}.")


def as_now(records, x, links, settings=None, pub=None):
    """lesson x of a teacher (from lessons.on_date) as it is then: others, its other teachers who are there (by settings and pub, in school
    for all of it by their confirmed hours, and nobody while those cannot be read: free.there_then; with one of them there it
    needs no relief unless it is asked for); stopped, why an approved exam or event stops it, or "" (it is kept as any other, with
    nothing to cover while it is)"""
    return dict(x, others=_free.there_then(records, x["others"], x["date"], x["p"], x["n"], links=links, settings=settings, pub=pub), stopped=_cover.stopped(links, x))


def something_to_cover(teacher, dates, periods, needed_or_stopped, links):
    """refuses an absence with nothing in it: no lesson needed or stopped (needed_or_stopped: whether each is), and no exam or event duty
    of the teacher's in that time"""
    if not any(needed_or_stopped) and not (links is not None and any(links.duties(teacher, d, tuple(periods) if periods else None) for d in dates)):
        raise ValueError(NO_LESSONS)


def _check_periods(pub, periods):
    """None (the whole day) stays None; else [from, to], 0-based, inside the day, or "Choose the periods again." """
    if periods is None: return None
    np = ((pub.get("model") or {}).get("NP"))
    ok = isinstance(periods, (list, tuple)) and len(periods) == 2 and all(_int(x) for x in periods) and 0 <= periods[0] <= periods[1]
    if ok and _int(np) and periods[1] >= np: ok = False
    if not ok: raise ValueError("Choose the periods again.")
    return [periods[0], periods[1]]


def new(data, pub, by, how, may_choose=False, links=None, team=False) -> dict:
    """the absence, saved. The reporting officer of the teacher's account goes on it, whatever was sent; the one sent only while
    the account has none. may_choose: by may assign the teacher's relief (relief/heads.py), then before a lesson's own day only
    (DAY_OF), any day for the relief team (team)"""
    pub = _pub(pub)
    if how not in ("asked", "planned") or not isinstance(data, dict): raise ValueError(WRONG)
    settings = _settings.load(pub)
    cal = settings["calendar"]
    staff = {p["name"] for p in _accounts.listing(pub)}     # the published teachers and the staff added in the accounts
    teacher = data.get("teacher")
    if not isinstance(teacher, str) or teacher not in staff:
        raise ValueError(f"{teacher if isinstance(teacher, str) and teacher else 'That person'} is not on the published timetable or the staff list.")
    dates = _iso_dates(data.get("dates"), _lessons.today())
    for d in dates: _lessons.on_date(pub, cal, teacher, d)          # a date that is not a school day, or no calendar, raises its sentence
    periods = _check_periods(pub, data.get("periods"))
    reason, text = data.get("reason"), data.get("reason_text") or ""
    if reason not in REASONS + OLD_REASONS or not isinstance(text, str) or len(text.strip()) > 200 or (reason == "Other" and not text.strip()):
        raise ValueError("Choose a reason; for Others, say why in a line.")
    remarks = data.get("remarks") or ""
    if not isinstance(remarks, str) or len(remarks.strip()) > 300: raise ValueError("Keep the remarks under 300 characters.")
    officer = _accounts.ro_of(teacher, pub) or data.get("reporting_officer") or ""
    if how == "asked" and (not isinstance(officer, str) or officer not in staff): raise ValueError("Choose your reporting officer.")
    if not isinstance(officer, str) or (officer and officer not in staff): officer = ""
    asked = data.get("lessons") or []
    if not isinstance(asked, list) or not all(isinstance(x, dict) for x in asked): raise ValueError(WRONG)
    mine = {}
    for d in dates:
        for x in _lessons.on_date(pub, cal, teacher, d, periods=tuple(periods) if periods else None):
            mine[x["key"]] = x
    asks = {}
    for x in asked:
        if x.get("key") not in mine: raise ValueError(CHANGED)
        asks[x["key"]] = x
    with _LOCK:
        records = all_records()
        built = []
        for key, x in mine.items():
            a = asks.get(key, {})
            # a shared lesson needs no relief unless the client says so, but only while one of its other teachers is there:
            # others keeps those not away then, and with none there it is an ordinary lesson (needed unless the client says not).
            # An absence sent earlier that said "{them} is there" is left as it is; this one covers the lesson.
            x = as_now(records, x, links, settings, pub)
            there, stopped = x["others"], x.pop("stopped")
            # A lesson an approved exam or event stops is kept as any other (needed, unless the client or a co-teacher says
            # not): the stop is worked out wherever it matters (cover.stopped) and never written, so a lesson that happens
            # again, the exam withdrawn, still has its relief asked for.
            if there:
                needed = a.get("needed") is True
                not_needed = None if needed else dict(by="app", why=f"{' and '.join(there)} is there")
            else:
                needed = a.get("needed") is not False
                not_needed = None if needed else dict(by=by, why="Not needed")
            if a.get("self_study") is True:
                if not may_choose: raise ValueError(CHOOSE_ONLY)
                if not team and not before_its_day(None, x): raise ValueError(DAY_OF)
                needed, not_needed = False, dict(by=by, why=SELF_STUDY, self_study=True)
            built.append(dict(x, date=x["date"].isoformat(), needed=needed, not_needed=not_needed, relief=None, relief_by=None,
                              work=dict(text="", link="", files=[]), _ask=a, _stopped=bool(stopped)))
        something_to_cover(teacher, dates, periods, [x["needed"] or x["_stopped"] or self_study(x) for x in built], links)
        _no_overlap(records, teacher, [x for x in built if x["needed"] or self_study(x)])
        pending = dict(teacher=teacher, dates=[d.isoformat() for d in dates], periods=periods, cancelled=None, lessons=[])
        asked_for = [x for x in built if x["needed"] and not x["_stopped"] and x["_ask"].get("relief")]
        if asked_for and not may_choose: raise ValueError(CHOOSE_ONLY)     # before free_then: no probing who is free
        if not team and not all(before_its_day(None, x) for x in asked_for): raise ValueError(DAY_OF)
        moving = _moving(records, teacher, built)
        for o, moved in moving:
            for x in built:
                if x["needed"] and not x["_stopped"] and x["key"] in moved: _may_replace(moved[x["key"]], x, x["_ask"].get("relief"))
        chosen = {}           # {key: the relief teacher chosen in this absence}
        for x in built:
            name = x["_ask"].get("relief")
            if name and x["needed"] and not x["_stopped"]:          # nobody is chosen for a lesson that does not happen (as choose)
                lesson = dict(x, date=datetime.date.fromisoformat(x["date"]))
                x["combined"] = _can_take(pub, settings, records + [pending], lesson, teacher, name, x["_ask"].get("combine") is True, links)
                x["relief"], x["relief_by"] = name, by
                chosen[x["key"]] = name
            pending["lessons"].append(x)
        for x in built:      # the work checks come last
            x.pop("_stopped")
            x["work"] = _check_work(x.pop("_ask").get("work"))
            if x["work"]["files"]: raise ValueError(NO_FILES_YET)
        r = dict(id=secrets.token_hex(6), teacher=teacher, dates=pending["dates"], periods=periods, reason=reason, reason_text=text.strip(),
                 remarks=remarks.strip(), reporting_officer=officer, by=by, how=how, at=_now(), acknowledged=None, cancelled=None,
                 lessons=pending["lessons"])
        backups = _take_over(moving, r)
        if how == "planned":      # a head's own choice is approved and sent out at once; one asked by the teacher waits for the team
            for x in r["lessons"]:
                if x["key"] in chosen and x.get("relief") == chosen[x["key"]] and not x.get("approved"): _cover.chose(r, x, x, x["relief"], by, r["at"], x.get("combined"))
        _save(r)
        for o in backups: _save(o)      # after the absence: a lesson is never left in neither
    return r


def _can_take(pub, settings, records, x, absent, name, combine, links):
    """name may be chosen for lesson x (its date a date): free then -> None, or, with combine, teaching another class then and able
    to take this one in with it -> that lesson (combine.find); else refused"""
    what = f"{' and '.join(x['classes'])} {x['subject']}"
    if combine:
        got = _combine.find(pub, settings, records, x, x, x["key"], absent, name, links=links) if isinstance(name, str) else None
        if got is None: raise ValueError(f"{name} cannot take {what} in with their own class then.")
        return got
    free = _free.free_then(pub, settings, records, x, absent, links=links)
    if name not in [p["name"] for g in free["groups"] for p in g["people"]]: raise ValueError(f"{name} is not free for {what} then.")
    return None


def set_via(id, via):
    """how an absence was asked, when not on the page ("telegram": relief/asking.py); one asked on the page has no via"""
    with _LOCK:
        r = load(id)
        if r is None: raise ValueError(WRONG)
        r["via"] = via
        _save(r)
    return r


# ---- backups: the lessons of someone on an exam duty or at an event, sent by exams.relief_links.sync as planned absences
def _copy_files(old_id, new_id, files):
    """the work files of a lesson moving from one absence to another, copied into the new one's folder (the old absence may
    still list them); a file that is not there any more is left out"""
    out = []
    for f in files if isinstance(files, list) else []:
        try:
            src = _files.path(old_id, f.get("id"))
            if not src: continue
            folder = _files._folder(new_id)
            os.makedirs(folder, exist_ok=True)
            shutil.copyfile(src, os.path.join(folder, os.path.basename(src)))
            out.append(dict(f))
        except (OSError, ValueError, AttributeError, TypeError): continue
    return out


def _moved_work(work, old, old_id, new_id):
    """the work of a lesson moving in from another absence: the text and link given here, else the old ones, and the old files"""
    ow = old.get("work") if isinstance(old.get("work"), dict) else {}
    return dict(text=work.get("text") or ow.get("text") or "", link=work.get("link") or ow.get("link") or "",
                files=list(work.get("files") or []) + _copy_files(old_id, new_id, ow.get("files")))


def _dates_and_periods(lessons):
    """a backup's dates (ISO, sorted) and periods ([from, to], 0-based, the span of its lessons)"""
    lessons = [x for x in lessons if isinstance(x, dict)]
    return (sorted({x["date"] for x in lessons}),
            [min(int(x["p"]) for x in lessons), max(int(x["p"]) + int(x.get("n") or 1) - 1 for x in lessons)] if lessons else None)


def _move_cover(o, y, r, x):
    """the cover of the backup o's lesson y becomes that of lesson x of the new absence r: its relief and how far that has
    gone (COVER), with its history. A planner's choice in r replaces a pick still waiting (written down as dropped; new
    refused one against an approved relief of someone else, or a split lesson: _may_replace); a lesson r says needs no relief ends
    the cover, as not_needed does. A lesson the team or a head left as self-study stays so, unless r chooses a relief teacher for it"""
    if self_study(y) and x["needed"] and not x.get("relief"): x["needed"], x["not_needed"] = False, copy.deepcopy(y["not_needed"])
    for c in _cover.covers(y): _cover._settle(o, c)       # a planner's choice gets its pick and history line as o dated it
    chosen = (x["relief"], x["relief_by"], x.get("combined")) if x["needed"] and x.get("relief") and not y.get("approved") else None
    x.update({k: copy.deepcopy(y[k]) for k in COVER if k in y})
    if not x["needed"]:
        why = x.get("not_needed") or {}
        _cover.clear(r, x, why.get("by") or r["by"], why.get("why"), r["at"])
    elif chosen:
        if x.get("relief") and x["relief"] != chosen[0]: _cover._log(x, "dropped", x["relief"], r["by"], r["at"])
        x.update(_cover.OPEN)
        x["relief"], x["relief_by"], x["combined"] = chosen


def _moving(records, teacher, lessons):
    """[(backup, {key: its lesson})]: the needed (and self-study) lessons of the teacher's backups that are among lessons (a new absence's)"""
    keys, out = {x["key"] for x in lessons}, []
    for o in records:
        if o.get("cancelled") or not o.get("exams") or o.get("teacher") != teacher: continue
        moved = {y["key"]: y for y in o.get("lessons") or [] if isinstance(y, dict) and (y.get("needed") or self_study(y)) and y.get("key") in keys}
        if moved: out.append((o, moved))
    return out


def _may_replace(y, x, name):
    """what choose refuses on a backup's lesson y is refused of a new absence's lesson x too, naming it: choosing name for a
    lesson the relief team has split, or has approved for someone else"""
    if not name: return
    no = IS_SPLIT if y.get("parts") else APPROVED_ALREADY if y.get("approved") and y.get("relief") != name else ""
    if no: raise ValueError(f"{' and '.join(x['classes'])} {x['subject']}: {no[0].lower()}{no[1:]}")


def _take_over(moving, r):
    """own absence wins (P10): a lesson of the new absence r that is a needed lesson of one of the teacher's backups (moving,
    from _moving) moves in with its whole cover (_move_cover) and its work; the backup drops it, and is cancelled once no
    lesson is left (a lesson marked not needed stays in it, so the next sync does not send it again). Runs inside _LOCK and
    never touches the exams lock. -> the backups changed (to save)"""
    mine = {x["key"]: x for x in r["lessons"]}
    changed = []
    for o, moved in moving:
        for key, y in moved.items():
            x = mine[key]
            _move_cover(o, y, r, x)
            x["work"] = _moved_work(x["work"], y, o["id"], r["id"])
        o["lessons"] = [y for y in o["lessons"] if not (isinstance(y, dict) and y.get("key") in moved)]
        if any(isinstance(y, dict) for y in o["lessons"]):
            o["dates"], o["periods"] = _dates_and_periods(o["lessons"])
        else:
            o["cancelled"] = dict(at=_now(), by="app", why=f"Moved to {r['teacher']}'s own absence.")
        changed.append(o)
    return changed


def _backup_lesson(records, teacher, x, links, settings=None, pub=None):
    """one lesson of a backup (x from lessons.on_date): needed unless one of its other teachers is there (there_then, as new
    decides: nobody is while the scheduled hours cannot be read), no relief, no work; None while the teacher is away in an absence of their own (that absence covers it)"""
    iso = _free._iso(x["date"])
    try: away = _free._absent_then([r for r in records if not r.get("exams")], teacher, iso, x["p"], x["n"], links=links)
    except (KeyError, TypeError, ValueError, IndexError): away = False      # a malformed absence never stops a backup
    if away: return None
    there = _free.there_then(records, x.get("others") or [], iso, x["p"], x["n"], links=links, settings=settings, pub=pub)
    return dict(x, date=iso, others=there, needed=not there, not_needed=dict(by="app", why=f"{' and '.join(there)} is there") if there else None,
                relief=None, relief_by=None, work=dict(text="", link="", files=[]))


def from_exams(teacher, lessons, source, by, reason_text, records=None, links=None, settings=None, pub=None):
    """a backup (P6): a planned absence of someone on an exam duty or at an event, holding exactly lessons (dicts from
    lessons.on_date, ISO dates; see _backup_lesson), source dict(id, kind) the schedule. -> the record, or None (nothing
    saved) when no lesson is needed. records None: read here, under the lock. settings (its calendar and in_hours) and pub: as as_now"""
    with _LOCK:
        records = all_records() if records is None else records
        built = [y for y in (_backup_lesson(records, teacher, x, links, settings, pub) for x in lessons) if y]
        if not any(y["needed"] for y in built): return None
        dates, periods = _dates_and_periods(built)
        r = dict(id=secrets.token_hex(6), teacher=teacher, dates=dates, periods=periods, reason="Other", reason_text=reason_text, remarks="",
                 reporting_officer="", by=by, how="planned", at=_now(), acknowledged=None, cancelled=None, lessons=built,
                 exams=dict(id=source["id"], kind=source["kind"]))
        _save(r)
    return r


def update_exams(id, keep_keys, add_lessons, by, reason_text, today, why="The duty changed.", links=None, settings=None, pub=None) -> dict:
    """change a backup in place (never cancel and make again, so what relief did on it stays): every lesson dated today or
    later whose key is not in keep_keys goes (a lesson dated before today always stays: it is history and counts in relief's
    periods), add_lessons come in (as from_exams decides, with settings and pub; a key it holds already is left as it is), by and reason_text are brought up
    to date (None: as they are), acknowledged is cleared and changed_at stamped when a lesson came in (the person must look
    again; All Relief Requests shows it new), and dates and periods follow the lessons. A lesson that goes with a relief or a history has
    its cover ended first (relief.cover.clear, why) and is kept, without its work, in the record's gone list (gone: dict(at,
    why)), so its history is not lost. Cancelled (why) only when no lesson at all is left. today: the caller's (one clock).
    -> the record; {} when it is not there; a cancelled one as it is"""
    iso = _free._iso(today)
    keep = set(keep_keys or ())
    with _LOCK:
        r = load(id)
        if r is None: return {}
        if r.get("cancelled"): return r
        before = list(r.get("lessons") or [])
        kept = [x for x in before if not isinstance(x, dict) or str(x.get("date") or "") < iso or x.get("key") in keep]
        have = {x.get("key") for x in kept if isinstance(x, dict)}
        records, added = all_records(), []
        for x in add_lessons or []:
            if x["key"] in have: continue
            y = _backup_lesson(records, r["teacher"], x, links, settings, pub)
            if y:
                added.append(y); have.add(y["key"])
        r["lessons"] = kept + added
        for x in before:
            if isinstance(x, dict) and x not in kept: _gone(r, x, why)
        if by is not None: r["by"] = by
        if reason_text is not None: r["reason_text"] = reason_text
        if added: r["acknowledged"], r["changed_at"] = None, _now()
        if any(isinstance(x, dict) for x in r["lessons"]):
            r["dates"], r["periods"] = _dates_and_periods(r["lessons"])
        else:
            r["cancelled"] = dict(at=_now(), by="app", why=why)
        _save(r)
        still = {f.get("id") for x in r["lessons"] if isinstance(x, dict) for f in (x.get("work") or {}).get("files") or [] if isinstance(f, dict)}
        for x in before:
            if isinstance(x, dict) and x not in kept:
                for f in (x.get("work") or {}).get("files") or []:
                    if isinstance(f, dict) and f.get("id") not in still: _files.delete(id, f.get("id"))
    return r


def _order(x):
    return (str(x.get("date") or ""), int(x.get("p") or 0), str(x.get("key") or ""))


def plan_change(r, data, pub, records, links, now) -> dict:
    """what changing record r's dates and times to data (dates: [ISO], periods: [from, to] or None) does, lesson by lesson; writes
    nothing. now: a school-time date-time (fill._when), for which lessons of today have started; records: every record.
    data's ask: the keys of added lessons one of whose other teachers is there that relief is asked for anyway (as new takes a
    lesson's needed: True): they are needed. -> dict(dates, periods, kept, added, gone, earlier, unchanged, blocked, chosen):
    kept, the record's lessons dated today or later that stay (in the new choice, or started: a started lesson is never
    dropped); added, the lessons only in the new choice, built as new builds them (needed unless one of its other teachers is
    there; one a backup of the teacher holds carries backup_cover: dict(relief, state, named), its relief there, cover.state's word and cover.named,
    as it moves in with it); gone, the record's lessons that go; earlier, how many of its lessons are dated before today (they
    stay, unlisted); dates, the new dates with every date of the record before today (a day with no lesson left keeps its date)
    and those of the lessons that stay because they started; periods, the new periods;
    unchanged, nothing added or gone and the same dates and periods; blocked, SHARED_ONLY when nothing would be left to cover only
    because a co-teacher is there for each lesson added (the preview still lists them, so relief can be asked for anyway; change
    refuses it), else ""; chosen, dict(dates, periods) as the person chose them (the dates kept for history left out). Refused
    as a new request is"""
    if r.get("cancelled"): raise ValueError(CANCELLED)
    if r.get("exams"): raise ValueError(BACKUP)
    today = _lessons.today()
    if all(datetime.date.fromisoformat(d) < today for d in r.get("dates") or []): raise ValueError(PAST_ABSENCE)
    if not isinstance(data, dict): raise ValueError(WRONG)
    pub = _pub(pub)
    settings = _settings.load(pub)
    cal = settings["calendar"]
    teacher = r["teacher"]
    dates = _iso_dates(data.get("dates"), today)
    for d in dates: _lessons.on_date(pub, cal, teacher, d)          # a date that is not a school day, or no calendar, raises its sentence
    periods = _check_periods(pub, data.get("periods"))
    ask = set(_keys(data.get("ask")) if data.get("ask") is not None else [])
    mine = {}
    for d in dates:
        for x in _lessons.on_date(pub, cal, teacher, d, periods=tuple(periods) if periods else None):
            mine[x["key"]] = x
    kept, gone, earlier, held = [], [], [], set()
    for x in r["lessons"]:
        if not isinstance(x, dict): continue
        held.add(x.get("key"))
        if datetime.date.fromisoformat(str(x["date"])) < today: earlier.append(x)
        elif x["key"] in mine or _started(pub, x, now): kept.append(x)
        else: gone.append(x)
    added = []
    for key, x in mine.items():
        if key in held: continue          # a lesson the record has already is never added
        x = as_now(records, x, links, settings, pub)
        there, stopped = x["others"], x.pop("stopped")
        needed = not there or key in ask          # a shared lesson: needed only when relief is asked for anyway (as new)
        not_needed = None if needed else dict(by="app", why=f"{' and '.join(there)} is there")
        added.append(dict(x, date=x["date"].isoformat(), needed=needed, not_needed=not_needed, relief=None, relief_by=None,
                          work=dict(text="", link="", files=[]), _stopped=bool(stopped)))
    blocked = ""
    try:
        something_to_cover(teacher, dates, periods, [x.get("needed") or self_study(x) or bool(_cover.stopped(links, x)) for x in kept]
                           + [x["needed"] or x["_stopped"] for x in added], links)
    except ValueError:
        if not any(x.get("others") and not x["needed"] for x in added): raise
        blocked = SHARED_ONLY
    for x in added: x.pop("_stopped")
    _no_overlap([o for o in records if o.get("id") != r["id"]], teacher, [x for x in added if x["needed"]])
    by_key = {x["key"]: x for x in added}
    for o, moved in _moving(records, teacher, [x for x in added if x["needed"]]):     # as change moves them in (_take_over)
        for key, y in moved.items():
            by_key[key]["backup_cover"] = dict(relief=y.get("relief"), state="self-study" if self_study(y) else _cover.state(o, y, y), named=_cover.named(o, y, y))
    out_dates = sorted({d.isoformat() for d in dates} | {str(d) for d in r.get("dates") or [] if str(d) < today.isoformat()}
                       | {str(x["date"]) for x in earlier} | {str(x["date"]) for x in kept if x["key"] not in mine})
    kept.sort(key=_order); added.sort(key=_order); gone.sort(key=_order)
    unchanged = not added and not gone and out_dates == list(r.get("dates") or []) and periods == r.get("periods")
    return dict(dates=out_dates, periods=periods, kept=kept, added=added, gone=gone, earlier=len(earlier), unchanged=unchanged,
                blocked=blocked, chosen=dict(dates=[d.isoformat() for d in dates], periods=periods))


def _keys(v):
    """a list of lesson keys (strings), or WRONG"""
    if not isinstance(v, list) or len(v) > 500 or not all(isinstance(k, str) for k in v): raise ValueError(WRONG)
    return sorted(v)


def change(id, data, by, pub, *, team=False, links=None, shown=None):
    """change the absence's dates and times in place, as plan_change works it out (data: dates, periods, why: an optional reason,
    at most 200). shown: dict(added, gone), the lesson keys of the preview the caller answered (refused, LOOKED, when the plan
    differs by now), or None for no check. A kept lesson keeps its cover and work; a lesson that goes has its cover ended
    (why, else CHANGED_WHY, by by) and its work files deleted when no lesson left lists them, and is kept in the gone list when
    it has a history; an added needed lesson one of the teacher's backups holds moves in with its whole cover (_take_over).
    data's ask: as plan_change takes it. The change is written down in changes (again: whether it asked the absent teacher to
    acknowledge again, which it does on a planned absence she had acknowledged when someone else adds a needed lesson;
    added_needed and gone_needed: the keys of the lessons added that need relief and of those gone that needed it; chosen: the
    dates and periods as the person chose them, plan_change's). Refused, writing nothing, as plan_change refuses, by whom
    _may_change refuses, NOTHING when nothing changes, and the plan's blocked when it is so. -> (the record, the plan)"""
    pub = _pub(pub)
    if not isinstance(data, dict): raise ValueError(WRONG)
    why = data.get("why") or ""
    if not isinstance(why, str): raise ValueError(WRONG)
    why = why.strip()
    if len(why) > 200: raise ValueError(WHY_LONG)
    if shown is not None:
        if not isinstance(shown, dict): raise ValueError(WRONG)
        shown = dict(added=_keys(shown.get("added")), gone=_keys(shown.get("gone")))
    from relief import fill as _fill
    with _LOCK:
        r = _editable(id)
        _may_change(r, by, team)
        records = all_records()
        p = plan_change(r, data, pub, records, links, _fill._when(_now()))
        if p["unchanged"]: raise ValueError(NOTHING)
        if p["blocked"]: raise ValueError(p["blocked"])
        added, gone = [x["key"] for x in p["added"]], [x["key"] for x in p["gone"]]
        if shown is not None and (shown["added"] != sorted(added) or shown["gone"] != sorted(gone)): raise ValueError(LOOKED)
        at = _now()
        before = dict(dates=list(r["dates"]), periods=r["periods"])
        drop = set(gone)
        new_lessons = [{k: v for k, v in x.items() if k != "backup_cover"} for x in p["added"]]      # the plan's word for the preview only
        r["lessons"] = sorted([x for x in r["lessons"] if not (isinstance(x, dict) and x.get("key") in drop)] + new_lessons,
                              key=lambda x: _order(x) if isinstance(x, dict) else ("", 0, ""))
        for x in p["gone"]: _gone(r, x, why or CHANGED_WHY, by)
        needed = [x for x in new_lessons if x["needed"]]
        backups = _take_over(_moving(records, r["teacher"], needed), r)
        r["dates"], r["periods"] = p["dates"], p["periods"]
        again = r.get("how") == "planned" and by != r["teacher"] and bool(needed) and bool(r.get("acknowledged"))
        r.setdefault("changes", []).append(dict(at=at, by=by, why=why, dates=list(p["dates"]), periods=p["periods"], before=before,
                                                added=added, gone=gone, again=again, chosen=p["chosen"],
                                                added_needed=[x["key"] for x in needed if x["needed"]], gone_needed=[x["key"] for x in p["gone"] if x.get("needed")]))
        r["changed_at"] = at
        if again: r["acknowledged"] = None
        _save(r)
        for o in backups: _save(o)      # after the absence: a lesson is never left in neither
        still = {f.get("id") for x in r["lessons"] if isinstance(x, dict) for f in (x.get("work") or {}).get("files") or [] if isinstance(f, dict)}
        for x in p["gone"]:
            for f in (x.get("work") or {}).get("files") or []:
                if isinstance(f, dict) and f.get("id") not in still: _files.delete(r["id"], f.get("id"))
    return r, p


def _gone(r, x, why, by="app"):
    """lesson x leaving absence r (a backup's sync, or a change by by): its cover ends (the relief written down as dropped by
    by), and it is kept in r["gone"] when there is anything to keep"""
    if not isinstance(x.get("parts") or [], list): return
    now = _now()
    _cover.clear(r, x, by, why, now)
    if not any(c.get("history") for c in [x] + list(x.get("parts") or [])): return
    r.setdefault("gone", []).append(dict({k: v for k, v in x.items() if k != "work"}, gone=dict(at=now, why=why)))


def exams_records(source_id) -> list:
    """the backups of one schedule that are not cancelled"""
    return [r for r in all_records() if not r.get("cancelled") and isinstance(r.get("exams"), dict) and r["exams"].get("id") == source_id]


def _editable(id):
    r = load(id)
    if r is None: raise ValueError(WRONG)
    if r.get("cancelled"): raise ValueError(CANCELLED)
    return r


def _lesson(r, key):
    for x in r["lessons"]:
        if x["key"] == key: return x
    raise ValueError(CHANGED)


def _owner(r, by):
    return by == r["teacher"] or (r["how"] == "planned" and by == r["by"])


def _past(x):
    """refuse a change to a lesson dated before today (the school's date)"""
    if datetime.date.fromisoformat(x["date"]) < _lessons.today(): raise ValueError(PAST_LESSON)


def _ids(v):
    """a list of file ids (strings), or WRONG"""
    if not isinstance(v, list) or len(v) > 50 or not all(isinstance(f, str) for f in v): raise ValueError(WRONG)
    return set(v)


def acknowledge(id, by):
    with _LOCK:
        r = _editable(id)
        if by != r["teacher"] or r["how"] != "planned": raise ValueError(f"Only {r['teacher']} can acknowledge this.")
        if r["acknowledged"]: raise ValueError(ACKED)
        r["acknowledged"] = dict(at=_now())
        _save(r)
    return r


def set_work(id, key, work, by):
    """work = {text, link, files: [{id, name}], known: [the file ids on the lesson when the caller's page read it]}; a file on
    the lesson now that is not in known (someone else added it meanwhile) is kept; a file deleted is one the caller knew,
    took off, and no lesson of the absence lists any more"""
    if not isinstance(work, dict) or not isinstance(work.get("files"), list): raise ValueError(WRONG)
    known = _ids(work.get("known"))
    return _change_work(id, key, by, lambda now: (work, known))


def add_file(id, key, f, by):
    """the file f (as files.save gives it) added to the lesson's work as it is by then; refused as set_work refuses"""
    return _change_work(id, key, by, lambda now: (dict(now, files=now["files"] + [f]), {o["id"] for o in now["files"]}))


def _change_work(id, key, by, make):
    """the lesson's work is set to make(what it is now)'s: (the work, the file ids its maker knew)"""
    with _LOCK:
        r = _editable(id)
        if not _owner(r, by): raise ValueError(NOT_YOURS)
        x = _lesson(r, key)
        _past(x)
        work, known = make(x["work"])
        w = _check_work(work)
        if len(w["files"]) > _files.PER_LESSON: raise ValueError(TOO_MANY)
        kept = []
        for f in w["files"]:
            fid = f.get("id") if isinstance(f, dict) else f
            p = _files.path(id, fid)
            if not p: raise ValueError(CHANGED)
            if fid in [k["id"] for k in kept]: continue
            old = next((o for o in x["work"]["files"] if o["id"] == fid), None)
            name = old["name"] if old else _files.clean_name(f.get("name") if isinstance(f, dict) else "")
            ext = os.path.splitext(p)[1]      # the name always ends with the stored file's own extension
            kept.append(dict(id=fid, name=name if name.lower().endswith(ext.lower()) else _files.fit(name, ext), size=os.path.getsize(p)))
        sent = {k["id"] for k in kept}
        kept += [o for o in x["work"]["files"] if o["id"] not in known and o["id"] not in sent]
        if len(kept) > _files.PER_LESSON: raise ValueError(TOO_MANY)
        before = {o["id"] for o in x["work"]["files"]}
        x["work"] = dict(text=w["text"], link=w["link"], files=kept)
        _save(r)
        still = {o["id"] for l in r["lessons"] for o in l["work"]["files"]}
        for fid in before - still: _files.delete(id, fid)
    return r


def _may_change(r, by, team):
    """the absent teacher, its planner, or (team: the caller has relief.team, asked by relief/web.py through has) the relief team"""
    if not _owner(r, by) and not team: raise ValueError(NOT_YOURS)


def _over(pub, x, now):
    """the lesson's last period has ended by now (a date-time; hours.ends): never for a lesson of a later day than today (the
    school's), as _started"""
    from relief import hours as _hours
    return datetime.date.fromisoformat(str(x["date"])) <= _lessons.today() and now >= _hours.ends(_pub(pub), x, x)


def _not_over(pub, x):
    """refuse a step on a lesson of today that is over (OVER)"""
    from relief import fill as _fill
    if _over(pub, x, _fill._when(_now())): raise ValueError(OVER)


def not_needed(id, key, why, by, *, team=False, pub=None):
    """the lesson's relief is not needed (why: optional, at most 200); refused once it is over (OVER)"""
    why = why.strip() if isinstance(why, str) else ""
    with _LOCK:
        r = _editable(id)
        _may_change(r, by, team)
        x = _lesson(r, key)
        _past(x)
        _not_over(pub, x)
        if len(why) > 200: raise ValueError(WHY_LONG)
        _cover.clear(r, x, by, why, _now())       # its relief, pick, approval, acknowledgement and request to change end
        x["needed"], x["not_needed"], x["relief"], x["relief_by"] = False, dict(by=by, why=why, at=_now()), None, None
        _save(r)
    return r


def set_self_study(id, key, by, *, team=False, pub=None, may=None):
    """no relief teacher: the class works on its own, and the lesson stays on the day's list, saying so. As not_needed (its relief
    ends); needed_again undoes it. For the relief team (team), else for whoever may choose its relief teacher (_refuse, may as in
    choose)"""
    with _LOCK:
        r = _editable(id)
        x = _lesson(r, key)
        if not team: _refuse(r, x, by, may)
        _past(x)
        _not_over(pub, x)
        if self_study(x): return r                 # already: nobody is told twice
        now = _now()
        _cover.clear(r, x, by, SELF_STUDY, now)
        x["needed"], x["not_needed"], x["relief"], x["relief_by"] = False, dict(by=by, why=SELF_STUDY, at=now, self_study=True), None, None
        _save(r)
    return r


def needed_again(id, key, by, *, team=False, pub=None, may=None):
    """the lesson needs relief again (one the app marked, a co-teacher being there, too); refused once it is over (OVER).
    may(r, x): by may take self-study off it (heads.Who.may_undo)"""
    with _LOCK:
        r = _editable(id)
        x = _lesson(r, key)
        if not (may is not None and self_study(x) and may(r, x)): _may_change(r, by, team)
        _past(x)
        _not_over(pub, x)
        _no_overlap([o for o in all_records() if o["id"] != r["id"]], r["teacher"], [x])
        x["needed"], x["not_needed"], x["needed_at"] = True, None, dict(by=by, at=_now())      # needed_at: since when again (relief/headtell.py)
        _save(r)
    return r


def _started(pub, x, now):
    """the lesson's first period has begun by now (a date-time); never for a lesson of a later day than today (the school's)"""
    from relief import hours as _hours     # hours imports fill, which imports cover and this module: read when called
    return datetime.date.fromisoformat(str(x["date"])) <= _lessons.today() and now >= _hours.starts(pub, x, x)


def before_its_day(r, x) -> bool:
    """the lesson's own day has not come: from then on only the relief team chooses"""
    return str(x["date"])[:10] > _lessons.today().isoformat()


def nobody_yet(r, x) -> bool:
    """nobody is approved for lesson x or a part of it (a waiting pick is nobody yet)"""
    return all(_cover.state(r, x, c) in ("open", "waiting", "cancelled") for c in _cover.covers(x))


def _theirs(r, x, by):
    """nobody is approved for lesson x, or it is still by's own approved choice (cover.planned_by)"""
    return _cover.planned_by(x) == by or nobody_yet(r, x)


def _refuse(r, x, by, may=None):
    """refuses by choosing for lesson x: one approved by somebody else (APPROVED_ALREADY), and one may(r, x) says no to
    (relief/heads.py's Who.may_assign; the caller has said by now that by is one of its heads), which is its own day's (DAY_OF)"""
    if not _theirs(r, x, by): raise ValueError(APPROVED_ALREADY)
    if not (may or before_its_day)(r, x): raise ValueError(NOT_YOURS if before_its_day(r, x) else DAY_OF)


def may_choose_again(r, x, me, pub, may=None) -> bool:
    """me may choose (or choose again) the relief teacher of lesson x of record r: one lesson, not split, needed, not started,
    nobody approved for it yet or it is still me's own choice, and may(r, x) (as in choose)"""
    try:
        if r.get("cancelled") or x.get("parts") or not x.get("needed") or not _theirs(r, x, me) or not (may or before_its_day)(r, x): return False
        if datetime.date.fromisoformat(str(x["date"])) < _lessons.today(): return False
        from relief import fill as _fill
        return not _started(pub, x, _fill._when(_now()))
    except (KeyError, TypeError, ValueError): return False


def choose(id, key, relief_name, by, pub, links=None, combine=False, may=None):
    """a head's choice; relief_name None or "" takes it off; the caller checks that by is one of its heads or on the relief
    team, and may(r, x) says so again of the record as it is now (Who.may_assign; without it, before the lesson's day). It is final: approved and sent out at once by the head (cover.chose), on a teacher's own request, a planned
    absence and a backup alike. Only the absent person's own choice is not (nobody has the final word on their own cover): it is
    a pick waiting for the relief team, with no approval, send out, acknowledgement or request to change left on it. Allowed while
    nobody is approved for the lesson, or while it is still by's own choice (cover.planned_by), else APPROVED_ALREADY: it is
    changed on the team's Today's Relief Assignments tab (choosing their own choice again changes nothing, so nobody is told
    twice). On the lesson's own day only the relief team chooses, else DAY_OF. Refused once the team has split the lesson (IS_SPLIT) and once its first period has
    begun (STARTED). Taking an approved choice off writes it down as dropped and the cover goes back to open, for the AI to pick
    and the team to approve. A lesson an approved exam or event stops (links.stopped) gets no relief teacher (taking one off
    still works). combine: relief_name teaches another class then and takes this one in with it (_can_take)"""
    pub = _pub(pub)
    with _LOCK:
        r = _editable(id)
        x = _lesson(r, key)
        _past(x)
        if not x["needed"]: raise ValueError(NO_NEED)
        if x.get("parts"): raise ValueError(IS_SPLIT)
        _refuse(r, x, by, may)
        from relief import fill as _fill
        if _started(pub, x, _fill._when(_now())): raise ValueError(STARTED)
        stopped = links.stopped(x) if links is not None and relief_name else ""
        if stopped: raise ValueError(f"This lesson is not happening: {stopped}.")
        now = _now()
        if not relief_name:
            if x.get("relief"):
                _cover._settle(r, x)
                for gone in _cover.booked(x): _cover._log(x, "dropped", gone, by, now)
            x.update(_cover.OPEN)
        else:
            settings = _settings.load(pub)
            if relief_name == x.get("relief") and x.get("approved"): settings = dict(settings, left_out=[])       # theirs already: it stays (cover.holds)
            co = _can_take(pub, settings, all_records(), dict(x, date=datetime.date.fromisoformat(x["date"])), r["teacher"], relief_name, combine, links)
            if by != r["teacher"]:
                if relief_name == x.get("relief") and _cover.planned_by(x) == by and co == (x.get("combined") or None): return r    # chosen already: nothing new to tell
                _cover.chose(r, x, x, relief_name, by, now, co)
                _save(r)
                return r
            if x.get("relief"):
                _cover._settle(r, x)
                if x["relief"] != relief_name: _cover._log(x, "dropped", x["relief"], by, now)   # the waiting pick it replaces
            pick = dict(who=relief_name, by="planner", reason=_cover.PLANNED.format(by=by, date=_say(datetime.date.fromisoformat(now[:10]))), at=now)
            x.update(_cover.OPEN)            # a waiting pick: no approval, send out, acknowledgement or request to change of another stays on it
            x["relief"], x["relief_by"], x["pick"], x["combined"] = relief_name, by, pick, co
            x.pop("ntl", None)
            _cover._log(x, "pick", relief_name, "planner", now, pick["reason"])
        _save(r)
    return r


def set_ntl(id, keys, on, by, pub, may=None):
    """NTL (non teaching relief): the lessons with these keys are left to the relief team and the AI, which then does not wait to
    pick for them (fill.waits_until), or (on False) are not any more; one refused changes none. As choose, by whoever may choose
    (may) before the lesson's day, and only while nobody is approved, by's own choice too (APPROVED_ALREADY). The mark is the
    lesson's own, ntl: dict(by, at): choosing somebody, not needed, self-study and a cancel take it off (cover.chose, clear), a
    waiting pick and a change of the request's dates that keeps the lesson do not"""
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys) or not isinstance(on, bool): raise ValueError(WRONG)
    with _LOCK:
        r = _editable(id)
        lessons = [_lesson(r, k) for k in dict.fromkeys(keys)]
        for x in lessons:
            _past(x)
            if not x["needed"]: raise ValueError(NO_NEED)
            if not nobody_yet(r, x): raise ValueError(APPROVED_ALREADY)
            _refuse(r, x, by, may)
        now, new = _now(), [x for x in lessons if bool(x.get("ntl")) != on]
        for x in new:
            if on: x["ntl"] = dict(by=by, at=now)
            else: x.pop("ntl", None)
        if new: _save(r)
    return r


def cancel(id, why, by, *, team=False):
    """refused once every date of the absence is before today; an absence with a date still to come is cancelled whole"""
    why = why.strip() if isinstance(why, str) else ""
    with _LOCK:
        r = _editable(id)
        _may_change(r, by, team)
        if all(datetime.date.fromisoformat(d) < _lessons.today() for d in r["dates"]): raise ValueError(PAST_ABSENCE)
        if not 1 <= len(why) <= 200: raise ValueError(SAY_WHY)
        now, today = _now(), _lessons.today()
        r["cancelled"] = dict(at=now, by=by, why=why)
        for x in r["lessons"]:                   # the reliefs still to come end; a lesson before today keeps what it had
            if datetime.date.fromisoformat(x["date"]) >= today: _cover.clear(r, x, by, why, now)
        _save(r)
    return r


def matches_now(record, pub, cal):
    """the record with each lesson marked changed when the teacher no longer has it on the published timetable; a lesson
    dated before today is not read again (changed False): it is history, and All Relief Requests stays quick over a year of records"""
    today, out = _lessons.today(), dict(record)
    out["lessons"] = [dict(x, changed=datetime.date.fromisoformat(x["date"]) >= today and not _lessons.still_there(pub, cal, record["teacher"], x))
                      for x in record["lessons"]]
    return out
