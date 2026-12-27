"""Read a timetable setup workbook back into a spec, and work out what the formulas show (codes, periods, lesson pattern)
in Python so a file never opened in Excel still reads correctly.

Reads the current layout (Teacher availability, Fixed lessons and rule rows on Settings, as in setup template v9 and later
template) and the older one (a 7 Rules sheet). Everything that constrains the timetable becomes a rule on spec['rules']."""
import collections, datetime, re
import openpyxl
from . import parents as PA
from .spec import clean_name, defaults, lesson_split, names_list, rules_with_staff, staff_day, venue_problems, ALL_LEVELS, EVERY_CLASS, SETTING_RULES, TYPED

FIXED_COLS = ("Level", "Class(es) or group", "Subject", "Week", "Day", "Start period", "Note")   # Fixed lessons, as the template writes it

R0 = 6
COMPUTED = ("Periods given", "Spare", "(key", "Lesson rows", "Home room of", "Lessons listed", "Used by", "Group code", "Groups in", "Periods", "Lesson length",
            "Full", "Short", "Doubles", "Triples", "Singles", "Room kind", "Teacher periods", "Check", "Times", "Students in", "Difference", "Longest",
            "Total load", "Role guide", "% of")

def _v(x):
    if isinstance(x, str):
        x = x.strip()
        return x or None
    return x

def _table(ws, first, cols=None):
    """rows of the table whose header row starts with `first` (searched in rows 1-8), as dicts by header. A header
    with a bracket, e.g. 'Class (2027)', also answers to its plain name when no column has that name. cols: the
    template's own headers, for a sheet whose header row was deleted or overwritten (its data is read from the first row
    after the title lines that fills more than two cells)."""
    hr = next((r for r in range(1, 9) if str(ws.cell(r, 1).value or "").strip() == first), None)
    if hr is None and cols:
        top = next((r for r in range(1, 9) if sum(1 for c in ws[r] if _v(c.value) not in (None, "")) > 2), None)
        if top is not None:
            out = []
            for row in ws.iter_rows(min_row=top, values_only=True):
                d = {h: _v(v) for h, v in zip(cols, row)}
                if any(v not in (None, "") for v in d.values()): out.append(d)
            return list(cols), out
    hr = hr or 5
    hdr = [(_v(c.value) or "") for c in ws[hr]]
    alias = {h.split(" (")[0]: h for h in hdr if " (" in str(h) and h.split(" (")[0] not in hdr}
    out = []
    for row in ws.iter_rows(min_row=hr + 1, values_only=True):
        d = {h: _v(v) for h, v in zip(hdr, row) if h}
        if any(v not in (None, "") and not (isinstance(v, str) and v.startswith("=")) for k, v in d.items() if not str(k).startswith(COMPUTED)):
            for a, h in alias.items(): d[a] = d.get(h)
            out.append(d)
    return hdr, out

def _first_col(row, prefix, n=None):
    """the filled cells of a row's 'prefix 1', 'prefix 2'... columns in order of N, however many there are"""
    ks = sorted((int(m[1]), k) for k in row for m in [re.fullmatch(re.escape(prefix) + r" (\d+)", str(k))] if m)
    return [row[k] for _, k in ks if row[k]]

parents_max = PA.maximum   # one reading of the school's maximum, shared with the rule

def _minutes(t):
    """a clock time (time, datetime, '13:40', or an Excel day fraction) -> minutes after midnight"""
    if isinstance(t, datetime.datetime): t = t.time()
    if isinstance(t, datetime.time): return t.hour * 60 + t.minute
    if isinstance(t, (int, float)): return round(float(t) * 1440) if t < 1 else int(t) * 60
    h, m = (str(t).strip().replace(".", ":").split(":") + ["0"])[:2]
    return int(h) * 60 + int(m[:2] or 0)

def periods_between(sc, a, b):
    """clock times a-b -> (first, last) period that the block-out overlaps"""
    st, pl, NP = _minutes(sc["start_time"]), int(sc["period_minutes"]), int(sc["periods_per_day"])
    lo, hi = (_minutes(a) - st) // pl, -(-(_minutes(b) - st) // pl) - 1
    return max(0, lo), min(NP - 1, hi)

