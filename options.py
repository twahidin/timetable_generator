"""Timetable options: whole timetables kept side by side in DATA_DIR/options/<id>/, each read against its own setup (the one inside its timetable.sqlite),
never against the live setup. A folder holds timetable.sqlite, setup.xlsx (only when the setup workbook came with it) and option.json.
Nothing here touches the live setup, the draft, the saved versions or the published timetable. One RLock guards every write and the folder listing."""
import os, re, secrets, shutil, sys, tempfile, threading, time
import store, draft, versions, timetables, nonames
from ttgen.export import model_from_files
from ttgen.database import is_db, read_db, write_db

ODIR = os.path.join(store.DATA, "options")
MAX = 20
FULL = f"There are {MAX} timetable options: delete one first."
NEED_SETUP = "Add this timetable's setup workbook too."
NO_OPTION = "There is no such timetable option."
UNREADABLE = "This timetable could not be read."
NO_DRAFT = "There is no draft on step 8."
NOT_ON_THE_DAYS = "None of this timetable's lessons are on the days of steps 1 to 7, so it cannot be made the draft."
_NO_LESSONS = "The timetable has no lessons."   # draft.save's refusal when nothing came across
KINDS = ("upload", "draft")
_ID = re.compile(r"[0-9a-f]{12}\Z")
_JSON, _DB, _XLSX = "option.json", "timetable.sqlite", "setup.xlsx"
_lock = threading.RLock()
_models = {}   # (id, mtime_ns of timetable.sqlite) -> model, the last 4 read; a model in here is never changed

class Missing(LookupError): pass

def _dir(oid): return os.path.join(ODIR, oid)
def _read(oid):
    """the option.json of a folder, or None when it is missing, not JSON, not an object, or has no name and kind"""
    o = store.read_json(os.path.join(_dir(oid), _JSON), None)
    return o if isinstance(o, dict) and isinstance(o.get("name"), str) and o.get("kind") in KINDS else None

def _all():
    """every readable option's option.json (id taken from its folder), newest first"""
    out = []
    for i in (os.listdir(ODIR) if os.path.isdir(ODIR) else []):
        o = _read(i) if _ID.match(i) else None
        if o: out.append(dict(o, id=i))
    return sorted(out, key=lambda o: o.get("t", 0), reverse=True)

def _entry(o):
    ck = o.get("checked") if isinstance(o.get("checked"), dict) else {}
    return dict(id=o["id"], name=o["name"], kind=o["kind"], source=o.get("source") or "", by=o.get("by") or "", added_at=o.get("added_at") or "",
                critical=ck.get("critical"), warnings=ck.get("warnings"), left_out=int(o.get("left_out") or 0), config_id=o.get("config_id") or "",
                has_workbook=os.path.isfile(os.path.join(_dir(o["id"]), _XLSX)))

def _counted(m):
    """dict(critical, warnings) of a model against its own setup, or None when they cannot be worked out"""
    try: return draft.counts(m, None)
    except Exception as x:
        print(f"options: cannot count: {type(x).__name__}: {x}", file=sys.stderr); return None

def _stamp(oid):
    """[size, mtime_ns] of the database, so counts are worked out again for a file that has changed"""
    try: s = os.stat(os.path.join(_dir(oid), _DB)); return [s.st_size, s.st_mtime_ns]
    except OSError: return None

def _stamp_of(path): s = os.stat(path); return [s.st_size, s.st_mtime_ns]

def _fresh(o):
    """o with its counts worked out again when the checking code has changed since (written back); no lock is held while the model is built"""
    ck, st = o.get("checked"), _stamp(o["id"])
    if isinstance(ck, dict) and ck.get("code") == versions.CHECKS and ck.get("stamp") == st: return o   # the file is the one the counts were worked out from
    try: c = _counted(model(o["id"]))
    except ValueError: c = None
    ck = dict(code=versions.CHECKS, stamp=st, critical=c and c["critical"], warnings=c and c["warnings"])
    with _lock:
        cur = _read(o["id"])
        if cur: store.write_json(os.path.join(_dir(o["id"]), _JSON), dict(cur, checked=ck))   # not if it was deleted meanwhile
    return dict(o, checked=ck)

def listing():
    """the options, newest first, as entries; one that cannot be read has None counts"""
    with _lock: os_ = _all()
    out = []
    for o in os_:
        try: out.append(_entry(_fresh(o)))
        except Missing: pass   # deleted since the folders were listed: it is no longer an option
    return out

