"""A document's lines and tables as numbered lines, one for each cell of a grid, so that a reader who knows only text can read
them. A grid is a table with dates down and levels across, or the other way round: each of its cells becomes "date | level |
words". Any other table is its rows, under its heading. No AI here, and nothing is guessed: a cell over two dates is a line
that says why it is not read."""
import re
from datetime import date as _date

from plan import listread as _list

TWO_DATES = "This is over two dates: put it in by hand."
SIZE, LONGEST_PIECE = 40, 6000                                 # lines and (but for a single long line) characters of a piece
MONTHS = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
MONTHS_IN_ORDER = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DATE = re.compile(r"(?<![\w./-])(?:(?P<iso>\d{4}-\d\d?-\d\d?)|(?P<d>\d\d?)(?:st|nd|rd|th)?[ -]*(?:of )?(?P<m>%s)\b|(?P<m2>%s)\.? (?P<d2>\d\d?)(?:st|nd|rd|th)?(?![\w:]|\.\d)"
                   r"|(?P<d3>\d\d?)/(?P<m3>\d\d?)(?:/(?:\d{4}|\d\d))?(?![\w/])(?! *(?:h|hr|hrs|hours?)\b)|(?P<d4>\d\d?)[.-](?P<m4>\d\d?)[.-](?:\d{4}|\d\d)(?![\w.]))" % (MONTHS, MONTHS), re.I)
_LEVEL, levels_in = _list.LEVEL, _list.levels_in
_TIME = re.compile(r"\b\d{1,2}[.:]\d\d\b|\b\d{1,2} ?(?:am|pm)\b", re.I)
_LENGTH = re.compile(r"\b\d+(?:\.\d+)? ?(?:h|hrs?|hours?|mins?|minutes?)\b", re.I)
_DAY = re.compile(r"\b(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b\.?|\b(?:odd|even) week\b|\b20\d\d\b", re.I)
_BETWEEN = re.compile(r"(?:(?:page|p\.?)? *\d+(?: *(?:of|/) *\d+)?|(?:week|day) *\d+|\(?(?:continued|cont'?d)\.?\)?)", re.I)        # between a table and its rest
ON = re.compile(r"(?:\b(?:and|of|for|the|in|to|with|paper|level|design)|[&/,(–-])$", re.I)          # a line that ends so goes on in the next


# ---------------------------------------------------------------- what words name
def dates_in(text) -> list:
    """the dates written in a text, as written; a weekday alone, a time or a number with a point is not one"""
    out = []
    for m in _DATE.finditer(text):
        g = m.groupdict()
        d, mo = g["d"] or g["d2"] or g["d3"] or g["d4"], g["m3"] or g["m4"]
        if g["iso"]:
            try: _date.fromisoformat("-".join(x.zfill(2) for x in g["iso"].split("-")))
            except ValueError: continue
        elif not 1 <= int(d) <= 31 or (mo and not 1 <= int(mo) <= 12):
            continue
        out.append(m.group(0))
    return out


def year_of(lines, today) -> int:
    """the year of the dates written without one: the year the document names most often; else this year, or next year when all
    its dates would be over"""
    named = [int(y) for x in lines for y in re.findall(r"(?<!\d)20\d\d(?!\d)", x["text"] + " " + x["heading"])]
    if named:
        return max(named, key=lambda y: (named.count(y), y))
    last = ""
    for text in {d for x in lines for d in dates_in(x["text"] + " " + x["heading"])}:
        g = _DATE.search(text).groupdict()
        month = g["m3"] or g["m4"] or MONTHS_IN_ORDER.index((g["m"] or g["m2"] or "jan")[:3].lower()) + 1
        last = max(last, "%02d-%02d" % (int(month), int(g["d"] or g["d2"] or g["d3"] or g["d4"])))
    return today.year + (bool(last) and last < today.strftime("%m-%d"))


def _flat(text, sep=", ") -> str:
    """a cell's lines as one: joined by a comma, or by a space where the next goes on with the one before"""
    out = ""
    for line in text.split("\n"):
        line = " ".join(line.replace("\t", " ").split())
        if not line:
            continue
        out += (" " if sep == " " or ON.search(out) or re.match(r"[a-z&(/,)–-]", line) else sep) + line if out else line
    return out


