"""Plain-assert tests for changing a relief request (relief piece 2): .venv/bin/python tests/test_relief_change.py"""
import os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402,F401
from relief import people as P  # noqa: E402
from relief import lessons as LS  # noqa: E402
from relief import free as FR  # noqa: E402
from relief import absences as AB  # noqa: E402
from relief import settings as RS  # noqa: E402
from accounts import people as AP  # noqa: E402
from ttgen.spec import day_names  # noqa: E402
import datetime, json, shutil  # noqa: E402

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")],
           holidays=[dict(start="2026-10-23", end="2026-10-23", name="Deepavali")])
D = datetime.date
DAYS = day_names(2)
TUE = [d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Tue")][0]
FRI = [d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Fri")][0]
D13, D16 = D(2026, 10, 13), D(2026, 10, 16)

LS.today = lambda: D(2026, 10, 12)                      # "today" is Mon 12 Oct 2026, as in tests/test_relief_requests.py
NOW = "2026-10-12T09:00:00+08:00"
AB._now = lambda: NOW

FAT = "Flexi Adjunct Teacher"
EVE, SAM, RUTH, MAYA, BUSY, FLEX, NEVER = "Ms Evelyn Koh", "Mr Sam Tan", "Ms Ruth Goh", "Ms Maya Lee", "Mr Busy Chan", "Mr Flex Ng", "Mr Never Yap"
GRACE, TEAMER = "Ms Grace Wong", "Mr Team Lee"

def L(day, p, n, classes, subject, teachers, group="", room="R1"):
    return dict(d=DAYS.index(day), p=p, n=n, classes=classes, subject=subject, group=group, teachers=teachers, room=room, level="Sec 1")

ROWS = [dict(name=EVE, dept="Science"), dict(name=SAM, dept="Science"), dict(name=RUTH, dept="Science"), dict(name=MAYA, dept="Mathematics"),
        dict(name=BUSY, dept="Mathematics"), dict(name=NEVER, dept="PE"), dict(name=FLEX, role=FAT), dict(name=GRACE, dept="Mathematics"),
        dict(name=TEAMER, dept="Mathematics")]
LESSONS = [L(TUE, 2, 3, ["1C"], "Science", [EVE]), L(TUE, 5, 2, ["1A"], "Science", [EVE]), L(TUE, 8, 1, ["5A"], "Art", [EVE, BUSY]),
           L(FRI, 0, 2, ["1A"], "Art", [EVE]), L(TUE, 0, 1, ["2A"], "Science", [SAM]), L(TUE, 9, 1, ["2B"], "Science", [SAM]),
           L(TUE, 2, 1, ["3A"], "Physics", [RUTH]), L(TUE, 6, 1, ["3B"], "Physics", [RUTH]), L(TUE, 6, 1, ["4A"], "Maths", [BUSY]),
           L(FRI, 0, 2, ["3B"], "Maths", [MAYA])]

def world(extra=()):
    pub = P.fake_pub(ROWS, LESSONS + list(extra), roles=[dict(role=FAT, what="Flexi adjunct teachers")])
    pub["model"]["school"].update(start_time="08:00", period_minutes=30)
    pub["model"]["NP"] = 12
    pub["model"]["setup"]["rules"] = []
    return pub

PUB = world()
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL, limits=dict(fat_per_day=3, other_per_day=None, never=[NEVER]), fat_role=FAT))   # who plans and who is on the team: the accounts
ST = RS.load(PUB)
ADIR = os.path.join(DATA, "relief", "absences")

def key(who, p, date=D13):
    return [x for x in LS.on_date(PUB, CAL, who, date) if x["p"] == p][0]["key"]
K2, K5, K8, KF = key(EVE, 2), key(EVE, 5), key(EVE, 8), key(EVE, 0, D16)
KR2, KR6 = key(RUTH, 2), key(RUTH, 6)

def fresh():
    """every test starts with no absence records"""
    shutil.rmtree(ADIR, ignore_errors=True)

def absent(teacher=EVE, by=None, lessons=(), dates=("2026-10-13",), **kw):
    """an absence of teacher: asked by them (by None), or planned by by with the relief teachers in lessons (stage 2's absences.new)"""
    d = dict(teacher=teacher, dates=list(dates), periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=GRACE, lessons=list(lessons))
    d.update(kw)
    return AB.new(d, PUB, by, "planned", may_choose=True) if by else AB.new(d, PUB, teacher, "asked")

def waiting_choice(i, key, who, by):
    """a planner's choice waiting for the relief team, written as a record from before a head's own choice was approved at once
    holds it (stage 2's shape: relief and relief_by, no pick, no approval; its history kept): for tests about something else
    -> the record"""
    r = AB.load(i); x = AB._lesson(r, key)
    for k in ("pick", "approved", "sent_out", "ack", "change"): x.pop(k, None)
    x.update(relief=who, relief_by=by); AB._save(r)
    return r

def absent_waiting(teacher=EVE, by=GRACE, lessons=(), **kw):
    """as absent planned by by (who is free is checked as it was), each lesson's chosen relief then a waiting choice with no
    history (waiting_choice) -> the record"""
    r = absent(teacher=teacher, by=by, lessons=lessons, **kw)
    for x in lessons:
        if x.get("relief"):
            change = AB.load(r["id"]); AB._lesson(change, x["key"]).pop("history", None); AB._save(change)
            r = waiting_choice(r["id"], x["key"], x["relief"], by)
    return r

def pk(who, by="ai", reason="Teacher 1 is free and teaches Science."):
    return dict(who=who, by=by, reason=reason, at=NOW)

def snap():
    return {f: open(os.path.join(ADIR, f)).read() for f in sorted(os.listdir(ADIR))} if os.path.isdir(ADIR) else {}

def refuses(text, f):
    before = snap()
    raises(ValueError, f, text)
    assert snap() == before, "a refused call wrote something"

def same(got, i):
    """what a call returned is what it saved"""
    assert json.loads(json.dumps(got)) == AB.load(i), "returned and saved records differ"

from relief import fill as FL  # noqa: E402

def plan(i, dates, periods=None, records=None):
    """plan_change of record i over dates and periods, at NOW (writes nothing: checked)"""
    before = snap()
    got = AB.plan_change(AB.load(i), dict(dates=list(dates), periods=periods), PUB, AB.all_records() if records is None else records, None, FL._when(AB._now()))
    assert snap() == before, "plan_change wrote something"
    return got

def keys(xs): return [x["key"] for x in xs]

