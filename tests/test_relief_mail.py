"""Plain-assert tests for the emails (relief/mail.py, dayreport.py, mailweb.py): .venv/bin/python tests/test_relief_mail.py. The hub is
played by HUB below: nothing here reaches a network, and no email is sent."""
import datetime, json, os, re, secrets, shutil, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
for k in ("HEADS_CODE", "SCHOOL_TZ", "RELIEF_JOBS", "HUB_API_URL", "HUB_API_KEY", "TELEGRAM_BOT_TOKEN"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store, student_names as SN  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, away as AW, cover as CO, dayreport as DR, heads as HD, lessons as LS, mail as M, people as P, settings as RS, links as LK, mailweb as MW, outbox as OB, tell as TE, tg, tgdb  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
SENT, CALLS = [], []                    # [(key, subject, text, hub id)], [(path, body)]
HUB = dict(up=True, configured=True, none=set(), fail=set(), unsure=set())
def hub(path, body, timeout):
    CALLS.append((path, body))
    if not HUB["up"]: raise SN.Problem(SN.UNREACHABLE)
    if not HUB["configured"]: raise SN.Problem(M.NO_MAILBOX)
    if path.endswith("/who"): return dict(configured=True, can=[i for i in body["to"] if i not in HUB["none"]])
    assert re.fullmatch(r"[A-Za-z0-9:._-]{1,200}", body["key"]) and 1 <= len(body["to"]) <= 10 and body["subject"] and body["text"], body
    out = {}
    for i in body["to"]:
        out[i] = "no_address" if i in HUB["none"] else "unsure" if i in HUB["unsure"] else "failed" if i in HUB["fail"] else "sent"
        if out[i] == "sent": SENT.append((body["key"], body["subject"], body["text"], i))
    return dict(configured=True, results=out)
real_post, M._post = M._post, hub

def t(f):
    global COUNT
    for d in ("absences", "cleared", "files", "away"): shutil.rmtree(os.path.join(DATA, "relief", d), ignore_errors=True)
    if os.path.exists(M.PATH): os.remove(M.PATH)
    with tgdb.db() as c: c.execute("DELETE FROM outbox")
    SENT.clear(); CALLS.clear(); HUB.update(up=True, configured=True, none=set(), fail=set(), unsure=set()); at("2026-10-12T07:00")
    f(); COUNT += 1
    return f
def at(when): NOW[0] = when + ":00+08:00"; LS.today = lambda: datetime.date.fromisoformat(when[:10])
def refused(f, text, kind=ValueError):
    try: f()
    except kind as e: assert str(e) == text, str(e); return
    raise AssertionError("not refused")

# made-up people: Lee leads, Hal is an HOD, Una an SH, Max an HOD switched off, Nic an SH with no link to the hub. Ola is EAS staff
OLA, QUIN, HAL, EVE, UMA, SAM, TIM, LEE, UNA, MAX, NIC = "Ola Office", "Quin Office", "Hal Hod", "Eve Teacher", "Uma Teacher", "Sam Teacher", "Tim Team", "Lee Leader", "Una Sh", "Max Left", "Nic Sh"
DAYS = day_names(2)
D = lambda week, day: next(d for d in DAYS if d.startswith(week) and d.split()[-1].startswith(day))
CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")], holidays=[dict(start="2026-10-16", end="2026-10-16", name="Made-up day")])
def L(day, p, n, cls, subject, *teachers): return dict(d=DAYS.index(day), p=p, n=n, classes=[cls], subject=subject, group="", teachers=list(teachers), room="R1", level="Sec 1")
TUE, WED = D("Even", "Tue"), D("Even", "Wed")
PUB = P.fake_pub([dict(name=n, dept="Science") for n in (HAL, EVE, UMA, SAM, TIM, LEE, UNA, MAX, NIC)],
                 [L(TUE, 0, 1, "1A", "Science", EVE), L(TUE, 2, 2, "1C", "Science", EVE), L(TUE, 5, 1, "1B", "Science", EVE), L(TUE, 7, 1, "2B", "Science", UMA)])
PUB["model"]["school"].update(start_time="08:00", period_minutes=30); PUB["model"]["NP"] = 12; PUB["model"]["setup"]["rules"] = []
NOW = ["2026-10-12T07:00:00+08:00"]
AB._now = lambda: NOW[0]
A.store.published = lambda: PUB
IDS = {LEE: "hub-lee", HAL: "hub-hal", UNA: "hub-una", MAX: "hub-max", TIM: "hub-tim", QUIN: "hub-quin", EVE: "hub-eve"}
def person(name, **k): return dict(k, **({"hub": IDS[name]} if name in IDS else {}))
AP.update(lambda d: d["people"].update({OLA: person(OLA, group="executive", added=True, ro=QUIN), QUIN: person(QUIN, group="executive", added=True), HAL: person(HAL, group="hod", depts=["Science"]), LEE: person(LEE, group="leader"),
                                        UNA: person(UNA, group="sh"), MAX: person(MAX, group="hod", off=True), NIC: person(NIC, group="sh"), EVE: person(EVE, ro=QUIN), UMA: dict(ro=HAL), TIM: person(TIM, extras=dict(relief=True))}))
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL))
MON, TUE13, WED14, THU15, FRI16, MON19 = "2026-10-12", "2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16", "2026-10-19"
WHY, NOTE = "Made-up typed reason", "Made-up remark"

