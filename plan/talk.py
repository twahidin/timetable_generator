"""The talks of the planning chat. A talk lives only in the server's memory, belongs to the person (or the shared committee
session) that started it, holds the lines the page shows and the history the AI is sent, and runs each answer on a thread of
its own while the page polls. It is the one place where names become codes on the way to the AI (Names.out, Names.scrub)
and codes become names on the way back (Names.back), where a tool the AI asks for becomes a step on the draft, and where the
limits are kept. No Flask here and nothing of app.py. Nothing of a talk is written to disk or to a log.

A talk is the exam planner's, or has a desk (plan/specialdesk.py), which gives what differs for the special timetable planner: what the AI is told
and may do, its actions, the view's own part and taking back. The hiding, the limits and the talk itself are the same code for both.

Locks: the server's lock (_server) guards the list of talks and the answer slots; each talk's own lock guards its lines,
steps and notes. Neither is ever held while the AI is called or while a step runs (schedules.editing() is taken inside a
step only). When both are taken, the talk's lock comes first."""
import collections
import copy
import logging
import secrets
import threading
import time
import traceback

from exams import approval as _approval
from exams import make as _make
from exams import schedules as _schedules
from plan import ai as _ai
from plan import facts as _facts
from plan import steps as _steps
from plan import undo as _undo
from plan.names import Names
from plan.steps import Refused
import student_names

log = logging.getLogger("plan")

LIMITS = dict(typed=2000, list=20000, rounds=12, answer=180, list_job=300, messages=60, at_once=2,
              an_hour=60, idle=12 * 3600, talks=5)        # seconds for answer, list_job and idle; talks: at most an owner

EMPTY = "Type what you want to say first."
TOO_LONG = "Keep it under 2,000 characters."
NO_PICK = "That answer is not offered now. Type what you mean instead."
WORKING = "The AI is still answering. Wait, or press Stop."
LONG = "This talk is long. Start a new one; your exam carries on."
BUSY = "The AI is busy. Try again in a few minutes."
AT_ONCE = "The AI is working on other answers. Try again in a moment."
LOST = "This talk was lost when the app restarted. Your exam is safe: press Carry on."
REPUBLISHED = "The timetable was published again: codes and checks are fresh."
WAIT_UNDO = "Wait for the answer, or press Stop."
NO_STEP = "That step is not in this talk."
NO_EXAM = "No exam is started in this talk yet."
HIDDEN = "There are points the app does not show you. The person is told where to look."
NO_SLOTS = "The app has no time to offer for that paper."
SHOWN = "Shown."
NO_QUESTION = "Nothing was shown: give the question these answers are for."
NO_ANSWERS = "Nothing was shown: give the answers too, or only ask the question in your message."
NO_LIST = "No list is waiting."
READING = "A list is being read. Wait, or press Stop."
WAIT_LIST = "Say Yes, all or Not now to the list above first."
WAIT_CHANGE = "Say Yes, change them or Leave them to the table above first."
EMPTY_LIST = "Paste the list, or give a PDF, Word or Excel file."
NOT_WAITING = "That list is not waiting any more."
CARRY_ON = "This talk carries on with {name}. Say what you want to do next."
GONE = _steps.GONE
BY_HAND = "Changed by hand on the page:"
MANY_BY_HAND = "The person changed more by hand on the page. Read the exam again before you say how it stands."

THINKING = "Thinking"
PROGRESS = dict(read_exam="Reading the draft", read_school="Reading the timetable", read_checks="Checking the times",
                offer_slots="Looking for times that fit", draft_times="Working out the times", change_settings="Reading the exam settings",
                offer_make="Checking what is there", read_made="Reading what came out")
FILLING = "Filling in the draft"
CHANGES = ("papers", "times", "suggested", "days", "put_list")      # the steps after which the app adds its own check lines
QUICK, QUICK_LEN, QUESTION_LEN = 4, 60, 300
EARLIER = 3                         # the messages before the last one whose unused words may still give a paper its time

