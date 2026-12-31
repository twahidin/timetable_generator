"""Plain-assert tests for the planner's activities (specials/blocks.py) and their route: .venv/bin/python tests/test_specials_blocks.py"""
import copy
from test_specials_routes import A, M, CAL, D5, D6, MAKER, REV, SF, maker, other, committee, client   # its app, school and people; its tests run first
from specials import blocks as B, files, overlay as O, rules as R  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

def draft(start="main", **who):
    return R.new("Orientation", who or {"levels": ["Sec 3"]}, D5, D6, None, start, MAKER, MAKER, M, CAL, "2026-10-01T09:00:00")

def block(name="Hall talk", p=1, n=1, classes=("3A", "3B"), **k):
    return dict(dict(id=None, p=p, n=n, name=name, kind="", own=False, places=[], cps=False, teachers=[], classes=list(classes)), **k)

def sent(s, iso=D5):
    return [{k: v for k, v in b.items() if k != "rows"} for b in B.blocks_of(s, iso)]

def put(s, *bs, iso=D5, **k):
    return B.set_days(s, M, CAL, {iso: list(bs)}, **k)

def main_there(s, cls, q):
    laid = O.lay_on(dict(model=M, meta={}), [R.as_laid(s)], CAL, D5)
    return [x["subject"] for x in O.day_lessons(laid, D5, CAL) if cls in x["classes"] and x["p"] <= q < x["p"] + x["n"] and not x.get("special")]

@t
def every_kind_goes_there_and_back():
    s = draft()
    bs = [block("Own", own=True, cps=True), block("Stations", p=3, places=["Hall", "LT1"], teachers=["Mr Ben Ong"]), block("Recess", p=5, kind="break"),
          block("Talk", p=6, places=["Hall"], cps=True, teachers=["Mr Ivan Lee"]), block("", p=8, kind="free", classes=["3A"]), block("", p=14, kind="home", n=None)]
    ids = put(s, *bs)[D5]
    got = sent(s)
    assert [b["id"] for b in got] == ids and len(set(ids)) == 6
    for b, g in zip(bs, got):
        want = dict(b, id=g["id"], group=R.ENTIRE, name=b["name"] or {"free": "Nothing then", "home": "Dismissal"}[b["kind"]], n=b["n"] or M["NP"] - 14)
        assert g == want, (g, want)
    rows = B.blocks_of(s, D5)[0]["rows"]
    assert rows == [dict(classes=["3A"], teachers=["Ms Aisha Rahman"], room="3-01"), dict(classes=["3B"], teachers=["Ms Chloe Tan"], room="3-02")], rows
    assert B.blocks_of(s, D5)[3]["rows"][0]["teachers"] == ["Ms Aisha Rahman", "Ms Chloe Tan", "Mr Ivan Lee"]
    assert B.blocks_of(s, D5)[1]["rows"][0]["room"] == "Hall / LT1"

@t
def moving_gives_the_main_lesson_back():
    s = draft()
    was = main_there(s, "3A", 6)
    assert was
    n, = put(s, block(p=6, n=3))[D5]
    assert main_there(s, "3A", 6) == []
    assert put(s, block(p=12, id=n))[D5] == [n]
    assert main_there(s, "3A", 6) == was and s["changed"] == {D5: {"3A": [12], "3B": [12]}}, s["changed"]
    put(s)
    assert s["lessons"] == [] and s["changed"] == {}

@t
def started_empty_stays_empty():
    s = draft("empty")
    was = copy.deepcopy(s["changed"])
    put(s, block(p=6)); put(s)
    assert s["changed"] == was

@t
def undo_is_no_change():
    s = draft()
    put(s, block(own=True), block("Talk", p=4, places=["Hall"])); put(s, block("Tue"), iso=D6)
    before, fp = sent(s), R.fp(s)
    put(s, before[0]); assert R.fp(s) != fp
    s["approved"] = dict(lessons=[dict(x) for x in s["lessons"]])
    put(s, *before)
    assert sent(s)[0] == before[0]
    s2 = draft(); put(s2, block("A"), block("B", p=4)); s2["approved"] = R.public(s2); old, fp = sent(s2), R.fp(s2)
    put(s2, old[0]); put(s2, *old)
    assert R.fp(s2) == fp, "taken out and put back: what was approved"

