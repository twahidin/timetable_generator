"""What is said on Telegram of an absence with no relief (relief/away.py): to the reporting officer who, when and the kind of reason, and to
the person when somebody else sent, changed or cancelled it. relief/tell.py makes these with its own messages (of) and keeps, sends and
checks them as those. Pure: no file is read here. Never anything typed: "Other" is said as Other, and no remark or why.

away:{id}:{n}:{ro or person}, once for each state n of it (state): 0 as sent, then 1, 2 for each change, off when cancelled. One not sent before
the next came is dropped (true), and the next says it all. An officer who does not know of it yet is told of it as new, with its
days as they are now, and nothing of one cancelled by then. Whoever did it is not told. At any hour, until its last day is over.

awayneeds:{id}:{person}: to the relief team in their window, once, when it needs relief after all (needed)."""
import re

from relief import absences as _absences
from relief import awaylessons as _awaylessons
from relief import words

KIND = "away"
PREFIX = "away:"
SENT = ("sent", "unsure")
OPEN = "Open in the app"
NEEDS, NEEDS_PREFIX, OPEN_ALL = "awayneeds", "awayneeds:", "Open All Relief Requests"


def state(r) -> str:
    return "off" if r.get("cancelled") else str(len(r.get("changes") or []))


def _last(r):
    """(when, by whom) it came to its state"""
    c = r.get("cancelled") or (r.get("changes") or [None])[-1] or r
    return c["at"], c.get("by")


def _when(r): return f"{words.days(r)} ({r['start']} to {r['end']})" if r.get("start") else f"{words.days(r)} (whole day)"


def _role(r, name): return "person" if name == r["teacher"] else "ro"          # in the key, as a name may change at a publish


def _knows(told, r, name):
    """name was told of it, or sent or changed it themselves"""
    mine = re.compile(re.escape(f"{PREFIX}{r['id']}:") + r"\w+" + ":" + _role(r, name))
    return name == r.get("by") or any(c.get("by") == name for c in r.get("changes") or []) or any(t["state"] in SENT for k, t in told.items() if mine.fullmatch(k))


def _text(r, name, by, knows):
    n = state(r)
    if name == r["teacher"]:
        did = "cancelled your absence" if n == "off" else "submitted an absence for you" if n == "0" else "changed your absence"
        return f"{by} {did}: {_when(r)}."
    if n == "off": return f"❌ {r['teacher']}'s absence on {words.days(r)} was cancelled by {by}."
    kind = r.get("reason") if r.get("reason") in _absences.REASONS else "Other"          # one of the list, never anything typed
    return f"✏️ {r['teacher']}'s absence was changed. Now: {_when(r)}: {kind}." if knows else f"{r['teacher']} will be away on {_when(r)}: {kind}.\nNo relief is needed."


def of(w, r) -> list:
    """the messages there should be of record r now, w as tell.due has it (w.own: who can be reached, EAS staff too)"""
    at, by = _last(r)
    if max(r["dates"]) < w.today.isoformat() or not w.after(at): return []
    out, n = [], state(r)
    for name in dict.fromkeys((r.get("reporting_officer"), r["teacher"])):
        if not name or name == by or name not in w.own: continue
        knows = _knows(w.told, r, name)
        if n == "off" and name != r["teacher"] and not knows: continue
        tab = "mine" if name == r["teacher"] else "staff"
        out.append(dict(key=f"{PREFIX}{r['id']}:{n}:{_role(r, name)}", name=name, kind=KIND, text=_text(r, name, by, knows), buttons=[[dict(text=OPEN, url=f"{w.base}/relief#{tab}")]], files=[],
                        ref=dict(id=r["id"], n=n)))
    return out


def needed(w, r) -> list:
    """to each of the relief team, once an absence: it was taken with nothing to cover, and since then there are lessons. Nothing while the
    exams and events cannot be read"""
    if not r.get("taught") or w.links is None or not w.team: return []
    days = _awaylessons.came_up(r, w.pub, w.settings, w.links, w.records, w.today.isoformat())
    if not days: return []
    text = f"{r['teacher']} is away on {words.days(dict(dates=days))}, sent in with no lessons to cover. They have lessons then now, and no relief was asked for."
    return [dict(key=f"{NEEDS_PREFIX}{r['id']}:{n}", name=n, kind=NEEDS, text=text, buttons=[[dict(text=OPEN_ALL, url=f"{w.base}/relief#inbox")]], files=[], ref=dict(id=r["id"]))
            for n in w.team if n != r["teacher"]]


def true(r, ref, name, today) -> bool:
    """a queued message may still go: record r (None: it was cleared) is as it was then, and still to come"""
    return r is not None and state(r) == ref["n"] and max(r["dates"]) >= today.isoformat() and name in (r["teacher"], r.get("reporting_officer"))
