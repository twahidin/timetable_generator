"""Plain-assert tests for the Rooms list route (many room changes judged and saved at once): .venv/bin/python tests/test_rooms.py"""
import collections, io, os, secrets, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import app as A, draft, fixes as fixes_mod, history as H, store  # noqa: E402
from ttgen.template import write_template  # noqa: E402

c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": CODE}).status_code == 302
NOSE = A.app.test_client()   # never signed in
NOT_FOUND = "There is no lesson with that id on the timetable."
COUNT = 0

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")

def workbook(rows):
    """a made-up Lessons workbook: rows = [dict(id, day, p, n, level, block, classes, subject, group, teachers)]"""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for r in rows:
        ws.append([r["id"], r["day"], r["p"], r["p"] + r["n"] - 1, r["n"], "", "", r["level"], r.get("block", ""), ", ".join(r["classes"]), r["subject"], r.get("group", "Entire Class"), ", ".join(r.get("teachers", [])), r.get("room", ""), "", r.get("rain", "")])
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()

def setup_bytes(spec):
    p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); return open(p, "rb").read()

def save_draft(rows):
    r = c.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()

assert c.put("/api/setup", json=A.sample("primary")).status_code == 200
SPEC = c.get("/api/setup").get_json()["spec"]
LEVEL = SPEC["classes"][0]["level"]
CLASSES = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL][:2]; assert len(CLASSES) == 2
DAYS = list(SPEC["day_structure"][LEVEL].keys())
TEACHERS = [x["name"] for x in SPEC["teachers"]][:4]
SUBJ = SPEC["subjects"][0]["subject"]; SUBJ2 = SPEC["subjects"][1]["subject"]
L1 = SPEC["day_structure"][LEVEL][DAYS[0]].index("L")
ROOMS = [v["room"] for v in SPEC["venues"] if (v.get("kind") or "classroom") == "classroom"][:6]; assert len(ROOMS) == 6
R0, R1, R2, R3, R4, R5 = ROOMS
BAND = dict(level=LEVEL, block=f"{LEVEL} Band A")
ROWS = [
    dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]], room=R0),   # a plain lesson with a room
    dict(id=2, day=DAYS[1], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ2, teachers=[TEACHERS[1]]),            # a plain lesson with none
    dict(id=3, day=DAYS[2], p=L1, n=2, classes=CLASSES, subject=SUBJ, group="G1", teachers=[TEACHERS[2]], **BAND),            # a band
    dict(id=3, day=DAYS[2], p=L1, n=2, classes=[CLASSES[0]], subject=SUBJ2, group="G2", teachers=[TEACHERS[3]], room=R4, **BAND),
    dict(id=5, day=DAYS[3], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]]),              # two at the same time
    dict(id=6, day=DAYS[3], p=L1, n=1, level=LEVEL, classes=[CLASSES[1]], subject=SUBJ2, teachers=[TEACHERS[1]]),
    dict(id=7, day=DAYS[4 % len(DAYS)], p=L1, n=1, level=LEVEL, classes=[CLASSES[1]], subject=SUBJ, teachers=[TEACHERS[2]]),   # to be lifted to the pool
]

def fresh(rows=None): save_draft(rows or ROWS)
def stored(): return store.read_json(draft._p("meta.json"))["fixes"]
def lessons(): return draft._now()[0]["lessons"]
def room_of(i, g=None): return next(x["room"] for x in lessons() if x["id"] == i and (g is None or x["group"] == g))
def ch(i, room, group="Entire Class"): return dict(id=i, group=group, room=room)
def ran(f): global COUNT; f(); COUNT += 1

def test_a_dry_run_writes_nothing():
    fresh(); before = stored()
    r = draft.rooms([ch(2, R1)], save=False)
    assert r == dict(made=[0], refused=[], same=[]), r
    assert stored() == before and room_of(2) == ""

def test_changes_are_judged_in_order():
    fresh()
    r = draft.rooms([ch(5, R2), ch(6, R2)])
    assert r["made"] == [0] and r["same"] == [] and len(r["refused"]) == 1 and r["refused"][0]["i"] == 1, r
    assert r["refused"][0]["why"].startswith(R2), r["refused"][0]["why"]

def test_saving_writes_one_batch_and_undo_takes_it_back():
    fresh(); was = {i: room_of(i) for i in (1, 2, 5)}; n = len(stored())
    r = draft.rooms([ch(1, R1), ch(2, R2), ch(5, R3)], save=True)
    assert r["made"] == [0, 1, 2] and r["refused"] == [] and "warnings" in r, r
    new = stored()[n:]; assert len(new) == 3 and len({f["batch"] for f in new}) == 1 and all(f["kind"] == "room" and f["text"] for f in new)
    assert (room_of(1), room_of(2), room_of(5)) == (R1, R2, R3)
    draft.undo(); assert len(stored()) == n and {i: room_of(i) for i in (1, 2, 5)} == was

def test_refused_changes_are_not_written():
    fresh(); n = len(stored())
    r = draft.rooms([ch(5, R2), ch(6, R2)], save=True)
    assert r["made"] == [0] and len(r["refused"]) == 1 and len(stored()) == n + 1 and room_of(6) == ""

def test_none_made_writes_nothing_and_is_not_an_error():
    fresh(); draft.rooms([ch(5, R2)], save=True); n = len(stored())
    r = draft.rooms([ch(6, R2)], save=True)
    assert r["made"] == [] and len(r["refused"]) == 1 and r["same"] == [] and len(stored()) == n
    assert "warnings" in r   # still the draft's info

def test_a_room_it_has_already_is_left_out():
    fresh(); n = len(stored())
    r = draft.rooms([ch(1, R0), ch(2, "")], save=True)
    assert r["same"] == [0, 1] and r["made"] == [] and r["refused"] == [] and len(stored()) == n

def test_a_band_row_changes_alone():
    fresh(); g2 = room_of(3, "G2")
    r = draft.rooms([ch(3, R1, "G1")], save=True)
    assert r["made"] == [0] and room_of(3, "G1") == R1 and room_of(3, "G2") == g2 == R4

def test_a_lesson_not_placed_takes_a_room():
    fresh(); draft.fix(dict(kind="lift", id=7)); n = len(stored())
    r = draft.rooms([ch(7, R5)], save=True)
    assert r["made"] == [0] and len(stored()) == n + 1 and stored()[-1]["id"] == 7 and stored()[-1]["room"] == R5

def test_refused_whole():
    fresh(); n = len(stored())
    def no(changes, text, **kw): raises(ValueError, lambda: draft.rooms(changes, save=True, **kw), text); assert len(stored()) == n
    no([ch(2, "Nowhere Hall")], "Nowhere Hall is not on the setup's list of rooms.")
    no([ch(2, R1), ch(999, R1)], NOT_FOUND)
    no([ch(3, R1, "G9")], "There is no row of G9 in that lesson.")
    no([], draft.NOTHING_TO_CHANGE); assert draft.NOTHING_TO_CHANGE == "There is nothing to change."
    no(None, "There is nothing to change.")
    no([ch(2, R1)] * 501, "At most 500 room changes can wait at once. Save the ones waiting first."); assert draft.ROOMS_MAX == 500
    no([ch(2, R1)], draft.MOVED, stamp="000000000000")
    ok = draft.rooms([ch(2, R1)], stamp=draft.stamp()); assert ok["made"] == [0]

def test_the_route():
    fresh(); body = dict(changes=[ch(1, R1), ch(2, R2), ch(5, R3)], stamp=draft.stamp(), save=True)
    assert NOSE.post("/api/draft/rooms", json=body).status_code == 401
    n = len(H.read())
    r = c.post("/api/draft/rooms", json=dict(body, save=False)); assert r.status_code == 200 and r.get_json() == dict(made=[0, 1, 2], refused=[], same=[]) and len(H.read()) == n
    r = c.post("/api/draft/rooms", json=body); j = r.get_json(); assert r.status_code == 200 and j["made"] == [0, 1, 2], j
    e = H.read(kinds=["draft"])[0]; assert e["what"] == "fix" and e["text"].startswith("3 room changes: "), e
    fresh(); r = c.post("/api/draft/rooms", json=dict(changes=[ch(2, R1)], save=True)); assert r.status_code == 200
    assert H.read(kinds=["draft"])[0]["text"].startswith("1 room change: ")
    n = len(H.read()); r = c.post("/api/draft/rooms", json=dict(changes=[ch(5, R2), ch(6, R2)], save=True)); assert r.status_code == 200 and len(H.read()) == n + 1
    r = c.post("/api/draft/rooms", json=dict(changes=[ch(2, "Nowhere Hall")], save=True)); assert r.status_code == 400 and r.get_json() == {"error": "Nowhere Hall is not on the setup's list of rooms."}
    n = len(H.read()); r = c.post("/api/draft/rooms", json=dict(changes=[ch(6, R2)], save=True)); assert r.status_code == 200 and r.get_json()["made"] == [] and len(H.read()) == n
    assert c.post("/api/draft/rooms", json=dict(changes=[])).get_json() == {"error": "There is nothing to change."}
    assert c.post("/api/draft/rooms", data="not json").status_code == 400

def with_rules(rules, rows, f):
    """f() run on a draft of rows whose setup is the sample's with rules added (the setup put back after)"""
    global SPEC
    old = SPEC
    try:
        sp = A.sample("primary"); sp["rules"] = list(sp.get("rules") or []) + rules
        assert c.put("/api/setup", json=sp).status_code == 200
        SPEC = c.get("/api/setup").get_json()["spec"]; fresh(rows); f()
    finally:
        SPEC = old; assert c.put("/api/setup", json=A.sample("primary")).status_code == 200

def at_l1(**kw): return dict(kw, strength=kw.get("strength", "Must"), week="Both", day="All", **{"from": L1, "to": L1})

