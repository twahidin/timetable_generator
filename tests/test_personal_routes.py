"""Plain-assert tests for the Personal Time routes (propose, save as one change, remove): .venv/bin/python tests/test_personal_routes.py"""
import io, json, os, pickle, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AI_MODEL"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import app as A, draft, history, store, sync  # noqa: E402
import personal as PT  # noqa: E402
from ttgen.template import write_template  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def signed(code, role):
    c = A.app.test_client(); assert c.post("/login", data={"as": role, "code": code}).status_code == 302; return c

C = signed(CODES["COMMITTEE_CODE"], "committee")
HEAD = signed(CODES["HEADS_CODE"], "head")
TEACH = signed(CODES["TEACHER_CODE"], "teacher")

STALE = "The setup or the timetable changed since these hours were chosen. Choose again."
NONE = "There is no timetable yet. Upload one on step 8 first."

def workbook(rows):
    """a made-up Lessons workbook: rows = [dict(id, day, p, n, level, classes, subject, teachers)]"""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for r in rows:
        ws.append([r["id"], r["day"], r["p"], r["p"] + r["n"] - 1, r["n"], "", "", r["level"], "", ", ".join(r["classes"]), r["subject"], "Entire Class", ", ".join(r.get("teachers", [])), "", "", ""])
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()

def setup_bytes(spec):
    p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); return open(p, "rb").read()

assert C.put("/api/setup", json=A.sample("primary")).status_code == 200
SPEC = C.get("/api/setup").get_json()["spec"]
LEVEL = SPEC["classes"][0]["level"]; CLASS = next(x["class"] for x in SPEC["classes"] if x["level"] == LEVEL)
DAYS = list(SPEC["day_structure"][LEVEL].keys()); SUBJ = SPEC["subjects"][0]["subject"]
NAMES = [x["name"] for x in SPEC["teachers"]]; ADA, BEN = NAMES[0], NAMES[1]
RUN = PT.run_length(SPEC["school"])

def lesson(i, d, p, who, n=1): return dict(id=i, day=DAYS[d], p=p, n=n, level=LEVEL, classes=[CLASS], subject=SUBJ, teachers=[who])

def upload(rows):
    r = C.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()

def drop_draft():
    import shutil; shutil.rmtree(draft.DIR, ignore_errors=True); assert not draft.exists()

def publish_files(rows=None, at="15 Dec 2026, 16:02"):
    """what store.published() reads: the draft's model (its lessons replaced by rows, as the published model keeps them) and a meta.json"""
    m = draft.model_now()[0]; m = dict(m); m["lessons"] = rows if rows is not None else m["lessons"]
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(m, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(published_at=at, ok=True, school="Sample School", timetable="2027 Term 1"))
    store._cache.update(stamp=None, value=None)

def unpublish():
    import shutil; shutil.rmtree(store.PUB, ignore_errors=True); store._cache.update(stamp=None, value=None); assert store.published() is None

def setup_ops(ops):
    r = C.post("/api/setup/changes", json=dict(client="t", ops=ops, since=version())); assert r.status_code == 200 and not r.get_json().get("replaced"), r.get_json(); return r
def tid(name): return next(x["_id"] for x in store.setup_record()["spec"]["teachers"] if x["name"] == name)
def rows(): return [r for r in C.get("/api/setup").get_json()["spec"].get("staff_periods") or []]
def personal_rows(): return [r for r in rows() if PT.is_personal(r)]
def last_batch():
    """the history entries of the newest save that carries a personal sentence"""
    es = [e for e in history.read(limit=10 ** 6) if e.get("personal")]; return [e for e in es if e["batch"] == es[0]["batch"]]
def version(): return store.setup_record()["v"]
def choose(mode, c=None): return (c or C).post("/api/personal-time/choose", json=dict(mode=mode))
def save(mode, body, c=None): return (c or C).post("/api/personal-time/save", json=dict(mode=mode, client="t", **body))
def whole(mode="afresh"):
    r = choose(mode); assert r.status_code == 200, r.get_json(); return r.get_json()
