"""Plain-assert tests for the absences with no relief, the EAS staff's (relief/away.py, awayweb.py, awaytell.py): .venv/bin/python tests/test_relief_away.py"""
import contextlib, datetime, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, history as H, store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, away as AW, heads as HD, lessons as LS, people as P, settings as RS, bot as BO, links as LK, outbox as OB, tell as TE, tg, tgdb  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    for d in ("absences", "cleared", "files", "away"): shutil.rmtree(os.path.join(DATA, "relief", d), ignore_errors=True)
    with tgdb.db() as c: c.execute("DELETE FROM outbox"); c.execute("DELETE FROM buttons")
    NOW[0] = "2026-10-12T09:00:00+08:00"; LS.today = lambda: datetime.date(2026, 10, 12)
    f(); COUNT += 1
    return f

def refused(f, text, kind=ValueError):
    try: f()
    except kind as e: assert str(e) == text, str(e); return
    raise AssertionError("not refused")

# made-up people. Ola, Pia and Quin are EAS staff: Ola's RO is Quin (EAS too), Pia's is Hal, an HOD. Quin is also the RO of Eve, a
# teacher; Uma, a teacher, is the RO of Sam. Tim is on the relief team. Lee is a school leader and nobody's RO. Vic, an Executive, teaches
OLA, PIA, QUIN, HAL, EVE, UMA, SAM, TIM, LEE, VIC, OFF = "Ola Office", "Pia Office", "Quin Office", "Hal Hod", "Eve Teacher", "Uma Teacher", "Sam Teacher", "Tim Team", "Lee Leader", "Vic Both", "Oz Left"
DAYS = day_names(2)
TUE = next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Tue"))
CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")], holidays=[])
def L(day, p, n, cls, subject, teacher): return dict(d=DAYS.index(day), p=p, n=n, classes=[cls], subject=subject, group="", teachers=[teacher], room="R1", level="Sec 1")
PUB = P.fake_pub([dict(name=n, dept="Science") for n in (HAL, EVE, UMA, SAM, TIM, LEE, VIC)], [L(TUE, 2, 2, "1C", "Science", EVE), L(TUE, 5, 2, "1A", "Science", SAM), L(TUE, 7, 1, "1B", "Science", VIC), L(TUE, 8, 1, "2B", "Science", UMA)])
PUB["model"]["school"].update(start_time="08:00", period_minutes=30); PUB["model"]["NP"] = 12; PUB["model"]["setup"]["rules"] = []
NOW = ["2026-10-12T09:00:00+08:00"]                     # Mon 12 Oct 2026
AB._now = lambda: NOW[0]
A.store.published = lambda: PUB
def eas(**k): return dict(group="executive", added=True, **k)
AP.update(lambda d: d["people"].update({OLA: eas(ro=QUIN), PIA: eas(ro=HAL), QUIN: eas(), OFF: eas(off=True), HAL: dict(group="hod", depts=["Science"]), EVE: dict(ro=QUIN), SAM: dict(ro=UMA),
                                        TIM: dict(extras=dict(relief=True)), LEE: dict(group="leader"), VIC: dict(group="executive")}))
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL))
MON, TUE13, WED, FRI, SAT = "2026-10-12", "2026-10-13", "2026-10-14", "2026-10-16", "2026-10-17"
WHY, NOTE = "Made-up typed reason", "Made-up remark"

def who(me): return HD.Who(PUB, RS.load(PUB), me, me == TIM)
def data(**k): return dict(dict(dates=[TUE13], start=None, end=None, reason="EAS Only - Annual Leave", reason_text="", remarks=""), **k)
def send(by=OLA, **k): return AW.new(data(**k), PUB, who(by))
def as_(name):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["who"] = name; s["via"] = "code"; s["n"] = AP.record(AP.load(), name)["n"]
    return c
def ok(r): assert r.status_code == 200, (r.status_code, r.get_json()); return r.get_json()

URL = "/api/relief/away"

# ---- the rules
@t
def the_eas_staff_are_the_executives_who_teach_nothing():
    assert AW.eas(PUB) == [OLA, PIA, QUIN], AW.eas(PUB)

@t
def an_absence_is_kept_with_its_officer():
    r = send(remarks=" " + NOTE); assert AW.load(r["id"]) == r and AW.all_records() == [r] and AB.all_records() == [], "apart from the relief requests"
    assert (r["teacher"], r["by"], r["dates"], r["start"], r["reporting_officer"], r["remarks"], r["cancelled"], r["changes"]) == (OLA, OLA, [TUE13], None, QUIN, NOTE, None, [])
    assert AW.times(r) == "whole day" and AW.times(dict(r, start="14:00", end="17:00")) == "14:00 to 17:00"

@t
def the_days():
    assert send(dates=[FRI, TUE13, FRI])["dates"] == [TUE13, FRI]
    for bad in (None, [], ["2026-10-09"], ["x"], [5], "2026-10-13", [str(datetime.date(2026, 11, 2) + datetime.timedelta(days=i)) for i in range(30) if (datetime.date(2026, 11, 2) + datetime.timedelta(days=i)).weekday() < 5]): refused(lambda: send(PIA, dates=bad), AW.DAYS)
    refused(lambda: send(PIA, dates=[SAT]), AW.WEEKDAYS)
    assert send(PIA, dates=["2026-12-25", "2026-12-28"])["dates"] == ["2026-12-25", "2026-12-28"], "outside every term"

@t
def a_long_leave_is_its_weekdays():
    r = send(first=FRI, last="2026-10-20", dates=None); assert r["dates"] == [FRI, "2026-10-19", "2026-10-20"]
    for a, b in ((FRI, TUE13), ("2026-10-09", FRI), (FRI, None), ("x", FRI)): refused(lambda: send(PIA, first=a, last=b), AW.RANGE)
    assert len(send(PIA, first="2026-10-30", last="2027-04-30")["dates"]) == 131; refused(lambda: send(QUIN, first="2026-10-30", last="2027-05-03", reporting_officer=HAL), AW.TOO_LONG)
    refused(lambda: send(QUIN, first=SAT, last="2026-10-18", reporting_officer=HAL), AW.WEEKDAYS)

