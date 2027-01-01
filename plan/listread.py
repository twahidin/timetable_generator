"""The school's agreed list of exam papers, without AI: the text out of an Excel or Word file (or the app's own layout read
as it is), the text cut into pieces for a reader, and the rows a reader gives matched against the published timetable. No
Flask here and nothing of app.py; nothing here calls an AI. Rows come from an untrusted reader: nothing but Refused leaves."""
import datetime
import io
import itertools
import re
import zipfile
import xml.etree.ElementTree as ET

from exams import papers as _papers
from plan.steps import Refused, LONGEST, MAX_PAPERS, WRONG, _date, _finder, _fold, _short, _time, differs

BAD_FILE = "Give a PDF, Word or Excel file, or paste the list."
LONG_LIST = "Keep the list under 20,000 characters."
LONG_FILE = "Keep the file under 60,000 characters."
MOST_BYTES, MOST_CHARS, MOST_FILE = 5 * 1024 * 1024, 20000, 60000      # characters of pasted text, and of a file
MOST_DOC, MOST_BOOK = 20 * 1024 * 1024, 50 * 1024 * 1024      # unpacked: word/document.xml, and all of an Excel file
MOST_ROWS, COLS, OWN_COLS = 5000, 30, 60                       # Excel rows read in all, cells read of a row, own layout's widest
MOST_MERGED, WIDEST = 2000, 200                                # merged cells of an Excel file, columns of a Word table
BLANK = dict(text="", across=1, down=1)                        # a cell with no words, never changed
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ---------------------------------------------------------------- the text of a file
def _kind(filename, data) -> str:
    """".xlsx" or ".docx" when the file may be opened, else Refused"""
    kind = "." + str(filename or "").strip().lower().rpartition(".")[2]
    if kind not in (".xlsx", ".docx") or not isinstance(data, (bytes, bytearray)) or len(data) > MOST_BYTES:
        raise Refused(BAD_FILE)
    return kind


def _zip(data, kind) -> zipfile.ZipFile:
    """the file as a zip, refused before anything is unpacked when it would unpack too big (a zip bomb)"""
    try:
        z = zipfile.ZipFile(io.BytesIO(bytes(data)))
        infos = z.infolist()
    except Exception:
        raise Refused(BAD_FILE) from None
    if kind == ".xlsx" and sum(i.file_size for i in infos) > MOST_BOOK:
        raise Refused(BAD_FILE)
    if kind == ".docx" and next((i.file_size for i in infos if i.filename == "word/document.xml"), MOST_DOC + 1) > MOST_DOC:
        raise Refused(BAD_FILE)
    if kind == ".xlsx":                                        # openpyxl takes seconds over thousands of merged cells
        try:
            n = sum(z.read(i).count(b"mergeCell ") for i in infos if "worksheets/" in i.filename)
        except Exception:
            raise Refused(BAD_FILE) from None
        if n > MOST_MERGED:
            raise Refused(BAD_FILE)
    return z


def _value(v) -> str:
    """a cell's words, each of its lines on its own"""
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time() else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, datetime.time):
        return v.strftime("%H:%M")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return _lines(str(v)[:MOST_FILE + 1])


def _lines(text) -> str:
    """the text with single spaces, its blank lines left out"""
    return "\n".join(x for x in (" ".join(line.split()) for line in text.splitlines()) if x)


# openpyxl's own warnings are not filtered: warnings.catch_warnings() changes the whole process and is not safe on threads
def _rows(data, sheets, cols):
    """(the sheet's place in the file, row number, values of the first cols cells) of the sheets, read-only, the stored sizes not trusted; Refused(BAD_FILE)
    past MOST_ROWS rows in all, blank ones counted"""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(bytes(data)), read_only=True, data_only=True)
    try:
        n = 0
        for ws in wb.worksheets[:sheets]:
            ws.reset_dimensions()
            for i, row in enumerate(ws.iter_rows(max_col=cols, values_only=True), start=1):
                n += 1
                if n > MOST_ROWS:
                    raise Refused(BAD_FILE)
                yield ws, i, row
    finally:
        wb.close()