def _get(oid):
    if not isinstance(oid, str) or not _ID.match(oid): raise Missing(NO_OPTION)
    with _lock: o = _read(oid)
    if o is None: raise Missing(NO_OPTION)
    return dict(o, id=oid)

def get(oid):
    """one option as an entry; Missing when there is none"""
    return _entry(_fresh(_get(oid)))

def label(e):
    """the name with its date and time, so two of one name are told apart: No lunch (14 Dec 2026, 3.10 pm)"""
    at = versions.when(e.get("added_at"))
    return f"{e.get('name') or 'Timetable'} ({at})" if at else (e.get("name") or "Timetable")

def _name(name): return timetables.clean_name(" ".join(name.split()) if isinstance(name, str) else "")

def add_files(setup_path, timetable_path, name, source, by):
    """keep a timetable (a Lessons workbook with its setup workbook, or a database) as an option, read against its own setup. ValueError with a sentence when refused;
    a refused add leaves no folder behind. A database sent alone that holds its setup is copied as it is (sent with a setup workbook, the workbook is its setup: read with it, written with it inside, and kept as setup.xlsx)."""
    name = _name(name)
    nonames.clean_files(setup_path, timetable_path)   # the files lose their student names before any is kept (a student with no ID: ValueError)
    with _lock:
        if len(_all()) >= MAX: raise ValueError(FULL)
        oid = secrets.token_hex(6); tmp = _dir(oid) + ".new"
        os.makedirs(ODIR, exist_ok=True)
        try:
            os.makedirs(tmp); db = os.path.join(tmp, _DB)
            own = False
            try:
                if is_db(timetable_path) and not setup_path: own = read_db(timetable_path)[5] is not None
                if not own and not setup_path: raise ValueError(NEED_SETUP)
                m = model_from_files(setup_path, timetable_path)
            except ValueError as x:
                if str(x) == NEED_SETUP or str(x).startswith("Send the setup workbook"): raise ValueError(NEED_SETUP)
                raise ValueError(f"Could not read the files: {x}")
            except OSError: raise   # a fault of the server, not of the file: said in a fixed sentence, its detail (a server path) only in the log
            except Exception as x: raise ValueError(f"Could not read the files: {x}")
            if own: shutil.copyfile(timetable_path, db)
            else: write_db(m, db, spec=m["setup"]); shutil.copyfile(setup_path, os.path.join(tmp, _XLSX))
            c = _counted(m) or dict(critical=None, warnings=None)
            o = dict(id=oid, name=name, kind="upload", source=str(source or ""), by=str(by or ""), added_at=store.now(), left_out=0,
                     config_id=str(((m["setup"].get("school") or {}).get("config_id")) or "").strip(),
                     checked=dict(code=versions.CHECKS, stamp=_stamp_of(db), **c), t=time.time_ns())
            store.write_json(os.path.join(tmp, _JSON), o)
            os.replace(tmp, _dir(oid))
        finally: shutil.rmtree(tmp, ignore_errors=True)   # nothing is left of an add that failed
    return _entry(o)

def add_draft(name, by):
    """keep the draft on step 8 as it stands (its changes applied, the setup as it is now kept inside it) as an option; ValueError with a sentence when refused.
    Lessons waiting in Not placed are left out and counted in left_out. The counts are of the timetable as it stands: the answers given on step 8 are not carried over."""
    name = _name(name)
    with _lock:
        if len(_all()) >= MAX: raise ValueError(FULL)
        with draft._lock:
            if not draft.exists(): raise ValueError(NO_DRAFT)
            m, rec, fx = draft.model_now()   # the model is shared between requests: only read here
        oid = secrets.token_hex(6); tmp = _dir(oid) + ".new"
        os.makedirs(ODIR, exist_ok=True)
        try:
            os.makedirs(tmp); db = os.path.join(tmp, _DB)
            spec = dict(rec["spec"]); spec["school"] = dict(spec.get("school") or {}, config_id=f"v{rec['v']}")   # labelled with the setup's version, as the draft's own download is
            write_db(m, db, spec=spec)
            own = model_from_files(None, db)   # counted as any option is: read back, against the setup inside it
            c = _counted(own) or dict(critical=None, warnings=None)
            o = dict(id=oid, name=name, kind="draft", source="The draft on step 8", by=str(by or ""), added_at=store.now(), left_out=draft._count(fx.get("pool") or []),
                     config_id=str(((own["setup"].get("school") or {}).get("config_id")) or "").strip(),
                     checked=dict(code=versions.CHECKS, stamp=_stamp_of(db), **c), t=time.time_ns())
            store.write_json(os.path.join(tmp, _JSON), o)
            os.replace(tmp, _dir(oid))
        finally: shutil.rmtree(tmp, ignore_errors=True)
    return _entry(o)

