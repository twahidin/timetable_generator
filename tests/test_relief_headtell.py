"""Plain-assert tests for the messages to the two heads of a department (relief/headtell.py): .venv/bin/python tests/test_relief_headtell.py"""
import datetime, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="")
for k in ("SCHOOL_TZ", "RELIEF_JOBS", "HEADS_CODE"): os.environ.pop(k, None)
sys.path.insert(0, ROOT)
import store  # noqa: E402
from accounts import people as AP  # noqa: E402
from relief import absences as AB, headtell as HT, heads as HD, people as P, settings as RS, tell as TE, words as WO  # noqa: E402
from ttgen.spec import day_names  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

# made-up people: Ann and Ben are the two heads of Science, Ann of Maths too; Eve teaches both, Sam Science
ANN, BEN, EVE, SAM, FAY, ROB = "Ann Head", "Ben Head", "Eve Teacher", "Sam Teacher", "Fay Free", "Rob Officer"
CAL = dict(terms=[dict(name="Term 3", start="2026-06-29", end="2026-09-04", starts_as="Odd"), dict(name="Term 4", start="2026-09-14", end="2026-11-20", starts_as="Odd")],
           holidays=[dict(start="2026-10-23", end="2026-10-23", name="A holiday")])
ROWS = [dict(name=EVE, dept="Science", dept2="Maths"), dict(name=SAM, dept="Science"), dict(name=ANN, dept="Science"), dict(name=BEN, dept="Science"), dict(name=FAY, dept="Art"), dict(name=ROB, dept="Art")]
PUB = P.fake_pub(ROWS, [])
PUB["model"]["days"] = day_names(2)
PUB["model"]["school"].update(start_time="08:00", period_minutes=30, weeks=2)
PUB["model"]["NP"] = 12
AP.update(lambda d: d["people"].update({ANN: dict(group="hod", depts=["Science"]), BEN: dict(group="sh", depts=["Science"])}))
os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
OLD, BASE = "2026-08-01T08:00:00+08:00", "https://tt.example"
def st(heads=None, at=OLD, **times):
    heads = {"Science": [ANN, BEN], "Maths": [ANN]} if heads is None else heads
    store.write_json(RS.PATH, dict(calendar=CAL, heads=heads, heads_at={d: at for d in heads}, times=times)); return RS.load(PUB)
def les(date, p=2, **kw):
    return dict(dict(key=f"{date}/{p}", date=date, p=p, n=2, classes=["1A"], subject="Science", group="", room="R1", start="09:00", end="10:00", needed=True, not_needed=None,
                     relief=None, pick=None, approved=None, sent_out=None, ack=None, change=None, history=[], work={}), **kw)
def rec(*dates, teacher=EVE, at="2026-10-01T09:00:00+08:00", by=None, id="a1", lessons=None, **kw):
    lessons = lessons or [les(d) for d in dates]
    return dict(dict(id=id, teacher=teacher, by=by or teacher, how="asked", at=at, dates=sorted({x["date"] for x in lessons}), periods=None, reason="Medical", reason_text="ZZREASON", remarks="ZZREMARK",
                     cancelled=None, acknowledged=None, lessons=lessons, changes=[]), **kw)
def assigned(x, by=ANN, at="2026-10-02T09:00:00+08:00", who=FAY):
    return dict(x, relief=who, pick=dict(by="planner", at=at, reason="x"), approved=dict(by=by, at=at), sent_out=dict(by=by, at=at), history=[dict(what="approved", who=who, by=by, at=at, why=None)])
def due(records, now, s=None, told=None, reach=(ANN, BEN), since=OLD):
    s = s or st(); records = records if isinstance(records, list) else [records]
    got = TE.due(PUB, s, records, now, {n: 1 for n in reach}, NEW if told is None else told, since, base=BASE, heads=HD.Who(PUB, s, None))
    return [i for i in got if i["kind"].startswith("head")]
# the default request was told as new when it came
NEW = {f"headnew:a1:2026-10-01T09:00:00+08:00:{n}": dict(state="sent", at="2026-10-01T09:05:00+08:00") for n in (ANN, BEN)}
def kinds(*a, **k): return [(i["kind"], i["name"]) for i in due(*a, **k)]
def T(day, hm): return f"2026-10-{day:02d}T{hm}:00+08:00"
def D(day, month=10): return datetime.date(2026, month, day)
def I(day): return f"2026-10-{day:02d}"
BOTH = lambda k: [(k, ANN), (k, BEN)]