def _yes(v): return str(v or "").strip().lower() in ("yes", "y", "true", "1")

def _names(v):
    """a cell listing names ('Chemistry G3, SC, Sec 3') -> ['Chemistry G3', 'SC', 'Sec 3']"""
    return [s.strip() for s in re.split(r"[,;\n]", str(v or "")) if s.strip()]

def _week(v):
    """'Special room weeks' on a lesson row: Odd or Even (the special room on that week only, a classroom on the other)"""
    v = str(v or "").strip().lower()
    return "Odd" if v.startswith("odd") else "Even" if v.startswith("even") else None

ROOM_NOTE = re.compile(r"((?:[A-Z][\w&/-]*(?: [A-Z][\w&/-]*)*)(?:(?:, | and )[A-Z][\w&/-]*(?: [A-Z][\w&/-]*)*)*) takes? (\d+) classes")

def _room_rules_from_notes(rows, venues, rules):
    """a note on a Settings row such as 'Field and Hall take 2 classes each' (or 'Hall takes 3 classes'): those rooms hold
    that many classes at once, as an 'At most N at once' rule for the room (unless the workbook already has one)"""
    names = {v["room"] for v in venues}; have = {(r.get("scope"), r.get("target")) for r in rules if r.get("rule") == "At most N at once"}
    out = []
    for k, v, note in rows:
        for m in ROOM_NOTE.finditer(str(note or "")):
            for room in re.split(r", | and ", m.group(1)):
                if room in names and ("Room", room) not in have:
                    have.add(("Room", room))
                    out.append(dict(scope="Room", target=room, rule="At most N at once", number=int(m.group(2)), strength="Must", week="Both", day="All",
                                    note=f"From the Settings note on '{k}': {note}"))
    return out

def _setting_rows(st):
    """rows 5 to 59, and on past 59 only while the labels carry on without a gap (many extra settings push the rows down; text typed far below is not a setting)"""
    end = 60
    while end <= st.max_row and st.cell(end, 1).value: end += 1
    return range(5, end)

