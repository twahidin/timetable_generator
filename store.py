"""Where things live: the committee's saved setup, its earlier copies and the published timetable, all under DATA_DIR
(a Railway volume, so they survive redeploys)."""
import collections, copy, csv, datetime, io, json, os, pickle, re, secrets, shutil, sys, threading, time
from ttgen.export import model_from_files, export_all, check_model, LOOK
import sync, timetables
from ttgen import parents
from ttgen.spec import renamed, rules_with_staff
from access import personal_code, personal_codes_on, norm

HERE = os.path.dirname(os.path.abspath(__file__))

def _data_dir():
    d = os.environ.get("DATA_DIR") or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or os.path.join(HERE, "data")
    os.makedirs(d, exist_ok=True)
    return d

DATA = _data_dir()
PUB = os.path.join(DATA, "published")
TEMP = os.path.join(DATA, "published_temp")   # the timetables for some dates: TEMP/<12 hex>/, each laid out as PUB (an older app ignores it)
RUNS = os.path.join(DATA, "runs")
HIST = os.path.join(DATA, "setup_history")   # earlier saves of the setup, to restore from
os.makedirs(RUNS, exist_ok=True)
KEEP_SAVES = 48
_lock = threading.Lock()
_publishing = threading.Lock()   # one publish at a time: each writes the same folder before swapping it in
_remaking = threading.Lock()     # one remake of the files to download at a time (remake_files); never taken by a publish or a student update
_turns = dict(publish=0, swap=0)  # how many publishes and model swaps this process has made (precise: published_at and students_at are to the minute)
_temp_turns = {}                  # the same for each timetable for some dates, by its id: a version's publish or swap never moves _turns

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
    fixed = sync.ensure_ids(_setup["spec"])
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
    if isinstance(x, dict): return {k: _strip(v) for k, v in x.items() if not str(k).startswith("_") and k != "config_id" and not (k == "choices" and v == [])}   # no choices is the same as none saved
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
    with _setup_lock:
        cur = _load()
        if not cur: raise LookupError("no setup")
        if since is not None and since < cur.get("replaced_v", 0): raise Replaced()
        if check:
            why = check(cur["spec"], ops)
            if why: raise Refused(why)
        refused = []; all_ops = ops
        if filter: ops, refused = filter(cur["spec"], ops)
        by = _by(by)
        if not ops:
            _record(_refused_entries(cur["spec"], all_ops, refused, by, cur["v"]))
            return cur["v"], refused, None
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
        return cur["v"], refused, mine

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

_cache = dict(stamp=None, value=None)          # the main timetable's dict, on its meta.json's mtime (tests clear it to have it read again)
_temp_cache = {}                               # id -> dict(stamp, value) per timetable for some dates (value None: a folder that cannot be read)
_book = dict(key=None, value=None)             # the Timetables last handed out and the [(id, dict)] of the versions it was made of
_VID = re.compile("[0-9a-f]{12}")
VERSION_PERIODS = "The main timetable has other period times. A timetable for some dates keeps the main timetable's periods."
MAIN_PERIODS = "{name} ({span}) was made with other period times. Take it off first, or publish it again with these periods."
MAIN_NAME = "Main timetable"                  # the main timetable's name on step 9 and in its saved versions' names

def _iso(x):
    """an ISO date string from a datetime.date (or datetime) or a string"""
    if isinstance(x, datetime.datetime): return x.date().isoformat()
    if isinstance(x, datetime.date): return x.isoformat()
    return str(x)

class Timetables(dict):
    """the published timetables. It is the main timetable's dict (its keys hold the very meta, model, codes and views
    objects, so a reader of the main timetable reads it as before) and holds the timetables for some dates: versions,
    each dict(id, name, first, last, published_at, pub), sorted by first date, ended ones too"""
    def __init__(self, main, versions):
        super().__init__(main)
        self.main = main
        self.versions = sorted(versions, key=lambda v: (v["first"], v["last"], v["id"]))

    def on(self, date):
        """the timetable in use on date (a datetime.date or an ISO string): the version whose dates hold it, first and
        last included, else the main one"""
        iso = _iso(date)
        for v in self.versions:
            if v["first"] <= iso <= v["last"]: return v["pub"]
        return self.main

    def live(self, today):
        """[(None, main)] then (id, pub) for each version that has not ended (last >= today)"""
        iso = _iso(today)
        return [(None, self.main)] + [(v["id"], v["pub"]) for v in self.versions if v["last"] >= iso]

    def version(self, vid):
        """the version dict of that id (ended ones too) or None"""
        return next((v for v in self.versions if v["id"] == vid), None)

