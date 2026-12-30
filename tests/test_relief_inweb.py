"""Plain-assert tests for the scheduled hours routes: .venv/bin/python tests/test_relief_inweb.py"""
import contextlib, datetime, io, json, logging, os, re, secrets, shutil, subprocess, sys, tempfile, urllib.parse
for k in ("HEADS_CODE", "SCHOOL_TZ", "RELIEF_JOBS", "TELEGRAM_BOT_TOKEN"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",      # before store is imported: the tests write there
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import access, app as A, history as H, store  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
from accounts import people as AP  # noqa: E402
from exams import approval as EA, relief_links as RL, schedules as SC  # noqa: E402
from relief import absences as AB, cover as CV, fill as FI, incsv as IC, inpdf as PDF, inschool as S, lessons as LS, people as P, settings as RS, tell  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

D = datetime.date
MONDAY = D(2026, 10, 12)                         # "today", in an Even week
LS.today = lambda: MONDAY
CLOCK = [datetime.datetime.fromisoformat("2026-10-12T09:00:00+08:00")]
def now():
    """a second later at every call"""
    CLOCK[0] += datetime.timedelta(seconds=1)
    return CLOCK[0].isoformat(timespec="seconds")
AB._now = now

T3 = dict(name="Term 3", start="2026-06-29", end="2026-09-04", starts_as="Odd", open=True, id="cccc3333")
T4 = dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd", open=True, id="dddd4444")
T1 = dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd", open=True, id="aaaa1111")
CAL = dict(terms=[T3, T4, T1], holidays=[dict(start="2026-10-23", end="2026-10-23", name="Deepavali")])
FLEX, IRENE, EVE, HEAD, TEAMER = "Mr Flex Ng", "Ms Irene Chua", "Ms Evelyn Koh", "Ms Grace Wong", "Mr Team Lee"
ADDED = "Mdm Added Goh"                          # on the staff list, not on the timetable
FAT = "Flexi Adjunct Teacher"
TWO, WD = day_names(2), ("Mon", "Tue", "Wed", "Thu", "Fri")
IN = lambda a="", b="": dict(kind="in", start=a, end=b)
OUT, SCHOOL = dict(kind="out", start="", end=""), dict(kind="school", start="", end="")
SIGN_IN, TEAM_ONLY = "Please sign in again.", "Only the relief team can open this."
BASE = "/api/relief/school-hours"

def hrs(week=None, dates=None, two=False):
    keys = [f"{w} {d}" for w in ("Odd", "Even") for d in WD] if two else list(WD)
    return dict(two=two, week={k: dict((week or {}).get(k, SCHOOL)) for k in keys}, dates=dates or {})

def L(day, p, n, cls, subject, *teachers): return dict(d=TWO.index(day), p=p, n=n, classes=[cls], subject=subject, group="", teachers=list(teachers), room="R1", level="Sec 1")

def world(start="08:00"):
    """periods of 30 minutes from start; Eve's Science is on Even Tue P6-P7, 10:30 to 11:30, and her Art with Flex P9, 12:00 to 12:30"""
    pub = P.fake_pub([dict(name=EVE, dept="Science"), dict(name=FLEX, dept="English", role=FAT), dict(name=IRENE, dept="Mathematics", role=FAT),
                      dict(name=HEAD, dept="Mathematics"), dict(name=TEAMER, dept="Mathematics")],
                     [L("Even Tue", 5, 2, "1A", "Science", EVE), L("Even Tue", 8, 1, "5A", "Art", EVE, FLEX), L("Even Mon", 0, 1, "1B", "Science", EVE),
                      L("Odd Wed", 6, 2, "3B", "English", FLEX), L("Even Wed", 6, 2, "3B", "English", FLEX), L("Odd Thu", 0, 1, "2A", "English", FLEX)])
    pub["model"]["school"].update(start_time=start, period_minutes=30)
    pub["model"]["NP"] = 12
    return pub

PUB = world()
store.published = lambda: PUB
AP.update(lambda d: d["people"].update({HEAD: dict(group="leader"), TEAMER: dict(extras=dict(relief=True, exams=None, admin=False)), ADDED: dict(group="teacher", added=True)}))

def fresh(terms=None):
    shutil.rmtree(AB.DIR, ignore_errors=True)
    if os.path.exists(S.PATH): os.remove(S.PATH)
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(fat_role=FAT, calendar=dict(CAL, terms=CAL["terms"] if terms is None else terms), heads=dict(Science=[HEAD])))

COUNT = 0
def t(f):
    global COUNT
    fresh(); f(); COUNT += 1
    return f

def client(name=None):
    c = A.app.test_client()
    if name: assert c.post("/login", data={"code": access.staff_code(name)}).status_code == 302
    return c
flex, irene, head, team = client(FLEX), client(IRENE), client(HEAD), client(TEAMER)

def ok(r):
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json()
def no(r, status, text=None):
    assert r.status_code == status and set(r.get_json()) == {"error"}, (r.status_code, r.get_data(as_text=True)[:300])
    if text is not None: assert r.get_json()["error"] == text, r.get_json()
def post(c, what, term=T4["id"], **body): return c.post(f"{BASE}/{what}", json=dict(body, term=term))
def get(c, term=None): return ok(c.get(BASE + (f"?term={term}" if term else "")))
def upload(c, raw, term=T4["id"], **form): return c.post(f"{BASE}/read-csv", data=dict(form, term=term, file=(io.BytesIO(raw), "hours.csv")))
def entry(name=FLEX, term=T4["id"]): return S.read()[0].get(name, {}).get(term)
def in_force(name=FLEX, term=T4["id"]): return S.confirmed()["people"].get(name, {}).get(term)
def ask(*names, term=T4["id"]): return ok(post(team, "ask", term, names=list(names or [FLEX])))
def stamp(name=FLEX, term=T4["id"]): return (entry(name, term)["sent"] or {}).get("at")
def fill(name, hours, term=T4["id"]): return post(team, "send", term, name=name, hours=hours, sent_at=stamp(name, term))
def confirm(hours, name=FLEX, term=T4["id"]):
    """asked, filled in by the team and confirmed"""
    ask(name, term=term)
    ok(fill(name, hours, term))
    return ok(post(team, "confirm", term, name=name, sent_at=entry(name, term)["sent"]["at"]))
def disk():
    try:
        with open(S.PATH, "rb") as f: return f.read()
    except FileNotFoundError: return None
def history(): return [e for e in H.read(kinds=["relief"], limit=200) if e["what"].startswith("hours ")][::-1]
@contextlib.contextmanager
def nothing_saved():
    was = disk(), len(history())
    yield
    assert (disk(), len(history())) == was, "it saved something"
@contextlib.contextmanager
def logged():
    """the error lines the app logs meanwhile, kept out of the output"""
    lines, h = [], logging.Handler(logging.ERROR)
    h.emit = lambda rec: lines.append(rec.getMessage())
    was = A.app.logger.handlers[:], A.app.logger.propagate
    A.app.logger.handlers, A.app.logger.propagate = [h], False
    try: yield lines
    finally: A.app.logger.handlers, A.app.logger.propagate = was
def absent(date="2026-10-13", by=None, periods=None, lessons=()):
    return AB.new(dict(teacher=EVE, dates=[date], periods=periods, reason="Medical", reporting_officer=HEAD, lessons=list(lessons)), PUB, by or EVE,
                  "planned" if by else "asked", may_choose=bool(by))
def key(r, subject): return next(x["key"] for x in r["lessons"] if x["subject"] == subject)
def lesson_key(subject, date): return next(x["key"] for x in LS.on_date(PUB, CAL, EVE, D.fromisoformat(date)) if x["subject"] == subject)
def free():
    """Flex on the free list for Eve's Science of Tue 13 Oct, 10:30 to 11:30: (whether listed, their row among those not free)"""
    i = urllib.parse.quote(lesson_key("Science", "2026-10-13"), safe="")
    got = ok(head.get(f"/api/relief/free?absent={urllib.parse.quote(EVE)}&key={i}"))
    return FLEX in [p["name"] for g in got["groups"] for p in g["people"]], [b for b in got["busy"] if b["name"] == FLEX]