# ---------------------------------------------------------------- a table
class _Table:
    """a table whose every place knows the cell that covers it: cells are (row, column, across, down, words)"""

    def __init__(self, rows):
        self.h, self.w = len(rows), max(map(len, rows), default=0)
        self.cells, self.by, self.at = [], {}, [[None] * self.w for _ in rows]
        for r, row in enumerate(rows):
            for c, x in enumerate(row):
                if x is not None:
                    self._put((r, c, min(x["across"], self.w - c), min(x["down"], self.h - r), x["text"]))

    def _put(self, cell):
        self.cells.append(cell)
        if cell[4].strip():
            self.by.setdefault(cell[0], []).append(cell)       # those with words, by the row they begin in
        for i in range(cell[0], cell[0] + cell[3]):
            for j in range(cell[1], cell[1] + cell[2]):
                if self.at[i][j] is None:
                    self.at[i][j] = cell

    def turned(self):
        t = object.__new__(_Table)
        t.h, t.w, t.cells, t.by, t.at = self.w, self.h, [], {}, [[None] * self.h for _ in range(self.w)]
        for r, c, across, down, words in sorted(self.cells, key=lambda x: (x[1], x[0])):
            t._put((c, r, down, across, words))
        return t

    def words(self, r, c, sep=" "):
        x = self.at[r][c]
        return _flat(x[4], sep) if x else ""

    def starts(self, r, c=0):
        """the cells with words that begin in row r, from column c on"""
        return [x for x in self.by.get(r, ()) if x[1] >= c]


def _levels_row(t, r, levels):
    """{column: levels} of a row that is a grid's heading: two cells or more that name levels, two or more in all"""
    got = {x: levels_in(_flat(x[4], " "), levels) for x in t.starts(r)}
    got = {x: lv for x, lv in got.items() if lv}
    if len(got) < 2 or len({lv for some in got.values() for lv in some}) < 2:
        return None
    return {j: lv for x, lv in got.items() for j in range(x[1], x[1] + x[2])}


def _heading(t, levels):
    """(row, {column: levels}) of the heading that makes a table a grid of dates down and levels across, or None"""
    full = [r for r in range(t.h) if len(t.starts(r)) > 1][:3]
    for r in full:
        cols = _levels_row(t, r, levels)
        if cols and min(cols) > 0:
            dates = {d for i in range(r + 1, t.h) for c in range(min(cols)) for d in dates_in(t.words(i, c))}
            if len(dates) > 1:
                return r, cols
    return None


def _unique(xs):
    return list(dict.fromkeys(x for x in xs if x))


