"""What a person may do, worked out from their record each time (never from the cookie)."""
import datetime
import os
from zoneinfo import ZoneInfo

STRONG = {"password", "google", "hub"}   # hub: signed in from the school's hub, by a link on the record (accounts/hub.py)
_SHARED = {
    "committee": {"committee", "setup", "timetable", "files", "history", "codes", "relief.settings", "relief.save", "options", "options.manage"},
    "head": {"setup", "timetable", "files"},
    "teacher": {"timetable", "files"},
    "student": {"timetable"},
}

def school_today():
    """the school's date: the server runs on UTC, so its own date turns at 8 in the morning school time (SCHOOL_TZ, as
    relief's lessons read it). An Exam or Events committee extra ends at midnight school time after its last day"""
    return datetime.datetime.now(ZoneInfo(os.environ.get("SCHOOL_TZ") or "Asia/Singapore")).date()

def rights(person, via, shared=None, today=None):
    if via == "personal": return frozenset({"own"})
    if person is None:
        return frozenset(_SHARED.get(shared, ())) if via == "shared" else frozenset()
    if person.get("off"): return frozenset()
    g, ex = person.get("group"), person.get("extras") or {}
    r = {"timetable", "files"}
    if g in ("teacher", "leader", "hod", "sh") or ex.get("timetable"): r.add("relief")
    if g == "executive": r.add("relief" if person.get("teaches") else "absence.own")   # EAS staff: their own absences, no relief (relief/away.py); one who teaches asks for relief
    if g in ("leader", "hod", "sh"): r |= {"relief.view", "relief.plan", "relief.settings"}
    if ex.get("timetable"): r |= {"relief.settings", "relief.save"}
    if ex.get("relief"): r |= {"relief", "relief.view", "relief.plan", "relief.settings", "relief.save", "relief.team"}
    on = (today or school_today()).isoformat()
    for k in ("exams", "events"):
        if ex.get(k) and ex[k] >= on: r.add(k)
    if via in STRONG:
        if ex.get("timetable"):
            r |= {"committee", "setup", "history", "codes", "options", "options.manage"}
            if ex.get("admin"): r.add("admin")
        if ex.get("options"): r.add("options")   # the Timetable options tick: look and compare only, and only signed in by name
        if g in ("hod", "sh"): r |= {"setup", "history.dept", "staff.reset", "views"}   # views: a head's own saved timetable views
    r.add("codes.look")   # a student's forgotten code, looked up by anyone signed in by name (each look-up is recorded)
    r.add("history.own")   # anyone signed in by name can change something (ask for relief, start an event), so sees their own history
    return frozenset(r)

def sees_all(person, today=None):
    """the whole published timetable (every teacher, room and student, Who's free) once staff codes are off: management
    (School leader, HOD, SH) and anyone with a committee tick (timetable, relief, admin, or exams or events until today or later).
    Everyone else signed in by name sees their own timetable and the classes"""
    if not person: return False
    g, ex = person.get("group"), person.get("extras") or {}
    if g in ("leader", "hod", "sh") or ex.get("timetable") or ex.get("relief") or ex.get("admin"): return True
    on = (today or school_today()).isoformat()
    return any(ex.get(k) and ex[k] >= on for k in ("exams", "events"))

def sees_load(person):
    """the teachers' load on the published timetable (periods a cycle, allowance, most in a day, periods taught on Who's free):
    management and the timetable committee; a teacher who sees the whole timetable does not"""
    return bool(person) and (person.get("group") in ("leader", "hod", "sh") or bool((person.get("extras") or {}).get("timetable")))

def _day(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b %Y')}"

def gives(person, depts, today=None):
    """what a person's role and committees let them do, as sentences worked out from rights() itself, so the admin page never
    promises what the server refuses. strong: a line a shared code does not give (it needs a password or a Google account).
    depts: their own ticked departments (matter on the head's Setup line only)"""
    if person.get("off"): return [{"text": "Nothing: switched off, so they cannot sign in.", "strong": False}]
    r = rights(person, "password", today=today)
    out = [{"text": "Sees the published timetable and the files.", "strong": False}]
    def add(text, strong=False): out.append({"text": text, "strong": strong})
    if "codes.look" in r: add("Student codes: looks up a student's forgotten code.")
    if "relief.team" in r: add("Relief: runs it, with the team's pages and settings.")
    elif "relief.plan" in r: add("Relief: plans cover, as management, and sees every request and arrangement.")
    elif "relief" in r: add("Relief: opens the relief page and asks for cover.")
    if "absence.own" in r: add("Absences: submits their own, which need no relief. Their reporting officer is told.")
    if "setup" in r and "committee" not in r:
        add(f"Setup: changes the teaching groups of {', '.join(depts)} only." if depts else "Setup: no department ticked yet, so nothing to change.", True)
    if "committee" in r:
        add("Setup: every step, the upload, the edit board and Publish.", True)
        add("Exams: plans them and approves them.", True)
    elif "exams" in r: add(f"Exams: plans exams and tests, until {_day(person['extras']['exams'])}.")
    if "events" in r: add(f"Special timetables: changes every one and approves them, until {_day(person['extras']['events'])}.")
    if "history" in r: add("History: sees everyone's changes.", True)
    elif "history.dept" in r: add("History: sees their departments' changes.", True)
    if "staff.reset" in r: add("Passwords: gives staff in their departments a new temporary password.", True)
    if "views" in r: add("My views: keeps up to 4 views of the timetable.", True)
    if "options" in r and "committee" not in r: add("Timetable options: looks at and compares timetables that are not published, beside the published one.", True)
    if "admin" in r: add("People and access: this page.", True)
    return out
