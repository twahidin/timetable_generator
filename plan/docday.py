"""The programme of a day as numbered lines, one for each cell of a table with times down the side and levels or classes across (or the
other way round): "Sec 1 and Sec 2 | 08:00 to 08:40 | Welcome". A merged cell is one line, for all its classes and its whole time, so a line
that gave nothing is an activity that was missed. Any other table, and text, is as plan/docgrid.py has it. No AI here, and nothing is guessed."""
import csv
import io
import re

from exams.days import hhmm
from plan import docgrid as _grid
from specials.sheet import _span as _plain

_TIMED = re.compile(r"(?<!\d)\d{4} ?(?:-|–|—|to) ?\d{4}(?!\d)", re.I)
_DAY = re.compile(r"\s*(?:mon|tue|tues|wed|thu|thur|thurs|fri)(?:day|nesday|sday|rsday)?\b", re.I)
PLACES = 20000                                              # a pasted table with more places than this is read as plain lines


_ONE = r"(?:(\d{1,2})[:.](\d\d)|(\d\d)(\d\d)|(\d{1,2}))\s*(am|pm|noon|nn)?\s*(h|hrs?)?"
_CLOCK = re.compile(_ONE, re.I)
_BOTH = re.compile(_ONE + r"\s*(?:-|–|—|to)\s*" + _ONE, re.I)


def _clock(got, half=None):
    """minutes of one time's groups, with this half of the day when it names none; an hour before 7 is an afternoon's. None: no such time"""
    h, mm = int(got[0] or got[2] or got[4]), int(got[1] or got[3] or 0)
    half = (got[5] or half or "").lower()
    if h > 23 or mm > 59:
        return None
    return ((h % 12 + (0 if half == "am" else 12)) if half else h + 12 if h < 7 else h) * 60 + mm


def _one(text):
    """the minutes of a cell that is one time ("0800", "8.00", "8 am"); a bare number is none"""
    m = _CLOCK.fullmatch(text.strip())
    return _clock(m.groups()) if m and (m[6] or m[7] or not m[5]) else None


def _span(text):
    """(start, end) of a cell that is a time in the times' column: as the planner's sheet has it, and "9am - 10am", "9 - 10.30am", "0800 hrs - 0900 hrs".
    Two bare numbers are none"""
    got, m = _plain(text), _BOTH.fullmatch(text.strip())
    if got or not m:
        return got
    a, b = m.groups()[:7], m.groups()[7:]
    if not any(x[5] or x[6] or not x[4] for x in (a, b)):
        return None
    for x, y in ((b[5], None), (None, None), (None, "pm")):     # "9 - 10am": the first is as the second where that comes before it
        lo, hi = _clock(a, x), _clock(b, y)
        if lo is not None and hi is not None and lo < hi:
            return lo, hi
    return None


def _joined(rows) -> list:
    """a table's rows with a Start and an End column as one column of times. Not a row of starts across the top: below those stand activities"""
    out = [list(r) for r in rows]
    one = lambda r, j: _one(r[j]["text"]) if len(r) > j and r[j] and r[j]["across"] == 1 else None
    pair = lambda r, j: None not in (one(r, j), one(r, j + 1)) and one(r, j) < one(r, j + 1) and r[j]["down"] == r[j + 1]["down"]
    for j in range(max(map(len, out), default=0) - 1):
        got = [i for i, r in enumerate(out) if pair(r, j)]
        if got and all(one(r, j + 1) is not None or len(r) <= j + 1 or not r[j + 1] or not r[j + 1]["text"].strip() for r in out[got[0]:]):
            for r in (out[i] for i in got):
                r[j], r[j + 1] = dict(r[j], text=f"{hhmm(one(r, j))} - {hhmm(one(r, j + 1))}"), dict(r[j + 1], text="")
    return out


def _names(text, levels, classes) -> bool:
    """a heading's words name a level or a class"""
    return bool(_grid.levels_in(text, levels)) or any(re.search(r"(?<!\w)%s(?!\w)" % re.escape(c), text, re.I) for c in classes)


def _heads(t, r, c, levels, classes) -> dict:
    """{column: its words} of a row that heads the columns after the times' one, else {}"""
    cells = [x for x in t.starts(r) if x[1] > c]
    if any(_span(x[4]) for x in t.starts(r)) or not any(_names(_grid._flat(x[4], " "), levels, classes) for x in cells):
        return {}
    return {j: _grid._flat(x[4], " ") for x in cells for j in range(x[1], x[1] + x[2])}


