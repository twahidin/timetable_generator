"""Plain-assert tests for the exam planner's calendar: .venv/bin/python tests/test_exam_board.py"""
import copy, datetime as _dt, io, json, os, random, re, secrets, shutil, sys, tempfile, threading, time
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.pop("HEADS_CODE", None)
os.environ.pop("TYPED_REQUEST_MODEL", None)          # no test calls a real AI
for k in ("ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import student_names  # noqa: E402
student_names.ready = lambda: True
from exams import days as D, fake as F, make as MK, papers as P, schedules as XS, settings as XSET, wishes as W  # noqa: E402
from plan import facts, steps as ST  # noqa: E402
from plan.steps import Refused  # noqa: E402
from plan_env import CAL, FakeEnv, Talk  # noqa: E402
_stderr = sys.stderr; sys.stderr = io.StringIO()
try: import app as A, store, history as HI  # noqa: E402   (its start-up lines go to stderr: not this suite's output)
finally: sys.stderr = _stderr
import relief.settings as RSET  # noqa: E402

PUB = F.sample_pub()
MODEL = PUB["model"]
XS_ = XSET.defaults()
store.published = lambda: PUB
os.makedirs(os.path.dirname(RSET.PATH), exist_ok=True)
store.write_json(RSET.PATH, dict(calendar=CAL))

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return str(e)
    raise AssertionError("did not raise")

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def same(got, want): assert got == want, f"{got!r} is not {want!r}"

def a_paper(id, level="Sec 3", subject="English", paper="", minutes=60, date=None, start=None, who="groups", students=(), together=""):
    return dict(id=id, level=level, subject=subject, paper=paper, minutes=minutes, date=date, start=start, who=who, students=list(students), together=together)

def an_exam(papers=(), start="2026-10-05", end="2026-10-09", starts=None, saved=False, **kw):
    s = XS.new("exam", "Mid-Year", ["Sec 3", "Sec 4"], start, end, "Ms Ivy Teo", pub=PUB)
    s.update(papers=[dict(p) for p in papers], access=[], **kw)
    if starts is not None: s["times"]["starts"] = list(starts)
    return XS.save(s, PUB, CAL, "Ms Ivy Teo") if saved else s

def committee():
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(role="committee")
    return c

MON, TUE, WED, THU, FRI = ("2026-10-%02d" % d for d in range(5, 10))

# ---------------------------------------------------------------- start times
@t
def a_part_day_uses_the_starts_inside_it_or_its_earliest():
    bn = D.bounds(MODEL)
    same((bn[0][0], bn[-1][1]), (460, 980))
    whole, late = dict(start=460, end=980), dict(start=660, end=980)          # late: from 11:00
    same(D.day_starts(whole, [480, 630], bn, 15), [480, 630])
    same(D.day_starts(late, [480, 630], bn, 15), [675])                       # 11:15
    same(D.day_starts(late, [480, 780], bn, 15), [780])
    same(D.day_starts(whole, [], bn, 15), [])
    same(D.day_starts(dict(start=460, end=600), [630], bn, 15), [460])        # the first lesson of the day: nothing before it to clear
    same(D.day_starts(dict(start=660, end=980), [480], bn, 12), [675])        # up to five minutes

@t
def the_usual_starts_are_the_exams_own_or_those_of_its_papers():
    s = an_exam([a_paper("a", date=MON, start="10:30"), a_paper("b", date=MON, start="08:00"), a_paper("c", start="09:00"),
                 a_paper("m", date=MON, start="14:00", who="students", students=["3A-01"])])
    same(D.usual_starts(s), [480, 630])                                       # a make-up's start and a start with no date do not count
    s["times"]["starts"] = ["08:15"]
    same(D.usual_starts(s), [495])
    same(D.usual_starts(an_exam()), [])

# ---------------------------------------------------------------- wishes
def who(level="", subject="", paper=""): return dict(level=level, subject=subject, paper=paper)
def wish(kind, must=True, id="w1", **kw):
    if "subject" in kw or "level" in kw or "paper" in kw:
        kw["who"] = who(**{k: kw.pop(k) for k in ("level", "subject", "paper") if k in kw})
    return W.shape(dict(dict(id=id, kind=kind, must=must), **kw))
def broken_by(papers, *wishes, **kw):
    return [b["papers"] for b in W.broken(an_exam(papers, wishes=list(wishes), **kw), MODEL, CAL)]

@t
def a_wish_says_what_it_is():
    same(W.text(wish("days", subject="physics", only=False, dates=[], weekdays=[4])), "physics: not on a Friday")
    same(W.text(wish("days", level="Sec 4", only=True, dates=[TUE, MON, MON], weekdays=[])), "Sec 4: only on Mon 5 Oct, Tue 6 Oct")
    same(W.text(wish("early", must=False, subject="Mathematics")), "Mathematics: early in the exam, if possible")
    same(W.text(wish("apart", subject="Physics", other=who(subject="Chemistry"), days=0)), "Physics and Chemistry: not on one day for the same student")
    e1, e2 = dict(subject="English", paper="Paper 1"), who("", "English", "Paper 2")
    same(W.text(wish("apart", other=e2, days=2, **e1)), "English Paper 1 and English Paper 2: at least 2 days between")
    same(W.text(wish("apart", other=e2, days=1, **e1)), "English Paper 1 and English Paper 2: at least 1 day between")
    same(W.text(wish("before", subject="Art", date=WED)), "Art: before Wed 7 Oct")
    same(W.text(wish("after", subject="Art", date=WED)), "Art: after Wed 7 Oct")
    same([W.text(wish("start", subject="Art", rule=r, time="8:00")) for r in ("morning", "afternoon", "at", "from")],
         ["Art: in the morning", "Art: in the afternoon", "Art: at 08:00", "Art: at 08:00 or later"])

@t
def a_wish_that_says_nothing_or_something_odd_is_refused_with_a_sentence():
    ok = dict(id="w1", kind="days", must=True, who=who(subject="Art"), only=False, dates=[], weekdays=[4])
    same(W.shape(ok), ok)
    same(W.shape(W.shape(ok)), ok)
    raises(ValueError, lambda: W.shape(dict(ok, who=who())), "Say which papers this is for.")
    raises(ValueError, lambda: W.shape(dict(ok, weekdays=[])), "Pick at least one day.")
    raises(ValueError, lambda: wish("start", subject="Art", rule="at", time="soon"), "Give a time such as 08:00.")
    raises(ValueError, lambda: wish("start", subject="Art", rule="at"), "Give a time such as 08:00.")
    raises(ValueError, lambda: wish("before", subject="Art", date="Tuesday"), "Give a date such as 2026-10-05.")
    raises(ValueError, lambda: wish("apart", subject="Art", other=who(), days=0), "Say which papers this is for.")
    raises(ValueError, lambda: W.shape(dict(ok, who=who(subject="x" * 10000))), "Keep it under 120 characters.")
    for odd in (None, [], "x", {}, dict(ok, kind="fly"), dict(ok, must="yes"), dict(ok, who="Art"), dict(ok, who=dict(level=3)), dict(ok, weekdays=[7]), dict(ok, weekdays=[True]),
                dict(ok, weekdays="4"), dict(ok, only=1), dict(ok, dates=[5]), dict(ok, id=4), dict(kind="apart", id="a", must=True, who=who(subject="A"), other=who(subject="B"), days=15),
                dict(kind="apart", id="a", must=True, who=who(subject="A"), other=who(subject="B"), days=-1), dict(kind="start", id="a", must=True, who=who(subject="A"), rule="noon")):
        raises(ValueError, lambda: W.shape(odd))
    same(set(W.shape(dict(ok, extra="x", time="08:00"))), set(ok))            # only that kind's keys are kept
    assert W.shape({k: v for k, v in ok.items() if k != "id"})["id"]          # a new wish is given an id

@t
def a_wish_is_for_papers_by_name_and_never_for_a_make_up():
    s = an_exam([a_paper("a", paper="Paper 1"), a_paper("b", paper="Paper 2"), a_paper("c", "Sec 4", "English"), a_paper("m", who="students", students=["3A-01"])])
    ids = lambda **k: [p["id"] for p in W.matches(who(**k), s)]
    same(ids(subject="  ENGLISH "), ["a", "b", "c"]); same(ids(level="Sec 3"), ["a", "b"]); same(ids(level="sec 3", paper="paper 2"), ["b"]); same(ids(subject="Art"), [])

@t
def each_kind_of_wish_holds_or_does_not():
    at = lambda d, st="08:00", **k: [a_paper("p", subject="Physics", date=d, start=st, who="level", **k)]
    ph = dict(subject="Physics")
    no_fri = wish("days", only=False, dates=[], weekdays=[4], **ph)
    same(broken_by(at(FRI), no_fri), [["p"]]); same(broken_by(at(THU), no_fri), [])
    only = wish("days", only=True, dates=[MON], weekdays=[2], **ph)
    same([broken_by(at(d), only) for d in (MON, TUE, WED)], [[], [["p"]], []])
    same([broken_by(at(d), wish("before", date=WED, **ph)) for d in (TUE, WED, THU)], [[], [["p"]], [["p"]]])
    same([broken_by(at(d), wish("after", date=WED, **ph)) for d in (TUE, WED, THU)], [[["p"]], [["p"]], []])
    # Mon to Fri: five school days, the first third rounded up is two
    same([bool(broken_by(at(d), wish("early", **ph))) for d in (MON, TUE, WED, FRI)], [False, False, True, True])
    # Fri 9 to Wed 14 Oct: Fri, Tue, Wed are school days (Mon is a holiday): the first third is Friday
    same([bool(broken_by(at(d), wish("early", **ph), start=FRI, end="2026-10-14")) for d in (FRI, "2026-10-13")], [False, True])
    s = lambda st, **k: bool(broken_by(at(MON, st), wish("start", **k, **ph)))
    same([s(x, rule="morning") for x in ("08:00", "11:59", "12:00")], [False, False, True])
    same([s(x, rule="afternoon") for x in ("08:00", "12:00")], [True, False])
    same([s(x, rule="at", time="08:00") for x in ("08:00", "08:05")], [False, True])
    same([s(x, rule="from", time="10:00") for x in ("09:55", "10:00", "11:00")], [True, False, False])
    same(broken_by([a_paper("p", subject="Physics", date=FRI)], no_fri), [])  # no start yet: nothing to say yet

@t
def papers_kept_apart_are_apart_for_the_students_who_sit_both():
    def two(d1, d2, days, subj2="Chemistry", **k):
        a = a_paper("a", subject="Physics", date=d1, start="08:00", who="level")
        b = a_paper("b", subject=subj2, date=d2, start="10:30", who="level", **k)
        return broken_by([a, b], wish("apart", subject="Physics", other=who(subject=subj2), days=days), start=MON, end="2026-10-20")
    same(two(MON, MON, 0), [["a", "b"]]); same(two(MON, TUE, 0), [])
    same(two(MON, THU, 2), []); same(two(MON, WED, 2), [["a", "b"]])
    same(two(FRI, "2026-10-12", 2), [])                                       # the weekend counts
    same(two(MON, MON, 0, level="Sec 4"), [])                                 # no student sits both
    twins = [a_paper("a", subject="Physics", paper="1", date=MON, start="08:00", who="level"), a_paper("b", subject="Physics", paper="2", date=MON, start="10:00", who="level")]
    w = wish("apart", subject="Physics", other=who(subject="Physics"), days=0)
    same(broken_by(twins, w), [["a", "b"]]); same(W.text(w), "Physics papers: not on one day for the same student")

@t
def a_broken_wish_says_which_must_and_which_papers():
    s = an_exam([a_paper("p", date=FRI, start="08:00")], wishes=[wish("days", must=False, only=False, dates=[], weekdays=[4], subject="English")])
    b, = W.broken(s, MODEL, CAL)
    same((b["wish"], b["must"], b["text"], b["papers"]), ("w1", False, "English: not on a Friday, if possible", ["p"]))

# ---------------------------------------------------------------- kept with the exam
def made_exam():
    pub_rooms = F.approved_exam(PUB)
    s = dict(pub_rooms, status="draft", approved=None)
    return s

@t
def the_new_fields_never_make_seats_stale():
    s = made_exam(); x = XSET.defaults(); x["rooms"] = {n: dict(seats=40, rows=6, cols=7, hall=False, access=False, note="") for n in ("3-01", "3-02", "4-01")}
    s["made"]["fingerprint"] = MK.fingerprint(s, x, MODEL)
    assert not MK.stale(s, x, MODEL)
    more = dict(s, wishes=[wish("early", subject="English")], given={"a": dict(date=MON, start=None)}, drafted="abc", times=dict(s["times"], starts=["08:00"]))
    assert not MK.stale(more, x, MODEL)

@t
def the_new_fields_are_checked_and_an_old_exam_has_none():
    s = an_exam([a_paper("a", date=MON, start="08:00")], saved=True)
    assert not {"wishes", "given", "drafted"} & set(s) and "starts" not in s["times"]
    ok = an_exam([a_paper("a", date=MON, start="08:00")], suggested=["a"], starts=["10:30", "8:00", "08:00"], given={"a": dict(date=MON, start=None), "gone": dict(date=None, start="08:00")},
                 wishes=[dict(wish("early", subject="English"), junk=1)], saved=True)
    same((ok["times"]["starts"], ok["given"], ok["wishes"]), (["08:00", "10:30"], {"a": dict(date=MON, start=None)}, [wish("early", subject="English")]))
    bad = lambda sentence=None, **k: raises(ValueError, lambda: an_exam([a_paper("a")], saved=True, **k), sentence)
    bad("Give a time such as 08:00.", starts=["8.00"])
    bad("Set at most 6 usual start times.", starts=["%02d:00" % h for h in range(8, 15)])
    bad(starts=[8]); bad(wishes={}); bad(wishes=[dict(kind="fly")]); bad(given=[]); bad(given={"a": 3}); bad(given={"a": dict(date="x", start=None)}); bad(drafted=5); bad(drafted="x" * 65)
    bad("An exam can hold at most 60 wishes.", wishes=[wish("early", subject="English", id="w%d" % i) for i in range(61)])

@t
def what_the_person_gave_goes_when_the_paper_is_no_longer_suggested():
    s = an_exam([a_paper("a", date=MON, start="08:00"), a_paper("b", date=MON, start="10:00")], suggested=["a"], given={"a": dict(date=MON, start=None), "b": dict(date=MON, start=None)}, saved=True)
    same(s["given"], {"a": dict(date=MON, start=None)})

@t
def an_exam_page_from_before_keeps_the_new_fields():
    c, w = committee(), wish("early", subject="Drama")                       # no paper of that name
    s = an_exam([a_paper("a", date=MON, start="08:00"), a_paper("b", subject="Mathematics", date=MON, start="10:00")], suggested=["a", "b"], wishes=[w], starts=["08:00"], drafted="abc",
                given={"a": dict(date=MON, start=None), "b": dict(date=MON, start=None)}, saved=True)
    old = {k: v for k, v in s.items() if k not in ("wishes", "given", "drafted")}
    old["times"] = {k: v for k, v in s["times"].items() if k != "starts"}; old["name"] = "New name"
    r = c.put("/api/exams/" + s["id"], json=old); same(r.status_code, 200)
    now = XS.load(s["id"])
    same((now["name"], now["wishes"], now["given"], now["drafted"], now["times"]["starts"]), ("New name", [w], s["given"], "abc", ["08:00"]))
    now["papers"][0]["date"] = TUE
    r = c.put("/api/exams/" + s["id"], json=now); same(r.status_code, 200)
    now = XS.load(s["id"]); same((now["given"], now["suggested"]), ({"b": dict(date=MON, start=None)}, ["b"]))
    b = io.BytesIO(P.paper_list_xlsx(an_exam([a_paper("z")])))
    r = c.post("/api/exams/%s/papers.xlsx" % s["id"], data=dict(file=(b, "p.xlsx"))); same(r.status_code, 200)
    now = XS.load(s["id"]); same((now["wishes"], now["given"], len(now["papers"])), ([w], {}, 1))
    before = XS.load(s["id"])
    for odd in (dict(wishes=[dict(kind="fly")]), dict(times=dict(before["times"], starts=["8.00"])), dict(given="x")):
        r = c.put("/api/exams/" + s["id"], json=dict(before, **odd)); same(r.status_code, 400); assert r.get_json()["error"]
    same(XS.load(s["id"]), before)

@t
def start_times_do_not_hide_the_offer_of_last_time_and_are_said():
    last = dict(id="o", name="Old", kind="exam", times=dict(report="08:15", min_break=30, max_papers=3), seating=None, supervision=None, scripts=None)
    line = lambda s: next(l for l in facts.checklist(s, PUB, CAL, XS_, last) if l["key"] == "times")
    same(line(an_exam(starts=["08:00"]))["state"], "last")
    s = an_exam(starts=["08:00", "10:30"]); s["times"]["max_papers"] = 1
    same(line(s)["text"], "Report 07:30, 20 minutes between papers, 1 a day at most. Papers start at 08:00 and 10:30.")
    s["times"]["starts"] = ["08:00", "10:30", "13:00"]; assert line(s)["text"].endswith("Papers start at 08:00, 10:30 and 13:00.")

@t
def last_times_choices_keep_this_exams_start_times_unless_they_bring_their_own():
    shutil.rmtree(XS.DIR, ignore_errors=True)
    old = an_exam(saved=True); old["times"].update(max_papers=1); old["created_at"] = "2026-01-01T00:00:00"; old = XS.save(old, PUB, CAL, "x")
    s = an_exam(starts=["09:00"], saved=True); env = FakeEnv()
    ST.run(env, Talk(s["id"]), "keep_last", {})
    same(env.load(s["id"])["times"], dict(report="07:30", min_break=20, max_papers=1, starts=["09:00"]))
    old["times"]["starts"] = ["08:00"]; XS.save(old, PUB, CAL, "x")
    ST.run(env, Talk(s["id"]), "keep_last", {})
    same(env.load(s["id"])["times"]["starts"], ["08:00"])

# ---------------------------------------------------------------- changes by hand
from plan import undo as U, talk as T  # noqa: E402
def by_hand(papers=(), **kw):
    """(env, exam id, do): do(action, args) makes a change by hand and keeps it for Undo, as the routes do"""
    shutil.rmtree(XS.DIR, ignore_errors=True)
    env = FakeEnv(PUB); env.hand = True
    s = an_exam(papers, saved=True, **kw)
    def do(action, args):
        step = ST.run(env, ST.Hand(s["id"]), action, args); U.push("p:1", step); return step
    return env, s["id"], do
def at(env, ex): return {p["id"]: (p["date"], p["start"]) for p in env.load(ex)["papers"]}
def bare(s): return {k: v for k, v in s.items() if k not in ("rev", "saved_at", "saved_by")}

@t
def a_paper_moved_by_hand_is_fixed_and_takes_its_partners_along():
    env, ex, do = by_hand([a_paper("a", date=MON, start="08:00", together="Art"), a_paper("b", "Sec 4", date=MON, start="08:00", together="Art"), a_paper("c")],
                          suggested=["a", "b"], given={"a": dict(date=MON, start=None)})
    step = do("move", dict(id="a", date=TUE, start="10:30", was=[MON, "08:00"]))
    s = env.load(ex); same(at(env, ex), dict(a=(TUE, "10:30"), b=(TUE, "10:30"), c=(None, None)))
    same((s["suggested"], s["given"]), ([], {}))
    same(env.history[-1]["by"], "Ms Ivy Teo"); assert env.history[-1]["text"].startswith("Mid-Year: Sec 3 English moved from 08:00 on Mon 5 Oct to 10:30 on Tue 6 Oct"), env.history[-1]
    raises(Refused, lambda: do("move", dict(id="a", date=None, start=None, was=[MON, "08:00"])), "That paper was changed since you looked. Look again.")
    raises(Refused, lambda: do("move", dict(id="a", date="2026-10-12", start="08:00", was=[TUE, "10:30"])), "Mon 12 Oct is not a date of this exam.")
    raises(Refused, lambda: do("move", dict(id="zz", date=MON, start="08:00", was=[None, None])))
    for odd in (dict(id="a", date=MON, start="08:00"), dict(id="a", date=MON, start="8 am", was=[TUE, "10:30"]), dict(id="a", date=MON, start="08:00", was="x"), dict(id=["a"], date=MON, start=None, was=[None, None])):
        raises(Refused, lambda: do("move", odd))
    do("move", dict(id="c", date=WED, start=None, was=[None, None])); same(at(env, ex)["c"], (WED, None))
    do("move", dict(id="a", date=None, start=None, was=[TUE, "10:30"])); same(at(env, ex), dict(a=(None, None), b=(None, None), c=(WED, None)))
    U.back("p:1", env, ex); U.back("p:1", env, ex); U.back("p:1", env, ex)
    s = env.load(ex); same((at(env, ex)["a"], s["suggested"], s["given"]), ((MON, "08:00"), ["a", "b"], {"a": dict(date=MON, start=None)}))

@t
def a_make_up_can_be_moved_to_a_day_outside_the_exam():
    env, ex, do = by_hand([a_paper("m", who="students", students=["3A-01"], date=MON, start="08:00")])
    do("move", dict(id="m", date="2026-10-13", start="08:00", was=[MON, "08:00"])); same(at(env, ex)["m"], ("2026-10-13", "08:00"))

@t
def agreeing_makes_a_suggested_time_the_persons():
    env, ex, do = by_hand([a_paper("a", date=MON, start="08:00"), a_paper("b", date=TUE, start="08:00")], suggested=["a", "b"], given={"a": dict(date=MON, start=None)})
    same(do("agree", dict(ids=["a"]))["text"], "Agreed 08:00 on Mon 5 Oct for Sec 3 English")
    s = env.load(ex); same((s["suggested"], s["given"]), (["b"], {}))
    raises(Refused, lambda: do("agree", dict(ids=["a"])), "That is how it is already.")
    raises(Refused, lambda: do("agree", dict(ids=["zz"]))); raises(Refused, lambda: do("agree", dict(ids=[])))

@t
def papers_can_be_made_to_sit_together_and_apart_again():
    env, ex, do = by_hand([a_paper("a", subject="Art"), a_paper("b", "Sec 4", "Art"), a_paper("c", subject="English", together="Art"), a_paper("d", subject="Literature")])
    tog = lambda: [p["together"] for p in env.load(ex)["papers"]]
    same(do("together", dict(ids=["a", "b"]))["text"], "Sec 3 Art and Sec 4 Art sit together"); same(tog(), ["Art 2", "Art 2", "Art", ""])
    do("together", dict(ids=["d", "a"])); same(tog(), ["Art 2", "Art 2", "Art", "Art 2"])
    same(do("together", dict(name="Art 2"))["text"], "Sec 3 Art, Sec 4 Art and Sec 3 Literature no longer sit together"); same(tog(), ["", "", "Art", ""])
    for odd in (dict(ids=["a"]), dict(ids=["a", "a"]), dict(ids=["a", "zz"]), dict(name=""), dict(name="Nope"), dict(ids=["a", "b"], name="Art"), {}):
        raises(Refused, lambda: do("together", odd))

@t
def wishes_go_in_by_the_papers_they_name():
    env, ex, do = by_hand([a_paper("a"), a_paper("b", subject="Mathematics")])
    w = dict(kind="days", must=True, who=who(subject="English"), only=False, dates=[], weekdays=[4])
    step = do("wishes", dict(add=[w])); kept, = env.load(ex)["wishes"]
    same((step["text"], {k: v for k, v in kept.items() if k != "id"}), ("Added the wish: English: not on a Friday", w))
    raises(Refused, lambda: do("wishes", dict(add=[dict(w, who=who(subject="Drama"))])), "No paper in this exam matches that.")
    raises(Refused, lambda: do("wishes", dict(add=[dict(kind="apart", must=True, who=who(subject="English"), other=who(subject="Drama"), days=1)])), "No paper in this exam matches that.")
    raises(Refused, lambda: do("wishes", dict(add=[w])), "That is how it is already.")
    do("wishes", dict(add=[dict(w, must=False)])); same([(x["id"], x["must"]) for x in env.load(ex)["wishes"]], [(kept["id"], False)])
    raises(Refused, lambda: do("wishes", dict(add=[dict(w, who=who())])), "Say which papers this is for.")
    raises(Refused, lambda: do("wishes", dict(remove=["zz"]))); raises(Refused, lambda: do("wishes", {}))
    same(do("wishes", dict(remove=[kept["id"]]))["text"], "Took out the wish: English: not on a Friday, if possible"); same(env.load(ex)["wishes"], [])
    U.back("p:1", env, ex); same(len(env.load(ex)["wishes"]), 1); U.back("p:1", env, ex); same(env.load(ex)["wishes"], [kept])
    U.back("p:1", env, ex); same(env.load(ex).get("wishes") or [], [])

@t
def start_times_and_papers_from_the_subjects_go_in_by_hand():
    env, ex, do = by_hand()
    same(do("starts", dict(starts=["10:30", "8:00"]))["text"], "Set the usual start times: 08:00 and 10:30"); same(env.load(ex)["times"]["starts"], ["08:00", "10:30"])
    raises(Refused, lambda: do("starts", dict(starts=["soon"])), "Give a time such as 08:00."); raises(Refused, lambda: do("starts", dict(starts="08:00")))
    n = len(P.fill_from_subjects(env.load(ex), MODEL)); same(do("fill", {})["text"], f"Added {n} papers from the subjects"); same(len(env.load(ex)["papers"]), n)
    raises(Refused, lambda: do("fill", {}), "Every subject has a paper already.")
    do("starts", dict(starts=[])); same(env.load(ex)["times"].get("starts"), [])
    for _ in range(3): U.back("p:1", env, ex)
    s = env.load(ex); same((s["papers"], "starts" in s["times"]), ([], False))

@t
def a_draft_goes_in_as_one_step_and_only_on_the_exam_it_was_worked_out_for():
    env, ex, do = by_hand([a_paper("a", date=WED), a_paper("b", date=MON, start="08:00"), a_paper("c", date=MON, start="10:30"), a_paper("d", date=TUE, start="08:00")], suggested=["b", "c"], given={"c": dict(date=MON, start=None)})
    first = env.load(ex); args = dict(rev=first["rev"], times={"a": [WED, "08:00"], "b": [TUE, "10:30"]}, out=["c"], given={"a": dict(date=WED, start=None)}, mark="m1")
    raises(Refused, lambda: do("draft", dict(args, rev=first["rev"] - 1)), "The exam was changed while the draft was being worked out, so nothing was put in. Press Draft the rest again.")
    step = do("draft", args); s = env.load(ex)
    same(at(env, ex), dict(a=(WED, "08:00"), b=(TUE, "10:30"), c=(MON, None), d=(TUE, "08:00")))
    same((sorted(s["suggested"]), s["given"], s["drafted"]), (["a", "b"], {"a": dict(date=WED, start=None)}, "m1"))
    same(step["text"], "Drafted the times: 1 paper given a time, 1 moved, 1 left without")
    from exams import drafting as DR
    ap = DR.applied(first, {k: args[k] for k in ("times", "out", "given")})
    same({k: ap[k] for k in ("papers", "given")}, {k: s[k] for k in ("papers", "given")}); same(sorted(ap["suggested"]), sorted(s["suggested"]))
    U.back("p:1", env, ex); same({k: v for k, v in bare(env.load(ex)).items() if k not in ("drafted", "suggested")}, {k: v for k, v in bare(first).items() if k != "suggested"})
    same(sorted(env.load(ex)["suggested"]), ["b", "c"])

# ---------------------------------------------------------------- Undo
def a_talk(env, ex):
    T._talks.clear()
    return T.open("p:1", env, ex)

@t
def undo_goes_back_step_by_step_by_hand_and_by_chat():
    env, ex, do = by_hand([a_paper("a")]); first = bare(env.load(ex)); talk = a_talk(env, ex)
    env.hand = False
    T._handle(talk, env, "set_papers", dict(add=[dict(level="Sec 3", subject="Mathematics", paper="", minutes=60, who="groups", together="")], change=[], remove=[]), [], {})
    line = talk.lines[-1]; same(line["text"], "Added 1 paper"); same(env.history[-1]["by"], "Ms Ivy Teo, with Plan with AI"); env.hand = True
    do("move", dict(id="a", date=MON, start="08:00", was=[None, None]))
    do("wishes", dict(add=[wish("early", subject="English")]))
    same(U.top("p:1", ex)["action"], "wishes"); same(U.top("p:2", ex), None); same(U.top("p:1", "other"), None)
    U.back("p:1", env, ex); U.back("p:1", env, ex); same(at(env, ex)["a"], (None, None)); same(len(env.load(ex)["papers"]), 2)
    same(U.back("p:1", env, ex)["text"], "Taken back: Added 1 paper")
    same(bare(env.load(ex)), first)
    same([l["undo"] for l in T.view(talk, env)["lines"] if l["n"] == line["n"]], [False])                      # the talk's own line says Taken back
    raises(Refused, lambda: U.back("p:1", env, ex), "There is nothing to undo.")

@t
def a_step_taken_back_in_the_talk_is_not_undone_twice():
    env, ex, do = by_hand([a_paper("a")]); talk = a_talk(env, ex)
    do("move", dict(id="a", date=MON, start="08:00", was=[None, None]))
    T._handle(talk, env, "set_papers", dict(add=[], change=[dict(id="a", level=None, subject=None, paper=None, minutes=90, who=None, together=None)], remove=[]), [], {})
    T.undo(talk, env, talk.lines[-1]["step"]); same(U.top("p:1", ex)["action"], "move")

@t
def the_last_twenty_are_kept_until_the_person_signs_out_or_twelve_hours():
    env, ex, do = by_hand([a_paper("a")])
    for i in range(21): do("move", dict(id="a", date=MON, start="%02d:%02d" % (8 + i // 6, i % 6 * 10), was=list(at(env, ex)["a"])))
    for i in range(20): U.back("p:1", env, ex)
    raises(Refused, lambda: U.back("p:1", env, ex), "There is nothing to undo."); same(at(env, ex)["a"], (MON, "08:00"))
    do("move", dict(id="a", date=TUE, start="08:00", was=[MON, "08:00"]))
    real = U._now; U._now = lambda: real() + 12 * 3600
    try: same(U.top("p:1", ex), None)
    finally: U._now = real
    do("move", dict(id="a", date=WED, start="08:00", was=[TUE, "08:00"])); assert U.top("p:1", ex)
    from plan import web
    web.signed_out(["p:1", None]); same(U.top("p:1", ex), None)

@t
def undo_leaves_someone_elses_change_and_goes_on():
    env, ex, do = by_hand([a_paper("a"), a_paper("b", subject="Mathematics")])
    do("move", dict(id="a", date=TUE, start="08:00", was=[None, None])); do("move", dict(id="b", date=TUE, start="10:30", was=[None, None]))
    env.by_hand(ex, edit=lambda s: s["papers"][1].update(date=WED))           # Mr Page Person, on the exam page
    said = raises(Refused, lambda: U.back("p:1", env, ex)); assert said.startswith("Nothing was taken back: ") and "Mr Page Person" in said, said
    U.back("p:1", env, ex); same(at(env, ex), dict(a=(None, None), b=(WED, "10:30")))
    raises(Refused, lambda: U.back("p:1", env, ex), "There is nothing to undo.")

@t
def undo_waits_when_the_person_may_not_change_the_exam_now():
    env, ex, do = by_hand([a_paper("a")]); do("move", dict(id="a", date=TUE, start="08:00", was=[None, None]))
    env.right = False; raises(Refused, lambda: U.back("p:1", env, ex)); env.right = True
    env.by_hand(ex, status="waiting"); raises(Refused, lambda: U.back("p:1", env, ex), ST.SENT)
    env.by_hand(ex, status="draft"); U.back("p:1", env, ex); same(at(env, ex)["a"], (None, None))

@t
def the_talk_is_told_what_was_done_by_hand():
    env, ex, do = by_hand([a_paper("a")]); talk = a_talk(env, ex); talk.offered["a"] = [dict(date=MON, start="08:00")]
    T.tell("p:2", ex, "x"); T.tell("p:1", "other", "x"); same((len(talk.offered), talk.notes), (1, []))
    T.tell("p:1", ex, "Sec 3 English set for 08:00 on Mon 5 Oct"); same((talk.offered, talk.notes), ({}, ["Changed by hand on the page: Sec 3 English set for 08:00 on Mon 5 Oct"]))
    for i in range(30): T.tell("p:1", ex, "Moved %d" % i)
    assert len(talk.notes) <= 6 and "Read the exam again" in talk.notes[-1], talk.notes

print(f"{COUNT} exam board tests passed")
