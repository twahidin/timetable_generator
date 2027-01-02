"""Plain-assert tests for the main site showing the laid-on week (?on=, the special lines, the marks on the page data, the
day API, the PDFs): .venv/bin/python tests/test_specials_site.py
`--golden` prints what today's pages give with nothing laid (the digests GOLDEN holds were taken from main 91fff98)."""
import datetime, hashlib, json, os, pickle, re, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TELEGRAM_BOT_TOKEN", "HEADS_CODE"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402
from accounts import passwords as PW, people as PP  # noqa: E402
from relief import lessons as LS, settings as RS  # noqa: E402
from specials import files as SF, rules as R  # noqa: E402
from ttgen import export  # noqa: E402
from specials_fixture import school, sp, approve_now, CAL, MAKER, OTHER  # noqa: E402

PUB = school()
M = PUB["model"]
M.update(generated="30 Sep 2026", planned={}, notes=[], status=None, room_cap={r["name"]: 1 for r in M["rooms"]},   # what the page needs and the sample lacks
         subjects={s: dict(short=s[:4], color=i, dept="") for i, s in enumerate(sorted({x["subject"] for x in M["lessons"]}))})
M["checks"] = export.check_model(M)
MON, TUE = "2026-10-05", "2026-10-06"
NEXT_MON = "2026-10-12"
TODAY = [datetime.date(2026, 10, 1)]
LS.today = A._exams_today = lambda: TODAY[0]      # the dates here are made up: the real clock never reaches them
BAD = {"error": "Use a date like 2027-01-04."}
LOOK = "You are looking at the week of Mon 5 Oct."
LINE = "Special timetable: Orientation week · 3A, whole days, Mon 5 – Fri 9 Oct. The rest of the day is the main timetable."
BOOK = b"%PDF-1.4 the class book"
# what main 91fff98 gave with nothing laid: the page data of four views, then the data of the committee's /timetable page
GOLDEN = ["c906ec49695623b8", "6e1bbea5fb9185ac", "6e1460c9b11a0889", "6234f074ad62e902", "a748d134a87ba7eb"]

def publish_main():
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(M, f)
    with open(os.path.join(store.PUB, "classes.pdf"), "wb") as f: f.write(BOOK)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at="30 Sep 2026, 10:00", files=dict(books=dict(classes="classes.pdf"))))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    store.save_student_note("")      # GOLDEN is from before the note under students' timetables (tests/test_student_note.py has the note)
    store._cache.update(stamp=None, value=None)

publish_main()
committee = A.app.test_client()
with committee.session_transaction() as s: s.update(role="committee")

def data_of(r):
    text = r.get_data(as_text=True)
    return json.loads(text.split("const DATA = ", 1)[1].split(", NAMES = ", 1)[0])

def digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:16]

APP = dict(tabs=["classes"], pdf=True, logout="/logout", files=[], dates=True, exams=True, published_at="30 Sep 2026, 10:00", home="/", homeLabel="Committee page", topbar=dict(area="timetable", page=""))
def today_digests():
    sid = M["students"][0]["id"]
    out = [digest(export.html_data(M, v, sid if v == "personal" else None, dict(APP, mode=mode))) for v, mode in (("full", "committee"), ("student", "student"), ("staff", "staff"), ("personal", "personal"))]
    return out + [digest(data_of(committee.get("/timetable")))]

if "--golden" in sys.argv:
    print(today_digests())
    sys.exit(0)

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def fresh():
    shutil.rmtree(SF.DIR, ignore_errors=True)
    store._cache.update(stamp=None, value=None)

def approved(name="Orientation week", who=None, **over):
    s = approve_now(sp(PUB, name, who if who is not None else {"classes": ["3A"]}, **over))
    SF.save(s, MAKER)
    store._cache.update(stamp=None, value=None)
    return s

def with_talk(classes=("3A",)):
    s = sp(PUB, "Orientation week", {"classes": list(classes)})
    R.put_lesson(s, M, CAL, dict(date=MON, p=2, n=2, name="Welcome talk", classes=list(classes), teachers=[OTHER], room="Hall"))
    approve_now(s)
    SF.save(s, MAKER)
    store._cache.update(stamp=None, value=None)
    return s

def student_client(cls):
    c = A.app.test_client()
    with c.session_transaction() as ss: ss.update(role="personal", sid=next(x["id"] for x in M["students"] if x["cls"] == cls))
    return c


