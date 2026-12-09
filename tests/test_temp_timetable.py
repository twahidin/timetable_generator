"""Plain-assert tests for the published timetables' one door for a date (store.Timetables, store.at):
.venv/bin/python tests/test_temp_timetable.py
`--write` writes tests/temp_snapshot.json (what today's readers give on the sample school) instead of comparing."""
import contextlib, json, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4),
                  TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402
from exams import fake as F, days as D, make as MK, relief_links as RL, schedules as SC  # noqa: E402
import exams.published as PB  # noqa: E402
from relief import lessons as RLS, settings as RS, free as FR  # noqa: E402
from specials import rules as R  # noqa: E402
from specials_fixture import school, sp, approve_now  # noqa: E402
from datetime import date, timedelta  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

SNAPSHOT = os.path.join(ROOT, "tests", "temp_snapshot.json")

@contextlib.contextmanager
def published(pub):
    old = store.published; store.published = lambda: pub
    try: yield
    finally: store.published = old

@contextlib.contextmanager
def counted_ids():
    """secrets.token_hex answers 1, 2, 3 ... while the snapshot is built, so its ids are the same every run"""
    old, n = secrets.token_hex, [0]
    def fake(k=None):
        n[0] += 1
        return "%0*x" % ((k or 16) * 2, n[0])
    secrets.token_hex = fake
    try: yield
    finally: secrets.token_hex = old

@contextlib.contextmanager
def school_today(d):
    old = RLS.today; RLS.today = lambda: d
    try: yield
    finally: RLS.today = old

def main_pub():
    p = F.sample_pub(); p["meta"]["published_at"] = "30 Sep 2026, 10:00"; return p

def main_school():
    """the sample school with the grid and indexes a special timetable needs, stamped as main_pub is"""
    p = school(); p["meta"]["published_at"] = "30 Sep 2026, 10:00"; return p

DATES = [date(2026, 10, 5) + timedelta(days=i) for i in range(12) if (date(2026, 10, 5) + timedelta(days=i)).weekday() < 5]
SCHOOL = [d for d in DATES if d != date(2026, 10, 12)]
D5, D6 = date(2026, 10, 5), date(2026, 10, 6)

def _plain(o):
    """dates ISO and sets sorted; anything else unexpected is a fault (a wrapper object must never be stringified in)"""
    if isinstance(o, date): return o.isoformat()
    if isinstance(o, (set, frozenset)): return sorted(o)
    raise TypeError("not JSON: " + type(o).__name__)

def _json(x):
    """tuples as lists, dates ISO, so the answers compare with what json.load gives"""
    return json.loads(json.dumps(x, default=_plain))

def _try(f, *a):
    try: return f(*a)
    except ValueError as e: return dict(error=str(e))

def _committee():
    c = A.app.test_client()
    r = c.post("/login", data={"code": os.environ["COMMITTEE_CODE"]}); assert r.status_code == 302
    return c

def answers(pub):
    """what today's readers give for pub, as plain JSON: Mon 5 - Fri 16 Oct 2026, today = Thu 1 Oct"""
    cal = F.CAL
    with counted_ids(), school_today(date(2026, 10, 1)), published(pub):
        os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
        store.write_json(RS.PATH, dict(calendar=cal))
        import shutil; shutil.rmtree(SC.DIR, ignore_errors=True)
        s = F.approved_exam(pub)
        SC.save(s, pub, cal, "Ms Grace Yeo")
        names = [n for n, _ in F.TEACHERS]
        out = dict(on_date={}, teaching_periods={}, exams={}, links={}, api={})
        for n in names:
            out["on_date"][n] = {d.isoformat(): _try(RLS.on_date, pub, cal, n, d) for d in DATES}
            out["teaching_periods"][n] = {d.isoformat(): RLS.teaching_periods(pub, cal, n, d) for d in (D5, date(2026, 10, 12))}
        ex = out["exams"]
        ex["day_view"] = {d.isoformat(): D.day_view(pub, cal, s, d.isoformat()) for d in (D5, D6)}
        ex["merged_view"] = {d.isoformat(): D.merged_view(pub, cal, [s], d.isoformat()) for d in (D5, D6)}
        ex["lesson_lists"] = MK.lesson_lists(pub, cal, s)
        ex["published_day"] = {d.isoformat(): PB.day(pub, cal, [s], d.isoformat(), True) for d in SCHOOL}
        links = RL.Links(pub, cal, [s])
        out["links"]["stopped"] = {n: [dict(key=x["key"], why=links.stopped(x)) for x in RLS.on_date(pub, cal, n, D5)] for n in names}
        out["links"]["busy"] = {n: links.busy(n, D5, 0, 26) for n in names}
        c = _committee()
        for k, url in (("day", "/api/day?date=2026-10-05"), ("today", "/api/today")):
            r = c.get(url); out["api"][k] = dict(status=r.status_code, json=r.get_json())
        return _json(out)

