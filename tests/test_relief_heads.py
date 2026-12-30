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

# ---- the routes
def as_(name):
    c = A.app.test_client()
    with c.session_transaction() as q: q.update(who=name, via="code", n=AP.record(AP.load(), name)["n"])
    return c
def q(v): return urllib.parse.quote(v, safe="")
def ok(r):
    assert r.status_code == 200, (r.status_code, r.get_json()); return r.get_json()
def no(r, code, text): assert (r.status_code, r.get_json()) == (code, {"error": text}), (r.status_code, r.get_json())
def sent(teacher=EVE, dates=(TUE13,), **kw): return dict(dict(teacher=teacher, dates=list(dates), periods=None, reason="Medical", reason_text="", remarks="", reporting_officer="", lessons=[]), **kw)
def les_url(r, k, what="relief"): return f"/api/relief/absences/{r['id']}/lessons/{q(k)}/{what}"
def not_head(name): return HD.NOT_HEAD.format(name=name)

@t
def only_the_ro_submits_for_somebody_else():
    for me in (ANN, DAN, CAY): no(as_(me).post("/api/relief/absences", json=sent()), 403, HD.NOT_RO)
    assert AB.all_records() == []
    r = ok(as_(ROB).post("/api/relief/absences", json=sent())); assert (r["by"], r["how"], r["reporting_officer"]) == (ROB, "planned", ROB)
    ok(as_(TIM).post("/api/relief/absences", json=sent(teacher=SAM))); ok(as_(ANN).post("/api/relief/absences", json=sent(teacher=ANN, reporting_officer=ROB)))
    no(as_(FAY).post("/api/relief/absences", json=sent()), 403, "Only management and the relief team plan relief for a colleague.")

@t
def an_ro_who_is_no_head_sends_the_request_alone():
    for extra in (dict(relief=FAY), dict(self_study=True)):
        no(as_(ROB).post("/api/relief/absences", json=sent(lessons=[dict(key=K2, **extra)])), 403, not_head(EVE))
        no(as_(ANN).post("/api/relief/absences", json=sent(teacher=ANN, reporting_officer=ROB, lessons=[dict(key=key(ANN, 4), **extra)])), 403, not_head(ANN))
    assert AB.all_records() == []
    AP.update(lambda d: d["people"][EVE].update(ro=ANN))
    try:
        r = ok(as_(ANN).post("/api/relief/absences", json=sent(lessons=[dict(key=K2, relief=FAY)]))); assert next(x for x in r["lessons"] if x["key"] == K2)["covers"][0]["state"] == "approved"
        KM = key(EVE, 8, MON12); no(as_(ANN).post("/api/relief/absences", json=sent(dates=(MON12,), lessons=[dict(key=KM, relief=FAY)])), 400, AB.DAY_OF)
        no(as_(ANN).post("/api/relief/absences", json=sent(dates=(MON12,), lessons=[dict(key=KM, self_study=True)])), 400, AB.DAY_OF)
        ok(as_(ANN).post("/api/relief/absences", json=sent(dates=(MON12,))))
    finally: AP.update(lambda d: d["people"][EVE].update(ro=ROB))

@t
def the_lists_are_for_who_may_use_them():
    url = f"/api/relief/lessons?teacher={q(EVE)}&dates={TUE13}"
    for me in (ROB, ANN, CAY, TIM): ok(as_(me).get(url))
    no(as_(DAN).get(url), 403, HD.NOT_RO)
    for what in ("free", "combine"):
        url = f"/api/relief/{what}?absent={q(EVE)}&key={q(K2)}"
        for me in (ANN, CAY, TIM): ok(as_(me).get(url))
        for me in (ROB, DAN): no(as_(me).get(url), 403, not_head(EVE))
        no(as_(ANN).get(f"/api/relief/{what}?absent={q(ANN)}&key={q(key(ANN, 4))}"), 403, not_head(ANN))

@t
def only_the_two_heads_assign():
    r = ask()
    for me in (ROB, DAN):
        no(as_(me).put(les_url(r, K2), json=dict(relief=FAY)), 403, not_head(EVE)); no(as_(me).post(les_url(r, K2, "self-study")), 403, not_head(EVE))
    ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY))); assert les(r, K2)["approved"]["by"] == ANN
    no(as_(BEN).put(les_url(r, K2), json=dict(relief=SAM)), 400, AB.APPROVED_ALREADY); no(as_(BEN).put(les_url(r, K2), json=dict(relief=None)), 400, AB.APPROVED_ALREADY)
    ok(as_(ANN).put(les_url(r, K2), json=dict(relief=None))); assert les(r, K2)["relief"] is None
    own = ask(teacher=ANN); ka = key(ANN, 4)
    no(as_(ANN).put(les_url(own, ka), json=dict(relief=FAY)), 403, not_head(ANN)); ok(as_(BEN).put(les_url(own, ka), json=dict(relief=FAY)))

