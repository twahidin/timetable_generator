"""Plain-assert tests for laying approved special timetables on one calendar week of the main timetable (pure):
.venv/bin/python tests/test_specials_overlay.py"""
import copy, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
from datetime import date  # noqa: E402
from exams import fake as F, relief_links as RL  # noqa: E402
from specials import overlay as O, rules as R  # noqa: E402
from ttgen import export as E  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL, OTHER  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PUB = school()
M = PUB["model"]
D5 = date(2026, 10, 5)
MON, TUE = "2026-10-05", "2026-10-06"
WEEK = ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"]
NAMES = dict(zip(WEEK, ["Odd Mon", "Odd Tue", "Odd Wed", "Odd Thu", "Odd Fri"]))
STAMP = "2026-10-01T09:00:00"   # the fixture's now: when approve_now approves


def approved(s):
    return R.as_approved(approve_now(s))

def lay(*copies, pub=None, d=D5):
    return O.lay_on(pub or PUB, list(copies), CAL, d)

def main_day(m, d):
    return [x for x in m["lessons"] if x["d"] == d]

def band(m):
    """the first lesson with two classes and three periods (a band at periods 6 to 8), and its row"""
    return next((i, x) for i, x in enumerate(m["lessons"]) if len(x["classes"]) == 2 and x["n"] == 3)

def pair(m):
    """the first lesson with classes 3A and 4A, and its row"""
    return next((i, x) for i, x in enumerate(m["lessons"]) if x["classes"] == ["3A", "4A"])

def page(m):
    """the model with what the page reads and the sample lacks"""
    return dict(m, generated="", room_cap=m.get("room_cap") or {}, subjects=m.get("subjects") or {},
                checks=m.get("checks") or dict(ok=True, problems=[], after_school=[]), notes=m.get("notes") or [])

def personal(m, sid):
    return E.html_data(page(m), "personal", student_id=sid, app=dict(mode="personal"))["lessons"]

def made_way(L, iso, row):
    key = RL.key_of(M, row, iso, NAMES[iso])
    got = [e for e in L["meta"]["made_way"][iso] if e["key"] == key]
    assert len(got) == 1, got
    return got[0]

def talk(date_, p, n=1, classes=("3A",), name="Welcome talk", teachers=(), room=""):
    return dict(date=date_, p=p, n=n, name=name, classes=list(classes), teachers=list(teachers), room=room)


@t
def week_is_monday_to_friday():
    want = [date(2026, 10, 5 + i) for i in range(5)]
    assert O.week_of(date(2026, 10, 7)) == want and O.week_of(date(2026, 10, 5)) == want and O.week_of(date(2026, 10, 11)) == want
    assert O.week_of("2026-10-09") == want
    assert O.ID_BASE == 1_000_000


@t
def nothing_laid_returns_same_object():
    p = school()
    assert O.lay_on(p, [], CAL, D5) is p
    late = approved(sp(p, who={"classes": ["3A"]}, first="2026-10-19", last="2026-10-23"))
    assert O.lay_on(p, [late], CAL, D5) is p
    assert O.lay_on(p, [late], CAL, date(2026, 10, 21)) is not p, "its own week is laid"
    assert O.lay_on(p, [late], dict(terms=[], holidays=[]), date(2026, 10, 21)) is p, "no calendar: nothing is a school day"
    hol = dict(late, days={"2026-10-12": [0, 25]}, changed={"2026-10-12": {"3A": [0, 1]}})   # the calendar made 12 Oct a holiday
    assert O.lay_on(p, [hol], CAL, date(2026, 10, 12)) is p