@t
def school_days_are_counted():
    s = st()
    assert HT.day_before(s, PUB, D(12), 3) == D(7) and HT.day_before(s, PUB, D(12), 1) == D(9), "three school days before a Monday is Wednesday"
    assert HT.day_before(s, PUB, D(26), 1) == D(22) and HT.day_before(s, PUB, D(26), 3) == D(20), "a holiday is skipped"
    assert HT.day_before(s, PUB, D(14, 9), 1) == D(4, 9), "the weeks between terms are skipped"
    assert HT.day_before(s, PUB, D(29, 6), 1) is None and HT.day_before(dict(s, calendar={}), PUB, D(12), 1) is None

@t
def soon_goes_at_07_30_only_while_something_is_open():
    r = rec(I(12)); s = st()
    assert kinds(r, T(7, "07:29")) == [] and kinds(r, T(7, "07:30")) == BOTH("headsoon") and kinds(r, T(7, "17:59")) == BOTH("headsoon") and kinds(r, T(7, "18:00")) == []
    assert kinds(r, T(8, "07:30")) == [] and kinds(r, T(9, "07:30")) == BOTH("headsoon") and kinds(r, T(10, "07:30")) == [], "three and one school days before"
    x = r["lessons"][0]
    for done in (assigned(x), dict(x, ntl=dict(by=ANN, at=T(2, "09:00"))), dict(x, needed=False)): assert kinds(rec(lessons=[done]), T(7, "07:30")) == [], done
    assert kinds(dict(r, exams="e1"), T(7, "07:30")) == [], "a backup is the relief team's"
    assert kinds(r, T(6, "07:30"), s=st(head_first=4)) == BOTH("headsoon") and kinds(r, T(7, "08:00"), s=st(head_at="08:15")) == []

@t
def soon_is_not_sent_late():
    r = rec(I(12), at=T(7, "09:00")); assert kinds(r, T(7, "09:05")) == BOTH("headnew") and kinds(r, T(9, "07:30"), told={f"headnew:a1:{T(7, '09:00')}:{n}": dict(state="sent", at=T(7, "09:05")) for n in (ANN, BEN)}) == BOTH("headsoon")

def told(items, state="sent", at=T(1, "09:05")): return {i["key"]: dict(state=state, at=at, name=i["name"], ref=i["ref"]) for i in items}

@t
def eve_goes_at_18_00_even_when_all_is_settled():
    r = rec(lessons=[assigned(les(I(12)))]); assert kinds(r, T(9, "17:59")) == [] and kinds(r, T(9, "18:00")) == BOTH("headeve") and kinds(r, T(11, "18:00")) == [], "Friday, for a Monday"
    assert kinds(rec(I(13)), T(9, "18:00"), told=NEW) == [] and kinds([], T(9, "18:00")) == [], "nobody is away the next school day"
    assert kinds(dict(r, cancelled=dict(by=EVE, at=T(9, "10:00"), why="x")), T(9, "18:00")) == []

@t
def back_at_18_20_sends_eve_once_and_at_22_00_never():
    r = rec(I(12)); got = due(r, T(9, "18:20"), told=NEW); assert [i["kind"] for i in got] == ["headeve"] * 2
    assert kinds(r, T(9, "18:21"), told=dict(NEW, **told(got, "queued"))) == [] and kinds(r, T(9, "21:59"), told=NEW) == BOTH("headeve") and kinds(r, T(9, "22:00"), told=NEW) == []
    late = rec(I(12), at=T(9, "18:10")); assert kinds(late, T(9, "18:20")) == BOTH("headnew"), "one sent after 18:00 is told as new, not twice"

@t
def new_waits_for_06_45_but_not_for_the_next_school_day():
    r = rec(I(15), at=T(6, "22:30")); assert kinds(r, T(6, "22:30")) == [] and kinds(r, T(7, "06:44")) == [] and kinds(r, T(7, "06:45")) == BOTH("headnew") and kinds(r, T(7, "21:59")) == BOTH("headnew")
    r = rec(I(7), at=T(6, "22:30")); assert kinds(r, T(6, "23:59")) == BOTH("headnew")
    r = rec(I(12), at=T(10, "23:00")); assert kinds(r, T(10, "23:00")) == BOTH("headnew"), "Saturday: Monday is the next school day"
    assert kinds(rec(I(12), at=T(11, "05:00")), T(11, "05:00")) == []

