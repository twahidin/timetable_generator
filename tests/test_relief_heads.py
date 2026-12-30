"""Plain-assert tests for who submits and who assigns relief (relief/heads.py) and NTL: .venv/bin/python tests/test_relief_heads.py"""
import contextlib, datetime, os, secrets, shutil, sys, tempfile, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, history as H, store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, cover as CV, fill as FL, heads as HD, lessons as LS, people as P, settings as RS  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    shutil.rmtree(os.path.join(DATA, "relief", "absences"), ignore_errors=True)
    f(); COUNT += 1
    return f

def refused(f, text):
    try: f()
    except ValueError as e: assert str(e) == text, str(e); return
    raise AssertionError("not refused")

# made-up people. Science: Ann and Ben are its two heads; Dan is its HOD, not chosen. Maths: Cay is its one head. Eve teaches both;
# Rob, a head of nothing, is Eve's and Sam's reporting officer. Tim is on the relief team
ANN, BEN, CAY, DAN, EVE, ROB, SAM, TIM, FAY = "Ann Head", "Ben Head", "Cay Head", "Dan Hod", "Eve Teacher", "Rob Officer", "Sam Teacher", "Tim Team", "Fay Free"
DAYS = day_names(2)
TUE = next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Tue"))
WED = next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Wed"))
MON = next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Mon"))
CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")], holidays=[dict(start="2026-10-23", end="2026-10-23", name="Deepavali")])
def L(day, p, n, cls, subject, teacher): return dict(d=DAYS.index(day), p=p, n=n, classes=[cls], subject=subject, group="", teachers=[teacher], room="R1", level="Sec 1")
ROWS = [dict(name=EVE, dept="Science", dept2="Maths"), dict(name=DAN, dept="Science"), dict(name=SAM, dept="Science"), dict(name=ANN, dept="Science"), dict(name=BEN, dept="Science"),
        dict(name=CAY, dept="Maths"), dict(name=ROB, dept="Art"), dict(name=TIM, dept="Art"), dict(name=FAY, dept="Art")]
LESSONS = [L(TUE, 2, 2, "1C", "Science", EVE), L(TUE, 5, 2, "1A", "Science", EVE), L(WED, 1, 1, "1A", "Maths", EVE), L(MON, 8, 2, "1A", "Science", EVE),
           L(TUE, 3, 1, "2A", "Science", SAM), L(TUE, 4, 1, "2B", "Science", ANN), L(TUE, 7, 1, "2C", "Maths", CAY)]
PUB = P.fake_pub(ROWS, LESSONS)
PUB["model"]["school"].update(start_time="08:00", period_minutes=30)
PUB["model"]["NP"] = 12
PUB["model"]["setup"]["rules"] = []
LS.today = lambda: datetime.date(2026, 10, 12)          # Mon 12 Oct 2026
NOW = ["2026-10-12T09:00:00+08:00"]
AB._now = lambda: NOW[0]
A.store.published = lambda: PUB
AP.update(lambda d: d["people"].update({ANN: dict(group="hod", depts=["Science"]), BEN: dict(group="sh", depts=["Science"]), CAY: dict(group="hod", depts=["Maths"]), DAN: dict(group="hod", depts=["Science"]),
                                        ROB: dict(group="leader"), TIM: dict(extras=dict(relief=True)), EVE: dict(ro=ROB), SAM: dict(ro=ROB), ANN + " x": 3}))
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL, heads={"Science": [ANN, BEN], "Maths": [CAY]}))
TUE13, WED14, MON12 = "2026-10-13", "2026-10-14", "2026-10-12"
def key(who, p, iso=TUE13): return next(x["key"] for x in LS.on_date(PUB, CAL, who, datetime.date.fromisoformat(iso)) if x["p"] == p)
K2, K5, KW = key(EVE, 2), key(EVE, 5), key(EVE, 1, WED14)

def who(me, team=None): return HD.Who(PUB, RS.load(PUB), me, me == TIM if team is None else team)
def ask(teacher=EVE, dates=(TUE13,), by=None, lessons=(), **kw):
    d = dict(teacher=teacher, dates=list(dates), periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=ROB, lessons=list(lessons)); d.update(kw)
    return AB.new(d, PUB, by, "planned", may_choose=True) if by else AB.new(d, PUB, teacher, "asked")
def les(r, k): return next(x for x in AB.load(r["id"])["lessons"] if x["key"] == k)

@t
def who_submits_and_who_assigns():
    for me, absent, submits, assigns in ((ROB, EVE, True, False), (ANN, SAM, False, True), (DAN, SAM, False, False), (ANN, ANN, True, False), (BEN, ANN, False, True),
                                         (CAY, EVE, False, True), (CAY, SAM, False, False), (TIM, SAM, True, True), (TIM, TIM, True, True), (FAY, FAY, True, False)):
        w = who(me); assert (w.may_submit_for(absent), w.may_assign_for(absent)) == (submits, assigns), (me, absent)
    assert who(ANN).heads_for(EVE) == [ANN, BEN, CAY] and who(ANN).heads_for(ANN) == [BEN] and who(ANN).heads_for(FAY) == [] and who(ANN).heads_for("Nobody") == []
    assert who(ANN).departments == ["Science"] and who(DAN).departments == [] and who(ROB).reports == [EVE, SAM] and who(ANN).reports == []

@t
def only_a_request_before_its_day_is_the_heads():
    r = ask(); x = r["lessons"][0]; w = who(ANN)
    assert w.may_assign(r, x) and who(TIM).may_assign(r, x) and not who(DAN).may_assign(r, x)
    assert not w.may_assign(dict(r, exams="e1"), x) and who(TIM).may_assign(dict(r, exams="e1"), x), "a backup is the team's"
    assert not w.may_assign(r, dict(x, date=MON12)) and who(TIM).may_assign(r, dict(x, date=MON12)), "today is the team's"

@t
def a_department_with_no_heads_is_the_teams():
    s = dict(RS.load(PUB), heads={}); assert HD.Who(PUB, s, ANN, False).heads_for(SAM) == [] and not HD.Who(PUB, s, ANN, False).may_assign_for(SAM)

@t
def what_is_still_to_deal_with():
    r = ask(); st = RS.load(PUB)
    def left(k): rr = AB.load(r["id"]); return HD.unsettled(rr, next(x for x in rr["lessons"] if x["key"] == k), None)
    assert left(K2) and left(K5)
    CV.set_pick(r["id"], K2, dict(who=FAY, by="ai", reason="Free.", at=NOW[0]), PUB, st); assert left(K2), "a waiting pick is not somebody assigned"
    AB.choose(r["id"], K2, FAY, ANN, PUB); assert not left(K2)
    x = dict(les(r, K5), ntl=dict(by=ANN, at=NOW[0])); assert not HD.unsettled(AB.load(r["id"]), x, None)
    AB.set_self_study(r["id"], K5, TIM, team=True, pub=PUB); assert not left(K5)
    AB.needed_again(r["id"], K5, TIM, team=True, pub=PUB); assert left(K5)
    AB.not_needed(r["id"], K5, "", TIM, team=True, pub=PUB); assert not left(K5)
    AB.needed_again(r["id"], K5, TIM, team=True, pub=PUB)
    class Stops:
        def stopped(self, x): return "An exam"
    assert not HD.unsettled(AB.load(r["id"]), les(r, K5), Stops())
    AB.cancel(r["id"], "Back", EVE); assert not left(K5)

print(f"{COUNT} relief heads tests passed")
