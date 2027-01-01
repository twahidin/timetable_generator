"""Plain-assert tests for the one-day room changes (dayrooms.py): .venv/bin/python tests/test_dayrooms.py"""
import json, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", HUB_API_KEY="k" * 32,
                  **{k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")})
sys.path.insert(0, ROOT)
import app as A, dayrooms as DR, history, hubrooms as HR, store  # noqa: E402
from datetime import date, timedelta  # noqa: E402
from accounts import people as P  # noqa: E402
from exams import fake as F, schedules as SC, approval as AP  # noqa: E402
from relief import absences as AB, cover as CV, lessons as RL  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    if os.path.exists(DR.PATH): os.remove(DR.PATH)
    A.limiter.fails.clear()
    f(); COUNT += 1
    return f

CAL = dict(terms=[dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd", open=True)], holidays=[])
MON = date(2027, 1, 4)
ISO, NEXT = MON.isoformat(), (MON + timedelta(days=14)).isoformat()      # two Odd Mondays
AISHA, CHLOE, GRACE = "Ms Aisha Rahman", "Ms Chloe Tan", "Ms Grace Yeo"
ID, ID2 = "a" * 24, "b" * 24
MAIN = F.sample_pub()      # 08:00 on Odd Mon: 3A English in 3-01, 3B Mathematics in 3-02, 4A Mathematics in 4-01 from 08:00
MAIN["model"]["setup"]["school"] = dict(start_time="07:40", period_minutes=20, periods_per_day=26)

def pub(): return store.Timetables(MAIN, [], CAL, rooms=DR.active())
def taken(iso=ISO, p=None): return HR.holds(p or pub(), CAL, [], date.fromisoformat(iso), date.fromisoformat(iso))["taken"]
def own(room, start="07:40", iso=ISO): return next(r for r in taken(iso) if r["room"] == room and r["start"] == start and not r["wet"])
def room_of(i, iso=ISO): return pub().on(iso)["model"]["lessons"][i]["room"]

def move(*moves, id=ID, iso=ISO, today=MON, copies=()):
    return DR.change(pub(), CAL, list(copies), id=id, date=iso, moves=[(own(a)["lessons"], b) if isinstance(a, str) else (a, b) for a, b in moves],
                     by="Cher Lee", reason="Aircon down", today=today, now="now")
def undo(id=ID, today=MON, copies=()): return DR.undo(pub(), CAL, list(copies), id=id, by="Cher Lee", today=today, now="now")
def refused(f, *words):
    try: f()
    except DR.Refused as e:
        assert all(w in str(e) for w in words), str(e); return
    raise AssertionError("not refused")

@t
def a_lesson_is_in_its_new_room_that_day_alone():
    before = json.dumps(MAIN["model"]["lessons"])
    move(("3-01", "LT2"))
    assert room_of(0) == "LT2" and room_of(0, NEXT) == "3-01", "the same lesson two weeks on is where it always is"
    got = own("LT2")
    assert (got["was"], got["change"]) == ("3-01", ID) and "lessons" not in got
    assert {r["room"] for r in taken() if r.get("classes") == ["3A"] and r["start"] == "07:40"} == {"LT2", "LT1&2"}, "the combined venue it is in is held too"
    assert not any(r.get("was") for r in taken() if r["room"] == "LT1&2")
    assert json.dumps(MAIN["model"]["lessons"]) == before, "the main timetable is never written to"
    assert RL.on_date(pub(), CAL, AISHA, MON)[0]["room"] == "LT2"

@t
def two_lessons_swap_in_one_change_and_go_back_in_one():
    move(("3-01", "3-02"), ("3-02", "3-01"))
    assert (room_of(0), room_of(1)) == ("3-02", "3-01") and len(DR.active()) == 1
    undo()
    assert (room_of(0), room_of(1)) == ("3-01", "3-02") and DR.active() == []
    assert DR.every()[0]["undone"]["by"] == "Cher Lee", "what was put back is still on record"

@t
def a_room_that_is_taken_is_refused_and_nothing_is_written():
    refused(lambda: move(("3-01", "3-02")), "3-02 is taken then", "3B Mathematics", "07:40 to 08:20")
    refused(lambda: move(("3-01", "4-01")), "4A Mathematics")
    refused(lambda: move(("3-01", "Ms Yeo's office")), "not one of the timetable's rooms")
    assert not os.path.exists(DR.PATH)

@t
def a_part_of_a_room_that_is_taken_is_taken():
    move(("3-01", "LT1&2"))
    refused(lambda: move(("3-02", "LT2"), id=ID2), "LT2 is taken then")

@t
def an_exam_in_the_room_refuses_it():
    e = SC.new("exam", "Mock", ["Sec 4"], ISO, ISO, GRACE, pub=MAIN)
    e["made"] = dict(seats=[], unseated=[], published_at=None, duties=[dict(date=ISO, start=460, end=550, room="LT2", names=[AISHA])])
    e["days"] = {ISO: dict(levels=["Sec 4"], whole=True)}
    e.update(status="approved", approved=AP.public(e)); copy = AP.as_schedule(e)
    refused(lambda: move(("3-01", "LT2"), copies=[copy]), "LT2 is taken then (an exam")

@t
def a_moved_lesson_is_put_back_before_it_moves_again():
    old = own("3-01")["lessons"]
    move(("3-01", "LT2"))
    refused(lambda: move((old, "3-11"), id=ID2), "has changed")
    refused(lambda: move((own("LT2").get("lessons") or [DR.handle(DR.key_of(pub().on(ISO)["model"]["lessons"][0], ISO, "Odd Mon"), "LT2")], "3-11"), id=ID2), "Put it back first")

@t
def putting_back_waits_until_the_old_room_is_free():
    move(("3-01", "LT2"))
    move(("3-02", "3-01"), id=ID2)
    refused(undo, "3-01 is taken then", "3B Mathematics")
    undo(ID2); undo()
    assert (room_of(0), room_of(1)) == ("3-01", "3-02")

@t
def a_lesson_that_shared_its_room_goes_back_to_it():
    L = MAIN["model"]["lessons"]
    was, L[1] = L[1], dict(L[1], room="3-01")       # 3A and 3B both in 3-01
    try:
        h = next(r["lessons"] for r in taken() if r["room"] == "3-01" and r.get("classes") == ["3A"] and r["start"] == "07:40")
        move((h, "LT2"))
        undo()
        assert room_of(0) == room_of(1) == "3-01"
    finally: L[1] = was

@t
def a_change_nobody_heard_back_from_is_stopped():
    h = own("3-01")["lessons"]
    stop = lambda id: DR.stop(pub(), CAL, [], id=id, by="Cher Lee", today=MON, now="now")
    assert stop(ID) is None and stop(ID) is None and len(DR.every()) == 1
    refused(lambda: move((h, "LT2")), "no such room change")        # the call that was still on its way
    move((h, "LT2"), id=ID2)
    assert stop(ID2)["undone"] and room_of(0) == "3-01" == CV.own_room(dict(key="x", room="3-01"))

@t
def the_hub_is_told_what_a_combined_venue_is_made_of():
    assert HR.holds(pub(), CAL, [], MON, MON)["parts"] == {"LT1&2": ["LT1", "LT2"]}

@t
def the_same_call_twice_changes_nothing_twice():
    h = own("3-01")["lessons"]
    assert move((h, "LT2")) == move((h, "LT2")) and len(DR.every()) == 1
    assert undo() == undo()
    refused(lambda: move((h, "LT2")), "no such room change")
    refused(lambda: undo("c" * 24), "no such room change")

@t
def a_day_passed_or_not_a_school_day_is_refused():
    h = own("3-01")["lessons"]
    refused(lambda: move((h, "LT2"), today=MON + timedelta(days=1)), "passed")
    refused(lambda: move((h, "LT2"), iso="2027-01-09"), "cannot be changed")
    move((h, "LT2"))
    refused(lambda: undo(today=MON + timedelta(days=1)), "passed")

@t
def a_change_whose_lesson_is_gone_is_skipped_and_can_be_put_back():
    move(("3-01", "LT2"))
    L = MAIN["model"]["lessons"]
    was, L[0] = L[0], dict(L[0], room="3-11")       # published again with the lesson in another room
    try:
        assert room_of(0) == "3-11" and not pub().unlaid(ISO)
        assert HR.holds(pub(), CAL, [], MON, MON)["unsure"] == []
        undo()
    finally: L[0] = was

@t
def a_file_that_cannot_be_read_is_never_written_over():
    with open(DR.PATH, "w") as f: f.write("{nope")
    assert DR.every() == [] and room_of(0) == "3-01"
    refused(lambda: move(("3-01", "LT2")), "could not be read")
    assert open(DR.PATH).read() == "{nope"

@t
def the_hub_s_stamp_and_an_open_page_see_a_change():
    a, plain = HR.stamp(pub(), CAL, []), pub().on(ISO)["meta"].get("published_at")
    move(("3-01", "LT2"))
    b, laid = HR.stamp(pub(), CAL, []), pub().on(ISO)
    assert a != b and laid["meta"]["published_at"] != plain and pub()["meta"].get("published_at") == plain, "the main timetable keeps its own stamp: exams read it"
    undo()
    assert HR.stamp(pub(), CAL, []) == a

@t
def the_page_says_which_rooms_changed_and_a_student_only_their_own():
    move(("3-01", "LT2"))
    meta = pub().on(ISO)["meta"]
    assert DR.line(meta) == "Room changes: Mon 4 Jan, 3A English is in LT2, not 3-01." == DR.line(meta, "3A")
    assert DR.line(meta, "4A") == "" == DR.line(pub().on(NEXT)["meta"])
    assert "3A English is in LT2" in A._timetable_lines(pub(), pub().on(ISO), None)

@t
def relief_goes_to_the_room_of_the_day_and_back():
    x = dict(RL.on_date(pub(), CAL, AISHA, MON)[0], date=ISO, needed=True, relief=GRACE, approved=dict(by="x", at="1"), sent_out=dict(by="x", at="2", approved_at="1"))
    assert CV.room(x, x) == "3-01"
    done = move(("3-01", "LT2"))
    assert CV.room(x, x) == "LT2" == CV.own_room(x)
    later = dict(x, room="LT2")          # an absence written down after the change holds the new room
    assert CV.room(later, later) == "LT2"
    joined = dict(x, key="other", room="3-02", combined=dict(key=x["key"], classes=["3A"], subject="English", group="Entire Class", room="3-01"))
    assert CV.room(joined, joined) == "LT2" and "LT2" in CV.with_whom(joined)
    real = AB.all_records
    AB.all_records = lambda: [dict(id="r", teacher=AISHA, lessons=[x])]
    try: assert DR.people(pub(), done) == {AISHA, GRACE}
    finally: AB.all_records = real
    undo()
    assert CV.room(x, x) == "3-01" == CV.room(later, later)

def call(path, body, key="k" * 32): return A.app.test_client().post("/api/hub/rooms/" + path, json=body, headers={"X-Hub-Key": key} if key else {})

@t
def the_hub_s_two_calls():
    real, today = store.published, RL.today
    store.published, RL.today = pub, lambda: MON
    try:
        P.update(lambda d: d["people"].update({AISHA: dict(P.record(d, AISHA), hub="hub-aisha")}))
        body = dict(id=ID, date=ISO, moves=[dict(lessons=own("3-01")["lessons"], room="LT2"), dict(lessons=own("3-02")["lessons"], room="3-01")], by="Cher Lee", reason="Aircon down")
        for path, b in (("change", body), ("undo", dict(id=ID, by="x"))):
            for key in (None, "x" * 32): assert call(path, b, key).status_code == 401
        assert DR.every() == []
        A.limiter.fails.clear()
        for bad in (dict(body, moves=[]), dict(body, reason=" "), dict(body, id="1"), dict(body, date="soon"), dict(body, moves="x"), dict(body, by=None), []):
            assert call("change", bad).status_code == 400, bad
        r = call("change", body)
        assert r.status_code == 200 and r.get_json() == dict(id=ID, tell=["hub-aisha"], untold=1), r.get_json()
        assert AISHA not in r.get_data(as_text=True) and CHLOE not in r.get_data(as_text=True), "never a name"
        assert (room_of(0), room_of(1)) == ("LT2", "3-01")
        r = call("change", dict(body, id=ID2, moves=[dict(lessons=["0" * 16], room="LT2")]))
        assert r.status_code == 409 and "changed since" in r.get_json()["error"]
        assert call("undo", dict(id="d" * 24, by="Cher Lee")).status_code == 409 and call("undo", dict(id="x", by="Cher Lee", stop=True)).status_code == 400
        r = call("undo", dict(id="d" * 24, by="Cher Lee", stop=True))
        assert r.status_code == 200 and r.get_json() == dict(id="d" * 24, tell=[], untold=0)
        assert call("undo", dict(id=ID, by="Cher Lee")).status_code == 200 and room_of(0) == "3-01"
        rows = [e for e in history.read(where="Rooms for a day")["entries"]] if isinstance(history.read(), dict) else list(history.read(where="Rooms for a day"))
        assert len(rows) == 2 and "3A English, 3-01 to LT2" in json.dumps(rows), rows
    finally: store.published, RL.today = real, today

print(f"{COUNT} one-day room tests passed")
