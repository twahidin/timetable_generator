"""Names and dates of timetables (pure: no clock, no files). Dates are ISO "YYYY-MM-DD" strings or datetime.date."""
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


def clean_name(name):
    """a timetable's name as kept (no space round it); Refused with the sentence when it is empty or longer than NAME_MAX"""
    name = str(name or "").strip()
    if not name:
        raise Refused(NO_NAME)
    if len(name) > NAME_MAX:
        raise Refused("A name can be at most 60 characters.")
    return name
