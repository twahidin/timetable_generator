"""The CSV form of a teacher's scheduled hours (relief.inschool): form() writes it, read() reads it back, also as Excel saves it.
One teacher and one term to a file; a file with a row that cannot be read gives nothing. Pure: no Flask, no files."""
import csv, datetime, io, re

from relief import inschool as _inschool

HEAD = ["Day or date", "In or not", "From", "To"]
NOT_FORM = "This is not the CSV form. Download the form and use that."
# Mon, Monday, Tues, Thurs, "Odd Monday": as people type it; the first three letters are the day
_DAY = re.compile(r"\A(?:(odd|even) )?(mon(?:day)?|tue(?:s(?:day)?)?|wed(?:s|nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?)\Z", re.I | re.ASCII)
_DMY = re.compile(r"\A(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\Z", re.ASCII)
# 13, 13.00, 1.3 (Excel's 1.30), 13:00, 13:00:00, each with AM or PM or neither
_CLOCK = re.compile(r"\A(\d{1,2})(?:\.(\d{1,2})|:(\d\d)(?::00)?)? ?([ap])?(?(4)\.?m\.?)\Z", re.I | re.ASCII)


class Unreadable(ValueError):
    """the file cannot be used; rows: [(row number as Excel counts it, sentence)]"""
    def __init__(self, rows):
        super().__init__(rows[0][1])
        self.rows = rows


def form(hours) -> str:
    """the form with hours filled in: the weekdays, then the different dates in order"""
    out = io.StringIO()
    rows = csv.writer(out, lineterminator="\r\n")
    rows.writerow(HEAD)
    for key, slot in [(k, hours["week"].get(k)) for k in _inschool._keys(hours["two"])] + sorted(hours["dates"].items()):
        slot = _inschool._sound(slot or _inschool._slot())
        rows.writerow([key, "Not in" if slot["kind"] == "out" else "In", slot["start"], slot["end"]])
    return "\ufeff" + out.getvalue()


def _rows(raw) -> list:
    """the file's rows of stripped cells, the header first, the separator found from it: comma, semicolon or tab"""
    try:
        text = raw.decode("utf-8-sig", errors="replace")     # Excel's plain "CSV" is not UTF-8: an odd letter spoils its row, not the file
        for sep in (",", ";", "\t"):
            rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text, newline=""), delimiter=sep)]
            head = rows[0] if rows else []
            if [c.lower() for c in head[:4]] == [h.lower() for h in HEAD] and not any(head[4:]): return rows
    except csv.Error: pass
    raise Unreadable([(1, NOT_FORM)])


def _time(text) -> str:
    """text as 13:00, "" for none; an hour from 1 to 5 without AM or PM is the afternoon, as the timetable writes 1.00"""
    if not text: return ""
    m = _CLOCK.match(text)
    if m:
        hour, tens, minutes, half = m.groups()
        hour, minute = int(hour), int(minutes or (tens or "").ljust(2, "0"))
        if half:
            hour = hour % 12 + (12 if half.lower() == "p" else 0) if 1 <= hour <= 12 else 99
        elif 1 <= hour <= 5: hour += 12
        if hour < 24 and minute < 60: return f"{hour:02d}:{minute:02d}"
    raise ValueError(f"{text} is not a time like 15:00.")


def _date(text):
    """16/2/2027 (day first), 16/2/27 or 2027-02-16; None for anything else"""
    m = _DMY.match(text)
    if not m: return _inschool._date(text)
    day, month, year = map(int, m.groups())
    try: return datetime.date(year + 2000 if year < 100 else year, month, day)
    except ValueError: return None


def _slot(said, start, end) -> dict:
    said = " ".join(said.lower().split())
    if said not in ("in", "not in"): raise ValueError("Write In or Not in in the second column.")
    if said == "not in":
        if start or end: raise ValueError("Not in has no times: clear From and To, or write In.")
        return _inschool._slot("out")
    start, end = _time(start), _time(end)
    if start and end and start >= end: raise ValueError("The from time must be before the to time.")
    return _inschool._slot("in", start, end) if start or end else _inschool._slot()


def read(raw: bytes, two: bool, date_ok=None) -> dict:
    """the hours of a filled form; Unreadable naming every bad row. two: the timetable has odd and even weeks; the file's own
    rows say whether the weeks differ, all of them alike. A day left out is school hours. date_ok(iso): why a date cannot be
    used, "" when it can"""
    week, dates, bad, seen, odd_even = {}, {}, [], {}, None
    for number, row in enumerate(_rows(raw)[1:], 2):
        if not any(row): continue
        try:
            if any(row[4:]): raise ValueError("There is something after the To column.")
            first, said, start, end = (row + [""] * 3)[:4]
            day = _DAY.match(" ".join(first.split()))
            if day:
                which, name = day.group(1), day.group(2)[:3].title()
                if which and not two: raise ValueError("The timetable has no odd and even weeks.")
                if odd_even is None: odd_even = bool(which)
                if odd_even != bool(which): raise ValueError("Write Odd or Even before every weekday, or before none of them.")
                key = shown = f"{which.title()} {name}" if which else name
                into = week
            else:
                if not first: raise ValueError("Write a weekday or a date in the first column.")
                date = _date(first)
                if date is None: raise ValueError(f"{first} is not a weekday or a date. Write Mon, Tue, Wed, Thu or Fri, or a date like 16/2/2027.")
                key, into, shown = date.isoformat(), dates, _inschool._nice(date)
            if key in seen: raise ValueError(f"{shown} is already in row {seen[key]}.")
            seen[key] = number
            why = date_ok(key) if date_ok and into is dates else ""
            if why: raise ValueError(why)
            into[key] = _slot(said, start, end)
        except ValueError as e: bad.append((number, str(e)))
    if bad: raise Unreadable(bad)
    both = bool(odd_even)
    return dict(two=both, week={k: week.get(k, _inschool._slot()) for k in _inschool._keys(both)}, dates=dates)
