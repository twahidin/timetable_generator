"""Plain-assert tests for the top bar's server answer, GET /api/topbar: .venv/bin/python tests/test_topbar.py"""
import contextlib, datetime, io, hashlib, html, itertools, json, os, pickle, re, secrets, sys, tempfile, time, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TYPED_REQUEST_MODEL", "AI_MODEL", "TELEGRAM_BOT_TOKEN", "SCHOOL_NAME"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import app as A, history as H, store, sync  # noqa: E402
from accounts import passwords as PW, people as P, rights as R  # noqa: E402
from relief import links as TL, people as RP, tg, tgdb  # noqa: E402
from ttgen.samples import secondary  # noqa: E402

def no_network(*a, **k): raise AssertionError("a test reached the network")
tg._send = no_network
from plan import ai as _plan_ai  # noqa: E402
def _no_real_client(): raise AssertionError("a test tried to build the real AI client")
_plan_ai._client = _no_real_client

AGAIN = {"error": "Please sign in again."}
GREY = "Sign in with your password to open this."
TOMORROW = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
YESTERDAY = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()

# made-up people: four on the published timetable, four added by name
TINA, HAL, RIA, ELI = "Ms Tina Teo", "Mr Hal Ong", "Ms Ria Tan", "Mr Eli Ng"
CORA, ADA, LEE, EVE = "Ms Cora Lim", "Ms Ada Koh", "Mr Lee Chua", "Mdm Eve Sim"
MAX = "Mr Max Ho"   # a teacher added by name whose Exam committee tick ended yesterday
KEN = "Mr Ken Loh"   # a teacher added by name on the Events committee only
TEACHERS = [dict(name=TINA, dept="SC"), dict(name=HAL, dept="SC", role="HOD"), dict(name=RIA, dept="MA"), dict(name=ELI, dept="EL")]
PW_HASH = PW.hash_pw(secrets.token_hex(8))   # a password session ends when its record holds no password
RECORDS = {HAL: dict(group="hod", depts=["SC", "MA"], username="hal.ong", pw=PW_HASH),
           RIA: dict(extras=dict(relief=True, exams=None, admin=False)),
           ELI: dict(extras=dict(relief=False, exams=TOMORROW, events=None, admin=False)),   # events=None: a record with only an exams date reads as both ticks
           CORA: dict(group="executive", added=True, username="cora.lim", pw=PW_HASH, extras=dict(timetable=True, relief=False, exams=None, admin=False)),
           ADA: dict(group="committee", added=True, username="ada.koh", pw=PW_HASH, extras=dict(relief=False, exams=None, admin=True)),   # the old shape: still an admin
           LEE: dict(group="leader", added=True, username="lee.chua", pw=PW_HASH),
           EVE: dict(group="executive", added=True),
           MAX: dict(group="teacher", added=True, extras=dict(relief=False, exams=YESTERDAY, events=None, admin=False)),
           KEN: dict(group="teacher", added=True, extras=dict(relief=False, exams=None, events=TOMORROW, admin=False))}

def publish():
    """what store.published() reads: a fake school with the teachers, one class and one student"""
    pub = RP.fake_pub(TEACHERS)
    pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
    pub["model"].update(classes=[dict(name="1A", level="Sec 1")], class_ix={}, teacher_ix={}, room_ix={}, students=[dict(id="S001", name="Sam Student", cls="1A")])
    pub["model"]["school"]["timetable"] = "2027 Timetable"
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
    store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"])
    store._cache.update(stamp=None, value=None)
    views = store.published()["views"]   # the pages already made, so no page is rendered from the fake model
    for mode, home in itertools.product(("committee", "teacher", "student"), (None, "/", "/home", "/relief")):
        views[("view", mode, home)] = f"the {mode} page {home}"

publish()
P.update(lambda d: [d["people"].setdefault(n, {}).update(r) for n, r in RECORDS.items()])

def person(name, via):
    s = dict(who=name, via=via, n=0)
    if via == "password": s["exp"] = time.time() + 3600
    return s

