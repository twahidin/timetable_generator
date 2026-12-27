"""Plain-assert tests for study periods: run with .venv/bin/python tests/test_study_periods.py"""
import copy, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from ttgen import spec as S, study, reader, template, export, verify  # noqa: E402
from ttgen.samples import secondary  # noqa: E402
import helper, store  # noqa: E402
n = 0
def t(f): global n; f(); n += 1

def model_for(sp, placed):
    """a timetable model from hand-placed lessons: placed = [(day index, p, n, classes, subject, group, teachers, room)]
    (as tests/test_staff_periods.py builds one; copied, because importing that file runs its tests)"""
    sp = copy.deepcopy(sp); reader.derive(sp); days = list(sp["day_structure"][sp["school"]["levels"][0]].keys())
    level = {c["class"]: c["level"] for c in sp["classes"]}
    L = [dict(id=i + 1, d=d, p=p, n=n_, level=level.get(cls[0], "") if cls else "", block="", classes=cls, subject=s, group=g, teachers=tt, room=r, ext=False, rain="")
         for i, (d, p, n_, cls, s, g, tt, r) in enumerate(placed)]
    m = export._model(sp, days, L); m.setdefault("checked_setup", sp); return m
def _sample():
    sp = secondary(); sp["school"].update(start_time="07:40", period_minutes=20, periods_per_day=26); sp["students"] = []; return sp

ROW = dict(_id="s1", name="Self-study", classes=["1A"], groups=[], week="Both", days=["Tue"], times=["09:40", "10:40"])
ONE = dict(ROW, week="Odd")                       # one model day, so one box and one warning
BOTH = dict(ONE, groups=["G A", "G/B 1"])
_days = list(_sample()["day_structure"][_sample()["school"]["levels"][0]].keys()); TUE = _days.index("Odd Tue")
def school(row=None, students=()):
    sp = _sample()
    if row: sp["study_periods"] = [row]
    sp["students"] = [dict(id=f"X{i}", name=f"Pupil {i}", level="Sec 1", **{"class": cls}, groups=gs) for i, (cls, gs) in enumerate(students)]
    return sp
def lesson(subject, group, p=6, classes=("1A",), d=TUE, n_=1): return (d, p, n_, list(classes), subject, group, [], "")
WHOLE = lesson("CCE", export.ENTIRE)
def cells_and_warnings(sp, placed):
    m = model_for(sp, placed); return study.study_cells(m), study.study_warnings(m, sp)
def who(sp, placed): return [c["who"] for c in study.study_cells(model_for(sp, placed))]

@t
def broken_lists_are_empty():
    for v in ("absent", None, "x", [None, 3]):
        sp = school()
        if v != "absent": sp["study_periods"] = v
        assert study.study_rows(sp) == [] and study.study_items(sp) == []
        m = model_for(sp, [WHOLE]); assert study.study_cells(m) == [] and study.study_warnings(m, sp) == []
    assert study.study_rows(None) == [] and study.study_items({}) == [] and study.study_cells({}) == []
    m = model_for(school(ONE), []); m.pop("setup"); assert study.study_cells(m) == []

@t
def faults_say_what_is_wrong():
    sp = school(); f = lambda **k: study.study_faults(sp, dict(ROW, **k))
    assert f() == []
    assert f(classes=["1A", "9Z"]) == [(False, "9Z is not on step 2.")]
    assert f(days=["Tue", "Sat"]) == [(False, "Sat is not a weekday.")]
    assert f(name=" ") == [(True, "It has no name.")]
    assert f(name="x" * 61) == [(True, "Its name is longer than 60 letters.")] and f(name="x" * 60) == []
    assert f(classes=[]) == [(True, "No class is in it.")]
    assert f(classes=["9Z"]) == [(False, "9Z is not on step 2."), (True, "No class is in it.")]
    assert f(days=[]) == [(True, "It has no day.")]
    assert f(times=["x", None]) == [(True, "Its From and To times are not times.")] and f(times=["09:40"]) == [(True, "Its From and To times are not times.")]
    assert f(times=["10:40", "10:40"]) == [(True, "Its To time is not after its From time.")]
    out = [(True, "It is outside the school day.")]
    assert f(times=["06:00", "07:40"]) == out and f(times=["16:20", "17:00"]) == out and f(times=["07:00", "08:00"]) == []
    assert study.study_faults(dict(sp, school={}), ROW) == [] and study.study_items(dict(sp, school={}, study_periods=[ROW])) == []
    assert study.study_items(dict(sp, study_periods=[dict(ROW, days=[])])) == []

