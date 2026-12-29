"""Plain-assert tests for the timetable options store: .venv/bin/python tests/test_options.py"""
import contextlib, hashlib, io, os, re, secrets, shutil, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
import app as A, draft, options, store, versions  # noqa: E402
from ttgen.database import write_db  # noqa: E402
from ttgen.export import model_from_files  # noqa: E402
from ttgen.template import write_template  # noqa: E402

c = A.app.test_client()
assert c.post("/login", data={"as": "committee", "code": CODE}).status_code == 302

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")


def workbook(rows):
    """a made-up Lessons workbook: rows = [dict(id, day, p, n, level, block, classes, subject, group, teachers)]"""
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    for r in rows:
        ws.append([r["id"], r["day"], r["p"], r["p"] + r["n"] - 1, r["n"], "", "", r["level"], r.get("block", ""), ", ".join(r["classes"]), r["subject"], r.get("group", "Entire Class"), ", ".join(r.get("teachers", [])), r.get("room", ""), "", r.get("rain", "")])
    buf = io.BytesIO(); wb.save(buf); return buf.getvalue()

_made = {}   # the setup workbook is made once: every upload here sends the same one
def setup_bytes(spec):
    if "b" not in _made: p = os.path.join(tempfile.mkdtemp(), "setup.xlsx"); write_template(spec, p); _made["b"] = open(p, "rb").read()
    return _made["b"]


assert c.put("/api/setup", json=A.sample("primary")).status_code == 200
SPEC = c.get("/api/setup").get_json()["spec"]
LEVEL = SPEC["classes"][0]["level"]
CLASSES = [x["class"] for x in SPEC["classes"] if x["level"] == LEVEL][:2]; assert len(CLASSES) == 2
DAYS = list(SPEC["day_structure"][LEVEL].keys())
TEACHERS = [x["name"] for x in SPEC["teachers"]][:3]
SUBJ = SPEC["subjects"][0]["subject"]; SUBJ2 = SPEC["subjects"][1]["subject"]
ROWS = [
    dict(id=1, day=DAYS[0], p=0, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]]),
    dict(id=2, day=DAYS[1], p=1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ2),
    dict(id=3, day=DAYS[2], p=0, n=2, level=LEVEL, classes=[CLASSES[1]], subject=SUBJ, teachers=[TEACHERS[1]]),
]

def tmp(name, data=b""):
    p = os.path.join(tempfile.mkdtemp(), name); open(p, "wb").write(data); return p
def lessons_xlsx(rows): return tmp("timetable.xlsx", workbook(rows))
def setup_xlsx(): return tmp("setup.xlsx", setup_bytes(SPEC))
def garbage_file(): return tmp("broken.sqlite", b"this is not a database at all")
def add_pair(rows, name, by="Tester"): return options.add_files(setup_xlsx(), lessons_xlsx(rows), name, "plan.xlsx", by)
def direct_model(rows): return model_from_files(setup_xlsx(), lessons_xlsx(rows))
def write_own_db(rows):
    m = direct_model(rows); p = os.path.join(tempfile.mkdtemp(), "own.sqlite"); write_db(m, p, spec=m["setup"]); return p
def db_without_setup(rows):
    m = dict(direct_model(rows)); m.pop("setup", None); p = os.path.join(tempfile.mkdtemp(), "bare.sqlite"); write_db(m, p, spec=None); return p
def count_folders(): return len(os.listdir(options.ODIR)) if os.path.isdir(options.ODIR) else 0
def clear(): shutil.rmtree(options.ODIR, ignore_errors=True)
def fill_to(n):
    clear()
    base = add_pair(ROWS, "base")
    for i in range(n - 1):   # cheap copies of the first one's folder: the limit counts folders, not how they were made
        oid = secrets.token_hex(6); shutil.copytree(options._dir(base["id"]), options._dir(oid))
        o = store.read_json(os.path.join(options._dir(oid), "option.json")); o.update(id=oid, name=f"copy {i}", t=o["t"] + i + 1)
        store.write_json(os.path.join(options._dir(oid), "option.json"), o)
def tree_hash(root, skip=""):
    h = hashlib.sha1()
    for d, ds, fs in sorted(os.walk(root)):
        ds[:] = sorted(x for x in ds if not (x == skip and d == root))
        for f in sorted(fs): h.update(os.path.join(d, f).encode()); h.update(open(os.path.join(d, f), "rb").read())
    return h.hexdigest()
def change_live_setup():
    spec = c.get("/api/setup").get_json()["spec"]; spec["teachers"] = [t for t in spec["teachers"] if t["name"] != TEACHERS[0]]
    r = c.put("/api/setup", json=spec); assert r.status_code == 200, r.get_json()

def test_a_workbook_pair_becomes_an_option():
    clear(); e = add_pair(ROWS, "Plan A")
    assert e["name"] == "Plan A" and e["kind"] == "upload" and e["has_workbook"] and e["left_out"] == 0 and e["by"] == "Tester" and e["source"] == "plan.xlsx"
    assert isinstance(e["critical"], int) and isinstance(e["warnings"], int)
    sp, tp = options.files(e["id"]); assert os.path.isfile(sp) and tp.endswith("timetable.sqlite")
    m = options.model(e["id"]); assert len(m["lessons"]) == len(direct_model(ROWS)["lessons"])
    assert draft.counts(m, None) == dict(critical=e["critical"], warnings=e["warnings"])
    assert options.get(e["id"]) == e and options.listing() == [e]
    assert options.label(e).startswith("Plan A (") and options.label(e).endswith(("am)", "pm)"))
    assert options.label(dict(name="No lunch", added_at="14 Dec 2026, 15:10")) == "No lunch (14 Dec 2026, 3.10 pm)"

def test_a_database_alone_is_kept_as_it_is():
    clear(); db = write_own_db(ROWS)
    e = options.add_files(None, db, "From a database", "x.sqlite", "Tester")
    assert not e["has_workbook"] and options.files(e["id"])[0] is None and open(options.files(e["id"])[1], "rb").read() == open(db, "rb").read()
    assert len(options.model(e["id"])["lessons"]) == len(direct_model(ROWS)["lessons"])

def test_a_database_without_a_setup_with_a_workbook():
    clear(); e = options.add_files(setup_xlsx(), db_without_setup(ROWS), "Bare db", "bare.sqlite", "Tester")
    assert e["has_workbook"] and len(options.model(e["id"])["lessons"]) == len(direct_model(ROWS)["lessons"])

def test_a_workbook_sent_with_a_database_is_its_setup():
    clear(); db = write_own_db(ROWS)
    spec2 = c.get("/api/setup").get_json()["spec"]; spec2["teachers"] = [t for t in spec2["teachers"] if t["name"] != TEACHERS[0]]
    wp = tmp("setup2.xlsx"); write_template(spec2, wp)
    e = options.add_files(wp, db, "Other setup", "x.sqlite", "Tester")
    assert e["has_workbook"] and open(options.files(e["id"])[0], "rb").read() == open(wp, "rb").read()
    m = options.model(e["id"]); want = model_from_files(wp, db)
    names = lambda m: [t["name"] for t in m["setup"]["teachers"]]
    assert TEACHERS[0] not in names(m) and TEACHERS[0] in names(direct_model(ROWS)) and names(m) == names(want)
    assert m["lessons"] == want["lessons"] and draft.counts(m, None) == draft.counts(want, None) == dict(critical=e["critical"], warnings=e["warnings"])

def test_refusals():
    clear(); before = count_folders()
    raises(ValueError, lambda: options.add_files(None, lessons_xlsx(ROWS), "x", "x.xlsx", "T"), options.NEED_SETUP)
    raises(ValueError, lambda: options.add_files(None, db_without_setup(ROWS), "x", "x.sqlite", "T"), options.NEED_SETUP)
    raises(ValueError, lambda: options.add_files(None, garbage_file(), "x", "x.sqlite", "T"))
    try: options.add_files(None, garbage_file(), "x", "x.sqlite", "T")
    except ValueError as x: assert str(x).startswith("Could not read the files"), str(x)
    raises(ValueError, lambda: add_pair(ROWS, "  "), "Give the timetable a name.")
    raises(ValueError, lambda: add_pair(ROWS, "n" * 61))
    assert count_folders() == before, os.listdir(options.ODIR)   # a refused add leaves no folder, not even a .new one

def test_names_are_one_line():
    clear(); e = add_pair(ROWS, "  No   lunch\n Mon  ")
    assert e["name"] == "No lunch Mon"