def test_a_room_change_meets_the_rules_that_read_rooms():
    """the judge reads only the rules that can read rooms for a room change (fixes._reads_rooms): those still answer, the others are not read"""
    one = [dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]], room=R2)]
    def busy_room():   # "Not available" with scope Room: that room is refused then, another room is not
        r = draft.rooms([ch(1, R1), ch(1, R3)])
        assert r["made"] == [1] and len(r["refused"]) == 1 and r["refused"][0]["i"] == 0, r
        assert r["refused"][0]["why"].startswith(f"Rule Room · {R1} · Not available"), r["refused"][0]["why"]
    with_rules([at_l1(scope="Room", target=R1, rule="Not available")], one, busy_room)
    venues = dict(scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=f"{R2}, {R3}")
    def only_must():   # "Only in venues", Must: a room outside them is refused, one of them is made
        r = draft.rooms([ch(1, R1)]); assert r["made"] == [] and len(r["refused"]) == 1 and "Only in venues" in r["refused"][0]["why"], r
        r = draft.rooms([ch(1, R3)]); assert r["made"] == [0] and r["refused"] == [], r
    with_rules([at_l1(**venues)], one, only_must)
    def only_prefer():   # "Only in venues", Prefer: the judge says prefer, so the change is made
        j = fixes_mod.judge(draft._now()[0], draft._now()[0]["checked_setup"], draft._now()[0]["days"], dict(kind="room", id=1, group="Entire Class", room=R1))
        assert j["state"] == "prefer" and "Only in venues" in j["why"], j
        r = draft.rooms([ch(1, R1)], save=True); assert r["made"] == [0] and room_of(1) == R1, r
    with_rules([at_l1(**dict(venues, strength="Prefer"))], one, only_prefer)
    def not_read():   # a rule that cannot read rooms, which the lesson already breaks: not read for a room change, and it does not block one
        read, bears = [], fixes_mod._bears
        def spy(m, spec, r, x, depts): read.append(r.get("rule")); return bears(m, spec, r, x, depts)
        fixes_mod._bears = spy
        try:
            r = draft.rooms([ch(1, R1)]); assert r["made"] == [0] and r["refused"] == [], r
            assert "Not in periods" not in read, read
            read.clear(); m = draft._now()[0]; fixes_mod.judge(m, m["checked_setup"], m["days"], dict(kind="move", id=1, d=1, p=L1))
            assert "Not in periods" in read, read   # a change of another kind still reads it
        finally:
            fixes_mod._bears = bears
        assert fixes_mod._reads_rooms(dict(rule="Only in venues", scope="School")) and fixes_mod._reads_rooms(dict(rule="Not available", scope="Room"))
        assert not fixes_mod._reads_rooms(dict(rule="Not in periods", scope="Class")) and not fixes_mod._reads_rooms(dict(rule="Not available", scope="Teacher"))
    with_rules([at_l1(scope="Class", target=CLASSES[0], rule="Not in periods")], one, not_read)

THREE = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL]; assert len(THREE) == 3   # rows at one time need different classes
assert SPEC["day_structure"][LEVEL][DAYS[0]][L1:L1 + 3] == "LLL"

def lesson(i, cls, room, p=L1, n=1, subject=None, teachers=()):
    """a lesson of one class on DAYS[0] (no teacher unless given, so three can be at one time)"""
    return dict(id=i, day=DAYS[0], p=p, n=n, level=LEVEL, classes=[cls], subject=subject or SUBJ, teachers=list(teachers), room=room)

def alone(i, room, group="Entire Class"):
    """the judgement of one room change on the saved draft, which a forced fix ("Put it here anyway") is checked against"""
    m, _, fx = draft._now(); return fixes_mod.judge(m, m["checked_setup"], m["days"], dict(kind="room", id=i, group=group, room=room), pool=fx["pool"])

def doubled():
    """[(room, day, period)] where two rows are in one room at once on the saved draft"""
    seen = collections.Counter((x["room"], x["d"], q) for x in lessons() if x["room"] for q in range(x["p"], x["p"] + x["n"]))
    return sorted(k for k, v in seen.items() if v > 1)

def test_a_swap_is_made_in_one_save():
    fresh([lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]])]); n = len(stored())
    swap = [ch(1, R1), ch(2, R0)]
    r = draft.rooms(swap); assert r == dict(made=[0, 1], refused=[], same=[]), r   # the dry run
    assert len(stored()) == n and (room_of(1), room_of(2)) == (R0, R1)
    r = draft.rooms(swap, save=True); assert (r["made"], r["refused"], r["same"]) == ([0, 1], [], []), r
    new = stored()[n:]; assert len(new) == 2 and len({f["batch"] for f in new}) == 1 and [f["id"] for f in new] == [1, 2], new
    assert (room_of(1), room_of(2)) == (R1, R0) and doubled() == [], doubled()
    draft.undo(); assert len(stored()) == n and (room_of(1), room_of(2)) == (R0, R1)   # one Undo puts both back

def test_a_band_swap_is_made():
    fresh([dict(x, room=R3) if (x["id"], x.get("group")) == (3, "G1") else x for x in ROWS])
    assert (room_of(3, "G1"), room_of(3, "G2")) == (R3, R4)
    swap = [ch(3, R4, "G1"), ch(3, R3, "G2")]
    r = draft.rooms(swap); assert r == dict(made=[0, 1], refused=[], same=[]), r
    r = draft.rooms(swap, save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
    assert (room_of(3, "G1"), room_of(3, "G2")) == (R4, R3) and doubled() == [], doubled()

def test_a_band_swap_moves_a_breach_it_had():
    """a band lesson whose subject must be in R2 or R3 ("Only in venues", Must): G1 in R2, G2 in R0, outside them already. Its two rows trading rooms leave
    the lesson with the one breach it had, so the swap is made in either order, as G1 moved alone to R4 (outside them too) is: a row out of the index of
    rooms is out for the room count only, and the rules' before is the lesson in its saved rooms"""
    venues = dict(scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=f"{R2}, {R3}")
    rows = [dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room=R2, **BAND),
            dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ, group="G2", teachers=[TEACHERS[3]], room=R0, **BAND)]
    def f():
        assert alone(3, R4, "G1")["state"] == "ok", alone(3, R4, "G1")
        swap = [ch(3, R0, "G1"), ch(3, R2, "G2")]
        for order in (swap, swap[::-1]):
            r = draft.rooms(order); assert r == dict(made=[0, 1], refused=[], same=[]), (order, r)
        r = draft.rooms(swap[::-1], save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
        assert (room_of(3, "G1"), room_of(3, "G2")) == (R0, R2) and doubled() == [], doubled()
    with_rules([at_l1(**venues)], rows, f)

def test_three_rooms_rotate():
    fresh([lesson(1, THREE[0], R0), lesson(2, THREE[1], R1), lesson(3, THREE[2], R2)])
    turn = [ch(1, R1), ch(2, R2), ch(3, R0)]
    r = draft.rooms(turn); assert r == dict(made=[0, 1, 2], refused=[], same=[]), r
    r = draft.rooms(turn, save=True); assert r["made"] == [0, 1, 2] and r["refused"] == [], r
    assert [room_of(i) for i in (1, 2, 3)] == [R1, R2, R0] and doubled() == [], doubled()

def test_a_change_freed_by_a_later_one_is_made():
    """lesson 1 goes to R1, which lesson 2 leaves for R2 later in the list (judged one after another, the first was refused)"""
    fresh([lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]])])
    r = draft.rooms([ch(1, R1), ch(2, R2)], save=True); assert r["made"] == [0, 1] and r["refused"] == [] and r["same"] == [], r
    assert (room_of(1), room_of(2)) == (R1, R2) and doubled() == [], doubled()

def test_a_swap_whose_one_side_a_rule_refuses():
    """R0 is not available at L1 (lesson 1 is there already, which is not new): 1 -> R1 passes the rule, 2 -> R0 breaks it anew. Neither is made, and
    each reason is the final pass's: true of the draft the Save leaves (the other lesson is still in the room) and the sentence a forced fix is checked against"""
    rows = [lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]])]
    def f():
        n = len(stored()); r = draft.rooms([ch(1, R1), ch(2, R0)], save=True)
        assert r["made"] == [] and r["same"] == [] and [x["i"] for x in r["refused"]] == [0, 1] and len(stored()) == n, r
        why = {x["i"]: x["why"] for x in r["refused"]}
        assert why[0].startswith(R1) and why[1].startswith(R0), why
        assert why == {0: alone(1, R1)["why"], 1: alone(2, R0)["why"]}, (why, alone(1, R1), alone(2, R0))
        draft.fix(dict(kind="room", id=1, group="Entire Class", room=R1, force=True, why=why[0]))   # "Put it here anyway" with the reason shown is taken
        assert room_of(1) == R1 and len(stored()) == n + 1
    with_rules([at_l1(scope="Room", target=R0, rule="Not available")], rows, f)

def test_a_swap_whose_one_side_only_in_venues_refuses():
    """lesson 2's subject must be in R1 or R2 and it is in R2; lesson 1 is in R0. Swapping them would take lesson 2 out of its venues, so that side is
    refused (by the rule, in the first round) and lesson 2 keeps R2; then lesson 1 cannot have R2, so it keeps R0, and the final pass gives each side the
    other lesson still in its room (the real draft's shape): each reason true of the draft the Save leaves and the one a forced fix is checked against"""
    venues = dict(scope="School", target="Whole school", subject=SUBJ2, rule="Only in venues", venues=f"{R1}, {R2}")
    rows = [lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])]
    def f():
        n = len(stored()); j = alone(2, R4)
        assert j["state"] == "no" and "Only in venues" in j["why"], j   # the rule refuses lesson 2 any room outside R1 and R2
        for save in (False, True):
            r = draft.rooms([ch(1, R2), ch(2, R0)], save=save)
            assert r["made"] == [] and r["same"] == [] and [x["i"] for x in r["refused"]] == [0, 1] and len(stored()) == n, r
            why = {x["i"]: x["why"] for x in r["refused"]}
            assert why == {0: f"{R2} is in use then.", 1: f"{R0} is in use then."}, why
            assert why == {0: alone(1, R2)["why"], 1: alone(2, R0)["why"]}, (why, alone(1, R2), alone(2, R0))
        assert (room_of(1), room_of(2)) == (R0, R2)
    with_rules([at_l1(**venues)], rows, f)

def test_a_swap_whose_one_side_a_third_lesson_holds():
    """lesson 1, a double at L1 and L1 + 1, in R0; lesson 2 at L1 in R1; lesson 3 holds R1 at L1 + 1 and stays. Swapping 1 and 2: 1 cannot have R1 (lesson 3
    is in it then), so 1 stays in R0 and 2 cannot have it either; both refused with the final pass's reasons, true of the draft the Save leaves"""
    fresh([lesson(1, THREE[0], R0, n=2, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]]),
           lesson(3, THREE[2], R1, p=L1 + 1, teachers=[TEACHERS[2]])]); n = len(stored())
    for save in (False, True):
        r = draft.rooms([ch(1, R1), ch(2, R0)], save=save)
        assert r["made"] == [] and r["same"] == [] and [x["i"] for x in r["refused"]] == [0, 1] and len(stored()) == n, r
        why = {x["i"]: x["why"] for x in r["refused"]}
        assert why == {0: f"{R1} is in use then.", 1: f"{R0} is in use then."}, why
        assert why == {0: alone(1, R1)["why"], 1: alone(2, R0)["why"]}, why
    assert [room_of(i) for i in (1, 2, 3)] == [R0, R1, R1] and doubled() == [], doubled()

