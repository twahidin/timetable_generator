"""Plain-assert tests for the special timetable review (what it does to the main timetable), the check after a main publish and
renamed teachers: .venv/bin/python tests/test_specials_review.py"""
import copy, os, pickle, re, secrets, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TELEGRAM_BOT_TOKEN", "HEADS_CODE"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store  # noqa: E402
from datetime import date  # noqa: E402
from exams import relief_links as RL, schedules as SC  # noqa: E402
from relief import absences as AB, lessons as LS, settings as RS  # noqa: E402
from specials import files as SF, overlay as OV, review as RV, rules as R  # noqa: E402
from specials_fixture import sp, approve_now, school, CAL, MAKER, APPROVER, OTHER, NOW  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PUB = school()
M = PUB["model"]
ISO, DAY = "2026-10-05", "Odd Mon"
TODAY = date(2026, 10, 1)
LS.today = A._exams_today = lambda: TODAY            # the dates here are made up: the real clock never reaches them
NAME = "Orientation week"

def publish_main(model=M, stamp="30 Sep 2026, 10:00"):
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(model, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at=stamp))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    store._cache.update(stamp=None, value=None)

def _fresh():
    for d in (SF.DIR, AB.DIR, SC.DIR): shutil.rmtree(d, ignore_errors=True)
    store._cache.update(stamp=None, value=None)

def row_of(pick):
    rows = sorted((i for i, x in enumerate(M["lessons"]) if x["d"] == 0 and pick(x)), key=lambda i: M["lessons"][i]["p"])
    assert rows, "no such lesson in the sample"
    return rows[0]

MATHS_4A = row_of(lambda x: x["classes"] == ["4A"] and x["p"] == 1 and x["n"] == 2)
CUT = row_of(lambda x: len(x["classes"]) == 2 and x["n"] == 3)
WHO = M["lessons"][MATHS_4A]["teachers"][0]
# a main lesson that no Sec 3 class is in, running in period 5 (index 4) with a room: the special lesson's room clash
ROOMY = row_of(lambda x: not {"3A", "3B"} & set(x["classes"]) and x["room"] and x["p"] <= 4 < x["p"] + x["n"])
ROOM = M["lessons"][ROOMY]["room"]

def pending(s):
    """a draft saved and the review laid from the published timetables as the approver's page reads it"""
    return RV.review(s, store.published(), CAL, [])

publish_main()


def three_lessons(**over):
    s = sp(PUB, first=ISO, last=ISO, **over)       # Sec 3, empty: every Sec 3 cell of 5 Oct changed
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO], room="Hall"))
    R.put_lesson(s, M, CAL, dict(date=ISO, p=3, n=2, name="House games", classes=["3B"], teachers=[MAKER], room="Court"))
    R.put_lesson(s, M, CAL, dict(date=ISO, p=4, n=1, name="Quiz", classes=["3A"], teachers=[OTHER], room=ROOM))
    return s


