"""The routes of clearing test requests (relief.cleared has the rules), for a card on Relief settings. Registered from app.py after
init(me=..., need=..., note=...), as relief/web.py is. Whoever saves Relief settings may (relief.save: the timetable committee and the
relief team), signed in by their own name, so that the History says who. Every answer is the list as it is now. POST takes the rows
as they were shown and the word CLEAR; each clearing and each putting back is one History line, never with a reason."""
from flask import Blueprint, jsonify, request

import store
from relief import cleared as _cleared
from relief import web as _web

bp = Blueprint("relief_clearweb", __name__)
BY_NAME = "Sign in with your own name to clear requests."
WORD = "CLEAR"
TYPE_IT = "Type CLEAR to clear them."
TICK = "Tick the requests to clear."
_me = _note = None


def init(me, note):
    global _me, _note
    _me, _note = me, note


def _body():
    d = request.get_json(force=True, silent=True)
    return d if isinstance(d, dict) else {}


def _now(**more):
    _cleared.expire()
    return jsonify(rows=_cleared.rows(), held=_cleared.held(), days=_cleared.DAYS, **more)


def _in_step():
    """a duty's own relief takes the lessons of a cleared absence, and gives them up again"""
    pub = store.published()
    if pub: _web._sync_exams(pub)


@bp.get("/api/relief/clear")
@_web.need("relief.save")
def clear_list():
    return _now() if _me() else ({"error": BY_NAME}, 403)


@bp.post("/api/relief/clear")
@_web.need("relief.save")
def clear():
    p, b = _me(), _body()
    if not p: return {"error": BY_NAME}, 403
    if b.get("word") != WORD: return {"error": TYPE_IT}, 400
    rows = b.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(v, dict) and isinstance(v.get("id"), str) and isinstance(v.get("mark"), str) for v in rows): return {"error": TICK}, 400
    got = _cleared.clear(rows, p["name"])
    n = len(got["cleared"])
    if n:
        _note("requests cleared", f"{n} relief request{'' if n == 1 else 's'} cleared")
        _in_step()
    return _now(cleared=n, left=len(got["left"]))


@bp.post("/api/relief/clear/back")
@_web.need("relief.save")
def put_back():
    if not _me(): return {"error": BY_NAME}, 403
    try: r = _cleared.put_back(_body().get("id"))
    except ValueError as e: return {"error": str(e)}, 400
    _note("request put back", f"Relief request of {r['teacher']} put back", r["id"])
    _in_step()
    return _now()
