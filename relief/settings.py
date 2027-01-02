"""Relief settings: the rules, the limits, the times, the school calendar. One JSON file under DATA/relief. The lists of who is
on management, on the relief team and on the extra staff moved into the accounts: what the file still holds of them is kept
as it was, for the record, and never read; so is the old fill time (times.fill_at). What the times mean for school hours is
relief/hours.py's. Each term carries a lasting mark, "id" (8 hex characters), for what is filed under a term: it stays
through a rename and new dates."""
import datetime, json, os, re, secrets, threading
from zoneinfo import ZoneInfo

import store
from relief import inschool as _inschool
from relief import people as _people
from accounts import people as _accounts

PATH = os.path.join(store.DATA, "relief", "settings.json")
_LOCK = threading.Lock()

DEFAULT_RULES = [
    "Use planned relief first.",
    "Then Flexi Adjunct Teachers: no more than 3 relief periods a day each; match the subject where possible; spread their relief over the week.",
    "Then other teachers, most periods left first (allowance less lessons, other duties and relief in the two weeks); if tied, whoever has had less relief this term; spread over the week.",
]
# the app's own rule as it was before the periods left: a saved list that still has it word for word gets the new one
OLD_RULE = "Then other teachers, lightest week first (teaching periods plus relief periods this week); if tied, whoever has had less relief this term; spread over the week."
# the message the relief team pastes in WhatsApp: {date} (the day shown) and {name} (who is on duty) are filled in by the page
WHATSAPP = """Dear colleagues,
Relief notifications for today ({date}) have been sent out.

Please check your telegram/ICON to find out if you have been deployed for today.

If you are deployed, please acknowledge by pressing the acknowledgement button at the bottom of the notification before 7.30 am.

Kindly note that timely acknowledgement is important to ensure smooth deployment of relief arrangements.

Should you encounter any issues, please inform the Relief Comm on duty ({name}) before 7.30 am.

Thank you."""
WHATSAPP_MOST = 2000
_TIME = re.compile(r"\A([01]\d|2[0-3]):[0-5]\d\Z")
_MARK = re.compile(r"\A[0-9a-f]{8}\Z")     # a term's mark, as they are made
UNREAD = "The settings could not be read. Reload the page and try again."
NAMELESS = "Give each term and holiday a name."
FORMULA = ("=", "+", "-", "@", "\t", "\r")     # what a spreadsheet reads as the start of a formula
ORDER = "The morning message comes at or before the earliest send-out, and both before the cut-off."
CHANGED = "{name} saved these settings after you opened this page, so nothing was saved. Reload the page, then make your change again."
HEAD_ORDER = "The heads' last reminder comes before the AI starts picking."
HEAD_DAYS = "The heads are reminded from 1 to 10 school days before, the first time earlier than the second."
TIMES = (("weekly_at", "Weekly summary at"), ("morning_at", "Morning message to the relief team at"),
         ("send_from", "Earliest send-out to relief teachers"), ("cut_off", "Cut-off for the day's relief"),
         ("work_at", "Remind the absent teacher to set work at"),
         ("pick_from", "The AI starts picking at"), ("head_at", "Remind the two heads at"), ("head_eve", "The heads' last reminder at"))   # the times a save checks, and their labels


def _fat_role(pub):
    for r in (((pub or {}).get("model") or {}).get("setup") or {}).get("roles") or []:
        name = str(r.get("role") or "").strip()
        if name and "adjunct" in (name + " " + str(r.get("what") or "")).lower(): return name
    return ""


def role_names(pub) -> list:
    """the role names of the published setup (its roles and every teacher's role), stripped, sorted, none empty"""
    setup = (((pub or {}).get("model") or {}).get("setup") or {})
    names = {str(r.get("role") or "").strip() for r in setup.get("roles") or []} | {str(t.get("role") or "").strip() for t in setup.get("teachers") or []}
    return sorted(names - {""})


def defaults(pub) -> dict:
    return dict(fat_role=_fat_role(pub), rules=list(DEFAULT_RULES),
                limits=dict(fat_per_day=3, other_per_day=None, never=[]),
                times=dict(report_after=30, weekly_day="Fri", weekly_at="15:00",
                           morning_at="06:30", send_from="06:45", cut_off="14:00", work_at="07:30", pick_from="19:00", head_first=3, head_second=1, head_at="07:30", head_eve="18:00"),
                ask_change=False, whatsapp=WHATSAPP, heads={}, heads_at={}, left_out=[],
                calendar=dict(terms=[], holidays=[]), saved_at=None, saved_by=None)


