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
    assert f(name="x" * 60 + " ") == [] and f(name=" " + "x" * 61) == [(True, "Its name is longer than 60 letters.")]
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
    # the helper has no ways for these: it says so, and tries nothing (a move can clear one, so "no fix settles this" would be wrong)
    tried, was = [], (helper.chain, helper.fixes.judge)
    helper.chain = helper.fixes.judge = lambda *a, **k: tried.append(a) or dict(state="no", why="x")
    try: out = helper.suggest(m, sp, m["days"], w)
    finally: helper.chain, helper.fixes.judge = was
    assert out == dict(suggestions=[], none=helper.NOTHING, blocked=[]) and tried == [], (out, len(tried))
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

# ---- the box on class and student timetables
import json, openpyxl  # noqa: E402
def boxes(v): return [c for c in v["cells"] if c.get("study")]
def lines_of(v): return [e["text"] for e in v["legend"] if e.get("study")]
def pupil(m, i): return next(s for s in m["students"] if s["id"] == f"X{i}")
MATH = lesson("Mathematics", export.ENTIRE, p=1)                                   # a lesson well away from the box

@t
def the_class_view_shows_the_box_and_no_new_count():
    placed = [MATH, lesson("English", "G A", d=TUE + 5)]                           # Even Tue: one of the two groups has a lesson
    row = dict(BOTH, week="Both"); m0, m = model_for(school(), placed), model_for(school(row), placed)
    v0, v = export.class_view(m0, "1A"), export.class_view(m, "1A"); b = boxes(v)
    assert [(c["d"], c["p"], c["n"], c["title"], c["lines"]) for c in b] == [(TUE, 6, 3, "Self-study", ["G A, G/B 1"]), (TUE + 5, 6, 3, "Self-study", ["G/B 1"])], b
    assert all((c["id"], c["color"], c["ext"], c["time"], c["start"], c["a"], c["b"]) == (None, None, False, "9.40–10.40", "9.40", 580, 640) for c in b)
    assert v["cells"][:len(v0["cells"])] == v0["cells"] and len(v["cells"]) == len(v0["cells"]) + 2 and v["stats"] == v0["stats"] and v["subtitle"] == v0["subtitle"]
    assert v["legend"][:-1] == v0["legend"] and lines_of(v) == ["Self-study · G A, G/B 1 · Tue · 9.40 to 10.40"] and v["legend"][-1]["plain"] == lines_of(v)[0]
    whole = export.class_view(model_for(school(dict(ROW, days=["Tue", "Thu"])), placed[:1]), "1A")
    assert len(boxes(whole)) == 4 and all(c["lines"] == [] for c in boxes(whole)) and lines_of(whole) == ["Self-study · whole class · Tue and Thu · 9.40 to 10.40"]
    assert export.class_view(m, "1B") == export.class_view(m0, "1B")

@t
def a_student_sees_only_their_own():
    studs = [("1A", ["G A"]), ("1A", ["G/B 1", "SCI 1"]), ("1A", ["G Z"]), ("1A", ["G A", "SCI 1"]), ("1B", ["G A"]), ("1A", ["G A", "G/B 1"])]
    placed = [MATH, lesson("Science", "SCI 1", p=8, n_=2)]                          # it runs into the box's last period
    m = model_for(school(BOTH, studs), placed); m0 = model_for(school(None, studs), placed); see = lambda i: export.student_view(m, pupil(m, i))
    assert [c["who"] for c in study.study_cells(m)] == [{"1A": ["G A", "G/B 1"]}]
    five = export.student_view(m, pupil(m, 5)); assert len(boxes(five)) == 1 and lines_of(five) == ["Self-study · G A, G/B 1 · Odd Tue · 9.40 to 10.40"]
    assert not boxes(see(1))                                                         # their group is free, they have Science
    v = see(0); assert [(c["title"], c["lines"], c["id"]) for c in boxes(v)] == [("Self-study", [], None)] and lines_of(v) == ["Self-study · G A · Odd Tue · 9.40 to 10.40"]
    assert v["stats"] == export.student_view(m0, pupil(m0, 0))["stats"]
    for i in (2, 3, 4): assert see(i) == export.student_view(m0, pupil(m0, i)), i      # another group; a lesson then; another class
    both = export.custom_view(m, "1A", ["G A", "SCI 1"]); assert not boxes(both) and len(boxes(export.custom_view(m, "1A", ["G A"]))) == 1
    w = model_for(school(ONE, studs), [MATH]); assert all(len(boxes(export.student_view(w, pupil(w, i)))) == (0 if i == 4 else 1) for i in range(6))
    assert lines_of(export.student_view(w, pupil(w, 0))) == ["Self-study · whole class · Odd Tue · 9.40 to 10.40"]
    touch = model_for(school(BOTH, studs), [lesson("Science", "SCI 1", p=9)])          # it starts as the box ends
    assert len(boxes(export.student_view(touch, pupil(touch, 3)))) == 1

