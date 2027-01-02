"""Plain-assert tests for the reliefs shown on the published timetable (relief/onpage.py): .venv/bin/python tests/test_relief_onpage.py.
The made-up school is test_relief_hubmine.py's."""
import os
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_relief_hubmine.py")
_src = open(_f, encoding="utf-8").read()
exec(compile(_src[:_src.index("\n@t\n")], _f, "exec"))
import copy, io, logging  # noqa: E402
from relief import onpage as OP  # noqa: E402

date = datetime.date.fromisoformat
def W(a=MON12, b="2026-10-16", shown=PUB, links=None): return OP.rows(PUB, shown, RS.load(PUB), date(a), date(b), NOW[0], links)
def at(shown, day, p, who): return next(i for i, x in enumerate(shown["model"]["lessons"]) if who in x["teachers"] and x["d"] == DAYS.index(day) and x["p"] == p)

@t
def a_sent_out_relief_is_one_row():
    r = ask(); send(r, K2)
    assert W() == [dict(date=TUE13, d=DAYS.index(TUE), p=2, n=2, start="09:00", end="10:00", rows=[at(PUB, TUE, 2, EVE)], kind="relief",
                        absent=EVE, relief=FAY, lesson="1C Science", room="R1", combined="")]

@t
def nothing_before_it_reaches_them():
    r = ask(); pick(r, K2); assert W() == []
    CV.approve(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert W() == []
    NOW[0] = "2026-10-12T21:00:00+08:00"; CV.send_out(r["id"], K2, FAY, TIM, PUB, RS.load(PUB)); assert W() == []
    NOW[0] = "2026-10-13T07:00:00+08:00"; assert [v["relief"] for v in W()] == [FAY]

@t
def never_the_reason():
    r = ask(); send(r, K2); got = W(); assert len(got) == 1
    text = json.dumps(got); assert "private" not in text.lower() and "Medical" not in text, text

@t
def only_its_own_week():
    r = ask(); send(r, K2); assert len(W()) == 1 and len(W(TUE13, TUE13)) == 1
    assert W("2026-10-05", "2026-10-09") == [] and W("2026-10-19", "2026-10-23") == []

@t
def a_date_that_is_no_school_day_is_left_out():
    r = ask(); send(r, K2); assert len(W()) == 1
    store.write_json(RS.PATH, dict(calendar=dict(CAL, holidays=[dict(start=TUE13, end=TUE13, name="Closed")]), heads=HEADS))
    try: assert W() == []
    finally: store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))

@t
def asked_to_change_still_shows():
    r = ask(); send(r, K2); CV.ask_change(r["id"], K2, "Busy", FAY)
    assert [v["relief"] for v in W()] == [FAY] and "Busy" not in json.dumps(W())

@t
def cancelled_or_stopped_is_left_out():
    class Stops:
        def stopped(self, x): return "An exam" if x["key"] == K2 else ""
    r = ask(); send(r, K2); assert len(W()) == 1
    assert W(links=Stops()) == []
    AB.cancel(r["id"], "Back", EVE); assert W() == []

@t
def a_split_lesson_has_a_row_a_part():
    r = ask(); CV.split(r["id"], K2, 3, TIM); send(r, K2 + "#1")
    got = W(); assert len(got) == 1, got
    assert (got[0]["p"], got[0]["n"], got[0]["start"], got[0]["end"], got[0]["rows"]) == (3, 1, "09:30", "10:00", [at(PUB, TUE, 2, EVE)]), got
    send(r, K2 + "#0", TIM); assert [(v["p"], v["n"], v["relief"]) for v in W()] == [(2, 1, TIM), (3, 1, FAY)]

@t
def self_study_is_said():
    r = ask(); AB.set_self_study(r["id"], K2, TIM, team=True, pub=PUB)
    assert W() == [dict(date=TUE13, d=DAYS.index(TUE), p=2, n=2, start="09:00", end="10:00", rows=[at(PUB, TUE, 2, EVE)], kind="self",
                        absent=EVE, relief="", lesson="1C Science", room="R1", combined="")]

@t
def self_study_after_a_split_is_one_row_of_the_whole_lesson():
    r = ask(); CV.split(r["id"], K2, 3, TIM); AB.set_self_study(r["id"], K2, TIM, team=True, pub=PUB)
    assert [(v["kind"], v["p"], v["n"], v["start"], v["end"]) for v in W()] == [("self", 2, 2, "09:00", "10:00")]

