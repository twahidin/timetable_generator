"""Seats and duties made from the planner: what stands in the way first, the Make itself (exams/make.py, as on the exam page), and what
came out. Only a person's press comes here: the bar's button (plan/boardweb.py) or the chat's card (plan/cards.py)."""
from exams import make as _make
from exams import outcome as _outcome
from plan import facts as _facts
from plan import steps as _steps
from plan.steps import Refused

NO_ROOMS = "Choose the exam rooms and their seats first."
NO_TIMES = "Give at least one paper a date and a time first."
WORDS = "seats and duties made"


def _link(sched, tab) -> str:
    return f"/exams/{sched['id']}#{tab}"


def missing(env, sched) -> list:
    """what must be there before a Make: [dict(text, link)], the first thing to do first; [] when it may be made. kind "times": a
    point of the whole check, which may be there only because of someone's extra time (never for the AI)"""
    pub, cal, xset = env.pub(), env.cal(), env.settings()
    no = _steps.editable(sched, env.today())
    if no:
        return [dict(text=no, link=_link(sched, "approval"))]
    first = next((m for m in _facts.missing(pub, cal, xset) if m["stops"]), None)
    if first:
        return [dict(text=first["text"], link=first["link"])]
    kind, text = _make.ready(pub, cal, sched, xset)
    if kind == "students":
        return [dict(text=text, link="/")]
    out = []
    if not any(p.get("date") and p.get("start") for p in sched.get("papers") or []):
        out.append(dict(text=NO_TIMES, link=_link(sched, "papers")))
    elif kind == "times":
        out.append(dict(text=text, link=_link(sched, "papers"), kind="times"))
    if not xset.get("rooms"):
        out.append(dict(text=NO_ROOMS, link=_facts.SETTINGS))
    if kind == "names":
        out.append(dict(text=text, link=_link(sched, "venues")))
    return out


def make(env, exam) -> dict:
    """make the seats and duties of an exam as it is now, saved by the person -> what came out (exams/outcome.py). Refused
    with the first thing that is missing; the person's right and the exam's state are checked under the lock (Env.change)"""
    def fn(work):
        stops = missing(env, work)
        if stops:
            raise Refused(stops[0]["text"])
        _make.make(env.pub(), env.cal(), work, env.settings())
    _, after = env.change(exam, fn, WORDS, what="make")
    return _outcome.of(env.pub(), env.cal(), after, env.settings())


def shown(env, sched, came=None) -> dict:
    """what the planner's page shows of it: dict(state, made_at, lines, missing, links). came: what came out, when just made"""
    o = came or _outcome.of(env.pub(), env.cal(), sched, env.settings())
    return dict(state=o["state"], made_at=o["made_at"], lines=_outcome.lines(o), missing=missing(env, sched),
                links=dict(plans=_link(sched, "schedule"), approval=_link(sched, "approval")))