@t
def on_the_day_only_the_team_assigns():
    KM = key(EVE, 8, MON12); r = ask(dates=(TUE13,)); ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY)))
    today = ask(teacher=EVE, dates=(MON12,)); no(as_(ANN).put(les_url(today, KM), json=dict(relief=FAY)), 400, AB.DAY_OF); no(as_(ANN).post(les_url(today, KM, "self-study")), 400, AB.DAY_OF)
    ok(as_(TIM).put(les_url(today, KM), json=dict(relief=FAY)))
    real, was = LS.today, NOW[0]; LS.today, NOW[0] = (lambda: datetime.date(2026, 10, 13)), "2026-10-13T07:30:00+08:00"
    try: no(as_(ANN).put(les_url(r, K2), json=dict(relief=None)), 400, AB.DAY_OF); no(as_(ANN).put(les_url(r, K5), json=dict(relief=FAY)), 400, AB.DAY_OF)
    finally: LS.today, NOW[0] = real, was

@t
def the_ro_corrects_and_cancels_but_does_not_choose():
    r = ok(as_(ROB).post("/api/relief/absences", json=sent()))
    assert all(x["may_choose"] is False for x in r["lessons"]), "the page offers no choice"
    p = ok(as_(ROB).post(f"/api/relief/absences/{r['id']}/change/preview", json=dict(dates=[TUE13, WED14], periods=None))); assert p["added"]
    ok(as_(ROB).post(les_url(r, K5, "not-needed"), json={})); ok(as_(ROB).post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="Back")))

@t
def a_backup_is_the_teams_alone():
    r = ask(); rec = AB.load(r["id"]); rec.update(how="planned", by=ANN, exams="e1"); AB._save(rec)
    no(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY)), 403, HD.BACKUP); no(as_(ANN).post(les_url(r, K2, "self-study")), 403, HD.BACKUP)
    assert not any(row["assign"] for d in ok(as_(ANN).get("/api/relief/ahead"))["days"] for row in d["rows"])
    ok(as_(TIM).put(les_url(r, K2), json=dict(relief=FAY)))

@t
def a_head_chosen_on_a_backup_before_cannot_change_it():
    r = ask(); AB.choose(r["id"], K2, FAY, ANN, PUB); rec = AB.load(r["id"]); rec.update(how="planned", by=ANN, exams="e1"); AB._save(rec)
    no(as_(ANN).put(les_url(r, K2), json=dict(relief=None)), 403, HD.BACKUP); assert les(r, K2)["relief"] == FAY and CV.planned_by(les(r, K2)) == ANN

@t
def the_other_head_does_not_undo_a_choice_with_self_study():
    r = ask(); ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY)))
    no(as_(BEN).post(les_url(r, K2, "self-study")), 400, AB.APPROVED_ALREADY); assert les(r, K2)["relief"] == FAY
    ok(as_(ANN).post(les_url(r, K2, "self-study"))); assert AB.self_study(les(r, K2))

@t
def a_head_does_not_undo_the_relief_teams_self_study():
    r = ask(); ok(as_(TIM).post(les_url(r, K2, "self-study"))); no(as_(ANN).post(les_url(r, K2, "needed")), 400, AB.NOT_YOURS); assert AB.self_study(les(r, K2))
    ok(as_(TIM).post(les_url(r, K2, "needed"))); ok(as_(ANN).post(les_url(r, K2, "self-study"))); ok(as_(BEN).post(les_url(r, K2, "needed"))); assert les(r, K2)["needed"], "one of the two heads' own mark: either takes it off"

