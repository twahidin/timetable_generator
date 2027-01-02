"""Plain-assert tests: every route checks a right, for every kind of session (accounts stage 1).
.venv/bin/python tests/test_routes.py"""
import datetime, hashlib, html, itertools, json, os, pickle, re, secrets, sys, tempfile, time, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp()
CODES = {k: secrets.token_hex(4) for k in ("COMMITTEE_CODE", "TEACHER_CODE", "STUDENT_CODE", "HEADS_CODE")}
for k in ("ADMIN_RECOVERY_CODE", "ANTHROPIC_API_KEY", "AI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TYPED_REQUEST_MODEL", "AI_MODEL", "TELEGRAM_BOT_TOKEN"): os.environ.pop(k, None)
os.environ.update(DATA_DIR=DATA, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", **CODES)
sys.path.insert(0, ROOT)
import app as A, history as H, store, sync  # noqa: E402
from accounts import passwords as PW, people as P, rights as R  # noqa: E402
from relief import links as TL, people as RP, tg, tgdb  # noqa: E402
from ttgen.samples import secondary  # noqa: E402

def no_network(*a, **k): raise AssertionError("a test reached the network")
tg._send = no_network
from plan import ai as _plan_ai  # noqa: E402
def _no_real_client(): raise AssertionError("a test tried to build the real AI client")
_plan_ai._client = _no_real_client

AGAIN = {"error": "Please sign in again."}
GREY = "Sign in with your password to open this."
TOMORROW = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
YESTERDAY = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()

# made-up people: four on the published timetable, four added by name
TINA, HAL, RIA, ELI = "Ms Tina Teo", "Mr Hal Ong", "Ms Ria Tan", "Mr Eli Ng"
CORA, ADA, LEE, EVE = "Ms Cora Lim", "Ms Ada Koh", "Mr Lee Chua", "Mdm Eve Sim"
MAX = "Mr Max Ho"   # a teacher added by name whose Exam committee tick ended yesterday
TEACHERS = [dict(name=TINA, dept="SC"), dict(name=HAL, dept="SC", role="HOD"), dict(name=RIA, dept="MA"), dict(name=ELI, dept="EL")]
PW_HASH = PW.hash_pw(secrets.token_hex(8))   # a password session ends when its record holds no password
RECORDS = {HAL: dict(group="hod", depts=["SC", "MA"], username="hal.ong", pw=PW_HASH),
           RIA: dict(extras=dict(relief=True, exams=None, admin=False)),
           ELI: dict(extras=dict(relief=False, exams=TOMORROW, events=None, admin=False)),
           CORA: dict(group="executive", added=True, username="cora.lim", pw=PW_HASH, extras=dict(timetable=True, relief=False, exams=None, admin=False)),
           ADA: dict(group="committee", added=True, username="ada.koh", pw=PW_HASH, extras=dict(relief=False, exams=None, admin=True)),   # the old shape: still an admin
           LEE: dict(group="leader", added=True, username="lee.chua", pw=PW_HASH),
           EVE: dict(group="executive", added=True),
           MAX: dict(group="teacher", added=True, extras=dict(relief=False, exams=YESTERDAY, admin=False))}

def publish():
    """what store.published() reads: a fake school with the teachers, one class and one student"""
    pub = RP.fake_pub(TEACHERS)
    pub["meta"].update(published_at="1 Nov 2026, 09:00", ok=True)
    pub["model"].update(classes=[dict(name="1A", level="Sec 1")], class_ix={}, teacher_ix={}, room_ix={}, students=[dict(id="S001", name="Sam Student", cls="1A")])
    pub["model"]["school"]["timetable"] = "2027 Timetable"
    os.makedirs(store.PUB, exist_ok=True)
    with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(pub["model"], f)
    store.write_json(os.path.join(store.PUB, "meta.json"), pub["meta"])
    store._cache.update(stamp=None, value=None)
    views = store.published()["views"]   # the pages already made, so no page is rendered from the fake model
    for mode, home in itertools.product(("committee", "teacher", "student"), (None, "/", "/home", "/relief")):
        views[("view", mode, home)] = f"the {mode} page {home}"
    views[("view", "teacher", "/home", "myviews", "load")] = "the head's page /home"   # a head's is a page of its own (My views, and the teachers' load)
    for home in ("/home", None): views[("view", "teacher", home, "load")] = f"the load page {home}"   # management and the committee: the teachers' load

publish()
P.update(lambda d: [d["people"].setdefault(n, {}).update(r) for n, r in RECORDS.items()])

def person(name, via):
    s = dict(who=name, via=via, n=0)
    if via == "password": s["exp"] = time.time() + 3600
    return s

BASE = {"timetable", "files", "relief"}
# every kind of session, and the rights it must hold (worked out here by hand, not by the app)
KINDS = {
    "nobody": ({}, set()),
    "shared committee": (dict(role="committee"), {"committee", "setup", "timetable", "files", "history", "codes", "relief.settings", "relief.save", "options", "options.manage"}),
    "shared head": (dict(role="head"), {"setup", "timetable", "files"}),
    "shared teacher": (dict(role="teacher"), {"timetable", "files"}),
    "shared student": (dict(role="student"), {"timetable"}),
    "personal student": (dict(role="personal", sid="S001"), {"own"}),
    "committee by password": (person(CORA, "password"), BASE | {"absence.own", "codes.look", "relief.settings", "relief.save", "committee", "setup", "history", "codes", "history.own", "options", "options.manage"}),
    "committee by code": (person(CORA, "code"), BASE | {"absence.own", "codes.look", "relief.settings", "relief.save", "history.own"}),
    "hod by password": (person(HAL, "password"), BASE | {"codes.look", "staff.reset", "relief.view", "relief.plan", "relief.settings", "setup", "history.dept", "history.own", "views"}),
    "hod by code": (person(HAL, "code"), BASE | {"codes.look", "relief.view", "relief.plan", "relief.settings", "history.own"}),
    "leader by password": (person(LEE, "password"), BASE | {"codes.look", "relief.view", "relief.plan", "relief.settings", "history.own"}),
    "teacher by code": (person(TINA, "code"), BASE | {"codes.look", "history.own"}),
    "executive by code": (person(EVE, "code"), {"codes.look", "timetable", "files", "history.own", "absence.own"}),
    "teacher on the relief team": (person(RIA, "code"), BASE | {"codes.look", "relief.view", "relief.plan", "relief.settings", "relief.save", "relief.team", "history.own"}),
    "teacher on exams until tomorrow": (person(ELI, "code"), BASE | {"codes.look", "exams", "history.own"}),
    "teacher whose exams ended yesterday": (person(MAX, "code"), BASE | {"codes.look", "history.own"}),
    "admin by password": (person(ADA, "password"), BASE | {"absence.own", "codes.look", "relief.settings", "relief.save", "committee", "setup", "history", "codes", "admin", "history.own", "options", "options.manage"}),
    "admin by code": (person(ADA, "code"), BASE | {"absence.own", "codes.look", "relief.settings", "relief.save", "history.own"}),
    "relief stage 1 session": (dict(role="staff", who=TINA), BASE | {"codes.look", "history.own"}),
}

def client(keys):
    c = A.app.test_client()
    if keys:
        with c.session_transaction() as s: s.update(keys)
    return c

def kept(c):
    with c.session_transaction() as s: return dict(s)

def to_login(r): return r.status_code == 302 and urllib.parse.urlsplit(r.headers["Location"]).path == "/login"

def went(r, where): return r.status_code == 302 and urllib.parse.urlsplit(r.headers["Location"]).path == where

def by_guard(r):
    """the guard's refusal: 401 or 403 with its one sentence on the API, or a redirect to the sign-in page"""
    return (r.status_code in (401, 403) and r.get_json(silent=True) == AGAIN) or to_login(r)

HUB_READ = "/api/hub/relief"   # the hub reads here without a session: its own key header lets it in (the_hub_s_read_refuses_every_kind_without_the_key)
HOOK = "/telegram/hook"   # Telegram posts here without a session: its own secret header lets it in (the_hook_refuses_every_kind_without_the_header)
OPEN = "/relief/open/<tab>"   # a Telegram button: only ever sends on, to the relief page (guarded) or to the hub (tests/test_hub.py)

def walked():
    """every rule of the app the walk covers: all but the static files, the sign-in pages, Telegram's hook and what its buttons open, which have no guard"""
    for rule in A.app.url_map.iter_rules():
        if rule.endpoint == "static" or rule.rule.startswith("/login") or rule.rule in ("/student", "/logout", "/healthz", "/account/password"): continue
        if rule.rule in (HOOK, HUB_READ, OPEN, "/api/hub/lessons", "/api/hub/relief-mine", "/api/hub/rooms", "/api/hub/rooms/change", "/api/hub/rooms/undo"): continue
        yield rule

def walk(rules):
    """each kind of session against each rule: refused by the guard without a right the rule needs, never with one"""
    for kind, (keys, have) in KINDS.items():
        c = client(keys)
        for rule in rules:
            need = set(A.app.view_functions[rule.endpoint]._need)
            url = re.sub(r"<(?:[^:<>]+:)?[^<>]+>", "x", rule.rule)
            for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
                r = c.open(url, method=method, json={})
                if have & need:
                    assert not by_guard(r), (kind, method, url, r.status_code, r.headers.get("Location"), r.get_data(as_text=True)[:200])
                    assert r.status_code != 500, (kind, method, url)
                else:
                    assert by_guard(r), (kind, method, url, r.status_code, r.get_data(as_text=True)[:200])
                r.close()
                assert kept(c) == keys, (kind, method, url, kept(c))   # no route ends a session that still holds

COUNT = 0
def t(f):
    global COUNT
    f(); COUNT += 1
    return f

@t
def every_kind_holds_the_rights_of_the_table():
    for kind, (keys, want) in KINDS.items():
        with A.app.test_request_context():
            A.session.update(keys)
            assert set(A.rights()) == want, (kind, sorted(A.rights()), sorted(want))

@t
def every_route_has_a_guard_and_the_guard_decides():
    rules = list(walked())
    assert len(rules) > 50, len(rules)
    for rule in rules:
        view = A.app.view_functions[rule.endpoint]
        need = getattr(view, "_need", None)
        assert need and set(need) <= A.RIGHTS, (rule.rule, need)
    from ttgen import export as E
    real = E.render_html, E.student_view, E.pdf_bytes          # the walk is about the guards: no page is made from the fake school
    E.render_html, E.student_view, E.pdf_bytes = (lambda *a, **k: "a page"), (lambda *a, **k: {}), (lambda *a, **k: b"%PDF-")
    import students
    real_s = students.update_all, students.status, students.skeleton          # nor can the fake school be compared with a list
    students.update_all, students.status, students.skeleton = (lambda *a, **k: dict(text="")), (lambda *a, **k: dict(published=True)), (lambda *a, **k: dict(stamp="x"))
    try: walk(rules)
    finally: E.render_html, E.student_view, E.pdf_bytes = real; students.update_all, students.status, students.skeleton = real_s

# every guarded endpoint and the rights that open it, written out: a new or changed route must be listed here on purpose
GUARDS = {
    "admin_bulk": ('admin',),
    "admin_first": ('committee',),
    "admin_hub": ('admin',),
    "admin_hub_change": ('admin',),
    "admin_page": ('admin', 'committee'),
    "admin_people": ('admin',),
    "admin_person": ('admin',),
    "admin_reset": ('admin',),
    "admin_remove": ('admin',),
    "admin_shared_off": ('admin',),
    "admin_staff_codes": ('admin',),
    "admin_staff_slips": ('admin',),
    "admin_student_names": ('admin',),
    "admin_student_names_read": ('admin',),
    "admin_students": ('admin',),
    "admin_teachers_whole": ('admin',),
    "admin_student_note": ('admin',), "admin_student_note_save": ('admin',),
    "admin_ways": ('admin',),
    "api_blank": ('committee',),
    "api_student_names": ('setup', 'admin'),
    "api_compare": ('committee',),
    "api_compare_xlsx": ('committee',),
    "api_history": ('history', 'history.dept', 'history.own'),
    "api_today": ('timetable', 'own'),
    "history_back": ('setup', 'admin'),
    "history_download": ('history',),
    "api_sample": ('setup',),
    "build": ('committee',),
    "check_setup": ('committee',),
    "code_slips": ('committee',),
    "codes_csv": ('committee',),
    "compare_page": ('committee',),
    "dl_blank": ('committee',),
    "dl_sample": ('committee',),
    "dl_skill_md": ('committee',),
    "dl_skill_zip": ('committee',),
    "draft_about": ('committee',),
    "draft_ask": ('committee',),
    "draft_board": ('committee',),
    "draft_days": ('committee',),
    "draft_decide": ('committee',),
    "draft_download": ('committee',),
    "draft_fix": ('committee',),
    "draft_fixes": ('committee',),
    "draft_rooms": ('committee',),
    "draft_get": ('committee',),
    "draft_renames": ('committee',),
    "draft_grid": ('committee',),
    "draft_lesson": ('committee',),
    "draft_options": ('committee',),
    "api_options": ('options',),
    "options_list_page": ('options',),
    "option_page": ('options',),
    "api_options_add": ('options.manage',),
    "api_options_draft": ('options.manage',),
    "api_options_rename": ('options.manage',),
    "api_options_delete": ('options.manage',),
    "api_options_download": ('options.manage',),
    "api_options_work": ('options.manage',),
    "api_options_week": ('options',),
    "options_compare_page": ('options',),
    "draft_place": ('committee',),
    "draft_preview": ('committee',),
    "draft_refit_apply": ('committee',),
    "draft_refit_get": ('committee',),
    "draft_refit_preview": ('committee',),
    "draft_refit_start": ('committee',),
    "draft_preview_page": ('committee',),
    "draft_printouts": ('committee',),
    "draft_publish": ('committee',),
    "draft_slots": ('committee',),
    "draft_suggest": ('committee',),
    "draft_undo": ('committee',),
    "draft_version_delete": ('committee',),
    "draft_version_download": ('committee',),
    "draft_version_open": ('committee',),
    "draft_version_save": ('committee',),
    "draft_versions": ('committee',),
    "draft_upload": ('committee',),
    "events_approve": ('committee', 'timetable'),
    "events_away": ('committee', 'timetable'),
    "events_create": ('committee', 'timetable'),
    "events_delete": ('committee', 'timetable'),
    "events_fill": ('committee', 'timetable'),
    "events_get": ('committee', 'timetable'),
    "events_handled": ('committee', 'timetable'),
    "events_in_charge": ('committee', 'timetable'),
    "events_list": ('committee', 'timetable'),
    "events_one_page": ('committee', 'timetable'),
    "events_print": ('committee', 'timetable'),
    "events_put": ('committee', 'timetable'),
    "events_review_get": ('committee', 'timetable'),
    "events_send": ('committee', 'timetable'),
    "events_send_back": ('committee', 'timetable'),
    "events_stand_in_off": ('committee', 'timetable'),
    "events_view": ('committee', 'timetable'),
    "events_who": ('committee', 'timetable'),
    "events_withdraw": ('committee', 'timetable'),
    "exams_approve": ('exams', 'committee'),
    "exams_away": ('exams', 'committee'),
    "exams_create": ('exams', 'committee'),
    "exams_day": ('timetable',),
    "exams_delete": ('exams', 'committee'),
    "exams_download": ('exams', 'committee'),
    "exams_fill": ('exams', 'committee'),
    "exams_get": ('exams', 'committee'),
    "exams_handled": ('exams', 'committee'),
    "exams_home": ('exams', 'committee', 'timetable'),
    "exams_invigilators": ('exams', 'committee'),
    "exams_list": ('exams', 'committee'),
    "exams_make_route": ('exams', 'committee'),
    "exams_me": ('exams', 'committee', 'timetable'),
    "exams_move": ('exams', 'committee'),
    "exams_my_duties": ('timetable',),
    "timetable_my_periods": ('timetable',),
    "timetable_reliefs": ('timetable',),
    "timetable_mine": ('timetable',),
    "exams_my_exams": ('own',),
    "exams_one_page": ('exams', 'committee'),
    "exams_papers_download": ('exams', 'committee'),
    "exams_papers_upload": ('exams', 'committee'),
    "exams_print": ('exams', 'committee'),
    "exams_published_list": ('timetable',),
    "exams_published_print": ('timetable',),
    "exams_put": ('exams', 'committee'),
    "exams_review_get": ('exams', 'committee'),
    "exams_send": ('exams', 'committee'),
    "exams_send_back": ('exams', 'committee'),
    "exams_settings_get": ('exams', 'committee'),
    "exams_settings_page": ('exams', 'committee'),
    "exams_settings_put": ('exams', 'committee'),
    "exams_use_anyway": ('exams', 'committee'),
    "exams_view": ('exams', 'committee'),
    "exams_who": ('exams', 'committee'),
    "exams_withdraw": ('exams', 'committee'),
    "export_printouts": ('committee',),
    "files": ('files',),
    "files": ('files',),
    "get_setup": ('setup',),
    "get_setup_changes": ('setup',),
    "get_setup_copies": ('committee',),
    "history_page": ('history', 'history.dept', 'history.own'),
    "home": ('timetable',),
    "home_later": ('timetable',),
    "import_xlsx": ('committee',),
    "index": ('setup', 'timetable', 'own'),
    "me": ('own',),
    "meta": ('setup',),
    "past_setups": ('committee',),
    # Plan with AI (plan/web.py): whoever may change exams, as the exam pages (the rights are checked again at every step)
    "plan_web.page": ('exams', 'committee'),
    "plan_web.start": ('exams', 'committee'),
    "plan_web.talks": ('exams', 'committee'),
    "plan_web.talk": ('exams', 'committee'),
    "plan_web.say": ('exams', 'committee'),
    "plan_web.paste": ('exams', 'committee'),
    "plan_web.confirm": ('exams', 'committee'),
    "plan_web.ask": ('exams', 'committee'),
    "plan_web.undo": ('exams', 'committee'),
    "plan_web.stop": ('exams', 'committee'),
    "plan_web.close": ('exams', 'committee'),
    # the chat beside the special timetable planner (plan/specialweb.py): as the special timetables' routes; who may change that one is asked inside
    "plan_special_web.talks": ('committee', 'timetable'),
    "plan_special_web.talk": ('committee', 'timetable'),
    "plan_special_web.say": ('committee', 'timetable'),
    "plan_special_web.document": ('committee', 'timetable'),
    "plan_special_web.undo": ('committee', 'timetable'),
    "plan_special_web.stop": ('committee', 'timetable'),
    "plan_special_web.close": ('committee', 'timetable'),
    # the exam planner's calendar (plan/boardweb.py), with or without an AI
    "plan_web.exam_new": ('exams', 'committee'),
    "plan_web.exam_board": ('exams', 'committee'),
    "plan_web.exam_spots": ('exams', 'committee'),
    "plan_web.exam_move": ('exams', 'committee'),
    "plan_web.exam_agree": ('exams', 'committee'),
    "plan_web.exam_together": ('exams', 'committee'),
    "plan_web.exam_wishes": ('exams', 'committee'),
    "plan_web.exam_starts": ('exams', 'committee'),
    "plan_web.exam_fill": ('exams', 'committee'),
    "plan_web.exam_undo": ('exams', 'committee'),
    "plan_web.exam_draft": ('exams', 'committee'),
    "plan_web.exam_draft_state": ('exams', 'committee'),
    "plan_web.exam_draft_stop": ('exams', 'committee'),
    "plan_web.exam_make": ('exams', 'committee'),
    "plan_web.exam_made": ('exams', 'committee'),
    "pdf_custom": ('timetable',),
    "pdf_me": ('own',),
    "pdf_one": ('timetable',),
    "personal_time_choose": ('committee',),
    "personal_time_get": ('committee',),
    "personal_time_save": ('committee',),
    "post_setup_changes": ('setup',),
    "put_setup": ('committee',),
    "read_table": ('committee',),
    "relief_code_slips": ('codes',),
    "relief_codes_csv": ('codes',),
    "relief_home": ('relief', 'absence.own', 'relief.settings'),
    "relief_me": ('relief', 'absence.own'),
    "relief_settings_get": ('relief.settings',),
    "relief_settings_page": ('relief.settings',),
    "relief_settings_put": ('relief.save',),
    "relief_mailweb.email_get": ('relief.save',), "relief_mailweb.email_put": ('relief.save',), "relief_mailweb.email_who": ('relief.save',), "relief_mailweb.email_test": ('relief.save',), "relief_mailweb.email_today": ('relief.save',),
    "relief_clearweb.clear_list": ('relief.save',), "relief_clearweb.clear": ('relief.save',), "relief_clearweb.put_back": ('relief.save',),
    # relief requests (relief/web.py): the guard is relief on every route; the narrower rights (relief.plan, relief.team)
    # are checked inside the routes, with their own sentences, and pinned in RELIEF_INSIDE further down
    "relief_web.acknowledge": ('relief', 'absence.own'),
    "relief_web.cancel": ('relief', 'absence.own'),
    "relief_web.change_preview": ('relief', 'absence.own'),
    "relief_web.change_request": ('relief', 'absence.own'),
    "relief_web.create": ('relief', 'absence.own'),
    "relief_web.download": ('relief', 'absence.own'),
    "relief_web.free": ('relief',),
    "relief_web.lessons": ('relief', 'absence.own'),
    "relief_web.mine": ('relief', 'absence.own'),
    "relief_web.needed": ('relief', 'absence.own'),
    "relief_web.not_needed": ('relief', 'absence.own'),
    "relief_web.one": ('relief', 'absence.own'),
    "relief_web.people": ('relief', 'absence.own'),
    "relief_web.planned": ('relief',),
    "relief_web.planned_csv": ('relief',),
    "relief_web.relief": ('relief',),
    "relief_web.combine": ('relief',), "relief_web.cover_combine": ('relief',), "relief_web.self_study": ('relief',), "relief_web.ntl": ('relief',),
    "relief_web.school_days": ('relief', 'absence.own'),
    "relief_web.seen": ('relief',),
    "relief_web.upload": ('relief', 'absence.own'),
    "relief_web.whats_in": ('relief',),
    "relief_web.work": ('relief', 'absence.own'),
    # the EAS staff's absences, with no relief (relief/awayweb.py; tests/test_relief_away.py)
    **{f"relief_awayweb.{x}": ('relief', 'absence.own') for x in ("mine", "staff", "create", "change", "cancel")}, "relief_awayweb.every": ('relief',),
    # relief stage 3: the relief team's (relief.team inside, in RELIEF_INSIDE) and the relief teacher's (relief plus "this
    # cover is yours", asked inside)
    "relief_web.today": ('relief',), "relief_web.ahead": ('relief',),
    "relief_web.approve": ('relief',),
    "relief_web.approve_all": ('relief',),
    "relief_web.send_out": ('relief',),
    "relief_web.send_out_all": ('relief',),
    "relief_web.change": ('relief',),
    "relief_web.cover_free": ('relief',),
    "relief_web.split": ('relief',),
    "relief_web.join": ('relief',),
    "relief_web.keep": ('relief',),
    "relief_web.fill_now": ('relief',),
    "relief_web.load": ('relief',),
    "relief_web.load_one": ('relief',),
    "relief_web.load_csv": ('relief',),
    "relief_web.covering": ('relief',),
    "relief_web.cover_acknowledge": ('relief',),
    "relief_web.ask_change": ('relief',),
    # teachers' scheduled hours (relief/inweb.py): the relief team's in RELIEF_INSIDE, the others one's own once asked (tests/test_relief_inweb.py)
    "relief_inweb.school_hours": ('relief',),
    "relief_inweb.ask": ('relief',),
    "relief_inweb.send": ('relief',),
    "relief_inweb.ask_change": ('relief',),
    "relief_inweb.open_up": ('relief',),
    "relief_inweb.keep": ('relief',),
    "relief_inweb.look": ('relief',),
    "relief_inweb.confirm": ('relief',),
    "relief_inweb.send_back": ('relief',),
    "relief_inweb.remove": ('relief',),
    "relief_inweb.form_csv": ('relief',),
    "relief_inweb.report_pdf": ('relief',),
    "relief_inweb.read_csv": ('relief',),
    # Telegram (relief/tgweb.py): a person's own link, and connecting the bot (whoever saves the relief settings)
    "relief_tg.status": ('relief', 'absence.own'),
    "relief_tg.code": ('relief', 'absence.own'),
    "relief_tg.unlink_mine": ('relief', 'absence.own'),
    "relief_tg.remind": ('relief',),
    "relief_tg.summary": ('relief',),
    "relief_tg.admin": ('relief.save',),
    "relief_tg.connect": ('relief.save',),
    "relief_tg.disconnect": ('relief.save',),
    "relief_tg.unlink": ('relief.save',),
    "restore_setup": ('committee',),
    "specials_approve": ('committee', 'timetable'),
    "specials_blocks": ('committee', 'timetable'),
    "specials_plan": ('committee', 'timetable'),
    "specials_sheet": ('committee', 'timetable'),
    "specials_template": ('committee', 'timetable'),
    "specials_new_page": ('committee', 'timetable'),
    "special_templates_list": ('committee', 'timetable'),
    "special_templates_save": ('committee', 'timetable'),
    "special_templates_delete": ('committee', 'timetable'),
    "special_templates_school": ('committee', 'timetable'),
    "specials_cells": ('committee', 'timetable'),
    "specials_copy_day": ('committee', 'timetable'),
    "specials_create": ('committee', 'timetable'),
    "specials_delete": ('committee', 'timetable'),
    "specials_day": ('committee', 'timetable'),
    "specials_get": ('committee', 'timetable'),
    "specials_in_charge": ('committee', 'timetable'),
    "specials_link": ('committee', 'timetable'),
    "specials_lesson_delete": ('committee', 'timetable'),
    "specials_lessons_add": ('committee', 'timetable'),
    "specials_list": ('committee', 'timetable'),
    "specials_page": ('committee', 'timetable'),
    "specials_one_page": ('committee', 'timetable'),
    "specials_put": ('committee', 'timetable'),
    "specials_school_days": ('committee', 'timetable'),
    "specials_send": ('committee', 'timetable'),
    "specials_send_back": ('committee', 'timetable'),
    "specials_withdraw": ('committee', 'timetable'),
    "status": ('setup',),
    "staff_reset_do": ('staff.reset',),
    "staff_reset_page": ('staff.reset',),
    "student_codes_page": ('codes.look',),
    "student_codes_show": ('codes.look',),
    "students_published": ('committee',),
    "students_update": ('committee',),
    "students_skeleton": ('committee',),
    "timetable": ('timetable',),
    "timetable_views": ('views',),
    "timetable_views_save": ('views',),
    "topbar_answer": ('absence.own', 'admin', 'codes', 'codes.look', 'committee', 'events', 'exams', 'files', 'history', 'history.dept', 'history.own', 'options', 'options.manage', 'own', 'relief', 'relief.plan', 'relief.save', 'relief.settings', 'relief.team', 'relief.view', 'setup', 'staff.reset', 'timetable', 'views',),
}

@t
def the_whole_endpoint_map_is_pinned():
    got = {r.endpoint: tuple(A.app.view_functions[r.endpoint]._need) for r in A.app.url_map.iter_rules()
           if getattr(A.app.view_functions[r.endpoint], "_need", None)}
    assert got == GUARDS, ({k: (got.get(k), GUARDS.get(k)) for k in set(got) | set(GUARDS) if got.get(k) != GUARDS.get(k)})

@t
def the_hub_s_read_refuses_every_kind_without_the_key():
    old = os.environ.pop("HUB_API_KEY", None)
    try:
        fresh = lambda: setattr(A, "limiter", type(A.limiter)())     # ten wrong keys from one address and it is 429 for ten minutes
        for kind, (keys, _) in KINDS.items(): fresh(); assert client(keys).get(HUB_READ).status_code == 401, kind          # no key set: nobody
        os.environ["HUB_API_KEY"] = "h" * 40
        for kind, (keys, _) in KINDS.items():
            c = client(keys); fresh()
            assert c.get(HUB_READ).status_code == 401 and c.get(HUB_READ + "?key=" + "h" * 40).status_code == 401, kind
        fresh()
        for _ in range(10): assert client({}).get(HUB_READ).status_code == 401
        assert client({}).get(HUB_READ, headers={"X-Hub-Key": "h" * 40}).status_code == 429, "locked after ten wrong keys"
        fresh()
        assert client({}).get(HUB_READ, headers={"X-Hub-Key": "h" * 40}).status_code in (200, 409)
        assert client({}).post(HUB_READ, headers={"X-Hub-Key": "h" * 40}).status_code == 405
    finally:
        os.environ.pop("HUB_API_KEY", None)
        if old is not None: os.environ["HUB_API_KEY"] = old
        A.limiter = type(A.limiter)()             # the wrong tries above are not the next test's

@t
def the_hook_refuses_every_kind_without_the_header():
    rules = [r for r in A.app.url_map.iter_rules() if r.endpoint.startswith("relief_tg.") and not getattr(A.app.view_functions[r.endpoint], "_need", None)]
    assert [(r.rule, r.methods - {"OPTIONS"}) for r in rules] == [(HOOK, {"POST"})], rules     # the only one of Telegram's routes without a guard
    stop = dict(update_id=41, message={"message_id": 1, "chat": dict(id=501, type="private"), "from": dict(id=501, is_bot=False), "text": "/stop"})
    for kind, (keys, _) in KINDS.items(): assert client(keys).post(HOOK, json=stop).status_code == 404, kind     # no bot: not there at all
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"
    tgdb.set_state("bot", dict(username="practice_bot", base="http://localhost", at="2026-11-22T08:00:00+08:00", key=hashlib.sha256(tg.hook_secret().encode()).hexdigest()))
    TL.link(TINA, 501, None)
    try:
        right = tg.hook_secret(); assert len(right) == 64
        for kind, (keys, _) in KINDS.items():
            c = client(keys)
            for headers in ({}, {"X-Telegram-Bot-Api-Secret-Token": ""}, {"X-Telegram-Bot-Api-Secret-Token": "x"}, {"X-Telegram-Bot-Api-Secret-Token": right[:-1]},
                            {"Authorization": f"Bearer {right}"}):
                r = c.post(HOOK, json=stop, headers=headers); assert r.status_code == 403 and r.data == b"", (kind, headers, r.status_code, r.data[:80])
            assert c.post(f"{HOOK}?secret_token={right}", json=stop).status_code == 403 and c.get(HOOK).status_code == 405, kind
            assert kept(c) == keys, (kind, kept(c))
        assert TL.chat_of(TINA) == 501 and tg.PRACTICE_LOG == []
        with tgdb.db(read=True) as d: assert d.execute("SELECT count(*) FROM updates").fetchone()[0] == 0, "a refused update is not remembered"
        # with the header a session does not matter, and gives nothing more: the chat alone says who it is
        c = client(KINDS["admin by password"][0])
        r = c.post(HOOK, json=dict(stop, update_id=42, message={**stop["message"], "chat": dict(id=502, type="private"), "from": dict(id=502, is_bot=False)}), headers={"X-Telegram-Bot-Api-Secret-Token": right})
        assert r.status_code == 200 and r.data == b"" and TL.chat_of(TINA) == 501 and kept(c) == KINDS["admin by password"][0]
        assert [p["chat_id"] for m, p in tg.PRACTICE_LOG] == [502], "read, and answered there"
        assert client({}).post(HOOK, json=stop, headers={"X-Telegram-Bot-Api-Secret-Token": right}).status_code == 200 and TL.chat_of(TINA) is None
    finally:
        os.environ.pop("TELEGRAM_BOT_TOKEN", None); tg.PRACTICE_LOG.clear()
        with tgdb.db() as d: d.execute("DELETE FROM state"); d.execute("DELETE FROM updates"); d.execute("DELETE FROM links")

@t
def a_shared_code_session_is_sent_from_the_password_page_to_login():
    for role in ("teacher", "committee"):
        r = client(dict(role=role)).get("/account/password")
        assert to_login(r), (role, r.status_code, r.headers.get("Location"))

# every exams page and API route: the Exam committee tick (until its end date) or the timetable committee; approving,
# sending back and withdrawing are then the timetable committee's alone (inside the route: _exams_can_approve)
EXAMS_ENDPOINTS = ("exams_settings_page", "exams_one_page", "exams_settings_get", "exams_settings_put", "exams_list",
                   "exams_create", "exams_get", "exams_put", "exams_delete", "exams_fill", "exams_papers_download", "exams_papers_upload",
                   "exams_view", "exams_make_route", "exams_move", "exams_invigilators", "exams_use_anyway", "exams_print", "exams_download", "exams_who",
                   "exams_review_get", "exams_send", "exams_approve", "exams_send_back", "exams_withdraw", "exams_away",
                   "exams_handled")   # exams stage 3: Handled ourselves on a backup
# the exams page and who is asking: also every other person signed in by name, for their own exam duties (exams stage 2's My exam duties;
# stage 4's My exam and event duties, with the events they are in charge of;
# the shared heads', teacher and student codes are sent to their own page / refused inside the route)
EXAMS_DUTIES_PAGE = ("exams_home", "exams_me")
# the main site's exams data (exams stage 2): everyone who sees the published timetable (how much: _published_reader); a person's own
# duties (a person signed in by name, any way in, or the committee code); a student's own exam timetable (their personal code)
EXAMS_SITE = (("exams_day", ("timetable",)), ("exams_published_list", ("timetable",)), ("exams_published_print", ("timetable",)),
              ("exams_my_duties", ("timetable",)), ("exams_my_exams", ("own",)))
# every events page and API route (exams stage 4): the timetable committee and anyone signed in by name; inside, _event_rights
# lets the committee open every event and a person only the ones they are in charge of (any person may start one); the shared
# heads', teacher and student codes are sent to their own page / refused inside the route; the exams committee's extra adds nothing
EVENTS_ENDPOINTS = ("events_one_page", "events_list", "events_create", "events_get", "events_put", "events_delete", "events_view",
                    "events_fill", "events_review_get", "events_send", "events_approve", "events_send_back", "events_withdraw",
                    "events_away", "events_who", "events_handled",   # exams stage 3: Handled ourselves on a backup
                    "events_stand_in_off", "events_print",   # the event programme: a stand-in taken off, the printouts
                    "events_in_charge")   # the timetable committee's alone, inside the route (_exams_can_approve)

# every special timetables API route (specials stage 1): the timetable committee and anyone signed in by name; inside, the teacher in
# charge and the exams right change one, the committee right reads every one, anyone else gets a 404; approving, sending back,
# withdrawing and handing over need the exams right and a password or Google sign-in (inside the route, before the record is read)
SPECIALS_ENDPOINTS = ("specials_approve", "specials_link", "specials_blocks", "specials_plan", "specials_sheet", "specials_template", "specials_cells", "specials_copy_day", "specials_create", "specials_delete", "specials_day", "specials_get", "specials_in_charge", "specials_lesson_delete", "specials_lessons_add", "specials_list", "specials_put", "specials_school_days", "specials_send", "specials_send_back", "specials_withdraw") + tuple(f"plan_special_web.{e}" for e in ("talks", "talk", "say", "document", "undo", "stop", "close"))

# Plan with AI (plan/web.py): the page and every /api/plan route, for whoever may change exams (the same right again inside, at
# every step of a talk: the real Env's may())
PLAN_ENDPOINTS = ("plan_web.page", "plan_web.start", "plan_web.talks", "plan_web.talk", "plan_web.say", "plan_web.paste",
                  "plan_web.confirm", "plan_web.ask", "plan_web.undo", "plan_web.stop", "plan_web.close", "plan_web.exam_new", "plan_web.exam_board", "plan_web.exam_spots",
                  "plan_web.exam_move", "plan_web.exam_agree", "plan_web.exam_together", "plan_web.exam_wishes",
                  "plan_web.exam_starts", "plan_web.exam_fill", "plan_web.exam_undo", "plan_web.exam_draft", "plan_web.exam_draft_state", "plan_web.exam_draft_stop", "plan_web.exam_make", "plan_web.exam_made")

# every admin API route: the Admin extra (a committee member signed in with their password); the first admin: the committee; the
# admin page: an admin, or the committee (sent to the first admin while there is none, else told it is an admin's)
ADMIN_ENDPOINTS = ("admin_people", "admin_person", "admin_bulk", "admin_reset", "admin_remove", "admin_ways", "admin_shared_off", "admin_students", "admin_staff_codes", "admin_teachers_whole", "admin_student_note", "admin_student_note_save", "admin_staff_slips", "admin_student_names", "admin_student_names_read", "admin_hub", "admin_hub_change")

@t
def the_guards_are_the_brief_s_table():
    need = lambda endpoint: A.app.view_functions[endpoint]._need
    for endpoint, want in (("meta", ("setup",)), ("api_sample", ("setup",)), ("get_setup", ("setup",)), ("get_setup_changes", ("setup",)),
                           ("post_setup_changes", ("setup",)), ("status", ("setup",)), ("put_setup", ("committee",)), ("draft_publish", ("committee",)),
                           ("timetable", ("timetable",)), ("pdf_custom", ("timetable",)), ("pdf_one", ("timetable",)), ("files", ("files",)),
                           ("me", ("own",)), ("pdf_me", ("own",)), ("relief_home", ("relief", "absence.own", "relief.settings")), ("relief_me", ("relief", "absence.own")),
                           ("relief_settings_page", ("relief.settings",)), ("relief_settings_get", ("relief.settings",)), ("relief_settings_put", ("relief.save",)),
                           ("relief_codes_csv", ("codes",)), ("relief_code_slips", ("codes",)), ("home", ("timetable",)), ("draft_preview_page", ("committee",))) + tuple(
                               (e, ("exams", "committee")) for e in EXAMS_ENDPOINTS + PLAN_ENDPOINTS) + tuple((e, ("exams", "committee", "timetable")) for e in EXAMS_DUTIES_PAGE) + EXAMS_SITE + tuple(
                               (e, ("committee", "timetable")) for e in EVENTS_ENDPOINTS + SPECIALS_ENDPOINTS) + tuple(
                               (e, ("admin",)) for e in ADMIN_ENDPOINTS) + (("admin_first", ("committee",)), ("admin_page", ("admin", "committee"))):
        assert need(endpoint) == want, (endpoint, need(endpoint))
    admin = {r.endpoint for r in A.app.url_map.iter_rules() if r.rule.startswith(("/admin", "/api/admin"))}
    assert admin == set(ADMIN_ENDPOINTS) | {"admin_first", "admin_page"}, sorted(admin ^ (set(ADMIN_ENDPOINTS) | {"admin_first", "admin_page"}))
    for bad in (("staff",), ("head",), ("personal",), ("committee", "teacher"), ()):
        try: A.need(*bad)
        except ValueError: pass
        else: raise AssertionError(f"need{bad} was accepted")
    assert not hasattr(A, "role") and not hasattr(A, "_legacy")
    exams = {r.endpoint for r in A.app.url_map.iter_rules() if "/exams" in r.rule and not r.rule.startswith("/api/plan/") or r.rule == "/api/day"}
    every = set(EXAMS_ENDPOINTS) | set(EXAMS_DUTIES_PAGE) | {e for e, _ in EXAMS_SITE}
    assert exams == every, sorted(exams ^ every)
    events = {r.endpoint for r in A.app.url_map.iter_rules() if "/events" in r.rule}
    assert events == set(EVENTS_ENDPOINTS), sorted(events ^ set(EVENTS_ENDPOINTS))
    specials = {r.endpoint for r in A.app.url_map.iter_rules() if r.rule.startswith("/api/specials")}
    assert specials == set(SPECIALS_ENDPOINTS), sorted(specials ^ set(SPECIALS_ENDPOINTS))
    plan = {r.endpoint for r in A.app.url_map.iter_rules() if r.rule == "/plan" or r.rule.startswith("/api/plan/")}
    assert plan == set(PLAN_ENDPOINTS), sorted(plan ^ set(PLAN_ENDPOINTS))

@t
def the_known_rights_are_every_right_the_table_gives():
    seen = set()
    for shared in R._SHARED: seen |= R.rights(None, "shared", shared)
    seen |= R.rights(None, "personal")
    for group, via, timetable, relief, exams, events, admin in itertools.product(P.GROUPS, ("code", "password"), (False, True), (False, True), (None, TOMORROW), (None, TOMORROW), (False, True)):
        seen |= R.rights(dict(group=group, extras=dict(timetable=timetable, relief=relief, exams=exams, events=events, admin=admin)), via)
    assert seen == A.RIGHTS, (sorted(seen ^ A.RIGHTS))

@t
def an_executive_reaches_relief_for_their_own_absences_alone():
    c = client(person(EVE, "code")); r = c.get("/relief"); assert r.status_code == 200 and b"relief.js" in r.data; r.close()
    me = c.get("/api/relief/me").get_json(); assert me["eas"] and not (me["can_plan"] or me["can_view"] or me["can_team"] or me["can_settings"] or me["can_staff"])
    for rule in A.app.url_map.iter_rules():                     # every other route of relief refuses them, whatever is asked
        names = getattr(A.app.view_functions[rule.endpoint], "_need", ())
        if not str(rule).startswith("/api/relief/") or "absence.own" in names or not names: continue
        for m in rule.methods - {"HEAD", "OPTIONS"}:
            r = c.open(re.sub("<[^>]+>", "x1", str(rule)), method=m, json={}); assert r.status_code == 401, (m, str(rule), r.status_code)
    r = c.get("/home"); page = r.get_data(as_text=True)
    assert r.status_code == 200 and re.findall(r'<a class="tile" href="([^"]+)"', page) == ["/timetable", "/relief", "/student-codes", "/exams", "/specials", "/history"] and "Submit an absence" in page and "My exam and event duties" in page, page[-600:]
    assert kept(c)["who"] == EVE

@t
def the_front_door_sends_each_kind_to_its_page():
    for kind, where in (("shared committee", None), ("shared head", None), ("committee by password", None), ("hod by password", None),
                        ("committee by code", "/home"), ("teacher by code", "/home"), ("hod by code", "/home"), ("executive by code", "/home"),
                        ("personal student", "/me"), ("shared teacher", "/timetable"), ("shared student", "/timetable"), ("nobody", "/login")):
        r = client(KINDS[kind][0]).get("/")
        if where is None: assert r.status_code == 200 and b"app.js" in r.data, (kind, r.status_code); r.close()
        else: assert went(r, where), (kind, r.status_code, r.headers.get("Location"))
    assert went(client(dict(role="committee")).get("/home"), "/")    # a shared code is nobody's: no tiles
    assert to_login(client({}).get("/home")) and to_login(client(dict(role="personal", sid="S001")).get("/home"))

def tiles(c):
    """(shown, greyed): the tiles of /home as (title, link)"""
    r = c.get("/home"); assert r.status_code == 200, (r.status_code, r.headers.get("Location"))
    page = r.data.decode()
    got = re.findall(r'<a class="tile( off)?" href="([^"]+)"[^>]*>.*?<b>([^<]+)</b>(.*?)</a>', page, re.S)
    shown = [(html.unescape(b), a) for off, a, b, _ in got if not off]
    greyed = [(html.unescape(b), a) for off, a, b, rest in got if off]
    assert all(GREY in rest for off, a, b, rest in got if off) and page.count(GREY) == len(greyed)
    return shown, greyed, page

@t
def home_shows_exactly_the_tiles_of_the_table():
    shown, greyed, page = tiles(client(person(TINA, "code")))
    assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("My exam and event duties", "/exams"), ("Special timetable", "/specials"), ("History", "/history")] and greyed == [], (shown, greyed)
    assert "Exam timetable" not in page, "no Exam committee tick: her own exam duties only"
    assert "Your own changes" in page and "Who changed what, and when" not in page
    assert f"Hello, {TINA}" in page and "Signed in with your code" not in page and "Sign out" not in page and 'id="topbar"' in page   # that line moved into the bar
    shown, greyed, page = tiles(client(person(ADA, "password")))
    assert shown == [("Committee page", "/"), ("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("Exam timetable", "/exams"), ("Special timetable", "/specials"), ("Timetable options", "/options"), ("Exam planner", "/plan"), ("Admin", "/admin"), ("History", "/history")], shown
    assert greyed == [] and "Signed in with your password" not in page and "Change password" not in page
    assert "Who changed what, and when" in page and "Your own changes" not in page
    assert "Until" not in page.split("<b>Exam timetable</b>")[1].split("</a>")[0], "the committee's tile has no end date"
    shown, greyed, _ = tiles(client(person(ADA, "code")))           # the committee's code: all but the setup and the admin page
    assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("My exam and event duties", "/exams"), ("Special timetable", "/specials"), ("History", "/history")], shown   # their own history
    assert greyed == [("Committee page", "/login/password"), ("Timetable options", "/login/password"), ("Admin", "/login/password")], greyed
    shown, greyed, _ = tiles(client(person(CORA, "code")))          # no Admin extra: no Admin tile, greyed or not
    assert greyed == [("Committee page", "/login/password"), ("Timetable options", "/login/password")], greyed
    shown, greyed, _ = tiles(client(person(HAL, "code")))
    assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("My exam and event duties", "/exams"), ("Special timetable", "/specials"), ("History", "/history")] and greyed == [("Committee page", "/login/password"), ("Reset a password", "/login/password")], (shown, greyed)
    shown, greyed, _ = tiles(client(person(HAL, "password")))
    assert shown == [("Committee page", "/"), ("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("Reset a password", "/staff-reset"), ("My exam and event duties", "/exams"), ("Special timetable", "/specials"), ("History", "/history")] and greyed == [], shown
    shown, greyed, _ = tiles(client(person(LEE, "password")))
    assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("My exam and event duties", "/exams"), ("Special timetable", "/specials"), ("History", "/history")] and greyed == [], shown
    # Exams and events: the exams pages are on the app now; the tile only while they are
    assert any(r.rule == "/exams" for r in A.app.url_map.iter_rules())
    shown, _, page = tiles(client(person(ELI, "code")))
    assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("Exam timetable", "/exams"), ("Special timetable", "/specials"), ("Exam planner", "/plan"), ("History", "/history")], shown
    d = datetime.date.fromisoformat(TOMORROW); assert f"Until {d.day} {d.strftime('%b %Y')}" in page
    real = A._route_exists
    A._route_exists = lambda path: path != "/exams" and real(path)
    try:
        shown, _, _ = tiles(client(person(ELI, "code"))); assert [x for x, _ in shown] == ["Timetables", "Relief", "Student codes", "Special timetable", "Exam planner", "History"], shown
        shown, _, _ = tiles(client(person(TINA, "code"))); assert [x for x, _ in shown] == ["Timetables", "Relief", "Student codes", "Special timetable", "History"], shown
    finally: A._route_exists = real

