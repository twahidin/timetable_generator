"""Plain-assert tests for the Personal Time rule: run with .venv/bin/python tests/test_personal.py"""
import copy, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
import sync  # noqa: E402
import personal as PT  # noqa: E402
from ttgen import spec as S  # noqa: E402
n = 0
def t(f): global n; f(); n += 1

WD = ("Mon", "Tue", "Wed", "Thu", "Fri")
DAYS = [f"{w} {d}" for w in ("Odd", "Even") for d in WD]          # 0..4 Odd Mon..Fri, 5..9 Even Mon..Fri
NAMES = ["Mr Arjun Rao", "Ms Mei Ling Koh", "Mr Farhan Aziz", "Ms Test Four", "Mr Demo Five"]
P = 26
A, B, C, D, E = NAMES

def school(names=NAMES[:3], days=DAYS, weeks=2):
    l1 = "XX" + "L" * 10 + "RR" + "L" * 10 + "XX"; l2 = "XX" + "L" * 22 + "XX"         # Sec1 has recess at periods 12 and 13
    return dict(school=dict(start_time="07:40", period_minutes=20, periods_per_day=P, weeks=weeks),
                teachers=[dict(name=x, dept="English", dept2=None) for x in names],
                day_structure={"Sec1": {d: l1 for d in days}, "Sec2": {d: l2 for d in days}}, rules=[], staff_periods=[])

def win(ds, p0, k=3): return {(d, p0 + i) for d in ds for i in range(k)}
def only(name, free, days=DAYS): return [dict(d=d, p=p, n=1, teachers=[name]) for d in range(len(days)) for p in range(P) if (d, p) not in free]
def clk(p): m = 460 + 20 * p; return f"{m // 60:02d}:{m % 60:02d}"
def prow(i, who, week="Both", days=("Mon",), p0=4, k=3, name="Personal Time"):
    return dict(_id=f"r{i}", name=name, all=False, depts=[], teachers=[who], week=week, days=list(days), times=[clk(p0), clk(p0 + k)], place="")
def pick_of(res, who): return [p for p in res["picks"] if p["teacher"] == who]
BOTH_MON, BOTH_TUE, BOTH_FRI = [0, 5], [1, 6], [4, 9]

@t
def recognises_rows():
    r = prow(1, A)
    assert PT.is_personal(r) and PT.is_personal(dict(r, name="  Personal Time "))
    assert not PT.is_personal(dict(r, all=True)) and not PT.is_personal(dict(r, depts=["English"]))
    assert not PT.is_personal(dict(r, teachers=[A, B])) and not PT.is_personal(dict(r, teachers=[]))
    assert not PT.is_personal(dict(r, name="Zone class")) and not PT.is_personal(dict(r, name="personal time"))

@t
def hour_is_whole_periods():
    assert [PT.run_length(dict(period_minutes=m)) for m in (20, 30, 40)] == [3, 2, 2]

@t
def never_on_lesson_blockout_or_other_period():
    for kind in ("lesson", "must", "prefer", "period", "not lesson time"):
        sp = school([A]); free = win(BOTH_MON, 4) | win(BOTH_FRI, 4)
        if kind == "lesson": free = win(BOTH_FRI, 4)                                  # the Monday hour is taken by a lesson
        if kind == "not lesson time": free = win(BOTH_MON, 0) | win(BOTH_FRI, 4)      # periods 0 and 1 are no lesson time
        if kind in ("must", "prefer"):
            sp["rules"] = [dict(scope="Teacher", target=A, rule="Not available", week="Both", day="Mon", strength=kind.title(), **{"from": 3, "to": 8})]
        if kind == "period":
            sp["staff_periods"] = [dict(_id="z", name="Zone class", all=False, depts=[], teachers=[A], week="Both", days=["Mon"], times=[clk(4), clk(7)], place="")]
        res = PT.choose(sp, only(A, free), DAYS, "afresh")
        assert [(p["day"], p["week"], p["times"]) for p in res["picks"]] == [("Fri", "Both", [clk(4), clk(7)])], kind
    sp = school([A]); sp["rules"] = [dict(scope="Teacher", target=A, rule="Not available", week="Both", day="Mon", strength="Must", staff="Zone class", **{"from": 3, "to": 8})]
    assert PT.choose(sp, only(A, win(BOTH_MON, 4) | win(BOTH_FRI, 4)), DAYS, "afresh")["picks"][0]["day"] == "Mon"    # a row with a staff key is not a block-out

