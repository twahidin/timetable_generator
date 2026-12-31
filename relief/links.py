"""Whose a Telegram chat is: one-time codes, linking, who can be reached, and their rights (tables links and codes of
relief/tgdb.py).

A code (new_code, only ever for the person signed in) is 8 letters and digits of access.ALPHABET as XXXX-XXXX, kept as a
SHA-256 hash alone, good once for CODE_MINUTES; a new one replaces that person's earlier ones, used or not. use takes a code and
links the chat it came from, in one transaction, so a code sent twice at once links once; the row keeps the chat that used it
until it runs out, so that chat may press the same link again (again) while it is still that person's. A code is looked up
among the link codes only and never compared with anybody's personal sign-in code, so the bot cannot be used to guess one.

One chat is one person's and one person has one chat (both are unique in the table): link moves a person's link to the new
chat and takes the chat from whoever had it; the chats that lost a link are added to the caller's `lost` list as
dict(name, chat), and a conversation left open in them is dropped (the next person there must not finish it).

A link is not tied to the account's sign-in number: each message and press is judged on the records at that moment. A person
is there while accounts.people.find finds them (or nothing is published: a publish may be swapping folders) and they are not
switched off; while the accounts file cannot be read nobody is. person, rights_of and rights_named answer only for a person who
is there; chat_of, name_of, reachable and again only for one who has relief now too (somebody who lost it gets nothing and is
nobody's chat; they can still unlink it). EAS staff, who have no relief but absences of their own (absence.own), link too: with own=True
those answer for them as well, for the messages of OWN_KINDS and nothing else. linked lists every link (the settings page unlinks any of them).

A person whose link the sender removed because the bot was blocked (outbox) gets a note, state `blocked:{name}` = the time
(note_blocked, only while they have no link; blocked reads it). It is told to them on their own card until they link again, in
any way: _put, which every way of linking goes through, deletes it. Unlinking by hand, /stop or the team leaves none. With it the
sender notes the blocked-bot alert for the relief team (note_alert): state `alert:{name}:{date}` = dict(at, what), the date it was
found, one a person a day (the first stays); what: the plain words of what was refused (relief/tell.py's refused), never its text,
a key, a chat, a token or a reason. relief/tell.py reads them (alerts) and makes the alert. A person removed on the admin page
(forget) loses their link, their link codes, their note and their alerts at once."""
import hashlib, json, secrets, time

import access
import store
from accounts import people as _accounts
from accounts import rights as _rights
from relief import absences as _absences
from relief import tg, tgdb

CODE_MINUTES = 15
CODE_LENGTH = 8
OWN_KINDS = ("away", "officer", "cancelled")        # the kinds of message (relief/tell.py) that EAS staff get too, as the person away or a reporting officer
VIA = "telegram"                                   # how a person answering on Telegram is signed in (not one of rights.STRONG)
PRACTICE_BOT = "practice_bot"                      # the bot's name in practice mode (tg.call)
BLOCKED = "blocked:"                                  # the start of the state key that says a person was unlinked because the bot was blocked
ALERT = "alert:"                                      # ... and of the one that holds the relief team's alert of it, by the day
tries = access.Limiter(n=5, window=600)            # wrong codes and "not linked" answers, by "tg:" + chat


def _clock(): return time.time()


def key():
    """what the bot is connected under: a digest of the hook's secret (never the secret), so of the token and SECRET_KEY; None
    without both"""
    s = tg.hook_secret() if tg.on() else ""
    return hashlib.sha256(s.encode()).hexdigest() if s else None


def connected():
    """the connected bot, dict(username, base, at), or None: no token or SECRET_KEY, not connected, connected under another token
    or SECRET_KEY (key), or in practice mode while the token is a real one now (somebody else's bot may have that name: no code
    is ever sent there). state.bot, written by Connect, also holds key"""
    k = key()
    if k is None: return None
    b = tgdb.get_state("bot")
    if not isinstance(b, dict) or not b.get("username") or b.get("key") != k: return None
    if b["username"] == PRACTICE_BOT and not tg.practice(): return None
    return {x: b.get(x) for x in ("username", "base", "at")}