def _merged(z, path, rows, cols) -> list:
    """(row, column, across, down) of a sheet's merged cells, from 0 and cut to its rows and columns: read from its own XML, as
    openpyxl's read-only sheets do not tell. Words in a cell cannot look like one: "<" is never plain in them"""
    from openpyxl.utils.cell import range_boundaries
    out = []
    for m in re.finditer(rb"<(?:\w+:)?mergeCell\s[^<>]*?ref=[\"']([A-Za-z0-9:$]{1,40})[\"'][^<>]*>", z.read(path)):
        c1, r1, c2, r2 = range_boundaries(m.group(1).decode())
        if None not in (c1, r1, c2, r2) and r1 <= rows and c1 <= cols:
            out.append((r1 - 1, c1 - 1, min(c2, cols) - c1 + 1, min(r2, rows) - r1 + 1))
    return out


def _sheet(z, path, rows) -> list:
    """the cells of a sheet, its empty edges left out: [] when it has no words. rows: {row number: [words]}"""
    have = [(i, j) for i, row in rows.items() for j, v in enumerate(row) if v]
    if not have:
        return []
    last, wide = max(i for i, _ in have), max(j for _, j in have) + 1
    out = [[BLANK] * wide for _ in range(last)]
    for i, j in have:
        out[i - 1][j] = dict(text=rows[i][j], across=1, down=1)
    for r, c, across, down in _merged(z, path, last, wide):
        cell = out[r][c]
        if cell is None or any(x is not BLANK and x is not cell for row in out[r:r + down] for x in row[c:c + across]):
            continue                                           # it would hide another merged cell, or words
        for row in out[r:r + down]:
            row[c:c + across] = [None] * across
        out[r][c] = dict(text=cell["text"], across=across, down=down)
    # a blank merged cell is not BLANK, so an edge it lies on stays
    top = next(i for i, row in enumerate(out) if any(x is not BLANK for x in row))
    left = next(j for j in range(wide) if any(row[j] is not BLANK for row in out))
    return [row[left:] for row in out[top:]]


def _book(z, data) -> list:
    """the tables of an Excel file, one for each sheet with words"""
    sheets, size, rows = {}, 0, _rows(data, None, COLS)
    try:
        for ws, i, row in rows:
            cells = [_value(v) for v in row]
            if any(cells):
                sheets.setdefault(ws._worksheet_path, {})[i] = cells
                size += sum(map(len, cells))
                if size > MOST_FILE:
                    raise Refused(LONG_FILE)
    finally:
        rows.close()
    got = [_sheet(z, path, rows) for path, rows in sheets.items()]
    return [dict(rows=rows) for rows in got if rows]


def _para(p, br=" ") -> str:
    """the words of a Word paragraph: its text, a tab as a tab, a line break as br"""
    out = []
    for e in p.iter():
        if e.tag == W + "t":
            out.append(e.text or "")
        elif e.tag == W + "tab":
            out.append("\t")
        elif e.tag in (W + "br", W + "cr"):
            out.append(br)
    return "".join(out).strip()


def _number(tc, name) -> int:
    e = tc.find(W + "tcPr/" + W + name)
    v = e.get(W + "val", "") if e is not None else ""
    return max(1, min(int(v), WIDEST)) if v.isdigit() else 1


