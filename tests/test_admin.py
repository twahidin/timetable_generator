"""Plain-assert tests for the admin API (accounts stage 1): .venv/bin/python tests/test_admin.py"""
import contextlib, datetime, glob, io, json, os, pickle, secrets, sys, tempfile, time, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
KEY = secrets.token_hex(16)
CODES = {k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "TYPED_REQUEST_MODEL", "AI_MODEL", "HUB_API_URL", "HUB_API_KEY"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=KEY, AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import app as A, history as H, names_clean, store, student_names as N  # noqa: E402
from accounts import passwords as PW, people as P  # noqa: E402
from relief import people as RP, settings as RS  # noqa: E402
from ttgen.samples import secondary  # noqa: E402

SECRETS = [KEY, *CODES.values()]          # every password, code and one-time password used here: none may reach the history

def secret(n=8):
    assert n >= 8, "a value looked for inside files is 16 hex characters or more, so none turns up by chance"
    s = secrets.token_hex(n); SECRETS.append(s); return s

AGAIN = {"error": "Please sign in again."}
FIRST = {"error": "Choose a new password first."}
NO_ACCOUNTS = "Accounts need SECRET_KEY in Railway variables."
PICK_GROUP = "Pick a role."
ONLY_COMMITTEE = "Only the timetable committee can be admins."
EXAMS_DATE = "Give the last day of the exam committee access."
EVENTS_DATE = "Give the last day of the events committee access."
BAD_USERNAME = "A username is 3 to 40 letters, digits, dots, dashes or underscores."
TAKEN = "That username is taken."
NO_USERNAME = "Give them a username first."
NO_ONE = "Tick at least one person."
def last_admin(n): return f"{n} is the last admin: make another admin first."
def not_dept(d): return f"{d} is not one of the school's departments."
def not_staff(n): return f"{n} is not on the published timetable or the staff list."
ONLY_ADMIN = "Only an admin can open this page."
RECOVERY_ON = "A recovery code is set in Railway variables: remove it once you are back in."
RECOVERY_SHORT = "ADMIN_RECOVERY_CODE is too short (use at least 16 letters or digits); recovery is off."

TODAY = datetime.date.today()
RAVI_UNTIL = (TODAY + datetime.timedelta(days=40)).isoformat()
UNTIL = (TODAY + datetime.timedelta(days=358)).isoformat()
YESTERDAY = (TODAY - datetime.timedelta(days=1)).isoformat()

def day(iso):
    d = datetime.date.fromisoformat(iso); return f"{d.day} {d.strftime('%b %Y')}"

# made-up people (the mockup's): teachers on the published timetable, and staff added by name
ALICIA, LEE, DANIEL, SITI, RAVI, NUR, WEI = "Alicia Tan", "Lee Kok Hwa", "Daniel Wong", "Siti Rahmah", "Ravi Kumar", "Nur Aisyah", "Tan Wei Jie"
GRACE, FARID, JOSEPH, MARCUS, PRIYA = "Grace Ong", "Farid Ismail", "Joseph Lim", "Marcus Goh", "Priya Nair"
FOUR = [RAVI, NUR, WEI, GRACE]
TEACHERS = [dict(name=ALICIA, dept="MA"), dict(name=DANIEL, dept="SC", role="HOD"), dict(name=SITI, dept="MA", role=" sh "),
            dict(name=RAVI, dept="HU"), dict(name=NUR, dept="HU"), dict(name=WEI, dept="HU"), dict(name=GRACE, dept="HU"),
            dict(name=FARID, dept="HU"), dict(name=JOSEPH, dept="EL", role="Hod"), dict(name=MARCUS, dept="EL")]
PWS = {ALICIA: secret(), LEE: secret(), JOSEPH: secret()}
USERS = {ALICIA: "alicia.tan", LEE: "lee.kokhwa", JOSEPH: "joseph.lim"}
NOBODY_EXTRAS = dict(relief=False, exams=None, admin=False)
RECORDS = {ALICIA: dict(group="committee", username=USERS[ALICIA], pw=PW.hash_pw(PWS[ALICIA]), extras=dict(NOBODY_EXTRAS, admin=True)),
           LEE: dict(group="leader", added=True, username=USERS[LEE], pw=PW.hash_pw(PWS[LEE])),
           SITI: dict(group="sh", depts=[]),
           RAVI: dict(extras=dict(NOBODY_EXTRAS, exams=RAVI_UNTIL, events=None)),
           JOSEPH: dict(group="committee", username=USERS[JOSEPH], pw=PW.hash_pw(PWS[JOSEPH])),
           PRIYA: dict(group="executive", added=True, extras=dict(NOBODY_EXTRAS, relief=True))}

def publish(teachers=TEACHERS):
    """what store.published() reads: a fake school with the teachers, one class and one student"""
    pub = RP.fake_pub(teachers)
    pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
    pub["model"].update(classes=[dict(name="1A", level="Sec 1")], class_ix={}, teacher_ix={}, room_ix={}, students=[dict(id="S001", name="Sam Student", cls="1A")])
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
    store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"])
    store._cache.update(stamp=None, value=None)

publish()
P.update(lambda d: [d["people"].setdefault(n, {}).update(r) for n, r in RECORDS.items()])
SETUP = secondary()                                                         # the setup being edited: its school's departments and step 4
SETUP["teachers"] += [dict(name=x["name"], short=x["name"].split()[0], dept=x["dept"], role=" sh " if x["name"] == MARCUS else x.get("role"))
                      for x in TEACHERS] + [dict(name="Mr New Head", short="New", dept="SC", role="HOD")]   # not published: on no staff list
store.replace_setup(SETUP, "Saved")
DEPTS = store.setup_record()["spec"]["school"]["departments"]
assert {"SC", "HU", "MA", "EL"} <= set(DEPTS) and "XX" not in DEPTS
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(team=[FARID]))                               # relief's own team list: moved at the admin page's first read

def pw_in(user, pw, c=None):
    c = c or A.app.test_client(); return c, c.post("/login/password", data=dict(username=user, password=pw))

def signed_in(name):
    """a fresh password sign-in of one of the accounts above"""
    c, r = pw_in(USERS[name], PWS[name]); assert r.status_code == 302 and r.headers["Location"].endswith("/home"), (name, r.status_code)
    return c

def admin(): return signed_in(ALICIA)

def as_person(name, via="code"):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s.update(who=name, via=via, n=P.record(P.load(), name)["n"])
        if via == "password": s["exp"] = time.time() + 3600
    return c

def shared(role):
    c = A.app.test_client()
    with c.session_transaction() as s: s["role"] = role
    return c

def kept(c):
    with c.session_transaction() as s: return dict(s)

def rec(name): return P.record(P.load(), name)

def raw():
    with open(P.PATH, encoding="utf-8") as f: return f.read()

def accounts(): return H.read(kinds=["account"], limit=10 ** 6)

def post(c, url, **body):
    r = c.post(url, json=body); return r.status_code, r.get_json()

def went(r, where): return r.status_code == 302 and urllib.parse.urlsplit(r.headers["Location"]).path == where

def history_text():
    out = ""
    for p in glob.glob(os.path.join(H.DIR, "*.jsonl")):
        with open(p, encoding="utf-8") as f: out += f.read()
    return out

COUNT = 0
def t(f):
    global COUNT
    A.limiter.fails.clear(); A.lockout.fails.clear()
    f(); COUNT += 1
    return f

ROUTES = (("GET", "/api/admin/people"), ("POST", "/api/admin/person"), ("POST", "/api/admin/bulk"), ("POST", "/api/admin/reset"),
          ("GET", "/api/admin/ways"), ("POST", "/api/admin/shared-off"), ("GET", "/api/admin/students"), ("POST", "/api/admin/remove"),
          ("GET", "/api/admin/student-names"), ("POST", "/api/admin/student-names/read"))

@t
def the_people_list():
    c = admin()
    assert P.load()["migrated"] is False                                    # nothing has read the admin page yet
    r = c.get("/api/admin/people"); j = r.get_json()
    assert r.status_code == 200 and list(j) == ["people", "departments", "groups", "committees", "categories", "hints", "moved", "me"], (r.status_code, j)
    assert j["me"] == ALICIA and j["departments"] == DEPTS
    assert j["groups"] == [["leader", "School leader"], ["hod", "HOD"], ["sh", "SH"], ["teacher", "Teacher"], ["executive", "Executive"]], j["groups"]
    assert j["hints"] == dict(heads_on_step4=[DANIEL, JOSEPH, MARCUS], no_google=[], heads_no_dept=[SITI]), j["hints"]   # Joseph (Hod): committee, role Teacher; Siti SH already
    real = store.setup_record                                                # no setup saved: the published step 4 (Marcus is no SH there)
    store.setup_record = lambda: dict(spec=None, saved_at=None, ts=0, v=0)
    try: assert c.get("/api/admin/people").get_json()["hints"]["heads_on_step4"] == [DANIEL, JOSEPH]
    finally: store.setup_record = real
    assert f"{FARID}: Relief team (from relief's Team list)" in j["moved"], j["moved"]                  # relief's team list moved first
    by = {p["name"]: p for p in j["people"]}
    assert set(by) == {x["name"] for x in TEACHERS} | {LEE, PRIYA}, sorted(by)
    assert by[FARID]["extras"]["relief"] is True and by[LEE]["staff_only"] is True and by[LEE]["group"] == "leader"
    assert by[ALICIA]["has_password"] is True and by[ALICIA]["username"] == USERS[ALICIA] and by[NUR]["has_password"] is False
    assert by[RAVI]["extras"]["exams"] == RAVI_UNTIL and by[DANIEL]["group"] == "teacher" and by[PRIYA]["note"] == ""
    assert by[SITI]["group"] == "sh" and by[SITI]["depts"] == [], "a head with no department ticked is shown with none (step 4 has MA)"
    assert by[DANIEL]["depts"] == ["SC"], "anyone else: step 4's departments"
    assert all("pw" not in p and "n" not in p for p in j["people"])
    assert by[ALICIA]["strong"] is True and by[ALICIA]["gives"][-1] == {"text": "People and access: this page.", "strong": True}, by[ALICIA]["gives"]
    assert by[RAVI]["strong"] is False and all(isinstance(g["text"], str) and isinstance(g["strong"], bool) for p in j["people"] for g in p["gives"])
    P.update(lambda d: d.update(moved=[]))                                   # nothing moved: [] and None alike
    assert c.get("/api/admin/people").get_json()["moved"] == []
    P.update(lambda d: d.update(moved=None))
    assert c.get("/api/admin/people").get_json()["moved"] == []
    r = c.get("/admin"); assert r.status_code in (200, 404) and not went(r, "/login"), r.status_code   # the page itself: Task 9's file
    r.close()

@t
def the_admin_routes_are_for_admins_only():
    clients = (A.app.test_client(), shared("committee"), shared("head"), shared("teacher"), signed_in(LEE), signed_in(JOSEPH), as_person(ALICIA, "code"))
    before, n = raw(), len(accounts())
    for who in clients:
        for method, url in ROUTES:
            r = who.open(url, method=method, json=dict(name=LEE, group="hod", extras=dict(timetable=True, admin=True), names=[LEE], action="give", extra="admin",
                                                        preview=False, code="teacher", off=True))
            assert r.status_code == 401 and r.get_json() == AGAIN, (method, url, r.status_code, r.get_json())
        r = who.get("/admin")
        if who in clients[1::4]:                                             # the shared committee code and a committee member: told, not sent away
            assert r.status_code == 403 and ONLY_ADMIN in r.get_data(as_text=True), r.status_code
        else: assert went(r, "/login"), r.status_code
    assert raw() == before and len(accounts()) == n, "a refused call changes nothing"
    assert rec(LEE)["extras"]["admin"] is False and rec(LEE)["group"] == "leader"