@t
def a_blockout_with_spaces_around_the_name_still_counts():
    sp = school([A]); sp["rules"] = [dict(scope="Teacher", target=f"  {A} ", rule="Not available", week="Both", day="Mon", strength="Must", **{"from": 3, "to": 8})]
    res = PT.choose(sp, only(A, win(BOTH_MON, 4) | win(BOTH_FRI, 4)), DAYS, "afresh")
    assert [(p["day"], p["times"]) for p in res["picks"]] == [("Fri", [clk(4), clk(7)])], res["picks"]
    sp["staff_periods"] = [prow(1, A)]
    assert [x["why"] for x in PT.clashes(sp, [], DAYS)] == ["not available"]

@t
def thirty_and_forty_minute_periods():
    for m in (30, 40):
        sp = school([A]); sp["school"]["period_minutes"] = m; k = PT.run_length(sp["school"])
        at = lambda p: f"{(460 + m * p) // 60:02d}:{(460 + m * p) % 60:02d}"
        res = PT.choose(sp, only(A, win(BOTH_FRI, 4, k)), DAYS, "afresh")
        assert k == 2 and [(p["week"], p["day"], p["times"]) for p in res["picks"]] == [("Both", "Fri", [at(4), at(4 + k)])], (m, res["picks"])
        sp["staff_periods"] = [dict(prow(1, A, days=("Fri",)), times=[at(4), at(4 + k)])]
        assert PT.clashes(sp, only(A, win(BOTH_FRI, 4, k)), DAYS) == [] and PT.choose(sp, only(A, win(BOTH_FRI, 4, k)), DAYS, "afresh")["picks"] == [], m

@t
def same_slot_both_weeks_else_one_per_week():
    sp = school([A, B]); ls = only(A, win(BOTH_MON, 4)) + only(B, win([1], 4) | win([7], 4))
    res = PT.choose(sp, ls, DAYS, "afresh")
    assert [(p["week"], p["day"]) for p in pick_of(res, A)] == [("Both", "Mon")]
    assert sorted((p["week"], p["day"]) for p in pick_of(res, B)) == [("Even", "Wed"), ("Odd", "Tue")]
    assert len(res["picks"]) == 3 and res["stats"]["with_hour"] == 2 and res["stats"]["same_slot"] == 1 and res["stats"]["teachers"] == 2

@t
def fewest_choices_first_and_spread():
    sp = school([B, A]); sp["teachers"] = [dict(name=x, dept="English", dept2=None) for x in (B, A)]
    ls = only(A, win(BOTH_MON, 4)) + only(B, win(BOTH_MON, 4) | win(BOTH_TUE, 4))               # A has one hour possible, B has two
    res = PT.choose(sp, ls, DAYS, "afresh")
    assert [(p["day"]) for p in pick_of(res, A)] == ["Mon"] and [p["day"] for p in pick_of(res, B)] == ["Tue"]
    assert res["stats"]["most_together"] == 1

@t
def avoids_recess_when_possible():
    sp = school([A])
    assert PT.choose(sp, only(A, win(BOTH_MON, 11) | win(BOTH_FRI, 4)), DAYS, "afresh")["picks"][0]["day"] == "Fri"
    p = PT.choose(sp, only(A, win(BOTH_MON, 11)), DAYS, "afresh")["picks"][0]
    assert (p["day"], p["times"]) == ("Mon", [clk(11), clk(14)])

