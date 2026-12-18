"""Plain-assert tests proving tests/no_names_scan.py sees the sentinel in each kind of file: .venv/bin/python tests/test_no_names_scan.py"""
import io, json, os, pickle, sqlite3, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY="x", COMMITTEE_CODE="x")
import openpyxl  # noqa: E402
from no_names_scan import SENT, scan, watch_models  # noqa: E402
from ttgen import export as E  # noqa: E402
from ttgen.samples import primary  # noqa: E402
from ttgen.template import write_template  # noqa: E402

def folder(**files):
    d = tempfile.mkdtemp()
    for n, data in files.items():
        p = os.path.join(d, n); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data if isinstance(data, bytes) else data.encode())
    return d

def zip_bytes(members):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in members.items(): z.writestr(n, d)
    return b.getvalue()

def sees(d, name): got = scan(d); assert got == [name], (name, got)

# clean files are not named
assert scan(folder(**{"a.json": json.dumps({"x": "Mr Plain"}), "b.txt": "nothing", "sub/c.bin": b"\x00\x01"})) == []
assert scan(tempfile.mkdtemp()) == []

sees(folder(**{f"{SENT}.txt": "x"}), f"{SENT}.txt")                                    # a file name
d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, SENT)); assert scan(d) == [SENT]   # a folder name
sees(folder(**{"s.json": json.dumps({"students": [{"name": SENT}]})}), "s.json")        # a JSON file
sees(folder(**{"u.txt": SENT.encode("utf-16")}), "u.txt")                              # UTF-16 (with a BOM)
sees(folder(**{"u.txt": SENT.encode("utf-16-be")}), "u.txt")                           # UTF-16, big end
wb = openpyxl.Workbook(); wb.active["B3"] = f"{SENT} Lim"; b = io.BytesIO(); wb.save(b)   # an xlsx cell (its sharedStrings, inside a zip)
sees(folder(**{"w.xlsx": b.getvalue()}), "w.xlsx")
sees(folder(**{"z.zip": zip_bytes({f"{SENT}.txt": "x"})}), "z.zip")                    # a zip member's name
sees(folder(**{"z.zip": zip_bytes({"a.txt": f"hello {SENT}"})}), "z.zip")             # a zip member's content
sees(folder(**{"z.zip": zip_bytes({"in.zip": zip_bytes({"deep.txt": SENT})})}), "z.zip")   # a zip in a zip
d = tempfile.mkdtemp(); con = sqlite3.connect(os.path.join(d, "t.sqlite")); con.execute("CREATE TABLE students (id TEXT, name TEXT)")
con.execute("INSERT INTO students VALUES ('S1', ?)", (SENT,)); con.commit(); con.close(); sees(d, "t.sqlite")   # a sqlite cell
sees(folder(**{"m.pkl": pickle.dumps({"students": [{"name": SENT}]})}), "m.pkl")        # a pickle
d = tempfile.mkdtemp(); con = sqlite3.connect(os.path.join(d, "clean.sqlite")); con.execute("CREATE TABLE s (name TEXT)"); con.execute("INSERT INTO s VALUES ('S1')"); con.commit(); con.close()
assert scan(d) == []

import nonames  # noqa: E402
# a model with the sentinel as one student's name, made as the site makes one
sp = primary(); sp["students"] = sp["students"][:6]
sp["students"][0]["name"] = SENT
wd = tempfile.mkdtemp(); sf = os.path.join(wd, "setup.xlsx"); write_template(sp, sf)
cls = sp["classes"][0]; lv = cls["level"]; day = list(sp["day_structure"][lv].keys())[0]
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
ws.append([1, day, 1, 1, 1, "", "", lv, "", cls["class"], sp["subjects"][0]["subject"], "Entire Class", "", "", "", ""])
lf = os.path.join(wd, "timetable.xlsx"); wb.save(lf)
m = E.model_from_files(sf, lf)
assert any(s["name"] == SENT for s in m["students"])

# a PDF outline entry made by write_pdfs, bare and inside a zip
pd = tempfile.mkdtemp(); E.write_pdfs(m, pd, kinds=("students",), individual=False, log=lambda *a: None)
pdfs = [os.path.relpath(os.path.join(dp, f), pd) for dp, _, fs in os.walk(pd) for f in fs if f.endswith(".pdf")]
assert pdfs, "no PDF made"
got = scan(pd); assert got and all(g in pdfs for g in got), got
zd = tempfile.mkdtemp(); open(os.path.join(zd, "all.zip"), "wb").write(zip_bytes({"PDF/book.pdf": open(os.path.join(pd, pdfs[0]), "rb").read()}))
sees(zd, "all.zip")
# the same model with no sentinel is clean
nonames.clean_model(m)
pd2 = tempfile.mkdtemp(); E.write_pdfs(m, pd2, kinds=("students",), individual=False, log=lambda *a: None); assert scan(pd2) == []

# watch_models: a model with the sentinel handed to export_all is seen; a clean one is not; the originals come back
orig = E.export_all
m["students"][0]["name"] = SENT
with watch_models() as w:
    E.export_all(m, tempfile.mkdtemp(), pdf=False, html=False, excel=False, db=False, log=lambda *a: None)
    assert "export_all" in w.dirty(), w.dirty()
nonames.clean_model(m)
with watch_models() as w:
    E.export_all(m, tempfile.mkdtemp(), pdf=False, html=False, excel=False, db=False, log=lambda *a: None)
    assert w.calls == ["export_all"] and w.dirty() == []
m["students"][0]["name"] = SENT
with watch_models() as w:   # the page text of a PDF: the view handed to the PDF writer
    E.student_view(m, m["students"][0])
    E.write_pdfs(m, tempfile.mkdtemp(), kinds=("students",), individual=False, log=lambda *a: None)
    assert "write_pdfs" in w.dirty() and "student_view" in w.dirty(), w.dirty()
assert E.export_all is orig
print("ok")

# code_slips_pdf is watched too: a model with a name, and a clean one
with watch_models() as w:
    mm = dict(m, students=[dict(m["students"][0], name=SENT)]); E.code_slips_pdf(mm, {m["students"][0]["id"]: "AAAA-BBBB"}, "http://x/student", os.path.join(tempfile.mkdtemp(), "slips.pdf"))
    assert w.calls == ["code_slips_pdf"] and w.dirty() == ["code_slips_pdf"], (w.calls, w.dirty())
with watch_models() as w:
    mm = dict(m, students=[dict(m["students"][0], name=m["students"][0]["id"])]); E.code_slips_pdf(mm, {m["students"][0]["id"]: "AAAA-BBBB"}, "http://x/student", os.path.join(tempfile.mkdtemp(), "slips.pdf"))
    assert w.calls == ["code_slips_pdf"] and w.dirty() == [], (w.calls, w.dirty())
assert E.code_slips_pdf is not None and getattr(E.code_slips_pdf, "__wrapped__", None) is None   # the original is back