@t
def a_lesson_opened_again_is_told_again():
    away = dict(what="dropped", who=FAY, by="app", at=T(5, "10:00"), why="x")
    x = assigned(les(I(15))); open_ = dict(les(I(15)), history=x["history"] + [away])
    assert [i["key"] for i in due(rec(lessons=[open_]), T(5, "10:01"), told=NEW)] == [f"headnew:a1:{T(5, '10:00')}:{n}" for n in (ANN, BEN)]
    assert kinds(rec(lessons=[dict(les(I(15)), history=[away])]), T(5, "10:01"), told=NEW) == [], "a waiting pick that was dropped opened nothing"
    r = rec(I(15), I(16)); r["changes"] = [dict(at=T(5, "11:00"), by=EVE, added=[f"{I(16)}/2"], added_needed=[f"{I(16)}/2"])]; assert kinds(r, T(5, "11:01"), told=NEW) == BOTH("headnew")
    assert kinds(rec(lessons=[dict(les(I(15)), needed_at=dict(by=EVE, at=T(5, "12:00")))]), T(5, "12:01"), told=NEW) == BOTH("headnew")

@t
def the_one_who_did_it_is_not_told():
    assert kinds(rec(I(15), by=ANN), T(1, "09:05"), told={}) == [("headnew", BEN)]
    off = dict(les(I(15)), history=assigned(les(I(15)))["history"] + [dict(what="dropped", who=FAY, by=ANN, at=T(5, "10:00"), why=None)])
    assert kinds(rec(lessons=[off]), T(5, "10:01"), told=NEW) == [("headnew", BEN)]

@t
def mc_today_from_06_00_once():
    r = rec(I(13), at=T(13, "05:30")); assert kinds(r, T(13, "05:59")) == [] and kinds(r, T(13, "06:00")) == BOTH("headday")
    got = due(r, T(13, "06:00")); assert [i["key"] for i in got] == [f"headday:a1:{n}" for n in (ANN, BEN)] and kinds(r, T(13, "06:01"), told=told(got)) == []
    assert kinds(r, T(13, "10:00")) == [], "its lessons are over"
    assert kinds(rec(I(13)), T(13, "06:00")) == [], "asked for before the day"
    assert kinds(rec(lessons=[les(I(13), needed=False)], at=T(13, "05:30")), T(13, "06:00")) == []
    both = rec(I(13), I(15), at=T(13, "07:00")); assert sorted(kinds(both, T(13, "07:01"))) == sorted(BOTH("headday") + BOTH("headnew")), "today, and later days"
    longer = rec(I(12), I(13), at=T(12, "06:30")); longer["changes"] = [dict(at=T(13, "06:10"), by=EVE, added=[f"{I(13)}/2"], added_needed=[f"{I(13)}/2"])]; assert kinds(longer, T(13, "06:11")) == BOTH("headday"), "an MC made longer"

@t
def no_flood_when_heads_are_first_chosen():
    r = rec(I(15)); assert kinds(r, T(5, "09:00"), told={}, s=st(at=T(5, "08:59"))) == [] and kinds(r, T(5, "09:00"), told={}, since=T(5, "08:00")) == [] and kinds(r, T(5, "09:00"), told={}) == BOTH("headnew")
    assert kinds(rec(I(12)), T(7, "09:00"), s=st(at=T(5, "08:59"))) == BOTH("headsoon"), "older open ones come up in the reminders"
    assert kinds(rec(I(15), at=T(5, "09:00")), T(5, "09:01"), s=st(at=T(5, "09:00"))) == BOTH("headnew")
    assert kinds(rec(I(12)), T(7, "09:00"), since=T(7, "08:00")) == [], "a moment before the bot was connected"

@t
def the_absent_head_is_not_told_the_other_is():
    assert kinds(rec(I(15), teacher=ANN), T(1, "09:05"), told={}) == [("headnew", BEN)]

@t
def two_departments_one_message():
    assert kinds(rec(I(15)), T(1, "09:05"), told={}) == BOTH("headnew") and kinds(rec(I(12)), T(9, "18:00"), told=NEW) == BOTH("headeve")
    assert kinds(rec(I(15)), T(1, "09:05"), told={}, s=st({"Maths": [ANN]})) == [("headnew", ANN)] and kinds(rec(I(15), teacher=SAM), T(1, "09:05"), told={}, s=st({"Maths": [ANN]})) == []