@t
def combined_names_the_room():
    # Sam's 2A is in the second of the lesson's two periods, so that part is the one combined; in a room of its own, to tell it from the class's
    sams = PUB["model"]["lessons"][at(PUB, TUE, 3, SAM)]; sams["room"] = "Lab 1"
    try:
        r = ask(); CV.split(r["id"], K2, 3, TIM); k = K2 + "#1"
        CV.change(r["id"], k, SAM, TIM, PUB, RS.load(PUB), combine=True); CV.send_out(r["id"], k, SAM, TIM, PUB, RS.load(PUB))
        x, c = CV.find(AB.load(r["id"]), k)
        got = W(); assert len(got) == 1, got
        assert got[0]["combined"] == CV.with_whom(c) == "2A Science, Lab 1" and got[0]["room"] == CV.room(x, c) == "Lab 1", got
        assert got[0]["relief"] == SAM and got[0]["lesson"] == "1C Science", got
    finally: sams["room"] = "R1"

@t
def combined_with_a_lesson_that_is_stopped_is_left_out():
    """Sam's own lesson does not happen: the app says the relief no longer holds (cover.holds), and the page says no relief"""
    own = key(SAM, 3)
    class Stops:
        which = own
        def stopped(self, x): return "An exam" if x["key"] == self.which else ""
        def busy(self, *a): return ""
    r = ask(); CV.split(r["id"], K2, 3, TIM); k = K2 + "#1"; send(r, K2 + "#0", FAY)
    CV.change(r["id"], k, SAM, TIM, PUB, RS.load(PUB), combine=True); CV.send_out(r["id"], k, SAM, TIM, PUB, RS.load(PUB))
    def holds(links): r2 = AB.load(r["id"]); return CV.holds(PUB, RS.load(PUB), AB.all_records(), r2, *CV.find(r2, k), links=links)
    assert [v["relief"] for v in W(links=Stops())] == [FAY] and not holds(Stops()), W(links=Stops())
    Stops.which = key(SAM, 3, MON12); assert [v["relief"] for v in W(links=Stops())] == [FAY, SAM] and holds(Stops()), "another lesson of Sam's"

@t
def a_lesson_that_moved_marks_nothing():
    r = ask(); send(r, K2); was = W()[0]; assert was["rows"]
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, TUE, 2, EVE)]["p"] = 9
    assert W(shown=shown) == [dict(was, rows=[])]
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, TUE, 2, EVE)]["teachers"] = [SAM]
    assert W(shown=shown) == [dict(was, rows=[])], "the same lesson, no longer theirs"

@t
def the_other_weeks_lesson_is_not_marked():
    """its key would match once its length did, since the key takes the date's own day name: only its day keeps it out"""
    r = ask(); send(r, K2)
    shown = copy.deepcopy(PUB); shown["model"]["lessons"][at(PUB, ODD_TUE, 2, EVE)]["n"] = 2
    assert [v["rows"] for v in W(shown=shown)] == [[at(PUB, TUE, 2, EVE)]]

@t
def in_order_of_date_period_and_name():
    r = ask(dates=(MON12, TUE13)); CV.split(r["id"], K2, 3, TIM); send(r, K2 + "#0"); send(r, K2 + "#1"); send(r, key(EVE, 8, MON12))
    s = ask(teacher=SAM); send(s, key(SAM, 3), TIM)
    assert [(v["date"], v["p"], v["absent"]) for v in W()] == [(MON12, 8, EVE), (TUE13, 2, EVE), (TUE13, 3, EVE), (TUE13, 3, SAM)]
    a = ask(teacher=ANN); AB.set_self_study(a["id"], key(ANN, 4), TIM, team=True, pub=PUB)
    b = ask(teacher=CAY); AB.set_self_study(b["id"], key(CAY, 7), TIM, team=True, pub=PUB)
    assert [(v["p"], v["absent"]) for v in W(TUE13, TUE13)] == [(2, EVE), (3, EVE), (3, SAM), (4, ANN), (7, CAY)]

