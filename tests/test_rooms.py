"""Plain-assert tests for the Rooms list route (many room changes judged and saved at once): .venv/bin/python tests/test_rooms.py"""
import io, os, secrets, sys, tempfile, time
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

def test_a_combined_venue_is_busy_in_its_rooms():
    from ttgen.samples import secondary
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    PAIR, S1, S2 = "D&T Studio 1&2", "D&T Studio 1", "D&T Studio 2"
    sp = secondary()
    for v in sp["venues"]:
        if v["room"] in (S1, S2): v["capacity"] = 20
    sp["venues"].append(dict(room=PAIR, kind="d&t studio", capacity=40, made_of=[S1, S2]))
    global SPEC
    old = SPEC
    try:
        assert c.put("/api/setup", json=sp).status_code == 200
        SPEC = c.get("/api/setup").get_json()["spec"]
        lv = SPEC["classes"][0]["level"]; cls = [x["class"] for x in SPEC["classes"] if x["level"] == lv][:2]
        day = list(SPEC["day_structure"][lv])[0]; p = SPEC["day_structure"][lv][day].index("L")
        ts = [x["name"] for x in SPEC["teachers"]][:2]; sub = [x["subject"] for x in SPEC["subjects"]][:2]
        rows = [dict(id=1, day=day, p=p, n=1, level=lv, classes=[cls[0]], subject=sub[0], teachers=[ts[0]], room=S1),
                dict(id=2, day=day, p=p, n=1, level=lv, classes=[cls[1]], subject=sub[1], teachers=[ts[1]])]
        fresh(rows)
        r = draft.rooms([ch(2, PAIR)], save=True)
        assert r["made"] == [] and len(r["refused"]) == 1 and r["refused"][0]["i"] == 0 and r["refused"][0]["why"].startswith(PAIR), r
        assert room_of(2) == ""
    finally:
        SPEC = old; assert c.put("/api/setup", json=A.sample("primary")).status_code == 200

for name, f in list(globals().items()):
    if name.startswith("test_"): ran(f)
print(f"test_rooms: {COUNT} passed")