def change(i, dates, periods=None, by=EVE, why="", **kw):
    return AB.change(i, dict(dates=list(dates), periods=periods, why=why), by, PUB, **kw)


@t
def the_new_sentences_are_exact():
    assert AB.BACKUP == "This relief follows the exam or event schedule: change the duty instead."
    assert AB.NOTHING == "Nothing changes: choose other dates or times."
    assert AB.LOOKED == "The request has changed since you looked: look again before saving."
    assert AB.CHANGED_WHY == "The request changed."
    assert AB._check_periods(PUB, None) is None and AB._check_periods(PUB, (2, 4)) == [2, 4]
    for bad in ([3, 1], [0, 12], [1], "1-2", [True, 2], [-1, 2]):
        raises(ValueError, lambda: AB._check_periods(PUB, bad), "Choose the periods again.")


@t
def a_change_lists_kept_added_and_gone():
    fresh()
    r = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA), dict(key=K5, relief=SAM)])
    p = plan(r["id"], ["2026-10-13", "2026-10-16"])
    assert keys(p["kept"]) == [K2, K5, K8] and keys(p["added"]) == [KF] and p["gone"] == [], p
    assert p["dates"] == ["2026-10-13", "2026-10-16"] and p["periods"] is None and p["earlier"] == 0 and p["unchanged"] is False, p
    f = p["added"][0]
    assert f["date"] == "2026-10-16" and f["needed"] is True and f["not_needed"] is None and f["relief"] is None and f["relief_by"] is None, f
    assert f["work"] == dict(text="", link="", files=[]) and "stopped" not in f and "_ask" not in f and "backup_cover" not in f, f
    p = plan(r["id"], ["2026-10-13"], [5, 11])
    assert keys(p["kept"]) == [K5, K8] and p["added"] == [] and keys(p["gone"]) == [K2], p
    assert p["dates"] == ["2026-10-13"] and p["periods"] == [5, 11] and p["unchanged"] is False, p
    assert p["gone"][0]["relief"] == MAYA, "the plan lists the lesson as the record has it"
    p = plan(r["id"], ["2026-10-13"])
    assert p["unchanged"] is True and keys(p["kept"]) == [K2, K5, K8] and p["added"] == p["gone"] == [], p
    assert AB.load(r["id"]) == json.loads(json.dumps(r)), "nothing written"


@t
def saving_keeps_the_cover_of_a_kept_lesson_and_ends_a_dropped_one():
    fresh()
    r = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA), dict(key=K5, relief=SAM)])
    k5 = AB._lesson(r, K5)
    r2, p = change(r["id"], ["2026-10-13"], [5, 11], by=GRACE, shown=dict(added=[], gone=[K2]))
    assert keys(r2["lessons"]) == [K5, K8] and keys(p["gone"]) == [K2], r2
    x = AB._lesson(r2, K5)
    assert x["relief"] == SAM and x["approved"] == k5["approved"] and x["sent_out"] == k5["sent_out"] and x["history"] == k5["history"], x
    g = r2["gone"][0]
    assert g["key"] == K2 and g["gone"]["why"] == AB.CHANGED_WHY and g["gone"]["at"] == NOW and "work" not in g, g
    assert g["relief"] is None and g["approved"] is None and g["sent_out"] is None, g
    assert g["history"][-1] == dict(what="dropped", who=MAYA, by=GRACE, at=NOW, why=AB.CHANGED_WHY), g["history"]
    assert r2["changes"] == [dict(at=NOW, by=GRACE, why="", dates=["2026-10-13"], periods=[5, 11], before=dict(dates=["2026-10-13"], periods=None),
                                  added=[], gone=[K2], again=False, chosen=dict(dates=["2026-10-13"], periods=[5, 11]),
                                  added_needed=[], gone_needed=[K2])], r2["changes"]
    assert r2["changed_at"] == NOW and r2["dates"] == ["2026-10-13"] and r2["periods"] == [5, 11], r2
    same(r2, r["id"])
    r3, p = change(r["id"], ["2026-10-13", "2026-10-16"], [0, 1], by=GRACE, why="  Only the first two now  ")
    assert keys(r3["lessons"]) == [KF] and r3["changes"][-1]["why"] == "Only the first two now" and keys(p["gone"]) == [K5, K8], r3
    assert keys(r3["gone"]) == [K2, K5], "a lesson with nothing to keep (K8: not needed, no relief) is not listed in gone"
    assert r3["gone"][-1]["gone"]["why"] == "Only the first two now" and r3["gone"][-1]["history"][-1]["why"] == "Only the first two now", r3["gone"]
    assert r3["changes"][-1]["before"] == dict(dates=["2026-10-13"], periods=[5, 11]) and r3["changes"][-1]["added"] == [KF], r3["changes"]
    assert r3["changes"][-1]["added_needed"] == [KF] and r3["changes"][-1]["gone_needed"] == [K5], "K8 needed no relief: it is not counted"
    assert r3["changes"][-1]["chosen"] == dict(dates=["2026-10-13", "2026-10-16"], periods=[0, 1]), r3["changes"]
    assert r3["dates"] == ["2026-10-13", "2026-10-16"] and r3["periods"] == [0, 1], "the dates are the choice's, though no lesson of 13 Oct is left"
    same(r3, r["id"])


@t
def a_dropped_lesson_loses_its_work_files():
    fresh()
    from relief import files as RF
    r = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA)])
    f2 = RF.save(r["id"], "a.pdf", b"%PDF-1.4 a")
    f5 = RF.save(r["id"], "b.pdf", b"%PDF-1.4 b")
    AB.set_work(r["id"], K2, dict(text="Read", link="", files=[f2], known=[]), EVE)
    AB.set_work(r["id"], K5, dict(text="Do", link="", files=[f5], known=[]), EVE)
    r2, _ = change(r["id"], ["2026-10-13"], [5, 11], by=GRACE)
    assert not RF.path(r["id"], f2["id"]) and RF.path(r["id"], f5["id"]), "the dropped lesson's file goes, a kept one's stays"
    assert [f["id"] for f in AB._lesson(r2, K5)["work"]["files"]] == [f5["id"]], r2


