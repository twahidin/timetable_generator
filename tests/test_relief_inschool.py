"""Plain-assert tests for scheduled hours: .venv/bin/python tests/test_relief_inschool.py"""
import copy, datetime, io, json, logging, os, secrets, shutil, sys, tempfile, urllib.parse, zipfile
for k in ("HEADS_CODE", "SCHOOL_TZ", "RELIEF_JOBS"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",      # before store is imported: the tests write there
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from relief import calendar as C  # noqa: E402
from relief import inschool as S  # noqa: E402
from relief import incsv as V  # noqa: E402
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


@t
def only_plain_digits_are_digits():
    raises(ValueError, lambda: clean(dict(week=dict(Mon=IN("1３:00")))), "On Mon, 1３:00 is not a time like 15:00.")
    assert not S._ISO.match("２027-02-16") and not S._TIME.match("13:0０")

# ---------------------------------------------------------------- the record

TID = T1["id"]
AT = lambda n: f"2027-01-04T08:00:{n:02d}+08:00"
NOT_ASKED = "The relief team has not asked for these hours."
LOCKED = "Your hours are with the relief team. Ask to change them first."
MOVED = "These hours were changed while you were looking. Check them again."
NOT_WAITING = "These hours are not waiting to be confirmed."
DAMAGED = "The scheduled hours could not be read. Tell the timetable committee."
H1, H2, H3 = hrs(week=dict(Tue=OUT)), hrs(week=dict(Wed=IN("", "13:00"))), hrs(dates={"2027-02-16": dict(OUT)})

def fresh():
    if os.path.exists(S.PATH): os.remove(S.PATH)

def entry(name="Ms A", term=TID): return S.read()[0][name][term]
def in_force(name="Ms A"): return S.confirmed()["people"].get(name, {}).get(TID)
def disk():
    with open(S.PATH, "rb") as f: return f.read()

def asked(*names):
    fresh()
    S.ask(list(names) or ["Ms A"], TID, "Team", AT(0))

def confirmed_h1():
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.confirm("Ms A", TID, AT(1), "Team", AT(2))

@t
def the_record_lives_under_the_data_folder():
    fresh()
    assert S.PATH == os.path.join(os.environ["DATA_DIR"], "relief", "school_hours.json")
    assert S.read() == ({}, False) and S.confirmed() == dict(people={}, unread=False)

@t
def sent_hours_do_not_count_until_confirmed():
    asked()
    given = copy.deepcopy(H1)
    S.send("Ms A", TID, given, "Ms A", AT(1))
    assert entry()["sent"] == dict(hours=H1, by="Ms A", at=AT(1)) and S.waiting(entry())
    assert S.confirmed() == dict(people={}, unread=False)
    S.confirm("Ms A", TID, AT(1), "Team", AT(2))
    assert S.confirmed() == dict(people={"Ms A": {TID: H1}}, unread=False)
    assert entry()["sent"] is None and entry()["confirmed"] == dict(hours=H1, by="Team", at=AT(2)) and not S.waiting(entry())
    settings = dict(calendar=CAL27, in_hours=S.confirmed())
    assert S.of(settings, "Ms A", D(2027, 2, 16)) == OUT
    S.open_up("Ms A", TID, "Team", AT(3))
    S.send("Ms A", TID, H2, "Ms A", AT(4))
    assert in_force() == H1 and S.waiting(entry())
    S.confirm("Ms A", TID, AT(4), "Team", AT(5))
    assert in_force() == H2

@t
def sent_hours_are_locked():
    asked()
    assert S.may_send(entry())
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    before = disk()
    assert not S.may_send(entry())
    raises(ValueError, lambda: S.send("Ms A", TID, H2, "Ms A", AT(2)), LOCKED)
    assert disk() == before
    S.confirm("Ms A", TID, AT(1), "Team", AT(2))
    assert not S.may_send(entry())
    raises(ValueError, lambda: S.send("Ms A", TID, H2, "Ms A", AT(3)), LOCKED)
    S.ask_change("Ms A", TID, "Fridays off", "Ms A", AT(3))
    S.open_up("Ms A", TID, "Team", AT(4))
    assert S.may_send(entry())
    S.send("Ms A", TID, H2, "Ms A", AT(5))
    e = entry()
    assert e["opened"] is None and e["change"] is None and e["back"] is None and e["kept"] is None and not S.may_send(e)
    S.send_back("Ms A", TID, AT(5), "Which Wednesday?", "Team", AT(6))
    assert S.may_send(entry())

@t
def asking_to_change():
    asked()
    raises(ValueError, lambda: S.ask_change("Ms A", TID, "Fridays", "Ms A", AT(1)), "You can change your hours now: change them and send them.")
    confirmed_h1()
    for note, said in (("", "Say what will change."), ("  \n", "Say what will change."), (None, "Say what will change."),
                       ("x" * 301, "Keep it under 300 characters.")):
        raises(ValueError, lambda: S.ask_change("Ms A", TID, note, "Ms A", AT(3)), said)
    S.ask_change("Ms A", TID, "  " + "x" * 300 + " ", "Ms A", AT(3))
    assert entry()["change"] == dict(note="x" * 300, by="Ms A", at=AT(3)) and in_force() == H1 and not S.may_send(entry())
    S.keep("Ms A", TID, "Team", AT(4))
    assert entry()["change"] is None and entry()["kept"] == dict(by="Team", at=AT(4)) and not S.may_send(entry()) and in_force() == H1
    raises(ValueError, lambda: S.keep("Ms A", TID, "Team", AT(5)), "There is no request to change these hours.")
    S.ask_change("Ms A", TID, "x", "Ms A", AT(5))
    assert entry()["kept"] is None
    S.open_up("Ms A", TID, "Team", AT(6))
    assert entry()["change"] is None and entry()["opened"] == dict(by="Team", at=AT(6)) and S.may_send(entry()) and in_force() == H1
    confirmed_h1()                                   # no request needed
    S.open_up("Ms A", TID, "Team", AT(3))
    assert S.may_send(entry())
    asked()                                          # hours still waiting are taken off waiting and kept in the form
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.open_up("Ms A", TID, "Team", AT(2))
    assert entry()["sent"] == dict(hours=H1, by="Ms A", at=AT(1)) and not S.waiting(entry())
    raises(ValueError, lambda: S.confirm("Ms A", TID, AT(1), "Team", AT(3)), NOT_WAITING)

@t
def hours_open_already_are_not_opened_again():
    """no new stamp, so the teacher hears of it once (relief/tell.py goes by the stamp)"""
    def twice():
        before = disk()
        S.open_up("Ms A", TID, "Other", AT(9))
        assert disk() == before and S.may_send(entry())
    asked(); twice()                                 # nothing sent yet: open from the start
    confirmed_h1(); S.open_up("Ms A", TID, "Team", AT(3)); twice()
    S.send("Ms A", TID, H2, "Ms A", AT(4)); S.send_back("Ms A", TID, AT(4), "Which day?", "Team", AT(5)); twice()
    data = json.loads(disk())                        # sent back with a request still standing, as send_back once left it
    data["people"]["Ms A"][TID]["change"] = dict(note="Fridays off", by="Ms A", at=AT(5))
    S.store.write_json(S.PATH, data)
    S.open_up("Ms A", TID, "Team", AT(9))
    e = entry()
    assert e["change"] is None and e["opened"] is None and e["back"]["note"] == "Which day?" and e["sent"]["hours"] == H2

@t
def confirm_leaves_a_request_to_change_standing():
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.ask_change("Ms A", TID, "Fridays off", "Ms A", AT(2))
    S.confirm("Ms A", TID, AT(1), "Team", AT(3))
    assert entry()["change"]["note"] == "Fridays off" and in_force() == H1

@t
def confirm_only_what_was_shown():
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.fill_in("Ms A", TID, H2, AT(1), "Team", AT(2))
    before = disk()
    raises(ValueError, lambda: S.confirm("Ms A", TID, AT(1), "Team", AT(3)), MOVED)
    raises(ValueError, lambda: S.send_back("Ms A", TID, AT(1), "No", "Team", AT(3)), MOVED)
    assert disk() == before

@t
def a_fill_in_replaces_only_what_was_shown():
    """sent_at: the stamp of the sent hours the page showed, None for none"""
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))           # sent while the team filled in
    before = disk()
    for shown in (None, AT(0), "x", 5, [AT(1)]): raises(ValueError, lambda: S.fill_in("Ms A", TID, H2, shown, "Team", AT(2)), MOVED)
    assert disk() == before
    S.fill_in("Ms A", TID, H2, AT(1), "Team", AT(2))
    assert entry()["sent"] == dict(hours=H2, by="Team", at=AT(2))
    S.confirm("Ms A", TID, AT(2), "Other", AT(3))    # confirmed while the team filled in again
    before = disk()
    raises(ValueError, lambda: S.fill_in("Ms A", TID, H3, AT(2), "Team", AT(4)), MOVED)
    assert disk() == before
    S.fill_in("Ms A", TID, H3, None, "Team", AT(4))
    assert entry()["sent"]["hours"] == H3 and in_force() == H2