@t
def one_person_each_check_has_its_sentence():
    c = admin(); before, n = raw(), len(accounts())
    long = "A" * 101
    for body, want in ((dict(name=NUR, group="boss"), PICK_GROUP), (dict(name=NUR, group=None), PICK_GROUP),
                       (dict(name=NUR, extras=dict(admin=True)), ONLY_COMMITTEE), (dict(name=LEE, extras=dict(admin=True)), ONLY_COMMITTEE),
                       (dict(name=ALICIA, extras=dict(timetable=False)), last_admin(ALICIA)), (dict(name=ALICIA, off=True), last_admin(ALICIA)),
                       (dict(name=ALICIA, extras=dict(admin=False)), last_admin(ALICIA)),
                       (dict(name=ALICIA, username=None), last_admin(ALICIA)), (dict(name=ALICIA, username=""), last_admin(ALICIA)),
                       (dict(name=NUR, extras=dict(exams="")), EXAMS_DATE), (dict(name=NUR, extras=dict(exams=YESTERDAY)), EXAMS_DATE),
                       (dict(name=NUR, extras=dict(exams="2027-13-01")), EXAMS_DATE), (dict(name=NUR, extras=dict(exams=True)), EXAMS_DATE),
                       (dict(name=NUR, extras=dict(exams="20271114")), EXAMS_DATE),
                       (dict(name=NUR, extras=dict(events="")), EVENTS_DATE), (dict(name=NUR, extras=dict(events=YESTERDAY)), EVENTS_DATE),
                       (dict(name=NUR, extras=dict(events=True)), EVENTS_DATE), (dict(name=NUR, extras=dict(events="20271114")), EVENTS_DATE),
                       (dict(name=NUR, username="ab"), BAD_USERNAME), (dict(name=NUR, username="nur aisyah"), BAD_USERNAME),
                       (dict(name=NUR, username="x" * 41), BAD_USERNAME), (dict(name=NUR, username="LEE.KOKHWA"), TAKEN),
                       (dict(name=SITI, depts=["MA", "XX"]), not_dept("XX")),
                       (dict(name="", added=True), "A staff member needs a name."), (dict(name="   ", added=True), "A staff member needs a name."),
                       (dict(name="=SUM(A1)", added=True), "A name cannot start with =."), (dict(name="@Mr X", added=True), "A name cannot start with @."),
                       (dict(name=long, added=True), "Keep a name under 100 characters."),
                       (dict(name=NUR, added=True), f"{NUR} is already a teacher on the timetable."), (dict(name=LEE, added=True), f"{LEE} is already on the staff list."),
                       (dict(name="Mr Not Here"), not_staff("Mr Not Here")), (dict(name=PRIYA, note="x" * 201), "Keep a note under 200 characters.")):
        code, j = post(c, "/api/admin/person", **body)
        assert code == 400 and j == {"error": want}, (body, code, j)
    for bad in ([], "x", dict(name=3), dict(name=NUR, extras="x"), dict(name=NUR, off="yes"), dict(name=NUR, depts="SC"), dict(name=NUR, extras=dict(relief=1)), dict(name=NUR, extras=dict(options=1)), dict(name=NUR, extras=dict(options=None))):
        r = c.post("/api/admin/person", json=bad); assert r.status_code == 400 and "error" in r.get_json(), (bad, r.status_code)
    assert raw() == before and len(accounts()) == n, "a refused change changes nothing"

@t
def one_person_changes_each_write_one_entry_and_sign_them_out_when_they_lessen():
    c = admin()
    def change(**body):
        n = len(accounts()); code, j = post(c, "/api/admin/person", **body); assert code == 200, (body, code, j)
        got = accounts(); assert len(got) == n + 1, (body, len(got) - n)
        e = got[0]; assert (e["kind"], e["who"], e["via"], e["people"], e["where"]) == ("account", ALICIA, "password", [body["name"].strip()], "Admin"), e
        return j, e
    dan = as_person(DANIEL)
    j, e = change(name=DANIEL, group="hod")                                  # a new head changes the map for their step-4 departments
    assert (j["name"], j["group"], j["depts"]) == (DANIEL, "hod", ["SC"]) and rec(DANIEL)["depts"] == ["SC"], j
    assert e["what"] == "group" and e["changes"] == [dict(name=DANIEL, field="group", was="teacher", now="hod"), dict(name=DANIEL, field="depts", was=[], now=["SC"])], e
    assert went(dan.get("/timetable"), "/login") and "who" not in kept(dan), "a group change signs them out everywhere"
    j, e = change(name=DANIEL, depts=[" SC", "MA", "SC"])
    assert j["depts"] == ["SC", "MA"] and e["what"] == "depts" and e["changes"] == [dict(name=DANIEL, field="depts", was=["SC"], now=["SC", "MA"])], e
    assert c.get("/api/admin/people").get_json()["hints"]["heads_on_step4"] == [JOSEPH, MARCUS]
    n0 = rec(RAVI)["n"]
    j, e = change(name=RAVI, extras=dict(relief=True))
    assert j["extras"] == dict(timetable=False, relief=True, exams=RAVI_UNTIL, events=None, admin=False, options=False) and e["what"] == "extras" and rec(RAVI)["n"] == n0 + 1
    assert e["changes"] == [dict(name=RAVI, field="relief", was=False, now=True)], e
    j, e = change(name=RAVI, extras=dict(exams=None))
    assert j["extras"]["exams"] is None and e["changes"] == [dict(name=RAVI, field="exams", was=RAVI_UNTIL, now=None)] and e["text"] == f"{RAVI}: Exam committee taken away"
    n0 = rec(NUR)["n"]
    j, e = change(name=NUR, username="Nur.Aisyah")                           # a first username: compared and kept in lower case
    assert j["username"] == "nur.aisyah" and rec(NUR)["n"] == n0, "a username given where none was signs no one out"
    assert e["what"] == "username" and e["changes"] == [dict(name=NUR, field="username", was=None, now="nur.aisyah")]
    j, e = change(name=NUR, username="nur.a"); assert rec(NUR)["n"] == n0 + 1, "a username changed signs them out"
    P.update(lambda d: d["people"][NUR].update(pw=PW.hash_pw(secret())))
    j, e = change(name=NUR, username=None)
    r = rec(NUR); assert r["username"] is None and r["pw"] is None and r["n"] == n0 + 2 and j["has_password"] is False, r
    assert e["changes"] == [dict(name=NUR, field="username", was="nur.a", now=None)], e
    n0 = rec(GRACE)["n"]
    j, e = change(name=GRACE, note="  Part-time  ")
    assert j["note"] == "Part-time" and e["what"] == "note" and rec(GRACE)["n"] == n0
    m = as_person(MARCUS)
    j, e = change(name=MARCUS, off=True)
    assert j["off"] is True and e["what"] == "off" and went(m.get("/timetable"), "/login")
    j, e = change(name=MARCUS, off=False); assert j["off"] is False and e["what"] == "on"
    j, e = change(name="  Ms Mei Ling Ho ", added=True, note="Front office")
    assert (j["name"], j["staff_only"], j["group"], j["note"]) == ("Ms Mei Ling Ho", True, "executive", "Front office"), j
    assert e["what"] == "add" and e["people"] == ["Ms Mei Ling Ho"] and rec("Ms Mei Ling Ho")["added"] is True
    n = len(accounts()); code, j = post(c, "/api/admin/person", name=GRACE, note="Part-time", group="teacher")
    assert code == 200 and len(accounts()) == n, "no change: no entry"
    # an admin's own change keeps this session and ends their others
    other = admin()
    j, e = change(name=ALICIA, extras=dict(relief=True))
    assert c.get("/api/admin/ways").status_code == 200 and went(other.get("/home"), "/login")
    # Admin for a committee member; leaving the committee ends it, while another admin is left
    j, e = change(name=JOSEPH, extras=dict(admin=True)); assert j["extras"]["admin"] is True and P.admins(P.load()) == [ALICIA, JOSEPH]
    j, e = change(name=JOSEPH, extras=dict(timetable=False))
    assert (j["group"], j["extras"]["timetable"], j["extras"]["admin"]) == ("teacher", False, False) and P.admins(P.load()) == [ALICIA], j
    assert e["what"] == "extras" and e["text"] == f"{JOSEPH}: Timetable committee taken away; Admin taken away", e
    assert e["changes"] == [dict(name=JOSEPH, field="timetable", was=True, now=False), dict(name=JOSEPH, field="admin", was=True, now=False)], e
    code, j = post(c, "/api/admin/person", name=JOSEPH, group="hod", extras=dict(admin=True)); assert (code, j) == (400, {"error": ONLY_COMMITTEE})
    j, e = change(name=JOSEPH, extras=dict(timetable=True)); assert j["group"] == "teacher" and j["extras"]["admin"] is False, j
    j, e = change(name=ALICIA, group="leader")                                # a role change no longer touches Admin or the tick
    assert e["changes"] == [dict(name=ALICIA, field="group", was="teacher", now="leader")] and e["text"] == f"{ALICIA}: role Teacher → School leader", e
    assert (j["extras"]["timetable"], j["extras"]["admin"]) == (True, True) and P.admins(P.load()) == [ALICIA], j
    change(name=ALICIA, group="teacher")
    # an Admin who cannot sign in (no username, or no password) keeps no one in: the last admin who can is still the last
    for siti in (dict(username=None, pw=None), dict(username="siti.rahmah", pw=None)):
        P.update(lambda d: d["people"][SITI].update(group="sh", extras=dict(NOBODY_EXTRAS, timetable=True, admin=True), **siti))
        assert P.admins(P.load()) == [ALICIA, SITI] and P.usable_admins(P.load()) == [ALICIA]
        before, n = raw(), len(accounts())
        for url, body in (("/api/admin/person", dict(name=ALICIA, extras=dict(admin=False))), ("/api/admin/person", dict(name=ALICIA, off=True)),
                          ("/api/admin/person", dict(name=ALICIA, username=None)), ("/api/admin/person", dict(name=ALICIA, extras=dict(timetable=False))),
                          ("/api/admin/bulk", dict(names=[ALICIA], action="take", extra="admin", preview=False)),
                          ("/api/admin/bulk", dict(names=[MARCUS, ALICIA], action="off", preview=True))):
            assert post(c, url, **body) == (400, {"error": last_admin(ALICIA)}), (url, body, post(c, url, **body))
        assert raw() == before and len(accounts()) == n, "refused: nothing changed"
    P.update(lambda d: d["people"][SITI].update(group="sh", username=None, pw=None, extras=dict(NOBODY_EXTRAS)))
    # another admin signs her out at the same moment as her own change: the sign-out holds (her number is read in the update)
    c2, real = admin(), P.update
    def racing(fn):
        P.update = real
        real(lambda d: d["people"][ALICIA].update(n=P.record(d, ALICIA)["n"] + 1))
        return real(fn)
    P.update = racing
    try: code, j = post(c2, "/api/admin/person", name=ALICIA, extras=dict(relief=False))
    finally: P.update = real
    assert code == 200 and j["extras"]["relief"] is False and went(c2.get("/home"), "/login") and "who" not in kept(c2)

@t
def the_timetable_options_tick():
    c = admin()
    n = len(accounts()); n0 = rec(WEI)["n"]
    assert rec(WEI)["extras"]["options"] is False, "an old record reads as False"
    for bad in (1, "yes", None):
        code, j = post(c, "/api/admin/person", name=WEI, extras=dict(options=bad)); assert (code, j) == (400, {"error": A.UNREAD_CHANGE}), (bad, code, j)
    assert len(accounts()) == n
    code, j = post(c, "/api/admin/person", name=WEI, extras=dict(options=True)); assert code == 200 and j["extras"]["options"] is True, (code, j)
    got = accounts(); assert len(got) == n + 1 and got[0]["what"] == "extras" and got[0]["changes"] == [dict(name=WEI, field="options", was=False, now=True)], got[0]
    assert "Timetable options given" in got[0]["text"], got[0]["text"]
    assert rec(WEI)["extras"]["options"] is True and rec(WEI)["n"] == n0 + 1
    by = {p["name"]: p for p in c.get("/api/admin/people").get_json()["people"]}
    assert by[WEI]["extras"]["options"] is True and by[WEI]["extras"]["timetable"] is False
    assert any(g["text"].startswith("Timetable options:") for g in by[WEI]["gives"])
    code, j = post(c, "/api/admin/person", name=WEI, extras=dict(timetable=True)); assert code == 200 and j["extras"]["options"] is True
    code, j = post(c, "/api/admin/person", name=WEI, extras=dict(timetable=False)); assert code == 200 and j["extras"]["options"] is True, "unticking the committee leaves the tick"
    code, j = post(c, "/api/admin/person", name=WEI, extras=dict(options=False)); assert code == 200 and j["extras"]["options"] is False
    assert "Timetable options taken away" in accounts()[0]["text"], accounts()[0]["text"]

@t
def events_committee_is_its_own_tick():
    c = admin()
    def change(**body):
        n = len(accounts()); code, j = post(c, "/api/admin/person", **body); assert code == 200, (body, code, j)
        got = accounts(); assert len(got) == n + 1, (body, len(got) - n)
        return j, got[0]
    n0 = rec(NUR)["n"]
    j, e = change(name=NUR, extras=dict(events=UNTIL))
    assert j["extras"]["events"] == UNTIL and j["extras"]["exams"] is None and rec(NUR)["n"] == n0 + 1, "an events give signs them out"
    assert e["changes"] == [dict(name=NUR, field="events", was=None, now=UNTIL)] and e["split"] is True and e["what"] == "extras"
    assert e["text"] == f"{NUR}: Events committee until {day(UNTIL)}"
    before, n = raw(), len(accounts())
    for bad in ("", YESTERDAY, True, "20271114"):
        code, j = post(c, "/api/admin/person", name=NUR, extras=dict(events=bad))
        assert code == 400 and j == {"error": EVENTS_DATE}, (bad, code, j)
    assert raw() == before and len(accounts()) == n
    j, e = change(name=NUR, extras=dict(exams=UNTIL))
    assert j["extras"]["exams"] == UNTIL and j["extras"]["events"] == UNTIL and e["text"] == f"{NUR}: Exam committee until {day(UNTIL)}"
    j, e = change(name=NUR, extras=dict(exams=None))
    assert e["text"] == f"{NUR}: Exam committee taken away" and rec(NUR)["extras"]["events"] == UNTIL
    n1 = rec(NUR)["n"]
    j, e = change(name=NUR, extras=dict(events=None))
    assert e["text"] == f"{NUR}: Events committee taken away" and e["changes"] == [dict(name=NUR, field="events", was=UNTIL, now=None)]
    assert rec(NUR)["n"] == n1 + 1, "an events take signs them out"