def clear_personal():
    r = personal_rows()
    if r: setup_ops([["del", "staff_periods", x["_id"]] for x in r])
def lesson_cells(p, who):
    """(day name, period) the picks of `who` cover, from a proposal"""
    out = set()
    for x in p["picks"]:
        if x["teacher"] == who:
            a = PT._ctx(SPEC, [], DAYS)    # clock -> period 0-based
            [(h, m)] = [(int(s[:2]), int(s[3:])) for s in x["times"][:1]]; p0 = ((h * 60 + m) - a.st) // a.pl
            out |= {(x["day"], p0 + i) for i in range(RUN)}
    return out

def fresh():
    clear_personal(); drop_draft(); unpublish()

@t
def committee_only():
    AGAIN = {"error": "Please sign in again."}      # the app's own refusal of a right the session lacks
    for c in (HEAD, TEACH):
        for r in (c.get("/api/personal-time"), c.post("/api/personal-time/choose", json=dict(mode="afresh")), c.post("/api/personal-time/save", json=dict(mode="afresh", stamp="x", client="t"))):
            assert r.status_code == 401 and r.get_json() == AGAIN, (r.status_code, r.get_json())

@t
def no_timetable():
    fresh()
    r = choose("afresh"); assert r.status_code == 409 and r.get_json() == dict(error=NONE), r.get_json()
    r = save("afresh", dict(stamp="x")); assert r.status_code == 409 and r.get_json() == dict(error=NONE), r.get_json()
    g = C.get("/api/personal-time").get_json(); assert g["source"]["kind"] is None and g["clashes"] == [] and g["teachers"] == 0, g

def busy_all_but(who, day, p0):
    """lessons that keep `who` busy at every lesson period of every day but day `day`, periods p0..p0+RUN-1 (the school's lesson time reading the day string)"""
    out = []; i = 100; code = SPEC["day_structure"][LEVEL][DAYS[0]]
    for d in range(len(DAYS)):
        for p in range(len(code)):
            if code[p] == "L" and not (d == day and p0 <= p < p0 + RUN):
                out.append(lesson(i, d, p, who)); i += 1
    return out

def free_run(code, start=0):
    """the first period at or after start where RUN lesson periods follow"""
    return next(p for p in range(start, len(code)) if code[p:p + RUN] == "L" * RUN)

@t
def reads_the_draft_first():
    fresh(); code = SPEC["day_structure"][LEVEL][DAYS[0]]; p0 = free_run(code)
    upload(busy_all_but(ADA, 4, p0)); publish_files(rows=[])      # published has no lessons: only the draft keeps Ada away from every hour but one
    p = whole(); assert p["source"]["kind"] == "draft", p["source"]
    assert p["source"]["text"] == "the draft on step 8 (uploaded " + A.versions.when(draft.model_now()[2] and store.read_json(draft._p("meta.json"), {})["uploaded_at"]) + ")", p["source"]
    assert lesson_cells(p, ADA) == {(DAYS[4], p0 + i) for i in range(RUN)}, (lesson_cells(p, ADA), p0)

@t
def reads_published_without_a_draft():
    fresh(); code = SPEC["day_structure"][LEVEL][DAYS[0]]; p0 = free_run(code)
    upload([lesson(1, 0, 0, BEN)]); lessons = [dict(l) for l in draft.model_now()[0]["lessons"]]
    ada = [dict(lessons[0], id=l["id"], teachers=[ADA], **{k: l[k] for k in ("d", "p", "n")}) for l in [dict(id=100 + j, d=d, p=p, n=1) for j, (d, p) in enumerate((d, p) for d in range(len(DAYS)) for p in range(len(code)) if code[p] == "L" and not (d == 4 and p0 <= p < p0 + RUN))]]
    publish_files(rows=ada, at="15 Dec 2026, 16:02"); drop_draft()
    p = whole(); assert p["source"] == dict(kind="published", text="the published timetable (published 15 Dec 2026, 4.02 pm)"), p["source"]
    assert lesson_cells(p, ADA) == {(DAYS[4], p0 + i) for i in range(RUN)}
    assert choose("afresh").get_json()["unplaced"] == 0

