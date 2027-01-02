"""Plain-assert tests for signing in from the school's hub (accounts/hub.py): .venv/bin/python tests/test_hub.py"""
import os, pickle, secrets, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")}
os.environ.pop("ADMIN_RECOVERY_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", HUB_API_URL="https://hub.example/", **CODES)
sys.path.insert(0, ROOT)
import app as A, access, history as H, store  # noqa: E402
from accounts import hub as HUB, passwords as PW, people as P, rights as R  # noqa: E402
from relief import people as RP  # noqa: E402

ALICE, BEN, CORA = "Ms Alice Tan", "Mr Ben Ong", "Ms Cora Lim"
TEACHERS = [dict(name=ALICE, dept="Science"), dict(name=BEN, dept="Mathematics"), dict(name=CORA, dept="Mathematics")]
REFUSED = "The hub's sign-in did not work."

def publish():
    pub = RP.fake_pub(TEACHERS)
    pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
    pub["model"]["students"] = [dict(id="S001", name="Sam Student", cls="1A")]
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
    store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"])
    store._cache.update(stamp=None, value=None)
    views = store.published()["views"]
    for key in (("view", "committee", "/"), ("view", "teacher", None), ("view", "teacher", "/home"), ("view", "teacher", "/relief"), ("view", "student", None)):
        views[key] = "a page"

def person(name, **fields):
    def fn(d): d["people"].setdefault(name, {}).update(fields)
    P.update(fn)

def rec(name): return P.record(P.load(), name)

TOKENS = {}   # what the stand-in hub says about each token; a token works once, as the hub's does
def hub_says(url, body):
    assert url == "https://hub.example/auth/verify", url
    return TOKENS.pop(body["token"], None)
HUB._post = hub_says

def token(sub, name, role="teacher", target=HUB.TARGET, username="u", groups_=(), leads=()):
    t = secrets.token_hex(8)
    TOKENS[t] = dict(user_id=sub, name=name, username=username, role=role, target=target, groups=list(groups_), lead_depts=list(leads))
    return t

def come(sub, name, c=None, nxt="/relief", **more):
    c = c or A.app.test_client()
    return c, c.get("/login/hub", query_string=dict(token=token(sub, name, **more), next=nxt))

def kept(c):
    with c.session_transaction() as s: return dict(s)

def went(r, where): return r.status_code == 302 and r.headers["Location"].endswith(where)
def last(kind="signin"): return H.read(kinds=[kind], limit=1)[0]

COUNT = 0
def t(f):
    global COUNT
    A.limiter.fails.clear(); A.lockout.fails.clear(); TOKENS.clear(); publish()
    if os.path.exists(P.PATH): os.remove(P.PATH)
    os.environ["HUB_API_URL"] = "https://hub.example/"
    f(); COUNT += 1
    return f

@t
def a_linked_hub_user_is_signed_in_as_that_person_with_a_strong_session():
    person(ALICE, hub="hub-1", extras=dict(timetable=True, admin=True))
    c, r = come("hub-1", "ALICE TAN")
    assert went(r, "/relief"), (r.status_code, r.headers.get("Location"))
    s = kept(c)
    assert s["who"] == ALICE and s["via"] == "hub" and 0 < s["exp"] - time.time() <= HUB.SESSION
    assert "token" not in r.headers["Location"]
    e = last()
    assert e["ok"] and e["via"] == "hub" and e["who"] == ALICE
    assert c.get("/admin/hub").status_code == 200          # the admin right is a strong session's: the hub gives it
    assert {"committee", "admin"} <= R.rights(P.find(ALICE, store.published()), "hub")
    assert c.get("/api/topbar").status_code == 200