@t
def unticking_exam_on_an_old_record_keeps_events():
    P.update(lambda d: d["people"].__setitem__(WEI, {"extras": {"exams": RAVI_UNTIL}}))     # a record from before the split: one date, no events key
    c = admin()
    code, j = post(c, "/api/admin/person", name=WEI, extras=dict(exams=None)); assert code == 200, j
    assert j["extras"]["exams"] is None and j["extras"]["events"] == RAVI_UNTIL
    assert P.load()["people"][WEI]["extras"]["events"] == RAVI_UNTIL          # written in the new shape
    P.update(lambda d: d["people"][WEI]["extras"].update(exams=None, events=None))

@t
def the_bulk_tick_gives_and_takes_the_events_committee():
    c = admin()
    P.update(lambda d: [d["people"].setdefault(n, {}).setdefault("extras", {}).update(exams=None, events=RAVI_UNTIL if n == RAVI else None) for n in FOUR])
    want = [f"{RAVI}, {NUR}, {WEI} and {GRACE} join the Events committee until {day(UNTIL)}.", f"{RAVI} is on it already: their end date moves to {day(UNTIL)}."]
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="events", until=UNTIL, preview=True)
    assert code == 200 and j["lines"] == want and j["applied"] is False, (code, j)
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="events", until=UNTIL, preview=False)
    assert code == 200 and j["applied"] is True and all(rec(x)["extras"]["events"] == UNTIL and rec(x)["extras"]["exams"] is None for x in FOUR), j
    e = accounts()[0]
    assert e["text"] == f"Gave Events committee until {day(UNTIL)} to {RAVI}, {NUR}, {WEI}, {GRACE}" and e["split"] is True, e
    assert e["changes"] == [dict(name=x, field="events", was=RAVI_UNTIL if x == RAVI else None, now=UNTIL) for x in FOUR], e["changes"]
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="events", until=UNTIL, preview=True)
    assert j["lines"] == [f"{x} is on it already, until {day(UNTIL)}: nothing changes for them." for x in FOUR], j
    code, j = post(c, "/api/admin/bulk", names=[NUR, WEI], action="take", extra="events", preview=True)
    assert j["lines"] == [f"{NUR} and {WEI} leave the Events committee."], j
    code, j = post(c, "/api/admin/bulk", names=[NUR, WEI], action="take", extra="exams", preview=True)
    assert j["lines"] == [f"{NUR} is not on the exam committee.", f"{WEI} is not on the exam committee."], j
    code, j = post(c, "/api/admin/bulk", names=[NUR, WEI], action="take", extra="events", preview=False)
    assert code == 200 and all(rec(x)["extras"]["events"] is None for x in (NUR, WEI)) and rec(RAVI)["extras"]["events"] == UNTIL
    P.update(lambda d: [d["people"][n]["extras"].update(exams=RAVI_UNTIL if n == RAVI else None, events=None) for n in FOUR])    # as the tests after expect
    P.update(lambda d: d["people"][WEI]["extras"].update(exams=RAVI_UNTIL))
    code, j = post(c, "/api/admin/bulk", names=[RAVI], action="take", extra="exams", preview=True)
    assert j["lines"] == [f"{RAVI} leaves the exam committee."], j
    code, j = post(c, "/api/admin/bulk", names=[RAVI, WEI, NUR], action="take", extra="exams", preview=True)
    assert j["lines"] == [f"{RAVI} and {WEI} leave the exam committee.", f"{NUR} is not on the exam committee."], j
    P.update(lambda d: d["people"][WEI]["extras"].update(exams=None))

@t
def ticking_four_previews_then_applies_all_in_one_entry():
    c = admin()
    P.update(lambda d: [d["people"].setdefault(n, {}).setdefault("extras", {}).update(exams=RAVI_UNTIL if n == RAVI else None) for n in FOUR])
    before, n, ns = raw(), len(accounts()), {x: rec(x)["n"] for x in FOUR}
    want = [f"{RAVI}, {NUR}, {WEI} and {GRACE} join the exam committee until {day(UNTIL)}.",
            f"{RAVI} is on it already: their end date moves to {day(UNTIL)}."]
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="exams", until=UNTIL, preview=True)
    assert code == 200 and j["lines"] == want and j["applied"] is False, (code, j)
    assert raw() == before and len(accounts()) == n, "a preview changes nothing"
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="exams", until=UNTIL, preview=False)
    assert code == 200 and j["lines"] == want and j["applied"] is True, (code, j)
    assert all(rec(x)["extras"]["exams"] == UNTIL and rec(x)["n"] == ns[x] + 1 for x in FOUR)
    got = accounts(); assert len(got) == n + 1, "one entry for the lot"
    e = got[0]
    assert (e["what"], e["people"], e["who"], e["text"]) == ("extras", FOUR, ALICIA, f"Gave Exam committee until {day(UNTIL)} to {RAVI}, {NUR}, {WEI}, {GRACE}"), e
    assert e["changes"] == [dict(name=x, field="exams", was=RAVI_UNTIL if x == RAVI else None, now=UNTIL) for x in FOUR], e["changes"]
    code, j = post(c, "/api/admin/bulk", names=FOUR, action="give", extra="exams", until=UNTIL, preview=False)
    assert j == dict(lines=[f"{x} is on it already, until {day(UNTIL)}: nothing changes for them." for x in FOUR], applied=False) and len(accounts()) == n + 1, j
    code, j = post(c, "/api/admin/bulk", names=[NUR, WEI], action="take", extra="relief", preview=True)
    assert j["lines"] == [f"{NUR} is not on the relief team.", f"{WEI} is not on the relief team."], j
    code, j = post(c, "/api/admin/bulk", names=[WEI], action="group", group="hod", preview=True)
    assert j["lines"] == [f"The role of {WEI} becomes HOD.", f"{WEI} changes the map for HU (from step 4)."], j
    code, j = post(c, "/api/admin/bulk", names=[NUR, WEI], action="give", extra="relief", preview=True)
    assert j["lines"] == [f"{NUR} and {WEI} join the relief team."], j

@t
def ticking_several_sets_their_reporting_officer():
    c = admin(); P.update(lambda d: [d["people"].setdefault(n, {}).update(ro=GRACE if n == WEI else None) for n in (RAVI, NUR, WEI, DANIEL)])
    them = [RAVI, NUR, WEI, DANIEL]; before, n, ns = raw(), len(accounts()), {x: rec(x)["n"] for x in them}
    want = [f"{DANIEL} becomes the reporting officer of {RAVI}, {NUR} and {WEI}.", f"This replaces {GRACE} for {WEI}.", f"{DANIEL} cannot be their own reporting officer: nothing changes for them."]
    body = dict(names=them, action="ro", ro=DANIEL)
    try:
        assert post(c, "/api/admin/bulk", preview=True, **body) == (200, dict(lines=want, applied=False)) and raw() == before and len(accounts()) == n
        assert post(c, "/api/admin/bulk", preview=False, **body) == (200, dict(lines=want, applied=True))
        assert [rec(x)["ro"] for x in them] == [DANIEL, DANIEL, DANIEL, None] and {x: rec(x)["n"] for x in them} == ns, "nobody is signed out by it"
        e = accounts()[0]; assert len(accounts()) == n + 1 and (e["what"], e["people"], e["text"]) == ("ro", them[:3], f"Set the reporting officer of {RAVI}, {NUR}, {WEI} to {DANIEL}"), e
        assert e["changes"] == [dict(name=x, field="ro", was=GRACE if x == WEI else None, now=DANIEL) for x in them[:3]], e["changes"]
        assert post(c, "/api/admin/bulk", names=[NUR, WEI], action="ro", ro=DANIEL, preview=False) == (200, dict(lines=[f"{x} has {DANIEL} already." for x in (NUR, WEI)], applied=False)) and len(accounts()) == n + 1
        P.update(lambda d: d["people"].setdefault(MARCUS, {}).update(off=True)); before = raw()
        for bad in (None, "", "Nobody Here", 7, ["x"], MARCUS): assert post(c, "/api/admin/bulk", names=[NUR], action="ro", ro=bad, preview=False) == (400, {"error": "Choose a reporting officer from the staff list."}), bad
        assert raw() == before
    finally: P.update(lambda d: [d["people"][x].update(ro=None) for x in them] + [d["people"].setdefault(MARCUS, {}).update(off=False)])

@t
def ticking_several_with_the_last_admin_is_refused_whole():
    c = admin()
    assert P.admins(P.load()) == [ALICIA]
    before, n = raw(), len(accounts())
    for body, want in ((dict(names=[MARCUS, ALICIA], action="off"), last_admin(ALICIA)),
                       (dict(names=[NUR, ALICIA], action="take", extra="admin"), last_admin(ALICIA)),   # a role change no longer takes Admin away
                       (dict(names=[JOSEPH, ALICIA], action="take", extra="timetable"), last_admin(ALICIA)),   # leaving the committee takes Admin with it
                       (dict(names=[ALICIA], action="take", extra="admin"), last_admin(ALICIA)),
                       (dict(names=[NUR, JOSEPH], action="give", extra="admin"), ONLY_COMMITTEE),
                       (dict(names=FOUR, action="give", extra="exams"), EXAMS_DATE), (dict(names=FOUR, action="give", extra="exams", until=YESTERDAY), EXAMS_DATE),
                       (dict(names=FOUR, action="give", extra="events"), EVENTS_DATE), (dict(names=FOUR, action="give", extra="events", until=YESTERDAY), EVENTS_DATE),
                       (dict(names=[NUR, "Mr Not Here"], action="off"), not_staff("Mr Not Here")), (dict(names=[], action="off"), NO_ONE),
                       (dict(names=[NUR], action="explode"), "Pick what to do."), (dict(names=[NUR], action="give", extra="boss"), "Pick an extra."),
                       (dict(names=[NUR], action="group", group="boss"), PICK_GROUP)):
        for preview in (True, False):
            code, j = post(c, "/api/admin/bulk", preview=preview, **body)
            assert code == 400 and j == {"error": want}, (body, preview, code, j)
    assert raw() == before and len(accounts()) == n and rec(MARCUS)["off"] is False and rec(NUR)["group"] is None
    m = as_person(MARCUS)
    code, j = post(c, "/api/admin/bulk", names=[MARCUS, PRIYA], action="off", preview=False)
    assert code == 200 and j["lines"] == [f"{MARCUS} and {PRIYA} are switched off and signed out everywhere."] and j["applied"] is True, j
    assert went(m.get("/timetable"), "/login") and accounts()[0]["what"] == "off"
    code, j = post(c, "/api/admin/bulk", names=[MARCUS, PRIYA], action="on", preview=False)
    assert j["lines"] == [f"{MARCUS} and {PRIYA} can sign in again."] and accounts()[0]["what"] == "on" and not rec(PRIYA)["off"], j

@t
def a_reset_gives_a_one_time_password_shown_once():
    c = admin()
    out, err = io.StringIO(), io.StringIO()
    n0 = rec(NUR)["n"]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        r = c.post("/api/admin/reset", json=dict(name=NUR, username="Nur.Aisyah"))
    j = r.get_json(); once = j["once"]; SECRETS.append(once)
    assert r.status_code == 200 and list(j) == ["once"] and "no-store" in r.headers.get("Cache-Control", ""), (r.status_code, j)
    x = rec(NUR); assert x["username"] == "nur.aisyah" and PW.check_pw(x["pw"], once) and x["must_change"] is True and x["n"] == n0 + 1, x
    e = accounts()[0]
    assert (e["what"], e["people"], e["who"]) == ("reset", [NUR], ALICIA) and e["changes"] == [dict(name=NUR, field="username", was=None, now="nur.aisyah")], e
    k, r = pw_in("nur.aisyah", once); assert went(r, "/account/password"), r.status_code
    r = k.get("/api/status"); assert r.status_code == 403 and r.get_json() == FIRST
    for text in (out.getvalue(), err.getvalue(), history_text(), raw(), json.dumps(e)): assert once not in text and once.replace("-", "") not in text
    code, j = post(c, "/api/admin/reset", name=NUR); once2 = j["once"]; SECRETS.append(once2)   # a second reset: the first one-time password stops
    assert code == 200 and once2 != once and went(k.get("/home"), "/login") and accounts()[0]["changes"] == []
    _, r = pw_in("nur.aisyah", once); assert r.status_code == 401
    for body, want in ((dict(name=WEI), NO_USERNAME), (dict(name=WEI, username="Lee.KokHwa"), TAKEN), (dict(name=WEI, username="x"), BAD_USERNAME),
                       (dict(name="Mr Not Here", username="mr.not"), not_staff("Mr Not Here"))):
        n = len(accounts()); code, j = post(c, "/api/admin/reset", **body)
        assert code == 400 and j == {"error": want} and len(accounts()) == n, (body, code, j)
    assert rec(WEI)["pw"] is None

@t
def a_password_session_ends_when_the_record_has_no_password():
    k = signed_in(LEE); assert k.get("/home").status_code == 200
    keep = rec(LEE)["pw"]
    P.update(lambda d: d["people"][LEE].update(pw=None))
    try: assert went(k.get("/timetable"), "/login") and "who" not in kept(k)
    finally: P.update(lambda d: d["people"][LEE].update(pw=keep))

