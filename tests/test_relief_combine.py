"""Plain-assert tests for combining a class with one a teacher teaches then, and for self-study (relief/combine.py):
.venv/bin/python tests/test_relief_combine.py"""
import os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
os.environ.pop("SCHOOL_TZ", None)
os.environ.pop("RELIEF_JOBS", None)
sys.path.insert(0, ROOT)
import app as A, store, access  # noqa: E402
import copy, datetime, shutil, urllib.parse  # noqa: E402
from relief import absences as AB, combine as CB, cover as CV, day as DY, free as FR, lessons as LS, people as P, settings as RS, summary as SU, tell as TE, web as W  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def refuses(text, f):
    try: f()
    except ValueError as e: assert str(e) == text, str(e); return
    raise AssertionError("not refused")

D = datetime.date
CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")], holidays=[])
DAYS = day_names(2)
TUE = [d for d in DAYS if d.startswith("Even") and d.split()[-1].startswith("Tue")][0]
D13 = D(2026, 10, 13)
LS.today = lambda: D(2026, 10, 12)
NOW = "2026-10-12T09:00:00+08:00"
AB._now = lambda: NOW

EVE, SAM, RUTH, MAYA, BUSY, NEVER, GRACE, TEAMER, OTHER = "Ms Evelyn Koh", "Mr Sam Tan", "Ms Ruth Goh", "Ms Maya Lee", "Mr Busy Chan", "Mr Never Yap", "Ms Grace Wong", "Mr Team Lee", "Ms Other Sim"
def L(p, n, classes, subject, teachers, level, room, group="", block=""):
    return dict(d=DAYS.index(TUE), p=p, n=n, classes=classes, subject=subject, group=group, teachers=teachers, room=room, level=level, block=block)
LESSONS = [L(5, 2, ["3A", "3B"], "Physics", [EVE], "Sec 3", "R1", "3PHY1", "Sci"), L(5, 2, ["3A", "3B"], "Chemistry", [SAM], "Sec 3", "Lab 1", "3CHE1", "Sci"),
           L(5, 2, ["3C"], "Physics", [RUTH], "Sec 3", "R3"), L(5, 1, ["1A"], "Maths", [MAYA], "Sec 1", "R4"), L(4, 3, ["1B"], "Physics", [BUSY], "Sec 1", "R5"),
           L(5, 2, ["2A"], "Art", [NEVER], "Sec 2", "R6"), L(5, 2, ["2B"], "History", [OTHER], "Sec 2", "R7"), L(1, 2, ["3C"], "Physics", [EVE], "Sec 3", "R1")]

def world(lessons=LESSONS):
    pub = P.fake_pub([dict(name=n, dept="Science") for n in (EVE, SAM, RUTH, MAYA, BUSY, NEVER, GRACE, TEAMER, OTHER)], lessons)
    m = pub["model"]
    m["school"].update(start_time="08:00", period_minutes=30); m["NP"] = 12
    m["setup"].update(rules=[], lessons=[dict(code="3CHE1", students=25)])
    m["students"] = [dict(id=f"S{i}", name=f"S{i}", cls="3A", groups=["3PHY1"]) for i in range(20)]
    m["classes"] = [dict(name="3C", level="Sec 3", size=30), dict(name="1B", level="Sec 1", size="")]
    m["rooms"] = [dict(name="Lab 1", capacity=40), dict(name="R3", capacity=60), dict(name="R5", capacity=60)]
    return pub

PUB = world()
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL, limits=dict(fat_per_day=None, other_per_day=None, never=[NEVER]), ask_change=True))
ST = RS.load(PUB)
K5 = [x for x in LS.on_date(PUB, CAL, EVE, D13) if x["p"] == 5][0]["key"]
K1 = [x for x in LS.on_date(PUB, CAL, EVE, D13) if x["p"] == 1][0]["key"]

def fresh(): shutil.rmtree(AB.DIR, ignore_errors=True)

def absent(teacher=EVE, by=None, lessons=(), **kw):
    d = dict(dict(teacher=teacher, dates=["2026-10-13"], periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=GRACE, lessons=list(lessons)), **kw)
    return AB.new(d, PUB, by, "planned", may_choose=True) if by else AB.new(d, PUB, teacher, "asked")

def cov(i, k=K5):
    r = AB.load(i)
    return (r, *CV.find(r, k))

def there(i, k=K5, pub=PUB):
    r, x, c = cov(i, k)
    return CB.then(pub, ST, AB.all_records(), x, c, k, r["teacher"])

