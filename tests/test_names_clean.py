"""Plain-assert tests of the one-off clean of student names on a data folder as main (097e89e) left it: .venv/bin/python tests/test_names_clean.py
The old-shape folder is made at test time by main's own code (tests/make_old_data.py run in a scratch worktree of main), then hand-made
additions are laid on it; nothing of it is kept."""
import json, os, pickle, re, secrets, shutil, sqlite3, subprocess, sys, tempfile, textwrap, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
tempfile.tempdir = tempfile.mkdtemp()
SCRATCH = tempfile.mkdtemp()
DATA = os.path.join(SCRATCH, "data")
MAIN = "097e89e"
PY = sys.executable
ENV = dict(os.environ, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4),
           TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
ENV.pop("HEADS_CODE", None)
from no_names_scan import SENT, scan  # noqa: E402

# ---- step 0: the old-shape folder, written by main's own code
OLD = os.path.join(SCRATCH, "old")
wt = os.path.join(SCRATCH, "main")
subprocess.run(["git", "-C", ROOT, "worktree", "add", "--detach", wt, MAIN], check=True, capture_output=True)
try:
    r = subprocess.run([PY, os.path.join(ROOT, "tests", "make_old_data.py"), wt, OLD], cwd=wt, env=dict(ENV, PYTHONPATH=wt), capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), (r.stdout[-2000:], r.stderr[-3000:])
finally:
    subprocess.run(["git", "-C", ROOT, "worktree", "remove", "--force", wt], capture_output=True)
assert not os.path.exists(wt)

# ---- the hand-made additions
NOID = SENT + " Noid"   # a student with no ID: main kept the name in the ID's place
def jload(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def jsave(p, x):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False)

setup = jload(os.path.join(OLD, "setup.json"))
row = dict(next(s for s in setup["spec"]["students"] if s["id"] == "S001"))
CLS, LV = row["class"], row["level"]
S001_RID = row["_id"]
setup["spec"]["students"].append({"_id": "noidrow001", "name": NOID, "class": CLS, "level": LV, "groups": []})
V0 = setup["v"]; jsave(os.path.join(OLD, "setup.json"), setup)
jsave(os.path.join(OLD, "setup_history", "1797000000000.json"), dict(what="Saved", saved_at="1 Dec 2026, 09:00", ts=1797000000.0, v=1, spec=setup["spec"], who="Unknown"))
with open(os.path.join(OLD, "setup_history", "1.json"), "wb") as f: f.write(b"\x00\xff{{ not json " + SENT.encode() + b" \x01")   # a restore point that cannot be read
jsave(os.path.join(OLD, "runs", "x", "work.json"), setup["spec"])
hist = os.path.join(OLD, "history", sorted(os.listdir(os.path.join(OLD, "history")))[-1])
def line(**e): return json.dumps(dict(dict(who=None, **{"as": "Shared committee code"}, via="shared", ts=1797000000.0, at="2026-12-01T09:00:00+08:00"), **e), ensure_ascii=False) + "\n"
with open(hist, "a", encoding="utf-8") as f:
    f.write(line(kind="setup", batch="bhand0001", v=3, op="add", section="students", row=S001_RID, field=None, was=None, now=dict(row, name=SENT), label=SENT, depts=[], where="Students", text=f"Added {SENT}", id="h1799999999999001"))
    f.write(line(kind="students-published", text=f"Published timetable updated for {SENT} (S001).", where="Students", id="h1799999999999002"))
    f.write(line(kind="look", where="Student codes", text=f"Looked up the code of {SENT} ({CLS})", people=[], id="h1799999999999003"))
    f.write(line(kind="setup", batch="bhand0002", v=4, op="add", section="students", row="noidrow001", field=None, was=None, now={"_id": "noidrow001", "name": NOID, "class": CLS}, label=NOID, depts=[], where="Students", text=f"Added {NOID}", id="h1799999999999004"))
    f.write(line(kind="setup", batch="bhand0004", v=5, op="set", section="students", row="ghostrow01", field="class", was="1A", now="1B", label=SENT + " Gone", depts=[], where="Students", text=f"{SENT} Gone: class 1A → 1B", id="h1799999999999006"))   # a name found only here
    f.write(line(kind="students-published", text=f"Published timetable updated for 2 students. {SENT} Ghost (S777) removed from the published timetable.", where="Students", id="h1799999999999007"))
    f.write(line(kind="look", where="Student codes", text=f"Looked up the code of {SENT} Ghost ({CLS})", people=[], id="h1799999999999008"))
    f.write(line(kind="setup", batch="bnew0001", v=9, op="del", section="students", row="row777", field=None, was={"_id": "row777", "id": "S777"}, now=None, label="S777",
                 depts=[], where="Students", text="Deleted S777", ts=time.time() + 3600, id="h1799999999999009"))   # written by the new code (after the clean started): left as it is
    f.write(line(kind="setup", batch="bhand0003", v=5, op="set", section="classes", row="c1", field="note", was="", now="Tan", label="1A", depts=[], where="Step 2 · Classes", text="1A: note (none) → Tan", id="h1799999999999005"))
