"""Plain-assert tests for the special timetable record, its rules and its folder: .venv/bin/python tests/test_specials.py"""
import copy, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
import store  # noqa: E402
import timetables  # noqa: E402
from datetime import date  # noqa: E402
from exams import days as D, fake as F  # noqa: E402
from specials import files as SF, rules as R  # noqa: E402
import specials_fixture as X  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL, MAKER, APPROVER, OTHER, NOW  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def raises(text, f):
    try: f()
    except ValueError as e:
        assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise: " + text)

PUB = school()
M = PUB["model"]
D5, D6, D7, D8, D9 = "2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"
TEACHER, ROOM = F.TEACHERS[0][0], "3-01"
def lesson(date_, p, n=1, classes=("3A",), **k):
    return dict(date=date_, p=p, n=n, name=k.pop("name", "Welcome assembly"), classes=list(classes), teachers=k.pop("teachers", []),
                room=k.pop("room", ""), **k)


@t
def new_sec3_whole_days_empty():
    s = sp(PUB)
    assert s["classes"] == ["3A", "3B"] and s["status"] == "draft" and s["kind"] == "special" and len(s["id"]) == 12
    assert s["days"] == {d: [0, 25] for d in (D5, D6, D7, D8, D9)}, s["days"]
    assert s["changed"][D5]["3A"] == [p for p in range(26) if p != 11]
    assert s["lessons"] == [] and s["created_by"] == MAKER and s["in_charge"] == MAKER and s["approved"] is None


@t
def new_start_main_keeps_everything():
    assert sp(PUB, start="main")["changed"] == {}


@t
def new_refuses():
    raises(R.NO_CLASSES, lambda: sp(PUB, who={}))
    raises(R.NO_SCHOOL_DAY, lambda: sp(PUB, first="2026-10-10", last="2026-10-11"))
    raises(R.BAD_PERIODS, lambda: sp(PUB, periods=[3, 99]))
    raises(R.BAD_PERIODS, lambda: sp(PUB, periods=[5, 3]))
    raises(timetables.NO_NAME, lambda: sp(PUB, name=""))
    s = sp(PUB, periods=[2, 4], who={"whole": True})
    assert s["classes"] == ["3A", "3B", "4A"] and s["days"][D5] == [2, 4] and s["changed"][D5]["4A"] == [2, 3, 4]
    assert sp(PUB, who={"classes": ["3B", "9Z"]})["classes"] == ["3B"]
    assert sp(PUB, first="2026-10-09", last="2026-10-13")["days"].keys() == {D9, "2026-10-13"}, "12 Oct is a holiday: 13 Oct is Tue"


@t
def set_day_and_space():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D6, 2))
    R.put_lesson(s, M, CAL, lesson(D6, 8, classes=("3B",)))
    assert R.set_day(s, M, CAL, D6, [0, 5], ) == 1
    assert [x["p"] for x in s["lessons"]] == [2] and s["days"][D6] == [0, 5]
    assert R.set_day(s, M, CAL, D7, None) == 0 and D7 not in s["days"] and D7 not in s["changed"]
    R.put_lesson(s, M, CAL, lesson(D8, 4, classes=("3B",)))
    assert R.set_space(s, M, CAL, who={"classes": ["3A"]}) == 1
    assert s["classes"] == ["3A"] and [x["classes"] for x in s["lessons"]] == [["3A"]]
    assert all(list(v) == ["3A"] for v in s["changed"].values()), s["changed"]
    assert s["days"][D6] == [0, 5] and D7 not in s["days"], "the hand edits to the days stay"
    R.set_space(s, M, CAL, name="Other name", last=D8)
    assert s["name"] == "Other name" and D9 not in s["days"] and D8 in s["days"]
    raises(R.NO_CLASSES, lambda: R.set_space(s, M, CAL, who={}))
    e = sp(PUB)                                                         # an empty start: a new date arrives with its cells changed
    R.set_day(e, M, CAL, D6, [0, 2]); R.set_day(e, M, CAL, D6, [0, 5])
    assert e["changed"][D6]["3A"] == [0, 1, 2, 3, 4, 5]


