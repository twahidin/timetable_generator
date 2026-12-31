"""Plain-assert tests for clearing test requests and putting them back (relief/cleared.py, relief/clearweb.py): .venv/bin/python tests/test_relief_cleared.py"""
import datetime, json, os, secrets, shutil, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, history as H, store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, away as AW, heads as HD, cleared as CL, cover as CV, files as FI, lessons as LS, people as P, settings as RS, tell as TE, tgdb  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    for d in ("absences", "cleared", "files", "away"): shutil.rmtree(os.path.join(DATA, "relief", d), ignore_errors=True)
    with tgdb.db() as c: c.execute("DELETE FROM outbox"); c.execute("DELETE FROM buttons")
    NOW[0] = "2026-10-12T09:00:00+08:00"
    f(); COUNT += 1
    return f

def refused(f, text):
    try: f()
    except ValueError as e: assert str(e) == text, str(e); return
    raise AssertionError("not refused")

# made-up people. Science: Ann and Ben are its two heads; Dan is its HOD, not chosen. Maths: Cay is its one head. Eve teaches both;
# Rob, a head of nothing, is Eve's and Sam's reporting officer. Tim is on the relief team
OLA = "Ola Office"                                      # EAS staff, whose absences need no relief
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
                                        ROB: dict(group="leader"), OLA: dict(group="executive", added=True, ro=ROB), TIM: dict(extras=dict(relief=True)), FAY: dict(extras=dict(timetable=True)), EVE: dict(ro=ROB), SAM: dict(ro=ROB), ANN + " x": 3}))
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL, heads={"Science": [ANN, BEN], "Maths": [CAY]}))
TUE13, WED14, MON12 = "2026-10-13", "2026-10-14", "2026-10-12"
def key(who, p, iso=TUE13): return next(x["key"] for x in LS.on_date(PUB, CAL, who, datetime.date.fromisoformat(iso)) if x["p"] == p)
K2, K5, KW = key(EVE, 2), key(EVE, 5), key(EVE, 1, WED14)

def ask(teacher=EVE, dates=(TUE13,), by=None, **kw):
    d = dict(teacher=teacher, dates=list(dates), periods=None, reason="Other", reason_text="Made-up why", remarks="Made-up remark", reporting_officer=ROB, lessons=[]); d.update(kw)
    return AB.new(d, PUB, by, "planned", may_choose=True) if by else AB.new(d, PUB, teacher, "asked")
def mark(i): return next(v["mark"] for v in CL.rows() if v["id"] == i)
def pick(*ids): return [dict(id=i, mark=mark(i)) for i in ids]
def raw(i): return open(os.path.join(AB.DIR, i + ".json")).read()
def told(key, i, name=FAY, state="sent", ckey=K2, absent=EVE, kind="relief", **ref):
    with tgdb.db() as c: c.execute("INSERT INTO outbox(key, name, kind, text, buttons, files, ref, state, at, next_at) VALUES (?, ?, ?, 'Made up', '[]', '[]', ?, ?, ?, 0)",
                                   (key, name, kind, json.dumps(dict(ref, id=i, absent=absent, ckey=ckey) if ckey else dict(ref, id=i)), state, NOW[0]))
def keys():
    with tgdb.db(read=True) as c: return sorted(r["key"] for r in c.execute("SELECT key FROM outbox"))
def as_(name):
    c = A.app.test_client()
    with c.session_transaction() as q: q.update(who=name, via="code", n=AP.record(AP.load(), name)["n"])
    return c
def ok(r):
    assert r.status_code == 200, (r.status_code, r.get_json()); return r.get_json()
URL = "/api/relief/clear"

@t
def the_list_says_who_and_when_and_never_why():
    a = ask(); NOW[0] = "2026-10-12T10:00:00+08:00"; b = ask(SAM, by=ROB); CV.change(a["id"], K2, FAY, TIM, PUB, RS.load(PUB)); CV.send_out(a["id"], K2, FAY, TIM, PUB, RS.load(PUB)); AB.cancel(b["id"], "Back", ROB)
    AB._save(dict(AB.load(a["id"]), id="e1", exams=dict(id="x", kind="exam")))
    got = CL.rows(); assert [v["id"] for v in got] == [b["id"], a["id"]], "the newest first, and never an exam's"
    assert {k: got[1][k] for k in ("teacher", "dates", "lessons", "by", "at", "state", "told")} == dict(teacher=EVE, dates=[TUE13], lessons=2, by=EVE, at="2026-10-12T09:00:00+08:00", state="To come", told=[FAY]), got[1]
    assert got[0]["state"] == "Cancelled" and got[0]["told"] == [] and "Made-up" not in json.dumps(got)
    real = LS.today; LS.today = lambda: datetime.date(2026, 10, 14)
    try: assert [v["state"] for v in CL.rows()] == ["Cancelled", "Past"]
    finally: LS.today = real