_now = time.time                    # the clock of the idle limit and the hour's answers (the tests put in their own)
_server = threading.Lock()
_talks = {}                         # id -> Talk
_running = [0]                      # answers running now, on the whole server
_starts = collections.deque()       # when each answer of the last hour started


def _fault(e):
    """the type of a fault and its frames, never its text"""
    frames = "; ".join(f"{f.filename.rsplit('/', 1)[-1]}:{f.lineno} {f.name}" for f in traceback.extract_tb(e.__traceback__))
    log.error("plan.talk fault %s at %s", type(e).__name__, frames)


NO_NAMES = "Plan with AI cannot start: the site has not read the student names, so it could not hide one typed here."


def _hidden_line(n) -> str:
    return f"{n} more {'point' if n == 1 else 'points'} with extra time: see the Papers tab."


def _names(env, pub) -> Names:
    model = (pub or {}).get("model") or {}              # the published students hold IDs only: the names to hide are read from the hub as the list is made, never kept
    read = student_names.get()
    return Names(pub, env.people(), [dict(s, name=read.get(s.get("id")) or s.get("name") or s.get("id")) for s in model.get("students") or []] if model.get("students") else model.get("students"))


def _stamp(pub) -> tuple:
    """what a talk's names and checks were made from: (the published time, a hash of the published students); a student
    saved on the Students step moves the second and not the first, and so does a change of the names read from the hub"""
    import students                                     # here: it reads the store, which plan does not need otherwise
    return _make.published_at(pub or {}), students.people_stamp(pub) + ":" + student_names.stamp()   # the names read from the hub count too: a new name is a new list to hide


def _whose(env, pub) -> tuple:
    """what a talk's names were made from: _stamp, and the people on the listing, whom a new account adds to"""
    return *_stamp(pub), hash(tuple(sorted((str(p.get("name")), str(p.get("short"))) for p in env.people() or [] if isinstance(p, dict))))


def _need_names(pub):
    """Refused(NO_NAMES) when the published timetable has students and their names are not read: a name typed here could
    not be hidden from the AI. Checked at the start of a talk and on every message and paste after it"""
    if not ((pub or {}).get("model") or {}).get("students"):
        return
    student_names.get()                                 # after a restart the first one to ask starts the read, and waits for it a few seconds
    if not student_names.ready():
        raise Refused(NO_NAMES)


def _exam_of(env, id):
    s = env.load(id) if isinstance(id, str) and id else None
    return s if isinstance(s, dict) and s.get("kind") in _schedules.KINDS else None


# ---------------------------------------------------------------- a talk
class Talk:
    """the talk state of plan.steps (exam, words, earlier, offered, last_rev) and its own: id, owner, lines, messages, steps, names, stamp,
    times (the papers' times when words were sent), spent (the words used for a time in the answer running), notes, lock, halt (the stop of the answer or list job running), working, progress; reading (a list job runs),
    held (a document that was read and waits for its exam to be started, or None) and what a document left to ask, as
    plan/docask.py keeps it: asks (ask id -> what it asks), wait (papers that wait for a yes or a length), change (papers
    that wait for a yes to a new time), wishes (those whose papers wait) and count (the papers numbered so far)"""

    def __init__(self, owner, names, stamp, desk=None):
        self.id, self.owner, self.desk = secrets.token_urlsafe(18), owner, desk
        self.exam, self.words, self.offered, self.last_rev = None, [], {}, None
        self.earlier, self.times, self.spent = [], {}, []      # earlier: of each of the last few messages, its times and what is left of it
        self.lines, self.messages, self.steps, self.notes = [], [], {}, []
        self.names, self.stamp = names, stamp
        self.lock, self.halt = threading.Lock(), threading.Event()
        self.working, self.busy, self.progress, self.closed, self.begun, self.gone_said = False, False, "", False, False, False
        self.thread, self.used, self._n = None, _now(), 0
        self.reading, self.held, self.asks, self.wait, self.change, self.wishes, self.count = False, None, {}, [], [], [], 0
        self.checked = None                         # (key, checklist): the last checklist view made, and what it was made from

    @property
    def waiting(self):
        """the id of the table "As written / Read as" that waits for a yes, or None"""
        return next((i for i, a in self.asks.items() if a["q"] == "words"), None)

    def blocked(self) -> str:
        """"" when another list may be given, else the sentence that says what to answer first"""
        return WAIT_LIST if self.waiting else WAIT_CHANGE if any(a["q"] == "change" for a in self.asks.values()) else ""

    def add(self, kind, text, step=None, undo=None, quick=None) -> dict:
        """a line (under the talk's lock); n counts from 1 and never changes"""
        self._n += 1
        line = dict(n=self._n, kind=kind, text=text, step=step, undo=undo, buttons=[], table=None, quick=list(quick or []))
        self.lines.append(line)
        return line