def ask(name=EVE, day=TUE13, periods=None, **k): return AB.new(dict(dict(teacher=name, dates=[day], periods=periods, reason="Other", reason_text=WHY, remarks=NOTE, reporting_officer=QUIN, lessons=[]), **k), PUB, name, "asked")
def away(name=OLA, days=(TUE13,), **k): return AW.new(dict(dict(dates=list(days), reason="Other", reason_text=WHY, remarks=NOTE, reporting_officer=QUIN), **k), PUB, HD.Who(PUB, RS.load(PUB), name, False))
def report(day=TUE13, **k): return DR.make(PUB, RS.load(PUB), None, AB.all_records(), AW.all_records(), day, **k)
def on(**k): return M.save(dict(dict(on=True, at="08:00", ros=False, to=[HAL, LEE, UNA, NIC]), **k), TIM, "https://app.example")
def as_(name):
    c = A.app.test_client()
    with c.session_transaction() as s: s["who"] = name; s["via"] = "code"; s["n"] = AP.record(AP.load(), name)["n"]
    return c
def ok(r): assert r.status_code == 200, (r.status_code, r.get_json()); return r.get_json()

# ---- the report
@t
def the_report_says_who_how_long_and_how_much_is_arranged():
    r = ask(); [CO.chose(r, x, x, TIM, HAL, NOW[0]) or x.update(relief=TIM) for x in r["lessons"][:2]]; AB._save(r)
    away(start="14:00", end="17:00"); away(SAM); ask(UMA, periods=[7, 8])
    got = report(base="https://app.example")
    assert got["subject"] == "Staff absences · Tue 13 Oct · 4 away" and got["text"] == """TEACHERS (3)
Eve Teacher · whole day · Other · relief arranged for 2 of 3 lessons
Sam Teacher · whole day · Other · no lessons to cover
Uma Teacher · 11:30 to 12:30 · Other · relief arranged for 0 of 1 lesson

EAS (1)
Ola Office · 14:00 to 17:00 · Other

For school leaders, HODs, SHs and the relief team, All Relief Requests: https://app.example/relief#inbox""", got["text"]

@t
def the_reason_picked_is_in_it_and_nothing_typed():
    ML = "Personal - Medical Leave / Hospitalisation Leave"
    ask(reason=ML, reason_text=""); away(); away(SAM, reason="Professional - Courses / Briefings"); got = report(); s = got["subject"] + got["text"]
    assert f"Eve Teacher · whole day · {ML} · relief arranged" in s and "Ola Office · whole day · Other" in s and "Sam Teacher · whole day · Professional - Courses / Briefings · no lessons" in s, s
    for no in (WHY, NOTE, QUIN): assert no not in s, no
    assert not any(n in got["subject"] for n in (EVE, OLA, SAM, ML, "Other"))

@t
def a_reason_not_on_the_list_is_other_and_the_forms_own_notes_are_dropped():
    r = away(); r["reason"] = WHY; AW._save(r); s = report()["text"]; assert WHY not in s and "Ola Office · whole day · Other" in s, s
    for bad in (None, 5): assert DR.why(dict(reason=bad)) == "Other"
    said = {x: DR.why(dict(reason=x)) for x in AB.REASONS + AB.OLD_REASONS}
    assert said["Personal - Urgent Private Affairs Leave (Principal's approval to be obtained beforehand)"] == "Personal - Urgent Private Affairs Leave"
    assert said["Personal - Planned Time off (capped at 2 hours without affecting official duties)"] == "Personal - Planned Time off"
    assert said["Personal - Child Care Leave (with MC)"] == "Personal - Child Care Leave (with MC)" and said["Professional - Consultation with Student(s)"] == "Professional - Consultation with Student(s)"
    assert len(set(said.values())) == len(said), "no two read the same"

@t
def one_reported_late_has_its_reason_too():
    away(days=(MON,), reason="Personal - Reservist"); s = report(last=dict(day=MON, ids=[]))["text"]
    assert "REPORTED AFTER THE LAST EMAIL\nMon 12 Oct · Ola Office · whole day · Personal - Reservist" in s, s

@t
def cancelled_ones_and_backups_are_left_out():
    r = ask(); AB.cancel(r["id"], WHY, EVE); a = away(); AW.cancel(a["id"], WHY, HD.Who(PUB, RS.load(PUB), OLA, False)); b = ask(UMA); b["exams"] = dict(id="x", kind="exam"); AB._save(b)
    got = report(); assert (got["subject"], got["text"], got["away"]) == ("Staff absences · Tue 13 Oct · nobody away", "Nobody is away.", 0)

@t
def lessons_an_exam_stops_or_marked_not_needed_are_not_counted():
    r = ask(); AB.not_needed(r["id"], r["lessons"][0]["key"], "x", EVE)
    class K:
        def stopped(self, x): return "exam" if x["p"] == 5 else ""
        def duties(self, *a): return []
    got = DR.make(PUB, RS.load(PUB), K(), AB.all_records(), [], TUE13)["text"]; assert "for 0 of 1 lesson" in got, got

@t
def one_person_twice_is_one_away_and_a_whole_day_asked_for_says_it_once():
    ask(periods=[0, 0]); ask(periods=[5, 5]); got = report(); assert got["away"] == 1 and "1 away" in got["subject"] and got["text"].count(EVE) == 2
    r = away(SAM); r["teacher"] = UMA; AW._save(r); ask(UMA); assert report()["text"].count(UMA) == 1

