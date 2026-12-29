"""The draft: the timetable the committee uploaded, kept on the server beside the saved setup. It is checked against the
setup as it is now (ttgen.verify), each difference is decided on (change step 5, or still open), and the
draft is published when the committee is ready. Files and decisions live in DATA_DIR/draft."""
import collections, copy, hashlib, json, os, re, secrets, shutil, sys, threading, uuid
from ttgen.export import ENTIRE, PALETTE, _split_list, model_from_files, staff_cells
from ttgen.database import write_db
from ttgen.spec import typed_rules, names_twice
from ttgen import choices, verify
import store, sync, fixes, helper, typed, nonames
import ask as lookups   # the look-ups of Ask about this (this module has its own ask)

DIR = os.path.join(store.DATA, "draft")
ANSWERS = ("step5", "open", "met")
_lock = threading.RLock()   # always taken before store's locks, never inside them
class NoDraft(Exception): pass
class Critical(Exception):
    """the draft has critical mistakes, so it cannot be published; count: how many"""
    def __init__(self, count, text=None): super().__init__(text or critical_text(count)); self.count = count
class NamesTwice(Exception):
    """a room, class or teacher name is on two rows of the setup, so nothing can be published, printed or downloaded; the message is the first one's sentence"""
SETUP_GROUP = {"venues": "Step 1 · Venues", "classes": "Step 2 · Classes", "teachers": "Step 4 · Teachers"}
def names_refusal(spec):
    """the sentence of the first name used twice in the setup, "" when none is"""
    got = names_twice(spec or {}); return got[0]["text"] if got else ""
def _setup_warnings(spec):
    """one critical warning for each name used twice on step 1, 2 or 4 of the setup (it goes when the setup is fixed)"""
    return [verify.warning(f"setup:{n['list']}:{n['name'].lower()}", "setup", n["text"], group=SETUP_GROUP[n["list"]], where=dict(step=n["list"]), crit="name") for n in names_twice(spec or {})]
def _on_steps(steps):
    """"step 8", "steps 1 and 8", "steps 1, 2 and 8": the steps, as given"""
    s = [str(x) for x in steps]
    return "step " + s[0] if len(s) == 1 else "steps " + ", ".join(s[:-1]) + " and " + s[-1]
def critical_text(n, steps=(8,)):
    """the sentence that says why Publish is refused; steps: the steps the critical mistakes are settled on, ascending"""
    return ("1 critical mistake" if n == 1 else f"{n} critical mistakes") + f" must be settled on {_on_steps(steps)} before the timetable can be published."
def critical_steps(warnings):
    """the steps (ascending, no repeats) the critical warnings are settled on: 1, 2 or 4 for a name used twice on venues, classes or teachers, else 8"""
    at = {"venues": 1, "classes": 2, "teachers": 4}
    return tuple(sorted({(at.get((w.get("where") or {}).get("step")) if w.get("crit") == "name" else None) or 8 for w in warnings or [] if w.get("crit")})) or (8,)
def not_placed_text(n):
    """the sentence that says why the printouts and the download are refused"""
    return "1 lesson is not placed. Place it or delete it on step 8 first." if n == 1 else f"{n} lessons are not placed. Place them or delete them on step 8 first."
class NotPlaced(Exception):
    """lessons wait in Not placed, so nothing can be printed or downloaded; count: how many lessons"""
    def __init__(self, count): super().__init__(not_placed_text(count)); self.count = count
TEMP_DRAFT = "This draft was started for some dates. Make it again as a special timetable, or open a saved version."
class TempDraft(Exception):
    """the draft was started for some dates (its meta.json has purpose kind "temporary", as an older step 8 wrote it), so it is never published as the main timetable"""
def started_for_some_dates(meta):
    """whether the draft's meta.json says it was started for some dates: purpose {"kind": "temporary", ...}"""
    p = (meta or {}).get("purpose"); return isinstance(p, dict) and p.get("kind") == "temporary"
MOVED = "The timetable changed. Ask again."
class Changed(Exception):
    """the draft to be published is not the one the person was shown"""
    def __init__(self): super().__init__("The draft has changed since it was shown. Look through it as it is now, then publish.")
def stamp(meta=None, rec=None):
    """12 hex characters that name the draft as it is now: its upload, its fixes (when made and what they said) and the setup version it is checked against.
    Worked out from what is on disk (meta: the draft's meta.json, rec: a setup record), so an answer made for a timetable that has moved on is told apart from one made for this."""
    meta = store.read_json(_p("meta.json"), {}) if meta is None and exists() else meta or {}; rec = rec or store.setup_record()
    return hashlib.sha1(json.dumps([meta.get("upload_id"), meta.get("uploaded_at"), [[f.get("at"), f.get("text")] for f in meta.get("fixes") or []], rec["v"]]).encode()).hexdigest()[:12]
def _moved(given, rec):
    """under the lock: ValueError(MOVED) when a stamp was given and it is not the draft's now, worked out from rec (the setup record the timetable to be judged
    was built on) and the meta read now (no stamp: any change may be made)"""
    if given is None: return
    if not exists(): raise NoDraft("There is no draft.")
    if given != stamp(rec=rec): raise ValueError(MOVED)
def _count(pool): return len({x["id"] for x in pool})
_cache = {}                 # one entry: the model of the draft with its fixes applied, (key, model, fx); one worker, so a dict under _lock

def _p(name): return os.path.join(DIR, name)
def exists(): return os.path.exists(_p("meta.json"))

def paths(folder=None):
    """(setup workbook or None, timetable file) of the draft, or of folder (a copy of it)"""
    d = folder or DIR
    tp = next(os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith("timetable."))
    sp = os.path.join(d, "setup.xlsx")
    return (sp if os.path.exists(sp) else None), tp

def model(spec): return model_from_files(*paths(), spec=spec)

def save(setup_path, timetable_path, source, spec, replace=False, by="Committee", out=None):
    """replace the draft with these files, read against the setup spec first (so a file that cannot be read never replaces a
    good draft); returns the model, for info(model=). The draft it replaces is first kept as a version (kind upload; out["kept"] is that version, or None when the same draft
    is already kept or there was none); replace is accepted and ignored. A new upload starts with no decisions."""
    import versions
    nonames.clean_files(setup_path, timetable_path)   # the files lose their student names before any is kept (a student with no ID: ValueError); done again when the route has done it
    with _lock:
        new = DIR + ".new"
        shutil.rmtree(new, ignore_errors=True)
        try:
            os.makedirs(new)
            if setup_path: shutil.copy(setup_path, os.path.join(new, "setup.xlsx"))
            shutil.copy(timetable_path, os.path.join(new, "timetable" + os.path.splitext(timetable_path)[1]))
            try: m = model_from_files(os.path.join(new, "setup.xlsx") if setup_path else None, [os.path.join(new, f) for f in os.listdir(new) if f.startswith("timetable.")][0], spec=spec)
            except Exception as e: raise ValueError(f"Could not read the files: {e}")
            if not m["lessons"]: raise ValueError("The timetable has no lessons.")
            kept = versions.keep("upload", by)   # after the new files read well, before the swap: a draft is never lost
            if out is not None: out["kept"] = kept
            meta = dict(source=source, uploaded_at=store.now(), upload_id=uuid.uuid4().hex, fixes=[], school=m["file_school"],
                        config_id=str(((m["setup"].get("school") or {}).get("config_id")) or "").strip())
            store.write_json(os.path.join(new, "decisions.json"), {})
            store.write_json(os.path.join(new, "meta.json"), meta)
            swap_in(new)
        finally: shutil.rmtree(new, ignore_errors=True)   # nothing is left of a copy that failed
        m["draft_meta"] = meta
        return m

def swap_in(new):
    """under the lock: the folder new becomes the draft. When it cannot be put in place the draft that was there is put back and the error raised, so the draft is never left missing"""
    old = DIR + ".old"
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(DIR): os.replace(DIR, old)
    try: os.replace(new, DIR)
    except BaseException:
        if os.path.exists(old) and not os.path.exists(DIR): os.replace(old, DIR)
        raise
    shutil.rmtree(old, ignore_errors=True); _cache.clear()

def summary():
    """what /api/status shows of the draft, from meta.json alone (no model is built)"""
    meta = store.read_json(_p("meta.json")) if exists() else None
    return dict(uploaded_at=meta.get("uploaded_at"), upload_id=meta.get("upload_id"), source=meta.get("source"), open=meta.get("open"), critical=meta.get("critical"), fixes=len(meta.get("fixes") or [])) if meta else None

def model_now(rec=None):
    """(model, setup record, fx) of the draft with its fixes applied, checked against the setup record (default: as it is now).
    fx = dict(texts, problems, touched, was, pool, rainable) from fixes.apply; pool is the rows of the lessons not placed, which the model also carries
    as m["pool"] for the helper and the typed request (they judge with it). m["draft_meta"] is the meta.json the model was built from. One model is kept,
    for the same upload, setup version and fixes; it is shared between requests, so nothing may change it."""
    rec = rec or store.setup_record(); spec = rec["spec"]
    if not spec: raise LookupError("no setup")
    with _lock:
        meta = store.read_json(_p("meta.json"), {}); fl = meta.get("fixes") or []
        key = (meta.get("uploaded_at"), meta.get("upload_id"), rec["v"], json.dumps(fl, sort_keys=True))
        if _cache.get("key") == key: return _cache["m"], rec, _cache["fx"]
        args = paths()
    m, rec, fx = _model_of(args, meta, rec)   # built from the meta read under the lock, so the key matches the model
    with _lock: _cache.clear(); _cache.update(key=key, m=m, fx=fx)
    return m, rec, fx

def model_in(folder, rec=None):
    """model_now for any draft folder (a copy of the draft): (model, setup record, fx) with that folder's fixes applied, and no shared cache"""
    meta = store.read_json(os.path.join(folder, "meta.json"), {}) or {}
    return _model_of(paths(folder), meta, rec)

def _model_of(args, meta, rec=None):
    """(model, setup record, fx) from paths() args and the meta.json already read"""
    rec = rec or store.setup_record(); spec = rec["spec"]
    if not spec: raise LookupError("no setup")
    fx = {}; m = model_from_files(None, args[1], spec=spec, edit=fixes.editor(meta.get("fixes") or [], fx))   # no re-read of the setup workbook: the spec is given
    if meta.get("config_id"): m["setup"].setdefault("school", {})["config_id"] = meta["config_id"]
    fx.setdefault("pool", []); fx.setdefault("rainable", set()); m["pool"] = fx["pool"]; m["draft_meta"] = meta
    return m, rec, fx

def _unique(ws):
    """the warnings with a key repeated made unique as verify.warnings does (#2, #3)"""
    seen = {}
    for w in ws:
        seen[w["key"]] = n = seen.get(w["key"], 0) + 1
        if n > 1: w["key"] += f"#{n}"
    return ws