@t
def tie_order():
    sp = school([A])
    assert PT.choose(sp, [], DAYS, "afresh")["picks"][0]["times"] == [clk(2), clk(5)]
    assert PT.choose(sp, only(A, win(BOTH_MON, 4) | win(BOTH_MON, 8) | win(BOTH_TUE, 4)), DAYS, "afresh")["picks"][0]["times"] == [clk(4), clk(7)]
    p = PT.choose(sp, only(A, win(BOTH_MON, 8) | win(BOTH_TUE, 4)), DAYS, "afresh")["picks"][0]
    assert (p["day"], p["times"]) == ("Mon", [clk(8), clk(11)])

@t
def none_listed():
    sp = school([A, B]); res = PT.choose(sp, only(A, set()), DAYS, "afresh")
    assert res["none"] == [A] and not pick_of(res, A) and len(pick_of(res, B)) == 1 and res["stats"]["with_hour"] == 1

@t
def stats_counts():
    res = PT.choose(school(), [], DAYS, "afresh"); st = res["stats"]
    assert [(p["teacher"], p["day"], p["times"][0]) for p in res["picks"]] == [(A, "Mon", clk(2)), (C, "Mon", clk(5)), (B, "Mon", clk(8))]
    assert (st["teachers"], st["with_hour"], st["same_slot"], st["most_together"], st["free_now"], st["free_after"]) == (3, 3, 3, 1, 3, 2)
    assert st["tightest"] == dict(day="Odd Mon", time=clk(2)) and st["by_day"] == dict(Mon=3, Tue=0, Wed=0, Thu=0, Fri=0)

@t
def clash_kinds():
    sp = school([A, B, C, D, E]); sp["teachers"].append(dict(name="Mr Kept", dept="English", dept2=None))
    sp["rules"] = [dict(scope="Teacher", target=B, rule="Not available", week="Both", day="Mon", strength="Prefer", **{"from": 4, "to": 6})]
    sp["staff_periods"] = [dict(_id="z", name="Zone class", all=False, depts=[], teachers=[C], week="Both", days=["Mon"], times=[clk(4), clk(7)], place=""),
                           prow(1, A), prow(2, B), prow(3, C), prow(4, D, p0=0), prow(5, "Mr Gone"), prow(6, "Mr Kept", days=("Tue",), p0=6), prow(7, E, days=("Mon",), p0=30, k=3)]
    ls = [dict(d=0, p=4, n=3, teachers=[A])]
    got = sorted((x["id"], x["teacher"], x["why"]) for x in PT.clashes(sp, ls, DAYS))
    assert got == [("r1", A, "lesson"), ("r2", B, "not available"), ("r3", C, "teacher-only period"), ("r4", D, "not lesson time"),
                   ("r5", "Mr Gone", "not on step 4"), ("r7", E, "not lesson time")], got

def saved():
    sp = school(); sp["staff_periods"] = [prow(1, A, p0=2), prow(2, B, days=("Tue",), p0=8), prow(3, C, days=("Wed",), p0=5)]
    return sp

@t
def free_now_means_the_same_with_saved_rows():
    sp = saved(); bare = school()
    assert PT.choose(sp, [], DAYS, "afresh")["stats"]["free_now"] == PT.choose(bare, [], DAYS, "afresh")["stats"]["free_now"] == 3
    ls = only(A, win(BOTH_MON, 2) | win(BOTH_TUE, 6))
    assert PT.choose(sp, ls, DAYS, "clash")["stats"]["free_now"] == PT.choose(bare, ls, DAYS, "clash")["stats"]["free_now"]