@t
def the_ways_in():
    c = admin()
    j = c.get("/api/admin/ways").get_json()
    assert list(j) == ["secret_key", "personal_codes", "password_accounts", "staff_codes", "teachers_whole", "students", "staff", "staff_chosen", "shared", "recovery_set", "recovery_short", "recovery_warn"], j
    assert j["recovery_short"] is False and j["recovery_warn"] is None
    have = sum(1 for n in P.load()["people"] if rec(n)["username"] and rec(n)["pw"])
    assert (j["secret_key"], j["personal_codes"], j["password_accounts"], j["recovery_set"]) == (True, True, have, False), j
    assert [s["code"] for s in j["shared"]] == list(P.SHARED) and all(s["set"] is True and s["off"] is None for s in j["shared"]), j["shared"]
    week = {s["code"]: s["used_week"] for s in j["shared"]}
    tc = A.app.test_client(); r = tc.post("/login", data=dict(code=CODES["TEACHER_CODE"])); assert went(r, "/timetable")
    j = c.get("/api/admin/ways").get_json(); assert {s["code"]: s["used_week"] for s in j["shared"]} == dict(week, teacher=week["teacher"] + 1)
    code, j = post(c, "/api/admin/shared-off", code="teacher", off=True)
    sh = {s["code"]: s for s in j["shared"]}
    assert code == 200 and isinstance(sh["teacher"]["off"], (int, float)) and sh["student"]["off"] is None, j
    assert went(tc.get("/timetable"), "/login") and "role" not in kept(tc), "an open session with the code ends"
    e = accounts()[0]
    assert (e["what"], e["shared"], e["who"]) == ("shared-off", "teacher", ALICIA), e
    assert e["changes"] == [dict(name="Shared teacher code", field="off", was=None, now=sh["teacher"]["off"])], e
    code, j = post(c, "/api/admin/shared-off", code="teacher", off=True); assert accounts()[0]["id"] == e["id"], "already off: no entry"
    code, j = post(c, "/api/admin/shared-off", code="teacher", off=False)
    assert all(s["off"] is None for s in j["shared"]) and accounts()[0]["what"] == "shared-off" and accounts()[0]["changes"][0]["now"] is None
    for body in (dict(code="boss", off=True), dict(code="teacher"), dict(code="teacher", off="yes")):
        code, j = post(c, "/api/admin/shared-off", **body); assert code == 400 and "error" in j, (body, j)
    assert post(c, "/api/admin/shared-off", code="boss", off=True)[1] == {"error": "Pick a shared code."}
    os.environ["ADMIN_RECOVERY_CODE"] = secret(); SECRETS.append(os.environ["ADMIN_RECOVERY_CODE"])
    try:
        w = c.get("/api/admin/ways").get_json()
        assert (w["recovery_set"], w["recovery_short"], w["recovery_warn"]) == (True, False, RECOVERY_ON), w   # warned until it is removed
        os.environ["ADMIN_RECOVERY_CODE"] = secrets.token_hex(7)              # 14 letters or digits: too short, so off
        w = c.get("/api/admin/ways").get_json()
        assert (w["recovery_set"], w["recovery_short"], w["recovery_warn"]) == (False, True, RECOVERY_SHORT), w
        assert RECOVERY_SHORT in A.setup_problems()
    finally: os.environ.pop("ADMIN_RECOVERY_CODE")
    j = c.get("/api/admin/ways").get_json(); assert (j["recovery_set"], j["recovery_short"], j["recovery_warn"]) == (False, False, None)
    js = "".join(open(os.path.join(ROOT, "static", f), encoding="utf-8").read() for f in ("admin.js", "adminview.js"))   # the rows' words are in adminview.js
    assert "w.recovery_warn ? `<div class=\"hint\">${esc(w.recovery_warn)}</div>`" in js and "Too short: recovery is off" in js
    old = os.environ.pop("SECRET_KEY")                                       # accounts are refused without SECRET_KEY
    try:
        for method, url in ROUTES:
            r = c.open(url, method=method, json={}); assert r.status_code == 403 and r.get_json() == {"error": NO_ACCOUNTS}, (url, r.status_code)
    finally: os.environ["SECRET_KEY"] = old
    for x in CODES.values(): assert x not in history_text()

@t
def the_students_list():
    j = admin().get("/api/admin/students").get_json()
    assert j == [{"id": "S001", "class": "1A"}], j   # IDs only: names come from /api/student-names

@t
def code_slips_for_the_ticked_people():
    seen, real = [], A.relief_codes.slips_pdf
    def fake(school, people, url, out): seen.append([p["name"] for p in people]); out.write(b"%PDF-"); return out
    A.relief_codes.slips_pdf = fake
    try:
        c = admin()
        r = c.get("/api/relief/code-slips.pdf", query_string=dict(names=f"{NUR}, {RAVI},Mr Not Here")); assert r.status_code == 200 and r.data == b"%PDF-"
        assert sorted(seen[-1]) == sorted([NUR, RAVI]), seen[-1]
        assert c.get("/api/relief/code-slips.pdf").status_code == 200 and len(seen[-1]) == len(A.relief_staff(store.published()))
        r = c.get("/api/relief/code-slips.pdf", query_string=dict(names="Mr Not Here")); assert r.status_code == 400 and r.get_json() == {"error": NO_ONE}
    finally: A.relief_codes.slips_pdf = real

@t
def the_first_admin_is_offered_while_no_admin_can_sign_in():
    keep = {k: rec(ALICIA)[k] for k in ("username", "pw")}
    status = lambda: shared("committee").get("/api/status").get_json()["admin_exists"]
    assert P.admins(P.load()) == P.usable_admins(P.load()) == [ALICIA] and status() is True
    assert shared("committee").get("/admin/first").status_code == 404
    P.update(lambda d: d["people"][ALICIA].update(username=None, pw=None))   # the only admin has no username (so no password)
    try:
        assert P.admins(P.load()) == [ALICIA] and P.usable_admins(P.load()) == []
        r = shared("committee").get("/admin/first"); assert r.status_code == 200 and 'name="new"' in r.data.decode(), r.status_code
        assert status() is False
        P.update(lambda d: d["people"][ALICIA].update(username=keep["username"]))   # a username but no password: still no one who can sign in
        assert shared("committee").get("/admin/first").status_code == 200 and status() is False
    finally: P.update(lambda d: d["people"][ALICIA].update(**keep))
    assert shared("committee").get("/admin/first").status_code == 404 and status() is True

@t
def the_first_admin_once_and_only_for_the_committee():
    P.update(lambda d: [r["extras"].update(admin=False) for r in d["people"].values() if isinstance(r.get("extras"), dict)])
    assert P.admins(P.load()) == []
    try:
        for who in (as_person(MARCUS), signed_in(LEE), shared("head"), shared("teacher"), A.app.test_client()):
            assert went(who.get("/admin/first"), "/login") and went(who.post("/admin/first", data={}), "/login")
        com = shared("committee")
        old = os.environ.pop("SECRET_KEY")
        try:
            r = com.get("/admin/first"); assert r.status_code == 403 and NO_ACCOUNTS in r.data.decode() and 'name="new"' not in r.data.decode()
        finally: os.environ["SECRET_KEY"] = old
        r = com.get("/admin/first"); page = r.data.decode()
        assert r.status_code == 200 and all(f'name="{k}"' in page for k in ("name", "username", "new", "again")) and f'value="{DANIEL}"' in page, page[:400]
        assert signed_in(JOSEPH).get("/admin/first").status_code == 200, "a committee member signed in with their password may too"
        good = secret()
        for form, want in ((dict(name="Ms Wendy Ang", username="wendy.ang", new=good, again=secret()), "The two new passwords are not the same."),
                           (dict(name="Ms Wendy Ang", username="wendy.ang", new="short", again="short"), "Use at least 10 characters."),
                           (dict(name="Ms Wendy Ang", username="w", new=good, again=good), BAD_USERNAME),
                           (dict(name="Ms Wendy Ang", username="LEE.KOKHWA", new=good, again=good), TAKEN),
                           (dict(name="=Wendy", username="wendy.ang", new=good, again=good), "A name cannot start with =."),
                           (dict(name="", username="wendy.ang", new=good, again=good), "A staff member needs a name.")):
            r = com.post("/admin/first", data=form); assert r.status_code == 400 and want in r.data.decode(), (form["username"], want, r.status_code)
            assert good not in r.data.decode()
        keep = rec(LEE)["pw"]                                                # someone else's password is never replaced here
        r = com.post("/admin/first", data=dict(name=LEE, username=USERS[LEE], new=good, again=good))
        assert r.status_code == 400 and f"{LEE} has a password already: they make themselves the first admin, signed in with it." in r.data.decode()
        assert rec(LEE)["pw"] == keep and P.admins(P.load()) == []
        n = len(accounts())
        r = com.post("/admin/first", data=dict(name="  Ms Wendy Ang ", username="Wendy.Ang", new=good, again=good))
        assert went(r, "/admin"), (r.status_code, r.data[:300])
        s = kept(com); assert (s["who"], s["via"]) == ("Ms Wendy Ang", "password") and "role" not in s, s
        w = rec("Ms Wendy Ang")
        assert (w["group"], w["extras"]["timetable"], w["extras"]["admin"], w["added"], w["username"], w["must_change"], w["off"]) == (None, True, True, True, "wendy.ang", False, False), w
        assert PW.check_pw(w["pw"], good) and P.admins(P.load()) == ["Ms Wendy Ang"]
        got = accounts(); assert len(got) == n + 1
        e = got[0]; assert (e["what"], e["people"], e["who"], e["as"]) == ("first-admin", ["Ms Wendy Ang"], None, "Shared committee code"), e
        assert not any(c["field"] in ("pw", "password") for c in e["changes"]) and good not in history_text()
        assert com.get("/api/admin/people").get_json()["me"] == "Ms Wendy Ang"
        for who in (shared("committee"), signed_in(JOSEPH)):
            assert who.get("/admin/first").status_code == 404 and who.post("/admin/first", data=dict(name="X Y", username="x.y", new=good, again=good)).status_code == 404
        assert P.admins(P.load()) == ["Ms Wendy Ang"]
        # an HOD makes themselves the first admin: they keep their role and get the Timetable committee and Admin
        keep = {n: json.loads(json.dumps(P.load()["people"][n])) for n in ("Ms Wendy Ang", DANIEL)}
        P.update(lambda d: d["people"]["Ms Wendy Ang"]["extras"].update(admin=False))
        try:
            assert rec(DANIEL)["group"] == "hod" and rec(DANIEL)["extras"]["timetable"] is False and not rec(DANIEL)["pw"], rec(DANIEL)
            hod, good2 = shared("committee"), secret()
            r = hod.post("/admin/first", data=dict(name=DANIEL, username="daniel.wong", new=good2, again=good2)); assert went(r, "/admin"), (r.status_code, r.data[:300])
            d = rec(DANIEL); assert (d["group"], d["extras"]["timetable"], d["extras"]["admin"], d["username"]) == ("hod", True, True, "daniel.wong"), d
            assert P.admins(P.load()) == [DANIEL]
            assert {c["field"] for c in accounts()[0]["changes"]} == {"timetable", "admin", "username"}, accounts()[0]["changes"]
        finally: P.update(lambda d: d["people"].update(keep))
        assert P.admins(P.load()) == ["Ms Wendy Ang"]
    finally:
        P.update(lambda d: d["people"][ALICIA]["extras"].update(admin=True))

@t
def a_head_with_every_department_unticked_has_none():
    c = admin()
    P.update(lambda d: d["people"].setdefault(MARCUS, {}).update(group="sh", depts=["EL"]))
    try:
        code, j = post(c, "/api/admin/person", name=MARCUS, depts=[])
        assert code == 200 and (j["group"], j["depts"]) == ("sh", []) and rec(MARCUS)["depts"] == [], (code, j)
        e = accounts()[0]; assert e["changes"] == [dict(name=MARCUS, field="depts", was=["EL"], now=[])] and e["text"] == f"{MARCUS}: changes the map for no department", e
        j = c.get("/api/admin/people").get_json(); by = {p["name"]: p for p in j["people"]}
        assert by[MARCUS]["depts"] == [] and MARCUS in j["hints"]["heads_no_dept"], (by[MARCUS], j["hints"])
        with A.app.test_request_context():                                   # what the server gives him: none either (R8)
            A.session.update(who=MARCUS, via="password", n=rec(MARCUS)["n"], exp=time.time() + 60)
            P.update(lambda d: d["people"][MARCUS].update(pw=PW.hash_pw(secret())))
            assert A.head_depts() == [] and A.who()["depts"] == []
        s = as_person(MARCUS).get("/api/relief/me").get_json()
        assert s["depts"] == ["EL"], "relief keeps step 4's departments for a head with none ticked, explicitly"
    finally: P.update(lambda d: d["people"][MARCUS].update(group=None, depts=[], pw=None))

@t
def an_admin_s_own_change_is_recorded_under_their_name_even_when_it_ends_their_session():
    keep = {k: rec(JOSEPH)[k] for k in ("username", "pw")}
    P.update(lambda d: d["people"][JOSEPH].setdefault("extras", {}).update(admin=True))
    try:
        j = signed_in(JOSEPH)
        code, out = post(j, "/api/admin/person", name=JOSEPH, username=None)   # no username, so no password: this session ends
        assert code == 200 and out["username"] is None, (code, out)
        e = accounts()[0]
        assert (e["what"], e["who"], e["as"], e["via"], e["where"]) == ("username", JOSEPH, JOSEPH, "password", "Admin"), e
        assert j.get("/api/admin/people").status_code == 401
        P.update(lambda d: d["people"][JOSEPH].update(**keep))
        j = signed_in(JOSEPH)
        code, out = post(j, "/api/admin/bulk", names=[JOSEPH], action="off", preview=False)
        assert code == 200 and out["applied"] is True, out
        e = accounts()[0]; assert (e["what"], e["who"], e["as"], e["where"]) == ("off", JOSEPH, JOSEPH, "Admin"), e
    finally:
        P.update(lambda d: (d["people"][JOSEPH].update(off=False, **keep), d["people"][JOSEPH]["extras"].update(admin=False)))