@t
def review_counts():
    _fresh()
    s = three_lessons()
    before = copy.deepcopy(s)
    r = pending(s)
    assert s == before and SF.all_saved() == [], "the review writes nothing"
    assert set(r) == {"lessons", "made_way", "freed", "relief", "rooms", "told", "refused"}, sorted(r)
    assert r["lessons"] == 3, r["lessons"]
    mains = [x for x in M["lessons"] if x["d"] == 0 and {"3A", "3B"} & set(x["classes"])]
    assert r["made_way"] == len(mains) == 5, (r["made_way"], len(mains))
    # relief: 4A's period 2-3 lesson goes on while its teacher is at the Welcome talk
    x = M["lessons"][MATHS_4A]
    assert r["relief"] == [dict(teacher=WHO, date=ISO, p=x["p"], n=x["n"], classes=["4A"], subject=x["subject"])], r["relief"]
    told = r["told"][ISO]
    want = "%s: Welcome talk with 3A in period 3, and 4A %s on the main timetable then: relief needed." % (WHO, x["subject"])
    assert want in told, told
    assert RV.RELIEF_NEEDED.format(teacher=WHO, name="Welcome talk", classes="3A", p=3, main="4A " + x["subject"]) == want
    # the room a main lesson uses then
    assert r["rooms"] == [ROOM], r["rooms"]
    assert "%s: Quiz in period 5, and %s uses it on the main timetable then." % (ROOM, RV._main(M["lessons"][ROOMY])) in told, told
    # an empty changed cell: 3A has nothing in period 4 (index 3)
    assert "3A has nothing in period 4: the class is free then." in told, told
    assert "3A has nothing in period 3: the class is free then." not in told, "a special lesson holds it"
    # the first line says who is freed; period order after it
    assert told[0].startswith("%d main lessons make way. Free then: " % len(mains)), told[0]
    free = sorted({n for x in mains for n in x["teachers"] if x["classes"] != ["3A", "4A"]})
    assert r["freed"][ISO] == free and M["lessons"][8]["teachers"][0] not in free, (r["freed"], free)
    assert told[0].endswith("Free then: %s." % RV._names(free)), told[0]
    order = [int(re.search(r"periods? (\d+)", l).group(1)) for l in told[1:]]      # a line's first period ("period 4", "periods 6 to 11")
    assert order == sorted(order) and len(order) == len(told) - 1, order
    assert r["refused"] == R.refusals(s, M, CAL, []) == [], r["refused"]


@t
def made_way_words():
    assert RV.made_way_line(1, []) == "1 main lesson makes way."
    assert RV.made_way_line(2, ["Mr A"]) == "2 main lessons make way. Free then: Mr A."
    assert RV.made_way_line(3, ["Mr A", "Ms B"]) == "3 main lessons make way. Free then: Mr A and Ms B."


@t
def cut_line():
    """Review Focus 1: the middle period of a three-period lesson changed for both classes: it still runs for periods 1 and 3"""
    _fresh()
    L = M["lessons"][CUT]
    s = sp(PUB, first=ISO, last=ISO, start="main")
    for c in L["classes"]:
        R.set_cells(s, M, CAL, ISO, c, [L["p"] + 1], kept=False)
    r = pending(s)
    a, b = L["p"] + 1, L["p"] + L["n"]
    for c in L["classes"]:
        want = "%s %s, periods %d to %d: only periods %d and %d run." % (c, L["subject"], a, b, a, b)
        assert want in r["told"][ISO], (want, r["told"][ISO])
    # the lesson is cut, not gone: its teacher is not freed
    assert L["teachers"][0] not in (r["freed"].get(ISO) or []), r["freed"]
    one = RV.cut_line("3A", "Maths", 8, 8, [8])
    assert one == "3A Maths, periods 8 to 8: only period 8 runs.", one


@t
def checked_again_after_publish():
    """Review Focus 3: period 3 (index 2) of 3A's Odd Mon stops being lesson time in a main publish: the special lesson there is
    named, the laid timetable leaves it out and its teacher's 4A lesson goes from the backup"""
    _fresh()
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, in_charge=OTHER)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO], room="Hall"))
    approve_now(s)
    SF.save(s, MAKER)
    pub = store.published()
    assert RV.checked_again(SF.load(s["id"]), pub, CAL) == [], "nothing changed: nothing to say"
    RL.sync_all(pub, CAL, TODAY)
    rid = AB.exams_records(s["id"])[0]["id"]
    m2 = copy.deepcopy(M)
    m2["grid"]["Sec 3"] = ["LL." + "L" * 8 + "." + "L" * 14] + m2["grid"]["Sec 3"][1:]
    try:
        publish_main(m2, stamp="2 Oct 2026, 10:00")
        pub = store.published()
        lines = RV.checked_again(SF.load(s["id"]), pub, CAL)
        assert lines == ["Checked again for the timetable published on 2 Oct 2026, 10:00:",
                         "Welcome talk on Mon 5 Oct, period 3: no longer lesson time for 3A."], lines
        assert [x for x in OV.day_lessons(pub.on(ISO), ISO) if x.get("special")] == [], "the laid model leaves it out"
        RL.sync_all(pub, CAL, TODAY)
        gone = AB.load(rid)["cancelled"]
        assert gone and gone["why"] == "The special timetable changed.", gone
        # a class gone from the setup
        m3 = copy.deepcopy(m2)
        m3["classes"] = [c for c in m3["classes"] if c["name"] != "3A"]
        m3["class_ix"] = {c["name"]: c for c in m3["classes"]}
        publish_main(m3, stamp="3 Oct 2026, 10:00")
        lines = RV.checked_again(SF.load(s["id"]), store.published(), CAL)
        assert lines[1:] == ["Welcome talk on Mon 5 Oct, period 3: 3A is no longer on the timetable."], lines
        # a room or teacher no longer in the setup is kept as written, not named
        m4 = copy.deepcopy(M)
        m4["rooms"], m4["room_ix"] = [], {}
        m4["teachers"] = [x for x in m4["teachers"] if x["name"] != WHO]
        m4["teacher_ix"] = {x["name"]: x for x in m4["teachers"]}
        publish_main(m4, stamp="4 Oct 2026, 10:00")
        assert RV.checked_again(SF.load(s["id"]), store.published(), CAL) == []
    finally:
        publish_main()


