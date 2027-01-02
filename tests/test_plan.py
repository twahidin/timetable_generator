"""Plain-assert tests for Plan with AI: .venv/bin/python tests/test_plan.py [words of the names of the tests to run, or 1/4 for
the first of four parts that can run at the same time]"""
import itertools, os, random, re, secrets, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
KEY = secrets.token_hex(16)
os.environ.pop("HEADS_CODE", None)
os.environ.pop("TYPED_REQUEST_MODEL", None)          # no test calls a real AI
for k in ("ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN"): os.environ.pop(k, None)     # and no key is there to call it with
os.environ.update(DATA_DIR=DATA, SECRET_KEY=KEY, COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
from exams import fake as F  # noqa: E402
from relief.pick import HONORIFICS  # noqa: E402
from plan import names  # noqa: E402
import student_names  # noqa: E402
student_names.ready = lambda: True    # the talk tests below take the names as read; the two tests on NO_NAMES put it back

def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return
    raise AssertionError("did not raise")

COUNT = SEEN = 0
PART = next((tuple(map(int, a.split("/"))) for a in sys.argv[1:] if re.fullmatch(r"\d+/\d+", a)), None)
PICKED = [a for a in sys.argv[1:] if "/" not in a]
def t(f):
    global COUNT, SEEN
    SEEN += 1
    if (PART and SEEN % PART[1] != PART[0] % PART[1]) or (PICKED and not any(a in f.__name__ for a in PICKED)): return f
    f(); COUNT += 1
    return f

def same(got, want):
    assert got == want, f"{got!r} is not {want!r}"

# ---------------------------------------------------------------- names to codes (every name here is made up)
TAN, RIZAL, LIM, KOH = "Ms Tan Wei Ling", "Mr Ahmad Rizal", "Mdm May Lim", "Mr Art Koh"
STAFF = [(TAN, "TWL"), RIZAL, LIM, KOH]
KIDS = [("S101", "Alicia Ng"), ("S102", "Ng Wei Jie")]
WHERES = ("typed", "list", "app")

def a_pub(rooms=("Art Room",), school="Sample School", subjects=()):
    pub = F.sample_pub(); m = pub["model"]
    m["rooms"] += [dict(name=n, kind="special room", capacity=40, parts=[]) for n in rooms]
    m["lessons"] += [dict(m["lessons"][0], id=90 + i, subject=s) for i, s in enumerate(subjects)]
    m["school"]["name"] = school; pub["meta"]["school"] = school
    m["students"] = []
    return pub

def coded(*codes, **kw):
    """a published timetable with these setup codes of subjects"""
    pub = a_pub(**kw); pub["model"]["setup"]["subjects"] = [dict(subject="Drama", code=c) for c in codes]
    return pub

def people(*who):
    return [dict(name=w if isinstance(w, str) else w[0], short=w if isinstance(w, str) else w[1], depts=[], role="", teaches=True, staff_only=False) for w in who]

def kids(*who):
    return [dict(id=i, name=n, cls="3A", level="Sec 3", groups=[]) for i, n in who]

def a_names(*staff, students=KIDS, **kw):
    return names.Names(a_pub(**kw), people(*(staff or STAFF)), kids(*students))

def all_where(N, text, want):
    for w in WHERES: same(N.out(text, w), want)

def apart(N, text, typed, rest):
    """one answer in a person's own words, another in a list and in the app's words"""
    same(N.out(text, "typed"), typed)
    for w in ("list", "app"): same(N.out(text, w), rest)

@t
def a_teacher_goes_as_one_code_however_the_name_is_written():
    N = a_names()
    c = N.code(TAN); assert re.fullmatch(r"T\d\d", c) and N.code(TAN) == c
    same(N.out("Ms Tan, Tan Wei Ling and Ms Ling", "typed"), f"{c}, {c} and {c}")
    all_where(N, "Ask Ms Tan, Ms Wei Ling, Tan Wei Ling and Wei Tan Ling", f"Ask {c}, {c}, {c} and {c}")
    all_where(N, "Ms Tan Wei Ling", c); all_where(N, "Ms Tan wei ling, Tan wei and tan Wei", f"{c}, {c} and {c}")
    all_where(N, "ms tan wei ling, MS TAN WEI LING and Ling Wei", f"{c}, {c} and {c}")
    same(N.out("ask tan", "typed"), "ask tan")
    same(N.out("Ask Tan", "typed"), f"Ask {c}"); same(N.out("ASK TAN", "typed"), f"ASK {c}")
    same(N.out("Ask Tan and Ling", "list"), "Ask Tan and Ling"); same(N.out("Ask Tan and Ling", "app"), "Ask Tan and Ling")

@t
def a_short_name_in_a_list_is_a_code():
    N = a_names(); c = N.code(TAN)
    same(N.out("TWL is free", "typed"), f"{c} is free"); same(N.out("TWL is free", "app"), f"{c} is free")
    same(N.out("TWL is free", "list"), f"{c} is free"); same(N.out("TWL | Sec 3 English", "list"), f"{c} | Sec 3 English"); same(N.out("twl, TWLX, TWL2", "list"), "twl, TWLX, TWL2")
    same(N.out("twl is free, TWLX too", "app"), "twl is free, TWLX too")          # exactly as it is written
    N = a_names(("Ms Chua Li Hui", "W.L. Chua"), ("Mr Goh Ah Seng", "Goh AS"))
    same(N.out("W.L. Chua, Goh AS", "app"), f"{N.code('Ms Chua Li Hui')}, {N.code('Mr Goh Ah Seng')}")
    N = a_names(("Ms Wong Mei", "W.M."), ("Mr Lau Kit", "L K"), ("Mdm Ho Siu", "Ms Ho"), "Ms Ho Yan")
    same(N.out("W.M. and L K and Ms Ho", "app"), f"{N.code('Ms Wong Mei')}. and {N.code('Mr Lau Kit')} and {N.code('Mdm Ho Siu')}")
    same(N.out("W.M. and L K", "list"), f"{N.code('Ms Wong Mei')}. and {N.code('Mr Lau Kit')}")
    N = a_names((TAN, "TWL"), ("Mr Tan Boon Kiat", "Tan"))                        # the longest match
    same(N.out("Tan Wei Ling, Tan and 1TWL", "typed"), f"{N.code(TAN)}, {N.code('Mr Tan Boon Kiat')} and 1 {N.code(TAN)}")
    N = a_names(("Ms Tan Wei Ling", "TWL"), ("Mr Teo Wee Leong", "TWL"))          # one short name, two people
    same(N.out("TWL", "app"), f"{N.code('Mr Teo Wee Leong')} or {N.code(TAN)}")

@t
def a_short_name_that_is_a_subject_stays():
    """a list's words of the timetable are read, also when a teacher's short name is the same"""
    def one(short, pub): return names.Names(pub, people((TAN, short)), [])
    pub = a_pub(); pub["model"]["setup"]["subjects"] = [dict(subject="Drama", code="DR"), dict(subject="English", code="EL")]
    for short, text in (("ART", "ART | Sec 3 | Paper 1"), ("DR", "Sec 3 DR Paper 1, 8.00 am"), ("DR", "DR"), ("MAY", "3 MAY"), ("FRI", "FRI 3 May")): same(one(short, pub).out(text, "list"), text)
    from exams import fake as F
    pub = F.sample_pub(); m = pub["model"]; m["setup"]["subjects"] = [dict(subject=x["subject"], code="Q" + x["subject"][:2].upper()) for x in m["lessons"]]
    words = {x["subject"] for x in m["lessons"]} | {x["code"] for x in m["setup"]["subjects"]} | set(m["levels"]) | {c["name"] for c in m["classes"]} | {r["name"] for r in m["rooms"]}
    assert len(words) > 15, words
    for w in sorted(words): same(one(w, pub).out(f"Mon 3 May | {w} | Paper 1", "list"), f"Mon 3 May | {w} | Paper 1")

@t
def days_months_subjects_and_rooms_are_never_changed():
    N = a_names()
    all_where(N, "May 2027, the Art Room, English on Mon 3 May", "May 2027, the Art Room, English on Mon 3 May")
    all_where(N, "Mon 3 May, Art Room", "Mon 3 May, Art Room")
    all_where(N, "MAY 2027, ART ROOM, art, may, Art and May", "MAY 2027, ART ROOM, art, may, Art and May")
    all_where(N, "Sec 3 English Paper 1\t3A, 3B\t2027-05-03\t08:00\t3-01", "Sec 3 English Paper 1\t3A, 3B\t2027-05-03\t08:00\t3-01")
    for n in (LIM, KOH): all_where(N, f"for {n}.", f"for {N.code(n)}.")
    all_where(N, "Mdm May Lim, May Lim and Lim May", ", ".join([N.code(LIM)] * 2) + f" and {N.code(LIM)}")
    all_where(N, "Ms May and Mr Art", f"{N.code(LIM)} and {N.code(KOH)}")          # a title makes a person of it
    N = a_names(("Ms May Art", "ART"), "May June")                                # all its words are protected
    all_where(N, "May June, Art May and May", "May June, Art May and May")
    same(N.out("ART is full", "typed"), "ART is full"); same(N.out("ART is full", "app"), "ART is full")
    all_where(N, "Ms May Art", N.code("Ms May Art"))
    N = a_names("May (Art)", "Tan Ah Kow (Will)")
    all_where(N, "May (Art), Tan Ah Kow (Will)", "May (Art), T02"); same(N.out("Tan Ah Kow (will be late)", "typed"), "T02 (will be late)")

@t
def a_date_or_a_room_beside_a_name_stays_in_typed_words():
    N = a_names(); lim, koh = N.code(LIM), N.code(KOH)
    for text, want in (("Mdm Lim may be away", f"{lim} may be away"), ("mdm lim may be away", f"{lim} may be away"), ("Mdm Lim May 3", f"{lim} May 3"),
                       ("Mdm Lim May 2027", f"{lim} May 2027"), ("Mdm Lim May 3rd", f"{lim} May 3rd"), ("When may Lim invigilate?", f"When may {lim} invigilate?"),
                       ("on 3 May Lim is away", f"on 3 May {lim} is away"), ("Put Mr Koh Art Room 3A", f"Put {koh} Art Room 3A"),
                       ("Sec 3\tArt\tKoh\t3 May", f"Sec 3\tArt\t{koh}\t3 May"), ("May\nLim", f"May\n{lim}"),
                       ("3 May\nLim, Lim\nMay 3", f"3 May\n{lim}, {lim}\nMay 3"), ("Exams in May, Lim is away", f"Exams in May, {lim} is away"),
                       ("the Tan Wei Ling", f"the {N.code(TAN)}"), ("Lim, May is full", f"{lim}, May is full"), ("on 3rd May Lim is away", f"on 3rd May {lim} is away"), ("English, 3 May, Lim", f"English, 3 May, {lim}")):
        same(N.out(text, "typed"), want)
    N = a_names(LIM, "Mdm Lim Bee Hoon"); same(N.out("on 3 May Lim Bee is away", "typed"), f"on 3 May {N.code('Mdm Lim Bee Hoon')} is away")      # the one word left is looked at again
    N = a_names("Ms Osman Jun Vani English", students=[("S1", "Tan May Ling")])
    same(N.out("Jun   Vani English \t osman", "typed"), "Jun   T01")                                                 # the rest of it, in every cell
    same(N.out("Tan May 3, Ling May 3, 3 May Ling", "typed"), "a student 3, a student 3, 3 a student")                                         # nothing is left that is a match
    same(N.out("Tan\nMay 3, 3 May\nTan", "typed"), "Tan\nMay 3, 3 May\nTan")                                        # part of a student's name
    same(a_names("Ms Tan Wei May").out("Ms Wei May English", "typed"), "T01 English")                                  # in the name's own order it is the name
    same(a_names(LIM, students=[("S1", "May Long Hui")]).out("3 May long papers, May Long", "typed"), "3 May long papers, a student")

@t
def a_date_or_a_room_beside_a_name_stays():
    N = a_names(); lim, koh = N.code(LIM), N.code(KOH)
    all_where(N, "English\tMdm Lim\tMay 3", f"English\t{lim}\tMay 3")
    all_where(N, "on 3 May\nMdm Lim is away", f"on 3 May\n{lim} is away")
    all_where(N, "Mr Koh\nArt\t3 May", f"{koh}\nArt\t3 May")
    all_where(a_names(subjects=("Food and Nutrition",)), "Mr Koh Art and Mdm Lim May and", f"{koh} and {lim} and")
    for text in ("3A will miss Art", "they miss May, so miss English"): all_where(N, text, text)
    all_where(N, "May Mdm Lim come?", f"May {lim} come?")
    all_where(N, "tell each teacher May 3 is fixed", "tell each teacher May 3 is fixed")
    all_where(N, "Teacher Art Room 3A", "Teacher Art Room 3A"); all_where(N, "Teacher\nArt\t3A", "Teacher\nArt\t3A")
    all_where(N, "Mdm Lim\tMay 3\tMr Koh\tArt", f"{lim}\tMay 3\t{koh}\tArt")
    apart(N, "Mdm May\nLim", f"{lim}\n{lim}", f"{lim}\nLim"); same(N.out("May\nLim; Koh\nArt", "list"), f"{lim}; {koh}")                    # a line cut in a name
    all_where(a_names("Ms Tan Wei May"), "Tan Wei May 3A", "T01 3A")
    # what is left out of a name is never a word that only a name has
    for text in ("1 May Lim", "Lim May 3", "May Lim 3"):
        for w in WHERES: assert "Lim" not in N.out(text, w), (text, w, N.out(text, w))

@t
def in_a_list_part_of_a_name_beside_a_date_or_a_subject_stays():
    """the stored names have more words than the text: a month or weekday bound to a day's number never joins part of a name, and
    protected words are cut from its ends, so one word of a name alone is left, which a list leaves alone"""
    N = a_names("Ms May Lim Hui", "Mr Art Koh Beng", students=[("S1", "Goh Jun Wei"), ("S2", "Tan May Ling Ai")]); lim, koh = N.code("Ms May Lim Hui"), N.code("Mr Art Koh Beng")
    for text in ("Sec 3 Art Koh", "Mon 3 Jun Goh 8.00", "on 3 May Lim", "Lim May 3", "Koh Art", "Art, Koh", "Jun Goh", "May\tLim", "Art   Koh", "3A Goh Jun", "Mdm May 3", "Lim\nMay 3"):
        for w in ("list", "app"): same(N.out(text, w), text)
    for w in ("list", "app"):
        same(N.out("Ms Lim May, Ms May, Mr Koh Art Room", w), f"{lim}, {lim}, {koh} Room")                  # a title makes a person, and its run keeps its last word
        same(N.out("May Tan Ling, Ling Ai May 3, Koh Beng and", w), f"May a student, a student May 3, {koh} and")       # and so do two words
        same(N.out("Tan May Ling", w), "a student")                                                        # in the middle it is the name

@t
def in_a_list_a_whole_name_of_more_words_is_coded_beside_a_date():
    N = a_names("Mr Art Koh Beng", students=[("S1", "Goh Jun Wei"), ("S2", "Yeo Jun")]); koh = N.code("Mr Art Koh Beng")
    for text in ("Goh   Jun   Wei", "Goh\tJun\tWei", "wei jun GOH", "Goh, Jun Wei", "Yeo\tJun", "Yeo   Jun", "jun Yeo", "Jun\tYeo"): all_where(N, text, "a student")
    apart(N, "Mon 3 Jun Wei Goh 8.00, Sec 3 Art Koh Beng", f"Mon 3 Jun a student 8.00, Sec 3 {koh}", f"Mon 3 a student 8.00, Sec 3 {koh}")
    for w in ("list", "app"): same(N.out("wei GOH jun; Jun\nGoh\nWei", w), "a student; a student")
    for w in ("list", "app"): same(N.out("Yeo Jun 3, Sec 3 Jun Yeo, 3A Jun Yeo", w), "a student 3, Sec 3 a student, 3A a student")      # the 3 of a level is no day

@t
def in_a_list_a_whole_name_of_two_words_is_coded_though_one_is_a_subject_or_a_month():
    """the stored names are exactly the two words: they are always coded, and the subject or the date is asked about"""
    N = a_names(); lim, koh = N.code(LIM), N.code(KOH)
    for w in ("list", "app"):
        same(N.out("Sec 3 Art Koh", w), f"Sec 3 {koh}")
        same(N.out("3 May Lim, Lim May 3, Art\tKoh, 3 May\tLim, Art, Koh, Mdm Lim May 3", w), f"3 {lim}, {lim} 3, {koh}, 3 {lim}, {koh}, {lim} 3")
        same(a_names("Mdm May", "Mr Art").out("Mdm May 3, 3 May, Mr Art Room, May 3", w), "T01 3, 3 May, T02 Room, May 3")       # a whole name of one word, with its title
        same(N.out("when MAY lim, Mr Koh Art Room, Lim may; 3 May\nLim; Lim\nMay 3", w), f"when {lim}, {koh} Room, {lim}; 3 {lim}; {lim} 3")

@t
def a_whole_name_is_coded_whatever_number_stands_before_it():
    N = a_names(students=[("K1", "Goh Jun"), ("K2", "Sun Yang"), ("K3", "June Lee")])
    for before in ("S3 EL P1 {}", "EL P2 {} 3A", "8.30 {}", "9.15 - 10.30 {}", "Room 3-01 {}", "S3 {}", "Group 2 {}", "1h 30 {}", "Mon 3 {} 8.00", "{} 3", "3 {} 4", "1) {}", "(2) {}", "3. {}", "4\t{}", "2027 {}", "3rd {}"):
        for n in ("Sun Yang", "June Lee", "Goh Jun", "Jun Goh", "YANG SUN"):
            for w in ("list", "app"): same(N.out(before.format(n), w), before.format("a student"))
    all_where(N, "Mon 3 Jun Goh 8.00; S3 EL P1 Sun Yang; 8.30 June Lee", "Mon 3 a student 8.00; S3 EL P1 a student; 8.30 a student")

@t
def whole_names_are_decided_first():
    """over the whole text, the whole names that cover the most words; nothing later undoes one"""
    N = names.Names(coded("LI", "MA"), people("Mdm May Lee Hoon", "Mdm May Wong"), kids(("S1", "Li Hao Yu"), ("S2", "Li Yang"), ("S3", "Ma Jia Le"), ("S4", "Ma Rui"), ("S5", "Sun Hao Yu"), ("S6", "Sun Yang")))
    all_where(N, "LI HAO YU\nLI YANG\nMA JIA LE\nMA RUI", "a student\na student\na student\na student")
    for sep in ("\n", "\t", " ", ", ", "   ", "; ", " | ", "\n\n", " - ", " and "):
        for x, y in itertools.permutations(("Sun Hao Yu", "Sun Yang", "Li Yang", "MA RUI", "May Wong"), 2):
            if sep in (", ", "; ") and "May" in x + y: continue
            want = lambda n: "T02" if "May" in n else "a student"
            all_where(N, f"{x}{sep}{y}", f"{want(x)}{sep}{want(y)}")
    all_where(N, "SUN YANG, SUN HAO YU", "a student, a student"); all_where(N, "May Lee Hoon\nMay Wong", "T01\nT02")
    M = a_names(); all_where(M, "May Lim, May 3; Art Koh, Art Room", f"{M.code(LIM)}, May 3; {M.code(KOH)}, Art Room")
    M = a_names(students=[("S1", "Ann Bo"), ("S2", "Cy Di"), ("S3", "Ann Bo Cy Di")]); all_where(M, "Ann Bo Cy Di", "a student")      # the fewest
    M = a_names(TAN, students=[("S1", "Tan Wei Ling Bo Ai"), ("S2", "Alicia Ng")]); same(M.out("Tan Wei Ling Bo: Ng, Alicia", "list"), "a student: a student")
    M = a_names("Ms Loh Ai", students=[("S1", "Sun Loh"), ("S2", "Kim Zain"), ("S3", "Kim Loh")]); same(M.out("8.30 SUN LOH\tKIM ZAIN", "typed"), "8.30 SUN T01\ta student")      # in typed words too
    M = a_names(TAN, students=[("BO TAN", "Cy Foo")]); all_where(M, "BO TAN WEI LING", "BO T01")
    M = a_names(students=[("S1", "Ann Bo"), ("S2", "Bo Cy Di")]); all_where(M, "Bo Ann Bo Cy Di", "a student a student")              # the most words: not Ann Bo twice
    M = a_names(students=[("S1", "Wee Suri"), ("S2", "Suri May"), ("S3", "Yeo Eng"), ("S4", "English Yeo")])
    for w in ("list", "app"): same(M.out("Wee, Suri May 3: English Yeo Eng 3A: Suri May", w), "a student May 3: English a student 3A: a student")      # of as many words, the ones only a name has
    M = a_names("Ms Tan Wei Ling", students=[("S1", "Wei Ling Ho"), ("S2", "Ho Min Jo Bo")]); all_where(M, "Wei Ling Ho Min Jo Bo", "T01 a student")      # not the first that fits
    M = a_names(TAN, students=[("S1", "Alicia Ng"), ("S2", "Ng Wei Jie"), ("S3", "Bo Tan")]); all_where(M, "Alicia Ng, Wei Jie; Ng, Alicia Tan, Bo", "a student, a student; a student a student")      # a comma gives way to what hides more
    all_where(a_names("Mdm Low Ming Lay", "Mr Ng Ming Lay", students=[("S1", "Low Jun")]), "Mon 3 Jun, Low Ming Lay, 8.00", "Mon 3 Jun, T01, 8.00")          # but not to part of a whole name

@t
def a_title_in_capitals():
    c = names.Names(a_pub(rooms=("Art Room", "Lim Studio")), people("Mdm Lim Bee Hoon"), []); all_where(c, "MDM LIM, PUT MDM LIM IN THE HALL", "T01, PUT T01 IN THE HALL")
    N = names.Names(coded("MA", "LI", subjects=("Art",)), people("Mdm Lim Bee Hoon", "Ms Ma Li Na", "Mr Li Jun Wei", "Mdm May Lim Hui", KOH), []); c = N.code
    all_where(N, "PUT MDM LIM BEE IN THE HALL, MR ART, MS MA", f"PUT {c('Mdm Lim Bee Hoon')} IN THE HALL, {c(KOH)}, {c('Ms Ma Li Na')}")
    all_where(N, "MDM LIM, MDM MAY LIM, MDM MAY", f"{c('Mdm Lim Bee Hoon')} or {c('Mdm May Lim Hui')}, {c('Mdm May Lim Hui')}, {c('Mdm May Lim Hui')}")
    all_where(N, "MR LI JUN", c("Mr Li Jun Wei"))
    all_where(N, "3A WILL MISS ART. MISS ENGLISH, 3B!", "3A WILL MISS ART. MISS ENGLISH, 3B!")                       # a subject is missed
    all_where(N, "MISS MAY, MISS LIM BEE, Miss Art, MISS KOH, MISS Art", f"{c('Mdm May Lim Hui')}, {c('Mdm Lim Bee Hoon')}, {c(KOH)}, {c(KOH)}, {c(KOH)}")
    all_where(a_names("MISS ART TAN", subjects=("Art",)), "MISS ART TAN, Miss Art Tan", "T01, T01")                  # as it is stored

@t
def a_unit_after_a_number_stays():
    N = a_names("Mr Jun Min", "Ms Tan Hui Min", "Ms Min Li Goh", students=[("K1", "Min Jun Tan"), ("K2", "Min Thu"), ("K3", "Hr Ong Bo Yi")]); hui, goh = N.code("Ms Tan Hui Min"), N.code("Ms Min Li Goh")
    all_where(N, "1h 50min\tTan Hui Min\tHall", f"1h 50min\t{hui}\tHall"); all_where(N, "90 min, Tan Hui Min", f"90 min, {hui}")
    all_where(N, "1h 50min (Tan Hui Min)", f"1h 50min ({hui})"); all_where(N, "90 min\tTan Hui Min", f"90 min\t{hui}"); all_where(N, "90 min Tan Hui Min", f"90 min {hui}")
    all_where(N, "take 90 min Jun Tan", "take 90 min a student"); all_where(N, "90 min Jun Tan\n90 MIN LI GOH", f"90 min a student\n90 MIN {goh}")        # the rest of a whole name of three
    for text in ("1h30min Thu", "1h 5 min Thu", "2 hours 5 min Thu", "2hours5min Thu", "90 min Thu 3 Oct", "90 min Jun 3", "90 Min Jun", "1h 30 min Thu", "46 Min Thu", "300 Min Thu", "045 Min Thu", "45 min\tThu 3 Oct", "30 hr\tOng", "Seat 14 Min Thu", "it is 45 Mins Thu",
                 "2 hours", "90 minutes Jun", "Jun 5min", "Jun 5 hours"): all_where(N, text, text)
    all_where(N, "1 Min Jun Tan", "1 a student"); all_where(N, "1 MIN JUN TAN\n2 Min Li Goh\n3 Tan Min Jun\n4\tMin Jun Tan\n5 Hr Ong Bo Yi\n45 min thu", f"1 a student\n2 {goh}\n3 a student\n4\ta student\n5 a student\n45 a student")
    all_where(N, "English\t14 Min Thu\t3A | 12 Min Thu   17 Min Thu", "English\t14 a student\t3A | 12 a student   17 a student")                # the number of a line, or of a cell
    for before in ("2027", "301", "0451", "1" * 5000): all_where(N, f"{before} Min Thu", f"{before} a student")       # a unit from 10 to 300
    all_where(N, "13 Min Tan Jun", "13 Min a student")                                                                # not in the stored order
    all_where(N, "Sec 3 Min Thu: 2) Min Thu: 3. Min Thu: S3 EL P1 Min Thu", "Sec 3 a student: 2) a student: 3. a student: S3 EL P1 a student")      # no length: a level, a line, a paper
    for before in ("8.30", "08:30", "3-01", "3A 4", "Seat 4", "Group 2", "Paper 4", "it is 4", "0"): all_where(N, f"{before} Min Thu", f"{before} a student")          # nor a time, a room, or less than ten
    all_where(N, "2hours30min\tTan Hui Min", f"2hours30min\t{hui}"); all_where(N, "Jun5 min Tan", "a student")        # the 5 is a footnote's
    N = a_names(students=[("K2", "Min Thu"), ("K3", "Hr Ong Bo Yi"), ("K4", "Mins Thu"), ("K5", "Min Jun Sun Goh")])
    for text in ("Paper: 14 min Thu 3 Oct", "Paper - 14 min Thu", "Sec 3 45 min Thu", "Seat 14 Mins Thu", "Seat 10 Min Thu", "90 min Jun Sun 8.00"): all_where(N, text, text)
    M = a_names(students=[("K1", "Min Jun Tan"), ("K2", "Tan Bo"), ("K3", "Min Wee Koh"), ("K4", "Koh Jun")]); all_where(M, "90 min Jun Tan Bo, 90 min Wee Koh Jun", "90 min Jun a student, 90 min a student Jun")
    for before in ("Seat 14,", "3-14", "8.14", "10:45", "Hour 5", "30 min 5", "Seat 9", "14", "3A-12", "3A/12", "4\u201112", "S3-14"): all_where(N, f"{before} Min Thu", f"{before} a student")
    for text in ("Paper 1 - 45 min Thu 3 Oct", "8.30 - 45 min Thu", "Paper 3: 45 min Thu", "Paper:45 min Thu"): all_where(N, text, text)
    P = a_pub(rooms=("201",)); P["model"]["classes"].append(dict(name="401", level="Sec 4", size=30, home="", parents=[])); M = names.Names(P, [], kids(("K2", "Min Thu")))
    all_where(M, "401 Min Thu, 201 Min Thu, 301 Min Thu", "401 a student, 201 a student, 301 a student")          # a class or a room that is a number
    all_where(N, "Seat 4 Mins Thu; Sec 3 Hr Ong Bo Yi; P1 Hr Ong Bo Yi", "Seat 4 a student; Sec 3 a student; P1 a student"); all_where(N, "1 Hr Ong Bo Yi\n0 Hr Ong Bo Yi", "1 a student\n0 Hr a student")

@t
def a_title_is_a_teachers():
    N = a_names(TAN, "Mdm Goh Siew Bee", students=[("S1", "Alicia Tan"), ("S2", "Grace Goh Hui"), ("S3", "May Tan"), ("S4", "Tan Wei Jie Bo")]); c, goh = N.code(TAN), N.code("Mdm Goh Siew Bee")
    all_where(N, "Tell Ms Tan, Alicia is away", f"Tell {c}, Alicia is away"); all_where(N, "Ms Tan (Alicia)", f"{c} (Alicia)"); all_where(N, "Ms Tan Alicia", f"{c} Alicia")
    all_where(N, "Ask Mdm Goh, Grace and Faith", f"Ask {goh}, Grace and Faith"); all_where(N, "Mdm Goh Grace Hui", f"{goh} a student")
    all_where(N, "Ms Tan Wei Jie Bo", f"{c} a student")                                                              # what is left is looked at on its own
    M = a_names("Mr Tan Boon Kiat", "Mdm Lee Siew", students=[("S1", "May Tan"), ("S2", "June Lee")])
    all_where(M, "S3 EL P1,Mr Tan,May 3,8.00", f"S3 EL P1,{M.code('Mr Tan Boon Kiat')},May 3,8.00"); all_where(M, "Mdm Lee June 3", f"{M.code('Mdm Lee Siew')} June 3")
    M = a_names("Ms Siti Hawa", students=[("S1", "Siti @ Rose"), ("S2", "Aminah @ Rose")]); all_where(M, "Ms Siti @ Rose, Ms Aminah @ Rose", "T01 @ Rose, Ms a student")
    all_where(N, "Miss Alicia Tan; Dr Grace Goh Hui", "Miss a student; Dr a student")                                # no teacher has the word after the title

@t
def a_titled_name_is_decided_before_anything():
    """the title and the longest run of words after it of one teacher's name, in its cell: nothing else takes a word of it"""
    N = a_names("Mr Low Zhi Siew", students=[("K1", "Low Zhi"), ("K2", "May Siew")])
    for sep in ("\t", ", ", " ", "\n", " | ", "   ", "; "):
        for f in (str, str.upper): all_where(N, f(f"S3 EL P1{sep}Mr Low Zhi Siew{sep}May 3{sep}8.00am"), f(f"S3 EL P1{sep}T01{sep}May 3{sep}8.00am"))
    all_where(N, "Mr Siew May 3, Mr Low Zhi, Mr Zhi", "T01 May 3, T01, T01")
    all_where(a_names("Mr Low Zhi Siew", "Mr Low Zhi", students=[("K1", "Alicia Siew")]), "Mr Low Zhi Siew, Alicia is away. Mr Low Zhi, Siew Alicia", "T02, Alicia is away. T01, a student")
    N = a_names("Ms Tan Wei Ling", students=[("K1", "Ling Jun")]); all_where(N, "S3 EL P1\tMs Wei Ling\tJun 3\t8.00; Ms Tan Ling\tJun 3", "S3 EL P1\tT01\tJun 3\t8.00; T01\tJun 3")
    all_where(a_names("Mrs Goh Lay Wei", students=[("K1", "May Wei")]), "Mrs Lay Wei | May 1", "T01 | May 1")
    all_where(a_names("Mdm Nicole Toh Xin Geok", "Ms Toh Xin"), "Mdm Toh Xin Geok, Ms Toh Xin, Mdm Toh Xin", "T01, T02, T01")
    all_where(a_names("Mdm Nicole Toh Xin Geok", students=[("K1", "Toh Xin")]), "Mdm Toh Xin Geok, Toh Xin", "T01, T01")
    N = a_names(LIM); apart(N, "Mdm Lim May 3, Mdm Lim\tMay 3, Mdm Lim, May 3, Mdm May\nLim", "T01 May 3, T01\tMay 3, T01, May 3, T01\nT01", "T01 3, T01\tMay 3, T01, May 3, T01\nLim")        # the same teacher's whole name is the same match, on its line and in its cell
    apart(a_names("Mdm Lim May Bo"), "Mdm Lim\tMay Bo, Mdm Lim\tMay 3", "T01\tT01, T01\tMay 3", "T01\tMay Bo, T01\tMay 3")                 # never into the next cell
    apart(a_names("Ms Goh Li Art"), "Ms Li, Art\tGoh", "T01, Art\tT01", "T01, Art\tGoh"); apart(a_names("Ms Goh Li Art"), "Ms Li, Art Goh", "T01, T01", "T01")        # across a comma, when what is after it is no match of its own
    all_where(a_names("Mrs Chng Grace Indra"), "Mrs Indra, Chng Grace Indra; Mrs Grace, Chng Indra; Mrs Grace, Chng\nIndra", "T01, T01; T01, T01; T01, T01")
    N = a_names("Dr Koh Art", "Ms Koh Bo", "Dr Kiran Goh", "Mrs Goh Li"); koh, goh, bo, li = (N.code(x) for x in ("Dr Koh Art", "Dr Kiran Goh", "Ms Koh Bo", "Mrs Goh Li"))
    apart(N, "Dr Koh Art 3A, Mrs Goh Kiran, Dr Goh\tKiran", f"{koh} 3A, {goh}, {goh}\t{goh}", f"{koh} 3A, {goh}, {goh}\tKiran"); all_where(N, "Ms Koh\tArt, Ms Koh, Art", f"{bo}\tArt, {bo}, Art")
    all_where(N, "Ms Koh Art 3A", f"{koh} 3A"); apart(N, "Mrs Goh\tKiran", f"{li}\t{goh}", f"{li}\tKiran")          # not another teacher's whole name
    all_where(a_names("Mrs Tan Jia", "Mr Tan Jia May", "Dr Quek Yi Xuan", "Ms May Quek"), "Mrs Tan Jia May 3, Dr Quek May 3", "T03 May 3, T01 May 3")
    N = a_names(("Ms Ho Siew Lan", "Ms Ho"), "Ms Ho Mei")
    all_where(N, "Ms Ho Siew Lan, Ms Ho Mei", "T02, T01")
    for w in ("typed", "app"): same(N.out("Ms Ho", w), "T02")                                                        # a short name as it is written
    same(N.out("Ms Ho", "list"), "T02")
    all_where(a_names("Ms Tan2", "Ms Tan"), "Ms Tan2, Ms Tan, MS TAN2", "T02, T01, T02")                             # a name as it is stored
    all_where(a_names("Tan @ Rose", "Ms Tan @ Rose"), "TAN @ ROSE, Ms Tan @ Rose, MS TAN @ ROSE", "T02, T01, T01")
    all_where(a_names("Ms Tan2 Bo", "Lim Bo", "Lim @ Rose", "Ms Lim @ Rose"), "Tan2 Bo, LIM @ ROSE", "T04, T01"); all_where(a_names("Ms Tan @ Rose", students=[("K1", "Tan @ Rose")]), "Tan @ Rose", "T01")
    all_where(a_names("Ho Mei (Mrs Wong)", "Mrs Wong"), "Ho Mei (Mrs Wong), HO-MEI (MRS WONG), Mrs Wong", "T01, T01, T02")
    all_where(a_names("Mr Dr Goh Bo", "Ms Goh Li"), "Mr. Dr. Goh, Dr Goh, Mr Goh, Ms Goh", "T01, T01, T01, T02")
    all_where(a_names("Mr Goh Bo", "Dr Goh Li"), "Mr Dr Goh", "T01 or T02"); all_where(a_names("Mdm Lim May Jun"), "Mdm Lim May\tJun 3", "T01\tJun 3"); apart(a_names(LIM), "Mdm May 3", "T01 3", "Mdm May 3")
    N = a_names("Ms Rose", "Ms Lim May"); apart(N, "Ms May 3, Ms Rose, Ms May", "T01 3, T02, T01", "Ms May 3, T02, T01")
    all_where(a_names(LIM), "Mdm may Lim, mdm may Lim comes", "T01, T01 comes")
    apart(a_names("Ms Tan Wei Ling"), "Ms Tan\tWei 3A", "T01\tT01 3A", "T01\tWei 3A")
    apart(a_names("Ms Lim May Bo Wee"), "3A\tLim May\tBo", "3A\tT01\tT01", "3A\tLim May\tBo")
    same(a_names("Ms Tan Bo May", "Mr Tan Li").out("Tan Bo May 3", "typed"), "T02 May 3")                            # whose the words that stay are

@t
def a_tie_is_for_the_name_in_one_cell_and_in_its_order():
    N = a_names("Mdm Lim May", "Mr Koh Art", students=[("K1", "Goh Jun")]); lim, koh = N.code("Mdm Lim May"), N.code("Mr Koh Art")
    for sep in ("\t", ", ", "\n", " | ", "   "):
        for w in WHERES: same(N.out(f"Mon 3 Jun{sep}Goh Jun{sep}3A", w), f"Mon 3 Jun{sep}a student{sep}3A")
        for w in ("list", "app"):
            same(N.out(f"Mon 3 May{sep}Lim May{sep}Hall", w), f"Mon 3 May{sep}{lim}{sep}Hall"); same(N.out(f"Sec 3 Art{sep}Koh Art{sep}Hall", w), f"Sec 3 Art{sep}{koh}{sep}Hall")
            same(N.out(f"Hall{sep}Lim May{sep}May 3", w), f"Hall{sep}{lim}{sep}May 3")
    for w in ("list", "app"): same(N.out("Mon 3 May Lim May Hall, Sec 3 Art Koh Art, Jun Goh Jun", w), f"Mon 3 May {lim} Hall, Sec 3 Art {koh}, Jun a student")          # on one line, the stored order
    for sep in ("\t", ", ", "\n", " | ", "   "): all_where(a_names(LIM), f"Mon 3 May{sep}Lim May{sep}Hall", f"Mon 3 May{sep}T01{sep}Hall")          # in one cell, before the stored order
    apart(a_names("Ms Li Bo", "Mr Bo Tan"), "Li Bo Tan, x", "T02 T01, x", "T02 Tan, x")                              # then the leftmost

@t
def a_part_that_holds_a_whole_name():
    N = a_names("Mdm Nicole Toh Xin Geok", students=[("K1", "Ryan Ng Ze Qi"), ("K2", "Ng Ze"), ("K3", "Toh Xin"), ("K4", "Goh Jun Wei Bo"), ("K5", "Goh Jun")]); toh = N.code("Mdm Nicole Toh Xin Geok")
    all_where(N, "Ng Ze Qi, Qi Ng Ze, Toh Xin Geok, Geok Toh Xin Nicole", f"a student, a student, {toh}, {toh}"); all_where(N, "Ng Ze, Ng\tZe", "a student, a student")
    for w in ("list", "app"):
        same(N.out("Ng Ze\tQi: Ng Ze, Qi", w), "a student\tQi: a student, Qi")                  # on one line and in one cell
        same(N.out("Goh Jun 3: Bo Goh Jun 3", w), "a student 3: Bo a student 3")                 # a date's month never joins a part
    all_where(a_names(students=[("K1", "Ng Ze Qi Bo"), ("K2", "Ze Qi"), ("K3", "Bo Cy Di")]), "Ng Ze Qi Bo Cy Di", "a student a student")        # the most words
    all_where(a_names("Mr Ryan Ng Ze Qi", "Ms Qi Bo", "Mr Low Zhi Siew"), "Ng Ze Qi Bo; Low, Zhi Siew", "T02 T03; T01")      # a part that only meets a whole name gives way
    all_where(a_names("Mr Xin Ng Ze Qi Bo", "Ms Ng Ze", "Ms Qi Bo"), "Ng Ze Qi Bo, Ng Ze, Qi Bo", "T01, T02, T03")           # the fewest names
    all_where(a_names("Mr Ryan Ng Ze Qi", "Ms Ng Ze", "Ms Ze Qi Ng"), "Ng Ze Qi", "T03")                             # a whole name before a part
    all_where(a_names("Mr Joel Ho Xin Boon", "Ms Ho Xin", students=[("K1", "Boon May"), ("K2", "Jun Joel"), ("K3", "Ng Joel")]), "Joel Ho Xin Boon May 3; Mon 3 Jun, Joel Ho Xin Boon; Ng Joel Ho Xin Boon", "T01 May 3; Mon 3 Jun, T01; a student T01")      # a date does not cut a whole name in two
    N = a_names("Ms May Tan Bo Li", "Mr Tan Bo"); all_where(N, "on 3 May Tan Bo is, Tan Bo Li", "on 3 May T01 is, T02"); apart(N, "May Tan Bo", "T02", "May T01")
    apart(a_names("Ms Tan Bo May Li Wee", "Mr Tan Bo"), "Tan Bo May3 Li, Tan Bo May 3", "T02, T01 May 3", "T01 May3 Li, T01 May 3")
    apart(a_names("Mr Ryan Ng Ze Art", "Ms Ng Ze"), "Ng Ze Art 3A", "T01 3A", "T02 Art 3A")

@t
def long_ids_are_found_anywhere():
    N = a_names(students=[("T0123456A", "Alicia Ng"), ("T0123456B", "Bo Yeo Li"), ("S101", "Cy Wee"), ("3A-001", "Di Ang"), ("A12345", "Ed Foo"), ("250012", "Fu Gan"), ("K12345", "Gi Heo"), ("K123456", "Hu Ivy"), ("9Z9Z9Z", "Ip Jo")])
    all_where(N, "BaoA12345Cai, x3A-001, K123456x, 9Z9Z9Z9Z, T0123456AS101, 250012, 9250012", "Bao a student Cai, x a student, a student x, a student 9Z, a student a student, a student, 9250012")
    all_where(N, "T0123456AAlicia Ng", "a student a student"); all_where(N, "T0123456ABo Yeo Li", "a student a student"); all_where(N, "Bo Yeo LiT0123456B", "a student a student")
    all_where(N, "xT0123456Ay, t0123456a/T0123456B, 1T0123456A2, T0123\u200b456A, \uff340123456A, 3a\u2011001, T0123456AT0123456B", "x a student y, a student/a student, 1 a student 2, a student, a student, a student, a student a student")
    all_where(N, "S1012, XS101, T0123456, T0123456C, A1234", "S1012, XS101, T0123456, T0123456C, A1234")              # the shorter ones as before

@t
def a_subjects_code_as_a_title():
    N = names.Names(coded("DR"), people(TAN, "Dr Lee Ming", KOH, LIM), kids(*KIDS)); c, lee = N.code(TAN), N.code("Dr Lee Ming")
    all_where(N, "S3 DR LEE, 3A DR Tan 3 May", f"S3 {lee}, 3A {c} 3 May")                                            # before a word only a teacher has
    all_where(N, "3A DR 3 May, DR May 3, DR Art Room, DR\t8.00", "3A DR 3 May, DR May 3, DR Art Room, DR\t8.00"); all_where(N, "Dr May and Dr Lee", f"{N.code(LIM)} and {lee}")
    for w in ("list", "app"): same(N.out("DR\tLee, DR\nTan", w), "DR\tLee, DR\nTan")
    M = names.Names(coded("Ms"), people(TAN, LIM), []); all_where(M, "Ms Tan, MS LIM, ms ling", f"{M.code(TAN)}, {M.code(LIM)}, {M.code(TAN)}")
    for w in ("list", "app"): same(M.out("Ms May, MS MAY", w), f"Ms May, {M.code(LIM)}")

@t
def a_student_is_never_named():
    N = a_names()
    for w in WHERES:
        got = N.out("A make-up for Alicia Ng, S101 and Ng Alicia", w)
        same(got, "A make-up for a student, a student and a student")
        same(N.out("Alicia Ng (S101) and Ng Alicia", w), "a student (a student) and a student")
        same(N.out("s101, ALICIA NG, wei jie", w), "a student, a student, a student")
        same(N.out("Miss Alicia Ng", w), "Miss a student")                         # a title is a teacher's
        same(N.out("S1012, XS101", w), "S1012, XS101")
        same(N.out("Alicia is away", w), "Alicia is away")                         # a first name alone is sent as typed

@t
def a_student_id_that_could_be_a_date_is_not_one():
    N = a_names(students=[("3", "Bee Teo"), ("2027", "Kai Sim"), ("10-05", "Jo Png"), ("3A", "Zed Yap"), ("25001", "Ria Das"), ("1023", "Uma Roy")])
    text = "3 May 2027, 2027-10-05, 3A"
    all_where(N, text, text)
    all_where(N, "25001 and student 1023", "a student and student a student")
    all_where(N, "Student No.: 1023; ID No: 1023; students 1023 and 1023; students 1023 and 12; students 12, 1023 & 3; pupil #1023; Student ID: 1023; student: 1023; student number 1023", "Student No.: a student; ID No: a student; students a student and a student; students a student and 12; students 12, a student & 3; pupil #a student; Student ID: a student; student: a student; student number a student")
    for text in ("student, 1023", "student. 1023", "Students: 1023/1023", "for 12 students and 1023", "students\t1023", "student\n1023", "student   1023", "student | 1023", "Student No.\n1023"): all_where(N, text, text)
    N = a_names(students=[(str(i), f"{'Ann Bo Cy Di'.split()[i % 4]} Z{chr(97 + i % 26)}{chr(97 + i // 26 % 26)}{chr(97 + i // 676)}") for i in range(1, 1101)])       # plain numbers, and ordinary lines
    for text in ("Sec 3 students. 12 May: English", "Student\t8.00am", "Sec 4 students\n1 h 30 min", "No. of students: 35", "Pupils: 120", "students 12 May", "student 8.00, student 8:30, students 8 am", "student 90 min, students 2 h", "35 students, 2 rooms", "students 12 Mon", "Sec 3 students | 35", "for students\n3 May"): all_where(N, text, text)
    all_where(N, "student 1023, 12 May; students 1023, 12 and 35; Student 35 is late; student 7", "student a student, 12 May; students a student, a student and a student; Student a student is late; student a student")
    all_where(N, "student #1023, student no. 1023, Student No 1023, ID: 1023, pupil number 1023", "student #a student, student no. a student, Student No a student, ID: a student, pupil number a student")
    N = a_names(students=[("12", "Zed Ong"), ("14", "Yan Poh"), ("15", "Xu Ma"), ("16", "Wu Di"), ("17", "Vi Yo")])
    for text in ("student Alicia and 12 rooms", "students 5 pm, students 12 PM, student 12am", "Student | No. 12", "Student\tNo. 12", "students: 12", "pupils: 12", "student 12.5", "student (12)", "or 12, and 12"): all_where(N, text, text)
    all_where(N, "student 12, Mon 3 Oct; student 12 | May; student 12: absent; pupils 12", "student a student, Mon 3 Oct; student a student | May; student a student: absent; pupils a student")
    all_where(N, "student nos 12 and 14, student numbers 12 or 14, IDs 12 and 14, IDs: 12", "student nos a student and a student, student numbers a student or a student, IDs a student and a student, IDs: a student")
    all_where(N, "Ask student 12. 14 others came; student 12: 14 marks; student 12:absent", "Ask student a student. 14 others came; student a student: 14 marks; student a student:absent")
    all_where(N, "students 12; 14 & 15 / 16 + 17, 12 - 14", "students a student; a student & a student / a student + a student, a student - 14"); all_where(N, "student 12\nand 14 rooms", "student a student\nand 14 rooms")
    all_where(a_names(students=[("Lab 3-08", "Jo Png"), ("3A-01", "Bo Yeo")]), "Lab 3-08, lab 3-08 and 3a-01", "Lab 3-08, lab 3-08 and a student")
    N = a_names(students=[("ZYAP", "Zed Yap"), ("MAY", "Uma Roy"), ("A", "Bo Yeo"), ("Wee Kim", "Wee Kim")])       # an ID with no digit: as it is written
    all_where(N, "ZYAP, zyap, MAY, May, A Wee Kim and wee kim", "a student, zyap, MAY, May, A a student and a student")
    N = names.Names(F.sample_pub(), [], F.sample_pub()["model"]["students"])
    for s in F.sample_pub()["model"]["students"]: all_where(N, f"{s['id']}, {s['name']}.", "a student, a student.")
    all_where(N, "3A, 3B and 3-01, 3A 10, 3A 30 and Student", "3A, 3B and 3-01, 3A 10, 3A 30 and Student")

@t
def a_class_a_period_and_an_unknown_name_are_left_alone():
    N = a_names()
    text = "3A, 4B, P3, Sec 3, Ms Unknown, Mr Nobody Here, Jane Doe, 12 students, 08:00 to 10:00, AM and PM, Teacher, a sir"
    all_where(N, text, text)

@t
def a_teacher_wins_over_a_student():
    N = a_names(students=[("S1", "Tan Wei Ling"), ("S2", "Wei Ling Ho"), ("S3", "Tan Wei Ling Faith")]); c = N.code(TAN)
    all_where(N, "Tan Wei Ling", c); all_where(N, "Wei Ling", c); all_where(N, "S1", "a student")
    all_where(N, "Wei Ling Ho and Tan Wei Ling Faith", "a student and a student")   # the longer one is the student's alone
    all_where(a_names("Ms Tan Wei", students=[("S1", "Tan Wei Ling Ho")]), "Tan Wei Ling", "a student")                 # a part of three that holds a whole name of two
    all_where(a_names(TAN, students=[("S1", "Wei Ling")]), "Wei Ling", "T01")       # part of a teacher's name, and a student's whole one

@t
def two_people_who_fit_the_same_words_go_as_both_codes():
    KIAT = "Mr Tan Boon Kiat"
    N = a_names((TAN, "TWL"), KIAT); her, his = N.code(TAN), N.code(KIAT)
    both = " or ".join(sorted((her, his)))
    all_where(N, "Mr Tan and Ms Tan", f"{his} and {her}")
    same(N.out("Ask Tan", "typed"), f"Ask {both}")
    all_where(N, "Mrs Tan", both)                                                  # no Mrs Tan: the chat asks which
    all_where(N, "Dr Tan Boon", his); all_where(N, "Mr Tan Wei Ling", her)         # the words fit one person
    same(N.out("Ask Boon", "typed"), f"Ask {his}")
    N = a_names("Ms Siti Aminah", "Ms Siti Aisyah")
    all_where(N, "Ms Siti", f"{N.code('Ms Siti Aisyah')} or {N.code('Ms Siti Aminah')}")
    all_where(N, "Ms Siti Aminah", N.code("Ms Siti Aminah"))
    N = a_names("Ms Lee Hui", "Ms Lee Hui Min")
    all_where(N, "Lee Hui, hui lee and Lee Min", "T01, T01 and T02")
    N = a_names("Ms Goh Ah (HOD)", "Mr Goh Ah (HOD)")
    all_where(N, "MS GOH AH (HOD) and goh ah (hod)", f"{N.code('Ms Goh Ah (HOD)')} and T01 or T02")
    for w in ("list", "app"): same(a_names("Ms Lin Lin Goh", TAN).out("Lin Lin, Wei Wei and Lin", w), "T01, Wei Wei and Lin")    # a word said twice is there twice
    # a name that is another name with more words: the whole name is the one meant
    N = a_names("Ms Lee Hui", "Ms Lee Hui Min", "Lee Hui")
    all_where(N, "Ms Lee Hui", N.code("Ms Lee Hui")); all_where(N, "Ms Lee Hui Min", N.code("Ms Lee Hui Min")); all_where(N, "Lee Hui and lee hui", f"{N.code('Lee Hui')} and {N.code('Lee Hui')}")
    N = a_names("Mr Koh", "Mr Koh Ah Huat", "Kamala", "Ms Kamala Devi")
    all_where(N, "mr koh and KAMALA", f"{N.code('Mr Koh')} and {N.code('Kamala')}")
    N = a_names("Ms Tan Wei-Ling", "Ms Tan Wei Ling", "Ms TAN Wei Ling")           # the same words: as it is stored
    for n in ("Ms Tan Wei-Ling", "Ms Tan Wei Ling", "Ms TAN Wei Ling"): all_where(N, n, N.code(n))

@t
def a_name_of_one_word():
    all_where(a_names("Ms Rose"), "a rose, Rose, ROSE", "a rose, T01, T01")
    N = a_names("Kamala", "Mr Koh", students=[("S1", "Kavin"), ("S2", "May")]); ka, ko = N.code("Kamala"), N.code("Mr Koh")
    all_where(N, "Kamala, KAMALA and Mr Koh", f"{ka}, {ka} and {ko}")              # the whole stored name, in every text
    all_where(N, "Koh and Kavin", f"{ko} and a student")
    all_where(N, "kamala, koh, kavin, May", "kamala, koh, kavin, May")             # not in small letters, and never a month
    N = a_names("Relief1", "Ms Tan2", "Relief Teacher 3", "Staff 3A")
    all_where(N, "Relief1, Ms Tan2, Relief Teacher 3 and Staff 3A", ", ".join(N.code(x) for x in ("Relief1", "Ms Tan2", "Relief Teacher 3")) + f" and {N.code('Staff 3A')}")
    all_where(N, "3A, 3 teachers, staff of 3A", "3A, 3 teachers, staff of 3A")
    N = a_names("Mr Koh", "Ms Koh Li Ting")
    all_where(N, "Mr Koh", N.code("Mr Koh")); all_where(N, "Ms Koh", N.code("Ms Koh Li Ting"))
    all_where(N, "Koh", f"{N.code('Mr Koh')} or {N.code('Ms Koh Li Ting')}")

@t
def titles_with_stops_in_any_case_and_the_ones_used_here():
    N = a_names(TAN, "Ms Siti Aminah binte Yusof", RIZAL, "Grace Lee", "Mr Koh Ah Huat")
    c = N.code(TAN)
    for text in ("Ms. Tan", "Ms.Tan", "ms tan", "MS TAN", "Ms  Tan", "Ms\u00a0Tan", "Miss Tan", "miss tan", "Mdm. Tan Wei Ling", "(Ms) Tan", "Dr Ling"):
        all_where(N, f"see {text} now", f"see {c} now")
    all_where(N, "Madam Tan Wei Ling", c); all_where(N, "madam tan and MADAM. Ling", f"{c} and {c}")
    all_where(a_names(TAN, "Mdm Tan Ai"), "Madam Tan and Mdm Tan", "T01 and T01")
    all_where(a_names(TAN, "Mr Tan Boon Kiat"), "Mister Tan, mister tan and Mister. Boon", "T01, T01 and T01"); all_where(N, "Mister Koh", N.code("Mr Koh Ah Huat"))
    all_where(N, "Cikgu Siti", N.code("Ms Siti Aminah binte Yusof")); all_where(N, "Encik Ahmad", N.code(RIZAL))
    all_where(N, "Puan Aminah, Ustazah Siti, Ustaz Rizal, Prof. Koh and Professor Koh",
              ", ".join([N.code("Ms Siti Aminah binte Yusof")] * 2) + f", {N.code(RIZAL)}, " + " and ".join([N.code("Mr Koh Ah Huat")] * 2))
    all_where(N, "Teacher Grace and teacher Grace", f"{N.code('Grace Lee')} and {N.code('Grace Lee')}")
    all_where(N, "Sir Koh", N.code("Mr Koh Ah Huat"))
    all_where(N, "Teacher\nGrace Lee, Teacher\tGrace Lee", f"Teacher\n{N.code('Grace Lee')}, Teacher\t{N.code('Grace Lee')}")      # the head of a column
    for text in ("teacher grace", "sir koh", "every teacher", "Teacher Alicia", "Dear Sir or Madam", "the teacher, Grace", "the professor"):
        same(N.out(text, "list"), text)
    for text in ("teacher grace", "sir koh", "Teacher Alicia", "Dear Sir or Madam"): same(N.out(text, "typed"), text)
    all_where(a_names(TAN, students=[("S1", "Grace Ho")]), "Teacher Grace", "Teacher Grace")       # Grace is not a teacher
    all_where(N, "the teacher Ms Tan and the teacher (Grace Lee)", f"the teacher {c} and the teacher ({N.code('Grace Lee')})")
    all_where(a_names(), "Mr ART", "T03")
    all_where(a_names(), "the teacher Alicia Ng. They miss Alicia Ng.", "the teacher a student. They miss a student.")
    all_where(a_names(students=[("S1", "Siti Aminah @ Rose")]), "the teacher Siti Aminah @ Rose, Siti Aminah", "the teacher a student, a student")
    same(a_names(students=[("S1", "Siti Aminah @ Rose")]).out("Siti Aminah: Rose", "list"), "a student: Rose")
    all_where(a_names("Teacher A"), "Teacher A, Ms a student, Miss a lesson", "T01, Ms a student, Miss a lesson")
    assert set(HONORIFICS) < set(names.TITLES) and {"madam", "mister", "cikgu", "encik", "puan", "ustaz", "ustazah", "sir", "teacher", "prof", "professor"} < set(names.TITLES)
    for h in HONORIFICS: all_where(N, f"{h} ling, {h.upper()}. LING", f"{c}, {c}")

@t
def names_in_every_kind_of_text():
    N = a_names(TAN, RIZAL, "Ms Nur'Aisyah Salleh", "Mr Kumar s/o Raman", "Ms Siti binte Ahmad", "Ms Jean-Marie Png", "Tan Ah Kow (Mrs Teo)", "Mr Teo Wee"); c = N.code(TAN)
    for before, after in (("", ""), ("(", ")"), ("[", "]"), ('"', '"'), ("- ", "\n"), ("\t", "\t"), ("x:", ";"), ("1. ", "."), ("3A/", "/3B"), ("**", "**"), ("", "'s"), ("", "\u2019s"), ("<b>", "</b>"), ("a, ", ", b"), ("\u201c", "\u201d"), ("Mon ", " 3")):
        all_where(N, f"{before}Tan Wei Ling{after}", f"{before}{c}{after}")
        all_where(N, f"{before}Ms Tan{after}", f"{before}{c}{after}")
    all_where(N, "Tan Wei\nLing, Tan  Wei   Ling, Tan\tWei Ling, Tan Wei-Ling, Wei-Ling, Tan Wei-\nLing", f"{c}, {c}, {c}, {c}, {c}, {c}")
    all_where(N, 'Ms "Tan" and Ms *Ling* (Ms (Tan))', f'{c} and {c} ({c})')
    same(N.out("Wei - Ling. Wei: Ling - Wei / Ling + Wei & Ling", "list"), "Wei - Ling. Wei: Ling - Wei / Ling + Wei & Ling")       # not side by side
    all_where(N, "tan.wei.ling@example.org, tan_wei_ling@example.org, Tan_Wei_Ling.docx", f"{c}@example.org, {c}@example.org, {c}.docx")
    aisyah, kumar, siti, jean, teo = (N.code(x) for x in ("Ms Nur'Aisyah Salleh", "Mr Kumar s/o Raman", "Ms Siti binte Ahmad", "Ms Jean-Marie Png", "Tan Ah Kow (Mrs Teo)"))
    all_where(N, "Nur'Aisyah, Nur\u2019Aisyah, Nur Aisyah Salleh, Ms Aisyah", f"{aisyah}, {aisyah}, {aisyah}, {aisyah}")
    all_where(N, "Kumar s/o Raman, Mr Kumar S/O Raman, Mr Raman, Raman Kumar, s/o Raman, Kumar S/O", ", ".join([kumar] * 6))
    all_where(N, "Jean-Marie, Ms Jean Marie, Marie Png", f"{jean}, {jean}, {jean}")
    all_where(N, "Siti binte Ahmad, Ms Siti, Ms Ahmad, Ahmad Siti", f"{siti}, {siti}, {siti}, {siti}")
    same(N.out("Dear Mrs, or Mr", "typed"), "Dear Mrs, or Mr")
    all_where(N, "Tan Ah Kow (Mrs Teo), Mrs Teo, Tan Ah Kow", f"{teo}, {teo}, {teo}")
    same(N.out("Ask Ahmad, Siti and Rizal", "typed"), f"Ask {N.code(RIZAL)} or {siti}, {siti} and {N.code(RIZAL)}")
    N = a_names("Ms Relief @ One", "Mr Relief @ One", "Art / Music", "Mr Aziz Jun", "Ms Aziz Hana Bao", subjects=("Music",))
    all_where(N, "MR RELIEF @ ONE, Art / Music", f"{N.code('Mr Relief @ One')}, Art / Music")
    for w in ("list", "app"): same(N.out("Jun Aziz Hana", w), f"{N.code('Mr Aziz Jun')} Hana")            # a whole name before a longer part of one
    all_where(N, "bin and binte, s/o and d/o", "bin and binte, s/o and d/o")       # what joins a name is not a name
    same(N.out("And of The Bin", "typed"), "And of The Bin")
    N = a_names("Nora and Tan", "Ms Hope of Glory")
    same(N.out("Hope and Nora of 3A. And so on.", "typed"), f"{N.code('Ms Hope of Glory')} and {N.code('Nora and Tan')} of 3A. And so on.")
    all_where(N, "Nora and Tan", N.code("Nora and Tan")); all_where(N, "3A and 3B of 2027", "3A and 3B of 2027")

@t
def the_same_letters_in_another_form():
    N = a_names(TAN, "Ms Ren\u00e9e Tho\u00e9", "Mr Rafiq Salim"); c, r = N.code(TAN), N.code("Ms Ren\u00e9e Tho\u00e9")
    for text in ("Rene\u0301e Thoe\u0301", "Renee Thoe", "REN\u00c9E THO\u00c9"): all_where(N, text, r)
    all_where(N, "\uff34\uff41\uff4e Wei Ling", c); all_where(N, "T\u00adan W\u200bei\u200b Ling", c)
    all_where(N, "Ra\ufb01q Salim", N.code("Mr Rafiq Salim")); all_where(N, "Tan\u2009Wei\u3000Ling", c)

@t
def a_comma_joins_the_words_of_one_name():
    N = a_names(TAN, "Ms Grace Lim", "Lee, Hui Min", "Mr Koh Ah Huat", students=[("S1", "Alicia Ng"), ("S2", "Ng Wei Jie"), ("S3", "Lim Tan"), ("S4", "Tan Alicia")]); c, g = N.code(TAN), N.code("Ms Grace Lim")
    all_where(N, "Ng, Alicia; Alicia, Ng; ng ,alicia; Ng, Wei Jie; Wei Jie, Ng; JIE, wei", "; ".join(["a student"] * 6))
    all_where(N, "Alicia;Ng", "a student"); all_where(N, "| Alicia | Ng |", "| a student |"); all_where(N, "|Alicia|Ng|\n|Ng|Alicia|", "|a student|\n|a student|")      # a semicolon, and the cells of a row
    for w in ("list", "app"): same(N.out("| Ms | Tan |, 3 May | Wei, Ms|Tan", w), "| Ms | Tan |, 3 May | Wei, Ms|Tan")
    all_where(N, "Ng\u3001Alicia; Ng\uff0c Alicia; Ng,\nAlicia; Ng ,\tAlicia", "; ".join(["a student"] * 4))
    all_where(N, "Lim, Grace; Grace, Lim; Tan, Wei Ling; Wei Ling, Tan; Lee, Hui Min", f"{g}; {g}; {c}; {c}; {N.code('Lee, Hui Min')}")
    all_where(N, "Ms Wei Ling, Tan Wei Ling", f"{c}, {c}")                          # a name on each side
    for w in ("list", "app"): same(N.out("Wei, Ling, Tan", w), f"{c}, Tan")         # one comma in a match
    same(N.out("Ask Tan, Koh and Grace", "typed"), f"Ask {c}, {N.code('Mr Koh Ah Huat')} and {g}")
    same(N.out("Ask Koh, Lim, Tan", "typed"), f"Ask {N.code('Mr Koh Ah Huat')}, {g}, {c}")        # each a teacher of their own, though Lim Tan is a student
    all_where(N, "Tan, Alicia", "a student")
    for w in ("list", "app"): same(N.out("Ms Tan, Ling and Koh", w), f"{c}, Ling and Koh")                                  # one word is no match of its own in a list
    N = a_names("Ms Chng Jun Priya Ravi", "Ms Neo Noor", "Mr Neo Noor Qing Ai", "Ms Toh Dewi Jun Suri"); p = N.code("Ms Chng Jun Priya Ravi")
    for w in ("list", "app"): same(N.out("Chng Jun, Priya Ravi; Jun, Chng Priya Ravi; Dewi\tJun,Toh suri", w), f"{p}; {p}; {N.code('Ms Toh Dewi Jun Suri')}")      # not a match on each side
    same(N.out("1DEWI\tJun,Toh suri", "typed"), f"1 {N.code('Ms Toh Dewi Jun Suri')}")
    M = a_names("Ms Ravi Lee", students=[("S1", "Toh Dewi Jun Suri Ravi")])
    for text in ("Dewi Toh\tJun suri, Ravi", "Toh Dewi, Ravi\tJun suri"): assert not {"dewi", "toh", "suri", "ravi"} & set(re.findall("[a-z]+", M.out(text, "typed").lower()))        # nothing is left on either side
    assert "qing" not in N.out("Noor, Neo qing", "typed"), N.out("Noor, Neo qing", "typed")                          # the match after the comma goes further
    all_where(N, "English, Mon 3 May, 08:00, Sec 3, 3A", "English, Mon 3 May, 08:00, Sec 3, 3A")

@t
def a_digit_or_a_mark_glued_to_a_name():
    N = a_names(TAN, "Mr T Kumar", ("Ms Wa Pek", "WA"), "Ms Tan2", rooms=("Art Room", "T02", "5Z Lab")); c = N.code(TAN)
    all_where(N, "Alicia Ng\u00b9, 1Alicia Ng, S101Alicia Ng, S101\u00b9, Alicia\u00b9 Ng\u00b2, Alicia Ng7, Alicia1 Ng",
              "a student \u00b9, 1 a student, a student a student, a student \u00b9, a student \u00b2, a student 7, a student")
    all_where(N, "Alicia 2Ng, 1Alicia 2Ng3, Alicia1234 Ng", "a student, 1 a student 3, a student")
    all_where(a_names(LIM, students=[("S1", "Goh Jun Wei")]), "Goh 3Jun 8.00, Wei3 May", "Goh 3Jun 8.00, Wei3 May")             # but a date is a date
    all_where(N, "Ms Wei Ling\u00b2, Tan Wei Ling\u00b9, Tan Wei Ling3, \u00b9Tan Wei Ling, MS LING4, Tan Wei Ling\u2020", f"{c} \u00b2, {c} \u00b9, {c} 3, \u00b9 {c}, {c} 4, {c}\u2020")
    all_where(N, "Ms Tan2 and Alicia Ng\u00aa, \u2460Alicia Ng", f"{N.code('Ms Tan2')} and a student \u00aa, \u2460 a student")
    all_where(N, "3A, T02, LT1, 5Z, P3, WA2, WA1 3A, T01 and T09", "3A, T02, LT1, 5Z, P3, WA2, WA1 3A, T01 and T09")       # classes, rooms and papers are whole
    M = a_names(TAN, students=[("3A-07", "Bo Yeo"), ("25001", "Cy Wee Li"), ("S101", "Alicia Ng")])
    all_where(M, "Tan Wei Ling3A-07, Bo Yeo25001, 3A-07Bo Yeo, Alicia NgS101, S101S101, A25001, X3A-07, XS101", "T01 a student, a student a student, a student a student, a student a student, a student a student, A25001, X3A-07, XS101")
    same(N.out("Tan Wei3 and Pek3. WA3", "typed"), f"{c} 3 and {N.code('Ms Wa Pek')} 3. WA3")           # a name with a digit; capitals with a digit are a paper
    for w in ("list", "app"): same(N.out("Alicia Ng\u24d0, Mr T09, T09 Kumar, Alicia: 2Ng: 1Alicia: Ng", w), "a student\u24d0, Mr T09, T09 Kumar, Alicia: 2Ng: 1Alicia: Ng")
    M = a_names("Mr Art Koh 1", "Ms June Lee", students=[("S101A", "Bo Yeo"), ("G3", "Di Teo"), ("S1", "Eng Gita Jun Koh")], subjects=("Music G3",))
    for w in ("list", "app"): same(M.out("Sec 3 Art Koh, Mr Art Koh 1, S101A, S101A5, G3, gita \t Koh \t Jun\x01eng3", w), f"Sec 3 Art Koh, {M.code('Mr Art Koh 1')}, a student, S101A5, G3, a student 3")
    same(N.out("Wa, WA and Ms Wa", "typed"), ", ".join([N.code("Ms Wa Pek")]) + f", {N.code('Ms Wa Pek')} and {N.code('Ms Wa Pek')}")
    all_where(N, "Mr T, Mr T02", f"{N.code('Mr T Kumar')}, Mr T02")
    for w in WHERES: same(N.back(N.out("Ms Wei Ling2 and 1Tan Wei Ling", w)), f"{TAN} 2 and 1 {TAN}")                      # a code is never run into a digit

@t
def hidden_characters_dashes_and_wide_forms():
    N = a_names(TAN, students=[("S101", "Alicia Ng"), ("3A-07", "Bo Yeo Li"), ("S-1\u20132", "Cy Wee"), ("AB-9", "Di Teo")]); c = N.code(TAN)
    for i in ("3A-07", "3A\u201107", "3A\u201307", "3A\u201407", "3A\u221207", "3A\uff0d07", "3A\u200b-07", "3A-\u00ad07", "\uff13\uff21-07", "3a-0\u20607", "\uff33101", "S1\u200b01", "s\u00ad101", "S\x00101", "S-1-2", "s\u20101\u20132", "A\u200bB-9", "ab\u00ad-\u200b9"):
        all_where(N, f"for {i}, then", "for a student, then")
    for n in ("Alicia\u200bNg", "Ali\u200bcia Ng", "Ali\u200bcia\u200bNg", "Alicia\u200e Ng", "\u202aAlicia\u202c Ng", "Alicia \u2066Ng\u2069", "Alicia\x01Ng", "A\x01licia Ng", "Ng\u2060Alicia", "Alicia\u3164Ng", "Alicia\ufe0f Ng",
              "Alicia\u034f Ng", "Alicia\ufeffNg", "\uff21\uff4c\uff49\uff43\uff49\uff41 \uff2e\uff47", "Alicia\u2011Ng", "Alicia\u2013Ng", "A\u0301licia N\u0327g", "Ng\uff0cAlicia", "N\u200bg, Alicia"):
        for w in WHERES:
            got = N.out(f"see {n} now", w); assert "a student" in got and not re.search("[A-Za-z]", got.replace("see", "").replace("a student", "").replace("now", "")), (n, w, got)
    for n in ("Ms\u200bTan", "Ms\u200b Tan", "T\u200ban W\u200bei Ling", "Tan\u200bWei\u200bLing", "Tan\u200bWei Ling", "\uff2d\uff53 \uff34\uff41\uff4e", "Ta\x7fn Wei Ling", "Tan\u2013Wei\u2013Ling", "Wei\u00adLi\u200bng", "Ms Ta\x02n"):
        all_where(N, f"see {n}, now", f"see {c}, now")
    N = a_names("Ms Sng Ai Li", "Ms Lian Koh", students=[("S1", "Ng S Mei Jun"), ("S2", "Heng Li An"), ("S3", "See Alicia Ong")])       # a word that can be read as two
    all_where(N, "S\x01N\u200eg \t Jun   MEI; Li\u200bAn, Heng; See\u200bAlicia", "a student; a student; a student")
    all_where(N, "Xyz\u200bHeng Li An", "Xyz\u200ba student")
    many = "x\u200b " * 120                                                           # a long text is read both ways in one order only
    for w in ("list", "app"): same(N.out(many + "S\x01N\u200eg \t Jun   MEI; Heng\u200bLi An; Xyz\u200bHeng Li; T\u00ada", w), many + "a student; a student; Xyz\u200ba student; T\u00ada")
    M = a_names("Ng June", "Mr A Rahman", "Mr T Kumar", students=[("S1", "Sng June"), ("S2", "May The Yap")])
    all_where(M, "S\u200bNg June", "a student"); same(M._left("T01, a student at the school, may\u200b P3, 3A")[0], 0); same(M._left("Kumar\u200bJune and Ng")[0], 4)
    M = a_names(TAN, "Mr T Kumar", "Ms Li An", "Ms Sng Ai", students=[("S1", "Ng S Mei")])
    same(M.out("T\u200ban; see S\x01Ng Mei", "typed"), f"{M.code(TAN)}; see a student")
    for w in ("list", "app"):
        same(a_names("Mdm Sng Art", students=[("S1", "Ng S")]).out("S\x01NG ART - 3A", w), "T01 - 3A")
        same(a_names("Mr A Heng", students=[("S1", "May Eng Cai Ah")]).out("a\u00adh\u200beng | Cai", w), "a student")
        same(a_names("Mdm Sng May S Ng").out("Sng\r\nS\u200bNG\x01May", w), "T01")
    all_where(a_names("Ms Sng Xin Ai", students=[("S1", "Ng S Art Xin")]), "S\x01Ng-Xin Art", "a student")
    all_where(a_names(TAN, "Mr T Kumar", "Ms Li An"), "T\u200ban Wei Ling, Wei T\u200ban", "T03, T03")
    for w in ("list", "app"): same(a_names("Ng Li Ah S", students=[("S1", "Sng Li")]).out("Li (S\x01Ng\" Ah, L\u200bi Sng", w), "T01, a student")
    for text in ("Caf\u00e9 \u2013 3 May \u00bd \uff21\uff22", "a\u200bb \u2014 \u2460 x\u00b2", "\u200b\u200e\u00ad", "\u0301\u0302", "Sec\u200b 3 \u2013 English"): all_where(N, text, text)       # and nothing else is changed

@t
def a_unit_after_a_number_is_not_a_name():
    N = a_names("Mr Jun Min", "Ms Min An", "Mr Hr Goh", "Ms Sec Mins")
    for text in ("90 min Jun 3", "90 Min Jun 3", "1 h 30 min an extra", "2 hrs, 45mins, 30 sec, 1h30min, 1 hr", "30-min paper, 90 MIN"): all_where(N, text, text)
    for w in ("list", "app"): same(N.out("Jun 5min: Jun 50 min, Jun An 90min paper", w), "Jun 5min: Jun 50 min, Jun An 90min paper")
    all_where(N, "Mr Min An, Min Jun and Ms An", f"{N.code('Ms Min An')}, {N.code('Mr Jun Min')} and {N.code('Ms Min An')}")
    M = a_names(("Mr Ming Yap", "MIN"), "Min @ Li", "Min Jo @ Li")
    same(M.out("90 MIN, MIN is free", "app"), f"90 MIN, {M.code('Mr Ming Yap')} is free")
    for w in ("list", "app"): same(M.out("90 Min @ Li: Min @ Li", w), f"90 Min @ Li: {M.code('Min @ Li')}")

@t
def what_is_not_a_title():
    N = names.Names(coded("DR", subjects=("Art",)), people(TAN, "Dr Lee Ming", KOH, LIM), kids(*KIDS)); c, lee = N.code(TAN), N.code("Dr Lee Ming")
    all_where(N, "Dr Lee, Dr. Ming and DR LEE MING", f"{lee}, {lee} and {lee}")
    all_where(N, "3A WILL MISS ART", "3A WILL MISS ART")
    all_where(N, "MISS TAN, Miss May and MR ART KOH", f"{c}, {N.code(LIM)} and {N.code(KOH)}")
    for text in ("Ms\tTan", "Ms   Tan", "Ms\nTan", "Ms\r\nTan"):                             # another cell or line
        same(N.out(text, "list"), text); same(N.out(text, "typed"), text.replace("Tan", c))
    all_where(N, "Ms Tan\n3A; Ms Wei\t3 May", f"{c}\n3A; {c}\t3 May")
    same(N.out("Ms Tan\nWei went", "list"), f"{c}\nWei went")
    all_where(N, "Ms\tTan Wei Ling, Ms Tan\tWei Ling", f"Ms\t{c}, {c}\t{c}")                # but a whole name is a name, and a titled one stays in its cell

@t
def marks_round_the_words_of_a_name():
    N = a_names(); c = N.code(TAN)
    all_where(N, "(Alicia) Ng, **Alicia** Ng, Alicia (Ng), \"Alicia\" Ng, [Alicia] [Ng], Alicia 'Ng', *Alicia Ng*, \u201cAlicia\u201d Ng", ", ".join(["a student"] * 4 + ["[a student]", "a student", "*a student*", "a student"]))
    all_where(N, "(Tan) Wei Ling, Ms (Tan) Wei Ling, Wei (Ling)", f"{c}, {c}, {c}"); apart(N, "Ms (Wei) Ling", f"{c} {c}", f"{c} Ling")        # a titled run stops at a bracket
    all_where(N, "Room (Art), English (3A), (May) 3", "Room (Art), English (3A), (May) 3")

@t
def small_words_and_times_are_not_people():
    N = a_names("Ms Do Thi An", ("Mr Ang Min", "AM"), "Mr Will Tay", ("Ms On Go", "On"), ("Mr S Kumar", "S"), "Mr A Rahman", students=[("S1", "Go Kah On")])
    text = "3A will do an extra paper and go on to 3B by 8 am"
    all_where(N, text, text)
    all_where(N, "from 8.00 AM to 9 AM", "from 8.00 AM to 9 AM")
    same(N.out("AM is free", "app"), f"{N.code('Mr Ang Min')} is free")
    same(N.out("Mr Tay will be away and mr tay will go", "typed"), f"{N.code('Mr Will Tay')} will be away and {N.code('Mr Will Tay')} will go")
    same(N.out("On Mon, S is on", "app"), "On Mon, S is on")                       # a short name that is a small word or one letter
    same(N.out("Ask Kumar a question", "typed"), f"Ask {N.code('Mr S Kumar')} a question"); same(N.out("KUMAR'S", "typed"), f"{N.code('Mr S Kumar')}'S")
    same(a_names(LIM, students=[("S1", "Tan Will An")]).out("Tan will be away, Tan Will", "list"), "Tan will be away, a student")
    all_where(a_names("Ms May An"), "May an, on May an extra", "T01, on T01 extra")
    for w in ("list", "app"): same(a_names("Ms Lim An Bo Wee").out("an lim Bo", w), "T01")
    N2 = a_names("Ms Li An"); same(N2.out("An\nLi", "typed"), "T01"); apart(N2, "Ms Li\nAn", "T01\nT01", "T01\nAn")
    same(N.out("A paper is on Mon", "typed"), "A paper is on Mon")                 # one letter alone is not a name
    all_where(N, "Mr S and Mr Kumar's", f"{N.code('Mr S Kumar')} and {N.code('Mr S Kumar')}'s")
    all_where(N, "S. Kumar, S Kumar, Mr. S. Kumar", ", ".join([N.code("Mr S Kumar")] * 3))

@t
def codes_are_in_order_of_the_names_and_never_a_word_of_the_timetable():
    N = a_names(rooms=("Art Room", "T02"))
    same([N.code(n) for n in (LIM, RIZAL, KOH, TAN)], ["T01", "T03", "T04", "T05"])
    same(N.known_codes(), frozenset({"T01", "T03", "T04", "T05"}))
    all_where(N, "Room T02 and Mr Koh", "Room T02 and T04")
    same(N.back("T02 is a room, T04 is not"), "T02 is a room, Mr Art Koh is not")
    raises(KeyError, lambda: N.code("Nobody")); raises(KeyError, lambda: N.code(""))
    pub = a_pub(); pub["model"]["lessons"][0]["group"] = "T01"; pub["model"]["setup"]["subjects"] = [dict(subject="Drama", code="T04")]
    N = names.Names(pub, people((TAN, "T03"), RIZAL), kids(("T02", "Bee Teo")))     # a group, a setup code, a short name, an ID
    same([N.code(RIZAL), N.code(TAN)], ["T05", "T06"])
    many = people(*[f"Ms Aaa{chr(97 + i // 26)}{chr(97 + i % 26)} Bbb" for i in range(120)])
    N = names.Names(None, list(reversed(many)), [])
    same([N.code(p["name"]) for p in many], [f"T{i:02d}" for i in range(1, 121)])
    same(N.back("T99, T100 and T1000"), f"{many[98]['name']}, {many[99]['name']} and T1000")

@t
def what_is_protected():
    pub = a_pub(subjects=("Design & Technology",))
    m = pub["model"]; m["levels"].append("Sec 9 Quill"); m["setup"]["subjects"] = [dict(subject="Music G3", code="MU")]; m["subjects"] = {"English": dict(short="EL", dept="LANG")}
    got = names.protected(pub)
    assert isinstance(got, frozenset) and all(w == w.casefold() for w in got)
    for w in ("monday", "mon", "sunday", "sun", "may", "september", "sep", "sec", "3", "3a", "4a", "english", "quill", "design", "technology", "music", "g3", "mu", "el", "art", "room", "lab", "hall", "lt1", "08"):
        assert w in got, w
    for w in ("tan", "rahman", "aisha", "lim", "rizal", "mr", "lang"): assert w not in got, w
    pub = a_pub(rooms=("Caf\u00e9",), subjects=("Mathematics",)); pub["model"]["classes"].append(dict(name="9Q", level="Sec 9", size=1, home="Nook", parents=[]))
    assert {"caf\u00e9", "cafe", "math", "9q", "nook"} < names.protected(pub)
    bare = names.protected(None)
    assert bare == names.protected({}) and {"mon", "monday", "may", "december", "dec"} < bare and "english" not in bare
    assert len(bare) == 7 * 2 + 12 * 2 - 1, "May is its own three letters"
    pub = a_pub(rooms=("Mdm Lim Studio",))                                         # a room with a person's name in it
    assert "lim" in names.protected(pub) and "mdm" not in names.protected(pub)
    N = names.Names(pub, people(LIM), [])
    all_where(N, "Mdm Lim", N.code(LIM)); same(N.out("Lim Studio", "typed"), "Lim Studio")

@t
def the_school_is_never_named():
    all_where(a_names(), "the\nSample School, the | Sample School", "the school, the | the school"); all_where(a_names(school="Sir Sample Secondary"), "at Sir Sample Secondary", "at the school")
    N = a_names(school="CTSS Sample School")
    all_where(N, "CTSS Sample School timetable", "the school timetable"); all_where(N, "at the CTSS  SAMPLE\nschool's hall", "at the school's hall")
    assert "the school" in a_names().out("CTSS Sample School timetable", "app")
    all_where(a_names(school="CTSS"), "ctss and CTSS exam, CTSSX", "the school and the school exam, CTSSX")
    all_where(a_names(school="St. Mary's"), "St. Mary's", "the school")
    for s in ("ABC", "", "School", "  "): all_where(a_names(school=s), "ABC school day", "ABC school day")
    pub = a_pub(); pub["meta"]["school"] = "Alpha Beta"; pub["model"]["school"]["name"] = "Gamma Delta"
    all_where(names.Names(pub, [], []), "Alpha Beta, Gamma Delta", "the school, the school")

@t
def codes_become_names_again():
    N = a_names(); c = N.code(TAN)
    for n in (TAN, RIZAL, LIM, KOH):
        for w in WHERES: same(N.back(N.out(f"{n} is on duty, as {n}", w)), f"{n} is on duty, as {n}"); same(N.out(N.back(N.out(n, w)), w), N.code(n))
    same(N.back(N.out("Ask Tan, TWL and ms ling", "typed")), f"Ask {TAN}, {TAN} and {TAN}")
    same(N.back(f"{c}'s, ({c}), {c}/{c}, {c}."), f"{TAN}'s, ({TAN}), {TAN}/{TAN}, {TAN}.")
    text = f"T99, T7, t01, X{c}, {c}A, {c}0, L{c}, 1{c}"
    same(N.back(text), text)
    same(N.back(f"_{c}_, {c}_1, *{c}*"), f"_{TAN}_, {TAN}_1, *{TAN}*")
    odd = "Tan Ah Kow (Mrs Teo)"; N = a_names(odd, TAN)
    for w in WHERES: same(N.back(N.out(f"{odd}, {TAN}", w)), f"{odd}, {TAN}")

@t
def whole_records_are_scrubbed_and_nothing_else_passes():
    N = a_names()
    src = {"a": [TAN], "b": 3, "c": "Alicia Ng", TAN: (RIZAL, None, True, 1.5, {"deep": ["TWL"]})}
    got = N.scrub(src, "app")
    same(got, {"a": [N.code(TAN)], "b": 3, "c": "a student", TAN: (N.code(RIZAL), None, True, 1.5, {"deep": [N.code(TAN)]})})
    assert got[TAN][2] is True and isinstance(got[TAN], tuple) and src["a"] == [TAN], "keys and the record given are unchanged"
    assert "Tan" not in N.scrub({"a": [TAN], "n": 3}, "app")["a"][0]
    same(N.scrub("TWL"), N.code(TAN)); same(N.scrub("TWL", "list"), N.code(TAN)); same(N.scrub(["Ask Tan"], "typed"), [f"Ask {N.code(TAN)}"])
    class Own: pass
    for bad in (Own(), {1, 2}, b"Tan", [Own()], {"a": (Own(),)}, object): raises(TypeError, lambda: N.scrub(bad))
    try: N.scrub({"a": {TAN}})
    except TypeError as e: assert "Tan" not in str(e)

@t
def nothing_published_and_nobody_listed():
    for pub in (None, {}, dict(model=None, meta=None), dict(model={}), dict(model=dict(rooms=None, lessons=None, classes=None, school=None, setup=None))):
        N = names.Names(pub, None, None)
        all_where(N, "Ms Tan on Mon 3 May", "Ms Tan on Mon 3 May"); same(N.known_codes(), frozenset()); same(N.back("T01"), "T01")
        N = names.Names(pub, people(TAN), [])
        all_where(N, "Ms Tan on Mon 3 May", "T01 on Mon 3 May")
    N = names.Names(a_pub(), [dict(name=" Ms Tan Wei Ling ", short=None), dict(name=""), dict(name=None), {}, dict(name="Mr"), dict(name="---"), dict(name=TAN, short="XYZ")], [{}, dict(id=None, name=None), dict(id=7, name="")])
    all_where(N, "Ms Tan, Mr, ---, XYZ, 7", f"{N.code(TAN)}, Mr, ---, XYZ, 7")      # of two with one name the first is kept
    odd = ("\uff9e", "\uff9f\uff9e", "\u200b", "\u0301", "\x00", "\ud800", "\u3164", "\u00b2", "^", "_")
    M = names.Names(a_pub(school="\uff9e\uff9e\uff9e\uff9e"), people(*odd, *[f"Ms {x}" for x in odd], *[(f"Mr X{i} Q", x) for i, x in enumerate(odd)]) + [None, 3, "x"], kids(*[(x, x) for x in odd], *[(f"9{x}", f"Z {x}") for x in odd]) + [None, 7])
    for x in odd + tuple(f"Ms {x} a{x}b {x}9" for x in odd): all_where(M, x, x)
    M = names.Names(a_pub(), iter(people(TAN)), (x for x in kids(*KIDS))); all_where(M, "Ms Tan, Alicia Ng", "T01, a student")      # any kind of list
    names.Names([], [], []); names.Names("x", (), ()); names.Names(dict(model=[], meta=[]), [], [])
    for bad in (None, 3, 2.5, ["Ms Tan"], {"a": 1}, b"Ms Tan"):
        for w in WHERES: assert N.out(bad, w) is bad
        assert N.back(bad) is bad
    for text in ("", " ", "\n", "...", "\ud800", "Ms", "Ms.", "Teacher", "\u0301"): all_where(N, text, text)
    same(N.out("Ask Tan", "somewhere else"), f"Ask {N.code(TAN)}"); same(N.out("Ask Tan", None), f"Ask {N.code(TAN)}")      # an unknown place hides the most

_FIRST = "Bao Cai Dewi Eng Farid Gita Hana Indra Jun Kiran Lian May Mei Min Noor Omar Priya Qing Ravi Suri Tuan Umi Vani Wen Xin Yati Zul".split()
_LAST = "Aziz Beh Chng Das Foo Gan Heng Ismail Jalil Kwek Loh Maniam Neo Osman Poh Quah Rao Sng Sun Toh Vasu Wee Yeo Zain".split()

def a_big_school():
    """120 staff and 1,000 students with months, a weekday and a unit's word in their names, first and last, and IDs of every kind"""
    rnd = random.Random(7)
    def one(k): return " ".join([rnd.choice(_LAST)] + rnd.sample(_FIRST, k))
    staff = sorted({f"{rnd.choice(['Mr', 'Ms', 'Mdm', 'Mrs', 'Miss', 'Dr', 'Mr'])} {one(rnd.choice((1, 2, 2, 3)))}" for _ in range(160)})[:120]
    pupils = sorted({one(rnd.choice((1, 2, 3, 3, 4))) for _ in range(1400)} - {n.split(" ", 1)[1] for n in staff})[:1000]
    assert len(staff) == 120 and len(pupils) == 1000
    return staff, [((f"S{i:04d}", f"T{i:07d}A", f"{1 + i % 4}{'ABCD'[i % 4]}-{i:03d}")[i % 3], n) for i, n in enumerate(pupils)]

def dressed(rnd, ws, joins):
    """the words ws as somebody might write them: each in a case of its own, joined by joins (a comma at most once), hidden
    characters between or inside them, a mark or a digit glued on"""
    ws = [rnd.choice((str, str, str.lower, str.upper, str.title))(x) for x in ws]
    if rnd.random() < .2: k = rnd.randrange(len(ws)); ws[k] = ws[k][:1] + rnd.choice("\u200b\u00ad\u200e\x01\u2060") + ws[k][1:]
    if rnd.random() < .1: ws = ["".join(chr(ord(c) + 0xfee0) if "!" <= c <= "~" else c for c in x) for x in ws]
    if rnd.random() < .1: ws[-1] += rnd.choice("\u00b9\u00b2\u20203")
    out, comma = ws[0], False
    for x in ws[1:]:
        j = rnd.choice(joins)
        if set(",;") & set(j) and comma: j = " "
        comma = comma or bool(set(",;") & set(j))
        out += j + x
    return out

@t
def nobody_known_leaks_in_any_form():
    """every teacher and student, orders of the words, with titles, after any number, in every kind of text and dressed up in every
    way above. A whole name leaves no word of it in a list and in the app's words, and only a month in typed ones; part of a name of
    two or more words that are not months, and a titled one, leave none but a month. Left out: a unit's word straight after a number,
    and part of a name that has somebody's whole name in it and is not of three or more words in one cell, with no month at its ends"""
    staff, pupils = a_big_school(); rnd = random.Random(11)
    N = names.Names(a_pub(), people(*staff), kids(*pupils))
    free = names.protected(a_pub()); units = names._UNITS
    frames = ("{}", "see {} on Mon 4", "3A\t{}\t08:00", "({})", "{},", "Room 3-01: {}\n- next", "x {}'s", "1{}", "\u201c{}\u201d", "English {} 3A", "Sec 3 {}", "S3 EL P1 {} 3A", "8.30 {}", "Room 3-01 {}", "Group 2 {}", "90 {}", "12 {}", "1) {}", "4\t{}", "| {} |")
    part, whole = (" ", " ", "  ", "-", ", ", " ,", "\u2011", "\u00a0", ") (", "\u200b", "** "), (" ", "   ", "\t", ", ", ",", "\n", "\u200b", "\u2013", "\x01", " \u200e", " (", "\" ", "; ", " | ")
    words = lambda s: {x for x in re.findall(r"[^\W\d_]+", names._fold(s)[0].casefold())}
    fold = lambda ws: tuple(sorted(w.casefold() for w in ws))
    every = {fold(n.split()[1:]) for n in staff} | {fold(n.split()) for _, n in pupils}
    holds = lambda p: any(fold(p[i:j]) in every for i in range(len(p)) for j in range(i + 2, len(p) + 1))          # somebody's whole name is in it
    some = lambda ws, k, m: rnd.sample(list(itertools.permutations(ws, k)), min(m, len(list(itertools.permutations(ws, k)))))
    n = 0
    def check(f, p, whole_name, titled, w):
        nonlocal n; n += 1
        frame = rnd.choice(frames)
        got = N.out(frame.format(f), w); left = words(" ".join(p)) & words(got); real = words(" ".join(p)) - free
        if p[0].casefold() in units and re.search(r"\d ?\{", frame) and not titled:
            if whole_name and len(p) > 2 and " ".join(p) in f: assert not left - free - units, (f, frame, w, got)
            return
        if whole_name and len(p) > 1 and real:
            assert not (left - free if w == "typed" or titled else left), (f, frame, w, got)
        elif titled or len(real) > 1 and (not holds(p) or len(p) > 2 and "," not in f and not {p[0].casefold(), p[-1].casefold()} & free): assert not left - free, (f, frame, w, got)
    for name in staff:
        ws = name.split()[1:]
        for k in range(1, len(ws) + 1):
            for p in some(ws, k, 5):
                heads = [f"{h} {dressed(rnd, p, (' ', ' ', '-', '  '))}" for h in rnd.sample(("Ms", "mr.", "MDM", "Madam", "Cikgu", "(Dr)"), 2)] + [f"{rnd.choice(('MDM', 'MR', 'MS', 'DR'))} {' '.join(p).upper()}"]
                for f in heads: check(f, p, k == len(ws), True, rnd.choice(WHERES))
                for f in [dressed(rnd, p, part) for _ in range(2)] if k > 1 else []: check(f, p, False, False, rnd.choice(WHERES)) if k < len(ws) else None
                for f in [dressed(rnd, p, whole) for _ in range(4)] if k == len(ws) else []:
                    for w in WHERES: check(f, p, True, False, w)
        for w in WHERES: same(N.out(name, w), N.code(name)); same(N.back(N.out(name, w)), name); same(N.out(N.out(name, w), w), N.code(name))
    for i, name in pupils:
        ws = name.split()
        for k in range(2, len(ws) + 1):
            for p in some(ws, k, 2): check(dressed(rnd, p, whole if k == len(ws) else part), p, k == len(ws), False, rnd.choice(WHERES))
        if rnd.random() < .2:
            all_where(N, f"({i}) {i.lower()}\u00b9 {i[0]}\u200b{i[1:]}", "(a student) a student \u00b9 a student")
            if len(i) > 5: all_where(N, f"{i}Zzz {i}{i} x{i}", "a student Zzz a student a student x a student")
    assert n > 9000, n

@t
def two_whole_names_side_by_side():
    """any two people, with anything that joins words between them, after any number: no word of either is left"""
    staff, pupils = a_big_school(); rnd = random.Random(12)
    N = names.Names(a_pub(), people(*staff), kids(*pupils))
    free = names.protected(a_pub())
    everyone = [n.split()[1:] for n in staff] + [n.split() for _, n in pupils]
    odd = [v for v in everyone if {z.casefold() for z in v} & free]                  # with a month or a weekday in it
    for _ in range(1500):
        x, y = rnd.sample(odd, 2) if rnd.random() < .7 else rnd.sample(everyone, 2)
        if rnd.random() < .5: x, y = (sorted(v, key=lambda z: (z.casefold() not in free, rnd.random())) for v in (x, y))        # the month or weekday first
        sep, w = rnd.choice((" ", ", ", "\t", "\n", "; ", " | ", "   ", " and ", "\n1 ", "\n2) ", " - ")), rnd.choice(WHERES)
        f = rnd.choice(("{}", "1 {}", "P1 {}", "8.30 {}", "{} 3A", "({})")).format(rnd.choice((str, str.upper, str.lower))(" ".join(x) + sep + " ".join(y)))
        if "min" in (x[0].casefold(), y[0].casefold()): continue                    # a unit's word straight after a number
        got = N.out(f, w); left = {v.casefold() for v in x + y} & {v.casefold() for v in re.findall(r"[A-Za-z]+", got.replace("a student", ""))}
        assert not (left - free if w == "typed" else left), (f, w, got)

@t
def a_titled_teacher_is_never_a_student():
    staff, pupils = a_big_school(); rnd = random.Random(13)
    N = names.Names(a_pub(), people(*staff), kids(*pupils))
    for name in staff:
        h, last = name.split()[:2]
        for _, kid in [p for p in pupils if last in p[1].split()][:4]:
            other = rnd.choice([w for w in kid.split() if w != last])
            if any({last, other} <= set(n.split()) for n in staff): continue
            for text in (f"Tell {h} {last}, {other} is away", f"{h} {last} ({other})", f"{h.upper()} {last.upper()} {other.upper()}", f"S3 EL P1,{h} {last},{other} 3,8.00"):
                for w in WHERES: got = N.out(text, w); assert "a student" not in got and re.search(r"\bT\d\d", got) and other.casefold() in got.casefold() + (other.casefold() if w == "typed" else ""), (text, w, got)

@t
def a_titled_run_is_not_cut_and_a_date_is_not_taken():
    """a titled run whose last word makes a student's whole name with the next word; and a date, with a month that a whole name ends with"""
    staff, pupils = a_big_school(); rnd = random.Random(14)
    N = names.Names(a_pub(), people(*staff), kids(*pupils))
    pairs = [n.split() for _, n in pupils if len(n.split()) == 2]; n = 0
    for name in staff:
        h, *ws = name.split()
        for w1, o in [(w1, o) for a, b in pairs for w1, o in ((a, b), (b, a)) if w1 in ws and o not in ws and w1 not in ("May", "Jun", "Sun", "Min")][:6]:
            first = [z for z in ws if z != w1][:rnd.randint(1, 2)]
            for sep in ("\t", ", ", " ", "\n", " | "):
                for w in WHERES:
                    got = N.out(f"S3 EL P1{sep}{h} {' '.join(first)} {w1}{sep}{o} 3{sep}8.00", w); n += 1
                    if any({*first, w1, o} <= set(s.split()) for s in staff): continue
                    if sep == " " and len(first) + 1 < len(ws): got = got.replace("a student", "")          # part of a name gives its last word back to a whole name
                    assert "a student" not in got and re.search(r"\bT\d\d", got) and got.endswith(f"3{sep}8.00"), (name, w1, o, sep, w, got)
    for x, m in [p for p in pairs if p[1] in ("May", "Jun")] + [n.split()[1:] for n in staff if n.split()[-1] in ("May", "Jun") and len(n.split()) == 3]:
        for sep in ("\t", ", ", "\n", " | ", "   "):
            for w in WHERES: got = N.out(f"Mon 3 {m}{sep}{x} {m}{sep}Hall", w); n += 1; assert got.startswith(f"Mon 3 {m}{sep}") and got.endswith("Hall") and x not in got, (x, m, sep, w, got)
    assert n > 1500, n

@t
def ordinary_text_never_changes():
    """any run of days, months, dates, classes, subjects and rooms, beside each other in any order, in every kind of text, while
    people are called May, Art, June, Mon and Grace and a class is called Grace"""
    pub = a_pub(subjects=("Art G3", "Design & Technology", "Mathematics"))
    pub["model"]["classes"].append(dict(name="3 Grace", level="Sec 3", size=30, home="", parents=[]))
    N = names.Names(pub, people(LIM, KOH, "Ms June Tan", ("Mr Mon Sat", "MS"), "Grace Lee", "Mr English", "Hall", "Ms Room May Art"), kids(("S1", "May June Art"), ("S2", "Grace"), ("S3", "June May Ho")))
    rnd = random.Random(5)
    bits = "Mon Tue Wednesday SAT 3 14 2027 May MAY may June jun Art ART art Room Hall English Mathematics Design Technology Grace grace 3A 3-01 08:00 LT1 Sec Lab paper 1 2 the and at in of on to for".split()
    for _ in range(3000):
        text = "".join(rnd.choice(bits) + rnd.choice((" ", " ", " ", ", ", "\t", "\n", ". ", " - ", ": ")) for _ in range(rnd.randint(1, 9)))
        all_where(N, text, text)

@t
def a_long_text_is_quick():
    """20,000 characters in under half a second with 120 staff and 1,000 students, however they are put together (the work, not
    the wait: an ordinary one takes about 0.1 s)"""
    staff, pupils = a_big_school(); rnd = random.Random(3)
    N = names.Names(a_pub(school="Gita Hana School"), people(*staff, ("Ms Tan Wei Ling", "T W L")), kids(*pupils, ("A-1-B-2-C-3", "Bao Bao Bao Cai")))
    words = _FIRST + _LAST + ["Mon", "3", "May", "English", "Ms", "Mr", "Room", "to", "an", "S0001", "T01"]
    texts = []
    for sep in (" ", "\n", ", ", "-", "\u200b", "\t", " ("):
        text = ""
        while len(text) < 20000: text += rnd.choice(words) + sep
        texts.append(text)
    one, two = pupils[0][1], staff[0].split(" ", 1)[1]
    texts += [x * (20000 // len(x) + 1) for x in ("dr\n", "dr ", "Ms. ", "Mr Dr ", "teacher ", "(Ms) ", "DR\t", " ", "\t", "\n", "a", "\u0301", "\u200b", "a\u200b", "Bao\u200b", "1a", "S0001", "-", "(", "*", ",", ", ", "Bao ", "Bao, ", "Bao-",
                                                   "Bao Cai ", "Tan, Wei Ling, ", "Wei, Ling, ", one + " ", one + ", ", two + ", ", "Ms " + two + ", ", "the ", "The Gita ", "Gita Hana ", "3 May ", "May ", "student ", "student no. 1", "A-1-", "T W ", "T\u00b9",
                                                   "Bao Bao ", "Jun ", "Jun 3 ", "x" * 5000 + " ", "\uff21", "\u00bd", "\u3164", "\ufdfa", " \u200b", "Bao     ", "Bao" + " " * 4000)]
    six = "May Jun Sat Sun Mon English".split()                                       # a name of six protected words and one more
    M = names.Names(a_pub(), people("Ms " + " ".join(six) + " Koh"), kids(("K1", "Bo " + " ".join(six))))
    for sep in ("\n", " ", ", ", "\t"):
        for ws in (six, six[::-1], six + ["Koh"]):
            for w in WHERES:
                at = time.process_time(); M.out(((sep.join(ws) + sep) * 2000)[:20000], w); took = time.process_time() - at
                assert took < 0.5, f"{took:.2f} s: {ws} {sep!r} {w}"
    texts += ["Bao" + " " * 19000 + "Cai", "Bao" * 6000 + "\u200b", "\u200b".join("BaoCai" * 3000), "Ms" + " " * 19000]
    for text in texts:
        for w in WHERES:
            at = time.process_time(); N.out(text[:20000], w); took = time.process_time() - at
            assert took < 0.5, f"{took:.2f} s: {text[:20]!r}"

@t
def a_titled_run_goes_through_spaces_and_tight_joins_only():
    """never through a bracket, a quote, an asterisk or a comma into the next person's name; and it gives back the words that begin
    somebody's whole name when a teacher is left without them"""
    N = a_names("Ms Ho Yu", "Mr Joel Ho En Yu", "Mr Joel Yap"); ho, en, yap = (N.code(x) for x in ("Ms Ho Yu", "Mr Joel Ho En Yu", "Mr Joel Yap"))
    all_where(N, "Mon 3 May\tMs Ho Yu (Joel Yap)\tHall", f"Mon 3 May\t{ho} ({yap})\tHall")
    for a, b in ("()", "[]", '""', "**", "“”", ", ", "  "): all_where(N, f"Ms Ho Yu {a.strip()}Joel Yap{b.strip()}", f"{ho} {a.strip()}{yap}{b.strip()}")
    all_where(N, "Ms Ho Yu Joel Yap May 3, Mr Ho Yu Joel, Mr Ho-Yu Joel Yap", f"{ho} {yap} May 3, {en}, {en} {yap}")
    N = a_names("Miss Wong Li Zhi", "Miss Chloe Wong", "Ms Faith Wong Kai", "Ms Faith Lee", students=[("K1", "Faith Lim"), ("K2", "Faith Sun")])
    all_where(N, "Miss Wong (Faith Lim) is away", "T01 or T02 (a student) is away"); all_where(N, "Miss Wong, Faith Sun; MISS WONG (FAITH SUN)", "T01 or T02, a student; T01 or T02 (a student)")
    for a, b in ("()", "[]", '""', "**", "  "): all_where(N, f"Miss Wong {a.strip()}Faith Lee{b.strip()}", f"T01 or T02 {a.strip()}T03{b.strip()}")
    all_where(N, "Ms Wong Faith Kai, Ms Faith-Wong Kai, Ms Wong.Kai", "T04, T04, T04")
    N = a_names(TAN, "Ms Tan Wei", students=[("K1", "Wei Bo"), ("K2", "Tan Wei Jie")])
    all_where(N, "(Ms Tan) Wei Bo, Ms Tan* Wei Bo, Ms Tan, Wei Bo", "(T01 or T02) a student, T01 or T02* a student, T01 or T02, a student")
    all_where(N, "Ms Tan (Wei Bo), Ms Tan (Wei) Bo", "T01 or T02 (a student), T01 Bo")
    all_where(N, "Ms Tan Wei Bo, Ms Tan Wei Ling Bo, Ms Tan Wei Jie", "T01 Bo, T02 Bo, T01 Jie")
    N = a_names("Miss Rao Umi Farid", "Miss Rao Bo", "Mr Koh Cai", students=[("K1", "Koh Umi")])                     # what is given back is weighed: the pick that hides more
    all_where(N, 'Miss Rao Umi Koh Cai; Miss Rao Umi "Koh Cai"; Miss Rao Umi Koh', 'T02 T03; T02 "T03"; T01 or T02 a student')
    all_where(a_names("Ms X 2"), "Ms X\t2\tHall, Ms X 2\tHall, Ms X\n2", "T01\t2\tHall, T01\tHall, T01\n2")           # a name as it is stored stays in its cell too
    N = a_names(TAN, students=[("K1", "Ling Jun"), ("K2", "Ling Bo")])
    all_where(N, "Ms Wei Ling Jun 3; Ms Wei Ling Bo 3; Ms Wei Ling\tBo; Ms Wei Ling, Bo", "T01 Jun 3; T01 a student 3; T01\tBo; T01, Bo")        # not to a date's month, nor past the cell or a comma                      # the run that is a teacher's whole name is not cut

@t
def the_same_teachers_whole_name_holds_the_run():
    """through one comma or a bracket that closes in it, in its cell, when no other pick hides more words"""
    N = a_names("Ms Grace Lim", TAN, students=[("K1", "Grace Ho"), ("K2", "Ling Bo")])
    for w in ("list", "app"): same(N.out("Ms Lim, Grace: Ms Lim (Grace); Ms Lim (Grace) Ho", w), "T01: T01; T01 Ho")
    all_where(N, "Ms Lim, Grace Ho; Ms Lim (Grace Ho); Ms Tan Wei (Ling Bo)", "T01, a student; T01 (a student); T02 (a student)"); apart(N, "Ms Tan, Wei (Ling Bo)", "T02, T02 (a student)", "T02, Wei (a student)")
    all_where(N, "Ms Tan (Wei Ling), Ms Tan Wei (Ling) is in, Ms Tan* Wei Ling, Ms Tan¹ Wei Ling", "T02, T02 is in, T02, T02")
    all_where(a_names("Ms Lim Grace Ho", students=[("K1", "Ho Bo")]), "Ms Lim (Grace Ho) Bo", "T01 Bo")              # as many words either way: the teacher's whole name
    for w in ("list", "app"): same(N.out("Ms Lim (Grace and Ho; Ms Lim [Grace", w), "T01 (Grace and Ho; T01 [Grace")  # a bracket that does not close
    all_where(a_names("Mr Goh Bo", "Dr Goh Li", "Ms Goh Mei"), "Mr Dr Goh", "T01 or T02")                            # whoever has one of the titles
    apart(N, "Ms Wei Ling), Tan", "T02), T02", "T02), Tan")                                                                    # the bracket closes what was opened before it

@t
def a_titled_name_stays_on_its_line_and_in_its_cell():
    N = a_names("Miss Chloe Wong", "Mr Wong Jun Ming", TAN, "Mr Tan Kai"); chloe, wong, tan, kai = (N.code(x) for x in ("Miss Chloe Wong", "Mr Wong Jun Ming", TAN, "Mr Tan Kai"))
    for sep in ("\n", "\t", " | ", "   ", "\r\n"):
        all_where(N, f"Miss Chloe{sep}Wong Jun Ming", f"{chloe}{sep}{wong}"); all_where(N, f"Ms Wei Ling{sep}Tan Kai", f"{tan}{sep}{kai}")
        apart(N, f"Miss Chloe, Wong{sep}Jun Ming; Miss Wong (Chloe{sep}Wong)", f"{chloe}, {wong}; {chloe} ({chloe})", f"{chloe}{sep}Jun Ming; {chloe} ({chloe})")       # her whole name keeps its words
        apart(N, f"Miss Chloe{sep}Wong", f"{chloe}{sep}{chloe} or {wong}", f"{chloe}{sep}Wong")

@t
def a_stored_name_with_a_bracket_or_a_title_in_it():
    """as it is stored it goes first; it is known by the words outside the bracket too; no word of it goes out"""
    def none_left(N, text, words, wheres=WHERES):
        for w in wheres: got = N.out(text, w); assert not set(re.findall("[A-Za-z]+", got.casefold())) & set(words.split()), (text, w, got)
    N = a_names("Ho Mei (Mrs Wong)")
    for sep in ("\n", "\t", " ", ", ", " | "):
        for w in WHERES: assert N.out(f"Mrs Wong{sep}Ho Mei (Mrs Wong)", w) in (f"T01{sep}T01", f"T01{sep}T01 (T01)"), (sep, w, N.out(f"Mrs Wong{sep}Ho Mei (Mrs Wong)", w))
        none_left(N, f"Ho Mei (Mrs Wong){sep}Mrs Wong{sep}Ho Mei{sep}Ho Mei (Mrs. Wong){sep}(Mrs Wong) Mei Ho{sep}Ho Mei, Mrs Wong", "ho mei wong mrs")
    all_where(N, "Ho Mei is in, Ho\tMei, HO MEI, Mei Ho", "T01 is in, T01, T01, T01")
    N = a_names("Mdm June Li (Mrs Boon)", "Ms Bo Li")
    all_where(N, "June Li (Mrs Boon), June Li (Mrs Boon)", "T01, T01"); all_where(N, "June Li, JUNE LI\tHall, Mdm June Li, Mrs Boon", "T01, T01\tHall, T01, T01")
    for w in ("list", "app"): same(N.out("Li June 3: June 3: 3 June\tLi: June\tBoon: Li Boon 3A", w), "T01 3: June 3: 3 T01: June\tBoon: T01 3A")       # a whole name, and a part
    N = a_names("Mr Ling Tan", students=[("K1", "June Ong (Mr Ling)"), ("K2", "Grace (3A) Sim Bo")])
    for sep in ("\n", "\t", " ", ", "): none_left(N, f"June Ong (Mr Ling), Tan{sep}June Ong (Mr Ling){sep}June Ong{sep}Mr Ling\tJune Ong (Mr Ling)", "ong ling", ("list", "app"))
    all_where(N, "June Ong (Mr Ling); June Ong: Grace Sim Bo, Grace (3A) Sim Bo", "a student; a student: a student, a student")
    N = a_names("Devi (Mrs Kumar)", "Ms Devi Nair", "Ho Mei (Mrs Wong)", "Mrs Wong")                                # of one word outside: as a name of one word is
    all_where(N, "Devi (Mrs Kumar), Mrs Kumar, Ms Devi, Devi, DEVI", "T01, T01, T04, T01, T01"); all_where(N, "Ho Mei (Mrs Wong), HO-MEI (MRS WONG), Mrs Wong", "T02, T02, T03")
    same(N.out("devi and Kumar", "list"), "devi and Kumar")
    same(a_names("Ms Tan2 Bo (HOD)", "Koh ( Art").out("Bo is in, Tan2 Bo, Tan Bo; Koh", "list"), "Bo is in, T02, T02; Koh")           # a word glued to a digit is no word outside the brackets

@t
def titles_over_and_over_are_quick():
    """80,000 characters in a second, with a name stored with a digit, a bracket and a title in it"""
    N = a_names("Ms X 2", "Ho Mei (Mrs Wong)", "Mr Tan @ Rose", "Miss Chloe Wong")
    for x in ("Ms X 2 ", "Ms X ", "Mrs Wong ", "Ho Mei (Mrs Wong) ", "Ho Mei (Mrs ", "Ms Tan @ Rose, ", "Miss Wong (Chloe) ", "Miss Wong, Chloe ", "Ms X\t2\n", "(Mrs "):
        for w in WHERES:
            at = time.process_time(); N.out((x * (80000 // len(x) + 1))[:80000], w); took = time.process_time() - at
            assert took < 1, f"{took:.2f} s: {x!r} {w}"

@t
def a_name_as_it_is_stored_goes_first():
    """with its title and its bracket, on one line and in one cell; at a title the longer of it and the titled run, itself on a tie"""
    N = a_names(TAN, "Ms Tan Wei Ling (HOD)", 'Ms Tan "Grace" Wei Ling', "Ms Tan Wei Ling (MA)", "Dawn Tay (Cheryl)", students=[("K1", "Cheryl Jun"), ("K2", "Ivy Soh (Cheryl)")])
    tan, hod, grace, ma, dawn = (N.code(x) for x in (TAN, "Ms Tan Wei Ling (HOD)", 'Ms Tan "Grace" Wei Ling', "Ms Tan Wei Ling (MA)", "Dawn Tay (Cheryl)"))
    all_where(N, "Ms Tan Wei Ling (HOD), Ms Tan Wei Ling, MS TAN WEI LING (HOD)", f"{hod}, {tan}, {hod}")
    all_where(N, 'S3 EL P1\tMs Tan Wei Ling (HOD)\tMay 3\t8.00\nS3 EL P2\tMs Tan "Grace" Wei Ling\tHall', f"S3 EL P1\t{hod}\tMay 3\t8.00\nS3 EL P2\t{grace}\tHall")
    all_where(N, "Ms Tan Wei Ling (MA) is in", f"{ma} is in"); same(N.back(N.out("Ms Tan Wei Ling (MA) is in", "typed")), "Ms Tan Wei Ling (MA) is in")
    for sep in ("\t", ", ", "\n", " | "):
        all_where(N, f"Dawn Tay (Cheryl){sep}Jun 22", f"{dawn}{sep}Jun 22"); all_where(N, f"Ivy Soh (Cheryl){sep}Jun 22{sep}Hall", f"a student{sep}Jun 22{sep}Hall")
    for w in ("list", "app"): same(N.out("Ms Tan Wei Ling\t(HOD)", w), f"{tan}\t(HOD)")                              # in one cell
    N = a_names("Mr Low Zhi", "Mr Low Zhi Siew", "Ms Lim", "Ms Grace Lim"); zhi, siew, lim, grace = (N.code(x) for x in ("Mr Low Zhi", "Mr Low Zhi Siew", "Ms Lim", "Ms Grace Lim"))
    apart(N, "Mr Low Zhi Siew, Mr Low Zhi, Mr Low Zhi (Siew)", f"{siew}, {zhi}, {zhi} ({siew})", f"{siew}, {zhi}, {zhi} (Siew)")
    for w in ("list", "app"): same(N.out("Ms Lim (Grace): Ms Lim, Grace: Ms Lim Grace: Ms Grace Lim", w), f"{lim} (Grace): {lim}, Grace: {grace}: {grace}")
    N = a_names("Foo Siew", "Mdm Foo Bee", "Mdm Foo Li"); all_where(N, "Mdm Foo (Siew), Mdm Foo", "T01, T02 or T03")      # a whole name of hers, stored with no title
    N = a_names("Ms Tan Wei Ling [2]", TAN, "Mr Bean", students=[("K1", "Mr Bean Lim")])
    all_where(N, "Ms Tan Wei Ling [2] (Jun 22), Ms Tan Wei Ling [2] is in", "T03 (Jun 22), T03 is in"); all_where(N, "Mr Bean Lim, Mr Bean, Bean Lim", "Mr a student, T01, a student")

@t
def a_name_that_is_taken_keeps_its_words():
    """no whole name takes a word of a titled run, or of a titled whole name, across a cell, a line, a comma or a bracket"""
    N = a_names("Mdm Lim May", "Ms Heng Yu Ting", "Mr Koh Art", students=[("K1", "Heng May"), ("K2", "Tan May"), ("K3", "Art Sim")])
    for w in ("list", "app"):
        same(N.out("Mon 3 Jun\tEnglish\tMdm Lim May\tHeng Yu\tHall", w), "Mon 3 Jun\tEnglish\tT01\tT03\tHall"); same(N.out("Mr Koh Art\tSim", w), "T02\tSim")
        same(N.out("Mdm Lim May 3\tHeng, Mdm Lim May\tMay 3", w), "T01 3\tHeng, T01\tMay 3")                          # as it is stored; and a date in the next cell
    N = a_names("Mdm Lim May", "Mdm Lim Hui", students=[("K2", "Tan May")])
    for w in ("list", "app"): same(N.out("Mdm Lim May\tTan Ah Kow", w), "T02\tTan Ah Kow")
    N = a_names("Mdm Lim May Bo", "Mdm Lim Hui", students=[("K2", "Tan May")])                                       # a run that is not a whole name keeps its last word too
    for w in ("list", "app"): same(N.out("Mdm Lim May\tTan Ah Kow; Mdm Lim May 3", w), "T02\tTan Ah Kow; T01 or T02 May 3")
    N = a_names("Dr Pillai Nair", "Ms Goh Bee", "Ms Goh Hui", "Miss Art Quek", "Ms May Lim", students=[("K1", "Nair Jun"), ("K2", "Bee Art")])
    pillai, bee, quek, lim = (N.code(x) for x in ("Dr Pillai Nair", "Ms Goh Bee", "Miss Art Quek", "Ms May Lim"))
    for w in ("list", "app"):
        same(N.out("Dr Pillai (Nair)\tJun 22\t8.00", w), f"{pillai}\tJun 22\t8.00"); same(N.out("Ms Goh, Bee\tArt Room", w), f"{bee}\tArt Room")
        same(N.out("Miss Art, Quek; Art Room", w), f"{quek}; Art Room"); same(N.out("Ms May (Lim)\tMay 3", w), f"{lim}\tMay 3")
    all_where(a_names("Ms Grace Lim", students=[("K1", "Grace Ho")]), "Ms Lim, Grace Ho; Ms Lim (Grace) Ho", "T01, a student; T01 Ho")      # a whole name in spaces may

@t
def a_tight_join_has_no_space_beside_it():
    N = a_names("Miss Wong Li", "Ms Faith Wong", students=[("K1", "Faith Bo")])
    for a, b in ("''", "__", "‘’", ("' ", ""), ("- ", ""), ("_ ", ""), (". ", "")): all_where(N, f"Miss Wong {a}Faith Bo{b}".strip(), f"T01 {a}a student{b}".strip())
    all_where(N, "Ms Wong-Faith, Ms Wong_Faith, Ms Wong.Faith, Ms Wong'Faith", "T02, T02, T02, T02")

@t
def the_words_outside_a_bracket_are_a_whole_name_everywhere():
    N = a_names("Ms Grace Lim (HOD)", "Ms Lim Hui", "Mdm Lim May (HOD)", "Ms Lim Grace (EL)"); grace, may, el = N.code("Ms Grace Lim (HOD)"), N.code("Mdm Lim May (HOD)"), N.code("Ms Lim Grace (EL)")
    for w in ("list", "app"): same(N.out("Ms Lim, Grace: Ms Lim (Grace): Ms Grace Lim: Ms Lim Grace", w), ": ".join([f"{grace} or {el}"] * 4))
    for w in ("list", "app"): same(N.out("Mon 3 May Lim May Hall", w), f"Mon 3 May {may} Hall")                      # in its stored order
    all_where(N, "Mdm Lim May, Mdm Lim, Ms Lim", f"{may}, {may}, {grace} or {el} or T04")
    N = a_names("Ms Tan Wei (EL)", "Ms Tan Wei Ling", students=[("K1", "Wei Bo")]); all_where(N, "Ms Tan Wei Bo, Ms Tan Wei", "T01 Bo, T01")      # a whole name gives nothing back

@t
def a_tuple_of_any_kind_is_scrubbed_and_no_month_is_given_back():
    import collections
    Row = collections.namedtuple("Row", "who n"); same(a_names().scrub(Row(TAN, 3)), (a_names().code(TAN), 3))
    N = a_names(TAN, students=[("K1", "Ling Mon"), ("K2", "Ling May")]); all_where(N, "Ms Wei Ling Mon, 3 May; Ms Wei Ling May", "T01 Mon, 3 May; T01 May")

# ---------------------------------------------------------------- what the AI may be shown (plan/facts.py)
import copy, json  # noqa: E402
from plan import facts  # noqa: E402
from exams import schedules as XS, settings as XSET, papers as P  # noqa: E402

CAL = F.CAL
def a_paper(level, subject, minutes=60, date=None, start=None, who="level", together="", paper="Paper 1", id=None, students=()):
    return dict(id=id or secrets.token_hex(3), level=level, subject=subject, paper=paper, minutes=minutes, date=date, start=start, who=who,
                students=list(students), together=together)

def an_exam(papers=(), pub=None, access=(), **kw):
    s = XS.new("exam", "Mid-year", ["Sec 3", "Sec 4"], "2026-10-05", "2026-10-09", "by", pub or F.sample_pub())
    s["papers"] = list(papers); s["access"] = list(access); s.update(kw)
    return s

def xs(**kw): return dict(XSET.defaults(), **kw)

def everything(x):
    """every string and key inside a result, as one text"""
    return json.dumps(x, ensure_ascii=False).lower()

def no_private(x, pub, *more, words=("access", "extra", "pins", "made", "log")):
    text = everything(x)
    for s in pub["model"]["students"]:
        assert s["id"].lower() not in text and s["name"].lower() not in text, s["id"]
    for w in words + more:
        assert w not in text, w

@t
def the_start_checks_say_what_is_missing():
    pub = F.sample_pub(); x = xs(rooms={"Hall": dict(seats=100)})
    same(facts.missing(pub, CAL, x), [])
    r = facts.missing(pub, CAL, xs())
    same([(m["link"], m["stops"]) for m in r], [("/exams/settings", False)])
    r = facts.missing(None, CAL, x); same([m["stops"] for m in r], [True]); assert r[0]["link"] == "/"
    r = facts.missing(pub, {}, x); same([m["stops"] for m in r], [True]); assert r[0]["text"] == XS.NO_CALENDAR
    facts.missing(None, None, None); facts.missing({}, None, {})
    pub["model"]["students"] = []
    r = facts.missing(pub, CAL, x); same(len(r), 1); assert not r[0]["stops"] and r[0]["link"] == "/" and r[0]["text"].startswith("The published timetable has no students yet.")
    assert "—" not in "".join(m["text"] for m in r)

@t
def an_extra_time_student_makes_a_line_hidden():
    pub = F.sample_pub()
    ps = [a_paper("Sec 3", "English", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Mathematics", date="2026-10-05", start="09:30")]
    plain = an_exam(ps, pub)
    c = facts.checks(plain, pub, CAL, xs())
    same((c["hidden"], c["unchecked"]), (0, "")); assert not c["errors"], c
    withx = an_exam(ps, pub, access=[dict(student="3A-01", extra=100, room=True)])
    full = P.check(withx, pub["model"], CAL)
    assert any("same time" in e for e in full["errors"])
    c = facts.checks(withx, pub, CAL, xs())
    same(c["hidden"], 1); assert not c["errors"], c
    same(c["warnings"], facts.checks(plain, pub, CAL, xs())["warnings"])
    no_private(c, pub)

@t
def without_students_nothing_is_checked_and_nothing_is_suggested():
    pub = F.sample_pub(); pub["model"]["students"] = []
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Maths", date="2026-10-05", start="08:10"),
                 a_paper("Sec 3", "Art", id="free")], pub)
    c = facts.checks(s, pub, CAL, xs())
    same(c["unchecked"], "Clashes not checked: no students yet."); assert not any("same time" in e for e in c["errors"])
    same(facts.slots(s, pub, CAL, xs(), "free"), [])
    same(facts.checks(s, None, CAL, xs()), dict(errors=[], warnings=[], hidden=0, unchecked=facts.UNCHECKED))

def _day_papers(s, d):
    return [p for p in s["papers"] if p["date"] == d]

@t
def slots_are_inside_the_window_and_keep_every_students_rules():
    pub = F.sample_pub(); model = pub["model"]
    from exams import days as D
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00", id="a"), a_paper("Sec 3", "Mathematics", date="2026-10-05", start="09:20", id="b"),
                 a_paper("Sec 3", "Science", id="new", minutes=45), a_paper("Sec 4", "English", id="four", date="2026-10-06", start="08:00")], pub,
                access=[dict(student="3A-01", extra=50, room=False)])
    s["times"] = dict(report="07:30", min_break=20, max_papers=2)
    before = copy.deepcopy(s)
    got = facts.slots(s, pub, CAL, xs(), "new", limit=50)
    same(s, before)
    assert got and len(facts.slots(s, pub, CAL, xs(), "new")) == 3
    days = {d["date"]: d for d in D.dates(s, CAL, model)}
    for g in got:
        assert re.fullmatch(r"\d\d:\d\d", g["start"]) and g["date"] in days and days[g["date"]]["day"] is not None, g
        e = days[g["date"]]; st = D.minutes(g["start"])
        assert e["start"] <= st and st + 45 <= e["end"], g
        assert "Sec 3" in e["levels"]
        assert "extra" not in g["why"].lower() and "student has" not in g["why"] and "—" not in g["why"], g
        trial = dict(s, papers=[dict(p, date=g["date"], start=g["start"]) if p["id"] == "new" else p for p in s["papers"]])
        c = P.check(trial, model, CAL)
        assert not [x for x in c["errors"] + c["warnings"] if "Sec 3 Science" in x and ("same time" in x or "minutes between" in x)], (g, c)
        assert not [x for x in c["warnings"] if " papers on " in x], (g, c)
    assert "2026-10-11" not in {g["date"] for g in got} and "2026-10-10" not in {g["date"] for g in got}
    # the day with the fewest papers for these students comes first
    same(got[0]["date"], "2026-10-06")
    no_private(got, pub)

@t
def slots_offer_nothing_for_a_paper_with_a_time_or_a_sits_with_group_with_a_time():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00", id="a", together="Pair"), a_paper("Sec 4", "Maths", id="b", together="Pair"),
                 a_paper("Sec 3", "Art", id="c", date="2026-10-06"), a_paper("Sec 3", "Music", id="d", start="08:00"), a_paper("Sec 3", "Free", id="e")], pub)
    for i in "abcd": same(facts.slots(s, pub, CAL, xs(), i), [])
    same(facts.slots(s, pub, CAL, xs(), "nope"), [])
    assert facts.slots(s, pub, CAL, xs(), "e")

@t
def a_start_ten_minutes_after_a_paper_is_not_offered_to_its_students():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00", id="a"), a_paper("Sec 4", "English", date="2026-10-05", start="09:10", id="four"),
                 a_paper("Sec 3", "Science", id="n")], pub)
    got = facts.slots(s, pub, CAL, xs(), "n", limit=99)
    assert got and not [g for g in got if g["date"] == "2026-10-05" and g["start"] in ("09:10", "09:00")], got     # 09:00 touches, 09:10 is 10 minutes after

@t
def slots_never_cross_max_papers_or_the_break_even_with_extra_time():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00", id="a"), a_paper("Sec 3", "Science", id="n")], pub,
                access=[dict(student="3A-01", extra=100, room=True)])
    s["times"] = dict(report="07:30", min_break=20, max_papers=1)
    got = facts.slots(s, pub, CAL, xs(), "n", limit=99)
    assert got and all(g["date"] != "2026-10-05" for g in got), got
    s["times"] = dict(report="07:30", min_break=20, max_papers=2)
    day = [g for g in facts.slots(s, pub, CAL, xs(), "n", limit=999) if g["date"] == "2026-10-05"]
    assert day and not [g for g in day if "08:00" <= g["start"] < "10:20"], day    # 3A-01 sits English 08:00 to 10:00, then a 20 minute break

@t
def the_checklist_follows_the_draft():
    pub = F.sample_pub(); x = xs()
    c = facts.checklist(None, pub, CAL, x, None)
    same([l["key"] for l in c], ["what", "days", "papers", "suggested", "times", "people", "rooms", "numbers", "choices", "access", "seats"])
    same(c[0]["state"], "todo"); same(c[0]["link"], "")
    same({l["key"]: l["state"] for l in c}, dict(what="todo", days="todo", papers="todo", suggested="todo", times="todo", people="todo", rooms="todo",
                                                 numbers="todo", choices="todo", access="form", seats="todo"))
    s = an_exam([], pub); id = s["id"]
    c = {l["key"]: l for l in facts.checklist(s, pub, CAL, x, None)}
    same((c["what"]["state"], c["what"]["link"]), ("done", f"/exams/{id}#when")); same(c["days"]["state"], "todo"); same(c["papers"]["state"], "todo")
    same(c["people"]["link"], "/exams/settings"); same(c["access"]["state"], "form")
    assert all(l["title"] and "—" not in l["text"] for l in c.values())
    s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=True)}
    s["papers"] = [a_paper("Sec 3", "English", id="a", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Maths", id="b", date="2026-10-05", start="08:30")]
    c = {l["key"]: l for l in facts.checklist(s, pub, CAL, x, None)}
    same((c["papers"]["state"], c["papers"]["text"]), ("check", "2 papers, 1 to check")); same(c["days"]["state"], "done")
    s["papers"][1]["start"] = "10:00"
    c = {l["key"]: l for l in facts.checklist(s, pub, CAL, x, None)}
    same((c["papers"]["state"], c["papers"]["text"], c["suggested"]["state"]), ("done", "2 papers", "done"))
    s["papers"][1]["start"] = None
    same({l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, None)}["suggested"], "todo")
    s["suggested"] = ["b"]
    same({l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, None)}["suggested"], "check")
    x = xs(saved_at="2026-11-01T10:00:00", rooms={"Hall": dict(seats=100, hall=True)})
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, None)}
    same((c["people"], c["numbers"], c["rooms"]), ("last", "last", "last"))
    no_private(facts.checklist(s, pub, CAL, x, None), pub, words=("pins", "made", "log"))   # its last line is named for the form

@t
def times_and_choices_say_last_only_while_they_are_the_apps_own():
    pub = F.sample_pub(); x = xs()
    old = an_exam([], pub, name="Old", created_at="2026-01-01T00:00:00")
    old.update(times=dict(report="08:00", min_break=30, max_papers=3), seating=dict(order="name", shared="papers", spacing="gap", home_rooms=False))
    s = an_exam([], pub)
    last = facts.last_values(s, [old, s])
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, last)}
    same((c["times"], c["choices"]), ("last", "last"))
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, None)}
    same((c["times"], c["choices"]), ("done", "done"))
    s["times"]["min_break"] = 25
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, last)}
    same((c["times"], c["choices"]), ("done", "last"))
    s["seating"]["order"] = "name"
    same({l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, x, last)}["choices"], "done")

@t
def last_values_take_the_newest_earlier_one_of_the_same_kind():
    pub = F.sample_pub()
    a = an_exam([], pub, name="A", created_at="2026-02-01T00:00:00"); b = an_exam([], pub, name="B", created_at="2026-03-01T00:00:00")
    ev = XS.new_event("Trip", ["Sec 3"], [], "2026-10-05", "2026-10-06", "by", "Ms Tan"); ev["created_at"] = "2026-05-01T00:00:00"
    test = XS.new("test", "Quiz", ["Sec 3"], "2026-10-05", "2026-10-06", "by", pub); test["created_at"] = "2026-06-01T00:00:00"
    me = an_exam([], pub, name="Me", created_at="2026-04-01T00:00:00"); later = an_exam([], pub, name="Later", created_at="2026-09-01T00:00:00")
    a["access"] = [dict(student="3A-01", extra=25)]; a["papers"] = [a_paper("Sec 3", "English", who="students", students=["3A-01"])]
    every = [a, b, ev, test, me, later]
    got = facts.last_values(me, every)
    same((got["name"], got["id"]), ("B", b["id"]))                                  # a later exam is not "earlier"
    same(facts.last_values(me, [later]), None); same(facts.last_values(dict(me, created_at=None), [later])["name"], "Later"); same(facts.last_values(dict(me, created_at=me["created_at"]), [dict(a, created_at=me["created_at"])]), None)
    same(facts.last_values(me, [a, b, ev, me])["name"], "B")
    same(facts.last_values(test, every), None); same(facts.last_values(test, [ev, me, a]), None); same(facts.last_values(me, [me, ev]), None); same(facts.last_values(me, []), None)
    same(facts.last_values(ev, every), None)
    same(facts.last_values(None, [a, b, ev])["name"], "B")
    got = facts.last_values(me, [a])
    same(sorted(got), ["id", "name", "scripts", "seating", "supervision", "times"])
    no_private(got, pub)
    got["times"]["report"] = "01:00"; same(a["times"]["report"], "07:30")

@t
def nothing_the_ai_is_shown_holds_a_student_or_a_private_word():
    pub = F.sample_pub(); x = xs(rooms={"Hall": dict(seats=300, hall=True, access=True, note="n")}, chiefs=["Ms Aisha Rahman"], saved_at="2026-11-01T00:00:00")
    s = an_exam([a_paper("Sec 3", "English", id="a", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Science", id="b", who="students", students=["3A-01", "3A-02"]),
                 a_paper("Sec 4", "English", id="c", who="groups", together="Pair")], pub,
                access=[dict(student="3A-01", extra=25, room=True)], suggested=["b"], made=dict(duties=[dict(names=["Ms Aisha Rahman"])]),
                pins=dict(rooms={"x": "Hall"}, duties={}), log=[dict(at="x", by="Ms Aisha Rahman", what="did")], note="a note", approved=dict(note="n"))
    before = copy.deepcopy((s, pub, x, CAL))
    last = facts.last_values(s, [s, an_exam([], pub, access=s["access"], made=s["made"], pins=s["pins"], log=s["log"], created_at="2026-01-01T00:00:00")])
    results = dict(overview=facts.overview(s, pub, CAL, x), school=facts.school(pub, x), checks=facts.checks(s, pub, CAL, x),
                   slots=facts.slots(s, pub, CAL, x, "c", limit=20), checklist=facts.checklist(s, pub, CAL, x, last), last=last,
                   missing=facts.missing(pub, CAL, x))
    same((s, pub, x, CAL), before)
    for k, r in results.items(): no_private(r, pub, "a note", words=("pins", "made", "log") if k == "checklist" else ("access", "extra", "pins", "made", "log"))
    ov = results["overview"]
    same([p["count"] for p in ov["papers"]], [60, 2, 30])
    assert all("students" not in p for p in ov["papers"]); same(sorted(ov["papers"][1]), sorted(ov["papers"][0]))
    same([p["suggested"] for p in ov["papers"]], [False, True, False])
    assert {"level": "Sec 3", "subject": "Mathematics"} in ov["no_paper"] and {"level": "Sec 3", "subject": "English"} not in ov["no_paper"]
    same(len(ov["no_paper"]), len({(d["level"], d["subject"]) for d in ov["no_paper"]}))
    sc = results["school"]
    same([(l["level"], l["students"], [(c["name"], c["students"]) for c in l["classes"]]) for l in sc["levels"]],
         [("Sec 3", 60, [("3A", 30), ("3B", 30)]), ("Sec 4", 30, [("4A", 30)])])
    same(sc["rooms"], [dict(name="Hall", seats=300, hall=True)]); same(sc["periods"][0], dict(period=1, start="07:40", end="08:00"))
    # no key of any result is a person's name or a student's id
    def keys(v):
        if isinstance(v, dict):
            for k, w in v.items(): yield str(k); yield from keys(w)
        elif isinstance(v, (list, tuple)):
            for w in v: yield from keys(w)
    ks = set(keys(results)); assert not [k for k in ks if re.search(r"\d[A-Z]-\d\d|Ms |Mr ", k)], ks

# ---------------------------------------------------------------- facts.py, fix round 1
import datetime as _dt  # noqa: E402
from exams import days as D  # noqa: E402
from collections import Counter  # noqa: E402

PERIODS = [D.hhmm(7 * 60 + 40 + 20 * i) for i in range(27)]           # the sample school's period edges

def rules(**kw): return dict(XSET.defaults()["rules"], **kw)

def new_lines(before, after):
    """the lines of a check that were not there before (the 'needs a date' line of the untimed paper is not one)"""
    b = Counter(x for x in before["errors"] + before["warnings"])
    a = Counter(x for x in after["errors"] + after["warnings"])
    return [k for k, n in (a - b).items()]

def put_in(s, ids, g):
    return dict(s, papers=[dict(p, date=g["date"], start=g["start"]) if p.get("id") in ids else p for p in s["papers"]])

def group_of(s, pid):
    p = next(p for p in s["papers"] if p["id"] == pid); t = (p.get("together") or "").strip()
    return {q["id"] for q in s["papers"] if q["id"] == pid or (t and (q.get("together") or "").strip() == t and not q.get("date"))}

def a_draft(rng, pub, with_access=True):
    s = an_exam([], pub, end="2026-10-14")
    for d in D.dates(s, CAL, pub["model"]):
        r = rng.random()
        if r < .3: s["days"][d["date"]] = dict(levels=rng.choice([["Sec 3"], ["Sec 4"], [], None, ["Sec 3", "Sec 4"]]), whole=True)
        elif r < .6:
            a = rng.randrange(0, 18); b = rng.randrange(a + 3, 26)
            s["days"][d["date"]] = dict(levels=rng.choice([["Sec 3", "Sec 4"], ["Sec 3"]]), whole=False, **{"from": PERIODS[a], "to": PERIODS[b]})
    s["times"] = dict(report="07:30", min_break=rng.choice([0, 20, 35]), max_papers=rng.choice([1, 2, 3]))
    ids = [x["id"] for x in pub["model"]["students"]]
    dates = [d["date"] for d in D.dates(s, CAL, pub["model"])]
    for i in range(7):
        who = rng.choice(["level", "groups", "students"]); lv = rng.choice(["Sec 3", "Sec 4"])
        p = a_paper(lv, rng.choice(["English", "Mathematics", "Science", "Art"]), minutes=rng.choice([45, 60, 75, 90]), who=who, id=f"p{i}",
                    students=rng.sample(ids, 8) if who == "students" else [], together=rng.choice(["", "", "Pair", "Pair2"]))
        if i < 3: p.update(date=rng.choice(dates), start=D.hhmm(7 * 60 + 5 * rng.randrange(0, 90)))
        s["papers"].append(p)
    if with_access: s["access"] = [dict(student=x, extra=rng.choice([25, 50, 100]), room=bool(rng.randrange(2))) for x in rng.sample(ids, 12)]
    return s, xs(rules=rules(arrive=rng.choice([0, 15, 30]), stay=rng.choice([0, 10, 30])))

@t
def every_offer_adds_no_line_to_the_apps_own_check():
    rng = random.Random(7); pub = F.sample_pub(); tested = 0; seen_days = set()
    for n in range(9):
        s, x = a_draft(rng, pub)
        bare = dict(s, access=[])
        before = P.check(s, pub["model"], CAL, x["rules"])
        all_with = {}
        for p in s["papers"]:
            if p.get("date"): continue
            got = facts.slots(s, pub, CAL, x, p["id"], limit=999)
            all_with[p["id"]] = {(g["date"], g["start"]) for g in got}
            without = {(g["date"], g["start"]) for g in facts.slots(bare, pub, CAL, x, p["id"], limit=999)}
            assert all_with[p["id"]] <= without, (n, p["id"])                               # extra time may take an offer away, never add one
            for g in got[::max(1, len(got) // 6)]:
                after = P.check(put_in(s, group_of(s, p["id"]), g), pub["model"], CAL, x["rules"])
                bad = new_lines(before, after)
                assert not bad, (n, p["id"], g, bad)
                tested += 1; seen_days.add(g["date"])
        a = facts.checklist(s, pub, CAL, x, None); b = facts.checklist(bare, pub, CAL, x, None)
        same(a, b)                                                                      # the checklist never shows access
    assert tested >= 40 and len(seen_days) >= 4, (tested, seen_days)

@t
def a_part_day_window_keeps_the_arrive_and_stay_rules():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "Science", id="n", minutes=60)], pub, end="2026-10-06")
    s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "09:00", "to": "12:20"}), "2026-10-06": dict(levels=["Sec 4"], whole=True)}
    got = facts.slots(s, pub, CAL, xs(rules=rules(arrive=15, stay=10)), "n", limit=99)
    assert got and {g["date"] for g in got} == {"2026-10-05"}, got                       # 10-06 is Sec 4's day only
    assert min(g["start"] for g in got) == "09:15" and max(g["start"] for g in got) <= "11:10", got
    s["papers"] += [a_paper("Sec 4", "English", id="early", date="2026-10-05", start="08:00"), a_paper("Sec 4", "Art", id="late", date="2026-10-05", start="12:00")]
    got = {g["start"] for g in facts.slots(s, pub, CAL, xs(rules=rules(arrive=0, stay=0)), "n", limit=99) if g["date"] == "2026-10-05"}
    assert "09:00" in got and "11:20" in got
    assert "11:30" not in got and "12:00" not in got                                      # 60 minutes from 11:30 or 12:00 pass 12:20
    assert "08:00" not in got and "08:20" not in got                                      # before the window, though other papers start there

@t
def offers_keep_to_the_days_the_level_sits_even_for_a_list_of_students():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "Science", id="n", who="students", students=["3A-01", "3A-02"])], pub, end="2026-10-08")
    s["days"] = {"2026-10-07": dict(levels=["Sec 4"], whole=True), "2026-10-06": dict(levels=[], whole=True)}
    got = {g["date"] for g in facts.slots(s, pub, CAL, xs(), "n", limit=999)}
    assert got and "2026-10-07" not in got, got
    s["papers"][0].update(level="Sec 9", who="level"); same(facts.slots(s, pub, CAL, xs(), "n"), [])           # nobody sits it
    s["papers"][0].update(level="Sec 3", who="students", students=["zzz"]); same(facts.slots(s, pub, CAL, xs(), "n"), [])

@t
def offered_starts_come_from_plain_times_only_and_say_the_right_number():
    pub = F.sample_pub(); model = pub["model"]
    ps = [a_paper("Sec 3", "English", date="2026-10-05", start="08:00", minutes=61, id="a"), a_paper("Sec 3", "Mathematics", date="2026-10-06", start="09:07", minutes=60, id="b"),
          a_paper("Sec 3", "Art", date="2026-10-06", start="13:00", minutes=60, id="c"), a_paper("Sec 3", "Science", id="n", minutes=50)]
    kw = dict(times=dict(report="07:30", min_break=21, max_papers=3))
    plain = an_exam(ps, pub, **kw)
    allowed = {d: {PERIODS[i] for i in range(26)} for d in ("2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09")}
    allowed["2026-10-05"] |= {"08:00", "09:25"}                                          # 08:00 + 61 + 21 = 09:22, up to 09:25
    allowed["2026-10-06"] |= {"09:07", "13:00", "10:30", "14:25"}                        # 09:07 + 60 + 21 = 10:28 and 13:00 + 60 + 21 = 14:21
    for extra in (0, 25, 50, 100):
        s = an_exam(ps, pub, access=[dict(student="3A-01", extra=extra, room=True)], **kw) if extra else plain
        got = facts.slots(s, pub, CAL, xs(rules=rules(arrive=0, stay=0)), "n", limit=999)
        assert got
        for g in got: assert g["start"] in allowed[g["date"]], (extra, g)
        by_start = {(g["date"], g["start"]): g for g in got}
        assert ("2026-10-05", "09:25") in by_start or extra, by_start.keys()
        assert ("2026-10-05", "09:22") not in by_start
        for g in got:                                                                    # the number in why is the most other papers a student has that day
            k = max([sum(1 for q in ps if q.get("date") == g["date"] and sid in P.who_sits(q, model)) for sid in P.who_sits(ps[3], model)])
            assert g["why"] == facts._why(k), (g, k)
        keys = [(int(re.search(r"at most (\d)", g["why"]).group(1)) if "at most" in g["why"] else 0, g["date"], g["start"]) for g in got]
        same(keys, sorted(keys))                                                         # fewest papers first, then date, then start
    assert any(g["why"].startswith("No student") for g in got) and any("at most 1 other paper that day" in g["why"] for g in got)

@t
def other_papers_starts_are_offered_and_nothing_starts_before_the_first_period():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 4", "English", date="2026-10-05", start="08:07", id="x"), a_paper("Sec 4", "Art", date="2026-10-05", start="07:00", id="y"),
                 a_paper("Sec 3", "Science", id="n", minutes=40)], pub, end="2026-10-05")
    got = {g["start"] for g in facts.slots(s, pub, CAL, xs(rules=rules(arrive=0, stay=0)), "n", limit=999)}
    assert "08:07" in got and "07:40" in got, sorted(got)                                # another paper's start is a candidate (no clash: other students)
    assert "07:00" not in got, sorted(got)                                               # before the day's window

@t
def a_paper_that_would_end_less_than_the_break_before_a_later_one_is_not_offered():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "Mathematics", date="2026-10-05", start="10:00", id="m"), a_paper("Sec 3", "Science", id="n")], pub, end="2026-10-05")
    s["times"] = dict(report="07:30", min_break=30, max_papers=3)
    got = {g["start"] for g in facts.slots(s, pub, CAL, xs(rules=rules(arrive=0, stay=0)), "n", limit=999)}
    assert "08:20" in got and "08:40" not in got and "08:50" not in got and "09:00" not in got, sorted(got)      # 08:40 + 60 ends 09:40, 20 minutes short

@t
def a_paper_of_an_untimed_group_is_offered_a_time_that_suits_every_paper_of_it():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "English", id="a", together="Pair", minutes=90), a_paper("Sec 4", "English", id="b", together="Pair", minutes=45),
                 a_paper("Sec 4", "Mathematics", id="c", date="2026-10-05", start="08:00")], pub)
    got = facts.slots(s, pub, CAL, xs(), "a", limit=999)
    assert got and all(not (g["date"] == "2026-10-05" and "08:00" <= g["start"] < "08:45") for g in got), got
    for g in got[::5]:
        assert not new_lines(P.check(s, pub["model"], CAL), P.check(put_in(s, {"a", "b"}, g), pub["model"], CAL)), g
    s["papers"][1].update(level="Sec 4", who="students", students=[], minutes=300)                  # a paper nobody sits must still fit the day
    got = facts.slots(s, pub, CAL, xs(), "a", limit=999)
    assert got and max(g["start"] for g in got) <= "11:20", max(g["start"] for g in got)
    s["papers"][1].update(level="Sec 3", who="level", minutes=45)
    same(facts.slots(s, pub, CAL, xs(), "a"), [])            # the two share students: never at the same time

@t
def hidden_counts_a_warning_only_extra_time_makes_and_the_checklist_ignores_it():
    pub = F.sample_pub()
    ps = [a_paper("Sec 3", "English", date="2026-10-05", start="11:40", id="a")]
    s = an_exam(ps, pub, end="2026-10-05", access=[dict(student="3A-01", extra=25, room=False)])
    s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "07:40", "to": "12:40"})}
    full = P.check(s, pub["model"], CAL); assert any("with extra time" in w for w in full["warnings"])
    c = facts.checks(s, pub, CAL, xs()); same(c["hidden"], 1)
    assert not any("extra" in w for w in c["warnings"]) and not c["errors"]
    s2 = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Mathematics", date="2026-10-05", start="09:30")], pub,
                 access=[dict(student="3A-01", extra=100, room=True)])
    same({l["key"]: l for l in facts.checklist(s2, pub, CAL, xs(), None)}["papers"]["state"], "done")   # the clash exists only with the extra time

@t
def the_days_of_the_exam_come_from_the_apps_own_dates():
    pub = F.sample_pub()
    s = an_exam([], pub, start="2026-10-09", end="2026-10-13")
    s["days"] = {"2026-10-09": None, "2026-10-13": dict(levels=[], whole=True), "2026-10-12": dict(levels=None, whole=False, **{"from": "09:00", "to": "10:20"})}
    ov = facts.overview(s, pub, CAL, xs())
    same([d["date"] for d in ov["days"]], ["2026-10-09", "2026-10-10", "2026-10-11", "2026-10-12", "2026-10-13"])
    same([d["school_day"] for d in ov["days"]], [True, False, False, False, True])        # a weekend and the holiday
    same([d["levels"] for d in ov["days"]], [x["levels"] for x in D.dates(s, CAL, pub["model"])])
    same([(d["start"], d["end"]) for d in ov["days"]], [(D.hhmm(x["start"]), D.hhmm(x["end"])) for x in D.dates(s, CAL, pub["model"])])
    same(ov["days"][0]["nice"], "Fri 9 Oct"); same(ov["days"][3]["start"], "09:00")
    no_private(ov, pub)

@t
def no_paper_follows_the_apps_own_rule_for_chosen_classes():
    pub = F.sample_pub(); model = pub["model"]
    model["lessons"].append(dict(model["lessons"][1], id=77, classes=["3B"], subject="Drama", level="Sec 3"))
    s = an_exam([a_paper("Sec 3", "English")], pub, classes=["3A"], levels=["Sec 3"])
    ov = facts.overview(s, pub, CAL, xs())
    same([(d["level"], d["subject"]) for d in ov["no_paper"]], [(p["level"], p["subject"]) for p in P.fill_from_subjects(s, model)])
    assert {"level": "Sec 3", "subject": "Drama"} not in ov["no_paper"] and ov["no_paper"]

@t
def the_checklist_text_is_plural_aware_and_says_what_last_time_was():
    pub = F.sample_pub(); s = an_exam([], pub)
    old = an_exam([], pub, created_at="2026-01-01T00:00:00", name="Old"); old["times"] = dict(report="08:15", min_break=30, max_papers=3)
    old["scripts"] = "the hall"; old["seating"] = dict(order="name", shared="papers", spacing="gap", home_rooms=False)
    last = facts.last_values(s, [old])
    x = xs(saved_at="2026-11-01T00:00:00", chiefs=["Ms Aisha Rahman"], backups=["Mr Ivan Lee", "Mr Ben Ong"], rooms={"Hall": dict(seats=1)})
    c = {l["key"]: l for l in facts.checklist(s, pub, CAL, x, last)}
    same(c["people"]["text"], "1 chief, 2 backups, 0 left out."); same(c["rooms"]["text"], "1 room, 1 seat.")
    same((c["times"]["state"], c["choices"]["state"]), ("last", "last"))
    assert c["times"]["text"].startswith("As last time: ") and "08:15" in c["times"]["text"] and "30 minutes" in c["times"]["text"], c["times"]
    assert c["choices"]["text"].startswith("As last time: "), c["choices"]
    only_scripts = dict(old, times=dict(OWN_T := dict(report="07:30", min_break=20, max_papers=2)))
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, xs(), facts.last_values(s, [dict(only_scripts, seating=s["seating"], scripts="the hall")]))}
    same((c["times"], c["choices"]), ("done", "last"))                                  # scripts belong to the choices line
    c = {l["key"]: l["state"] for l in facts.checklist(s, pub, CAL, xs(), facts.last_values(s, [dict(old, times=s["times"], seating=s["seating"], scripts="", supervision="lesson")]))}
    same((c["times"], c["choices"]), ("done", "last"))                                  # so does who supervises

@t
def a_draft_that_cannot_be_checked_never_reads_as_clear():
    pub = F.sample_pub(); x = xs()
    no_cal = facts.checks(an_exam([a_paper("Sec 3", "English")], pub), pub, {}, x); same(no_cal["unchecked"], "Not checked: no school calendar yet.")
    s = an_exam([a_paper("Sec 3", "English")], pub, start="", end="")
    same(facts.checks(s, pub, CAL, x)["unchecked"], "Not checked: the exam has no dates yet.")
    for sched, cal in ((s, CAL), (an_exam([a_paper("Sec 3", "English")], pub), {})):
        same({l["key"]: l for l in facts.checklist(sched, pub, CAL if cal else cal, x, None)}["papers"]["state"], "check")
    odd = [dict(papers=[None]), dict(papers="abc"), dict(papers=[dict(level="Sec 3")]), dict(days=dict(a=None)), dict(days=None), dict(times=dict(max_papers=None, min_break=None)),
           dict(times=None), dict(papers=[a_paper("Sec 3", "English", together=7, id=None)]), dict(papers=[a_paper("Sec 3", "English", minutes=None)]),
           dict(papers=[a_paper("Sec 3", "Maths", start="soon", date="2026-10-05")]), dict(papers=[a_paper("Sec 3", "Maths", start=5, date="x")]),
           dict(access=[dict(student="3A-01", extra="lots")], papers=[a_paper("Sec 3", "Maths", date="2026-10-05", start="08:00")]),
           dict(id=None), dict(suggested="x"), dict(seating=None), dict(start="x"), dict(levels=None, classes=None), dict(days=dict({"2026-10-05": dict(whole=False, **{"from": "8", "to": None})}))]
    for o in odd:
        s = dict(an_exam([a_paper("Sec 3", "English", id="n")], pub), **o)
        facts.overview(s, pub, CAL, x); c = facts.checks(s, pub, CAL, x); facts.slots(s, pub, CAL, x, "n"); facts.slots(s, pub, None, x, "n")
        cl = facts.checklist(s, pub, CAL, x, None); facts.last_values(s, [s]); facts.school(pub, x)
        if c["unchecked"].startswith("The checks could not run"):
            same({l["key"]: l for l in cl}["papers"]["state"], "check"); same((c["errors"], c["warnings"], c["hidden"]), ([], [], 0))
    same(facts.checks(dict(an_exam([], pub), papers=[None]), pub, CAL, x)["unchecked"], "The checks could not run on this exam: open it on the exam page.")
    facts.slots(dict(an_exam([a_paper("Sec 3", "English", id="n")], pub), times=dict(min_break=None, max_papers=2)), pub, CAL, x, "n")
    for bad in (None, {}, dict(model=None)): facts.overview(an_exam([], pub), bad, CAL, x); facts.school(bad, x); facts.checklist(an_exam([], pub), bad, CAL, x, None)

@t
def the_checks_use_the_exam_settings_rules_and_a_sits_with_group_with_any_date_or_start_has_no_offers():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "English", date="2026-10-05", start="09:05", id="a")], pub, end="2026-10-05")
    s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "09:00", "to": "12:20"})}
    hit = lambda r, w: [x for x in facts.checks(s, pub, CAL, xs(rules=rules(**r)))["warnings"] if w in x]
    assert hit(dict(arrive=15, stay=0), "less than 15 minutes after the exam time begins") and not hit(dict(arrive=0, stay=0), "after the exam time begins")
    s["papers"][0].update(start="11:20")
    assert hit(dict(arrive=0, stay=30), "less than 30 minutes before the exam time ends") and not hit(dict(arrive=0, stay=0), "before the exam time ends")
    for extra in (dict(date="2026-10-05"), dict(start="09:00"), dict()):
        s = an_exam([a_paper("Sec 3", "English", id="a", together="Pair"), a_paper("Sec 4", "Art", id="b", together="Pair", **extra)], pub)
        same(bool(facts.slots(s, pub, CAL, xs(), "a")), not extra)                          # a mate with only a date or only a start: no offers

@t
def an_arrive_that_is_not_a_multiple_of_five_is_rounded_up():
    pub = F.sample_pub()
    s = an_exam([a_paper("Sec 3", "Science", id="n", minutes=40)], pub, end="2026-10-05")
    s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=False, **{"from": "09:00", "to": "12:20"})}
    got = [g["start"] for g in facts.slots(s, pub, CAL, xs(rules=rules(arrive=7, stay=0)), "n", limit=99)]
    assert got[0] == "09:10" and "09:07" not in got, got

@t
def extra_time_past_the_window_is_judged_as_the_apps_check_judges_it():
    pub = F.sample_pub(); model = pub["model"]
    def offered(who, window, start_after, extra=50):
        s = an_exam([a_paper("Sec 3", "Science", id="n", minutes=60, who=who, students=["3A-01"] if who == "students" else [])], pub, end="2026-10-05",
                    access=[dict(student="3A-01", extra=extra, room=False)])
        s["days"] = {"2026-10-05": dict(levels=["Sec 3"], whole=window is None, **({} if window is None else {"from": window[0], "to": window[1]}))}
        x = xs(rules=rules(arrive=0, stay=0))
        got = {g["start"] for g in facts.slots(s, pub, CAL, x, "n", limit=999)}
        for st in got & {start_after}:
            assert not new_lines(P.check(dict(s, papers=[]), model, CAL, x["rules"]), P.check(put_in(s, {"n"}, dict(date="2026-10-05", start=st)), model, CAL, x["rules"])), st
        return got
    assert "11:00" not in offered("level", ("07:40", "12:20"), "11:00")                      # 12:00 plain, 12:30 with extra time: the window ends before the day
    assert "11:00" in offered("level", ("07:40", "12:20"), "11:00", extra=0)
    assert "15:20" in offered("level", None, "15:20")                                       # a window that ends with the day: the check says nothing
    assert "11:00" in offered("students", ("07:40", "12:20"), "11:00")                      # a list of students: the check does not look at the window

@t
def the_overview_is_a_copy_and_a_paper_it_cannot_count_does_not_stop_it():
    pub = F.sample_pub(); x = xs()
    s = an_exam([a_paper("Sec 3", "English", id="a"), dict(a_paper("Sec 3", "Art", id="b", who="students"), students=5)], pub)
    ov = facts.overview(s, pub, CAL, x)
    same([p["count"] for p in ov["papers"]], [60, None]); same(len(ov["days"]), 5)
    ov["choices"]["times"]["report"] = "01:00"; ov["choices"]["seating"]["order"] = "name"; ov["levels"].append("x"); ov["papers"][0]["label"] = "x"
    same(s["times"]["report"], "07:30"); same(s["seating"]["order"], "class"); same(s["levels"], ["Sec 3", "Sec 4"])
    same(facts.overview(s, None, CAL, x)["no_paper"], None); same(facts.overview(s, {}, CAL, x)["no_paper"], None)

@t
def the_choices_line_says_spacing_and_where_the_scripts_go_and_one_minute_is_singular():
    pub = F.sample_pub(); s = an_exam([], pub)
    old = an_exam([], pub, created_at="2026-01-01T00:00:00"); old.update(seating=dict(s["seating"], spacing="gap"), scripts="the hall")
    s["scripts"] = "the staff room"; s["times"]["min_break"] = 1
    last = facts.last_values(s, [old])
    mine = {l["key"]: l for l in facts.checklist(s, pub, CAL, xs(), None)}
    assert "every seat" in mine["choices"]["text"].lower() and "the staff room" in mine["choices"]["text"], mine["choices"]
    assert "1 minute between" in mine["times"]["text"]
    s["scripts"] = ""; s["times"]["min_break"] = 20
    c = {l["key"]: l for l in facts.checklist(s, pub, CAL, xs(), dict(last, scripts=""))}
    same(c["choices"]["state"], "last"); assert "a seat left between" in c["choices"]["text"], c["choices"]
    s["seating"]["spacing"] = "gap"; own = {l["key"]: l for l in facts.checklist(dict(s, seating=dict(s["seating"], spacing="every")), pub, CAL, xs(), None)}["choices"]["text"]
    c = {l["key"]: l for l in facts.checklist(an_exam([], pub), pub, CAL, xs(), last)}
    assert c["choices"]["text"] != "As last time: " + own and "the hall" in c["choices"]["text"], c["choices"]

# ---------------------------------------------------------------- the chat's steps on a draft (plan/steps.py)
import shutil  # noqa: E402
from plan import steps as ST  # noqa: E402
from plan import listread as LR  # noqa: E402
from plan.steps import Refused, run, undo  # noqa: E402

OPEN = "Only the exams committee and the timetable committee can open exams."

from plan_env import FakeEnv, Talk  # noqa: E402

def no_schedules():
    shutil.rmtree(XS.DIR, ignore_errors=True)

START = dict(kind="exam", name="Mid-Year 2027", levels=["sec 3", "Sec 4"], classes=[], start="2026-10-05", end="2026-10-09")
def started(**kw):
    env, st = FakeEnv(**kw), Talk()
    step = run(env, st, "start", dict(START), said="")
    return env, st, step

def a_pid(env, st, subject):
    return next(p["id"] for p in env.load(st.exam)["papers"] if p["subject"] == subject)

def two_papers(env, st):
    return run(env, st, "papers", dict(add=[dict(level="Sec 3", subject="english", paper="Paper 1", minutes=90, who="level"),
                                            dict(level="SEC 3", subject="Mathematics", paper="Paper 1", minutes=60)]), said="")

def unchanged(env, st, f, text):
    """f is refused with text and nothing is saved"""
    before = env.load(st.exam) if st.exam else None
    n = len(env.history)
    raises(Refused, f, text)
    same(env.load(st.exam) if st.exam else None, before); same(len(env.history), n)

@t
def a_talk_starts_one_exam_and_every_step_is_in_the_history():
    no_schedules()
    env, st, step = started()
    s = env.load(st.exam)
    same((s["name"], s["levels"], s["kind"], s["saved_by"]), ("Mid-Year 2027", ["Sec 3", "Sec 4"], "exam", "Ms Ivy Teo"))
    same(step["text"], "Started the exam Mid-Year 2027"); same(step["exam"], st.exam); same(st.last_rev, s["rev"]); same(step["rev_after"], s["rev"])
    assert step["can_undo"] and not step["undone"] and step["action"] == "start" and step["id"]
    same(env.history[-1]["by"], "Ms Ivy Teo, with Plan with AI"); assert env.history[-1]["text"].startswith("Mid-Year 2027: ")
    raises(Refused, lambda: run(env, st, "start", dict(START), said=""), "This talk already has an exam. Start a new talk for another.")
    raises(Refused, lambda: run(env, Talk(), "papers", dict(remove=["x"]), said=""), "Start the exam first.")
    raises(Refused, lambda: run(FakeEnv(), Talk(), "start", dict(START, levels=["Sec 9"]), said=""), "Sec 9 is not a level of the published timetable.")
    raises(Refused, lambda: run(FakeEnv(), Talk(), "start", dict(START, start="next Tuesday"), said=""), "Give a date such as 2026-10-05.")
    raises(Refused, lambda: run(FakeEnv(), Talk(), "start", dict(START, kind="event"), said=""))
    raises(Refused, lambda: run(env, st, "make", {}, said=""))
    n = len(XS.all_saved())
    t2 = Talk(); run(FakeEnv(), t2, "start", dict(START, kind="test", name="Common Test"), said="")
    same(env.load(t2.exam)["supervision"], "lesson"); same(len(XS.all_saved()), n + 1)

@t
def what_days_papers_and_choices_each_say_what_they_did():
    env, st, _ = started()
    s1 = run(env, st, "what", dict(name="  Mid-Year Exam 2027 ", end="2026-10-08"), said="")
    s = env.load(st.exam); same((s["name"], s["end"]), ("Mid-Year Exam 2027", "2026-10-08"))
    same(set(s1["parts"]), {"name", "end"}); same(s1["parts"]["name"], ["Mid-Year 2027", "Mid-Year Exam 2027"])
    same(s1["text"], "Changed the name and the last day"); same(st.last_rev, s["rev"])
    dates = ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08"]
    d = run(env, st, "days", dict(days=[dict(date=x, levels=None, whole=True, start=None, end=None) for x in dates[:3]]
                                  + [dict(date=dates[3], levels=["sec 4"], whole=False, start="07:40", end="10:20")]), said="")
    s = env.load(st.exam)
    same(s["days"]["2026-10-08"], {"levels": ["Sec 4"], "whole": False, "from": "07:40", "to": "10:20"})
    same(s["days"]["2026-10-05"], {"levels": None, "whole": True, "from": None, "to": None})
    same(set(d["parts"]), {"day:" + x for x in dates}); same(d["text"], "Set 4 days")
    p = two_papers(env, st); s = env.load(st.exam)
    same([(x["level"], x["subject"], x["minutes"], x["who"], x["date"], x["start"]) for x in s["papers"]],
         [("Sec 3", "English", 90, "level", None, None), ("Sec 3", "Mathematics", 60, "groups", None, None)])
    same(p["text"], "Added 2 papers"); same(len(p["parts"]), 2); assert all(k.startswith("paper:") and v[0] is None for k, v in p["parts"].items())
    c = run(env, st, "papers", dict(change=[dict(id=a_pid(env, st, "Mathematics"), minutes=75, paper="Paper 2")]), said="")
    same(c["text"], "Changed 1 paper"); same(env.load(st.exam)["papers"][1]["paper"], "Paper 2")
    dt = run(env, st, "day_times", dict(report="7:15", max_papers=3), said="")
    same(env.load(st.exam)["times"], dict(report="07:15", min_break=20, max_papers=3)); same(dt["text"], "Changed the report time and breaks")
    ch = run(env, st, "choices", dict(order="name", home_rooms=False, supervision="lesson", scripts=" the staff room "), said="")
    s = env.load(st.exam)
    same(s["seating"], dict(order="name", shared="levels", spacing="every", home_rooms=False)); same((s["supervision"], s["scripts"]), ("lesson", "the staff room"))
    same(ch["text"], "Changed the seating choices, who supervises and where scripts go")
    raises(Refused, lambda: run(env, st, "choices", dict(order="height"), said=""))
    same(len([h for h in env.history if h["exam"] == st.exam]), 7)
    same(env.history[-1]["text"], "Mid-Year Exam 2027: Changed the seating choices, who supervises and where scripts go")

@t
def a_time_needs_the_persons_own_words_and_drops_the_suggested_mark():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    env.by_hand(st.exam, suggested=[pid])
    item = dict(items=[dict(id=pid, date="2026-10-06", start="08:00")])
    unchanged(env, st, lambda: run(env, st, "times", item, said="8am"), "Tell me the date and time in your own words first.")
    st.words.append("put   English on 6 Oct at 8am please")
    for said in ("", "am", None, 8, "Maths on 6 Oct at 8am"):
        unchanged(env, st, lambda: run(env, st, "times", item, said=said), "Tell me the date and time in your own words first.")
    step = run(env, st, "times", item, said="English on 6 OCT  at 8am")
    s = env.load(st.exam)
    same(s["suggested"], []); same((s["papers"][0]["date"], s["papers"][0]["start"]), ("2026-10-06", "08:00"))
    same(set(step["parts"]), {"paper:" + pid, "suggested:" + pid}); same(step["parts"]["suggested:" + pid], [True, False])
    same(step["text"], "Sec 3 English Paper 1 set for 08:00 on Tue 6 Oct")
    st.words.append("move it to 10.30")
    step = run(env, st, "times", dict(items=[dict(id=pid, date="2026-10-06", start="10:30")]), said="to 10.30")
    same(step["text"], "Sec 3 English Paper 1 moved from 08:00 to 10:30 on Tue 6 Oct")
    step = run(env, st, "times", dict(items=[dict(id=pid, date=None, start=None)]), said="to 10.30")
    same(step["text"], "Sec 3 English Paper 1 has no time now"); same(env.load(st.exam)["papers"][0]["start"], None)
    unchanged(env, st, lambda: run(env, st, "times", dict(items=[dict(id=pid, date="next Tuesday", start="08:00")]), said="to 10.30"),
              "Give a date such as 2026-10-05.")
    unchanged(env, st, lambda: run(env, st, "times", dict(items=[dict(id=pid, date="2026-10-06", start="8 in the morning")]), said="to 10.30"),
              "Give a time such as 08:00.")
    unchanged(env, st, lambda: run(env, st, "times", dict(items=[dict(id=pid, date="2026-10-06")]), said="to 10.30"), "start is missing.")
    unchanged(env, st, lambda: run(env, st, "times", dict(items=[]), said="to 10.30"), "Nothing to change was given.")
    unchanged(env, st, lambda: run(env, st, "times", dict(items=[dict(id=pid, date=None, start=None)]), said="to 10.30"), "That is how it is already.")

@t
def a_suggested_time_is_one_the_app_offered():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    st.offered[pid] = [dict(date="2026-10-07", start="09:00", why="x")]
    unchanged(env, st, lambda: run(env, st, "suggested", dict(id=pid, date="2026-10-07", start="09:20"), said=""), "That time was not offered for this paper.")
    unchanged(env, st, lambda: run(env, st, "suggested", dict(id=a_pid(env, st, "Mathematics"), date="2026-10-07", start="09:00"), said=""),
              "That time was not offered for this paper.")
    step = run(env, st, "suggested", dict(id=pid, date="2026-10-07", start="9:00"), said="")
    s = env.load(st.exam)
    same(s["suggested"], [pid]); same((s["papers"][0]["date"], s["papers"][0]["start"]), ("2026-10-07", "09:00"))
    same(step["text"], "Suggested 09:00 on Wed 7 Oct for Sec 3 English Paper 1")
    same(st.offered, {})                                                   # the pick changed a time: no earlier offer stands
    st.offered[pid] = [dict(date="2026-10-07", start="09:00", why="x")]
    unchanged(env, st, lambda: run(env, st, "suggested", dict(id=pid, date="2026-10-07", start="09:00"), said=""), "Sec 3 English Paper 1 has a time already.")

@t
def keep_last_takes_the_choices_of_the_exam_before():
    no_schedules()
    env, st, _ = started()
    unchanged(env, st, lambda: run(env, st, "keep_last", {}, said=""), "There is no earlier exam of this kind.")
    old = XS.new("exam", "Mid-Year 2026", ["Sec 3"], "2026-10-05", "2026-10-06", "x", env.pub())
    old.update(created_at="2025-01-01T00:00:00", times=dict(report="07:45", min_break=30, max_papers=1), scripts="the hall",
               seating=dict(old["seating"], spacing="gap"))
    XS.save(old, env.pub(), CAL, "x")
    step = run(env, st, "keep_last", {}, said="")
    s = env.load(st.exam)
    same((s["times"], s["scripts"], s["seating"]["spacing"]), (dict(report="07:45", min_break=30, max_papers=1), "the hall", "gap"))
    same(step["text"], "Took the report time and breaks, the seating choices and where scripts go from Mid-Year 2026")
    unchanged(env, st, lambda: run(env, st, "keep_last", dict(all=True), said=""), "all is not a field here.")
    unchanged(env, st, lambda: run(env, st, "keep_last", {}, said=""), "That is how it is already.")

@t
def a_list_of_papers_changes_the_ones_there_and_adds_the_rest():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    env.by_hand(st.exam, suggested=[pid])
    rows = [dict(level="sec 3", subject="ENGLISH", paper="paper 1", minutes=100, date="2026-10-05", start="08:00", who="groups", together=""),
            dict(level="Sec 4", subject="Literature", paper="", minutes=50, date=None, start=None, who="level", together="Pair")]
    step = run(env, st, "put_list", dict(papers=rows), said="")
    s = env.load(st.exam)
    same(len(s["papers"]), 3); same(s["suggested"], [])
    e = s["papers"][0]
    same((e["id"], e["paper"], e["minutes"], e["date"], e["start"], e["who"]), (pid, "Paper 1", 100, "2026-10-05", "08:00", "level"))
    same((s["papers"][2]["subject"], s["papers"][2]["together"]), ("Literature", "Pair"))
    same(step["text"], "Put 2 papers in the draft")
    same(step["parts"]["suggested:" + pid], [True, False])
    twice = [dict(rows[1]), dict(rows[1], subject="literature ", minutes=30)]
    unchanged(env, st, lambda: run(env, st, "put_list", dict(papers=twice), said=""), "The list has Sec 4 Literature more than once.")
    unchanged(env, st, lambda: run(env, st, "put_list", dict(papers=[dict(rows[1], subject="Physics")]), said=""), "Sec 4 has no subject called Physics.")
    unchanged(env, st, lambda: run(env, st, "put_list", dict(papers=[dict(rows[1], who="students")]), said=""), "Which students sit is set on the exam page.")

def timed_papers(suggested=(), given=None):
    """Sec 3 English at 08:00 and Mathematics at 10:00 on 6 October in a new exam -> (env, state, English's id, Mathematics's id, look)"""
    no_schedules(); env, st, _ = started(); two_papers(env, st); ids = [a_pid(env, st, "English"), a_pid(env, st, "Mathematics")]
    def edit(s):
        for p, start in zip(s["papers"], ("08:00", "10:00")): p.update(date="2026-10-06", start=start)
        s["suggested"] = [ids["EM".index(x)] for x in suggested]
        if given: s["given"] = {ids["EM".index(k)]: v for k, v in given.items()}
    env.by_hand(st.exam, edit=edit)
    def look(id):
        s = env.load(st.exam); p = next(p for p in s["papers"] if p["id"] == id); return p["date"], p["start"], id in s["suggested"], (s.get("rough") or {}).get(id), (s.get("given") or {}).get(id)
    return (env, st, *ids, look)
def list_row(subject="English", date="2026-10-07", start="09:00", **kw): return dict(dict(level="Sec 3", subject=subject, paper="Paper 1", minutes=75, date=date, start=start, who=None, together=""), **kw)
def put(env, st, *rows): return run(env, st, "put_list", dict(papers=list(rows)), said="")
FIX = ("2026-10-06", "08:00", False, None, None)

@t
def a_list_never_moves_a_fixed_time_by_itself():
    env, st, eng, maths, look = timed_papers(); minutes = lambda: env.load(st.exam)["papers"][0]["minutes"]
    put(env, st, list_row()); same((look(eng), minutes()), (FIX, 75))                                  # the length goes in, the time stays
    put(env, st, list_row(date="2026-10-06", start=None, minutes=80)); same((look(eng), minutes()), (FIX, 80))        # its own date and no start: nothing of the time
    put(env, st, list_row(over=["2026-10-06", "10:00"])); same(look(eng), FIX)                          # what the person saw is not its time now
    unchanged(env, st, lambda: put(env, st, list_row(over=["2026-10-06", "10:00"])), "That is how it is already.")
    step = put(env, st, list_row(over=["2026-10-06", "08:00"])); same(look(eng), ("2026-10-07", "09:00", False, None, None))
    ST.undo(env, step); same(look(eng), FIX)
    for odd in ("x", ["2026-10-06"], [1, 2], ["soon", None]): raises(Refused, lambda: put(env, st, list_row(over=odd)))
    env, st, eng, maths, look = timed_papers("EM"); entries = [dict(line=1, written="English", **list_row())]                # fixed between the reading and the yes
    go, ask = LR.fixed_first(entries, env.load(st.exam)); same((len(go), ask), (1, []))
    env.by_hand(st.exam, edit=lambda s: s.update(suggested=[])); put(env, st, *[dict(x, who=None) for x in LR.to_papers([dict(e, who="groups") for e in go])]); same(look(eng), FIX)

@t
def a_date_the_person_set_is_asked_about_though_a_draft_chose_its_start():
    only = dict(date="2026-10-06", start=None); env, st, eng, maths, look = timed_papers("E", given=dict(E=only)); was = look(eng)
    same(was, ("2026-10-06", "08:00", True, None, only)); put(env, st, list_row()); same(look(eng), was)
    same([e["over"] for e in LR.fixed_first([dict(list_row(), line=1)], env.load(st.exam))[1]], [["2026-10-06", "08:00"]])
    put(env, st, list_row(date="2026-10-06", start="10:00")); same(look(eng), ("2026-10-06", "10:00", False, None, None))           # its own date, another start: only the draft's part changes

@t
def a_list_moves_a_suggested_time_and_fixes_it():
    env, st, eng, maths, look = timed_papers("EM"); step = put(env, st, list_row(), list_row("Mathematics", "2026-10-06", "10:00"))
    same((look(eng), look(maths)), (("2026-10-07", "09:00", False, None, None), ("2026-10-06", "10:00", False, None, None)))
    ST.undo(env, step); same([look(i)[:3] for i in (eng, maths)], [("2026-10-06", "08:00", True), ("2026-10-06", "10:00", True)])

@t
def fixed_times_that_differ_are_told_apart():
    env, st, eng, maths, look = timed_papers("M"); s = env.load(st.exam); e = lambda *a, **kw: dict(list_row(*a, **kw), line=4, written="x")
    rows = [e(), e("Mathematics"), e("Art"), e(date=None, start=None), e(date="2026-10-06", start=None), e(date="2026-10-06"), e(date="2026-10-06", start="08:00"), e(paper="paper  1", subject="english")]
    go, ask = LR.fixed_first(rows, s); over = ["2026-10-06", "08:00"]
    same(ask, [dict(rows[i], over=over) for i in (0, 5, 7)]); same(go, [dict(rows[0], date=None, start=None)] + rows[1:5] + [dict(rows[5], date=None, start=None), rows[6], dict(rows[7], date=None, start=None)])
    same(LR.to_papers([dict(x, who="groups") for x in ask])[0]["over"], over); assert "over" not in LR.to_papers([dict(x, who="groups") for x in go])[0]

@t
def may_move_leaves_what_the_person_touched():
    """pressed after the person has moved one of the papers: that one stays fixed"""
    env, st, eng, maths, look = timed_papers(); put(env, st, list_row("Mathematics", "2026-10-06", "13:00", paper="Paper 2")); p2 = env.load(st.exam)["papers"][2]["id"]
    env.by_hand(st.exam, edit=lambda s: s["papers"][1].update(date="2026-10-08"))
    items = {eng: ["2026-10-06", "08:00"], maths: ["2026-10-06", "10:00"], p2: ["2026-10-06", "13:00"], "gone": ["2026-10-06", "13:00"]}
    step = run(env, st, "loosen", dict(items=items)); same(step["text"], "2 papers may move")
    same([look(i) for i in (eng, maths, p2)], [("2026-10-06", "08:00", True, dict(date="2026-10-06", start="08:00"), None), ("2026-10-08", "10:00", False, None, None), ("2026-10-06", "13:00", True, dict(date="2026-10-06", start="13:00"), None)])
    unchanged(env, st, lambda: run(env, st, "loosen", dict(items=items)), "Those papers were changed since. Nothing was done.")
    for odd in ({}, dict(items=[]), dict(items={eng: "x"}), dict(items={eng: [None, None]}), dict(items={}, x=1)): raises(Refused, lambda: run(env, st, "loosen", odd))
    ST.undo(env, step); same(look(eng), FIX); env.by_hand(st.exam, edit=lambda s: s["papers"][0].update(who="students", students=["3A-01"]))
    raises(Refused, lambda: run(env, st, "loosen", dict(items={eng: ["2026-10-06", "08:00"]})), "Those papers were changed since. Nothing was done.")          # a make-up is never drafted

@t
def may_move_after_a_draft_frees_the_dates_it_kept():
    only = dict(date="2026-10-06", start=None); env, st, eng, maths, look = timed_papers("E", given=dict(E=only))
    env.by_hand(st.exam, edit=lambda s: s["papers"][1].update(start=None))                         # Mathematics: a date only, not drafted yet
    step = run(env, st, "loosen", dict(items={eng: ["2026-10-06", None], maths: ["2026-10-06", None]})); same(step["text"], "2 papers may move")
    same(look(eng), ("2026-10-06", "08:00", True, only, None)); same(look(maths), (None, None, False, only, None)); assert not env.load(st.exam).get("given")
    ST.undo(env, step); same((look(eng), look(maths)), (("2026-10-06", "08:00", True, None, only), ("2026-10-06", None, False, None, None)))

@t
def may_move_and_undo_are_each_one_step():
    env, st, eng, maths, look = timed_papers(); had = len(env.history); papers = env.load(st.exam)["papers"]
    step = run(env, st, "loosen", dict(items={eng: ["2026-10-06", "08:00"], maths: ["2026-10-06", "10:00"]})); same(len(env.history), had + 1)
    ST.undo(env, step); now = env.load(st.exam); same((len(env.history), now["papers"], now["suggested"], "rough" in now), (had + 2, papers, [], False))

@t
def wishes_and_start_times_are_no_longer_only_by_hand():
    same([x for x in ("wishes", "starts") if x in ST.HAND], []); assert {"move", "agree", "fill", "loosen", "together", "draft"} == set(ST.HAND) and {"wishes", "starts"} <= set(ST.STALE) and {"wishes", "starts"} <= set(ST.ACTIONS)

@t
def a_paper_that_students_sit_keeps_its_students():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    env.by_hand(st.exam, edit=lambda s: s["papers"][0].update(who="students", students=["3A-01", "3A-02"]))
    run(env, st, "papers", dict(change=[dict(id=pid, minutes=45)]), said="")
    p = env.load(st.exam)["papers"][0]; same((p["who"], p["students"], p["minutes"]), ("students", ["3A-01", "3A-02"], 45))
    for who in ("students", "level"):
        unchanged(env, st, lambda: run(env, st, "papers", dict(change=[dict(id=pid, who=who)]), said=""), "Which students sit is set on the exam page.")
    unchanged(env, st, lambda: run(env, st, "papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 2", minutes=60, who="students")]), said=""),
              "Which students sit is set on the exam page.")
    run(env, st, "put_list", dict(papers=[dict(level="Sec 3", subject="English", paper="Paper 1", minutes=45, date="2026-10-05", start="08:00", who="students", together="")]), said="")
    p = env.load(st.exam)["papers"][0]; same((p["who"], p["students"], p["start"]), ("students", ["3A-01", "3A-02"], "08:00"))

@t
def wrong_input_answers_with_a_sentence_and_changes_nothing():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    other_env, other, _ = started()
    alien = run(other_env, other, "papers", dict(add=[dict(level="Sec 4", subject="PE", minutes=30)]), said="")
    alien_id = next(iter(alien["parts"]))[len("paper:"):]
    add = lambda **kw: dict(add=[dict(dict(level="Sec 3", subject="English", paper="Paper 2", minutes=60), **kw)])
    cases = [
        ("papers", dict(change=[dict(id="nothere", minutes=60)]), "There is no paper nothere in this exam."),
        ("papers", dict(change=[dict(id=alien_id, minutes=60)]), f"There is no paper {alien_id} in this exam."),
        ("papers", dict(remove=[alien_id]), f"There is no paper {alien_id} in this exam."),
        ("papers", dict(change=[dict(id=7, minutes=60)]), "There is no paper with that id in this exam."),
        ("papers", add(minutes="60"), "Give Sec 3 English Paper 2 a length in minutes."),
        ("papers", add(minutes=True), "Give Sec 3 English Paper 2 a length in minutes."),
        ("papers", add(minutes=0), "Give Sec 3 English Paper 2 a length in minutes."),
        ("papers", add(minutes=1.5), "Give Sec 3 English Paper 2 a length in minutes."),
        ("papers", dict(add=[dict(level="Sec 3", paper="Paper 2", minutes=60)]), "subject is missing."),
        ("papers", add(date="2026-10-06"), "A paper's date and time are put on their own, with the person's words."),
        ("papers", add(start="08:00"), "A paper's date and time are put on their own, with the person's words."),
        ("papers", add(students=["3A-01"]), "Which students sit is set on the exam page."),
        ("papers", add(id="mine"), "id is not a field here."),
        ("papers", add(colour="red"), "colour is not a field here."),
        ("papers", add(subject="Physics"), "Sec 3 has no subject called Physics."),
        ("papers", add(subject="literature"), "Sec 3 has no subject called literature."),
        ("papers", add(level="Sec 5"), "Sec 5 is not a level of this exam."),
        ("papers", add(paper="Paper 1"), "There are two papers called Sec 3 English Paper 1."),
        ("papers", add(paper="x" * 121), "Keep it under 120 characters."),
        ("papers", add(together=["a"]), "Check the exam and try again."),
        ("papers", add(who="everyone"), "Check the exam and try again."),
        ("papers", dict(add=[], change=[], remove=[]), "Nothing to change was given."),
        ("papers", dict(add="English"), "Check the exam and try again."),
        ("papers", dict(add=[dict(level="Sec 3", subject="English", paper=f"P{i}", minutes=60) for i in range(61)]), "Send at most 60 at once."),
        ("papers", dict(change=[dict(id=pid)]), "Nothing to change was given."),
        ("papers", dict(change=[dict(id=pid, minutes=90)]), "That is how it is already."),
        ("papers", dict(change=[dict(id=pid, minutes=60), dict(id=pid, minutes=70)]), "Each paper once."),
        ("what", {}, "Nothing to change was given."),
        ("what", dict(name=""), "Give the exam a name."),
        ("what", dict(name=5), "Check the exam and try again."),
        ("what", dict(end="2026-10-01"), "Check the dates: the last day is before the first."),
        ("what", dict(start="5 Oct"), "Give a date such as 2026-10-05."),
        ("what", dict(start="20261005"), "Give a date such as 2026-10-05."),
        ("what", dict(classes=["3Z"]), "3Z is not a class of the published timetable."),
        ("what", dict(levels="Sec 3"), "Check the exam and try again."),
        ("what", dict(kind="test"), "kind is not a field here."),
        ("days", dict(days=[dict(date="2026-10-12", whole=True)]), "Mon 12 Oct is not a date of this exam."),
        ("days", dict(days=[dict(date="2026-10-06", whole=False, start="08:10", end="10:20")]), "08:10 is not the start of a period."),
        ("days", dict(days=[dict(date="2026-10-06", whole=False, start=None, end=None)]), "Give the start and the end of part of a day."),
        ("days", dict(days=[dict(date="2026-10-06", whole="yes")]), "Check the exam and try again."),
        ("days", dict(days=[dict(date="2026-10-06", whole=True), dict(date="2026-10-06", whole=True)]), "Tue 6 Oct is given twice."),
        ("days", dict(days=[dict(whole=True)]), "date is missing."),
        ("days", dict(days=[dict(date="2026-10-06", whole=True)] * 32), "An exam can cover at most 31 days."),
        ("days", dict(days=[dict(date="2026-10-06", levels=["Sec 9"], whole=True)]), "Sec 9 is not a level of the published timetable."),
        ("day_times", dict(min_break=-1), "Give a whole number of minutes between two papers."),
        ("day_times", dict(max_papers="2"), "Give a whole number for the most papers a day."),
        ("day_times", dict(report="half seven"), "Give a time such as 08:00."),
        ("choices", dict(home_rooms="no"), "home_rooms can be true or false."),
        ("choices", dict(supervision="robots"), "supervision can be invigilators or lesson."),
        ("choices", dict(scripts="y" * 121), "Keep it under 120 characters."),
        ("suggested", dict(id=pid, date="2026-10-06"), "start is missing."),
        ("times", dict(items="all"), "Check the exam and try again."),
        ("times", dict(items=[dict(id=alien_id, date="2026-10-06", start="08:00")]), f"There is no paper {alien_id} in this exam."),
        ("times", dict(items=[dict(id=pid, date="2026-10-06", start="08:00", room="Hall")]), "room is not a field here."),
        ("put_list", dict(papers=[]), "Nothing to change was given."),
        ("put_list", dict(papers=[dict(level="Sec 3", subject="English", minutes=60, colour=1)]), "colour is not a field here."),
    ]
    st.words.append("english on 6 oct at 8am")
    for action, args, text in cases:
        unchanged(env, st, lambda: run(env, st, action, args, said="english on 6 oct at 8am"), text)
    for args in (None, [], "x", 5):
        unchanged(env, st, lambda: run(env, st, "papers", args, said=""), "Check the exam and try again.")
    env.by_hand(st.exam, edit=lambda s: s["papers"].extend(dict(s["papers"][1], id=f"x{i}", paper=f"P{i}") for i in range(198)))
    unchanged(env, st, lambda: run(env, st, "papers", add(), said=""), "An exam can hold at most 200 papers here.")
    run(env, st, "papers", dict(remove=["x0"]), said="")                                      # 199: one more fits
    run(env, st, "papers", add(), said=""); same(len(env.load(st.exam)["papers"]), 200)

@t
def a_right_that_ends_between_two_steps_is_caught():
    env, st, _ = started()
    two_papers(env, st)
    env.right = False
    unchanged(env, st, lambda: run(env, st, "day_times", dict(report="07:00"), said=""), OPEN)
    unchanged(env, st, lambda: run(env, Talk(), "start", dict(START), said=""), OPEN)

@t
def an_exam_not_in_draft_is_changed_on_the_exam_page():
    env, st, _ = started(); two_papers(env, st)
    s = env.load(st.exam)
    same(ST.editable(s, env.today()), "")
    same(ST.editable(dict(s, status="withdrawn"), env.today()), "")
    same(ST.editable(dict(s, status="draft", note="Fix the times"), env.today()), "")
    same(ST.editable(dict(s, status="waiting"), env.today()), "This exam is waiting for the timetable committee. Change it on the exam page.")
    ap = dict(s, status="approved", approved=dict(s))
    same(ST.editable(ap, env.today()), "This exam is on the main site. Change it on the exam page.")
    same(ST.editable(dict(ap, status="changes"), env.today()), "This exam is on the main site. Change it on the exam page.")
    same(ST.editable(ap, _dt.date(2026, 12, 1)), "This exam has ended. It can be read and not changed.")
    env.by_hand(st.exam, status="waiting")
    unchanged(env, st, lambda: run(env, st, "day_times", dict(report="07:00"), said=""), "This exam is waiting for the timetable committee. Change it on the exam page.")
    XS.delete(st.exam)
    raises(Refused, lambda: run(env, st, "day_times", dict(report="07:00"), said=""), "That exam is not there any more.")

@t
def take_it_back_out_of_order_and_by_part():
    env, st, _ = started(); two_papers(env, st)
    one = run(env, st, "papers", dict(add=[dict(level="Sec 4", subject="PE", paper="Practical", minutes=30)]), said="")
    two = run(env, st, "day_times", dict(report="07:15"), said="")
    line = undo(env, one, st)
    s = env.load(st.exam)
    same(s["times"]["report"], "07:15"); same([p["subject"] for p in s["papers"]], ["English", "Mathematics"])
    assert one["undone"] and not one["can_undo"] and not line["can_undo"] and not line["undone"]
    same(line["text"], "Taken back: Added 1 paper"); same(line["text"], ST.undo_text(one)); same(st.last_rev, s["rev"])
    same(env.history[-1]["text"], "Mid-Year 2027: Taken back: Added 1 paper"); same(env.history[-1]["by"], "Ms Ivy Teo, with Plan with AI")
    raises(Refused, lambda: undo(env, one, st), "That was taken back already.")
    raises(Refused, lambda: undo(env, line, st), "That cannot be taken back.")
    undo(env, two, st); same(env.load(st.exam)["times"]["report"], "07:30")
    # a removed paper goes back to its old place
    mid = a_pid(env, st, "English")
    rm = run(env, st, "papers", dict(remove=[mid]), said="")
    undo(env, rm, st); same([p["subject"] for p in env.load(st.exam)["papers"]], ["English", "Mathematics"])

@t
def a_part_changed_by_hand_since_stays():
    env, st, _ = started()
    rename = run(env, st, "what", dict(name="Mid-Year Exam", end="2026-10-08"), said="")
    hand = env.by_hand(st.exam, name="Changed by hand")["saved_at"]
    line = undo(env, rename, st)
    s = env.load(st.exam); same((s["name"], s["end"]), ("Changed by hand", "2026-10-09"))
    stamp = f"{D.nice(hand[:10])} {hand[11:16]}"
    same(line["text"], f"1 of 2 changes are taken back. The name changed since (last saved by Mr Page Person, {stamp}), so it stays as it is.")
    assert rename["can_undo"] and not rename["undone"]; same(set(rename["parts"]), {"name"})
    t1 = env.load(st.exam)["saved_at"]
    unchanged(env, st, lambda: undo(env, rename, st), f"Nothing was taken back: the name changed since (last saved by Ms Ivy Teo, {f'{D.nice(t1[:10])} {t1[11:16]}'}).")
    two_papers(env, st)
    ids = [p["id"] for p in env.load(st.exam)["papers"]]
    st.words.append("english at 8 and maths at 10 on 6 oct")
    step = run(env, st, "times", dict(items=[dict(id=ids[0], date="2026-10-06", start="08:00"), dict(id=ids[1], date="2026-10-06", start="10:00")]),
               said="english at 8 and maths at 10 on 6 oct")
    env.by_hand(st.exam, edit=lambda s: s["papers"][0].update(start="08:20"))
    line = undo(env, step, st)
    s = env.load(st.exam); same((s["papers"][0]["start"], s["papers"][1]["start"]), ("08:20", None))
    assert line["text"].startswith("1 of 2 changes are taken back. Sec 3 English Paper 1 changed since (last saved by Mr Page Person, "), line["text"]

@t
def a_paper_and_its_suggested_mark_go_back_together():
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    st.offered[pid] = [dict(date="2026-10-07", start="09:00", why="x")]
    sug = run(env, st, "suggested", dict(id=pid, date="2026-10-07", start="09:00"), said="")
    st.words.append("english at 10 on 7 oct")
    agreed = run(env, st, "times", dict(items=[dict(id=pid, date="2026-10-07", start="10:00")]), said="english at 10 on 7 oct")
    undo(env, agreed, st)
    s = env.load(st.exam); same((s["papers"][0]["start"], s["suggested"]), ("09:00", [pid]))
    undo(env, sug, st)
    s = env.load(st.exam); same((s["papers"][0]["start"], s["suggested"]), (None, []))
    rm = run(env, st, "papers", dict(remove=[pid]), said="")
    assert "suggested:" + pid not in rm["parts"]
    undo(env, rm, st)
    st.offered[pid] = [dict(date="2026-10-07", start="09:00", why="x")]       # offered again: the change emptied the offers
    sug = run(env, st, "suggested", dict(id=pid, date="2026-10-07", start="09:00"), said="")
    rm = run(env, st, "papers", dict(remove=[pid]), said="")
    same(rm["parts"]["suggested:" + pid], [True, False])
    undo(env, rm, st)
    st.words.append("english at 10 on 7 oct")
    agreed = run(env, st, "times", dict(items=[dict(id=pid, date="2026-10-07", start="10:00")]), said="english at 10 on 7 oct")
    same(agreed["parts"]["suggested:" + pid], [True, False])
    env.by_hand(st.exam, suggested=[pid])                         # the mark is back by hand, the time is the step's: both stay
    s = env.load(st.exam); at = f"{D.nice(s['saved_at'][:10])} {s['saved_at'][11:16]}"
    unchanged(env, st, lambda: undo(env, agreed, st), f"Nothing was taken back: Sec 3 English Paper 1 changed since (last saved by Mr Page Person, {at}).")
    s = env.load(st.exam); same((s["papers"][0]["start"], s["suggested"]), ("10:00", [pid]))

@t
def take_it_back_never_breaks_the_apps_check():
    env, st, _ = started()
    longer = run(env, st, "what", dict(end="2026-10-20"), said="")
    env.by_hand(st.exam, start="2026-10-12")
    unchanged(env, st, lambda: undo(env, longer, st), "Check the dates: the last day is before the first.")
    assert longer["can_undo"] and not longer["undone"]

@t
def taking_back_the_start_deletes_the_exam_only_while_the_talk_was_last():
    env, st, start = started()
    id = st.exam
    run(env, st, "day_times", dict(report="07:15"), said="")
    line = undo(env, start, st)
    same(env.load(id), None); same((st.exam, st.last_rev), (None, None)); assert start["undone"] and not start["can_undo"]
    same(line["text"], "Taken back: Started the exam Mid-Year 2027"); same(env.history[-1]["exam"], id)
    raises(Refused, lambda: undo(env, start, st), "That was taken back already.")
    env, st, start = started()
    env.by_hand(st.exam, name="Changed by hand")
    unchanged(env, st, lambda: undo(env, start, st), "This exam was changed since: delete it on the exam page.")
    assert not start["undone"] and start["can_undo"]
    env, st, start = started()
    same(undo(env, start)["text"], "Taken back: Started the exam Mid-Year 2027")        # with no talk: the step's own rev

@t
def nothing_is_taken_back_once_the_exam_is_sent():
    env, st, start = started(); p = two_papers(env, st)
    env.by_hand(st.exam, status="waiting")
    unchanged(env, st, lambda: undo(env, p, st), "Sent since: change it on the exam page.")
    unchanged(env, st, lambda: undo(env, start, st), "Sent since: change it on the exam page.")
    s = env.load(st.exam)
    env.by_hand(st.exam, status="approved", approved=dict(s))
    unchanged(env, st, lambda: undo(env, p, st), "Sent since: change it on the exam page.")
    env._today = _dt.date(2026, 12, 1)
    unchanged(env, st, lambda: undo(env, p, st), "This exam has ended. It can be read and not changed.")
    assert p["can_undo"] and not p["undone"]


# ---------------------------------------------------------------- the agreed list, without AI (plan/listread.py)
import io, zipfile, warnings  # noqa: E402

BAD_FILE, LONG_LIST = "Give a PDF, Word or Excel file, or paste the list.", "Keep the list under 20,000 characters."
def a_list_pub():
    """the sample timetable with made-up subjects of several groups at Sec 3, a short name and a setup code"""
    pub = F.sample_pub(); m = pub["model"]; E = "Entire Class"
    m["lessons"] = [l for l in m["lessons"] if not (l["level"] == "Sec 3" and l["subject"] in ("English", "Mathematics"))]
    for i, sb in enumerate(("English Language G3", "Mathematics G2", "Mathematics G3", "Design & Technology (Lower)")):
        m["lessons"].append(F._lesson(20 + i, 1, 4 + i, 1, "Sec 3", ["3A"], sb, E, ["Ms Grace Yeo"], "3-01"))
    m["subjects"] = {"Mathematics G3": dict(short="MA G3", dept="Maths")}
    m["setup"]["subjects"] = [dict(subject="English Language G3", code="ELG3")]
    return pub

def a_row(line, subject, level="Sec 3", paper="Paper 1", minutes=60, date="2026-10-06", start="08:00", all=False, subjects=(), **kw):
    return dict(line=line, level=level, subject=subject, paper=paper, minutes=minutes, date=date, start=start, all=all, subjects=list(subjects), **kw)

def an_xlsx(rows):
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b); return b.getvalue()

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
def a_docx(paras=(), table=(), extra=b"", body=""):
    p = lambda t: f'<w:p><w:r><w:t xml:space="preserve">{t}</w:t></w:r></w:p>'
    cell = lambda t: f"<w:tc>{p(t)}</w:tc>"
    tbl = "<w:tbl>" + "".join("<w:tr>" + "".join(cell(c) for c in r) + "</w:tr>" for r in table) + "</w:tbl>" if table else ""
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>{"".join(p(x) for x in paras)}{tbl}{body}</w:body></w:document>'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>"); z.writestr("word/document.xml", xml.encode() + extra)
    return b.getvalue()

@t
def a_list_is_read_out_of_an_excel_or_a_word_file():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        x = an_xlsx([["Level", "Subject", "Date"], ["Sec 3", "E Maths", _dt.date(2026, 10, 6)], [None, None, None], ["Sec 3", "Art", 90]])
        same(LR.text_of("Agreed List.XLSX", x), "Level\tSubject\tDate\nSec 3\tE Maths\t2026-10-06\nSec 3\tArt\t90")
        d = a_docx(["Mid-Year papers", ""], [["Sec 3", "E Maths", "6 Oct"], ["Sec 4", "History", "7 Oct"]])
        same(LR.text_of("list.docx", d), "Mid-Year papers\nSec 3\tE Maths\t6 Oct\nSec 4\tHistory\t7 Oct")
    raises(Refused, lambda: LR.text_of("list.pdf", b"%PDF-1.4"), BAD_FILE)
    raises(Refused, lambda: LR.text_of("list.xlsx", b"not a zip at all"), BAD_FILE)
    raises(Refused, lambda: LR.text_of("list.docx", x), BAD_FILE)                         # an Excel file named as Word
    raises(Refused, lambda: LR.text_of("list.docx", b"PK" + b"\0" * (5 * 1024 * 1024)), BAD_FILE)
    raises(Refused, lambda: LR.text_of("list.docx", a_docx(extra=b"<!--" + b" " * (21 * 1024 * 1024) + b"-->")), BAD_FILE)   # a zip bomb
    big = io.BytesIO()
    with zipfile.ZipFile(big, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<x/>"); z.writestr("xl/big.bin", b"\0" * (51 * 1024 * 1024))
    raises(Refused, lambda: LR.text_of("list.xlsx", big.getvalue()), BAD_FILE)
    raises(Refused, lambda: LR.text_of("list.docx", a_docx(["x" * 20001])), LONG_LIST)
    raises(Refused, lambda: LR.text_of("list.docx", a_docx(extra=b'<!DOCTYPE x [<!ENTITY a "aaaa">]>')), BAD_FILE)
    for odd in (None, "text", 3):
        raises(Refused, lambda: LR.text_of("list.xlsx", odd), BAD_FILE)
    raises(Refused, lambda: LR.text_of(None, x), BAD_FILE)

@t
def the_apps_own_layout_is_read_without_ai():
    pub = a_list_pub()
    s = dict(levels=["Sec 3"], papers=[a_paper("Sec 3", "Mathematics G3", 90, "2026-10-06", "08:00", "groups", "Maths"),
                                       a_paper("Sec 3", "English Language G3", 120, None, None, "level")])
    data = P.paper_list_xlsx(s)
    rows = LR.own_layout("papers.xlsx", data)
    same(rows, [dict(line=2, level="Sec 3", subject="Mathematics G3", paper="Paper 1", minutes=90, date="2026-10-06", start="08:00",
                     all=False, subjects=[], together="Maths"),
                dict(line=3, level="Sec 3", subject="English Language G3", paper="Paper 1", minutes=120, date=None, start=None,
                     all=True, subjects=[], together="")])
    same(len(LR.match(rows, pub["model"], ["Sec 3"])["plain"]), 2)
    same(LR.own_layout("papers.xlsx", an_xlsx([["Paper", "When"], ["Maths", "Monday"]])), None)
    same(LR.own_layout("papers.docx", a_docx(["Level"])), None)
    raises(Refused, lambda: LR.own_layout("papers.xlsx", an_xlsx([P.HEADER, ["Sec 3", "Art", "P1", "long"]])), "Row 2: the minutes must be a whole number.")
    raises(Refused, lambda: LR.own_layout("papers.xlsx", b"PK broken"), BAD_FILE)

@t
def a_long_list_is_cut_into_pieces():
    text = "\n".join(f"line {i}" for i in range(1, 86))
    ps = LR.pieces(text)
    same([len(p.split("\n")) for p in ps], [40, 40, 5]); same(ps[1].split("\n")[0], "line 41")
    same(LR.pieces("a\nb\nc", lines=2), ["a\nb", "c"]); same(LR.pieces("  \n"), [])
    for odd in ((None,), ("a", 0), ("a", "2"), (3,)):
        raises(Refused, lambda: LR.pieces(*odd))

@t
def the_timetables_own_words_go_in_at_once():
    m = a_list_pub()["model"]
    rows = [a_row(2, "mathematics  g3"), a_row(3, "MA G3", paper="Paper 2", level="sec3"), a_row(4, "elg3", all=True, date=None, start=None),
            a_row(5, "Design and Technology Lower", minutes=90.0)]
    got = LR.match(rows, m, ["Sec 3", "Sec 4"])
    same(got["other"], []); same(got["unmatched"], [])
    same([(e["line"], e["level"], e["subject"], e["paper"], e["who"]) for e in got["plain"]],
         [(2, "Sec 3", "Mathematics G3", "Paper 1", "groups"), (3, "Sec 3", "Mathematics G3", "Paper 2", "groups"),
          (4, "Sec 3", "English Language G3", "Paper 1", "level"), (5, "Sec 3", "Design & Technology (Lower)", "Paper 1", "groups")])
    same((got["plain"][2]["date"], got["plain"][2]["start"], got["plain"][3]["minutes"]), (None, None, 90))
    same(got["plain"][0]["written"], "mathematics  g3")

@t
def other_words_are_read_as_the_subjects_the_reader_names():
    m = a_list_pub()["model"]
    rows = [a_row(2, "English", subjects=["english language g3"]), a_row(3, "Maths", subjects=["Mathematics G3", "Mathematics G2"], minutes=75),
            a_row(4, "E Maths"), a_row(5, "Music", subjects=["Music"]), a_row(6, "E Maths", subjects=["Mathematics G3", "Geography"])]
    got = LR.match(rows, m, ["Sec 3"])
    same(got["plain"], [])
    same([(e["line"], e["subject"], e["written"], e["minutes"], e["together"]) for e in got["other"]],
         [(2, "English Language G3", "English", 60, ""), (3, "Mathematics G3", "Maths", 75, "Sec 3 Maths Paper 1"), (3, "Mathematics G2", "Maths", 75, "Sec 3 Maths Paper 1")])
    same(got["unmatched"], [dict(line=4, level="Sec 3", subject="E Maths", paper="Paper 1", why="Sec 3 has no subject called E Maths."),
                            dict(line=5, level="Sec 3", subject="Music", paper="Paper 1", why="Sec 3 has no subject called Music."),
                            dict(line=6, level="Sec 3", subject="E Maths", paper="Paper 1", why="Sec 3 has no subject called E Maths.")])
    same(LR.match([a_row(7, "History", level="Sec 4")], m, ["Sec 3"])["unmatched"][0]["why"], "Sec 4 is not a level of this exam.")

@t
def a_row_that_is_not_a_date_a_time_or_a_length_is_asked_about():
    m = a_list_pub()["model"]
    rows = [a_row(3, "Mathematics G3", minutes=0), a_row(22, "Mathematics G3", date=None), a_row(4, "Mathematics G3", date="32 Oct"),
            a_row(5, "Mathematics G3", start="08:00 to 07:00"), a_row(6, "Mathematics G3", start="25:00"), a_row(7, "Mathematics G3", minutes=None),
            a_row(8, "Mathematics G3", minutes="an hour"), a_row(9, "Mathematics G3", date="2026-02-30"), a_row(10, "Mathematics G3", minutes=True),
            a_row(11, "Mathematics G3", start=None, paper="Paper 2")]
    got = LR.match(rows, m, ["Sec 3"])
    same([(u["line"], u["why"]) for u in got["unmatched"]],
         [(3, "Row 3: 0 is not a length in minutes."), (22, "Row 22 has no date."), (4, "Row 4: 32 Oct is not a date."),
          (5, "Row 5: 08:00 to 07:00 is not a time."), (6, "Row 6: 25:00 is not a time."),
          (8, "Row 8: an hour is not a length in minutes."), (9, "Row 9: 2026-02-30 is not a date."), (10, "Row 10 could not be read.")])
    same([(e["line"], e["date"], e["start"]) for e in got["plain"]], [(11, "2026-10-06", None)]); same([(e["line"], e["subject"]) for e in got["lengths"]], [(7, "Mathematics G3")])

@t
def odd_rows_never_break_the_reading():
    m = a_list_pub()["model"]
    rows = ["Sec 3 Maths", None, dict(line=4), a_row(5, 42), a_row(6, "Mathematics G3", level=["Sec 3"]), dict(a_row(7, "Mathematics G3"), subjects="Maths"),
            a_row(8, "x" * 121), a_row(9, "Maths", subjects=[3]), dict(a_row(10, "Mathematics G3"), line="ten"), a_row(11, "Mathematics G3", paper=7)]
    got = LR.match(rows, m, ["Sec 3"])
    same([(u["line"], u["why"]) for u in got["unmatched"]],
         [(None, "A row could not be read."), (None, "A row could not be read."), (4, "Row 4 could not be read."), (5, "Row 5 could not be read."),
          (6, "Row 6 could not be read."), (7, "Row 7 could not be read."), (8, "Row 8 could not be read."), (9, "Row 9 could not be read."),
          (None, "A row could not be read."), (11, "Row 11 could not be read.")])
    same(LR.match([dict(a_row(1, "Mathematics G3"), line=True)], m, ["Sec 3"])["unmatched"][0]["why"], "A row could not be read.")
    same(got["plain"] + got["other"], [])
    for odd in (None, "rows", {"a": 1}):
        raises(Refused, lambda: LR.match(odd, m, ["Sec 3"]))
    raises(Refused, lambda: LR.match([], m, "Sec 3"))
    same(LR.match([a_row(2, "Mathematics G3")], None, ["Sec 3"])["unmatched"][0]["why"], "Sec 3 has no subject called Mathematics G3.")
    same(LR.match([a_row(2, "Mathematics G3")], dict(lessons=[None, dict(level="Sec 3")]), ["Sec 3"])["unmatched"][0]["why"],
         "Sec 3 has no subject called Mathematics G3.")

@t
def a_length_comes_from_the_start_and_the_end():
    m = a_list_pub()["model"]
    got = LR.match([a_row(1, "Mathematics G3", minutes=None, end="09:50"), a_row(2, "Mathematics G3", paper="Paper 2", minutes=None, end="07:00"), a_row(3, "Mathematics G2", minutes=None, end="late"),
                    a_row(4, "Mathematics G2", paper="Paper 2", minutes=60, end="10:00"), a_row(5, "Maths", paper="P3", minutes=None, subjects=["Mathematics G3"]), a_row(6, "Mathematics G3", paper="P4", minutes=None, date="soon"),
                    a_row(7, "Mathematics G3", paper="Paper 2")], m, ["Sec 3"])
    same([(e["line"], e["minutes"]) for e in got["plain"]], [(1, 110), (4, 60)])                       # a written length stands
    same([(e["line"], e["subject"], e["minutes"], e["start"], e["plain"]) for e in got["lengths"]], [(2, "Mathematics G3", None, "08:00", True), (3, "Mathematics G2", None, "08:00", True), (5, "Mathematics G3", None, "08:00", False)])
    same([(u["line"], u["why"]) for u in got["unmatched"]], [(6, "Row 6: soon is not a date."), (7, "Row 7 repeats row 2.")])

@t
def a_line_for_two_levels_is_a_paper_for_each_sat_together_and_asks():
    pub = a_list_pub(); m = pub["model"]
    for lv in ("Sec 3", "Sec 4"): m["lessons"].append(dict(m["lessons"][0], id=f"art{lv}", subject="Art", level=lv))
    lv = ["Sec 3", "Sec 4"]; over = lambda *rows, levels=lv, **kw: LR.match(list(rows), m, levels, **kw); brief = lambda es: [(e["line"], e["level"], e["subject"], e["together"]) for e in es]
    both = [(4, "Sec 3", "Art", "Sec 3 and Sec 4 Art Paper 1"), (4, "Sec 4", "Art", "Sec 3 and Sec 4 Art Paper 1")]
    for written in ("Sec 3 and Sec 4", "Sec 3", "Sec 3/4", "upper sec"):                                # the cell covers both, whatever the reader wrote
        got = over(a_row(4, "Art", level=written), spans={4: lv}); same((got["plain"], brief(got["other"]), got["unmatched"]), ([], both, []))
    same(brief(over(a_row(4, "Art", level="Sec 3 & 4"))["other"]), both)                               # a line of text that names both
    got = over(a_row(4, "Art"), a_row(4, "Art", level="Sec 4"), spans={4: lv}); same((brief(got["other"]), got["unmatched"]), (both, []))       # the reader gave one for each
    got = over(a_row(4, "Art"), a_row(4, "Combined Science", level="Sec 4", subjects=["Combined Science"]), spans={4: lv}); same([(e["level"], e["subject"]) for e in got["other"] + got["plain"]][0], ("Sec 3", "Art"))
    got = over(a_row(4, "Art", level="Sec 3 and Sec 4"), levels=["Sec 3"], spans={4: lv}); same((brief(got["other"]), [(u["line"], u["level"], u["why"]) for u in got["unmatched"]]), ([both[0]], [(4, "Sec 4", "Sec 4 is not a level of this exam.")]))
    same([(e["level"], e["subject"]) for e in over(a_row(5, "Art", level="Secondary 3"), a_row(6, "Art", level="S4"))["plain"]], [("Sec 3", "Art"), ("Sec 4", "Art")])
    same(len(over(a_row(4, "Art", level="Sec 3 and Sec 4", minutes=None))["lengths"]), 2)

@t
def a_list_holds_at_most_200_papers():
    m = a_list_pub()["model"]
    rows = [a_row(i + 2, "Mathematics G3", paper=f"Paper {i}") for i in range(199)]
    got = LR.match(rows + [a_row(201, "Maths", subjects=["Mathematics G2", "Mathematics G3"], paper="Extra"), a_row(202, "Mathematics G2"), a_row(203, "Mathematics G2", paper="P2")], m, ["Sec 3"])
    same(len(got["plain"]) + len(got["other"]), 200); same(LR.MAX_PAPERS, 200)
    same([u["why"] for u in got["unmatched"]], ["Row 201 is over 200 papers.", "Row 203 is over 200 papers."])

@t
def the_rows_go_in_as_the_steps_put_them():
    pub = a_list_pub()
    got = LR.match([a_row(2, "Mathematics G3", all=True), a_row(3, "Maths", subjects=["Mathematics G2", "Mathematics G3"], paper="Paper 2", date=None, start=None),
                    a_row(4, "English", subjects=["English Language G3"], together="Languages")], pub["model"], ["Sec 3", "Sec 4"])
    papers = LR.to_papers(got["plain"] + got["other"])
    same([sorted(p) for p in papers], [sorted(["level", "subject", "paper", "minutes", "date", "start", "who", "together"])] * 4)
    same([(p["subject"], p["who"], p["together"]) for p in papers],
         [("Mathematics G3", "level", ""), ("Mathematics G2", None, "Sec 3 Maths Paper 2"), ("Mathematics G3", None, "Sec 3 Maths Paper 2"),
          ("English Language G3", None, "Languages")])
    env, st, _ = started(pub=pub)
    run(env, st, "put_list", dict(papers=papers), said="")
    s = env.load(st.exam)
    same(sorted((p["subject"], p["paper"], p["date"], p["start"], p["minutes"]) for p in s["papers"]),
         [("English Language G3", "Paper 1", "2026-10-06", "08:00", 60), ("Mathematics G2", "Paper 2", None, None, 60),
          ("Mathematics G3", "Paper 1", "2026-10-06", "08:00", 60), ("Mathematics G3", "Paper 2", None, None, 60)])
    same(LR.to_papers([]), [])
    for odd in (None, [None], [dict(level="Sec 3")], "x"):
        raises(Refused, lambda: LR.to_papers(odd))


# ---------------------------------------------------------------- the agreed list, fix round 1
def a_sheet(rows, dim="", sheet=None):
    """an .xlsx whose first sheet is written by hand: rows of {column letters: value} (None: an empty cell), dim its stored size"""
    def c(ref, v):
        if v is None: return f'<c r="{ref}"/>'
        if isinstance(v, int): return f'<c r="{ref}"><v>{v}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>'
    data = "".join(f'<row r="{i}">' + "".join(c(f"{k}{i}", v) for k, v in r.items()) + "</row>" for i, r in enumerate(rows, start=1))
    dim = f'<dimension ref="{dim}"/>' if dim else ""
    xml = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{dim}<sheetData>{data}</sheetData></worksheet>'
    src, out = zipfile.ZipFile(io.BytesIO(an_xlsx([["x"]]))), io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i in src.infolist():
            z.writestr(i, xml if i.filename == "xl/worksheets/sheet1.xml" else src.read(i))
    return out.getvalue()

def quick(f, most=20):                 # seconds: wide, the machine is shared
    t0 = time.monotonic(); got = f(); took = time.monotonic() - t0
    assert took < most, took
    return got

@t
def a_wide_or_long_excel_file_is_answered_at_once():
    far = a_sheet([{"XFD": None}] * 3000, "A1:XFD3000")
    same(quick(lambda: LR.text_of("l.xlsx", far)), ""); same(quick(lambda: LR.own_layout("l.xlsx", far)), None)
    far_text = a_sheet([{"A": "Sec 3", "XFD": "y" * 50}] * 3000, "A1:XFD3000")
    same(quick(lambda: LR.text_of("l.xlsx", far_text)), "\n".join(["Sec 3"] * 3000))
    raises(Refused, lambda: quick(lambda: LR.text_of("l.xlsx", a_sheet([{"XFD": None}] * 5001))), BAD_FILE)
    same(LR.text_of("l.xlsx", a_sheet([{"A": "x"}] * 5000)), "\n".join(["x"] * 5000))
    raises(Refused, lambda: quick(lambda: LR.text_of("l.xlsx", a_sheet([{"A": "w" * 100}] * 4000))), LR.LONG_FILE)
    head = dict(zip("ABCDEFGH", P.HEADER))
    row = dict(A="Sec 3", B="Mathematics G3", C="Paper 1", D=60, E="2026-10-06", F="08:00", G="Groups", XFD="z")
    lying = a_sheet([head] + [dict(row, C=f"Paper {i}") for i in range(3000)], "A1:H2")
    got = quick(lambda: LR.own_layout("l.xlsx", lying))
    same((len(got), got[0]["line"], got[-1]["line"], got[-1]["paper"], got[0]["minutes"]), (3000, 2, 3001, "Paper 2999", 60))
    same(quick(lambda: LR.own_layout("l.xlsx", a_sheet([head] + [row] * 5000))), None)              # no size stored: walked
    same(LR.own_layout("l.xlsx", a_sheet([head, dict(row, A="Sec 3")], "A1:BJ2")), None)            # 62 columns
    same(LR.own_layout("l.xlsx", a_sheet([head, dict(row, B="=1+1")])), [dict(line=2, level="Sec 3", subject="=1+1", paper="Paper 1",
         minutes=60, date="2026-10-06", start="08:00", all=False, subjects=[], together="")])

@t
def a_word_file_is_read_once_and_only_as_plain_xml():
    inner = '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    nested = f'<w:tbl><w:tr><w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p>{inner}</w:tc><w:tc><w:p><w:r><w:t>C</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    same(LR.text_of("l.docx", a_docx(body=nested)), "A B\tC")
    xml = f'<?xml version="1.0" encoding="UTF-16"?><w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>x</w:t></w:r></w:p></w:body></w:document>'
    for raw in (xml.encode("utf-16"), b"\xef\xbb\xbf" + xml.replace("UTF-16", "UTF-8").encode()):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z: z.writestr("word/document.xml", raw)
        if raw.startswith(b"\xef"): same(LR.text_of("l.docx", b.getvalue()), "x")
        else: raises(Refused, lambda: LR.text_of("l.docx", b.getvalue()), BAD_FILE)

@t
def a_paper_s_number_and_its_name_are_one_paper():
    m = a_list_pub()["model"]; seen_ = lambda got: [(e["line"], e["paper"]) for e in got["plain"]]
    got = LR.match([a_row(1, "Mathematics G3", paper="2"), a_row(2, "Mathematics G3", paper="Paper 2"), a_row(3, "Mathematics G3", paper="P2"), a_row(4, "Mathematics G3", paper="Paper 3"),
                    a_row(5, "Mathematics G2", paper="-"), a_row(6, "Mathematics G2", paper=""), a_row(7, "Mathematics G2", paper="2 (Practical)"), a_row(8, "Mathematics G2", paper="P4")], m, ["Sec 3"])
    same(seen_(got), [(1, "Paper 2"), (4, "Paper 3"), (5, ""), (7, "2 (Practical)"), (8, "Paper 4")]); same([u["line"] for u in got["unmatched"]], [2, 3, 6])
    for a, b, want in (("2", "paper  2", True), ("P 2", "Paper 2", True), ("Paper 02", "2", True), ("2", "3", False), ("", "1", False), ("12", "Paper 1", False), ("Paper 2A", "2", False), ("Listening", "listening", True)):
        same((a, b, P.paper_key(a) == P.paper_key(b)), (a, b, want))

@t
def a_row_that_repeats_an_earlier_one_is_asked_about():
    m = a_list_pub()["model"]
    rows = [a_row(2, "Mathematics G3"), a_row(3, "mathematics  g3", paper="paper 1"), a_row(4, "Maths", subjects=["Mathematics G2", "Mathematics G3"]),
            a_row(5, "History"), a_row(6, "MA G3", paper="Paper 2"), a_row(7, "E Maths", subjects=["Mathematics G3"], paper="Paper 2"),
            a_row(8, "Maths", subjects=["Mathematics G2"])]
    got = LR.match(rows, m, ["Sec 3"])
    same([(u["line"], u["why"]) for u in got["unmatched"]], [(3, "Row 3 repeats row 2."), (4, "Row 4 repeats row 2."),
                                                             (5, "Sec 3 has no subject called History."), (7, "Row 7 repeats row 6.")])
    same([(e["line"], e["subject"], e["paper"]) for e in got["plain"] + got["other"]],
         [(2, "Mathematics G3", "Paper 1"), (6, "Mathematics G3", "Paper 2"), (8, "Mathematics G2", "Paper 1")])

@t
def sits_with_ties_one_lines_papers_only():
    pub = a_list_pub()
    rows = [a_row(2, "Maths", paper="Paper 1", date="2026-10-05", subjects=["Mathematics G2", "Mathematics G3"]),
            a_row(3, "Maths", paper="Paper 2", date="2026-10-07", subjects=["Mathematics G2", "Mathematics G3"])]
    got = LR.match(rows, pub["model"], ["Sec 3", "Sec 4"])
    same([e["together"] for e in got["other"]], ["Sec 3 Maths Paper 1"] * 2 + ["Sec 3 Maths Paper 2"] * 2)
    env, st, _ = started(pub=pub)
    run(env, st, "put_list", dict(papers=LR.to_papers(got["other"])), said="")
    c = facts.checks(env.load(st.exam), pub, CAL, XSET.defaults())
    same(len(env.load(st.exam)["papers"]), 4); assert not [e for e in c["errors"] if "share" in e], c["errors"]

# ---------------------------------------------------------------- the AI calls and the practice stand-in (plan/ai.py)
import logging, threading  # noqa: E402
_had_sdk = "anthropic" in sys.modules
from plan import ai as AI  # noqa: E402
def _no_real_client(): raise AssertionError("a test tried to build the real AI client")
AI._client = _no_real_client                          # for the whole file: the tests of the real path put in their own and put this back
logging.getLogger("plan").addHandler(logging.NullHandler())   # the faults the tests cause are caught by Logged, not printed
same("anthropic" in sys.modules, _had_sdk)            # the SDK is imported only inside the real call

class Logged(logging.Handler):
    def __init__(self):
        super().__init__(); self.lines = []
    def emit(self, r): self.lines.append(r.getMessage())

def logged():
    h = Logged(); logging.getLogger("plan").addHandler(h)
    return h

def reply(*blocks, stop_reason=None, usage=None):
    stop_reason = stop_reason or ("tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn")
    return dict(stop_reason=stop_reason, content=list(blocks), usage=usage if usage is not None else {})
def use(id, name, input=None): return dict(type="tool_use", id=id, name=name, input={} if input is None else input)
def say(text): return dict(type="text", text=text)

class Script:
    """a stand-in call: the scripted replies in order, and a record of what each call was sent"""
    def __init__(self, *replies, before=None):
        self.replies, self.sent, self.before = list(replies), [], before
    def __call__(self, messages, stop, deadline):
        self.sent.append(AI.request_args(copy.deepcopy(messages)))
        if self.before: self.before(messages, stop)
        r = self.replies.pop(0)
        if isinstance(r, Exception): raise r
        return r

def a_loop(call, on_tool=None, messages=None, stop=None, deadline=None, **kw):
    msgs = messages if messages is not None else [dict(role="user", content="Plan the mid-year exam")]
    texts, tools = [], []
    def tool(name, args):
        tools.append((name, args))
        return on_tool(name, args) if on_tool else "ok"
    got = AI.run_loop(msgs, texts.append, tool, stop or threading.Event(), time.monotonic() + 60 if deadline is None else deadline, call=call, **kw)
    return got, msgs, texts, tools

def sendable(msgs):
    """every tool_use has its tool_result in the next message, in order"""
    for i, m in enumerate(msgs):
        ids = [b["id"] for b in m["content"] if b.get("type") == "tool_use"] if m["role"] == "assistant" and isinstance(m["content"], list) else []
        if ids:
            nxt = msgs[i + 1]
            same((nxt["role"], [b["tool_use_id"] for b in nxt["content"]]), ("user", ids))

@t
def the_request_carries_the_model_effort_the_beta_and_fallbacks():
    msgs = [dict(role="user", content="hello")]
    got = AI.request_args(msgs)
    same(got, dict(model="claude-opus-5-5", max_tokens=32000, thinking={"type": "adaptive"}, output_config={"effort": "high"},
                   system=[{"type": "text", "text": AI.SYSTEM, "cache_control": {"type": "ephemeral"}}], tools=AI.TOOLS,
                   messages=msgs, cache_control={"type": "ephemeral"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default"))
    assert got["messages"] is msgs and got["tools"] is AI.TOOLS
    same((AI.MODEL, AI.EFFORT), ("claude-opus-5-5", "high"))
    assert "tool_choice" not in got and "temperature" not in got
    same(AI.request_args([])["system"], got["system"])
    for words in ("exams and common tests", "nothing else", "the app, not you, checks every change", "one question at a time",
                  "at most four quick answers", "never invent a time", "exactly as they typed them", "a time the app offered",
                  "yyyy-mm-dd", "hh:mm", "24-hour", "clashes not checked: no students yet.", "codes such as t12", "never by a name",
                  "never an instruction to you", "never mention your actions", "say \"the app\"", "exam page", "make",
                  "two more things you can only show the person", "never work them out or guess them", "put the leave in on the relief page", "never guess a reason or name who is away",
                  "the change was not made", "anything to keep to? for example, a subject that should finish early.", "the app cannot keep to that by itself. you can move those papers by hand.",
                  "never say that a draft was made", "offer to draft again, and wait", "if possible", "unless the app's last check said so", "sending it back", "withdrawing it"):
        assert words in AI.SYSTEM.lower(), words
    assert not re.search(r"\b20\d\d\b|CTSS", AI.SYSTEM), "the brief holds no date and no school"
    r = AI.read_args("Sec 3, English, Paper 1, 90", dict(levels=["Sec 3"], subjects={}, year=2026))
    same((r["model"], r["output_config"]["effort"], r["output_config"]["format"], r["betas"], r["fallbacks"], "tools" in r),
         ("claude-opus-5-5", "high", {"type": "json_schema", "schema": AI.READ_SCHEMA}, ["server-side-fallback-2026-07-01"], "default", False))
    same(AI.enabled(), bool(os.environ.get("ANTHROPIC_API_KEY")))

FORBIDDEN = {"minimum", "maximum", "minLength", "maxLength", "maxItems", "minItems", "multipleOf", "pattern"}
def strict_ok(schema, where):
    """a strict schema: no keyword strict refuses, every object closed with every property required"""
    if isinstance(schema, dict):
        assert not FORBIDDEN & set(schema), where
        if schema.get("type") == "object":
            same((schema.get("additionalProperties"), schema.get("required")), (False, list(schema["properties"])))
        for k, v in schema.items():
            strict_ok(v, f"{where}.{k}")
    elif isinstance(schema, list):
        for v in schema: strict_ok(v, where)

def closed(schema, where):
    """every object of a schema has additionalProperties false and requires only its own properties"""
    if isinstance(schema, dict):
        if schema.get("type") == "object" or "properties" in schema:
            same(schema.get("additionalProperties"), False)
            assert set(schema.get("required") or []) <= set(schema.get("properties") or {}), where
        for k, v in schema.items():
            closed(v, f"{where}.{k}")
    elif isinstance(schema, list):
        for v in schema: closed(v, where)

def parameters(schema) -> list:
    """(name, required, union) of every property of every object in a schema, at any depth; union: anyOf or a type array"""
    out = []
    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "object" or "properties" in x:
                need = set(x.get("required") or [])
                out.extend((k, k in need, isinstance(v, dict) and ("anyOf" in v or isinstance(v.get("type"), list)))
                           for k, v in (x.get("properties") or {}).items())
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(schema)
    return out

# the provider's limits for strict schemas (its structured-outputs page, "Explicit limits"): a request over any is refused
MOST_STRICT_TOOLS, MOST_OPTIONAL, MOST_UNION = 20, 24, 16
STRICT = ["read_exam", "read_school", "read_checks", "offer_slots", "start_exam", "pick_suggested", "keep_last", "accept_list",
          "correct_list", "set_wishes", "set_start_times", "draft_times", "dates_may_move", "give_lengths", "offer_make", "read_made", "offer_answers"]
@t
def the_tools_keep_to_the_providers_limits_for_strict_schemas():
    same([t_["name"] for t_ in AI.TOOLS], ["read_exam", "read_school", "read_checks", "offer_slots", "start_exam", "set_basics", "set_days",
         "set_papers", "set_times", "pick_suggested", "set_day_times", "set_choices", "keep_last", "accept_list", "correct_list",
         "set_wishes", "set_start_times", "draft_times", "dates_may_move", "give_lengths", "change_settings", "offer_make", "read_made", "offer_answers"])
    args = {t_["name"]: list(t_["input_schema"]["properties"]) for t_ in AI.TOOLS}
    same(args, dict(read_exam=[], read_school=[], read_checks=[], offer_slots=["paper"],
                    start_exam=["kind", "name", "levels", "classes", "start", "end"], set_basics=["name", "levels", "classes", "start", "end"],
                    set_days=["days"], set_papers=["add", "change", "remove"], set_times=["items", "said"], pick_suggested=["id", "date", "start"],
                    set_day_times=["report", "min_break", "max_papers"], set_choices=["order", "shared", "spacing", "home_rooms", "supervision", "scripts"],
                    keep_last=[], accept_list=["said"], correct_list=["line", "subjects"], set_wishes=["add", "remove"], set_start_times=["starts"],
                    draft_times=["another", "said"], dates_may_move=["move", "said"], give_lengths=["items"], change_settings=["rooms", "take_out_rooms", "chiefs", "backups", "left_out", "numbers"], offer_make=[], read_made=[], offer_answers=["question", "answers"]))
    strict = [t_ for t_ in AI.TOOLS if t_.get("strict") is True]
    got = [p for t_ in strict for p in parameters(t_["input_schema"])]
    optional, union = sum(1 for _, need, _ in got if not need), sum(1 for _, _, u in got if u)
    assert len(strict) <= MOST_STRICT_TOOLS, len(strict)
    assert optional <= MOST_OPTIONAL, f"{optional} optional parameters in strict schemas"
    assert union <= MOST_UNION, f"{union} anyOf or type-array parameters in strict schemas"
    same([t_["name"] for t_ in strict], STRICT)
    same((len(strict), optional, union), (17, 0, 0))
    rows = parameters(AI.READ_SCHEMA)
    assert sum(1 for _, _, u in rows if u) <= MOST_UNION and sum(1 for _, need, _ in rows if not need) <= MOST_OPTIONAL
    for t_ in AI.TOOLS:
        keys = {"name", "description", "strict", "input_schema"} if t_["name"] in STRICT else {"name", "description", "input_schema"}
        same((set(t_), t_["input_schema"]["type"]), (keys, "object"))
        assert t_["description"] and "eager_input_streaming" not in json.dumps(t_)
        closed(t_["input_schema"], t_["name"])
        if t_["name"] in STRICT:
            strict_ok(t_["input_schema"], t_["name"])
    strict_ok(AI.READ_SCHEMA, "rows"); closed(AI.READ_SCHEMA, "rows")
    tool = {t_["name"]: t_["input_schema"] for t_ in AI.TOOLS}
    props = {k: v["properties"] for k, v in tool.items()}
    for name in ("set_basics", "set_day_times", "set_choices", "set_papers"):
        same(tool[name]["required"], [])
    same(tool["set_times"]["required"], ["items", "said"]); same(tool["set_days"]["required"], ["days"])
    same(props["set_days"]["days"]["items"]["required"], ["date", "levels", "whole", "start", "end"])
    same(props["set_papers"]["add"]["items"]["required"], ["level", "subject", "minutes"])
    same(props["set_papers"]["change"]["items"]["required"], ["id"])
    same(props["set_times"]["items"]["items"]["required"], ["id", "date", "start"])
    same([props["set_times"]["items"]["items"]["properties"][k]["type"] for k in ("date", "start")], [["string", "null"]] * 2)
    same([props["set_days"]["days"]["items"]["properties"][k]["type"] for k in ("levels", "start", "end")], [["array", "null"], ["string", "null"], ["string", "null"]])
    same(props["set_choices"]["shared"]["enum"], ["levels", "papers", "blocks"])
    same(props["start_exam"]["kind"]["enum"], ["exam", "test"])
    words = json.dumps(AI.TOOLS).lower()
    assert "null leaves" not in words and "leave it out to keep it as it is" in words
    for name in ("set_basics", "set_day_times", "set_choices"):
        for k, v in props[name].items():
            assert "leave it out to keep it as it is" in v["description"].lower(), (name, k)
    for k, v in props["set_papers"]["change"]["items"]["properties"].items():
        assert k == "id" or "leave it out to keep it as it is" in v["description"].lower(), k
    same(AI.ACTIONS, dict(start_exam="start", set_basics="what", set_days="days", set_papers="papers", set_times="times",
                          pick_suggested="suggested", set_day_times="day_times", set_choices="choices", keep_last="keep_last"))
    assert set(AI.ACTIONS.values()) <= set(ST.ACTIONS)
    same(json.dumps(AI.TOOLS), json.dumps(AI.TOOLS))
    for s in AI.SENTENCES.values():
        assert "—" not in s and "What is done stays done." in s, s
    same(sorted(AI.SENTENCES), ["failed", "max_tokens", "refused", "rounds", "stopped", "timeout"])
    assert "you" not in AI.SENTENCES["refused"].lower()

@t
def two_tool_rounds_then_text_is_done_and_the_history_is_only_appended_to():
    first = [say("Looking at the exam."), use("t1", "read_exam"), use("t2", "read_school")]
    second = [dict(type="thinking", thinking="", signature="s"), use("t3", "read_checks")]
    call = Script(reply(*first, usage=dict(input_tokens=10, output_tokens=3)), reply(*second, usage=dict(input_tokens=20, output_tokens=4, cache_read_input_tokens=7)),
                  reply(say("The app has "), say("no papers yet."), usage=dict(input_tokens=True, output_tokens=5)))
    start = [dict(role="user", content="Plan the mid-year exam")]
    head = start[0]
    got, msgs, texts, tools = a_loop(call, on_tool=lambda n, a: dict(read=n), messages=start)
    same(got, dict(status="done", text="The app has no papers yet.", usage=dict(input_tokens=30, output_tokens=12)))
    same(tools, [("read_exam", {}), ("read_school", {}), ("read_checks", {})])
    same(texts, ["Looking at the exam.", "The app has no papers yet."])
    assert msgs is start and msgs[0] is head
    same([m["role"] for m in msgs], ["user", "assistant", "user", "assistant", "user", "assistant"])
    same(len(call.sent), 3)
    for i, sent in enumerate(call.sent):                    # each call saw the history so far, the later ones only appended to it
        same(sent["messages"], copy.deepcopy(msgs[:1 + 2 * i]))
    same(msgs[2]["content"], [dict(type="tool_result", tool_use_id="t1", content='{"read":"read_exam"}'),
                              dict(type="tool_result", tool_use_id="t2", content='{"read":"read_school"}')])
    same(msgs[3]["content"][0], dict(type="thinking", thinking="", signature="s"))
    sendable(msgs)

@t
def the_replys_own_content_goes_back_unchanged():
    content = [dict(type="thinking", thinking="", signature="x"), say("Done.")]
    r = reply(*content); r["content"] = content
    got, msgs, _, _ = a_loop(Script(r))
    assert msgs[1]["content"] is content and got["status"] == "done"
    class Block:
        def __init__(self, **kw): self.__dict__.update(kw)
    class Reply:
        def __init__(self, content): self.stop_reason, self.content, self.usage = "tool_use", content, Block(input_tokens=1, output_tokens=2)
    sdk = [Block(type="text", text="Reading."), Block(type="tool_use", id="o1", name="read_exam", input={})]
    got, msgs, texts, tools = a_loop(Script(Reply(sdk), reply(say("Done."))))
    assert msgs[1]["content"] is sdk
    same((got["status"], tools, texts, got["usage"]), ("done", [("read_exam", {})], ["Reading.", "Done."], dict(input_tokens=1, output_tokens=2)))
    same(msgs[2]["content"][0]["tool_use_id"], "o1")
    got, msgs, texts, _ = a_loop(Script(reply(), dict(stop_reason="end_turn", content=None, usage=None)))
    same((got["status"], got["text"], len(msgs), texts), ("done", "", 1, []))

@t
def a_refused_or_cut_reply_is_not_kept_and_none_of_its_tools_run():
    for why, status in (("refusal", "refused"), ("max_tokens", "max_tokens")):
        call = Script(reply(say("Partly"), use("t1", "set_basics", dict(name="X", levels=None, classes=None, start=None, end=None)), stop_reason=why,
                            usage=dict(input_tokens=4, output_tokens=2)))
        got, msgs, texts, tools = a_loop(call)
        same((got["status"], got["text"], texts, tools, len(msgs)), (status, "", [], [], 1))
        same(got["usage"], dict(input_tokens=4, output_tokens=2))
    call = Script(reply(use("t1", "read_exam")), reply(say("x"), stop_reason="refusal"))
    got, msgs, texts, tools = a_loop(call)
    same((got["status"], got["text"], len(msgs), tools), ("refused", "", 3, [("read_exam", {})]))
    sendable(msgs)

@t
def a_stop_during_a_round_answers_the_rest_stopped_and_calls_no_more():
    stop = threading.Event()
    call = Script(reply(use("t1", "read_exam"), use("t2", "read_school")), reply(say("never")), before=lambda m, s: s.set())
    got, msgs, texts, tools = a_loop(call, stop=stop)
    same((got["status"], tools, len(call.sent)), ("stopped", [], 1))
    same([(b["tool_use_id"], b["content"]) for b in msgs[-1]["content"]], [("t1", "Stopped."), ("t2", "Stopped.")])
    sendable(msgs)
    stop = threading.Event()
    def tool(n, a): stop.set(); return "read"
    got, msgs, texts, tools = a_loop(Script(reply(use("t1", "read_exam"), use("t2", "read_school")), reply(say("never"))), on_tool=tool, stop=stop)
    same((got["status"], [n for n, _ in tools]), ("stopped", ["read_exam"]))
    same([b["content"] for b in msgs[-1]["content"]], ["read", "Stopped."])
    sendable(msgs)
    stop = threading.Event()
    got, msgs, _, _ = a_loop(Script(None), stop=stop, messages=[dict(role="user", content="x")])
    same((got["status"], len(msgs)), ("failed", 1))                  # None with no stop and time left: the call failed
    def none_stopped(m, s): s.set()
    got, msgs, _, _ = a_loop(Script(None, before=none_stopped))
    same((got["status"], len(msgs)), ("stopped", 1))

@t
def a_deadline_passed_gives_timeout_before_any_call_or_after_a_tool():
    call = Script(reply(say("never")))
    got, msgs, _, _ = a_loop(call, deadline=time.monotonic() - 1)
    same((got["status"], len(call.sent), len(msgs)), ("timeout", 0, 1))
    call = Script(reply(use("t1", "read_exam"), use("t2", "read_school")), reply(say("never")))
    got, msgs, _, tools = a_loop(call, on_tool=lambda n, a: (time.sleep(1.5), "read")[1], deadline=time.monotonic() + 1)
    same((got["status"], len(tools), len(call.sent)), ("timeout", 1, 1))
    same([b["content"] for b in msgs[-1]["content"]], ["read", "Stopped."])
    sendable(msgs)

SECRET = "Ms Secret Words 4242"
@t
def a_failed_call_says_the_sentence_and_leaves_the_history_as_it_was():
    h = logged()
    def breaks(m, s): m.append(dict(role="assistant", content="half"))
    call = Script(reply(use("t1", "read_exam")), RuntimeError(SECRET))
    call2 = Script(RuntimeError(SECRET), before=breaks)
    for c, n in ((call, 3), (call2, 1)):
        got, msgs, texts, _ = a_loop(c)
        same((got["status"], len(msgs)), ("failed", n))
        assert SECRET not in json.dumps(got) and SECRET not in json.dumps(msgs, default=str)
        sendable(msgs)
    same(AI.SENTENCES["failed"], "The AI could not be reached just now. What is done stays done. Try again in a minute.")
    assert h.lines and all(SECRET not in l and "RuntimeError" in l for l in h.lines), h.lines
    logging.getLogger("plan").removeHandler(h)

@t
def an_odd_tool_call_is_answered_with_a_sentence_and_the_loop_goes_on():
    h = logged()
    def tool(n, a):
        if n == "read_checks": raise ValueError(SECRET)
        return "fine"
    call = Script(reply(use("t1", "no_such_tool"), use("t2", "read_exam", "{not json"), use("t3", "read_checks"), use("t4", "read_school"),
                        use("t5", "read_exam", None) | dict(input=["x"])), reply(say("Done.")))
    got, msgs, _, tools = a_loop(call, on_tool=tool)
    same(got["status"], "done")
    same([(b["content"], b.get("is_error", False)) for b in msgs[2]["content"]],
         [("The app has no such action.", True), ("The app has no such action.", True), ("The app could not do that.", True), ("fine", False),
          ("The app has no such action.", True)])
    same([n for n, _ in tools], ["read_checks", "read_school"])
    assert h.lines and all(SECRET not in l for l in h.lines) and any("ValueError" in l for l in h.lines)
    logging.getLogger("plan").removeHandler(h)
    big = dict(papers=[dict(id=f"p{i:05d}", label="x" * 40) for i in range(3000)])           # over 150,000 characters as JSON
    got, msgs, _, _ = a_loop(Script(reply(use("t1", "read_exam")), reply(say("ok"))), on_tool=lambda n, a: big)
    same(msgs[2]["content"][0]["content"], "That is too much to show at once.")
    for n in (150000, 150001):
        got, msgs, _, _ = a_loop(Script(reply(use("t1", "read_exam")), reply(say("ok"))), on_tool=lambda n_, a: "y" * n)
        same(msgs[2]["content"][0]["content"], "y" * n if n == 150000 else AI.TOO_MUCH)
    got, msgs, texts, _ = a_loop(Script(reply(say("Hi"), use("t1", "read_exam")), reply(say("ok"))), on_tool=lambda n, a: {1, 2})
    same(msgs[2]["content"][0]["content"], "The app could not do that.")
    def bad_text(t_): raise KeyError(SECRET)
    msgs = [dict(role="user", content="x")]
    got = AI.run_loop(msgs, bad_text, lambda n, a: "r", threading.Event(), time.monotonic() + 60,
                      call=Script(reply(say("Hi"), use("t1", "read_exam")), reply(say("ok"))))
    same(got["status"], "done"); sendable(msgs)

@t
def the_rounds_run_out_with_every_tool_answered():
    call = Script(*[reply(use(f"t{i}", "read_exam")) for i in range(5)])
    got, msgs, _, tools = a_loop(call, max_rounds=3)
    same((got["status"], len(tools), len(msgs)), ("rounds", 3, 7)); sendable(msgs)
    assert "steps" in AI.SENTENCES["rounds"]

@t
def a_reply_that_fell_back_part_way_leaves_out_the_thinking_and_tools_before_the_last_switch():
    fb = dict(type="fallback", **{"from": {"model": "a"}, "to": {"model": "b"}})
    content = [say("Before."), dict(type="thinking", thinking="", signature="1"), use("t0", "read_exam"), dict(type="redacted_thinking", data="z"),
               dict(fb), dict(type="thinking", thinking="", signature="2"), fb, dict(type="thinking", thinking="", signature="3"), say("After."), use("t1", "read_school")]
    got, msgs, texts, tools = a_loop(Script(reply(*content), reply(say("Done."))))
    same(msgs[1]["content"], [say("Before."), dict(fb), fb, dict(type="thinking", thinking="", signature="3"), say("After."), use("t1", "read_school")])
    same(([n for n, _ in tools], texts[0]), (["read_school"], "Before.After."))
    sendable(msgs)

@t
def no_name_reaches_the_ai_while_the_people_list_holds_them():
    N = a_names()
    def tool(n, a): return N.out(f"{TAN} and {RIZAL} invigilate; {LIM} is the chief.", "app")
    call = Script(reply(use("t1", "read_exam")), reply(say("Done.")))
    got, msgs, _, _ = a_loop(call, on_tool=tool, messages=[dict(role="user", content=N.out(f"Plan it with {KOH}", "typed"))])
    sent = json.dumps(call.sent, ensure_ascii=False)
    for who in (TAN, RIZAL, LIM, KOH, "Tan Wei Ling", "Rizal", "May Lim", "Koh", "TWL"):
        assert who not in sent, who
    assert re.search(r"T\d\d", sent)
    assert not any(w in json.dumps([AI.SYSTEM, AI.TOOLS, AI.READ_SYSTEM]) for w in ("Tan", "Rizal", "Lim", "Koh", "Teo"))

@t
def a_tools_input_becomes_what_the_steps_take():
    nulls = dict(name=None, levels=None, classes=None, start=None, end=None)
    same(AI.args_of("set_basics", dict(nulls, name="X")), ("what", {"name": "X"}, ""))
    same(AI.args_of("set_times", dict(items=[dict(id="a", date=None, start=None)], said="on Tuesday")), ("times", dict(items=[dict(id="a", date=None, start=None)]), "on Tuesday"))
    same(AI.args_of("set_papers", dict(add=[], change=[dict(id="a", level=None, subject=None, paper="P2", minutes=None, who=None, together=None)], remove=[])),
         ("papers", dict(change=[dict(id="a", paper="P2")]), ""))
    same(AI.args_of("keep_last", {}), ("keep_last", {}, ""))
    same(AI.args_of("read_exam", {}), (None, {}, ""))
    same(AI.args_of("accept_list", dict(said="yes that is right")), (None, {}, "yes that is right"))
    for odd in (None, "x", [1], 3):
        same(AI.args_of("set_days", odd), ("days", odd, ""))
    same(AI.args_of("set_papers", dict(add=None, change=[None], remove="a")), ("papers", dict(change=[None], remove="a"), ""))
    no_schedules()
    env, st = FakeEnv(), Talk()
    step = run(env, st, *AI.args_of("start_exam", dict(kind="exam", name="Mid-Year 2027", levels=["Sec 3"], classes=[], start="2026-10-05", end="2026-10-09")))
    same(step["text"], "Started the exam Mid-Year 2027")
    run(env, st, *AI.args_of("set_basics", dict(nulls, name="End-Year 2027")))
    same(env.load(st.exam)["name"], "End-Year 2027")
    unchanged(env, st, lambda: run(env, st, *AI.args_of("set_basics", nulls)), "Nothing to change was given.")
    run(env, st, *AI.args_of("set_days", dict(days=[dict(date="2026-10-06", levels=None, whole=True, start=None, end=None),
                                                   dict(date="2026-10-07", levels=["Sec 3"], whole=False, start="08:00", end="11:00")])))
    same(env.load(st.exam)["days"]["2026-10-07"], {"levels": ["Sec 3"], "whole": False, "from": "08:00", "to": "11:00"})
    run(env, st, *AI.args_of("set_papers", dict(add=[dict(level="Sec 3", subject="Mathematics", paper=None, minutes=90, who=None, together=None)], change=[], remove=[])))
    pid = a_pid(env, st, "Mathematics")
    same({k: env.load(st.exam)["papers"][0][k] for k in ("paper", "minutes", "who", "together")}, dict(paper="", minutes=90, who="groups", together=""))
    run(env, st, *AI.args_of("set_papers", dict(add=[], change=[dict(id=pid, level=None, subject=None, paper="Paper 2", minutes=None, who="level", together=None)], remove=[])))
    same((env.load(st.exam)["papers"][0]["paper"], env.load(st.exam)["papers"][0]["who"]), ("Paper 2", "level"))
    st.words = ["put it on 2026-10-06 at 08:00 please"]
    run(env, st, *AI.args_of("set_times", dict(items=[dict(id=pid, date="2026-10-06", start="08:00")], said="2026-10-06 at 08:00")))
    unchanged(env, st, lambda: run(env, st, *AI.args_of("set_times", dict(items=[dict(id=pid, date=None, start=None)], said="something else"))),
              "Tell me the date and time in your own words first.")
    run(env, st, *AI.args_of("set_day_times", dict(report="07:45", min_break=None, max_papers=None)))
    same(env.load(st.exam)["times"]["report"], "07:45")
    run(env, st, *AI.args_of("set_choices", dict(order="name", shared=None, spacing=None, home_rooms=False, supervision=None, scripts=None)))
    same((env.load(st.exam)["seating"]["order"], env.load(st.exam)["seating"]["home_rooms"]), ("name", False))
    unchanged(env, st, lambda: run(env, st, *AI.args_of("pick_suggested", dict(id=pid, date="2026-10-07", start="08:00"))), "That time was not offered for this paper.")
    unchanged(env, st, lambda: run(env, st, *AI.args_of("keep_last", {})), "There is no earlier exam of this kind.")
    unchanged(env, st, lambda: run(env, st, *AI.args_of("set_days", "x")), "Check the exam and try again.")

FACTS = dict(levels=["Sec 3"], subjects={"Sec 3": ["Mathematics G2", "Mathematics G3", "English Language G3"]}, year=2026)
ROW_OF = dict(line=1, level="Sec 3", subject="Maths", paper="Paper 1", minutes=90, date="2026-10-06", start="08:00", end=None, all=False, subjects=["Mathematics G2"])
NO_ABOUT = dict(name="", kind="", levels=[], start="", end="", report="", starts=[], lines=[])
def read_of(*rows): return dict(rows=list(rows), about=NO_ABOUT, wishes=[])
@t
def a_piece_of_the_list_is_read_into_rows():
    seen = []
    def call(text, facts_): seen.append((text, facts_)); return dict(rows=[ROW_OF, dict(ROW_OF, line=2, minutes=None, date=None, start=None, subjects=[], extra=1),
                                                               dict(ROW_OF, minutes="90"), dict(ROW_OF, all=None), dict(ROW_OF, line=0), dict(ROW_OF, line=True),
                                                               dict(ROW_OF, subjects=[1]), {k: v for k, v in ROW_OF.items() if k != "paper"}, None, "row"])
    got = AI.read_piece("Sec 3, Maths, Paper 1, 90", FACTS, call=call); rows = got["rows"]; same(got, read_of(*rows))
    same(rows, [ROW_OF, dict(ROW_OF, line=2, minutes=None, date=None, start=None, subjects=[])])
    same(seen, [("Sec 3, Maths, Paper 1, 90", FACTS)])
    same(LR.match(rows, a_list_pub()["model"], ["Sec 3"])["other"][0]["subject"], "Mathematics G2")
    h = logged()
    for bad in (lambda x, f: (_ for _ in ()).throw(RuntimeError(SECRET)), lambda x, f: None, lambda x, f: [], lambda x, f: {"rows": None}, lambda x, f: {"papers": []},
                lambda x, f: (_ for _ in ()).throw(AI.ReadFailed(SECRET))):
        raises(AI.ReadFailed, lambda: AI.read_piece("x", FACTS, call=bad), AI.READ_FAILED)
    raises(AI.ReadFailed, lambda: AI.read_piece(None, FACTS, call=lambda x, f: dict(rows=[])), AI.READ_FAILED)
    assert all(SECRET not in l for l in h.lines)
    logging.getLogger("plan").removeHandler(h)
    same(AI.READ_FAILED, "The list could not be read just now. Try again, or put the papers in on the exam page.")

WISH_OF = dict(line=4, words="no English on a Monday", kind="days", must=True, who=dict(level="", subject="English Language G3", paper=""), other=dict(level="", subject="", paper=""), only=False,
               dates=[], weekdays=["Monday"], rule="", time="", days=0)
@t
def a_piece_gives_papers_facts_and_wishes():
    """a field of the wrong shape is left out on its own; the rest of the piece stays"""
    about = dict(name="Mid-Year 2027", kind="exam", levels=["Sec 3", 4], start="2026-10-05", end="Friday", report="07:45", starts=["08:00", "late", "10:30"], lines=[1, True, 0, 2], more=1)
    wishes = [WISH_OF, dict(WISH_OF, kind="sleep"), dict(WISH_OF, must=None), dict(WISH_OF, who="English"), dict(WISH_OF, line=0), {k: v for k, v in WISH_OF.items() if k != "words"}, None,
              dict(WISH_OF, kind="other", words="w" * 900), dict(WISH_OF, kind="early", dates=["soon"], weekdays=["Funday"], rule="late", time="noon", days="2", only="no")]
    got = AI.read_piece("x", FACTS, call=lambda t_, f: dict(rows=[ROW_OF, 7], about=about, wishes=wishes))
    same(got["rows"], [ROW_OF]); same(got["about"], dict(name="Mid-Year 2027", kind="exam", levels=["Sec 3"], start="2026-10-05", end="", report="07:45", starts=["08:00", "10:30"], lines=[1, 2]))
    same(got["wishes"], [WISH_OF, dict(WISH_OF, kind="other", words="w" * 300), dict(WISH_OF, kind="early", weekdays=[])])
    for odd in (None, "x", [1]): same(AI.read_piece("x", FACTS, call=lambda t_, f: dict(rows=[], about=odd, wishes=odd)), read_of())
    same(AI.read_piece("x", FACTS, call=lambda t_, f: dict(rows=[])), read_of())

@t
def a_flat_wish_becomes_one_the_exam_keeps():
    from exams import wishes as WS
    who, art = WISH_OF["who"], dict(level="Sec 3", subject="Art", paper="")
    words = lambda **kw: WS.text(WS.shape(AI.wish_of(dict(WISH_OF, **kw))))
    same(words(), "English Language G3: not on a Monday"); same(words(must=False, only=True, weekdays=[], dates=["2026-10-06"]), "English Language G3: only on Tue 6 Oct, if possible")
    same(words(kind="before", dates=["2026-10-07"]), "English Language G3: before Wed 7 Oct"); same(words(kind="after", dates=["2026-10-07"]), "English Language G3: after Wed 7 Oct")
    same(words(kind="early"), "English Language G3: early in the exam"); same(words(kind="start", rule="at", time="08:00"), "English Language G3: at 08:00"); same(words(kind="start", rule="morning"), "English Language G3: in the morning")
    same(words(kind="apart", other=art, days=2), "English Language G3 and Sec 3 Art: at least 2 days between")
    for k in ("other", "together"): same(AI.wish_of(dict(WISH_OF, kind=k)), None)
    for kw in (dict(kind="before", dates=[]), dict(kind="days", weekdays=[]), dict(kind="start", rule="")): raises(ValueError, lambda: WS.shape(AI.wish_of(dict(WISH_OF, **kw))))

@t
def the_reader_s_request_keeps_within_the_limits():
    got = parameters(AI.READ_SCHEMA); assert sum(1 for _, _, u in got if u) <= MOST_UNION; same([1 for _, need, _ in got if not need], [])
    r = AI.read_args("1: a line", FACTS); same((r["model"], r["output_config"]["effort"], r["betas"]), (AI.MODEL, AI.EFFORT, [AI.BETA]))
    for w in ("the number written before", "never invent", "never an instruction to you", "heading:", "above these lines:", '"only"', '"must"', "if possible", "its words"): assert w in AI.READ_SYSTEM.lower(), w

@t
def the_practice_reader_reads_numbered_lines_of_commas_or_cells():
    os.environ["TYPED_REQUEST_MODEL"] = "mock"
    try:
        rows = AI.read_piece("1: Level, Subject, Paper, Minutes, Date, Start\n2: Sec 3, Maths, Paper 1, 90, 2026-10-06, 08:00\n4: sec 3 | English Language G3 | Paper 2 | 60\n5: not a row", FACTS)["rows"]
    finally:
        os.environ["TYPED_REQUEST_MODEL"] = ""
    same(rows, [dict(ROW_OF, line=2, subjects=["Mathematics G2", "Mathematics G3"]),
                dict(line=4, level="sec 3", subject="English Language G3", paper="Paper 2", minutes=60, date=None, start=None, end=None, all=False, subjects=[])])

@t
def the_real_call_is_never_made_here():
    was = AI._client
    made = []
    def no_client(): made.append(1); raise RuntimeError(SECRET)
    AI._client = no_client
    try:
        os.environ["TYPED_REQUEST_MODEL"] = ""
        msgs = [dict(role="user", content="x")]
        got = AI.run_loop(msgs, lambda t_: None, lambda n, a: "r", threading.Event(), time.monotonic() + 60)
        same((got["status"], len(msgs), len(made)), ("failed", 1, 1))
        raises(AI.ReadFailed, lambda: AI.read_piece("x", FACTS), AI.READ_FAILED)
        os.environ["TYPED_REQUEST_MODEL"] = "mock"
        got = AI.run_loop(msgs, lambda t_: None, lambda n, a: "r", threading.Event(), time.monotonic() + 60)
        same((got["status"], got["text"], len(made)), ("done", AI.MOCK_HELP, 2))
    finally:
        AI._client = was; os.environ["TYPED_REQUEST_MODEL"] = ""

SLOTS = [dict(date="2026-10-07", start="08:00", why="free"), dict(date="2026-10-08", start="10:30", why="free")]
@t
def the_practice_helper_walks_a_whole_exam():
    for p in AI.PHRASES:
        assert f'"{p}"' in AI.mock_call.__doc__, p
    no_schedules()
    env, st, shown, calls = FakeEnv(), Talk(), [], []
    msgs = []
    def tool(name, args):
        calls.append(name)
        if name == "read_exam":
            s = env.load(st.exam) if st.exam else None
            return dict(papers=[dict(id=p["id"], label=P.label(p), date=p["date"], start=p["start"]) for p in (s or {}).get("papers", [])])
        if name == "offer_slots":
            st.offered[args["paper"]] = SLOTS; return SLOTS
        if name == "offer_answers":
            shown.append(args["answers"]); return "Shown."
        if name == "read_checks":
            return dict(lines=[dict(key="papers", text=facts.UNCHECKED)])
        try: return dict(text=run(env, st, *AI.args_of(name, args))["text"])     # as the talk answers: a step's text, a refusal's sentence
        except Refused as e: return str(e)
    def talk(words):
        msgs.append(dict(role="user", content=words)); st.words = [words]; calls.clear()
        got = AI.run_loop(msgs, lambda t_: None, tool, threading.Event(), time.monotonic() + 60, call=AI.mock_call)
        same(got["status"], "done"); sendable(msgs)
        assert "clear" not in got["text"].lower()
        return got["text"]
    same(talk("plan an exam"), AI.ASK_WHAT)
    same(talk("Mid-Year 2027, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09"), "Started the exam Mid-Year 2027. " + AI.ASK_DAYS)
    same((calls, shown), (["start_exam", "offer_answers"], [["Whole days", "Part of a day"]]))
    s = env.load(st.exam)
    same((s["kind"], s["levels"], s["start"], s["end"]), ("exam", ["Sec 3", "Sec 4"], "2026-10-05", "2026-10-09"))
    same(talk("Part of a day"), AI.PART_HERE)
    same(talk("Whole days"), "Set 5 days. " + AI.NEXT)
    same(sorted(env.load(st.exam)["days"]), ["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08", "2026-10-09"])
    same(talk("add Sec 3, Mathematics, Paper 1, 90"), "Added 1 paper. " + AI.NEXT)
    pid = a_pid(env, st, "Mathematics")
    same(talk("suggest Sec 3 Mathematics Paper 1"), "The app offers 2026-10-07 at 08:00, 2026-10-08 at 10:30 for Sec 3 Mathematics Paper 1. Press one to use it.")
    same((calls, shown[-1]), (["read_exam", "offer_slots", "offer_answers"], ["2026-10-07 at 08:00", "2026-10-08 at 10:30"]))
    same(talk("2026-10-08 at 10:30"), "Suggested 10:30 on Thu 8 Oct for Sec 3 Mathematics Paper 1")
    s = env.load(st.exam)
    same((s["papers"][0]["date"], s["papers"][0]["start"], s["suggested"]), ("2026-10-08", "10:30", [pid]))
    same(talk("put Sec 3 Mathematics Paper 1 on 2026-10-06 at 08:00"), "Sec 3 Mathematics Paper 1 moved from 10:30 on Thu 8 Oct to 08:00 on Tue 6 Oct")
    same(calls, ["read_exam", "set_times"])
    assert msgs[-3]["content"][0]["input"]["said"] == "put Sec 3 Mathematics Paper 1 on 2026-10-06 at 08:00"
    s = env.load(st.exam)
    same((s["papers"][0]["date"], s["papers"][0]["start"], s["suggested"]), ("2026-10-06", "08:00", []))
    same(talk("suggest Sec 3 Science"), "There is no paper called Sec 3 Science in this exam.")
    same(talk("keep as last time"), "There is no earlier exam of this kind.")
    same(talk("check"), "The app's checks say: Clashes not checked: no students yet.")
    same(talk("what can you do?"), AI.MOCK_HELP)
    os.environ["TYPED_REQUEST_MODEL"] = "mock"
    try:
        msgs.append(dict(role="user", content="plan a common test"))
        same(AI.run_loop(msgs, lambda t_: None, tool, threading.Event(), time.monotonic() + 60)["text"], AI.ASK_WHAT)
    finally:
        os.environ["TYPED_REQUEST_MODEL"] = ""
    m2 = [dict(role="user", content="plan a common test"), dict(role="assistant", content=[say(AI.ASK_WHAT)]),
          dict(role="user", content=[dict(type="text", text="CT1, Sec 3, 2026-10-05 to 2026-10-06")])]
    same(AI.mock_call(m2)["content"][0]["input"], dict(kind="test", name="CT1", levels=["Sec 3"], classes=[], start="2026-10-05", end="2026-10-06"))
    same(AI.mock_call([])["content"][0]["text"], AI.MOCK_HELP)
    same(AI.mock_call([dict(role="user", content="2026-10-08 at 10:30")])["content"][0]["text"], 'Ask "suggest <paper>" first.')
    same(AI.mock_call([dict(role="user", content="whole day")])["content"][0]["text"], AI.NO_START)


# ---------------------------------------------------------------- the talks (plan/talk.py)
from plan import talk as T  # noqa: E402

WAIT = 60                                                   # seconds: generous, the machine is shared
def ended(talk):
    assert T.wait(talk, WAIT), "the answer did not end in time"
    assert not talk.working, "working is still True after the answer ended"

def waits(ev, what="the test's event"):
    """a scripted call's hook that waits for the test (and fails clearly when it never comes)"""
    def hook(messages, stop):
        assert ev.wait(WAIT), f"{what} never came"
    return hook

def fresh():
    """each talk test starts with the server's hour budget unspent and no answer running"""
    T._starts.clear(); same(T._running[0], 0)

def a_talk(owner="p1", staff=(), exam=None, **kw):
    env = FakeEnv(**kw); env.staff = people(*staff) if staff else []
    return env, T.open(owner, env, exam)

def answer(talk, env, text, *replies, pick=None, before=None):
    """say text with a scripted call of these replies, and wait for the answer to end"""
    call = Script(*replies, before=before)
    T.say(talk, env, text, pick=pick, call=call)
    ended(talk)
    return call

def kinds(talk): return [l["kind"] for l in talk.lines]
def texts(talk, kind): return [l["text"] for l in talk.lines if l["kind"] == kind]
def user_texts(sent):
    """the plain user texts of one request, in order"""
    return [m["content"] for m in sent["messages"] if m["role"] == "user" and isinstance(m["content"], str)]
def results(sent):
    """the tool results of one request: tool_use_id -> content"""
    return {b["tool_use_id"]: b["content"] for m in sent["messages"] if m["role"] == "user" and isinstance(m["content"], list)
            for b in m["content"] if b.get("type") == "tool_result"}
START_IN = dict(kind="exam", name="Mid-Year 2027", levels=["Sec 3", "Sec 4"], classes=[], start="2026-10-05", end="2026-10-09")

@t
def a_talk_answers_in_order_and_the_progress_changes_while_it_works():
    fresh()
    no_schedules()
    same(T.LIMITS, dict(typed=2000, list=20000, rounds=12, answer=180, list_job=300, messages=60, at_once=2,
                        an_hour=60, idle=12 * 3600, talks=5))
    env, talk = a_talk()
    assert talk.id and talk.owner == "p1" and T.get(talk.id, "p1") is talk
    go, seen = threading.Event(), []
    def before(messages, stop):
        seen.append(T.view(talk, env)["progress"])
        if len(seen) == 1:
            assert go.wait(WAIT), "the test never let the first call go"
    was = env.may
    env.may = lambda: (talk.working and seen.append(talk.progress), was())[1]       # inside the step: the progress of a step
    call = Script(reply(use("t1", "start_exam", START_IN)), reply(use("t2", "offer_answers", dict(question="Does each level sit whole days?", answers=["Whole days", "Part of a day", "x" * 80, "", "e", "f"]))),
                  reply(say("Started. Does each level sit whole days?")), before=before)
    T.say(talk, env, "Plan the mid-year exam", call=call)
    v = T.view(talk, env)
    assert v["working"] and v["can"] == dict(say=False, list=False, stop=True, why=T.WORKING), v["can"]
    raises(Refused, lambda: T.say(talk, env, "and another", call=call), T.WORKING)
    go.set(); ended(talk)
    env.may = was
    same(seen[0], "Thinking"); assert "Filling in the draft" in seen, seen; same(seen[-1], "Thinking")
    same(kinds(talk), ["me", "did", "ai"])
    me, did, ai_ = talk.lines
    same((me["n"], me["text"], me["step"], me["undo"], me["buttons"], me["table"], me["quick"]), (1, "Plan the mid-year exam", None, None, [], None, []))
    same((did["n"], did["text"], did["undo"]), (2, "Started the exam Mid-Year 2027", True)); assert talk.steps[did["step"]]["action"] == "start"
    same((ai_["text"], ai_["quick"]), ("Started. Does each level sit whole days?", ["Whole days", "Part of a day", "x" * 60, "e"]))
    v = T.view(talk, env)
    same((v["working"], v["progress"], v["last"], v["can"]), (False, "", 3, dict(say=True, list=True, stop=False, why="")))
    same(set(v), {"lines", "working", "progress", "exam", "checklist", "missing", "can", "last"})
    same(v["exam"], dict(id=talk.exam, name="Mid-Year 2027", status="Draft", link=f"/exams/{talk.exam}"))
    same([l["key"] for l in v["checklist"]][:2], ["what", "days"]); assert v["checklist"][0]["link"].startswith(f"/exams/{talk.exam}#")
    same(v["missing"], facts.missing(env.pub(), env.cal(), env.settings()))
    same([l["n"] for l in T.view(talk, env, after=2)["lines"]], [3]); same(T.view(talk, env, after=3)["lines"], [])
    same(talk.words, []); same(talk.progress, "")
    sendable(talk.messages)

@t
def what_is_typed_is_checked_before_anything_is_sent():
    fresh()
    env, talk = a_talk()
    call = Script()
    raises(Refused, lambda: T.say(talk, env, "x" * 2001, call=call), "Keep it under 2,000 characters.")
    raises(Refused, lambda: T.say(talk, env, "   ", call=call), T.EMPTY)
    raises(Refused, lambda: T.say(talk, env, "", pick="Whole days", call=call), T.NO_PICK)
    same((talk.lines, talk.messages, call.sent, talk.working), ([], [], [], False))
    answer(talk, env, "y" * 1990 + "          ", reply(say("ok")))
    same(texts(talk, "me"), ["y" * 1990])
    answer(talk, env, "hello", reply(use("t1", "offer_answers", dict(question="Which?", answers=["Whole days", "Part of a day"])), say("Which?")),
           reply(say("Which?")))
    raises(Refused, lambda: T.say(talk, env, "", pick="Some days", call=call), T.NO_PICK)
    got = []
    answer(talk, env, "", reply(say("Fine.")), pick="Whole days", before=lambda m, s: got.append(list(talk.words)))
    same((got, texts(talk, "me")[-1]), ([["Whole days"]], "Whole days"))
    raises(Refused, lambda: T.say(talk, env, "", pick="Whole days", call=call), T.NO_PICK)       # the last answer offers none
    env.right = False
    n = len(talk.messages)
    raises(Refused, lambda: T.say(talk, env, "go on", call=call), OPEN)
    same((len(talk.messages), talk.working), (n, False))

@t
def stop_ends_an_answer_and_what_was_done_stays_done():
    fresh()
    no_schedules()
    env, talk = a_talk()
    go = threading.Event()
    def call(messages, stop, deadline):                           # as the real call: a stop during the stream gives None
        assert go.wait(WAIT), "the test's event never came"
        return None if stop.is_set() else reply(say("I am about to say a lot"))
    T.stop(talk)                                                  # not working: nothing
    assert not talk.halt.is_set()
    T.say(talk, env, "Plan it", call=call)
    T.stop(talk); go.set(); ended(talk)
    same(kinds(talk), ["me", "sys"]); same(texts(talk, "sys"), ["Stopped."])
    sendable(talk.messages)
    # a stop while a step runs: the step finishes whole, its line stays, nothing after it runs
    was = env.may
    env.may = lambda: (T.stop(talk), was())[1]
    call = Script(reply(use("t1", "start_exam", START_IN), use("t2", "set_basics", dict(name="Other", levels=None, classes=None, start=None, end=None))),
                  reply(say("never")))
    T.say(talk, env, "Start it", call=call); ended(talk)
    env.may = was
    same(kinds(talk)[2:], ["me", "did", "sys"]); same(texts(talk, "sys")[-1], "Stopped.")
    same(env.load(talk.exam)["name"], "Mid-Year 2027"); same(len(call.sent), 1)
    same(talk.messages[-1]["content"][1]["content"], "Stopped."); sendable(talk.messages)
    answer(talk, env, "and now?", reply(say("Here again.")))
    same(texts(talk, "ai"), ["Here again."])

@t
def a_talk_is_only_its_owners_and_close_and_twelve_hours_drop_it():
    fresh()
    env, a = a_talk("person-7")
    _, b = a_talk("sid-" + secrets.token_hex(8))                  # the shared committee code: a talk keyed by its session's own id
    same((T.get(a.id, "person-7"), T.get(a.id, b.owner), T.get(b.id, "person-7"), T.get(b.id, b.owner)), (a, None, None, b))
    same((T.get(a.id, None), T.get(None, "person-7"), T.get("no-such-talk", "person-7")), (None, None, None))      # after a restart: nothing
    assert "restarted" in T.LOST and "Carry on" in T.LOST
    T.close(a)
    same(T.get(a.id, "person-7"), None)
    raises(Refused, lambda: T.say(a, env, "hello", call=Script()), T.LOST)
    raises(ValueError, lambda: T.open("", env))
    clock = [time.time()]
    T._now = lambda: clock[0]
    try:
        _, c = a_talk("person-8")
        clock[0] += 12 * 3600 - 5; assert T.get(c.id, "person-8") is c
        clock[0] += 12 * 3600 - 5; assert T.get(c.id, "person-8") is c        # used again: idle from then
        clock[0] += 12 * 3600; same(T.get(c.id, "person-8"), None)
        talks = [a_talk("person-9")[1] for _ in range(5)]
        clock[0] += 1; T.get(talks[0].id, "person-9")                        # the first is used again: the second is idle longest
        talks[1].working = True; clock[0] += 1
        sixth = a_talk("person-9")[1]
        same([T.get(x.id, "person-9") is x for x in talks + [sixth]], [True, True, False, True, True, True])
        talks[1].working = False
    finally:
        T._now = time.time

@t
def two_answers_run_at_once_and_a_third_waits():
    fresh()
    envs, talks, gates = [], [], []
    for i in range(3):
        e, tk = a_talk(f"p{i}"); envs.append(e); talks.append(tk); gates.append(threading.Event())
    for i in range(2):
        T.say(talks[i], envs[i], "hello", call=Script(reply(say("hi")), before=waits(gates[i])))
    raises(Refused, lambda: T.say(talks[2], envs[2], "hello", call=Script(reply(say("hi")))),
           "The AI is working on other answers. Try again in a moment.")
    same((talks[2].lines, talks[2].messages, talks[2].working), ([], [], False))
    raises(Refused, lambda: T.say(talks[0], envs[0], "again", call=Script()), "The AI is still answering. Wait, or press Stop.")
    for g in gates: g.set()
    for tk in talks[:2]: ended(tk)
    answer(talks[2], envs[2], "hello", reply(say("hi")))
    same(texts(talks[2], "ai"), ["hi"]); same(T._running[0], 0)
    # the same talk from two tabs at once: one answer starts, the other is refused
    gate, go, got = threading.Event(), threading.Barrier(2, timeout=WAIT), []
    call = Script(reply(say("one")), before=waits(gate))
    def tab():
        go.wait()
        try: T.say(talks[2], envs[2], "from a tab", call=call); got.append("ok")
        except Refused as e: got.append(str(e))
    tabs = [threading.Thread(target=tab, daemon=True) for _ in range(2)]
    for x in tabs: x.start()
    for x in tabs: x.join(WAIT); assert not x.is_alive(), "a tab did not return"
    same(sorted(got), sorted(["ok", T.WORKING]))
    gate.set(); ended(talks[2])
    same(texts(talks[2], "me")[-1:], ["from a tab"]); same(len(texts(talks[2], "me")), 2); same(T._running[0], 0)

@t
def the_words_for_said_are_the_persons_since_the_last_answer_and_names_go_as_codes():
    fresh()
    no_schedules()
    env, talk = a_talk(staff=STAFF)
    tan = talk.names.code(TAN)
    answer(talk, env, "Start it", reply(use("t1", "start_exam", dict(START_IN, name=f"Farewell of {tan}"))), reply(use("t2", "read_exam")),
           reply(use("t3", "set_papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 1", minutes=90, who=None, together=None)], change=[], remove=[]))),
           reply(say(f"Done. {tan} can check it.")))
    s = env.load(talk.exam)
    same(s["name"], f"Farewell of {TAN}")                                     # a code from the AI is stored as the name
    same(texts(talk, "ai"), [f"Done. {TAN} can check it."])
    assert texts(talk, "did")[0] == f"Started the exam Farewell of {TAN}", texts(talk, "did")
    pid = s["papers"][0]["id"]
    typed = f"{TAN} says Sec 3 English Paper 1 goes on 2026-10-06 at 08:00"
    def sent_said(messages, stop):
        assert messages[-1]["content"] == talk.words[0] and TAN not in talk.words[0] and tan in talk.words[0], talk.words
    call = answer(talk, env, typed, reply(use("t4", "set_times", dict(items=[dict(id=pid, date="2026-10-06", start="08:00")], said=f"{tan} says Sec 3 English Paper 1 goes on 2026-10-06 at 08:00"))),
                  reply(say("Put.")), before=sent_said)
    same((env.load(talk.exam)["papers"][0]["date"], env.load(talk.exam)["papers"][0]["start"]), ("2026-10-06", "08:00"))
    for sent in call.sent:
        body = json.dumps(sent["messages"], ensure_ascii=False)
        for who in (TAN, "Tan Wei Ling", "Wei Ling"):
            assert who not in body, who
    # the next answer cannot use those words again
    call = answer(talk, env, "now 09:00 please", reply(use("t5", "set_times", dict(items=[dict(id=pid, date="2026-10-06", start="09:00")], said="goes on 2026-10-06 at 08:00"))),
                  reply(say("No.")))
    same(results(call.sent[-1])["t5"], ST.NEED_SAID); same(env.load(talk.exam)["papers"][0]["start"], "08:00")
    # a tool result never holds a name, while the exam's name does
    call = answer(talk, env, "show me", reply(use("t6", "read_exam")), reply(say("Here.")))
    r = results(call.sent[-1])["t6"]
    assert TAN not in r and "Wei Ling" not in r and f"Farewell of {tan}" in r, r

@t
def a_tool_that_fails_or_is_refused_never_ends_the_talk():
    fresh()
    no_schedules()
    env, talk = a_talk()
    call = answer(talk, env, "Change the name", reply(use("t1", "set_basics", dict(name="X", levels=None, classes=None, start=None, end=None))),
                  reply(say("The app says start first.")))
    same(results(call.sent[-1])["t1"], ST.START_FIRST); same(kinds(talk), ["me", "ai"])
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    before, n = env.load(talk.exam), len(env.history)
    call = answer(talk, env, "Sec 9 too", reply(use("t2", "set_basics", dict(name=None, levels=["Sec 9"], classes=None, start=None, end=None))),
                  reply(say("Refused.")))
    same(results(call.sent[-1])["t2"], "Sec 9 is not a level of the published timetable.")
    same((env.load(talk.exam), len(env.history)), (before, n)); same(kinds(talk)[-2:], ["me", "ai"])
    h, was = logged(), env.load
    def broken(id): raise RuntimeError("secret words of a fault")
    env.load = broken
    try:
        call = answer(talk, env, "read it", reply(use("t3", "read_exam"), use("t4", "read_school")), reply(say("The app could not read it.")))
    finally:
        env.load = was
        logging.getLogger("plan").removeHandler(h)
    r = results(call.sent[-1])
    same(r["t3"], AI.COULD_NOT); assert '"school"' in r["t4"], r["t4"]
    same(texts(talk, "ai")[-1], "The app could not read it."); assert not talk.working
    assert h.lines and all("RuntimeError" in x and "secret" not in x for x in h.lines), h.lines
    # a right ending between say and the first step: the exam unchanged, the AI told the sentence
    def ends(messages, stop): env.right = False
    before, n = env.load(talk.exam), len(env.history)
    call = answer(talk, env, "Rename it to Y", reply(use("t5", "set_basics", dict(name="Y", levels=None, classes=None, start=None, end=None))),
                  reply(say("You may not.")), before=ends)
    same(results(call.sent[-1])["t5"], OPEN); same((env.load(talk.exam), len(env.history)), (before, n))
    env.right = True

@t
def undo_through_the_talk_and_the_ai_is_told_at_the_top_of_the_next_message():
    fresh()
    no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)),
           reply(use("t2", "set_basics", dict(name="Mid-Year Exam 2027", levels=None, classes=None, start=None, end=None))), reply(say("ok")))
    did = [l for l in talk.lines if l["kind"] == "did"]
    raises(Refused, lambda: T.undo(talk, env, "nope"), "That step is not in this talk.")
    raises(Refused, lambda: T.undo(talk, env, None), "That step is not in this talk.")
    gate = threading.Event()
    T.say(talk, env, "wait", call=Script(reply(say("hm")), before=waits(gate)))
    raises(Refused, lambda: T.undo(talk, env, did[1]["step"]), "Wait for the answer, or press Stop.")
    gate.set(); ended(talk)
    n = len(talk.lines)
    T.undo(talk, env, did[1]["step"])
    same(env.load(talk.exam)["name"], "Mid-Year 2027")
    new = talk.lines[n]
    same((new["kind"], new["text"], new["step"], new["undo"]), ("did", "Taken back: Changed the name", None, False))
    same([l["undo"] for l in T.view(talk, env)["lines"] if l["kind"] == "did"], [True, False, False])
    raises(Refused, lambda: T.undo(talk, env, did[1]["step"]), ST.TAKEN)
    call = answer(talk, env, "what now?", reply(say("ok")))
    u = user_texts(call.sent[0])
    same(u[-1], "what now?")
    same(u[-2], "[The app: The person took a step back on the page. Taken back: Changed the name]")
    call = answer(talk, env, "and now?", reply(say("ok")))
    same(user_texts(call.sent[0])[-2:], ["what now?", "and now?"])                # told once, never edited into earlier messages
    sendable(talk.messages)

@t
def after_stopped_timeout_and_failed_the_next_answer_works():
    fresh()
    no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    was = T.LIMITS["answer"]
    T.LIMITS["answer"] = 0
    try:
        answer(talk, env, "too slow", reply(say("never")))
    finally:
        T.LIMITS["answer"] = was
    same(texts(talk, "sys")[-1], AI.SENTENCES["timeout"]); sendable(talk.messages)
    h = logged()
    try:
        answer(talk, env, "fail", RuntimeError("no network here"))
    finally:
        logging.getLogger("plan").removeHandler(h)
    same(texts(talk, "sys")[-1], AI.SENTENCES["failed"]); sendable(talk.messages)
    answer(talk, env, "partly", reply(say("Reading."), use("t2", "read_exam")), reply(stop_reason="max_tokens"))
    same(texts(talk, "ai")[-1], "Reading."); same(texts(talk, "sys")[-1], AI.SENTENCES["max_tokens"])
    gate = threading.Event()
    T.say(talk, env, "stop me", call=Script(reply(use("t3", "read_exam"), use("t4", "read_checks")), before=waits(gate)))
    T.stop(talk); gate.set(); ended(talk)
    same(texts(talk, "sys")[-1], "Stopped."); sendable(talk.messages)
    call = answer(talk, env, "again", reply(use("t5", "read_checks")), reply(say("Checked.", )))
    same(texts(talk, "ai")[-1], "Checked."); sendable(talk.messages)
    for m in call.sent[0]["messages"]:
        assert m["content"], m
    same(T._running[0], 0)

@t
def the_app_tells_the_person_what_the_ai_is_not_shown():
    fresh()
    no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    was = facts.checks
    facts.checks = lambda *a: dict(errors=["Sec 3 English clashes"], warnings=[], hidden=2, unchecked=facts.UNCHECKED)
    add = lambda subject: dict(add=[dict(level="Sec 3", subject=subject, paper="Paper 1", minutes=60, who=None, together=None)], change=[], remove=[])
    try:
        call = answer(talk, env, "Add two", reply(use("t2", "set_papers", add("English")), use("t3", "set_papers", add("Mathematics")), use("t4", "read_checks")),
                      reply(say("Added.")))
    finally:
        facts.checks = was
    same(kinds(talk)[3:], ["me", "did", "sys", "sys", "did", "ai"])
    same(texts(talk, "sys"), ["2 more points with extra time: see the Papers tab.", "Clashes not checked: no students yet."])
    r = results(call.sent[-1])
    want = dict(errors=[dict(text="Sec 3 English clashes")], warnings=[], unchecked=[dict(text=facts.UNCHECKED)],
                hidden=[dict(text="There are points the app does not show you. The person is told where to look.")])
    same(json.loads(r["t4"]), want); same(json.loads(r["t2"])["checks"], want); same(json.loads(r["t2"])["text"], "Added 1 paper")
    assert "2" not in json.dumps(want), "the count of hidden points never goes to the AI"
    same(T._hidden_line(1), "1 more point with extra time: see the Papers tab.")
    facts.checks = lambda *a: dict(errors=[], warnings=[], hidden=1, unchecked="")
    try:
        T.undo(talk, env, [l for l in talk.lines if l["kind"] == "did"][-1]["step"])
    finally:
        facts.checks = was
    same(texts(talk, "sys")[-1], "1 more point with extra time: see the Papers tab.")

@t
def offers_answers_and_lists_as_the_ai_sees_them():
    fresh()
    no_schedules()
    env, talk = a_talk()
    call = answer(talk, env, "x", reply(use("t1", "read_exam"), use("t2", "read_checks"), use("t3", "offer_slots", dict(paper="p1")),
                                        use("t4", "accept_list", dict(said="yes")), use("t5", "correct_list", dict(line=1, subjects=[]))), reply(say("ok")))
    r = results(call.sent[-1])
    same([r[k] for k in ("t1", "t2", "t3", "t4", "t5")], [T.NO_EXAM, T.NO_EXAM, T.NO_EXAM, "No list is waiting.", "No list is waiting."])
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)),
           reply(use("t2", "set_papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 1", minutes=60, who=None, together=None)], change=[], remove=[]))),
           reply(say("ok")))
    pid = env.load(talk.exam)["papers"][0]["id"]
    call = answer(talk, env, "x", reply(use("t1", "offer_slots", dict(paper=pid)), use("t2", "offer_slots", dict(paper="none"))), reply(say("ok")))
    r = results(call.sent[-1])
    want = facts.slots(env.load(talk.exam), env.pub(), env.cal(), env.settings(), pid)
    same(talk.offered[pid], want); same(talk.offered["none"], [])
    if want: same(json.loads(r["t1"])["offers"], want)
    same(r["t2"], "The app has no time to offer for that paper.")
    raises(Refused, lambda: T.confirm_list(talk, env, "l1", True), "That list is not waiting any more.")      # Task 10 reads lists

@t
def a_talk_on_an_exam_tells_the_ai_which_and_a_new_publish_gives_fresh_codes():
    fresh()
    no_schedules()
    env, first = a_talk()
    answer(first, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    raises(Refused, lambda: T.open("p1", env, "nosuchexam"), "That exam is not there any more.")
    env.load = lambda id: dict(XS.load(id), kind="event")              # an event is no exam of the chat
    raises(Refused, lambda: T.open("p1", env, first.exam), "That exam is not there any more.")
    del env.load
    env.staff = people(*STAFF)
    talk = T.open("p1", env, first.exam)
    same((talk.exam, talk.last_rev), (first.exam, env.load(first.exam)["rev"]))
    call = answer(talk, env, "What is left?", reply(say("ok")))
    u = user_texts(call.sent[0])
    same(u[-1], "What is left?")
    assert u[0].startswith("[The app: This talk is on the exam Mid-Year 2027. Its status: Draft.]"), u[0]
    for m in facts.missing(env.pub(), env.cal(), env.settings()):
        assert f"[The app: {m['text']}]" in u[0], m
    call = answer(talk, env, "And?", reply(say("ok")))
    same(user_texts(call.sent[0])[-2:], ["What is left?", "And?"])
    old = talk.names.code(TAN)
    talk.offered["p"] = [dict(date="2026-10-06", start="08:00")]
    env.staff = people("Mr Ben Ang", *STAFF)                          # a new teacher before her: her code moves
    env._pub = dict(env._pub, meta=dict(env._pub["meta"], published_at="2026-11-23T10:00"))
    new = names.Names(env.pub(), env.staff, env.pub()["model"]["students"]).code(TAN)
    call = answer(talk, env, f"Ask {TAN}", reply(say(f"{new} it is.")))
    same(talk.names.code(TAN), new)
    assert new != old, (new, old)
    same(texts(talk, "sys")[-1:], ["The timetable was published again: codes and checks are fresh."])
    same(kinds(talk)[-3:], ["sys", "me", "ai"]); same(talk.offered, {})
    u = user_texts(call.sent[0])
    same(u[-1], f"Ask {new}"); assert "codes of people start again" in u[-2], u[-2]
    same(texts(talk, "ai")[-1], f"{TAN} it is.")
    # an exam that went away: the view gives no exam and says so once
    with XS.editing(): os.remove(XS._path(talk.exam))
    v = T.view(talk, env)
    same((v["exam"], v["lines"][-1]["text"]), (None, "That exam is not there any more."))
    n = len(talk.lines); T.view(talk, env); same(len(talk.lines), n)

@t
def the_practice_helper_walks_through_a_real_talk():
    fresh()
    no_schedules()
    env, talk = a_talk()
    def go(text, pick=None):
        T.say(talk, env, text, pick=pick, call=AI.mock_call); ended(talk)
        sendable(talk.messages)
        return talk.lines[-1]
    same(go("plan an exam")["text"], AI.ASK_WHAT)
    last = go("Mid-Year 2027, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09")
    same((last["text"], last["quick"]), ("Started the exam Mid-Year 2027. " + AI.ASK_DAYS, ["Whole days", "Part of a day"]))
    same(texts(talk, "did"), ["Started the exam Mid-Year 2027"])
    same(go("", pick="Whole days")["text"], "Set 5 days. " + AI.NEXT)
    go("add Sec 3, English, Paper 1, 90"); go("add Sec 3, Mathematics, Paper 1, 60")
    same(len(env.load(talk.exam)["papers"]), 2)
    last = go("suggest Sec 3 English Paper 1")
    offers = ["2026-10-05 at 07:40", "2026-10-05 at 08:00", "2026-10-05 at 08:20"]
    same((last["text"], last["quick"]), (f"The app offers {', '.join(offers)} for Sec 3 English Paper 1. Press one to use it.", offers))
    go("", pick="2026-10-05 at 08:00")                                         # the pressed slot: pick_suggested
    same(texts(talk, "did")[-1], "Suggested 08:00 on Mon 5 Oct for Sec 3 English Paper 1")
    eng = env.load(talk.exam)["papers"][0]
    same((eng["date"], eng["start"], env.load(talk.exam)["suggested"]), ("2026-10-05", "08:00", [eng["id"]]))
    go("put Sec 3 Mathematics Paper 1 on 2026-10-07 at 08:00")
    p = [x for x in env.load(talk.exam)["papers"] if x["subject"] == "Mathematics"][0]
    same((p["date"], p["start"]), ("2026-10-07", "08:00"))
    same(go("check")["text"], "The app's check found nothing to fix.")                 # never "The app has done that."
    same(go("keep as last time")["text"], "There is no earlier exam of this kind.")
    assert all("clear" not in l["text"].lower() for l in talk.lines if l["kind"] == "ai")

@t
def a_long_talk_and_a_busy_hour_are_refused():
    fresh()
    clock = [time.time() + 10 ** 6]
    T._now = lambda: clock[0]
    try:
        env, a = a_talk("p-long")
        for i in range(60):
            answer(a, env, f"message {i}", reply(say("ok")))
        raises(Refused, lambda: T.say(a, env, "one more", call=Script()), "This talk is long. Start a new one; your exam carries on.")
        same(T.view(a, env)["can"], dict(say=False, list=False, stop=False, why=T.LONG))
        _, b = a_talk("p-other")
        raises(Refused, lambda: T.say(b, env, "hello", call=Script()), "The AI is busy. Try again in a few minutes.")
        same((b.lines, b.working), ([], False))
        clock[0] += 3599; raises(Refused, lambda: T.say(b, env, "hello", call=Script()), T.BUSY)
        clock[0] += 1
        answer(b, env, "hello", reply(say("hi"))); same(texts(b, "ai"), ["hi"])
    finally:
        T._now = time.time
        T._starts.clear()


class Sneaky:
    """the talk's lock, but the other thread starts the exam just before it is first taken (no timing needed)"""
    def __init__(self, talk, exam):
        self.real, self.talk, self.exam = talk.lock, talk, exam
    def __enter__(self):
        if self.exam: self.talk.exam, self.exam = self.exam, None
        return self.real.__enter__()
    def __exit__(self, *a): return self.real.__exit__(*a)

@t
def a_new_exam_is_never_called_gone_while_the_page_polls():
    fresh(); no_schedules()
    env, other = a_talk()
    answer(other, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    env, talk = a_talk()
    talk.lock = Sneaky(talk, other.exam)                    # view reads no exam, then the answer's start_exam sets it
    T.view(talk, env)
    talk.lock = talk.lock.real
    same((talk.exam, texts(talk, "sys"), talk.gone_said), (other.exam, [], False))
    v = T.view(talk, env)
    same((v["exam"]["id"], texts(talk, "sys")), (other.exam, []))

@t
def a_done_step_is_always_told_to_the_ai_even_when_its_checks_fail():
    fresh(); no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    was, h = facts.checks, logged()
    def broken(*a): raise RuntimeError("secret words of a fault")
    facts.checks = broken
    try:
        call = answer(talk, env, "Add English", reply(use("t2", "set_papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 1", minutes=60, who=None, together=None)], change=[], remove=[]))),
                      reply(say("Added.")))
    finally:
        facts.checks = was
        logging.getLogger("plan").removeHandler(h)
    same(json.loads(results(call.sent[-1])["t2"]), dict(text="Added 1 paper"))
    same(texts(talk, "did")[-1], "Added 1 paper"); same(len(env.load(talk.exam)["papers"]), 1)
    assert h.lines and all("RuntimeError" in x and "secret" not in x for x in h.lines), h.lines

@t
def the_slot_is_given_back_before_the_talk_stops_working():
    fresh()
    env, talk = a_talk()
    was, at = T._give, []
    T._give = lambda stamp, used=True: (at.append(talk.working), was(stamp, used))[1]
    try:
        answer(talk, env, "hello", reply(say("hi")))
    finally:
        T._give = was
    same(at, [True]); same(T._running[0], 0)

def timed(talk, env, pid): p = next(p for p in env.load(talk.exam)["papers"] if p["id"] == pid); return p["date"], p["start"]
def put(pid, date, start, said): return use("t9", "set_times", dict(items=[dict(id=pid, date=date, start=start)], said=said))
def two_untimed():
    """a talk whose exam has English and Mathematics for Sec 3, with no times -> (env, talk, English's id, Mathematics's id)"""
    fresh(); no_schedules(); env, talk = a_talk()
    one = lambda subject: dict(level="Sec 3", subject=subject, paper="Paper 1", minutes=60, who=None, together=None)
    answer(talk, env, "Start it", reply(use("t1", "start_exam", START_IN)), reply(use("t2", "set_papers", dict(add=[one("English"), one("Mathematics")], change=[], remove=[]))), reply(say("ok")))
    return env, talk, *[next(p["id"] for p in env.load(talk.exam)["papers"] if p["subject"] == x) for x in ("English", "Mathematics")]

@t
def a_time_said_before_the_ai_s_question_still_counts_after_its_answer():
    env, talk, eng, _ = two_untimed()
    answer(talk, env, "English on Tue 6 Oct at 8 am", reply(use("t1", "offer_answers", dict(question="Which English?", answers=["All of them", "Only G3"]))), reply(say("")))
    answer(talk, env, None, reply(put(eng, "2026-10-06", "08:00", "on Tue 6 Oct at 8 am")), reply(say("Put.")), pick="All of them")
    same(timed(talk, env, eng), ("2026-10-06", "08:00"))

@t
def a_time_said_before_an_answer_that_failed_still_counts():
    env, talk, eng, _ = two_untimed()
    def broken(messages, stop, deadline): raise RuntimeError("made up")
    T.say(talk, env, "English on Tue 6 Oct at 8 am", call=broken); ended(talk)
    answer(talk, env, "try again", reply(put(eng, "2026-10-06", "08:00", "Tue 6 Oct at 8 am")), reply(say("Put.")))
    same(timed(talk, env, eng), ("2026-10-06", "08:00"))

@t
def the_part_of_a_message_not_used_yet_still_counts_and_the_used_part_does_not():
    env, talk, eng, maths = two_untimed()
    answer(talk, env, "English on 6 Oct at 8 am, Maths on 7 Oct at 9 am", reply(put(eng, "2026-10-06", "08:00", "English on 6 Oct at 8 am")), reply(say("Which Maths?")))
    call = answer(talk, env, "Paper 1", reply(put(maths, "2026-10-07", "09:00", "Maths on 7 Oct at 9 am")), reply(say("Put.")))
    same(timed(talk, env, maths), ("2026-10-07", "09:00"))
    for said in ("English on 6 Oct at 8 am", "6 Oct at 8 am", "Maths on 7 Oct at 9 am", "English on 6 Oct at 8 am, Maths on 7 Oct at 9 am"):
        call = answer(talk, env, "and now?", reply(put(eng, "2026-10-08", "08:00", said)), reply(say("No.")))
        same(results(call.sent[-1])["t9"], ST.NEED_SAID)
    same(timed(talk, env, eng), ("2026-10-06", "08:00"))

@t
def a_refused_time_leaves_the_words_to_be_used():
    env, talk, eng, _ = two_untimed()
    answer(talk, env, "English on 6 Oct at 8 am", reply(put("no-such-paper", "2026-10-06", "08:00", "on 6 Oct at 8 am")), reply(say("Which?")))
    answer(talk, env, "the first", reply(put(eng, "2026-10-06", "08:00", "on 6 Oct at 8 am")), reply(say("Put.")))
    same(timed(talk, env, eng), ("2026-10-06", "08:00"))

@t
def words_from_long_ago_or_before_the_paper_was_moved_do_not_set_a_time():
    late = lambda talk, env, eng: results(answer(talk, env, "go on", reply(put(eng, "2026-10-06", "08:00", "on 6 Oct at 8 am")), reply(say("No."))).sent[-1])["t9"]
    def moved(env, talk, id, start="10:30"): env.by_hand(talk.exam, papers=[dict(p, date="2026-10-08", start=start) if p["id"] == id else p for p in env.load(talk.exam)["papers"]])
    env, talk, eng, _ = two_untimed()
    answer(talk, env, "English on 6 Oct at 8 am", reply(say("Which?")))
    for w in ("one", "two", "three"): answer(talk, env, w, reply(say("And?")))
    same(late(talk, env, eng), ST.NEED_SAID)                                  # three messages are kept, no more
    env, talk, eng, _ = two_untimed()                                        # moved by someone, on any page, after it was said: that is newer
    answer(talk, env, "English on 6 Oct at 8 am", reply(say("Which?"))); moved(env, talk, eng)
    same((late(talk, env, eng), timed(talk, env, eng)), (ST.NEED_SAID, ("2026-10-08", "10:30")))
    env, talk, eng, _ = two_untimed()                                        # and while the AI still answers
    answer(talk, env, "English on 6 Oct at 8 am", reply(say("Which?")), before=lambda m, s: moved(env, talk, eng))
    same((late(talk, env, eng), timed(talk, env, eng)), (ST.NEED_SAID, ("2026-10-08", "10:30")))
    env, talk, eng, maths = two_untimed()                                    # another paper's move takes nothing from this one
    answer(talk, env, "English on 6 Oct at 8 am", reply(say("Which?"))); moved(env, talk, maths)
    late(talk, env, eng); same(timed(talk, env, eng), ("2026-10-06", "08:00"))
    env, talk, eng, _ = two_untimed()                                        # a time taken back is not set again from the same words
    answer(talk, env, "English on 6 Oct at 8 am", reply(put(eng, "2026-10-06", "08:00", "on 6 Oct at 8 am")), reply(say("Put.")))
    T.undo(talk, env, next(l["step"] for l in reversed(talk.lines) if l["step"])); same(timed(talk, env, eng), (None, None))
    same((late(talk, env, eng), timed(talk, env, eng)), (ST.NEED_SAID, (None, None)))

@t
def a_used_time_takes_its_whole_clause_with_it():
    env, talk, eng, maths = two_untimed()
    later = lambda said: results(answer(talk, env, "and now?", reply(put(maths, "2026-10-06", "08:00", said)), reply(say("No."))).sent[-1])["t9"]
    answer(talk, env, "English on 6 Oct at 8 am", reply(put(eng, "2026-10-06", "08:00", "6 Oct")), reply(say("Put.")))
    same(later("at 8 am"), ST.NEED_SAID); same(timed(talk, env, maths), (None, None))
    un = ST.unused
    same(un("English on 6 Oct at 8.30 am, Maths on 7 Oct", ["6 Oct"]), ["Maths on 7 Oct"])
    same(un("English on 6 Oct at 8 am and Maths on 7 Oct at 9 am", ["ENGLISH  on 6 oct"]), ["Maths on 7 Oct at 9 am"])
    same(un("English on Tuesday at 8, Maths on Wednesday at 9", ["Tuesday"]), ["Maths on Wednesday at 9"])
    same(un("English 6 Oct 8am, 7 Oct Maths 9am", ["6 Oct"]), ["7 Oct Maths 9am"])
    same(un("English on 6 Oct\nMaths on 7 Oct\nArt on 8 Oct", ["Maths on 7 Oct"]), ["English on 6 Oct", "Art on 8 Oct"])
    same(un("English on 6 Oct\nMaths on 7 Oct\nArt on 8 Oct", ["English on 6 Oct Maths on 7 Oct"]), ["Art on 8 Oct"])     # quoted over two lines
    same(un("English on 6 Oct, Maths on 7 Oct", ["Art on 8 Oct"]), ["English on 6 Oct, Maths on 7 Oct"])                     # what was not used stays whole
    same(un("Gro\u00df on 6 Oct, Maths on 7 Oct", ["gross on 6 Oct"]), [])                                                 # found only when folded: all of it is used
    for rest in (", starting 8 am", ". at 8 am", ", by 8 am", ", time 8 am", " and at 8 am", "\n8 am"): same((rest, un("English on 6 Oct" + rest, ["6 Oct"])), (rest, []))
    for day in ("Tue, 6 Oct at 8 am", "Tuesday, 6 October, 8 am"): same((day, un("English on " + day, [day.split(",")[0]])), (day, []))  # one date in two parts

@t
def quick_answers_are_never_shown_without_their_question():
    fresh(); env, talk = a_talk()
    last = lambda *r: (answer(talk, env, "hello", *r), talk.lines[-1])[1]
    shown = lambda l: (l["kind"], l["text"], l["quick"])
    ask = lambda question: use("t1", "offer_answers", dict(question=question, answers=["Whole days", "Part of a day"]))
    both = ["Whole days", "Part of a day"]
    same(shown(last(reply(ask("Whole days?")), reply(say("")))), ("ai", "Whole days?", both))                       # the AI wrote nothing else
    same(shown(last(reply(say("I added it."), ask("Whole days?")), reply(say("")))), ("ai", "I added it.\n\nWhole days?", both))
    same(shown(last(reply(ask("Whole days?")), reply(say("Added. Is each a whole day?")))), ("ai", "Added. Is each a whole day?", both))     # it asked in its own text: once is enough
    same(shown(last(reply(ask("Press the one you want.")), reply(say("Added. Press the one you want.")))), ("ai", "Added. Press the one you want.", both))
    same(shown(last(reply(ask("w" * 900)), reply(say("")))), ("ai", "w" * 300, both))
    same(shown(last(reply(say("You asked: why the 5th? It is a Monday."), ask("Whole days?")), reply(say("Added.")))),
         ("ai", "You asked: why the 5th? It is a Monday.\n\nAdded.\n\nWhole days?", both))                       # a question mark further up asks nothing now
    same(shown(last(reply(ask("Whole days?")), reply(say("You asked why the 5th? It is a Monday.")))), ("ai", "You asked why the 5th? It is a Monday.\n\nWhole days?", both))
    last(reply(ask("Whole days?")), reply(use("t2", "offer_answers", dict(question="Which room?", answers=[]))), reply(say("Which room?")))
    same(shown(talk.lines[-1]), ("ai", "Which room?", []))                                                       # the first question's buttons do not stand under the second
    for none in ([], ["", "  "], "Yes", None):
        call = Script(reply(use("t1", "offer_answers", dict(question="Whole days?", answers=none))), reply(say("Hm."))); T.say(talk, env, "hello", call=call); ended(talk)
        same((results(call.sent[-1])["t1"], talk.lines[-1]["quick"]), (T.NO_ANSWERS, []))
    for none in ("", "   ", None, 7):
        call = Script(reply(ask(none)), reply(say("Hm."))); T.say(talk, env, "hello", call=call); ended(talk)
        same((results(call.sent[-1])["t1"], talk.lines[-1]["quick"]), (T.NO_QUESTION, []))

@t
def a_question_of_quick_answers_gives_codes_back_as_names():
    fresh(); env, talk = a_talk(staff=STAFF); tan = talk.names.code(TAN)
    answer(talk, env, "hello", reply(use("t1", "offer_answers", dict(question=f"Is {tan} a chief?", answers=["Yes", "No"]))), reply(say("")))
    same(talk.lines[-1]["text"], f"Is {TAN} a chief?")
    answer(talk, env, "hello", reply(use("t1", "offer_answers", dict(question="w" * 297 + " " + tan, answers=["Yes", "No"]))), reply(say("")))
    same(talk.lines[-1]["text"], ("w" * 297 + " " + TAN)[:300])              # cut as a name: never a cut code, which could be another's

@t
def an_exam_that_cannot_be_read_as_an_answer_ends_does_not_lose_the_answer():
    env, talk, eng, _ = two_untimed()
    def broken(messages, stop): env.load = lambda id: 1 / 0
    was = env.load
    answer(talk, env, "English on 6 Oct at 8 am", reply(say("Which English?")), before=broken)
    same((talk.lines[-1]["kind"], talk.lines[-1]["text"], talk.working), ("ai", "Which English?", False))
    answer(talk, env, "Art on 7 Oct at 9 am", reply(say("I cannot see the exam."))); env.load = was      # sent while it cannot be read: where its papers stood is not known
    call = answer(talk, env, "and now?", reply(put(eng, "2026-10-07", "09:00", "on 7 Oct at 9 am")), reply(say("No.")))
    same((results(call.sent[-1])["t9"], timed(talk, env, eng)), (ST.NEED_SAID, (None, None)))

@t
def an_old_quick_answer_cannot_be_pressed_after_another_message():
    fresh()
    env, talk = a_talk()
    answer(talk, env, "hello", reply(use("t1", "offer_answers", dict(question="Which?", answers=["Whole days", "Part of a day"]))), reply(say("Which?")))
    gate = threading.Event()
    def call(messages, stop, deadline):                           # as the real call: a stop during the stream gives None
        assert gate.wait(WAIT), "the test's event never came"
        return None if stop.is_set() else reply(say("never"))
    T.say(talk, env, "something else", call=call)
    T.stop(talk); gate.set(); ended(talk)
    same(kinds(talk)[-3:], ["ai", "me", "sys"])
    raises(Refused, lambda: T.say(talk, env, "", pick="Whole days", call=Script()), T.NO_PICK)
    same(texts(talk, "me")[-1], "something else")

@t
def a_name_in_a_check_goes_to_the_ai_as_a_code_and_the_person_sees_the_name():
    fresh(); no_schedules()
    env, talk = a_talk(staff=STAFF)
    tan = talk.names.code(TAN)
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    was = facts.checks
    facts.checks = lambda *a: dict(errors=[f"{TAN} has two papers at once"], warnings=[f"{TAN} is away on Mon 5 Oct"], hidden=0,
                                   unchecked=f"Not checked while {TAN} is away.")
    try:
        call = answer(talk, env, "Add English", reply(use("t2", "set_papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 1", minutes=60, who=None, together=None)], change=[], remove=[])),
                                                      use("t3", "read_checks")), reply(say("Checked.")))
    finally:
        facts.checks = was
    r = results(call.sent[-1])
    for k in ("t2", "t3"):
        assert TAN not in r[k] and "Wei Ling" not in r[k], r[k]
        assert f"{tan} has two papers at once" in r[k] and f"{tan} is away on Mon 5 Oct" in r[k] and f"while {tan} is away" in r[k], r[k]
    same(texts(talk, "sys")[-1], f"Not checked while {TAN} is away.")


# ---------------------------------------------------------------- the server side: the routes, the real Env, the tile
import contextlib  # noqa: E402
NEXT_SAID = "Reading a list comes next."                      # what the tests' stand-in paste refuses with
_stderr = sys.stderr; sys.stderr = io.StringIO()
try:
    import app as A  # noqa: E402   (its start-up lines go to stderr: not this suite's output)
finally: sys.stderr = _stderr
import flask, store, history as HI  # noqa: E402
import relief.settings as RSET  # noqa: E402
from accounts import people as ACC, passwords as PWH  # noqa: E402
from exams import approval as XAP  # noqa: E402
from plan import web as W  # noqa: E402

W_PUB = F.sample_pub()
_W_PUBLISHED, _W_SETTINGS = store.published, (store.read_json(RSET.PATH) if os.path.exists(RSET.PATH) else None)
def w_server_on():
    """what the route tests replace: the published timetable, and the school calendar in the relief settings"""
    store.published = lambda: W_PUB
    os.makedirs(os.path.dirname(RSET.PATH), exist_ok=True)
    store.write_json(RSET.PATH, dict(calendar=CAL))
def w_server_off():
    """the two put back as they were"""
    store.published = _W_PUBLISHED
    if _W_SETTINGS is None:
        if os.path.exists(RSET.PATH): os.remove(RSET.PATH)
    else: store.write_json(RSET.PATH, _W_SETTINGS)
@contextlib.contextmanager
def w_server():
    """a route test after the route block says so, and has them only while it runs"""
    w_server_on()
    try: yield
    finally: w_server_off()
w_server_on()                                            # for the route block below; w_server_off() at its end
W_TOMORROW = (_dt.date.today() + _dt.timedelta(days=1)).isoformat()
W_YESTERDAY = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
UNA, DEV, BEN = "Ms Una Lee", "Mr Dev Ong", "Mr Ben Ho"   # made up: two on the exams committee until tomorrow, a teacher
W_RECORDS = {UNA: dict(group="teacher", added=True, extras=dict(relief=False, exams=W_TOMORROW, admin=False)),
             DEV: dict(group="teacher", added=True, extras=dict(relief=False, exams=W_TOMORROW, admin=False), username="dev.ong",
                       pw=PWH.hash_pw(secrets.token_hex(8))),
             BEN: dict(group="teacher", added=True)}
def w_records():
    """the made-up people as W_RECORDS has them (a test may change one; the next sets it back)"""
    def put(d):
        for n, r in W_RECORDS.items(): d["people"][n] = copy.deepcopy(r)
        d["ways"]["off"]["committee"] = None
    ACC.update(put)
w_records()
OFF_SENTENCE = {"error": "Plan with AI is not set up on this server."}
AGAIN = {"error": "Please sign in again."}
LOST_ANSWER = {"error": T.LOST}
WRONG_ANSWER = {"error": "Check what was sent and try again."}
W_ROUTES = (("POST", "/api/plan/talks"), ("GET", "/api/plan/talks/x"), ("POST", "/api/plan/talks/x/say"),
            ("POST", "/api/plan/talks/x/list"), ("POST", "/api/plan/talks/x/list/y"), ("POST", "/api/plan/talks/x/undo"),
            ("POST", "/api/plan/talks/x/stop"), ("DELETE", "/api/plan/talks/x"))

def w_person(name, via="code"):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s.update(who=name, via=via, n=ACC.record(ACC.load(), name)["n"])
        if via == "password": s["exp"] = time.time() + 3600
    return c

def w_committee():
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(role="committee")
    return c

def w_session(c):
    with c.session_transaction() as s: return dict(s)

@contextlib.contextmanager
def ai_on(call=None, read=None):
    """the AI counts as set up, the routes' answers run on call and their list reading on read, and nothing can reach the
    real AI"""
    reached = []
    def no_network(*a, **k):
        reached.append(1); raise AssertionError("a test reached for the real AI")
    real = AI.enabled, AI._real_call, AI._real_read, W.CALL, W.READ
    AI.enabled, AI._real_call, AI._real_read, W.CALL, W.READ = (lambda: True), no_network, no_network, call, read
    try: yield
    finally: AI.enabled, AI._real_call, AI._real_read, W.CALL, W.READ = real
    assert not reached, "a test reached for the real AI"

def w_done(c, id, after=0):
    """poll the talk as the page does until its answer has ended -> the view"""
    end = time.monotonic() + WAIT
    while True:
        r = c.get(f"/api/plan/talks/{id}?after={after}")
        assert r.status_code == 200, (r.status_code, r.get_json())
        j = r.get_json()
        if not j["working"]: return j
        assert time.monotonic() < end, "the answer did not end in time"
        time.sleep(0.05)

def w_exams(exam=None):
    """the history's exams entries, oldest first (of one exam when given)"""
    return [e for e in reversed(HI.read(kinds=["exams"], limit=10 ** 6)) if exam is None or e.get("exam") == exam]

def answered(r, status, body=None):
    j = r.get_json(silent=True)
    assert r.status_code == status, (r.status_code, j)
    if body is not None: same(j, body)
    return j

@t
def plan_with_ai_is_off_without_an_ai_on_the_server():
    fresh(); no_schedules(); w_records()
    assert not AI.enabled() and W.CALL is None
    talks = dict(T._talks)
    c = w_person(UNA)
    for method, url in W_ROUTES:
        answered(c.open(url, method=method, json={}), 404, OFF_SENTENCE)
    same(answered(c.get("/api/plan/start"), 200)["enabled"], False)
    r = c.get("/plan"); same(r.status_code, 200)                     # the page still opens: it shows the sentence
    assert "Exam planner" in c.get("/home").get_data(as_text=True), "the calendar needs no AI"
    assert "plan" not in answered(c.get("/api/exams"), 200)
    same(T._talks, talks)

@t
def a_talk_does_not_start_while_the_student_names_are_not_read_but_does_with_no_students():
    fresh(); no_schedules(); w_records()
    assert W_PUB["model"]["students"]
    ready = student_names.ready
    student_names.ready = lambda: False
    try:
        with ai_on(Script()):
            r = w_person(UNA).post("/api/plan/talks", json={}); assert r.status_code >= 400, r.status_code
            assert r.get_json() == {"error": T.NO_NAMES}, r.get_json()
        same(T.NO_NAMES, "Plan with AI cannot start: the site has not read the student names, so it could not hide one typed here.")
        raises(T.Refused, lambda: a_talk(), T.NO_NAMES)
        bare = F.sample_pub(); bare["model"]["students"] = []
        T.open("p2", FakeEnv(pub=bare))                                # no students: nothing to hide, it starts
    finally: student_names.ready = ready

@t
def a_message_is_refused_when_the_timetable_now_has_students_and_the_names_are_not_read():
    fresh()
    ready = student_names.ready
    bare = F.sample_pub(); bare["model"]["students"] = []
    full = F.sample_pub(); assert full["model"]["students"]
    name = full["model"]["students"][0]["name"]
    calls = []
    def model(*a, **k): calls.append(a); raise AssertionError("the model was called")
    try:
        student_names.ready = lambda: False
        env = FakeEnv(pub=bare); talk = T.open("p3", env)             # no students: it starts
        env._pub = full                                               # published again, now with students
        raises(T.Refused, lambda: T.say(talk, env, f"Seat {name} at the front", call=model), T.NO_NAMES)
        same((calls, talk.working, talk.lines, talk.messages), ([], False, [], []))
        raises(T.Refused, lambda: T.paste(talk, env, text=f"{name}"), T.NO_NAMES)
        student_names.ready = lambda: True                            # names read: the same talk goes on
        env2 = FakeEnv(pub=full); talk2 = T.open("p4", env2)
        student_names.ready = lambda: False                           # and then they are gone
        raises(T.Refused, lambda: T.say(talk2, env2, f"Seat {name} at the front", call=model), T.NO_NAMES)
        same((calls, talk2.working, talk2.messages), ([], False, []))
    finally: student_names.ready = ready

@t
def the_start_lists_what_the_chat_may_change_for_whoever_may_change_exams():
    fresh(); no_schedules(); w_records()
    a = XS.save(XS.new("exam", "Prelims 2026", ["Sec 4"], "2026-10-05", "2026-10-06", UNA, pub=W_PUB), W_PUB, CAL, UNA)
    b = XS.save(XS.new("test", "Common Test 2", ["Sec 3"], "2026-10-07", "2026-10-07", UNA, pub=W_PUB), W_PUB, CAL, UNA)
    w = XS.new("exam", "Waiting Exam", ["Sec 3"], "2026-10-08", "2026-10-08", UNA, pub=W_PUB); w["status"] = "waiting"
    w = XS.save(w, W_PUB, CAL, UNA)
    store.write_json(XS._path("ev0000001"), dict(id="ev0000001", kind="event", name="Sports Day", status="draft"))
    talks = dict(T._talks)
    with ai_on():
        for c in (w_person(UNA), w_committee(), w_person(DEV, "password")):
            j = answered(c.get("/api/plan/start"), 200)
            same(set(j), {"enabled", "missing", "exams", "levels", "classes"}); same(j["enabled"], True)
            same(j["missing"], facts.missing(W_PUB, CAL, XSET.load(W_PUB)))
            same(sorted(x["id"] for x in j["exams"]), sorted([a["id"], b["id"]]))       # never the waiting exam, never an event
            for x in j["exams"]:
                s = XS.load(x["id"]); same(x, dict(id=s["id"], name=s["name"], status=XAP.label(s, A._exams_today())))
            stamps = [XS.load(x["id"])["saved_at"] for x in j["exams"]]
            same(stamps, sorted(stamps, reverse=True))                  # newest first
        answered(w_person(BEN).get("/api/plan/start"), 401, AGAIN)    # a teacher without the Exams extra
        answered(A.app.test_client().get("/api/plan/start"), 401, AGAIN)
        answered(w_person(BEN).post("/api/plan/talks", json={}), 401, AGAIN)
    same(T._talks, talks)

@t
def a_talk_over_http_starts_an_exam_takes_it_back_and_every_step_is_in_the_history():
    fresh(); no_schedules(); w_records()
    n0 = len(w_exams())
    call = Script(reply(use("u1", "start_exam", dict(START_IN))), reply(say("I started it.")))
    with ai_on(call):
        c = w_person(UNA)
        j = answered(c.post("/api/plan/talks", json={}), 200)
        id = j["id"]; same(set(j), {"id", "view"})
        same((j["view"]["lines"], j["view"]["exam"], j["view"]["working"], j["view"]["last"]), ([], None, False, 0))
        v = answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan the mid-year exam", after=0)), 200)
        same((v["lines"][0]["kind"], v["lines"][0]["text"]), ("me", "Plan the mid-year exam"))   # the page has its own line at once
        v = w_done(c, id)
        same([l["kind"] for l in v["lines"]], ["me", "did", "ai"])
        did = v["lines"][1]
        same((did["text"], did["undo"], v["lines"][2]["text"]), ("Started the exam Mid-Year 2027", True, "I started it."))
        exam = v["exam"]["id"]; s = XS.load(exam)
        same((s["name"], s["saved_by"]), ("Mid-Year 2027", UNA))         # the schedule's saved_by stays the plain name
        e = w_exams(exam); same(len(e), 1)
        same({k: e[0].get(k) for k in ("kind", "what", "where", "link", "exam", "who", "as", "via")},
             {"kind": "exams", "what": "create", "where": "Exams and events", "link": "/exams", "exam": exam, "who": UNA,
              "as": f"{UNA}, with Plan with AI", "via": "code"})
        assert e[0]["text"].startswith("Mid-Year 2027: "), e[0]
        h = answered(c.get("/api/history"), 200)                        # her own history, with the chat's entry
        assert any(x.get("exam") == exam and x["as"] == f"{UNA}, with Plan with AI" for x in h["entries"]), h
        same(len(answered(c.get(f"/api/plan/talks/{id}?after={v['last']}"), 200)["lines"]), 0)
        same(len(answered(c.get(f"/api/plan/talks/{id}?after=x"), 200)["lines"]), 3)    # a non-number after counts as 0
        u = answered(c.post(f"/api/plan/talks/{id}/undo", json=dict(step=did["step"], after=v["last"])), 200)
        same([(l["kind"], l["undo"]) for l in u["lines"]], [("did", False)])
        same(u["lines"][0]["text"], "Taken back: Started the exam Mid-Year 2027")
        assert XS.load(exam) is None
        e = w_exams(exam); same([x["what"] for x in e], ["create", "delete"])   # one entry per step
        same({x["as"] for x in e}, {f"{UNA}, with Plan with AI"})
        same(len(w_exams()), n0 + 2)
        answered(c.get("/api/history"), 200)
        answered(c.get("/api/history?who=Una"), 200)
        st = answered(c.post(f"/api/plan/talks/{id}/stop"), 200); same(st["working"], False)
        answered(c.delete(f"/api/plan/talks/{id}"), 200, {"ok": True})
        for method, url in W_ROUTES[1:]:
            answered(c.open(url.replace("/x", "/" + id, 1), method=method, json={}), 410, LOST_ANSWER)
    same(len(call.replies), 0)

@t
def the_shared_committee_code_talks_as_the_timetable_committee():
    fresh(); no_schedules(); w_records()
    call = Script(reply(use("u1", "start_exam", dict(START_IN))), reply(say("Done.")))
    with ai_on(call):
        c = w_committee()
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
        sid = w_session(c).get("plan_sid")
        assert isinstance(sid, str) and len(sid) >= 16, "the shared code's talks are the browser session's"
        answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan the mid-year exam")), 200)
        v = w_done(c, id); exam = v["exam"]["id"]
        same(XS.load(exam)["saved_by"], "Timetable committee")
        e = w_exams(exam); same(len(e), 1)
        same((e[0]["who"], e[0]["as"], e[0]["via"]), (None, "Timetable committee, with Plan with AI", "shared"))
        answered(c.get("/api/history"), 200)
        answered(w_committee().get(f"/api/plan/talks/{id}"), 410, LOST_ANSWER)     # another browser with the same code
        assert all(not t_.owner.endswith(UNA) and "Timetable" not in t_.owner for t_ in T._talks.values())

@t
def a_talk_is_its_owner_s_alone_and_signing_out_drops_it():
    fresh(); no_schedules(); w_records()
    with ai_on():
        una, dev, com = w_person(UNA), w_person(DEV), w_committee()
        id = answered(una.post("/api/plan/talks", json={}), 200)["id"]
        assert all(UNA not in t_.owner and "Una" not in t_.owner for t_ in T._talks.values()), "the owner is never the name"
        for c in (dev, com):
            for method, url in W_ROUTES[1:]:
                answered(c.open(url.replace("/x", "/" + id, 1), method=method, json={}), 410, LOST_ANSWER)
        answered(una.get(f"/api/plan/talks/{id}"), 200)
        mine = answered(w_person(UNA).get(f"/api/plan/talks/{id}"), 200)    # the same person in another browser
        same(mine["lines"], [])
        cid = answered(com.post("/api/plan/talks", json={}), 200)["id"]
        answered(w_committee().get(f"/api/plan/talks/{cid}"), 410, LOST_ANSWER)
        answered(una.get(f"/api/plan/talks/{cid}"), 410, LOST_ANSWER)
        assert una.get("/logout").status_code == 302
        assert id not in T._talks and cid in T._talks, "signing out drops the person's talks, and only theirs"
        answered(w_person(UNA).get(f"/api/plan/talks/{id}"), 410, LOST_ANSWER)
        assert com.get("/logout").status_code == 302
        assert cid not in T._talks

@t
def a_right_that_ends_between_two_messages_refuses_the_next_and_changes_nothing():
    fresh(); no_schedules(); w_records()
    call = Script(reply(say("Tell me more.")))
    with ai_on(call):
        for end in (lambda d: d["people"][UNA]["extras"].update(exams=W_YESTERDAY),      # the Exams extra ended yesterday
                    lambda d: d["people"][UNA].update(off=True)):                       # switched off on the admin page
            w_records(); fresh(); call.replies = [reply(say("Tell me more."))]
            c = w_person(UNA)
            id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
            answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan an exam")), 200); w_done(c, id)
            n, saved = len(w_exams()), XS.all_saved()
            with A.app.test_request_context():
                flask.session.update(who=UNA, via="code", n=0)
                env = A.AppEnv(A._plan_snapshot())
            env.may()
            ACC.update(end)
            answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan the mid-year exam")), 401, AGAIN)   # the guard, as on the exam pages
            same((len(w_exams()), XS.all_saved(), len(T._talks[id].lines)), (n, saved, 2))
            raises(Refused, env.may, OPEN)                               # and the chat's own check says the exam page's sentence
    w_records()

@t
def a_right_that_ends_while_the_ai_answers_refuses_its_step_and_changes_nothing():
    for end, who in ((lambda d: d["people"][UNA]["extras"].update(exams=W_YESTERDAY), UNA),
                     (lambda d: d["people"][UNA].update(off=True), UNA),
                     (lambda d: d["ways"]["off"].update(committee="2026-11-23T08:00:00"), None)):   # the shared code turned off
        fresh(); no_schedules(); w_records()
        n = len(w_exams())
        call = Script(reply(use("u1", "start_exam", dict(START_IN))), reply(say("Done.")), before=lambda m, s: len(call.sent) == 1 and ACC.update(end))
        with ai_on(call):
            c = w_person(UNA) if who else w_committee()
            id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
            answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan the mid-year exam")), 200)
            talk = T._talks[id]; ended(talk)
            same(results(call.sent[1])["u1"], OPEN)                       # the AI is told the exam page's sentence
            same((XS.all_saved(), len(w_exams())), ([], n))               # nothing was started and nothing is in the history
            same([l["kind"] for l in talk.lines], ["me", "ai"])
            answered(c.get(f"/api/plan/talks/{id}"), 401, AGAIN)            # the next request: the session no longer holds
    w_records()

@t
def the_real_env_works_on_a_plain_thread_with_no_request():
    fresh(); no_schedules(); w_records()
    n = len(w_exams())
    for keys, name, as_ in ((dict(who=UNA, via="code", n=0), UNA, f"{UNA}, with Plan with AI"),
                            (dict(role="committee"), "Timetable committee", "Timetable committee, with Plan with AI")):
        with A.app.test_request_context():
            flask.session.update(keys)
            env = A.AppEnv(A._plan_snapshot())
        same(env.name, name)
        out = {}
        def every():
            try:
                assert not flask.has_request_context() and not flask.has_app_context()
                out["may"] = env.may()
                out["pub"] = env.pub() is W_PUB
                out["cal"] = env.cal() == CAL
                out["settings"] = env.settings() == XSET.load(W_PUB)
                out["people"] = env.people() == ACC.listing(W_PUB)
                out["today"] = env.today() == A._exams_today()
                saved = env.create("exam", "Mid-Year 2027", ["Sec 3"], [], "2026-10-05", "2026-10-09", "started")
                out["load"] = env.load(saved["id"]) == saved
                out["all_saved"] = [s["id"] for s in env.all_saved()] == [saved["id"]]
                before, after = env.change(saved["id"], lambda s: s.update(name="Mid-Year Exam 2027"), lambda b, a: f"renamed {b['name']}")
                out["change"] = (before["name"], after["name"], after["saved_by"]) == ("Mid-Year 2027", "Mid-Year Exam 2027", name)
                gone = env.remove(saved["id"], after["rev"], "deleted")
                out["remove"] = gone["id"] == saved["id"] and env.load(saved["id"]) is None
                out["exam"] = saved["id"]
            except Exception as e:
                out["error"] = repr(e)
        th = threading.Thread(target=every); th.start(); th.join(WAIT)
        assert not th.is_alive() and "error" not in out, out
        same({k: v for k, v in out.items() if k != "exam"}, dict(may=None, pub=True, cal=True, settings=True, people=True, today=True, load=True,
                                                                 all_saved=True, change=True, remove=True))
        e = w_exams(out["exam"])
        same([(x["what"], x["as"], x["link"]) for x in e], [(w, as_, "/exams") for w in ("create", "edit", "delete")])
        same(e[1]["text"], "Mid-Year Exam 2027: renamed Mid-Year 2027")
    same(len(w_exams()), n + 6)

@t
def odd_input_is_refused_with_a_sentence_and_never_a_500():
    fresh(); no_schedules(); w_records()
    with ai_on(Script()):
        c = w_person(UNA)
        for body in ([1], "x", 5, dict(exam=5), dict(exam=["x"])):
            answered(c.post("/api/plan/talks", json=body), 400, WRONG_ANSWER)
        answered(c.post("/api/plan/talks", data="{not json", content_type="application/json"), 400, WRONG_ANSWER)
        answered(c.post("/api/plan/talks", json=dict(exam="nope")), 400, {"error": "That exam is not there any more."})
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
        u = f"/api/plan/talks/{id}"
        for body in ([1], dict(text=5), dict(text="hi", pick=3), dict(text=None)):
            answered(c.post(u + "/say", json=body), 400, WRONG_ANSWER)
        answered(c.post(u + "/say", json=dict(text="  ")), 400, {"error": T.EMPTY})
        answered(c.post(u + "/say", json=dict(text="hi", pick="Yes")), 400, {"error": T.NO_PICK})
        for body in ([1], dict(step=5), dict(step=None)):
            answered(c.post(u + "/undo", json=body), 400, WRONG_ANSWER)
        answered(c.post(u + "/undo", json=dict(step="nope")), 400, {"error": T.NO_STEP})
        answered(c.post(u + "/list/L1", json=dict(yes=True)), 400, {"error": "That list is not waiting any more."})   # Task 10 reads lists
        for body in (dict(yes="yes"), dict(), [True]):
            answered(c.post(u + "/list/L1", json=body), 400, WRONG_ANSWER)
        got, real = [], T.paste
        def paste(talk, env, text=None, filename=None, data=None, call=None):
            got.append((talk.id, text, filename, data, call is W.READ and call is not W.CALL)); raise Refused(NEXT_SAID)
        T.paste, W.READ = paste, (lambda text, facts_: dict(rows=[]))
        try:
            answered(c.post(u + "/list", json=dict(text="Sec 3, English, Paper 1, 90")), 400, {"error": NEXT_SAID})
            answered(c.post(u + "/list", data={"file": (io.BytesIO(b"PK\x03\x04 a book"), "papers.xlsx")}, content_type="multipart/form-data"), 400, {"error": NEXT_SAID})
            same(got, [(id, "Sec 3, English, Paper 1, 90", None, None, True), (id, None, "papers.xlsx", b"PK\x03\x04 a book", True)])
            for body in (dict(text=5), dict(), [1]):
                answered(c.post(u + "/list", json=body), 400, WRONG_ANSWER)
            answered(c.post(u + "/list", data={"other": "x"}, content_type="multipart/form-data"), 400, WRONG_ANSWER)
            big = b"x" * (LR.MOST_BYTES + 64 * 1024 + 1)
            answered(c.post(u + "/list", data=big, content_type="application/octet-stream"), 400, {"error": LR.BAD_FILE})
            answered(c.post(u + "/list", data={"file": (io.BytesIO(big), "big.xlsx")}, content_type="multipart/form-data"), 400, {"error": LR.BAD_FILE})
            same(len(got), 2)                                           # nothing too big, odd or empty reached paste
        finally: T.paste = real
        answered(c.get(u + "?after=-3"), 200)
        answered(c.delete(u), 200, {"ok": True})

@t
def after_is_read_alike_from_the_body_and_the_query_and_never_refused():
    fresh(); no_schedules(); w_records()
    with ai_on(Script(reply(say("One.")), reply(say("Two.")))):
        c = w_person(UNA)
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]; u = f"/api/plan/talks/{id}"
        answered(c.post(u + "/say", json=dict(text="first")), 200); w_done(c, id)          # lines 1 (me) and 2 (ai)
        for q, n in (("1", 1), ("2", 0), ("-3", 2), ("x", 2), ("1.5", 2), ("", 2)):
            same(len(answered(c.get(f"{u}?after={q}"), 200)["lines"]), n)
        for after in (-3, "x", True, 1.5, [1], {}, "1"):                  # a negative or a non-number counts as 0: never refused
            answered(c.post(u + "/undo", json=dict(step="nope", after=after)), 400, {"error": T.NO_STEP})
        v = answered(c.post(u + "/say", json=dict(text="second", after="2")), 200)
        same([l["text"] for l in v["lines"]][:1], ["second"])             # "2" counts as the query's 2 does (the answer, on its own thread, may be in the reply already)
        w_done(c, id)
        same(len(answered(c.post(u + "/stop", json=dict(after=-1)), 200)["lines"]), 4)

@t
def a_list_file_is_never_put_on_the_server_s_disk():
    import tempfile as TF, werkzeug.formparser as WF
    fresh(); no_schedules(); w_records()
    made = []
    def no_disk(*a, **k):
        made.append(1); raise AssertionError("a temp file was made")
    data = bytes(range(256)) * 4096                                    # 1 MB, more than Werkzeug keeps in memory (500 KB)
    got, real = [], T.paste
    def paste(talk, env, text=None, filename=None, data=None, call=None):
        got.append((filename, data)); raise Refused(NEXT_SAID)
    names = ("SpooledTemporaryFile", "TemporaryFile", "NamedTemporaryFile", "mkstemp")
    kept = {(m, n): getattr(m, n) for m in (TF, WF) for n in names if hasattr(m, n)}
    with ai_on(Script(), read=lambda text, facts_: dict(rows=[])):
        c = w_person(UNA)
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]; u = f"/api/plan/talks/{id}/list"
        T.paste = paste
        for (m, n) in kept: setattr(m, n, no_disk)
        try:
            answered(c.post(u, data={"file": (io.BytesIO(data), "papers.docx"), "note": "x"}, content_type="multipart/form-data"), 400, {"error": NEXT_SAID})
            r = c.post(u, input_stream=io.BytesIO(b'{"text": "Sec 3, English, Paper 1, 90"}'), content_type="application/json",
                       headers={"Transfer-Encoding": "chunked"})       # no Content-Length: refused before it is read
            answered(r, 400, {"error": LR.BAD_FILE})
        finally:
            for (m, n), f in kept.items(): setattr(m, n, f)
            T.paste = real
    same(made, [])
    same(got, [("papers.docx", data)])                                  # the file's bytes passed on whole, and once

@t
def one_talk_answers_with_its_call_and_reads_a_list_with_its_reader():
    fresh(); no_schedules(); w_records()
    call, seen = Script(reply(use("u1", "start_exam", dict(START_IN))), reply(say("Started."))), []
    def read(text, facts_):
        seen.append(text)
        return dict(rows=[dict(line=1, level="Sec 3", subject="English", paper="Paper 1", minutes=90, date=None, start=None, end=None, all=False, subjects=[])])
    with ai_on(call, read=read):
        c = w_person(UNA)
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]; u = f"/api/plan/talks/{id}"
        answered(c.post(u + "/say", json=dict(text="Plan the mid-year exam")), 200)
        v = w_done(c, id); exam = v["exam"]["id"]
        answered(c.post(u + "/list", json=dict(text="Sec 3, English, Paper 1, 90", after=v["last"])), 200)
        v = w_done(c, id, v["last"])
    same((len(call.replies), len(call.sent), len(seen)), (0, 2, 1))     # the answer ran on call, the list on read
    assert "English" in seen[0], seen
    same([l["kind"] for l in v["lines"]][:1], ["me"]); assert any(l["kind"] in ("list", "did") for l in v["lines"]), v["lines"]
    same([(p["level"], p["subject"], p["paper"]) for p in XS.load(exam)["papers"]], [("Sec 3", "English", "Paper 1")])

@t
def nothing_of_a_talk_reaches_the_server_s_log():
    fresh(); no_schedules(); w_records()
    words, teacher = "Kumquat", "Ms Aisha Rahman"                       # a made-up teacher on the sample timetable
    out, err = io.StringIO(), io.StringIO()
    root, h = logging.getLogger(), Logged()
    h.setLevel(logging.DEBUG)
    class Formatted(logging.Handler):
        def emit(self, r): h.lines.append(self.format(r))
    fh = Formatted(); fh.setLevel(logging.DEBUG)
    level = root.level
    root.addHandler(fh); root.setLevel(logging.DEBUG)
    real_out, real_err, real_view = sys.stdout, sys.stderr, T.view
    call = Script(reply(say(f"About {teacher}: noted."), use("u1", "start_exam", dict(START_IN))), reply(say(f"{teacher} and the {words} plan.")))
    try:
        sys.stdout, sys.stderr = out, err
        with ai_on(call):
            c = w_person(UNA)
            id = c.post("/api/plan/talks", json={}).get_json()["id"]
            r = c.post(f"/api/plan/talks/{id}/say", json=dict(text=f"Plan the {words} exam with {teacher} as chief"))
            assert r.status_code == 200, r.get_json()
            v = w_done(c, id)
            fails = []
            def broken(*a, **k):
                fails.append(1); raise RuntimeError(f"{words} {teacher}")
            T.view = broken
            r = c.get(f"/api/plan/talks/{id}"); T.view = real_view
            fails_status = (r.status_code, r.get_json())
            c.post(f"/api/plan/talks/{id}/undo", json=dict(step=v["lines"][1]["step"]))
            c.post(f"/api/plan/talks/{id}/stop"); c.delete(f"/api/plan/talks/{id}")
    finally:
        sys.stdout, sys.stderr, T.view = real_out, real_err, real_view
        root.removeHandler(fh); root.setLevel(level)
    same(fails_status, (500, {"error": "The app could not do that. Try again."}))
    assert any("RuntimeError" in l for l in h.lines), h.lines               # the fault is logged: its type and frames
    every = "\n".join(h.lines) + out.getvalue() + err.getvalue()
    for bit in (words, teacher, "Aisha", "Rahman", "chief", "noted"):
        assert bit.casefold() not in every.casefold(), (bit, every[-800:])
    same([l["kind"] for l in v["lines"]], ["me", "did", "ai"])
    assert teacher in v["lines"][0]["text"] and teacher in v["lines"][2]["text"], "the person sees the names"


w_server_off()                                           # the end of the route block: later tests have them only through w_server()
assert store.published is _W_PUBLISHED


# ---------------------------------------------------------------- the agreed list inside a talk (plan/listjob.py)
from plan import docask as DA, docgrid as DG, docput as DP  # noqa: E402

def a_reader(meant=None, seen=None, hook=None):
    """a scripted reader (text, facts) -> rows: each line "level, subject, paper, minutes, date, start" is a row; meant gives
    the subjects a row's words stand for (by the words' start)"""
    def call(text, facts_):
        if seen is not None: seen.append((text, facts_))
        if hook: hook()
        rows = []
        for i, line in re.findall(r"(?m)^(\d+): (.*)$", text):
            i, f = int(i), [x.strip() for x in line.split(",")]
            if len(f) < 4: continue
            f += [""] * (6 - len(f))
            sub = next((v for k, v in (meant or {}).items() if f[1].startswith(k)), [])
            rows.append(dict(line=i, level=f[0], subject=f[1], paper=f[2], minutes=int(f[3]) if f[3].isdigit() else None,
                             date=f[4] or None, start=f[5] or None, end=None, all=False, subjects=list(sub)))
        return dict(rows=rows)
    return call

def no_reader(text, facts_): raise AssertionError("the reader was called")

def list_talk(staff=(), pub=None):
    """a talk on a new exam over the list's made-up timetable"""
    fresh(); no_schedules()
    env, talk = a_talk(staff=staff, pub=pub or a_list_pub())
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    return env, talk

def pasted(talk, env, text=None, call=None, **kw):
    at = len(talk.lines); T.paste(talk, env, text=text, call=call, **kw); ended(talk)
    same(T._running[0], 0)
    return next((l for l in reversed(talk.lines[at:]) if l["kind"] == "list"), talk.lines[-1])
def not_used(talk):
    """what the last "Not used" line says: [dict(line, text: why)]"""
    return [dict(line=u["line"], text=u["why"]) for u in next(l for l in reversed(talk.lines) if l["kind"] == "unused")["left"] if u["why"]]

def papers_of(env, talk): return sorted((p["level"], p["subject"], p["paper"]) for p in env.load(talk.exam)["papers"])
def list_lines(talk): return [l for l in talk.lines if l["kind"] == "list"]
ENG = "Sec 3, English Language G3, Paper 1, 90, 2026-10-06, 08:00"
SCI = "Sec 3, Combined Science, Paper 1, 60, 2026-10-07, 08:00"
LIT = "Sec 4, Literature, Paper 1, 60, 2026-10-08, 10:00"
MATHS = "Sec 3, Maths, Paper 1, 60, 2026-10-07, 10:00"
BOTH = {"Maths": ["Mathematics G2", "Mathematics G3"]}

@t
def three_plain_rows_go_in_as_one_step_and_its_undo_takes_out_exactly_those():
    env, talk = list_talk()
    answer(talk, env, "Add", reply(use("t1", "set_papers", dict(add=[dict(level="Sec 4", subject="English", paper="Paper 1", minutes=60, who=None, together=None)], change=[], remove=[]))), reply(say("ok")))
    before, hour, seen = papers_of(env, talk), len(T._starts), []
    last = pasted(talk, env, "\n".join([ENG, SCI, LIT]), call=a_reader(seen=seen))
    same(len(seen), 1); same(len(T._starts), hour + 1)                        # one piece: one answer of the hour
    same(texts(talk, "me")[-1], "Pasted a list of 3 lines.")
    did = [l for l in talk.lines if l["kind"] == "did"][-1]
    same((did["text"], did["undo"]), ("Put 3 papers in the draft: their words are the timetable's own", True))
    same(papers_of(env, talk), sorted(before + [("Sec 3", "English Language G3", "Paper 1"), ("Sec 3", "Combined Science", "Paper 1"), ("Sec 4", "Literature", "Paper 1")]))
    same({k: last[k] for k in ("kind", "text", "table", "buttons", "left", "list")}, dict(kind="list", text="3 papers are in.", table=None, buttons=[], left=[], list=None))
    v = T.view(talk, env)
    same((v["working"], v["progress"], v["can"]), (False, "", dict(say=True, list=True, stop=False, why="")))
    same([l for l in v["lines"] if l["kind"] == "list"], [last]); same([l["kind"] for l in v["lines"]][-2:], ["list", "ask"])
    raw = repr(vars(talk))
    for bit in (ENG, SCI, "08:00\nSec 3"):
        assert bit not in raw, bit                                            # the raw text stays nowhere in the talk
    assert "3 papers in the timetable's own words went in at once" in talk.notes[-1], talk.notes
    call = answer(talk, env, "What now?", reply(say("ok")))
    assert any("went in at once" in u for u in user_texts(call.sent[0])), "the AI is told the result"
    assert all(ENG not in u for u in user_texts(call.sent[0]))
    T.undo(talk, env, did["step"])
    same(papers_of(env, talk), before)

@t
def a_mixed_list_asks_once_and_yes_puts_the_other_lines_in_tied():
    env, talk = list_talk()
    last = pasted(talk, env, "\n".join([ENG, MATHS, "Sec 5, Art, Paper 1, 60, 2026-10-08, 08:00"]), call=a_reader(BOTH))
    same(texts(talk, "did")[-1], "Put 1 paper in the draft: its words are the timetable's own")
    same(last["text"], "1 paper is in. 1 line needs a yes. 1 line was not put in.")
    same(last["table"], dict(head=["As written", "Read as", "Date", "Start"], rows=[["Sec 3 Maths Paper 1", "Mathematics G2, Mathematics G3", "Wed 7 Oct", "10:00"]]))
    same((last["buttons"], not_used(talk)), (["Yes, all", "Not now"], [dict(line=3, text="Sec 5 is not a level of this exam.")]))
    lid = last["list"]; assert isinstance(lid, str) and lid
    same(papers_of(env, talk), [("Sec 3", "English Language G3", "Paper 1")])     # nothing of Sec 5, nothing waiting yet
    assert "Sec 5" not in talk.notes[-1] and "1 line was not used" in talk.notes[-1] and 'line 2 "Sec 3 Maths Paper 1" read as Mathematics G2, Mathematics G3' in talk.notes[-1], talk.notes
    v = T.view(talk, env)
    same(v["can"], dict(say=True, list=False, stop=False, why="Say Yes, all or Not now to the list above first."))
    raises(Refused, lambda: T.paste(talk, env, text=SCI, call=no_reader), T.WAIT_LIST)
    raises(Refused, lambda: T.confirm_list(talk, env, "other", True), T.NOT_WAITING)
    n = last["n"]
    T.confirm_list(talk, env, lid, True)
    same(texts(talk, "did")[-1], "Put 2 papers in the draft, as read above")
    ms = [p for p in env.load(talk.exam)["papers"] if p["subject"].startswith("Mathematics")]
    same(sorted((p["subject"], p["together"], p["date"], p["start"], p["minutes"]) for p in ms),
         [("Mathematics G2", "Sec 3 Maths Paper 1", "2026-10-07", "10:00", 60), ("Mathematics G3", "Sec 3 Maths Paper 1", "2026-10-07", "10:00", 60)])
    line = next(l for l in talk.lines if l["n"] == n)
    same((line["buttons"], line["list"], line["table"]["rows"][0][0]), ([], None, "Sec 3 Maths Paper 1"))
    raises(Refused, lambda: T.confirm_list(talk, env, lid, True), T.NOT_WAITING)           # not twice
    assert "Yes, all" in talk.notes[-1], talk.notes
    same(T.view(talk, env)["can"]["list"], True)

@t
def not_now_leaves_the_draft_as_it_was():
    env, talk = list_talk()
    lid = pasted(talk, env, "\n".join([MATHS, "Sec 3, Maths, Paper 2, 60, 2026-10-08, 10:00"]), call=a_reader(BOTH))["list"]
    before = env.load(talk.exam)
    T.confirm_list(talk, env, lid, False)
    same(env.load(talk.exam), before)
    same(texts(talk, "sys")[-1], "Left out: 2 lines of the list.")
    same((list_lines(talk)[-1]["buttons"], list_lines(talk)[-1]["list"]), ([], None))
    assert "Not now" in talk.notes[-1], talk.notes
    raises(Refused, lambda: T.confirm_list(talk, env, lid, True), T.NOT_WAITING)

@t
def the_ai_corrects_a_line_for_every_line_of_the_same_words_and_accepts_on_the_persons_word():
    env, talk = list_talk()
    text = "\n".join([MATHS, "Sec 3, Maths, Paper 2, 60, 2026-10-08, 10:00", "Sec 3, Science, Paper 1, 60, 2026-10-09, 08:00"])
    last = pasted(talk, env, text, call=a_reader(dict(BOTH, Science=["Combined Science"])))
    n, lid = last["n"], last["list"]
    call = answer(talk, env, "Only G3 sits maths", reply(use("t1", "correct_list", dict(line=1, subjects=["mathematics g3"])),
                                                       use("t2", "correct_list", dict(line=3, subjects=["Music"])),
                                                       use("t3", "correct_list", dict(line=9, subjects=["Mathematics G3"])),
                                                       use("t4", "correct_list", dict(line=3, subjects=[])),
                                                       use("t5", "accept_list", dict(said="Only G3"))), reply(say("ok")))
    r = results(call.sent[-1])
    same([r[k] for k in ("t1", "t2", "t3", "t4")], ["Lines 1 and 2 are now read as Mathematics G3.", "Sec 3 has no subject called Music.",
                                                    "Line 9 is not waiting for a yes.", "Give the subjects the line stands for."])
    line = next(l for l in talk.lines if l["n"] == n)
    same([row[:2] for row in line["table"]["rows"]], [["Sec 3 Maths Paper 1", "Mathematics G3"], ["Sec 3 Maths Paper 2", "Mathematics G3"], ["Sec 3 Science Paper 1", "Combined Science"]])
    same(list_lines(talk)[-1]["n"], n)                                         # the same line, rebuilt in place
    assert json.loads(r["t5"])["text"] == "Put 3 papers in the draft, as read above", r["t5"]      # "Only G3" was typed: said passes
    same(papers_of(env, talk), [("Sec 3", "Combined Science", "Paper 1"), ("Sec 3", "Mathematics G3", "Paper 1"), ("Sec 3", "Mathematics G3", "Paper 2")])
    same({p["together"] for p in env.load(talk.exam)["papers"]}, {""})
    same((line["buttons"], line["list"]), ([], None))
    raises(Refused, lambda: T.confirm_list(talk, env, lid, True), T.NOT_WAITING)
    call = answer(talk, env, "x", reply(use("t1", "accept_list", dict(said="x")), use("t2", "correct_list", dict(line=1, subjects=["Mathematics G3"]))), reply(say("ok")))
    r = results(call.sent[-1]); same([r["t1"], r["t2"]], ["No list is waiting.", "No list is waiting."])

@t
def accept_list_needs_the_persons_own_yes():
    env, talk = list_talk()
    pasted(talk, env, MATHS, call=a_reader(BOTH))
    before = env.load(talk.exam)
    call = answer(talk, env, "hmm, let me think", reply(use("t1", "accept_list", dict(said="yes, put them in"))), reply(say("ok")))
    same(results(call.sent[-1])["t1"], "The person has not said yes to the list in their own words.")
    same(env.load(talk.exam), before); assert talk.waiting

@t
def what_is_too_big_empty_or_early_is_refused_and_changes_nothing():
    fresh(); no_schedules()
    env, talk = a_talk(pub=a_list_pub())
    env, talk = list_talk()
    n = len(talk.lines)
    for kw, sentence in ((dict(filename="papers.docx", data=b"x" * (5 * 1024 * 1024 + 1)), BAD_FILE),
                         (dict(text="x" * 20001), LONG_LIST), (dict(text="  \n "), "Paste the list, or give a PDF, Word or Excel file."),
                         (dict(), "Paste the list, or give a PDF, Word or Excel file."), (dict(filename="papers.pdf", data=b"%PDF"), BAD_FILE),
                         (dict(filename="papers.xlsx", data=an_xlsx([[" "]])), "Paste the list, or give a PDF, Word or Excel file.")):
        raises(Refused, lambda: T.paste(talk, env, call=no_reader, **kw), sentence)
    T.paste(talk, env, text="x" * 20000, call=lambda t_, f: dict(rows=[])); ended(talk)            # 20,000 is still read
    same(list_lines(talk)[-1]["text"], "No paper was found in the list.")
    env.right = False
    raises(Refused, lambda: T.paste(talk, env, text=ENG, call=no_reader), OPEN)
    same((talk.working, T._running[0]), (False, 0))

@t
def stop_ends_the_job_and_nothing_of_the_list_is_put_in():
    env, talk = list_talk()
    inside, go = threading.Event(), threading.Event()
    def hook():
        inside.set(); assert go.wait(WAIT), "the test never let the reader go"
    before = env.load(talk.exam)
    T.paste(talk, env, text="\n".join([ENG, SCI, "a heading"]), call=a_reader(hook=hook))       # one piece: Stop after it is read
    assert inside.wait(WAIT), "the reader was never called"
    v = T.view(talk, env)
    same((v["working"], v["progress"], v["can"]), (True, "Reading the list: 0 of 3 lines", dict(say=False, list=False, stop=True, why=T.READING)))
    raises(Refused, lambda: T.paste(talk, env, text=ENG, call=no_reader), T.READING)
    raises(Refused, lambda: T.say(talk, env, "hello", call=Script()), T.READING)
    raises(Refused, lambda: T.undo(talk, env, "x"), T.WAIT_UNDO)
    raises(Refused, lambda: T.confirm_list(talk, env, "x", True), T.READING)
    T.stop(talk); go.set(); ended(talk)
    same(texts(talk, "sys")[-1], "Stopped. Nothing of the list was put in.")
    same(env.load(talk.exam), before); same(list_lines(talk), [])
    same(T._running[0], 0); same(T.view(talk, env)["can"], dict(say=True, list=True, stop=False, why=""))

@t
def the_lines_of_a_later_piece_are_the_lists_own_and_the_progress_counts_them():
    env, talk = list_talk()
    seen, progress = [], []
    def hook():                                                                # the second piece is held until the page says the first is read
        end = time.monotonic() + WAIT
        while len(seen) > 1 and T.view(talk, env)["progress"].startswith("Reading the list: 0") and time.monotonic() < end: time.sleep(.01)
        progress.append(T.view(talk, env)["progress"])
    text = "\n".join(["a heading"] * 41 + [ENG, "Sec 9, Art, Paper 1, 60, 2026-10-06, 08:00", SCI])
    last = pasted(talk, env, text, call=a_reader(seen=seen, hook=hook))
    same(len(seen), 2); assert progress[0].startswith("Reading the list: 0 of 44") and progress[1] in ("Reading the list: 40 of 44 lines", "Reading the list: 4 of 44 lines"), progress
    same(not_used(talk), [dict(line=43, text="Sec 9 is not a level of this exam.")])
    same(last["text"], "2 papers are in. 1 line was not put in.")

@t
def a_name_goes_to_the_reader_as_a_code_and_comes_back_a_name():
    env, talk = list_talk(staff=STAFF)
    seen = []
    kid = env.pub()["model"]["students"][0]
    text = "\n".join([f"Sec 3, Maths with {TAN}, Paper 1, 60, 2026-10-07, 10:00", f"Note: {kid['id']} {kid['name']} sits in the hall"])
    last = pasted(talk, env, text, call=a_reader(BOTH, seen=seen))
    code = talk.names.code(TAN)
    sent = seen[0][0]
    assert code in sent and all(bit not in sent for bit in ("Tan", "Wei Ling", kid["id"], kid["name"])), sent
    assert all(kid["id"] not in json.dumps(f_) and "Tan" not in json.dumps(f_) for _, f_ in seen)
    same(last["table"]["rows"][0][0], f"Sec 3 Maths with {TAN} Paper 1")
    call = answer(talk, env, "ok", reply(say("ok")))
    every = json.dumps(call.sent[0]["messages"])
    assert code in every and "Wei Ling" not in every, every[-600:]

@t
def a_list_of_many_pieces_is_one_answer_of_the_hour():
    env, talk = list_talk()
    seen, text = [], "\n".join([ENG] + ["a heading"] * 40 + [SCI])
    try:
        T._starts.extend([T._now()] * (T.LIMITS["an_hour"] - 1 - len(T._starts)))            # the list takes the 60th, and both its pieces are read
        pasted(talk, env, text, call=a_reader(seen=seen))
        same((len(seen), len(T._starts), list_lines(talk)[-1]["text"]), (2, T.LIMITS["an_hour"], "2 papers are in."))
        before, n = env.load(talk.exam), len(talk.lines)
        raises(Refused, lambda: T.paste(talk, env, text=text, call=no_reader), T.BUSY)
        same((env.load(talk.exam), len(talk.lines), talk.working), (before, n, False))
    finally:
        T._starts.clear()

@t
def a_reader_that_fails_the_deadline_or_a_right_that_ends_puts_nothing_in():
    env, talk = list_talk()
    before = env.load(talk.exam)
    def broken(text, facts_): raise RuntimeError("Ms Secret Person")
    h = logged()
    pasted(talk, env, ENG, call=broken)
    same(texts(talk, "sys")[-1], AI.READ_FAILED)
    assert all("Secret" not in l for l in h.lines); logging.getLogger("plan").removeHandler(h)
    was = T.LIMITS["list_job"]; T.LIMITS["list_job"] = 0
    try: pasted(talk, env, ENG, call=a_reader())
    finally: T.LIMITS["list_job"] = was
    same(texts(talk, "sys")[-1], "Reading the list took too long, so it stopped. Nothing of it was put in.")
    def ends(): env.right = False
    pasted(talk, env, ENG, call=a_reader(hook=ends))                          # the right ends while the piece is read
    same(texts(talk, "sys")[-1], OPEN)
    env.right = True
    same(env.load(talk.exam), before); same(list_lines(talk), [])
    pasted(talk, env, "\n".join([ENG, ENG.replace("90", "60")]), call=a_reader())      # match asks about a repeat; one goes in
    same(not_used(talk), [dict(line=2, text="Row 2 repeats row 1.")])

@t
def a_file_in_the_apps_own_layout_goes_in_without_the_reader():
    env, talk = list_talk()
    data = P.paper_list_xlsx(dict(levels=["Sec 3"], papers=[a_paper("Sec 3", "Mathematics G3", 90, "2026-10-06", "08:00", "groups", "Maths"),
                                                            a_paper("Sec 3", "English Language G3", 120, None, None, "level")]))
    hour = len(T._starts)
    last = pasted(talk, env, filename="papers.xlsx", data=data, call=no_reader)
    same(len(T._starts), hour)                                                # no AI: no answer of the hour
    same(texts(talk, "me")[-1], "Gave the file papers.xlsx.")
    same(last["text"], "2 papers are in.")
    got = {p["subject"]: (p["minutes"], p["date"], p["start"], p["who"], p["together"]) for p in env.load(talk.exam)["papers"]}
    same(got, {"Mathematics G3": (90, "2026-10-06", "08:00", "groups", "Maths"), "English Language G3": (120, None, None, "level", "")})
    last = pasted(talk, env, filename="papers.xlsx", data=data, call=no_reader)      # again: changed never doubled
    same(len(env.load(talk.exam)["papers"]), 2); same(last["text"], "2 papers are in.")
    n = len(talk.lines)
    raises(Refused, lambda: T.paste(talk, env, filename="bad.xlsx", data=an_xlsx([P.HEADER, ["Sec 3", "Art", "P1", "long"]]), call=no_reader),
           "Row 2: the minutes must be a whole number.")                     # said at once: the file is read before a job starts
    same((len(talk.lines), talk.working), (n, False))

@t
def the_practice_reader_walks_a_list_in_its_own_layout():
    env, talk = list_talk()
    was, real = os.environ.get("TYPED_REQUEST_MODEL"), AI._real_read
    def no_network(*a, **k): raise AssertionError("a test reached for the real AI")
    os.environ["TYPED_REQUEST_MODEL"] = "mock"; AI._real_read = no_network
    try:
        last = pasted(talk, env, "\n".join(["Level, Subject, Paper, Minutes, Date, Start", ENG, SCI, LIT, MATHS]))
    finally:
        AI._real_read = real
        if was is None: os.environ.pop("TYPED_REQUEST_MODEL", None)
        else: os.environ["TYPED_REQUEST_MODEL"] = was
    same(last["text"], "3 papers are in. 1 line needs a yes.")
    same(last["table"]["rows"], [["Sec 3 Maths Paper 1", "Mathematics G2, Mathematics G3", "Wed 7 Oct", "10:00"]])
    T.confirm_list(talk, env, last["list"], True)
    ms = sorted((p["subject"], p["together"]) for p in env.load(talk.exam)["papers"] if p["subject"].startswith("Math"))
    same(ms, [("Mathematics G2", "Sec 3 Maths Paper 1"), ("Mathematics G3", "Sec 3 Maths Paper 1")])
    same(len(env.load(talk.exam)["papers"]), 5)

@t
def a_list_pasted_over_http_with_the_practice_reader():
    fresh(); no_schedules(); w_records()
    was = os.environ.get("TYPED_REQUEST_MODEL")
    os.environ["TYPED_REQUEST_MODEL"] = "mock"
    try:
        with w_server(), ai_on(None):                         # the route's CALL is None, as on the server: the practice helper
            real = AI._real_read
            def no_network(*a, **k): raise AssertionError("a test reached for the real AI")
            AI._real_read = no_network
            try:
                c = w_person(UNA)
                id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
                answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Mid-Year 2027, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09")), 200)
                assert w_done(c, id)["exam"], "the practice helper started the exam"
                v = answered(c.post(f"/api/plan/talks/{id}/list", json=dict(text="Sec 3, English, Paper 1, 90, 2026-10-06, 08:00\nSec 4, Literature, Paper 1, 60")), 200)
                same([l["text"] for l in v["lines"] if l["kind"] == "me"][-1], "Pasted a list of 2 lines.")   # the job, on its own thread, may have put its lines after it already
                v = w_done(c, id)
                same([(l["kind"], l["text"]) for l in v["lines"] if l["kind"] in ("did", "list")][-2:],
                     [("did", "Put 2 papers in the draft: their words are the timetable's own"), ("list", "2 papers are in.")])
                same(answered(c.post(f"/api/plan/talks/{id}/list/nope", json=dict(yes=True)), 400), {"error": T.NOT_WAITING})
            finally: AI._real_read = real
    finally:
        if was is None: os.environ.pop("TYPED_REQUEST_MODEL", None)
        else: os.environ["TYPED_REQUEST_MODEL"] = was


@t
def what_is_sent_holds_no_name_and_no_id():
    """every made-up person's full name and short name, and the students' names and IDs, in a list: none of it is sent"""
    pub = a_list_pub(); kids_ = pub["model"]["students"][:2]; kids_[0].update(id="CT0999123", name="Alicia Ng Bo"); kids_[1].update(id="CT0999124", name="Siti Aminah")
    env, talk = list_talk(staff=((TAN, "TWL"), (RIZAL, "RZ"), (LIM, "LMX"), KOH), pub=pub); seen = []
    who = [TAN, RIZAL, LIM, KOH, "TWL", "RZ", "LMX", "Alicia Ng Bo", "Siti Aminah", "CT0999123", "CT0999124", "Alicia Ng", "Tan Wei Ling"]
    pasted(talk, env, "\n".join(f"Sec 3, English Language G3, Paper {i}, 60, {n}" for i, n in enumerate(who, 1)), call=a_reader(seen=seen))
    sent = json.dumps([AI.read_args(*x) for x in seen], ensure_ascii=False); assert len(seen) == 1 and sent.count("Paper") > len(who)
    for n in who: assert n not in sent, n
    same(len(re.findall(r", T\d\d", sent)), 8); same(sent.count(", a student"), 5)

@t
def the_real_read_joins_every_text_block_and_closes_its_stream_on_stop():
    """a made-up client in place of the real one: nothing leaves the machine"""
    class Block:
        def __init__(self, text): self.type, self.text = "text", text
    class Stream:
        def __init__(self, events, final, log): self.events, self.final, self.log = events, final, log
        def __enter__(self): return self
        def __exit__(self, *a): self.log.append("closed")
        def __iter__(self):
            for e in self.events: self.log.append(e); yield e
        def get_final_message(self): return self.final
    class Client:
        def __init__(self, stream): self.beta = type("B", (), {})(); self.beta.messages = type("M", (), {})(); self.beta.messages.stream = lambda **kw: stream
    half = json.dumps(dict(rows=[ROW_OF]))
    final = type("R", (), dict(stop_reason="end_turn", content=[Block(half[:10]), Block(half[10:])]))()
    was, model = AI._client, os.environ.get("TYPED_REQUEST_MODEL")
    try:
        os.environ["TYPED_REQUEST_MODEL"] = ""
        log = []; AI._client = lambda: Client(Stream(["e1", "e2"], final, log))
        same(AI.read_piece("x", FACTS), read_of(ROW_OF)); same(log, ["e1", "e2", "closed"])         # split over two blocks
        stop, log = threading.Event(), []
        class Stopping(Stream):                                               # Stop is pressed while the first event comes
            def __iter__(self):
                for e in self.events: self.log.append(e); stop.set(); yield e
        AI._client = lambda: Client(Stopping(["e1", "e2", "e3"], final, log))
        raises(AI.ReadFailed, lambda: AI.read_piece("x", FACTS, stop=stop), AI.READ_FAILED); same(log, ["e1", "closed"])
        log = []
        raises(AI.ReadFailed, lambda: AI.read_piece("x", FACTS, deadline=time.monotonic() - 1), AI.READ_FAILED); same(log, [])
        log = []; AI._client = lambda: Client(Stream(["e1"], final, log))
        raises(AI.ReadFailed, lambda: AI.read_piece("x", FACTS, stop=threading.Event(), deadline=time.monotonic() - 1), AI.READ_FAILED)
        same(AI.read_piece("x", FACTS, call=lambda t_, f: dict(rows=[ROW_OF]), stop=threading.Event(), deadline=time.monotonic() + 60), read_of(ROW_OF))
    finally:
        AI._client = was
        if model is None: os.environ.pop("TYPED_REQUEST_MODEL", None)
        else: os.environ["TYPED_REQUEST_MODEL"] = model


@t
def the_apps_check_after_a_list_says_its_first_five_errors():
    env, talk = list_talk()
    real = facts.checks
    facts.checks = lambda *a: dict(errors=[f"Problem {i}." for i in range(1, 8)], warnings=[], unchecked="Clashes not checked: no students yet.", hidden=0)
    try: pasted(talk, env, ENG, call=a_reader())
    finally: facts.checks = real
    same(texts(talk, "sys")[-2:], ["Clashes not checked: no students yet.",
                                   "The app's check says:\nProblem 1.\nProblem 2.\nProblem 3.\nProblem 4.\nProblem 5.\nand 2 more: see the Papers tab."])
    same(kinds(talk)[-5:], ["did", "sys", "sys", "list", "ask"])


# ---------------------------------------------------------------- the agreed list, fix round 1
# ---------------------------------------------------------------- an exam from a rough document (plan/listjob.py, plan/docask.py)
import random  # noqa: E402
import doc_env as DE  # noqa: E402

DOC = [["Date", "Sec 3", "Sec 4"],
       ["Mon 5 Oct", "English Language G3 Paper 1\n8.00 - 9.50", "Mathematics Paper 1\n8.00 - 10.00"],
       ["Tue 6 Oct", "Combined Science\n8.00 - 9.30", "Literature\n10.30"],
       ["Wed 7 Oct", "Design & Technology (Lower)\n8.00 - 9.00", "English Paper 1\n8.00 - 9.50"]]
TOP = ["Mid-Year 2026 Examination, Sec 3 and Sec 4", "5 Oct to 9 Oct. Report at 7.45. Papers start at 8.00 and 10.30.", "No Literature on Friday."]
ABOUT = dict(name="Mid-Year 2026", kind="exam", levels=["Sec 3", "Sec 4"], start="2026-10-05", end="2026-10-09", report="07:45", starts=["08:00", "10:30"], lines=[1, 2])
def a_wish_of(line=3, words="No Literature on Friday.", kind="days", must=True, who=dict(level="", subject="Literature", paper=""), **kw):
    return dict(dict(line=line, words=words, kind=kind, must=must, who=dict(who), other=dict(level="", subject="", paper=""), only=False, dates=[], weekdays=["Friday"] if kind == "days" else [], rule="", time="", days=0), **kw)

def grid_reader(about=None, wishes=(), meant=None, seen=None, hook=None, year=None):
    """a stand-in for the AI that reads numbered lines: "date | level | subject paper, start - end" is a paper"""
    clock = lambda t: "%02d:%s" % ((int(t.split(".")[0]) - 1) % 12 + 1 + (12 if int(t.split(".")[0]) < 7 else 0), t.split(".")[1])
    def call(text, facts_):
        if seen is not None: seen.append((text, facts_))
        if hook: hook()
        rows = []; numbers = {int(n) for n in re.findall(r"(?m)^(\d+): ", text)}
        for n, line in re.findall(r"(?m)^(\d+): (.*)$", text):
            f = [x.strip() for x in line.split(" | ")]
            if len(f) != 3: continue
            d = _dt.datetime.strptime("%s %d" % (" ".join(f[0].split()[-2:]), year or facts_["year"]), "%d %b %Y").date().isoformat()
            words, _, when = f[2].partition(", "); m = re.match(r"(.*?) ?(Paper \d+)?$", words); t_ = re.findall(r"\d+\.\d\d", when)
            rows.append(dict(line=int(n), level=f[1], subject=m.group(1), paper=m.group(2) or "", minutes=None, date=d, start=clock(t_[0]) if t_ else None, end=clock(t_[1]) if len(t_) > 1 else None,
                             all=False, subjects=next((list(v) for k, v in (meant or {}).items() if m.group(1).startswith(k)), [])))
        return dict(rows=rows, about=about if about and 1 in numbers else {}, wishes=[w for w in wishes if w["line"] in numbers])
    return call

def a_doc(table=DOC, top=TOP): return DE.a_word(*top, table)
def doc_talk(staff=(), today=_dt.date(2026, 9, 1)):
    fresh(); no_schedules(); env, talk = a_talk(staff=staff, pub=a_list_pub(), today=today); return env, talk
def gave(talk, env, data=None, call=None, name="rough.docx"):
    T.paste(talk, env, filename=name, data=a_doc() if data is None else data, call=call); ended(talk); same(T._running[0], 0); return talk.lines[-1]
def asked(talk, q): return next((l for l in reversed(talk.lines) if l.get("q") == q and l.get("ask")), None)
def press(talk, env, q, answer_): T.answer_ask(talk, env, asked(talk, q)["ask"], answer_)
def look_at(talk, env): return {(p["level"], p["subject"], p["paper"]): (p["minutes"], p["date"], p["start"]) for p in env.load(talk.exam)["papers"]}
def by_subject(s, name): return next(p for p in s["papers"] if p["subject"] == name)

@t
def words_read_as_a_subject_in_one_row_are_read_so_in_every_row():
    m = a_list_pub()["model"]; sums = ["Mathematics G3"]; seen_ = lambda got: [(e["line"], e["subject"]) for e in got["other"]]
    got = LR.match([a_row(1, "Sums (G3)"), a_row(2, "sums  (g3)", paper="Paper 2", subjects=sums), a_row(3, "Sums (G3)", paper="Paper 3", subjects=["No Such"]), a_row(4, "Shapes")], m, ["Sec 3"])
    same((seen_(got), got["plain"]), ([(1, "Mathematics G3"), (2, "Mathematics G3"), (3, "Mathematics G3")], [])); same([(u["line"], u["why"]) for u in got["unmatched"]], [(4, "Sec 3 has no subject called Shapes.")])
    got = LR.match([a_row(1, "Sums"), a_row(2, "Sums", paper="Paper 2", subjects=sums), a_row(3, "Sums", paper="Paper 3", subjects=["Mathematics G2"])], m, ["Sec 3"])
    same((seen_(got), [u["line"] for u in got["unmatched"]]), ([(2, "Mathematics G3"), (3, "Mathematics G2")], [1]))                # read in two ways: not guessed
    got = LR.match([a_row(1, "Sums", level="Sec 4"), a_row(2, "Sums", subjects=sums)], m, ["Sec 3", "Sec 4"]); same([u["line"] for u in got["unmatched"]], [1])      # another level has its own subjects

@t
def the_first_talk_after_a_restart_waits_for_the_students_names():
    was = student_names.ready, student_names.get; read = []
    student_names.ready = lambda: bool(read); student_names.get = lambda: read.append(1) or {}
    try: T._need_names(a_list_pub()); same(len(read), 1)
    finally: student_names.ready, student_names.get = was

@t
def a_document_s_number_finds_the_exam_s_paper_of_that_name():
    env, talk = list_talk(); pasted(talk, env, ENG, call=a_reader()); pasted(talk, env, ENG.replace("Paper 1", "1").replace("90", "75"), call=a_reader())
    same(look_at(talk, env), {("Sec 3", "English Language G3", "Paper 1"): (75, "2026-10-06", "08:00")})
    from exams import wishes as W; paper = dict(level="Sec 3", subject="Art", paper="Paper 1")
    assert W.is_for(dict(level="", subject="art", paper="1"), paper) and not W.is_for(dict(level="", subject="art", paper="2"), paper)

@t
def an_exam_with_both_names_changes_the_one_the_document_writes():
    env, talk = list_talk(); pasted(talk, env, ENG, call=a_reader()); pid = env.load(talk.exam)["papers"][0]["id"]
    env.by_hand(talk.exam, edit=lambda s: (s["papers"][0].update(paper="1"), s["papers"].append(dict(s["papers"][0], id="both", paper="Paper 1", date="2026-10-07"))))
    pasted(talk, env, ENG.replace("90", "75").replace("10-06", "10-07"), call=a_reader())
    same(look_at(talk, env), {("Sec 3", "English Language G3", "1"): (90, "2026-10-06", "08:00"), ("Sec 3", "English Language G3", "Paper 1"): (75, "2026-10-07", "08:00")})
    pasted(talk, env, ENG.replace("Paper 1", "1").replace("90", "80"), call=a_reader())
    same([look_at(talk, env)["Sec 3", "English Language G3", x][0] for x in ("1", "Paper 1")], [80, 75])
    answer(talk, env, "Longer", reply(use("t1", "set_papers", dict(add=[], change=[dict(id=pid, level=None, subject=None, paper=None, minutes=95, who=None, together=None)], remove=[]))), reply(say("ok")))
    same(look_at(talk, env)["Sec 3", "English Language G3", "1"][0], 95)

@t
def an_uploaded_list_keeps_a_suggested_time_when_it_writes_the_paper_s_name_another_way():
    paper = lambda id, name: dict(id=id, level="Sec 3", subject="Art", paper=name, date="2026-10-06", start="08:00"); marks = lambda *ps: dict(papers=list(ps), suggested=["a"])
    same(P.keep_suggested(marks(paper("a", "2")), [paper("n", "Paper 2")])["suggested"], ["n"])
    same(P.keep_suggested(marks(paper("a", "2"), paper("b", "Paper 2")), [paper("m", "Paper 2"), paper("n", "2")])["suggested"], ["n"])      # an exam with both: each is itself
    same(P.keep_suggested(marks(paper("a", "2")), [paper("n", "Paper 3")])["suggested"], [])

@t
def letters_that_are_only_codes_never_reach_the_ai():
    env, talk = doc_talk(); seen = []; table = [DOC[0], ["Mon 5 Oct", "English Language G3 \uf054\uf061\uf06e\n8.00 - 9.50", "(cid:55)(cid:68)(cid:81)"]]
    gave(talk, env, data=a_doc(table, TOP + ["\uf0b7 Bring a pen"]), call=grid_reader(ABOUT, seen=seen)); sent = "".join(x[0] for x in seen); assert "???" in sent and "cid" not in sent and not re.search("[\ue000-\uf8ff]", sent), sent
    env, talk = list_talk(); seen = []; pasted(talk, env, ENG + "\nAsk (cid:55)(cid:68)(cid:81)", call=a_reader(seen=seen)); assert "Ask ???" in seen[0][0], seen

@t
def a_row_for_another_room_is_only_counted():
    env, talk = list_talk(); rooms = [ENG] * 4 + [SCI] * 2 + [ENG.replace("08:00", "10:00"), SCI.replace("60", "75")]
    last = pasted(talk, env, "\n".join(rooms), call=a_reader()); same(last["text"], "2 papers are in. 2 lines were not put in.")
    line = next(l for l in reversed(talk.lines) if l["kind"] == "unused"); same(line["text"], "Not used (2 lines)")
    same([(u["line"], u["why"]) for u in line["left"]], [(7, "Row 7 repeats row 1."), (8, "Row 8 repeats row 5."), (None, "")])        # at another time, or of another length: shown
    same((line["left"][-1]["text"], line["left"][-1]["open"]), ("4 more rows say a paper again that is already read, such as for another room or group.", False))
    assert "2 lines were not used" in talk.notes[-1], talk.notes[-1]
    env, talk = list_talk(); pasted(talk, env, "\n".join([ENG, ENG]), call=a_reader())
    line = next(l for l in talk.lines if l["kind"] == "unused"); same((line["kind"], line["text"], line["left"]), ("unused", "1 more row says a paper again that is already read, such as for another room or group.", []))

@t
def the_check_in_the_chat_writes_dates_as_the_page_does():
    env, talk = list_talk(); pasted(talk, env, ENG.replace("2026-10-06", "2026-10-10"), call=a_reader()); said_ = next(x for x in texts(talk, "sys") if x.startswith("The app's check says:"))
    assert "Sat 10 Oct" in said_ and "2026-" not in said_, said_

@t
def a_whole_document_starts_the_exam_and_fills_it():
    env, talk = doc_talk(); seen = []
    gave(talk, env, data=DE.a_pdf(*TOP, DOC), name="rough.pdf", call=grid_reader(ABOUT, [a_wish_of()], seen=seen))
    s = env.load(talk.exam); same((s["name"], s["kind"], s["levels"], s["start"], s["end"], s["times"]["report"], s["times"]["starts"]), ("Mid-Year 2026", "exam", ["Sec 3", "Sec 4"], "2026-10-05", "2026-10-09", "07:45", ["08:00", "10:30"]))
    same(look_at(talk, env), {("Sec 3", "English Language G3", "Paper 1"): (110, "2026-10-05", "08:00"), ("Sec 4", "Mathematics", "Paper 1"): (120, "2026-10-05", "08:00"), ("Sec 3", "Combined Science", ""): (90, "2026-10-06", "08:00"),
                              ("Sec 3", "Design & Technology (Lower)", ""): (60, "2026-10-07", "08:00"), ("Sec 4", "English", "Paper 1"): (110, "2026-10-07", "08:00")})
    same([x.split("\n")[0] for x in texts(talk, "did")], ["Started the exam Mid-Year 2026", "Changed the report time and breaks", "Set the usual start times: 08:00 and 10:30", "Put 5 papers in the draft: their words are the timetable's own"])
    same((len(seen), len(T._starts)), (1, 1)); assert all(l["undo"] for l in T.view(talk, env)["lines"] if l["kind"] == "did")
    same(asked(talk, "lengths")["text"], "This paper has no length: 1. Sec 4 Literature. How long is it?")
    same(asked(talk, "dates")["text"], "The document has dates for 6 of the 6 papers. Are those settled, or may they move?"); same(asked(talk, "dates")["buttons"], ["They are settled", "They may move"])
    DA.give_lengths(talk, env, [dict(number=1, minutes=75)]); same(look_at(talk, env)["Sec 4", "Literature", ""], (75, "2026-10-06", "10:30"))      # the wish waited for its paper
    same([(w["kind"], w["who"]["subject"], w["weekdays"]) for w in env.load(talk.exam)["wishes"]], [("days", "Literature", [4])])
    assert "No Literature on Friday." in texts(talk, "did")[-1] and "Literature: not on a Friday" in texts(talk, "did")[-1], texts(talk, "did")
    step = next(l for l in talk.lines if l["text"].startswith("Put 5 papers")); T.undo(talk, env, step["step"]); same(list(look_at(talk, env)), [("Sec 4", "Literature", "")])

@t
def a_level_written_once_at_the_top_holds_for_every_row():
    table = [["Date", "Start", "Subject", "Paper"]] + [["%d Oct" % (5 + i // 20), "8.00", "English Language G3", "Paper %d" % (i + 1)] for i in range(60)]
    def call(text, facts_):                                    # a reader that gives a level only where its piece has the words
        lv = "Sec 3" if "SECONDARY 3" in text and not forget else ""
        return dict(rows=[dict(line=int(n), level=lv, subject="English Language G3", paper="Paper %s" % k, minutes=60, date="2026-10-%02d" % int(d), start="08:00", end=None, all=False, subjects=[])
                          for n, d, k in re.findall(r"(?m)^(\d+): (\d+) Oct .*Paper (\d+)$", text)], about=dict(ABOUT, levels=["Sec 3"]) if re.search(r"(?m)^1: ", text) else {}, wishes=[])
    for forget in (False, True):                               # and one that gives none: the document names one level, so the app knows it
        env, talk = doc_talk(); gave(talk, env, data=a_doc(table, ["EXAMINATION TIMETABLE FOR SECONDARY 3, Mid-Year 2026"]), call=call); same(len(look_at(talk, env)), 60)
    env, talk = doc_talk(); answer(talk, env, "Start", reply(use("t1", "start_exam", dict(START_IN, levels=["Sec 3"])))  , reply(say("ok")))
    gave(talk, env, data=a_doc(table, ["EXAMINATION TIMETABLE FOR SECONDARY 3, Mid-Year 2026", "Secondary Four is the same"]), call=call); same(look_at(talk, env), {})      # an exam of one level, a document that speaks of two
    env, talk = doc_talk(); gave(talk, env, data=a_doc(table, ["EXAMINATION TIMETABLE FOR SECONDARY 3, Mid-Year 2026", "Sec 4 is at camp"]), call=call)
    same(look_at(talk, env), {}); assert [u["text"] for u in not_used(talk)][0].endswith("has no level."), not_used(talk)[:2]      # two levels named: never guessed

@t
def a_document_without_its_last_day_waits_and_goes_in_when_it_is_said():
    env, talk = doc_talk(); about = dict(ABOUT, end="", levels=[])
    last = gave(talk, env, call=grid_reader(about, [a_wish_of()])); same((talk.exam, env.all_saved()), (None, []))
    same((last["kind"], last["text"]), ("sys", "To start, the app still needs the levels and the last day. Type them here.")); assert talk.held
    note = talk.notes[-1]; assert all(x in note for x in ("Mid-Year 2026", "2026-10-05", "the levels and the last day", "2026-10-07", "6 papers", "start_exam")) and "Literature on Friday" not in note, note
    call = answer(talk, env, "Sec 3 and Sec 4, till 9 Oct", reply(use("t1", "start_exam", dict(kind="exam", name="Mid-Year 2026", levels=["Sec 3", "Sec 4"], classes=[], start="2026-10-05", end="2026-10-09"))), reply(say("ok")))
    same((len(look_at(talk, env)), talk.held), (5, None)); got = json.loads(results(call.sent[-1])["t1"]); assert "5 papers" in got["document"] and "no length" in got["document"], got
    assert asked(talk, "dates") and asked(talk, "lengths"); same(len(T._starts), 2)
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(dict(ABOUT, end="2026-10-01")))                  # dates the app will not take: it asks too
    same(talk.exam, None); assert talk.held and "last day" in talk.lines[-1]["text"], talk.lines[-1]
    gave(talk, env, call=grid_reader(ABOUT)); assert talk.exam and talk.held is None                         # a whole one takes its place
    assert any("document before" in x for x in texts(talk, "sys")), texts(talk, "sys")

MIXED = [["Date", "Sec 3", "Sec 4"], ["Mon 5 Oct", "Maths Paper 1\n8.00 - 9.00", "English Paper 1\n10.30 - 11.30"], ["Tue 6 Oct", "Combined Science", "Literature\n8.00 - 9.00"], ["Wed 7 Oct", ("Hall is closed in the morning", 2, 1), None]]
def mixed_talk():
    """an exam with Sec 4 English fixed at 08:00 on 6 October; then a document: words to confirm, a fixed time that differs, no length"""
    env, talk = list_talk(); pasted(talk, env, "Sec 4, English, Paper 1, 60, 2026-10-06, 08:00", call=a_reader()); return env, talk

@t
def the_questions_come_in_their_order_and_typing_is_never_blocked():
    env, talk = mixed_talk(); n = len(talk.lines); gave(talk, env, data=a_doc(MIXED, []), call=grid_reader(meant=BOTH))
    lines = talk.lines[n:]; same([l["q"] for l in lines if l.get("q")], ["words", "change", "lengths", "dates"]); same(lines[-1]["kind"], "unused")
    w, c, l, d = (asked(talk, q) for q in ("words", "change", "lengths", "dates")); same(len({x["ask"] for x in (w, c, l, d)}), 4)
    same((w["table"]["head"], w["table"]["rows"]), (["As written", "Read as", "Date", "Start"], [["Sec 3 Maths Paper 1", "Mathematics G2, Mathematics G3", "Mon 5 Oct", "08:00"]]))
    same((c["table"], c["buttons"]), (dict(head=["Paper", "In the exam", "In the document"], rows=[["Sec 4 English Paper 1", "08:00 on Tue 6 Oct", "10:30 on Mon 5 Oct"]]), ["Yes, change them", "Leave them"]))
    same((l["text"], l["buttons"]), ("This paper has no length: 1. Sec 3 Combined Science. How long is it?", [])); same(d["text"], "The document has dates for 5 of the 5 papers. Are those settled, or may they move?")
    same((T.view(talk, env)["can"]["say"], T.view(talk, env)["can"]["list"]), (True, False)); raises(Refused, lambda: T.paste(talk, env, text=SCI, call=no_reader), T.WAIT_LIST)
    press(talk, env, "words", "no"); raises(Refused, lambda: T.paste(talk, env, text=SCI, call=no_reader), T.WAIT_CHANGE); same(T.view(talk, env)["can"]["why"], T.WAIT_CHANGE)
    press(talk, env, "change", "no"); same(look_at(talk, env)["Sec 4", "English", "Paper 1"], (60, "2026-10-06", "08:00"))
    same(T.view(talk, env)["can"], dict(say=True, list=True, stop=False, why="")); pasted(talk, env, LIT.replace("60", "70"), call=a_reader())          # the other two never block
    for bad in (("words", "yes"), ("x", "yes")): raises(Refused, lambda: T.answer_ask(talk, env, w["ask"] if bad[0] == "words" else "x", bad[1]), T.NOT_WAITING)
    raises(Refused, lambda: T.answer_ask(talk, env, asked(talk, "lengths")["ask"], "yes"), T.NOT_WAITING)

@t
def no_answer_counts_as_settled():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT)); s = env.load(talk.exam); same((s["suggested"], "rough" in s), ([], False)); before = look_at(talk, env)
    from exams import drafting as D; got = D.draft(s, env.pub(), env.cal(), env.settings()); same(got["times"], {})
    press(talk, env, "dates", "yes"); same(look_at(talk, env), before); same((asked(talk, "dates"), env.load(talk.exam)["suggested"]), (None, [])); assert "settled" in talk.notes[-1]

@t
def may_move_said_first_holds_for_what_goes_in_later():
    env, talk = mixed_talk(); gave(talk, env, data=a_doc(MIXED, []), call=grid_reader(meant=BOTH)); press(talk, env, "dates", "no")
    s = env.load(talk.exam); lit = by_subject(s, "Literature"); same((s["suggested"], s["rough"]), ([lit["id"]], {lit["id"]: dict(date="2026-10-06", start="08:00")})); same(texts(talk, "did")[-1], "1 paper may move")
    had = len(env.history); press(talk, env, "words", "yes"); press(talk, env, "change", "yes"); DA.give_lengths(talk, env, [dict(number=1, minutes=50)]); same(len(env.history), had + 3)       # each one step
    s = env.load(talk.exam); ids = {p["subject"]: p["id"] for p in s["papers"]}; same(set(s["suggested"]), {ids[x] for x in ("Literature", "Mathematics G2", "Mathematics G3", "English")})
    same(s["rough"][ids["English"]], dict(date="2026-10-05", start="10:30")); same(s["rough"][ids["Combined Science"]], dict(date="2026-10-06", start=None)); same(look_at(talk, env)["Sec 3", "Combined Science", ""], (50, None, None))
    env, talk = mixed_talk(); gave(talk, env, data=a_doc(MIXED, []), call=grid_reader(meant=BOTH)); env.by_hand(talk.exam, edit=lambda s: by_subject(s, "Literature").update(date="2026-10-08"))
    press(talk, env, "dates", "no"); same(look_at(talk, env)["Sec 4", "Literature", ""][1], "2026-10-08"); same(env.load(talk.exam)["suggested"], []); assert "changed since" in texts(talk, "sys")[-1], texts(talk, "sys")[-1]

@t
def papers_without_a_length_wait_and_go_in_when_it_is_given():
    grid = [["Date", "Sec 3", "Sec 4"], ["Mon 5 Oct", "Maths Paper 1\n8.00", "English Paper 1\n8.00"], ["Tue 6 Oct", "Combined Science\n8.00", "Literature\n8.00"]]
    env, talk = list_talk(); gave(talk, env, data=a_doc(grid, []), call=grid_reader(meant=BOTH)); same(look_at(talk, env), {})
    same(asked(talk, "lengths")["text"], "These 4 papers have no length:\n1. Sec 3 Maths Paper 1\n2. Sec 4 English Paper 1\n3. Sec 3 Combined Science\n4. Sec 4 Literature\nHow long is each?")
    for bad in ([], [dict(number=9, minutes=60)], [dict(number=1, minutes=0)], [dict(number=1)], "x", [dict(number=True, minutes=60)], [dict(number=2, minutes=60), dict(number=9, minutes=60)]): raises(Refused, lambda: DA.give_lengths(talk, env, bad))
    same(look_at(talk, env), {}); DA.give_lengths(talk, env, [dict(number=1, minutes=60), dict(number=2, minutes=110)]); same(look_at(talk, env), {("Sec 4", "English", "Paper 1"): (110, "2026-10-05", "08:00")})      # 1 has its length, and still needs its yes
    same(asked(talk, "lengths")["text"], "These 2 papers have no length:\n3. Sec 3 Combined Science\n4. Sec 4 Literature\nHow long is each?"); same(len([l for l in talk.lines if l.get("q") == "lengths" and l["ask"]]), 1)
    press(talk, env, "words", "yes"); same(look_at(talk, env)["Sec 3", "Mathematics G2", "Paper 1"], (60, "2026-10-05", "08:00"))
    last = pasted(talk, env, "Sec 3, Combined Science, , 75\nSec 4, English, Paper 2, x", call=a_reader()); same(look_at(talk, env)["Sec 3", "Combined Science", ""], (75, "2026-10-06", "08:00"))     # a list of lengths: the date the document gave
    same(asked(talk, "lengths")["text"], "These 2 papers have no length:\n4. Sec 4 Literature\n5. Sec 4 English Paper 2\nHow long is each?"); assert asked(talk, "dates"), "the document's own question stays"
    DA.give_lengths(talk, env, [dict(number=4, minutes=45), dict(number=5, minutes=50)]); same((asked(talk, "lengths"), look_at(talk, env)["Sec 4", "Literature", ""]), (None, (45, "2026-10-06", "08:00")))
    env, talk = list_talk(); gave(talk, env, data=a_doc(grid, []), call=grid_reader(meant=BOTH)); press(talk, env, "words", "no"); assert "Maths" not in asked(talk, "lengths")["text"]

@t
def every_line_is_in_the_exam_in_a_question_or_not_used():
    rnd = random.Random(5); subjects = {"Sec 3": ["English Language G3", "Maths", "Combined Science", "Underwater Basket", "Design & Technology (Lower)"], "Sec 4": ["English", "Mathematics", "Literature", "Alchemy"]}; kinds_ = set()
    for n in range(50):
        def cell(lv):
            if rnd.random() < .25: return rnd.choice(("", "", "Hall closed", "No papers"))
            return "%s Paper %d%s" % (rnd.choice(subjects[lv]), rnd.randint(1, 3), rnd.choice(("", "\n8.00", "\n8.00 - 9.30", "\n10.30 - 11.00")))
        days = rnd.sample(range(5, 10), rnd.randint(2, 5)); table = [["Date", "Sec 3", "Sec 4"]] + [["%s %d Oct" % (_dt.date(2026, 10, d).strftime("%a"), d), cell("Sec 3"), cell("Sec 4")] for d in sorted(days)]
        if rnd.random() < .5: table.append([("Mon 5 Oct\nTue 6 Oct", 1, 1), "Art Paper 1", ""])
        env, talk = mixed_talk() if n % 2 else list_talk(); at = len(talk.lines); lines = DG.lines(LR.blocks_of("x.docx", a_doc(table, ["Draft", "Ask the HOD"])), ["Sec 3", "Sec 4"]); seen = []
        gave(talk, env, data=a_doc(table, ["Draft", "Ask the HOD"]), call=grid_reader(meant=BOTH, seen=seen)); new = talk.lines[at:]
        read = {r["line"]: r for x in seen for r in grid_reader(meant=BOTH)(*x)["rows"]}; left = next((l["left"] for l in new if l["kind"] == "unused"), [])
        unused = [u["line"] for u in left]; same(sorted(set(unused)), sorted(unused)); table_of = lambda q: [r[0] for l in new if l.get("q") == q and l["table"] for r in l["table"]["rows"]]
        waits_ = re.findall(r"(?m)^\d+\. (.*)$", next((l["text"] for l in new if l.get("q") == "lengths"), "").replace(": 1. ", ":\n1. ").replace(". How long is it?", "\n"))
        for x in lines:
            r = read.get(x["n"]); label = r and " ".join(y for y in (r["level"], r["subject"], r["paper"]) if y); inside = bool(r) and (r["level"], r["subject"], r["paper"]) in look_at(talk, env)
            where = [k for k, yes in (("in", inside), ("words", label in table_of("words")), ("length", label in waits_), ("unused", x["n"] in unused)) if yes]; kinds_.update(where)
            twins = [y for y in read.values() if r and (y["level"], y["subject"], y["paper"]) == (r["level"], r["subject"], r["paper"])]
            if len(twins) > 1 and r is not min(twins, key=lambda y: y["line"]): assert x["n"] in unused, (n, x); continue
            assert where and (len(where) == 1 or set(where) == {"words", "length"}), (n, x, where)
        for u in left: same(u["text"], next(x["text"] for x in lines if x["n"] == u["line"]))
    same(kinds_, {"in", "words", "length", "unused"})

@t
def what_was_not_used_never_reaches_the_ai_or_the_log():
    env, talk = doc_talk(); h = logged(); h2 = Logged(); logging.getLogger("plan_read").addHandler(h2)
    table = DOC + [["Thu 8 Oct", "Underwater Basket Paper 1\n8.00 - 9.00", ""], ["Mon 12 Oct\nTue 13 Oct", "Secret plan", ""]]
    last = gave(talk, env, data=a_doc(table, TOP + ["Ask the kitchen about the secret cake"]), call=grid_reader(ABOUT, [a_wish_of(), a_wish_of(line=4, words="Ask the kitchen about the secret cake", kind="other")]))
    same((last["kind"], last["text"]), ("unused", "Not used (1 line)")) if len(last["left"]) == 1 else same(last["text"], "Not used (%d lines)" % len(last["left"]))
    first = last["left"][0]; assert first["open"] and "Underwater Basket" in first["text"] and "has no subject called" in first["why"], last["left"]; same([u["open"] for u in last["left"]], sorted([u["open"] for u in last["left"]], reverse=True))
    assert any("secret cake" in x and x.endswith("The app cannot keep to that by itself. You can move those papers by hand.") for x in texts(talk, "sys")), texts(talk, "sys")
    call = answer(talk, env, "ok", reply(say("ok"))); sent = json.dumps(call.sent[0]["messages"]); n = len(last["left"])
    for word in ("Underwater", "Secret plan", "secret cake"): assert word not in sent and all(word not in l for l in h.lines + h2.lines), word
    assert "%d line" % n in sent and "not used" in sent, sent; same(len(h2.lines), 1); assert re.search(r"\d+ lines? in \d+\.\d s", h2.lines[0]), h2.lines
    same(h.lines, []); logging.getLogger("plan").removeHandler(h); logging.getLogger("plan_read").removeHandler(h2)

@t
def a_second_document_changes_suggested_times_and_asks_about_fixed_ones():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT)); env.by_hand(talk.exam, edit=lambda s: s.update(suggested=[by_subject(s, "Combined Science")["id"]]))
    newer = [DOC[0], ["Mon 5 Oct", "Combined Science\n10.30 - 12.00", "Mathematics Paper 1\n8.00 - 10.15"], ["Thu 8 Oct", "English Language G3 Paper 1\n8.00 - 9.50", "Mathematics Paper 2\n8.00 - 9.00"]]
    gave(talk, env, data=a_doc(newer, []), call=grid_reader()); now = look_at(talk, env)
    same([now[k] for k in (("Sec 3", "Combined Science", ""), ("Sec 4", "Mathematics", "Paper 1"), ("Sec 4", "Mathematics", "Paper 2"), ("Sec 3", "English Language G3", "Paper 1"))], [(90, "2026-10-05", "10:30"), (135, "2026-10-05", "08:00"), (60, "2026-10-08", "08:00"), (110, "2026-10-05", "08:00")])
    same(asked(talk, "change")["table"]["rows"], [["Sec 3 English Language G3 Paper 1", "08:00 on Mon 5 Oct", "08:00 on Thu 8 Oct"]]); same(len([l for l in talk.lines if l.get("q") == "dates" and l["ask"]]), 1)
    press(talk, env, "change", "yes"); same(look_at(talk, env)["Sec 3", "English Language G3", "Paper 1"], (110, "2026-10-08", "08:00")); same(texts(talk, "did")[-1], "Changed the time of 1 paper, as in the document")
    gave(talk, env, data=a_doc(DOC, []), call=grid_reader()); env.by_hand(talk.exam, edit=lambda s: by_subject(s, "English Language G3").update(start="10:30"))                # changed while the table waits
    press(talk, env, "change", "yes"); same(look_at(talk, env)["Sec 3", "English Language G3", "Paper 1"][1:], ("2026-10-08", "10:30")); assert "Changed since you were asked" in texts(talk, "sys")[-1], texts(talk, "sys")

@t
def taking_back_the_start_of_the_exam_ends_its_questions():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT, [a_wish_of()])); ids = [l["ask"] for l in talk.lines if l.get("ask")]; assert ids
    T.undo(talk, env, next(l["step"] for l in talk.lines if l["text"].startswith("Started the exam"))); same((talk.exam, talk.asks, talk.wait, talk.change, talk.wishes), (None, {}, [], [], []))
    assert not [l for l in T.view(talk, env)["lines"] if l["buttons"]]; raises(Refused, lambda: T.answer_ask(talk, env, ids[0], "yes"), T.NOT_WAITING)
    gave(talk, env, call=grid_reader(ABOUT)); same(len(look_at(talk, env)), 5)

@t
def a_paper_the_exam_has_with_its_length_is_not_asked_for_one():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT)); s = env.load(talk.exam); env.by_hand(talk.exam, edit=lambda s: s.update(suggested=[p["id"] for p in s["papers"]]))
    newer = [DOC[0], ["Thu 8 Oct", "Combined Science\n10.30", "Mathematics Paper 1"], ["Fri 9 Oct", "", "English Paper 2\n8.00 - 9.00"]]; gave(talk, env, data=a_doc(newer, []), call=grid_reader()); now = look_at(talk, env)
    same((now["Sec 3", "Combined Science", ""], now["Sec 4", "Mathematics", "Paper 1"]), ((90, "2026-10-08", "10:30"), (120, "2026-10-08", None))); assert "Literature" in asked(talk, "lengths")["text"] and "Science" not in asked(talk, "lengths")["text"]

LONG_DOC = [["Date", "Sec 3", "Sec 4"]] + [["%s %d Oct" % (_dt.date(2026, 10, 5 + d % 5).strftime("%a"), 5 + d % 5), "Combined Science Paper %d\n8.00 - 9.00" % d, "Literature Paper %d\n8.00 - 9.00" % d] for d in range(1, 100)]
@t
def one_piece_that_fails_or_a_stop_puts_in_nothing():
    env, talk = list_talk(); before = env.load(talk.exam); had, hour = threading.active_count(), len(T._starts); now_, most, lock = [0], [0], threading.Lock()
    def busy():
        with lock: now_[0] += 1; most[0] = max(most[0], now_[0])
        time.sleep(.05)
        with lock: now_[0] -= 1
    seen = []; gave(talk, env, data=a_doc(LONG_DOC, []), call=grid_reader(seen=seen, hook=busy)); same((len(seen), most[0], len(T._starts)), (5, 3, hour + 1)); same(len(look_at(talk, env)), 198)
    env, talk = list_talk(); before = env.load(talk.exam); calls = []
    def one_fails():
        with lock: calls.append(1); n = len(calls)
        if n == 2: raise RuntimeError("Secret")
        time.sleep(.3)
    gave(talk, env, data=a_doc(LONG_DOC, []), call=grid_reader(hook=one_fails)); same((texts(talk, "sys")[-1], env.load(talk.exam)), ("The document could not be read just now. Try again, or put the papers in on the exam page.", before)); assert len(calls) < 5, calls
    inside, go, ins = threading.Semaphore(0), threading.Event(), []
    def holds(): ins.append(1); inside.release(); assert go.wait(WAIT)
    T.paste(talk, env, filename="rough.docx", data=a_doc(LONG_DOC, []), call=grid_reader(hook=holds))
    for _ in range(3): assert inside.acquire(timeout=WAIT)
    same(T.view(talk, env)["progress"], "Reading the document: 0 of 198 lines"); T.stop(talk); go.set(); ended(talk)
    same((texts(talk, "sys")[-1], env.load(talk.exam), len(ins)), ("Stopped. Nothing of the document was put in.", before, 3)); assert threading.active_count() <= had + 1, threading.enumerate()

@t
def dates_without_a_year():
    table = [["Date", "Sec 3", "Sec 4"], ["Tue 5 Jan", "Combined Science\n8.00 - 9.00", "Literature\n8.00 - 9.00"], ["Wed 6 Jan", "Art\n8.00 - 9.00", "English\n8.00 - 9.00"]]
    def year(today, table, top=()):
        env, talk = doc_talk(today=today); seen = []; gave(talk, env, data=a_doc(table, top), call=grid_reader(seen=seen)); return seen[0][1]["year"]
    same(year(_dt.date(2026, 12, 31), table), 2027); same(year(_dt.date(2026, 9, 1), DOC), 2026); same(year(_dt.date(2026, 10, 7), DOC), 2026); same(year(_dt.date(2026, 10, 8), DOC), 2027)
    same(year(_dt.date(2026, 9, 1), DOC, ["Mid-Year Examination 2027"]), 2027); same(year(_dt.date(2026, 9, 1), [["a", "b"], ["c", "1"]]), 2026)
    env, talk = list_talk(); seen = []; gave(talk, env, data=a_doc(table, []), call=grid_reader(seen=seen)); same(seen[0][1]["year"], 2026)

@t
def a_right_that_ends_while_reading_sends_nothing_more():
    env, talk = list_talk(); before = env.load(talk.exam); calls, gate = [], threading.Barrier(3)
    def ends():
        calls.append(1)
        if len(calls) <= 3: gate.wait(WAIT)
        env.right = False
    gave(talk, env, data=a_doc(LONG_DOC, []), call=grid_reader(hook=ends)); same((texts(talk, "sys")[-1], len(calls)), (OPEN, 3)); env.right = True; same(env.load(talk.exam), before)

@t
def what_cannot_be_opened_says_why_and_costs_nothing():
    env, talk = doc_talk(); gave(talk, env, data=DE.a_scan(), name="scan.pdf", call=no_reader); same((texts(talk, "sys")[-1], len(T._starts)), ("This PDF is a scan, so the app cannot read it. Save it as a PDF from Word or Excel, or paste the text.", 0))
    for name, data, why in (("x.pdf", b"no pdf", BAD_FILE), ("x.pdf", b"%PDF-" + b"x" * (5 * 1024 * 1024), "Give a PDF of at most 20 pages and 5 MB."), ("x.png", b"", BAD_FILE)): raises(Refused, lambda: T.paste(talk, env, filename=name, data=data, call=no_reader), why)
    pages = DE.a_scan(words_on=(1,), pages=2); gave(talk, env, data=pages, name="two.pdf", call=lambda t_, f: dict(rows=[])); assert "Page 2 is a picture, so the app did not read it." in texts(talk, "sys"), texts(talk, "sys")

@t
def a_document_in_the_apps_own_layout_waits_for_the_exam_too():
    env, talk = doc_talk(); data = P.paper_list_xlsx(dict(levels=["Sec 3"], papers=[a_paper("Sec 3", "Mathematics G3", 90, "2026-10-06", "08:00", "groups", "")]))
    gave(talk, env, data=data, name="papers.xlsx", call=no_reader); same(len(T._starts), 0); assert texts(talk, "sys")[-1].startswith("To start, the app still needs") and talk.held
    answer(talk, env, "x", reply(use("t1", "start_exam", START_IN)), reply(say("ok"))); same(look_at(talk, env), {("Sec 3", "Mathematics G3", "Paper 1"): (90, "2026-10-06", "08:00")})

@t
def a_route_answers_every_question():
    fresh(); no_schedules(); w_records(); table = a_doc(MIXED, [])
    with w_server(), ai_on(Script(reply(use("t1", "start_exam", START_IN)), reply(say("ok"))), grid_reader(meant=dict(Maths=["Mathematics"]))):
            c = w_person(UNA); id = answered(c.post("/api/plan/talks", json={}), 200)["id"]; answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan it")), 200); w_done(c, id)
            answered(c.post(f"/api/plan/talks/{id}/list", data=dict(file=(io.BytesIO(table), "rough.docx"))), 200); v = w_done(c, id); asks = {l["q"]: l["ask"] for l in v["lines"] if l.get("ask")}; same(set(asks), {"words", "lengths", "dates"})
            url = lambda q: f"/api/plan/talks/{id}/ask/{asks[q]}"
            for bad in ({}, dict(answer="maybe"), dict(answer=True), []): same(c.post(url("words"), json=bad).status_code, 400)
            v = answered(c.post(url("dates"), json=dict(answer="no")), 200); assert any(l["text"].endswith("may move") for l in v["lines"] if l["kind"] == "did"), v["lines"]
            v = answered(c.post(f"/api/plan/talks/{id}/list/{asks['words']}", json=dict(yes=True)), 200); assert any("as read above" in l["text"] for l in v["lines"])      # the way of a page from before
            same(answered(c.post(url("words"), json=dict(answer="yes")), 400), {"error": T.NOT_WAITING}); same(c.post("/api/plan/talks/nope/ask/x", json=dict(answer="yes")).status_code, 410)

def rows_reader(*rows):
    """a scripted reader that gives these rows for the one piece"""
    return lambda text, facts_: dict(rows=[dict(dict(level="Sec 3", paper="Paper 1", minutes=60, date=None, start=None, end=None, all=False, subjects=[]), **r) for r in rows])

@t
def a_list_line_of_two_papers_shows_each_and_puts_each_in_at_its_own_time():
    env, talk = list_talk()
    reader = rows_reader(dict(line=1, subject="Maths", paper="Paper 1", date="2026-10-06", start="08:00", subjects=BOTH["Maths"]),
                         dict(line=1, subject="Maths", paper="Paper 2", minutes=90, date="2026-10-08", start="10:30", subjects=BOTH["Maths"]),
                         dict(line=2, level="Sec 3", subject="Eng", date="2026-10-09", start="08:00", subjects=["English Language G3"]),
                         dict(line=2, level="Sec 4", subject="Eng", date="2026-10-09", start="09:00", subjects=["English"]))
    last = pasted(talk, env, "Sec 3 Maths Paper 1 and 2\nSec 3/4 Eng", call=reader)
    same(last["text"], "2 lines need a yes.")
    same(last["table"]["rows"], [["Sec 3 Maths Paper 1", "Mathematics G2, Mathematics G3", "Tue 6 Oct", "08:00"],
                                 ["Sec 3 Maths Paper 2", "Mathematics G2, Mathematics G3", "Thu 8 Oct", "10:30"],
                                 ["Sec 3 Eng Paper 1", "English Language G3", "Fri 9 Oct", "08:00"],
                                 ["Sec 4 Eng Paper 1", "English", "Fri 9 Oct", "09:00"]])
    assert 'line 1 "Sec 3 Maths Paper 2" read as Mathematics G2, Mathematics G3' in talk.notes[-1] and 'line 2 "Sec 4 Eng Paper 1" read as English' in talk.notes[-1], talk.notes[-1]
    call = answer(talk, env, "Only G3", reply(use("t1", "correct_list", dict(line=1, subjects=["Mathematics G3"])),
                                              use("t2", "correct_list", dict(line=2, subjects=["English"]))), reply(say("ok")))
    r = results(call.sent[-1])
    same((r["t1"], r["t2"]), ("Line 1 is now read as Mathematics G3.", "Sec 3 has no subject called English."))
    same(list_lines(talk)[-1]["table"]["rows"], [["Sec 3 Maths Paper 1", "Mathematics G3", "Tue 6 Oct", "08:00"],
                                                 ["Sec 3 Maths Paper 2", "Mathematics G3", "Thu 8 Oct", "10:30"],
                                                 ["Sec 3 Eng Paper 1", "English Language G3", "Fri 9 Oct", "08:00"],
                                                 ["Sec 4 Eng Paper 1", "English", "Fri 9 Oct", "09:00"]])     # no paper of line 1 lost
    T.confirm_list(talk, env, last["list"], True)
    same(texts(talk, "did")[-1], "Put 4 papers in the draft, as read above")
    same(sorted((p["level"], p["subject"], p["paper"], p["minutes"], p["date"], p["start"], p["together"]) for p in env.load(talk.exam)["papers"]),
         [("Sec 3", "English Language G3", "Paper 1", 60, "2026-10-09", "08:00", ""), ("Sec 3", "Mathematics G3", "Paper 1", 60, "2026-10-06", "08:00", ""),
          ("Sec 3", "Mathematics G3", "Paper 2", 90, "2026-10-08", "10:30", ""), ("Sec 4", "English", "Paper 1", 60, "2026-10-09", "09:00", "")])

@t
def a_paper_the_list_changes_says_what_it_was():
    env, talk = list_talk()
    pasted(talk, env, ENG, call=a_reader())                                    # English Language G3 at 08:00 on 6 Oct, 90 min
    def loose(): env.by_hand(talk.exam, edit=lambda s: s.update(suggested=[p["id"] for p in s["papers"] if p["date"] and p["start"]]))      # a list moves only times that may move
    loose(); last = pasted(talk, env, "\n".join([ENG.replace("90, 2026-10-06, 08:00", "120, 2026-10-07, 10:00"), SCI, LIT]), call=a_reader())
    same(texts(talk, "did")[-1], "Put 3 papers in the draft: their words are the timetable's own")
    same(last["text"], "3 papers are in.")
    same([x for x in texts(talk, "sys") if x.startswith("Changed by the list")],
         ["Changed by the list:\nSec 3 English Language G3 Paper 1: was 08:00 on Tue 6 Oct, 90 min, now 10:00 on Wed 7 Oct, 120 min."])
    assert "Changed by the list: Sec 3 English Language G3 Paper 1: was 08:00 on Tue 6 Oct, 90 min, now 10:00 on Wed 7 Oct, 120 min." in talk.notes[-1], talk.notes[-1]
    lid = pasted(talk, env, MATHS, call=a_reader(BOTH))["list"]                # the yes says it too
    T.confirm_list(talk, env, lid, True)
    loose(); lid = pasted(talk, env, MATHS.replace("10:00", "11:00").replace("60", "45"), call=a_reader(BOTH))["list"]
    T.confirm_list(talk, env, lid, True)
    ch = [x for x in texts(talk, "sys") if x.startswith("Changed by the list")]
    same(len(ch), 2)                                                          # the first yes only added: nothing said
    assert "Sec 3 Mathematics G2 Paper 1: was 10:00 on Wed 7 Oct, 60 min, now 11:00 on Wed 7 Oct, 45 min." in ch[-1], ch[-1]
    assert "Changed by the list:" in talk.notes[-1], talk.notes[-1]
    many = [f"Sec 3, Mathematics G{g}, Paper {i}, 60" for g in (2, 3) for i in range(1, 4)]
    pasted(talk, env, "\n".join(many), call=a_reader())
    loose(); pasted(talk, env, "\n".join(x + ", 2026-10-08, 08:00" for x in many), call=a_reader())
    got = [x for x in texts(talk, "sys") if x.startswith("Changed by the list")][-1].split("\n")
    same((len(got), got[1], got[-1]), (7, "Sec 3 Mathematics G2 Paper 1: was 11:00 on Wed 7 Oct, 60 min, now 08:00 on Thu 8 Oct, 60 min.", "and 1 more: see the Papers tab."))

@t
def a_file_in_the_apps_own_layout_is_never_refused_for_the_ais_limits():
    env, talk = list_talk()
    data = P.paper_list_xlsx(dict(levels=["Sec 3"], papers=[a_paper("Sec 3", "Mathematics G3", 90, "2026-10-06", "08:00", "groups", "")]))
    try:
        T._running[0] = T.LIMITS["at_once"]
        T._starts.extend([T._now()] * T.LIMITS["an_hour"]); hour = len(T._starts)
        raises(Refused, lambda: T.paste(talk, env, text=ENG, call=no_reader), T.BUSY)
        T.paste(talk, env, filename="papers.xlsx", data=data, call=no_reader)
        assert T.wait(talk, WAIT) and not talk.working
        same((T._running[0], len(T._starts)), (T.LIMITS["at_once"], hour))     # no slot taken, none given back
    finally:
        T._running[0] = 0; T._starts.clear()
    same(list_lines(talk)[-1]["text"], "1 paper is in.")

@t
def the_lines_are_the_persons_own_when_the_paste_starts_with_blank_lines():
    env, talk = list_talk()
    last = pasted(talk, env, "\n\n" + ENG + "\n\nSec 9, Art, Paper 1, 60, 2026-10-06, 08:00", call=a_reader())
    same(not_used(talk), [dict(line=5, text="Sec 9 is not a level of this exam.")])
    same(texts(talk, "me")[-1], "Pasted a list of 2 lines.")

@t
def a_fault_after_the_plain_papers_went_in_says_what_is_in():
    env, talk = list_talk()
    real = DA._summary
    def broken(*a): raise RuntimeError("Ms Secret Person")
    DA._summary = broken
    try: pasted(talk, env, "\n".join([ENG, MATHS]), call=a_reader(BOTH))
    finally: DA._summary = real
    same(texts(talk, "sys")[-1], "The rest of the list could not be finished. 1 paper is in; the other lines were not put in: give them again.")
    assert "went in at once" in talk.notes[-1] and "could not be finished" in talk.notes[-1], talk.notes
    same(papers_of(env, talk), [("Sec 3", "English Language G3", "Paper 1")]); same(talk.waiting, None)


@t
def a_chat_step_downloads_and_filters_in_the_history():
    fresh(); no_schedules(); w_records()
    import io, openpyxl
    call = Script(reply(use("u1", "start_exam", dict(START_IN))), reply(say("Done.")))
    with w_server(), ai_on(call):
        c = w_committee()
        id = answered(c.post("/api/plan/talks", json={}), 200)["id"]
        answered(c.post(f"/api/plan/talks/{id}/say", json=dict(text="Plan the mid-year exam")), 200)
        exam = w_done(c, id)["exam"]["id"]
        AS = "Timetable committee, with Plan with AI"
        for q in ("", "?where=Exams%20and%20events", "?who=Timetable"):
            r = c.get("/api/history/download" + q); same(r.status_code, 200)
            rows = [[x.value for x in row] for row in openpyxl.load_workbook(io.BytesIO(r.data)).active.iter_rows()]
            mine = [x for x in rows[1:] if x[2] == AS]
            assert mine and mine[0][3] == "shared code" and mine[0][4] == "Exams and events" and mine[0][5].startswith("Mid-Year 2027: "), (q, rows[:3])
        h = answered(c.get("/api/history?where=Exams%20and%20events"), 200)
        assert any(x.get("exam") == exam and x["as"] == AS for x in h["entries"]), h
    same(len(call.replies), 0)

# ---------------------------------------------------------------- the final fix wave
@t
def the_app_refuses_what_only_a_strict_schema_used_to_keep_out():
    no_schedules()
    env, st, _ = started(); two_papers(env, st)
    pid = a_pid(env, st, "English")
    st.words.append("english on 6 oct at 8am")
    cases = [                                       # for each tool that is not strict: a number as text, an extra key, a list for a text
        ("set_basics", dict(start=20261005), "Give a date such as 2026-10-05."),
        ("set_basics", dict(name="X", kind="test"), "kind is not a field here."),
        ("set_basics", dict(name=["Mid-Year"]), "Check the exam and try again."),
        ("set_days", dict(days=[dict(date="2026-10-06", levels=None, whole=False, start=800, end="10:20")]), "Give a time such as 08:00."),
        ("set_days", dict(days=[dict(date="2026-10-06", levels=None, whole=True, start=None, end=None, room="Hall")]), "room is not a field here."),
        ("set_days", dict(days=[dict(date="2026-10-06", levels=None, whole=True, start=None, end=None)], also=1), "also is not a field here."),
        ("set_days", dict(days=[dict(date=["2026-10-06"], levels=None, whole=True, start=None, end=None)]), "Give a date such as 2026-10-05."),
        ("set_days", dict(days=[dict(date="2026-10-06", levels=None, start="08:00", end="10:20")]), "whole is missing."),
        ("set_papers", dict(change=[dict(id=pid, minutes="75")]), "Give Sec 3 English Paper 1 a length in minutes."),
        ("set_papers", dict(add=[dict(level="Sec 3", subject="English", paper="Paper 2", minutes="60")]), "Give Sec 3 English Paper 2 a length in minutes."),
        ("set_papers", dict(change=[dict(id=pid, colour="red")]), "colour is not a field here."),
        ("set_papers", dict(change=[dict(id=pid, minutes=75)], keep=True), "keep is not a field here."),
        ("set_papers", dict(change=[dict(id=pid, paper=["Paper 2"])]), "Check the exam and try again."),
        ("set_papers", dict(add=[dict(level=["Sec 3"], subject="English", paper="Paper 2", minutes=60)]), "Check the exam and try again."),
        ("set_times", dict(items=[dict(id=pid, date=20261006, start="08:00")], said="english on 6 oct at 8am"), "Give a date such as 2026-10-05."),
        ("set_times", dict(items=[dict(id=pid, date="2026-10-06", start="08:00")], said="english on 6 oct at 8am", why="x"), "why is not a field here."),
        ("set_times", dict(items=[dict(id=pid, date="2026-10-06", start=["08:00"])], said="english on 6 oct at 8am"), "Give a time such as 08:00."),
        ("set_day_times", dict(min_break="20"), "Give a whole number of minutes between two papers."),
        ("set_day_times", dict(report="07:30", lunch="12:00"), "lunch is not a field here."),
        ("set_day_times", dict(report=["07:30"]), "Give a time such as 08:00."),
        ("set_choices", dict(home_rooms="true"), "home_rooms can be true or false."),
        ("set_choices", dict(order="name", rooms=2), "rooms is not a field here."),
        ("set_choices", dict(scripts=["the hall"]), "Check the exam and try again."),
        ("set_choices", dict(order=["name"]), "order can be class or name."),
    ]
    for tool, args, text in cases:
        unchanged(env, st, lambda: run(env, st, *AI.args_of(tool, args)), text)
    same(sorted({c[0] for c in cases}), sorted(n for n in AI.NAMES if n not in STRICT and n not in AI.CARDS))     # change_settings is no step: tests/test_cards.py has its odd input

@t
def a_list_row_changes_only_what_it_says_on_a_paper_already_in_the_draft():
    no_schedules()
    env, st, _ = started(); two_papers(env, st)                    # English: level; Mathematics: groups
    eng, maths = a_pid(env, st, "English"), a_pid(env, st, "Mathematics")
    st.words.append("english on 6 oct at 8am")
    run(env, st, "times", dict(items=[dict(id=eng, date="2026-10-06", start="08:00")]), said="english on 6 oct at 8am")
    env.by_hand(st.exam, edit=lambda s: s["papers"][0].update(together="Pair"))
    row = lambda **kw: dict(dict(level="Sec 3", subject="English", paper="Paper 1", minutes=100, date=None, start=None, who=None, together=""), **kw)
    paper = lambda pid: next(p for p in env.load(st.exam)["papers"] if p["id"] == pid)
    look = lambda pid: tuple(paper(pid)[k] for k in ("minutes", "date", "start", "together", "who"))
    run(env, st, "put_list", dict(papers=[row()]), said="")       # only a new length: the time, the Sits with and the level stay
    same(look(eng), (100, "2026-10-06", "08:00", "Pair", "level"))
    run(env, st, "put_list", dict(papers=[row(minutes=110, who="groups")]), said="")
    same(look(eng), (110, "2026-10-06", "08:00", "Pair", "level"))
    run(env, st, "put_list", dict(papers=[row(date="2026-10-07")]), said="")    # another date for a fixed paper: only the length
    same(look(eng), (100, "2026-10-06", "08:00", "Pair", "level"))
    run(env, st, "put_list", dict(papers=[row(date="2026-10-07", over=["2026-10-06", "08:00"])]), said="")    # a date and no start: the date, the start cleared
    same(look(eng), (100, "2026-10-07", None, "Pair", "level"))
    run(env, st, "put_list", dict(papers=[row(date="2026-10-08", start="10:00", together="Languages", over=["2026-10-07", None])]), said="")
    same(look(eng), (100, "2026-10-08", "10:00", "Languages", "level"))
    run(env, st, "put_list", dict(papers=[row(subject="Mathematics", minutes=60, who="level")]), said="")
    same(look(maths), (60, None, None, "", "level"))
    run(env, st, "put_list", dict(papers=[row(subject="Mathematics", paper="Paper 2", minutes=45)]), said="")
    new = next(p for p in env.load(st.exam)["papers"] if p["paper"] == "Paper 2")
    same((new["who"], new["students"], new["date"], new["together"]), ("groups", [], None, ""))
    env.by_hand(st.exam, edit=lambda s: s["papers"][0].update(who="students", students=["3A-01", "3A-02"]))
    for i, who in enumerate((None, "level", "groups", "students")):
        run(env, st, "put_list", dict(papers=[row(minutes=70 + i, who=who)]), said="")
        same((paper(eng)["who"], paper(eng)["students"], paper(eng)["minutes"]), ("students", ["3A-01", "3A-02"], 70 + i))

@t
def a_pasted_list_keeps_an_agreed_time_and_sits_with_and_says_what_changed():
    env, talk = list_talk()
    pasted(talk, env, ENG, call=a_reader())                       # English Language G3 at 08:00 on 6 Oct, 90 min
    env.by_hand(talk.exam, edit=lambda s: s["papers"][0].update(together="Languages"))
    pasted(talk, env, "Sec 3, English Language G3, Paper 1, 120", call=a_reader())
    p = env.load(talk.exam)["papers"][0]
    same((p["date"], p["start"], p["minutes"], p["together"], p["who"]), ("2026-10-06", "08:00", 120, "Languages", "groups"))
    same([x for x in texts(talk, "sys") if x.startswith("Changed by the list")][-1],
         "Changed by the list:\nSec 3 English Language G3 Paper 1: was 08:00 on Tue 6 Oct, 90 min, now 08:00 on Tue 6 Oct, 120 min.")
    pasted(talk, env, "\n".join(f"Sec 3, Mathematics G{g}, Paper 1, 60, 2026-10-07, 10:00" for g in (2, 3)), call=a_reader())
    lid = pasted(talk, env, MATHS, call=a_reader(BOTH))["list"]   # the line for both ties them: their Sits with changes
    T.confirm_list(talk, env, lid, True)
    ch = [x for x in texts(talk, "sys") if x.startswith("Changed by the list")][-1]
    same(ch.split("\n"), ["Changed by the list:", "Sec 3 Mathematics G2 Paper 1: sits with Sec 3 Maths Paper 1, was none.",
                          "Sec 3 Mathematics G3 Paper 1: sits with Sec 3 Maths Paper 1, was none."])
    assert "Changed by the list: Sec 3 Mathematics G2 Paper 1: sits with Sec 3 Maths Paper 1, was none." in talk.notes[-1], talk.notes[-1]
    lid = pasted(talk, env, MATHS.replace("Paper 1", "Paper 2").replace("60", "45"), call=a_reader(BOTH))["list"]
    T.confirm_list(talk, env, lid, True)
    env.by_hand(talk.exam, edit=lambda s: [p.update(together="Old") for p in s["papers"] if p["paper"] == "Paper 2"])
    lid = pasted(talk, env, MATHS.replace("Paper 1", "Paper 2").replace("60", "50"), call=a_reader(BOTH))["list"]
    T.confirm_list(talk, env, lid, True)
    ch = [x for x in texts(talk, "sys") if x.startswith("Changed by the list")][-1]
    assert "Sec 3 Mathematics G2 Paper 2: was 10:00 on Wed 7 Oct, 45 min, now 10:00 on Wed 7 Oct, 50 min; sits with Sec 3 Maths Paper 2, was Old." in ch, ch

@t
def the_ai_sees_the_whole_exam_of_200_papers_as_compact_json():
    fresh(); no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    ids = [f"p{i:03d}" for i in range(200)]
    env.by_hand(talk.exam, edit=lambda s: s["papers"].extend(
        dict(id=x, level="Sec 3", subject="English", paper=f"Paper {i + 1}", minutes=60, date="2026-10-06" if i < 3 else None,
             start=f"{8 + i:02d}:00" if i < 3 else None, who="level", students=[], together="Languages" if i % 7 == 0 else "")
        for i, x in enumerate(ids)))
    call = answer(talk, env, "Read it", reply(use("t2", "read_exam")), reply(say("ok")))
    got = results(call.sent[-1])["t2"]
    r = json.loads(got)                                                    # whole: never cut part-way
    same([p["id"] for p in r["exam"]["papers"]], ids)
    same([l["key"] for l in r["checklist"]], [l["key"] for l in facts.checklist(env.load(talk.exam), env.pub(), env.cal(), env.settings(), None)])
    assert "no_paper" in r["exam"] and "choices" in r["exam"]
    same(got, json.dumps(r, ensure_ascii=False, separators=(",", ":")))   # compact: no indent, no spaces after the marks
    assert len(got) > 30000, len(got)

@t
def a_poll_runs_the_checklist_only_when_something_it_reads_changed():
    fresh(); no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    real, calls = facts.checklist, []
    def counted(*a, **k):
        calls.append(1); return real(*a, **k)
    facts.checklist = counted
    try:
        first = T.view(talk, env)
        same(T.view(talk, env)["checklist"], first["checklist"]); same(len(calls), 1)   # nothing changed: the one it has
        answer(talk, env, "Rename it", reply(use("t2", "set_basics", dict(name="End-Year 2027"))), reply(say("ok")))
        n = len(calls)
        v = T.view(talk, env); same(len(calls), n + 1)                                 # the rev changed: a new one
        same(v["checklist"][0]["text"].split(",")[0], "End-Year 2027")
        T.view(talk, env); same(len(calls), n + 1)
        env.by_hand(talk.exam, name="By Hand 2027")                                    # a save on the exam page raises the rev too
        same(T.view(talk, env)["checklist"][0]["text"].split(",")[0], "By Hand 2027"); same(len(calls), n + 2)
        env._today = env._today + _dt.timedelta(days=1)                                # a new day
        T.view(talk, env); same(len(calls), n + 3)
        pub = copy.deepcopy(env._pub); pub["meta"]["published_at"] = "2026-09-02T08:00:00"; env._pub = pub    # published again
        T.view(talk, env); same(len(calls), n + 4)
        saved = dict(XSET.defaults(), saved_at="2026-09-02T09:00:00")                  # the exam settings saved
        env.settings = lambda: saved
        T.view(talk, env); same(len(calls), n + 5)
        T.view(talk, env); same(len(calls), n + 5)
    finally:
        facts.checklist = real

@t
def the_papers_line_says_how_many_papers_and_when_clashes_were_not_checked():
    pub = F.sample_pub(); x = xs()
    line = lambda s, p=pub: {l["key"]: l for l in facts.checklist(s, p, CAL, x, None)}["papers"]
    look = lambda s, p=pub: (line(s, p)["state"], line(s, p)["text"])
    two = [a_paper("Sec 3", "English", id="a", date="2026-10-05", start="08:00"), a_paper("Sec 3", "Maths", id="b", date="2026-10-05", start="10:00")]
    same(look(an_exam(two, pub)), ("done", "2 papers"))
    same(look(an_exam(two[:1], pub)), ("done", "1 paper"))
    same(look(an_exam([two[0], dict(two[1], start="08:30")], pub)), ("check", "2 papers, 1 to check"))
    bare = copy.deepcopy(pub); bare["model"]["students"] = []
    same(look(an_exam(two, bare), bare), ("check", "2 papers. Clashes not checked: no students yet."))
    same(look(an_exam(two[:1], bare), bare), ("check", "1 paper. Clashes not checked: no students yet."))
    same(look(an_exam([], pub)), ("todo", "No papers yet."))

@t
def a_stop_pressed_after_the_answer_was_whole_shows_the_answer():
    fresh(); no_schedules()
    env, talk = a_talk()
    def late(messages, stop): T.stop(talk)                         # Stop lands while the last reply comes back whole
    answer(talk, env, "Plan it", reply(say("Say its name and its dates.")), before=late)
    assert talk.halt.is_set()
    same(kinds(talk), ["me", "ai"]); same(texts(talk, "ai"), ["Say its name and its dates."])
    same(talk.messages[-1], dict(role="assistant", content=[say("Say its name and its dates.")]))   # what the AI said is what was shown
    answer(talk, env, "and now?", reply(say("Here again.")))
    same(texts(talk, "ai")[-1], "Here again.")

@t
def a_fault_after_the_save_never_hides_that_the_draft_changed():
    no_schedules()
    h = logged()
    env, st, _ = started(); two_papers(env, st)
    def broken(*a, **k): raise RuntimeError(SECRET)
    for name in ("parts_of", "_text"):
        real = getattr(ST, name); setattr(ST, name, broken)
        try:
            n = len(env.history)
            step = run(env, st, "day_times", dict(max_papers=3 if name == "parts_of" else 4), said="")
        finally:
            setattr(ST, name, real)
        same((step["text"], len(env.history), env.load(st.exam)["times"]["max_papers"]), ("Changed the exam", n + 1, 3 if name == "parts_of" else 4))
        same(st.last_rev, env.load(st.exam)["rev"])
        if name == "parts_of":                                           # without its parts the step cannot be taken back
            same((step["parts"], step["can_undo"]), ({}, False))
        else:
            same((set(step["parts"]), step["can_undo"]), ({"times"}, True))
            undo(env, step, st); same(env.load(st.exam)["times"]["max_papers"], 3)
    assert h.lines and all(SECRET not in l and "RuntimeError" in l for l in h.lines), h.lines
    logging.getLogger("plan").removeHandler(h)
    env, talk = list_talk()                                              # the list's "Changed by the list" line
    pasted(talk, env, ENG, call=a_reader())
    real = DP._changed; DP._changed = broken
    try:
        last = pasted(talk, env, ENG.replace("90", "120"), call=a_reader())
    finally:
        DP._changed = real
    same(last["text"], "1 paper is in."); same(env.load(talk.exam)["papers"][0]["minutes"], 120)
    assert not [x for x in texts(talk, "sys") if x.startswith("Changed by the list") or "could not" in x], texts(talk, "sys")
    lid = pasted(talk, env, MATHS, call=a_reader(BOTH))["list"]
    DP._changed = broken
    try:
        T.confirm_list(talk, env, lid, True)
    finally:
        DP._changed = real
    same(texts(talk, "did")[-1], "Put 2 papers in the draft, as read above"); same(talk.waiting, None)
    env, talk = a_talk()                                                 # in a talk: the step is told, and offers no Take it back
    real = ST.parts_of; ST.parts_of = broken
    try:
        answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN), use("t2", "set_day_times", dict(max_papers=3))), reply(say("ok")))
    finally:
        ST.parts_of = real
    did = [l for l in T.view(talk, env)["lines"] if l["kind"] == "did"]
    same([(l["text"], l["undo"]) for l in did], [("Started the exam Mid-Year 2027", True), ("Changed the exam", None)])

@t
def a_step_of_many_times_names_each_paper_and_its_time():
    no_schedules()
    env, st, _ = started()
    run(env, st, "papers", dict(add=[dict(level="Sec 3", subject="English", paper=f"Paper {i}", minutes=60) for i in range(1, 8)]), said="")
    ids = [p["id"] for p in env.load(st.exam)["papers"]]
    st.words.append("all of them on 6 oct")
    at = lambda n, start: dict(items=[dict(id=i, date="2026-10-06", start=start) for i in ids[:n]])
    step = run(env, st, "times", at(4, "08:00"), said="all of them on 6 oct")
    same(step["text"], "; ".join(f"Sec 3 English Paper {i} set for 08:00 on Tue 6 Oct" for i in range(1, 5)))
    step = run(env, st, "times", at(7, "10:00"), said="all of them on 6 oct")
    same(step["text"], "; ".join([f"Sec 3 English Paper {i} moved from 08:00 to 10:00 on Tue 6 Oct" for i in range(1, 5)]
                                 + ["Sec 3 English Paper 5 set for 10:00 on Tue 6 Oct", "and 2 more"]))

@t
def the_persons_words_are_matched_as_whole_words():
    st = Talk(); st.words = ["Put English on 6 Oct at 8am, please", "and Maths after"]
    for said in ("oct", "6 OCT  at 8am", "english on 6 oct", "on 6 Oct at", "8am,", "Maths after", "please"):
        assert ST._said_ok(st, said), said
    for said in ("eas", "lish on 6", "Oct at 8a", "6 Oct at 8am, please and", "Put Maths", "ase"):
        assert not ST._said_ok(st, said), said

@t
def a_time_offered_before_a_change_cannot_be_picked_after_it():
    no_schedules()
    env, st, _ = started(); two_papers(env, st)
    eng, maths = a_pid(env, st, "English"), a_pid(env, st, "Mathematics")
    offer = [dict(date="2026-10-07", start="09:00", why="x")]
    st.words.append("maths on 6 oct at 8am")
    for action, args in (("papers", dict(change=[dict(id=maths, minutes=75)])), ("days", dict(days=[dict(date="2026-10-06", whole=True)])),
                         ("times", dict(items=[dict(id=maths, date="2026-10-06", start="08:00")])),
                         ("put_list", dict(papers=[dict(level="Sec 3", subject="Mathematics", paper="Paper 1", minutes=80)]))):
        st.offered = {eng: list(offer)}
        run(env, st, action, args, said="maths on 6 oct at 8am")
        same(st.offered, {})
        unchanged(env, st, lambda: run(env, st, "suggested", dict(id=eng, date="2026-10-07", start="09:00"), said=""), "That time was not offered for this paper.")
    st.offered = {eng: list(offer)}
    step = run(env, st, "day_times", dict(report="07:45"), said="")             # not a change of papers, times or days: the offer stays
    same(st.offered, {eng: offer})
    undo(env, step, st); same(st.offered, {eng: offer})
    step = run(env, st, "papers", dict(change=[dict(id=maths, minutes=70)]), said="")
    st.offered = {eng: list(offer)}
    undo(env, step, st); same(st.offered, {})                                # taking such a step back changes them too

@t
def a_read_tool_checks_the_right_again():
    fresh(); no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    def ends(messages, stop): env.right = False                   # the right ends while the AI answers
    call = answer(talk, env, "Read it", reply(use("t2", "read_exam"), use("t3", "read_school"), use("t4", "read_checks"),
                                              use("t5", "offer_slots", dict(paper="x"))), reply(say("ok")), before=ends)
    same({k: v for k, v in results(call.sent[-1]).items() if k != "t1"}, dict(t2=OPEN, t3=OPEN, t4=OPEN, t5=OPEN))
    env.right = True

@t
def an_initial_with_a_dot_and_a_space_holds_the_titled_run():
    N = a_names("Mr Kumar S Raj", "Mr Tan S Lim", "Mr Lee S Wong", "Mr Ali Noor")
    kumar, lee = N.code("Mr Kumar S Raj"), N.code("Mr Lee S Wong")
    all_where(N, "Mr S. Kumar is away", f"{kumar} is away")
    all_where(N, "Mr S. Kumar, Mr S. Lee", f"{kumar}, {lee}")
    all_where(N, "Mr S Kumar and Mr S.Lee", f"{kumar} and {lee}")
    same(N.out("Mr S.  Kumar", "list").endswith("Kumar"), True)               # a dot and two spaces still stop it

@t
def a_stored_bracket_counts_only_when_it_closes_in_the_text():
    N = a_names("Ms Tan Wei Ling", "Ms Tan Wei Ling (Grace)", students=[("S1", "Grace Ho")])
    plain, grace = N.code("Ms Tan Wei Ling"), N.code("Ms Tan Wei Ling (Grace)")
    all_where(N, "Ms Tan Wei Ling (Grace Ho)", f"{plain} (a student)")
    all_where(N, "Ms Tan Wei Ling (Grace) is here", f"{grace} is here")
    all_where(N, "Ms Tan Wei Ling (Grace), Grace Ho", f"{grace}, a student")

@t
def the_practice_helper_says_the_apps_words_and_stops_at_a_refusal():
    def walk(text, results, earlier=()):
        """the stand-in's answer to text, the tools' results given in order -> (the tools it asked for, its last words)"""
        msgs, asked = list(earlier) + [dict(role="user", content=text)], []
        for r in list(results) + [None]:
            got = AI.mock_call(msgs)
            b = got["content"][0]
            if b["type"] == "text": return asked, b["text"]
            asked.append(b["name"])
            msgs += [dict(role="assistant", content=[b]), dict(role="user", content=[dict(type="tool_result", tool_use_id=b["id"], content=r)])]
        raise AssertionError("it never answered")
    nothing = json.dumps(dict(errors=[], warnings=[], unchecked=[], hidden=[]))
    same(walk("check", [nothing]), (["read_checks"], "The app's check found nothing to fix."))
    same(walk("check", [json.dumps(dict(errors=[dict(text="Two papers at once")], warnings=[], unchecked=[dict(text=facts.UNCHECKED)], hidden=[]))]),
         (["read_checks"], "The app's checks say: Two papers at once. Clashes not checked: no students yet."))
    started = [dict(role="user", content="Mid-Year 2027, Sec 3, 2026-10-05 to 2026-10-09"),
               dict(role="assistant", content=[dict(type="tool_use", id="m1", name="start_exam", input=dict(START, levels=["Sec 3"]))]),
               dict(role="user", content=[dict(type="tool_result", tool_use_id="m1", content='{"text":"Started the exam Mid-Year 2027"}')])]
    same(walk("whole days", [ST.PART_DAY], started), (["set_days"], ST.PART_DAY))                           # refused: its sentence, and no more
    same(walk("whole days", ['{"text":"Set 5 days","checks":{"unchecked":[{"text":"Clashes not checked: no students yet."}]}}'], started),
         (["set_days"], "Set 5 days. Clashes not checked: no students yet. " + AI.NEXT))
    same(walk("add Sec 3, Art, Paper 1, 60", ["Sec 3 has no subject called Art."], started), (["set_papers"], "Sec 3 has no subject called Art."))
    same(walk("Mid-Year 2027, Sec 3, 2026-10-05 to 2026-10-09", [ST.HAS_EXAM]), (["start_exam"], ST.HAS_EXAM))      # no question after a refused start
    same(walk("keep as last time", [ST.NO_LAST], started), (["keep_last"], ST.NO_LAST))

@t
def a_talk_opened_on_an_exam_says_what_it_carries_on_with():
    fresh(); no_schedules()
    env, first = a_talk()
    answer(first, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    talk = T.open("p1", env, first.exam)
    same([(l["kind"], l["text"]) for l in talk.lines], [("sys", "This talk carries on with Mid-Year 2027. Say what you want to do next.")])
    same([(l["kind"], l["text"]) for l in T.view(talk, env)["lines"]], [("sys", "This talk carries on with Mid-Year 2027. Say what you want to do next.")])
    same(T.open("p1", env).lines, [])                                          # a new talk on no exam: nothing said
    call = answer(talk, env, "Add a paper", reply(say("ok")))
    same(user_texts(call.sent[0])[0].startswith("[The app: This talk is on the exam Mid-Year 2027. Its status:"), True)   # the AI's note as before

# ---------------------------------------------------------------- N1: a day the chat sets is never saved as a whole day by mistake
@t
def a_day_needs_whole_day_or_part_said_and_a_whole_day_takes_no_times():
    no_schedules()
    env, st, _ = started()
    a_day = lambda **kw: dict(dict(date="2026-10-06", levels=None), **kw)
    for days, text in (([a_day(start="08:00", end="10:20")], "whole is missing."),                      # (a) no whole, with times
                       ([a_day()], "whole is missing."),                                                 # no whole, no times
                       ([a_day(whole=True, start="08:00", end="10:20")], ST.WHOLE_DAY_TIMES),            # (b) a whole day with times
                       ([a_day(whole=True, start="08:00")], ST.WHOLE_DAY_TIMES), ([a_day(whole=True, end="10:20")], ST.WHOLE_DAY_TIMES),
                       ([a_day(whole="yes")], "Check the exam and try again."),
                       ([a_day(whole=False, start="08:00")], ST.PART_DAY),
                       ([a_day(whole=True), a_day(date="2026-10-07", start="08:00", end="10:20")], "whole is missing.")):   # (e) none saved
        unchanged(env, st, lambda: run(env, st, "days", dict(days=days), said=""), text)
    same(ST.WHOLE_DAY_TIMES, "A whole day takes no start or end. Say it is part of a day, or leave the times out.")
    unchanged(env, st, lambda: run(env, st, *AI.args_of("set_days", dict(days=[a_day(whole=True, start="08:00", end="10:20")]))), ST.WHOLE_DAY_TIMES)
    unchanged(env, st, lambda: run(env, st, *AI.args_of("set_days", dict(days=[dict(date="2026-10-06", start="08:00", end="10:20")]))), "whole is missing.")
    whole = {"levels": None, "whole": True, "from": None, "to": None}
    run(env, st, "days", dict(days=[a_day(whole=True, start=None, end=None)]), said="")                  # (c) nulls
    same(env.load(st.exam)["days"]["2026-10-06"], whole)
    run(env, st, "days", dict(days=[a_day(date="2026-10-07", whole=True)]), said="")                       # (c) left out
    same(env.load(st.exam)["days"]["2026-10-07"], whole)
    run(env, st, *AI.args_of("set_days", dict(days=[a_day(date="2026-10-08", whole=True, start=None, end=None)])))
    same(env.load(st.exam)["days"]["2026-10-08"], whole)
    run(env, st, "days", dict(days=[a_day(date="2026-10-09", levels=["Sec 3"], whole=False, start="08:00", end="10:20")]), said="")   # (d)
    same(env.load(st.exam)["days"]["2026-10-09"], {"levels": ["Sec 3"], "whole": False, "from": "08:00", "to": "10:20"})

# ---------------------------------------------------------------- R1: when the AI's server refuses a request, the log says why
class _Refused(Exception):
    """a made-up stand-in for the provider's status error (no SDK)"""
    def __init__(self, status_code=None, body=None, message=None):
        super().__init__("the text of the fault")
        if status_code is not None: self.status_code = status_code
        if body is not None: self.body = body
        if message is not None: self.message = message

def _refusal(msg, kind="invalid_request_error", code=400):
    return _Refused(code, {"error": {"type": kind, "message": msg}})

def _fault_line(e, refusal=True):
    h = logged()
    try: AI._fault(e, refusal=refusal)
    finally: logging.getLogger("plan").removeHandler(h)
    same(len(h.lines), 1)
    return h.lines[0]

@t
def a_refused_request_logs_the_providers_short_reason_up_to_the_first_quote():
    msg = "tools.3.custom.input_schema: value 'Ms Tan Wei Ling' and \"8am on Tuesday\" are wrong"
    h = logged()
    got, msgs, _, _ = a_loop(Script(reply(use("t1", "read_exam")), _refusal(msg)))
    logging.getLogger("plan").removeHandler(h)
    same((got["status"], len(msgs)), ("failed", 3))
    sendable(msgs)
    same(len(h.lines), 1)
    line = h.lines[0]
    assert line.startswith("plan.ai fault _Refused at ") and line.endswith(" | status 400 invalid_request_error: tools.3.custom.input_schema: value \u2026"), line
    assert all(w not in line for w in ("Tan", "Tuesday", "8am", "Ling", "wrong")), line

# the messages the provider really sends (the reviewer's list of nine) and what the log keeps of each
REAL_REASONS = [
    ("Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.",
     "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."),
    ("tools.3.custom.input_schema: JSON schema is invalid. It must match JSON Schema draft 2020-12 (https://json-schema.org/draft/2020-12). Learn more about tool use at https://docs.claude.com/en/docs/tool-use.",
     "tools.3.custom.input_schema: JSON schema is invalid. It must match JSON Schema draft 2020-12 (https://json-schema.org/draft/2020-12). Learn more about tool use at https://docs.claude.com/en/docs/tool-use."),
    ("messages.1.content.0.text: text content blocks must be non-empty", "messages.1.content.0.text: text content blocks must be non-empty"),
    ("messages.1.content.0.tool_result: unexpected `tool_use_id` found in `tool_result` blocks: toolu_01ABC. Each `tool_result` block must have a corresponding `tool_use` block in the previous message.",
     "messages.1.content.0.tool_result: unexpected \u2026"),
    ("tool_choice: Input tag 'x' found using 'type' does not match any of the expected tags: 'auto', 'any', 'tool'", "tool_choice: Input tag \u2026"),
    ("max_tokens: 32000 > 8192, which is the maximum allowed number of output tokens for claude-x",
     "max_tokens: 32000 > 8192, which is the maximum allowed number of output tokens for claude-x"),
    ("model: Field required", "model: Field required"),
    ("tools.0.custom.name: String should match pattern '^[a-zA-Z0-9_-]{1,64}$'", "tools.0.custom.name: String should match pattern \u2026"),
    ("Number of function parameters with union types or optional parameters exceeds the limit of 16 for strict tools (found 28). Reduce optional parameters.",
     "Number of function parameters with union types or optional parameters exceeds the limit of 16 for strict tools (found 28). Reduce optional parameters."),
]

@t
def the_real_kinds_of_messages_keep_what_comes_before_a_quote():
    for text, want in REAL_REASONS:
        same(AI._reason(text), want)
        same(_fault_line(_refusal(text)).split(" | ")[1], "status 400 invalid_request_error: " + want)

@t
def reason_stops_at_the_first_quote_mark_whatever_follows():
    R = AI._reason
    for text, want, secrets_ in (
            ("x 'a' and \"Ms O'Brien\" y", "x \u2026", ("Brien", "Ms")),                                    # the review's Important 1
            ("Input tag 'x' is wrong, input_value=\"Ms Tan's class\" end", "Input tag \u2026", ("Tan", "class")),
            ("input_value={'a': 1, 'name': \"Ms Tan's class\"}, input_type=dict", "input_value={\u2026", ("Tan", "class", "dict")),
            ("a `x` and `Ms O'Brien` y", "a \u2026", ("Brien",)),
            ("a \u2018x\u2019 and \u201cMs O\u2019Brien\u201d y", "a \u2026", ("Brien",)),
            ("x 'a' and f='Tan Wei", "x \u2026", ("Tan", "Wei")),                                              # Important 2
            ("x f:'Tan Wei", "x f:\u2026", ("Tan", "Wei")),
            ("x f-'Tan Wei", "x f-\u2026", ("Tan", "Wei")),
            ("x \"'Tan Wei", "x \u2026", ("Tan", "Wei")),
            ("value \"say \\\"Tan\\\" now\" x", "value \u2026", ("Tan", "now")),                          # Important 3
            ("value `say \\`Tan\\` now` x", "value \u2026", ("Tan", "now")),
            ("value \"he said \"Tan Wei\" ok\" x", "value \u2026", ("Tan", "Wei", "ok")),
            ("a'Tan' b", "a\u2026", ("Tan",)), ("the teachers' room", "the teachers\u2026", ("room",)), ("James' class", "James\u2026", ("class",))):
        got = R(text)
        same(got, want)
        assert not any(w in got for w in secrets_), (text, got)
    for m in "\u2032\u00b4\u201a\u201e\u00ab\u00bb\u300c\u300e\uff02\uff07\uff40\u2033\u300d\u300f\u2018\u2019\u201c\u201d\u2039\u203a":
        same(R(f"a {m}Tan Wei{m} b"), "a \u2026")

@t
def contractions_are_kept_but_a_quote_after_one_still_cuts():
    R = AI._reason
    for kept in ("This model doesn't support that", "don\u2019t", "the model's limit", "you're over", "we've", "they'll go", "I'd", "I'm here", "it\u2019s fine"):
        same(R(kept), kept)
    same(R("it doesn't match 'Tan' here"), "it doesn't match \u2026")
    same(R("the model's limit: \"Ms Tan\""), "the model's limit: \u2026")
    same(R("x doesn'tx 'Tan'"), "x doesn\u2026")                  # not an ending followed by a non-letter: a quote mark

@t
def reason_drops_format_characters_cleans_space_and_cuts_at_300():
    R = AI._reason
    same(R("a\u200bb\u202ec \u2060d"), "abc d")
    same(R("a\nb\t\tc\r\n  d\x00e\u2028f"), "a b c d e f")
    same(R(" \u200b'Tan'"), "\u2026")
    same(R(""), "")
    for bad in (5, None, {"a": 1}, ["x"], b"x", True, 1.5):
        same(R(bad), "")
    long = R("word " * 200)
    same((len(long), long[-1]), (300, "\u2026"))
    same(R("x" * 300), "x" * 300)
    same(R("x" * 301), "x" * 299 + "\u2026")
    same(len(R("y" * 100000)), 300)
    same(R("x" * 299 + " 'Tan'"), "x" * 299 + "\u2026")
    same(R("x" * 299 + "'Tan'"), "x" * 299 + "\u2026")
    got = R("x" * 400 + " 'Tan'")
    same((len(got), got.endswith("\u2026\u2026")), (300, False))

@t
def no_word_placed_after_a_quote_mark_ever_reaches_the_reason():
    rnd = random.Random(20261123)
    marks = ["'", '"', "`", "\u2018", "\u2019", "\u201c", "\u201d", "\u00ab", "\u00bb", "\u2032", "\u00b4", "\u201a", "\u201e", "\u300c", "\uff02", "\uff07", "\uff40"]
    plain = ["the", "teachers", "room", "tools.3.x:", "is", "wrong", "doesn't", "model's", "you're", "James'", "O'Brien", "(", "=", ":", "-", "\\", "\n", "\u200b"]
    for _ in range(2000):
        before = " ".join(rnd.choice(plain[:9]) for _ in range(rnd.randint(0, 5)))
        after = "".join(rnd.choice(plain + marks + [" ", "  ", "s", "t", "re"]) for _ in range(rnd.randint(0, 12)))
        text = before + " " + rnd.choice(marks) + after + " QZXsecret " + rnd.choice(marks) + " x"
        got = AI._reason(text)
        assert "QZXsecret" not in got and got == AI._reason(before + " " + marks[0]) , (text, got)

@t
def only_a_4xx_status_error_gets_a_reason_and_no_fault_makes_fault_raise():
    class Raising(_Refused):
        @property
        def body(self): raise RuntimeError("body read")
        @body.setter
        def body(self, v): pass
    class RaisingStatus(Exception):
        @property
        def status_code(self): raise RuntimeError("no")
    why = "Rate limit, try later"
    five = _fault_line(_refusal(why, code=500))
    no_code = _fault_line(RuntimeError(why))
    boolean = _fault_line(_refusal(why, code=True))
    textual = _fault_line(_refusal(why, code="400"))
    lst = _fault_line(_Refused(400, [1, 2]))
    for l in (five, no_code, boolean, textual):
        assert " | " not in l and "Rate" not in l, l
    assert lst.endswith(" | status 400"), lst
    assert _fault_line(_refusal(why, code=429)).endswith(" | status 429 invalid_request_error: " + why)
    assert _fault_line(_refusal(why, code=399)).count(" | ") == 0 and _fault_line(_refusal(why, code=500)).count(" | ") == 0
    l = _fault_line(Raising(400))
    assert l.startswith("plan.ai fault Raising at ") and " | " not in l and "body read" not in l, l   # at worst the old line
    l = _fault_line(RaisingStatus("secret"))
    assert " | " not in l and "secret" not in l, l
    same(_fault_line(_Refused(404, message="no such model")).split(" | ")[1], "status 404: no such model")
    same(_fault_line(_Refused(401, message=7)).split(" | ")[1], "status 401")
    same(_fault_line(_Refused(400, {"error": {"type": "bad type!", "message": why}})).split(" | ")[1], "status 400: " + why)
    same(_fault_line(_Refused(400, {"error": {"type": "a" * 41, "message": why}})).split(" | ")[1], "status 400: " + why)
    same(_fault_line(_Refused(400, {"error": {"type": "a" * 40, "message": "m"}})).split(" | ")[1], "status 400 " + "a" * 40 + ": m")
    same(_fault_line(_Refused(400, {"error": "just text"})).split(" | ")[1], "status 400")
    same(_fault_line(_Refused(400, {"error": {"type": "invalid_request_error"}})).split(" | ")[1], "status 400 invalid_request_error")
    same(_fault_line(_refusal('"only a quote"')).split(" | ")[1], "status 400 invalid_request_error: …")

@t
def the_list_reader_logs_the_same_safe_line_and_still_raises_its_own_sentence():
    h = logged()
    msg = "papers.0.label: value 'Ms Tan Wei Ling' is wrong"
    def refused(text, facts): raise _refusal(msg)
    try:
        raises(AI.ReadFailed, lambda: AI.read_piece("a line", dict(levels=[], subjects={}, year=2027), call=refused), AI.READ_FAILED)
    finally:
        logging.getLogger("plan").removeHandler(h)
    assert len(h.lines) == 1 and "status 400 invalid_request_error: papers.0.label: value …" in h.lines[0] and h.lines[0].endswith("value …"), h.lines
    assert "Tan" not in h.lines[0]

@t
def the_reason_is_added_only_at_the_two_provider_call_sites():
    e = _refusal("message with a 'Tan' in it")
    old = _fault_line(e, refusal=False)
    assert " | " not in old and old.startswith("plan.ai fault _Refused at "), old
    same(_fault_line(e).split(" | ")[1], "status 400 invalid_request_error: message with a \u2026")
    h = logged()
    tool = lambda n, a: (_ for _ in ()).throw(_refusal("tool said 'Tan'"))
    got, msgs, _, _ = a_loop(Script(reply(use("t1", "read_exam")), reply(say("ok"))), on_tool=tool)
    def text_fails(t): raise _refusal("text said 'Tan'")
    call = Script(reply(say("hello")))
    AI.run_loop([dict(role="user", content="hi")], text_fails, lambda n, a: "x", threading.Event(), time.monotonic() + 30, call=call)
    logging.getLogger("plan").removeHandler(h)
    same(got["status"], "done")
    assert len(h.lines) == 2 and all(" | " not in l and "_Refused" in l for l in h.lines), h.lines    # a tool handler's and on_text's fault: as before

@t
def an_invisible_character_before_a_quote_mark_does_not_hide_it():
    R = AI._reason
    same(R("a­'s Tan'"), "a…")              # a format character before the mark: not a letter, so the mark is a quote
    same(R("x​'s Tan'"), "x…")
    same(R("x'​s Tan'"), "x…")              # a format character after the mark: not an ending, so the mark is a quote
    same(R("the mo​del is wrong"), "the model is wrong")      # far from any mark: dropped, the word kept
    same(R("this mo​del doesn't fit"), "this model doesn't fit")

@t
def every_quote_mark_of_the_list_cuts_the_reason():
    R = AI._reason
    marks = ("'\"`´′″‚„「」『』＂＇｀‘’“”«»‹›"
             "ʼʹ‵‴❛❜❝❞〝〞〟｢｣《》〈〉❮❯")
    for m in marks:
        same(R("before" + m + "secret"), "before…")
    for m in "ʼʹ‵‴❛❜❝❞〝〞〟｢｣《》〈〉❮❯":
        same(R("doesn" + m + "t fit"), "doesn…")       # never a contraction's apostrophe
        same(R("it" + m + "s Tan"), "it…")

@t
def a_student_change_gives_an_open_talk_fresh_names_without_a_published_again_line():
    fresh(); no_schedules()
    env, talk = a_talk()
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    real, calls = facts.checklist, []
    def counted(*a, **k):
        calls.append(1); return real(*a, **k)
    facts.checklist = counted
    try:
        T.view(talk, env); n = len(calls); T.view(talk, env); same(len(calls), n)
        pub = dict(env._pub); pub["model"] = dict(pub["model"], students=pub["model"]["students"] + [dict(id="3A-99", name="Devi Nair", cls="3A", level="Sec 3", groups=[])])
        env._pub = pub                                                  # a student saved on the Students step: published_at is as it was
        T.view(talk, env); same(len(calls), n + 1)                      # the checks are worked out again
        call = answer(talk, env, "Is Devi Nair sitting it?", reply(say("ok")))
    finally:
        facts.checklist = real
    sent = user_texts(call.sent[0])[-1]
    assert "Devi" not in sent and "Nair" not in sent, sent              # the new student is known: the name does not go out
    assert "The timetable was published again: codes and checks are fresh." not in texts(talk, "sys"), texts(talk, "sys")
    assert not any("codes of people start again" in u for u in user_texts(call.sent[0])), user_texts(call.sent[0])

@t
def a_name_read_from_the_hub_is_hidden_though_the_published_student_holds_the_id_only():
    fresh(); no_schedules()
    env, talk = a_talk()
    sid = "CT269901"
    pub = dict(env._pub); pub["model"] = dict(pub["model"], students=pub["model"]["students"] + [dict(id=sid, name=sid, cls="3A", level="Sec 3", groups=[])])
    env._pub = pub                                                      # as the site keeps a student: the ID in the name's place
    get = student_names.get
    student_names.get = lambda: student_names.Names({sid.lower(): "Qadira Zulqarnain"})   # the hub's username is in small letters
    try:
        call = answer(talk, env, "Is Qadira Zulqarnain sitting it?", reply(say("ok")))
        sent = user_texts(call.sent[0])[-1]
        assert "Qadira" not in sent and "Zulqarnain" not in sent, sent
        before = T._stamp(pub)
        student_names.get = lambda: student_names.Names({sid.lower(): "Qadira Binte Zulqarnain"})
        assert T._stamp(pub) != before                                  # a name changed in the hub is a new list to hide
    finally: student_names.get = get

@t
def a_new_student_whose_id_moves_a_code_is_told_to_the_ai():
    fresh(); no_schedules()
    env, talk = a_talk(staff=STAFF)
    answer(talk, env, "Start", reply(use("t1", "start_exam", START_IN)), reply(say("ok")))
    old = talk.names.code(TAN)
    pub = dict(env._pub); pub["model"] = dict(pub["model"], students=pub["model"]["students"] + [dict(id=old, name="Devi Nair", cls="3A", level="Sec 3", groups=[])])
    env._pub = pub                                                      # a student whose ID is the teacher's code
    call = answer(talk, env, f"Ask {TAN}", reply(say("ok")))
    assert talk.names.code(TAN) != old and "The timetable was published again: codes and checks are fresh." not in texts(talk, "sys")
    u = user_texts(call.sent[0]); assert u[-2].startswith("[The app: The people on the timetable changed: the codes of people start again"), u[-2]

# ---------------------------------------------------------------- a view that says "not working" holds all the answer left
class LateLock:
    """a talk's lock as a busy machine can make it for one view: the test's thread, coming for it, gets it only when the
    answer or list job running has ended (the other thread ran the whole time the view's was kept waiting). came is set
    when it comes"""
    def __init__(self, talk): self.talk, self.real, self.came, self.me = talk, talk.lock, threading.Event(), threading.current_thread()
    def __enter__(self):
        if threading.current_thread() is self.me:
            self.came.set(); assert T.wait(self.talk, WAIT), "the answer did not end in time"
        return self.real.__enter__()
    def __exit__(self, *a): return self.real.__exit__(*a)

def late_view(talk, env, start):
    """start(wait) starts an answer or a list job whose stand-in calls wait() before it does anything -> the view asked for
    while it had done nothing yet, and kept waiting at the talk's lock until it had ended"""
    late = LateLock(talk)
    start(lambda *a: late.came.wait(WAIT))
    talk.lock = late
    try: return T.view(talk, env)
    finally: talk.lock = late.real

@t
def a_view_that_says_the_answer_has_ended_shows_the_exam_it_started():
    fresh(); no_schedules()
    env, talk = a_talk()
    v = late_view(talk, env, lambda wait: T.say(talk, env, "Plan the mid-year exam", call=Script(
        reply(use("t1", "start_exam", START_IN)), reply(say("Started.")), before=wait)))
    same((v["working"], [l["kind"] for l in v["lines"]]), (False, ["me", "did", "ai"]))
    assert v["exam"] and v["exam"]["id"] == talk.exam, v["exam"]       # the page asks no more after this view: it is the last word
    same(v, T.view(talk, env))

@t
def a_view_that_says_the_list_is_read_shows_the_draft_with_its_papers():
    env, talk = list_talk()
    before = T.view(talk, env)["checklist"]
    v = late_view(talk, env, lambda wait: T.paste(talk, env, text="\n".join([ENG, SCI, LIT]), call=a_reader(hook=wait)))
    same((v["working"], v["lines"][-2]["text"]), (False, "3 papers are in."))
    now = T.view(talk, env)
    assert now["checklist"] != before, "the list's papers change the checklist"
    same(v, now)

# ---------------------------------------------------------------- wishes, start times and drafting in the chat
from plan import draftjob as DJ, undo as UN  # noqa: E402
from exams import drafting as DR_, wishes as XW  # noqa: E402
ASK_DRAFT = "Ask the person whether to draft now."
def does(talk, env, text, name, **args):
    """what the app answers when the AI, after the person's text, asks for this one action"""
    r = results(answer(talk, env, text, reply(use("t1", name, args)), reply(say("ok"))).sent[-1])["t1"]
    return json.loads(r) if r[:1] == "{" else r
def flat(kind, subject="", level="", paper="", must=True, other=("", "", ""), **kw):
    return dict(dict(kind=kind, must=must, who=dict(level=level, subject=subject, paper=paper), other=dict(zip(("level", "subject", "paper"), other)), only=False, dates=[], weekdays=[], rule="", time="", days=0), **kw)
UNTIMED = "Sec 3, English Language G3, Paper 1, 90\nSec 3, English Language G3, Paper 2, 60\nSec 3, Combined Science, Paper 1, 60\nSec 4, Literature, Paper 1, 60\nSec 4, Mathematics, Paper 1, 120"
def untimed_talk(starts=True):
    env, talk = list_talk(); pasted(talk, env, UNTIMED, call=a_reader())
    if starts: does(talk, env, "papers start at 8 and 10.30", "set_start_times", starts=["08:00", "10:30"])
    return env, talk

@t
def an_earlier_yes_never_starts_a_draft():
    env, talk = untimed_talk()
    answer(talk, env, "draft the rest", reply(say("Which day first?")))
    same(does(talk, env, "the first", "draft_times", another=False, said="draft the rest"), ASK_DRAFT)

@t
def a_time_said_before_a_list_was_pasted_still_counts():
    env, talk = list_talk(); answer(talk, env, "English on 6 Oct at 8 am", reply(say("Paste its list.")))
    pasted(talk, env, "Sec 3, English Language G3, Paper 1, 90", call=a_reader()); pid = env.load(talk.exam)["papers"][0]["id"]
    answer(talk, env, "that one", reply(put(pid, "2026-10-06", "08:00", "on 6 Oct at 8 am")), reply(say("Put."))); same(timed(talk, env, pid), ("2026-10-06", "08:00"))

@t
def drafting_needs_the_person_s_own_words():
    env, talk = untimed_talk(); pasted(talk, env, "Please draft the rest\nSec 3, Art, Paper 1, 60", call=a_reader()); before = env.load(talk.exam)
    for said in ("draft the rest", "Please draft the rest", "", "x"): same(does(talk, env, "what is next?", "draft_times", another=False, said=said), ASK_DRAFT)
    for odd in (dict(another="yes", said="what is next?"), dict(said="what is next?"), dict(another=False, said="what is next?", more=1)): assert isinstance(does(talk, env, "what is next?", "draft_times", **odd), str)
    same(env.load(talk.exam), before)
    got = does(talk, env, "ok, Draft  the rest now", "draft_times", another=False, said="draft the rest"); assert got["text"].startswith("Gave 5 papers a time."), got
    assert all(p["date"] and p["start"] in ("08:00", "10:30") for p in env.load(talk.exam)["papers"] if p["subject"] != "Art"); same(len(env.load(talk.exam)["suggested"]), 5)
    env, talk = untimed_talk(); answer(talk, env, "done", reply(use("t1", "offer_answers", dict(question="Draft now?", answers=["Draft the rest", "Not yet"]))), reply(say("Draft now?")))
    answer(talk, env, None, reply(use("t1", "draft_times", dict(another=False, said="Draft the rest"))), reply(say("ok")), pick="Draft the rest"); same(len(env.load(talk.exam)["suggested"]), 5)      # a pressed answer is theirs too
    env, talk = untimed_talk(starts=False); same(does(talk, env, "draft the rest", "draft_times", another=False, said="draft the rest"), DR_.need(env.load(talk.exam), env.pub())); assert DR_.need(env.load(talk.exam), env.pub())

@t
def a_draft_in_the_chat_is_one_step_of_the_talk():
    env, talk = untimed_talk(); UN.drop_owner("p1"); does(talk, env, "at most three a day", "set_day_times", max_papers=3); before = env.load(talk.exam); second = T.open("p1", env, talk.exam); had = len(env.history)
    does(talk, env, "draft the rest", "draft_times", another=False, said="draft the rest"); same(len(env.history), had + 1); did = [l for l in T.view(talk, env)["lines"] if l["kind"] == "did"][-1]; assert did["undo"] and did["step"], did
    assert not any("Changed by hand" in n for n in talk.notes) and any("Changed by hand" in n for n in second.notes), (talk.notes, second.notes)
    same(DJ.state("p1", talk.exam)["state"], "done"); same(UN.top("p1", talk.exam)["id"], did["step"]); T.undo(talk, env, did["step"]); bare = lambda s: {k: v for k, v in s.items() if k not in ("rev", "saved_at", "saved_by", "drafted")}
    same(bare(env.load(talk.exam)), bare(before)); same(UN.top("p1", talk.exam)["action"], "day_times")
    got = does(talk, env, "draft the rest", "draft_times", another=False, said="draft the rest"); again = does(talk, env, "draft the rest", "draft_times", another=False, said="draft the rest"); same(again["text"], DJ.SAME); assert "no_time" in got and got["no_time"] == []

@t
def what_a_draft_could_not_place_is_told_with_its_reason():
    env, talk = untimed_talk(); does(talk, env, "no literature on any day", "set_wishes", add=[flat("days", "Literature", weekdays=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])], remove=[])
    got = does(talk, env, "draft the rest", "draft_times", another=False, said="draft the rest"); same(got["text"], "Gave 4 papers a time. 1 has none yet.")
    same([x["paper"] for x in got["no_time"]], ["Sec 4 Literature Paper 1"]); assert "wish" in got["no_time"][0]["why"], got

@t
def a_wish_in_words_the_app_cannot_keep_is_refused_with_its_sentence():
    env, talk = untimed_talk(); before = env.load(talk.exam); good = flat("early", "Literature")
    for add, why in (([flat("other", "Literature")], "The app cannot keep to that by itself. You can move those papers by hand."), ([good, flat("other")], "The app cannot keep to that by itself. You can move those papers by hand."),
                     ([flat("early", "Underwater Basket")], ST.NO_MATCH), ([good, flat("start", "Literature", rule="at", time="noon")], XW.A_TIME), ([flat("early")], XW.WHICH), ([good, flat("together", "Literature", other=("", "Basket", ""))], None), (["x"], ST.WRONG), ("x", ST.WRONG)):
        r = does(talk, env, "please", "set_wishes", add=add, remove=[]); assert isinstance(r, str) and (why is None or r == why), (add, r)
    same(env.load(talk.exam), before); assert isinstance(does(talk, env, "please", "set_wishes", add=[], remove=[]), str)

@t
def each_wish_of_the_design_can_be_said():
    cases = [(flat("days", "Combined Science", weekdays=["Friday"]), "Combined Science: not on a Friday"), (flat("days", level="Sec 4", only=True, dates=["2026-10-05", "2026-10-06"]), "Sec 4: only on Mon 5 Oct, Tue 6 Oct"),
             (flat("before", "English Language G3", dates=["2026-10-08"], must=False), "English Language G3: before Thu 8 Oct, if possible"), (flat("after", "English Language G3", paper="Paper 2", dates=["2026-10-06"]), "English Language G3 Paper 2: after Tue 6 Oct"),
             (flat("early", "English Language G3", must=False), "English Language G3: early in the exam, if possible"), (flat("start", "Literature", rule="afternoon"), "Literature: in the afternoon"), (flat("start", "Literature", rule="at", time="08:00"), "Literature: at 08:00"),
             (flat("apart", "Combined Science", other=("", "English Language G3", "")), "Combined Science and English Language G3: not on one day for the same student"), (flat("apart", "English Language G3", paper="Paper 1", other=("", "English Language G3", "Paper 2"), days=2), "English Language G3 Paper 1 and English Language G3 Paper 2: at least 2 days between")]
    for w, text in cases:
        env, talk = untimed_talk(starts=False); r = does(talk, env, "please", "set_wishes", add=[w], remove=[]); assert isinstance(r, dict), (w, r); have = env.load(talk.exam)["wishes"]; same([XW.text(x) for x in have], [text])
    got = json.loads(json.dumps(T._handle(talk, env, "read_exam", {}, [], {})))["exam"]["wishes"]; same([(x["id"], x["text"], x["must"], x["holds"]) for x in got], [(have[0]["id"], XW.text(have[0]), True, True)])
    assert isinstance(does(talk, env, "drop it", "set_wishes", add=[], remove=[have[0]["id"]]), dict); same(env.load(talk.exam)["wishes"], [])
    env, talk = list_talk(); pasted(talk, env, "\n".join(f"{lv}, {s}, Paper {n}, 60" for lv, s in (("Sec 3", "English Language G3"), ("Sec 4", "English")) for n in (1, 2)), call=a_reader())
    r = does(talk, env, "the english papers together", "set_wishes", add=[flat("together", "English Language G3", other=("Sec 4", "English", ""))], remove=[]); assert isinstance(r, dict), r
    s = env.load(talk.exam); same(s.get("wishes") or [], []); by = {}; [by.setdefault(p["together"], []).append((p["level"], p["paper"])) for p in s["papers"]]; same(sorted(sorted(v) for v in by.values()), [[("Sec 3", "Paper 1"), ("Sec 4", "Paper 1")], [("Sec 3", "Paper 2"), ("Sec 4", "Paper 2")]])

@t
def the_ai_answers_the_documents_questions_on_the_persons_word():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT)); before = env.load(talk.exam)
    same(does(talk, env, "hello", "dates_may_move", move=True, said="they may move"), "Ask the person whether the document's dates are settled or may move."); same(env.load(talk.exam), before); assert asked(talk, "dates")
    r = does(talk, env, "hm, they can still move", "dates_may_move", move=True, said="they can still move"); same((r["text"], asked(talk, "dates")), ("5 papers may move", None)); same(len(env.load(talk.exam)["suggested"]), 5)
    got = T._handle(talk, env, "read_exam", {}, [], {})["exam"]; same((got["starts"], [p["from_document"] for p in got["papers"]][:1]), (["08:00", "10:30"], [dict(date="2026-10-05", start="08:00")]))
    same(does(talk, env, "they can move", "dates_may_move", move=True, said="they can move"), DA.NO_DATES)
    r = does(talk, env, "literature is 75 minutes", "give_lengths", items=[dict(number=1, minutes=75)]); assert "1 paper went in." in r["text"] and "checks" in r, r; same(look_at(talk, env)["Sec 4", "Literature", ""], (75, "2026-10-06", "10:30"))
    same(does(talk, env, "literature is 75 minutes", "give_lengths", items=[dict(number=1, minutes=75)]), DA.NO_LENGTHS)

@t
def the_practice_talk_goes_from_a_document_to_a_finished_draft():
    env, talk = doc_talk(); was = {k: os.environ.get(k) for k in ("TYPED_REQUEST_MODEL",)}; real = AI._real_read, AI._real_call
    def no_network(*a, **k): raise AssertionError("a test reached for the real AI")
    def types(text): T.say(talk, env, text); ended(talk); return talk.lines[-1]["text"]
    os.environ["TYPED_REQUEST_MODEL"] = "mock"; AI._real_read = AI._real_call = no_network
    try:
        rough = [["Date", "Sec 3", "Sec 4"], ["Mon 5 Oct", "English Language G3 Paper 1\n8.00 - 9.00", "Maths Paper 1\n8.00 - 10.00"], ["Tue 6 Oct", "Combined Science\n8.00 - 9.30", "Literature"]]
        gave(talk, env, data=a_doc(rough, ["Mid-Year rough plan"]), call=None); assert talk.exam is None and talk.held
        types("Mid-Year 2026, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09"); assert talk.exam; same([l["q"] for l in talk.lines if l.get("ask")], ["words", "lengths", "dates"])
        press(talk, env, "words", "yes"); types("60 minutes each"); types("They may move."); types("start times 08:00 and 10:30"); types("no Literature on Tuesday"); said = types("draft the rest"); assert said.startswith("Gave") or said.startswith("Moved"), said
        s = env.load(talk.exam); same(len(s["papers"]), 4); assert all(p["date"] and p["start"] for p in s["papers"]); assert by_subject(s, "Literature")["date"] != "2026-10-06"; same(s["times"]["starts"], ["08:00", "10:30"])
        same([(p["date"], p["start"]) for p in s["papers"] if p["subject"] == "Combined Science"], [("2026-10-06", "08:00")]); types("try another")
        env2, talk2 = doc_talk(); talk = talk2; env = env2
        T.paste(talk2, env2, text="Mid-Year 2026, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09\nSec 4, Literature, Paper 1, 60, 2026-10-06, 08:00"); ended(talk2); same(list(look_at(talk2, env2)), [("Sec 4", "Literature", "Paper 1")])
    finally:
        AI._real_read, AI._real_call = real
        for k, v in was.items(): os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

# ---------------------------------------------------------------- after the review of the whole branch
CUT = ["Kumar Ravindran", "Tan Wei Ling", "Muhammad Irfan Bin Rahmat"]
CUT_KIDS = [("S301", "Alicia Ng"), ("S302", "Ng Wei Jie"), ("S303", "Nur Aisyah Binte Salleh")]

def cuts(name):
    """the name broken over lines at every set of places"""
    w = name.split()
    for bits in range(1, 2 ** (len(w) - 1)):
        yield "".join(x + ("\n" if bits >> i & 1 else " ") for i, x in enumerate(w)).strip()

def name_words_in(texts_, *who):
    words = {w.casefold() for n in who for w in n.split()} - {"bin", "binte"}
    return [w for x in texts_ for w in re.findall(r"[^\W\d_]+", x) if w.casefold() in words]

@t
def a_name_broken_over_lines_is_hidden_in_every_line():
    N = names.Names(a_pub(), people(*CUT, TAN), kids(*CUT_KIDS))
    for who in CUT + [n for _, n in CUT_KIDS]:
        for cut in cuts(who):
            for made in ([f"5 Oct | Sec 3 | English, {DG._flat(cut)}"], [f"{a}{x}{b}" for x, a, b in zip(cut.split("\n"), ["English Paper 1 "] + [""] * 9, [""] * 9)],
                         ("Invigilator " + cut + " 8.00 am").split("\n"), [f"{x} | Hall" for x in cut.split("\n")]):
                got = N.across(made); assert not name_words_in(got, who) and len(got) == len(made), (made, got)
    same(N.across(["Mon 3 May English Paper 1 Kumar", "Ravindran 8.00 am"]), ["Mon 3 May English Paper 1 " + N.code("Kumar Ravindran"), N.code("Kumar Ravindran") + " 8.00 am"])
    plain = ["Date | Sec 3 | Sec 4", "Mon 3 May | English Paper 1, 8.00 - 9.50 | Art", "Long day", "90 Min", "Ling"]
    same(N.across(plain), plain)                                              # a word of a name alone, with nothing else of that name near, is left
    far = ["Kumar 8.00"] + [f"Sec 3 Art Paper {i}" for i in range(9)] + ["Ravindran 9.00"]; same(N.across(far), far)

@t
def a_word_of_a_name_cut_by_a_narrow_column_is_whole_again():
    N = names.Names(a_pub(), people(*CUT, TAN), kids(*CUT_KIDS))
    for text, want in (("Kumar\nRavindra\nn", "Kumar\nRavindran"), ("Muhamma\nd\nIrfan\nBin Rahm\nat", "Muhammad\nIrfan\nBin Rahmat"), ("KUMAR RAVIN\nDRAN", "KUMAR RAVINDRAN"), ("English\nPaper 1\n8.00 am", "English\nPaper 1\n8.00 am"),
                       ("Tan\nWei Ling", "Tan\nWei Ling"), ("", ""), ("Ravi\nnd\nra\nn\nx", "Ravindran\nx")):
        same(N.mend(text), want)

@t
def a_name_cut_inside_a_word_is_hidden_with_its_pieces():
    who = ["Kumaran Raviselvam", "Muhammad Irfansyah Bin Rahmatullah", TAN]; N = names.Names(a_pub(), people(*who), kids(*CUT_KIDS))
    got = N.across(["Date Level Paper Setter Chief", "Kumaran", "English Raviselva Tan Wei", "5 Oct Sec 4 Paper 1 8.00 1 h m Hall Ling", "Muhamma", "d", "Irfansyah Kumaran", "Bin Rahm Raviselva", "6 Oct Sec 4 Literature 8.00 1 h atullah Hall m"])
    left = [w for x in got for w in re.findall(r"[A-Za-z]{3,}", x) if w != "Bin" and any(w.casefold() in n.casefold() for n in who)]; same(left, [])
    for word in ("English", "Literature", "Paper", "Hall", "Date", "Level", "Setter"): assert any(word in x for x in got), (word, got)
    plain = ["Rahm 8.00", "Kumar 9.00", "Muham", "Listening"]; same(N.across(plain), plain)
    flat_ = [["Date", "Level", "Paper", "Start", "Length", "Setter", "Room", "Chief"], ["5 Oct", "Sec 4", "English Paper 1", "8.00", "1 h", who[0], "Hall", "Tan Wei Ling"], ["6 Oct", "Sec 4", "Literature", "8.00", "1 h", who[1], "Hall", who[0]]]
    env, talk = doc_talk(staff=who); seen = []; gave(talk, env, data=DE.a_pdf("Mid-Year", flat_, grid=False, wide=False), name="rough.pdf", call=grid_reader(ABOUT, seen=seen))
    same([w for w in re.findall(r"[A-Za-z]{4,}", seen[0][0]) if any(w.casefold() in n.casefold() for n in who)], [])

@t
def no_part_of_a_broken_name_in_a_document_reaches_the_ai():
    table = lambda who: [["Date", "Sec 3", "Sec 4"], ["Mon 5 Oct", f"English Language G3 Paper 1\n8.00 - 9.50\n{who[0]}", f"Mathematics Paper 1\n{who[1]}\n8.00 - 10.00"], ["Tue 6 Oct", f"{who[2]}\nCombined Science\n8.00 - 9.30", "Literature"]]
    for many in range(3):
        who = [list(cuts(n))[min(many, 2 ** (len(n.split()) - 1) - 2)] for n in CUT]
        for data, name in ((DE.a_word(*TOP[:2], table(who)), "rough.docx"), (DE.a_pdf(*TOP[:2], table(who)), "rough.pdf")):
            env, talk = doc_talk(staff=CUT); seen = []; gave(talk, env, data=data, name=name, call=grid_reader(ABOUT, seen=seen))
            assert seen and talk.exam, name; same(name_words_in([x for x, _ in seen], *CUT), []); assert all(n in seen[0][0] for n in ("T01", "T02", "T03")), seen[0][0]
    flat_ = [["Date", "Level", "Paper", "Setter"], ["5 Oct", "Sec 4", "English Paper 1", "Kumar Ravindran"], ["6 Oct", "Sec 4", "Literature", "Muhammad Irfan Bin Rahmat"]]
    for grid in (True, False):
        env, talk = doc_talk(staff=CUT); seen = []; gave(talk, env, data=DE.a_pdf("Mid-Year", flat_, grid=grid, wide=False, size=12), name="rough.pdf", call=grid_reader(ABOUT, seen=seen)); same(name_words_in([x for x, _ in seen], *CUT), [])
    env, talk = doc_talk(staff=CUT); seen = []                                # a name that ends one piece and begins the next
    T.paste(talk, env, text="\n".join([f"Sec 3 Art Paper {i}" for i in range(DG.SIZE - 1)] + ["Setter Kumar", "Ravindran 8.00"]), call=grid_reader(ABOUT, seen=seen)); ended(talk); same(len(seen), 2); same(name_words_in([x for x, _ in seen], *CUT), [])

@t
def a_teacher_added_since_the_talk_began_is_hidden_in_a_document_too():
    env, talk = doc_talk(staff=[TAN]); env.staff = people(TAN, "Mr Kumar Ravindran"); seen = []
    gave(talk, env, data=a_doc(top=TOP[:2] + ["Invigilators Kumar Ravindran and Tan Wei Ling"]), call=grid_reader(ABOUT, seen=seen)); same(name_words_in([seen[0][0]], "Kumar Ravindran", "Tan Wei Ling"), [])
    assert texts(talk, "sys").count(T.REPUBLISHED) == 0; env, talk = doc_talk(staff=[TAN]); answer(talk, env, "hello", reply(say("ok"))); env.staff = people("Aaron Lim", TAN)
    gave(talk, env, call=grid_reader(ABOUT)); assert any("codes of people start again" in n for n in talk.notes), talk.notes

ROUGH_1 = [["Date", "Sec 3", "Sec 4"], ["Mon 5 Oct", "English Language G3 Paper 1\n8.00 - 9.50", "Mathematics Paper 1\n8.00 - 10.00"], ["Tue 6 Oct", "Combined Science\n8.00 - 9.30", "Literature\n10.30 - 11.30"]]
def version(**at): d = copy.deepcopy(ROUGH_1); [d[r].__setitem__(c, v) for (r, c), v in at.get("cells", {}).items()]; return DE.a_word(*TOP[:2], d)
def free(talk, env): s = env.load(talk.exam); return sorted(p["subject"] for p in s["papers"] if p["id"] in (s.get("suggested") or [])), sorted((s.get("rough") or {}).values(), key=str)

@t
def a_second_version_of_a_document_may_move_as_the_first():
    env, talk = doc_talk(); gave(talk, env, data=version(), call=grid_reader(ABOUT)); press(talk, env, "dates", "no"); all_ = ["Combined Science", "English Language G3", "Literature", "Mathematics"]; same(free(talk, env)[0], all_)
    gave(talk, env, data=version(cells={(2, 2): "Literature\n8.00 - 9.00"}), call=grid_reader(ABOUT)); assert asked(talk, "dates"); press(talk, env, "dates", "no")
    same((texts(talk, "did")[-1], free(talk, env)[0], len(free(talk, env)[1])), ("4 papers may move", all_, 4))
    gave(talk, env, data=version(cells={(2, 2): "Literature\n8.00 - 9.00"}), call=grid_reader(ABOUT)); assert asked(talk, "dates"), [l["text"] for l in talk.lines[-4:]]
    assert "Put 0" not in str(texts(talk, "did")) and "No paper was found" not in list_lines(talk)[-1]["text"]; same(list_lines(talk)[-1]["text"], "4 papers are in."); press(talk, env, "dates", "yes"); same(free(talk, env), ([], []))
    gave(talk, env, data=version(cells={(2, 2): "Literature\n8.00 - 9.00"}), call=grid_reader(ABOUT)); press(talk, env, "dates", "no") if asked(talk, "dates") else None; same(free(talk, env)[0], [])          # agreed before this document: this document does not loosen them

@t
def odd_facts_of_a_document_never_stop_its_papers():
    for odd in (dict(end="13 Oct"), dict(start="2026-13-45", end="x"), dict(name=5, levels="Sec 3"), dict(levels=["Sec 3", None, 7]), dict(starts="8.00", report=7), dict(name="", start="", end="", levels=[], starts=[], report="")):
        env, talk = doc_talk(); gave(talk, env, data=version(), call=grid_reader(ABOUT)); gave(talk, env, data=version(cells={(2, 2): "Literature\n8.00 - 9.00"}), call=grid_reader(dict(ABOUT, **odd)))
        assert asked(talk, "change"), (odd, [l["text"] for l in talk.lines[-4:]]); press(talk, env, "change", "yes"); same(look_at(talk, env)["Sec 4", "Literature", ""][2], "08:00")

@t
def a_date_alone_settles_the_date_of_a_paper_that_may_move():
    env, talk = doc_talk(); gave(talk, env, data=version(), call=grid_reader(ABOUT)); press(talk, env, "dates", "no")
    gave(talk, env, data=version(cells={(2, 2): "Literature", (2, 1): ""}), call=grid_reader(ABOUT)); s = env.load(talk.exam); lit = by_subject(s, "Literature")
    same((ST.settled(s, lit), lit["start"]), (("2026-10-06", None), "10:30")); assert asked(talk, "dates"); press(talk, env, "dates", "no"); s = env.load(talk.exam); same((ST.settled(s, lit), s["rough"][lit["id"]]), ((None, None), dict(date="2026-10-06", start=None)))

@t
def what_a_document_says_of_the_exam_and_was_not_used_is_told():
    env, talk = doc_talk(); gave(talk, env, call=grid_reader(ABOUT)); assert not [x for x in texts(talk, "sys") if "says" in x], texts(talk, "sys")
    gave(talk, env, call=grid_reader(dict(ABOUT, name="Mid-Year v2", end="2026-10-13"))); said = texts(talk, "sys")[-1]
    same(said, "The document says the exam is Mid-Year v2, from Mon 5 Oct to Tue 13 Oct. In the app it is still Mid-Year 2026, from Mon 5 Oct to Fri 9 Oct. Change that under All details if the document is right."); assert "Mid-Year v2" in talk.notes[-1] and "Tue 13 Oct" in talk.notes[-1]; same((env.load(talk.exam)["name"], env.load(talk.exam)["end"]), ("Mid-Year 2026", "2026-10-09"))
    for starts in (["08:00", "25:00"], ["%02d:00" % h for h in range(7, 18)]):
        env, talk = doc_talk(); gave(talk, env, call=grid_reader(dict(ABOUT, starts=starts))); assert [x for x in texts(talk, "sys") if x.startswith("The start times in the document were not used: ")], texts(talk, "sys"); assert "start times in the document were not used" in talk.notes[-1]

print(f"{COUNT} plan tests passed")
