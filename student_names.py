"""Where a student's name comes from. The site keeps Student IDs only; the names are read from the school's hub (CTSS
Hub, which holds every student's account) into this process's memory and put onto pages and files at the moment they are
made. Nothing here writes a file.

A student's hub username is their Student ID on the Students step (the school puts it there; accounts/hub.py signs a
student in by the same match), so the hub's answer is {username: name}. The two are compared as `key` makes them: letter
case and spaces aside.

Settings (read from os.environ at call time): HUB_API_URL (the hub API's address) and HUB_API_KEY (the key the two share:
the hub sends it on its own calls here, and this site sends it to read the names). Neither, nor a name, nor a row, is ever
logged, printed or put into an error text."""
import hashlib, json, os, re, sys, threading, time
import urllib.error, urllib.request
from collections.abc import Mapping

REFRESH = 300      # seconds before a good copy is read again
RETRY = 60         # seconds before a failed read is tried again
TIMEOUT = 5        # the longest get() waits for the first read
HTTP_TIMEOUT = 15  # the longest one request to the hub may take (in the background; get() never waits for it)
PATH = "/timetable-app/student-names"
MOST = 4_000_000   # bytes of answer read: a school's names are a few hundred thousand; more than this is not the hub's answer
KEY_LEAST = 24     # as accounts/hub.py asks of the same key

UNREACHABLE = "The hub could not be reached."
KEY_REFUSED = "The hub refused this site's key."
NOT_CONNECTED = "The hub has no key for this site yet."
NOT_FOUND = "The hub does not give student names yet."
BAD_ANSWER = "The hub's answer could not be read."
NO_HEADER = BAD_ANSWER    # parse() met rows with no heading: fetch() always sends one, so this is an answer that could not be read

_now = time.monotonic     # tests replace these two clocks
_wall = time.time

_lock = threading.Lock()  # guards everything below; never held while fetch() runs
_copy = None              # the Names of the last good read; None until one has been read
_counts = dict(twice=0, no_id=0)
_read_at = None           # wall time of the last good read
_error = None
_next_at = None           # monotonic time after which a read is due (None: now)
_run = None               # the read in flight: a threading.Event that is set when it ends, or None
_streak_logged = False


class Problem(Exception):
    """a failure whose text is one of the fixed sentences above (so it is safe to show)"""


def key(sid) -> str:
    """a Student ID as it is compared: no spaces, capitals (as a student from the hub is found, app._hub_student)"""
    return "".join(str(sid).split()).upper()


class Names(Mapping):
    """{Student ID: name}, read-only, that finds an ID whatever its letter case and spaces: names["s001"] is names["S001"].
    Walking it gives the IDs as the hub wrote them"""
    __slots__ = ("_by", "_ids")

    def __init__(self, names):
        self._by, self._ids = {}, []
        for sid, nm in names.items():
            k = key(sid)
            if k and k not in self._by: self._by[k] = nm; self._ids.append(sid)

    def __getitem__(self, sid):
        if not isinstance(sid, (str, int)): raise KeyError(sid)
        return self._by[key(sid)]
    def __iter__(self): return iter(self._ids)
    def __len__(self): return len(self._ids)
    def __contains__(self, sid): return isinstance(sid, (str, int)) and key(sid) in self._by


# ---- settings ----

def _settings():
    url = (os.environ.get("HUB_API_URL") or "").strip().rstrip("/")
    return (url if url.startswith(("https://", "http://")) else ""), (os.environ.get("HUB_API_KEY") or "").strip()


def _set_up() -> bool:
    url, k = _settings()
    return bool(url) and len(k) >= KEY_LEAST


# ---- the one place that talks to the hub ----

class _Stay(urllib.request.HTTPRedirectHandler):
    """no redirect is followed: the key goes to the address set and nowhere else"""
    def redirect_request(self, *a, **k): return None


def _ask(url, k):
    """(status, body bytes) of one GET with the key; raises OSError when the hub cannot be reached"""
    req = urllib.request.Request(url, headers={"X-Hub-Key": k, "Accept": "application/json"})
    try:
        with urllib.request.build_opener(_Stay).open(req, timeout=HTTP_TIMEOUT) as r:
            return r.status, r.read(MOST + 1)
    except urllib.error.HTTPError as e:
        return e.code, b""


def fetch() -> list:
    """the hub's students as rows under a heading row, [["Student ID", "Name"], [id, name], ...] (the only function that
    uses the network or the key). Raises Problem with one of the fixed sentences; any other exception means the same as
    UNREACHABLE and its text is not to be shown."""
    url, k = _settings()
    try:
        code, body = _ask(url + PATH, k)
    except Exception:
        raise Problem(UNREACHABLE) from None
    if code != 200:
        raise Problem({401: KEY_REFUSED, 403: KEY_REFUSED, 503: NOT_CONNECTED, 404: NOT_FOUND}.get(code, UNREACHABLE))
    if len(body) > MOST: raise Problem(BAD_ANSWER)
    try:
        got = json.loads(body.decode("utf-8"))["students"]
        assert isinstance(got, list)
        return [["Student ID", "Name"]] + [[str(x.get("id") or ""), str(x.get("name") or "")] for x in got if isinstance(x, dict)]
    except Exception:
        raise Problem(BAD_ANSWER) from None


# ---- reading the rows ----

def _one_line(x) -> str:
    """text with every run of white space and control characters (a line break from Alt-Enter in a cell, a tab, U+2028) made one space, then trimmed"""
    return re.sub(r"[\s\x00-\x1f\x7f\u2028\u2029]+", " ", str(x)).strip()