@t
def put_lesson_marks_cells():
    s = sp(PUB, start="main")
    i = R.put_lesson(s, M, CAL, lesson(D5, 2, 2))
    assert i == 1 and s["lessons"][0]["id"] == 1 and s["lessons"][0]["group"] == "Entire Class"
    assert s["lessons"][0]["teachers"] == [] and s["lessons"][0]["room"] == ""
    assert s["changed"] == {D5: {"3A": [2, 3]}}, s["changed"]
    assert R.refusals(s, M, CAL, []) == []
    assert R.put_lesson(s, M, CAL, lesson(D5, 3)) == 2
    assert R.refusals(s, M, CAL, []) == ["3A has two special lessons at once (Mon 5 Oct, period 4)."]
    R.put_lesson(s, M, CAL, dict(lesson(D5, 6, name="Moved"), id=2))      # replaces
    assert [(x["id"], x["p"]) for x in s["lessons"]] == [(1, 2), (2, 6)] and R.refusals(s, M, CAL, []) == []
    assert R.put_lesson(s, M, CAL, lesson(D5, 8)) == 3
    R.drop_lesson(s, 3)
    assert [x["id"] for x in s["lessons"]] == [1, 2] and 8 in s["changed"][D5]["3A"], "its cells stay changed"
    raises(R.OUTSIDE.format(cls="4A", date="Mon 5 Oct", p=1), lambda: R.put_lesson(s, M, CAL, lesson(D5, 0, classes=("4A",))))
    raises(R.OUTSIDE.format(cls="3A", date="Mon 12 Oct", p=1), lambda: R.put_lesson(s, M, CAL, lesson("2026-10-12", 0)))
    raises(R.BAD_PERIODS, lambda: R.put_lesson(s, M, CAL, lesson(D5, 25, 2)))   # I3: past the day's last period, refused first


@t
def lesson_on_break_refused():
    s = sp(PUB, start="main")
    raises("3A has no lesson time in period 12 on Mon 5 Oct.", lambda: R.put_lesson(s, M, CAL, lesson(D5, 11)))
    raises("3A has no lesson time in period 12 on Mon 5 Oct.", lambda: R.put_lesson(s, M, CAL, lesson(D5, 10, 2)))
    assert s["lessons"] == [] and s["changed"] == {}
    assert R.lesson_slots(M, "3A", 0) == set(range(26)) - {11}
    m2 = copy.deepcopy(M); m2["cgrid"] = {"3A": ["L" * 3 + "R" + "L" * 22] * 10}
    assert 3 not in R.lesson_slots(m2, "3A", 0) and 3 in R.lesson_slots(m2, "3B", 0)
    m3 = copy.deepcopy(M); m3["grid"] = {}
    assert R.lesson_slots(m3, "3A", 0) == set(range(26))


@t
def refusals_check_lessons_against_the_current_model():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2, 2)); R.put_lesson(s, M, CAL, lesson(D6, 4, classes=("3A", "3B")))
    m2 = copy.deepcopy(M); m2["cgrid"] = {"3A": ["L" * 3 + "R" + "L" * 22] * 10}
    assert R.refusals(s, m2, CAL, []) == [], "a special lesson may be on a recess (31 December 2026)"
    m2["cgrid"] = {}; m2["grid"] = {lv: ["L" * 3 + "F" + "L" * 22] * 10 for lv in m2["levels"]}
    assert R.refusals(s, m2, CAL, [])[0] == R.NOT_LESSON.format(cls="3A", p=4, date="Mon 5 Oct")
    m3 = copy.deepcopy(M); m3["classes"] = [c for c in m3["classes"] if c["name"] != "3B"]; m3["class_ix"].pop("3B")
    assert R.refusals(s, m3, CAL, []) == [R.OUTSIDE.format(cls="3B", p=5, date="Tue 6 Oct")]


