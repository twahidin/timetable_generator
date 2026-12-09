"""Plain-assert tests for what an approved special timetable means for relief: a main lesson that made way, and a teacher at a
special lesson whose own main lesson elsewhere runs. .venv/bin/python tests/test_specials_relief.py"""
import copy, os, pickle, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import store  # noqa: E402
from datetime import date  # noqa: E402
from exams import relief_links as RL, schedules as SC  # noqa: E402
from relief import absences as AB, lessons as LS, settings as RS, tell as T  # noqa: E402
from specials import files as SF, rules as R  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL, MAKER, APPROVER, OTHER, NOW  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PUB = school()
M = PUB["model"]
D5, ISO, DAY = date(2026, 10, 5), "2026-10-05", "Odd Mon"
TODAY = date(2026, 10, 1)
LS.today = lambda: TODAY            # the dates here are made up: the real clock never reaches them
NAME = "Orientation week"

def publish_main(model=M, stamp="30 Sep 2026, 10:00"):
    """the main timetable published to the temp DATA, with the relief calendar, as tests/test_specials_store.py does"""
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(model, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at=stamp))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    store._cache.update(stamp=None, value=None)

def _fresh():
    for d in (SF.DIR, AB.DIR, SC.DIR):
        shutil.rmtree(d, ignore_errors=True)

def row_of(pick):
    """the row of the first Odd Mon lesson (by period) that pick says yes to: lessons are picked by shape, never by subject"""
    rows = sorted((i for i, x in enumerate(M["lessons"]) if x["d"] == 0 and pick(x)), key=lambda i: M["lessons"][i]["p"])
    assert rows, "no such lesson in the sample"
    return rows[0]

FIRST_3A = row_of(lambda x: "3A" in x["classes"])
MATHS_4A = row_of(lambda x: x["classes"] == ["4A"] and x["p"] == 1 and x["n"] == 2)
BAND = row_of(lambda x: x["classes"] == ["3A", "4A"])
CUT = row_of(lambda x: len(x["classes"]) == 2 and x["n"] == 3)

def key(row):
    return RL.key_of(M, row, ISO, DAY)

def teacher(row):
    return M["lessons"][row]["teachers"][0]

def ask(row):
    """a relief request made on 1 Oct for that lesson on 5 Oct (its teacher away over its periods), planned by someone else"""
    x = M["lessons"][row]
    r = AB.new(dict(teacher=teacher(row), dates=[ISO], periods=[x["p"], x["p"] + x["n"] - 1], reason="Medical",
                    lessons=[dict(key=key(row), needed=True)]), store.published(), OTHER, "planned", may_choose=True)
    assert [y["key"] for y in r["lessons"]] == [key(row)] and r["cancelled"] is None, r["lessons"]
    return r

def laid(s):
    """save the special timetable approved; the published timetables then lay it"""
    approve_now(s)
    SF.save(s, MAKER)
    pub = store.published()
    assert [c["id"] for c in pub.copies] == [s["id"]], pub.copies
    return pub

def backups():
    return [r for r in AB.all_records() if r.get("exams")]

def nothing_under_schedules():
    """an older app reads DATA/exams/schedules: nothing new is written there"""
    assert not os.path.isdir(SC.DIR) or not os.listdir(SC.DIR), os.listdir(SC.DIR)

publish_main()


@t
def made_way_not_happening():
    """Review Focus 2: a request made before a special timetable made its lesson give way says Not happening, and stays"""
    _fresh()
    r = ask(FIRST_3A)
    x = AB.load(r["id"])["lessons"][0]
    assert RL.Links.load(store.published(), CAL).stopped(x) == "", "nothing approved yet: it happens"
    pub = laid(sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO))          # empty: every 3A cell of 5 Oct changed
    assert key(FIRST_3A) not in {y["key"] for y in LS.on_date(pub, CAL, teacher(FIRST_3A), D5)}, "it is gone from the laid day"
    RL.sync_all(pub, CAL, TODAY)
    x = AB.load(r["id"])["lessons"][0]
    links = RL.Links.load(pub, CAL)
    why = links.stopped(x)
    assert why == "3A is on " + NAME, why
    assert links._day(ISO)["runs"][x["key"]] == set(), "no period of it runs"
    assert T.known(links, ISO) is links and T._stopped(links, x) == why, "the date reads: the bot says it too"
    text = T.stopped_text(M["lessons"][FIRST_3A]["subject"], "periods 1 to 2", "07:40", "Mon 5 Oct", why)
    assert text.startswith("❌ Not happening:") and text.endswith(": 3A is on %s. You're free then." % NAME), text
    got = [y for y in AB.all_records() if y["id"] == r["id"]]
    assert len(got) == 1 and got[0]["cancelled"] is None, got
    assert [(y["key"], y["needed"]) for y in got[0]["lessons"]] == [(key(FIRST_3A), True)], "the request is not lost"
    assert backups() == [], "a special timetable with no lessons sends no backup"
    nothing_under_schedules()


