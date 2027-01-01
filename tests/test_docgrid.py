"""Plain-assert tests for turning a document's lines and tables into numbered lines: .venv/bin/python tests/test_docgrid.py"""
import os, random, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(DATA_DIR=tempfile.mkdtemp())
import doc_env as E  # noqa: E402
from exams import fake as F  # noqa: E402
from plan import docgrid as G, docread as D  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f
def same(got, want): assert got == want, f"{got!r} is not {want!r}"
LV = E.LEVELS
def of(table, levels=LV): return G.lines([dict(rows=E.blocks_of(table))], levels)
def words(ls): return [x["text"] for x in ls]
def turned(table):
    """the same table with its rows as columns"""
    return [[c if c is None or isinstance(c, str) else (c[0], c[2], c[1]) for c in col] for col in zip(*table)]
WANT = ["Mon 3 May | Sec 1 | English Paper 1, 8.00 am - 9.50 am", "Mon 3 May | Sec 2 | Science, 8.00 am - 9.30 am", "Mon 3 May | Sec 3 | Mathematics Paper 1, 8.00 am - 10.00 am",
        "Tue 4 May | Sec 1 and Sec 2 | Art, 8.00 am, 1 h", "Tue 4 May | Sec 3 | Geography, 10.30 am", "Wed 5 May | Sec 1 | History, 8.00 am", "Wed 5 May | Sec 2 | English Paper 1, 8.00 am"]

@t
def a_grid_is_one_line_for_each_cell_with_its_date_and_level():
    got = G.lines(D.read("rough.pdf", E.grid_pdf())["blocks"], LV)
    assert words(got)[1] == "Mon 3 May | Sec 1 | English Paper 1, 8.00 am - 9.50 am"
    same(words(got), [E.TITLE] + WANT + [E.NOTE]); same([x["n"] for x in got], list(range(1, 10)))
    same({x["heading"] for x in got[1:-1]}, {"Date | Sec 1 | Sec 2 | Sec 3"}); same((got[0]["heading"], got[-1]["heading"]), ("", "")); same({x["why"] for x in got}, {""})

@t
def the_other_way_round_gives_the_same_lines():
    got = of(turned(E.GRID)); same(sorted(words(got)), sorted(WANT)); same([x["levels"] for x in got if x["levels"]], [["Sec 1", "Sec 2"]])

@t
def a_cell_over_two_levels_is_one_line_for_both():
    got = of(E.GRID); same([x["levels"] for x in got], [[], [], [], ["Sec 1", "Sec 2"], [], [], []]); assert "Sec 1 and Sec 2" in got[3]["text"]
    got = of([["Date", "Sec 1", "Secondary 2 & 3"], ["3 May", "Art", "Music"], ["4 May", ("Drama", 2, 1), None]])
    same([(x["text"], x["levels"]) for x in got], [("3 May | Sec 1 | Art", []), ("3 May | Secondary 2 & 3 | Music", ["Sec 2", "Sec 3"]), ("4 May | Sec 1 and Secondary 2 & 3 | Drama", LV)])

@t
def the_ways_a_level_is_written():
    for text, want in (("Sec 3", ["Sec 3"]), ("SECONDARY 3", ["Sec 3"]), ("S3", ["Sec 3"]), ("Sec. 1/2", ["Sec 1", "Sec 2"]), ("Sec 1-3", LV), ("Sec 1 to 3", LV), ("Sec 1, 2 and 3", LV), ("Sec 1 & Sec 3", ["Sec 1", "Sec 3"]), ("Sec 2E", ["Sec 2"]),
                       ("Sec 3 English", ["Sec 3"]), ("Sec 9", []), ("Section 3", []), ("class 3", []), ("Sec 30", []), ("S3 8.00 am", ["Sec 3"]), ("Sec 3, 2 h", ["Sec 3"]), ("Sec 1 - 2 h", ["Sec 1"]), ("", [])): same(G.levels_in(text, LV), want)
    same(G.levels_in("Year One and Year Two", ["Year One", "Year Two"]), ["Year One", "Year Two"])

