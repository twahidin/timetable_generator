"""Plain-assert tests proving tests/no_names_scan.py sees the sentinel in each kind of file: .venv/bin/python tests/test_no_names_scan.py"""
import io, json, os, pickle, sqlite3, sys, tempfile, unicodedata, zipfile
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
# nonames.holds matches whole names only: a student "Tan" does not flag the teacher "Tanaka", but "Mr Tan" is flagged (a file to look at)
H = nonames.holds
assert H(folder(**{"t.json": json.dumps({"teacher": "Ms Tanaka"})}), ["Tan"]) == []
assert H(folder(**{"t.json": json.dumps({"teacher": "Mr Tan"})}), ["Tan"]) == ["t.json"]
assert H(folder(**{"t.txt": "xTan"}), ["Tan"]) == [] and H(folder(**{"t.txt": "Tan_1"}), ["Tan"]) == ["t.txt"]   # "_" ends a word
assert H(folder(**{"t.txt": "S001 Zoë Lim, 1A"}), ["Zoë Lim"]) == ["t.txt"] and H(folder(**{"t.txt": "Zoë Limited"}), ["Zoë Lim"]) == []   # a name of two words, a letter above 127
assert H(folder(**{"t.txt": "Tanaka".encode("utf-16-le")}), ["Tan"]) == [] and H(folder(**{"t.txt": b"\x00" + "Mr Tan.".encode("utf-16-be")}), ["Tan"]) == ["t.txt"]   # UTF-16, at an odd offset too
assert H(folder(**{f"Tanaka.txt": "x"}), ["Tan"]) == [] and H(folder(**{f"S1 Tan.pdf": "x"}), ["Tan"]) == ["S1 Tan.pdf"]   # a file's own name
d = tempfile.mkdtemp(); con = sqlite3.connect(os.path.join(d, "t.sqlite")); con.execute("CREATE TABLE t (a TEXT)"); con.execute("INSERT INTO t VALUES ('Tanaka'), ('S1')"); con.commit(); con.close()
assert H(d, ["Tan"]) == [] and H(d, ["S1"]) == ["t.sqlite"]   # a sqlite cell: whole cell words, though the record bytes run together
assert H(folder(**{"m.pkl": pickle.dumps({"t": "Tanaka"})}), ["Tan"]) == [] and H(folder(**{"m.pkl": pickle.dumps({"t": "Mr Tan"})}), ["Tan"]) == ["m.pkl"]
assert H(folder(**{"z.zip": zip_bytes({"a.txt": "Tanaka"})}), ["Tan"]) == [] and H(folder(**{"z.zip": zip_bytes({"a.txt": "a Tan b"})}), ["Tan"]) == ["z.zip"]
assert H(folder(**{"a.txt": "x"}), []) == [] and H(folder(**{"a.txt": " - "}), [" ", "-"]) == []   # no words, or none with a letter or digit: nothing is looked for
assert H(folder(**{"a.txt": "Tan", "b.txt": "Tan"}), ["Tan"], skip=[]) == ["a.txt", "b.txt"]
d = folder(**{"a.txt": "Tan", "b.txt": "Tan"}); assert H(d, ["Tan"], skip=[os.path.join(d, "b.txt")]) == ["a.txt"]
assert H(folder(**{"q.txt": "said “Tan” then"}), ["Tan"]) == ["q.txt"] and H(folder(**{"q.txt": "Tan… and"}), ["Tan"]) == ["q.txt"]   # beside punctuation above 127
assert H(folder(**{"q.txt": "「Tan」"}), ["Tan"]) == ["q.txt"] and H(folder(**{"q.txt": b"\xffTan\xfe"}), ["Tan"]) == ["q.txt"]   # CJK marks, bytes that are not UTF-8
assert nonames.Words(["Tan"]).raw(pickle.dumps(["Tan"], protocol=4))   # a pickled string followed by its memo mark
# a name kept as JSON \\u escapes, or decomposed (NFD), is found by the word as typed: in a .json file and in a database's meta cell
for nm in ("Zoë Lim", "Ann O’Neil", "陈小明"):
    for text in (json.dumps({"n": nm}), json.dumps({"n": nm}, ensure_ascii=False), json.dumps({"n": unicodedata.normalize("NFD", nm)}, ensure_ascii=False)):
        assert H(folder(**{"a.json": text}), [nm]) == ["a.json"], (nm, text)
        d = tempfile.mkdtemp(); con = sqlite3.connect(os.path.join(d, "m.sqlite")); con.execute("CREATE TABLE meta (key TEXT, value TEXT)")
        con.execute("INSERT INTO meta VALUES ('checks', ?)", (text,)); con.commit(); con.close()
        assert H(d, [nm]) == ["m.sqlite"], (nm, text)