@t
def ids_never_reused():
    s = sp(PUB, start="main")
    assert s["next_id"] == 1 and "next_id" not in R.public(s)
    fp0 = R.fp(s)
    assert R.put_lesson(s, M, CAL, lesson(D5, 0)) == 1 and R.put_lesson(s, M, CAL, lesson(D5, 2)) == 2
    R.drop_lesson(s, 2)
    assert R.put_lesson(s, M, CAL, lesson(D5, 4)) == 3 and s["next_id"] == 4
    R.copy_day(s, M, CAL, D5, [D6])
    assert sorted(x["id"] for x in s["lessons"]) == [1, 3, 4, 5] and s["next_id"] == 6
    old = sp(PUB, start="main"); del old["next_id"]
    old["lessons"] = [dict(id=7, date=D5, p=0, n=1, name="x", classes=["3A"], teachers=[], room="", group="Entire Class")]
    old["approved"] = dict(R.public(old), lessons=[dict(old["lessons"][0], id=9)])
    assert R.put_lesson(old, M, CAL, lesson(D5, 3)) == 10 and old["next_id"] == 11
    assert fp0 != R.fp(s)


@t
def combined_venue_clash():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2, classes=("3A",), room="LT1&2"))
    R.put_lesson(s, M, CAL, lesson(D5, 2, classes=("3B",), room="LT1"))
    assert R.refusals(s, M, CAL, []) == [R.ROOM_TWICE.format(room="LT1", date="Mon 5 Oct", p=3)]
    t2 = sp(PUB, start="main")
    R.put_lesson(t2, M, CAL, lesson(D5, 2, classes=("3A",), room="LT1&2"))
    R.put_lesson(t2, M, CAL, lesson(D5, 2, classes=("3B",), room="LT3"))
    assert R.refusals(t2, M, CAL, []) == []
    both = sp(PUB, start="main", name="Other")
    R.put_lesson(both, M, CAL, lesson(D5, 2, classes=("3B",), room="LT2"))
    got = R.refusals(both, M, CAL, [dict(R.as_laid(s), id="z")]); assert R.ROOM_TWICE.format(room="LT2", date="Mon 5 Oct", p=3) in got and not any("LT1 has" in x for x in got), got


@t
def lesson_with_a_class_outside():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 0))
    before = copy.deepcopy(s)
    raises(R.OUTSIDE.format(cls="4A", date="Mon 5 Oct", p=3), lambda: R.put_lesson(s, M, CAL, lesson(D5, 2, 2, classes=("3A", "4A"))))
    raises(R.OUTSIDE.format(cls="9Z", date="Mon 5 Oct", p=3), lambda: R.put_lesson(s, M, CAL, lesson(D5, 2, classes=("9Z", "3B", "4A"))))
    assert s == before, "nothing written"
    R.put_lesson(s, M, CAL, lesson(D5, 4, classes=("3B", "3A")))
    assert s["lessons"][-1]["classes"] == ["3A", "3B"], "stored in the model's order"


@t
def move_frees_cells():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 4, 2), frees=dict(date=D5, classes=["3A"], p=0, n=2))
    assert s["changed"] == {D5: {"3A": [0, 1, 4, 5]}}, s["changed"]
    assert not any(x["p"] in (0, 1) for x in s["lessons"])


@t
def teacher_and_room_twice():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2, classes=("3A",), teachers=[TEACHER], room=ROOM))
    R.put_lesson(s, M, CAL, lesson(D5, 2, classes=("3B",), teachers=[TEACHER], room=ROOM))
    r = R.refusals(s, M, CAL, [])
    assert r == [R.TEACHER_TWICE.format(teacher=TEACHER, date="Mon 5 Oct", p=3), R.ROOM_TWICE.format(room=ROOM, date="Mon 5 Oct", p=3)], r
    assert r[0] == "%s is in two special lessons at once (Mon 5 Oct, period 3)." % TEACHER