@t
def empty_whole_days_for_3A():
    s = approved(sp(PUB, who={"classes": ["3A"]}))
    before = copy.deepcopy(PUB)
    L = lay(s)
    assert PUB == before, "the main timetable is not changed"
    assert L is not PUB and L["codes"] is PUB["codes"] and L["views"] == {} and L["views"] is not PUB["views"]
    assert set(L) == {"meta", "model", "codes", "views"}
    mon = O.day_lessons(L, MON)
    main_mon = main_day(M, 0)
    assert not any("3A" in x["classes"] for x in mon)
    gone = {x["id"] for x in main_mon if x["classes"] == ["3A"]}
    assert gone and not any(x["id"] in gone for x in mon), "3A-only lessons are gone"
    assert [x for x in mon if "left" not in x] == [x for x in main_mon if "3A" not in x["classes"]], "lessons without 3A are the main's"
    assert all(x["left"] == ["3A"] for x in mon if "left" in x) and any("left" in x for x in mon)
    rows = [i for i, x in enumerate(M["lessons"]) if x["d"] == 0 and "3A" in x["classes"]]
    assert [e["key"] for e in L["meta"]["made_way"][MON]] == [RL.key_of(M, i, MON, "Odd Mon") for i in rows]
    for i in rows:
        x, e = M["lessons"][i], made_way(L, MON, i)
        assert e["whole"] == (x["classes"] == ["3A"]), e
        assert e["runs"] == ([] if e["whole"] else list(range(x["p"], x["p"] + x["n"]))), e
        assert e["left"] == ["3A"] and e["special"] == "Orientation week" and e["classes"] == x["classes"]
        assert (e["p"], e["n"], e["subject"], e["group"], e["teachers"]) == (x["p"], x["n"], x["subject"], x["group"], x["teachers"])
    assert not any("3A" in x["classes"] for x in O.day_lessons(L, TUE)), "Odd Tue too"
    assert [e["whole"] for e in L["meta"]["made_way"][TUE]] == [True]
    assert O.day_lessons(L, "2026-10-07") == main_day(M, 2) and L["meta"]["made_way"]["2026-10-07"] == []


@t
def band_keeps_running():
    i, x = pair(M)
    assert x["d"] == 0
    s = sp(PUB, who={"classes": ["3A"]}, start="main")
    R.set_cells(s, M, CAL, MON, "3A", list(range(x["p"], x["p"] + x["n"])), False)
    L = lay(approved(s))
    got = [y for y in O.day_lessons(L, MON) if y["id"] == x["id"]]
    assert len(got) == 1, got
    y = got[0]
    assert y["classes"] == ["4A"] and y["left"] == ["3A"]
    assert (y["teachers"], y["room"], y["subject"], y["group"], y["p"], y["n"], y["d"]) == (x["teachers"], x["room"], x["subject"], x["group"], x["p"], x["n"], 0)
    e = made_way(L, MON, i)
    assert e["left"] == ["3A"] and e["whole"] is False and e["runs"] == list(range(x["p"], x["p"] + x["n"]))
    assert len(L["meta"]["made_way"][MON]) == 1, "only that lesson made way"
    assert [z for z in O.day_lessons(L, MON) if z["id"] != x["id"]] == [z for z in main_day(M, 0) if z["id"] != x["id"]]


@t
def students_follow_their_class():
    s = sp(PUB, who={"classes": ["3A"]}, start="main")
    R.put_lesson(s, M, CAL, talk(MON, 6, 3, teachers=[OTHER], room="Hall"))
    s = approved(s)
    LM = lay(s)["model"]
    bands = [x for x in main_day(M, 0) if len(x["classes"]) == 2 and x["n"] == 3]
    assert {x["group"] for x in bands} == {"3PC1", "3CS1"}
    a3 = next(x for x in M["students"] if x["cls"] == "3A" and x["groups"] == ["3PC1"])
    b3 = next(x for x in M["students"] if x["cls"] == "3B" and x["groups"] == ["3PC1"])
    is_band = lambda x: x["d"] == 0 and x["group"] == "3PC1" and x["p"] <= 6 < x["p"] + x["n"]
    assert any(is_band(x) for x in E.student_rows(M, "3A", ["3PC1"])), "the main timetable still gives it"
    mine = E.student_rows(LM, "3A", ["3PC1"])
    assert not any(is_band(x) for x in mine), "a 3A student gets no band lesson"
    sl = [x for x in mine if x.get("special") == s["id"]]
    assert len(sl) == 1 and sl[0]["group"] == "Entire Class" and (sl[0]["d"], sl[0]["p"], sl[0]["n"]) == (0, 6, 3)
    assert any(is_band(x) and x["classes"] == ["3B"] for x in E.student_rows(LM, "3B", ["3PC1"])), "a 3B student still gets it"
    assert not any(x.get("special") for x in E.student_rows(LM, "3B", ["3PC1"]))
    pa = personal(LM, a3["id"])
    band_row = lambda r: r[1] == 0 and r[8] == "3PC1" and r[2] <= 6 < r[2] + r[3]
    assert not any(band_row(r) for r in pa), "nor in the personal view"
    assert any(r[1] == 0 and r[2] == 6 and r[8] == "Entire Class" and r[7] == "Welcome talk" for r in pa)
    assert any(band_row(r) for r in personal(LM, b3["id"]))
    assert any(band_row(r) for r in personal(M, a3["id"])), "the main personal view is as before"


