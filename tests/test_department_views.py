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
    assert VW.check([dict(V, teachers=["x" * 80], classes=["1A"] * 300)]) is None
    missing = [[{k: v for k, v in V.items() if k != gone}] for gone in V]
    for bad in ("x", "abcde", None, {}, [1], [dict(V, name=3)], [dict(V, rows="room")], [dict(V, rows=["teacher"])], [dict(V, dept=None)],
                [dict(V, week="x" * 81)], [dict(V, teachers=PRIYA)], [dict(V, added=[1])], [dict(V, levels=None)],
                [dict(V, teachers=["x" * 81])], [dict(V, classes=["1A"] * 301)], *missing):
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

print(f"{COUNT} tests passed")
