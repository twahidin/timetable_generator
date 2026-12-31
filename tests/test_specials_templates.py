"""Plain-assert tests for the planner's templates (specials/templates.py) and what the planner loads: .venv/bin/python tests/test_specials_templates.py"""
import copy, os
from test_specials_routes import A, M, CAL, D5, D6, MAKER, OTHER, SF, maker, other, approver, committee, fresh, send, cur   # its app and school; its tests run first
from specials import blocks as B, rules as R, templates as T  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def block(name="Hall talk", p=1, n=1, classes=("3A", "3B"), **k):
    return dict(dict(id=None, p=p, n=n, name=name, kind="", own=False, places=[], cps=False, teachers=[], classes=list(classes), group=R.ENTIRE), **k)

def draft(**who):
    return R.new("Orientation", who or {"levels": ["Sec 3"]}, D5, D6, None, "main", MAKER, MAKER, M, CAL, "2026-10-01T09:00:00")

def made(name="Mine", bs=None, by=MAKER, model=M):
    s = draft(whole=True)
    B.set_days(s, model, CAL, {D5: bs or [block(own=True, cps=True), block("Quiz", p=3, classes=["3A", "4A"], places=["Hall", "LT1"], teachers=["Mr Ben Ong"])]})
    return T.save(s, model, name, by)

def fill(tid, s=None, model=M, who=MAKER):
    return T.fill(T.find(tid, who), s or draft(whole=True), model, CAL, [D5, D6])

@t
def the_ready_ones_fit_any_school_and_save():
    for tpl in T.READY:
        for s in (draft(whole=True), draft(levels=["Sec 4"]), draft(classes=["3A"])):
            got = fill(tpl["id"], s)
            assert got["days"][D5] and all(set(b["classes"]) <= set(s["classes"]) for bs in got["days"].values() for b in bs), tpl["id"]
            B.set_days(s, M, CAL, got["days"])
            assert R.refusals(s, M, CAL, []) == [], (tpl["id"], R.refusals(s, M, CAL, []), got["gone"])
            for c in s["classes"]:
                ends = [b for b in got["days"][D5] if b["kind"] == "home" and c in b["classes"]]
                assert len(ends) == (0 if tpl["id"] == "long-assembly" else 1)

@t
def own_ones_go_there_and_back_with_no_date():
    x = made()
    got = fill(x["id"])
    assert got["gone"] == [] and [(b["name"], b["own"], b["cps"], b["classes"], b["places"], b["teachers"]) for b in got["days"][D5]] == [
        ("Hall talk", True, True, ["3A", "3B"], [], []), ("Quiz", False, False, ["3A", "4A"], ["Hall", "LT1"], ["Mr Ben Ong"])], got
    assert D5 not in open(T._path(x["id"])).read() and x["days"][0][0]["levels"] == ["Sec 3"] and x["days"][0][1]["levels"] == ["Sec 4"] and x["days"][0][1]["classes"] == ["3A"]
    assert made("mine ")["id"] == x["id"], "the same name is written over"
    assert [b["classes"] for b in fill(x["id"], draft(classes=["3A"]))["days"][D5]] == [["3A"], ["3A"]]

@t
def next_year_fills_in_and_what_is_gone_is_said():
    x = made()
    m = copy.deepcopy(M)
    m["classes"] = [c for c in m["classes"] if c["name"] != "3A"] + [dict(name="3C", level="Sec 3", home="3-09", parents=["Mr Ben Ong"])]
    m["class_ix"] = {c["name"]: c for c in m["classes"]}
    m["rooms"] = [r for r in m["rooms"] if r["name"] != "LT1"]; m["room_parts"] = {}
    m["teachers"] = [y for y in m["teachers"] if y["name"] != "Mr Ben Ong"]
    s = R.new("Next", {"whole": True}, D5, D6, None, "main", MAKER, MAKER, m, CAL, "2026-10-01T09:00:00")
    got = T.fill(T.find(x["id"], MAKER), s, m, CAL, [D5])
    assert got["days"][D5][0]["classes"] == ["3B", "3C"], got["days"]
    assert got["gone"] == ["Quiz: 3A is not on the timetable now.", "Quiz: LT1 is not a room on the timetable now.", "Quiz: Mr Ben Ong is not on the timetable now."], got["gone"]