@t
def renames_reach_specials():
    _fresh()
    s = sp(PUB, first=ISO, last=ISO, in_charge="Ms Old Name")
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=["Ms Old Name", OTHER], room="Hall"))
    approve_now(s)
    s = SF.save(s, MAKER)
    other = SF.save(sp(PUB, name="Untouched", first=ISO, last=ISO), MAKER)
    s2 = dict(s)
    s2["lessons"] = [dict(x, teachers=["Ms Old Name"]) for x in s["lessons"]]
    s2["status"] = "changes"
    s2["sent_fp"] = R.fp(s2)          # sent again with the old name in it: a rename keeps it sent
    SF.save(s2, MAKER)
    assert SF.rename_teachers([("Ms Old Name", "Ms New Name")]) == 1
    got = SF.load(s["id"])
    assert got["lessons"][0]["teachers"] == ["Ms New Name"], got["lessons"]
    assert got["approved"]["lessons"][0]["teachers"] == ["Ms New Name", OTHER], got["approved"]["lessons"]
    assert got["in_charge"] == "Ms New Name" and got["status"] == "changes" and got["approved_at"] == s["approved_at"]
    assert got["sent_fp"] == R.fp(got), "still the one that was sent: no new approval"
    assert R.as_approved(got)["in_charge"] == "Ms New Name"
    assert SF.load(other["id"])["rev"] == other["rev"], "a record without the name is not saved"
    assert SF.rename_teachers([("Ms Old Name", "Ms New Name")]) == 0
    assert SF.rename_teachers([]) == 0


def client(keys):
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(keys)
    return c

committee = client(dict(role="committee"))


@t
def the_get_carries_the_review():
    _fresh()
    s = SF.save(three_lessons(), MAKER)
    r = committee.get("/api/specials/%s?date=%s" % (s["id"], ISO))
    assert r.status_code == 200, r.get_json()
    rv = r.get_json()["review"]
    assert rv["lessons"] == 3 and rv["made_way"] == 5 and rv["refused"] == [], rv
    assert len(rv["relief"]) == 1 and rv["told"][ISO], rv
    assert SF.load(s["id"])["rev"] == s["rev"], "reading it saved nothing"
    # a record that is refused says why, and the review still comes
    bad = SF.load(s["id"]); bad["lessons"][1]["teachers"] = [MAKER]; bad["lessons"][2]["teachers"] = [MAKER]
    SF.save(bad, MAKER)
    rv = committee.get("/api/specials/%s?date=%s" % (s["id"], ISO)).get_json()["review"]
    assert rv["refused"] == ["%s is in two special lessons at once (Mon 5 Oct, period 5)." % MAKER], rv["refused"]