def open(owner, env, exam=None, desk=None) -> Talk:
    """a new talk for owner (a person's id or the shared session's plan_sid), on exam when given; desk: what it is about when that is no exam"""
    if not isinstance(owner, str) or not owner:
        raise ValueError("a talk needs its owner")
    sweep(_now())
    env.may()
    s = None
    if exam is not None:
        s = _exam_of(env, exam)
        if s is None:
            raise Refused(GONE)
    pub = env.pub()
    _need_names(pub)
    talk = Talk(owner, _names(env, pub), _whose(env, pub), desk)
    if s is not None:
        talk.exam, talk.last_rev = s["id"], _schedules.rev_of(s)
        talk.add("sys", CARRY_ON.format(name=s.get("name") or "this exam"))        # the page's line only: the AI has its own note
    with _server:
        mine = [t for t in _talks.values() if t.owner == owner]
        while len(mine) >= LIMITS["talks"]:
            idle = [t for t in mine if not t.working]
            if not idle:
                break
            old = min(idle, key=lambda t: t.used)
            _drop(old)
            mine.remove(old)
        _talks[talk.id] = talk
    return talk


def _drop(talk):
    """(under _server) the talk is gone; an answer still running ends at its next check"""
    _talks.pop(talk.id, None)
    talk.closed = True
    talk.halt.set()


def get(id, owner, about=None) -> Talk | None:
    """the talk with this id when it is owner's and about that (its desk's id; None: the exam planner's); None for any other owner, a closed
    one, or after a restart"""
    sweep(_now())
    with _server:
        t = _talks.get(id) if isinstance(id, str) else None
        if t is None or t.closed or t.owner != owner or not isinstance(owner, str) or getattr(t.desk, "id", None) != about:
            return None
        t.used = _now()
        return t


def sweep(now):
    """drop the talks left idle 12 hours, and the closed ones"""
    with _server:
        for t in [t for t in _talks.values() if t.closed or now - t.used >= LIMITS["idle"]]:
            _drop(t)


def close(talk):
    with _server:
        _drop(talk)


def drop_owner(owner):
    """every talk of this owner is gone (they signed out); an answer still running ends at its next check"""
    with _server:
        for t in [t for t in _talks.values() if t.owner == owner]:
            _drop(t)


def stop(talk):
    """the answer running ends at its next check; a step already running finishes whole. Nothing when not working"""
    with talk.lock:
        if talk.working:
            talk.halt.set()


def wait(talk, timeout) -> bool:
    """join the answer's thread (for the tests): True when it has ended"""
    th = talk.thread
    if th is not None:
        th.join(timeout)
        return not th.is_alive()
    return True


# ---------------------------------------------------------------- the server's slots
def _take():
    """(a stamp) one of the 2 at a time and of the 60 an hour, or Refused"""
    with _server:
        now = _now()
        while _starts and now - _starts[0] >= 3600:
            _starts.popleft()
        if len(_starts) >= LIMITS["an_hour"]:
            raise Refused(BUSY)
        if _running[0] >= LIMITS["at_once"]:
            raise Refused(AT_ONCE)
        _running[0] += 1
        _starts.append(now)
        return now


def _give(stamp, used=True):
    with _server:
        _running[0] = max(0, _running[0] - 1)
        if not used:
            try:
                _starts.remove(stamp)
            except ValueError:
                pass


