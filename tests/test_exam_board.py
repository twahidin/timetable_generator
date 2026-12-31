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

print(f"{COUNT} exam board tests passed")