SCHED = dict(id="ex1", kind="exam", name="Mid-year", levels=[LV], classes=[CLS], papers=[dict(id="p1", level=LV, subject="English", paper="1", who="students", students=["S001", NOID], minutes=60)],
             access=[dict(student=NOID, extra=25), dict(student="S001", extra=10)],
             made=dict(seats={"2027-05-01 08:00": {"Hall": [["S001", 1], [NOID, 2]]}}, unseated={"2027-05-01 08:00": [NOID]}, duties=[]))
jsave(os.path.join(OLD, "exams", "schedules", "ex1.json"), SCHED)
mp = os.path.join(OLD, "published", "model.pkl")   # the published model as main made it with a no-ID student in it
with open(mp, "rb") as f: m = pickle.load(f)
m["students"].append(dict(id=NOID, name=NOID, cls=CLS, level=LV, groups=[])); m["setup"]["students"].append({"name": NOID, "class": CLS, "level": LV})
with open(mp, "wb") as f: pickle.dump(m, f)
odb = next(os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(OLD, "options")) for f in fs if f == "timetable.sqlite")
con = sqlite3.connect(odb); con.execute("INSERT INTO students VALUES (?, ?, ?, ?)", (NOID, NOID, CLS, LV)); con.commit(); con.close()

# every place holds the name before the clean: the clean cannot pass on an empty fixture
before = scan(OLD)
for where in ("setup.json", "setup_history/1.json", "setup_history/1797000000000.json", "runs/x/work.json", "draft/setup.xlsx", "draft_versions/", "options/",
              "published/model.pkl", "published/setup.xlsx", "history/", "exams/schedules/ex1.json"):
    assert any(b == where or (where.endswith("/") and b.startswith(where)) for b in before), (where, before)
assert any(b.startswith("published/") and b.endswith(".zip") for b in before), before
for where in ("draft/timetable.xlsx", "published/timetable.xlsx"):   # the timetable workbooks are the exporter's, with the Students grid that holds the name
    assert where in before and "Students" in __import__("openpyxl").load_workbook(os.path.join(OLD, where), read_only=True).sheetnames, (where, before)
assert any(b.startswith("draft_versions/") and b.endswith("/timetable.xlsx") for b in before), before
shutil.copytree(OLD, DATA)
import openpyxl as _ox   # an old kept setup.xlsx with a second column of names under another heading: the clean empties it too (the reader never read it)
_vs = next(os.path.join(DATA, "draft_versions", d, "setup.xlsx") for d in sorted(os.listdir(os.path.join(DATA, "draft_versions"))))
_wb = _ox.load_workbook(_vs); _ws = _wb["Students"]; _hr = next(r for r in range(1, 9) if _ws.cell(r, 1).value == "Student ID"); _c = _ws.max_column + 1
_ws.cell(_hr, _c).value = "Student Name"; _ws.cell(_hr + 1, _c).value = SENT + " Extra"; _wb.save(_vs)
assert os.path.join("draft_versions", os.path.basename(os.path.dirname(_vs)), "setup.xlsx") in scan(DATA)

