"""Plain-assert tests for the special timetable routes, their rights, approval, history and the top-bar count:
.venv/bin/python tests/test_specials_routes.py"""
import datetime, os, pickle, secrets, shutil, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODE = secrets.token_hex(4)
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TELEGRAM_BOT_TOKEN", "HEADS_CODE"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",
                  COMMITTEE_CODE=CODE, TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, history as H, store  # noqa: E402
from accounts import passwords as PW, people as P, rights as RT  # noqa: E402
from exams import schedules as SC  # noqa: E402
from relief import absences as AB, lessons as LS, settings as RS  # noqa: E402
from specials import files as SF, rules as SR  # noqa: E402
from specials_fixture import school, CAL, MAKER, APPROVER, OTHER  # noqa: E402
EXAM_ONLY = "Mr Test Examonly"   # the Exam committee tick and not the Events committee tick: the exam pages and no special timetable's approving

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

PUB = school()
M = PUB["model"]
D5, D6, D9 = "2026-10-05", "2026-10-06", "2026-10-09"
LS.today = A._exams_today = lambda: datetime.date(2026, 10, 1)      # the dates here are made up: the real clock never reaches them
REV = "Someone changed it since you opened it. Reload the page."
ONLY_EE = "Only the Events committee can approve, send back, withdraw or hand it over."
STRONG = "Sign in with your password to approve."
WITHDRAW_FIRST = "Withdraw it first."
SCHOOL_DAYS = "5 school days"
NO_NEW = "New events are made as special timetables now."
TODAY = RT.school_today()
LAST_DAY = (TODAY + datetime.timedelta(days=30)).isoformat()
YESTERDAY = (TODAY - datetime.timedelta(days=1)).isoformat()
PW_HASH = PW.hash_pw(secrets.token_hex(8))

def publish_main():
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(M, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at="30 Sep 2026, 10:00"))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True)
    store.write_json(RS.PATH, dict(calendar=CAL))
    store._cache.update(stamp=None, value=None)

publish_main()
P.update(lambda d: [d["people"].setdefault(n, {}).update(r) for n, r in {
    MAKER: dict(group="teacher", added=True, username="test.maker", pw=PW_HASH),
    OTHER: dict(group="teacher", added=True, username="test.other", pw=PW_HASH),
    APPROVER: dict(group="teacher", added=True, username="test.approver", pw=PW_HASH, extras=dict(relief=False, exams=None, events=LAST_DAY, admin=False)),
    EXAM_ONLY: dict(group="teacher", added=True, username="test.examonly", pw=PW_HASH, extras=dict(relief=False, exams=LAST_DAY, events=None, admin=False)),
}.items()])

def person(name, via):
    s = dict(who=name, via=via, n=0)
    if via == "password": s["exp"] = time.time() + 3600
    return s

def client(keys):
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(keys)
    return c

maker, other, approver = (client(person(n, "password")) for n in (MAKER, OTHER, APPROVER))
approver_code = client(person(APPROVER, "code"))
exam_only = client(person(EXAM_ONLY, "password"))
committee = client(dict(role="committee"))

def events_until(day):
    P.update(lambda d: d["people"][APPROVER]["extras"].update(events=day))

def fresh():
    for d in (SF.DIR, AB.DIR): shutil.rmtree(d, ignore_errors=True)
    store._cache.update(stamp=None, value=None)

def form(**over):
    return dict(dict(name="Orientation week", who={"levels": ["Sec 3"]}, first="2026-10-05", last="2026-10-09", periods=None, start="empty"), **over)

def make(c=maker, **over):
    r = c.post("/api/specials", json=form(**over))
    assert r.status_code == 201, (r.status_code, r.get_json())
    return r.get_json()

def row_of(model, pick):
    rows = sorted((i for i, x in enumerate(model["lessons"]) if x["d"] == 0 and pick(x)), key=lambda i: model["lessons"][i]["p"])
    assert rows, "no such lesson in the sample"
    return rows[0]

MATHS_4A = row_of(M, lambda x: x["classes"] == ["4A"] and x["p"] == 1 and x["n"] == 2)
FIRST_3A = row_of(M, lambda x: x["classes"] == ["3A"])
WHO4A = M["lessons"][MATHS_4A]["teachers"][0]

def talk(**over):
    return dict(dict(date=D5, p=2, n=1, name="Welcome talk", classes=["3A"], teachers=[WHO4A], room="Hall"), **over)

def lesson(c, s, **over):
    r = c.post(f"/api/specials/{s['id']}/lessons", json=dict(rev=s["rev"], lesson=talk(**over)))
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()["special"]

def cur(x):
    """the stored rev of a special timetable (a record or its url): what a page that has just loaded it holds"""
    sid = x["id"] if isinstance(x, dict) else x.rsplit("/", 1)[-1]
    got = SF.load(sid)
    return got["rev"] if got else 1

def send(c, s):
    r = c.post(f"/api/specials/{s['id']}/send", json=dict(rev=cur(s)))
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()

def backups(sid):
    return AB.exams_records(sid)