def _own_warnings(m, pool):
    """the warnings the draft makes itself: one critical "Not placed" for each lesson in the pool, and one "No room" (a warning, not critical)
    for each lesson row on the timetable with no room"""
    out, first = [], lambda x: (x["classes"] or [""])[0]
    by = {}
    for x in pool: by.setdefault(x["id"], []).append(x)
    for i, rows in by.items():
        c = first(rows[0]); out.append(verify.warning(f"clash:notplaced:{i}", "clash", f"Not placed: {fixes.what(rows[0])}.", group=c or "School", where=dict(cls=c, id=i), crit="notplaced"))
    for x in m["lessons"]:
        if fixes._no_room(x["room"]):
            c = first(x); out.append(verify.warning(f"room:none:{x['id']}:{x['group']}", "room", f"No room: {fixes.what(x)} on {m['days'][x['d']]} period {x['p']}.", strength="Prefer",
                                                    group=c or "School", where=dict(cls=c, day=m["days"][x["d"]], period=x["p"], id=x["id"], row=x["group"])))
    busy, by, pairs = fixes.Busy(m), {}, {}   # two bands on one class at once, one of them taking every student of the class: one line for the two bands and the day
    for x in m["lessons"]: by.setdefault(x["id"], []).append(x)
    for i, rows in by.items():
        a = rows[0]; hit = busy.band_clash(rows, a["d"], a["p"], a["n"], ignore=(i,))
        if not hit: continue
        mine = next(x for x in rows if x["block"] and hit[0] in x["classes"]); y = hit[1]; k = (tuple(sorted((mine["block"], y["block"]))), a["d"])
        e = pairs.setdefault(k, dict(p=max(a["p"], y["p"]), classes=set(), id=i, row=mine["group"], level={mine["block"]: mine["level"], y["block"]: y["level"]}))
        e["classes"] |= set(mine["classes"]) & set(y["classes"])
    for (names, d), e in sorted(pairs.items(), key=lambda kv: (kv[0][1], kv[1]["p"], kv[0][0])):
        cs = sorted(e["classes"]); a, b = (fixes.block_label(n, e["level"][n]) for n in names)
        out.append(verify.warning(f"clash:bands:{d}:{names[0]}:{names[1]}", "clash", f"Two bands at the same time: {a} and {b} on {m['days'][d]} period {e['p']}. Every student of {', '.join(cs)} is in both, so one of the two has to move.",
                                  group=cs[0] if cs else "School", where=dict(cls=cs[0] if cs else "", day=m["days"][d], period=e["p"], id=e["id"], row=e["row"]), crit="class"))
    # two bands that every student takes, sharing a period for a class with only some groups of each meeting: perhaps different students, so a warning to check and not a mistake
    occ, beside = {}, {}
    for x in m["lessons"]:
        if x["block"] in busy.every and x["group"] != ENTIRE:
            for c in x["classes"]:
                for q in range(x["p"], x["p"] + x["n"]): occ.setdefault((c, x["d"], q), {}).setdefault(x["block"], {})[x["group"]] = x
    for (c, d, q), bands in sorted(occ.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
        names = sorted(bands)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if ((a, b), d) in pairs: continue
                x = next(iter(bands[a].values())); e = beside.setdefault(((a, b), d), dict(p=q, classes=set(), id=x["id"], row=x["group"], level={a: x["level"], b: next(iter(bands[b].values()))["level"]}, n={a: (0, 0), b: (0, 0)}))
                e["classes"].add(c)
                for k in (a, b): e["n"][k] = max(e["n"][k], (len(bands[k]), len(busy.bgroups[k, c])))
    for (names, d), e in beside.items():
        cs = sorted(e["classes"]); part = lambda k: f"{fixes.block_label(k, e['level'][k])} ({e['n'][k][0]} of its {e['n'][k][1]} groups)"
        out.append(verify.warning(f"bands:beside:{d}:{names[0]}:{names[1]}", "clash", f"Two bands share a period: {part(names[0])} and {part(names[1])} on {m['days'][d]} period {e['p']}, for {', '.join(cs)}. A student in a group of both would have two lessons then: check that the groups' students are different.",
                                  strength="Prefer", group=cs[0], where=dict(cls=cs[0], day=m["days"][d], period=e["p"], id=e["id"], row=e["row"])))
    return _unique(out)

WAITING = " A lesson of it is waiting in Not placed."
WAITING_REFUSED = "A lesson of it is waiting in Not placed. Place it or delete it first."
def _withhold(ws, pool):
    """a difference from step 5 about a lesson a pooled lesson belongs to is not offered as "update step 5": the timetable will change when it is placed"""
    keys = {verify._kstr(k) for x in pool for k in helper._keys_of(x)}   # every key verify.placed would give its rows: one per class of a whole-class row, the group's
    for w in ws:
        k = re.fullmatch(r"dep:(.+):(?:missing|periods)(?:#\d+)?", w["key"])
        if k and k[1] in keys: w["ops"] = None; w["text"] += WAITING

def _no_teacher(ws):
    """a difference from step 5 about a lesson with no teacher on the timetable says so, not "is taught by  on" with an empty name"""
    for w in ws:
        if re.fullmatch(r"dep:.+:teachers(?:#\d+)?", w["key"]) and (w.get("sides") or {}).get("timetable") == "":
            w["text"] = w["text"].replace(" is taught by  on the timetable;", " has no teacher on the timetable;", 1)

def _warned(m, fx):
    """verify.warnings of the model with the warnings of the draft's own laid on (what step 8 lists, before decisions)"""
    pool = fx.get("pool") or []
    ws = verify.warnings(m, touched=fx["touched"], was=fx.get("was") or ())
    ws["warnings"] = _setup_warnings(m["checked_setup"]) + ws["warnings"] + _own_warnings(m, pool); _withhold(ws["warnings"], pool); _no_teacher(ws["warnings"])
    return ws

def _live(warnings, decisions):
    """the decisions that stay: not "left", and either their warning is still there or they are step5 ones"""
    keys = {w["key"] for w in warnings}
    return {k: d for k, d in decisions.items() if d.get("answer") != "left" and (k in keys or d.get("answer") == "step5")}

def tally(warnings, decisions):
    """the warnings with their decision laid on, and how many are open and critical: dict(decisions kept, warnings, open, critical). A decision whose warning is gone is
    dropped, except the step5 ones, and one that says "left" is dropped (its warning is open again); "met" and "step5" settle a warning. Pure."""
    decisions = _live(warnings, decisions)
    ws = [dict(w, decision=decisions.get(w["key"])) for w in warnings]
    return dict(decisions=decisions, warnings=ws, open=sum(1 for w in ws if not w["decision"]), critical=sum(1 for w in ws if w.get("crit")))

def listed(m, fx=None, decisions=None):
    """the model's warnings as step 8 lists them, with the decisions laid on: tally's dict(decisions, warnings, open, critical). Writes nothing."""
    fx = fx or dict(texts=[], problems=[], touched=set(), was=[], pool=[])
    return tally(_warned(m, fx)["warnings"], decisions or {})

def counted(w):
    """whether step 8 counts a warning of listed's among its warnings: open, and not critical"""
    return not w["decision"] and not w.get("crit")

def counts(m, rec, fx=None, decisions=None):
    """dict(critical, warnings) of the model as step 8 counts them: critical as the draft counts it, warnings = those with no decision that are not critical. Writes nothing."""
    t = listed(m, fx, decisions)
    return dict(critical=t["critical"], warnings=sum(1 for w in t["warnings"] if counted(w)))

def checked_in(folder, rec=None):
    """counts of the draft folder (a copy of the draft) checked against the setup (or rec)"""
    m, rec, fx = model_in(folder, rec)
    return counts(m, rec, fx, store.read_json(os.path.join(folder, "decisions.json"), {}) or {})

def _build(m=None, rec=None, fx=None, folder=None):
    """the draft with its fixes applied, checked against the setup as it is now (or rec, a setup record): the fields of info()
    before decisions are laid over them. m: a model already built (by save, with no fixes yet, or with its rec and fx from model_now)."""
    if m is None: m, rec, fx = model_in(folder, rec) if folder else model_now(rec)
    else:
        rec = rec or store.setup_record(); fx = fx or dict(texts=[], problems=[], touched=set(), was=[], pool=[])
        if not rec["spec"]: raise LookupError("no setup")
    spec = rec["spec"]
    with _lock: meta = store.read_json(os.path.join(folder or DIR, "meta.json"), {}) or {}
    of = m.get("draft_meta")
    if of is not None and not _same_draft(of, meta): meta = of   # the draft was replaced or changed while the model was built: this speaks for the one it was built from
    ws = _warned(m, fx); ch = m["checks"]; pool = fx.get("pool") or []
    cid, ver = meta.get("config_id") or "", rec["v"]; got = re.fullmatch(r"v(\d+)", cid)
    state = ("unknown" if not cid else "unsaved" if cid.endswith("+") else "unknown" if not got else
             "same" if int(got[1]) == ver else "older" if int(got[1]) < ver else "newer")
    ours, theirs = str((spec.get("school") or {}).get("name") or "").strip(), meta.get("school") or ""
    return dict(stamp=stamp(meta, rec), source=meta.get("source"), uploaded_at=meta.get("uploaded_at"), upload_id=meta.get("upload_id"), config_id=cid, setup_version=f"v{ver}", config_state=state,
                school=m["school"]["name"], file_school=theirs, timetable=m["school"]["timetable"], lessons=ch["lessons"], classes=len(m["classes"]), teachers=len(m["teachers"]),
                students=len(m["students"]), after=ch["after_school"][:30], notes=m["notes"][:12], rule_report=m.get("rule_report") or [],
                choices_used=m.get("choices_used") or [], choices=len(spec.get("choices") or []) - len({i for i, _ in choices.problems(spec)}),
                typed=len(typed_rules(spec)), warnings=ws["warnings"], not_checked=ws["not_checked"], fixes=[dict(text=f.get("text"), at=f.get("at"), kind=f.get("kind"), batch=f.get("batch")) for f in meta.get("fixes") or []], fix_problems=fx["problems"], unplaced=_count(pool),
                other_school=ours if ours and theirs and ours.lower() != theirs.lower() else "")

def _same_draft(a, b):
    """whether two meta.json are of one draft: the same upload with the same fixes"""
    return all(a.get(k) == b.get(k) for k in ("upload_id", "uploaded_at")) and (a.get("fixes") or []) == (b.get("fixes") or [])

def _finish(j, change=None):
    """lay the decisions over the warnings and count them. Under the lock the decisions are read again from disk (a decision
    made while the model was being built stays), change = (key, decision or None) is applied, and a decision whose warning is
    gone is dropped, except the step5 ones: they record that step 5 was updated from the timetable. A decision that says "left"
    (from a draft kept before that answer went) is dropped too: its warning is open again. Nothing is written when the draft on
    disk is no longer the one j was built from (another tab opened a version, uploaded or made a fix meanwhile): the answers of
    that draft are not j's to drop."""
    with _lock:
        meta = (store.read_json(_p("meta.json"), {}) or {}) if exists() else None
        decisions = store.read_json(_p("decisions.json"), {}) or {} if exists() else {}
        if change:
            if change[1] is None: decisions.pop(change[0], None)
            else: decisions[change[0]] = change[1]
        t = tally(j["warnings"], decisions); ws = t["warnings"]; decisions = t["decisions"]
        n, crit = t["open"], t["critical"]
        if meta is not None and j["stamp"] == stamp(meta, dict(v=int(j["setup_version"][1:]))):   # the stamp of the draft on disk, for the setup version j was checked against
            store.write_json(_p("decisions.json"), decisions)
            store.write_json(_p("meta.json"), dict(meta, open=n, critical=crit))
    import refit   # here: refit does not import draft, and the page asks this of the answered warnings
    return dict(j, warnings=ws, open=n, critical=crit, refit=refit.needed(ws),
                step5=sum(1 for d in decisions.values() if d.get("answer") == "step5"))

def info(model=None, rec=None):
    """the draft checked against the current setup (or rec), or None without a draft. LookupError when no setup is saved."""
    if not exists(): return None
    return _finish(_build(model, rec))

def _applied(op):
    """an op as it is applied: a new row gets its id here, so the checks stay the same from one build to the next"""
    return ["add", op[1], dict(op[2], _id=sync.new_id()), op[3]] if op and op[0] == "add" else op

REPLACED = "The draft was replaced while this was happening. Check the list again."

def decide(key, answer, by=None, upload_id=None):
    """record what to do with one warning; 'step5' changes the setup to match the timetable. upload_id: the upload the page showed the warning of, when it
    sends one (refused when the draft is of another upload now). Returns info()."""
    if answer not in ANSWERS: raise ValueError("Choose what to do with the warning.")
    if answer == "met" and not key.endswith(":again"): raise ValueError("That answer is only for a rule to check again.")
    with _lock:   # from the build to the write: the draft the warning is found on is the draft written to, and a second step5 click waits, then finds the warning gone (so a row is never added twice)
        if not exists(): raise ValueError("There is no draft.")
        if upload_id is not None and upload_id != (store.read_json(_p("meta.json"), {}) or {}).get("upload_id"): raise ValueError(REPLACED)
        j = _build(); w = next((w for w in j["warnings"] if w["key"] == key), None)
        if answer == "open": return _finish(j, (key, None))
        if not w: raise ValueError("That warning is no longer on the list.")
        if answer == "met": return _finish(j, (key, dict(answer=answer, at=store.now())))
        if w["ops"] is None:
            if w["kind"] != "deployment": raise ValueError("This warning cannot be settled by updating step 5.")
            raise ValueError(WAITING_REFUSED if w["text"].endswith(WAITING) else "This difference is set on step 3 for the whole level; the app does not change it from here.")
        store.restore_point("Before updating step 5 from the timetable", by)   # the copy names who pressed it
        try: store.apply_changes([_applied(op) for op in w["ops"]], client="draft", since=int(j["setup_version"][1:]), by=by)
        except store.Refused as e: raise ValueError(str(e))
        except store.Replaced: raise ValueError("The setup was replaced while this was happening. Check the list again.")
        except LookupError: raise ValueError("Save the school's setup first: the timetable is checked against it.")
        return _finish(_build(), (key, dict(answer="step5", at=store.now())))

def publish(by=None, today=None, stamp=None):
    """make the draft the published timetable, with its fixes applied, checked against the setup as it is now; TempDraft,
    before anything is written, for a draft that was started for some dates, and Changed when stamp (the draft's, as the person was shown it)
    is given and is not its stamp now. Afterwards the draft as published is kept as a
    version (kind "published", by, named "Main timetable, published {today}"; today: the school's date, an ISO string,
    relief.lessons.today() when None), which never fails the publish"""
    import timetables, versions
    if today is None:
        from relief import lessons as relief_lessons
        today = relief_lessons.today().isoformat()
    with _lock:
        rec = store.setup_record(); j = info(rec=rec)   # one read of the setup: the one checked against is the one published with
        if j is None: raise FileNotFoundError("no draft")
        if stamp is not None and stamp != j["stamp"]: raise Changed()
        meta = store.read_json(_p("meta.json"), {}); decisions = store.read_json(_p("decisions.json"), {}) or {}
        if started_for_some_dates(meta): raise TempDraft(TEMP_DRAFT)   # read from the draft on disk, before anything is written
        if j["critical"]: raise Critical(j["critical"], names_refusal(rec["spec"]) or None)   # judged and written under this one lock: none can arrive in between
        left = [w["text"] for w in j["warnings"] if not w["decision"]]   # the warnings open at publishing
        fl = meta.get("fixes") or []; fx = model_now(rec)[2]; texts = fx["texts"]
        if fx["pool"]: raise NotPlaced(_count(fx["pool"]))   # a second guard: the critical count refuses first, but a lesson waiting is never published without
        sp, tp = paths()
        store.publish(sp, tp, source=meta.get("source"), spec=rec["spec"], log=lambda *x: None, edit=fixes.editor(fl, {}),
                      extra=dict(compared_v=j["setup_version"], open=j["open"], left=left, decisions={k: d["answer"] for k, d in decisions.items()}, fixes=list(texts)))
        try:                          # a student save that landed after the setup was read above is put back on (nobody is removed)
            import students
            students.catch_up()
        except Exception as e:        # the publish is made: this never fails or undoes it
            print(f"students.catch_up failed: {type(e).__name__}", file=sys.stderr)
        store.write_json(_p("meta.json"), dict(store.read_json(_p("meta.json"), {}), published_fixes=len(fl)))
        try:                          # the draft as it was published, to open again on step 8
            versions.keep("published", by, name=f"Main timetable, published {timetables.span_text(today, today)}", always=True)
        except Exception as e:        # the publish is made: this never fails or undoes it
            print(f"WARNING: the published draft could not be kept as a version ({type(e).__name__})", file=sys.stderr, flush=True)
        return dict(j, published=True)

def printouts(out_dir, individual):
    """the printouts of the draft with its fixes applied, checked against the setup as it is now, written under out_dir by
    ttgen.export.export_all -> (model, base name of the folder made in out_dir). The model is built for this call, as publish builds
    its own: export_all may change what it is given, so the shared cached one is never used. NotPlaced while a lesson waits in Not placed."""
    from ttgen.export import export_all, safe_name
    if not exists(): raise NoDraft("There is no draft.")
    rec = store.setup_record()
    if not rec["spec"]: raise LookupError("no setup")
    with _lock:
        meta = store.read_json(_p("meta.json"), {}); fl = meta.get("fixes") or []; sp, tp = paths()
    why = names_refusal(rec["spec"])
    if why: raise NamesTwice(why)
    fx = {}; m = model_from_files(sp, tp, spec=rec["spec"], edit=fixes.editor(fl, fx)); m["fixes"] = fx.get("texts") or []
    if fx.get("pool"): raise NotPlaced(_count(fx["pool"]))
    base = safe_name(f"{m['school']['name']} {m['school']['timetable']}")
    export_all(m, os.path.join(out_dir, base), individual=individual, zip_individual=False, log=lambda *x: None)
    return m, base

def preview_page(names=None):
    """the draft as the published timetable page would show it, as HTML: ttgen.export.render_html on the draft's model as it is now (a lesson
    waiting in Not placed is not on it), for the committee, with no link to the published files and a banner that says it is a preview and
    what still stands in the way of publishing. Nothing is published or stored. NoDraft without a draft. names(text, ids) puts the students' names in as the page is asked for."""
    from ttgen.export import render_html
    if not exists(): raise NoDraft("There is no draft.")
    m, rec, fx = model_now(); j = _finish(_build(m, rec, fx)); waiting, crit = _count(fx["pool"]), j["critical"]   # checked with its edits, as info() does: without fx the answers to its own warnings would be dropped
    banner = "Preview: this is the draft as it stands, not the published timetable."
    if waiting: banner += " 1 lesson waiting in Not placed is not on it." if waiting == 1 else f" {waiting} lessons waiting in Not placed are not on it."
    if crit: banner += " " + critical_text(crit, critical_steps(j["warnings"]))
    app = dict(mode="committee", tabs=None, pdf=False, files=[], home="/", homeLabel="Back to the committee page", banner=banner, topbar=dict(area="committee", page=""))
    text = render_html(dict(m, student_note=store.student_note()), "full", app=app, title=f"Preview · {m['school']['name']} · {m['school']['timetable']}")
    return names(text, [x["id"] for x in m["students"]]) if names else text   # names: the app's names_block, given by the route (this module never reads the names); the text kept nowhere

# ------------------------------------------------------------------------------------------------ the grid and the fixes

NOT_FOUND = "There is no class or teacher of that name on the timetable."
FIELDS = dict(move=("id", "d", "p"), swap=("a", "b"), teacher=("key", "teachers"), trade=("a", "b", "x", "y"), room=("id", "group", "room"), rain=("id", "group", "rain"), add=("key", "d", "p", "n"), delete=("id",), lift=("id",), place=("id", "d", "p"), note=("id", "note"))
FORCED = ("move", "place", "add", "delete", "teacher", "room", "rain")   # the kinds a request from the board may force
PUSHED = ("move", "place", "add")             # the kinds a request from the board may push other lessons out for

def _now(rec=None):
    if not exists(): raise NoDraft("There is no draft.")
    return model_now(rec)

def _planned(spec, key):
    """the step 5 row (verify.planned_rows) of a key as the page and fixes.short spell it"""
    return verify.planned_rows(spec)[tuple(key.split(":", 2 if key.startswith("C:") else 1))]

def _payload(m, view, name, short=True, pool=()):
    """one class's or teacher's week with its lessons, from a model (or a dict(m, lessons=...)) -> dict(view, name, days, NP, times, codes, lessons, classes, teachers, short); short=False leaves short empty"""
    cls = view == "class"
    if view not in ("class", "teacher") or name not in (m["class_ix"] if cls else m["teacher_ix"]): raise ValueError(NOT_FOUND)
    if cls: codes = m["cgrid"].get(name) or m["grid"].get(m["class_ix"][name]["level"]) or ["." * m["NP"]] * len(m["days"])
    else: codes = ["".join("L" if any(g[d][p] in "LA" for g in m["grid"].values()) else "." for p in range(m["NP"])) for d in range(len(m["days"]))]
    rows = [x for x in m["lessons"] if name in x["classes" if cls else "teachers"]]
    keep = lambda e: name in e["classes"]
    return dict(view=view, name=name, days=list(m["days"]), NP=m["NP"], times=m["times"], codes=list(codes),
                lessons=[dict(id=x["id"], group=x["group"], subject=x["subject"], classes=list(x["classes"]), teachers=list(x["teachers"]), room=x["room"], d=x["d"], p=x["p"], n=x["n"],
                              block=x["block"], what=fixes.what(x), **({"note": x["note"]} if x.get("note") else {}),
                              short=(m["subjects"].get(x["subject"]) or {}).get("short") or x["subject"], tshorts=[(m["teacher_ix"].get(t) or {}).get("short") or t for t in x["teachers"]]) for x in rows],
                classes=[c["name"] for c in m["classes"]], teachers=[t["name"] for t in m["teachers"]],
                short=[s for s in fixes.short(m, m["checked_setup"], pool) if cls and keep(_planned(m["checked_setup"], s["key"]))] if short else [])

def grid(view, name):
    """one class's or teacher's week with its lessons, for the grid"""
    m, rec, fx = _now(); return _payload(m, view, name, pool=fx["pool"])

def options(lesson_id=None, group=None, add=None, n=None):
    """what the committee can do with one lesson (every slot, teacher, room, the delete, judged), or where a lesson of step 5 can be added"""
    m, rec, fx = _now(); spec, days = m["checked_setup"], m["days"]   # a lesson in the pool is the board's alone: draft.options never lists it
    if add is not None:
        try: n = int(n)
        except (TypeError, ValueError): n = None
        return dict(slots=fixes.add_slots(m, spec, days, add, _length(n, m), fx["pool"]))
    try: lid = int(lesson_id)
    except (TypeError, ValueError): raise ValueError("There is no lesson with that id on the timetable.")
    rows = fixes._rows(m["lessons"], lid); row = rows[0] if group is None else next((x for x in rows if x["group"] == group), None)
    if row is None: raise ValueError(f"There is no row of {group} in that lesson.")
    key = verify._kstr(fixes._row_key(row)); g = row["group"]
    return dict(key=key, slots=fixes.slots(m, spec, days, lid, fx["pool"], extras=False), teachers=fixes.teacher_options(m, spec, days, key, fx["pool"]), rooms=fixes.room_options(m, spec, days, lid, g, fx["pool"]),
                delete=fixes.can_delete(m, spec, days, lid, group, fx["pool"]))

NOT_IN_SETUP = "Not in the setup"
NOT_FOUND_LESSON = "There is no lesson with that id on the timetable."

def _teacher_groups(m, pool, tshort):
    """the setup's teachers by home department, in the setup's order (those with none last, dept ""), then a teacher only a lesson names, under NOT_IN_SETUP
    -> [dict(dept, teachers=[dict(name, short)])]"""
    team = list({t["name"]: t for t in m["checked_setup"].get("teachers") or [] if isinstance(t, dict) and t.get("name")}.values())
    dept = lambda t: str(t.get("dept") or "").strip()   # the home one only, even for a teacher with a second
    groups = {d: [dict(name=t["name"], short=(m["teacher_ix"].get(t["name"]) or {}).get("short") or t["name"]) for t in team if dept(t) == d] for d in dict.fromkeys(map(dept, team))}
    out = [dict(dept=d, teachers=v) for d, v in groups.items() if d] + ([dict(dept="", teachers=groups[""])] if groups.get("") else [])
    named = {t["name"] for t in team}
    extra = [dict(name=t, short=tshort.get(t) or t) for t in dict.fromkeys(t for x in m["lessons"] + pool for t in x["teachers"]) if t not in named]
    return out + ([dict(dept=NOT_IN_SETUP, teachers=extra)] if extra else [])

def _room_groups(m, pool):
    """the setup's venues by kind, in the setup's order (no kind is "classroom"), then a room only a lesson names, under NOT_IN_SETUP -> [dict(kind, rooms=[name])]"""
    venues = list({str(v["room"]): v for v in m["checked_setup"].get("venues") or [] if isinstance(v, dict) and v.get("room")}.values()); groups = {}
    for v in venues: groups.setdefault(v.get("kind") or "classroom", []).append(str(v["room"]))
    named = {str(v["room"]) for v in venues}
    extra = [r for r in dict.fromkeys(x["room"] for x in m["lessons"] + pool) if not fixes._no_room(r) and r not in named]
    return [dict(kind=k, rooms=v) for k, v in groups.items()] + ([dict(kind=NOT_IN_SETUP, rooms=extra)] if extra else [])

def lesson(lesson_id, group=None):
    """who and which room could take one lesson row (on the timetable or in the pool), judged against the draft as it is now: fixes.choices (rainable: the rows
    with wet-weather rooms in the uploaded timetable, from the replay that built the model)"""
    m, rec, fx = _now()
    try: lid = int(lesson_id)
    except (TypeError, ValueError): raise ValueError(NOT_FOUND_LESSON)
    return fixes.choices(m, m["checked_setup"], m["days"], lid, group, fx["pool"], had=fx.get("rainable") or ())

def about(q, raw_subject, other=None):
    """a read-only look-up about one lesson or empty period of the draft as it is now (lookups.QUESTIONS), q one of them -> the answer of ask.py with the cleaned
    subject and the stamp of the draft it was made for. The stamp is of the meta read before the model, so a fix made in between makes the answer older, never newer,
    and of the one setup record the model is built on. other: for trades, the teacher to trade with. ValueError(sentence) for an unknown question or a subject that is not there"""
    if q not in lookups.QUESTIONS: raise ValueError("That question is not known.")
    rec = store.setup_record()
    with _lock: meta = store.read_json(_p("meta.json"), {}) if exists() else {}
    m, rec, fx = _now(rec); s = stamp(meta, rec); spec, days, pool = m["checked_setup"], m["days"], fx["pool"]; sub = lookups.subject(m, pool, raw_subject); P = (m, spec, days, pool)
    if q == "here": a = dict(text="", options=[], more=0, stopped=False, **lookups.here(*P, sub))
    else: a = getattr(lookups, q)(*P, sub, **({"other": other} if q == "trades" else {}))
    return dict(a, subject=sub, stamp=s)

def board():
    """the whole draft as cards for the board -> dict(days, NP, times, levels, codes, subjects, palette, cards, unplaced, short); one card per lesson id, with every row
    and class of it. Every card has marks (fixes.marks) and why (the reason Busy.clash gives for it at its own place, or ""); unplaced is the cards of the lessons
    in the pool (d and p None, was the place they left, marks ["notplaced"]), by first class then id; short is fixes.short for the whole school, each with the
    classes of its step 5 row"""
    m, rec, fx = _now(); pool, had = fx["pool"], fx.get("rainable") or (); NP, nd = m["NP"], len(m["days"]); in_setup = {str(c["class"]) for c in m["checked_setup"]["classes"]}
    level_of = {c["name"]: c["level"] for c in m["classes"] if c["name"] in in_setup}   # the model also lists a class only a lesson names
    by_id, waiting = {}, {}
    for x in m["lessons"]: by_id.setdefault(x["id"], []).append(x)
    for x in pool: waiting.setdefault(x["id"], []).append(x)
    levels = [dict(level=lv, classes=[c for c, l in level_of.items() if l == lv]) for lv in m["levels"]]
    placed = {c for lv in levels for c in lv["classes"]}
    extra = [c["name"] for c in m["classes"] if c["name"] not in placed]   # not in the setup, or on a level the model does not have
    extra += [c for c in dict.fromkeys(c for x in pool for c in x["classes"]) if c not in placed and c not in extra]   # a class only a lesson not placed names
    if extra: levels.append(dict(level=NOT_IN_SETUP, classes=extra))
    codes = {}
    for lv in levels:
        for c in lv["classes"]: codes[c] = list(m["cgrid"].get(c) or m["grid"].get(level_of.get(c)) or ["." * NP] * nd)
    short = lambda s: (m["subjects"].get(s) or {}).get("short") or s
    tshort = {t: (m["teacher_ix"].get(t) or {}).get("short") or t for x in m["lessons"] + pool for t in x["teachers"]}
    busy = fixes.Busy(m)

    def card(i, rows):
        a = rows[0]; band = fixes.band(rows, short)
        return dict(id=i, d=a["d"], p=a["p"], n=a["n"], classes=list(dict.fromkeys(c for x in rows for c in x["classes"])), band=band, what=fixes.what(a), **({"note": a["note"]} if a.get("note") else {}),
                    rows=[dict(group=x["group"], subject=x["subject"], teachers=list(x["teachers"]), tshorts=[tshort[t] for t in x["teachers"]], room=x["room"], key=verify._kstr(fixes._row_key(x)),
                               rain=_split_list(x.get("rain")), rainable=fixes.rainable(x, had)) for x in rows])   # rain: the row's wet-weather rooms, in class order (TBC, none kept for that class, kept); rainable: it has some, or had in the uploaded timetable (fixes.rainable)
    cards = []
    for i in sorted(by_id):
        rows = by_id[i]; a = rows[0]
        mk = fixes.marks(busy, rows)
        cards.append(dict(card(i, rows), marks=mk, why=busy.clash(rows, a["d"], a["p"], a["n"], ignore=(i,)) or "", **({"out": True} if "break" in mk and busy.outside(rows, a["d"], a["p"], a["n"]) else {})))
    unplaced = [dict(card(i, rows), d=None, p=None, was=dict(d=rows[0]["d"], p=rows[0]["p"]), marks=fixes.marks(busy, rows, pool=True), why="") for i, rows in waiting.items()]
    unplaced.sort(key=lambda x: ((x["classes"] or [""])[0], x["id"]))
    return dict(days=list(m["days"]), NP=NP, times=m["times"], levels=levels, codes=codes,
                subjects={k: [v.get("short") or k, v.get("color"), v.get("dept") or ""] for k, v in m["subjects"].items()},
                palette=[list(c) for c in PALETTE], cards=cards, unplaced=unplaced,
                staff=[{k: v for k, v in x.items() if k not in ("key", "m0", "m1")} for x in staff_cells(m) if x["p"] is not None], teachers=_teacher_groups(m, pool, tshort), rooms=_room_groups(m, pool), room_parts=m.get("room_parts") or {},
                day=["".join("L" if any(g[d][p] in "LA" for g in m["grid"].values()) else "." for p in range(NP)) for d in range(nd)],
                short=[dict(s, classes=list(_planned(m["checked_setup"], s["key"])["classes"])) for s in fixes.short(m, m["checked_setup"], pool)])

def slots(lesson_id):
    """where one lesson may go (on the timetable or waiting in Not placed): fixes.slots on the draft as it is now, saying who is at each place but
    not judging a push or a place beside (see place) -> dict(id, slots, delete); delete is the judgement of deleting the whole lesson, dict(state, why)"""
    m, rec, fx = _now()
    try: lid = int(lesson_id)
    except (TypeError, ValueError): raise ValueError("There is no lesson with that id on the timetable.")
    spec, days, c = m["checked_setup"], m["days"], fixes._ctx(m)   # one index for the slots and the delete
    return dict(id=lid, slots=fixes.slots(m, spec, days, lid, fx["pool"], extras="who", ctx=c), delete=fixes.can_delete(m, spec, days, lid, pool=fx["pool"], ctx=c))

def place(lesson_id, d, p):
    """one place the lesson may be dropped on, judged with a push out and a place beside where other lessons of its classes are: fixes.place -> dict(d, p, state, why, swap, also, push, beside, clashes); clashes is a list of dict(kind, text, ids) wherever the plain place collides (a red place with no lesson of its classes there too), ids the lessons in the way"""
    m, rec, fx = _now()
    try: lid = int(lesson_id)
    except (TypeError, ValueError): raise ValueError(NOT_FOUND_LESSON)
    return fixes.place(m, m["checked_setup"], m["days"], lid, d, p, fx["pool"])

def _length(n, m):
    """an add's n, a whole number from 1 to the periods in a day, or ValueError(sentence)"""
    if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= m["NP"]): raise ValueError("Say how many periods the lesson is.")
    return n

