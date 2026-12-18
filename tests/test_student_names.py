"""Plain-assert tests for the names source: .venv/bin/python tests/test_student_names.py
No test talks to Google or uses a real key: fetch() is replaced, and where fetch's own mapping is tried the credentials
and the HTTP session are fakes (and socket.socket is made to raise, so a stray connection would fail the test)."""
import copy, json, os, secrets, socket, sys, tempfile, threading, time, warnings
warnings.filterwarnings("ignore", message=".*urllib3.*doesn't match a supported version.*")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
for v in ("STUDENT_NAMES_SHEET", "STUDENT_NAMES_TAB", "STUDENT_NAMES_KEY"): os.environ.pop(v, None)
sys.path.insert(0, ROOT)
import student_names as N  # noqa: E402
from exams import seating  # noqa: E402
REAL_FETCH, REAL_CREDENTIALS = N.fetch, N._credentials
from google.auth import exceptions as gx  # noqa: E402
import requests  # noqa: E402

# ---- the Stage 1 behaviour, with nothing set up ----
assert N.get() == {} and N.ready() is False
assert N.name("S001") == "S001"
model = dict(school={"name": "Sample"}, students=[dict(id="S001", name="Old", cls="1A"), dict(id="S002", cls="1A")])
before = copy.deepcopy(model)
out = N.join(model)
assert model == before, "join changed the model it was given"
assert [s["name"] for s in out["students"]] == ["S001", "S002"] and out["school"] is model["school"]
assert out["students"][0] is not model["students"][0] and out is not model
assert N.join({}) == {"students": []}
assert seating.NO_NAMES == "Seat by name needs the student names from the Google Sheet. Pick another order."

# ---- parse ----
rows = [["Class list 2027"], ["Class", " student id ", "Notes", "NAME "],
        ["1A", " S001 ", "x", " Ada Test "], ["1A", "007", "", "Ben Test"], ["1B", "S001", "", "Second Row"],
        ["1B", "", "", "No Id Person"], ["", "", "", ""], ["1B", "S009", "", ""], ["1B", "S010"], ["1C", "S011", "", "Cy Test"]]
names, counts = N.parse(rows)
assert names == {"S001": "Ada Test", "007": "Ben Test", "S011": "Cy Test"}, names
assert counts == dict(twice=1, no_id=1), counts
assert N.parse([["ID", "Name"], ["a", "A"]])[0] == {"a": "A"}
for bad in ([], [["Student ID", "Notes"]], [["Name"], ["x"]], [["Class", "Surname"]]):
    try: N.parse(bad); raise AssertionError("no ValueError")
    except ValueError as e: assert str(e) == "The sheet needs a column headed Student ID and one headed Name."

# ---- white space and control characters inside a name or an ID become one space ----
n2, _ = N.parse([["Student ID", "Name"], ["S1", "Ann\nLee"], ["S\t2", "A\t\tB"], ["S3", "C\x00D\u2028E\x7fF "], ["S4", "\n\t"]])
assert n2 == {"S1": "Ann Lee", "S 2": "A B", "S3": "C D E F"}, n2

# ---- settings are read at call time; either missing means nothing is fetched ----
KEY = json.dumps({"made_up": "Key-Qq9Wv3"})
SHEET = "Sheet-Id-Zz81xK"
calls = []
gate = threading.Event()
def fake_fetch(): calls.append(1); return [["Student ID", "Name"], ["S001", "Ada Test"], ["S002", "Ben Test"]]
N.fetch = fake_fetch
clock = [1000.0]
N._now = lambda: clock[0]
for setup in ({}, {"STUDENT_NAMES_SHEET": SHEET}, {"STUDENT_NAMES_KEY": KEY}):
    N._reset(); os.environ.pop("STUDENT_NAMES_SHEET", None); os.environ.pop("STUDENT_NAMES_KEY", None); os.environ.update(setup)
    assert N.get() == {} and N.ready() is False and N.refresh()["set_up"] is False and N.stamp()
    s = N.status(["S001"])
    assert s == dict(set_up=False, read_at=None, names=0, missing=0, twice=0, no_id=0, error=None), s
assert calls == [], "fetch was called with the settings incomplete"