def _merged(pub, saved) -> dict:
    d = defaults(pub)
    if not isinstance(saved, dict): return d   # valid JSON of the wrong shape: start from the defaults
    for k, v in saved.items():
        if k in ("limits", "times") and isinstance(v, dict): d[k].update(v)
        elif k in d: d[k] = v
    if isinstance(d["rules"], list): d["rules"] = [DEFAULT_RULES[2] if r == OLD_RULE else r for r in d["rules"]]
    return d


SINCE = ("ask_change", "whatsapp", "heads", "left_out")  # heads: {department: the one or two who assign its relief}; heads_at: when each department's last changed
                  # a page open since before these were settings does not send them: save keeps what is saved
NO_ONE_OUT = "Choose who to leave out of relief."
KEPT = ("management", "team", "extra_staff")      # the old lists: stored untouched, never read
KEPT_TIMES = ("fill_at", "remind_at", "report_every", "work_eve", "work_day")   # old times: kept in the file by save, never read


def unreadable() -> bool:
    """the settings file is there but cannot be read as settings: load() then gives the defaults, with no terms, for a caller that must not take that as nothing set"""
    try:
        with open(PATH, encoding="utf-8") as f: return not isinstance(json.load(f), dict)
    except FileNotFoundError: return False
    except (OSError, ValueError): return True


def load(pub) -> dict:
    """the settings in force; in_hours: the confirmed scheduled hours, from their own record (inschool.confirmed), never saved here"""
    d = _merged(pub, store.read_json(PATH, {}))
    for k in KEPT: d.pop(k, None)
    for k in KEPT_TIMES:
        if isinstance(d["times"], dict): d["times"].pop(k, None)     # times of the wrong shape stay as they are, as before
    staff = _accounts.staff(pub)
    known = {p["name"] for p in staff}
    d["heads"], d["heads_missing"] = _heads_now(d["heads"], _can_head(staff))
    if not isinstance(d["heads_at"], dict): d["heads_at"] = {}
    missing = []
    def keep(names):
        out = []
        for n in names:
            if n in known: out.append(n)
            elif n not in missing: missing.append(n)
        return out
    d["limits"]["never"] = keep(d["limits"].get("never") or [])
    lines = [x for x in (d["left_out"] if isinstance(d["left_out"], list) else []) if _is_line(x)]
    d["left_out"] = [dict(who=x["who"], start=x["start"], end=x["end"], note=x["note"] if isinstance(x.get("note"), str) else "") for x in lines if keep([x["who"]])]
    d["missing"] = missing
    d["in_hours"] = _inschool.confirmed()
    return d


def _is_line(x) -> bool:
    """a line of left_out as saved: who, and a first and last day"""
    return isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ("who", "start", "end")) and bool(_date(x.get("start")) and _date(x.get("end")))


def out_until(settings, name, iso) -> str:
    """name is left out of relief on iso (a lesson's date, not the day of asking): the last day of the line it falls in (the latest,
    of several), as ISO; else "". The lead, 31 December 2026: relief already approved to them stays (cover.holds)"""
    return max((x["end"] for x in settings.get("left_out") or [] if _is_line(x) and x["who"] == name and x["start"] <= iso <= x["end"]), default="")


def _can_head(staff):
    """who of the staff may be one of a department's two heads: school leaders, HODs and SHs not switched off"""
    return {p["name"] for p in staff if p["group"] in _accounts.MANAGEMENT and not p["off"]}


def can_head(pub) -> list: return sorted(_can_head(_accounts.staff(pub)))


def _heads_now(saved, able):
    """({department: its heads who may be one still}, those who may not, each once), from what is stored, whatever its shape"""
    out, gone = {}, []
    for dept, names in (saved.items() if isinstance(saved, dict) else ()):
        names = [n for n in names if isinstance(n, str)] if isinstance(names, list) else []
        if any(n in able for n in names): out[dept] = [n for n in names if n in able]
        gone += [n for n in names if n not in able and n not in gone]
    return out, gone


