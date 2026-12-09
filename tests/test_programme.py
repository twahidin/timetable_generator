"""Plain-assert tests for the event programme: .venv/bin/python tests/test_programme.py
`--write` writes tests/one_block_snapshot.json (what one-block events, exams and tests give) instead of comparing."""
import contextlib, json, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4),
                  TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402
import old_events; old_events.install(A)   # a new event is a special timetable now: the old event tests put back the route that made one
from exams import fake as F, days as D, schedules as SC, approval as AP  # noqa: E402
from exams import events as EV, relief_links as RL  # noqa: E402
import exams.published as PB  # noqa: E402
from exams import programme as P, review as RV  # noqa: E402
from datetime import date  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

SNAPSHOT = os.path.join(ROOT, "tests", "one_block_snapshot.json")
NOW = "2026-10-01T09:00:00"
GRACE = "Ms Grace Yeo"

@contextlib.contextmanager
def published(pub):
    old = store.published; store.published = lambda: pub
    try: yield
    finally: store.published = old

@contextlib.contextmanager
def counted_ids():
    """secrets.token_hex answers 1, 2, 3 ... while the snapshot is built, so its ids are the same every run"""
    old, n = secrets.token_hex, [0]
    def fake(k=None):
        n[0] += 1
        return "%0*x" % ((k or 16) * 2, n[0])
    secrets.token_hex = fake
    try: yield
    finally: secrets.token_hex = old