def at(pub, date):
    """the timetable in use on date: pub.on(date) for a Timetables; anything else (a plain dict, None) as it is"""
    return pub.on(date) if isinstance(pub, Timetables) else pub

def folder_of(vid):
    """the folder of a published timetable: PUB for None, TEMP/<vid> for an id of 12 lowercase hex, else ValueError"""
    if vid is None: return PUB
    if isinstance(vid, str) and _VID.fullmatch(vid): return os.path.join(TEMP, vid)
    raise ValueError("That is not a published timetable.")

def _turns_of(vid):
    return _turns if vid is None else _temp_turns.setdefault(vid, dict(publish=0, swap=0))

def _forget(vid):
    """one folder's cached dict dropped, so the next published() reads it again (the caller holds _lock)"""
    if vid is None: _cache.update(stamp=None, value=None)
    else: _temp_cache.pop(vid, None)

def _key(name):
    return str(name).strip().casefold()

def _read_pub(folder):
    with open(os.path.join(folder, "model.pkl"), "rb") as f: model = pickle.load(f)
    meta = read_json(os.path.join(folder, "meta.json"), {})
    codes = {norm(personal_code(s["id"])): s["id"] for s in model["students"]} if personal_codes_on() else {}
    return dict(meta=meta, model=model, codes=codes, views={})

def _temp_ok(meta):
    """meta.json of a timetable for some dates: a temp dict with a name and ISO first and last dates"""
    t = meta.get("temp") if isinstance(meta, dict) else None
    if not isinstance(t, dict) or not str(t.get("name") or "").strip(): return False
    try: return all(isinstance(t[k], str) and datetime.date.fromisoformat(t[k]).isoformat() == t[k] for k in ("first", "last"))
    except (KeyError, ValueError): return False

def _temp_pubs():
    """[(id, dict)] of the timetables for some dates, by id. A folder that cannot be read is left out, never raised, and
    is tried again when its meta.json changes (the caller holds _lock)"""
    try: names = sorted(os.listdir(TEMP))
    except OSError: names = []
    out = []
    for vid in names:
        if not _VID.fullmatch(vid): continue           # the .new / .old / .files working folders, and anything else
        folder = os.path.join(TEMP, vid)
        try: st = os.stat(os.path.join(folder, "meta.json"))
        except OSError: continue
        stamp = (st.st_mtime_ns, st.st_ino, st.st_size)    # write_json replaces the file, so every write gives a new inode
        hit = _temp_cache.get(vid)
        if hit is None or hit["stamp"] != stamp:
            try:
                value = _read_pub(folder)
                if not _temp_ok(value["meta"]): raise ValueError("no dates")
            except Exception as e:
                print(f"warning: a timetable for some dates could not be read ({type(e).__name__})", file=sys.stderr)
                value = None
            hit = _temp_cache[vid] = dict(stamp=stamp, value=value)
        if hit["value"] is not None: out.append((vid, hit["value"]))
    for vid in set(_temp_cache) - set(names): del _temp_cache[vid]
    return out

def published():
    """the published timetables, or None when the main timetable is not published: a Timetables, which is the main
    timetable's dict(meta, model, codes {normalised code: student id}, views) and answers .on(date). The same object
    while nothing changed; each folder's dict is read again only when its own meta.json changes"""
    meta_path = os.path.join(PUB, "meta.json")
    with _lock:                                   # every folder swap holds _lock across its renames: a whole folder is always seen
        if not os.path.exists(meta_path): return None
        stamp = os.path.getmtime(meta_path)
        if _cache["stamp"] != stamp:
            _cache.update(stamp=stamp, value=_read_pub(PUB))
        main, pairs = _cache["value"], _temp_pubs()
        b, key = _book["value"], _book["key"]
        if b is None or b.main is not main or len(key) != len(pairs) or any(k[0] != p[0] or k[1] is not p[1] for k, p in zip(key, pairs)):
            vs = [dict(id=vid, name=p["meta"]["temp"]["name"], first=p["meta"]["temp"]["first"], last=p["meta"]["temp"]["last"],
                       published_at=p["meta"].get("published_at"), pub=p) for vid, p in pairs]
            _book.update(key=pairs, value=Timetables(main, vs))
        return _book["value"]

