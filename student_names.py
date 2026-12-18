"""Where a student's name comes from. The site keeps Student IDs only; the names are read from a Google Sheet into this
process's memory and put onto pages and files at the moment they are made. Nothing here writes a file.

Settings (read from os.environ at call time): STUDENT_NAMES_SHEET (the sheet's ID or its full link), STUDENT_NAMES_TAB
(optional, else the first tab), STUDENT_NAMES_KEY (the robot account's key, as JSON text). None of the three, nor a name,
nor a row, is ever logged, printed or put into an error text."""
import hashlib, json, os, re, sys, threading, time, types
from urllib.parse import quote

REFRESH = 300      # seconds before a good copy is read again
RETRY = 60         # seconds before a failed read is tried again
TIMEOUT = 5        # the longest get() waits for the first read
HTTP_TIMEOUT = 15  # the longest one request to Google may take (in the background; get() never waits for it)
SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"

NOT_SHARED = "The sheet is not shared with the robot account."
NOT_FOUND = "The sheet or its tab was not found."
KEY_REFUSED = "Google refused the key."
UNREACHABLE = "Google could not be reached."
NO_HEADER = "The sheet needs a column headed Student ID and one headed Name."

_now = time.monotonic     # tests replace these two clocks
_wall = time.time

_lock = threading.Lock()  # guards everything below; never held while fetch() runs
_copy = None              # {Student ID: name} of the last good read; None until one has been read
_counts = dict(twice=0, no_id=0)
_read_at = None           # wall time of the last good read
_error = None
_next_at = None           # monotonic time after which a read is due (None: now)
_run = None               # the read in flight: a threading.Event that is set when it ends, or None
_streak_logged = False


class Problem(Exception):
    """a failure whose text is one of the fixed sentences above (so it is safe to show)"""


# ---- settings ----

def _settings():
    sheet = (os.environ.get("STUDENT_NAMES_SHEET") or "").strip()
    m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]+)", sheet)
    if m: sheet = m.group(1)
    return sheet, (os.environ.get("STUDENT_NAMES_TAB") or "").strip(), (os.environ.get("STUDENT_NAMES_KEY") or "").strip()


def _set_up() -> bool:
    sheet, _tab, key = _settings()
    return bool(sheet and key)


# ---- the one place that talks to Google ----

def _credentials(info):
    from google.oauth2 import service_account
    return service_account.Credentials.from_service_account_info(info, scopes=[SCOPE])   # built in memory, no file


def _session(creds):
    from google.auth.transport.requests import AuthorizedSession
    return AuthorizedSession(creds)


NO_API = "The Google Sheets API is not switched on for the robot account's project."


def _reasons(r):
    """the reasons Google gave in an error body, read defensively (the body may not be JSON); never its text"""
    try:
        err = r.json().get("error")
        out = [d.get("reason") for d in err.get("details") or [] if isinstance(d, dict)]
        out += [d.get("reason") for d in err.get("errors") or [] if isinstance(d, dict)]
        return {x for x in out if isinstance(x, str)}
    except Exception:
        return set()


def _answer(session, url, params=None):
    """one GET; the response when it is 200, else a Problem with a fixed sentence"""
    from google.auth import exceptions as gx
    try:
        r = session.get(url, params=params, timeout=HTTP_TIMEOUT)
    except gx.TransportError:
        raise Problem(UNREACHABLE) from None
    except gx.RefreshError as e:
        raise Problem(UNREACHABLE if getattr(e, "retryable", False) else KEY_REFUSED) from None
    except Exception:
        raise Problem(UNREACHABLE) from None
    code = getattr(r, "status_code", 0)
    if code == 200: return r
    if code == 403 and _reasons(r) & {"SERVICE_DISABLED", "accessNotConfigured"}: raise Problem(NO_API)
    raise Problem({401: KEY_REFUSED, 403: NOT_SHARED, 404: NOT_FOUND, 400: NOT_FOUND}.get(code, UNREACHABLE))   # 400: Google's answer to a tab that is not there


def _a1(title):
    """a tab's title as the whole-sheet range, quoted as A1 notation asks, then URL-quoted"""
    return quote("'" + title.replace("'", "''") + "'", safe="")


def fetch() -> list:
    """the tab's rows as shown text (the only function that uses the network or the key). Raises Problem with one of
    the fixed sentences; any other exception means the same as UNREACHABLE and its text is not to be shown."""
    sheet, tab, key = _settings()
    try:
        creds = _credentials(json.loads(key))
    except Exception:       # not JSON, not a key, a field missing: all one thing
        raise Problem(KEY_REFUSED) from None
    base = f"https://sheets.googleapis.com/v4/spreadsheets/{quote(sheet, safe='')}"
    try:
        session = _session(creds)
    except Exception:
        raise Problem(UNREACHABLE) from None
    if not tab:             # no tab named: the first one that is not hidden
        try:
            sheets = _answer(session, base + "?fields=sheets.properties(title,hidden)").json().get("sheets") or []
            tab = next((s["properties"]["title"] for s in sheets if not s["properties"].get("hidden")), None)
        except Problem: raise
        except Exception:
            raise Problem(UNREACHABLE) from None
        if not tab: raise Problem(NOT_FOUND)
    r = _answer(session, f"{base}/values/{_a1(tab)}", {"valueRenderOption": "FORMATTED_VALUE"})
    try:
        rows = r.json().get("values") or []
    except Exception:
        raise Problem(UNREACHABLE) from None
    return [[str(c) for c in row] for row in rows if isinstance(row, list)]


# ---- reading the rows ----

def _one_line(x) -> str:
    """text with every run of white space and control characters (a line break from Alt-Enter in a cell, a tab, U+2028) made one space, then trimmed"""
    return re.sub(r"[\s\x00-\x1f\x7f\u2028\u2029]+", " ", str(x)).strip()


def parse(rows) -> tuple:
    """({Student ID: name}, dict(twice=n, no_id=n)). The header row is the first with a cell headed Student ID (or ID)
    and one headed Name (any case); IDs are trimmed text; the first row wins for an ID met twice."""
    idc = namec = hdr = None
    for i, row in enumerate(rows):
        cells = [str(c).strip().casefold() for c in row]
        ic = next((j for j, c in enumerate(cells) if c in ("student id", "id")), None)
        nc = next((j for j, c in enumerate(cells) if c == "name"), None)
        if ic is not None and nc is not None:
            idc, namec, hdr = ic, nc, i
            break
    if hdr is None: raise ValueError(NO_HEADER)
    names, twice, no_id = {}, 0, 0
    for row in rows[hdr + 1:]:
        sid = _one_line(row[idc]) if idc < len(row) else ""
        nm = _one_line(row[namec]) if namec < len(row) else ""
        if not nm: continue                  # nothing to show for this row
        if not sid: no_id += 1; continue
        if sid in names: twice += 1; continue
        names[sid] = nm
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
                _copy, _counts, _read_at, _error = types.MappingProxyType(names), counts, _wall(), None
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
    """{Student ID: name} from memory, as a read-only mapping (as_dict() for a plain dict). A copy older than REFRESH is read again by one background thread while the old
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
    """what the Admin page shows. `error` is a fixed sentence, never the key, the sheet ID or a name"""
    set_up = _set_up()
    with _lock:
        cp, counts, at, err = _copy, dict(_counts), _read_at, _error
    if not set_up:
        return dict(set_up=False, read_at=None, names=0, missing=0, twice=0, no_id=0, error=None)
    have = cp or {}
    missing = len({str(s).strip() for s in site_ids} - set(have)) if cp is not None else len({str(s).strip() for s in site_ids})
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