if __name__ == "__main__" and "--write" in sys.argv:
    with open(SNAPSHOT, "w") as f: json.dump(answers(main_pub()), f, sort_keys=True, indent=1); f.write("\n")
    print("wrote", SNAPSHOT)
    sys.exit(0)

@t
def nothing_laid_on_same_answers():
    """with nothing laid on, every reader given store.Timetables(main) answers as on main 91b2599 (the snapshot)"""
    with open(SNAPSHOT) as f: want = json.load(f)
    T = store.Timetables(main_pub())
    assert T.on(D5) is T.main and store.at(T, D5) is T.main and store.at(T, "2026-10-19") is T.main   # the main object itself, never a copy
    got = answers(T)
    for k in want: assert got[k] == want[k], "changed: " + k
    assert got == want

# ------------------------------------------------------------------------------- the store lays approved special timetables
SCH = main_school()
A_ = "Ms Aisha Rahman"
MON, FRI = "2026-10-05", "2026-10-09"

def talk(iso, p, n=2, classes=("3A", "3B"), name="Orientation", teachers=(A_,), room="Hall"):
    return dict(date=iso, p=p, n=n, name=name, classes=list(classes), teachers=list(teachers), room=room)

def copy_for(who, first, last, lessons=(), start="empty"):
    """an approved copy: a special timetable for who over first..last with the lessons put in"""
    s = sp(SCH, who=who, first=first, last=last, start=start)
    for x in lessons: R.put_lesson(s, SCH["model"], F.CAL, x)
    return R.as_approved(approve_now(s))

def laid(*copies):
    return store.Timetables(main_school(), list(copies), F.CAL)

def orientation(first=MON, last=FRI):
    """Sec 3 empty for the dates, with Orientation for 3A and 3B at Mon periods 14-15 with Ms Aisha Rahman"""
    return copy_for({"levels": ["Sec 3"]}, first, last, [talk(MON, 14)] if first == MON else [])

def _names(xs): return [x["subject"] for x in xs]

@t
def laid_answers_the_same_outside_its_dates():
    """a copy dated 19-23 Oct changes nothing the snapshot reads (5-16 Oct), and the days outside it are the main object"""
    with open(SNAPSHOT) as f: want = json.load(f)
    T = laid(copy_for({"levels": ["Sec 3"]}, "2026-10-19", "2026-10-23"))
    assert T.on(D5) is T.main and store.at(T, D5) is T.main and store.at(T, "2026-10-16") is T.main
    assert T.on("2026-10-21") is not T.main
    got = answers(T)
    for k in want: assert got[k] == want[k], "changed: " + k
    assert got == want

@t
def store_at_gives_the_main_object():
    T = laid()
    assert T.on(D5) is T.main and store.at(T, D5) is T.main
    L = laid(orientation())
    assert store.at(L, D5) is not L.main and store.at(L, date(2026, 10, 19)) is L.main
    assert L.on(D5) is L.on(date(2026, 10, 9)) is L.on("2026-10-07")   # one week, laid once
    assert set(L) == set(L.main) and all(L[k] is L.main[k] for k in L.main)
    N = store.Timetables(main_school(), [orientation()], dict(terms=[], holidays=[]))
    assert N.on(D5) is N.main and N._weeks == {}