@t
def lessons_that_came_up_are_said():
    away(SAM); x = L(TUE, 3, 1, "1C", "Science", SAM); PUB["model"]["lessons"].append(x)
    try: assert "Sam Teacher · whole day · Other · has lessons now, no relief asked for" in report()["text"]
    finally: PUB["model"]["lessons"].remove(x)

API = "/api/relief/email"
# ---- addresses typed in, for those with no Google account on the hub
TAN, KOH = dict(name="Made-up Tan", address="tan@schools.gov.sg"), dict(name="Made-up Koh", address="koh@moe.gov.sg")
@t
def typed_addresses_get_the_same_email_once():
    on(to=[LEE], mails=[TAN, KOH]); ask(); at("2026-10-13T08:00"); M.tick(); at("2026-10-13T08:30"); M.tick()
    assert [x[3] for x in SENT] == ["hub-lee", "koh@moe.gov.sg", "tan@schools.gov.sg"] and len({x[:3] for x in SENT}) == 1, SENT
    assert M.load()["result"]["sent"] == 3 and "@" not in json.dumps(M.load()["result"])

@t
def typed_addresses_alone_are_enough_and_come_after_the_staff():
    on(to=[], mails=[TAN]); ask(); at("2026-10-13T08:00"); M.tick(); assert [x[3] for x in SENT] == ["tan@schools.gov.sg"]
    refused(lambda: on(to=[], mails=[]), M.NOBODY); assert M.load()["mails"] == [TAN]
    on(to=[LEE], mails=[dict(name=f"P{i:02}", address=f"a{i:02}@moe.gov.sg") for i in range(12)]); CALLS.clear(); at("2026-10-14T08:00"); M.tick(); assert CALLS[0][1]["to"][0] == "hub-lee" and len(CALLS) == 2

@t
def only_the_two_domains_are_taken():
    for bad in ("x@gmail.com", "x@moe.edu.sg", "x@schools.gov.sg.evil.com", "x@evil-schools.gov.sg", "x@sub.moe.gov.sg", "a@b@moe.gov.sg", "@moe.gov.sg", "a b@moe.gov.sg", "a@moe.gov.sg\nBcc: z@moe.gov.sg", "moe.gov.sg", "x" * 95 + "@moe.gov.sg", ""):
        refused(lambda: on(mails=[dict(name="Made-up", address=bad)]), M.BAD_ADDRESS)
    for bad in ("x", [1], [dict(name="A")], [dict(name=1, address="a@moe.gov.sg")], None): refused(lambda: on(mails=bad), M.WRONG)
    refused(lambda: on(mails=[dict(name="  ", address="a@moe.gov.sg")]), M.NO_NAME); refused(lambda: on(mails=[dict(name=f"P{i}", address=f"a{i}@moe.gov.sg") for i in range(M.MOST + 1)]), M.TOO_MANY)
    assert M.load()["mails"] == []
    on(mails=[dict(name="  Made-up   Tan ", address=" Tan@Schools.GOV.sg "), dict(name="Again", address="tan@schools.gov.sg")]); assert M.load()["mails"] == [TAN], M.load()["mails"]

@t
def an_older_page_leaves_them_and_a_bad_file_sends_to_no_other():
    on(mails=[TAN]); on(); assert M.load()["mails"] == [TAN]
    s = store.read_json(M.PATH, {}); s["mails"] = [TAN, dict(name="X", address="x@gmail.com"), 5, dict(name="Y")]; store.write_json(M.PATH, s); assert M.load()["mails"] == [TAN]

@t
def one_taken_off_gets_no_second_try_and_one_that_fails_is_named():
    on(to=[LEE], mails=[TAN, KOH]); ask(); HUB["fail"] = {TAN["address"], KOH["address"]}; at("2026-10-13T08:00"); M.tick(); assert M.load()["result"]["failed"] == ["Made-up Koh", "Made-up Tan"]
    on(to=[LEE], mails=[KOH]); HUB["fail"] = set(); at("2026-10-13T08:06"); M.tick(); assert [x[3] for x in SENT] == ["hub-lee", "koh@moe.gov.sg"] and M.load()["result"]["failed"] == []

@t
def the_page_has_them_and_the_history_says_who_was_added():
    notes, was = [], MW._note; MW._note = lambda k, text: notes.append(text); c = as_(TIM)
    try:
        d = ok(c.put(API, json=dict(on=False, at="08:00", ros=False, to=[], mails=[TAN]))); assert d["mails"] == [TAN] and d["domains"] == ["schools.gov.sg", "moe.gov.sg"]
        ok(c.put(API, json=dict(on=False, at="08:00", ros=False, to=[], mails=[])))
    finally: MW._note = was
    assert notes == ["Added to the daily absence email: Made-up Tan (tan@schools.gov.sg)", "Taken off the daily absence email: Made-up Tan (tan@schools.gov.sg)"], notes
    assert as_(OLA).get(API).status_code == 401

