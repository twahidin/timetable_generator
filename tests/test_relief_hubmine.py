"""Plain-assert tests for what the school's hub is told of one person's relief (relief/hubmine.py): .venv/bin/python tests/test_relief_hubmine.py"""
import contextlib, datetime, json, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA, KEY = tempfile.mkdtemp(), secrets.token_hex(20)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4), HUB_API_KEY=KEY)
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, cover as CV, fill as FL, hubmine as HM, lessons as LS, people as P, settings as RS  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

URL = "/api/hub/relief-mine"
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
COUNT = 0
def t(f):
    global COUNT
    shutil.rmtree(AB.DIR, ignore_errors=True)
    NOW[0] = MON9
    A.limiter = type(A.limiter)()
    f(); COUNT += 1
    return f

# made-up people, as in tests/test_relief_heads.py: Ann and Ben are the two heads of Science, Cay the one head of Maths; Dan is an HOD
# who was not chosen; Tim is on the relief team; Exe is an executive who does not teach, Off is switched off. Each one's hub id is h- and their first name
ANN, BEN, CAY, DAN, EVE, ROB, SAM, TIM, FAY, EXE, OFF = "Ann Head", "Ben Head", "Cay Head", "Dan Hod", "Eve Teacher", "Rob Officer", "Sam Teacher", "Tim Team", "Fay Free", "Exe Office", "Off Gone"
EVERYONE = (ANN, BEN, CAY, DAN, EVE, ROB, SAM, TIM, FAY, EXE, OFF)
DAYS = day_names(2)
def D(week, day): return next(d for d in DAYS if d.startswith(week) and d.split()[-1].startswith(day))
TUE, WED, MON, ODD_MON = D("Even", "Tue"), D("Even", "Wed"), D("Even", "Mon"), D("Odd", "Mon")
ODD_TUE = D("Odd", "Tue")
CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")], holidays=[dict(start="2026-10-23", end="2026-10-23", name="Deepavali")])
def L(day, p, n, cls, subject, teacher): return dict(d=DAYS.index(day), p=p, n=n, classes=[cls], subject=subject, group="", teachers=[teacher], room="R1", level="Sec 1")
ROWS = [dict(name=EVE, dept="Science", dept2="Maths"), dict(name=DAN, dept="Science"), dict(name=SAM, dept="Science"), dict(name=ANN, dept="Science"), dict(name=BEN, dept="Science"),
        dict(name=CAY, dept="Maths"), dict(name=ROB, dept="Art"), dict(name=TIM, dept="Art"), dict(name=FAY, dept="Art"), dict(name=EXE, dept="Office"), dict(name=OFF, dept="Art")]
LESSONS = [L(TUE, 2, 2, "1C", "Science", EVE), L(TUE, 5, 2, "1A", "Science", EVE), L(WED, 1, 1, "1A", "Maths", EVE), L(MON, 8, 2, "1A", "Science", EVE),
           L(TUE, 3, 1, "2A", "Science", SAM), L(TUE, 4, 1, "2B", "Science", ANN), L(TUE, 7, 1, "2C", "Maths", CAY),
           L(MON, 3, 1, "2A", "Science", SAM), L(MON, 5, 1, "2B", "Science", SAM), L(MON, 10, 1, "2D", "Science", SAM), L(ODD_MON, 2, 1, "2A", "Science", SAM),
           L(ODD_MON, 4, 1, "2B", "Science", SAM), L(ODD_TUE, 2, 1, "1C", "Science", EVE)]
PUB = P.fake_pub(ROWS, LESSONS)
PUB["model"]["school"].update(start_time="08:00", period_minutes=30)
PUB["model"]["NP"] = 12
PUB["model"]["setup"]["rules"] = []
MON9, MON12, TUE13, WED14 = "2026-10-12T09:00:00+08:00", "2026-10-12", "2026-10-13", "2026-10-14"
NOW = [MON9]
AB._now = lambda: NOW[0]
LS.today = lambda: datetime.datetime.fromisoformat(NOW[0]).date()
A.store.published = lambda: PUB
def hub_id(name): return "h-" + name.split()[0].lower()
def accounts(d):
    d["people"].update({ANN: dict(group="hod", depts=["Science"]), BEN: dict(group="sh", depts=["Science"]), CAY: dict(group="hod", depts=["Maths"]), DAN: dict(group="hod", depts=["Science"]),
                        ROB: dict(group="leader"), TIM: dict(extras=dict(relief=True)), EVE: dict(ro=ROB), SAM: dict(ro=ROB), FAY: {}, EXE: dict(group="executive"), OFF: dict(off=True)})
    for n in EVERYONE: d["people"][n]["hub"] = hub_id(n)