@t
def teacher_and_room_views_are_unchanged():
    T_ = _sample()["teachers"][0]["name"]; R_ = _sample()["venues"][0]["room"]
    placed = [(TUE, 6, 2, ["1B"], "Mathematics", export.ENTIRE, [T_], R_)]; m0, m = model_for(school(), placed), model_for(school(dict(ROW, classes=["1A", "1B"])), placed)
    assert export.teacher_view(m, T_) == export.teacher_view(m0, T_) and export.room_view(m, R_) == export.room_view(m0, R_)
    assert [v["key"] for v in export.all_views(m, "classes")] == ["1B"]              # a class with no lesson still has no page

@t
def models_without_rows_or_setup():
    m = model_for(school(ONE), [MATH]); bare = dict(m); bare.pop("setup")
    assert export.class_view(bare, "1A") == export.class_view(model_for(school(), [MATH]), "1A") and "study" not in export.html_data(bare)
    none = export.class_view(model_for(school(), []), "1A"); assert none["cells"] == [] and none["legend"] == []

@t
def page_data():
    studs = [("1A", ["G A"]), ("1A", ["G/B 1"]), ("1A", ["G Z"]), ("1B", ["G A"]), ("1A", ["G A", "SCI 1"])]
    row = dict(ONE, groups=["G A", "G/B 1"], classes=["1A", "1C"]); m0 = model_for(school(None, studs), [MATH]); m = model_for(school(row, studs), [MATH, lesson("Science", "SCI 1")])
    for view in ("full", "student", "staff"): assert "study" not in export.html_data(m0, view)
    assert "study" not in export.html_data(m0, "personal", student_id="X0")
    when = "Odd Tue · 9.40 to 10.40"; base = [TUE, 6, 3, "Self-study", "9.40", "10.40", 580, 640]; free = ["G A", "G/B 1"]
    for view in ("full", "student", "staff"): assert export.html_data(m, view)["study"] == [base + [{"1A": free}, when, 0]], export.html_data(m, view)["study"]
    for i, g, other in ((0, "G A", "G/B 1"), (1, "G/B 1", "G A")):
        d = export.html_data(m, "personal", student_id=f"X{i}"); text = json.dumps(d)
        assert d["study"] == [base + [{"1A": [g]}, when, 0]], d["study"]
        assert other not in text and "1C" not in json.dumps(d["study"]), text
    for i in (2, 3, 4): assert "study" not in export.html_data(m, "personal", student_id=f"X{i}"), i
    w = model_for(school(dict(ONE, classes=["1A", "1B"]), studs), [MATH]); assert export.html_data(w, "personal", student_id="X2")["study"][0][8:] == [{"1A": []}, when, 0]

class Rec:
    """a canvas that records each call as (name, args)"""
    def __init__(self): self.calls = []
    def __getattr__(self, name): return lambda *a, **k: self.calls.append((name, a))

@t
def the_printouts_are_made():
    studs = [("1A", ["G A"]), ("1A", ["G/B 1"])]; placed = [MATH, lesson("English", "G Z", p=7)]
    m = model_for(school(BOTH, studs), placed); only = model_for(school(ONE, studs), [])   # only: the box is all there is
    for v in (export.class_view(m, "1A"), export.student_view(m, pupil(m, 0)), export.class_view(only, "1A"), export.student_view(only, pupil(only, 0))):
        assert boxes(v) and export.pdf_bytes(m, v)[:4] == b"%PDF"
        c = Rec(); export.draw_page(c, m, v); dash = [a for n_, a in c.calls if n_ == "setDash"]
        assert dash and dash[-1] == () and sum(bool(a) for a in dash) == 2, dash        # the box and its legend mark, and the dash is always put back
        words = [str(a[-1]) for n_, a in c.calls if n_ == "drawString"]; assert "Self-study" in words and "9.40–10.40" in words or "9.40–10.40 Self-study" in words, words   # two boxes in a row: one line
    path = os.path.join(tempfile.mkdtemp(), "x.xlsx"); export.write_excel(m, path, log=lambda *a: None)
    wb = openpyxl.load_workbook(path); cells = [c for r in wb["Classes"].iter_rows() for c in r if c.value]
    alone = [c for c in cells if str(c.value) == "Self-study\nG A, G/B 1"]; shared = [c for c in cells if str(c.value).endswith(" / Self-study")]
    assert len(alone) == 2 and all(c.fill.fgColor.rgb == "00F4F6F8" and c.border.left.style == c.border.top.style == "dashed" for c in alone), [c.value for c in cells]
    assert len(shared) == 1 and shared[0].fill.fgColor.rgb != "00F4F6F8" and shared[0].border.left.style == "thick"
    assert "Self-study · G A, G/B 1 · Odd Tue · 9.40 to 10.40" in [c.value for c in cells]
    assert "Self-study" in [c.value for r in wb["Students"].iter_rows() for c in r]

