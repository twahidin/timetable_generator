"""Plain-assert tests for reading a rough exam document: .venv/bin/python tests/test_docread.py"""
import importlib.metadata, logging, os, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(DATA_DIR=tempfile.mkdtemp())
WRITES = []                                                     # every file this process opens to write, while watching
WATCH = [False]
def _hook(event, args):
    if event == "open" and WATCH[0] and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT) and args[0] != os.devnull and not isinstance(args[0], int): WRITES.append(args[0])
sys.addaudithook(_hook)
import doc_env as E  # noqa: E402
from plan import docread as D  # noqa: E402
from plan.steps import Refused  # noqa: E402

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f
def same(got, want): assert got == want, f"{got!r} is not {want!r}"
def refused(text, *a, **kw):
    try: D.read(*a, **kw)
    except Refused as e:
        same(str(e), text); return
    raise AssertionError("it was read")
def tables(got): return [b["rows"] for b in got["blocks"] if "rows" in b]
def texts(got): return [b["text"] for b in got["blocks"] if "text" in b]

BAD = "Give a PDF, Word or Excel file, or paste the list."
SCAN = "This PDF is a scan, so the app cannot read it. Save it as a PDF from Word or Excel, or paste the text."
LOCKED = "This PDF has a password. Save a copy without one, or paste the text."
BIG = "Give a PDF of at most 20 pages and 5 MB."
LONG = "Keep the file under 60,000 characters."
SLOW = "This PDF could not be read. Save it again from Word or Excel, or paste the text."

@t
def a_grid_keeps_its_merged_and_blank_cells():
    got = D.read("rough.pdf", E.grid_pdf()); rows, = tables(got)
    assert rows[2][1]["across"] == 2 and rows[2][2] is None and rows[3][3] == dict(text="", across=1, down=1), rows
    same(rows, E.blocks_of(E.GRID)); same(got["notes"], [])
    tall = [["Date", "Sec 1", "Sec 2"], [("Mon 3 May", 1, 2), "Art", "Music"], [None, "Drama", ""], ["Tue 4 May", ("English", 2, 2), None], ["Wed 5 May", None, None]]
    same(tables(D.read("rough.pdf", E.a_pdf(tall)))[0], E.blocks_of(tall))

@t
def a_table_over_two_pages_is_one_table_with_one_heading():
    table = [E.GRID[0]] + [["%d May" % (i + 1)] + ["Paper %d %s" % (i, lv) for lv in E.LEVELS] for i in range(30)]
    for repeat in (1, 0):
        rows, = tables(D.read("rough.pdf", E.a_pdf(E.TITLE, table, E.NOTE, repeat=repeat)))
        same(rows, E.blocks_of(table))
    other = [["Duty", "Who"], ["Bell", "Office"]]                # another table right after is its own
    same(len(tables(D.read("rough.pdf", E.a_pdf(E.GRID, "Duties", other)))), 2)

@t
def words_before_and_after_a_table_stay_in_their_place():
    got = D.read("rough.pdf", E.grid_pdf())["blocks"]
    same(["rows" if "rows" in b else b["text"] for b in got], [E.TITLE, "rows", E.NOTE])

@t
def a_page_without_drawn_lines_gives_its_lines_in_order():
    table = [["Level", "Subject", "Date", "Time"]] + [["Sec 3", "Subject%d" % i, "%d May" % (i + 1), "8.00 am"] for i in range(70)]
    got = D.read("list.pdf", E.a_pdf("The papers", table, grid=False, wide=False))
    same(tables(got), []); same(texts(got), ["The papers"] + [" ".join(r) for r in table])

@t
def a_letter_printed_twice_to_look_bold_is_read_once():
    from reportlab.pdfgen import canvas
    import io
    b = io.BytesIO(); c = canvas.Canvas(b)
    for dx in (0, .3, .5): c.drawString(99 + dx, 700, "Sec 3 Illness class 11")
    c.save(); same(texts(D.read("rough.pdf", b.getvalue())), ["Sec 3 Illness class 11"])