@t
def the_list_has_the_same_band_first_and_only_who_teaches_through_the_whole_lesson():
    fresh(); got = there(absent()["id"])
    assert [(g["title"], [p["name"] for p in g["people"]]) for g in got["groups"]] == [
        ("Same band", [SAM]), ("Teaching Physics · Sec 3", [RUTH]), ("Teaching Physics · other levels", [BUSY]), ("Other lessons", [OTHER])], got["groups"]
    assert got["left"] == [dict(name=NEVER, why=CB.NEVER)], "Ms Lee teaches one of the two periods: not listed"
    sam, ruth, busy = (got["groups"][i]["people"][0] for i in (0, 1, 2))
    assert (sam["room"], sam["students"], sam["seats"], sam["full"]) == ("Lab 1", 45, 40, True), sam
    assert (ruth["students"], ruth["seats"], ruth["full"]) == (50, 60, False) and (busy["students"], busy["full"]) == (None, False), (ruth, busy)

@t
def the_team_combines_sends_out_and_it_counts_for_nobody():
    fresh(); i = absent()["id"]
    refuses(CV.NOT_FREE.format(name=SAM), lambda: CV.change(i, K5, SAM, TEAMER, PUB, ST))
    refuses(CV.NOT_BOTH.format(name=MAYA), lambda: CV.change(i, K5, MAYA, TEAMER, PUB, ST, combine=True))
    refuses(CV.NOT_BOTH.format(name=GRACE), lambda: CV.change(i, K5, GRACE, TEAMER, PUB, ST, combine=True))      # free, not teaching
    CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True)
    r, x, c = cov(i)
    assert c["relief"] == SAM and c["combined"]["room"] == "Lab 1" and CV.state(r, x, c) == "approved" and c["sent_out"] is None
    assert c["pick"]["reason"] == f"Chosen by {TEAMER} on Mon 12 Oct.", c["pick"]
    assert not CV.stale(PUB, ST, AB.all_records(), r, x, c) and CV.room(x, c) == "Lab 1"
    CV.send_out(i, K5, SAM, TEAMER, PUB, ST)
    recs = AB.all_records()
    assert FR.relief_periods(recs, SAM, [D13]) == 0 and CV.booked(cov(i)[2]) == [SAM]
    assert [b["kind"] for b in DY.days(PUB, ST, recs, [SAM], D13)["people"][SAM]] == ["lesson"]
    CV.acknowledge(i, K5, SAM)
    week = SU.week(PUB, ST, AB.all_records(), D13, "2026-10-14T09:00:00+08:00")
    assert week["periods"] == 0 and [v["lesson"] for v in week["rows"]] == ["3A, 3B Physics (3PHY1) P6–P7 (combined)"] and week["top"] == [] and week["by_dept"] == [], week

@t
def one_teacher_takes_one_other_class_at_a_time():
    fresh(); i = absent()["id"]; CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True)
    j = absent(teacher=RUTH)["id"]; k = [x["key"] for x in AB.load(j)["lessons"]][0]
    got = there(j, k)
    assert dict(name=SAM, why=CB.TAKEN) in got["left"] and EVE not in str(got), got
    refuses(CV.NOT_BOTH.format(name=SAM), lambda: CV.change(j, k, SAM, TEAMER, PUB, ST, combine=True))

@t
def it_no_longer_holds_when_their_lesson_is_gone_or_they_are_away():
    fresh(); i = absent()["id"]; CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True)
    r, x, c = cov(i); gone = world([v for v in LESSONS if v["teachers"] != [SAM]])
    assert CV.stale(gone, ST, AB.all_records(), r, x, c), "free now, but no longer teaching the lesson it was combined with"
    refuses(CV.NOT_BOTH.format(name=SAM), lambda: CV.send_out(i, K5, SAM, TEAMER, gone, ST))
    absent(teacher=SAM)
    assert CV.stale(PUB, ST, AB.all_records(), r, x, c) and SAM not in str(there(i))
    CV.back_to_open(i, K5, SAM)
    assert cov(i)[2]["combined"] is None and cov(i)[2]["relief"] is None

@t
def a_changed_room_is_chosen_again_not_sent_to_the_old_one():
    fresh(); i = absent()["id"]; CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True)
    moved = world([dict(v, room="Lab 2") if v["teachers"] == [SAM] else v for v in LESSONS]); r, x, c = cov(i)
    assert CV.stale(moved, ST, AB.all_records(), r, x, c)
    refuses(CV.NOT_BOTH.format(name=SAM), lambda: CV.send_out(i, K5, SAM, TEAMER, moved, ST))
    CV.change(i, K5, SAM, TEAMER, moved, ST, combine=True); CV.send_out(i, K5, SAM, TEAMER, moved, ST)
    assert CV.room(*cov(i)[1:]) == "Lab 2"