@t
def signing_out_goes_back_to_the_hub_for_who_came_from_it():
    person(ALICE, hub="hub-1")
    old = os.environ.get("HUB_URL")
    os.environ["HUB_URL"] = "https://hub.example"
    try:
        c, _ = come("hub-1", ALICE)
        r = c.get("/logout")
        assert r.status_code == 302 and r.headers["Location"] == "https://hub.example" and "who" not in kept(c), r.headers.get("Location")
        assert went(A.app.test_client().get("/logout"), "/login"), "nobody signed in, or signed in here: this app's own page"
        os.environ.pop("HUB_URL")
        c, _ = come("hub-1", ALICE)
        assert went(c.get("/logout"), "/login") and "who" not in kept(c), "no hub address set: the sign-in page as before"
    finally:
        os.environ.pop("HUB_URL", None)
        if old is not None: os.environ["HUB_URL"] = old

@t
def the_name_the_hub_gives_never_decides_who():
    person(ALICE, hub="hub-1")
    c, r = come("hub-2", ALICE)                              # another hub user who has Alice's exact name
    assert went(r, "/login/password") and "who" not in kept(c)
    assert not last()["ok"]
    assert P.load()["hub_waiting"]["hub-2"]["name"] == ALICE and rec(ALICE)["hub"] == "hub-1"

@t
def a_token_is_refused_when_the_hub_refuses_it_or_made_it_for_something_else():
    person(ALICE, hub="hub-1")
    c = A.app.test_client()
    for q in (dict(token="made-up"), dict(), dict(token=token("hub-1", ALICE, target=None)), dict(token=token("hub-1", ALICE, target="tool:abc"))):
        r = c.get("/login/hub", query_string=q)
        assert r.status_code == 401 and REFUSED in r.get_data(as_text=True) and "who" not in kept(c), q
    tk = token("hub-1", ALICE)
    assert went(c.get("/login/hub", query_string=dict(token=tk)), "/home")
    assert A.app.test_client().get("/login/hub", query_string=dict(token=tk)).status_code == 401      # spent
    HUB._post = lambda url, body: (_ for _ in ()).throw(OSError("down"))
    try: assert A.app.test_client().get("/login/hub", query_string=dict(token="x")).status_code == 401
    finally: HUB._post = hub_says

@t
def a_student_from_the_hub_sees_their_own_timetable_by_username():
    c, r = come("hub-s", "Sam Student", role="student", username=" s001 ", nxt="/admin")
    assert went(r, "/me") and kept(c) == dict(role="personal", sid="S001", _permanent=True), kept(c)
    e = last()
    assert e["ok"] and e["via"] == "hub" and e["as"] == "A student" and e["who"] is None
    assert went(c.get("/home"), "/login") and c.get("/api/topbar").status_code == 200       # their own timetable and nothing else
    for user in ("S999", "", "S001x"):
        c, r = come("hub-s", "Sam Student", role="student", username=user)
        assert r.status_code == 404 and kept(c) == {}, user
    assert not last()["ok"] and last()["as"] == "A student"

@t
def a_student_never_takes_a_staff_link_whatever_their_name_or_id():
    person(ALICE, hub="hub-1", extras=dict(timetable=True, admin=True))
    c, r = come("hub-1", ALICE, role="student", username="S001")      # the staff link's own hub id, as a student
    assert went(r, "/me") and "who" not in kept(c) and kept(c)["role"] == "personal"
    c, r = come("hub-1", ALICE, role="student", username=ALICE)
    assert r.status_code == 404 and kept(c) == {}
    c, r = come("hub-x", "Sam Student", role="teacher", username="S001")   # a member of staff whose username is a Student ID gets no student's page
    assert went(r, "/login/password") and "sid" not in kept(c)

@t
def next_is_a_path_on_this_site_only():
    person(ALICE, hub="hub-1")
    for nxt, where in (("https://evil.example/x", "/home"), ("//evil.example", "/home"), ("/\\evil", "/home"), ("/", "/"), ("/login", "/home"),
                       (None, "/home"), ("/exams", "/exams"), ("/timetable?x=1", "/timetable?x=1")):
        c, r = come("hub-1", ALICE, nxt=nxt)
        assert r.status_code == 302 and r.headers["Location"] == where, (nxt, r.headers.get("Location"))