CODES = "This PDF does not say which letters it shows, so the app cannot read it. Give the Word or Excel file it was made from."

@t
def white_boxes_behind_a_merged_date_do_not_cut_it():
    table = [["Date", "Start", "Subject", "Room"], [("Mon 3 May", 1, 5), "8.00 am", "Art G1", "B1"], [None, "8.00 am", "Art G3", "B2"], [None, "8.00 am", "Art G3", "B3"],
             [None, "8.00 am", "Art G3", "B4"], [None, "8.00 am", "Art G2", "B5"], ["Tue 4 May", "8.00 am", "Music", "B1"]]
    got = D.read("rough.pdf", E.painted_pdf(table, [(1, 1), (2, 4), (5, 5), (6, 6)], [(1, 1, "pink"), (5, 5, "lightgreen")]))
    same(tables(got), [E.blocks_of(table)])
    top = [["EXAM TIMETABLE", "SEC 3"], ["Report at", "7.40 am"]]                           # words above it in white boxes, where no line is drawn
    got = D.read("rough.pdf", E.painted_pdf(table, [(1, 1), (2, 4), (5, 5), (6, 6)], [(1, 1, "pink"), (5, 5, "lightgreen")], above=top))
    same([r for rows in tables(got) for r in rows][-7:], E.blocks_of(table)); assert all(w in str(got["blocks"]) for r in top for w in r), got["blocks"]
    two = [["Date", "Subject"], [("29 - Sept\n(Tue)", 1, 4), "Art"], [None, "Music"], [None, "Drama"], [None, "Dance"]]      # its two lines in two boxes
    same(tables(D.read("rough.pdf", E.painted_pdf(two, [(1, 2), (3, 4)]))), [E.blocks_of(two)])

def drawn(draw):
    from reportlab.pdfgen import canvas
    import io
    b = io.BytesIO(); c = canvas.Canvas(b); draw(c); c.save(); return tables(D.read("rough.pdf", b.getvalue()))

@t
def cells_that_are_apart_stay_apart():
    words = [["%d May" % (r + 3), ("Art", "Music", "Drama", "Dance")[r], "B%d" % r] for r in range(4)]; want = [E.blocks_of(words)]
    def say(c):
        c.setFillColorRGB(0, 0, 0)
        for r in range(4):
            for k in range(3): c.drawString(70 + 150 * k, 660 - 50 * r, words[r][k])
    def bands(c):                                               # no line at all: a white first column, the others in bands of colour
        for r in range(4):
            for k in range(3): c.setFillColorRGB(*((1, 1, 1) if k == 0 else (.8, .9, 1) if r % 2 else (1, .9, .8))); c.rect(60 + 150 * k, 640 - 50 * r, 150, 50, fill=1, stroke=0)
        say(c)
    def dashes(c):                                              # each line is a row of short strokes
        for r in range(5):
            for x in range(60, 510, 12): c.line(x, 690 - 50 * r, min(x + 9, 510), 690 - 50 * r)
        for k in range(4): c.line(60 + 150 * k, 490, 60 + 150 * k, 690)
        say(c)
    def half(c):                                                # white boxes, and lines that stop before the first column: two dates are two cells
        c.setFillColorRGB(1, 1, 1)
        for r in range(4): c.rect(60, 640 - 50 * r, 150, 50, fill=1, stroke=0)
        for r in range(5): c.line(60 if r in (0, 4) else 210, 690 - 50 * r, 510, 690 - 50 * r)
        for k in range(4): c.line(60 + 150 * k, 490, 60 + 150 * k, 690)
        say(c)
    for draw in (bands, dashes, half): same((draw.__name__, drawn(draw)), (draw.__name__, want))

