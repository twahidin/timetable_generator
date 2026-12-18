"""Take student names off setups, change ops, workbooks and databases, so no student's name is saved on the site.
A student is found by their school-made Student ID; the name stays in the school's own Google Sheet."""
import json
import sqlite3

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
    for i, n in sorted(pairs.items(), key=lambda kv: -len(kv[1])): text = text.replace(f"{i} {n}", i)
    return text


def _walk(x, pairs):
    if isinstance(x, str): return _scrub(x, pairs)
    if isinstance(x, list): return [_walk(v, pairs) for v in x]
    if isinstance(x, dict): return {k: _walk(v, pairs) for k, v in x.items()}
    return x


def clean_workbook(path):
    """empty every cell under the Name header of the Students sheet and save in place; how many were emptied (a workbook with none is not re-saved)"""
    wb = openpyxl.load_workbook(path, data_only=False)
    if "Students" not in wb.sheetnames: return 0
    ws = wb["Students"]
    # the heading row and the Name column as ttgen/reader.py _table finds them for this sheet (no fallback is given for Students): the row of 1-8 whose first cell is "Student ID", else row 5;
    # a header with a bracket, "Name (2027)", answers to "Name" when no column is called that
    hr = next((r for r in range(1, 9) if str(ws.cell(r, 1).value or "").strip() == "Student ID"), None) or 5
    hdr = [str(ws.cell(hr, c).value or "").strip() for c in range(1, ws.max_column + 1)]
    col = next((i + 1 for i, h in enumerate(hdr) if h == "Name"), None) or next((i + 1 for i, h in enumerate(hdr) if " (" in h and h.split(" (")[0] == "Name"), None)
    if col is None:
        if any(c.value not in (None, "") for row in ws.iter_rows(min_row=hr + 1) for c in row):
            raise ValueError("The Students sheet could not be read: its heading row is missing.")
        return 0
    n = 0
    for r in range(hr + 1, ws.max_row + 1):
        cell = ws.cell(r, col)
        if cell.value not in (None, ""): cell.value = None; n += 1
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
    ValueError too ("Could not read the files: ..."); any other error is a fault and goes out as it is. A timetable workbook (a Lessons sheet) is cleaned, not checked"""
    specs = []
    try:
        if setup_path: specs.append(read_template(setup_path))
        if timetable_path and is_db(timetable_path):
            sp = read_db(timetable_path)[5]
            if sp: specs.append(sp)
    except Exception as e: raise ValueError(f"Could not read the files: {e}") from e
    n = max((no_id(s) for s in specs), default=0)
    if n: raise ValueError(no_id_text(n))
    for p in (setup_path, timetable_path):
        if not p: continue
        try:
            if is_db(p): clean_db(p)
            else: clean_workbook(p)
        except ValueError: raise
        except Exception as e: raise ValueError(f"Could not read the files: {e}") from e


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