@t
def the_time_and_the_reason():
    assert send(start="14:00", end="17:00")["end"] == "17:00"
    for a, b in (("17:00", "14:00"), ("14:00", "14:00"), ("14:00", None), (None, "14:00"), ("9:00", "10:00"), ("24:00", "25:00"), (9, 10)): refused(lambda: send(PIA, start=a, end=b), AW.TIMES)
    for k in (dict(reason="Medical"), dict(reason=None), dict(reason="Other"), dict(reason="Other", reason_text="x" * 201), dict(reason="Other", reason_text=5)): refused(lambda: send(PIA, **k), AW.REASON)
    assert send(PIA, reason="Other", reason_text=WHY)["reason_text"] == WHY
    assert send(PIA, dates=[FRI], reason_text="left from before")["reason_text"] == "", "typed for Other alone"

@t
def two_at_one_time_are_refused():
    a = send(dates=[TUE13, WED], start="09:00", end="12:00"); no = AW.TWICE.format(name=OLA)
    refused(lambda: send(dates=[WED]), no); refused(lambda: send(dates=[WED], start="11:59", end="13:00"), no)
    b = send(dates=[WED], start="12:00", end="13:00"); refused(lambda: AW.change(b["id"], data(dates=[WED], start="11:00", end="13:00"), who(OLA)), no)
    AW.cancel(a["id"], "", who(OLA)); assert AW.change(b["id"], data(dates=[WED]), who(OLA))["start"] is None

@t
def who_submits():
    assert send(QUIN, teacher=OLA)["by"] == QUIN and send(HAL, teacher=PIA)["by"] == HAL and send(TIM, teacher=PIA, dates=[FRI])["reporting_officer"] == HAL
    for me in (LEE, HAL, PIA, EVE): refused(lambda: send(me, teacher=OLA, dates=[FRI]), AW.NOT_RO, PermissionError)
    refused(lambda: send(TIM, teacher=OFF), AW.WRONG); refused(lambda: send(TIM, teacher="Nobody"), AW.WRONG)

@t
def somebody_who_teaches_may_send_one_only_with_nothing_to_cover():
    r = send(EVE, dates=[WED]); assert (r["taught"], r["reporting_officer"], r["dates"]) == (True, QUIN, [WED]) and AB.all_records() == []
    assert "taught" not in send(OLA)
    for f in (lambda: send(EVE), lambda: send(QUIN, teacher=EVE), lambda: send(VIC, reporting_officer=HAL), lambda: send(EVE, dates=[TUE13, FRI])): refused(f, AW.HAS_LESSONS)
    assert send(EVE, start="12:00", end="13:00")["start"] == "12:00", "their lesson that day is 09:00 to 10:00"
    refused(lambda: send(EVE, start="09:30", end="11:00"), AW.HAS_LESSONS)

@t
def periods_become_hours():
    r = send(EVE, periods=[8, 9]); assert (r["start"], r["end"]) == ("12:00", "13:00"), r
    refused(lambda: send(EVE, periods=[2, 2]), AW.HAS_LESSONS)
    for bad in ([5, 40], [3, 1], "x", [1]):
        try: send(EVE, periods=bad); raise SystemExit(f"taken: {bad}")
        except ValueError: pass

@t
def one_who_teaches_is_away_on_school_days():
    refused(lambda: send(EVE, dates=["2026-12-25"]), AW.NOT_SCHOOL.format(day="Fri 25 Dec")); refused(lambda: send(EVE, first="2026-12-21", last="2026-12-25", dates=None), AW.NOT_SCHOOL.format(day="Mon 21 Dec"))
    assert send(LEE, dates=["2026-12-25"], reporting_officer=HAL)["taught"] is True, "a leader who teaches nothing: as EAS staff"
    assert send(EVE, first="2026-11-19", last="2026-11-24", dates=None)["dates"] == ["2026-11-19", "2026-11-20"], "the days after term are no school days"

@t
def with_nothing_published_only_the_eas_staff_send_one():
    AP.update(lambda d: d["people"][LEE].update(added=True))
    try: refused(lambda: AW.new(data(dates=[WED], reporting_officer=QUIN), None, HD.Who(None, RS.load(PUB), LEE, False)), AW.NO_TIMETABLE)
    finally: AP.update(lambda d: d["people"][LEE].pop("added"))

@t
def a_duty_then_is_something_to_cover():
    class D:
        def duties(self, name, d, periods=None): return [dict(start="14:00", end="15:00", what="Invigilation", replaces=UMA)] if name == EVE else []
        def stopped(self, x): return ""
    refused(lambda: AW.new(data(dates=[WED]), PUB, who(EVE), D()), AW.HAS_LESSONS)
    assert AW.new(data(dates=[WED], start="08:00", end="09:00"), PUB, who(EVE), D())["taught"]

@t
def changed_to_a_time_with_lessons_it_is_refused():
    r = send(EVE, dates=[WED]); refused(lambda: AW.change(r["id"], data(dates=[TUE13]), who(EVE), PUB), AW.HAS_NOW)
    assert AW.change(r["id"], data(dates=[FRI]), who(EVE), PUB)["dates"] == [FRI]
    c = as_(EVE); assert c.post(f"{URL}/{r['id']}/change", json=dict(data(dates=[TUE13]), seen=1)).get_json()["error"] == AW.HAS_NOW