@t
def the_side_by_side_page_does_not_colour_it_as_a_lesson():
    import options
    w = options.week_in(model_for(school(ONE), [MATH]), "class", "1A")["cells"]
    assert [(c["title"], c["kind"]) for c in w if c["kind"] != "break"] == [("Math", "lesson"), ("Self-study", "staff")], w

@t
def a_group_counts_only_for_its_own_classes():
    row = dict(ONE, classes=["1A", "1B"], groups=["G A", "G B"]); far = [lesson("English", "G A", p=1), lesson("English", "G B", p=1, classes=("1B",), d=TUE + 1)]
    m = model_for(school(row), far); assert [c["who"] for c in study.study_cells(m)] == [{"1A": ["G A"], "1B": ["G B"]}], study.study_cells(m)
    v = export.class_view(m, "1A"); assert [c["lines"] for c in boxes(v)] == [["G A"]] and lines_of(v) == ["Self-study · G A · Odd Tue · 9.40 to 10.40"]
    cells, ws = cells_and_warnings(school(row), far + [WHOLE])
    assert [c["who"] for c in cells] == [{"1B": ["G B"]}] and [w["text"] for w in ws] == ["G A has CCE on Odd Tue period 6 during Self-study (9.40 to 10.40)."], ws
    new = dict(row, groups=["G A", "G B", "G New"])                                 # no student and no lesson anywhere: it still counts for every class
    assert who(school(new), far) == [{"1A": ["G A", "G New"], "1B": ["G B", "G New"]}]
    assert who(school(new, [("1C", ["G New"])]), far) == [{"1A": ["G A"], "1B": ["G B"]}]        # its only student is in another class
    assert who(school(row, [("1B", ["G A"])]), far) == [{"1A": ["G A"], "1B": ["G A", "G B"]}]   # a listed student alone puts it in 1B

@t
def the_page_draws_what_the_printout_draws():
    """the server's real page data through the page's own classView and personalView, against export.class_view and export.student_view"""
    import subprocess
    studs = [("1A", ["G A"]), ("1A", ["G B", "SCI 1"]), ("1A", ["G A", "G B"]), ("1B", ["G B"]), ("1B", ["SCI 1"]), ("1C", [])]
    sp = school(None, studs)
    sp["study_periods"] = [dict(ROW, days=["Tue", "Thu"]), dict(ROW, _id="s2", name="Reading", classes=["1A", "1B"], groups=["G B", "G A"], days=["Mon", "Wed"], times=["11:00", "12:10"])]
    placed = [MATH, lesson("English", "G A", d=0, p=2), lesson("English", "G B", d=0, p=2, classes=("1A", "1B")), lesson("Science", "SCI 1", d=2, p=11, n_=2, classes=("1A", "1B")),
              lesson("Science", "SCI 1", p=7), lesson("CCE", export.ENTIRE, d=5, p=12, classes=("1B",)), lesson("English", "G A", d=7, p=10)]
    m = model_for(sp, placed); classes = [c["name"] for c in m["classes"] if c["name"] in ("1A", "1B", "1C")]
    ask = [dict(data=export.html_data(m), classes=classes, students=[s["id"] for s in m["students"]])]
    ask += [dict(data=export.html_data(m, "personal", student_id=s["id"]), classes=[], students=[s["id"]]) for s in m["students"]]
    r = subprocess.run(["node", os.path.join(HERE, "timetable_page.test.js"), "--views"], input=json.dumps(ask), capture_output=True, text=True); assert r.returncode == 0, r.stderr
    drawn = lambda v: dict(boxes=[[c["d"], c["p"], c["n"], c["title"], c["lines"]] for c in boxes(v)], lines=lines_of(v))
    cls = {c: drawn(export.class_view(m, c)) for c in classes}; own = {s["id"]: drawn(export.student_view(m, s)) for s in m["students"]}
    full, *mine = json.loads(r.stdout)
    assert full == dict(classes=cls, students=own), full
    for s, got in zip(m["students"], mine): assert got == dict(classes={}, students={s["id"]: own[s["id"]]}), got
    assert cls["1A"]["boxes"] and cls["1B"]["boxes"] and not cls["1C"]["boxes"] and own["X0"] != own["X1"] and own["X1"]["boxes"] and not own["X4"]["boxes"]   # the fixture shows each case

# tests are added above this line by each task
if __name__ == "__main__": print(f"{n} checks passed")