# ---- the clean, in this process
os.environ.update(ENV, DATA_DIR=DATA)
import contextlib, io  # noqa: E402
import names_clean, store, nonames  # noqa: E402
from no_names_scan import watch_models  # noqa: E402
assert names_clean.report() is None
import openpyxl  # a kept file is never replaced by one the site cannot read
for nm, sheet, good in (("timetable.xlsx", "Lessons", True), ("timetable.xlsx", "Students", False), ("setup.xlsx", "Settings", True), ("setup.xlsx", "Lessons", False)):
    d = tempfile.mkdtemp(); fp = os.path.join(d, nm); w_ = openpyxl.Workbook(); w_.active.title = sheet; w_.save(fp)
    try: names_clean._check_file(fp); assert good, (nm, sheet)
    except ValueError: assert not good, (nm, sheet)
err = io.StringIO()
with contextlib.redirect_stderr(err):
    r0 = names_clean.run()
    assert r0["state"] == "listing" and r0["removed_students"] == 1 and r0["changed"] > 10, r0   # the rewrites are done and the site may answer: the listing runs in the background
    assert names_clean.report()["state"] in ("listing", "done")
    r = names_clean.wait()
said = err.getvalue().strip().split("\n")
assert said[0] == "warning: the clean of student names left a file as it was (UnicodeDecodeError)", said   # the unreadable restore point, by its kind alone
assert len(said) == 3 and re.fullmatch(r"The clean of student names took \d+ s and changed \d+ files, removed 1 students with no ID\.", said[1]), said
assert said[2] == "The clean of student names found 1 files to look at.", said
assert r["state"] == "done" and "listed" not in r and r["removed_students"] == 1 and r["changed"] == r0["changed"], r
assert r["left"] == ["setup_history/1.json"], r["left"]
assert scan(DATA) == ["setup_history/1.json"], scan(DATA)
assert names_clean.report() == r and names_clean.run() is None and names_clean.report() == r   # once
assert not [f for dp, _, fs in os.walk(DATA) for f in fs if f.startswith(names_clean.TMP)]
with open(os.path.join(DATA, "setup_history", "1.json"), "rb") as f: assert SENT.encode() in f.read()   # what cannot be read is not touched

# the setup: no name, no row with no ID, a new version so every browser fetches it again
x = jload(store.SETUP_FILE)
assert x["v"] == V0 + 1 and [s["id"] for s in x["spec"]["students"]] == ["S001", "S002"] and all("name" not in s for s in x["spec"]["students"]), x["spec"]["students"]
assert nonames.no_id(jload(os.path.join(DATA, "runs", "x", "work.json"))) == 0
assert nonames.no_id(jload(os.path.join(DATA, "setup_history", "1797000000000.json"))["spec"]) == 0

# the history: the words name the ID, or say the name was taken out
ents = {e["id"]: e for e in map(json.loads, (l for l in open(hist.replace(OLD, DATA), encoding="utf-8").read().split("\n") if l.strip()))}
texts = [e.get("text") for e in ents.values()]
assert ents["h1799999999999001"]["text"] == "Added S001" and ents["h1799999999999001"]["label"] == "S001" and "name" not in ents["h1799999999999001"]["now"]
assert ents["h1799999999999002"]["text"] == "Published timetable updated for S001."
assert ents["h1799999999999003"]["text"] == f"Looked up the code of S001 ({CLS})"
assert ents["h1799999999999004"]["text"] == names_clean.GONE and ents["h1799999999999004"]["label"] is None
assert ents["h1799999999999005"]["text"] == "1A: note (none) → Tan"   # not about a student: as it was
assert ents["h1799999999999006"]["text"] == names_clean.GONE and ents["h1799999999999006"]["label"] is None   # no ID known: the words go
assert ents["h1799999999999007"]["text"] == "Published timetable updated for 2 students. S777 removed from the published timetable."
assert ents["h1799999999999008"]["text"] == names_clean.GONE
assert ents["h1799999999999009"]["text"] == "Deleted S777" and ents["h1799999999999009"]["label"] == "S777"   # the new code's words: not touched
for t in ("Added S003", "S002: name changed (name removed)", "Deleted S003", "Refused: S001: level → P1", "Looked up the code of S001 (" + CLS + ")"):
    assert t in texts, (t, texts)