@t
def an_added_lesson_asks_a_planned_teacher_to_acknowledge_again():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA)])["id"]
    AB.acknowledge(i, EVE)
    r, _ = change(i, ["2026-10-13", "2026-10-16"], by=GRACE)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is True and keys(r["lessons"]) == [K2, K5, K8, KF], r
    AB.acknowledge(i, EVE)
    r, _ = change(i, ["2026-10-13"], by=GRACE)
    assert r["acknowledged"] and r["changes"][-1]["again"] is False, "only taking lessons away keeps the acknowledgement"
    r, _ = change(i, ["2026-10-13", "2026-10-16"], by=EVE)
    assert r["acknowledged"] and r["changes"][-1]["again"] is False, "the teacher adding a date herself keeps it"
    r, _ = change(i, ["2026-10-16"], by=TEAMER, team=True)
    assert r["acknowledged"] and keys(r["lessons"]) == [KF], r
    r, _ = change(i, ["2026-10-13"], [5, 11], by=TEAMER, team=True)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is True, "the relief team adding a needed lesson asks again"
    r, _ = change(i, ["2026-10-13", "2026-10-16"], by=GRACE)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is False, "not acknowledged since: it does not ask again"
    fresh()
    n = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA)])["id"]      # planned, never acknowledged
    r, _ = change(n, ["2026-10-13", "2026-10-16"], by=GRACE)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is False and keys(r["lessons"]) == [K2, K5, K8, KF], r
    fresh()
    a = absent()["id"]                                   # an asked record never gains or loses acknowledged
    r, _ = change(a, ["2026-10-13", "2026-10-16"], by=EVE)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is False, r
    r, _ = change(a, ["2026-10-16"], by=TEAMER, team=True)
    assert r["acknowledged"] is None and r["changes"][-1]["again"] is False, r


@t
def a_started_lesson_is_never_dropped():
    fresh()
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-13T10:00:00+08:00"
        i = absent()["id"]
        p = plan(i, ["2026-10-13"], [8, 11])
        assert keys(p["kept"]) == [K2, K8] and keys(p["gone"]) == [K5] and p["added"] == [], p        # K2 began at 09:00, K5 begins 10:30
        assert p["dates"] == ["2026-10-13"] and p["periods"] == [8, 11] and p["earlier"] == 0, p
        r, _ = change(i, ["2026-10-13"], [8, 11])
        assert keys(r["lessons"]) == [K2, K8] and r["periods"] == [8, 11], "the started lesson stays though it is outside the new periods"
        fresh()
        i = absent(dates=("2026-10-13", "2026-10-16"))["id"]
        LS.today = lambda: D16
        AB._now = lambda: "2026-10-16T07:00:00+08:00"
        for dates, periods in ((["2026-10-16"], None), (["2026-10-16"], [0, 0]), (["2026-10-16"], [0, 11])):
            p = plan(i, dates, periods)
            assert p["earlier"] == 3 and keys(p["kept"]) == [KF] and p["gone"] == [] and p["dates"] == ["2026-10-13", "2026-10-16"], p
        refuses(AB.NO_LESSONS, lambda: change(i, ["2026-10-16"], [5, 11]))
        refuses("Choose up to 20 school days, today or later.", lambda: change(i, ["2026-10-13"]))
        AB._now = lambda: "2026-10-16T08:10:00+08:00"          # KF has begun: it stays outside the new periods, and is something to cover
        p = plan(i, ["2026-10-16"], [5, 11])
        assert p["earlier"] == 3 and keys(p["kept"]) == [KF] and p["gone"] == [] and p["dates"] == ["2026-10-13", "2026-10-16"] and p["periods"] == [5, 11], p
        old = dict(AB.load(i)); old["dates"] = ["2026-10-13"]
        refuses(AB.PAST_ABSENCE, lambda: AB.plan_change(old, dict(dates=["2026-10-16"], periods=None), PUB, AB.all_records(), None, FL._when(AB._now())))
    finally:
        LS.today, AB._now = old_today, old_now


@t
def every_earlier_date_stays():
    fresh()
    i = absent(dates=("2026-10-13",))["id"]
    r = AB.load(i); r["dates"] = ["2026-10-09", "2026-10-13"]; AB._save(r)      # Fri 9 Oct: a day before today with no lesson (a duty only)
    p = plan(i, ["2026-10-13"])
    assert p["unchanged"] is True and p["dates"] == ["2026-10-09", "2026-10-13"] and p["earlier"] == 0, p
    refuses(AB.NOTHING, lambda: change(i, ["2026-10-13"]))
    p = plan(i, ["2026-10-16"])
    assert p["dates"] == ["2026-10-09", "2026-10-16"] and keys(p["gone"]) == [K2, K5, K8] and keys(p["added"]) == [KF], p
    r, _ = change(i, ["2026-10-13", "2026-10-16"])
    assert r["dates"] == ["2026-10-09", "2026-10-13", "2026-10-16"] and r["changes"][-1]["before"]["dates"] == ["2026-10-09", "2026-10-13"], r
    same(r, i)


@t
def a_change_is_refused_as_a_new_request_is():
    fresh()
    lessons16 = [dict(x, date=x["date"].isoformat()) for x in LS.on_date(PUB, CAL, EVE, D16)]
    b = AB.from_exams(EVE, lessons16, dict(id="s1", kind="exam"), "Exams committee", "Invigilating: X", None)
    refuses(AB.BACKUP, lambda: change(b["id"], ["2026-10-13", "2026-10-16"]))
    refuses(AB.BACKUP, lambda: AB.plan_change(AB.load(b["id"]), dict(dates=["2026-10-16"], periods=None), PUB, AB.all_records(), None, FL._when(NOW)))
    fresh()
    i = absent()["id"]
    refuses(AB.NOT_YOURS, lambda: change(i, ["2026-10-16"], by=SAM))
    refuses(AB.NOTHING, lambda: change(i, ["2026-10-13"]))
    refuses(AB.NOTHING, lambda: change(i, ["2026-10-13"], None, by=GRACE, team=True, why="x"))
    refuses(AB.LOOKED, lambda: change(i, ["2026-10-13", "2026-10-16"], shown=dict(added=[], gone=[])))
    refuses(AB.LOOKED, lambda: change(i, ["2026-10-13"], [5, 11], shown=dict(added=[], gone=[K5])))
    refuses("Fri 23 Oct is not a school day in the calendar.", lambda: change(i, ["2026-10-13", "2026-10-23"]))
    refuses("Choose up to 20 school days, today or later.", lambda: change(i, []))
    refuses("Choose up to 20 school days, today or later.", lambda: change(i, ["2026-10-09"]))
    refuses("Choose the periods again.", lambda: change(i, ["2026-10-13"], [3, 1]))
    refuses(AB.WHY_LONG, lambda: change(i, ["2026-10-16"], why="x" * 201))
    refuses(AB.WRONG, lambda: AB.change(i, "nope", EVE, PUB))
    refuses(AB.NO_LESSONS, lambda: change(i, ["2026-10-13"], [11, 11]))
    other = absent(by=GRACE, dates=("2026-10-16",))
    refuses(f"{GRACE} has already sent an absence for {EVE} on Fri 16 Oct.", lambda: change(i, ["2026-10-13", "2026-10-16"]))
    assert keys(plan(i, ["2026-10-13", "2026-10-16"], records=[x for x in AB.all_records() if x["id"] != other["id"]])["added"]) == [KF]
    r, p = change(i, ["2026-10-13"], [5, 11], by=TEAMER, team=True, why="x" * 200, shown=dict(added=[], gone=[K2]))
    assert keys(r["lessons"]) == [K5, K8] and r["changes"][-1]["by"] == TEAMER and r["changes"][-1]["why"] == "x" * 200, r
    same(r, i)
    AB.cancel(i, "Back at school", EVE)
    refuses(AB.CANCELLED, lambda: change(i, ["2026-10-13"]))


