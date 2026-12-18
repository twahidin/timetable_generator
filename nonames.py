"""Take student names off setups, change ops, workbooks and databases, so no student's name is saved on the site.
A student is found by their school-made Student ID; the name stays in the school's own Google Sheet."""
import io
import json
import os
import pickle
import re
import sqlite3
import tempfile
import unicodedata
import urllib.parse
import zipfile
import zlib

import openpyxl

from ttgen.database import is_db, read_db
from ttgen.reader import read_template

NO_ID = "{n} students have no Student ID. Give every student their Student ID: it is how the site finds the name."
NEED_ID = "Give every student their Student ID: it is how the site finds the name."


def no_id_text(n):
    """NO_ID for n students, in the singular when n is 1"""
    return NO_ID.format(n=n) if n != 1 else NO_ID.format(n=1).replace("1 students have", "1 student has")


def strip_spec(spec):
    """remove `name` from every student of the setup, in place; how many had one"""
    n = 0
    for s in spec.get("students") or []:
        if isinstance(s, dict) and "name" in s: del s["name"]; n += 1
    return n


def strip_ops(ops):
    """a new list of the change ops with no student name: an add loses the name from a copy of its row, a set/merge of a student's name is dropped"""
    out = []
    for op in ops:
        if len(op) > 1 and op[1] == "students":
            if op[0] == "add" and len(op) > 2 and isinstance(op[2], dict) and "name" in op[2]:
                row = {k: v for k, v in op[2].items() if k != "name"}
                out.append([op[0], op[1], row] + list(op[3:])); continue
            if op[0] in ("set", "merge") and len(op) > 3 and op[3] == "name": continue
        out.append(op)
    return out


def no_id(spec):
    """how many student rows have no Student ID (a row that is not a dict counts as one)"""
    rows = spec.get("students") if isinstance(spec, dict) else None
    return sum(1 for s in rows or [] if not isinstance(s, dict) or not str(s.get("id") or "").strip())


def _pairs(students):
    """{id: name} for students whose name is filled and differs from their id"""
    out = {}
    for s in students or []:
        i, n = str((s or {}).get("id") or "").strip(), str((s or {}).get("name") or "").strip()
        if i and n and n != i: out[i] = n
    return out


def _scrub(text, pairs):
    """text with each "<id> <name>" turned into "<id>", longest names first. A bare name is never replaced: it could be a teacher's (a student "Tan", a teacher "Mr Tan")"""
    flat = [(i, n) for i, ns in pairs.items() for n in ([ns] if isinstance(ns, str) else ns)]   # a name, or a collection of names an ID has had
    for i, n in sorted(flat, key=lambda kv: -len(kv[1])): text = text.replace(f"{i} {n}", i)
    return text


def _walk(x, pairs):
    if isinstance(x, str): return _scrub(x, pairs)
    if isinstance(x, list): return [_walk(v, pairs) for v in x]
    if isinstance(x, dict): return {k: _walk(v, pairs) for k, v in x.items()}
    return x


def _name_columns(hdr):
    """the 1-based columns of a Students list sheet that hold a person's name: every heading that contains "name", any case (Name, Name (2027), Student Name, Full name,
    Chinese name ...). ttgen/template.py writes the headings Student ID, Name, Level, Class, Combination, Choice 1-3, Merit, Groups (codes) and Source: only "Name" has the
    word, so there is no exception to list"""
    return [i + 1 for i, h in enumerate(hdr) if "name" in h.lower()]


def _students_columns(ws):
    """(heading row, the reader's Name column, Student ID column, every name column) of a Students sheet, as ttgen/reader.py _table finds them for this sheet (no
    fallback is given for Students): the row of 1-8 whose first cell is "Student ID", else row 5; a header with a bracket, "Name (2027)", answers to "Name" when no
    column is called that. Every name column is _name_columns. No such column on a sheet with rows under its heading: ValueError"""
    hr = next((r for r in range(1, 9) if str(ws.cell(r, 1).value or "").strip() == "Student ID"), None) or 5
    hdr = [str(ws.cell(hr, c).value or "").strip() for c in range(1, ws.max_column + 1)]
    def find(word): return next((i + 1 for i, h in enumerate(hdr) if h == word), None) or next((i + 1 for i, h in enumerate(hdr) if " (" in h and h.split(" (")[0] == word), None)
    cols = _name_columns(hdr)
    if not cols and any(c.value not in (None, "") for row in ws.iter_rows(min_row=hr + 1) for c in row):
        raise ValueError("The Students sheet could not be read: its heading row is missing.")
    return hr, find("Name"), find("Student ID"), cols


