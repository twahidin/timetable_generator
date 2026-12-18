"""The one-off clean: on the first start with the code that keeps no student's name, every file already on the data volume
that can hold one is rewritten without it. It runs once (MARK says so), may be started again after a crash (every step
can be repeated), and never stops the site from starting. The names it finds are held in memory only, never written or
logged: MARK and report() carry counts and relative paths. The rewrites run before the site answers; the last pass, which only looks
at every file on the volume for what is left (and changes nothing), runs in a background thread: MARK says state "listing" until it
ends, then "done". Two lines are printed: after the rewrites (seconds, files changed, students with no ID removed) and after the listing (how
many files are left to look at).

To time it on a real-size folder without touching the real one, run it on a copy (DATA_DIR is read when store is imported):
    cp -R <data folder> /tmp/copy && DATA_DIR=/tmp/copy .venv/bin/python -c "import names_clean; r = names_clean.run(); print('rewrites done'); r = names_clean.wait(); print(r['changed'], r['removed_students'], len(r['left']))"
(the copy then holds the cleaned files and the marker; delete it afterwards)."""
import copy, json, os, pickle, re, shutil, sqlite3, sys, threading, time

import nonames, store

MARK = os.path.join(store.DATA, "names_clean.json")
GONE = "A student change (name removed)"
TMP = ".names-clean-"          # the start of a temporary file's name, beside the file it replaces (never .json at the end, never timetable.*)
_run_lock = threading.Lock()
_bg = dict(thread=None)


def wait(timeout=600):
    """wait for the background listing (or a clean finished in the background) to end; MARK's content then. For tests and for timing"""
    t = _bg["thread"]
    if t is not None: t.join(timeout)
    return report()


def report():
    """MARK's content: dict(state, at, changed, removed_students, left[, listed]), or None when the clean has not run. state: "running", "listing" (the rewrites are
    done; the files left to look at are still being looked for) or "done"; listed is False when a restart found no name to look for"""
    return store.read_json(MARK, None)


def run():
    """None when MARK is there (a clean that was cut short, state "running", is finished in one background thread, so a
    slow clean cannot hold up the start again); else clean, write MARK and return it"""
    with _run_lock:
        if os.path.exists(MARK):
            m = report()
            if not (isinstance(m, dict) and m.get("state") == "done"): _background(m if isinstance(m, dict) else {})
            return None
        return _Clean({}).go()   # the rewrites, then the listing in a thread: this returns MARK as it stands then (state "listing")


def _background(prev):
    if _bg["thread"] is not None and _bg["thread"].is_alive(): return
    def work():
        try:
            _Clean(prev).go(background=True)
            import students
            students.resume_files()   # the files to download, which the clean marked behind
        except BaseException as e:
            print(f"warning: the clean of student names stopped ({type(e).__name__})", file=sys.stderr, flush=True)
    t = threading.Thread(target=work, name="names-clean", daemon=True)
    _bg["thread"] = t
    t.start()


def _warn(e):
    print(f"warning: the clean of student names left a file as it was ({type(e).__name__})", file=sys.stderr, flush=True)


def _rel(path): return os.path.relpath(path, store.DATA)


def _load_json(path):
    """a JSON file read strictly: an error goes out"""
    with open(path, encoding="utf-8") as f: return json.load(f)


def _tmp(path): return os.path.join(os.path.dirname(path), TMP + os.path.basename(path))


def _replace(tmp, path, check):
    """check(tmp) reads the new file back (an error goes out), then it is renamed over path; the temporary file never stays"""
    try:
        check(tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.remove(tmp)


def _put_json(path, obj):
    tmp = _tmp(path)
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False)
    want = json.loads(json.dumps(obj, ensure_ascii=False))
    def check(p):
        if _load_json(p) != want: raise ValueError("read back differs")
    _replace(tmp, path, check)


def _put_bytes(path, data):
    tmp = _tmp(path)
    with open(tmp, "wb") as f: f.write(data)
    def check(p):
        with open(p, "rb") as f:
            if f.read() != data: raise ValueError("read back differs")
    _replace(tmp, path, check)


def _put_pickle(path, obj):
    tmp = _tmp(path)
    with open(tmp, "wb") as f: pickle.dump(obj, f)
    def check(p):
        with open(p, "rb") as f: pickle.load(f)
    _replace(tmp, path, check)