@t
def a_test_goes_to_one_typed_address_with_made_up_names():
    notes, was = [], MW._note; MW._note = lambda k, text: notes.append(text); ask(); c = as_(TIM)
    try:
        assert "Tan@schools" not in ok(c.post(API + "/test", json=dict(address="Tan@schools.gov.sg")))["said"]
        r = c.post(API + "/test", json=dict(address="x@gmail.com")); assert r.status_code == 400 and r.get_json()["error"] == M.BAD_ADDRESS
        HUB["none"] = {KOH["address"]}; r = c.post(API + "/test", json=dict(address=KOH["address"])); assert r.status_code == 400 and r.get_json()["error"] == M.NOT_TYPED_YET
    finally: MW._note = was
    assert [x[3] for x in SENT] == ["tan@schools.gov.sg"] and EVE not in SENT[0][2] and "@" not in SENT[0][0] and notes == ["A test of the daily absence email sent to tan@schools.gov.sg"], (SENT, notes)

# ---- when it goes
@t
def it_goes_once_at_its_time_to_those_chosen():
    on(); at("2026-10-13T07:59"); ask(); M.tick(); assert not SENT
    at("2026-10-13T08:00"); M.tick(); assert sorted(x[3] for x in SENT) == ["hub-hal", "hub-lee", "hub-una"] and {x[0] for x in SENT} == {"absences:" + TUE13}
    for when in ("08:01", "08:30", "11:00"): at("2026-10-13T" + when); M.tick()
    assert len(SENT) == 3; s = M.load(); assert (s["done"], s["result"]["sent"], s["result"]["none"], s["result"]["failed"]) == (TUE13, 3, [NIC], [])
    kept = open(M.PATH).read(); assert not any(w in kept for w in (EVE, WHY, "relief arranged", "@")), kept

@t
def only_those_chosen_get_it_whatever_their_role():
    on(to=[OLA, LEE]); AP.update(lambda d: d["people"][OLA].update(hub="hub-ola"))
    try: at("2026-10-13T08:00"); M.tick(); assert sorted(x[3] for x in SENT) == ["hub-lee", "hub-ola"], SENT
    finally: AP.update(lambda d: d["people"][OLA].pop("hub"))

@t
def it_is_not_switched_on_for_nobody():
    refused(lambda: on(to=[]), M.NOBODY); refused(lambda: M.save(dict(on=True, at="08:00", ros=False), TIM, ""), M.NOBODY); assert not M.load()["on"]
    M.save(dict(on=False, at="08:00", ros=True), TIM, ""); assert M.load()["ros"]
    on(to=[LEE]); refused(lambda: on(to=[]), M.NOBODY); refused(lambda: on(to=[MAX]), f"{MAX} is not on the staff list, or is switched off."); assert M.load()["to"] == [LEE]

@t
def only_staff_can_be_chosen_and_an_older_page_leaves_them():
    refused(lambda: on(to=["Nobody Here"]), "Nobody Here is not on the staff list, or is switched off.")
    for bad in ("all", [1], {}, None): refused(lambda: on(to=bad), M.WRONG)
    on(to=[UNA, HAL, UNA]); assert M.load()["to"] == [HAL, UNA]; M.save(dict(on=True, at="09:00", ros=False), TIM, ""); assert M.load()["to"] == [HAL, UNA]

@t
def one_who_left_stays_listed_until_taken_off_and_gets_none():
    on(to=[HAL, UNA]); AP.update(lambda d: d["people"][UNA].update(off=True))
    try:
        d = ok(as_(TIM).get(API)); assert (d["to"], d["gone"]) == ([HAL, UNA], [UNA]) and UNA not in [p["name"] for p in d["staff"]]; on(to=[HAL, UNA], at="08:30"); assert M.load()["at"] == "08:30"
        refused(lambda: on(to=[UNA]), M.NOBODY); at("2026-10-13T08:30"); M.tick(); assert [x[3] for x in SENT] == ["hub-hal"]
    finally: AP.update(lambda d: d["people"][UNA].pop("off"))

@t
def a_new_name_keeps_its_place():
    on(to=[HAL, UNA]); M.rename({HAL: "Zed Hod", EVE: "Eve New"}); assert M.load()["to"] == [UNA, "Zed Hod"]; M.rename({}); assert M.load()["to"] == [UNA, "Zed Hod"]

@t
def who_can_be_chosen_has_their_role_and_the_history_says_who_was():
    notes, was = [], MW._note; MW._note = lambda kind, text: notes.append(text)
    try:
        c = as_(TIM); got = {p["name"]: p["role"] for p in ok(c.get(API))["staff"]}; assert got[OLA] == "Executive" and got[LEE] == "School leader" and got[EVE] == "Teacher" and MAX not in got, got
        AP.update(lambda d: d["people"][OLA].update(category="office")); assert {p["name"]: p["role"] for p in ok(c.get(API))["staff"]}[OLA] == "Executive, Office"
        ok(c.put(API, json=dict(on=True, at="08:00", ros=False, to=[LEE, OLA]))); ok(c.put(API, json=dict(on=True, at="08:00", ros=False, to=[OLA, UNA])))
    finally: MW._note = was
    assert f"Added to the daily absence email: {LEE}, {OLA}" in notes[0] and f"Added to the daily absence email: {UNA}. Taken off the daily absence email: {LEE}" in notes[1], notes

@t
def off_nothing_goes():
    ask(); at("2026-10-13T08:00"); M.tick(); assert not CALLS
    on(); M.save(dict(on=False, at="08:00", ros=False), TIM, ""); at("2026-10-14T08:00"); M.tick(); assert not CALLS