@t
def keys_this_version_does_not_know_survive_an_admin_change():
    P.update(lambda d: (d["people"][GRACE].update(later_key={"kept": [1, 2]}), d["people"][GRACE].setdefault("extras", {}).update(later_extra="2027-01-01")))
    try:
        assert rec(GRACE)["later_key"] == {"kept": [1, 2]} and rec(GRACE)["extras"]["later_extra"] == "2027-01-01"
        c = admin()
        code, j = post(c, "/api/admin/person", name=GRACE, note="Kept through a change", extras=dict(relief=True)); assert code == 200, j
        code, j = post(c, "/api/admin/bulk", names=[GRACE], action="take", extra="relief", preview=False); assert code == 200, j
        stored = json.loads(raw())["people"][GRACE]
        assert stored["later_key"] == {"kept": [1, 2]} and stored["extras"]["later_extra"] == "2027-01-01", stored
        assert stored["note"] == "Kept through a change" and stored["extras"]["relief"] is False
    finally:
        P.update(lambda d: (d["people"][GRACE].pop("later_key", None), d["people"][GRACE]["extras"].pop("later_extra", None)))

@t
def every_account_entry_is_under_admin():
    got = accounts(); assert got and {e["what"] for e in got} >= {"moved", "group", "reset", "off", "first-admin", "shared-off"}, {e["what"] for e in got}
    assert all(e.get("where") == "Admin" for e in got), [e for e in got if e.get("where") != "Admin"][:1]
    c = admin()
    j = c.get("/api/history", query_string=dict(where="Admin")).get_json()
    assert j["entries"] and all(e["kind"] == "account" for e in j["entries"]), j["entries"][:1]

@t
def no_password_or_code_in_the_history():
    text = history_text()
    for s in SECRETS: assert s not in text, "a secret reached the history"
    for e in accounts():
        assert not ({"pw", "password", "once"} & set(e)) and all(c["field"] not in ("pw", "password", "once", "must_change") for c in e.get("changes") or []), e

@t
def the_people_list_shows_roles_and_committees():
    j = admin().get("/api/admin/people").get_json()
    assert [g[0] for g in j["groups"]] == ["leader", "hod", "sh", "teacher", "executive"], j["groups"]
    assert j["committees"] == [["timetable", "Timetable committee"], ["relief", "Relief team"], ["exams", "Exam committee"], ["events", "Events committee"]]
    a = next(p for p in j["people"] if p["name"] == ALICIA)
    assert a["group"] == "teacher" and a["extras"]["timetable"] is True and a["extras"]["admin"] is True, a

def as_left(name):
    """a person's record as the tests after read it: no sign-in counts or times, and the stored committee group read as Teacher"""
    r = {k: v for k, v in rec(name).items() if k not in ("n", "signins")}; r["group"] = r["group"] or "teacher"; return r

@t
def the_timetable_committee_is_a_tick_beside_the_role():
    c = admin(); n0 = rec(DANIEL)["n"]; was = {x: as_left(x) for x in (DANIEL, JOSEPH)}
    code, j = post(c, "/api/admin/person", name=DANIEL, group="hod", extras=dict(timetable=True))
    assert code == 200 and j["group"] == "hod" and j["extras"]["timetable"] is True, (code, j)
    assert rec(DANIEL)["n"] == n0 + 1                                             # the new tick signs them out
    assert "Timetable committee given" in accounts()[0]["text"], accounts()[0]["text"]
    assert post(c, "/api/admin/person", name=JOSEPH, group="hod")[0] == 200       # Joseph: stored in the committee group, now an HOD too
    s = signed_in(JOSEPH).get("/api/status").get_json()
    assert s["role"] == "committee" and s["depts"] is None, s                     # an HOD on the committee changes every department
    assert "role Teacher → HOD" in accounts()[0]["text"], accounts()[0]["text"]
    assert s["group"] == "HOD · Timetable committee", s["group"]                  # the role's label, then the committees
    assert c.get("/api/status").get_json()["group"] == "Teacher · Timetable committee, Admin"   # Admin last
    for x in (DANIEL, JOSEPH):                                                     # undone for the tests after
        assert post(c, "/api/admin/person", name=x, group=was[x]["group"], depts=was[x]["depts"], extras=dict(timetable=was[x]["extras"]["timetable"]))[0] == 200
    assert {x: as_left(x) for x in (DANIEL, JOSEPH)} == was, "Daniel and Joseph are as before, apart from being signed out"

@t
def admin_goes_with_the_timetable_committee():
    c = admin(); was = as_left(NUR)
    assert post(c, "/api/admin/person", name=NUR, extras=dict(admin=True)) == (400, {"error": ONLY_COMMITTEE})
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=True, admin=True))[0] == 200
    code, j = post(c, "/api/admin/person", name=NUR, extras=dict(timetable=False))
    assert code == 200 and j["extras"]["timetable"] is False and j["extras"]["admin"] is False, j
    assert {x["field"] for x in accounts()[0]["changes"]} == {"timetable", "admin"}
    assert as_left(NUR) == was, "Nur is as before, apart from being signed out"

@t
def the_committee_is_not_a_role():
    assert post(admin(), "/api/admin/person", name=NUR, group="committee") == (400, {"error": PICK_GROUP})

@t
def the_last_admin_keeps_the_timetable_committee():
    c = admin()
    others = [n for n in P.usable_admins(P.load()) if n != ALICIA]           # earlier tests left other admins: off for this test
    P.update(lambda d: [d["people"][n].update(off=True) for n in others])
    try:
        assert P.usable_admins(P.load()) == [ALICIA]
        before, n = raw(), len(accounts())
        assert post(c, "/api/admin/person", name=ALICIA, extras=dict(timetable=False)) == (400, {"error": last_admin(ALICIA)})
        assert raw() == before and len(accounts()) == n and rec(ALICIA)["extras"]["timetable"] is True and rec(ALICIA)["extras"]["admin"] is True
    finally: P.update(lambda d: [d["people"][n].update(off=False) for n in others])

@t
def ticking_several_onto_the_timetable_committee():
    c = admin()
    code, j = post(c, "/api/admin/bulk", names=[RAVI, NUR, JOSEPH], action="give", extra="timetable")
    assert code == 200 and j["applied"] is False and j["lines"] == [f"{RAVI} and {NUR} join the Timetable committee.", f"{JOSEPH} is on the Timetable committee already."], j
    n = len(accounts())
    code, j = post(c, "/api/admin/bulk", names=[RAVI, NUR, JOSEPH], action="give", extra="timetable", preview=False)
    assert code == 200 and j["applied"] is True and len(accounts()) == n + 1 and accounts()[0]["people"] == [RAVI, NUR]
    assert rec(RAVI)["extras"]["timetable"] and rec(RAVI)["group"] is None       # their role is untouched
    code, j = post(c, "/api/admin/bulk", names=[RAVI, NUR, WEI], action="take", extra="timetable", preview=False)   # undone for the tests after
    assert code == 200 and j["lines"] == [f"{RAVI} and {NUR} leave the Timetable committee.", f"{WEI} is not on the Timetable committee."], j
    assert not rec(RAVI)["extras"]["timetable"] and not rec(NUR)["extras"]["timetable"]

@t
def taking_the_committee_from_an_admin_says_so():
    c = admin()
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=True, admin=True))[0] == 200
    before, n = raw(), len(accounts())
    want = [f"{NUR} leaves the Timetable committee.", f"{NUR} stops being an admin: only the timetable committee can be admins."]
    code, j = post(c, "/api/admin/bulk", names=[NUR], action="take", extra="timetable")
    assert code == 200 and j == dict(lines=want, applied=False), (code, j)
    assert raw() == before and len(accounts()) == n, "a preview changes nothing"
    code, j = post(c, "/api/admin/bulk", names=[NUR], action="take", extra="timetable", preview=False)   # undone for the tests after
    assert code == 200 and j == dict(lines=want, applied=True), (code, j)
    assert (rec(NUR)["extras"]["timetable"], rec(NUR)["extras"]["admin"]) == (False, False), rec(NUR)
    assert {(x["field"], x["was"], x["now"]) for x in accounts()[0]["changes"]} == {("timetable", True, False), ("admin", True, False)}

@t
def make_them_management_keeps_the_committee():          # Review Focus 3
    c = admin(); was = as_left(JOSEPH)
    assert rec(JOSEPH)["group"] in (None, "teacher") and rec(JOSEPH)["extras"]["timetable"] is True   # stored in the committee group, step 4 role HOD
    code, j = post(c, "/api/admin/bulk", names=[JOSEPH], action="group", group="hod", preview=False)
    assert code == 200 and j["applied"] is True and j["lines"][0] == f"The role of {JOSEPH} becomes HOD.", j
    assert not any("admin" in x for x in j["lines"]), "a role change says nothing about Admin"
    r = rec(JOSEPH); assert r["group"] == "hod" and r["extras"]["timetable"] is True, r
    assert accounts()[0]["text"] == f"Set the role of {JOSEPH} to HOD", accounts()[0]["text"]
    code, j = post(c, "/api/admin/bulk", names=[JOSEPH, NUR], action="group", group="hod")
    assert j["lines"][0] == f"The role of {NUR} becomes HOD." and j["lines"][-1] == f"{JOSEPH} is HOD already.", j
    code, j = post(c, "/api/admin/bulk", names=[PRIYA, GRACE], action="group", group="executive")
    assert j["lines"] == [f"The role of {GRACE} becomes Executive.", f"{PRIYA} is Executive already."], j
    code, j = post(c, "/api/admin/bulk", names=[NUR, GRACE], action="group", group="leader")
    assert j["lines"] == [f"The role of {NUR} and {GRACE} becomes School leader."], j
    assert post(c, "/api/admin/person", name=JOSEPH, group=was["group"], depts=was["depts"])[0] == 200   # undone for the tests after
    assert as_left(JOSEPH) == was, "Joseph is as before, apart from being signed out"

import putback  # noqa: E402
def putback_admin_sentence(): return putback._ADMIN
def back(c, eid): return post(c, "/api/history/back", id=eid)

@t
def a_changed_username_keeps_the_password_and_signs_out():
    c, old = admin(), signed_in(LEE)
    n0, pw0 = rec(LEE)["n"], rec(LEE)["pw"]
    try:
        r = c.post("/api/admin/person", json=dict(name=LEE, username="Lee.New")); assert r.status_code == 200 and r.get_json()["username"] == "lee.new", r.get_json()
        assert rec(LEE)["pw"] == pw0 and rec(LEE)["n"] == n0 + 1 and r.get_json()["has_password"] is True
        assert old.get("/api/history").status_code == 401, "their old session ends"
        _, r = pw_in("lee.kokhwa", PWS[LEE]); assert r.status_code != 302, "the old username does not work"
        c2, r = pw_in("LEE.new", PWS[LEE]); assert r.status_code == 302 and r.headers["Location"].endswith("/home"), "the new one works with the same password"
        e = H.read(kinds={"account"}, limit=1)[0]
        assert e["what"] == "username" and e["changes"] == [dict(name=LEE, field="username", was="lee.kokhwa", now="lee.new")], e
    finally:
        c.post("/api/admin/person", json=dict(name=LEE, username="lee.kokhwa"))
    assert pw_in("lee.kokhwa", PWS[LEE])[1].status_code == 302

@t
def an_exams_end_date_is_checked_against_the_school_s_date():
    from accounts import rights as R
    school = datetime.date.today() - datetime.timedelta(days=5)       # a date the server's own clock cannot give
    last, before = (school + datetime.timedelta(days=1)).isoformat(), (school - datetime.timedelta(days=1)).isoformat()
    real = R.school_today; R.school_today = lambda: school
    c = admin()
    try:
        r = c.post("/api/admin/person", json=dict(name=NUR, extras=dict(exams=last))); assert r.status_code == 200, r.get_json()
        r = c.post("/api/admin/person", json=dict(name=NUR, extras=dict(exams=before))); assert r.status_code == 400, r.get_json()
        r = c.post("/api/admin/bulk", json=dict(names=[WEI], action="give", extra="exams", until=last)); assert r.status_code == 200, r.get_json()
    finally:
        R.school_today = real
        c.post("/api/admin/person", json=dict(name=NUR, extras=dict(exams=None)))

@t
def put_back_a_bulk_change():
    c = admin()
    P.update(lambda d: [d["people"].setdefault(n, {}).setdefault("extras", {}).update(exams=None) for n in (NUR, WEI)])
    n0, ns = len(accounts()), {x: rec(x)["n"] for x in (NUR, WEI)}
    assert post(c, "/api/admin/bulk", names=[NUR, WEI], action="give", extra="exams", until=UNTIL, preview=False)[0] == 200
    e = accounts()[0]; assert len(accounts()) == n0 + 1
    code, j = back(c, e["id"]); assert (code, j) == (200, dict(done=True, text="Put back.")), (code, j)
    assert all(rec(x)["extras"]["exams"] is None and rec(x)["n"] == ns[x] + 2 for x in (NUR, WEI)), "gone, and signed out again"
    got = accounts(); assert len(got) == n0 + 2
    p = got[0]
    assert (p["what"], p["people"], p["text"], p["putback_of"], p["putback_ts"]) == ("putback", [NUR, WEI], "Put back: " + e["text"], e["as"], e["ts"]), p
    assert p["putback"].startswith("a:"), p
    assert p["changes"] == [dict(name=x, field="exams", was=UNTIL, now=None) for x in (NUR, WEI)], p["changes"]
    assert back(c, e["id"])[0] == 409, "put back twice is refused"