@t
def nothing_laid_today_is_byte_equal():
    fresh()
    got = today_digests()
    assert got == GOLDEN, (got, GOLDEN)
    d = data_of(committee.get("/timetable"))
    assert "special" not in d and "left" not in d, "no laid lessons: no marks"
    assert "on" not in (d["app"] or {}), d["app"]
    assert "Special timetable" not in committee.get("/timetable").get_data(as_text=True)
    assert committee.get("/timetable?on=" + MON).status_code == 200


@t
def the_special_lines_and_the_looking_at_line():
    fresh(); approved()
    r = committee.get("/timetable"); text = r.get_data(as_text=True)
    assert r.status_code == 200 and "Special timetable:" not in text and "You are looking at" not in text, "today is not in the week"
    r = committee.get("/timetable?on=" + MON); text = r.get_data(as_text=True)
    assert r.status_code == 200, r.status_code
    assert LINE in text, "the special line"
    assert LOOK in text and "Back to today's timetable" in text, "the looking-at line with its way back"
    assert text.index(LINE) < text.index(LOOK), "special lines first"
    assert committee.get("/timetable?on=" + TUE).get_data(as_text=True).count(LINE) == 1, "any date of the week"
    nxt = committee.get("/timetable?on=" + NEXT_MON).get_data(as_text=True)
    assert "Special timetable:" not in nxt and "You are looking at the week of Mon 12 Oct." in nxt, "another week: no special line"


@t
def the_programme_link_is_on_the_line_once_approved():
    fresh(); s = sp(PUB, "Orientation week", {"classes": ["3A"]})
    R.set_link(s, "https://example.com/programme?a=1&b=2", MAKER, "2026-10-01T09:00:00"); approve_now(s); R.set_link(s, "https://example.com/new", MAKER, "2026-10-01T10:00:00")
    SF.save(s, MAKER); store._cache.update(stamp=None, value=None)
    line = '<a href="https://example.com/programme?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">See the programme</a>'
    for c, url, n in ((committee, "/timetable", 1), (student_client("3A"), "/me", 1), (student_client("4A"), "/me", 0)):
        text = c.get(url + "?on=" + MON).get_data(as_text=True)
        assert text.count(line) == n and "example.com/new" not in text, (n, text.count(line))


@t
def two_special_timetables_in_one_week_come_in_date_order():
    fresh()
    approved("Sec 4 days", {"classes": ["4A"]}, first="2026-10-07", last="2026-10-09")
    approved("Sec 3 days", {"classes": ["3A"]}, first="2026-10-05", last="2026-10-06")
    text = committee.get("/timetable?on=" + MON).get_data(as_text=True)
    a, b = text.index("Special timetable: Sec 3 days"), text.index("Special timetable: Sec 4 days")
    assert a < b < text.index(LOOK), (a, b)
    assert "3A, whole days, Mon 5 – Tue 6 Oct." in text and "4A, whole days, Wed 7 – Fri 9 Oct." in text, text[text.index("Special timetable"):][:600]


@t
def today_inside_the_week_has_the_line_and_no_looking_at():
    fresh(); approved()
    TODAY[0] = datetime.date(2026, 10, 5)
    try:
        text = committee.get("/timetable").get_data(as_text=True)
        assert LINE in text and "You are looking at" not in text
        text = committee.get("/timetable?on=" + TUE).get_data(as_text=True)
        assert LINE in text and "You are looking at" not in text, "the same week as today's"
    finally:
        TODAY[0] = datetime.date(2026, 10, 1)


@t
def the_day_api_sends_the_page_to_the_week_and_answers_in_it():
    fresh(); approved()
    r = committee.get("/api/day?date=" + MON)
    assert r.status_code == 200 and r.get_json() == {"href": "/timetable?on=" + MON}, (r.status_code, r.get_json())
    page = data_of(committee.get("/timetable?on=" + MON))
    stamp = page["app"]["published_at"]
    assert stamp.startswith("30 Sep 2026, 10:00 + Orientation week"), stamp
    assert page["app"]["on"] == MON, page["app"]
    r = committee.get("/api/day", query_string=dict(date=TUE, on=MON, published_at=stamp))
    j = r.get_json()
    assert r.status_code == 200 and j.get("date") == TUE and "href" not in j, (r.status_code, j)
    r = committee.get("/api/day", query_string=dict(date=NEXT_MON, on=MON))
    assert r.get_json() == {"href": "/timetable?on=" + NEXT_MON}, "a date of another week from the laid page"
    r = committee.get("/api/day", query_string=dict(date="2026-10-02", published_at=stamp))
    assert r.status_code == 409, "the laid week's stamp is not today's page's"
    assert committee.get("/api/day?date=2026-10-02").status_code == 200, "today's week: the day as before"