@t
def teacher_at_special_gets_backup():
    """Review Focus 3: the teacher of 4A's lesson at periods 1-2 teaches a 3A special lesson at period 2: their 4A lesson
    goes to relief as a planned absence by the teacher in charge, the special lesson never"""
    _fresh()
    who = teacher(MATHS_4A)
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, in_charge=OTHER)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[who], room="Hall"))
    pub = laid(s)
    mine = LS.on_date(pub, CAL, who, D5)
    assert [y.get("special") for y in mine] == [None, s["id"]], mine          # the 4A lesson, then the special one (period 2)
    RL.sync_all(pub, CAL, TODAY)
    got = AB.exams_records(s["id"])
    assert len(got) == 1 and len(backups()) == 1, backups()
    b = got[0]
    assert b["teacher"] == who and b["dates"] == [ISO] and b["cancelled"] is None, b
    assert [y["key"] for y in b["lessons"]] == [key(MATHS_4A)] and b["lessons"][0]["needed"] is True, b["lessons"]
    assert not any(y.get("special") for y in b["lessons"]), "the special lesson itself is never sent"
    assert b["reason_text"] == "At " + NAME and b["by"] == OTHER and b["how"] == "planned" and b["reason"] == "Other", b
    # an older app (91b2599) reads it as it reads an event's backup: the same fields, exams by its presence
    assert b["exams"] == dict(id=s["id"], kind="special"), b["exams"]
    ev = AB.from_exams(who, [y for y in mine if not y.get("special")], dict(id="event-test", kind="event"), MAKER, "At event: Test", records=[])
    os.remove(os.path.join(AB.DIR, ev["id"] + ".json"))
    assert set(b) == set(ev) and ev["exams"] == dict(id="event-test", kind="event"), (sorted(set(b) ^ set(ev)))
    assert [set(y) for y in b["lessons"]] == [set(y) for y in ev["lessons"]]
    assert RL.sync(SF.load(s["id"]), pub, CAL, TODAY) == dict(sent=0, cancelled=0), "a second sync changes nothing"
    RL.sync_all(pub, CAL, TODAY, first=SF.load(s["id"]))
    assert [r["id"] for r in AB.exams_records(s["id"])] == [b["id"]]
    nothing_under_schedules()


@t
def withdraw_cancels_backup():
    s = SF.all_saved()[0]
    rid = AB.exams_records(s["id"])[0]["id"]
    R.withdraw(s, APPROVER, NOW)
    SF.save(s, APPROVER)
    pub = store.published()
    assert pub.copies == [] and pub.on(D5) is pub.main
    RL.sync_all(pub, CAL, TODAY)
    gone = AB.load(rid)["cancelled"]
    assert gone["why"] == "The special timetable was withdrawn." and gone["by"] == "app", gone   # M9: an exam's says "The schedule was withdrawn."
    assert AB.exams_records(s["id"]) == []


@t
def band_still_runs():
    """a request for the 3A+4A lesson; a 3A special changes its cell: it still happens for 4A, so for its teacher"""
    _fresh()
    r = ask(BAND)
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, start="main")
    p = M["lessons"][BAND]["p"]
    R.set_cells(s, M, CAL, ISO, "3A", [p], kept=False)
    pub = laid(s)
    run = [y for y in LS.on_date(pub, CAL, teacher(BAND), D5) if y["p"] == p]
    assert [y["classes"] for y in run] == [["4A"]], run
    RL.sync_all(pub, CAL, TODAY)
    x = AB.load(r["id"])["lessons"][0]
    links = RL.Links.load(pub, CAL)
    assert x["key"] == key(BAND) and links.stopped(x) == "", links.stopped(x)
    assert links._day(ISO)["runs"][x["key"]] == {p}
    assert AB.load(r["id"])["cancelled"] is None and backups() == [], "its teacher gets no backup"


@t
def cut_still_runs():
    """a request for the two-class three-period lesson; a Sec 3 special changes its middle period for both: it still happens"""
    _fresh()
    r = ask(CUT)
    L = M["lessons"][CUT]
    s = sp(PUB, first=ISO, last=ISO, start="main")
    for c in L["classes"]:
        R.set_cells(s, M, CAL, ISO, c, [L["p"] + 1], kept=False)
    pub = laid(s)
    assert [(y["p"], y["n"]) for y in LS.on_date(pub, CAL, teacher(CUT), D5)] == [(L["p"], 1), (L["p"] + 2, 1)]
    RL.sync_all(pub, CAL, TODAY)
    x = AB.load(r["id"])["lessons"][0]
    links = RL.Links.load(pub, CAL)
    assert x["key"] == key(CUT) and links.stopped(x) == "", links.stopped(x)
    assert links._day(ISO)["runs"][x["key"]] == {L["p"], L["p"] + 2}
    assert AB.load(r["id"])["cancelled"] is None and backups() == []