def _check_heads(v, able):
    """the heads as sent, clean: names stripped, each once in a department, a department with none left out"""
    out = {}
    for dept, names in v.items():
        if not isinstance(names, list): raise ValueError(UNREAD)
        names = list(dict.fromkeys(n for n in map(_text, names) if n))
        if len(names) > 2: raise ValueError(f"Choose at most two heads for {dept}.")
        for n in names:
            if n not in able: raise ValueError(f"{n} is not a school leader, HOD or SH.")
        if names: out[dept] = names
    return out


def rename_heads(moves) -> bool:
    """whoever's name changed at a publish (moves: {old: new}) stays a head, on the never list and left out -> whether anything changed"""
    with _LOCK:
        saved = store.read_json(PATH, None)
        if not isinstance(saved, dict): return False
        def names(v): return [moves.get(n, n) if isinstance(n, str) else n for n in v] if isinstance(v, list) else v
        new, heads, limits, out = dict(saved), saved.get("heads"), saved.get("limits"), saved.get("left_out")
        if isinstance(heads, dict): new["heads"] = {k: names(v) for k, v in heads.items()}
        if isinstance(limits, dict) and "never" in limits: new["limits"] = dict(limits, never=names(limits["never"]))
        if isinstance(out, list): new["left_out"] = [dict(x, who=moves.get(x["who"], x["who"])) if isinstance(x, dict) and isinstance(x.get("who"), str) else x for x in out]
        if new == saved: return False
        store.write_json(PATH, new)
        return True


def calendar(pub) -> dict:
    """the school calendar alone, as load(pub)["calendar"] holds it, without listing the staff (the store reads it every time the settings file changes)"""
    return _merged(pub, store.read_json(PATH, {}))["calendar"]


def _stamp():
    return datetime.datetime.now(ZoneInfo(os.environ.get("SCHOOL_TZ") or "Asia/Singapore")).isoformat(timespec="seconds")


def _date(s):
    try: return datetime.date.fromisoformat(str(s))
    except ValueError: return None


def _of(d, key, typ, default):
    """d[key] when it is a typ, default when the key is absent; anything else (None too) is the wrong JSON type"""
    if key not in d: return default
    if not isinstance(d[key], typ): raise ValueError(UNREAD)
    return d[key]


def _text(v):
    """a text value stripped; None is empty; a number, list or object is the wrong JSON type"""
    if v is None: return ""
    if not isinstance(v, str): raise ValueError(UNREAD)
    return v.strip()


