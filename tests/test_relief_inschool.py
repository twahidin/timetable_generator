"""Plain-assert tests for scheduled hours: .venv/bin/python tests/test_relief_inschool.py"""
import copy, datetime, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from relief import calendar as C  # noqa: E402
from relief import inschool as S  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

CAL = dict(terms=[dict(name="Term 4", start="2026-09-07", end="2026-11-20", starts_as="Odd")],
           holidays=[dict(start="2026-10-23", end="2026-10-23", name="Deepavali")])
T1 = dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd", open=True, id="aaaa1111")
T2 = dict(name="Term 2", start="2027-03-22", end="2027-05-28", starts_as="Even", open=True, id="bbbb2222")
CAL27 = dict(terms=[T1, T2], holidays=[dict(start="2027-02-08", end="2027-02-09", name="New Year")])
D = datetime.date
TWO, ONE = day_names(2), day_names(1)
WD = ("Mon", "Tue", "Wed", "Thu", "Fri")
UNREAD = "The hours could not be read. Reload the page and try again."

IN = lambda a="", b="": dict(kind="in", start=a, end=b)
OUT = dict(kind="out", start="", end="")
SCHOOL = dict(kind="school", start="", end="")
M = lambda t: int(t[:2]) * 60 + int(t[3:])
def why(slot, a, b): return S.why_out(slot, M(a), M(b))

def hrs(week=None, dates=None, two=False):
    keys = [f"{w} {d}" for w in ("Odd", "Even") for d in WD] if two else list(WD)
    return dict(two=two, week={k: dict((week or {}).get(k, SCHOOL)) for k in keys}, dates=dates or {})

def clean(h, two=False, keep=(), days=None): return S.clean(h, T1, CAL27, days or (TWO if two else ONE), two, keep)

@t
def in_for_the_whole_relief():
    assert why(IN("", "13:00"), "12:00", "13:00") == ""
    assert why(IN("", "13:00"), "12:40", "13:20") == "Not in school then (in until 13:00)"
    assert why(IN("10:00", ""), "10:00", "10:30") == ""
    assert why(IN("10:00", ""), "09:30", "10:30") == "Not in school then (in from 10:00)"
    assert why(IN("10:00", "13:00"), "14:00", "14:30") == "Not in school then (in 10:00 to 13:00)"
    assert why(dict(kind="out", start="", end=""), "08:00", "08:30") == "Not in school that day"
    assert why(dict(kind="school", start="", end=""), "08:00", "20:00") == ""

@t
def the_week_is_the_one_school_day_works_out():
    for starts in ("Odd", "Even", None):
        cal = dict(terms=[dict(CAL["terms"][0], starts_as=starts)], holidays=CAL["holidays"])
        d, seen = D(2026, 9, 7), 0
        while d <= D(2026, 11, 20):
            name = C.school_day(cal, TWO, d)
            if name: assert name.startswith(C.odd_even(cal, d) + " "), (starts, d, name); seen += 1
            d += datetime.timedelta(days=1)
        assert seen == 54, seen
    assert C.school_day(CAL, TWO, D(2026, 10, 23)) is None and C.odd_even(CAL, D(2026, 10, 23)) == "Odd"    # a holiday still has a week
    assert C.odd_even(CAL, D(2026, 9, 14)) == "Even"
    assert C.odd_even(CAL, D(2026, 12, 1)) is None

@t
def a_different_date_comes_first():
    h = hrs(week=dict(Tue=OUT, Wed=IN("", "13:00")), dates={"2027-02-16": dict(SCHOOL), "2027-02-17": IN("10:00")})
    assert S.slot_on(h, CAL27, D(2027, 2, 16)) == SCHOOL
    assert S.slot_on(h, CAL27, D(2027, 2, 17)) == IN("10:00")
    assert S.slot_on(h, CAL27, D(2027, 2, 23)) == OUT
    assert S.slot_on(h, CAL27, D(2027, 2, 24)) == IN("", "13:00")
    assert S.slot_on(h, CAL27, D(2027, 2, 20)) == SCHOOL      # a Saturday
    assert S.slot_on(dict(two=False, week={}, dates={}), CAL27, D(2027, 2, 16)) == SCHOOL