@t
def make_and_list():
    fresh()
    r = maker.post("/api/specials", json=form())
    assert r.status_code == 201
    s = r.get_json()
    assert s["name"] == "Orientation week" and s["in_charge"] == MAKER and s["status"] == "draft" and s["rev"] == 1
    assert s["classes"] == ["3A", "3B"] and sorted(s["days"]) == ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"]
    assert all(v == [0, M["NP"] - 1] for v in s["days"].values()) and s["lessons"] == [] and s["start"] == "empty"
    for c, kind in ((maker, "maker"), (approver, "approver")):
        j = c.get("/api/specials").get_json()
        assert [x["id"] for x in j["specials"]] == [s["id"]], kind
        row = j["specials"][0]
        assert row["can_change"] is True and row["status"] == "draft" and row["label"] == "Draft" and row["in_charge"] == MAKER, row
        assert row["who"] == "Sec 3" and row["periods"] == "whole days" and row["lessons"] == 0 and row["relief"] == 0 and row["first"] == D5, row
    j = approver.get("/api/specials").get_json()
    assert j["can_make"] is True and j["approver"] is True and j["strong"] is True and j["nobody_approves"] is False and j["calendar_ok"] is True
    assert j["levels"] == M["levels"] and ["3A", "Sec 3"] in j["classes"] and j["teachers"]
    assert len(j["times"]) == M["NP"] and all(len(x) == 2 for x in j["times"])
    j = committee.get("/api/specials").get_json()
    assert [x["id"] for x in j["specials"]] == [s["id"]] and j["specials"][0]["can_change"] is False and j["can_make"] is False
    j = other.get("/api/specials").get_json()
    assert j["specials"] == [] and j["can_make"] is True
    r = other.get(f"/api/specials/{s['id']}")
    assert r.status_code == 404 and r.get_json() == client(person(OTHER, "password")).get("/api/specials/aaaaaaaaaaaa").get_json(), "does not say it exists"
    assert other.get(f"/api/specials/{s['id']}").status_code == 404 == other.get("/api/specials/aaaaaaaaaaaa").status_code
    g = maker.get(f"/api/specials/{s['id']}?date={D5}").get_json()
    assert g["special"]["id"] == s["id"] and g["rev"] == 1 and g["label"] == "Draft" and g["review"]["lessons"] == 0 and g["review"]["refused"] == [] and g["review"]["relief"] == []
    assert g["can_change"] is True and g["readonly"] is False and g["approver"] is False and g["strong"] is True and g["nobody_approves"] is False
    gc = committee.get(f"/api/specials/{s['id']}").get_json()
    assert gc["can_change"] is False and gc["readonly"] is True and gc["approver"] is False
    gr = g["grid"]
    assert gr["date"] == D5 and [c["name"] for c in gr["classes"][:2]] == ["3A", "3B"] and len(gr["classes"]) == len(M["classes"])
    a3 = gr["classes"][0]
    assert len(a3["periods"]) == M["NP"]
    first = M["lessons"][FIRST_3A]
    cell = a3["periods"][first["p"]]
    assert cell["mains"] == [dict(id=first["id"], subject=first["subject"], teachers=first["teachers"], room=first["room"], group=first["group"])] and "main" not in cell, cell   # R39: the id, so the page merges periods in a row of the same lessons
    assert cell["space"] is True and cell["kept"] is False and cell["lesson"] is None and cell["slot"] is True, "an empty special: every cell changed"
    brk = a3["periods"][11]
    assert brk["slot"] is False and brk["space"] is False and brk["mains"] == [] and brk["lesson"] is None, brk
    assert not any(p["space"] for c in gr["classes"][2:] for p in c["periods"]), "the other classes are not in it"
    off = maker.get(f"/api/specials/{s['id']}?date=2026-10-12").get_json()["grid"]
    assert [c["name"] for c in off["classes"][:2]] == ["3A", "3B"] and not any(p["space"] for c in off["classes"] for p in c["periods"]), "a date outside it: same order"
    assert maker.get(f"/api/specials/{s['id']}?date=nonsense").status_code == 400
    # nobody else can make or change one for them
    assert committee.post("/api/specials", json=form()).status_code == 403
    assert client(dict(role="teacher")).get("/api/specials").status_code == 403


@t
def a_split_cell_lists_every_main_lesson():
    """R20: a class with two group lessons in one period (3A Mon, period 7 in the sample) shows both, in model order"""
    s = make()
    at = {}
    for x in M["lessons"]:
        if x["d"] == 0 and "3A" in x["classes"]:
            for q in range(x["p"], x["p"] + x["n"]): at.setdefault(q, []).append(x)
    q, xs = next((q, xs) for q, xs in sorted(at.items()) if len(xs) > 1)
    cell = maker.get(f"/api/specials/{s['id']}?date={D5}").get_json()["grid"]["classes"][0]["periods"][q]
    assert [m["subject"] for m in cell["mains"]] == [x["subject"] for x in xs] and len(cell["mains"]) >= 2, cell
    assert [m["group"] for m in cell["mains"]] == [x["group"] for x in xs]
    assert [m["id"] for m in cell["mains"]] == [x["id"] for x in xs], "R39: each main lesson's id"


@t
def school_days():
    j = maker.get("/api/specials/school-days?first=2026-10-05&last=2026-10-11").get_json()
    assert j == dict(dates=["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"], text=SCHOOL_DAYS), j
    j = maker.get("/api/specials/school-days?first=2026-10-05&last=2026-10-05").get_json()
    assert j["text"] == "1 school day" and j["dates"] == ["2026-10-05"]
    assert maker.get("/api/specials/school-days?first=2026-10-10&last=2026-10-11").get_json() == dict(dates=[], text="0 school days")
    assert maker.get("/api/specials/school-days").get_json()["dates"] == []


