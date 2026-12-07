"""Plain-assert tests for temporary timetables: .venv/bin/python tests/test_temp_timetable.py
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
def today_is_frozen():
    with open(SNAPSHOT) as f: want = json.load(f)
    got = answers(main_pub())
    for k in want: assert got[k] == want[k], "changed: " + k
    assert got == want

import timetables as TT  # noqa: E402

def _refused(f, *a):
    try: f(*a)
    except TT.Refused as e: return str(e)
    raise AssertionError("not refused")

def V(i, name, first, last): return dict(id=i, name=name, first=first, last=last)
T1 = "2026-10-01"

@t
def span_text_forms():
    assert TT.span_text("2027-01-04", "2027-01-08") == "Mon 4 – Fri 8 Jan 2027"
    assert TT.span_text("2027-01-04", "2027-01-04") == "Mon 4 Jan 2027"
    assert TT.span_text("2026-12-28", "2027-01-08") == "Mon 28 Dec 2026 – Fri 8 Jan 2027"
    assert TT.span_text("2027-01-04", "2027-01-08", year=False) == "Mon 4 – Fri 8 Jan"
    assert TT.next_weekday("2027-01-08") == "2027-01-11"
    assert TT.next_weekday("2027-01-04") == "2027-01-05"

@t
def plan_refusals():
    P = lambda *a: _refused(TT.plan_publish, *a)
    assert P([], True, "  ", "x", "y", T1) == "Give the timetable a name."
    assert P([], True, "a" * 61, "2026-10-05", "2026-10-06", T1) == "A name can be at most 60 characters."
    assert TT.plan_publish([], True, "a" * 60, "2026-10-05", "2026-10-06", T1)["name"] == "a" * 60
    assert P([], True, "W", "", "2026-10-06", T1) == "Pick a first and a last date."
    assert P([], True, "W", "2026-10-05", "nope", T1) == "Pick a first and a last date."
    assert P([], True, "W", "2026-10-07", "2026-10-06", T1) == "The first date is after the last date."
    assert P([], True, "W", "2026-09-07", "2026-09-30", T1) == "The last date is before today."
    assert P([], False, "W", "2026-10-05", "2026-10-06", T1) == "Publish the main timetable first."
    assert P([V("a", "Sports week", "2026-10-05", "2026-10-09")], True, "W", "2026-10-07", "2026-10-08", T1) \
        == "These dates overlap Sports week (Mon 5 – Fri 9 Oct 2026)."

@t
def plan_moves_a_past_first_date():
    r = TT.plan_publish([], True, " W ", "2026-09-28", "2026-10-09", T1)
    assert r["first"] == T1 and r["moved"] is True and r["name"] == "W" and r["replaces"] == ""
    r = TT.plan_publish([], True, "W", "2026-10-05", "2026-10-09", T1)
    assert r["first"] == "2026-10-05" and r["moved"] is False

@t
def plan_replaces_by_name():
    vs = [V("a", "Orientation week", "2026-10-05", "2026-10-09")]
    r = TT.plan_publish(vs, True, " orientation WEEK ", "2026-10-07", "2026-10-16", "2026-10-07")
    assert r["end"] == {"a": "2026-10-06"} and r["remove"] == [] and r["name"] == "orientation WEEK"
    assert r["replaces"] == "This replaces Orientation week (Mon 5 – Fri 9 Oct 2026)."
    r = TT.plan_publish(vs, True, " orientation WEEK ", "2026-10-07", "2026-10-16", T1)
    assert r["remove"] == ["a"] and r["end"] == {}
    r = TT.plan_publish(vs, True, "orientation week", "2026-10-08", "2026-10-16", "2026-10-07")
    assert r["end"] == {"a": "2026-10-07"}
    ended = [V("a", "Orientation week", "2026-10-05", "2026-10-09")]
    r = TT.plan_publish(ended, True, "Orientation week", "2026-10-12", "2026-10-16", "2026-10-12")
    assert r["end"] == {} and r["remove"] == [] and r["replaces"] == ""

@t
def plan_replaces_a_running_one():   # ruling 29: a running one ends yesterday unless the new dates start inside it or on its next weekday
    vs, today = [V("a", "Orientation week", "2027-01-04", "2027-01-08")], "2027-01-06"         # Mon 4 - Fri 8 Jan, today Wed 6 Jan
    DURING, REP = "From today the main timetable is in use. Days before today keep Orientation week.", "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027)."
    r = TT.plan_publish(vs, True, "Orientation week", "2027-01-18", "2027-01-22", today)        # moved to a later week: it ends yesterday
    assert r["end"] == {"a": "2027-01-05"} and r["remove"] == [] and r["replaces"] == REP and r["replaces_today"] == DURING, r
    r = TT.plan_publish(vs, True, "Orientation week", "2027-01-12", "2027-01-15", today)        # Tue 12: a school day after its next weekday
    assert r["end"] == {"a": "2027-01-05"} and r["replaces_today"] == DURING, r
    r = TT.plan_publish(vs, True, "Orientation week", "2027-01-07", "2027-01-15", today)        # inside its dates: the day before the new first
    assert r["end"] == {"a": "2027-01-06"} and r["replaces"] == REP and r["replaces_today"] == "", r
    for first in ("2027-01-09", "2027-01-11"):                                                 # Mon 11 is Fri 8's next weekday (Sat 9 too): it runs to its own last
        r = TT.plan_publish(vs, True, "Orientation week", first, "2027-01-15", today)
        assert r["end"] == {"a": "2027-01-08"} and r["replaces"] == REP and r["replaces_today"] == "", r
    r = TT.plan_publish(vs, True, "Orientation week", "2027-01-04", "2027-01-15", today)        # a first date moved to today: inside, as before
    assert r["first"] == today and r["moved"] is True and r["end"] == {"a": "2027-01-05"} and r["replaces_today"] == "", r
    ahead = vs + [V("b", "orientation week", "2027-01-11", "2027-01-15")]                       # its run goes on 11-15 Jan; moved past both
    r = TT.plan_publish(ahead, True, "Orientation week", "2027-01-18", "2027-01-22", today)
    assert r["end"] == {"a": "2027-01-05"} and r["remove"] == ["b"] and r["replaces_today"] == DURING, r
    assert r["replaces"] == "This replaces Orientation week (Mon 4 – Fri 15 Jan 2027)."
    r = TT.plan_publish(ahead, True, "Orientation week", "2027-01-13", "2027-01-22", today)     # inside the next one only: the running one is not continued
    assert r["end"] == {"a": "2027-01-05"} and r["remove"] == ["b"] and r["replaces_today"] == DURING, r
    r = TT.plan_publish(vs, True, "Orientation week", "2027-01-18", "2027-01-22", "2026-12-15")  # none running: removed, nothing to say
    assert r["remove"] == ["a"] and r["end"] == {} and r["replaces_today"] == ""
    assert TT.plan_publish([], True, "W", "2027-01-18", "2027-01-22", today)["replaces_today"] == ""

@t
def chains_go_on_over_a_weekend():   # ruling 29: a run of one name goes on with one that starts on its next weekday
    fri_mon = [V("a", "W", "2027-01-04", "2027-01-08"), V("b", "w", "2027-01-11", "2027-01-15")]
    assert TT.current(fri_mon, "2027-01-06") == [dict(name="W", first="2027-01-04", last="2027-01-15", ids=["a", "b"], ended=False)]
    r = TT.plan_take_off(fri_mon, "W", "2027-01-06")
    assert r["end"] == {"a": "2027-01-05"} and r["remove"] == ["b"] and r["text"].startswith("From today")
    assert TT.plan_take_off(fri_mon, "W", "2027-01-11")["text"].startswith("From today")       # b starts today, its run began 4 Jan
    tue = [V("a", "W", "2027-01-04", "2027-01-08"), V("b", "W", "2027-01-12", "2027-01-15")]    # Mon 11 between them: two rows
    assert [r["ids"] for r in TT.current(tue, "2026-12-15")] == [["a"], ["b"]]

@t
def plan_overlap():
    vs = [V("s", "Sports week", "2026-10-12", "2026-10-16")]
    assert _refused(TT.plan_publish, vs, True, "W", "2026-10-14", "2026-10-20", T1) == "These dates overlap Sports week (Mon 12 – Fri 16 Oct 2026)."
    assert TT.plan_publish(vs, True, "W", "2026-10-19", "2026-10-20", T1)["first"] == "2026-10-19"
    old = [V("s", "Sports week", "2026-09-14", "2026-09-18")]
    assert TT.plan_publish(old, True, "W", "2026-09-16", "2026-10-20", T1)["first"] == T1

@t
def take_off_plans():
    vs = [V("a", "Orientation week", "2026-10-05", "2026-10-09")]
    r = TT.plan_take_off(vs, "orientation week", T1)
    assert r["remove"] == ["a"] and r["end"] == {} and r["text"] == "Orientation week will be taken off. Its dates use the main timetable."
    r = TT.plan_take_off(vs, "Orientation week", "2026-10-07")
    assert r["end"] == {"a": "2026-10-06"} and r["remove"] == [] and r["text"] == "From today the main timetable is in use. Days before today keep Orientation week."
    assert _refused(TT.plan_take_off, vs, "Orientation week", "2026-10-10") == "Orientation week has ended, so there is nothing to take off."
    assert _refused(TT.plan_take_off, [], "Nothing", T1) == "Nothing has ended, so there is nothing to take off."

@t
def periods_compare():
    import copy
    m = F.sample_pub()["model"]; c = copy.deepcopy(m)
    assert TT.same_periods(m, c)
    c["times"][3][0] = "9.99"; assert not TT.same_periods(m, c)
    c = copy.deepcopy(m); c["NP"] = 25; assert not TT.same_periods(m, c)
    c = copy.deepcopy(m); c["days"][0] = "Monday"; assert not TT.same_periods(m, c)
    c = copy.deepcopy(m); c["school"]["start_time"] = "07:50"; assert not TT.same_periods(m, c)
    c = copy.deepcopy(m); c["school"]["period_minutes"] = 30; assert not TT.same_periods(m, c)

@t
def calendar_words():
    g = TT.calendar_gaps(F.CAL, "2026-11-23", "2026-11-27")
    assert g == ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]
    assert TT.gaps_warning(g) == "Mon 23 – Fri 27 Nov 2026 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days."
    assert TT.calendar_gaps(F.CAL, "2026-10-12", "2026-10-12") == []
    assert TT.gaps_warning([]) == ""
    assert TT.gaps_warning(["2026-11-23"]) == "Mon 23 Nov 2026 is not in any term in the school calendar. Add the term in Relief settings, or that day is not a school day."
    g = TT.calendar_gaps(F.CAL, "2026-11-19", "2026-12-01")
    assert g[0] == "2026-11-23" and len(g) == 7   # the weekend does not break the run
    assert TT.gaps_warning(g).startswith("Mon 23 Nov 2026 – Tue 1 Dec 2026 are not")
    assert TT.calendar_gaps(F.CAL, "2026-11-20", "2026-11-24") == ["2026-11-23", "2026-11-24"]
    assert TT.main_calendar_warning(F.CAL, "2026-11-23") == "The school calendar has no term after Fri 20 Nov 2026. Add the next term in Relief settings, or no day after it is a school day."
    assert TT.main_calendar_warning(F.CAL, "2026-11-20") == ""
    assert TT.main_calendar_warning(dict(terms=[], holidays=[]), T1) == "The school calendar has no terms. Add them in Relief settings, or no day is a school day."
    assert TT.days_sentence("2027-01-04", "2027-01-08", []) == ""
    assert TT.days_sentence("2027-01-04", "2027-01-08", ["Odd Mon", "Odd Tue"]) == "Mon 4 – Fri 8 Jan 2027 use these timetable days: Odd Mon, Odd Tue."

@t
def current_rows():
    vs = [V("a", "Orientation week", "2026-10-05", "2026-10-06"), V("b", "orientation week", "2026-10-07", "2026-10-09"),
          V("c", "Sports week", "2026-09-14", "2026-09-18"), V("d", "Open day", "2026-10-19", "2026-10-20")]
    rows = TT.current(vs, "2026-10-07")
    assert [r["name"] for r in rows] == ["Orientation week", "Open day", "Sports week"]
    assert rows[0] == dict(name="Orientation week", first="2026-10-05", last="2026-10-09", ids=["a", "b"], ended=False)
    assert [r["ended"] for r in rows] == [False, False, True]
    rows = TT.current(vs, "2026-10-10")
    assert [r["name"] for r in rows] == ["Open day", "Orientation week", "Sports week"] and rows[1]["ended"]

@t
def take_off_the_day_after_a_mid_week_replace():   # Task 4: a name whose days have started gives the "during" sentence
    vs = [V("a", "Orientation week", "2026-10-05", "2026-10-06"), V("b", "Orientation week", "2026-10-07", "2026-10-09")]
    r = TT.plan_take_off(vs, "orientation week", "2026-10-07")     # a has ended, b starts today
    assert r["remove"] == ["b"] and r["end"] == {} and r["text"] == "From today the main timetable is in use. Days before today keep Orientation week."
    assert r["name"] == "Orientation week"                           # the name as kept, for the History line
    r = TT.plan_take_off(vs, "Orientation week", "2026-10-08")
    assert r["end"] == {"b": "2026-10-07"} and r["remove"] == [] and r["text"].startswith("From today")
    r = TT.plan_take_off(vs, "Orientation week", T1)                # neither has started
    assert sorted(r["remove"]) == ["a", "b"] and r["text"] == "Orientation week will be taken off. Its dates use the main timetable."
    years = [V("x", "Orientation week", "2026-01-05", "2026-01-09"), V("y", "Orientation week", "2027-01-04", "2027-01-08")]
    r = TT.plan_take_off(years, "Orientation week", "2026-12-15")    # last year's has started, but it is another row
    assert r["remove"] == ["y"] and r["end"] == {} and r["text"] == "Orientation week will be taken off. Its dates use the main timetable."

@t
def current_rows_are_chains():   # Task 4: one row per run of same-name versions, each starting the day after the one before
    years = [V("x", "Orientation week", "2026-01-05", "2026-01-09"), V("y", "orientation week", "2027-01-04", "2027-01-08")]
    assert TT.current(years, "2026-12-15") == [dict(name="orientation week", first="2027-01-04", last="2027-01-08", ids=["y"], ended=False),
                                               dict(name="Orientation week", first="2026-01-05", last="2026-01-09", ids=["x"], ended=True)]
    gap = [V("a", "W", "2026-10-05", "2026-10-06"), V("b", "w", "2026-10-08", "2026-10-09")]       # 7 Oct between them: two rows
    assert [(r["ids"], r["first"], r["last"]) for r in TT.current(gap, T1)] == [(["a"], "2026-10-05", "2026-10-06"), (["b"], "2026-10-08", "2026-10-09")]
    three = [V("c", "W", "2026-10-09", "2026-10-09"), V("a", "W", "2026-10-05", "2026-10-06"), V("b", "W", "2026-10-07", "2026-10-08")]
    assert TT.current(three, "2026-10-09") == [dict(name="W", first="2026-10-05", last="2026-10-09", ids=["a", "b", "c"], ended=False)]
    assert TT.current(three, "2026-10-10")[0]["ended"] is True and TT.current([], T1) == []

# ------------------------------------------------------------------------------- Task 3: the store's Timetables
def week_pub():
    """orientation week: 3A's Mon English (id 0) and Mr Ivan Lee's Tue English (id 9) are gone; a new lesson
    "Orientation" for 3A and 3B, Mon periods 14-15, Ms Aisha Rahman, Hall"""
    p = main_pub()
    m = p["model"]; m["lessons"] = [x for x in m["lessons"] if x["id"] not in (0, 9)]
    m["lessons"].append(dict(id=10, d=0, p=14, n=2, level="Sec 3", block="", classes=["3A", "3B"], subject="Orientation",
                             group="Entire Class", teachers=["Ms Aisha Rahman"], room="Hall", ext=False, rain=""))
    p["meta"]["published_at"] = "1 Oct 2026, 09:00"; p["views"] = {}; return p

def book(*versions):
    """versions: (first, last) or (first, last, name, id)"""
    return store.Timetables(main_pub(), [dict(id=v[3] if len(v) > 3 else "%012x" % i, name=v[2] if len(v) > 2 else "Orientation week",
                                              first=v[0], last=v[1], published_at="1 Oct 2026, 09:00", pub=week_pub())
                                         for i, v in enumerate(versions, 1)])

@t
def no_version_same_answers():
    with open(SNAPSHOT) as f: want = json.load(f)
    assert answers(store.Timetables(main_pub(), [])) == want
    assert answers(book(("2026-10-19", "2026-10-23"))) == want

@t
def on_is_inclusive():
    T = book(("2026-10-19", "2026-10-23")); w = T.versions[0]["pub"]
    assert T.on("2026-10-19") is w and T.on(date(2026, 10, 23)) is w and T.on("2026-10-21") is w
    assert T.on("2026-10-18") is T.main and T.on("2026-10-24") is T.main and T.on(date(2026, 10, 26)) is T.main
    p = F.sample_pub()
    assert store.at(p, "2026-10-19") is p and store.at(None, "2026-10-19") is None
    assert store.at(T, "2026-10-20") is w and store.at(T, date(2026, 10, 5)) is T.main

@t
def timetables_holds_the_main_dict():
    m = main_pub(); T = store.Timetables(m, [])
    assert isinstance(T, dict) and T.main is m and set(T) == set(m) and T.versions == []
    assert all(T[k] is m[k] for k in m)                    # the same meta, model, codes and views objects
    assert json.loads(json.dumps(T, default=_plain)) == json.loads(json.dumps(m, default=_plain))
    T["views"][("view", "x")] = "page"; assert m["views"][("view", "x")] == "page"

@t
def live_and_version():
    T = book(("2026-10-19", "2026-10-23"), ("2026-10-05", "2026-10-09", "Sports week", "aaaaaaaaaaaa"))
    assert [v["id"] for v in T.versions] == ["aaaaaaaaaaaa", "%012x" % 1]     # sorted by first date
    assert T.live("2026-10-12") == [(None, T.main), ("%012x" % 1, T.versions[1]["pub"])]
    assert T.live(date(2026, 10, 9)) == [(None, T.main), ("aaaaaaaaaaaa", T.versions[0]["pub"]), ("%012x" % 1, T.versions[1]["pub"])]
    assert T.version("aaaaaaaaaaaa") is T.versions[0] and T.version("bbbbbbbbbbbb") is None and T.version(None) is None
    assert T.on("2026-10-07") is T.versions[0]["pub"]                         # an ended one still reads its own days

def _names(xs): return [x["subject"] for x in xs]

@t
def relief_reads_the_temporary_week_ahead():
    T, A_ = book(("2026-10-19", "2026-10-23")), "Ms Aisha Rahman"
    with school_today(date(2026, 10, 1)):
        on19 = RLS.on_date(T, F.CAL, A_, date(2026, 10, 19))
        assert "Orientation" in _names(on19) and "English" not in _names(on19), on19
        on26 = RLS.on_date(T, F.CAL, A_, date(2026, 10, 26))
        assert on26 == RLS.on_date(T.main, F.CAL, A_, date(2026, 10, 26)) and "Orientation" not in _names(on26)   # Even Mon: none of hers
        on2 = RLS.on_date(T, F.CAL, A_, date(2026, 11, 2))                 # the next Odd Mon: the main timetable's English
        assert "English" in _names(on2) and "Orientation" not in _names(on2), on2
        orient = next(x for x in on19 if x["subject"] == "Orientation")
        assert RL.Links(T, F.CAL, []).stopped(orient) == ""
        # a schedule holding 19 Oct makes Links read the dated model's rows (no IndexError, keys of the version's lessons)
        s = json.loads(json.dumps(F.approved_exam(T.main)).replace("2026-10-05", "2026-10-19").replace("2026-10-06", "2026-10-20"))
        L = RL.Links(T, F.CAL, [s]); day = L._day("2026-10-19")
        assert orient["key"] in day["runs"] and day["day"] == "Odd Mon", day["runs"]
        # free_then: a lesson on 19 Oct sees Ms Aisha Rahman busy at periods 14-15 (teaching), free at 12
        S = dict(fat_role="", limits=dict(fat_per_day=3, other_per_day=None, never=[]), calendar=F.CAL)
        need = lambda p, d: dict(date=d, day="Odd Mon", p=p, n=1, subject="Mathematics", classes=["4A"], key="k", level="Sec 4")
        for pp, busy in ((14, True), (15, True), (12, False)):
            got = FR.free_then(T, S, [], need(pp, date(2026, 10, 19)), "Mr Daniel Koh")
            assert (A_ in got["teaching"]) == busy, (pp, got["teaching"])
        got = FR.free_then(T, S, [], need(14, date(2026, 10, 26)), "Mr Daniel Koh")
        assert A_ not in got["teaching"]

@t
def teaching_periods_across_the_edge():
    T = book(("2026-10-22", "2026-10-23")); w = T.versions[0]["pub"]; mon = date(2026, 10, 19)
    with school_today(date(2026, 10, 1)):
        for n, _ in F.TEACHERS:
            want = sum(sum(x["n"] for x in RLS.on_date(T.main, F.CAL, n, mon + timedelta(days=i))) for i in range(3)) \
                 + sum(sum(x["n"] for x in RLS.on_date(w, F.CAL, n, mon + timedelta(days=i))) for i in (3, 4))
            assert RLS.teaching_periods(T, F.CAL, n, mon) == want, n

@t
def changed_after_take_off():
    A_ = "Ms Aisha Rahman"
    with school_today(date(2026, 10, 1)):
        T = book(("2026-10-19", "2026-10-23"))
        key = next(x["key"] for x in RLS.on_date(T, F.CAL, A_, date(2026, 10, 19)) if x["subject"] == "Orientation")
        stored = dict(date="2026-10-19", key=key)
        assert RLS.still_there(T, F.CAL, A_, stored)
        assert not RLS.still_there(book(("2026-10-12", "2026-10-18")), F.CAL, A_, stored)

@t
def free_then_week_crosses_the_edge():
    T = book(("2026-10-22", "2026-10-23")); mon = date(2026, 10, 19)
    S = dict(fat_role="", limits=dict(fat_per_day=3, other_per_day=None, never=[]), calendar=F.CAL)
    lesson = dict(date=date(2026, 10, 22), day="Odd Thu", p=12, n=1, subject="Mathematics", classes=["4A"], key="k", level="Sec 4")
    with school_today(date(2026, 10, 1)):
        got = FR.free_then(T, S, [], lesson, "Mr Daniel Koh")
        weeks = {x["name"]: x["week"] for g in got["groups"] for x in g["people"]}
        assert weeks, got
        for n, w in weeks.items():
            want = sum(sum(x["n"] for x in RLS.on_date(T.main, F.CAL, n, mon + timedelta(days=i))) for i in range(3)) \
                 + sum(sum(x["n"] for x in RLS.on_date(T.versions[0]["pub"], F.CAL, n, mon + timedelta(days=i))) for i in (3, 4))
            assert w == want, (n, w, want)
        assert any(RLS.teaching_periods(T.versions[0]["pub"], F.CAL, n, mon) != w for n, w in weeks.items())   # a week read all from the version differs

@t
def ended_versions_still_read_their_days():
    T = book(("2026-10-05", "2026-10-09"))
    with school_today(date(2026, 10, 21)):
        on5 = RLS.on_date(T, F.CAL, "Ms Aisha Rahman", date(2026, 10, 5))
        assert "Orientation" in _names(on5) and "English" not in _names(on5), on5

@t
def absences_mark_changed_lessons():
    import relief.absences as AB
    A_ = "Ms Aisha Rahman"; today = date(2026, 10, 1)
    with school_today(today):
        T = book(("2026-10-19", "2026-10-23"))
        x = next(x for x in RLS.on_date(T, F.CAL, A_, date(2026, 10, 19)) if x["subject"] == "Orientation")
        rec = dict(teacher=A_, lessons=[dict(date="2026-10-19", key=x["key"])])
        assert [y["changed"] for y in AB.matches_now(rec, T, F.CAL)["lessons"]] == [False]
        assert [y["changed"] for y in AB.matches_now(rec, book(("2026-10-12", "2026-10-18")), F.CAL)["lessons"]] == [True]

def _retimed_row(s, stamp):
    from exams import approval
    pa = stamp(s) if callable(stamp) else stamp
    return approval.retimed(approval.as_schedule(s), pa)

@t
def an_exam_in_the_week_reads_it():
    from exams import invigilate as IV, settings as XS
    s = F.approved_exam(main_pub())
    T = book(("2026-10-05", "2026-10-09"))
    lessons = D.day_view(T, F.CAL, s, "2026-10-05")["lessons"]
    assert "Orientation" in _names(lessons), _names(lessons)
    assert not [l for l in lessons if l["subject"] == "English" and l["classes"] == ["3A"]]
    assert "Orientation" not in _names(D.day_view(main_pub(), F.CAL, s, "2026-10-05")["lessons"])
    assert "Orientation" in _names(D.merged_view(T, F.CAL, [s], "2026-10-05")["lessons"])
    ll = MK.lesson_lists(T, F.CAL, s)            # no IndexError; rows keyed against the dated model
    assert [x for x in ll["none"] + ll["backup"] + ll["runs"] if x["subject"] == "Orientation"]
    for x in ll["backup"]:
        assert x["key"]
    x = XS.defaults()
    got = IV.candidates(T, F.CAL, s, x, "2026-10-05", 740, 780, [])
    assert "Ms Aisha Rahman" in [c["name"] for c in got["freed"]], got   # teaching 3A and 3B then, on the exam
    got = IV.candidates(main_pub(), F.CAL, s, x, "2026-10-05", 740, 780, [])
    assert "Ms Aisha Rahman" not in [c["name"] for c in got["freed"]], got

@t
def stamp_per_schedule():
    s = F.approved_exam(main_pub())
    assert MK.published_at(main_pub()) == "30 Sep 2026, 10:00"
    assert MK.published_at(main_pub(), s) == "30 Sep 2026, 10:00"
    assert MK.published_at(book(("2026-10-19", "2026-10-23")), s) == "30 Sep 2026, 10:00"
    T = book(("2026-10-05", "2026-10-09"))
    assert MK.published_at(T, s) == "30 Sep 2026, 10:00 | 1 Oct 2026, 09:00", MK.published_at(T, s)
    assert MK.published_at(T) == "30 Sep 2026, 10:00"
    two = book(("2026-10-06", "2026-10-09"), ("2026-10-05", "2026-10-05"))
    assert MK.published_at(two, s).count(" | ") == 2
    assert not _retimed_row(s, "30 Sep 2026, 10:00")
    assert _retimed_row(s, lambda sc: MK.published_at(T, sc))

@t
def a_joined_stamp_says_its_last_part():   # ruling 31 (final review minor 12): the timetable that changed; a plain stamp prints as before
    from exams import review as RV, approval as AP
    assert D.last_stamp("30 Sep 2026, 10:00 | 1 Oct 2026, 09:00") == "1 Oct 2026, 09:00"
    assert D.last_stamp("30 Sep 2026, 10:00 | 1 Oct 2026, 09:00 | 2 Oct 2026, 11:30") == "2 Oct 2026, 11:30"
    assert D.last_stamp(" | 1 Oct 2026, 09:00") == "1 Oct 2026, 09:00" and D.last_stamp("30 Sep 2026, 10:00 | ") == "30 Sep 2026, 10:00"   # a part with no stamp
    for plain in ("30 Sep 2026, 10:00", "2026-10-02T09:30:00", "soon"): assert D.last_stamp(plain) == plain
    assert D.last_stamp("") == "" and D.last_stamp(None) == ""
    s = F.approved_exam(main_pub()); T = book(("2026-10-05", "2026-10-09"))
    assert RV._timetable_check(main_pub(), s)["ok"]
    assert MK.published_at(T, s) == "30 Sep 2026, 10:00 | 1 Oct 2026, 09:00"
    assert RV._timetable_check(T, s)["lines"] == ["The timetable changed since this was made: a new timetable was published on 1 Oct 2026, 09:00. "
                                                  "Ask the exams committee to make it again."], RV._timetable_check(T, s)
    again = main_pub(); again["meta"]["published_at"] = "2 Oct 2026, 08:15"                       # no timetable for some dates: as at a342165
    assert RV._timetable_check(again, s)["lines"] == ["The timetable changed since this was made: a new timetable was published on 2 Oct 2026, 08:15. "
                                                      "Ask the exams committee to make it again."], RV._timetable_check(again, s)
    s["made"]["published_at"] = MK.published_at(T, s)                                  # made again over the week
    got = [c["text"] for c in AP.changes(s, main_pub()["model"])]
    assert "Made again for the timetable published on 1 Oct 2026, 09:00." in got, got
    s["made"]["published_at"] = "2 Oct 2026, 08:15"                                    # made again with no week: as at a342165
    got = [c["text"] for c in AP.changes(s, main_pub()["model"])]
    assert "Made again for the timetable published on 2 Oct 2026, 08:15." in got, got

print(f"{COUNT} temp timetable checks passed")
