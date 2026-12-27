"""Study periods: spec["study_periods"], time for students to study on their own, with no teacher and no room.

They add nothing to the rules or the lessons. A row is dict(_id, name, classes, groups, week, days, times); no groups means the
whole class. A lesson of those students at that time wins: the box is left out for them, and step 8 warns."""
from .spec import staff_row_days, staff_day, staff_day_indexes, staff_days_text, clock12, _clock_min, _slist, _sstr


def study_rows(spec):
    """the rows of spec['study_periods'] that are dicts; [] when the key is missing or not a list"""
    v = (spec or {}).get("study_periods")
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _classes(spec, row):
    """the row's classes that are on step 2, each once"""
    have = {str(c.get("class") or "").strip() for c in (spec or {}).get("classes") or [] if isinstance(c, dict)}
    return [c for c in dict.fromkeys(_slist(row.get("classes"))) if c in have]


def _day(spec):
    """(start in minutes after midnight, period length, periods a day), or None when the setup does not say"""
    sc = (spec or {}).get("school") or {}
    try: st, pl, NP = _clock_min(str(sc.get("start_time"))), int(sc.get("period_minutes")), int(sc.get("periods_per_day"))
    except (TypeError, ValueError): return None
    return None if st is None or pl <= 0 or NP <= 0 else (st, pl, NP)


def _minutes(row):
    """(from, to) in minutes after midnight, None for what is not a time"""
    tm = row.get("times") if isinstance(row.get("times"), (list, tuple)) and len(row.get("times")) == 2 else [None, None]
    return _clock_min(tm[0]), _clock_min(tm[1])


def study_faults(spec, row):
    """[(hard, sentence)] for a row: soft ones (classes or days that mean nothing) first, then hard ones, which hide the row"""
    have = set(_classes(spec, row))
    out = [(False, f"{x} is not on step 2.") for x in _slist(row.get("classes")) if x not in have]
    out += [(False, f"{x} is not a weekday.") for x in _slist(row.get("days")) if staff_day(x) is None]
    name = _sstr(row.get("name")).strip()
    if not name: out.append((True, "It has no name."))
    if len(name) > 60: out.append((True, "Its name is longer than 60 letters."))
    if not have: out.append((True, "No class is in it."))
    if not staff_row_days(row): out.append((True, "It has no day."))
    (a, b), day = _minutes(row), _day(spec)
    if a is None or b is None: out.append((True, "Its From and To times are not times."))
    elif b <= a: out.append((True, "Its To time is not after its From time."))
    elif day and (b <= day[0] or a >= day[0] + day[2] * day[1]): out.append((True, "It is outside the school day."))
    return out


