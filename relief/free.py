"""Who is free for a lesson that needs relief, and how much relief each person already has. Pure, but for who is away with
nothing to cover (away.time_off): reads no other file."""
import datetime

import store as _store
from exams.days import bounds, rule_on_day
from ttgen.spec import family, rules_with_staff
from relief import cover as _cover        # cover imports this module too: neither reads the other's names at import
from relief import inschool as _inschool
from relief import left as _left          # left imports this module too, as cover does
from relief import lessons as _lessons
from relief import settings as _settings
from relief import words as _words        # words imports absences, which imports this module: no name of its is read at import
from relief.calendar import school_day, term_of, week_of
from relief.people import people as _people

LEFT_OUT = "Left out of relief until {day}"


def _date(d):
    return d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d))


def _iso(d):
    return _date(d).isoformat()


def _overlap(p, n, q, m):
    """do the periods p..p+n-1 and q..q+m-1 share one?"""
    return p <= q + m - 1 and q <= p + n - 1


def relief_periods(records, name, dates, skip=None, links=None):
    """periods of covers (a whole lesson, or each part of a split one by its own n) that count for name (cover.counted: its relief,
    unless they take the class in with their own, or the new pick of a request to change waiting for the team), of lessons still needed, in an absence not cancelled, on
    one of dates (dates or ISO strings); skip = (absent teacher, cover key) leaves that one cover out; with links a lesson
    an approved exam or event stops (links.stopped) takes nobody's time"""
    want = {_iso(d) for d in dates}
    total = 0
    for r in records:
        if r.get("cancelled"): continue
        for x in r.get("lessons") or []:
            parts = x.get("parts")         # the name first, and cheaply: almost every lesson is ruled out here
            if (x.get("relief") != name and not x.get("change") if not parts else all(c.get("relief") != name and not c.get("change") for c in parts)): continue
            if not x.get("needed") or _iso(x["date"]) not in want or _cover.stopped(links, x): continue
            for i, c in enumerate(_cover.covers(x)):
                if name not in _cover.counted(c): continue
                if skip and r.get("teacher") == skip[0] and _cover.cover_key(x, i) == skip[1]: continue
                total += int(c.get("n") or 1)
    return total


def _week_dates(cal, days, date):
    mon, _ = week_of(date)
    out = [mon + datetime.timedelta(days=i) for i in range(5)]
    return [d for d in out if school_day(cal, days, d) is not None]


def week_so_far(pub, cal, records, name, date, skip=None, links=None):
    """teaching periods plus relief periods in the school dates of the week holding date; links (exams.relief_links.Links)
    adds exam duties and event periods and takes off lessons that stop"""
    days = ((pub or {}).get("model") or {}).get("days") or []
    dates = _week_dates(cal, days, date)
    total = _lessons.teaching_periods(pub, cal, name, date) + relief_periods(records, name, dates, skip, links=links)
    return total + links.week_change(name, dates) if links is not None else total


def _absent_then(records, name, iso, p, n, links=None):
    """name is away then: an absence of theirs over its periods, or a needed lesson of it overlapping. A backup (exams: the
    person is on an exam duty or at an event) is read by its needed lessons only: its periods are the span of its lessons, for
    the pages, not time away. With links, a lesson an approved exam or event stops takes nobody's time (the absence's own
    periods still do)"""
    from relief import away as _away          # it imports absences, which imports this module
    for r in [*records, *_away.time_off()]:   # and those away with nothing to cover: they take nobody's relief then
        if r.get("cancelled") or r.get("teacher") != name or iso not in [_iso(d) for d in r.get("dates") or []]: continue
        per = r.get("periods")
        if not r.get("exams") and (per is None or _overlap(per[0], per[1] - per[0] + 1, p, n)): return True
        if any(x.get("needed") and _iso(x["date"]) == iso and _overlap(x["p"], int(x.get("n") or 1), p, n) and not _cover.stopped(links, x)
               for x in r.get("lessons") or []): return True
    return False


def span(p, n, bnds):
    """(start, end) in minutes of the periods p..p+n-1 by bnds, the end as lessons.on_date gives it; the whole day when p has no time"""
    return (bnds[p][0], bnds[min(p + n, len(bnds)) - 1][1]) if p < len(bnds) else (0, 24 * 60)


def not_in(settings, name, date, p, n, bnds):
    """why name's confirmed scheduled hours leave out any of the periods p..p+n-1 of date (inschool.why_out), by bnds, the period
    times (exams.days.bounds) of the timetable in use that date; "" when they do not, and for anyone with none confirmed. When
    p has no time, they must be in all day (span)"""
    slot = _inschool.of(settings, name, date)
    return _inschool.why_out(slot, *span(p, n, bnds)) if slot is not None else ""