@t
def not_on_telegram_makes_nothing():
    assert kinds(rec(I(15)), T(1, "09:05"), told={}, reach=(BEN,)) == [("headnew", BEN)] and kinds(rec(I(15)), T(1, "09:05"), told={}, reach=()) == []

@t
def one_bad_record_stops_nobody_elses():
    assert kinds([dict(id="bad", teacher=EVE, at="x", dates=[I(15)], lessons=[dict(date=I(15), needed=True)]), rec(I(15))], T(1, "09:05"), told={}) == BOTH("headnew")

@t
def nothing_damaged_stops_the_other_messages():
    good = rec(I(12), id="a2", teacher=SAM)
    for p in ("x", None):
        bad = rec(lessons=[assigned(les(I(12)))]); bad["lessons"][0]["p"] = p; got = due([bad, good], T(9, "18:00"), told={}); assert [i["name"] for i in got if i["kind"] == "headeve"] == [ANN, BEN] and all(SAM in i["text"] for i in got if i["kind"] == "headeve"), (p, got)
    bad = rec(lessons=[assigned(les(I(12)))]); del bad["lessons"][0]["p"]; assert "headeve" in [k for k, _ in kinds([bad, good], T(9, "18:00"))]
    assert kinds(rec(I(12)), T(9, "18:00"), told={}, s=st(at="yesterday")) == BOTH("headeve"), "not known since when: nothing as new"
    real = HT.due
    def boom(w): raise RuntimeError("made up")
    HT.due = boom
    try: assert [i["kind"] for i in TE.due(PUB, st(), [dict(rec(I(12)), reporting_officer=ROB)], T(9, "09:00"), {ROB: 1}, {}, OLD, base=BASE, heads=HD.Who(PUB, st(), None))] == ["officer"]
    finally: HT.due = real

# ---- the words
LINK = [[dict(text="Open in the app", url=BASE + "/relief#ahead")]]
@t
def the_texts():
    r = rec(lessons=[les(I(15)), les(I(15), 5), les(I(16))]); i = due(r, T(1, "09:05"), told={})[0]
    assert i["text"] == f"Relief needed in your department\n• {EVE}, Thu 15 Oct: 2 lessons\n• {EVE}, Fri 16 Oct: 1 lesson\nAssign a relief teacher, or press NTL to leave it to the relief team." and i["buttons"] == LINK, i
    i = due([rec(I(12)), rec(I(12), id="a2", teacher=SAM)], T(9, "07:30"))[-2]
    assert i["text"] == f"Still to assign, for Mon 12 Oct\n• {EVE}, Mon 12 Oct: 1 lesson\n• {SAM}, Mon 12 Oct: 1 lesson\nAssign a relief teacher, or press NTL to leave it to the relief team." and i["buttons"] == LINK, i["text"]
    r = rec(lessons=[les(I(12)), assigned(les(I(12), 5)), les(I(12), 8, ntl=dict(by=ANN, at=T(2, "09:00")))]); i = due(r, T(9, "18:00"), told=NEW)[0]
    assert i["text"] == f"Relief for Mon 12 Oct\nStill open:\n• {EVE}, Mon 12 Oct: 1 lesson\nThe AI picks for these from 19:00.\nLeft to the relief team:\n• {EVE}, Mon 12 Oct: 1 lesson\nAssigned:\n• 1A Science, P6–P7: {FAY}" and i["buttons"] == LINK, i["text"]
    i = due(rec(lessons=[assigned(les(I(12), 5))]), T(9, "18:00"))[0]; assert i["text"] == f"Relief for Mon 12 Oct\nAssigned:\n• 1A Science, P6–P7: {FAY}"
    i = due(rec(lessons=[les(I(13)), les(I(13), 5)], at=T(13, "06:00")), T(13, "06:00"))[0]
    assert i["text"] == f"{EVE} is away today: 2 lessons. The relief team is arranging relief. There is nothing for you to do." and i["buttons"] == [], i

@t
def no_reason_or_remark_in_any():
    r = rec(I(13), I(14), at=T(13, "06:00")); got = due(r, T(13, "06:50")) + due(rec(I(12)), T(9, "07:30")) + due(rec(I(12)), T(9, "18:00"))
    assert {i["kind"] for i in got} == set(HT.KINDS) and not any(w in str(got) for w in ("ZZ", "Medical"))

