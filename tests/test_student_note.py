"""Plain-assert tests for the note under students' timetables: .venv/bin/python tests/test_student_note.py"""
import copy, datetime, json, os, pickle, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TELEGRAM_BOT_TOKEN", "HEADS_CODE"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="",
                  COMMITTEE_CODE=secrets.token_hex(4), TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
sys.path.insert(0, ROOT)
import app as A, store, students, history as H  # noqa: E402
from relief import lessons as LS, settings as RS  # noqa: E402
from specials import files as SF  # noqa: E402
from specials_fixture import school, sp, approve_now, CAL, MAKER  # noqa: E402
from ttgen import export as E  # noqa: E402

students.FILES_WAIT = 3600      # no test starts a remake by accident
WORDS = "Students who do not attend MTL lessons in school (including students exempted from MTL, students taking NTIL and MTL-in-lieu) will have self-study periods during the scheduled MTL lessons."
PUB = school(); M = PUB["model"]
M.update(generated="30 Sep 2026", planned={}, notes=[], status=None, room_cap={r["name"]: 1 for r in M["rooms"]},
         subjects={s: dict(short=s[:4], color=i, dept="") for i, s in enumerate(sorted({x["subject"] for x in M["lessons"]}))})
M["checks"] = E.check_model(M)
MON = "2026-10-05"
LS.today = A._exams_today = lambda: datetime.date(2026, 10, 1)

def publish(**meta):
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(M, f)
    store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at="30 Sep 2026, 10:00", files={}, files_look=E.LOOK, **meta))
    os.makedirs(os.path.dirname(RS.PATH), exist_ok=True); store.write_json(RS.PATH, dict(calendar=CAL))
    store._cache.update(stamp=None, value=None)

def client(**keys):
    c = A.app.test_client()
    with c.session_transaction() as s: s.update(**keys)
    return c

COUNT = 0
def t(f):
    global COUNT
    if os.path.exists(store.STUDENT_NOTE): os.remove(store.STUDENT_NOTE)
    publish(); f(); COUNT += 1
    return f

def note_of(r): return json.loads(r.get_data(as_text=True).split("const DATA = ", 1)[1].split(", NAMES = ", 1)[0]).get("note")

class Rec:
    def __init__(self): self.calls = []
    def __getattr__(self, name): return lambda *a, **k: self.calls.append((name, a))

def drawn(m, v): c = Rec(); E.draw_page(c, m, v); return [a for n, a in c.calls if n == "drawString"]

@t
def the_words_are_there_from_the_start():
    assert store.student_note() == WORDS and store.published()["model"]["student_note"] == WORDS

@t
def the_note_is_tidied_and_can_be_cleared():
    assert store.save_student_note("  Note:  One\n two\t three ") == "One two three" == store.student_note()
    assert store.save_student_note(" \n ") == "" == store.student_note() and store.published()["model"]["student_note"] == ""
    assert store.save_student_note("x" * store.NOTE_MOST)
    try: store.save_student_note("x" * (store.NOTE_MOST + 1))
    except ValueError as e: assert str(e) == store.NOTE_LONG
    else: raise AssertionError("too long was taken")
    assert store.student_note() == "x" * store.NOTE_MOST

@t
def only_class_and_student_views_have_it():
    m = store.published()["model"]; s = m["students"][0]
    assert E.class_view(m, "3A")["note"] == E.student_view(m, s)["note"] == E.custom_view(m, "3A", [])["note"] == WORDS
    assert "note" not in E.teacher_view(m, m["teachers"][0]["name"]) and "note" not in E.room_view(m, m["rooms"][0]["name"])
    bare = dict(m, student_note=""); assert "note" not in E.class_view(bare, "3A") and "note" not in E.html_data(bare)
    assert drawn(bare, E.class_view(bare, "3A")) == drawn(M, E.class_view(M, "3A"))

@t
def every_page_shows_the_note_and_a_change_at_once():
    com = client(role="committee"); stu = client(role="student"); own = client(role="personal", sid=M["students"][0]["id"])
    pages = [(com, "/timetable"), (stu, "/timetable"), (own, "/me")]
    for c, u in pages: r = c.get(u); assert r.status_code == 200 and note_of(r) == WORDS, u
    store.save_student_note("</script><b>x</b>")
    for c, u in pages: assert "</script><b>x" not in c.get(u).get_data(as_text=True)
    store.save_student_note("New words")
    for c, u in pages: assert note_of(c.get(u)) == "New words", u
    store.save_student_note("")
    for c, u in pages: assert note_of(c.get(u)) is None, u

