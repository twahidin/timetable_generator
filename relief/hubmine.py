"""What the school's hub shows one person of relief on its home page: what they cover, what they have to plan as one of the two heads of a
department, and how much waits for the relief team. Read for the hub's own server (app.hub_relief_mine): no one is signed in here, so nothing
of relief/web.py that reads the session is used, and a name is all there is.

Where the app's own pages pass over a record they cannot read, this raises Unread: the hub would show a number too small, or "no relief", as the
truth. Exams and events that cannot be read stop no lesson, as on those pages (fill._links).

Never told: why somebody is away, remarks, the work set, what a request to change says, a pick, a relief that has not reached its teacher
(cover.reached), and any name but the absent teacher's of a relief the person covers."""
import datetime

from relief import absences as _absences, cover as _cover, fill as _fill, heads as _heads, hours as _hours, lessons as _lessons, report as _report, settings as _settings, web as _web, words as _words

AHEAD = 14          # days: what Planned Relief Assignments opens with
NOTHING = dict(covering=[], to_plan=None, today=None)


class Unread(Exception):
    """a record could not be read, so nothing is said"""


def _lessons_of(records, links):
    """(record, lesson) of every lesson that needs relief and is happening"""
    for r in records:
        if r.get("cancelled"): continue
        for x in r["lessons"]:
            if x.get("needed") and not _cover.stopped(links, x): yield r, x


def _covering(pub, settings, pairs, name, today, now):
    """what name covers, once it has reached them: all of today's, and later ones until they are acknowledged"""
    rows = []
    for r, x in pairs:
        if x["date"] < today: continue
        for c in _cover.covers(x):
            s = _cover.state(r, x, c)
            if c.get("relief") != name or s not in _cover.APPROVED or (x["date"] > today and s != "approved"): continue
            if not _cover.reached(r, x, c, now, settings, pub): continue
            start, end = _words.times(pub, x, c)
            rows.append((x["date"], int(c["p"]), r["teacher"], dict(date=x["date"], start=start, end=end, lesson=_words.class_group(x), room=_cover.room(x, c) or "", relief_for=r["teacher"], to_acknowledge=s == "approved")))
    return [v[-1] for v in sorted(rows, key=lambda v: v[:3])]


def _to_plan(pub, settings, pairs, name, today, links):
    """the lessons to come that name may assign as one of the two heads, and that nobody is approved for yet; None for anybody else"""
    who = _heads.Who(pub, settings, name, team=False)
    if not who.departments: return None
    last = (datetime.date.fromisoformat(today) + datetime.timedelta(days=AHEAD)).isoformat()
    dates = [x["date"] for r, x in pairs if today < x["date"] <= last and _heads.unsettled(r, x, links) and who.may_assign(r, x)
             and _lessons.still_there(pub, settings["calendar"], r["teacher"], x)]
    return dict(lessons=len(dates), nearest=min(dates, default=None))


def _waits(r, x, c):
    """"waiting" | "open" | "unsent" while cover c is for the relief team to deal with, else None"""
    s = _cover.state(r, x, c)
    if s == "approved": return "unsent" if _cover.sent_out(c) is None else None
    return dict(waiting="waiting", change="waiting", open="open").get(s)


def _today(pub, settings, pairs, today, now):
    """the counts of the date Today's Relief Assignments opens on, and, once that is a later day, how many of today's lessons still to
    come are left (web._today_left, without its passing over)"""
    hours, opens = _web._day_hours(pub, settings, now)
    date, at = opens.isoformat(), _fill._when(now)
    got = dict(date=date, waiting=0, open=0, unsent=0, left_today=0)
    for r, x in pairs:
        for c in _cover.covers(x):
            what = _waits(r, x, c)
            if what and x["date"] == date: got[what] += 1
            elif what in ("open", "waiting", "unsent") and hours["past_cut_off"] and x["date"] == today < date and _cover.state(r, x, c) != "change":
                got["left_today"] += _hours.starts(pub, x, c) > at
    return got


def mine(pub, name, rights) -> dict:
    """covering, to_plan and today (None for who has no such part) of name, who may do rights (accounts.rights). Raises Unread"""
    settings, now, today = _settings.load(pub), _absences._now(), _lessons.today().isoformat()
    try:
        records, unread = _report._records()
        if unread: raise Unread(f"{len(unread)} absence records")
        links = _fill._links(pub, settings["calendar"])
        pairs = list(_lessons_of(records, links))
        return dict(covering=_covering(pub, settings, pairs, name, today, now), to_plan=_to_plan(pub, settings, pairs, name, today, links),
                    today=_today(pub, settings, pairs, today, now) if "relief.team" in rights else None)
    except Unread: raise
    except Exception as e: raise Unread(type(e).__name__) from e