@t
def a_main_publish_checks_approved_ones_and_follows_renames():
    """draft_publish: the renames and the check under the specials lock alone, then the relief sync on a fresh read (the backup
    of the 4A lesson is the renamed teacher's)"""
    _fresh()
    NEW = WHO + " Jr"
    s = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, in_charge=WHO)
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO], room="Hall"))
    R.put_lesson(s, M, CAL, dict(date=ISO, p=5, n=1, name="Quiz", classes=["3A"], teachers=["Ms Ghost Old"], room="Hall"))
    approve_now(s)
    SF.save(s, MAKER)
    waiting = sp(PUB, name="Not approved yet", first=ISO, last=ISO)
    SF.save(waiting, MAKER)
    RL.sync_all(store.published(), CAL, TODAY)
    first = AB.exams_records(s["id"])
    assert [b["teacher"] for b in first] == [WHO], first
    m2 = copy.deepcopy(M)                                # the next publish: WHO is NEW everywhere
    for x in m2["lessons"]:
        x["teachers"] = [NEW if n == WHO else n for n in x["teachers"]]
    for x in m2["teachers"]:
        if x["name"] == WHO: x["name"] = NEW
    m2["teacher_ix"] = {x["name"]: x for x in m2["teachers"]}
    for x in (m2.get("setup") or {}).get("teachers") or []:
        if x.get("name") == WHO: x["name"] = NEW
    real = (A.draft.publish, A._rename_pairs, A.renames.refusal, A._apply_renames)
    A.draft.publish = lambda by=None: publish_main(m2, stamp="2 Oct 2026, 10:00") or dict(ok=True)
    A._rename_pairs = lambda: [dict(old=WHO, new=NEW), dict(old="Ms Ghost Old", new="Ms Ghost New")]   # the second is not on the new timetable
    A.renames.refusal = lambda *a, **k: None
    A._apply_renames = lambda *a, **k: []
    try:
        r = committee.post("/api/draft/publish", json=dict(renames=[dict(old=WHO, new=NEW, choice="same"), dict(old="Ms Ghost Old", new="Ms Ghost New", choice="same")]))
        assert r.status_code == 200, r.get_json()
    finally:
        A.draft.publish, A._rename_pairs, A.renames.refusal, A._apply_renames = real
        publish_main()
    got = SF.load(s["id"])
    assert got["checked"] == dict(published_at="2 Oct 2026, 10:00", lines=[]), got["checked"]
    assert got["lessons"][0]["teachers"] == [NEW] and got["approved"]["lessons"][0]["teachers"] == [NEW] and got["in_charge"] == NEW
    assert got["lessons"][1]["teachers"] == ["Ms Ghost Old"], "a pair whose new name is not on the timetable is not applied"
    assert SF.load(waiting["id"]).get("checked") in ({}, None), "only an approved copy is checked"
    live = AB.exams_records(s["id"])
    assert [(b["teacher"], b["by"]) for b in live] == [(NEW, NEW)], live
    assert not any(y.get("special") for y in live[0]["lessons"]), "the special lesson itself is never sent"
    assert [y["key"] for y in live[0]["lessons"]] == [RL.key_of(M, MATHS_4A, ISO, DAY)], live[0]["lessons"]


@t
def different_person_keeps_the_name():
    """a "different" choice leaves the special lesson's teacher and in_charge as written; "same" renames them"""
    on = {"Ms New", "Mr Other New"}
    pairs = [dict(old="Ms Old", new="Ms New"), dict(old="Mr Other Old", new="Mr Other New"), dict(old="Ms Gone", new="Ms Nowhere")]
    choices = {("Ms Old", "Ms New"): "same", ("Mr Other Old", "Mr Other New"): "different", ("Ms Gone", "Ms Nowhere"): "same"}
    assert A._same_pairs(pairs, choices, on) == [("Ms Old", "Ms New")]
    assert A._same_pairs(pairs, {}, on) == [] and A._same_pairs([], choices, on) == []
    _fresh()
    s = sp(PUB, first=ISO, last=ISO, in_charge="Mr Other Old")
    R.put_lesson(s, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=["Mr Other Old"], room="Hall"))
    approve_now(s)
    SF.save(s, MAKER)
    assert SF.rename_teachers(A._same_pairs(pairs, choices, on)) == 0
    got = SF.load(s["id"])
    assert got["lessons"][0]["teachers"] == ["Mr Other Old"] and got["in_charge"] == "Mr Other Old", got
    assert got["approved"]["lessons"][0]["teachers"] == ["Mr Other Old"]
    assert SF.rename_teachers(A._same_pairs(pairs, {**choices, ("Mr Other Old", "Mr Other New"): "same"}, on)) == 1
    got = SF.load(s["id"])
    assert got["lessons"][0]["teachers"] == ["Mr Other New"] and got["in_charge"] == "Mr Other New"


