"""Plain-assert tests for what the school's hub is told about rooms (hubrooms.py): .venv/bin/python tests/test_hub_rooms.py"""
import contextlib, io, json, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(8) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE")}
os.environ.pop("HUB_API_KEY", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import app as A, fixes, hubrooms as HR, store  # noqa: E402
from datetime import date, timedelta  # noqa: E402
from exams import fake as F, schedules as SC, approval as AP  # noqa: E402
from relief import lessons as RL, settings as RS  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    shutil.rmtree(SC.DIR, ignore_errors=True)
    f(); COUNT += 1
    return f

CAL = dict(terms=[dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd", open=True),
                  dict(name="Term 2", start="2027-03-22", end="2027-05-28", starts_as="Odd", open=False)],
           holidays=[dict(start="2027-01-18", end="2027-01-18", name="School holiday")])
MON = date(2027, 1, 4)          # Odd Mon, the first day of Term 1
ISO = MON.isoformat()
AISHA, BEN, SECRET = "Ms Aisha Rahman", "Mr Ben Ong", "Secret Subject"
EXAM, EVENT, DUTY = "Sec 3 End-of-Year Exam", "Sec 4 Learning Journey", "Morning gate duty"

def lesson(i, room, p=0, n=2, d=0, rain="", classes=("3A",), level="Sec 3"):
    return dict(id=i, d=d, p=p, n=n, level=level, block="", classes=list(classes), subject=SECRET, group="Entire Class",
                teachers=[AISHA], room=room, ext=False, rain=rain)

def pub(*lessons, parts=None, periods=()):
    """the made-up school of exams/fake.py with these lessons, room parts and teacher-only periods"""
    p = F.sample_pub()
    m = p["model"]
    m["lessons"] = list(lessons)
    m["room_parts"] = dict(parts or {})
    m["rooms"] += [dict(name=n, kind="classroom", capacity=40, parts=[]) for n in ("Field", "MR1")]
    m["setup"]["school"] = dict(start_time="07:40", period_minutes=20, periods_per_day=26)
    m["setup"]["staff_periods"] = list(periods)
    return p

def save(s, status="approved"):
    s["status"] = status
    s["approved"] = AP.public(s) if status == "approved" else None
    return SC.save(s, F.sample_pub(), CAL, "x", check=False)

def exam(status="approved", room="Hall", levels=("Sec 3",)):
    e = SC.new("exam", EXAM, list(levels), ISO, ISO, "Ms Grace Yeo", pub=F.sample_pub())
    e["days"] = {ISO: dict(levels=list(levels), whole=True)}
    e["made"] = dict(seats=[], unseated=[], published_at=None, duties=[dict(date=ISO, start=460, end=550, room=room, names=[AISHA])])
    return save(e, status)

def event(status="approved", start=ISO, end=ISO, venues=("Field",)):
    e = SC.new_event(EVENT, ["Sec 4"], [], start, end, "Ms Grace Yeo", "Ms Grace Yeo")
    e["days"] = {start: dict(levels=["Sec 4"], whole=False, **{"from": "07:40", "to": "09:00"})}
    e["going"], e["venues"] = [BEN], list(venues)
    return save(e, status)

WHOSE = ("classes", "subject", "wet", "lessons", "was", "change")
def bare(rows): return [{k: v for k, v in r.items() if k not in WHOSE} for r in rows]

def full(p, copies=(), start=MON, end=MON, cal=CAL):
    """without the handles, which tests/test_dayrooms.py reads"""
    return [{k: v for k, v in r.items() if k != "lessons"} for r in HR.holds(p, cal, list(copies), start, end)["taken"]]

def taken(*a, **k):
    """the rooms, dates and times alone"""
    return bare(full(*a, **k))

def row(room, start, end, what="lesson", d=ISO):
    return dict(date=d, room=room, start=start, end=end, what=what)

@t
def a_lesson_takes_its_room_for_its_own_span_once():
    got = taken(pub(lesson(0, "3-01", p=0, n=2), lesson(1, "3-02", p=3, n=1), lesson(2, "3-02", p=4, n=1)))
    assert got == [row("3-01", "07:40", "08:20"), row("3-02", "08:40", "09:20")], got   # back to back: one row
    assert HR.key(" Lab 3 - 08 ") == "LAB3-08" and HR.key("hall\ta") == "HALLA"

@t
def a_lesson_takes_its_rain_rooms_too():
    got = taken(pub(lesson(0, "Field", rain="Hall, LT2")))
    assert got == [row("Field", "07:40", "08:20"), row("Hall", "07:40", "08:20"), row("LT2", "07:40", "08:20")], got

@t
def a_room_of_a_combined_venue_and_the_venue_take_each_other():
    parts = {"Hall": ["Hall A", "Hall B"]}
    assert taken(pub(lesson(0, "Hall A"), parts=parts)) == [row("Hall", "07:40", "08:20"), row("Hall A", "07:40", "08:20")]
    assert taken(pub(lesson(0, "Hall"), parts=parts)) == [row(r, "07:40", "08:20") for r in ("Hall", "Hall A", "Hall B")]

@t
def a_teacher_only_period_with_a_place_takes_it_as_a_duty():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA, BEN], week="Both", days=["Mon"], times=["07:00", "07:30"], place="MR1")
    nowhere = dict(duty, _id="d2", name="Planning time", place="", times=["09:00", "10:00"])
    got = taken(pub(periods=[duty, nowhere]))
    assert got == [row("MR1", "07:00", "07:30", "duty")], got     # two teachers in it: one row
    assert taken(pub(periods=[duty]), start=date(2027, 1, 5), end=date(2027, 1, 5)) == [], "not on a Tuesday"