@t
def a_password_sign_in_right_after_arriving_makes_the_link():
    pw = secrets.token_hex(8)
    person(BEN, username="ben", pw=PW.hash_pw(pw))
    c, r = come("hub-9", "Ben Ong", nxt="/exams")
    assert went(r, "/login/password")
    assert "not linked to this app yet" in c.get("/login/password").get_data(as_text=True)
    assert c.post("/login/password", data=dict(username="ben", password="wrong-" + pw)).status_code == 401 and rec(BEN)["hub"] is None
    r = c.post("/login/password", data=dict(username="ben", password=pw))
    assert went(r, "/login/hub/link") and rec(BEN)["hub"] is None          # the password alone links nothing
    html = c.get("/login/hub/link").get_data(as_text=True)
    assert "<b>Ben Ong</b>" in html and f"<b>{BEN}</b>" in html and "hub username u" in html      # the question names both
    r = c.post("/login/hub/link", data=dict(link="yes"))
    assert went(r, "/exams") and rec(BEN)["hub"] == "hub-9" and "hub-9" not in P.load()["hub_waiting"]
    assert kept(c)["via"] == "password" and "hub_link" not in kept(c)
    assert last("account")["what"] == "hub-link"
    c2, r = come("hub-9", "Ben Ong")
    assert went(r, "/relief") and kept(c2)["who"] == BEN and kept(c2)["via"] == "hub"

@t
def a_personal_code_never_makes_the_link_and_the_wait_ends():
    pw = secrets.token_hex(8)
    person(BEN, username="ben", pw=PW.hash_pw(pw))
    c, _ = come("hub-9", "Ben Ong")
    assert went(c.post("/login", data=dict(code=access.staff_code(BEN))), "/home") and rec(BEN)["hub"] is None
    c, _ = come("hub-9", "Ben Ong")
    with c.session_transaction() as s: s["hub_link"] = dict(s["hub_link"], until=time.time() - 1)
    assert went(c.post("/login/password", data=dict(username="ben", password=pw)), "/home") and rec(BEN)["hub"] is None
    assert went(c.get("/login/hub/link"), "/home") and went(c.post("/login/hub/link", data=dict(link="yes")), "/home") and rec(BEN)["hub"] is None

@t
def a_hub_link_someone_sent_never_links_by_the_password_alone():
    """Ben sends Cora, an admin, a hub link of his own. Whatever Cora types, her record is hers until she says Yes to Ben's name"""
    pw = secrets.token_hex(8)
    person(CORA, username="cora", pw=PW.hash_pw(pw), extras=dict(timetable=True, admin=True))
    c = A.app.test_client()
    assert went(c.post("/login/password", data=dict(username="cora", password=pw)), "/home")
    _, r = come("hub-ben", "Mr Ben Ong", c=c)
    assert went(r, "/login/hub/link") and kept(c)["who"] == CORA           # she is not signed out by the link
    assert "<b>Mr Ben Ong</b>" in c.get("/login/hub/link").get_data(as_text=True)
    assert went(c.post("/login/hub/link", data=dict(link="no")), "/home") and rec(CORA)["hub"] is None and "hub_link" not in kept(c)
    assert went(c.post("/login/hub/link", data=dict(link="yes")), "/home") and rec(CORA)["hub"] is None      # the question is gone with the No
    c = A.app.test_client()                                                 # signed out when the link arrives: the password page, then the question
    come("hub-ben", "Mr Ben Ong", c=c)
    assert went(c.post("/login/password", data=dict(username="cora", password=pw)), "/login/hub/link") and rec(CORA)["hub"] is None
    assert c.get("/home").status_code == 200 and rec(CORA)["hub"] is None
    code = A.app.test_client(); code.post("/login", data=dict(code=access.staff_code(BEN)))
    come("hub-ben", "Mr Ben Ong", c=code)
    assert went(code.post("/login/hub/link", data=dict(link="yes")), "/home") and rec(BEN)["hub"] is None    # a code session is never asked