@t
def overlap_with_another():
    other = approve_now(sp(PUB, who={"classes": ["3A"]}))["approved"]
    assert other["name"] == "Orientation week"
    s = sp(PUB, name="Sports day", who={"classes": ["3A", "3B"]}, first=D5, last=D5, start="main")
    s["changed"] = {D5: {"3B": [4]}}
    assert R.refusals(s, M, CAL, [other]) == [], "3B is not in the other"
    s["changed"] = {D5: {"3A": [4]}}
    assert R.refusals(s, M, CAL, [other]) == ["3A is already in Orientation week then (Mon 5 Oct, period 5)."]
    assert R.refusals(s, M, CAL, [dict(other, id=s["id"])]) == [], "its own approved copy is not another"
    s["changed"] = {}
    a = dict(other, lessons=[dict(id=1, date=D5, p=4, n=1, name="x", classes=["3A"], teachers=[TEACHER], room=ROOM, group="Entire Class")])
    R.put_lesson(s, M, CAL, lesson(D5, 3, 2, classes=("3B",), teachers=[TEACHER], room=ROOM))
    r = R.refusals(s, M, CAL, [a])
    assert r == [R.TEACHER_TWICE.format(teacher=TEACHER, date="Mon 5 Oct", p=5), R.ROOM_TWICE.format(room=ROOM, date="Mon 5 Oct", p=5)], r


@t
def copy_day():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 0, 2, name="Talk", teachers=[TEACHER]))
    R.put_lesson(s, M, CAL, lesson(D5, 5, 1, classes=("3A", "3B"), name="Games"))
    R.put_lesson(s, M, CAL, lesson(D6, 9, name="Old"))
    R.copy_day(s, M, CAL, D5, [D6, D7])
    for d in (D6, D7):
        mine = [x for x in s["lessons"] if x["date"] == d]
        assert [(x["name"], x["p"], x["n"]) for x in mine] == [("Talk", 0, 2), ("Games", 5, 1)], mine
        assert s["changed"][d] == s["changed"][D5]
    assert len({x["id"] for x in s["lessons"]}) == len(s["lessons"]) == 6 and "Old" not in [x["name"] for x in s["lessons"]]
    assert s["changed"][D6] == {"3A": [0, 1, 5], "3B": [5]}, s["changed"]


@t
def cell_with_lesson_cannot_be_kept():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2, name="Assembly"))
    raises("Assembly is there: delete it first.", lambda: R.set_cells(s, M, CAL, D5, "3A", [2], True))
    R.set_cells(s, M, CAL, D5, "3A", [7], False)
    assert s["changed"][D5]["3A"] == [2, 7]
    R.set_cells(s, M, CAL, D5, "3A", [7], True)
    assert s["changed"][D5]["3A"] == [2]
    raises(R.NOT_LESSON.format(cls="3A", p=12, date="Mon 5 Oct"), lambda: R.set_cells(s, M, CAL, D5, "3A", [11], False))
    raises(R.OUTSIDE.format(cls="4A", p=1, date="Mon 5 Oct"), lambda: R.set_cells(s, M, CAL, D5, "4A", [0], False))


