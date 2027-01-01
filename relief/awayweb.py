"""The routes of the absences with no relief (relief/away.py has the rules). They use relief/web.py's guard, rights and history, so
app.py registers this with no init. The right absence.own is the Executive role's; whoever else has the relief page (relief) is here
as a reporting officer, the relief team, or somebody with nothing to cover then. Nothing published stops no EAS staff here: no lesson of theirs is asked for. Every answer is as
away.view gives it, so the reason goes only to who may read it."""
from flask import Blueprint, jsonify

import store
from relief import absences as _absences
from relief import away as _away
from relief import awaylessons as _awaylessons
from relief import settings as _settings
from relief import web as _web

bp = Blueprint("relief_awayweb", __name__)
OWN = _web.OWN


def _who():
    """-> (the published timetable or None, heads.Who, None), or (None, None, the refusing answer)"""
    p = _web._me()
    if p is None: return None, None, ({"error": _web.SIGN_IN}, 401)
    pub = store.published()
    return pub, _web._rights(pub, p["name"]), None


def facts(pub, p) -> dict:
    """for /api/relief/me: eas, away_self (Submit absence is this person's own form: away.own_form), away_for (those whose form it is and whom they may submit for), away_ro (the officer of each, or None), ask_for (the
    others they are the reporting officer of, for whom Ask for relief is their form: without Relief Planning), can_staff (My staff)"""
    w, eas = _web._rights(pub, p["name"]), _away.eas(pub)
    mine = [n for n in _away.with_no_lessons(pub) if n != w.me and w.may_submit_for(n)]
    return dict(eas=_away.is_eas(p), away_self=_away.own_form(p, pub), away_for=mine, away_ro={n: w.officer(n) for n in mine},
                ask_for=[] if _web._has("relief.plan") or not pub else [n for n in w.reports if n not in eas],
                can_staff=bool(w.reports) or bool(_theirs(_away.all_records() + _absences.all_records(), w)))


def _theirs(records, w) -> list:
    """those of the records, of either kind, that are on w.me's My staff: of somebody whose reporting officer they are or were named as"""
    names = w.reports
    return [r for r in records if not r.get("exams") and r.get("teacher") != w.me and (r.get("reporting_officer") == w.me or r.get("teacher") in names)]


def _linked(pub): return _web._links_or_none(pub, _web._cal(pub)) if pub else None


def _shown(records, w, pub) -> list:
    """as away.view gives them, with needs: the days (ISO) that need relief after all, none asked for (awaylessons.came_up)"""
    out, all_, settings = [], None, None
    for r in records:
        v = _away.view(r, w)
        if pub and r.get("taught") and _away.live(r):
            if all_ is None: all_, settings = _absences.all_records(), _settings.load(pub)
            v["needs"] = _awaylessons.came_up(r, pub, settings, _linked(pub), all_, _absences._lessons.today().isoformat())
        out.append(v)
    return out


def _follows(r, what, words, by=None):
    _web._noted_away(what, r, words, by)
    _web._tell_soon()
    if r.get("taught"): _web._soon()              # they are nobody's waiting relief then, and an approved one of theirs opens again


def created(r, by):
    """what follows the save of an absence sent on Telegram (relief/absenting.py); by: (the person's name, "telegram")"""
    _follows(r, "absence", "sent", by)


def _done(r, w, pub, what, words):          # by w.me
    _follows(r, what, words)
    out = _shown([r], w, pub)[0]; said = _web._not_told(r, pub, by=w.me)
    if said: out["officer_not_told"] = said
    return jsonify(out)


def _try(do):
    try: return do(), None
    except PermissionError as e: return None, ({"error": str(e)}, 403)
    except ValueError as e: return None, (({"error": str(e), "stale": True}, 400) if str(e) in _away.STALE else _web._refusal(e))


@bp.get("/api/relief/away/mine")
@_web.need(*OWN)
def mine():
    pub, w, err = _who()
    if err: return err
    return jsonify(absences=_shown([r for r in _away.all_records() if r.get("teacher") == w.me], w, pub))


@bp.get("/api/relief/away/staff")
@_web.need(*OWN)
def staff():
    """My staff: the absences of both kinds of the people whose reporting officer this is"""
    pub, w, err = _who()
    if err: return err
    return jsonify(people=w.reports, away=_shown(_theirs(_away.all_records(), w), w, pub),
                   relief=_web._views(_theirs(_absences.all_records(), w), pub, w.me) if pub else [])


@bp.get("/api/relief/away")
@_web.need("relief")
def every():
    """for All Relief Requests, new as there (whats_in)"""
    pub, me, err = _web._gate(*_web.VIEW)
    if err: return err
    w, since = _web._rights(pub, me), _web._seen_at(me)
    def new(r): return since is None or any(t is not None and t >= since for t in (_web._time(r.get("at")), _web._time(r.get("changed_at"))))
    got = _away.all_records()
    return jsonify(absences=[dict(v, new=new(r)) for r, v in zip(got, _shown(got, w, pub))])


@bp.post("/api/relief/away")
@_web.need(*OWN)
def create():
    pub, w, err = _who()
    if err: return err
    r, err = _try(lambda: _away.new(_web._body(), pub, w, _linked(pub)))
    return err or _done(r, w, pub, "absence", "sent")


@bp.post("/api/relief/away/<id>/change")
@_web.need(*OWN)
def change(id):
    pub, w, err = _who()
    if err: return err
    r, err = _try(lambda: _away.change(id, _web._body(), w, pub, _linked(pub)))
    return err or _done(r, w, pub, "absence changed", "changed")


@bp.post("/api/relief/away/<id>/cancel")
@_web.need(*OWN)
def cancel(id):
    pub, w, err = _who()
    if err: return err
    r, err = _try(lambda: _away.cancel(id, _web._body().get("why"), w, _web._body().get("seen")))
    return err or _done(r, w, pub, "absence cancelled", "cancelled")