NOTE_MAX = 40
def _note(v):
    """a lesson's note as it is kept: runs of spaces made one, ends trimmed; ValueError when it is longer than NOTE_MAX"""
    v = " ".join(str(v or "").split())
    if len(v) > NOTE_MAX: raise ValueError(f"A note has at most {NOTE_MAX} characters.")
    return v

def _whole(f, forcing=False):
    """a fix as the page posted it, cut to its kind's fields (the server adds at and text), or ValueError(sentence). forcing (the board's
    request only): force (only when exactly True) is kept on a move, place, add, delete, teacher, room and rain with why (the sentence the page showed for
    the place, when it is text), push on a move, place and add, all on a room (a change of room for every lesson of the group, which is never forced: see _room_all).
    A rain's rain (the row's wet-weather rooms, in class order; [] for none) is a list of names: each is checked against step 1 when it is applied"""
    if not isinstance(f, dict) or f.get("kind") not in FIELDS: raise ValueError("This kind of fix is not known.")
    k = f["kind"]; out = dict(kind=k, **{x: f[x] for x in FIELDS[k] if x in f})
    if len(out) != len(FIELDS[k]) + 1: raise ValueError("The fix is not complete.")
    if k == "add": out["room"] = f.get("room")
    if k == "delete" and f.get("group") is not None: out["group"] = f["group"]
    if k == "teacher" and not (isinstance(out["teachers"], list) and all(isinstance(t, str) for t in out["teachers"])): raise ValueError("The fix is not complete.")
    if k == "trade" and not all(isinstance(out[v], str) for v in FIELDS[k]): raise ValueError("The fix is not complete.")
    if k == "rain" and not (isinstance(out["rain"], list) and all(isinstance(h, str) and h.strip() for h in out["rain"])): raise ValueError("The fix is not complete.")
    if k == "note":
        if not isinstance(out["note"], str): raise ValueError("The fix is not complete.")
        out["note"] = _note(out["note"])
    if forcing:
        if k in FORCED and f.get("force") is True:
            out["force"] = True
            if isinstance(f.get("why"), str): out["why"] = f["why"]
        if k in PUSHED and f.get("push") is True: out["push"] = True
        if k == "room" and f.get("all") is True: out["all"] = True
    return out