BASE = {"timetable", "files", "relief"}
# every kind of session, and the rights it must hold (worked out here by hand, not by the app)
KINDS = {
    "nobody": ({}, set()),
    "shared committee": (dict(role="committee"), {"committee", "setup", "timetable", "files", "history", "codes", "relief.settings", "relief.save"}),
    "shared head": (dict(role="head"), {"setup", "timetable", "files"}),
    "shared teacher": (dict(role="teacher"), {"timetable", "files"}),
    "shared student": (dict(role="student"), {"timetable"}),
    "personal student": (dict(role="personal", sid="S001"), {"own"}),
    "committee by password": (person(CORA, "password"), BASE | {"codes.look", "relief.settings", "relief.save", "committee", "setup", "history", "codes", "history.own"}),
    "committee by code": (person(CORA, "code"), BASE | {"codes.look", "relief.settings", "relief.save", "history.own"}),
    "hod by password": (person(HAL, "password"), BASE | {"codes.look", "staff.reset", "relief.plan", "relief.settings", "setup", "history.dept", "history.own"}),
    "hod by code": (person(HAL, "code"), BASE | {"codes.look", "relief.plan", "relief.settings", "history.own"}),
    "leader by password": (person(LEE, "password"), BASE | {"codes.look", "relief.plan", "relief.settings", "history.own"}),
    "teacher by code": (person(TINA, "code"), BASE | {"codes.look", "history.own"}),
    "executive by code": (person(EVE, "code"), {"codes.look", "timetable", "files", "history.own"}),
    "teacher on the relief team": (person(RIA, "code"), BASE | {"codes.look", "relief.plan", "relief.settings", "relief.save", "relief.team", "history.own"}),
    "teacher on exams until tomorrow": (person(ELI, "code"), BASE | {"codes.look", "exams", "history.own"}),
    "teacher on events until tomorrow": (person(KEN, "code"), BASE | {"codes.look", "events", "history.own"}),
    "teacher whose exams ended yesterday": (person(MAX, "code"), BASE | {"codes.look", "history.own"}),
    "admin by password": (person(ADA, "password"), BASE | {"codes.look", "relief.settings", "relief.save", "committee", "setup", "history", "codes", "admin", "history.own"}),
    "admin by code": (person(ADA, "code"), BASE | {"codes.look", "relief.settings", "relief.save", "history.own"}),
    "relief stage 1 session": (dict(role="staff", who=TINA), BASE | {"codes.look", "history.own"}),
}

def client(keys):
    c = A.app.test_client()
    if keys:
        with c.session_transaction() as s: s.update(keys)
    return c

def kept(c):
    with c.session_transaction() as s: return dict(s)

def to_login(r): return r.status_code == 302 and urllib.parse.urlsplit(r.headers["Location"]).path == "/login"

def went(r, where): return r.status_code == 302 and urllib.parse.urlsplit(r.headers["Location"]).path == where

def by_guard(r):
    """the guard's refusal: 401 or 403 with its one sentence on the API, or a redirect to the sign-in page"""
    return (r.status_code in (401, 403) and r.get_json(silent=True) == AGAIN) or to_login(r)

def unpublish():
    p = os.path.join(store.PUB, "meta.json")
    if os.path.exists(p): os.remove(p)
    store._cache.update(stamp=None, value=None)

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

TILE_KEYS = {"Committee page": "committee", "Timetables": "timetable", "Relief": "relief", "Student codes": "codes", "Reset a password": "reset",
             "Exam timetable": "exams", "My exam and event duties": "exams", "Special timetable": "specials", "Timetable options": "options", "Exam planner": "plan", "Admin": "admin", "History": "history"}
MORE_KEYS = ["codes", "reset", "options"]

def answer(kind):
    r = client(KINDS[kind][0]).get("/api/topbar")
    assert r.status_code == 200, (kind, r.status_code, r.get_data(as_text=True)[:200])
    assert r.headers["Cache-Control"] == "no-store", kind
    return r.get_json()

def keys(items): return [i["key"] for i in items]

def every_item(a):
    return list(a["tabs"]) + list(a["more"]) + [p for pages in a["subs"].values() for p in pages]

def tiles_of(kind):
    html_ = client(KINDS[kind][0]).get("/home").get_data(as_text=True)
    return [(TILE_KEYS[title], bool(off), href) for off, href, title in re.findall(r'<a class="tile( off)?" href="([^"]+)"><b>([^<]+)</b>', html_)]

def with_plan(on):
    A.plan_ai.enabled = lambda: on

