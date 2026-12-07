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
import app as A, draft, history as H, store, timetables as TT, versions  # noqa: E402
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
    assert rows[0] == dict(id=None, name="Main timetable", published_at=T.main["meta"]["published_at"], version=None)   # a store publish keeps no version (ruling 27: the row carries it)
    assert [r["name"] for r in rows] == ["Main timetable", "Orientation week"]
    r = rows[1]
    assert (r["first"], r["last"], r["ids"], r["id"], r["ended"]) == ("2027-01-04", "2027-01-08", [a, b], b, False)
    assert r["published_at"] == new["published_at"] and r["version"] is None
    assert r["take_off"] == "From today the main timetable is in use. Days before today keep Orientation week."   # the live version starts today, its name started 4 Jan (Task 4)
    assert store.timetable_list("2027-01-07")[1]["take_off"] == "From today the main timetable is in use. Days before today keep Orientation week."
    ended = store.timetable_list("2027-01-09")[1]
    assert ended["ended"] is True and ended["take_off"] == ""
    fresh(); a = publish_week(); b = publish_week(first="2027-01-05")   # replaced before its first date: the old one goes
    T = store.published()
    assert temp_names() == [b] and T.version(a) is None and T.on("2027-01-04") is T.main and T.on("2027-01-05") is T.version(b)["pub"]
    assert [x["take_off"] for x in store.timetable_list(TODAY.isoformat())[1:]] == ["Orientation week will be taken off. Its dates use the main timetable."]

@t
def a_running_week_moved_later_ends_yesterday():   # ruling 29: today Wed 6 Jan, the week of 4-8 Jan published again for later dates
    DURING = "From today the main timetable is in use. Days before today keep Orientation week."
    day = date(2027, 1, 6)
    fresh(); a = publish_week(); b = publish_week(rows=ROWS, today=day, first="2027-01-18", last="2027-01-22")
    T = store.published(); old, new = T.version(a), T.version(b)
    assert (old["first"], old["last"]) == ("2027-01-04", "2027-01-05") and (new["first"], new["last"]) == ("2027-01-18", "2027-01-22")
    for d in (4, 5): assert T.on(date(2027, 1, d)) is old["pub"]
    for d in (6, 7, 8, 11, 15): assert T.on(date(2027, 1, d)) is T.main, d                    # from today the main timetable
    for d in (18, 22): assert T.on(date(2027, 1, d)) is new["pub"]
    rows = store.timetable_list(day.isoformat())   # two rows of the name: the live one, and the days gone under Ended
    assert [(r["name"], r["first"], r["last"], r["ids"], r["ended"]) for r in rows[1:]] == [
        ("Orientation week", "2027-01-18", "2027-01-22", [b], False), ("Orientation week", "2027-01-04", "2027-01-05", [a], True)], rows
    assert [r["take_off"] for r in rows[1:]] == ["Orientation week will be taken off. Its dates use the main timetable.", ""]
    with today_is(day):                                                                         # once more: the one ahead is replaced, none is running
        ck = check(name="Orientation week", first="2027-01-18", last="2027-01-22")
        assert ck["replaces"] == "This replaces Orientation week (Mon 18 – Fri 22 Jan 2027)." and ck["replaces_today"] == "", ck
    plan = store.take_off("Orientation week", day.isoformat())                                   # Take it off: the live one only
    assert plan["remove"] == [b] and plan["end"] == {} and plan["text"] == "Orientation week will be taken off. Its dates use the main timetable."
    T = store.published(); assert T.version(b) is None and T.on("2027-01-05") is T.version(a)["pub"] and T.on("2027-01-18") is T.main
    fresh(); a = publish_week()                                                                 # the check says it before the publish
    with today_is(day):
        ck = check(name="Orientation week", first="2027-01-18", last="2027-01-22")
        assert ck["replaces"] == "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027)." and ck["replaces_today"] == DURING, ck
        ck = check(name="Orientation week", first="2027-01-11", last="2027-01-15")
        assert ck["replaces"] == "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027)." and ck["replaces_today"] == "", ck
    b = publish_week(rows=ROWS, today=day, first="2027-01-11", last="2027-01-15")             # Mon 11, its next weekday: it runs to Fri 8, one row
    T = store.published(); old, new = T.version(a), T.version(b)
    assert (old["first"], old["last"]) == ("2027-01-04", "2027-01-08")
    for d in (6, 8): assert T.on(date(2027, 1, d)) is old["pub"]
    for d in (11, 15): assert T.on(date(2027, 1, d)) is new["pub"]
    rows = store.timetable_list(day.isoformat())
    assert [(r["name"], r["first"], r["last"], r["ids"], r["ended"], r["take_off"]) for r in rows[1:]] == [
        ("Orientation week", "2027-01-04", "2027-01-15", [a, b], False, DURING)], rows
    plan = store.take_off("Orientation week", day.isoformat())                                   # the whole run: yesterday for the one running, the next one goes
    assert plan["end"] == {a: "2027-01-05"} and plan["remove"] == [b] and plan["text"] == DURING
    T = store.published(); assert T.version(b) is None and T.on("2027-01-05") is T.version(a)["pub"] and T.on("2027-01-06") is T.main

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
    assert not_dated(lambda: publish_main(spec=other, today=None))      # no date given while versions are kept: a fault, not a sentence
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

def not_dated(f):
    """f raises a plain ValueError (a caller's fault), not a timetables.Refused sentence"""
    try: f()
    except ValueError as e:
        assert type(e) is ValueError, repr(e)
        return True
    raise AssertionError("did not raise")

def broken_main_model():
    """the main timetable's model.pkl cut short, its cache dropped (as after a restart): published() cannot read it"""
    p = os.path.join(store.PUB, "model.pkl")
    with open(p, "rb") as f: head = f.read(40)
    with open(p, "wb") as f: f.write(head)
    store._cache.update(stamp=None, value=None)
    raises(Exception, store.published)

def main_reads(today):
    """a main publish of ROWS (store.publish alone, nothing read after it): the folders store._read_pub read meanwhile"""
    spec = store.setup_record()["spec"]; sp, tp = _files(ROWS, spec)
    real, seen = store._read_pub, []
    store._read_pub = lambda folder: (seen.append(folder), real(folder))[1]
    try: store.publish(sp, tp, spec=spec, log=lambda *a: None, today=_iso(today))
    finally: store._read_pub = real
    return seen

@t
def a_main_publish_never_reads_the_main_it_replaces():
    fresh(); broken_main_model()
    assert main_reads(None) == []                                          # no version kept: no date needed, nothing read, as before
    assert store.published()["model"]["lessons"]                          # the repair works: the new main reads
    vid = publish_week(); broken_main_model()
    assert store.PUB not in main_reads(TODAY)                              # a version kept: only the versions' folders are read
    assert store.published().version(vid) and store.published()["model"]["lessons"]
    shutil.rmtree(store.PUB); store._cache.update(stamp=None, value=None)  # no main folder at all, a version kept: still checked
    other = copy.deepcopy(store.setup_record()["spec"]); other["school"]["start_time"] = "08:00"
    raises(TT.Refused, lambda: publish_main(spec=other), "Orientation week (Mon 4 – Fri 8 Jan 2027) was made with other period times. Take it off first, or publish it again with these periods.")
    assert not os.path.exists(store.PUB) and not os.path.exists(store.PUB + ".new")

@t
def an_ended_version_never_blocks_the_main():
    pub = fresh(); other = copy.deepcopy(store.setup_record()["spec"]); other["school"]["start_time"] = "08:00"
    vid = publish_week()
    b = publish_main(spec=other, today=date(2027, 1, 11))                 # the version has ended: other times are fine
    assert b["model"]["times"] != pub["model"]["times"] and b.version(vid)["last"] == "2027-01-08"
    b = publish_main(today=date(2027, 1, 11))                             # and back to the first times: no dead end
    assert b["model"]["times"] == pub["model"]["times"]
    before = tree(store.PUB)
    assert not_dated(lambda: publish_main(spec=other, today=None))        # versions kept and no date: a plain ValueError
    assert not_dated(lambda: publish_main(today=None))
    assert tree(store.PUB) == before and not os.path.exists(store.PUB + ".new")
    raises(TT.Refused, lambda: store.take_off("Orientation week", "2027-01-11"), "Orientation week has ended, so there is nothing to take off.")

# --------------------------------------------------------------------------------------------------------- Task 4
CLEAN = [r for r in ROWS if r["id"] != 4]             # GX (id 4) meets Band A with T2 and R2: two critical mistakes on step 8
CLEAN_WEEK = [r for r in ROWS_WEEK if r["id"] != 4]
TWO_WEEK = [f"{w} {d}" for w in ("Odd", "Even") for d in ("Mon", "Tue", "Wed", "Thu", "Fri")]
GAP = "Mon 15 – Fri 19 Mar 2027 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days."

def upload(rows):
    """the rows become the draft on step 8, through the route; it has no critical mistake"""
    spec = store.setup_record()["spec"]
    r = c.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(spec)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx")), content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["critical"] == 0, (r.status_code, r.get_json().get("critical"))

def nothing_published():
    for f in (store.PUB, store.TEMP, versions.VDIR): shutil.rmtree(f, ignore_errors=True)
    store._cache.update(stamp=None, value=None)

def drafts(n=200):
    """the step 8 and 9 History entries, newest first"""
    return H.read(kinds=["draft"], limit=n)

def publishes(): return [e["text"] for e in drafts() if e["what"] == "publish"]

def kept(kind="published"): return [v for v in versions.listing(counts=False) if v["kind"] == kind]

def check(**q):
    r = c.get("/api/timetables/check", query_string=q); assert r.status_code == 200, r.get_data(as_text=True)[:300]
    return r.get_json()

NO_CHECK = dict(error="", replaces="", replaces_today="", moved="", gaps="", days="", periods="", stay="")

class synced:
    """A._relief_sync as a recorder: the timetables it was given"""
    def __enter__(self):
        self.real, self.got = A._relief_sync, []
        A._relief_sync = lambda pub, s=None: self.got.append(pub)
        return self.got
    def __exit__(self, *a): A._relief_sync = self.real

class published_as:
    """store.published gives pub (a two-week main timetable for the days sentence)"""
    def __init__(self, pub): self.pub = pub
    def __enter__(self): self.real = store.published; store.published = lambda: self.pub
    def __exit__(self, *a): store.published = self.real