def _table(tbl) -> list:
    """the cells of a Word table: a cell over columns says how many, and one that goes on from the row above is part of it"""
    out, over = [], {}                                         # over: column -> the cell that can go on there
    for tr in tbl.findall(W + "tr"):
        row, c = [], 0
        for tc in tr.findall(W + "tc"):                        # a table in a cell is read once, as that cell's words
            if c >= WIDEST:
                break
            n, m = min(_number(tc, "gridSpan"), WIDEST - c), tc.find(W + "tcPr/" + W + "vMerge")
            above = over.get(c)
            if m is not None and m.get(W + "val") != "restart" and above and above["across"] == n:
                above["down"] += 1
                row += [None] * n
            else:
                cell = dict(text=_lines("\n".join(_para(p, "\n") for p in tc.iter(W + "p"))), across=n, down=1)
                row += [cell] + [None] * (n - 1)
                over = {k: v for k, v in over.items() if not c <= k < c + n}
                if m is not None:
                    over[c] = cell
            c += n
        out.append(row)
    wide = max(map(len, out), default=0)
    return [row + [BLANK] * (wide - len(row)) for row in out]


def _doc(z) -> list:
    """the paragraphs and tables of a Word file, in their order"""
    xml = z.open("word/document.xml").read(MOST_DOC + 1)
    head = xml[3:] if xml.startswith(b"\xef\xbb\xbf") else xml
    if len(xml) > MOST_DOC or not head.startswith(b"<") or b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise Refused(BAD_FILE)
    out = []

    def walk(e):
        if e.tag == W + "p":
            out.append(dict(text=_para(e)))
        elif e.tag == W + "tbl":
            out.append(dict(rows=_table(e)))
        else:
            for c in e:
                walk(c)
    walk(ET.fromstring(xml))
    return [b for b in out if (b["text"].strip() if "text" in b else any(c and c["text"] for row in b["rows"] for c in row))]


def blocks_of(filename, data) -> list:
    """the lines and tables of an Excel file (the first 30 cells of each row, at most 5,000 rows) or a Word file, as
    plan/docread.py gives them. Anything else, too big or damaged: Refused(BAD_FILE); an Excel file is Refused(LONG_FILE) as
    soon as its text passes 60,000 characters"""
    kind = _kind(filename, data)
    z = _zip(data, kind)
    try:
        return _book(z, data) if kind == ".xlsx" else _doc(z)
    except Refused:
        raise
    except Exception:
        raise Refused(BAD_FILE) from None


def text_of(filename, data) -> str:
    """the text of an Excel or Word file: a line for each paragraph and each row, its cells joined by tabs, blank ones left out;
    over 20,000 characters: Refused(LONG_LIST)"""
    out = []
    for b in blocks_of(filename, data):
        rows = [[b["text"]]] if "text" in b else [[" ".join(c["text"].split()) for c in row if c] for row in b["rows"]]
        out += [x for x in ("\t".join(row).rstrip("\t") for row in rows) if x.strip()]
    text = "\n".join(out)
    if len(text) > MOST_CHARS:
        raise Refused(LONG_LIST)
    return text


def _small(data) -> bool:
    """the first sheet's stored size is at most MOST_ROWS rows and OWN_COLS columns (an unrecorded size: walked)"""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(bytes(data)), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        rows, cols = ws.max_row, ws.max_column
        if rows is None or cols is None:
            rows = sum(1 for _ in itertools.islice(ws.iter_rows(max_col=COLS, values_only=True), MOST_ROWS + 1))
        return rows <= MOST_ROWS and (cols or 0) <= OWN_COLS
    finally:
        wb.close()


def _copy(rows) -> bytes:
    """a fresh workbook of these rows (row numbers kept): papers.read_paper_list reads it in full, so only what was read
    under the caps is given to it"""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    for i, row in rows:
        for j, v in enumerate(row, start=1):
            if v is not None:
                c = ws.cell(i, j, v)
                if isinstance(v, str):
                    c.data_type = "s"                           # a text that starts with "=" stays a text
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def own_layout(filename, data):
    """the rows of a list in the app's own layout (papers.HEADER), read without AI; None when the file is not in it (or its
    first sheet is over 5,000 rows or 60 columns). A file in the layout with a wrong row: Refused with papers' sentence"""
    if str(filename or "").strip().lower()[-5:] != ".xlsx":
        return None
    _zip(data, _kind(filename, data))
    try:
        if not _small(data):
            return None
        rows = [(i, row) for _, i, row in _rows(data, 1, len(_papers.HEADER))]
        if not rows or rows[0][0] != 1 or [_papers._cell(v) for v in rows[0][1]] != _papers.HEADER:
            return None
        got = _papers.read_paper_list(_copy(rows))
    except Refused:
        return None
    except ValueError as e:
        if str(e) == _papers.BAD_HEADER:
            return None
        raise Refused(str(e) if str(e).startswith("Row ") else BAD_FILE) from None
    except Exception:
        raise Refused(BAD_FILE) from None
    lines = [i for i, row in rows[1:] if any(_papers._cell(v) for v in row)]
    return [dict(line=n, level=p["level"], subject=p["subject"], paper=p["paper"], minutes=p["minutes"], date=p["date"],
                 start=p["start"], all=p["who"] == "level", subjects=[], together=p["together"]) for n, p in zip(lines, got)]