@t
def an_exams_extra_opens_exams_until_its_end_date():
    eli, max_ = client(person(ELI, "code")), client(person(MAX, "code"))
    assert eli.get("/exams").status_code == 200 and eli.get("/exams/settings").status_code == 200
    assert eli.get("/api/exams/me").get_json() == dict(name=ELI, can_use=True, can_approve=False, home="/home")
    j = eli.get("/api/exams/settings").get_json()
    assert [ELI, TOMORROW] in j["lists"]["committee"] and j["can_admin"] is False, j["lists"]
    assert client(person(ADA, "password")).get("/api/exams/settings").get_json()["can_admin"] is True
    assert max_.get("/exams").status_code == 200 and max_.get("/api/exams").status_code == 401 and to_login(max_.get("/exams/settings"))
    assert max_.get("/api/exams/me").get_json() == dict(name=MAX, can_use=False, can_approve=False, home="/home"), "his own exam duties only"
    assert MAX not in [n for n, _ in j["lists"]["committee"]]
    assert "Exam timetable" not in max_.get("/home").get_data(as_text=True)
    assert kept(max_)["who"] == MAX, "an ended extra ends no session"

@t
def a_name_on_home_is_escaped():
    odd = "Mr <b>Odd</b> & Co"
    P.update(lambda d: d["people"].setdefault(odd, {}).update(group="leader", added=True))
    try:
        page = client(person(odd, "code")).get("/home").data.decode()
        assert "Mr &lt;b&gt;Odd&lt;/b&gt; &amp; Co" in page and "<b>Odd</b>" not in page
    finally: P.update(lambda d: d["people"].pop(odd))