@t
def some_dates_draft_is_skipped():
    fresh(); code = SPEC["day_structure"][LEVEL][DAYS[0]]; p0 = free_run(code)
    upload(busy_all_but(ADA, 4, p0)); publish_files(rows=[]); meta = store.read_json(draft._p("meta.json"), {})
    meta["purpose"] = dict(kind="temporary", name="Orientation"); store.write_json(draft._p("meta.json"), meta)
    p = whole(); assert p["source"]["kind"] == "published", p["source"]
    assert lesson_cells(p, ADA) != {(DAYS[4], p0 + i) for i in range(RUN)}     # the draft's lessons were not read
    unpublish(); r = choose("afresh"); assert r.status_code == 409 and r.get_json() == dict(error=NONE), "a draft for some dates alone is no timetable"

@t
def published_source_follows_renames():
    fresh(); code = SPEC["day_structure"][LEVEL][DAYS[0]]; p0 = free_run(code)
    upload([lesson(1, 0, 0, BEN)]); base = draft.model_now()[0]["lessons"][0]
    mine = [dict(base, id=100 + j, d=d, p=p, n=1, teachers=[ADA]) for j, (d, p) in enumerate((d, p) for d in range(len(DAYS)) for p in range(len(code)) if code[p] == "L" and not (d == 4 and p0 <= p < p0 + RUN))]
    publish_files(rows=mine); drop_draft()
    new = ADA + " Lee"; idx = tid(ADA)
    assert setup_ops([["set", "teachers", idx, "name", new], ["set", "teachers", idx, "earlier_names", [ADA]]]).status_code == 200
    try:
        p = whole(); assert p["source"]["kind"] == "published"
        assert lesson_cells(p, new) == {(DAYS[4], p0 + i) for i in range(RUN)}, lesson_cells(p, new)
        assert not any(x["teacher"] == ADA for x in p["picks"])
    finally: setup_ops([["set", "teachers", idx, "name", ADA], ["set", "teachers", idx, "earlier_names", []]])

def first_save():
    fresh(); upload([lesson(1, 0, 0, ADA)])
    p = whole(); n = len({x["teacher"] for x in p["picks"]}); assert n == len(NAMES) and p["none"] == [], p
    v0 = version(); r = save("afresh", dict(stamp=p["stamp"])); assert r.status_code == 200, r.get_json()
    return p, n, v0, r.get_json()

@t
def save_applies_one_change():
    p, n, v0, got = first_save()
    assert got["sentence"] == f"Gave {n} teachers Personal Time" and got["v"] == v0 + 1 == version(), (got, v0, version())
    pr = personal_rows(); assert sorted(x["teachers"][0] for x in pr) == sorted(NAMES) and len(pr) == n
    batch = last_batch()
    assert len(batch) == n and {e["personal"] for e in batch} == {got["sentence"]}, batch[:2]
    g = C.get("/api/personal-time").get_json()
    assert g["clashes"] == [] and g["teachers"] == n and g["together"] >= 1 and g["source"]["kind"] == "draft", g

@t
def stale_is_refused():
    fresh(); upload([lesson(1, 0, 0, ADA), lesson(2, 1, 0, BEN)]); p = whole(); idx = tid(NAMES[2])
    assert setup_ops([["set", "teachers", idx, "short", "Zed"]]).status_code == 200            # the setup moved on
    r = save("afresh", dict(stamp=p["stamp"])); assert r.status_code == 409 and r.get_json() == dict(error=STALE), r.get_json()
    assert personal_rows() == []
    p = whole(); r = C.post("/api/draft/fix", json=dict(kind="lift", id=2)); assert r.status_code == 200, r.get_json()    # a fix on step 8
    r = save("afresh", dict(stamp=p["stamp"])); assert r.status_code == 409 and r.get_json() == dict(error=STALE), r.get_json()
    assert personal_rows() == []
    r = save("afresh", dict(stamp="0" * 12)); assert r.status_code == 409 and r.get_json() == dict(error=STALE)
    p = whole(); assert save("afresh", dict(stamp=p["stamp"])).status_code == 200           # chosen again, it saves