@t
def the_ways_a_date_is_written():
    for text, n in (("Mon 3 May", 1), ("3rd May 2027", 1), ("May 3", 1), ("3/5", 1), ("03/05/2027", 1), ("3.5.27", 1), ("2027-05-03", 1), ("3-May", 1), ("3 May and 4 May", 2), ("Monday", 0), ("8.00 am", 0), ("8.10 - 9.10", 0), ("Paper 1", 0), ("1/2 h", 0), ("3 Maybe", 0), ("40/5", 0), ("13 September", 1), ("3 Sept", 1)):
        same((text, len(G.dates_in(text))), (text, n))

@t
def a_date_cell_over_two_rows_is_the_date_of_both():
    for second in (None, ""):                                    # merged, or left blank under the date as people do
        got = of([["Date", "Time", "Sec 1", "Sec 2"], [("Mon 3 May", 1, 2) if second is None else "Mon 3 May", "8.00 am", "Art", ""], [second, "10.30 am", "Drama", "Music"], ["Tue 4 May", "8.00 am", "", "English"]])
        same(words(got), ["Mon 3 May 8.00 am | Sec 1 | Art", "Mon 3 May 10.30 am | Sec 1 | Drama", "Mon 3 May 10.30 am | Sec 2 | Music", "Tue 4 May 8.00 am | Sec 2 | English"])

@t
def a_cell_over_two_dates_is_not_guessed():
    got = of([["Date", "Sec 1", "Sec 2"], ["3 May", ("English", 1, 2), "Art"], ["4 May", None, "Music"]])
    same([(x["text"], x["why"]) for x in got], [("3 May and 4 May | Sec 1 | English", "This is over two dates: put it in by hand."), ("3 May | Sec 2 | Art", ""), ("4 May | Sec 2 | Music", "")])
    got = of([["Date", "Time", "Sec 1", "Sec 2"], [("3 May", 1, 2), "8.00", ("English", 1, 2), "Art"], [None, "9.00", None, "Music"], ["4 May", "8.00", "", ""]])
    same([(x["text"], x["why"]) for x in got][0], ("3 May 8.00 | Sec 1 | English", ""))          # two rows of one date

@t
def titles_notes_and_a_second_heading_in_a_sheet():
    got = of([["CTSS Mid-Year", "", ""], ["", "", ""], ["Draft 2", "", ""], ["For the committee", "", ""], ["Date", "Sec 1", "Sec 2"], ["", "G3", "G2"], ["3 May", "Art", "Music"], [("Week 2", 3, 1), None, None], ["Day", "Sec 2", "Sec 3"],
              ["10 May", "Drama", "English"], ["12 May, a holiday", "", ""], ["13 May", "", ""], ["Note", "Bring a pen", ""]])
    same(words(got), ["CTSS Mid-Year", "Draft 2", "For the committee", "3 May | Sec 1 G3 | Art", "3 May | Sec 2 G2 | Music", "Week 2", "10 May | Sec 2 | Drama", "10 May | Sec 3 | English", "12 May, a holiday", "13 May Note | Sec 2 | Bring a pen"])       # words that are no date, under a date, stand with it
    same([x["heading"] for x in got][-3], "Day | Sec 2 | Sec 3")

@t
def a_list_keeps_its_rows_with_the_heading_over_them():
    got = of([["Level", "Subject", "Date", "Start"], [("Sec 1", 1, 2), "Art", "3 May", "8.00 am"], [None, "Music", "", ""], ["Sec 2", "Design and\nTechnology", "4 May", "8.00 am\n2 h"]])
    same(words(got), ["Sec 1 | Art | 3 May | 8.00 am", "Sec 1 | Music", "Sec 2 | Design and Technology | 4 May | 8.00 am, 2 h"]); same({x["heading"] for x in got}, {"Level | Subject | Date | Start"})
    got = of([["Sec 1", "", "3 May"], ["Sec 2", "Art", "4 May"]]); same(([x["heading"] for x in got], words(got)), (["", ""], ["Sec 1 |  | 3 May", "Sec 2 | Art | 4 May"]))
    got = G.lines([dict(text="Sec 1\tArt\t3 May"), dict(text=" "), dict(text="Sec 2, Music")], LV); same([(x["n"], x["text"]) for x in got], [(1, "Sec 1 | Art | 3 May"), (3, "Sec 2, Music")])     # blank lines count: the person's own numbers

