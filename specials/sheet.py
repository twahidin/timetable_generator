"""An Excel sheet of a special day's programme, read into the planner's activities (specials/blocks.py). Pure: it is given the file's
bytes and keeps nothing.

What it reads: on a visible tab, a heading row with "Time" and level (or class) names, a date above it, times down the side ("0800 -
0820"), an activity in each cell; a merged cell is one activity for its whole length. Everything it could not take is in "left", and
everything a person should look at is in "looks": it never fills in a guess as if the sheet had said it."""
import datetime
import io
import re
import zipfile

import openpyxl

from exams.days import hhmm, nice
from specials import rules
from specials.blocks import homes_of, parents_of
from ttgen.spec import single_rooms

SIZE_MOST, UNPACKED_MOST, ROWS_MOST, COLS_MOST, UNREAD_MOST, UNDER_MOST = 8 * 1024 * 1024, 120 * 1024 * 1024, 2000, 100, 12, 3
NOT_EXCEL = "That is not an Excel file (.xlsx) this page can read."
TOO_BIG = "That file is too big to read here: keep it under 8 MB."
NO_TABLE = "No timetable was found in it: a table needs a heading row with Time and the levels, a date above it, and times down the side."
NO_TAB = "That tab is not in the file any more. Upload it again."

MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_CLOCK = r"(\d{1,2})(?:[:.]?(\d{2}))?\s*(am|pm|noon|nn)?"
_TIME = re.compile(r"^\s*" + _CLOCK + r"\s*(?:-|–|—|to)\s*" + _CLOCK + r"\s*(?:h|hrs)?\s*$", re.I)
_OWN = re.compile(r"\b(?:cce|own|home)\s*-?\s*class(?:es|rooms?)?\b|\bhome\s*-?\s*rooms?\b", re.I)
_REST = re.compile(r"^\s*(?:recess|lunch)\b", re.I)
_BREAK = re.compile(r"^\s*(?:recess|lunch)(?:\s*[&/]\s*(?:recess|lunch))?(?:\s*-?\s*(?:break|time))?\s*\d?\s*(?:\(.*)?$", re.I)      # "Lunch & Learn" is no break


def _key(x) -> str:
    return "".join(str(x or "").split()).casefold()


def _text(v) -> str:
    return "" if v is None else str(v).replace("\r", "").strip()


# ------------------------------------------------------------------------------------------------ times, dates and headings
def _span(v):
    """(start, end) in minutes of "0800 - 0820", "8.00-8.20", "1.00 pm – 1.20 pm"; None when it is not a time. An hour before 7 is an afternoon's"""
    m = _TIME.match(_text(v))
    if not m:
        return None
    out = []
    for h, mm, half in (m.group(1, 2, 3), m.group(4, 5, 6)):
        half = (half or "").lower()
        if mm is None and half not in ("noon", "nn"):      # "6-8pm" is a note, "12 noon" a time
            return None
        h, mm = int(h), int(mm or 0)
        if h > 23 or mm > 59:
            return None
        if half:
            h = h % 12 + (0 if half == "am" else 12)
        elif h < 7:
            h += 12
        out.append(h * 60 + mm)
    return tuple(out) if out[0] < out[1] else None


def _day(v, years):
    """(date, the weekday it names or None) of a cell; (None, None) when it holds no date"""
    if isinstance(v, datetime.datetime):
        return v.date(), None
    if isinstance(v, datetime.date):
        return v, None
    s = _text(v)
    if not s or len(s) > 60:
        return None, None
    said = next((i for i, d in enumerate(DAYS) if re.search(r"\b" + d[:3] + r"(?:" + d[3:] + r"|[a-z]{0,2})\b", s, re.I)), None)
    m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", s)
    if m:
        day, month, year = (int(x) for x in m.groups())
    else:
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", s, re.I)
        if not m:
            return None, None
        day, month = int(m.group(1)), MONTHS[m.group(2).lower()]
        y = re.search(r"\b(20\d\d)\b", s)
        year = int(y.group(1)) if y else None
    for y in [year] if year else years:
        try:
            d = datetime.date(y, month, day)
        except ValueError:
            continue
        if year or said is None or d.weekday() == said:
            return d, said
    return None, None


