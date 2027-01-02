"""Relief teachers who are not on Telegram, by email: the relief to acknowledge, once it is sent out and its time has come, its reminders and
repeats, and that it is theirs no more, stopped, on again or kept. What there is to say, and when, is tell.due's, exactly as for the bot; only
the relief's own words are made here (_text), since what the absent teacher typed for the class stays in the app. Acknowledging is done in the
app, signed in: a link that did it by itself would be pressed by whatever scans the school's mail.

An absent teacher who is not on Telegram is emailed too, once for each acknowledgement, who covers their lesson (tell.due's "covered",
which holds nothing typed). One given up is not told to the relief team: nothing waits on it.

Off until switched on in Relief settings (mail.py's "reliefs"). The hub is asked with a key of the message, so asking again after a lost answer
makes no second copy. A relief that failed is asked again every mail.RETRY for GIVE_UP, then the relief team is told, and its row on Today says so.

PATH holds told, {key: dict(name, state, at, ref)} as the outbox has it for Telegram; trying, those to be asked again; asked, the reminders the
team pressed, until they go; covered_since, when this first ran with that email in it: an acknowledgement before it is not emailed, so that
putting it into an app with the emails already on sends nothing old. No address and no text. Who links Telegram is told there from then on (a relief not yet acknowledged once more, with
its buttons), and who leaves it is emailed from then on, what Telegram told them counted."""
import datetime, hashlib, logging, os, threading, time

import store
from accounts import people as _accounts
from relief import absences as _absences
from relief import cover as _cover
from relief import fill as _fill
from relief import hours as _hours
from relief import links as _links
from relief import mail as _mail
from relief import outbox as _outbox
from relief import report as _report
from relief import settings as _settings
from relief import tell as _tell
from relief import words

PATH = os.path.join(store.DATA, "relief", "email-reliefs.json")
KINDS = {"relief": "You have a relief to acknowledge", "repeat": "Reminder of your relief", "gone": "A relief you had is no longer needed", "moved": "A relief you had is no longer yours",
         "stopped": "A relief you have is not happening", "again": "A relief you have is on again", "kept": "Your request to change a relief", "covered": "Your lesson is covered"}       # the kinds that go, and their subjects: no name
GIVE_UP = datetime.timedelta(minutes=20)       # shorter than an officer's: a lesson is near
LONGEST = 45                                   # seconds of one run: the rest at the next, so the day's email is not held up
KEEP = datetime.timedelta(days=30)             # how long after its lesson what was said of it is remembered
WHY_YOU = "You are getting this email because you are not on Telegram. To get these there instead, link Telegram on My absences in the app."
AWAY = datetime.timedelta(minutes=10)          # the bot not connected for less is as if it were: its people are not emailed for a moment's trouble
_down = [None]                                 # since when it is not connected, as far as this process has seen
_LOCK = threading.Lock()
_log = logging.getLogger("relief.mail")


# ---- what is kept
def load() -> dict:
    s = store.read_json(PATH, {})
    s = s if isinstance(s, dict) else {}
    whole = lambda v: isinstance(v, dict) and isinstance(v.get("name"), str) and isinstance(v.get("ref"), dict) and _mail._iso(v.get("at")) is not None
    part = lambda k: {key: v for key, v in (s[k] if isinstance(s.get(k), dict) else {}).items() if whole(v)}
    since = dict(covered_since=s["covered_since"]) if _mail._iso(s.get("covered_since")) else {}
    return dict(since, told={k: v for k, v in part("told").items() if isinstance(v.get("state"), str)}, trying=part("trying"), asked=part("asked"))


def _keep(change):
    with _LOCK:
        s = load(); change(s)
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        store.write_json(PATH, s)
    return s


def _live(v, now):
    """what is said of a relief whose lesson is long over is forgotten"""
    ends = _mail._iso(v["ref"].get("ends")) or _mail._iso(v["at"])
    return ends > now - KEEP


# ---- to whom
def _on_telegram(pub) -> dict:
    now = _fill._when(None)
    if _links.connected(): _down[0] = None
    else:
        _down[0] = min(_down[0] or now, now)
        if now - _down[0] >= AWAY: return {}
    return _links.reachable(pub)


def people(pub) -> dict:
    """{name: hub id, or None} of everybody not switched off who is not on Telegram; nobody while the accounts cannot be read"""
    data = _links._accounts_now()
    if data is None: return {}
    on = _on_telegram(pub)
    return {p["name"]: _accounts.record(data, p["name"])["hub"] for p in _mail._staff(pub) if p["name"] not in on}


def teachers_without(pub, can) -> list:
    """the teachers on the timetable who are not on Telegram and the hub has no address for"""
    mine = {t.get("name") for t in ((pub or {}).get("model") or {}).get("teachers") or []}
    return sorted(n for n, i in people(pub).items() if n in mine and i not in can)


