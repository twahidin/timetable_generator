"""Outputs for a solved timetable, built from one model so they always agree:

  * one combined Excel workbook (class, teacher, room and student grids, lesson list, teacher load)
  * one searchable HTML page (works offline; search, filters, free teachers and rooms, student timetable builder)
  * PDFs: one page per class, teacher, room and student, as printable books with bookmarks and as single files

The model comes from the solver result in memory (model_from_result) or from the setup workbook plus a timetable
workbook whose Lessons sheet uses LESSON_HEADERS (model_from_files), so a timetable made another way exports too."""
import collections, copy, datetime, json, math, os, re, zipfile
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as CL
from openpyxl.comments import Comment
from openpyxl.worksheet.pagebreak import Break
from openpyxl.worksheet.merge import MergedCellRange
from .database import is_db, read_db, read_no_lunch, write_db
from .reader import read_template, derive
from . import choices, parents as _parents
from .report import LESSON_HEADERS, short_subject, clock
from .spec import filled_lessons, renamed_teachers, renamed, double_days, order_days, periods_by_day, resolve_row, trim_day, venue_parts, single_rooms, clean_name, clean_rooms, whole as _whole, _as_text
from .spec import _clock_min, staff_items, staff_rows, staff_people, staff_faults, staff_legend_line, staff_day_indexes, clock12
from .study import study_cells, study_line, study_rows, study_when

ENTIRE = "Entire Class"
BREAK = {"F": "Assembly", "R": "Recess", "U": "Lunch"}
# (tint for the lesson, accent for its border and swatch); one per department, in the order departments appear
PALETTE = [("DCEBFB", "2F6FB5"), ("FDE6D2", "C2610F"), ("DCF1E1", "2E8B4E"), ("F9DCE3", "B23A5A"), ("FBEFC6", "9A7A0A"),
           ("E7DFF7", "6A4FB3"), ("D3EFEE", "1F8380"), ("EEE2D7", "87573A"), ("E2E7EE", "4A5A70"), ("F7DDEF", "A0408A"),
           ("E5F2D0", "58841C"), ("D6ECF7", "1B76A0"), ("F3E3D3", "9C5B1E"), ("E0E4F8", "4453A8")]
EXT = ("FFF1CC", "B86E00")
LOOK = 3   # the number of the printouts' look; raise it when draw_page changes what a stored book shows, and the stored files are made again after the next start (3: class and student pages name teachers in full)
KINDS = ("classes", "teachers", "rooms", "students")


# ----------------------------------------------------------------------------------------------- names and labels
def abbrev(s):
    s = short_subject(str(s or ""))
    s = re.sub(r"Humanities \(Geography\)", "Hum Geog", s); s = re.sub(r"Humanities \(History\)", "Hum Hist", s)
    s = re.sub(r"^Geography\b", "Geog", s); s = re.sub(r"^History\b", "Hist", s)
    return s

def untagged(s):
    return re.sub(r"\s+(G[123]|Std|Fdn)$", "", abbrev(s))

def compact_classes(classes):
    cs = sorted(classes, key=lambda c: (len(c), c))
    if len(cs) <= 2: return ", ".join(cs)
    ms = [re.match(r"^(.*?)([A-Z])$", c) for c in cs]
    if all(ms) and len({x.group(1) for x in ms}) == 1:
        o = [ord(x.group(2)) for x in ms]
        if o == list(range(o[0], o[0] + len(o))): return f"{cs[0]}–{cs[-1]}"
    return ", ".join(cs)

def block_label(block, level):
    s = str(block or "")
    if level and s.lower().startswith(str(level).lower() + " "): s = s[len(str(level)) + 1:]
    return s

def student_label(s):
    """a student's label: the ID alone when the name is empty or the same, else "<id> <name>" (the skill's own files still carry real names)"""
    i, n = str(s.get("id") or "").strip(), str(s.get("name") or "").strip()
    return i if not n or n == i else f"{i} {n}"

def student_title_label(key, title):
    """student_label for a view's key and title"""
    return student_label(dict(id=key, name=title))

def safe_name(s):
    return re.sub(r'[\\/:*?"<>|]+', "-", str(s)).strip(" .") or "untitled"

def _week_day(name):
    parts = str(name).split()
    return (parts[0], parts[-1]) if len(parts) > 1 else (None, parts[0] if parts else "")


# ----------------------------------------------------------------------------------------------- the model
def _named(rows, key):
    """the rows of a setup list that have a name (as names_twice reads it): a nameless row has nothing to publish, as the workbook reader leaves it out"""
    return [r for r in rows if clean_name(_as_text(r.get(key) if isinstance(r, dict) else None))]

def _model(spec, days, lessons, notes=(), status=None, recess=None, no_lunch=()):
    """recess: {class: [[day, period, length]]}, each class's floating recess (in the recess windows, W on Day structure).
    no_lunch: (class, day) pairs, the days a class has no lunch: its lunch periods are lesson time then, in its own day (cgrid) alone"""
    clean_rooms(spec)   # room names clean, so the combined venues and the lessons' rooms agree
    spec = dict(spec, classes=_named(spec["classes"], "class"), teachers=_named(spec["teachers"], "name"), venues=_named(spec["venues"], "room"))   # nameless rows left out
    sc = spec["school"]; NP = int(sc["periods_per_day"]); ND = len(days); ds = spec["day_structure"]
    levels = [str(x) for x in sc["levels"]]
    keep = periods_by_day(sc, days)   # Settings 'Lessons end by (...)': later periods are no school on those days
    raw = {lv: [trim_day((ds.get(lv, {}).get(d) or "." * NP).ljust(NP, ".")[:NP], keep.get(d)) for d in days] for lv in levels}
    grid = {lv: [row.replace("W", "L") for row in rows] for lv, rows in raw.items()}   # a level's day: its recess windows are lesson time
    cgrid = {}   # a class's day where it has recess windows: its own recess placed
    for c in spec["classes"]:
        lv = str(c.get("level") or "")
        if any("W" in row for row in raw.get(lv, [])):
            spans = collections.defaultdict(list)
            for d, p, n in (recess or {}).get(str(c["class"]), []): spans[d].append((p, n))
            cgrid[str(c["class"])] = [resolve_row(row, spans[d]) for d, row in enumerate(raw[lv])]
    off = {}   # class -> the days it has no lunch, for the classes and days that are there
    for c in spec["classes"]:
        n, lv = str(c["class"]), str(c.get("level") or ""); ds_ = sorted({d for k, d in no_lunch if k == n and 0 <= d < ND})
        if ds_ and lv in grid:
            off[n] = ds_; rows = list(cgrid.get(n) or grid[lv])
            for d in ds_: rows[d] = rows[d].replace("U", "L")
            cgrid[n] = rows
    times = [[clock(sc, p), clock(sc, p + 1)] for p in range(NP)]
    classes = [dict(name=str(c["class"]), level=str(c.get("level") or ""), size=c.get("size") or "", home=c.get("home_room") or "", parents=_parents.names(c)) for c in spec["classes"]]   # names as the setup holds them
    seen = {c["name"] for c in classes}
    for L in lessons:
        for c in L["classes"]:
            if c not in seen: seen.add(c); classes.append(dict(name=c, level=L["level"], size="", home="", parents=[]))
    teachers = [dict(name=str(t["name"]), short=str(t.get("short") or t["name"]), dept=t.get("dept") or "", allowance=t.get("allowance") or "", other=t.get("other_duties") or "") for t in spec["teachers"]]
    seen = {t["name"] for t in teachers}
    for L in lessons:
        for t in L["teachers"]:
            if t not in seen: seen.add(t); teachers.append(dict(name=t, short=t, dept="", allowance="", other=""))
    parts = venue_parts(spec["venues"])   # combined venue -> its rooms
    seats = {clean_name(v["room"]): v.get("capacity") for v in spec["venues"]}
    def _cap(v):   # a combined venue holds its own number, else the sum of its rooms'
        n, own = clean_name(v["room"]), v.get("capacity") or ""
        if own or n not in parts: return own
        ns = [_whole(seats.get(r)) for r in parts[n]]   # the sum, only when every room's seats are known
        return sum(ns) if all(ns) else ""
    kinds = {clean_name(v["room"]): v.get("kind") or "classroom" for v in spec["venues"]}
    _kind = lambda v: kinds.get(parts[clean_name(v["room"])][0], "classroom") if clean_name(v["room"]) in parts else v.get("kind") or "classroom"   # a combined venue: its first room's kind (as the solver's Problem)
    rooms = [dict(name=str(v["room"]), kind=_kind(v), capacity=_cap(v), parts=list(parts.get(clean_name(v["room"]), [])),
                  equipment=[str(e).strip() for e in v.get("equipment") or [] if str(e).strip()], configuration=str(v.get("configuration") or "").strip()) for v in spec["venues"]]
    seen = {r["name"] for r in rooms}
    for L in lessons:
        if L["room"] and L["room"] not in seen: seen.add(L["room"]); rooms.append(dict(name=L["room"], kind="to be confirmed" if L["room"] == "TBC" else "other", capacity="", parts=[], equipment=[], configuration=""))
    used_rooms = {L["room"] for L in lessons if L["room"]}
    rooms = [r for r in rooms if r["name"] in used_rooms] + [r for r in rooms if r["name"] not in used_rooms]
    depts = []
    for s in spec["subjects"]:
        k = s.get("dept") or untagged(s["subject"])
        if k not in depts: depts.append(k)
    subjects = {}
    for s in spec["subjects"]:
        k = s.get("dept") or untagged(s["subject"])
        subjects[str(s["subject"])] = dict(short=abbrev(s["subject"]), dept=s.get("dept") or "", color=depts.index(k) % len(PALETTE))
    for L in lessons:
        if L["subject"] not in subjects:
            k = untagged(L["subject"])
            if k not in depts: depts.append(k)
            subjects[L["subject"]] = dict(short=abbrev(L["subject"]), dept="", color=depts.index(k) % len(PALETTE))
    students = [dict(id=str(s.get("id") or s.get("name")), name=str(s.get("name") or s.get("id")), cls=str(s.get("class") or ""),
                     level=str(s.get("level") or ""), groups=[str(g) for g in s.get("groups") or []]) for s in spec.get("students", [])]
    cap = {r["name"]: 1 for r in rooms}
    for r in spec.get("rules", []):
        if r.get("rule") == "At most N at once" and r.get("scope") == "Room" and r.get("target") in cap and r.get("number"):
            cap[r["target"]] = int(r["number"])
    for c, rs in parts.items(): cap.update({x: 1 for x in [c] + rs if x in cap})   # a combined venue and its rooms take one group at a time
    planned = {}
    for x in spec["lessons"]:
        if not x.get("periods") or not x.get("classes"): continue
        if x.get("code") == ENTIRE:
            for c in x["classes"]: planned[("C", c, x["subject"])] = planned.get(("C", c, x["subject"]), 0) + int(x["periods"])
        else: planned[("G", x["code"])] = int(x["periods"])
    m = dict(school=dict(name=sc.get("name") or "School", timetable=sc.get("timetable") or "Timetable", weeks=int(sc.get("weeks") or 1),
                         period_minutes=int(sc["period_minutes"]), start_time=str(sc["start_time"]), kind=sc.get("kind") or ""),
             days=list(days), NP=NP, ND=ND, times=times, grid=grid, raw_grid=raw, cgrid=cgrid, recess={c: [list(x) for x in v] for c, v in (recess or {}).items()},
             keep=keep, double=double_days(sc, days), levels=levels, classes=classes, parents_name=_parents.label(spec), teachers=teachers, rooms=rooms,
             subjects=subjects, lessons=lessons, students=students, room_cap=cap, room_parts=parts, planned=planned, notes=list(notes or []), status=status,
             generated=datetime.date.today().strftime("%d %b %Y"))
    if off: m["no_lunch"] = off   # only when a class has a day with no lunch: every other model is as it was
    m["setup"] = spec   # kept in the timetable database, so that file alone rebuilds every output
    m["class_ix"] = {c["name"]: c for c in classes}; m["teacher_ix"] = {t["name"]: t for t in teachers}; m["room_ix"] = {r["name"]: r for r in rooms}
    m["checks"] = check_model(m)
    return m

def _lesson_order(res):
    return sorted(res["lessons"], key=lambda x: (x["start"], x["unit"]["level"], x["unit"]["name"]))