@t
def items_fall_on_the_right_periods():
    sp = school(ROW); its = study.study_items(sp)
    assert its == [dict(id="sp.s1.Tue", row=0, name="Self-study", classes=["1A"], groups=[], week="Both", day="Tue", times=["09:40", "10:40"], minutes=(580, 640), periods=(6, 8))], its
    two = study.study_items(school(dict(ROW, days=["Thursday", "tues"], classes=["1A", "9Z"])))
    assert [(x["day"], x["classes"]) for x in two] == [("Tue", ["1A"]), ("Thu", ["1A"])]
    sp["school"]["weeks"] = 1; sp["study_periods"] = [ONE]; assert study.study_items(sp)[0]["week"] == "Both"
    c = study.study_cells(model_for(school(ROW), []))
    assert c == [dict(d=d, p=6, n=3, name="Self-study", t0="9.40", t1="10.40", m0=580, m1=640, who={"1A": []}, row=0) for d in (TUE, TUE + 5)], c

@t
def the_legend_line():
    assert study.study_line(ROW, []) == "Self-study · whole class · Tue · 9.40 to 10.40"
    assert study.study_line(dict(ROW, week="Odd", days=["Thu", "Tue"]), ["G A", "G/B 1"]) == "Self-study · G A, G/B 1 · Odd Tue and Thu · 9.40 to 10.40"

@t
def a_lesson_wins():
    assert who(school(ONE), []) == [{"1A": []}]
    assert who(school(ONE), [lesson("CCE", export.ENTIRE, p=5), lesson("CCE", export.ENTIRE, p=9), lesson("CCE", export.ENTIRE, d=TUE + 1), lesson("CCE", export.ENTIRE, classes=("1B",))]) == [{"1A": []}]
    for p, n_ in ((5, 2), (8, 1)): assert who(school(ONE), [lesson("CCE", export.ENTIRE, p=p, n_=n_)]) == []
    assert who(school(ONE), [WHOLE]) == [] and who(school(ONE), [lesson("SCI 1", "G Z")]) == []
    assert who(school(BOTH), [lesson("English", "G A")]) == [{"1A": ["G/B 1"]}]                   # no students listed
    assert who(school(BOTH), [lesson("English", "G Z")]) == [{"1A": ["G A", "G/B 1"]}]            # a group the row does not name
    assert who(school(BOTH), [WHOLE]) == []
    assert who(school(dict(ONE, classes=["1A", "1B"])), [WHOLE]) == [{"1B": []}]

@t
def a_class_that_left_the_lesson_is_free():
    m = model_for(school(ONE), [WHOLE]); m["lessons"][0]["left"] = ["1A"]
    assert [c["who"] for c in study.study_cells(m)] == [{"1A": []}]

@t
def students_decide_whether_a_group_is_free():
    studs = [("1A", ["G A", "SCI 1"]), ("1A", ["G A", "SCI 1"]), ("1A", ["G/B"]), ("1A", ["G/B", "G/B 1"]), ("1B", ["G A"])]
    row = dict(ONE, groups=["G A", "G/B"])
    cells, ws = cells_and_warnings(school(row, studs), [lesson("Science", "SCI 1", p=7)])
    assert [c["who"] for c in cells] == [{"1A": ["G/B"]}]
    assert [w["text"] for w in ws] == ["G A has Science on Odd Tue period 7 during Self-study (9.40 to 10.40)."], ws
    cells, ws = cells_and_warnings(school(row, studs), [lesson("Science", "G/B 1")])
    assert [c["who"] for c in cells] == [{"1A": ["G A", "G/B"]}] and ws == [], ws
    cells, ws = cells_and_warnings(school(row, studs), [WHOLE])                                     # the whole class has a lesson: every listed student has it
    assert cells == [] and [w["text"].split(" has ")[0] for w in ws] == ["G A", "G/B"]
    cells, ws = cells_and_warnings(school(ONE, studs), [lesson("Science", "SCI 1")])                 # no groups named: the lessons that hold the class
    assert cells == [] and len(ws) == 1 and ws[0]["text"].startswith("1A has Science on ")