@t
def a_new_send_never_has_the_old_stamp():
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.fill_in("Ms A", TID, H2, AT(1), "Team", AT(1))
    assert entry()["sent"]["at"] == AT(2)
    S.fill_in("Ms A", TID, H3, AT(2), "Team", AT(1))        # a third in the same second
    assert entry()["sent"]["at"] == AT(3)
    for old in (AT(1), AT(2)): raises(ValueError, lambda: S.confirm("Ms A", TID, old, "Team", AT(4)), MOVED)
    S.send_back("Ms A", TID, AT(3), "No", "Team", AT(4))
    S.send("Ms A", TID, H1, "Ms A", AT(3))
    assert entry()["sent"]["at"] == AT(4)

@t
def sent_back_with_a_note():
    confirmed_h1()
    S.open_up("Ms A", TID, "Team", AT(3))
    S.send("Ms A", TID, H2, "Ms A", AT(4))
    for note, said in (("", "Say what to change."), (" ", "Say what to change."), ("x" * 301, "Keep it under 300 characters.")):
        raises(ValueError, lambda: S.send_back("Ms A", TID, AT(4), note, "Team", AT(5)), said)
    S.send_back("Ms A", TID, AT(4), " Which day? ", "Team", AT(5))
    e = entry()
    assert e["back"] == dict(note="Which day?", by="Team", at=AT(5)) and e["sent"]["hours"] == H2
    assert not S.waiting(e) and S.may_send(e) and in_force() == H1
    for f in (lambda: S.confirm("Ms A", TID, AT(4), "Team", AT(6)), lambda: S.send_back("Ms A", TID, AT(4), "No", "Team", AT(6))):
        raises(ValueError, f, NOT_WAITING)
    S.send("Ms A", TID, H2, "Ms A", AT(7))
    assert entry()["back"] is None and S.waiting(entry())

@t
def sending_back_answers_a_request_to_change():
    asked()
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    S.ask_change("Ms A", TID, "Fridays off", "Ms A", AT(2))
    S.send_back("Ms A", TID, AT(1), "Put Friday in", "Team", AT(3))
    assert entry()["change"] is None and entry()["back"]["note"] == "Put Friday in" and S.may_send(entry())

@t
def only_someone_asked():
    asked()
    for name, term in (("Ms B", TID), ("Ms A", T2["id"])):
        for f in (lambda: S.send(name, term, H1, name, AT(1)), lambda: S.fill_in(name, term, H1, None, "Team", AT(1)),
                  lambda: S.confirm(name, term, AT(1), "Team", AT(1)), lambda: S.send_back(name, term, AT(1), "No", "Team", AT(1)),
                  lambda: S.ask_change(name, term, "x", name, AT(1)), lambda: S.open_up(name, term, "Team", AT(1)),
                  lambda: S.keep(name, term, "Team", AT(1)), lambda: S.remove(name, term, None)):
            raises(ValueError, f, NOT_ASKED)
    raises(ValueError, lambda: S.confirm("Ms A", TID, None, "Team", AT(1)), NOT_WAITING)      # asked, nothing sent