@t
def a_file_that_cannot_be_read_raises_and_is_named_by_its_id():
    r = ask(); send(r, K2); was = W(); assert len(was) == 1
    bad = os.path.join(AB.DIR, "bad77.json")
    for text in ("{", "[]", '{"id": "other", "teacher": "Eve Teacher"}'):
        with open(bad, "w") as f: f.write(text)
        try: W()
        except OP.Unread as e: assert str(e) == "absence bad77" and e.ids == ["bad77"], str(e)
        else: raise AssertionError("passed over: " + text)
    os.remove(bad); assert W() == was

@t
def an_unreadable_lesson_raises():
    r = ask(); send(r, K2); assert len(W()) == 1
    AB._save(dict(AB.load(r["id"]), lessons=[None]))
    try: W()
    except Exception: return
    raise AssertionError("passed over")

# ------------------------------------------------------------------------------------------------ serving them (app.py)
STAMP = "2026-10-01T08:00:00+08:00"
PUB["meta"]["published_at"] = STAMP
RELIEFS, NOSTORE = "/api/timetable/reliefs", "private, no-store"
def sent(): r = ask(); send(r, K2); return r
def reliefs(c, query=""): return c.get(RELIEFS + query)
def day(c, iso=TUE13, query=""): return c.get(f"/api/day?date={iso}{query}")
def with_session(**keys):
    c = A.app.test_client()
    with c.session_transaction() as q: q.update(keys)
    return c

@contextlib.contextmanager
def patched(obj, name, value):
    old = getattr(obj, name); setattr(obj, name, value)
    try: yield
    finally: setattr(obj, name, old)

@contextlib.contextmanager
def logged():
    """everything the app logs, traceback and all, as text, and kept off the test's own output"""
    buf = io.StringIO()
    with patched(A.app.logger, "handlers", [logging.StreamHandler(buf)]), patched(A.app.logger, "propagate", False): yield buf

def broken(*a, **k): raise ValueError("Eve Teacher's absence is damaged")

@t
def a_teacher_signed_in_gets_the_week():
    sent(); r = reliefs(as_(SAM))
    assert r.status_code == 200, (r.status_code, r.get_data(as_text=True))
    assert r.headers["Cache-Control"] == NOSTORE
    assert r.get_json() == {"published_at": STAMP, "from": MON12, "to": "2026-10-16", "reliefs": W()}, r.get_json()
    assert [v["relief"] for v in r.get_json()["reliefs"]] == [FAY]
    assert reliefs(as_(SAM), "?published_at=" + STAMP.replace("+", "%2B")).status_code == 200

@t
def a_weekend_gives_the_coming_week():
    NOW[0] = "2026-10-10T09:00:00+08:00"; j = reliefs(as_(SAM)).get_json()
    assert (j["from"], j["to"]) == (MON12, "2026-10-16"), j

@t
def a_week_asked_for_is_the_week_given():
    sent()
    j = reliefs(as_(SAM), "?on=2026-10-21").get_json()
    assert (j["from"], j["to"], j["reliefs"]) == ("2026-10-19", "2026-10-23", []), j
    assert reliefs(as_(SAM), "?on=" + TUE13).get_json()["reliefs"] == W()
    assert reliefs(as_(SAM), "?on=soon").status_code == 400

@t
def shared_codes_and_students_get_none():
    sent(); asked = []
    def rows(*a, **k): asked.append(1); return []
    with patched(OP, "rows", rows):
        for role in ("committee", "head", "teacher", "student"):
            c = with_session(role=role)
            r = reliefs(c)
            assert (r.status_code, r.get_json()) == (403, {"error": "Sign in with your own code or password to see reliefs."}), (role, r.status_code, r.get_json())
            assert r.headers["Cache-Control"] == NOSTORE
            d = day(c)
            assert d.status_code == 200 and "reliefs" not in d.get_json(), (role, d.status_code, d.get_json())
        # a student's own code (or a student from the hub: the same session), nobody, and a person who is switched off
        for who, c in (("student", with_session(role="personal", sid="S1")), ("nobody", A.app.test_client()), ("off", as_(OFF))):
            for r in (reliefs(c), day(c)):
                assert r.status_code == 401 and "reliefs" not in r.get_json() and FAY not in r.get_data(as_text=True), (who, r.status_code, r.get_json())
    assert asked == [], "the reliefs are not even read for them"