@t
def lessons_that_come_up_after_are_said():
    r = send(EVE, dates=[WED]); L2 = L(next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Wed")), 3, 1, "1C", "Science", EVE)
    row = lambda: next(v for v in ok(as_(TIM).get(URL))["absences"] if v["id"] == r["id"]); assert row()["needs"] == []
    PUB["model"]["lessons"].append(L2)
    try:
        assert row()["needs"] == [WED] and ok(as_(EVE).get(URL + "/mine"))["absences"][0]["needs"] == [WED]
        AB.new(dict(teacher=EVE, dates=[WED], periods=None, reason="Medical", reason_text="", lessons=[]), PUB, EVE, "asked"); assert row()["needs"] == [], "asked for since"
    finally: PUB["model"]["lessons"].remove(L2)

@t
def nobody_away_with_nothing_to_cover_is_given_relief():
    from relief import free as FR, day as DY, morning as MO
    from exams import relief_links as RL
    x = LS.on_date(PUB, CAL, EVE, datetime.date(2026, 10, 13))[0]; names = lambda: [p["name"] for g in FR.free_then(PUB, RS.load(PUB), [], x, EVE)["groups"] for p in g["people"]]
    assert UMA in names(); r = send(UMA, start="08:30", end="10:00", reporting_officer=HAL); assert r["periods"] == [1, 3] and UMA not in names()
    assert [b["kind"] for b in DY.days(PUB, RS.load(PUB), [], [UMA], TUE13)["people"][UMA]] == ["away", "lesson"]
    assert [(b["names"], b["start"], b["end"]) for b in RL.relief_busies(PUB["model"], [])] == [([UMA], 510, 600)]
    assert MO._away_all_day([], TUE13) == set(); AW.change(r["id"], data(start="16:00", end="17:00"), who(UMA), PUB); assert UMA in names(), "after school"
    AW.cancel(r["id"], "", who(UMA)); send(TIM, reporting_officer=HAL); assert UMA in names() and TIM not in names() and MO._away_all_day([], TUE13) == {TIM}

@t
def an_approved_relief_opens_again_when_its_teacher_is_away():
    from relief import cover as CO, fill as FI
    r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", lessons=[]), PUB, EVE, "asked")
    x = r["lessons"][0]; CO.chose(r, x, x, TIM, HAL, NOW[0]); x["relief"] = TIM; AB._save(r); state = lambda: (lambda q: CO.state(q, q["lessons"][0], q["lessons"][0]))(AB.load(r["id"]))
    assert state() == "approved"; send(TIM, reporting_officer=HAL); FI.run(call=lambda *a, **k: None, now=NOW[0]); assert state() in ("open", "waiting") and AB.load(r["id"])["lessons"][0]["relief"] != TIM

@t
def a_whole_day_asked_for_already_is_not_sent_twice():
    AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", lessons=[]), PUB, EVE, "asked"); refused(lambda: send(EVE), AW.TWICE.format(name=EVE))

@t
def the_forms_know_whose_they_are():
    me = lambda n: ok(as_(n).get("/api/relief/me"))
    assert (me(OLA)["eas"], me(OLA)["away_self"]) == (True, True) and (me(LEE)["eas"], me(LEE)["away_self"]) == (False, True) and me(EVE)["away_self"] is False and me(VIC)["away_self"] is False

@t
def with_no_officer_set_one_is_chosen():
    for bad in (None, "", "Nobody", OFF, QUIN, 5, [HAL]): refused(lambda: send(QUIN, reporting_officer=bad), AW.OFFICER)
    assert send(QUIN, reporting_officer=HAL)["reporting_officer"] == HAL and send(reporting_officer=HAL)["reporting_officer"] == QUIN, "the one on the account"
    assert send(TIM, teacher=QUIN, dates=[FRI])["reporting_officer"] == "", "somebody else need not know"

@t
def a_change_and_a_cancel():
    r = send(); refused(lambda: AW.change(r["id"], data(), who(OLA)), AW.NOTHING); NOW[0] = "2026-10-12T10:00:00+08:00"
    got = AW.change(r["id"], data(dates=[WED], start="09:00", end="10:00", why=WHY), who(OLA))
    assert (got["dates"], got["start"], got["changed_at"]) == ([WED], "09:00", NOW[0]) and got["changes"] == [dict(at=NOW[0], by=OLA, why=WHY, dates=[TUE13], start=None, end=None)] and got["reason"] == r["reason"]
    for me in (QUIN, LEE, PIA): refused(lambda: AW.change(r["id"], data(dates=[FRI]), who(me)), AB.NOT_YOURS, PermissionError); refused(lambda: AW.cancel(r["id"], "", who(me)), AB.NOT_YOURS, PermissionError)
    assert AW.cancel(r["id"], "", who(TIM))["cancelled"] == dict(at=NOW[0], by=TIM, why=""); refused(lambda: AW.cancel(r["id"], "", who(OLA)), AB.CANCELLED); refused(lambda: AW.cancel("gone", "", who(OLA)), AB.NOT_YOURS, PermissionError)
    mine = send(QUIN, teacher=OLA, dates=[FRI]); assert AW.cancel(mine["id"], WHY, who(QUIN))["cancelled"]["why"] == WHY, "what they entered"
    refused(lambda: AW.cancel(send(dates=[FRI])["id"], "x" * 201, who(OLA)), AB.WHY_LONG)

@t
def a_leave_begun_keeps_its_days_past():
    r = send(first=MON, last=FRI); LS.today = lambda: datetime.date(2026, 10, 14)
    assert AW.change(r["id"], dict(first=MON, last="2026-10-15"), who(OLA))["dates"] == [MON, TUE13, WED, "2026-10-15"]
    assert AW.change(r["id"], dict(dates=[FRI]), who(OLA))["dates"] == [MON, TUE13, FRI], "the days past stay"
    refused(lambda: AW.change(r["id"], dict(dates=[MON]), who(OLA)), AW.DAYS); refused(lambda: AW.change(r["id"], dict(first="2026-10-08", last=FRI), who(OLA)), AW.RANGE)
    LS.today = lambda: datetime.date(2026, 10, 17); refused(lambda: AW.cancel(r["id"], "", who(OLA)), AB.PAST_ABSENCE)

@t
def who_reads_why():
    r = send(reason="Other", reason_text=WHY, remarks=NOTE); AW.change(r["id"], data(dates=[WED], why=WHY), who(OLA)); r = AW.cancel(r["id"], WHY, who(OLA))
    for me in (OLA, QUIN, TIM): v = AW.view(r, who(me)); assert v["reason_text"] == WHY and v["remarks"] == NOTE and v["cancelled"]["why"] == WHY and "private" not in v
    for me in (LEE, HAL, PIA): v = AW.view(r, who(me)); assert v["private"] and WHY not in str(v) and NOTE not in str(v) and "reason" not in v and v["cancelled"]["by"] == OLA, v
    assert AW.load(r["id"]) == r and [AW.view(send(dates=[FRI]), who(me))["may_change"] for me in (OLA,)] == [True] and AW.view(AW.all_records()[0], who(QUIN))["may_change"] is False

@t
def a_new_name_follows():
    r = send(); assert AW.rename({QUIN: "Quin New", OLA: "Ola New"}) == 1 and AW.rename({QUIN: "x"}) == 0
    got = AW.load(r["id"]); assert (got["teacher"], got["by"], got["reporting_officer"]) == ("Ola New", "Ola New", "Quin New")

# ---- the routes
@t
def an_executive_opens_relief_and_nothing_else_of_it():
    c = as_(OLA); assert c.get("/relief").status_code == 200
    me = ok(c.get("/api/relief/me")); assert (me["eas"], me["away_for"], me["ask_for"], me["can_staff"], me["can_view"], me["can_team"], me["can_plan"]) == (True, [], [], False, False, False, False), me
    for u in ("/api/relief/absences", "/api/relief/today", "/api/relief/absences/planned", URL): assert c.get(u).status_code in (401, 403), u
    assert "Relief" in c.get("/home").get_data(as_text=True)
    me = lambda n: ok(as_(n).get("/api/relief/me"))
    assert (me(QUIN)["away_for"], me(QUIN)["ask_for"], me(QUIN)["can_staff"]) == ([OLA], [EVE], True) and (me(UMA)["eas"], me(UMA)["ask_for"], me(UMA)["away_for"]) == (False, [SAM], [])
    assert me(HAL)["away_for"] == [PIA] and me(TIM)["away_for"] == [HAL, LEE, OLA, PIA, QUIN] and me(LEE)["can_staff"] is False and me(VIC)["eas"] is False

@t
def an_executive_who_teaches_asks_for_relief():
    c = as_(VIC); k = ok(c.get(f"/api/relief/lessons?dates={TUE13}"))["lessons"]; assert len(k) == 1
    assert ok(c.post("/api/relief/absences", json=dict(dates=[TUE13], periods=None, reason="Other", reason_text="x", reporting_officer=HAL, lessons=[])))["teacher"] == VIC

@t
def sending_changing_and_cancelling():
    c = as_(OLA); r = ok(c.post(URL, json=data(reason="Other", reason_text=WHY, remarks=NOTE))); assert r["eas"] and r["may_change"] and [x["id"] for x in ok(c.get(URL + "/mine"))["absences"]] == [r["id"]]
    assert c.post(URL, json=data()).get_json()["error"] == AW.TWICE.format(name=OLA) and c.post(URL, json=[1]).status_code == 400 and c.post(URL, json=data(teacher=PIA)).status_code == 403
    assert ok(c.post(f"{URL}/{r['id']}/change", json=data(dates=[WED], why=WHY)))["dates"] == [WED] and as_(PIA).post(f"{URL}/{r['id']}/cancel", json={}).status_code == 403
    assert ok(c.post(f"{URL}/{r['id']}/cancel", json=dict(why=WHY)))["cancelled"]["why"] == WHY and c.post(f"{URL}/..%2fx/cancel", json={}).status_code in (400, 403, 404)
    said = [e["text"] for e in H.read(limit=50) if OLA in e["text"]]
    assert len(said) >= 3 and not any(WHY in x or NOTE in x or "Other" in x for x in said), said

@t
def my_staff_is_the_officers():
    a = send(reason="Other", reason_text=WHY); b = send(PIA); r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", remarks="", lessons=[]), PUB, EVE, "asked")
    got = ok(as_(QUIN).get(URL + "/staff")); assert [x["id"] for x in got["away"]] == [a["id"]] and [x["id"] for x in got["relief"]] == [r["id"]] and got["away"][0]["reason_text"] == WHY and got["relief"][0]["reason"] == "Medical"
    assert got["people"] == [EVE, OLA] and [x["id"] for x in ok(as_(HAL).get(URL + "/staff"))["away"]] == [b["id"]]
    got = ok(as_(LEE).get(URL + "/staff")); assert got == dict(people=[], away=[], relief=[])

@t
def an_executive_who_taught_still_sees_what_they_sent():
    r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Other", reason_text=WHY, remarks="", reporting_officer=QUIN, lessons=[]), PUB, EVE, "asked")
    AP.update(lambda d: d["people"][EVE].update(group="executive")); gone = P.fake_pub([dict(name=n, dept="Science") for n in (HAL, UMA, SAM, TIM, LEE, VIC)], []); gone["model"]["school"].update(PUB["model"]["school"]); gone["model"]["NP"] = 12; gone["model"]["setup"]["rules"] = []
    AP.update(lambda d: d["people"][EVE].update(added=True)); A.store.published = lambda: gone
    try:
        got, = ok(as_(EVE).get("/api/relief/absences/mine"))["absences"]; assert got["id"] == r["id"] and got["reason_text"] == WHY
        assert ok(as_(EVE).get("/api/relief/me"))["eas"] is True; ok(as_(EVE).post(URL, json=data(dates=[WED])))
        assert ok(as_(EVE).post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="Made up")))["cancelled"]["by"] == EVE
    finally: A.store.published = lambda: PUB; AP.update(lambda d: (d["people"][EVE].pop("group"), d["people"][EVE].pop("added")))

