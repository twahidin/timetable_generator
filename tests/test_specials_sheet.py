"""Plain-assert tests for reading a programme sheet (specials/sheet.py), on a made-up workbook: .venv/bin/python tests/test_specials_sheet.py"""
import io, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
import openpyxl  # noqa: E402
from openpyxl.styles import PatternFill  # noqa: E402
from exams.days import bounds  # noqa: E402
from specials import blocks as B, rules as R, sheet as S  # noqa: E402
from specials_fixture import school, sp, CAL  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

MON, TUE = "2026-10-05", "2026-10-06"
PUB = school(); M = PUB["model"]
M["grid"] = {lv: ["F" + "L" * 6 + "R" + "L" * 6 + "U" + "L" * 9 + ".."] * M["ND"] for lv in M["levels"]}
BN = bounds(M)
BLACK = PatternFill("solid", fgColor="FF000000")
hm = lambda x: "%02d%02d" % divmod(x, 60)

def sheet(days, title="Programme", wb=None, heads=("Time", "Sec 3", "Time", "Sec 4"), rows=16):
    """days: [(the date's text, {(column, first row, rows): text or BLACK})]; the first row is 0730 - 0800, then 20 minutes each"""
    wb = wb or openpyxl.Workbook()
    ws = wb.create_sheet(title) if wb.worksheets[0].max_row > 1 else wb.active
    ws.title = title
    at = 2
    for text, cells in days:
        ws.cell(at, 2, text); ws.merge_cells(start_row=at, end_row=at, start_column=2, end_column=5)
        for i, h in enumerate(heads): ws.cell(at + 1, 2 + i, h)
        for r in range(rows):
            for c, h in enumerate(heads):
                if h == "Time": ws.cell(at + 2 + r, 2 + c, "0730 - 0800" if r == 0 else f"{hm(480 + 20 * (r - 1))} - {hm(480 + 20 * r)}")
        for (c, r, n), v in cells.items():
            for k in range(n if v is BLACK else 1):
                x = ws.cell(at + 2 + r + k, c)
                if v is BLACK: x.fill = v
                else: x.value = v
            if n > 1 and v is not BLACK: ws.merge_cells(start_row=at + 2 + r, end_row=at + 1 + r + n, start_column=c, end_column=c)
        at += rows + 3
    ws.cell(5, 18, "a note beside")
    return wb

def data(wb):
    b = io.BytesIO(); wb.save(b); return b.getvalue()

def read(cells, text="5 OCT MONDAY 2026", **k):
    return S.read(data(sheet([(text, cells)], **k)), M, CAL, BN)

def looks(got, kind): return [x["text"] for x in got["looks"] if x["kind"] == kind]
S3, S4 = 3, 5
ASSEMBLY = {(S3, 0, 1): "Assembly @ Hall\nSettling in", (S4, 0, 1): "Assembly @ Hall\nSettling in"}

@t
def what_each_cell_becomes():
    got = read({**ASSEMBLY, **{(S3, 1, 2): "Ice breakers / Hello\n[CCE Classes]", (S3, 3, 1): "Talk @ hall\nmore words", (S3, 4, 1): "Briefing [Online in CCE Class]",
                                 (S3, 5, 2): "Recess (Class breakfast)", (S3, 7, 3): "Stations [Hall / LT1/ LT2]", (S3, 10, 6): BLACK,
                                 (S4, 1, 2): "Ice breakers / Hello\n[CCE Classes]", (S4, 3, 1): "Talk @ hall\nmore words", (S4, 4, 1): "Address", (S4, 5, 11): BLACK}})
    assert got["left"] == [] and got["tab"] == "Programme" and got["levels"] == ["Sec 3", "Sec 4"] and got["first"] == got["last"] == MON, got["left"]
    bs = [(b["p"], b["n"], b["name"], b["kind"], b["own"], b["cps"], b["places"], b["classes"]) for b in got["days"][MON]]
    A, C = ["3A", "3B"], ["4A"]
    assert bs == [(1, 2, "Ice breakers / Hello", "", True, True, [], A), (3, 1, "Talk", "", False, False, ["Hall"], A + C), (4, 1, "Briefing", "", True, True, [], A),
                  (5, 2, "Recess (Class breakfast)", "break", False, False, [], A), (7, 3, "Stations", "", False, False, ["Hall", "LT1", "LT2"], A),
                  (10, 16, "Dismissal", "home", False, False, [], A), (1, 2, "Ice breakers / Hello", "", True, True, [], C),
                  (4, 1, "Address", "", False, False, [], C), (5, 21, "Dismissal", "home", False, False, [], C)], bs
    assert looks(got, "noplace") == ["Address: the sheet gives no place."] and looks(got, "home") == ["Dismissal for Sec 3 at 11:00: the cells after it are black.", "Dismissal for Sec 4 at 09:20: the cells after it are black."]
    s = sp(PUB, who={"whole": True}, start="main")
    assert B.set_days(s, M, CAL, got["days"], fresh=got["classes"]) and R.refusals(s, M, CAL, []) == []