@t
def one_made_on_the_class_page_is_a_block_and_unchanged_by_others():
    s = draft()
    lid = R.put_lesson(s, M, CAL, dict(date=D5, p=2, n=1, name="Old way", classes=["3A"], teachers=["Mr Ben Ong"], room="Hall"))
    row = dict(s["lessons"][0])
    got = sent(s)
    assert got[0]["id"] == lid and got[0]["places"] == ["Hall"] and got[0]["teachers"] == ["Mr Ben Ong"]
    put(s, got[0], block(p=7))
    assert s["lessons"][0] == row, "not one key more"

@t
def a_row_changed_on_the_class_page_leaves_its_block():
    s = draft()
    n, = put(s, block("Own", own=True, cps=True))[D5]
    x = s["lessons"][0]
    R.put_lesson(s, M, CAL, dict(id=x["id"], date=D5, p=3, n=1, name="Own", classes=["3A"], teachers=[], room="3-01"))
    got = sent(s)
    assert [(b["id"] == n, b["classes"], b["p"]) for b in got] == [(True, ["3B"], 1), (False, ["3A"], 3)], got
    put(s, block("Stations", p=9, places=["Hall", "LT1"]))
    x = s["lessons"][0]
    R.put_lesson(s, M, CAL, dict({k: x[k] for k in ("id", "date", "p", "n", "classes", "room")}, name="Stations 2", teachers=[]))
    assert sent(s)[0]["places"] == ["Hall", "LT1"] and sent(s)[0]["name"] == "Stations 2"

@t
def named_teachers_go_where_someone_is_missing():
    s = draft()
    put(s, block(own=True, cps=True, teachers=["Mr Ben Ong", "Mr Ivan Lee"]), free=lambda iso, who, b, bs: who != "Ms Chloe Tan")
    rows = B.blocks_of(s, D5)[0]["rows"]
    assert [r["teachers"] for r in rows] == [["Ms Aisha Rahman", "Mr Ivan Lee"], ["Mr Ben Ong"]], rows
    assert sent(s)[0]["teachers"] == ["Mr Ivan Lee", "Mr Ben Ong"] or sent(s)[0]["teachers"] == ["Mr Ben Ong", "Mr Ivan Lee"]

@t
def fresh_classes_start_again_and_nothing_changes_when_refused():
    s = draft()
    R.set_cells(s, M, CAL, D5, "3A", [20], False); R.set_cells(s, M, CAL, D5, "3B", [20], False)
    put(s, block(), fresh=["3A"])
    assert s["changed"][D5] == {"3A": [1], "3B": [1, 20]}, s["changed"]
    was = copy.deepcopy(s)
    for bad, kind in ((block(p=30), ValueError), (block(classes=["9Z"]), ValueError), (block(name=""), ValueError), (block(kind="party"), TypeError), (block(places="Hall"), TypeError), (block(classes=[]), ValueError), (block(p=True), ValueError), ("x", TypeError)):
        try: B.set_days(s, M, CAL, {D5: [block()], D6: [bad]})
        except kind: pass
        else: raise AssertionError(bad)
        assert s == was, bad

@t
def a_renamed_teacher_is_followed():
    s = SF.save(draft(), MAKER)
    put(s, block(places=["Hall"], cps=True, teachers=["Mr Ivan Lee"])); s = SF.save(s, MAKER)
    files.rename_teachers([("Mr Ivan Lee", "Mr Ivan Lee Wei")])
    x = SF.load(s["id"])["lessons"][0]
    assert x["named"] == ["Mr Ivan Lee Wei"] and x["teachers"][-1] == "Mr Ivan Lee Wei"
    SF.delete(s["id"])