@t
def self_study_on_an_exam_backup_goes_into_the_teachers_own_absence():
    fresh(); x5 = [x for x in LS.on_date(PUB, CAL, EVE, D13) if x["p"] == 5]
    def backup():
        b = AB.from_exams(EVE, x5, dict(id="e1", kind="exam"), "app", "Invigilating", pub=PUB, settings=ST)["id"]
        AB.set_self_study(b, K5, TEAMER, team=True, pub=PUB); return b
    b = backup(); i = absent()["id"]
    assert AB.self_study(cov(i)[1]) and AB.load(b)["cancelled"] and not AB.self_study(AB.load(i)["lessons"][0])
    fresh(); backup(); i = absent(by=GRACE, lessons=[dict(key=K5, relief=TEAMER)])["id"]
    r, x, c = cov(i); assert x["needed"] and c["relief"] == TEAMER and CV.state(r, x, c) == "approved", "a relief teacher chosen now stands"
    fresh(); b = backup(); i = absent(periods=[1, 2])["id"]
    AB.change(i, dict(dates=["2026-10-13"], periods=None, why=""), EVE, PUB)
    assert AB.self_study(cov(i)[1]) and AB.load(b)["cancelled"]

@t
def another_choice_takes_the_combining_off():
    fresh(); i = absent()["id"]; CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True)
    CV.change(i, K5, GRACE, TEAMER, PUB, ST); assert cov(i)[2]["combined"] is None
    CV.change(i, K5, SAM, TEAMER, PUB, ST, combine=True); CV.send_out(i, K5, SAM, TEAMER, PUB, ST)
    CV.ask_change(i, K5, "Too many", SAM)
    CV.set_pick(i, K5, dict(who=GRACE, by="app", reason="Free."), PUB, ST, into="change")
    assert cov(i)[2]["combined"] and FR.relief_periods(AB.all_records(), GRACE, [D13]) == 2, "the new pick counts, the class taken in does not"
    CV.approve(i, K5, GRACE, TEAMER, PUB, ST)
    r, x, c = cov(i); assert c["relief"] == GRACE and c["combined"] is None and CV.room(x, c) == "R1"

@t
def a_head_combines_when_planning_and_it_goes_out_at_once():
    fresh(); r = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM, combine=True)]); i = r["id"]
    r, x, c = cov(i)
    assert CV.sent_out(c) and CV.planned_by(c) == GRACE and c["combined"]["subject"] == "Chemistry"
    before = open(os.path.join(AB.DIR, i + ".json")).read()
    AB.choose(i, K5, SAM, GRACE, PUB, combine=True); assert open(os.path.join(AB.DIR, i + ".json")).read() == before, "the same choice again: nothing new"
    AB.choose(i, K5, RUTH, GRACE, PUB, combine=True); assert cov(i)[2]["combined"]["classes"] == ["3C"]
    AB.choose(i, K5, TEAMER, GRACE, PUB); assert cov(i)[2]["combined"] is None
    AB.choose(i, K5, SAM, GRACE, PUB, combine=True); AB.choose(i, K5, None, GRACE, PUB)
    assert cov(i)[2]["combined"] is None and CV.state(*cov(i)) == "open"
    fresh()
    what = "3A and 3B Physics"
    refuses(f"{SAM} is not free for {what} then.", lambda: absent(by=GRACE, lessons=[dict(key=K5, relief=SAM)]))
    refuses(f"{MAYA} cannot take {what} in with their own class then.", lambda: absent(by=GRACE, lessons=[dict(key=K5, relief=MAYA, combine=True)]))
    assert AB.all_records() == []

@t
def self_study_ends_the_relief_stays_on_the_list_and_can_be_undone():
    fresh(); i = absent(by=GRACE, lessons=[dict(key=K5, relief=TEAMER)])["id"]
    refuses(AB.APPROVED_ALREADY, lambda: AB.set_self_study(i, K5, RUTH))      # another head's choice stands
    AB.set_self_study(i, K5, GRACE)
    r, x, c = cov(i)
    assert AB.self_study(x) and x["needed"] is False and x["relief"] is None and x["history"][-1]["what"] == "dropped"
    AB.set_work(i, K5, dict(text="Read chapter 4", link="", files=[], known=[]), EVE)
    assert cov(i)[1]["work"]["text"] == "Read chapter 4"
    refuses(f"{GRACE} has already sent an absence for {EVE} on Tue 13 Oct.", lambda: absent(periods=[5, 6]))
    AB.needed_again(i, K5, GRACE); r, x, c = cov(i)
    assert not AB.self_study(x) and CV.state(r, x, c) == "open"