def _columns(head, model) -> tuple:
    """(the classes a heading covers, its words) or (None, its words) when it is a level the timetable does not have, (False, its words) when it is
    something else; ((), "") for a blank or the Time heading"""
    s = re.sub(r"\s+", " ", _text(head))
    if not s or _key(s) == "time":
        return (), ""
    by_level = {}
    for c in model.get("classes") or []:
        by_level.setdefault(_key(c.get("level")), []).append(c["name"])
        if _key(c["name"]) == _key(s):
            return [c["name"]], s
    if _key(s) in by_level:
        return by_level[_key(s)], s
    m = re.match(r"^([A-Za-z]+)\.?\s*(\d(?:\s*(?:/|,|&|and|-|–)\s*(?:[A-Za-z]+\s*)?\d)*)$", s)
    if not m:
        return False, s
    word = m.group(1).casefold()
    names = [k for k in by_level if re.match(r"^" + re.escape(word[:3]), k)]
    got = [c for k in names for c in by_level[k] if re.sub(r"\D", "", k) in re.findall(r"\d", m.group(2))]
    return (got or None), s


# ------------------------------------------------------------------------------------------------ the tables of a tab
def _black(cell) -> bool:
    f = cell.fill
    if f is None or f.fill_type != "solid":
        return False
    c = f.fgColor
    if c.type == "rgb":
        return str(c.rgb)[-6:] == "000000"
    return (c.type == "theme" and c.theme == 1 and (c.tint or 0) <= 0.05) or (c.type == "indexed" and c.indexed in (0, 8))


def _tables(ws, model, years) -> list:
    """[dict(date, said, columns=[(column, classes, heading)], rows=[(row, start, end)], unread=[(row, why, its words, it has a time)])] from the tab's
    heading rows, top down. A table runs to the next heading row: a row in it whose time cannot be read is in unread, never the end of it"""
    last_r, last_c = min(ws.max_row or 0, ROWS_MOST), min(ws.max_column or 0, COLS_MOST)
    words = lambda r, c: re.sub(r"\s+", " ", _text(ws.cell(r, c).value))
    dated = lambda r: next(((d, s) for d, s in (_day(ws.cell(r, c).value, years) for c in range(1, last_c + 1)) if d), None)
    heads = []
    for r in range(1, last_r + 1):
        row = [ws.cell(r, c).value for c in range(1, last_c + 1)]
        time_at = next((i for i, v in enumerate(row) if _key(v) == "time"), None)
        columns = [(i + 1, *_columns(v, model)) for i, v in enumerate(row)] if time_at is not None else []
        if any(c[1] or c[1] is None for c in columns):
            heads.append((r, time_at + 1, [c for c in columns if c[2]]))
    out = []
    for k, (at, time_at, columns) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else last_r + 1
        rows, unread, over, back, date_at = [], [], "", 0, 0      # over: why nothing after here is this day's
        text = lambda r: "; ".join(x for x in (words(r, c) for c, classes, _ in columns if classes) if x)[:120]
        for r in range(at + 1, end):
            span, said = _span(ws.cell(r, time_at).value), words(r, time_at)
            why = ""
            if span is None:
                if dated(r):
                    if r >= end - 3 and k + 1 < len(heads):      # the next table's date
                        break
                    date_at = r
                why = over or ("its time, %s, could not be read" % said[:40] if said else "it has no time")
            elif not over and rows and span[0] < rows[-1][1]:
                back += 1
                if date_at > rows[-1][0]:
                    over = "it is under another date"
                elif back == 1 and (len(rows) == 1 or span[0] >= rows[-2][2]):      # this one follows the row before the last: the last is the odd one
                    odd = rows.pop()[0]
                    unread.append((odd, "its time does not fit between the rows around it", text(odd), True))
                    back = 0
                elif back > 1:
                    over = "its time is before the rows above it"
                why = over or ("its time is before the one above it" if back else "")
            else:
                why, back = over, 0
            if not why:
                rows.append((r, *span))
            elif text(r) or (said and not span):
                unread.append((r, why, text(r), bool(span)))
        unread.sort()
        day, said = next((x for x in (dated(up) for up in range(at - 1, max(at - 4, 0), -1)) if x), (None, None))
        if rows or unread:
            out.append(dict(date=day, said=said, columns=columns, rows=rows, unread=unread, at=at))
    return out