def _names(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _only_a_date(text):
    """the text holds a date or nothing more than a weekday"""
    for d in dates_in(text):
        text = text.replace(d, " ")
    return not re.search(r"[^\W_]", _DAY.sub(" ", text))


def _grid(t, top, cols, all_levels) -> list:
    """the lines of a grid: dict(text, heading, levels, why) each"""
    out, left = [], min(cols)
    heading, labels = "", {}
    line = lambda text, **kw: out.append(dict(dict(text=text, heading=heading, levels=[], why=""), **kw))
    when = ("", "")                                            # (what identifies the date, the words of its columns)
    dates, prefix = [], []                                     # per row: the date it is under, and the words before the level

    def row_s_date(r):
        nonlocal when
        cells = _unique([t.at[r][c] for c in range(left)])
        at = next((c for c in reversed(range(left)) if dates_in(t.words(r, c))), None)
        if at is not None:
            own = t.at[r][at]
            when = ((own[0], own[1]), " ".join(_unique([t.words(r, c) for c in range(at + 1)])))
            return when[0], " ".join([when[1]] + _unique([t.words(r, c) for c in range(at + 1, left)]))
        return when[0], " ".join(_unique([when[1]] + [_flat(x[4], " ") for x in cells]))
    for r in range(t.h):
        d, p = row_s_date(r) if r > top else ("", "")
        dates.append(d)
        prefix.append(p)

    def set_heading(r, got):
        nonlocal heading, labels, cols
        cols = got
        heading = " | ".join(_flat(x[4], " ") for x in t.starts(r))
        labels = {c: t.words(r, c) for c in range(left, t.w)}
    for r in range(t.h):
        own = t.starts(r)
        if r < top:
            if own: line(" | ".join(_flat(x[4]) for x in own))
            continue
        if r == top:
            set_heading(r, cols)
            continue
        body, before = [x for x in own if x[1] >= left], [x for x in own if x[1] < left]
        wide = [x for x in before if x[1] + x[2] > left]       # words across the whole row: a line of their own
        if wide or (not body and before and not all(_only_a_date(_flat(x[4], " ")) for x in before if x[3] == 1)):
            alone = wide or before
            line(" | ".join(_flat(x[4]) for x in alone))
        if not body:
            continue
        again = _levels_row(t, r, all_levels)
        if again and min(again) >= left and not any(dates_in(_flat(x[4], " ")) for x in before) and not any(_TIME.search(x[4]) for x in body):
            set_heading(r, again)
            continue
        if not dates[r] and not before and all(len(x[4]) <= 25 and not _TIME.search(x[4]) for x in body):
            for x in body:                                     # a second row of headings, such as G3 and G2 under each level
                for c in range(x[1], x[1] + x[2]):
                    labels[c] = " ".join(_unique([labels.get(c, ""), _flat(x[4], " ")]))
            continue
        for x in body:
            over = range(r, r + x[3])
            under = _unique([dates[i] for i in over])
            some = range(x[1], x[1] + x[2])
            named = {lv for c in some for lv in cols.get(c, [])}
            named = [lv for lv in all_levels if lv in named]
            label = _unique([labels.get(c, "") for c in some])
            if len(under) > 1:
                start, why = " and ".join(_unique([" ".join(_unique(dates_in(prefix[i]))) or prefix[i] for i in over])), TWO_DATES
            else:
                start, why = prefix[r], ""
            line(" | ".join(y for y in (start, _names(label) if label else "", _flat(x[4])) if y), levels=named if len(named) > 1 else [], why=why)
    return out


def _rows(t) -> list:
    """the lines of any other table: its rows, a cell merged downwards read again in each; the first row of more than one cell
    is the heading of those under it when it has no digit"""
    out, heading, looked = [], "", False
    for r in range(t.h):
        cells = [t.at[r][c] for c in range(t.w)]
        words = []
        for c, x in enumerate(cells):
            words.append(_flat(x[4]) if x and x[1] == c else "")
        while words and not words[-1]:
            words.pop()
        if not any(x[4].strip() for x in cells if x and x[0] == r):
            continue
        text, full = " | ".join(words), sum(1 for w in words if w)
        if full > 1 and not looked:
            looked = True
            if not re.search(r"\d", text) and r + 1 < t.h:
                heading = text
                continue
        out.append(dict(text=text, heading=heading, levels=[], why=""))
    return out


def lines(blocks, levels) -> list:
    """the numbered lines of a document: dict(n, text, heading, levels, why) each. n counts from 1 over all of it (a blank line
    of a pasted text counts and is left out), heading is the heading of the line's table, levels are those of a cell that covers
    several, and why is set when the line is not for the reader"""
    out, n = [], 0
    for b in blocks:
        if "text" in b:
            n += 1
            text = " | ".join(" ".join(x.split()) for x in b["text"].strip().split("\t"))
            if text:
                out.append(dict(n=n, text=text, heading="", levels=[], why=""))
            continue
        t = _Table(b["rows"])
        got = _heading(t, levels)
        if not got:
            turned = t.turned()
            got = _heading(turned, levels)
            t = turned if got else t
        for x in (_grid(t, *got, levels) if got else _rows(t)):
            n += 1
            out.append(dict(x, n=n))
    return out


# ---------------------------------------------------------------- pieces for a reader
def _under(line):
    """"level" or "date" for a short line that others stand under: "Sec 3 papers", "Mon 3 May" """
    if line["heading"] or len(line["text"]) > 40 or _TIME.search(line["text"]) or _LENGTH.search(line["text"]):
        return None
    if dates_in(line["text"]):
        return "date" if _only_a_date(line["text"]) else None
    return "level" if _spoken(line["text"]) else None


_NUMBERS = ("one", "two", "three", "four", "five")
_IN_WORDS = re.compile(r"\bsec(?:ondary|\.)? *((?:%s)\b(?: *(?:,|&|/|-|–|and\b|to\b) *(?:sec(?:ondary|\.)? *)?(?:%s)\b)*)" % (("|".join(_NUMBERS),) * 2), re.I)
_STREAM = re.compile(r"(?<![\w.])([1-5])(?:(?:E|NA|NT|N\(A\)|N\(T\)|N)\d?| ?(?i:express|exp|normal)| (?:NA|NT|N\(A\)|N\(T\)))(?!\w)")       # "4E1", "4 NA", "5N(A)": a stream of a level
_MAY_BE_LEVEL = re.compile(r"(?:\b(?:sec(?:ondary)?|lower|upper|levels?|express|exp|normal|academic|technical|streams?|graduating|cohorts?|prelim\w*)\b|\b(?:year|form|grade|y|s) ?[1-7ivx]+\b|(?<![\w.])[1-5] ?(?:[en]|na|nt)\d?\b)", re.I)
_ONLY_LEVEL = re.compile(r"[\W\d]*(?:\b(?:and|to|students?|levels?|exam(?:ination)?s?|papers?|timetable)\b[\W\d]*)*", re.I)       # what is left of a row that is only a level
_ROOM = re.compile(r"\b(?:rooms?|venues?|places?|locations?|invigilators?|teachers?)\b", re.I)


def _spoken(text, levels=()) -> set:
    """every level a text speaks of, one of the timetable (by its name) or not (by its number)"""
    got = {x[-1] for x in _list.levels_in(text, ["Sec %d" % d for d in range(1, 10)])} | set(_STREAM.findall(text))
    for m in _IN_WORDS.finditer(text):
        got |= {str(_NUMBERS.index(w.lower()) + 1) for w in re.findall("|".join(_NUMBERS), m.group(1), re.I)}
    named = {d: (levels_in("Sec " + d, levels) or [d])[0] for d in got}
    return set(named.values()) | set(levels_in(text, levels))


def _bare(text) -> str:
    """a text without the words that name its levels"""
    return _STREAM.sub(" ", _IN_WORDS.sub(" ", _LEVEL.sub(" ", text)))


def _said_in(line) -> str:
    """the words of a line without the cells under Room or Venue: S1 is a room there and no level"""
    cells, heads = line["text"].split(" | "), line["heading"].split(" | ")
    if len(cells) > len(heads) or not line["heading"]:
        return line["text"]
    return " | ".join(c for c, h in zip(cells, heads) if not _ROOM.search(h))


def _of_level(line) -> list:
    """the parts of a line that name a level and are no paper: "SEC 3, EXAMINATION TIMETABLE FOR SECONDARY 3" of a title"""
    some = re.split(r", | \| ", line["text"])
    return [p for p in some if len(p) <= 120 and _spoken(p) and not (_TIME.search(p) or _LENGTH.search(p) or (dates_in(p) and not _spoken(" ".join(p.split()[:2]))))]


def _is_row(text) -> bool:
    """a line of a list that is a paper: it has two of a date, a time and a length"""
    return bool(dates_in(text)) + len(_TIME.findall(text)) + len(_LENGTH.findall(text)) > 1


def _next_over(over, began, x) -> tuple:
    """(what says the level of the next rows, whether rows came last) after a line: the parts of the titles over them. A title
    holds until the next one, whether that can be read or not ("4 EXPRESS" is no level the app knows), and never for rows after a
    line that speaks of another level. Only the number of a page, a date or "Week 2" may stand between"""
    speaks, known = _spoken(_said_in(x)), _spoken(" | ".join(over))
    if x["heading"]:
        if speaks and _ONLY_LEVEL.fullmatch(_bare(x["text"])):  # a row that is only "SEC 2": those under it are for that
            return [x["text"]], True
        return (over if speaks <= known else []), True
    some = _of_level(x)
    if _BETWEEN.fullmatch(x["text"]) or _only_a_date(x["text"]):
        return over, began
    if not some and _is_row(x["text"]):
        return (over if speaks <= known else []), True
    if began:
        return some, False
    return (over + some if some or speaks <= known else []), False


def level_of_rows(lines, levels, exam=()) -> dict:
    """{line: level} for the lines whose level is sure though they do not say it: a title right over them names it, and nothing in
    the document speaks of another level; or the exam it is for has one level only, and nothing in it may be another"""
    every = set().union(*(_spoken(x["text"], levels) | _spoken(x["heading"], levels) for x in lines)) if lines else set()
    if len(every) > 1 or not every <= set(levels):
        return {}
    if len(exam) == 1 and every <= set(exam) and not any(_MAY_BE_LEVEL.search(_LEVEL.sub(" ", x["text"])) for x in lines if not x["heading"]):
        return {x["n"]: exam[0] for x in lines}
    out, over, began = {}, [], False
    for x in lines:
        over, began = _next_over(over, began, x)
        titles = _spoken(re.sub(r"(?<!\w)s *(?=\d)", "#", " | ".join(over + [x["heading"]]), flags=re.I), levels)        # (S1 may be a room)
        if len(titles) == 1:
            out[x["n"]] = next(iter(titles))
    return out


def pieces(lines, size=SIZE) -> list:
    """the lines for a reader, at most size of them each, as "12: words" under their table's "Heading: ..."; a piece that
    begins in the middle of a list also says the level and the date its first lines stand under, and one that begins with rows of
    a table whose heading names no level says what the words over the table gave as its level"""
    out, now, count, heading, above = [], [], 0, "", {}
    over, began = [], False
    for x in lines:
        if x["why"]:
            continue
        text = "%d: %s" % (x["n"], x["text"])
        if now and (count >= size or sum(map(len, now)) + len(text) > LONGEST_PIECE):
            out.append("\n".join(now))
            now, count, heading = [], 0, ""
        if not now and out and not x["heading"] and not _under(x) and above:
            now.append("Above these lines: " + " | ".join(above[k] for k in sorted(above, reverse=True)))
        titles = list(dict.fromkeys(over))
        if not now and out and x["heading"] and 0 < len(titles) <= 5 and not _spoken(x["heading"]):
            now.append("Above this table: " + ", ".join(titles))
        if x["heading"] != heading:
            now.append("Heading: " + x["heading"] if x["heading"] else "")
            heading = x["heading"]
        now.append(text)
        count += 1
        kind = _under(x)
        if kind:
            above[kind] = x["text"]
        elif x["heading"]:
            above = {}
        elif "level" in above and not _spoken(x["text"]) <= _spoken(above["level"]):
            del above["level"]                                 # a title or a paper of another level: what follows may be for that
        over, began = _next_over(over, began, x)
    if now:
        out.append("\n".join(now))
    return out


# ---------------------------------------------------------------- lines nobody read
_PLAIN = {"and", "the", "for", "lower", "upper", "studies", "language", "education", "paper", "room", "combined", "pure"}


def likely(line, model) -> bool:
    """a line that was not read but looks like a paper: it names a subject of the timetable and has a date, a time, a length or
    a level"""
    text = line["text"]
    if not (dates_in(text) or _TIME.search(text) or _LENGTH.search(text) or _LEVEL.search(text)):
        return False
    low, words = text.casefold(), set(re.findall(r"[^\W\d_]+", text.casefold()))
    for lv in model.get("levels") or []:
        for subject, keys in _list.names_of(model, lv).items():
            if re.search(r"(?<!\w)%s(?!\w)" % re.escape(subject.casefold()), low):
                return True
            if any(re.search(r"(?<!\w)%s(?!\w)" % re.escape(k), text) for k in keys):
                return True
            for w in re.findall(r"[^\W\d_]{4,}", subject.casefold()):
                if w not in _PLAIN and any(v == w or (len(v) > 3 and w.startswith(v.rstrip("s"))) for v in words):
                    return True
    return False
