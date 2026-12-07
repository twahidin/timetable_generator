"""Plain-assert tests for timetables published for some dates, on real publishes into a scratch DATA_DIR:
.venv/bin/python tests/test_temp_published.py"""
import copy, io, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import app as A, store, timetables as TT  # noqa: E402
from ttgen.export import model_from_files  # noqa: E402
from ttgen.template import write_template  # noqa: E402
from relief import calendar as RC, lessons as RLS, settings as RS  # noqa: E402
from datetime import date  # noqa: E402

c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": CODE}).status_code == 302

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return str(e)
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

assert c.put("/api/setup", json=A.sample("primary")).status_code == 200
SPEC = c.get("/api/setup").get_json()["spec"]
LEVEL = SPEC["classes"][0]["level"]
CA, CB = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL][:2]
DAYS = list(SPEC["day_structure"][LEVEL].keys())
L1 = SPEC["day_structure"][LEVEL][DAYS[0]].index("L")
SUBJ, SUBJ2 = SPEC["subjects"][0]["subject"], SPEC["subjects"][1]["subject"]
T1, T2 = [x["name"] for x in SPEC["teachers"]][:2]
R1, R2 = [v["room"] for v in SPEC["venues"] if (v.get("kind") or "classroom") == "classroom"][:2]
ROWS = [   # Band A: GA1 and GA2 at the same time; GB1 alone; GX at Band A's time (a clash with either)
    dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CA], subject=SUBJ, teachers=[T1], room=R1),
    dict(id=2, day=DAYS[1], p=L1, n=2, level=LEVEL, block="Band A", classes=[CA, CB], subject=SUBJ, group="GA1", teachers=[T1], room=R1),
    dict(id=2, day=DAYS[1], p=L1, n=2, level=LEVEL, block="Band A", classes=[CA, CB], subject=SUBJ2, group="GA2", teachers=[T2], room=R2),
    dict(id=3, day=DAYS[2], p=L1, n=1, level=LEVEL, classes=[CA, CB], subject=SUBJ2, group="GB1", teachers=[T2], room=R2),
    dict(id=4, day=DAYS[1], p=L1, n=1, level=LEVEL, classes=[CA, CB], subject=SUBJ2, group="GX", teachers=[T2], room=R2),
]
PEOPLE = [dict(id="S001", name="Aisha Rahman", **{"class": CA}, groups=["GA1", "GB1"]),
          dict(id="S002", name="Ben Koh", **{"class": CB}, groups=["GA2"]),
          dict(id="S003", name="Chen Li", **{"class": CA}, groups=[])]
ROWS_WEEK = [r for r in ROWS if r["id"] not in (1, 3)] + [     # no CA lesson in DAYS[0]'s slot, no GB1 lessons;
    dict(id=5, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CA, CB], subject="Orientation", teachers=[T1], room=R1)]  # a new lesson there
CAL_REAL = dict(terms=[dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd")], holidays=[])
TODAY = date(2026, 12, 15)                                       # patched into relief.lessons.today (and A.relief_lessons.today)
WEEK = dict(name="Orientation week", first="2027-01-04", last="2027-01-08")
SNAP = os.path.join(tempfile.mkdtemp(), "published")             # the main timetable of ROWS, published once, copied back by fresh()

RLS.today = lambda: TODAY
assert A.relief_lessons.today() == TODAY
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL_REAL))

def set_students(rows):
    """the setup's list becomes rows, by a whole replacement (publishes nothing)"""
    spec = c.get("/api/setup").get_json()["spec"]; spec["students"] = copy.deepcopy(rows)
    assert c.put("/api/setup", json=spec).status_code == 200

set_students(PEOPLE)

def _iso(d):
    return d.isoformat() if isinstance(d, date) else d

def _files(rows, spec):
    d = tempfile.mkdtemp(); sp, tp = os.path.join(d, "setup.xlsx"), os.path.join(d, "timetable.xlsx")
    with open(sp, "wb") as f: f.write(setup_bytes(spec))
    with open(tp, "wb") as f: f.write(workbook(rows))
    return sp, tp

