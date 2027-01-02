"""Signing in from the school's hub (CTSS Hub): the hub signs a person in here without a second password.

The hub gives its signed-in user a token that works once and for five minutes, made for this app, and opens
/login/hub with it. This app asks the hub what the token says (`verify`), server to server, so the token is spent and
nothing here holds the hub's key. HUB_API_URL (the hub API's address) turns it on; without it the route is off.

Who the hub's user is here is a link on their record (`hub`: the hub's own id for the user, never a name or a
username, which each system sets by itself). A link is made once: by the person, who signs in here with their
password right after arriving from the hub and then says Yes when asked whether the hub account named is theirs, or by
an admin on /admin/hub from the list of hub users waiting. A personal code never makes one: the hub session becomes a
strong one (accounts/rights.py), and a code slip must not. A password alone never makes one either: a hub link can be
sent to someone else, so the page asks, by the hub account's name, before linking.

A student comes the same way from the student app and needs no link: the hub username is the Student ID on step 8
(the school puts it there), and the session is a personal code's, their own timetable and nothing else.
"""
import datetime
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

TARGET = "timetable-app"      # the token's `target`: the hub makes it for this app only (a token for another tool is refused)
SESSION = 12 * 3600           # a hub session's length: coming in again is one click on the hub
LINK_WINDOW = 15 * 60         # how long after arriving the person may still be asked to link
WAITING_KEPT = 300            # hub users waiting for an admin: the newest are kept
WAITING_DAYS = 60


def api():
    """the hub API's address, without its last slash; "" when hub sign-in is off"""
    u = (os.environ.get("HUB_API_URL") or "").strip().rstrip("/")
    return u if u.startswith(("https://", "http://")) else ""


def on():
    return bool(api())


def verify(token, post=None):
    """what the hub says about a token: dict(sub, name, username, role), or None when it is refused, spent, made for
    something else, or the hub cannot be reached. post: the sender, for tests"""
    if not on() or not isinstance(token, str) or not token or len(token) > 4000: return None
    try: got = (post or _post)(api() + "/auth/verify", {"token": token})
    except Exception: return None
    if not isinstance(got, dict) or got.get("target") != TARGET: return None
    sub, name = got.get("user_id"), got.get("name")
    if not (isinstance(sub, str) and sub and len(sub) <= 100 and isinstance(name, str) and name.strip()): return None
    words = lambda v: [x.strip()[:200] for x in v if isinstance(x, str) and x.strip()][:200] if isinstance(v, list) else []
    return dict(sub=sub, name=name.strip()[:200], username=str(got.get("username") or "")[:200], role=str(got.get("role") or ""),
                groups=words(got.get("groups")), lead_depts=words(got.get("lead_depts")))


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read(200_000).decode())
    except (urllib.error.URLError, ValueError, OSError): return None


def key_ok(sent):
    """the hub's own calls (not a person's): the header it sends is HUB_API_KEY, 24 characters or more. With no key set
    every call is refused"""
    key = (os.environ.get("HUB_API_KEY") or "").strip()
    return len(key) >= 24 and isinstance(sent, str) and hmac.compare_digest(key.encode(), sent.strip().encode())


def local_path(nxt):
    """where to go after signing in: a path on this site only (never another site's address), else the home page. "/" is
    the committee page (the hub's Timetable Builder link): whoever may not see the setup is sent on to their own page by it"""
    n = nxt if isinstance(nxt, str) else ""
    if not n.startswith("/") or n.startswith("//") or "\\" in n or any(ord(c) < 32 for c in n) or len(n) > 300: return "/home"
    return "/home" if n.startswith("/login") else n


TABS = ("mine", "ask", "away", "covering", "hours", "today", "inbox", "ahead", "plan", "load", "summary", "staff")    # of the relief page (static/relief.html)
_RELIEF = re.compile(r"(https?://[^/?#]+)/relief(?:\?week=(\d{4}-\d{2}-\d{2}))?#(%s)" % "|".join(TABS))