def pieces(text, lines=40) -> list:
    """the text in pieces of at most `lines` lines each, in order, every line kept (piece k starts at line k * lines + 1),
    trailing spaces off; [] for a blank text"""
    if not isinstance(text, str) or not isinstance(lines, int) or isinstance(lines, bool) or lines < 1:
        raise Refused(WRONG)
    if not text.strip():
        return []
    rows = [r.rstrip() for r in text.strip("\n").split("\n")]
    return ["\n".join(rows[i:i + lines]) for i in range(0, len(rows), lines)]


# ---------------------------------------------------------------- the rows a reader gives, against the timetable
def _key(t) -> str:
    """the words compared: no case, spaces or brackets, "&" and "and" left out"""
    t = re.sub(r"[()\[\]{}]", " ", str(t)).replace("&", " and ").casefold()
    return "".join(w for w in t.split() if w != "and")


def names_of(model, lv) -> dict:
    """{subject as the timetable writes it: its short name and setup codes} of the subjects with lessons at the level lv"""
    d = lambda x: x if isinstance(x, dict) else {}
    l = lambda x: x if isinstance(x, list) else []
    names = sorted({x["subject"] for x in l(model.get("lessons")) if isinstance(x, dict) and x.get("level") == lv
                    and isinstance(x.get("subject"), str) and x["subject"].strip()})
    codes = [x for x in l(d(model.get("setup")).get("subjects")) if isinstance(x, dict)]
    out = {}
    for s in names:
        words = [d(d(model.get("subjects")).get(s)).get("short")] + [x.get("code") for x in codes if x.get("subject") == s]
        out[s] = [w for w in words if isinstance(w, str) and w.strip()]
    return out


LEVEL = re.compile(r"(?<!\w)(?:secondary|sec\.?|s) *(?P<first>\d)(?P<on>[a-z]{0,2}(?![a-z\d]))(?P<more>(?: *(?:,|&|/|and\b|-|–|to\b) *(?:(?:secondary|sec\.?|s) *)?\d[a-z]{0,2}(?![\w:]|\.\d)(?! *(?:h|hrs?|hours?|mins?|minutes?|am|pm)\b))*)", re.I)
_MORE = re.compile(r"(,|&|/|and\b|-|–|to\b) *(?:(?:secondary|sec\.?|s) *)?(\d)", re.I)


def levels_in(text, levels) -> list:
    """the published levels a text names, in their order: "Sec 3", "Secondary 3", "S3", "Sec 3 & 4", "Sec 1-3", or as written"""
    by_digit = {}
    for lv in levels:
        m = re.fullmatch(r"(?:secondary|sec|s)\.? *(\d)", lv.strip(), re.I)
        if m:
            by_digit[int(m.group(1))] = lv
    got = set()
    for m in LEVEL.finditer(text):
        last = int(m.group("first"))
        some = {last}
        for how, d in _MORE.findall(m.group("more")):
            some |= set(range(last, int(d) + 1)) if how.lower() in ("-", "–", "to") else {int(d)}
            last = int(d)
        got |= {by_digit[d] for d in some if d in by_digit}
    for lv in levels:
        if lv not in by_digit.values() and re.search(r"(?<!\w)%s(?!\w)" % re.escape(lv), text, re.I):
            got.add(lv)
    return [lv for lv in levels if lv in got]