# ---- a good read ----
N._reset(); os.environ.update(STUDENT_NAMES_SHEET=SHEET, STUDENT_NAMES_KEY=KEY)
assert N.get() == {"S001": "Ada Test", "S002": "Ben Test"} and N.ready() is True and len(calls) == 1
assert N.name("S001") == "Ada Test" and N.name("S777") == "S777"
assert [s["name"] for s in N.join(model)["students"]] == ["Ada Test", "Ben Test"]
s = N.status(["S001", " S002 ", "S777"])
assert s["set_up"] and s["names"] == 2 and s["missing"] == 1 and s["twice"] == 0 and s["no_id"] == 0 and s["error"] is None and s["read_at"]
st1 = N.stamp()
assert len(calls) == 1, "served from memory"

# ---- time past REFRESH: exactly one new read, the old copy served meanwhile ----
def wait_for(cond, secs=3.0):
    end = time.time() + secs
    while time.time() < end:
        if cond(): return True
        time.sleep(0.01)
    return False
slow = threading.Event(); n_slow = []
def slow_fetch():
    n_slow.append(1); slow.wait(5)
    return [["Student ID", "Name"], ["S001", "Ada Changed"]]
N.fetch = slow_fetch
clock[0] += N.REFRESH - 1
assert N.get()["S001"] == "Ada Test" and not n_slow
clock[0] += 2
ts = [threading.Thread(target=N.get) for _ in range(8)]
[t.start() for t in ts]; [t.join(2) for t in ts]
assert wait_for(lambda: len(n_slow) == 1) and N.get()["S001"] == "Ada Test"   # old copy while the read runs
time.sleep(0.1); assert len(n_slow) == 1, "more than one read at a time"
slow.set()
assert wait_for(lambda: N.get().get("S001") == "Ada Changed") and len(n_slow) == 1
assert N.stamp() != st1

# ---- a failing read keeps the last good copy; tried again after RETRY, not before ----
boom = []
def bad_fetch(): boom.append(1); raise RuntimeError("secret " + KEY + SHEET + "Ada Changed")
N.fetch = bad_fetch
import io, contextlib
err = io.StringIO()
with contextlib.redirect_stderr(err):
    clock[0] += N.REFRESH + 1
    N.get(); assert wait_for(lambda: len(boom) == 1 and N.status()["error"])
    assert N.get() == {"S001": "Ada Changed"} and N.ready() is True
    s = N.status(); assert s["error"] == "Google could not be reached." and s["names"] == 1
    clock[0] += N.RETRY - 1; N.get(); time.sleep(0.1); assert len(boom) == 1
    clock[0] += 2; N.get(); assert wait_for(lambda: len(boom) == 2)
    assert wait_for(lambda: N._run is None)
assert err.getvalue().count("student names:") == 1, err.getvalue()      # one line per failure streak
for secret in (KEY, SHEET, "Key-Qq9Wv3", "Ada", "Ben"): assert secret not in err.getvalue() + json.dumps(N.status())
assert "RuntimeError" in err.getvalue()
N.fetch = fake_fetch; clock[0] += N.RETRY + 1; N.get()
assert wait_for(lambda: N.status()["error"] is None and N.get().get("S002") == "Ben Test")

# ---- a sheet that turns bad later keeps the old names and says why ----
N.fetch = lambda: [["Class", "Surname"], ["1A", "x"]]
assert N.refresh()["error"] == N.NO_HEADER and N.get()["S002"] == "Ben Test"
N.fetch = lambda: (_ for _ in ()).throw(N.Problem(N.NOT_SHARED))
assert N.refresh()["error"] == "The sheet is not shared with the robot account."
N.fetch = fake_fetch
assert N.refresh()["error"] is None and N.status()["names"] == 2

# ---- cold start: a read that sleeps 30 s does not hold get() beyond TIMEOUT ----
N._reset(); hold = threading.Event()
def sleepy(): hold.wait(30); return [["ID", "Name"], ["S001", "Ada Test"]]
N.fetch = sleepy; N.TIMEOUT = 0.5
t0 = time.time(); r = N.get(); took = time.time() - t0
assert r == {} and 0.4 < took < 6 and N.ready() is False, took
t0 = time.time(); assert N.name("S001") == "S001"; assert time.time() - t0 < 6
hold.set()                                     # the read carries on in the background and lands
assert wait_for(lambda: N.ready()) and N.get() == {"S001": "Ada Test"}
N.TIMEOUT = 5