def give(r, subject, who=FLEX): CV.change(r["id"], key(r, subject), who, TEAMER, PUB, RS.load(PUB))

TEACHER_KEYS = {"terms", "term", "two", "mine", "unread"}
TEAM_KEYS = TEACHER_KEYS | {"list", "people", "fat", "fat_role"}
EARLY = hrs(week=dict(Tue=IN("", "11:00")))
TEAM_CALLS = (("ask", dict(names=[IRENE])), ("open", dict(name=FLEX)), ("keep", dict(name=FLEX)), ("confirm", dict(name=FLEX, sent_at="x")),
              ("send-back", dict(name=FLEX, sent_at="x", note="Check Tuesday")), ("remove", dict(name=FLEX, sent_at=None)))
OWN_CALLS = (("send", dict(hours=EARLY)), ("ask-change", dict(note="Fridays off")), ("look", dict(hours=EARLY)), ("form.csv", dict(hours=EARLY)))

@t
def who_may():
    ask(FLEX, TEAMER)
    out = client()
    with nothing_saved():
        assert out.get(BASE).status_code == 401 and out.get(BASE).get_json() == {"error": SIGN_IN}
        for what, body in TEAM_CALLS + OWN_CALLS: no(post(out, what, **body), 401, SIGN_IN)
        no(upload(out, b"x"), 401, SIGN_IN)
        for c in (flex, irene, head):                            # asked, not asked, a head who only plans: none is the team
            for what, body in TEAM_CALLS: no(post(c, what, **body), 403, TEAM_ONLY)
            for what, body in OWN_CALLS: assert post(c, what, name=TEAMER, **body).status_code == 403, what
            assert upload(c, b"x", name=TEAMER).status_code == 403
        for c in (irene, head):                                  # not asked
            for what, body in OWN_CALLS: no(post(c, what, **body), 403, S.NOT_ASKED)
            no(upload(c, b"x"), 403, S.NOT_ASKED)
            got = get(c)
            assert set(got) == TEACHER_KEYS and got["mine"] is None, got
        assert post(team, "ask-change", name=FLEX, note="Fridays off").status_code == 403, "asking to change is for your own"
        for what, body in OWN_CALLS:
            if what != "ask-change": no(post(team, what, name=IRENE, **body), 400, S.NOT_ASKED)
    ok(post(flex, "send", name=FLEX, hours=EARLY))               # your own name is you
    r = absent(); give(r, "Science")
    got = get(flex)
    assert set(got) == TEACHER_KEYS and got["mine"]["sent"]["hours"] == EARLY, got
    assert TEAMER not in json.dumps(dict(got, mine=dict(got["mine"], asked=None))), "nobody else on the list"
    assert set(ok(post(flex, "look"))) == {"lessons"} and set(ok(post(flex, "look", hours=EARLY))) == {"lessons"}
    assert set(ok(post(team, "look", name=FLEX))) == {"lessons", "reliefs", "shared", "changes"}
    assert post(flex, "form.csv", hours=EARLY).status_code == 200 and upload(flex, b"x").status_code == 400
    got = get(team)
    assert set(got) == TEAM_KEYS and [x["name"] for x in got["list"]] == [FLEX, TEAMER] and set(got["list"][0]) == {"name", "entry", "gone"}
    assert got["fat"] == [FLEX, IRENE] and got["fat_role"] == FAT
    assert sorted(p["name"] for p in got["people"]) == sorted([EVE, FLEX, IRENE, HEAD, TEAMER]) and dict(name=EVE, depts=["Science"]) in got["people"]

@t
def the_numbers_on_the_tabs():
    me = lambda c: {k: v for k, v in ok(c.get("/api/relief/me")).items() if k.startswith("hours")}
    assert me(flex) == dict(hours_asked=False) and me(team) == dict(hours_asked=False, hours_waiting=0) and me(head) == dict(hours_asked=False)
    S.ask([IRENE], T3["id"], TEAMER, now())
    S.fill_in(IRENE, T3["id"], EARLY, None, TEAMER, now())
    assert me(irene) == dict(hours_asked=False) and me(team)["hours_waiting"] == 0, "a term that is over"
    ask(FLEX); ask(IRENE, term=T1["id"])
    assert me(flex) == me(irene) == dict(hours_asked=True) and me(team)["hours_waiting"] == 0
    ok(post(flex, "send", hours=EARLY)); ok(post(irene, "send", T1["id"], hours=EARLY))
    assert me(team)["hours_waiting"] == 2
    ok(post(team, "confirm", name=FLEX, sent_at=entry()["sent"]["at"]))
    assert me(team)["hours_waiting"] == 1
    ok(post(flex, "ask-change", note="Fridays off"))
    assert me(team)["hours_waiting"] == 2 and me(flex) == dict(hours_asked=True)

@t
def ask_send_confirm_end_to_end():
    start = len(history())
    got = ask(FLEX, IRENE, FLEX)
    assert [x["name"] for x in got["list"]] == [FLEX, IRENE] and entry()["asked"]["by"] == TEAMER
    ask(FLEX)                                                    # asked already: nothing new, no line
    assert get(flex)["mine"] == dict(entry(), lessons=[], idle=[])
    got = ok(post(flex, "send", hours=EARLY))
    assert got["mine"]["sent"]["hours"] == EARLY and got["mine"]["sent"]["by"] == FLEX and got["term"] == T4["id"]
    assert free() == (True, []), "only confirmed hours count"
    no(post(flex, "send", hours=EARLY), 400, S.LOCKED)
    at = entry()["sent"]["at"]
    got = ok(post(team, "send-back", name=FLEX, sent_at=at, note="  Check Tuesday "))
    assert got["list"][0]["entry"]["back"]["note"] == "Check Tuesday" and get(flex)["mine"]["back"]["note"] == "Check Tuesday"
    no(post(team, "confirm", name=FLEX, sent_at=at), 400, S.NOT_WAITING)
    ok(post(flex, "send", hours=EARLY))
    no(post(team, "confirm", name=FLEX, sent_at=at), 400, S.MOVED)
    got = ok(post(team, "confirm", name=FLEX, sent_at=entry()["sent"]["at"]))
    assert got["list"][0]["entry"]["confirmed"]["hours"] == EARLY and in_force() == EARLY
    assert free() == (False, [dict(name=FLEX, why="Not in school then (in until 11:00)")])
    ok(post(team, "remove", name=FLEX, sent_at=stamp()))
    assert entry() is None and free() == (True, [])
    lines = history()[start:]
    assert [(e["what"], e["who"]) for e in lines] == [("hours asked", TEAMER), ("hours sent", FLEX), ("hours sent back", TEAMER), ("hours sent", FLEX),
                                                    ("hours confirmed", TEAMER), ("hours removed", TEAMER)], lines
    assert IRENE in lines[0]["text"] and all(FLEX in e["text"] and "Term 4" in e["text"] for e in lines), lines
    assert not any(w in json.dumps(lines) for w in ("11:00", "Check Tuesday")), "no times and no notes"