def plain_versions(book):
    """the versions of a Timetables as timetables.py takes them: [dict(id, name, first, last)], ended ones too; [] for None"""
    return [dict(id=v["id"], name=v["name"], first=v["first"], last=v["last"]) for v in book.versions] if book else []

def version_ids():
    """the ids of the saved draft versions that published timetables name (meta["version"]): the main one's and that of
    every timetable for some dates kept on disk, ended ones too, read from each meta.json"""
    out = set()
    with _lock:
        try: names = [n for n in os.listdir(TEMP) if _VID.fullmatch(n)]
        except OSError: names = []
        for folder in [PUB] + [os.path.join(TEMP, n) for n in names]:
            meta = read_json(os.path.join(folder, "meta.json"), None)
            if isinstance(meta, dict) and isinstance(meta.get("version"), str): out.add(meta["version"])
    return out

def published_note(key, value, vid=None):
    """one more key in a published timetable's meta.json (the main one, or the one for some dates vid) under the store's
    locks, its cache cleared; nothing when it is not published"""
    meta_path = os.path.join(folder_of(vid), "meta.json")
    with _publishing, _lock:
        if not os.path.exists(meta_path): return
        meta = read_json(meta_path, None)
        if not isinstance(meta, dict): return
        meta[key] = value
        write_json(meta_path, meta)
        _forget(vid)

def _new_id():
    while True:
        vid = secrets.token_hex(6)
        if not any(os.path.exists(os.path.join(TEMP, vid + x)) for x in ("", ".new", ".old", ".files")): return vid

def _main_periods(m, pairs, today):
    """the sentence a main timetable whose periods differ from a version that has not ended on today is refused with,
    naming that version; "" when none differs. pairs: the versions' [(id, dict)], read without the main folder (a main
    publish never reads the folder it replaces); ended versions are never checked"""
    live = sorted((dict(p["meta"]["temp"], id=vid, model=p["model"]) for vid, p in pairs if p["meta"]["temp"]["last"] >= today),
                  key=lambda v: (v["first"], v["last"], v["id"]))
    bad = next((v for v in live if not timetables.same_periods(m, v["model"])), None)
    if bad is None: return ""
    same = [v for v in live if _key(v["name"]) == _key(bad["name"])]
    return MAIN_PERIODS.format(name=bad["name"], span=timetables.span_text(min(v["first"] for v in same), max(v["last"] for v in same)))

def _version_periods(m, main):
    """the sentence a timetable for some dates whose periods differ from the main timetable's is refused with, else "" """
    return "" if timetables.same_periods(m, main["model"]) else VERSION_PERIODS

def periods_refusal(m, today, temp=False):
    """what publish would refuse model m with for its period times on today (an ISO date), "" when nothing: for some
    dates (temp) the main timetable's periods, else each version that has not ended on today. publish's own rule, for
    step 9 to say before publishing"""
    if temp:
        book = published()
        return _version_periods(m, book.main) if book else ""
    with _lock: pairs = _temp_pubs()
    return _main_periods(m, pairs, _iso(today))

def _apply_plan(end, remove):
    """the versions in end ({id: new last date}) end then, those in remove are set aside (the caller holds _publishing
    and _lock); returns the folders set aside, to delete once _lock is let go"""
    for vid, last in end.items():
        meta_path = os.path.join(folder_of(vid), "meta.json")
        meta = read_json(meta_path, None)
        if not isinstance(meta, dict) or not isinstance(meta.get("temp"), dict): continue
        meta["temp"] = dict(meta["temp"], last=last)
        write_json(meta_path, meta)
        _forget(vid)
    gone = []
    for vid in remove:
        folder = folder_of(vid); aside = folder + ".old"
        shutil.rmtree(aside, ignore_errors=True)
        if os.path.exists(folder): os.replace(folder, aside); gone.append(aside)
        _forget(vid)
    return gone