@t
def the_officer_last_named_is_offered_on_people():
    AP.update(lambda d: d["people"][PIA].update(ro=None))
    try: send(PIA, reporting_officer=UMA); assert A._last_officers(PUB, AP.load())[PIA] == UMA
    finally: AP.update(lambda d: d["people"][PIA].update(ro=HAL))

@t
def no_absence_is_in_any_count_of_relief_or_ai_request():
    ok(as_(OLA).post(URL, json=data(reason="Other", reason_text=WHY, remarks=NOTE)))
    for url in ("/api/relief/absences", "/api/relief/today?date=" + TUE13, "/api/relief/ahead", "/api/relief/load", "/api/relief/summary"):
        r = as_(TIM).get(url); assert r.status_code == 200, (url, r.status_code); assert OLA not in r.get_data(as_text=True) and WHY not in r.get_data(as_text=True), url
    from relief import fill as FL
    assert AB.all_records() == [] and OLA not in repr(FL.run()) and OLA not in repr(ok(as_(TIM).get("/api/relief/today?date=" + TUE13))["counts"])

@t
def a_spoiled_record_stops_no_page():
    os.makedirs(AB.DIR, exist_ok=True); store.write_json(os.path.join(AB.DIR, "bad.json"), dict(id="bad", teacher=["x"], reporting_officer=5)); os.makedirs(AW.DIR, exist_ok=True); store.write_json(os.path.join(AW.DIR, "bad.json"), dict(id="bad", teacher=["x"]))
    for me in (OLA, LEE, EVE): ok(as_(me).get("/api/relief/me")); ok(as_(me).get(URL + "/staff"))
    ok(as_(OLA).post(URL, json=data())); ok(as_(TIM).get(URL))