def study_items(spec):
    """one dict per row without a hard fault, per weekday: periods are the first and last period the times overlap"""
    day = _day(spec)
    if not day: return []
    st, pl, NP = day
    try: one_week = int(spec["school"].get("weeks")) == 1
    except (TypeError, ValueError): one_week = False
    out = []
    for i, row in enumerate(study_rows(spec)):
        if any(h for h, _ in study_faults(spec, row)): continue
        a, b = _minutes(row)
        wk = row.get("week") if row.get("week") in ("Odd", "Even") and not one_week else "Both"
        for d in staff_row_days(row):
            out.append(dict(id=f"sp.{row.get('_id') or i}.{d}".replace(":", " "), row=i, name=row["name"].strip(), classes=_classes(spec, row),
                            groups=list(dict.fromkeys(_slist(row.get("groups")))), week=wk, day=d, times=[row["times"][0].strip(), row["times"][1].strip()],
                            minutes=(a, b), periods=(max(0, (a - st) // pl), min(NP - 1, -(-(b - st) // pl) - 1))))
    return out


def study_when(row):
    """the end of the legend line: week and days · from to to"""
    a, b = (clock12(v) for v in (list(row.get("times") or []) + [None, None])[:2])
    return f"{staff_days_text(row.get('week'), staff_row_days(row))} · {a} to {b}"

def study_line(row, groups):
    """the legend line: name · the groups (or "whole class") · week and days · from to to"""
    return " · ".join([_sstr(row.get("name")).strip(), ", ".join(groups) or "whole class", study_when(row)])


def _free(m, spec):
    """for each item and each model day it falls on: (item, d, who, taken). who = {class: [its free groups]}, [] for the whole class;
    taken = [(class, group or "" for the whole class, the first lesson in the way)]"""
    from .export import ENTIRE, _for_student, student_rows   # here, not at the top: export imports this module
    items = study_items(spec)
    if not items: return
    students = {}
    for s in m.get("students") or []: students.setdefault(s["cls"], []).append(s)
    has = {}   # group -> the classes it counts for: those of its listed students and of its lessons on any day
    for s in m.get("students") or []:
        for g in s["groups"]: has.setdefault(g, set()).add(s["cls"])
    for x in m["lessons"]: has.setdefault(x["group"], set()).update(x["classes"])
    order = lambda x: (x["p"], x["id"])
    for it in items:
        first, last = it["periods"]
        for d in staff_day_indexes(m["days"], it):
            over = sorted((x for x in m["lessons"] if x["d"] == d and x["p"] <= last and x["p"] + x["n"] > first), key=order)   # once per item and day
            short, who, taken = dict(lessons=over), {}, []
            for c in it["classes"]:
                held = [x for x in over if c in x["classes"] and _for_student(x, c)]
                if not it["groups"]:
                    if held: taken.append((c, "", held[0]))
                    else: who[c] = []
                    continue
                free = []
                for g in it["groups"]:
                    if g in has and c not in has[g]: continue   # another class's group; one with no student and no lesson at all counts for every class of the row
                    theirs = [student_rows(short, c, s["groups"]) for s in students.get(c, ()) if g in s["groups"]]
                    if theirs: way = [] if not all(theirs) else [min((rows[0] for rows in theirs), key=order)]   # free when one of them has nothing then
                    else: way = [x for x in held if x["group"] in (ENTIRE, g)]                                  # none listed: the lessons decide
                    if way: taken.append((c, g, way[0]))
                    else: free.append(g)
                if free: who[c] = free
            yield it, d, who, taken


def study_cells(m):
    """the study periods as they fall on the model's days, from the setup kept in the model: one dict per item and per day that somebody is
    free, dict(d, p, n, name, t0, t1, m0, m1, who, row): who = {class: [its free groups]}, [] meaning the whole class; row = the row's index.
    A model with no setup has none."""
    setup = m.get("setup") if isinstance(m, dict) else None
    if not isinstance(setup, dict): return []
    return [dict(d=d, p=it["periods"][0], n=it["periods"][1] - it["periods"][0] + 1, name=it["name"], t0=clock12(it["times"][0]), t1=clock12(it["times"][1]),
                 m0=it["minutes"][0], m1=it["minutes"][1], who=who, row=it["row"]) for it, d, who, _ in _free(m, setup) if who]


def study_warnings(m, spec):
    """step 8's warnings: one for each class and group (or whole class) that a lesson takes out of a study period"""
    from .verify import warning
    rows, out = study_rows(spec), []
    for it, d, _, taken in _free(m, spec):
        rid = str(rows[it["row"]].get("_id") or it["row"]).replace(":", " ")
        a, b = (clock12(v) for v in it["times"]); first = it["periods"][0]
        for c, g, x in taken:
            text = f"{g or c} has {x['subject']} on {m['days'][d]} period {max(x['p'], first)} during {it['name']} ({a} to {b})."
            out.append(warning(f"rule:study-{rid}:{x['id']}|{c}|{g}|{d}", "rule", text, "Prefer", c,
                               dict(cls=c, day=m["days"][d], period=x["p"], id=x["id"], row=x["group"])))
    return out