def _subjects(model, lv) -> dict:
    """{subject as the timetable writes it: its keys} of the subjects with lessons at the level lv"""
    return {s: {_key(w) for w in [s] + words if _key(w)} for s, words in names_of(model, lv).items()}


def _plain(written, subjects):
    """the one subject whose name, short name or code the words are; None when none, or more than one, is"""
    k = _key(written)
    full = [s for s in subjects if _key(s) == k]
    if len(full) == 1:
        return full[0]
    some = [s for s, keys in subjects.items() if k in keys]
    return some[0] if len(some) == 1 else None


class _Odd(Exception):
    """a row that cannot be read"""


def _text(v, blank_ok=False) -> str:
    if v is None and blank_ok:
        return ""
    if not isinstance(v, str) or len(v.strip()) > LONGEST or not (v.strip() or blank_ok):
        raise _Odd
    return v.strip()


def _paper(text) -> str:
    """a paper's name as the exam writes it: "2" and "P2" are "Paper 2", and a dash is no name"""
    if re.fullmatch(r"[-–—]+", text):
        return ""
    key = _papers.paper_key(text)
    return key.capitalize() if re.fullmatch(r"paper \d+", key) else text


def _time_of(e) -> tuple:
    return e["date"], e["start"], e["minutes"]


def _minutes(v, n):
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise _Odd
    m = v.strip() if isinstance(v, str) else v
    if isinstance(m, str) and re.fullmatch(r"\d{1,4}", m):
        m = int(m)
    if isinstance(m, float) and m.is_integer():
        m = int(m)
    if not isinstance(m, int) or m < 1:
        return None, f"Row {n}: {_short(v)} is not a length in minutes."
    return m, ""


def _when(v, read, what, n):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, ""
    if not isinstance(v, str):
        raise _Odd
    try:
        return read(v), ""
    except Refused:
        return None, f"Row {n}: {_short(v.strip())} is not a {what}."


def _level(text, levels):
    """the exam's level the words are, as it is written or as "Secondary 3" or "S3" for "Sec 3", else None"""
    bare = lambda t: "".join(_fold(t).split())
    level = next((x for x in levels if isinstance(x, str) and bare(x) == bare(text)), None)
    if level is None and re.fullmatch(r"(?:secondary|sec\.?|s) *\d", text, re.I):
        level = next(iter(levels_in(text, [x for x in levels if isinstance(x, str)])), None)
    return level


def _length(r, at, start):
    """(minutes or None, why): the length written, else from the start to the end when that is one"""
    minutes, why = r.get("minutes"), ""
    if minutes is not None and minutes != "":
        return _minutes(minutes, at)
    try:
        end = _time(r["end"]) if isinstance(r.get("end"), str) else None
    except Refused:
        end = None
    clock = lambda t: int(t[:2]) * 60 + int(t[3:])
    return (clock(end) - clock(start) if start and end and end > start else None), ""