@t
def an_added_lesson_held_by_a_backup_moves_in():
    fresh()
    lessons16 = [dict(x, date=x["date"].isoformat()) for x in LS.on_date(PUB, CAL, EVE, D16)]
    b = AB.from_exams(EVE, lessons16, dict(id="s1", kind="exam"), "Exams committee", "Invigilating: X", None)
    AB.choose(b["id"], KF, SAM, GRACE, PUB)
    y = AB._lesson(AB.load(b["id"]), KF)
    assert y["relief"] == SAM and y["approved"], y
    i = absent()["id"]
    p = plan(i, ["2026-10-13", "2026-10-16"])
    assert keys(p["added"]) == [KF] and p["added"][0]["backup_cover"] == dict(relief=SAM, state="approved", named=True), p["added"]
    r, p = change(i, ["2026-10-13", "2026-10-16"])
    x = AB._lesson(r, KF)
    assert "backup_cover" not in x and p["added"][0]["backup_cover"] == dict(relief=SAM, state="approved", named=True), "the plan's word is never saved"
    assert keys(p["added"]) == [KF] and x["relief"] == SAM and x["approved"] == y["approved"] and x["sent_out"] == y["sent_out"], x
    assert x["history"] == y["history"], x
    o = AB.load(b["id"])
    assert o["cancelled"] == dict(at=NOW, by="app", why="Moved to Ms Evelyn Koh's own absence."), o["cancelled"]
    assert o["lessons"] == [], o
    same(r, i)


@t
def a_backup_with_more_lessons_keeps_the_others():
    fresh()
    lessons = [dict(x, date=x["date"].isoformat()) for d in (D13, D16) for x in LS.on_date(PUB, CAL, EVE, d)]
    b = AB.from_exams(EVE, lessons, dict(id="s1", kind="exam"), "Exams committee", "Invigilating: X", None)
    i = absent(dates=("2026-10-16",))["id"]           # her own absence of Fri took KF over already
    assert keys(AB.load(b["id"])["lessons"]) == [K2, K5, K8], AB.load(b["id"])["lessons"]
    q = plan(i, ["2026-10-13", "2026-10-16"])
    assert [x.get("backup_cover") for x in q["added"]] == [dict(relief=None, state="open", named=False), dict(relief=None, state="open", named=False), None], q["added"]
    r, p = change(i, ["2026-10-13", "2026-10-16"], [0, 4])
    o = AB.load(b["id"])
    assert keys(p["added"]) == [K2] and keys(r["lessons"]) == [K2, KF], r
    assert o["cancelled"] is None and keys(o["lessons"]) == [K5, K8] and o["dates"] == ["2026-10-13"] and o["periods"] == [5, 8], o


@t
def a_shared_lesson_added_is_not_needed_while_the_co_teacher_is_there():
    fresh()
    i = absent(dates=("2026-10-16",))["id"]
    r, p = change(i, ["2026-10-13", "2026-10-16"])
    assert keys(p["added"]) == [K2, K5, K8], p
    x = AB._lesson(r, K8)
    assert x["needed"] is False and x["not_needed"] == dict(by="app", why="Mr Busy Chan is there") and x["others"] == [BUSY], x
    assert AB._lesson(r, K2)["needed"] is True and AB._lesson(r, K2)["not_needed"] is None
    assert keys(r["lessons"]) == [K2, K5, K8, KF] and r["dates"] == ["2026-10-13", "2026-10-16"] and r["periods"] is None, r


@t
def a_request_moved_onto_shared_lessons_asks_for_relief_anyway():
    """I1: the only lesson the change brings in is shared with a co-teacher who is there: without a tick nothing is left to cover
    (blocked: the preview still lists it); ticked "Ask for relief anyway" (ask) it is needed, counted and saved"""
    fresh()
    i = absent(dates=("2026-10-16",))["id"]
    p = plan(i, ["2026-10-13"], [8, 8])
    assert keys(p["added"]) == [K8] and keys(p["gone"]) == [KF] and p["blocked"] == AB.SHARED_ONLY and p["added"][0]["needed"] is False, p
    assert "Ask for relief anyway" in AB.SHARED_ONLY
    refuses(AB.SHARED_ONLY, lambda: change(i, ["2026-10-13"], [8, 8]))
    got = AB.plan_change(AB.load(i), dict(dates=["2026-10-13"], periods=[8, 8], ask=[K8]), PUB, AB.all_records(), None, FL._when(AB._now()))
    assert got["blocked"] == "" and got["added"][0]["needed"] is True and got["added"][0]["not_needed"] is None, got
    refuses(AB.WRONG, lambda: AB.change(i, dict(dates=["2026-10-13"], periods=[8, 8], ask="K8"), EVE, PUB))
    r, _ = AB.change(i, dict(dates=["2026-10-13"], periods=[8, 8], ask=[K8, "not a lesson of it"]), EVE, PUB)
    x = AB._lesson(r, K8)
    assert x["needed"] is True and x["not_needed"] is None and keys(r["lessons"]) == [K8], r
    assert r["changes"][-1]["added_needed"] == [K8] and r["changes"][-1]["gone_needed"] == [KF], r["changes"]
    same(r, i)
    fresh()                                                       # a tick on a lesson of another, needed anyway: as it was
    i = absent(dates=("2026-10-16",))["id"]
    r, _ = AB.change(i, dict(dates=["2026-10-13", "2026-10-16"], periods=None, ask=[K8]), GRACE, PUB, team=True)
    assert [AB._lesson(r, k)["needed"] for k in (K2, K5, K8)] == [True, True, True], r
    fresh()                                                       # not ticked: it comes in not needed, and the app's mark may be undone
    i = absent(dates=("2026-10-16",))["id"]
    r, _ = change(i, ["2026-10-13", "2026-10-16"])
    assert AB._lesson(r, K8)["not_needed"]["by"] == "app" and r["changes"][-1]["added_needed"] == [K2, K5], r["changes"]
    r = AB.needed_again(i, K8, TEAMER, team=True)
    assert AB._lesson(r, K8)["needed"] is True and AB._lesson(r, K8)["not_needed"] is None