# ---- one-time codes
def shaped(text):
    """text reads as a code: 8 letters and digits of access.ALPHABET, in any case, with any spaces and dashes"""
    c = access.norm(text)
    return len(c) == CODE_LENGTH and all(x in access.ALPHABET for x in c)


def _hash(code): return hashlib.sha256(access.norm(code).encode()).hexdigest()


def new_code(name):
    """a new code for name: dict(code "XXXX-XXXX", until: epoch seconds)"""
    now = _clock()
    until = now + CODE_MINUTES * 60
    with tgdb.db() as c:
        c.execute("DELETE FROM codes WHERE name=? OR until<=?", (name, now))
        while True:
            raw = "".join(secrets.choice(access.ALPHABET) for _ in range(CODE_LENGTH))
            if c.execute("INSERT OR IGNORE INTO codes(hash, name, until) VALUES (?, ?, ?)", (_hash(raw), name, until)).rowcount == 1: break
    return dict(code=f"{raw[:4]}-{raw[4:]}", until=until)


def use(code, chat, handle, lost=None):
    """link chat to the person whose current code this is -> their name; None when it is no current link code (or used
    already), or its person is not there any more or has no relief now (nothing is changed then)"""
    if not shaped(code): return None
    h = _hash(code)
    with tgdb.db(read=True) as c:
        r = c.execute("SELECT name FROM codes WHERE hash=? AND chat IS NULL AND until>?", (h, _clock())).fetchone()
    if r is None or not _able(_there(r["name"]), own=True): return None
    with tgdb.db() as c:
        if c.execute("UPDATE codes SET chat=? WHERE hash=? AND name=? AND chat IS NULL AND until>?", (chat, h, r["name"], _clock())).rowcount != 1:
            return None                                                        # used meanwhile
        _put(c, r["name"], chat, handle, lost)
    return r["name"]


def again(code, chat):
    """the name this very chat linked with this code, while the code has not run out and the chat is still theirs (Telegram's
    own link pressed twice), else None; nothing is changed"""
    if not shaped(code): return None
    with tgdb.db(read=True) as c:
        r = c.execute("SELECT codes.name FROM codes JOIN links ON links.name=codes.name AND links.chat=codes.chat WHERE codes.hash=? AND codes.chat=? AND codes.until>?",
                      (_hash(code), chat, _clock())).fetchone()
    return r["name"] if r and _able(_there(r["name"]), own=True) else None


# ---- links
def _put(c, name, chat, handle, lost=None):
    """-> the chat name's link moved from, or None"""
    old = [dict(r) for r in c.execute("SELECT name, chat FROM links WHERE (name=? OR chat=?) AND NOT (name=? AND chat=?)", (name, chat, name, chat))]
    c.execute("DELETE FROM links WHERE name=? OR chat=?", (name, chat))
    c.execute("DELETE FROM state WHERE k=?", (BLOCKED + name,))
    c.execute("INSERT INTO links(name, chat, handle, at) VALUES (?, ?, ?, ?)", (name, chat, handle, _absences._now()))
    for x in old: c.execute("DELETE FROM talks WHERE chat=?", (x["chat"],))
    if lost is not None: lost.extend(old)
    return next((x["chat"] for x in old if x["name"] == name), None)


def link(name, chat, handle, lost=None):
    """link name to chat -> the chat the link moved from, or None"""
    with tgdb.db() as c: return _put(c, name, chat, handle, lost)


def _drop(column, value, chat=None):
    with tgdb.db() as c:
        r = c.execute(f"SELECT name, chat FROM links WHERE {column}=?", (value,)).fetchone()
        if r is None or chat not in (None, r["chat"]): return None
        c.execute("DELETE FROM links WHERE name=?", (r["name"],))
        c.execute("DELETE FROM talks WHERE chat=?", (r["chat"],))
        return r