def _pushed(m, spec, f, pool):
    """the ids of the lessons a move, a place or an add with push would push out, from the draft as it is now, in ascending order: every lesson other
    than the fix's own with a row that shares a class with the lesson's rows (an add: the classes of its step 5 row) and a period with the target"""
    d, p = f.get("d"), f.get("p")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (d, p)): return []
    if f["kind"] == "add":
        try: e = verify.planned_rows(spec).get(fixes._key(f["key"]))
        except ValueError: return []
        own, classes, n = None, set((e or {}).get("classes") or ()), f["n"]
    else:
        rows = [x for x in (pool if f["kind"] == "place" else m["lessons"]) if x["id"] == f["id"]]
        own, classes, n = f["id"], {c for x in rows for c in x["classes"]}, rows[0]["n"] if rows else 0
    if not classes or not isinstance(n, int): return []
    return sorted({x["id"] for x in m["lessons"] if x["id"] != own and x["d"] == d and set(x["classes"]) & classes and x["p"] < p + n and p < x["p"] + x["n"]})

def fix(move, stamp=None):
    """make one fix: judged against the draft as it is now. na is refused with its sentence; no is refused with its sentence too, unless the request
    has force (a move, place, add, delete, teacher, room or rain from the board; never a room for all the group's lessons) and why, the sentence the page showed for that place, is the judgement's sentence now
    (a place that went wrong for another reason since is refused, with the reason as it now is); with push the lessons of the same classes in the
    way are worked out here, under the lock, and kept on the fix as out (none of push, force and why is kept). A lift needs no force. stamp (the draft's, as the page last read it): when it is not the draft's now, ValueError(MOVED) before anything is judged;
    it is compared with the stamp of the setup record the timetable was built on, so a setup saved meanwhile is never judged on under an older stamp. Returns info()."""
    f = _whole(move, forcing=True); force, push, why, all_ = f.pop("force", False), f.pop("push", False), f.pop("why", None), f.pop("all", False)
    with _lock:   # from the judgement to the write: two clicks cannot both pass the judgement on the same state
        m, rec, fx = _now(); _moved(stamp, rec); spec, days, pool = m["checked_setup"], m["days"], fx["pool"]   # one setup record for the check and the judging
        if f["kind"] == "note":   # nothing to judge: a note moves nobody
            rows = [y for y in m["lessons"] + pool if y["id"] == f["id"]]
            if not rows: raise ValueError(NOT_FOUND_LESSON)
            if all((y.get("note") or "") == f["note"] for y in rows): raise ValueError(NOTHING)
        if f["kind"] == "add":
            _length(f["n"], m)
            if not f["room"]: f["room"] = fixes.add_room(m, spec, f["key"], f["d"], f["p"], f["n"]) if isinstance(f["d"], int) and isinstance(f["p"], int) else ""
        if push and f["kind"] in PUSHED:
            out = _pushed(m, spec, f, pool)
            if out: f["out"] = out
        if f["kind"] == "room" and all_:
            return _room_all(m, spec, days, pool, f)   # never forced: force and why are not passed on
        if f["kind"] in ("room", "rain") and _has(next((y for y in m["lessons"] + pool if y["id"] == f["id"] and y["group"] == f["group"]), None), f): raise ValueError(NOTHING)
        j = dict(state="ok", why="") if f["kind"] == "note" else fixes.judge(m, spec, days, f, pool=pool)
        if j["state"] == "na" or (j["state"] == "no" and not (force and why == j["why"])): raise ValueError(j["why"])
        text = fixes.apply_one(copy.deepcopy(m["lessons"]), f, spec, days, pool=copy.deepcopy(pool))   # the sentence of the fix as it is made
        meta = store.read_json(_p("meta.json"), {})
        store.write_json(_p("meta.json"), dict(meta, fixes=(meta.get("fixes") or []) + [dict(f, at=store.now(), text=text)]))
        return info()