@t
def editing_routes():
    fresh()
    s = make()
    u = f"/api/specials/{s['id']}"
    s = lesson(maker, s)
    assert [x["id"] for x in s["lessons"]] == [1] and s["rev"] == 2 and s["lessons"][0]["name"] == "Welcome talk"
    # set a cell back to kept
    f = M["lessons"][FIRST_3A]
    r = maker.post(u + "/cells", json=dict(rev=s["rev"], date=D5, **{"class": "3A"}, periods=[f["p"]], kept=True))
    assert r.status_code == 200, r.get_json()
    s = r.get_json()["special"] if "special" in r.get_json() else r.get_json()
    assert f["p"] not in s["changed"][D5]["3A"] and 2 in s["changed"][D5]["3A"], s["changed"][D5]["3A"]
    # copy the day
    r = maker.post(u + "/copy-day", json={"rev": s["rev"], "from": D5, "to": [D6]})
    assert r.status_code == 200, r.get_json()
    s = r.get_json()["special"]
    assert [(x["date"], x["p"], x["name"]) for x in s["lessons"]] == [(D5, 2, "Welcome talk"), (D6, 2, "Welcome talk")] and s["lessons"][1]["id"] == 2
    # a day to periods 1 to 6
    r = maker.post(u + "/day", json=dict(rev=s["rev"], date=D6, periods=[0, 5]))
    assert r.status_code == 200 and r.get_json()["dropped"] == 0, r.get_json()
    s = r.get_json()["special"]
    assert s["days"][D6] == [0, 5] and s["days"][D5] == [0, M["NP"] - 1]
    r = maker.post(u + "/day", json=dict(rev=s["rev"], date=D9, periods=None))
    assert r.status_code == 200 and D9 not in r.get_json()["special"]["days"]
    s = r.get_json()["special"]
    # the form's fields again: absent periods keeps each date's, a present null is whole days (R7)
    r = maker.put(u, json=dict(rev=s["rev"], name="Orientation days"))
    assert r.status_code == 200 and r.get_json()["special"]["name"] == "Orientation days" and r.get_json()["special"]["days"][D6] == [0, 5], r.get_json()
    s = r.get_json()["special"]
    r = maker.put(u, json=dict(rev=s["rev"], periods=None))
    assert r.status_code == 200 and r.get_json()["special"]["days"][D6] == [0, M["NP"] - 1], r.get_json()
    s = r.get_json()["special"]
    r = maker.put(u, json=dict(rev=s["rev"], periods=[0, 5]))
    s = r.get_json()["special"]
    assert r.status_code == 200 and all(v == [0, 5] for v in s["days"].values()), s["days"]
    # a lesson that no longer fits goes with its period
    r = maker.put(u, json=dict(rev=s["rev"], periods=[0, 1]))
    assert r.status_code == 200 and r.get_json()["dropped"] == 2 and r.get_json()["special"]["lessons"] == [], r.get_json()
    s = r.get_json()["special"]
    r = maker.put(u, json=dict(rev=s["rev"], periods=None))
    s = r.get_json()["special"]
    # delete a lesson
    s = lesson(maker, s)
    lid = s["lessons"][0]["id"]
    assert maker.delete(f"{u}/lessons/{lid}?rev={s['rev'] - 1}").status_code == 409
    r = maker.delete(f"{u}/lessons/{lid}?rev={s['rev']}")
    assert r.status_code == 200 and r.get_json()["special"]["lessons"] == [], r.get_json()
    s = r.get_json()["special"]
    # move a main lesson here: its cells (frees) become changed too
    m = make(name="Moved", start="main")
    assert m["changed"] == {}
    r = maker.post(f"/api/specials/{m['id']}/lessons", json=dict(rev=m["rev"], lesson=talk(p=5, name="Moved lesson"),
                                                                 frees=dict(date=D5, classes=["3A"], p=f["p"], n=f["n"])))
    assert r.status_code == 200, r.get_json()
    m = r.get_json()["special"]
    assert m["changed"][D5]["3A"] == sorted({5} | set(range(f["p"], f["p"] + f["n"]))), m["changed"]
    # a stale rev is refused for every saving route, with the sentence
    stale = dict(rev=s["rev"] - 1)
    for method, url, body in (("put", u, dict(stale, name="x")), ("post", u + "/day", dict(stale, date=D5, periods=[0, 3])),
                              ("post", u + "/lessons", dict(stale, lesson=talk())), ("delete", u + "/lessons/1?rev=%d" % (s["rev"] - 1), None),
                              ("post", u + "/cells", dict(stale, date=D5, periods=[3], kept=False, **{"class": "3A"})),
                              ("post", u + "/copy-day", {"rev": s["rev"] - 1, "from": D5, "to": [D6]})):
        r = getattr(maker, method)(url, **({} if body is None else dict(json=body)))
        assert r.status_code == 409 and r.get_json() == {"error": REV}, (method, url, r.status_code, r.get_json())
    assert maker.get(u).get_json()["rev"] == s["rev"], "nothing was saved"
    # a rule's refusal is a 400 carrying its sentence
    r = maker.put(u, json=dict(rev=s["rev"], name=""))
    assert r.status_code == 400 and r.get_json()["error"], r.get_json()
    r = maker.post("/api/specials", json=form(name=""))
    assert r.status_code == 400 and r.get_json()["error"], r.get_json()
    assert maker.post("/api/specials", json=form(who={})).get_json() == {"error": "Pick at least one level or class."}
    r = maker.post(u + "/lessons", json=dict(rev=s["rev"], lesson=talk(classes=["4A"])))
    assert r.status_code == 400 and r.get_json() == {"error": "4A is not in this special timetable on Mon 5 Oct, period 3."}, r.get_json()
    r = maker.post(u + "/lessons", json=dict(rev=s["rev"], lesson=talk(p="x")))
    assert r.status_code == 400 and "error" in r.get_json()
    # the others may not change it: not the committee (read-only), not Mr Test Other (404)
    r = committee.put(u, json=dict(rev=s["rev"], name="x"))
    assert r.status_code == 403 and r.get_json() == {"error": "Read-only: the Events committee approves special timetables."}
    assert other.put(u, json=dict(rev=s["rev"], name="x")).status_code == 404
    assert approver.put(u, json=dict(rev=s["rev"], name="By the approver")).status_code == 200


