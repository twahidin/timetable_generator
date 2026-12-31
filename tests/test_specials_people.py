"""Plain-assert tests for who is free for an activity (specials/people.py): .venv/bin/python tests/test_specials_people.py"""
import copy, datetime, json, os, time
from test_specials_routes import A, M, CAL, D5, D6, MAKER, SF, maker, other, approver, fresh, send   # its app and school; its tests run first
from exams import fake  # noqa: E402
from exams.relief_links import Links  # noqa: E402
from relief import absences as AB, lessons as L, people as RP, settings as RS  # noqa: E402
from specials import blocks as B, overlay as O, people as P, review as V, rules as R  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = dict(meta={}, model=M)
STAFF = RP.people(PUB, [])
ST = dict(calendar=CAL)
PAR = B.parents_of(M)

def draft(start="main", who=None):
    return dict(R.new("Orientation", who or {"levels": ["Sec 3"]}, D5, D6, None, start, MAKER, MAKER, M, CAL, "2026-10-01T09:00:00"), id="5p0001")

def day(sp, records=(), others=(), links=None, settings=ST, iso=D5):
    return P.day_people(PUB, settings, list(records), links, sp, list(others), CAL, iso, STAFF)

def block(name="Talk", p=1, n=1, classes=("3A", "3B"), **k):
    return dict(dict(id=None, p=p, n=n, name=name, kind="", own=False, places=[], cps=False, teachers=[], classes=list(classes)), **k)

def free_names(sp, people, bs, i=0):
    return {n for n, me in people.items() if not P.why_not(me, n, bs, i, PAR, P.empties(sp).get(D5))}

@t
def the_shared_cases():
    for c in json.load(open(os.path.join(ROOT, "tests", "free_vectors.json"))):
        assert P.why_not(c["person"], c["name"], c["blocks"], c["i"], c["parents"], c["empty"]) == c["why"], c["say"]

@t
def a_freed_level_frees_its_teachers_and_no_others():
    """held against the laid timetable itself: free is exactly nobody's lesson running and no block-out"""
    sp = draft(); people = day(sp)
    for p in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12):      # period 12 (11) is outside the day
        b = block(p=p, n=2)
        s = copy.deepcopy(sp)
        B.set_days(s, M, CAL, {D5: [b]})
        laid = O.lay_on(PUB, [R.as_laid(s)], CAL, D5)
        on = {x for y in O.day_lessons(laid, D5, CAL) if not y.get("special") and y["p"] < p + 2 and p < y["p"] + y["n"] for x in y["teachers"]}
        off = {n for n, me in people.items() if set(me["off"]) & {p, p + 1}}
        assert free_names(sp, people, [b]) == set(people) - on - off, p
    assert {n for n, me in people.items() if me["off"]} == {"Mr Ivan Lee"} and people["Mr Ivan Lee"]["off"] == list(range(6)), "his Must block-out"

@t
def away_on_relief_or_on_duty_is_not_available_with_no_reason():
    rec = dict(id="r1", teacher="Mr Ben Ong", dates=[D5], periods=[2, 3], reason="Private", lessons=[dict(key="k", date=D5, day="Odd Mon", p=8, n=1, needed=True, relief="Ms Chloe Tan", classes=["4A"], subject="Maths")])
    people = day(draft(), [rec])
    assert people["Mr Ben Ong"]["off"] == [2, 3, 8] and people["Ms Chloe Tan"]["off"] == [8] and "Private" not in json.dumps(people)
    assert day(draft(), [dict(rec, cancelled=True)])["Mr Ben Ong"]["off"] == []
    st = dict(ST, left_out=[dict(who="Ms Chloe Tan", start=D5, end=D5, note="Private")], limits=dict(never=["Mr Ben Ong"]))
    assert day(draft(), settings=st) == day(draft()), "left out of relief, or never on it: about giving relief alone"
    links = Links(PUB, CAL, [fake.approved_exam(PUB)])
    assert any(set(me["off"]) - set(range(6)) for me in day(draft(), links=links).values()), "an invigilator"

@t
def the_absences_it_made_itself_do_not_count():
    rec = dict(id="r1", teacher="Mr Ben Ong", dates=[D5], periods=None, exams=dict(kind="special", id="5p0001"),
               lessons=[dict(key="k", date=D5, day="Odd Mon", p=6, n=3, needed=True, classes=["3A"], subject="Science")])
    assert day(draft(), [rec])["Mr Ben Ong"]["off"] == []
    assert day(draft(), [dict(rec, exams=dict(kind="special", id="5p0002"))])["Mr Ben Ong"]["off"] == [6, 7, 8]

@t
def another_special_timetable_holds_and_frees():
    o = dict(draft(who={"levels": ["Sec 4"]}), id="5p0009")
    B.set_days(o, M, CAL, {D5: [block("Camp", p=1, n=2, classes=["4A"], teachers=["Ms Grace Yeo"])]})
    people = day(draft(), others=[R.as_laid(o)])
    assert people["Ms Grace Yeo"]["other"] == [dict(p=1, n=2, name="Camp")] and not any(x["p"] == 1 for x in people["Mr Daniel Koh"]["main"])

@t
def a_class_parent_who_teaches_on_is_not_there():
    sp = draft(who={"classes": ["3A"]})
    people = {D5: day(sp)}
    ben = copy.deepcopy(people)
    ben[D5]["Ms Aisha Rahman"]["main"] = [dict(p=6, n=3, classes=["3A", "4A"], subject="English")]
    b = block("Class time", p=6, classes=["3A"], own=True, cps=True)
    B.set_days(sp, M, CAL, {D5: [b]}, free=P.free_for(sp, ben, PAR))
    assert B.blocks_of(sp, D5)[0]["rows"][0]["teachers"] == [] and B.blocks_of(sp, D5)[0]["cps"]
    assert "Class time in period 7: nobody is with 3A." in V.review(sp, PUB, CAL, [])["told"][D5]
    B.set_days(sp, M, CAL, {D5: [b]}, free=P.free_for(sp, people, PAR))
    assert B.blocks_of(sp, D5)[0]["rows"][0]["teachers"] == ["Ms Aisha Rahman"]

@t
def the_approver_is_told_who_is_not_available():
    sp = draft()
    B.set_days(sp, M, CAL, {D5: [block(p=2, n=2, teachers=["Mr Ivan Lee"])]})
    line = "Mr Ivan Lee: not available in period 3, and is with Talk."
    assert line in V.review(sp, PUB, CAL, [], people={D5: day(sp)})["told"][D5] and line not in V.review(sp, PUB, CAL, [])["told"][D5]

@t
def the_routes_give_and_use_it():
    fresh()
    r = maker.post("/api/specials", json=dict(name="Planner", who={"levels": ["Sec 3"]}, first=D5, last=D6, start="main")).get_json()
    url = f"/api/specials/{r['id']}"
    d = maker.get(url + "?date=" + D5).get_json()
    assert d["people"]["Mr Ivan Lee"]["off"] and d["people"]["Ms Aisha Rahman"]["levels"] == ["Sec 3"] and d["empty"] == {}
    got = maker.post(url + "/blocks", json=dict(days={D5: [block("Class time", p=1, own=True, cps=True)]}, rev=r["rev"])).get_json()
    assert [x["teachers"] for x in got["special"]["lessons"]] == [["Ms Aisha Rahman"], ["Ms Chloe Tan"]]
    assert maker.get(url + "?date=2026-10-07").get_json()["people"] is None

print(f"{COUNT} who is free tests passed")