@t
def a_week_with_a_special_timetable_has_it_too():
    SF.save(approve_now(sp(PUB, "Orientation week", {"classes": ["3A"]})), MAKER)
    m = store.published().on(MON)["model"]; assert m is not store.published()["model"] and m["student_note"] == WORDS
    store.save_student_note("Other"); assert store.published().on(MON)["model"]["student_note"] == "Other"

@t
def the_printout_keeps_a_long_note_clear_of_the_rest():
    for days in (len(M["days"]), 10):
        for text in (WORDS, ("word " * 120).strip()):
            m = copy.deepcopy(M); m["student_note"] = text; v = E.class_view(m, "3A")
            v["legend"] = [dict(color=0, label=f"S{i}", text="Subject · Teacher name · Room " * 6) for i in range(40)]   # far more than fits
            calls = drawn(m, v); at = next(i for i, a in enumerate(calls) if a[2] == "Note:"); y0 = calls[at][1]
            rest = [a for a in calls[at + 1:] if a[2] != "Striped bands are breaks."]
            assert " ".join(a[2] for a in rest) == text, "whole, in order"
            assert all(a[1] > 20 for a in rest) and min(a[1] for a in calls[:at]) > y0 + 5, "above the footer's line, under the legend"
            assert E.pdf_bytes(m, v)[:4] == b"%PDF"

@t
def the_books_are_stale_until_made_with_the_note():
    assert store.files_stale(store.published()["meta"]), "a publish from before the note"
    publish(files_note=WORDS); assert not store.files_stale(store.published()["meta"])
    store.save_student_note("New"); assert store.files_stale(store.published()["meta"])
    store.save_student_note(""); publish(); assert not store.files_stale(store.published()["meta"]), "no note and files that never had one"

@t
def a_change_while_the_books_are_made_makes_them_again():
    real, seen = store.export_all, []
    def fake(m, out, log=None):
        seen.append(m["student_note"])
        if len(seen) == 1: store.save_student_note("Second")
        for f in ("a.xlsx", "a.html", "a.zip", "a.sqlite"): open(os.path.join(out, f), "w").close()
        return dict(excel="a.xlsx", html="a.html", pdf_zip="a.zip", db="a.sqlite", pdf_books=[])
    store.export_all = fake
    try: assert store.remake_files() is False and store.files_stale(store.published()["meta"]); assert store.remake_files() is True
    finally: store.export_all = real
    assert seen == [WORDS, "Second"] and not store.files_stale(store.published()["meta"])

@t
def an_admin_saves_it_with_a_history_line():
    real = A.by, A.app.view_functions["admin_student_note_save"], students.schedule_files; asked = []
    students.schedule_files = lambda: asked.append(1)
    def post(body):
        with A.app.test_request_context(json=body, method="POST"):
            out = real[1].__wrapped__(); r = A.app.make_response(out); return r.status_code, r.get_json()
    A.by = lambda: dict(by="Ms Ada Lim", **{"as": "Ms Ada Lim"})
    try:
        assert post(dict(text="Fresh words")) == (200, dict(text="Fresh words", most=store.NOTE_MOST)) and asked == [1]
        e = H.read(kinds=["account"], limit=1)[0]; assert e["text"] == "Changed the note under students' timetables" and e["changes"][0]["now"] == "Fresh words", e
        assert post(dict(text="Fresh words"))[0] == 200 and asked == [1] and len(H.read(kinds=["account"], limit=9)) == 1, "nothing changed: no line, no remake"
        assert post(dict(text=5))[0] == 400 and post(dict(text="x" * 601)) == (400, dict(error=store.NOTE_LONG)) and store.student_note() == "Fresh words"
        assert post(dict(text=""))[1]["text"] == "" and H.read(kinds=["account"], limit=1)[0]["text"] == "Removed the note under students' timetables"
    finally: A.by, students.schedule_files = real[0], real[2]
    for c in (client(role="teacher"), client(role="student"), client(role="committee")): r = c.post("/api/admin/student-note", json=dict(text="No")); assert r.status_code in (401, 403) and store.student_note() == "", r.status_code

print(f"{COUNT} note tests passed")