@t
def a_bad_on_is_400():
    fresh(); approved()
    for u in ("/api/day?date=%s&on=2026-13-01" % MON, "/api/today?on=2026-13-01", "/pdf/classes/3A?on=2026-13-01", "/pdf/custom?cls=3A&on=nope", "/api/day?date=%s&on=2026-10-5" % MON):
        r = committee.get(u)
        assert r.status_code == 400 and r.get_json() == BAD, (u, r.status_code, r.get_data(as_text=True)[:200])
    for u in ("/timetable?on=2026-13-01", "/timetable?on=x", "/timetable?on=2026-10-05x"):
        r = committee.get(u)
        assert r.status_code == 400 and BAD["error"] in r.get_data(as_text=True) and "text/html" in r.content_type, (u, r.status_code)
    assert student_client("3A").get("/me?on=2026-13-01").status_code == 400
    assert committee.get("/api/today?on=").status_code == 200, "an empty on is today's"


@t
def the_single_pdfs_follow_on_and_the_book_does_not():
    fresh(); approved()
    today = committee.get("/pdf/classes/3A"); laid = committee.get("/pdf/classes/3A?on=" + MON)
    assert today.status_code == laid.status_code == 200 and today.data[:4] == b"%PDF" == laid.data[:4]
    assert today.data != laid.data, "3A's week differs"
    b1, b2 = committee.get("/files/book/classes"), committee.get("/files/book/classes?on=" + MON)
    assert b1.status_code == b2.status_code == 200 and b1.data == b2.data == BOOK, "the ready-made book is the main timetable's"
    assert committee.get("/pdf/classes/4A?on=" + MON).status_code == 200


@t
def special_lessons_are_marked_by_a_top_level_field_only():
    fresh(); with_talk()
    laid = [x["id"] for x in store.at(store.published(), MON)["model"]["lessons"] if x.get("special")]
    assert laid, "the laid week has the special lesson"
    d = data_of(committee.get("/timetable?on=" + MON))
    assert d["special"] == laid, (d.get("special"), laid)
    assert all(len(x) in (12, 13) for x in d["lessons"]), "no per-row field"
    assert d.get("left"), "the made-way main lessons name the classes that left"
    assert all(set(v) == {"3A"} for v in d["left"].values()) and not set(d["left"]) & set(laid), d["left"]
    main = data_of(committee.get("/timetable"))
    assert "special" not in main and "left" not in main
    r = student_client("4A").get("/me?on=" + MON)
    assert r.status_code == 200 and "special" not in data_of(r), "4A is not in the special timetable"
    c3 = student_client("3A")
    r = c3.get("/me?on=" + MON)
    assert r.status_code == 200 and data_of(r)["special"] == laid, "3A's student has it"
    assert LINE in r.get_data(as_text=True), "3A's student sees its line"
    assert c3.get("/pdf/me?on=" + MON).data != c3.get("/pdf/me").data


@t
def a_weekend_shows_the_coming_week():
    fresh(); approved()
    TODAY[0] = datetime.date(2026, 10, 4)   # a Sunday
    try:
        for u in ("/timetable", "/timetable?on=" + MON):
            text = committee.get(u).get_data(as_text=True)
            assert LINE in text and "You are looking at" not in text, (u, "Sunday: the coming week is the week shown")
        assert "You are looking at the week of Mon 28 Sep." in committee.get("/timetable?on=2026-09-29").get_data(as_text=True), "another week from the coming one"
        assert "on" not in (data_of(committee.get("/timetable"))["app"] or {}), "no on carried"
        TODAY[0] = datetime.date(2026, 10, 3)   # a Saturday
        assert LINE in committee.get("/timetable").get_data(as_text=True)
    finally:
        TODAY[0] = datetime.date(2026, 10, 1)