def site():
    """the address people open the hub at (HUB_URL), without its last slash; "" when it is not set, is not https:// and a
    host name alone, or hub sign-in is off"""
    u = (os.environ.get("HUB_URL") or "").strip().rstrip("/")
    return u if on() and re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?", u) else ""


def opening(path):
    """the hub's page that signs its user in here and opens path, or "" (site)"""
    return f"{site()}/go/timetable?to={urllib.parse.quote(path, safe='')}" if site() else ""



def name():
    """what this school calls its hub (HUB_NAME, "the Innovation Hub"), at most 40 characters; "the hub" when not set"""
    return " ".join((os.environ.get("HUB_NAME") or "").split())[:40] or "the hub"


def through(url):
    """a Telegram button's address: one of a tab of the relief page becomes /relief/open/<tab> (app.py relief_open), which lets
    in whoever is signed in and sends the rest through the hub (what follows a # never reaches a server, so it could not know the
    tab). Any other address, and every one while the hub has no address here, stays as it is"""
    m = _RELIEF.fullmatch(str(url)) if site() else None
    return f"{m[1]}/relief/open/{m[3]}" + (f"?week={m[2]}" if m[2] else "") if m else url


def linked(data, sub):
    """the name whose record holds this hub user, or None"""
    for n, r in data["people"].items():
        if isinstance(r, dict) and r.get("hub") == sub: return n
    return None


def wait(d, user, now=None):
    """inside an update: a hub user with no link here is noted for the admin (their hub name and username, and when)"""
    w = d["hub_waiting"]
    w[user["sub"]] = dict(name=user["name"], username=user["username"], at=now or time.time())
    old = (now or time.time()) - WAITING_DAYS * 86400
    for k in [k for k, v in w.items() if not isinstance(v.get("at"), (int, float)) or v["at"] < old]: del w[k]
    for k in sorted(w, key=lambda k: w[k]["at"])[:-WAITING_KEPT]: del w[k]


def link(d, record, name, sub):
    """inside an update: name's record takes the hub user (one record a hub user, one hub user a record). -> False when
    another record already holds this hub user, or this record another hub user"""
    other = linked(d, sub)
    if other is not None and other != name: return False
    r = d["people"].get(name)
    if not isinstance(r, dict): r = d["people"][name] = record(d, name)
    if r.get("hub") not in (None, sub): return False
    r["hub"] = sub
    d["hub_waiting"].pop(sub, None)
    return True


MANY_MAX = 400                # lines one paste may hold


def pairs(text):
    """the Hub sign-in page's paste, one link a line: the hub's user id, then a tab or a comma, then the person's name here.
    -> ([(sub, name)], [the lines that are not that]). Empty lines are left out"""
    got, bad = [], []
    for line in str(text or "").splitlines()[:MANY_MAX]:
        if not line.strip(): continue
        sub, sep, name = line.partition("\t") if "\t" in line else line.partition(",")
        sub, name = sub.strip(), " ".join(name.split())
        if sep and sub and name and len(sub) <= 100 and " " not in sub: got.append((sub, name))
        else: bad.append(line.strip()[:120])
    return got, bad


def link_many(d, record, staff, wanted):
    """inside an update: each (hub user, name) linked as link does, for names on the staff list only.
    -> (the names linked now, the names that already held that hub user, [(name, why not)])"""
    made, same, no = [], [], []
    for sub, name in wanted:
        if name not in staff: no.append((name, "not on the staff list")); continue
        if isinstance(d["people"].get(name), dict) and d["people"][name].get("hub") == sub: same.append(name); continue
        if link(d, record, name, sub): made.append(name)
        else: no.append((name, "that hub account or this person is already linked to another"))
    return made, same, no


def unlink(d, name):
    """inside an update: the link goes and the person's sessions end (n is raised). -> True when there was one"""
    r = d["people"].get(name)
    if not isinstance(r, dict) or not r.get("hub"): return False
    r["hub"] = None
    r["n"] = (r.get("n") if isinstance(r.get("n"), int) else 0) + 1
    return True