def _is_timetable(wb):
    """a timetable workbook the exporter made: a Lessons sheet and no Settings sheet (the reader needs Settings for a setup, so a setup with a Lessons sheet added by hand is still a setup)"""
    return "Lessons" in wb.sheetnames and "Settings" not in wb.sheetnames


def _students_list(wb):
    """the Students sheet that is a student list, else None: no such sheet, or a timetable workbook (a Lessons sheet and no Settings sheet) whose Students sheet is the grid of
    student timetables, with no "Student ID" heading (the setup's own sheet is read as ttgen/reader.py reads it, so one that cannot be read still raises)"""
    if "Students" not in wb.sheetnames: return None
    ws = wb["Students"]
    if _is_timetable(wb) and not any(str(ws.cell(r, 1).value or "").strip() == "Student ID" for r in range(1, 9)): return None
    return ws


def workbook_students(path):
    """the rows of a workbook's Students sheet as [dict(id, name)] (trimmed text, "" when empty); [] when it has no Students sheet or no Name column"""
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = _students_list(wb)
    if ws is None: return []
    hr, col, idc, cols = _students_columns(ws)
    if not cols: return []
    out = []
    for r in range(hr + 1, ws.max_row + 1):
        i, n = (str(ws.cell(r, c).value if c and ws.cell(r, c).value is not None else "").strip() for c in (idc, col))
        if i or n: out.append(dict(id=i, name=n))
        for c in cols:   # another column of names (Student Name, Full name ...): each is a name to look for, though the reader never reads it
            x = str(ws.cell(r, c).value if ws.cell(r, c).value is not None else "").strip()
            if c != col and x: out.append(dict(id=i, name=x))
    return out


def _clean_timetable(wb, pairs, keep_list=False):
    """a timetable workbook the exporter made (a Lessons sheet, no Settings sheet) without student names: the Students grid sheet (its titles are the names) is taken out with its
    entries on Contents, and every "<id> <name>" in any other cell, sheet title, link, comment or defined name becomes "<id>". The site reads this workbook's
    Lessons, Rule report, Read me, Recess and Choices used sheets only. keep_list: its Students sheet is a list (not the grid), cleaned apart and kept. How many things changed"""
    n = 0
    if "Students" in wb.sheetnames and not keep_list: del wb["Students"]; n += 1
    for ws in wb.worksheets:
        if pairs and _scrub(ws.title, pairs) != ws.title: ws.title = _scrub(ws.title, pairs)[:31]; n += 1   # links to it are scrubbed the same way below
    for names in [wb.defined_names] + [ws.defined_names for ws in wb.worksheets]:
        for nm, d in list(names.items()):
            t = str(getattr(d, "attr_text", "") or "")
            if "Students" in t and not keep_list: del names[nm]; n += 1
            elif pairs and _scrub(t, pairs) != t: d.attr_text = _scrub(t, pairs); n += 1
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                link, v = c.hyperlink, c.value
                if link is not None and not keep_list and "Students" in f"{link.location or ''}{link.target or ''}":
                    c.value = None; c.hyperlink = None; n += 1; continue
                if isinstance(v, str) and ws.title == "Contents" and not keep_list and re.fullmatch(r"\s*Students \(\d+\)\s*", v): c.value = None; n += 1; continue
                if pairs:
                    if isinstance(v, str) and _scrub(v, pairs) != v: c.value = _scrub(v, pairs); n += 1
                    if link is not None:
                        for a in ("location", "target", "tooltip", "display"):
                            t = getattr(link, a, None)
                            if isinstance(t, str) and _scrub(t, pairs) != t: setattr(link, a, _scrub(t, pairs)); n += 1
                    if c.comment is not None and _scrub(c.comment.text or "", pairs) != (c.comment.text or ""): c.comment.text = _scrub(c.comment.text, pairs); n += 1
    return n