@t
def publish_for_dates_round_trip():
    nothing_published(); upload(CLEAN); title = c.get("/api/draft").get_json()["timetable"]
    assert isinstance(title, str) and title                                  # the draft's timetable: the title the page shows
    with synced() as got:
        r = c.post("/api/draft/publish", json={}); j = r.get_json()
    assert r.status_code == 200 and j["published"] is True and j["published_as"] == dict(id=None, name="Main timetable", first=None, last=None), j
    assert j["timetable"] == title                                           # still the title, not what was published
    main = store.published(); assert len(got) == 1 and got[0]["meta"]["published_at"] == main["meta"]["published_at"] and main.versions == []
    upload(CLEAN_WEEK); n = len(drafts())
    with synced() as got:
        r = c.post("/api/draft/publish", json={"for": dict(name=" Orientation week ", first="2027-01-04", last="2027-01-08")}); j = r.get_json()
    assert r.status_code == 200 and j["published"] is True and j["critical"] == 0, j
    vid = j["published_as"]["id"]
    assert j["published_as"] == dict(id=vid, name="Orientation week", first="2027-01-04", last="2027-01-08") and temp_names() == [vid]
    assert j["timetable"] == c.get("/api/draft").get_json()["timetable"] == title
    b = store.published(); v = b.version(vid)
    assert len(got) == 1 and isinstance(got[0], store.Timetables) and got[0].version(vid) and got[0].main is main.main   # all of them; the main folder is not read again
    assert b.on("2027-01-04") is v["pub"] and "Orientation" in subjects(v["pub"]) and "Orientation" not in subjects(b.main)
    assert b.main["meta"]["published_at"] == main["meta"]["published_at"]
    lst = c.get("/api/timetables").get_json()
    assert [(x["name"], x["id"]) for x in lst["timetables"]] == [("Main timetable", None), ("Orientation week", vid)] and lst["calendar"] == ""
    assert (lst["timetables"][1]["first"], lst["timetables"][1]["last"]) == ("2027-01-04", "2027-01-08")
    pv = kept()
    assert [x["name"] for x in pv] == ["Orientation week, published Tue 15 Dec 2026", "Main timetable, published Tue 15 Dec 2026"], [x["name"] for x in pv]
    assert v["pub"]["meta"]["version"] == pv[0]["id"] and b.main["meta"]["version"] == pv[1]["id"] and lst["timetables"][1]["version"] == pv[0]["id"]
    assert v["pub"]["meta"]["renamed"] == [] and draft.model_in(versions.folder(pv[0]["id"]))[0]["lessons"] == draft.model_now()[0]["lessons"]
    who = [e["as"] for e in drafts() if e["what"] == "publish"][:2]
    assert who[0] and [x["by"] for x in pv] == who, ([x["by"] for x in pv], who)     # each saved version names who published it, the main's too
    e = drafts()[0]
    assert len(drafts()) == n + 1 and (e["what"], e["where"], e["text"]) == ("publish", "Step 9 · Publish", "Published Orientation week for Mon 4 – Fri 8 Jan 2027"), e
    assert publishes()[:2] == ["Published Orientation week for Mon 4 – Fri 8 Jan 2027", "Published the timetable"]
    before, n = tree(store.PUB), len(drafts())
    r = c.post("/api/draft/publish", json={"for": "not a timetable"})                          # never taken for the main timetable
    assert r.status_code == 409 and r.get_json() == {"error": "Give the timetable a name."} and tree(store.PUB) == before and len(drafts()) == n, r.get_json()
    r = c.post("/api/draft/publish", json={"for": None}); assert r.status_code == 200 and r.get_json()["published_as"]["id"] is None   # null: the main

@t
def publish_refusals_are_409():
    nothing_published(); upload(CLEAN_WEEK); n, vs = len(drafts()), len(versions._all())
    with synced() as got:
        r = c.post("/api/draft/publish", json={"for": WEEK})
    assert r.status_code == 409 and r.get_json() == {"error": "Publish the main timetable first."}, (r.status_code, r.get_json())
    assert not os.path.exists(store.PUB) and temp_names() == [] and len(drafts()) == n and len(versions._all()) == vs and got == []
    fresh(); publish_week(); upload(CLEAN_WEEK)
    main, week, n, vs = tree(store.PUB), tree(store.TEMP), len(drafts()), len(versions._all())
    for body, said in ((dict(name="Sports day", first="2027-01-08", last="2027-01-12"), "These dates overlap Orientation week (Mon 4 – Fri 8 Jan 2027)."),
                       (dict(name="Sports day", first="soon", last="2027-01-12"), "Pick a first and a last date."),
                       (dict(name="", first="2027-01-11", last="2027-01-12"), "Give the timetable a name."),
                       (dict(name="Sports day", first="2026-12-01", last="2026-12-04"), "The last date is before today.")):
        with synced() as got:
            r = c.post("/api/draft/publish", json={"for": body})
        assert r.status_code == 409 and r.get_json() == {"error": said}, (body, r.status_code, r.get_json())
        assert tree(store.PUB) == main and tree(store.TEMP) == week and len(drafts()) == n and len(versions._all()) == vs and got == []

@t
def check_says_before_publishing():
    nothing_published()
    assert check(name="Orientation week", first=WEEK["first"], last=WEEK["last"]) == dict(NO_CHECK, error="Publish the main timetable first.")
    assert check() == NO_CHECK
    fresh(); publish_week(); upload(CLEAN_WEEK)
    assert check(name="orientation week", first=WEEK["first"], last=WEEK["last"]) == dict(NO_CHECK, replaces="This replaces Orientation week (Mon 4 – Fri 8 Jan 2027).")
    assert check(name="Sports week", first="2027-03-08", last="2027-03-19") == dict(NO_CHECK, gaps=GAP)
    assert check(name="Sports week", first="2026-12-14", last="2026-12-18") == dict(NO_CHECK, moved="Days before today keep the timetable they had.",
        gaps="Tue 15 – Fri 18 Dec 2026 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days.")
    assert check(name="", first=WEEK["first"], last=WEEK["last"]) == dict(NO_CHECK, error="Give the timetable a name.")
    assert check(name="Sports week", first="2027-01-08", last="soon") == dict(NO_CHECK, error="Pick a first and a last date.")
    assert check(name="Sports week", first="2027-01-08", last="2027-01-11") == dict(NO_CHECK, error="These dates overlap Orientation week (Mon 4 – Fri 8 Jan 2027).")
    assert check() == dict(NO_CHECK, stay="These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027).")
    publish_week(name="Sports day", first="2027-01-11", last="2027-01-11")
    assert check()["stay"] == "These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027), Sports day (Mon 11 Jan 2027)."
    b = store.published()                                                   # a two-week main timetable: the days its dates use
    two = store.Timetables(dict(b.main, model=dict(b.main["model"], days=TWO_WEEK)), b.versions)
    with published_as(two):
        got = check(name="Exam week", first="2027-01-14", last="2027-01-19")
    assert got["days"] == "Thu 14 – Tue 19 Jan 2027 use these timetable days: Even Thu, Even Fri, Odd Mon, Odd Tue.", got
    assert got["periods"] == store.VERSION_PERIODS and got["error"] == "" and got["gaps"] == ""   # the draft has the one-week days
    other = copy.deepcopy(store.setup_record()["spec"]); other["school"]["start_time"] = "08:00"   # the setup's period times change
    assert c.put("/api/setup", json=other).status_code == 200
    try:
        MAIN = "Orientation week (Mon 4 – Fri 8 Jan 2027) was made with other period times. Take it off first, or publish it again with these periods."
        assert check() == dict(NO_CHECK, periods=MAIN, stay="These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027), Sports day (Mon 11 Jan 2027).")
        assert check(name="Exam week", first="2027-01-18", last="2027-01-19")["periods"] == store.VERSION_PERIODS
        before, n = tree(store.PUB), len(drafts())
        r = c.post("/api/draft/publish", json={}); assert r.status_code == 409 and r.get_json() == {"error": MAIN}, (r.status_code, r.get_json())
        assert tree(store.PUB) == before and len(drafts()) == n
    finally:
        spec = copy.deepcopy(other); spec["school"]["start_time"] = SPEC["school"]["start_time"]
        assert c.put("/api/setup", json=spec).status_code == 200

@t
def take_off_route():
    fresh(); publish_week(); n = len(drafts())
    with synced() as got:
        r = c.post("/api/timetables/take-off", json={"name": "orientation week"})
    assert r.status_code == 200 and r.get_json() == {"done": "Orientation week will be taken off. Its dates use the main timetable."}, r.get_json()
    assert [x["name"] for x in c.get("/api/timetables").get_json()["timetables"]] == ["Main timetable"] and temp_names() == []
    assert len(got) == 1 and got[0] is store.published() and got[0].versions == [] and len(drafts()) == n + 1
    e = drafts()[0]; assert (e["what"], e["where"], e["text"]) == ("take-off", "Step 9 · Publish", "Orientation week: taken off"), e
    with synced() as got:
        r = c.post("/api/timetables/take-off", json={"name": "Orientation week"})
        assert r.status_code == 409 and r.get_json() == {"error": "Orientation week has ended, so there is nothing to take off."}, r.get_json()
        r = c.post("/api/timetables/take-off", json={})
        assert r.status_code == 400 and r.get_json() == {"error": "Give the timetable a name."}
    assert got == [] and len(drafts()) == n + 1
    vid = publish_week()                                                    # during its dates: it ends yesterday
    RLS.today = lambda: date(2027, 1, 6)
    try: r = c.post("/api/timetables/take-off", json={"name": "Orientation week"})
    finally: RLS.today = lambda: TODAY
    assert r.get_json() == {"done": "From today the main timetable is in use. Days before today keep Orientation week."}
    assert store.published().version(vid)["last"] == "2027-01-05"

@t
def published_versions_are_trimmed_but_never_a_named_one():
    assert "published" in versions.KINDS
    nothing_published(); upload(CLEAN)
    p = versions.keep("published", "Tester", name="Main timetable, published Tue 15 Dec 2026", always=True)
    q = versions.keep("published", "Tester", name="again", always=True)
    assert p and q and p["id"] != q["id"] and versions.keep("upload", "Tester") is None   # always=True: kept though the draft is the same one
    meta = os.path.join(draft.DIR, "meta.json")
    for i in range(12):                                                     # twelve other drafts kept by an upload: a pool of their own
        store.write_json(meta, dict(store.read_json(meta), upload_id=secrets.token_hex(8)))
        assert versions.keep("upload", "Tester")
    kinds = [v["kind"] for v in versions._all()]
    assert kinds.count("upload") == versions.AUTO_KEEP and kinds.count("published") == 2 and {p["id"], q["id"]} <= {v["id"] for v in versions._all()}, kinds
    nothing_published(); upload(CLEAN); today = TODAY.isoformat()
    draft.publish(by="Tester", today=today); first = store.published()["meta"]["version"]
    vid = draft.publish(temp=WEEK, by="Tester", today=today)["published_as"]["id"]
    week = store.published().version(vid)["pub"]["meta"]["version"]
    for i in range(12): draft.publish(by="Tester", today=today)             # twelve main publishes
    ids, main = [v["id"] for v in kept()], store.published()["meta"]["version"]
    assert store.version_ids() == {main, week} and main == ids[0] and week in ids and first not in ids, (len(ids), first in ids)
    assert len(ids) == versions.AUTO_KEEP + 1, len(ids)                     # the newest ten, and the one the version names
    for i in range(versions.AUTO_KEEP + 1): versions.keep("published", "Tester", name=f"later {i}", always=True)
    ids = [v["id"] for v in kept()]
    assert main in ids and week in ids and len(ids) == versions.AUTO_KEEP + 2, len(ids)   # the main's is no longer among the newest: kept as named
    store.take_off("Orientation week", "2027-01-06")                        # ended, kept on disk: still named
    assert week in store.version_ids() and versions.keep("published", "Tester", name="one more", always=True) and week in [v["id"] for v in kept()]