@t
def odd_and_even_weeks():
    h = hrs(week={"Odd Tue": OUT, "Even Tue": IN("", "13:00")}, two=True)
    for starts, first, second in (("Odd", OUT, IN("", "13:00")), ("Even", IN("", "13:00"), OUT)):
        cal = dict(terms=[dict(T1, starts_as=starts)], holidays=[])
        assert S.slot_on(h, cal, D(2027, 1, 5)) == first, starts
        assert S.slot_on(h, cal, D(2027, 1, 12)) == second, starts
        settings = S.with_hours(dict(calendar=cal), "Ms A", T1["id"], h)      # no timetable's day names come into it
        assert S.of(settings, "Ms A", D(2027, 1, 5)) == first and S.of(settings, "Ms A", D(2027, 1, 12)) == second, starts

@t
def hours_belong_to_their_term():
    settings = S.with_hours(dict(calendar=CAL27), "Ms A", T1["id"], hrs(week=dict(Tue=OUT)))
    assert S.of(settings, "Ms A", D(2027, 2, 16)) == OUT
    assert S.of(settings, "Ms A", D(2027, 3, 23)) is None       # the next term
    assert S.of(settings, "Ms A", D(2027, 3, 16)) is None       # between terms
    assert S.of(settings, "Ms B", D(2027, 2, 16)) is None
    for other in (dict(T1, id="cccc3333"), {k: v for k, v in T1.items() if k != "id"}):
        assert S.of(dict(settings, calendar=dict(terms=[other], holidays=[])), "Ms A", D(2027, 2, 16)) is None

@t
def nothing_confirmed_never_raises():
    base = dict(calendar=CAL27)
    day = D(2027, 2, 16)
    bad_hours = [None, [], "x", {}, dict(two=False, week=None, dates={}), dict(two=False, week={}, dates=[]), dict(two=False, week=dict(Tue="out"), dates={}),
                 dict(two=False, week=dict(Tue=dict(kind="away")), dates={}), dict(two=False, week=dict(Tue=IN("1pm")), dates={}),
                 dict(two=False, week={}, dates={"2027-02-16": None})]
    bad = [None, [], "x", {}, dict(people=None), dict(people=[]), dict(people={"Ms A": None}), dict(people={"Ms A": []}), dict(people={"Ms A": {}})]
    bad += [dict(people={"Ms A": {T1["id"]: h}}) for h in bad_hours]
    assert S.of(base, "Ms A", day) is None
    for v in bad: assert S.of(dict(base, in_hours=v), "Ms A", day) is None, v
    assert S.of(dict(in_hours=dict(people={"Ms A": {T1["id"]: hrs()}})), "Ms A", day) is None      # no calendar

@t
def only_an_in_slot_needs_times():
    for slot, got in ((dict(kind="out"), OUT), (dict(kind="school"), SCHOOL), (dict(kind="in", end="13:00"), IN("", "13:00")),
                      (dict(kind="in", start="10:00"), IN("10:00"))):
        settings = S.with_hours(dict(calendar=CAL27), "Ms A", T1["id"], dict(two=False, week=dict(Tue=slot), dates={}))
        assert S.of(settings, "Ms A", D(2027, 2, 16)) == got, slot

@t
def with_hours_changes_nothing_it_is_given():
    first = hrs(week=dict(Tue=OUT))
    settings = dict(calendar=CAL27, in_hours=dict(people={"Ms A": {T2["id"]: hrs()}, "Ms B": {T1["id"]: hrs()}}, unread=True))
    settings["calendar"] = copy.deepcopy(CAL27)
    before, given = copy.deepcopy(settings), copy.deepcopy(first)
    got = S.with_hours(settings, "Ms A", T1["id"], first)
    assert settings == before and first == given
    assert S.of(got, "Ms A", D(2027, 2, 16)) == OUT
    assert set(got["in_hours"]["people"]) == {"Ms A", "Ms B"} and set(got["in_hours"]["people"]["Ms A"]) == {T1["id"], T2["id"]}
    assert got["in_hours"]["unread"] is True and got["calendar"] == before["calendar"]
    got["in_hours"]["people"]["Ms B"].clear()
    got["calendar"]["terms"][0]["name"] = "Changed"
    first["week"]["Tue"]["kind"] = "school"
    assert settings == before and S.of(got, "Ms A", D(2027, 2, 16)) == OUT
    for none in ({}, dict(in_hours=None), dict(in_hours=[]), dict(in_hours=dict(people=None))):
        start = copy.deepcopy(none)
        got = S.with_hours(dict(none, calendar=CAL27), "Ms A", T1["id"], hrs(week=dict(Tue=OUT)))
        assert none == start and got["in_hours"]["unread"] is False and S.of(got, "Ms A", D(2027, 2, 16)) == OUT, none