@t
def a_student_sees_only_the_special_timetables_that_hold_their_class():
    fresh(); approved()
    t3 = student_client("3A").get("/me?on=" + MON).get_data(as_text=True)
    t4 = student_client("4A").get("/me?on=" + MON).get_data(as_text=True)
    assert LINE in t3 and "Special timetable:" not in t4, "4A has no 3A line"
    assert LOOK in t4 and 'href="/me"' in t4, "the looking-at line goes back to /me"
    assert LINE in committee.get("/timetable?on=" + MON).get_data(as_text=True), "committee lists all"


@t
def on_does_not_widen_who_sees_what():
    fresh(); approved()
    me2 = "Ms Test Narrow"
    PP.update(lambda d: d["people"].setdefault(me2, {}).update(group="teacher", added=True, username="test.narrow", pw=PW.hash_pw(secrets.token_hex(8))))
    narrow = A.app.test_client()
    with narrow.session_transaction() as ss: ss.update(who=me2, via="password", n=0, exp=__import__("time").time() + 3600)
    shared = A.app.test_client()
    with shared.session_transaction() as ss: ss.update(role="student")
    other = M["teachers"][0]["name"]
    real = A._staff_codes_off
    A._staff_codes_off = lambda: True
    try:
        assert shared.get("/pdf/teachers/%s?on=%s" % (other, MON)).status_code == 403
        assert shared.get("/pdf/classes/3A?on=" + MON).status_code == 200
        assert narrow.get("/pdf/teachers/%s?on=%s" % (other, MON)).status_code == 403
        assert narrow.get("/pdf/teachers/%s?on=2026-13-01" % other).status_code == 403, "a refused request lays no week"
        r = narrow.get("/timetable?on=" + MON)
        assert r.status_code == 200 and data_of(r)["app"]["mode"] == "staff", "still the staff view"
    finally:
        A._staff_codes_off = real


@t
def today_says_when_its_week_is_laid():
    """I4: /api/today gains published_at (the laid stamp) only when today's week (a weekend's: the coming one) is laid, and the
    pages drawn for it carry the same stamp as app.laid; with nothing approved the answer is as before, byte for byte"""
    def today(d):
        TODAY[0] = d
        return committee.get("/api/today")
    try:
        fresh()
        plain = {d: today(d).get_data() for d in (datetime.date(2026, 10, 5), datetime.date(2026, 10, 3), datetime.date(2026, 10, 1))}
        for d, b in plain.items():
            assert json.loads(b) == dict(date=d.isoformat(), day=json.loads(b)["day"], calendar=True), b
        assert b'"published_at"' not in b"".join(plain.values())
        approved()
        stamp = store.at(store.published(), MON)["meta"]["published_at"]
        assert stamp.startswith("30 Sep 2026, 10:00 + Orientation week"), stamp
        for d in (datetime.date(2026, 10, 5), datetime.date(2026, 10, 9), datetime.date(2026, 10, 3), datetime.date(2026, 10, 4)):   # in the week; Sat and Sun: the coming one
            j = today(d).get_json()
            assert j == dict(date=d.isoformat(), day=j["day"], calendar=True, published_at=stamp), (d, j)
            assert data_of(committee.get("/timetable"))["app"]["laid"] == stamp, d
            assert data_of(student_client("3A").get("/me"))["app"]["laid"] == stamp, d
            assert data_of(student_client("4A").get("/me"))["app"]["laid"] == stamp, "a laid week, though not 4A's: its page was drawn from it"
        TODAY[0] = datetime.date(2026, 10, 1)
        assert today(datetime.date(2026, 10, 1)).get_data() == plain[datetime.date(2026, 10, 1)], "another week: the answer as before"
        assert today(datetime.date(2026, 10, 12)).get_json() == dict(date="2026-10-12", day=None, calendar=True), "the next week: not laid (and no school day in the test calendar)"
        assert "laid" not in data_of(committee.get("/timetable"))["app"] and "laid" not in data_of(student_client("3A").get("/me"))["app"]
        TODAY[0] = datetime.date(2026, 10, 1)
        assert "published_at" not in committee.get("/api/today?on=" + MON).get_json(), "today's week, whatever on asks"
    finally:
        TODAY[0] = datetime.date(2026, 10, 1)