@t
def every_way_of_signing_in_by_name_is_told():
    """a personal code is covered above (as_); also a password, the hub and a session from before accounts"""
    sent(); AP.update(lambda d: d["people"][SAM].update(pw="x"))
    try:
        n, exp = AP.record(AP.load(), SAM)["n"], 2 ** 40
        os.environ["HUB_API_URL"] = "https://hub.example.test"
        for keys in (dict(who=SAM, via="password", n=n, exp=exp), dict(who=SAM, via="hub", n=n, exp=exp), dict(role="staff", who=SAM, n=n)):
            c = with_session(**keys)
            assert [v["relief"] for v in reliefs(c).get_json()["reliefs"]] == [FAY], keys
            assert [v["relief"] for v in day(c).get_json()["reliefs"]] == [FAY], keys
    finally:
        os.environ.pop("HUB_API_URL", None); AP.update(lambda d: d["people"][SAM].pop("pw", None))

@t
def the_day_carries_its_reliefs():
    sent(); r = day(as_(SAM))
    assert r.status_code == 200 and r.headers["Cache-Control"] == NOSTORE, (r.status_code, r.headers.get("Cache-Control"))
    assert r.get_json()["reliefs"] == W(TUE13, TUE13) and [v["relief"] for v in r.get_json()["reliefs"]] == [FAY], r.get_json()
    assert day(as_(SAM), WED14).get_json()["reliefs"] == []

@t
def unreadable_says_so():
    sent()
    with patched(OP, "rows", broken), logged() as log:
        r = reliefs(as_(SAM))
        assert (r.status_code, r.get_json()) == (503, {"error": A.RELIEFS_UNREAD}), (r.status_code, r.get_json())
        assert A.RELIEFS_UNREAD == "Reliefs could not be loaded, so they are not shown." and r.headers["Cache-Control"] == NOSTORE
        d = day(as_(SAM))
        assert d.status_code == 200 and "reliefs" in d.get_json() and d.get_json()["reliefs"] is None and d.get_json()["day"] == TUE, d.get_json()
    text = log.getvalue()
    assert text.count("ValueError") == 2 and "Eve" not in text and "Traceback" not in text, text

def _damaged():
    r = sent()
    AB._save(dict(AB.load(r["id"]), lessons=[None]))
    assert reliefs(as_(SAM)).status_code == 503 and day(as_(SAM)).get_json()["reliefs"] is None
    os.remove(os.path.join(AB.DIR, r["id"] + ".json"))
    with open(os.path.join(AB.DIR, "bad77.json"), "w") as f: f.write("{")
    assert reliefs(as_(SAM)).status_code == 503 and day(as_(SAM)).get_json()["reliefs"] is None

@t
def a_damaged_file_or_lesson_says_so_too():
    """the log says which files cannot be read; of a damaged lesson, the fault's type alone"""
    with logged() as log: _damaged()
    lines = log.getvalue().splitlines(); assert len(lines) == 4 and "bad77" not in lines[0] + lines[1], lines
    for line in lines[2:]: assert line.endswith("(Unread: bad77)") and "Eve" not in line, line

@t
def no_terms_is_no_reliefs():
    store.write_json(RS.PATH, dict(calendar=dict(CAL, terms=[]), heads=HEADS))
    try:
        with patched(OP, "rows", broken):
            r = reliefs(as_(SAM))
            assert r.status_code == 200 and r.get_json()["reliefs"] == [], r.get_json()
    finally: store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))

@t
def a_settings_file_that_cannot_be_read_says_so():
    """it loads as the defaults, which have no terms: that must not pass for a week with no reliefs"""
    sent()
    try:
        for text in ("{", "[]", ""):
            with open(RS.PATH, "w") as f: f.write(text)
            with logged() as log: r = reliefs(as_(SAM))
            assert (r.status_code, r.get_json()) == (503, {"error": A.RELIEFS_UNREAD}), (text, r.status_code, r.get_json())
            assert "ValueError" in log.getvalue(), log.getvalue()
            d = day(as_(SAM))
            assert (d.status_code, d.get_json()) == (409, {"error": A.NO_DAY_CAL}), "the day's own answer, as before"
        os.remove(RS.PATH)
        r = reliefs(as_(SAM))
        assert r.status_code == 200 and r.get_json()["reliefs"] == [], "no file yet: nothing is set, so nothing to show"
    finally: store.write_json(RS.PATH, dict(calendar=CAL, heads=HEADS))

