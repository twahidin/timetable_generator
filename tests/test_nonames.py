"""Plain-assert tests for nonames, the strippers that take student names off setups, ops, workbooks and databases: .venv/bin/python tests/test_nonames.py"""
import copy, io, json, os, sqlite3, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import openpyxl.worksheet.hyperlink  # noqa: E402
import nonames  # noqa: E402
from ttgen import database  # noqa: E402
from ttgen.export import model_from_files  # noqa: E402
from ttgen.reader import read_template  # noqa: E402
from ttgen.samples import primary  # noqa: E402
from ttgen.template import write_template  # noqa: E402

SENT = "Zyxwvqponm"

def raises(exc, f, startswith=None):
    try: f()
    except exc as e:
        if startswith is not None: assert str(e).startswith(startswith), str(e)
        return
    raise AssertionError("did not raise")

def tmp(name, data=b""):
    p = os.path.join(tempfile.mkdtemp(), name); open(p, "wb").write(data); return p

def named_spec(blank_id=None):
    sp = primary(); sp["students"] = sp["students"][:6]; assert len(sp["students"]) == 6
    for i, s in enumerate(sp["students"]): s["name"] = f"{SENT} {i}"
    if blank_id is not None: sp["students"][blank_id]["id"] = ""
    return sp

def setup_file(spec):
    p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); return p

def lessons_xlsx(spec):
    cls = spec["classes"][0]; lv = cls["level"]; day = list(spec["day_structure"][lv].keys())[0]
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    ws.append([1, day, 1, 1, 1, "", "", lv, "", cls["class"], spec["subjects"][0]["subject"], "Entire Class", "", "", "", ""])
    buf = io.BytesIO(); wb.save(buf); return tmp("timetable.xlsx", buf.getvalue())

def keep(students): return [(s["id"], s["class"], tuple(s["groups"])) for s in students]

# strip_spec
sp = named_spec(); tnames = [dict(t) for t in sp["teachers"]]
assert nonames.strip_spec(sp) == 6
assert SENT not in json.dumps(sp) and all("name" not in s for s in sp["students"])
assert sp["teachers"] == tnames and nonames.strip_spec(sp) == 0
two = {"students": [{"id": "A", "name": SENT}, {"id": "B"}], "teachers": [{"name": "T"}]}
assert nonames.strip_spec(two) == 1 and two["teachers"] == [{"name": "T"}]
assert nonames.strip_spec({}) == 0

# strip_ops
row = {"_id": 7, "id": "S1", "name": SENT, "class": "1A"}
trow = {"name": "Mx Teacher"}
set_name = ["set", "students", 7, "name", SENT]; merge_name = ["merge", "students", 7, "name", SENT, "x"]
set_cls = ["set", "students", 7, "class", "1B"]; del_op = ["del", "students", 7]
add_t = ["add", "teachers", trow]; set_tname = ["set", "teachers", 3, "name", "New"]
ops = [["add", "students", row], set_name, set_cls, merge_name, del_op, add_t, set_tname]
out = nonames.strip_ops(ops)
assert out is not ops and len(out) == 5
assert out[0][:2] == ["add", "students"] and "name" not in out[0][2] and out[0][2]["id"] == "S1" and out[0][2] is not row and row["name"] == SENT
assert out[1] is set_cls and out[2] is del_op and out[3] is add_t and out[4] is set_tname
assert SENT not in json.dumps(out)

# no_id
assert nonames.no_id({"students": [{"id": ""}, {"id": "  "}, {"name": "x"}, {"id": "S1"}, {"id": None}]}) == 4
assert nonames.no_id({}) == 0
assert nonames.no_id({"students": [{"id": "S1"}, "S2", None, 5, [], {"id": " S3 "}]}) == 4 and nonames.no_id({"students": None}) == 0 and nonames.no_id([]) == 0   # a row that is not a dict counts as one
assert nonames.NO_ID.format(n=3).startswith("3 students have no Student ID.") and nonames.no_id_text(1).startswith("1 student has no Student ID. Give every")
assert nonames.no_id_text(2) == nonames.NO_ID.format(n=2) and nonames.NEED_ID.startswith("Give every student")

