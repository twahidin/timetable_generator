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
import json
import os
import time
import urllib.error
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
    return dict(sub=sub, name=name.strip()[:200], username=str(got.get("username") or "")[:200], role=str(got.get("role") or ""))


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read(200_000).decode())
    except (urllib.error.URLError, ValueError, OSError): return None


def local_path(nxt):
    """where to go after signing in: a path on this site only (never another site's address), else the home page"""
    n = nxt if isinstance(nxt, str) else ""
    if not n.startswith("/") or n.startswith("//") or "\\" in n or any(ord(c) < 32 for c in n) or len(n) > 300: return "/home"
    return "/home" if n == "/" or n.startswith("/login") else n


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