@t
def a_plan_of_self_study_alone_is_sent_and_a_teacher_cannot_ask_for_it():
    fresh(); r = absent(by=GRACE, periods=[5, 6], lessons=[dict(key=K5, self_study=True)])
    assert [AB.self_study(x) for x in r["lessons"]] == [True]
    fresh(); refuses(AB.CHOOSE_ONLY, lambda: absent(lessons=[dict(key=K5, self_study=True)]))

@t
def the_words_on_telegram():
    assert TE.planned_text("d", "whole day", GRACE, 0, 1).endswith("1 lesson is self-study, with no relief teacher.\nPlease acknowledge and set work for the class.")
    text = TE.relief_text("Tue 13 Oct", "3A Physics", "P6–P7", "10:30–11:30", "Lab 1", EVE, dict(text="Notes"), True, "3B Chemistry")
    assert "Room Lab 1\nCombine with your 3B Chemistry: this class joins yours there.\nFor " + EVE in text, text
    alone = dict(classes=["3A"], subject="Physics", p=5, n=2, needed=False, not_needed=dict(self_study=True)); other = dict(classes=["3C"], subject="Physics", p=1, n=2, needed=True)
    a, b = TE.work_text("Tue 13 Oct", [alone]), TE.work_text("Tue 13 Oct", [other, alone])
    assert "Your relief teacher" not in a and a.endswith("tell the class what to do."), a
    assert "Your relief teacher sees it there. A self-study" in b, b

@t
def telegram_says_to_combine_and_says_self_study():
    fresh(); r = absent(by=GRACE, lessons=[dict(key=K5, relief=SAM, combine=True)]); now = datetime.datetime.fromisoformat(NOW)
    def due(): return TE.due(PUB, ST, AB.all_records(), now, {SAM, EVE, GRACE}, {}, "2026-10-01T08:00:00+08:00")
    text = [m["text"] for m in due() if m["name"] == SAM]
    assert len(text) == 1 and "Room Lab 1" in text[0] and "Combine with your 3A, 3B Chemistry (3CHE1)" in text[0], text
    AB.set_self_study(r["id"], K5, TEAMER, team=True, pub=PUB)
    got = due(); mine = [m["text"] for m in got if m["name"] == EVE and "Self-study" in m["text"]]
    assert len(mine) == 1 and mine[0].endswith("Please set work for them in the app, in My absences."), got
    assert [m for m in got if m["name"] == GRACE and "Self-study" in m["text"]] and not [m for m in got if m["name"] == SAM and "Relief for you" in m["text"]], got

# ---- the routes
store.published = lambda: PUB
from accounts import people as AP  # noqa: E402
AP.update(lambda d: d["people"].update({GRACE: dict(group="leader"), TEAMER: dict(extras=dict(relief=True, exams=None, admin=False))}))
def standing(pub):
    """Ms Grace Wong is everyone's reporting officer and a chosen head of every department (relief/heads.py)"""
    staff = AP.listing(pub)
    AP.update(lambda d: [d["people"].setdefault(p["name"], {}).update(ro=GRACE) for p in staff if p["name"] != GRACE])
    store.write_json(RS.PATH, dict(store.read_json(RS.PATH, {}), heads={d: [GRACE] for p in staff for d in p["depts"]}))
standing(PUB)
W._clock = lambda: datetime.datetime.fromisoformat(NOW)

def q(s): return urllib.parse.quote(s, safe="")
def cover_url(i, k, what): return f"/api/relief/absences/{i}/covers/{q(k)}/{what}"
def lesson_url(i, k, what): return f"/api/relief/absences/{i}/lessons/{q(k)}/{what}"

def ok(r):
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:400])
    return r.get_json()

def no(r, code, text): assert (r.status_code, r.get_json()) == (code, {"error": text}), (r.status_code, r.get_data(as_text=True)[:300])

def staff(name):
    c = A.app.test_client()
    assert c.post("/login", data={"code": access.staff_code(name)}).status_code == 302, name
    return c

def row(c, k=K5): return next(r for r in ok(c.get("/api/relief/today?date=2026-10-13"))["rows"] if r["ckey"] == k)
def mine(c, k=K5): return next(x for x in ok(c.get("/api/relief/absences/mine"))["absences"][0]["lessons"] if x["key"] == k)