def a_random_table(rnd):
    """a grid of dates and levels whose cells each hold a word of their own, some merged, some blank"""
    lv, n, k = rnd.sample(LV, rnd.randint(2, 3)), rnd.randint(2, 7), iter(range(999))
    rows = [["Date"] + sorted(lv)] + [["%d May" % (i + 3)] + [None] * len(lv) for i in range(n)]
    free = {(r, c) for r in range(1, n + 1) for c in range(1, len(lv) + 1)}; want = []
    for r in range(1, n + 1):
        for c in range(1, len(lv) + 1):
            if (r, c) not in free: continue
            a, d = rnd.choice((1, 1, 1, 2)), rnd.choice((1, 1, 1, 1, 2))
            spots = {(r + i, c + j) for i in range(d) for j in range(a)}
            if not spots <= free: a = d = 1; spots = {(r, c)}
            free -= spots; word = "" if rnd.random() < .25 else "word%d" % next(k)
            rows[r][c] = (word, a, d)
            if word: want.append(word)
    return rows, want

@t
def every_cell_with_words_is_in_exactly_one_line():
    rnd = random.Random(7)
    for i in range(200):
        table, want = a_random_table(rnd)
        for tb in (table, turned(table)):
            got = of(tb); found = [w for x in got for w in re.findall(r"word\d+", x["text"])]; same(sorted(found), sorted(want)); same([x["n"] for x in got], list(range(1, len(got) + 1)))
            assert not [x for x in got if len(re.findall(r"word\d+", x["text"])) != 1]
        mixed = [row[:] for row in table]; mixed[0] = ["Duty"] + ["Who%s" % "abc"[j] for j in range(len(mixed[0]) - 1)]      # no level is named: a list of rows
        flat = " ".join(words(of(mixed))); assert all(w in flat for w in want)

@t
def each_piece_repeats_its_heading_and_numbers_go_on():
    table = [E.GRID[0]] + [["%d May" % (i + 1)] + ["Paper %d" % i] * 3 for i in range(30)]
    ls = G.lines([dict(text=E.TITLE), dict(rows=E.blocks_of(table)), dict(text=E.NOTE)], LV); ps = G.pieces(ls); same(len(ps), 3)
    assert ps[0].startswith("1: %s\nHeading: Date | Sec 1 | Sec 2 | Sec 3\n2: 1 May | Sec 1 | Paper 0\n" % E.TITLE), ps[0][:120]
    assert ps[1].startswith("Heading: Date | Sec 1 | Sec 2 | Sec 3\n41: "), ps[1][:120]
    same([int(x) for p in ps for x in re.findall(r"(?m)^(\d+): ", p)], list(range(1, 93))); assert ps[2].endswith("\n\n92: " + E.NOTE)
    ls = of([["Date", "Sec 1", "Sec 2"], ["3 May", ("English", 1, 2), "Art"], ["4 May", None, "Music"]]); assert "English" not in "".join(G.pieces(ls))
    same(G.pieces([]), []); assert max(len(p) for p in G.pieces(G.lines([dict(text="x" * 3000)] * 20, LV))) < 9100

@t
def a_piece_says_which_level_and_date_its_first_lines_are_under():
    ls = G.lines([dict(text=x) for x in ["Sec 2 papers", "Mon 3 May"] + ["Subject%d 8.00 am 1 h" % i for i in range(50)] + ["Tue 4 May"] + ["Other%d" % i for i in range(5)]], LV)
    ps = G.pieces(ls); assert ps[1].startswith("Above these lines: Sec 2 papers | Mon 3 May\n41: "), ps[1][:90]; assert "Above" not in ps[0]