# ------------------------------------------------------------------------------------------------ what a cell says
def _places(text) -> tuple:
    """(the name: its first line less the places, the places it names, one of them is "own classrooms")"""
    said, own = [], False

    def take(s):
        nonlocal own
        for p in re.split(r"[/,]|\bor\b|\band\b|\s&\s", s):
            p = p.strip(" .;:")
            if _OWN.search(p):
                own = True
            elif p and p not in said:
                said.append(p)
        return " "
    rest = re.sub(r"\[([^\]]*)\]?", lambda m: take(m.group(1)), text)
    rest = re.sub(r"@\s*([^\n(\[]+)", lambda m: take(m.group(1)), rest)
    if not said and not own and re.search(r"\bin\s+(?:the\s+|their\s+)?(?:cce|own|home)\s*-?\s*class", rest, re.I):
        own = True
    lines = [re.sub(r"\s+", " ", x).strip(" -–:") for x in rest.split("\n")]
    name = next((x for x in lines if x), "")
    return name[:rules.TEXT_MAX], said, own


class _Venues:
    def __init__(self, model):
        parts = model.get("room_parts") or {}
        self.by = {}
        for n in [r["name"] for r in model.get("rooms") or []] + list(parts):
            self.by.setdefault(_key(n), n)

    def find(self, said):
        return self.by.get(_key(said)) or self.by.get(_key(re.sub(r"^the\s+", "", said, flags=re.I)))

    def like(self, said) -> list:
        """the venues whose name starts with one of the words said ("West Room": West 1, West 2)"""
        words = [_key(w) for w in re.split(r"\s+", said) if _key(w) not in ("room", "rooms", "the", "at", "in", "")]
        return [n for k, n in self.by.items() if any(k.startswith(w) for w in words)][:12]


# ------------------------------------------------------------------------------------------------ the whole sheet
def _open(data):
    if len(data) > SIZE_MOST:
        raise ValueError(TOO_BIG)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > UNPACKED_MOST:
                raise ValueError(TOO_BIG)
        return openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    except ValueError as e:
        if str(e) == TOO_BIG:
            raise
        raise ValueError(NOT_EXCEL)
    except Exception:
        raise ValueError(NOT_EXCEL)


def _periods(a, b, bnds):
    """(first, last) of the periods that a..b (minutes) covers, held inside the day; None when it is outside it; False when it does not start
    and end where periods do"""
    if b <= bnds[0][0] or a >= bnds[-1][1]:
        return None
    starts, ends = {x[0]: i for i, x in enumerate(bnds)}, {x[1]: i for i, x in enumerate(bnds)}
    p = 0 if a < bnds[0][0] else starts.get(a)
    q = len(bnds) - 1 if b > bnds[-1][1] else ends.get(b)
    return False if p is None or q is None else (p, q)