NOTHING = "That changes nothing."

def _has_room(x, room):
    """whether the lesson row x (None: there is none) already has the room (a row with no room has "" or TBC, which is the same as none)"""
    return x is not None and (x["room"] == room or (fixes._no_room(x["room"]) and fixes._no_room(room)))

def _has(x, f):
    """whether the lesson row x (None: there is none) already has what the room or rain fix f gives it: its room, or its list of wet-weather rooms"""
    return _has_room(x, f["room"]) if f["kind"] == "room" else x is not None and _split_list(x.get("rain")) == list(f["rain"])

def _room_all(m, spec, days, pool, f):
    """a room fix for every lesson id of the row's key that has a row of the fix's group and is not in that room yet (on the timetable and in the pool; "That changes
    nothing." when none is left), in ascending id order, each judged
    on the timetable the earlier ones leave and all kept with one batch id (so one undo takes them back), or none. It is never forced: any "no" and every
    "na" refuses the whole with its sentence, whatever force and why the request had (the person was asked about one lesson only). Called under the lock. Returns info()."""
    rows = [y for y in m["lessons"] + pool if y["id"] == f["id"]]
    if not rows: raise ValueError(NOT_FOUND_LESSON)
    x = next((y for y in rows if y["group"] == f["group"]), None)
    if x is None: raise ValueError(f"There is no row of {f['group']} in that lesson.")
    k = fixes._row_key(x); rows = [y for y in fixes.rows_of_key(m["lessons"] + pool, k) if y["group"] == f["group"]]
    ids = sorted({y["id"] for y in rows if not _has_room(y, f["room"])})   # the lessons already in that room are left as they are
    if not ids: raise ValueError(NOTHING)
    lessons, pl, texts, fl = copy.deepcopy(m["lessons"]), copy.deepcopy(pool), [], []
    for i in ids:
        one = dict(kind="room", id=i, group=f["group"], room=f["room"]); j = fixes.judge(dict(m, lessons=lessons), spec, days, one, pool=pl)
        if j["state"] in ("na", "no"): raise ValueError(j["why"])
        texts.append(fixes.apply_one(lessons, one, spec, days, pool=pl)); fl.append(one)
    batch, at = secrets.token_hex(4), store.now(); meta = store.read_json(_p("meta.json"), {})
    store.write_json(_p("meta.json"), dict(meta, fixes=(meta.get("fixes") or []) + [dict(g, at=at, text=t, batch=batch) for g, t in zip(fl, texts)]))
    return info()

ROOMS_MAX = 500
ROOMS_ROUNDS = 10   # at most this many rounds of the Rooms list's judging refuse changes (each costs a judgement of every change not held); a chain settles in about two
NOTHING_TO_CHANGE = "There is nothing to change."