@t
def approved_exams_and_events_take_their_rooms_and_waiting_ones_nothing():
    exam(); event()
    got = taken(pub(), SC.on_site())
    assert got == [row("Field", "07:40", "09:00", "event"), row("Hall", "07:40", "09:10", "exam")], got
    shutil.rmtree(SC.DIR)
    exam("waiting"); event("waiting")
    assert SC.on_site() == [] and taken(pub(), SC.on_site()) == []

@t
def a_lesson_an_exam_stops_frees_its_rooms():
    p = pub(lesson(0, "3-01", rain="LT2"), lesson(1, "4-01", classes=["4A"], level="Sec 4"))
    exam(room="Hall")
    got = taken(p, SC.on_site())
    assert got == [row("4-01", "07:40", "08:20"), row("Hall", "07:40", "09:10", "exam")], got

@t
def a_lesson_runs_unless_every_approved_copy_together_stops_all_its_classes():
    p = pub(lesson(0, "3-01", classes=["3A", "4A"]))
    exam(room="Hall")
    assert row("3-01", "07:40", "08:20") in taken(p, SC.on_site()), "4A is not sitting: the lesson runs"
    event(venues=())
    assert [r for r in taken(p, SC.on_site()) if r["room"] == "3-01"] == [], "3A sits the exam and 4A is at the event"

@t
def weekends_holidays_and_dates_outside_every_term_take_nothing():
    p = pub(*[lesson(d, "3-01", d=d) for d in range(10)])
    got = taken(p, start=date(2026, 12, 28), end=date(2027, 1, 24))
    days = sorted({r["date"] for r in got})
    want = ["2027-01-%02d" % d for d in (4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 19, 20, 21, 22)]   # not the 18th: a holiday
    assert days == want, days
    event(start="2027-01-08", end="2027-01-11")    # Fri to Mon, over a weekend
    got = taken(pub(), SC.on_site(), start=date(2027, 1, 8), end=date(2027, 1, 11))
    assert [r["date"] for r in got if r["what"] == "event"] == ["2027-01-08", "2027-01-11"], got

@t
def a_week_whose_special_timetable_could_not_be_laid_is_unsure_and_takes_nothing():
    from specials import overlay
    p = pub(lesson(0, "3-01"))
    exam()
    laid = store.Timetables(p, copies=[dict(id="x")], cal=CAL)
    real = overlay.lay_on
    def broken(*a, **k): raise ValueError("cannot be laid")
    overlay.lay_on = broken
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            got = HR.holds(laid, CAL, SC.on_site(), MON, date(2027, 1, 11))
    finally:
        overlay.lay_on = real
    assert got["unsure"] == ["2027-01-04", "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08", "2027-01-11"], got["unsure"]
    assert got["taken"] == [], got["taken"]
    assert HR.holds(p, CAL, SC.on_site(), MON, MON)["unsure"] == []

