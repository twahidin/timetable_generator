"""Plain-assert tests for special timetables on breaks, placed breaks, going home and several places:
.venv/bin/python tests/test_specials_breaks.py"""
import copy, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
from datetime import date  # noqa: E402
import hubrooms as HR  # noqa: E402
from specials import overlay as O, review as V, rules as R  # noqa: E402
from ttgen import export as E  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

MON, TUE = "2026-10-05", "2026-10-06"
D5 = date(2026, 10, 5)
RECESS, LUNCH, GAP = 11, 16, 25

def breaks_school():
    """the fixture's school with assembly at 0 for Tuesday only, recess at 11, lunch at 16 and the day over at 25"""
    pub = school()
    m = pub["model"]
    mon = "L" * 11 + "R" + "L" * 4 + "U" + "L" * 8 + "."
    m["grid"] = {lv: [mon, "F" + mon[1:]] + [mon] * (m["ND"] - 2) for lv in m["levels"]}
    m["subjects"] = {s: dict(short=s, dept="", color=i % 5) for i, s in enumerate(dict.fromkeys(x["subject"] for x in m["lessons"]))}
    m["room_cap"] = {r["name"]: 1 for r in m["rooms"]}
    return pub

PUB = breaks_school()
M = PUB["model"]

def add(s, name="Hall talk", classes=("3A",), p=1, n=1, date=MON, **k):
    """a row put straight on the record, as specials.blocks writes one, with its cells"""
    row = dict(id=R._take_id(s), date=date, p=p, n=n, name=name, classes=list(classes), teachers=list(k.pop("teachers", [])), room=k.pop("room", ""), group=R.ENTIRE, **k)
    s["lessons"].append(row)
    R._put_changed(s, R.row_cells(R.space(s, M, CAL, date, place=True), row))
    return row

def one(**k):
    return sp(PUB, start="main", **k)

def lay(*ss):
    return O.lay_on(PUB, [R.as_approved(approve_now(copy.deepcopy(s))) for s in ss], CAL, D5)

def codes(laid, cls, d=0):
    m = laid["model"]
    return (m["cgrid"].get(cls) or m["grid"][m["class_ix"][cls]["level"]])[d]

def told(s, iso=MON):
    return V.review(s, PUB, CAL, [])["told"][iso]


@t
def place_slots_take_breaks_and_nothing_else():
    assert R.place_slots(M, "3A", 0) == set(range(25)), R.place_slots(M, "3A", 0)
    assert R.place_slots(M, "3A", 1) == set(range(1, 25)), "assembly is never one"
    assert R.lesson_slots(M, "3A", 0) == set(range(25)) - {RECESS, LUNCH}

@t
def a_lesson_on_the_usual_recess_is_laid():
    before = copy.deepcopy(dict(grid=M["grid"], cgrid=M["cgrid"], room_parts=M["room_parts"], rooms=M["rooms"]))
    s = one()
    lid = R.put_lesson(s, M, CAL, dict(date=MON, p=10, n=2, name="Hall talk", classes=["3A"]))
    assert R.refusals(s, M, CAL, []) == [] and lid
    laid = lay(s)
    assert [x["subject"] for x in O.day_lessons(laid, MON) if x.get("special")] == ["Hall talk"]
    assert codes(laid, "3A")[RECESS] == "L" and codes(laid, "3A")[LUNCH] == "U" and codes(laid, "3B")[RECESS] == "R"
    assert dict(grid=M["grid"], cgrid=M["cgrid"], room_parts=M["room_parts"], rooms=M["rooms"]) == before, "the main model is not touched"
    check = lambda m: E.check_model(dict(m, planned={}))["problems"]
    assert check(laid["model"]) == check(M), "no \"sits in a break\" for a special lesson"

@t
def assembly_and_after_the_day_stay_refused():
    s = one()
    for day, p in ((TUE, 0), (MON, GAP)):
        try: R.put_lesson(s, M, CAL, dict(date=day, p=p, n=1, name="Talk", classes=["3A"]))
        except ValueError as e: assert "no lesson time" in str(e), e
        else: raise AssertionError("taken")

@t
def an_untouched_recess_is_not_an_empty_lesson():
    s = sp(PUB, start="empty")
    assert RECESS not in s["changed"][MON]["3A"] and LUNCH not in s["changed"][MON]["3A"]
    assert not any("period 12" in x for x in told(s)), told(s)

@t
def a_dropped_lesson_gives_its_recess_back():
    s = one()
    lid = R.put_lesson(s, M, CAL, dict(date=MON, p=10, n=2, name="Talk", classes=["3A"]))
    R.drop_lesson(s, lid, M, CAL)
    assert s["changed"][MON]["3A"] == [10], s["changed"]