@t
def put_back_the_timetable_options_tick():
    c = admin()
    assert rec(GRACE)["extras"]["options"] is False
    assert post(c, "/api/admin/person", name=GRACE, extras=dict(options=True))[0] == 200 and rec(GRACE)["extras"]["options"] is True
    e = accounts()[0]
    code, j = back(c, e["id"]); assert (code, j) == (200, dict(done=True, text="Put back.")), (code, j)
    assert rec(GRACE)["extras"]["options"] is False
    p = accounts()[0]
    assert p["what"] == "putback" and p["changes"] == [dict(name=GRACE, field="options", was=True, now=False)] and p["text"] == "Put back: " + e["text"], p

@t
def put_back_a_group_change():
    c = admin()
    assert rec(NUR)["group"] in (None, "teacher") and not rec(NUR)["depts"]
    assert post(c, "/api/admin/person", name=NUR, group="hod")[0] == 200 and rec(NUR)["depts"] == ["HU"]
    e = accounts()[0]
    code, j = back(c, e["id"]); assert code == 200, (code, j)
    r = rec(NUR); assert (r["group"] or "teacher") == "teacher" and r["depts"] == [], r
    assert accounts()[0]["changes"] == [dict(name=NUR, field="group", was="hod", now="teacher"), dict(name=NUR, field="depts", was=["HU"], now=[])]

@t
def put_back_refused_after_a_later_change():
    c = admin()
    assert post(c, "/api/admin/person", name=WEI, group="hod")[0] == 200
    first = accounts()[0]
    assert post(c, "/api/admin/person", name=WEI, group="executive")[0] == 200
    before, n = raw(), len(accounts())
    code, j = back(c, first["id"])
    assert code == 409 and j["error"].startswith(f"Can't put back: {ALICIA} changed this again on "), (code, j)
    assert raw() == before and len(accounts()) == n

@t
def put_back_refused_when_the_value_moved_under_it():
    c = admin()
    assert post(c, "/api/admin/person", name=GRACE, extras=dict(relief=True))[0] == 200
    e = accounts()[0]
    P.update(lambda d: d["people"][GRACE]["extras"].update(relief=False))      # changed outside the history
    before, n = raw(), len(accounts())
    assert back(c, e["id"]) == (409, {"error": "Can't put back: this was changed again since."})
    P.update(lambda d: d["people"][GRACE]["extras"].update(relief=True))
    # a person no longer on the staff list
    P.update(lambda d: d["people"].setdefault("Mr Ghost", {}).update(added=True, group="executive"))
    assert post(c, "/api/admin/person", name="Mr Ghost", note="x")[0] == 200
    g = accounts()[0]
    P.update(lambda d: d["people"]["Mr Ghost"].update(added=False))
    code, j = back(c, g["id"]); assert (code, j) == (409, {"error": "Can't put back: Mr Ghost is no longer on the staff list."}), (code, j)
    P.update(lambda d: d["people"].pop("Mr Ghost", None))

@t
def put_back_keeps_an_admin():
    c = admin()
    assert post(c, "/api/admin/person", name=JOSEPH, extras=dict(admin=True))[0] == 200
    e = accounts()[0]
    assert post(c, "/api/admin/person", name=ALICIA, off=True)[0] == 200
    others = [n for n in P.admins(P.load()) if n != JOSEPH]                  # earlier tests left another admin: off for this test
    P.update(lambda d: [d["people"][n].update(off=True) for n in others])
    assert P.usable_admins(P.load()) == [JOSEPH]
    jc = signed_in(JOSEPH)
    before, n = raw(), len(accounts())
    got =back(jc, e["id"]); assert got == (409, {"error": last_admin(JOSEPH)}), got
    assert raw() == before and len(accounts()) == n and rec(JOSEPH)["extras"]["admin"] is True
    P.update(lambda d: [d["people"][n].update(off=False) for n in others + [ALICIA]])
    P.update(lambda d: d["people"][JOSEPH]["extras"].update(admin=False))

@t
def put_back_an_added_person_says_where():
    c = admin()
    assert post(c, "/api/admin/person", name="Mr Zed Added", added=True)[0] == 200
    e = accounts()[0]
    code, j = back(c, e["id"])
    assert code == 409 and j["error"] == putback_admin_sentence(), (code, j)
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]][0]
    assert mine["back"]["ok"] is False and mine["back"]["why"] == j["error"], mine.get("back")

@t
def only_an_admin_puts_back_accounts():
    c = admin()
    assert post(c, "/api/admin/person", name=PRIYA, note="back me")[0] == 200
    e = accounts()[0]
    P.update(lambda d: d["people"][JOSEPH]["extras"].update(admin=False))
    jc = signed_in(JOSEPH)                                                   # committee, with a password, no Admin
    j = jc.get("/api/history", query_string=dict(where="Admin")).get_json()
    assert all("back" not in x for x in j["entries"] if x["id"] == e["id"]), j["entries"][:1]
    before = raw()
    code, k = back(jc, e["id"]); assert code == 403, (code, k)
    assert raw() == before and rec(PRIYA)["note"] == "back me"

@t
def put_back_a_broken_account_line_says_so():
    c = admin()
    g = dict(field="group", was="teacher", now="hod")
    for changes in ([g], [dict(name=NUR)], [dict(g, name=["x"])], [dict(g, name=NUR, field=5)], "group", [3]):
        e = H.add({"kind": "account", "what": "group", "where": "Admin", "people": [NUR], "changes": changes, "text": "hand-edited", **H.by_of(ALICIA, "password")})
        before = raw()
        assert back(c, e["id"]) == (409, {"error": "This change cannot be put back here."}), changes
        assert raw() == before
        mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]]
        assert mine and "back" not in mine[0], mine

@t
def put_back_a_head_with_no_departments():
    c = admin()
    P.update(lambda d: d["people"][SITI].update(group="sh", depts=[]))     # an SH with no departments on the admin page (step 4 says MA)
    assert post(c, "/api/admin/person", name=SITI, group="teacher")[0] == 200
    e = accounts()[0]; assert e["changes"] == [dict(name=SITI, field="group", was="sh", now="teacher")], e["changes"]
    assert back(c, e["id"]) == (200, dict(done=True, text="Put back."))
    r = rec(SITI); assert (r["group"], r["depts"]) == ("sh", []), r
    assert accounts()[0]["changes"] == [dict(name=SITI, field="group", was="teacher", now="sh")], accounts()[0]["changes"]

@t
def put_back_of_a_line_with_no_text_is_still_recorded():
    c = admin()
    P.update(lambda d: d["people"][PRIYA].update(note="now"))
    e = H.add({"kind": "account", "what": "note", "where": "Admin", "people": [PRIYA], "text": None,
               "changes": [dict(name=PRIYA, field="note", was="before", now="now")], **H.by_of(ALICIA, "password")})
    got = back(c, e["id"]); assert got == (200, dict(done=True, text="Put back.")) and rec(PRIYA)["note"] == "before", got
    p = accounts()[0]; assert (p["what"], p["text"], p["putback"]) == ("putback", "Put back: ", "a:" + e["id"]), p

@t
def shared_codes_and_an_admin_s_code_never_put_back_accounts():
    c = admin()
    assert post(c, "/api/admin/person", name=PRIYA, note="not by a code")[0] == 200
    e = accounts()[0]; before, n = raw(), len(accounts())
    assert back(shared("committee"), e["id"]) == (403, {"error": "Only the timetable committee can put back someone else's change."})
    assert back(shared("head"), e["id"]) == (403, {"error": "Only the timetable committee can put back someone else's change."})
    assert back(as_person(ALICIA, "code"), e["id"]) == (401, AGAIN)        # an admin's personal code opens neither the setup nor the admin page
    assert raw() == before and len(accounts()) == n and rec(PRIYA)["note"] == "not by a code"

@t
def put_back_the_timetable_committee_tick():
    c = admin()
    assert post(c, "/api/admin/person", name=WEI, extras=dict(timetable=True))[0] == 200 and rec(WEI)["extras"]["timetable"] is True
    e = accounts()[0]; assert e["changes"] == [dict(name=WEI, field="timetable", was=False, now=True)], e["changes"]
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]][0]
    assert mine["back"]["ok"] is True and mine["back"]["why"] is None, mine.get("back")
    assert back(c, accounts()[0]["id"]) == (200, {"done": True, "text": "Put back."})
    assert rec(WEI)["extras"]["timetable"] is False
    assert accounts()[0]["changes"] == [dict(name=WEI, field="timetable", was=True, now=False)], accounts()[0]["changes"]

@t
def put_back_one_entry_holding_a_timetable_and_an_admin_change():
    c = admin()
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=True, admin=True))[0] == 200
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=False))[0] == 200
    e = accounts()[0]
    assert {(x["field"], x["now"]) for x in e["changes"] if x["name"] == NUR} == {("timetable", False), ("admin", False)}, e["changes"]
    assert rec(NUR)["extras"]["timetable"] is False and rec(NUR)["extras"]["admin"] is False
    assert back(c, e["id"]) == (200, {"done": True, "text": "Put back."})
    assert rec(NUR)["extras"]["timetable"] is True and rec(NUR)["extras"]["admin"] is True, rec(NUR)["extras"]
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=False))[0] == 200 and post(c, "/api/admin/person", name=NUR, extras=dict(admin=False))[0] == 200
    assert rec(NUR)["extras"]["timetable"] is False and rec(NUR)["extras"]["admin"] is False

OLD_GROUP = "Can't put back: this is from before roles and committees were separated. Make the change on the admin page."

@t
def an_old_committee_group_entry_is_not_put_back():
    H.add({"kind": "account", "what": "group", "where": "Admin", "people": [GRACE], "text": f"Moved {GRACE} to the Timetable committee group",
           "changes": [{"name": GRACE, "field": "group", "was": "teacher", "now": "committee"}], "who": ALICIA, "as": ALICIA, "via": "password"})
    c = admin(); before, n = raw(), len(accounts())
    e = accounts()[0]; code, j = back(c, e["id"])
    assert code == 409 and j["error"] == "Can't put back: this is from before roles and committees were separated. Make the change on the admin page."
    assert raw() == before and len(accounts()) == n and rec(GRACE)["group"] != "committee"
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]][0]
    assert mine["back"]["ok"] is False and mine["back"]["why"] == OLD_GROUP, mine.get("back")
    # out of the committee group, with Admin and a note in the same entry: refused whole, nothing written
    P.update(lambda d: d["people"][PRIYA].update(note="mixed"))
    m = H.add({"kind": "account", "what": "group", "where": "Admin", "people": [JOSEPH, PRIYA], "text": f"Moved {JOSEPH} to the HOD group",
               "changes": [dict(name=JOSEPH, field="group", was="committee", now="teacher"), dict(name=JOSEPH, field="admin", was=True, now=False),
                           dict(name=PRIYA, field="note", was="before", now="mixed")], **H.by_of(ALICIA, "password")})
    before, n = raw(), len(accounts())
    assert back(c, m["id"]) == (409, {"error": OLD_GROUP})
    assert raw() == before and len(accounts()) == n and rec(PRIYA)["note"] == "mixed" and rec(JOSEPH)["extras"]["admin"] is False
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == m["id"]][0]
    assert mine["back"]["ok"] is False and mine["back"]["why"] == OLD_GROUP, mine.get("back")

@t
def put_back_of_the_committee_given_also_takes_an_admin_given_later():
    c = admin()
    assert post(c, "/api/admin/person", name=NUR, extras=dict(timetable=True))[0] == 200; given = accounts()[0]
    assert post(c, "/api/admin/person", name=NUR, extras=dict(admin=True))[0] == 200
    assert back(c, given["id"]) == (200, {"done": True, "text": "Put back."})                 # the later Admin does not block it: it goes with the tick
    assert rec(NUR)["extras"]["timetable"] is False and rec(NUR)["extras"]["admin"] is False, rec(NUR)["extras"]
    got = {(x["name"], x["field"], x["was"], x["now"]) for x in accounts()[0]["changes"]}
    assert accounts()[0]["what"] == "putback" and got == {(NUR, "timetable", True, False), (NUR, "admin", True, False)}, accounts()[0]["changes"]
    assert post(c, "/api/admin/person", name=LEE, extras=dict(timetable=True))[0] == 200; given = accounts()[0]
    assert post(c, "/api/admin/person", name=LEE, extras=dict(admin=True))[0] == 200
    others = [n for n in P.usable_admins(P.load()) if n != LEE]                              # the other admins: off for this part
    P.update(lambda d: [d["people"][n].update(off=True) for n in others])
    try:
        assert P.usable_admins(P.load()) == [LEE]
        lc = signed_in(LEE); before, n = raw(), len(accounts())
        assert back(lc, given["id"]) == (409, {"error": last_admin(LEE)})                     # the last-admin rule still holds
        assert raw() == before and len(accounts()) == n and rec(LEE)["extras"]["admin"] is True
    finally: P.update(lambda d: [d["people"][n].update(off=False) for n in others])
    assert post(c, "/api/admin/person", name=LEE, extras=dict(timetable=False))[0] == 200     # undone for the tests after
    assert rec(LEE)["extras"]["timetable"] is False and rec(LEE)["extras"]["admin"] is False