@t
def terms_echo_the_calendar_and_no_terms_take_nothing():
    got = HR.holds(pub(lesson(0, "3-01")), CAL, [], MON, MON)
    assert got["terms"] == [dict(name="Term 1", start="2027-01-04", end="2027-03-12", open=True),
                            dict(name="Term 2", start="2027-03-22", end="2027-05-28", open=False)], got["terms"]
    none = HR.holds(pub(lesson(0, "3-01")), {"terms": [], "holidays": []}, [], MON, MON)
    assert none["terms"] == [] and none["taken"] == [] and none["unsure"] == []

@t
def nothing_published_gives_only_the_terms():
    got = HR.holds(None, CAL, [], MON, MON)
    assert got == dict(venues=[], parts={}, terms=HR.holds(pub(), CAL, [], MON, MON)["terms"], taken=[], unsure=[]), got
    assert len(HR.stamp(None, CAL, [])) == 16

@t
def a_lesson_says_its_classes_and_subject_and_a_room_it_takes_only_when_wet():
    got = full(pub(lesson(0, "Field", rain="Hall", classes=("3A", "3B"))))
    whose = dict(classes=["3A", "3B"], subject=SECRET)
    assert got == [dict(row("Field", "07:40", "08:20"), wet=False, **whose), dict(row("Hall", "07:40", "08:20"), wet=True, **whose)], got

@t
def two_classes_back_to_back_or_together_in_a_room_are_two_rows():
    got = full(pub(lesson(0, "3-01", p=0, n=1), lesson(1, "3-01", p=1, n=1, classes=("3B",)), lesson(2, "3-01", p=2, n=1, classes=("3B",))))
    assert [(r["classes"], r["start"], r["end"]) for r in got] == [(["3A"], "07:40", "08:00"), (["3B"], "08:00", "08:40")], got
    got = full(pub(lesson(0, "3-01"), lesson(1, "3-01", classes=("3B",))))
    assert [(r["classes"], r["start"], r["end"]) for r in got] == [(["3A"], "07:40", "08:20"), (["3B"], "07:40", "08:20")], got

@t
def the_answer_names_no_teacher_student_exam_event_or_duty():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA], week="Both", days=["Mon"], times=["07:00", "07:30"], place="MR1")
    p = pub(lesson(0, "3-01", rain="Hall"), lesson(1, "4-01", p=6, classes=["4A"], level="Sec 4"), periods=[duty])
    exam(room="LT1"); event()
    got = HR.holds(p, CAL, SC.on_site(), MON, MON)
    assert "Field" in got["venues"] and "3-01" in got["venues"] and {"lesson", "duty", "exam", "event"} == {r["what"] for r in got["taken"]}
    for r in got["taken"]:
        assert set(r) == {"date", "room", "start", "end", "what"} | ({"classes", "subject", "wet"} | ({"lessons"} & set(r)) if r["what"] == "lesson" else set()), r
        assert all(len(h) == 16 and int(h, 16) >= 0 for h in r.get("lessons", ())), "a handle says nothing of its lesson"
    text = json.dumps(got)
    for name in ("Sec 3", "Sec 4", AISHA, BEN, "Grace", "Student", EXAM, EVENT, DUTY):
        assert name not in text, name

@t
def venues_are_the_rooms_and_the_room_parts_once_each_and_never_a_typed_place():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA], week="Both", days=["Mon"], times=["07:00", "07:30"], place="Mr Tan's office")
    tbc = dict(duty, _id="d3", place="TBC")
    nowhere = dict(duty, _id="d4", place="")
    p = pub(parts={"Hall": ["Hall A", "Hall B"], "Studio": ["mr1"]}, periods=[duty, tbc, nowhere])
    got = HR.holds(p, CAL, [], MON, MON)["venues"]
    rooms = [r["name"] for r in p["model"]["rooms"]]
    assert got[:len(rooms)] == rooms, "the timetable's own rooms first, in their order"
    assert got[len(rooms):] == ["Hall A", "Hall B", "Studio"], got[len(rooms):]   # MR1 and Hall are rooms already
    assert len({HR.key(v) for v in got}) == len(got), "no name twice, case and white space aside"
    assert HR.holds(p, CAL, [], MON, MON)["venues"] == got, "the same order every time"
    named = {HR.key(r["room"]) for r in taken(p)}
    assert named <= {HR.key(v) for v in got}, "every room a hold names is a venue"

