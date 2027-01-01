"""A rough exam document (PDF, Word, Excel) into lines and tables. A PDF is read by a child process (plan/docchild.py) with
caps on its memory, its time and what it may say, so a PDF made to hurt ends in a sentence. Nothing of a file reaches the
disk or a log, and nothing here calls an AI. Nothing but Refused leaves."""
import json
import os
import selectors
import subprocess
import sys
import threading
import time

from plan import listread as _list
from plan.listread import BAD_FILE
from plan.steps import Refused

LIMITS = dict(bytes=5 * 1024 * 1024, pages=20, chars=60000, seconds=20.0, memory_mb=256)
SCAN = "This PDF is a scan, so the app cannot read it. Save it as a PDF from Word or Excel, or paste the text."
CODES = "This PDF does not say which letters it shows, so the app cannot read it. Give the Word or Excel file it was made from."
LOCKED = "This PDF has a password. Save a copy without one, or paste the text."
BIG = "Give a PDF of at most 20 pages and 5 MB."
LONG = _list.LONG_FILE
SLOW = "This PDF could not be read. Save it again from Word or Excel, or paste the text."
BUSY = "Another document is being read. Try again in a moment."
STOPPED = "Stopped."
ERRORS = dict(bad=BAD_FILE, password=LOCKED, pages=BIG, chars=LONG, scan=SCAN, codes=CODES)
CHILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docchild.py")
# the caps are set before the child's own code, whatever it is: memory (where the system can), processor time, no file written
CAPS = """import resource, runpy, sys
for what, most in ((resource.RLIMIT_AS, int(sys.argv[2]) << 20), (resource.RLIMIT_CPU, int(sys.argv[3])), (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_CORE, 0)):
    try: resource.setrlimit(what, (most, most))
    except (ValueError, OSError): pass
path, sys.argv = sys.argv[1], sys.argv[:1] + sys.argv[4:]
runpy.run_path(path, run_name="__main__")
"""
MOST_SAID = 4 * 1024 * 1024
_turn = threading.Lock()                                       # one PDF at a time on the server


def _say(stdin, data):
    try:
        stdin.write(data)
        stdin.close()
    except (OSError, ValueError):                              # the child ended, or was ended, before it read all of it
        pass


def _child(data, seconds, stop):
    """what the child says, as bytes; None when it ran too long, said too much, failed or was stopped"""
    args = [sys.executable, "-I", "-B", "-c", CAPS, CHILD, LIMITS["memory_mb"], int(seconds) + 1, LIMITS["pages"], LIMITS["chars"]]
    p = subprocess.Popen([str(a) for a in args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={"PATH": os.environ.get("PATH", "")})
    feed = threading.Thread(target=_say, args=(p.stdin, data), daemon=True)
    feed.start()
    end, out, size = time.monotonic() + seconds, [], 0
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout, selectors.EVENT_READ)
            while True:
                left = end - time.monotonic()
                if left <= 0 or size > MOST_SAID or (stop is not None and stop.is_set()):
                    return None
                if sel.select(min(left, .1)):
                    some = os.read(p.stdout.fileno(), 1 << 16)
                    if not some:
                        break
                    out.append(some)
                    size += len(some)
        return b"".join(out) if p.wait(max(.1, end - time.monotonic())) == 0 else None
    except subprocess.TimeoutExpired:
        return None
    finally:
        p.kill()
        p.wait()
        feed.join(5)
        p.stdout.close()


def _cell(c):
    """a cell as the rest of the app takes it: the child read somebody's file, so its words are not trusted either"""
    if c is None:
        return None
    text, across, down = c["text"], c["across"], c["down"]
    if not isinstance(text, str) or type(across) is not int or type(down) is not int or across < 1 or down < 1:
        raise ValueError
    return dict(text=text, across=across, down=down)


def _said(raw):
    """(blocks, page numbers that are pictures) of what the child said; raises Refused with its sentence"""
    try:
        got = json.loads(raw)
        if "error" in got:
            raise Refused(ERRORS[got["error"]])
        blocks = []
        for b in got["blocks"]:
            if "text" in b:
                if not isinstance(b["text"], str): raise ValueError
                blocks.append(dict(text=b["text"]))
            else:
                blocks.append(dict(rows=[[_cell(c) for c in row] for row in b["rows"]]))
        pictures = [n for n in got["pictures"] if type(n) is int]
    except Refused:
        raise
    except Exception:
        raise Refused(SLOW) from None
    return blocks, pictures


def _pdf(data, seconds, stop):
    end = time.monotonic() + seconds
    while not _turn.acquire(timeout=.1):
        if stop is not None and stop.is_set():
            raise Refused(STOPPED)
        if time.monotonic() > end:
            raise Refused(BUSY)
    waited = seconds - (end - time.monotonic()) > .5
    try:
        raw = _child(bytes(data), end - time.monotonic(), stop)
    finally:
        _turn.release()
    if raw is None:
        raise Refused(STOPPED if stop is not None and stop.is_set() else BUSY if waited else SLOW)
    return _said(raw)


def _pictures(ns):
    if not ns:
        return []
    if len(ns) == 1:
        return ["Page %d is a picture, so the app did not read it." % ns[0]]
    return ["Pages %s and %d are pictures, so the app did not read them." % (", ".join(map(str, ns[:-1])), ns[-1])]


def check(filename, data) -> str:
    """"pdf", "docx" or "xlsx", when the file looks like one that can be read; else Refused. Quick: nothing is opened"""
    kind = str(filename or "").strip().lower().rpartition(".")[2]
    if kind not in ("pdf", "docx", "xlsx") or not isinstance(data, (bytes, bytearray)):
        raise Refused(BAD_FILE)
    if kind == "pdf" and len(data) > LIMITS["bytes"]:
        raise Refused(BIG)
    if kind == "pdf" and b"%PDF-" not in data[:1024]:
        raise Refused(BAD_FILE)
    return kind


def read(filename, data, seconds=LIMITS["seconds"], stop=None) -> dict:
    """a file's lines and tables in their order: dict(blocks, notes). A block is dict(text) or dict(rows=[[cell]]); a cell is
    dict(text, across, down), or None where a merged cell covers it. notes: sentences for the person. What cannot be read is
    Refused with its sentence; stop (an Event) ends it"""
    kind = check(filename, data)
    if kind != "pdf":
        blocks = _list.blocks_of("x." + kind, data)
        if sum(len(b["text"]) if "text" in b else sum(len(c["text"]) for row in b["rows"] for c in row if c) for b in blocks) > LIMITS["chars"]:
            raise Refused(LONG)
        return dict(blocks=blocks, notes=[])
    blocks, pictures = _pdf(data, seconds, stop)
    return dict(blocks=blocks, notes=_pictures(pictures))