@t
def bar_matches_home():
    for kind, (keys_, have) in KINDS.items():
        if "timetable" not in have or not keys_.get("who"): continue
        for ai in (False, True):
            real = A.plan_ai.enabled
            with_plan(ai)
            try:
                got = tiles_of(kind)
                if len(got) == 1 and not got[0][1]: continue    # one tile: Home opens it at once
                a = answer(kind)
            finally: A.plan_ai.enabled = real
            tile_keys = [k for k, _, _ in got if k != "plan"]
            assert a["tabs"][0]["key"] == "home" and a["home"] == "/home", kind
            assert keys(a["tabs"][1:]) + keys(a["more"]) == [k for k in tile_keys if k not in MORE_KEYS] + [k for k in tile_keys if k in MORE_KEYS], (kind, tile_keys, a["tabs"], a["more"])
            assert ("plan" in [k for k, _, _ in got]) == ("plan" in keys(a["subs"]["exams"])), (kind, ai)
            off = sorted(k for k, o, _ in got if o)
            assert sorted(i["key"] for i in a["tabs"] + a["more"] if i["grey"]) == off, (kind, off)
            for i in a["tabs"] + a["more"]:
                if i["grey"]: assert i["href"] == "/login/password" and i["grey"] == GREY, (kind, i)

@t
def every_link_opens():
    from ttgen import export as E
    real, real_page = A.plan_ai.enabled, E.render_html
    E.render_html = lambda *a, **k: "a page"      # this is about the links: no page is made from the fake school
    try:
        for ai in (False, True):
            with_plan(ai)
            for kind, (keys_, _) in KINDS.items():
                if kind == "nobody": continue
                c = client(keys_)
                for i in every_item(answer(kind)):
                    if i.get("grey"): continue
                    r = c.get(i["href"])
                    assert r.status_code == 200, (kind, ai, i, r.status_code, r.headers.get("Location"))
                    r.close()
    finally: A.plan_ai.enabled, E.render_html = real, real_page

@t
def answer_for_each_kind():
    a = answer("shared committee")
    assert a["home"] is None and keys(a["tabs"]) == ["committee", "timetable", "relief", "exams", "specials", "history"] and keys(a["more"]) == ["options"], a["tabs"]
    assert a["tabs"][2]["href"] == "/relief/settings" and a["me"] is None and a["badge"] == "Shared committee code" and keys(a["subs"]["relief"]) == ["rsettings"], a
    assert keys(answer("shared head")["tabs"]) == ["committee", "timetable"]
    for kind in ("shared teacher", "shared student"):
        a = answer(kind); assert keys(a["tabs"]) == ["timetable"] and a["tabs"][0]["label"] == "Timetable" and a["badge"] == "Shared " + kind.split()[1] + " code", (kind, a)
    a = answer("personal student")
    assert a["tabs"] == [dict(key="timetable", label="Your timetable", href="/me", grey=None)] and a["badge"] == "Student" and a["me"] is None and a["home"] is None, a
    a = answer("admin by password")
    assert keys(a["tabs"]) == ["home", "committee", "timetable", "relief", "exams", "specials", "admin", "history"] and keys(a["more"]) == ["codes", "options"], a
    assert [i["label"] for i in a["tabs"]] == ["Home", "Timetable Committee", "Timetable", "Relief", "Exam Timetable", "Special Timetable", "Admin", "History"], a["tabs"]
    assert keys(a["subs"]["relief"]) == ["relief", "rsettings"] and keys(a["subs"]["exams"]) == ["exams", "plan", "esettings"], a["subs"]
    me = a["me"]
    assert me["name"] == ADA and me["initials"] == "AK" and me["password"] is True and me["via"] == "Signed in with your password", me
    assert me["line"] == A._group_label(P.find(ADA, store.published(), P.load())) and a["badge"] is None and a["home"] == "/home", me
    a = answer("hod by code")
    assert [i["grey"] for i in a["tabs"] if i["key"] == "committee"] == [GREY] and a["me"]["password"] is False and a["me"]["via"] == "Signed in with your code", a
    a = answer("teacher whose exams ended yesterday")
    assert [i["label"] for i in a["tabs"] if i["key"] == "exams"] == ["Exam duties"] and a["subs"]["exams"] == [], a
    a = answer("teacher on exams until tomorrow")
    assert [i["label"] for i in a["tabs"] if i["key"] == "exams"] == ["Exam Timetable"] and keys(a["subs"]["exams"]) == ["exams", "plan", "esettings"], a
    a = answer("teacher on events until tomorrow")
    assert [i["label"] for i in a["tabs"] if i["key"] == "exams"] == ["Exam duties"] and a["subs"]["exams"] == [], a
    for kind in KINDS:
        if kind == "nobody": continue
        want = {"exams": 0} if kind in ("shared committee", "committee by password", "admin by password") else {"specials": 0} if kind == "teacher on events until tomorrow" else None   # the committee counts exams, the Events committee right special timetables; the exam committee alone counts neither
        assert answer(kind)["waiting"] == want, (kind, answer(kind)["waiting"])
        assert answer(kind)["school"], kind