@t
def a_teacher_only_place_that_is_not_a_room_is_never_sent():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA], week="Both", days=["Mon"], times=["07:00", "07:30"], place="Mr Tan's office")
    got = HR.holds(pub(periods=[duty]), CAL, [], MON, MON)
    assert got["taken"] == [], got["taken"]
    assert "Tan" not in json.dumps(got), "a typed place can name a person: it leaves the app nowhere"

@t
def a_teacher_only_place_written_otherwise_holds_the_room_under_its_own_name():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA], week="Both", days=["Mon"], times=["07:00", "07:30"], place=" mr 1 ")
    assert taken(pub(periods=[duty])) == [row("MR1", "07:00", "07:30", "duty")]
    part = dict(duty, place="hall a")                                      # a part of a combined venue holds the whole too
    got = taken(pub(parts={"Hall": ["Hall A", "Hall B"]}, periods=[part]))
    assert got == [row("Hall", "07:00", "07:30", "duty"), row("Hall A", "07:00", "07:30", "duty")], got

@t
def the_stamp_changes_whenever_the_answer_could():
    p = pub(lesson(0, "3-01"))
    cal = json.loads(json.dumps(CAL))
    first = HR.stamp(p, cal, SC.on_site())
    assert len(first) == 16 and HR.stamp(p, cal, SC.on_site()) == first
    cal["terms"][1]["open"] = True
    assert HR.stamp(p, cal, SC.on_site()) != first
    cal["terms"][1]["open"] = False
    p["model"]["lessons"][0]["room"] = "3-02"
    assert HR.stamp(p, cal, SC.on_site()) != first
    p["model"]["lessons"][0]["room"] = "3-01"
    assert HR.stamp(p, cal, SC.on_site()) == first
    e = exam("waiting")
    assert HR.stamp(p, cal, SC.on_site()) == first, "only waiting: nothing on the site changes"
    save(e)
    assert HR.stamp(p, cal, SC.on_site()) != first

@t
def a_whole_day_venue_is_held_to_the_end_of_that_date_s_own_day():
    from specials import overlay
    p = pub()
    event(venues=("Field",))
    e = SC.on_site()[0]
    e["days"] = {ISO: dict(levels=["Sec 4"], whole=True)}
    long = dict(p, model=dict(p["model"], NP=30))      # that date's timetable runs four periods longer than the main one
    laid = store.Timetables(p, copies=[dict(id="x")], cal=CAL)
    real = overlay.lay_on
    overlay.lay_on = lambda *a, **k: long
    try: got = HR.holds(laid, CAL, [e], MON, MON)["taken"]
    finally: overlay.lay_on = real
    assert got == [row("Field", "07:40", "17:40", "event")], got

@t
def a_lesson_an_exam_stops_for_its_first_period_holds_only_its_second():
    p = pub(lesson(0, "3-01", p=0, n=2))
    e = SC.new("exam", EXAM, ["Sec 3"], ISO, ISO, "Ms Grace Yeo", pub=F.sample_pub())
    e["days"] = {ISO: dict(levels=["Sec 3"], whole=False, **{"from": "07:40", "to": "08:00"})}
    e["made"] = dict(seats=[], unseated=[], published_at=None, duties=[])
    save(e)
    assert taken(p, SC.on_site()) == [row("3-01", "08:00", "08:20")]

@t
def a_room_change_or_a_swap_published_shows_the_new_room_not_the_old():
    """a room change and a swap are draft fixes (fixes.apply_one): a publish writes the lessons they made into the model, which
    store.at gives for every date, so holds reads them as the published page and the hub's lessons do. No dated swap sits apart"""
    p = pub(lesson(0, "3-01", p=0, n=2), lesson(1, "3-02", p=6, n=2, classes=["3B"]))
    spec = dict(p["model"]["setup"], venues=[dict(room="LT1")])
    made = fixes.apply(p["model"]["lessons"], [dict(kind="room", id=0, group="Entire Class", room="LT1"), dict(kind="swap", a=0, b=1)], spec, p["model"]["days"])
    assert made["problems"] == [], made["problems"]
    p["model"]["lessons"] = made["lessons"]
    got = taken(store.Timetables(p, cal=CAL))
    assert got == [row("3-02", "07:40", "08:20"), row("LT1", "09:40", "10:20")], got
    assert not [r for r in got if r["room"] == "3-01"]