@t
def changing_during_the_term():
    later = hrs(week=dict(Tue=IN("", "14:00")))
    early = (False, [dict(name=FLEX, why="Not in school then (in until 11:00)")])
    confirm(EARLY)
    start = len(history())
    no(post(flex, "send", hours=later), 400, S.LOCKED)
    no(post(flex, "ask-change", note="  "), 400, "Say what will change.")
    got = ok(post(flex, "ask-change", note="Fridays off"))
    assert got["mine"]["change"]["note"] == "Fridays off" and in_force() == EARLY and free() == early
    ok(post(team, "keep", name=FLEX))
    assert entry()["kept"] and not entry()["change"]
    no(post(team, "keep", name=FLEX), 400)
    no(post(flex, "send", hours=later), 400, S.LOCKED)
    ok(post(flex, "ask-change", note="Fridays off"))
    ok(post(team, "open", name=FLEX))
    ok(post(flex, "send", hours=later))
    assert in_force() == EARLY and free() == early, "still the confirmed ones"
    shown = entry()["sent"]["at"]
    ok(fill(FLEX, hrs()))               # filled in again while the team looks
    no(post(team, "confirm", name=FLEX, sent_at=shown), 400, S.MOVED)
    shown = entry()["sent"]["at"]
    ok(post(team, "open", name=FLEX))                            # opened while the team looks
    no(post(team, "confirm", name=FLEX, sent_at=shown), 400, S.NOT_WAITING)
    for bad in (None, 5, [shown]): assert post(team, "confirm", name=FLEX, sent_at=bad).status_code == 400
    ok(post(flex, "send", hours=later)); ok(post(team, "confirm", name=FLEX, sent_at=entry()["sent"]["at"]))
    assert in_force() == later and free() == (True, [])
    lines = history()[start:]
    assert [(e["what"], e["who"]) for e in lines] == [("hours change asked", FLEX), ("hours kept", TEAMER), ("hours change asked", FLEX), ("hours opened", TEAMER), ("hours sent", FLEX),
                                                    ("hours filled in", TEAMER), ("hours opened", TEAMER), ("hours sent", FLEX), ("hours confirmed", TEAMER)], lines
    assert "Fridays" not in json.dumps(lines) and all(FLEX in e["text"] for e in lines)

@t
def a_fill_in_says_which_sent_hours_it_replaces():
    ask()
    body = dict(name=FLEX, hours=hrs(week=dict(Mon=OUT)))
    ok(post(flex, "send", hours=EARLY))                          # while the team fills in
    was = stamp()
    with nothing_saved():
        no(post(team, "send", **body), 400, "Reload the page, then fill the hours in again.")
        for shown in (None, "x", 5): no(post(team, "send", sent_at=shown, **body), 400, S.MOVED)
    ok(post(team, "send", sent_at=was, **body))
    assert entry()["sent"]["hours"] == body["hours"] and entry()["sent"]["by"] == TEAMER
    ok(post(team, "confirm", name=FLEX, sent_at=stamp()))
    with nothing_saved(): no(post(team, "send", sent_at=was, **body), 400, S.MOVED)
    ok(post(team, "send", sent_at=None, **body))

@t
def remove_takes_off_only_the_hours_the_page_showed():
    ask()
    with nothing_saved(): no(post(team, "remove", name=FLEX), 400, "Reload the page, then take them off again.")
    ok(post(flex, "send", hours=EARLY))                          # while the question is open on the team's page
    with nothing_saved():
        for shown in (None, "x", 5): no(post(team, "remove", name=FLEX, sent_at=shown), 400, S.MOVED)
    assert ok(post(team, "remove", name=FLEX, sent_at=stamp()))["list"] == [] and entry() is None

@t
def hours_open_already_write_no_line():
    ask()
    with nothing_saved(): assert set(ok(post(team, "open", name=FLEX))) == TEAM_KEYS, "not filled in yet: open from the start"
    confirm(EARLY); ok(post(team, "open", name=FLEX))
    assert history()[-1]["what"] == "hours opened"
    with nothing_saved(): assert ok(post(team, "open", name=FLEX))["list"][0]["entry"]["opened"]

@t
def the_team_s_own_hours_wait_too():
    ask(TEAMER)
    for name in ({}, dict(name=TEAMER)):
        ok(post(team, "send", hours=EARLY, **name))
        assert S.waiting(entry(TEAMER)) and in_force(TEAMER) is None
        no(post(team, "send", hours=EARLY, **name), 400, S.LOCKED)
        ok(post(team, "send-back", name=TEAMER, sent_at=entry(TEAMER)["sent"]["at"], note="Again"))
    ok(post(team, "send", hours=EARLY))
    got = ok(post(team, "confirm", name=TEAMER, sent_at=entry(TEAMER)["sent"]["at"]))
    assert in_force(TEAMER) == EARLY and got["mine"]["confirmed"]["by"] == TEAMER

@t
def confirm_lists_what_it_rules_out():
    global MONDAY
    today, MONDAY = MONDAY, D(2026, 9, 28)
    try: give(absent("2026-09-29"), "Science")                   # past by the time the team looks
    finally: MONDAY = today
    r = absent(); give(r, "Science")                             # approved; its Art says Flex is there
    absent("2026-10-27", by=HEAD, periods=[5, 6], lessons=[dict(key=lesson_key("Science", "2026-10-27"), relief=FLEX)])
    give(absent("2026-10-26"), "Science")                        # 08:00 to 08:30 on a Monday: inside the hours
    give(absent("2027-01-12", periods=[5, 6]), "Science")        # in the next term
    gone = absent("2026-11-10"); give(gone, "Science"); AB.cancel(gone["id"], "Back", EVE)    # its Art said Flex is there, too
    confirm(hrs(week={d: OUT for d in WD}), term=T1["id"])       # confirmed for that term: no part of this one
    ask()
    new = hrs(week=dict(Tue=IN("", "11:00")))
    ok(post(flex, "send", hours=new))
    with nothing_saved(): got = ok(post(team, "look", name=FLEX))
    sci = dict(periods="P6–P7", time="10:30–11:30", classes=["1A"], subject="Science", absent=EVE, state="approved")
    assert [{k: v for k, v in x.items() if k != "id"} for x in got["reliefs"]] == [dict(sci, date="2026-10-13"), dict(sci, date="2026-10-27")], got["reliefs"]
    assert got["reliefs"][0]["id"] == r["id"]
    assert got["shared"] == [dict(date="2026-10-13", periods="P9", classes=["5A"], subject="Art", absent=EVE, id=r["id"], key=key(r, "Art"))], got["shared"]
    assert got["changes"] == [dict(day="Tue", was="School hours", now="In until 11:00")], got["changes"]
    assert got["lessons"] == [f"{FLEX} teaches 5A Art on Even Tue, 12:00 to 12:30, when they are not in"], got["lessons"]
    other = ok(post(team, "look", name=FLEX, hours=hrs()))       # other hours than those sent
    assert other == dict(lessons=[], reliefs=[], shared=[], changes=[]) and entry()["sent"]["hours"] == new
    AB.not_needed(r["id"], key(r, "Science"), "Merged", TEAMER, team=True, pub=PUB)
    assert [x["date"] for x in ok(post(team, "look", name=FLEX))["reliefs"]] == ["2026-10-27"]

@t
def a_split_lesson_and_a_new_pick_are_looked_at_each_by_itself():
    r = absent(periods=[5, 6]); k = key(r, "Science")
    CV.split(r["id"], k, 6, TEAMER)
    for i, who in ((0, FLEX), (1, FLEX)): CV.change(r["id"], f"{k}#{i}", who, TEAMER, PUB, RS.load(PUB))
    ask()
    got = ok(post(team, "look", name=FLEX, hours=EARLY))["reliefs"]
    assert [(x["periods"], x["time"]) for x in got] == [("P7", "11:00–11:30")], got
    fresh()
    r = absent(periods=[5, 6]); k = key(r, "Science"); st = RS.load(PUB)
    CV.change(r["id"], k, IRENE, TEAMER, PUB, st); CV.send_out(r["id"], k, IRENE, TEAMER, PUB, st); CV.ask_change(r["id"], k, "A meeting", IRENE)
    CV.set_pick(r["id"], k, dict(who=FLEX, by="ai", reason="x"), PUB, st, into="change")
    ask()
    got = ok(post(team, "look", name=FLEX, hours=EARLY))["reliefs"]
    assert [(x["periods"], x["state"], x.get("new_pick")) for x in got] == [("P6–P7", "change", True)], got      # Irene asked to change; Flex waits for the team
    ask(IRENE)
    got = ok(post(team, "look", name=IRENE, hours=EARLY))["reliefs"]
    assert [(x["state"], "new_pick" in x) for x in got] == [("change", False)], got                               # the one who asked is no new pick