# ---------------------------------------------------------------- an answer
def _last_quick(talk) -> list:
    """the quick answers that may be pressed now: the last ai line's, when no message of the person came after it"""
    for l in reversed(talk.lines):
        if l["kind"] == "me":
            return []
        if l["kind"] == "ai":
            return l["quick"]
    return []


def _first_notes(talk, env, pub) -> list:
    """what the AI is told in the first message of a talk: the exam it is on and its status, and what is missing"""
    if talk.desk:
        return talk.desk.first(env)
    out = []
    if talk.exam:
        s = _exam_of(env, talk.exam)
        if s is not None:
            out.append(f"This talk is on the exam {s.get('name')}. Its status: {_approval.label(s, env.today())}.")
            why = _steps.editable(s, env.today())
            if why:
                out.append(why)
    out += [m["text"] for m in _facts.missing(pub, env.cal(), env.settings())]
    return out


def _times(talk, env):
    """the papers' times as they are saved now; None when the exam cannot be read, and then these words set none later on"""
    try:
        return _steps.times_of(_exam_of(env, talk.exam))
    except Exception as e:
        _fault(e)
        return None


def _newer(talk, env, pub):
    """(the names to hide, their stamp) when the timetable, its students, the accounts or the names read changed since the
    talk's were made, else None. Called outside the talk's lock: it reads the timetable"""
    fresh = _whose(env, pub)
    return (_names(env, pub), fresh) if fresh != talk.stamp else None


def _take_names(talk, new):
    """(under the talk's lock) from now on these names are hidden; the AI is told when a code may stand for someone else"""
    if new is None:
        return
    names, fresh = new
    again = fresh[0] != talk.stamp[0]                         # published again; else only the students changed
    moved = getattr(names, "_code", None) != getattr(talk.names, "_code", None)   # a new student's ID can move a teacher's code
    talk.names, talk.stamp = names, fresh
    if again: talk.add("sys", REPUBLISHED)
    if again or moved:
        talk.offered = {}
        talk.notes.append(("The timetable was published again" if again else "The people on the timetable changed")
                          + ": the codes of people start again from this message, "
                          "so a code in an earlier message may stand for someone else now.")


def _told(talk, names, first, text, where):
    """(under the talk's lock) the names to hide as they are now, what the AI is to know first, then the person's text -> it as it was sent"""
    _take_names(talk, names)
    notes, talk.notes, talk.begun = first + talk.notes, [], True
    sent = talk.names.out(text, where)
    if notes:
        talk.messages.append(dict(role="user", content="\n".join(f"[The app: {talk.names.out(n, 'app')}]" for n in notes)))
    talk.messages.append(dict(role="user", content=sent))
    return sent


def _before(talk, env, pub) -> list:
    """what the AI is told before the next message: at a talk's first, what it is on; later, what its desk has to say"""
    return _first_notes(talk, env, pub) if not talk.begun else talk.desk.news(env) if talk.desk else []


def words_of(talk, text) -> str:
    """a sentence of the talk as its planner says it"""
    return talk.desk.WORDS.get(text, text) if talk.desk else text


def renew(talk, env):
    """the names to hide as they are now, before a document is sent"""
    new = _newer(talk, env, env.pub())
    with talk.lock:
        _take_names(talk, new)


