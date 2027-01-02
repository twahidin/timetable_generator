"""Where things live: the committee's saved setup, its earlier copies and the published timetable, all under DATA_DIR
(a Railway volume, so they survive redeploys)."""
import collections, copy, csv, datetime, io, json, os, pickle, shutil, sys, threading, time
from ttgen.export import model_from_files, export_all, LOOK
import sync, nonames
from ttgen.database import is_db
from ttgen import parents
from access import personal_code, personal_codes_on, norm

HERE = os.path.dirname(os.path.abspath(__file__))

def _data_dir():
    d = os.environ.get("DATA_DIR") or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or os.path.join(HERE, "data")
    os.makedirs(d, exist_ok=True)
    return d

DATA = _data_dir()
PUB = os.path.join(DATA, "published")
RUNS = os.path.join(DATA, "runs")
HIST = os.path.join(DATA, "setup_history")   # earlier saves of the setup, to restore from
os.makedirs(RUNS, exist_ok=True)
KEEP_SAVES = 48
_lock = threading.Lock()
_publishing = threading.Lock()   # one publish at a time: each writes the same folder before swapping it in
_remaking = threading.Lock()     # one remake of the files to download at a time (remake_files); never taken by a publish or a student update
_turns = dict(publish=0, swap=0)  # how many publishes and model swaps this process has made (precise: published_at and students_at are to the minute)

def now():
    return datetime.datetime.now().astimezone().strftime("%d %b %Y, %H:%M")

def on_railway():
    """Railway documents RAILWAY_ENVIRONMENT_NAME and _ID; RAILWAY_ENVIRONMENT is the older name"""
    return any(os.environ.get(k) for k in ("RAILWAY_ENVIRONMENT_NAME", "RAILWAY_ENVIRONMENT_ID", "RAILWAY_ENVIRONMENT"))

def on_volume():
    """False when running on Railway without a volume (everything is lost on the next deploy)"""
    return not (on_railway() and not (os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or os.environ.get("DATA_DIR")))

def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)

def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return default

# ------------------------------------------------------------------------------------------------ the shared setup
# One setup, one version number, one change log, all in this process (one gunicorn worker) and guarded by _setup_lock.
# setup.json holds saved_at, ts, v, replaced_v and the spec; the log is lost on a restart, which makes every browser
# fetch the setup again.
_setup_lock = threading.RLock()
_setup = {}                                   # the cached record; empty = not loaded (or no setup yet)
_log = collections.deque(maxlen=400)          # dict(v, client, ops), contiguous versions ending at _setup["v"]
_present = {}                                 # client -> when it was last seen
_last_point = [0.0]                           # when the newest restore point was taken
POINT_EVERY = 600                             # seconds between restore points while people work
BIG_DELETE = 20                               # rows deleted in one change that earn a restore point
BIG_TEACHERS = 10                             # teacher adds and edits in one change (an uploaded list) that earn one
SETUP_FILE = os.path.join(DATA, "setup.json")

def _write_setup():
    write_json(SETUP_FILE, {k: _setup[k] for k in ("saved_at", "ts", "v", "replaced_v", "spec")})

def _stamp():
    _setup.update(saved_at=now(), ts=datetime.datetime.now().timestamp())

def _load():
    """the cached record, read from disk the first time. Rows saved before versions get an _id and a first version."""
    if _setup: return _setup
    x = read_json(SETUP_FILE)
    if not x or not x.get("spec"): return _setup
    _setup.update(spec=x["spec"], saved_at=x.get("saved_at"), ts=x.get("ts") or 0, v=x.get("v") or 0, replaced_v=x.get("replaced_v") or 0)
    fixed = sync.ensure_ids(_setup["spec"]) | bool(nonames.strip_spec(_setup["spec"]))   # a setup saved before: no student name stays on the disk
    if parents.derive(_setup["spec"]) or fixed or not _setup["v"]:    # a made row's id needs the class's and the subject's ids
        _setup["v"] += 1
        _write_setup()
    _log.clear()
    return _setup

def _points():
    return sorted((f for f in os.listdir(HIST) if f.endswith(".json")), key=lambda f: int(f[:-5]) if f[:-5].isdigit() else 0) if os.path.isdir(HIST) else []

