"""School timetable app (one school per deployment).

Committee (COMMITTEE_CODE): fill the setup step by step, download it with the timetable skill for an outside AI agent
to make the timetable, then upload that timetable, check it and publish it.
Teachers (TEACHER_CODE): every published class, teacher, room and student timetable, Who's free, PDFs.
Students (STUDENT_CODE): class timetables and 'Build my timetable'; personal codes show one student's own timetable.
Staff (a personal code each, made from their name): the Relief module and everything the teacher code opens."""
import base64, copy, datetime, gzip, hashlib, hmac, io, json, os, re, secrets, shutil, sys, tempfile, threading, time, traceback, urllib.parse, zipfile
from functools import wraps
from flask import Flask, jsonify, request, send_file, abort, session, redirect, Response, g
from werkzeug.middleware.proxy_fix import ProxyFix
from ttgen.samples import secondary, primary
from ttgen.template import write_template
from ttgen.reader import read_template
from ttgen.spec import RULE_TYPES, SCOPES, CODES, SETTING_RULES, ROLES, SKILL_VERSION, defaults, typed_rules, staff_rows, renamed_teachers, renamed as renamed_names
import access, checks, compare, dayrooms, draft, history, hubrooms, nonames, options, personal, putback, refit, refit_plan, store, student_names, students, sync, timetables, typed, versions
import names_clean   # report() only: the clean itself is started at the bottom of this file
from accounts import hub as hub_signin, passwords, people, renames, rights as rights_table, slips as account_slips, views as saved_views
from relief import away as relief_away, awayweb as relief_awayweb, bot as relief_bot, cleared as relief_cleared, clearweb as relief_clearweb, codes as relief_codes, cover as relief_cover, fill as relief_fill, hubmine as relief_hubmine, inweb as relief_inweb, lessons as relief_lessons, mail as relief_mail, mailweb as relief_mailweb, morning as relief_morning, onpage as relief_onpage, outbox as relief_outbox, people as relief_people, report as relief_report, settings as relief_settings, tell as relief_tell, tg as relief_tg, tgweb as relief_tgweb, web as relief_web
from relief import absences as relief_absences
from relief import calendar as relief_calendar
from relief import links as relief_links
import exams.relief_links as exams_relief_links
from specials import blocks as special_blocks, files as special_files, people as special_people, sheet as special_sheet, templates as special_templates, review as special_review, rules as special_rules
from plan import ai as plan_ai, boardweb as _plan_board, specialops as plan_specialops, specialweb as plan_specialweb, steps as plan_steps, web as plan_web  # noqa: F401   (boardweb puts its routes on plan_web.bp)
from ttgen import choices
import exams.approval as exams_approval, exams.review as exams_review, exams.days as exams_days, exams.settings as exams_settings, exams.schedules as exams_schedules, exams.papers as exams_papers, exams.invigilate as exams_invigilate, exams.make as exams_make, exams.seating as exams_seating, exams.printouts as exams_printouts, exams.published as exams_published, exams.events as exams_events, exams.programme as exams_programme

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.join(HERE, "skill", "school-timetable-generator")
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)
app.json.sort_keys = False   # the setup's days (Mon..Fri) and levels keep their order through the API; the grid lists days in it
app.config.update(MAX_CONTENT_LENGTH=40 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=store.on_railway(), PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 120)
limiter = access.Limiter()        # 10 wrong codes or passwords from one address in 10 minutes
lockout = passwords.Lockout()     # 5 wrong passwords for one username in 15 minutes
_cache = {}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# ------------------------------------------------------------------------------------------------ access
# Who is signed in. Session keys: a shared code `role` (committee, head, teacher, student); a student's personal code
# `role` "personal" and `sid`; a person (staff, by name) `who`, `via` ("code", "password" or "hub": signed in from the
# school's hub, accounts/hub.py), `n` (the sign-in number on their record: raising it ends every older session) and, signed
# in with a password or from the hub, `exp` (14 days; 12 hours from the hub). `hub_link` is not a sign-in: it is the hub
# user who has just arrived with no link here, kept until they sign in with their password (which makes the link). Relief stage 1's
# sessions (`role` "staff" and `who`) count as code sessions with `n` 0. Rights come from the records on each request,
# never from the cookie.
API = ("/api/", "/pdf/", "/files/")
FORTNIGHT = 14 * 24 * 3600
SHARED_AS = {"committee": "Shared committee code", "head": "Shared heads' code", "teacher": "Shared teacher code", "student": "Shared student code"}
_KEYS = ("role", "who", "via", "n", "exp", "sid")
_NOBODY = dict(person=None, via=None, shared=None)

def _api(): return request.path.startswith(API)

def _end(gone=False):
    """end the session; gone: a code session whose person is no longer on the published timetable ("Code no longer valid")"""
    session.clear(); g._gone = gone
    return _NOBODY

def _stand_in(name, data):
    """a code session's person while nothing is published (a publish swaps folders): from their record, so the session
    stays, as relief's did"""
    r = people.record(data, name)
    return dict(name=name, short=name, depts=list(r["depts"]), role="", teaches=False, staff_only=False, group=r["group"] or "teacher",
                extras=r["extras"], username=r["username"], off=r["off"], has_password=bool(r["pw"]), last=max(r["signins"], default=None),
                n=r["n"], must_change=r["must_change"])

def _check():
    """the session held against the records: dict(person, via, shared); a session that no longer holds is cleared"""
    name, r = session.get("who"), session.get("role")
    if name is not None:
        v = session.get("via", "code")
        if not isinstance(name, str) or v not in ("code", "password", "hub") or r not in (None, "staff"): return _end()
        exp = session.get("exp")
        if v == "code" and people.readable() and people.staff_codes_off(people.load()): return _end()   # staff codes turned off
        if v in ("password", "hub") and not (isinstance(exp, (int, float)) and time.time() < exp): return _end()
        if v == "hub" and not hub_signin.on(): return _end()   # hub sign-in turned off (HUB_API_URL removed)
        if not people.readable(): return _end()    # the records cannot be read: no one is let in by name (shared codes still work)
        data, pub = people.load(), store.published()
        p = people.find(name, pub, data)
        if p is None:
            if v in ("password", "hub"): return _end()   # a password or hub session never depends on the published timetable
            if pub: return _end(gone=True)          # dropped or renamed on a later publish
            p = _stand_in(name, data)
        if p["off"] or p["n"] != session.get("n", 0): return _end()
        if v == "password" and not p.get("pw"): return _end()   # no password on the record (removed, or never set): no password session
        if v == "hub" and not people.record(data, name)["hub"]: return _end()   # the link was taken away: no hub session
        p.pop("pw", None)
        return dict(person=p, via=v, shared=None)
    if r in people.SHARED:
        if people.load()["ways"]["off"].get(r) is not None: return _end()   # turned off on the admin page
        return dict(person=None, via="shared", shared=r)
    if r == "personal": return dict(person=None, via="personal", shared=None)
    return _NOBODY

def _state():
    """(session key, checked session, rights), worked out once a request and again only when the session changes"""
    key = tuple(session.get(k) for k in _KEYS)
    got = g.get("_signed")
    if got is None or got[0] != key:
        st = _check()
        got = g._signed = (tuple(session.get(k) for k in _KEYS), st, rights_table.rights(st["person"], st["via"], st["shared"]))
    return got

def who():
    """the person signed in by name (people.find, without the password hash), or None"""
    return _state()[1]["person"]

def via(): return _state()[1]["via"]

def shared(): return _state()[1]["shared"]

def rights(): return _state()[2]

def has(right): return right in rights()

def by():
    """who the history records for this session"""
    st = _state()[1]
    if st["person"]: return history.by_of(st["person"]["name"], st["via"])
    if st["via"] == "shared": return history.by_of(None, "shared", SHARED_AS[st["shared"]])
    if st["via"] == "personal": return history.by_of(None, "personal", "A student")
    return history.by_of(None, "?")

def is_head():
    """a head of department at the setup: the shared heads' code, or an HOD or SH signed in with their password"""
    return has("setup") and not has("committee")

def head_depts():
    """the departments a head signed in by name may change: their record's, as a list in its order ([] when none, and then
    every lesson change is refused); None for anyone else (the shared heads' code changes every department, as today)"""
    p = who()
    if p is None or not is_head(): return None
    return list(people.record(people.load(), p["name"])["depts"])

def _relief_stage_1():
    """a session started before accounts (relief stage 1: `role` "staff" and `who`)"""
    return session.get("role") == "staff" and who() is not None

def _must_change_first():
    """a person signed in with a one-time password chooses their own before anything else (their code sessions are not
    stopped: the code is not the password)"""
    p = who()
    if p is None or via() != "password" or not (p.get("must_change") and p.get("username") and p.get("has_password")): return None
    if _api(): return {"error": "Choose a new password first."}, 403
    return redirect("/account/password")

# every right a session can hold (accounts/rights.py gives them); need() refuses any other name when the app starts
RIGHTS = frozenset({"committee", "setup", "timetable", "files", "history", "history.dept", "history.own", "codes", "admin", "own", "exams", "events",
                    "relief", "relief.view", "relief.plan", "relief.settings", "relief.save", "relief.team", "absence.own", "codes.look", "staff.reset", "options", "options.manage", "views"})

def need(*names):
    """the route needs one of these rights: the server decides, from the records, on every request. Without one, the
    API answers 401 "Please sign in again." and a page goes to the sign-in page ("Code no longer valid" for a code
    session whose person has left the published timetable)"""
    wrong = sorted(set(names) - RIGHTS)
    if not names or wrong: raise ValueError(f"need() takes right names only, not {wrong or 'nothing'}")
    def deco(f):
        @wraps(f)
        def inner(*a, **k):
            stop = _must_change_first()
            if stop: return stop
            if not rights() & set(names):
                if _api(): return {"error": "Please sign in again."}, 401
                return _no_longer_valid() if g.get("_gone") else redirect("/login")
            return f(*a, **k)
        inner._need = names
        return inner
    return deco

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def setup_problems():
    """what this deployment is missing (Railway variables, a volume): on the sign-in page and in the logs at startup"""
    _, probs = access.configured()
    if not people.readable(): probs.append(ACCOUNTS_UNREADABLE)
    if people.usable_admins(people.load()):   # people sign in as themselves now: a shared code left unset is not a problem
        unset = {f"{var} is not set in Railway variables." for _, var in access.ROLES}
        probs = [p for p in probs if p not in unset]
    if recovery_too_short(): probs.append(RECOVERY_SHORT)
    if not store.on_volume(): probs.append("No Railway volume: the setup and the published timetable are lost on the next deploy. Add a volume mounted at /data.")
    return probs

RECOVERY_MIN = 16
RECOVERY_SHORT = "ADMIN_RECOVERY_CODE is too short (use at least 16 letters or digits); recovery is off."
RECOVERY_ON = "A recovery code is set in Railway variables: remove it once you are back in."

def _recovery_raw():
    return (os.environ.get("ADMIN_RECOVERY_CODE") or "").strip()

def recovery_code():
    """ADMIN_RECOVERY_CODE (trimmed) when it is long enough to use: 16 characters or more. A shorter one counts as not
    set (/login/recover is not there), so a weak value can never open an admin account"""
    c = _recovery_raw()
    return c if len(c) >= RECOVERY_MIN else None

def recovery_too_short():
    """ADMIN_RECOVERY_CODE is set but too short to use (the Ways in tab and the warnings say so)"""
    return 0 < len(_recovery_raw()) < RECOVERY_MIN

def startup_log():
    print(f"Timetable app: data in {store.DATA}", file=sys.stderr, flush=True)
    for p in setup_problems(): print(f"WARNING: {p}", file=sys.stderr, flush=True)

def page(title, body, bar=None):
    """a page of the server's own; bar: (area, page) puts the shared top bar above it (/static/topbar.js draws it)"""
    css, head = "", ""
    if bar:
        css = '\n<link rel="stylesheet" href="/static/topbar.css">'
        head = f'<header id="topbar" class="tb" data-area="{esc(bar[0])}" data-page="{esc(bar[1])}" data-dark></header><script defer src="/static/topbar.js"></script>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
<link rel="stylesheet" href="/static/login.css">{css}</head><body>{head}{body}</body></html>"""

# ------------------------------------------------------------------------------------------------ signing in
CODE_LABEL = "Please enter your personal code to access your timetable."
CODE_LABEL_SHARED = "Please enter your code to access your timetable."   # while a shared code still opens the site
TO_STUDENT = "Students: sign in with your code"
TO_STAFF = "Staff Sign In"
TO_USERNAME = "Staff Sign In"   # the same button while staff codes are on
WRONG_CODE = "That code does not work. Check it and try again."
TOO_MANY_CODES = "Too many wrong codes. Wait ten minutes and try again."
SWITCHED_OFF = "This account is switched off. Ask the timetable committee."
NO_ACCOUNTS = "Accounts need SECRET_KEY in Railway variables."
STAFF_USE_PASSWORD = "Staff now sign in with a username and password. Ask the timetable committee for your slip."
STAFF_CODES_OFF = "Staff codes are off: staff sign in with a username and password."
NO_MATCH = "That username and password do not match."
LOCKED = "Too many wrong tries. Wait 15 minutes and try again."
TOO_MANY = "Too many wrong tries. Wait ten minutes and try again."
NOT_SAME = "The two new passwords are not the same."
NOT_CURRENT = "Your current password is not right."
NO_PASSWORD = "You sign in with your personal code, so you have no password to change. Ask an admin if you need a username."
NO_RECOVERY = "That username and recovery code do not match."
RECOVERY_USED = "That recovery code has been used. Set a new ADMIN_RECOVERY_CODE in Railway variables."
CROSS_SITE = "That request did not come from this site."
PERSON_OFF = "Signing in as a person is off for now. Use the code the school gave your group, or ask the timetable committee."
ACCOUNTS_UNREADABLE = "The accounts file could not be read: signing in as a person is off until it is fixed."
NO_PERSONAL_STAFF = "Personal codes are off until SECRET_KEY is set in Railway variables."
_SIGNED_IN = {"code": "Signed in with their code", "password": "Signed in with their password", "shared": "Signed in with a shared code",
              "personal": "Signed in with a personal code", "recovery": "Signed in with the recovery code and set a new password",
              "hub": "Signed in from the hub"}

def accounts_on():
    """accounts (passwords) need SECRET_KEY: without it the sessions are signed with a key that changes at every restart"""
    return bool(os.environ.get("SECRET_KEY"))

def school_name():
    pub = store.published()
    return ((pub or {}).get("meta") or {}).get("school") or os.environ.get("SCHOOL_NAME") or "School timetable"

def _warnings():
    return "".join(f"<p class='warn'>{esc(p)}</p>" for p in setup_problems())

def _staff_codes_off():
    """staff codes are off (accounts that cannot be read count as on, as the sign-in does)"""
    try: return people.staff_codes_off(people.load())
    except Exception: return False

def _teachers_whole():
    """every teacher sees the whole published timetable (accounts that cannot be read count as no)"""
    try: return people.teachers_whole(people.load())
    except Exception: return False

def _code_label(roles=None):
    """the code box's words: the plain ones people already know while any shared code is set and not turned off (a teacher
    with the shared teacher code is not told they need a personal one); "personal code" once every shared code is off.
    roles: the shared codes that count (every one unless given; /student counts the shared student code alone).
    Accounts that cannot be read count as on, as the sign-in does (a turned-off code works again then)"""
    have, _ = access.configured()
    try: off = people.load()["ways"]["off"]
    except Exception: off = {}
    return CODE_LABEL_SHARED if any(have.get(r) and off.get(r) is None for r in (roles or people.SHARED)) else CODE_LABEL

def _code_page(msg="", student=False):
    err, warn = (f"<p class='err'>{esc(msg)}</p>" if msg else ""), _warnings()
    return page("Sign in", f"""<main class="front"><header class="hero"><h1>{esc(school_name())}</h1><p>Timetable</p></header>
<div class="logins"><div class="login one"><form method="post" action="{"/student" if student else "/login"}"><label for="code">{esc(_code_label(("student",)) if student else _code_label())}</label>
<input id="code" name="code" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="XXXX-XXXX" autofocus required>
<button type="submit" class="open">Open</button></form>{err}</div>
<div class="login one other"><a class="btn" href="{"/login" if student and _staff_codes_off() else "/login/password"}">{esc(TO_STAFF if student else TO_USERNAME)}&nbsp;&rarr;</a></div>{_from_hub()}</div>{f'<div class="notes">{warn}</div>' if warn else ""}</main>""")

def _from_hub():
    """the sign-in page's way in for staff who come from the hub (a session of theirs that ran out lands here, where they
    have no code or password to type): the hub signs them in again and opens the home page. Nothing with no hub address"""
    to = hub_signin.opening("/home")
    return f'<div class="login one other"><a class="btn" href="{esc(to)}">{esc("Open from " + hub_signin.name())}&nbsp;&rarr;</a></div>' if to else ""

def _form_page(title, form, msg="", hint="", back=None, tail=None, bar=None):
    """a small page with one form; back: its way back (the sign-in page, the student page once staff codes are off);
    tail: the HTML at its foot (the setup warnings unless given);
    bar: (area, page) puts the top bar above it and drops the way back (the bar is the way)"""
    if back is None: back = ("/student", TO_STUDENT) if _staff_codes_off() else ("/login", "Sign in with a code")
    err = f"<p class='err'>{esc(msg)}</p>" if msg else ""
    way = "" if bar else f'<p class="small"><a class="back" href="{back[0]}">&larr; {esc(back[1])}</a></p>'
    return page(title, f"""<main class="login">{way}
<h1>{esc(title)}</h1><p class="muted">{esc(school_name())}</p>{form}{err}{f'<p class="muted small">{esc(hint)}</p>' if hint else ""}{_warnings() if tail is None else tail}</main>""", bar)

def _field(name, label, kind="password", auto="off", focus=False):
    t = ' type="password"' if kind == "password" else ' autocapitalize="none" spellcheck="false"'
    return f"""<label for="{name}">{esc(label)}</label><input id="{name}" name="{name}" class="plain"{t} autocomplete="{auto}"{" autofocus" if focus else ""} required>"""

def _password_page(msg=""):
    form = f"""<form method="post" action="/login/password">{_field("username", "Username", "text", "username", True)}
{_field("password", "Password", auto="current-password")}<button type="submit">Sign in</button></form>""" if accounts_on() and people.readable() else ""
    return _form_page("Sign in with your username", form, msg, "Forgotten your password? Ask an admin to give you a new one.")

def _change_page(p, msg="", form=True):
    first = "<p>Choose your own password before you go on.</p>" if p.get("must_change") else ""
    f = f"""{first}<form method="post" action="/account/password">{_field("current", "Your current password", auto="current-password", focus=True)}
{_field("new", "New password (at least 10 characters)", auto="new-password")}{_field("again", "New password again", auto="new-password")}
<button type="submit">Change password</button></form>""" if form else ""
    return _form_page("Change your password", f, msg, f"Signed in as {p['name']}.", back=("/home", "Back"), tail='<p class="small"><a href="/logout">Sign out</a></p>')

def _recover_page(msg=""):
    form = "" if not (accounts_on() and people.readable()) else f"""<form method="post" action="/login/recover">{_field("username", "Admin username", "text", "username", True)}
{_field("code", "Recovery code (ADMIN_RECOVERY_CODE)")}{_field("new", "New password (at least 10 characters)", auto="new-password")}
{_field("again", "New password again", auto="new-password")}<button type="submit">Set the password and sign in</button></form>"""
    return _form_page("Admin recovery", form, msg, "The recovery code works once. Remove ADMIN_RECOVERY_CODE from Railway variables once you are back in.")

def _record_signin(ok, how, name=None, shared_=None, reason=None, student=False):
    """one history entry for a sign-in or a refused try. Never what was typed: a name only when it is a person's.
    student: a student from the hub (how "hub"), who like a personal code's is "A student" and never named"""
    as_ = name or (SHARED_AS.get(shared_) if shared_ else None) or ("A student" if how == "personal" or student else "Unknown")
    entry = {"kind": "signin", "where": "Sign-in", "ok": ok, "via": how, "shared": shared_, "who": name, "as": as_, "reason": reason,
             "addr": request.remote_addr or "?", "text": _SIGNED_IN.get(how, "Signed in") if ok else f"Sign-in refused: {reason}"}
    try: history.add(entry)
    except Exception as e: print(f"WARNING: a sign-in could not be recorded in the history ({type(e).__name__})", file=sys.stderr, flush=True)

_quiet = {}   # (what, address or username) -> when its last locked try was recorded: one line per ten minutes, however many tries

def _record_locked(key, how, name=None):
    now = time.time()
    if now - _quiet.get(key, 0) < 600: return
    if len(_quiet) > 5000: _quiet.clear()
    _quiet[key] = now
    _record_signin(False, how, name, reason="locked")

def _record_account(what, name, text):
    try: history.add({"kind": "account", "what": what, "where": "Admin", "people": [name], "changes": [], "text": text, **by()})
    except Exception as e: print(f"WARNING: an account change could not be recorded in the history ({type(e).__name__})", file=sys.stderr, flush=True)

def _note_signin(name):
    """the time on the person's record (the last two are kept); a sign-in never fails for want of it"""
    def change(d):
        r = d["people"].get(name)
        if not isinstance(r, dict):
            if not any(p["name"] == name for p in people.staff(store.published(), d)): return   # removed meanwhile: no record comes back
            r = d["people"][name] = people.record(d, name)   # a first record starts from their sign-out number
        s = r.get("signins") if isinstance(r.get("signins"), list) else []
        r["signins"] = [x for x in s if isinstance(x, (int, float)) and not isinstance(x, bool)][-1:] + [time.time()]
    try: people.update(change)
    except Exception as e: print(f"WARNING: a sign-in time could not be kept ({type(e).__name__})", file=sys.stderr, flush=True)

def _lock_key(data, name, typed):
    """the lockout's key: the account's own username when the typed one finds it (however it was typed), else what was typed"""
    return (people.record(data, name)["username"] or typed).lower() if name else typed.lower()

def _start(**keys):
    session.clear(); session.permanent = True; session.update(keys)

@app.get("/login")
def login_page():
    return _password_page() if _staff_codes_off() else _code_page()   # ?as= (the old cards) is accepted and ignored

@app.post("/login")
def login(): return _sign_in_with_code(_code_page)

@app.get("/student")
def student_page(): return _code_page(student=True)

@app.post("/student")
def student(): return _sign_in_with_code(lambda msg: _code_page(msg, student=True))

def _sign_in_with_code(page_fn):
    """the code POST shared by /login and /student; page_fn draws the page an error shows on"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr):
        _record_locked(("addr", addr), "code"); return page_fn(TOO_MANY_CODES), 429
    pub, data = store.published(), people.load()
    r, val = access.match(request.form.get("code"), pub["codes"] if pub else {}, relief_people.staff_codes(people.staff(pub, data)))
    if r in people.SHARED and data["ways"]["off"].get(r) is not None:   # a shared code turned off is a wrong code
        limiter.fail(addr); _record_signin(False, "shared", shared_=r, reason="code turned off"); return page_fn(WRONG_CODE), 401
    if not r:
        limiter.fail(addr); _record_signin(False, "code", reason="wrong code"); return page_fn(WRONG_CODE), 401
    if r == "staff" and people.staff_codes_off(data):   # a staff code is a wrong code once staff codes are off
        # a real staff code, not a guess: no strike (the limiter is per address, and a school behind one address would lock out every sign-in)
        _record_signin(False, "code", reason="staff code after staff codes were turned off"); return page_fn(STAFF_USE_PASSWORD), 401
    if r == "staff":
        if not people.readable():   # the right code, but the records cannot be read: refused, and no strike
            _record_signin(False, "code", val, reason="accounts file unreadable"); return page_fn(PERSON_OFF), 403
        rec = people.record(data, val)
        if rec["off"]:   # the right code: not a guess, so no strike
            _record_signin(False, "code", val, reason="switched off"); return page_fn(SWITCHED_OFF), 403
        _note_signin(val); _start(who=val, via="code", n=rec["n"]); _record_signin(True, "code", val)
        return redirect("/home")
    if r == "personal":
        _start(role="personal", sid=val); _record_signin(True, "personal"); return redirect("/me")
    _start(role=r); _record_signin(True, "shared", shared_=r)
    return redirect("/" if r in ("committee", "head") else "/timetable")

@app.route("/login/password", methods=["GET", "POST"])
def login_password():
    if not accounts_on(): return _password_page(NO_ACCOUNTS), 403 if request.method == "POST" else 200
    if not people.readable(): return _password_page(PERSON_OFF), 403 if request.method == "POST" else 200
    if request.method == "GET": return _password_page(_hub_waiting_line())
    addr, data = request.remote_addr or "?", people.load()
    username = str(request.form.get("username") or "").strip()[:200].strip()   # as by_username reads it
    name, _ = people.by_username(data, username)
    key = _lock_key(data, name, username)
    if limiter.blocked(addr):
        _record_locked(("addr", addr), "password", name); return _password_page(TOO_MANY), 429
    if lockout.blocked(key):   # an unknown username locks the same way, so the answer never shows which usernames exist
        _record_locked(("user", key), "password", name); return _password_page(LOCKED), 429
    rec = people.record(data, name) if name else None
    if not passwords.check_pw(rec["pw"] if rec else None, request.form.get("password")):
        limiter.fail(addr); lockout.fail(key)
        _record_signin(False, "password", name, reason="wrong password" if name else "unknown username")
        return _password_page(NO_MATCH), 401
    if rec["off"]:
        _record_signin(False, "password", name, reason="switched off"); return _password_page(SWITCHED_OFF), 403
    lockout.clear(key); _note_signin(name)
    arrived = _hub_arrival()     # read before _start clears the session
    _start(who=name, via="password", n=rec["n"], exp=time.time() + FORTNIGHT); _record_signin(True, "password", name)
    if arrived: session["hub_link"] = arrived     # kept for the question on /login/hub/link: the password alone links nothing
    return redirect("/account/password" if rec["must_change"] else "/login/hub/link" if arrived and hub_signin.on() else "/home")

# ------------------------------------------------------------------------------------------------ signing in from the hub
# accounts/hub.py says how it works. The hub opens /login/hub?token=...&next=/relief; the token is the hub's, made for this
# app, and works once. A hub user with a link on a record is signed in as that person (`via` "hub", a strong session, 12
# hours). One with no link yet is noted for the admin (/admin/hub) and sent to the password page; signed in there within 15
# minutes, they are asked on /login/hub/link whether that hub account, shown by its name, is theirs, and only their Yes
# makes the link. A student (the hub's role "student") is not linked at all: _hub_student. The question is the point: anyone can send a colleague a hub link of their own, and a password typed on
# the page it opens must not hand the sender that colleague's record.
HUB_REFUSED = "The hub's sign-in did not work. Go back to the hub and open the timetable again, or sign in here."
HUB_NO_STUDENT = "Your timetable is not in the published timetable yet. Ask your form teacher."
HUB_NO_PERSON = "Your name is not on this app's staff list any more. Ask the timetable committee."
HUB_LINK_FIRST = "The hub account {} is not linked to this app yet. If it is yours, sign in once with your username and password here to link it, or ask an admin to link you."
HUB_TAKEN = "That hub account is already linked to someone else, or this person to another hub account."

def _hub_refused(msg, code, reason, name=None):
    _record_signin(False, "hub", name, reason=reason)
    return _form_page("Sign in from the hub", "", msg), code

def _hub_arrival():
    """the hub user who arrived with no link, while the 15 minutes last: dict(sub, name, next), or None"""
    a = session.get("hub_link")
    ok = isinstance(a, dict) and isinstance(a.get("sub"), str) and isinstance(a.get("until"), (int, float)) and time.time() < a["until"]
    return a if ok else None

def _hub_waiting_line():
    a = _hub_arrival()
    return HUB_LINK_FIRST.format(a.get("name") or "no name") if a else ""

def _hub_asker():
    """(the hub user waiting, the person signed in with their password) when the link question may be asked, else (None, None)"""
    a, p = _hub_arrival(), who()
    if not (a and p and via() == "password" and hub_signin.on() and people.readable()): return None, None
    return a, p

def _hub_link_page(a, p, msg=""):
    both = f"hub account <b>{esc(a.get('name') or 'no name')}</b> (hub username {esc(a.get('username') or 'none')})"
    form = f"""<p>You opened this app from the school's hub as the {both}.</p>
<p>Is that hub account yours, <b>{esc(p["name"])}</b>? If you link it, opening this app from the hub with that account signs in as you, with
everything your password opens. If the name is not yours, or someone sent you the link that brought you here, choose No.</p>
<form method="post" action="/login/hub/link"><button type="submit" name="link" value="yes">Yes, link it to me</button>
<button type="submit" name="link" value="no">No</button></form>"""
    return _form_page("Link your hub account", form, msg, back=("/home", "Home"), tail="")

@app.route("/login/hub/link", methods=["GET", "POST"])
def login_hub_link():
    a, p = _hub_asker()
    if a is None:
        session.pop("hub_link", None); return redirect("/home" if who() else "/login")
    if request.method == "GET": return _hub_link_page(a, p)
    session.pop("hub_link", None)
    if request.form.get("link") != "yes": return redirect("/home")
    try: made = people.update(lambda d: hub_signin.link(d, people.record, p["name"], a["sub"]))
    except people.Unreadable: return _form_page("Link your hub account", "", people.UNREADABLE, back=("/home", "Home"), tail=""), 503
    if not made: return _form_page("Link your hub account", "", HUB_TAKEN, back=("/home", "Home"), tail=""), 409
    _record_account("hub-link", p["name"], "Linked their hub account")
    return redirect(hub_signin.local_path(a.get("next")))

def _hub_student(user):
    """a student from the hub (the student app): their hub username is their Student ID on step 8 (letter case and
    spaces aside), and they get what their personal code gives, their own timetable. Nothing links them: the school
    puts the hub usernames in the Student ID column. A student never reaches the staff link below, whatever their name"""
    pub = store.published()
    want = student_names.key(user["username"])       # the one way an ID is compared, as the names read from the hub are
    sid = next((x["id"] for x in pub["model"]["students"] if want and student_names.key(x["id"]) == want), None) if pub else None
    if sid is None:
        _record_signin(False, "hub", reason="a student who is not in the published timetable", student=True)
        return _form_page("Your timetable", "", HUB_NO_STUDENT, tail=""), 404
    _start(role="personal", sid=sid); _record_signin(True, "hub", student=True)
    return redirect("/me")

@app.get("/login/hub")
def login_hub():
    if not (hub_signin.on() and accounts_on() and people.readable()): return redirect("/login")
    if limiter.blocked(request.remote_addr or "?"): return _form_page("Sign in from the hub", "", TOO_MANY), 429
    user, nxt = hub_signin.verify(request.args.get("token")), hub_signin.local_path(request.args.get("next"))
    if user is None:
        limiter.fail(request.remote_addr or "?")     # ten refused tokens from an address and it waits, as with wrong codes
        return _hub_refused(HUB_REFUSED, 401, "the hub's token was refused")
    if user["role"] == "student": return _hub_student(user)
    data = people.load()
    name = hub_signin.linked(data, user["sub"])
    if name is None:
        try: people.update(lambda d: hub_signin.wait(d, user))
        except people.Unreadable: pass
        _record_signin(False, "hub", reason="hub account not linked yet")
        # the session they have stays (a link somebody sent must not sign them out); the hub user waits beside it
        session["hub_link"] = dict(sub=user["sub"], name=user["name"], username=user["username"], next=nxt, until=time.time() + hub_signin.LINK_WINDOW)
        return redirect("/login/hub/link" if who() and via() == "password" else "/login/password")
    p = people.find(name, store.published(), data)
    if p is None: return _hub_refused(HUB_NO_PERSON, 403, "not on the staff list", name)
    if p["off"]: return _hub_refused(SWITCHED_OFF, 403, "switched off", name)
    _hub_roles(name, user)
    _note_signin(name)
    _start(who=name, via="hub", n=p["n"], exp=time.time() + hub_signin.SESSION); _record_signin(True, "hub", name)
    return redirect(nxt)

HUB_RELIEF_DAYS = 31

@app.get("/api/hub/relief")
def hub_relief():
    """the hub's assistant reads the planned relief of start..end (?start=&end=YYYY-MM-DD; today when left out; at most 31
    days): what the planned relief download holds without its remarks and who set it, so never the reason. No person is
    signed in: the hub sends HUB_API_KEY in X-Hub-Key (accounts/hub.py key_ok) and decides itself who may ask"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr): return {"error": TOO_MANY}, 429
    if not hub_signin.key_ok(request.headers.get("X-Hub-Key")):
        limiter.fail(addr); return {"error": "The hub's key is not right."}, 401
    pub = store.published()
    if not pub: return {"error": NO_RELIEF_PUB}, 409
    try:
        start = relief_web._day(request.args.get("start"), relief_lessons.today())
        end = relief_web._day(request.args.get("end"), start)
        if end < start or (end - start).days >= HUB_RELIEF_DAYS: raise ValueError(relief_web.DATES)
    except ValueError as e: return {"error": str(e)}, 400
    keep = ("date", "absent", "group", "periods", "time", "relief")
    return jsonify(start=start.isoformat(), end=end.isoformat(), rows=[{k: v[k] for k in keep} for v in relief_web.planned_rows(pub, start, end)])

HUB_LESSON_DAYS = 62

@app.get("/api/hub/lessons")
def hub_lessons():
    """the hub's calendar reads one person's lessons of start..end (?hub= the hub user's id, as linked on the Hub sign-in
    page; ?start=&end=YYYY-MM-DD, at most 62 days): relief_web.person_lessons. linked=False with no rows for a hub user with
    no record here, or one who teaches nothing on the published timetable. The hub's key as for /api/hub/relief"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr): return {"error": TOO_MANY}, 429
    if not hub_signin.key_ok(request.headers.get("X-Hub-Key")):
        limiter.fail(addr); return {"error": "The hub's key is not right."}, 401
    pub = store.published()
    if not pub: return {"error": NO_RELIEF_PUB}, 409
    try:
        start = relief_web._day(request.args.get("start"), relief_lessons.today())
        end = relief_web._day(request.args.get("end"), start)
        if end < start or (end - start).days >= HUB_LESSON_DAYS: raise ValueError(relief_web.DATES)
    except ValueError as e: return {"error": str(e)}, 400
    try: name = hub_signin.linked(people.load(), str(request.args.get("hub") or ""))
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    m = pub["model"]
    if name is None or name not in (m.get("teacher_ix") or {t["name"] for t in m.get("teachers") or []}):
        return jsonify(start=start.isoformat(), end=end.isoformat(), linked=False, rows=[])
    try: rows = relief_web.person_lessons(pub, name, start, end)
    except ValueError as e: return {"error": str(e)}, 409
    return jsonify(start=start.isoformat(), end=end.isoformat(), linked=True, rows=rows)

@app.get("/api/hub/relief-mine")
def hub_relief_mine():
    """the hub's home page reads one person's relief (?hub= the hub user's id, as linked on the Hub sign-in page): relief.hubmine.mine, what
    they cover, have to plan, and what waits for the relief team. linked=False for a hub user with no record here or no longer on the staff
    list; shows_relief=False for one who has no relief. What cannot be read is a 503, never a smaller number. The hub's key as for /api/hub/relief"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr): return {"error": TOO_MANY}, 429
    if not hub_signin.key_ok(request.headers.get("X-Hub-Key")):
        limiter.fail(addr); return {"error": "The hub's key is not right."}, 401
    pub = store.published()
    if not pub: return {"error": NO_RELIEF_PUB}, 409
    if not people.readable(): return {"error": people.UNREADABLE}, 503     # people.load() reads such a file as nobody at all
    data, sub = people.load(), str(request.args.get("hub") or "")
    name = hub_signin.linked(data, sub) if sub else None
    person = people.find(name, pub, data) if name else None
    may = rights_table.rights(person, "hub")
    try: got = relief_hubmine.mine(pub, name, may) if "relief" in may else relief_hubmine.NOTHING
    except relief_hubmine.Unread as e:
        app.logger.error("relief for the hub's home page could not be read (%s)", e)
        return {"error": "Relief could not be read."}, 503
    r = jsonify(linked=person is not None, shows_relief="relief" in may, **got)
    r.headers["Cache-Control"] = "private, no-store"
    return r

HUB_ROOM_DAYS = 62

@app.get("/api/hub/rooms")
def hub_rooms():
    """the hub's room booking reads which rooms the timetable holds on start..end (?start=&end=YYYY-MM-DD; today when left
    out; at most 62 days), which terms are open for booking and which dates it cannot vouch for: hubrooms.holds, with
    hubrooms.stamp. Rooms, dates and times, and a lesson's classes and subject. With nothing published, the school calendar's terms and nothing taken.
    A schedule file that cannot be read: 503 with no rows (the hub reads any answer but 200 as "could not check").
    The hub's key as for /api/hub/relief"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr): return {"error": TOO_MANY}, 429
    if not hub_signin.key_ok(request.headers.get("X-Hub-Key")):
        limiter.fail(addr); return {"error": "The hub's key is not right."}, 401
    try:
        start = relief_web._day(request.args.get("start"), relief_lessons.today())
        end = relief_web._day(request.args.get("end"), start)
        if end < start or (end - start).days >= HUB_ROOM_DAYS: raise ValueError(relief_web.DATES)
    except ValueError as e: return {"error": str(e)}, 400
    pub = store.published()
    cal = pub.cal if isinstance(pub, store.Timetables) else relief_settings.calendar(pub)   # the calendar the weeks are laid with
    copies, bad = exams_schedules.read_on_site()
    if bad:     # an approved exam's or event's rooms could be missing: say it cannot be checked, never send a short list
        return {"error": "An exam or event file could not be read, so the rooms cannot be vouched for."}, 503
    r = jsonify(start=start.isoformat(), end=end.isoformat(), stamp=hubrooms.stamp(pub, cal, copies), **hubrooms.holds(pub, cal, copies, start, end))
    r.headers["Cache-Control"] = "private, no-store"
    return r

def _hub_room_call(act):
    """what both writes of the hub's room page share: the hub's key, a JSON body, the timetable and the exams as they are now, then
    act(pub, cal, copies, body) -> the change. Answers {id, tell: the hub accounts of its teachers (and of the relief teachers sent
    to them), untold: how many more have none}, never a name; 409 with a sentence for a change that cannot be made"""
    addr = request.remote_addr or "?"
    if limiter.blocked(addr): return {"error": TOO_MANY}, 429
    if not hub_signin.key_ok(request.headers.get("X-Hub-Key")):
        limiter.fail(addr); return {"error": "The hub's key is not right."}, 401
    body = request.get_json(silent=True)
    pub = store.published()
    if not isinstance(body, dict): return {"error": WRONG_ROOMS}, 400
    if not isinstance(pub, store.Timetables): return {"error": NO_RELIEF_PUB}, 409
    copies, bad = exams_schedules.read_on_site()
    if bad: return {"error": "An exam or event file could not be read, so the rooms cannot be vouched for."}, 503
    try: done = act(pub, pub.cal, copies, body)
    except dayrooms.Refused as e: return {"error": str(e)}, 409
    except (KeyError, TypeError, ValueError): return {"error": WRONG_ROOMS}, 400
    if done is None: return jsonify(id=str(body["id"]), tell=[], untold=0)
    tell, untold = [], 0
    try:
        names, data = dayrooms.people(store.published(), done), people.load()
        ids = [(people.record(data, n) or {}).get("hub") for n in sorted(names)]
        tell, untold = sorted({i for i in ids if i}), sum(not i for i in ids)
    except Exception as e: print(f"WARNING: who to tell of a room change could not be worked out ({type(e).__name__})", file=sys.stderr, flush=True); tell = None
    return jsonify(id=done["id"], tell=tell, untold=untold)

WRONG_ROOMS = "That is not a room change."

def _hub_words(body, key, most=300):
    v = body[key]
    if not isinstance(v, str) or not v.strip() or len(v) > most: raise ValueError(key)
    return " ".join(v.split())

def _room_entry(done, by_, verb):
    text = "; ".join(f"{m['what']}, {m['was']} to {m['room']}" for m in done["moves"])
    try: history.add({"kind": "rooms", "what": verb, "where": "Rooms for a day", "text": f"{_day(done['date'])}: {text}" + (" (put back)" if verb == "undone" else ""), "who": None, "as": by_, "via": "hub"})
    except Exception as e: print(f"WARNING: a room change could not be recorded in the history ({type(e).__name__})", file=sys.stderr, flush=True)

@app.post("/api/hub/rooms/change")
def hub_room_change():
    """the hub's timetable committee puts lessons in other rooms on one date (dayrooms.change): {id: the hub's own for it, date,
    moves: [{lessons: [handles from /api/hub/rooms], room}], by, reason}. Two moves swap two lessons. The hub decides who may"""
    def act(pub, cal, copies, body):
        moves = [([str(h) for h in m["lessons"]], _hub_words(m, "room")) for m in body["moves"]]
        if not 1 <= len(moves) <= 2 or not all(hs for hs, _ in moves) or not re.fullmatch(r"[0-9a-f]{24}", str(body["id"])): raise ValueError("moves")
        by_, seen = _hub_words(body, "by"), {c["id"] for c in dayrooms.every()}
        done = dayrooms.change(pub, cal, copies, id=body["id"], date=datetime.date.fromisoformat(body["date"]).isoformat(), moves=moves, by=by_,
                               reason=_hub_words(body, "reason"), today=relief_lessons.today(), now=store.now())
        if done["id"] not in seen: _room_entry(done, by_, "moved")
        return done
    return _hub_room_call(act)

@app.post("/api/hub/rooms/undo")
def hub_room_undo():
    """the lessons of one change back in their own rooms (dayrooms.undo): {id, by}. stop: true from a hub that heard no
    answer to its change, so it may never have been made (dayrooms.stop)"""
    def act(pub, cal, copies, body):
        by_, over = _hub_words(body, "by"), {c["id"] for c in dayrooms.every() if c.get("undone")}
        if body.get("stop") is True and not re.fullmatch(r"[0-9a-f]{24}", str(body["id"])): raise ValueError("id")
        done = (dayrooms.stop if body.get("stop") is True else dayrooms.undo)(pub, cal, copies, id=str(body["id"]), by=by_, today=relief_lessons.today(), now=store.now())
        if done and done["id"] not in over: _room_entry(done, by_, "undone")
        return done
    return _hub_room_call(act)

def _hub_roles(name, user):
    """HUB_ROLES=on: the person's group, departments and committee ticks become what the hub says (accounts/hub.py has
    the table). Recorded in the History as the app's own change; a sign-in never fails for want of it"""
    if not hub_signin.roles_on(): return
    def change(d):
        rec = people.record(d, name)
        want = hub_signin.roles(user, rec, school_depts(), rights_table.school_today(), last_admin=people.admins(d) == [name])
        return hub_signin.set_roles(d, people.record, name, want)
    try: out = people.update(change)
    except Exception as e:
        print(f"WARNING: the hub's roles could not be set ({type(e).__name__})", file=sys.stderr, flush=True); return
    if out: _account_entry("hub-roles", [name], out, f"{name}: roles set from the hub", by_=history.by_of(None, "app"))

@app.route("/account/password", methods=["GET", "POST"])
def account_password():
    p = who()
    if p is None: return redirect("/login")
    if not accounts_on(): return _change_page(p, NO_ACCOUNTS, form=False), 403
    if not p.get("username"): return _change_page(p, NO_PASSWORD, form=False), 403
    if request.method == "GET": return _change_page(p)
    addr, key = request.remote_addr or "?", p["username"].lower()
    if limiter.blocked(addr): return _change_page(p, TOO_MANY), 429
    if lockout.blocked(key): return _change_page(p, LOCKED), 429
    cur, new, again = (str(request.form.get(k) or "") for k in ("current", "new", "again"))
    rec = people.record(people.load(), p["name"])
    if not passwords.check_pw(rec["pw"], cur):
        limiter.fail(addr); lockout.fail(key); return _change_page(p, NOT_CURRENT), 403
    why = passwords.problem(new, rec["username"] or "", p["name"])
    if why: return _change_page(p, why), 400
    if new != again: return _change_page(p, NOT_SAME), 400
    h = passwords.hash_pw(new)
    def change(d):
        x = d["people"].get(p["name"])
        if not isinstance(x, dict): return None   # removed meanwhile (a username is on a record): no record comes back
        x.update(pw=h, must_change=False, n=people.record(d, p["name"])["n"] + 1)
        return x["n"]
    try: n = people.update(change)
    except people.Unreadable: return _change_page(p, people.UNREADABLE), 503
    if n is None:
        session.clear(); return redirect("/login")   # as for a session that no longer holds
    session["n"] = n   # this session stays; every other one of this person's ends (its number is old)
    _record_account("password", p["name"], "Changed their password")
    return redirect("/home")

def _recovery_used(data, code):
    return any(passwords.check_pw(h, code) for h in data["ways"]["recovery_used"] if isinstance(h, str))

@app.route("/login/recover", methods=["GET", "POST"])
def login_recover():
    """while ADMIN_RECOVERY_CODE is set: an admin's username and that code (accepted once per value) set a new password"""
    code = recovery_code()
    if not code: abort(404)   # not set, or too short to use
    if not accounts_on(): return _recover_page(NO_ACCOUNTS), 403 if request.method == "POST" else 200
    if not people.readable(): return _recover_page(PERSON_OFF), 403 if request.method == "POST" else 200
    if request.method == "GET": return _recover_page()
    addr = request.remote_addr or "?"
    if limiter.blocked(addr):
        _record_locked(("addr", addr), "recovery"); return _recover_page(TOO_MANY), 429
    username = str(request.form.get("username") or "").strip()[:200].strip()
    given, new, again = (str(request.form.get(k) or "") for k in ("code", "new", "again"))
    data = people.load(); name, _ = people.by_username(data, username)
    right = hmac.compare_digest(given.strip().encode(), code.encode())
    if right and _recovery_used(data, code):
        limiter.fail(addr); _record_signin(False, "recovery", name, reason="recovery code already used"); return _recover_page(RECOVERY_USED), 403
    if not right or name not in people.admins(data):   # any admin found by their username, with a password or without one
        limiter.fail(addr); _record_signin(False, "recovery", name, reason="wrong code"); return _recover_page(NO_RECOVERY), 401
    why = passwords.problem(new, username, name)
    if why: return _recover_page(why), 400
    if new != again: return _recover_page(NOT_SAME), 400
    h, used = passwords.hash_pw(new), passwords.hash_pw(code)
    def change(d):
        if _recovery_used(d, code) or name not in people.admins(d): return None   # used meanwhile
        x = d["people"][name]
        s = x.get("signins") if isinstance(x.get("signins"), list) else []
        n = people.record(d, name)["n"] + 1
        x.update(pw=h, must_change=False, n=n, signins=[t for t in s if isinstance(t, (int, float)) and not isinstance(t, bool)][-1:] + [time.time()])
        d["ways"]["recovery_used"].append(used)
        return n
    try: n = people.update(change)
    except people.Unreadable: return _recover_page(people.UNREADABLE), 503
    if n is None: return _recover_page(RECOVERY_USED), 403
    lockout.clear(_lock_key(data, name, username))
    _start(who=name, via="password", n=n, exp=time.time() + FORTNIGHT); _record_signin(True, "recovery", name)
    _record_account("recovery", name, "Password set with the recovery code")
    return redirect("/home")

@app.get("/logout")
def logout():
    plan_web.signed_out(_plan_owners_of_session())   # a talk of Plan with AI is gone when its person signs out
    back = hub_signin.site() if via() == "hub" else ""   # who came in from the hub goes back to it: this app's own sign-in page has no way in for them
    session.clear(); return redirect(back or "/login")

# the tiles of the home page, in order: (title, what it opens, link, the rights that show it)
TILES = (("Committee page", "Set up, check and publish the timetable", "/", ("setup",)),
         ("Timetables", "Classes, teachers, rooms, Who's free", "/timetable", ("timetable",)),
         ("Relief", "Ask for relief, your reliefs", "/relief", ("relief", "absence.own", "relief.settings")),
         ("Student codes", "Look up a student's forgotten code", "/student-codes", ("codes.look",)),
         ("Reset a password", "A new temporary password for staff in your department", "/staff-reset", ("staff.reset",)),
         ("Exam timetable", "Exams and tests: dates, papers, rooms and invigilators", "/exams", ("exams", "committee")),
         ("Special timetable", "Different lessons for some classes on some dates", "/specials", ("timetable",)),
         ("Timetable options", "Look at and compare timetables that are not published", "/options", ("options",)),
         ("Exam planner", "Plan an exam or a common test on a calendar", "/plan", ("exams", "committee")),
         ("Admin", "Staff, students and sign-in settings", "/admin", ("admin",)),
         ("History", "Who changed what, and when", "/history", ("history", "history.dept", "history.own")))
OWN_HISTORY = "Your own changes"
OWN_ABSENCES = "Submit an absence"
GREYED = ("Committee page", "Admin", "Reset a password", "Timetable options")   # signed in with a code, these wait for the password
DUTIES_TILE = ("My exam and event duties", "Your duties, your events and the lessons that don't happen")   # in place of Exam timetable for everyone else
TO_PASSWORD = "Sign in with your password to open this."
_HOW = {"code": "Signed in with your code", "password": "Signed in with your password", "hub": "Signed in from the hub"}

def _route_exists(path):
    return any(r.rule == path for r in app.url_map.iter_rules())

def _tiles(p):
    """the tiles for the person p, in order, as (title, line, link, greyed): those they may open, and greyed those only
    their password opens (a committee member's or a head's code opens all but the setup and the admin page). Without the
    exams rights, Exam timetable is My exam and event duties: the same page shows them only their own duties (exams stage
    2) and the events they are in charge of, where they may start one (stage 4)"""
    mine, strong = rights(), (rights_table.rights(p, "password") if via() == "code" else frozenset())
    out = []
    for title, line, link, need_ in TILES:
        if link == "/exams" and not _route_exists("/exams"): continue
        if mine & set(need_):
            until = p["extras"].get("exams") if link == "/exams" else p["extras"].get("events") if link == "/specials" and "events" in mine else None
            if link == "/relief" and "relief" not in mine and "absence.own" in mine: line = OWN_ABSENCES
            if link == "/history" and not mine & {"history", "history.dept"}: line = OWN_HISTORY     # only their own changes are there
            out.append((title, f"Until {_day(until)}" if until else line, link, False))
        elif title in GREYED and strong & set(need_): out.append((title, TO_PASSWORD, "/login/password", True))
        elif link == "/exams": out.append((*DUTIES_TILE, link, False))   # anyone else signed in by name: their own exam duties there
    return out

def _since_box(p):
    """the "Since you last signed in" box for the person p, or "" (no previous sign-in, hidden with Later, or nothing to say)"""
    s = people.record(people.load(), p["name"])["signins"]
    if len(s) < 2 or session.get("later") == s[-1]: return ""
    previous = s[-2]
    scope, allow, _ = history_scope()
    if scope in (None, "own"): allow = lambda e: False     # only the committee and heads get the summary; everyone gets the published line
    try: got = history.summary(previous, allow, p["name"])
    except Exception as e:
        print(f"WARNING: the summary since the last sign-in could not be made ({type(e).__name__})", file=sys.stderr, flush=True)
        return ""
    if not got["n"] and not got["published"]: return ""
    out = ['<section class="since"><h2>Since you last signed in</h2>']
    if got["n"]:
        n, pe = got["n"], got["people"]
        out.append(f'<p class="muted small">{esc(history.when_text(previous))} · {n} change{"" if n == 1 else "s"} by {pe} {"person" if pe == 1 else "people"}</p><ul>')
        out += [f'<li><span>{esc(who)} · {esc(where)}</span><b>{c}</b></li>' for who, where, c in got["rows"]]
        if got["more"]: out.append(f'<li class="muted">and {got["more"]} more</li>')
        out.append("</ul>")
    if got["published"]:
        out.append(f'<p>{esc("The timetable was published again on " + history.when_text(got["published"]) + ".")}</p>')
    out.append('<div class="row">')
    if scope and got["n"]: out.append(f'<a href="/history?since={int(previous)}">See them</a>')
    out.append('<form method="post" action="/home/later"><button type="submit">Later</button></form></div></section>')
    return "".join(out)

@app.post("/home/later")
@need("timetable")
def home_later():
    """hides the box until the next sign-in"""
    p = who()
    if p is None: return redirect("/")
    s = people.record(people.load(), p["name"])["signins"]
    if s: session["later"] = s[-1]
    return redirect("/home")

@app.get("/home")
@need("timetable")
def home():
    """a person's tiles: only what they may open; with one tile (and nothing waiting for the password) it opens at once
    (someone signed in by name has several now)"""
    p = who()
    if p is None: return redirect("/")   # a shared code is nobody's: its own page
    got = _tiles(p)
    since_box = _since_box(p)
    if len(got) == 1 and not got[0][3] and not since_box: return redirect(got[0][2])
    tiles = "".join(f'<a class="tile{" off" if off else ""}" href="{link}"><b>{esc(title)}</b><span class="muted small">{esc(line)}</span></a>'
                    for title, line, link, off in got)
    return page("Home", f"""<main class="home"><header class="hello"><h1>Hello, {esc(p["name"])}</h1>
</header>
{since_box}<nav class="tiles">{tiles}</nav><p class="muted small foot">{esc(school_name())}</p></main>""", ("home", ""))

# ------------------------------------------------------------------------------------------------ the top bar
# One answer for the bar every page shows: what this session may open, worked out from TILES and _tiles(p) (the Home
# tiles), so the bar and Home never disagree. The Exam planner is not a tab: it is in the Exam Timetable switch.
_BAR_LABEL = {"/": "Timetable Committee", "/timetable": "Timetable", "/relief": "Relief", "/student-codes": "Student codes", "/staff-reset": "Reset a password",
              "/exams": "Exam Timetable", "/specials": "Special Timetable", "/options": "Timetable options", "/admin": "Admin", "/history": "History"}
_BAR_GREYED = {title: link for title, _, link, _ in TILES if title in GREYED}    # a greyed tile's link is the sign-in page: found by title
_BAR_KEY = {"/": "committee", "/timetable": "timetable", "/relief": "relief", "/student-codes": "codes", "/staff-reset": "reset",
            "/exams": "exams", "/specials": "specials", "/options": "options", "/admin": "admin", "/history": "history"}
_BAR_MORE = ("codes", "reset", "options")      # the keys that sit under More
_HONORIFICS = frozenset({"mr", "ms", "mrs", "mdm", "miss", "dr", "mx"})

def _initials(name):
    """the first letters of the first and last words of a name, without a title (Mr Ms Mrs Mdm Miss Dr Mx): "Ms Ada Koh" is AK"""
    words = [w for w in str(name).split() if w.rstrip(".").lower() not in _HONORIFICS]
    if not words: return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()

def _bar_item(link, grey=False, label=None):
    return dict(key=_BAR_KEY[link], label=label or _BAR_LABEL[link], href="/login/password" if grey else link, grey=TO_PASSWORD if grey else None)

def _bar_items():
    """every tab and More item the session may open, in the Home tiles' order (the Exam planner is a page of Exams, not an item)"""
    if via() == "personal": return [dict(key="timetable", label="Your timetable", href="/me", grey=None)]
    p, out = who(), []
    if p is not None:
        for title, _, link, off in _tiles(p):
            if link == "/plan": continue
            if off: out.append(_bar_item(_BAR_GREYED[title], grey=True))
            else: out.append(_bar_item(link, label="Exam duties" if title == DUTIES_TILE[0] else None))
        return out
    mine = rights()
    for title, _, link, need_ in TILES:
        if link == "/plan" or not mine & set(need_): continue
        if link == "/exams" and _exams_rights(store.published()) is None: continue
        if link == "/specials" and "committee" not in mine: continue      # a shared head, teacher or student code is nobody's (specials_page)
        out.append(dict(_bar_item(link), href="/relief/settings") if link == "/relief" and not mine & {"relief", "absence.own"} else _bar_item(link))
    return out

def _bar_subs():
    """the pages of the Relief and Exams switches that this session may open"""
    relief = [dict(key="relief", label="Relief", href="/relief")] if has("relief") or has("absence.own") else []
    if has("committee") or has("relief.save"): relief.append(dict(key="rsettings", label="Relief settings", href="/relief/settings"))
    exams, writes = [], has("exams") or has("committee")
    if writes: exams.append(dict(key="exams", label="Exam timetable", href="/exams"))
    if writes:
        exams.append(dict(key="plan", label="Exam planner", href="/plan"))
        exams.append(dict(key="esettings", label="Exam settings", href="/exams/settings"))
    return dict(relief=relief, exams=exams)

_specials_waiting_seen = dict(stamp=None, n=0)   # the folder's stamp (a directory scan, no file read) and what it held then

def _specials_waiting():
    """how many special timetables wait for the Events committee ("waiting" or "changes"): counted again only when the
    folder changed, so a page with the bar reads no file while nothing was saved"""
    seen, stamp = _specials_waiting_seen, special_files.stamp()
    if seen["stamp"] != stamp:
        seen.update(stamp=stamp, n=sum(1 for s in special_files.all_saved() if s.get("status") in ("waiting", "changes")))
    return seen["n"]

def _bar_waiting():
    """what waits for this session, by the key of the tab that shows it: "exams", the exams, tests and events waiting (the filter
    the committee page's Exams button used), with the committee right; "specials", the special timetables waiting or with changes
    waiting, with the Events committee right. None when this session has neither right, nothing is published or it cannot be counted"""
    try:
        pub, out = store.published(), {}
        if not pub or not (has("committee") or has("events")): return None
        if has("committee"):
            rows = exams_schedules.listing(_exams_today(), exams_make.published_at(pub), kinds=("exam", "test", "event"))
            out["exams"] = sum(1 for x in rows if x["status"] in ("waiting", "changes"))
        if has("events"): out["specials"] = _specials_waiting()
        return out
    except Exception as e:
        print(f"WARNING: the top bar could not count what waits ({type(e).__name__})", file=sys.stderr, flush=True)
        return None

@app.get("/api/topbar")
@need(*sorted(RIGHTS))
def topbar_answer():
    """what the top bar draws for this session: see _bar_items"""
    p, items = who(), _bar_items()
    tabs = [i for i in items if i["key"] not in _BAR_MORE]
    more = [i for i in items if i["key"] in _BAR_MORE]
    if p is not None: tabs.insert(0, dict(key="home", label="Home", href="/home", grey=None))
    me = dict(name=p["name"], initials=_initials(p["name"]), line=_group_label(p), via=_HOW.get(via(), ""), password=via() == "password") if p is not None else None
    badge = SHARED_AS[shared()] if shared() else "Student" if via() == "personal" else None
    r = jsonify(school=school_name(), home="/home" if p is not None else None, tabs=tabs, more=more, subs=_bar_subs(), me=me, badge=badge, waiting=_bar_waiting())
    r.headers["Cache-Control"] = "no-store"
    return r

# ------------------------------------------------------------------------------------------------ every request
@app.before_request
def same_site_only():
    """a change (POST, PUT, PATCH, DELETE) whose Origin, else Referer, names another site is refused, so another site
    cannot make a signed-in person's browser send one; a request with neither header is allowed"""
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"): return None
    src = request.headers.get("Origin") or request.headers.get("Referer")
    if not src: return None
    try: host = urllib.parse.urlsplit(src).netloc
    except ValueError: host = ""
    return ({"error": CROSS_SITE}, 403) if host.lower() != request.host.lower() else None

_tidied_on = None   # the day the accounts and the history were last tidied: kept in memory (once a day, and after a restart)

def _day(iso):
    try: d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError): return str(iso)
    return f"{d.day} {d.strftime('%b %Y')}"

@app.before_request
def tidy_once_a_day():
    """the first request of each day ends the Exam and Events committee extras whose date has passed, and removes history files
    over two years old. A failure here never breaks the request"""
    global _tidied_on
    today = rights_table.school_today()
    if _tidied_on == today: return None
    _tidied_on = today
    try:
        ended = []
        if people.sweep(copy.deepcopy(people.load()), today):   # write the accounts only when an end date has passed
            ended = people.update(lambda d: people.sweep(d, today))
        if ended:
            labels = dict(people.COMMITTEES)
            history.add_many([{"kind": "account", "what": "ended", "where": "Admin", "who": None, "as": "The app", "via": "app", "people": [n], "split": True,
                               "changes": [{"name": n, "field": k, "was": until, "now": None}],
                               "text": f"{labels[k]} access ended (until {_day(until)})"} for n, k, until in ended])
        history.prune(today)
    except Exception as e:
        print(f"WARNING: the daily tidy of the accounts and the history failed ({type(e).__name__})", file=sys.stderr, flush=True)
    return None

_OPEN = {"/login", "/login/password", "/login/recover", "/logout", "/account/password", "/student", "/healthz"}

@app.before_request
def password_first():
    """a one-time password is changed before any page or call"""
    if request.path in _OPEN or request.path.startswith("/static/"): return None
    return _must_change_first()

@app.get("/healthz")
def health(): return {"ok": True}

# ------------------------------------------------------------------------------------------------ committee: setup editor
@app.get("/")
@need("setup", "timetable", "own")
def index():
    """the committee page for whoever may see the setup; everyone else to their own page"""
    if has("setup"): return app.send_static_file("index.html")
    if who() is not None: return redirect("/home")
    if has("own"): return redirect("/me")
    return redirect("/timetable")

def kind_ok(kind):
    if kind not in ("primary", "secondary"): abort(404)
    return kind

def sample(kind):
    if ("s", kind) not in _cache: _cache[("s", kind)] = secondary() if kind == "secondary" else primary()
    return copy.deepcopy(_cache[("s", kind)])

def blank(kind):
    s = sample(kind)
    keep = [r for r in s["rules"] if r["rule"] in ("Once a day per group", "Avoid after-school slots")]
    s.update(venues=[], classes=[], teachers=[], blocks=[], lessons=[], students=[], combinations=[], rules=keep)
    s["school"]["name"] = os.environ.get("SCHOOL_NAME") or "My School"
    return s

def xlsx_bytes(spec):
    buf = io.BytesIO(); write_template(spec, buf); buf.seek(0); return buf

@app.get("/api/meta/<kind>")
@need("setup")
def meta(kind):
    sc = defaults(kind_ok(kind))
    return jsonify(rule_types=[dict(rule=a, scopes=b, needs_time=c == "Y", needs_number=d == "Y", meaning=e, example=f) for a, b, c, d, e, f in RULE_TYPES],
                   scopes=SCOPES, codes=CODES, defaults=sc, setting_rules=SETTING_RULES,
                   roles=[dict(role=a, what=b, allowance=c, group=d) for a, b, c, d in ROLES], skill_version=SKILL_VERSION)

@app.get("/api/sample/<kind>")
@need("setup")
def api_sample(kind): return jsonify(sample(kind_ok(kind)))

@app.get("/api/blank/<kind>")
@need("committee")
def api_blank(kind): return jsonify(blank(kind_ok(kind)))

@app.post("/api/build")
@need("committee")
def build():
    spec = request.get_json(force=True, silent=True)
    if not spec or "school" not in spec: return {"error": "No setup data sent."}, 400
    for k in ("venues", "classes", "subjects", "teachers", "blocks", "lessons", "rules", "students", "choices"): spec.setdefault(k, [])
    spec["school"]["config_id"] = store.config_id(spec)
    try: buf = xlsx_bytes(spec)
    except Exception as e: return {"error": f"Could not build the workbook: {e}"}, 400
    name = "".join(ch for ch in (spec["school"].get("name") or "School") if ch.isalnum() or ch in " -_").strip().replace(" ", "_") or "School"
    return send_file(buf, as_attachment=True, download_name=f"{name}_Timetable_Setup.xlsx", mimetype=XLSX)

@app.post("/api/import")
@need("committee")
def import_xlsx():
    f = request.files.get("file")
    if not f: return {"error": "No file."}, 400
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp: path = tmp.name
    try:
        f.save(path)
        try: spec = read_template(path)
        except Exception as e: return {"error": f"That does not look like a setup workbook from this app ({e})."}, 400
        try: nonames.clean_files(path, None)   # a student with no ID is refused; the file loses its student names
        except ValueError as e: return {"error": str(e)}, 400
    finally: os.unlink(path)
    nonames.strip_spec(spec)   # the browser is never sent a student's name
    return jsonify(spec)

def unfilled_rows(spec):
    """a sentence about the teaching-group rows of step 5 with no subject, which the workbook leaves out ("+ Add teaching group"
    makes such a row, and a row nobody filled in is saved with no fields at all); "" when every row has its subject"""
    rows = [x if isinstance(x, dict) else {} for x in spec.get("lessons") or []]
    rows = [x for x in rows if not str(x.get("subject") or "").strip()]
    if not rows: return ""
    said = lambda x: " ".join(str(v) for v in (x.get("block") or "", ", ".join(str(c) for c in x.get("classes") or [] if c) or "", ", ".join(str(t) for t in x.get("teachers") or [] if t) or "") if v)
    part = [said(x) for x in rows if said(x)]; n, e = len(rows), len(rows) - len(part)
    which = ([f"{e} with nothing filled in"] if e else []) + ([f"{len(part)} with {'; '.join(part[:6])}{' and more' if len(part) > 6 else ''}"] if part else [])
    return (f"{n} teaching group row{'s' if n > 1 else ''} on step 5 {'have' if n > 1 else 'has'} no subject, so {'they are' if n > 1 else 'it is'} left out of the workbook and of the timetable "
            f"({', '.join(which)}). On step 5's Table view, give {'each' if n > 1 else 'it'} a subject or delete {'them' if n > 1 else 'it'}.")

def normalise(spec):
    """the editor's JSON -> the exact spec an agent would read from the workbook (codes, periods and lesson lengths worked out)"""
    for k in ("venues", "classes", "subjects", "teachers", "blocks", "lessons", "rules", "students", "choices", "staff_periods", "study_periods"): spec.setdefault(k, [])
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp: path = tmp.name
    try:
        write_template(spec, path); return read_template(path)
    finally: os.unlink(path)

@app.post("/api/check")
@need("committee")
def check_setup():
    """Will it fit? The sums on the setup as it is in the editor, before it goes to an outside agent: class periods
    against the day, lessons against the stretches between breaks, special rooms, teachers' time, rules that cannot be
    used. Returns every finding, critical first"""
    spec = request.get_json(force=True, silent=True)
    if not spec or "school" not in spec: return {"error": "No setup data sent."}, 400
    try:
        norm = normalise(copy.deepcopy(spec)); found = checks.findings(norm)
        fall = checks.with_fallbacks(norm) if norm.get("choices") else None
    except Exception as e: return {"error": f"The setup could not be checked: {e}"}, 400
    if (left := unfilled_rows(spec)): found.append(dict(level=checks.WARNING, area="lessons", text=left))
    crit = sum(1 for f in found if f["level"] == checks.CRITICAL)
    return jsonify(findings=found, critical=crit, warnings=len(found) - crit, fallbacks=fall)

@app.post("/api/read-table")
@need("committee")
def read_table():
    """the rows of an uploaded spreadsheet. On the Students step: its Students sheet if it has one, else its first sheet.
    With the form field sheet=teachers (step 4): the first sheet whose name contains "teacher", else its first sheet"""
    import openpyxl
    f = request.files.get("file")
    if not f: return {"error": "No file."}, 400
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        f.save(tmp.name); path = tmp.name
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        if request.form.get("sheet") == "teachers":
            ws = next((w for w in wb.worksheets if "teacher" in w.title.lower()), wb.worksheets[0])
        else: ws = wb["Students"] if "Students" in wb.sheetnames else wb.worksheets[0]
        cell = lambda v: "" if v is None else str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()
        rows = [[cell(v) for v in r] for r in ws.iter_rows(max_row=5000, max_col=60, values_only=True)]
        wb.close()
        width = max((max((i + 1 for i, v in enumerate(r) if v), default=0) for r in rows), default=0)
        rows = [r[:width] for r in rows]   # max_col pads every row to 60: keep only the columns that hold something
    except Exception as e: return {"error": f"Could not read that file ({e})."}, 400
    finally: os.unlink(path)
    return {"rows": [r for r in rows if any(r)]}

@app.get("/api/setup")
@need("setup")
def get_setup():
    r = store.setup_record()
    return jsonify(spec=r["spec"], v=r["v"], saved_at=r["saved_at"])

@app.put("/api/setup")
@need("committee")
def put_setup():
    """Save the whole setup (body {spec, why}; a bare spec is accepted too): everyone who has it open fetches it again"""
    body = request.get_json(force=True, silent=True)
    body = body if isinstance(body, dict) else {}
    spec, why = (body, "Saved") if "school" in body else (body.get("spec"), str(body.get("why") or "Saved")[:80])
    if not isinstance(spec, dict) or "school" not in spec: return {"error": "No setup data sent."}, 400
    try: return store.replace_setup(spec, why, by=by())
    except ValueError as e: return {"error": str(e)}, 400

def _changes_reply(since, client, upto=None):
    return {**store.changes_since(since, client, upto), "others": store.seen(client)}

def _int(x):
    try: return int(x)
    except (TypeError, ValueError): return 0

@app.get("/api/setup/changes")
@need("setup")
def get_setup_changes():
    return _changes_reply(_int(request.args.get("since")), str(request.args.get("client") or "")[:40])

@app.post("/api/setup/changes")
@need("setup")
def post_setup_changes():
    """a change as operations; the answer carries what others changed meanwhile, so the caller catches up in the same call"""
    body = request.get_json(force=True, silent=True)
    body = body if isinstance(body, dict) else {}
    client, ops = str(body.get("client") or "")[:40], body.get("ops")
    if not isinstance(ops, list): return {"error": "No changes sent."}, 400
    split = None
    if is_head():
        # judged on the setup as it is under the store's lock, when the change is applied: what a head may not make is
        # skipped and named in the answer, the rest of their work is applied. A head signed in by name changes only their
        # departments (their record's; the shared heads' code: every department, as today)
        depts = head_depts()
        sync.head_prepare(ops, depts)    # a teacher a head adds is provisional, in one of their departments
        split = lambda spec, o: sync.head_split(spec, o, depts)
    since = _int(body.get("since"))
    told = {}
    try: v, refused, mine = store.apply_changes(ops, client, since=since, filter=split, by=by(), told=told)
    except store.Replaced: return _changes_reply(since, client)
    except store.Refused as e: return {"error": str(e)}, 403
    except LookupError: return {"error": "There is no saved setup to change yet."}, 409
    reply = _changes_reply(since, client, v)
    if mine is not None: reply["mine"] = mine    # the version of the sender's own ops: the page applies patches below it first and above it last
    if refused: reply["refused"] = [dict(i=i, why=why) for i, why in refused]
    said = _follow_students(told)
    if said: reply["students"] = said
    return reply

STUDENTS_NOT_UPDATED = "The published timetable was not updated. Press Update the published timetable on the Students step."

def _follow_students(told):
    """bring the students a save named up to date on the published timetable: {"outcome": ...}, {"error": ...} when that
    failed (the save itself stands; only the exception's type is printed), or None when there is nothing to say"""
    if not told.get("students"): return None
    try: out = students.follow(told["students"], by(), told.get("batch"))
    except Exception as e:
        print(f"students.follow failed: {type(e).__name__}", file=sys.stderr)
        return {"error": STUDENTS_NOT_UPDATED}
    if out is None: return None
    try: return {"outcome": out, "status": students.status()}
    except Exception as e:    # the update is made: only the status line is missing
        print(f"students.status failed: {type(e).__name__}", file=sys.stderr)
        return {"outcome": out}

# ---- Personal Time: one hour a week for each teacher (personal.py), chosen from the timetable of the draft or the published one

PT_NONE = "There is no timetable yet. Upload one on step 8 first."
PT_STALE = "The setup or the timetable changed since these hours were chosen. Choose again."

def _pt_stamp(v):
    """(kind, stamp) of the timetable the rule would read now with the setup at version v, or None with none: 12 hex over [v, kind, the draft's stamp or the published_at]"""
    meta = store.read_json(draft._p("meta.json"), {}) if draft.exists() else None
    if meta is not None and not draft.started_for_some_dates(meta): kind, part = "draft", draft.stamp(meta, dict(v=v))
    else:
        pub = store.published()
        if pub is None: return None
        kind, part = "published", (pub.main.get("meta") or {}).get("published_at")
    return kind, hashlib.sha1(json.dumps([v, kind, part]).encode()).hexdigest()[:12]

def _pt_rstamp(v):
    """the stamp a removal is checked against: the timetable's when there is one, else the setup version alone (removing needs no timetable)"""
    got = _pt_stamp(v)
    return got[1] if got else hashlib.sha1(json.dumps([v, None, None]).encode()).hexdigest()[:12]

def _pt_read(rec):
    """what the rule reads, or None with no timetable: dict(kind, text, lessons, days, unplaced, stamp). The draft with its fixes applied, unless it was
    started for some dates; else the main published timetable (its teachers matched to the setup's names of now, as publish does). A special timetable never"""
    spec = rec["spec"]
    if not isinstance(spec, dict) or not spec.get("school"): return None
    got = _pt_stamp(rec["v"])
    if got is None: return None
    kind, stamp = got
    if kind == "draft":
        meta = store.read_json(draft._p("meta.json"), {}); m, rec, fx = draft.model_now(rec)
        return dict(kind=kind, text=f"the draft on step 8 (uploaded {versions.when(meta.get('uploaded_at'))})", lessons=m["lessons"], days=m["days"], unplaced=draft._count(fx["pool"]), stamp=stamp)
    pub = store.published(); m, at = pub.main["model"], (pub.main.get("meta") or {}).get("published_at")
    now = renamed_teachers(spec)
    lessons = [dict(l, teachers=renamed_names(l.get("teachers") or [], now)) for l in m["lessons"]] if now else m["lessons"]
    return dict(kind=kind, text=f"the published timetable (published {versions.when(at)})", lessons=lessons, days=m["days"], unplaced=0, stamp=stamp)

def _pt_n(n): return f"{n} teacher{'' if n == 1 else 's'}"

PT_BAD_OFF = "Choose the days as they are named on the timetable."

def _pt_off(body):
    """(ok, off) from a request body: off absent or None = the saved ticks (None); else it must be a list of strings (names not on the timetable are ignored by the rule)"""
    off = body.get("off") if isinstance(body, dict) else None
    if off is None: return True, None
    return (True, off) if isinstance(off, list) and all(isinstance(x, str) for x in off) else (False, None)

def _pt_ticks(used, hours):
    """the sentence's part about the ticked days: appended to the hours' sentence, or the whole sentence when only the ticks changed"""
    if hours: return "; never on " + ", ".join(used) if used else "; any day again"
    return "Personal Time is never on " + ", ".join(used) if used else "Personal Time may fall on any day again"

def _pt_safe(build):
    """a setup or timetable the rule cannot read (step 0's period minutes blank, a start time that is not a time): step 8's sentence, 400, not a server error"""
    try: return build()
    except Exception as e:
        if not isinstance(e, ValueError): app.logger.exception("reading the timetable for Personal Time")
        return {"error": f"Could not read the files: {e}"}, 400

@app.get("/api/personal-time")
@need("committee")
def personal_time_get():
    """how many teachers have a Personal Time row, the most of them in one period, the rows that fall on something, and which timetable was read"""
    def build():
        rec = store.setup_record(); spec = rec["spec"] if isinstance(rec["spec"], dict) else {}
        src = _pt_read(rec) if spec.get("school") else None
        rows = [r for r in staff_rows(spec) if personal.is_personal(r)] if spec.get("school") else []
        out = dict(teachers=len({r["teachers"][0].strip() for r in rows}), together=0, clashes=[], source=dict(kind=None, text=PT_NONE), stamp=_pt_rstamp(rec["v"]))
        ds = spec.get("day_structure") if isinstance(spec.get("day_structure"), dict) else {}
        first = next((v for v in ds.values() if isinstance(v, dict)), {})
        days = list(src["days"]) if src else list(first)
        out.update(days=days, off=personal.off_days(spec, days))
        if src:
            out.update(together=personal.together(spec, src["lessons"], src["days"]), clashes=personal.clashes(spec, src["lessons"], src["days"]), source=dict(kind=src["kind"], text=src["text"]))
        return jsonify(out)
    return _pt_safe(build)

@app.post("/api/personal-time/choose")
@need("committee")
def personal_time_choose():
    """the proposal for a mode (afresh, clash, missing) with the stamp it was made at; the page sends no rows back, the server works it out again on save"""
    body = request.get_json(force=True, silent=True); mode = body.get("mode") if isinstance(body, dict) else None
    if mode not in personal.MODES: return {"error": "Choose which teachers to give an hour."}, 400
    ok, off = _pt_off(body)
    if not ok: return {"error": PT_BAD_OFF}, 400
    def build():
        rec = store.setup_record(); src = _pt_read(rec)
        if src is None: return {"error": PT_NONE}, 409
        p = personal.choose(rec["spec"], src["lessons"], src["days"], mode, off)
        return jsonify(dict(p, mode=mode, stamp=src["stamp"], source=dict(kind=src["kind"], text=src["text"]), unplaced=src["unplaced"]))
    return _pt_safe(build)

@app.post("/api/personal-time/save")
@need("committee")
def personal_time_save():
    """save the hours as ONE change to the setup, tagged with its sentence for History: refused when the setup or the timetable is not what the stamp
    was made at (the proposal is worked out again here, on the setup as it is under the store's lock, and never read from the body)"""
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    mode, client = body.get("mode"), str(body.get("client") or "")[:40]
    if mode not in personal.MODES + ("remove",): return {"error": "Choose which teachers to give an hour."}, 400
    ok, off = _pt_off(body) if mode != "remove" else (True, None)
    if not ok: return {"error": PT_BAD_OFF}, 400
    rec = store.setup_record(); spec = rec["spec"]
    if not isinstance(spec, dict) or not spec.get("school"): return {"error": "There is no saved setup to change yet."}, 409
    src = None if mode == "remove" else _pt_read(rec)    # removing needs no timetable: its stamp is the setup version (and the timetable's, when there is one)
    if mode != "remove" and src is None: return {"error": PT_NONE}, 409
    stamp = _pt_rstamp(rec["v"]) if mode == "remove" else src["stamp"]
    if body.get("stamp") != stamp: return {"error": PT_STALE}, 409
    owner = {r.get("_id"): r["teachers"][0].strip() for r in staff_rows(spec) if personal.is_personal(r)}
    if mode == "remove":
        ops = personal.remove_all(spec); n = len({owner.get(o[2]) for o in ops}); sentence = f"Removed Personal Time for {_pt_n(n)}"
    else:
        p = personal.choose(spec, src["lessons"], src["days"], mode, off); ops = personal.ops(spec, p)
        n = len({x["teacher"] for x in p["picks"]} | ({owner.get(i) for i in p["remove"]} - {None}))
        hours = bool(p["picks"] or p["remove"])
        sentence = (f"Gave {_pt_n(n)} Personal Time" if not owner else f"Chose Personal Time again for {_pt_n(n)}") if hours else ""
        if p["off_changed"]: sentence += _pt_ticks(p["off"], hours)
    if not ops: return {"v": rec["v"], "sentence": "Nothing to change."}
    def same(cur, o):    # under the store's lock: the setup is the one the rows were chosen on, and the timetable (the draft's fixes live outside the lock) still has the stamp
        return None if cur == spec and _pt_rstamp(rec["v"]) == stamp else PT_STALE
    try: v, _, mine = store.apply_changes(ops, client, check=same, since=rec["v"], by=by(), tag={"personal": sentence})
    except store.Replaced: return {"error": PT_STALE}, 409
    except store.Refused as e: return {"error": str(e)}, 409
    except LookupError: return {"error": "There is no saved setup to change yet."}, 409
    return {"v": mine or v, "sentence": sentence}

@app.get("/api/students/published")
@need("committee")
def students_published():
    return jsonify(students.status())

@app.get("/api/students/skeleton")
@need("committee")
def students_skeleton():
    k = students.skeleton()
    if k is None: return {"error": "No timetable is published yet."}, 404
    return _gz(jsonify(k))

@app.post("/api/students/update")
@need("committee")
def students_update():
    """bring the whole student list into step with the published timetable. expect: the counts {change, add, remove}
    the member was asked about (an older page sends none); when they no longer hold nothing is written"""
    body = request.get_json(force=True, silent=True)
    expect = None
    if isinstance(body, dict) and "expect" in body:
        e = body["expect"]
        if not (isinstance(e, dict) and all(type(e.get(k)) is int for k in ("change", "add", "remove"))):
            return {"error": "Check the numbers and press Update again."}, 400
        expect = {k: e[k] for k in ("change", "add", "remove")}
    out = students.update_all(by(), expect=expect)
    if out is None: return {"error": "No timetable is published yet."}, 409
    if out.get("changed"):
        return {"error": "The list or the published timetable changed. Check the numbers and press Update again.", "status": students.status()}, 409
    return jsonify(outcome=out, status=students.status())

@app.get("/api/setup/copies")
@need("committee")
def get_setup_copies():
    return jsonify(store.copies())

@app.post("/api/setup/restore")
@need("committee")
def restore_setup():
    body = request.get_json(force=True, silent=True)
    try: return store.restore(str((body or {}).get("id") or ""), by=by())
    except KeyError: return {"error": "That copy is not there any more."}, 404
    except ValueError as e: return {"error": str(e)}, 400

@app.get("/api/past-setups")
@need("committee")
def past_setups():
    """earlier copies to restore emptied student groups and band classes from: who has groups and which bands have
    classes in each (the editor fills only what is empty now)"""
    return {"copies": [dict(id=x["id"], what=x["what"], when=x["when"],
                            groups={str(s.get("id") or "").strip(): s["groups"] for s in x["spec"].get("students") or [] if s.get("groups")},
                            classes={b["block"]: b["classes"] for b in x["spec"].get("blocks") or [] if b.get("block") and b.get("classes")})
                       for x in store.past_setups()[:12]]}

def _save_uploads(work):
    """the setup workbook and timetable sent with the request, saved in work: (setup path or None, timetable path). A
    database this app or the skill made holds its setup, so it can come alone."""
    from ttgen.database import is_db
    a, b = request.files.get("setup"), request.files.get("timetable")
    if not b: raise ValueError("Send the timetable: a workbook with a Lessons sheet, or a timetable database (.sqlite).")
    tp = os.path.join(work, "timetable" + (".sqlite" if str(b.filename or "").lower().endswith((".sqlite", ".sqlite3", ".db")) else ".xlsx")); b.save(tp)
    sp = None
    if a: sp = os.path.join(work, "setup.xlsx"); a.save(sp)
    elif not is_db(tp): raise ValueError("Send the setup workbook too (only a timetable database from this app can come alone).")
    return sp, tp

def _uploaded_timetable(work, keep_names=False):
    """the files sent with the request, read against their own setup: (setup path or None, timetable path, export model). The files lose their
    student names first (a student with no ID is a ValueError) unless keep_names: /api/export keeps nothing"""
    from ttgen.export import model_from_files
    sp, tp = _save_uploads(work)
    if not keep_names: nonames.clean_files(sp, tp)
    try: m = model_from_files(sp, tp)
    except Exception as e: raise ValueError(f"Could not read the files: {e}")
    if not m["lessons"]: raise ValueError("The timetable has no lessons.")
    return sp, tp, m

def _zip_response(m, out, base):
    """the printouts folder out (named base inside the zip) as the zip answer, with the X-Checks sentence of the model m"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(out):
            for fn in sorted(files): full = os.path.join(root, fn); z.write(full, os.path.join(base, os.path.relpath(full, out)))
    buf.seek(0); ch = m["checks"]
    resp = send_file(buf, as_attachment=True, download_name=f"{base} - timetables.zip", mimetype="application/zip")
    resp.headers["X-Checks"] = "All checks passed." if ch["ok"] else f"{len(ch['problems'])} problems found: see the Read me sheet or the Checks tab."
    return resp

@app.post("/api/export")
@need("committee")
def export_printouts():
    """setup workbook + timetable (a workbook with a Lessons sheet, or a timetable database) -> zip with the combined
    Excel, the HTML finder, the PDFs and the database. A database this app made holds its setup, so it can come alone."""
    from ttgen.export import export_all, safe_name
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try: _, _, m = _uploaded_timetable(work, keep_names=True)
        except ValueError as e: return {"error": str(e)}, 400
        base = safe_name(f"{m['school']['name']} {m['school']['timetable']}")
        out = os.path.join(work, "out", base)
        export_all(m, out, individual=request.form.get("single", "1") == "1", zip_individual=False, log=lambda *x: None)
        return _zip_response(m, out, base)
    finally: shutil.rmtree(work, ignore_errors=True)

NO_SETUP = "Save the school's setup first: the timetable is checked against it."

def _checked(build, sentences=False):
    """the draft checked against the setup, as JSON; a check that goes wrong is a sentence (400), not a server error.
    sentences: a ValueError is already a sentence for the committee, and no draft is a 404"""
    try: return jsonify(build())
    except draft.NoDraft as e: return {"error": str(e)}, 404
    except ValueError as e: return {"error": str(e) if sentences else f"Could not read the files: {e}"}, 400
    except Exception as e:
        if type(e) is LookupError: return {"error": NO_SETUP}, 409   # no setup saved (a KeyError or IndexError is a fault in the check)
        app.logger.exception("checking the draft")
        return {"error": f"Could not check the timetable against the setup: {e}"}, 400

def _draft_entry(what, text, where="Step 8 · Edit and Publish", kind="draft", link="/"):
    """one history entry for step 8 or a publish (call after the action worked). A failure to write it never fails the action"""
    e = {"kind": kind, "what": what, "where": where, "text": text, "link": link, **by()}
    try: history.add(e)
    except Exception as x: print(f"WARNING: a timetable change could not be recorded in the history ({type(x).__name__})", file=sys.stderr, flush=True)

def _worked(r):
    return not isinstance(r, tuple) and getattr(r, "status_code", 200) == 200

@app.post("/api/draft")
@need("committee")
def draft_upload():
    """a timetable made outside the app (the skill with an AI agent, or another program) becomes the draft: kept on the
    server and checked against the saved setup. The draft it replaces is kept as a version (replace=1 is still accepted and ignored)."""
    spec, _ = store.load_setup()
    if not spec: return {"error": NO_SETUP}, 409
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try:
            sp, tp = _save_uploads(work)
            name = os.path.basename(str(request.files["timetable"].filename or "").replace("\\", "/"))[:120] or "an uploaded file"
            got = {}
            m = draft.save(sp, tp, name, spec, by=by()["as"], out=got)
            kept = got.get("kept")
        except ValueError as e: return {"error": str(e)}, 400
        r = _checked(lambda: dict(draft.info(model=m), kept=kept))
        if _worked(r): _draft_entry("upload", f"Uploaded {name}" + (f"; the draft before is kept as version “{kept['name']}”" if kept else ""))
        return r
    finally: shutil.rmtree(work, ignore_errors=True)

@app.get("/api/draft")
@need("committee")
def draft_get():
    return _checked(lambda: draft.info() or {"draft": None})

@app.get("/api/draft/renames")
@need("committee")
def draft_renames():
    """the renamed teachers a publish will ask about (_rename_pairs, as _renames_shown gives them). Kept out of /api/draft:
    every answer that carries the draft must equal that one (the page compares them so as not to redraw)"""
    return jsonify(renames=_renames_shown(_rename_pairs()))

@app.post("/api/draft/decide")
@need("committee")
def draft_decide():
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    key = str(body.get("key") or "")
    try:
        try: w = next((w for w in (draft.info() or {}).get("warnings", []) if w.get("key") == key), None)
        except Exception: w = None
        uid = body.get("upload_id"); out = jsonify(draft.decide(key, body.get("answer"), by=by(), upload_id=uid if isinstance(uid, str) else None))
        _draft_entry("decide", f"Decided: {body.get('answer')} — {w['text'] if w else key}")
        return out
    except ValueError as e: return {"error": str(e)}, 400
    except LookupError: return {"error": NO_SETUP}, 409

@app.get("/api/draft/grid")
@need("committee")
def draft_grid():
    return _checked(lambda: draft.grid(request.args.get("view"), request.args.get("name")), sentences=True)

@app.get("/api/draft/options")
@need("committee")
def draft_options():
    q = request.args
    if q.get("add") is None and q.get("id") is None: return {"error": "Say which lesson."}, 400
    return _checked(lambda: draft.options(q.get("id"), q.get("group"), q.get("add"), q.get("n")), sentences=True)

def _gz(r):
    """a 200 answer gzip'd when the request accepts it (the board is large and repeats itself)"""
    r.vary.add("Accept-Encoding")
    if r.status_code != 200 or "gzip" not in request.headers.get("Accept-Encoding", "").lower(): return r
    r.set_data(gzip.compress(r.get_data(), 5)); r.headers["Content-Encoding"] = "gzip"; return r

@app.get("/api/draft/board")
@need("committee")
def draft_board():
    r = _checked(draft.board, sentences=True)
    return _gz(r) if isinstance(r, Response) else r

@app.get("/api/draft/slots")
@need("committee")
def draft_slots():
    if request.args.get("id") is None: return {"error": "Say which lesson."}, 400
    return _checked(lambda: draft.slots(request.args.get("id")), sentences=True)

@app.get("/api/draft/place")
@need("committee")
def draft_place():
    """one place a lesson may be dropped on, judged with a place beside, and the collisions there listed (nothing is changed)"""
    if request.args.get("id") is None: return {"error": "Say which lesson."}, 400
    try: d, p = int(request.args.get("d")), int(request.args.get("p"))
    except (TypeError, ValueError): return {"error": "Say which place."}, 400
    return _checked(lambda: draft.place(request.args.get("id"), d, p), sentences=True)

@app.get("/api/draft/lesson")
@need("committee")
def draft_lesson():
    """who and which room could take one lesson row, for the board's editor (nothing is changed)"""
    if request.args.get("id") is None: return {"error": "Say which lesson."}, 400
    return _checked(lambda: draft.lesson(request.args.get("id"), request.args.get("group") or None), sentences=True)

@app.get("/api/draft/about")
@need("committee")
def draft_about():
    """a read-only look-up about one lesson (kind=lesson&id, optionally group and teacher) or empty period (kind=place&by&name&d&p), q one of ask.QUESTIONS; other: the
    teacher a trade is with. What the page sent is cleaned by ask.subject: a number that is not one stays text and is refused there with its sentence"""
    a = request.args; num = lambda v: int(v) if v and re.fullmatch(r"-?\d{1,9}", v) else v
    raw = dict(kind=a.get("kind"), id=num(a.get("id")), group=a.get("group") or None, teacher=a.get("teacher") or None, by=a.get("by"), name=a.get("name"), d=num(a.get("d")), p=num(a.get("p")))
    return _checked(lambda: draft.about(a.get("q"), raw, a.get("other") or None), sentences=True)

@app.post("/api/draft/fix")
@need("committee")
def draft_fix():
    body = request.get_json(force=True, silent=True); r = _checked(lambda: draft.fix(body, stamp=_stamp_of(body)), sentences=True)
    if _worked(r): _draft_entry("fix", draft.last_fix_text() or "A fix")
    return r

@app.post("/api/draft/undo")
@need("committee")
def draft_undo():
    was = draft.last_batch_texts(); r = _checked(draft.undo, sentences=True)   # read before: the undo drops the newest fix and its batch
    if _worked(r): _draft_entry("undo", f"Undid: {(was or [None])[0]}" if len(was) <= 1 else f"Undid {len(was)} fixes: " + "; ".join(t or "" for t in was))
    return r

@app.get("/api/draft/suggest")
@need("committee")
def draft_suggest():
    return _checked(lambda: draft.suggest(request.args.get("key") or ""), sentences=True)

def _stamp_of(body):
    """the stamp a request carries (the draft's, as the page last read it), or None when it has none or it is not text"""
    s = body.get("stamp") if isinstance(body, dict) else None; return s if isinstance(s, str) else None

def _posted_fixes():
    body = request.get_json(force=True, silent=True); return body.get("fixes") if isinstance(body, dict) else None

@app.post("/api/draft/fixes")
@need("committee")
def draft_fixes():
    r = _checked(lambda: draft.fix_many(_posted_fixes(), stamp=_stamp_of(request.get_json(force=True, silent=True))), sentences=True)
    if _worked(r):
        ts = draft.last_batch_texts(); _draft_entry("fix", (f"{len(ts)} fixes: " if len(ts) != 1 else "1 fix: ") + "; ".join(t or "" for t in ts))
    return r

@app.post("/api/draft/rooms")
@need("committee")
def draft_rooms():
    """the Rooms list: many room and wet-weather room changes judged together (so lessons at one time can trade rooms), and made as one batch when save is true
    (see draft.rooms); the history line counts the two kinds apart (draft.rooms_said)"""
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    save = bool(body.get("save"))
    r = _checked(lambda: draft.rooms(body.get("changes"), stamp=_stamp_of(body), save=save), sentences=True)
    if save and _worked(r) and r.get_json().get("made"):
        fl = draft.last_batch(); _draft_entry("fix", f"{draft.rooms_said([f.get('kind') for f in fl])}: " + "; ".join(f.get("text") or "" for f in fl))   # the two kinds counted apart
    return r

@app.post("/api/draft/days")
@need("committee")
def draft_days():
    """Change some days: lunch taken away (or put back), lessons shifted and a note, for some classes on some days, as one batch when save is true (see draft.change_days)"""
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    save = body.get("save") is True
    r = _checked(lambda: draft.change_days(body, stamp=_stamp_of(body), save=save, anyway=body.get("anyway")), sentences=True)
    if save and _worked(r):
        ts = draft.last_batch_texts(); _draft_entry("fix", f"Changed some days ({len(ts)} change{'' if len(ts) == 1 else 's'}): " + "; ".join(t or "" for t in ts))
    return r

@app.post("/api/draft/preview")
@need("committee")
def draft_preview():
    return _checked(lambda: draft.preview(_posted_fixes()), sentences=True)

NO_TYPED = "Typing a request is not set up on this server."

@app.post("/api/draft/ask")
@need("committee")
def draft_ask():
    """the lead's typed request: the words read into an ask by a language model, then answered from the draft with the helper's own checks. 200 for every outcome
    about the request itself (ok false carries the sentence). Nothing is stored or logged: not the words, the ask or the answer."""
    if not typed.enabled(): return {"error": NO_TYPED}, 404
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict): return {"error": "Send the request as JSON."}, 400
    try: return jsonify(draft.ask(body.get("words"), body.get("pick"), body.get("ask")))
    except draft.NoDraft as e: return {"error": str(e)}, 404            # as the other draft routes say it
    except Exception as e:
        if type(e) is LookupError: return {"error": NO_SETUP}, 409
        # typed.read never raises, so a fault here came after the words were read. Logged as the type and the frames only: the message could hold the key or the words.
        app.logger.error("typed request failed after reading: %s\n%s", type(e).__name__, "".join(traceback.format_tb(e.__traceback__)))
        return jsonify(ok=False, error=typed.BROKE)                    # 200, never a 500

@app.get("/api/draft/download")
@need("committee")
def draft_download():
    """the draft with its fixes as a timetable database, to carry on elsewhere"""
    from ttgen.export import safe_name
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try: m = draft._now()[0]; path = os.path.join(work, "draft.sqlite"); draft.database(path)
        except draft.NoDraft as e: return {"error": str(e)}, 404
        except draft.NamesTwice as e: return {"error": str(e)}, 409
        except draft.NotPlaced as e: return {"error": str(e), "unplaced": e.count}, 409
        except LookupError: return {"error": NO_SETUP}, 409
        except Exception as e:
            app.logger.exception("downloading the draft"); return {"error": f"Could not make the file: {e}"}, 400
        with open(path, "rb") as f: data = io.BytesIO(f.read())
        return send_file(data, as_attachment=True, download_name=safe_name(f"{m['school']['name']} {m['school']['timetable']}") + " - draft.sqlite", mimetype="application/vnd.sqlite3")
    finally: shutil.rmtree(work, ignore_errors=True)

def _version_error(e):
    """a ValueError from versions.* as a sentence: 404 for a version that is not there, else 400"""
    return {"error": str(e)}, (404 if str(e) == "There is no such version." else 400)

@app.get("/api/draft/versions")
@need("committee")
def draft_versions():
    """the saved versions of the draft, newest first, with the draft's own counts and the published timetable's"""
    try:
        j = draft.info(); summary = None
        if j: summary = dict(source=j.get("source"), fixes=len(j.get("fixes") or []), critical=j["critical"], warnings=sum(1 for w in j["warnings"] if not w.get("decision") and not w.get("crit")))
        now = compare.published_counts(); live = versions.published(now["published_at"]) if now else None
        return jsonify(versions=versions.listing(), draft=summary, published=now, published_version=live["id"] if live else None)
    except LookupError: return {"error": NO_SETUP}, 409
    except Exception as e:
        app.logger.exception("listing the versions"); return {"error": f"Could not list the versions: {e}"}, 400

@app.post("/api/draft/versions")
@need("committee")
def draft_version_save():
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    try: v = versions.save(body.get("name"), by()["as"])
    except ValueError as e: return _version_error(e)
    _draft_entry("version", f"Saved version “{v['name']}”")
    return jsonify(v)

@app.post("/api/draft/versions/<vid>/open")
@need("committee")
def draft_version_open(vid):
    try: got = versions.open_version(vid, by()["as"])
    except ValueError as e: return _version_error(e)
    kept, opened = got["kept"], got["opened"]
    _draft_entry("version", f"Opened version “{opened['name']}”" + (f"; the draft before is kept as version “{kept['name']}”" if kept else ""))   # the version is the draft now, whatever the check below says
    r = _checked(lambda: dict(info=draft.info() or {"draft": None}, kept=kept, opened=opened))
    return r if _worked(r) else (dict(r[0], kept=kept, opened=opened), r[1])

@app.delete("/api/draft/versions/<vid>")
@need("committee")
def draft_version_delete(vid):
    try: v = versions.delete(vid)
    except ValueError as e: return _version_error(e)
    _draft_entry("version", f"Deleted version “{v['name']}”")
    return jsonify(deleted=v)

@app.get("/api/draft/versions/<vid>/download")
@need("committee")
def draft_version_download(vid):
    """a saved version as a timetable database, like the draft's own download"""
    from ttgen.export import safe_name
    try: f = versions.folder(vid); name = versions._read(vid)["name"]
    except (ValueError, TypeError): return {"error": "There is no such version."}, 404
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try: path = os.path.join(work, "version.sqlite"); draft.database(path, folder=f)
        except draft.NamesTwice as e: return {"error": str(e)}, 409
        except draft.NotPlaced as e: return {"error": str(e), "unplaced": e.count}, 409
        except LookupError: return {"error": NO_SETUP}, 409
        except Exception as e:
            app.logger.exception("downloading a version"); return {"error": f"Could not make the file: {e}"}, 400
        with open(path, "rb") as fh: data = io.BytesIO(fh.read())
        return send_file(data, as_attachment=True, download_name=safe_name(name) + " - version.sqlite", mimetype="application/vnd.sqlite3")
    finally: shutil.rmtree(work, ignore_errors=True)

# ------------------------------------------------------------------------------------------------ Re-fit: the job
REFIT_DEAD_S = 600       # a running job older than this counts as dead: a new request starts over, and the old thread's answer is dropped
REFIT_FAILED = "The re-fit could not be worked out. Run Re-fit again."
REFIT_STALE = "The draft changed since this list was made. Run Re-fit again."
REFIT_GONE = "That re-fit list is gone. Run Re-fit again."
REFIT_UNCHECKED = "The re-fit was made, but the timetable could not be checked. Open step 8 again."
REFIT_LOCK = threading.Lock()   # guards REFIT only: never held while draft's or store's functions run, and they are never called from under it
REFIT = dict(state="idle")      # the one job: id, state (idle, running, done, failed), done, total, plan (with its raw fixes: the server's own), error, started, thread (kept for the tests)

def _refit_reset():
    """the job is idle (the caller holds REFIT_LOCK)"""
    REFIT.clear(); REFIT.update(state="idle")

def _refit_clear():
    with REFIT_LOCK: _refit_reset()

def _refit_live(job):
    """whether a job (a copy of REFIT, or REFIT under its lock) is running and not yet counted as dead"""
    return job.get("state") == "running" and time.monotonic() - job["started"] < REFIT_DEAD_S

def _refit_set(jid, **kw):
    """change the job, only while it is still the one with this id and running (a thread whose job was replaced writes nothing)"""
    with REFIT_LOCK:
        if REFIT.get("id") != jid or REFIT.get("state") != "running": return False
        REFIT.update(kw); return True

def _fault(what, e):
    """log what was being done and the error's type and last frame (file:line) only: the text of an error may hold a name from the timetable, and so may its traceback's arguments"""
    frames = list(traceback.walk_tb(e.__traceback__)); where = f"{os.path.basename(frames[-1][0].f_code.co_filename)}:{frames[-1][1]}" if frames else "?"
    app.logger.error("Re-fit: %s failed (%s at %s)", what, type(e).__name__, where)

def _refit_run(jid, given):
    """the thread of a job: the plan of the one model it was given, which it reads only (no lock of draft's is held while it searches)"""
    try:
        p = refit_plan.plan(*given, progress=lambda done, total: _refit_set(jid, done=done, total=total))
        _refit_set(jid, state="done", plan=dict(p, id=jid))
    except BaseException as e:
        _fault("the job", e); _refit_set(jid, state="failed", error=REFIT_FAILED)
    finally: _refit_set(jid, state="failed", error=REFIT_FAILED)   # a no-op unless the thread is leaving with the job still running

def _refit_text(t):
    """the history line of a re-fit that was made, from the plan's totals"""
    n = lambda k, one, many: f"{k} {one if k == 1 else many}"
    return f"Re-fit: {n(t['changes'], 'change', 'changes')} ({n(t['moved'], 'lesson moved', 'lessons moved')}, {t['another_day']} to another day, {n(len(t['typed']), 'typed rule', 'typed rules')} to check again)"

def _refit_name():
    """the name of the version kept before a re-fit: "Before re-fit, 22 Nov 1.12 pm" """
    day, _, at = versions.when(store.now()).partition(", ")
    return f"Before re-fit, {' '.join(day.split()[:2])} {at}"

@app.post("/api/draft/refit")
@need("committee")
def draft_refit_start():
    """start working out a re-fit of the draft in a thread (one at a time); the page polls GET"""
    with REFIT_LOCK: busy = _refit_live(REFIT)
    if busy: return {"error": "A re-fit is already running."}, 409
    try:
        m, rec, fx = draft._now(); decisions = draft.decisions_now(); ws = draft.listed(m, fx, decisions)["warnings"]   # one model, for the check and the thread
    except draft.NoDraft as e: return {"error": str(e)}, 404
    except Exception as e:
        if type(e) is LookupError: return {"error": NO_SETUP}, 409
        _fault("starting it", e); return {"error": "The re-fit could not be started. Run Re-fit again."}, 400
    if not refit.needed(ws): return {"error": "Nothing to re-fit: the timetable fits the setup."}, 400
    jid = secrets.token_hex(6); t = threading.Thread(target=_refit_run, args=(jid, (m, rec, fx, decisions, ws)), daemon=True); error = None
    with REFIT_LOCK:
        if _refit_live(REFIT): return {"error": "A re-fit is already running."}, 409
        REFIT.clear(); REFIT.update(id=jid, state="running", done=0, total=None, plan=None, error=None, started=time.monotonic(), thread=t)
        try: t.start()
        except Exception as e: _refit_reset(); error = e   # a thread that cannot be started leaves the job idle
    if error: _fault("starting its thread", error); return {"error": "The re-fit could not be started. Run Re-fit again."}, 400
    return {"id": jid, "started": True}

def _refit_stale(plan):
    """whether the draft is not the one the plan was made for (true when that cannot be told)"""
    try: return not draft.exists() or plan["stamp"] != draft.stamp()
    except Exception: return True

def _refit_shown(p):
    """a plan as the page gets it: the same without the raw fixes (the list's and each step's)"""
    groups = [dict(g, steps=[{f: x for f, x in s.items() if f != "fix"} for s in g["steps"]]) for g in p["groups"]]
    return {k: v for k, v in dict(p, groups=groups).items() if k != "fixes"}

@app.get("/api/draft/refit")
@need("committee")
def draft_refit_get():
    """the job as the page polls it: no raw fixes, only what the page shows (groups with the text of each step, also, needs, totals, late, seconds). A running job past its time is told as failed, so the page stops polling"""
    with REFIT_LOCK: job = dict(REFIT)
    if job["state"] == "idle": return {"state": "idle"}
    if job["state"] == "running" and not _refit_live(job): job.update(state="failed", error=REFIT_FAILED)
    out = {k: job.get(k) for k in ("state", "id", "done", "total", "error")}
    if job["state"] == "done": out.update(plan=_refit_shown(job["plan"]), stale=_refit_stale(job["plan"]))
    return jsonify(out)

def _refit_plan_of(jid):
    """the plan of the done job with this id, or None"""
    with REFIT_LOCK: return REFIT["plan"] if REFIT.get("state") == "done" and isinstance(jid, str) and jid == REFIT.get("id") else None

@app.get("/api/draft/refit/preview")
@need("committee")
def draft_refit_preview():
    """what the stored list would do (draft.preview of it, written nowhere): 404 when the id is not the done job's, the stale sentence when the draft has moved on or cannot be read"""
    p = _refit_plan_of(request.args.get("id"))
    if p is None: return {"error": REFIT_GONE}, 404
    if _refit_stale(p): return {"error": REFIT_STALE}, 400
    try: return jsonify(draft.preview(list(p["fixes"]), many=True))
    except ValueError as e: return {"error": str(e)}, 400
    except Exception as e:
        if isinstance(e, draft.NoDraft) or type(e) is LookupError: return {"error": REFIT_STALE}, 400
        _fault("the preview", e); return {"error": "The preview could not be made. Run Re-fit again."}, 400

@app.post("/api/draft/refit/apply")
@need("committee")
def draft_refit_apply():
    """make the stored list (never one the page sent): the job is taken out first, so a second click finds it gone, and put back when the apply is refused (before or in
    the writes). Once draft.refit_apply has returned the re-fit is made: it is recorded in the history, the job stays gone, and a check of the timetable that fails is told as such"""
    body = request.get_json(force=True, silent=True); jid = body.get("id") if isinstance(body, dict) else None
    with REFIT_LOCK:
        if not (REFIT.get("state") == "done" and isinstance(jid, str) and jid == REFIT.get("id")): return {"error": REFIT_GONE}, 404
        if not REFIT["plan"]["fixes"]: return {"error": "There is nothing to apply."}, 400
        job = dict(REFIT); _refit_reset()
    def refused(text, status):
        with REFIT_LOCK:
            if REFIT.get("state") == "idle": REFIT.clear(); REFIT.update(job)   # unless a new job has started since
        return {"error": text}, status
    p = job["plan"]
    if _refit_stale(p): return refused(REFIT_STALE, 400)   # also when there is no draft or no setup
    try: out = draft.refit_apply(list(p["fixes"]), p["stamp"], _refit_name(), by()["as"])
    except ValueError as e: return refused(REFIT_STALE if str(e) == draft.MOVED else str(e), 400)
    except Exception as e:
        if isinstance(e, draft.NoDraft) or type(e) is LookupError: return refused(REFIT_STALE, 400)
        _fault("making it", e); return refused("The re-fit could not be made. Run Re-fit again.", 400)
    _draft_entry("refit", _refit_text(p["totals"])); made = dict(kept=out["kept"], changes=len(p["fixes"]))
    try: return jsonify(info=draft.info() or {"draft": None}, **made)
    except Exception as e:
        _fault("checking the timetable after it", e); return dict(made, error=REFIT_UNCHECKED), (409 if type(e) is LookupError else 400)

# ------------------------------------------------------------------------------------------------ the Compare page
@app.get("/compare")
@need("committee")
def compare_page():
    return app.send_static_file("compare.html")

def _compare_sources():
    """the pickers of the Compare page: the draft (when there is one), every version newest first, the published timetable (when there is one)"""
    out = [dict(src="draft", label=compare.label("draft"))] if draft.exists() else []
    out += [dict(src="v:" + v["id"], label=versions.label(v)) for v in versions.listing(counts=False)]
    if store.published(): out.append(dict(src="published", label=compare.label("published")))
    return out

def _compare_error(e):
    """404 for a version that is not there, 400 for any other sentence, 409 without a setup; a compare that goes wrong is a sentence too (400), as _checked does, never a server error"""
    if type(e) is LookupError: return {"error": NO_SETUP}, 409   # no setup saved (a KeyError or IndexError is a fault in the compare)
    if isinstance(e, ValueError): return {"error": str(e)}, 404 if str(e) == compare.NO_VERSION else 400
    app.logger.exception("comparing two timetables"); return {"error": f"Could not compare the timetables: {e}"}, 400

def _compare_pair():
    """(a, b) from the query: b is the draft unless given; a is the first picker entry that is not b"""
    b = request.args.get("b") or "draft"; a = request.args.get("a")
    if not a:
        a = next((s["src"] for s in _compare_sources() if s["src"] != b), None)
        if not a: raise ValueError("There is nothing to compare with yet.")
    return a, b

def _involves(row, view, name):
    if row is None: return False
    return name in row["classes"] if view == "class" else name in row["teachers"] if view == "teacher" else row["room"] == name

@app.get("/api/compare")
@need("committee")
def api_compare():
    """two timetables side by side: ?a=&b=&view=class|teacher|room&name=. The totals, the pickers, the week of the chosen class, teacher or room on
    each side with the cells that take part in a difference (`marks`, [day, period]) and a sentence for each difference that involves it (`lines`)"""
    rec = store.setup_record()
    try:
        a, b = _compare_pair(); la, lb = compare.label(a), compare.label(b); d, ma, mb = compare.both(a, b, rec)
    except Exception as e: return _compare_error(e)
    view = request.args.get("view") or "class"; name = request.args.get("name")
    if view not in ("class", "teacher", "room"): return {"error": compare.NO_NAME}, 400
    names = d["names"][{"class": "classes", "teacher": "teachers", "room": "rooms"}[view]]
    if not name:
        name = next((n for n in names if any(_involves(i["a"], view, n) or _involves(i["b"], view, n) for i in d["items"])), names[0] if names else None)
    if name not in names: return {"error": compare.NO_NAME}, 400
    try:
        weeks = {}
        for k, m in (("a", ma), ("b", mb)):
            try: weeks[k] = compare.week(m, view, name)
            except ValueError as e:
                if str(e) != compare.NO_NAME: raise
                weeks[k] = None   # the name is on the other timetable only
    except Exception as e: return _compare_error(e)
    have = weeks["a"] or weeks["b"]
    if have is None: return {"error": compare.NO_NAME}, 400
    for k in ("a", "b"):
        if weeks[k] is None: weeks[k] = dict(have, cells=[])
    mine = [i for i in d["items"] if _involves(i["a"], view, name) or _involves(i["b"], view, name)]
    marks = {k: [] for k in "ab"}
    for i in mine:
        for k in "ab":
            r = i[k]
            if _involves(r, view, name) and [r["d"], r["p"]] not in marks[k]: marks[k].append([r["d"], r["p"]])
    return jsonify(a=dict(src=a, label=la), b=dict(src=b, label=lb), sources=_compare_sources(), totals=d["totals"], names=d["names"], view=view, name=name,
                   weeks=weeks, marks=marks, lines=list(dict.fromkeys(compare.line(i, d["days"]) for i in mine)))

@app.get("/api/compare.xlsx")
@need("committee")
def api_compare_xlsx():
    from ttgen.export import safe_name
    try:
        a, b = _compare_pair(); la, lb = compare.name(a), compare.name(b); data = compare.xlsx(a, b, store.setup_record())
    except Exception as e: return _compare_error(e)
    return send_file(io.BytesIO(data), as_attachment=True, download_name=safe_name(f"Differences {la} and {lb}") + ".xlsx", mimetype=XLSX)

# ------------------------------------------------------------------------------------------------ Timetable options
def _option_error(e):
    """a refusal of the options store as a sentence: 404 for an option that is not there, 400 for any other sentence, and a fault is logged and said, never a server error"""
    if isinstance(e, options.Missing): return {"error": str(e)}, 404
    if isinstance(e, ValueError): return {"error": str(e)}, 400
    app.logger.exception("timetable options"); return {"error": "Could not do that. Try again."}, 400   # the detail (it may hold a server path) only in the log

def _option_line(what, text): _draft_entry(what, text, "Timetable options", link="/options")

@app.get("/api/options")
@need("options")
def api_options():
    """the timetable options newest first, each with its label and whether it was made against another setup than the live one; who may manage; the published timetable; whether there is a draft"""
    rec = store.setup_record(); live = f"v{rec['v']}" if rec.get("spec") else None
    try: got = [dict(e, label=options.label(e), other_setup=e["config_id"] != live) for e in options.listing()]
    except Exception as e: return _option_error(e)
    pub = store.published()
    return jsonify(options=got, published=dict(published_at=pub["meta"].get("published_at")) if pub else None, can_manage=has("options.manage"), draft=draft.exists(), max=options.MAX)

@app.post("/api/options")
@need("options.manage")
def api_options_add():
    """a timetable (a Lessons workbook with its setup workbook, or a database) kept as an option; name, when missing, is the file's name without its extension"""
    a, b = request.files.get("setup"), request.files.get("timetable")
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try:
            if not b: raise ValueError("Send the timetable: a workbook with a Lessons sheet, or a timetable database (.sqlite).")
            fn = os.path.basename(str(b.filename or "").replace("\\", "/"))
            tp = os.path.join(work, "timetable" + (".sqlite" if fn.lower().endswith((".sqlite", ".sqlite3", ".db")) else ".xlsx")); b.save(tp)
            sp = None
            if a: sp = os.path.join(work, "setup.xlsx"); a.save(sp)
            name = (request.form.get("name") or "").strip() or os.path.splitext(fn)[0][:60]
            e = options.add_files(sp, tp, name, (fn or "an uploaded file")[:120], by()["as"])
        except Exception as x: return _option_error(x)
        _option_line("option", f"Added timetable option “{e['name']}” ({e['source']})")
        return jsonify(e)
    finally: shutil.rmtree(work, ignore_errors=True)

@app.post("/api/options/draft")
@need("options.manage")
def api_options_draft():
    """the draft on step 8 kept as an option"""
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    if not store.load_setup()[0]: return {"error": NO_SETUP}, 409
    try: e = options.add_draft(body.get("name"), by()["as"])
    except Exception as x: return _option_error(x)
    _option_line("option", f"Added timetable option “{e['name']}” ({e['source']})")
    return jsonify(e)

@app.post("/api/options/<oid>/rename")
@need("options.manage")
def api_options_rename(oid):
    body = request.get_json(force=True, silent=True); body = body if isinstance(body, dict) else {}
    try: old, e = options.rename(oid, body.get("name"))
    except Exception as x: return _option_error(x)
    _option_line("option", f"Renamed timetable option “{old}” to “{e['name']}”")
    return jsonify(e)

@app.delete("/api/options/<oid>")
@need("options.manage")
def api_options_delete(oid):
    try: e = options.delete(oid)
    except Exception as x: return _option_error(x)
    _option_line("option", f"Deleted timetable option “{e['name']}”")
    return jsonify(deleted=e)

@app.get("/api/options/<oid>/download")
@need("options.manage")
def api_options_download(oid):
    """an option's database (file=timetable) or its setup workbook (file=setup, only when one was kept)"""
    from ttgen.export import safe_name
    which = request.args.get("file") or "timetable"
    try:
        e = options.get(oid); sp, db = options.files(oid)
        if which not in ("timetable", "setup"): return {"error": "Say which file: timetable or setup."}, 400
        path = db if which == "timetable" else sp
        if not path or not os.path.isfile(path): return {"error": options.UNREADABLE if which == "timetable" else "This timetable option has no setup workbook."}, 404
        with open(path, "rb") as f: data = io.BytesIO(f.read())
    except Exception as x: return _option_error(x)
    if which == "timetable": return send_file(data, as_attachment=True, download_name=safe_name(e["name"]) + ".sqlite", mimetype="application/vnd.sqlite3")
    return send_file(data, as_attachment=True, download_name=safe_name(e["name"]) + " - setup.xlsx", mimetype=XLSX)

@app.post("/api/options/<oid>/work")
@need("options.manage")
def api_options_work(oid):
    """"Work on this one": the option becomes the draft on step 8; the draft before is kept as a version. dropped: how many of its lessons did not come across (the page says so)"""
    spec, _ = store.load_setup()
    if not spec: return {"error": NO_SETUP}, 409
    got = {}
    try: e = options.get(oid); _, kept = options.to_draft(oid, spec, by()["as"], out=got)
    except Exception as x: return _option_error(x)
    _option_line("option", f"Made timetable option “{e['name']}” the draft on step 8" + (f"; the draft before is kept as version “{kept['name']}”" if kept else ""))
    return jsonify(kept=kept["name"] if kept else None, dropped=got.get("dropped", 0))

@app.get("/options")
@need("options")
def options_list_page():
    """the Timetable options list: the page reads /api/options"""
    return app.send_static_file("options.html")

def _option_page(title, text):
    return page(title, f"<main class='login'><h1>{esc(title)}</h1><p class='muted'>{esc(text)}</p><p><a href='/options'>Back to the options</a></p></main>")

@app.get("/options/<oid>")
@need("options")
def option_page(oid):
    """one timetable option in the published look, under its own banner: the whole page for the timetable committee, and for a reader with only the tick every class,
    teacher and room but no students and no planning data"""
    try: return _no_store(Response(options.page(oid, has("options.manage"), tabs=[t for t in TABS["teacher"] if t != "students"], names=names_block), mimetype="text/html"))   # may carry the names
    except options.Missing as e: return _option_page("No such option", str(e)), 404
    except ValueError as e:
        if str(e) != options.UNREADABLE: raise   # a fault elsewhere is a fault, not an unreadable file
        return _option_page("Not readable", options.UNREADABLE), 409

@app.get("/options/compare")
@need("options")
def options_compare_page():
    """two timetables side by side for one class, teacher or room: the page reads /api/options/week"""
    return app.send_static_file("options-compare.html")

NOTHING_TO_COMPARE = "There is nothing to compare with yet."

def _readable(srcs, want, skip=()):
    """(src, model) of want when it is one of the sources and can be read now, else of the first source (not in skip) that can; (None, None) when none can"""
    for s in ([want] if want in [x["src"] for x in srcs] else []) + [x["src"] for x in srcs if x["src"] not in skip]:
        try: return s, options.model_of(s)
        except options.Missing: continue   # deleted since the list was made
        except ValueError as e:
            if str(e) != options.UNREADABLE: raise   # a fault elsewhere is a fault, not an unreadable file
            continue                                  # damaged since the list was made: it answers as a deleted one does
    return None, None

@app.get("/api/options/week")
@need("options")
def api_options_week():
    """one class's, teacher's or room's week in two timetables, for the compare page. The published side is the main timetable as published (the right to look at options opens it, whatever
    the person's role). A week holds what that timetable shows (lessons, breaks, teacher-only periods) and never a student, an allowance, a class size or any planning line."""
    try:
        srcs = options.sources()
        if len(srcs) < 2: return {"error": NOTHING_TO_COMPARE}, 400
        q = request.args; view = q.get("view") if q.get("view") in ("class", "teacher", "room") else "class"; gone = False; side = {}; models = {}
        for k in "ab":
            want = q.get(k) or ""
            src, m = _readable(srcs, want, skip=[side["a"]] if k == "b" and want != side.get("a") else ())
            if src is None: return {"error": NOTHING_TO_COMPARE}, 400
            gone = gone or bool(want and want != src); side[k] = src; models[k] = m
        label = {x["src"]: x["label"] for x in srcs}; nm = {k: options.names_in(models[k])[view] for k in "ab"}
        names = nm["a"] + [n for n in nm["b"] if n not in nm["a"]]; name = q.get("name") if q.get("name") in names else (names[0] if names else "")
        out = {k: dict(src=side[k], label=label[side[k]], week=options.week_in(models[k], view, name) if name in nm[k] else None) for k in "ab"}
    except Exception as e: return _option_error(e)
    return jsonify(sources=srcs, a=out["a"], b=out["b"], view=view, name=name, names=names, gone=gone)

_PUBLISHING = threading.Lock()   # one publish at a time from working out the renamed teachers to applying them (see draft_publish)

@app.post("/api/draft/publish")
@need("committee")
def draft_publish():
    """publish the draft. Each renamed teacher with an account or a Telegram link (_rename_pairs) needs a choice in the body
    ({"renames": [{"old", "new", "choice": "same" | "different"}, ...]}, a choice for the pair as shown): without it, or
    without an admin for an account, nothing is published (409). After the publish the accounts and links follow
    (_apply_renames) and saved views take every new name (_rename_in_views, account or none), then the exams-to-relief sync,
    as before. _PUBLISHING is held from working out the pairs until their lines are kept, so two publishes at once never
    apply one pair twice; the sync runs after it is let go (it takes the exams' own lock, and nothing here holds both). The answer carries `renamed` only when there are lines"""
    body = request.get_json(force=True, silent=True)
    choices = renames.read_choices(body.get("renames") if isinstance(body, dict) else None)
    with _PUBLISHING:
        pairs = _rename_pairs()
        why = renames.refusal(pairs, choices, has("admin"))
        if why: return {"error": why, "renames": _renames_shown(pairs)}, 409
        was = _pub_names(store.published())   # read before the publish replaces them
        try:
            shown = _stamp_of(body); got = draft.publish(by=by()["as"], **({} if shown is None else {"stamp": shown}))   # shown: the draft the person looked through
            _draft_entry("publish", "Published the timetable", "School calendar · Publish", link="/relief/settings#publish")
        except FileNotFoundError: return {"error": "There is no draft to publish."}, 404
        except draft.Changed as e: return {"error": str(e)}, 409
        except draft.Critical as e: return {"error": str(e), "critical": e.count}, 409
        except draft.NamesTwice as e: return {"error": str(e)}, 409
        except draft.NotPlaced as e: return {"error": str(e), "unplaced": e.count}, 409
        except draft.TempDraft as e: return {"error": str(e)}, 409   # a draft started for some dates is never the main timetable
        except ValueError as e: return {"error": f"Could not read the files: {e}"}, 400
        except Exception as e:
            if type(e) is LookupError: return {"error": NO_SETUP}, 409   # no setup saved (a KeyError or IndexError is a fault, said below)
            app.logger.exception("publishing the draft"); return {"error": f"Could not publish the timetable: {e}"}, 500
        pub = store.published()
        lines = _apply_renames(pairs, choices, pub) if pairs and pub else []
        if pub: _rename_in_heads(was, pub, choices)
        if pub: _rename_in_views(was, pub, choices)   # after the accounts: a joined one has its views by now
        try: store.published_note("renamed", lines)   # an empty list too, so an older list never lingers
        except Exception as e: print(f"WARNING: what followed the renamed teachers could not be kept ({type(e).__name__})", file=sys.stderr, flush=True)
    if lines and isinstance(got, dict): got = dict(got, renamed=lines)   # no lines: the publish's own answer, as before renames
    if pub: _after_publish(pairs, choices)
    return jsonify(got)

def _same_pairs(pairs, choices, on):
    """the (old, new) renames a special timetable follows: the choice is "same" (the same person; "different" means another person
    took over, so the old name stays as written, as relief forgets it) and, as _apply_renames, the new name is on the timetable
    just published and the old one is not"""
    return [(p["old"], p["new"]) for p in pairs or [] if choices.get((p["old"], p["new"])) == "same" and p["new"] in on and p["old"] not in on]

def _after_publish(pairs, choices):
    """what follows a main publish, once _PUBLISHING is let go. The special timetables' lock is taken alone: a renamed teacher
    follows into every record (specials.files.rename_teachers), then each approved copy is checked again against the new
    timetable (its `checked`: the new stamp and what no longer fits). Then a fresh read of the published timetables (one read
    before the saves would lay the old names) and, holding the specials' lock and then the exams' (the order the special routes
    take them in; the reverse would deadlock), the exams-and-specials-to-relief sync, so a lesson that moved into (or out of) a
    duty, an event window or a special lesson goes to (or leaves) relief at once. The publish has happened: a fault here (a record
    that cannot be renamed or checked, each tried on its own; the fresh read; the sync) is a WARNING line, never a failed publish"""
    warn = lambda what, e: print(f"WARNING: {what} after a publish ({type(e).__name__})", file=sys.stderr, flush=True)
    with special_files.editing():
        try:
            pub = store.published()
            if not pub: return
            on = {x["name"] for x in relief_people.people(pub, [])}      # as _apply_renames: a pair counts only when the new name is on the timetable just published and the old one is not
            special_files.rename_teachers(_same_pairs(pairs, choices, on))   # one record at a time: one that fails is logged there
            special_templates.rename_teachers(_same_pairs(pairs, choices, on))
            cal, stamp = _exam_cal(pub), (pub.get("meta") or {}).get("published_at")
            saved = special_files.all_saved()
        except Exception as e:    # nothing to check again, but relief is still brought in step below (R37)
            warn("the special timetables could not be read", e)
            saved = []
        for sp in saved:
            if not sp.get("approved"): continue
            try: special_files.save(dict(sp, checked=dict(published_at=stamp, lines=special_review.checked_again(sp, pub, cal))), "app")
            except Exception as e: warn("a special timetable could not be checked again", e)
        try:
            fresh = store.published()
            if fresh:
                with exams_schedules.editing(): _relief_sync(fresh)
        except Exception as e: warn("relief could not be brought in step", e)

@app.post("/api/draft/printouts")
@need("committee")
def draft_printouts():
    """the printouts (as /api/export makes them) of the draft with its fixes applied: a zip, with the same X-Checks header"""
    work = tempfile.mkdtemp(prefix="tt-")
    try:
        try: m, base = draft.printouts(os.path.join(work, "out"), request.form.get("single", "1") == "1")
        except draft.NoDraft as e: return {"error": str(e)}, 404
        except draft.NamesTwice as e: return {"error": str(e)}, 409
        except draft.NotPlaced as e: return {"error": str(e), "unplaced": e.count}, 409
        except ValueError as e: return {"error": f"Could not read the files: {e}"}, 400
        except Exception as e:
            if type(e) is LookupError: return {"error": NO_SETUP}, 409
            app.logger.exception("making the printouts of the draft"); return {"error": f"Could not make the printouts: {e}"}, 400
        return _zip_response(m, os.path.join(work, "out", base), base)
    finally: shutil.rmtree(work, ignore_errors=True)

@app.get("/download/template/<kind>")
@need("committee")
def dl_sample(kind):
    kind_ok(kind)
    return send_file(xlsx_bytes(sample(kind)), as_attachment=True, download_name=f"Sample_{kind.title()}_Timetable_Setup.xlsx", mimetype=XLSX)

@app.get("/download/blank/<kind>")
@need("committee")
def dl_blank(kind):
    kind_ok(kind)
    return send_file(xlsx_bytes(blank(kind)), as_attachment=True, download_name=f"Blank_{kind.title()}_Timetable_Setup.xlsx", mimetype=XLSX)

@app.get("/download/SKILL.md")
@need("committee")
def dl_skill_md():
    return send_file(os.path.join(SKILL_DIR, "SKILL.md"), as_attachment=True, download_name="SKILL.md", mimetype="text/markdown")

@app.get("/download/skill.zip")
@need("committee")
def dl_skill_zip():
    if "zip" not in _cache:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in os.walk(SKILL_DIR):
                for fn in files:
                    if fn.endswith(".pyc"): continue
                    full = os.path.join(root, fn); z.write(full, os.path.join("school-timetable-generator", os.path.relpath(full, SKILL_DIR)))
            for kind in ("secondary", "primary"):
                z.writestr(f"school-timetable-generator/templates/Sample_{kind.title()}_Timetable_Setup.xlsx", xlsx_bytes(sample(kind)).getvalue())
        _cache["zip"] = buf.getvalue()
    return send_file(io.BytesIO(_cache["zip"]), as_attachment=True, download_name="school-timetable-generator.zip", mimetype="application/zip")

# ------------------------------------------------------------------------------------------------ committee: what is published
def pub_info(renamed=True):
    """what is published, for the committee page; renamed (what followed each renamed teacher at the last publish) and version (which
    kept version it is: versions.published) only when asked for: the committee's, not a head's"""
    pub = store.published()
    if not pub: return None
    m = pub["meta"]; spec = store.load_setup()[0] or {}
    out = dict(at=m["published_at"], ok=m["ok"], after=len(m.get("after_school", [])), students=m.get("students", 0), classes=m.get("classes", 0),
                files=m.get("files", {}), problems=m.get("problems", []), personal=access.personal_codes_on(), source=m.get("source"), rule_report=m.get("rule_report", []),
                choices_used=m.get("choices_used", []), choice_problems=m.get("choice_problems", []), config_id=m.get("config_id", ""),
                compared_v=m.get("compared_v", ""), open=m.get("open", 0), left=m.get("left", []), fixes=m.get("fixes", []),
                files_behind=bool(m.get("files_behind")), renamed=m.get("renamed", []),
                typed=len(typed_rules(spec)), choices=len(spec.get("choices") or []) - len({i for i, _ in choices.problems(spec)}))   # counted as draft.info counts them
    if renamed: out["version"] = versions.published(m["published_at"])
    else: out.pop("renamed")
    return out

def _group_label(p):
    """the committee page's label for a person: their role's label, then " · " and their committees' labels joined by
    ", " when they have any (Admin last), e.g. "HOD · Timetable committee, Relief team"
    """
    ex, today = p.get("extras") or {}, rights_table.school_today().isoformat()
    on = [label for k, label in people.COMMITTEES if (bool(ex.get(k)) and str(ex[k]) >= today if k in people.DATED else ex.get(k) is True)]
    if ex.get("admin") is True: on.append(EXTRA_LABELS["admin"])
    return " · ".join(x for x in (people.LABELS.get(p.get("group")), ", ".join(on)) if x) or None

@app.get("/api/status")
@need("setup")
def status():
    """what the committee page shows. who: the person signed in (None for a shared code), group: their role's and committees' label; depts: a head's departments
    when signed in by name (None otherwise); shared: the shared code's role; admin_exists: an admin who can sign in has been named (else the first admin is offered)"""
    have, probs = access.configured()
    _, at = store.load_setup()
    p = who()
    mine = dict(who=p["name"] if p else None, group=_group_label(p) if p else None, via=via(), depts=head_depts(), rights=sorted(rights()), shared=shared(),
                admin_exists=bool(people.usable_admins(people.load())))
    if not has("committee"): return jsonify(role="head", volume=store.on_volume(), setup_saved_at=at, published=pub_info(renamed=False), **mine)
    return jsonify(role="committee", codes=have, code_problems=probs, volume=store.on_volume(), setup_saved_at=at, published=pub_info(), draft=draft.summary(), versions=versions.count(), typed=typed.enabled(), **mine)

NO_PERSONAL = "Personal student codes are off until SECRET_KEY is set in Railway variables: without it, anyone who knows a Student ID could work out that student's code."

@app.get("/api/codes.csv")
@need("committee")
def codes_csv():
    pub = store.published()
    if not pub: abort(404)
    if not access.personal_codes_on(): return NO_PERSONAL, 409
    r = Response(store.codes_csv(student_names.join(pub["model"])), mimetype="text/csv", headers={"Content-Disposition": 'attachment; filename="personal timetable codes.csv"'})   # names put on as it is made; never saved
    return _no_store_if_named(r, (s["id"] for s in pub["model"]["students"]))

@app.get("/api/code-slips.pdf")
@need("committee")
def code_slips():
    from ttgen.export import code_slips_pdf
    pub = store.published()
    if not pub: abort(404)
    if not access.personal_codes_on(): return NO_PERSONAL, 409
    buf = io.BytesIO()
    code_slips_pdf(student_names.join(pub["model"]), {s["id"]: access.personal_code(s["id"]) for s in pub["model"]["students"]}, request.host_url.rstrip("/") + "/student", buf)   # names put on as it is made; never saved
    buf.seek(0)
    return _no_store_if_named(send_file(buf, as_attachment=True, download_name="timetable code slips.pdf", mimetype="application/pdf"), (s["id"] for s in pub["model"]["students"]))

# ------------------------------------------------------------------------------------------------ staff: a student's forgotten code
CODES_HINT = "Pick the class, then press Show code beside the student. Each look-up is recorded."
CODES_NOT_PUBLISHED = "The timetable is not published yet, so there are no student codes."
CODES_EMPTY_CLASS = "This class has no students on the published timetable."
CODES_NO_STUDENT = "That student is not on the published timetable."

def _codes_page(cls=None, shown=None, msg=""):
    """the Student codes page: the classes; a picked class with its students; shown: the one student whose code is open"""
    bar = ("codes", "")
    if not access.personal_codes_on(): return _form_page("Student codes", "", NO_PERSONAL, tail="", bar=bar)
    pub = store.published()
    if not pub: return _form_page("Student codes", "", CODES_NOT_PUBLISHED, tail="", bar=bar)
    students = pub["model"].get("students") or []
    classes = sorted({str(x.get("cls", "")) for x in students})
    box = ""
    if shown:
        box = f"""<div class="notes"><p><strong>{esc(student_names.name(str(shown["id"])))}</strong> ({esc(shown["cls"])})</p>
<p>Code: <strong>{esc(access.personal_code(shown["id"]))}</strong></p></div>"""
    links = " ".join(f'<a href="/student-codes?cls={urllib.parse.quote(c, safe="")}">{esc(c)}</a>' for c in classes)
    rows = ""
    if cls is not None:
        names = student_names.get()    # read once for the whole list
        mine = [x for x in students if str(x.get("cls", "")) == cls]
        mine.sort(key=(lambda x: (str(names.get(str(x.get("id", ""))) or x.get("id", "")).casefold(), str(x.get("id", "")))) if names else (lambda x: str(x.get("id", ""))))   # by name, ties by ID; by ID when no names are read
        if not mine: msg = msg or CODES_EMPTY_CLASS
        rows = "".join(f"""<form class="srow" method="post" action="/student-codes"><span>{esc(names.get(str(x.get("id", ""))) or x.get("id", ""))}</span><input type="hidden" name="id" value="{esc(x.get("id", ""))}">
<button type="submit">Show code</button></form>""" for x in mine)
    return _form_page("Student codes", f"{box}<p class='classes'>{links}</p><div class='students'>{rows}</div>", msg, CODES_HINT, tail="", bar=bar)

@app.get("/student-codes")
@need("codes.look")
def student_codes_page():
    r = Response(_codes_page(request.args.get("cls")), mimetype="text/html"); r.headers["Cache-Control"] = "no-store"
    return r

@app.post("/student-codes")
@need("codes.look")
def student_codes_show():
    pub = store.published()
    sid = request.form.get("id", "")
    st = next((x for x in (pub["model"].get("students") or []) if str(x.get("id")) == sid), None) if pub and access.personal_codes_on() else None
    if not st:
        r = Response(_codes_page(msg=CODES_NO_STUDENT) if pub and access.personal_codes_on() else _codes_page(), status=404 if pub and access.personal_codes_on() else 200, mimetype="text/html")
    else:
        try: history.add({"kind": "look", "where": "Student codes", "text": f"Looked up the code of {st['id']} ({st['cls']})", "people": [], **by()})
        except Exception as e: print(f"WARNING: a code look-up could not be recorded in the history ({type(e).__name__})", file=sys.stderr, flush=True)
        r = Response(_codes_page(str(st["cls"]), st), mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r

# ------------------------------------------------------------------------------------------------ heads: a new temporary password
RESET_HINT = "Give the new temporary password to the person yourself. They choose their own when they sign in."
RESET_NONE = "No one in your departments can be reset here. Ask an admin."
RESET_REFUSED = "You cannot reset this person's password. Ask an admin."

def _resettable(pub, d, me):
    """the staff a head may give a new temporary password, in listing order: not themselves, not switched off, not a head
    or a school leader, in one of the head's own departments, and signed in by password they have no right the head lacks
    (so never a committee, relief team or admin member, nor anyone with a current Exam committee or Events committee tick)"""
    rec = people.record(d, me)
    mine = set(rec["depts"])
    head = dict(group=rec["group"], extras=rec["extras"], off=rec["off"])
    have = rights_table.rights(head, "password")
    return [p for p in people.staff(pub, d) if p["name"] != me and not p["off"] and p["group"] not in ("leader", "hod", "sh")
            and set(p["depts"]) & mine and rights_table.rights(p, "password") <= have]

def _reset_page(me, shown=None, msg="", status=200):
    if shown:
        box = f"""<div class="notes"><p><strong>New temporary password for {esc(shown["name"])}</strong></p>
<p>Username: <strong>{esc(shown["username"])}</strong></p><p>Temporary password: <strong>{esc(shown["once"])}</strong></p></div>"""
    else: box = ""
    items = _resettable(store.published(), people.load(), me)
    rows = "".join(f"""<form class="srow" method="post" action="/staff-reset"><span>{esc(p["name"])} <span class="muted small">{esc(", ".join(p["depts"]))}</span></span>
<input type="hidden" name="name" value="{esc(p["name"])}"><button type="submit">Reset</button></form>""" for p in items)
    if not items: msg = msg or RESET_NONE
    r = Response(_form_page("Reset a password", box + rows, msg, RESET_HINT, tail="", bar=("reset", "")), status=status, mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r

@app.get("/staff-reset")
@need("staff.reset")
def staff_reset_page():
    try: return _reset_page(who()["name"])
    except people.Unreadable: return _reset_page_unreadable()

def _reset_page_unreadable():
    r = Response(_form_page("Reset a password", "", people.UNREADABLE, tail="", bar=("reset", "")), status=503, mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r

@app.post("/staff-reset")
@need("staff.reset")
def staff_reset_do():
    me, by_, pub = who()["name"], by(), store.published()
    name = request.form.get("name", "")
    once = passwords.one_time(); h = passwords.hash_pw(once)
    def change(d):
        if not any(p["name"] == name for p in _resettable(pub, d, me)): raise Refused(RESET_REFUSED)   # rechecked under the lock
        r = people.record(d, name)
        u = r["username"]
        if not u:
            taken = {str(x.get("username") or "").lower() for x in d["people"].values() if isinstance(x, dict)}
            u = account_slips.make_username(name, next(p["depts"] for p in people.staff(pub, d) if p["name"] == name), taken)
        out = [dict(name=name, field="username", was=r["username"], now=u)] if u != r["username"] else []
        r.update(username=u, pw=h, must_change=True, n=r["n"] + 1)
        d["people"][name] = r
        return u, [p["depts"] for p in people.staff(pub, d) if p["name"] == name][0], out
    try: u, depts, out = people.update(change)
    except Refused: return _reset_page(me, msg=RESET_REFUSED, status=403)
    except people.Unreadable: return _reset_page_unreadable()
    lockout.clear(u)
    _account_entry("reset", [name], out, f"{name}: a new one-time password from their head of department" + (f"; username {u}" if out else ""), by_=by_, where="Reset a password", depts=depts)
    return _reset_page(me, dict(name=name, username=u, once=once))

# ------------------------------------------------------------------------------------------------ everyone: the published timetable
TABS = dict(committee=None, teacher=["classes", "teachers", "rooms", "students", "lessons", "free", "exams"], student=["classes", "students", "exams"],
            staff=["classes", "teachers", "exams"])   # staff: a teacher's own timetable (the teachers tab, as My timetable) and the classes

def files_for(r):
    if r == "committee": return [["Excel (all)", "/files/excel"], ["PDFs (zip)", "/files/zip"]]
    if r == "teacher": return [["Class PDFs", "/files/book/classes"], ["Teacher PDFs", "/files/book/teachers"]]
    if r == "staff": return [["Class PDFs", "/files/book/classes"]]
    return []

def _narrow():
    """the narrow published timetable (their own and the classes): only once staff codes are off, never for the committee;
    for a person signed in by name whom rights.sees_all leaves out (a teacher only while "Teachers see the whole timetable" is
    off), and for the shared teacher code (it cannot be anyone's own)"""
    if has("committee") or not _staff_codes_off(): return False
    p = who()
    if p is not None: return not (rights_table.sees_all(p) or p["group"] == "teacher" and _teachers_whole())
    return shared() == "teacher"

def _load():
    """the page shows the teachers' load: the committee, management and the shared heads' code"""
    return has("committee") or shared() == "head" or rights_table.sees_load(who())

_ME = "__the viewer's own name__"   # in the cached staff page, in place of the teacher's name

def _my_teacher():
    """the signed-in person's name when it is a teacher on the published timetable, else None (an executive, a shared code)"""
    p, pub = who(), store.published()
    return p["name"] if p is not None and pub and p["name"] in pub["model"]["teacher_ix"] else None

BAD_ON = "Use a date like 2027-01-04."

def _bad_on():
    """the 400 for an ?on= that is not a date: JSON on the /api/, /pdf/ and /files/ paths, else a page in the house style"""
    if _api(): return app.make_response(({"error": BAD_ON}, 400))
    back = "/me" if request.path == "/me" else "/timetable"
    return app.make_response((page("Timetable", f"<main class='login'><h1>{BAD_ON}</h1><p><a href='{back}'>Back to today's timetable</a></p></main>"), 400))

def _on_asked():
    """the date a main-site request asks for with ?on= (an ISO date), None when it has none (or an empty one): today's timetable.
    Any other value stops the request with the 400 sentence"""
    raw = request.args.get("on")
    if not raw: return None
    try:
        if datetime.date.fromisoformat(raw).isoformat() == raw: return raw
    except ValueError: pass
    abort(_bad_on())

def _default_day():
    """the date whose week a main-site page shows when it has no ?on=: today (the school's date); on a Saturday or Sunday the next Monday, as the
    page's own day list opens on Monday at weekends"""
    d = relief_lessons.today()
    return d + datetime.timedelta(days=7 - d.weekday()) if d.weekday() >= 5 else d

def _shown(pub):
    """(the timetable a main-site request shows, its ?on= or None): the one in use on ?on=, else today (the school's date). A plain dict
    pub is the main timetable. Which people may see what never depends on it: rights read the main timetable"""
    on = _on_asked()
    return store.at(pub, on or _default_day().isoformat()), on

def _main_asked():
    """?main=1: someone asks to see the main timetable without its special timetables. Staff only: the shared student code always
    sees the special ones (a student's own page, /me, never asks)"""
    return request.args.get("main") == "1" and shared() != "student"

def _as_asked(pub):
    """the published timetables this request reads its page's timetable from: all of them, or without the special ones (_main_asked)"""
    return pub.plain() if isinstance(pub, store.Timetables) and _main_asked() else pub

def _lay_button(on, main):
    """the button on the special line: this page, on the same date, without its special lessons (main) or with them again. The
    page's script adds the view in front and the date picked (data-lay)"""
    q = "&".join(x for x in ("on=" + on if on else "", "main=1" if main else "") if x)
    return (f' <a class="lay" data-lay="{"1" if main else ""}" href="{esc(request.path + ("?" + q if q else ""))}">'
            f'{"Show main timetable" if main else "Show special timetable"}</a>')

def _own_on(pub, shown, on):
    """the on a page carries in its links (PDFs, dates, own periods): its week's Monday, when the page shows another timetable than
    today's; None for today's page (no on, as before)"""
    if on is None or shown is store.at(pub, _default_day().isoformat()): return None
    from specials import overlay
    return overlay.week_of(on)[0].isoformat()

def _timetable_lines(pub, shown, on, base="/timetable", cls=None, button=False, hidden=()):
    """the lines above a main-site page: one "Special timetable: …" line for each special timetable laid on the shown week (in date
    order), the week's one-day room changes, then "You are looking at the week of …" with its way back when the page's week is not today's. cls: a student's class, whose page
    lists only the special timetables that hold it. button: the first special line has the way to the main timetable (staff). hidden:
    the names of the week's special timetables that the page leaves out, said in their place. "" when there are none"""
    from specials import overlay
    out = []
    if hidden: out.append('<div class="banner sp hid">' + esc(f"Main timetable only. Special lessons are hidden: {', '.join(hidden)}.") + _lay_button(on, False) + "</div>")
    laid = (shown.get("meta") or {}).get("specials") or {}
    if laid:
        copies = {c["id"]: c for c in getattr(pub, "copies", [])}
        first = {}
        for iso in sorted(laid):
            for x in laid[iso]:
                if cls is None or cls in x.get("classes", ()): first.setdefault(x["id"], iso)
        NP = shown["model"]["NP"]
        for sid in sorted(first, key=lambda i: (first[i], (copies.get(i) or {}).get("name") or "", i)):
            c = copies.get(sid)
            if c is None: continue
            out.append('<div class="banner sp">' + esc(f"Special timetable: {c['name']} · {special_rules.who_text(c['who'])}, {special_rules.periods_text(c, NP)}, "
                       f"{timetables.span_text(c['first'], c['last'], year=False)}." + ("" if special_rules.goes_home(c, cls) else " The rest of the day is the main timetable."))
                       + (f' <a href="{esc(c["link"])}" target="_blank" rel="noopener noreferrer">See the programme</a>' if c.get("link") else "")
                       + (_lay_button(on, True) if button and not out else "") + "</div>")
    moved = dayrooms.line(shown.get("meta") or {}, cls)
    if moved: out.append(f'<div class="banner sp">{esc(moved)}</div>')
    if on and overlay.week_of(on)[0] != overlay.week_of(_default_day())[0]:
        out.append(f"<div class=\"banner\">You are looking at the week of {exams_days.nice(overlay.week_of(on)[0].isoformat())}. · <a href=\"{esc(base)}\">Back to today's timetable</a></div>")
    return '<div class="ttlines">' + "".join(out) + "</div>" if out else ""

_PAGE_HEAD = '<header class="top">'   # the published page's own header: the lines go right above it, below the top bar

def _laid_stamp(book, shown):
    """the shown timetable's published_at when it has special timetables laid on it (not the main one), else None: what /api/today and
    a page drawn for that week (its app.laid) both carry, so the page knows when today's week is laid otherwise than it was drawn"""
    return None if shown is getattr(book, "main", book) else str((shown.get("meta") or {}).get("published_at") or "")

def _with_lines(text, lines):
    return text.replace(_PAGE_HEAD, lines + _PAGE_HEAD, 1) if lines and text.count(_PAGE_HEAD) == 1 else text

def _me_text(me):
    """the signed-in teacher's own name as it goes into the page's data script: escaped as render_html escapes the page's data ("</" and "<!--" cannot end or blank the script)"""
    return json.dumps(me, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--")


_NAMES_MARK = "/*__NAMES__*/null"

def names_block(text, ids):
    """the page's second data block: replaces /*__NAMES__*/null with {Student ID: name} for these IDs from student_names.get(), as the page is asked for. The
    names are put in the text sent and never kept: not in a kept page, a cache, a file or a log line. "</", "<!--" and the two line separators are escaped
    as the page's data is. No name read, or none for these IDs: text as it is (the page shows the IDs)"""
    names = student_names.get()
    if not names or _NAMES_MARK not in text: return text
    pick = {i: names[i] for i in dict.fromkeys(str(x) for x in ids) if names.get(i)}
    if not pick: return text
    js = json.dumps(pick, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    head, _, tail = text.rpartition(_NAMES_MARK)   # the last one: the page's own data comes before it, and a name in that data cannot be taken for it
    return head + js + tail

def _no_store(r):
    r.headers["Cache-Control"] = "private, no-store"
    return r

def _no_store_if_named(r, ids):
    """r as it is, or for the one who asked and no cache when it carries a name read from the hub for any of these IDs"""
    names = student_names.get()
    return _no_store(r) if names and any(names.get(str(i)) for i in ids) else r

def _no_store_if_read(r):
    """r as it is, or for the one who asked and no cache when names are read from the hub (a file that puts a name on every student it lists)"""
    return _no_store(r) if student_names.get() else r

def _with_names(text, ids):
    """a Response for a page that may carry names: names in it make it for the one who asked and no cache"""
    named = names_block(text, ids)
    r = Response(named, mimetype="text/html")
    return _no_store(r) if named != text else r

NO_OWN = "You have no lessons on the published timetable, so there is no timetable of your own to show."

@app.get("/timetable/mine")
@need("timetable")
def timetable_mine():
    """a teacher's own timetable and nothing else: no tabs, no search, no list (the hub's My Timetable opens here). The staff
    page with only its My timetable, whatever else the person may see on /timetable. Anyone who is not a teacher on the
    published timetable (an executive, a shared code) is told so, with the way to the school's timetable"""
    return timetable(mine=True)

@app.get("/timetable")
@need("timetable")
def timetable(mine=False):
    from ttgen.export import render_html
    book = store.published()
    if not book:
        return page("Timetable", "<main class='login'><h1>Not published yet</h1><p class='muted'>The timetable committee has not published the timetable yet. Please check again later.</p><p><a href='/logout'>Sign out</a></p></main>")
    pub, on = _shown(book); hidden, full, laid = [], book, pub   # full, laid: the timetables with every special one, which say what week the page is of
    if _main_asked():   # the week without its special lessons, said above the page; a week that has none is as it always is
        hidden = sorted({x["name"] for xs in ((pub.get("meta") or {}).get("specials") or {}).values() for x in xs})
        if hidden: book = _as_asked(book); pub = _shown(book)[0]
    # pub: the page's timetable (its model, stamp and kept pages); book: every timetable, for the lines and the links
    # the committee sees every tab; the shared student code what a student sees; everyone else what a teacher sees, a
    # person with the way back to their tiles (a relief stage 1 session: to Relief). Each kept apart, by mode and way back
    if has("committee"): r, home, label = "committee", "/", "Committee page"
    elif shared() == "student": r, home, label = "student", None, None
    elif who() is None: r, home, label = "teacher", None, None
    elif _relief_stage_1() and has("relief"): r, home, label = "teacher", "/relief", "Relief"
    else: r, home, label = "teacher", "/home", "Home"
    me, tabs = None, TABS[r]
    if mine:
        me = _my_teacher()
        if me is None: return page("My timetable", f"<main class='login'><h1>My timetable</h1><p class='muted'>{NO_OWN}</p><p><a href='/timetable'>The school's timetable</a></p></main>")
        r, tabs, home, label = "staff", ["teachers"], "/home", "Home"
    elif r == "teacher" and _narrow():   # staff codes off: a teacher's own timetable and the classes, the way back as a teacher's
        r = "staff"; me = _my_teacher(); tabs = [x for x in TABS[r] if x != "teachers" or me]
    # one staff page for each way back and whether it has a My timetable; the viewer's name is put in as it is served. A page for
    # another week than today's carries its week (on): its PDFs, dates and own periods follow it, and it is kept apart by it
    own = _own_on(full, laid, on)
    key = ("view", "mine") if mine else ("view", r, home, me is not None) if r == "staff" else ("view", r, home)
    if own: key += ("on", own)
    if hidden: key += ("main",)
    mv = not mine and has("views")   # a head's page carries My views: a kept page of its own, with the flag alone (no one's name or views)
    if mv: key += ("myviews",)
    load = r == "teacher" and _load()   # management's page shows the teachers' load: a kept page of its own, never a teacher's
    if load: key += ("load",)
    if key not in pub["views"]:
        view = {"student": "student", "staff": "staff"}.get(r, "full")
        app_cfg = dict(mode=r, tabs=tabs, pdf=True, logout="/logout", files=files_for(r), dates=True, exams=True, published_at=(pub.get("meta") or {}).get("published_at"),
                       placeholder="Search a class" if r in ("student", "staff") else None, home=home, homeLabel=label, topbar=dict(area="timetable", page=""))   # the shared top bar: drawn per person by /static/topbar.js, so the kept page stays one per kind of viewer
        if r == "staff": app_cfg["me"] = _ME if me is not None else None
        if mine: app_cfg.update(mine=True, files=[], placeholder=None)
        if own: app_cfg["on"] = own
        if hidden: app_cfg["main"] = True   # what the page asks for leaves the special lessons out too
        if mv: app_cfg["views"] = True
        if load: app_cfg["load"] = True
        if _laid_stamp(full, laid) is not None: app_cfg["laid"] = _laid_stamp(full, laid)   # only for a laid week: a page left open over the week's edge reloads
        text = render_html(pub["model"], view, app=app_cfg)
        if len(pub["views"]) < 64: pub["views"][key] = text   # a made-up date cannot fill the memory
    else: text = pub["views"][key]
    if r == "staff" and me is not None:
        mark = '"me":' + json.dumps(_ME)
        if text.count(mark) != 1: abort(500)
        text = text.replace(mark, '"me":' + _me_text(me))
    text = _with_lines(text, _timetable_lines(book, pub, on, button=r != "student", hidden=hidden))
    if r in ("staff", "student"): return Response(text, mimetype="text/html")   # no student rows on these pages
    return _with_names(text, [x["id"] for x in pub["model"].get("students") or []])   # the committee's and a teacher's code page: every student; asked for now, never put in pub["views"]

@app.get("/draft/preview")
@need("committee")
def draft_preview_page():
    """the draft as the published page would show it, before it is published (step 8's Preview, and the School calendar's)"""
    try: return _no_store(Response(draft.preview_page(names=names_block), mimetype="text/html"))   # may carry the names: for the committee who asked, no cache
    except draft.NoDraft:
        return page("Preview", "<main class='login'><h1>Nothing to preview</h1><p class='muted'>There is no draft. Upload the timetable on step 8 first.</p><p><a href='/'>Back to the committee page</a></p></main>"), 404
    except LookupError:
        return page("Preview", "<main class='login'><h1>Nothing to preview</h1><p class='muted'>No setup is saved yet.</p><p><a href='/'>Back to the committee page</a></p></main>"), 409

@app.get("/me")
@need("own")
def me():
    from ttgen.export import render_html
    pub = store.published(); sid = session.get("sid")
    if not pub or sid not in {s["id"] for s in pub["model"]["students"]}:   # the code is the main timetable's
        session.clear()
        return page("Timetable", "<main class='login'><h1>Code no longer valid</h1><p class='muted'>Your timetable is not in the published timetable. Ask your form teacher for a new code.</p><p><a href='/login'>Back</a></p></main>")
    shown, on = _shown(pub)
    app_cfg = dict(mode="personal", tabs=[], pdf=True, logout="/logout", exams=True, topbar=dict(area="timetable", page=""))
    own = _own_on(pub, shown, on)
    if own: app_cfg["on"] = own
    if _laid_stamp(pub, shown) is not None: app_cfg["laid"] = _laid_stamp(pub, shown)   # as /timetable's
    return _with_names(_with_lines(render_html(shown["model"], "personal", student_id=sid, app=app_cfg), _timetable_lines(pub, shown, on, base="/me", cls=next(x["cls"] for x in pub["model"]["students"] if x["id"] == sid))), [sid])   # this one student only

def _pdf(m, v, name, named=()):
    """a PDF as a download (named: the student IDs whose names it carries, which make it for the one who asked and no cache)"""
    from ttgen.export import pdf_bytes, safe_name
    name = re.sub(r"[\s\x00-\x1f\x7f\u2028\u2029]+", " ", str(name)).strip()   # one clean line: a header cannot hold a line break
    return _no_store_if_named(send_file(io.BytesIO(pdf_bytes(m, v)), as_attachment=True, download_name=safe_name(name) + ".pdf", mimetype="application/pdf"), named)

@app.get("/pdf/me")
@need("own")
def pdf_me():
    from ttgen.export import student_view
    pub = store.published(); sid = session.get("sid")
    if not pub: abort(404)
    m = _shown(pub)[0]["model"]   # the timetable in use on ?on= (today when absent)
    s = next((x for x in m["students"] if x["id"] == sid), None)
    if not s: abort(404)
    s = dict(s, name=student_names.name(str(sid)))   # this student's own name only, put on as it is made
    return _pdf(m, student_view(m, s), f"{s['name']} timetable", [sid])

@app.get("/pdf/custom")
@need("timetable")
def pdf_custom():
    from ttgen.export import custom_view, group_options
    pub = store.published()
    if not pub: abort(404)
    m = _shown(_as_asked(pub))[0]["model"]; cls = request.args.get("cls", "")
    if cls not in m["class_ix"]: abort(404)
    allowed = {g for gs in group_options(m, cls).values() for g in gs}
    groups = [g for g in (request.args.get("groups") or "").split(",") if g in allowed]
    return _pdf(m, custom_view(m, cls, groups), f"Class {cls} my timetable")

@app.get("/pdf/<kind>/<path:key>")
@need("timetable")
def pdf_one(kind, key):
    from ttgen.export import class_view, teacher_view, room_view, student_view, student_label
    pub = store.published()
    if not pub: abort(404)
    if shared() == "student" and kind != "classes": abort(403)   # the shared student code: class timetables only
    if _narrow() and kind != "classes" and not (kind == "teachers" and key == _my_teacher()): abort(403)   # a teacher: the classes and their own
    m = _shown(_as_asked(pub))[0]["model"]   # the timetable in use on ?on= (this week's when absent), after the guards: a refused request lays no week
    if kind == "classes" and key in m["class_ix"]: return _pdf(m, class_view(m, key), f"Class {key}")
    if kind == "teachers" and key in m["teacher_ix"]: return _pdf(m, teacher_view(m, key), key)
    if kind == "rooms" and key in m["room_ix"]: return _pdf(m, room_view(m, key), f"Room {key}")
    if kind == "students":
        s = next((x for x in m["students"] if x["id"] == key), None)
        if s: s = dict(s, name=student_names.name(key))   # this one student's name, put on as it is made; never saved
        if s: return _pdf(m, student_view(m, s), student_label(s), [key])
    abort(404)

@app.get("/files/<what>")
@app.get("/files/<what>/<kind>")
@need("files")
def files(what, kind=None):
    pub = store.published()
    if not pub: abort(404)
    f = pub["meta"].get("files", {}); r = "committee" if has("committee") else "staff" if _narrow() else "teacher"
    if what == "book":
        allowed = {"committee": ("classes", "teachers", "rooms", "students"), "teacher": ("classes", "teachers", "rooms"), "staff": ("classes",)}[r]
        if kind not in allowed or kind not in f.get("books", {}): abort(404)
        return send_file(os.path.join(store.PUB, f["books"][kind]), as_attachment=True, download_name=os.path.basename(f["books"][kind]))
    if r != "committee": abort(403)
    if what in ("excel", "zip", "html", "db") and f.get(what):
        return send_file(os.path.join(store.PUB, f[what]), as_attachment=True, download_name=f[what])
    abort(404)

# ------------------------------------------------------------------------------------------------ staff: relief
NO_RELIEF_PUB = relief_web.NO_PUB          # "Publish the timetable first: relief reads the teachers from it."
ONLY_SETTINGS = "Only the timetable committee and the relief team can change relief settings."
ONLY_CODES = "Only the timetable committee can download the codes."

def relief_staff(pub):
    """the people relief and exams know: the published timetable's teachers and the staff added in the accounts, as
    name, short, depts (step 4's), role, teaches and staff_only only. Every reply to a page that is not the admin page
    uses this, never people.staff (which carries usernames, groups, extras and sign-ins)"""
    return people.listing(pub)

def _relief_depts(pub, p):
    """the departments relief shows for the person p (a staff item): a head's ticked ones, else step 4's (people.departments).
    The admin page shows a head with none ticked none, and they change no rows"""
    return people.departments(pub).get(p["name"], list(p["depts"]))

def move_relief_lists():
    """relief's own Management, Relief team and extra staff lists, and exams' committee list, move into the accounts, once
    each (a no-op after); never raises: a failure only prints one line"""
    try: return people.migrate(store.published(), store.read_json(relief_settings.PATH, {}), store.read_json(exams_settings.PATH, None))
    except Exception as e:
        print(f"WARNING: relief's lists or exams' committee list could not be moved into the accounts ({type(e).__name__})", file=sys.stderr, flush=True)
        return None

def _relief_rights(pub):
    """(may read the settings, may save them, saved by) for whoever is signed in; None for a person while nothing is
    published"""
    if has("committee"): return True, True, "Timetable committee"
    p = who()
    if p is None or not pub: return None
    return has("relief.settings"), has("relief.save"), by()["as"]

def _no_longer_valid():
    return page("Relief", "<main class='login'><h1>Code no longer valid</h1><p class='muted'>You are not on the published timetable or the relief staff list. Ask the timetable committee for your code.</p><p><a href='/login'>Back</a></p></main>")

@app.get("/relief")
@need("relief", "absence.own", "relief.settings")
def relief_home():
    if not (has("relief") or has("absence.own")): return redirect("/relief/settings")   # the shared committee code: nobody's relief, its settings
    return app.send_static_file("relief.html")   # need() has checked the person is still there

@app.get("/relief/open/<tab>")
def relief_open(tab):
    """where a Telegram button goes while HUB_URL is set (accounts/hub.py through): straight to the tab for whoever is signed in
    by name, else through the hub, which signs its user in here and opens it; without the hub, the relief page and its sign-in"""
    if tab not in hub_signin.TABS: abort(404)
    week = request.args.get("week", "")
    try: week = f"?week={datetime.date.fromisoformat(week).isoformat()}"
    except ValueError: week = ""
    path = f"/relief{week}#{tab}"
    return redirect(path if has("relief") or has("absence.own") else hub_signin.opening(path) or path)

@app.get("/api/relief/me")
@need("relief", "absence.own")
def relief_me():
    # relief's old lists move into the accounts here too (a no-op after the first run), so a relief team member has their
    # tabs on the first open; when they moved just now, the rights are worked out again from the records in this request
    if move_relief_lists(): g.pop("_signed", None)
    p = who()
    if p is None: return {"error": "Please sign in again."}, 401
    pub_ = store.published(); pub = bool(pub_)   # nothing published: a publish may be swapping folders, so no departments, but the person still answers
    return jsonify(name=p["name"], depts=_relief_depts(pub_, p) if pub else [], published=pub, on_team=bool(p["extras"].get("relief")), on_management=p["group"] in people.MANAGEMENT,
                   can_settings=has("relief.save"), **relief_web.standing(pub_, p["name"]), **relief_awayweb.facts(pub_, p), can_view=has("relief.view"), can_team=has("relief.team"), today=relief_lessons.today().isoformat(),
                   covering=relief_web.to_acknowledge(p["name"], pub_), **relief_inweb.counts(p["name"], has("relief.team"), pub_))

@app.get("/relief/settings")
@need("relief.settings")
def relief_settings_page():
    move_relief_lists()
    r = _relief_rights(store.published())
    if r is None: return _no_longer_valid()
    if r[1]: return app.send_static_file("relief-settings.html")
    return page("Relief settings", f"<main class='login'><h1>Relief settings</h1><p class='muted'>{esc(ONLY_SETTINGS)}</p><p><a href='/'>Back</a></p></main>"), 403

def _relief_lists(pub):
    """who is on management, on the relief team and added as extra staff, as the accounts say"""
    ps = people.staff(pub)
    return dict(management=[p["name"] for p in ps if p["group"] in people.MANAGEMENT], team=[p["name"] for p in ps if p["extras"].get("relief")],
                added=[p["name"] for p in ps if p["staff_only"]])

def _relief_settings_reply(pub, settings):
    """the settings as the page has them: without in_hours, the teachers' scheduled hours, which have their own record"""
    settings = {k: v for k, v in settings.items() if k != "in_hours"}
    m = pub["model"]; rights = _relief_rights(pub) or (False, False, None)
    lists = _relief_lists(pub)
    if not rights[1]: settings["left_out"] = [dict(x, note="") for x in settings.get("left_out") or []]     # the note is for who may save
    stays = relief_cover.left_out_stays(pub, settings, relief_absences.all_records(), relief_lessons.today())
    return jsonify(settings=settings, left_out_stays=stays, lists=lists, can_admin=has("admin"), people=relief_staff(pub), roles=relief_settings.role_names(pub), departments=sorted({d for ds in people.departments(pub).values() for d in ds}), can_head=relief_settings.can_head(pub), weeks=m["school"]["weeks"], can_save=rights[1], can_codes=has("codes"),
                   published=dict(at=pub["meta"].get("published_at"), source=pub["meta"].get("source")), today=relief_lessons.today().isoformat(),
                   primary=((store.setup_record().get("spec") or {}).get("school") or {}).get("type") == "primary")   # Children's Day is a holiday for primary schools only

@app.get("/api/relief/settings")
@need("relief.settings")
def relief_settings_get():
    move_relief_lists()
    pub = store.published()
    if not pub: return {"error": NO_RELIEF_PUB}, 409
    rights = _relief_rights(pub)
    if rights is None: return {"error": "Please sign in again."}, 401
    if not rights[0]: return {"error": ONLY_SETTINGS}, 403
    return _relief_settings_reply(pub, relief_settings.load(pub))

@app.put("/api/relief/settings")
@need("relief.save")
def relief_settings_put():
    move_relief_lists()
    pub = store.published()
    if not pub: return {"error": NO_RELIEF_PUB}, 409
    rights = _relief_rights(pub)
    if rights is None: return {"error": "Please sign in again."}, 401
    if not rights[1]: return {"error": ONLY_SETTINGS}, 403
    try: saved = relief_settings.save(request.get_json(force=True, silent=True), pub, rights[2])
    except ValueError as e: return {"error": str(e)}, 400
    try: history.add({"kind": "relief", "what": "settings", "where": "Relief settings", "text": "Relief settings saved", "link": "/relief", **by()})
    except Exception as x: print(f"WARNING: relief settings could not be recorded in the history ({type(x).__name__})", file=sys.stderr, flush=True)
    relief_fill.soon()                    # a waiting pick of someone left out since is made again now, not a minute later
    return _relief_settings_reply(pub, saved)

def _relief_codes_refused():
    """the answer that refuses the staff codes to whoever is signed in, or None (the routes check what is published)"""
    if not has("codes"): return {"error": ONLY_CODES}, 403
    if not access.personal_codes_on(): return NO_PERSONAL_STAFF, 409
    if people.staff_codes_off(people.load()): return {"error": STAFF_CODES_OFF}, 409
    return None

@app.get("/api/relief/codes.csv")
@need("codes")
def relief_codes_csv():
    refused = _relief_codes_refused(); pub = store.published()
    if refused: return refused
    if not pub: return NO_RELIEF_PUB, 409
    return Response(relief_codes.codes_csv(relief_staff(pub)), mimetype="text/csv", headers={"Content-Disposition": 'attachment; filename="personal relief codes.csv"'})

@app.get("/api/relief/code-slips.pdf")
@need("codes")
def relief_code_slips():
    """everyone's slips; ?names=a,b only those people's (the admin page's "Print their code slips")"""
    refused = _relief_codes_refused(); pub = store.published()
    if refused: return refused
    if not pub: return NO_RELIEF_PUB, 409
    ps = relief_staff(pub)
    if request.args.get("names") is not None:
        mine = {n.strip() for n in request.args["names"].split(",") if n.strip()}
        ps = [p for p in ps if p["name"] in mine]
        if not ps: return {"error": NO_ONE}, 400
    buf = io.BytesIO()
    relief_codes.slips_pdf(pub["model"]["school"]["name"], ps, request.host_url.rstrip("/"), buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="relief code slips.pdf", mimetype="application/pdf")

def _relief_entry(what, text, absence=None, who=None, via=None):
    """one history entry for a relief request's save (relief/web.py): who, what, which, a link (not field by field; relief
    keeps its own record, and the entry never holds the reason). who and via: the person who did it without a session (on
    Telegram), or via "app" for what the app did by itself (By "The app": no request, no session), else whoever is signed in. A
    failure to write it never fails the save"""
    e = {"kind": "relief", "what": what, "where": "Relief", "text": text, "link": "/relief", **(history.by_of(who, via) if who or via == "app" else by())}
    if absence: e["absence"] = absence
    try: history.add(e)
    except Exception as x: print(f"WARNING: a relief change could not be recorded in the history ({type(x).__name__})", file=sys.stderr, flush=True)

# relief requests: relief/web.py, every route through need(), every right through has(), every save in the history
relief_web.init(has=has, me=who, need=need, note=_relief_entry)
app.register_blueprint(relief_web.bp)
# the EAS staff's absences, which need no relief (relief/awayweb.py): its guard, rights and history are relief/web.py's
app.register_blueprint(relief_awayweb.bp)
# teachers' scheduled hours (relief/inweb.py), the same way
relief_inweb.init(has=has, me=who, need=need, note=_relief_entry, school=school_name)
app.register_blueprint(relief_inweb.bp)
# Telegram: linking, connecting the bot, and the hook it posts to (relief/tgweb.py: the hook alone has no guard, it needs Telegram's secret header)
relief_tgweb.init(has=has, me=who, need=need, note=_relief_entry)
app.register_blueprint(relief_tgweb.bp)
# test requests cleared, and put back (relief/clearweb.py)
relief_clearweb.init(me=who, note=_relief_entry)
app.register_blueprint(relief_clearweb.bp)
# the emails: the day's absences, and reporting officers not on Telegram (relief/mailweb.py)
relief_mailweb.init(me=who, note=_relief_entry)
app.register_blueprint(relief_mailweb.bp)
relief_outbox.UNLINKED.append(lambda name: _relief_entry("telegram unlinked", f"Telegram unlinked for {name}: the bot was blocked", via="app"))   # from the sender's thread
relief_bot.at_start()                                             # what was typed in a Telegram conversation that has run out is deleted, whatever is on
if os.environ.get("RELIEF_JOBS") == "on":                         # relief picks when due, every minute (the Dockerfile sets it; tests and local runs never do)
    relief_fill.AFTER.append(relief_cleared.expire)               # what was cleared 30 days ago is deleted for good
    relief_fill.AFTER.append(relief_tell.sweep)                   # and then what there is to say on Telegram (nothing while the bot is off)
    relief_fill.start()
    relief_mail.start()                                           # the emails the hub sends for this app, every minute; nothing until switched on
if os.environ.get("RELIEF_JOBS") == "on" and relief_tg.on():
    relief_tell.MINUTE.append(relief_tell.sweep)                  # what there is to say by the clock, every minute, whatever the picks are waiting for
    relief_tell.MINUTE.append(relief_report.tick)                 # and then the relief team's report of who has not acknowledged, and their weekly summary
    relief_tell.MINUTE.append(relief_morning.tick)                # and then the morning message to the people on duty, once a day
    relief_tell.MINUTE.append(relief_tgweb.menu)                  # and the bot's menu, when its commands have changed
    relief_tell.MINUTE.append(relief_bot.forget)                  # and what was typed in a conversation that has run out is deleted
    relief_tell.start()
    relief_outbox.start()                                         # the Telegram messages, every 5 seconds

# ------------------------------------------------------------------------------------------------ admins: people and the ways in
# The named admins (Timetable committee tick, Admin extra, signed in with their password) manage people here; every check is the
# server's. A change is judged whole inside one people.update, so two admins at once cannot both remove the other, and a
# refused change writes nothing. Any change to a person's rights (their role, the departments they change, a committee or extra
# given or taken away), switching them off or on, a username changed or removed, and a password reset raise their
# sign-in number `n`, so they are signed out everywhere (the design: "changing their rights signs them out everywhere at
# once", a gain as well as a loss); a note or a first username does not. Each change is one history entry, `changes`
# [{name, field, was, now}], never a password, recorded under who made it as they were before it (their own change may
# end their session).
PICK_GROUP = "Pick a role."
ONLY_COMMITTEE_ADMIN = "Only the timetable committee can be admins."
LAST_ADMIN = "{} is the last admin: make another admin first."
UNTIL_NEEDED = {"exams": "Give the last day of the exam committee access.", "events": "Give the last day of the events committee access."}
BAD_USERNAME = "A username is 3 to 40 letters, digits, dots, dashes or underscores."
TAKEN = "That username is taken."
NOT_A_DEPT = "{} is not one of the school's departments."
NOT_OFFICER, OWN_OFFICER = "Choose a reporting officer from the staff list.", "Nobody is their own reporting officer."
NOT_STAFF = "{} is not on the published timetable or the staff list."
NAMELESS = "A staff member needs a name."
FORMULA_NAME = "A name cannot start with {}."
LONG_NAME = "Keep a name under 100 characters."
ON_TIMETABLE = "{} is already a teacher on the timetable."
ON_STAFF = "{} is already on the staff list."
LONG_NOTE = "Keep a note under 200 characters."
NO_ONE = "Tick at least one person."
PICK_ACTION = "Pick what to do."
PICK_EXTRA = "Pick an extra."
NO_USERNAME = "Give them a username first."
PICK_SHARED = "Pick a shared code."
UNREAD_CHANGE = "The change could not be read. Reload the page and try again."
FIRST_ADMIN = "Make the first admin"
HAS_PASSWORD = "{} has a password already: they make themselves the first admin, signed in with it."
REMOVE_ON_TIMETABLE = "{} is on the published timetable, so they cannot be removed: they would come straight back. Switch them off instead."
REMOVE_SELF = "You cannot remove yourself."
REMOVE_UNLINK = "Their Telegram chat could not be unlinked, so nothing was removed. Try again."
REMOVED = "{} is removed. What they changed stays in the History."
EXTRA_LABELS = {"timetable": "Timetable committee", "relief": "Relief team", "exams": "Exam committee", "events": "Events committee", "admin": "Admin", "options": "Timetable options"}
SIGNS_OUT = {"group", "depts", "timetable", "relief", "exams", "events", "admin", "options", "off"}   # and a username changed or removed
_USERNAME = re.compile(r"[a-z0-9._-]{3,40}")
_ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")

class Refused(Exception):
    """one check's sentence: the whole change is refused and nothing is written"""

NOTE_UNSAVED = "The note could not be saved. Try again."

def _admin_off():
    """the admin calls are refused while SECRET_KEY is not set (accounts are off)"""
    return ({"error": NO_ACCOUNTS}, 403) if not accounts_on() else None

def _body():
    b = request.get_json(force=True, silent=True)
    if not isinstance(b, dict): raise Refused(UNREAD_CHANGE)
    return b

def school_depts():
    """the departments of the school in the setup being edited; [] with no setup"""
    spec = store.setup_record()["spec"]
    school = spec.get("school") if isinstance(spec, dict) else None
    d = school.get("departments") if isinstance(school, dict) else None
    return [x.strip() for x in d if isinstance(x, str) and x.strip()] if isinstance(d, list) else []

def _name_problem(name):
    """relief's checks of a typed name (the codes CSV is opened in a spreadsheet): the sentence, or None"""
    if not name: return NAMELESS
    if name[0] in relief_settings.FORMULA: return FORMULA_NAME.format(name[0])
    if len(name) > 100: return LONG_NAME
    return None

def _username(v):
    """a username as typed -> as kept (lower case); None when none is given"""
    if v is None or (isinstance(v, str) and not v.strip()): return None
    u = v.strip().lower() if isinstance(v, str) else ""
    if not _USERNAME.fullmatch(u): raise Refused(BAD_USERNAME)
    return u

def _taken(d, u, name):
    """another person's record holds this username (compared ignoring case)"""
    return bool(u) and any(n != name and isinstance(r, dict) and str(r.get("username") or "").lower() == u for n, r in d["people"].items())

def _until(v, today, key):
    """an end date of the committee `key` (exams or events): an ISO date, today or later; None or False takes the extra away"""
    if v is None or v is False: return None
    try: d = datetime.date.fromisoformat(v.strip()) if isinstance(v, str) and _ISO_DAY.fullmatch(v.strip()) else None
    except ValueError: d = None
    if d is None or d < today: raise Refused(UNTIL_NEEDED[key])
    return d.isoformat()

def _wanted(b, today):
    """the fields of one person the body sets, each checked on its own -> {field: value}"""
    want = {}
    if "group" in b:
        if b["group"] not in people.GROUPS: raise Refused(PICK_GROUP)
        want["group"] = b["group"]
    if "depts" in b:
        if not isinstance(b["depts"], list) or not all(isinstance(x, str) for x in b["depts"]): raise Refused(UNREAD_CHANGE)
        school, got = school_depts(), []
        for x in (x.strip() for x in b["depts"]):
            if x and x not in got:
                if x not in school: raise Refused(NOT_A_DEPT.format(x))
                got.append(x)
        want["depts"] = got
    if "extras" in b:
        ex = b["extras"]
        if not isinstance(ex, dict) or any(not isinstance(ex[k], bool) for k in ("timetable", "relief", "admin", "options") if k in ex): raise Refused(UNREAD_CHANGE)
        want.update({k: ex[k] for k in ("timetable", "relief", "admin", "options") if k in ex})
        want.update({k: _until(ex[k], today, k) for k in people.DATED if k in ex})
    if "username" in b: want["username"] = _username(b["username"])
    if "ro" in b:
        if b["ro"] is not None and not isinstance(b["ro"], str): raise Refused(NOT_OFFICER)
        want["ro"] = (b["ro"] or "").strip() or None
    if "category" in b:
        if b["category"] is not None and b["category"] not in [k for k, _ in people.CATEGORIES]: raise Refused(UNREAD_CHANGE)
        want["category"] = b["category"]
    if "note" in b:
        if b["note"] is not None and not isinstance(b["note"], str): raise Refused(UNREAD_CHANGE)
        want["note"] = (b["note"] or "").strip()
        if len(want["note"]) > 200: raise Refused(LONG_NOTE)
    if "off" in b:
        if not isinstance(b["off"], bool): raise Refused(UNREAD_CHANGE)
        want["off"] = b["off"]
    return want

def _change(d, name, item, want):
    """make `want` true of name's record in d. item: their staff item before the change (None: they are being added).
    -> the changes [{name, field, was, now}] against what they have now; nothing that is so already"""
    r, out, want = people.record(d, name), [], dict(want)
    def put(field, was, now): out.append(dict(name=name, field=field, was=copy.deepcopy(was), now=copy.deepcopy(now)))
    if item is None and not r["added"]: r["added"] = True; put("added", False, True)
    group = item["group"] if item else (r["group"] or "executive")
    if "group" in want and want["group"] != group:
        put("group", group, want["group"]); r["group"] = want["group"]
        if want["group"] in people.HEADS and not r["depts"] and "depts" not in want and item and item["depts"]:
            want["depts"] = list(item["depts"])                      # a new head changes the map for their step-4 departments
    if want.get("timetable") is False and "admin" not in want: want["admin"] = False   # the Admin extra is the committee's
    if "depts" in want and want["depts"] != r["depts"]: put("depts", r["depts"], want["depts"]); r["depts"] = list(want["depts"])
    for k in ("timetable", "relief", "exams", "events", "admin", "options"):
        if k in want and want[k] != r["extras"][k]: put(k, r["extras"][k], want[k]); r["extras"][k] = want[k]
    if "username" in want and want["username"] != r["username"]:
        put("username", r["username"], want["username"]); r["username"] = want["username"]
        if not r["username"]: r.update(pw=None, must_change=False)   # no username, no password: a later username starts without one
    if "ro" in want and want["ro"] != r["ro"]: put("ro", r["ro"], want["ro"]); r["ro"] = want["ro"]
    if "category" in want and want["category"] != r["category"]: put("category", r["category"], want["category"]); r["category"] = want["category"]
    if "note" in want and want["note"] != r["note"]: put("note", r["note"], want["note"]); r["note"] = want["note"]
    if "off" in want and want["off"] != r["off"]: put("off", r["off"], want["off"]); r["off"] = want["off"]
    if any(c["field"] in SIGNS_OUT or (c["field"] == "username" and c["was"]) for c in out): r["n"] += 1
    if out: d["people"][name] = r
    return out

def _whole(d, touched, before):
    """the checks of a change as a whole, on d as it leaves it: Admin only with the Timetable committee tick, and an admin left who can
    sign in (an Admin with no username or password, or switched off, keeps no one in). before: people.usable_admins
    before the change"""
    for n in touched:
        r = people.record(d, n)
        if r["extras"]["admin"] and not r["extras"]["timetable"]: raise Refused(ONLY_COMMITTEE_ADMIN)
    if not people.usable_admins(d):
        raise Refused(LAST_ADMIN.format(next((n for n in touched if n in before), before[0] if before else touched[0])))

def _admin_item(pub, data, name):
    """one person as the admin page shows them: their staff item and their note; None when not on the staff list"""
    p = next((p for p in people.staff(pub, data) if p["name"] == name), None)
    return _with_gives(p, data, _last_officers(pub, data)) if p else None

def _last_officers(pub, data):
    """{name: the reporting officer on their last request that named one still on the staff list}; {} when the absences cannot be read"""
    try:
        here = {p["name"] for p in people.staff(pub, data) if not p["off"]}
        got = sorted((r for r in relief_absences.all_records() + relief_away.all_records() if r.get("reporting_officer") in here and r["reporting_officer"] != r.get("teacher")), key=lambda r: str(r.get("at")))
        return {r["teacher"]: r["reporting_officer"] for r in got}
    except Exception as e:
        print(f"WARNING: the officers of the last requests could not be read ({type(e).__name__})", file=sys.stderr, flush=True)
        return {}

def _with_gives(p, data, last):
    """a staff item with its note, what its role and committees give (worked out by the rights themselves) and whether they have a strong sign-in"""
    rec = people.record(data, p["name"])
    return dict(p, note=rec["note"], ro=rec["ro"], ro_was=last.get(p["name"]), gives=rights_table.gives(p, p["depts"]), strong=bool(p["has_password"] or rec["google"]))

def _said(c):
    f, was, now = c["field"], c["was"], c["now"]
    if f == "added": return "added to the staff list"
    if f == "group": return f"role {people.LABELS.get(was, was)} → {people.LABELS.get(now, now)}"
    if f == "depts": return "changes the map for " + (", ".join(now) or "no department")
    if f in people.DATED: return f"{EXTRA_LABELS[f]} until {_day(now)}" if now else f"{EXTRA_LABELS[f]} taken away"
    if f in ("timetable", "relief", "admin", "options"): return f"{EXTRA_LABELS[f]} {'given' if now else 'taken away'}"
    if f == "username": return f"username {now}" if now else "username and password removed"
    if f == "note": return "note changed"
    if f == "ro": return f"reporting officer {now}" if now else "reporting officer taken away"
    if f == "category": return f"category {dict(people.CATEGORIES)[now]}" if now else "category taken away"
    return "switched off" if now else "switched on"

def _what(out):
    """the kind of a change to one person, by its weightiest field"""
    fields = [c["field"] for c in out]
    if "added" in fields: return "add"
    if "off" in fields: return "off" if next(c for c in out if c["field"] == "off")["now"] else "on"
    for f, what in (("group", "group"), ("timetable", "extras"), ("relief", "extras"), ("exams", "extras"), ("events", "extras"), ("admin", "extras"), ("options", "extras"), ("depts", "depts"), ("ro", "ro"), ("category", "category"), ("username", "username")):
        if f in fields: return what
    return "note"

def _account_entry(what, names, changes, text, by_=None, **more):
    """one kind-account entry; a change is never undone for want of its entry"""
    try: history.add({"kind": "account", "what": what, "where": "Admin", "people": names, "changes": changes, "text": text, "split": True, **more, **(by_ or by())})
    except Exception as e: print(f"WARNING: an account change could not be recorded in the history ({type(e).__name__})", file=sys.stderr, flush=True)

def _update_as(me, fn):
    """people.update(fn) for the admin `me` -> fn's result. Their own change signs out their other sessions, not this
    one: the new number is read inside the update, and kept only when this session's number was still theirs as the
    update began (so a sign-out by another admin at the same moment is never undone) and they are not switched off"""
    held = session.get("n", 0)
    def run(d):
        n0 = people.record(d, me)["n"]
        out = fn(d)
        r = people.record(d, me)
        return out, (r["n"] if n0 == held and r["n"] != n0 and not r["off"] else None)
    out, keep = people.update(run)
    if keep is not None: session["n"] = keep
    return out

def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

_BULK_SAY = {("give", "timetable"): (("joins", "join"), "the Timetable committee", "{} is on the Timetable committee already."),
             ("give", "relief"): (("joins", "join"), "the relief team", "{} is on the relief team already."),
             ("give", "admin"): (("gets", "get"), "the admin page", "{} is an admin already."),
             ("take", "timetable"): (("leaves", "leave"), "the Timetable committee", "{} is not on the Timetable committee."),
             ("take", "relief"): (("leaves", "leave"), "the relief team", "{} is not on the relief team."),
             ("take", "exams"): (("leaves", "leave"), "the exam committee", "{} is not on the exam committee."),
             ("take", "events"): (("leaves", "leave"), "the Events committee", "{} is not on the Events committee."),
             ("take", "admin"): (("loses", "lose"), "the admin page", "{} is not an admin.")}

_COMMITTEE_IN = {"exams": "the exam committee", "events": "the Events committee"}

def _bulk_lines(act, key, val, names, done, d):
    """what a change to several people does, naming each person and anything already so ("their" for everyone)"""
    moved, same = [n for n in names if done[n]], [n for n in names if not done[n]]
    def verb(one, many): return one if len(moved) == 1 else many
    def had(n, f): return next((c["was"] for c in done[n] if c["field"] == f), None)
    lines = []
    if act == "give" and key in people.DATED:
        if moved: lines.append(f"{_and(moved)} {verb('joins', 'join')} {_COMMITTEE_IN[key]} until {_day(val)}.")
        lines += [f"{n} is on it already: their end date moves to {_day(val)}." for n in moved if had(n, key)]
        lines += [f"{n} is on it already, until {_day(val)}: nothing changes for them." for n in same]
    elif act in ("give", "take"):
        verbs, what, already = _BULK_SAY[(act, key)]
        if moved: lines.append(f"{_and(moved)} {verb(*verbs)} {what}.")
        if act == "take" and key == "timetable":
            lines += [f"{n} stops being an admin: only the timetable committee can be admins." for n in moved if had(n, "admin")]
        lines += [already.format(n) for n in same]
    elif act == "group":
        label = people.LABELS[val]
        if moved: lines.append(f"The role of {_and(moved)} becomes {label}.")
        for n in moved:
            if val in people.HEADS:
                ds = people.record(d, n)["depts"]
                if not ds: lines.append(f"{n} has no department on step 4: tick their departments on their panel, or they can change no rows.")
                else: lines.append(f"{n} changes the map for {', '.join(ds)}{' (from step 4)' if any(c['field'] == 'depts' for c in done[n]) else ''}.")
        lines += [f"{n} is {label} already." for n in same]
    elif act == "ro":
        if moved: lines.append(f"{val} becomes the reporting officer of {_and(moved)}.")
        for old in dict.fromkeys(had(n, "ro") for n in moved):
            if old: lines.append(f"This replaces {old} for {_and([n for n in moved if had(n, 'ro') == old])}.")
        lines += [f"{n} cannot be their own reporting officer: nothing changes for them." if n == val else f"{n} has {val} already." for n in same]
    elif act == "off":
        if moved: lines.append(f"{_and(moved)} {verb('is', 'are')} switched off and signed out everywhere.")
        lines += [f"{n} is switched off already." for n in same]
    else:
        if moved: lines.append(f"{_and(moved)} can sign in again.")
        lines += [f"{n} is not switched off." for n in same]
    return lines

def _bulk(d, pub, b, today):
    """one change for every ticked person, made on d -> dict(lines, touched, changes, what, text). The preview runs it
    on a copy of the records and the apply inside people.update, so the preview's lines are what the apply does"""
    names = b.get("names")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names): raise Refused(UNREAD_CHANGE)
    names = list(dict.fromkeys(names))
    if not names: raise Refused(NO_ONE)
    act = b.get("action")
    if act not in ("give", "take", "group", "ro", "off", "on"): raise Refused(PICK_ACTION)
    if act in ("give", "take"):
        key = b.get("extra")
        if not isinstance(key, str) or key not in EXTRA_LABELS: raise Refused(PICK_EXTRA)
        if key not in people.DATED: val = act == "give"
        elif act == "take": val = None
        elif b.get("until") is None or b.get("until") is False: raise Refused(UNTIL_NEEDED[key])
        else: val = _until(b["until"], today, key)
    elif act == "group":
        if b.get("group") not in people.GROUPS: raise Refused(PICK_GROUP)
        key, val = "group", b["group"]
    elif act == "ro":
        key, val = "ro", b.get("ro")
        if not any(p["name"] == val and not p["off"] for p in people.staff(pub, d)): raise Refused(NOT_OFFICER)
    else: key, val = "off", act == "off"
    items = {p["name"]: p for p in people.staff(pub, d)}
    for n in names:
        if n not in items: raise Refused(NOT_STAFF.format(n))
    before = people.usable_admins(d)
    done = {n: [] if act == "ro" and n == val else _change(d, n, items[n], {key: val}) for n in names}   # nobody is their own officer: they are left out, and said so
    touched = [n for n in names if done[n]]
    if touched: _whole(d, touched, before)
    them = ", ".join(touched)
    text = {"give": lambda: f"Gave {EXTRA_LABELS[key]}{' until ' + _day(val) if key in people.DATED else ''} to {them}",
            "take": lambda: f"Took away {EXTRA_LABELS[key]} from {them}", "group": lambda: f"Set the role of {them} to {people.LABELS[val]}",
            "ro": lambda: f"Set the reporting officer of {them} to {val}",
            "off": lambda: f"Switched off {them}", "on": lambda: f"Switched on {them}"}[act]()
    return dict(lines=_bulk_lines(act, key, val, names, done, d), touched=touched, changes=[c for n in touched for c in done[n]],
                what="extras" if act in ("give", "take") else act, text=text)

def _ways():
    data, (have, _) = people.load(), access.configured()
    recs = [people.record(data, n) for n in data["people"]]
    pub = store.published()
    on = [people.record(data, p["name"]) for p in people.staff(pub, data) if not p["off"]]   # the staff not switched off
    chosen = sum(1 for r in on if r["pw"] and not r["must_change"])   # on a password of their own choosing
    return dict(secret_key=accounts_on(), personal_codes=access.personal_codes_on(), password_accounts=sum(1 for r in recs if r["username"] and r["pw"]),
                staff_codes=dict(off=data["ways"]["staff_off"], waiting=len(on) - chosen), teachers_whole=data["ways"]["teachers_whole"],
                students=len(((pub or {}).get("model") or {}).get("students") or []), staff=len(on), staff_chosen=chosen,
                shared=[dict(code=x, set=bool(have.get(x)), off=data["ways"]["off"].get(x), used_week=history.uses(kind="signin", via="shared", shared=x, ok=True))
                        for x in people.SHARED],
                recovery_set=bool(recovery_code()), recovery_short=recovery_too_short(),
                recovery_warn=RECOVERY_SHORT if recovery_too_short() else RECOVERY_ON if recovery_code() else None)

# ------------------------------------------------------------------------------------------------ the history page
HISTORY_MAX = 500
_SAFE_LINK = re.compile(r"^/(?![/\\\s])")   # a link inside this app: one leading slash, not followed by /, \ or whitespace
HISTORY_TOP = "Pick a day as year-month-day, like 2026-11-19."

def history_scope():
    """(scope, allow, depts) of the signed-in person's history: "all" with right history; "dept" with history.dept (entries by
    them, or about a department of theirs); "own" with history.own (entries by them); (None, None, []) otherwise"""
    if has("history"): return "all", None, []
    p = who(); me = p["name"] if p else None
    if has("history.dept") and p:
        mine = list(people.record(people.load(), me)["depts"])
        def about_mine(e):   # a line whose departments are not a list of names is no one's department
            ds = e.get("depts")
            return isinstance(ds, list) and any(isinstance(d, str) and d in mine for d in ds)
        return "dept", (lambda e: e.get("who") == me or about_mine(e)), mine
    if has("history.own") and p:
        shut = via() == "code"     # a personal code does not open the setup or the admin page: nor their history
        return "own", (lambda e: e.get("who") == me and not (shut and e.get("kind") in _NOT_BY_CODE)), []
    return None, None, []

_NOT_BY_CODE = {"setup", "setup-refused", "setup-replaced", "app", "account"}

def _own_line():
    """the piece of text a stored line about the signed-in person must hold, for history.read's raw (own scope only)"""
    return json.dumps(who()["name"], ensure_ascii=False)

@app.get("/history")
@need("history", "history.dept", "history.own")
def history_page():
    return app.send_static_file("history.html")

def _history_query(args):
    """the filters of /api/history as keyword arguments for history.read, or ({"error": …}, 400)"""
    q = args
    since = until = None
    if q.get("from"):
        since = history.day_start(q["from"])
        if since is None: return {"error": HISTORY_TOP}, 400
    if q.get("to"):
        d = history.day_start(q["to"])
        if d is None: return {"error": HISTORY_TOP}, 400
        until = d + 86400 - 0.001
    if q.get("since"):
        try: after = float(q["since"])
        except ValueError: return {"error": "Pick a time as a number of seconds."}, 400
        if after != after or after in (float("inf"), float("-inf")): return {"error": "Pick a time as a number of seconds."}, 400
        since = after if since is None else max(since, after)
    if since is not None and until is not None and since > until: return {"error": "The first day is after the last day."}, 400
    return dict(where=q.get("where") or None, dept=q.get("dept") or None, since=since, until=until,
                signins=q.get("signins") == "1", who_contains=(q.get("who") or "").strip().lower() or None)

HISTORY_DOWNLOAD_MAX = 20000
HISTORY_MORE = "There are more entries than one download holds: pick fewer days."
_VIA = {"password": "password", "code": "code", "shared": "shared code", "personal": "personal code", "app": "by itself", "google": "Google", "telegram": "Telegram", "hub": "the hub"}

@app.get("/api/history/download")
@need("history")
def history_download():
    """the history with the page's filters as an Excel file, newest first, up to HISTORY_DOWNLOAD_MAX entries"""
    import openpyxl
    f = _history_query(request.args)
    if isinstance(f, tuple): return f
    found = history.read(limit=HISTORY_DOWNLOAD_MAX + 1, **f)
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "History"
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    txt = lambda v: ILLEGAL_CHARACTERS_RE.sub("", v)       # Excel refuses control characters
    def put(cells): ws.append([txt(c) for c in cells])
    put(["Day", "Time", "Who", "Signed in with", "Where", "What", "Was", "Became", "Departments"])
    for e in found[:HISTORY_DOWNLOAD_MAX]:
        day = clock = ""
        try:
            d = datetime.datetime.fromtimestamp(history.ts_of(e), history.SCHOOL_TZ)
            day, clock = d.strftime("%Y-%m-%d"), f"{d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"
        except (TypeError, ValueError, OverflowError, OSError): pass
        via = str(e.get("via") or "")
        setup = e.get("kind") == "setup"
        depts = e.get("depts")
        put([day, clock, str(e.get("as") or e.get("who") or ""), _VIA.get(via) or via, str(e.get("where") or ""),
             str(e.get("text") or ""), history._show(e.get("was")) if setup else "", history._show(e.get("now")) if setup else "",
             ", ".join(str(x) for x in depts) if isinstance(depts, list) else ""])
    if len(found) > HISTORY_DOWNLOAD_MAX: put([HISTORY_MORE])
    for row in ws.iter_rows():
        for c in row: c.data_type = "s"                    # text is never read as a formula
    out = io.BytesIO(); wb.save(out); out.seek(0)
    name = datetime.datetime.now(history.SCHOOL_TZ).strftime("history-%Y-%m-%d.xlsx")
    return send_file(out, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=name)

@app.get("/api/history")
@need("history", "history.dept", "history.own")
def api_history():
    """the history, newest first, filtered: who (part of the name it shows), where, dept, from and to (school days, `to`
    included), since (seconds since 1970), signins=1, before (an entry id: the entries after it), limit (up to 500). `more`: older ones exist"""
    q = request.args
    try: limit = int(q.get("limit") or 200)
    except ValueError: return {"error": "The number of entries must be a number."}, 400
    if limit < 1: return {"error": "The number of entries must be at least 1."}, 400
    limit = min(limit, HISTORY_MAX)
    f = _history_query(q)
    if isinstance(f, tuple): return f
    dept = f["dept"]
    before = q.get("before") or None
    scope, allow, mine = history_scope()
    if scope == "dept" and dept is not None and dept not in mine: return jsonify(entries=[], more=False, admin=has("admin"), depts=mine, scope=scope, download=False)
    found = history.read(before=before, limit=limit + 1, allow=allow, raw=_own_line() if scope == "own" else None, **f)
    if scope != "all":
        for e in found: e.pop("addr", None)     # where a refused try came from is the committee's to read
    shown = found[:limit]
    times = [t for t in map(history.ts_of, shown) if t is not None]     # a line whose ts cannot be read is skipped here
    if times and (has("setup") or has("admin")):
        putback.annotate(shown, history.read(since=min(times) - 60, kinds=putback.TOUCH_KINDS, limit=10 ** 7), may_put_back)
    for e in found:
        if "link" in e and not _SAFE_LINK.match(e["link"] if isinstance(e["link"], str) else ""): del e["link"]
    try: depts = [str(d) for d in store.setup_record()["spec"]["school"]["departments"]]
    except Exception: depts = []
    if scope == "dept": depts = mine
    return jsonify(entries=found[:limit], more=len(found) > limit, admin=has("admin"), depts=depts, scope=scope, download=has("history"))

CANT_BACK = "This change cannot be put back here."

def may_put_back(es):
    """may the signed-in person put back this unit (its entries, oldest first)? The committee any setup change, a head
    signed in by name their own (the app's follow-ups to it are nobody's); an admin an account change. The shared heads'
    code never puts back"""
    es = putback.own(es)
    if not es: return False
    if putback.unit_of(es[0]).startswith("a:"): return has("admin")
    if has("committee"): return True
    p = who()
    return is_head() and p is not None and all(e.get("who") == p["name"] for e in es)

AGAIN_SINCE = "Can't put back: this was changed again since."
REPLACED_MEANWHILE = "Can't put back: the whole setup was replaced meanwhile. Use a saved copy on the committee page."

def _field_now(d, item, name, field):
    """what the admin page's _change compares against for one field of one person"""
    r = people.record(d, name)
    if field == "group": return item["group"]
    if field in ("timetable", "relief", "exams", "events", "admin", "options"): return r["extras"][field]
    return r[field]                                   # depts, note, off

def _put_back_account(unit, e, newer=()):
    """put back an admin-page change: every field of every person goes back to what the entry says it was, all in one
    people.update and only while each is still as the entry left it; nothing is written when any check refuses"""
    me, by_, pub = who()["name"], by(), store.published()
    text = "Put back: " + str(e.get("text") or "")
    per = {}
    for c in e.get("changes") or []:
        per.setdefault(c["name"], {})[c["field"]] = (c.get("was"), c.get("now"))
    both = [] if e.get("split") else [n for n, fs in per.items() if "exams" in fs and "events" not in fs]   # a line from before the split put both dates back
    moved_since = {putback._plain(c.get("name")) for x in newer if x.get("kind") == "account" and isinstance(x.get("changes"), list)
                   for c in x["changes"] if isinstance(c, dict) and c.get("field") == "events"}   # a hand-edited later line may be malformed
    def go(d):
        items = {p["name"]: p for p in people.staff(pub, d)}
        for n in per:
            if n not in items: raise Refused(f"Can't put back: {n} is no longer on the staff list.")
        mine = {n: dict(fs) for n, fs in per.items()}
        for n in both:   # events goes back with exams only while it is still the date that line left and no later line changed it
            if n in moved_since: continue
            if people.record(d, n)["extras"]["events"] == mine[n]["exams"][1]: mine[n]["events"] = mine[n]["exams"]
        for n, fs in mine.items():
            if any(_field_now(d, items[n], n, f) != now for f, (was, now) in fs.items()): raise Refused(AGAIN_SINCE)
        before = people.usable_admins(d)
        def want(n, fs):   # a head again keeps the departments they have now: _change would otherwise give them step 4's
            w = {f: was for f, (was, now) in fs.items()}
            if w.get("group") in people.HEADS and "depts" not in w: w["depts"] = list(people.record(d, n)["depts"])
            return w
        done = {n: _change(d, n, items[n], want(n, fs)) for n, fs in mine.items()}
        touched = [n for n in mine if done[n]]
        if not touched: raise Refused(AGAIN_SINCE)
        _whole(d, touched, before)
        return touched, [c for n in touched for c in done[n]]
    try: touched, changes = _update_as(me, go)
    except Refused as x: return {"error": str(x)}, 409
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    _account_entry("putback", touched, changes, text, by_=by_, putback=unit, putback_of=e.get("as"), putback_ts=e.get("ts"))
    return {"done": True, "text": "Put back."}

@app.post("/api/history/back")
@need("setup", "admin")
def history_back():
    """put back one setup change (the whole save it was made in): the reverse operations are applied under the store's
    lock, only when every row and field is still as the save left it and no band is left under another's name or
    named by lessons or rules once it is gone"""
    body = request.get_json(force=True, silent=True)
    eid = body.get("id") if isinstance(body, dict) else None
    e = history.find(eid)
    if e is None: return {"error": "That entry is not in the history."}, 404
    if putback.unit_of(e) is None: return {"error": CANT_BACK}, 409
    v0 = store.setup_record()["v"]    # the setup the history is read against: a whole replacement after it refuses the put back
    got = putback.gather(eid)
    if got is None: return {"error": CANT_BACK}, 409
    unit, es, newer = got
    if not may_put_back(es): return {"error": "Only the timetable committee can put back someone else's change."}, 403
    why = putback.why_not(es, newer)
    if why: return {"error": why}, 409
    if unit.startswith("a:"): return _put_back_account(unit, es[0], newer)
    ops = putback.reverse(es)
    depts = head_depts() if is_head() else None
    def check(spec, o):
        sentence = putback.changed_since(spec, es) or putback.band_clash(spec, o)
        if sentence or not is_head(): return sentence
        refused = sync.head_split(spec, o, depts)[1]
        return refused[0][1] if refused else None
    tag = {"putback": unit, "putback_of": es[0].get("as"), "putback_ts": es[0].get("ts")}
    if isinstance(es[0].get("personal"), str) and es[0]["personal"]: tag["personal"] = ("" if es[0]["personal"].startswith("Put back: ") else "Put back: ") + es[0]["personal"]    # a Personal Time save: its put back is one History line too (said once, also for a put back of a put back)
    told = {}
    try: store.apply_changes(ops, "history", check=check, since=v0, by=by(), tag=tag, told=told)
    except store.Replaced: return {"error": REPLACED_MEANWHILE}, 409
    except store.Refused as x: return {"error": str(x)}, 409
    except LookupError: return {"error": "There is no saved setup to change yet."}, 409
    said = _follow_students(told)    # the published timetable follows a put back too
    if said and "error" in said:
        return {"done": True, "text": "Put back. The published timetable was not updated: press Update the published timetable on the Students step."}
    return {"done": True, "text": "Put back."}

ONLY_ADMIN = "Only an admin can open this page."

@app.get("/admin")
@need("admin", "committee")
def admin_page():
    """the admin page for an admin. The committee without the Admin extra (the committee code on deploy day, or a
    committee member) is sent to "Make the first admin" while no admin can sign in, and is told the page is an admin's
    once one can"""
    move_relief_lists()
    if not has("admin"):
        if not people.usable_admins(people.load()): return redirect("/admin/first")
        return page("Admin", f"<main class='login'><h1>Admin</h1><p class='muted'>{esc(ONLY_ADMIN)}</p><p><a href='/'>Back</a></p></main>"), 403
    if not accounts_on(): return page("Admin", f"<main class='login'><h1>Admin</h1><p class='muted'>{esc(NO_ACCOUNTS)}</p></main>"), 403
    return app.send_static_file("admin.html")

def _hub_page(msg=""):
    data, pub = people.load(), store.published()
    staff = people.staff(pub, data)
    free = [p["name"] for p in staff if not people.record(data, p["name"])["hub"]]
    rows = []
    for sub, w in sorted(data["hub_waiting"].items(), key=lambda kv: -kv[1].get("at", 0)):
        opts = "".join(f'<option value="{esc(n)}"{" selected" if hub_signin.same_name(n, w.get("name")) else ""}>{esc(n)}</option>' for n in free)
        rows.append(f"""<form method="post" action="/admin/hub" class="row"><input type="hidden" name="sub" value="{esc(sub)}">
<p><b>{esc(w.get("name") or "")}</b> <span class="muted small">hub username {esc(w.get("username") or "none")}</span></p>
<label>Is this person here <select name="name" required><option value="">Choose</option>{opts}</select></label>
<button type="submit" name="do" value="link">Link</button> <button type="submit" name="do" value="forget" formnovalidate>Not ours</button></form>""")
    linked = [p["name"] for p in staff if people.record(data, p["name"])["hub"]]
    done = "".join(f"""<form method="post" action="/admin/hub" class="row"><input type="hidden" name="name" value="{esc(n)}">
<p>{esc(n)} <button type="submit" name="do" value="unlink">Unlink</button></p></form>""" for n in linked)
    off = "" if hub_signin.on() else "<p class='err'>Hub sign-in is off: set HUB_API_URL in Railway variables to the hub API's address.</p>"
    body = f"""<main class="login"><p class="small"><a class="back" href="/admin">&larr; Admin</a></p><h1>Hub sign-in</h1>
<p class="muted">Staff who open this app from the school's hub are signed in as the person their hub account is linked to. A link is made when
they sign in here once with their password after coming from the hub, or by you below. Check the name before linking: a linked hub account
opens everything that person's password opens.</p>{off}{f"<p class='err'>{esc(msg)}</p>" if msg else ""}
<h2>Waiting to be linked</h2>{"".join(rows) or "<p class='muted'>Nobody is waiting. A person appears here after they open this app from the hub.</p>"}
<h2>Linked</h2>{done or "<p class='muted'>Nobody is linked yet.</p>"}
<h2>Link many at once</h2><p class="muted">One person a line: the hub's user id, a tab or a comma, then the person's name as it is here.
A line whose name is not on the staff list, or whose hub account or person is already linked to another, is left out and listed.</p>
<form method="post" action="/admin/hub"><textarea name="pairs" rows="6" style="width:100%" spellcheck="false" required></textarea>
<p><button type="submit" name="do" value="many">Link these</button></p></form></main>"""
    return page("Hub sign-in", body)

@app.get("/admin/hub")
@need("admin")
def admin_hub():
    return _hub_page()

@app.post("/admin/hub")
@need("admin")
def admin_hub_change():
    """link a waiting hub user to a person, forget one who is not the school's, or take a link away (which signs the person out)"""
    do, sub, name = (str(request.form.get(k) or "") for k in ("do", "sub", "name"))
    if do == "forget" and sub:
        try: people.update(lambda d: d["hub_waiting"].pop(sub, None))
        except people.Unreadable: return _hub_page(people.UNREADABLE), 503
        return redirect("/admin/hub")
    data = people.load()
    if do == "many":
        wanted, bad = hub_signin.pairs(request.form.get("pairs"))
        if not wanted: return _hub_page("No line could be read. Each line is the hub's user id, a comma, then the name."), 400
        staff = {p["name"] for p in people.staff(store.published(), data)}
        try: made, same, no = people.update(lambda d: hub_signin.link_many(d, people.record, staff, wanted))
        except people.Unreadable: return _hub_page(people.UNREADABLE), 503
        for n in made: _account_entry("hub-link", [n], [], f"{n}: linked to a hub account")
        said = [f"Linked {len(made)}."] + ([f"Already linked: {len(same)}."] if same else []) + [f"Left out: {n} ({why})." for n, why in no] + [f"Not read: {x}." for x in bad]
        return _hub_page(" ".join(said))
    if not any(p["name"] == name for p in people.staff(store.published(), data)): return _hub_page("Choose a person."), 400
    if do == "link" and sub in data["hub_waiting"]:
        try: made = people.update(lambda d: sub in d["hub_waiting"] and hub_signin.link(d, people.record, name, sub))
        except people.Unreadable: return _hub_page(people.UNREADABLE), 503
        if not made: return _hub_page(HUB_TAKEN), 409
        _account_entry("hub-link", [name], [], f"{name}: linked to a hub account")
        return redirect("/admin/hub")
    if do == "unlink":
        try: gone = people.update(lambda d: hub_signin.unlink(d, name))
        except people.Unreadable: return _hub_page(people.UNREADABLE), 503
        if gone:
            if (who() or {}).get("name") == name: session["n"] = people.record(people.load(), name)["n"]   # the admin's own session stays
            _account_entry("hub-link", [name], [], f"{name}: hub account unlinked")
        return redirect("/admin/hub")
    return _hub_page("That did not work. Try again."), 400

@app.get("/api/admin/people")
@need("admin")
def admin_people():
    """the staff list with its hints and, once, what moved from relief's and exams' own lists"""
    stop = _admin_off()
    if stop: return stop
    move_relief_lists()
    pub, data = store.published(), people.load()
    last = _last_officers(pub, data)
    ps = [_with_gives(p, data, last) for p in people.staff(pub, data)]
    group, heads = {p["name"]: p["group"] for p in ps}, []
    spec = store.setup_record()["spec"]   # step 4 of the setup being edited; the published one's while no setup is saved
    rows = spec.get("teachers") if isinstance(spec, dict) else (((pub or {}).get("model") or {}).get("setup") or {}).get("teachers")
    for x in rows if isinstance(rows, list) else []:
        if not isinstance(x, dict): continue
        n = str(x.get("name") or "").strip()
        if str(x.get("role") or "").strip().upper() in ("HOD", "SH") and group.get(n) == "teacher" and n not in heads: heads.append(n)
    no_dept = [p["name"] for p in ps if p["group"] in people.HEADS and not people.record(data, p["name"])["depts"]]   # they change no rows (R8)
    return jsonify(people=ps, departments=school_depts(), groups=[[k, people.LABELS[k]] for k in people.GROUPS],
                   committees=[[k, label] for k, label in people.COMMITTEES], categories=[[k, label] for k, label in people.CATEGORIES], hints=dict(heads_on_step4=heads, no_google=[], heads_no_dept=no_dept), moved=data["moved"] if isinstance(data["moved"], list) else [],
                   me=who()["name"])

@app.post("/api/admin/person")
@need("admin")
def admin_person():
    """change one person, or add one by name (added: true) -> their staff item"""
    stop = _admin_off()
    if stop: return stop
    me, by_, pub, today = who()["name"], by(), store.published(), rights_table.school_today()   # by_ before: their own change may end this session
    try:
        b = _body()
        if not isinstance(b.get("name"), str): raise Refused(UNREAD_CHANGE)
        adding = b.get("added") is True
        name = b["name"].strip() if adding else b["name"]
        if adding and _name_problem(name): raise Refused(_name_problem(name))
        want = _wanted(b, today)
        def change(d):
            item = next((p for p in people.staff(pub, d) if p["name"] == name), None)
            if adding and item: raise Refused((ON_STAFF if item["staff_only"] else ON_TIMETABLE).format(name))
            if not adding and item is None: raise Refused(NOT_STAFF.format(name))
            if want.get("username") and _taken(d, want["username"], name): raise Refused(TAKEN)
            if want.get("ro") == name: raise Refused(OWN_OFFICER)
            if want.get("ro") and not any(p["name"] == want["ro"] and not p["off"] for p in people.staff(pub, d)): raise Refused(NOT_OFFICER)
            before = people.usable_admins(d)
            out = _change(d, name, item, want)
            if out: _whole(d, [name], before)
            return out
        out = _update_as(me, change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    if out: _account_entry(_what(out), [name], out, f"{name}: " + "; ".join(_said(c) for c in out), by_=by_)
    return jsonify(_admin_item(pub, people.load(), name))

def _remove_refusal(d, pub, me, name):
    """why name cannot be removed, checked in order on the records d (Refused), else their staff item"""
    item = next((p for p in people.staff(pub, d) if p["name"] == name), None)
    if item is None: raise Refused(NOT_STAFF.format(name))
    if not item["staff_only"]: raise Refused(REMOVE_ON_TIMETABLE.format(name))
    if name == me: raise Refused(REMOVE_SELF)
    if not [n for n in people.usable_admins(d) if n != name]: raise Refused(LAST_ADMIN.format(name))   # a guard: the admin doing it stays
    return item

@app.post("/api/admin/remove")
@need("admin")
def admin_remove():
    """remove a person who is not on the published timetable (added by name, or a record left after they left it): their
    Telegram chat and link codes go first, then their record goes and `removed[name]` becomes their n + 1 in one update, so every
    session of theirs ends and none comes back, even once they are added again; the chat and codes are dropped once more after
    the write. What they changed stays in the History"""
    stop = _admin_off()
    if stop: return stop
    me, by_, pub = who()["name"], by(), store.published()
    try:
        b = _body()
        name = b.get("name")
        if not isinstance(name, str): raise Refused(UNREAD_CHANGE)
        if not people.readable(): raise people.Unreadable(people.UNREADABLE)
        _remove_refusal(people.load(), pub, me, name)
        try: relief_links.forget(name)   # their Telegram chat and link codes
        except Exception as e:
            print(f"WARNING: a Telegram chat could not be unlinked ({type(e).__name__})", file=sys.stderr, flush=True)
            return {"error": REMOVE_UNLINK}, 503
        def change(d):
            item = _remove_refusal(d, store.published(), me, name)   # again, on the records and the timetable as they are now
            r = people.record(d, name)
            was = dict(role=people.LABELS.get(item["group"], item["group"]), timetable=r["extras"]["timetable"], relief=r["extras"]["relief"],
                       exams=r["extras"]["exams"], events=r["extras"]["events"], admin=r["extras"]["admin"], options=r["extras"]["options"], depts=list(r["depts"]), username=r["username"], note=r["note"], off=r["off"])
            d["people"].pop(name, None)
            d["removed"][name] = r["n"] + 1
            return was
        was = _update_as(me, change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    try: relief_links.forget(name)   # again: a link or a code made since the first one goes too (the removal stands either way)
    except Exception as e: print(f"WARNING: a Telegram chat could not be unlinked after a removal ({type(e).__name__})", file=sys.stderr, flush=True)
    _account_entry("remove", [name], [dict(name=name, field="removed", was=was, now=None)], f"Removed {name}", by_=by_)
    return jsonify(done=True, text=REMOVED.format(name))

# ---- a renamed teacher (step 4 keeps the old name in earlier_names): the publish asks whether it is the same person
RENAME_JOINED = "{new} (was {old}): their account followed."
RENAME_TG_TOO = " Their Telegram link followed too."
RENAME_REMOVED = "{old}'s account is removed: {new} starts fresh."
RENAME_TG_MOVED = "{new} (was {old}): their Telegram link followed."
RENAME_TG_GONE = "{old}'s Telegram link is removed: {new} starts fresh."
RENAME_SLIP = " They need a new code slip."
RENAME_FAILED = "{new} (was {old}): could not be finished. Tell whoever looks after the app."
RENAME_NOT_ON = "{new} (was {old}): not on the timetable just published, so nothing was changed."
RENAME_TG_KEPT = "{new} (was {old}): {new} keeps their own Telegram link; {old}'s is removed."
RENAME_TG_NONE = "{new} (was {old}): there was no Telegram link to move."
RENAME_TG_FOLLOWED = " Their Telegram link followed."
RENAMES_UNFINISHED = "The new names could not be finished. Tell whoever looks after the app."

def _pub_names(pub):
    """the names of the teacher rows of a published timetable, stripped (as relief/people.py reads them)"""
    rows = (((pub or {}).get("model") or {}).get("setup") or {}).get("teachers") or []
    return {str(t.get("name") or "").strip() for t in rows if isinstance(t, dict)} - {""}

def _rename_in_views(was, pub, choices):
    """after a publish: each renamed teacher (renames.moves; was: the names published before) takes the new name in everyone's
    saved views, and stays the reporting officer of their people. The accounts file is written only when a view or an officer has an
    old name. Never a failed publish"""
    try:
        moves = renames.moves(was, pub["model"].get("setup"), choices)
        def go(d): return [saved_views.rename(d, moves), people.rename_ro(d, moves)]
        if not moves or (people.readable() and not any(go(people.load()))): return   # tried on a copy read for this
        people.update(go)
    except Exception as e: print(f"WARNING: the new names could not be put into saved views after a publish ({type(e).__name__})", file=sys.stderr, flush=True)

def _rename_in_heads(was, pub, choices):
    """after a publish: a renamed teacher who is one of a department's two heads (Relief settings) stays one, and the absences with no relief go with the name. Never a failed publish"""
    try:
        moves = renames.moves(was, pub["model"].get("setup"), choices)
        if moves: relief_settings.rename_heads(moves); relief_away.rename(moves); relief_mail.rename(moves)
    except Exception as e: print(f"WARNING: the new names could not be put into the relief heads after a publish ({type(e).__name__})", file=sys.stderr, flush=True)

def _rename_pairs():
    """renames.pairs for the setup as it is now against the timetable published now, for the person signed in; [] when
    nothing is published, accounts are off or the accounts file cannot be read"""
    pub = store.published()
    if not pub or not accounts_on(): return []
    data, ok = people._read()
    if not ok: return []
    try: linked = set(relief_links.linked())
    except Exception as e:
        print(f"WARNING: the Telegram links could not be read for a rename ({type(e).__name__})", file=sys.stderr, flush=True); linked = set()
    spec, _ = store.load_setup()
    p = who()
    return renames.pairs(_pub_names(pub), spec, data, linked, me=p["name"] if p else None)

def _renames_shown(pairs):
    """the pairs as the page gets them: an account's details (who is the last admin, whether the new name has a sign-in of their
    own, why the join is not offered) for admins only"""
    if has("admin"): return [dict(p, needs_admin=False) for p in pairs]
    return [dict(p, has=(["an account"] if p["account"] else []) + (["Telegram"] if p["telegram"] else []), needs_admin=p["account"],
                 no_remove=p["no_remove"] if p["no_remove"] == renames.OWN else None, joins=None, no_join=None) for p in pairs]

def _nothing_left(old):
    """old has nothing to keep any more (no stored record, no Telegram link): a pair settled meanwhile. False when it cannot be told"""
    data, ok = people._read()
    if not ok or old in data["people"]: return False
    try: return old not in set(relief_links.linked())
    except Exception: return False

def _apply_renames(pairs, choices, pub_after):
    """after a publish that went through: each pair whose new name is on the timetable just published (and its old name is
    not) gets its choice, in order -> one sentence a pair. A pair whose old name has nothing left is skipped without a word;
    one not on the timetable just published says so. A pair that fails is logged and said, and the others go on; a failure
    before the pairs is one line, never a failed publish"""
    try:
        p = who()
        me, by_ = (p["name"] if p else None), by()
        on = {x["name"] for x in relief_people.people(pub_after, [])}
    except Exception:
        print("WARNING: the renamed teachers could not be worked through after a publish", file=sys.stderr, flush=True); traceback.print_exc()
        return [RENAMES_UNFINISHED]
    lines = []
    for pr in pairs:
        old, new = pr["old"], pr["new"]
        try:
            if _nothing_left(old): continue
            if new not in on or old in on: lines.append(RENAME_NOT_ON.format(old=old, new=new)); continue
            lines.append(_apply_rename(pr, choices[(old, new)], me, by_) + RENAME_SLIP)
        except (Refused, people.Unreadable, ValueError) as e:
            print(f"WARNING: a renamed teacher's account or Telegram link could not be finished ({type(e).__name__})", file=sys.stderr, flush=True)
            lines.append(RENAME_FAILED.format(old=old, new=new))
        except Exception as e:
            print(f"WARNING: a renamed teacher's account or Telegram link could not be finished ({type(e).__name__})", file=sys.stderr, flush=True)
            traceback.print_exc()
            lines.append(RENAME_FAILED.format(old=old, new=new))
    return lines

def _rename_drop(me, old):
    """people.drop inside an update, refused again on the records as they are now (one's own account, the last admin)"""
    def change(d):
        if old == me: raise Refused(renames.OWN)
        if people.usable_admins(d) == [old]: raise Refused(renames.LAST_ADMIN.format(old))
        return people.drop(d, old)
    return _update_as(me, change)

def _apply_rename(pr, choice, me, by_):
    """one pair's choice -> its sentence (without the code slip's)"""
    old, new, say = pr["old"], pr["new"], dict(old=pr["old"], new=pr["new"])
    if choice == "same":
        moved = relief_links.move(old, new)
        if not pr["account"]:
            return {"moved": RENAME_TG_MOVED, "kept": RENAME_TG_KEPT}.get(moved, RENAME_TG_NONE).format(**say)
        if not pr["joins"]:
            was = _rename_drop(me, old)
            _account_entry("remove", [old], [dict(name=old, field="removed", was=was, now=None)], f"Removed {old}: {new} took over their timetable", by_=by_)
            return RENAME_REMOVED.format(**say) + (RENAME_TG_FOLLOWED if moved == "moved" else "")
        held = session.get("n", 0)
        def change(d):
            n0, could = people.record(d, old)["n"], bool(people.usable_admins(d))
            out = people.join(d, old, new)
            if could and not people.usable_admins(d): raise Refused(renames.NO_JOIN.format(new=new))   # nothing is written
            return out, (people.record(d, new)["n"] if me == old and n0 == held else None)
        changes, keep = _update_as(me, change)
        if keep is not None: session["who"], session["n"] = new, keep   # the publisher was the old name: still signed in, as the new name
        _account_entry("rename", [old, new], [dict(name=new, field="renamed", was=old, now=new)] + changes,
                       f"{old} is now {new}: their account followed", by_=by_)
        return RENAME_JOINED.format(**say) + (RENAME_TG_TOO if moved == "moved" else "")
    relief_links.forget(old)
    if not pr["account"]: return RENAME_TG_GONE.format(**say)
    was = _rename_drop(me, old)
    _account_entry("remove", [old], [dict(name=old, field="removed", was=was, now=None)], f"Removed {old}: {new} took over their timetable", by_=by_)
    return RENAME_REMOVED.format(**say)

@app.post("/api/admin/bulk")
@need("admin")
def admin_bulk():
    """one change for several people: the preview's lines, then (preview: false) all of it or none of it"""
    stop = _admin_off()
    if stop: return stop
    me, by_, pub, today = who()["name"], by(), store.published(), rights_table.school_today()
    try:
        b = _body()
        if b.get("preview", True) is not False:   # only an explicit preview: false changes anything
            if not people.readable(): raise people.Unreadable(people.UNREADABLE)
            return jsonify(lines=_bulk(people.load(), pub, b, today)["lines"], applied=False)
        got = _update_as(me, lambda d: _bulk(d, pub, b, today))
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    if got["touched"]: _account_entry(got["what"], got["touched"], got["changes"], got["text"], by_=by_)
    return jsonify(lines=got["lines"], applied=bool(got["touched"]))

@app.post("/api/admin/reset")
@need("admin")
def admin_reset():
    """a one-time password (and the username, when given): the answer is the only place it ever appears"""
    stop = _admin_off()
    if stop: return stop
    me, by_, pub = who()["name"], by(), store.published()
    try:
        b = _body()
        name = b.get("name")
        if not isinstance(name, str): raise Refused(UNREAD_CHANGE)
        given = _username(b.get("username"))
        if not any(p["name"] == name for p in people.staff(pub)): raise Refused(NOT_STAFF.format(name))
        once = passwords.one_time(); h = passwords.hash_pw(once)
        def change(d):
            if not any(p["name"] == name for p in people.staff(pub, d)): raise Refused(NOT_STAFF.format(name))
            r = people.record(d, name)
            u = given or r["username"]
            if not u: raise Refused(NO_USERNAME)
            if _taken(d, u, name): raise Refused(TAKEN)
            out = [dict(name=name, field="username", was=r["username"], now=u)] if u != r["username"] else []
            r.update(username=u, pw=h, must_change=True, n=r["n"] + 1)
            d["people"][name] = r
            return out, u
        out, u = _update_as(me, change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    lockout.clear(u)
    _account_entry("reset", [name], out, f"{name}: a new one-time password" + (f"; username {u}" if out else ""), by_=by_)
    r = jsonify(once=once); r.headers["Cache-Control"] = "no-store"
    return r

NO_SLIPS = "Everyone has chosen their own password: there is no slip to print."
SLIPS_AT_ONCE = "Print slips for at most 200 people at a time."
SLIPS_STALE = "Someone ticked has just chosen their own password. Look at the list again before printing."
SLIPS_FAILED = "The slips could not be made, so nothing was changed."
SELF_SLIP = "You cannot print a slip for yourself. Change your own password with Change password instead."

class _Stale(Refused):
    """the list the admin looked at is out of date: refused with 409"""

def _slip_plan(pub, d, names):
    """who gets a slip, in the listing's order -> (the people [{name, depts, kind}], the preview's lines); kind is
    "none" (no password yet), "temp" (an admin's temporary one, not yet used) or "chosen" (their own, ticked by name)"""
    staff = {p["name"]: p for p in people.staff(pub, d)}
    order = {p["name"]: i for i, p in enumerate(people.listing(pub, d))}
    kind = lambda n: (lambda r: "none" if not r["pw"] else "temp" if r["must_change"] else "chosen")(people.record(d, n))
    off, chosen_skipped = [], 0
    if names is None:
        picked = []
        for n in staff:
            if staff[n]["off"]: continue
            if kind(n) == "chosen": chosen_skipped += 1
            else: picked.append(n)
    else:
        picked = []
        for n in dict.fromkeys(names):
            if n not in staff: raise Refused(NOT_STAFF.format(n))
            (off if staff[n]["off"] else picked).append(n)
    picked.sort(key=lambda n: order.get(n, len(order)))
    todo = [dict(name=n, depts=list(staff[n]["depts"]), kind=kind(n)) for n in picked]
    none, temp = [t for t in todo if t["kind"] == "none"], [t for t in todo if t["kind"] == "temp"]
    lines = []
    if none: lines.append(f"{len(none)} staff have no account yet: each gets a username made from their name and a temporary password." if len(none) > 1 else "1 staff has no account yet: they get a username made from their name and a temporary password.")
    if temp:
        who = ", ".join(t["name"] for t in temp)
        lines.append(f"{len(temp)} have a temporary password from an admin that they have not used yet ({who}): each gets a new one on their slip." if len(temp) > 1
                     else f"1 has a temporary password from an admin that they have not used yet ({who}): they get a new one on this slip.")
    lines += [f"{t['name']} has chosen a password: their slip gives a new temporary one and their old password stops working." for t in todo if t["kind"] == "chosen"]
    if chosen_skipped: lines.append(f"{chosen_skipped} already chose their own password: no slip.")
    lines += [f"{n} is switched off: no slip." for n in off]
    return todo, (lines if todo or (names is not None and lines) else [NO_SLIPS])

@app.post("/api/admin/staff-slips")
@need("admin")
def admin_staff_slips():
    """preview who would get a slip, or make the accounts and answer with the slips (a PDF and a CSV): the temporary
    passwords exist only in that answer"""
    stop = _admin_off()
    if stop: return stop
    me, by_, pub = who()["name"], by(), store.published()
    try:
        b = _body()
        names, preview = b.get("names"), b.get("preview")
        if names is not None and not (isinstance(names, list) and all(isinstance(n, str) for n in names)): raise Refused(UNREAD_CHANGE)
        if not isinstance(preview, bool): raise Refused(UNREAD_CHANGE)
        if names is not None and len(names) > 200: raise Refused(SLIPS_AT_ONCE)
        if names is not None and me in names: raise Refused(SELF_SLIP)   # a failed save would leave them only the recovery code
        if not people.readable(): raise people.Unreadable(people.UNREADABLE)
        todo, lines = _slip_plan(pub, people.load(), names)
        if preview: return jsonify(lines=lines, count=len(todo), chosen=[t["name"] for t in todo if t["kind"] == "chosen"])
        if not todo: raise Refused(NO_SLIPS)
        sent = b.get("chosen", [])
        if not (isinstance(sent, list) and all(isinstance(n, str) for n in sent)): raise Refused(UNREAD_CHANGE)
        school, url = school_name(), request.host_url.rstrip("/") + "/login/password"   # works before and after the switch
        once = {t["name"]: passwords.one_time() for t in todo}
        hashed = {n: passwords.hash_pw(v) for n, v in once.items()}
        def change(d):
            got, _ = _slip_plan(pub, d, names)
            if any(t["name"] not in hashed for t in got): raise Refused(UNREAD_CHANGE)
            if names is not None and any(t["kind"] == "chosen" and t["name"] not in sent for t in got): raise _Stale(SLIPS_STALE)
            taken = {str(r.get("username") or "").lower() for r in d["people"].values() if isinstance(r, dict)}
            rows, changes = [], []
            for t in got:
                r = people.record(d, t["name"]); u = r["username"]
                if not u:
                    u = account_slips.make_username(t["name"], t["depts"], taken); taken.add(u)
                    changes.append(dict(name=t["name"], field="username", was="", now=u))
                r.update(username=u, pw=hashed[t["name"]], must_change=True, n=r["n"] + (1 if t["kind"] == "chosen" else 0))
                d["people"][t["name"]] = r
                rows.append(dict(name=t["name"], depts=t["depts"], username=u, password=once[t["name"]], kind=t["kind"]))
            buf = io.BytesIO()   # made before the file is written: if it fails, nothing is changed
            account_slips.slips_pdf(school, rows, url, buf)
            return rows, changes, base64.b64encode(buf.getvalue()).decode("ascii"), account_slips.slips_csv(rows)
        rows, changes, pdf, csv_text = _update_as(me, change)
    except _Stale as e: return {"error": str(e)}, 409
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    except Exception as e:
        print(f"WARNING: sign-in slips could not be made ({type(e).__name__})", file=sys.stderr, flush=True)
        return {"error": SLIPS_FAILED}, 500
    for r in rows: lockout.clear(r["username"])
    new, chosen = sum(r["kind"] == "none" for r in rows), sum(r["kind"] == "chosen" for r in rows)
    text = f"Printed sign-in slips for {len(rows)} staff: {new} new account{'' if new == 1 else 's'}" + (f"; {chosen} had chosen a password" if chosen else "")
    _account_entry("slips", [r["name"] for r in rows], changes, text, by_=by_)
    r = jsonify(pdf=pdf, csv=csv_text, count=len(rows))
    r.headers["Cache-Control"] = "no-store"
    return r

@app.get("/api/admin/ways")
@need("admin")
def admin_ways():
    stop = _admin_off()
    return stop or jsonify(_ways())

@app.post("/api/admin/shared-off")
@need("admin")
def admin_shared_off():
    """turn a shared code off (its open sessions end at their next request) or on again -> the ways in"""
    stop = _admin_off()
    if stop: return stop
    by_ = by()
    try:
        b = _body()
        r, off = b.get("code"), b.get("off")
        if r not in people.SHARED: raise Refused(PICK_SHARED)
        if not isinstance(off, bool): raise Refused(UNREAD_CHANGE)
        at = time.time()
        def change(d):
            was = d["ways"]["off"].get(r)
            d["ways"]["off"][r] = now = (was if was is not None else at) if off else None
            return was, now
        was, now = people.update(change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    if (was is None) != (now is None):
        label = SHARED_AS[r]
        _account_entry("shared-off", [], [dict(name=label, field="off", was=was, now=now)],
                       f"Turned {'off' if off else 'on'} the {label[0].lower() + label[1:]}", by_=by_, shared=r)
    return jsonify(_ways())

@app.post("/api/admin/staff-codes")
@need("admin")
def admin_staff_codes():
    """turn the staff's personal codes off (open code sessions of staff end at their next request) or on again -> the ways in"""
    stop = _admin_off()
    if stop: return stop
    by_ = by()
    try:
        off = _body().get("off")
        if not isinstance(off, bool): raise Refused(UNREAD_CHANGE)
        at = time.time()
        def change(d):
            was = d["ways"]["staff_off"]
            d["ways"]["staff_off"] = now = (was if was is not None else at) if off else None
            return was, now
        was, now = people.update(change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    if (was is None) != (now is None):
        _account_entry("staff-codes", [], [dict(name="Staff codes", field="off", was=was, now=now)],
                       "Staff codes turned off" if off else "Staff codes turned on", by_=by_)
    return jsonify(_ways())

@app.post("/api/admin/teachers-whole")
@need("admin")
def admin_teachers_whole():
    """give every teacher the whole published timetable once staff codes are off, or take it back -> the ways in"""
    stop = _admin_off()
    if stop: return stop
    by_ = by()
    try:
        on = _body().get("on")
        if not isinstance(on, bool): raise Refused(UNREAD_CHANGE)
        at = time.time()
        def change(d):
            was = d["ways"]["teachers_whole"]
            d["ways"]["teachers_whole"] = now = (was if was is not None else at) if on else None
            return was, now
        was, now = people.update(change)
    except Refused as e: return {"error": str(e)}, 400
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    if (was is None) != (now is None):
        _account_entry("teachers-whole", [], [dict(name="Teachers see the whole timetable", field="on", was=was, now=now)],
                       f"Teachers see the whole timetable: turned {'on' if on else 'off'}", by_=by_)
    return jsonify(_ways())

@app.get("/api/admin/student-note")
@need("admin")
def admin_student_note():
    stop = _admin_off()
    return stop or jsonify(text=store.student_note(), most=store.NOTE_MOST)

@app.post("/api/admin/student-note")
@need("admin")
def admin_student_note_save():
    """the note under class and student timetables; no words = no note. The pages have it at once, the files to download are made again"""
    stop = _admin_off()
    if stop: return stop
    by_, was = by(), store.student_note()
    try:
        text = _body().get("text")
        if not isinstance(text, str): raise Refused(UNREAD_CHANGE)
        now = store.save_student_note(text)
    except (Refused, ValueError) as e: return {"error": str(e)}, 400
    except OSError as e:
        print(f"WARNING: the note under students' timetables could not be saved ({type(e).__name__})", file=sys.stderr, flush=True)
        return {"error": NOTE_UNSAVED}, 500
    if now != was:
        _account_entry("student-note", [], [dict(name="Note under students' timetables", field="text", was=was, now=now)],
                       "Changed the note under students' timetables" if now else "Removed the note under students' timetables", by_=by_)
        if store.published(): students.schedule_files()
    return jsonify(text=now, most=store.NOTE_MOST)

@app.get("/api/admin/students")
@need("admin")
def admin_students():
    stop = _admin_off()
    if stop: return stop
    pub = store.published()
    return jsonify([{"id": s.get("id"), "class": s.get("cls")} for s in ((pub or {}).get("model") or {}).get("students") or []])   # IDs only: the page asks /api/student-names for names, once

def _names_card(status):
    """the Admin card's answer: the counts and the fixed error sentence of student_names.status(), when the last read was (also as seconds, for the browser's own
    clock) and what the one-off clean did (relative paths only). Never the hub's address, the key or a name"""
    try: ts = time.mktime(time.strptime(status["read_at"], "%Y-%m-%d %H:%M")) if status.get("read_at") else None
    except (TypeError, ValueError, OverflowError): ts = None
    m = names_clean.report()
    clean = None
    if isinstance(m, dict) and m.get("state") in ("running", "listing", "done"):
        n = m.get("changed")
        clean = dict(state=m["state"], at=str(m.get("at") or ""), changed=n if isinstance(n, int) and not isinstance(n, bool) else 0,
                     left=[x for x in m.get("left") or [] if isinstance(x, str)] if isinstance(m.get("left"), list) else [], listed=m.get("listed") is not False)
    return _no_store(jsonify(dict(status, read_at_ts=ts, clean=clean)))

def _published_student_ids():
    pub = store.published()
    return {str(s.get("id") or "").strip() for s in ((pub or {}).get("model") or {}).get("students") or []} - {""}

@app.get("/api/admin/student-names")
@need("admin")
def admin_student_names():
    """the Admin page's Student names card: whether names are being read, what is wrong when not, and what the one-off clean did. Looking starts a first read"""
    stop = _admin_off()
    if stop: return stop
    student_names.get()   # status() only reads what is there: a first visit starts the read (and waits for it, at most a few seconds)
    return _names_card(student_names.status(_published_student_ids()))

@app.post("/api/admin/student-names/read")
@need("admin")
def admin_student_names_read():
    """the button Read again now: read from the hub now (bounded) -> the same answer"""
    stop = _admin_off()
    if stop: return stop
    student_names.refresh()
    return _names_card(student_names.status(_published_student_ids()))

ONLY_NAMES = "Only the timetable committee, a head or an admin can see student names here."
NAMES_FOR = ("setup", "admin")

@app.get("/api/student-names")
@need("setup", "admin")
def api_student_names():
    """{names: {Student ID: name}, ready}: the names of the students the caller could already see listed on a page, read from the hub as it is asked and
    never kept. ?for=setup: the saved setup's students (the setup right); ?for=admin: the published students (the admin right); neither: the lists of
    every right the caller holds. Never every name in the hub: it may hold people who are not on the site. The guard turns away anyone with neither right (signed out,
    a teacher, a student) as it does on every route: 401 "Please sign in again."; a ?for= the caller lacks the right for is 403"""
    want = request.args.get("for")
    if want is not None and want not in NAMES_FOR: return {"error": "Ask for the setup list or the admin list."}, 400
    kinds = [k for k in NAMES_FOR if want in (None, k) and has(k)]
    if not kinds: return {"error": ONLY_NAMES}, 403
    ids = set()
    if "setup" in kinds:
        spec, _ = store.load_setup()
        ids |= {str(s.get("id") or "").strip() for s in (spec or {}).get("students") or [] if isinstance(s, dict)}
    if "admin" in kinds:
        pub = store.published()
        ids |= {str(s.get("id") or "").strip() for s in ((pub or {}).get("model") or {}).get("students") or []}
    ids.discard("")
    names = student_names.as_dict(ids)
    return _no_store(jsonify(names=names, ready=student_names.ready()))

def _first_page(msg="", form=True, name="", username=""):
    f = ""
    if form:
        opts = "".join(f'<option value="{esc(p["name"])}"></option>' for p in people.staff(store.published()))
        f = f"""<p>No one is an admin yet. Make yourself the first: you then sign in with this username and password, and give everyone else their access on the admin page.</p>
<form method="post" action="/admin/first"><label for="name">Your name (pick it from the list, or type it)</label>
<input id="name" name="name" class="plain" list="staff" value="{esc(name)}" autocomplete="off" required><datalist id="staff">{opts}</datalist>
<label for="username">Username (for example daniel.wong)</label><input id="username" name="username" class="plain" value="{esc(username)}" autocapitalize="none" spellcheck="false" autocomplete="username" required>
{_field("new", "Password (at least 10 characters)", auto="new-password")}{_field("again", "Password again", auto="new-password")}
<button type="submit">Make me the first admin</button></form>"""
    return _form_page(FIRST_ADMIN, f, msg, back=("/", "Committee page"))

@app.route("/admin/first", methods=["GET", "POST"])
@need("committee")
def admin_first():
    """while no admin can sign in: whoever holds the committee's rights makes themselves the first admin, with a password,
    and is signed in as them. Once an admin who can sign in exists this page is not there"""
    if not people.readable(): return _first_page(ACCOUNTS_UNREADABLE, form=False), 503
    if people.usable_admins(people.load()): abort(404)
    if not accounts_on(): return _first_page(NO_ACCOUNTS, form=False), 403
    if request.method == "GET": return _first_page()
    name, typed = (str(request.form.get(k) or "").strip() for k in ("name", "username"))
    new, again = (str(request.form.get(k) or "") for k in ("new", "again"))
    pub = store.published()
    def back(msg): return _first_page(msg, name=name, username=typed), 400
    if not any(p["name"] == name for p in people.staff(pub)) and _name_problem(name): return back(_name_problem(name))
    try: u = _username(typed)
    except Refused as e: return back(str(e))
    if not u: return back(BAD_USERNAME)
    why = passwords.problem(new, u, name)
    if why: return back(why)
    if new != again: return back(NOT_SAME)
    h, by_, me = passwords.hash_pw(new), by(), (who() or {}).get("name")
    def change(d):
        if people.usable_admins(d): return None                   # someone was quicker
        if _taken(d, u, name): raise Refused(TAKEN)
        if people.record(d, name)["pw"] and name != me: raise Refused(HAS_PASSWORD.format(name))   # no one else's password is replaced
        item = next((p for p in people.staff(pub, d) if p["name"] == name), None)
        out = _change(d, name, item, dict(timetable=True, admin=True, username=u, off=False))   # their role stays as it is
        r = people.record(d, name)
        r.update(pw=h, must_change=False, n=r["n"] + 1)
        d["people"][name] = r
        return out, r["n"]
    try: got = people.update(change)
    except Refused as e: return back(str(e))
    except people.Unreadable: return _first_page(people.UNREADABLE, form=False), 503
    if got is None: abort(404)
    out, n = got
    _account_entry("first-admin", [name], out, f"{name}: made the first admin", by_=by_)
    _start(who=name, via="password", n=n, exp=time.time() + FORTNIGHT); _note_signin(name)
    return redirect("/admin")

# ------------------------------------------------------------------------------------------------ Plan with AI (plan/)
# The chat has exactly the rights of the person typing: its Env is built in the request from a snapshot of who is asking and
# then never reads the request again (an answer runs on a thread of its own, with no request), re-reading the records at
# every step. Its saves are the exam pages' own (plan.steps' rules), recorded as "<name>, with Plan with AI"; a change by hand on
# the planner's calendar goes the same way and is recorded as "<name>".
def _plan_snapshot():
    """who is asking, as the chat's Env keeps it: the person's name (None for the shared committee code), how they signed
    in, their record's sign-in number, the password session's end, the shared code, the saved-by name and by()"""
    p = who()
    rights = _exams_rights(store.published())
    return dict(name=p["name"] if p else None, via=via(), n=p["n"] if p else None, exp=session.get("exp"), shared=shared(),
                saved_by=rights[1] if rights else None, by=by())

class AppEnv:
    """plan.steps' Env for the app (plan/steps.py's Env protocol). No method touches the request, the session, g, who(),
    has(), rights(), via() or by(): each works on a plain thread"""
    def __init__(self, snap, hand=False):
        """hand: the changes are the person's own on the calendar: the history names them alone"""
        self._snap, self.name, self.hand = dict(snap), snap["saved_by"], hand

    def may(self):
        """the person may change exams now, from the records read again (as _check and accounts/rights.py work it out on every
        request), else Refused with the exam page's sentence"""
        s, no = self._snap, plan_steps.Refused(ONLY_EXAMS)
        if s["name"] is None:
            if s["via"] != "shared" or s["shared"] != "committee" or people.load()["ways"]["off"].get("committee") is not None: raise no
            return
        if not self._rights(no) & {"exams", "committee"}: raise no

    def _rights(self, no):
        """the rights of the person who asked, from the records read again; no is raised when their sign-in would not hold now"""
        s = self._snap
        if not people.readable(): raise no
        data, pub = people.load(), store.published()
        p = people.find(s["name"], pub, data)
        if p is None:
            if s["via"] in ("password", "hub") or pub: raise no
            p = _stand_in(s["name"], data)
        if p["off"] or p["n"] != s["n"]: raise no
        if s["via"] == "password" and not (p.get("pw") and isinstance(s["exp"], (int, float)) and time.time() < s["exp"]): raise no
        if s["via"] == "hub" and not (hub_signin.on() and people.record(data, s["name"])["hub"] and isinstance(s["exp"], (int, float)) and time.time() < s["exp"]): raise no
        return rights_table.rights(p, s["via"], None)

    def pub(self): return store.published()
    def cal(self): return _exam_cal(self.pub())
    def settings(self): return exams_settings.load(self.pub())
    def people(self): return people.listing(self.pub())
    def all_saved(self): return exams_schedules.all_saved()
    def today(self): return _exams_today()
    def load(self, id): return exams_schedules.load(id)

    def _record(self, what):
        """plan.steps' record(entry): one history entry as an exam page's save writes it, by "<name>, with Plan with AI" """
        def record(entry):
            _exams_entry(what, entry["text"], entry.get("exam"), "/exams", by_=dict(self._snap["by"], **{"as": entry["by"]}))
        return record

    def create(self, kind, name, levels, classes, start, end, words):
        return plan_steps.do_create(self, kind, name, levels, classes, start, end, words, self._record("create"))
    def change(self, id, fn, words, what="edit"): return plan_steps.do_change(self, id, fn, words, self._record(what))
    def remove(self, id, rev, words): return plan_steps.do_remove(self, id, rev, words, self._record("delete"))
    def change_settings(self, fn, words): return plan_steps.do_settings(self, fn, words, self._record("settings"))

def _plan_person(name):
    """a person's talks are theirs in any browser: keyed by a keyed hash of their name, never the name itself"""
    key = app.secret_key if isinstance(app.secret_key, bytes) else str(app.secret_key).encode()
    return "p:" + hmac.new(key, name.encode(), "sha256").hexdigest()[:32]

def _plan_owner(create=False):
    """the owner of this session's talks: the person's, or the shared committee code's browser session's (its own random
    plan_sid, given at its first talk when create); None for anyone else"""
    p = who()
    if p: return _plan_person(p["name"])
    if shared() != "committee": return None
    sid = session.get("plan_sid")
    if not isinstance(sid, str) or not sid:
        if not create: return None
        sid = session["plan_sid"] = secrets.token_urlsafe(16)
    return "s:" + sid

def _plan_owners_of_session():
    """the owners whose talks this session holds, from the session as it stands (signing out drops them)"""
    name, sid = session.get("who"), session.get("plan_sid")
    return [_plan_person(name) if isinstance(name, str) and name else None, "s:" + sid if isinstance(sid, str) and sid else None]

plan_web.init(need=need, env=lambda hand=False: AppEnv(_plan_snapshot(), hand), owner=_plan_owner)
app.register_blueprint(plan_web.bp)

def _special_plan_env(id):
    """who asks, as the chat beside a special timetable's planner keeps them; its Env says itself whether they may"""
    return SpecialEnv(_plan_snapshot(), id)

plan_specialweb.init(need=need, env=_special_plan_env, owner=_plan_owner)
app.register_blueprint(plan_specialweb.bp)

# ------------------------------------------------------------------------------------------------ staff: exams and events
NO_EXAMS_PUB = "Publish the timetable first: exams read the classes, students and lessons from it."
ONLY_EXAMS = "Only the exams committee and the timetable committee can open exams."
NO_STUDENTS = exams_make.NO_STUDENTS
NO_EXAM = "That exam is not there any more."
NO_EVENT = "That event is not there any more."
NO_PROGRAMME = "This event has no programme."
ONLY_IN_CHARGE = "Only the teacher in charge and the timetable committee can open this event."
PICK_IN_CHARGE = "Pick the teacher in charge."
NO_NEW_EVENTS = "New events are made as special timetables now."
ONLY_GIVES = "Only the timetable committee can change the teacher in charge."
EVENT_KEEPS = ("id", "kind", "in_charge", "created_at", "created_by", "status", "approved", "approved_at", "approved_by", "sent_at",
               "sent_by", "sent_fp", "note", "log", "handled", "stand_ins", "published_at")   # stand_ins and published_at: changed only by their own routes
ONLY_APPROVE = "Only the timetable committee can approve, send back or withdraw."
ON_SITE = "This schedule is on the main site: the timetable committee must withdraw it before it can be deleted."
EXAM_KEEPS = ("id", "created_at", "created_by", "made", "pins", "use_anyway", "status", "approved", "approved_at", "approved_by",
              "sent_at", "sent_by", "sent_fp", "note", "log", "handled")    # handled: Handled ourselves, changed by its own route
BAD_INPUT = (TypeError, KeyError, AttributeError)
NO_BACKUP = "That lesson no longer needs a backup."

def _exams_rights(pub):
    """(may use exams, saved by) for whoever is signed in, from the accounts: the Exam committee tick (until its end
    date) or the timetable committee; saved by the person's name, or "Timetable committee" for the shared committee code.
    None when nobody is signed in by name or with the committee code"""
    p = who()
    if p is None: return (True, "Timetable committee") if has("committee") else None
    return has("exams") or has("committee"), p["name"]

def _exams_can_approve():
    """the timetable committee approves, sends back and withdraws: the committee right (the shared committee code, or a
    committee member signed in with their password)"""
    return has("committee")

def _event_rights(sched):
    """(may open this event, saved by, sees every event) for whoever is signed in, from the accounts: the timetable
    committee (the committee right: the shared committee code, or a committee member signed in with their password) opens
    every event; anyone else signed in by name (any way in) only an event they are in charge of (sched None: the list, and
    starting one, as its teacher in charge). Saved by the person's name, or "Timetable committee" for the shared committee
    code. None for the shared heads', teacher and student codes: they are nobody's, so no event is theirs. The Exam
    committee tick gives nothing here: the exams committee does not manage events"""
    p = who()
    if has("committee"): return True, p["name"] if p else "Timetable committee", True
    if p is None: return None
    return (sched is None or sched.get("in_charge") == p["name"]), p["name"], False

def _exams_today():
    """the school's date, as relief has it: the live server runs on UTC, where it is still yesterday until 8 in the morning"""
    return relief_lessons.today()

def _published_reader():
    """who may read the published exams data, and how much: "full" (teacher names, duty rooms, roster, prints) for everyone
    who sees the published timetable as staff (the committee, the heads' and teachers' codes, a person signed in by name);
    "staff" (the classes and their own duties, no rooms or roster) for a plain teacher once staff codes are off (_narrow);
    "student" (classes, rooms and times only) for the shared student code"""
    if not has("timetable"): return None
    if shared() == "student": return "student"
    return "staff" if _narrow() else "full"

def _exams_student():
    """the student a personal code is signed in as, whose own exam timetable /api/me/exams shows; None for anyone else"""
    return session.get("sid") if has("own") else None

BAD_DATE = "Give a date such as 2026-10-05."
REPUBLISHED = "The timetable was published again: reload the page."
NO_DAY_CAL = "The school calendar is not set yet, so the timetable cannot be shown on a date."
ONLY_STAFF_PRINTS = "Only staff can open the seating plans and rosters."
ONLY_OWN_DUTIES = "Sign in with your own code or password to see your exam and event duties."
ONLY_OWN_PERIODS = "Sign in with your own code or password to see your teacher-only periods."
ONLY_OWN_EVENTS = "Sign in with your own code or password to start or open an event."
ONLY_OWN_RELIEFS = "Sign in with your own code or password to see reliefs."
RELIEFS_UNREAD = "Reliefs could not be loaded, so they are not shown."

def _exams_gate():
    """-> (pub, who, None) when the person may use exams, else (None, None, the refusing answer)"""
    pub = store.published()
    if not pub: return None, None, ({"error": NO_EXAMS_PUB}, 409)
    rights = _exams_rights(pub)
    if rights is None: return None, None, ({"error": "Please sign in again."}, 401)
    if not rights[0]: return None, None, ({"error": ONLY_EXAMS}, 403)
    return pub, rights[1], None

def _event_gate(id=None):
    """-> (pub, who, the event, sees every event, None) when the person may open the event (or, with no id, events), else
    (None, None, None, None, the refusing answer)"""
    no = lambda ans: (None, None, None, None, ans)
    pub = store.published()
    if not pub: return no(({"error": NO_EXAMS_PUB}, 409))
    if _event_rights(None) is None: return no(({"error": ONLY_OWN_EVENTS}, 403))   # a shared code other than the committee's: before any event is read
    sched = None
    if id is not None:
        sched = exams_schedules.load(id)
        if not sched or sched.get("kind") != "event": return no(({"error": NO_EVENT}, 404))
    rights = _event_rights(sched)
    if not rights[0]: return no(({"error": ONLY_IN_CHARGE}, 403))
    return pub, rights[1], sched, rights[2], None

def _exam_cal(pub): return relief_settings.load(pub)["calendar"]

def _exam_json():
    d = request.get_json(force=True, silent=True)
    return d if isinstance(d, dict) else {}

def _exams_entry(what, text, exam=None, link="/exams", by_=None):
    """one history entry for an exams or events save: who, what, which, a link (not field by field; exams keeps its own
    record). An event's entry links to the event itself (/events/<id>). A failure to write it never fails the save.
    by_: who it is by when not this request's by() (Plan with AI's steps, which run with no request)"""
    e = {"kind": "exams", "what": what, "where": "Exams and events", "text": text, "link": link, **(by() if by_ is None else by_)}
    if exam: e["exam"] = exam
    try: history.add(e)
    except Exception as x: print(f"WARNING: an exams change could not be recorded in the history ({type(x).__name__})", file=sys.stderr, flush=True)

def _save_exam(sched, pub, saved_by, what, words, check=True, event=False):
    """save a schedule and record it in the history as "<its name>: <words>"; (the saved schedule, None) or (None, the
    400 answer): malformed JSON never gives a 500. check=False: saved without the timetable check (approve, send back,
    withdraw and someone is away still work after a new publish). event=True: an event's wording and its own link"""
    try: saved = exams_schedules.save(sched, pub, _exam_cal(pub), saved_by, check=check)
    except ValueError as e: return None, ({"error": str(e)}, 400)
    except BAD_INPUT: return None, ({"error": exams_schedules.EVENT_WRONG if event else exams_schedules.WRONG}, 400)
    _exams_entry(what, f"{saved['name']}: {words}", saved.get("id"), f"/events/{saved.get('id')}" if event else "/exams")
    return saved, None

def _marked(lists, sched, pub, cal):
    """the lessons lists with each backup's state in relief, its relief teacher and why it stops (exams.relief_links.mark,
    with the other schedules' approved copies)"""
    links = exams_relief_links.Links(pub, cal, [x for x in exams_schedules.on_site() if x.get("id") != sched.get("id")])
    exams_relief_links.mark(lists["backup"], sched, relief_absences.all_records(), links, _exams_today())
    return lists

def _backups_left(rv, lists, s, pub):
    """the review's backup count (what.backups; lists: a function giving the lessons lists) read again as the backup items of the reviewed copy that still go to the relief
    team: not handled, stopped, past or elsewhere"""
    if rv and isinstance(rv.get("what"), dict):
        try:
            items = _marked(lists(), s, pub, _exam_cal(pub))["backup"]
            rv["what"]["backups"] = sum(1 for x in items if x.get("state") in ("later", "sent", "relief"))
        except Exception:     # the state is saved already: keep the unmarked count
            app.logger.exception("exams: backup count failed")
    return rv

def _relief_sync(pub, s=None):
    """relief's backups in step (exams.relief_links.sync_all) after every approval action and Handled ourselves change that
    saved, and after a publish (s None): the schedule acted on first, then every other one a sync may change (to_sync), so a
    lesson one schedule gives up or stops goes to (or leaves) another at once. Each sync is idempotent; one failing never stops
    the others and never fails the action: each error is logged and the next action syncs again. The caller holds
    exams_schedules.editing()"""
    try: cal, today = _exam_cal(pub), _exams_today()
    except Exception: return app.logger.exception(exams_relief_links.SYNC_FAILED)
    exams_relief_links.sync_all(pub, cal, today, first=s)

def _exam_view(pub, sched):
    model, cal = pub["model"], _exam_cal(pub)
    by_id = {x["id"]: x for x in student_names.join(model)["students"]}   # names put on as the answer is made; never saved
    papers = sched.get("papers") or []
    levels, classes = set(sched.get("levels") or []), set(sched.get("classes") or [])
    mine = {x["id"] for x in model.get("students") or [] if exams_papers._student_level(model, x) in levels or x.get("cls") in classes}
    sids = sorted(mine | {i for p in papers for i in exams_papers.who_sits(p, model)})
    return dict(rev=exams_schedules.rev_of(sched), summary=exams_make.summary(pub, cal, sched, exams_settings.load(pub)), lessons=_marked(exams_make.lesson_lists(pub, cal, sched), sched, pub, cal),
                made=sched.get("made"), students={i: [by_id[i]["name"], by_id[i]["cls"]] for i in sids if i in by_id},
                counts={p.get("id"): len(exams_papers.who_sits(p, model)) for p in papers}, periods=[[exams_days.hhmm(a), exams_days.hhmm(b)] for a, b in exams_days.bounds(model)],
                rooms=exams_settings.load(pub)["rooms"], students_missing=not model.get("students"), levels=list(model.get("levels") or []),
                rooms_by_key=_exam_rooms_by_key(pub, cal, sched), stale=exams_make.stale(sched, exams_settings.load(pub), model),
                names_ready=student_names.ready())

def _exam_rooms_by_key(pub, cal, sched):
    """for each sitting, every exam room with its seats and what keeps it busy then (empty text: free); a room another
    overlapping sitting of the made schedule holds is busy, so the move selects do not offer it"""
    xset = exams_settings.load(pub)
    held = exams_make.held(pub, sched, xset)
    busy = exams_schedules.elsewhere(sched.get("id"), pub["model"], own=sched)
    return {x["key"]: [[r["name"], r["seats"], r["busy"]] for r in exams_seating.rooms_free(pub, cal, sched, x, xset, held.get(x["key"], set()), elsewhere=busy)]
            for x in exams_seating.sittings(sched)}

@app.get("/exams")
@need("exams", "committee", "timetable")
def exams_home():
    """the exams committee and the timetable committee use exams here; anyone else signed in by name sees only their own
    exam duties (My exam duties); the shared heads', teacher and student codes are nobody's: their own page"""
    if _exams_rights(store.published()) is None: return redirect("/")
    return app.send_static_file("exams.html")

@app.get("/specials")
@need("committee", "timetable")
def specials_page():
    """the special timetables list and the New special timetable form: anyone signed in by name, or the committee right (as the list
    API); a shared teacher, head or student code is nobody's"""
    if who() is None and not has("committee"): return redirect("/")      # their own page, as /exams does for a code that is nobody's
    return app.send_static_file("specials.html")

@app.get("/specials/new")
@need("committee", "timetable")
def specials_new_page():
    """the planner's start page: a blank day, a template or an Excel sheet; for anyone signed in by name"""
    return app.send_static_file("planner.html") if who() is not None else redirect("/specials")

@app.get("/specials/<id>")
@need("committee", "timetable")
def specials_one_page(id):
    """one special timetable's page: the teacher in charge and the Events committee right change it, the committee right reads it;
    anyone else gets a 404 whether or not it exists (as the API's GET)"""
    if who() is None and not has("committee"): return redirect("/")      # a shared code is nobody's: its own page, as /specials does
    pub, name, every, sp, err = _special_open(id)
    if err: return "That special timetable is not there.", 404
    return app.send_static_file("specials.html" if request.args.get("view") == "classes" else "planner.html")     # the planner, unless the class by class page is asked for

@app.get("/exams/settings")
@need("exams", "committee")
def exams_settings_page():
    move_relief_lists()
    return app.send_static_file("exams-settings.html")

@app.get("/exams/<id>")
@need("exams", "committee")
def exams_one_page(id): return app.send_static_file("exams.html")

@app.get("/api/exams/me")
@need("exams", "committee", "timetable")
def exams_me():
    """who is asking: can_use false for a person who only sees their own exam duties"""
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    rights = _exams_rights(pub)
    if rights is None: return {"error": ONLY_EXAMS}, 403   # a shared code other than the committee's
    return jsonify(name=rights[1], can_use=rights[0], can_approve=_exams_can_approve(), home="/home" if who() else "/")   # a person's way back is their home page

def _exams_committee(pub):
    """the exams committee as the accounts hold it: [name, last day] of each person whose Exam committee tick has not
    ended (only an admin changes it, on the admin page)"""
    today = rights_table.school_today().isoformat()
    return [[p["name"], p["extras"]["exams"]] for p in people.staff(pub) if (p["extras"].get("exams") or "") >= today and not p["off"]]

def _events_committee(pub):
    """the Events committee as the accounts hold it: [name, last day] of each person whose Events committee tick has not ended"""
    today = rights_table.school_today().isoformat()
    return [[p["name"], p["extras"]["events"]] for p in people.staff(pub) if (p["extras"].get("events") or "") >= today and not p["off"]]

def _exam_settings_reply(pub, settings):
    """lists: the exams committee from the accounts, shown and never changed here; can_admin: the line links to the admin page"""
    m = pub["model"]
    return jsonify(settings=settings, lists=dict(committee=_exams_committee(pub)), can_admin=has("admin"), people=relief_staff(pub),
                   rooms=[[r["name"], r.get("kind"), r.get("capacity")] for r in m.get("rooms") or []])

@app.get("/api/exams/settings")
@need("exams", "committee")
def exams_settings_get():
    move_relief_lists()
    pub, who, err = _exams_gate()
    if err: return err
    return _exam_settings_reply(pub, exams_settings.load(pub))

@app.put("/api/exams/settings")
@need("exams", "committee")
def exams_settings_put():
    move_relief_lists()
    pub, who, err = _exams_gate()
    if err: return err
    try: saved = exams_settings.save(request.get_json(force=True, silent=True), pub, who)   # a committee list sent is ignored
    except exams_settings.Changed as e: return {"error": str(e)}, 409
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT: return {"error": exams_settings.WRONG}, 400
    _exams_entry("settings", "Exam settings saved")
    return _exam_settings_reply(pub, saved)

@app.get("/api/exams")
@need("exams", "committee")
def exams_list():
    pub, who, err = _exams_gate()
    if err: return err
    m = pub["model"]
    return jsonify(schedules=_with_away(exams_schedules.listing(_exams_today(), exams_make.published_at(pub), kinds=("exam", "test")), pub), levels=m.get("levels") or [], classes=[[c["name"], c["level"]] for c in m.get("classes") or []],
                   calendar_ok=bool(_exam_cal(pub).get("terms")))

@app.post("/api/exams")
@need("exams", "committee")
def exams_create():
    pub, who, err = _exams_gate()
    if err: return err
    if not _exam_cal(pub).get("terms"): return {"error": exams_schedules.NO_CALENDAR}, 409
    b = _exam_json()
    try:
        if b.get("kind") not in ("exam", "test"): raise ValueError(exams_schedules.WRONG)
        sched = exams_schedules.new(b["kind"], b.get("name"), b.get("levels"), b.get("start"), b.get("end"), who, pub=pub)
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT: return {"error": exams_schedules.WRONG}, 400
    saved, bad = _save_exam(sched, pub, who, "create", "created")
    return bad or jsonify(saved)

def _stale_rev(old, b, event=False):
    """None when the page's copy (the body's rev) is the stored one; else the 409 answer naming who saved last. A schedule
    saved before revisions has no rev: a body without one passes (once: the next save gives it one)"""
    stored, got = exams_schedules.rev_of(old), b.get("rev")
    if got is None and "rev" not in old or (isinstance(got, int) and not isinstance(got, bool) and got == stored): return None
    what = "event" if event else "exam"
    return {"error": f"This {what} was changed by {old.get('saved_by') or 'someone'} since you opened it. Reload to carry on."}, 409

def _exam_or_404(id):
    s = exams_schedules.load(id)
    return (s, None) if s and s.get("kind") != "event" else (None, ({"error": NO_EXAM}, 404))   # an event has its own routes

@app.get("/api/exams/<id>")
@need("exams", "committee")
def exams_get(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    return err or jsonify(s)

def _drop_moved_suggestions(old, new):
    """a suggested time stops being suggested when that paper's date or start is changed: its id goes from the new body, and
    what a document said of it with it"""
    sug, rough = new.get("suggested"), new.get("rough")
    if not isinstance(sug, list) and not isinstance(rough, dict): return
    def at(p):
        st = p.get("start") or None
        try: st = exams_days.minutes(st) if st else None   # "7:50" and "07:50" are one time
        except ValueError: pass
        return (p.get("date") or None, st)
    was = {p.get("id"): at(p) for p in old.get("papers") or [] if isinstance(p, dict)}
    now = {p.get("id"): at(p) for p in new.get("papers") or [] if isinstance(p, dict)}
    moved = {i for i in was if i in now and was[i] != now[i]}
    if isinstance(sug, list): new["suggested"] = [i for i in sug if not (isinstance(i, str) and i in moved)]
    if isinstance(rough, dict): new["rough"] = {i: v for i, v in rough.items() if i not in moved}

def _keep_planned(old, new):
    """what the exam planner keeps with an exam stays when the page that saves does not know of it (one from before)"""
    for k in ("wishes", "given", "rough", "drafted"):
        if k in old and k not in new: new[k] = old[k]
    was, now = old.get("times"), new.get("times")
    if isinstance(was, dict) and isinstance(now, dict) and "starts" in was and "starts" not in now: now["starts"] = was["starts"]

@app.put("/api/exams/<id>")
@need("exams", "committee")
def exams_put(id):
    pub, who, err = _exams_gate()
    if err: return err
    with exams_schedules.editing():   # from loading to saving: what is kept is what is stored now
        old, err = _exam_or_404(id)
        if err: return err
        stale = _stale_rev(old, _exam_json())
        if stale: return stale
        new = dict(_exam_json(), **{k: old.get(k) for k in EXAM_KEEPS})
        new["log"] = old.get("log") or []
        if new.get("kind") not in exams_schedules.KINDS: return {"error": exams_schedules.WRONG}, 400   # an exam never becomes an event
        _drop_moved_suggestions(old, new)
        _keep_planned(old, new)
        saved, bad = _save_exam(new, pub, who, "edit", "changed")
    return bad or jsonify(saved)

@app.delete("/api/exams/<id>")
@need("exams", "committee")
def exams_delete(id):
    pub, who, err = _exams_gate()
    if err: return err
    with exams_schedules.editing():   # an approve cannot land between the check and the delete
        s, err = _exam_or_404(id)
        if err: return err
        if s.get("approved"): return {"error": ON_SITE}, 409
        exams_schedules.delete(id)
    if s: _exams_entry("delete", f"{s.get('name')}: deleted", s.get("id"))   # nothing there, nothing deleted: no entry
    return {"ok": True}

@app.post("/api/exams/<id>/fill")
@need("exams", "committee")
def exams_fill(id):
    pub, who, err = _exams_gate()
    if err: return err
    with exams_schedules.editing():
        s, err = _exam_or_404(id)
        if err: return err
        s["papers"] = list(s.get("papers") or []) + exams_papers.fill_from_subjects(s, pub["model"])
        saved, bad = _save_exam(s, pub, who, "fill", "papers added from the subjects")
    return bad or jsonify(saved)

@app.get("/api/exams/<id>/papers.xlsx")
@need("exams", "committee")
def exams_papers_download(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    if err: return err
    from ttgen.export import safe_name
    return send_file(io.BytesIO(exams_papers.paper_list_xlsx(s)), as_attachment=True, download_name=safe_name(f"{s.get('name')} papers") + ".xlsx", mimetype=XLSX)

@app.post("/api/exams/<id>/papers.xlsx")
@need("exams", "committee")
def exams_papers_upload(id):
    pub, who, err = _exams_gate()
    if err: return err
    f = request.files.get("file")
    if not f: return {"error": "Choose the paper list to upload."}, 400
    try: rows = exams_papers.read_paper_list(f.read())
    except ValueError as e: return {"error": str(e)}, 400
    with exams_schedules.editing():
        s, err = _exam_or_404(id)
        if err: return err
        was = dict(s)
        s["papers"] = [p for p in s.get("papers") or [] if p.get("who") == "students"] + rows
        kept = exams_papers.keep_suggested(was, rows)            # a corrected list does not fix the times that were only suggested
        s["suggested"] = list(s.get("suggested") or []) + kept["suggested"]
        for k in ("given", "rough"):
            if kept[k]: s[k] = dict(s.get(k) or {}, **kept[k])
        _drop_moved_suggestions(was, s)
        saved, bad = _save_exam(s, pub, who, "papers", "paper list uploaded")
    return bad or jsonify(saved)

def _exam_view_reply(pub, sched):
    """the view as JSON; a schedule the code cannot read answers 400 with a sentence, never 500"""
    try:
        v = _exam_view(pub, sched)
        return _no_store(jsonify(v)) if v["names_ready"] else jsonify(v)    # names in it make it for the one who asked and no cache
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT + (IndexError,): return {"error": exams_schedules.WRONG}, 400

@app.get("/api/exams/<id>/view")
@need("exams", "committee")
def exams_view(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    return err or _exam_view_reply(pub, s)

def _exam_changed(id, change, what, words):
    """run change(pub, sched, body) on the stored schedule, save it (words(body): what the history says) and answer as the
    view does. The schedule is locked from loading to saving (a Make takes a while), so an approve or an edit meanwhile
    waits and is not undone by it"""
    pub, who, err = _exams_gate()
    if err: return err
    with exams_schedules.editing():
        s, err = _exam_or_404(id)
        if err: return err
        b = _exam_json()
        try: err = change(pub, s, b)
        except ValueError as e: return {"error": str(e)}, 400
        except BAD_INPUT: return {"error": exams_schedules.WRONG}, 400
        if err: return err
        saved, bad = _save_exam(s, pub, who, what, words(b))
    return bad or _exam_view_reply(pub, saved)

def _exam_make(pub, s, b):
    cal, xset = _exam_cal(pub), exams_settings.load(pub)
    kind, no = exams_make.ready(pub, cal, s, xset)
    if no: return {"error": no}, 409 if kind == "students" else 400
    only = b.get("only")
    if only is not None and not isinstance(only, str): raise ValueError(exams_schedules.WRONG)
    exams_make.make(pub, cal, s, xset, only=only)

def _exam_sitting(s, key):
    if key not in {x["key"] for x in exams_seating.sittings(s)}: raise ValueError("That sitting is not in this exam.")

def _exam_remake(pub, s, key):
    """a made schedule is made again for that sitting alone, so the answer shows the change"""
    if s.get("made"): exams_make.make(pub, _exam_cal(pub), s, exams_settings.load(pub), only=key)

def _exam_move(pub, s, b):
    if not isinstance(b["students"], list) or not all(isinstance(x, str) for x in b["students"]): raise ValueError(exams_schedules.WRONG)
    if not isinstance(b["key"], str) or not isinstance(b["room"], str): raise ValueError(exams_schedules.WRONG)
    _exam_sitting(s, b["key"])
    exams_make.move(s, b["key"], b["students"], b["room"])
    _exam_remake(pub, s, b["key"])

def _exam_invigilators(pub, s, b):
    """names: the names chosen by hand, or null to let the app choose again"""
    if b["names"] is not None and (not isinstance(b["names"], list) or not all(isinstance(x, str) for x in b["names"])): raise ValueError(exams_schedules.WRONG)
    if not isinstance(b["key"], str) or not isinstance(b["room"], str): raise ValueError(exams_schedules.WRONG)
    _exam_sitting(s, b["key"])
    exams_make.set_invigilators(s, b["key"], b["room"], b["names"])
    _exam_remake(pub, s, b["key"])

def _exam_use_anyway(pub, s, b):
    if not isinstance(b["key"], str) or not isinstance(b["room"], str): raise ValueError(exams_schedules.WRONG)
    _exam_sitting(s, b["key"])
    pair = [b["key"], b["room"]]
    if pair not in s.setdefault("use_anyway", []): s["use_anyway"].append(pair)
    _exam_remake(pub, s, b["key"])

@app.post("/api/exams/<id>/make")
@need("exams", "committee")
def exams_make_route(id): return _exam_changed(id, _exam_make, "make", lambda b: "seats and duties made")

@app.post("/api/exams/<id>/move")
@need("exams", "committee")
def exams_move(id): return _exam_changed(id, _exam_move, "move", lambda b: "students moved")

@app.post("/api/exams/<id>/invigilators")
@need("exams", "committee")
def exams_invigilators(id): return _exam_changed(id, _exam_invigilators, "invigilators", lambda b: "invigilators changed")

@app.post("/api/exams/<id>/use-anyway")
@need("exams", "committee")
def exams_use_anyway(id): return _exam_changed(id, _exam_use_anyway, "use-anyway", lambda b: f"{_short(b['room'], 60)} used anyway")

def _short(text, n):
    """text cut to n characters (the last one an ellipsis) for the history: a room name sent by the page is not trusted to be short"""
    return text if len(text) <= n else text[:n - 1] + "…"

@app.get("/api/events/<id>/print/<what>.pdf")
@need("committee", "timetable")
def events_print(id, what):
    pub, who, s, _, err = _event_gate(id)
    if err: return err
    if what not in exams_printouts.EVENT_WHATS: abort(404)
    if not exams_programme.is_programme(s): return {"error": NO_PROGRAMME}, 409
    from ttgen.export import safe_name
    buf = io.BytesIO()
    try: exams_printouts.event_pdf(what, pub, _exam_cal(pub), s, buf)
    except BAD_INPUT + (ValueError, IndexError): return {"error": exams_schedules.EVENT_WRONG}, 400
    buf.seek(0)
    return send_file(buf, as_attachment=False, download_name=safe_name(f"{s.get('name')} {exams_printouts.EVENT_TITLES[what]}") + ".pdf", mimetype="application/pdf")

@app.get("/api/exams/<id>/print/<what>.pdf")
@need("exams", "committee")
def exams_print(id, what):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    if err: return err
    if what not in exams_printouts.WHATS: abort(404)
    if not s.get("made"): return {"error": "Press Make first."}, 409
    if exams_make.stale(s, exams_settings.load(pub), pub["model"]): return {"error": exams_make.STALE}, 409
    from ttgen.export import safe_name
    buf = io.BytesIO()
    exams_printouts.pdf(what, pub, _exam_cal(pub), s, exams_settings.load(pub), buf)   # names put on as it is made; never saved
    buf.seek(0)
    return _no_store_if_read(send_file(buf, as_attachment=False, download_name=safe_name(f"{s.get('name')} {exams_printouts.TITLES[what]}") + ".pdf", mimetype="application/pdf"))

def _reliefs(pub, shown, start, end):
    """the reliefs of start..end on the shown timetable (relief/onpage.py), for a person signed in by name only: the caller asks who() first. None when they
    cannot be read, never an empty or a shorter list; logged by the fault's type alone, since its message may name a teacher, and for absence files with their ids"""
    try:
        if relief_settings.unreadable(): raise ValueError("relief settings")
        settings = relief_settings.load(pub)
        if not settings["calendar"].get("terms"): return []
        try: links = relief_web._links(pub, settings["calendar"])
        except Exception as e:   # exams and events that cannot be read count as none; not _links_or_none, which logs the message and traceback
            app.logger.error("the exams and events could not be read for the reliefs on the timetable (%s)", type(e).__name__)
            links = None
        return relief_onpage.rows(pub, shown, settings, start, end, relief_absences._now(), links)
    except relief_onpage.Unread as e:
        app.logger.error("the reliefs on the timetable could not be read (%s: %s)", type(e).__name__, ", ".join(e.ids))
        return None
    except Exception as e:
        app.logger.error("the reliefs on the timetable could not be read (%s)", type(e).__name__)
        return None

@app.get("/api/day")
@need("timetable")
def exams_day():
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    asked = _as_asked(pub); shown = _shown(asked)[0]   # the asking page's own timetable (its on): the stamp and the rows are its
    stamp = exams_make.published_at(shown)
    seen = request.args.get("published_at")   # the publish the asking page was drawn from: another one would draw wrong cells
    if seen is not None and seen != (stamp or ""): return {"error": REPUBLISHED, "published_at": stamp}, 409
    raw = request.args.get("date") or ""
    try:
        if datetime.date.fromisoformat(raw).isoformat() != raw: raise ValueError(raw)   # only YYYY-MM-DD: no week or short forms
    except ValueError: return {"error": BAD_DATE}, 400
    cal = _exam_cal(pub)
    if not cal.get("terms"): return {"error": NO_DAY_CAL}, 409
    if store.at(asked, raw) is not shown: return jsonify(href=f"/timetable?on={raw}" + ("&main=1" if _main_asked() else ""))   # that date is in another timetable than the page's: the page goes there
    reader = _published_reader()
    out = dict(exams_published.day(shown, cal, exams_schedules.on_site(), raw, reader == "full",
                                   only=who()["name"] if reader == "staff" and who() else None), published_at=stamp)
    if _main_asked():   # a page without the special lessons: which ones that date has, so the page never calls it the usual timetable
        out["hidden"] = sorted({x["name"] for x in ((store.at(pub, raw).get("meta") or {}).get("specials") or {}).get(raw, [])})
    if who() is not None:   # a shared code is nobody's: its answer has no key at all, and null means they could not be read
        date = datetime.date.fromisoformat(raw)
        out["reliefs"] = _reliefs(pub, shown, date, date)
    return _no_store(jsonify(out))

@app.get("/api/today")
@need("timetable", "own")
def api_today():
    """the school's date and which day of the published timetable it is: nothing else, so a student's own code may ask. When today's
    week (the page's, _default_day: a weekend's is the coming one; whatever ?on= asks) has a special timetable laid on it, also its
    published_at, so a page left open into another week can tell (_laid_stamp); with none laid the answer is as it always was"""
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    cal = _exam_cal(pub); today = _exams_today()
    day = relief_calendar.school_day(cal, _shown(pub)[0]["model"]["days"], today) if cal.get("terms") else None
    laid = _laid_stamp(pub, store.at(pub, _default_day().isoformat()))
    if laid is None: return jsonify(date=today.isoformat(), day=day, calendar=bool(cal.get("terms")))
    return jsonify(date=today.isoformat(), day=day, calendar=bool(cal.get("terms")), published_at=laid)

@app.get("/api/published/exams")
@need("timetable")
def exams_published_list():
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    return jsonify(exams_published.listing(pub, exams_schedules.on_site(), _exams_today(), _published_reader() == "full", cal=_exam_cal(pub)))

@app.get("/api/published/exams/<id>/print/<what>.pdf")
@need("timetable")
def exams_published_print(id, what):
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    if _published_reader() != "full": return {"error": ONLY_STAFF_PRINTS}, 403
    if what not in exams_published.PRINTS: abort(404)
    site = next((x for x in exams_schedules.on_site() if x["id"] == id), None)
    if site is None or site.get("kind") == "event": abort(404)
    from ttgen.export import safe_name
    buf = io.BytesIO()
    exams_printouts.pdf(what, pub, _exam_cal(pub), site, exams_settings.load(pub), buf)   # names put on as it is made; never saved
    buf.seek(0)
    return _no_store_if_read(send_file(buf, as_attachment=False, download_name=safe_name(f"{site.get('name')} {exams_printouts.TITLES[what]}") + ".pdf", mimetype="application/pdf"))

@app.get("/api/exams/my-duties")
@need("timetable")
def exams_my_duties():
    """a person's own exam duties, signed in by name any way (the shared committee code: no one's, so none)"""
    pub = store.published()
    if not pub: return {"error": NO_EXAMS_PUB}, 409
    rights = _exams_rights(pub)
    if rights is None: return {"error": ONLY_OWN_DUTIES}, 403   # the shared heads', teacher and student codes are nobody's
    return jsonify(exams_published.my_duties(pub, _exam_cal(pub), exams_schedules.on_site(), rights[1], _exams_today()))

@app.get("/api/timetable/my-periods")
@need("timetable")
def timetable_my_periods():
    """a person's own teacher-only periods from the published timetable, signed in by name any way (the shared committee code: no one's, so none;
    the shared heads', teacher and student codes: refused). The staff page is one page kept for all staff, so a teacher's periods come here"""
    from ttgen import export
    pub = store.published(); rights = _exams_rights(pub)
    if rights is None: return {"error": ONLY_OWN_PERIODS}, 403
    if not pub: return jsonify(staff=[], lines=[])
    m = _shown(_as_asked(pub))[0]["model"]; me = rights[1]
    return jsonify(staff=[[c["teacher"], c["d"], c["p"], c["n"], c["name"], c["place"], c["t0"], c["t1"], c["before"], c["after"], c["m0"], c["m1"]] for c in export.staff_cells(m, me)],
                   lines=export.staff_lines(m, me))

@app.get("/api/timetable/reliefs")
@need("timetable")
def timetable_reliefs():
    """the reliefs of Monday to Friday of the shown week (?on=, else the week the page opens on), for a person signed in by name any way; the shared codes are
    refused. The timetable page is kept for everyone and so holds no relief: they come here, asked for each time it is opened"""
    def answer(body, status=200): return _no_store(app.make_response((body, status)))
    if who() is None: return answer({"error": ONLY_OWN_RELIEFS}, 403)
    pub = store.published()
    if not pub: return answer({"error": NO_EXAMS_PUB}, 409)
    on = _on_asked(); date = on or _default_day().isoformat()   # read once: the timetable and its week are of one date, over midnight too
    shown = store.at(_as_asked(pub), date)   # the asking page's own timetable, as _shown has it: a row's indexes are into its lessons
    stamp = exams_make.published_at(shown)
    seen = request.args.get("published_at")
    if seen is not None and seen != (stamp or ""): return answer({"error": REPUBLISHED, "published_at": stamp}, 409)
    from specials import overlay
    week = overlay.week_of(date)
    rows = _reliefs(pub, shown, week[0], week[-1])
    if rows is None: return answer({"error": RELIEFS_UNREAD}, 503)
    return answer({"published_at": stamp, "from": week[0].isoformat(), "to": week[-1].isoformat(), "reliefs": rows})

@app.get("/api/timetable/views")
@need("views")
def timetable_views():
    """a head's own saved views and their own ticked departments: the person is the sign-in's, never the request's"""
    name = who()["name"]
    if not people.readable(): return {"error": people.UNREADABLE}, 503
    r = people.record(people.load(), name)
    return jsonify(views=r["views"], depts=r["depts"], stamp=saved_views.stamp(_plan_person(name), r["views"]))

@app.put("/api/timetable/views")
@need("views")
def timetable_views_save():
    """keep the whole list as the head's views, only over the list the page read: its stamp must be the one of the views as they are
    now, of whoever is signed in now -> the list as kept and its stamp. Not written to the History: it changes nothing for anyone else"""
    name, sent = who()["name"], request.get_json(silent=True)
    got = sent.get("views") if isinstance(sent, dict) else None
    why = saved_views.check(got)
    if why: return {"error": why}, 400
    kept, me = saved_views.clean(got), _plan_person(name)
    def save(d):
        r = people.record(d, name)
        if sent.get("stamp") != saved_views.stamp(me, r["views"]): raise saved_views.Changed
        r["views"] = kept; d["people"][name] = r
    try: people.update(save)
    except people.Unreadable: return {"error": people.UNREADABLE}, 503
    except saved_views.Changed: return {"error": saved_views.CHANGED}, 409
    return jsonify(views=kept, stamp=saved_views.stamp(me, kept))

@app.get("/api/me/exams")
@need("own")
def exams_my_exams():
    pub = store.published(); sid = _exams_student()
    if not pub or sid not in {x["id"] for x in pub["model"].get("students") or []}: return {"error": "Please sign in again."}, 401
    return jsonify(exams_published.my_exams(pub, _exam_cal(pub), exams_schedules.on_site(), sid, _exams_today()))

@app.get("/api/exams/<id>/download.xlsx")
@need("exams", "committee")
def exams_download(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    if err: return err
    if not s.get("made"): return {"error": "Press Make first."}, 409
    if exams_make.stale(s, exams_settings.load(pub), pub["model"]): return {"error": exams_make.STALE}, 409
    from ttgen.export import safe_name
    return _no_store_if_read(send_file(io.BytesIO(exams_printouts.xlsx(pub, _exam_cal(pub), s, exams_settings.load(pub))), as_attachment=True,
                                       download_name=safe_name(s.get("name")) + ".xlsx", mimetype=XLSX))   # names put on as it is made; never saved

def _exam_candidates(pub, s, key, room, approved=False):
    """(the duty, who may stand in for it) for the duty of one sitting room, read from the copy s; (None, None) if it is not there"""
    duties = (s.get("made") or {}).get("duties") or []
    d = next((x for x in duties if x["key"] == key and x["room"] == room), None)
    if d is None: return None, None
    sit = next((x for x in exams_seating.sittings(s) if x["key"] == key), None)
    papers = {p["id"]: p for p in s.get("papers") or []}
    subjects = [papers[i]["subject"] for i in (sit or {}).get("papers", []) if i in papers]
    rest = [x for x in duties if x is not d]
    return d, exams_invigilate.candidates(pub, _exam_cal(pub), s, exams_settings.load(pub), d["date"], d["start"], d["end"], rest, subjects=subjects,
                                          exclude=d["names"] if approved else (), elsewhere=exams_schedules.elsewhere(s.get("id"), pub["model"], own=s))

@app.get("/api/exams/<id>/who")
@need("exams", "committee")
def exams_who(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    if err: return err
    approved = request.args.get("copy") == "approved"
    if approved:
        s = exams_approval.as_schedule(s)
        if s is None: return {"error": exams_approval.NOT_ON_SITE}, 400
    d, got = _exam_candidates(pub, s, request.args.get("key", ""), request.args.get("room", ""), approved=approved)
    if d is None: return {"error": "That duty is not on the main site." if approved else "Press Make first."}, 404
    return jsonify(got)

# ------------------------------------------------------------------------------------------------ staff: exams, approval
def _away_texts(pub, s, records=None):
    """the texts that say who on an approved schedule is away in relief (from today); [] for any other schedule. records:
    relief's (read here when None)"""
    try:
        return [x["text"] for x in exams_relief_links.away_on(s, pub["model"], relief_absences.all_records() if records is None else records, _exams_today())]
    except (ValueError, KeyError, TypeError):
        return []

def _with_away(rows, pub):
    """each list row with away (_away_texts) for an approved schedule, [] for any other; relief's records are read once"""
    saved, records = {s["id"]: s for s in exams_schedules.all_saved()}, None
    for r in rows:
        on = r["id"] in saved and r.get("status") in ("approved", "changes")
        if on and records is None: records = relief_absences.all_records()
        r["away"] = _away_texts(pub, saved[r["id"]], records) if on else []
    return rows

def _reviewed(s):
    """the copy a review reads (exams.review.review, exams.events.review): the approved one when s is approved, else s"""
    return (exams_approval.as_schedule(s) if s.get("status") == "approved" else None) or s

def _exam_review_reply(pub, s):
    """the Approval tab: state, who sent and approved, what is waiting and the review a committee reads"""
    model, xset = pub["model"], exams_settings.load(pub)
    stale = exams_make.stale(s, xset, model)
    errors = exams_papers.check(s, model, _exam_cal(pub), xset["rules"])["errors"]
    st = s.get("status") or "draft"
    rv = exams_review.review(pub, _exam_cal(pub), s, xset, exams_schedules.elsewhere(s.get("id"), pub["model"], own=_reviewed(s))) if s.get("made") else None
    if rv: _backups_left(rv, lambda: exams_make.lesson_lists(pub, _exam_cal(pub), exams_approval.as_schedule(s) if rv.get("copy") == "approved" else s), s, pub)
    return jsonify(rev=exams_schedules.rev_of(s), status=st, label=exams_approval.label(s, _exams_today()), note=s.get("note") or "", sent_at=s.get("sent_at"), sent_by=s.get("sent_by"),
                   approved_at=s.get("approved_at"), approved_by=s.get("approved_by"),
                   changed=s.get("sent_fp") is not None and s.get("sent_fp") != exams_approval.fp(s),
                   can_send=exams_approval.blocked(s, model, stale, errors), can_approve=_exams_can_approve(),
                   unsent=exams_approval.changes(s, model) if st == "approved" else [], review=rv, away=_away_texts(pub, s))

# what the history says for each step the schedule's own log records (the log keeps the note and the details); "sent back"
# names who it goes back to: the exams committee, or an event's teacher in charge
EXAM_STEPS = {"sent": "sent to the timetable committee", "sent again": "sent to the timetable committee again",
              "changes sent": "changes sent to the timetable committee", "approved": "approved: on the main site",
              "changes approved": "changes approved: on the main site", "sent back": "sent back to {who}",
              "changes sent back": "changes sent back to {who}", "withdrawn": "withdrawn from the main site",
              "replaced": "someone away replaced at once", "in charge": "teacher in charge changed"}

def _exam_step_words(s):
    """the history's words for the step act() has just logged on s: its log's newest entry"""
    e = (s.get("log") or [{}])[-1]
    words = EXAM_STEPS.get(e.get("what"), str(e.get("what") or "changed")).replace("{who}", exams_approval.WHO.get(s.get("kind"), "the exams committee"))
    return f"{words} ({e['detail']})" if e.get("what") in ("changes sent", "replaced", "in charge") and e.get("detail") else words

def _exam_approval(id, act, what, approver=False, check=False, event=False):
    """run act(pub, sched, who, now, body) on the stored schedule, save, record it in the history (what: the entry's kind
    of step) and answer with the review; locked from loading to saving, as _exam_changed is. Only Send checks the schedule
    against the timetable (check=True): approve, send back, withdraw and someone is away still work after a new publish.
    event=True: the same for an event (its rights, wording and reply). approver: the timetable committee's alone (True, or
    the sentence anyone else is refused with)"""
    with exams_schedules.editing():
        if event: pub, who, s, _, err = _event_gate(id)
        else: (pub, who, err), s = _exams_gate(), None
        if err: return err
        if approver and not _exams_can_approve(): return {"error": ONLY_APPROVE if approver is True else approver}, 403
        if not event:
            s, err = _exam_or_404(id)
            if err: return err
        try: act(pub, s, who, exams_schedules._now(), _exam_json())
        except ValueError as e: return {"error": str(e)}, 400
        except BAD_INPUT: return {"error": exams_schedules.EVENT_WRONG if event else exams_schedules.WRONG}, 400
        saved, bad = _save_exam(s, pub, who, what, _exam_step_words(s), check=check, event=event)
        if not bad: _relief_sync(pub, saved)     # inside the lock: two syncs of one schedule never run at once
    return bad or (_event_review_reply if event else _exam_review_reply)(pub, saved)

@app.get("/api/exams/<id>/review")
@need("exams", "committee")
def exams_review_get(id):
    pub, who, err = _exams_gate()
    if err: return err
    s, err = _exam_or_404(id)
    if err: return err
    if not s.get("made"): return {"error": "Press Make first."}, 409
    return _exam_review_reply(pub, s)

def _exam_send(pub, s, by, now, b):
    xset, model = exams_settings.load(pub), pub["model"]
    exams_approval.send(s, model, by, now, exams_make.stale(s, xset, model), exams_papers.check(s, model, _exam_cal(pub), xset["rules"])["errors"])

@app.post("/api/exams/<id>/send")
@need("exams", "committee")
def exams_send(id): return _exam_approval(id, _exam_send, "send", check=True)

def _act_approve(pub, s, by, now, b): exams_approval.approve(s, by, now)
def _act_send_back(pub, s, by, now, b): exams_approval.send_back(s, b.get("note"), by, now)
def _act_withdraw(pub, s, by, now, b): exams_approval.withdraw(s, by, now)

@app.post("/api/exams/<id>/approve")
@need("exams", "committee")
def exams_approve(id): return _exam_approval(id, _act_approve, "approve", approver=True)

@app.post("/api/exams/<id>/send-back")
@need("exams", "committee")
def exams_send_back(id): return _exam_approval(id, _act_send_back, "send-back", approver=True)

@app.post("/api/exams/<id>/withdraw")
@need("exams", "committee")
def exams_withdraw(id): return _exam_approval(id, _act_withdraw, "withdraw", approver=True)

def _exam_away(pub, s, by, now, b):
    key, room, away, name = b["key"], b["room"], b["away"], b["name"]
    if not all(isinstance(x, str) for x in (key, room, away, name)): raise ValueError(exams_schedules.WRONG)
    ap = exams_approval.as_schedule(s)
    if ap is None: raise ValueError(exams_approval.NOT_ON_SITE)
    d, got = _exam_candidates(pub, ap, key, room, approved=True)
    if d is None: raise ValueError("That duty is not on the main site.")
    if name not in {c["name"] for g in ("freed", "free", "backups", "period") for c in got[g]}: raise ValueError("%s is not free then." % name)
    exams_approval.replace(s, key, room, away, name, by, now)

@app.post("/api/exams/<id>/away")
@need("exams", "committee")
def exams_away(id): return _exam_approval(id, _exam_away, "away")

def _set_handled(pub, s, b, event):
    """Handled ourselves on (handled true) or off for one backup lesson: body {teacher, key, handled}; refused unless it is a
    backup of the working copy now. The list stays out of the approved copy and the fingerprint. -> the history's words
    for the change"""
    teacher, key, on = b.get("teacher"), b.get("key"), b.get("handled")
    if not isinstance(teacher, str) or not isinstance(key, str) or not isinstance(on, bool):
        raise ValueError(exams_schedules.EVENT_WRONG if event else exams_schedules.WRONG)
    items = (exams_events if event else exams_make).lesson_lists(pub, _exam_cal(pub), s)["backup"]
    item = next((x for x in items if x["teacher"] == teacher and x["key"] == key), None)
    if item is None: raise ValueError(NO_BACKUP)
    tag = "%s|%s" % (teacher, key)
    s["handled"] = [x for x in s.get("handled") or [] if isinstance(x, str) and x != tag] + ([tag] if on else [])
    lesson = f"{teacher}'s {', '.join(item.get('classes') or [])} {item.get('subject') or ''} on {exams_days.nice(item['date'])} {item['start']}–{item['end']}"
    return f"{lesson} handled ourselves" if on else f"{lesson} no longer handled ourselves"

def _handled(pub, who, s, event):
    """save a Handled ourselves change (no check: it works after a new publish too), record it in the history (what
    "handled"), sync relief and answer as the view"""
    try: words = _set_handled(pub, s, _exam_json(), event)
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT + (IndexError,): return {"error": exams_schedules.EVENT_WRONG if event else exams_schedules.WRONG}, 400
    saved, bad = _save_exam(s, pub, who, "handled", words, check=False, event=event)
    if bad: return bad
    _relief_sync(pub, saved)
    return (_event_view_reply if event else _exam_view_reply)(pub, saved)

@app.post("/api/exams/<id>/handled")
@need("exams", "committee")
def exams_handled(id):
    pub, who, err = _exams_gate()
    if err: return err
    with exams_schedules.editing():
        s, err = _exam_or_404(id)
        return err or _handled(pub, who, s, False)

# ------------------------------------------------------------------------------------------------ staff: events
def _event_others(pub, s):
    """(the other schedules' copies, what they and relief hold busy) for an event (the copy s)"""
    others = exams_schedules.copies(s.get("id"))
    return others, exams_schedules.busies(others, pub["model"]) + exams_schedules.relief_busy(pub["model"], s.get("id"), s)

def _event_review(pub, cal, s, busy, others):
    """others and busy: _event_others of s (what Send reads); an approved event's review reads its approved copy instead"""
    own = _reviewed(s)
    if own is not s: others, busy = _event_others(pub, own)
    rv = exams_events.review(pub, cal, s, busy, others)
    copy = lambda: exams_approval.as_schedule(s) if rv.get("copy") == "approved" else s
    return _backups_left(rv, lambda: exams_events.lesson_lists(pub, cal, copy()), s, pub)

def _event_review_reply(pub, s):
    """the Approval tab of an event: as an exam's, with the event's own review and what stops Send"""
    model, cal = pub["model"], _exam_cal(pub)
    others, busy = _event_others(pub, s)
    st = s.get("status") or "draft"
    return jsonify(rev=exams_schedules.rev_of(s), status=st, label=exams_approval.label(s, _exams_today()), note=s.get("note") or "", sent_at=s.get("sent_at"), sent_by=s.get("sent_by"),
                   approved_at=s.get("approved_at"), approved_by=s.get("approved_by"),
                   changed=s.get("sent_fp") is not None and s.get("sent_fp") != exams_approval.fp(s),
                   can_send=exams_approval.blocked(s, model, False, exams_events.send_errors(pub, cal, s, busy, others)), can_approve=_exams_can_approve(),
                   unsent=exams_approval.changes(s, model) if st == "approved" else [], review=_event_review(pub, cal, s, busy, others), away=_away_texts(pub, s))

def _event_view(pub, s):
    model, cal = pub["model"], _exam_cal(pub)
    others, busy = _event_others(pub, s)
    dts = exams_events.on_dates(pub, cal, s)
    inside = {c for e in dts for c in e["classes"]}
    people = relief_staff(pub)
    entry = lambda date: (s.get("days") or {}).get(date) or {}
    return dict(rev=exams_schedules.rev_of(s), summary=dict(days=[dict(date=e["date"], day=e["day"], levels=e["levels"], whole=bool(entry(e["date"]).get("whole", True)),
                                        window=[exams_days.hhmm(e["start"]), exams_days.hhmm(e["end"])]) for e in exams_days.dates(s, cal, model)]),
                classes=[c["name"] for c in model.get("classes") or [] if c["name"] in inside], going=exams_events.going(pub, cal, s, busy),
                lessons=_marked(exams_events.lesson_lists(pub, cal, s), s, pub, cal), freed=exams_events.freed(pub, cal, s, busy), flags=exams_events.flags(pub, cal, s),
                cuts=exams_events.cuts(pub, cal, s), clashes=exams_events.clashes(pub, cal, s, busy, others),
                periods=[[exams_days.hhmm(a), exams_days.hhmm(b)] for a, b in exams_days.bounds(model)], rooms=[r["name"] for r in model.get("rooms") or []],
                depts=sorted({d for p in people for d in p["depts"]}), people=[p["name"] for p in people], **_programme_view(pub, cal, s, people))

def _programme_view(pub, cal, s, people):
    """what the view adds for an event that runs as a programme (nothing for a one-block event): the days with their rows read as the
    pages show them (resolved leaders and rooms, a line of words), the vanished lines (the cut lines are the view's own cuts), the stand-ins, and whether the
    timetable was published again since the event was last sent"""
    if not exams_programme.is_programme(s): return {}
    model = pub["model"]
    days = []
    for e in exams_days.dates(s, cal, model):
        if e["day"] is None: continue
        rows = [dict(r, text=exams_programme.row_text(r, s, model), leaders=exams_programme.leaders_on(r, s, e["date"], model),
                     rooms=exams_programme.row_rooms(r, s, model), classes=exams_programme.row_classes(r, s, model))
                for r in exams_programme.rows_in_order(s, e["date"])]
        days.append(dict(date=e["date"], day=e["day"], rows=rows, team=exams_programme.team_on(s, e["date"]), summary=exams_programme.summary(s, e["date"], model)))
    st, ap = s.get("status") or "draft", s.get("approved")
    read = ap if st in ("approved", "changes") and ap else s   # as the listing reads it: a copy approved as one block has no times of its own
    retimed = st in ("waiting", "approved", "changes") and exams_programme.is_programme(read) and exams_approval.retimed(read, exams_make.published_at(pub))
    out = dict(runs="programme", programme_days=days, stand_ins=s.get("stand_ins") or {}, retimed=bool(retimed),
               vanished=exams_programme.vanished(s, model, [p["name"] for p in people], cal))
    if retimed: out["republished"] = exams_approval.REPUBLISHED
    return out

@app.get("/events/<id>")
@need("committee", "timetable")
def events_one_page(id):
    """the event editor, for the timetable committee and anyone signed in by name (the event then says whether they may
    open it: its teacher in charge); the shared heads', teacher and student codes are nobody's: their own page"""
    if _event_rights(None) is None: return redirect("/")
    return app.send_static_file("exams.html")

def _may_be_in_charge(pub, name):
    """raises unless name is someone the timetable committee may put in charge of an event: anyone relief and exams know"""
    if not isinstance(name, str) or not name.strip(): raise ValueError(PICK_IN_CHARGE)
    if name not in {p["name"] for p in relief_staff(pub)}: raise ValueError(f"{name} is not on the published timetable or the staff list.")

@app.get("/api/events")
@need("committee", "timetable")
def events_list():
    pub, who, _, every, err = _event_gate()
    if err: return err
    m = pub["model"]
    return jsonify(schedules=_with_away(exams_schedules.listing(_exams_today(), exams_make.published_at(pub), ("event",), None if every else who, cal=_exam_cal(pub), model=m), pub),
                   levels=m.get("levels") or [], classes=[[c["name"], c["level"]] for c in m.get("classes") or []],
                   calendar_ok=bool(_exam_cal(pub).get("terms")), people=[p["name"] for p in relief_staff(pub)] if every else [])

@app.post("/api/events")
@need("committee", "timetable")
def events_create(): return {"error": NO_NEW_EVENTS}, 410   # an old event still opens, changes and deletes; a new one is a special timetable

# ------------------------------------------------------------------------------------------------ special timetables
# A special timetable is made by a teacher for some classes, dates and periods, approved by the Events committee and
# laid over the main timetable (specials/). The routes only check rights and carry the rules' sentences; the rules live there.
ONLY_EE = "Only the Events committee can approve, send back, withdraw or hand it over."
STRONG_NEEDED = "Sign in with your password to approve."
READ_ONLY = "Read-only: the Events committee approves special timetables."
REV_CONFLICT = "Someone changed it since you opened it. Reload the page."
NO_SPECIAL = "That special timetable is not there any more."
ONLY_OWN_SPECIALS = "Sign in with your own code or password to make a special timetable."
SPECIAL_WRONG = "Something in the request could not be read. Reload the page and try again."
SPAN_TOO_LONG = "Pick dates no more than a year apart."
WITH_COMMITTEE = "It is with the Events committee: ask them to send it back or delete it."

def _special_gate():
    """-> (pub, who, every, err): who is the person's name (the shared committee code is "Timetable committee"); every is the
    Events committee right (it changes and approves every special timetable). Signed in by name, or the committee right (which
    only reads); anyone else is refused before any record is read"""
    pub = store.published()
    if not pub: return None, None, None, ({"error": NO_EXAMS_PUB}, 409)
    p = who()
    if p is None and not has("committee"): return None, None, None, ({"error": ONLY_OWN_SPECIALS}, 403)
    return pub, (p["name"] if p else "Timetable committee"), has("events"), None

def _special_access(sp, name, every):
    """"change" for the teacher in charge and the Events committee right, "read" for the committee right, else None"""
    if every or (who() is not None and sp.get("in_charge") == name): return "change"
    return "read" if has("committee") else None

def _special_ee():
    """None when this session may approve, send back, withdraw or hand over: the Events committee right and a password or Google
    sign-in; else the refusal. Asked before the record is read, so it says nothing about whether a record exists"""
    if not has("events"): return {"error": ONLY_EE}, 403
    if via() not in rights_table.STRONG: return {"error": STRONG_NEEDED}, 403

def _special_open(id, may="read"):
    """-> (pub, who, every, the record, None), or (None, None, None, None, the refusing answer): a record this session may not
    see is a 404 whether or not it exists; may "change" refuses the committee's read-only look with READ_ONLY"""
    pub, name, every, err = _special_gate()
    if err: return None, None, None, None, err
    sp = special_files.load(id)
    got = _special_access(sp, name, every) if sp else None
    if not got: return None, None, None, None, ({"error": NO_SPECIAL}, 404)
    if may == "change" and got != "change": return None, None, None, None, ({"error": READ_ONLY}, 403)
    return pub, name, every, sp, None

def _rev_given(b):
    got = b.get("rev", request.args.get("rev"))
    if isinstance(got, str) and got.isdecimal(): got = int(got)     # M7: isdigit() takes "²", which int() refuses
    return got

def _special_sync(saved):
    """relief's planned absences in step with the saved record: a fresh read of the published timetables (a pub read before the
    save lays nothing new), under the special timetables' lock (held by the caller) and then the exams lock"""
    fresh = store.published()
    with exams_schedules.editing(): _relief_sync(fresh, saved)

def _special_do(id, act, may="change", ee=False, what=None, sync=False):
    """one change to a special timetable: load it under the folder's lock, check the page's rev, run
    act(pub, record, who, now, body) -> extra answer fields (a ValueError is its sentence as a 400), save, write the history
    line (what: the entry's kind of step; its words are the record's log line) and answer {special, label, **extra}. Approved
    ones (and sync) then run the relief sync"""
    with special_files.editing():
        pub, name, every, err = _special_gate()
        if err: return err
        if ee and _special_ee(): return _special_ee()
        pub, name, every, sp, err = _special_open(id, may)
        if err: return err
        b = _exam_json()
        got = _rev_given(b)
        if not isinstance(got, int) or isinstance(got, bool) or got != sp.get("rev"): return {"error": REV_CONFLICT}, 409   # every route that saves needs the page's rev (the approver sees what they approve)
        try: extra = act(pub, sp, name, special_files._now(), b) or {}
        except ValueError as e: return {"error": str(e)}, 400
        except BAD_INPUT + (OverflowError,): return {"error": SPECIAL_WRONG}, 400
        saved = special_files.save(sp, name)
        if what:
            line = (saved.get("log") or [{}])[-1]
            _exams_entry(what, f"{saved['name']}: {line.get('what')}" + (f" ({line['detail']})" if line.get("detail") else ""), saved["id"], f"/specials/{saved['id']}")
        if sync or saved.get("status") in ("approved", "changes"): _special_sync(saved)
    return jsonify(dict(special=saved, label=special_rules.label(saved, _exams_today().isoformat()), **extra))

def _check_span(first, last):
    try: a, b = datetime.date.fromisoformat(str(first)), datetime.date.fromisoformat(str(last))
    except ValueError: return    # the rules say it is not a date
    if (b - a).days > 366: raise ValueError(SPAN_TOO_LONG)

def _special_others(sp):
    """the other special timetables a send or an approval is held against: a waiting one as it is now, any other as approved"""
    out = []
    for o in special_files.all_saved():
        if o.get("id") == sp["id"]: continue
        got = special_rules.as_laid(o) if o.get("status") == "waiting" else special_rules.as_approved(o)
        if got: out.append(got)
    return out

def _special_relief_counts():
    """{special id: lessons held in its live planned absences in relief}"""
    out = {}
    for r in relief_absences.all_records():
        e = r.get("exams")
        if r.get("cancelled") or not isinstance(e, dict) or e.get("kind") != "special": continue
        out[e.get("id")] = out.get(e.get("id"), 0) + sum(1 for x in r.get("lessons") or [] if isinstance(x, dict))
    return out

def _special_state(pub, sp, name, every):
    """what every page of a special timetable needs about the asker"""
    can = _special_access(sp, name, every) == "change"
    return dict(can_change=can, approver=has("events"), strong=via() in rights_table.STRONG, nobody_approves=not _events_committee(pub))

@app.get("/api/specials")
@need("committee", "timetable")
def specials_list():
    pub, name, every, err = _special_gate()
    if err: return err
    m, today = pub["model"], _exams_today().isoformat()
    mine = [s for s in special_files.all_saved() if _special_access(s, name, every)]
    counts = _special_relief_counts() if any(s.get("approved") for s in mine) else {}
    rows = [dict(id=s["id"], name=s["name"], in_charge=s.get("in_charge"), first=s["first"], last=s["last"], who=special_rules.who_text(s["who"]),
                 periods=special_rules.periods_text(s, m["NP"]), lessons=len(special_rules.lesson_rows(s)),
                 relief=counts.get(s["id"], 0) if s.get("approved") else 0, label=special_rules.label(s, today), status=s.get("status"),
                 can_change=_special_access(s, name, every) == "change") for s in sorted(mine, key=lambda s: (s["first"], s["name"]))]
    state = _special_state(pub, {}, name, every)
    return jsonify(specials=rows, can_make=who() is not None, approver=state["approver"], strong=state["strong"], nobody_approves=state["nobody_approves"],
                   levels=m.get("levels") or [], classes=[[c["name"], c["level"]] for c in m.get("classes") or []],
                   teachers=[p["name"] for p in relief_staff(pub)], times=[[exams_days.hhmm(a), exams_days.hhmm(b)] for a, b in exams_days.bounds(m)],
                   calendar_ok=bool(_exam_cal(pub).get("terms")))

@app.get("/api/specials/school-days")
@need("committee", "timetable")
def specials_school_days():
    pub, name, every, err = _special_gate()
    if err: return err
    first, last = request.args.get("first", ""), request.args.get("last", "")
    try: _check_span(first, last)
    except ValueError as e: return {"error": str(e)}, 400
    dates = special_rules.school_dates(pub["model"], _exam_cal(pub), first, last)
    return jsonify(dates=dates, text=special_rules.school_days_text(len(dates)))

class SpecialEnv(AppEnv):
    """plan.specialdesk's Env: one special timetable, for the chat beside its planner. Like AppEnv's, its methods read no request"""
    def __init__(self, snap, id):
        super().__init__(dict(snap, saved_by=snap["name"]))
        self.id = id

    def may(self):
        """the person may change this special timetable now (as _special_access says "change"), from the records read again, else Refused:
        the same sentence whether or not it is there. The shared committee code only reads, so it never may"""
        no = plan_steps.Refused(NO_SPECIAL)
        if self._snap["name"] is None: raise no
        got, sp = self._rights(no), special_files.load(self.id)
        if sp is None or not ("events" in got or sp.get("in_charge") == self._snap["name"]): raise no

    def special(self): return special_files.load(self.id)
    def label(self, sp): return special_rules.label(sp, self.today().isoformat())
    def clashes(self, sp):
        pub = self.pub()
        return plan_specialops.clashes(special_rules.refusals(sp, pub["model"], _exam_cal(pub), _special_others(sp)), pub["model"])

    def change(self, fn):
        """fn(the record, free) -> (an answer, the history's words, "" to save nothing), under the folder's lock and after may(); free(the record)
        is who is free, as .../blocks asks it. -> (the saved record or None, the answer). Refused from fn saves nothing"""
        with special_files.editing():
            self.may()
            pub, sp, known = self.pub(), self.special(), {}

            def free(s):
                asked = special_people.free_for(copy.deepcopy(s), known, special_blocks.parents_of(pub["model"]))
                def one(iso, name, b, bs):
                    if iso not in known: known[iso] = _special_people(pub, s, [iso]).get(iso) or {}
                    return asked(iso, name, b, bs)
                return one
            got, words = fn(sp, free)
            if not words: return None, got
            saved = special_files.save(sp, self.name)
            _exams_entry("edit", f"{saved['name']}: {words}", saved["id"], f"/specials/{saved['id']}", by_=dict(self._snap["by"], **{"as": plan_steps.BY.format(name=self.name)}))
            if saved.get("status") in ("approved", "changes"): _special_sync(saved)
        return saved, got

@app.post("/api/specials")
@need("committee", "timetable")
def specials_create():
    pub, name, every, err = _special_gate()
    if err: return err
    if who() is None: return {"error": ONLY_OWN_SPECIALS}, 403
    cal = _exam_cal(pub)
    if not cal.get("terms"): return {"error": exams_schedules.NO_CALENDAR}, 409
    b = _exam_json()
    try:
        in_charge = name
        if every and b.get("in_charge") not in (None, ""):
            _may_be_in_charge(pub, b.get("in_charge"))
            in_charge = b["in_charge"]
        _check_span(b.get("first"), b.get("last"))
        sp = special_rules.new(b.get("name"), b.get("who"), b.get("first"), b.get("last"), b.get("periods"), b.get("start"), name, in_charge, pub["model"], cal, special_files._now())
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT: return {"error": SPECIAL_WRONG}, 400
    return jsonify(special_files.save(sp, name)), 201

def _special_grid(pub, sp, iso):
    """one date as the page draws it: per class (the special timetable's classes first, then the model's others), per period, the
    main lesson there, whether the cell is in the special timetable (space), kept (the main lesson stays), the special lesson's id
    there (or None), whether something may go there (slot) and, on a usual recess or lunch, its name (brk)"""
    m, cal = pub["model"], _exam_cal(pub)
    d = special_rules.day_index(m, cal, iso)
    sc = special_rules.space(sp, m, cal, iso, place=True)
    changed = (sp.get("changed") or {}).get(iso) or {}
    held = {(c, q): x["id"] for x in sp.get("lessons") or [] if x["date"] == iso for c in x["classes"] for q in range(x["p"], x["p"] + x["n"])}
    main = {}     # (class, period) -> every main lesson there, in model order (a split cell holds several)
    for x in m["lessons"] if d is not None else ():
        if x["d"] == d:
            for c in x["classes"]:
                for q in range(x["p"], x["p"] + (x.get("n") or 1)): main.setdefault((c, q), []).append(x)
    ours = set(sp.get("classes") or [])     # its classes first, whatever the date
    order = [c for c in m.get("classes") or [] if c["name"] in ours] + [c for c in m.get("classes") or [] if c["name"] not in ours]
    classes = []
    for c in order:
        slots = special_rules.place_slots(m, c["name"], d) if d is not None else set()
        codes = (special_rules.day_codes(m, c["name"], d) or "") if d is not None else ""
        cells = []
        for q in range(m["NP"]):
            xs = main.get((c["name"], q)) or []
            inside = q in sc.get(c["name"], ())
            cells.append(dict(mains=[dict(id=x["id"], subject=x["subject"], teachers=x["teachers"], room=x["room"], group=x["group"]) for x in xs],   # id: the page merges periods in a row of the same lessons (R39)
                              space=inside, kept=inside and q not in (changed.get(c["name"]) or []), lesson=held.get((c["name"], q)), slot=q in slots))
            if codes[q:q + 1] in ("R", "U"): cells[-1]["brk"] = "Recess" if codes[q] == "R" else "Lunch"
        classes.append(dict(name=c["name"], level=c["level"], in_space=c["name"] in ours, periods=cells))
    return dict(date=iso, day=m["days"][d] if d is not None else None, classes=classes)

def _special_review(pub, sp):
    """what approving it would do to the main timetable (specials.review): laid with the other special timetables as they are laid
    (or waiting). Writes nothing. A fault gives None (one WARNING line): the page still opens, with its rev, to change or withdraw it"""
    try: return special_review.review(sp, pub, _exam_cal(pub), _special_others(sp), people=_special_people(pub, sp, sorted({x["date"] for x in sp["lessons"] if x.get("teachers")})))
    except Exception as e:
        print(f"WARNING: what a special timetable changes could not be worked out ({type(e).__name__})", file=sys.stderr, flush=True)
        return None

def _special_people(pub, sp, dates):
    """{date: who is free then and what holds the others (specials.people.day_people)}; {} after a fault (one WARNING line): nobody is
    said to be busy, and the page still opens and saves"""
    try:
        cal, records, links = _exam_cal(pub), relief_absences.all_records(), exams_relief_links.Links.load(pub, _exam_cal(pub))
        settings, others, staff = relief_settings.load(pub), _special_others(sp), relief_staff(pub)
        return {iso: special_people.day_people(pub, settings, records, links, sp, others, cal, iso, staff) for iso in dates}
    except Exception as e:
        print(f"WARNING: who is free for a special timetable could not be worked out ({type(e).__name__})", file=sys.stderr, flush=True)
        return {}

def _special_blocks(sp, iso):
    """the date's activities for the planner (specials.blocks); None after a fault (one WARNING line): the class page still opens"""
    try: return special_blocks.blocks_of(sp, iso)
    except Exception as e:
        print(f"WARNING: a special timetable's activities could not be read ({type(e).__name__})", file=sys.stderr, flush=True)
        return None

def _own_name():
    """-> (the person's name, None), or (None, the refusal) for a session that is nobody's"""
    return (who()["name"], None) if who() is not None else (None, ({"error": ONLY_OWN_SPECIALS}, 403))

def _templates_answer(name): return jsonify(templates=special_templates.visible(name), school=has("events"))

@app.get("/api/special-templates")
@need("committee", "timetable")
def special_templates_list():
    """the templates this person may use: the ready ones, the school's and their own"""
    name, err = _own_name()
    return err or _templates_answer(name)

@app.post("/api/special-templates")
@need("committee", "timetable")
def special_templates_save():
    """keep a special timetable's activities as this person's template: {special, name}"""
    name, err = _own_name()
    if err: return err
    b = _exam_json()
    pub, _, _, sp, err = _special_open(b.get("special"))
    if err: return err
    try: special_templates.save(sp, pub["model"], b.get("name"), name)
    except ValueError as e: return {"error": str(e)}, 400
    return _templates_answer(name)

@app.delete("/api/special-templates/<id>")
@need("committee", "timetable")
def special_templates_delete(id): return _template_change(id, None)

@app.post("/api/special-templates/<id>/school")
@need("committee", "timetable")
def special_templates_school(id):
    """{school: true or false}: a template for everyone, for the Events committee to say"""
    return _template_change(id, _exam_json().get("school") is True)

def _template_change(id, school):
    name, err = _own_name()
    if err: return err
    try: special_templates.change(id, name, has("events"), school)
    except ValueError as e: return {"error": str(e)}, 400
    return _templates_answer(name)

PLAN_DATES = 20      # who is free is worked out for this many dates at once; past it, for the date asked
@app.get("/api/specials/<id>/plan")
@need("committee", "timetable")
def specials_plan(id):
    """everything the planner draws, for all the dates at once, so that dragging never waits for the server"""
    pub, name, every, sp, err = _special_open(id)
    if err: return err
    m, cal, st, dates = pub["model"], _exam_cal(pub), _special_state(pub, sp, name, every), sorted(sp["days"])
    asked = dates if len(dates) <= PLAN_DATES else [d for d in dates if d == request.args.get("date")] or dates[:1]
    people = _special_people(pub, sp, asked) if st["can_change"] else {}
    empty = special_people.empties(sp)
    days = {}
    for iso in dates:
        sc, d = special_rules.space(sp, m, cal, iso, place=True), special_rules.day_index(m, cal, iso)
        days[iso] = dict(blocks=_special_blocks(sp, iso) or [], people=people.get(iso), empty=empty.get(iso) or {},
                         codes={c: special_rules.day_codes(m, c, d) or "" for c in sp["classes"]}, place={c: sorted(q) for c, q in sc.items()})
    ours = set(sp["classes"])
    return jsonify(special={k: sp.get(k) for k in ("id", "name", "who", "in_charge", "first", "last", "start", "status", "classes", "link")}, rev=sp.get("rev"),
                   note=sp.get("note") or "", checked=(sp.get("checked") or {}).get("lines") or [],
                   label=special_rules.label(sp, _exams_today().isoformat()), days=days, clashes=special_rules.refusals(sp, m, cal, _special_others(sp)),
                   unsent=sp.get("status") != "waiting" and special_rules.fp(sp) != special_rules.fp(sp.get("approved") or {}),
                   parents=special_blocks.parents_of(m), homes=special_blocks.homes_of(m), rooms=[[r["name"], r.get("kind") or ""] for r in m.get("rooms") or []], room_parts=m.get("room_parts") or {},
                   levels=[[lv, [c["name"] for c in m["classes"] if c["level"] == lv and c["name"] in ours]] for lv in m.get("levels") or [] if any(c["level"] == lv and c["name"] in ours for c in m["classes"])],
                   times=[[exams_days.hhmm(a), exams_days.hhmm(b)] for a, b in exams_days.bounds(m)], ai=plan_ai.enabled() and st["can_change"] and who() is not None, **st)

@app.post("/api/specials/<id>/template")
@need("committee", "timetable")
def specials_template(id):
    """a template on this special timetable's dates, from {date} on: {days, gone}. It saves nothing: the page sends the days to .../blocks"""
    pub, name, every, sp, err = _special_open(id, "change")
    if err: return err
    b = _exam_json()
    dates = sorted(sp["days"])
    if b.get("date") is not None: dates = [d for d in dates if d >= str(b["date"])]
    try: return jsonify(special_templates.fill(special_templates.find(b.get("template"), name), sp, pub["model"], _exam_cal(pub), dates))
    except ValueError as e: return {"error": str(e)}, 400

@app.post("/api/specials/sheet")
@need("committee", "timetable")
def specials_sheet():
    """an Excel programme sheet read into the planner's activities (specials.sheet). It saves nothing: the page shows what was read,
    then sends the days it is told to put in to .../blocks"""
    pub, name, every, err = _special_gate()
    if err: return err
    if who() is None: return {"error": ONLY_OWN_SPECIALS}, 403
    f = request.files.get("file")
    if not f: return {"error": "Choose the Excel sheet to read."}, 400
    try: return jsonify(special_sheet.read(f.read(special_sheet.SIZE_MOST + 1), pub["model"], _exam_cal(pub), exams_days.bounds(pub["model"]), request.form.get("tab") or None))
    except ValueError as e: return {"error": str(e)}, 400

@app.get("/api/specials/<id>")
@need("committee", "timetable")
def specials_get(id):
    pub, name, every, sp, err = _special_open(id)
    if err: return err
    iso = request.args.get("date") or (sorted(sp["days"]) or [sp["first"]])[0]
    try: datetime.date.fromisoformat(iso)
    except ValueError: return {"error": BAD_DATE}, 400
    st = _special_state(pub, sp, name, every)
    unsent = sp.get("status") == "approved" and bool(sp.get("approved")) and special_rules.fp(sp) != special_rules.fp(sp["approved"])   # W5: Send's test (M8)
    return jsonify(special=sp, rev=sp.get("rev"), label=special_rules.label(sp, _exams_today().isoformat()), review=_special_review(pub, sp), unsent=unsent,
                   grid=_special_grid(pub, sp, iso), blocks=_special_blocks(sp, iso), parents=special_blocks.parents_of(pub["model"]),
                   people=_special_people(pub, sp, [iso]).get(iso) if st["can_change"] and iso in sp["days"] else None, empty=special_people.empties(sp).get(iso) or {},
                   homes=special_blocks.homes_of(pub["model"]), readonly=not st["can_change"],
                   teachers=[p["name"] for p in relief_staff(pub)], rooms=[r["name"] for r in pub["model"].get("rooms") or []],
                   times=[[exams_days.hhmm(a), exams_days.hhmm(b)] for a, b in exams_days.bounds(pub["model"])],
                   levels=pub["model"].get("levels") or [], classes=[[c["name"], c["level"]] for c in pub["model"].get("classes") or []], **st)   # levels, classes: the Change form's ticks (as the list's)

def _sp_put(pub, sp, name, now, b):
    for k in ("name", "first", "last"):
        if b.get(k) is not None and not isinstance(b[k], str): raise ValueError(SPECIAL_WRONG)
    _check_span(b.get("first") or sp["first"], b.get("last") or sp["last"])
    periods = ([0, pub["model"]["NP"] - 1] if b["periods"] is None else b["periods"]) if "periods" in b else None   # null: whole days; absent: keep each date's
    return dict(dropped=special_rules.set_space(sp, pub["model"], _exam_cal(pub), b.get("name"), b.get("who"), b.get("first"), b.get("last"), periods))

@app.put("/api/specials/<id>")
@need("committee", "timetable")
def specials_put(id): return _special_do(id, _sp_put)

def _sp_day(pub, sp, name, now, b):
    return dict(dropped=special_rules.set_day(sp, pub["model"], _exam_cal(pub), b.get("date"), b.get("periods")))

@app.post("/api/specials/<id>/day")
@need("committee", "timetable")
def specials_day(id): return _special_do(id, _sp_day)

def _sp_lesson_add(pub, sp, name, now, b):
    if not isinstance(b.get("lesson"), dict) or not isinstance(b.get("frees") or {}, dict): raise ValueError(SPECIAL_WRONG)
    return dict(lesson=special_rules.put_lesson(sp, pub["model"], _exam_cal(pub), b["lesson"], b.get("frees") or None))

@app.post("/api/specials/<id>/lessons")
@need("committee", "timetable")
def specials_lessons_add(id): return _special_do(id, _sp_lesson_add)

@app.delete("/api/specials/<id>/lessons/<lid>")
@need("committee", "timetable")
def specials_lesson_delete(id, lid):
    def act(pub, sp, name, now, b):
        n = int(lid) if lid.isdigit() else None
        if not any(x["id"] == n for x in sp["lessons"]): raise ValueError(special_rules.NO_LESSON)
        special_rules.drop_lesson(sp, n, pub["model"], _exam_cal(pub))
    return _special_do(id, act)

def _sp_cells(pub, sp, name, now, b):
    if not isinstance(b.get("kept"), bool) or not isinstance(b.get("periods"), list): raise ValueError(SPECIAL_WRONG)
    special_rules.set_cells(sp, pub["model"], _exam_cal(pub), b.get("date"), b.get("class"), b["periods"], b["kept"])

@app.post("/api/specials/<id>/cells")
@need("committee", "timetable")
def specials_cells(id): return _special_do(id, _sp_cells)

def _sp_copy_day(pub, sp, name, now, b):
    if not isinstance(b.get("to"), list): raise ValueError(SPECIAL_WRONG)
    special_rules.copy_day(sp, pub["model"], _exam_cal(pub), b.get("from"), b["to"])

@app.post("/api/specials/<id>/copy-day")
@need("committee", "timetable")
def specials_copy_day(id): return _special_do(id, _sp_copy_day)

def _sp_blocks(pub, sp, name, now, b):
    if not isinstance(b.get("days"), dict) or not isinstance(b.get("fresh") or [], list): raise ValueError(SPECIAL_WRONG)
    fresh = b.get("fresh") or []
    people = _special_people(pub, sp, sorted(d for d in b["days"] if d in sp["days"]))
    free = special_people.free_for(copy.deepcopy(sp), people, special_blocks.parents_of(pub["model"]), fresh)
    numbers = special_blocks.set_days(sp, pub["model"], _exam_cal(pub), b["days"], fresh, free)
    return dict(numbers=numbers, empty={d: special_people.empties(sp).get(d) or {} for d in b["days"]}, clashes=special_rules.refusals(sp, pub["model"], _exam_cal(pub), _special_others(sp)))

@app.post("/api/specials/<id>/blocks")
@need("committee", "timetable")
def specials_blocks(id): return _special_do(id, _sp_blocks)

def _sp_send(pub, sp, name, now, b):
    special_rules.send(sp, name, now, special_rules.refusals(sp, pub["model"], _exam_cal(pub), _special_others(sp)))

@app.post("/api/specials/<id>/send")
@need("committee", "timetable")
def specials_send(id): return _special_do(id, _sp_send, what="send")

def _sp_approve(pub, sp, name, now, b):
    special_rules.approve(sp, name, now, special_rules.refusals(sp, pub["model"], _exam_cal(pub), _special_others(sp)))

@app.post("/api/specials/<id>/approve")
@need("committee", "timetable")
def specials_approve(id): return _special_do(id, _sp_approve, ee=True, what="approve")

def _sp_send_back(pub, sp, name, now, b): special_rules.send_back(sp, b.get("note"), name, now)

@app.post("/api/specials/<id>/send-back")
@need("committee", "timetable")
def specials_send_back(id): return _special_do(id, _sp_send_back, ee=True, what="send-back")

def _sp_withdraw(pub, sp, name, now, b): special_rules.withdraw(sp, name, now)

@app.post("/api/specials/<id>/withdraw")
@need("committee", "timetable")
def specials_withdraw(id): return _special_do(id, _sp_withdraw, ee=True, what="withdraw", sync=True)

def _sp_link(pub, sp, name, now, b):
    if not isinstance(b.get("link"), str): raise ValueError(SPECIAL_WRONG)
    special_rules.set_link(sp, b["link"], name, now)

@app.post("/api/specials/<id>/link")
@need("committee", "timetable")
def specials_link(id): return _special_do(id, _sp_link)

def _sp_in_charge(pub, sp, name, now, b):
    _may_be_in_charge(pub, b.get("name"))
    special_rules.set_in_charge(sp, b["name"], name, now)

@app.post("/api/specials/<id>/in-charge")
@need("committee", "timetable")
def specials_in_charge(id): return _special_do(id, _sp_in_charge, ee=True, what="in-charge", sync=True)

@app.delete("/api/specials/<id>")
@need("committee", "timetable")
def specials_delete(id):
    with special_files.editing():
        pub, name, every, sp, err = _special_open(id, "change")
        if err: return err
        if request.args.get("rev") != str(sp.get("rev")): return {"error": REV_CONFLICT}, 409
        if sp.get("approved"): return {"error": special_rules.WITHDRAW_FIRST}, 409
        if not every and sp.get("status") not in ("draft", "withdrawn"): return {"error": WITH_COMMITTEE}, 403   # a sent one is the committee's until it is sent back
        special_files.delete(id)
    _exams_entry("delete", f"{sp['name']}: deleted", sp["id"], "/specials")   # M3: as an exam's or event's; it is gone, so the entry links to the list
    return {"ok": True}

@app.get("/api/events/<id>")
@need("committee", "timetable")
def events_get(id):
    pub, who, s, _, err = _event_gate(id)
    return err or jsonify(s)

@app.put("/api/events/<id>")
@need("committee", "timetable")
def events_put(id):
    with exams_schedules.editing():   # from loading to saving: what is kept is what is stored now
        pub, who, old, _, err = _event_gate(id)
        if err: return err
        stale = _stale_rev(old, _exam_json(), event=True)
        if stale: return stale
        new = dict(_exam_json(), **{k: old.get(k) for k in EVENT_KEEPS})
        new["log"] = old.get("log") or []
        saved, bad = _save_exam(new, pub, who, "edit", "changed", event=True)
    return bad or jsonify(saved)

@app.delete("/api/events/<id>")
@need("committee", "timetable")
def events_delete(id):
    with exams_schedules.editing():
        pub, who, s, _, err = _event_gate(id)
        if err: return err
        if s.get("approved"): return {"error": ON_SITE}, 409
        exams_schedules.delete(id)
    _exams_entry("delete", f"{s.get('name')}: deleted", s.get("id"), "/exams")   # the event is gone: the entry links to the list
    return {"ok": True}

def _event_view_reply(pub, s):
    try: return jsonify(_event_view(pub, s))
    except ValueError as e: return {"error": str(e)}, 400
    except BAD_INPUT + (IndexError,): return {"error": exams_schedules.EVENT_WRONG}, 400

@app.get("/api/events/<id>/view")
@need("committee", "timetable")
def events_view(id):
    pub, who, s, _, err = _event_gate(id)
    return err or _event_view_reply(pub, s)

@app.post("/api/events/<id>/fill")
@need("committee", "timetable")
def events_fill(id):
    with exams_schedules.editing():
        pub, who, s, _, err = _event_gate(id)
        if err: return err
        b = _exam_json()
        try:
            names = b.get("names") or []
            if not isinstance(names, list) or not all(isinstance(x, str) for x in names) or not isinstance(b.get("dept") or "", str): raise ValueError(exams_schedules.EVENT_WRONG)
            classes = b.get("classes") or []
            if not isinstance(classes, list) or not all(isinstance(x, str) for x in classes): raise ValueError(exams_schedules.EVENT_WRONG)
            added = exams_events.fill(pub, _exam_cal(pub), s, b.get("way"), b.get("dept") or "", names, classes)
            if not added: return jsonify(s)   # nobody to add: nothing changes, so a sent event keeps its fingerprint
            s["going"] = list(s.get("going") or []) + added
            s["going_by"] = b["way"]
        except ValueError as e: return {"error": str(e)}, 400
        except BAD_INPUT: return {"error": exams_schedules.EVENT_WRONG}, 400
        saved, bad = _save_exam(s, pub, who, "fill", f"{len(added)} added to the people going ({EVENT_FILLS[b['way']]})", event=True)
    return bad or jsonify(saved)

# how the history names each way of filling the going list
EVENT_FILLS = {"form teachers": "the form teachers", "teachers then": "the teachers who would teach them then",
               "department": "a department", "people": "picked people"}

def _event_send(pub, s, by, now, b):
    others, busy = _event_others(pub, s)
    if exams_programme.is_programme(s): s["published_at"] = exams_make.published_at(pub)   # the publish the programme is sent for: without it every sent programme would read as published again
    exams_approval.send(s, pub["model"], by, now, False, exams_events.send_errors(pub, _exam_cal(pub), s, busy, others))

def _event_free(pub, s, away=None, dates=()):
    """who may stand in for someone going with the approved event: the names relief finds free then (freed, then free, then those in a teacher-only period).
    A programme: free over the away person's own activities on dates; with no away person or no dates, nobody"""
    ap = exams_approval.as_schedule(s)
    if ap is None: raise ValueError(exams_approval.NOT_ON_SITE)
    if exams_programme.is_programme(ap) and not (away and dates): return dict(freed=[], free=[], period=[])
    return exams_events.who_free(pub, _exam_cal(pub), ap, exams_schedules.elsewhere(s.get("id"), pub["model"], own=ap), away, dates)

def _event_away(pub, s, by, now, b):
    away, name, dates = b["away"], b["name"], b.get("dates")
    if not all(isinstance(x, str) for x in (away, name)): raise ValueError(exams_schedules.EVENT_WRONG)
    if exams_programme.is_programme(exams_approval.as_schedule(s) or s):
        if not isinstance(dates, list) or not all(isinstance(x, str) for x in dates): raise ValueError(exams_schedules.EVENT_WRONG)
        if dates and name not in {c["name"] for g in ("freed", "free", "period") for c in _event_free(pub, s, away, dates)[g]}: raise ValueError("%s is not free then." % name)
        exams_approval.stand_in(s, away, name, dates, by, now, pub["model"])   # an empty list is refused there ("Pick at least one day.")
        return
    if dates is not None: raise ValueError(exams_schedules.EVENT_WRONG)
    if name not in {c["name"] for g in ("freed", "free", "period") for c in _event_free(pub, s)[g]}: raise ValueError("%s is not free then." % name)
    exams_approval.replace_going(s, away, name, by, now)

def _event_stand_in_off(pub, s, by, now, b):
    away, date = b["away"], b["date"]
    if not all(isinstance(x, str) for x in (away, date)): raise ValueError(exams_schedules.EVENT_WRONG)
    if not exams_programme.is_programme(exams_approval.as_schedule(s) or s): raise ValueError(exams_schedules.EVENT_WRONG)
    exams_approval.stand_in_off(s, away, date, by, now)

@app.get("/api/events/<id>/review")
@need("committee", "timetable")
def events_review_get(id):
    pub, who, s, _, err = _event_gate(id)
    return err or _event_review_reply(pub, s)

@app.post("/api/events/<id>/send")
@need("committee", "timetable")
def events_send(id): return _exam_approval(id, _event_send, "send", check=True, event=True)

@app.post("/api/events/<id>/approve")
@need("committee", "timetable")
def events_approve(id): return _exam_approval(id, _act_approve, "approve", approver=True, event=True)

@app.post("/api/events/<id>/send-back")
@need("committee", "timetable")
def events_send_back(id): return _exam_approval(id, _act_send_back, "send-back", approver=True, event=True)

@app.post("/api/events/<id>/withdraw")
@need("committee", "timetable")
def events_withdraw(id): return _exam_approval(id, _act_withdraw, "withdraw", approver=True, event=True)

@app.post("/api/events/<id>/away")
@need("committee", "timetable")
def events_away(id): return _exam_approval(id, _event_away, "away", event=True)

@app.post("/api/events/<id>/stand-in-off")
@need("committee", "timetable")
def events_stand_in_off(id): return _exam_approval(id, _event_stand_in_off, "away", event=True)   # {away, date}: away is back, their stand-in goes

@app.post("/api/events/<id>/handled")
@need("committee", "timetable")
def events_handled(id):
    with exams_schedules.editing():
        pub, who, s, _, err = _event_gate(id)
        return err or _handled(pub, who, s, True)

def _event_in_charge(pub, s, by, now, b):
    _may_be_in_charge(pub, b.get("name"))
    exams_approval.set_in_charge(s, b["name"], by, now)

@app.post("/api/events/<id>/in-charge")
@need("committee", "timetable")
def events_in_charge(id):
    """{name}: the timetable committee gives the event to another teacher in charge, at once (exams.approval.set_in_charge)"""
    return _exam_approval(id, _event_in_charge, "in-charge", approver=ONLY_GIVES, event=True)

@app.get("/api/events/<id>/who")
@need("committee", "timetable")
def events_who(id):
    pub, who, s, _, err = _event_gate(id)
    if err: return err
    dates = [x.strip() for x in (request.args.get("dates") or "").split(",") if x.strip()]
    try: return jsonify(_event_free(pub, s, request.args.get("away") or None, dates))
    except ValueError as e: return {"error": str(e)}, 400

startup_log()
try: import names_clean; names_clean.run()                      # once: the files saved before names were left out lose them (a clean cut short finishes in the background)
except Exception as e: print("warning: the clean of student names did not finish (" + type(e).__name__ + ")", file=sys.stderr, flush=True)
try: import notes_clean; notes_clean.run()                      # once, after that: a student's name in the setup's notes sheet
except Exception as e: print("warning: the clean of the notes sheet did not finish (" + type(e).__name__ + ")", file=sys.stderr, flush=True)
move_relief_lists()
try: students.resume_files()                                     # the files to download, if a restart found them behind a student change or made by an older look of the printouts
except Exception as e: print("warning: the files to download were not resumed (" + type(e).__name__ + ")", file=sys.stderr)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)