@t
def one_class_leaves_one_period():
    i, x = band(M)
    s = sp(PUB, who={"classes": ["3A"]}, start="main")
    R.set_cells(s, M, CAL, MON, "3A", [x["p"]], False)
    L = lay(approved(s))
    runs = [y for y in O.day_lessons(L, MON) if y["subject"] == x["subject"] and y["group"] == x["group"]]
    assert [(y["p"], y["n"], y["classes"], y.get("left")) for y in runs] == [(6, 1, ["3B"], ["3A"]), (7, 2, ["3A", "3B"], None)], runs
    assert runs[0]["id"] == x["id"] and runs[1]["id"] >= O.ID_BASE and "left" not in runs[1]
    assert all((y["teachers"], y["room"]) == (x["teachers"], x["room"]) for y in runs)
    e = made_way(L, MON, i)
    assert e["left"] == ["3A"] and e["whole"] is False and e["runs"] == [6, 7, 8]


@t
def middle_period_cut():
    i, x = band(M)
    assert (x["p"], x["n"]) == (6, 3)
    s = sp(PUB, start="main")   # Sec 3
    for c in x["classes"]:
        R.set_cells(s, M, CAL, MON, c, [7], False)
    L = lay(approved(s))
    runs = [y for y in O.day_lessons(L, MON) if y["subject"] == x["subject"] and y["group"] == x["group"]]
    assert [(y["p"], y["n"], y["classes"]) for y in runs] == [(6, 1, x["classes"]), (8, 1, x["classes"])], runs
    assert runs[0]["id"] == x["id"] and runs[1]["id"] >= O.ID_BASE and not any("left" in y for y in runs)
    assert all((y["teachers"], y["room"]) == (x["teachers"], x["room"]) for y in runs)
    e = made_way(L, MON, i)
    assert e["runs"] == [6, 8] and e["whole"] is False and e["left"] == ["3A", "3B"]
    split = sorted(y["id"] for y in L["model"]["lessons"] if y["id"] >= O.ID_BASE)
    assert split == [O.ID_BASE, O.ID_BASE + 1] and runs[1]["id"] == O.ID_BASE, "split runs take ids in the main lessons' order"


@t
def band_rows_with_one_id_share_their_new_ids():
    """the real model gives every row of one placed band the same id: their later runs share one new id too"""
    p = school()
    rows = [i for i, x in enumerate(p["model"]["lessons"]) if len(x["classes"]) == 2 and x["n"] == 3]
    assert len(rows) == 2
    for i in rows:
        p["model"]["lessons"][i]["id"] = 3
    s = sp(p, start="main")
    for c in ("3A", "3B"):
        R.set_cells(s, p["model"], CAL, MON, c, [7], False)
    L = O.lay_on(p, [approved(s)], CAL, D5)
    got = [(y["group"], y["p"], y["id"]) for y in O.day_lessons(L, MON) if y["n"] == 1 and y["p"] in (6, 8) and len(y["classes"]) == 2]
    assert sorted(got) == sorted([("3PC1", 6, 3), ("3PC1", 8, O.ID_BASE), ("3CS1", 6, 3), ("3CS1", 8, O.ID_BASE)]), got


@t
def band_rows_cut_differently_keep_one_span_per_id():
    """R12: one band placement (one id), 3PC1 for 3A + 3B and 3CS1 for 3B only; 3A leaves period 6. Each span of the id that day
    gets one id: the earliest and longest (3CS1, untouched, periods 6 to 8) keeps it; 3PC1's two runs take new ids"""
    p = school()
    rows = [i for i, x in enumerate(p["model"]["lessons"]) if len(x["classes"]) == 2 and x["n"] == 3]
    for i in rows:
        p["model"]["lessons"][i]["id"] = 3
    cs = next(i for i in rows if p["model"]["lessons"][i]["group"] == "3CS1")
    p["model"]["lessons"][cs]["classes"] = ["3B"]
    s = sp(p, who={"classes": ["3A"]}, start="main")
    R.set_cells(s, p["model"], CAL, MON, "3A", [6], False)
    L = O.lay_on(p, [approved(s)], CAL, D5)
    mon = O.day_lessons(L, MON)
    spans = {}
    for y in mon:
        spans.setdefault(y["id"], set()).add((y["p"], y["n"]))
    assert all(len(v) == 1 for v in spans.values()), spans
    got = sorted((y["group"], y["p"], y["n"], y["classes"], y["id"]) for y in mon if y["group"] in ("3PC1", "3CS1"))
    assert got == [("3CS1", 6, 3, ["3B"], 3), ("3PC1", 6, 1, ["3B"], O.ID_BASE), ("3PC1", 7, 2, ["3A", "3B"], O.ID_BASE + 1)], got
    assert next(y for y in mon if y["group"] == "3CS1") is p["model"]["lessons"][cs], "the untouched row is kept as it is"
    view = E.class_view(page(L["model"]), "3B")
    cells = [(c["p"], c["n"], c["id"]) for c in view["cells"] if c["d"] == 0 and "3CS1" in c["lines"]]
    assert cells == [(6, 3, 3)], cells