ren = next(e for e in ents.values() if e.get("text") == "S002: name changed (name removed)")
assert ren["was"] is None and ren["now"] is None and ren["label"] == "S002"

# the exam schedule: the student with no ID is gone from the papers, access arrangements and made seats; the others stay
s = jload(os.path.join(DATA, "exams", "schedules", "ex1.json"))
assert s["papers"][0]["students"] == ["S001"] and s["access"] == [dict(student="S001", extra=10)] and s["made"]["seats"] == {"2027-05-01 08:00": {"Hall": [["S001", 1]]}}
assert s["made"]["unseated"] == {"2027-05-01 08:00": []}

# the option's database: the student with no ID is removed, the others are named by ID
con = sqlite3.connect(odb.replace(OLD, DATA)); rows = sorted(con.execute("SELECT id, name FROM students").fetchall()); con.close()
assert rows == [("S001", "S001"), ("S002", "S002")], rows

# the published timetable: the model by ID, its problems worked out again, the files to download gone until they are made again
pub = store.published(); meta = pub["meta"]
assert sorted(x["id"] for x in pub["model"]["students"]) == ["S001", "S002"] and all(x["name"] == x["id"] for x in pub["model"]["students"])
assert meta["files"] == {} and meta["files_behind"] is True and meta["students"] == 2 and store.files_stale(meta)
assert sorted(os.listdir(store.PUB)) == ["meta.json", "model.pkl", "setup.xlsx", "timetable.xlsx"], os.listdir(store.PUB)
import app as A, students, history  # noqa: E402   (the start's own call finds MARK and does nothing)
c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": ENV["COMMITTEE_CODE"]}).status_code == 302
for what in ("/files/excel", "/files/zip", "/files/book/students"): assert c.get(what).status_code == 404, what
with watch_models() as w:
    assert students.files_now() is True
assert w.dirty() == [] and "export_all" in w.calls, (w.dirty(), w.calls)
assert scan(DATA) == ["setup_history/1.json"], scan(DATA)
assert c.get("/files/excel").status_code == 200 and not store.files_stale(store.published()["meta"])
# the setup reads as before, and Put back of a cleaned entry answers in words
g = c.get("/api/setup").get_json(); assert [s["id"] for s in g["spec"]["students"]] == ["S001", "S002"]
dl = next(e for e in ents.values() if e.get("text") == "Deleted S003")
def after_back(r, ids):
    """a put back that must be made: it answers 200 "Put back.", and the setup then still holds no name and the students expected"""
    assert r.status_code == 200 and r.get_json() == {"done": True, "text": "Put back."}, (r.status_code, r.get_json())
    sp = c.get("/api/setup").get_json()["spec"]["students"]
    assert all("name" not in x for x in sp) and sorted(x["id"] for x in sp) == ids, sp
    assert not nonames.Words([SENT]).walk(sp)
# the delete of S003 (main's entry, cleaned to "Deleted S003"): S003 is not on the list now, so putting it back adds the row, by ID, with no name
after_back(c.post("/api/history/back", json=dict(id=dl["id"])), ["S001", "S002", "S003"])
# the rename of S002 (cleaned to "S002: name changed (name removed)"): its was and now are None, so putting it back changes nothing that holds a name
after_back(c.post("/api/history/back", json=dict(id=ren["id"])), ["S001", "S002", "S003"])
# (the hand-made entries h1799...: their ids are bigger than any the site writes, so once the site writes a line history.find stops before them
# and they cannot be put back here; that is the fixture's doing, not the clean's)

