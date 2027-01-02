"""Plain-assert tests for the reliefs shown on the published timetable (relief/onpage.py): .venv/bin/python tests/test_relief_onpage.py.
The made-up school is test_relief_hubmine.py's."""
import os
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_relief_hubmine.py")
_src = open(_f, encoding="utf-8").read()
exec(compile(_src[:_src.index("\n@t\n")], _f, "exec"))
import copy  # noqa: E402
from relief import onpage as OP  # noqa: E402

date = datetime.date.fromisoformat
def W(a=MON12, b="2026-10-16", shown=PUB, links=None): return OP.rows(PUB, shown, RS.load(PUB), date(a), date(b), NOW[0], links)
def at(shown, day, p, who): return next(i for i, x in enumerate(shown["model"]["lessons"]) if who in x["teachers"] and x["d"] == DAYS.index(day) and x["p"] == p)

@t
def a_sent_out_relief_is_one_row():
    r = ask(); send(r, K2)
    assert W() == [dict(date=TUE13, d=DAYS.index(TUE), p=2, n=2, start="09:00", end="10:00", rows=[at(PUB, TUE, 2, EVE)], kind="relief",
                        absent=EVE, relief=FAY, lesson="1C Science", room="R1", combined="")]

@t
def nothing_before_it_reaches_them():
    r = ask(); pick(r, K2); assert W() == []
    CV.approve(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert W() == []
    NOW[0] = "2026-10-12T21:00:00+08:00"; CV.send_out(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert W() == []
    NOW[0] = "2026-10-13T07:00:00+08:00"; assert [v["relief"] for v in W()] == [FAY]

@t
def never_the_reason():
    r = ask(); send(r, K2); got = W(); assert len(got) == 1
    text = json.dumps(got); assert "private" not in text.lower() and "Medical" not in text, text

@t
def only_its_own_week():
    r = ask(); send(r, K2); assert len(W()) == 1 and len(W(TUE13, TUE13)) == 1
    assert W("2026-10-05", "2026-10-09") == [] and W("2026-10-19", "2026-10-23") == []

@t
def a_date_that_is_no_school_day_is_left_out():
    r = ask(); send(r, K2); assert len(W()) == 1
    store.write_json(RS.PATH, dict(calendar=dict(CAL, holidays=[dict(start=TUE13, end=TUE13, name="Closed")]), heads=HEADS))
    try: assert W() == []
    finally: store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))

@t
def asked_to_change_still_shows():
    r = ask(); send(r, K2); CV.ask_change(r["id"], K2, "Busy", FAY)
    assert [v["relief"] for v in W()] == [FAY] and "Busy" not in json.dumps(W())

@t
def cancelled_or_stopped_is_left_out():
    class Stops:
        def stopped(self, x): return "An exam" if x["key"] == K2 else ""
    r = ask(); send(r, K2); assert len(W()) == 1
    assert W(links=Stops()) == []
    AB.cancel(r["id"], "Back", EVE); assert W() == []

@t
def a_split_lesson_has_a_row_a_part():
    r = ask(); CV.split(r["id"], K2, 3, TIM); send(r, K2 + "#1")
    got = W(); assert len(got) == 1, got
    assert (got[0]["p"], got[0]["n"], got[0]["start"], got[0]["end"], got[0]["rows"]) == (3, 1, "09:30", "10:00", [at(PUB, TUE, 2, EVE)]), got
    send(r, K2 + "#0", TIM); assert [(v["p"], v["n"], v["relief"]) for v in W()] == [(2, 1, TIM), (3, 1, FAY)]

@t
def self_study_is_said():
    r = ask(); AB.set_self_study(r["id"], K2, TIM, team=True, pub=PUB)
    assert W() == [dict(date=TUE13, d=DAYS.index(TUE), p=2, n=2, start="09:00", end="10:00", rows=[at(PUB, TUE, 2, EVE)], kind="self",
                        absent=EVE, relief="", lesson="1C Science", room="R1", combined="")]