def _check_file(p):
    from ttgen.database import is_db
    if is_db(p):
        con = sqlite3.connect(p)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok": raise ValueError("not ok")
        finally: con.close()
    elif p.endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True)
        try: names = wb.sheetnames
        finally: wb.close()
        need = "Settings" if p.endswith("setup.xlsx") else "Lessons" if p.endswith("timetable.xlsx") else None   # a kept file is never replaced by one the site cannot read
        if need and need not in names: raise ValueError(f"no {need} sheet")


def _same_bytes(a, b):
    with open(a, "rb") as f, open(b, "rb") as g: return f.read() == g.read()


def _spec_clean(spec):
    """a setup in place: its student rows with no Student ID removed (their name sits in the ID's place) and the rest without
    names; True when it changed"""
    if not isinstance(spec, dict) or not isinstance(spec.get("students"), list): return False
    before = copy.deepcopy(spec["students"])
    spec["students"] = [r for r in spec["students"] if isinstance(r, dict) and str(r.get("id") or "").strip()]
    nonames.strip_spec(spec)
    return spec["students"] != before


def _drop(x, gone, under=None):
    """an exam schedule (and its approved copy, at any depth) without the IDs in gone, only where an item is a student's ID (exams/schedules.py,
    exams/make.py): a paper's students [id], made seats {sitting: {room: [[id, seat]]}} (a seat pair), unseated {sitting: [id]} and access
    [{student: id}]. No key is ever dropped (sittings and rooms stay) and teachers (going, duties, invigilators) are never looked at"""
    if isinstance(x, dict):
        return {k: _drop(v, gone, k if k in ("students", "access", "seats", "unseated") else under) for k, v in x.items()}
    if isinstance(x, list):
        def out(v):
            if under in ("students", "unseated"): return isinstance(v, str) and v.strip() in gone
            if under == "seats": return isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0].strip() in gone
            if under == "access": return isinstance(v, dict) and isinstance(v.get("student"), str) and v["student"].strip() in gone
            return False
        return [_drop(v, gone, under) for v in x if not out(v)]
    return x


# main's words for a student who followed onto the published timetable named them "<name> (<id>)": the ID is kept
_PUBLISHED = [(re.compile(r"^Published timetable updated for (.+?) \(([^()]+)\)\."), r"Published timetable updated for \2."),
              (re.compile(r"(^|\. )((?:(?!\. )[^()])+?) \(([^()]+)\) removed from the published timetable\."), r"\1\3 removed from the published timetable."),
              (re.compile(r"Published timetable not changed for (.+?) \(([^()]+)\): "), r"Published timetable not changed for \2: ")]
_LOOK = re.compile(r"^Looked up the code of (.+) \(([^()]*)\)$")


def _a_student(text, gone):
    """text with each of the names in gone (as a whole word, as typed or as JSON writes it with \\u escapes) put as the words a student"""
    for n in sorted(gone, key=len, reverse=True):
        for f in dict.fromkeys((n, json.dumps(n)[1:-1])):
            text = re.sub(r"(?<![^\W_])" + re.escape(f) + r"(?![^\W_])", "a student", text)
    return text


def _section(e):
    """the list a history entry is about: its section, or a refused entry's operation's (it carries no section)"""
    op = e.get("op")
    return e.get("section") or (op[1] if isinstance(op, list) and len(op) > 1 and isinstance(op[1], str) else None)


def _row(e):
    """the _id of the setup row a history entry is about: its row, or a refused set, merge or delete's"""
    op = e.get("op")
    return e.get("row") or (op[2] if isinstance(op, list) and len(op) > 2 and isinstance(op[2], str) else None)