def _int_in(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _check(new, pub):
    """-> the clean dict to save; ValueError(one plain sentence) on the first problem. A key left out takes its default;
    a value of the wrong JSON type (a list where an object belongs, None where a list belongs) is UNREAD"""
    if not isinstance(new, dict): raise ValueError(UNREAD)
    base = defaults(pub)
    staff = _accounts.staff(pub)
    known = {p["name"] for p in staff}
    heads = _check_heads(_of(new, "heads", dict, {}), _can_head(staff))
    limits = _of(new, "limits", dict, {})
    never = []
    for n in _of(limits, "never", list, []):
        n = _text(n)
        if n not in known: raise ValueError(f"{n} is not on the published timetable or the staff list.")
        if n not in never: never.append(n)
    left_out = []
    for x in _of(new, "left_out", list, []):
        if not isinstance(x, dict): raise ValueError(UNREAD)
        who, note = _text(x.get("who")), _text(x.get("note"))
        if not who: raise ValueError(NO_ONE_OUT)
        if who not in known: raise ValueError(f"{who} is not on the published timetable or the staff list.")
        a, b = _date(x.get("start")), _date(x.get("end"))
        if not a or not b: raise ValueError(f"Give the first and last day {who} is left out of relief.")
        if b < a: raise ValueError(f"The last day {who} is left out is before the first.")
        if len(note) > 100: raise ValueError("Keep a note under 100 characters.")
        left_out.append(dict(who=who, start=a.isoformat(), end=b.isoformat(), note=note))
    role = _text(new.get("fat_role"))
    if role and role not in role_names(pub): raise ValueError(f"There is no role {role} on step 4.")
    rules = [_text(r) for r in _of(new, "rules", list, base["rules"])]
    if len(rules) > 20 or any(not r or len(r) > 300 for r in rules):
        raise ValueError("Keep each rule under 300 characters, at most 20 rules, none empty.")
    lim = dict(base["limits"]); lim.update(limits)
    for k in ("fat_per_day", "other_per_day"):
        if lim[k] is not None and not _int_in(lim[k], 1, 20): raise ValueError("A daily limit is a whole number from 1 to 20, or empty.")
    times = dict(base["times"]); times.update(_of(new, "times", dict, {}))
    for k, label in TIMES:
        if times[k] is None or str(times[k]).strip() == "": raise ValueError(f"Give a time for {label}.")
        if not _TIME.match(str(times[k])): raise ValueError(f"{times[k]} is not a time like 15:00.")
    if not times["morning_at"] <= times["send_from"] < times["cut_off"]: raise ValueError(ORDER)
    if not times["head_eve"] < times["pick_from"]: raise ValueError(HEAD_ORDER)
    if not all(_int_in(times[k], 1, 10) for k in ("head_first", "head_second")) or times["head_first"] <= times["head_second"]: raise ValueError(HEAD_DAYS)
    if not _int_in(times["report_after"], 5, 60): raise ValueError("Report 5 to 60 minutes after the send-out.")
    if times["weekly_day"] not in ("Mon", "Tue", "Wed", "Thu", "Fri"): raise ValueError("The weekly summary goes out on a weekday.")
    ask = _of(new, "ask_change", bool, base["ask_change"])
    whatsapp = _text(new.get("whatsapp")).replace("\r\n", "\n") or WHATSAPP          # emptied: the first wording again
    if len(whatsapp) > WHATSAPP_MOST: raise ValueError(f"Keep the WhatsApp message under {WHATSAPP_MOST} characters.")
    cal = _of(new, "calendar", dict, {})
    two = int((((pub or {}).get("model") or {}).get("school") or {}).get("weeks") or 1) == 2
    terms = []
    for tm in _of(cal, "terms", list, []):
        if not isinstance(tm, dict): raise ValueError(UNREAD)
        name = _text(tm.get("name"))
        if not name: raise ValueError(NAMELESS)
        a, b = _date(tm.get("start")), _date(tm.get("end"))
        if not a or not b or a > b: raise ValueError(f"Check the dates of {name}.")
        terms.append((a, b, name, tm))
    terms.sort(key=lambda x: x[0])
    for i in range(1, len(terms)):
        if terms[i][0] <= terms[i - 1][1]: raise ValueError(f"Check the dates of {terms[i][2]}.")
    clean_terms = []
    for a, b, name, tm in terms:
        if two and tm.get("starts_as") not in ("Odd", "Even"): raise ValueError(f"Say whether {name} starts in an Odd or an Even week.")
        clean_terms.append(dict(name=name, start=a.isoformat(), end=b.isoformat(), starts_as=tm.get("starts_as") if tm.get("starts_as") in ("Odd", "Even") else None, open=tm.get("open") is True))
        if "id" in tm: clean_terms[-1]["id"] = tm["id"] if isinstance(tm["id"], str) else None     # as sent: save says whether it is taken
    holidays = []
    for h in _of(cal, "holidays", list, []):
        if not isinstance(h, dict): raise ValueError(UNREAD)
        name = _text(h.get("name"))
        if not name: raise ValueError(NAMELESS)
        a, b = _date(h.get("start")), _date(h.get("end") or h.get("start"))
        if not a or not b or b < a: raise ValueError(f"Check the dates of {name}.")
        holidays.append(dict(start=a.isoformat(), end=b.isoformat(), name=name))
    return dict(fat_role=role, rules=rules,
                limits=dict(fat_per_day=lim["fat_per_day"], other_per_day=lim["other_per_day"], never=never),
                times={k: times[k] for k in base["times"]}, ask_change=ask, whatsapp=whatsapp, heads=heads, left_out=left_out,
                calendar=dict(terms=clean_terms, holidays=holidays))


def _marked(tm) -> bool: return isinstance(tm.get("id"), str) and tm["id"] != ""


def _saved_terms(saved):
    """the terms of a settings file as read; None when it holds no saved calendar to check against (missing, unreadable or of
    another shape)"""
    cal = saved.get("calendar") if isinstance(saved, dict) else None
    terms = cal.get("terms") if isinstance(cal, dict) else None
    return [tm for tm in terms if isinstance(tm, dict)] if isinstance(terms, list) else None


def _new_mark(taken) -> str:
    """a mark that is not in taken, and is added to it"""
    while True:
        mark = secrets.token_hex(4)
        if mark not in taken:
            taken.add(mark); return mark


def _same_start(tm, old) -> bool: return _date(old.get("start")) == _date(tm["start"])


def _same_name(tm, old) -> bool:
    """the same name, and dates that overlap"""
    a, b = _date(old.get("start")), _date(old.get("end"))
    return old.get("name") == tm["name"] and bool(a and b) and a <= _date(tm["end"]) and _date(tm["start"]) <= b


def _mark(terms, saved):
    """settles the mark of each of terms (clean, about to be saved) against the saved file's terms (_saved_terms). A sent mark
    that is saved is kept; with no saved calendar (saved is None) a well formed one sent once is kept, so that losing the settings
    does not also lose what is filed under the term. A term sent with no "id" at all (a page open since before there were marks)
    takes the mark of a saved term with the same start, else the same name and overlapping dates. An "id" that is there but
    empty or None says the term is new. Each saved mark is used once; every other term is given a new one"""
    keyless = [tm for tm in terms if "id" not in tm]
    sent = [tm.pop("id", None) for tm in terms]
    if saved is None: free = {m: {} for m in sent if m and _MARK.match(m) and sent.count(m) == 1}
    else: free = {old["id"]: old for old in saved if _marked(old)}
    taken = set(free)
    for tm, mark in zip(terms, sent):
        if mark in free:
            tm["id"] = mark; del free[mark]
    for tm in keyless:
        found = next((m for same in (_same_start, _same_name) for m, old in free.items() if same(tm, old)), None)
        if found:
            tm["id"] = found; del free[found]
    for tm in terms:
        if "id" not in tm: tm["id"] = _new_mark(taken)


def ensure_term_ids(pub) -> None:
    """gives a mark to each saved term that has none, changing nothing else. Nothing is written when no saved term lacks one, and
    so never over a missing file, one that cannot be read, or one of another shape"""
    with _LOCK:
        saved = store.read_json(PATH, None)
        terms = _saved_terms(saved) or []
        bare = [tm for tm in terms if not _marked(tm)]
        if not bare: return
        taken = {tm["id"] for tm in terms if _marked(tm)}
        for tm in bare: tm["id"] = _new_mark(taken)
        store.write_json(PATH, saved)


def _with_saved_times(new, old):
    """new with the saved time for each one it does not send, so that a page open since before a time was a setting never puts it
    back to its default"""
    was, sent = old.get("times") if isinstance(old, dict) else None, new.get("times", {}) if isinstance(new, dict) else None
    if not isinstance(was, dict) or not isinstance(sent, dict): return new
    first, labelled = defaults(None)["times"], dict(TIMES)
    def good(k): return k in was and type(was[k]) is type(first[k]) and (k not in labelled or _TIME.match(was[k]))
    return dict(new, times={**{k: was[k] for k in first if good(k)}, **sent})


def save(new, pub, by):
    with _LOCK:
        old = store.read_json(PATH, {})
        # the page sends all of it back as it read it: one opened before another save would take that away, the heads (who may assign) too
        if isinstance(new, dict) and "heads" in new and "saved_at" in new and isinstance(old, dict) and new["saved_at"] != old.get("saved_at"):
            raise ValueError(CHANGED.format(name=old.get("saved_by") or "Somebody"))
        clean = _check(_with_saved_times(new, old), pub)
        clean.update(saved_at=store.now(), saved_by=by)
        _mark(clean["calendar"]["terms"], _saved_terms(old))
        if isinstance(old, dict):
            for k in KEPT + tuple(k for k in SINCE if k not in new):
                if k in old: clean[k] = old[k]
            was = old.get("times") if isinstance(old.get("times"), dict) else {}
            clean["times"].update({k: was[k] for k in KEPT_TIMES if k in was})
        had, at = ((old.get(k) if isinstance(old, dict) and isinstance(old.get(k), dict) else {}) for k in ("heads", "heads_at"))
        clean["heads_at"] = {k: at.get(k) if had.get(k) == v and k in at else _stamp() for k, v in clean["heads"].items()}
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        store.write_json(PATH, clean)
    return load(pub)