@t
def send_and_approve():
    fresh()
    s = lesson(maker, make())
    j = send(maker, s)
    assert j["special"]["status"] == "waiting" and j["special"]["sent_by"] == MAKER
    assert store.published().on(datetime.date(2026, 10, 5)) is store.published().main, "waiting is not laid"
    r = approver.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s)))
    assert r.status_code == 200, r.get_json()
    j = r.get_json()
    assert j["special"]["status"] == "approved" and j["special"]["approved_by"] == APPROVER and j["label"] == "Approved · laid on top", j
    pub = store.published()
    assert [x["name"] for x in pub.copies] == ["Orientation week"]
    day = pub.on(datetime.date(2026, 10, 5))
    assert day is not pub.main and any(x.get("special") == s["id"] and x["subject"] == "Welcome talk" for x in day["model"]["lessons"]), "laid"
    texts = [e["text"] for e in H.read(kinds=["exams"], limit=50)]
    assert any("approved" in x and "Orientation week" in x for x in texts), texts
    assert any("sent" in x for x in texts), texts
    e = [e for e in H.read(kinds=["exams"], limit=50) if "approved" in e["text"]][0]
    assert e["link"] == f"/specials/{s['id']}" and e["who"] == APPROVER, e
    got = backups(s["id"])
    assert len(got) == 1 and got[0]["teacher"] == WHO4A and got[0]["by"] == MAKER, got
    assert [y["key"] for y in got[0]["lessons"]] and got[0]["reason_text"] == "At Orientation week", got[0]
    row = maker.get("/api/specials").get_json()["specials"][0]
    assert row["relief"] == len(got[0]["lessons"]) == 1 and row["status"] == "approved" and row["lessons"] == 1, row
    # the one in charge changes: planned absences carry the new teacher (R15)
    assert maker.post(f"/api/specials/{s['id']}/in-charge", json=dict(rev=cur(s), name=OTHER)).status_code == 403
    r = approver.post(f"/api/specials/{s['id']}/in-charge", json=dict(rev=cur(s), name=OTHER))
    assert r.status_code == 200 and r.get_json()["special"]["in_charge"] == OTHER, r.get_json()
    got = backups(s["id"])
    assert len(got) == 1 and got[0]["by"] == OTHER, got[0]["by"]
    assert any("handed over" in e["text"] for e in H.read(kinds=["exams"], limit=50))
    assert approver.post(f"/api/specials/{s['id']}/in-charge", json=dict(rev=cur(s), name="Nobody Known")).status_code == 400
    # a change to an approved one is saved and sent again; approving it lays it
    u = f"/api/specials/{s['id']}"
    got = other.get(u).get_json()
    assert got["can_change"] is True, "the new teacher in charge changes it"
    r = other.post(u + "/lessons", json=dict(rev=got["rev"], lesson=talk(p=4, name="Second talk", teachers=[])))
    assert r.status_code == 200
    j = send(other, r.get_json()["special"])
    assert j["special"]["status"] == "changes" and j["label"] == "Approved · changes waiting", j
    assert len(store.published().copies[0]["lessons"]) == 1, "still the approved copy"
    assert approver.post(u + "/approve", json=dict(rev=cur(u))).status_code == 200
    assert len(store.published().copies[0]["lessons"]) == 2
    # send back, withdraw
    j = other.get(u).get_json()
    r = other.post(u + "/lessons", json=dict(rev=j["rev"], lesson=talk(p=6, name="Third talk", teachers=[])))
    send(other, r.get_json()["special"])
    assert approver.post(u + "/send-back", json=dict(rev=cur(u))).status_code == 400
    r = approver.post(u + "/send-back", json=dict(rev=cur(u), note="Make it shorter"))
    assert r.status_code == 200 and r.get_json()["special"]["status"] == "approved" and r.get_json()["special"]["note"] == "Make it shorter", r.get_json()
    r = approver.post(u + "/withdraw", json=dict(rev=cur(u)))
    assert r.status_code == 200 and r.get_json()["special"]["status"] == "withdrawn"
    pub = store.published()
    assert pub.copies == [] and pub.on(datetime.date(2026, 10, 5)) is pub.main
    assert backups(s["id"]) == [], "the planned absence is cancelled"
    texts = " | ".join(e["text"] for e in H.read(kinds=["exams"], limit=50))
    assert "sent back" in texts and "withdrawn" in texts
    # a clash with another special timetable is refused at send, naming it
    a = make(name="Orientation again", who={"classes": ["3A"]})
    a = lesson(maker, a, teachers=[WHO4A])
    r = maker.post(f"/api/specials/{a['id']}/send", json=dict(rev=cur(a)))
    assert r.status_code == 200
    b = make(name="Second week", who={"classes": ["3A"]})
    r = maker.post(f"/api/specials/{b['id']}/send", json=dict(rev=cur(b)))
    assert r.status_code == 400 and "is already in Orientation again then" in r.get_json()["error"], r.get_json()
    assert other.post(f"/api/specials/{b['id']}/send", json=dict(rev=cur(b))).status_code == 404
    assert committee.post(f"/api/specials/{b['id']}/send", json=dict(rev=cur(b))).status_code == 403


@t
def approve_needs_strong():
    fresh()
    s = make()
    send(maker, s)
    u = f"/api/specials/{s['id']}"
    for url, body in ((u + "/approve", dict(rev=cur(u))), (u + "/send-back", dict(note="x", rev=cur(u))), (u + "/withdraw", dict(rev=cur(u))), (u + "/in-charge", dict(name=OTHER, rev=cur(u)))):
        r = approver_code.post(url, json=body)
        assert r.status_code == 403 and r.get_json() == {"error": STRONG}, (url, r.get_json())
        r = maker.post(url, json=body)
        assert r.status_code == 403 and r.get_json() == {"error": ONLY_EE}, (url, r.get_json())
        r = committee.post(url, json=body)
        assert r.status_code == 403 and r.get_json() == {"error": ONLY_EE}, (url, r.get_json())
        assert other.post(url, json=body).get_json() == {"error": ONLY_EE}
    assert SF.load(s["id"])["status"] == "waiting"
    rev = approver_code.get(u).get_json()["rev"]
    assert approver_code.put(u, json=dict(rev=rev, name="By code")).status_code == 200, "by code, the Events committee right changes it"
    r = approver.post(u + "/approve", json=dict(rev=cur(u)))
    assert r.status_code == 400 and r.get_json() == {"error": "This special timetable changed after it was sent. Ask the teacher in charge to send it again."}, r.get_json()
    assert approver.post("/api/specials/aaaaaaaaaaaa/approve", json=dict(rev=1)).status_code == 404