@t
def the_change_keeps_what_was_chosen():
    """I2: a request cut back today keeps today in its dates for the lesson under way; the change keeps the dates and periods
    chosen, and planning from them changes nothing"""
    fresh()
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-13T09:10:00+08:00"             # K2 (09:00) is under way
        i = absent(dates=("2026-10-13", "2026-10-16"))["id"]
        r, _ = change(i, ["2026-10-16"], why="Back after this lesson")
        assert keys(r["lessons"]) == [K2, KF] and r["dates"] == ["2026-10-13", "2026-10-16"] and r["periods"] is None, r
        ch = r["changes"][-1]
        assert ch["chosen"] == dict(dates=["2026-10-16"], periods=None) and ch["dates"] == ["2026-10-13", "2026-10-16"], ch
        p = plan(i, ch["chosen"]["dates"], ch["chosen"]["periods"])
        assert p["unchanged"] is True and p["added"] == p["gone"] == [], p
        p = plan(i, r["dates"], r["periods"])
        assert keys(p["added"]) == [K5, K8], "from the record's own dates, today's dropped lessons would come back"
        refuses(AB.NOTHING, lambda: change(i, ch["chosen"]["dates"], ch["chosen"]["periods"]))
    finally:
        LS.today, AB._now = old_today, old_now

@t
def a_lesson_that_is_over_is_not_marked():
    """M4: Relief not needed and Needed again are refused once the lesson's last period has ended; under way, they are not"""
    fresh()
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-12T16:00:00+08:00"
        i = absent()["id"]
        AB._now = lambda: "2026-10-13T10:45:00+08:00"             # K2 (09:00 to 10:30) is over, K5 (10:30) under way, K8 (12:00) to come
        now = FL._when(AB._now())
        x2, x5, x8 = (AB._lesson(AB.load(i), k) for k in (K2, K5, K8))
        assert [AB._over(PUB, x, now) for x in (x2, x5, x8)] == [True, False, False]
        assert AB._over(PUB, dict(x5, date="2026-10-12"), now) and not AB._over(PUB, dict(x5, date="2026-10-14"), now)
        refuses(AB.OVER, lambda: AB.not_needed(i, K2, "", EVE, pub=PUB))
        refuses(AB.OVER, lambda: AB.not_needed(i, K2, "", TEAMER, team=True, pub=PUB))
        assert AB.OVER == "This lesson is over."
        r = AB.not_needed(i, K5, "", TEAMER, team=True, pub=PUB)
        assert AB._lesson(r, K5)["needed"] is False
        r = AB.needed_again(i, K5, TEAMER, team=True, pub=PUB)
        assert AB._lesson(r, K5)["needed"] is True
        AB.not_needed(i, K5, "", TEAMER, team=True, pub=PUB)
        AB._now = lambda: "2026-10-13T11:30:00+08:00"             # K5 has ended (11:30)
        refuses(AB.OVER, lambda: AB.needed_again(i, K5, TEAMER, team=True, pub=PUB))
        refuses(AB.OVER, lambda: AB.not_needed(i, K5, "", EVE, pub=PUB))
    finally:
        LS.today, AB._now = old_today, old_now


@t
def the_old_gone_still_writes_app():
    fresh()
    r = absent(by=GRACE, lessons=[dict(key=K2, relief=MAYA)])
    x = AB._lesson(r, K2)
    AB._gone(r, x, "The duty changed.")
    assert r["gone"][0]["history"][-1]["by"] == "app" and r["gone"][0]["gone"]["why"] == "The duty changed.", r["gone"]


# ---- Task 3: the routes to preview and save a change, and their plain lines ----
import access, history as H  # noqa: E402
from relief import cover as CV  # noqa: E402
from relief import web as W  # noqa: E402
# who plans and who is on the team: the accounts. Grace is a school leader (relief.plan); Mr Team Lee has the Relief team extra
AP.update(lambda d: d["people"].update({GRACE: dict(group="leader"), TEAMER: dict(extras=dict(relief=True, exams=None, admin=False))}))
def standing():
    """Ms Grace Wong is everyone's reporting officer and a chosen head of every department (relief/heads.py)"""
    AP.update(lambda d: [d["people"].setdefault(r["name"], {}).update(ro=GRACE) for r in ROWS if r["name"] != GRACE])
    store.write_json(RS.PATH, dict(store.read_json(RS.PATH, {}), heads={d: [GRACE] for r in ROWS for d in (r.get("dept"), r.get("dept2")) if d}))
standing()
SIGN_IN = "Please sign in again."
NOT_OPEN = "This absence is not yours to open."          # web.NOT_YOURS: _record, for someone who may not open the absence at all

def ok(r, code=200):
    assert r.status_code == code, (r.status_code, r.get_data(as_text=True)[:400])
    return r.get_json()

def no(r, code, text):
    assert r.status_code == code, (code, r.status_code, r.get_data(as_text=True)[:400])
    assert r.get_json() == {"error": text}, r.get_json()

def staff(name):
    """a client signed in by name with the person's own code"""
    c = A.app.test_client()
    r = c.post("/login", data={"code": access.staff_code(name)}); assert r.status_code == 302, (name, r.status_code)
    return c

def notes():
    """every relief history entry so far, oldest first: (what, who, text)"""
    return [(e["what"], e["who"], e["text"]) for e in reversed(H.read(kinds=["relief"], limit=2000)) if e.get("where") == "Relief"]

def rt(f):
    """a route test: the published timetable is PUB"""
    old = store.published; store.published = lambda: PUB
    try: return t(f)
    finally: store.published = old

def preview_url(i): return f"/api/relief/absences/{i}/change/preview"
def save_url(i): return f"/api/relief/absences/{i}/change"

def preview(c, i, dates, periods=None, code=200):
    """POST the preview; checks it wrote nothing -> the answer"""
    before = snap()
    got = c.post(preview_url(i), json=dict(dates=list(dates), periods=periods))
    assert snap() == before, "the preview wrote something"
    return ok(got, code)

