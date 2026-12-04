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
from exams import fake as F, days as D, schedules as SC, approval as AP  # noqa: E402
from exams import events as EV, relief_links as RL  # noqa: E402
import exams.published as PB  # noqa: E402
from exams import programme as P  # noqa: E402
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

print(f"{COUNT} programme tests passed")