def read_template(path):
    wb = openpyxl.load_workbook(path, data_only=False)
    st = wb["Settings"]
    rows = [(str(st.cell(r, 1).value).strip(), st.cell(r, 2).value, st.cell(r, 3).value) for r in _setting_rows(st) if st.cell(r, 1).value]
    kv = {k: v for k, v, _ in rows}
    kind = str(kv.get("School type") or "secondary").lower()
    sc: dict = defaults("primary" if kind.startswith("pri") else "secondary")
    t0 = kv.get("Period 0 starts at")
    if isinstance(t0, datetime.datetime): t0 = t0.time()
    weeks = kv.get("Weeks in cycle") or (re.match(r"\s*(\d)", str(kv.get("Cycle") or "")) or [None, None])[1]
    sc.update(name=kv.get("School") or sc["name"], timetable=kv.get("Timetable") or sc["timetable"], weeks=int(weeks or sc["weeks"]),
              period_minutes=int(kv.get("Period length (minutes)") or sc["period_minutes"]),
              start_time=t0.strftime("%H:%M") if isinstance(t0, datetime.time) else str(t0 or sc["start_time"]),
              periods_per_day=int(kv.get("Periods in a day") or sc["periods_per_day"]),
              lesson_length=int(kv.get("Lesson length (periods)") or kv.get("Standard lesson length (periods)") or sc["lesson_length"]))
    # rule rows on Settings (once a day, after school, PE at once, daily cap, recess); rows the app does not know are kept as they are
    rules, known = [], {"School", "Timetable", "Configuration id", "School type", "Weeks in cycle", "Cycle", "Period length (minutes)", "Period 0 starts at", "Periods in a day",
                        "Standard lesson length (periods)", "Lesson length (periods)", "Lesson lengths"}
    sc["extra_settings"] = []
    PROWS = {"form teachers are called": "parents_name", "most form teachers for a class": "parents_max", "form teachers take these lessons": "parents_subjects"}
    for k, v, note in rows:
        if k == "Configuration id" and v not in (None, ""): sc["config_id"] = str(v).strip()
        if k.strip().lower() in PROWS:   # the Class Parents rows: whole labels, matched before the 30-letter match below and never an extra setting
            key = PROWS[k.strip().lower()]
            if key == "parents_name" and str(v or "").strip(): sc[key] = str(v).strip()
            elif key == "parents_max" and parents_max(v): sc[key] = parents_max(v)
            elif key == "parents_subjects" and _names(v): sc[key] = _names(v)
            continue
        what = next((s for s in SETTING_RULES if k.lower().startswith(s["label"].lower()[:30])), None)
        if what is None:
            if k not in known: sc["extra_settings"].append([k, v.strftime("%H:%M") if isinstance(v, datetime.time) else v, note])
            continue
        if what["key"] == "after_school": sc["after_school"] = _yes(v) if v not in (None, "") else True
        elif what["key"] == "pe_rain_home": sc["pe_rain_home"] = _yes(v)
        elif what["number"] and v not in (None, ""): rules.append(dict(what["rule"], number=int(float(str(v)))))
        elif not what["number"] and _yes(v): rules.append(dict(what["rule"]))
    # lists
    ls = wb["Lists"]; heads = {str(ls.cell(3, j).value): j for j in range(1, ls.max_column + 1) if ls.cell(3, j).value}
    def col(name):
        j = heads.get(name); out = []
        if not j: return out
        for r in range(4, ls.max_row + 1):
            v = ls.cell(r, j).value
            if v not in (None, ""): out.append(v)
        return out
    if col("Levels"): sc["levels"] = [str(x) for x in col("Levels")]
    if col("Departments"): sc["departments"] = [str(x) for x in col("Departments")]
    if col("Room kinds"): sc["room_kinds"] = [str(x) for x in col("Room kinds")]
    tags = col("Level tags") or col("G-levels")
    if tags:   # each tag's letter in group codes: the Tag letter column, else the usual one (G1 K, G2 A, G3 P; Std S, Fdn F, Higher H)
        known_letter = dict(sc["tags"])
        letters = [ls.cell(r, heads["Tag letter"]).value for r in range(4, 4 + len(tags))] if "Tag letter" in heads else [None] * len(tags)
        sc["tags"] = [[str(a), str(b if b is not None else known_letter.get(str(a), ""))] for a, b in zip(tags, letters)]
    if col("Level") and col("Band"): sc["bands"] = dict(zip([str(x) for x in col("Level")], [str(x) for x in col("Band")]))
    # day structure
    ds = wb["Day structure"]; NP = sc["periods_per_day"]; day_structure = {}
    for r in range(6, ds.max_row + 1):
        lv, d = ds.cell(r, 1).value, ds.cell(r, 2).value
        if not lv or not d: continue
        codes = "".join((str(ds.cell(r, 3 + p).value or ".").strip()[:1].upper() or ".") for p in range(NP))
        day_structure.setdefault(str(lv), {})[str(d)] = codes
    _, ven = _table(wb["1 Venues"], "Room")
    venues = [dict(room=clean_name(x["Room"]), kind=x.get("Kind"), capacity=x.get("Capacity"), building=x.get("Building") or x.get("Block"), floor=x.get("Floor") or x.get("Floor / level"),
                   note=x.get("Note"), only_for=_names(next((v for h, v in x.items() if h.startswith("For")), None)),
                   equipment=_names(x.get("Equipment")), configuration=str(x.get("Configuration") or "").strip() or None,
                   made_of=[clean_name(m) for m in _names(next((v for h, v in x.items() if h.startswith("Made of")), None)) if clean_name(m)]) for x in ven if x.get("Room")]
    _, cl = _table(wb["2 Classes"], "Class")
    pn = PA.label({"school": sc})   # the Class Parents columns are headed with the school's word and a number
    classes = [dict({"class": str(x["Class"]), "level": x.get("Level"), "size": x.get("Students") or 0, "home_room": clean_name(x.get("Home room")) or None, "note": x.get("Note")},
                    **({"parents": [str(p) for p in _first_col(x, pn)]} if _first_col(x, pn) else {})) for x in cl if x.get("Class")]
    sh, su = _table(wb["3 Subjects"], "Subject")
    lvcols = [h for h in sh if h in sc["levels"]]
    lenh = next((h for h in sh if h.startswith("Lesson length")), None); kindh = next((h for h in sh if h.startswith("Room kind")), None)
    subjects = [dict(subject=str(x["Subject"]), code=x.get("Code"), tag=x.get("Level tag") or x.get("G-level") or "-", dept=x.get("Department"), room_kind=x.get(kindh),
                     lesson_length=x.get(lenh), periods={lv: x.get(lv) for lv in lvcols if x.get(lv)}, note=x.get("Note")) for x in su if x.get("Subject")]
    _, te = _table(wb["4 Teachers"], "Teacher")
    teachers = []
    for x in te:
        if not x.get("Teacher"): continue
        d1, d2 = x.get("Department"), str(x.get("Department 2") or "").strip() or None   # columns of an older workbook not named here are not read
        teachers.append(dict(name=str(x["Teacher"]), short=x.get("Short"), dept=d1, dept2=None if d2 == str(d1 or "").strip() else d2, allowance=x.get("Allowance (periods)"),
                             provisional=x.get("Provisional"), role=x.get("Role"), other_duties=x.get("Other duties"), note=x.get("Note")))
    _, bl = _table(wb["5 Blocks"], "Block")
    blocks = [dict(block=str(x["Block"]), level=x.get("Level"), classes=[str(c) for c in _first_col(x, "Class")], note=x.get("Note")) for x in bl if x.get("Block")]
    lh, le = _table(wb["6 Lessons"], "Level")
    bh = next((h for h in lh if h.startswith("Block")), "Block")
    lessons = [dict(level=x.get("Level"), subject=x.get("Subject"), block=x.get(bh), classes=[str(c) for c in _first_col(x, "Class")],
                    teachers=[str(t) for t in _first_col(x, "Teacher")], students=x.get("Students"),
                    periods_override=x.get("Periods (only if different)"), code_override=x.get("Code (only to keep an old one)"), note=x.get("Note"),
                    room_weeks=_week(x.get("Special room weeks")), **_pattern_cell(x.get("Lesson pattern (only if different)")),
                    **({"by_hand": True} if _yes(x.get("Changed by hand")) else {}))
               for x in le if x.get("Subject")]
    for name in ("7 Rules", "More rules"):
        if name not in wb.sheetnames: continue
        _, ru = _table(wb[name], "Applies to (kind)")
        for x in ru:
            if not x.get("Applies to (kind)") or not x.get("Rule"): continue
            scope, target = x.get("Applies to (kind)"), x.get("Applies to")
            if scope == "Level" and str(target or "").strip().lower() in ALL_LEVELS: scope, target = "School", "Whole school"   # 'Level · All'
            r_ = {"scope": scope, "target": target, "subject": x.get("Subject (optional)"), "rule": x.get("Rule"),
                  "week": x.get("Week") or "Both", "day": x.get("Day") or "All", "from": x.get("From period"), "to": x.get("To period"),
                  "number": x.get("Number"), "strength": x.get("Must / Prefer") or "Must", "note": x.get("Note")}
            if names_list(x.get("Venues")): r_["venues"] = [clean_name(v) for v in names_list(x.get("Venues"))]
            words = x.get("In words")   # the column is missing in older workbooks: a typed rule then reads with no sentence
            if r_["rule"] == TYPED or words not in (None, ""): r_["text"] = str(words or "").strip()
            rules.append(r_)
    if "Teacher availability" in wb.sheetnames:   # clock times -> the periods they overlap; the times are kept for writing back
        for x in _table(wb["Teacher availability"], "Teacher")[1]:
            if not x.get("Teacher") or x.get("From") in (None, "") or x.get("To") in (None, ""): continue
            a, b = periods_between(sc, x["From"], x["To"])
            rules.append(dict(scope="Teacher", target=str(x["Teacher"]), rule="Not available", week=x.get("Week") or "Both", day=x.get("Day") or "All",
                              **{"from": a, "to": b}, strength="Must", note=x.get("Reason"), times=[_clock(x["From"]), _clock(x["To"])]))
    def _hhmm(v):
        try: return _clock(v) if v not in (None, "") else None
        except (TypeError, ValueError): return None
    staff_periods = []
    if "Teacher-only periods" in wb.sheetnames:
        for x in _table(wb["Teacher-only periods"], "Name")[1]:
            staff_periods.append(dict(name=str(x.get("Name") or "").strip(), all=_yes(x.get("All teachers")), depts=names_list(x.get("Departments")), teachers=names_list(x.get("Teachers")),
                                      week=str(x.get("Week") or "Both").strip(), days=[staff_day(d) or d for d in names_list(x.get("Days"))], times=[_hhmm(x.get("From")), _hhmm(x.get("To"))], place=str(x.get("Place") or "").strip()))
    study_periods = []
    if "Study periods" in wb.sheetnames:
        for x in _table(wb["Study periods"], "Name")[1]:
            study_periods.append(dict(name=str(x.get("Name") or "").strip(), classes=names_list(x.get("Classes")), groups=names_list(x.get("Teaching groups")),
                                      week=str(x.get("Week") or "Both").strip(), days=[staff_day(d) or d for d in names_list(x.get("Days"))], times=[_hhmm(x.get("From")), _hhmm(x.get("To"))]))
    class_names = {c["class"] for c in classes}
    if "Fixed lessons" in wb.sheetnames:
        for x in _table(wb["Fixed lessons"], "Level", FIXED_COLS)[1]:
            who, start, lv = x.get("Class(es) or group"), x.get("Start period"), x.get("Level")
            if not who or start in (None, ""): continue
            try: start = int(start)
            except (TypeError, ValueError): continue
            common = dict(subject=x.get("Subject"), rule="Fixed at", week=x.get("Week") or "Both", day=x.get("Day") or "All", **{"from": start, "to": None},
                          strength="Must", note=x.get("Note"))
            if str(who).strip().lower() in (EVERY_CLASS.lower(), "all classes", "all", "every class in the level"):   # that lesson of every class
                if lv in sc["levels"]: rules.append(dict(common, scope="Level", target=lv, level=lv))
                else: rules.append(dict(common, scope="School", target="Whole school"))
                continue
            for w in [s.strip() for s in str(who).split(",") if s.strip()]:
                rules.append(dict(common, scope="Class" if w in class_names else "Group", target=w, level=lv))
    students = []
    if "Students" in wb.sheetnames:
        sh_, sx = _table(wb["Students"], "Student ID")
        for x in sx:
            if not (x.get("Student ID") or x.get("Name")): continue
            g = x.get("Groups")
            students.append(dict(id=x.get("Student ID"), name=x.get("Name"), level=x.get("Level"), **{"class": x.get("Class")}, combination=x.get("Combination"),
                                 choices=[x[f"Choice {i}"] for i in (1, 2, 3) if x.get(f"Choice {i}")], merit=x.get("Merit"),
                                 groups=[s.strip() for s in str(g).split(",") if s.strip()] if g else [], note=x.get("Note") or x.get("Source")))
    combinations = []
    if "Combinations" in wb.sheetnames:
        for x in _table(wb["Combinations"], "Level")[1]:
            subs = [x[k] for k in ("Subject 1", "Subject 2", "Subject 3", "Subject 4") if x.get(k)] or \
                   [s.strip() for s in str(x.get("Subjects") or "").split("+") if s.strip()]
            if x.get("Code") or subs: combinations.append(dict(level=x.get("Level"), code=x.get("Code"), name=x.get("Name"), subjects=subs, places=x.get("Places")))
    roles = []
    if "Roles" in wb.sheetnames:
        rs = wb["Roles"]
        for x in _table(rs, "Role")[1]:
            if x.get("Role"): roles.append(dict(role=str(x["Role"]), what=x.get("What it is"), allowance=x.get("Guide allowance"), group=x.get("Group")))
        spread = next((rs.cell(r, 3).value for r in range(1, 8) if str(rs.cell(r, 1).value or "").startswith("Even spread")), None)
        if isinstance(spread, (int, float)): sc["role_spread"] = int(spread)
    rules += _room_rules_from_notes(rows, venues, rules)
    # sheets the app does not use (e.g. a year's notes) are carried through as text
    extra = []
    for ws in wb.worksheets:
        if ws.title in KNOWN_SHEETS: continue
        rows_ = [[("" if v is None else v.strftime("%H:%M") if isinstance(v, datetime.time) else v) for v in row] for row in ws.iter_rows(values_only=True)]
        while rows_ and not any(v not in ("", None) for v in rows_[-1]): rows_.pop()
        extra.append(dict(name=ws.title, rows=[[v if isinstance(v, (int, float, str)) else str(v) for v in row] for row in rows_]))
    out = dict(school=sc, day_structure=day_structure, venues=venues, classes=classes, subjects=subjects, teachers=teachers,
               blocks=blocks, lessons=lessons, rules=rules, students=students, combinations=combinations, roles=roles, extra_sheets=extra, staff_periods=staff_periods, study_periods=study_periods,
               choices=_read_choices(wb, sc, rules))
    if "Changed by hand" not in lh and PA.subjects(out): PA.adopt(out)   # an older workbook: teachers typed on a named subject's lessons are kept, not replaced
    return out

