"""Plain-assert tests for My views, the saved views on a person's record: .venv/bin/python tests/test_department_views.py"""
import contextlib, copy, io, os, pickle, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "TYPED_REQUEST_MODEL", "AI_MODEL"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import store  # noqa: E402,F401
from accounts import passwords, people as P, renames as RN, views as VW  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PRIYA, MENON, ARJUN, HEAD, HEAD2 = "Priya Nair", "Priya Menon", "Arjun Nair", "Mr Head", "Mdm Head"
V = dict(name="All Maths", dept="MA", rows="teacher", week="", teachers=[], added=[PRIYA], levels=[], classes=[])
HALF = "All \ud83d"                                     # half an emoji: it cannot be written to a file
UNREAD, NAME, FOUR = "That view could not be read.", "Give the view a name of 1 to 30 characters.", "You can keep 4 views."

def put(records):
    """the scratch accounts file holds exactly these records (name -> fields over the defaults)"""
    def fn(d):
        d["people"].clear(); d["removed"].clear()
        for n, fields in records.items():
            r = P.record(d, n); r.update(copy.deepcopy(fields)); d["people"][n] = r
    P.update(fn)

def views_of(n): return P.record(P.load(), n)["views"]

def raw_accounts():
    with open(P.PATH, "rb") as f: return f.read()

@t
def check_and_clean():
    assert VW.MOST == 4
    assert VW.check([]) is None and VW.check([V] * 4) is None and VW.check([V] * 5) == FOUR
    assert VW.check([dict(V, name=" ")]) == VW.check([dict(V, name="x" * 31)]) == VW.check([dict(V, name="x" * 81)]) == NAME
    assert VW.check([dict(V, name=" " + "x" * 30 + " ", rows="class", week="Odd", extra=1)]) is None
    assert VW.check([dict(V, dept="x" * 300, teachers=["x" * 300], levels=["x" * 300], classes=["1A"] * 300, week="x" * 80)]) is None
    missing = [[{k: v for k, v in V.items() if k != gone}] for gone in V]
    for bad in ("x", "abcde", None, {}, [1], [dict(V, name=3)], [dict(V, rows="room")], [dict(V, rows=["teacher"])], [dict(V, dept=None)],
                [dict(V, week="x" * 81)], [dict(V, teachers=PRIYA)], [dict(V, added=[1])], [dict(V, levels=None)],
                [dict(V, teachers=["x" * 301])], [dict(V, dept="x" * 301)], [dict(V, classes=["1A"] * 301)], *missing,
                *([dict(V, **{k: [HALF] if k in VW.LISTS else HALF})] for k in VW.KEYS if k != "rows")):
        assert VW.check(bad) == UNREAD, bad
    assert VW.clean([V, 7, dict(V, extra=1)]) == [V, V] and VW.clean("x") == [] and VW.clean(None) == []
    assert VW.clean([dict(V, rows="room"), dict(V, name=""), dict(V, name=" All Maths ")]) == [V]
    assert VW.clean([V] * 6) == [V] * 4
    got = VW.clean([V]); got[0]["added"].append(ARJUN)
    assert V["added"] == [PRIYA]                                              # a copy, never the list it was given

@t
def the_record():
    assert P.record({}, HEAD)["views"] == []                                 # missing reads as none
    assert P.record({"people": {HEAD: {"views": "x"}}}, HEAD)["views"] == []
    assert P.record({"people": {HEAD: {"views": [V, 3, dict(V, extra=1)]}}}, HEAD)["views"] == [V, V]
    put({PRIYA: dict(group="hod", views=[V])})                               # a join carries the old name's views, unlisted
    out = P.update(lambda d: P.join(d, PRIYA, MENON))
    assert views_of(MENON) == [V] and [c["field"] for c in out] == ["group"], out
    own = dict(V, name="Own")
    put({PRIYA: dict(group="hod", views=[V]), MENON: dict(views=[own])})     # the new name's own views stay
    P.update(lambda d: P.join(d, PRIYA, MENON))
    assert views_of(MENON) == [own]
    put({PRIYA: dict(group="hod", views=[V])})
    was = P.update(lambda d: P.drop(d, PRIYA))
    assert PRIYA not in P.load()["people"] and views_of(PRIYA) == [] and "views" not in was, was
    put({HEAD: dict(views=[V])})
    pub = {"model": {"setup": {"teachers": [dict(name=HEAD)]}, "teachers": [], "lessons": []}}
    assert all("views" not in p for p in P.staff(pub)) and "views" not in P.find(HEAD, pub)