@t
def kept_cells_change_nothing():
    s = sp(PUB, who={"classes": ["3A"]}, start="main")
    teacher = F.TEACHERS[0][0]
    R.put_lesson(s, M, CAL, talk(MON, 2, teachers=[teacher], room="3-01"))
    s = approved(s)
    L = lay(s)
    mon, main_mon = O.day_lessons(L, MON), main_day(M, 0)
    assert mon[:len(main_mon)] == main_mon, "main lessons unchanged"
    added = mon[len(main_mon):]
    assert added == [dict(id=O.ID_BASE, d=0, p=2, n=1, level="Sec 3", block="", classes=["3A"], subject="Welcome talk",
                          group="Entire Class", teachers=[teacher], room="3-01", ext=False, rain="", new=True, special=s["id"])], added
    assert L["meta"]["made_way"][MON] == []
    assert L["model"]["lessons"][:len(M["lessons"])] == M["lessons"]


@t
def ids_and_names():
    a = sp(PUB, name="Sec 3 camp", who={"classes": ["3A"]}, start="main", id="bbbbbbbbbbbb")
    R.set_cells(a, M, CAL, MON, "3A", [7], False)                                                    # splits both bands
    R.put_lesson(a, M, CAL, talk(MON, 3, name="Camp briefing", teachers=[OTHER], room="Camp Hut"))   # lesson 1
    R.put_lesson(a, M, CAL, talk(MON, 2, name="Team games", teachers=[F.TEACHERS[0][0]], room="3-01"))   # lesson 2
    b = sp(PUB, name="Sec 4 talk", who={"classes": ["4A"]}, start="main", id="aaaaaaaaaaaa")
    R.put_lesson(b, M, CAL, talk(MON, 6, classes=("4A",), name="Careers talk", teachers=[OTHER], room="Hall"))
    a, b = approved(a), approved(b)
    before = copy.deepcopy(PUB)
    L = lay(a, b)
    assert L == lay(b, a), "the same copies give the same ids, in any order"
    assert PUB == before
    main_ids = {x["id"] for x in M["lessons"]}
    new = [y for y in L["model"]["lessons"] if y["id"] not in main_ids]
    assert all(y["id"] >= O.ID_BASE for y in new)
    split = [y for y in new if not y.get("new")]
    assert [y["id"] for y in split] == [O.ID_BASE + k for k in range(4)], "runs at period 7 and 8 of each band, in the main lessons' order"
    assert [(y["group"], y["p"]) for y in split] == [("3PC1", 7), ("3PC1", 8), ("3CS1", 7), ("3CS1", 8)]
    specials = [y for y in L["model"]["lessons"] if y.get("new")]
    assert [(y["id"], y["special"], y["subject"]) for y in specials] == [
        (O.ID_BASE + 4, b["id"], "Careers talk"), (O.ID_BASE + 5, a["id"], "Camp briefing"), (O.ID_BASE + 6, a["id"], "Team games")]
    LM = L["model"]
    assert "subjects" not in M and {"Camp briefing", "Team games", "Careers talk"} <= set(LM["subjects"])
    assert LM["subjects"]["Camp briefing"]["dept"] == "" and isinstance(LM["subjects"]["Camp briefing"]["color"], int)
    assert LM["room_ix"]["Camp Hut"]["kind"] == "other" and "Camp Hut" not in M["room_ix"]
    assert {"LT1&2", "LT1", "LT2"} <= set(LM["room_ix"]), "a combined venue and its rooms keep their pages"
    assert LM["teacher_ix"][OTHER]["short"] == OTHER and OTHER not in M["teacher_ix"]
    assert LM["rooms"][:len(M["rooms"])] == M["rooms"] and LM["teachers"][:len(M["teachers"])] == M["teachers"]
    assert LM["class_ix"] == M["class_ix"] and LM["classes"] == M["classes"] and LM["days"] is M["days"] and LM["grid"] is M["grid"]
    assert L["meta"]["published_at"].endswith(" + Sec 4 talk, approved %s + Sec 3 camp, approved %s" % (STAMP, STAMP)), "copies in id order"


