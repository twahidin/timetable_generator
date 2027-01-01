"""The programme of a day as numbered lines, one for each cell of a table with times down the side and levels or classes across (or the
other way round): "Sec 1 and Sec 2 | 08:00 to 08:40 | Welcome". A merged cell is one line, for all its classes and its whole time, so a line
that gave nothing is an activity that was missed. Any other table, and text, is as plan/docgrid.py has it. No AI here, and nothing is guessed."""
import csv
import io
import re

from exams.days import hhmm
from plan import docgrid as _grid
from specials.sheet import _span

_TIMED = re.compile(r"(?<!\d)\d{4} ?(?:-|–|—|to) ?\d{4}(?!\d)", re.I)
PLACES = 20000                                              # a pasted table with more places than this is read as plain lines


def _names(text, levels, classes) -> bool:
    """a heading's words name a level or a class"""
    return bool(_grid.levels_in(text, levels)) or any(re.search(r"(?<!\w)%s(?!\w)" % re.escape(c), text, re.I) for c in classes)


def _heads(t, r, c, levels, classes) -> dict:
    """{column: its words} of a row that heads the columns after the times' one, else {}"""
    cells = [x for x in t.starts(r) if x[1] > c]
    if any(_span(x[4]) for x in t.starts(r)) or not any(_names(_grid._flat(x[4], " "), levels, classes) for x in cells):
        return {}
    return {j: _grid._flat(x[4], " ") for x in cells for j in range(x[1], x[1] + x[2])}


def _times(t, levels, classes):
    """the column of the times of such a table, or None"""
    for c in range(t.w):
        rows = [r for r in range(t.h) if t.at[r][c] and _span(t.at[r][c][4])]
        if rows:
            return c if any(_heads(t, r, c, levels, classes) for r in range(rows[0])) else None
    return None


def _cells(t, c, levels, classes) -> list:
    out, heads = [], {}
    line = lambda text, timed=False: out.append(dict(text=text, heading="", timed=timed))
    span = lambda r: _span(t.at[r][c][4]) if t.at[r][c] else None
    for r in range(t.h):
        own = t.starts(r)
        if not own:
            continue
        got = {} if span(r) else _heads(t, r, c, levels, classes)
        if got:
            heads = got
            continue
        if not span(r) or not heads:                            # a date, a title, a note, or a time that cannot be read
            line(" | ".join(_grid._flat(x[4]) for x in own))
            continue
        before = _grid._unique([t.words(r, i) for i in range(c)])
        for x in own:
            if x[1] <= c:
                continue
            when = [s for s in map(span, range(r, r + x[3])) if s]
            who = _grid._unique([heads.get(j, "") for j in range(x[1], x[1] + x[2])])
            line(" | ".join([*before, *([_grid._names(who)] if who else []), f"{hhmm(when[0][0])} to {hhmm(when[-1][1])}", _grid._flat(x[4])]), True)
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
            t = _grid._Table(b["rows"])
            c = _times(t, levels, classes)
            if c is None:
                t = t.turned()
                c = _times(t, levels, classes)
            if c is not None:
                out += _cells(t, c, levels, classes)
                continue
        out += [dict(text=x["text"], heading=x["heading"], timed=bool(_grid._TIME.search(x["text"]) or _TIMED.search(x["text"]))) for x in _grid.lines([b], levels)]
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