@t
def special_timetable_has_its_own_tab():
    """a teacher makes special timetables, so whoever may open /specials has a tab that leads there: the switch under a page's
    title is drawn only for two or more pages, so a page found there alone had no link at all for a teacher"""
    for kind, (keys_, _) in KINDS.items():
        if kind == "nobody": continue
        r = client(keys_).get("/specials"); may = r.status_code == 200; r.close()
        a = answer(kind)
        got = [(i["label"], i["href"], i["grey"]) for i in a["tabs"] if i["key"] == "specials"]
        assert got == ([("Special Timetable", "/specials", None)] if may else []), (kind, may, got)
        assert may == (bool(keys_.get("who")) or kind == "shared committee"), (kind, may)
        assert "specials" not in keys(a["subs"]["exams"]) and "specials" not in a["subs"], (kind, a["subs"])

@t
def special_timetable_tile_says_until_for_the_events_committee_only():
    """the Special timetable tile's line is the Events committee tick's last day; the exam committee's tick does not write it"""
    d = datetime.date.fromisoformat(TOMORROW)
    line = lambda kind: re.search(r'<b>Special timetable</b>(.*?)</a>', client(KINDS[kind][0]).get("/home").get_data(as_text=True), re.S).group(1)
    assert f"Until {d.day} {d.strftime('%b %Y')}" in line("teacher on events until tomorrow"), line("teacher on events until tomorrow")
    for kind in ("teacher on exams until tomorrow", "teacher by code", "teacher whose exams ended yesterday"): assert "Until" not in line(kind), (kind, line(kind))

@t
def the_exams_switch():
    subs = lambda kind: [(i["key"], i["label"], i["href"]) for i in answer(kind)["subs"]["exams"]]
    for kind in ("teacher by code", "hod by password", "shared student", "shared teacher", "personal student"): assert subs(kind) == [], (kind, subs(kind))
    real = A.plan_ai.enabled
    try:
        for ai in (False, True):
            with_plan(ai)
            want = [("exams", "Exam timetable", "/exams"), ("plan", "Exam planner", "/plan")] + [("esettings", "Exam settings", "/exams/settings")]
            for kind in ("admin by password", "shared committee", "teacher on exams until tomorrow"): assert subs(kind) == want, (ai, kind, subs(kind))
    finally: A.plan_ai.enabled = real

@t
def each_page_says_what_it_is():
    c = client(KINDS["admin by password"][0])
    for path, title in (("/exams", "Exam timetable"), ("/specials", "Special timetable")):
        r = c.get(path); h = r.get_data(as_text=True); r.close()
        assert f"<title>{title}</title>" in h and f'id="title">{title}</h1>' in h and "Exams and special timetables" not in h, (path, h[:900])
    r = c.get("/plan"); h = r.get_data(as_text=True); r.close(); assert "<title>Exam planner</title>" in h and 'class="tb-title">Exam planner</h1>' in h, h[:900]

@t
def initials():
    for name, want in (("Ms Ada Koh", "AK"), ("Mdm Eve Sim", "ES"), ("Dr. Lee", "L"), ("Cher", "C"), ("", "?")):
        assert A._initials(name) == want, (name, A._initials(name))

@contextlib.contextmanager
def store_specials(*saved):
    """the special timetables the bar counts, for the time being"""
    real, seen = (A.special_files.all_saved, A.special_files.stamp), dict(A._specials_waiting_seen)
    A.special_files.all_saved, A.special_files.stamp = lambda: list(saved), lambda: ("made up", len(saved))
    try: yield
    finally:
        A.special_files.all_saved, A.special_files.stamp = real
        A._specials_waiting_seen.clear(); A._specials_waiting_seen.update(seen)