def same_pdf(a, b):
    """two PDFs equal but for their ID and dates (made fresh each time)"""
    norm = lambda x: re.sub(rb"/(CreationDate|ModDate) \(D:[^)]*\)", b"", re.sub(rb"/ID\s*\[<[0-9a-f]+>\s*<[0-9a-f]+>\]", b"", x))
    return a[:4] == b"%PDF" and norm(a) == norm(b)


def unlayable():
    """an approved special timetable whose approved copy cannot be laid (a lesson's period is not a number): written straight to
    its file, as no page could"""
    s = with_talk()
    bad = SF.load(s["id"]); bad["approved"]["lessons"][0]["p"] = "2"
    SF.save(bad, MAKER)
    store._cache.update(stamp=None, value=None)
    return bad


@t
def a_week_that_cannot_be_laid_shows_the_main_timetable():
    """I2: today inside the week of an approved copy that cannot be laid: every page and answer is the main timetable's, no 500"""
    fresh()
    want = {u: committee.get(u).data for u in ("/pdf/classes/3A", "/pdf/classes/4A")}
    want_data = data_of(committee.get("/timetable"))
    want_on = LS.on_date(store.published(), CAL, OTHER, datetime.date(2026, 10, 5))
    unlayable()
    TODAY[0] = datetime.date(2026, 10, 5)
    import contextlib, io
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            pub = store.published()
            for u in ("/timetable", "/timetable?on=" + NEXT_MON, "/timetable?on=" + TUE, "/api/today", "/api/day?date=" + MON, "/pdf/classes/3A", "/pdf/classes/4A"):
                r = committee.get(u)
                assert r.status_code == 200, (u, r.status_code)
            d = data_of(committee.get("/timetable"))
            assert d == want_data, "the main timetable's page, as with nothing approved"
            text = committee.get("/timetable").get_data(as_text=True)
            assert "Special timetable:" not in text and "You are looking at" not in text, "nothing laid: no special line"
            assert committee.get("/api/today").get_json() == dict(date=MON, day="Odd Mon", calendar=True), "today's answer as with nothing laid"
            j = committee.get("/api/day?date=" + MON).get_json()
            assert j.get("published_at") == "30 Sep 2026, 10:00" and "href" not in j, j
            for u, b in want.items():
                assert same_pdf(committee.get(u).data, b), (u, "the main timetable's PDF")
            r = student_client("3A").get("/me")
            assert r.status_code == 200 and "special" not in data_of(r), "a student's own page: the main timetable"
            assert LS.on_date(pub, CAL, OTHER, datetime.date(2026, 10, 5)) == want_on, "relief: the main timetable's lessons"
            assert store.unlaid(pub, MON) and not store.unlaid(pub, NEXT_MON)
    finally:
        TODAY[0] = datetime.date(2026, 10, 1)


@t
def the_day_line_facts_are_in_a_laid_week_only():
    """W2/R40: a laid week's page holds, per date, each special timetable laid on it and whom it touches: the classes in its space, the
    teachers and rooms of its special lessons and of the main lessons that made way (wholly or in part), and the class-and-group pairs of
    the students who lost one or have a special lesson. Top-level, only when the week is laid; never on a student's own page"""
    fresh(); with_talk()     # 3A, whole days, Mon 5 to Fri 9 Oct, starting empty; the Welcome talk on Mon (Mr Test Other, Hall)
    d = data_of(committee.get("/timetable?on=" + MON))
    got = d.get("touched")
    assert got and sorted(got) == ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"], sorted(got or {})
    mon = got[MON]
    assert [x["name"] for x in mon] == ["Orientation week"] and mon[0]["classes"] == ["3A"], mon
    day = [x for x in M["lessons"] if x["d"] == 0]
    band = [x for x in day if x["classes"] == ["3A", "3B"]]
    gone = {n for x in day if "3A" in x["classes"] for n in x["teachers"]}
    assert set(mon[0]["teachers"]) == gone | {OTHER}, (mon[0]["teachers"], gone)
    assert all(n in mon[0]["teachers"] for x in band for n in x["teachers"]), "a band 3A left runs on for 3B: its teachers lost a lesson in part"
    untouched = {n for x in day if "3A" not in x["classes"] for n in x["teachers"]} - gone - {OTHER}
    assert untouched and not untouched & set(mon[0]["teachers"]), untouched
    assert "Hall" in mon[0]["rooms"] and all(x["room"] in mon[0]["rooms"] for x in day if "3A" in x["classes"] and x["room"]), mon[0]["rooms"]
    assert ["3A", "Entire Class"] in mon[0]["groups"] and all(["3A", x["group"]] in mon[0]["groups"] for x in band), mon[0]["groups"]
    assert not any(g[0] != "3A" for g in mon[0]["groups"]), "only 3A's students"
    assert "touched" not in data_of(committee.get("/timetable")), "today's week: nothing laid"
    assert "touched" not in data_of(committee.get("/timetable?on=" + NEXT_MON)), "the next week: nothing laid"
    shared = A.app.test_client()
    with shared.session_transaction() as ss: ss.update(role="student")
    sd = data_of(shared.get("/timetable?on=" + MON))
    assert sd["app"]["mode"] == "student" and sd["touched"][MON][0]["rooms"] == [] and sd["touched"][MON][0]["classes"] == ["3A"], "a student's page has no room views"
    assert "touched" not in data_of(student_client("3A").get("/me?on=" + MON)), "a student's own page has no date box"
    fresh()
    assert "touched" not in data_of(committee.get("/timetable?on=" + MON)), "nothing approved: nothing laid"