def same_name(a, b):
    """the admin page's suggestion only (never a link by itself): the two names read the same, case and spacing aside"""
    f = lambda s: " ".join(str(s or "").lower().split())
    return bool(f(a)) and f(a) == f(b)


# ------------------------------------------------------------------------------------------------ the hub decides the roles
# With HUB_ROLES=on, each sign-in from the hub sets the person's record from what the hub says about them, so the school
# keeps its staff roles in one place (the hub's User Management) and the admin page here shows the result. What the hub
# says nothing about stays as it is: the Timetable options tick, the note, "switched off", the username and password.
# It is off unless HUB_ROLES says on, because the first sign-in takes away every committee tick the hub does not know
# about: fill the hub's groups first.
#
#   the hub                                        here
#   role school_leader                             group School leader
#   role smc, or leads a department group          group HOD (SH stays SH), departments = the hub's that step 4 also has
#   role teacher / executive                       group Teacher / Executive
#   role admin                                     Timetable committee and Admin; the group stays
#   group timetable-team                           Timetable committee
#   group relief                                   Relief team
#   group exam-committee / events-committee        Exam committee / Events committee, until 30 days from now, renewed
#                                                  at each sign-in from the hub (so it ends by itself once they leave)
TIMETABLE_GROUP, RELIEF_GROUP, EXAMS_GROUP, EVENTS_GROUP = "timetable-team", "relief", "exam-committee", "events-committee"
DATED_DAYS, DATED_RENEW = 30, 14


def roles_on():
    return on() and (os.environ.get("HUB_ROLES") or "").strip().lower() in ("on", "1", "yes", "true")


def roles(user, rec, school_depts, today, last_admin=False):
    """what the hub's user makes of a record: dict(group, depts, extras) with only the fields the hub decides (extras:
    timetable, admin, relief, exams, events). last_admin: they are the only admin here, and stay one whatever the hub
    says, so the admin page is never left with nobody"""
    role, groups, leads = user["role"], set(user["groups"]), user["lead_depts"]
    group, depts = rec["group"], list(rec["depts"])
    if role == "school_leader": group = "leader"
    elif leads or role == "smc": group = group if group in ("hod", "sh") else "hod"
    elif role in ("teacher", "executive"): group = role
    if group in ("hod", "sh"):
        mine = [d for d in school_depts if any(same_name(d, x) for x in leads)]
        if mine: depts = mine          # a hub department step 4 does not have is not a department here: theirs stay
    admin = role == "admin" or (last_admin and bool(rec["extras"].get("admin")))
    def until(slug, now):
        if slug not in groups: return None
        keep = (today + datetime.timedelta(days=DATED_RENEW)).isoformat()
        return now if isinstance(now, str) and now >= keep else (today + datetime.timedelta(days=DATED_DAYS)).isoformat()
    return dict(group=group, depts=depts, extras=dict(
        timetable=TIMETABLE_GROUP in groups or admin, admin=admin, relief=RELIEF_GROUP in groups,
        exams=until(EXAMS_GROUP, rec["extras"].get("exams")), events=until(EVENTS_GROUP, rec["extras"].get("events"))))


def set_roles(d, record, name, want):
    """inside an update: the record takes `want` (from roles()). -> the changes, for the History"""
    r = d["people"].get(name)
    if not isinstance(r, dict): r = d["people"][name] = record(d, name)
    was, out = record(d, name), []
    def put(field, old, new):
        if old != new: out.append(dict(name=name, field=field, was=old, now=new))
    put("group", was["group"], want["group"]); r["group"] = want["group"]
    put("depts", list(was["depts"]), list(want["depts"])); r["depts"] = list(want["depts"])
    ex = r["extras"] if isinstance(r.get("extras"), dict) else {}
    for k, v in want["extras"].items():
        put(k, was["extras"].get(k), v); ex[k] = v
    r["extras"] = ex
    return out