@t
def asking_twice_keeps_the_first():
    fresh()
    assert S.ask(["Ms A", "Ms B", "Ms A"], TID, "Team", AT(0)) == ["Ms A", "Ms B"]
    assert entry() == dict(asked=dict(by="Team", at=AT(0)), sent=None, confirmed=None, back=None, change=None, opened=None, kept=None)
    S.send("Ms A", TID, H1, "Ms A", AT(1))
    assert S.ask(["Ms A", "Ms C"], TID, "Other", AT(2)) == ["Ms C"]
    assert entry()["asked"] == dict(by="Team", at=AT(0)) and entry()["sent"]["hours"] == H1
    assert S.ask(["Ms A"], T2["id"], "Team", AT(3)) == ["Ms A"]
    before = disk()
    assert S.ask(["Ms A"], TID, "Team", AT(4)) == [] and disk() == before
    for names, term in (([""], TID), (["Ms D", None], TID), (["Ms D"], ""), (["Ms D"], None)):
        raises(ValueError, lambda: S.ask(names, term, "Team", AT(5)), "Choose a teacher and a term.")
    assert disk() == before

@t
def the_team_can_fill_in_and_remove():
    confirmed_h1()
    S.ask_change("Ms A", TID, "Fridays off", "Ms A", AT(3))
    S.fill_in("Ms A", TID, H2, None, "Team", AT(4))        # locked, and filled in all the same
    e = entry()
    assert e["sent"] == dict(hours=H2, by="Team", at=AT(4)) and e["change"] is None and S.waiting(e) and in_force() == H1
    S.send_back("Ms A", TID, AT(4), "No", "Team", AT(5))
    S.open_up("Ms A", TID, "Team", AT(6))
    S.fill_in("Ms A", TID, H3, AT(4), "Team", AT(7))
    e = entry()
    assert e["back"] is None and e["opened"] is None and S.waiting(e) and in_force() == H1
    S.ask(["Ms A"], T2["id"], "Team", AT(8))
    for shown in (None, AT(4)): raises(ValueError, lambda: S.remove("Ms A", TID, shown), S.MOVED)      # other hours than those sent now
    assert entry() == e
    S.remove("Ms A", TID, AT(7))
    assert set(S.read()[0]["Ms A"]) == {T2["id"]} and in_force() is None
    raises(ValueError, lambda: S.remove("Ms A", T2["id"], AT(7)), S.MOVED)      # nothing is sent there
    S.remove("Ms A", T2["id"], None)
    assert S.read() == ({}, False)

@t
def hours_that_cannot_be_read_are_never_written():
    asked()
    before = disk()
    for bad in (None, {}, dict(two=False, week=dict(Mon=OUT), dates={}), hrs(week=dict(Mon=dict(kind="away")))):
        raises(ValueError, lambda: S.send("Ms A", TID, bad, "Ms A", AT(1)), UNREAD)
        raises(ValueError, lambda: S.fill_in("Ms A", TID, bad, None, "Team", AT(1)), UNREAD)
    assert disk() == before

@t
def a_damaged_file_is_left_alone():
    confirmed_h1()
    S.open_up("Ms A", TID, "Team", AT(3))
    S.send("Ms A", TID, hrs(two=True), "Ms A", AT(4))
    S.ask(["Ms B"], TID, "Team", AT(5))
    good = json.loads(disk())
    def put(raw):
        with open(S.PATH, "wb") as f: f.write(raw)
    def hurt(change):
        d = copy.deepcopy(good)
        change(d, d["people"]["Ms A"][TID])
        return json.dumps(d).encode()
    bad = [b"", b"not json", b"[]", b"{}", b"null", b'{"people": []}', b'{"people": {"Ms A": []}}', b'{"people": {"Ms A": {}}}', b"\xff\xfe\x00"]
    bad += [hurt(f) for f in (
        lambda d, e: d["people"].update({"": d["people"]["Ms A"]}), lambda d, e: d["people"]["Ms A"].update({"": e}),
        lambda d, e: d["people"]["Ms A"].update({TID: None}), lambda d, e: e.pop("asked"), lambda d, e: e.update(asked=None),
        lambda d, e: e.pop("sent"), lambda d, e: e.pop("confirmed"), lambda d, e: e.update(asked=dict(by="Team")),
        lambda d, e: e["sent"].update(at="today"), lambda d, e: e["sent"].update(by=None), lambda d, e: e.update(opened="yes"),
        lambda d, e: e.update(back=dict(by="Team", at=AT(1))), lambda d, e: e["confirmed"].pop("hours"),
        lambda d, e: e["confirmed"]["hours"]["week"].update(Tue=dict(kind="away")), lambda d, e: e["confirmed"]["hours"]["week"].pop("Tue"),
        lambda d, e: e["confirmed"]["hours"].update(two="no"), lambda d, e: e["confirmed"]["hours"].pop("dates"),
        lambda d, e: e["confirmed"]["hours"]["dates"].update({"soon": OUT}),
        lambda d, e: e["sent"]["hours"]["week"].update({"Even Fri": IN("1pm")}), lambda d, e: e["sent"]["hours"]["dates"].update({"2027-02-16": None}))]
    changes = (lambda: S.ask(["Ms C"], TID, "Team", AT(9)), lambda: S.send("Ms B", TID, H1, "Ms B", AT(9)),
               lambda: S.fill_in("Ms B", TID, H1, None, "Team", AT(9)), lambda: S.ask_change("Ms A", TID, "x", "Ms A", AT(9)),
               lambda: S.open_up("Ms A", TID, "Team", AT(9)), lambda: S.keep("Ms A", TID, "Team", AT(9)),
               lambda: S.confirm("Ms A", TID, AT(4), "Team", AT(9)), lambda: S.send_back("Ms A", TID, AT(4), "No", "Team", AT(9)),
               lambda: S.remove("Ms B", TID, None))
    for raw in bad:
        put(raw)
        assert S.read() == ({}, True), raw
        assert S.confirmed() == dict(people={}, unread=True), raw
        for f in changes: raises(ValueError, f, DAMAGED)
        assert disk() == raw, raw
    put(hurt(lambda d, e: (d.update(extra=1), e.update(extra=2))))       # keys it does not know are fine, and are kept
    assert S.read()[1] is False
    S.ask(["Ms C"], TID, "Team", AT(9))
    after = json.loads(disk())
    assert after["extra"] == 1 and after["people"]["Ms A"][TID]["extra"] == 2