@t
def staff_can_look_at_the_main_timetable():
    """?main=1: the week without its special lessons, for the page and everything it asks for; nothing else changes"""
    fresh(); with_talk()
    def body(c, u): return c.get(u).get_data(as_text=True)
    def lessons(r): return [x[:11] for x in data_of(r)["lessons"]]
    usual = lessons(committee.get("/timetable"))
    laid, hid = committee.get("/timetable?on=" + MON), committee.get("/timetable?main=1&on=" + MON)
    assert lessons(laid) != usual and lessons(hid) == usual
    text = hid.get_data(as_text=True)
    assert "Special timetable: " not in text and "Main timetable only. Special lessons are hidden: Orientation week." in text and LOOK in text
    assert f'<a class="lay" data-lay="" href="/timetable?on={MON}">Show special timetable</a>' in text, text[text.index("ttlines"):][:600]
    assert f'<a class="lay" data-lay="1" href="/timetable?on={MON}&amp;main=1">Show main timetable</a>' in laid.get_data(as_text=True)
    d = data_of(hid); assert d["app"]["main"] is True and "touched" not in d and "main" not in data_of(laid)["app"]
    # its PDFs, its dates and its own calls
    assert committee.get(f"/pdf/classes/3A?main=1&on={MON}").data != committee.get(f"/pdf/classes/3A?on={MON}").data
    assert same_pdf(*(r.data for r in (committee.get(f"/pdf/classes/3A?main=1&on={MON}"), committee.get("/pdf/classes/3A"))))
    assert same_pdf(*(r.data for r in (committee.get(f"/pdf/custom?cls=3A&main=1&on={MON}"), committee.get("/pdf/custom?cls=3A"))))
    j = committee.get("/api/day", query_string=dict(date=TUE, main=1, on=MON, published_at=d["app"]["published_at"])).get_json()
    assert j.get("date") == TUE and "href" not in j, j
    # no main=1 is carried by the ordinary pages, and it is not remembered
    assert lessons(committee.get("/timetable?on=" + MON)) == lessons(laid) and "Main timetable only" not in body(committee, "/timetable?on=" + MON)
    for u in ("/timetable", "/timetable?on=" + NEXT_MON):       # a week with nothing to hide: as it is without main=1
        assert body(committee, u) == body(committee, u + ("&" if "?" in u else "?") + "main=1"), u
    # this week's page: hidden without on, and a page left open does not reload
    TODAY[0] = datetime.date(2026, 10, 5)
    try:
        r = committee.get("/timetable?main=1"); text = r.get_data(as_text=True); a = data_of(r)["app"]
        assert 'data-lay="" href="/timetable">Show special timetable' in text and 'data-lay="1" href="/timetable?main=1">' in body(committee, "/timetable")
        stamp = committee.get("/api/today?main=1").get_json()["published_at"]      # the special week's: into another week the page is drawn again
        assert a["main"] is True and "on" not in a and a["laid"] == stamp == data_of(committee.get("/timetable"))["app"]["laid"]
        TODAY[0] = datetime.date(2026, 10, 12); assert "published_at" not in committee.get("/api/today?main=1").get_json()
    finally: TODAY[0] = datetime.date(2026, 10, 1)