def test_the_last_pass_makes_a_held_one():
    """at P: Z (a double, P and P + 1) R5 -> R3, X R1 -> R2, Y R2 -> R3; at P + 1: W R3 -> R4, where V stays. Round 1 makes Z and X and refuses Y (Z took R3)
    and W (V is in R4); round 2 refuses Z (W is in R3) and X (Y is in R2); the last pass makes Y (R3 is free at P), then X (Y left R2); Z and W stay as they are"""
    P = L1; a, b, c = THREE
    fresh([lesson(1, a, R5, p=P, n=2), lesson(2, b, R1, p=P), lesson(3, c, R2, p=P), lesson(4, b, R3, p=P + 1), lesson(5, c, R4, p=P + 1)]); n = len(stored())
    r = draft.rooms([ch(1, R3), ch(2, R2), ch(3, R3), ch(4, R4)], save=True)
    assert r["made"] == [2, 1] and sorted(x["i"] for x in r["refused"]) == [0, 3] and r["same"] == [], r
    assert [f["id"] for f in stored()[n:]] == [3, 2]   # written in the order made
    why = {x["i"]: x["why"] for x in r["refused"]}
    assert why[3].startswith(R4) and why[0].startswith(R3), why
    assert why == {0: alone(1, R3)["why"], 3: alone(4, R4)["why"]}, why
    assert [room_of(i) for i in (2, 3, 1, 4, 5)] == [R2, R3, R5, R3, R4] and doubled() == [], doubled()

def test_rules_keep_todays_meaning():
    """lesson 1 already breaks "Only in venues" in R0; moving it to R1, which breaks it too, is not new, as for a single change today: the rules see
    the saved rooms while the judging has the changing rows out of the index of rooms"""
    venues = dict(scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=f"{R2}, {R3}")
    rows = [lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]])]
    def f():
        assert alone(1, R4)["state"] == "ok", alone(1, R4)   # a single change from one room outside the venues to another
        r = draft.rooms([ch(1, R1), ch(2, R0)], save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
        assert (room_of(1), room_of(2)) == (R1, R0)
    with_rules([at_l1(**venues)], rows, f)

def swap_and_held():
    """lessons 1 (R0) and 2 (R1) at L1 trade rooms; lesson 3 at L1 + 1 goes from R3 to R2, which lesson 4 holds then (it stays)"""
    fresh([lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]]),
           lesson(3, THREE[0], R3, p=L1 + 1, teachers=[TEACHERS[0]]), lesson(4, THREE[1], R2, p=L1 + 1, subject=SUBJ2, teachers=[TEACHERS[1]])])
    return [ch(1, R1), ch(2, R0), ch(3, R2)]

def test_a_new_round_only_when_a_held_row_holds_a_room():
    built, ctx = [], fixes_mod._ctx
    def counted(m, c=None):
        if c is None: built.append(1)
        return ctx(m, c)
    fixes_mod._ctx = counted
    try:
        fresh(); r = draft.rooms([ch(5, R2), ch(6, R2)])   # lesson 6, refused, has no room: a second round would judge lesson 5 as the first did
        assert r["made"] == [0] and [x["i"] for x in r["refused"]] == [1] and len(built) == 1, (r, len(built))
        built.clear(); r = draft.rooms(swap_and_held()); k = len(built)   # lesson 3, refused, is back in R3 for round 2
        assert r["made"] == [0, 1] and r["refused"] == [dict(i=2, why=alone(3, R2)["why"], said=f"{R2} holds {W(4)} then.", then=BOTH.format(R2))] and r["refused"][0]["why"].startswith(R2) and k == 2, (r, k)
    finally:
        fixes_mod._ctx = ctx

def test_with_one_round_allowed_the_guard_judges_three_changes_one_by_one():
    """the round guard, with ROOMS_ROUNDS set to 1 on a list of 3 changes: past ROOMS_ROUNDS rounds that refuse, every change is held and the last passes
    judge them one by one from the draft as it is (as before rounds), so the swap in the list is refused too"""
    assert draft.ROOMS_ROUNDS == 10
    draft.ROOMS_ROUNDS = 1
    try:
        changes = swap_and_held(); n = len(stored())
        r = draft.rooms(changes, save=True); assert r["made"] == [] and [x["i"] for x in r["refused"]] == [0, 1, 2] and len(stored()) == n, r
        assert {x["i"]: x["why"] for x in r["refused"]} == {0: alone(1, R1)["why"], 1: alone(2, R0)["why"], 2: alone(3, R2)["why"]}, r
    finally:
        draft.ROOMS_ROUNDS = 10
    r = draft.rooms(changes, save=True); assert r["made"] == [0, 1] and [x["i"] for x in r["refused"]] == [2], r

CLASSROOMS = [v["room"] for v in SPEC["venues"] if (v.get("kind") or "classroom") == "classroom"]; assert len(CLASSROOMS) >= 21
MADE_UP = [f"9{a}{b}" for a in "ABC" for b in "ABCDEFGH"]   # classes the setup does not have, so many lessons can be at one time

def chain(i, d, p, k):
    """k + 1 lessons at (d, p) from id i, lesson j in CLASSROOMS[j]; the changes: each of the first k to the room of the next (the last stays, so the chain
    is blocked at its end) -> (rows, changes)"""
    rows = [dict(id=i + j, day=d, p=p, n=1, level=LEVEL, classes=[MADE_UP[j]], subject=SUBJ, room=CLASSROOMS[j]) for j in range(k + 1)]
    return rows, [ch(i + j, CLASSROOMS[j + 1]) for j in range(k)]

def counting_rounds(f):
    """f() with the fresh indexes built (one a round) counted -> (f(), how many)"""
    built, ctx = [], fixes_mod._ctx
    def counted(m, c=None):
        if c is None: built.append(1)
        return ctx(m, c)
    fixes_mod._ctx = counted
    try: return f(), len(built)
    finally: fixes_mod._ctx = ctx

def test_a_blocked_chain_does_not_hold_back_a_swap():
    """at one time a chain of ROOMS_ROUNDS + 1 changes blocked at its end; at another time a swap. The swap is made and the chain refused, each with the
    reason true of the draft the Save leaves, in two rounds: after a round that refuses, each change made into a room (for one) where a held row stays then
    is held too, and so on, so a chain settles at once and the round guard is not reached"""
    k = draft.ROOMS_ROUNDS + 1
    rows, links = chain(3, DAYS[0], L1, k)
    rows += [dict(id=1, day=DAYS[1], p=L1, n=1, level=LEVEL, classes=[MADE_UP[0]], subject=SUBJ, room=CLASSROOMS[0]),
             dict(id=2, day=DAYS[1], p=L1, n=1, level=LEVEL, classes=[MADE_UP[1]], subject=SUBJ, room=CLASSROOMS[1])]
    fresh(rows); swap = [ch(1, CLASSROOMS[1]), ch(2, CLASSROOMS[0])]
    for changes, at in ((links + swap, [k, k + 1]), (swap + links, [0, 1])):
        r, n = counting_rounds(lambda: draft.rooms(changes))
        assert r["made"] == at and len(r["refused"]) == k and r["same"] == [] and n == 2, (r, n)
    n0 = len(stored()); r = draft.rooms(links + swap, save=True); assert r["made"] == [k, k + 1] and len(stored()) == n0 + 2, r
    assert {x["i"]: x["why"] for x in r["refused"]} == {j: alone(3 + j, CLASSROOMS[j + 1])["why"] for j in range(k)}, r["refused"]
    assert all(x["why"] == f"{CLASSROOMS[x['i'] + 1]} is in use then." for x in r["refused"]), r["refused"]
    assert (room_of(1), room_of(2)) == (CLASSROOMS[1], CLASSROOMS[0]) and doubled() == [], doubled()

def test_a_cascading_list_is_judged_quickly():
    """312 changes with a rule of each kind that reads rooms: a chain of 12 blocked at its end (past the round guard when it took a round a link: 7.9 s) and,
    at 15 other times, a free chain of 20 sent from its far end, so each change is judged while the next lesson is still in the room it goes to. Two rounds
    (about 1.5 s on a quiet machine); the bound leaves room for a busy one"""
    slots = [(d, p) for d in DAYS for p in [q for q, s in enumerate(SPEC["day_structure"][LEVEL][d]) if s == "L"]]
    rows, changes = chain(1, *slots[0], 12); i = 14
    for d, p in slots[1:16]:
        rows += [dict(id=i + j, day=d, p=p, n=1, level=LEVEL, classes=[MADE_UP[j]], subject=SUBJ, room=CLASSROOMS[j]) for j in range(20)]
        changes += [ch(i + j, CLASSROOMS[j - 1]) for j in range(19, 0, -1)] + [ch(i, CLASSROOMS[20])]; i += 20
    assert len(changes) == 312, len(changes)
    every = dict(week="Both", day="All", strength="Must", **{"from": 0, "to": len(SPEC["day_structure"][LEVEL][DAYS[0]]) - 1})
    def judge():
        t0 = time.perf_counter(); r = draft.rooms(changes); dt = time.perf_counter() - t0
        print(f"a cascading list of 312 changes judged in {dt:.2f}s")
        assert len(r["made"]) == 300 and len(r["refused"]) == 12 and dt < 3.0, (dt, len(r["made"]), len(r["refused"]))
    with_rules([dict(every, scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=", ".join(CLASSROOMS[:-1])),
                dict(every, scope="Room", target=CLASSROOMS[-1], rule="Not available")], rows, judge)

def test_a_row_sent_twice():
    fresh(); r = draft.rooms([ch(2, R1), ch(2, R1)], save=True)   # the second finds the row in R1 already, as one after another
    assert (r["made"], r["refused"], r["same"]) == ([0], [], [1]) and room_of(2) == R1, r

def test_two_rows_of_one_group_in_one_lesson():
    """a band whose group code is used twice (the setup only warns about it): only the first G1 row is the one the change moves and the one out of the
    index, so the second still holds R4 and the first cannot join it there, as when judged alone"""
    fresh([dict(id=3, day=DAYS[2], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room=R3, **BAND),
           dict(id=3, day=DAYS[2], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ2, group="G1", teachers=[TEACHERS[3]], room=R4, **BAND)])
    assert [x["room"] for x in lessons() if x["id"] == 3] == [R3, R4]
    j = alone(3, R4, "G1"); assert j["state"] == "no" and j["why"].startswith(R4), j
    n = len(stored())
    no = dict(i=0, why=j["why"], said=f"{R4} holds group G1 of this same lesson then.", then=f"If it goes here anyway, both groups are in {R4} then.")   # only the lesson's own other row is in R4
    r = draft.rooms([ch(3, R4, "G1")]); assert r == dict(made=[], refused=[no], same=[]), r
    r = draft.rooms([ch(3, R4, "G1")], save=True); assert r["made"] == [] and r["refused"] == [no] and len(stored()) == n, r
    assert [x["room"] for x in lessons() if x["id"] == 3] == [R3, R4] and doubled() == [], doubled()