@t
def most_free_in_tightest_period_decides():
    sp = school([A, B, C]); sp["day_structure"] = {"Sec2": {d: "XX" + "L" * 22 + "XX" for d in DAYS}}       # no recess: the first key ties
    sp["staff_periods"] = [prow(1, B, days=("Fri",), p0=10), prow(2, C, days=("Fri",), p0=10)]            # B and C are on Personal Time on Friday, so the second key ties too
    ls = only(A, win(BOTH_MON, 4) | win(BOTH_TUE, 4)) + [dict(d=d, p=p, n=1, teachers=[B]) for d, p in sorted(win(BOTH_MON, 4))]    # A has two hours; B is busy on Monday's
    p = PT.choose(sp, ls, DAYS, "missing")["picks"]
    assert [(x["teacher"], x["day"], x["times"][0]) for x in p] == [(A, "Tue", clk(4))]      # Tuesday has 3 teachers free, Monday 2: the earlier weekday only breaks a tie
    ls = only(A, win(BOTH_MON, 4) | win(BOTH_TUE, 4))
    assert [(x["day"], x["times"][0]) for x in PT.choose(sp, ls, DAYS, "missing")["picks"]] == [("Mon", clk(4))]     # equal free: the earlier weekday

@t
def a_rule_with_odd_numbers_does_not_break():
    for frm, to, blocked in ((3.0, "6.0", True), ("3", 6, True), ("x", "y", True), (None, "", True), (True, 6, True)):
        sp = school([A]); sp["rules"] = [dict(scope="Teacher", target=A, rule="Not available", week="Both", day="Mon", strength="Must", **{"from": frm, "to": to})]
        res = PT.choose(sp, [], DAYS, "afresh"); assert len(res["picks"]) == 1, (frm, to)
    sp = school([A]); sp["rules"] = [dict(scope="Teacher", target=A, rule="Not available", week="Both", day="Mon", strength="Must", **{"from": "2.0", "to": 4.0})]
    p = PT.choose(sp, [], DAYS, "afresh")["picks"][0]; assert (p["day"], p["times"][0]) != ("Mon", clk(2)) and p["times"][0] != clk(2)    # 2..4 are blocked on Monday

@t
def together_counts_saved_rows():
    sp = school(); assert PT.together(sp, [], DAYS) == 0
    sp["staff_periods"] = [prow(1, A, p0=2), prow(2, B, p0=3), prow(3, C, days=("Tue",), p0=2)]
    assert PT.together(sp, [], DAYS) == 2
    sp["staff_periods"].append(prow(4, C, p0=3)); assert PT.together(sp, [], DAYS) == 3

@t
def mode_clash_keeps_the_rest():
    sp = saved(); ls = [dict(d=0, p=2, n=3, teachers=[A])]                                # A's Monday hour is now a lesson
    assert [x["id"] for x in PT.clashes(sp, ls, DAYS)] == ["r1"]
    res = PT.choose(sp, ls, DAYS, "clash")
    assert len(res["picks"]) == 1 and res["picks"][0]["id"] == "r1" and res["picks"][0]["teacher"] == A
    assert res["picks"][0]["was"] == dict(week="Both", days=["Mon"], times=[clk(2), clk(5)]) and res["remove"] == [] and res["none"] == []
    assert res["stats"]["with_hour"] == 3 and (res["picks"][0]["day"], res["picks"][0]["times"]) != ("Mon", [clk(2), clk(5)])
    assert PT.choose(sp, [], DAYS, "clash")["picks"] == []

@t
def a_row_no_longer_in_lesson_time_is_chosen_again():
    sp = saved(); sp["staff_periods"][0] = prow(1, A, p0=0)                                     # periods 0 and 1 are no lesson time (a Day structure change)
    assert [(x["id"], x["why"]) for x in PT.clashes(sp, [], DAYS)] == [("r1", "not lesson time")]
    res = PT.choose(sp, [], DAYS, "clash")
    assert [(p["teacher"], p["id"]) for p in res["picks"]] == [(A, "r1")] and res["remove"] == [], res
    p = res["picks"][0]; sp["staff_periods"][0] = dict(sp["staff_periods"][0], week=p["week"], days=[p["day"]], times=p["times"])
    assert PT.clashes(sp, [], DAYS) == []