def lines(got, kind): return [x["line"] for x in got[kind]]
def shown(got): return dict(added=keys(got["added"]), gone=keys(got["gone"]))

@rt
def the_preview_says_what_each_lesson_does():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]           # a head's choice: approved and sent out at once
    x5 = AB._lesson(AB.load(i), K5)
    assert x5["approved"] and CV.sent_out(x5), x5
    got = preview(staff(GRACE), i, ["2026-10-13", "2026-10-16"], [5, 11])
    assert set(got) == {"kept", "added", "gone", "earlier", "dates", "periods", "unchanged", "blocked", "day_periods"} and got["blocked"] == "", got
    assert lines(got, "kept") == ["Mr Sam Tan stays (approved)", "relief not needed"], got["kept"]     # K8: Mr Busy Chan is there
    assert keys(got["kept"]) == [K5, K8] and got["added"] == [] and keys(got["gone"]) == [K2], got
    assert lines(got, "gone") == ["nobody was approved yet"], got["gone"]
    assert got["kept"][0] == dict(key=K5, date="2026-10-13", p=5, n=2, title="1A Science", periods="P6–P7", line="Mr Sam Tan stays (approved)"), got["kept"][0]
    assert got["gone"][0] == dict(key=K2, date="2026-10-13", p=2, n=3, title="1C Science", periods="P3–P5", line="nobody was approved yet"), got["gone"][0]
    assert got["dates"] == ["2026-10-13", "2026-10-16"] and got["periods"] == [5, 11] and got["earlier"] == 0 and got["unchanged"] is False, got
    assert len(got["day_periods"]) == 12 and got["day_periods"][0] == dict(p=0, start="08:00", end="08:30"), got["day_periods"]
    got = preview(staff(GRACE), i, ["2026-10-13", "2026-10-16"])
    assert lines(got, "added") == ["a relief teacher will be picked"] and keys(got["added"]) == [KF], got["added"]
    assert got["added"][0]["title"] == "1A Art" and got["added"][0]["periods"] == "P1–P2" and got["added"][0]["date"] == "2026-10-16", got["added"]
    got = preview(staff(GRACE), i, ["2026-10-13"])
    assert got["unchanged"] is True and got["added"] == got["gone"] == [], got
    before = snap()
    no(staff(GRACE).post(preview_url(i), json=dict(dates=[], periods=None)), 400, "Choose up to 20 school days, today or later.")
    no(staff(GRACE).post(preview_url(i), json=dict(dates=["2026-10-13"], periods=[3, 1])), 400, "Choose the periods again.")
    no(staff(GRACE).post(preview_url(i), data="nope", content_type="text/plain"), 400, "Choose up to 20 school days, today or later.")
    assert snap() == before, "a refused preview wrote something"

@rt
def an_added_shared_lesson_says_who_is_there():
    fresh()
    i = absent(dates=("2026-10-16",))["id"]
    got = preview(staff(EVE), i, ["2026-10-13", "2026-10-16"])
    assert lines(got, "added") == ["a relief teacher will be picked", "a relief teacher will be picked", "Mr Busy Chan is there: no relief needed"], got["added"]
    assert keys(got["added"]) == [K2, K5, K8], got["added"]

@rt
def the_absent_teacher_alone_sees_no_name_before_it_is_sent_out():
    fresh()
    i = absent_waiting(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]
    eve = staff(EVE); CV.approve(i, K5, SAM, TEAMER, PUB, ST)
    got = preview(eve, i, ["2026-10-13", "2026-10-16"], [5, 11])
    assert lines(got, "kept") == ["a relief teacher stays (approved)", "relief not needed"] and SAM not in json.dumps(got), "no name anywhere in the answer"
    CV.send_out(i, K5, SAM, TEAMER, PUB, ST)
    got = preview(eve, i, ["2026-10-13", "2026-10-16"], [5, 11])
    assert lines(got, "kept") == ["Mr Sam Tan stays (approved)", "relief not needed"], got["kept"]
    got = preview(eve, i, ["2026-10-13"], [0, 4])                              # K5 goes: its relief has reached Mr Sam Tan
    assert lines(got, "gone") == ["Mr Sam Tan is told the relief is no longer needed", "relief was not needed"], got["gone"]     # K8: Mr Busy Chan is there
    assert lines(preview(staff(GRACE), i, ["2026-10-13"], [0, 4]), "gone")[0] == "Mr Sam Tan is told the relief is no longer needed"
    CV.acknowledge(i, K5, SAM)
    got = preview(eve, i, ["2026-10-13", "2026-10-16"], [5, 11])
    assert lines(got, "kept") == ["Mr Sam Tan stays (acknowledged)", "relief not needed"], got["kept"]
    assert lines(preview(eve, i, ["2026-10-13"], [0, 4]), "gone")[0] == "Mr Sam Tan is told the relief is no longer needed"

