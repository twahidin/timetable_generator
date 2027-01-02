"""The emails: the day's absences to the staff chosen for it, whatever their role, and a reporting officer's messages when they are not on Telegram. The
hub sends them (its POST /timetable-app/email): this app says what and to whom, by hub user id, with the key the two share, and does not
know their addresses. The day's email alone also goes to addresses typed in Relief settings (mails), for those with no Google account on the hub: at
DOMAINS and nowhere else, which the hub holds to as well, as the email says who is away and why. All are off until somebody switches them on in Relief settings (relief/mailweb.py).

The day's email: once a day at its time (daily). Every school day, "Nobody is away" too; another weekday only when somebody is; never on a
weekend. It has a key of its day, and the hub sends one key to one person once, so asking again after a lost answer makes no second copy.
What failed is asked again every RETRY minutes for an hour; then the settings say so and the relief team is told on Telegram. When the
app was down at the time it goes when it is back, until noon. The day is done (state "done") once all are answered or the hour is over.

A reporting officer's (officers): the words the bot would send (tell.due) for those who are not on Telegram, made of absences sent since it was
switched on; each once ("told").

What is kept (PATH): the switches, the time, who was chosen, the addresses typed in, how the last one went, and which messages went. No text is kept, and neither
it nor an address is logged. tick, every minute from a thread of its own (start), so that a slow hub holds up nothing else; it never raises."""
import datetime, hashlib, json, logging, os, re, threading, urllib.error, urllib.request

import store
import student_names as _hub
from accounts import people as _accounts
from relief import absences as _absences
from relief import away as _away
from relief import dayreport as _dayreport
from relief import fill as _fill
from relief import hours as _hours
from relief import links as _links
from relief import report as _report
from relief import settings as _settings
from relief import tell as _tell
from relief import words

PATH = os.path.join(store.DATA, "relief", "email.json")
AT, NOON = "08:00", "12:00"
RETRY, GIVE_UP = datetime.timedelta(minutes=5), datetime.timedelta(minutes=60)
BATCH = 10                    # people in one call: the hub takes at most 20, and up to 40 seconds for them
TIMEOUT, WHO_TIMEOUT = 75, 15
WHO_EVERY = datetime.timedelta(hours=1)
KEEP = datetime.timedelta(days=400)      # how long what an officer was sent is remembered: longer than any absence is live
NO_MAILBOX = "The hub has no mailbox set up yet."
NOT_SET_UP = "This app is not connected to the hub."
NO_EMAIL_YET = "The hub cannot send email for this app yet."
WHEN = "Choose a time from 06:00 to 11:55."
WRONG = "The settings could not be read. Reload the page and try again."
NOBODY = "Choose who gets the daily email, then switch it on."
NOT_MADE = "The report could not be made. Tell whoever looks after the app."
OVER = "The time for it ran out."
NO_TIMETABLE = "No timetable is published yet, so there is no report."
DOMAINS = ("schools.gov.sg", "moe.gov.sg")      # exactly these; the hub has the same (app_mail.TYPED_DOMAINS)
BAD_ADDRESS = f"Only addresses ending in {' or '.join('@' + d for d in DOMAINS)} can be added."
NO_NAME = "Type the name of whoever the address belongs to."
NOT_TYPED_YET = "The hub did not take this address. Check it, or tell whoever looks after the hub."
MOST = 50                     # addresses typed in, at most
TOO_MANY = f"At most {MOST} addresses can be added."
_ADDRESS = re.compile(r"\A[a-z0-9._%+\-]+@(?:" + "|".join(re.escape(d) for d in DOMAINS) + r")\Z")
KIND = "mailfail"
LINKED_LATE = datetime.timedelta(hours=1)      # an officer with no address: how often the hub is asked again
SUBJECT = "Staff absence"
WHY_YOU = "You are getting this email because you are their reporting officer and are not on Telegram."
_AT = re.compile(r"\A(0[6-9]|1[01]):[0-5]\d\Z")
_LOCK = threading.Lock()      # the file
_going = threading.Lock()     # one tick at a time
MORE = []                     # called with the time every minute, after the day's email (relief/mailrelief.py)
_stop, _wake, _ticker = threading.Event(), threading.Event(), None
_log = logging.getLogger("relief.mail")