def unlink(name, chat=None):
    """-> the chat that was name's, or None; with chat, only while it is still that one"""
    r = _drop("name", name, chat)
    return r["chat"] if r else None


def note_blocked(name):
    """note that name's link was removed because the bot was blocked -> True; False, nothing written, while they have a link"""
    with tgdb.db() as c:
        if c.execute("SELECT 1 FROM links WHERE name=?", (name,)).fetchone(): return False
        c.execute("INSERT OR REPLACE INTO state(k, v) VALUES (?, ?)", (BLOCKED + name, json.dumps(_absences._now())))
    return True


def blocked(name):
    """-> the time (ISO) their link was removed because the bot was blocked, or None; the note is theirs until they link again"""
    return tgdb.get_state(BLOCKED + name)


def note_alert(name, what):
    """the relief team is to be told that name blocked the bot, and what they did not get -> True; False, nothing written, when
    there is one for name today already (one a person a day)"""
    now = _absences._now()
    with tgdb.db() as c:
        return c.execute("INSERT OR IGNORE INTO state(k, v) VALUES (?, ?)", (f"{ALERT}{name}:{now[:10]}", json.dumps(dict(at=now, what=what)))).rowcount == 1


def alerts(since_date):
    """{(name, date): dict(at, what)} of every alert noted on since_date (a date or an ISO date) or after, in one read"""
    with tgdb.db(read=True) as c:
        got = c.execute("SELECT k, v FROM state WHERE substr(k, 1, ?)=?", (len(ALERT), ALERT)).fetchall()
    out = {}
    for r in got:
        name, _, date = r["k"][len(ALERT):].rpartition(":")
        if name and date >= str(since_date): out[(name, date)] = json.loads(r["v"])
    return out


def forget(name):
    """a person removed on the admin page: their link (and any talk open in its chat), every link code of theirs, used or
    not, the note that the bot was blocked (blocked:{name}) and every blocked-bot alert about them (alert:{name}:{date}) go in
    one transaction, so a person given the same name later never sees an old block and no alert is made of a removed person
    -> the chat that was theirs, or None"""
    own = f"{ALERT}{name}:"
    with tgdb.db() as c:
        r = c.execute("SELECT chat FROM links WHERE name=?", (name,)).fetchone()
        c.execute("DELETE FROM links WHERE name=?", (name,))
        if r is not None: c.execute("DELETE FROM talks WHERE chat=?", (r["chat"],))
        c.execute("DELETE FROM codes WHERE name=?", (name,))
        c.execute("DELETE FROM state WHERE k=? OR (substr(k, 1, ?)=? AND instr(substr(k, ?), ':')=0)", (BLOCKED + name, len(own), own, len(own) + 1))   # a date holds no colon
        return r["chat"] if r else None


def move(name_old, name_new):
    """a renamed teacher who is the same person: their Telegram link follows to the new name, in one transaction -> "moved" (the
    link row, with its chat, handle and time, now has the new name; a talk open in that chat stays; neither name keeps a blocked
    note, as _put keeps it for a linked person), "kept" (the new name has a link already: the old name goes as forget does) or
    "none" (no link under the old name: the old name's blocked note becomes the new name's while the new name has no link and no
    note of its own; a person who blocked the bot is still that person). Every case drops the old name's link codes, blocked note
    and alerts. The
    same name twice, or a blank one, changes nothing and answers "none". Every linked name: set(linked())"""
    old, new = name_old, name_new
    if not isinstance(old, str) or not isinstance(new, str) or not old.strip() or not new.strip() or old == new: return "none"
    own = f"{ALERT}{old}:"
    with tgdb.db() as c:
        r = c.execute("SELECT chat FROM links WHERE name=?", (old,)).fetchone()
        has_new = c.execute("SELECT 1 FROM links WHERE name=?", (new,)).fetchone() is not None
        if r is None:
            answer = "none"
            if not has_new: c.execute("INSERT OR IGNORE INTO state(k, v) SELECT ?, v FROM state WHERE k=?", (BLOCKED + new, BLOCKED + old))
        elif has_new:
            answer = "kept"
            c.execute("DELETE FROM links WHERE name=?", (old,))
            c.execute("DELETE FROM talks WHERE chat=?", (r["chat"],))
        else:
            answer = "moved"
            c.execute("UPDATE links SET name=? WHERE name=?", (new, old))
            c.execute("DELETE FROM state WHERE k=?", (BLOCKED + new,))                 # linked now: no note, as _put keeps it
        c.execute("DELETE FROM codes WHERE name=?", (old,))
        c.execute("DELETE FROM state WHERE k=? OR (substr(k, 1, ?)=? AND instr(substr(k, ?), ':')=0)", (BLOCKED + old, len(own), own, len(own) + 1))   # a date holds no colon
    return answer


