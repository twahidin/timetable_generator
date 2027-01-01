"""Plain-assert tests for making an exam from the planner: the settings' revision, Make's refusals, what came out, and the bar's routes:
.venv/bin/python tests/test_making.py"""
import copy, json, os, secrets, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import store  # noqa: E402
from exams import fake as F, make as MK, schedules as SC, settings as ES  # noqa: E402

CAL = F.CAL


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
    if os.path.exists(ES.PATH): os.remove(ES.PATH)
    f(); COUNT += 1
    return f


HALL = dict(seats=240, rows=24, cols=10, hall=True, access=False, note="")
ROOM = dict(seats=40, rows=6, cols=7, hall=False, access=False, note="")


# ---------------------------------------------------------------- the settings' revision
@t
def the_settings_have_a_revision():
    pub = F.sample_pub()
    same(ES.load(pub)["rev"], 0)
    a = ES.save(dict(backups=["Mr Ivan Lee"]), pub, "Ms Grace Yeo"); same(a["rev"], 1)
    b = ES.save(dict(a, chiefs=["Mr Ben Ong"]), pub, "Ms Grace Yeo"); same((b["rev"], ES.load(pub)["rev"]), (2, 2))


@t
def a_save_from_an_older_copy_is_refused():
    pub = F.sample_pub()
    a = ES.save(dict(backups=["Mr Ivan Lee"]), pub, "Ms Grace Yeo")
    ES.save(dict(a, chiefs=["Mr Ben Ong"]), pub, "Mr Ben Ong")
    raw = store.read_json(ES.PATH)
    said = raises(ES.Changed, lambda: ES.save(dict(a, never=["Ms Chloe Tan"]), pub, "Ms Grace Yeo"))
    same(said, f"The exam settings were changed by Mr Ben Ong, {raw['saved_at']}, since you opened them. Reload to carry on.")
    same(store.read_json(ES.PATH), raw)
    old = {k: v for k, v in a.items() if k != "rev"}                       # a page from before the revision: saved as it always was
    same(ES.save(dict(old, never=["Ms Chloe Tan"]), pub, "Ms Grace Yeo")["rev"], 3)
    for odd in ("3", 3.0, True, [3]): raises(ES.Changed, lambda: ES.save(dict(a, rev=odd), pub, "x"))


@t
def a_change_keeps_what_it_did_not_touch():
    pub = F.sample_pub()
    ES.save(dict(backups=["Mr Ivan Lee"], rooms={"Hall": HALL}), pub, "Ms Grace Yeo")
    before, after = ES.change(lambda s: s["chiefs"].append("Mr Ben Ong"), pub, "Mr Ben Ong")
    same((before["chiefs"], after["chiefs"], after["backups"], after["rooms"], after["rev"], after["saved_by"]), ([], ["Mr Ben Ong"], ["Mr Ivan Lee"], {"Hall": HALL}, 2, "Mr Ben Ong"))
    raises(ValueError, lambda: ES.change(lambda s: None, pub, "x"), "That is how it is already.")
    raises(ValueError, lambda: ES.change(lambda s: s["chiefs"].append("Mr Nobody"), pub, "x"), "Mr Nobody is not on the published timetable or the staff list.")
    same(ES.load(pub), after)


@t
def two_changes_at_once_both_hold():
    pub = F.sample_pub(); names = [n for n, _ in F.TEACHERS]
    ts = [threading.Thread(target=ES.change, args=(lambda s, n=n: s["backups"].append(n), pub, n)) for n in names]
    [x.start() for x in ts]; [x.join() for x in ts]
    got = ES.load(pub); same((sorted(got["backups"]), got["rev"]), (sorted(names), len(names)))


