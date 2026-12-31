"""The last changes a person made to an exam in the planner, by hand, in the chat or by a draft, for its Undo button. Kept in
the server's memory only, by owner (as a talk's: never the person's name) and exam: they are there after a reload, and gone
after a restart, a sign-out or 12 hours. A step made in a talk is the talk's own object, so one taken back in either place is
taken back in both. No Flask here and nothing of app.py."""
import threading
import time

from plan import steps as _steps
from plan.steps import Refused

MOST, IDLE = 20, 12 * 3600
NOTHING = "There is nothing to undo."

_now = time.time                    # the tests put in their own
_lock = threading.RLock()           # held for a whole undo, so two presses at once take back two steps, never one twice
_kept = {}                          # (owner, exam) -> dict(used, steps [Step], oldest first)


def _sweep():
    for k in [k for k, v in _kept.items() if _now() - v["used"] >= IDLE]:
        del _kept[k]


def push(owner, step) -> None:
    """keep a step that can be taken back; the start of an exam is taken back in its talk only"""
    if not owner or not step.get("can_undo") or step.get("action") in ("start", "undo"):
        return
    with _lock:
        _sweep()
        got = _kept.setdefault((owner, step["exam"]), dict(used=0, steps=[]))
        got["used"] = _now()
        got["steps"] = [s for s in got["steps"] if not s.get("undone")][1 - MOST:] + [step]


def top(owner, exam):
    """the step Undo would take back now, or None"""
    with _lock:
        _sweep()
        return next((s for s in reversed((_kept.get((owner, exam)) or {}).get("steps") or []) if s.get("can_undo") and not s.get("undone")), None)


def back(owner, env, exam) -> dict:
    """take the last step back -> its line. What someone changed since stays theirs, and the step leaves the list whatever
    came of it, so the next press goes on to the one before; one refused for another reason (the exam is waiting) stays"""
    with _lock:
        step = top(owner, exam)
        if step is None:
            raise Refused(NOTHING)
        kept = _kept[(owner, exam)]
        try:
            line = _steps.undo(env, step)
        except _steps.Stays:
            kept["steps"] = [s for s in kept["steps"] if s is not step]
            raise
        kept["used"], kept["steps"] = _now(), [s for s in kept["steps"] if s is not step]
        return line


def drop_owner(owner) -> None:
    with _lock:
        for k in [k for k in _kept if k[0] == owner]:
            del _kept[k]