@rt
def every_kind_of_line_reads_as_it_should():
    fresh()
    i = absent_waiting(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]      # a choice waiting for the relief team
    grace, eve = staff(GRACE), staff(EVE)
    assert lines(preview(grace, i, ["2026-10-13"], [5, 11]), "kept")[0] == "Mr Sam Tan stays (waiting for approval)"
    assert lines(preview(grace, i, ["2026-10-13"], [0, 4]), "gone")[0] == "the waiting pick (Mr Sam Tan) ends"
    assert lines(preview(eve, i, ["2026-10-13"], [0, 4]), "gone")[0] == "the waiting pick (a relief teacher) ends"
    CV.approve(i, K5, SAM, TEAMER, PUB, ST)                                          # approved, not sent out: not told yet
    assert lines(preview(grace, i, ["2026-10-13"], [5, 11]), "kept")[0] == "Mr Sam Tan stays (approved)"
    assert lines(preview(grace, i, ["2026-10-13"], [0, 4]), "gone")[0] == "Mr Sam Tan was approved, not told yet: the relief ends"
    assert lines(preview(eve, i, ["2026-10-13"], [0, 4]), "gone")[0] == "a relief teacher was approved, not told yet: the relief ends"
    CV.send_out(i, K5, SAM, TEAMER, PUB, ST)
    CV.ask_change(i, K5, "A parents' meeting", SAM)
    assert lines(preview(grace, i, ["2026-10-13"], [5, 11]), "kept")[0] == "Mr Sam Tan stays (asked to change)"
    assert lines(preview(eve, i, ["2026-10-13"], [5, 11]), "kept")[0] == "a relief teacher stays (asked to change)"
    AB.set_work(i, K5, dict(text="Read p.4", link="", files=[], known=[]), EVE)
    AB.set_work(i, K8, dict(text="Draw", link="", files=[], known=[]), EVE)        # K8 is not needed: its work is not mentioned
    assert lines(preview(grace, i, ["2026-10-13"], [5, 11]), "kept") == ["Mr Sam Tan stays (asked to change), the work set stays", "relief not needed"]
    assert lines(preview(grace, i, ["2026-10-13"], [5, 11]), "gone") == ["nobody was approved yet"]
    CV.split(i, K2, 3, TEAMER)
    CV.change(i, K2 + "#0", FLEX, TEAMER, PUB, ST)
    got = preview(grace, i, ["2026-10-13"], [0, 4])
    assert lines(got, "kept") == ["split into 2 parts: each keeps its relief teacher"], got["kept"]
    got = preview(grace, i, ["2026-10-13"], [5, 11])
    assert lines(got, "gone") == ["P3: Mr Flex Ng was approved, not told yet: the relief ends; P4–P5: nobody was approved yet"], got["gone"]
    CV.send_out(i, K2 + "#0", FLEX, TEAMER, PUB, ST)
    got = preview(grace, i, ["2026-10-13"], [5, 11])
    assert lines(got, "gone") == ["P3: Mr Flex Ng is told the relief is no longer needed; P4–P5: nobody was approved yet"], got["gone"]
    assert lines(preview(eve, i, ["2026-10-13"], [5, 11]), "gone") == ["P3: Mr Flex Ng is told the relief is no longer needed; P4–P5: nobody was approved yet"]
    # an exam or event stops a lesson
    class Stops:
        def stopped(s, x): return "5A is on Sec 1 Art Exam" if x.get("key") == K8 else ""
        def busy(s, *a): return False
        def duties(s, *a): return []
    old = W._links_or_none; W._links_or_none = lambda pub, cal: Stops()
    try: got = preview(grace, i, ["2026-10-13"], [5, 11])
    finally: W._links_or_none = old
    assert lines(got, "kept")[1] == "not happening: 5A is on Sec 1 Art Exam", got["kept"]
    # a lesson under way
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-13T10:45:00+08:00"                            # K5 (10:30) has begun
        got = preview(grace, i, ["2026-10-13"], [8, 11])                      # K2 and K5 have begun: they stay outside the new periods
        assert lines(got, "kept") == ["under way · split into 2 parts: each keeps its relief teacher",
                                      "under way · Mr Sam Tan stays (asked to change), the work set stays", "relief not needed"], got["kept"]
    finally: LS.today, AB._now = old_today, old_now

@rt
def an_added_lesson_held_by_a_backup_says_it_moves_in():
    fresh()
    lessons16 = [dict(x, date=x["date"].isoformat()) for x in LS.on_date(PUB, CAL, EVE, D16)]
    b = AB.from_exams(EVE, lessons16, dict(id="s1", kind="exam"), "Exams committee", "Invigilating: X", None)   # as an_added_lesson_held_by_a_backup_moves_in
    i = absent()["id"]
    team, eve = staff(TEAMER), staff(EVE)
    assert lines(preview(team, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover"]        # nobody chosen there yet
    AB.choose(b["id"], KF, SAM, GRACE, PUB)
    assert lines(preview(team, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with Mr Sam Tan (approved)"]
    assert lines(preview(eve, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with Mr Sam Tan (approved)"]
    CV.acknowledge(b["id"], KF, SAM)
    assert lines(preview(eve, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with Mr Sam Tan (acknowledged)"]
    CV.ask_change(b["id"], KF, "A parents' meeting", SAM)
    assert lines(preview(team, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with Mr Sam Tan (asked to change)"]
    assert lines(preview(eve, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with a relief teacher (asked to change)"]
    fresh()
    b = AB.from_exams(EVE, lessons16, dict(id="s1", kind="exam"), "Exams committee", "Invigilating: X", None)
    waiting_choice(b["id"], KF, SAM, GRACE)
    i = absent()["id"]
    assert lines(preview(team, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with Mr Sam Tan (waiting for approval)"]
    assert lines(preview(eve, i, ["2026-10-13", "2026-10-16"]), "added") == ["moves in from the exam or event cover with a relief teacher (waiting for approval)"]

@rt
def a_preview_reads_the_clock_once():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]
    grace, calls, old = staff(GRACE), [], AB._now
    AB._now = lambda: calls.append(1) or NOW
    try: got = preview(grace, i, ["2026-10-13", "2026-10-16"], [0, 6])
    finally: AB._now = old
    assert len(got["kept"]) == 2 and len(got["gone"]) == 1 and len(calls) == 1, (calls, got)

@rt
def saving_answers_the_record_and_writes_one_history_entry():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]
    grace, team = staff(GRACE), staff(TEAMER)
    seen_g = shown(preview(grace, i, ["2026-10-13"], [5, 11]))
    seen_t = shown(preview(team, i, ["2026-10-13"], [2, 6]))
    assert seen_g == dict(added=[], gone=[K2]) and seen_t == dict(added=[], gone=[K8]), (seen_g, seen_t)
    n = len(notes())
    got = ok(grace.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[5, 11], why="Back after the clinic", shown=seen_g)))
    assert keys(got["lessons"]) == [K5, K8] and got["periods"] == [5, 11] and got["id"] == i, got
    new = notes()[n:]
    assert [(w, who) for w, who, _ in new] == [("changed", GRACE)], new
    assert "changed to Tue 13 Oct (P6–P12): 0 added, 1 no longer needed" in new[0][2] and "clinic" not in new[0][2], new
    assert new[0][2] == f"Relief for {EVE} on Tue 13 Oct: changed to Tue 13 Oct (P6–P12): 0 added, 1 no longer needed", new
    before = snap()
    no(team.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[2, 6], why="", shown=seen_t)), 400, AB.LOOKED)   # the other saved first
    no(grace.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[5, 11], why="", shown=seen_g)), 400, AB.NOTHING)
    no(grace.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[8, 11], why="")), 400, AB.WRONG)                # no look: no save
    no(grace.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[8, 11], why="x" * 201, shown=dict(added=[], gone=[K5]))), 400, AB.WHY_LONG)
    assert snap() == before and len(notes()) == n + 1, "a refused save wrote nothing"
    got = ok(team.post(save_url(i), json=dict(dates=["2026-10-13", "2026-10-16"], periods=None, why="", shown=dict(added=sorted([K2, KF]), gone=[]))))
    assert keys(got["lessons"]) == [K2, K5, K8, KF], got
    assert notes()[-1] == ("changed", TEAMER, f"Relief for {EVE} on Tue 13 Oct, Fri 16 Oct: changed to Tue 13 Oct, Fri 16 Oct (whole day): 2 added, 0 no longer needed"), notes()[-1]

@rt
def the_absent_teacher_gets_her_own_view_from_a_save():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)], remarks="Quiet please")["id"]
    eve = staff(EVE)
    got = ok(eve.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[5, 11], why="", shown=shown(preview(eve, i, ["2026-10-13"], [5, 11])))))
    assert "remarks" not in got and next(x for x in got["lessons"] if x["key"] == K5)["relief"] == SAM, got     # as _out sends it to her (a head's choice is sent out at once)