def _row(r, at, model, levels):
    """(entries, "plain" or "other") of a row whose level, subject and paper are texts already, or (None, why); _Odd when a
    field is not of its kind"""
    level = _level(r["level"], levels)
    if level is None:
        return None, f"{r['level']} is not a level of this exam."
    subjects = _subjects(model, level)
    meant = r.get("subjects")
    if meant is not None and (not isinstance(meant, list) or not all(isinstance(x, str) for x in meant) or len(meant) > 20):
        raise _Odd
    plain = _plain(r["subject"], subjects)
    if plain:
        read_as = [plain]
    else:
        by_fold = {_fold(s): s for s in subjects}
        read_as = list(dict.fromkeys(by_fold.get(_fold(x)) for x in meant or []))
        if r.get("shared"):                                     # the reader named the subjects of more than one level
            read_as = [x for x in read_as if x]
        if not read_as or None in read_as:
            return None, f"{level} has no subject called {r['subject']}."
    date, why = _when(r.get("date"), _date, "date", at)
    start, why = (None, why) if why else _when(r.get("start"), _time, "time", at)
    minutes, short = _length(r, at, start)
    why = short or why
    if not why and start and not date:
        why = f"Row {at} has no date."
    if why:
        return None, why
    all_ = r.get("all", False)
    if not isinstance(all_, bool) and all_ is not None:
        raise _Odd
    together = _text(r.get("together"), blank_ok=True)
    if len(read_as) > 1:                                        # one line's papers are tied, never two lines'
        together = together or " ".join(x for x in (level, r["subject"], r["paper"]) if x)[:LONGEST].strip()
    return [dict(line=at, written=r["subject"], level=level, subject=s, paper=r["paper"], minutes=minutes, date=date, start=start,
                 who="level" if all_ else "groups", together=together) for s in read_as], "plain" if plain and not r.get("shared") else "other"


def _spread(rows, model, levels, spans) -> list:
    """the rows, one that is for several levels (its line's cell covers them, or its own words name them) as one for each level,
    tied by one Sits with name. Where a line's rows already name each of its levels, they are only tied"""
    known = list(dict.fromkeys(x for x in levels + list(model.get("levels") or []) if isinstance(x, str)))
    text = lambda r, k: r[k].strip() if isinstance(r, dict) and isinstance(r.get(k), str) else ""
    named = {}
    for r in rows:
        if isinstance(r, dict) and r.get("line") in spans and not isinstance(r["line"], bool):
            named.setdefault(r["line"], set()).update([_level(text(r, "level"), known)])
    out, done = [], set()
    for r in rows:
        line = r.get("line") if isinstance(r, dict) and isinstance(r.get("line"), int) and not isinstance(r.get("line"), bool) else None
        over = list(spans.get(line) or [])
        each = over and set(over) <= named[line]
        some = over or (levels_in(text(r, "level"), known) if _level(text(r, "level"), known) is None else [])
        if line is None or len(some) < 2:
            out.append(r)
            continue
        tie = " ".join(x for x in (" and ".join(some), text(r, "subject"), text(r, "paper")) if x)[:LONGEST].strip()
        for lv in [_level(text(r, "level"), known)] if each else some:
            key = (line, lv, _fold(text(r, "subject")), _fold(text(r, "paper")))
            if key not in done:
                done.add(key)
                out.append(dict(r, level=lv, together=tie, shared=True))
    return out


def _meant(rows, model, levels):
    """a function that gives a row with the subjects another row of its level has for the same words, when it has none of the
    timetable itself: a reader sees a piece at a time and may know "Sums (G3)" in one and not in the next. Words that were read in
    two ways are left"""
    known, words = {}, lambda r: (_level(r["level"], levels), _fold(r["subject"]))

    def own(r):
        if not isinstance(r, dict) or not all(isinstance(r.get(k), str) for k in ("level", "subject")) or not isinstance(r.get("subjects"), list):
            return None
        has = {_fold(s): s for s in _subjects(model, words(r)[0])} if words(r)[0] else {}
        got = [has.get(_fold(x)) for x in r["subjects"] if isinstance(x, str)]
        return tuple(dict.fromkeys(got)) if got and None not in got else ()
    for r in rows:
        if own(r):
            known.setdefault(words(r), set()).add(own(r))

    def fn(r):
        if own(r) == () and len(known.get(words(r)) or ()) == 1:
            return dict(r, subjects=list(next(iter(known[words(r)]))))
        return r
    return fn