# ---------------------------------------------------------------- the CSV form

HEAD = "Day or date,In or not,From,To"
NOT_FORM = [(1, "This is not the CSV form. Download the form and use that.")]

def csv_bytes(*lines, sep=",", end="\r\n"): return end.join(x.replace(",", sep) for x in (HEAD, *lines)).encode("utf-8-sig")

def bad_rows(raw, two=False, date_ok=None):
    try: V.read(raw, two, date_ok)
    except V.Unreadable as e: return e.rows
    raise AssertionError("did not raise")

@t
def the_form_reads_back():
    one = hrs(week=dict(Mon=IN("07:30", "13:00"), Wed=OUT, Thu=IN("10:00")))
    two = hrs(week={"Odd Tue": OUT, "Even Fri": IN("", "13:00")}, two=True)
    dated = hrs(dates={"2027-02-24": IN("07:30", "12:00"), "2027-02-16": dict(OUT), "2027-02-17": dict(SCHOOL)})
    for h in (one, two, dated, hrs(), hrs(two=True)):
        text = V.form(h)
        assert text.startswith("\ufeff" + HEAD + "\r\n") and text.endswith("\r\n") and text.count("\n") == text.count("\r\n")
        assert V.read(text.encode("utf-8"), h["two"]) == h, text
    assert V.form(one).splitlines()[1:4] == ["Mon,In,07:30,13:00", "Tue,In,,", "Wed,Not in,,"]
    assert V.form(two).splitlines()[1] == "Odd Mon,In,,"
    assert [x.split(",")[0] for x in V.form(dated).splitlines()[6:]] == ["2027-02-16", "2027-02-17", "2027-02-24"]
    bare = dict(two=False, week=dict(Tue=dict(kind="out"), Wed=dict(kind="in", end="13:00")), dates={})      # as a stored slot may be
    assert V.form(bare).splitlines()[1:4] == ["Mon,In,,", "Tue,Not in,,", "Wed,In,,13:00"]
    assert V.read(V.form(one).encode("utf-8"), True) == one      # plain days on a two-week timetable: the weeks do not differ

@t
def what_excel_does():
    for said in ("16/2/2027", "16/2/27", "2027-02-16", "16/02/2027"):
        assert V.read(csv_bytes(f"{said},Not in,,"), False)["dates"] == {"2027-02-16": OUT}, said
    for said, got in (("13.00", "13:00"), ("13", "13:00"), ("13:00:00", "13:00"), ("1:00 PM", "13:00"), ("1.00", "13:00"), ("1", "13:00"),
                      ("1.3", "13:30"), ("13:30:00", "13:30"), ("1:30 pm", "13:30"), ("7.3", "07:30"), ("6:45", "06:45"), ("5.00", "17:00"),
                      ("6", "06:00"), ("1:00 AM", "01:00"), ("12:00 PM", "12:00"), ("12:00 am", "00:00"), ("1:00p.m.", "13:00")):
        assert V.read(csv_bytes(f"Mon,In,,{said}"), False)["week"]["Mon"] == IN("", got), said
        assert V.read(csv_bytes(f"Mon,In,{said},"), False)["week"]["Mon"] == IN(got), said
    want = hrs(week=dict(Mon=IN("07:30", "13:00"), Tue=OUT), dates={"2027-02-16": dict(OUT)})
    rows = ("  MON , in ,7.30, 1.00 ", "tue,NOT  IN,,", "", "16/2/2027,not in,,", ",,,", "   ,,,")
    for sep in (",", ";", "\t"):
        for end in ("\r\n", "\n", "\r"):
            assert V.read(csv_bytes(*rows, sep=sep, end=end), False) == want, (sep, end)
    assert V.read(csv_bytes("Mon,Not in").replace(b"\xef\xbb\xbf", b""), False)["week"]["Mon"] == OUT      # no mark, short row
    assert V.read(csv_bytes("Mon,Not in,,,,"), False)["week"]["Mon"] == OUT                             # trailing empty cells
    assert V.read(csv_bytes(), False) == hrs()                                                         # days left out: school hours
    got = V.read(csv_bytes("odd  mon,Not in,,", "EVEN Fri,In,,13:00"), True)
    assert got == hrs(week={"Odd Mon": OUT, "Even Fri": IN("", "13:00")}, two=True), got

@t
def longer_weekday_names():
    for day, names in dict(Mon=("Monday", "MONDAY"), Tue=("Tues", "tuesday"), Wed=("Weds", "Wednesday"), Thu=("Thur", "Thurs", "THURSDAY"), Fri=("Friday",)).items():
        for said in names:
            assert V.read(csv_bytes(f"{said},Not in,,"), False) == hrs(week={day: OUT}), said
            assert V.read(csv_bytes(f"odd  {said},Not in,,"), True) == hrs(week={f"Odd {day}": OUT}, two=True), said
    assert bad_rows(csv_bytes("Monday,In,,", "Mon,In,,")) == [(3, "Mon is already in row 2.")]
    for said in ("Sat", "Saturday", "Mond", "Mondays", "Mon Tue", "Odd Sunday", "2/16/2027"):
        assert bad_rows(csv_bytes(f"{said},In,,"), True) == [(2, f"{said} is not a weekday or a date. Write Mon, Tue, Wed, Thu or Fri, or a date like 16/2/2027.")], said
    assert [x.split(",")[0] for x in V.form(hrs()).splitlines()[1:]] == list(S.WEEKDAYS), "the form keeps the short names"