@t
def a_page_open_since_before_another_save_does_not_wipe_the_heads():
    was = store.read_json(RS.PATH, {})
    try:
        c = as_(TIM); first = ok(c.get("/api/relief/settings"))["settings"]; second = dict(first)
        H.store.now, real = (lambda: "2026-10-12T09:30:00+08:00"), H.store.now
        try: ok(c.put("/api/relief/settings", json=dict(first, heads={"Science": [ANN]})))
        finally: H.store.now = real
        no(c.put("/api/relief/settings", json=dict(second, heads={})), 400, RS.CHANGED.format(name=TIM)); assert RS.load(PUB)["heads"] == {"Science": [ANN]}
        again = ok(c.get("/api/relief/settings"))["settings"]; ok(c.put("/api/relief/settings", json=dict(again, heads={"Science": [BEN]})))
        old = {k: v for k, v in second.items() if k not in ("heads", "heads_at")}; ok(c.put("/api/relief/settings", json=old)); assert RS.load(PUB)["heads"] == {"Science": [BEN]}, "a page from before heads were a setting: as before"
    finally: store.write_json(RS.PATH, was)

@t
def the_first_save_ever_is_not_wiped_either():
    was = store.read_json(RS.PATH, {})
    try:
        for start in ({}, {"rules": ["Use planned relief first."]}, {"rules": ["Use planned relief first."], "saved_at": "2026-12-01T09:00:00+08:00", "saved_by": TIM}):   # never saved; a file with no date; as before heads were a setting
            store.write_json(RS.PATH, start); c = as_(TIM); first = ok(c.get("/api/relief/settings"))["settings"]; second = dict(first)
            ok(c.put("/api/relief/settings", json=dict(first, heads={"Science": [ANN]})))
            no(c.put("/api/relief/settings", json=dict(second, heads={})), 400, RS.CHANGED.format(name=TIM)); assert RS.load(PUB)["heads"] == {"Science": [ANN]}, start
    finally: store.write_json(RS.PATH, was)

@t
def a_head_takes_self_study_off_again():
    r = ask(); ok(as_(ANN).post(les_url(r, K2, "self-study"))); no(as_(DAN).post(les_url(r, K2, "needed")), 400, AB.NOT_YOURS)
    ok(as_(BEN).post(les_url(r, K2, "needed"))); assert les(r, K2)["needed"]
    ok(as_(EVE).post(les_url(r, K5, "not-needed"), json={})); no(as_(ANN).post(les_url(r, K5, "needed")), 400, AB.NOT_YOURS)

@t
def a_head_reaches_what_they_entered_before():
    r = ask(by=DAN); ok(as_(DAN).get(f"/api/relief/absences/{r['id']}")); no(as_(DAN).put(les_url(r, K2), json=dict(relief=FAY)), 403, not_head(EVE))
    ok(as_(DAN).post(les_url(r, K5, "not-needed"), json={})); ok(as_(DAN).post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="Back")))

def assigns(me): return {row["ckey"]: row["assign"] for d in ok(as_(me).get("/api/relief/ahead"))["days"] for row in d["rows"]}

@t
def ahead_says_what_each_may_assign():
    r = ask(dates=(TUE13, WED14)); s = ask(teacher=SAM); KS = key(SAM, 3)
    assert assigns(ANN) == {K2: "choose", K5: "choose", KW: "choose", KS: "choose"} and assigns(CAY) == {K2: "choose", K5: "choose", KW: "choose", KS: None}
    assert set(assigns(DAN).values()) == set(assigns(ROB).values()) == set(assigns(TIM).values()) == {None}
    AB.choose(r["id"], K2, FAY, ANN, PUB); assert assigns(ANN)[K2] == "change" and assigns(BEN)[K2] is None

@t
def ahead_builds_who_once():
    ask(dates=(TUE13, WED14)); ask(teacher=SAM); n, real = [], HD.Who
    class Counted(real):
        def __init__(self, *a, **k): n.append(1); super().__init__(*a, **k)
    HD.Who = Counted
    try: ok(as_(ANN).get("/api/relief/ahead")); ok(as_(ANN).get("/api/relief/absences"))
    finally: HD.Who = real
    assert len(n) == 2, "one a request"

@t
def the_ro_comes_from_the_account():
    r = ok(as_(EVE).post("/api/relief/absences", json=sent(reporting_officer=DAN))); assert r["reporting_officer"] == ROB
    r = ok(as_(FAY).get("/api/relief/me")); assert r["ro"] is None
    r = ok(as_(TIM).post("/api/relief/absences", json=sent(teacher=SAM))); assert r["reporting_officer"] == ROB, "a request the team enters tells the officer too"
    r = ok(as_(CAY).post("/api/relief/absences", json=sent(teacher=CAY, reporting_officer=DAN))); assert r["reporting_officer"] == DAN, "none set: the one chosen"
    no(as_(ANN).post("/api/relief/absences", json=sent(teacher=ANN)), 400, "Choose your reporting officer.")