@t
def relief_reads_the_laid_week():
    C = orientation(); L = laid(C)
    with school_today(date(2026, 10, 1)):
        on5 = RLS.on_date(L, F.CAL, A_, D5)
        assert "Orientation" in _names(on5) and "English" not in _names(on5), on5
        x = next(x for x in on5 if x["subject"] == "Orientation")
        assert x["special"] == C["id"], x
        main_on = RLS.on_date(L.main, F.CAL, A_, D5)
        assert "English" in _names(main_on) and "special" not in main_on[0]
        assert [y for y in on5 if y["subject"] != "Orientation"] == [y for y in main_on if y["subject"] != "English"]
        assert RLS.on_date(L, F.CAL, A_, date(2026, 10, 19)) == RLS.on_date(L.main, F.CAL, A_, date(2026, 10, 19))

@t
def teaching_periods_over_the_laid_week():
    L = laid(orientation())
    with school_today(date(2026, 10, 1)):
        for n, _ in F.TEACHERS:
            want = sum(sum(x["n"] for x in RLS.on_date(L, F.CAL, n, D5 + timedelta(days=i))) for i in range(5))
            assert RLS.teaching_periods(L, F.CAL, n, D5) == want, n
        assert RLS.teaching_periods(L, F.CAL, "Mr Ivan Lee", D5) == RLS.teaching_periods(L.main, F.CAL, "Mr Ivan Lee", D5) - 2   # his Tue 3A English made way

@t
def half_week_two_levels():
    """Review Focus 4: Sec 3 on Mon-Tue and Sec 4 on Wed-Fri: the week grid, week so far and each day agree"""
    a = copy_for({"levels": ["Sec 3"]}, "2026-10-05", "2026-10-06", [talk("2026-10-05", 14), talk("2026-10-06", 14)])
    b = copy_for({"levels": ["Sec 4"]}, "2026-10-07", "2026-10-09", [talk("2026-10-08", 14, classes=("4A",), teachers=("Mr Daniel Koh",), name="Careers")])
    T = laid(a, b)
    assert T.on("2026-10-05") is T.on("2026-10-09") is T.on(date(2026, 10, 7))
    w = T.on(D5)
    mon = [x for x in w["model"]["lessons"] if x["d"] == 0]
    thu = [x for x in w["model"]["lessons"] if x["d"] == 3]
    assert "Orientation" in _names(mon) and "Careers" not in _names(mon)
    assert "Careers" in _names(thu) and "Orientation" not in _names(thu)
    assert not [x for x in mon if "3A" in x["classes"] and x["subject"] == "English"]
    sec4 = lambda xs: [x for x in xs if x["classes"] == ["4A"] and x["level"] == "Sec 4"]
    assert sec4(mon) and sec4(mon) == sec4(x for x in T.main["model"]["lessons"] if x["d"] == 0), "Sec 4 keeps Monday"
    with school_today(date(2026, 10, 1)):
        fri = date(2026, 10, 9)
        for n in (A_, "Mr Daniel Koh"):
            days = [RLS.on_date(T, F.CAL, n, D5 + timedelta(days=i)) for i in range(5)]
            assert RLS.teaching_periods(T, F.CAL, n, fri) == sum(x["n"] for ds in days for x in ds), n
            assert FR.week_so_far(T, F.CAL, [], n, fri) == RLS.teaching_periods(T, F.CAL, n, fri)
        mon_a = RLS.on_date(T, F.CAL, A_, D5)
        assert "Orientation" in _names(mon_a)
        orient = sum(x["n"] for i in range(2) for x in RLS.on_date(T, F.CAL, A_, D5 + timedelta(days=i)) if x["subject"] == "Orientation")
        assert orient == 4 and FR.week_so_far(T, F.CAL, [], A_, fri) == RLS.teaching_periods(T.main, F.CAL, A_, fri) \
            - sum(x["n"] for i in range(2) for x in RLS.on_date(T.main, F.CAL, A_, D5 + timedelta(days=i)) if "3A" in x["classes"] and not x["others"]) + orient
        careers = RLS.on_date(T, F.CAL, "Mr Daniel Koh", date(2026, 10, 8))
        assert "Careers" in _names(careers) and "Mathematics" not in [x["subject"] for x in careers if x["classes"] == ["4A"]]
        assert "Careers" not in _names(RLS.on_date(T, F.CAL, "Mr Daniel Koh", D5))