@t
def sixty_lines_list_twenty_and_and_40_more():
    many = [rec(I(12), id=f"a{n}") for n in range(60)]; text = due(many, T(9, "18:00"), told={i["key"]: dict(state="sent", at=T(1, "09:05")) for i in due(many, T(1, "09:05"), told={})})[0]["text"]
    assert text.count("• ") == 1 and "60 lessons" in text, "one line a teacher and day"
    many = [rec(lessons=[assigned(les(I(12), p % 10, key=f"k{p}")) for p in range(60)])]; text = due(many, T(9, "18:00"))[0]["text"]
    assert text.count("• ") == 20 and text.endswith("\nand 40 more") and len(text) < 4096

@t
def every_kind_is_registered():
    assert HT.KINDS == ("headnew", "headsoon", "headeve", "headday")
    for k in HT.KINDS: assert k in TE.GATES and k in TE.CHECKS and k not in TE.ANY_HOUR and k + ":" in TE.TOLD and WO.KINDS[k], k

# ---- still true
@t
def a_queued_one_is_dropped_once_it_is_not_so():
    s = st(); w = HD.Who(PUB, s, None); now = datetime.datetime.fromisoformat
    def true(records, item, at, who=w): return HT.true(item["kind"], item["ref"], item["name"], records, None, who, now(at))
    r = rec(I(15)); i = due(r, T(1, "09:05"), told={})[0]; done = dict(r, lessons=[assigned(les(I(15)))]); gone = dict(r, cancelled=dict(by=EVE, at=T(1, "09:06"), why="x"))
    assert true([r], i, T(1, "09:06")) and not true([done], i, T(1, "09:06")) and not true([gone], i, T(1, "09:06")) and not true([], i, T(1, "09:06"))
    assert not true([r], i, T(1, "09:06"), HD.Who(PUB, dict(s, heads={"Science": [BEN]}), None)), "no longer a head"
    r = rec(I(12)); soon, eve = due(r, T(9, "07:30"))[0], due(r, T(9, "18:00"), told=NEW)[0]; done = dict(r, lessons=[assigned(les(I(12)))])
    assert true([r], soon, T(9, "07:31")) and not true([done], soon, T(9, "07:31")) and true([done], eve, T(9, "18:01")) and not true([dict(done, cancelled=dict(by=EVE))], eve, T(9, "18:01"))
    r = rec(I(13), at=T(13, "06:00")); day = due(r, T(13, "06:00"))[0]; assert true([r], day, T(13, "06:01")) and not true([dict(r, cancelled=dict(by=EVE))], day, T(13, "06:01"))
    G = TE.GATES
    assert G["headeve"](now(T(9, "21:59")), s, PUB, eve["ref"]) and not G["headeve"](now(T(9, "22:00")), s, PUB, eve["ref"]) and not G["headeve"](now(T(8, "18:30")), s, PUB, eve["ref"])
    assert not G["headsoon"](now(T(9, "18:00")), s, PUB, soon["ref"]) and not G["headday"](now(T(14, "06:00")), s, PUB, day["ref"])

@t
def the_settings_order_is_checked():
    def save(**times):
        try: return RS.save(dict(calendar=CAL, times=times), PUB, ANN)["times"]
        except ValueError as e: return str(e)
    st({}); d = RS.load(PUB)["times"]; assert (d["head_first"], d["head_second"], d["head_at"], d["head_eve"]) == (3, 1, "07:30", "18:00")
    assert save(head_eve="19:00") == save(pick_from="17:00") == "The heads' last reminder comes before the AI starts picking."
    for a, b in ((0, 1), (11, 1), (3, "1"), (True, 1), (1, 1), (2, 3)): assert save(head_first=a, head_second=b) == "The heads are reminded from 1 to 10 school days before, the first time earlier than the second.", (a, b)
    got = save(head_first=5, head_second=2, head_at="07:00", head_eve="17:30"); assert (got["head_first"], got["head_second"], got["head_at"], got["head_eve"]) == (5, 2, "07:00", "17:30")
    assert save(head_at="7am") == "7am is not a time like 15:00."
    assert HT.moments(dict(times=dict(head_first="x", head_second=None, head_at=7, head_eve="9"))) == HT.moments({}), "a broken file: the defaults"

print(f"{COUNT} relief headtell tests passed")
