"""The second one-off clean. names_clean.py takes names off the student list; the school's setup also named one student in a
line of its "2027 notes" sheet (spec.extra_sheets), which every saved setup, version, run and restore point carries. On the
first start with this code that line says "One student" instead, in every file on the data volume that has it. The line is
found by the words around the name, so the name itself is not in this code, never logged and never written.

It runs once (MARK says so) and only after names_clean has ended. The rewrites run before the site answers, so nothing else is
writing; a start cut short does them again (each can be repeated). Then, in a background thread, the volume is searched again
with the names the hub gives and names_clean's report (the Admin page's Student names card) gets the new list of files to look
at. Until the hub's names are read the old list stays; the next start tries again."""
import contextlib, html, json, os, pickle, re, shutil, sqlite3, sys, threading, time, zipfile

import names_clean as N
import nonames, store, student_names

MARK = os.path.join(store.DATA, "notes_clean.json")
WHO = "One student"
AFTER = "(4I3) was in both 4EMC and 4EMK in 2026"
# in plain text (JSON and XML are decoded first): from a bullet, or the start of a line, the name, then AFTER. Any other shape is not guessed at: _told finds it
_LINE = re.compile(r"(•\s*|^\s*)([^\s•\"\\<>&:;|][^•\"\\<>&:;|\r\n]{1,79}?)(\s+" + re.escape(AFTER) + ")", re.M)
_CELL = re.compile(r">([^<>]*" + re.escape(AFTER) + r"[^<>]*)<")
TRIES, PAUSE = 10, 60      # how often, and how many seconds apart, the hub is asked for its names before the search is left to the next start
_bg = dict(thread=None)


def swap(text):
    """text with the name in that line put as WHO; text that is itself JSON (a database's saved setup) is changed inside"""
    if AFTER not in text: return text
    if text.lstrip()[:1] in ("{", "["):
        try: x = json.loads(text)
        except ValueError: pass
        else:
            new = _walk(x)
            return text if new == x else json.dumps(new, ensure_ascii=text.isascii())
    return _LINE.sub(lambda m: m.group(1) + WHO + m.group(3), text)


def _xml(text):
    """a workbook part with swap() on the text between its tags"""
    def one(m):
        old = html.unescape(m.group(1)); new = swap(old)
        return m.group(0) if new == old else ">" + html.escape(new, quote=False) + "<"
    return _CELL.sub(one, text)


def _walk(x):
    """plain data with swap() on every text in it"""
    if isinstance(x, str): return swap(x)
    if isinstance(x, dict): return {k: _walk(v) for k, v in x.items()}
    if isinstance(x, list): return [_walk(v) for v in x]
    if isinstance(x, tuple): return tuple(_walk(v) for v in x)
    return x


def report(): return store.read_json(MARK, None)


def wait(timeout=600):
    if _bg["thread"] is not None: _bg["thread"].join(timeout)
    return report()


def _json(p):
    with open(p, "rb") as f: data = f.read()
    if AFTER.encode() not in data: return False
    text = data.decode("utf-8")
    if p.endswith(".jsonl"):
        new = "".join(swap(ln.rstrip("\r\n")) + ln[len(ln.rstrip("\r\n")):] for ln in text.splitlines(keepends=True))
        if new == text: return False
        N._put_bytes(p, new.encode("utf-8")); return True
    x = json.loads(text); new = _walk(x)
    if new == x: return False
    if os.path.abspath(p) == os.path.abspath(store.SETUP_FILE): new["v"] = (new.get("v") if isinstance(new.get("v"), int) else 0) + 1       # every browser fetches the setup again
    N._put_json(p, new); return True


def _through_copy(p, change):
    """change(copy) -> True when it changed the copy, which then takes p's place once it reads back"""
    tmp = N._tmp(p)
    try:
        shutil.copy2(p, tmp)
        if not change(tmp): return False
        N._replace(tmp, p, lambda t: N._check_file(t)); return True
    finally:
        if os.path.exists(tmp): os.remove(tmp)


def _xlsx(p):
    with zipfile.ZipFile(p) as z: parts = [(i, z.read(i)) for i in z.infolist()]
    new = [(i, _xml(d.decode("utf-8")).encode("utf-8") if i.filename.endswith(".xml") and AFTER.encode() in d else d) for i, d in parts]
    if all(a[1] == b[1] for a, b in zip(parts, new)): return False
    def change(tmp):
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for i, d in new: z.writestr(i, d)
        return True
    return _through_copy(p, change)