@t
def rename():
    put({HEAD: dict(views=[V, dict(V, teachers=[PRIYA, MENON], added=[ARJUN])]),
         HEAD2: dict(views=[dict(V, teachers=[PRIYA], added=[MENON, ARJUN, PRIYA])]), ARJUN: dict(views=[dict(V, added=[])])})
    assert P.update(lambda d: VW.rename(d, {PRIYA: MENON})) == 2
    assert views_of(HEAD) == [dict(V, added=[MENON]), dict(V, teachers=[MENON], added=[ARJUN])], views_of(HEAD)
    assert views_of(HEAD2) == [dict(V, teachers=[MENON], added=[ARJUN])], views_of(HEAD2)   # both names ticked leaves one
    assert P.update(lambda d: VW.rename(d, {PRIYA: MENON})) == 0
    d = {"people": {HEAD: "not a dict", HEAD2: {"views": "x"}, ARJUN: {}}}
    assert VW.rename(d, {PRIYA: MENON}) == 0 and d == {"people": {HEAD: "not a dict", HEAD2: {"views": "x"}, ARJUN: {}}}

@t
def rename_to_a_name_that_cannot_be_kept_leaves_the_old_one():
    long = dict(V, added=["x" * 200])
    put({HEAD: dict(views=[long])})
    assert P.update(lambda d: VW.rename(d, {"x" * 200: "y" * 300})) == 1 and views_of(HEAD) == [dict(V, added=["y" * 300])]
    put({HEAD: dict(views=[dict(V, added=[PRIYA, ARJUN])])})
    assert P.update(lambda d: VW.rename(d, {PRIYA: "y" * 301})) == 0 and views_of(HEAD) == [dict(V, added=[PRIYA, ARJUN])]
    assert P.update(lambda d: VW.rename(d, {PRIYA: "y" * 301, ARJUN: MENON})) == 1 and views_of(HEAD) == [dict(V, added=[PRIYA, MENON])]

@t
def moves():
    spec = {"teachers": [None, dict(name=MENON + " ", earlier_names=[PRIYA, 3, "Never Published"]), dict(name="Mr Tan", earlier_names=[PRIYA, ARJUN]),
                         dict(name="Mdm Lee", earlier_names="x")]}
    assert RN.moves({PRIYA, ARJUN}, spec, {}) == {PRIYA: MENON, ARJUN: "Mr Tan"}            # first row wins; no account is asked about
    assert RN.moves({PRIYA, ARJUN}, spec, {(PRIYA, MENON): "same"}) == {PRIYA: MENON, ARJUN: "Mr Tan"}
    assert RN.moves({PRIYA}, spec, {(PRIYA, MENON): "different"}) == {}                      # nor does the later row take it
    assert RN.moves({PRIYA}, {"teachers": [*spec["teachers"], dict(name=PRIYA)]}, {}) == {}   # still on a row
    assert RN.moves(set(), spec, {}) == {} and RN.moves({PRIYA}, None, {}) == {}

# ---- through the app: the publish carries the new name into saved views
import app as A  # noqa: E402
from relief import people as RP  # noqa: E402
from ttgen.samples import secondary  # noqa: E402

def publish_pub(rows):
    """what store.published() reads: a fake school whose setup holds these teacher rows, earlier_names and all, as the export keeps it"""
    pub = RP.fake_pub([dict(name=r["name"], dept="MA") for r in rows])
    pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
    pub["model"]["setup"]["teachers"] = rows
    pub["model"].update(classes=[dict(name="1A", level="Sec 1")], class_ix={}, teacher_ix={}, room_ix={}, students=[])
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
    store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"])
    store._cache.update(stamp=None, value=None)

def stand_in(*a, **k):
    publish_pub(store.load_setup()[0]["teachers"])
    return {"published": True}