def _ev(**kw):
    e = SC.new_event("Sec 3 Learning Journey", ["Sec 3"], [], "2026-10-05", "2026-10-05", "Ms Aisha Rahman", "Ms Aisha Rahman")
    e["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "07:40", "to": "10:40"})}
    e["where"] = "Off site (museum)"
    e["going"] = ["Ms Aisha Rahman", "Ms Grace Yeo", "Mr Hafiz Rahman"]
    e["duties"] = [dict(duty="Bus marshal", who="Mr Hafiz Rahman", time="07:45")]
    e.update(kw)
    e["id"] = "ev1"
    return e

def _ev_ok(m, **kw):
    e = _ev(**kw)
    AP.send(e, m, "Ms Aisha Rahman", NOW, False, [])
    AP.approve(e, "Timetable committee", NOW)
    return e

def _block_answers(pub, e, m):
    """what the event gives on every page that reads it"""
    cal = F.CAL
    return dict(on_dates=EV.on_dates(pub, cal, e), going=EV.going(pub, cal, e, []), lesson_lists=EV.lesson_lists(pub, cal, e),
                freed=EV.freed(pub, cal, e, []), flags=EV.flags(pub, cal, e), cuts=EV.cuts(pub, cal, e), who_free=EV.who_free(pub, cal, e, []),
                send_errors=EV.send_errors(pub, cal, e, [], []), public=sorted(AP.public(e)), fp=AP.fp(e),
                busies=SC.busies([AP.as_schedule(e)], m) if e.get("approved") else None)

def _snapshot():
    """the answers of one-block events, exams and common tests today, as plain JSON (ids fixed, day_view/merged_view windows kept
    as class names only: the shape of `window` changes on purpose with the programme)"""
    with counted_ids():
        pub = F.sample_pub(); m = pub["model"]
        out = {}
        with published(pub):
            one = _ev_ok(m, venues=["LT1&2", "Hall"])
            out["one_block"] = _block_answers(pub, one, m)
            out["one_block"]["review"] = EV.review(pub, F.CAL, _send(m, _ev(venues=["LT1&2", "Hall"])), [], [])
            cut = _ev(days={"2026-10-05": dict(whole=False, **{"from": "07:40", "to": "08:00"})})
            out["one_block"]["cuts_0740_0800"] = EV.cuts(pub, F.CAL, cut)
            out["one_block"]["on_dates_no_date"] = EV.on_dates(pub, F.CAL, _ev(start="2026-10-12", end="2026-10-12", days={}))
            edited = _ev_ok(m)
            edited.update(where="Science Centre", venues=["Hall"], going=["Ms Aisha Rahman", "Mr Hafiz Rahman", "Mr Daniel Koh"], duties=[])
            out["one_block"]["changes_after_edit"] = AP.changes(edited, m)
            edited_time = _ev_ok(m); edited_time["days"]["2026-10-05"]["to"] = "11:00"
            out["one_block"]["changes_after_time"] = AP.changes(edited_time, m)

            day = dict(levels=None, whole=False, **{"from": "07:40", "to": "10:40"})
            two = _ev_ok(m, end="2026-10-06", going=["Ms Grace Yeo", "Mr Ivan Lee"], days={"2026-10-05": day, "2026-10-06": dict(day)})
            two["id"] = "ev2"
            out["two_dates"] = _block_answers(pub, two, m)

            ex = F.approved_exam(pub)
            ex["id"] = "ex1"
            ex_copy = AP.as_schedule(ex); ev_copy = AP.as_schedule(one)
            ev_copy2 = AP.as_schedule(_ev_ok(m)); ev_copy2["id"] = "ev1"
            out["exam"] = dict(
                day_full=PB.day(pub, F.CAL, [ex_copy], "2026-10-05", True),
                day_only=PB.day(pub, F.CAL, [ex_copy], "2026-10-05", False, only=GRACE),
                my_duties=PB.my_duties(pub, F.CAL, [ex_copy], GRACE, date(2026, 10, 1)),
                my_exams=PB.my_exams(pub, F.CAL, [ex_copy], "3A-01", date(2026, 10, 1)),
                listing=PB.listing(pub, [ex_copy, ev_copy], date(2026, 10, 1), True, F.CAL))
            out["exam_busies"] = SC.busies([ex_copy], m)

            ct = AP.as_schedule(_common_test(pub))
            out["common_test"] = dict(
                busies=SC.busies([ct], m), day=PB.day(pub, F.CAL, [ct], "2026-10-05", True),
                my_duties={n: PB.my_duties(pub, F.CAL, [ct], n, date(2026, 10, 1)) for n in ("Ms Chloe Tan", "Ms Aisha Rahman", GRACE)},
                day_view=dict(D.day_view(pub, F.CAL, ct, "2026-10-05"), window=sorted(D.day_view(pub, F.CAL, ct, "2026-10-05")["window"])))

            both = [ex_copy, ev_copy]
            def view_sans_window(v):
                v = dict(v); v["window"] = sorted(v["window"]); return v
            out["views"] = dict(day_exam=view_sans_window(D.day_view(pub, F.CAL, ex_copy, "2026-10-05")),
                                day_event=view_sans_window(D.day_view(pub, F.CAL, ev_copy, "2026-10-05")),
                                merged=dict(D.merged_view(pub, F.CAL, both, "2026-10-05")))
            links = RL.Links(pub, F.CAL, both)
            names = [x["name"] for x in m["teachers"]]
            out["relief"] = dict(
                busy={n: [links.busy(n, "2026-10-05", p, 1) for p in range(26)] for n in names},
                stopped=[dict(row=i, key=k, stopped=links.stopped(dict(date="2026-10-05", key=k, p=L["p"], n=L.get("n") or 1, classes=L["classes"])))
                         for i, L in enumerate(m["lessons"]) if L["d"] == 0 for k in [RL.key_of(m, i, "2026-10-05", "Odd Mon")]])
    return json.loads(json.dumps(out, sort_keys=True, default=str))

def _common_test(pub):
    """a made and approved Sec 3 common test on 2026-10-05: one Mathematics paper at 07:50, lesson teachers supervise, home rooms"""
    from exams import make, settings
    paper = dict(id=secrets.token_hex(3), level="Sec 3", subject="Mathematics", paper="Paper 1", minutes=30, date="2026-10-05", start="07:50",
                 who="groups", students=[], together="")
    s = SC.new("test", "Sec 3 Mathematics Test", ["Sec 3"], "2026-10-05", "2026-10-06", GRACE, pub=pub)
    s.update(papers=[paper], levels=["Sec 3"], access=[], supervision="lesson", days={"2026-10-05": dict(levels=["Sec 3"], whole=True)})
    s["seating"]["home_rooms"] = True
    x = settings.defaults()
    full = {"3-01": (40, 6, 7, False, False), "3-02": (40, 6, 7, False, False), "4-01": (40, 6, 7, False, False), "Hall": (240, 24, 10, True, False)}
    x["rooms"] = {n: dict(seats=v[0], rows=v[1], cols=v[2], hall=v[3], access=v[4], note="") for n, v in full.items()}
    s = make.make(pub, F.CAL, s, x, only=None, elsewhere=[])
    AP.send(s, pub["model"], GRACE, NOW, False, [])
    AP.approve(s, "Timetable committee", NOW)
    s["id"] = "ct1"
    return s

def _send(m, e):
    AP.send(e, m, "Ms Aisha Rahman", NOW, False, [])
    return e

def _one_block_fp():
    with counted_ids():
        m = F.sample_pub()["model"]
        return AP.fp(_ev_ok(m, venues=["LT1&2", "Hall"]))

ONE_BLOCK_FP = "3c3b7363bb0534a9"

if __name__ == "__main__" and "--write" in sys.argv:
    with open(SNAPSHOT, "w") as f: json.dump(_snapshot(), f, sort_keys=True, indent=1); f.write("\n")
    print("wrote", SNAPSHOT, "fp", _one_block_fp())
    sys.exit(0)

@t
def one_block_answers_unchanged():
    got = _snapshot()
    with open(SNAPSHOT) as f: want = json.load(f)
    for k in want: assert got[k] == want[k], "changed: " + k
    assert got == want
    assert _one_block_fp() == ONE_BLOCK_FP, _one_block_fp()

def _sched(**kw):
    s = dict(levels=["Sec 3"], classes=[], start="2026-10-05", end="2026-10-06", days={})
    s.update(kw)
    return s

SEC3 = {"2026-10-05": dict(levels=["Sec 3"], whole=True)}

@t
def spans_are_lists():
    m = F.sample_pub()["model"]
    b = D.bounds(m)
    want = {"3A": [(460, 980)], "3B": [(460, 980)]}
    assert D.spans(_sched(days=SEC3), "2026-10-05", m, b) == want
    assert D.stop_spans(_sched(days=SEC3), "2026-10-05", m, b) == want
    assert D.spans(_sched(days=SEC3), "2026-10-07", m, b) == {}
    assert D.day_view(F.sample_pub(), F.CAL, _sched(days=SEC3), "2026-10-05")["window"] == want
    assert not hasattr(D, "_windows")

def _row(id, a, b, what, for_, rooms=(), place="", own_rooms=False, leaders=(), form_teachers=False):
    return dict(id=id, **{"from": a, "to": b}, what=what, **{"for": for_}, rooms=list(rooms), place=place, own_rooms=own_rooms,
                leaders=list(leaders), form_teachers=form_teachers)

def _prog(**kw):
    e = SC.new_event("Sec 3 Orientation", ["Sec 3", "Sec 4"], [], "2026-10-05", "2026-10-06", "Ms Aisha Rahman", "Ms Aisha Rahman")
    e.update(runs="programme", going=["Ms Aisha Rahman", "Ms Chloe Tan"], programme={"2026-10-05": [
        _row("r1", "07:30", "08:00", "Opening assembly", {"all": True}, rooms=["Hall"], leaders=["Mr Hafiz Rahman"]),
        _row("r2", "08:00", "09:50", "Form time", {"levels": ["Sec 3"]}, own_rooms=True, form_teachers=True),
        _row("r3", "10:00", "10:40", "School tour", {"classes": ["3A"]}, place="Around the school", leaders=["Mr Daniel Koh"]),
        _row("r4", "10:00", "11:00", "Library visit", {"classes": ["3B"]}, rooms=["LT1"], leaders=["Ms Grace Yeo"])]})
    e.update(kw)
    return e

@t
def programme_spans_and_hours():
    m = F.sample_pub()["model"]; b = D.bounds(m); e = _prog()
    assert P.class_spans(e, "2026-10-05", m) == {"3A": [(450, 590), (600, 640)], "3B": [(450, 590), (600, 660)], "4A": [(450, 480)]}
    assert P.stop_spans(e, "2026-10-05", m, b) == {"3A": [(450, 640)], "3B": [(450, 660)], "4A": [(450, 480)]}
    assert D.spans(e, "2026-10-05", m, b) == P.class_spans(e, "2026-10-05", m)
    assert D.stop_spans(e, "2026-10-05", m, b) == P.stop_spans(e, "2026-10-05", m, b)
    assert P.hours(e, "2026-10-05") == (450, 660) and P.hours(e, "2026-10-06") is None
    assert D.spans(e, "2026-10-06", m, b) == {} and D.stop_spans(e, "2026-10-06", m, b) == {}
    assert D._window(e, "2026-10-05", b) == (450, 660) and D._window(e, "2026-10-06", b) == (b[0][0], b[-1][1])
    assert D._levels(e, "2026-10-05", m) == ["Sec 3", "Sec 4"] and D._levels(e, "2026-10-06", m) == []
    e["programme"]["2026-10-05"] = e["programme"]["2026-10-05"][1:3]
    assert D._levels(e, "2026-10-05", m) == ["Sec 3"]
    assert D.spans(_prog(), "2026-10-09", m, b) == {}
    # rows that overlap merge; a row touching the next merges
    o = _prog(programme={"2026-10-05": [_row("a", "08:00", "09:00", "A", {"all": True}), _row("b", "08:30", "09:30", "B", {"classes": ["3A"]})]})
    assert P.class_spans(o, "2026-10-05", m) == {"3A": [(480, 570)], "3B": [(480, 540)], "4A": [(480, 540)]}

@t
def programme_leaders_and_rooms():
    m = F.sample_pub()["model"]; e = _prog(); rows = {r["id"]: r for r in e["programme"]["2026-10-05"]}
    r2, r4 = rows["r2"], rows["r4"]
    assert P.leaders_on(r2, e, "2026-10-05", m) == ["Ms Aisha Rahman", "Ms Chloe Tan"]
    assert P.row_rooms(r2, e, m) == ["3-01", "3-02"] and P.row_classes(r2, e, m) == ["3A", "3B"]
    assert P.team_on(e, "2026-10-05") == ["Ms Aisha Rahman", "Ms Chloe Tan"]
    e["stand_ins"] = {"2026-10-05": {"Ms Chloe Tan": "Mr Ben Ong"}}
    assert P.team_on(e, "2026-10-05") == ["Ms Aisha Rahman", "Mr Ben Ong"]
    assert P.team_on(e, "2026-10-06") == ["Ms Aisha Rahman", "Ms Chloe Tan"]
    assert P.leaders_on(r2, e, "2026-10-05", m) == ["Ms Aisha Rahman", "Mr Ben Ong"]
    assert P.row_text(r4, e, m) == "Library visit 10:00–11:00 for 3B in LT1, led by Ms Grace Yeo"
    assert P.row_text(r4, e, m, with_what=False) == "10:00–11:00 for 3B in LT1, led by Ms Grace Yeo"
    assert P.row_text(r2, e, m) == "Form time 08:00–09:50 for Sec 3 in own classrooms, led by the form teachers"
    assert P.row_text(rows["r1"], e, m) == "Opening assembly 07:30–08:00 for everyone in Hall, led by Mr Hafiz Rahman"

def _bad(sentence, change, **kw):
    pub = F.sample_pub()
    e = _prog(**kw)
    change(e)
    try: SC._check(e, pub)
    except ValueError as x: assert str(x) == sentence, str(x)
    else: raise AssertionError("not refused: " + sentence)

@t
def programme_check_refuses_bad_rows():
    pub = F.sample_pub()
    day = lambda e: e["programme"]["2026-10-05"]
    SC._check(_prog(), pub)
    _bad("Give each activity a name.", lambda e: day(e)[0].update(what="  "))
    _bad("An activity name can be at most 80 characters.", lambda e: day(e)[0].update(what="x" * 81))
    _bad("Where can be at most 80 characters.", lambda e: day(e)[0].update(place="x" * 81))
    _bad("On Mon 5 Oct, Form time ends before it starts.", lambda e: day(e)[1].update(**{"from": "16:00", "to": "15:00"}))
    _bad("Programme times are between 06:00 and 20:00.", lambda e: day(e)[0].update(**{"from": "05:30"}))
    _bad("Programme times are between 06:00 and 20:00.", lambda e: day(e)[0].update(to="20:30"))
    _bad("A day can have at most 40 activities.", lambda e: day(e).extend(_row("x%d" % i, "16:00", "16:10", "Extra", {"all": True}) for i in range(37)))
    _bad("Wed 7 Oct is not a date of the event.", lambda e: e["programme"].update({"2026-10-07": [_row("z", "08:00", "09:00", "Z", {"all": True})]}))
    _bad("Sec 4 is not in this event.", lambda e: day(e).append(_row("rx", "12:00", "13:00", "X", {"levels": ["Sec 4"]})), levels=["Sec 3"])
    _bad("4A is not in this event.", lambda e: day(e).append(_row("rx", "12:00", "13:00", "X", {"classes": ["4A"]})), levels=["Sec 3"])
    _bad("Nowhere is not a room of the published timetable.", lambda e: day(e)[0].update(rooms=["Nowhere"]))
    _bad("Mr Nobody is not on the published timetable or the staff list.", lambda e: day(e)[0].update(leaders=["Mr Nobody"]))
    _bad(SC.EVENT_WRONG, lambda e: day(e)[0].update(**{"for": {"levels": []}}))
    _bad(SC.EVENT_WRONG, lambda e: day(e)[0].update(**{"from": "late"}))
    _bad(SC.EVENT_WRONG, lambda e: day(e)[0].update(own_rooms="yes"))
    _bad(SC.EVENT_WRONG, lambda e: e.update(runs="both"))
    _bad(SC.EVENT_WRONG, lambda e: e.update(programme=[]))
    _bad(SC.EVENT_WRONG, lambda e: e.update(stand_ins={"2026-10-05": {"a": 1}}))
    # while it runs as a block the rows are kept and only their shape is checked
    blk = _prog(runs="block", levels=["Sec 3"], classes=[])
    SC._check(blk, pub)
    assert blk["programme"]["2026-10-05"][0]["id"] == "r1" and len(blk["programme"]["2026-10-05"]) == 4
    # None kept from an old record is a block, never refused; rows are sorted and given the keys they lack
    e = _prog(runs=None, programme=None, stand_ins=None)
    SC._check(e, pub)
    assert (e["runs"], e["programme"], e["stand_ins"]) == ("block", {}, {})
    e = _prog(programme={"2026-10-05": [{"from": "09:00", "to": "10:00", "what": "B", "for": {"all": True}},
                                       {"from": "09:00", "to": "09:30", "what": "A", "for": {"all": True}, "leaders": None}]})
    SC._check(e, pub)
    rows = e["programme"]["2026-10-05"]
    assert [r["what"] for r in rows] == ["A", "B"] and all(len(r["id"]) == 6 and r["rooms"] == [] and r["place"] == "" for r in rows)

@t
def an_old_event_reads_as_one_block():
    pub = F.sample_pub()
    with counted_ids():
        e = _ev_ok(pub["model"])
    SC._check(e, pub)   # as saved before: the check empties an event's exam items, which the fp reads
    for k in ("runs", "programme", "stand_ins"): e.pop(k, None)
    before = AP.fp(e)
    SC._check(e, pub)
    assert (e["runs"], e["programme"], e["stand_ins"]) == ("block", {}, {})
    assert AP.fp(e) == before

_PUB = F.sample_pub()
_M = _PUB["model"]
_CAL = F.CAL

def _approved(e, id="p1"):
    return dict(e, id=id, status="approved")

@t
def programme_busies():
    got = SC.busies([_approved(_prog())], _M)
    base = dict(id="p1", name="Sec 3 Orientation", status="approved", date="2026-10-05", kind="event")
    want = [dict(base, start=450, end=660, room="", names=["Ms Aisha Rahman", "Ms Chloe Tan"], classes=[]),
            dict(base, start=450, end=480, room="", names=["Mr Hafiz Rahman"], classes=["3A", "3B", "4A"]),
            dict(base, start=450, end=480, room="Hall", names=[], classes=[]),
            dict(base, start=480, end=590, room="", names=[], classes=["3A", "3B"]),
            dict(base, start=480, end=590, room="3-01", names=[], classes=[]),
            dict(base, start=480, end=590, room="3-02", names=[], classes=[]),
            dict(base, start=600, end=640, room="", names=["Mr Daniel Koh"], classes=["3A"]),
            dict(base, start=600, end=660, room="", names=["Ms Grace Yeo"], classes=["3B"]),
            dict(base, start=600, end=660, room="LT1", names=[], classes=[])]
    assert got == want, got
    assert P.busy_spans(_prog(), "2026-10-05", _M) == {
        "Ms Aisha Rahman": [(450, 660, "")], "Ms Chloe Tan": [(450, 660, "")], "Mr Hafiz Rahman": [(450, 480, "Opening assembly")],
        "Mr Daniel Koh": [(600, 640, "School tour")], "Ms Grace Yeo": [(600, 660, "Library visit")]}
    assert P.busy_spans(_prog(), "2026-10-06", _M) == {} and SC.busies([_approved(_prog(programme={}))], _M) == []

@t
def programme_lesson_lists():
    ll = EV.lesson_lists(_PUB, _CAL, _prog())
    assert len(ll["backup"]) == 1
    b = ll["backup"][0]
    assert (b["classes"], b["subject"], b["start"], b["end"], b["teacher"], b["teachers"]) == (["4A"], "English", "10:40", "11:20", GRACE, [GRACE])
    assert b["note"] == "Ms Grace Yeo is at Sec 3 Orientation: Library visit"
    none = {(tuple(l["classes"]), l["subject"]) for l in ll["none"]}
    assert {(("3A",), "English"), (("3B",), "Mathematics"), (("3A", "3B"), "Pure Chemistry"), (("3A", "3B"), "Combined Science")} <= none
    runs = {(tuple(l["classes"]), l["subject"], l["start"]) for l in ll["runs"]}
    assert {(("4A",), "Mathematics", "08:00"), (("4A",), "Literature", "08:40"), (("4A",), "PE", "09:00")} <= runs
    assert any(l["subject"] == "Assembly" for l in ll["runs"])
    # a team member's lesson that runs while the team is out is a backup with the team note
    team = EV.lesson_lists(_PUB, _CAL, _prog(going=["Ms Aisha Rahman", GRACE]))["backup"]
    assert team and {x["teacher"] for x in team} <= {"Ms Aisha Rahman", GRACE}
    assert all(x["note"] == "%s is at Sec 3 Orientation" % x["teacher"] for x in team)

@t
def everyone_row_then_one_level():
    e = _prog()   # Everyone 07:30-08:00, then Sec 3 only
    ll = EV.lesson_lists(_PUB, _CAL, e)
    assert [(x["classes"], x["subject"], x["teacher"]) for x in ll["backup"]] == [(["4A"], "English", GRACE)]
    view = D.day_view(_PUB, _CAL, e, "2026-10-05")
    maths = [l for l in view["lessons"] if l["subject"] == "Mathematics" and l["classes"] == ["4A"]][0]
    assert (maths["start"], maths["end"]) == (480, 520) and maths["stopped"] == [] and maths["running"] == [(480, 520)]

@t
def programme_clashes():
    pub, cal = _PUB, _CAL
    rows = lambda e: e["programme"]["2026-10-05"]
    e = _prog()
    assert EV.clashes(pub, cal, e, [], []) == [] and EV.send_errors(pub, cal, e, [], []) == []
    e = _prog(); rows(e).append(_row("r5", "10:00", "10:40", "Quiz", {"classes": ["3A"]}))
    assert P.inside_clashes(e, _M) == ["3A is in Quiz and School tour at 10:00 on Mon 5 Oct."]
    assert EV.send_errors(pub, cal, e, [], []) == ["Fix the clashes first: 3A is in Quiz and School tour at 10:00 on Mon 5 Oct."]
    e = _prog(); rows(e).append(_row("r5", "10:30", "10:50", "Quiz", {"classes": ["4A"]}, leaders=[GRACE]))
    assert P.inside_clashes(e, _M) == ["Ms Grace Yeo leads Library visit and Quiz at 10:30 on Mon 5 Oct."]
    assert EV.send_errors(pub, cal, e, [], []) == ["Fix the clashes first: Ms Grace Yeo leads Library visit and Quiz at 10:30 on Mon 5 Oct."]
    e = _prog(); rows(e)[0]["leaders"] = ["Mr Ivan Lee"]
    want = "Mr Ivan Lee, Mon 5 Oct 07:30–08:00 (Opening assembly): is not available then (a Must rule)."
    assert EV.leader_lines(pub, cal, e, []) == [want]
    assert EV.send_errors(pub, cal, e, [], []) == ["Fix the clashes first: " + want]
    # touching rows are no clash; a one-block event has no leader lines
    assert P.inside_clashes(_prog(), _M) == [] and EV.leader_lines(pub, cal, _ev(), []) == []
    # duties may be given to the team or to a row leader
    d = _prog(duties=[dict(duty="Hall", who="Mr Hafiz Rahman", time="07:30")])
    assert EV.send_errors(pub, cal, d, [], []) == []
    d = _prog(duties=[dict(duty="Hall", who="Mr Ben Ong", time="07:30")])
    assert EV.send_errors(pub, cal, d, [], []) == ["Pick a person going for every duty."]

@t
def programme_cuts_and_summary():
    e = _prog()
    assert EV.cuts(_PUB, _CAL, e) == ["Mon 5 Oct: Form time ends at 09:50, in the middle of 09:40–10:00; that period stops for 3A, 3B."]
    assert P.cut_lines(e, _M, D.bounds(_M)) == EV.cuts(_PUB, _CAL, e)
    assert P.summary(e, "2026-10-05", _M) == [
        "3A: in the programme 07:30–09:50 and 10:00–10:40; usual lessons the rest of the day.",
        "3B: in the programme 07:30–09:50 and 10:00–11:00; usual lessons the rest of the day.",
        "4A: in the programme 07:30–08:00; usual lessons the rest of the day."]
    assert P.summary(_prog(programme={"2026-10-05": [_row("a", "08:00", "09:00", "A", {"all": True})]}), "2026-10-05", _M) == [
        "3A, 3B, 4A: in the programme 08:00–09:00; usual lessons the rest of the day."]

@t
def a_row_starting_mid_period_stops_from_the_period_start():
    b = D.bounds(_M)
    e = _prog(programme={"2026-10-05": [_row("m", "09:50", "10:30", "Briefing", {"classes": ["3A"]})]})
    assert P.class_spans(e, "2026-10-05", _M) == {"3A": [(590, 630)]}
    assert P.stop_spans(e, "2026-10-05", _M, b) == {"3A": [(580, 640)]}
    assert EV.cuts(_PUB, _CAL, e) == ["Mon 5 Oct: Briefing starts at 09:50, in the middle of 09:40–10:00; that period stops for 3A.",
                                      "Mon 5 Oct: Briefing ends at 10:30, in the middle of 10:20–10:40; that period stops for 3A."]

@t
def adjacent_rows_of_two_events_are_not_a_clash():
    pub, cal = _PUB, _CAL
    one = lambda id, a, b: dict(_prog(id=id, status="approved", end="2026-10-05", levels=["Sec 3"], classes=[], going=[],
                                      programme={"2026-10-05": [_row(id + "1", a, b, "Talk " + id, {"all": True})]}))
    A, B = one("A", "08:00", "09:50"), one("B", "09:50", "10:40")
    assert EV.other_lines(pub, cal, B, SC.busies([A], _M), [A]) == []
    v = D.merged_view(pub, cal, [A, B], "2026-10-05")
    cs = [l for l in v["lessons"] if l["subject"] == "Combined Science" and l["classes"] == ["3A", "3B"]][0]
    assert (cs["start"], cs["end"]) == (580, 640) and cs["running"] == []
    # a real overlap (and a gap in one event's own spans that the other sits in) is told class by class
    C = one("C", "09:00", "09:30")
    assert EV.other_lines(pub, cal, B, SC.busies([C], _M), [C]) == []
    g = _prog(status="approved", id="G", levels=["Sec 3"], going=[], programme={"2026-10-05": [
        _row("g1", "08:00", "09:00", "X", {"all": True}), _row("g2", "10:00", "11:00", "Y", {"all": True})]})
    mid = one("H", "09:10", "09:50")
    assert EV.other_lines(pub, cal, g, SC.busies([mid], _M), [mid]) == []
    assert EV.other_lines(pub, cal, g, SC.busies([A], _M), [A]) == ["Sec 3 Orientation (approved) has 3A, 3B on Mon 5 Oct too."]

@t
def team_fill_by_classes():
    e = _prog(going=[])
    assert EV.fill(_PUB, _CAL, e, "form teachers", classes=["3A", "3B"]) == ["Ms Aisha Rahman", "Ms Chloe Tan"]
    assert EV.fill(_PUB, _CAL, e, "form teachers", classes=["3B"]) == ["Ms Chloe Tan"]
    for way in ("form teachers", "teachers then"):
        for classes in ((), ["Nope"]):
            try: EV.fill(_PUB, _CAL, e, way, classes=classes)
            except ValueError as x: assert str(x) == "Pick which classes."
            else: raise AssertionError("not refused")
    then = EV.fill(_PUB, _CAL, e, "teachers then", classes=["3B"])
    want = []
    for l in D.day_view(_PUB, _CAL, e, "2026-10-05")["lessons"]:
        if l["stopped"] and "3B" in l["classes"]:
            want += [n for n in l["teachers"] if n not in want]
    assert then and set(then) == set(want)
    assert "Mr Daniel Koh" not in then or "Mr Daniel Koh" in want
    # other ways, and a one-block event, do not need classes
    assert EV.fill(_PUB, _CAL, e, "people", names=["Mr Daniel Koh"]) == ["Mr Daniel Koh"]
    assert EV.fill(_PUB, _CAL, _ev(going=[]), "form teachers") == ["Ms Aisha Rahman", "Ms Chloe Tan"]

@t
def who_may_stand_in():
    e = _prog()
    w = EV.who_free(_PUB, _CAL, e, [], away=GRACE, dates=["2026-10-05"])
    names = [p["name"] for k in ("freed", "free", "period") for p in w[k]]
    assert names and GRACE not in names
    for n in ("Ms Aisha Rahman", "Ms Chloe Tan", "Mr Hafiz Rahman", "Mr Daniel Koh"):
        assert n not in names, n   # the team and the other leaders are in the programme that day
    view = D.day_view(_PUB, _CAL, e, "2026-10-05")
    for n in names:
        assert not [l for l in view["lessons"] if n in l["teachers"] and any(sp[0] < 660 and sp[1] > 600 for sp in l["running"])], n
    # a stand-in already chosen is in the programme: not offered; the person away keeps their own spans
    e["stand_ins"] = {"2026-10-05": {GRACE: names[0]}}
    again = EV.who_free(_PUB, _CAL, e, [], away=GRACE, dates=["2026-10-05"])
    assert names[0] not in [p["name"] for k in ("freed", "free", "period") for p in again[k]]

@t
def a_programme_holds_its_rooms():
    e = _prog()
    assert EV.freed(_PUB, _CAL, e, []) == [dict(date="2026-10-05", start="07:30", end="11:00", rooms=["Lab 3-08"])]
    e["programme"]["2026-10-05"].append(_row("r9", "08:00", "09:00", "Lab day", {"classes": ["3A"]}, rooms=["Lab 3-08"]))
    assert EV.freed(_PUB, _CAL, e, []) == []
    # a lesson that runs in a room a row holds, while the row is on: only over that row
    f = EV.flags(_PUB, _CAL, _prog(programme={"2026-10-05": [_row("h", "08:00", "11:00", "Hall day", {"classes": ["3A"]}, rooms=["Hall"])]}))
    assert f == ["Mon 5 Oct 09:00–09:40: PE with 4A uses Hall in wet weather then."], f
    f = EV.flags(_PUB, _CAL, _prog(programme={"2026-10-05": [_row("h", "10:00", "11:00", "Hall day", {"classes": ["3A"]}, rooms=["Hall"])]}))
    assert f == [], f

@t
def an_exam_in_a_gap_is_not_a_clash():
    ex = F.approved_exam(_PUB)
    ex["papers"] = [dict(ex["papers"][0], paper="Paper 1", subject="English", date="2026-10-05", start="10:40", minutes=20)]
    ex = AP.as_schedule(ex)
    ex["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "10:40", "to": "11:00"})}
    ex["made"] = dict(ex["made"], duties=[])
    lines = RV._others_check(ex, SC.busies([_approved(_prog())], _M), _M)["lines"]
    text = " ".join(lines)
    assert "3B" in text and "3A" not in text, lines
    assert lines == ["Sec 3 Orientation (approved) has 3B on Mon 5 Oct too."], lines

def _prog_ok(**kw):
    e = _prog(**kw)
    AP.send(e, _M, "Ms Aisha Rahman", NOW, False, [])
    AP.approve(e, "Timetable committee", NOW)
    return e

def _refused(sentence, f, *a):
    try: f(*a)
    except ValueError as x: assert str(x) == sentence, str(x)
    else: raise AssertionError("not refused: " + sentence)

@t
def programme_keys_only_on_a_programme():
    assert set(AP.public(_ev())) == set(AP.SNAP + AP.EVENT_KEYS)
    assert set(AP.public(_prog())) == set(AP.SNAP + AP.EVENT_KEYS + AP.PROGRAMME_KEYS)
    assert AP.PROGRAMME_KEYS == ("runs", "programme", "stand_ins", "published_at")
    assert set(AP.public(_prog(runs="block"))) == set(AP.SNAP + AP.EVENT_KEYS)

@t
def programme_changes_list():
    e = _prog_ok()
    assert AP.changes(e, _M) == []
    rows = {r["id"]: r for r in e["programme"]["2026-10-05"]}
    rows["r3"]["from"] = "10:15"
    e["programme"]["2026-10-05"] = [r for r in e["programme"]["2026-10-05"] if r["id"] != "r4"] + [_row("r5", "12:00", "12:30", "Quiz", {"all": True})]
    want = ["Mon 5 Oct: Library visit 10:00–11:00 for 3B in LT1, led by Ms Grace Yeo: removed.",
            "Mon 5 Oct: School tour: now 10:15–10:40 for 3A in Around the school, led by Mr Daniel Koh.",
            "Mon 5 Oct: Quiz 12:00–12:30 for everyone: added."]
    assert [c["text"] for c in AP.changes(e, _M)] == want, [c["text"] for c in AP.changes(e, _M)]
    AP.stand_in(e, "Ms Chloe Tan", "Mr Ben Ong", ["2026-10-05"], "x", NOW, _M)
    assert [c["text"] for c in AP.changes(e, _M)] == want
    # one block -> a programme: the how-it-runs line and the rows; where, venues and days give no line
    b = _ev_ok(_M)
    b.update(runs="programme", programme=_prog()["programme"], where="Elsewhere", venues=["Hall"], days={})
    got = [c["text"] for c in AP.changes(b, _M)]
    assert got[0] == "How it runs: one block each day → a programme of activities.", got
    assert not [x for x in got if x.startswith(("Where", "Venues"))] and sum(x.endswith(": added.") for x in got) == 4, got
    assert "Mon 5 Oct: Opening assembly 07:30–08:00 for everyone in Hall, led by Mr Hafiz Rahman: added." in got
    p = _prog_ok(published_at="2026-09-01T08:00:00")
    p["published_at"] = "2026-09-15T08:00:00"
    assert [c["text"] for c in AP.changes(p, _M)] == ["Checked again for the timetable published on Tue 15 Sep."]

def _two_days():
    rows = _prog()["programme"]["2026-10-05"]
    return _prog_ok(programme={"2026-10-05": rows, "2026-10-06": [dict(r, id="t" + r["id"]) for r in rows]})

@t
def stand_in_only_on_the_days_away():
    e = _two_days()
    assert AP.stand_in(e, "Ms Chloe Tan", "Mr Ben Ong", ["2026-10-06"], "x", NOW, _M) == "Tue 6 Oct: Ms Chloe Tan (away) → Mr Ben Ong"
    for c in (e, e["approved"]):
        assert P.team_on(c, "2026-10-05") == ["Ms Aisha Rahman", "Ms Chloe Tan"]
        assert P.team_on(c, "2026-10-06") == ["Ms Aisha Rahman", "Mr Ben Ong"]
    assert AP.done_without(e)[-1]["detail"] == "Tue 6 Oct: Ms Chloe Tan (away) → Mr Ben Ong"
    assert AP.changes(e, _M) == [] and e["status"] == "approved"
    assert AP.stand_in_off(e, "Ms Chloe Tan", "2026-10-06", "x", NOW) == "Tue 6 Oct: Ms Chloe Tan is back"
    assert P.team_on(e, "2026-10-06") == P.team_on(e["approved"], "2026-10-06") == ["Ms Aisha Rahman", "Ms Chloe Tan"]
    assert e["stand_ins"] == {} == e["approved"]["stand_ins"] and AP.done_without(e)[-1]["detail"] == "Tue 6 Oct: Ms Chloe Tan is back"
    # a change that was sent stays sent when a stand-in is chosen
    e["programme"]["2026-10-06"][0]["what"] = "Welcome"
    AP.send(e, _M, "x", NOW, False, [])
    assert e["sent_fp"] == AP.fp(e)
    AP.stand_in(e, "Ms Chloe Tan", "Mr Ben Ong", ["2026-10-05", "2026-10-06"], "x", NOW, _M)
    assert e["sent_fp"] == AP.fp(e) and e["stand_ins"] == e["approved"]["stand_ins"]
    # every refusal changes nothing
    before = json.dumps(e, sort_keys=True)
    _refused("Mr Ivan Lee is not in the programme on Tue 6 Oct.", AP.stand_in, e, "Mr Ivan Lee", "Mr Ben Ong", ["2026-10-06"], "x", NOW, _M)
    _refused("Ms Aisha Rahman is in the programme already on Tue 6 Oct.", AP.stand_in, e, "Ms Chloe Tan", "Ms Aisha Rahman", ["2026-10-06"], "x", NOW, _M)
    _refused("Mr Hafiz Rahman is in the programme already on Mon 5 Oct.", AP.stand_in, e, "Ms Chloe Tan", "Mr Hafiz Rahman", ["2026-10-05"], "x", NOW, _M)
    _refused("Pick at least one day.", AP.stand_in, e, "Ms Chloe Tan", "Mr Ivan Lee", [], "x", NOW, _M)
    _refused("Ms Chloe Tan is not in the programme on Wed 7 Oct.", AP.stand_in, e, "Ms Chloe Tan", "Mr Ivan Lee", ["2026-10-06", "2026-10-07"], "x", NOW, _M)
    _refused("There is no stand-in for Ms Aisha Rahman on Mon 5 Oct.", AP.stand_in_off, e, "Ms Aisha Rahman", "2026-10-05", "x", NOW)
    _refused(AP.NOT_ON_SITE, AP.stand_in, _prog(), "Ms Chloe Tan", "Mr Ivan Lee", ["2026-10-05"], "x", NOW, _M)
    assert json.dumps(e, sort_keys=True) == before
    # a leader away: only their own row, only on that day
    d = _two_days()
    AP.stand_in(d, "Mr Daniel Koh", "Mr Ivan Lee", ["2026-10-05"], "x", NOW, _M)
    assert P.leaders_on(d["programme"]["2026-10-05"][2], d, "2026-10-05", _M) == ["Mr Ivan Lee"]
    assert P.leaders_on(d["programme"]["2026-10-06"][2], d, "2026-10-06", _M) == ["Mr Daniel Koh"]

@t
def a_stand_in_on_a_day_without_the_person_does_nothing():
    kept = {"2026-10-06": {"Ms Chloe Tan": "Mr Ben Ong"}}
    e = _prog(stand_ins=dict(kept))
    assert not [b for b in SC.busies([_approved(e)], _M) if b["date"] == "2026-10-06"]
    assert P.busy_spans(e, "2026-10-06", _M) == {} and EV.clashes(_PUB, _CAL, e, [], []) == []
    assert e["stand_ins"] == kept
    ok = _prog_ok(stand_ins=dict(kept))   # still there to be taken off
    assert AP.stand_in_off(ok, "Ms Chloe Tan", "2026-10-06", "x", NOW) == "Tue 6 Oct: Ms Chloe Tan is back" and ok["stand_ins"] == {}

@t
def a_new_publish_is_flagged_on_a_programme():
    e = _prog_ok(published_at="2026-09-01T08:00:00")
    assert AP.retimed(e["approved"], "2026-09-01T08:00:00") is False and AP.retimed(e["approved"], "2026-09-15T08:00:00") is True
    one = _ev_ok(_M)
    ids = []
    try:
        for x in (e, one):
            SC.save(x, _PUB, _CAL, "x", check=False); ids.append(x["id"])
        for stamp, want in (("2026-09-01T08:00:00", False), ("2026-09-15T08:00:00", True)):
            rows = {r["id"]: r for r in SC.listing(date(2026, 10, 1), stamp)}
            assert rows[e["id"]]["retimed"] is want and rows[one["id"]]["retimed"] is False, stamp
        assert rows[e["id"]]["where"] == "Programme: 4 activities over 1 day"
    finally:
        for i in ids: SC.delete(i)
    a, b = _row("a", "08:00", "09:00", "A", {"all": True}), _row("b", "08:00", "09:00", "B", {"all": True})
    assert SC.place(_prog(programme={"2026-10-05": [a], "2026-10-06": [b]})) == "Programme: 2 activities over 2 days"
    assert SC.place(_prog(programme={"2026-10-05": [a]})) == "Programme: 1 activity over 1 day"
    # a leader no longer on the staff list stops the send; a class or room gone is named too
    sc, line = _prog(), "Mon 5 Oct, Library visit: Ms Grace Yeo is not on the timetable now."
    real, EV._people = EV._people, lambda pub: [x for x in real(pub) if x["name"] != GRACE]   # the staff list without her
    try: sans = EV.send_errors(_PUB, _CAL, sc, [], []), EV.review(_PUB, _CAL, sc, [], [])["checks"][0]["lines"]
    finally: EV._people = real
    assert line in sans[0] and line in sans[1] and line not in EV.send_errors(_PUB, _CAL, sc, [], [])
    names = [x["name"] for x in real(_PUB)]
    assert P.vanished(sc, _M, names) == []
    m2 = json.loads(json.dumps(_M)); m2["classes"] = [c for c in m2["classes"] if c["name"] != "3B"]; m2["rooms"] = [r for r in m2["rooms"] if r["name"] != "LT1"]
    assert P.vanished(sc, m2, names) == ["Mon 5 Oct, Library visit: 3B is not on the timetable now.", "Mon 5 Oct, Library visit: LT1 is not on the timetable now."]

@t
def review_of_a_programme():
    r = EV.review(_PUB, _CAL, _prog_ok(), [], [])
    assert r["what"]["where"] == "Programme: 4 activities over 1 day"
    assert r["what"]["days"] == [dict(date="2026-10-05", whole=False, window=["07:30", "11:00"])], r["what"]["days"]
    assert r["what"]["venues"] == [dict(room="3-01", dates=1, start="08:00", end="09:50"), dict(room="3-02", dates=1, start="08:00", end="09:50"),
                                   dict(room="Hall", dates=1, start="07:30", end="08:00"),
                                   dict(room="LT1", dates=1, start="10:00", end="11:00")], r["what"]["venues"]
    assert r["what"]["flagged"] == len(EV.flags(_PUB, _CAL, _prog())) and r["what"]["programme"] is True
    w = _prog_ok(programme={"2026-10-05": [_row("a", "08:00", "09:00", "A", {"classes": ["3A"]}, leaders=["Mr Daniel Koh"]),
                                           _row("b", "08:30", "09:30", "B", {"classes": ["3B"]}, leaders=["Mr Daniel Koh"])]})
    lines = EV.review(_PUB, _CAL, w, [], [])["checks"][0]["lines"]
    assert "Mr Daniel Koh leads A and B at 08:30 on Mon 5 Oct." in lines, lines

@t
def relief_names_an_away_leader():
    e = _approved(_prog())
    rec = lambda who, periods: dict(id="rec-" + secrets.token_hex(4), teacher=who, dates=["2026-10-05"], periods=periods, cancelled=None, lessons=[])
    today = date(2026, 10, 1)
    got = RL.away_on(e, _M, [rec("Mr Daniel Koh", [7, 8])], today)
    assert got == [dict(name="Mr Daniel Koh", date="2026-10-05",
                        text="Away (from relief): Mr Daniel Koh on Mon 5 Oct, in the programme. Choose a stand-in under Someone is away.")], got
    assert RL.away_on(e, _M, [rec("Mr Daniel Koh", [0, 1])], today) == []   # away before the row
    assert [x["name"] for x in RL.away_on(e, _M, [rec("Ms Chloe Tan", None)], today)] == ["Ms Chloe Tan"]
    e["stand_ins"] = {"2026-10-05": {"Mr Daniel Koh": "Mr Ivan Lee"}}
    assert RL.away_on(e, _M, [rec("Mr Daniel Koh", [7, 8])], today) == []   # a stand-in is chosen already
    assert RL.away_on(_approved(_ev()), _M, [rec("Mr Hafiz Rahman", None)], today)[0]["text"].endswith("going with the event. Replace them under Someone is away.")

def _sched(e):
    return [_approved(e)]

@t
def programme_on_a_date():
    ex = PB.day(_PUB, _CAL, _sched(_prog()), "2026-10-05", True)["exams"]
    got = [(i["start"], i["end"], i["label"], i["room"]) for i in ex["classes"]["3A"]]
    assert got == [("07:30", "08:00", "Opening assembly", "Hall"), ("08:00", "09:50", "Form time", "3-01"),
                   ("10:00", "10:40", "School tour", "Around the school")], got
    assert all(i["kind"] == "event" and i["exam"] == "Sec 3 Orientation" for i in ex["classes"]["3A"])
    assert [(i["start"], i["end"], i["label"]) for i in ex["classes"]["3B"]][-1] == ("10:00", "11:00", "Library visit")
    assert [i["room"] for i in ex["classes"]["3B"]] == ["Hall", "3-02", "LT1"]
    k = ex["teachers"]["Mr Daniel Koh"]
    assert [(i["start"], i["end"], i["label"], i["room"]) for i in k] == [("10:00", "10:40", "Sec 3 Orientation, School tour", "Around the school")], k
    c = ex["teachers"]["Ms Chloe Tan"]
    assert [(i["start"], i["end"], i["label"], i["room"], i["role"]) for i in c] == [("07:30", "11:00", "Sec 3 Orientation", "Programme", "At event")], c
    assert [(i["start"], i["end"]) for i in ex["rooms"]["LT1"]] == [("10:00", "11:00")], ex["rooms"]
    assert [i["start"] for i in ex["rooms"]["Hall"]] == ["07:30"] and "3-01" in ex["rooms"]
    # a student's code: no teachers, no rooms; one teacher's own page keeps only theirs
    assert PB.day(_PUB, _CAL, _sched(_prog()), "2026-10-05", False)["exams"]["teachers"] == {}
    only = PB.day(_PUB, _CAL, _sched(_prog()), "2026-10-05", False, only="Mr Daniel Koh")["exams"]
    assert list(only["teachers"]) == ["Mr Daniel Koh"] and only["rooms"] == {}
    # a stand-in for that date takes the away person's place
    e = _prog(stand_ins={"2026-10-05": {"Ms Chloe Tan": "Mr Ivan Lee"}})
    assert sorted(PB.day(_PUB, _CAL, _sched(e), "2026-10-05", True)["exams"]["teachers"]) == sorted(
        ["Ms Aisha Rahman", "Mr Ivan Lee", "Mr Hafiz Rahman", "Mr Daniel Koh", "Ms Grace Yeo"])
    # the listing row says the same sentence as the listing
    row = PB._event_row(_PUB, _CAL, _prog(), True)
    assert row["where"] == "Programme: 4 activities over 1 day" == SC.place(_prog())

@t
def rows_outside_the_period_grid():
    e = _prog(programme={"2026-10-05": [_row("r1", "07:30", "08:00", "Early", {"classes": ["3A"]}),
                                        _row("r9", "16:30", "17:00", "Clinic", {"classes": ["3A"]}, place="Hall")]})
    ex = PB.day(_PUB, _CAL, _sched(e), "2026-10-05", True)
    items = {i["label"]: i for i in ex["exams"]["classes"]["3A"]}
    assert items["Clinic"]["start"] == "16:30" and items["Clinic"]["p"] == 26.0 and items["Clinic"]["n"] == 0.0, items["Clinic"]
    assert items["Early"]["p"] == 0.0 and items["Early"]["n"] >= 0
    held = lambda e: {r["row"] for r in D.merged_view(_PUB, _CAL, _sched(e), "2026-10-05")["lessons"] if r["stopped"]}
    late = _prog(programme={"2026-10-05": [_row("r9", "16:30", "17:00", "Clinic", {"classes": ["3A"]}, place="Hall")]})
    assert held(late) == set() == held(_prog(programme={}))
    assert held(e) == held(_prog(programme={"2026-10-05": [e["programme"]["2026-10-05"][0]]}))   # only the early row stops anything

@t
def my_pages_for_a_programme():
    sid = next(x["id"] for x in _M["students"] if x.get("cls") == "3A")
    mine = PB.my_exams(_PUB, _CAL, _sched(_prog()), sid, date(2026, 10, 1))["schedules"]
    assert len(mine) == 1 and mine[0]["kind"] == "event" and mine[0]["where"] == "Programme: 4 activities over 1 day"
    days = mine[0]["days"]
    assert [(d["date"], d["start"], d["end"], d["label"], d["where"], d["note"]) for d in days] == [
        ("2026-10-05", "07:30", "08:00", "Opening assembly", "Hall", ""), ("2026-10-05", "08:00", "09:50", "Form time", "3-01", ""),
        ("2026-10-05", "10:00", "10:40", "School tour", "Around the school", "then lessons as usual")], days
    got = PB.my_duties(_PUB, _CAL, _sched(_prog()), "Mr Daniel Koh", date(2026, 10, 1))["schedules"]
    assert [(d["date"], d["start"], d["end"], d["duty"], d["room"], d["for"]) for d in got[0]["duties"]] == [
        ("2026-10-05", "10:00", "10:40", "School tour", "Around the school", "3A")], got
    team = PB.my_duties(_PUB, _CAL, _sched(_prog()), "Ms Aisha Rahman", date(2026, 10, 1))["schedules"][0]["duties"]
    assert [(d["start"], d["end"], d["duty"], d["room"], d["for"]) for d in team] == [
        ("07:30", "08:00", "Opening assembly", "Hall", "everyone"), ("08:00", "09:50", "Form time", "3-01, 3-02", "Sec 3"),
        ("10:00", "11:00", "Library visit", "LT1", "3B"), ("10:00", "10:40", "School tour", "Around the school", "3A")], team   # by start, then activity
    assert PB.my_duties(_PUB, _CAL, _sched(_prog()), "Mr Ivan Lee", date(2026, 10, 1))["schedules"] == []

@t
def relief_reads_a_programme():
    links = RL.Links(_PUB, _CAL, _sched(_prog()))
    assert links.busy("Mr Daniel Koh", "2026-10-05", 7, 1) == "At event: Sec 3 Orientation"
    assert links.busy("Mr Daniel Koh", "2026-10-05", 1, 1) == ""
    assert links.busy("Ms Chloe Tan", "2026-10-05", 12, 1) == ""
    def stop(subject, cls):
        i = next(i for i, L in enumerate(_M["lessons"]) if L["d"] == 0 and L["subject"] == subject and cls in L["classes"])
        L = _M["lessons"][i]
        return links.stopped(dict(date="2026-10-05", key=RL.key_of(_M, i, "2026-10-05", "Odd Mon"), p=L["p"], n=L.get("n") or 1, classes=L["classes"]))
    assert stop("Mathematics", "4A") == ""
    assert "Sec 3 Orientation" in stop("English", "3A"), stop("English", "3A")

@t
def programme_on_a_date_with_two_events_for_one_class():
    a, b = _prog(), _prog(name="Other", programme={"2026-10-05": [_row("z", "10:40", "11:00", "Pack up", {"classes": ["3A"]})]})
    b["id"] = "p2"
    ex = PB.day(_PUB, _CAL, [_approved(a), dict(b, id="p2", status="approved")], "2026-10-05", True)["exams"]
    assert [i["label"] for i in ex["classes"]["3A"]][-2:] == ["School tour", "Pack up"] and len(ex["classes"]["3A"]) == 4

# ---- Task 7: routes and printouts
import re, shutil, time  # noqa: E402
from accounts import people as ACC  # noqa: E402
from relief import absences as AB, settings as RS  # noqa: E402

BEN, AISHA, CHLOE = "Mr Ben Ong", "Ms Aisha Rahman", "Ms Chloe Tan"
D5, D6 = "2026-10-05", "2026-10-06"
EWRONG = {"error": SC.EVENT_WRONG}
STAMP = "2026-09-30T10:00:00"
_SPUB = dict(_PUB, meta=dict(_PUB.get("meta") or {}, published_at=STAMP))     # a publish with a time, so a stamp can be told from none

@contextlib.contextmanager
def _today(d):
    old = A._exams_today; A._exams_today = lambda: d
    try: yield
    finally: A._exams_today = old

def committee():
    c = A.app.test_client()
    assert c.post("/login", data={"code": os.environ["COMMITTEE_CODE"]}).status_code == 302
    return c

def staff(name):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s.update(who=name, via="code", n=ACC.record(ACC.load(), name)["n"])
    return c

def _routes_reset():
    shutil.rmtree(SC.DIR, ignore_errors=True)
    shutil.rmtree(AB.DIR, ignore_errors=True)
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=F.CAL))

