"""Plain-assert test that opens every page and file the site can make while student names are being read, as each kind of person, then
searches the disk: .venv/bin/python tests/test_names_walk.py
No test talks to the hub: student_names.fetch is replaced. Made-up names only."""
import glob, contextlib, io, json, os, pickle, re, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
DATA = tempfile.mkdtemp(); tempfile.tempdir = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")}
for k in ("HEADS_CODE", "ADMIN_RECOVERY_CODE", "HUB_API_URL", "HUB_API_KEY"): os.environ.pop(k, None)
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
    os.environ.update(HUB_API_URL="https://hub.invalid", HUB_API_KEY="k" * 32); N._reset(); N.refresh()
def off():
    os.environ.pop("HUB_API_URL", None); os.environ.pop("HUB_API_KEY", None); N._reset()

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

def walk_routes():
    """every GET address with nothing to fill in, and the ones that name a student"""
    out = sorted({r.rule for r in A.app.url_map.iter_rules() if "GET" in r.methods and not r.arguments and not r.rule.startswith("/logout")})
    assert len(out) > 40 and "/timetable" in out and "/me" in out, len(out)
    return out + ["/pdf/students/S001", "/files/html", "/files/excel", "/files/zip", "/files/db", "/student-codes?cls=" + model["students"][0]["cls"]]

@t
def every_page_and_file_is_made_with_names_read_and_no_name_is_kept():
    on()
    with open(sf, "rb") as f: r = C.post("/api/import", data=dict(file=(f, "setup.xlsx")), content_type="multipart/form-data")
    spec = r.get_json(); assert r.status_code == 200 and C.put("/api/setup", json=dict(spec=spec, why="Saved")).status_code == 200
    with open(lf, "rb") as a, open(sf, "rb") as b:
        r = C.post("/api/draft", data=dict(setup=(b, "setup.xlsx"), timetable=(a, "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()
    store.remake_files(); assert store.published()["meta"].get("files"), "the downloads are there to be walked"
    out = A.app.test_client(); one = mine("S003")          # S003 has no name in the hub
    named = {}
    for who, c in dict(committee=C, teacher=TEACH, student=STU, own=one, nobody=out).items():
        for url in walk_routes():
            r = c.get(url); body = r.get_data(); r.close()
            assert r.status_code < 500 or url.startswith("/api/hub/"), (who, url, r.status_code)     # the hub's own reads are off here: 503
            if SENT.encode() in body:
                named.setdefault(who, set()).add(url)
                assert "no-store" in r.headers.get("Cache-Control", ""), (who, url)
    assert "/timetable" in named["committee"] and "/api/student-names" in named["committee"], named
    assert not {"/files/html", "/files/excel", "/files/zip", "/files/db"} & named["committee"], "a kept download holds a name"
    for who in ("student", "own", "nobody"): assert who not in named, (who, named.get(who))
    assert scan(DATA) == [], scan(DATA)
    assert glob.glob(os.path.join(tempfile.gettempdir(), "tt-*")) == [], "a working folder was left"

print(f"names walk tests passed ({COUNT} ok)")