def left_out(settings, name, iso):
    """"Left out of relief until Wed 14 Oct" when name is, that date, by relief settings (never the note); else "" """
    until = _settings.out_until(settings, name, iso)
    return LEFT_OUT.format(day=_words.day(until)) if until else ""


def there_then(records, names, date, p, n, links=None, settings=None, pub=None):
    """the names (a lesson's other teachers) not away on date (a date or an ISO string) at any of the periods p..p+n-1,
    (with links) not on an exam duty or at an event then, and (with settings and pub) in school for all of them by their
    confirmed scheduled hours. While those cannot be read (in_hours' unread) nobody is said to be there: the lesson asks for
    relief, and people can mark it not needed"""
    iso = _iso(date)
    if settings is not None:
        if (settings.get("in_hours") or {}).get("unread"): return []
        bnds = bounds((_store.at(pub, _date(date)) or {}).get("model") or {})
        names = [x for x in names if not not_in(settings, x, _date(date), int(p), int(n or 1), bnds)]
    return [x for x in names if not _absent_then(records, x, iso, int(p), int(n or 1), links=links)
            and not (links is not None and links.busy(x, iso, int(p), int(n or 1)))]


def _chosen_then(records, name, iso, p, n, key, absent, links=None):
    """relief already given to name on another cover overlapping this one, or name the new pick of another's request to
    change (cover.booked); the same cover key of the same absent teacher does not count: a whole lesson's key, or a part's;
    nor, with links, a cover of a lesson an approved exam or event stops"""
    for r in records:
        if r.get("cancelled"): continue
        for x in r.get("lessons") or []:
            parts = x.get("parts")         # the name first, as in relief_periods
            if (x.get("relief") != name and not x.get("change") if not parts else all(c.get("relief") != name and not c.get("change") for c in parts)): continue
            if not x.get("needed") or _iso(x["date"]) != iso or _cover.stopped(links, x): continue
            for i, c in enumerate(_cover.covers(x)):
                if name not in _cover.booked(c): continue
                if _cover.cover_key(x, i) == key and r.get("teacher") == absent: continue
                if _overlap(int(c["p"]), int(c.get("n") or 1), p, n): return True
    return False


def _rule_hits(rule, day, p, n):
    if not rule_on_day(day, rule): return False
    a, b = rule.get("from"), rule.get("to")
    a = int(a) if a not in (None, "") else 0
    b = int(b) if b not in (None, "") else 10 ** 6
    return _overlap(a, b - a + 1, p, n)


def day_rules(setup) -> list:
    """the setup's rules with its teacher-only periods as Must block-outs, for kept_out"""
    return rules_with_staff(setup or {})


def kept_out(settings, records, links, rules, who, day, date, p, n, bnds, key=None, absent=None, never=(), left="") -> dict:
    """what besides their own lessons keeps who (an entry of people.people) from the periods p..p+n-1 of date (day: its timetable day), as
    dict(why, silent, marks): why: the sentence of an exam duty or event, their confirmed hours or a teacher-only period; silent: away, on
    another relief (key and absent: the cover asked about, which does not count), in never, or a Must block-out, which is never said;
    left: left_out's sentence, when the question is who gives relief; marks: what only marks them. Nothing in any of them: free. rules: day_rules"""
    name, iso = who["name"], _iso(date)
    out = dict(why="", silent=False, marks=[])
    why = links.busy(name, date, p, n) if links is not None else ""
    if why: return dict(out, why=why)
    if _absent_then(records, name, iso, p, n, links=links) or _chosen_then(records, name, iso, p, n, key, absent, links=links) or name in never: return dict(out, silent=True)
    why = left or not_in(settings, name, date, p, n, bnds)
    if why: return dict(out, why=why)
    blocked, staff = False, ""
    for r in rules:
        if r.get("rule") == "Not available" and r.get("scope") == "Teacher" and r.get("target") == name and _rule_hits(r, day, p, n):
            if str(r.get("strength") or "Must") == "Must": blocked = True; staff = staff or r.get("staff") or ""
            elif "prefers not" not in out["marks"]: out["marks"].append("prefers not")
        elif r.get("rule") == "Keep free together" and r.get("scope") == "Department" and r.get("target") in who["depts"] and _rule_hits(r, day, p, n):
            if "department meeting time" not in out["marks"]: out["marks"].append("department meeting time")
    return dict(out, why=f"Teacher-only period: {staff}" if staff else "", silent=blocked and not staff)