# ---- the words
def _text(item, records, settings, base):
    """the words, or None when its relief is not there to be read"""
    link = f"{base}/relief#{'mine' if item['kind'] == 'covered' else 'covering'}" if str(base).startswith("https://") else ""
    ref, body = item["ref"], item["text"]
    ask = item["kind"] in ("relief", "again") or item["kind"] == "repeat" and not ref.get("acked")
    got = _tell._holder(records, ref) if ask and item["kind"] != "again" else None
    if ask and item["kind"] != "again" and not got: return None          # never the words Telegram has: what was typed is in them
    if got:
        r, x, c = got
        start, end = words.times(store.published(), x, c)
        work = x.get("work") or {}
        body = "\n".join(v for v in (f"Relief for you · {words.day(x['date'])}", " · ".join(v for v in (words.class_group(x), words.periods_text(c), f"{start}–{end}" if start and end else "") if v),
                                     f"Room {_cover.room(x, c)}" if _cover.room(x, c) else "", f"Combine with your {words.class_group(c['combined'])}: this class joins yours there." if c.get("combined") else "",
                                     f"For {r['teacher']}", "The work is in the app." if any(work.get(k) for k in ("text", "link", "files")) else "No work set yet: look in the app.",
                                     "If you cannot take it, ask to change it in the app." if settings.get("ask_change") is True else _cover.ASK_TEAM) if v)
    act = "Open the app and press Acknowledge, in Reliefs I'm covering" if ask else "Open in the app"
    return "\n\n".join((body, f"{act}: {link}" if link else f"{act}.", WHY_YOU))


# ---- sending
def _first(key): return key.startswith("relief:") and not _tell._REPEAT.fullmatch(key)      # a relief's message, or a reminder of it


def told(s=None) -> dict:
    """what was emailed, as the outbox has it: with what may have been, its answer lost (tried still, or given up)"""
    s = s or load()
    return {**{k: dict(v, state="unsure") for k, v in s["trying"].items() if v.get("why") == "failed" and _first(k)},
            **{k: dict(v, state="unsure") if v["state"] == "failed" and _first(k) else v for k, v in s["told"].items()}}


def _due(pub, settings, s, base, to, now, links):
    """(the records, the messages there should be now, as tell.due makes them)"""
    telegram = {k: t for k, t in _tell._told().items() if t["state"] in _tell.SENT}
    waiting = {k: dict(v, state="queued") for k, v in s["asked"].items()}
    records, unread = _tell._records()
    covered = _tell._time(s.get("covered_since")) or now        # as the acknowledgement's: one written by hand may have no zone
    def made(told): return [i for i in _tell.due(pub, settings, records, now, {n: 0 for n in to}, {**telegram, **waiting, **told}, _mail.load()["reliefs_since"], base=base, unread=unread, links=links)
                            if i["kind"] in KINDS and i["name"] in to and (i["kind"] != "covered" or _tell._time(i["ref"]["at"]) >= covered)]
    items, maybe = made(s["told"]), told(s)
    if maybe != s["told"]:                        # they may have one that is still tried, or was given up: what comes after it is said too
        have = {i["key"] for i in items}
        more = [i for i in made(maybe) if i["kind"] != "relief" and i["key"] not in have and not (i["kind"] == "repeat" and _tell._REPEAT.fullmatch(i["key"])[1] in have)]
        off = {k: dict(v, state="unsure") for k, v in s["trying"].items() if v.get("why") == "failed" and k.startswith("stopped:")}
        if off: more += [i for i in made({**maybe, **off}) if i["kind"] == "again" and i["key"] not in have]
        items = more + items
    for key, v in s["asked"].items():             # the team pressed Remind
        if v["ref"].get("id") in unread: continue
        try:
            got = _tell._holder(records, v["ref"])
            item = got and got[2].get("relief") == v["name"] and v["name"] in to and _tell.relief_item(pub, settings, {v["name"]: 0}, {**telegram, **s["told"]}, *got, v["ref"]["ckey"], base=base)
        except Exception as e:
            _log.error("a reminder could not be made (%s)", type(e).__name__)
            item = None
        items.append(dict(item, key=key, ref=v["ref"]) if item else dict(key=key, name=v["name"], kind="", ref=v["ref"]))
    return records, items


def _true(item):
    """it may still go; None when that cannot be known now"""
    if not item["kind"]: return False
    try: return bool(_tell.still_true(item))
    except Exception: return None


def reliefs(now=None) -> int:
    """each message there should be to a relief teacher, or an absent one (covered), who is not on Telegram and has a hub link -> how many were asked for"""
    switch, began = _mail.load(), time.monotonic()
    if "covered_since" not in load():       # noted at the first run, the emails on or off
        _keep(lambda s: s.setdefault("covered_since", _fill._when(now).isoformat()))
    pub = store.published() if switch["reliefs"] and switch["reliefs_since"] else None
    if not pub or not os.path.isdir(_absences.DIR): return 0
    to = {n: i for n, i in people(pub).items() if i}
    if not to: return 0
    now, settings, s, n = _fill._when(now), _settings.load(pub), load(), 0
    links = _fill._links(pub, settings.get("calendar") or {})
    records, items = _due(pub, settings, s, switch["base"], to, now, links)
    if any(i["kind"] in ("gone", "moved") for i in items):         # a change of two records is seen whole, as the sweep has it
        with _absences._LOCK: records, items = _due(pub, settings, s, switch["base"], to, now, links)
    for item in items:
        key, tried = item["key"], s["trying"].get(item["key"]) or {}
        if (_mail._iso(tried.get("next")) or now) > now: continue
        if time.monotonic() - began > LONGEST: break
        true = _true(item)
        if not true:
            if true is False: _keep(lambda s: s["asked"].pop(key, None))
            continue
        try:
            text = _text(item, records, settings, switch["base"])
            if text is None: continue
            _one(pub, item, text, to[item["name"]], tried, now)
        except Exception as e: _log.error("an email to a relief teacher could not be made (%s)", type(e).__name__); continue        # the others go on
        n += 1
    return n


