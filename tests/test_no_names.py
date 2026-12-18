"""Plain-assert tests that no student's name is saved on the site's disk and saved words name a student by ID: .venv/bin/python tests/test_no_names.py"""
import contextlib, copy, glob, io, json, os, secrets, shutil, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
DATA = tempfile.mkdtemp(); tempfile.tempdir = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
import app as A, store, history, nonames, students  # noqa: E402
from no_names_scan import SENT, scan  # noqa: E402
from ttgen.template import write_template  # noqa: E402

c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": CODE}).status_code == 302
store.POINT_EVERY = 0   # a restore point at every change

def jload(path):
    with open(path) as f: return json.load(f)
def jsave(path, x):
    with open(path, "w") as f: json.dump(x, f)

def ok(r, code=200): assert r.status_code == code, (r.status_code, r.get_data(as_text=True)[:300]); return r.get_json()
def put(spec, why="Saved"): return c.put("/api/setup", json=dict(spec=spec, why=why))
def get_spec(): return c.get("/api/setup").get_json()
def ids(): return sorted(s["id"] for s in get_spec()["spec"]["students"])
def s1_id(): return next(s["id"] for s in get_spec()["spec"]["students"] if s["_id"] == S1)
def post(ops, v): return c.post("/api/setup/changes", json=dict(client="t1", since=v, ops=ops))

base = A.sample("primary"); base["students"] = []
cls, lv = base["classes"][0]["class"], base["classes"][0]["level"]
def stu(i, name): return {"id": i, "name": name, "class": cls, "level": lv, "groups": []}

# ---- a student with no Student ID: PUT /api/setup, /api/import and a restore refuse, and change nothing
good = copy.deepcopy(base); good["students"] = [stu("S001", "Pat One")]
ok(put(good)); before = get_spec()
bad = copy.deepcopy(base); bad["students"] = [stu("S001", "Pat One"), stu("  ", SENT)]
r = put(bad); assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID"), r.get_data(as_text=True)
assert r.get_json()["error"] == nonames.no_id_text(1)
two = copy.deepcopy(base); two["students"] = [stu("", "A"), stu("", "B")]
assert put(two).get_json()["error"].startswith("2 students have no Student ID")
assert get_spec() == before
p = os.path.join(tempfile.mkdtemp(), "bad.xlsx"); write_template(bad, p)
def upload(path, name, field="file", url="/api/import"):
    with open(path, "rb") as f: return c.post(url, data={field: (f, name)}, content_type="multipart/form-data")
r = upload(p, "bad.xlsx")
assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID"), r.get_data(as_text=True)
write_template(good, p)
assert upload(p, "good.xlsx").status_code == 200
store.restore_point("test no-id point")   # a point from before this rule, with a no-ID student, made by hand
pt = sorted(f for f in os.listdir(store.HIST) if f.endswith(".json"))[-1]
x = jload(os.path.join(store.HIST, pt)); x["spec"]["students"].append(stu("", SENT)); jsave(os.path.join(store.HIST, pt), x)
r = c.post("/api/setup/restore", json=dict(id="save-" + pt[:-5]))
assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID"), r.get_data(as_text=True)
assert get_spec()["spec"]["students"] == before["spec"]["students"]
os.remove(os.path.join(store.HIST, pt))

# ---- a named student goes in: nothing on the disk holds the name, and the setup does not hand it back
named = copy.deepcopy(base); named["students"] = [stu("S001", SENT)]
ok(put(named))
g = get_spec(); assert all("name" not in s for s in g["spec"]["students"]) and SENT not in json.dumps(g)
v = g["v"]
new = {"_id": "newstu0001", "id": "S002", "name": SENT + " Two", "class": cls, "level": lv, "groups": []}
r = ok(post([["add", "students", new, ""]], v)); v = r["v"]
assert all("name" not in s for s in get_spec()["spec"]["students"])
s1 = next(s for s in get_spec()["spec"]["students"] if s["id"] == "S001"); S1 = s1["_id"]
r = ok(post([["set", "students", s1["_id"], "name", SENT + " Renamed"], ["set", "students", s1["_id"], "class", cls]], v)); v = r["v"]
assert all("name" not in s for s in get_spec()["spec"]["students"])
# a refused op that carries the name: no ID
r = ok(post([["add", "students", {"_id": "newstu0002", "id": " ", "name": SENT + " Blank", "class": cls}, ""]], v))
assert r["refused"] == [dict(i=0, why=nonames.NEED_ID)], r
r = ok(post([["add", "students", {"_id": "newstu0003", "id": "S009", "name": SENT, "class": cls, "level": lv, "groups": []}, ""]], v)); v = r["v"]
# a refused op does not shift the others: the index is the one the caller sent
r = ok(post([["set", "students", s1["_id"], "name", SENT], ["add", "students", {"_id": "newstu0004", "id": "", "name": SENT}, ""], ["set", "students", s1["_id"], "groups", ["X"]]], v))
assert r["refused"] == [dict(i=1, why=nonames.NEED_ID)], r; v = r["v"]
# an id set to empty is refused too
r = ok(post([["set", "students", s1["_id"], "id", "  "]], v)); assert r["refused"] == [dict(i=0, why=nonames.NEED_ID)], r
assert s1_id() == "S001"
r = ok(post([["set", "students", s1["_id"], "id", "S001b"]], v)); v = r["v"]
r = ok(post([["set", "students", s1["_id"], "id", "S001"]], v)); v = r["v"]
# a delete (a restore point is made)
before_del = get_spec()["spec"]["students"]
r = ok(post([["del", "students", s1["_id"]]], v)); v = r["v"]
assert ids() == ["S002", "S009"]