def test_the_limit_is_20():
    fill_to(20); assert len(options.listing()) == 20
    raises(ValueError, lambda: add_pair(ROWS, "one more"), options.FULL); assert len(options.listing()) == 20 and count_folders() == 20
    options.delete(options.listing()[0]["id"]); add_pair(ROWS, "now it fits"); assert len(options.listing()) == 20

def test_listing_is_newest_first_and_two_may_share_a_name():
    clear(); a = add_pair(ROWS, "Same"); b = add_pair(ROWS, "Same")
    ls = options.listing(); assert [x["id"] for x in ls] == [b["id"], a["id"]] and a["id"] != b["id"]
    assert [x["name"] for x in ls] == ["Same", "Same"]
    for e in (a, b): assert re.fullmatch(r"Same \(\d{1,2} [A-Z][a-z]{2} \d{4}, \d{1,2}\.\d{2} [ap]m\)", options.label(e)), options.label(e)   # <name> (14 Dec 2026, 3.10 pm)

def test_rename_and_delete():
    clear(); e = add_pair(ROWS, "Plan A")
    old, e2 = options.rename(e["id"], " New  name "); assert old == "Plan A" and e2["name"] == "New name" and options.get(e["id"])["name"] == "New name"
    assert options.get(e["id"])["critical"] == e["critical"] and options.get(e["id"])["added_at"] == e["added_at"]
    raises(ValueError, lambda: options.rename(e["id"], ""), "Give the timetable a name.")
    d = options.delete(e["id"]); assert d["id"] == e["id"] and not os.path.exists(options._dir(e["id"]))
    raises(options.Missing, lambda: options.get(e["id"]), options.NO_OPTION); raises(options.Missing, lambda: options.get("../x"), options.NO_OPTION)
    for f in (options.delete, options.model, options.files): raises(options.Missing, lambda: f("0" * 12), options.NO_OPTION)
    raises(options.Missing, lambda: options.rename("zz", "n"), options.NO_OPTION); assert issubclass(options.Missing, LookupError)

def test_a_damaged_option_is_listed_and_said():
    clear(); e = add_pair(ROWS, "Plan A"); options.model(e["id"])
    open(options.files(e["id"])[1], "wb").write(b"garbage")
    with contextlib.redirect_stderr(io.StringIO()) as err:   # the store says on stderr what it could not read
        line = next(x for x in options.listing() if x["id"] == e["id"]); assert line["critical"] is None and line["warnings"] is None
        raises(ValueError, lambda: options.model(e["id"]), options.UNREADABLE)
        assert options.get(e["id"])["critical"] is None
    assert "cannot read option" in err.getvalue()
    options.delete(e["id"])

def test_counts_do_not_follow_the_live_setup():
    clear(); e = add_pair(ROWS, "Plan A"); was = options.get(e["id"]); m1 = options.model(e["id"]); change_live_setup()
    now = options.get(e["id"]); assert now["critical"] == was["critical"] and now["warnings"] == was["warnings"]
    assert options.model(e["id"]) is m1 and draft.counts(m1, None) == dict(critical=was["critical"], warnings=was["warnings"])
    assert [t["name"] for t in options.model(e["id"])["setup"]["teachers"]].count(TEACHERS[0]) == 1   # its own setup still has the teacher

def test_counts_are_worked_out_again_when_the_checks_change():
    clear(); e = add_pair(ROWS, "Plan A"); f = os.path.join(options._dir(e["id"]), "option.json")
    o = store.read_json(f); o["checked"] = dict(code=-1, critical=99, warnings=99); store.write_json(f, o)
    g = options.get(e["id"]); assert (g["critical"], g["warnings"]) == (e["critical"], e["warnings"])
    assert store.read_json(f)["checked"]["code"] == versions.CHECKS

def test_config_id_and_the_model_cache():
    clear(); es = [add_pair(ROWS, f"m{i}") for i in range(6)]
    assert isinstance(es[0]["config_id"], str)
    for e in es: options.model(e["id"])
    assert len(options._models) <= 4

def test_adding_and_deleting_touch_nothing_else():
    clear(); snap = tree_hash(DATA, skip="options"); e = add_pair(ROWS, "t"); options.get(e["id"]); options.rename(e["id"], "u"); options.delete(e["id"])
    assert tree_hash(DATA, skip="options") == snap