@t
def states():
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2))
    R.send(s, MAKER, NOW, [])
    assert s["status"] == "waiting" and R.label(s, date(2026, 10, 1)) == R.LABELS["waiting"] == "Waiting for the Events committee"
    R.approve(s, APPROVER, NOW, [])
    assert s["status"] == "approved" and s["approved"] == R.public(s) and s["approved_by"] == APPROVER
    assert R.label(s, date(2026, 10, 1)) == "Approved · laid on top"
    first = copy.deepcopy(s["approved"])
    R.put_lesson(s, M, CAL, lesson(D5, 6))
    R.send(s, MAKER, NOW, [])
    assert s["status"] == "changes" and s["approved"] == first and R.label(s, "2026-10-01") == "Approved · changes waiting"
    raises(R.NEEDS_NOTE, lambda: R.send_back(s, "  ", APPROVER, NOW))
    R.send_back(s, "Too early", APPROVER, NOW)
    assert s["status"] == "approved" and s["note"] == "Too early" and s["approved"] == first
    R.send(s, MAKER, NOW, []); R.approve(s, APPROVER, NOW, [])
    assert s["approved"] == R.public(s) != first and len(s["approved"]["lessons"]) == 2 and s["note"] == ""
    assert R.label(s, date(2026, 10, 9)) == "Approved · laid on top" and R.label(s, date(2026, 10, 10)) == "Ended"
    R.set_in_charge(s, "Mr Test Other", APPROVER, NOW)
    assert s["status"] == "approved" and s["in_charge"] == "Mr Test Other"
    R.withdraw(s, APPROVER, NOW)
    assert s["approved"] is None and s["status"] == "withdrawn" and R.label(s, date(2026, 10, 1)) == "Withdrawn"
    raises(R.NOT_LAID, lambda: R.withdraw(s, APPROVER, NOW))
    d = sp(PUB); R.send(d, MAKER, NOW, [])
    R.send_back(d, "Add the times", APPROVER, NOW)
    assert d["status"] == "draft" and R.label(d, date(2026, 10, 1)) == "Sent back"
    raises(R.NOTHING_WAITING, lambda: R.approve(d, APPROVER, NOW, []))
    assert [e["what"] for e in s["log"]] == ["sent", "approved", "changes sent", "changes sent back", "changes sent", "changes approved",
                                             "handed over", "withdrawn"], [e["what"] for e in s["log"]]
    assert all(e["at"] == NOW for e in s["log"]) and s["log"][0]["by"] == MAKER


@t
def approve_refused():
    s = sp(PUB, start="main")
    R.send(s, MAKER, NOW, [])
    R.put_lesson(s, M, CAL, lesson(D5, 2))
    raises(R.CHANGED_SINCE_SENT, lambda: R.approve(s, APPROVER, NOW, []))
    assert s["status"] == "waiting" and s["approved"] is None
    sentence = R.OVERLAP.format(cls="3A", other="Orientation week", date="Mon 5 Oct", p=5)
    raises(sentence, lambda: R.approve(s, APPROVER, NOW, [sentence]))
    raises(sentence, lambda: R.send(s, MAKER, NOW, [sentence, "x"]))
    R.send(s, MAKER, NOW, []); R.approve(s, APPROVER, NOW, [])
    assert s["status"] == "approved"


@t
def hand_over_then_approve():
    s = sp(PUB, start="main")
    R.send(s, MAKER, NOW, [])
    R.set_in_charge(s, OTHER, APPROVER, NOW)
    R.approve(s, APPROVER, NOW, [])
    assert s["status"] == "approved" and R.as_approved(s)["in_charge"] == OTHER
    ap = R.as_approved(s)
    assert ap["id"] == s["id"] and ap["kind"] == "special" and ap["approved_at"] == NOW and ap["name"] == "Orientation week"
    assert R.last_date(ap) == D9 and "in_charge" not in R.public(s) and "in_charge" not in s["approved"]
    lay = R.as_laid(s)
    assert lay["approved_at"] == "" and lay["in_charge"] == OTHER and lay["kind"] == "special" and lay["id"] == s["id"]
    assert {k: v for k, v in lay.items() if k not in ("id", "kind", "approved_at", "in_charge")} == R.public(s)
    assert R.as_approved(sp(PUB)) is None
    assert R.fp(s) == R.fp(copy.deepcopy(s)) and len(R.fp(s)) == 16
    p = R.public(s); p["changed"]["x"] = 1; assert "x" not in s["changed"], "public is a deep copy"