@t
def check_and_publish_agree_on_periods():
    fresh(); publish_week(); upload(CLEAN)
    other = copy.deepcopy(store.setup_record()["spec"]); other["school"]["start_time"] = "08:00"   # the draft's period times change
    assert c.put("/api/setup", json=other).status_code == 200
    MAIN = "Orientation week (Mon 4 – Fri 8 Jan 2027) was made with other period times. Take it off first, or publish it again with these periods."
    try:
        assert check()["periods"] == MAIN                                    # the version has not ended: both refuse
        r = c.post("/api/draft/publish", json={}); assert r.status_code == 409 and r.get_json() == {"error": MAIN}, r.get_json()
        RLS.today = lambda: date(2027, 1, 11)                                # it has ended (other times): neither refuses
        try:
            assert check() == NO_CHECK
            r = c.post("/api/draft/publish", json={}); assert r.status_code == 200 and r.get_json()["published_as"]["id"] is None, r.get_json()
            assert store.published()["model"]["school"]["start_time"] == "08:00"
        finally: RLS.today = lambda: TODAY
    finally:
        spec = copy.deepcopy(other); spec["school"]["start_time"] = SPEC["school"]["start_time"]
        assert c.put("/api/setup", json=spec).status_code == 200

# --------------------------------------------------------------------------------------------------------- Task 7
import json, re, time, urllib.parse  # noqa: E402
from ttgen import export as E  # noqa: E402

NOT_PUB = "That timetable is not published."
OLD_APP = dict(mode="committee", tabs=None, pdf=True, logout="/logout", files=[["Excel (all)", "/files/excel"], ["PDFs (zip)", "/files/zip"]], dates=True, exams=True,
               published_at=None, placeholder=None, home="/", homeLabel="Committee page", topbar=dict(area="timetable", page=""))   # the committee's page data before Task 7
ME_APP = dict(mode="personal", tabs=[], pdf=True, logout="/logout", exams=True, topbar=dict(area="timetable", page=""))         # a student's own page's, the same
EVENT = dict(id="ev7", kind="event", name="Sports morning", status="approved", start="2027-01-04", end="2027-01-04", levels=[LEVEL], classes=[], going=[], venues=[])

def student(sid="S001"):
    """a client signed in with a student's personal code"""
    k = A.app.test_client()
    with k.session_transaction() as s: s.update(role="personal", sid=sid)
    return k

def data_of(text):
    """the page's data (DATA) from a published page"""
    return json.loads(re.search(r"const DATA = (.*?);</script>", text, re.S).group(1))

def subjects_of(text):
    return sorted({r[7] for r in data_of(text)["lessons"]})

def q(s): return urllib.parse.quote(s or "", safe="")

class today_is:
    """relief.lessons.today gives d (TODAY again after)"""
    def __init__(self, d): self.d = d
    def __enter__(self): RLS.today = lambda: self.d
    def __exit__(self, *a): RLS.today = lambda: TODAY

class events:
    """the main site's exams and events are scheds"""
    def __init__(self, *scheds): self.scheds = list(scheds)
    def __enter__(self): self.real = A.exams_schedules.on_site; A.exams_schedules.on_site = lambda: copy.deepcopy(self.scheds)
    def __exit__(self, *a): A.exams_schedules.on_site = self.real

def site(k, stamp):
    """what the main site gives with no ?t=, each page made afresh: the committee's page, a student's own page, two dates
    (in the week and after it) and today"""
    store.published()["views"].clear()
    return [c.get("/timetable").data, k.get("/me").data, c.get("/api/day?date=2027-01-04&published_at=" + q(stamp)).data,
            c.get("/api/day?date=2027-01-11").data, c.get("/api/today").data]

def disk(folder, name):
    with open(os.path.join(folder, name), "rb") as f: return f.read()

@t
def no_version_no_change():
    k = student()
    for ended in (False, True):                                             # no timetable for some dates; one that has ended
        book = fresh()
        if ended: vid = publish_week(); book = store.published(); assert len(book.versions) == 1
        with today_is(date(2027, 1, 11) if ended else TODAY):
            main = book.main; stamp = main["meta"]["published_at"]
            got = site(k, stamp)
            assert got[0] == E.render_html(main["model"], "full", app=dict(OLD_APP, published_at=stamp)).encode(), ended   # the page as before, byte for byte
            assert got[1] == E.render_html(main["model"], "personal", student_id="S001", app=ME_APP).encode(), ended
            with published_as(main): plain = site(k, stamp)                  # the plain main dict, as before Task 3
            assert b'class="banner ttlines"' not in got[0] + got[1] and "t" not in data_of(got[0].decode())["app"]
            if not ended:
                assert got == plain
                j = json.loads(got[2]); assert j["day"] == "Mon" and j["published_at"] == stamp and "other" not in j, j
            else:                                                            # a date of the ended week goes to what ran that day
                assert got[:2] + got[3:] == plain[:2] + plain[3:]
                assert json.loads(got[2]) == {"other": {"id": vid, "name": "Orientation week"}, "href": f"/timetable?t={vid}&on=2027-01-04"}, got[2]
    store.published()["views"].clear()

@t
def today_is_inside_the_week():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    with today_is(date(2027, 1, 5)):
        text = c.get("/timetable").get_data(as_text=True); d = data_of(text)
        assert "Orientation" in subjects_of(text) and d["app"]["published_at"] == week["meta"]["published_at"]
        assert d["app"]["t"] == vid and d["app"]["files"] == [["Excel (all)", f"/files/excel?t={vid}"], ["PDFs (zip)", f"/files/zip?t={vid}"]], d["app"]   # its own t
        lines = '<div class="banner ttlines"><div>Main timetable back on Mon 11 Jan · <a href="/timetable?t=main">See it</a></div></div>'
        assert lines in text and text.index('id="topbar"') < text.index(lines) < text.index('<header class="top">'), text[:600]
        assert set(week["views"]) == {("view", "committee", "/", "t", vid)} and book.main["views"] == {}   # kept in its own dict
        text = c.get("/timetable?t=main").get_data(as_text=True); d = data_of(text)
        assert "Orientation" not in subjects_of(text) and d["app"]["t"] == "main" and d["app"]["published_at"] == book.main["meta"]["published_at"]
        assert d["app"]["files"] == [["Excel (all)", "/files/excel?t=main"], ["PDFs (zip)", "/files/zip?t=main"]], d["app"]["files"]
        assert ('<div class="banner ttlines"><div>You are looking at the main timetable. · <a href="/timetable">Back to today\'s timetable</a></div>'
                f'<div>Orientation week timetable · Mon 4 – Fri 8 Jan · <a href="/timetable?t={vid}">See it</a></div></div>') in text, text[:700]
        text = c.get(f"/timetable?t={vid}").get_data(as_text=True)          # asked for by its id: today's, so no "You are looking at"
        assert "Orientation" in subjects_of(text) and data_of(text)["app"]["t"] == vid and lines in text
        text = student().get("/me").get_data(as_text=True)                  # a student's own page
        assert "Orientation" in subjects_of(text) and data_of(text)["app"]["t"] == vid and 'Main timetable back on Mon 11 Jan · <a href="/me?t=main">See it</a>' in text
        text = student().get("/me?t=main").get_data(as_text=True)
        assert "Orientation" not in subjects_of(text) and data_of(text)["app"]["t"] == "main" and '<a href="/me">Back to today\'s timetable</a>' in text
        assert c.get("/api/today").get_json()["day"] == "Tue"

@t
def ahead_line_and_see_it():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    text = c.get("/timetable").get_data(as_text=True); d = data_of(text)
    assert "Orientation" not in subjects_of(text) and d["app"]["t"] == "main", d["app"]   # a version is live: the page carries its own t
    assert d["app"]["files"] == [["Excel (all)", "/files/excel?t=main"], ["PDFs (zip)", "/files/zip?t=main"]]
    assert f'<div class="banner ttlines"><div>Orientation week timetable · Mon 4 – Fri 8 Jan · <a href="/timetable?t={vid}">See it</a></div></div>' in text
    text = c.get(f"/timetable?t={vid}").get_data(as_text=True); d = data_of(text)
    assert "Orientation" in subjects_of(text) and d["app"]["t"] == vid and d["app"]["published_at"] == week["meta"]["published_at"]
    assert d["app"]["files"] == [["Excel (all)", f"/files/excel?t={vid}"], ["PDFs (zip)", f"/files/zip?t={vid}"]]
    assert '<div class="banner ttlines"><div>You are looking at Orientation week (Mon 4 – Fri 8 Jan). · <a href="/timetable">Back to today\'s timetable</a></div></div>' in text, text[:700]
    assert set(week["views"]) == {("view", "committee", "/", "t", vid)} and set(book.main["views"]) == {("view", "committee", "/", "t", "main")}
    text = student().get(f"/me?t={vid}").get_data(as_text=True)
    assert "Orientation" in subjects_of(text) and '<a href="/me">Back to today\'s timetable</a>' in text
    fresh(); publish_week(name="Camp <b>&</b>")                               # a name is written as text
    text = c.get("/timetable").get_data(as_text=True)
    assert "Camp &lt;b&gt;&amp;&lt;/b&gt; timetable · Mon 4 – Fri 8 Jan · " in text and "<b>&</b>" not in text

@t
def day_box_switches():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    ms, ws = book.main["meta"]["published_at"], week["meta"]["published_at"]
    r = c.get(f"/api/day?date=2027-01-04&published_at={q(ms)}&t=main")     # the main page: a date of the week is the week's page
    assert r.status_code == 200 and r.get_json() == {"other": {"id": vid, "name": "Orientation week"}, "href": f"/timetable?t={vid}&on=2027-01-04"}, r.get_json()
    assert c.get(f"/api/day?date=2027-01-04&published_at={q(ms)}&t=").get_json() == r.get_json()   # no t: today's, the main one
    r = c.get("/api/day?date=2027-01-04&published_at=stale&t=main")        # an older publish of the page's own timetable: as before
    assert r.status_code == 409 and r.get_json() == {"error": A.REPUBLISHED, "published_at": ms}, r.get_json()
    j = c.get(f"/api/day?date=2027-01-11&published_at={q(ms)}&t=main").get_json()
    assert j["day"] == "Mon" and j["published_at"] == ms and "other" not in j, j
    r = c.get(f"/api/day?date=2027-01-11&published_at={q(ws)}&t={vid}")    # the week's page: a date after it is the main page
    assert r.get_json() == {"other": {"id": "main", "name": "Main timetable"}, "href": "/timetable?t=main&on=2027-01-11"}, r.get_json()
    r = c.get(f"/api/day?date=2027-01-04&published_at=stale&t={vid}")
    assert r.status_code == 409 and r.get_json() == {"error": A.REPUBLISHED, "published_at": ws}, r.get_json()
    with events(EVENT):                                                    # an event stops the level's lessons on 4 Jan: the rows are the week's
        j = c.get(f"/api/day?date=2027-01-04&published_at={q(ws)}&t={vid}").get_json()
        assert j["day"] == "Mon" and j["published_at"] == ws and j["exams"]["stopped"], j
        assert [week["model"]["lessons"][i]["subject"] for i in j["exams"]["stopped"]] == ["Orientation"], j["exams"]["stopped"]
    with today_is(date(2027, 1, 5)):                                       # a tab of the main page left open into the week keeps the main one
        r = c.get(f"/api/day?date=2027-01-11&published_at={q(ms)}&t=main"); assert r.status_code == 200 and r.get_json()["published_at"] == ms, r.get_json()
        assert c.get("/api/day?date=2027-01-11").get_json()["other"] == {"id": "main", "name": "Main timetable"}   # no t: today's, the week