# ---------------------------------------------------------------- what Make needs first
def draft(pub, papers=(("English", "07:50"), ("Pure Chemistry", "10:00")), **kw):
    s = SC.new("exam", "Sec 3 End-of-Year Exam", ["Sec 3"], "2026-10-05", "2026-10-06", "Ms Grace Yeo", pub=pub)
    s.update(papers=[dict(id="p%d" % i, level="Sec 3", subject=sub, paper="Paper 1", minutes=60, date="2026-10-05" if at else None, start=at, who="groups", students=[], together="")
                     for i, (sub, at) in enumerate(papers)], days={"2026-10-05": dict(levels=["Sec 3"], whole=True)})
    s.update(kw)
    return s


def xset(rooms=("3-01", "3-02", "4-01", "Hall"), **kw):
    x = ES.defaults(); x["rooms"] = {n: dict(HALL if n == "Hall" else ROOM) for n in rooms}
    x.update(kw)
    return x


@t
def what_make_needs_first():
    pub, x = F.sample_pub(), xset()
    same(MK.ready(pub, CAL, draft(pub), x), ("", ""))
    none = copy.deepcopy(pub); none["model"]["students"] = []
    same(MK.ready(none, CAL, draft(pub), x), ("students", MK.NO_STUDENTS))
    by_name = draft(pub); by_name["seating"]["order"] = "name"
    kind, said = MK.ready(pub, CAL, by_name, x); same(kind, "names"); assert said.startswith("Seat by name needs")
    clash = draft(pub, (("English", "07:50"), ("Pure Chemistry", "08:00")))
    kind, said = MK.ready(pub, CAL, clash, x); same(kind, "times"); assert said.startswith("Fix the paper times first: "), said


# ---------------------------------------------------------------- what came out
from exams import approval as AP, invigilate as IV, outcome as OUT  # noqa: E402


def made(pub, s, x): return MK.make(pub, CAL, s, x, elsewhere=[])
def of(pub, s, x, elsewhere=()): return OUT.of(pub, CAL, s, x, elsewhere=list(elsewhere))


@t
def nothing_is_said_before_make():
    pub = F.sample_pub(); o = of(pub, draft(pub), xset())
    same((o["state"], o["seated"], o["gaps"], OUT.lines(o)), ("none", 0, [], []))


@t
def everyone_seated_and_every_duty_filled():
    pub, x = F.sample_pub(), xset(rules=dict(ES.defaults()["rules"], per_classroom=1)); s = made(pub, draft(pub, (("English", "07:50"),)), x)
    o = of(pub, s, x)
    same((o["state"], o["seated"], o["unseated"], o["short"], o["over"], o["untimed"], o["gaps"], o["left"]), ("made", 30, 0, 0, [], 0, [], []))
    assert OUT.lines(o)[0].startswith(f"{o['seated']} seats given"), OUT.lines(o)
    assert "Every duty has enough invigilators." in OUT.lines(o)


@t
def a_duty_that_is_short_says_why_nobody_else_could_take_it():
    pub = F.sample_pub(); names = [n for n, _ in F.TEACHERS]
    x = xset(rooms=("Hall",), rules=dict(ES.defaults()["rules"], hall_per=2))               # far more places than teachers
    x["never"] = ["Mr Hafiz Rahman"]
    s = made(pub, draft(pub, (("Pure Chemistry", "07:50"),)), x); o = of(pub, s, x)
    same(len(o["gaps"]), 1)
    assert o["short"] > 0, o
    g = o["gaps"][0]; why = dict(g["why"])
    same((g["room"], g["short"], g["nice"], g["access"]), ("Hall", o["short"], "Mon 5 Oct", False))
    same((why.get("left_out"), why.get("unavailable")), (1, 1))                            # Mr Hafiz Rahman; Mr Ivan Lee's Must rule
    on = s["made"]["duties"][0]["names"]
    same(sum(why.values()) + len(on), len(names))                                          # everyone is counted once
    said = " ".join(OUT.lines(o)); assert "1 left out in the exam settings" in said and "1 not available then" in said, said
    assert not any(n in json.dumps([o, OUT.lines(o)]) for n in names), "counts only"


