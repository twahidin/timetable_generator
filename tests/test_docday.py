"""Plain-assert tests for a day's programme as numbered lines (plan/docday.py): .venv/bin/python tests/test_docday.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
import doc_env as E  # noqa: E402
from plan import docday as D  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f
def same(got, want): assert got == want, f"{got!r} is not {want!r}"
LV, CL = ["Sec 1", "Sec 2", "Sec 3"], ["1A", "1B", "2A", "3A"]
def of(*tables): return D.lines([dict(text=x) if isinstance(x, str) else dict(rows=E.blocks_of(x)) for x in tables], LV, CL)
def words(ls): return [x["text"] for x in ls]

DAY = [["Time", "Sec 1", "Sec 2", "Sec 3"],
       ["0800 - 0820", ("Welcome\n(Hall)", 2, 2), None, "Lessons"],
       ["0820 - 0840", None, None, ("Talk, LT1", 1, 2)],
       ["0840 - 0900", "Games", "", None]]

@t
def a_cell_is_one_line_with_its_classes_and_its_whole_time():
    got = of("Monday 5 October", DAY)
    same(words(got), ["Monday 5 October", "Sec 1 and Sec 2 | 08:00 to 08:40 | Welcome (Hall)", "Sec 3 | 08:00 to 08:20 | Lessons", "Sec 3 | 08:20 to 09:00 | Talk, LT1", "Sec 1 | 08:40 to 09:00 | Games"])
    same([x["n"] for x in got], [1, 2, 3, 4, 5]); same([x["timed"] for x in got], [False, True, True, True, True])

@t
def turned_it_gives_the_same():
    table = [[c if c is None or isinstance(c, str) else (c[0], c[2], c[1]) for c in col] for col in zip(*DAY)]
    same(sorted(words(of(table))), sorted(words(of(DAY))))

@t
def a_title_and_a_second_day_in_one_table():
    got = of([[("Orientation, Mon 5 Oct", 3, 1), None, None], ["Time", "1A", "1B"], ["8.00 am - 8.20 am", "Tour", "Quiz"], [("Tue 6 Oct", 3, 1), None, None], ["Time", "1A", "2A"], ["8.00 - 8.20", ("Art", 2, 1), None]])
    same(words(got), ["Orientation, Mon 5 Oct", "1A | 08:00 to 08:20 | Tour", "1B | 08:00 to 08:20 | Quiz", "Tue 6 Oct", "1A and 2A | 08:00 to 08:20 | Art"])

@t
def a_date_down_the_side_stands_before_the_classes():
    got = of([["Date", "Time", "Sec 1", "Sec 2"], [("5 Oct", 1, 2), "0800-0820", "Tour", "Quiz"], [None, "0820-0840", "Quiz", "Tour"]])
    same(words(got)[:2], ["5 Oct | Sec 1 | 08:00 to 08:20 | Tour", "5 Oct | Sec 2 | 08:00 to 08:20 | Quiz"])

@t
def a_row_whose_time_cannot_be_read_is_still_a_line():
    got = of([["Time", "Sec 1"], ["0800 - 0820", "Tour"], ["after that", "Quiz"]])
    same(words(got), ["Sec 1 | 08:00 to 08:20 | Tour", "after that | Quiz"])

@t
def any_other_table_is_its_rows_and_text_its_lines():
    got = of("8.00 am: Sec 1 in the hall\n", [["Time", "Programme", "Venue"], ["0800 - 0900", "Talk", "Hall"], ["0900 - 1000", "Tour", ""]])
    same(words(got), ["8.00 am: Sec 1 in the hall", "0800 - 0900 | Talk | Hall", "0900 - 1000 | Tour"])
    same([x["timed"] for x in got], [True, True, True]); same(got[1]["heading"], "Time | Programme | Venue")

@t
def a_table_copied_from_excel_keeps_its_columns():
    """an empty place stays empty: what stands right of it is never read as the class left of it"""
    of_text = lambda text: words(D.lines(D.pasted(text), LV, CL))
    table = 'Mon 5 Oct\t\t\nTime\tSec 1\tSec 2\n0800 - 0840\t"Welcome\n(Hall)"\tTour\n0840 - 0900\t\tQuiz\n\tBring a bottle\t'
    want = ["Mon 5 Oct", "Sec 1 | 08:00 to 08:40 | Welcome (Hall)", "Sec 2 | 08:00 to 08:40 | Tour", "Sec 2 | 08:40 to 09:00 | Quiz", "Bring a bottle"]
    same(of_text(table), want); same(of_text("The plan\r\n" + table.replace("\n", "\r\n") + "\r\nEnd"), ["The plan", *want, "End"])
    same(of_text('Say "hello" at 8.00\nthen go'), ['Say "hello" at 8.00', "then go"])
    same(of_text('Time\tSec 1\n0800 - 0840\t"Quiet time'), ["Sec 1 | 08:00 to 08:40 | \"Quiet time"])      # a mark that never closes is a word
    wide = D.pasted("\t" * 9000 + "a\n" + "\n".join("a\tb" for _ in range(9000))); assert not any("rows" in b for b in wide), "a table of that many places is not built"

@t
def joined_places_may_be_lost_in_a_copied_table():
    same([D.may_be_joined(D.pasted(x)) for x in ("Time\tSec 1\tSec 2\n0800 - 0840\tWelcome\t", "Time\tSec 1\n0800 - 0840\tWelcome", "no table")], [True, False, False])

@t
def nothing_gives_nothing():
    same(of("", [["", ""], ["", ""]]), [])

@t
def the_unused_are_the_timed_lines_nothing_came_from():
    got = of("Monday 5 October", DAY)
    same([x["text"] for x in D.unused(got, {2, 3, 5})], ["Sec 3 | 08:20 to 09:00 | Talk, LT1"])

@t
def as_the_ai_is_given_it():
    got = of("Monday 5 October", [["Time", "Programme"], ["0800 - 0900", "Talk"]])
    same(D.said(got), "1: Monday 5 October\nHeading: Time | Programme\n2: 0800 - 0900 | Talk")

print(f"{COUNT} tests passed")