def say(talk, env, text, pick=None, call=None):
    """the person's message (or the quick answer pick they pressed: then it is the message) -> the answer starts on its own
    thread and say returns at once. Refused with a sentence when it cannot start"""
    words = pick if pick is not None else text
    if not isinstance(words, str) or not words.strip():
        raise Refused(EMPTY)
    words = words.strip()
    if len(words) > LIMITS["typed"]:
        raise Refused(TOO_LONG)
    env.may()                                           # a right that ended is refused before anything is sent
    _need_names(env.pub())                              # on every message, before the names list is rebuilt or anything is sent
    with talk.lock:
        if talk.closed:
            raise Refused(LOST)
        if pick is not None and words not in _last_quick(talk):
            raise Refused(NO_PICK)
        if talk.working or talk.busy:
            raise Refused(READING if talk.reading else WORKING)
        if sum(l["kind"] == "me" for l in talk.lines) >= LIMITS["messages"]:
            raise Refused(words_of(talk, LONG))
        stamp = _take()
        talk.working, talk.progress, talk.halt = True, THINKING, threading.Event()
        halt = talk.halt
    started = False
    try:
        pub = env.pub()
        names = _newer(talk, env, pub)
        first = _before(talk, env, pub)
        times = None if talk.desk else _times(talk, env)        # a special timetable has no papers
        with talk.lock:
            talk.words, talk.times = [_told(talk, names, first, words, "typed")], times
            talk.add("me", words)
            talk.used = _now()
            deadline = time.monotonic() + LIMITS["answer"]
            talk.thread = threading.Thread(target=_answer, args=(talk, env, halt, deadline, call, stamp), daemon=True)
            talk.thread.start()
            started = True
    finally:
        if not started:
            with talk.lock:
                talk.working, talk.progress, talk.words = False, "", []
            _give(stamp, used=False)


def _mend(messages):
    """every tool_use of the last reply has its tool_result (run_loop sees to it; this is for a fault inside it)"""
    last = messages[-1] if messages else None
    if not isinstance(last, dict) or last.get("role") != "assistant" or not isinstance(last.get("content"), list):
        return
    ids = [_ai._get(b, "id") for b in last["content"] if _ai._get(b, "type") == "tool_use"]
    if ids:
        messages.append(dict(role="user", content=[dict(type="tool_result", tool_use_id=i, content=_ai.STOPPED, is_error=True)
                                                   for i in ids]))


def _answer(talk, env, halt, deadline, call, stamp):
    """the thread of one answer: the loop, then its lines; working ends and the slot is given back whatever happens"""
    texts, quick, seen, status = [], [], {}, "failed"
    try:
        got = _ai.run_loop(talk.messages, texts.append, lambda name, args: _tool(talk, env, name, args, quick, seen), halt,
                           deadline, call=call, max_rounds=LIMITS["rounds"], **(dict(brief=talk.desk.brief()) if talk.desk else {}))
        status = got.get("status") if isinstance(got, dict) else "failed"
    except Exception as e:
        _fault(e)
        status = "failed"
    finally:
        try:
            _mend(talk.messages)
            with talk.lock:
                try:
                    if talk.desk:
                        talk.desk.ended(talk)           # before the answer's text: its quick answers show under the last line only
                finally:
                    _end(talk, status if status == "done" or not halt.is_set() else "stopped", texts, quick)   # a whole answer is shown
        except Exception as e:
            _fault(e)
        finally:
            _give(stamp)                                # first: the talk's next answer never finds its own slot still taken
            with talk.lock:
                sent, spent = talk.earlier + [dict(times=talk.times, left=talk.words)], talk.spent
                talk.working, talk.progress, talk.words, talk.spent, talk.used = False, "", [], [], _now()
                talk.earlier = [dict(m, left=[x for part in m["left"] for x in _steps.unused(part, spent)]) for m in sent[-EARLIER:]]


def _end(talk, status, texts, quick):
    """(under the talk's lock) the answer's lines: its text with the quick answers when done; else the text there was, then
    the sentence of how it ended. A stopped answer gives no ai line. quick: the question, then its answers; the question is
    added when the text does not end with one of its own, so that the buttons never stand alone"""
    text = talk.names.back("\n\n".join(t for t in texts if isinstance(t, str) and t.strip()).strip())
    if status == "done":
        ask = talk.names.back(quick[0])[:QUESTION_LEN] if quick else ""
        if not text.endswith("?") and ask not in text:
            text = f"{text}\n\n{ask}".strip()
        if text or quick:
            talk.add("ai", text, quick=[talk.names.back(q) for q in quick[1:]])
        return
    if status == "stopped":
        talk.add("sys", _ai.STOPPED)
        return
    if text:
        talk.add("ai", text)
    talk.add("sys", _ai.SENTENCES.get(status, _ai.SENTENCES["failed"]))