def restore_point(why, by=None):
    """keep a copy of the setup as it is now, to go back to (the last KEEP_SAVES of them)"""
    with _setup_lock:
        cur = _load()
        if not cur: return
        os.makedirs(HIST, exist_ok=True)
        t = datetime.datetime.now().timestamp(); name = int(t * 1000)
        while os.path.exists(os.path.join(HIST, f"{name}.json")): name += 1
        write_json(os.path.join(HIST, f"{name}.json"), dict(what=why, saved_at=now(), ts=t, v=cur["v"], spec=cur["spec"], who=(by or {}).get("as") or "Unknown"))
        _last_point[0] = t
        for f in _points()[:-KEEP_SAVES]: os.remove(os.path.join(HIST, f))

def _copy(rec):
    return dict(spec=copy.deepcopy(rec.get("spec")), saved_at=rec.get("saved_at"), ts=rec.get("ts") or 0, v=rec.get("v") or 0)

def setup_record():
    with _setup_lock: return _copy(_load())

def _strip(x):
    if isinstance(x, dict): return {k: _strip(v) for k, v in x.items() if not str(k).startswith("_") and k != "config_id" and not (k in ("choices", "study_periods") and v == [])}   # no choices, or no study periods, is the same as none saved
    if isinstance(x, list): return [_strip(i) for i in x]
    return x

def config_id(spec):
    """the setup's version as the workbook carries it: v<N>, with + when the spec differs from the saved one"""
    r = setup_record()
    return f"v{r['v']}" + ("+" if sync._canon(_strip(spec)) != sync._canon(_strip(r["spec"])) else "")

def load_setup():
    r = setup_record()
    return (r["spec"], r["saved_at"]) if r["spec"] else (None, None)

def replace_setup(spec, why, by=None):
    """the whole setup replaced (a save of everything, an imported workbook, a restore): everyone fetches it again"""
    with _setup_lock:
        n = nonames.no_id(spec)
        if n: raise ValueError(nonames.no_id_text(n))   # nothing is changed: not even a restore point
        nonames.strip_spec(spec)
        if _load(): restore_point("Before: " + why, by)
        sync.ensure_ids(spec); parents.derive(spec)
        _setup.update(spec=spec, v=_setup.get("v", 0) + 1)
        _setup["replaced_v"] = _setup["v"]
        _stamp(); _log.clear(); _write_setup()
        _record([dict(kind="setup-replaced", v=_setup["v"], text=why, where="Setup", **_by(by))])
        return dict(v=_setup["v"], saved_at=_setup["saved_at"])

def _by(by):
    import history
    return by or history.by_of(None, "?")

def _warn(e):
    print("warning: the history could not be written (" + type(e).__name__ + ")", file=sys.stderr)

def _record(entries):
    """write history entries; a failure here never stops the setup change that is already made"""
    try:
        import history
        history.add_many(entries)
    except Exception as e:
        _warn(e)

def save_setup(spec):
    return replace_setup(spec, "Saved")

def _refused_entries(spec, ops, refused, by, v):
    """one kind-"setup-refused" entry per refused operation, with the sentence shown and what it was about (its row's
    label, departments and a line of text, judged on spec: the setup as it was, before anything of this change)"""
    import history
    out = []
    for i, why in refused:
        try: op = ops[i]
        except (IndexError, TypeError): continue
        about = history.refused_about(spec, op) if isinstance(op, list) and op else dict(label=None, depts=[], text="Refused", where="Setup")
        out.append(dict(kind="setup-refused", v=v, op=copy.deepcopy(op), why=why, **about, **by))
    return out

def _risky(ops):
    dels = [o for o in ops if isinstance(o, list) and o and o[0] == "del"]
    edits = [o for o in ops if isinstance(o, list) and len(o) > 1 and o[0] in ("add", "set", "merge") and o[1] == "teachers"]
    return len(dels) > BIG_DELETE or any(len(o) > 1 and o[1] == "teachers" for o in dels) or len(edits) >= BIG_TEACHERS