@t
def relief_asked_for_a_shared_lesson_while_its_hours_wait():
    """what the panel's Ask for relief anyway does, pressed before Confirm: the lesson asks for relief at once, and nothing of the hours changes"""
    r = absent(periods=[8, 8], lessons=[dict(key=lesson_key("Art", "2026-10-13"), needed=True)]); AB._save(dict(r, exams=dict(id="e1", kind="exam"), by="the exams committee",
        lessons=[dict(r["lessons"][0], needed=False, not_needed=dict(by="app", why=f"{FLEX} is there"))]))       # as an exam's request is kept
    ask(); ok(post(flex, "send", hours=EARLY)); was = disk()
    [x] = ok(post(team, "look", name=FLEX))["shared"]
    url = f"/api/relief/absences/{x['id']}/lessons/{urllib.parse.quote(x['key'], safe='')}/needed"
    no(flex.post(url, json={}), 403)
    ok(team.post(url, json={}))
    assert ok(post(team, "look", name=FLEX))["shared"] == [] and disk() == was and in_force() is None
    y = AB.load(r["id"])["lessons"][0]; assert (y["needed"], y["not_needed"], y["relief"]) == (True, None, None)
    ok(post(team, "confirm", name=FLEX, sent_at=stamp())); assert AB.load(r["id"])["lessons"][0] == y

@t
def a_lesson_damaged_by_hand_is_passed_over():
    good = absent(); give(good, "Science")
    bad = absent("2026-10-27"); r = AB.load(bad["id"]); del r["lessons"][0]["date"]; AB._save(r)
    ask(); ok(post(flex, "send", hours=EARLY))
    with logged() as lines: got = ok(post(team, "look", name=FLEX))
    assert [x["id"] for x in got["reliefs"]] == [good["id"]], got["reliefs"]
    assert sorted(x["date"] for x in got["shared"]) == ["2026-10-13", "2026-10-27"], "the damaged absence's other lesson is still read"
    assert lines == ["relief: a lesson could not be held against scheduled hours (KeyError)"], lines
    ok(post(team, "confirm", name=FLEX, sent_at=stamp()))

@t
def the_times_are_those_in_use_on_the_date():
    r = absent(periods=[5, 6]); give(r, "Science")
    ask()
    until = hrs(week=dict(Tue=IN("", "11:30")))
    assert ok(post(team, "look", name=FLEX, hours=until))["reliefs"] == []
    tt = store.Timetables(PUB, copies=["a special"], cal=CAL)
    tt._weeks["2026-10-12"] = world(start="09:00")
    old, store.published = store.published, lambda: tt
    try: got = ok(post(team, "look", name=FLEX, hours=until))["reliefs"]
    finally: store.published = old
    assert [x["date"] for x in got] == ["2026-10-13"], got

@t
def the_lessons_left_out():
    ask()
    say = lambda h: ok(post(flex, "look", hours=h))["lessons"]
    english = "You teach 3B English on {}, 11:00 to 12:00, when you are not in"
    assert say(hrs()) == [] and say(hrs(week=dict(Wed=IN("11:00", "12:00")))) == [], "in for the whole lesson"
    assert say(hrs(week=dict(Wed=OUT))) == [english.format("Wed")]
    assert say(hrs(week=dict(Thu=IN("08:15", "")))) == ["You teach 2A English on Odd Thu, 08:00 to 08:30, when you are not in"], "the lesson is one week's"
    assert say(hrs(week={"Even Wed": IN("", "11:30")}, two=True)) == [english.format("Even Wed")], "the hours are one week's"
    assert say(hrs(week={"Odd Wed": OUT, "Even Wed": IN("11:30", "")}, two=True)) == [english.format("Wed")]
    got = ok(post(flex, "send", hours=hrs(week=dict(Tue=OUT, Wed=OUT))))
    assert got["mine"]["lessons"] == ["You teach 5A Art on Even Tue, 12:00 to 12:30, when you are not in", english.format("Wed")], got["mine"]

@t
def what_changes():
    was = hrs(week=dict(Mon=OUT, Tue=IN("10:00", "13:00")), dates={"2026-10-20": OUT, "2026-10-21": OUT})
    confirm(was)
    look = lambda h: ok(post(team, "look", name=FLEX, hours=h))["changes"]
    assert look(was) == []
    assert look(hrs(week=dict(Tue=IN("10:00", "")), dates={"2026-10-21": OUT, "2026-10-14": IN("", "12:00")})) == [
        dict(day="Mon", was="Not in", now="School hours"), dict(day="Tue", was="In 10:00 to 13:00", now="In from 10:00"),
        dict(day="Wed 14 Oct", was="School hours", now="In until 12:00"), dict(day="Tue 20 Oct", was="Not in", now="In from 10:00")]
    two = hrs(week={"Odd Mon": OUT, "Even Tue": IN("10:00", "13:00")}, dates=was["dates"], two=True)
    assert look(two) == [dict(day="Even Mon", was="Not in", now="School hours"), dict(day="Odd Tue", was="In 10:00 to 13:00", now="School hours")]

@t
def dates_that_do_nothing_any_more():
    ask()
    h = hrs(dates={"2026-10-20": OUT, "2026-11-19": OUT, "2026-10-21": OUT})
    ok(post(flex, "send", hours=h))
    assert get(flex)["mine"]["idle"] == []
    store.write_json(RS.PATH, dict(fat_role=FAT, calendar=dict(terms=[dict(T4, end="2026-11-13")], holidays=[dict(start="2026-10-21", end="2026-10-21", name="Closed")])))
    assert get(flex)["mine"]["idle"] == ["2026-10-21", "2026-11-19"]
    ok(fill(FLEX, h))                   # kept dates never stop a save
    form = post(flex, "form.csv", hours=h).data
    assert ok(upload(flex, form)) == dict(hours=h)
    no(post(flex, "look", hours=hrs(dates={"2026-11-18": OUT})), 400, "Wed 18 Nov is not in Term 4.")

@t
def which_term():
    got = get(team)
    assert got["terms"] == [dict({k: x[k] for k in ("id", "name", "start", "end")}, asked=False, waiting=0) for x in (T4, T1)] and got["term"] == T4["id"] and got["two"] is True
    ask(IRENE, term=T1["id"])
    assert get(team)["list"] == [] and [x["name"] for x in get(team, T1["id"])["list"]] == [IRENE]
    fresh([T3, T1])
    assert get(team)["term"] == T1["id"], "between terms: the next"
    fresh([{k: v for k, v in x.items() if k != "id"} for x in (T4, T1)])       # settings from before terms had marks
    first = get(team)["term"]
    ask(term=first)
    assert first and first == get(team)["term"] and list(S.read()[0][FLEX]) == [first] == [store.read_json(RS.PATH)["calendar"]["terms"][0]["id"]]

@t
def the_term_a_teacher_was_asked_for():
    asked = lambda got: [x["asked"] for x in got["terms"]]
    waits = lambda: [x["waiting"] for x in get(team)["terms"]]
    S.ask([IRENE], T3["id"], TEAMER, now())                      # over: it counts for nothing
    ask(FLEX, TEAMER, term=T1["id"])                             # the next term only
    got = get(flex)
    assert got["term"] == T1["id"] and got["mine"] and asked(got) == [False, True], got
    assert get(flex, T4["id"])["mine"] is None and get(flex, T4["id"])["term"] == T4["id"], "a term named is the one answered"
    got = get(team)
    assert got["term"] == T4["id"] and got["mine"] is None and asked(got) == [False, True], "the team: the term now, asked or not"
    for c in (irene, head): assert get(c)["term"] == T4["id"] and asked(get(c)) == [False, False], "not asked: the term now"
    ask(FLEX)                                                    # both
    assert get(flex)["term"] == T4["id"] and asked(get(flex)) == [True, True]
    for term in (T4["id"], T1["id"]): ok(post(flex, "send", term, hours=EARLY))
    ok(post(team, "send", T1["id"], hours=EARLY))
    assert waits() == [1, 2] and ok(team.get("/api/relief/me"))["hours_waiting"] == 3
    ok(post(team, "confirm", name=FLEX, sent_at=entry()["sent"]["at"]))
    assert waits() == [0, 2]
    ok(post(flex, "ask-change", note="Fridays off"))
    assert waits() == [1, 2]
    for c in (flex, irene, head): assert all(set(x) == {"id", "name", "start", "end", "asked"} for x in get(c)["terms"]), "no count reaches a teacher"
    assert "waiting" not in json.dumps(get(flex))