@t
def a_table_that_only_its_painted_boxes_show_is_still_a_table():
    from reportlab.pdfgen import canvas
    import io
    b = io.BytesIO(); c = canvas.Canvas(b)
    for r in range(4):                                          # no line is drawn: every other row is blue, the rest are white boxes
        for k in range(2):
            c.setFillColorRGB(*((.8, .9, 1) if r % 2 else (1, 1, 1))); c.rect(60 + 180 * k, 640 - 50 * r, 180, 50, fill=1, stroke=0); c.setFillColorRGB(0, 0, 0); c.drawString(70 + 180 * k, 660 - 50 * r, "R%dC%d" % (r, k))
    c.save(); same([[x["text"] for x in row] for row in tables(D.read("rough.pdf", b.getvalue()))[0]], [["R%dC0" % r, "R%dC1" % r] for r in range(4)])

@t
def a_pdf_whose_letters_are_only_codes_is_refused():
    lines = ["Sec 3 Art on 3 May", "Ask Mdm Made Up about the hall"] * 5
    same(texts(D.read("rough.pdf", E.coded_pdf(lines))), lines)
    refused(CODES, "rough.pdf", E.coded_pdf(lines, bad=range(10))); refused(CODES, "rough.pdf", E.coded_pdf(lines, bad=[1]))

@t
def a_letter_or_two_that_cannot_be_read_show_as_a_question_mark():
    lines = ["Sec 3 Art on 3 May at 8.00 am for 1 h in the hall"] * 8
    got = texts(D.read("rough.pdf", E.coded_pdf(lines + ["x"], bad=[8]))); same(got, lines + ["?"])
    ticks = ["x"] * 25 + ["xxx"] * 6                            # a column of ticks, drawn one after the other, is no word either
    same(texts(D.read("rough.pdf", E.coded_pdf(lines + ticks, bad=range(8, 39)))), lines + ["?"] * 25 + ["???"] * 6)
    signs = ["x", "Bring a pen"] * 6                            # the dots of a short list are signs, not words
    same(texts(D.read("rough.pdf", E.coded_pdf(signs, bad=range(0, 12, 2)))), ["?", "Bring a pen"] * 6)

@t
def a_box_around_words_is_their_lines():
    same(D.read("rough.pdf", E.a_pdf([["Report by 7.40 am\nBring a pen"]]))["blocks"], [dict(text="Report by 7.40 am"), dict(text="Bring a pen")])

@t
def the_same_table_from_word_and_excel_is_the_same():
    tall = [["Date", "Sec 1", "Sec 2"], [("Mon 3 May", 1, 2), "Art", "Music"], [None, "Drama", ""], ["Tue 4 May", ("English", 2, 2), None], ["Wed 5 May", None, None]]
    for table in (E.GRID, tall):
        want = E.blocks_of(table)
        same(tables(D.read("rough.docx", E.a_word(E.TITLE, table, E.NOTE)))[0], want)
        same(tables(D.read("Rough.XLSX", E.an_excel(table)))[0], want)
    got = D.read("rough.docx", E.a_word(E.TITLE, E.GRID, E.NOTE)); same(texts(got), [E.TITLE, E.NOTE])
    import datetime as dt
    got = D.read("rough.xlsx", E.an_excel([[dt.datetime(2027, 5, 3), dt.time(8, 0), 90.0]], [["x"]])); same([[c["text"] for c in r[0]] for r in tables(got)], [["2027-05-03", "08:00", "90"], ["x"]])

@t
def a_sheet_s_empty_edges_are_left_out():
    got = tables(D.read("rough.xlsx", E.an_excel([["", "", ""], ["", "Date", "Sec 1"], ["", "3 May", "Art"], ["", "", ""]])))[0]
    same([[c["text"] for c in r] for r in got], [["Date", "Sec 1"], ["3 May", "Art"]])