@t
def every_school_day_and_no_weekend():
    on(); at("2026-10-14T08:00"); M.tick(); assert len(SENT) == 3 and SENT[0][2].startswith("Nobody is away.")
    at("2026-10-16T08:00"); M.tick(); assert len(SENT) == 3, "a holiday with nobody away"
    away(days=[FRI16], start="09:00", end="10:00"); at("2026-10-17T08:00"); M.tick(); at("2026-10-18T08:00"); M.tick(); assert len(SENT) == 3, "the weekend"
    at("2026-11-23T08:00"); away(days=["2026-11-23"]); M.tick(); assert len(SENT) == 6 and "1 away" in SENT[-1][1], "after the term, somebody is away"

@t
def one_sent_in_late_is_in_the_next_one_once():
    on(); at("2026-10-13T08:00"); ask(); M.tick(); at("2026-10-13T10:00"); away(); at("2026-10-14T08:00"); M.tick()
    assert "REPORTED AFTER THE LAST EMAIL\nTue 13 Oct · Ola Office · whole day" in SENT[-1][2] and EVE not in SENT[-1][2], SENT[-1][2]
    at("2026-10-15T08:00"); M.tick(); assert "REPORTED AFTER" not in SENT[-1][2]

@t
def switched_on_after_its_time_it_starts_the_next_day():
    at("2026-10-13T10:00"); ask(); on(); M.tick(); assert not SENT; away(); at("2026-10-14T08:00"); M.tick(); assert "Tue 13 Oct · Ola Office" in SENT[0][2] and EVE not in SENT[0][2]

@t
def back_before_noon_it_still_goes_and_after_noon_not():
    on(); at("2026-10-13T11:59"); M.tick(); assert len(SENT) == 3; at("2026-10-14T12:00"); M.tick(); assert len(SENT) == 3

# ---- when it fails
@t
def a_hub_that_is_down_is_asked_again_and_nobody_gets_two():
    on(); HUB["up"] = False; at("2026-10-13T08:00"); M.tick(); assert len(CALLS) == 1; at("2026-10-13T08:03"); M.tick(); assert len(CALLS) == 1, "not every minute"
    assert M.load()["done"] == "" and M.load()["result"]["why"] == SN.UNREACHABLE; HUB["up"] = True; HUB["fail"] = {"hub-hal"}; at("2026-10-13T08:05"); M.tick(); assert sorted(x[3] for x in SENT) == ["hub-lee", "hub-una"]
    HUB["fail"] = set(); at("2026-10-13T08:10"); M.tick(); assert sorted(x[3] for x in SENT) == ["hub-hal", "hub-lee", "hub-una"] and CALLS[-1][1]["to"] == ["hub-hal"] and M.load()["result"]["sent"] == 3
    at("2026-10-13T08:20"); M.tick(); assert len(SENT) == 3

@t
def one_that_may_have_gone_is_not_sent_again():
    on(); HUB["unsure"] = {"hub-una"}; at("2026-10-13T08:00"); M.tick(); at("2026-10-13T08:10"); M.tick(); assert len(CALLS) == 1 and M.load()["result"]["unsure"] == 1

@t
def after_an_hour_the_relief_team_is_told_once_and_the_next_one_has_what_was_missed():
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"; tgdb.set_state("bot", dict(username="b", base="https://app.example", at="2026-10-12T06:00:00+08:00", key=LK.key())); LK.link(TIM, 7, None)
    try:
        on(); HUB["configured"] = False; ask()
        for i in range(0, 90, 5): at(f"2026-10-13T{8 + i // 60:02d}:{i % 60:02d}"); M.tick()
        r = M.load()["result"]; assert r["over"] and r["failed"] == [HAL, LEE, UNA] and r["why"] == M.NO_MAILBOX and len(CALLS) == 13, (r, len(CALLS))
        with tgdb.db(read=True) as c: rows = [(x["key"], x["text"]) for x in c.execute("SELECT key, text FROM outbox")]
        assert rows == [("mailfail:2026-10-13:" + TIM, "The email of the absences of Tue 13 Oct could not be sent to 3 people. The hub has no mailbox set up yet. See Relief settings.")], rows
        HUB["configured"] = True; at("2026-10-14T08:00"); M.tick(); assert "Tue 13 Oct · Eve Teacher" in SENT[-1][2], SENT[-1][2]
    finally: os.environ.pop("TELEGRAM_BOT_TOKEN"); LK.unlink(TIM); tgdb.set_state("bot", None)

@t
def somebody_switched_off_between_tries_gets_none():
    on(); HUB["up"] = False; at("2026-10-13T08:00"); M.tick(); HUB["up"] = True; AP.update(lambda d: d["people"][UNA].update(off=True))
    try: at("2026-10-13T08:05"); M.tick(); assert sorted(x[3] for x in SENT) == ["hub-hal", "hub-lee"]
    finally: AP.update(lambda d: d["people"][UNA].pop("off"))

@t
def a_big_list_goes_ten_at_a_time():
    got, why = M._send("k", "s", "t", [f"h{i}" for i in range(23)]); assert [len(c[1]["to"]) for c in CALLS] == [10, 10, 3] and set(got.values()) == {"sent"} and why is None

@t
def a_request_that_no_longer_fits_the_day_does_not_stop_the_email():
    r = ask(UMA, periods=[7, 8]); b = ask(EVE); on(); r["periods"] = [30, 31]; AB._save(r); at("2026-10-13T08:00"); M.tick()
    assert len(SENT) == 3 and "Uma Teacher · P31–P32" in SENT[0][2], SENT
    b["lessons"] = [5]; AB._save(b); r["dates"] = [None]; AB._save(r); at("2026-10-14T08:00"); M.tick(); assert len(SENT) == 6 and "could not be read" in SENT[-1][2], SENT[-1:]