@t
def ten_refused_tokens_from_an_address_wait():
    c = A.app.test_client()
    for _ in range(10): assert c.get("/login/hub", query_string=dict(token="made-up")).status_code == 401
    person(ALICE, hub="hub-1")
    assert come("hub-1", ALICE, c=c)[1].status_code == 429 and "who" not in kept(c)

@t
def one_hub_user_one_person():
    pw = secrets.token_hex(8)
    person(ALICE, hub="hub-1")
    person(BEN, username="ben", pw=PW.hash_pw(pw), hub="hub-2")
    c = A.app.test_client()
    with c.session_transaction() as s: s["hub_link"] = dict(sub="hub-1", name="x", next="/home", until=time.time() + 60)
    assert went(c.post("/login/password", data=dict(username="ben", password=pw)), "/login/hub/link")
    assert c.post("/login/hub/link", data=dict(link="yes")).status_code == 409
    assert rec(BEN)["hub"] == "hub-2" and rec(ALICE)["hub"] == "hub-1"

@t
def a_session_ends_with_the_link_the_switch_the_sign_out_number_and_the_clock():
    for end in ("unlink", "off", "n", "exp", "env"):
        person(ALICE, hub="hub-1", off=False)
        c, r = come("hub-1", ALICE)
        assert c.get("/home").status_code == 200, end
        if end == "unlink": P.update(lambda d: HUB.unlink(d, ALICE))
        if end == "off": person(ALICE, off=True)
        if end == "n": person(ALICE, n=rec(ALICE)["n"] + 1)
        if end == "exp":
            with c.session_transaction() as s: s["exp"] = time.time() - 1
        if end == "env": os.environ["HUB_API_URL"] = ""
        assert went(c.get("/home"), "/login"), end
        os.environ["HUB_API_URL"] = "https://hub.example/"
    person(ALICE, off=True)
    assert come("hub-1", ALICE)[1].status_code == 403

@t
def off_without_the_address():
    person(ALICE, hub="hub-1")
    os.environ["HUB_API_URL"] = ""
    c, r = come("hub-1", ALICE)
    assert went(r, "/login") and "who" not in kept(c)

@t
def the_admin_links_forgets_and_unlinks():
    pw = secrets.token_hex(8)
    person(CORA, username="cora", pw=PW.hash_pw(pw), extras=dict(timetable=True, admin=True))
    come("hub-1", "ms alice  tan"); come("hub-7", "Somebody Else")
    a = A.app.test_client()
    assert went(a.post("/login/password", data=dict(username="cora", password=pw)), "/home")
    html = a.get("/admin/hub").get_data(as_text=True)
    assert f'<option value="{ALICE}" selected>' in html and "Somebody Else" in html      # the same name is offered, never linked by itself
    assert rec(ALICE)["hub"] is None
    assert a.post("/admin/hub", data=dict(do="link", sub="hub-1", name="Nobody")).status_code == 400
    assert a.post("/admin/hub", data=dict(do="link", sub="not-waiting", name=ALICE)).status_code == 400
    assert went(a.post("/admin/hub", data=dict(do="link", sub="hub-1", name=ALICE)), "/admin/hub") and rec(ALICE)["hub"] == "hub-1"
    assert '<input type="hidden" name="do"' not in html                    # the button pressed says what to do: nothing hidden says it first
    assert went(a.post("/admin/hub", data=dict(sub="hub-7", name="", do="forget")), "/admin/hub") and P.load()["hub_waiting"] == {}
    c, r = come("hub-1", "Alice")
    assert went(r, "/relief")
    assert went(a.post("/admin/hub", data=dict(do="unlink", name=ALICE)), "/admin/hub") and rec(ALICE)["hub"] is None
    assert went(c.get("/home"), "/login")                    # unlinking signs the person out
    t_ = A.app.test_client(); t_.post("/login", data=dict(code=access.staff_code(BEN)))
    assert t_.get("/admin/hub").status_code in (302, 403) and t_.post("/admin/hub", data=dict(do="link", sub="x", name=BEN)).status_code in (302, 401, 403)