# clean_workbook
sp = named_spec(); p = setup_file(sp)
before = read_template(p)["students"]
assert len(before) == 6 and all(str(s["name"]).startswith(SENT) for s in before)
assert nonames.clean_workbook(p) == 6
after = read_template(p)["students"]
assert len(after) == 6 and all(not s.get("name") for s in after)
assert keep(after) == keep(before) and [s["level"] for s in after] == [s["level"] for s in before]
import zipfile  # noqa: E402
with zipfile.ZipFile(p) as zf: assert all(SENT.encode() not in zf.read(n) for n in zf.namelist())
assert nonames.clean_workbook(p) == 0
nosheet = tmp("x.xlsx"); wb = openpyxl.Workbook(); wb.active.title = "Other"; wb.active["A1"] = "Name"; wb.save(nosheet)
b0 = open(nosheet, "rb").read(); assert nonames.clean_workbook(nosheet) == 0 and open(nosheet, "rb").read() == b0

# clean_db
sp = named_spec(); sf = setup_file(sp)
m = model_from_files(sf, lessons_xlsx(sp)); assert len(m["students"]) == 6
db = tmp("t.sqlite"); os.remove(db); database.write_db(m, db, spec=m["setup"])
assert SENT.encode() in open(db, "rb").read()
assert nonames.clean_db(db) == 6
assert SENT.encode() not in open(db, "rb").read()
rs = database.read_db(db)
con = sqlite3.connect(db); ids = {r[0]: r[1] for r in con.execute("SELECT id, name FROM students")}; con.close()
assert len(ids) == 6 and all(k == v for k, v in ids.items())
assert rs[5] and all("name" not in s for s in rs[5]["students"]) and len(rs[5]["students"]) == 6
notdb = tmp("n.sqlite", b"this is not a database at all"); raises(ValueError, lambda: nonames.clean_db(notdb))
other = tmp("o.sqlite"); os.remove(other); c = sqlite3.connect(other); c.execute("CREATE TABLE a (x)"); c.commit(); c.close()
raises(ValueError, lambda: nonames.clean_db(other))

# clean_workbook: header on another row, deleted header row, a Name column with no names
sp = named_spec(); p = setup_file(sp); wb = openpyxl.load_workbook(p); ws = wb["Students"]
hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID")
ws.insert_rows(hr, 2); wb.save(p)   # the heading row now sits two rows lower
assert [s.get("name") for s in read_template(p)["students"]][:1] == [SENT + " 0"]
assert nonames.clean_workbook(p) == 6 and all(not s.get("name") for s in read_template(p)["students"])
p = setup_file(sp); wb = openpyxl.load_workbook(p); ws = wb["Students"]
hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID"); ws.delete_rows(hr, 1); wb.save(p)
raises(ValueError, lambda: nonames.clean_workbook(p), "The Students sheet could not be read: its heading row is missing.")
p = setup_file(sp); nonames.clean_workbook(p); b0 = open(p, "rb").read(); assert nonames.clean_workbook(p) == 0 and open(p, "rb").read() == b0

# clean_workbook / workbook_students accept every workbook the app reads: no students listed, no Students sheet, a timetable workbook's own grid sheet
sp0 = primary(); sp0["students"] = []; p = setup_file(sp0)
assert nonames.clean_workbook(p) == 0 and nonames.workbook_students(p) == [] and read_template(p)["students"] == []
wb = openpyxl.load_workbook(p); del wb["Students"]; wb.save(p)
assert nonames.clean_workbook(p) == 0 and nonames.workbook_students(p) == []
p = setup_file(named_spec()); wb = openpyxl.load_workbook(p); ws = wb["Students"]
hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID"); ws.cell(hr, 2).value = "Name (2027)"; wb.save(p)   # a bracketed heading still answers to Name
assert nonames.clean_workbook(p) == 6
wb = openpyxl.Workbook(); wl = wb.active; wl.title = "Lessons"; wl.append(["Lesson ID", "Day"]); wl.append([1, "Mon"])
wg = wb.create_sheet("Students"); wg.append(["1A-01"]); wg.append(["Day", "1", "2"]); [wg.append([d, "Maths", "English"]) for d in ("Mon", "Tue", "Wed", "Thu", "Fri")]   # the grid of student timetables a solved workbook carries: no Student ID heading
p = tmp("grid.xlsx"); wb.save(p)
assert nonames.workbook_students(p) == [] and nonames.clean_workbook(p) == 1 and "Students" not in openpyxl.load_workbook(p).sheetnames   # the grid sheet is not read as a list, and is taken out of the kept copy
assert nonames.clean_workbook(p) == 0