@t
def the_timetable_page_each_kind_sees():
    for kind, want in (("shared committee", "the committee page /"), ("committee by password", "the committee page /"),
                       ("committee by code", "the load page /home"), ("hod by password", "the head's page /home"),
                       ("teacher by code", "the teacher page /home"), ("shared teacher", "the teacher page None"), ("shared head", "the load page None"),
                       ("shared student", "the student page None"), ("relief stage 1 session", "the teacher page /relief")):
        r = client(KINDS[kind][0]).get("/timetable"); assert r.data.decode() == want, (kind, r.data[:80])
    r = client(dict(role="staff", who=EVE)).get("/timetable")        # no relief of her own: no way back to Relief
    assert r.data.decode() == "the teacher page /home", r.data[:80]
    from ttgen import export as E
    seen, real = [], E.render_html
    E.render_html = lambda model, view, app=None: seen.append((view, app)) or f"page {len(seen)}"
    views = store.published()["views"]; old = dict(views); views.clear()
    try:
        for kind in ("teacher by code", "relief stage 1 session", "shared teacher", "shared student", "admin by password"): client(KINDS[kind][0]).get("/timetable")
    finally: E.render_html = real; views.clear(); views.update(old)
    (v1, a1), (v2, a2), (v3, a3), (v4, a4), (v5, a5) = seen
    assert (a1["mode"], a1["home"], a1["homeLabel"]) == ("teacher", "/home", "Home") and v1 == "full", a1
    assert (a2["mode"], a2["home"], a2["homeLabel"]) == ("teacher", "/relief", "Relief"), a2
    assert (a3["mode"], a3["home"]) == ("teacher", None) and (v4, a4["mode"], a4["tabs"]) == ("student", "student", ["classes", "students", "exams"])
    assert (a5["mode"], a5["home"], a5["homeLabel"], a5["tabs"]) == ("committee", "/", "Committee page", None)
    assert a1["tabs"] == a3["tabs"] and a1["files"] == a3["files"] == A.files_for("teacher") and a5["files"] == A.files_for("committee")