lines = history.read(limit=500)
adds = [e for e in lines if e.get("kind") == "setup" and e.get("text") == "Added S002"]
assert adds, [e.get("text") for e in lines][:10]
dels = [e for e in lines if e.get("kind") == "setup" and e.get("text", "").startswith("Deleted S001")]
assert dels, [e.get("text") for e in lines][:10]
back = ok(c.post("/api/history/back", json=dict(id=dels[0]["id"])))
assert back.get("done"), back
assert ids() == ["S001", "S002", "S009"]
assert all("name" not in s for s in get_spec()["spec"]["students"])

# a restore point restored, and the whole setup read again from disk
assert store.copies(); ok(c.post("/api/setup/restore", json=dict(id=store.copies()[0]["id"])))
assert all("name" not in s for s in get_spec()["spec"]["students"])

# nothing under DATA holds the sentinel (the setup, the restore points, the log, the history)
assert scan(DATA) == [], scan(DATA)

# an old setup.json with names is cleaned on the first read, and re-saved
store._setup.clear(); store._log.clear()
old = jload(store.SETUP_FILE); old["spec"]["students"][0]["name"] = SENT; v0 = old["v"]; jsave(store.SETUP_FILE, old)
assert scan(DATA) != []
g = get_spec(); assert g["v"] == v0 + 1 and all("name" not in s for s in g["spec"]["students"])
assert SENT not in json.dumps(jload(store.SETUP_FILE))

# ---- published students: the record is the ID alone, and the words say the ID
assert students.key({"id": " S001 ", "name": "x"}) == "S001" and students.key({"name": SENT}) == ""
rec = students.record({"id": " S001 ", "name": SENT, "class": cls, "level": lv, "groups": ["g"]})
assert rec == dict(id="S001", name="S001", cls=cls, level=lv, groups=["g"])
assert students.why_not({"name": SENT, "class": cls}, dict(class_ix={}, lessons=[]), {}) == "no Student ID"
t = students._text([dict(id="S001", name="S001")], [], [], 0); assert t == "Published timetable updated for S001.", t
assert students._text([], [dict(id="S002", name="S002")], [], 0) == "S002 removed from the published timetable."
assert students._text([], [], [dict(id="S003", name="S003", why="no class")], 0) == "Published timetable not changed for S003: no class."

# ---- an upload is cleaned before anything is kept
import openpyxl, pickle  # noqa: E402
from no_names_scan import watch_models, _walk  # noqa: E402
from ttgen.database import write_db  # noqa: E402
from ttgen.export import model_from_files  # noqa: E402
from ttgen.samples import primary  # noqa: E402

def tt_folders(): return glob.glob(os.path.join(tempfile.gettempdir(), "tt-*"))
def lessons_xlsx(sp, path, rows=1):
    lv = sp["classes"][0]["level"]; days = list(sp["day_structure"][lv]); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for i in range(rows):
        p1 = sp["day_structure"][lv][days[i]].index("L")
        ws.append([i + 1, days[i], p1, p1, 1, "", "", lv, "", sp["classes"][0]["class"], sp["subjects"][i]["subject"], "Entire Class", sp["teachers"][i]["name"], "", "", ""])
    wb.save(path); return path
def made_spec():
    sp = primary(); sp["students"] = [dict(s, id=f"S{i + 1:03d}", name=f"{SENT} Stu{i + 1}", groups=[]) for i, s in enumerate(sp["students"][:6])]
    return sp