def _db(p):
    def change(tmp):
        con = sqlite3.connect(tmp); n = 0
        try:
            for (t,) in list(con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")):
                for c in [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]:
                    for rid, v in list(con.execute(f'SELECT rowid, "{c}" FROM "{t}" WHERE instr("{c}", ?) > 0', (AFTER,))):
                        if isinstance(v, str) and swap(v) != v: con.execute(f'UPDATE "{t}" SET "{c}" = ? WHERE rowid = ?', (swap(v), rid)); n += 1
            con.commit()
            if n: con.execute("VACUUM")      # so the old words do not stay in free pages
        finally: con.close()
        return n > 0
    return _through_copy(p, change)


def _pickle(p):
    with open(p, "rb") as f: x = pickle.load(f)
    new = _walk(x)
    if new == x: return False
    N._put_pickle(p, new); return True


_KINDS = {".json": _json, ".jsonl": _json, ".xlsx": _xlsx, ".sqlite": _db, ".pkl": _pickle}


def _texts(p):
    """the texts of a file that may carry the line, as they are saved"""
    ext = os.path.splitext(p)[1]
    if ext in (".json", ".jsonl"):
        with open(p, encoding="utf-8") as f: return [f.read()]
    if ext == ".xlsx":
        with zipfile.ZipFile(p) as z: return [z.read(i).decode("utf-8") for i in z.infolist() if i.filename.endswith(".xml")]
    if ext == ".sqlite":
        con = sqlite3.connect(p)
        try: return [str(v) for (t,) in list(con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")) for r in con.execute(f'SELECT * FROM "{t}"') for v in r if isinstance(v, str)]
        finally: con.close()
    if ext == ".pkl":
        out = []
        def go(x):
            if isinstance(x, str): out.append(x)
            elif isinstance(x, dict): [go(v) for v in x.values()]
            elif isinstance(x, (list, tuple, set)): [go(v) for v in x]
        with open(p, "rb") as f: go(pickle.load(f))
        return out
    raise ValueError("another kind of file")


def _told(p):
    """whether every such line in a file says WHO; False too when that cannot be seen"""
    try: return all(s.count(AFTER) == len(re.findall(re.escape(WHO) + r"\s+" + re.escape(AFTER), s)) for s in _texts(p))
    except Exception: return False


@contextlib.contextmanager
def _held(p):
    """the store's own lock while one of the files it keeps in memory is changed, and that memory emptied after: a thread that
    read the file before (the relief messages start first) must not leave the old words to be written back"""
    if os.path.abspath(p) == os.path.abspath(store.SETUP_FILE):
        with store._setup_lock:
            try: yield
            finally: store._setup.clear(); store._log.clear()
    elif os.path.abspath(p).startswith(os.path.abspath(store.PUB) + os.sep):
        with store._lock:
            try: yield
            finally: store._cache.update(stamp=None, value=None)
    else: yield


def run():
    """None when it has run (its search is then finished, if it was not) or names_clean has not ended; else the rewrites, MARK, and the search in a thread"""
    was = report()
    if isinstance(was, dict):
        if was.get("listed") is False: _search(was)
        return None
    first = N.report()
    if not (isinstance(first, dict) and first.get("state") == "done"):
        print("The clean of the notes sheet waits for the first clean to end: the next start does it.", file=sys.stderr, flush=True); return None
    t0, changed, failed = time.time(), 0, []
    for dp, _, fs in os.walk(store.DATA):
        for f in sorted(fs):
            p, do = os.path.join(dp, f), _KINDS.get(os.path.splitext(f)[1])
            if do is None or f.startswith(N.TMP): continue
            try:
                with _held(p): changed += bool(do(p))
            except Exception as e:           # left as it was: a file that cannot be read, or not be put back
                if _has(p): failed.append(os.path.relpath(p, store.DATA)); N._warn(e)
    import draft
    with draft._lock: draft._cache.clear()
    out = dict(at=store.now(), changed=changed, failed=sorted(failed), listed=False)
    first["changed"] = (first.get("changed") if isinstance(first.get("changed"), int) else 0) + changed
    first["left"] = sorted(set(first.get("left") or []) | set(failed))
    store.write_json(N.MARK, first); store.write_json(MARK, out)
    print(f"The clean of the notes sheet took {time.time() - t0:.0f} s and changed {changed} files.", file=sys.stderr, flush=True)
    _search(out)
    return out


def _has(p):
    try: return nonames.Words([AFTER]).holds_file(p)
    except Exception: return True


def _search(mark):
    def work():
        try:
            skip = [N.MARK, MARK]
            line = nonames.holds(store.DATA, nonames.Words([AFTER]), skip=skip)               # needs no hub: every file with the line, of any kind
            bad = {f for f in line if not _told(os.path.join(store.DATA, f))} | set(mark.get("failed") or [])
            first = N.report(); old = set(first.get("left") or [])
            if not bad <= old: store.write_json(N.MARK, dict(first, left=sorted(old | bad)))
            for i in range(TRIES):
                words = [n for n in student_names.get().values() if len(str(n).split()) > 1]     # one word alone may be an ordinary one
                if words: break
                if i + 1 < TRIES: time.sleep(PAUSE)
            else: return
            # the hub does not know a student who has left: a file on the old list stays on it, unless the line was why it was there
            stay = {f for f in old if f not in line and os.path.exists(os.path.join(store.DATA, f))}
            c = N._Clean({}); c.words = nonames.Words(words)
            c.left = sorted(set(nonames.holds(store.DATA, c.words, skip=skip)) | bad | stay)
            first = N.report()
            first.update(at=store.now(), left=c.left_list(), listed=True)       # a path is cut short before a part that holds a name
            store.write_json(N.MARK, first); store.write_json(MARK, dict(mark, listed=True))
            print(f"The search after the clean of the notes sheet found {len(first['left'])} files to look at.", file=sys.stderr, flush=True)
        except BaseException as e:
            print(f"warning: the search after the clean of the notes sheet stopped ({type(e).__name__})", file=sys.stderr, flush=True)
    _bg["thread"] = threading.Thread(target=work, name="notes-clean-search", daemon=True); _bg["thread"].start()