AP.update(accounts)
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
HEADS = {"Science": [ANN, BEN], "Maths": [CAY]}
store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))
def key(who, p, iso=TUE13): return next(x["key"] for x in LS.on_date(PUB, CAL, who, datetime.date.fromisoformat(iso)) if x["p"] == p)
K2, K5, KW = key(EVE, 2), key(EVE, 5), key(EVE, 1, WED14)

def ask(teacher=EVE, dates=(TUE13,), **kw):
    return AB.new(dict(dict(teacher=teacher, dates=list(dates), periods=None, reason="Medical", reason_text="A private reason", remarks="A private remark", reporting_officer=ROB, lessons=[]), **kw), PUB, teacher, "asked")
def pick(r, k, who=FAY): CV.set_pick(r["id"], k, dict(who=who, by="ai", reason="A private pick.", at=NOW[0]), PUB, RS.load(PUB))
def approve(r, k, who=FAY): pick(r, k, who); CV.approve(r["id"], k, who, TIM, PUB, RS.load(PUB))
def send(r, k, who=FAY): approve(r, k, who); CV.send_out(r["id"], k, who, TIM, PUB, RS.load(PUB))
def get(hub, headers=None): return A.app.test_client().get(URL + (f"?hub={hub}" if hub is not None else ""), headers={"X-Hub-Key": KEY} if headers is None else headers)
def mine(name):
    r = get(hub_id(name)); assert r.status_code == 200, (r.status_code, r.get_json())
    assert r.headers["Cache-Control"] == "private, no-store"
    return r.get_json()
def as_(name):
    c = A.app.test_client()
    with c.session_transaction() as q: q.update(who=name, via="code", n=AP.record(AP.load(), name)["n"])
    return c
@contextlib.contextmanager
def tim_is_a_head():
    """Tim, on the relief team, is the one head of Science too"""
    AP.update(lambda d: d["people"][TIM].update(group="sh", depts=["Science"])); store.write_json(RS.PATH, dict(calendar=CAL, heads={"Science": [TIM]}))
    try: yield
    finally: AP.update(lambda d: d["people"][TIM].update(group=None, depts=[])); store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))
def fixture(name):
    with open(os.path.join(FIXTURES, name)) as f: return json.load(f)

@t
def the_key_lets_the_hub_in_and_nothing_else():
    assert get(hub_id(EVE), {}).status_code == 401 and get(hub_id(EVE), {"X-Hub-Key": "no"}).status_code == 401
    assert as_(TIM).get(f"{URL}?hub={hub_id(EVE)}").status_code == 401 and get(hub_id(EVE)).status_code == 200