def tmpf(name): return os.path.join(tempfile.mkdtemp(), name)
def draft_post(setup, tl, tname="timetable.xlsx"):
    with contextlib.ExitStack() as st:
        d = {"timetable": (st.enter_context(open(tl, "rb")), tname)}
        if setup: d["setup"] = (st.enter_context(open(setup, "rb")), "setup.xlsx")
        return c.post("/api/draft", data=d, content_type="multipart/form-data")

UP = made_spec(); ok(put(UP))
sf = tmpf("setup.xlsx"); write_template(UP, sf); lf = lessons_xlsx(UP, tmpf("timetable.xlsx"), 2); lf1 = lessons_xlsx(UP, tmpf("timetable.xlsx"), 1)
mm = model_from_files(sf, lf); dbf = tmpf("tt.sqlite"); write_db(mm, dbf, spec=mm["setup"])
for f in (sf, dbf): assert scan(os.path.dirname(f)) != [], "the made file must hold the name"
assert tt_folders() == []

with watch_models() as w:
    # /api/import answers with a setup that has no student names
    r = ok(upload(sf, "setup.xlsx")); assert len(r["students"]) == 6 and all("name" not in s for s in r["students"]) and SENT not in json.dumps(r)
    assert tt_folders() == []
    # the draft upload: a workbook pair, then a database alone
    j = ok(draft_post(sf, lf)); assert SENT not in json.dumps(j) and scan(DATA) == [], scan(DATA)
    j = ok(draft_post(None, dbf, "tt.sqlite")); assert scan(DATA) == [], scan(DATA)
    j = ok(draft_post(sf, lf1)); assert scan(DATA) == [], scan(DATA)          # replaces the draft: the one before is kept as a version
    assert tt_folders() == []
    # Save a version, Open a version
    v = ok(c.post("/api/draft/versions", json=dict(name="Mine"))); assert scan(DATA) == [], scan(DATA)
    ok(draft_post(None, dbf, "tt.sqlite"))
    ok(c.post(f"/api/draft/versions/{v['id']}/open")); assert scan(DATA) == [], scan(DATA)
    # an option added by upload and from the draft
    with open(sf, "rb") as a, open(lf, "rb") as b: o1 = ok(c.post("/api/options", data=dict(setup=(a, "setup.xlsx"), timetable=(b, "timetable.xlsx"), name="By upload"), content_type="multipart/form-data"))
    with open(dbf, "rb") as b: ok(c.post("/api/options", data=dict(timetable=(b, "tt.sqlite"), name="By database"), content_type="multipart/form-data"))
    ok(c.post("/api/options/draft", json=dict(name="From draft"))); assert scan(DATA) == [], scan(DATA)
    assert tt_folders() == []
    # an upload with a no-ID student is refused and the draft is as it was
    NOID = made_spec(); NOID["students"][2]["id"] = ""
    bsf = tmpf("setup.xlsx"); write_template(NOID, bsf); bdb = tmpf("bad.sqlite"); bm = model_from_files(bsf, lf); write_db(bm, bdb, spec=bm["setup"])
    d0 = c.get("/api/draft").get_json()
    for args in ((bsf, lf), (None, bdb, "bad.sqlite")):
        r = draft_post(*args); assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID"), r.get_data(as_text=True)
    assert c.get("/api/draft").get_json() == d0 and scan(DATA) == [] and tt_folders() == []
    r = upload(bsf, "bad.xlsx"); assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID")
    with open(bsf, "rb") as a, open(lf, "rb") as b: r = c.post("/api/options", data=dict(setup=(a, "s.xlsx"), timetable=(b, "t.xlsx")), content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID") and scan(DATA) == []
    # a fault inside the cleaning is a server error and leaves no folder behind
    real = nonames.clean_files
    def boom(*a, **k): raise RuntimeError("boom")
    nonames.clean_files = boom; A.app.logger.disabled = True   # the faults are meant: no trace in the output
    try:
        A.app.config["PROPAGATE_EXCEPTIONS"] = False
        for args in ((sf, lf), (None, dbf, "tt.sqlite")):
            assert draft_post(*args).status_code == 500
        assert upload(sf, "setup.xlsx").status_code == 500
    finally: nonames.clean_files = real; A.app.config["PROPAGATE_EXCEPTIONS"] = None; A.app.logger.disabled = False
    assert tt_folders() == [] and c.get("/api/draft").get_json() == d0
    assert glob.glob(os.path.join(tempfile.tempdir, "tmp*.xlsx")) == []   # /api/import's own temporary file is gone after the fault too
    # publish from the draft: the published model, its files and the zip hold no name
    jd = ok(draft_post(sf, lf)); assert jd["critical"] == 0, [w["text"] for w in jd["warnings"] if w["crit"]]; j = ok(c.post("/api/draft/publish")); assert j["published"] is True and scan(DATA) == [], scan(DATA)
    pub = store.published(); assert all(s["name"] == s["id"] for s in pub["model"]["students"]) and not _walk(pub["model"])
    from ttgen import export as _W   # a student's own view and the code slips are made from the published model: watched, and they see no name
    _W.student_view(pub["model"], pub["model"]["students"][0]); _W.code_slips_pdf(pub["model"], {x["id"]: "code" for x in pub["model"]["students"]}, "http://x/student", io.BytesIO())
    with zipfile.ZipFile(os.path.join(store.PUB, pub["meta"]["files"]["zip"])) as z: names = z.namelist()
    assert "Students/" + UP["students"][0]["class"] + "/S001.pdf" in names, names[:20]   # the ID once, never "S001 S001.pdf"
    books = [n for n in names if n.startswith("Students") and n.endswith(".pdf") and n.count("/") == 0]
    from ttgen import export as _E
    assert _E.student_label(dict(id="S001", name="S001")) == "S001" and _E.student_label(dict(id="S001", name="")) == "S001" and _E.student_label(dict(id="S001", name="Made Up")) == "S001 Made Up"
    pdir = tempfile.mkdtemp(); mm_ = dict(pub["model"]); mm_["students"] = [dict(pub["model"]["students"][0], name="Made Up")]
    _E.write_pdfs(mm_, pdir, kinds=("students",), individual=True, log=lambda *a: None)
    assert any(f == "S001 Made Up.pdf" for _, _, fs in os.walk(pdir) for f in fs), [f for _, _, fs in os.walk(pdir) for f in fs]   # a real name still gives "<id> <name>.pdf" (the skill)
    pdir = tempfile.mkdtemp(); _E.write_pdfs(pub["model"], pdir, kinds=("students",), individual=True, log=lambda *a: None)
    assert any(f == "S001.pdf" for _, _, fs in os.walk(pdir) for f in fs)
    with zipfile.ZipFile(os.path.join(store.PUB, pub["meta"]["files"]["zip"])) as z: assert not any("S001 S001" in n for n in z.namelist())
    from reportlab.pdfgen import canvas as _cv   # the Students book's outline entries, as write_pdfs makes them
    titles, real = [], _cv.Canvas.addOutlineEntry
    _cv.Canvas.addOutlineEntry = lambda self, t, *a, **k: (titles.append(t), real(self, t, *a, **k))[1]
    try: _E.write_pdfs(pub["model"], tempfile.mkdtemp(), kinds=("students",), individual=False, log=lambda *a: None)
    finally: _cv.Canvas.addOutlineEntry = real
    ol = titles
    assert "S001" in ol and "S001 S001" not in ol, ol
    st = students.status(); assert st["can_update"] is False and st["differ_n"] == 0 and st["same"] == st["listed"] == 6, st   # nothing to update
    # a student change follows onto the published timetable, then the files are made again
    sid = next(s["_id"] for s in get_spec()["spec"]["students"] if s["id"] == "S002")
    r = ok(post([["set", "students", sid, "name", SENT + " Again"], ["set", "students", sid, "class", UP["classes"][1]["class"]]], get_spec()["v"]))
    students.update_all(history.by_of("Tester", "password")); assert scan(DATA) == [], scan(DATA)
    assert next(x for x in store.published()["model"]["students"] if x["id"] == "S002")["cls"] == UP["classes"][1]["class"]   # it did follow
    # a published model from before this rule still holds names: the files made again from it do not
    with open(os.path.join(store.PUB, "model.pkl"), "rb") as f: old = pickle.load(f)
    old["students"][0]["name"] = SENT + " Old"; old["setup"]["students"][0]["name"] = SENT
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(old, f)
    assert scan(DATA) != []
    store.remake_files(); assert scan(DATA) == [], scan(DATA)
    assert tt_folders() == []
assert w.dirty() == [] and {"export_all", "student_view", "code_slips_pdf"} <= set(w.calls), (w.dirty(), w.calls)
# ---- a timetable workbook the exporter made from a setup with names (its Students grid, titles and contents links hold them): kept without them
from ttgen import export as _X  # noqa: E402
xf = tmpf("exported.xlsx"); _X.write_excel(mm, xf, log=lambda *a: None)
assert scan(os.path.dirname(xf)) != [], "the exporter's workbook must hold the name"
assert openpyxl.load_workbook(xf)["Students"]["A1"].value.startswith(SENT)
jx = ok(draft_post(sf, xf)); assert scan(DATA) == [], scan(DATA)
vx = ok(c.post("/api/draft/versions", json=dict(name="Exported"))); assert scan(DATA) == [], scan(DATA)
ok(draft_post(sf, xf)); ok(c.post(f"/api/draft/versions/{vx['id']}/open")); assert scan(DATA) == [], scan(DATA)
with open(sf, "rb") as a, open(xf, "rb") as b: ok(c.post("/api/options", data=dict(setup=(a, "setup.xlsx"), timetable=(b, "timetable.xlsx"), name="Exported"), content_type="multipart/form-data"))
ok(c.post("/api/options/draft", json=dict(name="Exported draft"))); assert scan(DATA) == [], scan(DATA)
jx = ok(draft_post(sf, xf)); assert jx["critical"] == 0, [w["text"] for w in jx["warnings"] if w["crit"]]
assert ok(c.post("/api/draft/publish"))["published"] is True and scan(DATA) == [], scan(DATA)
kept = [os.path.join(dp, f) for dp, _, fs in os.walk(DATA) for f in fs if f.startswith("timetable.") and f.endswith(".xlsx")]
assert kept and all("Students" not in (n := openpyxl.load_workbook(k, read_only=True).sheetnames) and "Lessons" in n for k in kept), kept
# a student named like a teacher's surname, a subject, a class code or a template word is kept: no upload is refused for a bare word that is not a student's label
for word in ("Tan", "English", UP["classes"][0]["class"], "Student"):
    w1 = made_spec(); w1["students"][0]["name"] = word; w1["teachers"][0]["name"] = "Adeline Tan"; w1["subjects"][0]["subject"] = "English"
    f1 = tmpf("setup.xlsx"); write_template(w1, f1); m1 = model_from_files(f1, lessons_xlsx(w1, tmpf("timetable.xlsx"), 1)); x1 = tmpf("exported.xlsx"); _X.write_excel(m1, x1, log=lambda *a: None)
    r = upload(f1, "setup.xlsx"); assert r.status_code == 200, (word, r.get_data(as_text=True)[:200])
    r = draft_post(f1, x1); assert r.status_code == 200, (word, r.get_data(as_text=True)[:200])
    assert scan(DATA) == [], scan(DATA)
    kept1 = nonames.workbook_students(os.path.join(DATA, "draft", "setup.xlsx"))   # the bare-word student's own name is gone from the kept setup's Name column
    assert len(kept1) == 6 and all(not r["name"] for r in kept1), (word, kept1)
# the sentinel only in the timetable file (the setup's Name column is empty, the exporter workbook's Students grid holds it): kept without it
w0 = made_spec()
for x in w0["students"]: x["name"] = ""
f0 = tmpf("setup.xlsx"); write_template(w0, f0); assert scan(os.path.dirname(f0)) == []
r = draft_post(f0, xf); assert r.status_code == 200, r.get_data(as_text=True)[:200]; assert scan(DATA) == [], scan(DATA)
# a second column of names under another heading (Student Name, Full name) is emptied too
for extra, rename in (("Student Name", None), (None, "Full name")):
    f2 = tmpf("setup.xlsx"); write_template(UP, f2); wb = openpyxl.load_workbook(f2); ws = wb["Students"]; hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID")
    if rename: ws.cell(hr, 2).value = rename
    else: ws.cell(hr, ws.max_column + 1).value = extra; [ws.cell(r, ws.max_column).__setattr__("value", SENT + " Extra") for r in range(hr + 1, hr + 4)]
    wb.save(f2); assert scan(os.path.dirname(f2)) != []
    r = draft_post(f2, lf); assert r.status_code == 200, (extra, rename, r.get_data(as_text=True)[:200]); assert scan(DATA) == [], (extra, rename, scan(DATA))
    r = upload(f2, "setup.xlsx"); assert r.status_code == 200 and SENT not in json.dumps(r.get_json()), (extra, rename); assert scan(DATA) == []
# /api/export keeps nothing and is not cleaned: the names it is given go into the zip the browser downloads, and nowhere on the disk
with open(sf, "rb") as a, open(lf, "rb") as b: r = c.post("/api/export", data=dict(setup=(a, "s.xlsx"), timetable=(b, "t.xlsx")), content_type="multipart/form-data")
assert r.status_code == 200 and SENT.encode() in zipfile.ZipFile(io.BytesIO(r.data)).read(next(n for n in zipfile.ZipFile(io.BytesIO(r.data)).namelist() if n.endswith(".sqlite"))) and scan(DATA) == [] and tt_folders() == []
print("ok")
