"""Plain-assert tests of the second one-off clean (a student's name in the setup's notes sheet): .venv/bin/python tests/test_notes_clean.py
Every name here is made up."""
import contextlib, io, json, os, pickle, sqlite3, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, HUB_API_URL="", HUB_API_KEY="")
import openpyxl  # noqa: E402
import names_clean, nonames, notes_clean as C, store, student_names  # noqa: E402

WHO, OTHER = "ZED MADEUP QUILL", "Hubby Madeup Name"
LINE = "• {} (4I3) was in both 4EMC and 4EMK in 2026; kept 4EMC (Mathematics G2)."
NEW = LINE.format("One student")
def P(*a):
    p = os.path.join(DATA, *a); os.makedirs(os.path.dirname(p), exist_ok=True); return p
def jsave(p, x, **k):
    with open(p, "w", encoding="utf-8") as f: json.dump(x, f, **k)
def jload(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def raw(p):
    with open(p, "rb") as f: return f.read()
def spec(who=WHO):
    return dict(students=[dict(id="S1", **{"class": "4I3"})], teachers=[dict(name="Mdm Made Up")],
                extra_sheets=[dict(name="2027 notes", rows=[["Other words"], [LINE.format(who)], ["• 4I3: (4I3) was busy"]])])
def book(p, sheet, who=WHO):
    wb = openpyxl.Workbook(); wb.active.title = sheet; ws = wb.create_sheet("2027 notes"); ws["A1"] = "Other words"; ws["A2"] = LINE.format(who); ws["A2"].font = openpyxl.styles.Font(bold=True); wb.save(p)
def db(p, who=WHO):
    con = sqlite3.connect(p); con.execute("CREATE TABLE meta (key TEXT, value TEXT)"); con.execute("CREATE TABLE lessons (x TEXT)")
    con.execute("INSERT INTO meta VALUES ('setup', ?)", (json.dumps(spec(who)),)); con.execute("INSERT INTO lessons VALUES ('kept')"); con.commit(); con.close()

jsave(P("setup.json"), dict(v=7, spec=spec()), ensure_ascii=False)
jsave(P("setup_history", "1.json"), dict(v=3, spec=spec()), ensure_ascii=False)
jsave(P("setup_history", "2.json"), dict(v=4, spec=dict(students=[], extra_sheets=[])))     # nothing to change: left byte for byte
jsave(P("runs", "a", "work.json"), spec())                                                  # the bullet as \u2022
jsave(P("runs", "a", "solve1_spec.json"), spec())
book(P("runs", "a", "solve1_setup.xlsx"), "Settings"); book(P("draft_versions", "v1", "setup.xlsx"), "Settings"); book(P("runs", "a", "solve1_timetable.xlsx"), "Lessons")
db(P("draft", "timetable.sqlite")); db(P("published", "timetable.sqlite")); db(P("options", "o1", "timetable.sqlite"))
with open(P("published", "model.pkl"), "wb") as f: pickle.dump(dict(setup=spec(), checked_setup=spec(), t=(1, [LINE.format(WHO)]), students=[]), f)
with open(P("setup_history", "3.json"), "wb") as f: f.write(b"\xff\xfe not json")               # cannot be read: not touched, no harm
jsave(P("setup_history", "4.json"), dict(note=OTHER))                                        # holds a name only the hub knows
with open(P("relief", "note.pdf"), "wb") as f: f.write(b"%PDF-1.4 plain")
jsave(P("relief", OTHER + " letter.json"), {})                                              # a name in a file's own name
HOLD = sorted(["setup.json", "setup_history/1.json", "runs/a/work.json", "runs/a/solve1_spec.json", "runs/a/solve1_setup.xlsx", "runs/a/solve1_timetable.xlsx", "draft_versions/v1/setup.xlsx",
               "draft/timetable.sqlite", "published/timetable.sqlite", "options/o1/timetable.sqlite", "published/model.pkl"])
assert nonames.holds(DATA, [WHO]) == HOLD, nonames.holds(DATA, [WHO])      # the fixture really holds it everywhere
store.write_json(names_clean.MARK, dict(state="done", at="1 Dec 2026, 09:00", started=1.0, changed=79, removed_students=0, left=HOLD, listed=True))
same = {f: raw(P(*f.split("/"))) for f in ("setup_history/2.json", "setup_history/3.json", "setup_history/4.json", "relief/note.pdf")}

# ---- the rewrites, with the hub not set up: the name is gone everywhere, and the list waits
C.TRIES, C.PAUSE = 2, 0
err = io.StringIO()
with contextlib.redirect_stderr(err):
    m = C.run(); C.wait()
assert m["changed"] == len(HOLD) and m["failed"] == [], m
assert nonames.holds(DATA, [WHO]) == [], nonames.holds(DATA, [WHO])
assert WHO not in err.getvalue() and "changed 11 files" in err.getvalue(), err.getvalue()
s = jload(P("setup.json")); assert s["v"] == 8 and s["spec"] == spec("One student")
assert jload(P("setup_history", "1.json")) == dict(v=3, spec=spec("One student")) and jload(P("runs", "a", "work.json")) == spec("One student")
wb = openpyxl.load_workbook(P("draft_versions", "v1", "setup.xlsx")); assert wb.sheetnames == ["Settings", "2027 notes"] and wb["2027 notes"]["A2"].value == NEW and wb["2027 notes"]["A2"].font.b and wb["2027 notes"]["A1"].value == "Other words"
con = sqlite3.connect(P("draft", "timetable.sqlite")); assert json.loads(con.execute("SELECT value FROM meta").fetchone()[0]) == spec("One student") and con.execute("SELECT x FROM lessons").fetchone() == ("kept",); con.close()
with open(P("published", "model.pkl"), "rb") as f: pm = pickle.load(f)
assert pm == dict(setup=spec("One student"), checked_setup=spec("One student"), t=(1, [NEW]), students=[])
for f, b in same.items(): assert raw(P(*f.split("/"))) == b, f
assert not [f for _, _, fs in os.walk(DATA) for f in fs if f.startswith(names_clean.TMP)]
c = names_clean.report(); assert c["left"] == HOLD and c["changed"] == 90, c          # no names from the hub: the old list stays, never emptied unchecked
assert C.report()["listed"] is False

# ---- a restart: nothing is rewritten again; with the hub's names the list is made again
student_names.get = lambda: {"H1": OTHER, "H2": "Student"}       # a one-word name is an ordinary word: not looked for
before = raw(P("setup.json"))
with contextlib.redirect_stderr(io.StringIO()): assert C.run() is None; C.wait()
assert raw(P("setup.json")) == before
c = names_clean.report(); assert c["left"] == ["relief/", "setup_history/4.json"] and c["changed"] == 90 and c["state"] == "done" and c["removed_students"] == 0, c
assert C.report()["listed"] is True
at = raw(names_clean.MARK); assert C.run() is None; C.wait(); assert raw(names_clean.MARK) == at       # and then never again

# ---- a file that cannot be put back is left as it was, and is told
os.remove(C.MARK); bad = P("draft_versions", "v2", "setup.xlsx"); book(bad, "NoSettings"); b0 = raw(bad)
with contextlib.redirect_stderr(io.StringIO()): m = C.run(); C.wait()
assert m["failed"] == ["draft_versions/v2/setup.xlsx"] and raw(bad) == b0 and "draft_versions/v2/setup.xlsx" in names_clean.report()["left"], m

# ---- the shapes that are awkward: escapes, an apostrophe, a no-break space, lines of a .jsonl, JSON kept in a database
for who in ("ZOË D’MADEUP", "O'MADEUP QUILL", "ZED\u00a0MADEUP", "ZED S/O MADEUP"):
    for asc in (True, False):
        x = json.dumps(spec(who), ensure_ascii=asc); assert json.loads(C.swap(x)) == spec("One student"), (who, asc)
    a, b = P("awk", "1.jsonl"), P("awk", "timetable.sqlite"); k = P("awk", "setup.xlsx")
    with open(a, "w", encoding="utf-8") as f: f.write("not json\n" + json.dumps(dict(text=LINE.format(who))) + "\n" + json.dumps(dict(n=1)) + "\n")
    if os.path.exists(b): os.remove(b)
    db(b, who); book(k, "Settings", who); assert C._json(a) and C._db(b) and C._xlsx(k) and C._told(a) and C._told(b) and C._told(k), who
    with open(a, encoding="utf-8") as f: ls = f.read().split("\n")
    assert ls[0] == "not json" and json.loads(ls[1]) == dict(text=NEW) and json.loads(ls[2]) == dict(n=1) and openpyxl.load_workbook(k)["2027 notes"]["A2"].value == NEW, who
assert C.swap("•\u00a0ZED QUILL\u00a0" + C.AFTER) == "•\u00a0One student\u00a0" + C.AFTER
odd = "4EMC full; ZED QUILL " + C.AFTER; assert C.swap(odd) == odd          # not guessed at: told instead (below)

# ---- the line in a shape it cannot change, another kind of file, and a file that holds a student the hub no longer has: all stay on the list
import shutil  # noqa: E402
shutil.rmtree(P("awk", "x").rsplit(os.sep, 1)[0]); os.remove(C.MARK); os.remove(bad)
jsave(P("odd", "1.json"), dict(t=odd))
with open(P("odd", "2.txt"), "w", encoding="utf-8") as f: f.write(LINE.format(WHO))
jsave(P("odd", "gone.json"), dict(t="Left School Long Ago"))
store.write_json(names_clean.MARK, dict(names_clean.report(), left=["odd/gone.json", "odd/no longer here.json", "runs/a/work.json"]))
with contextlib.redirect_stderr(io.StringIO()): C.run(); C.wait()
c = names_clean.report()["left"]; assert c == ["odd/1.json", "odd/2.txt", "odd/gone.json", "relief/", "setup_history/4.json"], c
# the same without the hub: the unchanged line is told all the same
student_names.get = lambda: {}; os.remove(C.MARK); store.write_json(names_clean.MARK, dict(names_clean.report(), left=[]))
with contextlib.redirect_stderr(io.StringIO()): C.run(); C.wait()
c = names_clean.report()["left"]; assert c == ["odd/1.json", "odd/2.txt"] and C.report()["listed"] is False, c

# ---- the files were read into memory before the clean: what is in memory after it is the clean one, so nothing writes the name back
os.remove(C.MARK); jsave(P("setup.json"), dict(v=9, spec=spec()), ensure_ascii=False)
assert WHO in json.dumps(store.setup_record()); store._cache.update(stamp=("old",), value="old")
with open(P("published", "model.pkl"), "wb") as f: pickle.dump(dict(setup=spec()), f)
with contextlib.redirect_stderr(io.StringIO()): C.run(); C.wait()
assert store._cache["value"] is None and store.setup_record()["v"] == 11 and WHO not in json.dumps(store.setup_record())
assert not store._lock.locked() and not store._publishing.locked()

# ---- the first clean has not ended: this one waits for a later start
os.remove(C.MARK); store.write_json(names_clean.MARK, dict(state="listing", left=[], changed=0)); 
err = io.StringIO()
with contextlib.redirect_stderr(err): assert C.run() is None and C.report() is None
assert "waits for the first clean" in err.getvalue()
# ---- a site with no such line: nothing changes
assert C.swap("(4I3) was in both") == "(4I3) was in both" and C.swap(NEW) == NEW
print("ok")