@t
def files_round_trip():
    s = sp(PUB)
    assert SF.stamp() == () and SF.all_saved() == [] and SF.load(s["id"]) is None
    a = SF.save(s, MAKER)
    assert a["rev"] == 1 and a["saved_by"] == MAKER and a["saved_at"]
    b = SF.load(s["id"])
    assert b == a and {k: v for k, v in b.items() if k not in ("saved_at", "saved_by", "rev")} == {k: v for k, v in s.items() if k not in ("saved_at", "saved_by", "rev")}
    s1 = SF.stamp()
    assert s1 and s1[0][0] == s["id"] + ".json"
    c = SF.save(dict(b, name="Changed"), OTHER)
    assert c["rev"] == 2 and SF.load(s["id"])["name"] == "Changed" and SF.stamp() != s1
    approve_now(b); SF.save(b, MAKER)
    assert [x["id"] for x in SF.approved_copies()] == [b["id"]] and SF.approved_copies()[0]["kind"] == "special"
    other = sp(PUB, who={"classes": ["4A"]}); SF.save(other, MAKER)
    assert len(SF.all_saved()) == 2 and len(SF.approved_copies()) == 1
    with open(os.path.join(SF.DIR, "badbad.json"), "w") as f: f.write("{not json")
    assert sorted(x["id"] for x in SF.all_saved()) == sorted([s["id"], other["id"]])
    with SF.editing(): pass
    s2 = SF.stamp()
    SF.delete(other["id"]); SF.delete(other["id"])
    assert SF.stamp() != s2 and SF.load(other["id"]) is None
    assert SF.load("../x") is None
    assert SF.DIR == os.path.join(store.DATA, "specials")
    import specials.rules as rr
    assert "open(" not in open(rr.__file__).read() and "import os" not in open(rr.__file__).read()


@t
def send_with_nothing_changed_since_approval_is_refused():
    """M8: an approved one (nothing waiting) whose public part is what was approved has nothing to send; one change and it can be
    sent; one with changes waiting is sent again even when they were undone (only a new send clears its stale sent_fp, else
    Approve answers CHANGED_SINCE_SENT and Send would answer NOTHING_CHANGED: a dead end); a draft, withdrawn or waiting one as before"""
    s = sp(PUB, start="main")
    R.put_lesson(s, M, CAL, lesson(D5, 2))
    approve_now(s)
    before = copy.deepcopy(s)
    raises(R.NOTHING_CHANGED, lambda: R.send(s, MAKER, NOW, []))
    assert s == before, "nothing was written"
    R.set_in_charge(s, "Mr Test Other", APPROVER, NOW)                      # not in what is approved
    raises(R.NOTHING_CHANGED, lambda: R.send(s, MAKER, NOW, []))
    R.put_lesson(s, M, CAL, lesson(D5, 6))
    R.send(s, MAKER, NOW, [])
    assert s["status"] == "changes"
    R.drop_lesson(s, 2); s["changed"] = copy.deepcopy(s["approved"]["changed"])   # the change undone after it was sent: what is laid again
    assert R.fp(s) == R.fp(s["approved"]) != s["sent_fp"]
    raises(R.CHANGED_SINCE_SENT, lambda: R.approve(copy.deepcopy(s), APPROVER, NOW, []))
    R.send(s, MAKER, NOW, [])
    assert s["status"] == "changes" and s["sent_fp"] == R.fp(s), "sent again: no dead end"
    R.approve(s, APPROVER, NOW, [])
    assert s["status"] == "approved" and s["approved"] == R.public(s)
    raises(R.NOTHING_CHANGED, lambda: R.send(s, MAKER, NOW, []))
    assert R.NOTHING_CHANGED == "Nothing has changed since it was approved."
    w = sp(PUB); R.send(w, MAKER, NOW, []); R.send(w, MAKER, NOW, [])
    assert w["status"] == "waiting", "a waiting one is sent again as before"
    R.approve(w, APPROVER, NOW, []); R.withdraw(w, APPROVER, NOW); R.send(w, MAKER, NOW, [])
    assert w["status"] == "waiting", "a withdrawn one, the same as it was approved, is sent again"


