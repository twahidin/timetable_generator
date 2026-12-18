"""Plain-assert tests of GET /api/student-names and of the pages that show names on the setup's Students step, the
staff look-up page and the Admin list: .venv/bin/python tests/test_student_names.py
No test talks to Google: student_names.fetch is replaced. Made-up names only."""
import json, os, pickle, secrets, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
DATA = tempfile.mkdtemp(); tempfile.tempdir = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "STUDENT_NAMES_SHEET", "STUDENT_NAMES_TAB", "STUDENT_NAMES_KEY"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
import access, app as A, history as H, store, student_names as N  # noqa: E402
from accounts import passwords as PW, people as P  # noqa: E402
from no_names_scan import SENT, scan  # noqa: E402
from relief import people as RP  # noqa: E402
from ttgen.samples import secondary  # noqa: E402

ALICIA, JOSEPH, DANIEL = "Alicia Tan", "Joseph Lim", "Daniel Wong"
PWS = {ALICIA: secrets.token_hex(8), JOSEPH: secrets.token_hex(8)}
USERS = {ALICIA: "alicia.tan", JOSEPH: "joseph.lim"}
TEACHERS = [dict(name=ALICIA, dept="MA"), dict(name=JOSEPH, dept="EL"), dict(name=DANIEL, dept="SC", role="HOD")]
pub = RP.fake_pub(TEACHERS); pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
PUBLISHED = [dict(id="S001", name="S001", cls="1A"), dict(id="S002", name="S002", cls="1A"), dict(id="S003", name="S003", cls="1B")]
pub["model"].update(classes=[dict(name="1A", level="Sec 1"), dict(name="1B", level="Sec 1")], class_ix={}, teacher_ix={}, room_ix={}, students=PUBLISHED)
os.makedirs(store.PUB, exist_ok=True)
with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"]); store._cache.update(stamp=None, value=None)
P.update(lambda d: [d["people"].setdefault(n, {}).update(r) for n, r in {
    ALICIA: dict(group="committee", username=USERS[ALICIA], pw=PW.hash_pw(PWS[ALICIA]), extras=dict(relief=False, exams=None, admin=True)),
    JOSEPH: dict(group="committee", username=USERS[JOSEPH], pw=PW.hash_pw(PWS[JOSEPH]))}.items()])
SETUP = secondary(); SETUP["students"] = [{"id": "S001", "class": "1A", "groups": []}, {"id": "S900", "class": "1A", "groups": []}]   # S900 is only on the draft
store.replace_setup(SETUP, "Saved")

COUNT = 0
def t(f):
    global COUNT
    A.limiter.fails.clear(); A.lockout.fails.clear()
    f(); COUNT += 1
    return f

SHEET = SENT + "Sheet"
rows = [["Student ID", "Name"], ["S001", "Kim " + SENT], ["S002", "Ann Bee"], ["S900", "Zed Draft"], ["S777", "Not On Site"], ["S003", "ann Cee"]]
N._reset()
N.fetch = lambda: [list(r) for r in rows]
def on():
    os.environ.update(STUDENT_NAMES_SHEET="Sheet-Id-Test1", STUDENT_NAMES_KEY=json.dumps({"made_up": "k"})); N._reset(); N.refresh()
def off():
    os.environ.pop("STUDENT_NAMES_SHEET", None); os.environ.pop("STUDENT_NAMES_KEY", None); N._reset()

def by_password(name):
    c = A.app.test_client(); r = c.post("/login/password", data=dict(username=USERS[name], password=PWS[name])); assert r.status_code == 302, r.status_code; return c
def shared(role):
    c = A.app.test_client()
    with c.session_transaction() as s: s["role"] = role
    return c
def person_code(name):
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(who=name, via="code", n=P.record(P.load(), name)["n"])
    return c
def mine(sid):
    c = A.app.test_client(); assert c.post("/login", data=dict(code=access.personal_code(sid))).status_code == 302; return c

URL = "/api/student-names"
FULL = {"S001": "Kim " + SENT, "S002": "Ann Bee", "S900": "Zed Draft", "S003": "ann Cee"}

@t
def with_no_sheet_set_up_it_says_not_ready():
    off(); r = by_password(ALICIA).get(URL)
    assert r.status_code == 200 and r.get_json() == {"names": {}, "ready": False}, r.get_json()
    assert r.headers["Cache-Control"] == "private, no-store"