# ------------------------------------------------------------------------------------------------ from the draft, and back to the draft
L1 = SPEC["day_structure"][LEVEL][DAYS[0]].index("L")
DROWS = [   # in lesson periods, so a lesson can be moved or lifted on step 8
    dict(id=1, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, teachers=[TEACHERS[0]]),
    dict(id=2, day=DAYS[1], p=L1, n=1, level=LEVEL, classes=[CLASSES[1]], subject=SUBJ2, teachers=[TEACHERS[1]]),
    dict(id=3, day=DAYS[2], p=L1, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ2, teachers=[TEACHERS[2]]),
]
OTHER_ROWS = [dict(DROWS[0], id=1, day=DAYS[1], p=L1 + 1), dict(DROWS[1], id=2, day=DAYS[0], p=L1 + 1)]
def reset_live(): r = c.put("/api/setup", json=SPEC); assert r.status_code == 200, r.get_json()
def save_draft(rows):
    reset_live()
    r = c.post("/api/draft", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx"), replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()
def remove_draft():
    with draft._lock: shutil.rmtree(draft.DIR, ignore_errors=True); draft._cache.clear()
def live_spec(): return c.get("/api/setup").get_json()["spec"]
def live_teachers(): return [t["name"] for t in live_spec()["teachers"]]
def live_setup_bytes(): return open(store.SETUP_FILE, "rb").read()
def outside_options():
    """a hash of everything in DATA but options/ (tree_hash's skip does not prune: sorted() runs the walk to its end first)"""
    h = hashlib.sha1()
    for d, ds, fs in os.walk(DATA):
        ds[:] = sorted(x for x in ds if not (x == "options" and d == DATA))
        for f in sorted(fs): h.update(os.path.join(d, f).encode()); h.update(open(os.path.join(d, f), "rb").read())
    return h.hexdigest()
def at(m, i): return [(x["d"], x["p"]) for x in m["lessons"] if x["id"] == i]

def test_the_draft_becomes_an_option_with_the_setup_of_that_moment():
    clear(); save_draft(DROWS); e = options.add_draft("With my changes", "Tester")
    assert e["kind"] == "draft" and e["source"] == "The draft on step 8" and not e["has_workbook"] and e["by"] == "Tester" and e["left_out"] == 0
    assert options.files(e["id"])[0] is None and options.get(e["id"]) == e and options.listing() == [e]
    before = options.get(e["id"]); change_live_setup()
    m = options.model(e["id"]); gone = TEACHERS[0]
    assert gone not in live_teachers() and gone in [t["name"] for t in m["setup"]["teachers"]]
    assert (options.get(e["id"])["critical"], options.get(e["id"])["warnings"]) == (before["critical"], before["warnings"])
    assert draft.counts(m, None) == dict(critical=e["critical"], warnings=e["warnings"])
    reset_live()

def test_changes_made_on_step_8_are_in_the_option():
    clear(); save_draft(DROWS); to = (1, L1 + 1)
    f = dict(kind="move", id=1, d=to[0], p=to[1]); r = c.post("/api/draft/fix", json=f)
    if r.status_code != 200: r = c.post("/api/draft/fix", json=dict(f, force=True, why=r.get_json()["error"]))
    assert r.status_code == 200, r.get_json()
    e = options.add_draft("Moved", "Tester"); assert at(options.model(e["id"]), 1) == [to] and at(direct_model(DROWS), 1) != [to]

def test_lessons_in_not_placed_are_counted_as_left_out():
    clear(); save_draft(DROWS); r = c.post("/api/draft/fix", json=dict(kind="lift", id=2)); assert r.status_code == 200, r.get_json()
    e = options.add_draft("One waits", "Tester"); m = options.model(e["id"])
    assert e["left_out"] == 1 and options.get(e["id"])["left_out"] == 1 and options.listing()[0]["left_out"] == 1
    assert len(m["lessons"]) == len(direct_model(DROWS)["lessons"]) - 1 and at(m, 2) == []

def test_answers_given_on_step_8_are_not_carried_over():
    clear(); save_draft(DROWS); e = options.add_draft("Counted as it stands", "Tester")
    assert not os.path.exists(os.path.join(options._dir(e["id"]), "decisions.json")) and sorted(os.listdir(options._dir(e["id"]))) == ["option.json", "timetable.sqlite"]

def test_no_draft_is_said():
    clear(); save_draft(DROWS); remove_draft()
    raises(ValueError, lambda: options.add_draft("x", "T"), options.NO_DRAFT); assert options.NO_DRAFT == "There is no draft on step 8." and count_folders() == 0
    save_draft(DROWS)

def test_a_draft_option_follows_the_name_rules_and_the_limit():
    clear(); save_draft(DROWS)
    raises(ValueError, lambda: options.add_draft("  ", "T"), "Give the timetable a name."); assert options.add_draft(" A  b ", "T")["name"] == "A b"
    fill_to(20); raises(ValueError, lambda: options.add_draft("one more", "T"), options.FULL); assert count_folders() == 20

def test_work_on_this_one_replaces_the_draft_and_keeps_the_old_one():
    clear(); save_draft(DROWS); n = versions.count(); e = add_pair(OTHER_ROWS, "Other"); was = live_setup_bytes()
    m, kept = options.to_draft(e["id"], live_spec(), "Tester")
    assert kept and versions.count() == n + 1 and draft.info()["source"] == "Other" and options.get(e["id"])   # the option stays
    assert live_setup_bytes() == was and len(m["lessons"]) == len(direct_model(OTHER_ROWS)["lessons"])        # steps 1 to 7 untouched
    assert at(draft.model_now()[0], 1) == at(direct_model(OTHER_ROWS), 1) and draft.model_now()[0]["draft_meta"]["fixes"] == []

def test_a_draft_option_can_be_made_the_draft_again():
    clear(); save_draft(DROWS); r = c.post("/api/draft/fix", json=dict(kind="lift", id=2)); assert r.status_code == 200
    e = options.add_draft("Lifted", "Tester"); save_draft(DROWS); assert draft.info()["unplaced"] == 0
    m, kept = options.to_draft(e["id"], live_spec(), "Tester"); assert kept and draft.info()["source"] == "Lifted" and at(m, 2) == []

def test_work_on_this_one_with_no_draft_keeps_nothing():
    clear(); save_draft(DROWS); e = add_pair(OTHER_ROWS, "Other"); remove_draft(); n = versions.count()
    m, kept = options.to_draft(e["id"], live_spec(), "Tester"); assert kept is None and versions.count() == n and draft.exists()

def test_an_option_that_cannot_be_read_never_replaces_the_draft():
    clear(); save_draft(DROWS); e = add_pair(OTHER_ROWS, "Other"); open(options.files(e["id"])[1], "wb").write(b"garbage"); n = versions.count(); up = draft.summary()["upload_id"]
    raises(ValueError, lambda: options.to_draft(e["id"], live_spec(), "Tester")); assert versions.count() == n and draft.summary()["upload_id"] == up
    raises(options.Missing, lambda: options.to_draft("0" * 12, live_spec(), "T"), options.NO_OPTION)

def test_making_an_option_changes_nothing_else():
    clear(); save_draft(DROWS); snap = outside_options(); m = draft.model_now()[0]; lessons = [dict(x) for x in m["lessons"]]
    e = options.add_draft("t", "Tester"); options.rename(e["id"], "u"); assert outside_options() == snap and draft.model_now()[0]["lessons"] == lessons

# ------------------------------------------------------------------------------------------------ the routes
import history as H  # noqa: E402
from accounts import passwords as PW, people as P  # noqa: E402

def sign_in_by_name(name, pw, options, timetable=False):
    """a made-up person with a password (added staff, no published timetable needed), signed in as test_admin.py does"""
    ex = dict(timetable=timetable, relief=False, exams=None, admin=timetable, options=options)
    P.update(lambda d: d["people"].setdefault(name, {}).update(group="committee" if timetable else "teacher", added=True, username=name.lower().replace(" ", "."), pw=PW.hash_pw(pw), extras=ex))
    cl = A.app.test_client(); r = cl.post("/login/password", data=dict(username=name.lower().replace(" ", "."), password=pw)); assert r.status_code == 302 and r.headers["Location"].endswith("/home"), r.status_code
    return cl
PWS = secrets.token_hex(8)
READER = sign_in_by_name("Rita Reader", PWS, True)
TEACHER = sign_in_by_name("Tara Teacher", PWS, False)
BOSS = sign_in_by_name("Ada Admin", PWS, False, timetable=True)
def code_client(role, code):
    cl = A.app.test_client(); assert cl.post("/login", data={"as": role, "code": code}).status_code == 302; return cl
STUDENT = code_client("student", os.environ["STUDENT_CODE"]); NOSE = A.app.test_client()

def post_pair(cl, rows, name=None, **extra):
    d = dict(setup=(io.BytesIO(setup_bytes(SPEC)), "setup.xlsx"), timetable=(io.BytesIO(workbook(rows)), "timetable.xlsx"), **extra)
    if name is not None: d["name"] = name
    return cl.post("/api/options", data=d, content_type="multipart/form-data")
def lines(): return [e["text"] for e in H.read(where="Timetable options", limit=100)]

def test_who_may_do_what():
    clear(); OID = add_pair(ROWS, "x")["id"]
    for cl, look, manage in ((c, 200, 200), (READER, 200, 401), (TEACHER, 401, 401), (STUDENT, 401, 401), (NOSE, 401, 401)):
        assert cl.get("/api/options").status_code == look
        assert post_pair(cl, ROWS, "x").status_code == manage
        for u, how in ((f"/api/options/{OID}/rename", "post"), (f"/api/options/{OID}", "delete"), (f"/api/options/{OID}/work", "post"), (f"/api/options/{OID}/download?file=timetable", "get"), ("/api/options/draft", "post")):
            assert getattr(cl, how)(u, json=dict(name="y")).status_code in ((200, 400, 404, 409) if manage == 200 else (401,)), (u, how)
    assert READER.get("/api/options").get_json()["can_manage"] is False and c.get("/api/options").get_json()["can_manage"] is True

def test_the_tick_taken_away_ends_it_at_once():
    clear(); assert READER.get("/api/options").status_code == 200
    r = BOSS.post("/api/admin/person", json=dict(name="Rita Reader", extras=dict(options=False))); assert r.status_code == 200, r.get_json()
    assert READER.get("/api/options").status_code == 401
    r = BOSS.post("/api/admin/person", json=dict(name="Rita Reader", extras=dict(options=True))); assert r.status_code == 200, r.get_json()
    globals()["READER"] = sign_in_by_name("Rita Reader", PWS, True)

def test_upload_by_route_and_history():
    clear(); n = len(lines()); r = post_pair(c, ROWS, "Plan A"); e = r.get_json(); assert r.status_code == 200 and e["name"] == "Plan A" and e["source"] == "timetable.xlsx", e
    j = c.get("/api/options").get_json(); assert [x["id"] for x in j["options"]] == [e["id"]] and j["options"][0]["label"].startswith("Plan A (") and "other_setup" in j["options"][0] and j["max"] == 20
    assert j["published"] is None or "published_at" in j["published"]
    assert lines()[0] == "Added timetable option “Plan A” (timetable.xlsx)" and len(lines()) == n + 1
    assert H.read(where="Timetable options", limit=1)[0]["link"] == "/options"

def test_the_name_may_be_left_out():
    clear(); r = post_pair(c, ROWS); assert r.status_code == 200 and r.get_json()["name"] == "timetable", r.get_json()
    r = c.post("/api/options", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "s.xlsx"), timetable=(io.BytesIO(workbook(ROWS)), "x" * 80 + ".xlsx"), name="  "), content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["name"] == "x" * 60, r.get_json()

def test_refusals_by_route_leave_nothing():
    clear(); n = len(lines())
    r = c.post("/api/options", data=dict(timetable=(io.BytesIO(workbook(ROWS)), "t.xlsx")), content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json() == {"error": options.NEED_SETUP} and options.NEED_SETUP == "Add this timetable's setup workbook too."
    r = c.post("/api/options", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "s.xlsx")), content_type="multipart/form-data"); assert r.status_code == 400 and "error" in r.get_json()
    r = c.post("/api/options", data=dict(setup=(io.BytesIO(b"x"), "s.xlsx"), timetable=(io.BytesIO(b"junk"), "t.xlsx")), content_type="multipart/form-data"); assert r.status_code == 400 and r.get_json()["error"].startswith("Could not read the files")
    fill_to(20); r = post_pair(c, ROWS, "one more"); assert r.status_code == 400 and r.get_json() == {"error": options.FULL}
    clear(); assert count_folders() == 0 and len(lines()) == n

