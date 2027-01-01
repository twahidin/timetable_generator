"""Plain-assert tests for the planning chat's two cards, the exam settings and Make: .venv/bin/python tests/test_cards.py"""
import contextlib, copy, io, json, os, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.pop("HEADS_CODE", None); os.environ.pop("TYPED_REQUEST_MODEL", None)          # no test calls a real AI
for k in ("ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import student_names  # noqa: E402
student_names.ready = lambda: True
import store  # noqa: E402
from accounts import people as ACC  # noqa: E402
from exams import fake as F, schedules as SC, settings as ES  # noqa: E402
from plan import ai as AI, cards as CD, facts, making as MG, steps as ST, talk as T, undo as U  # noqa: E402
from plan.steps import Refused  # noqa: E402
from plan_env import CAL, FakeEnv  # noqa: E402


def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return str(e)
    raise AssertionError("did not raise")


def same(got, want): assert got == want, f"\n got {got!r}\nwant {want!r}"


COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f


ROOM = dict(seats=40, rows=6, cols=7, hall=False, access=False, note="")
GRACE, BEN, IVAN = "Ms Grace Yeo", "Mr Ben Ong", "Mr Ivan Lee"


def start(rooms=("3-01", "3-02", "4-01"), access=(), papers=(("English", "07:50"), ("Pure Chemistry", "10:00")), **x):
    """a talk on a saved draft, with the exam settings saved -> (env, talk)"""
    pub = F.sample_pub(); shutil.rmtree(SC.DIR, ignore_errors=True); T._talks.clear()
    if os.path.exists(ES.PATH): os.remove(ES.PATH)
    ES.save(dict(dict(ES.defaults(), rooms={n: dict(ROOM) for n in rooms}), rev=0, **x), pub, GRACE)
    s = SC.new("exam", "Sec 3 Exam", ["Sec 3"], "2026-10-05", "2026-10-06", GRACE, pub=pub)
    s.update(papers=[dict(id="p%d" % i, level="Sec 3", subject=sub, paper="Paper 1", minutes=60, date="2026-10-05" if at else None, start=at, who="groups", students=[], together="")
                     for i, (sub, at) in enumerate(papers)], days={"2026-10-05": dict(levels=["Sec 3"], whole=True)}, access=[dict(a) for a in access])
    s = SC.save(s, pub, CAL, GRACE); env = FakeEnv(pub)
    return env, T.open("p:1", env, s["id"])


def ask(talk, env, name, **args): return T._tool(talk, env, name, args, [], {})
def card(talk, q): return next((dict(l, id=i) for i, a in talk.asks.items() if a["q"] == q for l in talk.lines if l["n"] == a["n"]), None)
def press(talk, env, q, said="yes"): T.answer_ask(talk, env, card(talk, q)["id"], said)
def code(talk, name): return talk.names.out(name, "typed")
def now(env): return ES.load(env.pub())
def files(env, talk): return store.read_json(ES.PATH), env.load(talk.exam)


def private(x, env):
    text = json.dumps(x).lower()
    for w in ("extra", "reader", "scribe", "own room", "own_room", "a note", "access"): assert w not in text, (w, text[:600])
    for p in env.pub()["model"]["students"]: assert p["id"].lower() not in text and p["name"].lower() not in text
    for n, _ in F.TEACHERS: assert n.lower() not in text, n


# ---------------------------------------------------------------- the settings
@t
def a_change_of_the_settings_is_a_card_first():
    env, talk = start(); was = files(env, talk)
    r = ask(talk, env, "change_settings", rooms=[dict(name="4-01", seats=36), dict(name="LT1", seats=80, hall=True)], take_out_rooms=["3-02"], chiefs=dict(add=[code(talk, BEN)], remove=[]),
            numbers=dict(per_classroom=1, max_per_day=3))
    same(r, dict(text=CD.SHOWN)); same(files(env, talk), was)
    c = card(talk, "settings"); same((c["kind"], c["buttons"]), ("ask", ["Change the settings", "Not now"])); assert "every exam" in c["text"]
    same(c["table"], dict(head=["What", "Now", "After"], rows=[
        ["4-01", "40 exam seats, 6 rows of 7", "36 exam seats, 6 rows of 7"], ["LT1", "Not an exam room", "80 exam seats, a hall"], ["3-02", "40 exam seats, 6 rows of 7", "Not an exam room"],
        ["Chief invigilators", "None", "Mr Ben Ong added"], ["Invigilators per classroom", "2", "1"], ["Most duties a day", "No limit", "3"]]))
    press(talk, env, "settings"); s = now(env)
    same((sorted(s["rooms"]), s["rooms"]["4-01"]["seats"], s["chiefs"], s["rules"]["per_classroom"], s["rules"]["max_per_day"], s["rules"]["arrive"], s["rev"]), (["3-01", "4-01", "LT1"], 36, [BEN], 1, 3, 15, 2))
    l = talk.lines[-1]; same((l["kind"], l["undo"], l["link"]), ("did", True, "/exams/settings")); assert l["text"].startswith("Changed the exam settings: 4-01, LT1, 3-02"), l["text"]
    same(env.history[-1]["by"], "Ms Ivy Teo, with Plan with AI"); same(card(talk, "settings"), None)
    raises(Refused, lambda: T.answer_ask(talk, env, c["id"], "yes"), T.NOT_WAITING); same(now(env)["rev"], 2)


@t
def not_now_changes_nothing():
    env, talk = start(); was = files(env, talk); ask(talk, env, "change_settings", numbers=dict(stay=5)); press(talk, env, "settings", "no")
    same(files(env, talk), was); same((talk.lines[-1]["kind"], talk.lines[-1]["text"]), ("sys", CD.KEPT)); assert "Not now" in talk.notes[-1]


@t
def a_card_whose_settings_changed_since_is_over():
    env, talk = start(); ask(talk, env, "change_settings", numbers=dict(stay=5))
    ES.change(lambda s: s["rules"].update(arrive=20), env.pub(), GRACE); was = files(env, talk)
    press(talk, env, "settings"); same(files(env, talk), was); same((talk.lines[-1]["kind"], talk.lines[-1]["text"]), ("sys", CD.SINCE.format(stamp=ST._stamp(now(env))))); same(card(talk, "settings"), None)


@t
def what_is_wrong_is_said_and_no_card_comes():
    env, talk = start(); was = files(env, talk)
    for args, said in ((dict(rooms=[dict(name="9-99", seats=40)]), "9-99 is not a room of the published timetable."), (dict(rooms=[dict(name="LT1")]), "Give LT1 a number of exam seats."),
                       (dict(rooms=[dict(name="3-01", seats=50)]), "3-01: rows times columns is less than its exam seats."), (dict(take_out_rooms=["LT1"]), "LT1 is not an exam room."),
                       (dict(numbers=dict(per_classroom=99)), "Give a whole number for invigilators per classroom."), (dict(numbers=dict(per_classroom=2)), ES.SAME), ({}, ST.NOTHING),
                       (dict(chiefs=dict(add=["Mr Nobody Atall"], remove=[])), None), (dict(rooms="3-01"), ST.WRONG), (dict(rooms=[dict(name="3-01", colour="red")]), None), (dict(numbers=dict(seats=3)), None),
                       (dict(chiefs=["x"]), ST.WRONG), (dict(numbers=dict(stay=True)), None), (dict(anything=1), None)):
        r = ask(talk, env, "change_settings", **args); assert isinstance(r, str), (args, r)
        if said: same(r, said)
    same((files(env, talk), card(talk, "settings")), (was, None))


@t
def someone_who_left_the_timetable_is_named_on_the_card():
    env, talk = start(); raw = store.read_json(ES.PATH); raw["rooms"]["Old Hall"] = dict(ROOM); raw["never"] = ["Mr Gone Long"]; store.write_json(ES.PATH, raw)
    ask(talk, env, "change_settings", numbers=dict(stay=5)); same(card(talk, "settings")["table"]["rows"][-1], ["No longer on the timetable", "Mr Gone Long, Old Hall", "Taken out"])


@t
def the_settings_step_is_taken_back_part_by_part():
    env, talk = start(backups=[IVAN]); first = now(env)
    ask(talk, env, "change_settings", rooms=[dict(name="LT1", seats=80, hall=True)], backups=dict(add=[code(talk, BEN)], remove=[code(talk, IVAN)]), numbers=dict(stay=5)); press(talk, env, "settings")
    same(U.top("p:1", talk.exam), None)                                                      # never the calendar's Undo
    step = talk.lines[-1]["step"]; ES.change(lambda s: s["rules"].update(stay=7), env.pub(), GRACE)
    T.undo(talk, env, step); s = now(env); same((s["rooms"], s["backups"], s["rules"]["stay"]), (first["rooms"], [IVAN], 7))
    assert "Stay after a paper" in talk.lines[-1]["text"] and "stays as it is" in talk.lines[-1]["text"], talk.lines[-1]["text"]
    raises(Refused, lambda: T.undo(talk, env, step)); same(now(env)["rules"]["stay"], 7)
    env, talk = start(); first = now(env); ask(talk, env, "change_settings", numbers=dict(stay=5)); press(talk, env, "settings"); step = talk.lines[-1]["step"]
    T.undo(talk, env, step); same(now(env)["rules"], first["rules"]); raises(Refused, lambda: T.undo(talk, env, step), ST.TAKEN)
    same([l["undo"] for l in T.view(talk, env)["lines"] if l["step"] == step], [False])


@t
def a_right_that_ended_changes_no_settings():
    env, talk = start(); ask(talk, env, "change_settings", numbers=dict(stay=5)); was = files(env, talk); env.right = False
    raises(Refused, lambda: press(talk, env, "settings")); same(files(env, talk), was)


@t
def the_school_says_the_rooms_and_the_settings_by_code():
    ACC.update(lambda d: d["people"].setdefault("Mdm Office Helper", {}).update(group="executive", added=True))
    try:
        env, talk = start(backups=["Mdm Office Helper", IVAN], never=[BEN]); env.staff = ACC.listing(env.pub()); talk.names = T._names(env, env.pub())
        r = ask(talk, env, "read_school"); s = r["school"]
        assert "LT1" in s["timetable_rooms"] and "Hall" in s["timetable_rooms"] and not any(isinstance(x, dict) for x in s["timetable_rooms"]), s["timetable_rooms"]
        same(s["settings"]["numbers"]["per_classroom"], 2); same((len(s["settings"]["backups"]), len(s["settings"]["left_out"]), s["settings"]["chiefs"]), (2, 1, []))
        text = json.dumps(r)
        for n in ("Office Helper", IVAN, BEN, GRACE): assert n not in text, n
        who = code(talk, "Mdm Office Helper"); assert who != "Mdm Office Helper"
        ask(talk, env, "change_settings", backups=dict(add=[], remove=[who])); press(talk, env, "settings"); same(now(env)["backups"], [IVAN])
    finally: ACC.update(lambda d: d["people"].pop("Mdm Office Helper"))


# ---------------------------------------------------------------- Make
READER = [dict(student="3A-01", extra=50, own_room=True, reader=True, scribe=True, note="a note")]


@t
def make_is_a_card_and_only_a_press_makes():
    env, talk = start(); was = files(env, talk); same(ask(talk, env, "offer_make"), dict(text=CD.MAKE_SHOWN)); same(files(env, talk), was)
    c = card(talk, "make"); same(c["buttons"], ["Make seats and duties", "Not now"])
    press(talk, env, "make"); s = env.load(talk.exam); assert s["made"] and card(talk, "make") is None
    l = talk.lines[-1]; same((l["kind"], l["step"]), ("did", None)); assert l["text"].startswith("Seats and duties made.") and "seats given" in l["text"], l["text"]
    same(env.history[-1]["text"], "Sec 3 Exam: seats and duties made"); same(U.top("p:1", talk.exam), None)
    raises(Refused, lambda: T.answer_ask(talk, env, c["id"], "yes"), T.NOT_WAITING)
    ask(talk, env, "offer_make"); press(talk, env, "make", "no"); same(env.load(talk.exam), s)


@t
def what_is_missing_comes_in_place_of_the_card():
    env, talk = start(rooms=()); same(ask(talk, env, "offer_make"), dict(missing=[MG.NO_ROOMS])); same(card(talk, "make"), None)
    env, talk = start(papers=(("English", None),)); same(ask(talk, env, "offer_make"), dict(missing=[MG.NO_TIMES]))
    env, talk = start(papers=(("English", "07:50"), ("Pure Chemistry", "08:00"))); r = ask(talk, env, "offer_make"); assert r["checks"]["errors"] and card(talk, "make") is None, r
    env, talk = start(); env.by_hand(talk.exam, status="waiting"); same(ask(talk, env, "offer_make"), dict(missing=[ST.WAITING]))


@t
def a_point_only_extra_time_makes_is_for_the_person_alone():
    env, talk = start(papers=(("English", "07:50"), ("Pure Chemistry", "09:00")), access=[dict(READER[0], extra=100)])
    first = MG.missing(env, env.load(talk.exam)); assert first and first[0]["text"].startswith("Fix the paper times first: "), first
    r = ask(talk, env, "offer_make"); private(r, env); same(r["checks"]["errors"], []); same(r["checks"]["hidden"], [dict(text=T.HIDDEN)]); same(card(talk, "make"), None)
    assert "extra time" in talk.lines[-1]["text"]


@t
def refused_at_the_press_is_said_and_the_card_is_over():
    env, talk = start(); ask(talk, env, "offer_make"); ES.change(lambda s: s["rooms"].clear(), env.pub(), GRACE)
    press(talk, env, "make"); same((env.load(talk.exam)["made"], talk.lines[-1]["kind"], talk.lines[-1]["text"]), (None, "sys", MG.NO_ROOMS)); same(card(talk, "make"), None)


@t
def nothing_of_an_own_room_or_a_reader_reaches_the_ai():
    env, talk = start(rooms=("3-01", "3-02", "3-11"), access=READER, rules=dict(ES.defaults()["rules"], per_classroom=3)); ES.change(lambda s: s["rooms"]["3-11"].update(access=True), env.pub(), GRACE)
    same(ask(talk, env, "read_made"), CD.NOT_MADE); ask(talk, env, "offer_make"); press(talk, env, "make")
    r = ask(talk, env, "read_made"); private(r, env); private(talk.notes, env); same(r["state"], "made"); assert "3-11" not in json.dumps(r), r
    assert any("3-11" in l["text"] for l in talk.lines) == any(g["access"] for g in __import__("exams.outcome").outcome.of(env.pub(), CAL, env.load(talk.exam), env.settings())["gaps"])


@t
def a_room_that_was_an_access_room_at_make_stays_unsaid():
    """the settings changed since Make: whether a short duty was an access room's is not known any more, so no duty is told of"""
    acc = [dict(student="3A-0%d" % i, extra=0, own_room=False, reader=i < 3, scribe=i == 3, note="") for i in (1, 2, 3)]
    env, talk = start(rooms=("3-01", "3-02", "3-11"), access=acc, never=[n for n, _ in F.TEACHERS]); ES.change(lambda s: s["rooms"]["3-11"].update(access=True), env.pub(), GRACE)
    ask(talk, env, "offer_make"); press(talk, env, "make"); r = ask(talk, env, "read_made"); assert r["hidden"] and r["gaps"] and "3-11" not in json.dumps(r), r
    for f in (lambda s: s["rooms"]["3-11"].update(access=False), lambda s: s["rooms"].pop("3-11")):
        ES.change(f, env.pub(), GRACE); r = ask(talk, env, "read_made"); private(r, env)
        same((r["state"], r["hidden"]), ("stale", True)); assert not {"short", "gaps", "rooms_too_full"} & set(r) and "3-11" not in json.dumps(r), r


@t
def what_the_settings_refuse_by_name_goes_to_the_person_alone():
    """someone who left the staff list has no code any more: no sentence that may name them is the AI's"""
    helper = "Mdm Office Helper"; ACC.update(lambda d: d["people"].setdefault(helper, {}).update(group="executive", added=True))
    try:
        env, talk = start(); env.staff = ACC.listing(env.pub()); talk.names = T._names(env, env.pub())
        ask(talk, env, "change_settings", backups=dict(add=[code(talk, helper)], remove=[]))
    finally: ACC.update(lambda d: d["people"].pop(helper, None))
    env.staff = []; press(talk, env, "settings"); assert helper in talk.lines[-1]["text"], talk.lines[-1]
    assert talk.notes and not any(helper in n for n in talk.notes), talk.notes
    env, talk = start(); ask(talk, env, "change_settings", numbers=dict(stay=5, arrive=20)); press(talk, env, "settings"); step = talk.lines[-1]["step"]
    ES.change(lambda s: s["rules"].update(stay=7), env.pub(), helper); T.undo(talk, env, step)
    assert helper in talk.lines[-1]["text"] and not any(helper in n for n in talk.notes) and "Stay after a paper" in talk.notes[-1], talk.notes
    for who, at in (("Mr Tan (Ben), Head", "2027-01-01T08:05:00"), ("", ""), (None, None), ("Ms Grace Yeo", "01 Jan 2027, 20:12")):
        same(ST.unstamped(f"Taken back: a (b). The days changed since ({ST._stamp(dict(saved_by=who, saved_at=at))}), so they stay (c)."), "Taken back: a (b). The days changed since, so they stay (c).")
    same(ST._stamp(dict(saved_by="A", saved_at="01 Jan 2027, 20:12")), "last saved by A, 01 Jan 2027, 20:12"); assert ST._stamp(now(env)).endswith(now(env)["saved_at"])


@t
def a_settings_step_taken_back_leaves_the_other_questions():
    env, talk = start(); ask(talk, env, "change_settings", numbers=dict(stay=5)); press(talk, env, "settings"); step = talk.lines[-1]["step"]; talk.exam = None; talk.wait = ["x"]
    ask(talk, env, "change_settings", numbers=dict(stay=6)); T.undo(talk, env, step); assert card(talk, "settings")["buttons"] and talk.wait == ["x"]


@t
def no_tool_ever_changes_the_settings_or_makes():
    """whatever the AI sends, with the person's yes typed: a press alone does either"""
    env, talk = start(); talk.words = ["yes, change the settings and make seats and duties now"]
    odd = [dict(), dict(said="yes"), dict(said="yes, change the settings and make seats and duties now", yes=True), dict(rooms=[dict(name="LT1", seats=80)], confirm=True), dict(rooms=[dict(name="LT1", seats=80)]),
           dict(numbers=dict(stay=1)), dict(add=[], remove=[]), dict(items=[]), dict(starts=["08:00"]), dict(another=False, said="yes"), dict(answers=["Yes"]), dict(move=True, said="yes"), dict(ask="x", answer="yes")]
    for name in AI.NAMES:
        for args in odd:
            raw = store.read_json(ES.PATH); ask(talk, env, name, **copy.deepcopy(args))
            same(store.read_json(ES.PATH), raw); same(env.load(talk.exam)["made"], None)


@t
def a_question_the_app_does_not_know_does_nothing():
    env, talk = start(); ask(talk, env, "offer_make"); i = card(talk, "make")["id"]; talk.asks[i]["q"] = "something else"; was = files(env, talk)
    raises(Refused, lambda: T.answer_ask(talk, env, i, "yes"), T.NOT_WAITING); same(files(env, talk), was); same(talk.busy, False)


@t
def the_practice_helper_walks_both_cards():
    from plan import mock
    env, talk = start(rooms=())
    def say(text):
        T.say(talk, env, text, call=mock.mock_call); assert T.wait(talk, 20); return [l["text"] for l in talk.lines if l["kind"] == "ai"][-1]
    assert MG.NO_ROOMS in say("make seats and duties"); same(say("3-01 has 40 exam seats"), CD.SHOWN); press(talk, env, "settings"); same(now(env)["rooms"]["3-01"]["seats"], 40)
    same(say("make seats and duties"), CD.MAKE_SHOWN); press(talk, env, "make"); assert say("how did it go").startswith(f"{sum(len(x) for r in env.load(talk.exam)['made']['seats'].values() for x in r.values())} seats given")


if __name__ == "__main__":
    print(f"{COUNT} card tests passed")