def publish(records, body=None, sign_in=None):
    """Priya Nair published, step 4 renames them to Priya Menon, then the committee publishes -> (code, answer, what was printed)"""
    put(records)
    publish_pub([dict(name=PRIYA, dept="MA"), dict(name=ARJUN, dept="MA")])
    spec = secondary()
    spec["teachers"] = [dict(name=MENON, short="Menon", dept="MA", earlier_names=[PRIYA]), dict(name=ARJUN, short="Arjun", dept="MA")]
    store.replace_setup(spec, "Saved")
    c = A.app.test_client()
    r = c.post("/login/password", data=dict(username=sign_in[0], password=sign_in[1])) if sign_in else c.post("/login", data=dict(code=CODES["COMMITTEE_CODE"]))
    assert r.status_code == 302, r.status_code
    said = io.StringIO()
    with contextlib.redirect_stderr(said):
        r = c.post("/api/draft/publish", json=body) if body else c.post("/api/draft/publish")
    return r.status_code, r.get_json(), said.getvalue()

REAL_PUBLISH, REAL_RENAME = A.draft.publish, VW.rename
A.draft.publish = stand_in
try:
    @t
    def publish_renames_a_teacher_with_no_account():
        code, got, said = publish({HEAD: dict(group="hod", views=[V])})
        assert code == 200 and got == {"published": True} and "views" not in said, (code, got, said)
        assert views_of(HEAD) == [dict(V, added=[MENON])] and PRIYA not in P.load()["people"], views_of(HEAD)

    @t
    def publish_leaves_the_file_alone_when_no_view_changes():
        put({HEAD: dict(group="hod", views=[dict(V, added=[ARJUN])])})
        before = raw_accounts()
        code, got, said = publish({HEAD: dict(group="hod", views=[dict(V, added=[ARJUN])])})
        assert code == 200 and raw_accounts() == before and "views" not in said, (code, got, said)
        calls, real = [], P.update
        def counted(fn):
            calls.append(fn.__code__.co_name); return real(fn)
        put({HEAD: dict(group="hod", views=[dict(V, added=[ARJUN])])})
        P.update = counted
        try: A._rename_in_views({PRIYA}, {"model": {"setup": {"teachers": [dict(name=MENON, earlier_names=[PRIYA])]}}}, {})
        finally: P.update = real
        assert calls == [], calls

    @t
    def a_renamed_ro_is_still_the_ro():
        code, got, said = publish({ARJUN: dict(ro=PRIYA)})
        assert code == 200 and P.record(P.load(), ARJUN)["ro"] == MENON and "WARNING" not in said, (code, got, said)

    ADMIN = "Admin Person"
    PW = secrets.token_hex(8)
    admin = dict(group="teacher", extras=dict(timetable=True, relief=False, exams=None, admin=True), username="adm", pw=passwords.hash_pw(PW))

    @t
    def publish_with_an_account_follows_the_choice():
        for choice in ("different", "same"):
            records = {PRIYA: dict(group="hod", username="priya", views=[V]), HEAD: dict(group="hod", views=[V]), ADMIN: admin}
            code, got, _ = publish(records, {"renames": [dict(old=PRIYA, new=MENON, choice=choice)]}, sign_in=("adm", PW))
            assert code == 200, (code, got)
            if choice == "different":
                assert views_of(HEAD) == [V] and views_of(MENON) == [], views_of(HEAD)
            else:
                assert views_of(MENON) == views_of(HEAD) == [dict(V, added=[MENON])], (views_of(MENON), views_of(HEAD))

    @t
    def a_failure_warns_and_the_publish_stands():
        def broken(*a): raise OSError("disk")
        VW.rename = broken
        try: code, got, said = publish({HEAD: dict(group="hod", views=[V])})
        finally: VW.rename = REAL_RENAME
        assert code == 200 and got == {"published": True}, (code, got)
        assert "WARNING: the new names could not be put into saved views after a publish (OSError)" in said, said
        assert views_of(HEAD) == [V]

    @t
    def an_unreadable_accounts_file_warns_and_is_not_touched():
        put({})
        with open(P.PATH, "w") as f: f.write("{")
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            A._rename_in_views({PRIYA}, {"model": {"setup": {"teachers": [dict(name=MENON, earlier_names=[PRIYA])]}}}, {})
        assert "WARNING" in said.getvalue() and raw_accounts() == b"{", said.getvalue()
finally:
    A.draft.publish, VW.rename = REAL_PUBLISH, REAL_RENAME

# ---- the right, the two calls and the page's flag
from accounts import rights as R  # noqa: E402
import access, history as H  # noqa: E402
from ttgen import export as E, reader  # noqa: E402

