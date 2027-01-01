"""The routes of the exam planner's calendar, /api/plan/exams...: on plan/web.py's blueprint, for whoever may change exams, with or
without an AI on the server. Every change is a step of plan/steps.py by hand, kept for Undo and told to the person's talks."""
from flask import jsonify

from exams import make as _make
from plan import board as _board
from plan import draftjob as _job
from plan import facts as _facts
from plan import making as _making
from plan import steps as _steps
from plan import talk as _talk
from plan import undo as _undo
from plan import web as _web
from plan.steps import Refused
from plan.web import bp, guarded


def _env():
    return _web._env(hand=True)


def _owner(create=False):
    """the owner of this session's changes. The shared code's session is given its own id at its first change, never by looking"""
    return _web._owner(create)


def _exam(env, id):
    s = env.load(id)
    if not isinstance(s, dict) or s.get("kind") not in ("exam", "test"):
        raise Refused(_steps.GONE)
    return s


def _reply(owner, env, id, **more):
    """the calendar (plan/board.py), with what Undo would take back, the draft's job, and the lines of Still to do"""
    top, s, pub, cal, xset = _undo.top(owner, id), _exam(env, id), env.pub(), env.cal(), env.settings()
    shown = _board.view(s, pub, cal, xset, env.today())
    try:
        todo = _facts.checklist(s, pub, cal, xset, _facts.last_values(s, env.all_saved()))
    except _facts.ODD:
        todo = []
    made = dict(state=_make.state(s, xset, pub["model"]), made_at=(s.get("made") or {}).get("made_at"))
    return jsonify(dict(dict(shown, undo=top["text"] if top else None, draft=_job.state(owner, id), todo=todo, made=made), **more))


@bp.post("/api/plan/exams")
@guarded
def exam_new():
    """{kind, name, levels, classes, start, end} -> {exam: id}"""
    return jsonify(exam=_steps.run(_env(), _steps.Hand(None), "start", _web._body())["exam"])


@bp.get("/api/plan/exams/<id>/board")
@guarded
def exam_board(id):
    return _reply(_owner(), _env(), id)


@bp.get("/api/plan/exams/<id>/spots/<paper>")
@guarded
def exam_spots(id, paper):
    env = _env()
    return jsonify(spots=_board.spots(_exam(env, id), env.pub(), env.cal(), env.settings(), paper))


def _hand(action):
    """the route of one change by hand: the action's args -> the calendar after it"""
    def change(id):
        env = _env()
        step = _steps.run(env, _steps.Hand(id), action, _web._body())
        owner = _owner(create=True)
        _undo.push(owner, step)
        _talk.tell(owner, id, step["text"])
        return _reply(owner, env, id)
    change.__name__ = "exam_" + action
    bp.post(f"/api/plan/exams/<id>/{action}")(guarded(change))


for _action in ("move", "agree", "together", "wishes", "starts", "fill"):
    _hand(_action)


@bp.post("/api/plan/exams/<id>/undo")
@guarded
def exam_undo(id):
    owner, env = _owner(), _env()
    no = _steps.editable(_exam(env, id), env.today())
    if no:
        raise Refused(no)
    line = _undo.back(owner, env, id)
    _talk.tell(owner, id, line["text"])
    return _reply(owner, env, id, said=line["text"])


@bp.post("/api/plan/exams/<id>/draft")
@guarded
def exam_draft(id):
    """{another} -> the job's state"""
    another = _web._body().get("another")
    if not isinstance(another, bool):
        raise _web._Wrong()
    owner, env = _owner(create=True), _env()
    _job.start(owner, env, id, another)
    return jsonify(_job.state(owner, id))


@bp.get("/api/plan/exams/<id>/draft")
@guarded
def exam_draft_state(id):
    return jsonify(_job.state(_owner(), id))


@bp.post("/api/plan/exams/<id>/draft/stop")
@guarded
def exam_draft_stop(id):
    _job.stop(_owner(), id)
    return jsonify(_job.state(_owner(), id))


@bp.post("/api/plan/exams/<id>/make")
@guarded
def exam_make(id):
    """seats and duties for the exam as it is now -> the calendar, with what came out"""
    owner, env = _owner(), _env()
    came = _making.make(env, id)
    _talk.tell(owner, id, _making.WORDS)
    return _reply(owner, env, id, made=_making.shown(env, _exam(env, id), came))


@bp.get("/api/plan/exams/<id>/made")
@guarded
def exam_made(id):
    """what came out of the last Make, and what stands in the way of the next: worked out only when asked"""
    env = _env()
    return jsonify(_making.shown(env, _exam(env, id)))