@t
def the_admin_sees_the_names_of_the_students_on_the_two_lists_only():
    on(); c = by_password(ALICIA)
    r = c.get(URL); j = r.get_json()
    assert r.status_code == 200 and j["ready"] is True and r.headers["Cache-Control"] == "private, no-store"
    assert j["names"] == FULL, j                                                      # the draft's S001 and S900 and the published S001, S002, S003; never S777
    assert c.get(URL + "?for=setup").get_json()["names"] == {"S001": FULL["S001"], "S900": FULL["S900"]}
    assert c.get(URL + "?for=admin").get_json()["names"] == {"S001": FULL["S001"], "S002": FULL["S002"], "S003": FULL["S003"]}
    assert "S777" not in json.dumps(j) and "Not On Site" not in json.dumps(j)

@t
def a_committee_member_who_is_not_an_admin_sees_the_setups_names_only():
    on(); c = by_password(JOSEPH)
    assert c.get(URL).get_json()["names"] == {"S001": FULL["S001"], "S900": FULL["S900"]}
    assert c.get(URL + "?for=setup").status_code == 200
    r = c.get(URL + "?for=admin"); assert r.status_code == 403 and "names" not in r.get_json()

@t
def the_shared_heads_code_has_the_setup_right_and_the_setups_names():
    on(); c = shared("head")
    assert c.get(URL + "?for=setup").get_json()["names"] == {"S001": FULL["S001"], "S900": FULL["S900"]}
    assert c.get(URL + "?for=admin").status_code == 403

@t
def everyone_else_is_turned_away_by_the_guard_and_gets_no_name():
    on()
    for who, c in (("signed out", A.app.test_client()), ("shared teacher code", shared("teacher")), ("shared student code", shared("student")),
                   ("a teacher by code", person_code(DANIEL)), ("a student's own code", mine("S001"))):
        for q in ("", "?for=setup", "?for=admin"):
            r = c.get(URL + q); assert r.status_code == 401 and r.get_json() == {"error": "Please sign in again."}, (who, q, r.status_code)   # the site's guard, as on every route
            assert SENT not in r.get_data(as_text=True) and "names" not in (r.get_json() or {}), (who, q)

@t
def a_bad_for_is_refused_and_a_failing_sheet_is_not_ready():
    on(); c = by_password(ALICIA)
    assert c.get(URL + "?for=everyone").status_code == 400
    N.fetch = lambda: (_ for _ in ()).throw(RuntimeError("down")); N._reset()
    import contextlib, io
    with contextlib.redirect_stderr(io.StringIO()): j = c.get(URL).get_json()
    assert j == {"names": {}, "ready": False}, j
    N.fetch = lambda: [list(r) for r in rows]

@t
def the_look_up_page_lists_a_class_by_name_then_id_and_the_history_keeps_the_id():
    on()
    cl = by_password(JOSEPH)
    h = cl.get("/student-codes?cls=1A").get_data(as_text=True)
    assert h.index("Ann Bee") < h.index("Kim " + SENT), "sorted by name"
    assert h.count("Ann Bee") == 1
    n = len(H.read(kinds=["look"], limit=100))
    r = cl.post("/student-codes", data=dict(id="S002")); assert r.status_code == 200 and "Ann Bee" in r.get_data(as_text=True)
    e = H.read(kinds=["look"], limit=1)[0]
    assert len(H.read(kinds=["look"], limit=100)) == n + 1 and e["text"] == "Looked up the code of S002 (1A)" and "Ann" not in json.dumps(e)
    assert r.headers["Cache-Control"] == "no-store"
    off(); h = cl.get("/student-codes?cls=1A").get_data(as_text=True)
    assert "Ann Bee" not in h and h.index("S001") < h.index("S002"), "by ID when there are no names"

@t
def the_admin_list_carries_no_name_and_nothing_is_kept():
    on(); c = by_password(ALICIA); c.get(URL)
    j = c.get("/api/admin/students").get_json()
    assert j == [dict(id="S001", **{"class": "1A"}), dict(id="S002", **{"class": "1A"}), dict(id="S003", **{"class": "1B"})], j
    assert scan(DATA) == [], scan(DATA)

print(f"{COUNT} student-name tests passed")