def test_other_setup_flag():
    clear(); save_draft(DROWS); e = c.post("/api/options/draft", json=dict(name="Now")).get_json(); assert e["name"] == "Now"
    got = {x["id"]: x for x in c.get("/api/options").get_json()["options"]}; assert got[e["id"]]["other_setup"] is False, got
    change_live_setup(); got = {x["id"]: x for x in c.get("/api/options").get_json()["options"]}; assert got[e["id"]]["other_setup"] is True
    reset_live()

def test_the_draft_route():
    clear(); remove_draft(); r = c.post("/api/options/draft", json=dict(name="x")); assert r.status_code == 400 and r.get_json() == {"error": options.NO_DRAFT}
    save_draft(DROWS); n = len(lines()); r = c.post("/api/options/draft", json=dict(name="Mine")); assert r.status_code == 200 and r.get_json()["kind"] == "draft"
    assert lines()[0] == "Added timetable option “Mine” (The draft on step 8)" and len(lines()) == n + 1
    r = c.post("/api/options/draft", json=dict(name=" ")); assert r.status_code == 400 and r.get_json() == {"error": "Give the timetable a name."}

def test_no_live_setup():
    clear(); e = add_pair(ROWS, "kept"); real = store.setup_record
    store.setup_record = lambda: dict(spec=None, saved_at=None, ts=0, v=0); real_load = store.load_setup; store.load_setup = lambda: (None, None)
    try:
        r = c.get("/api/options"); assert r.status_code == 200 and r.get_json()["options"][0]["other_setup"] is True
        r = c.post(f"/api/options/{e['id']}/work"); assert r.status_code == 409 and r.get_json() == {"error": A.NO_SETUP}
        r = c.post("/api/options/draft", json=dict(name="x")); assert r.status_code == 409 and r.get_json() == {"error": A.NO_SETUP}
    finally: store.setup_record = real; store.load_setup = real_load

def test_rename_and_delete_by_route():
    clear(); e = add_pair(ROWS, "Old"); n = len(lines())
    r = c.post(f"/api/options/{e['id']}/rename", json=dict(name=" New  one ")); assert r.status_code == 200 and r.get_json()["name"] == "New one"
    assert lines()[0] == "Renamed timetable option “Old” to “New one”"
    r = c.post(f"/api/options/{e['id']}/rename", json=dict(name=" ")); assert r.status_code == 400 and r.get_json() == {"error": "Give the timetable a name."}
    r = c.delete(f"/api/options/{e['id']}"); assert r.status_code == 200 and lines()[0] == "Deleted timetable option “New one”" and len(lines()) == n + 2 and count_folders() == 0
    assert c.delete(f"/api/options/{e['id']}").status_code == 404

def test_download_names_are_safe():
    clear(); e = add_pair(ROWS, "n"); options.rename(e["id"], '../<b>&"x')
    r = c.get(f"/api/options/{e['id']}/download?file=timetable"); assert r.status_code == 200
    cd = r.headers["Content-Disposition"]; name = cd.split("filename=", 1)[1]; assert "/" not in name and "<" not in name and name.count('"') in (0, 2) and ".sqlite" in name, cd
    r = c.get(f"/api/options/{e['id']}/download?file=setup"); assert r.status_code == 200 and r.headers["Content-Disposition"].rstrip('"').endswith(" - setup.xlsx")
    e2 = options.add_files(None, write_own_db(ROWS), "db", "own.sqlite", "T")
    r = c.get(f"/api/options/{e2['id']}/download?file=setup"); assert r.status_code == 404
    r = c.get(f"/api/options/{e2['id']}/download?file=other"); assert r.status_code == 400
    assert c.get(f"/api/options/{e2['id']}/download").status_code == 200

def test_work_route_records_and_keeps():
    clear(); save_draft(DROWS); e = add_pair(OTHER_ROWS, "Other"); n = versions.count()
    r = c.post(f"/api/options/{e['id']}/work"); j = r.get_json(); assert r.status_code == 200 and j["kept"], j
    assert j["kept"] in [v["name"] for v in versions.listing(counts=False)] and c.get("/api/draft").get_json()["source"] == "Other"   # (the automatic versions are capped, so no count here)
    assert lines()[0] == f"Made timetable option “Other” the draft on step 8; the draft before is kept as version “{j['kept']}”", lines()[0]
    remove_draft(); r = c.post(f"/api/options/{e['id']}/work"); assert r.status_code == 200 and r.get_json() == {"kept": None, "dropped": 0} and lines()[0] == "Made timetable option “Other” the draft on step 8"

def test_a_damaged_option_does_not_break_the_list():
    clear(); e = add_pair(ROWS, "ok"); b = add_pair(ROWS, "bad"); open(options.files(b["id"])[1], "wb").write(b"garbage")
    r = c.get("/api/options"); assert r.status_code == 200; got = {x["id"]: x for x in r.get_json()["options"]}
    assert got[b["id"]]["critical"] is None and got[e["id"]]["critical"] is not None
    save_draft(DROWS); n = versions.count(); r = c.post(f"/api/options/{b['id']}/work"); assert r.status_code == 400 and r.get_json()["error"] and versions.count() == n

def test_unknown_ids_are_404():
    clear()
    for oid in ("zzzzzzzzzzzz", "..", "abc", "0" * 12, "%2e%2e", "A" * 12):
        for u, how in ((f"/api/options/{oid}/rename", "post"), (f"/api/options/{oid}", "delete"), (f"/api/options/{oid}/work", "post"), (f"/api/options/{oid}/download?file=timetable", "get")):
            r = getattr(c, how)(u, json=dict(name="y")); assert r.status_code == 404, (u, how, r.status_code)
            if r.is_json: assert r.get_json() == {"error": options.NO_OPTION}, (u, r.get_json())

def test_the_list_skips_an_option_deleted_while_it_is_counted():
    clear(); keep = add_pair(ROWS, "stays"); gone = add_pair(ROWS, "goes")
    for e in (keep, gone):
        o = store.read_json(os.path.join(options._dir(e["id"]), "option.json")); o["checked"] = {}; store.write_json(os.path.join(options._dir(e["id"]), "option.json"), o)
    real = options.model
    def model(oid):
        if oid == gone["id"]: shutil.rmtree(options._dir(oid))
        return real(oid)
    options.model = model
    try: got = options.listing()
    finally: options.model = real
    assert [x["id"] for x in got] == [keep["id"]]

def test_work_on_this_one_survives_a_delete_in_the_middle():
    clear(); save_draft(DROWS); e = add_pair(OTHER_ROWS, "Other"); real = draft.save
    def save(*a, **k):
        options.delete(e["id"]); return real(*a, **k)
    draft.save = save
    try: m, kept = options.to_draft(e["id"], live_spec(), "Tester")
    finally: draft.save = real
    assert draft.info()["source"] == "Other"
    r = c.post(f"/api/options/{e['id']}/work"); assert r.status_code == 404 and r.get_json() == {"error": options.NO_OPTION}

# ------------------------------------------------------------------------------------------------ one option opened in the published look
def own_option(name):
    """an option whose own setup has a teacher-only period, an allowance of 987 and a class size of 4321 (made-up values to look for on the page)"""
    spec = dict(SPEC); spec["teachers"] = [dict(t, allowance=987) if t["name"] == TEACHERS[0] else t for t in spec["teachers"]]
    spec["classes"] = [dict(x, size=4321) if x["class"] == CLASSES[0] else x for x in spec["classes"]]
    spec["staff_periods"] = [dict(_id="o1", name="Option staff meeting", all=False, depts=[], teachers=[TEACHERS[1]], week="Both", days=[DAYS[0]], times=["08:00", "09:00"], place="Hall")]
    m = direct_model(ROWS); p = os.path.join(tempfile.mkdtemp(), "own.sqlite"); write_db(m, p, spec=spec)
    return options.add_files(None, p, name, "own.sqlite", "T")
def last_script(html):
    i = html.rindex("<script"); j = html.index(">", i) + 1; return html[j:html.index("</script>", j)]