def to_draft(oid, spec, by, out=None):
    """"Work on this one": the option becomes the draft on step 8 (read against spec, the live setup; nothing else of steps 1 to 7 changes). Returns (model, kept):
    kept is the version the old draft was kept as, or None when there was none or it was already kept. The option stays. ValueError when the option cannot be read,
    or when none of its lessons are on the days of steps 1 to 7. out["dropped"]: how many of its lessons did not come across (their days or periods are not in steps 1 to 7)."""
    got = {}; work = tempfile.mkdtemp(prefix="tt-")
    try:
        with _lock:   # the database is copied while the option is known to be there: a delete after this cannot reach the draft's own copy
            o = get(oid); path = os.path.join(work, _DB); own = len(model(oid)["lessons"])
            try: shutil.copyfile(files(oid)[1], path)
            except OSError: raise ValueError(UNREADABLE)   # the database is gone: never a server path in a sentence
        try: m = draft.save(None, path, o["name"], spec, by=by, out=got)
        except ValueError as x:
            if str(x) == _NO_LESSONS and own: raise ValueError(NOT_ON_THE_DAYS)
            if isinstance(x.__context__, OSError): raise ValueError(UNREADABLE)   # a file that could not be opened: never a server path in a sentence
            raise
    finally: shutil.rmtree(work, ignore_errors=True)
    if out is not None: out["dropped"] = max(0, own - len(m["lessons"]))
    return m, got.get("kept")

def rename(oid, name):
    """give an option another name; returns (the old name, the entry)"""
    name = _name(name)
    with _lock:
        o = _get(oid); old = o["name"]
        store.write_json(os.path.join(_dir(oid), _JSON), dict({k: v for k, v in o.items() if k != "id"}, name=name))
    return old, get(oid)

def delete(oid):
    """remove an option; returns its entry"""
    with _lock:
        o = _get(oid); e = _entry(o); shutil.rmtree(_dir(oid))
        for k in [k for k in _models if k[0] == oid]: _models.pop(k, None)
    return e

def files(oid):
    """(the setup workbook's path or None, the database's path)"""
    _get(oid); d = _dir(oid); x = os.path.join(d, _XLSX)
    return (x if os.path.isfile(x) else None), os.path.join(d, _DB)

def model(oid):
    """the export model of an option, read against its own setup (the last 4 are kept: never change one); ValueError(UNREADABLE) when the file cannot be read"""
    _get(oid); db = files(oid)[1]
    try: key = (oid, os.stat(db).st_mtime_ns)
    except OSError: raise ValueError(UNREADABLE)
    with _lock:
        if key in _models: return _models[key]
    try: m = model_from_files(None, db)
    except Exception as x:
        print(f"options: cannot read option {oid}: {type(x).__name__}: {x}", file=sys.stderr); raise ValueError(UNREADABLE)
    with _lock:
        _models[key] = m
        for k in list(_models)[:-4]: _models.pop(k, None)
    return m

def page(oid, full, tabs=None, names=None):
    """one option as the published timetable page shows it, as HTML, under a purple banner that says it is not the published timetable. full (the timetable committee):
    everything, as the committee's preview. Not full (a reader with only the tick): the page of a member of staff who sees the whole timetable, in mode teacher with the
    given tabs and no students; the classes, teachers, rooms, lessons, breaks and teacher-only periods stay, the planning data (allowances, class sizes, after-school marks, notes) does not.
    The cached model is never changed. names(text, ids) puts the students' names in as the page is asked for. Missing for no such option, ValueError(UNREADABLE) when it cannot be read."""
    from ttgen.export import render_html
    from ttgen.study import study_cells
    e = get(oid); m = model(oid); name = e["name"]
    app = dict(mode="committee" if full else "teacher", tabs=None if full else tabs, pdf=False, files=[], home="/options", homeLabel="Back to the options",
               banner=f"Timetable option \u201c{name}\u201d. This is not the published timetable.", bannerKind="option", topbar=dict(area="options", page=""))
    if not full: m = dict(m, study=study_cells(m), students=[], checks=dict(m["checks"], problems=[]))   # shallow copies: the cached model is shared. The problems name students and give planning figures. The study periods come first: the students decide which groups are free
    text = render_html(dict(m, student_note=store.student_note()), "full", app=app, title=f"Option \u00b7 {name} \u00b7 {m['school']['name']}")
    return names(text, [x["id"] for x in m["students"]]) if names else text   # names(text, ids): the app's names_block, given by the route; none for a reader with only the tick (no students above)