def test_three_hundred_changes_are_judged_quickly():
    classes = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL] + [f"9{k}" for k in "VWXYZ"]   # the sample's classes and some the setup does not have
    rows, i = [], 1
    for d in DAYS:
        for p in [k for k, ch_ in enumerate(SPEC["day_structure"][LEVEL][d]) if ch_ == "L"]:
            for cl in classes:
                if i <= 300: rows.append(dict(id=i, day=d, p=p, n=1, level=LEVEL, classes=[cl], subject=SUBJ)); i += 1
    assert len(rows) == 300, (len(rows), len(classes), DAYS)
    rooms = [v["room"] for v in SPEC["venues"] if (v.get("kind") or "classroom") == "classroom"]
    def judge():   # with a rule of each kind that reads rooms, so the judge has them to work out
        t0 = time.perf_counter(); r = draft.rooms([ch(k + 1, rooms[k % len(rooms)]) for k in range(300)], save=False); dt = time.perf_counter() - t0
        print(f"300 changes judged in {dt:.2f}s")
        assert len(r["made"]) + len(r["refused"]) + len(r["same"]) == 300 and dt < 2.0, (dt, len(r["made"]), len(r["refused"]))
        assert any("Only in venues" in x["why"] for x in r["refused"]) and any("Not available" in x["why"] for x in r["refused"]), r["refused"][:3]
    every = dict(week="Both", day="All", strength="Must", **{"from": 0, "to": len(SPEC["day_structure"][LEVEL][DAYS[0]]) - 1})   # all day
    with_rules([dict(every, scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=", ".join(rooms[:len(rooms) - 1])),
                dict(every, scope="Room", target=rooms[0], rule="Not available")], rows, judge)

PAIR, S1, S2 = "D&T Studio 1&2", "D&T Studio 1", "D&T Studio 2"

def with_pair(f):
    """f(lesson) on the secondary sample with PAIR, a combined venue made of S1 and S2 (the setup put back after); lesson(i, k, room): a lesson of the
    level's k-th class (each with its own teacher and subject) at one time"""
    from ttgen.samples import secondary
    global SPEC
    old, sp = SPEC, secondary()
    for v in sp["venues"]:
        if v["room"] in (S1, S2): v["capacity"] = 20
    sp["venues"].append(dict(room=PAIR, kind="d&t studio", capacity=40, made_of=[S1, S2]))
    try:
        assert c.put("/api/setup", json=sp).status_code == 200
        SPEC = c.get("/api/setup").get_json()["spec"]
        lv = SPEC["classes"][0]["level"]; cls = [x["class"] for x in SPEC["classes"] if x["level"] == lv][:3]
        day = list(SPEC["day_structure"][lv])[0]; p = SPEC["day_structure"][lv][day].index("L")
        ts = [x["name"] for x in SPEC["teachers"]][:3]; sub = [x["subject"] for x in SPEC["subjects"]][:3]
        f(lambda i, k, room="": dict(id=i, day=day, p=p, n=1, level=lv, classes=[cls[k]], subject=sub[k], teachers=[ts[k]], room=room))
    finally:
        SPEC = old; assert c.put("/api/setup", json=A.sample("primary")).status_code == 200

def test_a_combined_venue_is_busy_in_its_rooms():
    def f(lesson):
        fresh([lesson(1, 0, S1), lesson(2, 1)])
        r = draft.rooms([ch(2, PAIR)], save=True)
        assert r["made"] == [] and len(r["refused"]) == 1 and r["refused"][0]["i"] == 0 and r["refused"][0]["why"].startswith(PAIR), r
        assert room_of(2) == ""
    with_pair(f)

def test_a_swap_with_a_combined_venue():
    """lesson 1 in S1, lesson 2 in a room X: 1 -> X and 2 -> PAIR are made in one Save (1 leaves S1, and S2 is free); with lesson 3 in S2 then (it stays),
    2 cannot have PAIR, so 2 stays in X and 1 cannot have it either: both refused with the final pass's reasons; and a lesson in PAIR trades with one in X"""
    def f(lesson):
        X = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of"))
        fresh([lesson(1, 0, S1), lesson(2, 1, X)])
        swap = [ch(1, X), ch(2, PAIR)]
        r = draft.rooms(swap); assert r == dict(made=[0, 1], refused=[], same=[]), r
        r = draft.rooms(swap, save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
        assert (room_of(1), room_of(2)) == (X, PAIR)
        r = draft.rooms([ch(1, PAIR), ch(2, X)], save=True); assert r["made"] == [0, 1] and r["refused"] == [], r   # a lesson in PAIR trades with one in X
        assert (room_of(1), room_of(2)) == (PAIR, X)
        fresh([lesson(1, 0, S1), lesson(2, 1, X), lesson(3, 2, S2)])
        for save in (False, True):
            r = draft.rooms(swap, save=save); assert r["made"] == [] and [x["i"] for x in r["refused"]] == [0, 1], r
            why = {x["i"]: x["why"] for x in r["refused"]}
            assert why == {0: f"{X} is in use then.", 1: f"{PAIR} is in use then."} and why == {0: alone(1, X)["why"], 1: alone(2, PAIR)["why"]}, why
        assert [room_of(i) for i in (1, 2, 3)] == [S1, X, S2]
    with_pair(f)

# ------------------------------------------------------------------------------------------------ what is in the way: said and then
def W(i, g=None):
    """fixes.what of lesson i's row (of group g) on the saved draft"""
    return fixes_mod.what(next(x for x in lessons() if x["id"] == i and (g is None or x["group"] == g)))

INUSE = "{} is in use then."
BOTH = "If it goes here anyway, both are in {} then."
WET = "If it goes here anyway, on a wet day both are in {}."
STAYS = ", and its own change in this list is refused."

def test_said_names_a_lesson_in_the_room():
    fresh([lesson(1, THREE[0], R1, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R0, subject=SUBJ2, teachers=[TEACHERS[1]])])
    r = draft.rooms([ch(2, R1)])
    assert r == dict(made=[], refused=[dict(i=0, why=INUSE.format(R1), said=f"{R1} holds {W(1)} then.", then=BOTH.format(R1))], same=[]), r
    assert r["refused"][0]["why"] == alone(2, R1)["why"]   # why is still the judge's sentence, which a forced fix is checked against

def test_said_names_a_wet_weather_room():
    for dry, bracket in ((R0, f" (on a dry day it is in {R0})"), ("", "")):   # with no room of its own the bracket is left out
        fresh([dict(lesson(1, THREE[0], dry, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])])
        r = draft.rooms([ch(2, R1)]); free = [v for v in venues() if v not in (R1, R2) and v != dry]   # its home room R0 free when it is not in it
        assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} is the wet-weather room of {W(1)} then{bracket}.", then=WET.format(R1),
                                     wet=dict(id=1, group="Entire Class", rain=[R1], at=0, free=free))], (dry, r)

def test_said_names_a_waiting_change():
    fresh(); r = draft.rooms([ch(5, R2), ch(6, R2)])
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} holds {W(5)} then, moved there by a change waiting in this list.",
                                                      then="If it goes here anyway, it is saved now and that waiting change cannot go there.")], r
    r = draft.rooms([ch(5, R2), ch(6, R2)], save=True)   # a Save writes the change made: it is no longer waiting in the list
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} holds {W(5)} then.", then=BOTH.format(R2))], r["refused"]
    assert room_of(5) == R2 and draft.rooms([ch(6, R2)])["refused"] == [dict(r["refused"][0], i=0)]   # as judged again straight after the Save

def test_said_names_a_row_whose_own_change_is_refused():
    """the set-up of test_a_swap_whose_one_side_a_rule_refuses: each side stays in its room because the other's change is refused; then lesson 2 sent to
    R3, which the rule refuses while it is free: that side says the rule, and lesson 1 still cannot have R1, where lesson 2 stays"""
    rows = [lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]])]
    def swap():
        r = draft.rooms([ch(1, R1), ch(2, R0)])
        assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} holds {W(2)} then{STAYS}", then=BOTH.format(R1)),
                                dict(i=1, why=INUSE.format(R0), said=f"{R0} holds {W(1)} then{STAYS}", then=BOTH.format(R0))], r
    with_rules([at_l1(scope="Room", target=R0, rule="Not available")], rows, swap)
    def rule_side():
        rule = alone(2, R3)["why"]; assert rule.startswith(f"Rule Room · {R3} · Not available"), rule
        r = draft.rooms([ch(1, R1), ch(2, R3)])
        assert r["made"] == [] and r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} holds {W(2)} then{STAYS}", then=BOTH.format(R1)),
                                                    dict(i=1, why=rule, said=rule, then="")], r
    with_rules([at_l1(scope="Room", target=R3, rule="Not available")], rows, rule_side)

def test_said_counts_more_lessons():
    """lesson 1, a double, sent to R1: lesson 2 is in R1 at L1 and lesson 3 at L1 + 1, and lesson 4 has it as its wet-weather room at L1"""
    two = [lesson(1, THREE[0], R0, n=2, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R1, subject=SUBJ2, teachers=[TEACHERS[1]]),
           lesson(3, THREE[1], R1, p=L1 + 1, subject=SUBJ2, teachers=[TEACHERS[1]])]
    fresh(two); r = draft.rooms([ch(1, R1)])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} holds {W(2)} then. 1 more lesson uses it then.", then=BOTH.format(R1))], r
    fresh(two + [dict(lesson(4, THREE[2], R2, teachers=[TEACHERS[2]]), rain=R1)]); r = draft.rooms([ch(1, R1)])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} holds {W(2)} then. 2 more lessons use it then.", then=BOTH.format(R1))], r
    fresh([lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), dict(lesson(4, THREE[2], R2, teachers=[TEACHERS[2]]), rain=R1),
           dict(lesson(5, THREE[1], "", subject=SUBJ2, teachers=[TEACHERS[1]]), rain=R1)]); r = draft.rooms([ch(1, R1)])   # wet-weather only: the first is named
    assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} is the wet-weather room of {W(4)} then (on a dry day it is in {R2}). 1 more lesson uses it then.", then=WET.format(R1),
                                 wet=dict(id=4, group="Entire Class", rain=[R1], at=0, free=[v for v in venues() if v not in (R0, R1, R2)]))], r   # the named one's way out

def test_said_for_a_rule_is_the_rule():
    one = [dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]], room=R2)]
    venues = dict(scope="School", target="Whole school", subject=SUBJ, rule="Only in venues", venues=f"{R2}, {R3}")
    def f():
        r = draft.rooms([ch(1, R1)]); x = r["refused"][0]
        assert len(r["refused"]) == 1 and "Only in venues" in x["why"] and x == dict(i=0, why=x["why"], said=x["why"], then=""), r
    with_rules([at_l1(**venues)], one, f)