@t
def each_reason_has_its_own_kind():
    pub, x = F.sample_pub(), xset(); s = draft(pub)
    from exams import days as D
    view = D.day_view(pub, CAL, s, "2026-10-05")
    busy = lambda **kw: dict(dict(id="e", kind="exam", name="Sec 4 Exam", status="approved", date="2026-10-05", start=460, end=520, room="LT1", names=["Ms Chloe Tan"]), **kw)
    relief = dict(id="relief", name="Relief", room="")
    kind = lambda name="Ms Chloe Tan", duties=(), xs=x, other=(): IV.why_not(name, view, 460, 520, list(duties), xs, elsewhere=list(other))[0]
    same(kind("Ms Grace Yeo"), "")
    same(kind(xs=dict(x, never=["Ms Chloe Tan"])), "left_out")
    same(kind("Mr Ivan Lee"), "unavailable")
    duty = dict(key="k", room="3-01", date="2026-10-05", start=460, end=520, names=["Ms Chloe Tan"])
    same(kind(duties=[duty]), "duty")
    same(kind(other=[busy()]), "other_exam")
    same(kind(other=[busy(why="is away then (relief)", **relief)]), "away")
    same(kind(other=[busy(why="covers relief then (3A English)", **relief)]), "relief")
    same(kind(duties=[dict(duty, start=600, end=660)], xs=dict(x, rules=dict(x["rules"], max_per_day=1))), "most")
    for a in (dict(xs=dict(x, never=["Ms Chloe Tan"])), dict(other=[busy()])):               # the sentence is what it always was
        xs_, other = a.get("xs", x), a.get("other", ())
        same(IV.why_not("Ms Chloe Tan", view, 460, 520, [], xs_, elsewhere=other)[1:], IV._free("Ms Chloe Tan", view, 460, 520, [], xs_, elsewhere=other))


@t
def too_few_seats_says_which_sitting():
    pub, x = F.sample_pub(), xset(rooms=("3-01",)); s = draft(pub, (("English", "07:50"),)); s["papers"][0]["who"] = "level"
    o = of(pub, made(pub, s, x), x)
    same((o["seated"], o["unseated"]), (40, 20))
    same(o["left"], [dict(date="2026-10-05", nice="Mon 5 Oct", start="07:50", papers=["Sec 3 English Paper 1"], count=20)])
    assert any("20 students have no seat" in l and "Sec 3 English Paper 1" in l for l in OUT.lines(o)), OUT.lines(o)


@t
def changed_since_make_is_said():
    pub, x = F.sample_pub(), xset(); s = made(pub, draft(pub), x)
    s["papers"][0]["start"] = "08:10"; o = of(pub, s, x)
    same((o["state"], OUT.lines(o)[0]), ("stale", "The exam changed since Make: press Make again."))


@t
def fewer_seats_than_students_since_make():
    pub, x = F.sample_pub(), xset(rooms=("3-01", "3-02")); s = made(pub, draft(pub), x)
    x["rooms"]["3-01"]["seats"] = 5; o = of(pub, s, x)
    assert o["over"] and o["over"][0]["room"] == "3-01" and o["over"][0]["more"] > 0, o["over"]


@t
def papers_with_no_time_are_counted():
    pub, x = F.sample_pub(), xset(); o = of(pub, made(pub, draft(pub, (("English", "07:50"), ("Mathematics", None))), x), x)
    same(o["untimed"], 1); assert "1 paper has no time yet, so nobody has a seat for it." in OUT.lines(o), OUT.lines(o)