@t
def a_note_that_cannot_be_written():
    confirm(EARLY)
    bad = "Fridays \ud800"
    with nothing_saved(): no(post(flex, "ask-change", note=bad), 400, "The note has a character that cannot be saved. Type it again.")
    ok(post(team, "open", name=FLEX)); ok(post(flex, "send", hours=EARLY))
    with nothing_saved(): no(post(team, "send-back", name=FLEX, sent_at=entry()["sent"]["at"], note=bad), 400, "The note has a character that cannot be saved. Type it again.")
    assert not os.path.exists(S.PATH + ".tmp")
    ok(post(flex, "ask-change", note="Fridays off 🙂 é"))

@t
def a_damaged_calendar_leaves_the_relief_page_open():
    ask()
    for cal in (None, [], dict(terms=[dict(id=T4["id"], name="Term 4", start="2026-09-07")]), dict(terms=[None]), dict(terms=5)):
        store.write_json(RS.PATH, dict(fat_role=FAT, calendar=cal))
        with logged() as lines:
            assert ok(flex.get("/api/relief/me"))["hours_asked"] is False, cal
            got = ok(team.get("/api/relief/me")); assert (got["hours_asked"], got["hours_waiting"]) == (False, 0), cal
        assert len(lines) == 2 and all("scheduled hours" in x for x in lines), lines

@t
def a_term_that_is_over():
    S.ask([FLEX], T3["id"], TEAMER, now())
    with nothing_saved():
        no(post(team, "ask", T3["id"], names=[IRENE]), 400, "Term 3 is over.")
        no(post(flex, "send", T3["id"], hours=EARLY), 400, "Term 3 is over.")
        no(post(team, "send", T3["id"], name=FLEX, hours=EARLY), 400, "Term 3 is over.")

@t
def no_term_yet():
    for terms in ([], [T3]):
        fresh(terms)
        got = get(team)
        assert (got["terms"], got["term"], got["mine"], got["list"], got["unread"]) == ([], None, None, [], False), got
        assert get(flex)["terms"] == []
        with nothing_saved():
            for term in (None, "x"): no(post(team, "ask", term, names=[FLEX]), 400, "Add the term in Relief settings first.")

@t
def only_published_teachers_are_asked():
    with nothing_saved():
        no(post(team, "ask", names=[FLEX, "Mr Nobody"]), 400, "Mr Nobody is not on the published timetable.")
        no(post(team, "ask", names=[ADDED]), 400, f"{ADDED} is not on the published timetable.")
    assert ADDED not in [p["name"] for p in get(team)["people"]]

@t
def gone_from_the_timetable():
    S.ask(["Ms Left Lim", FLEX], T4["id"], TEAMER, now())
    assert [(x["name"], x["gone"]) for x in get(team)["list"]] == [(FLEX, False), ("Ms Left Lim", True)]
    no(post(team, "ask", names=["Ms Left Lim"]), 400)
    assert [x["name"] for x in ok(post(team, "remove", name="Ms Left Lim", sent_at=None))["list"]] == [FLEX]
    no(post(team, "remove", name="Ms Left Lim", sent_at=None), 400, S.NOT_ASKED)

@t
def csv_over_the_wire():
    ask()
    with nothing_saved():
        r = post(flex, "form.csv", hours=hrs(week=dict(Tue=IN("", "13:00")), dates={"2026-10-20": OUT}))
        assert r.status_code == 200 and r.mimetype == "text/csv" and "Term 4.csv" in r.headers["Content-Disposition"], r.headers
        assert r.data.startswith(b"\xef\xbb\xbfDay or date,") and r.data.count(b"\xef\xbb\xbf") == 1
        edited = r.data.replace(b"Tue,In,,13:00", b"Tue,In,07.30,1.30").replace(b"2026-10-20", b"21/10/2026")
        assert ok(upload(flex, edited)) == dict(hours=hrs(week=dict(Tue=IN("07:30", "13:30")), dates={"2026-10-21": OUT}))
        assert ok(upload(team, edited, name=FLEX))["hours"]["dates"] == {"2026-10-21": OUT}
        r = upload(flex, b"Day or date,In or not,From,To\r\nMon,In,,\r\nTue,Maybe,,\r\n23/10/2026,Not in,,\r\n21/12/2026,Not in,,\r\n")
        assert r.status_code == 400 and set(r.get_json()) == {"error", "rows"}, r.get_json()
        assert r.get_json()["rows"] == [dict(row=3, text="Write In or Not in in the second column."), dict(row=4, text="Fri 23 Oct is not a school day in the calendar."),
                                        dict(row=5, text="Mon 21 Dec is not in Term 4.")]
        assert upload(flex, b"%PDF").get_json()["rows"][0]["row"] == 1
        good = r"Day or date,In or not,From,To".encode() + b"\r\nMon,In,,\r\n"
        assert upload(flex, good + b"," * (64 * 1024 - len(good))).status_code == 200, "64 KB is not too large"
        no(upload(flex, good + b"," * (64 * 1024 - len(good) + 1)), 400, "This file is too large. The form is a small file.")
        no(upload(flex, b"," * (200 * 1024)), 400, "This file is too large. The form is a small file.")
        no(flex.post(f"{BASE}/read-csv", data=dict(term=T4["id"])), 400, "Choose a file.")
        no(flex.post(f"{BASE}/read-csv", json=dict(term=T4["id"])), 400)
    odd = "Term “4”/\nÉ\""
    fresh([dict(T4, name=odd)]); ask()
    assert post(flex, "form.csv", hours=hrs()).status_code == 200, "any name a term can have"

@t
def an_unread_record():
    confirm(EARLY)
    with open(S.PATH, "w") as f: f.write('{"people": {')
    with nothing_saved():
        got = get(team); assert got["unread"] is True and got["list"] == [] and got["mine"] is None and got["people"], got
        got = get(flex); assert got["unread"] is True and got["mine"] is None and set(got) == TEACHER_KEYS
        assert ok(team.get("/api/relief/me"))["hours_waiting"] == 0
        for what, body in TEAM_CALLS: no(post(team, what, **body), 400, S.DAMAGED)
        for what, body in OWN_CALLS: no(post(flex, what, **body), 400, S.DAMAGED)
        for c, form in ((flex, {}), (team, dict(name=FLEX))): no(upload(c, b"Day or date,In or not,From,To\r\nMon,In,,\r\n", **form), 400, S.DAMAGED)
        assert [(x["asked"], x["waiting"]) for x in get(team)["terms"]] == [(False, 0)] * 2 and get(flex)["term"] == T4["id"]
        assert [x["asked"] for x in get(flex)["terms"]] == [False] * 2

