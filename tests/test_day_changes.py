"""Plain-assert tests for step 8's Change some days (lunch taken away, lessons shifted, a note on the lesson): .venv/bin/python tests/test_day_changes.py"""
import io, os, secrets, sys, tempfile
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

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")

def workbook(rows):
    """a made-up Lessons workbook: rows = [dict(id, day, p, n, level, block, classes, subject, group, teachers)]"""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for r in rows:
        ws.append([r["id"], r["day"], r["p"], r["p"] + r["n"] - 1, r["n"], "", "", r["level"], r.get("block", ""), ", ".join(r["classes"]), r["subject"], r.get("group", "Entire Class"), ", ".join(r.get("teachers", [])), r.get("room", ""), "", r.get("rain", "")])
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()

def setup_bytes(spec):
    p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); return open(p, "rb").read()

def save_draft(rows):
    r = c.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()

assert c.put("/api/setup", json=A.sample("secondary")).status_code == 200
SPEC = c.get("/api/setup").get_json()["spec"]
LEVEL = next(lv for lv in SPEC["school"]["levels"] if any("U" in r for r in SPEC["day_structure"].get(lv, {}).values()))
A1, B1 = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL][:2]
from ttgen.spec import order_days  # noqa: E402
DAYS = order_days(list(SPEC["day_structure"][LEVEL])); LUNCH = [SPEC["day_structure"][LEVEL][d].find("U") for d in DAYS]
D, D2 = [i for i, u in enumerate(LUNCH) if u >= 0][:2]; U = LUNCH[D]; LEN = SPEC["day_structure"][LEVEL][DAYS[D]].count("U"); U2 = LUNCH[D2]
T = [x["name"] for x in SPEC["teachers"]][:4]; S1, S2 = SPEC["subjects"][0]["subject"], SPEC["subjects"][1]["subject"]
row = lambda i, d, p, cs, t, n=2, **k: dict(dict(id=i, day=DAYS[d], p=p, n=n, level=LEVEL, classes=cs, subject=S1, teachers=[t]), **k)
ROWS = [row(1, D, U + LEN, [A1], T[0]), row(2, D, U + LEN, [B1], T[1]), row(3, D2, U2 + LEN, [A1], T[0]), row(4, D, 1, [A1], T[2]),
        row(5, D2, U2 + LEN + 2, [A1, B1], T[3], n=1, group="G1", block=f"{LEVEL} Band A", subject=S2)]
save_draft(ROWS)

def days(save=False, status=200, **k):
    r = c.post("/api/draft/days", json=dict(dict(classes=[A1], days=[D], lunch="off", shift="lunch", note="Snack Break", save=save), **k)); j = r.get_json()
    assert r.status_code == status, j; return j
def at(i): return next((x["d"], x["p"], x.get("note")) for x in draft.board()["cards"] if x["id"] == i)
def undo(): assert c.post("/api/draft/undo", json={}).status_code == 200
def clean(): assert not draft.summary()["fixes"], draft.summary()

def test_looking_writes_nothing():
    j = days(); assert len(j["texts"]) == 3 and j["left"] == [] and j["clashes"] == [], j
    assert j["texts"][0] == f"No lunch for {A1} on {DAYS[D]}." and "Snack Break" in j["texts"][2]
    clean(); assert at(1) == (D, U + LEN, None)

def test_saved_for_one_class_on_one_day_and_undone_at_once():
    days(save=True); b = draft.board()
    assert at(1) == (D, U, "Snack Break") and at(2) == (D, U + LEN, None) and at(3) == (D2, U2 + LEN, None) and at(4) == (D, 1, None)
    assert "U" not in b["codes"][A1][D] and "U" in b["codes"][A1][D2] and "U" in b["codes"][B1][D]
    assert not [w for w in draft.info()["warnings"] if w["key"].startswith("clash") and " sits in a break" in w["text"]]
    c1 = next(x for x in b["cards"] if x["id"] == 1); assert "break" not in c1["marks"], c1
    undo(); clean(); assert at(1) == (D, U + LEN, None) and "U" in draft.board()["codes"][A1][D]