@t
def each_bad_row_is_named():
    raw = csv_bytes("Mun,In,,",                  # 2
                    "Mon,maybe,,",               # 3
                    "Tue,In,25:00,",             # 4
                    "Wed,Not in,07:30,",         # 5
                    "Thu,In,,",                  # 6
                    "",                          # 7
                    "Thu,Not in,,",              # 8
                    "2/16/2027,Not in,,")        # 9
    assert bad_rows(raw) == [
        (2, "Mun is not a weekday or a date. Write Mon, Tue, Wed, Thu or Fri, or a date like 16/2/2027."), (3, "Write In or Not in in the second column."),
        (4, "25:00 is not a time like 15:00."), (5, "Not in has no times: clear From and To, or write In."),
        (8, "Thu is already in row 6."), (9, "2/16/2027 is not a weekday or a date. Write Mon, Tue, Wed, Thu or Fri, or a date like 16/2/2027.")], bad_rows(raw)
    assert bad_rows(csv_bytes("16/2/2027,Not in,,", "2027-02-16,In,,")) == [(3, "Tue 16 Feb is already in row 2.")]
    assert bad_rows(csv_bytes("Mon,In,13:00,10:00", "Tue,In,13:00,13:00")) == [
        (2, "The from time must be before the to time."), (3, "The from time must be before the to time.")]
    for bad in ("13:60", "1pm2", "0 pm", "13 pm", "1３:00", "13:00:30", "1:3", "0.5625", "noon"):
        assert bad_rows(csv_bytes(f"Mon,In,{bad},")) == [(2, f"{bad} is not a time like 15:00.")], bad
    assert bad_rows(csv_bytes("Mon,In,07,30,13,00")) == [(2, "There is something after the To column.")]
    assert bad_rows(csv_bytes("Mon,,,")) == [(2, "Write In or Not in in the second column.")]
    assert bad_rows(csv_bytes(",In,,")) == [(2, "Write a weekday or a date in the first column.")]
    assert [n for n, _ in bad_rows((HEAD + "\r\nMon,In,,\r\nTue,In,1\u00bd,\r\n").encode("cp1252"))] == [3]      # as Excel saves it

@t
def odd_and_even_rows():
    none = "The timetable has no odd and even weeks."
    mixed = "Write Odd or Even before every weekday, or before none of them."
    assert bad_rows(csv_bytes("Mon,In,,", "Odd Mon,Not in,,", "Even Tue,In,,"), False) == [(3, none), (4, none)]
    assert bad_rows(csv_bytes("Mon,In,,", "Odd Tue,Not in,,", "Wed,In,,"), True) == [(3, mixed)]
    assert bad_rows(csv_bytes("16/2/2027,Not in,,", "Odd Mon,In,,", "Tue,In,,", "Even Wed,In,,"), True) == [(4, mixed)]

@t
def a_date_that_cannot_be_used_is_named_by_its_row():
    ok = lambda iso: S.date_why(iso, T1, CAL27, ONE)
    raw = csv_bytes("Mon,In,,", "8/2/2027,Not in,,", "16/2/2027,Not in,,", "23/3/2027,Not in,,")
    assert bad_rows(raw, date_ok=ok) == [(3, "Mon 8 Feb is not a school day in the calendar."), (5, "Tue 23 Mar is not in Term 1.")]
    assert V.read(csv_bytes("16/2/2027,Not in,,"), False, ok)["dates"] == {"2027-02-16": OUT}

@t
def not_a_csv():
    book = io.BytesIO()
    with zipfile.ZipFile(book, "w", zipfile.ZIP_DEFLATED) as z: z.writestr("xl/workbook.xml", "<workbook/>" * 50)
    for raw in (book.getvalue(), b"", b"\xef\xbb\xbf", b"\r\n\r\n", b"Name,Class\r\nA,1", b"Mon,In,,\r\n", b"%PDF-1.4\n\x00", "é".encode("latin-1"),
                (HEAD + "\r\n" + "x" * 200000).encode()):
        assert bad_rows(raw) == NOT_FORM, raw[:40]


# ---------------------------------------------------------------- relief follows the confirmed hours

import access, app as A, store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, asking as AK, cover as CV, day as DY, fill as FL, free as FR, lessons as LS, people as P, pick as PK, settings as RS  # noqa: E402

LS.today = lambda: D(2026, 10, 12)               # "today" is Mon 12 Oct 2026
NOW = "2026-10-12T09:00:00+08:00"
AB._now = lambda: NOW
T4 = dict(CAL["terms"][0], id="dddd4444")
CAL4 = dict(CAL, terms=[T4])
EVE, SAM, MAYA, BUSY, GRACE, TEAMER = "Ms Evelyn Koh", "Mr Sam Tan", "Ms Maya Lee", "Mr Busy Chan", "Ms Grace Wong", "Mr Team Lee"
TUE = TWO.index("Even Tue")
D13 = D(2026, 10, 13)

def L(p, n, cls, subject, *teachers): return dict(d=TUE, p=p, n=n, classes=[cls], subject=subject, group="", teachers=list(teachers), room="R1", level="Sec 1")

def world(start="08:00", rules=()):
    """periods of 30 minutes; Eve's Science is P6-P7, 10:30 to 11:30, and her Art with Busy P9, 12:00 to 12:30"""
    pub = P.fake_pub([dict(name=EVE, dept="Science"), dict(name=SAM, dept="Science"), dict(name=MAYA, dept="Science"), dict(name=BUSY, dept="Mathematics"),
                      dict(name=GRACE, dept="Mathematics"), dict(name=TEAMER, dept="Mathematics")],
                     [L(5, 2, "1A", "Science", EVE), L(8, 1, "5A", "Art", EVE, BUSY), L(9, 1, "2B", "Science", SAM), L(0, 1, "2A", "Science", MAYA)])
    pub["model"]["school"].update(start_time=start, period_minutes=30)
    pub["model"]["NP"] = 12
    pub["model"]["setup"]["rules"] = list(rules)
    return pub

PUB4 = world()
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
store.write_json(RS.PATH, dict(calendar=CAL4, limits=dict(fat_per_day=3, other_per_day=None, never=[GRACE, TEAMER])))
AP.update(lambda d: d["people"].update({GRACE: dict(group="leader"), TEAMER: dict(extras=dict(relief=True, exams=None, admin=False))}))
def standing(pub):
    """Ms Grace Wong is everyone's reporting officer and a chosen head of every department (relief/heads.py)"""
    staff = AP.listing(pub)
    AP.update(lambda d: [d["people"].setdefault(p["name"], {}).update(ro=GRACE) for p in staff if p["name"] != GRACE])
    store.write_json(RS.PATH, dict(store.read_json(RS.PATH, {}), heads={d: [GRACE] for p in staff for d in p["depts"]}))