def clean_workbook(path, pairs=None):
    """take student names off a workbook and save in place; how many things changed (a workbook with none is not re-saved). A setup, or a Students list sheet in any
    workbook: every cell under a heading with "name" in it (_name_columns) is emptied. A timetable workbook the exporter made: also _clean_timetable, with pairs
    ({id: name}, see _pairs)"""
    wb = openpyxl.load_workbook(path, data_only=False)
    ws = _students_list(wb); n = 0
    if ws is not None:
        hr, _, _, cols = _students_columns(ws)
        for r in range(hr + 1, ws.max_row + 1):
            for col in cols:
                cell = ws.cell(r, col)
                if cell.value not in (None, ""): cell.value = None; n += 1
    if _is_timetable(wb): n += _clean_timetable(wb, pairs or {}, keep_list=ws is not None)
    if n: wb.save(path)
    return n


def clean_db(path):
    """in a timetable database, set every student's name to their ID and strip the stored setup; rows changed. Not such a database: ValueError"""
    try:
        con = sqlite3.connect(path)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            if not {"meta", "lessons"} <= tables: raise ValueError("That file is not a timetable database.")
            n = 0
            pairs = _pairs({"id": r[0], "name": r[1]} for r in con.execute("SELECT id, name FROM students")) if "students" in tables else {}
            meta = list(con.execute("SELECT key, value FROM meta"))
            for k, v in meta:
                if k == "setup" and v:
                    try: pairs.update({i: nm for i, nm in _pairs(json.loads(v).get("students")).items() if i not in pairs})
                    except (ValueError, AttributeError): pass
            changed = False
            for k, v in meta:
                if not isinstance(v, str) or not v: continue
                try: parsed = json.loads(v)
                except ValueError: parsed = None
                if k == "setup" and isinstance(parsed, dict):   # the setup only loses its students' names: never scrubbed as text
                    strip_spec(parsed); nv = json.dumps(parsed, default=str)
                elif isinstance(parsed, (dict, list, str)):
                    new = _walk(parsed, pairs)
                    nv = json.dumps(new, default=str) if new != parsed else v
                else:
                    nv = _scrub(v, pairs)
                if nv != v: con.execute("UPDATE meta SET value = ? WHERE key = ?", (nv, k)); changed = True
            if "students" in tables:
                n = con.execute("UPDATE students SET name = id WHERE name IS NOT id").rowcount
                changed = changed or n > 0
            con.commit()
            if changed: con.execute("VACUUM")   # so the removed text does not stay in free pages
            return n
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        raise ValueError("That file is not a timetable database.") from e


def clean_files(setup_path, timetable_path):
    """read the setup the files carry, refuse (ValueError) if a student has no ID, then clean each file in place by its kind. A file that cannot be read is a
    ValueError too ("Could not read the files: ..."); any other error is a fault and goes out as it is. A timetable workbook is cleaned of its Students grid and of "<id> <name>" text; every kept file is then checked (_check_kept): only what cleaning is meant to remove refuses"""
    specs = []
    try:
        if setup_path: specs.append(read_template(setup_path))
        if timetable_path and is_db(timetable_path):
            sp = read_db(timetable_path)[5]
            if sp: specs.append(sp)
    except OSError: raise
    except Exception as e: raise ValueError(f"Could not read the files: {e}") from e
    n = max((no_id(s) for s in specs), default=0)
    if n: raise ValueError(no_id_text(n))
    pairs = {}
    for sp in specs: pairs.update({i: nm for i, nm in _pairs(sp.get("students")).items() if i not in pairs})   # read before the names are taken off
    for p in (setup_path, timetable_path):
        if not p: continue
        try:
            if is_db(p): clean_db(p)
            else: clean_workbook(p, pairs)
        except (ValueError, OSError): raise   # an OSError goes out as it is: its text (a server path) never becomes a sentence for the browser
        except Exception as e: raise ValueError(f"Could not read the files: {e}") from e
    _check_kept(setup_path, timetable_path, pairs)


