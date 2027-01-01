"""Submitting an absence with no relief on Telegram: the conversation /absent begins (relief/bot.py), for those whose own form Submit
absence is (away.own_form: EAS staff, and leaders and heads who teach nothing). Only its questions and what Send does are here; the
talk, its buttons, its lines and how a question is asked are relief/asking.py's (form "away" in the talk's data), with every rule said
there. A day is any weekday, in the holidays too; part of a day is from one half hour to another. Nobody's lessons and no work are
asked about. Send saves by away.new, as the page's form does, with the same refusals, history entry and messages
(awayweb.created). A leave longer than the days offered is sent in the app.

A reason typed is in the talk and the absence alone: never said back, logged, in the history or in a message."""
import datetime, functools

import store
from relief import absences as _absences
from relief import asking, awaytell, awayweb, bot, links, outbox, words
from relief import away as _away
from relief import heads as _heads
from relief import lessons as _lessons
from relief import settings as _settings
from relief import web as _web

FORM = "away"
WHICH_DAYS = "Which days? Tick them, then press Done. For a longer leave, submit it in the app."
WHOLE_OR_PART, WHOLE, PART = "Whole day, or part of the day?", "Whole day", "Part of the day"
FROM, TO = "From what time?", "Until what time?"
HOURS = [f"{h:02d}:{m:02d}" for h in range(7, 18) for m in (0, 30)] + ["18:00"]
SENT = "✅ Sent: away on {when}. {officer}"
TOLD = "{name} will be told."
NOT_SENT = "Your absence was not sent. Send /absent to start again."


class Now(asking._Now):
    """as asking's, with nothing refused while no timetable is published"""
    @functools.cached_property
    def pub(self): return store.published()

    @functools.cached_property
    def days(self):
        """the next weekdays (ISO), today's too"""
        today = _lessons.today()
        return [d.isoformat() for d in (today + datetime.timedelta(days=i) for i in range(asking.DAYS * 2)) if d.weekday() < 5][:asking.DAYS]


def may(name) -> bool:
    """/absent is this person's own way of saying they are away"""
    return _away.own_form(links._there(name), store.published())


# ---- the questions
def day(w, **more): return asking._day(w, **more, form=FORM, until=None)


def _chosen(w, dates): return asking._at("span", WHOLE_OR_PART, [[(WHOLE, "whole"), (PART, "part")]], dates=dates)


def _times(step, ask, hours, **more): return asking._at(step, ask, asking._by(4, [(h, h) for h in hours]), **more)


def _on_day(w, d, v):
    got = asking._on_day(w, d, v) if v in ("several", "another") else _chosen(w, [v])
    return dict(got, ask=WHICH_DAYS) if v == "several" else got


def _on_done(w, d, v):
    if not d["ticks"]: raise ValueError(asking.TICK_ONE)
    return _chosen(w, d["ticks"])


def _on_span(w, d, v): return _times("start", FROM, HOURS[:-1]) if v == "part" else asking._reason(start=None, until=None)


def _on_start(w, d, v): return _times("end", TO, [h for h in HOURS if h > v], start=v)


def _on_reason(w, d, v): return asking._at("why", asking.SAY_WHY, reason=v) if v == asking.OTHER else officer(w, d, reason=v)


def officer(w, d, **more):
    """the officer set in the account; else the one of their last absence, to be agreed to, or who it is"""
    if w.officer: return show(dict(d, **more, officer=w.officer), officer=w.officer, **more)
    last = next((r.get("reporting_officer") for r in _away.all_records() if r["teacher"] == w.me and r.get("reporting_officer") in w.names), None)
    if last: return asking._at("officer", asking.RIGHT.format(name=last), [[(asking.YES, last), (asking.SOMEONE_ELSE, "")]], **more)
    return asking._at("who", asking.WHO, **more)


def _on_officer(w, d, v):
    if not v: return asking._at("who", asking.WHO)
    _web._on_staff(w.pub, v)
    return show(dict(d, officer=v), officer=v)


def _when(d): return awaytell._when(dict(dates=d["dates"], start=d["start"], end=d["until"]))


def show(d, **more):
    """what Send would send"""
    text = f"Away on {_when(d)}\nReason: {d['reason']}\nReporting officer: {d['officer']}"
    return asking._at("list", text[:outbox.LIMIT], [[(asking.SEND, "send"), (asking.START_AGAIN, "again")]], **more)


PRESSED = dict(day=_on_day, days=_on_done, another=lambda w, d, v: _chosen(w, [v]), span=_on_span, start=_on_start, end=lambda w, d, v: asking._reason(until=v),
               reason=_on_reason, officer=_on_officer, who=_on_officer, list=lambda w, d, v: day(w))


# ---- Send
def send(chat, talk):
    d, me, pub = talk["d"], talk["d"]["name"], store.published()
    if not bot._end(chat, talk): raise ValueError(bot.OLD_BUTTON)                        # over before anything is done in it: sent once
    try:
        who = _heads.Who(pub, _settings.load(pub), me, "relief.team" in links.rights_named(me))
        r = _away.new(dict(dates=d["dates"], start=d["start"], end=d["until"], reason=d["reason"], reason_text=d["why"], reporting_officer=d["officer"]), pub, who, bot._exams(pub) if pub else None)
    except ValueError as e:
        if type(e) is ValueError: asking._back(chat, talk)
        raise
    return bot._Out(line=asking.SEND, after=lambda: awayweb.created(r, (me, links.VIA)), then=lambda: _sent(chat, r, pub))


def _sent(chat, r, pub):
    no = asking._tried(lambda: _web._not_told(r, pub), None)
    bot.reply(chat, SENT.format(when=awaytell._when(r), officer=no or TOLD.format(name=r["reporting_officer"])), buttons=asking._app())