@t
def waiting_count():
    real, asked = A.exams_schedules.listing, []
    try:
        def rows(*a, **k):
            asked.append(k.get("kinds", a[2] if len(a) > 2 else None))
            return [dict(status="waiting"), dict(status="changes"), dict(status="approved"), dict(status="draft")]
        A.exams_schedules.listing = rows
        assert answer("committee by password")["waiting"] == {"exams": 2}
        was = P.load()["people"][CORA]["extras"].get("events")
        P.update(lambda d: d["people"][CORA]["extras"].update(events=TOMORROW))
        try:     # both rights: each tab has its own count
            with store_specials(dict(status="waiting"), dict(status="changes"), dict(status="draft"), dict(status="approved"), dict(status="waiting")):
                assert answer("committee by password")["waiting"] == {"exams": 2, "specials": 3}
        finally: P.update(lambda d: d["people"][CORA]["extras"].update(events=was))
        assert asked and all(k is not None and "event" in k for k in asked), asked    # the lead's waiting count takes in events too
        def boom(*a, **k): raise RuntimeError("no")
        A.exams_schedules.listing = boom
        with contextlib.redirect_stderr(io.StringIO()) as err: assert answer("committee by password")["waiting"] is None
        assert "could not count" in err.getvalue()
    finally: A.exams_schedules.listing = real

@t
def nothing_published():
    from ttgen import export as E
    real_page, E.render_html = E.render_html, lambda *a, **k: "a page"
    unpublish()
    try:
        for kind, (keys_, _) in KINDS.items():
            if kind == "nobody": continue
            a = answer(kind)
            assert a["school"] == "School timetable" and a["waiting"] is None, (kind, a)
            c = client(keys_)
            for i in every_item(a):
                if i.get("grey"): continue
                r = c.get(i["href"]); assert not by_guard(r), (kind, i, r.status_code); r.close()
    finally: E.render_html = real_page; publish()

@t
def nobody_gets_no_answer():
    assert by_guard(client({}).get("/api/topbar"))

PAGES = [("admin by password", "/home", "home", ""), ("admin by password", "/student-codes", "codes", ""), ("hod by password", "/staff-reset", "reset", ""),
         ("admin by password", "/", "committee", ""), ("admin by password", "/compare", "committee", ""),
         ("admin by password", "/relief", "relief", "relief"), ("admin by password", "/relief/settings", "relief", "rsettings"),
         ("admin by password", "/exams", "exams", "exams"), ("admin by password", "/specials", "specials", ""), ("admin by password", "/events/x", "exams", "exams"),
         ("admin by password", "/exams/settings", "exams", "esettings"), ("admin by password", "/plan", "exams", "plan"),
         ("admin by password", "/admin", "admin", ""), ("admin by password", "/history", "history", "")]
STATIC = ("/", "/compare", "/relief", "/relief/settings", "/exams", "/specials", "/events/x", "/exams/settings", "/plan", "/admin", "/history")   # served from static/ with style.css, which has no dark mode: no data-dark

@t
def pages_carry_the_bar():
    for kind, path, area, page_key in PAGES:
        real_ai = A.plan_ai.enabled
        if path == "/plan": A.plan_ai.enabled = lambda: True
        try: r = client(KINDS[kind][0]).get(path); h = r.get_data(as_text=True); r.close()
        finally: A.plan_ai.enabled = real_ai
        assert r.status_code == 200, (path, r.status_code)
        assert 'id="topbar"' in h and f'data-area="{area}"' in h and f'data-page="{page_key}"' in h and "/static/topbar.js" in h and "/static/topbar.css" in h, (path, h[:600])
        assert ("data-dark" in h) == (path not in STATIC), path
    h = client(KINDS["admin by password"][0]).get("/home").get_data(as_text=True)
    assert ">Sign out<" not in h and "Change password" not in h, h
    assert "Hello, Ms Ada Koh" in h and 'class="tiles"' in h and 'class="tile' in h, h
    assert "&larr;" not in client(KINDS["admin by password"][0]).get("/student-codes").get_data(as_text=True)
    assert "&larr;" not in client(KINDS["hod by password"][0]).get("/staff-reset").get_data(as_text=True)

@t
def admin_says_settings():
    c = client(KINDS["admin by password"][0])
    h = c.get("/admin").get_data(as_text=True)
    assert "People and access: who can do what, and how they sign in." in h and "the ways in" not in h and "<title>Admin</title>" in h, h[:900]
    js = open(os.path.join(ROOT, "static", "admin.js")).read()
    assert 'href="/history"' not in js
    assert '"Settings"' in js and "Way to sign in" in js and ">Way in<" not in js and '"Ways in"' not in js
    assert "Staff, students and sign-in settings" in c.get("/home").get_data(as_text=True)

