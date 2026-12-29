"""Plain-assert tests for the names source: .venv/bin/python tests/test_names_source.py
How a read is started, kept, retried and reported. No test talks to the hub or uses a real key: fetch() is replaced (what
fetch itself makes of the hub's answers is tests/test_names_hub.py's)."""
import copy, json, os, secrets, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
for v in ("HUB_API_URL", "HUB_API_KEY"): os.environ.pop(v, None)
sys.path.insert(0, ROOT)
import student_names as N  # noqa: E402
from exams import seating  # noqa: E402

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
assert seating.NO_NAMES == "Seat by name needs the student names from the hub. Pick another order."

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
    except ValueError as e: assert str(e) == N.NO_HEADER

# ---- white space and control characters inside a name or an ID become one space ----
n2, _ = N.parse([["Student ID", "Name"], ["S1", "Ann\nLee"], ["S\t2", "A\t\tB"], ["S3", "C\x00D\u2028E\x7fF "], ["S4", "\n\t"]])
assert n2 == {"S1": "Ann Lee", "S 2": "A B", "S3": "C D E F"}, n2

# ---- settings are read at call time; either missing means nothing is fetched ----
KEY = "Key-Qq9Wv3" * 3
HUB = "https://hub-zz81xk.invalid"
calls = []
gate = threading.Event()
def fake_fetch(): calls.append(1); return [["Student ID", "Name"], ["S001", "Ada Test"], ["S002", "Ben Test"]]
N.fetch = fake_fetch
clock = [1000.0]
N._now = lambda: clock[0]
for setup in ({}, {"HUB_API_URL": HUB}, {"HUB_API_KEY": KEY}):
    N._reset(); os.environ.pop("HUB_API_URL", None); os.environ.pop("HUB_API_KEY", None); os.environ.update(setup)
    assert N.get() == {} and N.ready() is False and N.refresh()["set_up"] is False and N.stamp()
    s = N.status(["S001"])
    assert s == dict(set_up=False, read_at=None, names=0, missing=0, twice=0, no_id=0, error=None), s
assert calls == [], "fetch was called with the settings incomplete"

# ---- a good read ----
N._reset(); os.environ.update(HUB_API_URL=HUB, HUB_API_KEY=KEY)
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
def bad_fetch(): boom.append(1); raise RuntimeError("secret " + KEY + HUB + "Ada Changed")
N.fetch = bad_fetch
import io, contextlib
err = io.StringIO()
with contextlib.redirect_stderr(err):
    clock[0] += N.REFRESH + 1
    N.get(); assert wait_for(lambda: len(boom) == 1 and N.status()["error"])
    assert N.get() == {"S001": "Ada Changed"} and N.ready() is True
    s = N.status(); assert s["error"] == N.UNREACHABLE and s["names"] == 1
    clock[0] += N.RETRY - 1; N.get(); time.sleep(0.1); assert len(boom) == 1
    clock[0] += 2; N.get(); assert wait_for(lambda: len(boom) == 2)
    assert wait_for(lambda: N._run is None)
assert err.getvalue().count("student names:") == 1, err.getvalue()      # one line per failure streak
for secret in (KEY, HUB, "Key-Qq9Wv3", "Ada", "Ben"): assert secret not in err.getvalue() + json.dumps(N.status())
assert "RuntimeError" in err.getvalue()
N.fetch = fake_fetch; clock[0] += N.RETRY + 1; N.get()
assert wait_for(lambda: N.status()["error"] is None and N.get().get("S002") == "Ben Test")

# ---- an answer that turns bad later keeps the old names and says why ----
N.fetch = lambda: [["Class", "Surname"], ["1A", "x"]]
assert N.refresh()["error"] == N.NO_HEADER and N.get()["S002"] == "Ben Test"
N.fetch = lambda: (_ for _ in ()).throw(N.Problem(N.KEY_REFUSED))
assert N.refresh()["error"] == N.KEY_REFUSED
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

# ---- a read cannot be left stuck: a raising log line, a thread that will not start ----
N._reset(); os.environ.update(HUB_API_URL=HUB, HUB_API_KEY=KEY); N.TIMEOUT = 0.5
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
for word in (" open(", "tempfile", "from_service_account_file", "write_text", "makedirs", "mkdir", "pickle", "sqlite"):
    assert word not in src, word

# ---- status text never carries the key or the hub's address ----
N._reset(); N.fetch = lambda: (_ for _ in ()).throw(N.Problem(N.KEY_REFUSED)); os.environ.update(HUB_API_URL=HUB, HUB_API_KEY=KEY)
blob = json.dumps(N.refresh())
assert "Key-Qq9Wv3" not in blob and HUB not in blob and N.KEY_REFUSED in blob
print("names_source tests passed (ok)")