@rt
def who_may_preview_and_save():
    fresh()
    i = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)])["id"]
    a = absent(teacher=RUTH)["id"]                                               # asked by Ms Ruth Goh herself
    body = dict(dates=["2026-10-13"], periods=[5, 11], why="", shown=dict(added=[], gone=[K2]))
    before = snap()
    sam, grace = staff(SAM), staff(GRACE)
    for url in (preview_url(i), save_url(i)):
        no(sam.post(url, json=body), 403, NOT_OPEN)                              # not hers to open at all
        no(A.app.test_client().post(url, json=body), 401, SIGN_IN)
    for url in (preview_url(a), save_url(a)):
        no(grace.post(url, json=dict(body, dates=["2026-10-13"], periods=[6, 11], shown=dict(added=[], gone=[KR2]))), 403, AB.NOT_YOURS)   # relief.plan opens it, may not change it
    no(staff(EVE).post(preview_url("abcdef123456"), json=body), 403, NOT_OPEN)
    no(grace.post(preview_url("abcdef123456"), json=body), 404, "That absence is not there any more.")
    assert snap() == before, "a refused call wrote something"
    team = staff(TEAMER)
    assert lines(preview(team, a, ["2026-10-13"], [6, 11]), "gone") == ["nobody was approved yet"]
    got = ok(team.post(save_url(a), json=dict(dates=["2026-10-13"], periods=[6, 11], why="", shown=dict(added=[], gone=[KR2]))))
    assert keys(got["lessons"]) == [KR6], got
    store.published = lambda: None
    no(team.post(preview_url(a), json=body), 409, "Publish the timetable first: relief reads the teachers from it.")


@rt
def a_shared_lesson_added_has_its_tick():
    """I1: an added lesson a co-teacher is there for is shared (the page's tick); with ask it is asked for anyway; a preview with
    nothing else to cover is blocked, not refused, so the tick can be given"""
    fresh()
    i = absent(dates=("2026-10-16",))["id"]
    eve = staff(EVE)
    got = preview(eve, i, ["2026-10-13", "2026-10-16"])
    k8 = next(x for x in got["added"] if x["key"] == K8)
    assert k8["shared"] is True and k8["asked"] is False and k8["line"] == "Mr Busy Chan is there: no relief needed", k8
    assert all("shared" not in x for x in got["added"] if x["key"] != K8) and got["blocked"] == "", got["added"]
    got = ok(eve.post(preview_url(i), json=dict(dates=["2026-10-13", "2026-10-16"], periods=None, ask=[K8])))
    k8 = next(x for x in got["added"] if x["key"] == K8)
    assert k8["asked"] is True and k8["line"] == "Mr Busy Chan is there · relief asked for anyway: a relief teacher will be picked", k8
    got = preview(eve, i, ["2026-10-13"], [8, 8])
    assert got["blocked"] == AB.SHARED_ONLY and keys(got["added"]) == [K8] and keys(got["gone"]) == [KF], got
    no(eve.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[8, 8], why="", shown=shown(got))), 400, AB.SHARED_ONLY)
    got = ok(eve.post(save_url(i), json=dict(dates=["2026-10-13"], periods=[8, 8], why="", ask=[K8], shown=shown(got))))
    assert [(x["key"], x["needed"]) for x in got["lessons"]] == [(K8, True)], got["lessons"]

@rt
def an_added_lesson_of_today_under_way_or_over_says_so():
    """M5: a lesson the change adds that has begun is under way; one that has ended gets no relief teacher"""
    fresh()
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-12T16:00:00+08:00"
        i = absent(dates=("2026-10-16",))["id"]
        AB._now = lambda: "2026-10-13T10:45:00+08:00"             # K2 is over, K5 under way, K8 to come
        got = preview(staff(EVE), i, ["2026-10-13", "2026-10-16"])
        assert lines(got, "added") == ["already over: no relief teacher is picked", "under way · a relief teacher will be picked",
                                       "Mr Busy Chan is there: no relief needed"], got["added"]
    finally:
        LS.today, AB._now = old_today, old_now

@rt
def a_lesson_over_is_marked_so_and_refused():
    """M4: the record and Today's rows say a lesson is over; Relief not needed and Needed again on it are refused"""
    fresh()
    old_today, old_now = LS.today, AB._now
    try:
        LS.today = lambda: D13
        AB._now = lambda: "2026-10-12T16:00:00+08:00"
        i = absent()["id"]
        AB._now = lambda: "2026-10-13T10:45:00+08:00"
        team = staff(TEAMER)
        got = ok(team.get(f"/api/relief/absences/{i}"))
        assert [(x["key"], x["over"]) for x in got["lessons"]] == [(K2, True), (K5, False), (K8, False)], got["lessons"]
        rows = ok(team.get("/api/relief/today?date=2026-10-13"))["rows"]
        assert [(v["key"], v["over"]) for v in rows if v["id"] == i] == [(K2, True), (K5, False)], rows
        q = lambda k, what: f"/api/relief/absences/{i}/lessons/{k.replace('/', '%2F').replace(' ', '%20')}/{what}"
        before = snap()
        no(team.post(q(K2, "not-needed"), json=dict(why="")), 400, AB.OVER)
        no(staff(EVE).post(q(K2, "not-needed"), json=dict(why="")), 400, AB.OVER)
        assert snap() == before
        ok(team.post(q(K5, "not-needed"), json=dict(why="")))
        AB._now = lambda: "2026-10-13T11:30:00+08:00"
        no(team.post(q(K5, "needed"), json={}), 400, AB.OVER)
    finally:
        LS.today, AB._now = old_today, old_now


print(f"{COUNT} relief change tests passed")