@t
def old_code_entries_on_an_old_shape_person_are_put_back():
    c = admin(); OLD = "Mr Old Shape"
    P.update(lambda d: d["people"].__setitem__(OLD, dict(added=True, group="committee", extras=dict(NOBODY_EXTRAS, admin=True, relief=True))))
    try:
        assert rec(OLD)["extras"]["timetable"] is True
        for field in ("admin", "relief"):                                                    # one-change entries as the old code wrote them
            e = H.add({"kind": "account", "what": field, "where": "Admin", "people": [OLD], "text": f"{OLD}: {field} given",
                       "changes": [dict(name=OLD, field=field, was=False, now=True)], **H.by_of(ALICIA, "password")})
            assert back(c, e["id"]) == (200, {"done": True, "text": "Put back."}), field
            r = rec(OLD); assert r["extras"][field] is False and r["extras"]["timetable"] is True, (field, r)
    finally: P.update(lambda d: d["people"].pop(OLD, None))

import access  # noqa: E402
import relief.links as RL  # noqa: E402

ON_TIMETABLE_REMOVE = "{} is on the published timetable, so they cannot be removed: they would come straight back. Switch them off instead."
def removed_text(n): return f"{n} is removed. What they changed stays in the History."
def cant_back_removed(n): return f"Can't put back: add {n} again with Add a person."

def added_with_password(c, name, username):
    """an added person (by name) with a username and a one-time password -> (the password client, the code client)"""
    if not any(p["name"] == name for p in c.get("/api/admin/people").get_json()["people"]):
        assert post(c, "/api/admin/person", name=name, added=True)[0] == 200
    code, j = post(c, "/api/admin/reset", name=name, username=username); assert code == 200, (code, j)
    SECRETS.append(j["once"])
    return as_person(name, via="password"), as_person(name)

@t
def remove_each_refusal_has_its_sentence():
    c = admin()
    n = len(accounts())
    assert post(c, "/api/admin/remove", name="Nobody Here") == (400, {"error": not_staff("Nobody Here")})
    assert post(c, "/api/admin/remove", name=RAVI) == (400, {"error": ON_TIMETABLE_REMOVE.format(RAVI)})
    assert post(c, "/api/admin/remove", name=ALICIA) == (400, {"error": ON_TIMETABLE_REMOVE.format(ALICIA)})   # on the timetable comes first
    for bad in ([], "x", dict(name=3), dict()):
        r = c.post("/api/admin/remove", json=bad); assert r.status_code == 400 and "error" in r.get_json(), (bad, r.status_code)
    assert post(c, "/api/admin/person", name=LEE, extras=dict(timetable=True, admin=True))[0] == 200
    try:
        lc = signed_in(LEE); before = raw()
        assert post(lc, "/api/admin/remove", name=LEE) == (400, {"error": "You cannot remove yourself."})
        assert raw() == before and LEE in P.load()["people"]
    finally:
        assert post(c, "/api/admin/person", name=LEE, extras=dict(timetable=False))[0] == 200
    assert rec(LEE)["extras"]["admin"] is False and rec(LEE)["extras"]["timetable"] is False
    assert all(x["what"] != "remove" for x in accounts()) and len(accounts()) == n + 2   # the two changes to LEE only

@t
def a_removed_person_is_gone_and_signed_out():
    c = admin(); ZED = "Mr Zed Added"
    pz, cz = added_with_password(c, ZED, "zed.added")
    assert post(c, "/api/admin/person", name=ZED, note="keeps a note")[0] == 200                 # a note does not sign them out
    assert pz.get("/api/day").status_code != 401 and cz.get("/api/day").status_code != 401
    had = rec(ZED)
    code, j = post(c, "/api/admin/remove", name=ZED)
    assert (code, j) == (200, {"done": True, "text": removed_text(ZED)}), (code, j)
    assert ZED not in P.load()["people"] and P.load()["removed"][ZED] == had["n"] + 1 >= 1
    assert all(p["name"] != ZED for p in c.get("/api/admin/people").get_json()["people"])
    assert pz.get("/api/day").status_code == 401 and cz.get("/api/day").status_code == 401
    e = accounts()[0]
    assert e["what"] == "remove" and e["text"] == f"Removed {ZED}" and e["people"] == [ZED] and e["who"] == ALICIA, e
    assert all(s not in json.dumps(e) for s in SECRETS) and had["pw"] not in json.dumps(e) and "pw" not in json.dumps(e["changes"])
    assert e["changes"] == [dict(name=ZED, field="removed", now=None, was=dict(role="Executive", timetable=False, relief=False, exams=None, events=None, admin=False, options=False,
                                                                            depts=[], username="zed.added", note=had["note"], off=False))], e["changes"]
    assert back(c, e["id"]) == (409, {"error": cant_back_removed(ZED)})
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]][0]
    assert mine["back"]["ok"] is False and mine["back"]["why"] == cant_back_removed(ZED), mine.get("back")
    assert post(c, "/api/admin/person", name=ZED, username="zed.again", added=True)[0] == 200     # the username was free, the name can come back
    assert rec(ZED)["n"] >= P.load()["removed"][ZED]
    assert cz.get("/api/day").status_code == 401                                                 # the old code cookie stays dead after they are added again
    code, j = post(c, "/api/admin/reset", name=ZED); assert code == 200; SECRETS.append(j["once"])
    assert pz.get("/api/day").status_code == 401                                                 # and so does the old password cookie, with a new password
    assert as_person(ZED).get("/api/day").status_code != 401                                     # a session made now is let in
    first = P.load()["removed"][ZED]
    assert post(c, "/api/admin/remove", name=ZED)[0] == 200                                      # removed again: the number keeps climbing
    assert P.load()["removed"][ZED] > first and P.load()["removed"][ZED] == rec(ZED)["n"]

@t
def a_removed_person_s_code_session_ends_with_nothing_published():
    c = admin(); YAN = "Ms Yan Added"
    assert post(c, "/api/admin/person", name=YAN, added=True)[0] == 200
    cy = as_person(YAN)
    assert cy.get("/api/day").status_code != 401
    assert post(c, "/api/admin/remove", name=YAN)[0] == 200
    away = store.PUB + ".away"
    os.rename(store.PUB, away); store._cache.update(stamp=None, value=None)
    try:
        assert store.published() is None
        assert cy.get("/api/day").status_code == 401 and "who" not in kept(cy)
        fresh = as_person(YAN)                                                                    # a session with the number as it reads now
        assert fresh.get("/api/day").status_code == 409 and kept(fresh).get("who") == YAN       # a stand-in: signed in, nothing to show
    finally:
        os.rename(away, store.PUB); store._cache.update(stamp=None, value=None)
    assert store.published() is not None

@t
def removed_then_named_by_a_new_timetable():             # Review Focus 4
    c = admin(); KAI = "Mr Kai Added"
    assert post(c, "/api/admin/person", name=KAI, added=True, extras=dict(relief=True))[0] == 200
    old = as_person(KAI)
    assert old.get("/api/day").status_code != 401
    assert post(c, "/api/admin/remove", name=KAI)[0] == 200
    publish(TEACHERS + [dict(name=KAI, dept="HU")])
    try:
        p = [p for p in c.get("/api/admin/people").get_json()["people"] if p["name"] == KAI]
        assert len(p) == 1 and p[0]["group"] == "teacher" and p[0]["staff_only"] is False, p
        assert p[0]["extras"] == dict(timetable=False, relief=False, exams=None, events=None, admin=False, options=False), p[0]["extras"]
        assert old.get("/api/day").status_code == 401 and "who" not in kept(old)
        assert post(c, "/api/admin/remove", name=KAI) == (400, {"error": ON_TIMETABLE_REMOVE.format(KAI)})
        code = access.staff_code(KAI); SECRETS.append(code)
        new = A.app.test_client(); r = new.post("/login", data=dict(code=code))                 # a real code sign-in makes their first record
        assert went(r, "/home"), r.status_code
        assert KAI in P.load()["people"] and rec(KAI)["n"] == P.load()["removed"][KAI] == kept(new)["n"], (rec(KAI)["n"], kept(new))
        assert new.get("/api/day").status_code != 401 and old.get("/api/day").status_code == 401
    finally:
        publish()
    assert not any(p["name"] == KAI for p in c.get("/api/admin/people").get_json()["people"])

@t
def a_failed_telegram_unlink_removes_nothing():
    c = admin(); MAY = "Ms May Added"
    assert post(c, "/api/admin/person", name=MAY, added=True)[0] == 200
    real = RL.forget
    def broken(name): raise OSError("the link store is locked")
    RL.forget = broken
    try:
        before, n, err = raw(), len(accounts()), io.StringIO()
        with contextlib.redirect_stderr(err):
            assert post(c, "/api/admin/remove", name=MAY) == (503, {"error": "Their Telegram chat could not be unlinked, so nothing was removed. Try again."})
        assert err.getvalue() == "WARNING: a Telegram chat could not be unlinked (OSError)\n", err.getvalue()
        assert raw() == before and MAY in P.load()["people"] and len(accounts()) == n
    finally:
        RL.forget = real
    calls = []
    def working(name):
        calls.append((name, name in P.load()["people"]))
        if len(calls) == 2: raise OSError("locked again")                                     # the second call failing does not undo the removal
        return None
    RL.forget = working
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err): assert post(c, "/api/admin/remove", name=MAY) == (200, {"done": True, "text": removed_text(MAY)})
    finally: RL.forget = real
    assert calls == [(MAY, True), (MAY, False)], calls                                       # before the record went, and once more after
    assert err.getvalue() == "WARNING: a Telegram chat could not be unlinked after a removal (OSError)\n", err.getvalue()
    assert MAY not in P.load()["people"] and accounts()[0]["what"] == "remove"

@t
def a_publish_naming_them_during_the_removal_refuses_it():
    c = admin(); OLA = "Ms Ola Added"
    assert post(c, "/api/admin/person", name=OLA, added=True)[0] == 200
    real = RL.forget
    def publishes(name): publish(TEACHERS + [dict(name=OLA, dept="HU")]); return real(name)   # a publish lands between the first read and the write
    RL.forget = publishes
    try:
        n = len(accounts())
        assert post(c, "/api/admin/remove", name=OLA) == (400, {"error": ON_TIMETABLE_REMOVE.format(OLA)})
        assert OLA in P.load()["people"] and OLA not in P.load()["removed"] and len(accounts()) == n
    finally:
        RL.forget = real; publish()
    assert post(c, "/api/admin/remove", name=OLA)[0] == 200

@t
def a_removed_person_cannot_link_telegram_with_nothing_published():
    c = admin(); IDA = "Ms Ida Added"
    assert post(c, "/api/admin/person", name=IDA, added=True, extras=dict(relief=True))[0] == 200
    early = RL.new_code(IDA); SECRETS.append(early["code"])                                     # a link code made before the removal
    assert RL._there(IDA) is not None
    assert post(c, "/api/admin/remove", name=IDA)[0] == 200
    with RL.tgdb.db(read=True) as k: assert k.execute("SELECT COUNT(*) FROM codes WHERE name=?", (IDA,)).fetchone()[0] == 0   # their codes went
    away = store.PUB + ".away"
    os.rename(store.PUB, away); store._cache.update(stamp=None, value=None)
    try:
        assert store.published() is None and RL._there(IDA) is None
        assert RL.use(early["code"], 901, "ida") is None
        late = RL.new_code(IDA); SECRETS.append(late["code"])                                   # a code made in the gap: refused as nobody
        assert RL.use(late["code"], 901, "ida") is None and RL.chat_of(IDA) is None and RL.person(901) is None
        assert RL._there(PRIYA) is not None                                                     # someone with a record is still there
    finally:
        os.rename(away, store.PUB); store._cache.update(stamp=None, value=None); RL.forget(IDA)
    P.update(lambda d: d["removed"].update({"Ms Hand Built": 3}))                                # a hand-built removal, nothing published
    os.rename(store.PUB, away); store._cache.update(stamp=None, value=None)
    with RL.tgdb.db() as k: k.executemany("INSERT INTO links(name, chat) VALUES (?, ?)", [("Ms Hand Built", 902), ("Ms Never Here", 903)])
    try:
        assert RL._there("Ms Hand Built") is None and RL._there("Ms Never Here") is not None   # only a removed name is refused
        got = RL.reachable(None)
        assert "Ms Hand Built" not in got and got.get("Ms Never Here") == 903, got           # reachable asks the same as _there
    finally:
        os.rename(away, store.PUB); store._cache.update(stamp=None, value=None)
        with RL.tgdb.db() as k: k.execute("DELETE FROM links WHERE chat IN (902, 903)")
        P.update(lambda d: d["removed"].pop("Ms Hand Built"))

@t
def a_tick_for_someone_just_removed_says_so():           # Review Focus 5
    c = admin(); BO = "Mr Bo Added"
    assert post(c, "/api/admin/person", name=BO, added=True)[0] == 200
    assert post(c, "/api/admin/remove", name=BO)[0] == 200
    before = raw()
    assert post(c, "/api/admin/person", name=BO, extras=dict(relief=True)) == (400, {"error": not_staff(BO)})
    assert post(c, "/api/admin/remove", name=BO) == (400, {"error": not_staff(BO)})
    A._note_signin(BO)                                                                          # a code sign-in that read the records before the removal
    assert BO not in P.load()["people"] and rec(BO)["n"] == P.load()["removed"][BO]
    assert raw() == before