# ------------------------------------------------------------------------------------------------ two timetables side by side
PUBLISHED = "published"
PUBLISHED_LABEL = "Published timetable"

def _published_model():
    """the published timetable's own model (the main timetable: nothing special or dated laid over it), or None when nothing is published; needs no live setup"""
    pub = store.published()
    return pub["model"] if pub else None

def sources():
    """what can be put on either side, as dict(src, label): "Published timetable" first when there is one, then every readable option newest first
    (a damaged one has no counts and is left out). A source is "published" or "o:<id>"."""
    out = [dict(src=PUBLISHED, label=PUBLISHED_LABEL)] if _published_model() is not None else []
    return out + [dict(src="o:" + e["id"], label=label(e)) for e in listing() if e["critical"] is not None]

def model_of(src):
    """the model of a source; Missing when the source is not there, ValueError(UNREADABLE) when an option cannot be read"""
    if src == PUBLISHED:
        m = _published_model()
        if m is None: raise Missing(NO_OPTION)
        return m
    if isinstance(src, str) and src.startswith("o:"): return model(src[2:])
    raise Missing(NO_OPTION)

def names_in(m):
    """dict(class, teacher, room): the names the published page lists, in the model's own order: classes with a lesson, teachers with a lesson or a teacher-only period, rooms
    with a lesson (a room of a combined venue counts)"""
    from ttgen.export import single_rooms, staff_cells
    parts = m.get("room_parts") or {}
    cls = {c for x in m["lessons"] for c in x["classes"]}; tch = {t for x in m["lessons"] for t in x["teachers"]} | {c["teacher"] for c in staff_cells(m)}
    rms = {r for x in m["lessons"] for r in [x["room"], *single_rooms(x["room"], parts)]}
    return {"class": [c["name"] for c in m["classes"] if c["name"] in cls], "teacher": [t["name"] for t in m["teachers"] if t["name"] in tch], "room": [r["name"] for r in m["rooms"] if r["name"] in rms]}

def names_of(src):
    """the classes, teachers and rooms of a source, in the model's own order: dict(class=[...], teacher=[...], room=[...])"""
    return names_in(model_of(src))

def week_in(m, view, name):
    """one class's, teacher's or room's week as the published page draws it (lessons, the day structure's breaks, a teacher's teacher-only periods), from explicit fields only:
    nothing of a student, an allowance, a class size, notes or checks is ever copied across"""
    from ttgen.export import BREAK, _bands, class_view, room_view, teacher_view
    v = dict(teacher=teacher_view, room=room_view).get(view, class_view)(m, name); cells = []
    for c in v["cells"]:
        a, b = c.get("a"), c.get("b")
        if a is None or b is None or b <= a: continue
        cells.append(dict(d=c["d"], m0=a, m1=b, kind="staff" if c.get("staff") or c.get("study") else "lesson", title=str(c["title"]), detail=" · ".join(str(l) for l in c["lines"] if l)))
    for d in range(m["ND"]):
        for a, b, what in _bands(m, v, d): cells.append(dict(d=d, m0=a, m1=b, kind="break", title=what, detail=""))
    return dict(days=list(m["days"]), cells=sorted(cells, key=lambda c: (c["d"], c["m0"], c["m1"])))

def week_of(src, view, name):
    """a source's week for a class, teacher or room: dict(days=[day names], cells=[dict(d, m0, m1, kind "lesson"|"break"|"staff", title, detail)]) with the times in minutes of the day;
    None when that timetable has no such name. Missing / ValueError(UNREADABLE) as model_of."""
    m = model_of(src); view = view if view in ("class", "teacher", "room") else "class"
    return week_in(m, view, name) if name in names_in(m)[view] else None