def _student_ids(ops):
    """the distinct _ids of the student rows the operations name, in order"""
    out = []
    for op in ops:
        if not (isinstance(op, list) and len(op) > 2 and op[1] == "students"): continue
        i = op[2].get("_id") if op[0] == "add" and isinstance(op[2], dict) else op[2] if op[0] in ("set", "merge", "del") else None
        if isinstance(i, str) and i and i not in out: out.append(i)
    return out

def _unnamed(ops):
    """(the operations with no student name, and for each the index of the operation it came from): an operation that only
    set a student's name is dropped, so the indexes after it move"""
    kept, at = [], []
    for i, op in enumerate(ops):
        out = nonames.strip_ops([op]) if isinstance(op, list) else [op]
        kept += out; at += [i] * len(out)
    return kept, at

def _needs_id(op):
    """an add of a student row, or a set of a student's id, that leaves the Student ID empty (after trimming)"""
    if not (isinstance(op, list) and len(op) > 2 and op[1] == "students"): return False
    if op[0] == "add": return isinstance(op[2], dict) and not str(op[2].get("id") or "").strip()
    return op[0] == "set" and len(op) > 4 and op[3] == "id" and not str(op[4] if op[4] is not None else "").strip()

class Refused(Exception):
    """a change the caller's check turned down; the message is a sentence for the person"""

class Replaced(Exception):
    """the whole setup was replaced after the version the change was made on: it is not applied"""

def apply_changes(ops, client, check=None, since=None, filter=None, by=None, tag=None, told=None):
    """apply a change to the current setup; returns (the new version, refused).
    check(spec, ops) runs on the setup held under the lock: a sentence back raises Refused and nothing is applied.
    filter(spec, ops) -> (allowed, refused) also runs under the lock: only the allowed operations are applied (one
    version, one log entry holding just them; none when nothing is allowed) and refused, [(index in ops, sentence)], is
    handed back for the caller to report.
    since: the version the change was made on; when the setup was replaced after it, Replaced is raised and nothing
    is applied (the change belongs to a setup that is gone)
    tag: a dict added to each kind-"setup" entry of the applied operations (not to refused entries or the app's follow-ups)
    told: a dict that, when operations were applied, gets the batch id ("batch") and the student rows they named
    ("students": [(before, after)], deep copies; None for a row added or deleted)"""
    ops, at = _unnamed(ops)    # no student name goes into the log, the history or a refused line; `at` maps back to the caller's indexes
    with _setup_lock:
        cur = _load()
        if not cur: raise LookupError("no setup")
        if since is not None and since < cur.get("replaced_v", 0): raise Replaced()
        if check:
            why = check(cur["spec"], ops)
            if why: raise Refused(why)
        all_ops = ops
        keep = [i for i, op in enumerate(ops) if not _needs_id(op)]
        refused = [(i, nonames.NEED_ID) for i in range(len(ops)) if i not in keep]
        ops = [all_ops[i] for i in keep]
        if filter:
            ops, more = filter(cur["spec"], ops)
            refused = sorted(refused + [(keep[i], why) for i, why in more])
        by = _by(by)
        if not ops:
            _record(_refused_entries(cur["spec"], all_ops, refused, by, cur["v"]))
            return cur["v"], [(at[i], why) for i, why in refused], None
        import history
        if datetime.datetime.now().timestamp() - _last_point[0] > POINT_EVERY or _risky(ops): restore_point("While working", history.by_of(None, "app"))   # taken by the app itself
        batch = "b" + os.urandom(4).hex()
        try: entries = history.setup_entries(copy.deepcopy(cur["spec"]), ops, by, batch, cur["v"] + 1)
        except Exception as e: entries = []; _warn(e)
        if tag:
            for e in entries: e.update(copy.deepcopy(tag))
        entries += _refused_entries(cur["spec"], all_ops, refused, by, cur["v"] + 1)   # before the change is applied
        named = _student_ids(ops) if told is not None else []
        was = {r.get("_id"): r for r in copy.deepcopy(cur["spec"].get("students") or []) if isinstance(r, dict)} if named else {}
        sync.apply(cur["spec"], ops)
        if told is not None:
            now_rows = {r.get("_id"): r for r in cur["spec"].get("students") or [] if isinstance(r, dict)}
            pairs = [(was.get(i), copy.deepcopy(now_rows.get(i))) for i in named]
            told.update(batch=batch, students=[p for p in pairs if p != (None, None)])
        cur["v"] += 1
        _log.append(dict(v=cur["v"], client=client, ops=ops))
        # the net for a stale or second tab, a head's tab and whole setups: put the Class Parents' lessons right and log it
        # under another client id, so every browser (the sender too: changes_since skips only its own id) is told
        mine = cur["v"]    # the version of the caller's own ops: the sender applies what came before it first and what came after it last
        sp = cur["spec"]
        if (sp.get("school") or {}).get("parents_subjects") or any(r.get("by_hand") for r in sp.get("lessons") or []):    # nothing to derive for a school not using it
            before = copy.deepcopy(sp)
            if parents.derive(sp):
                cur["v"] += 1
                pops = sync.diff(before, sp)
                _log.append(dict(v=cur["v"], client="parents", ops=pops))
                try:
                    for e in history.setup_entries(before, pops, history.by_of(None, "app"), batch, cur["v"]):
                        entries.append(dict(e, kind="app", **{"as": "The app"}, via="app", follows=batch))
                except Exception as e: _warn(e)
        _stamp(); _write_setup()
        _record(entries)
        return cur["v"], [(at[i], why) for i, why in refused], mine