ONE, TWO = "Adeline Tan", "Benjamin Teo"             # heads who are teachers on the sample timetable
LEADER, PLAIN, MEMBER, BOTH = "Mr Leader", "Mr Plain", "Mr Member", "Mdm Both"
LINE = "My views: keeps up to 4 views of the timetable."
TAGS = '<link rel="stylesheet" href="/static/myviews.css"><script src="/static/myviews.js"></script>'
API = "/api/timetable/views"
NOBODY = {"error": "Please sign in again."}
SECRET = secrets.token_hex(8); HASHED = passwords.hash_pw(SECRET)

def school():
    """publish a made-up timetable whose page really renders (two lessons, placed by hand: no solver)"""
    sp = copy.deepcopy(secondary()); reader.derive(sp); days = list(sp["day_structure"][sp["school"]["levels"][0]].keys())
    L = [dict(id=i + 1, d=0, p=1, n=2, level="", block="", classes=[c], subject="Mathematics G3", group=E.ENTIRE, teachers=[n], room="A1-01", ext=False, rain="")
         for i, (c, n) in enumerate((("1A", ONE), ("1B", TWO)))]
    m = E._model(sp, days, L); m.setdefault("checked_setup", sp)
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(m, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(published_at="1 Nov 2026, 09:00", ok=True))
    store._cache.update(stamp=None, value=None)
    return m

def cast(**views):
    """one of each kind of person, each with a password; views: ONE=[...], TWO=[...]"""
    def one(n, group, **more): return dict(group=group, username=n.split()[-1].lower(), pw=HASHED, added=True, **more)
    put({ONE: one(ONE, "hod", depts=["Mathematics"], views=views.get("one", [])), TWO: one(TWO, "sh", views=views.get("two", [])),
         LEADER: one(LEADER, "leader"), PLAIN: one(PLAIN, "teacher"), MEMBER: one(MEMBER, "teacher", extras=dict(timetable=True)),
         BOTH: one(BOTH, "hod", depts=["Science"], extras=dict(timetable=True))})

def signed(name):
    c = A.app.test_client(); A.limiter.fails.clear()
    assert c.post("/login/password", data=dict(username=name.split()[-1].lower(), password=SECRET)).status_code == 302, name
    return c

def by_code(code):
    c = A.app.test_client(); A.limiter.fails.clear()
    assert c.post("/login", data=dict(code=code)).status_code == 302
    return c

def personal(sid):
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(role="personal", sid=sid)
    return c

def read(c):
    r = c.get(API); assert r.status_code == 200, r.status_code; return r.get_json()

def save(c, views, stamp=None):
    """a save as the page sends it, with the stamp of the list it read (read now unless given) -> (code, answer)"""
    r = c.put(API, json=dict(views=views, stamp=stamp or read(c)["stamp"])); return r.status_code, r.get_json()

def text(c, url="/timetable"):
    r = c.get(url); assert r.status_code == 200, (url, r.status_code); return r.get_data(as_text=True)

def flagged(page):
    """-> whether the page carries the flag; the flag and the two files only ever come together"""
    flag = '"views":true' in page
    assert flag == (TAGS in page) == ("myviews." in page), (flag, TAGS in page)
    return flag

os.remove(P.PATH)                                    # the last test above left it unreadable
MODEL = school()

@t
def only_a_head_signed_in_by_name_has_the_right():
    rec = lambda g, **ex: dict(group=g, extras=ex)
    for via in ("password", "google", "hub"):
        for g in ("hod", "sh"): assert "views" in R.rights(rec(g), via) and "views" in R.rights(rec(g, timetable=True), via), (g, via)
        for g in ("teacher", "leader", "executive"): assert "views" not in R.rights(rec(g, timetable=True, admin=True), via), (g, via)
    assert "views" not in R.rights(rec("hod"), "code") and "views" not in R.rights(dict(rec("hod"), off=True), "password")
    assert not any("views" in R.rights(None, "shared", s) for s in P.SHARED) and "views" not in R.rights(None, "personal")
    assert {"text": LINE, "strong": True} in R.gives(rec("hod"), []) and {"text": LINE, "strong": True} in R.gives(rec("sh", timetable=True), [])
    assert not any(x["text"] == LINE for g in ("teacher", "leader") for x in R.gives(rec(g, timetable=True), []))