# exam schedules lose a removed ID only where students are held: a teacher with the same words stays
X = {"going": ["Ab Cd"], "papers": [{"id": "p", "students": ["Ab Cd", "S1"]}], "access": [{"student": "Ab Cd", "extra": 5}],
     "made": {"duties": [{"who": "Ab Cd"}], "seats": {"k": {"Hall": [["Ab Cd", 1], ["S1", 2]]}}, "unseated": {"k": ["Ab Cd"]}},
     "approved": {"made": {"seats": {"k": {"Ab Cd": [["Ab Cd", 1]]}}}}, "rooms": {"Ab Cd": {"seats": 30}}}
assert names_clean._drop(X, {"Ab Cd"}) == {"going": ["Ab Cd"], "papers": [{"id": "p", "students": ["S1"]}], "access": [],
                                          "made": {"duties": [{"who": "Ab Cd"}], "seats": {"k": {"Hall": [["S1", 2]]}}, "unseated": {"k": []}},
                                          "approved": {"made": {"seats": {"k": {"Ab Cd": []}}}}, "rooms": {"Ab Cd": {"seats": 30}}}   # a room or sitting named like a student stays
# a database whose only name was a student with no ID: removed, and not left in its free pages
dbp = os.path.join(tempfile.mkdtemp(), "t.sqlite"); con = sqlite3.connect(dbp)
con.execute("CREATE TABLE students (id TEXT PRIMARY KEY, name TEXT, class_name TEXT, level TEXT)"); con.execute("CREATE TABLE student_groups (student TEXT, group_code TEXT)")
con.execute("CREATE TABLE meta (key TEXT, value TEXT)"); con.execute("INSERT INTO meta VALUES ('setup', ?)", (json.dumps({"students": [{"name": NOID}, {"id": "S1"}]}),))
con.execute("INSERT INTO meta VALUES ('checks', ?)", (json.dumps({"problems": [f"1 student has two lessons at the same time, e.g. {NOID}."]}),))   # main's check words: the ID was the name
con.executemany("INSERT INTO students VALUES (?, ?, '1A', 'P1')", [(NOID, NOID), ("S1", "S1")]); con.execute("INSERT INTO student_groups VALUES (?, 'G')", (NOID,)); con.commit(); con.close()
k = names_clean._Clean({}); k.gone = {NOID}; k.db_gone(dbp)
assert SENT.encode() not in open(dbp, "rb").read()
con = sqlite3.connect(dbp); assert con.execute("SELECT id FROM students").fetchall() == [("S1",)] and json.loads(con.execute("SELECT value FROM meta WHERE key = 'setup'").fetchone()[0]) == {"students": [{"id": "S1"}]}
assert json.loads(con.execute("SELECT value FROM meta WHERE key = 'checks'").fetchone()[0]) == {"problems": ["1 student has two lessons at the same time, e.g. a student."]}; con.close()

# a path to look at is cut short before a part that holds a name
k = names_clean._Clean({}); k.names = {SENT}; k.words = nonames.Words(k.names)
k.left = [os.path.join("runs", "x", SENT + " S001.pdf"), os.path.join(SENT, "a.txt"), "setup_history/1.json", os.path.join("runs", "x", SENT + ".pdf")]
assert k.left_list() == ["./", "runs/x/", "setup_history/1.json"], k.left_list()
# the marker of a clean cut short lends its counts
k = names_clean._Clean(dict(changed=5, removed_students=2)); k.changed = 1
mk = names_clean.MARK; names_clean.MARK = os.path.join(tempfile.mkdtemp(), "m.json")
try: got = k.mark("running")
finally: names_clean.MARK = mk
assert (got["changed"], got["removed_students"], got["state"]) == (6, 2, "running"), got


# ---- a start of the site on a fresh old-shape folder cleans before the first request
def started(script, data):
    out = subprocess.run([PY, "-c", textwrap.dedent(script)], cwd=ROOT, env=dict(ENV, DATA_DIR=data, PYTHONPATH=ROOT + os.pathsep + os.path.join(ROOT, "tests")),
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), (out.stdout[-2000:], out.stderr[-3000:])
    return out