@t
def me_says_whom_and_which_departments():
    def me(n): return {k: v for k, v in ok(as_(n).get("/api/relief/me")).items() if k in ("reports", "heads_for", "ro", "can_plan")}
    assert me(ROB) == dict(reports=[EVE, SAM], heads_for=[], ro=None, can_plan=True) and me(ANN) == dict(reports=[], heads_for=["Science"], ro=None, can_plan=False)
    assert me(EVE) == dict(reports=[], heads_for=[], ro=ROB, can_plan=False) and me(TIM)["can_plan"] is True
    r = ask(by=DAN); assert me(DAN)["can_plan"] is True, "what they entered before is still theirs to open"
    assert len(ok(as_(DAN).get("/api/relief/absences/planned"))["absences"]) == 1; ok(as_(DAN).post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="Back")))
    assert me(DAN)["can_plan"] is False

# ---- NTL
def ntl(me, r, keys, on=True): return as_(me).put(f"/api/relief/absences/{r['id']}/ntl", json=dict(keys=list(keys), on=on))
def HIST(): return [e for e in H.read() if e.get("kind") == "relief"]
def ahead_row(me, k): return next(row for d in ok(as_(me).get("/api/relief/ahead"))["days"] for row in d["rows"] if row["key"] == k)

@t
def ntl_lets_the_ai_pick_before_19_00():
    r = ask(); st = RS.load(PUB); w = lambda k: FL.waits_until(st, PUB, AB.load(r["id"]), les(r, k), les(r, k), NOW[0])
    assert w(K2).isoformat() == w(K5).isoformat() == "2026-10-12T19:00:00+08:00"
    ok(ntl(ANN, r, [K2])); assert w(K2) is None and w(K5) is not None and les(r, K2)["ntl"] == dict(by=ANN, at=NOW[0]) and "ntl" not in les(r, K5)
    FL.run(ids=[r["id"]], early=False, call=lambda d: dict(label="Teacher 1", reason="Teacher 1 is free then.")); x = les(r, K2)
    assert CV.state(AB.load(r["id"]), x, x) == "waiting" and x["relief"] and not x.get("approved") and les(r, K5)["relief"] is None, "for the relief team to approve"

@t
def ntl_for_a_whole_request_is_one_save_and_one_history_entry():
    r = ask(); n = len(HIST()); ok(ntl(CAY, r, [K2, K5])); got = HIST(); assert len(got) == n + 1 and "2 lessons left to the relief team (NTL)" in got[-1]["text"] + got[0]["text"]
    ok(ntl(CAY, r, [K2, K5])); assert len(HIST()) == n + 1, "nothing new: no entry"
    assert [ahead_row(ANN, k)["ntl"] for k in (K2, K5)] == [dict(by=CAY, at=NOW[0])] * 2

@t
def ntl_is_for_the_two_heads():
    r = ask()
    for me in (DAN, ROB): no(ntl(me, r, [K2]), 403, not_head(EVE))
    no(ntl(FAY, r, [K2]), 403, "This absence is not yours to open."); no(ntl(EVE, r, [K2]), 403, "Only management and the relief team choose relief teachers.")
    for bad in ([], [5], ["nokey"], "x"): no(as_(ANN).put(f"/api/relief/absences/{r['id']}/ntl", json=dict(keys=bad, on=True)), 400, AB.CHANGED if bad == ["nokey"] else AB.WRONG)
    no(as_(ANN).put(f"/api/relief/absences/{r['id']}/ntl", json=dict(keys=[K2])), 400, AB.WRONG); assert "ntl" not in les(r, K2)
    row = ahead_row(ANN, K2); assert (row["mine"], row["may_ntl"], row["ntl"]) == (True, True, None); row = ahead_row(DAN, K2); assert (row["mine"], row["may_ntl"]) == (False, False)
    own = ask(teacher=ANN); row = ahead_row(ANN, key(ANN, 4)); assert (row["mine"], row["may_ntl"]) == (False, False)

@t
def one_key_refused_changes_none():
    r = ask(); AB.choose(r["id"], K5, FAY, ANN, PUB); no(ntl(BEN, r, [K2, K5]), 400, AB.APPROVED_ALREADY); assert "ntl" not in les(r, K2)

