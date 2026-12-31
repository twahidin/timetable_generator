"""Special timetables on disk: one JSON file each under DATA/specials (the shape of exams/schedules.py)."""
import copy
import datetime
import logging
import os
import sys
import threading
from zoneinfo import ZoneInfo

import store
from specials import rules

logger = logging.getLogger(__name__)
DIR = os.path.join(store.DATA, "specials")
_LOCK = threading.RLock()   # one process, threads: held by a route from loading a record to saving it


def editing():
    """the lock a route holds from loading a special timetable to saving it, so two saves at once never undo each other"""
    return _LOCK


def _path(id):
    id = str(id)
    if not id.isalnum():
        raise ValueError("Not a special timetable.")
    return os.path.join(DIR, f"{id}.json")


def _now():
    """the school's date and time, as the other stamps are (the server runs on UTC)"""
    return datetime.datetime.now(ZoneInfo(os.environ.get("SCHOOL_TZ") or "Asia/Singapore")).replace(tzinfo=None).isoformat(timespec="seconds")


def load(id):
    try:
        s = store.read_json(_path(id), None)
    except ValueError:
        return None
    return s if isinstance(s, dict) else None


def save(sp, by) -> dict:
    """write it at once with saved_at, saved_by and rev + 1; returns what was written"""
    out = dict(sp, saved_at=_now(), saved_by=by)
    with _LOCK:
        old = load(out["id"])
        out["rev"] = (old.get("rev") if old and isinstance(old.get("rev"), int) else 0) + 1
        os.makedirs(DIR, exist_ok=True)
        store.write_json(_path(out["id"]), out)
    return out


def all_saved() -> list:
    """every saved special timetable, as stored; a file that cannot be read as one is skipped with one log line"""
    out = []
    if os.path.isdir(DIR):
        for f in sorted(os.listdir(DIR)):
            if f.endswith(".json"):
                path = os.path.join(DIR, f)
                s = store.read_json(path, None)
                if isinstance(s, dict) and s.get("id"):
                    out.append(s)
                elif os.path.exists(path):
                    logger.warning("specials: %s cannot be read as a special timetable; skipped", f)
    return out


def delete(id) -> None:
    with _LOCK:
        try:
            os.remove(_path(id))
        except (FileNotFoundError, ValueError):
            pass


def _renamed(names, m, hit):
    """names with each name in m (old -> new) read as its new one, kept once in its first place; hit gets the old names met"""
    out = []
    for n in names or []:
        if n in m:
            hit.add(n)
        n = m.get(n, n)
        if n not in out:
            out.append(n)
    return out


def rename_teachers(pairs) -> int:
    """pairs: (old name, new name). In every record's lessons, its approved copy's lessons and in_charge, an old name becomes the
    new one; each record that changed is saved (by "app", with a line in its log; a renamed name needs no new approval, so one
    sent and waiting stays the one that was sent). Returns how many records changed. A record that cannot be worked through is
    left as it is (one WARNING line) and the others still follow"""
    m = {str(o): str(n) for o, n in pairs or [] if o != n}
    if not m:
        return 0
    done = 0
    with _LOCK:
        for sp in all_saved():
            try:
                done += _rename_one(sp, m)
            except Exception as e:
                print(f"WARNING: a renamed teacher could not be followed into a special timetable ({type(e).__name__})", file=sys.stderr, flush=True)
    return done


def _rename_one(sp, m) -> int:
    """rename_teachers for one record: 1 when it changed and was saved, else 0"""
    out, hit = copy.deepcopy(sp), set()
    for x in list(out.get("lessons") or []) + list((out.get("approved") or {}).get("lessons") or []):
        x["teachers"] = _renamed(x.get("teachers"), m, hit)
        if x.get("named"):
            x["named"] = _renamed(x["named"], m, hit)
    if out.get("in_charge") in m:
        hit.add(out["in_charge"])
        out["in_charge"] = m[out["in_charge"]]
    if not hit:
        return 0
    if out.get("sent_fp") and out["sent_fp"] == rules.fp(sp):
        out["sent_fp"] = rules.fp(out)
    now = _now()
    for o in sorted(hit):
        rules.log(out, "app", "teacher renamed", "%s → %s" % (o, m[o]), now)
    save(out, "app")
    return 1


def approved_copies() -> list:
    return [a for a in (rules.as_approved(s) for s in all_saved()) if a]


def stamp() -> tuple:
    """what the folder holds, as sorted (name, mtime_ns, size), from one directory scan and no file read; () when there is no folder"""
    try:
        with os.scandir(DIR) as it:
            rows = []
            for e in it:
                if e.name.endswith(".json"):
                    try:
                        st = e.stat()
                    except OSError:
                        continue
                    rows.append((e.name, st.st_mtime_ns, st.st_size))
    except OSError:
        return ()
    return tuple(sorted(rows))