def _read_choices(wb, sc, rules):
    """the Choices sheet -> spec['choices'] (empty for a workbook without one); the mode goes to school['choices_mode']"""
    from . import choices as C
    if C.SHEET not in wb.sheetnames: return []
    ws = wb[C.SHEET]
    sc["choices_mode"] = "compare" if str(ws["B3"].value or "").strip() == C.MODES["compare"] else "fallback"
    labels = [C.rule_words({"rules": rules}, i) for i in range(len(rules))]; out = []
    taken = C.settings_rows({"rules": rules})   # a row on Settings is never the rule a choice is about
    for pos, x in enumerate(_table(ws, "No.")[1], start=1):
        kind = str(x.get("Kind") or "").strip().lower(); item = str(x.get("Item") or "").strip(); second = x.get("Second choice")
        if kind == "setting":
            what = next((s for s in SETTING_RULES if item.lower().startswith(s["label"].lower()[:30])), None)
            if what and what["number"] and str(second).strip().lstrip("-").isdigit(): second = int(str(second).strip())
            out.append(dict(kind="setting", key=what["key"] if what else None, item=item, second=second if second is not None else "", order=pos))
        elif kind == "rule":
            i = next((j for j, lab in enumerate(labels) if lab == item and j not in taken), None)
            if i is not None: taken.add(i)
            c = dict(kind="rule", rule=i, item=item, order=pos); words = str(second or "").strip()
            if words.startswith("Make it Prefer"): c["fallback"] = "Prefer"
            elif words.startswith("Drop it"): c["fallback"] = "Drop"
            elif words.startswith("Instead"):
                c["fallback"] = "Instead"; c["instead"] = _instead_row(x)
            else: c["fallback"] = None
            out.append(c)
        elif kind == "recess":
            win = [_clock(x[h]) if x.get(h) not in (None, "") and _readable(x[h]) else x.get(h) for h in ("Window from", "Window to")]
            out.append(dict(kind="recess", level=item[len("Recess for "):].strip() if item.startswith("Recess for ") else item,
                            window=win if all(w not in (None, "") for w in win) else None, order=pos))
    return out

