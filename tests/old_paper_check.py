"""The check of paper times as it was before it named the papers of each line (31 December 2026), kept so the tests can compare."""
import datetime
from exams import days as _days
from exams.papers import _students, ends, label, who_sits
from relief.calendar import school_day


def old_check(sched, model, cal, rules=None) -> dict:
    """errors and warnings on the paper times; rules: the exams settings' rules (arrive, stay), the defaults when None"""
    if rules is None:
        from exams import settings as _settings
        rules = _settings.defaults()["rules"]
    arrive, stay = rules.get("arrive") or 0, rules.get("stay") or 0
    errors, warnings = [], []
    dts = {d["date"]: d for d in _days.dates(sched, cal, model)}
    bnds = _days.bounds(model)
    day0, day1 = (bnds[0][0], bnds[-1][1]) if bnds else (0, 24 * 60)
    access = {a["student"]: a for a in sched.get("access") or [] if isinstance(a, dict) and a.get("student")}
    times = sched.get("times") or {}
    min_break, max_papers = times.get("min_break", 20), times.get("max_papers", 2)
    ok, edges = [], []
    for p in sched.get("papers") or []:
        lb = label(p)
        try:
            day = datetime.date.fromisoformat(p["date"])
            st = _days.minutes(p["start"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{lb} needs a date and a start time.")
            continue
        if school_day(cal, model["days"], day) is None:
            errors.append(f"{lb} is on {p['date']}, which is not a school day.")
            continue
        if p.get("who") in ("level", "groups"):
            e = dts.get(p["date"])
            if e is None or p.get("level") not in e["levels"]:
                errors.append(f"{lb} is on {p['date']}, which is not one of {p.get('level')}'s exam days.")
                continue
            if st < e["start"] or st + p["minutes"] > e["end"]:
                errors.append(f"{lb} runs outside {p.get('level')}'s exam time on {p['date']} "
                              f"({_days.hhmm(e['start'])}–{_days.hhmm(e['end'])}).")
            else:
                if e["start"] > day0 and st - e["start"] < arrive:
                    warnings.append(f"{lb} starts at {_days.hhmm(st)}, less than {arrive} minutes after the exam time begins: "
                                    f"rooms of lessons just before may be busy.")
                if e["end"] < day1 and e["end"] - (st + p["minutes"]) < stay:
                    warnings.append(f"{lb} ends at {_days.hhmm(st + p['minutes'])}, less than {stay} minutes before the exam time "
                                    f"ends: rooms of lessons just after may be busy.")
                if e["end"] < day1:
                    edges.append((p, e["end"]))
        ok.append(p)
    groups = {}
    for p in sched.get("papers") or []:
        if str(p.get("together") or "").strip() and p.get("date") and p.get("start"):
            groups.setdefault(p["together"].strip(), []).append(p)
    for name, ps in groups.items():
        for q in ps[1:]:
            if (q["date"], q["start"]) != (ps[0]["date"], ps[0]["start"]):
                errors.append(f"{label(ps[0])} and {label(q)} share “{name}” but start at different times.")
    sits = {id(p): set(who_sits(p, model)) for p in ok}
    for p, end in edges:
        late = sum(1 for sid in sits[id(p)] if sid in access and ends(p, sid, access) > end)
        if late:
            warnings.append(f"{_students(late, 'with extra time finishes', 'with extra time finish')} {label(p)} after the exam time "
                            f"ends on {p['date']}.")
    for date in sorted({p["date"] for p in ok}):
        ps = sorted((p for p in ok if p["date"] == date), key=lambda p: _days.minutes(p["start"]))
        count = {}
        for p in ps:
            for sid in sits[id(p)]:
                count[sid] = count.get(sid, 0) + 1
        by_k = {}
        for sid, k in count.items():
            if k > max_papers:
                by_k.setdefault(k, []).append(sid)
        for k in sorted(by_k):
            n = len(by_k[k])
            warnings.append(f"{_students(n, 'has', 'have')} {k} papers on {date}.")
        for i, a in enumerate(ps):
            for b in ps[i + 1:]:
                sa, sb = _days.minutes(a["start"]), _days.minutes(b["start"])
                clash, close = 0, 0
                for sid in sits[id(a)] & sits[id(b)]:
                    ea, eb = ends(a, sid, access), ends(b, sid, access)
                    if sa < eb and sb < ea:
                        clash += 1
                    elif 0 <= sb - ea < min_break:
                        close += 1
                if clash:
                    errors.append(f"{_students(clash, 'has', 'have')} {label(a)} and {label(b)} "
                                  f"at the same time on {date}.")
                if close:
                    warnings.append(f"{_students(close, 'has', 'have')} less than {min_break} minutes "
                                    f"between {label(a)} and {label(b)} on {date}.")
    pub = dict(model=model)
    for date, e in dts.items():
        if e["day"] is None:
            continue
        n = _days.edge_cuts(_days.day_view(pub, cal, sched, date))
        if n:
            warnings.append(f"On {date} the exam time ends in the middle of {n} {'lesson' if n == 1 else 'lessons'}.")
    return dict(errors=errors, warnings=warnings)
