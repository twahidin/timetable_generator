"""Draft the rest, as one job at a time for the whole server: the times are worked out on a copy with no lock held, then put in
as one step by the person who pressed it (plan/steps.py's draft), or not at all. No Flask here and nothing of app.py. A job is
kept in memory by its owner (as a talk's: never the person's name) and exam, for its last sentence."""
import logging
import threading
import time
import traceback

from exams import drafting as _drafting
from exams import schedules as _schedules
from plan import facts as _facts
from plan import steps as _steps
from plan import talk as _talk
from plan import undo as _undo
from plan.steps import Refused

DRAFT = _drafting.draft             # tests put a stand-in
BUSY = "Another draft is being worked out. Try again in a moment."
FAILED = "Drafting did not work, and nothing was changed. Place the papers by hand, or try again."
STOPPED = "Stopped. Nothing was changed."
SAME = "Nothing changed since the last draft. Try another gives a different one."
NO_OTHER = "There is no other draft that places as many papers."
NOT_IN_TIME = "Could not find another draft in time. This one stays."
NONE = "No paper could be given a time. Why is under No time yet."
STAYS = "The draft stays as it is: every time still fits."
IDLE = 12 * 3600

log = logging.getLogger("plan")
_lock = threading.Lock()
_jobs = {}                          # (owner, exam) -> _Job
_running = None                     # the one at work, also when its owner has gone


class _Job:
    def __init__(self):
        self.state, self.text, self.halt, self.gone, self.at = "working", "", _drafting.Halt(), False, time.time()


def busy() -> bool:
    with _lock:
        return _running is not None


def start(owner, env, exam, another) -> None:
    """begin; a Refused when the exam may not change, something is missing first, or a draft is being worked out already"""
    global _running
    env.may()
    sched = env.load(exam)
    if not isinstance(sched, dict) or sched.get("kind") not in _schedules.KINDS:
        raise Refused(_steps.GONE)
    no = _steps.editable(sched, env.today())
    if no:
        raise Refused(no)
    pub, cal, xset = env.pub(), env.cal(), env.settings()
    if not (pub or {}).get("model"):
        raise Refused(_facts.NO_PUB)
    no = _drafting.need(sched, pub)
    if no:
        raise Refused(no)
    job = _Job()
    with _lock:
        if _running is not None:
            raise Refused(BUSY)
        for k in [k for k, j in _jobs.items() if time.time() - j.at >= IDLE]:
            del _jobs[k]
        _running = _jobs[(owner, exam)] = job
    threading.Thread(target=_run, args=(job, owner, env, exam, sched, pub, cal, xset, another), daemon=True).start()


def _run(job, owner, env, exam, sched, pub, cal, xset, another):
    global _running
    state, text = "failed", FAILED
    try:
        state, text = _work(job, owner, env, exam, sched, pub, cal, xset, another)
    except Refused as e:
        text = str(e)
    except _drafting.Failed:
        log.error("plan.draftjob: a draft would have added to the check, and was thrown away")
    except Exception as e:                                      # its type and frames only: its text could hold a name
        log.error("plan.draftjob fault %s at %s", type(e).__name__,
                  "; ".join(f"{f.filename.rsplit('/', 1)[-1]}:{f.lineno} {f.name}" for f in traceback.extract_tb(e.__traceback__)))
    finally:
        with _lock:
            job.state, job.text, _running = state, text, None


def _work(job, owner, env, exam, sched, pub, cal, xset, another) -> tuple:
    unchanged = not another and sched.get("drafted") == _drafting.mark(sched, pub, cal, xset)
    got = DRAFT(sched, pub, cal, xset, another=another, halt=job.halt)
    if got["stopped"] or job.halt.stopped():
        return "failed", STOPPED
    if got["same"]:
        return "done", SAME if unchanged else NOT_IN_TIME if got["late"] else NO_OTHER if another else STAYS if got["placed"] else NONE
    if not got["times"] and not got["out"]:
        return "done", NONE
    after = _drafting.applied(sched, got)
    step = _steps.run(env, _steps.Hand(exam), "draft", dict(rev=_schedules.rev_of(sched), times=got["times"], out=got["out"], given=got["given"],
                                                            mark=_drafting.mark(after, pub, cal, xset)))
    if not job.gone:
        _undo.push(owner, step)
        _talk.tell(owner, exam, step["text"])
    return "done", _said(sched, after)


def _said(before, after) -> str:
    n = lambda k, one, many: f"{k} {one if k == 1 else many}"
    timed = lambda p: bool(p.get("date") and p.get("start"))
    pairs = list(zip(before["papers"], after["papers"]))
    new, left = sum(timed(a) and not timed(b) for b, a in pairs), sum(not timed(a) for _, a in pairs)
    moved = sum(timed(a) and timed(b) and (a["date"], a["start"]) != (b["date"], b["start"]) for b, a in pairs)
    said = ([f"Gave {n(new, 'paper', 'papers')} a time."] if new else []) + ([f"Moved {n(moved, 'paper', 'papers')}."] if moved else [])
    return " ".join(said + ([f"{left} {'has' if left == 1 else 'have'} none yet."] if left else []))


def state(owner, exam) -> dict:
    with _lock:
        job = _jobs.get((owner, exam))
        return dict(state=job.state, text=job.text) if job else dict(state="none", text="")


def stop(owner, exam) -> None:
    with _lock:
        job = _jobs.get((owner, exam))
    if job:
        job.halt.stop()


def drop_owner(owner) -> None:
    """the owner signed out: their draft at work ends with nothing put in"""
    with _lock:
        for k in [k for k in _jobs if k[0] == owner]:
            job = _jobs.pop(k)
            job.gone = True
            job.halt.stop()
