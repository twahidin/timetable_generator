"""free_then's answers are pinned: the special timetables' check of who is free shares its code (free.kept_out), and must not change them:
.venv/bin/python tests/test_relief_free.py"""
import copy, datetime, hashlib, json, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
from exams import fake  # noqa: E402
from exams.relief_links import Links  # noqa: E402
from relief import free as F, lessons as L, settings as S  # noqa: E402

PINNED = "78479c35fb6bc0ed"
DAY = datetime.date(2026, 10, 5)
NAMES = [n for n, _ in fake.TEACHERS]

def school():
    pub = fake.sample_pub()
    rule = lambda **k: dict(dict(rule="Not available", scope="Teacher", strength="Must", day="Mon", week="Both"), **k)
    m = pub["model"]
    m["setup"]["rules"] += [rule(target="Mr Ben Ong", strength="Should", **{"from": 0, "to": 3}), rule(target="Ms Chloe Tan", **{"from": 9, "to": 12}),
                            dict(rule="Keep free together", scope="Department", target=m["setup"]["teachers"][0]["dept"], strength="Should", day="Mon", week="Both", **{"from": 3, "to": 8})]
    m["setup"]["school"] = dict(m["school"], periods_per_day=m["NP"])
    m["setup"]["staff_periods"] = [dict(_id="s1", name="Planning time", teachers=["Mr Hafiz Rahman"], days=["Mon"], times=["10:40", "11:20"])]
    return pub

def cover(p, n, **k): return dict(dict(key=f"k{p}", date=DAY.isoformat(), day="Odd Mon", p=p, n=n, subject="English", classes=["3A"], group="Entire Class", needed=True), **k)

RECORDS = [dict(id="a", teacher="Ms Grace Yeo", dates=[DAY.isoformat()], periods=[0, 5], lessons=[cover(3, 1, relief="Mr Ivan Lee")]),
           dict(id="b", teacher="Mr Daniel Koh", dates=[DAY.isoformat()], periods=None, exams=dict(kind="exam", id="x"), lessons=[cover(1, 2, relief="Mr Ben Ong")])]

def settings():
    s = dict(S.DEFAULTS if hasattr(S, "DEFAULTS") else {}, calendar=copy.deepcopy(fake.CAL), limits=dict(never=["Ms Aisha Rahman"], other_per_day=2), fat_role="")
    s["calendar"]["terms"][0]["id"] = "t4"
    week = {d: dict(kind="in", start="08:00", end="10:00") for d in ("Mon", "Tue", "Wed", "Thu", "Fri")}
    s["in_hours"] = dict(people={"Mr Ivan Lee": {"t4": dict(week=week, dates={})}})
    return s

def answers():
    pub, st, out = school(), settings(), []
    for links in (None, Links(pub, st["calendar"], []), Links(pub, st["calendar"], [fake.approved_exam(fake.sample_pub())])):
        for who in NAMES:
            for x in L.on_date(pub, st["calendar"], who, DAY):
                for records in ([], RECORDS):
                    out.append([who, x["key"], F.free_then(pub, st, records, x, who, links=links)])
    return out

got = answers()
kinds = {b["why"].split(":")[0] for _, _, g in got for b in g["busy"]}
assert len(got) > 40 and any("Not in school" in k for k in kinds) and {"Invigilating", "Teacher-only period"} <= kinds, kinds
mark = hashlib.sha256(json.dumps(got, sort_keys=True, default=str).encode()).hexdigest()[:16]
if sys.argv[1:] == ["pin"]: print(mark, len(got), kinds, {m for _, _, g in got for x in g["groups"] for p in x["people"] for m in p["marks"]})
else:
    assert mark == PINNED, "free_then answers something else now: " + mark
    print("1 free_then test passed")