def test_said_for_a_room_of_two():
    """a room for two, full: the sentence names what is in it, in the order met (the lesson's own other row last, "of this same lesson"; ruling 1)"""
    F = "Field"; FULL = "{} already holds 2 lessons then ({}), the most it takes at once."; OVER = f"If it goes here anyway, {F} holds one more than it takes then."
    fresh([lesson(1, THREE[0], F, teachers=[TEACHERS[0]]), lesson(2, THREE[1], F, subject=SUBJ2, teachers=[TEACHERS[1]]), lesson(3, THREE[2], R0, teachers=[TEACHERS[2]])])
    assert draft._now()[0]["room_cap"].get(F) == 2
    r = draft.rooms([ch(3, F)])
    assert r["refused"] == [dict(i=0, why=INUSE.format(F), said=FULL.format(F, f"{W(1)} and {W(2)}"), then=OVER)], r
    fresh([lesson(i, MADE_UP[i], F) for i in (1, 2, 3)] + [lesson(4, MADE_UP[4], R0)])   # over its limit already: still the most it takes, 2, and all three named
    r = draft.rooms([ch(4, F)]); assert r["refused"] == [dict(i=0, why=INUSE.format(F), said=FULL.format(F, f"{W(1)}, {W(2)} and {W(3)}"), then=OVER)], r
    # a band whose G1 is in the Field with lesson 4: its G2 sent there makes three, as the judge counts the lesson's own rows
    fresh([dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room=F, **BAND),
           dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ2, group="G2", teachers=[TEACHERS[3]], room=R4, **BAND),
           lesson(4, THREE[2], F, teachers=[TEACHERS[0]])])
    full = dict(i=0, why=INUSE.format(F), said=FULL.format(F, f"{W(4)} and group G1 of this same lesson"), then=OVER)
    r = draft.rooms([ch(3, F, "G2")]); assert r["refused"] == [full] and full["why"] == alone(3, F, "G2")["why"], r

def test_said_names_another_group_of_the_same_lesson():
    """a band's G2 sent to the room its G1 is in: no other lesson is in the way, so the sentence names the lesson's own other group; another lesson
    in the way is named first"""
    band = [dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room=R3, **BAND),
            dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ2, group="G2", teachers=[TEACHERS[3]], room=R4, **BAND)]
    fresh(band); r = draft.rooms([ch(3, R3, "G2")])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R3), said=f"{R3} holds group G1 of this same lesson then.", then=f"If it goes here anyway, both groups are in {R3} then.")], r
    assert r["refused"][0]["why"] == alone(3, R3, "G2")["why"]
    fresh(band + [dict(lesson(4, THREE[2], R5, teachers=[TEACHERS[0]]), rain=R3)]); r = draft.rooms([ch(3, R3, "G2")])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R3), said=f"{R3} is the wet-weather room of {W(4)} then (on a dry day it is in {R5}).", then=WET.format(R3),
                                 wet=dict(id=4, group="Entire Class", rain=[R3], at=0, free=[R2] + [v for v in venues() if v not in (R2, R3, R4, R5)]))], r   # 1C's home room R2 first

def test_said_through_a_combined_venue():
    def f(lesson):
        X = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of"))
        def said(rows, room, s, t, out=()):   # lesson 2 sent to room; s: the sentence with {w} for what() of lesson 1; out: the rooms lesson 1's way out (wet) leaves out
            fresh(rows); r = draft.rooms([ch(2, room)]); s = s.format(w=W(1)); one = rows[0]
            wet = dict(wet=dict(id=1, group="Entire Class", rain=[one["rain"]], at=0, free=homes_first([v for v in venues() if v not in out], home(one["classes"][0])))) if out else {}
            assert r["refused"] == [dict(i=0, why=INUSE.format(room), said=s, then=t, **wet)], (r, s)
        said([lesson(1, 0, PAIR), lesson(2, 1)], S1, f"{S1} is part of {PAIR}, which holds {{w}} then.", BOTH.format(S1))
        said([lesson(1, 0, S1), lesson(2, 1)], PAIR, f"{PAIR} takes in {S1}, which holds {{w}} then.", BOTH.format(PAIR))
        dry = f" (on a dry day it is in {X})"
        said([dict(lesson(1, 0, X), rain=PAIR), lesson(2, 1)], S1, f"{S1} is part of {PAIR}, the wet-weather room of {{w}} then{dry}.", WET.format(S1), (S1, PAIR, X))   # S2 is a way out
        said([dict(lesson(1, 0, X), rain=S1), lesson(2, 1)], PAIR, f"{PAIR} takes in {S1}, the wet-weather room of {{w}} then{dry}.", WET.format(PAIR), (S1, S2, PAIR, X))
        said([dict(lesson(1, 0, X), rain=PAIR), lesson(2, 1)], PAIR, f"{PAIR} is the wet-weather room of {{w}} then{dry}.", WET.format(PAIR), (S1, S2, PAIR, X))
        # two combined venues sharing a room: step 1 refuses that (a room can be in one only), so the sentence is read on an index built with a second one
        OTHER = "Made Up Pair"; fresh([lesson(1, 0, X), lesson(2, 1)]); m = draft._now()[0]; x = next(y for y in m["lessons"] if y["id"] == 1)
        parts = dict(m["room_parts"], **{OTHER: [S2, X]})
        for row, s, t in ((dict(x, room=OTHER), f"{PAIR} and {OTHER} share {S2}, and {OTHER} holds {W(1)} then.", BOTH.format(PAIR)),
                          (dict(x, rain=OTHER), f"{PAIR} and {OTHER} share {S2}, and {OTHER} is the wet-weather room of {W(1)} then (on a dry day it is in {X}).", WET.format(PAIR))):
            b = fixes_mod.Busy(dict(m, room_parts=parts, lessons=[row if y is x else y for y in m["lessons"]]))
            assert fixes_mod.room_said(b, PAIR, x["d"], x["p"], 1, ignore={2}) == (s, t), (fixes_mod.room_said(b, PAIR, x["d"], x["p"], 1, ignore={2}), s)
    with_pair(f)

def test_room_said_finds_nothing_but_the_lesson_itself():
    fresh([lesson(1, THREE[0], R1, teachers=[TEACHERS[0]])]); m = draft._now()[0]; x = m["lessons"][0]; b = fixes_mod.Busy(m)
    assert fixes_mod.room_said(b, R1, x["d"], x["p"], 1, ignore={1}) is None and fixes_mod.room_said(b, R2, x["d"], x["p"], 1) is None
    assert fixes_mod.room_said(b, R1, x["d"], x["p"], 1) == (f"{R1} holds {W(1)} then.", BOTH.format(R1))

def test_said_names_another_group_in_a_combined_venue():
    """ruling 2: a band's G1 in the pair and its G2 sent to one of the pair's rooms: the judge counts G1 on each of the pair's rooms, and so does the sentence"""
    def f(lesson):
        X = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of"))
        lv = lesson(3, 0)["level"]
        fresh([dict(lesson(3, 0, PAIR), group="G1", block=f"{lv} Band A"), dict(lesson(3, 1, X), group="G2", block=f"{lv} Band A")])
        r = draft.rooms([ch(3, S1, "G2")])
        assert r["refused"] == [dict(i=0, why=INUSE.format(S1), said=f"{S1} is part of {PAIR}, which holds group G1 of this same lesson then.",
                                     then=f"If it goes here anyway, both groups are in {S1} then.")], r
        assert r["refused"][0]["why"] == alone(3, S1, "G2")["why"]
    with_pair(f)

def test_moved_wins_over_stays():
    """ruling 3: lesson 1's row has a change made (to R1) and a change refused (to R5, where lesson 3 is) in one list; lesson 2 sent to R1 is told lesson 1
    was moved there by a change waiting in this list (moved wins); after a Save it is not waiting, so it is told that row's own change is refused"""
    fresh([lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]]), lesson(3, THREE[2], R5, teachers=[TEACHERS[2]])])
    changes = [ch(1, R1), ch(1, R5), ch(2, R1)]
    r = draft.rooms(changes)
    assert r["made"] == [0] and [x["i"] for x in r["refused"]] == [1, 2], r
    assert r["refused"][1] == dict(i=2, why=INUSE.format(R1), said=f"{R1} holds {W(1)} then, moved there by a change waiting in this list.",
                                   then="If it goes here anyway, it is saved now and that waiting change cannot go there."), r
    r = draft.rooms(changes, save=True)
    assert r["made"] == [0] and r["refused"][1] == dict(i=2, why=INUSE.format(R1), said=f"{R1} holds {W(1)} then{STAYS}", then=BOTH.format(R1)), r

# ------------------------------------------------------------------------------------------------ wet-weather rooms: the fix kind rain
def ch_rain(i, rooms, group="Entire Class"): return dict(id=i, group=group, rain=list(rooms))
def rain_of(i, g=None): return next(x["rain"] for x in lessons() if x["id"] == i and (g is None or x["group"] == g))
def when_of(i):
    m = draft._now()[0]; x = next(y for y in m["lessons"] if y["id"] == i); return fixes_mod.when(m["days"], x["d"], x["p"])
def alone_rain(i, rooms, group="Entire Class"):
    """the judgement of one wet-weather change on the saved draft, which a forced fix is checked against"""
    m, _, fx = draft._now(); return fixes_mod.judge(m, m["checked_setup"], m["days"], dict(kind="rain", id=i, group=group, rain=list(rooms)), pool=fx["pool"])

def two_uses():
    """[(single room, day, period)] where a room has two uses at once on the saved draft: a lesson and a wet-weather use, two wet-weather uses, or lessons
    beyond its limit"""
    m = draft._now()[0]; b = fixes_mod.Busy(m); out = []
    for (k, s, d, q), rows in list(b.at.items()):
        if k == "r" and (len(rows) > m["room_cap"].get(s, 1) or b.at.get(("h", s, d, q))): out.append((s, d, q))
        if k == "h" and len(rows) > 1: out.append((s, d, q))
    return sorted(set(out))

def test_the_kind_is_known():
    assert draft.FIELDS["rain"] == ("id", "group", "rain") and "rain" in draft.FORCED and "rain" in fixes_mod.KINDS
    assert draft._whole(dict(kind="rain", id=1, group="Entire Class", rain=[R1], force=True, why="x"), forcing=True) == dict(kind="rain", id=1, group="Entire Class", rain=[R1], force=True, why="x")
    for bad in (R1, [R1, 2], None, [""]):   # a list of room names only
        raises(ValueError, lambda: draft._whole(dict(kind="rain", id=1, group="Entire Class", rain=bad)), "The fix is not complete.")