@t
def mode_missing_adds():
    sp = saved(); sp["teachers"].append(dict(name=D, dept="English", dept2=None))
    res = PT.choose(sp, [], DAYS, "missing")
    assert [(p["teacher"], p["id"], p["was"]) for p in res["picks"]] == [(D, None, None)] and res["stats"]["with_hour"] == 4
    assert PT.choose(sp, [], DAYS, "clash")["picks"] == []
    sp["staff_periods"].append(prow(9, D, p0=2)); assert PT.choose(sp, [], DAYS, "missing")["picks"] == []

@t
def mode_afresh_replaces_all():
    sp = saved(); sp["staff_periods"][0] = prow(1, A, days=("Fri",), p0=6); sp["staff_periods"] += [prow(4, B, week="Odd", days=("Fri",), p0=9), prow(5, B, week="Even", days=("Fri",), p0=9)]
    res = PT.choose(sp, [], DAYS, "afresh")
    assert {p["teacher"] for p in res["picks"]} == {A, B, C} and all(p["id"] in ("r1", "r2", "r3") for p in res["picks"]) and len(res["picks"]) == 3
    assert sorted(res["remove"]) == ["r4", "r5"] and res["stats"]["with_hour"] == 3 and res["stats"]["changed"] == 3
    fresh = PT.choose(school(), [], DAYS, "afresh"); sp2 = school()
    sp2["staff_periods"] = [dict(prow(i, p["teacher"], p["week"], (p["day"],)), times=p["times"]) for i, p in enumerate(fresh["picks"])]
    again = PT.choose(sp2, [], DAYS, "afresh")
    assert again["picks"] == [] and again["remove"] == [] and again["stats"]["with_hour"] == 3 and again["stats"]["changed"] == 0

@t
def hand_changed_row_kept():
    sp = school(); sp["staff_periods"] = [prow(1, A, days=("Mon", "Wed"), p0=2), dict(prow(2, B, p0=8), times=[clk(8), clk(10)]), prow(3, C, p0=5)]
    sp["staff_periods"][1]["times"] = ["09:00", "09:40"]                                          # 40 minutes
    for mode in ("clash", "missing"):
        res = PT.choose(sp, [], DAYS, mode)
        assert res["picks"] == [] and res["remove"] == [] and res["stats"]["with_hour"] == 3, mode

@t
def gone_teacher_removed():
    sp = saved(); sp["staff_periods"].append(prow(8, "Mr Gone"))
    for mode in ("afresh", "clash", "missing"):
        assert PT.choose(sp, [], DAYS, mode)["remove"] == ["r8"], mode

@t
def one_week_school_and_long_day_names():
    d1 = list(WD); sp = school([A], days=d1, weeks=1)
    r = PT.choose(sp, [dict(d=i, p=p, n=1, teachers=[A]) for i in range(5) for p in range(P) if (i, p) not in win([2], 6)], d1, "afresh")
    assert [(p["week"], p["day"], p["times"]) for p in r["picks"]] == [("Both", "Wed", [clk(6), clk(9)])]
    d2 = ["Odd Tues", "Even Tues", "Odd Thurs", "Even Thurs"]; sp = school([A], days=d2)
    r = PT.choose(sp, [dict(d=i, p=p, n=1, teachers=[A]) for i in range(4) for p in range(P) if (i, p) not in win([2, 3], 6)], d2, "afresh")
    assert [(p["week"], p["day"]) for p in r["picks"]] == [("Both", "Thu")]
    sp["staff_periods"] = [prow(1, A, days=("Tue",), p0=3)]
    assert PT.clashes(sp, [dict(d=0, p=3, n=1, teachers=[A])], d2)[0]["why"] == "lesson"