@t
def heads_read_their_own_views_and_departments():
    mine, theirs = [dict(V, name="Mine")], [dict(V, name="Theirs")]
    cast(one=mine, two=theirs)
    for n, views, depts in ((ONE, mine, ["Mathematics"]), (TWO, theirs, []), (BOTH, [], ["Science"])):   # BOTH: a head on the committee too
        got = read(signed(n)); assert got == dict(views=views, depts=depts, stamp=got["stamp"]) and got["stamp"], got

@t
def everyone_else_is_refused():
    cast()
    others = [signed(n) for n in (PLAIN, LEADER, MEMBER)] + [by_code(CODES[k]) for k in CODES] + [personal(MODEL["students"][0]["id"]), by_code(access.staff_code(ONE)), A.app.test_client()]
    before = raw_accounts()                                        # after the sign-ins, which are noted on the records
    for i, c in enumerate(others):
        for r in (c.get(API), c.put(API, json=dict(views=[V]))): assert (r.status_code, r.get_json()) == (401, NOBODY), (i, r.status_code)
    assert raw_accounts() == before

@t
def a_head_saves_only_their_own():
    theirs = [dict(V, name="Theirs")]; cast(two=theirs)
    c = signed(ONE); was = len(H.read(limit=1000))
    r = c.put(API, json=dict(views=[dict(V, name=" Mine ", extra=1)], name=TWO, person=TWO, stamp=read(c)["stamp"]))
    assert r.status_code == 200 and r.get_json() == dict(views=[dict(V, name="Mine")], stamp=read(c)["stamp"]), r.get_json()
    assert views_of(ONE) == [dict(V, name="Mine")] and views_of(TWO) == theirs
    assert c.get(API).get_json()["views"] == [dict(V, name="Mine")] and P.record(P.load(), ONE)["depts"] == ["Mathematics"]
    assert save(c, [])[1]["views"] == [] and views_of(ONE) == []
    assert len(H.read(limit=1000)) == was and was                                       # a save is not written to the History

CHANGED = (409, {"error": "Your views were changed somewhere else."})

@t
def a_list_read_as_someone_else_is_not_saved():
    for one, two in (([V], [dict(V, name="Theirs")]), ([V], [V]), ([], [])):      # two heads' equal lists have two stamps
        cast(one=one, two=two); a, b = signed(ONE), signed(TWO); stamp = read(a)["stamp"]; before = raw_accounts()
        assert save(b, [dict(V, name="Mine")], stamp) == CHANGED and raw_accounts() == before
        assert save(a, [dict(V, name="Mine")], stamp)[0] == 200 and views_of(TWO) == two

@t
def an_old_list_is_not_saved_and_the_newest_one_is():
    cast(one=[V]); c = signed(ONE); old = read(c)["stamp"]
    for n in ("First", "Second"):                                  # two saves in a row, each with the stamp of the answer before it
        code, got = save(c, [dict(V, name=n)], old if n == "First" else got["stamp"]); assert code == 200 and got["views"][0]["name"] == n, got
    before = raw_accounts()
    for bad in (old, 7, [old], ""): r = c.put(API, json=dict(views=[], stamp=bad)); assert (r.status_code, r.get_json()) == CHANGED, bad
    r = c.put(API, json=dict(views=[])); assert (r.status_code, r.get_json()) == CHANGED
    assert raw_accounts() == before and save(c, [], got["stamp"])[0] == 200

@t
def a_page_left_open_through_a_publish_does_not_bring_the_old_name_back():
    cast(one=[V]); c = signed(ONE); old = read(c)["stamp"]
    A._rename_in_views({PRIYA}, {"model": {"setup": {"teachers": [dict(name=MENON, earlier_names=[PRIYA])]}}}, {})
    before = raw_accounts()
    assert save(c, [dict(V, week="Odd")], old) == CHANGED and raw_accounts() == before and views_of(ONE) == [dict(V, added=[MENON])]

@t
def the_stamp_tells_the_person_but_not_their_name():
    cast(one=[V], two=[V]); a, b = signed(ONE), signed(TWO)
    who = lambda c: read(c)["stamp"].split("-")[0]
    mine = who(a); save(a, [])
    assert mine == who(a) != who(b)                                    # the first part is the person's, whatever they keep
    stamp = read(a)["stamp"]
    assert not any(x.lower() in stamp.lower() for x in ONE.split()), stamp
    assert A._plan_person(ONE)[2:] not in stamp                       # the hash that keys their Plan with AI talks stays on the server