@t
def status_says_who_is_signed_in():
    j = client(person(HAL, "password")).get("/api/status").get_json()
    assert (j["role"], j["who"], j["via"], j["depts"], j["shared"], j["admin_exists"]) == ("head", HAL, "password", ["SC", "MA"], None, True), j
    assert j["group"] == "HOD", j
    assert j["rights"] == sorted(KINDS["hod by password"][1]) and "codes" not in j and "volume" in j and "published" in j
    j = client(dict(role="head")).get("/api/status").get_json()
    assert (j["role"], j["who"], j["via"], j["depts"], j["shared"]) == ("head", None, "shared", None, "head") and j["group"] is None, j
    j = client(person(ADA, "password")).get("/api/status").get_json()
    assert (j["role"], j["who"], j["via"], j["depts"], j["shared"]) == ("committee", ADA, "password", None, None) and "codes" in j and "draft" in j, j
    assert j["group"] == "Executive · Timetable committee, Admin", j           # her role (added by name: Executive), then her committees, Admin last
    j = client(dict(role="committee")).get("/api/status").get_json()
    assert (j["role"], j["who"], j["shared"], j["admin_exists"]) == ("committee", None, "committee", True) and j["rights"] == sorted(KINDS["shared committee"][1]), j
    P.update(lambda d: d["people"][ADA]["extras"].update(admin=False))
    try: assert client(dict(role="committee")).get("/api/status").get_json()["admin_exists"] is False
    finally: P.update(lambda d: d["people"][ADA]["extras"].update(admin=True))

