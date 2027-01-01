"""Plain-assert tests for making an exam from the planner: the settings' revision, Make's refusals, what came out, and the bar's routes:
.venv/bin/python tests/test_making.py"""
import copy, json, os, secrets, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
os.environ.pop("HEADS_CODE", None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import store  # noqa: E402
from exams import fake as F, make as MK, schedules as SC, settings as ES  # noqa: E402

CAL = F.CAL


def raises(exc, f, text=None):
    try: f()
    except exc as e:
        if text is not None: assert str(e) == text, str(e)
        return str(e)
    raise AssertionError("did not raise")


def same(got, want): assert got == want, f"\n got {got!r}\nwant {want!r}"


COUNT = 0
def t(f):
    global COUNT
    if os.path.exists(ES.PATH): os.remove(ES.PATH)
    f(); COUNT += 1
    return f


HALL = dict(seats=240, rows=24, cols=10, hall=True, access=False, note="")
ROOM = dict(seats=40, rows=6, cols=7, hall=False, access=False, note="")


# ---------------------------------------------------------------- the settings' revision
@t
def the_settings_have_a_revision():
    pub = F.sample_pub()
    same(ES.load(pub)["rev"], 0)
    a = ES.save(dict(backups=["Mr Ivan Lee"]), pub, "Ms Grace Yeo"); same(a["rev"], 1)
    b = ES.save(dict(a, chiefs=["Mr Ben Ong"]), pub, "Ms Grace Yeo"); same((b["rev"], ES.load(pub)["rev"]), (2, 2))


@t
def a_save_from_an_older_copy_is_refused():
    pub = F.sample_pub()
    a = ES.save(dict(backups=["Mr Ivan Lee"]), pub, "Ms Grace Yeo")
    ES.save(dict(a, chiefs=["Mr Ben Ong"]), pub, "Mr Ben Ong")
    raw = store.read_json(ES.PATH)
    said = raises(ES.Changed, lambda: ES.save(dict(a, never=["Ms Chloe Tan"]), pub, "Ms Grace Yeo"))
    same(said, f"The exam settings were changed by Mr Ben Ong, {raw['saved_at']}, since you opened them. Reload to carry on.")
    same(store.read_json(ES.PATH), raw)
    old = {k: v for k, v in a.items() if k != "rev"}                       # a page from before the revision: saved as it always was
    same(ES.save(dict(old, never=["Ms Chloe Tan"]), pub, "Ms Grace Yeo")["rev"], 3)
    for odd in ("3", 3.0, True, [3]): raises(ES.Changed, lambda: ES.save(dict(a, rev=odd), pub, "x"))


@t
def a_change_keeps_what_it_did_not_touch():
    pub = F.sample_pub()
    ES.save(dict(backups=["Mr Ivan Lee"], rooms={"Hall": HALL}), pub, "Ms Grace Yeo")
    before, after = ES.change(lambda s: s["chiefs"].append("Mr Ben Ong"), pub, "Mr Ben Ong")
    same((before["chiefs"], after["chiefs"], after["backups"], after["rooms"], after["rev"], after["saved_by"]), ([], ["Mr Ben Ong"], ["Mr Ivan Lee"], {"Hall": HALL}, 2, "Mr Ben Ong"))
    raises(ValueError, lambda: ES.change(lambda s: None, pub, "x"), "That is how it is already.")
    raises(ValueError, lambda: ES.change(lambda s: s["chiefs"].append("Mr Nobody"), pub, "x"), "Mr Nobody is not on the published timetable or the staff list.")
    same(ES.load(pub), after)


@t
def two_changes_at_once_both_hold():
    pub = F.sample_pub(); names = [n for n, _ in F.TEACHERS]
    ts = [threading.Thread(target=ES.change, args=(lambda s, n=n: s["backups"].append(n), pub, n)) for n in names]
    [x.start() for x in ts]; [x.join() for x in ts]
    got = ES.load(pub); same((sorted(got["backups"]), got["rev"]), (sorted(names), len(names)))


# ---------------------------------------------------------------- what Make needs first
def draft(pub, papers=(("English", "07:50"), ("Pure Chemistry", "10:00")), **kw):
    s = SC.new("exam", "Sec 3 End-of-Year Exam", ["Sec 3"], "2026-10-05", "2026-10-06", "Ms Grace Yeo", pub=pub)
    s.update(papers=[dict(id="p%d" % i, level="Sec 3", subject=sub, paper="Paper 1", minutes=60, date="2026-10-05" if at else None, start=at, who="groups", students=[], together="")
                     for i, (sub, at) in enumerate(papers)], days={"2026-10-05": dict(levels=["Sec 3"], whole=True)})
    s.update(kw)
    return s


def xset(rooms=("3-01", "3-02", "4-01", "Hall"), **kw):
    x = ES.defaults(); x["rooms"] = {n: dict(HALL if n == "Hall" else ROOM) for n in rooms}
    x.update(kw)
    return x


@t
def what_make_needs_first():
    pub, x = F.sample_pub(), xset()
    same(MK.ready(pub, CAL, draft(pub), x), ("", ""))
    none = copy.deepcopy(pub); none["model"]["students"] = []
    same(MK.ready(none, CAL, draft(pub), x), ("students", MK.NO_STUDENTS))
    by_name = draft(pub); by_name["seating"]["order"] = "name"
    kind, said = MK.ready(pub, CAL, by_name, x); same(kind, "names"); assert said.startswith("Seat by name needs")
    clash = draft(pub, (("English", "07:50"), ("Pure Chemistry", "08:00")))
    kind, said = MK.ready(pub, CAL, clash, x); same(kind, "times"); assert said.startswith("Fix the paper times first: "), said


if __name__ == "__main__":
    print(f"{COUNT} making tests passed")