def read(data, model, cal, bnds, tab=None) -> dict:
    """the file as dict(tabs, tab, first, last, levels, classes, days={date: [block]}, looks, left). More than one tab with such a table and no
    tab asked for: tabs alone, tab None. looks: dict(kind, date, text, block (its index in days[date], or None), and what each needs);
    left: sentences for what was not taken. ValueError with a sentence for a file it cannot read"""
    wb = _open(data)
    years = sorted({int(str(t.get(k) or "0")[:4]) for t in (cal or {}).get("terms") or [] for k in ("start", "end")} - {0})
    found = {ws.title: _tables(ws, model, years) for ws in wb.worksheets if ws.sheet_state == "visible"}
    tabs = [name for name, got in found.items() if got]
    if not tabs:
        raise ValueError(NO_TABLE)
    empty = dict(tabs=tabs, tab=None, first=None, last=None, levels=[], classes=[], days={}, looks=[], left=[])
    if tab is None and len(tabs) > 1:
        return empty
    if tab is not None and tab not in tabs:
        raise ValueError(NO_TAB)
    tab = tab or tabs[0]
    out = dict(empty, tab=tab)
    used = set()
    for table in found[tab]:
        _one_day(wb[tab], table, model, cal, bnds, out, used)
    order = [c["name"] for c in model.get("classes") or []]
    out["classes"] = [c for c in order if c in used]
    level = {c["name"]: c.get("level") for c in model.get("classes") or []}
    out["levels"] = [lv for lv in model.get("levels") or [] if any(level[c] == lv for c in used) and all(c in used for c in order if level[c] == lv)]
    out["days"] = dict(sorted(out["days"].items()))
    out["first"], out["last"] = (min(out["days"]), max(out["days"])) if out["days"] else (None, None)
    return out