def _ok(r):
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json()

def _pages(r):
    assert r.status_code == 200 and r.data[:4] == b"%PDF", (r.status_code, r.data[:200])
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", r.data))

def _made_programme(a):
    """a programme event made through the routes: created, the fixture's rows and team put, sent by its teacher in charge"""
    e = _ok(a.post("/api/events", json=dict(name="Sec 3 Orientation", levels=["Sec 3", "Sec 4"], classes=[], start=D5, end=D6, in_charge=AISHA, runs="programme")))
    assert e["runs"] == "programme" and e["programme"] == {} and e["stand_ins"] == {}, e
    fx = _prog()
    return _ok(a.put("/api/events/" + e["id"], json=dict(e, programme=fx["programme"], going=fx["going"])))

def _grace_backups(id):
    return [(r["teacher"], [(x["classes"], x.get("subject")) for x in r["lessons"] if not x.get("cancelled")]) for r in AB.exams_records(id)]

@t
def programme_routes():
    _routes_reset()
    with published(_SPUB), _today(date(2026, 10, 1)):
        c, a = committee(), staff(AISHA)
        e = _made_programme(a); id = e["id"]
        assert [r["what"] for r in e["programme"][D5]] == ["Opening assembly", "Form time", "Library visit", "School tour"], e["programme"][D5]
        # a page save never changes stand_ins or published_at
        got = _ok(a.put("/api/events/" + id, json=dict(e, stand_ins={D5: {AISHA: CHLOE}}, published_at="x", rev=e.get("rev"))))
        assert got["stand_ins"] == {} and got.get("published_at") is None, got
        e = _ok(a.get("/api/events/" + id))
        # fill: a programme needs the classes
        r = a.post(f"/api/events/{id}/fill", json=dict(way="form teachers")); assert r.status_code == 400 and r.get_json() == {"error": "Pick which classes."}, r.data
        r = a.post(f"/api/events/{id}/fill", json=dict(way="form teachers", classes="3A")); assert r.status_code == 400, r.data
        got = _ok(a.post(f"/api/events/{id}/fill", json=dict(way="form teachers", classes=["4A"])))
        assert got["going"] == [AISHA, CHLOE, "Mr Daniel Koh"], got["going"]
        e = _ok(a.get("/api/events/" + id)); e["going"] = [AISHA, CHLOE]
        _ok(a.put("/api/events/" + id, json=e))
        # the view
        v = _ok(a.get(f"/api/events/{id}/view"))
        assert v["runs"] == "programme" and [d["date"] for d in v["programme_days"]] == [D5, D6] and v["retimed"] is False and "republished" not in v, v.keys()
        d5 = v["programme_days"][0]
        assert d5["day"] == "Odd Mon" and [r["what"] for r in d5["rows"]] == ["Opening assembly", "Form time", "Library visit", "School tour"], d5
        assert d5["rows"][1]["text"] == "Form time 08:00–09:50 for Sec 3 in own classrooms, led by the form teachers"
        assert d5["rows"][1]["leaders"] == [AISHA, CHLOE] and d5["rows"][1]["rooms"] == ["3-01", "3-02"], d5["rows"][1]
        assert d5["summary"] == P.summary(SC.load(id), D5, _M) and d5["summary"][0].endswith("usual lessons the rest of the day."), d5["summary"]
        assert v["programme_days"][1]["rows"] == [] and v["cuts"] == P.cut_lines(SC.load(id), _M, D.bounds(_M)) and v["stand_ins"] == {} and v["vanished"] == []
        # a one-block event's view is as it was
        o = _ok(a.post("/api/events", json=dict(name="Plain", levels=["Sec 3"], classes=[], start=D5, end=D5)))
        assert o["runs"] == "block"
        ov = _ok(a.get(f"/api/events/{o['id']}/view"))
        assert "programme_days" not in ov and "runs" not in ov and "retimed" not in ov
        # send stamps published_at; approve; relief's backups
        _ok(a.post(f"/api/events/{id}/send"))
        assert SC.load(id)["published_at"] == STAMP and SC.load(id)["sent_fp"] == AP.fp(SC.load(id))
        assert AP.retimed(SC.load(id), STAMP) is False
        _ok(c.post(f"/api/events/{id}/approve"))
        assert SC.load(id)["approved"]["published_at"] == STAMP and SC.load(id)["approved"]["stand_ins"] == {}
        mine = {t_: ls for t_, ls in _grace_backups(id)}
        assert GRACE in mine and (["4A"], "English") in mine[GRACE], mine
        before = AB.exams_records(id)
        g = next(r for r in before if r["teacher"] == GRACE)
        lesson = next(x for x in g["lessons"] if x["classes"] == ["4A"] and x.get("subject") == "English")
        assert D5 in g["dates"], g["dates"]
        v = _ok(a.get(f"/api/events/{id}/view")); assert v["retimed"] is False
        with published(dict(_SPUB, meta=dict(_SPUB["meta"], published_at="2026-10-02T08:00:00"))):
            v = _ok(a.get(f"/api/events/{id}/view"))
            assert v["retimed"] is True and v["republished"] == AP.REPUBLISHED, v.get("retimed")
        # who may stand in
        w = _ok(a.get(f"/api/events/{id}/who?away={GRACE}&dates={D5}"))
        names = {x["name"] for k in ("freed", "free", "period") for x in w[k]}
        assert BEN in names and GRACE not in names and AISHA not in names, w
        assert _ok(a.get(f"/api/events/{id}/who")) == {"freed": [], "free": [], "period": []}
        assert _ok(a.get(f"/api/events/{id}/who?away={GRACE}")) == {"freed": [], "free": [], "period": []}
        assert _ok(a.get(f"/api/events/{id}/who?dates={D5}")) == {"freed": [], "free": [], "period": []}
        # away: refusals first, nothing changes
        fp0 = AP.fp(SC.load(id))
        for body, said in ((dict(away=GRACE, name=BEN, dates=[]), "Pick at least one day."), (dict(away=GRACE, name="Mr Nobody", dates=[D5]), "Mr Nobody is not free then."),
                           (dict(away="Mr Ivan Lee", name=BEN, dates=[D5]), None), (dict(away=GRACE, name=BEN), SC.EVENT_WRONG), (dict(away=GRACE, name=BEN, dates="x"), SC.EVENT_WRONG)):
            r = a.post(f"/api/events/{id}/away", json=body); assert r.status_code == 400, (body, r.data)
            if said: assert r.get_json() == {"error": said}, (body, r.data)
        assert SC.load(id)["approved"]["stand_ins"] == {} and AP.fp(SC.load(id)) == fp0
        r = _ok(a.post(f"/api/events/{id}/away", json=dict(away=GRACE, name=BEN, dates=[D5])))
        assert SC.load(id)["approved"]["stand_ins"] == {D5: {GRACE: BEN}} and SC.load(id)["stand_ins"] == {D5: {GRACE: BEN}}
        assert SC.load(id)["status"] == "approved" and SC.load(id)["sent_fp"] == AP.fp(SC.load(id)) and AP.fp(SC.load(id)) != fp0
        assert SC.load(id)["log"][-1]["what"] == "replaced" and SC.load(id)["log"][-1]["detail"] == f"Mon 5 Oct: {GRACE} (away) \u2192 {BEN}", SC.load(id)["log"][-1]
        assert GRACE not in {r["teacher"] for r in AB.exams_records(id)}, "Grace's backup is gone from relief's records"
        assert BEN not in {r["teacher"] for r in AB.exams_records(id)}, "Ben's lessons stop then: he gets none"
        v = _ok(a.get(f"/api/events/{id}/view")); assert v["stand_ins"] == {D5: {GRACE: BEN}}
        assert next(r for r in v["programme_days"][0]["rows"] if r["what"] == "Library visit")["leaders"] == [BEN]
        # stand-in-off
        for body in (dict(away=GRACE, date=D6), dict(away=1, date=D5), dict(away=GRACE)):
            r = a.post(f"/api/events/{id}/stand-in-off", json=body); assert r.status_code == 400, (body, r.data)
        assert a.post(f"/api/events/{id}/stand-in-off", json=dict(away=GRACE, date=D6)).get_json() == {"error": f"There is no stand-in for {GRACE} on Tue 6 Oct."}
        _ok(a.post(f"/api/events/{id}/stand-in-off", json=dict(away=GRACE, date=D5)))
        assert SC.load(id)["approved"]["stand_ins"] == {} and SC.load(id)["stand_ins"] == {} and AP.fp(SC.load(id)) == fp0 == SC.load(id)["sent_fp"]
        assert SC.load(id)["log"][-1]["detail"] == f"Mon 5 Oct: {GRACE} is back"
        back = next((r for r in AB.exams_records(id) if r["teacher"] == GRACE), None)
        assert back is not None and [x["classes"] for x in back["lessons"] if x.get("subject") == "English" and not x.get("cancelled")] == [["4A"]], "the backup is back"
        # rights: another teacher may not open it
        b = staff(CHLOE)
        for r in (b.post(f"/api/events/{id}/stand-in-off", json=dict(away=GRACE, date=D5)), b.get(f"/api/events/{id}/print/programme.pdf"), b.get(f"/api/events/{id}/who")):
            assert r.status_code == 403, r.status_code
        # printouts
        assert _pages(a.get(f"/api/events/{id}/print/programme.pdf")) == 1
        assert _pages(a.get(f"/api/events/{id}/print/classes.pdf")) == 3
        assert a.get(f"/api/events/{id}/print/nope.pdf").status_code == 404
        r = a.get(f"/api/events/{o['id']}/print/programme.pdf"); assert r.status_code == 409 and r.get_json() == {"error": "This event has no programme."}, r.data
        # a one-block event keeps today's away; dates and stand-in-off are refused there
        r = a.post(f"/api/events/{o['id']}/stand-in-off", json=dict(away=GRACE, date=D5)); assert r.status_code == 400 and r.get_json() == {"error": EWRONG["error"]}, r.data
        r = a.post(f"/api/events/{o['id']}/away", json=dict(away=GRACE, name=BEN, dates=[D5])); assert r.status_code == 400 and r.get_json() == EWRONG, r.data
        r = a.post(f"/api/events/{o['id']}/away", json=dict(away=GRACE, name=BEN)); assert r.status_code == 400 and r.get_json() == {"error": A.exams_approval.NOT_ON_SITE}, r.data