@t
def a_fault_after_a_good_publish_is_logged_never_a_500():
    """I6: one record whose rename raises (a lesson that is not a lesson) and one whose check raises (a period that is not a number),
    both written straight to their files: the publish answers 200, the others are renamed and checked, and a fault in the sync
    after it is a WARNING too"""
    import contextlib, io
    _fresh()
    NEW = WHO + " Jr"
    good = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO, in_charge=WHO)
    R.put_lesson(good, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO], room="Hall"))
    approve_now(good); SF.save(good, MAKER)
    unchecked = sp(PUB, name="Cannot be checked", who={"classes": ["3B"]}, first=ISO, last=ISO)
    R.put_lesson(unchecked, M, CAL, dict(date=ISO, p=2, n=1, name="Quiz", classes=["3B"], teachers=[OTHER], room="Hall"))
    approve_now(unchecked); unchecked["approved"]["lessons"][0]["p"] = "2"; SF.save(unchecked, MAKER)
    unrenamed = sp(PUB, name="Cannot be renamed", first=ISO, last=ISO, in_charge=WHO)
    unrenamed["lessons"] = ["not a lesson"]; SF.save(unrenamed, MAKER)
    m2 = copy.deepcopy(M)
    for x in m2["lessons"]:
        x["teachers"] = [NEW if n == WHO else n for n in x["teachers"]]
    for x in m2["teachers"]:
        if x["name"] == WHO: x["name"] = NEW
    m2["teacher_ix"] = {x["name"]: x for x in m2["teachers"]}
    for x in (m2.get("setup") or {}).get("teachers") or []:
        if x.get("name") == WHO: x["name"] = NEW
    real = (A.draft.publish, A._rename_pairs, A.renames.refusal, A._apply_renames, A._relief_sync)
    A.draft.publish = lambda by=None: publish_main(m2, stamp="2 Oct 2026, 10:00") or dict(ok=True)
    A._rename_pairs = lambda: [dict(old=WHO, new=NEW)]
    A.renames.refusal = lambda *a, **k: None
    A._apply_renames = lambda *a, **k: []
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            r = committee.post("/api/draft/publish", json=dict(renames=[dict(old=WHO, new=NEW, choice="same")]))
            assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
            got = SF.load(good["id"])
            assert got["checked"] == dict(published_at="2 Oct 2026, 10:00", lines=[]), got["checked"]
            assert got["in_charge"] == NEW and got["lessons"][0]["teachers"] == [NEW], ("renamed though another record could not be", got["in_charge"], got["lessons"])
            assert SF.load(unchecked["id"]).get("checked") in ({}, None), "its check raised: nothing saved for it"
            assert SF.load(unrenamed["id"])["in_charge"] == WHO
            def broken(*a, **k): raise RuntimeError("made up")
            A._relief_sync = broken
            r = committee.post("/api/draft/publish", json=dict(renames=[dict(old=WHO, new=NEW, choice="same")]))
            assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
    finally:
        A.draft.publish, A._rename_pairs, A.renames.refusal, A._apply_renames, A._relief_sync = real
        publish_main()
    lines = [x for x in err.getvalue().splitlines() if x.startswith("WARNING: ")]
    assert any("RuntimeError" in x for x in lines) and any("TypeError" in x for x in lines), err.getvalue()
    assert not any(x in w for w in lines for x in (good["id"], unchecked["id"], "Cannot be", WHO)), lines


