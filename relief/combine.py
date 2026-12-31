"""Combining a class with one that a teacher is teaching then: who could take the absent teacher's class in with their own. A
person chooses it (the relief team, or a head when planning); the app never picks it by itself. Pure: reads no files.

A cover that is combined holds combined = dict(key, classes, subject, group, room), the relief teacher's own lesson then; its
class goes to that room, and it adds nothing to that teacher's relief count (cover.counted)."""
import collections

import store as _store
from relief import free as _free
from relief import lessons as _lessons
from relief import words as _words
from relief.calendar import school_day
from ttgen.spec import family

TAKEN = "already takes another class then"
NEVER = "never given relief (relief settings)"


def _whole(v):
    try: n = int(float(v))
    except (TypeError, ValueError, OverflowError): return None
    return n if n > 0 else None


def _then(pub, settings, date, p, n, links=None):
    """(model, [(key, lesson)]): the lessons of date's timetable that run through all of the periods p..p+n-1 and are not stopped"""
    model = (_store.at(pub, date) or {}).get("model") or {}
    days = model.get("days") or []
    day = school_day(settings.get("calendar") or {}, days, date)
    if day is None: return model, []
    d, out = days.index(day), []
    for L in model.get("lessons") or []:
        q, m = int(L["p"]), int(L.get("n") or 1)
        if L.get("d") != d or q > p or q + m < p + n: continue
        classes = list(L.get("classes") or [])
        key = _lessons._key(date, day, q, m, classes, L.get("subject") or "", L.get("group") or "")
        if links is not None and links.stopped(dict(key=key, date=date, p=q, n=m, classes=classes)): continue
        out.append((key, L))
    return model, out


def _why_not(settings, records, name, iso, p, n, ckey, absent, links, kept=False):
    """None: name may take the class in; "": not, and nothing is said of it (away, or on a duty); else why, for the page; kept: the relief
    is approved to them already, so being left out of relief since does not count"""
    if name in set((settings.get("limits") or {}).get("never") or []): return NEVER
    if _free._absent_then(records, name, iso, p, n, links=links): return ""
    if links is not None and links.busy(name, iso, p, n): return ""
    out = "" if kept else _free.left_out(settings, name, iso)
    if out: return out
    return TAKEN if _free._chosen_then(records, name, iso, p, n, ckey, absent, links=links) else None


def _mine(L):
    return dict(classes=list(L.get("classes") or []), subject=L.get("subject") or "", group=L.get("group") or "", room=L.get("room") or "")


def find(pub, settings, records, x, c, ckey, absent, who, key=None, links=None, kept=False):
    """who's own lesson (as combined holds it) that cover c (its key ckey) of the absent teacher's lesson x can be combined with
    now, or None; key: that lesson and no other of theirs; kept: as _why_not"""
    date, p, n = _free._date(x["date"]), int(c["p"]), int(c.get("n") or 1)
    if who == absent: return None
    got = next(((k, L) for k, L in _then(pub, settings, date, p, n, links)[1] if who in (L.get("teachers") or []) and k != x["key"] and key in (None, k)), None)
    if got is None or _why_not(settings, records, who, date.isoformat(), p, n, ckey, absent, links, kept) is not None: return None
    return dict(_mine(got[1]), key=got[0])


def _heads(model):
    """count(lesson) -> how many students it has: those on the students' list, else the setup's numbers; None when not known"""
    held, by_class = collections.Counter(), collections.Counter()
    for s in model.get("students") or []:
        by_class[s.get("cls")] += 1
        for g in s.get("groups") or []: held[g] += 1
    size = {c.get("name"): _whole(c.get("size")) for c in model.get("classes") or []}
    typed = {r.get("code"): _whole(r.get("students")) for r in (model.get("setup") or {}).get("lessons") or [] if isinstance(r, dict) and r.get("code")}

    def count(L):
        g = L.get("group") or ""
        if g and g != _words.ENTIRE: return held.get(g) or typed.get(g)
        ns = [by_class.get(c) or size.get(c) for c in L.get("classes") or []]
        return sum(ns) if ns and all(ns) else None
    return count


def then(pub, settings, records, x, c, ckey, absent, links=None):
    """who teaches through all of cover c's periods and could take the class in -> dict(groups=[dict(title, people=[dict(name,
    classes, subject, group, room, students (both classes together), seats, full)])], left=[dict(name,
    why)]). The groups: Same band, then the lesson's subject at its level, that subject at another level, its level, and the
    rest, each by who has room first, then name. students and seats are None when not known; full (more students than
    seats, both known) is said, never refused"""
    date, p, n = _free._date(x["date"]), int(c["p"]), int(c.get("n") or 1)
    model, there = _then(pub, settings, date, p, n, links)
    own = next((L for k, L in there if k == x["key"]), x)
    count, seats = _heads(model), {r.get("name"): _whole(r.get("capacity")) for r in model.get("rooms") or []}
    level, subject, classes = own.get("level") or "", x.get("subject") or "", set(x.get("classes") or [])
    titles = ["Same band"] + ([f"Teaching {subject} · {level}"] if level else []) + [f"Teaching {subject}{' · other levels' if level else ''}"] \
        + ([f"Other subjects · {level}"] if level else []) + ["Other lessons"]

    def title(L):
        band = own.get("block") and own.get("block") == L.get("block") and level == (L.get("level") or "")
        if band or classes & set(L.get("classes") or []): return "Same band"
        same, at = family(subject) == family(L.get("subject") or ""), bool(level) and level == (L.get("level") or "")
        return titles[1] if same and at else titles[2 if level else 1] if same else titles[3] if at else titles[-1]

    buckets, left, seen, mine = {}, [], set(), count(own)
    for k, L in there:
        if k == x["key"]: continue
        for name in L.get("teachers") or []:
            if name == absent or name in seen: continue
            seen.add(name)
            why = _why_not(settings, records, name, date.isoformat(), p, n, ckey, absent, links)
            if why is not None:
                if why: left.append(dict(name=name, why=why))
                continue
            theirs, room = count(L), seats.get(L.get("room") or "")
            both = mine + theirs if mine and theirs else None
            buckets.setdefault(title(L), []).append(dict(_mine(L), name=name, students=both, seats=room, full=bool(both and room and both > room)))
    for v in buckets.values(): v.sort(key=lambda q: (q["full"], q["name"]))
    return dict(groups=[dict(title=t, people=buckets[t]) for t in titles if buckets.get(t)], left=sorted(left, key=lambda q: q["name"]))