KEY = "k" * 32
def hub(q="", key=KEY, published=None):
    old = store.published
    store.published = lambda: published
    try: return A.app.test_client().get("/api/hub/rooms" + q, headers={"X-Hub-Key": key} if key is not None else {})
    finally: store.published = old

def strikes(): return len(A.limiter.fails.get("127.0.0.1") or [])

@t
def the_hub_reads_rooms_with_its_key_and_nobody_signed_in():
    A.limiter.fails.clear()
    os.environ["HUB_API_KEY"] = KEY
    laid = store.Timetables(pub(lesson(0, "3-01")), cal=CAL)
    try:
        for key in (None, "x" * 32, "k" * 31):
            before = strikes()
            r = hub("?start=" + ISO, key=key, published=laid)
            assert r.status_code == 401 and "3-01" not in r.get_data(as_text=True) and "taken" not in r.get_json(), key
            assert strikes() == before + 1, "a wrong key counts toward the lock, as for the other hub reads"
        A.limiter.fails.clear()
        r = hub(f"?start={ISO}&end={ISO}", published=laid)
        got = r.get_json()
        assert r.status_code == 200 and strikes() == 0 and r.headers["Cache-Control"] == "private, no-store"
        assert set(got) == {"start", "end", "stamp", "venues", "parts", "terms", "taken", "unsure"}, got
        assert got["start"] == got["end"] == ISO and bare(got["taken"]) == [row("3-01", "07:40", "08:20")], got
        assert got["stamp"] == HR.stamp(laid, CAL, SC.on_site()) and got["terms"] == HR.holds(None, CAL, [], MON, MON)["terms"]
        assert hub(f"?start={ISO}&end={(MON + timedelta(days=61)).isoformat()}", published=laid).status_code == 200
        for bad in (f"start={ISO}&end=2027-01-03", f"start={ISO}&end={(MON + timedelta(days=62)).isoformat()}", "start=nope", "start=04/01/2027", "end=13/10/2026"):
            r = hub("?" + bad, published=laid)
            assert r.status_code == 400 and "taken" not in r.get_json(), bad
        real = RL.today
        RL.today = lambda: MON
        try: assert hub(published=laid).get_json()["start"] == ISO, "start left out: today"
        finally: RL.today = real
    finally:
        os.environ.pop("HUB_API_KEY", None)
        A.limiter.fails.clear()

@t
def a_schedule_file_that_cannot_be_read_is_a_503_with_no_rows():
    """an unreadable file could be an approved exam or event whose rooms would vanish from taken: the hub is told it could not
    be checked (any answer but 200), never a short list"""
    A.limiter.fails.clear()
    os.environ["HUB_API_KEY"] = KEY
    laid = store.Timetables(pub(lesson(0, "3-01")), cal=CAL)
    exam()
    os.makedirs(SC.DIR, exist_ok=True)
    path = os.path.join(SC.DIR, "broken1.json")
    with open(path, "w", encoding="utf-8") as f: f.write("{not json")
    try:
        r = hub(f"?start={ISO}&end={ISO}", published=laid)
        got = r.get_json()
        assert r.status_code == 503, r.status_code
        assert not {"taken", "venues", "parts", "terms", "unsure", "stamp"} & set(got), got
        assert "3-01" not in r.get_data(as_text=True) and "Hall" not in r.get_data(as_text=True)
        os.remove(path)
        r = hub(f"?start={ISO}&end={ISO}", published=laid)
        assert r.status_code == 200 and row("Hall", "07:40", "09:10", "exam") in r.get_json()["taken"]
    finally:
        if os.path.exists(path): os.remove(path)
        os.environ.pop("HUB_API_KEY", None)
        A.limiter.fails.clear()

@t
def with_nothing_published_the_hub_still_reads_the_calendar_s_terms():
    os.environ["HUB_API_KEY"] = KEY
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    try:
        r = hub(f"?start={ISO}&end={ISO}")
        got = r.get_json()
        assert r.status_code == 200 and got["taken"] == [] and got["venues"] == [] and got["unsure"] == [], got
        assert [x["name"] for x in got["terms"]] == ["Term 1", "Term 2"] and got["terms"][0]["open"] is True, got["terms"]
        assert hub("?start=nope").status_code == 400, "dates are read before the timetable"
    finally:
        os.environ.pop("HUB_API_KEY", None)
        os.remove(RS.PATH)

print(f"{COUNT} hub rooms tests passed")