@t
def the_admin_links_many_at_once():
    pw = secrets.token_hex(8)
    person(CORA, username="cora", pw=PW.hash_pw(pw), extras=dict(timetable=True, admin=True))
    person(BEN, hub="hub-ben")
    come("hub-a", "Somebody waiting")
    a = A.app.test_client()
    assert went(a.post("/login/password", data=dict(username="cora", password=pw)), "/home")
    assert HUB.pairs("hub-a, Ms  Alice Tan\n\nhub-b\tBen\nno comma here\n,x\nbad id, y") == ([("hub-a", "Ms Alice Tan"), ("hub-b", "Ben")], ["no comma here", ",x", "bad id, y"])
    assert a.post("/admin/hub", data=dict(do="many", pairs="nothing to read")).status_code == 400
    lines = f"hub-a,{ALICE}\nhub-ben,{BEN}\nhub-x,Nobody Here\nhub-ben,{CORA}\nhub-z\t{BEN}\njunk"
    r = a.post("/admin/hub", data=dict(do="many", pairs=lines)); html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Linked 1." in html and "Already linked: 1." in html, html[-900:]
    assert "Left out: Nobody Here (not on the staff list)" in html and f"Left out: {CORA} (" in html and f"Left out: {BEN} (" in html and "Not read: junk" in html
    assert rec(ALICE)["hub"] == "hub-a" and rec(BEN)["hub"] == "hub-ben" and rec(CORA)["hub"] is None
    assert "hub-a" not in P.load()["hub_waiting"], "a waiting hub user that is linked stops waiting"
    c, r = come("hub-a", "anything")
    assert went(r, "/home") or r.status_code == 302 and "/login" not in r.headers["Location"]
    t_ = A.app.test_client(); t_.post("/login", data=dict(code=access.staff_code(BEN)))
    assert t_.post("/admin/hub", data=dict(do="many", pairs=f"hub-q,{CORA}")).status_code in (302, 401, 403) and rec(CORA)["hub"] is None

@t
def a_rename_carries_the_link_and_the_file_keeps_it():
    person(ALICE, hub="hub-1")
    P.update(lambda d: P.join(d, ALICE, "Mrs Alice Lee"))
    assert rec("Mrs Alice Lee")["hub"] == "hub-1" and HUB.linked(P.load(), "hub-1") == "Mrs Alice Lee"
    person(BEN, hub="hub-2")
    try: P.update(lambda d: P.join(d, CORA, BEN))
    except ValueError: pass
    else: raise AssertionError("a record with a hub link was joined over")


import datetime  # noqa: E402
TODAY = datetime.date(2026, 12, 19)
def hub_user(role="teacher", groups=(), leads=()):
    return dict(sub="h", name="n", username="u", role=role, groups=list(groups), lead_depts=list(leads))
def made(user, last_admin=False, **fields):
    person(ALICE, **fields)
    return HUB.roles(user, rec(ALICE), ["Science", "Mathematics", "English Language"], TODAY, last_admin)