# clean_files on a timetable workbook the exporter made: the Students grid goes, "<id> <name>" elsewhere becomes the ID, a name left over refuses the upload
from ttgen import export as X  # noqa: E402
sp = named_spec(); sf = setup_file(sp); m = model_from_files(sf, lessons_xlsx(sp)); sid, snm = sp["students"][0]["id"], sp["students"][0]["name"]
xf = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m, xf, log=lambda *a: None)
wb = openpyxl.load_workbook(xf); assert snm in str(wb["Students"]["A1"].value) and "Students" in wb.sheetnames
wb["Read me"]["A30"] = f"Clash for {sid} {snm}."; wb["Read me"]["A30"].hyperlink = f"#'Teachers'!A1"; wb["Read me"]["A30"].comment = openpyxl.comments.Comment(f"{sid} {snm}", "t"); wb.save(xf)
words = nonames.Words([sp["students"][i]["name"] for i in range(6)]); assert words.holds_file(xf)
nonames.clean_files(None, xf)   # no setup beside it: the Students grid and its contents entries still go
wb = openpyxl.load_workbook(xf); assert "Students" not in wb.sheetnames and "Lessons" in wb.sheetnames
assert not any(c.hyperlink is not None and "Students" in (c.hyperlink.location or "") for r in wb["Contents"].iter_rows() for c in r)
assert not any(isinstance(c.value, str) and c.value.startswith("Students (") for r in wb["Contents"].iter_rows() for c in r)
xf = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m, xf, log=lambda *a: None)
wb = openpyxl.load_workbook(xf); wb["Read me"]["A30"] = f"Clash for {sid} {snm}."; wb["Read me"]["A31"].comment = openpyxl.comments.Comment(f"{sid} {snm}", "t"); wb.save(xf)
nonames.clean_files(sf, xf)
assert not words.holds_file(xf) and not words.holds_file(sf) and openpyxl.load_workbook(xf)["Read me"]["A30"].value == f"Clash for {sid}."
xf = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m, xf, log=lambda *a: None)
wb = openpyxl.load_workbook(xf); wb.properties.title = f"{sid} {snm}"; wb.save(xf)   # an "<id> <name>" phrase in a place cleaning does not reach: refused, with no name in the sentence
try: nonames.clean_files(setup_file(sp), xf); raise AssertionError("kept a name")
except ValueError as e: assert SENT not in str(e) and "not kept" in str(e), str(e)
# a bare name that is not in a student label is not a student's name on disk: a student named like a teacher's surname, a subject, a class code or a template word is kept
for word in ("Tan", "English", "1A", "Student"):
    sp1 = named_spec(); sp1["students"][0]["name"] = word; sp1["teachers"][0]["name"] = "Adeline Tan"; sp1["subjects"][0]["subject"] = "English"
    sid1 = sp1["students"][0]["id"]
    m1 = model_from_files(setup_file(sp1), lessons_xlsx(sp1))
    for kind in ("none", "workbook", "sqlite"):
        sf1 = setup_file(sp1)
        if kind == "none": tl = None
        elif kind == "workbook": tl = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m1, tl, log=lambda *a: None)
        else: tl = tmp("x.sqlite"); os.remove(tl); database.write_db(m1, tl, spec=sp1)
        try: nonames.clean_files(sf1, tl)
        except ValueError as e: raise AssertionError(f"{word} {kind}: refused: {e}")
        assert all(not r.get("name") for r in nonames.workbook_students(sf1)), (word, kind)
        if kind == "workbook": assert "Students" not in openpyxl.load_workbook(tl).sheetnames
# a setup with a Lessons sheet added by hand is still a setup: its Students names are emptied, not treated as a timetable
sp2 = named_spec(); sf2 = setup_file(sp2); wb = openpyxl.load_workbook(sf2); wb.create_sheet("Lessons").append(["Lesson ID"]); wb.save(sf2)
assert nonames.clean_workbook(sf2) == 6 and "Students" in openpyxl.load_workbook(sf2).sheetnames and all(not r["name"] for r in nonames.workbook_students(sf2))
# a sheet title and a defined name that hold "<id> <name>" are scrubbed, and a link to the sheet follows
xf = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m, xf, log=lambda *a: None)
wb = openpyxl.load_workbook(xf); ws = wb.create_sheet(f"{sid} {snm}"); ws["A1"] = "x"; wb["Read me"]["A40"].value = "go"; wb["Read me"]["A40"].hyperlink = openpyxl.worksheet.hyperlink.Hyperlink(ref="A40", location=f"'{sid} {snm}'!A1")
from openpyxl.workbook.defined_name import DefinedName  # noqa: E402
wb.defined_names["mine"] = DefinedName("mine", attr_text=f"'{sid} {snm}'!$A$1"); wb.save(xf)
nonames.clean_files(setup_file(sp), xf); wb = openpyxl.load_workbook(xf)
assert sid in wb.sheetnames and not any(snm in t for t in wb.sheetnames) and wb["Read me"]["A40"].hyperlink.location == f"'{sid}'!A1", (wb.sheetnames, wb["Read me"]["A40"].hyperlink.location)
assert snm not in wb.defined_names["mine"].attr_text and not words.holds_file(xf)