assert H(folder(**{"a.json": json.dumps({"n": "Zoë Limited"})}), ["Zoë Lim"]) == []
# a big file is read in parts: a word over the edge of a part is found, one that runs on over it is not
lim = nonames.CHUNK
try:
    nonames.CHUNK = 16
    for k in range(0, 40):
        pad = "." * k
        assert H(folder(**{"b.txt": pad + " Zyx Wvq " + pad}), ["Zyx Wvq"]) == ["b.txt"], k
        assert H(folder(**{"b.txt": pad + " Zyx Wvqponm " + pad}), ["Zyx Wvq"]) == [], k
        assert H(folder(**{"b.txt": pad + " Tanaka " + pad}), ["Tan"]) == [], k
        assert H(folder(**{"b.txt": (pad + " Zoë Lim " + pad).encode("utf-16-le")}), ["Zoë Lim"]) == ["b.txt"], k
        assert H(folder(**{"b.txt": (pad + " Zoë Limit " + pad).encode("utf-8")}), ["Zoë Lim"]) == [], k
    big = zip_bytes({"a.txt": "x" * 50 + " Tan " + "y" * 50})
    assert H(folder(**{"z.zip": big}), ["Tan"]) == ["z.zip"] and H(folder(**{"z.zip": big}), ["Lim"]) == []   # a big zip, member by member, in parts
    d = tempfile.mkdtemp(); con = sqlite3.connect(os.path.join(d, "t.sqlite")); con.execute("CREATE TABLE t (a TEXT)"); con.execute("INSERT INTO t VALUES ('S1Tan')"); con.commit(); con.close()
    assert H(d, ["Tan"]) == [] and H(d, ["S1Tan"]) == ["t.sqlite"]   # a big database, read in place
finally: nonames.CHUNK = lim
# a pickle is read as plain data only: one that would run code is refused, and nothing runs
ran = os.path.join(tempfile.mkdtemp(), "ran")
class Evil:
    def __reduce__(self): return (os.makedirs, (ran,))
assert H(folder(**{"e.pkl": pickle.dumps(Evil())}), ["Tan"]) == [] and not os.path.exists(ran)
# too big to open (a file, a zip member) or zips nested too deep: listed, to look at
lim = (nonames.MAX_FILE, nonames.MAX_MEMBER, nonames.MAX_DEPTH)
try:
    nonames.MAX_FILE = 5; assert H(folder(**{"big.txt": "nothing here"}), ["Tan"]) == ["big.txt"]; nonames.MAX_FILE = lim[0]
    nonames.MAX_MEMBER = 5; assert H(folder(**{"z.zip": zip_bytes({"a.txt": "nothing here"})}), ["Tan"]) == ["z.zip"]; nonames.MAX_MEMBER = lim[1]
    nonames.MAX_DEPTH = 1; assert H(folder(**{"z.zip": zip_bytes({"in.zip": zip_bytes({"a.txt": "nothing"})})}), ["Tan"]) == ["z.zip"]
finally: nonames.MAX_FILE, nonames.MAX_MEMBER, nonames.MAX_DEPTH = lim
assert H(folder(**{"z.zip": zip_bytes({"in.zip": zip_bytes({"a.txt": "nothing"})})}), ["Tan"]) == []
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
