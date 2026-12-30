"""What the one or two heads of a department are told on Telegram of its relief (the lead's design of 30 December 2026, "Reminders").
relief/tell.py makes these with its own messages (due), and keeps, sends and checks them as those. Pure: no file is read here.

headnew:{id}:{stamp}:{name}, a request with lessons of a later day for them to deal with, once for each time something in it opened
(stamp: the last of those: the request sent, a lesson added by a change, needed again, or its approved relief taken off), by somebody
else, since the department's heads were last chosen (no flood at the start). From the earliest send-out time to 22:00; one with a
lesson the next school day until midnight.
headsoon:{n}:{today}:{name}, at head_at, n (head_first and head_second) school days before a day with something still to deal with,
until head_eve; never of what came after its moment, which is told as new.
headeve:{today}:{name}, at head_eve the school day before a day somebody of theirs is away, until 22:00: what is open, what was left
to the relief team, and who has been assigned, with all dealt with too.
headday:{id}:{name}, a request sent, or made longer, today with lessons today, once, from 06:00: for their information.

Of requests alone: the relief of an exam or event (a backup) is the relief team's. Never a reason or remarks."""
import collections, datetime, logging

from relief import cover as _cover
from relief import fill as _fill
from relief import heads as _heads
from relief import hours as _hours
from relief import words

KINDS = ("headnew", "headsoon", "headeve", "headday")
NIGHT, DAWN = datetime.time(22), datetime.time(6)      # the last moment of the evening ones and of a new request; the first of an MC for today
MOST = 20                                              # the lines of a list; then how many more
BACK = 120                                             # how many days a school day is looked for back, or ahead
APPROVED = ("approved", "acknowledged", "change")
ASSIGN = "Assign a relief teacher, or press NTL to leave it to the relief team."
OPEN = "Open in the app"
FIRST, SECOND, AT, EVE = 3, 1, "07:30", "18:00"        # settings.defaults has the same
Moments = collections.namedtuple("Moments", "days at eve")
_DAY = datetime.timedelta(days=1)
_log = logging.getLogger("relief.telegram")


# ---- the moments
def moments(settings) -> Moments:
    """((head_first, head_second), head_at, head_eve), each its default when it is not what it should be"""
    t = settings.get("times") if isinstance(settings.get("times"), dict) else {}
    n = lambda k, first: t[k] if type(t.get(k)) is int and 1 <= t[k] <= 10 else first
    return Moments((n("head_first", FIRST), n("head_second", SECOND)), _hours._time(t.get("head_at"), AT), _hours._time(t.get("head_eve"), EVE))


def day_before(settings, pub, date, n):
    """the n-th school day before date, or None when the calendar knows none"""
    for i in range(1, BACK + 1):
        if _hours.school(settings, pub, date - i * _DAY):
            n -= 1
            if n == 0: return date - i * _DAY
    return None


def _day_after(settings, pub, date, n):
    """the n-th school day after date, or None"""
    for i in range(1, BACK + 1):
        if _hours.school(settings, pub, date + i * _DAY):
            n -= 1
            if n == 0: return date + i * _DAY
    return None


def _new_may(now, settings, pub, ref):
    now = _fill._when(now)
    if now.time() < _hours.of(settings).send_from: return False
    return now.time() < NIGHT or _hours._day(ref.get("next")) == _day_after(settings, pub, now.date(), 1)


def _today(now, ref, a, b): return ref.get("today") == now.date().isoformat() and a <= now.time() and (b is None or now.time() < b)
def _soon_may(now, settings, pub, ref): m = moments(settings); return _today(_fill._when(now), ref, m.at, m.eve)
def _eve_may(now, settings, pub, ref): return _today(_fill._when(now), ref, moments(settings).eve, NIGHT)
def _day_may(now, settings, pub, ref): return _today(_fill._when(now), ref, DAWN, None)