@t
def a_past_date_of_an_ended_week_shows_what_ran():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    ms, ws = book.main["meta"]["published_at"], week["meta"]["published_at"]
    with today_is(date(2027, 1, 11)), events(EVENT):                       # the week has ended
        r = c.get(f"/api/day?date=2027-01-04&published_at={q(ms)}")        # the main page: 4 Jan is the ended week's
        assert r.get_json() == {"other": {"id": vid, "name": "Orientation week"}, "href": f"/timetable?t={vid}&on=2027-01-04"}, r.get_json()
        text = c.get(f"/timetable?t={vid}&on=2027-01-04").get_data(as_text=True); d = data_of(text)   # its page: what ran, never listed
        assert "Orientation" in subjects_of(text) and d["app"]["t"] == vid and d["app"]["published_at"] == ws
        assert '<div class="banner ttlines"><div>You are looking at Orientation week (Mon 4 – Fri 8 Jan). · <a href="/timetable">Back to today\'s timetable</a></div></div>' in text, text[:700]
        j = c.get(f"/api/day?date=2027-01-04&published_at={q(ws)}&t={vid}").get_json()   # and the date on it: its own lessons
        assert j["published_at"] == ws and [week["model"]["lessons"][i]["subject"] for i in j["exams"]["stopped"]] == ["Orientation"], j
        assert c.get(f"/api/day?date=2027-01-11&published_at={q(ws)}&t={vid}").get_json()["other"]["id"] == "main"
        assert c.get(f"/files/db?t={vid}").data == disk(store.folder_of(vid), week["meta"]["files"]["db"])
        assert "Orientation" in subjects_of(student().get(f"/me?t={vid}").get_data(as_text=True))
        text = c.get("/timetable").get_data(as_text=True)                  # today's page names no ended one and carries no t
        assert 'class="banner ttlines"' not in text and "t" not in data_of(text)["app"] and "Orientation" not in subjects_of(text)
        vid2 = publish_week(name="Camp", first="2027-01-18", last="2027-01-22", today=date(2027, 1, 11))   # a page of another (live) one
        j = c.get(f"/api/day?date=2027-01-05&published_at={q(store.published().version(vid2)['pub']['meta']['published_at'])}&t={vid2}").get_json()
        assert j == {"other": {"id": vid, "name": "Orientation week"}, "href": f"/timetable?t={vid}&on=2027-01-05"}, j
        text = c.get(f"/timetable?t={vid}").get_data(as_text=True)          # the live one is listed, the ended one shown is not
        assert ('<div class="banner ttlines"><div>You are looking at Orientation week (Mon 4 – Fri 8 Jan). · <a href="/timetable">Back to today\'s timetable</a></div>'
                f'<div>Camp timetable · Mon 18 – Fri 22 Jan · <a href="/timetable?t={vid2}">See it</a></div></div>') in text, text[:800]

@t
def files_and_pdfs_follow_t():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    wf, mf = week["meta"]["files"], book.main["meta"]["files"]
    r = c.get(f"/files/db?t={vid}"); assert r.status_code == 200 and r.data == disk(store.folder_of(vid), wf["db"])
    assert r.headers["Content-Disposition"] == f'attachment; filename="Orientation week - {wf["db"]}"', r.headers["Content-Disposition"]   # named after the timetable
    r = c.get("/files/db"); assert r.status_code == 200 and r.data == disk(store.PUB, mf["db"]) != disk(store.folder_of(vid), wf["db"])
    assert r.headers["Content-Disposition"] == f'attachment; filename="{mf["db"]}"', r.headers["Content-Disposition"]          # the main one's as before
    assert c.get("/files/db?t=main").headers["Content-Disposition"] == r.headers["Content-Disposition"]
    r = c.get(f"/files/book/classes?t={vid}"); assert r.status_code == 200 and r.data == disk(store.folder_of(vid), wf["books"]["classes"])
    assert r.headers["Content-Disposition"] == f'attachment; filename="Orientation week - {os.path.basename(wf["books"]["classes"])}"', r.headers["Content-Disposition"]
    with today_is(date(2027, 1, 5)):                                       # with no t: the one in use today
        assert c.get("/files/db").data == disk(store.folder_of(vid), wf["db"])
    seen, real = [], E.pdf_bytes
    E.pdf_bytes = lambda m, v: seen.append(m) or b"%PDF-"
    try:
        k = student()
        for u, kk in ((f"/pdf/me?t={vid}", k), ("/pdf/me", k), (f"/pdf/classes/{CA}?t={vid}", c), (f"/pdf/custom?cls={CA}&groups=&t={vid}", c), (f"/pdf/classes/{CA}?t=main", c)):
            r = kk.get(u); assert r.status_code == 200 and r.data == b"%PDF-", (u, r.status_code)
    finally: E.pdf_bytes = real
    assert [m is week["model"] for m in seen] == [True, False, True, True, False] and seen[1] is book.main["model"] and seen[4] is book.main["model"]
    r = student().get(f"/pdf/me?t={vid}"); assert r.status_code == 200 and r.data.startswith(b"%PDF")

@t
def a_teachers_own_page_follows_t():
    fresh(); vid = publish_week(); book = store.published(); week = book.version(vid)["pub"]
    from accounts import people as PP, passwords as PW
    PP.update(lambda d: (d["people"].setdefault(T1, {}).update(pw=PW.hash_pw("made-up-pw-7")), d["ways"].update(staff_off=time.time())))
    k = A.app.test_client()
    with k.session_transaction() as s: s.update(who=T1, via="password", n=0, exp=time.time() + 3600)
    cells, real = [], (E.staff_cells, E.staff_lines)
    try:
        with today_is(date(2027, 1, 5)):
            for u, own, held, other in (("/timetable", vid, week, book.main), ("/timetable?t=main", "main", book.main, week)):
                text = k.get(u).get_data(as_text=True); d = data_of(text)
                assert d["app"]["mode"] == "staff" and d["app"]["me"] == T1 and d["app"]["t"] == own, (u, d["app"])   # their own name, on that timetable
                assert d["app"]["files"] == [["Class PDFs", f"/files/book/classes?t={own}"]] and ("Orientation" in subjects_of(text)) == (held is week), u
                key = ("view", "staff", "/home", True, "t", own)
                assert key in held["views"] and key not in other["views"] and '"me":' + json.dumps(T1) not in held["views"][key] and A._ME in held["views"][key], (u, list(held["views"]))   # kept with no one's name
            E.staff_cells = lambda m, me: cells.append((m, me)) or []
            E.staff_lines = lambda m, me: []
            for u in ("/api/timetable/my-periods", f"/api/timetable/my-periods?t={vid}", "/api/timetable/my-periods?t=main"):
                assert k.get(u).get_json() == {"staff": [], "lines": []}, u
            assert [(m is week["model"], me) for m, me in cells] == [(True, T1), (True, T1), (False, T1)] and cells[2][0] is book.main["model"], cells
            real_pdf = E.pdf_bytes; E.pdf_bytes = lambda m, v: b"%PDF-"
            try:
                assert k.get(f"/pdf/teachers/{T1}?t={vid}").status_code == 200 and k.get(f"/pdf/teachers/{T2}?t={vid}").status_code == 403   # their own only
            finally: E.pdf_bytes = real_pdf
    finally:
        E.staff_cells, E.staff_lines = real
        PP.update(lambda d: (d["people"].get(T1, {}).update(pw=None), d["ways"].update(staff_off=None)))
        store.published()["views"].clear(); week["views"].clear()

@t
def unknown_is_404_ended_is_shown():
    fresh(); vid = publish_week(); k = student()
    def refused(bad):
        for u, kk in ((f"/api/day?date=2027-01-04&t={bad}", c), (f"/files/db?t={bad}", c), (f"/pdf/classes/{CA}?t={bad}", c), (f"/pdf/me?t={bad}", k),
                      (f"/pdf/custom?cls={CA}&groups=&t={bad}", c), (f"/api/today?t={bad}", c), (f"/api/timetable/my-periods?t={bad}", c)):
            r = kk.get(u); assert r.status_code == 404 and r.get_json() == {"error": NOT_PUB}, (u, r.status_code, r.data[:200])
        for u, kk, back in ((f"/timetable?t={bad}", c, "/timetable"), (f"/me?t={bad}", k, "/me")):
            r = kk.get(u); text = r.get_data(as_text=True)
            assert r.status_code == 404 and f"<h1>{NOT_PUB}</h1>" in text and f"<a href='{back}'>" in text, (u, r.status_code)
    for bad in ("ffffffffffff", "..%2Fx", "MAIN", "0" * 13):
        refused(bad)
    assert c.get(f"/timetable?t={vid}").status_code == 200 and c.get("/timetable?t=main").status_code == 200
    with today_is(date(2027, 1, 11)):                                      # it has ended: still shown when asked for, never 404
        for u, kk in ((f"/timetable?t={vid}", c), (f"/me?t={vid}", k), (f"/files/db?t={vid}", c), (f"/pdf/classes/{CA}?t={vid}", c), (f"/api/today?t={vid}", c)):
            assert kk.get(u).status_code == 200, u
        refused("ffffffffffff")
    assert k.get("/me").status_code == 200                                 # the student is still signed in

# --------------------------------------------------------------------------------------------------------- Task 8
import students, time  # noqa: E402
from accounts import people as AP  # noqa: E402
from exams import fake as F  # noqa: E402

students.FILES_WAIT = 3600   # no test here starts a remake by accident: files_now and _files_run make them when asked
NEW = "Mr Ivan Lim"          # T2's new name on step 4

def save(*ops):
    """a save as the app makes it (students follow at once)"""
    r = c.post("/api/setup/changes", json=dict(client="t8", since=store.setup_record()["v"], ops=list(ops)))
    assert r.status_code == 200, r.get_data(as_text=True)[:300]
    return r.get_json()

def row_of(sid):
    return next(r["_id"] for r in store.setup_record()["spec"]["students"] if str(r.get("id")) == sid)

def on(pub, sid):
    return next((s for s in pub["model"]["students"] if s["id"] == sid), None)

def student_lines():
    return len(H.read(kinds=[students.KIND], limit=10 ** 6))

def every_text(x):
    """the whole model as text, its keys too (json.dumps refuses the tuple keys of model["planned"])"""
    def keyed(v):
        if isinstance(v, dict): return {str(k): keyed(w) for k, w in v.items()}
        if isinstance(v, (list, tuple, set)): return [keyed(w) for w in v]
        return v
    return json.dumps(keyed(x), default=str)

def renamed_spec(spec):
    """the setup with T2 renamed NEW on step 4, as the page saves it: the row keeps the earlier name, the lessons follow"""
    spec = copy.deepcopy(spec)
    for x in spec["teachers"]:
        if x["name"] == T2: x["name"] = NEW; x["earlier_names"] = [T2]
    for x in spec["lessons"]: x["teachers"] = [NEW if n == T2 else n for n in x.get("teachers") or []]
    return spec

@t
def student_follows_onto_a_week_without_their_group():
    fresh(); set_students(PEOPLE); vid = publish_week()
    assert "GB1" not in {L["group"] for L in store.published().version(vid)["pub"]["model"]["lessons"]}   # no GB1 lessons that week
    n = student_lines()
    o = save(["merge", "students", row_of("S003"), "groups", ["GB1"], []])["students"]["outcome"]
    b = store.published()
    assert on(b.main, "S003")["groups"] == ["GB1"] and on(b.version(vid)["pub"], "S003")["groups"] == ["GB1"]
    assert o["updated"] == ["S003"] and o["text"] == "Published timetable updated for Chen Li (S003)." and student_lines() == n + 1
    assert b.version(vid)["pub"]["meta"]["files_behind"] is True and b.version(vid)["pub"]["meta"]["temp"] == WEEK
    o = save(["merge", "students", row_of("S003"), "groups", ["GZ"], []])["students"]["outcome"]   # a group neither timetable has
    b = store.published()
    assert o["left"] == [dict(id="S003", name="Chen Li", why="group GZ is not on the published timetable")], o
    assert o["text"] == "Published timetable not changed for Chen Li (S003): group GZ is not on the published timetable."
    assert on(b.main, "S003")["groups"] == ["GB1"] and on(b.version(vid)["pub"], "S003")["groups"] == ["GB1", "GZ"]   # only the main refuses
    assert student_lines() == n + 2                                                   # one line a save, as before
    set_students(PEOPLE)