@t
def all_requests_without_the_reason():
    r = send(reason="Other", reason_text=WHY, remarks=NOTE)
    for me in (LEE, HAL): got = as_(me).get(URL); assert ok(got)["absences"][0]["id"] == r["id"] and WHY not in got.get_data(as_text=True) and NOTE not in got.get_data(as_text=True)
    assert ok(as_(TIM).get(URL))["absences"][0]["reason_text"] == WHY and as_(EVE).get(URL).status_code == 403
    assert ok(as_(LEE).get(URL))["absences"][0]["new"] is True

@t
def an_officer_with_no_other_right_asks_for_their_teacher():
    for me, name in ((UMA, SAM), (QUIN, EVE)):
        c = as_(me); k = ok(c.get(f"/api/relief/lessons?teacher={name}&dates={TUE13}"))["lessons"]; assert len(k) == 1
        r = ok(c.post("/api/relief/absences", json=dict(teacher=name, dates=[TUE13], periods=None, reason="Medical", reason_text="", lessons=[dict(key=k[0]["key"], needed=True)]))); assert (r["teacher"], r["by"], r["how"]) == (name, me, "planned")
        assert c.put(f"/api/relief/absences/{r['id']}/lessons/{k[0]['key']}/relief", json=dict(relief=LEE)).status_code in (401, 403) and c.get(f"/api/relief/free?absent={name}&key={k[0]['key']}").status_code in (401, 403)
        assert ok(c.post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="x")))["cancelled"]["by"] == me
    other = as_(UMA).post("/api/relief/absences", json=dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", lessons=[])); assert other.status_code == 403
    r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", lessons=[]), PUB, EVE, "asked"); assert as_(QUIN).get(f"/api/relief/absences/{r['id']}").status_code == 200 and as_(UMA).get(f"/api/relief/absences/{r['id']}").status_code == 403

@t
def an_executive_is_sent_to_their_own_form():
    r = as_(OLA).post("/api/relief/absences", json=dict(dates=[TUE13], periods=None, reason="Medical", lessons=[])); assert r.status_code == 403 and "Submit absence" in r.get_json()["error"]

@t
def an_officer_sees_no_relief_teacher_before_it_is_sent_out():
    r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", lessons=[]), PUB, EVE, "asked"); x = r["lessons"][0]
    x.update(relief=LEE, relief_by="app", pick=dict(who=LEE, by="ai", reason="x", at=NOW[0])); AB._save(r)
    assert LEE not in as_(QUIN).get(URL + "/staff").get_data(as_text=True)

@t
def with_nothing_published():
    A.store.published = lambda: None
    try: r = ok(as_(OLA).post(URL, json=data())); assert r["reporting_officer"] == QUIN and ok(as_(OLA).get(URL + "/mine"))["absences"] and ok(as_(OLA).get("/api/relief/me"))["eas"]
    finally: A.store.published = lambda: PUB

@t
def a_change_made_on_what_is_no_more_is_refused():
    r = ok(as_(OLA).post(URL, json=data())); u = f"{URL}/{r['id']}"; ok(as_(TIM).post(u + "/change", json=dict(data(dates=[WED]), seen=0)))
    for path, body in (("/change", dict(data(start="09:00", end="12:00"), seen=0)), ("/cancel", dict(seen=0))):
        got = as_(OLA).post(u + path, json=body); assert (got.status_code, got.get_json()) == (400, dict(error=AB.LOOKED, stale=True)), got.get_json()
    assert AW.load(r["id"])["dates"] == [WED]; ok(as_(OLA).post(u + "/cancel", json=dict(seen=1)))
    got = as_(OLA).post(u + "/change", json=dict(data(dates=[FRI]), seen=1)); assert got.get_json() == dict(error=AB.CANCELLED, stale=True)

@t
def the_form_knows_each_persons_officer():
    AP.update(lambda d: d["people"][PIA].update(ro=None))
    try:
        assert ok(as_(TIM).get("/api/relief/me"))["away_ro"] == {HAL: None, LEE: None, OLA: QUIN, PIA: None, QUIN: None}
        assert ok(as_(TIM).post(URL, json=data(teacher=PIA, reporting_officer=HAL)))["reporting_officer"] == HAL, "chosen for this absence"
    finally: AP.update(lambda d: d["people"][PIA].update(ro=HAL))

@t
def those_who_left_are_offered_nowhere():
    AP.update(lambda d: d["people"][EVE].update(off=True))
    try: me = ok(as_(QUIN).get("/api/relief/me")); assert me["ask_for"] == [] and ok(as_(QUIN).get(URL + "/staff"))["people"] == [OLA]
    finally: AP.update(lambda d: d["people"][EVE].pop("off"))

@t
def a_badly_shaped_record_is_passed_over_everywhere():
    good = send(); base = dict(good, id="bad")
    for bad in (dict(dates=5), dict(dates=[1]), dict(dates=[]), dict(dates=["x"]), dict(changes=5), dict(changes=[3]), dict(teacher={}), dict(teacher=["x"]), dict(by=None), dict(reporting_officer=[]), dict(cancelled=3), dict(at=None), dict(start=5), dict(id="other")):
        store.write_json(os.path.join(AW.DIR, "bad.json"), dict(base, **bad)); assert [r["id"] for r in AW.all_records()] == [good["id"]] and AW.load("bad") is None, bad
        for me in (OLA, QUIN, LEE, TIM): ok(as_(me).get("/api/relief/me")); ok(as_(me).get(URL + "/mine")); ok(as_(me).get(URL + "/staff"))
        ok(as_(LEE).get(URL)); ok(as_(TIM).get("/api/relief/clear")); assert AW.rename({OLA: "Ola New"}) == 1 and AW.rename({"Ola New": OLA}) == 1

# ---- Telegram
CHAT = {QUIN: 11, HAL: 12, OLA: 13, PIA: 14, EVE: 15, TIM: 16}
@contextlib.contextmanager
def telegram(*names):
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"; was = TE.SYNC, OB._sleep; TE.SYNC, OB._sleep = True, lambda s: None
    with tgdb.db() as c:
        for x in ("links", "codes", "talks", "updates", "outbox", "buttons", "state"): c.execute(f"DELETE FROM {x}")
    LK.tries.fails.clear(); tg.PRACTICE_LOG.clear(); tgdb.set_state("bot", dict(username="practice_bot", base="https://app.example", at="2026-10-12T08:00:00+08:00", key=LK.key()))
    for n in names: LK.link(n, CHAT[n], None)
    try: yield
    finally:
        os.environ.pop("TELEGRAM_BOT_TOKEN"); TE.SYNC, OB._sleep = was

def heard():
    """{name: [text]} of what went since the last call, once every message due has been made and sent"""
    TE.sweep(); OB.send_due(); out = {}; name = {c: n for n, c in CHAT.items()}
    for m, p in tg.PRACTICE_LOG:
        if m == "sendMessage": out.setdefault(name[p["chat_id"]], []).append(p["text"])
    tg.PRACTICE_LOG.clear(); return out

@t
def the_officer_is_told_at_once_with_the_kind_of_reason_alone():
    with telegram(QUIN, OLA):
        r = ok(as_(OLA).post(URL, json=data(reason="Other", reason_text=WHY, remarks=NOTE, start="09:00", end="12:00"))); assert "officer_not_told" not in r
        assert heard() == {QUIN: ["Ola Office will be away on Tue 13 Oct (09:00 to 12:00): Other.\nNo relief is needed."]} and heard() == {}, "once"
        ok(as_(OLA).post(f"{URL}/{r['id']}/change", json=data(dates=[WED], why=WHY))); assert heard() == {QUIN: ["✏️ Ola Office's absence was changed. Now: Wed 14 Oct (whole day): Other."]}
        ok(as_(OLA).post(f"{URL}/{r['id']}/cancel", json=dict(why=WHY))); assert heard() == {QUIN: ["❌ Ola Office's absence on Wed 14 Oct was cancelled by Ola Office."]} and heard() == {}

@t
def the_person_is_told_when_somebody_else_does_it():
    with telegram(QUIN, OLA):
        r = ok(as_(QUIN).post(URL, json=data(teacher=OLA))); assert heard() == {OLA: ["Quin Office submitted an absence for you: Tue 13 Oct (whole day)."]}, "and not the officer, who did it"
        ok(as_(TIM).post(f"{URL}/{r['id']}/change", json=data(dates=[WED]))); got = heard(); assert got == {OLA: ["Tim Team changed your absence: Wed 14 Oct (whole day)."], QUIN: ["✏️ Ola Office's absence was changed. Now: Wed 14 Oct (whole day): EAS Only - Annual Leave."]}, got
        ok(as_(TIM).post(f"{URL}/{r['id']}/cancel", json={})); got = heard(); assert got[OLA] == ["Tim Team cancelled your absence: Wed 14 Oct (whole day)."] and len(got[QUIN]) == 1, got

@t
def one_changed_before_its_message_went_is_told_once_as_it_is():
    with telegram(QUIN):
        r = send(); TE.sweep(); AW.change(r["id"], data(dates=[WED]), who(OLA))
        assert heard() == {QUIN: ["Ola Office will be away on Wed 14 Oct (whole day): EAS Only - Annual Leave.\nNo relief is needed."]} and heard() == {}
        r = send(dates=[FRI]); TE.sweep(); AW.cancel(r["id"], "", who(OLA)); assert heard() == {}, "cancelled before anybody was told"
        r = send(dates=[FRI]); LS.today = lambda: datetime.date(2026, 10, 19); NOW[0] = "2026-10-19T09:00:00+08:00"; assert heard() == {}, "its days are over"

@t
def an_officer_whose_name_changed_is_not_told_again():
    with telegram(QUIN):
        send(); assert len(heard()[QUIN]) == 1
        AP.update(lambda d: (d["people"].update({"Quin New": d["people"].pop(QUIN)}), d["people"][OLA].update(ro="Quin New"))); AW.rename({QUIN: "Quin New"}); LK.link("Quin New", CHAT[QUIN], None)
        try: assert heard() == {}
        finally: AP.update(lambda d: (d["people"].update({QUIN: d["people"].pop("Quin New")}), d["people"][OLA].update(ro=QUIN)))

@t
def an_officer_who_sent_it_and_is_not_on_telegram_is_said_when_somebody_else_changes_it():
    with telegram(OLA):
        r = ok(as_(QUIN).post(URL, json=data(teacher=OLA))); assert "officer_not_told" not in r
        assert ok(as_(OLA).post(f"{URL}/{r['id']}/cancel", json={}))["officer_not_told"] == TE.NOT_TOLD.format(officer=QUIN)

@t
def an_officer_not_on_telegram_is_said_on_the_form():
    with telegram(OLA):
        assert ok(as_(OLA).post(URL, json=data()))["officer_not_told"] == TE.NOT_TOLD.format(officer=QUIN)
        assert "officer_not_told" not in ok(as_(QUIN).post(URL, json=data(teacher=OLA, dates=[FRI])))

def handle(u):
    with A.app.test_request_context(): BO.handle(u)          # as the hook does
def say(chat, text): handle(dict(update_id=1, message=dict(message_id=5, date=0, chat=dict(id=chat, type="private"), text=text, **{"from": dict(id=chat, is_bot=False, first_name="T")})))
def answered(): got = [p["text"] for m, p in tg.PRACTICE_LOG if m == "sendMessage"]; tg.PRACTICE_LOG.clear(); return got

@t
def an_executive_links_and_is_told_of_absent():
    with telegram():
        assert ok(as_(QUIN).get("/api/relief/telegram"))["linked"] is False; c = ok(as_(QUIN).post("/api/relief/telegram/code", json={}))["code"]
        say(11, "/start " + c); assert answered() == [BO.HELLO_OWN.format(name=QUIN)] and LK.chat_of(QUIN) is None and LK.chat_of(QUIN, own=True) == 11 and LK.name_of(11) is None and QUIN not in LK.reachable() and LK.reachable(own=True) == {QUIN: 11}
        for x in ("/relief", "hello", "/help"): say(11, x)
        assert answered() == [BO.USE_ABSENT, BO.ONLY_TOLD, BO.HELLO_OWN.format(name=QUIN)] and not any(LK.tries.fails.values())
        assert OB.queue("k", QUIN, "x", kind="relief") is False and OB.queue("k2", QUIN, "x", kind="planned") is False
        say(11, "/stop"); assert answered() == [BO.STOPPED] and LK.linked() == {}
        LK.link(QUIN, 11, None); assert as_(QUIN).delete("/api/relief/telegram/link").status_code == 200 and LK.linked() == {}

@t
def an_executive_who_is_a_teachers_officer_is_told_of_relief_asked_for():
    with telegram(QUIN):
        r = AB.new(dict(teacher=EVE, dates=[TUE13], periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=QUIN, lessons=[]), PUB, EVE, "asked")
        assert heard() == {QUIN: ["Eve Teacher is away on Tue 13 Oct (whole day): Medical.\nRelief is being arranged."]}
        AB.cancel(r["id"], WHY, EVE); got = heard(); assert len(got[QUIN]) == 1 and WHY not in str(got), got

@t
def the_relief_team_is_told_once_when_lessons_come_up():
    day_ = next(d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Wed")); extra = [L(day_, p, 1, "1C", "Science", EVE) for p in (3, 6)]
    with telegram(TIM, EVE):
        r = send(EVE, dates=[WED], reason="Other", reason_text=WHY); assert TIM not in heard()
        PUB["model"]["lessons"] += extra[:1]
        try:
            LS.today = lambda: datetime.date(2026, 10, 12); got = heard(); assert got == {TIM: ["Eve Teacher is away on Wed 14 Oct, sent in with no lessons to cover. They have lessons then now, and no relief was asked for."]}, got
            PUB["model"]["lessons"] += extra[1:]; assert heard() == {}, "once"
            assert TE._awayneeds_true(dict(id=r["id"]), TIM) is True; AW.cancel(r["id"], "", who(EVE)); assert TE._awayneeds_true(dict(id=r["id"]), TIM) is False
        finally: PUB["model"]["lessons"][:] = [x for x in PUB["model"]["lessons"] if x not in extra]

@t
def the_form_is_told_when_nothing_needs_covering():
    ask = lambda q, n=EVE: ok(as_(n).get("/api/relief/lessons?" + q))["nothing"]
    assert ask(f"dates={WED}") is True and ask(f"dates={TUE13}") is False and ask(f"dates={TUE13},{WED}") is False and ask(f"dates={TUE13}&from=8&to=9") is True and ask(f"dates={TUE13}&from=2&to=9") is False
    r = ok(as_(EVE).post(URL, json=dict(teacher="", dates=[TUE13], periods=[8, 9], reason="Other", reason_text=WHY, remarks="", reporting_officer=QUIN))); assert (r["eas"], r["taught"], r["start"]) == (True, True, "12:00")

@t
def with_nothing_published_the_whole_page_works():
    A.store.published = lambda: None; AP.update(lambda d: d["people"][PIA].update(ro=None))
    try:
        c = as_(PIA); assert ok(as_(OLA).get("/api/relief/me"))["ro"] == QUIN and ok(as_(QUIN).get("/api/relief/me"))["reports"] and ok(c.get("/api/relief/absences/mine")) == dict(absences=[])
        assert QUIN in [p["name"] for p in ok(c.get("/api/relief/people"))]; assert ok(c.post(URL, json=data(reporting_officer=QUIN)))["reporting_officer"] == QUIN
        with telegram(QUIN): send(dates=[WED]); assert len(heard()[QUIN]) == 2 and heard() == {}, "and the officer is told"
    finally: A.store.published = lambda: PUB; AP.update(lambda d: d["people"][PIA].update(ro=HAL))

# ---- /absent: the same absence, sent on Telegram
CHAT[LEE] = 17
def last():
    """(text, [[(label, token)]]) of the question asked last, its buttons as they are now"""
    text = rows = n = None
    for m, p in tg.PRACTICE_LOG:
        kb = [[(b["text"], b.get("callback_data")) for b in row] for row in (p.get("reply_markup") or {}).get("inline_keyboard", [])]
        if m == "sendMessage": text, rows = p["text"], kb
        elif m == "editMessageReplyMarkup" and kb: rows = kb
    return text, rows
def labels(): return [b for row in last()[1] for b, _ in row]
def tap(chat, *names):
    """each button pressed in turn -> what the last press was answered"""
    for label in names:
        token = next(t for row in last()[1] for b, t in row if b == label)
        press(chat, token)
    return [p for m, p in tg.PRACTICE_LOG if m == "answerCallbackQuery"][-1].get("text")
def press(chat, token): handle(dict(update_id=2, callback_query=dict(id="q", data=token, message=dict(message_id=9, chat=dict(id=chat, type="private"), text="x"), **{"from": dict(id=chat, is_bot=False, first_name="T")})))
def talks():
    with tgdb.db() as c: return [dict(r) for r in c.execute("SELECT * FROM talks")]

@t
def absent_sends_an_eas_absence_and_tells_the_officer():
    with telegram(OLA, QUIN):
        say(13, "/absent"); assert last()[0] == f"Hi {OLA}. Which day are you away?" and labels() == ["Today, Mon 12 Oct", "Tomorrow, Tue 13 Oct", "Several days", "Another day"]
        tap(13, "Tomorrow, Tue 13 Oct"); assert last()[0] == "Whole day, or part of the day?" and labels() == ["Whole day", "Part of the day"]
        tap(13, "Whole day"); assert last()[0] == "Reason?" and "EAS Only - Annual Leave" in labels()
        tap(13, "EAS Only - Annual Leave"); assert last()[0] == f"Away on Tue 13 Oct (whole day)\nReason: EAS Only - Annual Leave\nReporting officer: {QUIN}" and labels() == ["Send", "Start again"], "no lesson, no work, and the officer set is not asked for"
        assert AW.all_records() == [], "nothing before Send"
        tap(13, "Send"); r, = AW.all_records()
        assert (r["teacher"], r["by"], r["dates"], r["start"], r["end"], r["reason"], r["reporting_officer"]) == (OLA, OLA, [TUE13], None, None, "EAS Only - Annual Leave", QUIN) and "taught" not in r and AB.all_records() == [] and talks() == []
        assert f"✅ Sent: away on Tue 13 Oct (whole day). {QUIN} will be told." in [p.get("text") for m, p in tg.PRACTICE_LOG]
        assert [x for x in heard()[QUIN]] == [f"{OLA} will be away on Tue 13 Oct (whole day): EAS Only - Annual Leave.\nNo relief is needed."]
        e = H.read(kinds=["relief"], limit=1)[0]; assert e["who"] == OLA and e["via"] == "telegram" and "Annual" not in e["text"], e

@t
def absent_takes_part_of_a_day_and_a_typed_reason():
    with telegram(OLA):
        say(13, "/absent"); tap(13, "Today, Mon 12 Oct", "Part of the day"); assert last()[0] == "From what time?" and labels()[0] == "07:00" and labels()[-1] == "17:30" and len(labels()) == 22
        tap(13, "14:00"); assert last()[0] == "Until what time?" and labels()[0] == "14:30" and labels()[-1] == "18:00"
        tap(13, "16:30", "Others"); assert last()[0] == "Say why in one line."
        tg.PRACTICE_LOG.clear(); say(13, WHY); assert last()[0].startswith("Away on Mon 12 Oct (14:00 to 16:30)\nReason: Other\n") and not any(WHY in str(p) for m, p in tg.PRACTICE_LOG), "never said back"
        tap(13, "Send"); r, = AW.all_records(); assert (r["start"], r["end"], r["reason"], r["reason_text"]) == ("14:00", "16:30", "Other", WHY)
        assert any(TE.NOT_TOLD.format(officer=QUIN) in str(p.get("text")) for m, p in tg.PRACTICE_LOG), "the officer is not on Telegram"

@t
def absent_takes_several_weekdays_and_offers_no_weekend():
    with telegram(OLA):
        say(13, "/absent"); tap(13, "Several days"); assert "in the app" in last()[0] and len(labels()) == 11 and not any(x.startswith(("Sat", "Sun")) for x in labels())
        tap(13, "Wed 14 Oct", "Fri 16 Oct"); assert "✓ Wed 14 Oct" in labels()
        tap(13, "Done", "Whole day", "Personal - Reservist", "Send"); r, = AW.all_records(); assert r["dates"] == [WED, FRI]
        NOW[0] = "2026-10-17T09:00:00+08:00"; LS.today = lambda: datetime.date(2026, 10, 17); tg.PRACTICE_LOG.clear()
        say(13, "/absent"); assert labels() == ["Several days", "Another day"], "a Saturday: neither today nor tomorrow"

@t
def absent_asks_for_an_officer_when_none_is_set():
    with telegram(QUIN):
        say(11, "/absent"); tap(11, "Today, Mon 12 Oct", "Whole day", "Personal - Reservist"); assert last()[0] == "Who is your reporting officer? Type part of their name."
        say(11, "hal"); assert labels() == [HAL]; tap(11, HAL, "Send"); r, = AW.all_records(); assert r["reporting_officer"] == HAL
        tg.PRACTICE_LOG.clear(); say(11, "/absent"); tap(11, "Tomorrow, Tue 13 Oct", "Whole day", "Personal - Reservist"); assert last()[0] == f"Your reporting officer is {HAL}. Right?" and labels() == ["Yes", "Someone else"]
        tap(11, "Yes", "Send"); assert len(AW.all_records()) == 2

@t
def absent_refuses_the_same_day_twice_and_starts_again():
    with telegram(OLA):
        send(); say(13, "/absent"); said = tap(13, "Tomorrow, Tue 13 Oct", "Whole day", "Personal - Reservist", "Send")
        assert said == AW.TWICE.format(name=OLA) and len(AW.all_records()) == 1 and len(talks()) == 1, "the talk is kept"
        tap(13, "Start again"); assert last()[0].startswith("Hi "); tap(13, "Today, Mon 12 Oct", "Whole day", "Personal - Reservist", "Send"); assert len(AW.all_records()) == 2

@t
def absent_can_be_left_and_sends_nothing():
    with telegram(OLA):
        say(13, "/absent"); tap(13, "Today, Mon 12 Oct"); old = last()[1][0][0][1]; tg.PRACTICE_LOG.clear(); say(13, "/cancel"); assert answered() == ["Cancelled: nothing was sent."] and talks() == []
        press(13, old); assert [p["text"] for m, p in tg.PRACTICE_LOG if m == "answerCallbackQuery"] == [BO.OLD_BUTTON]
        say(13, "/absent"); tap(13, "Today, Mon 12 Oct"); tg.PRACTICE_LOG.clear(); say(13, "/help"); assert answered() == ["Your absence was not sent. Send /absent to start again.", BO.HELLO_OWN.format(name=OLA)] and AW.all_records() == []

@t
def absent_is_for_those_with_no_lessons():
    with telegram(EVE, LEE):
        say(15, "/absent"); assert answered() == [BO.USE_RELIEF] and talks() == [], "a teacher asks for relief"
        say(17, "/absent"); tap(17, "Today, Mon 12 Oct", "Whole day", "Personal - Reservist"); say(17, "hal"); tap(17, HAL, "Send"); r, = AW.all_records(); assert r["teacher"] == LEE and r["taught"] is True
        tg.PRACTICE_LOG.clear(); say(99, "/absent"); assert answered() == [BO.NOT_LINKED]

@t
def absent_works_with_nothing_published():
    A.store.published = lambda: None
    try:
        with telegram(OLA): say(13, "/absent"); tap(13, "Today, Mon 12 Oct", "Whole day", "Personal - Reservist", "Send"); assert len(AW.all_records()) == 1
    finally: A.store.published = lambda: PUB

@t
def the_bots_menu_is_sent_again_once_it_has_changed():
    from relief import tgweb as TW
    with telegram():
        menus = lambda: [p for m, p in tg.PRACTICE_LOG if m == "setMyCommands"]
        TW.menu(); TW.menu(); assert len(menus()) == 1 and [x["command"] for x in menus()[0]["commands"]] == ["relief", "absent", "stop", "help"]
        tgdb.set_state("bot", None); tgdb.set_state("menu", None); TW.menu(); assert len(menus()) == 1, "no bot connected"
    assert TW.menu in TE.MINUTE or os.environ.get("RELIEF_JOBS") != "on"

print(COUNT, "relief away tests passed")
