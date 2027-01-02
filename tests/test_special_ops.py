"""Plain-assert tests for what the chat does on a special timetable (plan/specialops.py): .venv/bin/python tests/test_special_ops.py"""
import copy
import json
import os
import sys
import tempfile
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import specials_fixture as X  # noqa: E402
from plan import specialops as O  # noqa: E402
from specials import blocks as B, rules as R  # noqa: E402

M, CAL = X.school()["model"], X.CAL
D5, D6 = "2026-10-05", "2026-10-06"
COUNT = 0


def t(f):
    global COUNT
    f(); COUNT += 1
    return f


def sp(**who):
    return R.new("Orientation", who or {"levels": ["Sec 3", "Sec 4"]}, D5, D6, None, "main", X.MAKER, X.MAKER, M, CAL, X.NOW)


def item(name="Hall talk", start="08:00", end="10:00", **k):
    return dict(dict(dates=[D5], start=start, end=end, name=name, kind="lesson", levels=["Sec 3"], classes=[], places=[], own_classrooms=False, class_parents=None, lines=[]), **k)


def put(s, *items):
    return O.put(s, M, CAL, list(items))


def day(s, iso=D5):
    return [{k: v for k, v in b.items() if k != "rows"} for b in B.blocks_of(s, iso)]


@t
def the_sentence_of_the_design_gives_three_activities():
    s = sp()
    got = put(s, item(places=["hall"]), item("Class time", "10:00", "11:20", own_classrooms=True), item("", "13:00", None, kind="dismissal"))
    a, b, c = day(s)
    assert (a["name"], a["p"], a["n"], a["places"], a["classes"], a["cps"]) == ("Hall talk", 1, 6, ["Hall"], ["3A", "3B"], False), a
    assert (b["own"], b["cps"], b["p"], b["n"]) == (True, True, 7, 4), b
    assert (c["kind"], c["name"], c["p"], c["n"]) == ("home", "Dismissal", 16, M["NP"] - 16), c
    assert got["left"] == [] and len(got["done"]) == 3 and "Hall talk (Sec 3, Mon 5 Oct, 08:00 to 10:00, Hall)" == got["done"][0], got
    assert got["done"][1] == "Class time (Sec 3, Mon 5 Oct, 10:00 to 11:20, own classrooms)" and got["done"][2] == "Dismissal (Sec 3, Mon 5 Oct, from 13:00)"
    assert set(got["parts"]) == {f"{D5}:{x['id']}" for x in (a, b, c)} and all(p[0] is None for p in got["parts"].values())


@t
def the_same_on_several_dates_and_for_some_classes():
    s = sp()
    got = put(s, item(dates=[D5, D6], levels=[], classes=["3b", "4A"]))
    assert [b["classes"] for d in (D5, D6) for b in day(s, d)] == [["3B", "4A"]] * 2
    assert got["done"][0] == "Hall talk (Sec 4 and 3B, Mon 5 Oct, 08:00 to 10:00)", got["done"]


@t
def a_time_off_the_edge_of_a_period_goes_to_the_nearest_and_says_so():
    s = sp()
    got = put(s, item(start="08:10", end="09:10"))
    assert (day(s)[0]["p"], day(s)[0]["n"]) == (1, 4), "half way: the earlier start and the later end"
    assert got["notes"] == ["Hall talk: 08:10 to 09:10 became 08:00 to 09:20."], got
    assert put(sp(), item(start="8:00", end="8:20"))["notes"] == []
    assert "The school day is 07:40 to 16:20" in put(sp(), item(start="18:00", end="19:00"))["left"][0]
    assert "is not a time" in put(sp(), item(start="soon"))["left"][0]
    assert "ends after it starts" in put(sp(), item(start="10:00", end="09:00"))["left"][0]
    assert "when it ends" in put(sp(), item(end=None))["left"][0]
    assert put(sp(), item(start="07:00", end="08:20"))["notes"] == ["Hall talk: 07:00 to 08:20 became 07:40 to 08:20."]


@t
def what_cannot_go_in_is_named_and_the_rest_goes_in():
    s = sp()
    got = put(s, item("Long talk", "11:00", "12:00"), item("Fine", "08:00", "09:00"), item("Else", dates=["2026-10-12"]), item("Who", levels=["Sec 9"]), item("Nobody", levels=[]))
    assert [b["name"] for b in day(s)] == ["Fine"]
    assert got["left"][0].startswith("Long talk (Sec 3, Mon 5 Oct, 11:00 to 12:00): 3A has no lesson time"), got["left"]
    assert got["left"][1] == "Else: Mon 12 Oct is not a date of this special timetable.", got["left"]
    assert got["left"][2] == "Who: Sec 9 is not in this special timetable." and got["left"][3] == "Nobody: it does not say which classes.", got["left"]


