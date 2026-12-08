"""Fixtures for the special timetable tests (set DATA_DIR before importing this): the sample school with what the real
model has and the sample lacks, and a special timetable made on it."""
from exams import fake as F
from specials import rules as R

MAKER, APPROVER, OTHER = "Ms Test Maker", "Ms Test Approver", "Mr Test Other"
NOW = "2026-10-01T09:00:00"
CAL = F.CAL


def school() -> dict:
    """the sample publish with a grid (period 11, the twelfth, a break for every level and day), no class grids, and the
    class, teacher and room indexes the real model has"""
    pub = F.sample_pub()
    m = pub["model"]
    m["grid"] = {lv: ["L" * 11 + "." + "L" * 14] * m["ND"] for lv in m["levels"]}
    m["cgrid"] = {}
    m["class_ix"] = {c["name"]: c for c in m["classes"]}
    m["teacher_ix"] = {t["name"]: t for t in m["teachers"]}
    m["room_ix"] = {r["name"]: r for r in m["rooms"]}
    assert not any(x["p"] <= 11 < x["p"] + x["n"] for x in m["lessons"]), "a sample lesson covers the break"
    return pub


def sp(pub, name="Orientation week", who=None, first="2026-10-05", last="2026-10-09", periods=None, start="empty", **over) -> dict:
    s = R.new(name, who if who is not None else {"levels": ["Sec 3"]}, first, last, periods, start,
              over.pop("by", MAKER), over.pop("in_charge", MAKER), pub["model"], CAL, NOW)
    s.update(over)
    return s


def approve_now(s) -> dict:
    R.send(s, MAKER, NOW, [])
    R.approve(s, APPROVER, NOW, [])
    return s
