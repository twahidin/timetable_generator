"""Relief requests cleared as test data: taken out of the app whole, kept aside for DAYS days so that one can be put back, then
deleted for good, the absences with no relief (relief/away.py) as the relief requests (the lead, 31 December 2026; docs/superpowers/specs/2026-12-31-relief-leave-out-and-clear-test-requests-design.md).

A cleared request is DATA/relief/cleared/<id>.json: dict(record, by, at, messages: its rows of the Telegram outbox; away: it is an absence with no relief). Its work files
stay in their folder until it is deleted for good: nothing reaches them without the record. Its messages go with it, so that nobody
hears that a relief of it is off, and come back with it, so that nobody hears of it twice. A request an exam or event made is
never cleared: it follows its schedule. Whoever clears asks for what was shown: one changed since (its mark) is left.

Everything here holds the sweep's lock (tell._going, so a sweep that read the request before is over) and then absences._LOCK, in that
order, as relief.tell asks. The copy is written before the request goes: stopped in between, the request is there and counts, its
copy is passed over, and expire gives it its messages again."""
import datetime, hashlib, json, logging, os, shutil, sqlite3

import store
from relief import absences as _absences
from relief import away as _away
from relief import cover as _cover
from relief import files as _files
from relief import lessons as _lessons
from relief import tell as _tell
from relief import tgdb

DIR = os.path.join(store.DATA, "relief", "cleared")
DAYS = 30
_log = logging.getLogger("relief.cleared")
GONE = "This request is not kept any more. Reload the page."


def _path(id):
    id = str(id)
    if not id.isascii() or not id.isalnum(): raise ValueError(GONE)
    return os.path.join(DIR, f"{id}.json")


def _store(away):
    """where a request of that kind is kept: relief/away.py or relief/absences.py, alike in _path and _save"""
    return _away if away else _absences


def _mark(r):
    """what a request was when it was shown: another when anything of it has changed"""
    return hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()[:16]


def _line(r, today, waiting=(), away=False):
    """a request as the page lists it: never the reason or the remarks. eas: an absence with no relief. told: whose relief it is, sent out to them, and waiting:
    who was told of a relief of it that is theirs no more, and has not heard so yet"""
    lessons, days = [x for x in r.get("lessons") or [] if isinstance(x, dict)], [str(d) for d in r.get("dates") or []]
    told = {c["relief"] for x in lessons if str(x.get("date")) >= today for c in _cover.covers(x) if _cover.state(r, x, c) in _cover.APPROVED and _cover.sent_out(c)}
    state = "Cancelled" if r.get("cancelled") else "To come" if any(d >= today for d in days) else "Past"
    return dict(id=r["id"], eas=away, taught=bool(r.get("taught")), teacher=str(r.get("teacher") or ""), dates=days, lessons=len(lessons), by=str(r.get("by") or ""), at=str(r.get("at") or ""), state=state, told=sorted(told | set(waiting)))


def rows() -> list:
    """every request that may be cleared, the newest first, each with its mark"""
    today, records = _lessons.today().isoformat(), _absences.all_records()
    waiting = _waiting(records)
    got = [dict(_line(r, today, waiting.get(r["id"], ())), mark=_mark(r)) for r in records if not r.get("exams")]
    return sorted(got + [dict(_line(r, today, away=True), mark=_mark(r)) for r in _away.all_records()], key=lambda v: v["at"], reverse=True)


def _of(ref, theirs):
    """the id of the request a message is of: a relief's, the one that holds it now (an own absence takes over a backup's), any other's
    the one it names; theirs: {teacher: their records}. None when it is of none"""
    try:
        got = _tell._holder(theirs.get(ref["absent"], []), ref) if ref.get("absent") and ref.get("ckey") else None
        return got[0]["id"] if got else ref.get("id")
    except (AttributeError, KeyError, TypeError, ValueError): return None


def _by_teacher(records):
    out = {}
    for r in records: out.setdefault(r.get("teacher"), []).append(r)
    return out


def _ref(row):
    try: ref = json.loads(row["ref"]) if row["ref"] else None
    except ValueError: return None
    return ref if isinstance(ref, dict) else None


def _waiting(records):
    """{request id: who was told of a relief of it for a lesson not over, and not yet that it is theirs no more}"""
    with tgdb.db(read=True) as c: told = {row["key"]: dict(state=row["state"], ref=_ref(row)) for row in c.execute("SELECT key, state, ref FROM outbox")}
    now, theirs, out = datetime.datetime.fromisoformat(_absences._now()), _by_teacher(records), {}
    for key, t in told.items():
        own, ends = _tell._own(key, t["ref"]), _tell._time((t["ref"] or {}).get("ends"))
        if own is None or t["state"] not in _tell.SENT or ends is None or ends <= now: continue
        if any(_tell._there(told, f"{kind}:{own}") for kind in ("gone", "moved")): continue
        i = _of(t["ref"], theirs)
        if i and isinstance(t["ref"].get("who"), str): out.setdefault(i, set()).add(t["ref"]["who"])
    return out


def _messages(c, ids, records):
    """the outbox rows of the requests ids (_of); only those that could be theirs are looked into: everybody waits meanwhile"""
    out, theirs = {i: [] for i in ids}, _by_teacher(records)
    absent = {r.get("teacher") for r in records if r["id"] in out}
    for row in c.execute("SELECT * FROM outbox"):
        ref = _ref(row)
        if ref is None or not (ref.get("id") in out or ref.get("absent") in absent): continue
        i = _of(ref, theirs)
        if i in out: out[i].append(dict(row))
    return out