def parse(rows) -> tuple:
    """({Student ID: name}, dict(twice=n, no_id=n)). The header row is the first with a cell headed Student ID (or ID)
    and one headed Name (any case); IDs are trimmed text; the first row wins for an ID met twice (two IDs that differ
    only in letter case or spaces are one ID: `key`)."""
    idc = namec = hdr = None
    for i, row in enumerate(rows):
        cells = [str(c).strip().casefold() for c in row]
        ic = next((j for j, c in enumerate(cells) if c in ("student id", "id")), None)
        nc = next((j for j, c in enumerate(cells) if c == "name"), None)
        if ic is not None and nc is not None:
            idc, namec, hdr = ic, nc, i
            break
    if hdr is None: raise ValueError(NO_HEADER)
    names, seen, twice, no_id = {}, set(), 0, 0
    for row in rows[hdr + 1:]:
        sid = _one_line(row[idc]) if idc < len(row) else ""
        nm = _one_line(row[namec]) if namec < len(row) else ""
        if not nm: continue                  # nothing to show for this row
        if not sid: no_id += 1; continue
        if key(sid) in seen: twice += 1; continue
        seen.add(key(sid)); names[sid] = nm
    return names, dict(twice=twice, no_id=no_id)


# ---- the copy in memory ----

def _read():
    """the body of one read, run in its own thread: fetch, parse, then put the result in place under the lock. Whatever
    happens, the read ends: the result (or the failure) is stored, _run is cleared and the waiters are let go"""
    global _copy, _counts, _read_at, _error, _next_at, _run, _streak_logged
    names = counts = None
    err = UNREACHABLE
    try:
        try:
            rows = fetch()
        except Problem as p:
            err = str(p)
        except BaseException as e:
            _log_once(type(e).__name__)
        else:
            try:
                names, counts = parse(rows)
                err = None
            except ValueError as e:
                if str(e) == NO_HEADER: err = NO_HEADER
            except BaseException as e:
                _log_once(type(e).__name__)
    except BaseException:
        pass            # a failure to log is not to leave the read stuck
    finally:
        with _lock:
            if err is None:
                _copy, _counts, _read_at, _error = Names(names), counts, _wall(), None
                _next_at = _now() + REFRESH
                _streak_logged = False
            else:
                _error = err
                _next_at = _now() + RETRY
                if _copy is None: _counts = dict(twice=0, no_id=0)
            done, _run = _run, None
        if done is not None: done.set()


def _log_once(what):
    """one stderr line per failure streak: the exception's class name only"""
    global _streak_logged
    with _lock:
        first = not _streak_logged
        _streak_logged = True
    if first: print(f"student names: read failed ({what})", file=sys.stderr)


def _begin(force=False):
    """the event of the read in flight, starting one if none is and one is due (or force). None: nothing is running"""
    global _run
    with _lock:
        if _run is not None: return _run
        if not force and _next_at is not None and _now() < _next_at: return None
        _run = threading.Event()
        ev = _run
    try:
        threading.Thread(target=_read, name="student-names-read", daemon=True).start()
    except BaseException:
        with _lock:
            if _run is ev: _run = None
        ev.set()
        return None
    return ev


def get():
    """{Student ID: name} from memory, as a read-only mapping that finds an ID whatever its letter case (Names; as_dict() for a plain dict). A copy older than REFRESH is read again by one background thread while the old
    copy is served; with no copy yet, waits at most TIMEOUT for the first read and then returns {} while it goes on."""
    if not _set_up(): return {}
    ev = _begin()
    with _lock:
        have = _copy is not None
    if not have and ev is not None:
        ev.wait(TIMEOUT)
    with _lock:
        return _copy if _copy is not None else {}


def as_dict(ids=None) -> dict:
    """a plain dict of the names (those of `ids` only, when given), safe to change or serialise"""
    names = get()
    return {i: names[i] for i in ids if i in names} if ids is not None else dict(names)


def name(sid: str) -> str:
    """the name of a student, else the ID itself"""
    return get().get(sid) or sid


def ready() -> bool:
    """whether a good copy has been read at least once (even if the latest read failed); never waits"""
    if not _set_up(): return False
    _begin()
    with _lock:
        return _copy is not None


def refresh() -> dict:
    """read now and wait for it (the Admin button); returns status()"""
    if _set_up():
        ev = _begin(force=True)
        if ev is not None: ev.wait(HTTP_TIMEOUT + 5)
    return status()


def status(site_ids=()) -> dict:
    """what the Admin page shows. `error` is a fixed sentence, never the key, the hub's address or a name"""
    set_up = _set_up()
    with _lock:
        cp, counts, at, err = _copy, dict(_counts), _read_at, _error
    if not set_up:
        return dict(set_up=False, read_at=None, names=0, missing=0, twice=0, no_id=0, error=None)
    have = cp or {}
    site = {key(s) for s in site_ids} - {""}
    missing = len(site - {key(i) for i in have})
    return dict(set_up=True, read_at=time.strftime("%Y-%m-%d %H:%M", time.localtime(at)) if at else None,
                names=len(have), missing=missing, twice=counts["twice"], no_id=counts["no_id"], error=err)


def stamp() -> str:
    """a hash that changes when the names change"""
    names = get()
    return hashlib.sha256(json.dumps(sorted(names.items()), ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def join(model: dict) -> dict:
    """a shallow copy of a published model whose students are copies with `name` set from name(id); the model given is
    never changed (a published model is shared between requests)"""
    out = dict(model)
    names = get()
    out["students"] = [dict(s, name=names.get(s.get("id")) or s.get("id")) for s in model.get("students") or []]
    return out


def _reset():
    """forget everything read (for tests)"""
    global _copy, _counts, _read_at, _error, _next_at, _run, _streak_logged
    with _lock:
        _copy, _counts, _read_at, _error, _next_at, _run, _streak_logged = None, dict(twice=0, no_id=0), None, None, None, None, False