@t
def merged_cells_past_the_most_or_outside_the_sheet_do_no_harm():
    import io, zipfile
    def with_merges(*refs):
        got, b = zipfile.ZipFile(io.BytesIO(E.an_excel([["Date", "Sec 1"], ["3 May", "Art"]]))), io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n in got.namelist():
                x = got.read(n)
                if n.endswith("sheet1.xml"): x = x.replace(b"</sheetData>", b"</sheetData><mergeCells>" + b"".join(b'<mergeCell ref="%s"/>' % r for r in refs) + b"</mergeCells>")
                z.writestr(n, x)
        return tables(D.read("rough.xlsx", b.getvalue()))[0]
    rows = with_merges(b"B1:XFD1", b"A2:A1048576", b"Z9:AA12", b"A2:B2", b"A1:A2"); same([[(c["text"], c["across"], c["down"]) for c in r] for r in rows], [[("Date", 1, 1), ("Sec 1", 1, 1)], [("3 May", 1, 1), ("Art", 1, 1)]])   # none of them hides words
    a = time.time()
    try: with_merges(*[b"C%d:D%d" % (i, i) for i in range(1, 90000)]); raise AssertionError("it was read")
    except Refused as e: same(str(e), BAD)
    assert time.time() - a < 5; with_merges(*[b"C%d:D%d" % (i, i) for i in range(1, 2000)])

@t
def each_file_that_cannot_be_read_has_its_sentence():
    for name, data in (("rough.doc", b"x"), ("rough", b"x"), (None, b"x"), ("rough.pdf", "text"), ("rough.pdf", b""), ("rough.pdf", b"%PDF-1.4 rubbish"), ("rough.pdf", E.an_excel([["x"]])), ("rough.docx", b"x"),
                       ("rough.xlsx", E.grid_pdf()), ("photo.jpg", b"\xff\xd8"), ("rough.docx", b"PK" + b"\0" * D.LIMITS["bytes"])): refused(BAD, name, data)
    refused(SCAN, "scan.pdf", E.a_scan(pages=3)); refused(LOCKED, "rough.pdf", E.locked())
    refused(BIG, "rough.pdf", b"%PDF-1.4" + b"\0" * D.LIMITS["bytes"]); refused(BIG, "rough.pdf", E.a_pdf("words", pages=21)); D.read("rough.pdf", E.a_pdf("words", pages=20))
    many = "word " * 700
    refused(LONG, "rough.pdf", E.a_pdf(many, pages=20, size=8)); refused(LONG, "rough.docx", E.a_word("x" * 60001)); refused(LONG, "rough.xlsx", E.an_excel([["x" * 20001]] * 3)); D.read("rough.docx", E.a_word("x" * 60000))
    same(texts(D.read("rough.pdf", E.locked(""))), ["Sec 3 Art"])                            # it only forbids copying
    got = D.read("rough.pdf", E.a_scan(words_on=(1, 2), pages=4)); same((got["notes"], len(texts(got))), (["Pages 3 and 4 are pictures, so the app did not read them."], 2))
    same(D.read("rough.pdf", E.a_scan(words_on=(1, 3), pages=3))["notes"], ["Page 2 is a picture, so the app did not read it."])

HURT = tempfile.mkdtemp()
def hurt(body):
    """a child of these lines, which first leaves its process id as the name of an empty file"""
    path = os.path.join(HURT, "child.py")
    for f in os.listdir(HURT): os.remove(os.path.join(HURT, f))
    with open(path, "w") as f: f.write("import os, sys, time\nopen(os.path.join(%r, str(os.getpid())), 'w').close()\n%s\n" % (HURT, body))
    return path
def gone():
    ids = [int(f) for f in os.listdir(HURT) if f.isdigit()]
    for i in ids:
        try: os.kill(i, 0)
        except ProcessLookupError: continue
        return False
    return bool(ids)

