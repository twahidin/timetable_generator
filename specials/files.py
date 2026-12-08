"""Special timetables on disk: one JSON file each under DATA/specials (the shape of exams/schedules.py)."""
import datetime
import logging
import os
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