def publish(setup_xlsx, timetable_path, run_id=None, source=None, log=print, spec=None, extra=None, edit=None, temp=None, today=None):
    """export everything into a fresh folder, then swap it in so viewers never see a half-written timetable. The
    timetable is a workbook with a Lessons sheet or a timetable database; setup_xlsx may be None for a database this app
    or the skill made (it holds its setup). source names a timetable made outside the app (the file it came from).
    spec: the setup to check it against (the file's own setup then only lends its configuration id); extra: more for meta.json;
    edit: applied to the lessons read from the file (the draft's fixes).
    temp=dict(name, first, last) publishes it for those dates only (today, an ISO date, is then needed): the rules of
    timetables.plan_publish, the main timetable's periods, its own folder TEMP/<new id> with meta.json["temp"] =
    dict(name, first, last) as the plan gives them, and the versions of its name ended or removed as the plan says, all
    swapped in under one hold of _lock; the model returned carries temp_id. The main folder is never touched by it.
    A main publish reads only the versions' folders, never the main folder it replaces: with none kept it is today's
    publish (today may be None); with versions kept, today is needed (a plain ValueError without it) and a version that
    has not ended on today with other periods refuses it. Refusals are timetables.Refused, raised before anything is
    written."""
    with _publishing:
        plan = book = vid = None; pairs = []
        if temp is not None:
            if not today: raise ValueError("A timetable for some dates needs today's date.")
            today = _iso(today); book = published()
            plan = timetables.plan_publish(plain_versions(book), book is not None, temp.get("name"), temp.get("first"), temp.get("last"), today)
        else:
            with _lock: pairs = _temp_pubs()
            if pairs and not today: raise ValueError("A main publish needs today's date while timetables for some dates are kept.")
        m = model_from_files(setup_xlsx, timetable_path, spec=spec, edit=edit); m["fixes"] = (extra or {}).get("fixes") or []
        why = (_main_periods(m, pairs, _iso(today)) if pairs else "") if plan is None else _version_periods(m, book.main)
        if why: raise timetables.Refused(why)
        if plan is None: folder = PUB
        else: os.makedirs(TEMP, exist_ok=True); vid = _new_id(); folder = os.path.join(TEMP, vid)
        tmp, old = folder + ".new", folder + ".old"
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        try:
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
            meta = dict(published_at=now(), run=run_id, source=source, school=m["school"]["name"], timetable=m["school"]["timetable"],
                        ok=ch["ok"], problems=ch["problems"][:20], after_school=ch["after_school"],
                        classes=len(m["classes"]), students=len(m["students"]), lessons=ch["lessons"], files=files, files_look=LOOK,
                        rule_report=m.get("rule_report") or [], choices_used=m.get("choices_used") or [],
                        choice_problems=m.get("choice_problems") or [],
                        config_id=str(((m.get("setup") or {}).get("school") or {}).get("config_id") or ""), **(extra or {}))
            if plan is not None: meta["temp"] = dict(name=plan["name"], first=plan["first"], last=plan["last"])
            write_json(os.path.join(tmp, "meta.json"), meta)
        except BaseException:
            if vid is not None: shutil.rmtree(tmp, ignore_errors=True)   # a version's folder name is never used again
            raise
        gone = []
        with _lock:
            shutil.rmtree(old, ignore_errors=True)
            if os.path.exists(folder): os.replace(folder, old)
            os.replace(tmp, folder)
            shutil.rmtree(old, ignore_errors=True)
            _forget(vid)
            _turns_of(vid)["publish"] += 1
            if plan is not None: gone = _apply_plan(plan["end"], plan["remove"])   # the same hold: no reader sees two versions on one date
        for g in gone: shutil.rmtree(g, ignore_errors=True)
        if vid is not None: m["temp_id"] = vid
        return m

def take_off(name, today):
    """take the timetable for some dates of that name off as timetables.plan_take_off says (before its first date it is
    removed; during its dates it ends yesterday) and return the plan; timetables.Refused when nothing is left to take off"""
    today = _iso(today)
    with _publishing:
        plan = timetables.plan_take_off(plain_versions(published()), name, today)
        with _lock: gone = _apply_plan(plan["end"], plan["remove"])
        for g in gone: shutil.rmtree(g, ignore_errors=True)
        return plan