@t
def a_place_that_is_no_room_is_named_and_not_put():
    s = sp()
    got = put(s, item(places=["the Hall", "Parade square"]))
    assert day(s)[0]["places"] == ["Hall"]
    assert got["notes"] == ["Hall talk: Parade square is not a room of the timetable, so it was not put in as a place."], got


@t
def the_same_activity_again_is_left():
    s = sp()
    put(s, item())
    got = put(s, item(name="hall  TALK"))
    assert len(day(s)) == 1 and got["parts"] == {} and got["left"] == ["Hall talk (Sec 3, Mon 5 Oct, 08:00 to 10:00) is there already."], got


@t
def a_teacher_cannot_be_given():
    s = sp()
    put(s, item(teachers=["Mr Ben Ong"], group="G3"))
    assert day(s)[0]["teachers"] == [] and day(s)[0]["group"] == R.ENTIRE


def with_teacher():
    s = sp()
    n = B.set_days(s, M, CAL, {D5: [dict(id=None, p=1, n=3, name="Talk", kind="", own=False, places=["Hall"], cps=False, teachers=["Mr Ben Ong"], classes=["3A", "3B"])]})[D5][0]
    return s, n


@t
def a_change_keeps_what_it_does_not_name():
    s, n = with_teacher()
    got = O.change(s, M, CAL, [dict(date=D5, id=n, start="09:00")])
    b = day(s)[0]
    assert (b["id"], b["p"], b["n"], b["teachers"], b["places"]) == (n, 4, 3, ["Mr Ben Ong"], ["Hall"]), b
    assert got["done"] == ["Talk (Sec 3, Mon 5 Oct, 09:00 to 10:00, Hall)"] and list(got["parts"]) == [f"{D5}:{n}"]
    O.change(s, M, CAL, [dict(date=D5, id=n, end="09:20")])
    assert (day(s)[0]["p"], day(s)[0]["n"]) == (4, 1)
    O.change(s, M, CAL, [dict(date=D5, id=n, levels=["Sec 3", "Sec 4"], own_classrooms=True, name="Form time")])
    b = day(s)[0]
    assert (b["classes"], b["own"], b["places"], b["name"], b["teachers"]) == (["3A", "3B", "4A"], True, [], "Form time", ["Mr Ben Ong"]), b


@t
def a_change_to_another_date_moves_it():
    s, n = with_teacher()
    got = O.change(s, M, CAL, [dict(date=D5, id=n, to_date=D6)])
    assert day(s) == [] and day(s, D6)[0]["teachers"] == ["Mr Ben Ong"]
    assert sorted(k[:10] for k in got["parts"]) == [D5, D6]


@t
def a_change_that_cannot_be_leaves_it_as_it_was():
    s, n = with_teacher()
    was = copy.deepcopy(s)
    got = O.change(s, M, CAL, [dict(date=D5, id=n, start="11:00"), dict(date=D5, id=999, name="x"), dict(date=D5, id=n)])
    assert s == was and got["parts"] == {} and len(got["left"]) == 3, got
    assert got["left"][1] == "There is no activity 999 on Mon 5 Oct.", got["left"]


@t
def a_change_to_an_unknown_place_says_so():
    s, n = with_teacher()
    got = O.change(s, M, CAL, [dict(date=D5, id=n, places=["Parade square"])])
    assert day(s)[0]["places"] == ["Hall"] and len(got["notes"]) == 1 and len(got["left"]) == 1, got


@t
def taking_out():
    s, n = with_teacher()
    got = O.remove(s, M, CAL, [dict(date=D5, id=n), dict(date=D6, id=n)])
    assert day(s) == [] and got["done"] == ["Talk (Sec 3, Mon 5 Oct, 08:00 to 09:00, Hall)"] and got["left"] == ["There is no activity %d on Tue 6 Oct." % n]
    assert s["changed"] == {}, "the normal lessons are back"


@t
def taken_back_whole():
    s, n = with_teacher()
    was = day(s)
    a = put(s, item("Extra", "13:00", "14:00"))["parts"]
    b = O.change(s, M, CAL, [dict(date=D5, id=n, name="Changed")])["parts"]
    c = O.remove(s, M, CAL, [dict(date=D5, id=n)])["parts"]
    got = O.back(s, M, CAL, c)
    assert got["stay"] == [] and len(got["back"]) == 1
    b = O.moved(b, got["moved"])                               # the number it had is another now
    assert O.back(s, M, CAL, b)["stay"] == [] and O.back(s, M, CAL, a)["stay"] == []
    assert [dict(x, id=0) for x in day(s)] == [dict(x, id=0) for x in was]