@t
def a_report_that_cannot_be_made_is_a_failure_that_is_said():
    on(); real, DR.make = DR.make, lambda *a, **k: 1 / 0
    try:
        for i in range(0, 70, 5): at(f"2026-10-13T{8 + i // 60:02d}:{i % 60:02d}"); M.tick()
    finally: DR.make = real
    r = M.load()["result"]; assert not CALLS and r["over"] and r["failed"] == [HAL, LEE, UNA] and r["why"] == M.NOT_MADE and M.load()["done"] == TUE13, r

@t
def one_sent_in_after_a_lost_answer_is_in_the_next_one():
    on(); real = M._post
    def lost(path, body, timeout): real(path, body, timeout); raise SN.Problem(SN.UNREACHABLE)
    ask(UMA); M._post = lost; at("2026-10-13T08:00")
    try: M.tick()
    finally: M._post = real
    ask(EVE); at("2026-10-13T08:05"); M.tick(); at("2026-10-14T08:00"); M.tick(); assert "Tue 13 Oct · Eve Teacher" in SENT[-1][2] and UMA not in SENT[-1][2], SENT[-1][2]

@t
def one_sent_in_after_nobody_was_away_is_in_the_next_one():
    on(); HUB["fail"] = {"hub-hal"}; at("2026-10-13T08:00"); M.tick(); ask(EVE); HUB["fail"] = set(); at("2026-10-13T08:05"); M.tick()
    at("2026-10-14T08:00"); M.tick(); assert "Tue 13 Oct · Eve Teacher" in SENT[-1][2], SENT[-1][2]

@t
def a_stop_in_the_middle_of_sending_loses_nobody():
    on(); real = M._post
    class Stop(BaseException): pass
    def stop(*a): raise Stop
    M._post = stop; at("2026-10-13T08:00")
    try: M.daily()
    except Stop: pass
    finally: M._post = real
    ask(EVE); at("2026-10-13T08:06"); M.tick(); at("2026-10-14T08:00"); M.tick(); assert "Tue 13 Oct · Eve Teacher" in SENT[-1][2], SENT[-1][2]

@t
def off_and_on_again_the_same_day_loses_nobody():
    on(); at("2026-10-13T08:00"); M.tick(); at("2026-10-13T09:00"); ask(EVE); on(on=False); at("2026-10-13T10:00"); on(at="11:00"); at("2026-10-13T11:00"); n = len(CALLS); M.tick(); assert len(CALLS) == n
    at("2026-10-14T11:00"); M.tick(); assert "Tue 13 Oct · Eve Teacher" in SENT[-1][2], SENT[-1][2]

@t
def a_run_not_done_by_noon_ends_there():
    on(); HUB["up"] = False; at("2026-10-13T08:00"); M.tick(); HUB["up"] = True; at("2026-10-13T17:00"); M.tick(); r = M.load()["result"]
    assert not SENT and r["over"] and r["failed"] == [HAL, LEE, UNA] and M.load()["done"] == TUE13 and M.load()["run"] is None

@t
def a_run_left_from_another_day_is_ended_and_said():
    on(); HUB["up"] = False; ask(); at("2026-10-13T08:00"); M.tick(); HUB["up"] = True; at("2026-10-14T00:10"); M.tick(); assert not M.load()["result"]["over"], "not at night"
    seen, real = [], M._alarm; M._alarm = lambda pub, iso, result: seen.append((iso, result["over"], result["failed"]))
    try: at("2026-10-14T08:00"); M.tick()
    finally: M._alarm = real
    assert seen == [(TUE13, True, [HAL, LEE, UNA])] and len(SENT) == 3 and "Tue 13 Oct · Eve Teacher" in SENT[-1][2]

@t
def an_absence_with_no_relief_that_cannot_be_read_is_said():
    r = away(); open(AW._path(r["id"]), "w").write("{"); on(); at("2026-10-13T08:00"); M.tick(); assert "1 absence could not be read" in SENT[0][2], SENT[0][2]

@t
def somebody_switched_off_is_not_away():
    away(); on(); AP.update(lambda d: d["people"][OLA].update(off=True))
    try: at("2026-10-13T08:00"); M.tick(); assert "Nobody is away." in SENT[0][2]
    finally: AP.update(lambda d: d["people"][OLA].pop("off"))

@t
def lessons_with_somebody_there_or_stopped_did_not_come_up():
    away(SAM); x = L(TUE, 3, 1, "1C", "Science", SAM, UMA); PUB["model"]["lessons"].append(x); real = RS._inschool.confirmed
    try:
        assert "no lessons to cover" in report()["text"]; RS._inschool.confirmed = lambda: dict(people={}, unread=True); assert "no lessons to cover" in report()["text"], "who is in school is not known"
        RS._inschool.confirmed = real; x["teachers"] = [SAM]; assert "has lessons now" in report()["text"]
        class K:
            def stopped(self, x): return "exam"
            def duties(self, *a): return []
            def busy(self, *a): return False
        assert "no lessons to cover" in DR.make(PUB, RS.load(PUB), K(), [], AW.all_records(), TUE13)["text"]
    finally: PUB["model"]["lessons"].remove(x); RS._inschool.confirmed = real

