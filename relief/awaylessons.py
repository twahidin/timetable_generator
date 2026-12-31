"""The lessons of somebody whose absence was taken with no relief (relief/away.py). EAS staff have none. Anybody else may send
such an absence only while nothing of theirs needs covering then, by the rule a relief request goes by (absences.something_to_cover):
a lesson with no co-teacher there, one an exam or event stops, and a duty of theirs at an exam or event all count. The timetable may change
after, so it is asked again wherever these absences are listed. The lead's design: docs/superpowers/specs/2026-12-31-daily-absence-email-design.md"""
import datetime

from exams.days import bounds, hhmm
from relief import absences as _absences
from relief import lessons as _lessons
from relief.calendar import school_day


def hours_of(pub, periods):
    """(start, end) as HH:MM of periods [from, to] of the day; (None, None) for the whole day"""
    periods = _absences._check_periods(pub, periods)
    if periods is None: return None, None
    b = bounds((pub or {}).get("model") or {})
    if periods[1] >= len(b): raise ValueError("Choose the periods again.")
    return hhmm(b[periods[0]][0]), hhmm(b[periods[1]][1])


def periods_of(pub, start, end):
    """the periods [from, to] that start to end meets, None for the whole day, [] when it meets none (after school)"""
    if not start: return None
    met = [i for i, (a, b) in enumerate(bounds((pub or {}).get("model") or {})) if start < hhmm(b) and hhmm(a) < end]
    return [met[0], met[-1]] if met else []


def is_school_day(pub, settings, iso) -> bool:
    cal = settings.get("calendar") or {}
    return school_day(cal, ((pub or {}).get("model") or {}).get("days") or [], datetime.date.fromisoformat(iso)) is not None


def _at_once(x, start, end): return (start or "00:00") < x["end"] and x["start"] < (end or "24:00")


def dates_to_cover(name, dates, start, end, pub, settings, links, records, stopped=True) -> list:
    """those of dates (ISO) on which name has something that needs covering between start and end, and that no request of theirs has, nor
    one of their co-teacher's (the lesson is the same one)"""
    asked = {x.get("key") for r in records if not r.get("cancelled") for x in r.get("lessons") or [] if r.get("teacher") == name or x.get("needed")}
    out = []
    for iso in dates:
        if not is_school_day(pub, settings, iso): continue
        d = datetime.date.fromisoformat(iso)
        mine = [x for x in _lessons.on_date(pub, settings["calendar"], name, d) if _at_once(x, start, end) and x["key"] not in asked]
        now = [_absences.as_now(records, x, links, settings, pub) for x in mine]
        duties = links.duties(name, d, None) if links is not None else []
        if any(x["stopped"] if x["stopped"] and stopped else not x["others"] and not x["stopped"] for x in now) or any(_at_once(u, start, end) for u in duties): out.append(iso)
    return out


def came_up(r, pub, settings, links, records, today) -> list:
    """the dates from today (ISO) of an absence with no relief that need some after all; none of one of EAS staff, cancelled or over"""
    if not pub or not r.get("taught") or r.get("cancelled") or (settings.get("in_hours") or {}).get("unread"): return []     # not while who is in school cannot be read: a co-teacher may be there
    return dates_to_cover(r["teacher"], [d for d in r["dates"] if d >= today], r.get("start"), r.get("end"), pub, settings, links, records, stopped=False)     # one that is stopped needs nobody