@t
def student_change_reaches_live_not_ended():
    fresh(); set_students(PEOPLE); week = publish_week(); day = publish_week(name="Sports day", first="2027-01-12", last="2027-01-12")
    ended = tree(store.folder_of(week))
    with today_is(date(2027, 1, 11)):                                     # the week has ended, Sports day has not
        n = student_lines()
        save(["set", "students", row_of("S002"), "name", "Ben K"])
        b = store.published()
        assert on(b.main, "S002")["name"] == "Ben K" and on(b.version(day)["pub"], "S002")["name"] == "Ben K"
        assert on(b.version(week)["pub"], "S002")["name"] == "Ben Koh" and tree(store.folder_of(week)) == ended and student_lines() == n + 1
        set_students(PEOPLE[:2])                                          # S003 off the list, S002 back to Ben Koh: Update the published timetable
        r = c.post("/api/students/update", json=dict(expect=dict(change=1, add=0, remove=1)))
        assert r.status_code == 200 and r.get_json()["outcome"]["removed"] == ["S003"], r.get_json()
        b = store.published()
        assert on(b.main, "S003") is None and on(b.version(day)["pub"], "S003") is None and on(b.version(day)["pub"], "S002")["name"] == "Ben Koh"
        assert on(b.version(week)["pub"], "S003") and tree(store.folder_of(week)) == ended and student_lines() == n + 2
        assert b["meta"]["files_behind"] is True and b.version(day)["pub"]["meta"]["files_behind"] is True
        assert students._files["running"] and students._files["pending"]  # the save's files thread waits
        students.FILES_WAIT = 0                                           # and now makes every stale folder that has not ended again
        try:
            deadline = time.time() + 120
            while students._files["running"] and time.time() < deadline: time.sleep(0.2)
        finally: students.FILES_WAIT = 3600
        b = store.published()
        assert b["meta"]["files_behind"] is False and b.version(day)["pub"]["meta"]["files_behind"] is False and not students._files["running"]
        assert tree(store.folder_of(week)) == ended
        assert students.catch_up(vid=week) is None and tree(store.folder_of(week)) == ended   # ended: frozen
    set_students(PEOPLE)

@t
def catch_up_puts_a_late_save_on_that_timetable_only():
    fresh(); set_students(PEOPLE); vid = publish_week()
    m = copy.deepcopy(store.published().version(vid)["pub"]["model"]); m["students"] = [s for s in m["students"] if s["id"] != "S003"]
    with store._publishing: store.swap_model(m, vid=vid)                  # as if the publish read the list before S003 was saved
    main, n = tree(store.PUB), student_lines()
    got = students.catch_up(vid=vid)
    assert got["added"] == ["S003"] and on(store.published().version(vid)["pub"], "S003") == on(store.published().main, "S003")
    assert tree(store.PUB) == main and student_lines() == n                 # the main is not touched; the save's own line told it
    assert students.catch_up(vid=vid)["text"] == "" and students.catch_up(vid="0123456789ab") is None
    upload(CLEAN_WEEK); calls, real = [], students.catch_up                  # a publish for some dates catches up the one just published
    students.catch_up = lambda *a, **k: calls.append((a, k))
    try:
        with synced():
            r = c.post("/api/draft/publish", json={"for": dict(name="Sports day", first="2027-01-12", last="2027-01-12")})
    finally: students.catch_up = real
    assert r.status_code == 200 and calls == [((), dict(vid=r.get_json()["published_as"]["id"]))], (r.get_json(), calls)

@t
def rename_reaches_every_name():
    m = F.sample_pub()["model"]; before = json.dumps(m, default=str)
    r = store.rename_teachers(m, [dict(old="Mr Ivan Lee", new="Mr Ivan Lim")])
    s = json.dumps(r, default=str)
    assert "Mr Ivan Lee" not in s and "Mr Ivan Lim" in s and json.dumps(m, default=str) == before   # the model given is not changed
    assert "Mr Ivan Lim" in r["teacher_ix"] and "Mr Ivan Lee" not in r["teacher_ix"] and r["teacher_ix"]["Mr Ivan Lim"] is r["teachers"][-1]
    assert r["teachers"][-1] == dict(name="Mr Ivan Lim", short="Mr Ivan Lim", dept="English", allowance="", other="")
    assert [L["teachers"] for L in r["lessons"] if L["id"] == 9] == [["Mr Ivan Lim"]] and r["setup"]["rules"][0]["target"] == "Mr Ivan Lim"
    assert [x for x in r["lessons"] if x["id"] != 9] == [x for x in m["lessons"] if x["id"] != 9] and r["students"] == m["students"]
    pub = fresh(); m = pub["model"]; before = every_text(m)                 # a real published model
    assert T2 in before and any(T2 in p for p in m["checks"]["problems"])
    r = store.rename_teachers(m, [dict(old=T2, new=NEW)])
    assert T2 not in every_text(r) and NEW in r["teacher_ix"] and T2 not in r["teacher_ix"] and every_text(m) == before
    assert r["checks"]["problems"] == [p.replace(T2, NEW) for p in m["checks"]["problems"]] and r["checks"]["ok"] is False
    assert all(r["class_ix"][x["name"]] is x for x in r["classes"]) and all(r["teacher_ix"][x["name"]] is x for x in r["teachers"])
    assert every_text(store.rename_teachers(m, [])) == before                 # nothing to rename: an equal copy
    spec = copy.deepcopy(store.setup_record()["spec"])                         # a setup that names T2 in every other place
    spec["classes"][0]["parents"] = [T2]
    spec["rules"].append(dict(scope="Teacher", target=T2, rule="Not available", week="Both", day="All", strength="Must", **{"from": 0, "to": 1}))
    spec["staff_periods"] = [dict(name="Staff meeting", all=False, depts=[], teachers=[T1, T2], week="Both", days=["Wed"], times=["14:00", "15:00"], place="Hall")]
    sp, tp = _files(ROWS, spec); m = model_from_files(sp, tp, spec=spec); before = every_text(m)
    assert before.count(T2) > every_text(fresh()["model"]).count(T2)
    r = store.rename_teachers(m, [dict(old=T2, new=NEW)])
    assert T2 not in every_text(r) and every_text(m) == before
    assert r["classes"][0]["parents"] == [NEW] and r["setup"]["staff_periods"][0]["teachers"] == [T1, NEW]
    staff = [x for x in r["checked_setup"]["rules"] if "staff" in x]
    assert [(x["target"], x["_id"]) for x in staff] == [(T1, f"tp.0.{T1}.Wed"), (NEW, f"tp.0.{NEW}.Wed")], staff

@t
def rename_at_a_publish_reaches_the_other():
    fresh(); set_students(PEOPLE); spec0 = copy.deepcopy(store.setup_record()["spec"])
    week = publish_week(); day = publish_week(name="Sports day", first="2027-01-12", last="2027-01-12")
    b0 = store.published(); w0, ended = b0.version(day)["pub"], tree(store.folder_of(week))
    try:
        assert c.put("/api/setup", json=renamed_spec(spec0)).status_code == 200
        upload(CLEAN)                                                           # the file still names T2: the publish reads it as NEW
        with today_is(date(2027, 1, 11)), synced() as got:                     # the week has ended, Sports day has not
            r = c.post("/api/draft/publish", json={})
        assert r.status_code == 200 and "renamed" not in r.get_json(), r.get_json()   # T2 has no account or Telegram link: no lines
        b = store.published(); v = b.version(day)["pub"]
        assert T2 not in b.main["model"]["teacher_ix"] and T2 not in every_text(b.main["model"]["lessons"])   # (its setup row keeps T2 in earlier_names)
        assert T2 not in every_text(v["model"]) and NEW in v["model"]["teacher_ix"]
        assert [L["teachers"] for L in v["model"]["lessons"]] == [[NEW if n == T2 else n for n in L["teachers"]] for L in w0["model"]["lessons"]]
        assert v["meta"]["files_behind"] is True and v["meta"]["temp"] == w0["meta"]["temp"] and v["meta"]["published_at"] == w0["meta"]["published_at"]
        assert v["meta"]["problems"] == v["model"]["checks"]["problems"][:20] and any(NEW in p for p in v["meta"]["problems"])
        assert tree(store.folder_of(week)) == ended                            # ended: it keeps the old name
        assert len(got) == 1 and got[0].version(day)["pub"] is v                # relief syncs with the renamed timetables
        assert students.files_now(day) is True and store.published().version(day)["pub"]["meta"]["files_behind"] is False
        fresh(); week = publish_week(spec=spec0)                                # a publish for some dates renames the main one and the week
        main0 = store.published()["meta"]; upload(CLEAN_WEEK)
        with synced():
            r = c.post("/api/draft/publish", json={"for": dict(name="Sports day", first="2027-01-12", last="2027-01-12")})
        assert r.status_code == 200, r.get_json()
        b = store.published()
        assert T2 not in every_text(b.main["model"]) and T2 not in every_text(b.version(week)["pub"]["model"])
        assert b["meta"]["published_at"] == main0["published_at"] and b["meta"]["files_behind"] is True
    finally:
        assert c.put("/api/setup", json=spec0).status_code == 200

@t
def rename_pairs_read_every_timetable_not_ended():
    fresh(); set_students(PEOPLE); spec0 = copy.deepcopy(store.setup_record()["spec"]); week = publish_week()
    try:
        spec = renamed_spec(spec0); assert c.put("/api/setup", json=spec).status_code == 200
        publish_main(spec=spec)                                                 # store.publish alone: only the main is renamed
        assert T2 in every_text(store.published().version(week)["pub"]["model"]) and T2 not in A._pub_names(store.published())
        def acc(d): r = AP.record(d, T2); r["note"] = "made-up"; d["people"][T2] = r
        AP.update(acc)
        with A.app.test_request_context():
            assert [(p["old"], p["new"]) for p in A._rename_pairs()] == [(T2, NEW)]
            with today_is(date(2027, 1, 11)): assert A._rename_pairs() == []   # the week has ended: its names are not read
    finally:
        AP.update(lambda d: d["people"].pop(T2, None))
        assert c.put("/api/setup", json=spec0).status_code == 200

# --------------------------------------------------------------------------------------------------------- Task 9
def lesson_keys(model): return sorted((x["id"], x["d"], x["p"], x["n"], x["group"], x["subject"]) for x in model["lessons"])
def drop(i): return dict(kind="delete", id=i)

def start(kind="temporary", rows=CLEAN, **kw):
    """the main timetable of rows published, the same rows on step 8, and the draft made for a temporary timetable (or left as main)"""
    nothing_published(); publish_main(rows); upload(rows)
    if kind == "temporary": draft.set_purpose("temporary", "Orientation week", by="Test", **kw)
    return draft.info()

def missing(j): return [w for w in j["warnings"] if w["key"].startswith("dep:") and ":missing" in w["key"]]