@t
def what_was_dragged_since_stays():
    s = sp()
    parts = put(s, item("One", "08:00", "09:00"), item("Two", "09:00", "10:00"))["parts"]
    bs = day(s); bs[0]["p"] = 13
    B.set_days(s, M, CAL, {D5: bs})
    got = O.back(s, M, CAL, parts)
    assert [b["name"] for b in day(s)] == ["One"] and got["stay"] == ["One (Mon 5 Oct)"] and len(got["back"]) == 1, got
    B.set_days(s, M, CAL, {D5: []})
    assert O.back(s, M, CAL, {k: v for k, v in parts.items() if v[1]["name"] == "One"})["back"] == []


@t
def taken_back_on_more_dates_than_one_save_takes():
    s = R.new("Long", {"levels": ["Sec 3", "Sec 4"]}, D5, "2026-10-30", None, "main", X.MAKER, X.MAKER, M, CAL, X.NOW); dates = sorted(s["days"]); assert len(dates) > B.DATES_MOST
    got = put(s, item(dates=dates)); assert len(got["parts"]) == len(dates)
    back = O.back(s, M, CAL, got["parts"]); assert len(back["back"]) == len(dates) and not any(day(s, d) for d in dates), back


@t
def a_move_goes_back_whole_or_not_at_all():
    for drag in (False, True):
        s, n = with_teacher(); got = O.change(s, M, CAL, [dict(date=D5, id=n, to_date=D6)]); assert len(got["tied"]) == 1 and sorted(got["tied"][0]) == sorted(got["parts"])
        if drag:
            bs = day(s, D6); bs[0]["p"] = 13; B.set_days(s, M, CAL, {D6: bs})
        back = O.back(s, M, CAL, got["parts"], tied=got["tied"])
        assert (len(day(s)), len(day(s, D6))) == ((0, 1) if drag else (1, 0)), (drag, day(s), day(s, D6))
        assert back["stay"] == (["Talk (Tue 6 Oct)"] if drag else []) and len(back["back"]) == (0 if drag else 2), back


@t
def what_is_too_long_is_said_and_the_rest_goes_in():
    s = sp(); got = put(s, item("x" * 121, "13:00", "14:00"), item("Fine"), item("Many", "14:00", "15:00", places=["Hall"] * 3))
    assert "Fine" in [b["name"] for b in day(s)] and len(got["left"]) == 1 and "120" in got["left"][0] and len(got["left"][0]) < 200, got["left"]
    n = day(s)[0]["id"]; got = O.change(s, M, CAL, [dict(date=D5, id=n, name="y" * 121), dict(date=D5, id=n, name="Short")]); assert len(got["left"]) == 1 and day(s)[0]["name"] == "Short", got
    assert "when it starts" in put(s, item(start=None))["left"][0]


@t
def what_is_read_says_the_day_and_no_teacher():
    s, n = with_teacher()
    got = O.read(s, M, CAL)
    a = got["dates"][0]["activities"][0]
    assert a == dict(id=n, name="Talk", kind="lesson", start="08:00", end="09:00", classes="Sec 3", places=["Hall"], own_classrooms=False, class_parents=False, teachers=1), a
    assert got["dates"][0]["date"] == D5 and got["dates"][0]["day"] == "Mon 5 Oct" and got["classes"] == {"Sec 3": ["3A", "3B"], "Sec 4": ["4A"]}
    assert got["dates"][0]["cannot_have"] == {"Sec 3": ["11:20 to 11:40"], "Sec 4": ["11:20 to 11:40"]}, got["dates"][0]
    text = json.dumps(got)
    assert not any(x["name"] in text for x in M["teachers"]) and X.MAKER not in text and "Hall" in got["rooms"]
    assert [d["date"] for d in O.read(s, M, CAL, [D6])["dates"]] == [D6]


@t
def clashes_are_said_once_with_their_times():
    say = lambda p, who="3A": f"{who} has two special lessons at once (Mon 5 Oct, period {p})."
    got = O.clashes([say(2), say(2, "Hall"), say(3), say(3, "Hall"), say(4), say(7), "3A is not in this special timetable on Mon 5 Oct, period 2.", "Something else."], M)
    assert got == ["3A has two special lessons at once (Mon 5 Oct, 08:00 to 09:00 and 09:40 to 10:00).", "Hall has two special lessons at once (Mon 5 Oct, 08:00 to 08:40).",
                   "3A is not in this special timetable on Mon 5 Oct, 08:00 to 08:20.", "Something else."], got
    assert O.clashes([say(99)], M) == [say(99)] and O.clashes([], M) == []
    many = O.clashes([say(2, f"Room {i}") for i in range(30)], M)
    assert len(many) == 21 and many[-1] == "There are 10 more clashes, shown on the days."


print(f"{COUNT} tests passed")