@t
def two_copies_leave_one_lesson():
    """a Sec 3 and a Sec 4 special timetable the same day, each taking its class out of the 3A + 4A lesson: one made-way entry"""
    i, x = pair(M)
    a = sp(PUB, name="Sec 4 talk", who={"classes": ["4A"]}, start="main", id="bbbbbbbbbbbb")
    b = sp(PUB, name="Sec 3 camp", who={"classes": ["3A"]}, start="main", id="aaaaaaaaaaaa")
    R.set_cells(a, M, CAL, MON, "4A", [x["p"]], False)
    R.set_cells(b, M, CAL, MON, "3A", [x["p"]], False)
    L = lay(approved(a), approved(b))
    assert not any(y["id"] == x["id"] for y in O.day_lessons(L, MON)), "nobody is left in it: it is gone"
    e = made_way(L, MON, i)
    assert e["whole"] is True and e["runs"] == [] and e["left"] == ["3A", "4A"] and e["special"] == "Sec 3 camp and Sec 4 talk", e
    assert len(L["meta"]["made_way"][MON]) == 1


@t
def ids_skip_a_main_id():
    p = school()
    p["model"]["lessons"][-1]["id"] = O.ID_BASE   # a main lesson (another day) already holds ID_BASE
    s = sp(p, who={"classes": ["3A"]}, start="main")
    R.put_lesson(s, p["model"], CAL, talk(MON, 2))
    L = O.lay_on(p, [approved(s)], CAL, D5)
    assert [y["id"] for y in L["model"]["lessons"] if y.get("new")] == [O.ID_BASE + 1]


@t
def gone_class_and_break_left_out():
    s = approved(sp(PUB, who={"classes": ["3A"]}, start="main"))
    mk = lambda id_, p, n, classes, name: dict(id=id_, date=MON, p=p, n=n, name=name, classes=classes, teachers=[], room="", group="Entire Class")
    s["lessons"] = [mk(1, 2, 1, ["3A", "9Z"], "Gone class talk"), mk(2, 11, 1, ["3A"], "Break talk"),
                    mk(3, 10, 2, ["3A"], "Into the break"), mk(4, 3, 1, ["9Z"], "Nobody left")]
    got = [y for y in O.day_lessons(lay(s), MON) if y.get("new")]
    assert [(y["subject"], y["classes"], y["level"], y["id"]) for y in got] == [("Gone class talk", ["3A"], "Sec 3", O.ID_BASE)], got


@t
def only_its_dates():
    s = approved(sp(PUB, who={"classes": ["3A"]}, first=MON, last=MON))
    L = O.lay_on(PUB, [s], CAL, date(2026, 10, 6))   # the week, from its Tuesday
    assert L is not PUB
    assert O.day_lessons(L, TUE) == main_day(M, 1), "Odd Tue is the main's"
    assert not any("3A" in x["classes"] for x in O.day_lessons(L, MON))
    assert set(L["meta"]["specials"]) == {MON} and set(L["meta"]["made_way"]) == {MON}
    assert O.lay_on(PUB, [s], CAL, date(2026, 10, 13)) is PUB, "a date the copy has not: the main"
    assert O.lay_on(PUB, [s], CAL, date(2026, 10, 19)) is PUB
    assert O.day_lessons(PUB, TUE, CAL) == main_day(M, 1), "the main itself, with a calendar"


@t
def meta_lists():
    p = school()
    p["meta"]["published_at"] = "30 Sep 2026, 10:00"
    s = approved(sp(p, who={"classes": ["3A"]}))
    L = O.lay_on(p, [s], CAL, D5)
    assert L["meta"]["published_at"] == "30 Sep 2026, 10:00 + Orientation week, approved " + STAMP
    assert p["meta"]["published_at"] == "30 Sep 2026, 10:00" and L["meta"]["school"] == p["meta"]["school"]
    assert L["meta"]["specials"] == {iso: [dict(id=s["id"], name="Orientation week", classes=["3A"], periods=[0, 25])] for iso in WEEK}
    assert set(L["meta"]["made_way"]) == set(WEEK) and all(isinstance(v, list) for v in L["meta"]["made_way"].values())
    assert L["meta"]["week"] == NAMES