@t
def an_old_record_with_only_exams_is_an_events_approver():
    """a record from before the split (an exams date, no events key) reads as events = its exams date"""
    fresh()
    OLD = "Ms Old Record"
    P.update(lambda d: d["people"].__setitem__(OLD, dict(group="teacher", added=True, username="test.oldrecord", pw=PW_HASH, extras=dict(exams=LAST_DAY))))
    assert "events" not in P.load()["people"][OLD]["extras"]
    old = client(person(OLD, "password"))
    assert old.get("/api/specials").get_json()["approver"] is True
    s = make(); send(maker, s)
    r = old.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s)))
    assert r.status_code == 200, r.get_json()
    P.update(lambda d: d["people"][APPROVER]["extras"].update(events=None))      # only the old record is ticked
    try: assert old.get("/api/specials").get_json()["nobody_approves"] is False
    finally: P.update(lambda d: d["people"][APPROVER]["extras"].update(events=LAST_DAY))
    P.update(lambda d: d["people"].pop(OLD))

@t
def approver_by_code_is_an_approver_without_a_strong_sign_in():
    """R18: approver is the Events committee right; strong says how they signed in; approving still needs the password"""
    fresh()
    s = make()
    send(maker, s)
    for c, strong in ((approver_code, False), (approver, True)):
        j = c.get("/api/specials").get_json()
        assert j["approver"] is True and j["strong"] is strong, j
        g = c.get(f"/api/specials/{s['id']}").get_json()
        assert g["approver"] is True and g["strong"] is strong, g
    assert maker.get("/api/specials").get_json()["approver"] is False and committee.get("/api/specials").get_json()["approver"] is False
    r = approver_code.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s)))
    assert r.status_code == 403 and r.get_json() == {"error": STRONG}, r.get_json()
    assert SF.load(s["id"])["status"] == "waiting"


@t
def approve_needs_the_rev_the_approver_saw():
    """R19: a page that opened version A cannot approve version B"""
    fresh()
    s = lesson(maker, make())
    send(maker, s)
    seen = cur(s)
    s2 = other_page = maker.get(f"/api/specials/{s['id']}").get_json()["special"]
    s2 = lesson(maker, s2, p=4, name="Second talk", teachers=[])
    send(maker, s2)
    u = f"/api/specials/{s['id']}"
    for body in (dict(rev=seen), {}, dict(rev=None)):
        r = approver.post(u + "/approve", json=body)
        assert r.status_code == 409 and r.get_json() == {"error": REV}, (body, r.get_json())
    assert SF.load(s["id"])["status"] == "waiting" and not SF.load(s["id"])["approved"], "nothing was approved"
    for url, body in ((u + "/send-back", dict(note="x")), (u + "/withdraw", {}), (u + "/in-charge", dict(name=OTHER)), (u + "/send", {})):
        assert approver.post(url, json=dict(body, rev=seen)).status_code == 409, url
        assert approver.post(url, json=body).status_code == 409, url
    assert approver.delete(u).status_code == 409 and approver.delete(u + f"?rev={seen}").status_code == 409 and SF.load(s["id"])
    assert approver.post(u + "/approve", json=dict(rev=cur(s))).status_code == 200


@t
def tick_lapsed():
    """Review Focus 5: the Events committee tick lapsed for everyone: approving is refused, and the page says why"""
    fresh()
    s = make()
    send(maker, s)
    u = f"/api/specials/{s['id']}"
    events_until(YESTERDAY)
    try:
        r = approver.post(u + "/approve", json=dict(rev=cur(u)))
        assert r.status_code == 403 and r.get_json() == {"error": ONLY_EE}, r.get_json()
        j = maker.get("/api/specials").get_json()
        assert j["nobody_approves"] is True and j["approver"] is False, j
        assert maker.get(u).get_json()["nobody_approves"] is True
        assert committee.get(u).get_json()["nobody_approves"] is True
        assert SF.load(s["id"])["status"] == "waiting"
    finally:
        events_until(LAST_DAY)
    assert maker.get("/api/specials").get_json()["nobody_approves"] is False
    assert approver.post(u + "/approve", json=dict(rev=cur(u))).status_code == 200


@t
def exam_committee_alone_does_not_run_special_timetables():
    """the Exam committee tick is the exam pages' and not the special timetables': a teacher with it alone is a plain teacher here"""
    fresh()
    s = make()
    send(maker, s)
    j = exam_only.get("/api/specials").get_json()
    assert j["approver"] is False and s["id"] not in [x["id"] for x in j["specials"]], j
    assert exam_only.get(f"/api/specials/{s['id']}").status_code == 404
    r = exam_only.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s)))
    assert r.status_code == 403 and r.get_json() == {"error": ONLY_EE}, r.get_json()
    assert SF.load(s["id"])["status"] == "waiting"


@t
def events_committee_alone_does_not_open_the_exam_pages():
    """the Events committee tick is the special timetables' and not the exam pages': the exam API refuses it as it refuses a plain teacher"""
    fresh()
    s = make()
    send(maker, s)
    assert approver.get("/api/specials").get_json()["approver"] is True
    assert approver.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s))).status_code == 200
    for path in ("/api/exams/settings", "/api/exams"):
        plain, got = maker.get(path), approver.get(path)
        assert got.status_code == plain.status_code and got.get_json() == plain.get_json(), (path, got.status_code, got.get_json())
    assert exam_only.get("/api/exams/me").get_json()["can_use"] is True and approver.get("/api/exams/me").get_json()["can_use"] is False


@t
def send_on_an_approved_one_with_nothing_changed_is_refused():
    """M8: a 400 with the sentence, nothing saved, no history line; one change later it is sent as changes"""
    fresh()
    s = make()
    u = f"/api/specials/{s['id']}"
    assert maker.post(f"{u}/lessons", json=dict(rev=cur(s), lesson=talk())).status_code == 200
    send(maker, s)
    assert approver.post(f"{u}/approve", json=dict(rev=cur(s))).status_code == 200
    was, n = cur(s), len(H.read(kinds=["exams"], limit=200))
    r = maker.post(f"{u}/send", json=dict(rev=was))
    assert r.status_code == 400 and r.get_json() == {"error": "Nothing has changed since it was approved."}, r.get_json()
    assert cur(s) == was and SF.load(s["id"])["status"] == "approved" and len(H.read(kinds=["exams"], limit=200)) == n
    assert maker.post(f"{u}/lessons", json=dict(rev=cur(s), lesson=talk(p=5))).status_code == 200
    assert send(maker, s)["special"]["status"] == "changes"