@t
def the_route_saves_days_once():
    r = maker.post("/api/specials", json=dict(name="Planner", who={"levels": ["Sec 3"]}, first=D5, last=D6, start="main")).get_json()
    url = f"/api/specials/{r['id']}"
    got = maker.post(url + "/blocks", json=dict(days={D5: [block(own=True, cps=True)], D6: [block("Talk", places=["Hall"])]}, rev=r["rev"]))
    assert got.status_code == 200 and got.get_json()["special"]["rev"] == r["rev"] + 1, got.get_json()
    rev = r["rev"] + 1
    d = maker.get(url + "?date=" + D5).get_json()
    assert d["blocks"][0]["own"] and d["parents"]["3A"] == ["Ms Aisha Rahman"] and d["homes"]["3B"] == "3-02"
    old = maker.post(url + "/blocks", json=dict(days={D5: []}, rev=r["rev"]))
    assert old.status_code == 409 and old.get_json()["error"] == REV
    assert other.post(url + "/blocks", json=dict(days={D5: []}, rev=rev)).status_code == 404
    assert committee.post(url + "/blocks", json=dict(days={D5: []}, rev=rev)).status_code == 403
    for bad in (dict(days=[]), dict(days={}), dict(days={D5: "x"}), dict(days={"2026-13-01": []}), dict(days={D5: [block(teachers=[1])]}), dict(days={D5: []}, fresh="3A")):
        assert maker.post(url + "/blocks", json=dict(bad, rev=rev)).status_code == 400, bad
    assert maker.delete(url + f"?rev={rev}").status_code == 200

@t
def the_sheet_route_reads_and_saves_nothing():
    import datetime, io, openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws["B2"] = datetime.datetime(2026, 10, 5)
    for i, row in enumerate((("Time", "Sec 3"), ("0800 - 0820", "Talk [Hall]"), ("0820 - 0840", "Class time [CCE Classes]")), 3):
        ws.cell(i, 2, row[0]); ws.cell(i, 3, row[1])
    b = io.BytesIO(); wb.save(b)
    up = lambda c, data, **k: c.post("/api/specials/sheet", data=dict(k, **({"file": (io.BytesIO(data), "p.xlsx")} if data is not None else {})), content_type="multipart/form-data")
    was = [s["id"] for s in SF.all_saved()]
    got = up(maker, b.getvalue())
    assert got.status_code == 200 and [x["name"] for x in got.get_json()["days"][D5]] == ["Talk", "Class time"], got.get_json()
    assert up(maker, None).status_code == 400 and up(maker, b"no").get_json()["error"].startswith("That is not an Excel file")
    assert up(maker, b.getvalue(), tab="Gone").status_code == 400 and up(committee, b.getvalue()).status_code == 403
    assert [s["id"] for s in SF.all_saved()] == was

@t
def a_new_name_on_the_class_page_keeps_what_the_planner_knows():
    s = draft(); put(s, block("Own", own=True, cps=True, classes=["3A"]), block("Talk", p=3, places=["Hall"], cps=True, teachers=["Mr Ben Ong"]))
    for x in list(s["lessons"]): R.put_lesson(s, M, CAL, dict({k: x[k] for k in ("id", "date", "p", "n", "classes", "teachers", "room", "group")}, name="New " + x["name"]))
    assert [(b["name"], b["own"], b["cps"], b["teachers"]) for b in sent(s)] == [("New Own", True, True, []), ("New Talk", False, True, ["Mr Ben Ong"])], sent(s)
    x = s["lessons"][0]; R.put_lesson(s, M, CAL, dict({k: x[k] for k in ("id", "date", "p", "n", "classes", "name", "group")}, teachers=["Mr Ben Ong"], room="LT1"))
    assert [(b["own"], b["cps"], b["places"], b["teachers"]) for b in sent(s)][0] == (False, False, ["LT1"], ["Mr Ben Ong"]), sent(s)

print(f"{COUNT} activity tests passed")