@t
def an_old_event_is_put_back_unchanged():
    _routes_reset()
    with published(_SPUB), _today(date(2026, 10, 1)):
        a = staff(AISHA)
        e = SC.new_event("Old", ["Sec 3"], [], D5, D5, AISHA, AISHA)
        e["days"] = {D5: dict(levels=["Sec 3"], whole=False, **{"from": "07:40", "to": "10:40"})}
        e["going"] = [AISHA]
        e = SC.save(e, _SPUB, F.CAL, AISHA)
        AP.send(e, _M, AISHA, NOW, False, []); AP.approve(e, "Timetable committee", NOW)
        for k in ("runs", "programme", "stand_ins", "published_at"): e.pop(k, None)
        store.write_json(SC._path(e["id"]), e)                    # stored as an event saved before programmes was
        raw = SC.load(e["id"]); assert not any(k in raw for k in ("runs", "programme", "stand_ins", "published_at")), raw.keys()
        fp0, sent0 = AP.fp(raw), raw["sent_fp"]
        got = _ok(a.get("/api/events/" + e["id"]))
        _ok(a.put("/api/events/" + e["id"], json=got))
        now = SC.load(e["id"])
        assert AP.fp(now) == fp0 and now["sent_fp"] == sent0 and now["status"] == "approved", (now["status"], now["sent_fp"], sent0)
        assert (now["runs"], now["programme"], now["stand_ins"]) == ("block", {}, {}) and "published_at" not in AP.public(now) and "runs" not in AP.public(now)