@t
def a_placed_break_is_a_break_and_no_lesson():
    s = one()
    add(s, "Recess", p=5, kind="break")
    add(s, "Lunch", p=6, kind="break")
    assert R.refusals(s, M, CAL, []) == []
    laid = lay(s)
    assert codes(laid, "3A")[5:7] == "RU" and not [x for x in O.day_lessons(laid, MON) if x.get("special")]
    r = V.review(s, PUB, CAL, [])
    assert r["relief"] == [] and r["lessons"] == 0 and not any("nothing in" in x for x in r["told"][MON]), r["told"]

@t
def a_class_that_goes_home_has_nothing_after():
    s = one()
    add(s, "Go home", p=6, n=20, kind="home")
    assert R.refusals(s, M, CAL, []) == []
    laid = lay(s)
    assert codes(laid, "3A")[6:] == "." * 20
    assert not [x for x in O.day_lessons(laid, MON) if "3A" in x["classes"] and x["p"] >= 6]
    assert [x for x in O.day_lessons(laid, MON) if "3B" in x["classes"] and x["p"] >= 6], "3B's band runs on"
    lines = told(s)
    assert "Dismissal at 09:40: 3A." in lines and not any("nothing in" in x for x in lines), lines

@t
def a_class_left_with_no_break_is_said():
    s = one()
    add(s, "Camp", classes=("3A", "3B"), p=10, n=8)
    assert "3A and 3B have no recess or lunch on this day." in told(s), told(s)
    add(s, "Recess", p=5, kind="break")
    assert "3B has no recess or lunch on this day." in told(s), told(s)

@t
def two_at_once_counts_breaks_and_going_home():
    s = one()
    add(s, "Go home", p=6, n=20, kind="home")
    add(s, "Talk", p=8)
    assert any("3A has two special lessons at once" in x for x in R.refusals(s, M, CAL, []))

@t
def teachers_and_rooms_show_no_recess_over_a_special_lesson():
    s = one()
    add(s, p=10, n=2, teachers=["Ms Chloe Tan"], room="Hall")
    m = lay(s)["model"]
    assert E.teacher_view(m, "Ms Chloe Tan")["codes"][0][RECESS] == "L"
    assert E.room_view(m, "Hall")["codes"][0][RECESS] == "L"
    assert E.teacher_view(M, "Ms Chloe Tan")["codes"][0][RECESS] == "R"

@t
def several_places_are_each_used():
    s = one()
    add(s, "Stations", p=1, n=2, room="Hall / LT1", rooms=["Hall", "LT1"])
    laid = lay(s)
    m = laid["model"]
    assert [x["room"] for x in O.day_lessons(laid, MON) if x.get("special")] == ["Hall / LT1"], "one lesson"
    assert "Hall / LT1" not in [r["name"] for r in m["rooms"]] + list(m["room_ix"])
    for r in ("Hall", "LT1"): assert any("Stations" in c["title"] for c in E.room_view(m, r)["cells"]), r
    got = HR.holds(laid, CAL, [], D5, D5)
    mine = {x["room"] for x in got["taken"] if x["start"] == "08:00"}
    assert {"Hall", "LT1", "LT1&2"} <= mine and not any("/" in x["room"] for x in got["taken"]), got["taken"]
    assert not any("/" in v for v in got["venues"])
    assert E.html_data(dict(m, generated="", notes=[], checks=dict(ok=True, problems=[], after_school=[])))["joined"] == {"Hall / LT1": ["Hall", "LT1"]}

@t
def one_place_of_several_clashes():
    s = one()
    add(s, "Stations", p=1, n=2, room="Hall / LT1&2", rooms=["Hall", "LT1&2"])
    add(s, "Talk", classes=("3B",), p=2, room="LT1")
    assert any(x.startswith("LT1 has two special lessons at once") for x in R.refusals(s, M, CAL, [])), R.refusals(s, M, CAL, [])

@t
def copying_a_day_keeps_the_new_parts():
    s = one()
    a = add(s, "Stations", p=1, room="Hall / LT1", rooms=["Hall", "LT1"], own=False)
    a["block"] = a["id"]
    add(s, "Go home", p=6, n=20, kind="home")
    R.copy_day(s, M, CAL, MON, [TUE])
    got = [x for x in s["lessons"] if x["date"] == TUE]
    assert [x.get("rooms") for x in got] == [["Hall", "LT1"], None] and got[1]["kind"] == "home"
    assert got[0]["block"] != a["block"], "its own activity"

@t
def published_again_says_what_no_longer_fits():
    s = one()
    add(s, p=RECESS)
    add(s, "Go home", p=20, n=6, kind="home")
    s = approve_now(s)
    assert V.checked_again(s, PUB, CAL) == []

@t
def the_line_on_the_page_leaves_out_the_rest_of_the_day():
    s = one()
    add(s, "Go home", p=6, n=20, kind="home")
    assert R.goes_home(s) and R.goes_home(s, "3A") and not R.goes_home(s, "3B")

print(f"{COUNT} passed")