D2 = os.path.join(SCRATCH, "d2"); shutil.copytree(OLD, D2)
o = started("""
    import names_clean
    assert names_clean.report() is None
    import app
    r = names_clean.wait()
    assert r and r["state"] == "done" and r["removed_students"] == 1 and r["left"] == ["setup_history/1.json"], r
    from no_names_scan import scan
    import store
    assert scan(store.DATA) == ["setup_history/1.json"], scan(store.DATA)
    print("ok")
""", D2)
assert SENT not in o.stdout + o.stderr

# ---- a restart during the listing does only the listing, in the background: with no name left on the disk it cannot look, says so (listed False) and keeps what was listed
D6 = os.path.join(SCRATCH, "d6"); shutil.copytree(DATA, D6)
jsave(os.path.join(D6, "names_clean.json"), dict(state="listing", at="18 Dec 2026, 09:00", changed=7, removed_students=1, left=["setup_history/1.json"]))
o = started("""
    import names_clean
    import app
    r = names_clean.wait()
    assert r["state"] == "done" and r["listed"] is False and r["changed"] == 7 and r["removed_students"] == 1 and r["left"] == ["setup_history/1.json"], r
    assert names_clean.run() is None
    print("ok")
""", D6)
assert SENT not in o.stdout + o.stderr and "could not look for what is left" in o.stderr, o.stderr

# ---- a start that finds the clean cut short ("running") answers at once and finishes it in the background
D3 = os.path.join(SCRATCH, "d3"); shutil.copytree(OLD, D3)
jsave(os.path.join(D3, "names_clean.json"), dict(state="running", at="18 Dec 2026, 09:00", changed=3, removed_students=0, left=[]))
o = started("""
    import threading, time
    import names_clean
    gate = threading.Event(); real = names_clean._Clean.go
    def slow(self, background=False):
        assert gate.wait(60)
        return real(self, background)
    names_clean._Clean.go = slow   # the clean in the background waits until the site has answered
    t = time.time()
    import app
    assert names_clean.report()["state"] == "running"
    assert app.app.test_client().get("/healthz").status_code == 200
    gate.set()
    names_clean._bg["thread"].join(300)
    r = names_clean.report()
    assert r["state"] == "done" and r["changed"] > 3 and r["removed_students"] == 1 and r["left"] == ["setup_history/1.json"], r
    from no_names_scan import scan
    import store
    assert scan(store.DATA) == ["setup_history/1.json"], scan(store.DATA)
    assert names_clean.run() is None and names_clean._bg["thread"] is not None
    print("ok")
""", D3)
assert SENT not in o.stdout + o.stderr

# ---- a start cut between a folder swap's two renames: no published/ (or draft/), only the leftovers. The most complete one is put back and cleaned
def shape(name, make):
    d = os.path.join(SCRATCH, name); shutil.copytree(OLD, d)
    pub = os.path.join(d, "published")
    meta = jload(os.path.join(pub, "meta.json")); meta["which"] = "old"; jsave(os.path.join(pub, "meta.json"), meta)
    os.rename(pub, pub + ".old")
    make(d, pub)
    return d
def copy_as(d, pub, suffix, which, drop=None):
    shutil.copytree(pub + ".old", pub + suffix)
    m = jload(os.path.join(pub + suffix, "meta.json")); m["which"] = which; jsave(os.path.join(pub + suffix, "meta.json"), m)
    if drop: os.remove(os.path.join(pub + suffix, drop))