# final wave 1: a timetable workbook that carries a Students LIST sheet (a Student ID heading) is cleaned like a list and kept, not refused
xf = os.path.join(tempfile.mkdtemp(), "t.xlsx"); X.write_excel(m, xf, log=lambda *a: None)
wb = openpyxl.load_workbook(xf); del wb["Students"]; wl = wb.create_sheet("Students"); wl.append(["Student ID", "Name", "Class"]); wl.append([sid, snm, "1A"]); wb.save(xf)
nonames.clean_files(setup_file(sp), xf); wb = openpyxl.load_workbook(xf)
assert "Students" in wb.sheetnames and wb["Students"]["B2"].value is None and wb["Students"]["A2"].value == sid and not words.holds_file(xf)
# final wave 2: EVERY column headed with "name" on a Students list sheet is emptied (the template's own headings: Student ID, Name, Level, Class, Combination, Choice 1-3, Merit, Groups (codes), Source: only "Name" has the word)
def with_headings(extra=None, rename=None):
    f = setup_file(named_spec()); wb = openpyxl.load_workbook(f); ws = wb["Students"]
    hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID")
    if rename: ws.cell(hr, 2).value = rename
    if extra:   # a second column of names, after the last heading
        c = ws.max_column + 1; ws.cell(hr, c).value = extra
        for r in range(hr + 1, hr + 7): ws.cell(r, c).value = f"{SENT} Extra {r}"
    wb.save(f); return f
for extra, rename in (("Student Name", None), ("Name of student", None), ("Chinese name", None), (None, "Full name"), (None, "Student Name"), ("NAME", None)):
    f = with_headings(extra, rename)
    assert nonames.Words([SENT]).holds_file(f)
    try: nonames.clean_files(f, None)
    except ValueError as e: raise AssertionError(f"{extra} {rename}: refused: {e}")
    assert not nonames.Words([SENT]).holds_file(f), (extra, rename)
    assert nonames.clean_workbook(f) == 0 and all(not r["name"] for r in nonames.workbook_students(f))
# a Students sheet that has rows and no heading with "name" in it still cannot be read
f = setup_file(named_spec()); wb = openpyxl.load_workbook(f); ws = wb["Students"]; hr = next(r for r in range(1, 9) if ws.cell(r, 1).value == "Student ID"); ws.delete_rows(hr, 1); wb.save(f)
raises(ValueError, lambda: nonames.clean_files(f, None))

# clean_db leaves a teacher called like a student alone
sp = named_spec(); sp["students"][0].update(id="S001", name="Tan"); sp["teachers"][0]["name"] = "Mr Tan"
m = model_from_files(setup_file(named_spec()), lessons_xlsx(sp)); m["setup"] = sp
m["checks"]["problems"] = ["1 student clashes, e.g. S001 Tan.", "Mr Tan has two lessons at once."]
db = tmp("x.sqlite"); os.remove(db); database.write_db(m, db, spec=sp)
con = sqlite3.connect(db); con.execute("UPDATE students SET name = 'Tan' WHERE id = 'S001'"); con.commit(); con.close()
nonames.clean_db(db)
con = sqlite3.connect(db); mt = dict(con.execute("SELECT key, value FROM meta")); con.close()
assert json.loads(mt["checks"])["problems"] == ["1 student clashes, e.g. S001.", "Mr Tan has two lessons at once."]
st = json.loads(mt["setup"]); assert st["teachers"][0]["name"] == "Mr Tan" and all("name" not in x for x in st["students"])