def _readable(t):
    try: _minutes(t); return True
    except (TypeError, ValueError): return False

def _instead_row(x):
    """the Instead columns of a Choices row, read as a More rules row (None when they are all empty)"""
    r = {"scope": x.get("Applies to (kind)"), "target": x.get("Applies to"), "subject": x.get("Subject"), "rule": x.get("Rule"), "week": x.get("Week") or "Both",
         "day": x.get("Day") or "All", "from": x.get("From period"), "to": x.get("To period"), "number": x.get("Number")}
    if not any(x.get(h) not in (None, "") for h in ("Applies to (kind)", "Applies to", "Subject", "Rule", "From period", "To period", "Number", "Venues", "In words")): return None
    if names_list(x.get("Venues")): r["venues"] = names_list(x.get("Venues"))
    if r["rule"] == TYPED or x.get("In words") not in (None, ""): r["text"] = str(x.get("In words") or "").strip()
    return r

KNOWN_SHEETS = {"README", "Settings", "Period times", "Day structure", "1 Venues", "2 Classes", "3 Subjects", "4 Teachers", "Roles", "5 Blocks", "6 Lessons",
                "7 Rules", "More rules", "Choices", "Choices used", "Rule types", "Teacher availability", "Teacher-only periods", "Study periods", "Fixed lessons", "Students", "Combinations", "Lists"}

