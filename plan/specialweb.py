"""The JSON routes of the chat beside the special timetable planner (/api/specials/<id>/talks...), registered from app.py after init(). Nothing here
imports app. Like plan/web.py: no rule of the chat is here, a fault is logged as its type and frames only, and nothing typed is logged or kept.

Whoever may change the special timetable may talk, a person signed in by name: the Env's may() is asked first on every route, so nobody else learns
whether one is there. Answers: 404 without an AI on the server, and for who may not; a refusal 400 {"error": sentence}; a talk that is unknown,
closed, someone else's, or about something else 410."""
import logging
import traceback
from functools import wraps

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.formparser import parse_form_data

from plan import ai as _ai
from plan import docread as _docread
from plan import listread as _listread
from plan import specialdesk as _desk
from plan import specialdoc as _doc
from plan import talk as _talk
from plan import web as _web
from plan.steps import Refused

bp = Blueprint("plan_special_web", __name__)
log = logging.getLogger("plan")
CALL = None                     # an answer's AI call, given to the talk: None in production; tests put a stand-in
GUARD = ("committee", "timetable")
_need = _env = _owner = None


def init(need, env, owner):
    """need(*rights): app.py's route guard; env(id) -> the SpecialEnv of this request; owner(create) -> the owner of this session's talks"""
    global _need, _env, _owner
    _need, _env, _owner = need, env, owner
    need(*GUARD)


class _NotHere(Exception):
    """no AI on the server, or not for this person"""


def api(f):
    """a route of the chat: signed in, an AI on the server, and someone who may change this special timetable. f(env, id, ...)"""
    made = []

    @wraps(f)
    def asked(id, **k):
        if not _ai.enabled():
            raise _NotHere(_web.OFF)
        env = _env(id)
        try:
            env.may()
        except Refused as e:
            raise _NotHere(str(e)) from None
        return f(env, id, **k)

    @wraps(f)
    def inner(**k):
        if not made:
            made.append(_need(*GUARD)(asked))
        return made[0](**k)
    inner._need = GUARD
    return inner


@bp.errorhandler(_NotHere)
def _not_here(e): return {"error": str(e)}, 404


@bp.errorhandler(Refused)
def _refused(e): return {"error": str(e)}, 400


@bp.errorhandler(_web._Lost)
def _lost(e): return {"error": _desk.LOST}, 410


@bp.errorhandler(_web._Wrong)
def _wrong(e): return {"error": _web.WRONG}, 400


@bp.errorhandler(Exception)
def _fault(e):
    if isinstance(e, HTTPException):
        return e
    frames = "; ".join(f"{f.filename.rsplit('/', 1)[-1]}:{f.lineno} {f.name}" for f in traceback.extract_tb(e.__traceback__))
    log.error("plan.specialweb fault %s at %s", type(e).__name__, frames)
    return {"error": _web.FAULT}, 500


def _mine(id, tid):
    owner = _owner(False)
    t = _talk.get(tid, owner, about=id) if owner else None
    if t is None:
        raise _web._Lost()
    return t


def _view(t, env, after=0):
    return jsonify(_talk.view(t, env, after))


@bp.post("/api/specials/<id>/talks")
@api
def talks(env, id):
    """a new talk on this special timetable: {id, view}"""
    t = _talk.open(_owner(True), env, desk=_desk.Desk(id))
    return jsonify(id=t.id, view=_talk.view(t, env, 0))


@bp.get("/api/specials/<id>/talks/<tid>")
@api
def talk(env, id, tid): return _view(_mine(id, tid), env, _web._after())


@bp.post("/api/specials/<id>/talks/<tid>/say")
@api
def say(env, id, tid):
    """{text, pick?, after?}: the answer starts and the view after `after` comes back at once"""
    t, d = _mine(id, tid), _web._body()
    pick = _web._str(d, "pick", none_ok=True)
    _talk.say(t, env, _web._str(d, "text", none_ok=pick is not None), pick=pick, call=CALL)
    return _view(t, env, _web._after(d))


@bp.post("/api/specials/<id>/talks/<tid>/document")
@api
def document(env, id, tid):
    """{text, after?} or a multipart `file`: a programme. A file is parsed in memory only, never put on the server's disk"""
    t = _mine(id, tid)
    if request.content_length is None or request.content_length > _web.MOST_BODY:
        return {"error": _listread.BAD_FILE}, 400
    if request.mimetype == "multipart/form-data":
        _, _form, files = parse_form_data(request.environ, stream_factory=_web._in_memory, max_content_length=_web.MOST_BODY)
        f = files.get("file")
        if f is None:
            raise _web._Wrong()
        data = f.read(_listread.MOST_BYTES + 1)
        if len(data) > _listread.MOST_BYTES:
            return {"error": _docread.BIG if (f.filename or "").lower().endswith(".pdf") else _listread.BAD_FILE}, 400
        _doc.give(t, env, filename=f.filename or "", data=data, call=CALL)
        return _view(t, env, _web._after())
    d = _web._body()
    _doc.give(t, env, text=_web._str(d, "text"), call=CALL)
    return _view(t, env, _web._after(d))


@bp.post("/api/specials/<id>/talks/<tid>/undo")
@api
def undo(env, id, tid):
    """{step, after?}: that change of the talk is taken back"""
    t, d = _mine(id, tid), _web._body()
    _talk.undo(t, env, _web._str(d, "step"))
    return _view(t, env, _web._after(d))


@bp.post("/api/specials/<id>/talks/<tid>/stop")
@api
def stop(env, id, tid):
    t = _mine(id, tid)
    _talk.stop(t)
    return _view(t, env, _web._after())


@bp.delete("/api/specials/<id>/talks/<tid>")
@api
def close(env, id, tid):
    _talk.close(_mine(id, tid))
    return jsonify(ok=True)