@t
def what_needs_a_look():
    got = read({(S3, 1, 1): "Quiz [West Room]", (S3, 2, 1): "Games [Hall / CCE Class]", (S3, 3, 1): "Tour 3A / 3B [LT 9]", (S3, 6, 1): "Talk [Hall]", (S4, 1, 15): "Camp [Hall]"})
    assert [b["places"] for b in got["days"][MON]] == [[], [], [], ["Hall"], ["Hall"]]
    p = [x for x in got["looks"] if x["kind"] == "place"]
    assert [x["said"] for x in p] == ["West Room", "LT 9"] and p[1]["choices"] == ["LT1", "LT2", "LT1&2"], p
    assert looks(got, "mixed") == ["Games: the sheet says own classrooms and Hall. Pick which."]
    assert looks(got, "classes") == ["Tour 3A / 3B: the text names 3A, 3B. It was put in for all of Sec 3."], looks(got, "classes")
    assert looks(got, "gap") == ["Sec 3 has nothing on the sheet from 09:00 to 09:40. Normal lessons run then."]
    assert looks(got, "end") == ["The sheet does not say what Sec 3 do after 10:00. Pick one.", "The sheet does not say what Sec 4 do after 13:00. Pick one."], looks(got, "end")
    assert looks(got, "break") == ["4A: no recess or lunch on this day."]

@t
def what_is_left_out_is_said():
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "Talk [Hall]"}), ("12 Oct 2026", {(S3, 1, 1): "Talk"}), ("6 OCT MONDAY 2026", {(S3, 1, 1): "Talk [Hall]"})])
    ws = wb.active
    ws.cell(5, 2).value = "0810 - 0830"
    got = S.read(data(wb), M, CAL, BN)
    assert got["days"][MON] == [] and list(got["days"]) == [MON, TUE]
    assert got["left"] == ["Mon 5 Oct, Sec 3, 08:10 to 08:30: Talk does not start and end where the periods do.", "Mon 12 Oct is not a school day on the calendar: nothing on it was taken.",
                           "Tue 6 Oct is a Tuesday, and the sheet calls it Monday: check the date."], got["left"]
    got = read({(S3, 0, 2): "Long talk [Hall]", (S4, 1, 1): "Talk [Hall]"}, heads=("Time", "Sec 3", "Time", "Sec 7"))
    assert got["left"] == ["Mon 5 Oct: the timetable has no Sec 7, so its column was not taken."] and [(b["p"], b["n"]) for b in got["days"][MON]] == [(1, 1)], got

@t
def a_row_it_cannot_read_never_ends_the_table():
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "One [Hall]", (S3, 2, 1): "Two [Hall]", (S3, 4, 1): "Three [Hall]", (S3, 5, 1): "Four [Hall]", (S4, 13, 1): "Noon [Hall]"}), ("6 OCT TUESDAY 2026", {(S3, 1, 1): "Next [LT1]"})])
    ws = wb.active
    ws.cell(6, 2).value = "0820 - 08400"; ws.cell(7, 2).value = None; ws.cell(16, 2).value = "12 noon - 12.20"
    got = S.read(data(wb), M, CAL, BN)
    assert [b["name"] for b in got["days"][MON]] == ["One", "Three", "Four", "Noon"] and [b["name"] for b in got["days"][TUE]] == ["Next"], got["days"]
    assert got["left"] == ["Mon 5 Oct, row 6 was not read: its time, 0820 - 08400, could not be read (Two [Hall])."], got["left"]
    ws.cell(20, 2).value = "0800 - 0820"; ws.cell(20, 3).value = "Again"; ws.cell(8, 2).value = None
    got = S.read(data(wb), M, CAL, BN)
    assert got["left"][1:] == ["Mon 5 Oct, row 8 was not read: it has no time (Three [Hall]).", "Mon 5 Oct, row 20 was not read: its time is before the one above it (Again)."], got["left"]
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "One [Hall]"})])
    for r in range(21, 26): wb.active.cell(r, 3).value = "Evening %d" % r
    got = S.read(data(wb), M, CAL, BN)
    assert got["left"] == ["Mon 5 Oct: what is under the timetable, rows 21 to 25, was not read (Evening 21; Evening 22; Evening 23 ...)."], got["left"]