@t
def the_ai_is_never_told_of_an_access_room():
    """its number of places follows from readers and scribes, and every duty's end from extra time"""
    pub = F.sample_pub(); x = xset(rooms=("3-01", "3-02", "3-11"), rules=dict(ES.defaults()["rules"], per_classroom=3))
    x["rooms"]["3-11"]["access"] = True
    acc = [dict(student="3A-%02d" % k, extra=50, own_room=True, reader=True, scribe=True, note="a note") for k in range(1, 4)]
    s = draft(pub, (("English", "07:50"),), access=acc); s["papers"][0]["who"] = "level"; s = made(pub, s, x)
    o = of(pub, s, x); mine = [g for g in o["gaps"] if g["access"]]
    assert mine, "the test needs an access room that is short"
    a = OUT.for_ai(o); text = json.dumps(a).lower()
    for w in ("3-11", "access", "extra", "reader", "scribe", "a note", "start", "end", "need", "3a-", "student 3"): assert w not in text, (w, text)
    for n, _ in F.TEACHERS: assert n.lower() not in text
    same(a["hidden"], bool(mine))
    bare = made(pub, dict(draft(pub, (("English", "07:50"),)), papers=s["papers"]), x)
    same([set(g) for g in a["gaps"]], [{"day", "room", "papers", "short", "why"}] * len(a["gaps"]))


# ---------------------------------------------------------------- Make in the planner
import contextlib, datetime as _dt, io, shutil  # noqa: E402
import student_names  # noqa: E402
student_names.ready = lambda: True
from plan import facts, making as MG, steps as ST, talk as T  # noqa: E402
from plan.steps import Refused  # noqa: E402
from plan_env import FakeEnv  # noqa: E402


def saved(pub=None, x=None, **kw):
    """an env with the draft and the exam settings saved -> (env, the exam's id)"""
    pub = pub or F.sample_pub(); shutil.rmtree(SC.DIR, ignore_errors=True)
    if os.path.exists(ES.PATH): os.remove(ES.PATH)
    if x is not False: ES.save({k: v for k, v in (x or xset()).items() if k != "rev"}, pub, "Ms Grace Yeo")
    s = SC.save(draft(pub, **kw), pub, CAL, "Ms Grace Yeo")
    return FakeEnv(pub), s["id"]


def whys(env, ex): return [m["text"] for m in MG.missing(env, env.load(ex))]


@t
def what_is_missing_is_said_with_its_link():
    env, ex = saved(); same(MG.missing(env, env.load(ex)), [])
    env, ex = saved(x=False); same(MG.missing(env, env.load(ex)), [dict(text=MG.NO_ROOMS, link="/exams/settings")])
    env, ex = saved(papers=(("English", None),)); same(MG.missing(env, env.load(ex)), [dict(text=MG.NO_TIMES, link=f"/exams/{ex}#papers")])
    env, ex = saved(x=False, papers=(("English", None),)); same(whys(env, ex), [MG.NO_TIMES, MG.NO_ROOMS])
    env, ex = saved(papers=(("English", "07:50"), ("Pure Chemistry", "08:00"))); m = MG.missing(env, env.load(ex))
    same(m[0]["link"], f"/exams/{ex}#papers"); assert m[0]["text"].startswith("Fix the paper times first: ")
    pub = F.sample_pub(); pub["model"]["students"] = []; env, ex = saved(pub); same(whys(env, ex), [MK.NO_STUDENTS])
    for st in ("waiting", "approved"):
        env, ex = saved(); env.by_hand(ex, status=st); same(whys(env, ex), [ST.WAITING if st == "waiting" else ST.ON_SITE])


@t
def made_once_and_saved_by_the_person():
    env, ex = saved(); rev = SC.rev_of(env.load(ex)); env.hand = True
    o = MG.make(env, ex); now = env.load(ex)
    same((o["state"], bool(now["made"]), SC.rev_of(now), now["saved_by"]), ("made", True, rev + 1, "Ms Ivy Teo"))
    same((env.history[-1]["text"], env.history[-1]["by"]), ("Sec 3 End-of-Year Exam: seats and duties made", "Ms Ivy Teo"))