@t
def a_class_sheet_gives_the_classs_own_place():
    from exams import printouts as PR
    e = _prog(); e["id"] = "p1"
    c3a = next(c for c in _M["classes"] if c["name"] == "3A")
    rows = PR.class_sheet_rows(e, _M, c3a, D5)
    form = next(r for r in rows if r[1] == "Form time")
    assert form[2] == "3-01" and "3-02" not in form[2], form          # the whole programme says "3-01, 3-02"; 3A's sheet its own
    assert P.row_place(_prog()["programme"][D5][1], e, _M) == "3-01, 3-02"
    # Form time ends 09:50, in the middle of 09:40–10:00: that period stops for 3A, so no lessons run between it and the tour
    assert [r[:2] for r in rows] == [("7.30 to 8.00", "Opening assembly"), ("8.00 to 9.50", "Form time"), ("10.00 to 10.40", "School tour"),
                                     ("10.40 to 4.20", "Lessons as usual")], rows
    assert rows[-1][1:] == ("Lessons as usual", "", "", False), rows
    # a last row ending mid-period: lessons as usual from the end of that period; a gap of whole periods between rows runs as usual
    rows = PR.class_sheet_rows(_prog(programme={D5: _prog()["programme"][D5][:2]}), _M, c3a, D5)
    assert [r[:2] for r in rows] == [("7.30 to 8.00", "Opening assembly"), ("8.00 to 9.50", "Form time"), ("10.00 to 4.20", "Lessons as usual")], rows
    two = _prog(programme={D5: [_row("a", "08:00", "08:10", "Talk", {"classes": ["3A"]}), _row("b", "09:00", "09:30", "Quiz", {"classes": ["3A"]})]})
    assert [r[:2] for r in PR.class_sheet_rows(two, _M, c3a, D5)] == [
        ("7.40 to 8.00", "Lessons as usual"), ("8.00 to 8.10", "Talk"), ("8.20 to 9.00", "Lessons as usual"), ("9.00 to 9.30", "Quiz"),
        ("9.40 to 4.20", "Lessons as usual")], PR.class_sheet_rows(two, _M, c3a, D5)