GATES = dict(headnew=_new_may, headsoon=_soon_may, headeve=_eve_may, headday=_day_may)      # as tell.GATES, which takes them in


# ---- what a record says
def _arrived(r, x):
    """(when, by whom) lesson x came into the request: with it, or by the last change that added it"""
    got = [c for c in r.get("changes") or [] if x["key"] in (c.get("added") or [])]
    return (got[-1]["at"], got[-1].get("by")) if got else (r["at"], r.get("by"))


def _openings(r, x):
    """[(when, by whom)]: each time lesson x came to need somebody: it arrived, was needed again, or a relief approved was taken off"""
    out = [_arrived(r, x)] + ([(x["needed_at"]["at"], x["needed_at"].get("by"))] if x.get("needed_at") else [])
    for c in _cover.covers(x):
        theirs = None
        for h in c.get("history") or []:
            if h["what"] in ("approved", "changed"): theirs = h["who"]
            elif h["what"] == "dropped" and theirs is not None and h["who"] == theirs: out.append((h["at"], h.get("by"))); theirs = None
    return [(_fill._when(at), by, at) for at, by in out]


def _needs(r, x, links): return bool(x.get("needed")) and not _cover.stopped(links, x)
def _on(r, date): return [x for x in r.get("lessons") or [] if x["date"] == date]


def _count(n): return f"{n} lesson" + ("" if n == 1 else "s")


def _lines(lines): return lines[:MOST] + ([f"and {len(lines) - MOST} more"] if len(lines) > MOST else [])


def _away(pairs):
    """"• {name}, Tue 13 Oct: 3 lessons" for each teacher and day of pairs, [(record, lesson)]"""
    n = collections.Counter((x["date"], r["teacher"]) for r, x in pairs)
    return _lines([f"• {name}, {words.day(date)}: {_count(k)}" for (date, name), k in sorted(n.items())])


# ---- what there should be
def _item(w, key, name, kind, lines, ref, button=True):
    return dict(key=key, name=name, kind=kind, text="\n".join(lines), buttons=[[dict(text=OPEN, url=w.base + "/relief#ahead")]] if button else [], files=[], ref=ref)


def _safe(records, f):
    """f of each record; one that cannot be read is passed over"""
    out = []
    for r in records:
        try: out += f(r)
        except Exception as e: _log.warning("a message to the heads could not be worked out (%s)", type(e).__name__)
    return out


def due(w) -> list:
    """the messages there should be now to the heads who are on Telegram, w as tell.due has it (w.heads: a heads.Who); tell.due leaves
    out those there are and those outside their hours (GATES)"""
    if w.heads is None: return []
    today = w.today.isoformat()
    # a request's lessons read once: (record, its heads on Telegram, [(lesson, unsettled, openings)])
    def read(r):
        if r.get("exams") or r.get("cancelled"): return []
        names = [n for n in w.heads.heads_for(r["teacher"]) if n in w.reach]
        for x in r.get("lessons") or []: words.periods_text(x)          # a lesson with no period: the record is passed over
        return [(r, names, [(x, _heads.unsettled(r, x, w.links), _openings(r, x)) for x in r.get("lessons") or [] if x["date"] >= today and _needs(r, x, w.links)])] if names else []
    got = _safe(w.records, read)
    return _of_requests(w, got, today) + _of_days(w, got, today)