@t
def a_fix_landing_between_read_and_apply_is_refused():
    fresh(); upload([lesson(1, 0, 0, ADA), lesson(2, 1, 0, BEN)]); p = whole(); real = store.apply_changes; v0 = version()
    def late(*a, **k):
        draft.fix(dict(kind="lift", id=2))             # a step 8 fix lands after the route read the draft, before the change is applied
        return real(*a, **k)
    store.apply_changes = late
    try: r = save("afresh", dict(stamp=p["stamp"]))
    finally: store.apply_changes = real
    assert r.status_code == 409 and r.get_json() == dict(error=STALE), r.get_json()
    assert personal_rows() == [] and version() == v0

@t
def choose_again_changes_in_place():
    first_save(); before = {x["teachers"][0]: dict(x) for x in personal_rows()}; v0 = version()
    x = before[ADA]; day = DAYS.index(next(d for d in DAYS if d[:3] == x["days"][0][:3]))
    a = PT._ctx(SPEC, [], DAYS); h, m = int(x["times"][0][:2]), int(x["times"][0][3:]); p0 = (h * 60 + m - a.st) // a.pl
    upload([lesson(1, day, p0, ADA)])                      # the draft now has a lesson on Ada's hour (step 8 itself refuses to move one there)
    assert C.get("/api/personal-time").get_json()["clashes"] == [dict(id=x["_id"], teacher=ADA, why="lesson")]
    p = whole("clash"); assert [q["teacher"] for q in p["picks"]] == [ADA] and p["picks"][0]["id"] == x["_id"], p
    r = save("clash", dict(stamp=p["stamp"])); assert r.status_code == 200 and r.get_json()["sentence"] == "Chose Personal Time again for 1 teacher", r.get_json()
    after = {y["teachers"][0]: y for y in personal_rows()}
    assert after[ADA]["_id"] == x["_id"] and (after[ADA]["days"], after[ADA]["times"]) != (x["days"], x["times"])
    assert all(after[n] == before[n] for n in NAMES if n != ADA)
    assert C.get("/api/personal-time").get_json()["clashes"] == [] and version() == v0 + 1

@t
def remove_all():
    first_save(); other = dict(_id=sync.new_id(), name="Zone class", all=False, depts=[], teachers=[BEN], week="Both", days=["Fri"], times=["07:30", "08:30"], place="")
    assert setup_ops([["add", "staff_periods", other, ""]]).status_code == 200
    p = whole("afresh"); r = save("remove", dict(stamp=p["stamp"])); got = r.get_json()
    assert r.status_code == 200 and got["sentence"] == f"Removed Personal Time for {len(NAMES)} teachers", got
    assert personal_rows() == [] and [x["_id"] for x in rows()] == [other["_id"]]