@t
def one_wrong_time_costs_its_own_row_only():
    cells = {(S3, i, 1): "Item %d [Hall]" % i for i in range(1, 9)}
    names = lambda got: [b["name"] for b in got["days"][MON]]
    without = lambda *k: ["Item %d" % i for i in range(1, 9) if i not in k]
    for typed, said in (("1000 - 1020", "its time does not fit between the rows around it"), ("0740 - 0800", "its time is before the one above it")):
        wb = sheet([("5 OCT MONDAY 2026", cells)]); wb.active.cell(8, 2).value = typed      # the 08:40 row's time
        got = S.read(data(wb), M, CAL, BN)
        assert names(got) == without(4) and got["left"] == ["Mon 5 Oct, row 8 was not read: %s (Item 4 [Hall])." % said], (names(got), got["left"])
    wb = sheet([("5 OCT MONDAY 2026", cells)]); ws = wb.active; ws.cell(8, 2).value = None; ws.cell(8, 3).value = "Briefing for 12 Jan camp"
    got = S.read(data(wb), M, CAL, BN)
    assert names(got) == without(4) and got["left"] == ["Mon 5 Oct, row 8 was not read: it has no time (Briefing for 12 Jan camp)."], got["left"]
    for r in range(8): ws.cell(22 + r, 2).value = f"{hm(480 + 20 * r)} - {hm(500 + 20 * r)}"; ws.cell(22 + r, 3).value = "Other"      # another day with no heading of its own: never this day's
    ws.cell(21, 2).value = "6 Oct 2026"
    got = S.read(data(wb), M, CAL, BN)
    assert names(got) == without(4) and len(got["left"]) == 10 and got["left"][-1] == "Mon 5 Oct, row 29 was not read: it is under another date (Other).", got["left"]

@t
def nothing_vanishes_unsaid():
    got = read({(S3, 1, 1): "Talk [Hall]", (S4, 1, 1): "Quiz [LT1]"}, heads=("Time", "Sec 3", "Time", "Sec 4 (Express)"))
    assert got["left"] == ["Mon 5 Oct: Sec 4 (Express) is not a level or class of the timetable, so its column was not taken."] and got["classes"] == ["3A", "3B"], got["left"]
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "Camp [Hall]"})], heads=("Time", "Sec 9", "Time", "Sec 4")); wb.active.merge_cells("C5:E6")
    got = S.read(data(wb), M, CAL, BN)
    assert [(b["p"], b["n"], b["name"], b["classes"]) for b in got["days"][MON]] == [(1, 2, "Camp", ["4A"])], got["days"]

@t
def only_a_recess_or_lunch_is_a_break():
    for name, brk in (("Recess", 1), ("LUNCH BREAK", 1), ("Lunch (Canteen)", 1), ("Recess / Lunch", 1), ("Recess 2", 1), ("Lunch & Learn", 0), ("Lunch-time briefing", 0)):
        got = read({(S3, 1, 1): name + " [Hall]"}); b = got["days"][MON][0]
        assert (b["kind"], b["places"]) == (("break", []) if brk else ("", ["Hall"])) and len(looks(got, "rest")) == 1 - brk, (name, b)

@t
def headings_and_dates_in_other_words():
    for text in ("Mon 5 Oct", "5 October 2026", "05/10/2026"):
        assert list(read({(S3, 1, 1): "Talk"}, text=text)["days"]) == [MON], text
    got = read({(S4, 1, 1): "Talk"}, heads=("Time", "3B", "Time", "Sec 4/5"))
    assert got["days"][MON][0]["classes"] == ["4A"] and got["classes"] == ["3B", "4A"] and got["levels"] == ["Sec 4"]
    assert S._span("1.00 pm – 1.20 pm") == (780, 800) and S._span("1.00-1.20") == (780, 800) and S._span("8:00 to 8:20") == (480, 500) and S._span("6-8pm") is None and S._span("0820 - 0800") is None

@t
def tabs():
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "Talk"})])
    sheet([("6 OCT TUESDAY 2026", {(S3, 1, 1): "Draft talk"})], title="Draft", wb=wb)
    got = S.read(data(wb), M, CAL, BN)
    assert got["tabs"] == ["Programme", "Draft"] and got["tab"] is None and got["days"] == {}
    assert list(S.read(data(wb), M, CAL, BN, tab="Draft")["days"]) == [TUE]
    wb["Draft"].sheet_state = "hidden"
    assert S.read(data(wb), M, CAL, BN)["tab"] == "Programme"

@t
def files_it_cannot_read():
    big = openpyxl.Workbook()
    for bad, say in ((b"", S.NOT_EXCEL), (b"PK\x03\x04junk", S.NOT_EXCEL), (b"x" * (S.SIZE_MOST + 1), S.TOO_BIG), (data(big), S.NO_TABLE)):
        try: S.read(bad, M, CAL, BN)
        except ValueError as e: assert str(e) == say, (say, str(e))
        else: raise AssertionError(say)

@t
def merged_across_levels_is_one():
    wb = sheet([("5 OCT MONDAY 2026", {(S3, 1, 1): "Camp [Hall]"})]); wb.active.merge_cells("C5:E6")
    got = S.read(data(wb), M, CAL, BN)
    assert [(b["p"], b["n"], b["classes"]) for b in got["days"][MON]] == [(1, 2, ["3A", "3B", "4A"])], got["days"]

print(f"{COUNT} sheet tests passed")