@t
def a_held_relief_is_not_told():
    r = ask(); approve(r, K2); assert mine(FAY)["covering"] == []
    NOW[0] = "2026-10-12T20:00:00+08:00"; CV.send_out(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert mine(FAY)["covering"] == []
    NOW[0] = "2026-10-13T06:44:00+08:00"; assert mine(FAY)["covering"] == []
    NOW[0] = "2026-10-13T06:45:00+08:00"; assert len(mine(FAY)["covering"]) == 1

@t
def a_row_holds_exactly_these_fields():
    r = ask(); send(r, K2); got = mine(FAY)
    assert got["covering"] == [dict(date=TUE13, start="09:00", end="10:00", lesson="1C Science", room="R1", relief_for=EVE, to_acknowledge=True)]
    assert set(got) == {"linked", "shows_relief", "covering", "to_plan", "today"} and "private" not in json.dumps(got) and "Medical" not in json.dumps(got)

@t
def todays_stay_and_later_ones_go_once_acknowledged():
    r = ask(dates=(MON12, TUE13)); k = key(EVE, 8, MON12); send(r, k); send(r, K2)
    assert [(v["date"], v["to_acknowledge"]) for v in mine(FAY)["covering"]] == [(MON12, True), (TUE13, True)]
    for ckey in (k, K2): CV.acknowledge(r["id"], ckey, FAY)
    assert [(v["date"], v["to_acknowledge"]) for v in mine(FAY)["covering"]] == [(MON12, False)]
    NOW[0] = "2026-10-13T09:00:00+08:00"; assert [v["date"] for v in mine(FAY)["covering"]] == [TUE13]

@t
def a_stopped_or_cancelled_lesson_is_left_out():
    class Stops:
        def stopped(self, x): return "An exam" if x["key"] == K2 else ""
    r = ask(); send(r, K2); was = FL._links
    assert len(mine(FAY)["covering"]) == 1 and mine(ANN)["to_plan"]["lessons"] == 1
    FL._links = lambda pub, cal: Stops()
    try: assert mine(FAY)["covering"] == []
    finally: FL._links = was
    AB.cancel(r["id"], "Back", EVE); assert mine(FAY)["covering"] == [] and mine(ANN)["to_plan"] == dict(lessons=0, nearest=None)

@t
def a_chosen_head_has_lessons_to_plan():
    r = ask(); assert mine(ANN)["to_plan"] == dict(lessons=2, nearest=TUE13)
    AB.choose(r["id"], K2, FAY, ANN, PUB); assert mine(ANN)["to_plan"] == dict(lessons=1, nearest=TUE13)
    rec = AB.load(r["id"]); next(x for x in rec["lessons"] if x["key"] == K5)["ntl"] = dict(by=ANN, at=NOW[0]); AB._save(rec)
    assert mine(ANN)["to_plan"] == dict(lessons=0, nearest=None), "left to the relief team"

@t
def nobody_else_has():
    ask()
    for n in (DAN, ROB, FAY, TIM): assert mine(n)["to_plan"] is None, n
    for n in (ANN, DAN, ROB, FAY): assert mine(n)["today"] is None, n

@t
def a_head_is_not_asked_to_plan_their_own():
    ask(teacher=ANN); assert mine(ANN)["to_plan"]["lessons"] == 0 and mine(BEN)["to_plan"]["lessons"] == 1

@t
def fifteen_days_on_is_not_counted():
    ask(dates=("2026-10-26", "2026-10-27")); got = mine(ANN)["to_plan"]; assert got == dict(lessons=1, nearest="2026-10-26"), got

def monday():
    """four covers today: one waiting, two open, one approved and not sent out"""
    r = ask(teacher=SAM, dates=(MON12,)); pick(r, key(SAM, 5, MON12)); approve(r, key(SAM, 10, MON12))
    return r, ask(dates=(MON12,))

@t
def the_team_sees_counts_and_no_names():
    monday(); got = mine(TIM)
    assert got["today"] == dict(date=MON12, waiting=1, open=2, unsent=1, left_today=0), got["today"]
    assert not any(n in json.dumps(got) for n in EVERYONE)

def same_as_the_page():
    page, got = as_(TIM).get("/api/relief/today").get_json(), mine(TIM)["today"]; c = page["counts"]
    assert got == dict(date=page["date"], waiting=c["waiting"] + c["change"], open=c["open"], unsent=c["unsent"], left_today=page["hours"]["today_left"]), (got, page["date"], c)
    return got

@t
def after_the_cut_off_the_counts_are_the_next_school_days():
    r = ask(teacher=SAM, dates=("2026-10-19",)); pick(r, key(SAM, 2, "2026-10-19"))
    NOW[0] = "2026-10-16T18:00:00+08:00"; assert same_as_the_page() == dict(date="2026-10-19", waiting=1, open=1, unsent=0, left_today=0)

@t
def a_request_to_change_is_waiting():
    r = ask(teacher=SAM, dates=(MON12,)); k = key(SAM, 10, MON12); send(r, k); CV.ask_change(r["id"], k, "A private reason", FAY)
    assert same_as_the_page()["waiting"] == 1 and mine(FAY)["covering"][0]["to_acknowledge"] is False and "private" not in json.dumps(mine(FAY))

@t
def a_lesson_still_open_today_is_not_lost():
    NOW[0] = "2026-10-12T12:55:00+08:00"; monday()
    store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS, times=dict(cut_off="12:30")))
    try: got = same_as_the_page(); assert got["date"] == TUE13 and got["left_today"] == 1, got
    finally: store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))

@t
def who_is_not_shown():
    nothing = dict(covering=[], to_plan=None, today=None)
    for n in (EXE, OFF): assert mine(n) == dict(linked=True, shows_relief=False, **nothing), n

@t
def an_unknown_hub_user_is_not_linked():
    none = dict(linked=False, shows_relief=False, covering=[], to_plan=None, today=None)
    for hub in ("h-nobody", "", None): assert get(hub).get_json() == none, hub
    AP.update(lambda d: d["people"].update({"Left School": dict(hub="h-left")})); assert get("h-left").get_json() == none, "no longer on the staff list"