@t
def deterministic():
    sp = saved(); ls = [dict(d=0, p=2, n=3, teachers=[A])]
    for mode in ("afresh", "clash", "missing"): assert PT.choose(sp, ls, DAYS, mode) == PT.choose(copy.deepcopy(sp), copy.deepcopy(ls), DAYS, mode)

@t
def ops_apply():
    sp = saved(); sp["teachers"].append(dict(name=D, dept="English", dept2=None)); sp["teachers"].append(dict(name=E, dept="English", dept2=None))
    sp["staff_periods"] += [prow(8, "Mr Gone"), dict(prow(9, "Zed"), teachers=["Zed"])]
    ls = [dict(d=0, p=2, n=3, teachers=[A])] + only(E, set())                                    # A's hour is a lesson now; E has no possible hour
    for mode in ("afresh", "clash", "missing"):
        res = PT.choose(sp, ls, DAYS, mode); ops = PT.ops(sp, res)
        got = copy.deepcopy(sp); assert sync.apply(got, ops) == 0, mode
        assert PT.clashes(got, ls, DAYS) == [], mode
        have = {r["teachers"][0] for r in S.staff_rows(got) if PT.is_personal(r)}
        want = {A, B, C} | ({D} if mode in ("afresh", "missing") else set())
        assert want <= have and have <= {A, B, C, D}, (mode, have)
        assert "Mr Gone" not in have
        if mode != "clash": assert E in res["none"]
        assert len({r["_id"] for r in S.staff_rows(got)}) == len(S.staff_rows(got))
    res = PT.choose(school(), [], DAYS, "afresh"); empty = school(); assert sync.apply(empty, PT.ops(empty, res)) == 0 and len(empty["staff_periods"]) == 3
    assert PT.clashes(empty, [], DAYS) == []
    ra = PT.ops(sp, PT.choose(sp, ls, DAYS, "missing")); assert ["add", "staff_periods"] == [o[:2] for o in ra if o[0] == "add"][0]
    assert [o for o in PT.remove_all(sp)] == [["del", "staff_periods", r["_id"]] for r in S.staff_rows(sp) if PT.is_personal(r)]
    gone = copy.deepcopy(sp); assert sync.apply(gone, PT.remove_all(sp)) == 0 and not [r for r in S.staff_rows(gone) if PT.is_personal(r)]

EVEN_FRI = ["Even Fri"]

@t
def test_off_days_filters():
    assert PT.off_days({}, DAYS, ["Even Fri", "Sat", 3, "Even Fri"]) == ["Even Fri"]
    assert PT.off_days({}, DAYS, "Even Fri") == [] and PT.off_days({"personal_off": "Even Fri"}, DAYS) == []
    assert PT.off_days({}, DAYS, ["Even Fri", "Odd Mon"]) == ["Odd Mon", "Even Fri"]
    assert PT.off_days({"personal_off": ["Odd Tue"]}, DAYS) == ["Odd Tue"] and PT.off_days({"personal_off": ["Odd Tue"]}, DAYS, []) == []

@t
def test_ticked_day_never_chosen():
    sp = school(NAMES); base = PT.choose(sp, [], DAYS, "afresh")
    res = PT.choose(sp, [], DAYS, "afresh", off=EVEN_FRI)
    assert not [p for p in res["picks"] if p["day"] == "Fri" and p["week"] in ("Both", "Even")], res["picks"]
    assert res["stats"]["with_hour"] == base["stats"]["with_hour"]
    fri = school([A]); ls = only(A, win(BOTH_FRI, 4))
    assert [(p["week"], p["day"]) for p in PT.choose(fri, ls, DAYS, "afresh")["picks"]] == [("Both", "Fri")]
    got = PT.choose(fri, ls, DAYS, "afresh", off=EVEN_FRI)
    assert [(p["week"], p["day"]) for p in got["picks"]] == [("Odd", "Fri")]

