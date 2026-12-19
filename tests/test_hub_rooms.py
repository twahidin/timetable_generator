"""Plain-assert tests for what the school's hub is told about rooms (hubrooms.py): .venv/bin/python tests/test_hub_rooms.py"""
import contextlib, io, json, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="")
sys.path.insert(0, ROOT)
import hubrooms as HR, store  # noqa: E402
from datetime import date  # noqa: E402
from exams import fake as F, schedules as SC, approval as AP  # noqa: E402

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

def taken(p, copies=(), start=MON, end=MON, cal=CAL):
    return HR.holds(p, cal, list(copies), start, end)["taken"]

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
    assert got == dict(venues=[], terms=HR.holds(pub(), CAL, [], MON, MON)["terms"], taken=[], unsure=[]), got
    assert len(HR.stamp(None, CAL, [])) == 16

@t
def the_answer_names_rooms_and_never_a_class_subject_teacher_or_student():
    duty = dict(_id="d1", name=DUTY, all=False, depts=[], teachers=[AISHA], week="Both", days=["Mon"], times=["07:00", "07:30"], place="MR1")
    p = pub(lesson(0, "3-01", rain="Hall"), lesson(1, "4-01", p=6, classes=["4A"], level="Sec 4"), periods=[duty])
    exam(room="LT1"); event()
    got = HR.holds(p, CAL, SC.on_site(), MON, MON)
    assert "Field" in got["venues"] and "3-01" in got["venues"] and {"lesson", "duty", "exam", "event"} == {r["what"] for r in got["taken"]}
    assert all(set(r) == {"date", "room", "start", "end", "what"} for r in got["taken"])
    text = json.dumps(got)
    for name in ("3A", "4A", "Sec 3", "Sec 4", SECRET, AISHA, BEN, "Grace", "Student", EXAM, EVENT, DUTY):
        assert name not in text, name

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

print(f"{COUNT} hub rooms tests passed")