@t
def what_cannot_be_read_is_an_error():
    r = ask(); send(r, K2)
    with open(os.path.join(AB.DIR, "bad.json"), "w") as f: f.write("{")
    assert get(hub_id(FAY)).status_code == 503
    os.remove(os.path.join(AB.DIR, "bad.json")); assert get(hub_id(FAY)).status_code == 200
    rec = AB.load(r["id"]); next(x for x in rec["lessons"] if x["key"] == K2)["sent_out"]["at"] = "yesterday"; AB._save(rec)
    assert get(hub_id(FAY)).status_code == 503, "a lesson that cannot be read is never passed over"
    AB._save(dict(rec, lessons=[None])); assert get(hub_id(ANN)).status_code == 503
    shutil.rmtree(AB.DIR)
    with open(AP.PATH) as f: was = f.read()
    try:
        with open(AP.PATH, "w") as f: f.write("{")
        assert get(hub_id(FAY)).status_code == 503
    finally:
        with open(AP.PATH, "w") as f: f.write(was)

@t
def damaged_relief_settings_are_an_error():
    """read as none at all they would say: no heads, and the usual times"""
    ask(); was = store.read_json(RS.PATH); assert mine(ANN)["to_plan"]["lessons"] == 2
    try:
        for text in ("{", "[]", ""):
            with open(RS.PATH, "w") as f: f.write(text)
            assert get(hub_id(ANN)).status_code == 503, text
        os.remove(RS.PATH); assert mine(ANN)["to_plan"] is None, "never saved yet: nobody is chosen"
    finally: store.write_json(RS.PATH, was)

@t
def a_damaged_relief_is_an_error_not_left_out():
    r = ask(); send(r, K2); good = json.dumps(AB.load(r["id"]))
    def edited(**kw):
        rec = json.loads(good); next(x for x in rec["lessons"] if x["key"] == K2).update(kw); return rec
    x = next(x for x in json.loads(good)["lessons"] if x["key"] == K2)
    for kw in (dict(approved="yes"), dict(approved=dict(x["approved"], at="soon")), dict(sent_out="yes"), dict(sent_out=dict(x["sent_out"], at="soon")), dict(sent_out=dict(at=NOW[0])),
               dict(date="13/10/2026"), dict(date="x"), dict(date="20261013"), dict(date=None), dict(relief=[FAY])):
        AB._save(edited(**kw)); assert get(hub_id(FAY)).status_code == 503, kw
    AB._save(dict(json.loads(good), lessons="x")); assert get(hub_id(FAY)).status_code == 503
    AB._save(json.loads(good)); assert len(mine(FAY)["covering"]) == 1

@t
def an_approval_made_again_is_not_damage():
    """sent out for the approval before: this one has not gone out"""
    r = ask(); send(r, K2); rec = AB.load(r["id"]); next(x for x in rec["lessons"] if x["key"] == K2)["sent_out"]["approved_at"] = "2026-10-11T09:00:00+08:00"; AB._save(rec)
    assert mine(FAY)["covering"] == []

@t
def what_is_over_is_not_looked_into():
    """every absence ever asked for is kept, and the exams of each day cost time to work out"""
    asked = []
    class Links:
        def stopped(self, x): asked.append(x["date"]); return ""
    r, old = ask(dates=(MON12,)), ask(teacher=SAM, dates=(MON12,)); ask(dates=(WED14,)); NOW[0] = "2026-10-13T09:00:00+08:00"
    AB._save(dict(AB.load(old["id"]), lessons=None))
    was = FL._links; FL._links = lambda pub, cal: Links()
    try: assert mine(ANN)["to_plan"] is not None
    finally: FL._links = was
    assert set(asked) == {WED14}, asked

@t
def the_log_names_the_file_that_cannot_be_read():
    lines = []
    with open(os.path.join(AB.DIR, "bad77.json") if os.path.isdir(AB.DIR) else os.path.join((os.makedirs(AB.DIR), AB.DIR)[1], "bad77.json"), "w") as f: f.write("{")
    was, A.app.logger.error = A.app.logger.error, lambda m, *a: lines.append(m % a)
    try: assert get(hub_id(FAY)).status_code == 503
    finally: A.app.logger.error = was
    assert len(lines) == 1 and "bad77" in lines[0], lines

@t
def nothing_published_is_409():
    was, A.store.published = A.store.published, lambda: None
    try: assert get(hub_id(FAY)).status_code == 409
    finally: A.store.published = was

@t
def the_answer_matches_the_fixture():
    with tim_is_a_head():
        monday(); r = ask(); send(r, K2, TIM); ask(teacher=ANN)
        got = mine(TIM); assert got == fixture("relief_mine_answer.json"), json.dumps(got)

@t
def the_quiet_answer_matches_its_fixture():
    with tim_is_a_head(): got = mine(TIM); assert got == fixture("relief_mine_quiet.json"), json.dumps(got)

print(f"{COUNT} relief hub answer tests passed")