@t
def a_programme_prints_its_pages():
    _routes_reset()
    with published(_SPUB), _today(date(2026, 10, 1)):
        a = staff(AISHA)
        e = _made_programme(a); id = e["id"]
        fx = _prog()
        e["programme"][D6] = [_row("z1", "09:00", "09:40", "Talk", {"classes": ["4A"]}, rooms=["Hall"])]
        _ok(a.put("/api/events/" + id, json=e))
        assert _pages(a.get(f"/api/events/{id}/print/programme.pdf")) == 2
        assert _pages(a.get(f"/api/events/{id}/print/classes.pdf")) == 3

# ---- the whole-branch review's fixes
import io  # noqa: E402
CAL6 = dict(F.CAL, holidays=list(F.CAL["holidays"]) + [dict(start=D6, end=D6, name="Extra holiday")])   # Tue 6 Oct stops being a school day
OFF6 = "Tue 6 Oct: not a school day now. Take its activities off on the Programme tab."

def _pdf_pages(what, cal, e):
    from exams import printouts as PR
    b = io.BytesIO()
    PR.event_pdf(what, _PUB, cal, e, b)
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", b.getvalue()))

@t
def rows_on_a_date_that_is_no_longer_a_school_day():
    e = _two_days()   # the same 4 rows on Mon 5 Oct and on Tue 6 Oct, approved
    assert P.dates_with_rows(e) == [D5, D6] and P.dates_with_rows(e, CAL6, _M) == [D5] and P.off_dates(e, CAL6, _M) == [D6] and P.off_dates(e, _CAL, _M) == []
    assert SC.place(e) == "Programme: 8 activities over 2 days" == SC.place(e, _CAL, _M) and SC.place(e, CAL6, _M) == "Programme: 4 activities over 1 day"
    assert PB._event_row(_PUB, CAL6, e, True)["where"] == "Programme: 4 activities over 1 day" and PB._event_row(_PUB, _CAL, e, True)["where"] == SC.place(e)
    today = date(2026, 10, 1)
    sid = next(x["id"] for x in _M["students"] if x.get("cls") == "3A")
    for cal, want in ((_CAL, {D5, D6}), (CAL6, {D5})):
        mine = PB.my_exams(_PUB, cal, _sched(e), sid, today)["schedules"][0]
        assert {d["date"] for d in mine["days"]} == want and mine["where"] == SC.place(e, cal, _M), mine
        for n in ("Mr Daniel Koh", AISHA):
            got = PB.my_duties(_PUB, cal, _sched(e), n, today)["schedules"][0]
            assert {d["date"] for d in got["duties"]} == want and got["where"] == SC.place(e, cal, _M), (n, got)
    # the send stops, one line per such date; the event's own cuts and clashes leave the date out
    assert OFF6 in EV.send_errors(_PUB, CAL6, e, [], []) and OFF6 not in EV.send_errors(_PUB, _CAL, e, [], [])
    assert [x for x in EV.cuts(_PUB, _CAL, e) if "Tue 6 Oct" in x], "on a school day the same rows cut a period"
    assert not [x for x in EV.cuts(_PUB, CAL6, e) + EV.clashes(_PUB, CAL6, e, [], []) if "Tue 6 Oct" in x]
    assert EV.review(_PUB, CAL6, e, [], [])["what"]["where"] == "Programme: 4 activities over 1 day"
    # a clash inside the programme and a name gone from the timetable: said on a school day only
    c = json.loads(json.dumps(e)); c["programme"][D6].append(_row("x", "10:10", "10:30", "Quiz", {"classes": ["3A"]}))
    tue = "3A is in School tour and Quiz at 10:10 on Tue 6 Oct."
    assert P.inside_clashes(c, _M) == [tue] and P.inside_clashes(c, _M, _CAL) == [tue] and P.inside_clashes(c, _M, CAL6) == []
    assert tue in EV.clashes(_PUB, _CAL, c, [], []) and tue not in EV.clashes(_PUB, CAL6, c, [], [])
    m2 = json.loads(json.dumps(_M)); m2["classes"] = [x for x in m2["classes"] if x["name"] != "3B"]
    names = [x["name"] for x in EV._people(_PUB)]
    gone = lambda cal: [x.split(",")[0] for x in P.vanished(e, m2, names, cal)]
    assert gone(None) == gone(_CAL) == ["Mon 5 Oct", "Tue 6 Oct"] and gone(CAL6) == ["Mon 5 Oct"], gone(None)
    # one programme page per school day with rows
    assert _pdf_pages("programme", _CAL, e) == 2 and _pdf_pages("programme", CAL6, e) == 1