def _days(t, r, c) -> dict:
    """{column: its words} of a row that gives the columns after the times' one two days or more, else {}"""
    cells = [x for x in t.starts(r) if x[1] > c and len(x[4]) <= 25 and (_grid.dates_in(_grid._flat(x[4], " ")) or _DAY.match(x[4]))]
    return {j: _grid._flat(x[4], " ") for x in cells for j in range(x[1], x[1] + x[2])} if len(cells) > 1 and not _span(t.words(r, c)) else {}


def _says_time(text) -> bool:
    return bool(_grid._TIME.search(text) or _TIMED.search(text))


def _times(t, levels, classes):
    """the column of the times of such a table, or None"""
    for time in (_span, _one):                                  # a start and an end; else a start alone
        for c in range(t.w):
            rows = [r for r in range(t.h) if t.at[r][c] and time(t.at[r][c][4])]
            if rows and any(_heads(t, r, c, levels, classes) or _days(t, r, c) for r in range(rows[0])):
                return c
    return None


def _cells(t, c, levels, classes) -> list:
    out, heads, days = [], {}, {}
    line = lambda text, timed: out.append(dict(text=text, heading="", timed=timed))
    span = lambda r: _span(t.at[r][c][4]) if t.at[r][c] else None
    for r in range(t.h):
        own = t.starts(r)
        if not own:
            continue
        got = {} if span(r) else _heads(t, r, c, levels, classes)
        if got:                                                 # under a row of days, each level is that day's
            heads = {j: f"{days[j]}, {x}" if j in days else x for j, x in got.items()}
            continue
        if not span(r) and _days(t, r, c):
            heads = days = _days(t, r, c)
            continue
        if not any(x[1] > c for x in own):                      # a title or a date for what follows
            days = {}
        before = _grid._unique([t.words(r, i) for i in range(c)])
        if not heads or not any(x[1] > c for x in own):         # a date, a title, a note
            text = " | ".join(_grid._flat(x[4]) for x in own)
            line(text, _says_time(text))
            continue
        said = t.words(r, c)                                    # a time that cannot be read is kept as it is written
        for x in own:
            if x[1] <= c:
                continue
            when = [s for s in map(span, range(r, r + x[3])) if s]
            who = _grid._unique([heads.get(j, "") for j in range(x[1], x[1] + x[2])])
            at = f"{hhmm(when[0][0])} to {hhmm(when[-1][1])}" if span(r) else said
            line(" | ".join([*before, *([_grid._names(who)] if who else []), *([at] if at else []), _grid._flat(x[4])]), bool(span(r) or re.search(r"\d", said)))
    return out


def pasted(text) -> list:
    """a pasted text as blocks: its lines, and where they have tabs (a table copied from Excel or Word) one table with every place kept, the empty
    ones too. A place with lines of its own is in quotes there; a quote that never closes is only a word"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter="\t", strict=True)) if "\t" in text else []
    except csv.Error:
        rows = [l.split("\t") for l in text.split("\n")]
    if not rows or max(map(len, rows)) * len(rows) > PLACES:
        return [dict(text=l) for l in text.split("\n")]
    out = []
    for row in rows:
        if len(row) < 2:
            out.append(dict(text="".join(row)))
            continue
        if not out or "rows" not in out[-1]:
            out.append(dict(rows=[]))
        out[-1]["rows"].append([dict(text=x.strip(), across=1, down=1) for x in row])
    return out


def may_be_joined(blocks) -> bool:
    """a copied table has an empty place beside a filled one under its first row: there a joined place may have been, and a copy does not say so"""
    return any(sum(bool(c["text"]) for c in row) > 1 and not all(c["text"] for c in row) for b in blocks for row in b.get("rows", [])[1:])


def lines(blocks, levels, classes) -> list:
    """the numbered lines of a document: dict(n, text, heading, timed) each, n from 1; timed: it says a time, so something was to come from it"""
    out = []
    for b in blocks:
        if "rows" in b:
            t = _grid._Table(_joined(b["rows"]))
            c = _times(t, levels, classes)
            if c is None:
                t = t.turned()
                c = _times(t, levels, classes)
            if c is not None:
                out += _cells(t, c, levels, classes)
                continue
        out += [dict(text=x["text"], heading=x["heading"], timed=_says_time(x["text"])) for x in _grid.lines([b], levels)]
    return [dict(x, n=i + 1) for i, x in enumerate(out)]


def unused(got, used) -> list:
    """the timed lines whose number is not among used"""
    return [x for x in got if x["timed"] and x["n"] not in used]


def said(got) -> str:
    """the lines as the AI is given them: "12: words", under their table's heading"""
    out, last = [], ""
    for x in got:
        if x["heading"] and x["heading"] != last:
            out.append("Heading: " + x["heading"])
        last = x["heading"]
        out.append(f"{x['n']}: {x['text']}")
    return "\n".join(out)