def unlink_chat(chat):
    """-> the name the chat was linked to (there or not), or None"""
    r = _drop("chat", chat)
    return r["name"] if r else None


def linked():
    """every link: {name: dict(handle, at)}"""
    with tgdb.db(read=True) as c:
        return {r["name"]: dict(handle=r["handle"], at=r["at"]) for r in c.execute("SELECT name, handle, at FROM links")}


# ---- who is there
def _accounts_now():
    """the accounts, in one read; None while the file cannot be read"""
    data, ok = _accounts._read()
    return data if ok else None


def _stand_in(name, data):
    """app.py's _stand_in: a person while nothing is published, from their record; None for a name removed on the admin page
    that has no record since"""
    if name in data["removed"] and not isinstance(data["people"].get(name), dict): return None
    r = _accounts.record(data, name)
    return dict(name=name, short=name, depts=list(r["depts"]), role="", teaches=False, staff_only=False, group=r["group"] or "teacher",
                extras=r["extras"], username=r["username"], off=r["off"], has_password=bool(r["pw"]), last=max(r["signins"], default=None),
                n=r["n"], must_change=r["must_change"])


def _there(name):
    """the person as app.py's who() gives them (no password hash), or None"""
    data = _accounts_now()
    if data is None: return None
    pub = store.published()
    p = _accounts.find(name, pub, data)
    if p is None and not pub: p = _stand_in(name, data)
    if p is None or p["off"]: return None
    p.pop("pw", None)
    return p


def _able(p, own=False):
    """p, a person or None, has relief now; own: or has absences of their own with no relief (EAS staff), for OWN_KINDS alone"""
    return bool(({"relief", "absence.own"} if own else {"relief"}) & _rights.rights(p, VIA))


def person(chat):
    with tgdb.db(read=True) as c:
        r = c.execute("SELECT name FROM links WHERE chat=?", (chat,)).fetchone()
    return _there(r["name"]) if r else None


def name_of(chat, own=False):
    p = person(chat)
    return p["name"] if _able(p, own) else None


def rights_of(chat):
    """what the chat's person may do now: what their personal code gives (accounts/rights.py), none for nobody"""
    return _rights.rights(person(chat), VIA)


def rights_named(name):
    """as rights_of, of a person by their name (linked or not)"""
    return _rights.rights(_there(name), VIA)


def chat_of(name, own=False):
    with tgdb.db(read=True) as c:
        r = c.execute("SELECT chat FROM links WHERE name=?", (name,)).fetchone()
    return r["chat"] if r and _able(_there(name), own) else None


def reachable(pub=None, own=False):
    """{name: chat} of everyone linked who is there and has relief now, the accounts read once (pub: the published timetable,
    read when None)"""
    data = _accounts_now()
    if data is None: return {}
    if pub is None: pub = store.published()
    known = {p["name"]: p for p in _accounts.staff(pub, data)}
    with tgdb.db(read=True) as c:
        got = {r["name"]: r["chat"] for r in c.execute("SELECT name, chat FROM links")}
    return {n: chat for n, chat in got.items() if _able(known.get(n) or (None if pub else _stand_in(n, data)), own)}