@t
def what_clean_gives_back():
    h = dict(two=False, extra=1, week=dict(Mon=IN("07:30", "13:00"), Tue=IN(), Wed=dict(kind="out", start="08:00", note="x"), Sat=OUT, **{"Odd Mon": OUT}),
             dates={"2027-02-16": dict(SCHOOL), "2027-02-17": IN()})
    given = copy.deepcopy(h)
    got = clean(h)
    assert got == dict(two=False, week=dict(Mon=IN("07:30", "13:00"), Tue=SCHOOL, Wed=OUT, Thu=SCHOOL, Fri=SCHOOL),
                       dates={"2027-02-16": SCHOOL, "2027-02-17": SCHOOL}), got
    assert h == given and clean(got) == got
    assert clean({}) == hrs()
    got = clean(dict(two=True, week={"Even Fri": OUT, "Mon": OUT}), two=True)
    assert got == hrs(week={"Even Fri": OUT}, two=True), got
    assert clean(dict(two=False, week=dict(Mon=OUT)), two=True) == hrs(week=dict(Mon=OUT))      # one pattern for both weeks

@t
def what_clean_refuses():
    for a, b in (("13:00", "13:00"), ("13:00", "10:00")):
        raises(ValueError, lambda: clean(dict(week=dict(Mon=IN(a, b)))), "On Mon, the from time must be before the to time.")
    raises(ValueError, lambda: clean(dict(week={"Odd Tue": IN("13:00", "10:00")}, two=True), two=True), "On Odd Tue, the from time must be before the to time.")
    raises(ValueError, lambda: clean(dict(dates={"2027-02-16": IN("13:00", "10:00")})), "On Tue 16 Feb, the from time must be before the to time.")
    for bad in ("1pm", "24:00", "9:00", "13:00\n"):
        raises(ValueError, lambda: clean(dict(week=dict(Mon=IN(bad)))), f"On Mon, {bad} is not a time like 15:00.")
        raises(ValueError, lambda: clean(dict(week=dict(Mon=IN("", bad)))), f"On Mon, {bad} is not a time like 15:00.")
    for bad in ([], None, "x", dict(week=[]), dict(week=None), dict(dates=[]), dict(two="yes"), dict(week=dict(Mon="out")), dict(week=dict(Mon=None)),
                dict(week=dict(Mon={})), dict(week=dict(Mon=dict(kind="away"))), dict(week=dict(Mon=dict(kind=["in"]))), dict(week=dict(Mon=IN(None))),
                dict(week=dict(Mon=IN(730))), dict(dates={"2027-02-16": "out"})):
        raises(ValueError, lambda: clean(bad), UNREAD)
    raises(ValueError, lambda: clean(dict(two=True)), "The timetable has no odd and even weeks.")

@t
def which_dates_clean_takes():
    for iso, said in (("2027-03-23", "Tue 23 Mar is not in Term 1."), ("2027-02-08", "Mon 8 Feb is not a school day in the calendar."),
                      ("2027-02-20", "Sat 20 Feb is not a school day in the calendar."), ("2027-02-30", "2027-02-30 is not a date."),
                      ("20270216", "20270216 is not a date."), ("soon", "soon is not a date.")):
        assert S.date_why(iso, T1, CAL27, ONE) == said, S.date_why(iso, T1, CAL27, ONE)
        raises(ValueError, lambda: clean(dict(dates={iso: OUT})), said)
    assert S.date_why("2027-02-16", T1, CAL27, ONE) == "" and S.date_why("2027-02-16", T1, CAL27, TWO) == ""
    assert S.date_why("2027-02-16", T1, CAL27, ["Mon"]) == "Tue 16 Feb is not a school day in the calendar."     # not a day of the timetable
    for iso in ("2027-02-08", "2027-03-23"):       # on record already: kept
        assert clean(dict(dates={iso: OUT}), keep=[iso])["dates"] == {iso: OUT}
    raises(ValueError, lambda: clean(dict(dates={"soon": OUT}), keep=["soon"]), "soon is not a date.")
    raises(ValueError, lambda: clean(dict(dates={"2027-02-08": IN("x")}), keep=["2027-02-08"]), "On Mon 8 Feb, x is not a time like 15:00.")


print(f"{COUNT} scheduled hours tests passed")