def _one(pub, item, text, uid, tried, now):
    key, name, first = item["key"], item["name"], tried.get("began") or now.isoformat()
    note = lambda **k: dict(name=name, at=now.isoformat(), ref=item["ref"], **k)
    _keep(lambda s: s["trying"].update({key: note(why="failed", began=first, next=(now + _mail.RETRY).isoformat())}))        # before the call: it may go and the app stop
    got = _mail._send("relief:" + hashlib.sha256(key.encode()).hexdigest(), KINDS[item["kind"]], text, [uid])[0][uid]
    over = got == "failed" and now - (_mail._iso(first) or now) >= GIVE_UP
    def change(s):
        for k in ("told", "trying"): s[k] = {x: v for x, v in s[k].items() if _live(v, now)}
        if got == "no_address": s["trying"][key] = note(why="no_address", began=None, next=(now + _mail.LINKED_LATE).isoformat())      # until they have one, while there is still something to say
        elif got != "failed" or over:
            s["trying"].pop(key, None); s["asked"].pop(key, None)
            s["told"][key] = note(state=got)
    _keep(change)
    if not over: return
    if item["kind"] == "covered": _log.warning("an absent teacher's email failed"); return        # nobody is to do anything about it
    _log.warning("a relief teacher's email failed")
    if _links.connected() is not None:
        _report._to_each(_report._team(pub)[1], _mail.KIND, f"{_mail.KIND}:{hashlib.sha256(key.encode()).hexdigest()[:16]}",
                         f"{name} is not on Telegram, and an email to them about a relief could not be sent. Please tell them yourself.", [], dict(date=now.date().isoformat()))


# ---- Remind, and the rows of Today
class View:
    """who is emailed and what they were sent, read once a request; nobody while the emails are off"""
    def __init__(self, pub):
        self.pub, self.settings, self.now = pub, _settings.load(pub) if pub else {}, _fill._when(None)
        self.people = people(pub) if pub and _mail.load()["reliefs"] else {}
        self.kept = load() if self.people else dict(told={}, trying={}, asked={})
        self.told = {**self.kept["told"], **{k: dict(v, state="queued") for k, v in self.kept["asked"].items()}}
        self.telegram = {k: t for k, t in _outbox.told_for("relief:").items() if t["state"] in _tell.SENT} if self.people else {}
        self.said = _tell.Said(self.told)

    def of(self, r, x, c, ckey):
        """dict(state, at) of the last email of the relief approved now: "sent", "unsure", "failed", "queued" (a reminder about to go), "trying" (it
        failed, and is asked again), "no_address", "no_link" (to the hub), "telegram" (told there, before they left it) "later" (when the hours for it begin) or "waiting" (it goes within a minute or so); None when they are not emailed"""
        who = c.get("relief")
        if who not in self.people: return None
        if not self.people[who]: return dict(state="no_link", at=None)
        key = _tell.key_of({**self.telegram, **self.told}, r, c, ckey)
        got, t = self.said.of(key), self.kept["trying"].get(key)
        if got and got["state"] == "queued":       # a reminder: what became of it so far
            t = next((v for k, v in self.kept["trying"].items() if k in self.kept["asked"] and k.startswith(key + ":r")), None)
        if got and not (got["state"] == "queued" and t): return got
        if not t and key in self.telegram: return dict(state="telegram", at=self.telegram[key]["at"])
        return dict(state="no_address" if t["why"] == "no_address" else "trying", at=t["at"]) if t else dict(state="waiting" if _hours.teacher_open(self.now, self.settings, self.pub, x["date"]) else "later", at=None)


def view(pub):
    try: return View(pub)
    except Exception as e: _log.error("who is emailed could not be read (%s)", type(e).__name__)
    return View(None)


def remind(item) -> bool:
    """a reminder the team pressed, to go at the next run -> whether it was put there (not when it is there already)"""
    if "n" not in item["ref"]:         # its first message, not there yet: the next run makes it, if it is still so, without waiting
        def now(s):
            if item["key"] in s["trying"]: s["trying"][item["key"]].pop("next", None)
        _keep(now); _mail.wake()
        return True
    new = []
    def change(s):
        if item["key"] not in s["asked"] and item["key"] not in s["told"]:
            s["asked"][item["key"]] = dict(name=item["name"], ref=item["ref"], at=_fill._when(None).isoformat()); new.append(1)
    _keep(change)
    if new: _mail.wake()
    return bool(new)


_mail.MORE.append(reliefs)