def match(rows, model, levels, spans=None) -> dict:
    """rows (dicts of line, level, subject, paper, minutes, date, start, end, all, subjects and, from the app's own layout,
    together) -> dict(plain, other, lengths, unmatched): plain and other are entries for to_papers, each with the line and the
    words as written; lengths are entries that lack only a length, with plain=True when their words need no yes; unmatched are
    dict(line, level, subject, paper, why), line None when it cannot be read. spans: {line: [levels]} of the lines whose cell
    covers several levels. A row that repeats an earlier one's level, subject and paper is unmatched (the earlier one stays),
    with again=True when its time and length are the same too: such a row is only another room or group of that paper. An entry
    whose paper the document writes another way ("2" for "Paper 2") has that in wrote.
    At most MAX_PAPERS papers go in; a row past them is unmatched"""
    if not isinstance(rows, list) or not isinstance(levels, list):
        raise Refused(WRONG)
    model = model if isinstance(model, dict) else {}
    out, count, seen = dict(plain=[], other=[], lengths=[], unmatched=[]), 0, {}
    rows = _spread(rows, model, levels, spans or {})
    for r in map(_meant(rows, model, levels), rows):
        line = r.get("line") if isinstance(r, dict) else None
        at = line if isinstance(line, int) and not isinstance(line, bool) and line >= 1 else None
        try:
            if at is None:
                raise _Odd
            if r.get("level") == "" and _text(r.get("subject")):
                raise Refused(f"Row {at} has no level.")
            wrote = _text(r.get("paper"), blank_ok=True)
            r = dict(r, level=_text(r.get("level")), subject=_text(r.get("subject")), paper=_paper(wrote))
            got, how = _row(r, at, model, levels)
            if got and wrote and wrote != r["paper"]:
                got = [dict(e, wrote=wrote) for e in got]
        except Refused as e:
            got, how = None, str(e)
        except _Odd:
            got, how = None, f"Row {at} could not be read." if at else "A row could not be read."
        keys = [(e["level"], e["subject"], _papers.paper_key(e["paper"])) for e in got or []]
        twin = next((seen[k][0] for k in keys if k in seen), None)
        again = bool(keys) and all(k in seen and seen[k][1] == _time_of(e) for k, e in zip(keys, got))
        if twin is not None:
            got, how = None, f"Row {at} repeats row {twin}."
        elif got and count + len(got) > MAX_PAPERS:
            got, how = None, f"Row {at} is over {MAX_PAPERS} papers."
        if got:
            count += len(got)
            if got[0]["minutes"] is None:
                out["lengths"] += [dict(e, plain=how == "plain") for e in got]
            else:
                out[how] += got
            seen.update((k, (at, _time_of(e))) for k, e in zip(keys, got))
            continue
        words = {k: (r.get(k) if isinstance(r, dict) and isinstance(r.get(k), str) else "") for k in ("level", "subject", "paper")}
        out["unmatched"].append(dict(line=at, **{k: v[:LONGEST] for k, v in words.items()}, why=how, **(dict(again=True) if again else {})))
    return out


PUT = ("level", "subject", "paper", "minutes", "date", "start", "who", "together")


def fixed_first(entries, sched) -> tuple:
    """(go, ask): ask has the entries whose time is not the one that was fixed for that paper, each with over: [date, start], its
    time now; go has all entries, those without their date and start, so that the rest of the line still goes in"""
    have, go, ask = _finder(sched.get("papers") or []), [], []
    for e in entries:
        p = have(e)
        if p is not None and differs(sched, p, e["date"], e["start"]):
            ask.append(dict(e, over=[p.get("date") or None, p.get("start") or None]))
            e = dict(e, date=None, start=None)
        go.append(e)
    return go, ask


def to_papers(entries) -> list:
    """the rows steps' put_list takes, from entries of match's plain and other: who is "level" when the row says the whole level
    sits it, else None (put_list: groups for a new paper, kept for one that is there)"""
    if not isinstance(entries, list):
        raise Refused(WRONG)
    out = []
    for e in entries:
        if not isinstance(e, dict) or any(k not in e for k in PUT) or e["who"] not in ("level", "groups"):
            raise Refused(WRONG)
        out.append(dict({k: e[k] for k in PUT}, who="level" if e["who"] == "level" else None, **({"over": e["over"]} if "over" in e else {})))
    return out