@t
def a_date_in_another_special_week_says_what_is_hidden():
    fresh(); approved(); approved("Sec 4 days", {"classes": ["4A"]}, first="2026-10-07", last="2026-10-09")
    def day(iso, **q): return committee.get("/api/day", query_string=dict(q, date=iso)).get_json()
    assert day(MON, main=1)["hidden"] == ["Orientation week"] and day("2026-10-07", main=1)["hidden"] == ["Orientation week", "Sec 4 days"]
    assert day("2026-10-02", main=1)["hidden"] == [] and "hidden" not in day("2026-10-02") and "hidden" not in day(MON, on=MON)
    d = data_of(committee.get(f"/timetable?on={TUE}&main=1"))["app"]; assert d["on"] == MON, "the page keeps its own week"


@t
def students_cannot_hide_a_special_timetable():
    fresh(); with_talk()
    c = A.app.test_client()
    with c.session_transaction() as ss: ss.update(role="student")
    for who_, u in ((c, "/timetable"), (student_client("3A"), "/me")):
        a, b = who_.get(f"{u}?on={MON}").get_data(as_text=True), who_.get(f"{u}?on={MON}&main=1").get_data(as_text=True)
        assert a == b and LINE in a and "data-lay=" not in a.split("<script>")[0], u
    assert same_pdf(*(r.data for r in (c.get(f"/pdf/classes/3A?on={MON}&main=1"), c.get(f"/pdf/classes/3A?on={MON}"))))


@t
def a_teacher_s_own_page_hides_it_too():
    fresh(); with_talk()
    me = next(x for x in M["lessons"] if x["d"] == 0 and "3A" in x["classes"] and x["teachers"])["teachers"][0]
    c = A.app.test_client()
    with c.session_transaction() as ss: ss.update(who=me, via="password", n=0, exp=__import__("time").time() + 3600)
    PP.update(lambda d: d["people"].setdefault(me, {}).update(username="test.other", pw=PW.hash_pw(secrets.token_hex(8))))
    a = c.get("/timetable/mine?on=" + MON).get_data(as_text=True); b = c.get(f"/timetable/mine?on={MON}&main=1").get_data(as_text=True)
    assert f'href="/timetable/mine?on={MON}&amp;main=1">Show main timetable' in a and f'href="/timetable/mine?on={MON}">Show special timetable' in b
    mine = [data_of(c.get(u))["lessons"] for u in (f"/timetable/mine?on={MON}", f"/timetable/mine?on={MON}&main=1", "/timetable/mine")]
    assert mine[0] != mine[1] == mine[2], "their lessons that made way are back"
    assert c.get(f"/api/timetable/reliefs?on={MON}&main=1&published_at=30 Sep 2026, 10:00").status_code == 200, "the hidden page's stamp"
    assert c.get(f"/api/timetable/my-periods?on={MON}&main=1").status_code == 200


@t
def a_room_change_stays_when_special_lessons_are_hidden():
    import dayrooms
    fresh(); with_talk()
    i, x = next((i, x) for i, x in enumerate(M["lessons"]) if x["d"] == 0 and "4A" in x["classes"] and x["room"] and not x.get("rooms"))
    to = next(r["name"] for r in M["rooms"] if r["name"] != x["room"])
    store.write_json(dayrooms.PATH, dict(changes=[dict(id="a" * 24, date=MON, moves=[dict(key=dayrooms.key_of(x, MON, M["days"][0]), what="x", was=x["room"], room=to)], by="x", reason="x", at="2026-10-01T09:00", undone=None)]))
    store._cache.update(stamp=None, value=None)
    try:
        r = committee.get(f"/timetable?on={MON}&main=1"); d = data_of(r)
        assert d["lessons"][i][10] == to and "Welcome talk" not in json.dumps(d["lessons"]), d["lessons"][i]
        assert d["app"]["on"] == MON and "Main timetable only." in r.get_data(as_text=True)
        # from there a date of another week: that week's page, still hidden only if the page was
        q = dict(date=NEXT_MON, on=MON)
        assert committee.get("/api/day", query_string=dict(q, main=1)).get_json() == {"href": f"/timetable?on={NEXT_MON}&main=1"}
        assert committee.get("/api/day", query_string=q).get_json() == {"href": f"/timetable?on={NEXT_MON}"}
    finally:
        os.remove(dayrooms.PATH); store._cache.update(stamp=None, value=None)


print("%d site tests passed" % COUNT)