standing(PUB4)
SCI, ART = (next(x["key"] for x in LS.on_date(PUB4, CAL4, EVE, D13) if x["subject"] == s) for s in ("Science", "Art"))

def confirm(name, slot, term=T4["id"]):
    """name's confirmed hours: slot every weekday"""
    S.ask([name], term, "Team", AT(0))
    S.fill_in(name, term, hrs(week={d: slot for d in WD}), (S.read()[0][name][term]["sent"] or {}).get("at"), "Team", AT(1))
    S.confirm(name, term, S.read()[0][name][term]["sent"]["at"], "Team", AT(2))

def damage():
    with open(S.PATH, "w") as f: f.write('{"people": {')

LOGGED = []                                     # what relief.fill and relief.pick logged in the test going on
FELL_BACK, FILL_UNREAD = "pick fell back to the app's own order: off", "the scheduled hours could not be read: nothing is picked or dropped"
class _Keep(logging.Handler):
    def emit(self, rec): LOGGED.append(rec.getMessage())
for k in ("relief.fill", "relief.pick"): logging.getLogger(k).addHandler(_Keep()); logging.getLogger(k).propagate = False

def rt(f):
    """a test on the published world: no records and no hours to start with, fill inline, the AI off; only the two expected
    warnings may be logged"""
    del LOGGED[:]
    old, store.published = store.published, lambda: PUB4
    FL.SYNC, FL.ON, PK.CALL = True, False, None
    PK._seen.clear(); shutil.rmtree(AB.DIR, ignore_errors=True); fresh()
    try:
        t(f)
        assert set(LOGGED) <= {FELL_BACK, FILL_UNREAD}, LOGGED
        return f
    finally: store.published = old; FL.SYNC = False

def absent(teacher=EVE, by=None, lessons=(), **kw):
    d = dict(dict(teacher=teacher, dates=["2026-10-13"], periods=None, reason="Medical", reporting_officer=GRACE, lessons=list(lessons)), **kw)
    return AB.new(d, PUB4, by or teacher, "planned" if by else "asked", may_choose=bool(by))

def free(pub=PUB4, settings=None):
    x = next(x for x in LS.on_date(pub, CAL4, EVE, D13) if x["subject"] == "Science")
    return FR.free_then(pub, settings or RS.load(PUB4), AB.all_records(), x, EVE)
def names(got): return [x["name"] for g in got["groups"] for x in g["people"]]
def cov(i, key=SCI):
    r = AB.load(i); x, c = CV.find(r, key)
    return r, x, c
def lesson(r, key): return next(x for x in r["lessons"] if x["key"] == key)
def files(): return {f: open(os.path.join(AB.DIR, f)).read() for f in os.listdir(AB.DIR)}

def client(name):
    c = A.app.test_client()
    assert c.post("/login", data={"code": access.staff_code(name)}).status_code == 302
    return c
def ok(r):
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json()
def url(i, what, key=SCI): return f"/api/relief/absences/{i}/covers/{urllib.parse.quote(key, safe='')}/{what}"

@rt
def someone_not_in_is_busy_with_why():
    without = {k: v for k, v in RS.load(PUB4).items() if k != "in_hours"}
    today = free(settings=without)
    assert SAM in names(today) and today["busy"] == [] and free() == today
    S.ask([SAM], T4["id"], "Team", AT(0))
    S.fill_in(SAM, T4["id"], hrs(week={d: OUT for d in WD}), None, "Team", AT(1))
    assert free() == today, "hours only sent count for nothing"
    confirm(SAM, IN("", "11:30"))
    assert free() == today, "in to the very end of the lesson"
    confirm(SAM, IN("", "11:00"))
    got = free()
    assert names(got) == [n for n in names(today) if n != SAM] and got["busy"] == [dict(name=SAM, why="Not in school then (in until 11:00)")], got
    confirm(SAM, IN("11:00", ""))
    assert free()["busy"] == [dict(name=SAM, why="Not in school then (in from 11:00)")]
    confirm(SAM, OUT)
    assert free()["busy"] == [dict(name=SAM, why="Not in school that day")]
    confirm(EVE, OUT); confirm(BUSY, IN("12:00", ""))
    assert [x["name"] for x in free()["busy"]] == [BUSY, SAM], "the absent teacher is never listed"

@rt
def teaching_and_away_come_before_not_in():
    confirm(MAYA, OUT); confirm(SAM, OUT)
    absent(teacher=MAYA)
    x = dict(next(x for x in LS.on_date(PUB4, CAL4, EVE, D13) if x["subject"] == "Science"), p=9, n=1)
    got = FR.free_then(PUB4, RS.load(PUB4), AB.all_records(), x, EVE)
    assert SAM in got["teaching"] and got["busy"] == [], got

@rt
def the_same_answer_everywhere():
    i = absent()["id"]
    CV.set_pick(i, SCI, dict(who=SAM, by="ai", reason="x"), PUB4, RS.load(PUB4))
    confirm(SAM, IN("", "11:00"))
    st = RS.load(PUB4)
    short = PK.shortlist(PUB4, st, AB.all_records(), *cov(i))
    assert short and SAM not in [p["name"] for p in short] and PK.app_order(short)[0]["name"] == MAYA, short
    before, no, out = files(), CV.NOT_FREE.format(name=SAM), CV.NOT_FREE_OUT.format(name=SAM)
    raises(ValueError, lambda: CV.approve(i, SCI, SAM, TEAMER, PUB4, st), no)
    raises(ValueError, lambda: CV.change(i, SCI, SAM, TEAMER, PUB4, st), no)
    assert CV.approve_all(D13, [dict(id=i, ckey=SCI, who=SAM)], TEAMER, PUB4, st)["skipped"][0]["why"] == no
    not_free = f"{SAM} is not free for 1A Science then."
    raises(ValueError, lambda: AB.choose(i, SCI, SAM, GRACE, PUB4), not_free)
    assert files() == before
    shutil.rmtree(AB.DIR); fresh()
    i = absent()["id"]
    CV.change(i, SCI, SAM, TEAMER, PUB4, RS.load(PUB4))
    confirm(SAM, IN("", "11:00"))
    raises(ValueError, lambda: CV.send_out(i, SCI, SAM, TEAMER, PUB4, RS.load(PUB4)), out)
    shutil.rmtree(AB.DIR)
    raises(ValueError, lambda: absent(by=GRACE, lessons=[dict(key=SCI, relief=SAM)]), not_free)
    assert AB.all_records() == []