@t
def put_back_undoes_the_save():
    clear_personal(); before = rows(); p, n, v0, got = first_save()
    mine = last_batch(); assert len(mine) == n
    r = C.post("/api/history/back", json=dict(id=mine[len(mine) // 2]["id"])); assert r.status_code == 200 and r.get_json()["done"], r.get_json()
    assert personal_rows() == [] and rows() == before
    back = last_batch()     # the put back is one batch that History draws as one line, with its own sentence
    assert len(back) == n and back[0]["batch"] != mine[0]["batch"] and all(e.get("personal") == "Put back: " + mine[0]["personal"] for e in back), back[:2]
    assert all(e.get("putback") is not None for e in back)

@t
def remove_without_a_timetable():
    p, n, v0, got = first_save(); drop_draft(); unpublish()
    g = C.get("/api/personal-time").get_json(); assert g["source"]["kind"] is None and g["teachers"] == n and isinstance(g.get("stamp"), str) and g["stamp"], g
    assert choose("afresh").status_code == 409 and save("afresh", dict(stamp=g["stamp"])).status_code == 409    # choosing still needs a timetable
    r = save("remove", dict(stamp="x")); assert r.status_code == 409 and r.get_json() == dict(error=STALE), r.get_json()
    other = dict(_id=sync.new_id(), name="Zone class", all=False, depts=[], teachers=[BEN], week="Both", days=["Fri"], times=["07:30", "08:30"], place="")
    assert setup_ops([["add", "staff_periods", other, ""]]).status_code == 200      # the setup moved after the stamp was read
    r = save("remove", dict(stamp=g["stamp"])); assert r.status_code == 409 and r.get_json() == dict(error=STALE), r.get_json()
    assert len({x["teachers"][0] for x in personal_rows()}) == n      # nothing was removed
    g = C.get("/api/personal-time").get_json(); r = save("remove", dict(stamp=g["stamp"])); got = r.get_json()
    assert r.status_code == 200 and got["sentence"] == f"Removed Personal Time for {n} teachers", got
    assert personal_rows() == [] and other["_id"] in [x["_id"] for x in rows()]
    assert C.get("/api/personal-time").get_json()["teachers"] == 0

@t
def unplaced_counted():
    fresh(); upload([lesson(1, 0, 0, ADA), lesson(2, 1, 0, BEN)]); assert whole()["unplaced"] == 0
    r = C.post("/api/draft/fix", json=dict(kind="lift", id=2)); assert r.status_code == 200, r.get_json()
    p = whole(); assert p["unplaced"] == 1 and p["source"]["kind"] == "draft", p

@t
def two_people_on_step_6():
    """tab b holds an unsent edit to another teacher-only row; a Personal Time save lands; b's send with its older since keeps both"""
    fresh(); upload([lesson(1, 0, 0, ADA)])
    zone = dict(_id=sync.new_id(), name="Zone class", all=False, depts=[], teachers=[BEN], week="Both", days=["Fri"], times=["07:30", "08:30"], place="")
    r = C.post("/api/setup/changes", json=dict(client="a", ops=[["add", "staff_periods", zone, ""]], since=version())); assert r.status_code == 200, r.get_json()
    v = version()                                                                   # what tab b last saw
    try:
        p = whole(); assert save("afresh", dict(stamp=p["stamp"])).status_code == 200
        n = len(personal_rows()); assert n == len(NAMES) and version() == v + 1
        r = C.post("/api/setup/changes", json=dict(client="b", ops=[["set", "staff_periods", zone["_id"], "place", "Hall"]], since=v)); got = r.get_json()
        assert r.status_code == 200 and not got.get("replaced") and not got.get("refused"), got
        adds = [o for pa in got["patches"] for o in pa["ops"] if o[0] == "add" and o[1] == "staff_periods" and PT.is_personal(o[2])]
        assert len(adds) == n, got                                                  # b catches up on every Personal Time row in the same answer
        assert next(x for x in rows() if x["_id"] == zone["_id"])["place"] == "Hall"
        assert len(personal_rows()) == n and sorted(x["teachers"][0] for x in personal_rows()) == sorted(NAMES)
        assert {a[2]["_id"] for a in adds} == {x["_id"] for x in personal_rows()}
    finally: setup_ops([["del", "staff_periods", zone["_id"]]])

@t
def a_half_typed_school_step_is_a_sentence():
    """period minutes blank or a start time not written as a time (another member retyping step 0): 400 with step 8's sentence, not a server error"""
    for where in ("draft", "published"):
        fresh(); upload([lesson(1, 0, 0, ADA)])
        if where == "published": publish_files(); drop_draft()
        sc = store.setup_record()["spec"]["school"]
        for key, bad in (("period_minutes", ""), ("start_time", "7.30")):
            setup_ops([["school", key, bad]])
            try:
                for r in (C.get("/api/personal-time"), choose("afresh")):    # GET may still read what it needs (the published one counts without the clock); choose never can
                    got = r.get_json(silent=True); said = r.status_code == 400 and isinstance(got, dict) and got["error"].startswith("Could not read the files: ")
                    assert said or (r.request.method == "GET" and r.status_code == 200 and isinstance(got, dict)), (where, key, r.request.method, r.status_code, got)
            finally: setup_ops([["school", key, sc[key]]])
        assert C.get("/api/personal-time").status_code == 200 and choose("afresh").status_code == 200, where
    unpublish()

@t
def putting_back_a_put_back_reads_once():
    clear_personal(); p, n, v0, got = first_save()
    r = C.post("/api/history/back", json=dict(id=last_batch()[0]["id"])); assert r.status_code == 200 and r.get_json()["done"], r.get_json()
    r = C.post("/api/history/back", json=dict(id=last_batch()[0]["id"])); assert r.status_code == 200 and r.get_json()["done"], r.get_json()
    back = last_batch(); assert {e["personal"] for e in back} == {"Put back: " + got["sentence"]}, {e["personal"] for e in back}
    assert len({x["teachers"][0] for x in personal_rows()}) == n

BAD_OFF = "Choose the days as they are named on the timetable."
def clear_off(): C.post("/api/setup/changes", json=dict(client="t", ops=[["top", PT.OFF_KEY, None]], since=version()))
def saved_off(): return store.setup_record()["spec"].get(PT.OFF_KEY)
def hours_on(day):
    """the Personal Time rows whose first day is the weekday of DAYS[day]"""
    return [x for x in personal_rows() if x["days"] and x["days"][0][:3] == DAYS[day][:3]]

def with_friday_hours():
    """a saved set of hours with at least one row on the last day; returns the last day's index"""
    first_save(); k = len(DAYS) - 1
    if not hours_on(k):
        x = personal_rows()[0]; setup_ops([["set", "staff_periods", x["_id"], "days", [next(w for w in PT.WD if w[:3] in DAYS[k])]]])
    assert hours_on(k); return k

@t
def test_get_gives_days_and_off():
    clear_off(); k = with_friday_hours(); upload([lesson(1, 0, 0, ADA)])
    g = C.get("/api/personal-time").get_json(); assert g["off"] == [] and g["days"] == DAYS, g
    assert setup_ops([["top", PT.OFF_KEY, [DAYS[k]]]]).status_code == 200
    g = C.get("/api/personal-time").get_json(); assert g["off"] == [DAYS[k]] and g["days"] == DAYS, g
    assert {c["id"] for c in g["clashes"] if c["why"] == PT.WHY_OFF} == {x["_id"] for x in hours_on(k)} and all(c["why"] == PT.WHY_OFF for c in g["clashes"]), g["clashes"]
    drop_draft(); unpublish()
    g = C.get("/api/personal-time").get_json(); assert g["days"] == DAYS and g["off"] == [DAYS[k]], g       # no timetable: the day structure's days
    clear_off()

@t
def test_choose_with_ticks_not_saved():
    clear_off(); k = with_friday_hours(); upload([lesson(1, 0, 0, ADA)])
    r = C.post("/api/personal-time/choose", json=dict(mode="clash", off=[DAYS[k]])); got = r.get_json()
    assert r.status_code == 200 and got["off"] == [DAYS[k]] and got["off_changed"] is True and got["picks"], got
    assert saved_off() is None
    got = whole("clash"); assert got["off"] == [] and got["off_changed"] is False

@t
def test_save_writes_ticks_in_one_change():
    clear_off(); k = with_friday_hours(); upload([lesson(1, 0, 0, ADA)]); p = whole("clash"); v0 = version(); n_old = len(history.read(limit=10 ** 6))
    old = {x["_id"] for x in hours_on(k)}
    r = save("clash", dict(stamp=p["stamp"], off=[DAYS[k]])); got = r.get_json(); assert r.status_code == 200, got
    assert got["sentence"].endswith("; never on " + DAYS[k]) and got["v"] == v0 + 1 == version(), got
    assert saved_off() == [DAYS[k]] and hours_on(k) == []
    assert {e["personal"] for e in last_batch()} == {got["sentence"]} and len(history.read(limit=10 ** 6)) > n_old
    assert C.get("/api/personal-time").get_json()["clashes"] == []

@t
def test_save_ticks_only():
    clear_off(); first_save(); k = len(DAYS) - 1
    for x in hours_on(k): setup_ops([["set", "staff_periods", x["_id"], "days", [next(w for w in PT.WD if w[:3] not in DAYS[k])]]])
    assert not hours_on(k); before = rows(); upload([lesson(1, 0, 0, ADA)]); p = whole("clash"); v0 = version()
    r = save("clash", dict(stamp=p["stamp"], off=[DAYS[k]])); got = r.get_json()
    assert r.status_code == 200 and got["sentence"] == "Personal Time is never on " + DAYS[k] and got["v"] == v0 + 1, got
    assert rows() == before and saved_off() == [DAYS[k]] and {e["personal"] for e in last_batch()} == {got["sentence"]} and len(last_batch()) == 1

@t
def test_untick():
    clear_off(); k = len(DAYS) - 1; first_save(); setup_ops([["top", PT.OFF_KEY, [DAYS[k]]]]); clear_personal()
    upload([lesson(1, 0, 0, ADA)]); p = whole("clash"); v0 = version()
    r = save("clash", dict(stamp=p["stamp"], off=[])); got = r.get_json()
    assert r.status_code == 200 and got["sentence"] == "Personal Time may fall on any day again" and PT.OFF_KEY not in store.setup_record()["spec"], got

@t
def test_bad_off():
    clear_off(); fresh(); upload([lesson(1, 0, 0, ADA)]); p = whole("clash"); v0 = version()
    for bad in ("Even Fri", [1], {"a": 1}, [["Mon"]]):
        r = C.post("/api/personal-time/choose", json=dict(mode="clash", off=bad)); assert r.status_code == 400 and r.get_json() == dict(error=BAD_OFF), (bad, r.get_json())
        r = save("clash", dict(stamp=p["stamp"], off=bad)); assert r.status_code == 400 and r.get_json() == dict(error=BAD_OFF), (bad, r.get_json())
    r = save("clash", dict(stamp=p["stamp"], off=["Sat"])); assert r.status_code == 200 and r.get_json()["sentence"] == "Nothing to change.", r.get_json()
    assert version() == v0 and saved_off() is None
    assert C.post("/api/personal-time/choose", json=dict(mode="clash", off=["Sat"])).get_json()["off_changed"] is False

@t
def test_put_back_restores_ticks():
    clear_off(); k = with_friday_hours(); upload([lesson(1, 0, 0, ADA)]); p = whole("clash"); before = rows(); old = {x["_id"] for x in hours_on(k)}
    r = save("clash", dict(stamp=p["stamp"], off=[DAYS[k]])); assert r.status_code == 200 and saved_off() == [DAYS[k]], r.get_json()
    mine = last_batch(); r = C.post("/api/history/back", json=dict(id=mine[0]["id"])); assert r.status_code == 200 and r.get_json()["done"], r.get_json()
    assert saved_off() is None and rows() == before and {x["_id"] for x in hours_on(k)} == old

@t
def test_remove_keeps_ticks():
    clear_off(); k = with_friday_hours(); setup_ops([["top", PT.OFF_KEY, [DAYS[k]]]])
    g = C.get("/api/personal-time").get_json(); r = save("remove", dict(stamp=g["stamp"], off=[])); got = r.get_json()
    assert r.status_code == 200 and got["sentence"].startswith("Removed Personal Time for ") and personal_rows() == [] and saved_off() == [DAYS[k]], got
    clear_off()

print(f"{COUNT} tests passed")