RELIEF_SHAPED = {"name", "short", "depts", "role", "teaches", "staff_only"}
USERNAMES = ("hal.ong", "cora.lim", "ada.koh", "lee.chua")

@t
def no_account_field_reaches_a_page_that_is_not_the_admin_page():
    for kind, url in (("teacher on exams until tomorrow", "/api/exams/settings"), ("teacher on the relief team", "/api/relief/settings"),
                      ("shared committee", "/api/exams/settings"), ("shared committee", "/api/relief/settings"), ("hod by code", "/api/relief/settings")):
        r = client(KINDS[kind][0]).get(url); j = r.get_json()
        assert r.status_code == 200 and j["people"], (kind, url, r.status_code, j)
        assert all(set(p) == RELIEF_SHAPED for p in j["people"]), (kind, url, j["people"][:1])
        body = r.get_data(as_text=True)
        assert not any(u in body for u in USERNAMES) and '"has_password"' not in body and '"extras"' not in body and '"last"' not in body, (kind, url)
        names = {p["name"] for p in j["people"]}; assert {TINA, HAL, CORA, ADA} <= names, names   # the staff added by name are there, without their accounts
    assert all(set(p) == RELIEF_SHAPED for p in A.relief_staff(store.published()))
    j = client(person(HAL, "code")).get("/api/relief/me").get_json(); assert j["depts"] == ["SC", "MA"], j   # a head's ticked departments
    P.update(lambda d: d["people"][HAL].update(depts=[]))
    try: assert client(person(HAL, "code")).get("/api/relief/me").get_json()["depts"] == ["SC"]   # none ticked: relief keeps step 4's
    finally: P.update(lambda d: d["people"][HAL].update(depts=["SC", "MA"]))