def test_a_wet_weather_change_is_made_and_undone():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1)]); n = len(stored())
    r = draft.rooms([ch_rain(1, [R2])], save=True)
    assert (r["made"], r["refused"], r["same"]) == ([0], [], []) and rain_of(1) == R2 and room_of(1) == R0, r
    f = stored()[n:]; assert len(f) == 1 and f[0]["kind"] == "rain" and f[0]["rain"] == [R2] and f[0]["batch"], f
    assert f[0]["text"] == f"{W(1)} on {when_of(1)}: wet-weather room {R2}, not {R1}.", f[0]["text"]
    draft.undo(); assert len(stored()) == n and rain_of(1) == R1
    r = draft.rooms([ch_rain(1, [])], save=True); assert r["made"] == [0] and rain_of(1) == ""   # to none: always allowed
    assert stored()[-1]["text"] == f"{W(1)} on {when_of(1)}: wet-weather room none, not {R1}.", stored()[-1]["text"]
    draft.undo(); assert rain_of(1) == R1
    r = draft.rooms([ch_rain(1, [R1])], save=True); assert (r["made"], r["same"]) == ([], [0]) and len(stored()) == n   # its own list: left out
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])])
    r = draft.rooms([ch_rain(1, [])], save=True); assert r["made"] == [0] and rain_of(1) == ""   # a lesson's wet-weather room taken away frees it
    r = draft.rooms([ch(2, R1)], save=True); assert r["made"] == [0] and room_of(2) == R1 and two_uses() == []

def test_the_route_saves_a_wet_weather_change():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1)])
    r = c.post("/api/draft/rooms", json=dict(changes=[ch_rain(1, [R2])], save=True)); assert r.status_code == 200 and r.get_json()["made"] == [0], r.get_json()
    assert rain_of(1) == R2 and H.read(kinds=["draft"])[0]["text"] == f"1 wet-weather room change: {W(1)} on {when_of(1)}: wet-weather room {R2}, not {R1}."
    draft.undo()   # the history line counts the two kinds apart: room changes first, as the texts are listed
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]]), lesson(3, THREE[2], R5, teachers=[TEACHERS[2]])])
    r = c.post("/api/draft/rooms", json=dict(changes=[ch(2, R2), ch_rain(1, [R3]), ch(3, R1)], save=True)); assert r.get_json()["made"] == [0, 1, 2], r.get_json()
    t = H.read(kinds=["draft"])[0]["text"]
    assert t == f"2 room changes and 1 wet-weather room change: {W(2)} on {when_of(2)} is now in {R2}, not {R4}.; {W(1)} on {when_of(1)}: wet-weather room {R3}, not {R1}.; {W(3)} on {when_of(3)} is now in {R1}, not {R5}.", t
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), dict(lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]]), rain=R5)])
    r = c.post("/api/draft/rooms", json=dict(changes=[ch_rain(1, [R2]), ch_rain(2, [])], save=True)); assert r.get_json()["made"] == [0, 1], r.get_json()
    assert H.read(kinds=["draft"])[0]["text"].startswith("2 wet-weather room changes: "), H.read(kinds=["draft"])[0]["text"]

def test_a_wet_weather_room_with_a_lesson_in_it_is_refused():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])]); n = len(stored())
    for save in (False, True):
        r = draft.rooms([ch_rain(1, [R2])], save=save)
        assert r["made"] == [] and r["refused"] == [dict(i=0, why=INUSE.format(R2), said=f"{R2} holds {W(2)} then.", then=WET.format(R2))], r
    assert r["refused"][0]["why"] == alone_rain(1, [R2])["why"] and alone_rain(1, [R2])["state"] == "no" and len(stored()) == n and rain_of(1) == R1

def test_a_wet_weather_room_already_someones_is_refused():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), dict(lesson(2, THREE[1], R3, subject=SUBJ2, teachers=[TEACHERS[1]]), rain=R2)])
    r = draft.rooms([ch_rain(1, [R2])]); assert home(THREE[1]) == R1   # lesson 2's class's home room is lesson 1's wet-weather room: not offered
    assert r["refused"] == [dict(i=0, why=INUSE.format(R2), said=f"{R2} is the wet-weather room of {W(2)} then (on a dry day it is in {R3}).", then=WET.format(R2),
                                 wet=dict(id=2, group="Entire Class", rain=[R2], at=0, free=[v for v in venues() if v not in (R0, R1, R2, R3)]))], r   # a rain change's refusal has its way out too
    assert r["refused"][0]["why"] == alone_rain(1, [R2])["why"]

def test_its_own_room_or_twice_is_refused():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1),
           dict(id=2, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=THREE[1:], subject=SUBJ2, teachers=[TEACHERS[1]], room=R5, rain=f"{R3}, {R4}")])
    r = draft.rooms([ch_rain(1, [R0])])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R0), said=INUSE.format(R0), then="")] and alone_rain(1, [R0])["why"] == INUSE.format(R0), r   # its own room
    r = draft.rooms([ch_rain(2, [R2, R2])]); assert r["made"] == [] and [x["why"] for x in r["refused"]] == [INUSE.format(R2)], r   # twice
    assert alone_rain(2, [R2, R2])["why"] == INUSE.format(R2)
    r = draft.rooms([ch_rain(2, [R4, R2])], save=True); assert r["made"] == [0] and rain_of(2) == f"{R4}, {R2}", r   # a two-class row's two rooms, traded within the row

def test_a_room_not_on_step_1_refuses_the_whole():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])]); n = len(stored())
    raises(ValueError, lambda: draft.rooms([ch(2, R3), ch_rain(1, ["Nowhere Hall"])], save=True), "Nowhere Hall is not on the setup's list of rooms.")
    assert len(stored()) == n and room_of(2) == R2

def test_a_room_and_a_wet_weather_room_trade_in_one_save():
    """A in R0 with wet-weather room R1; B at the same time in R2: B into R1 and A's wet weather to R2, in either order: both made in one batch, one Undo"""
    rows = [dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])]
    trade = [ch(2, R1), ch_rain(1, [R2])]
    for order in (trade, trade[::-1]):
        fresh(rows); n = len(stored())
        assert alone(2, R1)["state"] == "no" and alone_rain(1, [R2])["state"] == "no"   # neither alone
        r = draft.rooms(order); assert r == dict(made=[0, 1], refused=[], same=[]), (order, r)
        r = draft.rooms(order, save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
        new = stored()[n:]; assert len(new) == 2 and len({f["batch"] for f in new}) == 1, new
        assert (room_of(2), rain_of(1), room_of(1)) == (R1, R2, R0) and two_uses() == [], two_uses()
        draft.undo(); assert len(stored()) == n and (room_of(2), rain_of(1)) == (R2, R1)

def test_one_row_room_and_wet_weather_both_wait():
    """one row with a room change (R0 to R3) and a wet-weather change (R1 to R0, the room it leaves) in one list, in either order: both made. When its room
    change is refused (lesson 2 is in R3), the row stays in R0 and its wet-weather change is refused too, with the room's own sentence"""
    rows = [dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1)]
    both = [ch_rain(1, [R0]), ch(1, R3)]
    for order in (both, both[::-1]):
        fresh(rows); r = draft.rooms(order, save=True); assert r["made"] == [0, 1] and r["refused"] == [], (order, r)
        assert (room_of(1), rain_of(1)) == (R3, R0) and two_uses() == []
    fresh(rows + [lesson(2, THREE[1], R3, subject=SUBJ2, teachers=[TEACHERS[1]])])
    for order in (both, both[::-1]):
        r = draft.rooms(order, save=True); assert r["made"] == [] and sorted(x["i"] for x in r["refused"]) == [0, 1], (order, r)
        why = {order[x["i"]].get("room", "rain"): x["why"] for x in r["refused"]}
        assert why == {R3: alone(1, R3)["why"], "rain": alone_rain(1, [R0])["why"]} and why["rain"] == INUSE.format(R0), why
    assert (room_of(1), rain_of(1)) == (R0, R1)

def test_a_rows_wet_weather_into_its_own_waiting_room_is_refused_in_either_order():
    """one row with a waiting room change to R3 and a waiting wet-weather change to R3: in either order the room change is made and the wet-weather change
    refused, as a change into its own room (its waiting room counts as its room), said the sentence itself; while the room change is refused (lesson 2 in
    R3), the wet-weather change is refused too, naming lesson 2"""
    rows = [dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1)]
    both = [ch(1, R3), ch_rain(1, [R3])]
    for order in (both, both[::-1]):
        ir, iw = (0, 1) if "room" in order[0] else (1, 0)
        for save in (False, True):
            fresh(rows); r = draft.rooms(order, save=save)
            assert r["made"] == [ir] and r["refused"] == [dict(i=iw, why=INUSE.format(R3), said=INUSE.format(R3), then="")], (order, save, r)
        assert (room_of(1), rain_of(1)) == (R3, R1) and alone_rain(1, [R3])["why"] == INUSE.format(R3) and two_uses() == []
        fresh(rows + [lesson(2, THREE[1], R3, subject=SUBJ2, teachers=[TEACHERS[1]])]); r = draft.rooms(order)
        assert r["made"] == [] and sorted((x["i"], x["why"], x["said"]) for x in r["refused"]) == sorted([(ir, INUSE.format(R3), f"{R3} holds {W(2)} then."), (iw, INUSE.format(R3), f"{R3} holds {W(2)} then.")]), (order, r)

def test_a_wet_weather_room_for_two_with_a_lesson_in_it_is_refused():
    """a room that takes two lessons at once (the Field) with one lesson in it takes no wet-weather use beside it: refused, naming the lesson, as alone"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], "Field", subject=SUBJ2, teachers=[TEACHERS[1]])])
    assert draft._now()[0]["room_cap"].get("Field", 1) > 1
    for save in (False, True):
        r = draft.rooms([ch_rain(1, ["Field"])], save=save)
        assert r["made"] == [] and r["refused"] == [dict(i=0, why=INUSE.format("Field"), said=f"Field holds {W(2)} then.", then=WET.format("Field"))], r
    assert alone_rain(1, ["Field"])["why"] == INUSE.format("Field") and rain_of(1) == R1

def test_a_list_with_tbc_comes_back_exactly_after_undo():
    """a two-class row "R1, TBC" changed to [R2, TBC] keeps TBC where it was, and Undo brings back exactly "R1, TBC\""""
    fresh([dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=THREE[:2], subject=SUBJ, teachers=[TEACHERS[0]], room=R0, rain=f"{R1}, TBC")]); n = len(stored())
    r = draft.rooms([ch_rain(1, [R2, "TBC"])], save=True); assert r["made"] == [0] and rain_of(1) == f"{R2}, TBC", r
    assert stored()[-1]["text"] == f"{W(1)} on {when_of(1)}: wet-weather room {R2}, TBC, not {R1}, TBC.", stored()[-1]["text"]
    draft.undo(); assert len(stored()) == n and rain_of(1) == f"{R1}, TBC"

