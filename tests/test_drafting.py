"""Plain-assert tests for drafting the times of an exam: .venv/bin/python tests/test_drafting.py [random exams to try] [seed]"""
import copy, os, random, sys, tempfile, threading, time
from collections import Counter
os.environ.update(DATA_DIR=tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from exams import days, drafting as D, fake as F, papers as P, schedules as SC, settings as XSET, wishes as W  # noqa: E402

pub, CAL, XS = F.sample_pub(), F.CAL, XSET.defaults()
m = pub["model"]
MON, TUE, WED, THU, FRI = ("2026-10-%02d" % d for d in range(5, 10))
COUNT = 0
HALF, SEEN = next((int(a[0]) for a in sys.argv if a in ("1/2", "2/2")), 0), 0
def t(f):
    global COUNT, SEEN
    SEEN += 1
    if HALF and SEEN % 2 != HALF % 2: return f
    a = time.time(); f(); COUNT += 1
    if "-v" in sys.argv: print("%5.1f s %s" % (time.time() - a, f.__name__))
    return f
def same(got, want): assert got == want, f"{got!r} is not {want!r}"

def paper(id, subject="English", level="Sec 3", minutes=60, date=None, start=None, who="level", students=(), together="", name=""):
    return dict(id=id, level=level, subject=subject, paper=name, minutes=minutes, date=date, start=start, who=who, students=list(students), together=together)
def exam(papers, start=MON, end=FRI, starts=("08:00", "10:30"), suggested=(), **kw):
    s = SC.new("exam", "Mid-Year", ["Sec 3", "Sec 4"], start, end, "Ms Ivy Teo", pub=pub)
    s.update(papers=[dict(p) for p in papers], suggested=list(suggested), access=[], **kw)
    s["times"]["starts"] = list(starts)
    return s
def wish(kind, subject="", must=True, id="w1", level="", **kw): return W.shape(dict(id=id, kind=kind, must=must, who=dict(level=level, subject=subject, paper=""), **kw))
def who(subject): return dict(level="", subject=subject, paper="")
def by(s): return {p["id"]: (p["date"], p["start"]) for p in s["papers"]}
def times(s): return sorted(by(s).items())

def fixed(s, p): return p["who"] == "students" or bool(p["date"] and p["start"] and p["id"] not in (s.get("suggested") or []))
def only_fixed(s):
    return dict(s, papers=[p if fixed(s, p) else dict(p, date=None, start=None) for p in s["papers"]])
def judge(s, got, model=None):
    """put it in: against the exam with only its fixed times nothing new is said, nothing fixed has moved, no must-wish is broken"""
    was = copy.deepcopy(s); after = D.applied(s, got); same(s, was); md = model or m
    new = Counter(f["text"] for f in P.findings(after, md, CAL)) - Counter(f["text"] for f in P.findings(only_fixed(s), md, CAL))
    assert not new, new
    assert all(b == a for b, a in zip(s["papers"], after["papers"]) if fixed(s, b)), "a fixed paper moved"
    free = {p["id"] for p in s["papers"] if not fixed(s, p)}
    assert not [b for b in W.broken(after, md, CAL) if b["must"] and free & set(b["papers"])]
    assert set(after["suggested"]) <= free
    same(got["placed"], sum(1 for p in after["papers"] if p["id"] in free and p["date"] and p["start"]))
    return after
def drafted(s, **kw): return judge(s, D.draft(s, pub, CAL, XS, **kw))
SIX = [paper(i, sb) for i, sb in zip("abcdef", ("English", "Mathematics", "Art", "History", "Physics", "Drama"))]

@t
def every_paper_gets_a_time_and_a_second_press_changes_nothing():
    s = exam(SIX); a = drafted(s); assert all(p["date"] and p["start"] for p in a["papers"]); same(sorted(a["suggested"]), list("abcdef"))
    a["drafted"] = D.mark(a, pub, CAL, XS)
    assert D.draft(a, pub, CAL, XS)["same"]
    b = drafted(a, another=True); assert times(b) != times(a) and all(p["start"] for p in b["papers"])
    assert not D.draft(dict(b, drafted=a["drafted"]), pub, CAL, XS, seconds=2)["times"].items() - {k: v for k, v in by(b).items()}.items(), "with the last draft's hash gone the papers still stay where they are"
    same(D.draft(s, pub, CAL, XS)["times"], D.draft(s, pub, CAL, XS)["times"])

@t
def the_hash_moves_with_what_a_draft_reads_and_with_nothing_else():
    s = exam(SIX); h = lambda **k: D.mark(dict(s, **k), pub, CAL, XS); base = h()
    same(h(name="Other", log=[1], times=dict(s["times"], report="07:00"), wishes=[], given={}), base)
    for k in (dict(times=dict(s["times"], max_papers=3)), dict(times=dict(s["times"], starts=["08:00"])), dict(suggested=["a"]), dict(end=THU), dict(wishes=[wish("early", "Art")]), dict(papers=s["papers"][1:]),
              dict(days={MON: {"levels": ["Sec 4"], "whole": True}}), dict(access=[dict(student="3A-01", extra=25)])): assert h(**k) != base, k
    pub2 = copy.deepcopy(pub); pub2["model"]["students"].pop(0); assert D.mark(s, pub2, CAL, XS) != base
    assert D.mark(s, pub, CAL, dict(XS, rules=dict(XS["rules"], arrive=30))) != base

@t
def the_stored_hash_of_an_exam_from_before_rough_times_is_the_same():
    """live exams hold this hash: a new field must not make each look changed"""
    s = exam(SIX, suggested=["a"], given={"a": dict(date=MON, start=None)}, wishes=[wish("early", "Art")]); same(D.mark(s, pub, CAL, XS), "f7f64d14a6929c36")
    same(D.mark(dict(s, rough={}), pub, CAL, XS), "f7f64d14a6929c36"); assert D.mark(dict(s, rough={"b": dict(date=MON, start=None)}), pub, CAL, XS) != "f7f64d14a6929c36"

def rough(**at): return {i: dict(date=d, start=st) for i, (d, st) in at.items()}
def at_rough(s): return sum(1 for p in s["papers"] if p["id"] in s["rough"] and (p["date"], p["start"]) == tuple(s["rough"][p["id"]].values()))

@t
def a_rough_time_is_kept_where_it_can_be():
    want = rough(a=(THU, "10:30"), b=(FRI, "08:00"), c=(FRI, "13:15"))                                    # 13:15 is no usual start, and is kept too
    a = drafted(exam(SIX, rough=want)); same({i: by(a)[i] for i in "abc"}, {i: tuple(v.values()) for i, v in want.items()}); same(a["rough"], want)
    a = drafted(exam(SIX[:2], rough=rough(a=(THU, "08:00"), b=(THU, "08:00")))); got = [by(a)[i] for i in "ab"]; same(got.count((THU, "08:00")), 1); same([x[0] for x in got], [THU, THU])      # the other at least on its day
    a = drafted(exam(SIX[:2], rough=rough(a=(WED, None), b=(None, "10:30")))); same((by(a)["a"][0], by(a)["b"][1]), (WED, "10:30"))

@t
def a_rough_time_gives_way_to_a_wish_and_not_to_the_last_draft():
    one = [dict(SIX[0], date=MON, start="08:00")]; r = rough(a=(THU, "10:30"))
    same(by(drafted(exam(one, suggested=["a"], rough=r)))["a"], (THU, "10:30"))
    same(by(drafted(exam(one, suggested=["a"], rough=r, wishes=[wish("before", "English", must=False, date=WED)])))["a"], (MON, "08:00"))
    a = by(drafted(exam(one, suggested=["a"], rough=r, wishes=[wish("days", "English", only=False, dates=[], weekdays=[3])])))["a"]; assert a[0] != THU and a[0]

@t
def try_another_still_counts_the_rough_times():
    ps = SIX + [paper(i, sb, "Sec 4") for i, sb in zip("uvwxyz", ("English", "Mathematics", "Art", "History", "Physics", "Drama"))]
    a = drafted(exam(ps, rough=rough(a=(MON, "10:30"), b=(TUE, "10:30"), c=(WED, "08:00"), u=(THU, "10:30"), v=(FRI, "10:30"), w=(FRI, "08:00")))); same(at_rough(a), 6)
    b = drafted(a, another=True); assert times(b) != times(a); same(at_rough(b), 6)

@t
def a_settled_date_is_kept_and_a_rough_one_is_preferred():
    full = [dict(SIX[1], date=TUE, start="08:00")]
    same(by(drafted(exam([dict(SIX[0], date=TUE)] + full)))["a"], (TUE, "10:30"))                          # settled: also where another day is emptier
    same(by(drafted(exam([SIX[0]] + full, rough=rough(a=(TUE, None)))))["a"], (TUE, "10:30"))              # rough: where it can be
    a = by(drafted(exam([SIX[0]] + full + [dict(SIX[2], date=TUE, start="10:30")], rough=rough(a=(TUE, None)))))["a"]; assert a[0] and a[0] != TUE      # not on a day that is full

@t
def a_big_school_with_extra_time_and_part_days_is_placed_in_time():
    big, s = F.big_pub(); a = time.time(); got = D.draft(s, big, CAL, XS, seconds=6); took = time.time() - a
    judge(s, got, big["model"]); same(got["placed"], len(s["papers"])); assert took < 9, took

@t
def two_papers_a_day_are_few_and_large_papers_come_early():
    a = drafted(exam(SIX[:5])); same(len({p["date"] for p in a["papers"]}), 5)              # five papers, five days
    s = exam([paper("small", "Literature", "Sec 4", minutes=30), paper("large", minutes=120)])
    a = by(drafted(s)); same(a["large"][0], MON)

@t
def when_nothing_else_counts_a_paper_starts_as_early_as_its_day_allows():
    a = drafted(exam(SIX[:5], starts=("08:00", "10:30", "13:00"))); same({p["start"] for p in a["papers"]}, {"08:00"}); same(len({p["date"] for p in a["papers"]}), 5)
    a = by(drafted(exam(SIX[:2], starts=("08:00", "10:30", "13:00"), wishes=[wish("start", "English", must=False, rule="afternoon")]))); same((a["a"][1], a["b"][1]), ("13:00", "08:00"))

@t
def a_date_with_no_start_keeps_its_date_however_often():
    s = exam([dict(SIX[0], date=WED)] + SIX[1:]); one = drafted(s); a = one["papers"][0]
    same(a["date"], WED); assert a["start"] in ("08:00", "10:30") and "a" in one["suggested"]; same(one["given"], {"a": dict(date=WED, start=None)})
    two = drafted(one, another=True); same((two["papers"][0]["date"], two["given"]), (WED, one["given"]))
    s = exam([dict(SIX[0], start="09:15")] + SIX[1:3]); one = drafted(s); same((one["papers"][0]["start"], one["given"]), ("09:15", {"a": dict(date=None, start="09:15")}))

@t
def fixed_papers_that_break_the_rules_do_not_stop_it():
    s = exam([dict(SIX[0], date=MON, start="08:00"), dict(SIX[1], date=MON, start="08:00"), dict(SIX[2], date=MON, start="10:30"), dict(SIX[3], date=MON, start="13:00"), SIX[4]], suggested=["d"])
    after = by(drafted(s)); same([after[i][0] for i in "abc"], [MON] * 3)
    assert after["d"][0] not in (None, MON) and after["e"][0] not in (None, MON), after

@t
def a_group_follows_its_fixed_member_or_stays_out():
    art = [paper("a", "Art", date=TUE, start="10:35", together="Art"), paper("b", "Art", "Sec 4", together="Art")]
    s = exam(art); same(D.draft(s, pub, CAL, XS)["times"]["b"], (TUE, "10:35")); drafted(s)
    s["papers"].append(paper("c", "English", "Sec 4", date=TUE, start="10:30"))
    got = D.draft(s, pub, CAL, XS); assert "b" not in got["times"]; judge(s, got); assert "b" in D.reasons(s, pub, CAL, XS)
    mk = dict(art[0], who="students", students=["3A-01"])
    s = exam([mk, art[1]]); same(D.draft(s, pub, CAL, XS)["times"], {"b": (TUE, "10:35")})
    s = exam([dict(mk, date=None, start=None), art[1]]); got = D.draft(s, pub, CAL, XS); same((set(got["times"]), got["out"]), ({"b"}, []))
    s = exam([dict(art[0], date=None, start=None), art[1]]); a = by(drafted(s)); assert a["a"] == a["b"] and a["a"][0]
    s = exam([art[0], dict(art[1], date=TUE, start="08:00"), paper("c", "English", "Sec 4", together="Art")]); assert "c" not in D.draft(s, pub, CAL, XS)["times"]
    assert "different times" in D.reasons(s, pub, CAL, XS)["c"]["why"]
    s = exam([paper("a", together="x"), paper("b", "Art", together="x")]); same(D.draft(s, pub, CAL, XS)["times"], {}); assert "a" in D.reasons(s, pub, CAL, XS)   # one student cannot sit both at once

@t
def a_day_that_begins_late_or_ends_early_is_kept_to():
    days_ = {d: {"levels": [], "whole": True} for d in (TUE, WED, THU, FRI)}
    s = exam([SIX[0]], days=dict(days_, **{MON: {"levels": None, "whole": False, "from": "11:00", "to": "13:00"}})); same(by(drafted(s))["a"], (MON, "11:15"))
    s["access"] = [dict(student="3A-01", extra=100, own_room=False, reader=False, scribe=False, note="")]
    assert not D.draft(s, pub, CAL, XS)["times"]                                             # that student would end at 13:15
    s = exam([dict(SIX[0], minutes=60)], days=dict(days_, **{MON: {"levels": None, "whole": False, "from": "07:40", "to": "09:00"}})); assert not D.draft(s, pub, CAL, XS)["times"]  # ends at 09:00: no 10 minutes left

@t
def extra_time_is_counted_between_papers():
    s = exam(SIX[:2], end=MON, starts=("08:00", "09:25")); assert len(D.draft(s, pub, CAL, XS)["times"]) == 2
    s["access"] = [dict(student="3A-01", extra=25, own_room=False, reader=False, scribe=False, note="")]
    judge(s, got := D.draft(s, pub, CAL, XS)); same(len(got["times"]), 1)

def holds(papers, *wishes, **kw):
    s = exam(papers, wishes=list(wishes), **kw); a = drafted(s); return a, W.broken(a, m, CAL)

@t
def wishes_that_must_hold_hold():
    for w in (wish("days", "English", only=False, dates=[MON, TUE], weekdays=[4]), wish("days", "English", only=True, dates=[THU], weekdays=[]), wish("before", "English", date=TUE), wish("after", "English", date=THU),
              wish("early", "English"), wish("start", "English", rule="morning"), wish("start", "English", rule="at", time="10:30"), wish("start", "English", rule="from", time="10:00"), wish("start", "English", rule="afternoon")):
        a, bad = holds(SIX, w, starts=("08:00", "10:30", "13:00")); same(bad, []); assert all(p["start"] for p in a["papers"]), w
    for n in (0, 1, 2, 3):
        a, bad = holds(SIX, wish("apart", "English", other=who("Mathematics"), days=n)); same(bad, []); assert all(p["start"] for p in a["papers"])
    a, bad = holds([dict(SIX[0], date=WED, start="08:00")] + SIX[1:], wish("apart", "English", other=who("Mathematics"), days=1)); same(bad, []); assert by(a)["b"][0] in (MON, FRI)
    s = exam(SIX[:2], wishes=[wish("apart", "English", other=who("Mathematics"), days=9)]); same(len(D.draft(s, pub, CAL, XS)["times"]), 1)
    s = exam([paper("a", together="x"), paper("b", "English", "Sec 4", together="x")], wishes=[wish("apart", "English", other=who("English"), days=0)]); same(len(D.draft(s, pub, CAL, XS)["times"]), 2)   # no student sits both

@t
def wishes_if_possible_are_kept_where_they_can_and_never_cost_a_paper():
    a, bad = holds(SIX, wish("days", "English", must=False, only=True, dates=[], weekdays=[4]), wish("apart", "Art", must=False, id="w2", other=who("History"), days=2)); same(bad, []); same(by(a)["a"][0], FRI)
    a, bad = holds(SIX[:2], wish("days", "English", must=False, only=True, dates=[FRI], weekdays=[]), end=MON); same([b["wish"] for b in bad], ["w1"]); assert all(p["start"] for p in a["papers"])
    a, bad = holds(SIX[:2], wish("apart", "English", must=False, other=who("Mathematics"), days=9)); same(len(bad), 1); assert all(p["start"] for p in a["papers"])

@t
def after_a_wish_only_what_must_move_moves():
    a = drafted(exam(SIX)); it = next(p for p in a["papers"] if p["date"] == MON)
    a["wishes"] = [wish("days", it["subject"], only=False, dates=[], weekdays=[0])]; b = drafted(a)
    moved = [i for i in by(a) if by(a)[i] != by(b)[i]]; assert it["id"] in moved and len(moved) <= 2, moved

@t
def what_does_not_fit_says_why_and_what_would_help():
    s = exam(SIX[:3], end=MON, starts=("08:00",)); a = drafted(s); left = [i for i, v in by(a).items() if not v[0]]; same(len(left), 2)
    r = D.reasons(a, pub, CAL, XS); same(set(r), set(left))
    same(r[left[0]], dict(why="At its only start its students have another paper.", help="One more exam day, Tue 6 Oct, would make room."))
    s = exam([dict(SIX[0], date=MON, start="08:00"), dict(SIX[1], date=MON, start="10:30"), SIX[2]], end=MON, starts=("08:00", "10:30", "13:00"))
    same(D.reasons(s, pub, CAL, XS)["c"], dict(why="At 2 of 3 starts its students have another paper; at 1 they would have 3 papers that day.", help="One more paper a day would make room."))
    s = exam([dict(SIX[0], date=MON, start="08:00"), SIX[1]], end=MON, starts=("08:00", "09:15")); same(D.reasons(s, pub, CAL, XS)["b"]["help"], "A 10-minute break would make room.")
    assert "less than 20 minutes between papers" in D.reasons(s, pub, CAL, XS)["b"]["why"]
    one = lambda s, i="a": D.reasons(s, pub, CAL, XS)[i]["why"]
    same(one(exam([SIX[0]], days={d: {"levels": ["Sec 4"], "whole": True} for d in (MON, TUE, WED, THU, FRI)})), "Sec 3 has no exam day it can be on.")
    same(one(exam([dict(SIX[0], minutes=600)])), "It does not fit the exam time of any day it can be on.")
    same(one(exam([SIX[0]], wishes=[wish("before", "English", date=MON)])), "The wish “English: before Mon 5 Oct” leaves no place for it.")
    same(D.reasons(exam(SIX), pub, CAL, XS), {})                                            # each fits somewhere: nothing to say
    s = exam([dict(SIX[0], date=MON, start="08:00"), dict(SIX[1], date=MON), SIX[2]], starts=("08:00",)); same(set(D.reasons(s, pub, CAL, XS)), {"b"})   # its date is the person's

@t
def a_paper_nobody_sits_is_left_and_named():
    s = exam([dict(SIX[0], subject="Latin", who="groups"), SIX[1]]); got = D.draft(s, pub, CAL, XS); same(set(got["times"]), {"b"})
    same(D.reasons(s, pub, CAL, XS)["a"], dict(why="Nobody sits this in the published timetable. Check who sits it.", help=""))
    s = exam([dict(SIX[0], subject="Latin", who="groups", date=MON, start="08:00")], suggested=["a"]); got = D.draft(s, pub, CAL, XS); same((got["times"], got["out"]), ({}, []))

@t
def what_must_be_there_first():
    none = copy.deepcopy(pub); none["model"]["students"] = []
    assert D.need(exam(SIX), none).startswith("The published timetable has no students yet."); same(D.need(exam([]), pub), "Add the papers first.")
    same(D.need(exam(SIX, starts=()), pub), "Set the usual start times first."); same(D.need(exam(SIX), pub), ""); same(D.need(exam([dict(SIX[0], date=MON, start="08:00")], starts=()), pub), "")

@t
def another_never_loses_a_paper_to_be_different():
    a = drafted(exam(SIX[:1], end=MON, starts=("08:00",))); got = D.draft(a, pub, CAL, XS, another=True); assert got["same"] and not got["times"] and not got["out"]

@t
def another_finds_a_different_draft_of_a_big_school_each_time():
    big, s = F.big_pub(); a = D.applied(s, D.draft(s, big, CAL, XS, seconds=5)); was = by(a)
    for k in (23762, 39600, 5):                                      # the first two once ended with nothing
        got = D.draft(dict(a, drafted="%07x" % k), big, CAL, XS, another=True, seconds=5); assert not got["same"] and got["placed"] == len(was), (k, got["same"], got["placed"])
        assert sum(got["times"].get(i, v) != v for i, v in was.items()) >= len(was) // 4, k

@t
def another_says_when_it_only_ran_out_of_time():
    a = exam([dict(SIX[0], date=MON, start="08:00"), dict(SIX[1], date=MON, start="10:30")], end=MON, suggested=["a", "b"]); real = D._run, D._other; D._run, D._other = (lambda *x: D.LATE), (lambda *x: {})
    try: got = D.draft(a, pub, CAL, XS, another=True); same((got["same"], got["late"], got["times"]), (True, True, {}))
    finally: D._run, D._other = real
    one = drafted(exam(SIX[:1], end=MON, starts=("08:00",))); got = D.draft(one, pub, CAL, XS, another=True); same((got["same"], got["late"]), (True, False))   # there really is no other

@t
def extra_time_is_named_when_it_is_why_a_paper_does_not_fit():
    s = exam([paper("a", minutes=90)], end=MON, starts=("07:40",)); s["days"] = {MON: {"levels": None, "whole": False, "from": "07:40", "to": "09:20"}}
    room = dict(XS, rules=dict(XS["rules"], arrive=0, stay=0)); same(D.reasons(s, pub, CAL, room), {})
    s["access"] = [dict(student="3A-01", extra=25, own_room=False, reader=False, scribe=False, note="")]
    same(D.reasons(s, pub, CAL, room)["a"]["why"], "With a student's extra time, it does not fit the exam time of any day it can be on.")

@t
def stop_ends_it_at_once():
    big, s = F.big_pub(); h, end = D.Halt(), []
    def go(): end.append((D.draft(s, big, CAL, XS, halt=h, seconds=20), time.time()))
    th = threading.Thread(target=go); th.start(); time.sleep(1.5); a = time.time(); h.stop(); th.join(10)
    got, b = end[0]; assert b - a < 1, b - a; same((got["stopped"], got["times"]), (True, {}))
    h = D.Halt(); h.stop(); assert D.draft(s, big, CAL, XS, halt=h)["stopped"]                # stopped before it began

def a_random_exam(rnd):
    ids = [x["id"] for x in m["students"]]; ps = []
    for i in range(rnd.randint(3, 11)):
        lv, sb = rnd.choice([("Sec 3", x) for x in ("English", "Mathematics", "Pure Chemistry", "Combined Science")] + [("Sec 4", x) for x in ("Mathematics", "English", "Literature")])
        w = rnd.choice(("groups", "groups", "level", "students")); d, st = rnd.choice([(None, None)] * 4 + [(TUE, None), (None, "09:00"), (MON, "08:00"), (WED, "10:30"), (FRI, "09:10"), ("2026-10-15", "08:00")])
        ps.append(paper("p%d" % i, sb, lv, rnd.choice((30, 60, 90, 150)), d, st, w, rnd.sample(ids, 5) if w == "students" else (), rnd.choice(("", "", "", "T", "U")), name=str(i)))
    s = exam(ps, starts=rnd.choice((("08:00", "10:30"), ("08:00", "09:30", "13:00"), ("07:40",))), suggested=[p["id"] for p in ps if p["start"] and p["date"] and p["who"] != "students" and rnd.random() < .5], end=rnd.choice((WED, FRI, "2026-10-13")))
    s["days"] = {d: {"levels": rnd.choice((None, ["Sec 3"], ["Sec 4"])), "whole": False, "from": rnd.choice(("07:40", "09:40")), "to": rnd.choice(("12:00", "16:20"))} for d in (MON, WED) if rnd.random() < .5}
    s["access"] = [dict(student=x, extra=25, own_room=False, reader=False, scribe=False, note="") for x in rnd.sample(ids, 6)]
    pool = (lambda i: wish("days", "English", rnd.random() < .5, i, only=False, dates=[], weekdays=[rnd.randint(0, 4)]), lambda i: wish("apart", "Mathematics", rnd.random() < .5, i, other=who("English"), days=rnd.randint(0, 2)),
            lambda i: wish("early", "", rnd.random() < .5, i, level="Sec 4"), lambda i: wish("start", "Literature", rnd.random() < .5, i, rule="morning"))
    s["wishes"] = [rnd.choice(pool)("w%d" % i) for i in range(rnd.randint(0, 3))]
    return s

def random_exams(n, seed=11):
    rnd = random.Random(seed); own = random.Random(seed + 1); placed = 0
    for _ in range(n):
        s = a_random_exam(rnd)
        if own.random() < .6: s["rough"] = {p["id"]: dict(date=own.choice((MON, TUE, THU, "2026-10-17")), start=own.choice((None, "08:00", "09:25"))) for p in s["papers"] if not fixed(s, p) and own.random() < .7}
        got = D.draft(s, pub, CAL, XS, seconds=1); a = judge(s, got); placed += got["placed"]
        left = D.reasons(a, pub, CAL, XS); free = {p["id"] for p in a["papers"] if p["who"] != "students" and not (p["date"] and p["start"])}
        assert free == set(left), "every paper left out says why, and none that would fit is left: %s %s" % (free, left)
        got = D.draft(a, pub, CAL, XS, another=True, seconds=1); judge(a, got); assert got["same"] or got["placed"] >= sum(1 for p in a["papers"] if p["id"] in a["suggested"])
    assert placed > n
@t
def random_small_exams_hold_every_rule(): random_exams(12)

if len(sys.argv) > 1 and sys.argv[1].isdigit():
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else int(time.time()); print("seed", seed, flush=True)
    random_exams(int(sys.argv[1]), seed=seed); print("random exams held:", sys.argv[1])
print(f"{COUNT} drafting tests passed")