def wrong(f):
    """a request no page sends: a TypeError, which the route answers with its SPECIAL_WRONG sentence"""
    try: f()
    except TypeError: return
    raise AssertionError("did not raise TypeError")


@t
def put_lesson_checks_what_it_is_given_first():
    """I3: p and n plain ints with 0 <= p, 1 <= n and p + n <= NP (BAD_PERIODS), the same for frees; group, name, teachers and room
    strings of a bounded length, teachers a list of a bounded length (TypeError: SPECIAL_WRONG); nothing is saved, and a huge n
    or a long list of classes builds nothing before it is refused"""
    s = sp(PUB, start="main")
    NP = M["NP"]
    for p, n in ((-1, 1), (0, 0), (0, -3), (NP - 1, 2), (0, NP + 1), ("2", 1), (2, "1"), (True, 1), (2, True), (2.0, 1), (None, 1), (0, 10 ** 12)):
        raises(R.BAD_PERIODS, lambda: R.put_lesson(s, M, CAL, dict(lesson(D5, 0), p=p, n=n)))
    for fp, fn in ((-1, 1), (0, 0), (0, -3), (NP - 1, 2), ("0", 1), (0, False), (0, 10 ** 12)):
        raises(R.BAD_PERIODS, lambda: R.put_lesson(s, M, CAL, lesson(D5, 4), frees=dict(date=D5, classes=["3A"], p=fp, n=fn)))
    raises(R.OUTSIDE.format(cls="9Z", date="Mon 5 Oct", p=1), lambda: R.put_lesson(s, M, CAL, lesson(D5, 4), frees=dict(date=D5, classes=["9Z"] * 10 ** 6 + ["3A"], p=0, n=1)))
    for k, v in (("group", {"x": 1}), ("group", 5), ("group", "G" * 121), ("name", 5), ("name", "N" * 121), ("teachers", "Mr A"), ("teachers", [5]),
                 ("teachers", ["T" * 121]), ("teachers", ["Mr %d" % i for i in range(R.TEACHERS_MAX + 1)]), ("room", 5), ("room", ["Hall"]), ("room", "R" * 121),
                 ("classes", "3A"), ("classes", [["3A"]]), ("date", 5), ("date", ["2026-10-05"])):
        wrong(lambda: R.put_lesson(s, M, CAL, dict(lesson(D5, 0), **{k: v})))
    for frees in ("x", dict(date=5, classes=["3A"], p=0, n=1), dict(date=D5, classes="3A", p=0, n=1), dict(date=D5, classes=[5], p=0, n=1)):
        wrong(lambda: R.put_lesson(s, M, CAL, lesson(D5, 4), frees=frees))
    wrong(lambda: R.put_lesson(s, M, CAL, "not a lesson"))
    raises(R.NO_LESSON, lambda: R.put_lesson(s, M, CAL, dict(lesson(D5, 0), id=True)))
    assert s["lessons"] == [] and s["changed"] == {}, "nothing was saved"
    i = R.put_lesson(s, M, CAL, dict(lesson(D5, 0, name="N" * 120, teachers=["Mr %d" % i for i in range(R.TEACHERS_MAX)], room="R" * 120), group="G" * 120, n=2))
    x = s["lessons"][0]
    assert i == 1 and len(x["name"]) == 120 and len(x["teachers"]) == R.TEACHERS_MAX and x["group"] == "G" * 120, "at the caps: kept"
    assert R.put_lesson(s, M, CAL, dict(lesson(D5, 25, 1), classes=["3A"])) == 2, "the last period, p + n == NP"


print(f"{COUNT} special timetable tests passed")
