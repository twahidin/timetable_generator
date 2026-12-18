"""Plain-assert tests that files made on demand (a student's PDF, the code slips, the codes file) carry names as they are made and the saved downloads
never do: .venv/bin/python tests/test_names_files.py
No test talks to Google: student_names.fetch is replaced. Made-up names only. The text of a PDF is a font subset, so the strings the PDF code draws are recorded."""
import contextlib, csv, glob, io, json, os, pickle, secrets, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
DATA = tempfile.mkdtemp(); TMP = tempfile.mkdtemp(); tempfile.tempdir = TMP
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")}
for k in ("HEADS_CODE", "ADMIN_RECOVERY_CODE", "STUDENT_NAMES_SHEET", "STUDENT_NAMES_TAB", "STUDENT_NAMES_KEY"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
import openpyxl  # noqa: E402
import access, app as A, store, student_names as N  # noqa: E402
from no_names_scan import SENT, scan  # noqa: E402
from ttgen.export import model_from_files  # noqa: E402
from ttgen.samples import primary  # noqa: E402
from ttgen.template import write_template  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

TRICKY = SENT + ' "Q" O\'Neil/Back\\slash \u00e9\u4e2d'      # quotes, slashes and non-ASCII in a download name
FORMULA = "=" + SENT + "()"
rows = [["Student ID", "Name"], ["S001", SENT], ["S002", TRICKY], ["S003", FORMULA]]
N._reset()
def fake_fetch(): return [list(r) for r in rows]
N.fetch = fake_fetch
def on():
    os.environ.update(STUDENT_NAMES_SHEET="Sheet-Id-Test1", STUDENT_NAMES_KEY=json.dumps({"made_up": "k"})); N._reset(); N.refresh()
def off():
    os.environ.pop("STUDENT_NAMES_SHEET", None); os.environ.pop("STUDENT_NAMES_KEY", None); N._reset()
def down():
    """names are set up but the sheet cannot be read"""
    os.environ.update(STUDENT_NAMES_SHEET="Sheet-Id-Test1", STUDENT_NAMES_KEY=json.dumps({"made_up": "k"})); N._reset()

@contextlib.contextmanager
def drawn():
    """every string the PDF code draws while the block runs"""
    from reportlab.pdfgen import canvas
    seen, undo = [], []
    for nm in ("drawString", "drawCentredString", "drawRightString"):
        orig = getattr(canvas.Canvas, nm)
        def wrap(self, x, y, text, *a, _o=orig, **k):
            seen.append(str(text)); return _o(self, x, y, text, *a, **k)
        setattr(canvas.Canvas, nm, wrap); undo.append((nm, orig))
    try: yield seen
    finally:
        for nm, orig in undo: setattr(canvas.Canvas, nm, orig)

def lessons_xlsx(sp, path):
    lv = sp["classes"][0]["level"]; days = list(sp["day_structure"][lv]); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    p1 = sp["day_structure"][lv][days[0]].index("L")
    ws.append([1, days[0], p1, p1, 1, "", "", lv, "", sp["classes"][0]["class"], sp["subjects"][0]["subject"], "Entire Class", sp["teachers"][0]["name"], "", "", ""])
    wb.save(path); return path

sp = primary(); sp["students"] = [dict(s, id=f"S{i + 1:03d}", name=f"S{i + 1:03d}", groups=[]) for i, s in enumerate(sp["students"][:4])]
d = tempfile.mkdtemp(prefix="setup-"); sf = os.path.join(d, "setup.xlsx"); write_template(sp, sf); lf = lessons_xlsx(sp, os.path.join(d, "timetable.xlsx"))
model = model_from_files(sf, lf)
for s in model["students"]: s["name"] = s["id"]
os.makedirs(store.PUB, exist_ok=True)
with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(model, f)
store.write_json(os.path.join(store.PUB, "meta.json"), dict(published_at="15 Dec 2026, 16:02", ok=True, school="Sample School", timetable="2027 Term 1"))
store._cache.update(stamp=None, value=None)

def signed(code, role):
    c = A.app.test_client(); assert c.post("/login", data={"as": role, "code": code}).status_code == 302; return c
C = signed(CODES["COMMITTEE_CODE"], "committee"); TEACH = signed(CODES["TEACHER_CODE"], "teacher"); STU = signed(CODES["STUDENT_CODE"], "student")
def mine(sid):
    c = A.app.test_client(); assert c.post("/login", data=dict(code=access.personal_code(sid))).status_code == 302; return c
def ok(c, url):
    r = c.get(url); assert r.status_code == 200, (url, r.status_code, r.data[:200]); return r
def no_store(r): assert r.headers["Cache-Control"] == "private, no-store", (r.request.path, r.headers.get("Cache-Control"))
def csv_rows(r): return list(csv.reader(io.StringIO(r.get_data(as_text=True).lstrip("\ufeff"))))
from ttgen.export import student_view as A_view0  # noqa: E402
def A_view(m): return A_view0(m, m["students"][0])
sids = [s["id"] for s in model["students"]]; cls1 = {s["id"]: s["cls"] for s in model["students"]}
assert sids[:3] == ["S001", "S002", "S003"]

@t
def a_students_own_pdf_has_only_their_name_and_a_safe_download_name():
    on()
    with drawn() as seen:
        r = ok(mine("S001"), "/pdf/me")
    assert r.data.startswith(b"%PDF") and any(SENT == x for x in seen), seen[:20]
    assert not any("Q" in x and SENT in x for x in seen), "another student's name is on it"
    assert 'filename="Zyxwvqponm timetable.pdf"' in r.headers["Content-Disposition"], r.headers["Content-Disposition"]; no_store(r)
    r = ok(mine("S002"), "/pdf/me"); cd = r.headers["Content-Disposition"]
    assert "filename*=UTF-8''" in cd and "\n" not in cd and '"Q"' not in cd and "/" not in cd.split("filename", 1)[1] and "\\" not in cd.split("filename", 1)[1], cd
    assert "S001" not in cd and SENT not in cd.split("filename*")[0].replace(SENT + " -Q- O'Neil-Back-slash", "")   # the plain filename is the safe form of the name
    no_store(r)

@t
def a_students_pdf_for_staff_carries_the_name_and_keeps_its_rights():
    on()
    with drawn() as seen:
        r = ok(C, "/pdf/students/S001")
    assert SENT in seen and "S001 " + SENT in r.headers["Content-Disposition"], (seen[:20], r.headers["Content-Disposition"]); no_store(r)
    assert STU.get("/pdf/students/S001").status_code == 403, "the shared student code gained sight of a name"
    assert mine("S001").get("/pdf/students/S001").status_code in (401, 403)

@t
def code_slips_and_the_codes_file_carry_names_when_made():
    on()
    with drawn() as seen:
        r = ok(C, "/api/code-slips.pdf")
    assert r.data.startswith(b"%PDF") and SENT in seen and TRICKY in seen, seen[:30]; no_store(r)
    r = ok(C, "/api/codes.csv"); no_store(r)
    out = csv_rows(r)
    assert out[0] == ["Class", "Student ID", "Name", "Personal code"], out[0]
    assert [cls1["S001"], "S001", SENT, access.personal_code("S001")] == out[1], out[1]
    assert out[2][2] == TRICKY and out[3][2] == "'" + FORMULA, out[3]       # a name that begins = + - @ or a tab is never a formula
    for lead in ("+", "-", "@", " =", "\r="):
        rows[3][1] = lead + SENT; N.refresh()
        assert csv_rows(ok(C, "/api/codes.csv"))[3][2] == "'" + lead.strip() + SENT, lead
    rows[3][1] = FORMULA; N.refresh()
    m2 = N.join(model); m2["students"][0]["name"] = "\t=Tabbed"    # the sheet's own reading trims a tab; the file looks at the trimmed value it writes
    assert ",'=Tabbed," in store.codes_csv(m2) and "\t" not in store.codes_csv(m2)

@t
def with_no_names_the_id_is_shown_once_and_nothing_looks_broken():
    off()
    with drawn() as seen:
        r = ok(C, "/api/code-slips.pdf")
    assert "S001" in seen and not any("S001" in x and x != "S001" for x in seen), [x for x in seen if "S001" in x]   # the big line is the ID; the class line has no ID again
    assert any(x == "Class " + cls1["S001"] for x in seen), seen[:20]; assert "no-store" not in (r.headers.get("Cache-Control") or "")
    out = csv_rows(ok(C, "/api/codes.csv"))
    assert out[0] == ["Class", "Student ID", "Name", "Personal code"] and out[1] == [cls1["S001"], "S001", "", access.personal_code("S001")], out[:2]   # the Name column stays, blank
    with drawn() as seen:
        r = ok(mine("S001"), "/pdf/me")
    assert 'filename="S001 timetable.pdf"' in r.headers["Content-Disposition"] and "S001" in seen
    with drawn() as seen:
        r = ok(C, "/pdf/students/S001")
    assert "filename=S001.pdf" in r.headers["Content-Disposition"], r.headers["Content-Disposition"]
    # names set up but the sheet cannot be read: the same
    N.fetch = lambda: (_ for _ in ()).throw(RuntimeError("down"))
    try:
        down()
        with contextlib.redirect_stderr(io.StringIO()):
            for c, u in ((C, "/api/codes.csv"), (C, "/api/code-slips.pdf"), (C, "/pdf/students/S001"), (mine("S001"), "/pdf/me")): ok(c, u)
            assert csv_rows(ok(C, "/api/codes.csv"))[1][2] == ""
    finally: N.fetch = fake_fetch

@t
def a_name_with_a_line_break_or_control_characters_still_gives_a_clean_download():
    rows[1][1] = SENT + " Ann\nLee\t\x00Z"; on()
    try:
        for c, u in ((mine("S001"), "/pdf/me"), (C, "/pdf/students/S001")):
            r = ok(c, u); cd = r.headers["Content-Disposition"]
            assert "\n" not in cd and "\r" not in cd and "\x00" not in cd and r.data.startswith(b"%PDF"), (u, cd)
        assert SENT + " Ann Lee Z" in ok(mine("S001"), "/pdf/me").headers["Content-Disposition"]
        from app import _pdf
        with A.app.test_request_context():
            r = _pdf(model, A_view(model), "\n\x00\t", [])      # nothing usable left: a plain file name
        assert "\n" not in r.headers["Content-Disposition"] and ".pdf" in r.headers["Content-Disposition"]
    finally: rows[1][1] = SENT; N.refresh()

@t
def a_slip_with_an_empty_name_still_prints_the_id():
    from ttgen.export import code_slips_pdf
    m3 = N.join(model); m3["students"][0]["name"] = ""
    with drawn() as seen: code_slips_pdf(m3, {"S001": "c"}, "http://x/student", io.BytesIO())
    assert any("S001" in x for x in seen), seen[:12]

@t
def a_name_mixed_with_missing_names_keeps_the_column():
    on(); rows.append(["S004", ""]); N.refresh()
    out = csv_rows(ok(C, "/api/codes.csv")); assert out[0][2] == "Name" and out[4][1:3] == ["S004", ""], out[4]
    rows.pop()

@t
def nothing_saved_holds_a_name_and_no_temporary_file_is_left():
    on()
    for c, u in ((C, "/api/codes.csv"), (C, "/api/code-slips.pdf"), (C, "/pdf/students/S001"), (mine("S001"), "/pdf/me"), (C, "/files/book/students")):
        r = c.get(u); assert r.status_code in (200, 404), (u, r.status_code)
    zips = glob.glob(os.path.join(store.PUB, "*.zip"))
    for z in zips:
        with zipfile.ZipFile(z) as zf: assert all(SENT.encode() not in zf.read(n) for n in zf.namelist())
    assert scan(DATA) == [], scan(DATA)
    assert not [p for p in os.listdir(TMP) if p.startswith("tmp")], os.listdir(TMP)

@t
def the_published_model_is_never_changed():
    on(); ok(C, "/api/code-slips.pdf"); ok(mine("S001"), "/pdf/me")
    m = store.published()["model"]
    assert [s["name"] for s in m["students"]] == [s["id"] for s in m["students"]]

print(f"names on made files tests passed ({COUNT} ok)")