@t
def one_that_does_not_fit_the_day_is_said():
    m = copy.deepcopy(M); m["grid"] = {lv: ["LL" + "." * 24] * m["ND"] for lv in m["levels"]}
    got = T.fill(T.find(made()["id"], MAKER), draft(whole=True), m, CAL, [D5])
    assert [b["name"] for b in got["days"][D5]] == ["Hall talk"] and got["gone"] == ["Quiz: does not fit the day at 08:40, so it was left out."], got

@t
def who_sees_and_changes_them():
    fresh()
    s = maker.post("/api/specials", json=dict(name="Planner", who={"levels": ["Sec 3"]}, first=D5, last=D6, start="main")).get_json()
    url = f"/api/specials/{s['id']}"
    assert maker.post("/api/special-templates", json=dict(special=s["id"], name="Talk day")).get_json()["error"] == T.EMPTY
    maker.post(url + "/blocks", json=dict(days={D5: [block()]}, rev=s["rev"]))
    assert maker.post("/api/special-templates", json=dict(special=s["id"], name=" ")).status_code == 400
    assert other.post("/api/special-templates", json=dict(special=s["id"], name="Theirs")).status_code == 404
    got = maker.post("/api/special-templates", json=dict(special=s["id"], name="Talk day")).get_json()
    tid = next(x["id"] for x in got["templates"] if x["name"] == "Talk day")
    names = lambda c: [x["name"] for x in c.get("/api/special-templates").get_json()["templates"]]
    ready = [x["name"] for x in T.READY]
    assert "Talk day" in names(maker) and names(other) == ready and committee.get("/api/special-templates").status_code == 403
    assert other.delete(f"/api/special-templates/{tid}").status_code == 400 and maker.post(f"/api/special-templates/{tid}/school", json=dict(school=True)).status_code == 400
    assert approver.post(f"/api/special-templates/{tid}/school", json=dict(school=True)).status_code == 200 and "Talk day" in names(other)
    assert maker.delete(f"/api/special-templates/{tid}").status_code == 400, "the school's now"
    filled = maker.post(url + "/template", json=dict(template=tid, date=D6)).get_json()
    assert [b["name"] for b in filled["days"][D6]] == ["Hall talk"] and D5 not in filled["days"]
    assert other.post(url + "/template", json=dict(template=tid)).status_code == 404 and maker.post(url + "/template", json=dict(template="../x")).status_code == 400
    assert approver.delete(f"/api/special-templates/{tid}").status_code == 200 and names(other) == ready
    assert maker.delete("/api/special-templates/half-day").status_code == 400

@t
def a_renamed_teacher_is_followed():
    x = made()
    T.rename_teachers([("Mr Ben Ong", "Mr Ben Ong Wei"), (MAKER, "New Name")])
    got = T.find(x["id"], "New Name")
    assert got["days"][0][1]["teachers"] == ["Mr Ben Ong Wei"]

@t
def the_planner_loads_all_its_dates():
    fresh()
    s = maker.post("/api/specials", json=dict(name="Planner", who={"levels": ["Sec 3"]}, first=D5, last=D6, start="main")).get_json()
    url = f"/api/specials/{s['id']}/plan"
    maker.post(f"/api/specials/{s['id']}/blocks", json=dict(days={D5: [block(teachers=["Mr Ben Ong"]), block("Two", teachers=["Mr Ben Ong"])]}, rev=s["rev"]))
    d = maker.get(url).get_json()
    assert sorted(d["days"]) == [D5, D6] and d["levels"] == [["Sec 3", ["3A", "3B"]]] and d["can_change"] and d["unsent"] and len(d["times"]) == M["NP"]
    x = d["days"][D5]
    assert [b["name"] for b in x["blocks"]] == ["Hall talk", "Two"] and x["people"]["Mr Ben Ong"]["levels"] == ["Sec 3"] and x["place"]["3A"][0] == 0 and 11 not in x["place"]["3A"]
    assert any("3A has two special lessons at once" in c for c in d["clashes"])
    assert other.get(url).status_code == 404 and committee.get(url).get_json()["days"][D5]["people"] is None

@t
def no_day_is_dropped_or_emptied_unsaid():
    tpl = next(x for x in T.READY if x["id"] == "orientation")
    s = draft(); got = T.fill(tpl, s, M, CAL, [D5])
    assert got["gone"][:2] == ["Day 2 of the template was not used: no date is left for it.", "Day 3 of the template was not used: no date is left for it."], got["gone"]
    got = T.fill(dict(tpl, days=[[]]), s, M, CAL, [D5])
    assert got == dict(days={}, gone=["Mon 5 Oct stays as it was: nothing of the template goes on it."]), got

print(f"{COUNT} template tests passed")