SLOT = '<link rel="stylesheet" href="/static/topbar.css"><script defer src="/static/topbar.js"></script><header id="topbar" class="tb" data-area="timetable" data-page="" data-dark></header>'

def sample_model():
    """a model made from the sample setup with one lesson, as the last test in tests/test_routes.py makes one"""
    from ttgen import export as X, reader
    sp = secondary(); reader.derive(sp); lv = sp["school"]["levels"][0]; days = list(sp["day_structure"][lv].keys()); p0 = sp["day_structure"][lv][days[0]].index("L")
    L = [dict(id=1, d=0, p=p0, n=1, level=lv, block="", classes=["1A"], subject=sp["lessons"][0]["subject"], group=X.ENTIRE, teachers=[sp["teachers"][0]["name"]], room=sp["venues"][0]["room"], ext=False, rain="")]
    m = X._model(sp, days, L); m["students"] = [dict(id="S001", name="Sam Student", cls="1A", level=lv, groups=[])]
    return m

@t
def timetable_pages():
    """the published timetable and a student's own one are made with the bar asked for; the kept pages stay keyed by kind of viewer"""
    from ttgen import export as E
    seen, real = [], E.render_html
    E.render_html = lambda *a, **k: seen.append(k.get("app")) or "a page"
    store.published()["views"].clear()
    try:
        for kind, path in (("admin by password", "/timetable"), ("teacher by code", "/timetable"), ("personal student", "/me")):
            n = len(seen)
            r = client(KINDS[kind][0]).get(path); assert r.status_code == 200, (kind, path, r.status_code); r.close()
            assert len(seen) == n + 1 and seen[-1]["topbar"] == {"area": "timetable", "page": ""}, (kind, path, seen[n:])
        assert sorted(store.published()["views"]) == [("view", "committee", "/"), ("view", "teacher", "/home")], store.published()["views"].keys()
    finally: E.render_html = real; publish()

@t
def render_slot():
    """render_html puts the bar's slot right after <body>, before the page's own header, only when the app asks for it"""
    from ttgen import export as E
    m, base = sample_model(), dict(mode="committee", tabs=None)
    on = E.render_html(m, "full", app=dict(base, topbar=dict(area="timetable", page="")))
    assert on.count('id="topbar"') == 1 and on.index("<body>" + SLOT + '\n<header class="top">') == on.index("<body>"), on[on.index("<body>"):][:400]
    strip = lambda s: re.sub(r"<script>const DATA = .*?, NAMES = /\*__NAMES__\*/null;[^<]*</script>", "", s, flags=re.S)
    off = E.render_html(m, "full", app=base)
    assert strip(on).replace(SLOT, "", 1) == strip(off)       # outside the page's data, the slot is the only change
    for page in (off, E.render_html(m), E.render_html(m, "personal", student_id="S001"), E.render_html(m, "full", app=dict(base, topbar=None))):
        assert 'id="topbar"' not in page and "/static/topbar.js" not in page and "/static/topbar.css" not in page
    odd = E.render_html(m, "full", app=dict(base, topbar=dict(area='a"<b>&c', page="x'y")))
    assert '<header id="topbar" class="tb" data-area="a&quot;&lt;b&gt;&amp;c" data-page="x&#39;y" data-dark></header>' in odd, odd[odd.index("<body>"):][:400]

@t
def copies_match():
    for name in ("export.py", "timetable_page.html"):
        with open(os.path.join(ROOT, "ttgen", name), "rb") as a, open(os.path.join(ROOT, "skill", "school-timetable-generator", "scripts", "ttgen", name), "rb") as b:
            assert a.read() == b.read(), f"the skill's copy of {name} is not the same"

@t
def sign_in_pages_have_none():
    for path, keys_ in (("/login", {}), ("/login/password", {}), ("/student", {}), ("/admin/first", {}), ("/login/recover", {}), ("/account/password", {})):
        r = client(keys_).get(path); h = r.get_data(as_text=True); r.close()
        assert 'id="topbar"' not in h and "topbar.js" not in h and "topbar.css" not in h, (path, r.status_code)

print(f"{COUNT} top bar tests passed")
