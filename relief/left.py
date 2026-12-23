"""How many periods each teacher has left for relief in the timetable's two weeks, and the order that gives: the "free then"
list and the app's own picks both go by it. Pure: reads no files.

left = the allowance of the setup's Teachers step (periods a cycle), less the periods the published timetable gives them in the
cycle, their other duties, the relief that books them on the cycle's dates (done or still to come) and what exams and events
add or take off there. The cycle is an Odd week and the Even week after it, so relief counts afresh each Odd Monday; a
timetable of one week has a cycle of one week."""
import datetime, math

from ttgen.database import _split_day
from relief import free as _free
from relief.calendar import school_day, week_of


def cycle(cal, days, date):
    """the school dates of the cycle holding date (a week of another term that breaks the Odd, Even order is not part of it)"""
    mon = week_of(date)[0]
    def dates(start, week):
        out = []
        for i in range(5):
            d = start + datetime.timedelta(days=i)
            name = school_day(cal, days, d)
            if name is not None and (week is None or _split_day(name)[0] in ("", week)): out.append(d)
        return out
    own = school_day(cal, days, date)        # the date's own week first: two terms may meet inside one calendar week
    here = {_split_day(own)[0]} - {""} if own else set()
    here = here or {_split_day(school_day(cal, days, d))[0] for d in dates(mon, None)} - {""}
    if not here: return dates(mon, None)
    odd = mon if "Odd" in here else mon - datetime.timedelta(days=7)
    return dates(odd, "Odd") + dates(odd + datetime.timedelta(days=7), "Even")


def _number(v):
    """v as a number (whole when it is one); None for a blank, words or no number at all"""
    try: n = float(v)
    except (TypeError, ValueError): return None
    return None if not math.isfinite(n) else int(n) if n == int(n) else n


def lessons(model):
    """{teacher: periods they teach in the cycle}, summed lesson by lesson as the setup's load is: two of their groups at one
    time count twice there, and the allowance is set against that figure"""
    out = {}
    for L in model.get("lessons") or []:
        for t in L.get("teachers") or []: out[t] = out.get(t, 0) + int(L.get("n") or 1)
    return out


def loads(pub, cal, records, names, date, skip=None, links=None):
    """{name: dict(left, allowance, lessons, other, relief, exams), or None with no allowance}; left may be below 0. skip and
    links are as in free.week_so_far"""
    model = (pub or {}).get("model") or {}
    dates, taught = cycle(cal, model.get("days") or [], date), lessons(model)
    rows = {str(t.get("name")): t for t in model.get("teachers") or []}
    out = {}
    for name in names:
        t = rows.get(name) or {}
        allowance = _number(t.get("allowance"))
        if not allowance or allowance < 0: out[name] = None; continue
        d = dict(allowance=allowance, lessons=taught.get(name, 0), other=_number(t.get("other")) or 0,
                 relief=_free.relief_periods(records, name, dates, skip=skip, links=links),
                 exams=links.week_change(name, dates) if links is not None else 0)
        out[name] = dict(d, left=_number(allowance - d["lessons"] - d["other"] - d["relief"] - d["exams"]))
    return out


def order(p):
    """the sort key of a person of free_then: the most periods left first, ties by the least relief this term (as the app's own
    third rule says), then the lightest week; after them those with no allowance, the lightest week first; then name"""
    load = p.get("load")
    return (False, -load["left"], p["term"], p["week"], p["name"]) if load else (True, 0, p["week"], p["term"], p["name"])