def keep(talk, step):
    """(under the talk's lock) a step of this talk, to be taken back at its line or by the planner's Undo: one object in both"""
    talk.steps[step["id"]] = step
    _undo.push(talk.owner, step)


# ---------------------------------------------------------------- the tools
def _tool(talk, env, name, args, quick, seen):
    """one tool the AI asked for -> its result, names made codes. Never raises for a refusal: the sentence is the result"""
    with talk.lock:
        talk.progress = (talk.desk.PROGRESS.get(name) or THINKING) if talk.desk else PROGRESS.get(name) or (FILLING if name in _ai.ACTIONS or name in _ai.DOINGS else THINKING)
    try:
        try:
            env.may()                                   # a right that ended while the AI answered: reads are refused too
            r = (talk.desk.do if talk.desk else _handle)(talk, env, name, args, quick, seen)
        except Refused as e:
            r = str(e)
        return talk.names.scrub(r, "app")
    finally:
        with talk.lock:
            talk.progress = THINKING


def _back(names, x):
    """every string value put back to names, to any depth (keys never)"""
    if isinstance(x, str):
        return names.back(x)
    if isinstance(x, dict):
        return {k: _back(names, v) for k, v in x.items()}
    if isinstance(x, list):
        return [_back(names, v) for v in x]
    return x


def _need_exam(talk, env):
    if not talk.exam:
        raise Refused(NO_EXAM)
    s = _exam_of(env, talk.exam)
    if s is None:
        raise Refused(GONE)
    return s


def _for_ai(c) -> dict:
    """the checks as the AI is shown them: never the reason of the points it cannot see"""
    return dict(errors=[dict(text=e) for e in c.get("errors") or []], warnings=[dict(text=w) for w in c.get("warnings") or []],
                unchecked=[dict(text=c["unchecked"])] if c.get("unchecked") else [],
                hidden=[dict(text=HIDDEN)] if c.get("hidden") else [])


def _checks(talk, env, seen):
    """the app's check of the exam now, with its own sys lines (the same text not twice in a row for one answer)"""
    s = _exam_of(env, talk.exam) if talk.exam else None
    if s is None:
        return None
    c = _facts.checks(s, env.pub(), env.cal(), env.settings())
    with talk.lock:
        for key, text in (("hidden", _hidden_line(c["hidden"]) if c.get("hidden") else ""), ("unchecked", c.get("unchecked") or "")):
            if text and seen.get(key) != text:
                talk.add("sys", text)
            seen[key] = text
    return c


def offer(args, quick) -> str:
    """the question the AI asks and its quick answers, shown under its text: quick is the question, then the answers"""
    question, got = args.get("question"), args.get("answers")
    quick.clear()                                       # of a question before this one: they are no answers to what is asked now
    if not isinstance(question, str) or not question.strip():
        return NO_QUESTION
    got = [x.strip()[:QUICK_LEN] for x in (got if isinstance(got, list) else []) if isinstance(x, str) and x.strip()][:QUICK]
    if not got:
        return NO_ANSWERS
    quick[:] = [question.strip()] + got
    return SHOWN