def removed_since(n): return f"Can't put back: {n} was removed since. Make the change on the admin page."

@t
def no_put_back_across_a_removal():
    c = admin(); UMA = "Ms Uma Added"
    assert post(c, "/api/admin/person", name=UMA, added=True)[0] == 200
    assert post(c, "/api/admin/person", name=UMA, extras=dict(timetable=True, admin=True))[0] == 200
    assert post(c, "/api/admin/person", name=UMA, extras=dict(timetable=False))[0] == 200
    taken = accounts()[0]; assert {x["field"] for x in taken["changes"]} == {"timetable", "admin"}, taken["changes"]
    wei = rec(WEI)["extras"]["exams"]
    assert post(c, "/api/admin/bulk", names=[WEI, UMA], action="give", extra="exams", until=UNTIL, preview=False)[0] == 200
    bulk = accounts()[0]; assert [x["name"] for x in bulk["changes"]] == [WEI, UMA], bulk["changes"]
    assert post(c, "/api/admin/remove", name=UMA)[0] == 200
    assert post(c, "/api/admin/person", name=UMA, added=True)[0] == 200                      # the same name added again
    for e in (taken, bulk):
        before, n = raw(), len(accounts())
        assert back(c, e["id"]) == (409, {"error": removed_since(UMA)}), e["text"]          # refused whole, naming the removed person
        assert raw() == before and len(accounts()) == n
        mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == e["id"]][0]
        assert mine["back"]["ok"] is False and mine["back"]["why"] == removed_since(UMA), mine.get("back")
    assert rec(UMA)["extras"] == dict(timetable=False, relief=False, exams=None, events=None, admin=False, options=False), rec(UMA)["extras"]
    assert rec(WEI)["extras"]["exams"] == UNTIL
    assert post(c, "/api/admin/person", name=UMA, extras=dict(relief=True))[0] == 200          # a change after the adding again
    later = accounts()[0]
    mine = [x for x in c.get("/api/history", query_string=dict(where="Admin")).get_json()["entries"] if x["id"] == later["id"]][0]
    assert mine["back"]["ok"] is True, mine.get("back")
    assert back(c, later["id"]) == (200, {"done": True, "text": "Put back."}) and rec(UMA)["extras"]["relief"] is False
    assert post(c, "/api/admin/person", name=WEI, extras=dict(exams=wei))[0] == 200            # undone for the tests after
    assert post(c, "/api/admin/remove", name=UMA)[0] == 200

@t
def a_password_change_for_someone_just_removed_writes_nothing():
    c = admin(); PIA = "Ms Pia Added"
    pp, _ = added_with_password(c, PIA, "pia.added"); once = SECRETS[-1]; new = secret()
    real, seen = A.passwords.hash_pw, {}
    def removed_meanwhile(pw):                                                                  # the removal lands between the route's checks and its write
        def gone(d): d["removed"][PIA] = P.record(d, PIA)["n"] + 1; d["people"].pop(PIA)
        P.update(gone); seen["before"] = raw(); return real(pw)
    A.passwords.hash_pw = removed_meanwhile
    try: r = pp.post("/account/password", data=dict(current=once, new=new, again=new))
    finally: A.passwords.hash_pw = real
    assert "before" in seen and went(r, "/login"), r.status_code
    assert PIA not in P.load()["people"] and raw() == seen["before"]                             # no record comes back
    assert pp.get("/api/day").status_code == 401

# ---- the Admin page's "Student names" card: GET /api/admin/student-names, POST /api/admin/student-names/read ----
ZY = "Zyxwvqponm"
NHUB, NKEY, NNAME = "https://hub-" + ZY.lower() + ".invalid", "Key" + ZY * 3, "Kim " + ZY
NROWS = [["Student ID", "Name"], ["S001", NNAME], ["S001", "Dup Row"], ["", "No Id"], ["S777", "Not On Site"]]
CARD_KEYS = {"set_up", "read_at", "read_at_ts", "names", "missing", "twice", "no_id", "error", "clean"}
def names_on():
    os.environ.update(HUB_API_URL=NHUB, HUB_API_KEY=NKEY); N._reset()
def names_off():
    for k in ("HUB_API_URL", "HUB_API_KEY"): os.environ.pop(k, None)
    N._reset()
def no_secret(*rs):
    for r in rs:
        body = r.get_data(as_text=True)
        for x in (NHUB, NKEY, NNAME, "Dup Row", "Not On Site", ZY, ZY.lower()): assert x not in body, (r.request.path, x)
        assert r.headers["Cache-Control"] == "private, no-store", r.headers.get("Cache-Control")

@t
def the_student_names_card_not_set_up():
    names_off(); N.fetch = lambda: (_ for _ in ()).throw(AssertionError("no read when not set up"))
    c = admin(); r = c.get("/api/admin/student-names"); j = r.get_json()
    assert r.status_code == 200 and set(j) == CARD_KEYS, j
    assert j["set_up"] is False and j["names"] == 0 and j["error"] is None and j["read_at"] is None and j["read_at_ts"] is None, j
    r2 = c.post("/api/admin/student-names/read", json={}); assert r2.status_code == 200 and r2.get_json()["set_up"] is False
    no_secret(r, r2)

@t
def the_student_names_card_reads_on_the_first_visit_and_again_on_the_button():
    names_on(); calls = []
    def fetch(): calls.append(1); return [list(x) for x in NROWS]
    N.fetch = fetch; c = admin()
    r = c.get("/api/admin/student-names"); j = r.get_json()      # the first visit starts the read (and waits for it, at most a few seconds)
    assert j["set_up"] and j["names"] == 2 and j["missing"] == 0 and j["twice"] == 1 and j["no_id"] == 1 and j["error"] is None, j   # S001 and S777 are in the hub; the site has S001
    assert isinstance(j["read_at"], str) and abs(j["read_at_ts"] - time.time()) < 120, j
    r1 = c.get("/api/admin/student-names"); assert len(calls) == 1, "a second look is no new read"
    rows2 = [["Student ID", "Name"], ["S001", NNAME], ["S002", "Ann Bee"]]
    N.fetch = lambda: (calls.append(1), [list(x) for x in rows2])[1]
    r2 = c.post("/api/admin/student-names/read", json={}); j2 = r2.get_json()
    assert len(calls) == 2 and j2["names"] == 2 and j2["twice"] == 0 and j2["no_id"] == 0 and j2["error"] is None, (calls, j2)
    N.fetch = lambda: (_ for _ in ()).throw(N.Problem(N.KEY_REFUSED))     # a failed read: the sentence, the last good count stays
    r3 = c.post("/api/admin/student-names/read", json={}); j3 = r3.get_json()
    assert j3["error"] == N.KEY_REFUSED and j3["names"] == 2 and j3["read_at"] == j2["read_at"], j3
    N.fetch = lambda: (_ for _ in ()).throw(OSError(NKEY))              # any other failure: the fixed sentence, never its text
    with contextlib.redirect_stderr(io.StringIO()): r4 = c.post("/api/admin/student-names/read", json={})
    assert r4.get_json()["error"] == N.UNREACHABLE
    no_secret(r, r1, r2, r3, r4)
    names_off()

@t
def the_student_names_card_says_when_a_read_found_no_names_or_cannot_be_started():
    names_on(); N.fetch = lambda: [["Student ID", "Name"]]
    j = admin().get("/api/admin/student-names").get_json()
    assert j["set_up"] and j["names"] == 0 and j["error"] is None and j["read_at"], j       # the page warns: no names were read
    N.fetch = lambda: [["Nothing", "Here"]]; N._reset()
    j = admin().post("/api/admin/student-names/read", json={}).get_json()
    assert j["error"] == N.NO_HEADER and j["names"] == 0 and j["read_at"] is None, j
    names_off()

@t
def the_student_names_card_reports_the_clean():
    names_off(); had = store.read_json(names_clean.MARK, None); c = admin()
    try:
        if os.path.exists(names_clean.MARK): os.remove(names_clean.MARK)
        assert c.get("/api/admin/student-names").get_json()["clean"] is None
        for state in ("running", "listing"):
            store.write_json(names_clean.MARK, dict(state=state, at="1 Dec 2026, 09:00", changed=3, removed_students=1, left=[]))
            assert c.get("/api/admin/student-names").get_json()["clean"] == dict(state=state, at="1 Dec 2026, 09:00", changed=3, left=[], listed=True)
        store.write_json(names_clean.MARK, dict(state="done", at="1 Dec 2026, 09:05", changed=7, removed_students=2, left=["setup_history/a.json", 5, "x/"], listed=False))
        r = c.get("/api/admin/student-names")
        assert r.get_json()["clean"] == dict(state="done", at="1 Dec 2026, 09:05", changed=7, left=["setup_history/a.json", "x/"], listed=False), r.get_json()
        no_secret(r)
    finally:
        if had is None:
            if os.path.exists(names_clean.MARK): os.remove(names_clean.MARK)
        else: store.write_json(names_clean.MARK, had)


@t
def an_admin_sets_and_clears_an_ro():
    c = admin(); n0 = rec(NUR)["n"]
    code, j = post(c, "/api/admin/person", name=NUR, ro=DANIEL); assert code == 200 and j["ro"] == DANIEL, (code, j)
    e = accounts()[0]; assert e["what"] == "ro" and e["text"] == f"{NUR}: reporting officer {DANIEL}" and e["changes"] == [dict(name=NUR, field="ro", was=None, now=DANIEL)], e
    assert rec(NUR)["n"] == n0, "it signs nobody out"
    assert next(p for p in c.get("/api/admin/people").get_json()["people"] if p["name"] == NUR)["ro"] == DANIEL
    code, j = post(c, "/api/admin/person", name=NUR, ro=None); assert code == 200 and j["ro"] is None
    assert accounts()[0]["text"] == f"{NUR}: reporting officer taken away"

@t
def an_ro_must_be_on_the_staff_list_and_not_themselves():
    c = admin(); WHO = {"error": "Choose a reporting officer from the staff list."}
    for bad in ("Nobody Here", 7, ["x"]): assert post(c, "/api/admin/person", name=NUR, ro=bad) == (400, WHO), bad
    assert post(c, "/api/admin/person", name=NUR, ro=NUR) == (400, {"error": "Nobody is their own reporting officer."})
    P.update(lambda d: d["people"].setdefault(MARCUS, {}).update(off=True))
    try: assert post(c, "/api/admin/person", name=NUR, ro=MARCUS) == (400, WHO)
    finally: P.update(lambda d: d["people"][MARCUS].update(off=False))
    assert rec(NUR)["ro"] is None

@t
def the_officer_on_the_last_request_is_offered():
    from relief import absences as AB
    real = AB.all_records
    AB.all_records = lambda: [dict(teacher=NUR, at="2026-10-01T08:00:00", reporting_officer=RAVI), dict(teacher=NUR, at="2026-10-05T08:00:00", reporting_officer=DANIEL),
                              dict(teacher=NUR, at="2026-10-06T08:00:00", reporting_officer=""), dict(teacher=WEI, at="2026-10-06T08:00:00", reporting_officer="Gone Person")]
    try: ps = {p["name"]: p for p in admin().get("/api/admin/people").get_json()["people"]}
    finally: AB.all_records = real
    assert ps[NUR]["ro_was"] == DANIEL and ps[WEI]["ro_was"] is None and ps[GRACE]["ro_was"] is None

@t
def eas_staff_have_a_category():
    c = admin(); j = c.get("/api/admin/people").get_json(); item = lambda n: next(p for p in c.get("/api/admin/people").get_json()["people"] if p["name"] == n)
    assert j["categories"] == [["office", "Office"], ["labs", "Labs and workshops"], ["counsel", "Counsellors and SEN"], ["ops", "Operations support"]] and item(PRIYA)["category"] is None
    n0 = P.record(P.load(), PRIYA)["n"]; s, r = post(c, "/api/admin/person", name=PRIYA, category="labs")[:2]; assert s == 200 and r["category"] == "labs" and item(PRIYA)["category"] == "labs" and P.record(P.load(), PRIYA)["n"] == n0, "nobody is signed out"
    e = accounts()[0]; assert (e["what"], e["text"]) == ("category", f"{PRIYA}: category Labs and workshops"), e
    for bad in ("nope", 7, ["labs"], "Office"): assert post(c, "/api/admin/person", name=PRIYA, category=bad)[0] == 400 and item(PRIYA)["category"] == "labs", bad
    assert "category" not in next(p for p in P.listing(store.published()) if p["name"] == PRIYA), "no other page has it"
    post(c, "/api/admin/person", name=PRIYA, group="teacher"); assert item(PRIYA)["category"] is None, "for the Executive role alone"
    post(c, "/api/admin/person", name=PRIYA, group="executive"); post(c, "/api/admin/person", name=PRIYA, category=None); assert item(PRIYA)["category"] is None and accounts()[0]["text"] == f"{PRIYA}: category taken away"
    d = dict(P.blank(), people={"Old Name": dict(group="executive", category="ops"), "Odd": dict(category="zz")}); P.join(d, "Old Name", "New Name"); assert d["people"]["New Name"]["category"] == "ops" and P.record(d, "Odd")["category"] is None

print(f"{COUNT} admin tests passed")