@t
def exams_that_cannot_be_read_count_as_none():
    """and are logged by the fault's type alone: its message may name a teacher"""
    class ExamsDamaged(Exception): pass
    def damaged(*a, **k): raise ExamsDamaged("Eve Teacher's duty cannot be read")
    sent()
    for ask_for in (reliefs, day):
        with patched(A.relief_web, "_links", damaged), logged() as log:
            assert [v["relief"] for v in ask_for(as_(SAM)).get_json()["reliefs"]] == [FAY]
        text = log.getvalue()
        assert "ExamsDamaged" in text and "Eve" not in text and "Traceback" not in text, text

@t
def one_date_for_the_timetable_and_its_week():
    """asked at midnight as Friday ends: the rows' lessons and the week's dates are of the same week"""
    laid = copy.deepcopy(PUB); laid["model"]["lessons"].insert(0, L(MON, 1, 1, "2D", "Art", ROB))
    class Book(store.Timetables):
        def on(self, d): return laid if str(d)[:10] <= "2026-10-18" else self.main
    sent(); c = as_(SAM); days = [datetime.date(2026, 10, 16)]
    def today(): return days.pop() if days else datetime.date(2026, 10, 17)     # Friday once, then Saturday, which shows the next week
    with patched(A.store, "published", lambda: Book(PUB)), patched(LS, "today", today):
        j = reliefs(c).get_json()
    assert (j["from"], j["to"]) == (MON12, "2026-10-16") and [v["rows"] for v in j["reliefs"]] == [[at(laid, TUE, 2, EVE)]], j

@t
def another_publish_is_refused():
    r = reliefs(as_(SAM), "?published_at=old")
    assert (r.status_code, r.get_json()) == (409, {"error": A.REPUBLISHED, "published_at": STAMP}), (r.status_code, r.get_json())
    assert r.headers["Cache-Control"] == NOSTORE

@t
def nothing_published():
    c = as_(SAM)
    with patched(A.store, "published", lambda: None):
        r = reliefs(c)
        assert (r.status_code, r.get_json()) == (409, {"error": A.NO_EXAMS_PUB}), (r.status_code, r.get_json())

@t
def the_rows_are_those_of_the_timetable_the_page_shows():
    """a week with something laid over the main timetable: the indexes are into that week's lessons, not the main ones"""
    laid = copy.deepcopy(PUB); laid["model"]["lessons"].insert(0, L(MON, 1, 1, "2D", "Art", ROB))
    class Book(store.Timetables):
        def on(self, d): return laid if str(d)[:10] <= "2026-10-16" else self.main
    sent(); book = Book(PUB); c = as_(SAM)
    want = [at(laid, TUE, 2, EVE)]
    assert want != [at(PUB, TUE, 2, EVE)]
    with patched(A.store, "published", lambda: book):
        for query in ("", "?on=" + MON12):
            assert reliefs(c, query).get_json()["reliefs"][0]["rows"] == want, query
        assert day(c).get_json()["reliefs"][0]["rows"] == want

@t
def the_kept_page_holds_no_relief():
    page = copy.deepcopy(PUB)
    page["model"].update(generated="", times=[], grid={}, cgrid={}, levels=[], classes=[], students=[], subjects={}, rooms=[], room_cap={}, notes=[],
                         checks=dict(ok=True, problems=[], after_school=[]))
    page["model"]["school"]["timetable"] = "Timetable"
    for i, x in enumerate(page["model"]["lessons"]): x.update(id=i, block="", ext=False)
    page["model"]["subjects"] = {k: dict(short=k, color=0, dept="") for k in ("Science", "Maths")}
    with patched(A.store, "published", lambda: page):
        clients = (as_(SAM), with_session(role="student"))
        def pages():
            got = [c.get("/timetable") for c in clients]
            assert [r.status_code for r in got] == [200, 200], [r.status_code for r in got]
            return [r.get_data(as_text=True) for r in got]
        before = pages(); kept = dict(page["views"]); assert kept and all(FAY in x for x in before)
        page["views"].clear(); sent()
        assert [v["relief"] for v in reliefs(clients[0]).get_json()["reliefs"]] == [FAY], "sent out, and served"
        after = pages()
        assert [x.count(FAY) for x in after] == [x.count(FAY) for x in before] and after == before and page["views"] == kept

print(f"{COUNT} reliefs on the page tests passed")