def model_from_result(res):
    """the solver result after report.assign_rooms (write_timetable does that)"""
    P = res["problem"]; NP = P.NP; out = []
    for i, x in enumerate(_lesson_order(res), start=1):
        for r in x["part"]:
            out.append(dict(id=i, d=x["start"] // NP, p=x["start"] % NP, n=int(x["ln"]), level=str(r["level"]),
                            block=x["unit"]["name"] if x["unit"]["kind"] == "block" else "",
                            classes=[str(c) for c in (x["unit"]["classes"] if x["unit"]["kind"] == "class" else r["classes"])],
                            subject=str(r["subject"]), group=str(r["code"]), teachers=[str(t) for t in r["teachers"]],
                            room=str(x.get("rooms", {}).get(id(r), "") or ""), ext=bool(x["ext"]), rain=_rain(x, r)))
    recess = {c: [[q // NP, q % NP, n] for q, n in spans] for c, spans in (res.get("recess") or {}).items()}
    return _model(P.spec, P.days, out, notes=res.get("notes", []), status=res.get("status"), recess=recess)

def _rain(x, r):
    """the rain room(s) of this row's classes during PE (report.assign_rooms), 'TBC' when one could not be kept free"""
    rain = x.get("rain") or {}
    cls = x["unit"]["classes"] if x["unit"]["kind"] == "class" else r["classes"]
    got = [rain[c] for c in cls if c in rain]
    return "TBC" if any(h is None for h in got) else ", ".join(dict.fromkeys(got))

def _split_list(v):
    return [s.strip() for s in str(v or "").split(",") if s.strip()]

RESULTS = ("Met", "Partly", "Not met")   # what a rule report may say about each typed rule

def _result(v):
    """'MET', 'partly met', 'not met', 'yes', 'no', 'unmet'... -> Met / Partly / Not met; anything else -> ''"""
    s = str(v or "").strip().lower()
    if not s: return ""
    if s.startswith("part"): return "Partly"
    if s in ("not met", "no", "unmet", "not") or s.startswith("not "): return "Not met"
    if s in ("met", "yes", "y", "done", "kept"): return "Met"
    return ""

_REPORT_COLS = {   # a header cell answers to a column by one of these tests (lower-cased, trimmed)
    "no": lambda h: h in ("no", "no.", "#", "t", "number", "no. (t)") or h.startswith("no."),
    "strength": lambda h: h.startswith(("must", "strength", "prefer")),
    "applies": lambda h: h.startswith(("applies", "scope", "what it applies")),
    "rule": lambda h: h == "rule" or h.startswith(("typed rule", "rule (", "in words", "sentence")),
    "result": lambda h: h.startswith(("result", "met", "status", "outcome")),
    "how": lambda h: h.startswith(("how", "comment", "note", "why")),
}

def rule_report_rows(rows):
    """the rows of a Rule report as [{no, strength, applies, rule, result, how}]. The header is the first of the top rows
    with a Result (or How) cell, so a title above it is skipped; column names are matched loosely (No./#/T, Must /
    Prefer or Strength, Applies to, Rule or Typed rule, Result or Met?, How); a number written T1 reads as 1; blank
    rows are skipped"""
    rows = list(rows)
    def cells(row): return [str(h).strip().lower() if h is not None else "" for h in row]
    hi = next((i for i, row in enumerate(rows[:6]) if any(_REPORT_COLS["result"](h) or _REPORT_COLS["how"](h) for h in cells(row))), None)
    if hi is None: return []
    hdr = cells(rows[hi])
    ix = {k: next((i for i, h in enumerate(hdr) if h and test(h)), None) for k, test in _REPORT_COLS.items()}
    def g(row, k):
        i = ix.get(k); return row[i] if i is not None and i < len(row) else None
    out = []
    for row in rows[hi + 1:]:
        if not any(v not in (None, "") for v in row): continue
        no = g(row, "no")
        m = re.match(r"^\s*[Tt#]?\s*(\d+)", str(no)) if no not in (None, "") else None
        no = int(m.group(1)) if m else None
        out.append(dict(no=no, strength=str(g(row, "strength") or "").strip(), applies=str(g(row, "applies") or "").strip(), rule=str(g(row, "rule") or "").strip(),
                        result=_result(g(row, "result")), how=str(g(row, "how") or "").strip()))
    return out

def model_from_files(setup_path, timetable_path, spec=None, edit=None):
    """the export model from a setup workbook and a timetable: a workbook with a Lessons sheet (hand-over format), or a
    SQLite database (ttgen.database). A database written by write_db keeps the setup, so setup_path may then be None.
    spec: a setup to check against instead (copied; the file's own setup then only lends its configuration id).
    edit: edit(lessons, spec, days, no_lunch) -> lessons (no_lunch: a set of (class, day), changed in place), called on the lessons read from the file just before the model is made (the app's fixes)."""
    db = read_db(timetable_path) if is_db(timetable_path) else None
    spec_given = spec is not None
    names_now = renamed_teachers(spec) if spec_given else {}   # a teacher renamed on step 4: the file may still name them by an earlier name
    if spec is not None:
        own = read_template(setup_path) if setup_path else (db[5] if db else None)
        file_school = str((((own or {}).get("school") or {}).get("name")) or "").strip()
        spec = copy.deepcopy(spec); cid = ((own or {}).get("school") or {}).get("config_id")
        spec["lessons"] = filled_lessons(spec.get("lessons"))   # the editor's setup may hold rows not filled in yet: left out, as the workbook leaves them out
        if cid: spec.setdefault("school", {})["config_id"] = cid
    elif setup_path: spec = read_template(setup_path)
    elif db and db[5]: spec = db[5]
    else: raise ValueError("Send the setup workbook too: this timetable file does not hold the setup.")
    wbu = None if db else openpyxl.load_workbook(timetable_path, data_only=True, read_only=True)   # read-only: a solver's workbook has many merged cells and loads in seconds, not tens of seconds
    try:
        used = list(db[7]) if db else (choices.used_from_rows(wbu[choices.USED_SHEET].iter_rows(values_only=True)) if choices.USED_SHEET in wbu.sheetnames else [])
        k, choice_probs = choices.check_used(spec, used)
        setup, spec = spec, choices.apply_all(spec, k)   # the timetable is checked against the setup with the second choices it used
        derive(spec)
        sc = spec["school"]; NP = int(sc["periods_per_day"]); ds = spec["day_structure"]
        lv0 = next((lv for lv in sc["levels"] if lv in ds), None)
        if lv0 is None: raise ValueError("The setup workbook's Day structure is empty.")
        days = order_days(list(ds[lv0].keys())); dix = {d.lower(): i for i, d in enumerate(days)}   # calendar order: a setup saved from the browser holds its days alphabetically
        if db: wb = None; rows = iter([db[0]] + db[1])
        else:
            wb = wbu
            if "Lessons" not in wb.sheetnames: raise ValueError("The timetable workbook has no Lessons sheet.")
            rows = wb["Lessons"].iter_rows(values_only=True)
        hdr = [str(h).strip() if h is not None else "" for h in next(rows)]
        ix = {h.lower(): i for i, h in enumerate(hdr)}
        def g(row, *names):
            for n in names:
                i = ix.get(n.lower())
                if i is not None and i < len(row) and row[i] not in (None, ""): return row[i]
            return None
        out, ids, bad = [], {}, []
        for k, row in enumerate(rows, start=2):
            if not any(v not in (None, "") for v in row): continue
            day = str(g(row, "Day") or "").strip(); p = g(row, "Start period")
            if day.lower() not in dix or p is None: bad.append(k); continue
            p = int(p); n = g(row, "Periods")
            n = int(n) if n is not None else int(g(row, "End period") or p) - p + 1
            subject = str(g(row, "Subject") or ""); group = str(g(row, "Group") or ENTIRE); block = str(g(row, "Block") or "")
            lid = g(row, "Lesson ID")
            if lid is None: lid = ids.setdefault((dix[day.lower()], p, n, block or f"{group}|{g(row, 'Classes')}"), len(ids) + 1)
            out.append(dict(**({"note": str(g(row, "Note")).strip()} if g(row, "Note") else {}), id=int(lid), d=dix[day.lower()], p=p, n=n, level=str(g(row, "Level") or ""), block=block,
                            classes=_split_list(g(row, "Classes")), subject=subject, group=group, teachers=_split_list(g(row, "Teachers")),
                            room=clean_name(g(row, "Room")), ext=str(g(row, "After school") or "").strip().lower() in ("yes", "y", "true", "1", "x"),
                            rain=", ".join(clean_name(h) for h in _split_list(g(row, "Rain room")))))   # room names as the setup's (cleaned): "Lab 1 " is Lab 1
        notes, status = (list(db[2]), db[3]) if db else ([], None)
        report = list(db[6]) if db else []
        if wb and "Rule report" in wb.sheetnames: report = rule_report_rows(wb["Rule report"].iter_rows(values_only=True))
        if wb and "Read me" in wb.sheetnames:
            sect = None
            for (v,) in wb["Read me"].iter_rows(min_col=1, max_col=1, values_only=True):
                if v is None: continue
                v = str(v)
                if v in ("Checks", "After-school lessons", "Compromises", "Rules checked after solving", "Notes", "How to read", "Contents"): sect = v; continue
                if "Solver status:" in v: status = v.split("Solver status:")[-1].strip(" .")
                if sect in ("Notes", "Rules checked after solving"): notes.append(v)
        if bad: notes.append(f"{len(bad)} rows on the Lessons sheet were skipped (unknown day or no start period): rows {', '.join(map(str, bad[:10]))}.")
        recess = collections.defaultdict(list)   # the Recess sheet: each class's floating recess
        for c, v in (db[4] if db else {}).items():
            for day, p, n in v:
                if str(day).lower() in dix: recess[c].append([dix[str(day).lower()], int(p), int(n)])
        if wb and "Recess" in wb.sheetnames:
            rows = wb["Recess"].iter_rows(values_only=True); h = {str(v).strip().lower(): i for i, v in enumerate(next(rows, ())) if v is not None}
            for row in rows:
                c, day, p, n = (row[h[k]] if k in h and h[k] < len(row) else None for k in ("class", "day", "start period", "periods"))
                if c not in (None, "") and str(day or "").lower() in dix and p is not None: recess[str(c)].append([dix[str(day).lower()], int(p), int(n or 1)])
        no_lunch = {(c, dix[d.lower()]) for c, d in (read_no_lunch(timetable_path) if db else []) if d.lower() in dix}
        if wb and "No lunch" in wb.sheetnames:
            for row in list(wb["No lunch"].iter_rows(values_only=True))[1:]:
                if len(row) >= 2 and row[0] not in (None, "") and str(row[1] or "").lower() in dix: no_lunch.add((str(row[0]), dix[str(row[1]).lower()]))
    finally:
        if wbu is not None: wbu.close()
    if names_now:
        for x in out: x["teachers"] = renamed(x["teachers"], names_now)
    if edit: out = edit(out, spec, days, no_lunch)
    m = _model(spec, days, out, notes=notes, status=status, recess=recess, no_lunch=no_lunch); m["rule_report"] = report
    m["file_school"] = file_school if spec_given else str((setup.get("school") or {}).get("name") or "").strip()
    m["setup"] = setup; m["checked_setup"] = spec; m["choices_used"] = used; m["choice_problems"] = choice_probs   # the database keeps the setup as downloaded
    if choice_probs: m["checks"]["problems"] = list(m["checks"]["problems"]) + choice_probs
    m["checks"]["ok"] = not m["checks"]["problems"]
    return m


# ----------------------------------------------------------------------------------------------- independent checks
def _for_student(x, cls):
    """is lesson x for a student of class cls who has its group: not when the class left it (a special timetable's 'left'), nor
    when it is a special lesson for other classes. Main lessons have neither: always yes for them"""
    return cls not in x.get("left", ()) and (not x.get("special") or cls in x["classes"])

def lunch_free(m, classes, d, q):
    """whether period q of day d, a lunch of a level's day, is lesson time for all these classes: at least one has no lunch that day, and each other one
    has no lunch then either, or lesson time in its own level's day"""
    off = m.get("no_lunch") or {}
    if not any(d in off.get(c, ()) for c in classes): return False
    own = lambda c: (m["grid"].get(m["class_ix"].get(c, {}).get("level")) or [])
    return all(d in off.get(c, ()) or (len(own(c)) > d and own(c)[d][q] in "LA") for c in classes)

def check_model(m):
    NP, L = m["NP"], m["lessons"]; days = m["days"]; probs = []; place = {}   # place: a lesson-time or room line -> its places in order (the row's first class, its day, period, id and row; one per line of that text), for the Fix the timetable button
    where = lambda d, q: f"{days[d]} period {q} ({m['times'][q][0]})"
    tb = collections.defaultdict(set)
    for x in L:
        for t in x["teachers"]:
            for q in range(x["p"], x["p"] + x["n"]): tb[(t, x["d"], q)].add(x["id"])
    def spans(keys):
        """(who, d, q) -> [(who, d, 'Odd Mon 10.30-11.30', first period)] with consecutive periods joined"""
        by = collections.defaultdict(list)
        for w, d, q in keys: by[(w, d)].append(q)
        out = []
        for (w, d), qs in sorted(by.items()):
            qs = sorted(set(qs)); a = prev = qs[0]
            for q in qs[1:] + [None]:
                if q is not None and q == prev + 1: prev = q; continue
                out.append((w, d, f"{days[d]} {m['times'][a][0]}-{m['times'][prev][1]} (periods {a}-{prev})" if prev > a else where(d, a), a))
                if q is not None: a = prev = q
        return out
    ok_days = m.get("double") or ()   # Settings 'Teachers may take two lessons at once on': said, and not a mistake, on those days
    probs += [f"Teacher double-booked: {t} on {w}." for t, d, w, _ in spans({k for k, v in tb.items() if len(v) > 1 and k[1] not in ok_days})]
    probs += [f"Teacher in two lessons (allowed that day): {t} on {w}." for t, d, w, _ in spans({k for k, v in tb.items() if len(v) > 1 and k[1] in ok_days})]
    rb = collections.Counter(); parts = m.get("room_parts") or {}   # a lesson in a combined venue stands in each of its single rooms
    for x in L:
        if x["room"] and x["room"] != "TBC":
            for sr in single_rooms(x["room"], parts):
                for q in range(x["p"], x["p"] + x["n"]): rb[(sr, x["d"], q)] += 1
    for r, d, w, a in spans({k for k, n in rb.items() if n > m["room_cap"].get(k[0], 1)}):
        stands = [x for x in L if x["room"] and x["room"] != "TBC" and r in single_rooms(x["room"], parts) and x["d"] == d and x["p"] <= a < x["p"] + x["n"]]   # the lessons standing on that single room in the line's first period
        via = next((x["room"] for x in stands if x["room"] != r), None)
        text = f"Room over capacity: {r} on {w} (holds {m['room_cap'].get(r, 1)} at once" + (f"; in use as part of {via})." if via else ")."); probs.append(text)
        x = next((x for x in stands if x["classes"]), None)
        if x: place.setdefault(text, []).append(dict(cls=x["classes"][0], day=days[d], period=x["p"], id=x["id"], row=x["group"]))
    rain = collections.Counter((s, x["d"], q) for x in L for h in _split_list(x.get("rain")) if h != "TBC" for s in single_rooms(h, parts) for q in range(x["p"], x["p"] + x["n"]))   # home rooms kept for PE in rain (a combined venue: each of its rooms), each use counted (one a class)
    probs += [f"Rain room in use: {r} on {w} is the home room of a class at PE, but a lesson is in it." for r, d, w, _ in spans({k for k in rain if rb[k]})][:30]   # the words are the warning's key on step 8 (clash:{text}): kept, so answered warnings stay answered
    probs += [f"Wet-weather room used twice: {r} on {w} is the wet-weather room of two classes at PE." for r, d, w, _ in spans({k for k, n in rain.items() if n > 1})][:30]   # a wet-weather use shares a room with nothing
    probs += [f"No rain room: {', '.join(x['classes'])} {x['subject']} on {m['days'][x['d']]} period {x['p']} (the home room is in use)." for x in L if x.get("rain") == "TBC"][:30]
    occ = collections.defaultdict(lambda: collections.defaultdict(set)); whole = collections.defaultdict(set)
    for x in L:
        for c in x["classes"]:
            for q in range(x["p"], x["p"] + x["n"]):
                occ[c][(x["d"], q)].add(x["id"])
                if x["group"] == ENTIRE: whole[(c, x["d"], q)].add(x["id"])
    side = 0; ccl = set()
    for c, slots in occ.items():
        for (d, q), ids in slots.items():
            if len(ids) > 1:
                if whole.get((c, d, q)): ccl.add((c, d, q))
                else: side += 1
    probs += [f"Class clash: {c} on {w}." for c, d, w, _ in spans(ccl)]
    def put(x, text):
        probs.append(text)
        if x["classes"]: place.setdefault(text, []).append(dict(cls=x["classes"][0], day=days[x["d"]], period=x["p"], id=x["id"], row=x["group"]))
    for x in L:
        lv = x["level"] if x["level"] in m["grid"] else m["class_ix"].get((x["classes"] or [""])[0], {}).get("level")
        k = m.get("keep", {}).get(m["days"][x["d"]])
        if k is not None and x["p"] + x["n"] > k:   # Settings 'Lessons end by': runs past the time for its day
            put(x, f"{x['subject']} {x['group']} ends after {m['times'][min(k, m['NP'] - 1)][0]} on {where(x['d'], x['p'])} (Settings: Lessons end by)."); continue
        if x.get("special"): continue   # a special timetable's lesson may be on a usual recess or lunch: specials.overlay lays it only where one may go
        if lv in m["grid"] and any(m["grid"][lv][x["d"]][q] not in "LA" and not (m["grid"][lv][x["d"]][q] == "U" and lunch_free(m, x["classes"], x["d"], q)) for q in range(x["p"], min(m["NP"], x["p"] + x["n"]))):
            put(x, f"{x['subject']} {x['group']} sits in a break or outside the day on {where(x['d'], x['p'])}.")
        elif any(m["cgrid"][c][x["d"]][q] == "R" for c in x["classes"] if c in m["cgrid"] for q in range(x["p"], min(m["NP"], x["p"] + x["n"]))):
            put(x, f"{x['subject']} {x['group']} sits in a class's recess on {where(x['d'], x['p'])}.")
    placed = collections.Counter(); seen = set()
    for x in L:
        if x["group"] == ENTIRE:
            for c in x["classes"]:
                k = (x["id"], c)
                if k not in seen: seen.add(k); placed[("C", c, x["subject"])] += x["n"]
        else:
            k = (x["id"], x["group"])
            if k not in seen: seen.add(k); placed[("G", x["group"])] += x["n"]
    for k, want in m["planned"].items():
        if placed.get(k, 0) != want:
            what = f"{k[2]} for {k[1]}" if k[0] == "C" else f"group {k[1]}"
            probs.append(f"{what}: {placed.get(k, 0)} periods timetabled, {want} planned.")
    by_group = collections.defaultdict(set); whole_pos = collections.defaultdict(set); narrow = collections.defaultdict(list)   # narrow: group lessons not for every class's students (_for_student); only a special timetable's week has them
    for x in L:
        pos = {(x["d"], q) for q in range(x["p"], x["p"] + x["n"])}
        if x["group"] == ENTIRE:
            for c in x["classes"]: whole_pos[c] |= pos
        elif x.get("left") or x.get("special"): narrow[x["group"]].append((x, pos))
        else: by_group[x["group"]] |= pos
    sclash, unknown = [], collections.Counter()
    for s in m["students"]:
        seen_q = collections.Counter(whole_pos.get(s["cls"], ()))
        for gc in s["groups"]:
            if gc in narrow: seen_q.update(by_group.get(gc, set()).union(*(pos for x, pos in narrow[gc] if _for_student(x, s["cls"]))))
            elif gc in by_group: seen_q.update(by_group[gc])
            else: unknown[gc] += 1
        if any(v > 1 for v in seen_q.values()): sclash.append(s)
    if sclash: probs.append(f"{len(sclash)} students have two lessons at the same time, e.g. {', '.join(s['id'] for s in sclash[:5])}.")
    if unknown: probs.append(f"Students list group codes that have no lessons: {', '.join(sorted(unknown)[:12])}.")
    lids = collections.OrderedDict()
    for x in L:
        if x["ext"]: lids.setdefault(x["id"], []).append(x)
    after = []
    for lid, xs in lids.items():
        x = xs[0]; who = ", ".join(sorted({y["group"] if y["group"] != ENTIRE else ", ".join(y["classes"]) for y in xs}))
        after.append(f"{days[x['d']]} {m['times'][x['p']][0]}-{m['times'][x['p'] + x['n'] - 1][1]}: {x['block'] or x['subject']} ({who})")
    return dict(problems=probs, where=place, after_school=after, side_by_side=side, lessons=len({x["id"] for x in L}), rows=len(L),
                students=len(m["students"]), ok=not probs)


# ----------------------------------------------------------------------------------------------- views (one per class, teacher, room, student)
def _codes_for(m, levels):
    levels = [lv for lv in dict.fromkeys(levels) if lv in m["grid"]]
    if not levels: return None
    out = []
    for d in range(m["ND"]):
        row = []
        for p in range(m["NP"]):
            cs = {m["grid"][lv][d][p] for lv in levels}
            row.append(cs.pop() if len(cs) == 1 else "L" if cs & set("LA") else ("R" if "R" in cs else sorted(cs)[0]))
        out.append("".join(row))
    return out

def _lesson_time(codes, rows):
    """codes with the periods of the special lessons among rows as lesson time: a teacher's or room's page draws no usual recess over one"""
    for x in rows if codes else ():
        if x.get("special"): codes[x["d"]] = "".join("L" if x["p"] <= q < x["p"] + x["n"] else ch for q, ch in enumerate(codes[x["d"]]))
    return codes

def _by_id(rows):
    g = collections.OrderedDict()
    for x in rows: g.setdefault(x["id"], []).append(x)
    return g

def _common(vals):
    c = collections.Counter(v for v in vals if v)
    return ", ".join(v for v, _ in c.most_common(2)) if c else ""

def _tshort(m, names):
    return ", ".join(m["teacher_ix"].get(t, {}).get("short") or t for t in names)

def _color(m, subject):
    return m["subjects"].get(subject, {}).get("color", 0)

def _room_line(x):
    """a lesson's room as a timetable cell shows it, with the rain room of a PE lesson: 'Field (rain B2-3)'"""
    return f"{x['room']} (rain {x['rain']})" if x.get("rain") else x["room"]

def _parents_text(m, c):
    """'Form teachers: A, B' for a class that has some, else ''; read with .get, a model published before Class Parents has neither key"""
    ps = (m["class_ix"].get(c) or {}).get("parents") or []
    return f"{m.get('parents_name') or 'Form teachers'}: {', '.join(ps)}" if ps else ""

EXTRA_LINES = 6   # the most lines a room's equipment and configuration take on its printed timetable; form teachers are never cut
def _parents_block(v):
    """the PDF's second line (form teachers, or a room's equipment and configuration), wrapped to the subtitle's width so no item is ever cut: [] when the view has none"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    R, _ = _fonts(); lines, cur = [], ""
    own = v.get("parents_line")
    segs = re.split(r"(?<=, )|(?<= · )", own or v.get("extra_line") or "")   # break between names or items, never inside one; the separator stays on the line it closes
    for seg in [x for x in segs if x]:
        t = cur + seg
        if cur and stringWidth(t.rstrip(), R, 8.6) > 420: lines.append(cur.rstrip()); cur = seg
        else: cur = t
    out = lines + [cur] if cur else []
    if not own and len(out) > EXTRA_LINES:   # a room's notes take at most this many printed lines (each one moves the grid down); the web page and the Excel file hold them all
        out = out[:EXTRA_LINES]; last = out[-1].rstrip(" ,·")
        while stringWidth(last + " …", R, 8.6) > 420 and ", " in last: last = last[:last.rindex(", ")]
        out[-1] = last + " …"
    return out

def _noted(xs, lines):
    """a lesson box's lines with the lesson's note first (Snack Break): the first line is the one a small box keeps"""
    return list(dict.fromkeys(x["note"] for x in xs if x.get("note"))) + [l for l in lines if l]

def _study_boxes(m, mine, named):
    """(the boxes, their legend entries) for one timetable; mine = [(a study cell, the free groups it is for)], none meaning the whole class.
    Never counted. One legend line for each row, with its groups over all its days; named: the box itself lists the groups"""
    cells, by_row = [], {}
    for c, groups in mine:
        cells.append(dict(d=c["d"], p=c["p"], n=c["n"], title=c["name"], lines=[", ".join(groups)] if named and groups else [], color=None, ext=False, id=None, study=True,
                          m0=c["m0"], m1=c["m1"], time=f"{c['t0']}–{c['t1']}", start=c["t0"]))
        by_row.setdefault(c["row"], {}).update(dict.fromkeys(groups))
    rows = study_rows(m["setup"]) if by_row else []
    return cells, [dict(color=None, label="", text=study_line(rows[i], list(gs)), study=True) for i, gs in sorted(by_row.items())]

def _own_study(m, cls, groups, lessons, study=None):
    """[(study cell, the student's own groups it is for)] for a student of class cls: it is for the whole class or one of their groups, and none of
    their own lessons (lessons) overlaps it"""
    out = []
    for c in study_cells(m) if study is None else study:
        free = c["who"].get(cls)
        if free is None or any(x["d"] == c["d"] and x["p"] < c["p"] + c["n"] and x["p"] + x["n"] > c["p"] for x in lessons): continue
        own = [g for g in free if g in groups]
        if own or not free: out.append((c, own))
    return out

def _student_note(m):
    """the note under students' timetables (the app's Settings), for a class's or a student's view; {} when there is none"""
    return dict(note=m["student_note"]) if m.get("student_note") else {}

def class_view(m, c, study=None):
    """study: study_cells(m) when the caller has them already (all_views); so for student_view"""
    info = m["class_ix"][c]; rows = [x for x in m["lessons"] if c in x["classes"]]
    bgroups = collections.defaultdict(set)
    for x in rows:
        if x["block"]: bgroups[x["block"]].add(x["group"])
    cells, used = [], set()
    for lid, xs in _by_id(rows).items():
        x0 = xs[0]; used |= {(x0["d"], q) for q in range(x0["p"], x0["p"] + x0["n"])}
        if len(xs) == 1 and x0["group"] == ENTIRE:
            title, lines = abbrev(x0["subject"]), [_room_line(x0), ", ".join(x0["teachers"])]   # students and parents read a class's timetable: teachers in full, after the room so a long name is what gets cut
        elif x0["block"]:
            groups = {x["group"] for x in xs}
            if groups < bgroups[x0["block"]]:
                subs = list(dict.fromkeys(abbrev(x["subject"]) for x in xs))
                title = (" · ".join(subs) + " only") if len(subs) <= 2 else f"{block_label(x0['block'], info['level'])}: {len(groups)} of {len(bgroups[x0['block']])} groups"
                lines = [", ".join(sorted(groups))]
            else:
                subs = list(dict.fromkeys(untagged(x["subject"]) for x in xs))
                summary = " · ".join(subs) if len(subs) > 1 else " · ".join(dict.fromkeys(abbrev(x["subject"]).replace(subs[0], "").strip() or subs[0] for x in xs))
                title, lines = block_label(x0["block"], info["level"]) or summary, [summary, f"{len(xs)} groups"]
        else:
            title, lines = abbrev(x0["subject"]), [x0["group"], _room_line(x0), ", ".join(x0["teachers"])]
        cells.append(dict(d=x0["d"], p=x0["p"], n=x0["n"], title=title, lines=_noted(xs, lines), color=_color(m, x0["subject"]),
                          ext=any(x["ext"] for x in xs), id=lid))
    legend = []; per = collections.Counter(); ent = collections.OrderedDict()
    for lid, xs in _by_id(rows).items():
        for x in xs:
            k = (x["block"], x["group"], x["subject"]) if x["group"] != ENTIRE else ("", ENTIRE, x["subject"])
            if (lid, k) in per: continue
            per[(lid, k)] = 1; e = ent.setdefault(k, dict(x=x, periods=0, rooms=[], teachers=x["teachers"])); e["periods"] += x["n"]; e["rooms"].append(x["room"])
    blocks = collections.OrderedDict()
    for k, e in ent.items():
        x = e["x"]
        if k[1] == ENTIRE:
            legend.append(dict(color=_color(m, x["subject"]), label=abbrev(x["subject"]),
                               text=f"{x['subject']} · {', '.join(e['teachers']) or 'teacher to be named'} · {_common(e['rooms']) or '-'} · {e['periods']} periods"))
        else: blocks.setdefault(x["block"] or x["group"], []).append(e)
    for b, es in blocks.items():
        x = es[0]["x"]
        parts = [f"{abbrev(e['x']['subject'])} {e['x']['group']} ({', '.join(e['teachers'])}, {_common(e['rooms']) or '-'})" for e in es]
        legend.append(dict(color=_color(m, x["subject"]), label=block_label(b, info["level"]) or abbrev(x["subject"]),
                           text=f"{max(e['periods'] for e in es)} periods · " + "; ".join(parts)))
    more = _study_boxes(m, [(s, s["who"][c]) for s in (study_cells(m) if study is None else study) if c in s["who"]], True)
    cells += more[0]; legend += more[1]
    nper = len(used)
    stats = [(info["level"], "level"), (str(info["size"] or "-"), "students"), (info["home"] or "-", "home room"), (str(nper), "periods a cycle")]
    sub = f"{info['level']} · {info['size']} students · home room {info['home'] or '-'}"; pl = _parents_text(m, c)
    return _look(m, dict(kind="classes", key=c, kicker="Class", title=f"Class {c}", subtitle=sub + (f" · {pl}" if pl else ""), pdf_subtitle=sub, parents_line=pl, stats=stats, codes=m["cgrid"].get(c) or _codes_for(m, [info["level"]]),
                cells=cells, legend=legend, legend_title="Subjects, teachers and rooms", group=info["level"], **_student_note(m)), f"{info['level']} · home room {info['home'] or '-'}")

def staff_cells(m, teacher=None):
    """the teacher-only periods as they fall on the model's days, from the setup kept in the model: one dict per item and per day,
    dict(teacher, d, p, n, name, place, t0, t1, before, after, key, m0, m1); m0 and m1 are the box's own start and end in minutes after midnight (not cut: the published page and the printout draw it at its real times); p, n, before and after are by periods (step 8's board and the Excel file stay on the grid); p is None and n 0 for a period with no box (wholly outside the periods).
    teacher=None gives everyone's. A model with no setup (an old publish) has none."""
    setup = m.get("setup") if isinstance(m, dict) else None
    if not isinstance(setup, dict): return []
    out = []
    for it in staff_items(setup):
        if teacher is not None and it["teacher"] != teacher: continue
        per = it["periods"]
        for d in staff_day_indexes(m["days"], it):
            out.append(dict(teacher=it["teacher"], d=d, p=per[0] if per else None, n=per[1] - per[0] + 1 if per else 0, name=it["name"], place=it["place"],
                            t0=clock12(it["times"][0]), t1=clock12(it["times"][1]), before=it["before"], after=it["after"], key=it["id"],
                            m0=it["minutes"][0] if per else None, m1=it["minutes"][1] if per else None))
    return out

def staff_lines(m, teacher):
    """the legend line of each teacher-only period the teacher is in (each row once, in the list's order)"""
    setup = m.get("setup") if isinstance(m, dict) else None
    if not isinstance(setup, dict): return []
    return [staff_legend_line(r) for r in staff_rows(setup) if not any(h for h, _ in staff_faults(setup, r)) and teacher in staff_people(setup, r)]

def teacher_view(m, t):
    info = m["teacher_ix"][t]; rows = [x for x in m["lessons"] if t in x["teachers"]]
    cells, per_day = [], collections.Counter(); ent = collections.OrderedDict(); total = 0; ext = 0
    for lid, xs in _by_id(rows).items():
        x0 = xs[0]; who = ", ".join(dict.fromkeys(x["group"] if x["group"] != ENTIRE else ", ".join(x["classes"]) for x in xs))
        cls = sorted({c for x in xs for c in x["classes"]})
        lines = [who if x0["group"] == ENTIRE else f"{who} ({compact_classes(cls)})", ", ".join(dict.fromkeys(_room_line(x) for x in xs if x["room"]))]
        cells.append(dict(d=x0["d"], p=x0["p"], n=x0["n"], title=" + ".join(dict.fromkeys(abbrev(x["subject"]) for x in xs)), lines=_noted(xs, lines),
                          color=_color(m, x0["subject"]), ext=any(x["ext"] for x in xs), id=lid))
        total += x0["n"]; per_day[x0["d"]] += x0["n"]; ext += x0["n"] if x0["ext"] else 0
        for x in xs:
            k = (x["subject"], x["group"] if x["group"] != ENTIRE else ", ".join(x["classes"]))
            e = ent.setdefault(k, dict(x=x, periods=0, rooms=[])); e["periods"] += x["n"]; e["rooms"].append(x["room"])
    legend = []
    for (s, who), e in ent.items():
        x = e["x"]; extra = f" ({compact_classes(x['classes'])})" if x["group"] != ENTIRE else ""
        legend.append(dict(color=_color(m, s), label=abbrev(s), text=f"{who}{extra} · {e['periods']} periods · {_common(e['rooms']) or '-'}"))
    for c in staff_cells(m, t):   # teacher-only periods: a box (never counted) where it overlaps the periods, and a legend line after the teaching entries
        if c["p"] is not None:
            cells.append(dict(d=c["d"], p=c["p"], n=c["n"], title=c["name"], lines=[c["place"]] if c["place"] else [], color=None, ext=False, id=None, staff=True,
                              m0=c["m0"], m1=c["m1"], time=f"{c['t0']}–{c['t1']}", start=c["t0"]))
    for line in staff_lines(m, t): legend.append(dict(color=None, label="", text=line, staff=True))
    busiest = max(per_day.values()) if per_day else 0
    stats = [(str(total), "periods a cycle"), (str(info.get("allowance") or "-"), "allowance"), (str(busiest), "most in a day"), (str(len(per_day)), "days teaching")]
    own = " · ".join(x for x in (f"Department {info['dept']}" if info["dept"] else "", f"short name {info['short']}" if info["short"] != t else "") if x)
    sub = " · ".join(x for x in (own, f"{ext} after-school periods" if ext else "") if x)
    lv = [x["level"] for x in rows]; mine = [c["name"] for c in m["classes"] if t in (c.get("parents") or [])]
    pl = f"{m.get('parents_name') or 'Form teachers'} of {', '.join(mine)}" if mine else ""
    return _look(m, dict(kind="teachers", key=t, kicker="Teacher", title=t, subtitle=((sub or "Teacher") + f" · {pl}") if pl else (sub or "Teacher"), pdf_subtitle=sub or "Teacher", parents_line=pl, stats=stats, codes=_lesson_time(_codes_for(m, lv), rows), cells=cells,
                legend=legend, legend_title="Teaching", group=info["dept"] or "Other"), own or "Teacher")

def room_view(m, r):
    info = m["room_ix"][r]; parts = m.get("room_parts") or {}; rows = [x for x in m["lessons"] if x["room"] == r or r in single_rooms(x["room"], parts)]   # a lesson in a combined venue is in each of its rooms
    cells, ent, used = [], collections.OrderedDict(), set()
    for lid, xs in _by_id(rows).items():
        x0 = xs[0]; used |= {(x0["d"], q) for q in range(x0["p"], x0["p"] + x0["n"])}
        who = ", ".join(dict.fromkeys(x["group"] if x["group"] != ENTIRE else ", ".join(x["classes"]) for x in xs))
        cells.append(dict(d=x0["d"], p=x0["p"], n=x0["n"], title=" + ".join(dict.fromkeys(abbrev(x["subject"]) for x in xs)),
                          lines=_noted(xs, [who, _tshort(m, list(dict.fromkeys(t for x in xs for t in x["teachers"])))] + ([f"with {', '.join(o for o in parts[x0['room']] if o != r)}, as {x0['room']}"] if x0["room"] != r else [])), color=_color(m, x0["subject"]),
                          ext=any(x["ext"] for x in xs), id=lid))
        for x in xs:
            k = (x["subject"], x["group"] if x["group"] != ENTIRE else ", ".join(x["classes"]))
            e = ent.setdefault(k, dict(x=x, periods=0)); e["periods"] += x["n"]
    legend = [dict(color=_color(m, s), label=abbrev(s), text=f"{who} · {_tshort(m, e['x']['teachers'])} · {e['periods']} periods") for (s, who), e in ent.items()]
    lv = [x["level"] for x in rows]; codes = _lesson_time(_codes_for(m, lv), rows)
    open_ = sum(ch in "L" for row in (codes or []) for ch in row) or 1
    stats = [(info["kind"], "kind"), (str(m["room_cap"].get(r, 1)), "groups at once"), (str(len(used)), "periods used"), (f"{round(100 * len(used) / open_)}%", "of lesson time")]
    plain = f"{info['kind'].capitalize()}" + (f" · holds {info['capacity']}" if info["capacity"] else "")
    eq, cf = ", ".join(info.get("equipment") or []), info.get("configuration") or ""   # read with .get: a model published before this has neither
    more = " · ".join(x for x in (f"Equipment: {eq}" if eq else "", f"Configuration: {cf}" if cf else "") if x)
    made = f" · made of {' + '.join(info['parts'])}" if info.get("parts") else ""   # a combined venue says which rooms it is made of
    return _look(m, dict(kind="rooms", key=r, kicker="Room", title=r, subtitle=plain + (f" · {more}" if more else "") + made, pdf_subtitle=plain + made, extra_line=more,
                stats=stats, codes=codes, cells=cells, legend=legend, legend_title="Used by", group=info["kind"]), plain + made)

def student_rows(m, cls, groups):
    """a student's lessons: their class's whole-class lessons and their groups' lessons, each only when it is for their class (_for_student)"""
    gs = set(groups)
    return [x for x in m["lessons"] if ((x["group"] == ENTIRE and cls in x["classes"]) or (x["group"] != ENTIRE and x["group"] in gs)) and _for_student(x, cls)]

def student_view(m, s, study=None):
    rows = student_rows(m, s["cls"], s["groups"]); cells, ent, used = [], collections.OrderedDict(), set()
    for lid, xs in _by_id(rows).items():
        x0 = xs[0]; used |= {(x0["d"], q) for q in range(x0["p"], x0["p"] + x0["n"])}
        cells.append(dict(d=x0["d"], p=x0["p"], n=x0["n"], title=" + ".join(dict.fromkeys(abbrev(x["subject"]) for x in xs)),
                          lines=_noted(xs, [_room_line(x0), ", ".join(x0["teachers"])]), color=_color(m, x0["subject"]), ext=any(x["ext"] for x in xs), id=lid))   # teachers in full, after the room, as on a class's timetable
        for x in xs:
            e = ent.setdefault(x["subject"], dict(x=x, periods=0, rooms=[])); e["periods"] += x["n"]; e["rooms"].append(x["room"])
    legend = [dict(color=_color(m, s_), label=abbrev(s_), text=f"{s_} · {e['x']['group'] if e['x']['group'] != ENTIRE else 'with the class'} · "
                                                             f"{', '.join(e['x']['teachers']) or '-'} · {_common(e['rooms']) or '-'} · {e['periods']} periods")
              for s_, e in ent.items()]
    more = _study_boxes(m, _own_study(m, s["cls"], s["groups"], rows, study), False); cells += more[0]; legend += more[1]
    lv = m["class_ix"].get(s["cls"], {}).get("level") or s["level"]; pl = _parents_text(m, s["cls"])
    stats = [(s["cls"], "class"), (lv, "level"), (str(len(s["groups"])), "groups"), (str(len(used)), "periods a cycle")]
    return _look(m, dict(kind="students", key=s["id"], kicker="Student", title=s["name"], subtitle=f"{s['id']} · Class {s['cls']} · {lv}" + (f" · {pl}" if pl else ""), pdf_subtitle=f"{s['id']} · Class {s['cls']} · {lv}", parents_line=pl,
                stats=stats, codes=m["cgrid"].get(s["cls"]) or _codes_for(m, [lv]), cells=cells, legend=legend, legend_title="Subjects, teachers and rooms", group=s["cls"], **_student_note(m)), f"{s['id']} · Class {s['cls']} · {lv}")

def all_views(m, kind):
    if kind == "classes":
        study = study_cells(m)   # once for the whole book
        for c in m["classes"]:
            if any(c["name"] in x["classes"] for x in m["lessons"]): yield class_view(m, c["name"], study)
    elif kind == "teachers":
        busy = {t for x in m["lessons"] for t in x["teachers"]}
        for t in sorted(m["teachers"], key=lambda t: (str(t["dept"]).lower(), t["name"].lower())):
            if t["name"] in busy: yield teacher_view(m, t["name"])
    elif kind == "rooms":
        parts = m.get("room_parts") or {}; busy = {r for x in m["lessons"] for r in [x["room"], *single_rooms(x["room"], parts)]}   # a room of a combined venue has a page though no lesson names it
        for r in m["rooms"]:
            if r["name"] in busy: yield room_view(m, r["name"])
    elif kind == "students":
        order = {c["name"]: i for i, c in enumerate(m["classes"])}; study = study_cells(m)
        for s in sorted(m["students"], key=lambda s: (order.get(s["cls"], 999), s["id"])): yield student_view(m, s, study)


# ----------------------------------------------------------------------------------------------- PDF
_FONTS = None
def _fonts():
    global _FONTS
    if _FONTS: return _FONTS
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    try:
        pdfmetrics.registerFont(TTFont("Carlito", os.path.join(here, "Carlito-Regular.ttf")))
        pdfmetrics.registerFont(TTFont("Carlito-Bold", os.path.join(here, "Carlito-Bold.ttf")))
        _FONTS = ("Carlito", "Carlito-Bold")
    except Exception:
        _FONTS = ("Helvetica", "Helvetica-Bold")
    return _FONTS

def _hex(c):
    from reportlab.lib.colors import HexColor
    return HexColor("#" + c)

INK, SUB, MUTED, LINE, FAINT = "1B2330", "4A5566", "7A8494", "E3E7EC", "F6F7F9"
STAFF_BOX, STAFF_LINE = "FFFFFF", "5B6677"   # a teacher-only period: white with a dark outline, unlike any subject
STUDY_BOX, STUDY_LINE = "F4F6F8", "8A94A3"   # a study period: light grey with a dashed outline

def _fit(text, font, size, maxw, minsize=5.0):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    s = size
    while s > minsize and stringWidth(text, font, s) > maxw: s -= 0.25
    if stringWidth(text, font, s) <= maxw: return text, s
    while text and stringWidth(text + "…", font, s) > maxw: text = text[:-1]
    return (text + "…") if text else "", s

def _wrap(text, font, size, width, first_width=None):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    words, lines, cur = str(text).split(" "), [], ""
    w = first_width if first_width is not None else width
    for wd in words:
        t = (cur + " " + wd).strip()
        if stringWidth(t, font, size) <= w or not cur: cur = t
        else: lines.append(cur); cur = wd; w = width
    if cur: lines.append(cur)
    return lines

# ----------------------------------------------------------------------------------------------- the printout's clock sums and words
def _mins(m, p):
    """minutes after midnight at the start of period p (p = NP is the end of the day)"""
    h, mi = map(int, str(m["school"]["start_time"]).split(":")[:2])
    return h * 60 + mi + p * int(m["school"]["period_minutes"])

def _clk(t):
    """minutes after midnight as the school writes a time: 780 is "1.00" """
    return f"{(t // 60 - 1) % 12 + 1}.{t % 60:02d}"

def _plain(text):
    """a legend entry without its count of periods"""
    return re.sub(r"^\d+ periods · ", "", re.sub(r" · \d+ periods(?= · |$)", "", text))

def _look(m, v, print_subtitle):
    """what the printout reads besides the Excel file's keys: each cell's start and end in minutes, the plain subtitle, each legend entry without its periods"""
    NP = m["NP"]
    for c in v["cells"]:
        if c.get("m0") is not None: c["a"], c["b"] = c["m0"], c["m1"]   # a teacher-only or study period is placed by its own minutes, its real start to its real end
        else: c["a"] = _mins(m, max(0, min(NP - 1, int(c["p"])))); c["b"] = _mins(m, max(1, min(NP, math.ceil(c["p"] + c["n"]))))
    v["print_subtitle"] = print_subtitle
    for e in v["legend"]: e["plain"] = _plain(e["text"])
    return v

def _bands(m, v, d):
    """the runs of assembly, recess and lunch on day d as (start, end, name) in minutes, kept only when a cell of the view that day starts at or after the run's end"""
    codes = v.get("codes") or []; row = codes[d] if d < len(codes) else None   # a missing row has no bands
    out = []; NP = min(m["NP"], len(row or "")); p = 0                         # a short row has none past its end
    while row and p < NP:
        q = p
        while q + 1 < NP and row[q + 1] == row[p]: q += 1
        if row[p] in BREAK:
            a, b = _mins(m, p), _mins(m, q + 1)
            if any(c["d"] == d and c["a"] >= b for c in v["cells"]): out.append((a, b, BREAK[row[p]]))
        p = q + 1
    return out

def _span(m, v):
    """the page's length in minutes: the earliest start of a cell or kept band to the latest end of a cell, over all days; None when there is nothing to draw"""
    if not v["cells"]: return None
    a0 = min(c["a"] for c in v["cells"]); b1 = max(c["b"] for c in v["cells"])
    for d in range(m["ND"]):
        for a, _, _ in _bands(m, v, d): a0 = min(a0, a)
    return a0, b1

def _hours(a0, b1):
    """a mark for each whole hour in a0..b1: "8 am" first, then "9", "12 noon", "1 pm", "2" """
    out = []; h = -(-a0 // 60)
    while h * 60 <= b1:
        n = (h + 11) % 12 + 1
        out.append((h * 60, f"{n} noon" if h == 12 else f"{n} pm" if h == 13 else f"{n} {'am' if h < 12 else 'pm'}" if not out else str(n))); h += 1
    return out

def _box_lines(cell, w, h):
    """the lines a lesson box w wide and h tall (points) draws, top to bottom, as (text, font, size, colour): the time, the title, the detail"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    R, B = _fonts(); full = cell.get("time") or f"{_clk(cell['a'])}–{_clk(cell['b'])}"; start = cell.get("start") or _clk(cell["a"]); room = h - 3   # a teacher-only period brings its own time words and its own start
    detail = " · ".join(cell["lines"]); title = cell["title"]
    def time_at(sz): return full if stringWidth(full, B, sz) <= w - 5.5 else start
    def shrink(with_detail):
        """the largest scale from 1.0 down to 0.9 at which the lines fit the box's height, else None"""
        f = 1.0
        while True:
            if (6.2 + 7.4 + (6.3 if with_detail else 0)) * f * 1.16 <= room: return f
            if f <= 0.9 + 1e-9: return None
            f = max(0.9, f - 0.02)
    f = shrink(bool(detail))
    if f:
        t, ti, de = 6.2 * f, 7.4 * f, 6.3 * f
        return [(time_at(t), B, t, SUB), (title, B, ti, INK)] + ([(detail, R, de, MUTED)] if detail else [])
    f = shrink(False)   # two lines fit: the time and the title share the first when the width allows, so the detail (which class, which room) stays
    if f:
        t, ti = 6.2 * f, 7.4 * f
        if detail and stringWidth(f"{full} {title}", B, ti) <= w - 5.5:
            return [(f"{full} {title}", B, ti, INK), (detail, R, min(6.3 * f, room / 1.16 - ti), MUTED)]
        return [(time_at(t), B, t, SUB), (title, B, ti, INK)]   # else the detail goes: time over title
    ti = 7.4 * 0.9; cut = title   # one line: the start time whole, then as much of the title as fits, cut with "…"
    if stringWidth(f"{start} {cut}", B, ti) <= w - 5.5: return [(f"{start} {cut}", B, ti, INK)]
    while cut and stringWidth(f"{start} {cut}…", B, ti) > w - 5.5: cut = cut[:-1]
    if cut.strip(): return [(f"{start} {cut.rstrip()}…", B, ti, INK)]
    while ti > 4.4 and stringWidth(start, B, ti) > w - 5.5: ti -= 0.25   # only the time: smaller if it must be, never cut
    return [(start, B, ti, INK)]

def _lanes(cells):
    """cells that overlap in time share the row height"""
    out = {}
    for d in {c["d"] for c in cells}:
        cs = sorted((c for c in cells if c["d"] == d), key=lambda c: (c["a"], -c["b"]))
        cluster, end = [], -1
        def flush(cl):
            lanes = []
            for c in cl:
                for i, e in enumerate(lanes):
                    if e <= c["a"]: lanes[i] = c["b"]; out[id(c)] = [i, 0]; break
                else: lanes.append(c["b"]); out[id(c)] = [len(lanes) - 1, 0]
            for c in cl: out[id(c)][1] = len(lanes)
        for c in cs:
            if cluster and c["a"] >= end: flush(cluster); cluster, end = [], -1
            cluster.append(c); end = max(end, c["b"])
        if cluster: flush(cluster)
    return out

def _legend_layout(v, R, B, width, max_h=150):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    ents = v["legend"]; lay = None
    for size in (6.6, 6.2, 5.8, 5.4):
        lh = size * 1.28; ncol = 3 if len(ents) > 4 else 2
        cw = (width - (ncol - 1) * 14) / ncol
        items = []
        for e in ents:
            lw = stringWidth(e["label"], B, size) + 4
            lines = _wrap(e.get("plain", e["text"]), R, size, cw - 9, first_width=cw - 9 - lw)
            items.append((e, lw, lines, len(lines) * lh + 1.6))
        def pack(limit):
            cols, acc = [[]], 0
            for it in items:
                if cols[-1] and acc + it[3] > limit: cols.append([]); acc = 0
                cols[-1].append(it); acc += it[3]
            return cols
        limit = max([it[3] for it in items] + [sum(it[3] for it in items) / ncol])
        while len(pack(limit)) > ncol: limit += lh / 2
        cols = pack(limit); h = max(sum(it[3] for it in c) for c in cols) if items else 0
        lay = dict(size=size, lh=lh, cw=cw, cols=cols, h=h + 14, dropped=0)
        if h + 14 <= max_h: return lay
    # still too tall at the smallest size: keep what fits and say how many more there are
    room = max_h - 14 - lay["lh"]; kept, n = [], 0
    for c in lay["cols"]:
        acc, cc = 0, []
        for it in c:
            if acc + it[3] > room: n += 1; continue
            cc.append(it); acc += it[3]
        kept.append(cc)
    lay.update(cols=kept, h=max_h, dropped=n)
    return lay

def _stripes(c, x, y, w, h):
    """a break band: a pale fill with thin diagonal lines, clipped to the band"""
    from reportlab.pdfgen.pathobject import PDFPathObject
    c.saveState()
    p = PDFPathObject(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(_hex("F3F5F8")); c.rect(x, y, w, h, stroke=0, fill=1)
    c.setStrokeColor(_hex("DDE2E8")); c.setLineWidth(0.5)
    i = -h
    while i < w: c.line(x + i, y, x + i + h, y + h); i += 4.5
    c.restoreState()

def draw_page(c, m, v, page=None):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfbase.pdfmetrics import stringWidth
    R, B = _fonts(); W, H = landscape(A4); M = 26; NP, ND = m["NP"], m["ND"]; sc = m["school"]
    # header
    c.setFillColor(_hex(MUTED)); c.setFont(B, 7)
    c.drawString(M, H - 26, f"{sc['name'].upper()}  ·  {sc['timetable'].upper()}")
    c.setFont(R, 7); c.drawRightString(W - M, H - 26, f"Generated {m['generated']}")
    kick = v["kicker"].upper(); kw = stringWidth(kick, B, 6.6) + 10
    c.setFillColor(_hex("26364A")); c.roundRect(M, H - 52, kw, 13, 3, stroke=0, fill=1)
    c.setFillColor(_hex("FFFFFF")); c.setFont(B, 6.6); c.drawString(M + 5, H - 47.5, kick)
    title, ts = _fit(v["title"], B, 19, 420, 12)
    c.setFillColor(_hex(INK)); c.setFont(B, ts); c.drawString(M + kw + 8, H - 51.5, title)
    c.setFillColor(_hex(SUB)); c.setFont(R, 8.6); c.drawString(M, H - 66, _fit(v.get("print_subtitle", v.get("pdf_subtitle", v["subtitle"])), R, 8.6, 420)[0])
    pb = _parents_block(v); xtra = 10.5 * len(pb)   # the form teachers: their own lines under the subtitle, the grid moves down by what they need
    for i, ln in enumerate(pb): c.drawString(M, H - 76 - 10.5 * i + 0.5, ln)
    c.setStrokeColor(_hex(LINE)); c.setLineWidth(0.8); c.line(M, H - 74 - xtra, W - M, H - 74 - xtra)
    # legend size decides the grid height (rows never shorter than min_rh); an hour row (hr high) sits above each week
    weeks = max(1, sc["weeks"]); per_week = ND // weeks
    foot = 20; gtop = H - 84 - xtra; hr = 14; wcol = 13 if sc["weeks"] > 1 else 0; dcol = 30
    min_rh = 27 if ND > 6 else 40
    ns = 7.4; nlh = ns * 1.28; nw = stringWidth("Note:", B, ns) + 4   # the note under the legend: whole, so the legend gets what is left
    note = _wrap(v["note"], R, ns, W - 2 * M, first_width=W - 2 * M - nw) if v.get("note") else []
    note_h = len(note) * nlh + 6 if note else 0
    min_rh -= min(1.6, note_h / ND)   # one line of note comes off the day rows, which still hold their three lines, not off the legend's type
    lay = _legend_layout(v, R, B, W - 2 * M, max_h=gtop - weeks * hr - ND * min_rh - 8 - foot - 6 - note_h)
    leg_top = foot + 6 + lay["h"] + note_h
    gx = M + wcol + dcol; gw = W - M - gx
    rh = min(72, (gtop - weeks * hr - leg_top - 8) / ND)
    def row_top(d): return gtop - (d // per_week + 1) * hr - d * rh   # the top edge of day d's row
    gbot = row_top(ND - 1) - rh
    leg_top = gbot - 12
    span = _span(m, v)
    a0, b1 = span or (0, 1)
    def X(t): return gx + (t - a0) * gw / max(1, b1 - a0)   # a span that does not end after its start is taken as one minute
    hours = _hours(a0, b1) if span else []
    edges = [t for t in (_mins(m, p) for p in range(NP + 1)) if a0 <= t <= b1] if span else []
    # each week: its hour row, then its day rows
    for wi in range(weeks):
        d0 = wi * per_week; top = row_top(d0) + hr; wbot = row_top(d0 + per_week - 1) - rh
        c.setFillColor(_hex(INK)); c.setFont(B, 6.6)
        for t, lab in hours:
            lw = stringWidth(lab, B, 6.6); x = min(max(X(t), gx + lw / 2), gx + gw - lw / 2)   # a label at the page's edge stays inside it
            c.drawCentredString(x, top - 9.5, lab)
        for d in range(d0, d0 + per_week):
            y = row_top(d) - rh
            wk, dn = _week_day(m["days"][d])
            c.setFillColor(_hex("FFFFFF" if d % 2 == 0 else "FBFCFD")); c.rect(gx, y, gw, rh, stroke=0, fill=1)
            c.setFillColor(_hex(INK)); c.setFont(B, 8); c.drawCentredString(M + wcol + dcol / 2, y + rh / 2 - 2.8, dn)
            if wcol and d == d0:
                yb = y - rh * (per_week - 1)
                c.setFillColor(_hex("EEF1F4")); c.roundRect(M, yb + 1, wcol - 2, rh * per_week - 2, 2, stroke=0, fill=1)
                c.saveState(); c.translate(M + wcol / 2 + 1.6, yb + rh * per_week / 2); c.rotate(90)
                c.setFillColor(_hex(SUB)); c.setFont(B, 6); c.drawCentredString(0, 0, f"{(wk or '').upper()} WEEK"); c.restoreState()
            for a, b, name in (_bands(m, v, d) if span else []):
                bx, bw = X(a), X(b) - X(a)
                _stripes(c, bx, y, bw, rh)
                c.setFillColor(_hex(MUTED))
                if stringWidth(name, R, 6.2) <= bw - 3:
                    c.setFont(R, 6.2); c.drawCentredString(bx + bw / 2, y + rh / 2 - 2, name)
                else:   # a narrow band writes its whole name on its side
                    lab, ls = _fit(name, R, 6.2, rh - 3, 4.0)
                    c.saveState(); c.translate(bx + bw / 2 + ls * 0.35, y + rh / 2); c.rotate(90)
                    c.setFont(R, ls); c.drawCentredString(0, 0, lab); c.restoreState()
        # lines down the week: faint at each period edge, strong at each hour
        c.setStrokeColor(_hex("EEF0F3")); c.setLineWidth(0.4)
        for t in edges: c.line(X(t), wbot, X(t), top - hr)
        c.setStrokeColor(_hex("C3CAD3")); c.setLineWidth(0.7)
        for t, _ in hours: c.line(X(t), wbot, X(t), top - hr + 2.5)
        if not span:
            c.setFillColor(_hex(MUTED)); c.setFont(R, 8); c.drawCentredString(gx + gw / 2, (top - hr + wbot) / 2 - 3, "No lessons.")
    c.setStrokeColor(_hex(LINE)); c.setLineWidth(0.5)
    for d in range(ND):   # a line above each day row, and one under each week's last row
        c.line(M + wcol, row_top(d), gx + gw, row_top(d))
        if d % per_week == per_week - 1 or d == ND - 1: c.line(M + wcol, row_top(d) - rh, gx + gw, row_top(d) - rh)
    # lessons
    lanes = _lanes(v["cells"])
    for cell in v["cells"]:
        lane, nl = lanes.get(id(cell), (0, 1))
        bh = rh / nl; x0 = X(cell["a"]) + 1; w = X(cell["b"]) - X(cell["a"]) - 2
        y0 = row_top(cell["d"]) - (lane + 1) * bh + 1; h = bh - 2
        staff, study = bool(cell.get("staff")), bool(cell.get("study"))
        tint, acc = (STUDY_BOX, STUDY_LINE) if study else (STAFF_BOX, STAFF_LINE) if staff else PALETTE[cell["color"] % len(PALETTE)]
        c.setFillColor(_hex(tint)); c.setStrokeColor(_hex(acc)); c.setLineWidth(1.0 if staff else 0.7)
        if study: c.setDash(2.4, 1.6)
        c.roundRect(x0, y0, w, h, 2.2, stroke=1, fill=1)
        if study: c.setDash()
        else: c.setFillColor(_hex(acc)); c.rect(x0 + 0.35, y0 + 0.35, 1.8, h - 0.7, stroke=0, fill=1)
        lines = _box_lines(cell, w, h)
        tot = sum(s * 1.16 for _, _, s, _ in lines); ty = y0 + h / 2 + tot / 2
        for i, (txt, f, s, col) in enumerate(lines):
            t2, s2 = (txt, s) if i == 0 else _fit(str(txt), f, s, w - 5.5, 4.4)   # the first line holds the time, already fitted by _box_lines: never cut here
            ty -= s * 1.16; c.setFillColor(_hex(SUB if study and col == MUTED else col)); c.setFont(f, s2); c.drawString(x0 + 3.6, ty + s * 0.22, t2)
    # legend
    ly = leg_top
    c.setFillColor(_hex(INK)); c.setFont(B, 7.4); c.drawString(M, ly - 8, v["legend_title"])
    size, lh = lay["size"], lay["lh"]
    for ci, col in enumerate(lay["cols"]):
        lx = M + ci * (lay["cw"] + 14); yy = ly - 14
        for e, lw, lines, hh in col:
            tint, acc = (STUDY_BOX, STUDY_LINE) if e.get("study") else (STAFF_BOX, STAFF_LINE) if e.get("staff") else PALETTE[e["color"] % len(PALETTE)]
            c.setFillColor(_hex(tint)); c.setStrokeColor(_hex(acc)); c.setLineWidth(0.9 if e.get("staff") else 0.6)
            if e.get("study"): c.setDash(1.4, 1)
            c.roundRect(lx, yy - size + 0.6, 5.6, 5.6, 1.2, stroke=1, fill=1)
            if e.get("study"): c.setDash()
            c.setFillColor(_hex(INK)); c.setFont(B, size); c.drawString(lx + 9, yy - size + 1.2, e["label"])
            c.setFillColor(_hex(SUB)); c.setFont(R, size)
            for i, ln in enumerate(lines):
                c.drawString(lx + 9 + (lw if i == 0 else 0), yy - size + 1.2 - i * lh, ln)
            yy -= hh
    if lay.get("dropped"):
        c.setFillColor(_hex(MUTED)); c.setFont(R, size); c.drawString(M, foot + 4 + note_h, f"+ {lay['dropped']} more: see the Excel workbook or the HTML page.")
    if note:
        y = leg_top - lay["h"] - ns - 3; c.setFillColor(_hex(INK)); c.setFont(B, ns); c.drawString(M, y, "Note:"); c.setFont(R, ns)
        for i, ln in enumerate(note): c.drawString(M + (nw if i == 0 else 0), y - i * nlh, ln)
    # footer
    c.setStrokeColor(_hex(LINE)); c.setLineWidth(0.5); c.line(M, foot, W - M, foot)
    c.setFillColor(_hex(MUTED)); c.setFont(R, 6.2)
    if v["codes"]: c.drawString(M, foot - 9, "Striped bands are breaks.")
    if page: c.drawRightString(W - M, foot - 9, f"Page {page[0]} of {page[1]}")

def _canvas(path, m, title):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4, landscape
    c = canvas.Canvas(path, pagesize=landscape(A4), pageCompression=1)
    c.setTitle(title); c.setAuthor(m["school"]["name"]); c.setSubject(m["school"]["timetable"]); c.setCreator("school-timetable-generator")
    return c

BOOK = {"classes": "Classes", "teachers": "Teachers", "rooms": "Rooms", "students": "Students"}

def write_pdfs(m, outdir, kinds=KINDS, individual=True, log=print):
    """writes outdir/<Kind> - all.pdf (one page each, bookmarked) and, if individual, outdir/<Kind>/<name>.pdf"""
    os.makedirs(outdir, exist_ok=True); files = []
    for kind in kinds:
        vs = list(all_views(m, kind))
        if not vs: continue
        path = os.path.join(outdir, f"{BOOK[kind]} - all.pdf")
        c = _canvas(path, m, f"{m['school']['name']} {m['school']['timetable']}: {BOOK[kind].lower()}")
        last_group = None
        for i, v in enumerate(vs, start=1):
            key = f"{kind}-{i}"; c.bookmarkPage(key)
            if v["group"] != last_group:
                c.addOutlineEntry(str(v["group"] or "-"), key, level=0); last_group = v["group"]
            c.addOutlineEntry(student_title_label(v['key'], v['title']) if kind == "students" else v["title"], key, level=1)
            draw_page(c, m, v, page=(i, len(vs))); c.showPage()
        c.showOutline(); c.save(); files.append(path)
        if individual:
            for v in vs:
                sub = os.path.join(outdir, BOOK[kind], safe_name(v["group"])) if kind == "students" else os.path.join(outdir, BOOK[kind])
                os.makedirs(sub, exist_ok=True)
                name = student_title_label(v['key'], v['title']) if kind == "students" else v["key"]
                p = os.path.join(sub, safe_name(name) + ".pdf"); c = _canvas(p, m, v["title"]); draw_page(c, m, v); c.showPage(); c.save()
        log(f"  PDF {BOOK[kind].lower()}: {len(vs)} pages")
    return files


# ----------------------------------------------------------------------------------------------- Excel
XF = lambda **k: Font(name="Calibri", size=k.pop("size", 9), **k)
NAVY = "26364A"
THIN = Side(style="thin", color="C9D0D8")

def _merge(ws, r1, c1, r2, c2):
    """merge without openpyxl's containment scan (quadratic on big sheets); our ranges never overlap"""
    ws.merged_cells.ranges.add(MergedCellRange(ws, f"{CL(c1)}{r1}:{CL(c2)}{r2}"))

def write_excel(m, path, log=print):
    ch = m["checks"]; NP, ND = m["NP"], m["ND"]; sc = m["school"]
    wb = openpyxl.Workbook(); rm = wb.active; rm.title = "Read me"
    lines = [(f"{sc['name']} · {sc['timetable']} timetable", "t"),
             (f"{len(m['classes'])} classes, {len([t for t in m['teachers'] if any(t['name'] in x['teachers'] for x in m['lessons'])])} teachers, "
              f"{ch['lessons']} lessons placed" + (f", {len(m['students'])} students" if m["students"] else "") + "." + (f" Solver status: {m['status']}." if m.get("status") else ""), ""),
             ("Checks", "h")]
    lines += [("All checks passed: no teacher, room, class or student is double-booked; every subject has its planned periods; nothing sits in a break.", "ok")] \
        if ch["ok"] else [(p, "bad") for p in ch["problems"][:60]]
    if ch["side_by_side"]: lines.append((f"{ch['side_by_side']} class-periods have two banded lessons side by side for different students (for example extra periods for one group).", ""))
    if m.get("fixes"): lines += [("Fixes made in the app", "h")] + [(f, "") for f in m["fixes"]]
    lines += [("After-school lessons", "h")] + ([(a, "") for a in ch["after_school"]] or [("None.", "")])
    comp = m.get("compromises") or []
    lines += [("Compromises", "h")] + ([(f"{len(comp)} things this timetable gives up: teachers over their allowance, Prefer rules it does not keep, and Max periods in a row. "
                                         "The Compromises sheet lists each one.", "bad")] + [(f"{k}: {n}", "") for k, n in collections.Counter(x["kind"] for x in comp).items()]
                                        if comp else [("None: every teacher is within their allowance and every Prefer rule is kept.", "ok")])
    if m["notes"]: lines += [("Notes", "h")] + [(n, "") for n in m["notes"]]
    lines += [("How to read", "h"),
              ("Classes, Teachers, Rooms and Students sheets: one timetable each, days down the side and periods across (start times in the header). Each prints on its own landscape page.", ""),
              ("Banded lessons on a class timetable show the block and its subjects; the lines under the grid list every group, teacher and room. Hover a banded cell for details.", ""),
              ("Lessons sheet: one row per group per lesson (filter it like any table). Teacher load: periods per teacher, red where over their allowance. "
               "Compromises: what the timetable gives up. Contents: a link to every timetable.", "")]
    for i, (t, k) in enumerate(lines, start=1):
        c = rm.cell(i, 1, t); c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = Font(name="Calibri", size=16, bold=True, color=NAVY) if k == "t" else Font(name="Calibri", size=12, bold=True, color=NAVY) if k == "h" else \
            Font(name="Calibri", size=10, color="2E7D32" if k == "ok" else "B00020" if k == "bad" else "1B2330")
    rm.column_dimensions["A"].width = 120
    rm.page_setup.fitToWidth = 1; rm.page_setup.fitToHeight = 0; rm.sheet_properties.pageSetUpPr.fitToPage = True
    cs = wb.create_sheet("Contents"); contents_row = 1
    fills = {i: PatternFill("solid", fgColor=t) for i, (t, _) in enumerate(PALETTE)}
    extfill = PatternFill("solid", fgColor=EXT[0]); brk = PatternFill("solid", fgColor="EDF0F3"); noschool = PatternFill("solid", fgColor="F7F8FA")
    hdrfill = PatternFill("solid", fgColor=NAVY); wrapc = Alignment(wrap_text=True, vertical="center", horizontal="center")
    staffbox = PatternFill("solid", fgColor="FFFFFF"); staffside = Side(style="thin", color=STAFF_LINE); staffborder = Border(left=Side(style="thick", color=STAFF_LINE), top=staffside, bottom=staffside, right=staffside)
    studybox = PatternFill("solid", fgColor=STUDY_BOX); dash = Side(style="dashed", color=STUDY_LINE); studyborder = Border(left=dash, top=dash, bottom=dash, right=dash)
    borders = {a: Border(left=Side(style="thick", color=a), top=Side(style="thin", color="FFFFFF"), bottom=Side(style="thin", color="FFFFFF")) for _, a in PALETTE + [EXT]}
    links = collections.OrderedDict()

    def grid_sheet(name, kind):
        vs = list(all_views(m, kind))
        if not vs: return
        ws = wb.create_sheet(name); ws.column_dimensions["A"].width = 10
        for p in range(NP): ws.column_dimensions[CL(p + 2)].width = 6.4 if NP > 16 else 9.5
        r0 = 1; links[name] = []
        for v in vs:
            links[name].append((v, r0))
            ws.cell(r0, 1, f"{v['title']}").font = XF(bold=True, size=13, color=NAVY)
            extra = [f"{a} {b}" for a, b in v["stats"] if str(a) not in v.get("pdf_subtitle", v["subtitle"])]
            ws.cell(r0 + 1, 1, v["subtitle"] + ("   ·   " + "   ".join(extra) if extra else "")).font = XF(size=9, color="4A5566")
            hr = r0 + 2; ws.cell(hr, 1, "Day").font = XF(bold=True, color="FFFFFF"); ws.cell(hr, 1).fill = hdrfill
            for p in range(NP):
                c = ws.cell(hr, p + 2, f"{p}\n{m['times'][p][0]}"); c.font = XF(bold=True, color="FFFFFF", size=8); c.fill = hdrfill; c.alignment = wrapc
            ws.row_dimensions[hr].height = 26
            at = collections.defaultdict(list)
            for cell in v["cells"]:
                for q in range(cell["p"], cell["p"] + cell["n"]): at[(cell["d"], q)].append(cell)
            for d in range(ND):
                rr = hr + 1 + d; ws.row_dimensions[rr].height = 40
                c = ws.cell(rr, 1, m["days"][d]); c.font = XF(bold=True); c.alignment = Alignment(vertical="center")
                p = 0
                while p < NP:
                    cs = at.get((d, p))
                    if cs:
                        key = tuple(id(x) for x in cs); q = p
                        while q + 1 < NP and tuple(id(x) for x in at.get((d, q + 1), [])) == key: q += 1
                        sp_ = [x for x in cs if x.get("staff") or x.get("study")]; cs = [x for x in cs if not (x.get("staff") or x.get("study"))] or sp_   # a teacher-only or study period beside a lesson: the lesson keeps its cell and the period's name is added to its text
                        if len(cs) == 1: txt = "\n".join([cs[0]["title"]] + cs[0]["lines"])
                        else: txt = "\n".join(f"{x['title']}" + (f" ({x['lines'][0]})" if x["lines"] else "") for x in cs)
                        if cs[0].get("staff"): c = ws.cell(rr, p + 2, txt); c.fill = staffbox; c.border = staffborder
                        elif cs[0].get("study"):
                            c = ws.cell(rr, p + 2, txt); c.fill = studybox
                            for k in range(p, q + 1): ws.cell(rr, k + 2).border = studyborder   # a merged box takes its outline from each of its cells
                        else:
                            if sp_: txt += " / " + ", ".join(dict.fromkeys(x["title"] for x in sp_))
                            c = ws.cell(rr, p + 2, txt)
                            c.fill = extfill if any(x["ext"] for x in cs) else fills[cs[0]["color"] % len(PALETTE)]
                            c.border = borders[EXT[1] if any(x["ext"] for x in cs) else PALETTE[cs[0]["color"] % len(PALETTE)][1]]
                        c.font = XF(size=8); c.alignment = wrapc
                        if kind == "classes" and not cs[0].get("study") and cs[0]["lines"] and "groups" in cs[0]["lines"][-1]:
                            det = [f"{x['group']}: {x['subject']} - {', '.join(x['teachers'])} - {x['room']}" for x in m["lessons"] if x["id"] == cs[0]["id"] and v["key"] in x["classes"]]
                            c.comment = Comment("\n".join(det), "Timetable"); c.comment.width = 340; c.comment.height = 30 + 14 * len(det)
                        if q > p: _merge(ws, rr, p + 2, rr, q + 2)
                        p = q + 1; continue
                    code = v["codes"][d][p] if v["codes"] else "L"
                    if code in BREAK or code == ".":
                        q = p
                        while q + 1 < NP and not at.get((d, q + 1)) and v["codes"][d][q + 1] == code: q += 1
                        c = ws.cell(rr, p + 2, BREAK.get(code, "")); c.fill = brk if code in BREAK else noschool; c.font = XF(size=7, color="7A8494"); c.alignment = wrapc
                        if q > p: _merge(ws, rr, p + 2, rr, q + 2)
                        p = q + 1; continue
                    p += 1
            lr = hr + ND + 1
            ws.cell(lr, 1, v["legend_title"]).font = XF(bold=True, size=9, color=NAVY)
            for e in v["legend"]:
                lr += 1
                c = ws.cell(lr, 1, e["label"]); c.font = XF(bold=True, size=8); c.fill = studybox if e.get("study") else staffbox if e.get("staff") else fills[e["color"] % len(PALETTE)]; c.alignment = Alignment(vertical="top", wrap_text=True)
                c2 = ws.cell(lr, 2, e["text"]); c2.font = XF(size=8); c2.alignment = Alignment(wrap_text=True, vertical="top")
                _merge(ws, lr, 2, lr, NP + 1)
                ws.row_dimensions[lr].height = 12 * max(1, -(-len(e["text"]) // (NP * (6 if NP > 16 else 9))))
            r0 = lr + 2
            ws.row_breaks.append(Break(id=lr + 1))
        ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins.left = ws.page_margins.right = 0.3; ws.page_margins.top = ws.page_margins.bottom = 0.4
        ws.sheet_view.zoomScale = 90
        log(f"  Excel {name.lower()}: {len(vs)} timetables")

    grid_sheet("Classes", "classes"); grid_sheet("Teachers", "teachers"); grid_sheet("Rooms", "rooms"); grid_sheet("Students", "students")
    # contents with links
    r = contents_row
    cs.cell(r, 1, "Contents: click a name to open its timetable").font = XF(bold=True, size=13, color=NAVY); r += 2
    for name, items in links.items():
        cs.cell(r, 1, f"{name} ({len(items)})").font = XF(bold=True, size=11, color=NAVY); r += 1
        per_row = 6
        for i in range(0, len(items), per_row):
            for j, (v, row) in enumerate(items[i:i + per_row]):
                label = student_title_label(v['key'], v['title']) if name == "Students" else v["key"]
                c = cs.cell(r, 1 + j, label); c.hyperlink = f"#'{name}'!A{row}"; c.font = XF(size=9, color="1B5FAA", underline="single")
            r += 1
        r += 1
    for j in range(1, 7): cs.column_dimensions[CL(j)].width = 28
    cs.page_setup.fitToWidth = 1; cs.page_setup.fitToHeight = 0; cs.sheet_properties.pageSetUpPr.fitToPage = True
    # lessons (hand-over format) and teacher load
    noted = any(x.get("note") for x in m["lessons"])   # a Note column only when a lesson has one
    ws = wb.create_sheet("Lessons"); ws.append(LESSON_HEADERS + (["Note"] if noted else []))
    for x in sorted(m["lessons"], key=lambda x: (x["id"], x["group"])):
        ws.append([x["id"], m["days"][x["d"]], x["p"], x["p"] + x["n"] - 1, x["n"], m["times"][x["p"]][0], m["times"][min(NP - 1, x["p"] + x["n"] - 1)][1],
                   x["level"], x["block"], ", ".join(x["classes"]), x["subject"], x["group"], ", ".join(x["teachers"]), x["room"], "yes" if x["ext"] else "", x.get("rain") or ""] + ([x.get("note") or ""] if noted else []))
    for c in ws[1]: c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10); c.fill = hdrfill
    for col, w in zip("ABCDEFGHIJKLMNOP", (8, 11, 7, 7, 7, 7, 7, 7, 24, 22, 34, 12, 34, 14, 8, 12)): ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    if noted: ws.column_dimensions["Q"].width = 20
    if m.get("no_lunch"):   # read back by model_from_files
        ws = wb.create_sheet("No lunch"); ws.append(["Class", "Day"])
        for c, v in m["no_lunch"].items():
            for d in v: ws.append([c, m["days"][d]])
        for c in ws[1]: c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10); c.fill = hdrfill
    if m["recess"]:   # each class's floating recess (the recess windows on Day structure)
        ws = wb.create_sheet("Recess"); ws.append(["Class", "Level", "Day", "Start period", "End period", "Periods", "Starts", "Ends"])
        for c, spans in sorted(m["recess"].items()):
            for d, p, n in sorted(spans):
                ws.append([c, m["class_ix"].get(c, {}).get("level", ""), m["days"][d], p, p + n - 1, n, m["times"][p][0], m["times"][min(NP - 1, p + n - 1)][1]])
        for c in ws[1]: c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10); c.fill = hdrfill
        for col, w in zip("ABCDEFGH", (10, 8, 11, 10, 10, 8, 8, 8)): ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    ws = wb.create_sheet("Teacher load")
    ws.append(["Teacher", "Short", "Department", "Allowance", "Periods timetabled", "Most periods in a day", "Days teaching", "After-school periods", "Other duties", "Over allowance by"])
    red = PatternFill("solid", fgColor="FDE2E1")
    for t in sorted(m["teachers"], key=lambda t: (str(t["dept"]), t["name"])):
        per_day = collections.Counter(); ex = 0
        for lid, xs in _by_id([x for x in m["lessons"] if t["name"] in x["teachers"]]).items():
            per_day[xs[0]["d"]] += xs[0]["n"]; ex += xs[0]["n"] if xs[0]["ext"] else 0
        try: over = sum(per_day.values()) + int(t.get("other") or 0) - int(t["allowance"])
        except (TypeError, ValueError): over = ""
        ws.append([t["name"], t["short"], t["dept"], t["allowance"], sum(per_day.values()), max(per_day.values()) if per_day else 0, len(per_day), ex, t.get("other") or "",
                   over if over != "" and over > 0 else ""])
        if over != "" and over > 0:
            for c in ws[ws.max_row]: c.fill = red
    for c in ws[1]: c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10); c.fill = hdrfill; c.alignment = Alignment(wrap_text=True)
    for col, w in zip("ABCDEFGHIJ", (28, 14, 12, 10, 12, 12, 10, 12, 10, 12)): ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    ws = wb.create_sheet("Compromises")   # what the timetable gives up (report.compromises)
    ws.append(["What", "Detail"])
    for x in m.get("compromises") or []: ws.append([x["kind"], x["text"]])
    if ws.max_row == 1: ws.append(["None", "Every teacher is within their allowance and every Prefer rule is kept."])
    for c in ws[1]: c.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10); c.fill = hdrfill
    ws.column_dimensions["A"].width = 26; ws.column_dimensions["B"].width = 110
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    wb.save(path)
    return path


# ----------------------------------------------------------------------------------------------- HTML
def html_data(m, view="full", student_id=None, app=None):
    """data for the finder page. view: full (committee/teacher: everything), student (class timetables and the
    builder, no student list), staff (a teacher's own timetable and the classes: as student, the page shows only app["me"]
    of the teachers), personal (one student's own lessons only). Filtering happens here, on the server."""
    pal = [[t, a] for t, a in PALETTE]
    d = dict(school=m["school"], generated=m["generated"], days=m["days"], NP=m["NP"], times=m["times"], grid=m["grid"], cgrid=m["cgrid"], levels=m["levels"],
             classes=[[c["name"], c["level"], c["size"], c["home"], c.get("parents") or []] for c in m["classes"]], parents_name=m.get("parents_name") or "Form teachers",
             teachers=[[t["name"], t["short"], t["dept"], t["allowance"]] for t in m["teachers"]],
             rooms=[[r["name"], r["kind"], m["room_cap"].get(r["name"], 1), r.get("equipment") or [], r.get("configuration") or "", r.get("parts") or []] for r in m["rooms"]],   # equipment and configuration: notes only
             subjects={k: [v["short"], v["color"], v.get("dept") or ""] for k, v in m["subjects"].items()}, palette=pal, ext=list(EXT),   # the department: the Lessons view's filter
             lessons=[[x["id"], x["d"], x["p"], x["n"], x["level"], x["block"], x["classes"], x["subject"], x["group"], x["teachers"], x["room"], int(x["ext"])] + ([x.get("rain") or "", x["note"]] if x.get("note") else [x["rain"]] if x.get("rain") else [])
                      for x in m["lessons"]],
             students=[[s["id"], s["name"], s["cls"], s["groups"]] for s in m["students"]],
             checks=dict(ok=m["checks"]["ok"], problems=m["checks"]["problems"], after=m["checks"]["after_school"], notes=m["notes"]), app=app, staff=[], staff_lines={})
    if view == "full":   # teacher-only periods reach only the full page (the committee's and a teacher's code page); every other view holds none
        d["staff"] = [[c["teacher"], c["d"], c["p"], c["n"], c["name"], c["place"], c["t0"], c["t1"], c["before"], c["after"], c["m0"], c["m1"]] for c in staff_cells(m)]
        d["staff_lines"] = {t: staff_lines(m, t) for t in dict.fromkeys(c["teacher"] for c in staff_cells(m))}
    # study periods: every view has them, a student's own page only theirs, naming their own class and groups; no key when there is none, so the page of a school without them is as it was
    study = m["study"] if "study" in m else study_cells(m); rows = study_rows(m["setup"]) if study else []   # m["study"]: worked out before the students were taken out of a copy (options.page)
    if view == "personal" and study:
        me = next(x for x in m["students"] if x["id"] == student_id)
        study = [dict(c, who={me["cls"]: own}) for c, own in _own_study(m, me["cls"], me["groups"], student_rows(m, me["cls"], me["groups"]), study)]
    if study: d["study"] = [[c["d"], c["p"], c["n"], c["name"], c["t0"], c["t1"], c["m0"], c["m1"], c["who"], study_when(rows[c["row"]]), c["row"]] for c in study]
    if m.get("student_note"): d["note"] = m["student_note"]   # shown under class and student timetables only; no key when there is none
    if view in ("student", "staff", "personal"):
        d["teachers"] = [[t[0], t[1], "", ""] for t in d["teachers"]]
        d["subjects"] = {k: [v[0], v[1], ""] for k, v in d["subjects"].items()}   # a student's page has no Lessons tab: the department stays behind
        d["checks"] = dict(ok=m["checks"]["ok"], problems=[], after=[], notes=[])
        d["rooms"] = []
    if view in ("student", "staff"):
        d["students"] = []
    if view == "personal":
        s = next(x for x in m["students"] if x["id"] == student_id); gs = set(s["groups"])
        d["lessons"] = [x for x, L in zip(d["lessons"], m["lessons"]) if ((x[8] == ENTIRE and s["cls"] in x[6]) or (x[8] != ENTIRE and x[8] in gs)) and _for_student(L, s["cls"])]   # as student_rows: d["lessons"] is m["lessons"] row for row
        d["classes"] = [c for c in d["classes"] if c[0] == s["cls"]]
        d["cgrid"] = {k: v for k, v in d["cgrid"].items() if k == s["cls"]}
        names = {t for x in d["lessons"] for t in x[9]}
        d["teachers"] = [t for t in d["teachers"] if t[0] in names]
        d["students"] = [[s["id"], s["name"], s["cls"], s["groups"]]]
    if not (app is None or app.get("mode") == "committee"):   # planning data (allowances, class sizes, after-school marks and lists, notes) stays with the committee
        if app.get("load") is not True: d["teachers"] = [t[:3] + [""] + t[4:] for t in d["teachers"]]   # management's page (load) keeps the teachers' allowances
        d["classes"] = [c[:2] + [""] + c[3:] for c in d["classes"]]
        d["lessons"] = [x[:11] + [0] + x[12:] for x in d["lessons"]]
        d["checks"] = dict(d["checks"], after=[], notes=[])
    # a special timetable's week: which lessons are the special timetable's, and which classes left a main lesson. Top-level, so the rows stay as they
    # are, and there only when a lesson shown has them (the page of a week with none is byte for byte as it was). The page's own student timetables
    # use them as _for_student does (ids that are laid per week; a band's rows share an id, so its classes that left are the rows' together)
    shown, special, left = {x[0] for x in d["lessons"]}, [], {}
    for x in m["lessons"]:
        if x["id"] in shown:
            if x.get("special") and x["id"] not in special: special.append(x["id"])
            if x.get("left"): left[x["id"]] = sorted(set(left.get(x["id"], ())) | set(x["left"]))
    if special: d["special"] = special
    if left: d["left"] = left
    if m.get("joined") and view == "full": d["joined"] = m["joined"]   # a special lesson in several places: its text -> their rooms
    # a laid week's day line (W2): per date, each special timetable laid on it and whom it touches (specials.overlay._touched). Only a laid
    # model has it, so a page of a week with none is as it was; a student's own page (no date box) never gets it, nor rooms a page with no room views
    if m.get("touched") and view != "personal":
        d["touched"] = {iso: [dict(x, rooms=x["rooms"] if view == "full" else []) for x in xs] for iso, xs in m["touched"].items()}
    return d

TOPBAR = '<link rel="stylesheet" href="/static/topbar.css"><script defer src="/static/topbar.js"></script><header id="topbar" class="tb" data-area="{area}" data-page="{page}" data-dark></header>'

MYVIEWS = '<link rel="stylesheet" href="/static/myviews.css"><script src="/static/myviews.js"></script>'

def _attr(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")

def render_html(m, view="full", student_id=None, app=None, title=None):
    here = os.path.dirname(os.path.abspath(__file__))
    tpl = open(os.path.join(here, "timetable_page.html"), encoding="utf-8").read()
    if tpl.count("__TITLE__") != 1 or tpl.count("/*__DATA__*/null") != 1 or tpl.index("__TITLE__") > tpl.index("/*__DATA__*/null"): raise ValueError("timetable_page.html needs one title marker and then one data marker")
    head, rest = tpl.split("__TITLE__", 1); mid, tail = rest.split("/*__DATA__*/null", 1)   # cut before anything is put in: a name holding a marker is never scanned again
    bar = (app or {}).get("topbar")
    if bar:   # served by the app: the shared top bar (the app's /static/topbar.js draws it) right before the page's own header; a saved copy has none
        mid = mid.replace("<body>", "<body>" + TOPBAR.format(area=_attr(bar.get("area", "")), page=_attr(bar.get("page", ""))), 1)
    if (app or {}).get("views") is True:   # served by the app to a head: My views' own files, right after <body> and not deferred, so they run before the page's script
        mid = mid.replace("<body>", "<body>" + MYVIEWS, 1)
    data = json.dumps(html_data(m, view, student_id, app), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "\\u003c!--")   # <!-- in a script with <script> after it would keep the script from ending
    title = title or f"{m['school']['name']} · {m['school']['timetable']}"
    return head + title.replace("&", "&amp;").replace("<", "&lt;") + mid + data + tail

def write_html(m, path, view="full"):
    with open(path, "w", encoding="utf-8") as f: f.write(render_html(m, view))
    return path

def custom_view(m, cls, groups):
    """a student's timetable from their class and chosen groups (the finder's 'Build a timetable')"""
    info = m["class_ix"][cls]
    v = student_view(m, dict(id="custom", name=f"Class {cls}", cls=cls, level=info["level"], groups=list(groups)))
    v["subtitle"] = f"Class {cls} · {info['level']} · groups {', '.join(groups) or '-'}"; v.pop("pdf_subtitle", None); v.pop("print_subtitle", None); v.pop("parents_line", None)
    return v

def group_options(m, cls):
    """{block or group: [(group code, subject, teachers)]} for one class, for the builder"""
    out = collections.OrderedDict()
    for x in m["lessons"]:
        if x["group"] != ENTIRE and cls in x["classes"]:
            out.setdefault(x["block"] or x["group"], collections.OrderedDict()).setdefault(x["group"], (x["subject"], x["teachers"]))
    return out

def pdf_bytes(m, v):
    import io
    buf = io.BytesIO(); c = _canvas(buf, m, v["title"]); draw_page(c, m, v); c.showPage(); c.save()
    return buf.getvalue()

def code_slips_pdf(m, codes, url, out):
    """printable slips (10 to an A4 page, a new page per class) with each student's personal code"""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    R, B = _fonts(); W, H = A4; c = canvas.Canvas(out, pagesize=A4); c.setTitle(f"{m['school']['name']} timetable codes")
    order = {cl["name"]: i for i, cl in enumerate(m["classes"])}
    studs = sorted(m["students"], key=lambda s: (order.get(s["cls"], 999), s["id"]))
    by = collections.OrderedDict()
    for s in studs: by.setdefault(s["cls"], []).append(s)
    M, cols, rows = 28, 2, 5; sw, sh = (W - 2 * M) / cols, (H - 2 * M - 16) / rows
    for cls, ss in by.items():
        for k in range(0, len(ss), cols * rows):
            c.setFont(B, 9); c.setFillColor(_hex(MUTED)); c.drawString(M, H - M + 6, f"{m['school']['name']} · {m['school']['timetable']} · Class {cls} · cut along the dashed lines")
            for i, s in enumerate(ss[k:k + cols * rows]):
                x = M + (i % cols) * sw; y = H - M - 16 - (i // cols + 1) * sh
                c.setDash(3, 3); c.setStrokeColor(_hex("B8BEC6")); c.setLineWidth(0.6); c.rect(x + 4, y + 4, sw - 8, sh - 8); c.setDash()
                c.setFillColor(_hex(MUTED)); c.setFont(R, 8.5); c.drawString(x + 16, y + sh - 24, f"{m['school']['name']} · your timetable code")
                c.setFillColor(_hex(INK)); c.setFont(B, 13); c.drawString(x + 16, y + sh - 44, _fit(s["name"] or s["id"], B, 13, sw - 40)[0])
                c.setFillColor(_hex(SUB)); c.setFont(R, 9.5); c.drawString(x + 16, y + sh - 59, f"Class {s['cls']}" if str(s["name"]).strip() == str(s["id"]).strip() else f"Class {s['cls']} · {s['id']}")   # no name known: the big line is the ID, so not again here
                c.setFillColor(_hex(INK)); c.setFont("Courier-Bold", 24); c.drawString(x + 16, y + sh - 98, codes.get(s["id"], "-"))
                c.setFillColor(_hex(SUB)); t, ts = _fit(f"Go to {url}", B, 8.5, sw - 36, 6); c.setFont(B, ts); c.drawString(x + 16, y + 42, t)
                c.setFont(R, 8.2); c.drawString(x + 16, y + 30, "and enter this code to see your own timetable.")
                c.drawString(x + 16, y + 18, "Keep it to yourself: anyone with the code can see it.")
            c.showPage()
    c.save()
    return out


# ----------------------------------------------------------------------------------------------- everything at once
def export_all(m, outdir, pdf=True, individual=True, zip_individual=True, html=True, excel=True, db=True, log=print):
    os.makedirs(outdir, exist_ok=True); out = {}
    base = safe_name(f"{m['school']['name']} {m['school']['timetable']}")
    if db: out["db"] = write_db(m, os.path.join(outdir, f"{base} - timetable data.sqlite"))
    if excel: out["excel"] = write_excel(m, os.path.join(outdir, f"{base} - all timetables.xlsx"), log=log)
    if html: out["html"] = write_html(m, os.path.join(outdir, f"{base} - timetable finder.html"))
    if pdf:
        pdir = os.path.join(outdir, "PDF")
        out["pdf_books"] = write_pdfs(m, pdir, individual=individual, log=log)
        if individual and zip_individual:
            zp = os.path.join(outdir, f"{base} - individual PDFs.zip")
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                for kind in KINDS:
                    root = os.path.join(pdir, BOOK[kind])
                    for dp, _, fs in os.walk(root):
                        for f in sorted(fs): z.write(os.path.join(dp, f), os.path.relpath(os.path.join(dp, f), pdir))
            out["pdf_zip"] = zp
    return out