@t
def ntl_is_refused_once_somebody_is_approved():
    r = ask(); ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY)))
    for me in (ANN, BEN): no(ntl(me, r, [K2]), 400, AB.APPROVED_ALREADY)
    assert les(r, K2)["relief"] == FAY and ahead_row(ANN, K2)["may_ntl"] is False
    ok(as_(BEN).post(les_url(r, K5, "self-study"))); no(ntl(BEN, r, [K5]), 400, AB.NO_NEED)

@t
def ntl_is_refused_on_the_day():
    r = ask(); real = LS.today; LS.today = lambda: datetime.date(2026, 10, 13)
    try: no(ntl(ANN, r, [K5]), 400, AB.DAY_OF)
    finally: LS.today = real

@t
def either_head_takes_it_off():
    r = ask(); ok(ntl(ANN, r, [K2])); ok(ntl(BEN, r, [K2], on=False)); assert "ntl" not in les(r, K2) and FL.waits_until(RS.load(PUB), PUB, AB.load(r["id"]), les(r, K2), les(r, K2), NOW[0])

@t
def choosing_somebody_not_needed_self_study_and_cancel_clear_it():
    steps = [lambda r: as_(BEN).put(les_url(r, K2), json=dict(relief=FAY)), lambda r: as_(EVE).post(les_url(r, K2, "not-needed"), json={}), lambda r: as_(ANN).post(les_url(r, K2, "self-study")),
             lambda r: as_(EVE).post(f"/api/relief/absences/{r['id']}/cancel", json=dict(why="Back"))]
    for step in steps:
        r = ask(); ok(ntl(ANN, r, [K2])); ok(step(r)); assert "ntl" not in les(r, K2)
        if not AB.load(r["id"])["cancelled"]: AB.cancel(r["id"], "x", EVE)

@t
def a_correction_that_keeps_the_lesson_keeps_it():
    r = ask(); ok(ntl(ANN, r, [K2])); url = f"/api/relief/absences/{r['id']}/change"; b = dict(dates=[TUE13, WED14], periods=None)
    p = ok(as_(EVE).post(url + "/preview", json=b)); ok(as_(EVE).post(url, json=dict(b, why="", shown=dict(added=[x["key"] for x in p["added"]], gone=[]))))
    assert les(r, K2)["ntl"]["by"] == ANN and "ntl" not in les(r, KW)

@t
def taking_it_off_leaves_the_waiting_pick():
    r = ask(); ok(ntl(ANN, r, [K2])); CV.set_pick(r["id"], K2, dict(who=FAY, by="ai", reason="Free.", at=NOW[0]), PUB, RS.load(PUB)); ok(ntl(ANN, r, [K2], on=False))
    assert les(r, K2)["relief"] == FAY and assigns(ANN)[K2] == "choose"; ok(as_(ANN).put(les_url(r, K2), json=dict(relief=ROB))); assert les(r, K2)["relief"] == ROB

@t
def assign_and_ntl_at_once():
    import threading
    for _ in range(5):
        r = ask(); got = []; go = threading.Barrier(2)
        def do(f): go.wait(); got.append((f.__name__, (lambda v: (v.status_code, (v.get_json() or {}).get("error")))(f())))
        def assign(): return as_(ANN).put(les_url(r, K2), json=dict(relief=FAY))
        def leave(): return ntl(BEN, r, [K2])
        ts = [threading.Thread(target=do, args=(f,)) for f in (assign, leave)]; [x.start() for x in ts]; [x.join() for x in ts]
        got = dict(got); x = les(r, K2); assert got["assign"][0] == 200 and x["relief"] == FAY and "ntl" not in x, got
        assert got["leave"] in ((200, None), (400, AB.APPROVED_ALREADY)); AB.cancel(r["id"], "x", EVE)

@t
def the_absent_teacher_is_not_told_who_left_it():
    r = ask(); ok(ntl(ANN, r, [K2])); assert "ntl" not in str(ok(as_(EVE).get(f"/api/relief/absences/{r['id']}")))

# ---- who reads the reason
WHY, LEFT = "Made-up private words", "Made-up remark words"
def says(me, path): return as_(me).get(path).get_data(as_text=True)