def _handle(talk, env, name, args, quick, seen):
    if name == "read_exam":
        s = _need_exam(talk, env)
        pub, cal, xset = env.pub(), env.cal(), env.settings()
        last = _facts.last_values(s, env.all_saved())
        lines = [dict(key=l["key"], title=l["title"], state=l["state"], text=l["text"])
                 for l in _facts.checklist(s, pub, cal, xset, last)]
        return dict(exam=_facts.overview(s, pub, cal, xset), checklist=lines)
    if name == "read_school":
        pub, xset = env.pub(), env.settings()
        return dict(school=_facts.school(pub, xset), missing=[m["text"] for m in _facts.missing(pub, env.cal(), xset)])
    if name == "read_checks":
        s = _need_exam(talk, env)
        return _for_ai(_facts.checks(s, env.pub(), env.cal(), env.settings()))
    if name == "offer_slots":
        s = _need_exam(talk, env)
        paper = args.get("paper")
        if not isinstance(paper, str):
            return NO_SLOTS
        pub, cal, xset = env.pub(), env.cal(), env.settings()
        found = _facts.slots(s, pub, cal, xset, paper)
        talk.offered[paper] = found
        unchecked = _facts.checks(s, pub, cal, xset).get("unchecked") or ""
        if not found:
            return f"{NO_SLOTS} {unchecked}".strip()
        return dict(paper=paper, offers=found, unchecked=[dict(text=unchecked)] if unchecked else [])
    if name in _ai.ACTIONS:
        action, a, said = _ai.args_of(name, args)
        step = _steps.run(env, talk, action, _back(talk.names, a), said)
        with talk.lock:
            if action == "times":
                talk.spent.append(said)
            keep(talk, step)
            talk.add("did", talk.names.back(step["text"]), step=step["id"], undo=bool(step.get("can_undo")))
        out = dict(text=step["text"])
        if action == "start" and talk.held is not None:         # the document that waited for its exam goes in with it
            from plan import docask
            out["document"] = docask.fill_held(talk, env)
        if action in CHANGES:
            try:                                        # the step is done: a fault in its checks never hides that from the AI
                c = _checks(talk, env, seen)
                if c is not None:
                    checked = dict(out, checks=_for_ai(c))
                    talk.names.scrub(checked, "app")
                    out = checked
            except Exception as e:
                _fault(e)
        return out
    if name in _ai.DOINGS:
        from plan import talkdo
        return talkdo.DO[name](talk, env, _back(talk.names, args), seen)
    if name in _ai.CARDS:
        from plan import cards
        return cards.DO[name](talk, env, _back(talk.names, args), seen)
    if name == "offer_answers":
        return offer(args, quick)
    if name == "accept_list":
        from plan import docask
        return docask.accept(talk, env, args, seen)
    if name == "correct_list":
        from plan import docask
        return docask.correct(talk, env, args)
    return _ai.NO_SUCH


# ---------------------------------------------------------------- the person's own actions
def tell(owner, exam, text, but=None):
    """the person changed the exam outside the chat (by hand, by a draft, by Undo): in their talks on it no earlier offer
    stands, and the AI is told at the top of the next message; after a handful, to read the exam again. but: the talk that made
    the change itself"""
    with _server:
        mine = [t for t in _talks.values() if t.owner == owner and t.exam == exam and not t.closed and t is not but]
    for t in mine:
        with t.lock:
            t.offered = {}
            hand = [n for n in t.notes if n.startswith(BY_HAND)]
            if len(hand) < 5:
                t.notes.append(f"{BY_HAND} {text}")
            else:
                t.notes = [n for n in t.notes if n != MANY_BY_HAND] + [MANY_BY_HAND]


def undo(talk, env, step_id):
    """take a step of this talk back; the AI is told at the top of the next message"""
    with talk.lock:
        if talk.working or talk.busy:
            raise Refused(WAIT_UNDO)
        step = talk.steps.get(step_id) if isinstance(step_id, str) else None
        if step is None:
            raise Refused(NO_STEP)
        talk.busy = True
    try:
        from plan import cards
        line = talk.desk.undo(talk, env, step) if talk.desk else cards.back(env, step) if step.get("action") == "settings" else _steps.undo(env, step, talk)
        if talk.exam is None and not talk.desk and step.get("action") != "settings":      # the exam's own start was taken back
            from plan import docask
            docask.clear(talk)
        with talk.lock:
            text = talk.names.back(line["text"])
            talk.add("did", text, undo=False)
            talk.notes.append(f"The person took a step back on the page. {_steps.unstamped(text)}")
            talk.used = _now()
        if step.get("action") in CHANGES and not talk.desk:
            _checks(talk, env, {})
        return line
    finally:
        with talk.lock:
            talk.busy = False


def paste(talk, env, text=None, filename=None, data=None, call=None):
    """a rough document or the agreed list of papers, pasted (text) or given as a file (filename, data): its job starts on its
    own thread and paste returns at once (plan/listjob.py). Refused with a sentence when it cannot start"""
    from plan import listjob
    _need_names(env.pub())
    listjob.paste(talk, env, text=text, filename=filename, data=data, call=call)