@t
def purpose_travels_with_versions():
    start(); assert draft.info()["purpose"] == dict(kind="temporary", name="Orientation week")
    v = versions.save("Mine", "Test")
    upload(CLEAN); assert draft.info()["purpose"] == dict(kind="main")      # another draft: a fresh upload is a main draft
    versions.open_version(v["id"], "Test")
    assert draft.info()["purpose"] == dict(kind="temporary", name="Orientation week")
    draft.set_purpose("main", by="Test"); assert draft.info()["purpose"] == dict(kind="main")
    assert "purpose" not in store.read_json(draft._p("meta.json"))

@t
def from_main_starts_from_the_published():
    nothing_published(); publish_main(CLEAN); upload(CLEAN_WEEK)              # the draft is another timetable first
    j = draft.set_purpose("temporary", "Orientation week", by="Test", from_main=True)
    assert j["purpose"]["kind"] == "temporary" and j["kept"]                  # the draft before is kept
    assert draft.summary()["source"] == "Main timetable"
    m = draft.model_now()[0]
    assert lesson_keys(m) == lesson_keys(store.published()["model"]), "the lessons are the main timetable's"
    assert draft.info()["purpose"] == dict(kind="temporary", name="Orientation week")
    nothing_published()
    raises(ValueError, lambda: draft.set_purpose("temporary", "Orientation week", from_main=True), "Publish the main timetable first.")

@t
def purpose_names_are_checked_as_a_publish_checks_them():
    start("main")
    raises(ValueError, lambda: draft.set_purpose("temporary", "  "), TT.NO_NAME)
    raises(ValueError, lambda: draft.set_purpose("temporary", "x" * 61), "A name can be at most 60 characters.")
    raises(ValueError, lambda: draft.set_purpose("other", "x"))
    assert draft.info()["purpose"] == dict(kind="main")
    draft.set_purpose("temporary", "  Orientation week "); assert draft.info()["purpose"]["name"] == "Orientation week"

@t
def no_step5_change_from_a_temporary_draft():
    start(); v0 = store.setup_record()["v"]
    j = draft.fix(drop(1))
    w = missing(j); assert w, [x["key"] for x in j["warnings"]]
    assert all(x["ops"] is None and x["info"] is True for x in j["warnings"] if x["kind"] == "deployment")
    assert j["open"] == sum(1 for x in j["warnings"] if not x["decision"] and not x.get("info")) and j["critical"] == 0
    raises(ValueError, lambda: draft.decide(w[0]["key"], "step5", by={"as": "Test"}), "This draft is for a temporary timetable, so step 5 is not changed.")
    assert store.setup_record()["v"] == v0
    r = c.post("/api/draft/decide", json=dict(key=w[0]["key"], answer="step5"))
    assert r.status_code == 400 and r.get_json()["error"] == draft.STEP5_REFUSED and store.setup_record()["v"] == v0

@t
def deleting_on_a_temporary_draft_is_not_refused():
    start("main"); why = raises(ValueError, lambda: draft.fix(drop(1)))        # a main draft: the period count against step 3
    assert "step 3 plans" in why, why
    j = draft.set_purpose("temporary", "Orientation week", by="Test"); j = draft.fix(drop(1))
    assert len(j["fixes"]) == 1 and j["fixes"][0]["text"].startswith("Deleted ")
    c2 = c.post("/api/draft/fixes", json=dict(fixes=[drop(3)]))                # fix_many too
    assert c2.status_code == 200, c2.get_json()

@t
def a_week_with_lessons_dropped_publishes():
    start(); v0 = store.setup_record()["v"]; j = draft.fix(drop(1)); j = draft.fix(drop(3))
    assert j["critical"] == 0 and len(missing(j)) >= 1
    got = draft.publish(temp=dict(WEEK), by="Test", today=TODAY.isoformat())
    assert got["published"] and got["published_as"]["name"] == "Orientation week"
    b = store.published(); v = b.version(got["published_as"]["id"])
    assert {x["id"] for x in b.main["model"]["lessons"]} - {x["id"] for x in v["pub"]["model"]["lessons"]} >= {1, 3}
    assert store.setup_record()["v"] == v0                                               # step 5 is not changed by it

@t
def main_drafts_unchanged():
    start("main"); j = draft.info()
    assert j["purpose"] == dict(kind="main") and not any("info" in w for w in j["warnings"])
    assert j["open"] == sum(1 for w in j["warnings"] if not w["decision"])
    why = raises(ValueError, lambda: draft.fix(drop(1))); assert "step 3 plans" in why     # the period count is checked
    upload(CLEAN_WEEK); j = draft.info()                                                   # lessons step 5 has are not on the timetable
    dep = [x for x in j["warnings"] if x["kind"] == "deployment"]; w = [x for x in dep if x["ops"]]
    assert w and not any("info" in x for x in dep), [x["key"] for x in dep]                # some are offered for step 5, as before
    assert j["open"] == sum(1 for x in j["warnings"] if not x["decision"])
    v0 = store.setup_record()["v"]; k = w[0]["key"]
    j = draft.decide(k, "step5", by={"as": "Test"})                                                # and answered with "update step 5"
    assert store.setup_record()["v"] > v0
    c.put("/api/setup", json=SPEC)                                                         # put the setup back for the tests after

@t
def purpose_route():
    start("main")
    r = c.post("/api/draft/purpose", json=dict(kind="temporary", name="Orientation week", from_main=True)); assert r.status_code == 200, r.get_json()
    b = r.get_json(); assert b["purpose"] == dict(kind="temporary", name="Orientation week") and b["info"]["purpose"] == b["purpose"] and b["kept"]
    assert any(e["what"] == "purpose" and e["text"] == "The draft is for a temporary timetable: Orientation week" for e in drafts())
    r = c.post("/api/draft/purpose", json=dict(kind="temporary", name="")); assert r.status_code == 400 and r.get_json()["error"] == TT.NO_NAME
    r = c.post("/api/draft/purpose", json=dict(kind="main")); assert r.status_code == 200 and r.get_json()["purpose"] == dict(kind="main")

@t
def starting_a_timetable_for_some_dates_saves_the_draft_before():   # ruling 32: saved by name, never trimmed
    start("main"); before = lesson_keys(draft.model_now()[0])
    j = draft.set_purpose("temporary", "Orientation week", by="Test")                    # the draft as it is
    k = j["kept"]; assert k["kind"] == "saved" and k["name"] == "Step 8 before Orientation week" and k["by"] == "Test", k
    saved = [v for v in versions.listing(counts=False) if v["kind"] == "saved"]; assert [v["id"] for v in saved] == [k["id"]], saved
    upload(CLEAN_WEEK); w = lesson_keys(draft.model_now()[0]); assert w != before                          # another main draft, then from the main timetable
    r = c.post("/api/draft/purpose", json=dict(kind="temporary", name="Camp week", from_main=True)); assert r.status_code == 200, r.get_json()
    k2 = r.get_json()["kept"]; assert k2["kind"] == "saved" and k2["name"] == "Step 8 before Camp week", k2
    for i in range(versions.AUTO_KEEP + 2): versions.keep("open", "Test", always=True)                     # the trim of ten never drops them
    assert {k["id"], k2["id"]} <= {v["id"] for v in versions.listing(counts=False)}
    versions.open_version(k2["id"], "Test"); assert lesson_keys(draft.model_now()[0]) == w and draft.info()["purpose"] == dict(kind="main")   # it is the main draft before
    versions.open_version(k["id"], "Test"); assert lesson_keys(draft.model_now()[0]) == before
    n = len(versions._all())
    j = draft.set_purpose("temporary", "Orientation week", by="Test"); assert j["kept"] is None and len(versions._all()) == n   # a saved copy of this very draft is there: none more
    real = versions.MAX_SAVED; versions.MAX_SAVED = sum(1 for v in versions._all() if v["kind"] == "saved")   # the saved ones are full: kept as an automatic one
    try:
        upload(CLEAN_WEEK); j = draft.set_purpose("temporary", "Sports day", by="Test")
        assert j["kept"]["kind"] == "open" and j["purpose"] == dict(kind="temporary", name="Sports day"), j["kept"]
    finally: versions.MAX_SAVED = real

# --------------------------------------------------------------------------------------------------------- Task 10
import fixes, helper, refit_plan  # noqa: E402

FREE = L1 + 1                    # DAYS[0] (4 Jan 2027): CA, CB, T1, T2, R1 and R2 are free from here for two periods on CLEAN (its id 1 is at L1)
NOT_TEMP = "A new lesson can only be added to a draft for a temporary timetable."

def new(name="Orientation", classes=(CA, CB), teachers=(T1,), room=R1, d=0, p=FREE, n=2, **kw):
    return dict(kind="new", name=name, classes=list(classes), teachers=list(teachers), room=room, d=d, p=p, n=n, **kw)

def news(m):
    """the new lessons of a model: (id, d, p, n, level, block, classes, subject, group, teachers, room, rain)"""
    return [(x["id"], x["d"], x["p"], x["n"], x["level"], x["block"], x["classes"], x["subject"], x["group"], x["teachers"], x["room"], x["rain"]) for x in m["lessons"] if x.get("new")]

def top(): return max(x["id"] for x in draft.model_now()[0]["lessons"])

@t
def new_lesson_round_trip():
    start(); nid = top() + 1
    j = draft.fix(new())
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {FREE} (2 periods) in {R1}.", j["fixes"][-1]
    assert j["fixes"][-1]["kind"] == "new" and j["fix_problems"] == [] and j["critical"] == 0
    m = draft.model_now()[0]
    assert news(m) == [(nid, 0, FREE, 2, LEVEL, "", [CA, CB], "Orientation", "Entire Class", [T1], R1, "")], news(m)
    assert sum("new" in x for x in m["lessons"]) == 1 and next(x for x in m["lessons"] if x["id"] == nid)["new"] is True   # only new lessons carry new
    b = draft.board(); card = next(x for x in b["cards"] if x["id"] == nid)                       # on the board, as any lesson
    assert (card["d"], card["p"], card["n"], card["classes"], card["rows"][0]["subject"], card["rows"][0]["teachers"], card["rows"][0]["room"]) == (0, FREE, 2, [CA, CB], "Orientation", [T1], R1), card
    assert "Orientation" in b["subjects"] and not set(card["marks"]) & {"noteacher", "break", "teacher", "class", "room"}, card["marks"]
    assert draft.slots(nid)["id"] == nid and draft.lesson(nid)["id"] == nid                       # where it can go; who and which room could take it
    draft._cache.clear(); assert news(draft.model_now()[0]) == news(m)                             # a reload replays it
    assert c.get("/api/draft").get_json()["fixes"][-1]["kind"] == "new"
    v = versions.save("With orientation", "Test")
    upload(CLEAN); assert news(draft.model_now()[0]) == []                                         # another draft
    versions.open_version(v["id"], "Test")
    assert news(draft.model_now()[0]) == news(m) and draft.info()["purpose"]["kind"] == "temporary"
    j = draft.fix(dict(kind="add", key=f"C:{CA}:{SUBJ}", d=3, p=L1, n=1, room=R2))                # a step 5 lesson after it takes the next id
    assert {x["id"] for x in draft.model_now()[0]["lessons"] if x["subject"] == SUBJ and x["d"] == 3} == {nid + 1}
    j = draft.fix(dict(kind="move", id=nid, d=0, p=FREE + 3))
    assert j["fixes"][-1]["text"] == f"Moved Orientation for {CA}, {CB} from {DAYS[0]} period {FREE} to {DAYS[0]} period {FREE + 3}.", j["fixes"][-1]["text"]
    j = draft.fix(dict(kind="room", id=nid, group="Entire Class", room=R2))
    j = draft.fix(dict(kind="teacher", key=f"C:{CA}:Orientation", teachers=[T2]))
    assert news(draft.model_now()[0]) == [(nid, 0, FREE + 3, 2, LEVEL, "", [CA, CB], "Orientation", "Entire Class", [T2], R2, "")]
    j = draft.fix(drop(nid)); assert news(draft.model_now()[0]) == [] and j["fix_problems"] == []
    j = draft.fix(dict(kind="move", id=nid + 1, d=3, p=L1 + 1))                                    # replayed, the add keeps its id with the new lesson gone
    assert j["fix_problems"] == [] and {x["id"] for x in draft.model_now()[0]["lessons"] if x["subject"] == SUBJ and x["d"] == 3} == {nid + 1}
    j = draft.fix(dict(new(p=L1, n=1), push=True))                                                 # pushing out as an add does
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {L1} (1 period) in {R1}. Pushed out: {SUBJ} for {CA}.", j["fixes"][-1]["text"]
    assert j["unplaced"] and [x[0] for x in news(draft.model_now()[0])] == [nid + 2]