def changes_since(since, client, upto=None):
    """what other clients changed after version since; a reset when the log no longer reaches back that far.
    upto stops at a version (the caller's own change), so nothing after it is skipped later."""
    with _setup_lock:
        cur = _load(); v = cur.get("v", 0) if upto is None else upto
        if since >= v and since <= cur.get("v", 0): return dict(v=v, patches=[])
        if since > cur.get("v", 0) or not _log or _log[0]["v"] > since + 1:
            return dict(v=v, reset=True, replaced=cur.get("replaced_v", 0) > since)
        return dict(v=v, patches=[dict(v=e["v"], ops=e["ops"]) for e in _log if since < e["v"] <= v and e["client"] != client])

def copies():
    """the restore points, newest first (the copies themselves stay on disk)"""
    with _setup_lock:
        out = []
        for f in reversed(_points()):
            x = read_json(os.path.join(HIST, f)) or {}
            if x.get("spec"): out.append(dict(id=f"save-{f[:-5]}", what=x.get("what") or "Saved", when=x.get("saved_at"), who=x.get("who") or "Unknown"))
        return out

def restore(copy_id, by=None):
    with _setup_lock:
        f = os.path.join(HIST, copy_id[5:] + ".json") if copy_id.startswith("save-") and copy_id[5:].isdigit() else None
        x = read_json(f) if f else None
        if not x or not x.get("spec"): raise KeyError(copy_id)
        return replace_setup(x["spec"], "Restored " + (x.get("saved_at") or "an earlier copy"), by)

def seen(client):
    """note this client as here now; how many others were seen in the last 20 seconds"""
    with _setup_lock:
        t = time.time()
        for k in [k for k, w in _present.items() if t - w > 20]: del _present[k]
        _present[client] = t
        return len(_present) - 1

def past_setups():
    """earlier copies of the setup, newest first: the restore points kept in HIST, and the copies an earlier version of
    the app kept with each Generate run (RUNS is no longer written)"""
    out = []
    for f in _points():
        x = read_json(os.path.join(HIST, f)) or {}
        if x.get("spec"): out.append(dict(id=f"save-{f[:-5]}", what=x.get("what") or "Saved", when=x.get("saved_at"), ts=x.get("ts") or 0, spec=x["spec"]))
    for d in os.listdir(RUNS):
        w, st = os.path.join(RUNS, d, "work.json"), read_json(os.path.join(RUNS, d, "state.json")) or {}
        spec = read_json(w) if os.path.exists(w) else None
        if spec and spec.get("school"): out.append(dict(id=f"run-{d}", what="Generate", when=st.get("started"), ts=os.path.getmtime(w), spec=spec))
    return sorted(out, key=lambda x: -x["ts"])

_cache = dict(stamp=None, value=None)

def _frames(e) -> str:
    """where an exception came from, for a log line: each frame of its traceback as "file:line function" (the file's name only,
    never its folder), joined with " < " from the call that raised outward. Never the exception's message, which may hold a name"""
    import traceback
    return " < ".join("%s:%d %s" % (os.path.basename(f.filename), f.lineno, f.name) for f in reversed(traceback.extract_tb(e.__traceback__)))