@t
def a_date_that_stops_being_a_school_day_on_the_routes():
    _routes_reset()
    with published(_SPUB), _today(date(2026, 10, 1)):
        a = staff(AISHA)
        e = _made_programme(a); id = e["id"]
        e["programme"][D6] = [_row("z1", "09:00", "09:40", "Talk", {"classes": ["4A"]}, rooms=["Hall"])]
        e = _ok(a.put("/api/events/" + id, json=e))
        store.write_json(RS.PATH, dict(calendar=CAL6))   # the school calendar changes after the rows were set
        v = _ok(a.get(f"/api/events/{id}/view"))
        assert [d["date"] for d in v["programme_days"]] == [D5] and not [x for x in v["cuts"] + v["clashes"] + v["vanished"] if "Tue 6 Oct" in x], v
        assert next(x for x in _ok(a.get("/api/events"))["schedules"] if x["id"] == id)["where"] == "Programme: 4 activities over 1 day"
        assert _pages(a.get(f"/api/events/{id}/print/programme.pdf")) == 1
        r = a.post(f"/api/events/{id}/send"); assert r.status_code == 400 and r.get_json() == {"error": OFF6}, r.data
        assert _ok(a.get(f"/api/events/{id}/review"))["can_send"] == OFF6
        e = _ok(a.get("/api/events/" + id)); e["programme"][D6] = []   # the page takes them off (its ✕ leaves the date with no rows)
        _ok(a.put("/api/events/" + id, json=e))
        assert D6 not in SC.load(id)["programme"]
        _ok(a.post(f"/api/events/{id}/send"))

