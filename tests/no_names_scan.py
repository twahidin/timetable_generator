"""Shared by the no-names tests: scan(folder) says which files, folders and archives hold the sentinel word anywhere (see
tests/test_no_names_scan.py, which proves each kind is seen), and watch_models() records what the PDF and export functions are
handed (page text of a PDF is a TrueType subset, so it cannot be searched in the bytes)."""
import contextlib, io, json, os, pickle, re, sqlite3, sys, tempfile, zipfile, zlib

SENT = "Zyxwvqponm"
_FORMS = [SENT.encode("utf-8"), SENT.encode("utf-16-le"), SENT.encode("utf-16-be")]


def _raw(data):
    return any(f in data for f in _FORMS)


def _walk(x, seen=None):
    """True when the sentinel is in any string, key or value of x"""
    seen = set() if seen is None else seen
    if isinstance(x, (str, bytes)): return SENT in x if isinstance(x, str) else _raw(x)
    if id(x) in seen: return False
    if isinstance(x, dict):
        seen.add(id(x)); return any(_walk(k, seen) or _walk(v, seen) for k, v in x.items())
    if isinstance(x, (list, tuple, set, frozenset)):
        seen.add(id(x)); return any(_walk(v, seen) for v in x)
    return False


def _sqlite(data):
    fd, p = tempfile.mkstemp(suffix=".sqlite"); os.close(fd)
    try:
        with open(p, "wb") as f: f.write(data)
        con = sqlite3.connect(p)
        try:
            for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
                for row in con.execute(f'SELECT * FROM "{t}"'):
                    if any(isinstance(v, str) and SENT in v or isinstance(v, bytes) and _raw(v) for v in row): return True
                if SENT in t: return True
        finally: con.close()
    except sqlite3.DatabaseError: return False
    finally: os.remove(p)
    return False


def _pdf(data):
    """the PDF's inflated (zlib) streams, and its hex strings <...> decoded. A literal string (...) is not parsed: it is caught by the raw-bytes check of _bytes_hold.
    Content filtered through gzip, bz2, base64 or ASCII85 is not decoded: the scan does not see it"""
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        body = m.group(1)
        for blob in (body, _inflate(body)):
            if blob and _raw(blob): return True
    for m in re.finditer(rb"<([0-9A-Fa-f\s]{4,})>", data):
        try: b = bytes.fromhex(re.sub(rb"\s", b"", m.group(1)).decode())
        except ValueError: continue
        if _raw(b): return True
    return False


def _inflate(body):
    try: return zlib.decompress(body)
    except zlib.error:
        try: return zlib.decompressobj().decompress(body)
        except zlib.error: return b""


def _bytes_hold(data):
    """True when this blob holds the sentinel, looking inside what it is: a zip (members' names and content, recursively),
    a sqlite file, a pickle, a PDF"""
    if _raw(data): return True
    if data[:4] == b"PK\x03\x04" or data[:4] == b"PK\x05\x06":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    if SENT in info.filename or _bytes_hold(z.read(info)): return True
        except zipfile.BadZipFile: pass
    if data[:15] == b"SQLite format 3" and _sqlite(data): return True
    if data[:1] == b"\x80":
        try:
            if _walk(json.loads(json.dumps(pickle.loads(data), default=str))) or SENT in json.dumps(pickle.loads(data), default=str): return True
        except Exception: pass
    if data[:5] == b"%PDF-" and _pdf(data): return True
    return False


def scan(folder):
    """the paths, relative to folder, of every file or folder that holds the sentinel: in its own name or anywhere in what it holds"""
    hits = []
    for dp, dns, fns in os.walk(folder):
        for n in dns:
            if SENT in n: hits.append(os.path.relpath(os.path.join(dp, n), folder))
        for n in fns:
            p = os.path.join(dp, n)
            with open(p, "rb") as f: data = f.read()
            if SENT in n or _bytes_hold(data): hits.append(os.path.relpath(p, folder))
    return sorted(hits)


class _Watch:
    def __init__(self): self.calls, self.held = [], []
    def dirty(self):
        """the names of the calls whose arguments held the sentinel"""
        return list(self.held)


NAMES = ("export_all", "write_pdfs", "student_view", "code_slips_pdf")


@contextlib.contextmanager
def watch_models():
    """wrap export_all, write_pdfs, student_view and code_slips_pdf (in ttgen.export and where store, students and app have
    imported them) so each call's arguments are looked at for the sentinel; yields the record"""
    from ttgen import export as E
    w, undo = _Watch(), []
    for name in NAMES:
        orig = getattr(E, name)
        def make(orig=orig, name=name):
            def wrapper(*a, **k):
                w.calls.append(name)
                if _walk(list(a)) or _walk(k): w.held.append(name)
                return orig(*a, **k)
            wrapper.__wrapped__ = orig
            return wrapper
        wrapped = make()
        for modname in ("ttgen.export", "store", "students", "app"):
            mod = sys.modules.get(modname)    # only a module the test has already imported
            if mod is not None and getattr(mod, name, None) is orig:
                setattr(mod, name, wrapped); undo.append((mod, name, orig))
    try: yield w
    finally:
        for mod, name, orig in undo: setattr(mod, name, orig)