def _clock(t):
    m = _minutes(t); return f"{m // 60:02d}:{m % 60:02d}"

def parse_pattern(t):
    """lesson lengths from what the committee typed, longest first: '5x3 + 2x2' or '3, 3, 2'; None when it cannot be read"""
    t = re.sub(r"\s*[xX×*]\s*", "x", str(int(t) if isinstance(t, float) and t.is_integer() else t).strip()); out = []
    for part in filter(None, re.split(r"[+,;\s]+", t)):
        m = re.fullmatch(r"(?:(\d+)x)?(\d+)", part)
        if not m or int(m[2]) < 1 or int(m[1] or 1) < 1: return None
        out += [int(m[2])] * int(m[1] or 1)
    return sorted(out, reverse=True) or None

def pattern_text(p):
    """[3, 3, 2] -> '2x3 + 1x2'"""
    return " + ".join(f"{n}x{ln}" for ln, n in sorted(collections.Counter(int(v) for v in p).items(), reverse=True))

def _pattern_cell(v):
    if v in (None, ""): return {}
    p = parse_pattern(v)
    return dict(pattern=p) if p else dict(pattern_text=str(v))

def derive(spec):
    """add code, periods, lesson pattern, room kind to every lesson (same logic as the workbook formulas); returns problems found"""
    sc = spec["school"]; subj = {s["subject"]: s for s in spec["subjects"]}; letter = {a: b for a, b in sc["tags"]}
    seq = {}; problems = []
    for i, x in enumerate(spec["lessons"]):
        s = subj.get(x["subject"])
        if s is None: problems.append(f"Lesson row {i + 6}: subject '{x['subject']}' is not on Subjects."); continue
        p = x.get("periods_override") or (s.get("periods") or {}).get(x["level"])
        L = int(s.get("lesson_length") or sc["lesson_length"])
        full, short, L = lesson_split(p, L)
        if x.get("block"):
            k = (x["level"], x["subject"]); seq[k] = seq.get(k, 0) + 1
        else:
            seq.setdefault((x["level"], x["subject"]), seq.get((x["level"], x["subject"]), 0))
        if x.get("code_override"): code = str(x["code_override"])
        elif not x.get("block"): code = "Entire Class"
        else: code = f"{str(x['level'])[-1]}{s.get('code') or '??'}{letter.get(s.get('tag'), '')}{seq[(x['level'], x['subject'])]}"
        x.update(code=code, periods=int(p or 0), full=full, short=short, length=L, room_kind=s.get("room_kind") or ("classroom" if x.get("block") or x.get("code_override") else None),
                 tag=s.get("tag") or "-", dept=s.get("dept"))
        if x.get("pattern") and sum(int(v) for v in x["pattern"]) != x["periods"]:   # lengths set by hand no longer add up: back to the usual split
            problems.append(f"Lesson row {i + 6}: {x['subject']} ({code}): lesson pattern {pattern_text(x['pattern'])} adds up to {sum(int(v) for v in x['pattern'])} periods, not {x['periods']}, so the usual split is used.")
            x.pop("pattern")
        if x.get("pattern_text"): problems.append(f"Lesson row {i + 6}: {x['subject']} ({code}): could not read the lesson pattern '{x['pattern_text']}' (write it like 5x3 + 2x2), so the usual split is used.")
        if not p: problems.append(f"Lesson row {i + 6}: {x['subject']} has no periods for {x['level']}.")
        if not x["classes"]: problems.append(f"Lesson row {i + 6}: no class.")
        if not x["teachers"]: problems.append(f"Lesson row {i + 6}: no teacher ({x['subject']} {', '.join(x['classes'])}).")
    problems += [f"Venue row {i + 6}: {text}" for i, text, _ in venue_problems(spec)]   # the sheet row: 1 Venues' data starts on row 6, as Lessons'
    spec["rules"] = rules_with_staff(spec)   # the teacher-only periods' block-outs come last: the solver, step 7's sums and the rule check follow them
    return problems