def test_the_note_goes_with_the_lesson():
    j = c.post("/api/draft/fix", json=dict(kind="note", id=4, note="  Snack   Break ")); assert j.status_code == 200, j.get_json()
    assert at(4) == (D, 1, "Snack Break")
    assert c.post("/api/draft/fix", json=dict(kind="move", id=4, d=D, p=3, force=True)).status_code in (200, 400); draft_p = at(4); assert draft_p[2] == "Snack Break"
    assert c.post("/api/draft/fix", json=dict(kind="lift", id=4)).status_code == 200; assert draft.board()["unplaced"][0]["note"] == "Snack Break"
    undo()
    assert c.post("/api/draft/fix", json=dict(kind="note", id=4, note="")).status_code == 200 and at(4)[2] is None
    assert c.post("/api/draft/fix", json=dict(kind="note", id=4, note="x" * 41)).status_code == 400
    assert c.post("/api/draft/fix", json=dict(kind="note", id=999, note="x")).status_code == 400
    while draft.summary()["fixes"]: undo()

def test_a_shared_lesson_stays_unless_every_class_is_chosen():
    j = days(days=[D2], note=""); assert any(f"shared with {B1}" in x for x in j["left"]) and sum(x.startswith("Moved") for x in j["texts"]) == 1, j
    j = days(classes=[A1, B1], days=[D2], note=""); assert j["left"] == [] and sum(x.startswith("Moved") for x in j["texts"]) == 2, j

def test_mistakes_are_shown_and_saved_only_when_told_to():
    j = days(lunch=""); assert j["clashes"], j   # into the lunch, which is still there
    days(lunch="", save=True, status=400); clean()
    days(lunch="", save=True, anyway=True); undo(); clean()

def test_shift_from_a_period_and_what_is_refused():
    j = days(lunch="", shift="from", p=U + LEN, n=1, note=""); assert j["texts"][0].startswith("Moved") and len(j["texts"]) == 1, j
    for bad in (dict(classes=[]), dict(classes=["9Z"]), dict(days=[]), dict(days=[99]), dict(shift="from"), dict(shift="from", p=1, n=0), dict(lunch="on"), dict(note="x" * 41), dict(lunch="", shift="", note="")): days(status=400, **bad)
    assert c.post("/api/draft/days", json=[]).status_code == 400
    assert days(status=400, stamp="000000000000")["error"] == draft.MOVED

def test_published_and_every_output_say_it():
    import openpyxl
    from ttgen import export
    days(save=True); tmp = tempfile.mkdtemp(); m = draft.model_now()[0]
    def right(m):
        x = next(x for x in m["lessons"] if x["id"] == 1); assert (x["d"], x["p"], x["note"]) == (D, U, "Snack Break")
        assert m["no_lunch"] == {A1: [D]} and "U" not in m["cgrid"][A1][D] and "U" in m["grid"][LEVEL][D]
        assert not [t for t in m["checks"]["problems"] if "sits in a break" in t], m["checks"]["problems"]
        for v in (export.class_view(m, A1), export.teacher_view(m, T[0])): assert next(x for x in v["cells"] if x["id"] == 1)["lines"][0] == "Snack Break"
        assert next(x for x in export.html_data(m, "student")["lessons"] if x[0] == 1)[13] == "Snack Break"
    right(m)
    db = os.path.join(tmp, "t.sqlite"); draft.database(db); right(export.model_from_files(None, db)); right(export.model_from_files(None, db, spec=SPEC))
    out = os.path.join(tmp, "out"); export.export_all(export.model_from_files(None, db), out, individual=False, zip_individual=False, log=lambda *x: None)
    xl = next(os.path.join(r, f) for r, _, fs in os.walk(out) for f in fs if f.endswith(".xlsx") and "Lessons" in openpyxl.load_workbook(os.path.join(r, f), read_only=True).sheetnames)
    right(export.model_from_files(None, xl, spec=SPEC))
    draft_info = draft.info(); assert draft_info["critical"] == 0, [w["text"] for w in draft_info["warnings"] if w.get("crit")]
    r = c.post("/api/draft/publish", json={}); assert r.status_code == 200, r.get_json()
    right(store.published()["model"])
    page = c.get("/timetable").get_data(as_text=True); assert "Snack Break" in page
    from specials import rules
    assert U in rules.lesson_slots(store.published()["model"], A1, D) and U not in rules.lesson_slots(store.published()["model"], B1, D)
    j = days(lunch="on", shift="", note=""); assert j["texts"] == [f"Lunch is back for {A1} on {DAYS[D]}."] and j["clashes"]

if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in tests: f()
    print(f"{len(tests)} checks passed")
