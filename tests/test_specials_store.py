"""Plain-assert tests for the published timetable laying approved special timetables: .venv/bin/python tests/test_specials_store.py"""
import builtins, os, pickle, secrets, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
import store  # noqa: E402
from datetime import date  # noqa: E402
from exams import fake as F  # noqa: E402
from relief import settings as RS  # noqa: E402
from specials import files as SF, rules as R  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL, MAKER, NOW  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PUB = school()
M = PUB["model"]
D5, FRI = date(2026, 10, 5), date(2026, 10, 9)

def publish_main():
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(M, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at="30 Sep 2026, 10:00"))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    store._cache.update(stamp=None, value=None)

def talk(p=6, n=3):
    return dict(date="2026-10-05", p=p, n=n, name="Welcome talk", classes=["3A"], teachers=["Mr Test Other"], room="Hall")

def special(approved=True, **kw):
    s = sp(PUB, who={"classes": ["3A"]}, **kw)
    R.put_lesson(s, M, CAL, talk())
    if approved: approve_now(s)
    return s

def subjects(pub, d=D5):
    return [x["subject"] for x in pub["model"]["lessons"] if x["d"] == 0]

publish_main()

@t
def nothing_saved_is_the_main_object():
    p = store.published()
    assert isinstance(p, store.Timetables) and p.copies == [] and p.cal == CAL
    assert p.on(D5) is p.main and store.at(p, D5) is p.main
    assert store.published() is p

@t
def approving_makes_a_new_object_that_lays():
    before = store.published()
    s = special()
    SF.save(s, MAKER)
    p = store.published()
    assert p is not before and store.published() is p
    assert "Welcome talk" in subjects(p.on(D5)) and "Welcome talk" not in subjects(p.main)
    assert p.on(FRI) is p.on(D5) and p.on(date(2026, 10, 19)) is p.main
    assert len(p.copies) == 1 and p.copies[0]["id"] == s["id"]

@t
def withdrawing_takes_it_off():
    s = SF.all_saved()[0]
    R.withdraw(s, MAKER, NOW)
    SF.save(s, MAKER)
    p = store.published()
    assert p.copies == [] and p.on(D5) is p.main and store.published().on(D5) is store.published().main

@t
def one_week_is_laid_once():
    s = special(); SF.save(s, MAKER)
    p = store.published()
    first = p.on(D5)
    assert first is not p.main
    t0 = time.perf_counter()
    for _ in range(200): assert p.on(date(2026, 10, 6)) is first
    spent = time.perf_counter() - t0
    assert spent < 0.05, spent
    print("200 .on() in one laid week: %.4f s" % spent)

@t
def drafts_alone_read_no_file_again():
    for f in os.listdir(SF.DIR): os.remove(os.path.join(SF.DIR, f))
    p0 = store.published()
    for i in range(20): SF.save(special(approved=False, name="Draft %d" % i), MAKER)
    p = store.published()
    assert p is not p0 and p.copies == [] and p.on(D5) is p.main
    opened, real = [], builtins.open
    def counting(file, *a, **k):
        if SF.DIR in str(file): opened.append(str(file))
        return real(file, *a, **k)
    builtins.open = counting
    try:
        t0 = time.perf_counter()
        for _ in range(200): assert store.published() is p
        spent = time.perf_counter() - t0
    finally:
        builtins.open = real
    assert opened == [], opened[:3]
    assert spent < 0.05, spent
    print("200 published() with 20 drafts: %.4f s" % spent)

@t
def a_changed_calendar_or_note_gives_a_new_object():
    s = special(); SF.save(s, MAKER)
    p = store.published()
    assert store.published() is p
    st = os.stat(RS.PATH)
    os.utime(RS.PATH, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
    q = store.published()
    assert q is not p and store.published() is q and q.cal == CAL
    store.published_note("k", "v")
    r = store.published()
    assert r is not q and r["meta"]["k"] == "v"
    store.write_json(RS.PATH, dict(calendar=dict(terms=[], holidays=[])))
    z = store.published()
    assert z.cal.get("terms") == [] and z.on(D5) is z.main

@t
def an_unreadable_file_is_skipped():
    store.write_json(RS.PATH, dict(calendar=CAL))
    s = special(); SF.save(s, MAKER)
    with open(os.path.join(SF.DIR, "garbage.json"), "w") as f: f.write("{not json")
    p = store.published()
    assert len(p.copies) >= 1 and "Welcome talk" in subjects(p.on(D5))

@t
def a_week_that_cannot_be_laid_keeps_the_main_timetable():
    """I2: a fault while laying a week (an approved copy no page could make: its period is not a number) gives that week the main
    timetable, logged once to stderr as a WARNING with no data in it, and the week is marked as not laid"""
    import contextlib, io, shutil
    shutil.rmtree(SF.DIR, ignore_errors=True)
    s = special(); s["approved"]["lessons"][0]["p"] = "6"
    SF.save(s, MAKER)
    p = store.published()
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        assert p.on(D5) is p.main and p.on(FRI) is p.main and store.at(p, "2026-10-07") is p.main, "the main timetable that week"
        assert p.unlaid(D5) and p.unlaid(FRI) and store.unlaid(p, "2026-10-06"), "marked as not laid"
        assert not p.unlaid(date(2026, 10, 12)) and p.on(date(2026, 10, 12)) is p.main, "another week: laid as usual (nothing on it)"
    lines = err.getvalue().splitlines()
    assert len(lines) == 1 and lines[0].startswith("WARNING: ") and "TypeError" in lines[0], lines
    assert not any(x in lines[0] for x in (s["name"], s["id"], "2026", "Oct", "Mr Test Other")), lines[0]
    assert not store.unlaid(PUB, D5) and not store.unlaid(None, D5), "a plain dict or nothing: never marked"
    shutil.rmtree(SF.DIR, ignore_errors=True)
    q = store.published()
    assert q.copies == [] and not q.unlaid(D5) and q._weeks == {}, "nothing approved: nothing laid, nothing marked"

@t
def the_lay_fault_line_names_where_it_failed_and_never_the_message():
    """R37/R43: the lay fault's one WARNING line carries the exception type and the traceback's frames (file:line and function, the
    file's name only) and never the exception's message, which may hold a name; still once per week"""
    import contextlib, io, shutil
    from specials import overlay
    shutil.rmtree(SF.DIR, ignore_errors=True)
    s = special(); SF.save(s, MAKER)
    real = overlay._special_lessons
    def broken(*a, **k): raise ValueError("Mr Private Person cannot be laid")
    overlay._special_lessons = broken
    err = io.StringIO()
    try:
        p = store.published()
        with contextlib.redirect_stderr(err):
            assert p.on(D5) is p.main and p.on(FRI) is p.main and p.unlaid(D5), "the main timetable that week, marked"
    finally:
        overlay._special_lessons = real
    lines = err.getvalue().splitlines()
    assert len(lines) == 1 and lines[0].startswith("WARNING: ") and "ValueError" in lines[0], lines
    assert "Mr Private Person" not in lines[0] and "cannot be laid" not in lines[0], "never the message: " + lines[0]
    assert "store.py:" in lines[0] and " on" in lines[0] and "overlay.py:" in lines[0] and "lay_on" in lines[0], "the frames, file:line and function: " + lines[0]
    assert "broken" in lines[0], "down to the frame that raised: " + lines[0]
    assert os.path.sep + "Users" not in lines[0] and ROOT not in lines[0], "a file's name only, never its folder: " + lines[0]
    shutil.rmtree(SF.DIR, ignore_errors=True)

print(f"{COUNT} special timetable store checks passed")
