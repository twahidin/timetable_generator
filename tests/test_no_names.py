"""Plain-assert tests that no student's name is saved on the site's disk and saved words name a student by ID: .venv/bin/python tests/test_no_names.py"""
import copy, io, json, os, secrets, sys, tempfile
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

def ok(r, code=200): assert r.status_code == code, (r.status_code, r.get_data(as_text=True)[:300]); return r.get_json()
def put(spec, why="Saved"): return c.put("/api/setup", json=dict(spec=spec, why=why))
def get_spec(): return c.get("/api/setup").get_json()
def ids(): return sorted(s["id"] for s in get_spec()["spec"]["students"])
def s1_id(): return next(s["id"] for s in get_spec()["spec"]["students"] if s["_id"] == S1)
def post(ops, v): return c.post("/api/setup/changes", json=dict(client="t1", since=v, ops=ops))
def row(i, name, **k): return dict(id=i, name=name, **{"class": "1A", "level": "P1", "groups": []}, **k)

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
r = c.post("/api/import", data=dict(file=(open(p, "rb"), "bad.xlsx")), content_type="multipart/form-data")
assert r.status_code == 400 and r.get_json()["error"].startswith("1 student has no Student ID"), r.get_data(as_text=True)
r = c.post("/api/import", data=dict(file=(open(p.replace("bad", "bad"), "rb"), "bad.xlsx")), content_type="multipart/form-data")
write_template(good, p)
assert c.post("/api/import", data=dict(file=(open(p, "rb"), "good.xlsx")), content_type="multipart/form-data").status_code == 200
store.restore_point("test no-id point")   # a point from before this rule, with a no-ID student, made by hand
pt = sorted(f for f in os.listdir(store.HIST) if f.endswith(".json"))[-1]
x = json.load(open(os.path.join(store.HIST, pt))); x["spec"]["students"].append(stu("", SENT)); json.dump(x, open(os.path.join(store.HIST, pt), "w"))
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
old = json.load(open(store.SETUP_FILE)); old["spec"]["students"][0]["name"] = SENT; v0 = old["v"]; json.dump(old, open(store.SETUP_FILE, "w"))
assert scan(DATA) != []
g = get_spec(); assert g["v"] == v0 + 1 and all("name" not in s for s in g["spec"]["students"])
assert SENT not in open(store.SETUP_FILE).read()

# ---- published students: the record is the ID alone, and the words say the ID
assert students.key({"id": " S001 ", "name": "x"}) == "S001" and students.key({"name": SENT}) == ""
rec = students.record({"id": " S001 ", "name": SENT, "class": cls, "level": lv, "groups": ["g"]})
assert rec == dict(id="S001", name="S001", cls=cls, level=lv, groups=["g"])
assert students.why_not({"name": SENT, "class": cls}, dict(class_ix={}, lessons=[]), {}) == "no Student ID"
t = students._text([dict(id="S001", name="S001")], [], [], 0); assert t == "Published timetable updated for S001.", t
assert students._text([], [dict(id="S002", name="S002")], [], 0) == "S002 removed from the published timetable."
assert students._text([], [], [dict(id="S003", name="S003", why="no class")], 0) == "Published timetable not changed for S003: no class."
print("ok")