@t
def one_warning_for_each_group_taken_out():
    sp = school(BOTH); placed = [lesson("Science", "G/B 1", p=8), lesson("English", "G A", p=7), lesson("History", "G A", p=6)]
    m = model_for(sp, placed); ws = study.study_warnings(m, sp)
    assert [w["text"] for w in ws] == ["G A has History on Odd Tue period 6 during Self-study (9.40 to 10.40).", "G/B 1 has Science on Odd Tue period 8 during Self-study (9.40 to 10.40)."], ws
    w = ws[0]
    assert (w["kind"], w["strength"], w["crit"], w["group"]) == ("rule", "Prefer", "", "1A") and w["key"] == f"rule:study-s1:3|1A|G A|{TUE}"
    assert w["where"] == dict(cls="1A", day="Odd Tue", period=6, id=3, row="G A"), w["where"]
    assert helper.suggest(m, sp, m["days"], w)["suggestions"] == []
    two = school(dict(ONE, _id="s2")); two["study_periods"].append(dict(ONE, _id=None, name="Reading"))
    keys = [x["key"] for x in study.study_warnings(model_for(two, [WHOLE]), two)]
    assert keys == [f"rule:study-s2:1|1A||{TUE}", f"rule:study-1:1|1A||{TUE}"], keys
    mm = model_for(sp, placed); all_ = verify.warnings(mm, sp)["warnings"]
    assert [x["text"] for x in all_ if x["key"].startswith("rule:study-")] == [x["text"] for x in ws]
    for bare in (school(), dict(school(), study_periods=[])):
        assert verify.warnings(model_for(bare, placed), bare)["warnings"] == [x for x in all_ if not x["key"].startswith("rule:study-")]

@t
def a_warning_comes_from_the_setup_it_is_checked_against():
    m = model_for(school(), [WHOLE])                                            # the model's own setup has no rows
    assert len(study.study_warnings(m, school(ONE))) == 1 and study.study_cells(m) == []

def round_trip(sp, drop=False):
    import openpyxl
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f: path = f.name
    try:
        template.write_template(sp, path)
        if drop: wb = openpyxl.load_workbook(path); del wb["Study periods"]; wb.save(path)
        return reader.read_template(path)
    finally: os.unlink(path)

@t
def the_workbook_keeps_the_rows():
    rows = [dict(name="Self-study", classes=["1A", "1B"], groups=["G A", "G/B 1"], week="Both", days=["Tue", "Thu"], times=["09:40", "10:40"]),
            dict(name="Reading", classes=["1A"], groups=[], week="Even", days=["Mon"], times=["14:20", "15:20"]),
            dict(name="", classes=[], groups=[], week="Both", days=[], times=["09:40", "10:40"])]
    sp = secondary(); sp["study_periods"] = copy.deepcopy(rows)
    back = round_trip(sp)
    assert back["study_periods"] == rows and not [e for e in back["extra_sheets"] if e["name"] == "Study periods"]
    assert round_trip(secondary())["study_periods"] == [] and round_trip(sp, drop=True)["study_periods"] == []
    assert back["rules"] == round_trip(secondary())["rules"] and back["lessons"] == round_trip(secondary())["lessons"]
    assert round_trip(dict(sp, study_periods=[dict(rows[0], times=["x", None])]))["study_periods"][0]["times"] == [None, None]

@t
def no_rows_keep_the_configuration_id():
    assert store._strip(dict(a=1, study_periods=[])) == store._strip(dict(a=1))
    assert store._strip(dict(a=1, study_periods=[ROW])) != store._strip(dict(a=1))

@t
def the_check_still_passes():
    def tiny(row):                        # one planned subject, one of its lessons during the study period: a timetable the check passes
        sp = school(row); row_ = next(x for x in sp["lessons"] if "1A" in x["classes"] and x["code"] == export.ENTIRE)
        sp["lessons"], sp["blocks"] = [dict(row_, classes=["1A"], teachers=[])], []
        return model_for(sp, [lesson(row_["subject"], export.ENTIRE, d=d) for d in range(row_["periods"])])
    a, b = tiny(None), tiny(ONE)
    assert b["planned"] and b["checks"]["ok"], b["checks"]["problems"]
    assert a["checks"] == b["checks"] and a["planned"] == b["planned"]

@t
def the_skill_names_the_sheet_and_the_version():
    s = open(os.path.join(ROOT, "skill/school-timetable-generator/SKILL.md"), encoding="utf-8").read()
    assert S.SKILL_VERSION == "2026-11.14" and "Skill version: 2026-11.14" in s and "`Study periods`" in s and "| Study periods |" in s
    assert "Study periods" in open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()

# tests are added above this line by each task
if __name__ == "__main__": print(f"{n} checks passed")