# ---- cold start, first read fails: {} at once, ready False, not retried before RETRY ----
N._reset(); boom.clear(); N.fetch = bad_fetch
with contextlib.redirect_stderr(io.StringIO()):
    assert N.get() == {} and N.ready() is False and wait_for(lambda: N._run is None) and len(boom) == 1
    assert N.status()["error"] == N.UNREACHABLE and N.status()["names"] == 0
    N.get(); N.get(); time.sleep(0.1); assert len(boom) == 1
    clock[0] += N.RETRY + 1; N.get(); assert wait_for(lambda: len(boom) == 2)

# ---- fetch's own mapping, with fake credentials and a fake session: no socket may open ----
def no_socket(*a, **k): raise AssertionError("a socket was opened")
real_socket = socket.socket; socket.socket = no_socket
try:
    seen = []
    class Resp:
        def __init__(s, code, body=None): s.status_code = code; s._b = body
        def json(s):
            if s._b is None: raise ValueError("no json")
            return s._b
    def call(result, **env):
        os.environ.update(STUDENT_NAMES_SHEET=SHEET, STUDENT_NAMES_KEY=KEY); os.environ.pop("STUDENT_NAMES_TAB", None); os.environ.update(env)
        class Sess:
            def get(s, url, params=None, timeout=None):
                seen.append((url, params, timeout))
                if isinstance(result, BaseException): raise result
                return result(url) if callable(result) else result
        N._credentials = lambda info: ("creds", info); N._session = lambda creds: Sess()
        try: return REAL_FETCH(), None
        except N.Problem as p: return None, str(p)
        except Exception as e: return None, "RAW " + type(e).__name__
    META = "https://sheets.googleapis.com/v4/spreadsheets/%s?fields=sheets.properties(title,hidden)"
    def book(*props): return Resp(200, {"sheets": [{"properties": p} for p in props]})
    def two(url, titles=(dict(title="Hidden One", hidden=True), dict(title="Class list/2027 it's"), dict(title="Other")), vals=None):
        return book(*titles) if "fields=" in url else Resp(200, vals if vals is not None else {"values": [["Student ID", "Name"], ["007", "Ada Test", 5]]})
    del seen[:]
    rows_ok, e = call(two)
    assert e is None and rows_ok == [["Student ID", "Name"], ["007", "Ada Test", "5"]], (e, rows_ok)
    assert len(seen) == 2 and seen[0][0] == META % SHEET and seen[0][2], seen
    assert seen[1][0] == f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET}/values/%27Class%20list%2F2027%20it%27%27s%27", seen[1][0]
    assert seen[1][1] == {"valueRenderOption": "FORMATTED_VALUE"} and seen[1][2]
    del seen[:]
    call(two, STUDENT_NAMES_SHEET="https://docs.google.com/spreadsheets/d/AbC_123-x/edit#gid=0", STUDENT_NAMES_TAB="Class list's")
    assert len(seen) == 1 and seen[0][0] == "https://sheets.googleapis.com/v4/spreadsheets/AbC_123-x/values/%27Class%20list%27%27s%27", seen
    assert call(lambda u: book(dict(title="A", hidden=True)))[1] == "The sheet or its tab was not found."
    assert call(lambda u: Resp(200, {}))[1] == "The sheet or its tab was not found."
    for code, text in ((401, "Google refused the key."), (403, "The sheet is not shared with the robot account."), (404, "The sheet or its tab was not found."), (500, "Google could not be reached.")):
        assert call(lambda u, c=code: Resp(c) if "fields=" in u else two(u)) == (None, text), ("meta", code)
    assert call(lambda u: Resp(200, None) if "fields=" in u else two(u))[1] == "Google could not be reached."
    assert call(two, STUDENT_NAMES_TAB="T")[0] is not None and call(lambda u: Resp(400), STUDENT_NAMES_TAB="T")[1] == "The sheet or its tab was not found."
    assert call(lambda u: two(u, vals={"values": []}))[0] == []
    N_API = "The Google Sheets API is not switched on for the robot account's project."
    for body in ({"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "SERVICE_DISABLED"}]}},
                 {"error": {"errors": [{"reason": "accessNotConfigured", "message": "Ada Test " + KEY}]}}):
        assert call(Resp(403, body), STUDENT_NAMES_TAB="T") == (None, N_API), body
    for body in ({"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "OTHER"}]}}, {"error": "x"}, [], None):
        assert call(Resp(403, body), STUDENT_NAMES_TAB="T") == (None, "The sheet is not shared with the robot account."), body
    for code, text in ((401, "Google refused the key."), (403, "The sheet is not shared with the robot account."),
                       (404, "The sheet or its tab was not found."), (400, "The sheet or its tab was not found."),
                       (429, "Google could not be reached."), (500, "Google could not be reached.")):
        assert call(Resp(code), STUDENT_NAMES_TAB="T") == (None, text), (code, call(Resp(code)))
    assert call(Resp(200), STUDENT_NAMES_TAB="T")[1] == "Google could not be reached."                       # an answer that is not JSON
    assert call(gx.RefreshError("bad grant " + KEY), STUDENT_NAMES_TAB="T")[1] == "Google refused the key."
    assert call(gx.RefreshError("later", retryable=True), STUDENT_NAMES_TAB="T")[1] == "Google could not be reached."
    assert call(gx.TransportError("down"), STUDENT_NAMES_TAB="T")[1] == "Google could not be reached."
    assert call(requests.exceptions.ConnectionError("down"), STUDENT_NAMES_TAB="T")[1] == "Google could not be reached."
    assert call(RuntimeError("anything"), STUDENT_NAMES_TAB="T")[1] == "Google could not be reached."
    # a key that is not a key: the real credentials builder, still no network
    N._credentials = REAL_CREDENTIALS
    for bad in ("not json", "[]", json.dumps({"type": "service_account"}), json.dumps({"made_up": 1})):
        os.environ["STUDENT_NAMES_KEY"] = bad
        try: REAL_FETCH(); raise AssertionError("no Problem")
        except N.Problem as p: assert str(p) == "Google refused the key.", (bad, str(p))
finally:
    socket.socket = real_socket

# ---- a read cannot be left stuck: a raising log line, a thread that will not start ----
N._reset(); os.environ.update(STUDENT_NAMES_SHEET=SHEET, STUDENT_NAMES_KEY=KEY); N.TIMEOUT = 0.5
orig_log = N._log_once
def log_boom(what): raise OSError("stderr closed")
N._log_once = log_boom; N.fetch = bad_fetch; boom.clear()
with contextlib.redirect_stderr(io.StringIO()):
    assert N.get() == {}
    assert wait_for(lambda: N._run is None), "_run left set after the log line raised"
N._log_once = orig_log
N.fetch = fake_fetch; clock[0] += N.RETRY + 1
assert N.get() == {"S001": "Ada Test", "S002": "Ben Test"}, "the next due read did not happen"
N._reset(); real_start = threading.Thread.start; fails = [1]
def start_once(self):
    if fails and self.name == "student-names-read": fails.pop(); raise RuntimeError("can't start new thread")
    return real_start(self)
threading.Thread.start = start_once
try:
    try: N.get()
    except RuntimeError: pass
    assert N._run is None, "_run left set after Thread.start raised"
    t0 = time.time(); assert N.get() == {"S001": "Ada Test", "S002": "Ben Test"} and time.time() - t0 < 6
finally: threading.Thread.start = real_start
N.TIMEOUT = 5

# ---- the shared copy cannot be changed through get() ----
N._reset(); N.fetch = fake_fetch
g = N.get()
try: g["S001"] = "x"; raise AssertionError("get() gave a changeable copy")
except TypeError: pass
d = N.as_dict(); assert d == dict(g) and isinstance(d, dict) and json.dumps(d)
assert N.as_dict(["S001", "S777"]) == {"S001": "Ada Test"}

# ---- nothing in the module writes a file ----
src = open(os.path.join(ROOT, "student_names.py")).read()
for word in ("open(", "tempfile", "from_service_account_file", "write_text", "makedirs", "mkdir", "pickle", "sqlite"):
    assert word not in src, word

# ---- status text never carries the key or the sheet ID ----
N._reset(); N.fetch = lambda: (_ for _ in ()).throw(N.Problem(N.KEY_REFUSED)); os.environ.update(STUDENT_NAMES_SHEET=SHEET, STUDENT_NAMES_KEY=KEY)
blob = json.dumps(N.refresh())
assert "Key-Qq9Wv3" not in blob and SHEET not in blob and "Google refused the key." in blob
print("student_names tests passed (ok)")