@t
def a_fault_reading_the_special_timetables_still_syncs_relief():
    """R37/R43: when the block that reads the special timetables after a publish faults (here special_files.all_saved), the
    publish still answers 200, the fault is one WARNING line, and the fresh read and the relief sync still run (saved = [])"""
    import contextlib, io
    _fresh()
    good = sp(PUB, who={"classes": ["3A"]}, first=ISO, last=ISO)
    R.put_lesson(good, M, CAL, dict(date=ISO, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO], room="Hall"))
    approve_now(good); SF.save(good, MAKER)
    synced = []
    real = (A.draft.publish, A._rename_pairs, A._relief_sync, A.special_files.all_saved)
    A.draft.publish = lambda by=None: publish_main(stamp="2 Oct 2026, 10:00") or dict(ok=True)
    A._rename_pairs = lambda: []
    A._relief_sync = lambda pub, s=None: synced.append((pub["meta"].get("published_at"), s))
    def broken():     # only the read inside _after_publish's block faults: store.published() reads the same files to lay them
        if sys._getframe(1).f_code.co_name == "_after_publish": raise RuntimeError("made up")
        return real[3]()
    A.special_files.all_saved = broken
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            r = committee.post("/api/draft/publish", json=dict(renames=[]))
    finally:
        A.draft.publish, A._rename_pairs, A._relief_sync, A.special_files.all_saved = real
        publish_main()
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True)[:300])
    assert synced == [("2 Oct 2026, 10:00", None)], ("the sync ran once, on the fresh read", synced)
    lines = [x for x in err.getvalue().splitlines() if x.startswith("WARNING: ")]
    assert any("could not be read" in x and "RuntimeError" in x for x in lines), err.getvalue()
    assert SF.load(good["id"]).get("checked") in ({}, None), "nothing was checked: nothing could be read"


_fresh()
@t
def free_periods_in_a_row_are_one_line():
    """M5: a class's free periods in a row are one line ("periods {a} to {b}"); one alone keeps FREE. 3A holds the Welcome talk in
    period 3 and the Quiz in period 5; period 12 is not lesson time; 3B holds House games in periods 4 and 5"""
    _fresh()
    told = pending(three_lessons())["told"][ISO]
    free = lambda cls: [l for l in told if l.startswith(cls + " has nothing")]
    assert free("3A") == ["3A has nothing in periods 1 to 2: the class is free then.", "3A has nothing in period 4: the class is free then.",
                          "3A has nothing in periods 6 to 11: the class is free then.", "3A has nothing in periods 13 to 26: the class is free then."], free("3A")
    assert free("3B") == ["3B has nothing in periods 1 to 3: the class is free then.", "3B has nothing in periods 6 to 11: the class is free then.",
                          "3B has nothing in periods 13 to 26: the class is free then."], free("3B")
    assert RV.FREE_SPAN == "{cls} has nothing in periods {a} to {b}: the class is free then." and RV.FREE == "{cls} has nothing in period {p}: the class is free then."
    assert told.index(free("3A")[0]) < told.index(free("3B")[0]) < told.index(free("3A")[1]), "in period order, by each line's first period"


BAND_P = M["lessons"][CUT]["p"]       # the 3A and 3B band: Pure Chemistry (3PC1) and Combined Science (3CS1), periods 7 to 9
def band_case(group, model=M, n=2, classes=("3A", "3B"), p=BAND_P, name="Science fair"):
    """W3, as the walk made it: Change on 3A's band cell, renamed, 3A and 3B ticked; start from the main timetable"""
    pub = dict(PUB, model=model)
    s = sp(pub, first=ISO, last=ISO, start="main")
    R.put_lesson(s, model, CAL, dict(date=ISO, p=p, n=n, name=name, classes=list(classes), teachers=[OTHER], room="Hall", group=group),
                 dict(date=ISO, classes=["3A"], p=p, n=1))
    return RV.review(s, pub, CAL, [])["told"][ISO]