def node_check(js):
    import subprocess
    f = os.path.join(tempfile.mkdtemp(), "page.js"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run(["node", "--check", f], capture_output=True, text=True); assert r.returncode == 0, r.stderr

def test_an_option_opens_in_the_published_look():
    clear(); OID = add_pair(ROWS, "Plan A")["id"]
    r = READER.get(f"/options/{OID}"); html = r.get_data(as_text=True)
    assert r.status_code == 200 and "This is not the published timetable." in html and '"bannerKind":"option"' in html and '"pdf":false' in html and "Back to the options" in html
    assert "Timetable option “Plan A”" in html and CLASSES[0] in html and "<title>Option · Plan A · " in html and '"mode":"teacher"' in html
    r = c.get(f"/options/{OID}"); assert r.status_code == 200 and '"mode":"committee"' in r.get_data(as_text=True)

def test_a_reader_gets_no_students_and_no_planning_data():
    clear(); e = own_option("Own"); m = options.model(e["id"]); n = len(m["students"])
    mine = READER.get(f"/options/{e['id']}").get_data(as_text=True); boss = c.get(f"/options/{e['id']}").get_data(as_text=True)
    assert '"students":[]' in mine and ",987]" not in mine and ",4321," not in mine and ",987]" in boss and ",4321," in boss
    assert "Option staff meeting" in mine and "Option staff meeting" in boss and CLASSES[0] in mine and TEACHERS[0] in mine
    assert '"students"' not in mine.split('"tabs":')[1].split("]")[0]
    assert options.model(e["id"]) is m and len(m["students"]) == n   # the shared model is as it was
    assert n and all(s["id"] in boss and s["name"] in boss for s in m["students"][:3]), "the committee's page holds the students"

def test_a_name_with_markup_is_text():
    clear(); e = add_pair(ROWS, "x"); options.rename(e["id"], "</script><b>x&")
    for cl in (c, READER):
        html = cl.get(f"/options/{e['id']}").get_data(as_text=True)
        assert "</script><b>" not in html and "<\\/script><b>x&" in html and "<title>Option · &lt;/script>&lt;b>x&amp; · " in html   # in the data the "</" is written "<\\/"; the banner is drawn as text
        node_check(last_script(html))

def data_script(html):
    """the text of the page's data script, from its opening tag to the first </script> after it"""
    i = html.index("<script>const DATA = ") + len("<script>"); return html[i:html.index("</script>", i)]
def run_data(js):
    """runs the data script under node with alert recording its calls: (calls, DATA.app.banner)"""
    import json, subprocess
    f = os.path.join(tempfile.mkdtemp(), "data.js")
    open(f, "w", encoding="utf-8").write("const calls = []; function alert(x) { calls.push(String(x)); }\n" + js + "\nconsole.log(JSON.stringify({ calls, banner: DATA.app.banner }));\n")
    r = subprocess.run(["node", f], capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr
    j = json.loads(r.stdout); return j["calls"], j["banner"]

def test_a_name_with_the_title_marker_runs_nothing():
    clear(); e = add_pair(ROWS, "x"); bad = '__TITLE__"+alert(1)+"'; options.rename(e["id"], bad)
    for cl in (c, READER):
        html = cl.get(f"/options/{e['id']}").get_data(as_text=True)
        assert run_data(data_script(html)) == ([], f"Timetable option “{bad}”. This is not the published timetable.")
        assert f"<title>Option · {bad} · " in html
        node_check(last_script(html))

def test_a_name_with_a_comment_opening_cannot_blank_the_page():
    clear(); e = add_pair(ROWS, "x"); bad = "<!--<script>x"; options.rename(e["id"], bad)
    for cl in (c, READER):
        html = cl.get(f"/options/{e['id']}").get_data(as_text=True); js = data_script(html)
        assert "<!--" not in js, "inside a script, <!-- with <script> after it keeps the script from ending"
        assert run_data(js) == ([], f"Timetable option “{bad}”. This is not the published timetable.")

def test_open_needs_the_right_and_a_real_option():
    clear(); e = add_pair(ROWS, "x")
    for cl in (TEACHER, NOSE):
        r = cl.get(f"/options/{e['id']}"); assert r.status_code == 302 and r.headers["Location"].endswith("/login"), r.status_code
    r = c.get("/options/zzzzzzzzzzzz"); t = r.get_data(as_text=True); assert r.status_code == 404 and options.NO_OPTION in t and "Back to the options" in t
    e2 = add_pair(ROWS, "bad"); open(options.files(e2["id"])[1], "wb").write(b"garbage")
    for cl in (c, READER):
        r = cl.get(f"/options/{e2['id']}"); t = r.get_data(as_text=True); assert r.status_code == 409 and options.UNREADABLE in t and "Back to the options" in t

def test_opening_changes_nothing():
    clear(); e = add_pair(ROWS, "x"); snap = tree_hash(DATA)
    for cl in (c, READER, c): assert cl.get(f"/options/{e['id']}").status_code == 200
    assert tree_hash(DATA) == snap

# ------------------------------------------------------------------------------------------------ the list page, the tile and the bar
import re  # noqa: E402
def by_code(name, ticked):
    """a person added by name, signed in with a code (no password): ticked for Timetable options or not"""
    P.update(lambda d: d["people"].setdefault(name, {}).update(group="executive", added=True, extras=dict(timetable=False, relief=False, exams=None, admin=False, options=ticked)))
    cl = A.app.test_client()
    with cl.session_transaction() as s: s.update(who=name, via="code", n=0)
    return cl
def tile_of(cl):
    h = cl.get("/home"); assert h.status_code == 200, h.status_code
    return re.findall(r'<a class="tile( off)?" href="([^"]+)"><b>Timetable options</b>(?:<span[^>]*>([^<]*)</span>)?', h.get_data(as_text=True))
def bar_of(cl):
    r = cl.get("/api/topbar"); assert r.status_code == 200, r.status_code
    j = r.get_json(); return [i for i in j["tabs"] + j["more"] if i["key"] == "options"], j

def test_the_list_page_is_for_those_with_the_tick():
    assert c.get("/options").status_code == 200 and READER.get("/options").status_code == 200
    for cl in (TEACHER, STUDENT, NOSE): r = cl.get("/options"); assert r.status_code == 302, r.status_code
    h = c.get("/options").get_data(as_text=True); assert "Timetable options" in h and "/static/options.js" in h and "/static/optionsview.js" in h and 'id="topbar"' in h

def test_the_tile_and_the_bar_item():
    got = bar_of(READER)[0]; assert [(i["label"], i["href"], i["grey"]) for i in got] == [("Timetable options", "/options", None)], got
    assert bar_of(READER)[1]["more"][-1]["key"] == "options" and bar_of(c)[0], "More holds it"
    assert bar_of(TEACHER)[0] == [] and not tile_of(TEACHER)
    t = tile_of(READER); assert len(t) == 1 and t[0][0] == "" and t[0][1] == "/options", t
    assert "Look at and compare timetables that are not published" in READER.get("/home").get_data(as_text=True)
    assert len(tile_of(BOSS)) == 1 and bar_of(BOSS)[0], "a committee member has it with their password"

def test_a_ticked_person_with_a_code_sees_it_greyed():
    cl = by_code("Cody Coder", True); t = tile_of(cl)
    assert len(t) == 1 and t[0][0] == " off" and t[0][1] == "/login/password" and t[0][2] == A.TO_PASSWORD, t
    got = bar_of(cl)[0]; assert [(i["label"], i["href"], i["grey"]) for i in got] == [("Timetable options", "/login/password", A.TO_PASSWORD)], got
    assert cl.get("/options").status_code == 302 and cl.get("/api/options").status_code == 401, "the code opens nothing of it"
    none = by_code("Nina Noone", False); assert tile_of(none) == [] and bar_of(none)[0] == []

def test_a_download_of_a_lost_database_says_so_in_its_own_words():
    clear(); e = add_pair(ROWS, "x"); os.remove(options.files(e["id"])[1])
    r = c.get(f"/api/options/{e['id']}/download?file=timetable"); assert r.status_code == 404 and r.get_json() == dict(error=options.UNREADABLE), (r.status_code, r.get_json())
    r = c.get(f"/api/options/{e['id']}/download?file=setup"); assert r.status_code == 200, "the setup workbook is still there"
    e2 = options.add_files(None, write_own_db(ROWS), "db", "own.sqlite", "T")
    r = c.get(f"/api/options/{e2['id']}/download?file=setup"); assert r.status_code == 404 and "no setup workbook" in r.get_json()["error"]

def test_work_on_a_lost_database_shows_no_server_path():
    clear(); e = add_pair(ROWS, "x"); os.remove(options.files(e["id"])[1])
    raises(ValueError, lambda: options.to_draft(e["id"], SPEC, "T"), options.UNREADABLE)
    r = c.post(f"/api/options/{e['id']}/work"); j = r.get_json(); assert r.status_code == 400 and j == dict(error=options.UNREADABLE), (r.status_code, j)
    assert DATA not in r.get_data(as_text=True) and "/" not in j["error"]

def test_a_reader_page_holds_nothing_of_the_students():
    clear(); spec = dict(SPEC); spec["students"] = [dict(x, groups=["1CL1", "1CL2"]) if i == 0 else x for i, x in enumerate(SPEC["students"])]
    rows = ROWS + [dict(id=11, day=DAYS[3], p=2, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, group="1CL1"), dict(id=12, day=DAYS[3], p=2, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ2, group="1CL2")]
    m = direct_model(rows); p = os.path.join(tempfile.mkdtemp(), "own.sqlite"); write_db(m, p, spec=spec)
    e = options.add_files(None, p, "Clash", "own.sqlite", "T"); om = options.model(e["id"]); first = spec["students"][0]
    mine = READER.get(f"/options/{e['id']}").get_data(as_text=True); boss = c.get(f"/options/{e['id']}").get_data(as_text=True)
    assert "students have two lessons at the same time, e.g. " in boss and first['id'] in boss and "periods timetabled" in boss and A.sample("primary")["students"][0]["name"] not in boss and A.sample("primary")["students"][0]["name"] not in mine
    assert any("two lessons at the same time" in x for x in om["checks"]["problems"]), "the fixture must make the clash"
    for s in om["students"]: assert s["id"] not in mine and s["name"] not in mine, s
    assert "periods timetabled" not in mine and "two lessons at the same time" not in mine
    assert any("two lessons at the same time" in x for x in options.model(e["id"])["checks"]["problems"]) and options.model(e["id"]) is om   # the cached model keeps its checks

# ------------------------------------------------------------------------------------------------ two timetables side by side
import copy, json  # noqa: E402
ROOM = SPEC["venues"][0]["room"]
RROWS = [dict(DROWS[0], room=ROOM), dict(DROWS[1], room=ROOM), DROWS[2]]   # lessons with a room, for a room's week
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
def ten_day_spec(extra_teacher=None):
    """the same school on 10 days (Odd and Even weeks) with 40-minute periods"""
    sp = copy.deepcopy(SPEC); sp["school"].update(weeks=2, period_minutes=40)
    sp["day_structure"] = {lv: {f"{w} {d}": row for w in ("Odd", "Even") for d, row in days.items()} for lv, days in sp["day_structure"].items()}
    if extra_teacher: sp["teachers"] = sp["teachers"] + [dict(sp["teachers"][0], name=extra_teacher, short=extra_teacher)]
    return sp
def option_with(spec, rows, name):
    m = model_from_files(tmp("setup.xlsx", (lambda p: (write_template(spec, p), open(p, "rb").read())[1])(os.path.join(tempfile.mkdtemp(), "s.xlsx"))), lessons_xlsx(rows))
    p = os.path.join(tempfile.mkdtemp(), "own.sqlite"); write_db(m, p, spec=spec); return options.add_files(None, p, name, "own.sqlite", "T")
ONLY = "Zed Onlyhere"
def two_options():
    """A5: DROWS on 5 days; B10: the same school on 10 days with longer periods, with a teacher only it has"""
    clear(); a = add_pair(DROWS, "Five days")
    rows10 = [dict(r, day="Odd " + r["day"]) for r in DROWS] + [dict(DROWS[0], id=9, day="Even Mon", teachers=[ONLY])]
    return a["id"], option_with(ten_day_spec(ONLY), rows10, "Ten days")["id"]
def week(cl, a, b, view="class", name=None, **kw):
    return cl.get(f"/api/options/week?a={a}&b={b}&view={view}" + (f"&name={name}" if name is not None else ""))
@contextlib.contextmanager
def nothing_published():
    old = store.PUB; store.PUB = os.path.join(tempfile.mkdtemp(), "none"); store._cache.update(stamp=None, value=None)
    try: yield
    finally: store.PUB = old; store._cache.update(stamp=None, value=None)

def test_two_weeks_come_back_each_on_its_own_days():
    A5, B10 = two_options(); r = READER.get(f"/api/options/week?a=o:{A5}&b=o:{B10}&view=class&name={CLASSES[0]}"); assert r.status_code == 200, r.get_json(); j = r.get_json()
    assert len(j["a"]["week"]["days"]) == 5 and len(j["b"]["week"]["days"]) == 10 and j["gone"] is False and j["view"] == "class" and j["name"] == CLASSES[0]
    assert j["a"]["week"]["days"] == WEEKDAYS and j["b"]["week"]["days"][0] == "Odd Mon" and j["a"]["src"] == f"o:{A5}" and j["a"]["label"].startswith("Five days (")
    assert all(c["m0"] < c["m1"] and c["kind"] in ("lesson", "break", "staff") for side in "ab" for c in j[side]["week"]["cells"])
    la = [c for c in j["a"]["week"]["cells"] if c["kind"] == "lesson"]; lb = [c for c in j["b"]["week"]["cells"] if c["kind"] == "lesson"]
    assert la and lb and la[0]["m1"] - la[0]["m0"] == 30 and lb[0]["m1"] - lb[0]["m0"] == 40, (la[0], lb[0])   # the periods are 30 and 40 minutes
    assert la[0]["title"] and TEACHERS[0] in la[0]["detail"], la[0]
    assert [x["src"] for x in j["sources"]] == [f"o:{B10}", f"o:{A5}"], "newest first"

def test_a_name_only_one_side_has():
    A5, B10 = two_options(); j = c.get(f"/api/options/week?a=o:{A5}&b=o:{B10}&view=teacher&name={ONLY.replace(' ', '%20')}").get_json()
    assert j["name"] == ONLY and j["a"]["week"] is None and j["b"]["week"]["cells"] and ONLY in j["names"]
    assert j["names"][:len(options.names_of(f"o:{A5}")["teacher"])] == options.names_of(f"o:{A5}")["teacher"] and j["names"][-1] == ONLY   # a's names, then those only b has
    j = c.get(f"/api/options/week?a=o:{B10}&b=o:{A5}&view=teacher&name={ONLY.replace(' ', '%20')}").get_json(); assert j["a"]["week"] and j["b"]["week"] is None

def test_the_names_are_the_ones_the_published_page_lists():
    clear(); e = own_option("Own"); n = options.names_of(f"o:{e['id']}"); m = options.model(e["id"])
    assert n["class"] == [x["name"] for x in m["classes"] if any(x["name"] in l["classes"] for l in m["lessons"])]
    assert TEACHERS[1] in n["teacher"] and TEACHERS[0] in n["teacher"] and n["room"] == [] , n   # a teacher with only a teacher-only period is listed; no lesson names a room
    assert options.week_of(f"o:{e['id']}", "room", "Nowhere") is None and options.week_of(f"o:{e['id']}", "class", "Nobody") is None

def test_a_week_holds_breaks_and_teacher_only_periods():
    clear(); e = own_option("Own"); src = f"o:{e['id']}"
    w = options.week_of(src, "class", CLASSES[0]); kinds = {c["kind"] for c in w["cells"]}
    assert "break" in kinds and "lesson" in kinds and "staff" not in kinds and {c["title"] for c in w["cells"] if c["kind"] == "break"} <= {"Assembly", "Recess", "Lunch"}
    t = options.week_of(src, "teacher", TEACHERS[1]); st = [c for c in t["cells"] if c["kind"] == "staff"]
    assert len(st) == 1 and st[0]["title"] == "Option staff meeting" and st[0]["detail"] == "Hall" and (st[0]["d"], st[0]["m0"], st[0]["m1"]) == (0, 480, 540), st
    assert not [c for c in options.week_of(src, "teacher", TEACHERS[0])["cells"] if c["kind"] == "staff"]
    e2 = add_pair(RROWS, "Rooms"); r = options.week_of(f"o:{e2['id']}", "room", ROOM)
    assert r is not None and [c for c in r["cells"] if c["kind"] == "lesson"] and not [c for c in r["cells"] if c["kind"] == "staff"], r

def publish_clean():
    save_draft([dict(ROWS[0], p=2), dict(ROWS[1], p=3, teachers=[TEACHERS[1]])]); assert draft.info()["critical"] == 0
    r = c.post("/api/draft/publish"); assert r.status_code == 200, r.get_json()

def test_nothing_to_compare_with():
    clear(); add_pair(ROWS, "only")
    with nothing_published():
        for cl in (c, READER):
            r = cl.get(f"/api/options/week?a=o:x&b=published"); assert r.status_code == 400 and r.get_json() == {"error": "There is nothing to compare with yet."}, r.get_json()
        assert [x["src"] for x in options.sources()][0].startswith("o:") and len(options.sources()) == 1
    clear()
    with nothing_published(): assert c.get("/api/options/week").status_code == 400

def test_published_is_a_side():
    clear(); e = add_pair(ROWS, "Plan"); publish_clean(); src = options.sources()
    assert [x["src"] for x in src] == ["published", f"o:{e['id']}"] and src[0]["label"] == "Published timetable"
    for cl in (c, READER):   # the right to look at options opens the published side, whatever the role
        j = week(cl, "published", f"o:{e['id']}", name=CLASSES[0]).get_json(); assert j["a"]["src"] == "published" and j["a"]["label"] == "Published timetable" and j["a"]["week"]["cells"], j
    j = c.get("/api/options/week").get_json(); assert j["a"]["src"] == "published" and j["b"]["src"] == f"o:{e['id']}" and j["gone"] is False and j["view"] == "class"   # no choices: the first two
    assert options.names_of("published")["class"] and options.week_of("published", "teacher", TEACHERS[0])["cells"]

def test_published_side_needs_no_live_setup():
    clear(); e = add_pair(ROWS, "Plan"); publish_clean(); real = store.setup_record; real_load = store.load_setup
    store.setup_record = lambda: dict(spec=None, saved_at=None, ts=0, v=0); store.load_setup = lambda: (None, None)
    try:
        r = week(READER, "published", f"o:{e['id']}", name=CLASSES[0]); assert r.status_code == 200 and r.get_json()["a"]["week"]["cells"], r.get_json()
    finally: store.setup_record = real; store.load_setup = real_load

def test_a_deleted_option_falls_back():
    clear(); keep = add_pair(ROWS, "keep"); gone = add_pair(ROWS, "goes"); third = add_pair(ROWS, "third"); options.delete(gone["id"])
    with nothing_published():
        j = week(READER, f"o:{keep['id']}", f"o:{gone['id']}", name=CLASSES[0]).get_json(); assert j["gone"] is True and j["a"]["src"] == f"o:{keep['id']}" and j["b"]["src"] == f"o:{third['id']}", j
        j = week(READER, f"o:{gone['id']}", f"o:{keep['id']}", name=CLASSES[0]).get_json(); assert j["gone"] is True and j["a"]["src"] != f"o:{gone['id']}" and j["b"]["src"] == f"o:{keep['id']}", (j["a"]["src"], j["b"]["src"])
        j = week(READER, "zzz", "o:../..", view="bogus").get_json(); assert j["gone"] is True and j["view"] == "class" and j["a"]["src"] != j["b"]["src"]
        j = c.get("/api/options/week").get_json(); assert j["gone"] is False   # nothing asked for is not something that went

def test_an_option_that_turns_unreadable_after_the_list_falls_back():
    clear(); a = add_pair(ROWS, "a"); b = add_pair(ROWS, "b"); third = add_pair(ROWS, "c"); real = options.model_of
    def model_of(src):
        if src == f"o:{b['id']}": raise ValueError(options.UNREADABLE)
        return real(src)
    options.model_of = model_of
    try:
        with nothing_published():
            j = week(READER, f"o:{a['id']}", f"o:{b['id']}", name=CLASSES[0]).get_json(); assert j["gone"] is True and j["b"]["src"] == f"o:{third['id']}", j
    finally: options.model_of = real
    open(options.files(b["id"])[1], "wb").write(b"garbage")   # a damaged file is not even listed
    with nothing_published(): assert f"o:{b['id']}" not in [x["src"] for x in options.sources()]
    with nothing_published():
        j = week(READER, f"o:{a['id']}", f"o:{b['id']}", name=CLASSES[0]).get_json(); assert j["gone"] is True and j["b"]["src"] == f"o:{third['id']}"

def test_a_missing_name_is_the_first_name():
    clear(); a = add_pair(ROWS, "a"); b = add_pair(ROWS, "b")
    with nothing_published():
        j = c.get(f"/api/options/week?a=o:{a['id']}&b=o:{b['id']}&view=class&name=Nobody").get_json(); assert j["name"] == j["names"][0] and j["a"]["week"] is not None
        j = c.get(f"/api/options/week?a=o:{a['id']}&b=o:{b['id']}&view=teacher").get_json(); assert j["name"] == j["names"][0] and j["names"] == options.names_of(f"o:{a['id']}")["teacher"]

def test_week_needs_the_right():
    clear(); a = add_pair(ROWS, "a"); b = add_pair(ROWS, "b")
    for cl, code in ((c, 200), (READER, 200), (BOSS, 200), (TEACHER, 401), (STUDENT, 401), (NOSE, 401)):
        r = week(cl, f"o:{a['id']}", f"o:{b['id']}", name=CLASSES[0]); assert r.status_code == code, (code, r.status_code)

def test_the_compare_page_is_opened_by_its_own_address():
    for cl in (c, READER):
        r = cl.get("/options/compare"); html = r.get_data(as_text=True); assert r.status_code == 200 and "Compare two timetables" in html and "/static/options-compare.js" in html and "/static/optionsview.js" in html, r.status_code
    for cl in (TEACHER, NOSE): r = cl.get("/options/compare"); assert r.status_code == 302 and r.headers["Location"].endswith("/login"), r.status_code
    clear(); e = add_pair(ROWS, "x"); assert c.get(f"/options/{e['id']}").status_code == 200   # the page of an option is still reached

def test_a_week_holds_nothing_of_the_students_or_the_planning_data():
    clear(); spec = copy.deepcopy(SPEC); spec["teachers"] = [dict(t, allowance=987) if t["name"] == TEACHERS[0] else t for t in spec["teachers"]]
    spec["classes"] = [dict(x, size=4321) if x["class"] == CLASSES[0] else x for x in spec["classes"]]
    spec["staff_periods"] = [dict(_id="o1", name="Option staff meeting", all=False, depts=[], teachers=[TEACHERS[0]], week="Both", days=[DAYS[0]], times=["08:00", "09:00"], place="Hall")]
    spec["students"] = [dict(x, groups=["1CL1", "1CL2"]) if i == 0 else x for i, x in enumerate(SPEC["students"])]
    rows = RROWS + [dict(id=11, day=DAYS[3], p=2, n=1, level=LEVEL, classes=[CLASSES[0]], subject=SUBJ, group="1CL1", teachers=[TEACHERS[0]], room=ROOM)]
    e = option_with(spec, rows, "Own"); other = add_pair(ROWS, "other"); m = options.model(e["id"]); assert m["students"] and m["teacher_ix"][TEACHERS[0]]["allowance"] == 987
    for view, name in (("class", CLASSES[0]), ("teacher", TEACHERS[0]), ("room", ROOM)):
        for cl in (c, READER):
            r = week(cl, f"o:{e['id']}", f"o:{other['id']}", view, name.replace(" ", "%20")); assert r.status_code == 200, r.get_json()
            j = r.get_json(); assert j["a"]["week"] and j["a"]["week"]["cells"], (view, j["a"]["week"]); text = json.dumps(j)
            for s in m["students"]: assert s["id"] not in text and s["name"] not in text, (view, s)
            assert "987" not in text and "4321" not in text, view
            assert set(j["a"]["week"]) == {"days", "cells"} and all(set(x) == {"d", "m0", "m1", "kind", "title", "detail"} for x in j["a"]["week"]["cells"]), view
    assert [x for x in options.week_of(f"o:{e['id']}", "teacher", TEACHERS[0])["cells"] if x["kind"] == "staff"]

def test_looking_at_two_weeks_changes_nothing():
    clear(); e = add_pair(ROWS, "x"); f = add_pair(ROWS, "y"); snap = tree_hash(DATA, skip="options")
    for cl in (c, READER): assert week(cl, f"o:{e['id']}", f"o:{f['id']}", name=CLASSES[0]).status_code == 200
    assert tree_hash(DATA, skip="options") == snap

# ------------------------------------------------------------------------------------------------ after the whole-branch review
import traceback  # noqa: E402
SAFE = "Could not do that. Try again."
@contextlib.contextmanager
def patched(obj, name, f):
    real = getattr(obj, name); setattr(obj, name, f)
    try: yield
    finally: setattr(obj, name, real)
def oserror(*a, **k): raise OSError("/secret/path/x")
@contextlib.contextmanager
def logged():
    """what the app logs as a fault, kept here rather than printed"""
    got = []; A.app.logger.exception = lambda *a, **k: got.append(traceback.format_exc())
    try: yield got
    finally: del A.app.logger.exception

def test_a_fault_never_puts_a_server_path_in_a_sentence():
    clear(); save_draft(DROWS); e = add_pair(ROWS, "x"); add_pair(ROWS, "y")
    def said(r):
        t = r.get_data(as_text=True); assert r.status_code == 400 and r.get_json() == {"error": SAFE} and "/secret" not in t, (r.status_code, t)
    with logged() as got:
        for where in ("model_from_files", "write_db"):   # reading the files, and writing the option's own copy
            with patched(options, where, oserror): said(post_pair(c, ROWS, "z"))
        with patched(options, "sources", oserror):
            for cl in (c, READER): said(week(cl, "", ""))
        with patched(options, "files", oserror): said(c.get(f"/api/options/{e['id']}/download?file=timetable"))
        with patched(options, "to_draft", oserror): said(c.post(f"/api/options/{e['id']}/work"))
    assert len(got) == 6 and all("/secret/path/x" in x for x in got), got   # the detail goes to the server log
    assert count_folders() == 2

def test_work_on_this_one_puts_no_server_path_in_a_sentence():
    clear(); save_draft(DROWS); e = add_pair(OTHER_ROWS, "Other"); up = draft.summary()["upload_id"]
    def save(*a, **k):   # as draft.save words a file it could not open
        try: raise OSError("/secret/path/x")
        except OSError as x: raise ValueError(f"Could not read the files: {x}")
    with patched(draft, "save", save): r = c.post(f"/api/options/{e['id']}/work")
    assert r.status_code == 400 and r.get_json() == {"error": options.UNREADABLE} and draft.summary()["upload_id"] == up, r.get_json()

def test_a_long_file_name_is_cut_to_120():
    clear(); fn = "y" * 300 + ".xlsx"
    r = c.post("/api/options", data=dict(setup=(io.BytesIO(setup_bytes(SPEC)), "s.xlsx"), timetable=(io.BytesIO(workbook(ROWS)), fn), name="Long"), content_type="multipart/form-data")
    j = r.get_json(); assert r.status_code == 200 and j["source"] == fn[:120], j
    assert options.listing()[0]["source"] == fn[:120] and lines()[0] == f"Added timetable option “Long” ({fn[:120]})"

def test_history_lines_about_options_stay_with_the_committee():
    clear(); assert post_pair(c, ROWS, "Zebra Plan Q7").status_code == 200
    for cl in (READER, TEACHER):
        h = cl.get("/api/history?limit=500"); assert h.status_code == 200 and "Zebra Plan Q7" not in h.get_data(as_text=True), h.status_code
    got = [e for e in c.get("/api/history?limit=500").get_json()["entries"] if "Zebra Plan Q7" in e.get("text", "")]
    assert len(got) == 1 and got[0]["text"] == "Added timetable option “Zebra Plan Q7” (timetable.xlsx)" and "back" not in got[0], got   # nothing to put back

NOT_ON_THE_DAYS = "None of this timetable's lessons are on the days of steps 1 to 7, so it cannot be made the draft."
def test_work_on_an_option_with_none_of_its_days_says_why():
    clear(); save_draft(DROWS); e = option_with(ten_day_spec(), [dict(r, day="Odd " + r["day"]) for r in DROWS], "Ten only")
    n = versions.count(); up = draft.summary()["upload_id"]; was = live_setup_bytes(); ls = len(lines())
    r = c.post(f"/api/options/{e['id']}/work"); assert r.status_code == 400 and r.get_json() == {"error": NOT_ON_THE_DAYS}, r.get_json()
    raises(ValueError, lambda: options.to_draft(e["id"], live_spec(), "T"), NOT_ON_THE_DAYS)
    assert versions.count() == n and draft.summary()["upload_id"] == up and live_setup_bytes() == was and len(lines()) == ls and options.get(e["id"])

def test_work_on_an_option_that_partly_fits_says_how_many_did_not_come_across():
    clear(); save_draft(DROWS); sp = copy.deepcopy(SPEC)
    for lv in sp["day_structure"]: sp["day_structure"][lv]["Sat"] = sp["day_structure"][lv][DAYS[0]]
    e = option_with(sp, DROWS + [dict(DROWS[0], id=4, day="Sat")], "Six days"); own = len(options.model(e["id"])["lessons"])
    r = c.post(f"/api/options/{e['id']}/work"); j = r.get_json(); assert r.status_code == 200 and j["dropped"] == 1 and j["kept"], j
    assert len(draft.model_now()[0]["lessons"]) == own - 1 and draft.info()["source"] == "Six days"
    out = {}; options.to_draft(e["id"], live_spec(), "T", out=out); assert out == dict(dropped=1), out
    e2 = add_pair(OTHER_ROWS, "Fits"); r = c.post(f"/api/options/{e2['id']}/work"); assert r.status_code == 200 and r.get_json()["dropped"] == 0

def test_the_page_script_hands_await_no_thenable():
    """found in a browser on 2026-12-15: the question window's go() returned {text, ok, then}; await called then at once, so the page left before its sentence showed"""
    import re
    js = open(os.path.join(ROOT, "static", "options.js"), encoding="utf-8").read()
    assert not re.search(r"[{,]\s*then\s*:", js), "an object with a field called then is a promise to await"
    assert "next: step8" in js and "d.next" in js

def test_a_teachers_own_name_cannot_blank_the_published_page():
    """the staff page writes the signed-in teacher's name into the data script after render_html: the same two escapes"""
    import json as J
    for name in ("<!--<script>x", "a</script>b", "<!-- <SCRIPT", 'q"uote\\'):
        t = A._me_text(name); assert "<!--" not in t and "</" not in t and J.loads(t) == name, t
    for name in ("Tara Teacher", "O'Neil & Co", "陈老师", "a < b"):   # ordinary names: the bytes are as before
        assert A._me_text(name) == J.dumps(name, ensure_ascii=False).replace("</", "<\\/"), name

def test_a_reader_without_the_students_sees_the_same_study_boxes():
    """a group is free by its listed students: the page made without them has the committee's boxes, and names none of them"""
    import copy, json
    from ttgen import export, reader
    from ttgen.samples import secondary
    sp = secondary(); sp["school"].update(start_time="07:40", period_minutes=20, periods_per_day=26)
    sp["students"] = [dict(id="X1", name="Pupil One", level="Sec 1", groups=["G A", "SCI 1"], **{"class": "1A"})]
    sp["study_periods"] = [dict(_id="s1", name="Self-study", classes=["1A"], groups=["G A"], week="Both", days=["Tue"], times=["09:40", "10:40"])]
    reader.derive(sp); days = list(sp["day_structure"]["Sec 1"]); odd, even = days.index("Odd Tue"), days.index("Even Tue")
    m = export._model(sp, days, [dict(id=1, d=odd, p=6, n=1, level="Sec 1", block="", classes=["1A"], subject="Science", group="SCI 1", teachers=[], room="", ext=False, rain="")])
    keys, whole = set(m), copy.deepcopy(m["students"]); data = lambda h: json.loads(re.search(r"<script>const DATA = (.*?), NAMES = /\*__NAMES__\*/null;[^<]*</script>", h, re.S).group(1).replace("<\\/", "</"))
    with patched(options, "get", lambda oid: dict(name="Plan A")), patched(options, "model", lambda oid: m):
        full, tick = data(options.page("x", True)), data(options.page("x", False, tabs=["classes"]))
    assert [r[0] for r in full["study"]] == [even] and tick["study"] == full["study"], (full["study"], tick.get("study"))
    assert tick["students"] == [] and "Pupil One" not in json.dumps(tick)
    assert set(m) == keys and m["students"] == whole, "the cached model is as it was"

if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in tests: f()
    print(f"{len(tests)} checks passed")