def publish_main(rows=ROWS, *, spec=None, today=TODAY):
    """a real publish of the main timetable with the setup now (or spec) and the made-up lessons; returns store.published()"""
    spec = spec or store.setup_record()["spec"]; sp, tp = _files(rows, spec)
    store.publish(sp, tp, spec=spec, log=lambda *a: None, today=_iso(today))
    return store.published()

def publish_week(rows=ROWS_WEEK, *, today=TODAY, spec=None, **temp):
    """the same for some dates: temp=dict(WEEK, **temp); returns the new timetable's id"""
    spec = spec or store.setup_record()["spec"]; sp, tp = _files(rows, spec)
    m = store.publish(sp, tp, spec=spec, log=lambda *a: None, temp=dict(WEEK, **temp), today=_iso(today))
    return m["temp_id"]

def fresh():
    """the main timetable of ROWS published, no timetable for some dates"""
    shutil.rmtree(store.TEMP, ignore_errors=True)
    if not os.path.isdir(SNAP):
        publish_main(); shutil.copytree(store.PUB, SNAP)
    else:
        shutil.rmtree(store.PUB, ignore_errors=True); shutil.copytree(SNAP, store.PUB)
    store._cache.update(stamp=None, value=None)
    return store.published()

def tree(folder):
    """every file under folder: {relative path: bytes}"""
    out = {}
    for root, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(root, f)
            with open(p, "rb") as fh: out[os.path.relpath(p, folder)] = fh.read()
    return out

def temp_names():
    return sorted(os.listdir(store.TEMP)) if os.path.isdir(store.TEMP) else []

def subjects(pub):
    return sorted({x["subject"] for x in pub["model"]["lessons"]})

TESTS = []
def t(f): TESTS.append(f); return f

# --------------------------------------------------------------------------------------------------------- Task 3
@t
def the_first_date_is_the_first_day():
    pub = fresh()
    assert RC.school_day(CAL_REAL, pub["model"]["days"], date(2027, 1, 4)) == DAYS[0] == "Mon"
    assert [RC.school_day(CAL_REAL, pub["model"]["days"], date(2027, 1, d)) for d in range(4, 9)] == DAYS[:5]

@t
def published_is_the_main_dict():
    pub = fresh(); m = pub["model"]
    assert isinstance(pub, dict) and isinstance(pub, store.Timetables) and store.published() is pub
    assert pub.main is store._cache["value"] and pub["views"] is pub.main["views"] and pub["model"] is pub.main["model"]
    assert pub.versions == [] and pub.on("2027-01-04") is pub.main and "Orientation" not in subjects(pub)
    vid = publish_week(); b = store.published()
    assert b is not pub and store.published() is b and b["model"] is m and b.main is pub.main   # the main read once, kept
    v = b.on(WEEK["first"])
    assert v is not b.main and v is b.version(vid)["pub"] and b.on(date(2027, 1, 8)) is v and b.on("2027-01-11") is b.main
    assert "Orientation" in subjects(v) and v["meta"]["temp"] == WEEK and b.version(vid)["name"] == "Orientation week"
    assert b.version(vid)["published_at"] == v["meta"]["published_at"] and v["meta"]["school"] == pub["meta"]["school"]
    store._cache.update(stamp=None, value=None); b2 = store.published()   # as the old tests do: the main is read again
    assert b2 is not b and b2.main is not b.main and b2.version(vid)["pub"] is v and store.published() is b2
    assert temp_names() == [vid]

@t
def a_version_publish_leaves_the_main_folder_alone():
    pub = fresh(); before = tree(store.PUB); turns = dict(store._turns); main = pub.main
    main["views"][("view", "kept")] = "a page made before"
    a = publish_week()
    assert tree(store.PUB) == before
    b = publish_week(rows=ROWS, today=date(2027, 1, 6))              # a replace during its dates
    assert tree(store.PUB) == before and sorted(temp_names()) == sorted([a, b])
    store.take_off("Orientation week", "2027-01-07")
    assert tree(store.PUB) == before and store._turns == turns
    now = store.published()
    assert now.main is main and now["views"][("view", "kept")] == "a page made before"
    assert not any(os.path.exists(store.PUB + x) for x in (".new", ".old", ".files"))
    assert all(len(n) == 12 for n in temp_names()), temp_names()     # no .new or .old left beside the versions