@t
def the_team_page_combines_and_each_person_sees_what_is_theirs():
    fresh(); i = absent()["id"]; team, eve, sam, ruth = staff(TEAMER), staff(EVE), staff(SAM), staff(RUTH)
    assert [g["title"] for g in ok(team.get(cover_url(i, K5, "combine")))["groups"]][0] == "Same band"
    no(eve.get(cover_url(i, K5, "combine")), 403, "Only the relief team can open this.")
    ok(team.put(cover_url(i, K5, "relief"), json=dict(relief=SAM, combine=True)))
    r = row(team)
    assert (r["state"], r["stale"], r["combined"]) == ("approved", False, dict(what="3A, 3B Chemistry (3CHE1), Lab 1", room="Lab 1")), r
    x = mine(eve); assert "Lab 1" not in str(x) and SAM not in str(x), "not before it is sent out"
    ok(team.post(cover_url(i, K5, "send-out"), json=dict(who=SAM)))
    x = mine(eve); assert x["covers"][0]["relief"] == SAM and x["covers"][0]["combined"] == "3A, 3B Chemistry (3CHE1), Lab 1", x["covers"]
    item = [v for d in ok(sam.get("/api/relief/covering")).values() if isinstance(d, list) for v in d if isinstance(v, dict) and v.get("ckey") == K5]
    assert item and (item[0]["room"], item[0]["combined"]) == ("Lab 1", "3A, 3B Chemistry (3CHE1), Lab 1"), item
    with A.app.app_context(): got = W.planned_rows(PUB, D13, D13)
    assert [v["relief"] for v in got if v["periods"] == "P6–P7"] == [f"{SAM} (combined with 3A, 3B Chemistry (3CHE1), Lab 1)"]

@t
def a_head_uses_both_from_the_planning_routes():
    fresh(); head, eve, plain = staff(GRACE), staff(EVE), staff(RUTH)
    got = ok(head.get(f"/api/relief/combine?absent={q(EVE)}&key={q(K5)}"))
    assert got["groups"][0]["people"][0]["name"] == SAM
    no(plain.get(f"/api/relief/combine?absent={q(EVE)}&key={q(K5)}"), 403, AB.CHOOSE_ONLY)
    r = ok(head.post("/api/relief/absences", json=dict(teacher=EVE, dates=["2026-10-13"], periods=None, reason="Medical", reason_text="", remarks="", reporting_officer=GRACE,
                                                       lessons=[dict(key=K5, relief=SAM, combine=True), dict(key=K1, self_study=True)])))
    assert mine(eve)["covers"][0]["relief"] == SAM and mine(eve, K1)["not_needed"]["self_study"] is True
    no(eve.post(lesson_url(r["id"], K5, "self-study"), json={}), 403, AB.CHOOSE_ONLY)
    ok(head.post(lesson_url(r["id"], K5, "self-study"), json={}))
    team = staff(TEAMER); one = row(team)
    assert (one["state"], one["split"], one["self_study"]["by"], one["pick"]) == ("self-study", False, GRACE, None), one
    c = ok(team.get("/api/relief/today?date=2026-10-13"))["counts"]; assert not any(c.values()), c
    with A.app.app_context(): assert {v["relief"] for v in W.planned_rows(PUB, D13, D13)} == {W.SELF_STUDY}
    ok(head.post(lesson_url(r["id"], K5, "needed"), json={})); assert row(team)["state"] == "open"
    ok(head.put(lesson_url(r["id"], K5, "relief"), json=dict(relief=RUTH, combine=True))); assert row(team)["combined"]["room"] == "R3"

@t
def the_team_sets_self_study_on_a_split_lesson_as_one_row():
    fresh(); i = absent()["id"]; team = staff(TEAMER)
    CV.split(i, K5, 6, TEAMER)
    ok(team.post(lesson_url(i, K5, "self-study"), json={}))
    rows = [r for r in ok(team.get("/api/relief/today?date=2026-10-13"))["rows"] if r["key"] == K5]
    assert [(r["ckey"], r["state"], r["n"]) for r in rows] == [(K5, "self-study", 2)], rows
    got = [r for d in ok(team.get("/api/relief/ahead"))["days"] for r in d["rows"] if r["key"] == K5]
    assert [(r["ckey"], r["state"]) for r in got] == [(K5, "self-study")], got
    AB.cancel(i, "Back early", EVE)
    rows = [r for r in ok(team.get("/api/relief/today?date=2026-10-13"))["rows"] if r["key"] == K5]; assert all(r["state"] != "self-study" for r in rows), rows

shutil.rmtree(DATA, ignore_errors=True)
print(f"{COUNT} relief combine tests passed")