@t
def self_study_after_a_split_is_one_row_of_the_whole_lesson():
    r = ask(); CV.split(r["id"], K2, 3, TIM); AB.set_self_study(r["id"], K2, TIM, team=True, pub=PUB)
    assert [(v["kind"], v["p"], v["n"], v["start"], v["end"]) for v in W()] == [("self", 2, 2, "09:00", "10:00")]

@t
def combined_names_the_room():
    # Sam's 2A is in the second of the lesson's two periods, so that part is the one combined; in a room of its own, to tell it from the class's
    sams = PUB["model"]["lessons"][at(PUB, TUE, 3, SAM)]; sams["room"] = "Lab 1"
    try:
        r = ask(); CV.split(r["id"], K2, 3, TIM); k = K2 + "#1"
        CV.change(r["id"], k, SAM, TIM, PUB, RS.load(PUB), combine=True); CV.send_out(r["id"], k, SAM, TIM, PUB, RS.load(PUB))
        x, c = CV.find(AB.load(r["id"]), k)
        got = W(); assert len(got) == 1, got
        assert got[0]["combined"] == CV.with_whom(c) == "2A Science, Lab 1" and got[0]["room"] == CV.room(x, c) == "Lab 1", got
        assert got[0]["relief"] == SAM and got[0]["lesson"] == "1C Science", got
    finally: sams["room"] = "R1"

@t
def a_lesson_that_moved_marks_nothing():
    r = ask(); send(r, K2); was = W()[0]; assert was["rows"]
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, TUE, 2, EVE)]["p"] = 9
    assert W(shown=shown) == [dict(was, rows=[])]
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, TUE, 2, EVE)]["teachers"] = [SAM]
    assert W(shown=shown) == [dict(was, rows=[])], "the same lesson, no longer theirs"

@t
def the_other_weeks_lesson_is_not_marked():
    """its key would match once its length did, since the key takes the date's own day name: only its day keeps it out"""
    r = ask(); send(r, K2)
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, ODD_TUE, 2, EVE)]["n"] = 2
    assert [v["rows"] for v in W(shown=shown)] == [[at(PUB, TUE, 2, EVE)]]

@t
def in_order_of_date_period_and_name():
    r = ask(dates=(MON12, TUE13)); CV.split(r["id"], K2, 3, TIM); send(r, K2 + "#0"); send(r, K2 + "#1"); send(r, key(EVE, 8, MON12))
    s = ask(teacher=SAM); send(s, key(SAM, 3), TIM)
    assert [(v["date"], v["p"], v["absent"]) for v in W()] == [(MON12, 8, EVE), (TUE13, 2, EVE), (TUE13, 3, EVE), (TUE13, 3, SAM)]
    a = ask(teacher=ANN); AB.set_self_study(a["id"], key(ANN, 4), TIM, team=True, pub=PUB)
    b = ask(teacher=CAY); AB.set_self_study(b["id"], key(CAY, 7), TIM, team=True, pub=PUB)
    assert [(v["p"], v["absent"]) for v in W(TUE13, TUE13)] == [(2, EVE), (3, EVE), (3, SAM), (4, ANN), (7, CAY)]

@t
def a_file_that_cannot_be_read_raises_and_is_named_by_its_id():
    r = ask(); send(r, K2); was = W(); assert len(was) == 1
    bad = os.path.join(AB.DIR, "bad77.json")
    for text in ("{", "[]", '{"id": "other", "teacher": "Eve Teacher"}'):
        with open(bad, "w") as f: f.write(text)
        try: W()
        except ValueError as e: assert str(e) == "absence bad77", str(e)
        else: raise AssertionError("passed over: " + text)
    os.remove(bad); assert W() == was

@t
def an_unreadable_lesson_raises():
    r = ask(); send(r, K2); assert len(W()) == 1
    AB._save(dict(AB.load(r["id"]), lessons=[None]))
    try: W()
    except Exception: return
    raise AssertionError("passed over")

print(f"{COUNT} reliefs on the page tests passed")