@t
def make_is_refused_as_on_the_exam_page():
    env, ex = saved(x=False); raises(Refused, lambda: MG.make(env, ex), MG.NO_ROOMS); assert not env.load(ex)["made"]
    env, ex = saved(); env.by_hand(ex, status="waiting"); raises(Refused, lambda: MG.make(env, ex), ST.WAITING)
    env, ex = saved(); env.right = False; raises(Refused, lambda: MG.make(env, ex)); assert not env.load(ex)["made"]
    raises(Refused, lambda: MG.make(FakeEnv(), "nosuch"), ST.GONE)


@t
def what_is_shown_has_its_links():
    env, ex = saved(); v = MG.shown(env, env.load(ex))
    same((v["state"], v["lines"], v["missing"], v["links"]), ("none", [], [], dict(plans=f"/exams/{ex}#schedule", approval=f"/exams/{ex}#approval")))
    MG.make(env, ex); v = MG.shown(env, env.load(ex)); same(v["state"], "made"); assert v["lines"][0].startswith("60 seats given") or "seats given" in v["lines"][0], v["lines"]


_err = sys.stderr; sys.stderr = io.StringIO()
try: import app as A  # noqa: E402   (its start-up lines go to stderr)
finally: sys.stderr = _err
import history as HI, relief.settings as RSET  # noqa: E402


@contextlib.contextmanager
def server(pub):
    """the app with a made-up published school, its calendar and a day before the exam"""
    was, day = store.published, A._exams_today
    store.published = lambda: pub; A._exams_today = lambda: _dt.date(2026, 9, 1)
    os.makedirs(os.path.dirname(RSET.PATH), exist_ok=True); store.write_json(RSET.PATH, dict(calendar=CAL))
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(role="committee")
    try: yield c
    finally: store.published, A._exams_today = was, day


def ok(r, status=200): assert r.status_code == status, (r.status_code, r.get_data(as_text=True)[:400]); return r.get_json()


@t
def the_bar_makes_it_with_no_ai():
    env, ex = saved()
    with server(env.pub()) as c:
        url = f"/api/plan/exams/{ex}"
        same(ok(c.get(url + "/board"))["made"], dict(state="none", made_at=None))
        v = ok(c.post(url + "/make", json={})); same(v["made"]["state"], "made"); assert "seats given" in v["made"]["lines"][0] and v["exam"]["id"] == ex
        same(ok(c.get(url + "/made")), v["made"]); same(ok(c.get(url + "/board"))["made"], dict(state="made", made_at=v["made"]["made_at"]))
        same(ok(c.get(url + "/board"))["undo"], None)                                       # Make is not something Undo takes back
        ES.change(lambda x: x["rooms"].pop("Hall"), env.pub(), "Ms Grace Yeo"); same(ok(c.get(url + "/board"))["made"]["state"], "stale")
        same([t["state"] for t in ok(c.get(url + "/board"))["todo"] if t["key"] == "seats"], ["check"])
        env.by_hand(ex, status="waiting"); same(ok(c.post(url + "/make", json={}), 400)["error"], ST.WAITING)
        same(ok(c.get("/api/plan/exams/nosuch/made"), 400)["error"], ST.GONE)
        assert "seats and duties made" in json.dumps(HI.read()), "the history says who made them"


@t
def the_checklist_says_where_make_stands():
    env, ex = saved(); line = lambda: next(x for x in facts.checklist(env.load(ex), env.pub(), CAL, env.settings(), None) if x["key"] == "seats")
    same((line()["state"], line()["text"]), ("todo", "Not done yet."))
    MG.make(env, ex); same((line()["state"], line()["text"]), ("done", "Done."))
    env.by_hand(ex, edit=lambda s: s["papers"][0].update(start="08:10")); same(line()["state"], "check")


if __name__ == "__main__":
    print(f"{COUNT} making tests passed")
