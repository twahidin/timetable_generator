"""The day's absences in words, for the email to the staff chosen to get it (relief/mail.py sends it). Pure: no file is read here. Who is
away, for how long, the reason picked from the list, and for how many of their lessons relief is arranged. Never in it: anything typed (a
reason, a remark), the reporting officer or who relieves whom; and no name or reason in the subject. The lead's design: docs/superpowers/specs/2026-12-31-daily-absence-email-design.md"""
import datetime, re

from relief import absences as _absences
from relief import awaylessons as _awaylessons
from relief import cover as _cover
from relief import words

OPEN = "For school leaders, HODs, SHs and the relief team, All Relief Requests"      # others who get the email have no such tab
LATE_DAYS = 14                # the late ones looked back for, at most

_NOTE = re.compile(r" \((?!with MC|w/o MC)[^()]{6,}\)$")      # what the form adds to a reason for whoever picks it: "(Principal's approval to be obtained beforehand)"


def why(r) -> str:
    """the reason picked, one of the lists; anything else is "Other", never what was typed"""
    got = r.get("reason")
    return _NOTE.sub("", got) if got in _absences.REASONS + _absences.OLD_REASONS else "Other"


def _span(pub, r, eas) -> str:
    try: a, b = (r.get("start"), r.get("end")) if eas else _awaylessons.hours_of(pub, r.get("periods"))
    except ValueError: return words.away(r)                 # periods the day no longer has, since a new timetable
    return f"{a} to {b}" if a else "whole day"


def arranged(r, iso, links) -> tuple:
    """(lessons of that date with relief approved for all of it, lessons that need relief)"""
    got = total = 0
    for x in r.get("lessons") or []:
        if x.get("date") != iso or not x.get("needed") or _cover.stopped(links, x): continue
        total += 1
        got += all(_cover.state(r, x, c) in _cover.APPROVED for c in _cover.covers(x))
    return got, total


def _counts(r) -> bool: return not r.get("cancelled") and not r.get("exams")


def _of_day(records, aways, iso) -> list:
    """[(record, eas: it is one with no relief)] of that date, by name; one with no relief is left out when a relief request of the same
    person has the whole of that day"""
    asked = [r for r in records if _counts(r) and iso in r["dates"]]
    whole = {r["teacher"] for r in asked if r.get("periods") is None}
    return sorted([(r, False) for r in asked] + [(r, True) for r in aways if _counts(r) and iso in r["dates"] and r["teacher"] not in whole], key=lambda v: (v[0]["teacher"], v[0]["id"]))


def _line(pub, settings, links, records, r, eas, iso) -> str:
    head = f"{r['teacher']} · {_span(pub, r, eas)} · {why(r)}"
    if eas and not r.get("taught"): return head
    if eas: return head + (" · has lessons now, no relief asked for" if iso in _awaylessons.came_up(r, pub, settings, links, records, iso) else " · no lessons to cover")
    got, n = arranged(r, iso, links)
    return head + (f" · relief arranged for {got} of {n} {'lesson' if n == 1 else 'lessons'}" if n else " · no lessons to cover")


def late(records, aways, last, iso) -> list:
    """[(date, record, eas)] reported since the last email (last: dict(day, ids: the records that were in it)): of its own day, and of the days since that had none"""
    if not last: return []
    first = max(last["day"], (datetime.date.fromisoformat(iso) - datetime.timedelta(days=LATE_DAYS)).isoformat())
    days = sorted({d for r in [*records, *aways] if _counts(r) for d in r["dates"] if first <= d < iso})
    return [(d, r, eas) for d in days for r, eas in _of_day(records, aways, d) if d != last["day"] or r["id"] not in last["ids"]]


def make(pub, settings, links, records, aways, iso, last=None, base="", unread=0) -> dict:
    """dict(subject, text, away: how many people, ids: the records of the day in it, late: how many)"""
    rows = _of_day(records, aways, iso)
    line = lambda r, eas: _line(pub, settings, links, records, r, eas, iso)
    office = [line(r, e) for r, e in rows if e and not r.get("taught")]
    teachers = [line(r, e) for r, e in rows if not e or r.get("taught")]
    after = [f"{words.day(d)} · {r['teacher']} · {_span(pub, r, e)} · {why(r)}" for d, r, e in late(records, aways, last, iso)]
    people = {r["teacher"] for r, _ in rows}
    n = lambda want: len({r["teacher"] for r, e in rows if (e and not r.get("taught")) == want})
    parts = ["Nobody is away."] if not rows else []
    if teachers: parts.append("\n".join([f"TEACHERS ({n(False)})", *teachers]))
    if office: parts.append("\n".join([f"EAS ({n(True)})", *office]))
    if after: parts.append("\n".join(["REPORTED AFTER THE LAST EMAIL", *after]))
    if unread: parts.append(f"{unread} {'absence' if unread == 1 else 'absences'} could not be read, and may be missing here.")
    if base: parts.append(f"{OPEN}: {base}/relief#inbox")
    return dict(subject=f"Staff absences · {words.day(iso)} · {f'{len(people)} away' if people else 'nobody away'}", text="\n\n".join(parts), away=len(people), late=len(after),
                ids=[r["id"] for r, _ in rows])


def example(iso, base="") -> dict:
    """the test email: the same layout, with made-up names"""
    return dict(subject=f"Test · Staff absences · {words.day(iso)} · 4 away", text="\n\n".join([
        "This is a test. The names are made up.",
        "TEACHERS (3)\nTeacher A · whole day · Personal - Reservist · relief arranged for 4 of 5 lessons\nTeacher B · 08:00 to 10:00 · Professional - Courses / Briefings · relief arranged for 2 of 2 lessons\nTeacher C · whole day · Other · no lessons to cover",
        "EAS (1)\nOfficer D · 14:00 to 17:00 · EAS Only - Annual Leave", *([f"{OPEN}: {base}/relief#inbox"] if base else [])]))