def test_a_held_wet_weather_row_stays_and_blocks():
    """lesson 2 sent into R1, lesson 1's wet-weather room, while lesson 1's wet weather goes to R2, which lesson 3 holds: both refused; lesson 2 is told
    lesson 1 stays there because its own change in this list is refused"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]]), lesson(3, THREE[2], R2, teachers=[TEACHERS[2]])])
    for order in ([ch(2, R1), ch_rain(1, [R2])], [ch_rain(1, [R2]), ch(2, R1)]):
        r = draft.rooms(order); i2, i1 = (0, 1) if "room" in order[0] else (1, 0)
        assert r["made"] == [] and sorted(r["refused"], key=lambda x: x["i"]) == sorted([
            dict(i=i2, why=INUSE.format(R1), said=f"{R1} is the wet-weather room of {W(1)} then (on a dry day it is in {R0}){STAYS}", then=WET.format(R1),
                 wet=dict(id=1, group="Entire Class", rain=[R1], at=0, free=[v for v in venues() if v not in (R0, R1, R2, R4)])),
            dict(i=i1, why=INUSE.format(R2), said=f"{R2} holds {W(3)} then.", then=WET.format(R2))], key=lambda x: x["i"]), (order, r)

def test_a_wet_weather_room_moved_there_by_a_waiting_change():
    """lesson 1's wet weather goes to R2 (made); lesson 2 sent to R2 too is told it was moved there by a change waiting in this list; after a Save, as it is.
    Its way out is lesson 1's row as the list leaves it (rain [R2]), on the timetable the Save leaves: R1, which lesson 1 leaves, is free"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]])])
    wet = dict(id=1, group="Entire Class", rain=[R2], at=0, free=[v for v in venues() if v not in (R0, R2, R4)])
    r = draft.rooms([ch_rain(1, [R2]), ch(2, R2)])
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} is the wet-weather room of {W(1)} then (on a dry day it is in {R0}), moved there by a change waiting in this list.",
                                                      then="If it goes here anyway, it is saved now and that waiting change cannot go there.", wet=wet)], r
    r = draft.rooms([ch_rain(1, [R2]), ch(2, R2)], save=True)
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} is the wet-weather room of {W(1)} then (on a dry day it is in {R0}).", then=WET.format(R2), wet=wet)], r
    assert rain_of(1) == R2 and two_uses() == []

MOVED_THEN = "If it goes here anyway, it is saved now and that waiting change cannot go there."

def test_a_wet_weather_change_into_a_room_a_waiting_change_moves_a_lesson_into():
    """lesson 2 sent to R2 (made), then lesson 1's wet weather sent to R2 too: alone it is free, so the wet sentence would be untrue; it is told the
    waiting change moved lesson 2 there and what going there anyway does. After a Save the room change is written: as it is (no "waiting")"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]])])
    assert alone_rain(1, [R2])["state"] != "no"
    r = draft.rooms([ch(2, R2), ch_rain(1, [R2])])
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} holds {W(2)} then, moved there by a change waiting in this list.", then=MOVED_THEN)], r
    r = draft.rooms([ch(2, R2), ch_rain(1, [R2])], save=True)
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} holds {W(2)} then.", then=WET.format(R2))], r
    assert room_of(2) == R2 and rain_of(1) == R1 and two_uses() == []

def test_two_wet_weather_changes_into_one_room():
    """lesson 1's and lesson 2's wet weather both sent to R2: the first is made, the second told the first was moved there by a change waiting in this
    list (with lesson 1's way out); after a Save, as it is"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), dict(lesson(2, THREE[1], R4, subject=SUBJ2, teachers=[TEACHERS[1]]), rain=R5)])
    assert alone_rain(2, [R2])["state"] != "no"
    wet = dict(id=1, group="Entire Class", rain=[R2], at=0, free=[v for v in venues() if v not in (R0, R2, R4, R5)])
    r = draft.rooms([ch_rain(1, [R2]), ch_rain(2, [R2])])
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} is the wet-weather room of {W(1)} then (on a dry day it is in {R0}), moved there by a change waiting in this list.",
                                                      then=MOVED_THEN, wet=wet)], r
    r = draft.rooms([ch_rain(1, [R2]), ch_rain(2, [R2])], save=True)
    assert r["made"] == [0] and r["refused"] == [dict(i=1, why=INUSE.format(R2), said=f"{R2} is the wet-weather room of {W(1)} then (on a dry day it is in {R0}).", then=WET.format(R2), wet=wet)], r
    assert (rain_of(1), rain_of(2)) == (R2, R5) and two_uses() == []

def test_a_wet_weather_change_is_forced_only_with_its_why():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])]); n = len(stored())
    why = draft.rooms([ch_rain(1, [R2])])["refused"][0]["why"]; assert why == INUSE.format(R2)
    body = dict(kind="rain", id=1, group="Entire Class", rain=[R2], force=True)
    r = c.post("/api/draft/fix", json=dict(body, why="Something else.")); assert r.status_code == 400 and r.get_json() == {"error": why}, r.get_json()
    r = c.post("/api/draft/fix", json=dict(body, force=False, why=why)); assert r.status_code == 400 and r.get_json() == {"error": why}
    assert len(stored()) == n and rain_of(1) == R1
    r = c.post("/api/draft/fix", json=dict(body, why=why)); assert r.status_code == 200, r.get_json()
    assert rain_of(1) == R2 and len(stored()) == n + 1 and stored()[-1]["kind"] == "rain" and "force" not in stored()[-1] and "why" not in stored()[-1]
    r = c.post("/api/draft/fix", json=dict(body, why=why)); assert r.status_code == 400 and r.get_json() == {"error": draft.NOTHING}   # its own list now
    r = c.post("/api/draft/fix", json=dict(kind="rain", id=1, group="Entire Class", rain=[R3])); assert r.status_code == 200 and rain_of(1) == R3   # free: made without force

def test_a_wet_weather_room_through_a_combined_venue():
    def f(lesson):
        X = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of"))
        Y = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2, X) and not v.get("made_of"))
        fresh([lesson(1, 0, PAIR), dict(lesson(2, 1, X), rain=Y)])
        r = draft.rooms([ch_rain(2, [S1])])
        assert r["refused"] == [dict(i=0, why=INUSE.format(S1), said=f"{S1} is part of {PAIR}, which holds {W(1)} then.", then=WET.format(S1))], r
        assert r["refused"][0]["why"] == alone_rain(2, [S1])["why"]
        fresh([dict(lesson(1, 0, X), rain=S2), dict(lesson(2, 1, Y), rain=X)])   # a wet-weather room into the pair while one of its rooms is another's
        r = draft.rooms([ch_rain(2, [PAIR])]); cls = next(x for x in lessons() if x["id"] == 1)["classes"][0]
        assert r["refused"] == [dict(i=0, why=INUSE.format(PAIR), said=f"{PAIR} takes in {S2}, the wet-weather room of {W(1)} then (on a dry day it is in {X}).", then=WET.format(PAIR),
                                     wet=dict(id=1, group="Entire Class", rain=[S2], at=0, free=homes_first([v for v in venues() if v not in (S1, S2, PAIR, X, Y)], home(cls))))], r
    with_pair(f)

def test_a_band_row_into_its_own_groups_wet_weather_room():
    """a band's G1 has R3 as its wet-weather room: its G2 sent into R3 would share it on a wet day, so it is refused, alone and in a list; G1's wet weather moved
    to G2's room in the same list (a trade inside the lesson) is made"""
    band = [dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room="Field", rain=R3, **BAND),
            dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ2, group="G2", teachers=[TEACHERS[3]], room=R4, **BAND)]
    fresh(band)
    j = alone(3, R3, "G2"); assert j["state"] == "no" and j["why"] == INUSE.format(R3), j
    r = draft.rooms([ch(3, R3, "G2")])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R3), said=f"{R3} is the wet-weather room of group G1 of this same lesson then (on a dry day it is in Field).", then=WET.format(R3))], r
    assert alone_rain(3, [R4], "G1")["why"] == INUSE.format(R4)   # and the other way: G2's room as G1's wet-weather room, named as this same lesson's
    r = draft.rooms([ch_rain(3, [R4], "G1")])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R4), said=f"{R4} holds group G2 of this same lesson then.", then=WET.format(R4))], r
    fresh([band[0], dict(band[1], rain=R5)])   # G1's wet weather into G2's wet-weather room
    r = draft.rooms([ch_rain(3, [R5], "G1")])
    assert r["refused"] == [dict(i=0, why=INUSE.format(R5), said=f"{R5} is the wet-weather room of group G2 of this same lesson then (on a dry day it is in {R4}).", then=WET.format(R5))], r
    fresh(band)
    r = draft.rooms([ch(3, R3, "G2"), ch_rain(3, [R4], "G1")], save=True); assert r["made"] == [0, 1] and r["refused"] == [], r
    assert (room_of(3, "G2"), rain_of(3, "G1")) == (R3, R4) and two_uses() == []

def test_a_wet_weather_change_of_a_lesson_not_placed():
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])])
    draft.fix(dict(kind="lift", id=1)); n = len(stored())
    r = draft.rooms([ch_rain(1, [R2])], save=True); assert r["made"] == [0] and len(stored()) == n + 1, r   # no time to be in use
    assert stored()[-1]["text"] == f"{fixes_mod.what(draft._now()[2]['pool'][0])} (not placed): wet-weather room {R2}, not {R1}.", stored()[-1]["text"]