@t
def the_hub_s_role_and_groups_make_the_record():
    w = made(hub_user("school_leader"))
    assert w["group"] == "leader" and w["extras"] == dict(timetable=False, admin=False, relief=False, exams=None, events=None)
    w = made(hub_user("teacher", leads=["  science ", "Aesthetics"]))          # a hub department step 4 does not have is left out
    assert w["group"] == "hod" and w["depts"] == ["Science"]
    w = made(hub_user("smc"), group="sh", depts=["Mathematics"])                # an SH stays an SH; with no hub department theirs stay
    assert w["group"] == "sh" and w["depts"] == ["Mathematics"]
    assert made(hub_user("executive"), group="hod")["group"] == "executive"
    w = made(hub_user("teacher", groups=["timetable-team", "relief", "exam-committee", "dept-science"]), group="leader")
    assert w["group"] == "teacher" and w["extras"] == dict(timetable=True, admin=False, relief=True, exams="2027-01-18", events=None)
    w = made(hub_user("admin"), group="teacher")                                 # a hub administrator: the committee and Admin, the group as it was
    assert w["group"] == "teacher" and w["extras"]["timetable"] and w["extras"]["admin"]
    w = made(hub_user("teacher"), group="teacher", extras=dict(timetable=True, admin=True, relief=True, exams="2027-06-01", events="2027-06-01"))
    assert w["extras"] == dict(timetable=False, admin=False, relief=False, exams=None, events=None)      # the hub takes away what it does not give
    w = made(hub_user("teacher"), last_admin=True, extras=dict(timetable=True, admin=True))
    assert w["extras"]["admin"] and w["extras"]["timetable"]                     # the only admin here stays one
    assert made(hub_user("teacher", groups=["events-committee"]), extras=dict(events="2027-01-10"))["extras"]["events"] == "2027-01-10"   # 14 days or more left: not rewritten
    assert made(hub_user("teacher", groups=["events-committee"]), extras=dict(events="2026-12-25"))["extras"]["events"] == "2027-01-18"

@t
def roles_are_set_at_a_hub_sign_in_only_when_switched_on():
    person(ALICE, hub="hub-1", group="teacher", extras=dict(options=True))
    person(BEN, username="ben", pw=PW.hash_pw("x" * 12), extras=dict(timetable=True, admin=True))      # another admin, so Alice is not the last
    come("hub-1", ALICE, groups_=["timetable-team"])
    assert rec(ALICE)["extras"]["timetable"] is False                            # HUB_ROLES is not on: the hub says who, not what
    os.environ["HUB_ROLES"] = "on"
    try:
        c, r = come("hub-1", ALICE, groups_=["timetable-team", "relief"], role="school_leader")
        assert went(r, "/relief")
        a = rec(ALICE)
        assert a["group"] == "leader" and a["extras"]["timetable"] and a["extras"]["relief"] and a["extras"]["options"] is True
        e = last("account")
        assert e["what"] == "hub-roles" and e["via"] == "app" and {x["field"] for x in e["changes"]} == {"group", "timetable", "relief"}
        assert "committee" in R.rights(P.find(ALICE, store.published()), "hub")
        n = len(H.read(kinds=["account"], limit=50))
        come("hub-1", ALICE, groups_=["timetable-team", "relief"], role="school_leader")
        assert len(H.read(kinds=["account"], limit=50)) == n                     # nothing changed: nothing recorded
        come("hub-1", ALICE, role="teacher")
        a = rec(ALICE)
        assert a["group"] == "teacher" and not a["extras"]["timetable"] and not a["extras"]["relief"] and a["hub"] == "hub-1"
    finally: os.environ.pop("HUB_ROLES", None)

SITE = "https://thehub.example"
def with_site(value, f):
    """f() while HUB_URL is value (None: not set)"""
    os.environ.pop("HUB_URL", None)
    if value is not None: os.environ["HUB_URL"] = value
    try: return f()
    finally: os.environ.pop("HUB_URL", None)