def _rooms_judge(m, spec, days, pool, fl, save=False):
    """the Rooms list's changes (whole fixes, fl): room changes and wet-weather changes (rain), judged together, so lessons at one time can trade rooms and
    wet-weather rooms in one Save, on copies of the draft's lessons and pool. A waiting change is keyed (id, group, kind): a row may have a room change and a
    wet-weather change waiting. same: the changes to what the row has on the draft (its room; its list of wet-weather rooms). A round starts from the draft with
    every placed row that has a room change not held (nor same) taken out of the index of rooms only (its room stays, so step 6's rules still read the room it
    has, and their before is the lesson in its saved rooms: a breach the lesson had already is not new), and every one with a wet-weather change not held taken
    out of the index of wet-weather rooms. The round judges the changes not held in the order sent, each on the timetable the earlier ones leave, and puts each
    one made in: its row in its new room, or with its new wet-weather rooms; when it refuses any, they are held, and so is each change it made where a held row
    stays then (a room for one; a wet-weather use shares a single room with nothing), and so on (such a change would be refused in the next round: so a chain of
    changes blocked at its end is held at once, not a link a round), and a new round starts. The last round's made ones are made; then the held ones are
    judged again in the order sent on the timetable it left (held rows in their own rooms and wet-weather rooms), each one made put in, and the pass is repeated
    until it makes nothing. The rest are refused with the final pass's sentence, true of the timetable the Save leaves. A change whose row has it by then (a
    row changed twice) is left out too. After ROOMS_ROUNDS rounds that refuse (a last resort), every change is held, so the last passes judge them one by one
    from the draft as it is. "na" refuses the whole request: ValueError(sentence). Each refused one also says what is in the way on that timetable
    (fixes.room_said: changes made put in, held rows in their own rooms, the lesson's own other rows as the judge counts them) when its sentence is that its
    room (or an entry of its wet-weather rooms) is in use: said and then (a wet-weather change: "If it goes here anyway, on a wet day both are in {entry}.", unless
    the lesson in the way was moved there by a change waiting in this list: then room_said's fixes.MOVED_THEN, as for a room change);
    else said is why and then is "". why is never changed (a forced fix is checked against it). When said names another lesson that is there as a wet-weather
    use (not in the room), the refused one also has wet, that row's way out (fixes.way_out on that timetable: its id, group, list, the entry in the way, at, and
    the rooms free for that entry). A row's wet-weather change into a room its own room change in the list sends it to is refused as into its own room,
    whether that room change is made and whatever the order sent.
    save: the made ones are being written by this call, so no holder is told as moved there by a change still waiting in the list.
    -> (made: in the order put in, refused: [dict(i, why, said, then, and wet when there is one)], same, lessons, pool, mf: the fixes made, texts)"""
    row = lambda f: (f["id"], f["group"]); key = lambda f: (f["id"], f["group"], f["kind"]); wet = lambda f: f["kind"] == "rain"
    depts = lambda memo: {k: v for k, v in memo.items() if k[0] == "depts"}
    def rows_of(lessons, pl):   # (id, group) -> the first such row, on the timetable or waiting (as apply_one finds it)
        got = {}
        for y in lessons + pl: got.setdefault(row(y), y)
        return got
    saved = rows_of(m["lessons"], pool); same = [i for i, f in enumerate(fl) if _has(saved[row(f)], f)]; skip = set(same)
    by_id = {}   # each lesson's rows as saved: the rules' before for a lesson some of whose rows have moved
    for y in m["lessons"]: by_id.setdefault(y["id"], []).append(y)
    todo, held, st, rounds, cap = [i for i in range(len(fl)) if i not in skip], set(), {}, 0, m["room_cap"]
    targets = {}   # (id, group) -> the rooms its waiting room changes send it to: a wet-weather change of the row into one is refused, in either order
    for f in fl:
        if f["kind"] == "room" and not fixes._no_room(f["room"]):
            try: targets.setdefault(row(f), []).append(fixes._room(f["room"], spec))
            except ValueError: pass   # not on step 1: its own judgement refuses the whole request
    def put(i):   # the change made on the copies, its row in its new room (or with its new wet-weather rooms) in the index, and what was worked out for the rules dropped (as for one change)
        f = fl[i]; x = st["rows"][row(f)]; was = x["rain"] if wet(f) else x["room"]; st["texts"].append(fixes.apply_one(st["lessons"], f, spec, days, pool=st["pool"])); st["made"].append(i); st["mf"].append(f)
        if row(f) in st["placed"]:
            if wet(f): st["ctx"]["busy"].rerain(x, was)   # no rule reads wet-weather rooms: what was worked out stays
            else: st["ctx"]["busy"].reroom(x, was); st["out"].discard(row(f)); st["ctx"]["memo"] = depts(st["ctx"]["memo"])
    def outs(f, x):   # the id()s of the lesson's other rows out of the index of rooms (x is the row the change f changes)
        return {id(y) for y in st["ctx"]["busy"].ids.get(f["id"], ()) if y is not x and row(y) in st["out"] and st["rows"][row(y)] is y}
    def judged(i):
        """the judgement of change i on the copies. The lesson's other rows that are out of the index are out of their rooms for the room count only (a band's
        two rows can trade rooms); the rules read every row's room as it is now, against the lesson's saved rows. Out is the row itself (st["rows"] of a key
        out), never another row of the same group: a group code used twice in a lesson has only its first row out"""
        f, ctx = fl[i], st["ctx"]; x = st["rows"][row(f)]
        j = fixes.judge(st["cur"], spec, days, f, ctx, pool=st["pool"], saved=by_id, out=outs(f, x))
        if j["state"] == "na": raise ValueError(j["why"])
        if wet(f) and row(f) in st["placed"] and (to := targets.get(row(f))):   # the row's waiting rooms count as its own room, made or not, whatever the order sent
            why = ctx["busy"].rain_why(x, fixes._rain(f["rain"], spec), {s for r in to for s in ctx["busy"].rooms(r)})
            if why: j = dict(state="no", why=why, must=[], prefer=[])
        return j
    def again(i): return _has(st["rows"][row(fl[i])], fl[i])   # given it by an earlier change of its row (in the index again then)
    def cells(x, kind, at):   # where the row x stands with its room (kind "room", at a room) or its wet-weather rooms (kind "rain", at a list): (single room, day, period)
        rooms = [at] if kind == "room" else at
        return [(s, x["d"], q) for r in rooms if not fixes._no_room(r) for s in st["ctx"]["busy"].rooms(r) for q in range(x["p"], x["p"] + x["n"])]
    def hold_blocked():
        """after a round that refused: each change it made into a cell where a held row stays (every change of that kind of that row held) is held too, and
        its own row then stays where it was, which may block another made one, and so on. Two room uses block each other in a room for one only (a row that
        stays in it refuses any other then); a wet-weather use blocks any other use of its single rooms, but a row's own wet-weather rooms never block its
        room (the judge sets them aside)"""
        into = collections.defaultdict(list)   # a cell -> the changes made this round into it
        for i in st["made"]:
            if row(fl[i]) in st["placed"]:
                for c in cells(saved[row(fl[i])], fl[i]["kind"], fl[i]["rain"] if wet(fl[i]) else fl[i]["room"]): into[c].append(i)
        moving = collections.Counter(key(fl[i]) for i in todo if i not in held)   # a change key -> its changes not held: the row's room (or wet-weather rooms) moves in the next round while any is
        def stays(k):
            x = saved[k[:2]]
            return [(c, k) for c in cells(x, k[2], _split_list(x.get("rain")) if k[2] == "rain" else x["room"])] if k[:2] in st["placed"] and not moving[k] else []
        def blocks(i, c, k0):   # whether change i, made into cell c, is blocked by the row of key k0 staying there
            k = key(fl[i])
            if k == k0: return False
            if wet(fl[i]) or k0[2] == "rain": return not (k0[2] == "rain" and not wet(fl[i]) and k[:2] == k0[:2])
            return cap.get(c[0], 1) == 1
        stack = [x for k in {key(fl[i]) for i in held} for x in stays(k)]
        while stack:
            c, k0 = stack.pop()
            for i in into.get(c, ()):
                if i in held or not blocks(i, c, k0): continue
                held.add(i); moving[key(fl[i])] -= 1; stack += stays(key(fl[i]))
    def uses(x, kind):   # whether the row x stands anywhere with its room or its wet-weather rooms
        return not fixes._no_room(x["room"]) if kind == "room" else any(h != "TBC" for h in _split_list(x.get("rain")))
    while True:   # a round
        lessons, pl = copy.deepcopy(m["lessons"]), copy.deepcopy(pool); cur = dict(m, lessons=lessons); ctx = fixes._ctx(cur); rows = rows_of(lessons, pl)
        st.update(lessons=lessons, pool=pl, cur=cur, ctx=ctx, rows=rows, placed={row(y) for y in lessons}, made=[], mf=[], texts=[], out=set())
        live = [i for i in todo if i not in held]; taken = {key(fl[i]) for i in live if row(fl[i]) in st["placed"]}
        for k in taken:   # out of the index only: its room (or wet-weather rooms) stays on the row
            if k[2] == "rain": ctx["busy"].unrain(rows[k[:2]])
            else: ctx["busy"].unroom(rows[k[:2]]); st["out"].add(k[:2])
        no, left = [], []
        for i in live:
            if again(i): left.append(i)
            elif judged(i)["state"] == "no": no.append(i)
            else: put(i)
        if not no: same += left; break
        held |= set(no); hold_blocked(); back = taken - {key(fl[i]) for i in todo if i not in held}   # rows in their rooms (or wet-weather rooms) again in a new round
        if not any(uses(saved[k[:2]], k[2]) or uses(rows[k[:2]], k[2]) for k in back): same += left; break   # they stand nowhere (nor do they now): a new round would judge the rest as this one did
        rounds += 1
        if rounds >= ROOMS_ROUNDS: held = set(todo)   # a last resort: every change waits for the last passes, judged one by one from the draft as it is
    why, more = {}, True
    while more:   # the last pass, repeated until it makes nothing
        more = False
        for i in sorted(held):
            if again(i): held.discard(i); same.append(i); continue
            j = judged(i)
            if j["state"] == "no": why[i] = j["why"]
            else: put(i); held.discard(i); more = True
    moved, stays = set() if save else {key(fl[j]) for j in st["made"]}, {key(fl[j]) for j in held}   # saved: the made ones are written, not waiting
    def told(i):   # dict(i, why, said, then, and wet when said names a lesson there as a wet-weather use): what is in the way on the timetable the Save leaves, for a room in use; else the sentence itself
        f = fl[i]; x = st["rows"][row(f)]; b = st["ctx"]["busy"]; rest = stays - {key(f)}
        gone = outs(f, x); others = [y for y in b.ids.get(f["id"], ()) if y is not x]; seen = {}
        own = [y for y in others if id(y) not in gone and not fixes._no_room(y["room"])]   # the lesson's other rows in their rooms, each on its single rooms (as judge counts them)
        if wet(f):   # the entry in use, as a wet-weather use: its lesson's other rows are named when nothing else is in the way; its own room and an entry twice name nothing
            h = want = next((h for h in fixes._rain(f["rain"], spec) if why[i] == f"{h} is in use then."), None)
            got = fixes.room_said(b, h, x["d"], x["p"], x["n"], ignore={f["id"]}, moved=moved, stays=rest, own=own, own_wet=others, wet=True, seen=seen) if h else None
            said, then = (got[0], got[1] if got[1] == fixes.MOVED_THEN else f"If it goes here anyway, on a wet day both are in {h}.") if got else (why[i], "")   # a holder moved there by a change waiting in the list: alone it is free, so that is what happens
        else:
            want = f["room"]
            got = fixes.room_said(b, want, x["d"], x["p"], x["n"], ignore={f["id"]}, moved=moved, stays=rest, own=own, own_wet=others, seen=seen) if why[i] == f"{want} is in use then." else None
            said, then = got or (why[i], "")
        way = fixes.way_out(b, spec, *seen["wet"], want) if "wet" in seen else None   # the lesson in the way is there as a wet-weather use: the rooms it could have instead
        return dict(i=i, why=why[i], said=said, then=then, **({"wet": way} if way else {}))
    return st["made"], [told(i) for i in sorted(held)], sorted(same), st["lessons"], st["pool"], st["mf"], st["texts"]

def _change(x):
    """one change of the Rooms list as the page posted it, a whole fix: dict(id, group, room) a room change, dict(id, group, rain) a wet-weather change (not both)"""
    if not isinstance(x, dict): return _whole(x)
    if "rain" in x and "room" in x: raise ValueError("The fix is not complete.")
    if "rain" in x: return _whole(dict(kind="rain", id=x.get("id"), group=x.get("group"), rain=x.get("rain")))
    return _whole(dict(kind="room", id=x.get("id"), group=x.get("group"), room=x.get("room")))