@t
def malformed_bodies_are_400():
    ask()
    with nothing_saved():
        calls = TEAM_CALLS + OWN_CALLS
        for what, _ in calls:
            for raw in ("[]", "null", "5", '"x"', "{", ""): no(team.post(f"{BASE}/{what}", data=raw, content_type="application/json"), 400)
        for what, body in calls:
            for term in (None, 5, "nope", [T4["id"]], {}): assert post(team, what, term, **body).status_code in (400, 403), (what, term)
            if what == "ask": continue
            for name in (5, "", [FLEX], {}, True): no(post(team, what, **dict(body, name=name)), 400)
        for names in (None, "Mr Flex Ng", [], [5], [None], [[FLEX]], {}): no(post(team, "ask", names=names), 400)
        for bad in (None, [], 5, "x", dict(week=[]), dict(dates=[]), dict(two=1), hrs(week=dict(Mon=IN("7am"))), hrs(week=dict(Mon=dict(kind="away"))), hrs(dates={"x": OUT})):
            for what in ("send", "form.csv"): no(post(flex, what, hours=bad), 400)
            if bad is not None: no(post(flex, "look", hours=bad), 400)
        no(post(flex, "look"), 400, "No hours have been sent yet.")
        for note in (None, 5, "", "x" * 301): no(post(team, "send-back", name=FLEX, sent_at="x", note=note), 400)
        assert team.get(f"{BASE}?term=nope").status_code == 400
        old, store.published = store.published, lambda: None
        try: assert A.app.test_client().get(BASE).status_code == 401 and team.get(BASE).status_code == 409 and team.get("/api/relief/me").status_code == 200
        finally: store.published = old

# ---- the report for HODs
PDFTOTEXT = shutil.which("pdftotext")            # without it the words of a report are not read back; all else is still checked
if not PDFTOTEXT: print("pdftotext is not installed: the words of the reports are NOT checked")

def report(c=None, names=(FLEX,), term=T4["id"], **body):
    """-> (the answer, the rows the PDF was drawn from)"""
    seen, real = [], PDF.report
    def spy(school, term, rows, made_at, out): seen.extend(rows); return real(school, term, rows, made_at, out)
    PDF.report = spy
    try: return post(c or team, "report.pdf", term, names=list(names), **body), seen
    finally: PDF.report = real
def made(r):
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF"), (r.status_code, r.get_data(as_text=True)[:300])
    return r.data
def page_count(data): return len(re.findall(rb"/Type\s*/Page[^s]", data))
def words(data):
    """the text of each page, its runs of spaces made one; None without pdftotext"""
    if not PDFTOTEXT: return None
    got = subprocess.run([PDFTOTEXT, "-layout", "-", "-"], input=data, capture_output=True, check=True).stdout.decode()
    return [re.sub(r"[ \t]+", " ", page) for page in got.split("\f")[:page_count(data)]]
def filled(name, hours, term=T4["id"]):
    """on the list and sent, by the team"""
    S.ask([name], term, TEAMER, now()); S.fill_in(name, term, hours, stamp(name, term), TEAMER, now())
@contextlib.contextmanager
def published(pub):
    old, store.published = store.published, lambda: pub
    try: yield
    finally: store.published = old

RICH = hrs(two=True, week={"Odd Mon": OUT, "Even Mon": IN("07:45", ""), "Odd Tue": IN("", "11:15"), "Even Tue": IN("08:20", "13:40"), "Even Wed": OUT},
           dates={"2026-10-20": OUT, "2026-10-21": IN("09:10", "12:50")})

@t
def a_department_starts_a_page():
    pub = world()
    rows = {x["name"]: x for x in pub["model"]["setup"]["teachers"]}
    rows[FLEX]["dept2"] = "Science"
    gone = "Ms Left Lim"
    for name in (FLEX, IRENE, gone): filled(name, EARLY)
    with published(pub):
        r, got = report(names=(IRENE, gone, FLEX, IRENE))
        data = made(r)
        assert "scheduled hours Term 4 all.pdf" in r.headers["Content-Disposition"], r.headers
        assert {x["name"]: x["depts"] for x in got} == {FLEX: ["English", "Science"], IRENE: ["Mathematics"], gone: ["No department"]}, got
        assert page_count(data) == 4, page_count(data)
        if PDFTOTEXT:
            for page, dept, who in zip(words(data), ("English", "Mathematics", "Science", "No department"), (FLEX, IRENE, FLEX, gone)):
                assert f"Department: {dept}" in page and who in page and page.count("Verified by") == 1, (dept, page)
                assert "Sample School" in page and "Scheduled hours" in page and "Term 4, 7 Sep 2026 to 20 Nov 2026" in page and "Made 12 Oct 2026" in page, page
        r, got = report(names=(IRENE, gone, FLEX), dept="Science")
        data = made(r)
        assert "scheduled hours Term 4 Science.pdf" in r.headers["Content-Disposition"] and [x["name"] for x in got] == [FLEX] and page_count(data) == 1
        if PDFTOTEXT: assert "Department: Science" in words(data)[0] and IRENE not in words(data)[0] and "English" not in words(data)[0]
        assert [x["name"] for x in report(names=(IRENE, gone, FLEX), dept="No department")[1]] == [gone]
        with nothing_saved():
            for dept in ("Art", "", 5, ["Science"], {}): no(report(names=(IRENE, FLEX), dept=dept)[0], 400, "None of those teachers is in that department.")
            no(report(names=(IRENE,), dept="No department")[0], 400, "None of those teachers is in that department.")

@t
def it_says_what_was_sent():
    confirm(EARLY)
    confirm(EARLY, name=IRENE)
    ok(post(team, "open", name=FLEX))
    ok(post(flex, "send", hours=RICH))
    at = entry()["sent"]["at"]
    store.write_json(RS.PATH, dict(fat_role=FAT, calendar=dict(CAL, holidays=CAL["holidays"] + [dict(start="2026-10-21", end="2026-10-21", name="Closed")])))
    r, got = report(names=(FLEX, IRENE))
    data = made(r)
    mine, hers = (next(x for x in got if x["name"] == n) for n in (FLEX, IRENE))
    assert (mine["waiting"], mine["sent_at"], mine["sent_by"], mine["hours"]) == (True, at, FLEX, RICH) and mine["role"] == FAT
    assert (hers["waiting"], hers["hours"], hers["changes"], hers["sent_at"], hers["sent_by"]) == (False, EARLY, None, entry(IRENE)["confirmed"]["at"], TEAMER)
    assert mine["changes"] and mine["lessons"] and list(mine["idle"]) == ["2026-10-21"]
    if PDFTOTEXT:
        text = "\n".join(words(data))
        english, maths = words(data)
        sent = datetime.datetime.fromisoformat(at)
        assert f"Waiting to be confirmed. Sent 12 Oct 2026, {sent:%H:%M}." in english and "Filled in by" not in english, english
        assert f"Confirmed 12 Oct 2026" in maths and f"by {TEAMER}" in maths and "Waiting" not in maths and "What changes" not in maths, maths
        for line in ("Day Odd week Even week", "Mon Not in In from 07:45", "Tue In until 11:15 In 08:20 to 13:40", "Wed School hours Not in",
                     "Thu School hours School hours", "Tue 20 Oct Not in", "Wed 21 Oct In 09:10 to 12:50", "Wed 21 Oct is not a school day in the calendar.",
                     "Lessons these hours leave out", "What changes from the hours confirmed now", "Odd Mon School hours Not in"):
            assert line in english, (line, english)
        assert all(x in " ".join(english.split()) for x in mine["lessons"]), english
        assert "Mon School hours" in maths and "Tue In until 11:00" in maths and "Odd week" not in maths, "one column when the weeks are the same"
        assert all(x in maths for x in ("Verified by", "Signature", "Date")) and text.count("Verified by") == 2

@t
def who_filled_it_in_and_what_is_not_there():
    filled(FLEX, hrs(two=True))
    data = made(report()[0])
    assert report()[1][0]["changes"] is None, "no hours in force yet"
    if PDFTOTEXT:
        page = words(data)[0]
        assert f"Filled in by {TEAMER}." in page and "What changes" not in page and "Different dates" not in page, page
        assert "Lessons these hours leave out" in page and "None." in page and "odd and even weeks alike" in page, page
    ok(post(team, "confirm", name=FLEX, sent_at=entry()["sent"]["at"]))
    ok(fill(FLEX, hrs(two=True)))       # waiting again, and the same
    data = made(report()[0])
    assert report()[1][0]["changes"] == []
    if PDFTOTEXT: assert "Nothing changes." in words(data)[0]