@t
def a_one_block_event_made_a_programme_is_not_published_again():
    b = _ev_ok(_M)                                       # approved as one block: no times of its own
    b.update(runs="programme", programme=_prog()["programme"], status="changes", published_at=STAMP)   # then made a programme, sent for this publish
    people = A.relief_staff(_SPUB)
    v = A._programme_view(_SPUB, _CAL, b, people)
    assert v["retimed"] is False and "republished" not in v, v.get("retimed")
    got = [c["text"] for c in AP.changes(b, _M)]
    assert got[0] == "How it runs: one block each day → a programme of activities." and not [x for x in got if x.startswith("Checked again")], got
    # a programme approved for an older publish still says so, on the view and in the change list
    p = _prog_ok(published_at="2026-09-01T08:00:00"); p.update(status="changes", published_at=STAMP)
    v = A._programme_view(_SPUB, _CAL, p, people)
    assert v["retimed"] is True and v["republished"] == AP.REPUBLISHED
    assert [c["text"] for c in AP.changes(p, _M)] == ["Checked again for the timetable published on Wed 30 Sep."]

@t
def a_leaders_duties_say_who_leads_each_row():
    e = _prog(stand_ins={D5: {CHLOE: "Mr Ivan Lee"}})
    today = date(2026, 10, 1)
    team = PB.my_duties(_PUB, _CAL, _sched(e), AISHA, today)["schedules"][0]["duties"]
    assert [(d["duty"], d["leaders"]) for d in team] == [("Opening assembly", ["Mr Hafiz Rahman"]), ("Form time", [AISHA, "Mr Ivan Lee"]),
                                                         ("Library visit", [GRACE]), ("School tour", ["Mr Daniel Koh"])], team   # stand-ins applied
    koh = PB.my_duties(_PUB, _CAL, _sched(e), "Mr Daniel Koh", today)["schedules"][0]["duties"]
    assert [(d["duty"], d["leaders"]) for d in koh] == [("School tour", ["Mr Daniel Koh"])], koh
    # a student's own page names no one
    sid = next(x["id"] for x in _M["students"] if x.get("cls") == "3A")
    assert not any("leaders" in d for d in PB.my_exams(_PUB, _CAL, _sched(e), sid, today)["schedules"][0]["days"])

@t
def a_programme_with_no_team_asks_for_the_team():
    assert "Add at least one person to the programme team." in EV.send_errors(_PUB, _CAL, _prog(going=[]), [], [])
    assert "Add at least one person going with the classes." not in EV.send_errors(_PUB, _CAL, _prog(going=[]), [], [])
    assert EV.send_errors(_PUB, _CAL, _ev(going=[], duties=[]), [], []) == ["Add at least one person going with the classes."]

@t
def checked_again_names_the_last_part_of_a_joined_stamp():   # a stamp with more than one part (the main timetable's, then a special timetable laid on top): the last part names what changed
    p = _prog_ok(published_at="30 Sep 2026, 10:00")
    p["published_at"] = "30 Sep 2026, 10:00 | 1 Oct 2026, 09:00"
    assert [c["text"] for c in AP.changes(p, _M)] == ["Checked again for the timetable published on 1 Oct 2026, 09:00."], AP.changes(p, _M)
    p["published_at"] = "12 Oct 2026, 08:15"                                         # a plain stamp whole, no longer cut to "12 Oct 202"
    assert [c["text"] for c in AP.changes(p, _M)] == ["Checked again for the timetable published on 12 Oct 2026, 08:15."], AP.changes(p, _M)


print(f"{COUNT} programme tests passed")