class Timetables(dict):
    """the published timetables. It is the main timetable's dict (its keys hold the very meta, model, codes and views
    objects, so a reader of the main timetable reads it as before) and answers .on(date): the main timetable with the
    approved special timetables (copies) and the one-day room changes (rooms: dayrooms.active) laid on the calendar week holding
    the date, cal being the school calendar"""
    def __init__(self, main, copies=(), cal=None, rooms=()):
        super().__init__(main)
        self.main, self.copies, self.cal, self.rooms = main, list(copies), cal, list(rooms)
        self._weeks = {}     # a week's Monday (ISO) -> the timetable laid on it, made the first time it is asked for
        self._unlaid = set()   # the Mondays of the weeks that could not be laid: they show the main timetable (unlaid)
        self._plain = None

    def on(self, date):
        """the timetable in use on date (a datetime.date or an ISO string): the main one, or its week with the special
        timetables laid on (one object per week, laid once). A fault while laying a week gives that week the main timetable,
        with one WARNING line (no data in it) and the week marked (unlaid): a page never fails because of a special timetable"""
        if not (self.copies or self.rooms) or not (self.cal or {}).get("terms"): return self.main
        import dayrooms
        from specials import overlay     # here, not at the top: specials.overlay reaches this module through specials.rules
        key = overlay.week_of(date)[0].isoformat()
        got = self._weeks.get(key)
        if got is None:
            try: laid = dayrooms.lay(overlay.lay_on(self.main, self.copies, self.cal, date), self.rooms, self.cal, date)
            except Exception as e:
                if key not in self._unlaid:
                    print(f"WARNING: a special timetable could not be laid on a week, which shows the main timetable ({type(e).__name__} at {_frames(e)})", file=sys.stderr, flush=True)
                self._unlaid.add(key)     # marked before it is kept: no reader sees the week kept as main and not marked
                laid = self.main
            got = self._weeks.setdefault(key, laid)    # two requests laying one week at once keep the same object
        return got

    def plain(self):
        """these timetables without their special timetables (the one-day room changes stay): for someone who asks to see the main
        timetable. One object, so the weeks and the pages made from it are kept"""
        if not self.copies: return self
        if self._plain is None: self._plain = Timetables(self.main, (), self.cal, self.rooms)
        return self._plain

    def unlaid(self, date) -> bool:
        """True when date's week could not be laid (on() gave it the main timetable after a fault); False with nothing to lay"""
        if not (self.copies or self.rooms) or not (self.cal or {}).get("terms"): return False
        from specials import overlay
        self.on(date)
        return overlay.week_of(date)[0].isoformat() in self._unlaid

def at(pub, date):
    """the timetable in use on date: pub.on(date) for a Timetables; anything else (a plain dict, None) as it is"""
    return pub.on(date) if isinstance(pub, Timetables) else pub

def unlaid(pub, date) -> bool:
    """True when the special timetables could not be laid on date's week, so it shows the main timetable (Timetables.unlaid);
    False for anything else (a plain dict, None)"""
    return isinstance(pub, Timetables) and pub.unlaid(date)

def _mtime(path):
    try: return os.stat(path).st_mtime_ns
    except OSError: return None

STUDENT_NOTE = os.path.join(DATA, "student_note.json")   # apart from the setup: an uploaded workbook never wipes it, a change needs no publish
NOTE_WORDS = ("Students who do not attend MTL lessons in school (including students exempted from MTL, students taking NTIL and MTL-in-lieu) "
              "will have self-study periods during the scheduled MTL lessons.")   # until an admin saves their own words
NOTE_MOST = 600
NOTE_LONG = f"The note can have {NOTE_MOST} characters at most."

def student_note():
    """the note under class and student timetables: the words saved on the Settings tab, "" when they were cleared"""
    text = (read_json(STUDENT_NOTE, None) or {}).get("text")
    return text if isinstance(text, str) else NOTE_WORDS

