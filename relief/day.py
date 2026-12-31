"""What each person has on one date, block by block, for the "free then" list: the page draws it as a strip with the relief
marked in it. Pure: reads no files. It goes by the same sources as free.free_then, so a strip never contradicts the list, and
gives no reason for an absence or a block-out."""
import store as _store
from exams.days import bounds, hhmm, rule_on_day
from ttgen.spec import rules_with_staff
from relief import away as _away
from relief import cover as _cover
from relief import free as _free
from relief import lessons as _lessons
from relief.calendar import school_day


def _end(model, d, NP):
    """the periods of timetable day d up to where the last level's Day structure ends ("." is no school); all when it has none"""
    ends = [len(rows[d].rstrip(".")) for rows in (model.get("grid") or {}).values() if d < len(rows) and isinstance(rows[d], str)]
    used = [int(L["p"]) + int(L.get("n") or 1) for L in model.get("lessons") or [] if L.get("d") == d]
    return min(NP, max(ends + used)) if any(ends) else NP


def days(pub, settings, records, names, date, skip=None, links=None):
    """-> dict(periods=[dict(p, start, end)] of the school day, people={name: [block]}) for names on date; a block is dict(kind,
    p, n, start, end, title, classes, subject, group, room, who), in time order. kind: "lesson"; "relief" (another cover that
    books them, who: the absent teacher; skip = (absent teacher, cover key) leaves out the one being chosen for); "duty" (an
    exam duty or event, title: what, with its own times; p None and n 0 when it meets no period); "staff" (a teacher-only
    period, title: its name); "off" (a Must block-out); "away"; "notin" (the periods their confirmed scheduled hours leave out any of,
    where they have nothing else). With links a lesson an approved exam or event stops is not there"""
    cal = settings.get("calendar") or {}
    date = _free._date(date)
    iso, model = date.isoformat(), (_store.at(pub, date) or {}).get("model") or {}
    day = school_day(cal, model.get("days") or [], date)
    if day is None: return dict(periods=[], people={n: [] for n in names})
    d, bnds = model["days"].index(day), bounds(model)
    end = _end(model, d, len(bnds))
    people = {n: [] for n in names}

    def put(name, kind, p, n, at=None, **k):
        a, b = max(int(p), 0), min(int(p) + max(int(n), 1), len(bnds))      # a block-out may run past the last period
        if a >= b: return
        start, stop = at or (hhmm(bnds[a][0]), hhmm(bnds[b - 1][1]))
        people[name].append(dict(dict(title="", classes=[], subject="", group="", room="", who=""), kind=kind, p=a, n=b - a, start=start, end=stop, **k))

    away = {n: [] for n in names}
    for r in [*records, *_away.time_off()]:
        if r.get("cancelled"): continue
        if r.get("teacher") in away and not r.get("exams") and iso in [_free._iso(x) for x in r.get("dates") or []]:
            a, b = r["periods"] if r.get("periods") is not None else (0, end - 1)
            away[r["teacher"]].append((a, b)); put(r["teacher"], "away", a, b - a + 1)
        for x in r.get("lessons") or []:
            if not x.get("needed") or _free._iso(x["date"]) != iso: continue
            for i, c in enumerate(_cover.covers(x)):
                who = [n for n in _cover.counted(c) if n in people]      # a class taken in with their own: that lesson is there already
                if not who or (skip and r.get("teacher") == skip[0] and _cover.cover_key(x, i) == skip[1]) or _cover.stopped(links, x): continue
                for n in who:
                    put(n, "relief", c["p"], c.get("n") or 1, classes=list(x.get("classes") or []), subject=x.get("subject") or "",
                        group=x.get("group") or "", room=x.get("room") or "", who=r.get("teacher") or "")

    for L in model.get("lessons") or []:
        if L.get("d") != d: continue
        mine = [n for n in L.get("teachers") or [] if n in people]
        if not mine: continue
        p, n, classes, subject, group = int(L["p"]), int(L.get("n") or 1), list(L.get("classes") or []), L.get("subject") or "", L.get("group") or ""
        if _cover.stopped(links, dict(key=_lessons._key(date, day, p, n, classes, subject, group), date=date, p=p, n=n, classes=classes)): continue
        for name in mine:
            if any(a <= p and p + n - 1 <= b for a, b in away[name]): continue
            put(name, "lesson", p, n, classes=classes, subject=subject, group=group, room=L.get("room") or "")

    for r in rules_with_staff(model.get("setup") or {}):
        name = r.get("target")
        if r.get("rule") != "Not available" or r.get("scope") != "Teacher" or name not in people or str(r.get("strength") or "Must") != "Must": continue
        if not rule_on_day(day, r): continue
        a, b = (int(v) if v not in (None, "") else other for v, other in ((r.get("from"), 0), (r.get("to"), end - 1)))
        if r.get("staff"): put(name, "staff", a, b - a + 1, title=r["staff"], room=r.get("place") or "")
        elif a <= min(b, end - 1): put(name, "off", a, min(b, end - 1) - a + 1)      # one wholly after the school day is not drawn: the day would look longer

    for name in names if links is not None else ():
        for x in links.duties(name, date):
            at = [p for p, (a, b) in enumerate(bnds) if hhmm(a) < x["end"] and x["start"] < hhmm(b)]
            if at: put(name, "duty", at[0], len(at), at=(x["start"], x["end"]), title=x["what"])
            else: people[name].append(dict(kind="duty", p=None, n=0, start=x["start"], end=x["end"], title=x["what"], classes=[], subject="", group="", room="", who=""))
    last = max([end] + [b["p"] + b["n"] for v in people.values() for b in v if b["p"] is not None])
    for name, blocks in people.items():
        held = {p for b in blocks if b["p"] is not None for p in range(b["p"], b["p"] + b["n"])}
        out = [p for p in range(last) if p not in held and _free.not_in(settings, name, date, p, 1, bnds)]
        for p in out:
            if p - 1 in out: continue           # one block for each run of periods
            n = next(i for i in range(1, last + 1) if p + i not in out)
            put(name, "notin", p, n, title="Not in school")
    for v in people.values(): v.sort(key=lambda b: (b["start"], b["end"], b["kind"]))
    return dict(periods=[dict(p=i, start=hhmm(a), end=hhmm(b)) for i, (a, b) in enumerate(bnds[:last])], people=people)