def _one_day(ws, table, model, cal, bnds, out, used):
    left, looks, names = out["left"], out["looks"], _Venues(model)
    where = "row %d" % table["at"]
    if table["date"] is None:
        left.append("The table at %s has no date above it: nothing on it was taken." % where)
        return
    iso, said = table["date"].isoformat(), table["said"]
    day = nice(iso)
    if said is not None and said != table["date"].weekday():
        left.append("%s is a %s, and the sheet calls it %s: check the date." % (day, DAYS[table["date"].weekday()], DAYS[said]))
    d = rules.day_index(model, cal, iso)
    if d is None:
        left.append("%s is not a school day on the calendar: nothing on it was taken." % day)
        return
    if iso in out["days"]:
        left.append("%s has a second table (%s): nothing on it was taken." % (day, where))
        return
    under = [x for x in table["unread"] if table["rows"] and x[0] > table["rows"][-1][0] and not x[3]]      # a long note under the table: one line
    under = under if len(under) > UNDER_MOST else []
    unread = [x for x in table["unread"] if x not in under]
    for r, why, text, _ in unread[:UNREAD_MOST]:
        left.append("%s, row %d was not read: %s%s." % (day, r, why, " (%s)" % text if text else ""))
    if len(unread) > UNREAD_MOST:
        left.append("%s: %d more rows were not read." % (day, len(unread) - UNREAD_MOST))
    if under:
        left.append("%s: what is under the timetable, rows %d to %d, was not read (%s ...)." % (day, under[0][0], under[-1][0], "; ".join(x[2] or x[1] for x in under[:3])))
    if not table["rows"]:
        return
    blocks = out["days"][iso] = []
    look = lambda kind, text, block=None, **k: looks.append(dict(kind=kind, date=iso, text=text, block=block, **k))
    merged = {}
    for m in ws.merged_cells.ranges:
        for r in range(m.min_row, min(m.max_row, ROWS_MOST) + 1):
            for c in range(m.min_col, min(m.max_col, COLS_MOST) + 1):
                merged[(r, c)] = m
    span_of, rows = {r: (a, b) for r, a, b in table["rows"]}, [r for r, _, _ in table["rows"]]
    columns = []
    for col, classes, head in table["columns"]:
        if classes is None:
            left.append("%s: the timetable has no %s, so its column was not taken." % (day, head))
        elif classes is False:
            if any(_text(ws.cell(r, col).value) for r in rows):
                left.append("%s: %s is not a level or class of the timetable, so its column was not taken." % (day, head))
        else:
            columns.append((col, classes, head))
            used.update(classes)
    cols = {c: (classes, head) for c, classes, head in columns}
    joint = {}
    slots = {c: rules.place_slots(model, c, d) for _, classes, _ in columns for c in classes}
    for col, classes, head in columns:
        taken = {}       # row -> True: an activity, "black": blacked out
        for r in rows:
            m = merged.get((r, col))
            if m is not None and (m.min_row, min(c for c in cols if c >= m.min_col)) != (r, col):      # its first column of ours reads it
                if m.min_row in span_of and _text(ws.cell(m.min_row, m.min_col).value):
                    taken[r] = True
                elif _black(ws.cell(m.min_row, m.min_col)):
                    taken[r] = "black"
                continue
            cell = ws.cell(r, col) if m is None else ws.cell(m.min_row, m.min_col)
            text = _text(cell.value)
            if not text:
                if _black(cell):
                    taken[r] = "black"
                continue
            taken[r] = True
            whole, heads = list(classes), [head]
            for c in range(col + 1, m.max_col + 1) if m is not None else ():     # merged across levels: one activity for them all
                if c in cols:
                    whole += [k for k in cols[c][0] if k not in whole]
                    heads.append(cols[c][1])
            bottom = max(x for x in rows if x <= (m.max_row if m is not None else r))
            a, b = span_of[r][0], span_of[bottom][1]
            name, places, own = _places(text)
            name = name or "Activity"
            who, at = " and ".join(heads), "%s to %s" % (hhmm(a), hhmm(b))
            line = "%s, %s, %s: %s" % (day, who, at, name)
            got = _periods(a, b, bnds)
            if not got:
                left.append(line + (" is outside the school day." if got is None else " does not start and end where the periods do."))
                continue
            free = set.intersection(*(slots[c] for c in whole))
            here = [q for q in range(got[0], got[1] + 1) if q in free]
            if not here:
                if not re.search(r"\bassembly\b", name, re.I):
                    left.append(line + " is during assembly or after school ends.")
                continue
            p, q = here[0], here[-1]
            if q - p + 1 != len(here):
                left.append(line + " crosses a time nothing can be put in.")
                continue
            if (p, q) != got and not (p != got[0] and a < bnds[0][0] and q == got[1]):
                left.append(line + " was put at %s to %s: the rest is assembly or after school ends." % (hhmm(bnds[p][0]), hhmm(bnds[q][1])))
            rest = _BREAK.match(name)
            block = dict(id=None, p=p, n=q - p + 1, name=name, kind=rules.BREAK if rest else "", own=False, places=[], cps=False, teachers=[], classes=whole)
            if rest:
                blocks.append(block)
                continue
            found = [names.find(x) for x in places]
            unknown = [x for x, y in zip(places, found) if not y]
            venues = list(dict.fromkeys(x for x in found if x))
            if own and not places:
                block.update(own=True, cps=True)
            else:
                block["places"] = venues if not own else []
            k = (p, q, _key(name), tuple(sorted(map(_key, places))), own)
            if not block["own"] and k in joint:       # written again in the next level's column: one activity
                mate = blocks[joint[k]]
                mate["classes"] = [c["name"] for c in model["classes"] if c["name"] in mate["classes"] or c["name"] in whole]
                continue
            i = len(blocks)
            blocks.append(block)
            if not block["own"]:
                joint[k] = i
            if own and places:
                look("mixed", "%s: the sheet says own classrooms and %s. Pick which." % (name, ", ".join(places)), i, places=venues)
            for x in unknown:
                look("place", "%s: %s is not a room on the timetable. Pick one or more, or leave it with no room." % (name, x), i, said=x, choices=names.like(x))
            if not places and not own:
                look("noplace", "%s: the sheet gives no place." % name, i)
            in_text = [c["name"] for c in model["classes"] if re.search(r"(?<![A-Za-z0-9])" + re.escape(c["name"]) + r"(?![A-Za-z0-9])", text)]
            if _REST.match(name):
                look("rest", "%s: put in as an activity, not as a break." % name, i)
            if in_text:
                look("classes", "%s: the text names %s. It was put in for all of %s." % (name, ", ".join(in_text), who), i)
        _ends(taken, rows, span_of, classes, head, day, bnds, slots, blocks, look)
    _checks(model, d, blocks, used, look)