def answer_ask(talk, env, ask, answer):
    """the button pressed under a question of a document: "yes" the first one, "no" the second"""
    from plan import docask
    docask.answer(talk, env, ask, answer)


def confirm_list(talk, env, list_id, yes):
    """the person's Yes, all (yes) or Not now to the list that waits, from a page of before the other questions"""
    answer_ask(talk, env, list_id, "yes" if yes else "no")


def _shot(talk, after) -> tuple:
    """(under the talk's lock) the talk's own part of a view, read in one go: (the lines after n, whether an answer runs,
    its progress, the highest n, whether a list is being read, what must be answered before another, whether the talk is long)"""
    lines = [copy.deepcopy(l) if l["table"] or l.get("left") else dict(l, quick=list(l["quick"]), buttons=list(l["buttons"]))
             for l in talk.lines if l["n"] > after]
    for l in lines:
        st = talk.steps.get(l["step"]) if l["step"] else None
        if st is not None:
            l["undo"] = True if st.get("can_undo") and not st.get("undone") else False if st.get("undone") else None   # None: no Take it back, and never "Taken back"
    return (lines, talk.working, talk.progress if talk.working else "", talk._n, talk.reading, talk.blocked(),
            sum(l["kind"] == "me" for l in talk.lines) >= LIMITS["messages"])


def view(talk, env, after=0) -> dict:
    """what the page draws: the lines after n, whether an answer runs and its progress, the exam, the checklist, what is
    missing, what may be done now and the highest n.

    The order matters. The talk's own part is read first and the exam only after it, so a view that says no answer runs
    holds all that the answer left: the exam it started, the papers it put in. The page asks no more after such a view,
    so nothing in it may be older than its "not working" (an answer's thread ends by taking working off, last of all)"""
    after = after if isinstance(after, int) and not isinstance(after, bool) else 0
    with talk.lock:
        shot = _shot(talk, after)
    if talk.desk:
        lines, working, progress, last, reading, waiting, long = shot
        why = READING if working and reading else WORKING if working else words_of(talk, LONG) if long else ""
        return dict(lines=lines, working=working, progress=progress, can=dict(say=not why, list=not why, stop=working, why=why), last=last, **talk.desk.view(env))
    ex = talk.exam                                      # after the shot, never before it; read once
    s = _exam_of(env, ex) if ex else None
    if ex and s is None:                                # a talk's exam that is gone stays gone: no answer starts another
        with talk.lock:
            if not talk.gone_said:
                talk.gone_said = True
                talk.add("sys", GONE)
                shot = _shot(talk, after)               # again, with the line just added
    lines, working, progress, last, reading, waiting, long = shot
    pub, cal, xset = env.pub(), env.cal(), env.settings()
    exam, checklist = None, []
    try:
        today = env.today()
        if s is not None:
            exam = dict(id=s.get("id"), name=s.get("name"), status=_approval.label(s, today), link=f"/exams/{s.get('id')}")
        key = (s.get("id"), _schedules.rev_of(s)) if s is not None else None
        key = (key, _stamp(pub), (xset or {}).get("saved_at"), (xset or {}).get("rev"), str(today))
        with talk.lock:
            kept = talk.checked
        if kept is not None and kept[0] == key:         # the full check is run again only when what it reads changed
            checklist = copy.deepcopy(kept[1])
        else:
            checklist = _facts.checklist(s, pub, cal, xset, _facts.last_values(s, env.all_saved()))
            with talk.lock:
                talk.checked = (key, copy.deepcopy(checklist))
    except _facts.ODD:
        checklist = []
    why = READING if working and reading else WORKING if working else LONG if long else ""
    can = dict(say=not why, list=not why and not waiting, stop=working, why=why or waiting)
    return dict(lines=lines, working=working, progress=progress, exam=exam, checklist=checklist,
                missing=_facts.missing(pub, cal, xset), can=can, last=last)