def _restore(c, v):
    """the messages of a copy, in the outbox again"""
    for m in v.get("messages") or []:
        c.execute(f"INSERT OR IGNORE INTO outbox({', '.join(m)}) VALUES ({', '.join('?' * len(m))})", list(m.values()))


def clear(shown, by) -> dict:
    """the requests of shown ([dict(id, mark)]) that are still what they were -> dict(cleared, left: ids). One the disk refuses is
    left as it was, and the rest go on"""
    done, left = [], []
    with _tell._going, _absences._LOCK:
        records, go = _absences.all_records(), {}
        aways = {r["id"]: r for r in _away.all_records()}
        have = {**{r["id"]: r for r in records}, **aways}
        for v in shown:
            r = have.get(v["id"])
            if r is not None and not r.get("exams") and _mark(r) == v["mark"]: go[r["id"]] = r
        left = list(dict.fromkeys(v["id"] for v in shown if v["id"] not in go))
        if go:
            with tgdb.db(read=True) as c: messages = _messages(c, list(go), records)
            os.makedirs(DIR, exist_ok=True)
            for i, r in go.items():
                try:
                    store.write_json(_path(i), dict(record=r, by=by, at=_absences._now(), messages=messages[i], away=i in aways))
                    with tgdb.db() as c:                       # the messages stay if the request does
                        c.executemany("DELETE FROM outbox WHERE key=?", [(m["key"],) for m in messages[i]])
                        os.remove(_store(i in aways)._path(i))
                    done.append(i)
                except (OSError, sqlite3.Error) as e:
                    _log.error("a request could not be cleared (%s)", type(e).__name__)
                    left.append(i)
    return dict(cleared=done, left=left)


def _all():
    """[(id, the copy)] of what was cleared and has not come back"""
    out = []
    for f in os.listdir(DIR) if os.path.isdir(DIR) else []:
        if not f.endswith(".json"): continue
        v = store.read_json(os.path.join(DIR, f), None)
        if isinstance(v, dict) and isinstance(v.get("record"), dict) and v["record"].get("id") == f[:-5]: out.append((f[:-5], v))
    return out


def _until(v):
    """the moment it is deleted for good"""
    return datetime.datetime.fromisoformat(v["at"]) + datetime.timedelta(days=DAYS)


def _over(v): return datetime.datetime.fromisoformat(_absences._now()) > _until(v)
def _back(id, v): return os.path.exists(_store(v.get("away"))._path(id))


def held() -> list:
    """what can be put back, the last cleared first: as rows, with who cleared it, when, and the last day it is kept"""
    today = _lessons.today().isoformat()
    got = [dict(_line(v["record"], today, away=bool(v.get("away"))), by=v["by"], at=v["at"], until=_until(v).date().isoformat()) for i, v in _all() if not _over(v) and not _back(i, v)]
    return sorted(got, key=lambda v: v["at"], reverse=True)


def _return(records, r):
    """in memory: a backup made meanwhile gives its lessons to r, as to any absence of their own (absences._take_over); r keeps its
    own cover of one nobody is approved for there -> the backups to save"""
    moving = _absences._moving(records, r["teacher"], [x for x in r["lessons"] if x.get("needed") or _absences.self_study(x)])
    keep = {k: {f: x[f] for f in _absences.COVER if f in x} for o, moved in moving for k, y in moved.items() for x in r["lessons"]
            if x["key"] == k and not any(c.get("approved") for c in _cover.covers(y))}
    out = _absences._take_over(moving, r)
    for x in r["lessons"]:
        if x["key"] not in keep: continue
        for f in _absences.COVER: x.pop(f, None)
        x.update(keep[x["key"]])
    return out


def put_back(id) -> dict:
    """a cleared request is there again, whole, with its messages -> the record; refused with GONE when it is not kept, and as a new
    request is when its teacher has another over the same lessons by now"""
    with _tell._going, _absences._LOCK:
        path = _path(id)
        v = dict(_all()).get(str(id))
        if v is None or _over(v) or _back(id, v): raise ValueError(GONE)
        r, backups = v["record"], []
        if not r.get("cancelled") and v.get("away"): _away._no_twice(r)
        elif not r.get("cancelled"):
            records = _absences.all_records()
            _absences._no_overlap(records, r["teacher"], [x for x in r["lessons"] if x.get("needed") or _absences.self_study(x)])
            backups = _return(records, r)
        with tgdb.db() as c:
            _restore(c, v)
        _store(v.get("away"))._save(r)
        for o in backups: _absences._save(o)
        os.remove(path)
    return r


def expire() -> int:
    """what has been kept its DAYS is deleted for good, with its work files and its Telegram buttons -> how many. One whose request
    is there (stopped half way) has its messages again and loses its copy alone, at once. Runs every minute (app.py) and whenever the page reads the list"""
    n = 0
    for i, v in _all():
        if not _over(v) and not _back(i, v): continue
        with _tell._going, _absences._LOCK:
            if not os.path.exists(_path(i)): continue
            if _back(i, v):
                with tgdb.db() as c: _restore(c, v)
            elif not _over(v): continue
            else:
                shutil.rmtree(_files._folder(i), ignore_errors=True)
                with tgdb.db() as c: c.execute("DELETE FROM buttons WHERE id=?", (i,))
            try: os.remove(_path(i))
            except FileNotFoundError: continue
        n += 1
    return n