@t
def every_piece_of_a_table_says_what_level_the_words_over_it_gave():
    rows = lambda a, n: [["Date", "Start", "Subject"]] + [["%d May" % (i % 28 + 1), "8.00 am", "Art%d" % i] for i in range(a, a + n)]
    ls = G.lines([dict(text="Made Up School"), dict(text="2026 Exam, SEC 3, EXAMINATION TIMETABLE FOR SECONDARY 3, Be seated 15 minutes before, 3 May - 9 May"), dict(rows=E.blocks_of(rows(0, 90)))], LV)
    ps = G.pieces(ls); same(len(ps), 3); assert "Above" not in ps[0]
    for p in ps[1:]: assert p.startswith("Above this table: SEC 3, EXAMINATION TIMETABLE FOR SECONDARY 3\nHeading: Date | Start | Subject\n"), p[:140]
    two = [dict(text="Timetable for the whole of Secondary 1 (draft)"), dict(rows=E.blocks_of(rows(0, 50))), dict(text="Page 2"), dict(text="Timetable for the whole of Secondary 2 (draft)"), dict(rows=E.blocks_of(rows(50, 50)))]
    ps = G.pieces(G.lines(two, LV)); same(len(ps), 3); assert ps[1].startswith("Above this table: Timetable for the whole of Secondary 1 (draft)\n") and "Secondary 2 (draft)" in ps[1], ps[1][:90]
    assert ps[2].startswith("Above this table: Timetable for the whole of Secondary 2 (draft)\n"), ps[2][:90]
    grid = [E.GRID[0]] + [["%d May" % (i + 1)] + ["Paper %d" % i] * 3 for i in range(30)]            # its own heading names the levels
    assert not any("Above" in p for p in G.pieces(G.lines([dict(text="For Sec 1, Sec 2 and Sec 3")] + [dict(rows=E.blocks_of(grid))], LV)))

@t
def an_old_level_never_stands_over_the_next_table():
    rows = lambda n: [["Date", "Start", "Subject"]] + [["%d May" % (i % 28 + 1), "8.00 am", "Art%d" % i] for i in range(n)]
    def last(title, again=()):
        ps = G.pieces(G.lines([dict(text="SEC 3 EXAMINATION"), dict(rows=E.blocks_of(rows(50))), dict(text=title), dict(rows=E.blocks_of(rows(60) + list(again)))], LV)); return ps[-1].split("\n")[0]
    same(last("SEC 2 EXAMINATION 5 Oct - 9 Oct"), "Above this table: SEC 2 EXAMINATION 5 Oct - 9 Oct")
    for title in ("SECONDARY FOUR EXAMINATION", "4E and 4NA EXAMINATION", "Another exam"): assert "SEC 3" not in last(title), last(title)
    inside = rows(30) + [[("SEC 2", 3, 1), None, None]] + rows(60)[1:]                    # the level as a row of the table itself
    ps = G.pieces(G.lines([dict(text="SEC 3 EXAMINATION"), dict(rows=E.blocks_of(inside))], LV)); same(ps[-1].split("\n")[0], "Above this table: SEC 2")
    inside[31] = [("SECONDARY TWO", 3, 1), None, None]
    ps = G.pieces(G.lines([dict(text="SEC 3 EXAMINATION"), dict(rows=E.blocks_of(inside))], LV)); assert "SEC 3" not in ps[-1], ps[-1][:80]
    own = [["Level", "Subject", "Start"]] + [["Sec 2" if i % 5 == 0 else "", "Art%d" % i, "8.00 am"] for i in range(50)]                # a table with its own level column
    assert "Above" not in G.pieces(G.lines([dict(text="SEC 3 EXAMINATION"), dict(rows=E.blocks_of(own))], LV))[-1]

@t
def a_remark_in_a_table_is_not_its_level():
    rows = lambda n: [["%d May" % (i % 28 + 1), "8.00 am", "Art%d" % i] for i in range(n)]
    for remark in ("Sec 2 students are on study leave", "Sec 1 to report at 7.30 am", "No lessons for Sec 1 and Sec 2 today"):
        ps = G.pieces(G.lines([dict(text="SEC 3 EXAMINATION"), dict(rows=E.blocks_of([["Date", "Start", "Subject"]] + rows(30) + [[(remark, 3, 1), None, None]] + rows(60)))], LV))
        assert not any("Above this table: " + remark[:5] in p for p in ps), ps[-1][:90]
    two = [dict(text="SEC 3 EXAMINATION"), dict(text="Art 3 May 8.00 am 1 h"), dict(text="Music 4 May 8.00 am 1 h"), dict(text="SEC 2 EXAMINATION"), dict(rows=E.blocks_of([["Date", "Start", "Subject"]] + rows(60)))]
    same(G.pieces(G.lines(two, LV))[-1].split("\n")[0], "Above this table: SEC 2 EXAMINATION")