@t
def a_rev_that_is_a_digit_but_not_a_number_is_a_conflict():
    """M7: "²" is a digit to str.isdigit but not a number to int(): a 409, never a 500, and nothing changes"""
    fresh()
    s = make()
    u = f"/api/specials/{s['id']}"
    r = maker.post(f"{u}/lessons", json=dict(rev=cur(s), lesson=talk()))
    assert r.status_code == 200, r.get_json()
    lid, was = r.get_json()["special"]["lessons"][0]["id"], cur(s)
    for rev in ("²", "1²", "³"):
        r = maker.delete(f"{u}/lessons/{lid}?rev={rev}")
        assert r.status_code == 409 and r.get_json() == {"error": A.REV_CONFLICT}, (rev, r.status_code)
        r = maker.post(f"{u}/send", json=dict(rev=rev))
        assert r.status_code == 409 and r.get_json() == {"error": A.REV_CONFLICT}, (rev, r.status_code)
    assert cur(s) == was and SF.load(s["id"])["lessons"] and SF.load(s["id"])["status"] == "draft"
    assert maker.delete(f"{u}/lessons/{lid}?rev={was}").status_code == 200, "its own rev, as text: still read"


@t
def a_delete_writes_a_history_line_as_exams_and_events_do():
    """M3: "<name>: deleted", by who deleted it, its id, linking to the list (it is gone); a refused delete writes none"""
    fresh()
    d = make(name="Sec 3 camp days")
    lines = lambda: [e for e in H.read(kinds=["exams"], limit=200) if e.get("exam") == d["id"] and e.get("what") == "delete"]
    assert committee.delete(f"/api/specials/{d['id']}?rev={cur(d)}").status_code == 403
    assert maker.delete(f"/api/specials/{d['id']}?rev={cur(d) + 1}").status_code == 409
    assert lines() == [], "refused: no line"
    assert maker.delete(f"/api/specials/{d['id']}?rev={cur(d)}").status_code == 200
    got = lines()
    assert len(got) == 1, got
    e = got[0]
    assert e["text"] == "Sec 3 camp days: deleted" and e["link"] == "/specials" and e["who"] == MAKER and e["where"] == "Exams and events", e
    assert maker.delete(f"/api/specials/{d['id']}?rev=1").status_code == 404 and len(lines()) == 1, "nothing there: no second line"


@t
def delete_rules():
    fresh()
    d = make()
    assert other.delete(f"/api/specials/{d['id']}?rev={cur(d)}").status_code == 404 and SF.load(d["id"])
    assert committee.delete(f"/api/specials/{d['id']}?rev={cur(d)}").status_code == 403 and SF.load(d["id"])
    r = maker.delete(f"/api/specials/{d['id']}?rev={cur(d)}")
    assert r.status_code == 200 and r.get_json() == {"ok": True} and SF.load(d["id"]) is None
    assert maker.get(f"/api/specials/{d['id']}").status_code == 404 and maker.delete(f"/api/specials/{d['id']}?rev={cur(d)}").status_code == 404
    a = make()
    send(maker, a)
    approver.post(f"/api/specials/{a['id']}/approve", json=dict(rev=cur(a)))
    for c in (maker, approver):
        r = c.delete(f"/api/specials/{a['id']}?rev={cur(a)}")
        assert r.status_code == 409 and r.get_json() == {"error": WITHDRAW_FIRST}, r.get_json()
    assert SF.load(a["id"])
    approver.post(f"/api/specials/{a['id']}/withdraw", json=dict(rev=cur(a)))
    assert maker.delete(f"/api/specials/{a['id']}?rev={cur(a)}").status_code == 200, "withdrawn: the one in charge may"
    w = make()
    send(maker, w)
    r = maker.delete(f"/api/specials/{w['id']}?rev={cur(w)}")
    assert r.status_code == 403 and SF.load(w["id"]), "waiting: the committee's"
    assert approver.delete(f"/api/specials/{w['id']}?rev={cur(w)}").status_code == 200 and SF.load(w["id"]) is None
    n = make()
    send(maker, n)
    approver.post(f"/api/specials/{n['id']}/send-back", json=dict(rev=cur(n), note="Not yet"))
    assert maker.delete(f"/api/specials/{n['id']}?rev={cur(n)}").status_code == 200, "sent back: the one in charge may"


@t
def a_step_that_sends_a_rev_is_held_to_it():
    fresh()
    s = make()
    r = maker.post(f"/api/specials/{s['id']}/send", json=dict(rev=s["rev"] + 5))
    assert r.status_code == 409 and r.get_json() == {"error": REV}, r.get_json()
    assert maker.delete(f"/api/specials/{s['id']}?rev={s['rev'] + 5}").status_code == 409 and SF.load(s["id"])
    assert maker.post(f"/api/specials/{s['id']}/send", json=dict(rev=s["rev"])).status_code == 200


@t
def badge():
    fresh()
    def waiting(keys):
        with A.app.test_request_context():
            A.session.update(keys)
            return A._bar_waiting()
    s = make()
    assert waiting(person(APPROVER, "password")) == {"specials": 0} and waiting(person(MAKER, "password")) is None, "a draft does not wait"
    send(maker, s)
    assert waiting(person(APPROVER, "password")) == {"specials": 1} and waiting(person(APPROVER, "code")) == {"specials": 1}
    assert waiting(person(MAKER, "password")) is None and waiting(person(OTHER, "password")) is None and waiting(dict(role="committee")) == {"exams": 0}
    assert approver.get("/api/topbar").get_json()["waiting"] == {"specials": 1} and maker.get("/api/topbar").get_json()["waiting"] is None
    s2 = make(name="Second", who={"classes": ["4A"]})
    send(maker, s2)
    assert waiting(person(APPROVER, "password")) == {"specials": 2}
    approver.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s)))
    assert waiting(person(APPROVER, "password")) == {"specials": 1}
    c = SF.load(s["id"])
    other_changes = lesson(maker, c)
    send(maker, other_changes)
    assert waiting(person(APPROVER, "password")) == {"specials": 2}, "changes waiting count too"