def _ends(taken, rows, span_of, classes, head, day, bnds, slots, blocks, look):
    """the end of a level's day and the gaps in it: black after its last activity is dismissal; blank after it, or between two activities, is for the person"""
    filled = [r for r in rows if taken.get(r) is True]
    if not filled:
        return
    after = [r for r in rows if r > filled[-1]]
    black = next((r for r in after if taken.get(r) == "black"), None)
    gaps, run = [], []
    for r in rows:
        if r < filled[0] or r > (black or filled[-1]):
            continue
        if taken.get(r) is True or r == black:
            if run:
                gaps.append(run)
            run = []
        else:
            run.append(r)
    free = set.intersection(*(slots[c] for c in classes))
    for run in gaps:
        got = _periods(span_of[run[0]][0], span_of[run[-1]][1], bnds)
        here = [q for q in range(got[0], got[1] + 1) if q in free] if got else []
        if here:
            look("gap", "%s has nothing on the sheet from %s to %s. Normal lessons run then." % (head, hhmm(bnds[here[0]][0]), hhmm(bnds[here[-1]][1])),
                 p=here[0], n=here[-1] - here[0] + 1, classes=list(classes))
    if black is not None:
        got = next((q for q, (s, _) in enumerate(bnds) if s >= span_of[black][0]), None)
        if got is not None and any(q >= got for q in free):
            blocks.append(dict(id=None, p=got, n=len(bnds) - got, name=rules.HOME_NAME, kind=rules.HOME, own=False, places=[], cps=False, teachers=[], classes=list(classes)))
            look("home", "Dismissal for %s at %s: the cells after it are black." % (head, hhmm(bnds[got][0])), len(blocks) - 1)
        return
    end = span_of[filled[-1]][1]
    got = next((q for q, (s, _) in enumerate(bnds) if s >= end), None)
    if got is not None and any(q >= got for q in free):
        look("end", "The sheet does not say what %s do after %s. Pick one." % (head, hhmm(end)), p=got, classes=list(classes))


def _checks(model, d, blocks, used, look):
    """a class with no break at all, and own classrooms with nobody or no room, or a room or Class Parent for two classes"""
    order = [c["name"] for c in model["classes"] if c["name"] in used]
    none = []
    for c in order:
        mine = [b for b in blocks if c in b["classes"]]
        codes = rules.day_codes(model, c, d) or ""
        held = {q for b in mine for q in range(b["p"], b["p"] + b["n"])}
        if mine and set(codes) & set("RU") and not any(b["kind"] == rules.BREAK for b in mine) and not any(ch in "RU" and q not in held for q, ch in enumerate(codes)):
            none.append(c)
    if none:
        look("break", "%s: no recess or lunch on this day." % ", ".join(none), classes=none)
    own = [c for c in order if any(b["own"] and c in b["classes"] for b in blocks)]
    parents, homes, parts = parents_of(model), homes_of(model), model.get("room_parts") or {}
    bad = ["%s has no home room" % c for c in own if not homes.get(c)] + ["%s has no Class Parents" % c for c in own if not parents.get(c)]
    seen = {}
    for c in own:
        for x in parents.get(c) or []:
            seen.setdefault(x, []).append(c)
        for x in single_rooms(homes[c], parts) if homes.get(c) else ():
            seen.setdefault(x, []).append(c)
    bad += ["%s is for %s" % (x, " and ".join(cs)) for x, cs in seen.items() if len(cs) > 1]
    if bad:
        look("cps", "Own classrooms: %s." % "; ".join(bad))