class _Clean:
    def __init__(self, prev):
        self.prev = prev
        self.left, self.bad = [], set()        # relative paths to look at; absolute paths that are not to be touched
        self.changed = 0
        self.names, self.ids, self.gone = set(), set(), set()   # every name seen; every Student ID; the names of students with no ID
        self.pairs = {}                        # Student ID -> names it was seen with
        self.rid = {}                          # a setup row's _id -> its Student ID
        self.words = nonames.Words(())
        st = prev.get("started")
        self.started = st if isinstance(st, (int, float)) and not isinstance(st, bool) else time.time()   # history written from here on is the new code's: it holds no name

    # ------------------------------------------------------------------------------------------------ the marker
    def mark(self, state):
        """MARK as it stands; a clean that was cut short lends its counts (the names it found are not kept: a run that finishes one
        knows only those still on the disk)"""
        def was(k): return self.prev.get(k) if isinstance(self.prev.get(k), int) and not isinstance(self.prev.get(k), bool) else 0
        out = dict(state=state, at=store.now(), started=self.started, changed=was("changed") + self.changed, removed_students=max(was("removed_students"), len(self.gone)),
                   left=self.left_list())
        store.write_json(MARK, out)
        return out

    def left_list(self):
        """the paths to look at, each cut short before any part of it that holds a name (a folder then ends with /)"""
        w = self.words
        out = []
        for rel in self.left:
            parts = rel.split(os.sep); kept = []
            for p in parts:
                if w.text(p): break
                kept.append(p)
            got = "/".join(kept) if len(kept) == len(parts) else ("/".join(kept) + "/" if kept else "./")
            if got not in out: out.append(got)
        return sorted(out)

    def fail(self, path, e):
        self.bad.add(os.path.abspath(path))
        if _rel(path) not in self.left: self.left.append(_rel(path))
        _warn(e)

    def go(self, background=False):
        """the rewrites, then the listing: in a thread of its own, unless this is itself the background thread. A restart that finds state "listing" does
        only the listing (the rewrites were done): the names come from what is still on the disk, and with none found it cannot look: done, listed False"""
        self.t0 = time.time()
        if self.prev.get("state") == "listing":
            self.left = [l.replace("/", os.sep) for l in self.prev.get("left") or [] if isinstance(l, str)]   # what the first part found to look at
            self.gather(); self.gone.clear()
            return self.list_left(background=True, restart=True)
        self.mark("running")              # before the first rewrite: a start that finds it so finishes in the background
        self.sweep()
        self.gather()
        self.mark("running")
        # the places that tell what the names are (restore points, the published timetable, the setup) come last, so a clean cut short still finds them
        for step in (self.exams, self.history, self.runs, self.drafts, self.options, self.points, self.published, self.setup):
            try: step()
            except Exception as e: _warn(e)
            self.mark("running")
        out = self.mark("listing")
        print(f"The clean of student names took {time.time() - self.t0:.0f} s and changed {out['changed']} files, removed {out['removed_students']} students with no ID.", file=sys.stderr, flush=True)
        if background: return self.list_left(background=True)
        t = threading.Thread(target=self.list_left, kwargs=dict(background=True), name="names-clean-listing", daemon=True)
        _bg["thread"] = t; t.start()
        return out

    def list_left(self, background=False, restart=False):
        """the files that still hold a name (nonames.holds over the whole volume: it reads every file, so it is slow on a big one); changes nothing"""
        try:
            for rel in nonames.holds(store.DATA, self.words, skip=[MARK]):
                if rel not in self.left: self.left.append(rel)
            out = self.mark("done")
            if restart and not self.words: out["listed"] = False; store.write_json(MARK, out)   # nothing left on the disk to look for: not looked
            n = len(out["left"])
            print("The clean of student names " + (f"found {n} files to look at." if out.get("listed", True) else f"could not look for what is left (its names are no longer on the disk); {n} files were listed before.") , file=sys.stderr, flush=True)
            return out
        except BaseException as e:
            print(f"warning: the listing of what the clean of student names left stopped ({type(e).__name__})", file=sys.stderr, flush=True)
            if not background: raise

    # ------------------------------------------------------------------------------------------------ what is there
    def row(self, r, from_spec=True):
        if not isinstance(r, dict): return
        i, n = str(r.get("id") or "").strip(), str(r.get("name") or "").strip()
        if i:
            self.ids.add(i)
            if isinstance(r.get("_id"), str) and r["_id"]: self.rid.setdefault(r["_id"], i)
            if n and n != i: self.names.add(n); self.pairs.setdefault(i, set()).add(n)
        elif n:
            self.names.add(n)
            if from_spec: self.gone.add(n)   # main kept a student with no ID by the name

    def spec(self, spec):
        if isinstance(spec, dict):
            for r in spec.get("students") or []: self.row(r)

    def uploads(self, folder):
        """the setup workbook and the timetable file kept in a folder"""
        from ttgen.database import is_db
        if not os.path.isdir(folder): return []
        out = []
        for f in sorted(os.listdir(folder)):
            p = os.path.join(folder, f)
            if (f == "setup.xlsx" or f.startswith("timetable.")) and os.path.isfile(p): out.append(p)
        for p in out:
            try:
                if is_db(p):
                    con = sqlite3.connect(p)
                    try:
                        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                        if "students" in tables:
                            for i, n in con.execute("SELECT id, name FROM students"):   # a student with no ID: main kept the name as the id
                                if str(i or "").strip() and str(n or "").strip() and str(n).strip() != str(i).strip(): self.row(dict(id=i, name=n))
                        if "meta" in tables:
                            for (v,) in con.execute("SELECT value FROM meta WHERE key = 'setup'"):
                                try: self.spec(json.loads(v))
                                except (TypeError, ValueError): pass
                    finally: con.close()
                else:
                    for r in nonames.workbook_students(p): self.row(r)
            except Exception as e: self.fail(p, e)
        return out

    def folders(self):
        """the draft, each saved version, each option and the published timetable: the folders that keep uploads"""
        out = [os.path.join(store.DATA, "draft")]
        for top in ("draft_versions", "options"):
            d = os.path.join(store.DATA, top)
            if os.path.isdir(d): out += [os.path.join(d, x) for x in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, x)) and not x.endswith(".new")]
        return out + [store.PUB]

    def gather(self):
        if os.path.exists(store.SETUP_FILE):
            try: self.spec(_load_json(store.SETUP_FILE).get("spec"))
            except Exception as e: self.fail(store.SETUP_FILE, e)
        for p in self.points_files():
            try: self.spec(_load_json(p).get("spec"))
            except Exception as e: self.fail(p, e)
        for p in self.runs_files():
            try: self.spec(_load_json(p))
            except Exception as e: self.fail(p, e)
        for d in self.folders(): self.uploads(d)
        mp = os.path.join(store.PUB, "model.pkl")
        if os.path.exists(mp):
            try:
                with open(mp, "rb") as f: m = pickle.load(f)
                for k in ("setup", "checked_setup"): self.spec(m.get(k))
                for s in m.get("students") or []:   # a record whose ID equals its name is a student with no ID (main) or with no name: not told apart here
                    if str(s.get("id") or "").strip() != str(s.get("name") or "").strip(): self.row(s, from_spec=False)
            except Exception as e: self.fail(mp, e)
        # Words taken from history: only from lines main wrote (before this clean first started), and only where main's words put a NAME
        # (a look-up's "<name> (<class>)", a follow line's "<name> (<id>)", a student entry's label); never a word that is the ID of any student
        # row seen anywhere (setup, restore points, published, uploads, history rows), so an ID is never searched for as a name
        said = set()
        for e in self.history_entries():
            if not self.old(e): continue
            t = e.get("text") if isinstance(e.get("text"), str) else ""
            if e.get("kind") == "look" and _LOOK.match(t): said.add(_LOOK.match(t).group(1).strip())
            if e.get("kind") == "students-published":
                for rx, _ in _PUBLISHED:
                    for g in rx.finditer(t): said.add(g.groups()[-2].strip())
            if _section(e) != "students": continue
            if isinstance(e.get("label"), str) and e["label"].strip(): said.add(e["label"].strip())
            for k in ("was", "now"):
                v = e.get(k)
                if isinstance(v, dict): self.row(v, from_spec=False)
                elif e.get("field") == "name" and isinstance(v, str) and v.strip(): self.names.add(v.strip())
            op = e.get("op")
            if isinstance(op, list) and len(op) > 2 and isinstance(op[2], dict): self.row(op[2], from_spec=False)
            elif isinstance(op, list) and len(op) > 4 and op[3] == "name" and isinstance(op[4], str) and op[4].strip(): self.names.add(op[4].strip())
        self.names |= {n for n in said - self.ids if n not in ("(unnamed)", "(gone)")}
        self.names -= self.ids
        self.gone -= self.ids
        self.words = nonames.Words(self.names)

    # ------------------------------------------------------------------------------------------------ leftovers of a cut-short write
    def sweep(self):
        import draft, options
        def rm(p):
            if os.path.isdir(p): shutil.rmtree(p, ignore_errors=True)
        # store.publish, store.remake_files and draft.swap_in each swap folders with two renames (the folder -> .old, the new one -> the folder):
        # a start cut between them finds no folder, only .old and .new (or .files). Then the most complete leftover is put back first, and only
        # once the folder is there are the others removed
        def back(folder, news, complete):
            if os.path.exists(folder): return
            for c in news + [folder + ".old"]:
                if os.path.isdir(c) and complete(c):
                    os.replace(c, folder); return
        def pub_ok(d):
            try:
                with open(os.path.join(d, "model.pkl"), "rb") as f: pickle.load(f)
                return isinstance(_load_json(os.path.join(d, "meta.json")), dict)
            except Exception: return False
        def draft_ok(d):
            try: return isinstance(_load_json(os.path.join(d, "meta.json")), dict) and any(f.startswith("timetable.") for f in os.listdir(d))
            except Exception: return False
        with store._remaking, store._publishing, store._lock:
            back(store.PUB, [store.PUB + ".new"] + sorted(os.path.join(store.DATA, f) for f in os.listdir(store.DATA) if f.startswith("published.files")), pub_ok)
            if os.path.exists(store.PUB):
                for f in os.listdir(store.DATA):
                    if f in ("published.new", "published.old") or f.startswith("published.files"): rm(os.path.join(store.DATA, f))
            store._cache.update(stamp=None, value=None)
        with draft._lock:
            back(draft.DIR, [draft.DIR + ".new"], draft_ok)
            if os.path.exists(draft.DIR):
                for f in ("draft.new", "draft.old"): rm(os.path.join(store.DATA, f))
            draft._cache.clear()
            d = os.path.join(store.DATA, "draft_versions")
            for f in os.listdir(d) if os.path.isdir(d) else []:
                if f.endswith(".new"): rm(os.path.join(d, f))
        with options._lock:
            d = os.path.join(store.DATA, "options")
            for f in os.listdir(d) if os.path.isdir(d) else []:
                if f.endswith(".new"): rm(os.path.join(d, f))
        for dp, dns, fns in os.walk(store.DATA):     # this clean's own temporary files
            for f in fns:
                if f.startswith(TMP):
                    try: os.remove(os.path.join(dp, f))
                    except OSError: pass

    # ------------------------------------------------------------------------------------------------ each place
    def exams(self):
        if not self.gone: return
        from exams import schedules
        with schedules.editing():
            d = schedules.DIR
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                p = os.path.join(d, f)
                if not f.endswith(".json") or f.startswith(TMP): continue
                try:
                    s = _load_json(p); new = _drop(s, self.gone)
                    if new != s: _put_json(p, new); self.changed += 1
                except Exception as e: self.fail(p, e)

    def history_files(self):
        import history
        return [os.path.join(history.DIR, n) for n in history._files()]

    def history_entries(self):
        for p in self.history_files():
            try:
                with open(p, "rb") as f: lines = f.read().split(b"\n")
            except OSError: continue
            for line in lines:
                try: e = json.loads(line)
                except ValueError: continue
                if isinstance(e, dict): yield e

    def history(self):
        import history
        with history._lock:
            for p in self.history_files():
                try:
                    with open(p, "rb") as f: lines = f.read().split(b"\n")
                    out, n = [], 0
                    for line in lines:
                        try: e = json.loads(line)
                        except ValueError: out.append(line); continue
                        if isinstance(e, dict) and self.entry(e):
                            out.append(json.dumps(e, ensure_ascii=False).encode("utf-8")); n += 1
                        else: out.append(line)
                    if n: _put_bytes(p, b"\n".join(out)); self.changed += 1
                except Exception as e: self.fail(p, e)

    def old(self, e):
        """a history entry main wrote: before this clean first started (an entry with no time that can be read counts as old)"""
        import history
        ts = history.ts_of(e)
        return ts is None or ts < self.started

    def entry(self, e):
        """a history entry about a student without a name, in place; True when it changed. An entry written since the clean first started is left
        as it is unless it holds a known word (the old version may have run again in between, after a roll-back): then it is cleaned the same way"""
        if not self.old(e) and not self.words.walk(e): return False
        before = copy.deepcopy(e)
        w = self.words
        kind, text = e.get("kind"), e.get("text")
        if kind in ("setup", "setup-refused", "app") and _section(e) == "students":
            self.setup_entry(e, w)
        elif kind == "students-published" and isinstance(text, str):
            for rx, to in _PUBLISHED: text = rx.sub(to, text)
            e["text"] = GONE if w.text(text) else text
        elif kind == "look" and isinstance(text, str) and _LOOK.match(text):
            who, cls = _LOOK.match(text).groups()
            if who not in self.ids:
                got = sorted(i for i, ns in self.pairs.items() if who in ns)
                e["text"] = f"Looked up the code of {got[0]} ({cls})" if len(got) == 1 else GONE
            if w.text(e["text"]): e["text"] = GONE
        return e != before

    def setup_entry(self, e, w):
        for k in ("was", "now"):
            if isinstance(e.get(k), dict): e[k].pop("name", None)
        if e.get("field") == "name": e["was"] = e["now"] = None
        op = e.get("op")
        if isinstance(op, list):
            if len(op) > 2 and isinstance(op[2], dict): op[2].pop("name", None)
            if len(op) > 4 and op[3] == "name": op[4:] = [None] * (len(op) - 4)
        sid = next((str(v.get("id")).strip() for v in (e.get("now"), e.get("was"), op[2] if isinstance(op, list) and len(op) > 2 else None)
                    if isinstance(v, dict) and str(v.get("id") or "").strip()), None) or self.rid.get(_row(e))
        old, text = e.get("label"), e.get("text") if isinstance(e.get("text"), str) else ""
        if sid and isinstance(old, str) and old and old != sid:
            for pre in ("Refused: Add ", "Refused: Delete ", "Refused: ", "Added ", "Deleted ", ""):
                if text.startswith(pre + old): text = pre + sid + text[len(pre + old):]; break
        if sid and e.get("field") == "name": text = ("Refused: " if text.startswith("Refused: ") else "") + f"{sid}: name changed (name removed)"
        if sid: e["label"] = sid
        elif not (isinstance(old, str) and old in self.ids):   # no ID: main's label was the name
            e["label"] = None; text = GONE
        e["text"] = GONE if w.text(text) else text

    def runs_files(self):
        return sorted(p for p in (os.path.join(store.RUNS, d, "work.json") for d in (os.listdir(store.RUNS) if os.path.isdir(store.RUNS) else [])) if os.path.isfile(p))

    def runs(self):
        for p in self.runs_files():
            if os.path.abspath(p) in self.bad: continue
            try:
                spec = _load_json(p)
                if _spec_clean(spec): _put_json(p, spec); self.changed += 1
            except Exception as e: self.fail(p, e)

    def clean_file(self, p):
        """a kept setup workbook or timetable file without names (and without the students with no ID), through a copy beside it"""
        from ttgen.database import is_db
        if os.path.abspath(p) in self.bad: return
        tmp = _tmp(p)
        try:
            shutil.copy2(p, tmp)
            if is_db(tmp):
                if self.gone: self.db_gone(tmp)
                nonames.clean_db(tmp)
            else: nonames.clean_workbook(tmp, self.pairs)   # a timetable workbook the exporter made: its Students grid goes, "<id> <name>" elsewhere becomes the ID
            if _same_bytes(p, tmp): os.remove(tmp); return
            _replace(tmp, p, _check_file); self.changed += 1
        except Exception as e:
            if os.path.exists(tmp): os.remove(tmp)
            self.fail(p, e)

    def db_gone(self, path):
        gone = sorted(self.gone)
        con = sqlite3.connect(path)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            q = ",".join("?" * len(gone))
            if "student_groups" in tables: con.execute(f"DELETE FROM student_groups WHERE trim(student) IN ({q})", gone)
            if "students" in tables: con.execute(f"DELETE FROM students WHERE trim(id) IN ({q})", gone)
            n = con.total_changes
            if "meta" in tables:
                for (v,) in list(con.execute("SELECT value FROM meta WHERE key = 'setup'")):
                    try: sp = json.loads(v)
                    except (TypeError, ValueError): continue
                    if _spec_clean(sp): con.execute("UPDATE meta SET value = ? WHERE key = 'setup'", (json.dumps(sp, default=str),))
                for k, v in list(con.execute("SELECT key, value FROM meta WHERE key != 'setup'")):   # the checks' and notes' words: the name was its ID
                    nv = _a_student(v, self.gone) if isinstance(v, str) else v
                    if nv != v: con.execute("UPDATE meta SET value = ? WHERE key = ?", (nv, k))
            con.commit()
            if n or con.total_changes: con.execute("VACUUM")   # so the rows removed do not stay in free pages
        finally: con.close()

    def drafts(self):
        import draft
        with draft._lock:
            for d in self.folders():
                if d == store.PUB or os.path.basename(os.path.dirname(d)) == "options": continue
                for p in self.upload_paths(d): self.clean_file(p)
            draft._cache.clear()

    def options(self):
        import options
        with options._lock:
            for d in self.folders():
                if os.path.basename(os.path.dirname(d)) != "options": continue
                for p in self.upload_paths(d): self.clean_file(p)
            options._models.clear()

    @staticmethod
    def upload_paths(d):
        if not os.path.isdir(d): return []
        return [os.path.join(d, f) for f in sorted(os.listdir(d)) if (f == "setup.xlsx" or f.startswith("timetable.")) and os.path.isfile(os.path.join(d, f))]

    def points_files(self):
        return sorted(os.path.join(store.HIST, f) for f in os.listdir(store.HIST) if f.endswith(".json") and not f.startswith(TMP)) if os.path.isdir(store.HIST) else []

    def points(self):
        with store._setup_lock:
            for p in self.points_files():
                if os.path.abspath(p) in self.bad: continue
                try:
                    x = _load_json(p)
                    if _spec_clean(x.get("spec")): _put_json(p, x); self.changed += 1
                except Exception as e: self.fail(p, e)

    def published(self):
        """the published model without names (and without the students with no ID), its checks worked out again; meta.json's
        problems from them, its files to download gone until they are made again; the kept setup and timetable cleaned"""
        from ttgen import export as E
        mp, meta_path = os.path.join(store.PUB, "model.pkl"), os.path.join(store.PUB, "meta.json")
        if not os.path.exists(mp) or os.path.abspath(mp) in self.bad: return
        with store._remaking, store._publishing, store._lock:
            try:
                with open(mp, "rb") as f: m = pickle.load(f)
                before = len(m.get("students") or [])
                m["students"] = [s for s in m.get("students") or [] if str(s.get("id") or "").strip() not in self.gone]
                gone = before - len(m["students"])
                rows = [_spec_clean(m.get(k)) for k in ("setup", "checked_setup")]
                named = nonames.clean_model(m) or any(rows)
                meta = _load_json(meta_path) if os.path.exists(meta_path) else None
                if not isinstance(meta, dict):        # nothing can say the files are behind: the folder is left as it is, to look at
                    self.fail(store.PUB, ValueError("no meta.json")); return
                if not (named or gone or self.words.walk(meta)):
                    for p in self.upload_paths(store.PUB): self.clean_file(p)
                    return
                checks = E.check_model(m)
                if m.get("choice_problems"): checks["problems"] = list(checks["problems"]) + list(m["choice_problems"])
                checks["ok"] = not checks["problems"]
                m["checks"] = checks
                meta.update(ok=checks["ok"], problems=checks["problems"][:20], students=len(m["students"]), files={}, files_behind=True)
                _put_json(meta_path, meta); self.changed += 1
                for f in os.listdir(store.PUB):       # the files to download hold names until they are made again
                    p = os.path.join(store.PUB, f)
                    if f in ("model.pkl", "meta.json", "setup.xlsx") or f.startswith("timetable.") or f.startswith(TMP): continue
                    if os.path.isdir(p): shutil.rmtree(p)
                    else: os.remove(p)
                    self.changed += 1
                for p in self.upload_paths(store.PUB): self.clean_file(p)
                _put_pickle(mp, m); self.changed += 1     # last: a clean cut short before this does the whole folder again
            except Exception as e: self.fail(mp, e)
            finally: store._cache.update(stamp=None, value=None)

    def setup(self):
        if not os.path.exists(store.SETUP_FILE) or os.path.abspath(store.SETUP_FILE) in self.bad: return
        with store._setup_lock:
            try:
                x = _load_json(store.SETUP_FILE)
                if isinstance(x, dict) and _spec_clean(x.get("spec")):
                    x["v"] = (x.get("v") if isinstance(x.get("v"), int) else 0) + 1   # every browser fetches the setup again
                    _put_json(store.SETUP_FILE, x); self.changed += 1
            except Exception as e: self.fail(store.SETUP_FILE, e)
            finally: store._setup.clear(); store._log.clear()