@t
def exam_day_views_use_the_laid_lessons():
    L = laid(orientation())
    s = F.approved_exam(SCH)
    lessons = D.day_view(L, F.CAL, s, MON)["lessons"]
    assert "Orientation" in _names(lessons) and not [x for x in lessons if x["subject"] == "English" and x["classes"] == ["3A"]], _names(lessons)
    assert "Orientation" not in _names(D.day_view(L.main, F.CAL, s, MON)["lessons"])
    assert "Orientation" in _names(D.merged_view(L, F.CAL, [s], MON)["lessons"])
    assert "Orientation" not in _names(D.merged_view(L, F.CAL, [s], "2026-10-19")["lessons"])

@t
def exam_on_top():
    """rule 8: an exam over a special lesson's period stops it; the lesson's row is not running"""
    c = copy_for({"classes": ["3A"]}, MON, FRI, [talk(MON, 2, 1, classes=("3A",), teachers=(A_,), room="Hall")])
    L = laid(c)
    s = F.approved_exam(SCH)          # Sec 3 sits 07:50 on: period 2 is 08:20-08:40
    rows = D.merged_view(L, F.CAL, [s], MON)["lessons"]
    sp_rows = [r for r in rows if r["subject"] == "Orientation"]
    assert len(sp_rows) == 1 and sp_rows[0]["stopped"] and not sp_rows[0]["running"], sp_rows
    assert not [r for r in rows if r["classes"] == ["3A"] and r["subject"] != "Orientation" and r["running"]]

@t
def lesson_lists_and_links_read_the_laid_week():
    L = laid(orientation())
    s = F.approved_exam(SCH)
    ll = MK.lesson_lists(L, F.CAL, s)
    assert [x for x in ll["none"] + ll["backup"] + ll["runs"] if x["subject"] == "Orientation"]
    with school_today(date(2026, 10, 1)):
        orient = next(x for x in RLS.on_date(L, F.CAL, A_, D5) if x["subject"] == "Orientation")
        assert RL.Links(L, F.CAL, []).stopped(orient) == ""

@t
def changed_after_the_special_is_withdrawn():
    with school_today(date(2026, 10, 1)):
        L = laid(orientation())
        key = next(x["key"] for x in RLS.on_date(L, F.CAL, A_, D5) if x["subject"] == "Orientation")
        stored = dict(date=MON, key=key)
        assert RLS.still_there(L, F.CAL, A_, stored)
        assert not RLS.still_there(laid(), F.CAL, A_, stored)

@t
def absences_mark_changed_lessons():
    import relief.absences as AB
    with school_today(date(2026, 10, 1)):
        L = laid(orientation())
        x = next(x for x in RLS.on_date(L, F.CAL, A_, D5) if x["subject"] == "Orientation")
        rec = dict(teacher=A_, lessons=[dict(date=MON, key=x["key"])])
        assert [y["changed"] for y in AB.matches_now(rec, L, F.CAL)["lessons"]] == [False]
        assert [y["changed"] for y in AB.matches_now(rec, laid(), F.CAL)["lessons"]] == [True]

@t
def free_then_reads_the_laid_week():
    L = laid(orientation())
    S = dict(fat_role="", limits=dict(fat_per_day=3, other_per_day=None, never=[]), calendar=F.CAL)
    need = lambda p, d: dict(date=d, day="Odd Mon", p=p, n=1, subject="Mathematics", classes=["4A"], key="k", level="Sec 4")
    with school_today(date(2026, 10, 1)):
        for pp, busy in ((14, True), (15, True), (12, False)):
            got = FR.free_then(L, S, [], need(pp, D5), "Mr Daniel Koh")
            assert (A_ in got["teaching"]) == busy, (pp, got["teaching"])

@t
def laid_weeks_are_cached_on_the_object():
    import time
    L = laid(orientation())
    first = L.on(D5)
    assert L.on(D6) is first and list(L._weeks) == ["2026-10-05"]
    t0 = time.perf_counter()
    for _ in range(200): L.on(date(2026, 10, 7))
    assert time.perf_counter() - t0 < 0.05
    assert L.on("2026-10-19") is L.main

@t
def fresh_interpreters_import_in_any_order():
    import subprocess
    for stmt in ("import store", "import app", "import specials.overlay"):
        r = subprocess.run([sys.executable, "-c", stmt], cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, DATA_DIR=tempfile.mkdtemp(), PYTHONPATH=ROOT))
        assert r.returncode == 0, (stmt, r.stderr[-400:])

print(f"{COUNT} temp timetable checks passed")