# relief requests (relief stage 2, relief/web.py): every route needs relief (the map above); these also ask a narrower
# right inside, answered with their own sentence (a 403 that is not the guard's): relief.plan to see who is free, the
# planned list and the relief sheet; relief.team for All Relief Requests. School leaders, HODs and SHs plan; the Relief team extra
# plans and is the relief team (R16)
PLAN_ONLY = "Only management and the relief team plan relief for a colleague."
CHOOSE_ONLY = "Only management and the relief team choose relief teachers."
TEAM_ONLY = "Only the relief team can open this."
VIEW_ONLY = "Only management and the relief team can open this."
RELIEF_INSIDE = {("GET", "/api/relief/free"): ("relief.plan", CHOOSE_ONLY), ("GET", "/api/relief/combine"): ("relief.plan", CHOOSE_ONLY), ("GET", "/api/relief/absences/planned"): ("relief.plan", PLAN_ONLY),
                 ("GET", "/api/relief/planned.csv"): ("relief.plan", PLAN_ONLY), ("GET", "/api/relief/absences"): ("relief.view", VIEW_ONLY),
                 ("POST", "/api/relief/absences/seen"): ("relief.view", VIEW_ONLY),
                 ("GET", "/api/relief/today"): ("relief.view", VIEW_ONLY), ("GET", "/api/relief/ahead"): ("relief.view", VIEW_ONLY)}
# relief stage 3: the relief team's routes (Today, approving, changing, splitting, Fill now, the load tracker)
_X, _K = "abcdef123456", urllib.parse.quote("2026-10-13/Even Tue/5/2/1A/Science/", safe="")
RELIEF_INSIDE.update({(m, u): ("relief.team", TEAM_ONLY) for m, u in (
    ("GET", f"/api/relief/absences/{_X}/covers/{_K}/combine"), ("POST", f"/api/relief/absences/{_X}/covers/{_K}/approve"), ("POST", "/api/relief/today/approve-all"),
    ("PUT", f"/api/relief/absences/{_X}/covers/{_K}/relief"), ("GET", f"/api/relief/absences/{_X}/covers/{_K}/free"),
    ("POST", f"/api/relief/absences/{_X}/lessons/{_K}/split"), ("POST", f"/api/relief/absences/{_X}/lessons/{_K}/join"),
    ("POST", f"/api/relief/absences/{_X}/covers/{_K}/keep"), ("POST", "/api/relief/today/fill"), ("GET", "/api/relief/load"),
    ("POST", "/api/relief/today/remind"), ("GET", "/api/relief/summary"),
    ("POST", f"/api/relief/absences/{_X}/covers/{_K}/send-out"), ("POST", "/api/relief/today/send-out"),
    ("GET", f"/api/relief/load/{urllib.parse.quote(TINA)}"), ("GET", "/api/relief/load.csv"),
    *(("POST", f"/api/relief/school-hours/{x}") for x in ("ask", "open", "keep", "confirm", "send-back", "remove", "report.pdf")))})

