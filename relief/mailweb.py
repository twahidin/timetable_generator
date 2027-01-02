"""The routes of the emails (relief/mail.py has the rules), for a card on Relief settings. Registered from app.py after init(me=..., note=...),
as relief/clearweb.py is. Whoever saves Relief settings may (relief.save), signed in by their own name: the History says who switched what, and the
test goes to whoever presses it, or to the one address typed in that they press it for. The staff's addresses are never here: the hub has them, and
answers for whom it has one. Those typed in are seen only by whoever may change them."""
import datetime, logging

from flask import Blueprint, jsonify, request

import store
import student_names as _hub
from accounts import people as _accounts
from relief import fill as _fill
from relief import mail as _mail
from relief import mailrelief as _mailrelief
from relief import tgweb as _tgweb
from relief import web as _web

bp = Blueprint("relief_mailweb", __name__)
BY_NAME = "Sign in with your own name to change the emails."
_log = logging.getLogger(__name__)
_me = _note = None


def init(me, note):
    global _me, _note
    _me, _note = me, note


def _now(**more):
    s, staff = _mail.load(), [dict(name=p["name"], role=", ".join(x for x in (_accounts.LABELS.get(p["group"], ""), dict(_accounts.CATEGORIES).get(p.get("category"))) if x)) for p in _mail._staff(store.published())]
    here = {p["name"] for p in staff}
    return jsonify(**{k: s[k] for k in ("on", "at", "ros", "reliefs", "to", "mails", "saved_by", "saved_at", "result")}, ro_failed=[x for x in s["ro_failed"] if x.get("day", "") >= (_fill._when(None).date() - datetime.timedelta(days=7)).isoformat()], set_up=_hub._set_up(), domains=list(_mail.DOMAINS), staff=sorted(staff, key=lambda p: p["name"]), gone=[n for n in s["to"] if n not in here], **more)


@bp.get("/api/relief/email")
@_web.need("relief.save")
def email_get(): return _now() if _me() else ({"error": BY_NAME}, 403)


@bp.put("/api/relief/email")
@_web.need("relief.save")
def email_put():
    p = _me()
    if not p: return {"error": BY_NAME}, 403
    was = _mail.load()
    try: s = _mail.save(request.get_json(force=True, silent=True), p["name"], _tgweb._base())
    except ValueError as e: return {"error": str(e)}, 400
    did = [f"{what} switched {'on' if s[k] else 'off'}" for k, what in (("on", "The daily absence email"), ("ros", "Emails to reporting officers"), ("reliefs", "Emails to relief teachers")) if s[k] != was[k]]
    if s["at"] != was["at"]: did.append(f"The daily absence email goes at {s['at']}")
    whom = lambda v: [*v["to"], *(f"{m['name']} ({m['address']})" for m in v["mails"])]
    for what, a, b in (("Added to", whom(s), whom(was)), ("Taken off", whom(was), whom(s))):
        names = [n for n in a if n not in b]
        if names: did.append(f"{what} the daily absence email: {', '.join(names)}")
    if did: _note("emails", ". ".join(did))
    return _now()


@bp.get("/api/relief/email/who")
@_web.need("relief.save")
def email_who():
    """who gets none, by name: those of the readers, and of the reporting officers and teachers who are not on Telegram, the hub has no address for"""
    if not _me(): return {"error": BY_NAME}, 403
    pub = store.published()
    try: can = set(_mail.ask_who(pub, more=_mailrelief.people(pub).values()))
    except _hub.Problem as e: return {"error": str(e)}, 502
    return jsonify(readers=sorted(n for n, i in _mail.readers(pub).items() if i not in can), officers=sorted(_mail.officers_without(pub, can)), teachers=_mailrelief.teachers_without(pub, can))


@bp.post("/api/relief/email/test")
@_web.need("relief.save")
def email_test():
    p = _me()
    if not p: return {"error": BY_NAME}, 403
    body = request.get_json(force=True, silent=True)
    if isinstance(body, dict) and "address" in body:
        try: said = _mail.test_typed(body["address"], _tgweb._base() or "")
        except ValueError as e: return {"error": str(e)}, 400
        _note("emails", f"A test of the daily absence email sent to {_mail.address(body['address'])}")
        return jsonify(said=said)
    try: return jsonify(said=_mail.test(store.published(), p["name"], _tgweb._base() or ""))
    except ValueError as e: return {"error": str(e)}, 400


@bp.post("/api/relief/email/today")
@_web.need("relief.save")
def email_today():
    """today's report as text, to copy and send by hand: the same words as the day's email. The History says who took it"""
    if not _me(): return {"error": BY_NAME}, 403
    try: got = _mail.today(store.published(), _tgweb._base() or "")
    except ValueError as e: return {"error": str(e)}, 400
    except Exception as e:
        _log.error("the day's report could not be made (%s)", type(e).__name__)
        return {"error": _mail.NOT_MADE}, 500
    _note("emails", "Today's absence report copied")
    return jsonify(got)