def save_student_note(text):
    """the note as kept: one paragraph, without a "Note:" typed in front (the pages write it). ValueError when it is too long"""
    text = " ".join("".join(ch if ch.isprintable() else " " for ch in text).split())
    if text[:5].lower() == "note:": text = text[5:].strip()
    if len(text) > NOTE_MOST: raise ValueError(NOTE_LONG)
    with _lock: write_json(STUDENT_NOTE, dict(text=text))
    return text

def published():
    """the published timetables, or None when nothing is published: a Timetables, which is the main timetable's
    dict(meta, model, codes {normalised code: student id}, views) and answers .on(date); the same object while the main
    meta.json, the note under students' timetables, the special timetables' folder, the one-day room changes and the relief settings file
    (the calendar) are unchanged"""
    import dayrooms    # here, not at the top: it imports this module
    from specials import files as special_files    # here, not at the top: they reach this module through specials.rules
    from relief import settings as relief_settings   # relief imports this module
    meta_path = os.path.join(PUB, "meta.json")
    with _lock:                                   # both folder swaps hold _lock across their two renames: a whole folder is always seen
        if not os.path.exists(meta_path): return None
        meta_stamp = (os.path.getmtime(meta_path), _mtime(STUDENT_NOTE))   # a new note: the model carries it, so the pages are made again
        stamp = (meta_stamp, special_files.stamp(), _mtime(relief_settings.PATH), dayrooms.stamp())   # stat only: no file is read
        if _cache["stamp"] != stamp:
            old = _cache["value"]
            if old is not None and _cache.get("meta_stamp") == meta_stamp:
                main = old.main     # only a special timetable or the calendar changed: the main timetable, and the pages made from it, stay
            else:
                with open(os.path.join(PUB, "model.pkl"), "rb") as f: model = pickle.load(f)
                model["student_note"] = student_note()
                meta = read_json(meta_path, {})
                codes = {norm(personal_code(s["id"])): s["id"] for s in model["students"]} if personal_codes_on() else {}
                main = dict(meta=meta, model=model, codes=codes, views={})
            _cache["meta_stamp"] = meta_stamp
            _cache.update(stamp=stamp, value=Timetables(main, special_files.approved_copies(), relief_settings.calendar(main), rooms=dayrooms.active()))
        return _cache["value"]

def published_note(key, value):
    """one more key in the published timetable's meta.json (under the store's locks), the cache cleared; nothing when nothing is published"""
    meta_path = os.path.join(PUB, "meta.json")
    with _publishing, _lock:
        if not os.path.exists(meta_path): return
        meta = read_json(meta_path, None)
        if not isinstance(meta, dict): return
        meta[key] = value
        write_json(meta_path, meta)
        _cache.update(stamp=None, value=None)

def publish(setup_xlsx, timetable_path, run_id=None, source=None, log=print, spec=None, extra=None, edit=None):
    """export everything into a fresh folder, then swap it in so viewers never see a half-written timetable. The
    timetable is a workbook with a Lessons sheet or a timetable database; setup_xlsx may be None for a database this app
    or the skill made (it holds its setup). source names a timetable made outside the app (the file it came from).
    spec: the setup to check it against (the file's own setup then only lends its configuration id); extra: more for meta.json;
    edit: applied to the lessons read from the file (the draft's fixes)."""
    nonames.clean_files(setup_xlsx, timetable_path)   # the files copied into the folder lose their student names (a student with no ID: ValueError)
    with _publishing:
        tmp, old = PUB + ".new", PUB + ".old"
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        m = model_from_files(setup_xlsx, timetable_path, spec=spec, edit=edit); m["fixes"] = (extra or {}).get("fixes") or []; m["student_note"] = student_note()
        nonames.clean_model(m)   # the published model names a student by ID alone, and so do the files made from it
        log("Making the Excel workbook, the timetable finder, the PDFs and the timetable database...")
        out = export_all(m, tmp, log=lambda *a: None)
        if setup_xlsx: shutil.copy(setup_xlsx, os.path.join(tmp, "setup.xlsx"))
        shutil.copy(timetable_path, os.path.join(tmp, "timetable" + os.path.splitext(timetable_path)[1]))
        shutil.rmtree(os.path.join(tmp, "PDF", "Classes"), ignore_errors=True)   # single PDFs are in the zip and made on demand
        for k in ("Teachers", "Rooms", "Students"): shutil.rmtree(os.path.join(tmp, "PDF", k), ignore_errors=True)
        with open(os.path.join(tmp, "model.pkl"), "wb") as f: pickle.dump(m, f)
        files = dict(excel=os.path.basename(out["excel"]), html=os.path.basename(out["html"]), zip=os.path.basename(out["pdf_zip"]), db=os.path.basename(out["db"]),
                     books={os.path.basename(p).split(" - ")[0].lower(): os.path.relpath(p, tmp) for p in out["pdf_books"]})
        ch = m["checks"]
        write_json(os.path.join(tmp, "meta.json"), dict(published_at=now(), run=run_id, source=source, school=m["school"]["name"], timetable=m["school"]["timetable"],
                                                         ok=ch["ok"], problems=ch["problems"][:20], after_school=ch["after_school"],
                                                         classes=len(m["classes"]), students=len(m["students"]), lessons=ch["lessons"], files=files, files_look=LOOK, files_note=m["student_note"],
                                                         rule_report=m.get("rule_report") or [], choices_used=m.get("choices_used") or [],
                                                         choice_problems=m.get("choice_problems") or [],
                                                         config_id=str(((m.get("setup") or {}).get("school") or {}).get("config_id") or ""), **(extra or {})))
        with _lock:
            shutil.rmtree(old, ignore_errors=True)
            if os.path.exists(PUB): os.replace(PUB, old)
            os.replace(tmp, PUB)
            shutil.rmtree(old, ignore_errors=True)
            _cache.update(stamp=None, value=None)
            _turns["publish"] += 1
        return m