def test_two_fixes_with_a_wet_weather_change_leave_the_draft_as_it_was():
    """a preview of two fixes (helper.chain on shallow copies) copies the row a wet-weather change changes, so the draft itself is not touched"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])])
    r = draft.preview([dict(kind="rain", id=1, group="Entire Class", rain=[R3]), dict(kind="room", id=2, group="Entire Class", room=R1)])
    assert r["state"] == "ok" and len(r["texts"]) == 2, r
    assert rain_of(1) == R1 and room_of(2) == R2
    one = draft.preview([dict(kind="rain", id=1, group="Entire Class", rain=[R3])])   # one fix: the row is marked changed
    assert one["state"] == "ok" and [x["mark"] for g in one["classes"] for x in g["lessons"] if x["id"] == 1] == ["changed"], one

# ------------------------------------------------------------------------------------------------ the Lesson tab's choices agree with the judge; a refusal's way out (wet)
def venues(): return [str(v["room"]) for v in SPEC["venues"]]
def home(cls): return str(draft._now()[0]["class_ix"].get(cls, {}).get("home") or "")
def by_room(rows): return {r["room"]: r for r in rows}
def homes_first(rooms, h):
    """rooms (in the setup's order) with the room h first when it is one of them"""
    return ([h] if h in rooms else []) + [r for r in rooms if r != h]

def agrees(i, group="Entire Class"):
    """draft.lesson of the row: a room is free exactly when a room change of the row alone is not refused for the room, and said is the Rooms list's; a
    wet-weather room (rains) is free exactly when a wet-weather change of the row to it alone is not refused, and said is the Rooms list's -> the lesson"""
    j = draft.lesson(i, group); x = next(y for y in lessons() if y["id"] == i and y["group"] == group)
    for r in j["rooms"]:
        a = alone(i, r["room"], group); assert r["free"] == (a["why"] != INUSE.format(r["room"])), (r, a)
        if not r["free"]: assert r["said"] == draft.rooms([ch(i, r["room"], group)])["refused"][0]["said"], (r, draft.rooms([ch(i, r["room"], group)]))
    for r in j["rains"]:
        a = alone_rain(i, [r["room"]], group); assert r["free"] == (a["state"] != "no"), (r, a)
        if not r["free"]: assert r["said"] == draft.rooms([ch_rain(i, [r["room"]], group)])["refused"][0]["said"], r
    assert j["rain"] == fixes_mod._split_list(x["rain"]), j["rain"]
    return j

def test_the_lesson_tab_offers_as_free_only_what_the_judge_takes():
    """the three rooms the judge refuses for a band row because of its own lesson's other row, which the Lesson tab used to offer as free (then the save was
    refused with a bare sentence): that row's room, its wet-weather room, and a single room of a combined venue it is in. Each is in use on the tab, holding
    and said naming that row as this same lesson's, said as the Rooms list says it, and draft.fix refuses it with the judge's why. A band's G1 is in R0 with
    wet-weather room R3, its G2 in R4, lesson 4 in R5; the wet-weather rooms (rains) agree with the judge too"""
    band = [dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[0]], subject=SUBJ, group="G1", teachers=[TEACHERS[2]], room=R0, rain=R3, **BAND),
            dict(id=3, day=DAYS[0], p=L1, n=1, classes=[CLASSES[1]], subject=SUBJ2, group="G2", teachers=[TEACHERS[3]], room=R4, **BAND),
            lesson(4, THREE[2], R5, subject=SUBJ2, teachers=[TEACHERS[0]])]
    fresh(band)
    R = by_room(agrees(3, "G1")["rooms"])   # 1. into its other row's room
    assert R[R4] == dict(R[R4], free=False, holding="group G2 of this same lesson", said=f"{R4} holds group G2 of this same lesson then."), R[R4]
    raises(ValueError, lambda: draft.fix(dict(kind="room", id=3, group="G1", room=R4)), INUSE.format(R4))
    R = by_room(agrees(3, "G2")["rooms"])   # 2. into its other row's wet-weather room
    assert R[R3] == dict(R[R3], free=False, holding="group G1 of this same lesson", said=f"{R3} is the wet-weather room of group G1 of this same lesson then (on a dry day it is in {R0})."), R[R3]
    raises(ValueError, lambda: draft.fix(dict(kind="room", id=3, group="G2", room=R3)), INUSE.format(R3))
    assert not R[R5]["free"] and R[R5]["holding"] == W(4) and R[R4]["free"] and R[R1]["free"]   # another lesson's room; its own room; a free one
    fresh([dict(band[0], room="Field"), band[1]]); assert by_room(agrees(3, "G2")["rooms"])["Field"]["free"]   # G1's room for two takes G2 too
    H = by_room(agrees(3, "G1")["rains"])
    assert H[R4] == dict(room=R4, free=False, holding="group G2 of this same lesson", said=f"{R4} holds group G2 of this same lesson then."), H[R4]
    assert H[R3]["free"] and not H["Field"]["free"] and H["Field"]["holding"] == H["Field"]["said"] == INUSE.format("Field") and H[R0]["free"]   # its own wet-weather room; its own room
    def f(lesson):   # 3. into a single room of the combined venue its other row is in
        X = next(v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of"))
        g1 = dict(lesson(3, 0, PAIR), group="G1", block=f"{lesson(3, 0)['level']} Band A"); g2 = dict(lesson(3, 1, X), group="G2", block=g1["block"])
        fresh([g1, g2]); R = by_room(agrees(3, "G2")["rooms"])
        assert R[S1] == dict(R[S1], free=False, holding="group G1 of this same lesson", said=f"{S1} is part of {PAIR}, which holds group G1 of this same lesson then."), R[S1]
        assert not R[S2]["free"] and not R[PAIR]["free"]
        raises(ValueError, lambda: draft.fix(dict(kind="room", id=3, group="G2", room=S1)), INUSE.format(S1))
    with_pair(f)

def test_a_row_saved_with_no_wet_weather_room_can_have_one_again():
    """rainable: a row that has wet-weather rooms now or had them in the uploaded timetable. Lesson 1 had R1: saved with none it stays rainable, on the board
    (placed and in Not placed) and on the Lesson tab, whose rains agree with the judge, and it can be given a room again. Lesson 2 never had one: not rainable,
    no rains (giving one to a lesson that never had one is not offered)"""
    fresh([dict(lesson(1, THREE[0], R0, teachers=[TEACHERS[0]]), rain=R1), lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])])
    def row(i): return next(r for x in draft.board()["cards"] + draft.board()["unplaced"] if x["id"] == i for r in x["rows"])
    assert (row(1)["rain"], row(1)["rainable"], row(2)["rain"], row(2)["rainable"]) == ([R1], True, [], False)
    j = draft.lesson(1); assert j["rainable"] is True and len(j["rains"]) == len(venues())
    r = draft.rooms([ch_rain(1, [])], save=True); assert r["made"] == [0] and rain_of(1) == "", r
    assert (row(1)["rain"], row(1)["rainable"]) == ([], True)
    j = agrees(1); assert (j["rain"], j["rainable"]) == ([], True) and sorted(by_room(j["rains"])) == sorted(venues()), j
    assert j["rains"][0]["room"] == home(THREE[0]) and by_room(j["rains"])[R2]["free"] is False and by_room(j["rains"])[R3]["free"] is True   # its home room first; lesson 2's room in use
    j = draft.lesson(2); assert (j["rain"], j["rainable"], j["rains"]) == ([], False, []), j
    r = draft.rooms([ch_rain(1, [R3])], save=True); assert r["made"] == [0] and rain_of(1) == R3, r   # given a room again, as the page sends it: [room]
    draft.undo(); assert rain_of(1) == "" and row(1)["rainable"] is True
    draft.fix(dict(kind="lift", id=1)); assert (row(1)["rain"], row(1)["rainable"]) == ([], True) and draft.lesson(1)["rainable"] is True   # waiting in Not placed

def test_a_refusal_by_a_wet_weather_use_offers_a_way_out():
    """B sent into R1, A's wet-weather room: the refusal carries wet, A's row, its list (TBC kept), which entry is in the way, and the rooms free for that
    entry then on the timetable the Save leaves: never the room B wants, nor one in use then (A's own room, B's), A's class's home room first when free, then
    the setup's order. Each is a way out: B into R1 with A's wet weather there is made. A refusal by a lesson in the room has none"""
    A = dict(lesson(1, THREE[0], R3, teachers=[TEACHERS[0]]), rain=R1); B = lesson(2, THREE[1], R2, subject=SUBJ2, teachers=[TEACHERS[1]])
    fresh([A, B]); assert home(THREE[0]) == R0
    want = [R0] + [v for v in venues() if v not in (R0, R1, R2, R3)]
    for save in (False, True):
        r = draft.rooms([ch(2, R1)], save=save)
        assert r["refused"] == [dict(i=0, why=INUSE.format(R1), said=f"{R1} is the wet-weather room of {W(1)} then (on a dry day it is in {R3}).", then=WET.format(R1),
                                     wet=dict(id=1, group="Entire Class", rain=[R1], at=0, free=want))], r
    for h in want:
        r = draft.rooms([ch(2, R1), ch_rain(1, [h])]); assert r == dict(made=[0, 1], refused=[], same=[]), (h, r)
    fresh([A, B, lesson(3, THREE[2], R0, teachers=[TEACHERS[2]])])   # a lesson in A's home room: it is not offered
    assert draft.rooms([ch(2, R1)])["refused"][0]["wet"]["free"] == want[1:]
    r = draft.rooms([ch(2, R3)]); assert r["refused"] == [dict(i=0, why=INUSE.format(R3), said=f"{R3} holds {W(1)} then.", then=BOTH.format(R3))], r   # a lesson in the room
    two = dict(A, classes=[THREE[0], THREE[2]], rain=f"TBC, {R1}"); fresh([two, dict(B, room=R4)]); assert home(THREE[2]) == R2   # the second class's entry: at 1
    wet = draft.rooms([ch(2, R1)])["refused"][0]["wet"]
    assert wet == dict(id=1, group="Entire Class", rain=["TBC", R1], at=1, free=[R2] + [v for v in venues() if v not in (R1, R2, R3, R4)]), wet
    r = draft.rooms([ch(2, R1), ch_rain(1, ["TBC", R2])], save=True); assert r["made"] == [0, 1] and rain_of(1) == f"TBC, {R2}" and room_of(2) == R1, r

def test_the_way_out_through_a_combined_venue():
    """A's wet-weather rooms are Y and the pair (a two-class row); B sent into S1: the second entry is in the way (at 1), and its way out offers neither S1
    nor the pair (each would still be in the way), nor Y (A's first entry), A's room or B's; S2 is free"""
    def f(lesson):
        X, Y, Z = [v["room"] for v in SPEC["venues"] if v["room"] not in (PAIR, S1, S2) and not v.get("made_of")][:3]
        a = lesson(1, 0, X); a = dict(a, classes=a["classes"] + lesson(9, 2)["classes"], rain=f"{Y}, {PAIR}")
        fresh([a, lesson(2, 1, Z)]); cls = a["classes"][1]
        r = draft.rooms([ch(2, S1)])
        assert [(x["said"], x["then"]) for x in r["refused"]] == [(f"{S1} is part of {PAIR}, the wet-weather room of {W(1)} then (on a dry day it is in {X}).", WET.format(S1))], r
        wet = r["refused"][0]["wet"]
        assert wet == dict(id=1, group="Entire Class", rain=[Y, PAIR], at=1, free=homes_first([v for v in venues() if v not in (S1, PAIR, X, Y, Z)], home(cls))), wet
        assert S2 in wet["free"] and draft.rooms([ch(2, S1), ch_rain(1, [Y, S2])])["made"] == [0, 1]
    with_pair(f)

for name, f in list(globals().items()):
    if name.startswith("test_"): ran(f)
print(f"test_rooms: {COUNT} passed")
