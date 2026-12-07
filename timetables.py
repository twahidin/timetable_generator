"""The rules for timetables published for some dates (pure: no clock, no files; callers pass `today`).
Dates are ISO "YYYY-MM-DD" strings. A version is dict(id, name, first, last); it has ended when last < today."""
import datetime

NAME_MAX = 60
NO_NAME = "Give the timetable a name."
_WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class Refused(ValueError):
    """a request the rules turn down; str() is one sentence for the page"""


def _d(x):
    if isinstance(x, datetime.date):
        return x
    try:
        return datetime.date.fromisoformat(str(x))
    except ValueError:
        return None


def _day(d, month=True, year=False):
    return "%s %d%s%s" % (_WEEK[d.weekday()], d.day, " " + _MONTHS[d.month - 1] if month else "", " %d" % d.year if year else "")


def span_text(first, last, year=True):
    a, b = _d(first), _d(last)
    if a == b:
        return _day(a, True, year)
    if (a.year, a.month) == (b.year, b.month):
        return "%s – %s" % (_day(a, False), _day(b, True, year))
    return "%s – %s" % (_day(a, True, year), _day(b, True, year))


def next_weekday(iso):
    d = _d(iso) + datetime.timedelta(days=1)
    while d.weekday() > 4:
        d += datetime.timedelta(days=1)
    return d.isoformat()


def _ended(v, today):
    return v["last"] < today


def _key(name):
    return str(name).strip().casefold()


def _before(iso, days=1):
    return (_d(iso) - datetime.timedelta(days=days)).isoformat()


def _goes_on(last, first):
    """whether dates that start on first go on from a timetable of one name that ends on last: first is on or before the
    next weekday after last (a weekend between does not break it). plan_publish and _chains both ask it (ruling 29)"""
    return first <= next_weekday(last)


def clean_name(name):
    """a timetable's name as kept (no space round it); Refused with the sentence when it is empty or longer than NAME_MAX"""
    name = str(name or "").strip()
    if not name:
        raise Refused(NO_NAME)
    if len(name) > NAME_MAX:
        raise Refused("A name can be at most 60 characters.")
    return name


def plan_publish(versions, has_main, name, first, last, today):
    name = clean_name(name)
    a, b = _d(first), _d(last)
    if a is None or b is None:
        raise Refused("Pick a first and a last date.")
    first, last = a.isoformat(), b.isoformat()
    if first > last:
        raise Refused("The first date is after the last date.")
    if last < today:
        raise Refused("The last date is before today.")
    if not has_main:
        raise Refused("Publish the main timetable first.")
    moved = first < today
    if moved:
        first = today
    live = [v for v in versions if not _ended(v, today)]
    same = [v for v in live if _key(v["name"]) == _key(name)]
    end, remove, during = {}, [], ""
    for v in same:
        if v["first"] >= today:
            remove.append(v["id"])
        elif _goes_on(v["last"], first):   # the new dates start inside it or on its next weekday: it runs to the day before them
            end[v["id"]] = min(_before(first), v["last"])
        else:                              # moved to later dates: from today the main timetable is in use until they start
            end[v["id"]] = _before(today)
            during = "From today the main timetable is in use. Days before today keep %s." % v["name"]
    gone = {v["id"] for v in same}
    for v in sorted((v for v in live if v["id"] not in gone), key=lambda v: (v["first"], v["last"])):
        if v["first"] <= last and first <= v["last"]:
            raise Refused("These dates overlap %s (%s)." % (v["name"], span_text(v["first"], v["last"])))
    replaces = ""
    if same:
        replaces = "This replaces %s (%s)." % (same[0]["name"], span_text(min(v["first"] for v in same), max(v["last"] for v in same)))
    return dict(name=name, first=first, last=last, moved=moved, end=end, remove=remove, replaces=replaces, replaces_today=during)


def _chains(versions):
    """the versions in runs of one name: each next one starts after the one before ends and no later than its next
    weekday (a replace in the middle of its dates, or dates going on after a weekend: _goes_on); same-name versions that
    are not next to each other are runs of their own. Each run in date order"""
    runs, last = [], {}
    for v in sorted(versions, key=lambda v: (v["first"], v["last"])):
        run = last.get(_key(v["name"]))
        if run is not None and run[-1]["last"] < v["first"] and _goes_on(run[-1]["last"], v["first"]):
            run.append(v)
        else:
            run = [v]
            runs.append(run)
        last[_key(v["name"])] = run
    return runs


def plan_take_off(versions, name, today):
    mine = [v for v in versions if _key(v["name"]) == _key(name) and not _ended(v, today)]
    if not mine:
        shown = next((v["name"] for v in versions if _key(v["name"]) == _key(name)), str(name).strip())
        raise Refused("%s has ended, so there is nothing to take off." % shown)
    nm = mine[0]["name"]
    end = {v["id"]: min(_before(today), v["last"]) for v in mine if v["first"] < today}
    remove = [v["id"] for v in mine if v["first"] >= today]
    ids = {v["id"] for v in mine}
    started = any(v["first"] < today for run in _chains(versions) if ids & {x["id"] for x in run} for v in run)   # its run's days began before today
    text = ("From today the main timetable is in use. Days before today keep %s." % nm if started
            else "%s will be taken off. Its dates use the main timetable." % nm)
    return dict(end=end, remove=remove, text=text, name=nm)


def same_periods(a, b):
    def f(m):
        s = m.get("school") or {}
        return (m.get("days"), m.get("NP"), m.get("times"), s.get("start_time"), s.get("period_minutes"))
    return f(a) == f(b)


def calendar_gaps(cal, first, last):
    terms = cal.get("terms") or []
    out, d, end = [], _d(first), _d(last)
    while d <= end:
        iso = d.isoformat()
        if d.weekday() < 5 and not any(t["start"] <= iso <= t["end"] for t in terms):
            out.append(iso)
        d += datetime.timedelta(days=1)
    return out


def gaps_warning(gaps):
    if not gaps:
        return ""
    runs = []
    for g in gaps:
        if runs and next_weekday(runs[-1][1]) == g:
            runs[-1][1] = g
        else:
            runs.append([g, g])
    spans = [span_text(a, b) for a, b in runs]
    if len(gaps) == 1:
        return "%s is not in any term in the school calendar. Add the term in Relief settings, or that day is not a school day." % spans[0]
    return "%s are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days." % ", ".join(spans)


def main_calendar_warning(cal, today):
    ends = [t["end"] for t in cal.get("terms") or []]
    if not ends:
        return "The school calendar has no terms. Add them in Relief settings, or no day is a school day."
    if max(ends) >= today:
        return ""
    return "The school calendar has no term after %s. Add the next term in Relief settings, or no day after it is a school day." % span_text(max(ends), max(ends))


def days_sentence(first, last, names):
    if not names:
        return ""
    return "%s use these timetable days: %s." % (span_text(first, last), ", ".join(names))


def current(versions, today):
    rows = []
    for vs in _chains(versions):
        rows.append(dict(name=vs[0]["name"], first=min(v["first"] for v in vs), last=max(v["last"] for v in vs),
                         ids=[v["id"] for v in vs], ended=all(_ended(v, today) for v in vs)))
    live = sorted((r for r in rows if not r["ended"]), key=lambda r: r["first"])
    old = sorted((r for r in rows if r["ended"]), key=lambda r: (r["last"], r["first"]), reverse=True)
    return live + old
