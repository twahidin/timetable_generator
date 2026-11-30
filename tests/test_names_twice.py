"""Plain-assert tests for a name used on two rows: run with .venv/bin/python tests/test_names_twice.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from ttgen import checks, spec as SPEC  # noqa: E402
from ttgen.samples import secondary  # noqa: E402
n = 0
def t(f): global n; f(); n += 1

def two_rooms_school():
    sp = secondary()
    sp["venues"][0].update(room="Lab A", building="Block C", floor="1", capacity=40)
    sp["venues"][1].update(room=" lab  a ", building="Block C", floor="4", capacity=44)
    return sp

TWO_ROOMS = dict(list="venues", rows=[0, 1], name="Lab A", text="Lab A is on 2 rows of step 1 (Venues): Block C level 1, 40 seats; Block C level 4, 44 seats. Each room needs its own name: rename or delete all but one.")

def two_rooms():
    assert SPEC.names_twice(two_rooms_school()) == [TWO_ROOMS]
t(two_rooms)

def three_rows_one_line():
    sp = secondary()
    for c in sp["classes"][:3]: c["class"] = "1A"
    for c, lv in zip(sp["classes"][:3], ("Sec 1", "Sec 2", "Sec 3")): c["level"] = lv
    got = [x for x in SPEC.names_twice(sp) if x["list"] == "classes"]
    assert got == [dict(list="classes", rows=[0, 1, 2], name="1A", text="1A is on 3 rows of step 2 (Classes): Sec 1; Sec 2; Sec 3. Each class needs its own name: rename or delete all but one.")], got
t(three_rows_one_line)

def teachers_by_department():
    sp = secondary()
    sp["teachers"][0].update(name="Mr Tan", dept="Science"); sp["teachers"][1].update(name="mr  tan", dept="Maths")
    got = [x for x in SPEC.names_twice(sp) if x["list"] == "teachers"]
    assert len(got) == 1 and got[0]["rows"] == [0, 1] and got[0]["name"] == "Mr Tan"
    assert got[0]["text"].endswith("step 4 (Teachers): Science; Maths. Each teacher needs its own name: rename or delete all but one."), got
t(teachers_by_department)

def blank_and_missing_parts():
    def where(*rows):
        return SPEC.names_twice(dict(venues=list(rows)))[0]["text"].split("(Venues): ")[1].split(". Each")[0]
    assert where(dict(room="X"), dict(room="X")) == "row 1; row 2"
    assert where(dict(room="X", capacity="0"), dict(room="X", capacity="40.0")) == "row 1; row 2"
    assert where(dict(room="X", capacity=None), dict(room="X", building="Block D")) == "row 1; Block D"
    assert where(dict(room="X", capacity=" 30 "), dict(room="X", floor="2")) == "30 seats; level 2"
t(blank_and_missing_parts)

def blank_names_never_count():
    assert SPEC.names_twice(dict(venues=[dict(room=""), dict(room="  "), dict(room="")])) == []
    assert SPEC.names_twice(dict()) == []
t(blank_names_never_count)

def sample_is_clean():
    assert SPEC.names_twice(secondary()) == []
t(sample_is_clean)

def floats_and_booleans_read_as_the_page_reads_them():
    got = SPEC.names_twice(dict(venues=[dict(room="X", capacity=40.0, floor=2.0), dict(room="x", capacity=44, building=True)]))
    assert got == [dict(list="venues", rows=[0, 1], name="X", text="X is on 2 rows of step 1 (Venues): level 2, 40 seats; 44 seats. Each room needs its own name: rename or delete all but one.")], got
    assert SPEC.names_twice(dict(venues=[dict(room=True), dict(room=True), dict(room=False)])) == []
t(floats_and_booleans_read_as_the_page_reads_them)

def findings_say_it_critical():
    got = [f for f in checks.findings(two_rooms_school()) if "is on 2 rows" in f["text"]]
    assert got == [dict(level=checks.CRITICAL, area="venues", text=TWO_ROOMS["text"])], got
t(findings_say_it_critical)

if __name__ == "__main__": print(f"{n} checks passed")