def free_then(pub, settings, records, lesson, absent, links=None, only=None, keep=None):
    """the people free for the lesson (a dict from lessons.on_date) of the absent teacher; "teaches {subject}" compares
    subject families (ttgen.spec.family: Mathematics G2 teaches a Mathematics G3 lesson), the title keeps the lesson's own subject:
    -> dict(groups=[dict(title, people=[dict(name, depts, subjects, fat, week, today, term, marks, over, load)])], teaching=[names],
    busy=[dict(name, why)]); links (exams.relief_links.Links) lets a lesson that stops free its teacher and keeps out
    people on an exam duty or at an event then (busy), as someone whose confirmed scheduled hours leave out any of the lesson is;
    load: left.loads, and each group is in left.order, the unmarked first; only: a name, when that person alone is asked about (quick);
    someone left out of relief that date (settings.out_until) is in busy too, but keep: who has the relief already, approved"""
    cal = settings.get("calendar") or {}
    lim = settings.get("limits") or {}
    fat_role = settings.get("fat_role") or ""
    date, p, n, subject = _date(lesson["date"]), int(lesson["p"]), int(lesson.get("n") or 1), lesson.get("subject") or ""
    dated = _store.at(pub, date)    # the timetable in use on the lesson's date; pub stays whole for the week's other dates
    model = ((dated or {}).get("model") or {})
    iso = date.isoformat()
    day = lesson.get("day") or school_day(cal, model.get("days") or [], date)
    rules = day_rules(model.get("setup"))   # a teacher-only period is a marked Must block-out: busy, with its name, not dropped silently
    term = term_of(cal, date)
    term_dates = []
    if term:
        d, last = _date(term["start"]), _date(term["end"])
        while d <= last: term_dates.append(d); d += datetime.timedelta(days=1)
    week_dates = _week_dates(cal, model.get("days") or [], date)
    taught = {}
    for L in model.get("lessons") or []:
        for t in L.get("teachers") or []: taught.setdefault(t, set()).add(L.get("subject") or "")
    everyone = _people(dated, [])     # the published teachers: staff who teach no lessons (added in the accounts) are never free then
    absent_depts = next((x["depts"] for x in everyone if x["name"] == absent), [])
    never, bnds = set(lim.get("never") or []), bounds(model)
    teaching, free, busy = [], [], []
    for who in everyone:
        name = who["name"]
        if who["staff_only"] or name == absent or (only is not None and name != only): continue
        if any(links is None or not links.stopped(x) for x in _lessons.on_date(dated, cal, name, date, periods=(p, p + n - 1))):
            teaching.append(name); continue
        got = kept_out(settings, records, links, rules, who, day, date, p, n, bnds, key=lesson.get("key"), absent=absent, never=never,
                       left=left_out(settings, name, iso) if name != keep else "")
        if got["why"]: busy.append(dict(name=name, why=got["why"])); continue
        if got["silent"]: continue
        marks = got["marks"]
        skip = (absent, lesson.get("key"))
        today = relief_periods(records, name, {date}, skip=skip, links=links)   # this lesson's own periods are added below, not counted twice
        fat = bool(fat_role) and who["role"] == fat_role
        limit = lim.get("fat_per_day") if fat else lim.get("other_per_day")
        over = limit is not None and today + n > limit
        if over: marks.append(f"at {today} relief periods today (the limit is {limit})")
        free.append(dict(name=name, depts=list(who["depts"]), subjects=sorted(taught.get(name, ())), fat=fat,
                         week=week_so_far(pub, cal, records, name, date, skip=skip, links=links), today=today, term=relief_periods(records, name, term_dates, skip=skip, links=links),
                         marks=marks, over=over))
    load = _left.loads(pub, cal, records, [x["name"] for x in free], date, skip=(absent, lesson.get("key")), links=links)
    for x in free: x["load"] = load[x["name"]]
    free.sort(key=lambda x: (bool(x["marks"]), _left.order(x)))
    titles, buckets = [], {}
    for dept in absent_depts:
        titles += [f"{dept} · teaches {subject}", f"{dept} · other subjects"]
    titles.append("Other departments")
    for x in free:
        title = "Other departments"
        mine = [d for d in absent_depts if d in x["depts"]]
        if mine:
            same = family(subject) in {family(s) for s in x["subjects"]}
            title = f"{mine[0]} · teaches {subject}" if same else f"{mine[0]} · other subjects"
        buckets.setdefault(title, []).append(x)
    return dict(groups=[dict(title=t, people=buckets[t]) for t in titles if buckets.get(t)], teaching=sorted(teaching), busy=sorted(busy, key=lambda x: x["name"]))