# clean_db also scrubs the stored checks text
sp = named_spec(); m = model_from_files(setup_file(sp), lessons_xlsx(sp)); sid = m["students"][0]["id"]
m["checks"]["problems"] = [f"2 students have two lessons at the same time, e.g. {sid} {SENT} 0, {m['students'][1]['id']} {SENT} 1."]
db = tmp("w.sqlite"); os.remove(db); database.write_db(m, db, spec=m["setup"])
con = sqlite3.connect(db); chk = con.execute("SELECT value FROM meta WHERE key = 'checks'").fetchone()[0]; con.close()
assert SENT in chk and SENT.encode() in open(db, "rb").read()
nonames.clean_db(db)
con = sqlite3.connect(db); chk = json.loads(con.execute("SELECT value FROM meta WHERE key = 'checks'").fetchone()[0]); con.close()
assert SENT.encode() not in open(db, "rb").read() and chk["problems"] == [f"2 students have two lessons at the same time, e.g. {sid}, {m['students'][1]['id']}."], chk

# clean_files
sp = named_spec(blank_id=2); bad = setup_file(sp); b0 = open(bad, "rb").read()
raises(ValueError, lambda: nonames.clean_files(bad, lessons_xlsx(sp)), "1 student has no Student ID")
assert open(bad, "rb").read() == b0
sp = named_spec(); sf = setup_file(sp); lx = lessons_xlsx(sp)
nonames.clean_files(sf, lx)
assert all(not s.get("name") for s in read_template(sf)["students"])
m = model_from_files(setup_file(named_spec()), lessons_xlsx(sp)); db = tmp("u.sqlite"); os.remove(db); database.write_db(m, db, spec=m["setup"])
nonames.clean_files(None, db); d1 = open(db, "rb").read(); assert SENT.encode() not in d1
nonames.clean_files(None, db); assert open(db, "rb").read() == d1
nonames.clean_files(sf, db); assert open(db, "rb").read() == d1
db2 = tmp("v.sqlite"); os.remove(db2); sp2 = named_spec(blank_id=0); m2 = model_from_files(setup_file(named_spec()), lessons_xlsx(sp)); m2["setup"] = sp2
database.write_db(m2, db2, spec=sp2); c2 = open(db2, "rb").read()
raises(ValueError, lambda: nonames.clean_files(None, db2), "1 student has no Student ID"); assert open(db2, "rb").read() == c2

# clean_model
mm = {"students": [{"id": "S1", "name": SENT, "cls": "1A"}, {"id": "S2", "name": SENT + "2", "cls": "1A"}],
      "setup": {"students": [{"id": "S1", "name": SENT}], "teachers": [{"name": "T"}]}, "checked_setup": {"students": [{"id": "S2", "name": SENT}]}}
assert nonames.clean_model(mm) == 4
assert SENT not in json.dumps(mm) and [s["name"] for s in mm["students"]] == ["S1", "S2"] and mm["setup"]["teachers"] == [{"name": "T"}]
assert nonames.clean_model({"students": []}) == 0
cm = {"students": [{"id": "S001", "name": SENT}], "checks": {"problems": [f"1 student clashes, e.g. S001 {SENT}."], "ok": False}}
nonames.clean_model(cm); assert SENT not in json.dumps(cm) and cm["checks"]["problems"] == ["1 student clashes, e.g. S001."]

# an OSError while cleaning goes out as it is: its text (a server path) never becomes the sentence sent to the browser
real = nonames.clean_workbook
def disk(p, pairs=None): raise OSError(f"no room at {p}")
nonames.clean_workbook = disk
try:
    try: nonames.clean_files(sf, lx); raise AssertionError("did not raise")
    except OSError as e: assert not isinstance(e, ValueError) and "no room" in str(e)
    except ValueError: raise AssertionError("an OSError became a ValueError")
finally: nonames.clean_workbook = real
real_rt = nonames.read_template
nonames.read_template = disk
try:
    try: nonames.clean_files(sf, None); raise AssertionError("did not raise")
    except ValueError: raise AssertionError("an OSError became a ValueError")
    except OSError: pass
finally: nonames.read_template = real_rt

# workbook_students: the Students sheet's rows as ID and name
ws_rows = nonames.workbook_students(bad)
assert sum(1 for r in ws_rows if r["id"] == "" and SENT in r["name"]) == 1 and all(SENT in r["name"] for r in ws_rows), ws_rows
assert nonames.workbook_students(lessons_xlsx(sp)) == []
print("ok")