@t
def only_waiting_or_confirmed_hours():
    nothing = lambda *n: f"There are no hours to report for {', '.join(n)}: nothing is waiting or confirmed."
    confirm(EARLY, name=IRENE)
    ask(FLEX, TEAMER)
    with nothing_saved(): no(report(names=(FLEX, IRENE, TEAMER))[0], 400, nothing(FLEX, TEAMER))
    for back in ("send-back", "open"):
        ok(fill(FLEX, EARLY))
        ok(post(team, back, name=FLEX, **(dict(sent_at=entry()["sent"]["at"], note="Again") if back == "send-back" else {})))
        with nothing_saved(): no(report()[0], 400, nothing(FLEX))
        got = report(names=(IRENE,))[1]
        assert got[0]["waiting"] is False
    ok(fill(IRENE, hrs()))
    ok(post(team, "open", name=IRENE))                           # sent but opened: the confirmed ones
    got = report(names=(IRENE,))[1]
    assert (got[0]["waiting"], got[0]["hours"]) == (False, EARLY), got

@t
def it_is_what_confirm_confirms():
    ask()
    ok(post(flex, "send", hours=RICH))
    r, got = report()
    data = made(r)
    ok(post(team, "confirm", name=FLEX, sent_at=got[0]["sent_at"]))
    held = in_force()
    assert held == got[0]["hours"] == RICH
    if PDFTOTEXT:
        page = words(data)[0]
        said = lambda s: "Not in" if s["kind"] == "out" else "School hours" if s["kind"] == "school" else (
            f"In {s['start']} to {s['end']}" if s["start"] and s["end"] else f"In from {s['start']}" if s["start"] else f"In until {s['end']}")
        lines = [f"{d} {said(held['week'][f'Odd {d}'])} {said(held['week'][f'Even {d}'])}" for d in WD]
        lines += [f"{S._nice(D.fromisoformat(iso))} {said(slot)}" for iso, slot in held["dates"].items()]
        assert [x.strip() for x in page.splitlines() if re.match(r" ?(Mon|Tue|Wed|Thu|Fri)\b", x)] == lines, page
    ok(fill(FLEX, RICH))
    shown = report()[1][0]["sent_at"]
    ok(fill(FLEX, EARLY))               # filled in again after the report
    no(post(team, "confirm", name=FLEX, sent_at=shown), 400, S.MOVED)

@t
def long_and_odd():
    fresh([dict(T4, end="2026-12-18")])
    days = [D(2026, 9, 7) + datetime.timedelta(n) for n in range(100)]
    days = [d for d in days if d.weekday() < 5 and d != D(2026, 10, 23)][:60]
    name = "Ms Zoë <Lim> & Ng"
    filled(name, hrs(dates={d.isoformat(): OUT for d in days}))
    data = made(report(names=(name,))[0])
    assert page_count(data) == 2, page_count(data)
    if PDFTOTEXT:
        first, second = words(data)
        assert name in first and f"{name} (continued)" in second and "Department: No department" in second and "Page 2" in second, (first, second)
        assert all(f"{S._nice(d)} Not in" in first + second for d in days) and second.count("Verified by") == 1 and "Verified by" not in first
    short = "Mr Short Teo"                                       # one that does not fit what is left of a page starts the next
    filled(short, hrs(dates={d.isoformat(): OUT for d in days[:5]}))
    for n in ("Mr Short Ang", "Mr Short Bay"): filled(n, hrs(dates={d.isoformat(): OUT for d in days[:5]}))
    data = made(report(names=(short, "Mr Short Ang", "Mr Short Bay"))[0])
    assert page_count(data) >= 2
    if PDFTOTEXT:
        got = words(data)
        assert "(continued)" not in "".join(got) and all(p.count("Verified by") == sum(p.count(n) for n in (short, "Mr Short Ang", "Mr Short Bay")) for p in got), got

@t
def the_report_is_the_team_s():
    filled(FLEX, EARLY); filled(IRENE, EARLY)
    with nothing_saved():
        no(report(client())[0], 401, SIGN_IN)
        for c in (flex, irene, head): no(report(c)[0], 403, TEAM_ONLY)
        for names in (None, FLEX, [], [5], [None], [""], {}): no(post(team, "report.pdf", names=names), 400, "Choose a teacher and a term.")
        no(post(team, "report.pdf"), 400, "Choose a teacher and a term.")
        no(report(names=(FLEX, TEAMER))[0], 400, f"{TEAMER} is not on the list for Term 4.")
        no(report(term=T1["id"])[0], 400, f"{FLEX} is not on the list for Term 1.")
        no(report(term=T3["id"])[0], 400, "Term 3 is over.")
        for raw in ("[]", "null", "{", ""): no(team.post(f"{BASE}/report.pdf", data=raw, content_type="application/json"), 400)
    start, was = len(history()), disk()
    made(report(names=(FLEX, IRENE, FLEX))[0])
    made(report()[0])
    lines = history()[start:]
    assert [(e["what"], e["who"], e["text"]) for e in lines] == [("hours reported", TEAMER, f"Scheduled hours for Term 4, {n}: report made for the heads of department")
                                                                for n in ("2 teachers", "1 teacher")], lines
    assert disk() == was, "nothing is saved"
    with open(S.PATH, "w") as f: f.write('{"people": {')
    with nothing_saved(): no(report()[0], 400, S.DAMAGED)

# ---- the report's pages: what is drawn and where (these need no pdftotext)
def a_row(name, depts=("English",), dates=0, changes=None, lessons=0, two=False):
    """a made-up row: dates different dates, that many changes and lessons, each told apart by its number"""
    days = [D(2027, 1, 4) + datetime.timedelta(n) for n in range(dates)]
    hours = hrs(two=two, week={"Odd Mon": OUT} if two else {}, dates={d.isoformat(): OUT for d in days})
    return dict(name=name, depts=list(depts), role="", sent_at="2026-10-12T09:00:00+08:00", sent_by=name, hours=hours, waiting=True, idle={},
                lessons=[f"lesson {n:02d}" for n in range(lessons)],
                changes=None if changes is None else [dict(day=f"C{n:02d}", was=f"was {n:02d}", now=f"now {n:02d}") for n in range(changes)])

def pages_of(rows):
    """each page's (texts: [(words, x, y)] from the top, the y of each rule between two teachers)"""
    pages = [([], [])]
    class Recorder(canvas.Canvas):
        def drawString(self, x, y, text, *a, **k): pages[-1][0].append((text, x, y)); super().drawString(x, y, text, *a, **k)
        def line(self, x1, y1, x2, y2):
            if self._lineWidth == 1 and x1 == PDF.MARGIN: pages[-1][1].append(y1)
            super().line(x1, y1, x2, y2)
        def showPage(self): pages.append(([], [])); super().showPage()
    real, canvas.Canvas = canvas.Canvas, Recorder
    try: PDF.report("CTSS", T4, rows, "2026-10-12T09:00:00+08:00", io.BytesIO())
    finally: canvas.Canvas = real
    return pages[:-1]

def above(texts, start, y):
    """whether words beginning with start are on the page above y"""
    return any(t.startswith(start) and at > y for t, _, at in texts)