CHECK = """
    import names_clean, store, os
    from no_names_scan import scan
    names_clean.run(); r = names_clean.wait()
    assert r["state"] == "done" and r["left"] == ["setup_history/1.json"], r
    pub = store.published(); assert pub is not None and pub["meta"]["which"] == {which!r}, pub and pub["meta"].get("which")
    assert sorted(x["id"] for x in pub["model"]["students"]) == ["S001", "S002"] and pub["meta"]["files_behind"] is True
    assert not [f for f in os.listdir(store.DATA) if f.startswith(("published.", "draft."))], os.listdir(store.DATA)
    assert scan(store.DATA) == ["setup_history/1.json"], scan(store.DATA)
    import draft; assert draft.exists()
    print("ok")
"""
d = shape("s1", lambda d, pub: copy_as(d, pub, ".new", "new"))                  # a publish cut short: .old and a whole .new
os.rename(os.path.join(d, "draft"), os.path.join(d, "draft.old")); shutil.copytree(os.path.join(d, "draft.old"), os.path.join(d, "draft.new"))   # and a draft swap the same way
dm = jload(os.path.join(d, "draft.new", "meta.json")); dm["which"] = "new"; jsave(os.path.join(d, "draft.new", "meta.json"), dm)
started(CHECK.format(which="new") + """
    import store; assert store.read_json(os.path.join(draft.DIR, "meta.json"), {}).get("which") == "new"
""", d)
started(CHECK.format(which="files"), shape("s2", lambda d, pub: copy_as(d, pub, ".files", "files")))   # a remake of the files cut short
started(CHECK.format(which="old"), shape("s3", lambda d, pub: copy_as(d, pub, ".new", "new", drop="model.pkl")))   # a .new not whole: the .old goes back
# a published folder whose meta.json is missing: nothing in it is deleted or changed, and it is listed to look at
d = os.path.join(SCRATCH, "s4"); shutil.copytree(OLD, d); os.remove(os.path.join(d, "published", "meta.json")); kept = sorted(os.listdir(os.path.join(d, "published")))
started("""
    import names_clean, store, os
    names_clean.run(); r = names_clean.wait()
    assert "published" in r["left"] and sorted(os.listdir(store.PUB)) == {kept!r}, (r, os.listdir(store.PUB))
    print("ok")
""".format(kept=kept), d)
# ---- a roll-back between two starts: the clean began (started is kept), the old version ran again and wrote a line with a name after that
# time; the resumed clean cleans that line too, and still leaves a line the new code wrote as it is
d = os.path.join(SCRATCH, "s5"); shutil.copytree(OLD, d)
t0 = time.time() - 600
jsave(os.path.join(d, "names_clean.json"), dict(state="running", at="18 Dec 2026, 09:00", started=t0, changed=0, removed_students=0, left=[]))
h5 = hist.replace(OLD, d)
with open(h5, "a", encoding="utf-8") as f:
    f.write(line(kind="look", where="Student codes", text=f"Looked up the code of {SENT} ({CLS})", people=[], ts=t0 + 60, id="h1799999999999101"))
    f.write(line(kind="setup", batch="bnew0002", v=9, op="del", section="students", row="row778", field=None, was={"_id": "row778", "id": "S778"}, now=None,
                 label="S778", depts=[], where="Students", text="Deleted S778", ts=t0 + 120, id="h1799999999999102"))
before = [l for l in open(h5, encoding="utf-8") if '"h1799999999999102"' in l]
started("""
    import names_clean, json
    from no_names_scan import scan
    import store
    r = names_clean._Clean(names_clean.report()).go(background=True)
    assert r["state"] == "done" and r["started"] == {t0!r}, r
    ents = {{e["id"]: e for e in map(json.loads, (l for l in open({h5!r}, encoding="utf-8") if l.strip()))}}
    assert ents["h1799999999999101"]["text"] == "Looked up the code of S001 ({cls})", ents["h1799999999999101"]["text"]
    assert scan(store.DATA) == ["setup_history/1.json"], scan(store.DATA)
    print("ok")
""".format(t0=t0, h5=h5, cls=CLS), d)
assert [l for l in open(h5, encoding="utf-8") if '"h1799999999999102"' in l] == before   # the new code's line: byte for byte as it was
shutil.rmtree(SCRATCH, ignore_errors=True)
print("ok")