# ---- reporting officers who are not on Telegram
@t
def an_officer_who_could_not_be_emailed_is_said_on_the_card():
    on(on=False, ros=True); at("2026-10-12T09:00"); HUB["up"] = False; away(days=[WED14])
    for i in range(0, 80, 5): at(f"2026-10-12T{9 + i // 60:02d}:{i % 60:02d}"); M.tick()
    assert ok(as_(TIM).get("/api/relief/email"))["ro_failed"] == [dict(name=QUIN, day=MON)], M.load()["ro_failed"]

@t
def an_officer_with_no_address_yet_gets_it_once_they_have_one():
    on(on=False, ros=True); at("2026-10-12T09:00"); HUB["none"] = {"hub-quin"}; away(days=[WED14]); M.officers(); at("2026-10-12T09:30"); M.officers(); assert len(CALLS) == 1
    HUB["none"] = set(); at("2026-10-12T14:00"); M.officers(); M.officers(); assert [x[3] for x in SENT] == ["hub-quin"]

@t
def an_officer_not_on_telegram_is_emailed_what_the_bot_would_say():
    ask(); at("2026-10-12T07:01"); on(on=False, ros=True); M.tick(); assert not SENT, "sent in before it was switched on"
    at("2026-10-12T09:00"); r = away(days=[WED14]); M.tick(); M.tick(); assert [(x[1], x[3]) for x in SENT] == [("Staff absence", "hub-quin")] and OLA not in SENT[0][1]
    assert SENT[0][2] == "Ola Office will be away on Wed 14 Oct (whole day): Other.\nNo relief is needed.\n\nOpen in the app: https://app.example/relief#staff\n\n" + M.WHY_YOU, SENT[0][2]
    at("2026-10-12T09:05"); AW.cancel(r["id"], WHY, HD.Who(PUB, RS.load(PUB), OLA, False)); M.tick(); assert len(SENT) == 2 and "was cancelled by Ola Office" in SENT[1][2]
    q = ask(UMA, TUE13, reporting_officer=HAL); M.tick(); M.tick(); assert len(SENT) == 3 and SENT[2][3] == "hub-hal" and SENT[2][2].startswith("Uma Teacher is away on Tue 13 Oct (whole day): Other.\nRelief is being arranged.")
    AB.cancel(q["id"], WHY, UMA); M.tick(); assert len(SENT) == 4 and SENT[3][3] == "hub-hal" and not any(WHY in x[2] or NOTE in x[2] for x in SENT)

@t
def an_officer_on_telegram_or_with_the_switch_off_is_not():
    on(ros=False); at("2026-10-12T09:00"); away(days=[WED14]); M.officers(); assert not SENT
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"; tgdb.set_state("bot", dict(username="b", base="https://app.example", at="2026-10-12T06:00:00+08:00", key=LK.key())); LK.link(QUIN, 9, None)
    try:
        on(ros=True); at("2026-10-12T09:10"); away(days=[THU15]); M.officers(); assert not SENT
        TE.sweep()
        with tgdb.db() as c: assert c.execute("UPDATE outbox SET state='sent', sent_at=? WHERE name=?", (NOW[0], QUIN)).rowcount == 2
        LK.unlink(QUIN); M.officers(); assert not SENT, "told on Telegram before they left it"
    finally: os.environ.pop("TELEGRAM_BOT_TOKEN"); [LK.unlink(n) for n in (QUIN, TIM)]; tgdb.set_state("bot", None)

@t
def an_officers_email_that_fails_is_asked_again_for_an_hour():
    on(on=False, ros=True); at("2026-10-12T09:00"); HUB["up"] = False; away(days=[WED14])
    for i in range(0, 80): at(f"2026-10-12T{9 + i // 60:02d}:{i % 60:02d}"); M.officers()
    n = len(CALLS); assert n == 13, n; HUB["up"] = True; at("2026-10-12T11:00"); M.officers(); assert not SENT and len(CALLS) == n

# ---- the page
@t
def only_who_saves_relief_settings_may():
    for n in (EVE, LEE, HAL, OLA):
        for f in (lambda c: c.get(API), lambda c: c.put(API, json={}), lambda c: c.get(API + "/who"), lambda c: c.post(API + "/test")): assert f(as_(n)).status_code in (401, 403), n
    assert A.app.test_client().get(API).status_code in (401, 403); assert not CALLS

@t
def the_switches_are_kept_and_said_in_the_history():
    c = as_(TIM); d = ok(c.get(API)); assert (d["on"], d["at"], d["ros"], d["result"], d["to"], d["gone"]) == (False, "08:00", False, None, [], [])
    d = ok(c.put(API, json=dict(on=True, at="07:45", ros=True, to=[LEE]))); assert (d["on"], d["at"], d["ros"], d["saved_by"]) == (True, "07:45", True, TIM)
    for bad in ("12:00", "11:56", "05:59", "8:00", None, 8): r = c.put(API, json=dict(on=True, at=bad, ros=False)); assert r.status_code == 400 and r.get_json()["error"] == M.WHEN
    for bad in (None, [], dict(on="yes", at="08:00", ros=False)): assert c.put(API, json=bad).status_code == 400
    assert ok(c.get(API))["at"] == "07:45"