@t
def a_row_gets_the_level_of_the_title_right_over_it_and_of_no_other():
    table = lambda *names: dict(rows=E.blocks_of([["Date", "Start", "Subject"]] + [["3 May", "8.00 am", x] for x in names])); T_ = lambda x: dict(text=x)
    def of_(*blocks, exam=()):
        ls = G.lines(list(blocks), LV); got = G.level_of_rows(ls, LV, exam); return "".join((got.get(x["n"]) or "-")[-1] for x in ls if "8.00" in x["text"])
    same(of_(T_("Made Up School"), T_("SEC 3 TIMETABLE"), T_("Bring a pen"), table("Art", "Music")), "33")
    same(of_(T_("SEC 3 EXAM"), T_("Mon 3 May"), table("Art"), T_("Page 1 of 2"), T_("Tue 4 May"), table("Music"), T_("Week 2"), table("Drama")), "333")
    same(of_(T_("SECONDARY THREE EXAM"), table("Art")), "3")
    for title in ("4 EXPRESS EXAMINATION", "4 NA", "4E1 4E2", "SEC IV", "SECONDARY FOUR", "4E / 4NA", "O-LEVEL PRELIMINARY EXAMINATION", "Upper Sec", "Year 4 papers", "Graduating classes", "The others"):
        assert of_(T_("SEC 3 EXAM"), table("Art"), T_(title), table("Music"))[1] == "-", title
        assert of_(T_("SEC 3 EXAM"), T_("Art 3 May 8.00 am 1 h"), T_(title), T_("Music 4 May 8.00 am 1 h"))[1] == "-", title
    same(of_(T_("Sec 3 and Sec 5"), table("Art")), "-"); same(of_(T_("Sec 3"), T_("Sec 2 is at camp"), table("Art")), "-")
    same(of_(T_("Art 3 May 8.00 am 3EMK B3-3")), "-"); same(of_(T_("Art 3 May 8.00 am S1")), "-")
    # an exam of one level: its rows need no title, unless something in the document may be another level
    same(of_(table("Art"), exam=["Sec 2"]), "2"); same(of_(T_("Mid-Year Examination"), table("Art"), exam=["Sec 2"]), "2"); same(of_(table("Art"), exam=["Sec 1", "Sec 2"]), "-")
    for title in ("Sec 3 and Sec 2", "Secondary Four", "4 EXPRESS", "4E1", "SEC IV", "N LEVEL PAPERS", "Upper Sec", "Year 4 papers", "Lower secondary", "4 Exp / 5 NA"): same((title, of_(T_(title), table("Art"), exam=["Sec 2"])), (title, "-"))

@t
def likely_finds_a_paper_and_not_a_remark():
    pub = F.sample_pub(); m = pub["model"]; m["lessons"].append(dict(m["lessons"][0], id=99, subject="Art")); m["setup"]["subjects"] = [dict(subject="Literature", code="LIT")]
    for text, want in (("Sec 3 Art 1 h", True), ("Students report by 7.40 am", False), ("Art Room is closed", False), ("LIT 8.00 am", True), ("Maths on 3 May", True), ("Combined Science, 50 min", True), ("3 May is a holiday", False), ("", False)): same((text, G.likely(dict(text=text), m)), (text, want))

@t
def a_large_table_and_odd_words_are_quick():
    import time
    blank = dict(text="", across=1, down=1); cell = lambda w: dict(text=w, across=1, down=1); a = time.process_time()
    big = [[cell(w) for w in ["Date"] + LV] + [blank] * 26] + [[cell("%d May" % (i % 28 + 1)), cell("Art")] + [blank] * 28 for i in range(5000)]
    same(len(G.lines([dict(rows=big)], LV)), 5000); same(len(G.lines([dict(rows=[r[1:] for r in big[1:]])], LV)), 5000)
    for w in ("Sec 1, 1", "1/1", "1 ", "Sec ", "s1-", "3 May ", "1.1.", ", 1 ", "- ", "s 1 and "): x = w * 6000; G.lines([dict(text=x)], LV); G.levels_in(x, LV); G.dates_in(x); G.likely(dict(text=x), F.sample_pub()["model"])
    assert time.process_time() - a < 8, time.process_time() - a

print(f"{COUNT} document grid tests passed")