@t
def what_cannot_be_kept_changes_nothing():
    cast(one=[V]); c = signed(ONE); before = raw_accounts()
    for body, why in ((dict(views=[V] * 5), FOUR), (dict(views=[dict(V, name="")]), NAME), (dict(views="x"), UNREAD), (dict(views=[dict(V, added=[HALF])]), UNREAD), ({}, UNREAD), ([V], UNREAD), (7, UNREAD)):
        r = c.put(API, json=body); assert (r.status_code, r.get_json()) == (400, dict(error=why)), (body, r.status_code, r.get_json())
    r = c.put(API, data="{", content_type="application/json"); assert (r.status_code, r.get_json()) == (400, dict(error=UNREAD))
    r = c.put(API, json=dict(views=[]), headers={"Origin": "https://elsewhere.example"}); assert r.status_code == 403, r.status_code
    assert raw_accounts() == before

@t
def an_unreadable_accounts_file_is_not_written_over():
    cast(one=[V]); c = signed(ONE); before = raw_accounts()
    def spoil():
        with open(P.PATH, "w") as f: f.write("{")
    spoil()                                                        # unreadable already: no one is let in by name
    for r in (c.get(API), c.put(API, json=dict(views=[]))): assert r.status_code == 401, r.status_code
    assert raw_accounts() == b"{"
    real = A.who
    def then_spoil():                                              # it breaks after the sign-in was checked, before the call reads it
        p = real(); spoil(); return p
    for send in (lambda: c.get(API), lambda: c.put(API, json=dict(views=[]))):
        with open(P.PATH, "wb") as f: f.write(before)
        c = signed(ONE); before = raw_accounts()
        A.who = then_spoil
        try: r = send()
        finally: A.who = real
        assert (r.status_code, r.get_json()) == (503, dict(error=P.UNREADABLE)), (r.status_code, r.get_json())
        assert raw_accounts() == b"{"
    with open(P.PATH, "wb") as f: f.write(before)

@t
def only_a_head_s_page_carries_the_flag():
    cast(); school()
    for c in (signed(ONE), signed(TWO), signed(BOTH)):
        page = text(c); assert flagged(page) and page.index("<body>" + TAGS) < page.index('id="topbar"') < page.rindex("<script>")
    assert not flagged(text(signed(ONE), "/timetable/mine")) and flagged(text(signed(ONE)))
    for c in [signed(n) for n in (PLAIN, LEADER, MEMBER)] + [by_code(CODES[k]) for k in CODES] + [by_code(access.staff_code(ONE))]: assert not flagged(text(c))
    assert not flagged(text(personal(MODEL["students"][0]["id"]), "/me"))
    sheet = os.path.join(tempfile.mkdtemp(), "timetable.xlsx"); E.write_excel(MODEL, sheet, log=lambda *a: None)
    store.replace_setup(copy.deepcopy(MODEL["checked_setup"]), "Saved")
    A.draft.save(None, sheet, "timetable.xlsx", store.setup_record()["spec"])      # a real draft, so draft.preview_page draws it
    preview = text(signed(BOTH), "/draft/preview")
    assert "Preview: this is the draft" in preview and not flagged(preview)
    assert not flagged(E.render_html(MODEL)) and not flagged(E.render_html(MODEL, app=dict(mode="teacher", views="yes")))

@t
def a_page_of_another_week_carries_it_too():
    cast(); school(); real = A._own_on
    A._own_on = lambda *a: "2027-01-04"
    try:
        assert flagged(text(signed(ONE), "/timetable?on=2027-01-06")) and not flagged(text(signed(LEADER), "/timetable?on=2027-01-06"))
    finally: A._own_on = real

@t
def no_one_s_views_are_in_the_kept_page():
    a, b = "Zyxw-" + secrets.token_hex(4), "Qrst-" + secrets.token_hex(4)
    cast(one=[dict(V, name=a, added=[a])], two=[dict(V, name=b, added=[b])]); school()
    first = text(signed(ONE))
    kept = store.published()["views"]; assert kept
    kept.clear()                                                   # so the second head's page is made afresh, not served from the first's
    second = text(signed(TWO))
    assert second == first and flagged(first)
    assert not any(x in page for x in (a, b) for page in (first, second, *kept.values()))

print(f"{COUNT} tests passed")