@t
def clearing_takes_the_request_its_files_and_messages_and_nothing_else():
    a, b = ask(), ask(SAM); FI.save(a["id"], "work.pdf", b"made up"); was, other = raw(a["id"]), raw(b["id"])
    told("relief:1", a["id"]); told("officer:1", a["id"], name=ROB, ckey=None, kind="officer"); told("relief:2", b["id"], absent=SAM); told("odd", a["id"]); told("hours", "", ckey=None)
    assert CL.clear(pick(a["id"]), TIM) == dict(cleared=[a["id"]], left=[])
    assert AB.load(a["id"]) is None and [r["id"] for r in AB.all_records()] == [b["id"]] and raw(b["id"]) == other and keys() == ["hours", "relief:2"]
    h = CL.held(); assert [(v["id"], v["teacher"], v["dates"], v["by"], v["until"]) for v in h] == [(a["id"], EVE, [TUE13], TIM, "2026-11-11")] and "Made-up" not in json.dumps(h)
    AB.new(dict(teacher=EVE, dates=[WED14], periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=ROB, lessons=[]), PUB, EVE, "asked")
    CL.put_back(a["id"]); assert raw(a["id"]) == was and keys() == ["hours", "odd", "officer:1", "relief:1", "relief:2"] and CL.held() == []
    assert len(os.listdir(os.path.join(FI.DIR, a["id"]))) == 1

@t
def only_what_was_shown_is_cleared():
    a, b = ask(), ask(SAM); shown = pick(a["id"], b["id"]); AB.not_needed(a["id"], K2, "", EVE, pub=PUB)
    assert CL.clear(shown + [dict(id="nothere", mark="x"), dict(id="../x", mark="x"), dict(id=b["id"], mark="x")], TIM) == dict(cleared=[b["id"]], left=[a["id"], "nothere", "../x"])
    assert AB.load(a["id"]) and AB.load(b["id"]) is None
    AB._save(dict(AB.load(a["id"]), exams=dict(id="x", kind="exam"))); assert CL.clear([dict(id=a["id"], mark=CL._mark(AB.load(a["id"])))], TIM)["cleared"] == [], "an exam's is not cleared"

@t
def a_relief_that_moved_keeps_its_messages_with_the_request_that_holds_it():
    a = ask(); CV.change(a["id"], K2, FAY, TIM, PUB, RS.load(PUB)); old = ask(EVE, dates=(WED14,)); told("relief:old", old["id"]); told("relief:moved", "gonerequest")
    CL.clear(pick(old["id"]), TIM); assert keys() == ["relief:moved", "relief:old"], "the cover is in the other request now: its teacher is not told again"
    CL.clear(pick(a["id"]), TIM); assert keys() == [], "and goes with it"

@t
def put_back_is_refused_over_another_request_and_once():
    a = ask(); CL.clear(pick(a["id"]), TIM); b = ask()
    try: CL.put_back(a["id"]); raise AssertionError("not refused")
    except ValueError as e: assert str(e).startswith(f"{EVE} has already sent an absence for {EVE} on Tue 13 Oct"), e
    assert len(CL.held()) == 1; AB.cancel(b["id"], "x", EVE); CL.put_back(a["id"])
    for i in (a["id"], "nothere", "../x"):
        try: CL.put_back(i); raise AssertionError("not refused")
        except ValueError as e: assert str(e) == CL.GONE

@t
def after_30_days_it_is_deleted_for_good():
    a, b = ask(), ask(SAM); FI.save(a["id"], "work.pdf", b"made up"); FI.save(b["id"], "work.pdf", b"made up"); CL.clear(pick(a["id"]), TIM)
    NOW[0] = "2026-11-10T23:59:00+08:00"; CL.expire(); assert len(CL.held()) == 1
    NOW[0] = "2026-11-11T09:00:01+08:00"; assert CL.held() == [], "listing it does not wait for the ticker"
    CL.expire(); assert os.listdir(CL.DIR) == [] and os.listdir(FI.DIR) == [b["id"]]