def _of_requests(w, got, today):
    out = []
    for r, names, lessons in got:
        later = [(x, o) for x, left, o in lessons if left and x["date"] > today]
        now = [x for x, _, _ in lessons if x["date"] == today]
        came = [_arrived(r, x) for x in now]
        for n in names:
            try: since = max(w.since, _fill._when(w.heads.chosen_at(r["teacher"], n) or "not known"))
            except ValueError: continue                                  # not known since when: nothing is told as new
            stamps = [(t, at) for x, o in later for t, by, at in o if by != n and t >= since]
            if stamps:
                out.append(_item(w, f"headnew:{r['id']}:{max(stamps)[1]}:{n}", n, "headnew", ["Relief needed in your department", *_away([(r, x) for x, _ in later]), ASSIGN],
                                 dict(id=r["id"], next=min(x["date"] for x, _ in later))))
            if any(by != n and _fill._when(at).date() == w.today and _fill._when(at) >= since for at, by in came) and not all(_fill._ended(x, c, w.now, w.bnds) for x in now for c in _cover.covers(x)):
                out.append(_item(w, f"headday:{r['id']}:{n}", n, "headday", [f"{r['teacher']} is away today: {_count(len(now))}. The relief team is arranging relief. There is nothing for you to do."],
                                 dict(id=r["id"], today=today), button=False))
    return out


def _of_days(w, got, today):
    """the reminders of a day to come, one for each head with everything in it"""
    out = []
    if not _hours.school(w.settings, w.pub, w.today): return out
    m = moments(w.settings)
    def mine(n, date, before):
        """[(record, lesson, unsettled)] of n's people on date, as far as it was so before that moment"""
        return [(r, x, left) for r, names, lessons in got if n in names for x, left, o in lessons if x["date"] == date and (not left or max(t for t, _, _ in o) < before)]
    names = sorted({n for _, ns, _ in got for n in ns})
    at, eve = _hours.at(w.today, m.at), _hours.at(w.today, m.eve)
    for k in m.days if at >= w.since and at <= w.now < eve else ():
        date = _day_after(w.settings, w.pub, w.today, k)
        for n in names if date else ():
            left = [(r, x) for r, x, u in mine(n, date.isoformat(), at) if u]
            if left: out.append(_item(w, f"headsoon:{k}:{today}:{n}", n, "headsoon", [f"Still to assign, for {words.day(date.isoformat())}", *_away(left), ASSIGN],
                                      dict(ids=sorted({r["id"] for r, _ in left}), date=date.isoformat(), today=today)))
    date = _day_after(w.settings, w.pub, w.today, 1) if eve >= w.since and eve <= w.now else None
    for n in names if date else ():
        all_ = mine(n, date.isoformat(), eve)
        if not all_: continue
        left, ntl = [(r, x) for r, x, u in all_ if u], []
        done = []
        for r, x, u in all_:
            given = [c for c in _cover.covers(x) if _cover.state(r, x, c) in APPROVED]
            done += [f"• {words.class_group(x)}, {words.periods_text(c)}: {c['relief']}" for c in sorted(given, key=lambda c: int(c["p"]))]
            if not u and not given: ntl.append((r, x))
        lines = [f"Relief for {words.day(date.isoformat())}"]
        if left: lines += ["Still open:", *_away(left), f"The AI picks for these from {(w.settings.get('times') or {}).get('pick_from')}."]
        if ntl: lines += ["Left to the relief team:", *_away(ntl)]
        if done: lines += ["Assigned:", *_lines(done)]
        out.append(_item(w, f"headeve:{today}:{n}", n, "headeve", lines, dict(ids=sorted({r["id"] for r, _, _ in all_}), date=date.isoformat(), today=today)))
    return out


# ---- still true
def true(kind, ref, name, records, links, who, now) -> bool:
    """a queued message of kind may still go (its hours: GATES), records being those its ref names, as they are now: somebody of
    name's is away still, and for headnew and headsoon there is something still to deal with"""
    mine = [r for r in records if not r.get("cancelled") and name in who.heads_for(r["teacher"])]
    if kind == "headnew": return any(_heads.unsettled(r, x, links) for r in mine for x in r["lessons"] if x["date"] > now.date().isoformat())
    if kind == "headsoon": return any(_heads.unsettled(r, x, links) for r in mine for x in _on(r, ref["date"]))
    return any(_needs(r, x, links) for r in mine for x in _on(r, ref["date"] if kind == "headeve" else ref["today"]))