@t
def new_lesson_ids_never_shift_on_replay():
    start(); m, rec, fx = draft.model_now(); spec, days, L = m["checked_setup"], m["days"], m["lessons"]; n0 = max(x["id"] for x in L)
    fl = [new(classes=["9Z"]), new(), dict(kind="move", id=n0 + 2, d=0, p=FREE + 3), new(name="Assembly", p=L1 + 6, n=1)]   # the first cannot apply
    r = fixes.apply(L, fl, spec, days)
    assert len(r["problems"]) == 1 and "9Z is not a class of the setup." in r["problems"][0], r["problems"]
    assert [(x[0], x[2], x[7]) for x in news(r)] == [(n0 + 2, FREE + 3, "Orientation"), (n0 + 3, L1 + 6, "Assembly")], news(r)
    h = helper._apply(L, fl, spec, days)
    assert news(h) == news(r) and h["problems"] == r["problems"]
    got, nxt = refit_plan._make(L, fl[1:], spec, days, n0 + 2)
    assert nxt == n0 + 4 and news(got) == news(r)
    assert news(m) == [] and all("new" not in x for x in L)                                       # the model's rows are not touched

@t
def new_lesson_refusals():
    start("main"); n = len(draft.info()["fixes"])
    raises(ValueError, lambda: draft.fix(new()), NOT_TEMP)
    raises(ValueError, lambda: draft.fix(dict(new(), force=True, why=NOT_TEMP)), NOT_TEMP)                # never forced
    r = c.post("/api/draft/fix", json=new()); assert r.status_code == 400 and r.get_json()["error"] == NOT_TEMP, (r.status_code, r.get_json())
    r = c.post("/api/draft/fixes", json=dict(fixes=[new()])); assert r.status_code == 400 and r.get_json()["error"] == NOT_TEMP, (r.status_code, r.get_json())
    for bad in (dict(new(), n="two"), dict(new(), n=0), {k: v for k, v in new().items() if k != "classes"}):   # a bad length, a field missing: NEW_ONLY first
        raises(ValueError, lambda: draft.fix(bad), NOT_TEMP); raises(ValueError, lambda: draft.fix(dict(bad, push=True, force=True, why=NOT_TEMP)), NOT_TEMP)
        for u, body in (("/api/draft/fix", bad), ("/api/draft/fixes", dict(fixes=[bad])), ("/api/draft/fixes", dict(fixes=[drop(3), bad])),
                        ("/api/draft/preview", dict(fixes=[bad])), ("/api/draft/preview", dict(fixes=[drop(3), bad]))):
            r = c.post(u, json=body); assert r.status_code == 400 and r.get_json()["error"] == NOT_TEMP, (u, bad, r.status_code, r.get_json())
        raises(ValueError, lambda: draft.preview([bad]), NOT_TEMP); raises(ValueError, lambda: draft.fix_many([bad]), NOT_TEMP)
    assert len(draft.info()["fixes"]) == n
    draft.set_purpose("temporary", "Orientation week", by="Test")
    for f, said in ((new(name="  "), "Give the lesson a name."), (new(name=None), "Give the lesson a name."),
                    (new(name="x" * 61), "A lesson name can be at most 60 characters."),
                    (new(classes=[]), "Pick at least one class."), (new(classes=[CA, "9Z"]), "9Z is not a class of the setup."),
                    (new(teachers=[T1, "Mr Nobody Here"]), "Mr Nobody Here is not on the staff list."),
                    (new(room="Moon Base"), "Moon Base is not on the setup's list of rooms."),
                    (new(p=int(SPEC["school"]["periods_per_day"]) - 1), "That is outside the day."),
                    (new(teachers=[T2], room=R2, p=L1, n=1), f"{CA} has {SUBJ} for {CA} then."),           # clashes as for an add
                    (new(classes=[CB], room=R2, p=L1, n=1), f"{T1} is teaching {SUBJ} for {CA} then."),
                    (new(classes=[CB], teachers=[T2], p=L1, n=1), f"{R1} is in use then.")):
        raises(ValueError, lambda: draft.fix(f), said)
    assert len(draft.info()["fixes"]) == n
    j = draft.fix(new(name=" Orientation   day ", classes=[CB, CB], teachers=[]))                          # names cleaned, a class once, no teacher
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation day for {CB}, on {DAYS[0]} period {FREE} (2 periods) in {R1}.", j["fixes"][-1]["text"]
    r = c.post("/api/draft/fixes", json=dict(fixes=[new(name="x" * 60, p=FREE + 3, n=1, room="")])); assert r.status_code == 200, r.get_json()
    assert r.get_json()["fixes"][-1]["text"] == f"Added a new lesson, {'x' * 60} for {CA}, {CB}, on {DAYS[0]} period {FREE + 3} (1 period) with no room."
    clash = f"{CA} has {SUBJ} for {CA} then."
    raises(ValueError, lambda: draft.fix(dict(new(teachers=[T2], room=R2, p=L1, n=1), force=True, why="Another sentence.")), clash)   # forced only with the sentence shown
    j = draft.fix(dict(new(teachers=[T2], room=R2, p=L1, n=1), force=True, why=clash))                      # Put it here anyway, as an add
    assert len(j["fixes"]) == n + 3 and j["fixes"][-1]["kind"] == "new" and "force" not in store.read_json(draft._p("meta.json"))["fixes"][-1]
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {L1} (1 period) in {R2}."
    assert j["critical"] > 0 and any(w.get("crit") == "class" and CA in w["text"] for w in j["warnings"]), [(w["key"], w.get("crit")) for w in j["warnings"] if w.get("crit")]   # the clash stays a critical mistake

@t
def a_new_lesson_without_a_teacher_publishes():
    start(); nid = top() + 1
    j = draft.fix(new(teachers=[], room="", n=1))
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {FREE} (1 period) with no room."
    assert j["critical"] == 0, [w["key"] for w in j["warnings"] if w.get("crit")]
    assert not any(w["key"].startswith("clash:noteacher:") for w in j["warnings"])
    card = next(x for x in draft.board()["cards"] if x["id"] == nid); assert "noteacher" not in card["marks"], card["marks"]
    got = draft.publish(temp=dict(WEEK), by="Test", today=TODAY.isoformat())
    assert got["published"] and got["published_as"]["name"] == "Orientation week"
    b = store.published(); v = b.version(got["published_as"]["id"])["pub"]
    assert news(v["model"]) == [(nid, 0, FREE, 1, LEVEL, "", [CA, CB], "Orientation", "Entire Class", [], "", "")], news(v["model"])
    for who in [x["name"] for x in SPEC["teachers"]]:                                                  # relief lists nothing for it
        assert not [x for x in RLS.on_date(b, CAL_REAL, who, date(2027, 1, 4)) if x["subject"] == "Orientation"], who
    upload(CLEAN); m = draft.model_now()[0]                                                            # a lesson with no teacher that is not new is still critical
    spec, days = m["checked_setup"], m["days"]
    r = fixes.apply(m["lessons"], [dict(kind="teacher", key=f"C:{CA}:{SUBJ}", teachers=[])], spec, days)
    from ttgen import verify as V
    assert [w["crit"] for w in V.clashes(dict(m, lessons=r["lessons"])) if w["key"].startswith("clash:noteacher:")] == ["noteacher"]