@t
def who_gets_none_is_said_by_name():
    on(on=False); HUB["none"] = {"hub-una", "hub-quin"}; d = ok(as_(TIM).get(API + "/who")); assert d == dict(readers=[NIC, UNA], officers=[QUIN], teachers=[NIC, SAM, UMA, UNA]), d
    HUB["up"] = False; r = as_(TIM).get(API + "/who"); assert r.status_code == 502 and r.get_json()["error"] == SN.UNREACHABLE

@t
def todays_report_can_be_copied_with_nothing_sent():
    ask(UMA); away(); at("2026-10-13T09:00"); was = M.load(); c = as_(TIM); got = ok(c.post(API + "/today"))
    assert got["text"].startswith("Staff absences · Tue 13 Oct · 2 away\n\n") and got["day"] == TUE13 and "Uma Teacher" in got["text"] and "EAS (1)" in got["text"], got
    assert not CALLS and M.load() == was, "nothing is sent, and the day's email is as it was"
    assert "Uma Teacher · whole day · Other" in got["text"] and WHY not in got["text"] and NOTE not in got["text"], got
    ask(EVE); assert "Eve Teacher" in ok(c.post(API + "/today"))["text"], "as it is now"

@t
def a_copied_report_says_nothing_of_a_last_email_while_they_are_off():
    at("2026-10-12T09:00"); away(days=[MON]); at("2026-10-13T09:00"); say = lambda on: (M._keep(lambda s: s.update(on=on, last=dict(day=MON, ids=[]))), ok(as_(TIM).post(API + "/today"))["text"])[1]
    assert "REPORTED AFTER" in say(True) and "REPORTED AFTER" not in say(False)

@t
def a_report_that_cannot_be_made_is_not_copied():
    real, DR.make = DR.make, lambda *a, **k: 1 / 0
    try: r = as_(TIM).post(API + "/today"); assert r.status_code == 500 and r.get_json()["error"] == M.NOT_MADE
    finally: DR.make = real

@t
def only_whoever_saves_relief_settings_copies_it():
    for n in (UMA, HAL): assert as_(n).post(API + "/today").status_code in (401, 403), n

@t
def the_test_goes_to_its_presser_alone_with_made_up_names():
    ask(); at("2026-10-13T09:00"); assert "Sent." in ok(as_(TIM).post(API + "/test"))["said"]; assert [x[3] for x in SENT] == ["hub-tim"] and EVE not in SENT[0][2] and "Teacher A" in SENT[0][2]
    HUB["none"] = {"hub-tim"}; assert "no address" in as_(TIM).post(API + "/test").get_json()["error"]; HUB["configured"] = False; assert as_(TIM).post(API + "/test").get_json()["error"] == M.NO_MAILBOX

@t
def the_form_does_not_say_to_tell_an_officer_who_is_emailed():
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"; tgdb.set_state("bot", dict(username="b", base="https://app.example", at="2026-10-12T06:00:00+08:00", key=LK.key()))
    try:
        body = lambda d: dict(dates=[d], reason="Other", reason_text=WHY); assert "officer_not_told" in ok(as_(OLA).post("/api/relief/away", json=body(TUE13)))
        LK.unlink(QUIN); on(ros=True); M.ask_who(PUB); assert "officer_not_told" not in ok(as_(OLA).post("/api/relief/away", json=body(WED14)))
    finally: os.environ.pop("TELEGRAM_BOT_TOKEN"); [LK.unlink(n) for n in (QUIN, TIM)]; tgdb.set_state("bot", None)

@t
def a_spoiled_file_is_the_first_settings():
    for bad in ("x", "[]", json.dumps(dict(on="yes", at=5, last=[], told=7, run="x", to="all"))):
        with open(M.PATH, "w") as f: f.write(bad)
        s = M.load(); assert (s["on"], s["at"], s["last"], s["told"], s["run"], s["to"]) == (False, "08:00", None, {}, None, [])

@t
def the_call_itself_carries_the_key_and_follows_no_redirect():
    got = []
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, self.headers.get("X-Hub-Key"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            code = CODE[0]; self.send_response(code); [self.send_header("Location", "/elsewhere")] if code == 302 else None; self.end_headers(); self.wfile.write(ANSWER[0])
        def log_message(self, *a): pass
    CODE, ANSWER = [200], [b'{"configured": true, "results": {}}']; s = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    refused(lambda: real_post("/x", {}, 5), M.NOT_SET_UP, SN.Problem); os.environ.update(HUB_API_URL=f"http://127.0.0.1:{s.server_port}", HUB_API_KEY="k" * 24)
    try:
        assert real_post("/timetable-app/email", dict(a=1), 5)["configured"] and got == [("/timetable-app/email", "k" * 24, dict(a=1))]
        for code, says in ((302, SN.UNREACHABLE), (401, SN.KEY_REFUSED), (404, M.NO_EMAIL_YET), (503, SN.NOT_CONNECTED), (500, SN.UNREACHABLE)): CODE[0] = code; refused(lambda: real_post("/x", {}, 5), says, SN.Problem)
        CODE[0] = 200
        for body, says in ((b"x", SN.BAD_ANSWER), (b"[]", SN.BAD_ANSWER), (b'{"configured": false}', M.NO_MAILBOX)): ANSWER[0] = body; refused(lambda: real_post("/x", {}, 5), says, SN.Problem)
        assert not any(p == "/elsewhere" for p, *_ in got)
    finally: s.shutdown(); os.environ.pop("HUB_API_URL"); os.environ.pop("HUB_API_KEY")

print(COUNT, "relief mail tests passed")