@t
def a_group_left_with_nothing_is_said():
    """W3/R41 (b): a band cell given to a special lesson for one group only (3PC1, what the hidden group did in the walk): the 3CS1
    students of each class have nothing in those periods, said once a class for the periods in a row; a whole-class lesson there
    says nothing of the kind"""
    _fresh()
    L3, L4 = M["lessons"][CUT], next(x for x in M["lessons"] if x["d"] == 0 and x["p"] == BAND_P and x["id"] != M["lessons"][CUT]["id"] and x["classes"] == ["3A", "3B"])
    assert {L3["group"], L4["group"]} == {"3PC1", "3CS1"}, (L3["group"], L4["group"])
    told = band_case("3PC1")
    a, b = BAND_P + 1, BAND_P + 2
    want = ["3A: students in 3CS1 have nothing in periods %d to %d: they are free then." % (a, b), "3B: students in 3CS1 have nothing in periods %d to %d: they are free then." % (a, b)]
    assert [l for l in told if ": students " in l] == want, told
    assert not any("3PC1 have nothing" in l for l in told), "3PC1's students have the special lesson"
    assert RV.GROUP_FREE_SPAN.format(cls="3A", group="3CS1", a=7, b=8) == "3A: students in 3CS1 have nothing in periods 7 to 8: they are free then."
    one = band_case("3PC1", n=1)
    assert "3A: students in 3CS1 have nothing in period %d: they are free then." % a in one and RV.GROUP_FREE == "{cls}: students in {group} have nothing in period {p}: they are free then.", one
    for whole in ("Entire Class", ""):
        told = band_case(whole)
        assert not any(": students " in l for l in told), (whole, told)
    # a changed band cell with nothing in it is said once, as FREE: no second line for its groups
    s = sp(PUB, first=ISO, last=ISO, start="main")
    R.set_cells(s, M, CAL, ISO, "3A", [BAND_P], kept=False)
    told = RV.review(s, PUB, CAL, [])["told"][ISO]
    assert "3A has nothing in period %d: the class is free then." % a in told and not any(": students " in l for l in told), told

@t
def a_whole_class_lesson_given_to_one_group_is_said():
    """W3/R41 (b): 3A's whole-class English (periods 1 to 2) made way for a special lesson of one group only"""
    _fresh()
    eng = next(x for x in M["lessons"] if x["d"] == 0 and x["classes"] == ["3A"] and x["group"] == "Entire Class" and x["p"] == 0)
    told = band_case("3PC1", n=eng["n"], classes=("3A",), p=eng["p"], name="Lab safety")
    want = "3A: students not in 3PC1 have nothing in periods 1 to %d: they are free then." % eng["n"]
    assert want in told and not any("3B: students" in l for l in told), told
    assert RV.REST_FREE_SPAN.format(cls="3A", groups="3PC1", a=1, b=2) == "3A: students not in 3PC1 have nothing in periods 1 to 2: they are free then."
    assert RV.REST_FREE == "{cls}: students not in {groups} have nothing in period {p}: they are free then."

@t
def a_single_group_lesson_moved_keeps_its_group_and_is_not_said():
    """W3: a cell holding exactly one group lesson (the sample has none: Combined Science taken out of a copy of the model): moved
    as its own group, only that group made way, so nobody is left with nothing"""
    _fresh()
    m2 = copy.deepcopy(M)
    m2["lessons"] = [x for x in m2["lessons"] if not (x["d"] == 0 and x["p"] == BAND_P and x["group"] == "3CS1")]
    assert [x["group"] for x in m2["lessons"] if x["d"] == 0 and x["p"] == BAND_P] == ["3PC1"]
    told = band_case("3PC1", model=m2, n=3)
    assert not any(": students " in l for l in told), told
    told = band_case("3XY9", model=m2, n=3)
    assert "3A: students in 3PC1 have nothing in periods %d to %d: they are free then." % (BAND_P + 1, BAND_P + 3) in told, told


print(f"{COUNT} special timetable review tests passed")