def timetable_list(today):
    """what is published, for step 9: dict(id=None, name=MAIN_NAME, published_at, version: the main's meta["version"] or None), then a row of
    timetables.current per name (live ones by first date, then ended ones) with id (its newest version), published_at,
    version (that version's meta["version"] or None) and take_off (the sentence a take-off gives, "" when ended);
    [] when the main timetable is not published"""
    today = _iso(today); book = published()
    if not book: return []
    plain = plain_versions(book)
    rows = [dict(id=None, name=MAIN_NAME, published_at=book.main["meta"].get("published_at"), version=book.main["meta"].get("version"))]
    for r in timetables.current(plain, today):
        v = book.version(r["ids"][-1]); off = ""
        if not r["ended"]:
            try: off = timetables.plan_take_off(plain, r["name"], today)["text"]
            except timetables.Refused: off = ""
        rows.append(dict(r, id=v["id"], published_at=v["published_at"], version=v["pub"]["meta"].get("version"), take_off=off))
    return rows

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

def swap_model(model, vid=None, **meta):
    """put a new model in a published folder (the main one, or the one for some dates vid) in place of the old one,
    with meta laid over meta.json (the caller holds _publishing); nothing else in the folder changes. A meta.json that
    cannot be read is never written over: the error goes out and nothing is written"""
    folder = folder_of(vid); meta_path = os.path.join(folder, "meta.json")
    meta0 = _published_meta(meta_path)
    tmp, swapped = os.path.join(folder, "model.pkl.tmp"), False
    try:
        with open(tmp, "wb") as f: pickle.dump(model, f)
        os.replace(tmp, os.path.join(folder, "model.pkl")); swapped = True
        write_json(meta_path, {**meta0, **meta})
    finally:
        if os.path.exists(tmp): os.remove(tmp)
        if swapped:                               # readers see the model on disk even when the meta write failed
            with _lock:
                _forget(vid)
                _turns_of(vid)["swap"] += 1

def _rename_setup(s, one, many):
    """a setup (as a model carries it) with its teachers' names renamed in place: the teacher rows (name, and a short name
    that is an old name), the lessons' teachers, the classes' parents, the teacher-only periods' teachers and the rules for
    a Teacher (target); the teacher-only rows that derive adds to the rules are made again as it makes them"""
    lists = lambda k: [x for x in s.get(k) or [] if isinstance(x, dict)] if isinstance(s.get(k), list) else []
    for t in lists("teachers"):
        if "name" in t: t["name"] = one(t["name"])
        if "short" in t: t["short"] = one(t["short"])
    for x in lists("lessons"):
        if "teachers" in x: x["teachers"] = many(x["teachers"])
    for x in lists("classes"):
        if "parents" in x: x["parents"] = many(x["parents"])
    for x in lists("staff_periods"):
        if "teachers" in x: x["teachers"] = many(x["teachers"])
    rules = lists("rules")
    for r in rules:
        if r.get("scope") == "Teacher" and "target" in r: r["target"] = one(r["target"])
    if any("staff" in r for r in rules): s["rules"] = rules_with_staff(s)   # their target and _id name the teacher