@t
def a_table_that_runs_on_keeps_its_headings():
    seen = set()
    for n in range(0, 70):
        for texts, _ in pages_of([a_row("Ms A Teo", dates=n, lessons=n, changes=n)]):
            for said, x, y in texts:
                if re.match(r"was \d\d$", said): kind, need = "changes", ("What changes from", "Confirmed now", "These hours")
                elif re.match(r"lesson \d\d$", said): kind, need = "lessons", ("Lessons these hours",)
                elif said == "Not in": kind, need = "dates", ("Different dates",)
                else: continue
                for start in need: assert above(texts, start, y), (n, kind, said, start, [t for t, _, _ in texts])
                if any(t.startswith(need[0]) and t.endswith("(continued)") for t, _, _ in texts): seen.add(kind)
    assert seen == {"changes", "lessons", "dates"}, seen
    split = 0                                                    # a week table, in a block longer than a page that starts low down
    for n in range(0, 40):
        for texts, _ in pages_of([a_row("Ms A Teo", dates=n), a_row("Ms B Teo", dates=60, two=True)]):
            mine = [y for t, _, y in texts if t.startswith("Ms B")]        # where the two-week teacher's lines begin on this page
            for said, x, y in texts:
                if said in WD and x == PDF.MARGIN and mine and y < mine[0]:
                    assert above(texts, "Odd week", y) and above(texts, "The week", y), (n, [t for t, _, _ in texts])
            split += any(t == "The week (continued)" for t, _, _ in texts)
    assert split, "no week table was split"

@t
def the_signature_is_never_alone():
    def alone(last, **kw):
        """the numbers of different dates at which the signature's page lacks the line before it"""
        return [n for n in range(0, 75) if any(any(t == "Verified by" for t, _, _ in texts) and not any(re.match(last, t) for t, _, _ in texts)
                                               for texts, _ in pages_of([a_row("Ms A Teo", dates=n, **kw)]))]
    assert alone(r"None\.$") == []
    assert alone(r"Nothing changes\.$", changes=0) == []
    assert alone(r"was 02$", changes=3) == []

@t
def pages_are_numbered_for_each_department():
    pages = pages_of([a_row("Ms A Teo", dates=60), a_row("Mr B Ng", depts=("Science",)), a_row("Mr C Ng", depts=("Art",))])
    heads = [(next(t for t, _, _ in texts if t.startswith("Department:")), next(t for t, _, _ in texts if t.startswith("Made ")).split(" · ")[1]) for texts, _ in pages]
    assert heads == [("Department: Art", "Page 1 of 1"), ("Department: English", "Page 1 of 2"), ("Department: English", "Page 2 of 2"),
                     ("Department: Science", "Page 1 of 1")], heads

@t
def no_rule_with_nothing_under_it():
    drawn = 0
    for n in range(0, 40):
        for texts, rules in pages_of([a_row("Ms A Teo", dates=n), a_row("Ms B Teo", dates=60), a_row("Ms C Teo")]):
            for rule in rules:
                drawn += 1
                assert any(y < rule for _, _, y in texts), (n, rule)
    assert drawn, "no rule was seen"

@t
def teachers_go_by_name_within_a_department():
    texts = [x for page, _ in pages_of([a_row(n) for n in ("Ms Cara Ho", "mr bala Ho", "Mr Abel Ho")]) for x in page]
    assert [t for t, _, _ in texts if t.endswith(" Ho")] == ["Mr Abel Ho", "mr bala Ho", "Ms Cara Ho"], texts

@t
def the_school_s_name_is_the_app_s():
    filled(FLEX, EARLY)
    pub = world()
    pub["meta"], pub["model"]["school"]["name"] = {}, "Not This One"
    seen, real = [], PDF.report
    def spy(school, *a): seen.append(school); return real(school, *a)
    PDF.report, os.environ["SCHOOL_NAME"] = spy, "Fallback School"
    try:
        with published(pub): made(post(team, "report.pdf", names=[FLEX]))
        made(post(team, "report.pdf", names=[FLEX]))
    finally: PDF.report = real; del os.environ["SCHOOL_NAME"]
    assert seen == ["Fallback School", "Sample School"], seen

@t
def every_change_asks_what_there_is_to_tell_and_nothing_else_does():
    seen, real = [], tell.soon
    def soon():
        assert not S._LOCK.locked()                              # a sweep that runs at once reads the record
        seen.append(len(history()))
        if boom: raise RuntimeError(f"{FLEX} made up")
    def told(r):
        """whether the call, which was answered, asked once, after its History line"""
        ok(r); got, seen[:] = seen[:], []
        assert got in ([], [len(history())]), got
        return bool(got)
    stamp, boom = (lambda: entry()["sent"]["at"]), False
    tell.soon = soon
    try:
        assert told(post(team, "ask", names=[FLEX])) and not told(post(team, "ask", names=[FLEX])), "asked already: nothing was saved"
        assert told(post(flex, "send", hours=EARLY))
        assert not told(flex.get(BASE)) and not told(post(team, "look", name=FLEX))
        assert flex.post(f"{BASE}/form.csv", json=dict(term=T4["id"], hours=EARLY)).status_code == 200 and seen == []
        assert not told(upload(flex, IC.form(EARLY).encode("utf-8")))
        assert post(team, "report.pdf", names=[FLEX]).status_code == 200 and seen == []
        no(post(team, "confirm", name=FLEX, sent_at="x"), 400); assert seen == [], "refused"
        assert told(post(team, "send-back", name=FLEX, sent_at=stamp(), note="Check Tuesday"))
        assert told(fill(FLEX, EARLY)) and told(post(team, "confirm", name=FLEX, sent_at=stamp()))
        assert told(post(flex, "ask-change", note="Fridays off")) and told(post(team, "keep", name=FLEX)) and told(post(team, "open", name=FLEX))
        boom = True
        with logged() as lines: assert told(post(team, "remove", name=FLEX, sent_at=None)) and entry() is None, "asking never fails the save"
        assert len(lines) == 1 and "RuntimeError" in lines[0] and FLEX not in lines[0], lines
    finally: tell.soon = real

@t
def confirmed_hours_bring_the_exam_relief_up_to_date():
    """Eve invigilates over her Art of Tue 13 Oct, 12:00 to 12:30, which Flex takes with her: nobody is asked for while Flex is there"""
    soon, asked = FI.soon, []
    def backups(): return [(r["teacher"], [(x["subject"], x["needed"]) for x in r["lessons"]]) for r in AB.all_records() if r.get("exams") and not r["cancelled"]]
    def run(**kw):
        assert not S._LOCK.locked() and not AB._LOCK.locked()
        asked.append(backups())
    def exam():
        e = SC.new("exam", "Sec 4 Prelim", ["Sec 4"], "2026-10-13", "2026-10-13", HEAD, pub=PUB)
        e["made"] = dict(seats=[], unseated=[], published_at=None, duties=[dict(date="2026-10-13", start=720, end=750, room="R9", names=[EVE])])
        e.update(status="approved", approved=EA.public(e))
        return SC.save(e, PUB, CAL, "x", check=False)
    FI.soon = run
    PUB["model"]["classes"] = [dict(name=n, level=f"Sec {n[0]}") for n in ("1A", "1B", "2A", "3B", "5A", "5B")]      # what an exam reads
    try:
        exam(); RL.sync_all(PUB, CAL, MONDAY)
        assert backups() == [], "Flex is there"
        ask(); ok(post(flex, "send", hours=EARLY)); assert backups() == [] and asked == [], "only confirmed hours count"
        ok(post(team, "confirm", name=FLEX, sent_at=stamp()))
        assert backups() == [(EVE, [("Art", True)])] and asked == [backups()], "asked for before the picks run"
        no(post(team, "confirm", name=FLEX, sent_at="x"), 400); assert len(asked) == 1, "refused: nothing follows"
        ok(post(team, "remove", name=FLEX, sent_at=None))
        assert backups() == [(EVE, [("Art", True)])] and len(asked) == 2, "what is asked for stays; the picks run, since Flex is free again"
        real, RL.sync_all = RL.sync_all, lambda *a, **k: 1 / 0
        try:
            with logged() as lines: confirm(EARLY)
        finally: RL.sync_all = real
        assert in_force() == EARLY and lines == ["relief: exams sync failed"], lines
        assert len(asked) == 3, "and the picks still run"
    finally:
        FI.soon = soon; del PUB["model"]["classes"]
        for s in SC.all_saved(): SC.delete(s["id"])

print(f"{COUNT} scheduled hours route tests passed")