META_UNREADABLE = "The published meta.json could not be read."

def _published_meta(meta_path, need_at=False):
    """the published meta.json as a dict: FileNotFoundError when it is not there, ValueError when it cannot be read, is
    not a dict or (need_at) has no published_at; the messages carry nothing of the file"""
    if not os.path.exists(meta_path): raise FileNotFoundError("The published meta.json is not there.")
    try:
        with open(meta_path, encoding="utf-8") as f: meta = json.load(f)
    except (OSError, ValueError): meta = None
    if not isinstance(meta, dict) or need_at and not meta.get("published_at"): raise ValueError(META_UNREADABLE)
    return meta

def swap_model(model, **meta):
    """put a new model in the published folder in place of the old one, with meta laid over meta.json (the caller
    holds _publishing); nothing else in the folder changes. A meta.json that cannot be read is never written over:
    the error goes out and nothing is written"""
    meta_path = os.path.join(PUB, "meta.json")
    meta0 = _published_meta(meta_path)
    tmp, swapped = os.path.join(PUB, "model.pkl.tmp"), False
    try:
        nonames.clean_model(model)
        with open(tmp, "wb") as f: pickle.dump(model, f)
        os.replace(tmp, os.path.join(PUB, "model.pkl")); swapped = True
        write_json(meta_path, {**meta0, **meta})
    finally:
        if os.path.exists(tmp): os.remove(tmp)
        if swapped:                               # readers see the model on disk even when the meta write failed
            with _lock:
                _cache.update(stamp=None, value=None)
                _turns["swap"] += 1

def files_stale(meta):
    """true when the stored files are behind a student change or were made by an older look of the printouts or with another note under
    students' timetables"""
    return bool(meta.get("files_behind")) or meta.get("files_look") != LOOK or (meta.get("files_note") or "") != student_note()