@t
def checks_made_again():
    p = school()
    m = p["model"]
    m.update(planned={}, room_cap={})
    m["checks"] = E.check_model(m)
    assert m["checks"]["ok"]
    s = sp(p, who={"classes": ["3A"]}, start="main")
    R.put_lesson(s, m, CAL, talk(MON, 2, teachers=["Mr Daniel Koh"], room="3-01"))   # he has 4A at periods 1 and 2
    L = O.lay_on(p, [approved(s)], CAL, D5)
    assert L["model"]["checks"] == E.check_model(L["model"]) and L["model"]["checks"] is not m["checks"]
    assert any("Mr Daniel Koh" in x for x in L["model"]["checks"]["problems"]) and m["checks"]["ok"]
    assert "checks" not in lay(approved(sp(PUB, who={"classes": ["3A"]})))["model"], "the main has none: the laid model has none"


@t
def special_lesson_keeps_to_its_classes():
    """a lesson moved from a band keeps its group so the group's students follow it: those of its own classes only (R10)"""
    s = sp(PUB, who={"classes": ["3A"]}, start="main")
    R.put_lesson(s, M, CAL, dict(talk(MON, 2, name="Chemistry catch-up", teachers=["Mr Ben Ong"], room="Lab 3-08"), group="3PC1"))
    LM = lay(approved(s))["model"]
    a3 = next(x for x in M["students"] if x["cls"] == "3A" and x["groups"] == ["3PC1"])
    b3 = next(x for x in M["students"] if x["cls"] == "3B" and x["groups"] == ["3PC1"])
    hit = lambda rows: [x for x in rows if x["subject"] == "Chemistry catch-up"]
    assert len(hit(E.student_rows(LM, "3A", ["3PC1"]))) == 1, "a 3A student in 3PC1 has it"
    assert hit(E.student_rows(LM, "3B", ["3PC1"])) == [], "a 3B student in 3PC1 does not"
    assert hit(E.student_rows(LM, "3A", ["3CS1"])) == [], "nor a 3A student in another group"
    in_page = lambda sid: [r for r in personal(LM, sid) if r[7] == "Chemistry catch-up"]
    assert len(in_page(a3["id"])) == 1 and in_page(b3["id"]) == []


@t
def laid_checks_have_no_false_clash():
    """3A leaves the bands at periods 6 to 8 for a special lesson: its students in 3PC1 and 3CS1 are not in two lessons (R10)"""
    p = school()
    m = p["model"]
    m.update(planned={("G", "3PC1"): 3, ("G", "3CS1"): 3}, room_cap={})
    m["checks"] = E.check_model(m)
    main_checks = copy.deepcopy(m["checks"])
    assert m["checks"]["ok"], m["checks"]["problems"]
    s = sp(p, who={"classes": ["3A"]}, start="main")
    R.put_lesson(s, m, CAL, talk(MON, 6, 3, teachers=[OTHER], room="Hall"))
    LM = O.lay_on(p, [approved(s)], CAL, D5)["model"]
    assert not any("two lessons at the same time" in x for x in LM["checks"]["problems"]), LM["checks"]["problems"]
    assert m["checks"] == main_checks, "the main's checks are unchanged"
    extra = dict(id=999, d=0, p=0, n=1, level="Sec 3", block="", classes=["3B"], subject="Extra", group="3PC1", teachers=[], room="",
                 ext=False, rain="", left=["3A"])   # a real clash for 3B's students in 3PC1 (3B has Mathematics then), none for 3A's
    got = [x for x in E.check_model(dict(LM, lessons=LM["lessons"] + [extra]))["problems"] if "two lessons at the same time" in x]
    assert len(got) == 1 and got[0].startswith("10 students have two lessons at the same time, e.g. 3B-01, ") and "3A-" not in got[0], got


@t
def pure():
    src = open(O.__file__).read()
    assert "open(" not in src and "import os" not in src and "today(" not in src and "now(" not in src


print(f"{COUNT} special timetable overlay tests passed")