@t
def old_app_untouched():
    """an older app (91b2599) reads DATA/exams/schedules and never DATA/specials: nothing new is written there"""
    assert not os.path.isdir(SC.DIR) or not os.listdir(SC.DIR), os.listdir(SC.DIR)
    assert os.path.isdir(SF.DIR) and os.listdir(SF.DIR)
    assert all(f.endswith(".json") for f in os.listdir(SF.DIR))


@t
def no_new_events():
    assert committee.post("/api/events", json=dict(name="x", levels=["Sec 3"], start=D5, end=D6)).status_code == 410
    for c in (maker, approver):
        r = c.post("/api/events", json=dict(name="x", levels=["Sec 3"], start=D5, end=D6))
        assert r.status_code == 410 and r.get_json() == {"error": NO_NEW}, r.get_json()
    old = SC.new_event("Old learning journey", ["Sec 3"], [], D5, D6, MAKER, MAKER)
    saved = SC.save(old, PUB, CAL, MAKER, check=False)
    assert maker.get(f"/api/events/{saved['id']}").status_code == 200, "an old event still opens"
    r = maker.delete(f"/api/events/{saved['id']}")
    assert r.status_code == 200 and r.get_json() == {"ok": True} and SC.load(saved["id"]) is None


@t
def the_specials_page_opens_for_a_name_or_the_committee():
    for c in (maker, other, approver, approver_code, committee):
        r = c.get("/specials"); h = r.get_data(as_text=True); r.close()
        assert r.status_code == 200 and "/static/specials.js" in h and 'data-area="specials"' in h, (r.status_code, h[:300])
    for c, to in ((client(dict(role="student")), "/"), (client(dict(role="teacher")), "/"), (client(dict(role="head")), "/"), (client({}), "/login")):
        r = c.get("/specials"); r.close()
        assert r.status_code == 302 and r.headers["Location"].endswith(to) and "/specials" not in r.headers["Location"], (r.status_code, r.headers.get("Location"))


@t
def the_special_get_answers_teachers_rooms_and_times_for_the_lesson_form():
    """R27: what the lesson form needs, the same as the list's teachers and times, and the model's rooms in model order"""
    fresh()
    s = make()
    lst = maker.get("/api/specials").get_json()
    for c in (maker, committee):
        j = c.get(f"/api/specials/{s['id']}?date={D5}").get_json()
        assert j["teachers"] == lst["teachers"] and j["teachers"], j.get("teachers")
        assert j["times"] == lst["times"] and len(j["times"]) == M["NP"]
        assert j["rooms"] == [r if isinstance(r, str) else r["name"] for r in M["rooms"]] and j["rooms"], j["rooms"]
        assert j["levels"] == lst["levels"] and j["classes"] == lst["classes"] and j["classes"], "I7: the Change name, who or dates form's ticks"


@t
def one_special_timetable_page_opens_for_the_teacher_in_charge_and_the_committee():
    fresh()
    s = make()
    for c in (maker, approver, committee):
        for tail, js in (("", "/static/planner.js"), ("?view=classes", "/static/specials.js")):
            r = c.get(f"/specials/{s['id']}{tail}"); h = r.get_data(as_text=True); r.close()
            assert r.status_code == 200 and js in h and 'data-area="specials"' in h, (r.status_code, h[:200])
    r = maker.get("/specials/new"); h = r.get_data(as_text=True); r.close()
    assert r.status_code == 200 and "/static/planner.js" in h
    r = committee.get("/specials/new"); r.close()
    assert r.status_code == 302 and r.headers["Location"].endswith("/specials"), "a shared code is nobody: it makes none"
    r = other.get(f"/specials/{s['id']}"); r.close()
    assert r.status_code == 404, r.status_code
    r = maker.get("/specials/aaaaaaaaaaaa"); r.close()
    assert r.status_code == 404, r.status_code
    for c in (client(dict(role="teacher")), client(dict(role="student")), client(dict(role="head"))):
        r = c.get(f"/specials/{s['id']}"); r.close()
        assert r.status_code == 302 and r.headers["Location"].endswith("/") and s["id"] not in r.headers["Location"], (r.status_code, r.headers.get("Location"))


@t
def a_lesson_is_checked_at_the_route_before_anything():
    """I3: wrong periods are BAD_PERIODS, a wrong shape (a group that is not a string, a name too long, too many teachers, a room
    that is not a string) is SPECIAL_WRONG, all 400, and nothing is saved"""
    fresh()
    s = make()
    u = f"/api/specials/{s['id']}/lessons"
    for bad in (dict(n=-1), dict(n=0), dict(p=-1), dict(p=M["NP"] - 1, n=2), dict(n=10 ** 9), dict(p=True), dict(n="2")):
        r = maker.post(u, json=dict(rev=cur(s), lesson=talk(**bad)))
        assert r.status_code == 400 and r.get_json() == {"error": "Pick periods the day has."}, (bad, r.get_json())
    r = maker.post(u, json=dict(rev=cur(s), lesson=talk(), frees=dict(date=D5, classes=["3A"], p=0, n=-3)))
    assert r.status_code == 400 and r.get_json() == {"error": "Pick periods the day has."}, r.get_json()
    for bad in (dict(group={"x": 1}), dict(group=5), dict(name="N" * 121), dict(teachers=["Mr %d" % i for i in range(250)]), dict(room=["Hall"]), dict(room="R" * 121)):
        r = maker.post(u, json=dict(rev=cur(s), lesson=talk(**bad)))
        assert r.status_code == 400 and r.get_json() == {"error": A.SPECIAL_WRONG}, (bad, r.get_json())
    assert SF.load(s["id"])["lessons"] == [] and SF.load(s["id"])["rev"] == cur(s), "nothing saved"
    r = maker.post(u, json=dict(rev=cur(s), lesson=talk(name="N" * 120, group="3CS1")))
    assert r.status_code == 200 and r.get_json()["special"]["lessons"][0]["group"] == "3CS1", r.get_json()