def rename_teachers(model, pairs):
    """a new model (the one given is not changed) in which each old name of pairs ([dict(old, new)]) is the new name
    wherever ttgen/export.py's _model, and the setups the model carries (model["setup"], model["checked_setup"]), hold a
    teacher's name: the lessons' teachers; the teachers (name, and a short name that is an old name); the classes'
    parents; in each setup the teacher rows, the lessons' teachers, the classes' parents, the teacher-only periods'
    teachers, the rules for a Teacher and the teacher-only rows derived from those periods (_rename_setup). Then, as
    _model makes them: class_ix, teacher_ix and room_ix, and the checks (only when the model has them, with its
    choice_problems, as students._commit does). A list that would name one teacher twice keeps the first (ttgen.spec.renamed),
    and so does the teachers list. Students, and free text (notes, the rule report, the fixes, a rule's note or words, a
    row's note), are left as they are. A name is matched exactly; a pair that is not two different names is skipped"""
    moves = {}
    for p in pairs or ():
        old, new = (p.get("old"), p.get("new")) if isinstance(p, dict) else (None, None)
        if isinstance(old, str) and isinstance(new, str) and old.strip() and new.strip() and old != new: moves[old] = new
    m = copy.deepcopy(model)                      # one deepcopy: a dict shared by two places (class_ix, setup and checked_setup) stays shared
    if not moves: return m
    one = lambda v: moves.get(v, v) if isinstance(v, str) else v
    many = lambda v: renamed(v, moves) if isinstance(v, list) else v
    for x in m.get("lessons") or []:
        if isinstance(x, dict) and "teachers" in x: x["teachers"] = many(x["teachers"])
    if isinstance(m.get("teachers"), list):
        seen, ts = set(), []
        for t in m["teachers"]:
            if isinstance(t, dict) and "name" in t:
                t["name"] = one(t["name"])
                if "short" in t: t["short"] = one(t["short"])
                if t["name"] in seen: continue    # a new name already there: one teacher
                seen.add(t["name"])
            ts.append(t)
        m["teachers"] = ts
    for c in m.get("classes") or []:
        if isinstance(c, dict) and "parents" in c: c["parents"] = many(c["parents"])
    done = set()
    for k in ("setup", "checked_setup"):
        s = m.get(k)
        if isinstance(s, dict) and id(s) not in done: _rename_setup(s, one, many); done.add(id(s))
    for k, key in (("class_ix", "classes"), ("teacher_ix", "teachers"), ("room_ix", "rooms")):
        if isinstance(m.get(key), list): m[k] = {x["name"]: x for x in m[key] if isinstance(x, dict) and "name" in x}
    if isinstance(m.get("checks"), dict):
        checks = check_model(m)
        if m.get("choice_problems"): checks["problems"] = list(checks["problems"]) + list(m["choice_problems"])
        checks["ok"] = not checks["problems"]
        m["checks"] = checks
    return m

def files_stale(meta):
    """true when the stored files are behind a student change or were made by an older look of the printouts"""
    return bool(meta.get("files_behind")) or meta.get("files_look") != LOOK

def remake_files(vid=None):
    """make the files to download again from a published model as it is now (the main one, or the one for some dates
    vid) and swap them in as a publish does; None when it is not published, True when the files are up to date (or a
    publish made its own meanwhile), False when a student change arrived while they were made (files_behind stays and
    the caller runs it again). The export runs with no lock held, so a student update never waits for it; only the copy
    and swap at the end take _publishing. If the export fails its folder is removed, files_behind is left as it was and
    the error goes out."""
    folder = folder_of(vid); meta_path = os.path.join(folder, "meta.json")
    with _remaking:
        with _lock:                               # a publish swaps folders under _lock: meta and model come from one folder
            turns = dict(_turns_of(vid))          # read first: a swap after this is seen at the end, never missed
            if not os.path.exists(meta_path): return None
            meta0 = _published_meta(meta_path, need_at=True)   # unreadable or with no published_at: stop, nothing written
            with open(os.path.join(folder, "model.pkl"), "rb") as f: m = pickle.load(f)   # its own copy: export_all may change it
        tmp, old = folder + ".files", folder + ".old"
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
                if _turns_of(vid)["publish"] != turns["publish"] or meta.get("published_at") != meta0.get("published_at"):
                    shutil.rmtree(tmp, ignore_errors=True); return True   # a publish made its own files
                for f in os.listdir(folder):      # what the export does not make: the model, the setup and the timetable it was published from
                    if f in ("model.pkl", "setup.xlsx") or f.startswith("timetable."): shutil.copy(os.path.join(folder, f), os.path.join(tmp, f))
                behind = _turns_of(vid)["swap"] != turns["swap"] or meta.get("students_at") != meta0.get("students_at")
                write_json(os.path.join(tmp, "meta.json"), {**meta, "files": files, "files_at": now(), "files_behind": behind, "files_look": LOOK})
                with _lock:
                    shutil.rmtree(old, ignore_errors=True)
                    os.replace(folder, old)
                    try: os.replace(tmp, folder)
                    except BaseException: os.replace(old, folder); raise   # the published folder is never left missing
                    shutil.rmtree(old, ignore_errors=True)
                    _forget(vid)
                return not behind
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise

def codes_csv(model):
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["Class", "Student ID", "Name", "Personal code"])
    order = {c["name"]: i for i, c in enumerate(model["classes"])}
    for s in sorted(model["students"], key=lambda s: (order.get(s["cls"], 999), s["id"])):
        w.writerow([s["cls"], s["id"], s["name"], personal_code(s["id"])])
    return "﻿" + buf.getvalue()