@t
def stopped_half_way_the_request_stays():
    a = ask(); FI.save(a["id"], "work.pdf", b"made up"); was = raw(a["id"]); CL.clear(pick(a["id"]), TIM); open(os.path.join(AB.DIR, a["id"] + ".json"), "w").write(was)
    assert CL.held() == []; NOW[0] = "2026-12-20T09:00:00+08:00"; CL.expire(); assert os.listdir(CL.DIR) == [] and os.listdir(FI.DIR) == [a["id"]] and AB.load(a["id"])

@t
def a_sweep_that_is_going_ends_first():
    a = ask(); shown, done = pick(a["id"]), threading.Event()
    with TE._going:
        th = threading.Thread(target=lambda: (CL.clear(shown, TIM), done.set())); th.start(); assert not done.wait(0.3) and AB.load(a["id"])
    th.join(5); assert done.is_set() and AB.load(a["id"]) is None

@t
def a_pick_made_meanwhile_does_not_bring_it_back():
    a = ask(); CL.clear(pick(a["id"]), TIM)
    for f in (lambda: CV.set_pick(a["id"], K2, dict(who=FAY, by="ai", reason="Free.", at=NOW[0]), PUB, RS.load(PUB)), lambda: AB.cancel(a["id"], "x", EVE)):
        try: f(); raise AssertionError("not refused")
        except ValueError: pass
    assert AB.load(a["id"]) is None

@t
def who_still_thinks_they_have_a_relief_is_named():
    a = ask(); AB.cancel(a["id"], "Back", EVE); own = TE.relief_key(EVE, K2, NOW[0]); ref = dict(who=FAY, approved_at=NOW[0], ends="2026-10-13T10:00:00+08:00")
    told(own, a["id"], **ref); assert CL.rows()[0]["told"] == [FAY], "cancelled, and the message that it is off has not gone yet"
    told("gone:" + own, a["id"], kind="gone", **ref); assert CL.rows()[0]["told"] == []
    with tgdb.db() as c: c.execute("DELETE FROM outbox WHERE key LIKE 'gone:%'")
    NOW[0] = "2026-10-13T10:00:01+08:00"; assert CL.rows()[0]["told"] == [], "the lesson is over"

@t
def many_messages_do_not_hold_everybody_up():
    a, b = ask(), ask(SAM); asked = []; real = TE._holder
    for n in range(30): told(f"relief:{n}", b["id"], absent=SAM)
    told("relief:a", a["id"]); shown = pick(a["id"]); TE._holder = lambda records, ref: asked.append(ref["absent"]) or real(records, ref)
    try: CL.clear(shown, TIM)
    finally: TE._holder = real
    assert asked == [EVE] and len(keys()) == 30

@t
def one_that_cannot_be_cleared_does_not_stop_the_rest():
    a, b = ask(), ask(SAM); told("relief:a", a["id"]); told("relief:b", b["id"], absent=SAM); shown = pick(a["id"], b["id"]); real = os.remove
    def remove(p, *k):
        if p.endswith(a["id"] + ".json") and "absences" in p: raise PermissionError("made up")
        return real(p, *k)
    os.remove = remove
    try: assert CL.clear(shown, TIM) == dict(cleared=[b["id"]], left=[a["id"]])
    finally: os.remove = real
    assert AB.load(a["id"]) and keys() == ["relief:a"] and [v["id"] for v in CL.held()] == [b["id"]]

@t
def stopped_half_way_its_messages_come_back():
    a = ask(); told("relief:a", a["id"]); was = raw(a["id"]); CL.clear(pick(a["id"]), TIM); open(os.path.join(AB.DIR, a["id"] + ".json"), "w").write(was); assert keys() == []
    CL.expire(); assert keys() == ["relief:a"] and os.listdir(CL.DIR) == [], "at once, not after 30 days"

# ---- an absence with no relief (relief/away.py): the same card, the same 30 days
def away(**k): return AW.new(dict(dict(dates=[TUE13], reason="Other", reason_text="Made-up why", remarks="Made-up remark"), **k), PUB, HD.Who(PUB, RS.load(PUB), OLA, False))