@rt
def a_waiting_pick_is_made_again_and_an_approved_one_stays():
    i = absent()["id"]
    CV.set_pick(i, SCI, dict(who=SAM, by="ai", reason="x"), PUB4, RS.load(PUB4))
    confirm(SAM, IN("", "11:00"))
    assert FL.run(now=NOW) == dict(picked=1, nobody=0)
    r, x, c = cov(i)
    assert c["relief"] == MAYA and CV.state(r, x, c) == "waiting", c
    assert [(h["what"], h["who"]) for h in c["history"]] == [("pick", SAM), ("dropped", SAM), ("pick", MAYA)]
    fresh()
    CV.change(i, SCI, SAM, TEAMER, PUB4, RS.load(PUB4))
    confirm(SAM, IN("", "11:00"))
    before = files()
    assert FL.run(now=NOW) == dict(picked=0, nobody=0) and files() == before, "an approved relief stays"
    row = next(v for v in ok(client(TEAMER).get("/api/relief/today?date=2026-10-13"))["rows"] if v["key"] == SCI)
    assert row["stale"] is True and row["pick"]["who"] == SAM and row["warn"] == f"{SAM} is no longer free then: change it", row

@rt
def a_new_pick_of_a_request_to_change_is_made_again():
    i = absent()["id"]
    CV.change(i, SCI, BUSY, TEAMER, PUB4, RS.load(PUB4)); CV.send_out(i, SCI, BUSY, TEAMER, PUB4, RS.load(PUB4))
    CV.ask_change(i, SCI, "A meeting", BUSY)
    CV.set_pick(i, SCI, dict(who=SAM, by="ai", reason="x"), PUB4, RS.load(PUB4), into="change")
    confirm(SAM, OUT)
    assert FL.run(now=NOW)["picked"] == 1
    assert cov(i)[2]["relief"] == BUSY and CV.new_pick(cov(i)[2])["who"] == MAYA

@rt
def a_special_timetable_s_own_times():
    later = world(start="09:00")                 # the lesson is 11:30 to 12:30 that week
    tt = store.Timetables(PUB4, copies=["a special"], cal=CAL4)
    tt._weeks["2026-10-12"] = later
    assert store.at(tt, D13) is later
    confirm(SAM, IN("", "11:30"))
    assert SAM in names(free()) and SAM not in names(free(tt)), "by the times of the timetable in use that date"
    assert dict(name=SAM, why="Not in school then (in until 11:30)") in free(tt)["busy"]
    confirm(SAM, IN("", "12:30"))
    assert SAM in names(free(tt))
    confirm(BUSY, IN("", "13:00"))               # the Art is 12:00 to 12:30, that week 13:00 to 13:30
    st = RS.load(PUB4)
    assert FR.there_then([], [BUSY], D13, 8, 1, settings=st, pub=PUB4) == [BUSY] and FR.there_then([], [BUSY], "2026-10-13", 8, 1, settings=st, pub=tt) == []

@rt
def a_period_with_no_time_needs_the_whole_day():
    confirm(SAM, IN("", "18:00"))
    st = RS.load(PUB4)
    there = lambda p, n: FR.there_then([], [SAM, MAYA], D13, p, n, settings=st, pub=PUB4)
    assert there(11, 2) == [SAM, MAYA], "it ends with the last period, as the lesson is shown"
    assert there(12, 1) == [MAYA] and FR.there_then([], [SAM], D13, 12, 1) == [SAM]

@rt
def the_strip_says_not_in():
    def strip(pub=PUB4, name=SAM):
        got = DY.days(pub, RS.load(PUB4), AB.all_records(), [name], D13)
        return [(b["kind"], b["p"], b["n"], b["start"], b["end"], b["title"]) for b in got["people"][name]], len(got["periods"])
    lesson_ = ("lesson", 9, 1, "12:30", "13:00", "")
    plain, n = strip()
    assert plain == [lesson_] and n == 12
    confirm(SAM, IN("09:15", "11:30"))
    out = lambda p, n, a, b: ("notin", p, n, a, b, "Not in school")
    want = [out(0, 3, "08:00", "09:30"), out(7, 2, "11:30", "12:30"), lesson_, out(10, 2, "13:00", "14:00")]
    assert strip() == (want, 12), "the period 09:15 cuts is not wholly inside; their own lesson is still a lesson"
    rule = dict(rule="Not available", scope="Teacher", target=SAM, strength="Must", week="Even", day="Tue", **{"from": 7, "to": 7})
    blocked = strip(world(rules=[rule]))[0]
    assert ("off", 7, 1, "11:30", "12:00", "") in blocked, blocked
    assert [b for b in blocked if b[0] == "notin"] == [out(0, 3, "08:00", "09:30"), out(8, 1, "12:00", "12:30"), out(10, 2, "13:00", "14:00")]
    confirm(SAM, OUT)
    assert [b[:3] for b in strip()[0]] == [("notin", 0, 9), ("lesson", 9, 1), ("notin", 10, 2)]
    absent(teacher=SAM)
    assert [b[0] for b in strip()[0]] == ["away"]
    assert strip(name=MAYA)[0] == [("lesson", 0, 1, "08:00", "08:30", "")]

