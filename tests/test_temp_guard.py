"""Plain-assert tests for the guard on a step 8 draft that PR #137 started for some dates: such a draft is never
published as the main timetable. .venv/bin/python tests/test_temp_guard.py"""
import io, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import app as A, draft, store  # noqa: E402
from ttgen.template import write_template  # noqa: E402

c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": CODE}).status_code == 302

def workbook(rows):
    """a made-up Lessons workbook: rows = [dict(id, day, p, n, level, block, classes, subject, group, teachers)]"""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for r in rows:
        ws.append([r["id"], r["day"], r["p"], r["p"] + r["n"] - 1, r["n"], "", "", r["level"], r.get("block", ""), ", ".join(r["classes"]), r["subject"], r.get("group", "Entire Class"), ", ".join(r.get("teachers", [])), r.get("room", ""), "", r.get("rain", "")])
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()

def setup_bytes(spec):
    p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); return open(p, "rb").read()

assert c.put("/api/setup", json=A.sample("primary")).status_code == 200
SPEC = c.get("/api/setup").get_json()["spec"]
LEVEL = SPEC["classes"][0]["level"]
CA, CB = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL][:2]
DAYS = list(SPEC["day_structure"][LEVEL].keys())
L1 = SPEC["day_structure"][LEVEL][DAYS[0]].index("L")
SUBJ, SUBJ2 = SPEC["subjects"][0]["subject"], SPEC["subjects"][1]["subject"]
T1, T2 = [x["name"] for x in SPEC["teachers"]][:2]
R1, R2 = [v["room"] for v in SPEC["venues"] if (v.get("kind") or "classroom") == "classroom"][:2]
ROWS = [   # Band A: GA1 and GA2 at the same time; GB1 alone (no critical mistake on step 8)
    dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CA], subject=SUBJ, teachers=[T1], room=R1),
    dict(id=2, day=DAYS[1], p=L1, n=2, level=LEVEL, block="Band A", classes=[CA, CB], subject=SUBJ, group="GA1", teachers=[T1], room=R1),
    dict(id=2, day=DAYS[1], p=L1, n=2, level=LEVEL, block="Band A", classes=[CA, CB], subject=SUBJ2, group="GA2", teachers=[T2], room=R2),
    dict(id=3, day=DAYS[2], p=L1, n=1, level=LEVEL, classes=[CA, CB], subject=SUBJ2, group="GB1", teachers=[T2], room=R2),
]
PURPOSE = {"kind": "temporary", "name": "Orientation week"}   # what PR #137's step 8 Start wrote in the draft's meta.json

def upload(rows):
    """the rows become the draft on step 8, through the route; it has no critical mistake"""
    spec = store.setup_record()["spec"]
    r = c.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(spec)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx")), content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["critical"] == 0, (r.status_code, r.get_json().get("critical"))

def write_purpose(purpose):
    """the draft's meta.json with purpose (None: without one), written as PR #137 left it on disk"""
    meta = store.read_json(draft._p("meta.json"), {}) or {}; meta.pop("purpose", None)
    if purpose is not None: meta["purpose"] = dict(purpose)
    store.write_json(draft._p("meta.json"), meta)

def tree(folder):
    """every file under folder: {relative path: bytes}"""
    out = {}
    for root, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(root, f)
            with open(p, "rb") as fh: out[os.path.relpath(p, folder)] = fh.read()
    return out

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

@t
def a_draft_started_for_some_dates_is_refused():
    shutil.rmtree(store.PUB, ignore_errors=True); store._cache.update(stamp=None, value=None)
    upload(ROWS); write_purpose(PURPOSE)
    assert draft.TEMP_DRAFT == "This draft was started for some dates. Make it again as a special timetable, or open a saved version."
    r = c.post("/api/draft/publish", json={})
    assert r.status_code == 409 and r.get_json() == {"error": draft.TEMP_DRAFT}, (r.status_code, r.get_json())
    assert store.published() is None and not os.path.exists(store.PUB) and not os.path.exists(store.PUB + ".new")   # nothing was written
    assert store.read_json(draft._p("meta.json"), {})["purpose"] == PURPOSE                                       # the draft is left as it is

@t
def a_published_main_timetable_is_left_as_it_is():
    shutil.rmtree(store.PUB, ignore_errors=True); store._cache.update(stamp=None, value=None)
    upload(ROWS); assert c.post("/api/draft/publish", json={}).status_code == 200
    before, at = tree(store.PUB), store.published()["meta"]["published_at"]
    upload(ROWS[:2]); write_purpose(PURPOSE)
    r = c.post("/api/draft/publish", json={})
    assert r.status_code == 409 and r.get_json() == {"error": draft.TEMP_DRAFT}, (r.status_code, r.get_json())
    assert tree(store.PUB) == before and store.published()["meta"]["published_at"] == at

@t
def the_same_draft_without_purpose_publishes():
    shutil.rmtree(store.PUB, ignore_errors=True); store._cache.update(stamp=None, value=None)
    upload(ROWS); write_purpose(PURPOSE); write_purpose(None)
    r = c.post("/api/draft/publish", json={})
    assert r.status_code == 200 and r.get_json()["published"] is True, (r.status_code, r.get_json())
    assert store.published() is not None and len(store.published()["model"]["lessons"]) == len(ROWS)

@t
def a_main_purpose_is_no_reason():   # PR #137 wrote no purpose for a main draft; one written as "main" is not refused either
    shutil.rmtree(store.PUB, ignore_errors=True); store._cache.update(stamp=None, value=None)
    upload(ROWS); write_purpose({"kind": "main"})
    r = c.post("/api/draft/publish", json={})
    assert r.status_code == 200 and r.get_json()["published"] is True, (r.status_code, r.get_json())

print(f"{COUNT} temporary draft guard checks passed")