# ---- the hub
def _post(path, body, timeout) -> dict:
    """the hub's answer; student_names.Problem with a fixed sentence, whatever went wrong"""
    url, key = _hub._settings()
    if not url or len(key) < _hub.KEY_LEAST: raise _hub.Problem(NOT_SET_UP)
    req = urllib.request.Request(url + path, data=json.dumps(body).encode(), method="POST", headers={"X-Hub-Key": key, "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.build_opener(_hub._Stay).open(req, timeout=timeout) as r: code, got = r.status, r.read(_hub.MOST + 1)
    except urllib.error.HTTPError as e: code, got = e.code, b""
    except Exception: raise _hub.Problem(_hub.UNREACHABLE) from None
    if code != 200: raise _hub.Problem({401: _hub.KEY_REFUSED, 403: _hub.KEY_REFUSED, 503: _hub.NOT_CONNECTED, 404: NO_EMAIL_YET}.get(code, _hub.UNREACHABLE))
    try: got = json.loads(got)
    except ValueError: got = None
    if not isinstance(got, dict): raise _hub.Problem(_hub.BAD_ANSWER)
    if got.get("configured") is not True: raise _hub.Problem(NO_MAILBOX)
    return got


def _send(key, subject, text, ids):
    """-> ({hub id: "sent", "no_address", "failed" or "unsure"}, the sentence of what went wrong or None). An id with no answer failed; after a
    call that failed whole the rest are not asked, for the next try"""
    out = {}
    for i in range(0, len(ids), BATCH):
        some = ids[i:i + BATCH]
        try: got = _post("/timetable-app/email", dict(key=key, subject=subject, text=text, to=some), TIMEOUT).get("results")
        except _hub.Problem as e: return {**{x: "failed" for x in ids}, **out}, str(e)
        got = got if isinstance(got, dict) else {}
        out.update({x: got[x] if got.get(x) in ("sent", "no_address", "unsure") else "failed" for x in some})
    return out, None


# ---- what is kept
def _iso(v):
    try: return datetime.datetime.fromisoformat(v)
    except (TypeError, ValueError): return None


def address(v) -> str:
    """an address as typed, tidied; raises ValueError for one that is not at DOMAINS"""
    got = v.strip().lower() if isinstance(v, str) else ""
    if len(got) > 100 or not _ADDRESS.match(got): raise ValueError(BAD_ADDRESS)
    return got


def _typed(got) -> list:
    """the addresses a page sent, tidied: [dict(name, address)] by name, each address once. Raises ValueError"""
    if not isinstance(got, list) or not all(isinstance(m, dict) and isinstance(m.get("name"), str) and isinstance(m.get("address"), str) for m in got): raise ValueError(WRONG)
    if len(got) > MOST: raise ValueError(TOO_MANY)
    out = {}
    for m in got:
        name = " ".join(m["name"].split())[:100]
        if not name: raise ValueError(NO_NAME)
        out.setdefault(address(m["address"]), name)
    return sorted((dict(name=n, address=a) for a, n in out.items()), key=lambda m: (m["name"], m["address"]))


def _mails(got) -> list:
    """those of the file that are as they were saved: nothing is sent to any other"""
    try: return _typed([m for m in got if isinstance(m, dict) and isinstance(m.get("address"), str) and _ADDRESS.match(m["address"]) and isinstance(m.get("name"), str) and m["name"].strip()][:MOST])
    except ValueError: return []


def load() -> dict:
    """what is kept, whole, whatever the file holds"""
    s = store.read_json(PATH, {})
    s = s if isinstance(s, dict) else {}
    of = lambda k, typ, d: s[k] if isinstance(s.get(k), typ) else d
    last = of("last", dict, None)
    if last and not (isinstance(last.get("day"), str) and isinstance(last.get("ids"), list)): last = None
    return dict(on=s.get("on") is True, at=s["at"] if isinstance(s.get("at"), str) and _AT.match(s["at"]) else AT, ros=s.get("ros") is True, ros_since=of("ros_since", str, None), reliefs=s.get("reliefs") is True, reliefs_since=of("reliefs_since", str, None),
                base=of("base", str, ""), saved_by=of("saved_by", str, None), saved_at=of("saved_at", str, None), done=of("done", str, ""), last=last, run=of("run", dict, None),
                result=of("result", dict, None), to=sorted({n for n in of("to", list, []) if isinstance(n, str) and n}), mails=_mails(of("mails", list, [])), told=of("told", dict, {}), trying=of("trying", dict, {}), who=of("who", dict, None), ro_failed=of("ro_failed", list, []))


def _keep(change):
    """the file read, changed and written, in one step"""
    with _LOCK:
        s = load(); change(s)
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        store.write_json(PATH, s)
    return s


def save(new, by, base, now=None) -> dict:
    """the switches, the time and who gets the day's email (to: names), by whom. Switched on after today's time, the first one goes the next day, and what was sent in before is not
    "after the last email"; off and on again on a day whose email went, or is going, changes nothing of that day"""
    if not isinstance(new, dict) or not all(isinstance(new.get(k), bool) for k in ("on", "ros")): raise ValueError(WRONG)
    if not isinstance(new.get("at"), str) or not _AT.match(new["at"]) or new["at"] > "11:55": raise ValueError(WHEN)
    if not isinstance(new.get("reliefs", False), bool): raise ValueError(WRONG)
    now = _fill._when(now)
    day = now.date().isoformat()
    here, to = {p["name"] for p in _staff(store.published())}, new.get("to", [])
    if not isinstance(to, list) or not all(isinstance(n, str) for n in to): raise ValueError(WRONG)
    typed = _typed(new["mails"]) if "mails" in new else None
    def change(s):
        mails = s["mails"] if typed is None else typed            # as with the names, below
        chosen = sorted(set(to)) if "to" in new else s["to"]      # a page opened before they could be chosen leaves them as they are
        strange = next((n for n in chosen if n not in here and n not in s["to"]), None)      # one who has left since stays until taken off
        if strange is not None: raise ValueError(f"{strange} is not on the staff list, or is switched off.")
        if new["on"] and not here.intersection(chosen) and not mails: raise ValueError(NOBODY)
        if new["on"] and not s["on"] and s["done"] != day and (s["run"] or {}).get("day") != day:
            s.update(run=None, result=None, last=dict(day=day, ids=[r["id"] for r in [*_absences.all_records(), *_away.all_records()] if day in (r.get("dates") or [])]))
            s["done"] = day if f"{now:%H:%M}" >= new["at"] else ""
        if new["ros"] and not s["ros"]: s.update(ros_since=now.isoformat(), trying={})
        reliefs = new.get("reliefs", s["reliefs"])        # a page opened before there was this switch leaves it as it is
        if reliefs and not s["reliefs"]: s["reliefs_since"] = now.isoformat()
        s.update(to=chosen, mails=mails, reliefs=reliefs, on=new["on"], at=new["at"], ros=new["ros"], base=base or s["base"], saved_by=by, saved_at=now.isoformat(timespec="minutes"))
    return _keep(change)


# ---- to whom
def _staff(pub): return [p for p in _accounts.staff(pub) if not p["off"]]


def readers(pub) -> dict:
    """{name: hub id, or None with no link to the hub} of who gets the day's email: those chosen for it who are on the staff list now and not switched off"""
    data, to = _accounts.load(), set(load()["to"])
    return {p["name"]: _accounts.record(data, p["name"])["hub"] for p in _staff(pub) if p["name"] in to}


def _to(pub) -> dict:
    """{hub id or address typed in: name} of everybody the day's email is asked for, the staff first: one who is there by both is then sent one copy, by the hub"""
    return {**{i: n for n, i in sorted(readers(pub).items()) if i}, **{m["address"]: m["name"] for m in load()["mails"]}}


def rename(moves):
    """people whose names changed at a publish (moves: {old: new}) stay chosen"""
    if any(n in moves for n in load()["to"]): _keep(lambda s: s.update(to=sorted({moves.get(n, n) for n in s["to"]})))


def _officers(pub) -> dict:
    """{name: hub id} or None} of everybody who is somebody's reporting officer and is not on Telegram"""
    data, on = _accounts.load(), _links.reachable(pub, own=True) if _links.connected() else {}
    ros = set(_accounts.officers(pub, data).values()) | {r.get("reporting_officer") for r in [*_absences.all_records(), *_away.all_records()]}
    return {p["name"]: _accounts.record(data, p["name"])["hub"] for p in _staff(pub) if p["name"] in ros and p["name"] not in on}


def officers_without(pub, can) -> list: return [n for n, i in _officers(pub).items() if i not in can]


def ask_who(pub, now=None, more=()) -> list:
    """the hub is asked who of the readers, the officers and more (hub ids) it has an address for, and the answer kept -> the hub ids. Raises student_names.Problem"""
    ids = sorted({i for i in [*readers(pub).values(), *_officers(pub).values(), *more] if i})[:300]
    got = _post("/timetable-app/email/who", dict(to=ids), WHO_TIMEOUT).get("can") if ids else []
    can = [x for x in got if isinstance(x, str)] if isinstance(got, list) else []
    _keep(lambda s: s.update(who=dict(at=_fill._when(now).isoformat(), can=can)))
    return can


def emailed(pub, name) -> bool:
    """name, a reporting officer not on Telegram, is emailed instead: the switch is on and the hub has their address, as last asked"""
    s = load()
    uid = _officers(pub).get(name) if s["ros"] else None
    return bool(uid) and uid in ((s["who"] or {}).get("can") or [])


# ---- the day's email
def _records():
    """(the relief requests, the absences with no relief, how many could not be read)"""
    records, unread = _report._records()
    for kind in sorted(set(unread.values())): _log.warning("an absence could not be read (%s)", kind)
    def whole(r):
        return isinstance(r.get("teacher"), str) and isinstance(r.get("dates"), list) and all(isinstance(d, str) for d in r["dates"]) and isinstance(r.get("lessons") or [], list) and \
            all(isinstance(x, dict) for x in r.get("lessons") or [])
    good = [r for r in records if whole(r)]
    return good, _away.all_records(), len(unread) + len(records) - len(good) + _away.unread()


def _report_of(pub, s, iso) -> dict:
    """the day's report as it is now; somebody switched off since is not in it"""
    settings, (records, aways, unread) = _settings.load(pub), _records()
    off = {p["name"] for p in _accounts.staff(pub) if p["off"]}
    here = lambda L: [r for r in L if r["teacher"] not in off]
    got = _dayreport.make(pub, settings, _fill._links(pub, settings.get("calendar") or {}), here(records), here(aways), iso, last=s["last"], base=s["base"], unread=unread)
    return dict(got, school=_hours.school(settings, pub, iso))


def today(pub, base="") -> dict:
    """dict(day, text): today's report, its subject the first line, for a person to send themselves. Nothing is sent, and nothing noted. While the
    day's email is off there is no last email to speak of"""
    if not pub: raise ValueError(NO_TIMETABLE)
    iso, s = _fill._when(None).date().isoformat(), load()
    got = _report_of(pub, dict(s, last=s["last"] if s["on"] else None, base=base or s["base"]), iso)
    return dict(day=iso, text=f"{got['subject']}\n\n{got['text']}")


def _end(pub, run, now, why):
    """run, not done in its time, is ended with nothing more sent, and that is said"""
    names = _to(pub)
    result = dict(day=run["day"], at=now.isoformat(timespec="minutes"), sent=run["sent"], unsure=run["unsure"], none=run["none"], failed=sorted(names[i] for i in run["left"] if i in names), why=why, over=True)
    def change(s):
        s.update(run=None, result=result, done=run["day"])
        if run["sent"] + run["unsure"]: s["last"] = dict(day=run["day"], ids=run["ids"] or [])
    _keep(change)
    if result["failed"]: _alarm(pub, run["day"], result)


def daily(now=None) -> bool:
    """the day's email, when it is to go now -> whether it was tried. What it holds is noted (ids) before the hub is asked, so that whoever is sent in
    after that is in the next one, whatever becomes of the answer"""
    s, now = load(), _fill._when(now)
    iso, clock = now.date().isoformat(), f"{now:%H:%M}"
    if not s["on"] or s["done"] == iso or clock < s["at"]: return False
    if s["run"] and s["run"].get("day") != iso:                  # the app was down for the rest of that day
        pub = store.published()
        if not pub: return False
        _end(pub, s["run"], now, OVER); s = load()
    if now.weekday() > 4: return False
    run = s["run"] if s["run"] and s["run"].get("day") == iso else None
    if run is None and clock >= NOON: return False
    if run and (_iso(run.get("next")) or now) > now: return False
    pub = store.published()
    if not pub: return False                    # a publish swaps folders: the next minute
    if run and clock >= NOON:
        _end(pub, run, now, (s["result"] or {}).get("why") or OVER); return False
    try: got = _report_of(pub, s, iso)
    except Exception as e:                      # said as any other failure: no email is not to look like a quiet day
        _log.error("the day's report could not be made (%s)", type(e).__name__)
        got = None
    if run is None:
        if got and not got["away"] and not got["late"] and not got["school"]:
            _keep(lambda s: s.update(done=iso)); return False
        run = dict(day=iso, began=now.isoformat(), left=list(_to(pub)), sent=0, unsure=0, none=sorted(n for n, i in readers(pub).items() if not i), ids=None)
    names = _to(pub)
    left = [i for i in run["left"] if i in names]                 # one switched off, or taken off the list, since the first try gets none
    if got and run["ids"] is None: run["ids"] = got["ids"]        # those of the first copy that may have gone
    run["next"] = (now + RETRY).isoformat()
    _keep(lambda s: s.update(run=run))
    if not got: answers, wrong = {i: "failed" for i in left}, NOT_MADE
    else: answers, wrong = _send(f"absences:{iso}", got["subject"], got["text"], left) if left else ({}, None)
    count = lambda what: [i for i in left if answers[i] == what]
    run.update(left=count("failed"), sent=run["sent"] + len(count("sent")), unsure=run["unsure"] + len(count("unsure")), none=sorted({*run["none"], *(names[i] for i in count("no_address"))}))
    over = not run["left"] or now - (_iso(run["began"]) or now) >= GIVE_UP
    reached = run["sent"] + run["unsure"]
    result = dict(day=iso, at=now.isoformat(timespec="minutes"), sent=run["sent"], unsure=run["unsure"], none=run["none"], failed=sorted(names[i] for i in run["left"]), why=wrong, over=over)
    def change(s):
        s.update(run=None if over else run, result=result)
        if over: s["done"] = iso
        if over and reached: s["last"] = dict(day=iso, ids=run["ids"] or [])
    _keep(change)
    if over and run["left"]: _alarm(pub, iso, result)
    return True


def _alarm(pub, iso, result):
    """the relief team is told on Telegram, once, that the day's email did not reach everybody; never the names or an address"""
    n = len(result["failed"])
    _log.error("the day's email failed for %d", n)
    if _links.connected() is None: return
    text = f"The email of the absences of {words.day(iso)} could not be sent to {n} {'person' if n == 1 else 'people'}. {result['why'] or 'The hub could not send it.'} See Relief settings."
    _report._to_each(_report._team(pub)[1], KIND, f"{KIND}:{iso}", text, [], dict(date=result["at"][:10]))


_tell.CHECKS[KIND] = lambda ref, name: ref["date"] == _fill._when(None).date().isoformat() and _tell._on_team(name)


# ---- a reporting officer who is not on Telegram
def _mine(item, by_id) -> bool:
    """a message of tell.due that goes to the officer of the absence it is about"""
    r = by_id.get((item.get("ref") or {}).get("id"))
    return item["kind"] in ("officer", "away", "cancelled") and r is not None and item["name"] == r.get("reporting_officer") and item["name"] != r["teacher"]


def officers(now=None) -> int:
    """each message there should be, to an officer who is not on Telegram and has a hub link -> how many were asked for"""
    s, now = load(), _fill._when(now)
    pub = store.published() if s["ros"] and s["ros_since"] else None
    if not pub: return 0
    to = {n: i for n, i in _officers(pub).items() if i}
    if not to: return 0
    settings, (records, aways, _) = _settings.load(pub), _records()
    told = {**{k: t for k, t in _tell._told().items() if t["state"] in _tell.SENT}, **s["told"]}      # what Telegram told them before they left it is not said again
    items = _tell.due(pub, settings, records, now, {n: 0 for n in to}, told, s["ros_since"], base=s["base"], links=_fill._links(pub, settings.get("calendar") or {}), away=aways)
    by_id, n = {r["id"]: r for r in [*records, *aways]}, 0
    for item in items:
        if not _mine(item, by_id): continue
        key, tried = item["key"], s["trying"].get(item["key"]) or {}
        if (_iso(tried.get("next")) or now) > now: continue
        url = next((b["url"] for row in item["buttons"] for b in row if b.get("url")), f"{s['base']}/relief#staff" if s["base"] else "")
        text = "\n\n".join(v for v in (item["text"], f"Open in the app: {url}" if url.startswith("https://") else "", WHY_YOU) if v)
        answers, _ = _send("officer:" + hashlib.sha256(key.encode()).hexdigest(), SUBJECT, text, [to[item["name"]]])
        got, began = answers[to[item["name"]]], tried.get("began") or now.isoformat()
        n += 1
        def change(s):
            s["trying"] = {k: v for k, v in s["trying"].items() if (_iso(v.get("next")) or now) > now - datetime.timedelta(days=2)}      # what there is nothing to say of any more
            if got == "no_address": s["trying"][key] = dict(began=None, next=(now + LINKED_LATE).isoformat()); return      # asked until they have one, while there is still something to say
            if got == "failed" and now - (_iso(began) or now) < GIVE_UP: s["trying"][key] = dict(began=began, next=(now + RETRY).isoformat()); return
            s["trying"].pop(key, None)
            s["told"][key] = dict(name=item["name"], state=got if got in ("sent", "unsure") else "failed", at=now.isoformat())
            s["told"] = {k: v for k, v in s["told"].items() if (_iso(v.get("at")) or now) > now - KEEP}
            if got == "failed": s["ro_failed"] = [*s["ro_failed"], dict(name=item["name"], day=now.date().isoformat())][-20:]
        s2 = _keep(change)
        if got == "failed":
            _log.warning("an officer's email failed")
            if key in s2["told"] and _links.connected() is not None:
                _report._to_each(_report._team(pub)[1], KIND, f"{KIND}:{hashlib.sha256(key.encode()).hexdigest()[:16]}", f"{item['name']} is not on Telegram, and an email to them about an absence could not be sent. Please tell them yourself.", [], dict(date=now.date().isoformat()))
    return n


# ---- a test, to whoever presses it
def test(pub, name, base) -> str:
    """the example, sent to name alone -> what to say. Raises ValueError with what is in the way"""
    uid = _accounts.record(_accounts.load(), name)["hub"]
    if not uid: raise ValueError("Your account here is not linked to the hub, so there is no address to send to. Open this app from the hub once, then try again.")
    now = _fill._when(None)
    got = _dayreport.example(now.date().isoformat(), base)
    answers, wrong = _send(f"test:{hashlib.sha256(uid.encode()).hexdigest()[:16]}:{now:%Y%m%dT%H%M%S}", got["subject"], got["text"], [uid])
    if wrong: raise ValueError(wrong)
    if answers[uid] == "no_address": raise ValueError("The hub has no address for you. Link your Google account in the hub's own settings, then try again.")
    if answers[uid] == "failed": raise ValueError("The hub could not send it. Check the mailbox in the hub's settings.")
    return "Sent. Look in your inbox, and in Spam." if answers[uid] == "sent" else "It may have been sent: the hub could not tell. Look in your inbox."


def test_typed(to, base) -> str:
    """the example, sent to one address typed in -> what to say. Raises ValueError"""
    to, now = address(to), _fill._when(None)
    got = _dayreport.example(now.date().isoformat(), base)
    answers, wrong = _send(f"test:{hashlib.sha256(to.encode()).hexdigest()[:16]}:{now:%Y%m%dT%H%M%S}", got["subject"], got["text"], [to])
    if wrong: raise ValueError(wrong)
    if answers[to] == "no_address": raise ValueError(NOT_TYPED_YET)
    if answers[to] == "failed": raise ValueError("The hub could not send it. Check the address, and the mailbox in the hub's settings.")
    return "Test sent. Ask them to look in their inbox, and in Spam or Junk." if answers[to] == "sent" else "It may have been sent: the hub could not tell. Ask them to look in their inbox."


# ---- every minute
def tick(now=None):
    """never raises"""
    if not _going.acquire(blocking=False): return
    try:
        for f in (daily, *MORE, officers, _who):
            try: f(now)
            except Exception as e: _log.error("the emails could not be worked out (%s)", type(e).__name__)
    finally: _going.release()


def _who(now=None):
    s, now = load(), _fill._when(now)
    if not s["ros"] or (_iso((s["who"] or {}).get("at")) or now - WHO_EVERY) > now - WHO_EVERY: return
    pub = store.published()
    try:
        if pub: ask_who(pub, now)
    except _hub.Problem: _keep(lambda s: s.update(who=dict(at=now.isoformat(), can=(s["who"] or {}).get("can") or [])))


def _loop(every):
    while not _stop.is_set():
        _wake.wait(every); _wake.clear()
        if not _stop.is_set(): tick()


def wake(): _wake.set()


def soon():
    """after a save: what there is to email of a relief goes now, not at the next minute"""
    if load()["reliefs"]: wake()


def start(every=60):
    """the ticker, a daemon thread named relief-mail, started once (app.py, when RELIEF_JOBS=on)"""
    global _ticker
    if _ticker is None or not _ticker.is_alive():
        _stop.clear(); _ticker = threading.Thread(target=_loop, args=(every,), name="relief-mail", daemon=True); _ticker.start()
    return _ticker