def _check_kept(setup_path, timetable_path, pairs):
    """refuse (ValueError, no name in the sentence) only what cleaning is meant to have removed: an "<id> <name>" phrase of a known student anywhere in a kept file,
    a name left under any "name" heading of a Students list sheet, or a Students grid sheet (no Student ID heading) left in a timetable workbook. A bare name elsewhere (a teacher's surname, a subject,
    a class code, template words) is not a student's name on disk and is never looked for"""
    left = ValueError("A student's name is still in an uploaded file after cleaning, so it was not kept. Take the names out of the file and upload it again.")
    words = Words([f"{i} {n}" for i, n in pairs.items()])
    for p in (setup_path, timetable_path):
        if not p: continue
        if words and words.holds_file(p): raise left
        if is_db(p): continue
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        try:
            if "Students" not in wb.sheetnames: continue
            rows = list(wb["Students"].iter_rows(values_only=True))
            listed = any(str(r[0] or "").strip() == "Student ID" for r in rows[:8] if r)   # a list has a Student ID heading in rows 1-8; the exporter's grid of timetables has none
            if _is_timetable(wb) and not listed: raise left   # a Students grid is never kept
            hr = next((k for k, r in enumerate(rows[:8]) if r and str(r[0] or "").strip() == "Student ID"), 4)   # as _students_columns: the row of 1-8 headed Student ID, else row 5
            if hr < len(rows):
                cols = [c - 1 for c in _name_columns([str(v or "").strip() for v in rows[hr]])]
                if any(len(r) > c and str(r[c] if r[c] is not None else "").strip() for c in cols for r in rows[hr + 1:]): raise left
        finally: wb.close()


def clean_model(model):
    """a published model: each student's name becomes their ID, the setups it holds lose student names; how many names were removed"""
    n = 0
    pairs = _pairs(model.get("students"))
    for s in model.get("students") or []:
        if s.get("name") != s.get("id"): s["name"] = s.get("id"); n += 1
    ch = model.get("checks")
    if pairs and isinstance(ch, dict) and isinstance(ch.get("problems"), (list, str)): ch["problems"] = _walk(ch["problems"], pairs)
    for k in ("setup", "checked_setup"):
        if model.get(k): n += strip_spec(model[k])
    return n


# ------------------------------------------------------------------------------------------------ looking for names in files
_TOK = re.compile(r"[^\W_]+")                  # a word in text: letters and digits


MAX_FILE = 512 * 2 ** 20     # a file bigger than this is not read: it is listed, to look at
MAX_MEMBER = 128 * 2 ** 20   # nor a zip member bigger than this
CHUNK = 32 * 2 ** 20         # a file or zip member bigger than this is read in parts of this size (its words only: a zip by its members, a database
                             # in place, a PDF or pickle above MAX_WHOLE is listed)
MAX_WHOLE = 128 * 2 ** 20
MAX_DEPTH = 4                # nor zips nested deeper


class _Plain(pickle.Unpickler):
    """a pickle of plain data only (dicts, lists, text, numbers: what the site pickles); any class is refused, so a file on the volume never runs code"""
    def find_class(self, module, name): raise pickle.UnpicklingError("only plain data is read")