@t
def the_sign_in_page_has_a_way_in_from_the_hub_once_its_address_is_set():
    c = A.app.test_client()
    assert "Open from" not in with_site(None, lambda: c.get("/login").get_data(as_text=True))
    page = with_site(SITE, lambda: c.get("/login").get_data(as_text=True))
    assert f'href="{SITE}/go/timetable?to=%2Fhome">Open from the hub' in page, page[-900:]
    os.environ["HUB_NAME"] = "  the <b>Innovation</b>  Hub "
    try: page = with_site(SITE, lambda: c.get("/student").get_data(as_text=True))
    finally: os.environ.pop("HUB_NAME", None)
    assert "Open from the &lt;b&gt;Innovation&lt;/b&gt; Hub" in page and "<b>Innovation" not in page, page[-900:]

@t
def a_telegram_button_goes_through_the_open_address_only_while_the_hub_has_one():
    old = "https://tt.example/relief#covering"
    for site in (None, "", "thehub.example", "http://thehub.example", "https://", "https://a b", "https://thehub.example/x", "https://u:p@thehub.example", "https://[x"):
        assert with_site(site, lambda: HUB.through(old)) == old, site
    f = lambda u: with_site(SITE + "/", lambda: HUB.through(u))
    assert f(old) == "https://tt.example/relief/open/covering"
    assert f("https://relief.example/relief#mine") == "https://relief.example/relief/open/mine"
    assert f("https://tt.example/relief?week=2026-10-12#summary") == "https://tt.example/relief/open/summary?week=2026-10-12"
    for u in ("https://tt.example/relief", "https://tt.example/relief#nothing", "https://t.me/bot?start=x", "https://tt.example/relief/open/covering"): assert f(u) == u, u
    os.environ["HUB_API_URL"] = ""
    assert f(old) == old                                       # hub sign-in is off: the hub could sign nobody in here

@t
def the_open_address_goes_straight_in_for_someone_signed_in():
    person(ALICE, hub="hub-1")
    c, _ = come("hub-1", ALICE)
    for site in (None, SITE):
        for tab in HUB.TABS: assert with_site(site, lambda: went(c.get("/relief/open/" + tab), "/relief#" + tab)), tab
        assert with_site(site, lambda: went(c.get("/relief/open/summary?week=2026-10-12"), "/relief?week=2026-10-12#summary"))
    for week in ("x", "2026-13-01", "2026-10-12&a=b", "//evil.example"):
        assert went(c.get("/relief/open/summary", query_string=dict(week=week)), "/relief#summary"), week
    assert c.get("/relief/open/nothing").status_code == 404

@t
def the_open_address_sends_everyone_else_through_the_hub_and_back_to_the_same_tab():
    person(ALICE, hub="hub-1")
    c = A.app.test_client()
    r = with_site(SITE, lambda: c.get("/relief/open/covering"))
    assert r.status_code == 302 and r.headers["Location"] == SITE + "/go/timetable?to=%2Frelief%23covering", r.headers.get("Location")
    r = with_site(SITE, lambda: c.get("/relief/open/summary?week=2026-10-12"))
    assert r.headers["Location"] == SITE + "/go/timetable?to=%2Frelief%3Fweek%3D2026-10-12%23summary"
    c, r = come("hub-1", ALICE, c, nxt="/relief#covering")      # what the hub then opens: the tab is kept
    assert went(r, "/relief#covering")
    c, r = come("hub-9", "Alice T", nxt="/relief#covering")     # not linked yet: the tab waits for the link
    assert went(r, "/login/password") and kept(c)["hub_link"]["next"] == "/relief#covering"
    shared = A.app.test_client(); shared.post("/login", data=dict(code=CODES["COMMITTEE_CODE"]))
    assert with_site(SITE, lambda: shared.get("/relief/open/today")).headers["Location"].startswith(SITE)   # nobody by name: relief is a person's

@t
def the_open_address_without_the_hub_is_the_relief_page_as_before():
    c = A.app.test_client()
    assert went(c.get("/relief/open/covering"), "/relief#covering") and went(c.get("/relief"), "/login")

print(f"{COUNT} hub sign-in tests passed")