@t
def take_off_during_its_dates_ends_it_yesterday():
    fresh(); vid = publish_week()
    plan = store.take_off("Orientation week", "2027-01-06")
    assert plan["text"] == "From today the main timetable is in use. Days before today keep Orientation week."
    b = store.published(); v = b.version(vid)
    assert b.on("2027-01-04") is v["pub"] and b.on("2027-01-05") is v["pub"]
    assert b.on("2027-01-06") is b.main and b.on("2027-01-08") is b.main
    assert (v["first"], v["last"]) == ("2027-01-04", "2027-01-05") and v["pub"]["meta"]["temp"]["last"] == "2027-01-05"
    assert os.path.isdir(store.folder_of(vid))
    raises(TT.Refused, lambda: store.take_off("Orientation week", "2027-01-06"), "Orientation week has ended, so there is nothing to take off.")
    fresh(); vid = publish_week()
    plan = store.take_off("orientation week", TODAY.isoformat())
    assert plan["text"] == "Orientation week will be taken off. Its dates use the main timetable."
    b = store.published()
    assert not os.path.exists(store.folder_of(vid)) and temp_names() == [] and b.versions == [] and b.on("2027-01-04") is b.main

@t
def replace_keeps_days_gone():
    fresh(); a = publish_week(); b = publish_week(rows=ROWS, today=date(2027, 1, 6))
    T = store.published(); old, new = T.version(a), T.version(b)
    assert (old["first"], old["last"]) == ("2027-01-04", "2027-01-05") and (new["first"], new["last"]) == ("2027-01-06", "2027-01-08")
    for d in (4, 5): assert T.on(date(2027, 1, d)) is old["pub"] and "Orientation" in subjects(old["pub"])
    for d in (6, 7, 8): assert T.on(date(2027, 1, d)) is new["pub"] and "Orientation" not in subjects(new["pub"])
    assert T.on("2027-01-11") is T.main
    rows = store.timetable_list("2027-01-06")
    assert rows[0] == dict(id=None, name="Main timetable", published_at=T.main["meta"]["published_at"])
    assert [r["name"] for r in rows] == ["Main timetable", "Orientation week"]
    r = rows[1]
    assert (r["first"], r["last"], r["ids"], r["id"], r["ended"]) == ("2027-01-04", "2027-01-08", [a, b], b, False)
    assert r["published_at"] == new["published_at"] and r["version"] is None
    assert r["take_off"] == "Orientation week will be taken off. Its dates use the main timetable."   # the live version starts today
    assert store.timetable_list("2027-01-07")[1]["take_off"] == "From today the main timetable is in use. Days before today keep Orientation week."
    ended = store.timetable_list("2027-01-09")[1]
    assert ended["ended"] is True and ended["take_off"] == ""
    fresh(); a = publish_week(); b = publish_week(first="2027-01-05")   # replaced before its first date: the old one goes
    T = store.published()
    assert temp_names() == [b] and T.version(a) is None and T.on("2027-01-04") is T.main and T.on("2027-01-05") is T.version(b)["pub"]
    assert [x["take_off"] for x in store.timetable_list(TODAY.isoformat())[1:]] == ["Orientation week will be taken off. Its dates use the main timetable."]