def rooms(changes, stamp=None, save=False):
    """many room and wet-weather changes at once (the Rooms list), each for one row (a lesson id and a group of it, on the timetable or waiting in Not placed), judged
    together (_rooms_judge: so two lessons at one time can trade rooms, or a room and a wet-weather room). changes: [dict(id, group, room) or dict(id, group, rain)],
    rain the row's whole new list of wet-weather rooms ([] none). A change to what the row has is left out (same); one judged "no" is refused with the judge's
    sentence (refused); one judged "ok" or "prefer" is made. "na" (a room not on step 1, a lesson that cannot take it) refuses the whole request with ValueError(sentence), as does a list
    that is empty, longer than ROOMS_MAX, a lesson or group that is not there, or a stamp that is not the draft's now. Never forced. save: the made ones are written as one batch
    (one undo takes them back), none when none was made; without save nothing is written. -> dict(made, refused: [dict(i, why, said, then, wet when the lesson
    in the way is there as a wet-weather use)], same: indexes into changes), with info() added when save. said and then (see _rooms_judge) say what is in the
    way and what happens if it goes there anyway; wet = dict(id, group, rain, at, free) is that row's way out; why stays the judge's sentence"""
    with _lock:
        m, rec, fx = _now(); _moved(stamp, rec); spec, days, pool = m["checked_setup"], m["days"], fx["pool"]
        if not isinstance(changes, list) or not changes: raise ValueError(NOTHING_TO_CHANGE)
        if len(changes) > ROOMS_MAX: raise ValueError(f"At most {ROOMS_MAX} room changes can wait at once. Save the ones waiting first.")
        fl = [_change(x) for x in changes]
        for f in fl:
            rows = [y for y in m["lessons"] + pool if y["id"] == f["id"]]
            if not rows: raise ValueError(NOT_FOUND_LESSON)
            if not any(y["group"] == f["group"] for y in rows): raise ValueError(f"There is no row of {f['group']} in that lesson.")
        made, refused, same, _, _, mf, texts = _rooms_judge(m, spec, days, pool, fl, save)
        out = dict(made=made, refused=refused, same=same)
        if not (save and made): return dict(out, **info()) if save else out
        batch, at = secrets.token_hex(4), store.now(); meta = store.read_json(_p("meta.json"), {})
        store.write_json(_p("meta.json"), dict(meta, fixes=(meta.get("fixes") or []) + [dict(g, at=at, text=t, batch=batch) for g, t in zip(mf, texts)]))
        return dict(out, **info())

def _fixes_of(moves, m, spec, days):
    """a list of one or two fixes as the page posted them, each whole (an add with no room gets the one that fits on the timetable the earlier fixes leave), or ValueError(sentence)"""
    if not isinstance(moves, list) or not 1 <= len(moves) <= 2: raise ValueError("Send one or two fixes.")
    out = []
    for f in map(_whole, moves):   # never forcing, and never a lesson that is not placed: a batch makes only clean changes
        if f["kind"] in ("lift", "place", "note"): raise ValueError("This kind of fix is not known.")
        if f["kind"] == "add":
            _length(f["n"], m)
            if not f["room"]: f["room"] = fixes.add_room(dict(m, lessons=helper.chain(m, spec, days, out)["lessons"]), spec, f["key"], f["d"], f["p"], f["n"]) if isinstance(f["d"], int) and isinstance(f["p"], int) else ""
        out.append(f)
    return out

def fix_many(moves, stamp=None):
    """make one or two fixes together: each judged on the timetable the earlier ones leave, all kept (with one batch id) or none. stamp: as for fix. Returns info()."""
    with _lock:   # from the judgement to the write, as fix does
        m, rec, fx = _now(); _moved(stamp, rec); spec, days = m["checked_setup"], m["days"]; fl = _fixes_of(moves, m, spec, days)   # one setup record, as fix
        c = helper.chain(m, spec, days, fl)
        if c["state"] in ("no", "na"): raise ValueError(c["why"])
        if len(c["texts"]) != len(fl): raise ValueError("That fix could not be made. Check the list again.")
        batch, at = secrets.token_hex(4), store.now(); meta = store.read_json(_p("meta.json"), {})
        store.write_json(_p("meta.json"), dict(meta, fixes=(meta.get("fixes") or []) + [dict(f, at=at, text=t, batch=batch) for f, t in zip(fl, c["texts"])]))
        return info()

def _day_lunch(m, c, d):
    """(first period, how many) of the lunch in class c's level's day d, or None when that day has none"""
    row = (m["grid"].get(m["class_ix"][c]["level"]) or [])
    g = re.search("U+", row[d]) if d < len(row) else None
    return (g.start(), len(g.group())) if g else None

def _days_fixes(m, body):
    """the fixes of one "Change some days" request on the draft as it is -> (fixes, left: the lessons left where they are, each a sentence saying why).
    body: classes, days (day indexes), lunch ("" leave it, "off" none on those days, "on" back), shift ("" none, "lunch" the lessons after lunch
    move up into its place, "from" the lessons starting at period p or later move by n periods, earlier when n is below 0), note (put on each
    class's first lesson of what moved, or from the lunch on when nothing moves). A lesson shared with a class not chosen is left as it is"""
    if not isinstance(body, dict): raise ValueError("The change is not complete.")
    whole = lambda v: isinstance(v, int) and not isinstance(v, bool)
    cs, dd = body.get("classes"), body.get("days"); lunch, shift, note = body.get("lunch") or "", body.get("shift") or "", _note(body.get("note"))
    if not isinstance(cs, list) or not cs or not all(isinstance(c, str) and c in m["class_ix"] for c in cs): raise ValueError("Choose the classes.")
    if not isinstance(dd, list) or not dd or not all(whole(d) and 0 <= d < len(m["days"]) for d in dd): raise ValueError("Choose the days.")
    if lunch not in ("", "off", "on") or shift not in ("", "lunch", "from"): raise ValueError("The change is not complete.")
    if lunch == "on" and shift == "lunch": raise ValueError("Lessons cannot move into a lunch that is put back.")
    cs = [c for c in m["class_ix"] if c in cs]; dd = sorted(set(dd)); days = m["days"]; off = m.get("no_lunch") or {}; out, left = [], []
    at = {(c, d): _day_lunch(m, c, d) for c in cs for d in dd}
    if (lunch or shift == "lunch") and not any(at.values()): raise ValueError("Those classes have no lunch on those days.")
    if lunch:
        todo = {(c, d) for (c, d), v in at.items() if v and (d in off.get(c, ())) == (lunch == "on")}
        by = {}
        for c in cs: by.setdefault(tuple(d for d in dd if (c, d) in todo), []).append(c)   # classes with the same days: one change
        out += [dict(kind="lunch", classes=v, days=list(k), on=lunch == "on") for k, v in by.items() if k]
    if shift == "from":
        p, n = body.get("p"), body.get("n")
        if not whole(p) or not 0 <= p < m["NP"] or not whole(n) or not n or abs(n) >= m["NP"]: raise ValueError("Say from which period, and by how many periods.")
    rows, by_day = {}, {}
    for x in m["lessons"]: rows.setdefault(x["id"], []).append(x)
    span = {i: (r[0]["d"], r[0]["p"], r[0]["n"], set(c for x in r for c in x["classes"])) for i, r in rows.items()}
    for i, (d, p0, n0, cl) in span.items():
        for c in cl: by_day.setdefault((c, d), []).append(i)
    delta, start = {}, {}   # (class, day) -> how far its lessons move, and the first period that moves
    for (c, d), v in at.items():
        if shift == "from": start[c, d], delta[c, d] = body["p"], body["n"]
        elif shift == "lunch" and v:
            hit = [i for i in by_day.get((c, d), []) if span[i][1] < v[0] + v[1] and v[0] < span[i][1] + span[i][2]]
            if hit: left.append(f"{c} on {days[d]}: {fixes.named(rows[hit[0]])} is already in the lunch time, so its lessons stay where they are."); continue
            start[c, d], delta[c, d] = v[0] + v[1], -v[1]
    now, moved, chosen = {}, set(), set(cs)   # now: a lesson -> its period after the shift
    others = lambda cl: ", ".join(sorted(cl - chosen))
    for i in sorted(rows, key=lambda i: span[i][:2] + (i,)):
        d, p0, n0, cl = span[i]; now[i] = p0; mine = [c for c in cl & chosen if (c, d) in delta]
        ways = {delta[c, d] if p0 >= start[c, d] else 0 for c in mine} | ({0} if len(mine) < len(cl & chosen) and mine else set())
        if not ways or ways == {0}: continue
        name = f"{fixes.named(rows[i])} on {days[d]} period {p0}"
        if cl - chosen: left.append(f"{name} stays: it is shared with {others(cl)}. Choose {others(cl)} too to move it."); continue
        if len(ways) > 1: left.append(f"{name} stays: its classes would move it to different times."); continue
        q = p0 + ways.pop()
        if q < 0 or q + n0 > m["NP"]: left.append(f"{name} stays: it would be outside the day."); continue
        now[i] = q; moved.add(i); out.append(dict(kind="move", id=i, d=d, p=q))
    if note:
        ids = set()
        for (c, d), v in at.items():
            s = start[c, d] + delta[c, d] if (c, d) in delta else v[0] if v and not shift else None
            got = [i for i in by_day.get((c, d), []) if s is not None and now[i] + span[i][2] > s and (not shift or i in moved)]
            first = min((now[i] for i in got), default=None)
            for i in got:
                if now[i] != first: continue
                cl = span[i][3]
                if cl - chosen: left.append(f"{fixes.named(rows[i])} on {days[d]} has no note: it is shared with {others(cl)}.")
                elif any((x.get("note") or "") != note for x in rows[i]): ids.add(i)
        out += [dict(kind="note", id=i, note=note) for i in sorted(ids)]
    return out, list(dict.fromkeys(left))

def change_days(body, stamp=None, save=False, anyway=False):
    """one "Change some days" request (see _days_fixes), judged as a whole: the draft is worked out with it and its critical mistakes are set beside those
    of the draft now -> dict(texts, left, clashes: the new mistakes, state). save: made as one batch (one undo takes all of it back), refused with
    ValueError when it brings mistakes and anyway is not True; info() is added. Without save nothing is written"""
    with _lock:
        m, rec, fx = _now(); _moved(stamp, rec); fl, left = _days_fixes(m, body)
        if not fl: raise ValueError(" ".join([NOTHING] + left))
        meta = store.read_json(_p("meta.json"), {}); old = meta.get("fixes") or []
        m2, _, fx2 = _model_of(paths(), dict(meta, fixes=old + fl), rec); texts = fx2["texts"][len(fx["texts"]):]
        if len(texts) != len(fl): raise ValueError("That change could not be made. Check the list again.")
        crit = lambda model, f: [w["text"] for w in listed(model, f)["warnings"] if w.get("crit")]
        had = collections.Counter(crit(m, fx)); clashes = list(dict.fromkeys((collections.Counter(crit(m2, fx2)) - had).elements()))
        out = dict(texts=texts, left=left, clashes=clashes)
        if not save: return out
        if clashes and anyway is not True: raise ValueError(f"It brings {'a mistake' if len(clashes) == 1 else f'{len(clashes)} mistakes'} to settle. Look at the list again.")
        batch, at = secrets.token_hex(4), store.now()
        store.write_json(_p("meta.json"), dict(meta, fixes=old + [dict(f, at=at, text=t, batch=batch) for f, t in zip(fl, texts)]))
        return dict(out, **info())

