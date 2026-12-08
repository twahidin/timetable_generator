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
from relief import lessons as RLS, settings as RS  # noqa: E402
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

print(f"{COUNT} temp timetable checks passed")