@t
def relief_requests_ask_the_narrower_right_inside():
    for kind, (keys, have) in KINDS.items():
        if "relief" not in have: continue
        c = client(keys)
        j = c.get("/api/relief/me").get_json()
        assert (j["can_plan"], j["can_view"], j["can_team"]) == ("relief.team" in have, "relief.view" in have, "relief.team" in have), (kind, j)      # Relief Planning is a head's once they are somebody's reporting officer
        for (method, url), (right, sentence) in RELIEF_INSIDE.items():
            r = c.open(url, method=method, json={})
            if right in have: assert r.status_code not in (401, 403, 500), (kind, method, url, r.status_code, r.get_data(as_text=True)[:200])
            else: assert r.status_code == 403 and r.get_json() == {"error": sentence}, (kind, method, url, r.status_code, r.get_data(as_text=True)[:200])
            r.close()
        assert kept(c) == keys, (kind, kept(c))

ONLY_ADMIN = "Only an admin can open this page."

@t
def the_admin_page_sends_the_committee_to_the_first_admin_while_there_is_none():
    for kind in ("shared committee", "committee by password"):        # an admin can sign in: the page is an admin's
        r = client(KINDS[kind][0]).get("/admin"); body = r.get_data(as_text=True)
        assert r.status_code == 403 and ONLY_ADMIN in body and "href='/'" in body, (kind, r.status_code)
    r = client(person(ADA, "password")).get("/admin"); assert r.status_code == 200 and b"admin.js" in r.data; r.close()
    for kind in ("admin by code", "committee by code", "hod by password", "shared head", "shared teacher", "nobody"):
        assert to_login(client(KINDS[kind][0]).get("/admin")), kind
    P.update(lambda d: d["people"][ADA]["extras"].update(admin=False))   # deploy day: no admin yet
    try:
        for kind in ("shared committee", "committee by password"):
            assert went(client(KINDS[kind][0]).get("/admin"), "/admin/first"), kind
        r = client(dict(role="committee")).get("/admin/first"); assert r.status_code == 200 and 'name="new"' in r.data.decode()
        assert to_login(client(KINDS["admin by code"][0]).get("/admin")) and to_login(client(KINDS["shared head"][0]).get("/admin"))
    finally: P.update(lambda d: d["people"][ADA]["extras"].update(admin=True))

@t
def the_committee_page_links_the_first_admin_admin_and_history_by_right():
    page = open(os.path.join(ROOT, "static", "index.html"), encoding="utf-8").read()
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    assert re.search(r'<div id="firstAdmin"[^>]*hidden>No admin account yet\. <a href="/admin/first">Make the first admin</a></div>', page), "the first admin line"
    assert 'id="adminLink"' not in page and 'id="historyLink"' not in page and 'id="topbar"' in page   # the shared top bar carries Admin and History now
    assert 'fa.hidden = !(G.st.admin_exists === false && rights.includes("committee"))' in js
    j = client(dict(role="committee")).get("/api/status").get_json()   # what the page reads: the rights and whether an admin exists
    assert "committee" in j["rights"] and "history" in j["rights"] and "admin" not in j["rights"] and j["admin_exists"] is True, j
    assert "admin" in client(person(ADA, "password")).get("/api/status").get_json()["rights"]

def sent(base, edit):
    """the ops the page sends for an edit (sync.diff of the setup before and after), as tests/test_sync.py makes them"""
    import copy
    cur = copy.deepcopy(base); edit(cur); sync.ensure_ids(cur); return sync.diff(base, cur)

@t
def heads_change_only_their_own_departments_and_are_named_in_the_history():
    com = client(person(CORA, "password"))
    r = com.put("/api/setup", json=dict(spec=secondary(), why="Saved")); assert r.status_code == 200, r.get_json()
    e = H.read(kinds=["setup-replaced"], limit=1)[0]; assert (e["who"], e["via"]) == (CORA, "password"), e
    base = com.get("/api/setup").get_json()["spec"]
    sc = next(x for x in base["lessons"] if sync.lesson_dept(base, x) == "SC")
    el = next(x for x in base["lessons"] if sync.lesson_dept(base, x) == "EL")
    def touch(row): return lambda s: next(x for x in s["lessons"] if x["_id"] == row["_id"]).update(teachers=["Typed Teacher"])
    ops = sent(base, touch(sc)) + sent(base, touch(el)); assert len(ops) == 2, ops
    def post(c, ops):
        v = c.get("/api/setup").get_json()["v"]
        return c.post("/api/setup/changes", json=dict(client="t", since=v, ops=ops)).get_json()
    j = post(client(person(HAL, "password")), ops)                   # Science and Mathematics: the English row is refused
    assert [x["i"] for x in j.get("refused", [])] == [1] and j["refused"][0]["why"] == sync.OTHER_DEPT, j
    e = H.read(kinds=["setup"], limit=1)[0]; assert (e["who"], e["via"]) == (HAL, "password"), e
    e = H.read(kinds=["setup-refused"], limit=1)[0]; assert (e["who"], e["as"]) == (HAL, HAL), e
    assert "refused" not in post(client(dict(role="head")), ops)       # the shared heads' code: every department, as today
    P.update(lambda d: d["people"][HAL].update(depts=[]))             # a head with no department changes no row (R8)
    try:
        j = post(client(person(HAL, "password")), ops); assert [x["i"] for x in j["refused"]] == [0, 1], j
    finally: P.update(lambda d: d["people"][HAL].update(depts=["SC", "MA"]))
    add = [["add", "teachers", dict(name="New Hire", short="New", dept="EL", dept2="PE", _id="newhire0001"), ""]]
    j = post(client(person(HAL, "password")), add); assert "refused" not in j, j
    t_ = next(x for x in com.get("/api/setup").get_json()["spec"]["teachers"] if x["name"] == "New Hire")
    assert (t_["dept"], t_["provisional"], t_.get("dept2")) == ("SC", "Yes", None), t_   # in the head's first department
    assert client(person(HAL, "code")).post("/api/setup/changes", json=dict(client="t", ops=ops)).status_code == 401   # the code opens no setup
    copies = com.get("/api/setup/copies").get_json(); assert copies
    r = com.post("/api/setup/restore", json=dict(id=copies[0]["id"])); assert r.status_code == 200, r.get_json()
    e = H.read(kinds=["setup-replaced"], limit=1)[0]; assert (e["who"], e["text"][:8]) == (CORA, "Restored"), e

from plan import ai as PAI  # noqa: E402
PLAN_TILE = ("Exam planner", "/plan")