class Words:
    """the words to look for, each matched as a whole: "Tan" is found in "Mr Tan" but not in "Tanaka". A word with no letter or digit is never looked for"""
    def __init__(self, words):
        ws = set()
        for w in {str(w).strip() for w in words or () if str(w or "").strip()}:   # each word as typed, composed (NFC) and decomposed (NFD), and as JSON writes it with \\u escapes
            for f in {w, unicodedata.normalize("NFC", w), unicodedata.normalize("NFD", w)}: ws |= {f, json.dumps(f)[1:-1]}
        self._s = self._index(ws, _TOK)
        self.longest = max((len(w) for w in ws), default=0)

    def __bool__(self): return bool(self._s)

    @staticmethod
    def _index(ws, tok):
        out = {}
        for w in ws:
            m = tok.search(w)
            if m: out.setdefault(m.group(), []).append((m.start(), w, bool(tok.fullmatch(w[-1:]))))
        return out

    @staticmethod
    def _find(data, tok, idx, lo=0, hi=None):
        """True when one of the indexed words is in data as a whole, starting at lo or after and before hi: each word in data (finditer: whole
        words) that is the first word of one is looked at, and the text after the word must not run on"""
        hi = len(data) if hi is None else hi
        for m in tok.finditer(data):
            for off, e, tail in idx.get(m.group(), ()):
                at = m.start() - off
                if lo <= at < hi and data.startswith(e, at) and not (tail and tok.match(data, at + len(e))): return True
        return False

    def text(self, s):
        return isinstance(s, str) and self._find(s, _TOK, self._s)

    def raw(self, data):
        """in bytes, as UTF-8 (what cannot be read as UTF-8 ends a word), or as UTF-16 of either order at either alignment"""
        return self._window(data, 0, len(data), 0)

    def _window(self, blob, lo, hi, s0):
        """True when a word starts in blob[lo:hi] (blob begins at s0 in its file): the bytes around that part are read too, so a word running over
        its edges, and what is before and after the word, are seen. Each part is cut where a character starts (for UTF-8: not on a continuation
        byte; for UTF-16: on the alignment), worked out from the position in the file, so two windows that meet cut at the same place"""
        def text(pieces):
            ts = [p.decode(enc, "replace") for p in pieces]
            return "".join(ts), len(ts[0]), len(ts[0]) + len(ts[1])
        def cut8(x):
            n = 0
            while x < len(blob) and n < 3 and 0x80 <= blob[x] <= 0xBF: x += 1; n += 1
            return x
        enc = "utf-8"
        a, b = cut8(lo), cut8(hi)
        t, l, h = text((blob[:a], blob[a:b], blob[b:]))
        if self._find(t, _TOK, self._s, l, h): return True
        if b"\x00" not in blob: return False
        for al in (0, 1):
            def even(x): return x + ((s0 + x - al) % 2)
            st, a, b = even(0), even(lo), even(hi)
            for enc in ("utf-16-le", "utf-16-be"):
                t, l, h = text((blob[st:max(st, a)], blob[max(st, a):b], blob[b:]))
                if self._find(t, _TOK, self._s, l, h): return True
        return False

    def raw_stream(self, f, chunk=None):
        """raw(), read from a file object in parts of chunk bytes (CHUNK) with the bytes either side of each part, so a big file is never held whole"""
        chunk = chunk or CHUNK
        ov = 4 * self.longest + 16      # more than a word and a character either side of it, in any of the encodings
        prev, start = b"", 0
        cur = f.read(chunk)
        while cur:
            nxt = f.read(chunk)
            if self._window(prev + cur + nxt[:ov], len(prev), len(prev) + len(cur), start - len(prev)): return True
            prev, start, cur = (prev + cur)[-ov:], start + len(cur), nxt
        return False

    def walk(self, x, seen=None):
        """True when a word is in any string, key or value of x"""
        seen = set() if seen is None else seen
        if isinstance(x, str): return self.text(x)
        if isinstance(x, bytes): return self.raw(x)
        if id(x) in seen: return False
        if isinstance(x, dict):
            seen.add(id(x)); return any(self.walk(k, seen) or self.walk(v, seen) for k, v in x.items())
        if isinstance(x, (list, tuple, set, frozenset)):
            seen.add(id(x)); return any(self.walk(v, seen) for v in x)
        return False

    def _sqlite(self, data):
        fd, p = tempfile.mkstemp(suffix=".sqlite"); os.close(fd)
        try:
            with open(p, "wb") as f: f.write(data)
            return self._sqlite_path(p)
        finally: os.remove(p)

    def _sqlite_path(self, p):
        """a sqlite file's table names and cells, opened read-only"""
        try:
            con = sqlite3.connect("file:" + urllib.parse.quote(os.path.abspath(p)) + "?mode=ro", uri=True)
            try:
                for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
                    if self.text(t): return True
                    for row in con.execute(f'SELECT * FROM "{t}"'):
                        if any(isinstance(v, str) and self.text(v) or isinstance(v, bytes) and self.raw(v) for v in row): return True
            finally: con.close()
        except sqlite3.DatabaseError: return False
        return False

    def _pdf(self, data):
        """the PDF's inflated (zlib) streams, and its hex strings <...> decoded. A literal string (...) is not parsed: it is caught by the raw-bytes
        check of holds_bytes. Content filtered through gzip, bz2, base64 or ASCII85 is not decoded: it is not seen"""
        for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
            body = m.group(1)
            for blob in (body, _inflate(body)):
                if blob and self.raw(blob): return True
        for m in re.finditer(rb"<([0-9A-Fa-f\s]{4,})>", data):
            try: b = bytes.fromhex(re.sub(rb"\s", b"", m.group(1)).decode())
            except ValueError: continue
            if self.raw(b): return True
        return False

    def _zip(self, z, depth):
        for info in z.infolist():
            if self.text(info.filename): return True
            if info.file_size > MAX_MEMBER or depth >= MAX_DEPTH: return True
            if info.file_size > CHUNK:      # its words, in parts; what it is inside is not opened: listed when it is a zip, a PDF or a pickle
                with z.open(info) as m:
                    head = m.read(16)
                    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06") or head[:5] == b"%PDF-" or head[:1] == b"\x80" or head.startswith(b"SQLite format 3"): return True
                with z.open(info) as m:
                    if self.raw_stream(m): return True
            elif self.holds_bytes(z.read(info), depth + 1): return True
        return False

    def holds_file(self, p):
        """holds_bytes for a file on disk; a big one (over CHUNK) is read in parts: a zip by its members, a database in place, a PDF or pickle up to
        MAX_WHOLE whole; over MAX_FILE, or a PDF or pickle over MAX_WHOLE, it is listed (True)"""
        size = os.path.getsize(p)
        if size > MAX_FILE: return True
        if size <= CHUNK:
            with open(p, "rb") as f: return self.holds_bytes(f.read())
        with open(p, "rb") as f:
            head = f.read(16); f.seek(0)
            if self.raw_stream(f): return True
        if head[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
            try:
                with zipfile.ZipFile(p) as z: return self._zip(z, 1)
            except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, zlib.error): return False
        if head.startswith(b"SQLite format 3"): return self._sqlite_path(p)
        if head[:5] == b"%PDF-" or head[:1] == b"\x80":
            if size > MAX_WHOLE: return True
            with open(p, "rb") as f: data = f.read()
            return self._pdf(data) if head[:5] == b"%PDF-" else self.holds_bytes(data)
        return False

    def holds_bytes(self, data, depth=0):
        """True when this blob holds a word, looking inside what it is: a zip (members' names and content, recursively), a sqlite file, a pickle
        of plain data, a PDF. A zip member too big to open, or zips nested too deep, count as holding one (a file to look at)"""
        if self.raw(data): return True
        if data[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    if self._zip(z, depth): return True
            except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, zlib.error): pass
        if data[:15] == b"SQLite format 3" and self._sqlite(data): return True
        if data[:1] == b"\x80":
            try:
                x = _Plain(io.BytesIO(data)).load()
                if self.walk(json.loads(json.dumps(x, default=str))) or self.text(json.dumps(x, default=str, ensure_ascii=False)): return True
            except Exception: pass
        if data[:5] == b"%PDF-" and self._pdf(data): return True
        return False


def _inflate(body):
    try: return zlib.decompress(body)
    except zlib.error:
        try: return zlib.decompressobj().decompress(body)
        except zlib.error: return b""


def holds(folder, words, skip=()):
    """the paths, relative to folder and sorted, of every file or folder that holds any of the words as a whole: in its own name or anywhere in what
    it holds (bytes as UTF-8 or UTF-16, zip members, sqlite cells, pickles, PDF streams). A word may be part of something that is not a student's
    name ("Tan" in "Mr Tan"): a hit is a file to look at. A file that cannot be read is listed too; one gone while looking is not. skip: absolute
    paths not looked at"""
    w = words if isinstance(words, Words) else Words(words)
    if not w: return []
    skip = {os.path.abspath(p) for p in skip}
    hits = []
    for dp, dns, fns in os.walk(folder):
        for n in dns:
            if w.text(n): hits.append(os.path.relpath(os.path.join(dp, n), folder))
        for n in fns:
            p = os.path.join(dp, n)
            if os.path.abspath(p) in skip: continue
            try: hit = w.text(n) or w.holds_file(p)
            except FileNotFoundError: continue
            except OSError: hit = True      # cannot be read: listed, to look at
            if hit: hits.append(os.path.relpath(p, folder))
    return sorted(hits)