@rt
def a_co_teacher_not_in_is_not_there():
    there = dict(by="app", why=f"{BUSY} is there")
    form = lambda: lesson(ok(client(EVE).get("/api/relief/lessons?dates=2026-10-13")), ART)["others"]
    def asked_on_telegram():
        with A.app.test_request_context(): return [x["key"] for x in AK._Now(EVE).lessons(["2026-10-13"], None)]
    def new():
        shutil.rmtree(AB.DIR, ignore_errors=True)
        x = lesson(absent(), ART); return x["needed"], x["not_needed"]
    def added():
        shutil.rmtree(AB.DIR, ignore_errors=True)
        i = absent(periods=[5, 6])["id"]
        r, plan = AB.change(i, dict(dates=["2026-10-13"], periods=None), EVE, PUB4)
        assert [x["key"] for x in plan["added"]] == [ART]
        x = lesson(AB.load(i), ART); return x["needed"], x["not_needed"]
    for slot in (None, IN("12:00", "12:30")):
        if slot: confirm(BUSY, slot)
        assert form() == [BUSY] and asked_on_telegram() == [SCI] and new() == (False, there) and added() == (False, there), slot
    for slot in (IN("", "12:15"), IN("12:10", ""), OUT):
        confirm(BUSY, slot)
        assert form() == [] and asked_on_telegram() == [SCI, ART] and new() == (True, None) and added() == (True, None), slot

def shared_lesson():
    """what the Art, shared with Busy, becomes: (the form's others, asked for on Telegram, a new request's needed and not_needed,
    the same of one added by a change)"""
    form = lesson(ok(client(EVE).get("/api/relief/lessons?dates=2026-10-13")), ART)["others"]
    with A.app.test_request_context(): on_telegram = ART in [x["key"] for x in AK._Now(EVE).lessons(["2026-10-13"], None)]
    shutil.rmtree(AB.DIR, ignore_errors=True)
    new = lesson(absent(), ART)
    shutil.rmtree(AB.DIR)
    i = absent(periods=[5, 6])["id"]
    AB.change(i, dict(dates=["2026-10-13"], periods=None), EVE, PUB4)
    added = lesson(AB.load(i), ART)
    return form, on_telegram, (new["needed"], new["not_needed"]), (added["needed"], added["not_needed"])

AS_TODAY = ([BUSY], False, *[(False, dict(by="app", why=f"{BUSY} is there"))] * 2)

@rt
def nobody_is_said_to_be_there_while_the_file_is_damaged():
    assert not os.path.exists(S.PATH) and shared_lesson() == AS_TODAY, "no file yet is nobody's hours"
    confirm(BUSY, OUT); damage()
    form, on_telegram, new, added = shared_lesson()
    assert form == [], form
    assert on_telegram and new == (True, None), new
    assert added == (True, None), added
    fresh()
    assert shared_lesson() == AS_TODAY

@rt
def a_request_saved_before_the_damage_is_not_changed():
    absent()
    before = files(); damage()
    FL.run(now=NOW); ok(client(TEAMER).get("/api/relief/today?date=2026-10-13"))
    assert files() == before and lesson(AB.all_records()[0], ART)["needed"] is False

@rt
def a_request_already_saved_is_not_changed_by_hours():
    absent()
    before = files()
    confirm(BUSY, OUT)
    FL.run(ids=["none of them"], now=NOW)
    ok(client(EVE).get("/api/relief/lessons?dates=2026-10-13")); ok(client(TEAMER).get("/api/relief/today?date=2026-10-13"))
    assert files() == before

@rt
def a_damaged_file_stops_the_app_s_own_picks():
    i = absent()["id"]
    team = client(TEAMER)
    unread = lambda: [ok(team.get(u))["hours_unread"] for u in ("/api/relief/today?date=2026-10-13", url(i, "free"),
                                                                f"/api/relief/free?absent={urllib.parse.quote(EVE)}&key={urllib.parse.quote(SCI, safe='')}")]
    assert unread() == [False] * 3
    CV.set_pick(i, SCI, dict(who=SAM, by="ai", reason="x"), PUB4, RS.load(PUB4))
    j = absent(teacher=MAYA)["id"]                 # an open cover to pick for
    absent(teacher=SAM)                           # the waiting pick is of someone away now: it would be dropped
    damage()
    before = files()
    assert unread() == [True] * 3
    assert SAM not in names(free()) and BUSY in names(free()), "as if nobody had hours"
    for run in (lambda: FL.run(now=NOW), lambda: FL.run(ids=[j], now=NOW), lambda: FL.tick(now=NOW)): assert run() == dict(picked=0, nobody=0)
    assert FL.soon(ids=[j], force=True) and files() == before
    assert LOGGED == [FILL_UNREAD] * 4, "one line a run, and nothing picked"
    ok(team.put(url(i, "relief"), json=dict(relief=BUSY)))
    assert cov(i)[2]["approved"] and cov(i)[2]["relief"] == BUSY, "a person still chooses"
    fresh()
    assert unread() == [False] * 3 and FL.run(now=NOW)["picked"] >= 1

@rt
def approving_by_hand_works_with_a_damaged_file():
    i = absent()["id"]
    CV.set_pick(i, SCI, dict(who=SAM, by="ai", reason="x"), PUB4, RS.load(PUB4))
    damage()
    team = client(TEAMER)
    ok(team.post(url(i, "approve"), json=dict(who=SAM))); ok(team.post(url(i, "send-out"), json=dict(who=SAM)))
    assert cov(i)[2]["sent_out"]["by"] == TEAMER

@rt
def the_settings_answer_has_no_hours():
    confirm(SAM, OUT)
    assert RS.load(PUB4)["in_hours"]["people"] == {SAM: {T4["id"]: hrs(week={d: OUT for d in WD})}}
    team = client(TEAMER)
    got = ok(team.get("/api/relief/settings"))["settings"]
    assert "in_hours" not in got and got["calendar"]["terms"][0]["id"] == T4["id"]
    kept = open(RS.PATH).read()
    try:
        saved = ok(team.put("/api/relief/settings", json=dict(got, in_hours=dict(people={}, unread=False))))["settings"]
        with open(RS.PATH) as f: on_disk = json.load(f)
        assert "in_hours" not in saved and "in_hours" not in on_disk
        assert RS.load(PUB4)["in_hours"]["people"].keys() == {SAM}
    finally:
        with open(RS.PATH, "w") as f: f.write(kept)


print(f"{COUNT} scheduled hours tests passed")