@t
def same_key_the_laid_lesson_wins():
    """a special lesson with the subject, periods and classes of the main lesson it replaces has that lesson's key: it is on
    the timetable, so it runs (the old request then reads as changed, as after a publish that moves a lesson)"""
    _fresh()
    x = M["lessons"][FIRST_3A]
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=x["p"], n=x["n"], name=x["subject"], classes=["3A"], teachers=[OTHER], room=x["room"],
                                 group=x["group"]))
    pub = laid(s)
    mine = LS.on_date(pub, CAL, OTHER, D5)
    assert [(y["key"], y.get("special")) for y in mine] == [(key(FIRST_3A), s["id"])], mine
    links = RL.Links.load(pub, CAL)
    assert links.stopped(mine[0]) == "" and links._day(ISO)["runs"][key(FIRST_3A)] == set(range(x["p"], x["p"] + x["n"]))


@t
def nothing_laid_reads_no_day():
    """with nothing approved, and on a date no special timetable is laid on, Links returns early as before (speed)"""
    _fresh()
    read, real = [], RL.Links._read_day
    RL.Links._read_day = lambda self, iso, d: read.append(iso) or real(self, iso, d)
    try:
        links = RL.Links.load(store.published(), CAL)
        assert links.stopped(dict(key=key(FIRST_3A), date=ISO, p=0, n=2, classes=["3A"])) == "" and read == []
        assert store.published().on(D5) is store.published().main
        waiting = sp(PUB, name="Waiting")
        R.send(waiting, MAKER, NOW, [])
        SF.save(sp(PUB, name="Draft"), MAKER)               # a draft and one waiting lay nothing
        SF.save(waiting, MAKER)
        assert store.published().copies == []
        links = RL.Links.load(store.published(), CAL)
        links.stopped(dict(key=key(FIRST_3A), date=ISO, p=0, n=2, classes=["3A"]))
        assert read == [], read
        pub = laid(sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO))
        links = RL.Links.load(pub, CAL)
        for iso in ("2026-10-06", "2026-10-14"):         # the same week, not laid on; the next week
            links.stopped(dict(key="x", date=iso, p=0, n=2, classes=["3A"]))
        assert read == [], read
        links.stopped(dict(key="x", date=ISO, p=0, n=2, classes=["3A"]))
        assert read == [ISO], read
    finally:
        RL.Links._read_day = real


@t
def special_lesson_left_out_sends_nothing():
    """a main publish that makes period 2 of 3A's Odd Mon no lesson time: the laid timetable leaves the special lesson out,
    so its teacher is not at it, and the backup of the 4A lesson goes (Task 8 relies on this)"""
    _fresh()
    who = teacher(MATHS_4A)
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[who], room="Hall"))
    RL.sync_all(laid(s), CAL, TODAY)
    rid = AB.exams_records(s["id"])[0]["id"]
    m2 = copy.deepcopy(M)
    m2["grid"]["Sec 3"] = ["LL." + "L" * 8 + "." + "L" * 14] + m2["grid"]["Sec 3"][1:]
    try:
        publish_main(m2, stamp="2 Oct 2026, 10:00")
        pub = store.published()
        assert [y.get("special") for y in LS.on_date(pub, CAL, who, D5)] == [None], "the laid day leaves it out"
        RL.sync_all(pub, CAL, TODAY)
        gone = AB.load(rid)["cancelled"]
        assert gone and gone["why"] == "The special timetable changed.", gone   # M9: an exam's says "The duty changed."
        assert AB.exams_records(s["id"]) == []
    finally:
        publish_main()


@t
def a_week_that_cannot_be_laid_keeps_relief_as_it_is():
    """I2/R31: the week of an approved special timetable can no longer be laid (its approved copy changed on disk to something no
    page makes): the site shows the main timetable that week, and a sync leaves the special's planned absence and a made-way
    request as they are (no "changed" cancel); relief says the date is not known"""
    import contextlib, io
    _fresh()
    r = ask(FIRST_3A)
    who = teacher(MATHS_4A)
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, in_charge=OTHER)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[who], room="Hall"))
    RL.sync_all(laid(s), CAL, TODAY)
    b = AB.exams_records(s["id"])
    assert len(b) == 1 and [y["key"] for y in b[0]["lessons"]] == [key(MATHS_4A)], b
    asked = AB.load(r["id"])
    bad = SF.load(s["id"]); bad["approved"]["lessons"][0]["p"] = "2"
    SF.save(bad, MAKER)
    with contextlib.redirect_stderr(io.StringIO()):
        pub = store.published()
        assert pub.on(D5) is pub.main and store.unlaid(pub, ISO), "the main timetable that week, marked"
        RL.sync_all(pub, CAL, TODAY)
        RL.sync(SF.load(s["id"]), pub, CAL, TODAY)
        RL.sync_all(pub, CAL, TODAY, first=SF.load(s["id"]))
        got = AB.load(b[0]["id"])
        assert got["cancelled"] is None and [y["key"] for y in got["lessons"]] == [key(MATHS_4A)], got
        assert not got.get("gone"), got.get("gone")
        assert AB.load(r["id"]) == asked, "the made-way request is as it was"
        links = RL.Links.load(pub, CAL)
        assert links.unread(ISO) and not links.unread("2026-10-12"), "relief: that date is not known; the next week is"
    nothing_under_schedules()


_fresh()
print(f"{COUNT} special timetable relief tests passed")
