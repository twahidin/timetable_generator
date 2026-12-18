"""Plain-assert tests that the published pages put student names on as they are asked for and never keep them: .venv/bin/python tests/test_names_pages.py
No test talks to Google: student_names.fetch is replaced. Made-up names only."""
import contextlib, io, json, os, pickle, re, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
DATA = tempfile.mkdtemp(); tempfile.tempdir = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")}
for k in ("HEADS_CODE", "ADMIN_RECOVERY_CODE", "STUDENT_NAMES_SHEET", "STUDENT_NAMES_TAB", "STUDENT_NAMES_KEY"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
import openpyxl  # noqa: E402
import access, app as A, draft, store, student_names as N  # noqa: E402
from no_names_scan import SENT, scan  # noqa: E402
from ttgen.export import model_from_files, render_html  # noqa: E402
from ttgen.samples import primary  # noqa: E402
from ttgen.template import write_template  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

RAW = SENT + " O'Neil </script><b>x</b> \u2028 \u00e9 \\ \"q\" <!--"     # a made-up name that tries to end the script
NASTY = re.sub(r"\s+", " ", RAW)    # as the source reads it: the line separator is one space
OTHER = SENT + "Other Two"
rows = [["Student ID", "Name"], ["S001", RAW], ["S002", OTHER]]
N._reset()
def fake_fetch(): return [list(r) for r in rows]
N.fetch = fake_fetch
def on():
    os.environ.update(STUDENT_NAMES_SHEET="Sheet-Id-Test1", STUDENT_NAMES_KEY=json.dumps({"made_up": "k"})); N._reset(); N.refresh()
def off():
    os.environ.pop("STUDENT_NAMES_SHEET", None); os.environ.pop("STUDENT_NAMES_KEY", None); N._reset()

def signed(code, role):
    c = A.app.test_client(); assert c.post("/login", data={"as": role, "code": code}).status_code == 302; return c
def lessons_xlsx(sp, path):
    lv = sp["classes"][0]["level"]; days = list(sp["day_structure"][lv]); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    p1 = sp["day_structure"][lv][days[0]].index("L")
    ws.append([1, days[0], p1, p1, 1, "", "", lv, "", sp["classes"][0]["class"], sp["subjects"][0]["subject"], "Entire Class", sp["teachers"][0]["name"], "", "", ""])
    wb.save(path); return path

# a published model whose students are known by ID only (name == id, as Stage 1 leaves them)
sp = primary(); sp["students"] = [dict(s, id=f"S{i + 1:03d}", name=f"S{i + 1:03d}", groups=[]) for i, s in enumerate(sp["students"][:4])]
d = tempfile.mkdtemp(); sf = os.path.join(d, "setup.xlsx"); write_template(sp, sf); lf = lessons_xlsx(sp, os.path.join(d, "timetable.xlsx"))
model = model_from_files(sf, lf)
for s in model["students"]: s["name"] = s["id"]
assert [s["id"] for s in model["students"]][:2] == ["S001", "S002"]
os.makedirs(store.PUB, exist_ok=True)
with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(model, f)
store.write_json(os.path.join(store.PUB, "meta.json"), dict(published_at="15 Dec 2026, 16:02", ok=True, school="Sample School", timetable="2027 Term 1"))
store._cache.update(stamp=None, value=None)
C = signed(CODES["COMMITTEE_CODE"], "committee"); TEACH = signed(CODES["TEACHER_CODE"], "teacher"); STU = signed(CODES["STUDENT_CODE"], "student")
def mine(sid):
    c = A.app.test_client(); assert c.post("/login", data=dict(code=access.personal_code(sid))).status_code == 302; return c
def page(c, url="/timetable"):
    r = c.get(url); assert r.status_code == 200, (url, r.status_code); return r
def block(text):
    """the NAMES block as the page's script holds it, decoded"""
    m = re.search(r"NAMES = (.*?);   /\*", text, re.S); assert m, "no names block"
    return json.loads(m.group(1)) if m.group(1) != "/*__NAMES__*/null" else None
def script_ok(text):
    assert text.count("</script>") == len(re.findall(r"<script", text)), "a name ended or opened a script"

@t
def with_no_names_read_the_pages_show_ids_and_are_200():
    off()
    for c, u in ((C, "/timetable"), (TEACH, "/timetable"), (STU, "/timetable"), (mine("S001"), "/me")):
        r = page(c, u); tx = r.get_data(as_text=True)
        assert block(tx) is None and "NAMES = /*__NAMES__*/null;" in tx and "undefined" not in tx.split("<script>")[1], u
        assert "private" not in (r.headers.get("Cache-Control") or ""), u
    assert '"S001"' in page(C).get_data(as_text=True)

@t
def names_go_onto_the_full_page_for_the_committee_and_a_teacher_only():
    on()
    for c in (C, TEACH):
        r = page(c); tx = r.get_data(as_text=True)
        assert block(tx) == {"S001": NASTY, "S002": OTHER}, block(tx)
        assert r.headers["Cache-Control"] == "private, no-store"
        script_ok(tx); assert "</script><b>" not in tx and "\u2028" not in tx and "<!--" not in tx.split("NAMES = ")[1].split(";   /*")[0]
    for c in (STU,):
        tx = page(c).get_data(as_text=True); assert SENT not in tx and block(tx) is None, "the shared student code sees a name"

@t
def a_personal_code_sees_only_its_own_name():
    on()
    r = page(mine("S001"), "/me"); tx = r.get_data(as_text=True)
    assert block(tx) == {"S001": NASTY} and OTHER not in tx and r.headers["Cache-Control"] == "private, no-store"; script_ok(tx)
    tx = page(mine("S002"), "/me").get_data(as_text=True)
    assert block(tx) == {"S002": OTHER} and NASTY not in tx and SENT + " O" not in tx

@t
def a_narrow_staff_page_holds_no_student_rows_or_names():
    on(); real = (A._narrow, A._my_teacher); A._narrow = lambda: True; A._my_teacher = lambda: None
    try: r = page(TEACH); tx = r.get_data(as_text=True)
    finally: A._narrow, A._my_teacher = real
    assert SENT not in tx and block(tx) is None and "private" not in (r.headers.get("Cache-Control") or "")

@t
def nothing_is_kept():
    on(); page(C); page(mine("S001"), "/me")
    pub = store.published(); m = pub if isinstance(pub, dict) else pub.main
    assert m["views"] and SENT not in repr(m["views"]) and all("NAMES = /*__NAMES__*/null;" in v for v in m["views"].values()), "a kept page holds names"
    assert SENT not in json.dumps(m["model"]["students"])
    assert scan(DATA) == [], scan(DATA)

@t
def a_name_follows_the_sheet_and_a_failing_read_gives_ids():
    on(); rows[1][1] = SENT + "Changed"; N.refresh()
    assert block(page(C).get_data(as_text=True))["S001"] == SENT + "Changed"
    rows[1][1] = RAW
    N.fetch = lambda: (_ for _ in ()).throw(RuntimeError("down")); off(); os.environ.update(STUDENT_NAMES_SHEET="Sheet-Id-Test1", STUDENT_NAMES_KEY=json.dumps({"made_up": "k"}))
    with contextlib.redirect_stderr(io.StringIO()):
        N._reset(); tx = page(C).get_data(as_text=True)
    assert block(tx) is None and '"S001"' in tx and "undefined" not in tx.split("</script>")[0]
    N.fetch = fake_fetch

@t
def names_block_unit():
    on()
    base = "<script>const DATA = {\"x\":\"/*__NAMES__*/null\"}, NAMES = /*__NAMES__*/null;   /* c */</script>"
    out = A.names_block(base, ["S001", "S777"])
    assert out.count("/*__NAMES__*/null") == 1 and block(out) == {"S001": NASTY}, out    # the one in the data is not touched
    assert A.names_block(base, []) == base and A.names_block(base, ["S777"]) == base and A.names_block("no marker", ["S001"]) == "no marker"
    assert "\u2028" not in out and "</script><b>" not in out
    off(); assert A.names_block(base, ["S001"]) == base

@t
def the_offline_page_keeps_the_models_own_names():
    own = dict(model, students=[dict(s, name=SENT + " Own" if s["id"] == "S001" else s["name"]) for s in model["students"]])
    tx = render_html(own, "full"); assert "NAMES = /*__NAMES__*/null;" in tx and SENT + " Own" in tx

@t
def draft_preview_and_option_page_name_students_like_the_published_page():
    on()
    import options
    # the draft: made through the routes
    sp2 = primary(); sp2["students"] = [dict(s, id=f"S{i + 1:03d}", name=f"S{i + 1:03d}", groups=[]) for i, s in enumerate(sp2["students"][:4])]
    r = C.put("/api/setup", json=sp2); assert r.status_code == 200, r.get_json()
    with open(lf, "rb") as a, open(sf, "rb") as b:
        r = C.post("/api/draft", data=dict(setup=(b, "setup.xlsx"), timetable=(a, "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()
    r = page(C, "/draft/preview"); tx = r.get_data(as_text=True)
    assert block(tx) == {"S001": NASTY, "S002": OTHER} and r.headers["Cache-Control"] == "private, no-store"; script_ok(tx)
    off(); tx = page(C, "/draft/preview").get_data(as_text=True); assert block(tx) is None and '"S001"' in tx
    on()
    # an option: the committee's full page names them; a reader with only the tick gets no students and so no names
    oid = options.add_draft("Test option", "t")["id"]
    r = page(C, f"/options/{oid}"); tx = r.get_data(as_text=True)
    assert block(tx) == {"S001": NASTY, "S002": OTHER} and r.headers["Cache-Control"] == "private, no-store"; script_ok(tx)
    assert SENT not in options.page(oid, False, tabs=["classes"], names=A.names_block) and SENT not in options.page(oid, True)
    assert scan(DATA) == [], scan(DATA)

print(f"names on the pages tests passed ({COUNT} ok)")