@t
def only_the_ro_the_team_the_teacher_and_the_sender_read_the_reason():
    r = ask(by=ROB, reason="Other", reason_text=WHY, remarks=LEFT); one = f"/api/relief/absences/{r['id']}"
    for me in (ANN, BEN, CAY, DAN):
        got = ok(as_(me).get(one)); assert got["private"] is True and not {"reason", "reason_text", "remarks"} & set(got), (me, got)
        assert got["teacher"] == EVE and len(got["lessons"]) == 2 and got["reporting_officer"] == ROB, "the rest is there"
        for path in ("/api/relief/absences", one, "/api/relief/ahead", f"/api/relief/today?date={TUE13}", "/api/relief/absences/planned", f"/api/relief/planned.csv?start={TUE13}"):
            text = says(me, path); assert WHY not in text and LEFT not in text, (me, path)
    for me in (ROB, TIM):
        got = ok(as_(me).get(one)); assert (got["reason"], got["reason_text"], got["remarks"]) == ("Other", WHY, LEFT) and "private" not in got, me
        assert WHY in says(me, "/api/relief/absences") and LEFT in says(me, f"/api/relief/planned.csv?start={TUE13}"), me
    got = ok(as_(EVE).get(one)); assert got["reason_text"] == WHY and "remarks" not in got and "private" not in got

@t
def a_save_by_a_head_does_not_answer_with_the_reason():
    r = ask(reason="Other", reason_text=WHY)
    for a in (as_(ANN).put(les_url(r, K2), json=dict(relief=FAY)), ntl(ANN, r, [K5])): got = ok(a); assert WHY not in str(got) and got["private"] is True
    assert AB.load(r["id"])["reason_text"] == WHY, "kept in the request"

@t
def the_ro_of_the_request_or_of_the_person_now_and_the_sender_read_it():
    r = dict(ask(reason="Other", reason_text=WHY), reporting_officer=DAN); w = lambda me: who(me).may_read(r)
    assert w(DAN) and w(ROB) and w(EVE) and w(TIM) and not w(ANN) and not w(CAY)
    assert who(ANN).may_read(dict(r, by=ANN)) and who(ANN).may_read(dict(r, exams=dict(id="e", kind="exam"))), "an exam's duty is no private reason"

@t
def a_typed_why_is_as_private_as_the_reason():
    r = ask(by=ROB); AB.not_needed(r["id"], K5, WHY, ROB, pub=PUB); CV.change(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); one = f"/api/relief/absences/{r['id']}"
    assert WHY not in says(ANN, one) and WHY in says(ROB, one) and ok(as_(ANN).get(one))["lessons"][1]["not_needed"]["by"] == ROB
    AB.cancel(r["id"], WHY, ROB); assert WHY not in says(ANN, one) and WHY not in says(ANN, "/api/relief/absences") and WHY in says(TIM, one)
    got = ok(as_(ANN).get(one)); assert got["cancelled"]["by"] == ROB and "why" not in got["cancelled"]
    r = ask(SAM); AB._save(dict(AB.load(r["id"]), cancelled=dict(at=NOW[0], by="app", why="Moved."), changes=[dict(at=NOW[0], by=ROB, why=WHY)]))
    got = ok(as_(CAY).get(f"/api/relief/absences/{r['id']}")); assert got["cancelled"]["why"] == "Moved." and WHY not in str(got), "what the app says of itself stays"

@t
def an_approved_choice_sent_again_after_they_are_left_out_changes_nothing():
    r = ask(); ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY))); was, s = AB.load(r["id"]), store.read_json(RS.PATH)
    store.write_json(RS.PATH, dict(s, left_out=[dict(who=FAY, start=TUE13, end=TUE13, note="Made-up note")]))
    try:
        ok(as_(ANN).put(les_url(r, K2), json=dict(relief=FAY))); assert AB.load(r["id"]) == was
        CV.change(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert les(r, K2)["relief"] == FAY
        assert as_(ANN).put(les_url(r, K5), json=dict(relief=FAY)).status_code == 400
        assert "Made-up note" not in says(ANN, "/api/relief/settings") and "Made-up note" in says(TIM, "/api/relief/settings")
        AB._save(dict(AB.load(r["id"]), id="bad1", lessons=[None, dict(date="2026-12-01"), *was["lessons"]])); assert len(ok(as_(TIM).get("/api/relief/settings"))["left_out_stays"]) == 2, "a record changed by hand is passed over"
    finally: store.write_json(RS.PATH, s)

print(f"{COUNT} relief heads tests passed")