@t
def the_exam_planner_tile_is_there_with_the_exams_rights_with_or_without_an_ai():
    real = PAI.enabled
    try:
        for ai in (False, True):
            PAI.enabled = lambda: ai
            shown, greyed, page = tiles(client(person(ELI, "code")))     # the Exam committee tick until tomorrow
            assert shown == [("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("Exam timetable", "/exams"), ("Special timetable", "/specials"), PLAN_TILE, ("History", "/history")], shown
            assert "Plan an exam or a common test on a calendar" in page and greyed == []
            shown, greyed, _ = tiles(client(person(ADA, "password")))    # the timetable committee
            assert shown == [("Committee page", "/"), ("Timetables", "/timetable"), ("Relief", "/relief"), ("Student codes", "/student-codes"), ("Exam timetable", "/exams"), ("Special timetable", "/specials"), ("Timetable options", "/options"), PLAN_TILE,
                             ("Admin", "/admin"), ("History", "/history")] and greyed == [], shown
            for keys in (person(TINA, "code"), person(MAX, "code"), person(ADA, "code"), person(HAL, "password")):   # no exams right: no tile, never greyed
                shown, greyed, page = tiles(client(keys))
                assert PLAN_TILE not in shown and "Exam planner" not in page and all(l != "/plan" for _, l in greyed), (keys, shown, greyed)
                assert ("My exam and event duties", "/exams") in shown, "their own duties tile stays as it was"
    finally: PAI.enabled = real

@t
def my_timetable_is_a_teacher_s_own_alone():
    """/timetable/mine: the staff page with only My timetable, whoever asks; someone with no lessons is told so"""
    from ttgen import export as E
    pub = store.published(); ix, views = pub["model"]["teacher_ix"], pub["views"]
    old_ix, old_views, real, seen = dict(ix), dict(views), E.render_html, []
    ix[TINA] = 0                                                  # Tina teaches on the published timetable
    def fake(m, view="full", student_id=None, app=None, title=None):
        seen.append((view, dict(app))); return "page " + json.dumps(dict(me=app.get("me")))[1:-1].replace(": ", ":")
    E.render_html = fake; views.clear()
    try:
        for keys in (person(TINA, "code"), person(TINA, "code")):
            r = client(keys).get("/timetable/mine"); text = r.data.decode()
            assert r.status_code == 200 and '"me":' + json.dumps(TINA) in text and "__the viewer" not in text, (keys, r.status_code, text[:200])
        assert len(seen) == 1, "one page kept for every teacher: the name is put in as it is served"
        view, a = seen[0]
        assert view == "staff" and (a["mode"], a["tabs"], a["mine"], a["files"], a["placeholder"], a["home"]) == ("staff", ["teachers"], True, [], None, "/home"), a
        client(person(TINA, "code")).get("/timetable")
        assert "mine" not in seen[1][1], "the school's timetable is as it was"
    finally: E.render_html = real; views.clear(); views.update(old_views); ix.clear(); ix.update(old_ix)
    for keys in (person(EVE, "code"), KINDS["shared teacher"][0], dict(role="committee")):
        r = client(keys).get("/timetable/mine")
        assert r.status_code == 200 and A.NO_OWN in r.data.decode() and "href='/timetable'" in r.data.decode(), keys
    assert by_guard(client(KINDS["personal student"][0]).get("/timetable/mine"))

@t
def a_teacher_gets_only_their_own_teacher_only_periods():
    """/api/timetable/my-periods: the viewer's own rows from the published model; a shared code or a student is refused"""
    m = store.published()["model"]; old = m["setup"]
    m["setup"] = dict(old, school=dict(start_time="07:40", period_minutes=20, periods_per_day=26), staff_periods=[
        dict(_id="p1", name="Zone computing class", all=False, depts=[], teachers=[TINA], week="Both", days=["Tue"], times=["15:00", "17:30"], place="West Zone centre")])
    try:
        mine = client(person(TINA, "code")).get("/api/timetable/my-periods"); j = mine.get_json()
        assert mine.status_code == 200 and j["lines"] == ["Zone computing class · Tue · 3.00 to 5.30 · West Zone centre"], j
        assert j["staff"] and all(r[0] == TINA and r[4] == "Zone computing class" and r[6:10] == ["3.00", "5.30", False, True] and r[10] < r[11] for r in j["staff"]), j
        other = client(person(HAL, "password")).get("/api/timetable/my-periods")
        assert other.status_code == 200 and other.get_json() == {"staff": [], "lines": []}, other.get_json()
        assert client(dict(role="committee")).get("/api/timetable/my-periods").get_json() == {"staff": [], "lines": []}   # the shared committee code is nobody's
        for kind in ("shared student", "shared teacher", "shared head"):
            r = client(KINDS[kind][0]).get("/api/timetable/my-periods"); assert r.status_code == 403 and "own code or password" in r.get_json()["error"], (kind, r.status_code)
        assert client(KINDS["personal student"][0]).get("/api/timetable/my-periods").status_code in (401, 302) and by_guard(client(KINDS["personal student"][0]).get("/api/timetable/my-periods"))
    finally: m["setup"] = old
    pub = store.published(); m_ = store.published()["model"]; assert "staff_periods" not in m_["setup"]
    assert client(person(TINA, "code")).get("/api/timetable/my-periods").get_json() == {"staff": [], "lines": []}   # nothing set: nothing to show

@t
def the_kept_staff_page_holds_no_teacher_only_period():
    """a real published model with a period for teacher A: the page kept for the narrow staff view (cached once, for everyone in it) and the one
    kept for each teacher never hold the period's name, while the committee's full page does. Every kept page is cleared before and after."""
    from ttgen import export as X, reader
    NAME, TA, TB = "Zone computing class", "Ms Zara Pike", "Mr Yuri Dunn"
    sp = secondary(); sp["school"].update(start_time="07:40", period_minutes=20, periods_per_day=26)
    sp["teachers"] += [dict(name=n, short=n.split()[1], dept="MA", allowance=20, provisional="No") for n in (TA, TB)]
    sp["staff_periods"] = [dict(_id="k1", name=NAME, all=False, depts=[], teachers=[TA], week="Both", days=["Tue"], times=["15:00", "17:30"], place="West Zone centre")]
    reader.derive(sp); lv = sp["school"]["levels"][0]; days = list(sp["day_structure"][lv].keys()); p0 = sp["day_structure"][lv][days[0]].index("L")
    L = [dict(id=i + 1, d=i, p=p0, n=1, level=lv, block="", classes=["1A"], subject=sp["lessons"][0]["subject"], group=X.ENTIRE, teachers=[n], room=sp["venues"][0]["room"], ext=False, rain="")
         for i, n in enumerate((TA, TB))]
    m = X._model(sp, days, L); m["students"] = [dict(id="S001", name="Sam Student", cls="1A", level=lv, groups=[])]
    assert any(x[0] == TA for x in X.html_data(m, "full")["staff"]), "the period is in the model"
    def put():
        with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(m, f)
        store.write_json(os.path.join(store.PUB, "meta.json"), dict(school="Sample School", published_at="1 Nov 2026, 09:00", ok=True))
        store._cache.update(stamp=None, value=None); assert store.published()["views"] == {}
    def data(r):
        assert r.status_code == 200, r.status_code; text = r.get_data(as_text=True)
        return text, json.loads(re.search(r"<script>const DATA = (.*?), NAMES = /\*__NAMES__\*/null;[^<]*</script>", text, re.S).group(1).replace("<\\/", "</"))
    P.update(lambda d: [d["people"].setdefault(n, {}).update(group="teacher", added=True, username=n.split()[2].lower(), pw=PW_HASH) for n in (TA, TB)])
    admin = client(KINDS["admin by password"][0])
    try:
        put(); assert admin.post("/api/admin/staff-codes", json={"off": True}).status_code == 200      # staff codes off: a teacher's page is the narrow one
        store.published()["views"].clear()
        pages = {who: data(client(person(who, "password")).get("/timetable")) for who in (TA, TB)}
        for who, (text, d) in pages.items():
            assert d["app"]["mode"] == "staff" and d["app"]["me"] == who and d["students"] == [] and d["staff"] == [] and d["staff_lines"] == {}, (who, d["app"])
            assert NAME not in text and "West Zone centre" not in text, who
        kept_pages = [v for k, v in store.published()["views"].items() if k[1] == "staff"]; assert len(kept_pages) == 1 and NAME not in kept_pages[0]    # one page for everyone in it
        assert all(NAME not in v for v in store.published()["views"].values())
        mine = client(person(TA, "password")).get("/api/timetable/my-periods").get_json()      # the teacher's own periods come by their own request
        assert mine["lines"] and mine["staff"] and all(r[0] == TA and r[4] == NAME for r in mine["staff"]), mine
        assert client(person(TB, "password")).get("/api/timetable/my-periods").get_json() == {"staff": [], "lines": []}
        text, d = data(client(KINDS["shared committee"][0]).get("/timetable"))                  # and the committee's full page does hold it
        assert d["app"]["mode"] == "committee" and NAME in text and any(x[0] == TA and x[4] == NAME for x in d["staff"]) and set(d["staff_lines"]) == {TA}, d["app"]
    finally:
        assert admin.post("/api/admin/staff-codes", json={"off": False}).status_code == 200
        P.update(lambda d: [d["people"].pop(n, None) for n in (TA, TB)])
        publish(); store.published()["views"].clear(); publish()      # the fake school again, no page kept from either

@t
def a_students_page_holds_only_their_own_study_period():
    """/me for a student of a real published model: their own group's study period with nothing of the other groups'; the class timetable's page holds them all"""
    from ttgen import export as X, reader
    sp = secondary(); sp["school"].update(start_time="07:40", period_minutes=20, periods_per_day=26)
    row = lambda name, cls, *gs: dict(_id=name, name=name, classes=cls, groups=list(gs), week="Both", days=["Tue"], times=["09:40", "10:40"])
    sp["study_periods"] = [row("Quiet study", ["1A", "1B"], "G A", "G B"), row("Reading hour", ["1A"], "G B")]
    reader.derive(sp); lv = sp["school"]["levels"][0]; days = list(sp["day_structure"][lv].keys())
    L = [dict(id=1, d=0, p=sp["day_structure"][lv][days[0]].index("L"), n=1, level=lv, block="", classes=["1A"], subject=sp["lessons"][0]["subject"], group=X.ENTIRE, teachers=[TINA], room=sp["venues"][0]["room"], ext=False, rain="")]
    m = X._model(sp, days, L); m["students"] = [dict(id="S001", name="Sam Student", cls="1A", level=lv, groups=["G A"])]
    try:
        with open(os.path.join(store.PUB, "model.pkl"), "wb") as f: pickle.dump(m, f)
        store._cache.update(stamp=None, value=None); store.published()["views"].clear()
        r = client(KINDS["personal student"][0]).get("/me"); text = r.get_data(as_text=True); assert r.status_code == 200, r.status_code
        d = json.loads(re.search(r"<script>const DATA = (.*?), NAMES = /\*__NAMES__\*/null;[^<]*</script>", text, re.S).group(1).replace("<\\/", "</"))
        assert d["study"] and all((x[3], x[8]) == ("Quiet study", {"1A": ["G A"]}) for x in d["study"]), d.get("study")
        assert "Reading hour" not in text and "G B" not in text and "1B" not in json.dumps(d["study"])
        r = client(KINDS["shared student"][0]).get("/timetable"); assert r.status_code == 200 and "Reading hour" in r.get_data(as_text=True)
        assert client(KINDS["personal student"][0]).get("/pdf/me").data[:4] == b"%PDF"
    finally: publish(); store.published()["views"].clear(); publish()

@t
def status_counts_typed_rules_and_choices():
    c = A.app.test_client(); assert c.post("/login", data={"code": CODES["COMMITTEE_CODE"]}).status_code == 302
    was = store.load_setup
    try:
        store.load_setup = lambda: (dict(rules=[dict(rule="In words", detail="x"), dict(rule="Never on")], choices=[]), "1 Nov 2026")
        p = c.get("/api/status").get_json()["published"]; assert (p["typed"], p["choices"]) == (1, 0), p
        store.load_setup = lambda: (None, None)
        p = c.get("/api/status").get_json()["published"]; assert (p["typed"], p["choices"]) == (0, 0), p
    finally: store.load_setup = was

print(f"{COUNT} route tests passed")