def remake_files():
    """make the files to download again from the published model as it is now and swap them in as a publish does; None
    when nothing is published, True when the files are up to date (or a publish made its own meanwhile), False when a
    student change arrived while they were made (files_behind stays and the caller runs it again). The export runs with
    no lock held, so a student update never waits for it; only the copy and swap at the end take _publishing. If the
    export fails its folder is removed, files_behind is left as it was and the error goes out."""
    meta_path = os.path.join(PUB, "meta.json")
    with _remaking:
        with _lock:                               # a publish swaps folders under _lock: meta and model come from one folder
            turns = dict(_turns)                  # read first: a swap after this is seen at the end, never missed
            if not os.path.exists(meta_path): return None
            meta0 = _published_meta(meta_path, need_at=True)   # unreadable or with no published_at: stop, nothing written
            with open(os.path.join(PUB, "model.pkl"), "rb") as f: m = pickle.load(f)   # its own copy: export_all may change it
        old_pairs = nonames._pairs(m.get("students"))   # the names a legacy model holds, read before they are taken off: the kept timetable workbook is scrubbed with them
        legacy = nonames.clean_model(m) > 0       # a model published before names were left out: the files made from it, and its copy, are cleaned
        m["student_note"] = note = student_note()
        tmp, old = PUB + ".files", PUB + ".old"
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        try:
            out = export_all(m, tmp, log=lambda *a: None)
            shutil.rmtree(os.path.join(tmp, "PDF", "Classes"), ignore_errors=True)   # as publish: single PDFs are in the zip and made on demand
            for k in ("Teachers", "Rooms", "Students"): shutil.rmtree(os.path.join(tmp, "PDF", k), ignore_errors=True)
            files = dict(excel=os.path.basename(out["excel"]), html=os.path.basename(out["html"]), zip=os.path.basename(out["pdf_zip"]), db=os.path.basename(out["db"]),
                         books={os.path.basename(p).split(" - ")[0].lower(): os.path.relpath(p, tmp) for p in out["pdf_books"]})
            with _publishing:
                if not os.path.exists(meta_path): shutil.rmtree(tmp, ignore_errors=True); return None
                meta = _published_meta(meta_path, need_at=True)   # raised: the folder is removed below and nothing is written
                if _turns["publish"] != turns["publish"] or meta.get("published_at") != meta0.get("published_at"):
                    shutil.rmtree(tmp, ignore_errors=True); return True   # a publish made its own files
                for f in os.listdir(PUB):         # what the export does not make: the model, the setup and the timetable it was published from
                    if f in ("model.pkl", "setup.xlsx") or f.startswith("timetable."): shutil.copy(os.path.join(PUB, f), os.path.join(tmp, f))
                if legacy:                        # the copies are the old ones, with names: made clean here (the model may be newer than m, so it is read again)
                    for f in os.listdir(tmp):
                        if f == "setup.xlsx" or f.startswith("timetable."): (nonames.clean_db(os.path.join(tmp, f)) if is_db(os.path.join(tmp, f)) else nonames.clean_workbook(os.path.join(tmp, f), old_pairs))
                    with open(os.path.join(tmp, "model.pkl"), "rb") as f: newer = pickle.load(f)
                    nonames.clean_model(newer)
                    with open(os.path.join(tmp, "model.pkl"), "wb") as f: pickle.dump(newer, f)
                behind = _turns["swap"] != turns["swap"] or meta.get("students_at") != meta0.get("students_at") or student_note() != note
                write_json(os.path.join(tmp, "meta.json"), {**meta, "files": files, "files_at": now(), "files_behind": behind, "files_look": LOOK, "files_note": note})
                with _lock:
                    shutil.rmtree(old, ignore_errors=True)
                    os.replace(PUB, old)
                    try: os.replace(tmp, PUB)
                    except BaseException: os.replace(old, PUB); raise   # the published folder is never left missing
                    shutil.rmtree(old, ignore_errors=True)
                    _cache.update(stamp=None, value=None)
                return not behind
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise

def codes_csv(model):
    """Class, Student ID, Name, Personal code: one row a student. The names are on the model given (student_names.join) and the file is made for one
    request, never kept. The Name cell is empty when no name is known (never the ID again);
    a name that begins with = + - @ or a tab gets an apostrophe first, so Excel never reads it as a formula (names come from a sheet others type in)"""
    def own(s):
        n = str(s.get("name") or "").strip()
        return "" if not n or n == str(s["id"]).strip() else ("'" + n if n[:1] in "=+-@\t\r" else n)    # the value written is the one looked at
    buf = io.StringIO(); w = csv.writer(buf)
    order = {c["name"]: i for i, c in enumerate(model["classes"])}
    studs = sorted(model["students"], key=lambda s: (order.get(s["cls"], 999), s["id"]))
    w.writerow(["Class", "Student ID", "Name", "Personal code"])
    for s in studs: w.writerow([s["cls"], s["id"], own(s), personal_code(s["id"])])
    return "\ufeff" + buf.getvalue()