def decisions_now():
    """the draft's answers (decisions.json) as they are on disk, {} when there is no draft; reads only"""
    with _lock: return (store.read_json(_p("decisions.json"), {}) or {}) if exists() else {}

def refit_apply(steps, stamp, keep_name, by):
    """make a re-fit's list: the fixes the server holds (steps), judged together with helper.chain on the draft as it is now, and made as one batch, or none. stamp: the draft's
    when the list was made (ValueError(MOVED) when it is not the draft's now, looked at again after the judging, for the setup may be saved meanwhile). A list the judge refuses (an
    answer that is not ok, or prefer for more than an allowance line) or that is not all made is refused with the judge's sentence, and then nothing is written and no version kept.
    Otherwise, in this order: the draft is kept as a version of kind refit (None when this very draft is kept already; keep_name names it); the "met" answers of the typed rules the list
    makes one check again are taken out of decisions.json (a "met" answer does not come back with Undo); and last every fix is written to meta.json at once with one batch id (so one Undo
    takes them back). So a write that fails leaves a rule open again, never a fix made and a rule wrongly met. Nothing is raised once meta.json is written.
    -> dict(kept, texts, typed: those rules' numbers, sorted)"""
    import refit, versions
    with _lock:
        m, rec, fx = _now(); _moved(stamp, rec); spec, days = m["checked_setup"], m["days"]
        if not isinstance(steps, list) or not steps: raise ValueError("There is nothing to apply.")
        fl = [_whole(f) for f in steps]; c = helper.chain(m, spec, days, fl)
        bad = refit._refusal(c)
        if bad: raise ValueError(bad[1])
        if len(c["texts"]) != len(fl): raise ValueError("That fix could not be made. Check the list again.")
        _moved(stamp, store.setup_record())   # the setup may have been saved while the list was judged
        typed_ = refit.rechecked(m, spec, c["lessons"], c["touched"], c["was"], fl)   # worked out on the model before the steps, with the lessons waiting in Not placed
        kept = versions.keep("refit", by, name=keep_name)
        asked = lambda k: (g := re.fullmatch(r"typed:(\d+):again(#\d+)?", k)) and int(g[1]) in typed_
        d = store.read_json(_p("decisions.json"), {}) or {}; left = {k: v for k, v in d.items() if not (asked(k) and isinstance(v, dict) and v.get("answer") == "met")}
        if left != d: store.write_json(_p("decisions.json"), left)
        batch, at = secrets.token_hex(4), store.now(); meta = store.read_json(_p("meta.json"), {})
        store.write_json(_p("meta.json"), dict(meta, fixes=(meta.get("fixes") or []) + [dict(f, at=at, text=t, batch=batch) for f, t in zip(fl, c["texts"])]))
        return dict(kept=kept, texts=list(c["texts"]), typed=typed_)

def suggest(key):
    """ways to settle the warning with that key, as the draft is now -> helper.suggest's dict(suggestions, none, blocked)"""
    m, rec, fx = _now(); w = next((w for w in _build(m, rec, fx)["warnings"] if w["key"] == key), None)
    if not w: raise ValueError("That warning is no longer on the list.")
    return helper.suggest(m, m["checked_setup"], m["days"], w)

def _one(m, spec, days, pool, f):
    """one fix of any kind the board makes, judged with the pool and applied to copies, however it is judged -> dict(state, why, texts, lessons, was, touched); a fix judged na changes nothing"""
    if f["kind"] == "add":
        _length(f["n"], m)
        if not f["room"]: f["room"] = fixes.add_room(m, spec, f["key"], f["d"], f["p"], f["n"]) if isinstance(f["d"], int) and isinstance(f["p"], int) else ""
    j = fixes.judge(m, spec, days, f, pool=pool); L, was, touched = copy.deepcopy(m["lessons"]), [], set()
    if j["state"] == "na": return dict(state="na", why=j["why"], texts=[], lessons=L, was=was, touched=touched)
    text = fixes.apply_one(L, f, spec, days, touched=touched, was=was, pool=copy.deepcopy(pool))
    return dict(state=j["state"], why=j["why"], texts=[text], lessons=L, was=was, touched=touched)

def preview(moves, many=False):
    """what the fixes would do, written nowhere -> dict(state, why, texts, classes, gone). classes: the week of every class a changed lesson is of, before or
    after, as grid gives it, each lesson with mark (moved, changed, new or '') and, when moved, was = dict(d, p); gone: the lessons deleted. One fix may be of any
    kind the board makes (a place and a trade too) and is judged with the pool; when it is judged no the timetable still shows it made, and when na nothing is changed.
    Two fixes (never a place or a lift): a list that is refused shows the timetable up to the fix refused.
    many (a re-fit's list, which the server itself holds): a list of any length, each fix cut with _whole as it is (never forced, the rooms as listed) and judged with helper.chain."""
    m, rec, fx = _now(); spec, days = m["checked_setup"], m["days"]
    if not many and isinstance(moves, list) and len(moves) == 1: c = _one(m, spec, days, fx["pool"], _whole(moves[0]))
    else:
        fl = [_whole(f) for f in moves] if many else _fixes_of(moves, m, spec, days); c = helper.chain(m, spec, days, fl)
        if c["state"] in ("no", "na"): c = dict(helper.chain(m, spec, days, fl[:len(c["steps"]) - 1]), state=c["state"], why=c["why"])
    L, was, touched = c["lessons"], c["was"], c["touched"]; first, last = {}, {}
    for x in was: first.setdefault((x["id"], x["group"]), x); last[(x["id"], x["group"])] = x
    names = {n for x in was for n in x["classes"]} | {n for x in L if x["id"] in touched for n in x["classes"]}
    def mark(x):
        w = first.get((x["id"], x["group"]))   # a row is judged by its own row as it was; a sibling row of a changed lesson that was not changed has none
        if x["id"] not in touched: return dict(mark="")
        if w is None: return dict(mark="" if any(k[0] == x["id"] for k in first) else "new")
        if (x["d"], x["p"]) != (w["d"], w["p"]): return dict(mark="moved", was=dict(d=w["d"], p=w["p"]))
        return dict(mark="changed" if x["teachers"] != w["teachers"] or x["room"] != w["room"] or x.get("rain") != w.get("rain") else "")
    marks, mi, out = {(x["id"], x["group"]): mark(x) for x in L}, dict(m, lessons=L), []
    for n in (c_["name"] for c_ in m["classes"] if c_["name"] in names):
        g = _payload(mi, "class", n, short=False); g["lessons"] = [dict(r, **marks[(r["id"], r["group"])]) for r in g["lessons"]]; out.append(g)
    now = {(x["id"], x["group"]) for x in L}
    return dict(state=c["state"], why=c["why"], texts=c["texts"], classes=out,
                gone=[dict(cls=n, what=fixes.what(x), d=x["d"], p=x["p"]) for k, x in last.items() if k not in now for n in x["classes"]])

def _pick_ok(p): return isinstance(p, dict) and len(p) <= 10 and all(isinstance(k, str) and isinstance(v, str) and len(k) <= 250 and len(v) <= 250 for k, v in p.items())

def ask(words, pick=None, ask=None):
    """the typed request answered on the draft as it is now -> dict(ok=False, error) or dict(ok=True, ask, **typed.answer). Without ask the words are read by the
    model (typed.read, outside every lock: it can take up to about 25 seconds); with ask (sent back with pick to settle a choice) the model is not called again. Nothing is kept."""
    if not exists(): raise NoDraft("There is no draft.")
    if ask is None:
        r = typed.read(words)
        if not r["ok"]: return r
        ask = r["ask"]
    elif not typed.check(ask): return dict(ok=False, error=typed.FAILED)
    m, rec, fx = _now()
    return dict(ok=True, ask=ask, **typed.answer(m, m["checked_setup"], m["days"], ask, pick if _pick_ok(pick) else None))

def last_fix_text():
    """the text of the newest fix on the draft, or None when there is none"""
    fl = (store.read_json(_p("meta.json"), {}) or {}).get("fixes") or [] if exists() else []
    return fl[-1].get("text") if fl else None

def last_batch():
    """the newest fix and the fixes made together with it (the same batch), oldest first, as stored"""
    fl = (store.read_json(_p("meta.json"), {}) or {}).get("fixes") or [] if exists() else []
    if not fl: return []
    b = fl[-1].get("batch"); out = [fl[-1]]
    for f in reversed(fl[:-1]):
        if not b or f.get("batch") != b: break
        out.append(f)
    return out[::-1]

def last_batch_texts():
    """the texts of the newest fix and the fixes made together with it, oldest first"""
    return [f.get("text") for f in last_batch()]

def rooms_said(kinds):
    """how many room changes and wet-weather room changes (kinds: the fixes' kinds) a Save of the Rooms list made, as the history line says them:
    "3 room changes", "1 wet-weather room change", "3 room changes and 1 wet-weather room change" (room changes only: as it always said)"""
    nw = sum(k == "rain" for k in kinds); nr = len(kinds) - nw
    part = lambda n, what: f"{n} {what}{'' if n == 1 else 's'}"
    return " and ".join(([part(nr, "room change")] if nr else []) + ([part(nw, "wet-weather room change")] if nw else []))

def undo():
    """drop the last fix, and the fixes made together with it (the same batch). Returns info()."""
    with _lock:
        if not exists(): raise NoDraft("There is no draft.")
        meta = store.read_json(_p("meta.json"), {}); fl = list(meta.get("fixes") or [])
        if not fl: raise ValueError("There is nothing to undo.")
        b = fl.pop().get("batch")
        while b and fl and fl[-1].get("batch") == b: fl.pop()
        store.write_json(_p("meta.json"), dict(meta, fixes=fl, published_fixes=min(meta.get("published_fixes", 0), len(fl))))
        return info()

def database(path, folder=None):
    """the draft with its fixes as a timetable database at path, its setup labelled with the setup's version now (on a copy:
    the cached model is shared). NotPlaced while a lesson waits in Not placed."""
    m, rec, fx = model_in(folder) if folder else _now()
    why = names_refusal(rec["spec"])
    if why: raise NamesTwice(why)
    if fx["pool"]: raise NotPlaced(_count(fx["pool"]))
    setup = dict(m["setup"]); setup["school"] = dict(setup.get("school") or {}, config_id=f"v{rec['v']}")
    write_db(m, path, spec=setup)