@t
def step8_reads_answer_for_a_new_lesson():
    start(); r = c.post("/api/draft/fixes", json=dict(fixes=[drop(1), new(p=L1, n=1)]))                # the second of a batch is judged on a temporary draft too
    assert r.status_code == 200 and r.get_json()["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {L1} (1 period) in {R1}.", r.get_json()
    start(); nid = top() + 1; draft.fix(new(teachers=[], room="", n=1))                                  # no teacher, no room: every read of step 8 answers for it
    for q in ("here", "swaps", "moves", "teachers", "trades", "rooms", "free"):
        a = draft.about(q, dict(kind="lesson", id=nid, group=None, teacher=None, by=None, name=None, d=None, p=None), T2 if q == "trades" else None)
        assert a["subject"]["id"] == nid and isinstance(a["text"], str), (q, a)
    assert draft.options(nid)["slots"] and draft.place(nid, 0, FREE + 3)["state"] in ("ok", "prefer")
    assert draft.preview([dict(kind="move", id=nid, d=1, p=FREE + 3)])["state"] in ("ok", "prefer") and draft.preview([new(p=FREE + 3, n=1)])["texts"]
    mine = [w for w in draft.info()["warnings"] if "Orientation" in w["text"] or w["key"] == f"room:none:{nid}:Entire Class"]
    assert sorted(w["key"] for w in mine) == sorted([f"dep:C:{CA}:Orientation:extra", f"dep:C:{CB}:Orientation:extra", f"room:none:{nid}:Entire Class"]), [w["key"] for w in mine]
    assert all(w.get("info") for w in mine if w["kind"] == "deployment")                                 # information on a temporary draft
    for w in mine: assert set(draft.suggest(w["key"])) == {"suggestions", "none", "blocked"}
    oc = next(x["class"] for x in SPEC["classes"] if x["level"] != LEVEL)                                # classes of two levels
    start(); nid = top() + 1; j = draft.fix(new(classes=[CA, oc], p=FREE + 3, n=1))
    assert j["fixes"][-1]["text"] == f"Added a new lesson, Orientation for {CA}, {oc}, on {DAYS[0]} period {FREE + 3} (1 period) in {R1}." and j["critical"] == 0
    m = draft.model_now()[0]; assert news(m) == [(nid, 0, FREE + 3, 1, LEVEL, "", [CA, oc], "Orientation", "Entire Class", [T1], R1, "")]   # the first class's level
    assert next(x for x in draft.board()["cards"] if x["id"] == nid)["classes"] == [CA, oc]
    assert "Orientation" in {x["subject"] for x in draft._payload(m, "class", oc)["lessons"]}

@t
def a_new_lesson_is_a_lesson_everywhere():
    set_students(PEOPLE); start(); draft.fix(new())                                                    # S001 is a student of CA (an earlier test puts SPEC's students back)
    got = draft.publish(temp=dict(WEEK), by="Test", today=TODAY.isoformat()); vid = got["published_as"]["id"]
    b = store.published(); week = b.version(vid)["pub"]
    mine = [(x["subject"], x["classes"], x["p"], x["n"], x["room"]) for x in RLS.on_date(b, CAL_REAL, T1, date(2027, 1, 4))]
    assert ("Orientation", [CA, CB], FREE, 2, R1) in mine, mine                                         # relief lists it under its name
    assert not [x for x in RLS.on_date(b, CAL_REAL, T1, date(2027, 1, 11)) if x["subject"] == "Orientation"]   # the main one after the week
    k = student("S001")                                                                                # a student of CA
    assert "Orientation" in subjects_of(k.get(f"/me?t={vid}").get_data(as_text=True))
    assert "Orientation" not in subjects_of(k.get("/me?t=main").get_data(as_text=True))
    for u, kk in ((f"/files/excel?t={vid}", c), (f"/files/zip?t={vid}", c), (f"/files/db?t={vid}", c), (f"/files/book/classes?t={vid}", c),
                  (f"/pdf/me?t={vid}", k), (f"/pdf/classes/{CA}?t={vid}", c)):
        r = kk.get(u); assert r.status_code == 200 and len(r.data) > 100, (u, r.status_code)
    for f in week["meta"]["files"].values():                                                           # the files to download were made
        for p in (f.values() if isinstance(f, dict) else [f]):
            if isinstance(p, str): assert os.path.exists(os.path.join(store.folder_of(vid), p)), p
    store.published()["views"].clear(); week["views"].clear()

# Task 10, fix round 1
ON_MAIN = "This draft has new lessons, which only a timetable for some dates can have. Delete them first, then use it for the main timetable."

@t
def main_is_refused_while_new_lessons_are_there():
    start(); nid = top() + 1; draft.fix(new(teachers=[])); n = len(drafts())
    raises(ValueError, lambda: draft.set_purpose("main", by="Test"), ON_MAIN)
    assert draft.info()["purpose"] == dict(kind="temporary", name="Orientation week") and news(draft.model_now()[0])
    r = c.post("/api/draft/purpose", json=dict(kind="main")); assert r.status_code == 400 and r.get_json() == {"error": ON_MAIN}, (r.status_code, r.get_json())
    assert draft.info()["purpose"]["kind"] == "temporary" and len(drafts()) == n                           # no History line
    j = draft.fix(dict(kind="lift", id=nid)); assert j["unplaced"]                                         # waiting in Not placed: still there
    raises(ValueError, lambda: draft.set_purpose("main", by="Test"), ON_MAIN)
    draft.fix(drop(nid)); assert news(draft.model_now()[0]) == []                                          # deleted: the draft may be for the main timetable
    assert draft.set_purpose("main", by="Test")["purpose"] == dict(kind="main") and draft.info()["purpose"] == dict(kind="main")
    start(); draft.fix(new())                                                                              # from the main timetable: the draft is replaced
    assert draft.set_purpose("main", by="Test", from_main=True)["purpose"] == dict(kind="main") and news(draft.model_now()[0]) == []

@t
def the_helper_words_a_new_lesson():
    start(); m, rec, fx = draft.model_now(); spec, days = m["checked_setup"], m["days"]; n0 = max(x["id"] for x in m["lessons"])
    assert helper.say(m, spec, days, new()) == f"Add a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {FREE} (2 periods) in {R1}."
    assert helper.say(m, spec, days, new(name=" Orientation   day ", teachers=[], room="", n=1)) == f"Add a new lesson, Orientation day for {CA}, {CB}, on {DAYS[0]} period {FREE} (1 period) with no room."
    assert helper.says(m, spec, days, [new(), dict(kind="move", id=n0 + 1, d=0, p=FREE + 3)]) == \
        f"Add a new lesson, Orientation for {CA}, {CB}, on {DAYS[0]} period {FREE} (2 periods) in {R1}. Then Move Orientation for {CA}, {CB} from {DAYS[0]} period {FREE} to {DAYS[0]} period {FREE + 3}."

# --------------------------------------------------------------------------------------------------------- Task 11
NAMED = "This copy is what a published timetable opens on step 8, so it cannot be deleted."

def listed_versions():
    r = c.get("/api/draft/versions"); assert r.status_code == 200, r.get_json()
    return {v["id"]: v for v in r.get_json()["versions"]}

@t
def a_version_a_published_timetable_opens_is_not_deleted():
    nothing_published(); upload(CLEAN); today = TODAY.isoformat()
    draft.publish(by="Tester", today=today); main = store.published()["meta"]["version"]
    vid = draft.publish(temp=dict(WEEK), by="Tester", today=today)["published_as"]["id"]
    week = store.published().version(vid)["pub"]["meta"]["version"]
    mine = versions.save("Mine", "Tester")
    vs = listed_versions()
    assert vs[main]["named"] is True and vs[week]["named"] is True and vs[mine["id"]]["named"] is False, vs
    assert vs[main]["kind"] == vs[week]["kind"] == "published" and vs[week]["name"].startswith("Orientation week, published "), vs[week]["name"]
    for x in (main, week):                                                   # the main timetable's and the week's: refused, and still there
        r = c.delete(f"/api/draft/versions/{x}"); assert r.status_code == 400 and r.get_json() == {"error": NAMED}, (r.status_code, r.get_json())
        assert x in listed_versions() and x in store.version_ids()
    assert not [e for e in drafts() if e["what"] == "version" and e["text"].startswith("Deleted version")]
    r = c.delete(f"/api/draft/versions/{mine['id']}"); assert r.status_code == 200 and r.get_json()["deleted"]["id"] == mine["id"]   # one no timetable names: deleted
    assert c.delete("/api/draft/versions/0123456789ab").status_code == 404   # one that is not there: as before
    draft.publish(by="Tester", today=today); again = store.published()["meta"]["version"]   # the main published again: its old copy is no longer named
    assert again != main and listed_versions()[main]["named"] is False
    r = c.delete(f"/api/draft/versions/{main}"); assert r.status_code == 200, r.get_json()
    j = start(); j = draft.fix(drop(1)); assert any(w.get("info") for w in j["warnings"])   # the draft's own row counts as the versions' rows do: information is not a warning
    r = c.get("/api/draft/versions").get_json()["draft"]; assert r["warnings"] == sum(1 for w in j["warnings"] if draft.counted(w)) == 0, r

# --------------------------------------------------------------------------------------------------------- Task 12, fix round 1
NEW_MAIN = "This draft has new lessons, which only a timetable for some dates can have. Delete them first, then publish it as the main timetable."

@t
def a_main_publish_is_refused_while_new_lessons_are_there():
    start(); nid = top() + 1; draft.fix(new()); today = TODAY.isoformat()
    assert fixes.NEW_ON_MAIN_PUBLISH == NEW_MAIN and draft.main_refusal() == NEW_MAIN
    main, week, n, vs, at = tree(store.PUB), tree(store.TEMP), len(drafts()), len(versions._all()), store.published()["meta"]["published_at"]
    raises(TT.Refused, lambda: draft.publish(by="Test", today=today), NEW_MAIN)                       # before anything is written
    with synced() as got:
        r = c.post("/api/draft/publish", json={})
    assert r.status_code == 409 and r.get_json() == {"error": NEW_MAIN}, (r.status_code, r.get_json())
    assert tree(store.PUB) == main and tree(store.TEMP) == week and len(drafts()) == n and len(versions._all()) == vs and got == []
    assert store.published()["meta"]["published_at"] == at and "Orientation" not in subjects(store.published())
    assert check() == dict(NO_CHECK, error=NEW_MAIN)                                                       # step 9's main case says it, and nothing else
    assert check(name="Orientation week", first=WEEK["first"], last=WEEK["last"])["error"] == ""          # for some dates it may be published
    draft.fix(dict(kind="lift", id=nid)); assert draft.main_refusal() == NEW_MAIN and check()["error"] == NEW_MAIN   # waiting in Not placed: still there
    draft.fix(drop(nid)); assert news(draft.model_now()[0]) == [] and draft.main_refusal() == TEMP_MAIN and check() == dict(NO_CHECK, error=TEMP_MAIN)   # deleted: still for some dates (ruling 28)
    draft.set_purpose("main", by="Test"); assert draft.main_refusal() == "" and check() == NO_CHECK          # used for the main timetable on step 8
    with synced():
        r = c.post("/api/draft/publish", json={})
    assert r.status_code == 200 and r.get_json()["published_as"]["id"] is None and publishes()[0] == "Published the timetable", r.get_json()
    start(); draft.fix(new())                                                                               # for some dates: published, new lesson and all
    got = draft.publish(temp=dict(WEEK), by="Test", today=today); assert got["published_as"]["name"] == "Orientation week"
    assert news(store.published().version(got["published_as"]["id"])["pub"]["model"])

TEMP_MAIN = "This draft is for a timetable for some dates. On step 8, use it for the main timetable first."

@t
def a_temporary_draft_is_not_published_as_the_main_timetable():   # final review Important 1, ruling 28
    start(); draft.fix(drop(1)); today = TODAY.isoformat()
    assert fixes.TEMP_ON_MAIN_PUBLISH == TEMP_MAIN and draft.main_refusal() == TEMP_MAIN
    main, week, n, vs, at = tree(store.PUB), tree(store.TEMP), len(drafts()), len(versions._all()), store.published()["meta"]["published_at"]
    raises(TT.Refused, lambda: draft.publish(by="Test", today=today), TEMP_MAIN)                      # before anything is written
    with synced() as got:
        r = c.post("/api/draft/publish", json={})
    assert r.status_code == 409 and r.get_json() == {"error": TEMP_MAIN}, (r.status_code, r.get_json())
    assert tree(store.PUB) == main and tree(store.TEMP) == week and len(drafts()) == n and len(versions._all()) == vs and got == []
    assert store.published()["meta"]["published_at"] == at and 1 in {x["id"] for x in store.published()["model"]["lessons"]}   # the main timetable keeps its lesson
    assert check() == dict(NO_CHECK, error=TEMP_MAIN)                                                       # step 9's main case says it, and nothing else
    assert check(name="Orientation week", first=WEEK["first"], last=WEEK["last"])["error"] == ""          # for some dates it may be published
    nid = top() + 1; draft.fix(new()); assert draft.main_refusal() == NEW_MAIN and check()["error"] == NEW_MAIN   # a new lesson too: its sentence first
    draft.fix(drop(nid)); assert draft.main_refusal() == TEMP_MAIN
    draft.set_purpose("main", by="Test"); assert draft.main_refusal() == "" and check()["error"] == ""     # Use it for the main timetable: then it may be
    with synced():
        r = c.post("/api/draft/publish", json={})
    assert r.status_code == 200 and r.get_json()["published_as"]["id"] is None and publishes()[0] == "Published the timetable", r.get_json()
    assert 1 not in {x["id"] for x in store.published()["model"]["lessons"]}

@t
def the_main_row_names_its_version():
    nothing_published(); upload(CLEAN); today = TODAY.isoformat()
    draft.publish(by="Tester", today=today); b = store.published(); mv = b["meta"]["version"]
    assert mv and store.timetable_list(today)[0] == dict(id=None, name="Main timetable", published_at=b["meta"]["published_at"], version=mv)
    vid = draft.publish(temp=dict(WEEK), by="Tester", today=today)["published_as"]["id"]
    rows = c.get("/api/timetables").get_json()["timetables"]
    assert [(r["id"], r["version"]) for r in rows] == [(None, mv), (vid, store.published().version(vid)["pub"]["meta"]["version"])], rows
    fresh(); assert store.timetable_list(today)[0]["version"] is None                                      # a main kept no version (published before they were kept)

if __name__ == "__main__":
    for f in TESTS: f()
    print(f"{len(TESTS)} checks passed")