@t
def an_absence_with_no_relief_is_cleared_and_put_back_the_same_way():
    r = ask(); NOW[0] = "2026-10-12T10:00:00+08:00"; a = away(); was = open(AW._path(a["id"])).read()
    got = CL.rows(); assert [v["id"] for v in got] == [a["id"], r["id"]] and got[0]["eas"] is True and got[0]["lessons"] == 0 and got[0]["state"] == "To come" and got[1]["eas"] is False and "Made-up" not in json.dumps(got), got
    told(f"away:{a['id']}:0:{ROB}", a["id"], name=ROB, ckey=None, kind="away", state="queued", n="0"); told("relief:1", r["id"])
    assert CL.clear(pick(a["id"]), TIM) == dict(cleared=[a["id"]], left=[]) and AW.all_records() == [] and keys() == ["relief:1"] and AB.load(r["id"])
    h, = CL.held(); assert h["teacher"] == OLA and h["eas"] is True and "Made-up" not in json.dumps(h)
    CL.put_back(a["id"]); assert open(AW._path(a["id"])).read() == was and keys() == sorted([f"away:{a['id']}:0:{ROB}", "relief:1"]) and CL.held() == [] and len(AB.all_records()) == 1
    AW.change(a["id"], dict(dates=[WED14]), HD.Who(PUB, RS.load(PUB), OLA, False)); assert CL.clear([dict(id=a["id"], mark=got[0]["mark"])], TIM)["left"] == [a["id"]], "changed since it was shown"

@t
def one_put_back_over_another_absence_is_refused_and_30_days_end_it():
    a = away(); CL.clear(pick(a["id"]), TIM); b = away()
    try: CL.put_back(a["id"]); raise AssertionError("not refused")
    except ValueError as e: assert str(e) == AW.TWICE.format(name=OLA)
    AW.cancel(b["id"], "", HD.Who(PUB, RS.load(PUB), OLA, False)); CL.put_back(a["id"]); CL.clear(pick(a["id"]), TIM)
    NOW[0] = "2026-11-12T09:00:01+08:00"; assert CL.held() == [] and CL.expire() == 1 and os.listdir(CL.DIR) == [] and AW.load(a["id"]) is None

@t
def both_kinds_go_in_one_press():
    r, a = ask(), away(); j = ok(as_(TIM).post(URL, json=dict(rows=pick(r["id"], a["id"]), word="CLEAR"))); assert j["cleared"] == 2 and len(j["held"]) == 2 and j["rows"] == []
    assert [v["id"] for v in ok(as_(TIM).post(URL + "/back", json=dict(id=a["id"])))["rows"]] == [a["id"]]

# ---- the routes
@t
def who_may_and_what_it_takes():
    a = ask(); body = dict(rows=pick(a["id"]), word="CLEAR")
    for me in (EVE, ANN, ROB):
        for r in (as_(me).get(URL), as_(me).post(URL, json=body), as_(me).post(URL + "/back", json=dict(id=a["id"]))): assert r.status_code in (401, 403), (me, r.status_code)
    assert A.app.test_client().get(URL).status_code == 401
    c = A.app.test_client()
    with c.session_transaction() as q: q.update(role="committee")
    for r in (c.get(URL), c.post(URL, json=body)): assert (r.status_code, r.get_json()) == (403, dict(error="Sign in with your own name to clear requests.")), (r.status_code, r.get_json())
    for word in ("", "clear me", None): r = as_(TIM).post(URL, json=dict(body, word=word)); assert (r.status_code, r.get_json()["error"]) == (400, "Type CLEAR to clear them.")
    for rows in ([], None, "x", [3], [dict(id=3)]): assert as_(TIM).post(URL, json=dict(rows=rows, word="CLEAR")).status_code == 400
    assert AB.load(a["id"])
    j = ok(as_(FAY).get(URL)); assert [v["id"] for v in j["rows"]] == [a["id"]] and j["held"] == [] and j["days"] == 30

@t
def a_clearing_and_a_put_back_are_one_history_line_each():
    a, b = ask(), ask(SAM); n = len(H.read()); shown = pick(a["id"], b["id"])
    j = ok(as_(TIM).post(URL, json=dict(rows=shown, word="CLEAR"))); assert j["cleared"] == 2 and j["left"] == 0 and j["rows"] == [] and len(j["held"]) == 2
    e = H.read(); assert len(e) == n + 1; e = max(e, key=lambda v: v["at"]); assert e["text"] == "2 relief requests cleared" and "Made-up" not in json.dumps(e), e
    j = ok(as_(TIM).post(URL + "/back", json=dict(id=a["id"]))); assert [v["id"] for v in j["rows"]] == [a["id"]] and len(H.read()) == n + 2
    r = as_(TIM).post(URL + "/back", json=dict(id=a["id"])); assert (r.status_code, r.get_json()["error"]) == (400, CL.GONE)
    ok(as_(TIM).post(URL, json=dict(rows=[dict(id="nothere", mark="x")], word="CLEAR"))); assert len(H.read()) == n + 2, "nothing cleared, nothing in the History"

print(f"{COUNT} relief cleared tests passed")