@t
def a_pdf_made_to_hurt_ends_in_a_sentence():
    real, big = D.CHILD, b"%PDF-1.4" + b"\0" * (1 << 20)       # more than a pipe holds: a child that never reads must not hold us
    try:
        for body in ("time.sleep(60)", "sys.stdin.buffer.read()\nwhile True: pass", "sys.exit(3)", "print('no json')", "print('[1, 2]')", "print('{\"blocks\": [{\"rows\": 7}]}')", "while True: sys.stdout.write('x' * 65536)"):
            D.CHILD = hurt(body); a = time.time(); refused(SLOW, "rough.pdf", big, seconds=1); assert time.time() - a < 3, body; assert gone(), body
        if sys.platform == "linux":
            D.CHILD = hurt("x = bytearray(1 << 30)\nprint('{\"blocks\": []}')"); refused(SLOW, "rough.pdf", big, seconds=5); assert gone()
        else: print("the memory cap is tried on Linux only")
        D.CHILD = hurt("time.sleep(60)"); ends = []                                          # a second one waits its turn inside its own seconds
        def one():
            try: D.read("rough.pdf", big, seconds=1)
            except Refused as e: ends.append(str(e))
        a = time.time(); ths = [threading.Thread(target=one) for _ in range(3)]; [x.start() for x in ths]; [x.join(20) for x in ths]
        assert time.time() - a < 4 and len(ends) == 3 and SLOW in ends, ends; assert set(ends) <= {SLOW, D.BUSY}
        stop = threading.Event(); D.CHILD = hurt("time.sleep(60)"); threading.Timer(.5, stop.set).start(); a = time.time()
        refused(D.STOPPED, "rough.pdf", big, seconds=20, stop=stop); assert time.time() - a < 2 and gone()
    finally: D.CHILD = real
    same(len(tables(D.read("rough.pdf", E.grid_pdf()))), 1)                                 # and the next one is read

@t
def nothing_of_the_file_reaches_the_disk_or_a_log():
    lines = []
    class Keep(logging.Handler):
        def emit(self, r): lines.append(self.format(r))
    h = Keep(); root = logging.getLogger(); was = root.level; root.addHandler(h); root.setLevel(0)
    real = D.CHILD; path = os.path.join(HURT, "watched.py")
    with open(path, "w") as f:                                  # the real child, which ends at once if it opens anything to write
        f.write("import os, runpy, sys\ndef hook(e, a):\n    if e == 'open' and a[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT): os._exit(9)\nsys.addaudithook(hook)\nrunpy.run_path(%r, run_name='__main__')\n" % real)
    files = (("Secret plan.pdf", E.grid_pdf()), ("Secret plan.docx", E.a_word(E.TITLE, E.GRID)), ("Secret plan.xlsx", E.an_excel(E.GRID)))
    WATCH[0] = True; D.CHILD = path
    try:
        for name, data in files: same(len(tables(D.read(name, data))), 1)
        refused(BAD, "Secret plan.pdf", b"%PDF-1.4 Geography")
    finally: D.CHILD = real; WATCH[0] = False; root.removeHandler(h); root.setLevel(was)
    same(WRITES, []); assert not [x for x in lines if "Geography" in x or "Secret" in x or "English" in x], lines

@t
def the_child_has_nothing_of_the_app_s_and_no_secret():
    os.environ["SOME_SECRET"] = "x"; real = D.CHILD
    try:
        D.CHILD = hurt("import json\nsys.stdin.buffer.read()\nprint(json.dumps(dict(blocks=[dict(text=','.join(sorted(k for k in os.environ if not k.startswith('__') and k != 'LC_CTYPE')))], pictures=[])))")
        same(D.read("rough.pdf", b"%PDF-1.4", seconds=5)["blocks"], [dict(text="PATH")])
    finally: D.CHILD = real; del os.environ["SOME_SECRET"]
    with open(real) as f: src = f.read()
    assert "from plan" not in src and "import plan" not in src and "exams" not in src

@t
def the_reader_is_new_enough():
    assert int(importlib.metadata.version("pdfminer.six")) >= 20251230, "CVE-2025-70559: an older one can be made to run code"

print(f"{COUNT} document reading tests passed")