@t
def test_friday_only_teacher_gets_odd_friday():
    sp = school([A]); res = PT.choose(sp, only(A, win(BOTH_FRI, 4)), DAYS, "afresh", off=EVEN_FRI)
    assert [(p["week"], p["day"]) for p in res["picks"]] == [("Odd", "Fri")] and res["none"] == []

@t
def test_hour_on_ticked_day_is_a_clash():
    sp = school([A, B]); sp["staff_periods"] = [prow(1, A, days=("Fri",), p0=4), prow(2, B, days=("Mon",), p0=4)]
    assert PT.clashes(sp, [], DAYS) == []
    got = PT.clashes(sp, [], DAYS, off=EVEN_FRI)
    assert got == [dict(id="r1", teacher=A, why=PT.WHY_OFF)] and PT.WHY_OFF == "a day Personal Time is not given"
    res = PT.choose(sp, [], DAYS, "clash", off=EVEN_FRI)
    assert [p["teacher"] for p in res["picks"]] == [A] and res["picks"][0]["id"] == "r1"
    assert not (res["picks"][0]["day"] == "Fri" and res["picks"][0]["week"] in ("Both", "Even"))

@t
def test_lesson_reason_wins():
    sp = school([A]); sp["staff_periods"] = [prow(1, A, days=("Fri",), p0=4)]
    ls = [dict(d=9, p=4, n=1, teachers=[A])]
    assert [x["why"] for x in PT.clashes(sp, ls, DAYS, off=EVEN_FRI)] == ["lesson"]

@t
def test_all_days_ticked():
    sp = school(NAMES[:3]); res = PT.choose(sp, [], DAYS, "afresh", off=list(DAYS))
    assert res["picks"] == [] and res["none"] == sorted(NAMES[:3]) and res["off"] == DAYS

@t
def test_ops_write_the_ticks():
    sp = school(); res = PT.choose(sp, [], DAYS, "afresh", off=EVEN_FRI); o = PT.ops(sp, res)
    assert o[-1] == ["top", "personal_off", ["Even Fri"]] and res["off_changed"] and sum(1 for x in o if x[0] == "top") == 1
    sp2 = school(); sp2["personal_off"] = ["Even Fri"]; sp2["staff_periods"] = [prow(1, A, p0=2), prow(2, "Mr Gone")]
    res2 = PT.choose(sp2, [], DAYS, "clash", off=[]); o2 = PT.ops(sp2, res2)
    assert o2[-1] == ["top", "personal_off", None] and o2[-2] == ["del", "staff_periods", "r2"]
    res3 = PT.choose(sp2, [], DAYS, "afresh"); assert not res3["off_changed"] and not [x for x in PT.ops(sp2, res3) if x[0] == "top"]
    got = copy.deepcopy(sp); assert sync.apply(got, o) == 0 and got["personal_off"] == ["Even Fri"]

@t
def test_saved_ticks_are_the_default():
    sp = school(NAMES); a = PT.choose(sp, [], DAYS, "afresh", off=EVEN_FRI)
    sp["personal_off"] = ["Even Fri"]; b = PT.choose(sp, [], DAYS, "afresh")
    assert b["picks"] == a["picks"] and b["off"] == EVEN_FRI and b["off_changed"] is False

@t
def test_stats_ignore_ticks_for_free_counts():
    sp = school(NAMES[:3]); ls = only(A, win(BOTH_MON, 4))   # A can only have Monday; the others are free all week
    a = PT.choose(sp, ls, DAYS, "afresh")["stats"]; b = PT.choose(sp, ls, DAYS, "afresh", off=EVEN_FRI)["stats"]
    assert b["free_now"] == a["free_now"] > 0 and b["free_after"] == a["free_after"] and b["tightest"] == a["tightest"]
    assert b["tightest"]["day"] != "Even Fri"
    z = PT.choose(sp, [], DAYS, "afresh", off=list(DAYS))["stats"]; assert z["free_now"] == PT.choose(sp, [], DAYS, "afresh")["stats"]["free_now"] > 0

print(f"{n} passed")