@t
def refusals_from_the_store():
    pub = fresh(); other = copy.deepcopy(store.setup_record()["spec"]); other["school"]["start_time"] = "08:00"
    sp, tp = _files(ROWS, other)
    assert model_from_files(sp, tp, spec=other)["times"] != pub["model"]["times"]     # the other period clock is real
    before, turns = tree(store.PUB), dict(store._turns)
    raises(TT.Refused, lambda: publish_week(spec=other),
           "The main timetable has other period times. A timetable for some dates keeps the main timetable's periods.")
    assert tree(store.PUB) == before and temp_names() == [] and store._turns == turns
    vid = publish_week(); week = tree(store.TEMP)
    MAIN = "Orientation week (Mon 4 – Fri 8 Jan 2027) was made with other period times. Take it off first, or publish it again with these periods."
    raises(TT.Refused, lambda: publish_main(spec=other), MAIN)
    raises(TT.Refused, lambda: publish_main(spec=other, today=None), MAIN)   # no date given: every version counts
    assert tree(store.PUB) == before and tree(store.TEMP) == week and store._turns == turns
    assert not os.path.exists(store.PUB + ".new") and store.published().version(vid)
    raises(TT.Refused, lambda: publish_week(name="Sports day", first="2027-01-08", last="2027-01-12"),
           "These dates overlap Orientation week (Mon 4 – Fri 8 Jan 2027).")
    assert tree(store.TEMP) == week
    b = publish_main(spec=other, today=date(2027, 1, 11))                 # the version has ended: it is not checked
    assert b["model"]["times"] != pub["model"]["times"] and b.version(vid) and store._turns["publish"] == turns["publish"] + 1
    shutil.rmtree(store.PUB); store._cache.update(stamp=None, value=None); shutil.rmtree(store.TEMP)
    assert store.published() is None
    raises(TT.Refused, publish_week, "Publish the main timetable first.")
    assert temp_names() == [] and not os.path.exists(store.PUB)

@t
def swap_and_note_per_folder():
    fresh(); vid = publish_week(); w = publish_week(name="Sports day", first="2027-01-11", last="2027-01-11")
    main0, w0, turns = tree(store.PUB), tree(store.folder_of(w)), dict(store._turns)
    b = store.published(); main = b.main
    m = copy.deepcopy(b.version(vid)["pub"]["model"]); m["lessons"] = m["lessons"][:1]
    with store._publishing: store.swap_model(m, vid=vid, students_at="x")
    b2 = store.published(); v = b2.version(vid)["pub"]
    assert v["model"]["lessons"] == m["lessons"] and v["meta"]["students_at"] == "x" and v["meta"]["temp"] == WEEK
    assert tree(store.PUB) == main0 and tree(store.folder_of(w)) == w0 and store._turns == turns and b2.main is main
    assert not os.path.exists(os.path.join(store.folder_of(vid), "model.pkl.tmp"))
    store.published_note("version", "v-abc", vid=vid)
    assert store.published().version(vid)["pub"]["meta"]["version"] == "v-abc" and tree(store.PUB) == main0
    assert [r.get("version") for r in store.timetable_list(TODAY.isoformat())[1:]] == ["v-abc", None]
    store.published_note("k", 1)                                         # the main's note as before, on the main only
    assert store.published()["meta"]["k"] == 1 and "k" not in store.published().version(vid)["pub"]["meta"]
    main1 = tree(store.PUB)
    assert store.remake_files(vid) is True
    v = store.published().version(vid)["pub"]
    assert v["meta"]["files_at"] and v["meta"]["files_behind"] is False and v["meta"]["temp"] == WEEK and v["meta"]["version"] == "v-abc"
    assert os.path.exists(os.path.join(store.folder_of(vid), v["meta"]["files"]["excel"]))
    assert tree(store.PUB) == main1 and tree(store.folder_of(w)) == w0 and store._turns == turns
    assert sorted(temp_names()) == sorted([vid, w])

@t
def folder_of_names():
    assert store.folder_of(None) == store.PUB and store.TEMP == os.path.join(store.DATA, "published_temp")
    assert store.folder_of("0123456789ab") == os.path.join(store.TEMP, "0123456789ab")
    for bad in ("0123456789AB", "0123456789a", "0123456789abc", "0123456789ab\n", "../published", "", 5):
        raises(ValueError, lambda: store.folder_of(bad))

@t
def a_broken_temp_folder_is_skipped():
    fresh(); vid = publish_week()
    for name, meta in (("aaaaaaaaaaaa", {}), ("bbbbbbbbbbbb", dict(temp=dict(name="X", first="2027-02-01", last="2027-02-05")))):
        os.makedirs(os.path.join(store.TEMP, name)); store.write_json(os.path.join(store.TEMP, name, "meta.json"), meta)   # no temp; no model.pkl
    os.makedirs(os.path.join(store.TEMP, vid + ".new"))
    b = store.published()
    assert [v["id"] for v in b.versions] == [vid] and b.on("2027-02-02") is b.main and store.published() is b

if __name__ == "__main__":
    for f in TESTS: f()
    print(f"{len(TESTS)} checks passed")