@t
def a_review_that_fails_answers_null_and_the_page_still_opens():
    """I2/R31: a fault in the review (a lesson no page could make: its teachers are not a list, written straight to the file) answers
    review null, and the special's GET still answers with its rev, as a draft and when approved"""
    import contextlib, io
    fresh()
    s = lesson(maker, make())
    for approve_it in (False, True):
        if approve_it:
            send(maker, SF.load(s["id"]))
            assert approver.post(f"/api/specials/{s['id']}/approve", json=dict(rev=cur(s))).status_code == 200
        bad = SF.load(s["id"]); bad["lessons"][0]["teachers"] = 5
        SF.save(bad, MAKER)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            r = maker.get(f"/api/specials/{s['id']}?date={D5}")
        assert r.status_code == 200, (approve_it, r.status_code)
        j = r.get_json()
        assert j["review"] is None and j["rev"] == cur(s) and j["grid"]["date"] == D5, (approve_it, j.get("review"), j.get("rev"))
        assert err.getvalue().startswith("WARNING: ") and "TypeError" in err.getvalue() and s["id"] not in err.getvalue(), err.getvalue()
        good = SF.load(s["id"]); good["lessons"][0]["teachers"] = [WHO4A]
        SF.save(good, MAKER)


@t
def the_get_says_when_an_approved_one_has_changes_not_sent():
    """W5/R42: unsent is True only while it is approved (nothing waiting) and its public part differs from the approved copy, the test
    Send uses (M8); a change of cells alone counts; once sent ("changes") it is False, the page then shows the changes waiting"""
    fresh()
    s = make()
    u = f"/api/specials/{s['id']}"
    get = lambda: maker.get(u).get_json()
    assert get()["unsent"] is False, "a draft"
    assert maker.post(f"{u}/lessons", json=dict(rev=cur(s), lesson=talk())).status_code == 200
    send(maker, s)
    assert get()["unsent"] is False, "waiting"
    assert approver.post(f"{u}/approve", json=dict(rev=cur(s))).status_code == 200
    assert get()["unsent"] is False and approver.get(u).get_json()["unsent"] is False, "approved, nothing changed"
    r = maker.put(u, json=dict(rev=cur(s), name="Walk orientation days"))
    assert r.status_code == 200, r.get_json()
    assert get()["unsent"] is True and committee.get(u).get_json()["unsent"] is True, "approved, the name changed"
    assert maker.put(u, json=dict(rev=cur(s), name="Orientation week")).status_code == 200
    assert get()["unsent"] is False, "changed back: what was approved"
    assert maker.post(f"{u}/cells", json=dict(rev=cur(s), date=D5, **{"class": "3A"}, periods=[7], kept=True)).status_code == 200
    assert get()["unsent"] is True, "a main lesson put back: a change of cells alone"
    send(maker, s)
    assert get()["unsent"] is False and get()["special"]["status"] == "changes", "sent: changes waiting"


@t
def the_programme_link():
    fresh()
    s = lesson(maker, make()); u = f"/api/specials/{s['id']}"
    link = lambda c, x, rev=None: c.post(u + "/link", json=dict(rev=cur(s) if rev is None else rev, link=x))
    before = SR.fp(SF.load(s["id"]))
    assert link(maker, "").status_code == 200 and SR.fp(SF.load(s["id"])) == before and "link" not in SR.public(SF.load(s["id"])), "none: the fingerprint of before"
    for bad in ("javascript:alert(1)", "data:text/html,x", "www.example.com", "https://a b", 'https://a"onclick=x', "https://a<b", "ftp://a.b/c", "https://"):
        r = link(maker, bad); assert r.status_code == 400 and r.get_json()["error"] == SR.LINK_WRONG, (bad, r.get_json())
    assert link(maker, 3).status_code == link(maker, "https://" + "a" * 1000).status_code == 400
    assert link(other, "https://example.com/x").status_code == 404 and link(committee, "https://example.com/x").status_code == 403, "whoever may change it"
    assert link(maker, "https://example.com/x", cur(s) - 1).status_code == 409
    ok = "https://example.com/programme?a=1&b=2"
    assert link(maker, " %s " % ok).get_json()["special"]["link"] == ok and maker.get(u + "/plan").get_json()["special"]["link"] == ok
    send(maker, s)
    assert link(maker, "https://example.com/other").status_code == 200
    r = approver.post(u + "/approve", json=dict(rev=cur(s))); assert r.status_code == 400, "a link changed since it was sent is not approved unseen"
    link(maker, ok); send(maker, s) if SF.load(s["id"])["status"] != "waiting" else None
    r = approver.post(u + "/approve", json=dict(rev=cur(s))); assert r.status_code == 200, r.get_json()
    assert SF.load(s["id"])["approved"]["link"] == ok
    assert link(maker, "https://example.com/new").status_code == 200
    assert maker.get(u + "/plan").get_json()["unsent"] is True and SF.load(s["id"])["approved"]["link"] == ok, "the approved link stays until the new one is approved"

@t
def dismissal_is_said_whatever_was_saved():
    fresh()
    s = make(); d = dict(id=None, p=6, n=20, name="Go home", kind="home", classes=["3A"])
    r = maker.post(f"/api/specials/{s['id']}/blocks", json=dict(rev=s["rev"], days={D5: [d]})); assert r.status_code == 200, r.get_json()
    rec = SF.load(s["id"]); assert [x["name"] for x in rec["lessons"]] == ["Dismissal"]
    rec["lessons"][0]["name"] = "Go home"; SF.save(rec, MAKER)      # one saved before
    assert [b["name"] for b in maker.get(f"/api/specials/{s['id']}/plan").get_json()["days"][D5]["blocks"]] == ["Dismissal"]


print(f"ok: {COUNT} tests")
