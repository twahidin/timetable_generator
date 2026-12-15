# Timetable Options Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A page, Timetable options (`/options`), where several whole timetables are kept, each with its own setup, opened in the published look and put side by side, for the timetable committee and for named readers.

**Architecture:** A new module `options.py` owns a store `DATA/options/<id>/` (a `timetable.sqlite` that carries its own setup, the uploaded workbook when there was one, an `option.json`). Every option is read with `model_from_files(None, timetable.sqlite)` and no `spec`, so it is always judged against its own setup. Routes in `app.py` sit behind two new rights; three pages (`static/options.html`, the opened option drawn by `render_html`, `static/options-compare.html`) read them.

**Tech Stack:** Python 3 / Flask (`app.py`), plain-assert test scripts (`tests/test_*.py`), browser JavaScript without a build step, node test files (`tests/*.test.js`).

**Spec:** `docs/superpowers/specs/2026-12-15-timetable-options-design.md` (mockup beside it: `2026-12-15-timetable-options-mockup.html`). Read both before any task.

## Global Constraints

- Work only in the worktree `~/Developer/tt-generator/tt-timetable-options`, branch `timetable-options` (cut from `main` 3c12249). Commit locally; never push, never open a pull request.
- The worktree has no `.venv`: run Python as `/Users/joetay/Developer/tt-generator/timetable_generator/.venv/bin/python` (called `PY` below).
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. Never use `pkill`/`killall`; stop only processes you started, by PID.
- The repository is public: the school is only ever "CTSS". Tests, fixtures and pictures use made-up names. Real files are reported as counts and timings only.
- Every commit message ends with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
- Sentences shown to a person are copied from this plan or the spec exactly.
- No `confirm()` or `alert()`: questions are asked in the page's own dialog.
- `ttgen/timetable_page.html`: comments inside a line are `/* */`; after any edit cut its last `<script>` out and run `node --check` on it.
- A suite passes only when its exit status is 0: judge with `if out=$($PY tests/x.py 2>&1); then …`, and read the last line too.
- Nothing in this work may change the live setup, the draft, saved versions or the published timetable, except "Work on this one", which replaces the draft through `draft.save`.
- Limits from the spec: at most 20 options; a name is one line of at most 60 characters (`timetables.clean_name`).
- Times of day are written as the published page writes them ("2.40 pm" style, `static/schooltime.js`).

## Review Focus

1. **No live setup saved** (a fresh server, or the setup was cleared): the list, opening an option and comparing must all still work, since an option carries its own setup; only "Work on this one" answers 409 with `NO_SETUP`. Test in Task 4.
2. **An option whose files are damaged or gone** (a half-written folder, a `timetable.sqlite` that no longer opens): the list still loads and that line reads "This timetable could not be read."; opening it answers a page with that sentence, never a server error. Tests in Tasks 1 and 4.
3. **Two timetables of different shape side by side** (one of 5 days and one of 10, different period lengths, a class or teacher that only one has): both sides draw, the clock scale covers both, the missing side says "Not in this timetable". Tests in Task 7.
4. **A compare or open address that names a deleted option** (a link sent yesterday): the opened page answers 404 with `NO_OPTION`; the compare page falls back to the first two timetables it has and says "That timetable is no longer among the options." Test in Task 7.
5. **A name with markup or path characters** (`<b>`, `&`, quotes, `/`, `..`): shown as text on every page and in the banner, and the download's file name goes through `safe_name`. Tests in Tasks 4 and 5.

---

### Task 1: The store (`options.py`): add from files, list, rename, delete, read

**Files:**
- Create: `options.py`
- Test: `tests/test_options.py` (header copied from `tests/test_compare.py` lines 1 to 62: its own temp `DATA_DIR`, the sample setup, `workbook(rows)`, `setup_bytes(spec)`)

**Interfaces:**
- Consumes: `ttgen.export.model_from_files(setup_path, timetable_path)` (no `spec`: reads against the file's own setup), `ttgen.database.write_db(m, path, spec=)`, `ttgen.database.is_db(path)`, `draft.counts(m, None)` -> `dict(critical, warnings)`, `versions.CHECKS`, `timetables.clean_name(name)` (strips, refuses empty and over 60; squeeze line breaks and runs of spaces to one space before calling it), `store.DATA`, `store.now()`, `store.read_json`, `store.write_json`.
- Produces:
  - `ODIR = os.path.join(store.DATA, "options")`, `MAX = 20`
  - `FULL = "There are 20 timetable options: delete one first."`
  - `NEED_SETUP = "Add this timetable's setup workbook too."`
  - `NO_OPTION = "There is no such timetable option."`
  - `UNREADABLE = "This timetable could not be read."`
  - `class Missing(LookupError)` raised with `NO_OPTION` for an id that is not an option (also for an id that is not 12 hex characters).
  - `add_files(setup_path, timetable_path, name, source, by) -> entry`. Raises `ValueError` with a sentence when refused.
  - `listing() -> list[entry]`, newest first.
  - `get(oid) -> entry`; `rename(oid, name) -> (old_name, entry)`; `delete(oid) -> entry`.
  - `model(oid) -> dict` (the export model; `ValueError(UNREADABLE)` when the file cannot be read).
  - `files(oid) -> (workbook_path_or_None, sqlite_path)`.
  - `label(entry) -> str`: the name with its date and time as `versions.when` writes it, e.g. `No lunch (14 Dec 2026, 3.10 pm)`.
  - `entry` = `dict(id, name, kind, source, by, added_at, critical, warnings, left_out, config_id, has_workbook)`; `kind` is `"upload"` or `"draft"`; `critical` and `warnings` are `None` for an option that cannot be read; `left_out` is 0 for an upload.

- [ ] **Step 1: Write the failing tests** in `tests/test_options.py`:

```python
def test_a_workbook_pair_becomes_an_option():
    e = add_pair(ROWS, "Plan A")                       # helper: writes workbook(ROWS) and setup_bytes(SPEC) to temp files, calls options.add_files
    assert e["name"] == "Plan A" and e["kind"] == "upload" and e["has_workbook"] and e["left_out"] == 0
    assert isinstance(e["critical"], int) and isinstance(e["warnings"], int)
    sp, tp = options.files(e["id"]); assert os.path.isfile(sp) and tp.endswith("timetable.sqlite")
    m = options.model(e["id"]); assert len(m["lessons"]) == len(direct_model(ROWS)["lessons"])   # direct_model: model_from_files on the same pair
    assert draft.counts(m, None) == dict(critical=e["critical"], warnings=e["warnings"])

def test_a_database_alone_is_kept_as_it_is():
    db = write_own_db(ROWS)                            # helper: write_db(direct_model(ROWS), path, spec=its setup)
    e = options.add_files(None, db, "From a database", "x.sqlite", "Tester")
    assert not e["has_workbook"] and open(options.files(e["id"])[1], "rb").read() == open(db, "rb").read()

def test_refusals():
    raises(ValueError, lambda: options.add_files(None, lessons_xlsx(ROWS), "x", "x.xlsx", "T"), options.NEED_SETUP)
    raises(ValueError, lambda: options.add_files(None, db_without_setup(ROWS), "x", "x.sqlite", "T"), options.NEED_SETUP)
    raises(ValueError, lambda: options.add_files(None, garbage_file(), "x", "x.sqlite", "T"))          # the reader's sentence, starts "Could not read the files"
    raises(ValueError, lambda: add_pair(ROWS, "  "), "Give the timetable a name.")
    raises(ValueError, lambda: add_pair(ROWS, "n" * 61))
    assert count_folders() == before                    # a refused add leaves no folder, not even a .new one

def test_the_limit_is_20():
    fill_to(20); raises(ValueError, lambda: add_pair(ROWS, "one more"), options.FULL); assert len(options.listing()) == 20

def test_listing_is_newest_first_and_two_may_share_a_name(): ...
    # two "Same" options: both listed, different ids, options.label() differs or equals only when added in the same minute

def test_rename_and_delete():
    old, e2 = options.rename(e["id"], "New name"); assert old == "Plan A" and options.get(e["id"])["name"] == "New name"
    options.delete(e["id"]); raises(options.Missing, lambda: options.get(e["id"])); raises(options.Missing, lambda: options.get("../x"))

def test_a_damaged_option_is_listed_and_said():
    open(options.files(e["id"])[1], "wb").write(b"garbage")
    line = next(x for x in options.listing() if x["id"] == e["id"]); assert line["critical"] is None and line["warnings"] is None
    raises(ValueError, lambda: options.model(e["id"]), options.UNREADABLE)

def test_counts_do_not_follow_the_live_setup():
    was = options.get(e["id"]); change_live_setup()     # PUT /api/setup with a teacher removed
    assert options.get(e["id"])["critical"] == was["critical"] and options.get(e["id"])["warnings"] == was["warnings"]

def test_adding_and_deleting_touch_nothing_else():
    snap = tree_hash(DATA, skip="options"); e = add_pair(ROWS, "t"); options.delete(e["id"]); assert tree_hash(DATA, skip="options") == snap
```

- [ ] **Step 2: Run** `$PY tests/test_options.py`. Expected: fails with `ModuleNotFoundError: No module named 'options'`.

- [ ] **Step 3: Implement `options.py`.** Decisions the tests do not fix:
  - A folder is built as `ODIR/<id>.new` and moved into place with `os.replace`; a failed add removes it (as `versions._make`).
  - An uploaded database that carries a setup is copied byte for byte as `timetable.sqlite`. A Lessons workbook with its setup workbook is read with `model_from_files(setup, timetable)` and written with `write_db(m, path, spec=m["setup"])`. A database with no setup inside plus a workbook is read with the workbook and written the same way.
  - `option.json` holds the entry's fields plus `checked = dict(code=versions.CHECKS, critical, warnings)` and `t=time.time_ns()`. `listing()` and `get()` work the counts out again only when `checked["code"] != versions.CHECKS`, and write them back.
  - `config_id` is `str(((m["setup"].get("school") or {}).get("config_id")) or "").strip()`.
  - One `threading.RLock` of the module guards every write and the folder listing; no model is built while it is held, except inside `add_files`.
  - `model(oid)` keeps the last 4 models in a dict keyed by `(oid, mtime_ns of timetable.sqlite)`; nothing may change a cached model.

- [ ] **Step 4: Run** `$PY tests/test_options.py`. Expected: exit 0, last line `ok` (follow the other suites' last line).

- [ ] **Step 5: Commit** `options.py tests/test_options.py` with `feat: a store of timetable options, each read against its own setup`. The first commit of the branch also adds the spec, the mockup and this plan.

---

### Task 2: From the draft, and back to the draft

**Files:**
- Modify: `options.py`
- Test: `tests/test_options.py`

**Interfaces:**
- Consumes: `draft.exists()`, `draft.model_now()` -> `(model, setup record, fx)` (the draft with its changes applied, checked against the live setup; `fx["pool"]` are the lessons in Not placed), `draft._count(pool)`, `draft.save(setup_path, timetable_path, source, spec, by=, out=)`, `store.load_setup()` -> `(spec, version)`.
- Produces:
  - `NO_DRAFT = "There is no draft on step 8."`
  - `add_draft(name, by) -> entry` (`kind "draft"`, `source "The draft on step 8"`, `left_out` = lessons waiting in Not placed). Its counts are of the timetable as it stands: `decisions.json` is not copied, so answers given on step 8 are not carried over.
  - `to_draft(oid, spec, by) -> (model, kept)`: makes the option the draft; `kept` is the version the old draft was kept as, or `None`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_the_draft_becomes_an_option_with_the_setup_of_that_moment():
    save_draft(ROWS); e = options.add_draft("With my changes", "Tester")
    assert e["kind"] == "draft" and e["source"] == "The draft on step 8" and not e["has_workbook"]
    before = options.get(e["id"]); change_live_setup()
    m = options.model(e["id"]); assert teacher_removed_from_live not in live_teachers() and teacher_removed_from_live in [t["name"] for t in m["teachers"]]
    assert (options.get(e["id"])["critical"], options.get(e["id"])["warnings"]) == (before["critical"], before["warnings"])

def test_changes_made_on_step_8_are_in_the_option():      # move one lesson with POST /api/draft/fix (as tests/test_board.py does), then add_draft: the option has it at the new time

def test_lessons_in_not_placed_are_counted_as_left_out():  # lift one lesson; add_draft(...)["left_out"] == 1 and the option's model has one lesson fewer

def test_no_draft_is_said():
    remove_draft(); raises(ValueError, lambda: options.add_draft("x", "T"), options.NO_DRAFT)

def test_work_on_this_one_replaces_the_draft_and_keeps_the_old_one():
    save_draft(ROWS); n = versions.count(); e = add_pair(OTHER_ROWS, "Other")
    m, kept = options.to_draft(e["id"], live_spec(), "Tester")
    assert kept and versions.count() == n + 1 and draft.info()["source"] == "Other" and options.get(e["id"])   # the option stays
    assert live_setup_bytes() == live_setup_bytes_before                                                       # steps 1 to 7 untouched
```

- [ ] **Step 2: Run** `$PY tests/test_options.py`. Expected: the new tests fail with `AttributeError: module 'options' has no attribute 'add_draft'`.

- [ ] **Step 3: Implement.** `add_draft` takes `draft._lock` only to read the model, writes it with `write_db(m, path, spec=rec["spec"])` and counts it as any option is counted (read back with no `spec`). `to_draft` calls `draft.save(None, files(oid)[1], get(oid)["name"], spec, by=by, out=got)` and returns `(m, got.get("kept"))`.

- [ ] **Step 4: Run** `$PY tests/test_options.py` then `$PY tests/test_compare.py` and `$PY tests/test_board.py`. Expected: all exit 0.

- [ ] **Step 5: Commit** `feat: an option from the step 8 draft, and an option made the draft`.

---

### Task 3: The two rights and the admin tick

**Files:**
- Modify: `accounts/rights.py` (`_SHARED`, `rights`, `gives`), `accounts/people.py` (`_KNOWN_EXTRAS`, the default record, the reader at line 50), `app.py` (`RIGHTS` at line 147; the admin change handling near lines 2279 to 2360, 2607 and 2774, wherever `"timetable", "relief", "admin"` are listed as the true/false extras), `static/admin.js` and `static/adminview.js` (the tick in a person's panel)
- Test: `tests/test_accounts.py`, `tests/test_admin.py`, `tests/adminview.test.js`

**Interfaces:**
- Produces:
  - Right names `"options"` (look and compare) and `"options.manage"` (add, rename, delete, download, Work on this one), both in `app.RIGHTS`.
  - `extras["options"]`: `True`/`False`, default `False`, saved from the admin page as `{name, extras: {options: bool}}`.
  - `rights()`: anyone who gets `committee` also gets both; `_SHARED["committee"]` gains both; a person with `extras["options"]` signed in through `STRONG` gets `"options"` only.
  - `gives()`: for a person with `"options"` and without `"committee"`, the line `{"text": "Timetable options: looks at and compares timetables that are not published, beside the published one.", "strong": True}`.
  - The admin panel's tick is labelled `Timetable options` with the hint `Looks at and compares timetables that are not published, and every class's and teacher's published timetable beside them. Nothing else.`

- [ ] **Step 1: Write the failing tests:**

```python
# tests/test_accounts.py
P = lambda **ex: dict(group="teacher", extras=dict(timetable=False, relief=False, exams=None, admin=False, **ex))
assert "options" in rights(P(options=True), "password") and "options.manage" not in rights(P(options=True), "password")
assert "options" not in rights(P(options=True), "code")                       # a code is not a strong sign-in
assert {"options", "options.manage"} <= rights(P(timetable=True), "password")
assert not {"options", "options.manage"} & rights(P(timetable=True), "code")  # as committee itself
assert {"options", "options.manage"} <= rights(None, "shared", "committee")
for shared in ("head", "teacher", "student"): assert "options" not in rights(None, "shared", shared)
assert "options" not in rights(dict(group="leader", extras={}), "password")   # not by role
assert any(g["text"].startswith("Timetable options:") and g["strong"] for g in gives(P(options=True), []))
assert not any(g["text"].startswith("Timetable options:") for g in gives(P(timetable=True), []))
# tests/test_admin.py: saving {extras: {options: True}} for a teacher answers 200, is in GET /api/admin's person, writes one history line, and a non-bool answers the UNREAD_CHANGE refusal; an old record without the key reads as False
```

- [ ] **Step 2: Run** `$PY tests/test_accounts.py` and `$PY tests/test_admin.py`. Expected: both fail on the new lines.
- [ ] **Step 3: Implement** in the files above. The history line for the tick follows the wording of the other extras ("gave … Timetable options" / "took away …"): find the place by the `"relief"` extra's line and add `options` beside it.
- [ ] **Step 4: Run** `$PY tests/test_accounts.py`, `$PY tests/test_admin.py`, `$PY tests/test_codes_resets.py`, `node tests/adminview.test.js`, `node tests/people.test.js`, `node --check static/admin.js`. Expected: all exit 0.
- [ ] **Step 5: Commit** `feat: the rights options and options.manage, and the Timetable options tick`.

---

### Task 4: The routes

**Files:**
- Modify: `app.py` (a new section after the Compare page's routes; `_draft_entry` gains a `link="/"` parameter)
- Test: `tests/test_options.py`

**Interfaces:**
- Consumes: Task 1 and 2's `options` functions; `_save_uploads(work)`, `by()`, `has()`, `need()`, `safe_name`, `NO_SETUP`, `store.published()`, `store.setup_record()`.
- Produces (JSON unless said; an error is `{"error": sentence}`):
  - `GET /api/options` (needs `options`) -> `dict(options=[entry + label + other_setup], published=dict(published_at=...) or None, can_manage=bool, draft=bool, max=20)`. `other_setup` is `True` unless the entry's `config_id` is exactly `"v<live setup version>"`; `True` when no setup is saved.
  - `POST /api/options` (needs `options.manage`), multipart `setup`, `timetable`, `name` -> 200 the entry; 400 with the sentence when refused.
  - `POST /api/options/draft` (manage), JSON `{name}` -> the entry; 400 `NO_DRAFT`; 409 `NO_SETUP`.
  - `POST /api/options/<oid>/rename` (manage), JSON `{name}`; `DELETE /api/options/<oid>` (manage); both 404 `NO_OPTION`.
  - `GET /api/options/<oid>/download?file=timetable|setup` (manage) -> the file, named `safe_name(entry name) + ".sqlite"` or `+ " - setup.xlsx"`; 404 when there is no workbook.
  - `POST /api/options/<oid>/work` (manage) -> `dict(kept=version name or None)`; 409 `NO_SETUP`; 404.
  - History lines through `_draft_entry(what, text, where="Timetable options", link="/options")`: `Added timetable option “<name>” (<source>)`, `Renamed timetable option “<old>” to “<new>”`, `Deleted timetable option “<name>”`, `Made timetable option “<name>” the draft on step 8` followed by `; the draft before is kept as version “<kept>”` when there was one.

- [ ] **Step 1: Write the failing tests** (clients: `c` the committee code, `READER` a made-up teacher with the tick signed in with a password as `tests/test_admin.py` signs people in, `TEACHER` the same without the tick, `STUDENT` the student code, `NOSE` not signed in):

```python
def test_who_may_do_what():
    for cl, look, manage in ((c, 200, 200), (READER, 200, 401), (TEACHER, 401, 401), (STUDENT, 401, 401), (NOSE, 401, 401)):
        assert cl.get("/api/options").status_code == look
        assert post_pair(cl, ROWS, "x").status_code == manage
        for u, how in ((f"/api/options/{OID}/rename", "post"), (f"/api/options/{OID}", "delete"), (f"/api/options/{OID}/work", "post"), (f"/api/options/{OID}/download?file=timetable", "get"), ("/api/options/draft", "post")):
            assert getattr(cl, how)(u, json=dict(name="y")).status_code in ((200, 400, 404, 409) if manage == 200 else (401,))
    assert READER.get("/api/options").get_json()["can_manage"] is False
def test_the_tick_taken_away_ends_it_at_once():           # untick READER on the admin API; READER.get("/api/options") is 401 with no new sign-in
def test_upload_by_route_and_history():                   # 200; GET lists it first with label and other_setup; one history line "Added timetable option “Plan A” (timetable.xlsx)"
def test_other_setup_flag():                              # an option added from the draft right now has other_setup False; after any saved setup change it is True
def test_no_live_setup():                                 # on a second app data folder with options copied in and no setup: GET /api/options 200, /work 409 NO_SETUP
def test_download_names_are_safe():                       # rename to '../<b>&"x' then download: Content-Disposition holds no '/', '<' or '"' beyond its own quotes; file=setup on an option without workbook is 404
def test_work_route_records_and_keeps():                  # 200, kept named, the history line with the kept version, GET /api/draft's source is the option's name
def test_a_damaged_option_does_not_break_the_list():      # spoil one file: GET /api/options is 200 and that entry has critical None
def test_unknown_ids_are_404():                           # 'zzzzzzzzzzzz', '..', 'abc' on every <oid> route: 404 NO_OPTION
```

- [ ] **Step 2: Run** `$PY tests/test_options.py`. Expected: the new tests fail with 404 for `/api/options`.
- [ ] **Step 3: Implement** the routes. Uploads are saved in a `tempfile.mkdtemp(prefix="tt-")` folder removed in `finally`, as `draft_upload` does. A `ValueError` is 400, `options.Missing` 404; any other exception is logged with `app.logger.exception` and answered 400 `Could not do that: <error>`.
- [ ] **Step 4: Run** `$PY tests/test_options.py`, `$PY tests/test_history.py`, `$PY tests/test_history_draft.py`. Expected: exit 0.
- [ ] **Step 5: Commit** `feat: the routes of Timetable options, with their history lines`.

---

### Task 5: One option opened in the published look

**Files:**
- Modify: `options.py` (`page`), `app.py` (`GET /options/<oid>`), `ttgen/timetable_page.html` (a banner kind), `ttgen/export.py` only if `html_data` drops unknown `app` keys
- Test: `tests/test_options.py`, `tests/test_look.py` if it checks the template's banner

**Interfaces:**
- Consumes: `ttgen.export.render_html(m, "full", app=dict(...), title=)` as `draft.preview_page` calls it (`draft.py` line 388).
- Produces:
  - `options.page(oid, full, tabs=None) -> str` (HTML). `full=True` (the route passes `has("options.manage")`): `app=dict(mode="committee", tabs=None, pdf=False, files=[], home="/options", homeLabel="Back to the options", banner=f"Timetable option “{name}”. This is not the published timetable.", bannerKind="option", topbar=dict(area="options", page=""))`, title `f"Option · {name} · {school name}"`. `full=False` (a reader with only the tick): the same call with `mode="teacher"` and `tabs=[t for t in TABS["teacher"] if t != "students"]` on `dict(m, students=[])`. This is the mode `/timetable` gives a member of staff who sees the whole timetable (`app.py` `timetable()`, `TABS`): `html_data` then strips the planning data (allowances, class sizes, after-school marks, notes), the page holds no student, and teacher-only periods stay (view `"full"`). `TABS` lives in `app.py`, so the route passes the tab list in: `options.page(oid, full, tabs=None)`.
  - The template draws a banner of `bannerKind "option"` in purple `#5b2a86` with white text; every other banner looks as before.
  - `GET /options/<oid>` (needs `options`): 200 the page; 404 a small page with `NO_OPTION` and a link "Back to the options"; an unreadable option 200-less: status 500 is not allowed, answer 409 with `UNREADABLE` in the same small page.

- [ ] **Step 1: Write the failing tests:**

```python
def test_an_option_opens_in_the_published_look():
    r = READER.get(f"/options/{OID}"); html = r.get_data(as_text=True)
    assert r.status_code == 200 and "This is not the published timetable." in html and '"bannerKind":"option"' in html and '"pdf":false' in html and "Back to the options" in html
    assert CLASSES[0] in html
def test_a_reader_gets_no_students_and_no_planning_data():   # add an option whose setup has students, an allowance and a class size: READER's page data has "students":[] and no allowance or size value; c's page (the committee) has them; a teacher-only period of the option is in both
def test_a_name_with_markup_is_text():                     # rename to '</script><b>x&' : the page holds no '</script><b>' and node --check passes on its last script
def test_open_needs_the_right_and_a_real_option():         # TEACHER and NOSE are redirected to /login (302); a deleted id is 404 with NO_OPTION; a spoiled option is 409 with UNREADABLE
def test_opening_changes_nothing():                        # tree_hash(DATA) is equal before and after three opens
```

- [ ] **Step 2: Run.** Expected: 404 for `/options/<oid>`.
- [ ] **Step 3: Implement.** Then cut the template's last `<script>` into a scratch file and run `node --check` on it.
- [ ] **Step 4: Run** `$PY tests/test_options.py`, `$PY tests/test_look.py`, `$PY tests/smoke.py`, and every `tests/*view.test.js` with node. Expected: exit 0.
- [ ] **Step 5: Commit** `feat: a timetable option opened in the published look, under its own banner`.

---

### Task 6: The list page, the Home tile, the bar and step 8's link

**Files:**
- Create: `static/options.html`, `static/options.js`, `static/optionsview.js` (pure functions, loaded by the page and by node, written as `static/adminview.js` is)
- Modify: `app.py` (`GET /options`; `TILES`; `_BAR_LABEL`, `_BAR_KEY`, `_BAR_MORE`), `static/style.css`, `static/app.js` (a link "Timetable options" beside step 8's Versions button)
- Test: `tests/optionsview.test.js`, `tests/test_options.py`, `tests/test_topbar.py`

**Interfaces:**
- Consumes: Task 4's routes.
- Produces:
  - `GET /options` (needs `options`) -> `static/options.html`.
  - Tile `("Timetable options", "Look at and compare timetables that are not published", "/options", ("options",))` after "Special timetable"; bar label `Timetable options`, key `options`, placed under More. `"Timetable options"` joins `GREYED`: a ticked person signed in with a code sees the tile greyed with `Sign in with your password to open this.` and the bar item greyed, as the Committee page is.
  - `OptionsView.line(entry) -> {title, counts, from, note}` where `counts` is `"0 critical · 12 warnings"` or `"This timetable could not be read."`, `from` is `"<source> · added by <by>, <added_at as versions.when>"`, and `note` is `"1 lesson in Not placed was left out."` / `"<n> lessons in Not placed were left out."` / `""`, followed for `kind "draft"` by `"Answers given on step 8 are not carried over."`.
  - `OptionsView.defaultName(fileName) -> string`: the file's name without its extension, cut to 60 characters.
  - `OptionsView.workQuestion(entry) -> string`: `Make “<name>” the draft on step 8? The draft there now is kept as a version. Steps 1 to 7 are not changed.` plus, when `entry.other_setup`, ` This timetable was made on another setup, so step 8 will list where it differs from steps 1 to 7.`
  - `OptionsView.compareHref(entry, list, hasPublished) -> string`: `/options/compare?a=published&b=o:<id>` when something is published, else `a` is the next other option; `""` when there is nothing to compare with.

- [ ] **Step 1: Write the failing node tests** for the four functions above with the exact strings, including: 1 and 3 lessons left out; an unreadable entry; a `kind "draft"` entry's note ends `Answers given on step 8 are not carried over.` and an upload's does not; a 90-character file name; `other_setup` true and false; `compareHref` with nothing published and one option -> `""`. And in `tests/test_options.py`: `/options` is 200 for `c` and `READER`, 302 for `TEACHER`; `/api/topbar` (as `tests/test_topbar.py` reads it) lists `options` for `READER` and not for `TEACHER`; the Home page of `READER` has the tile; a ticked person signed in with their code gets the greyed tile and `/api/topbar` answers 200 with the greyed item (no error), and an unticked one gets neither.
- [ ] **Step 2: Run** `node tests/optionsview.test.js`. Expected: `Cannot find module`.
- [ ] **Step 3: Implement the page** as the mockup's first screen:
  - The heading `Timetable options` and the line `Timetables to look at and compare. None of these is published, and adding one changes nothing on steps 1 to 9.`
  - For `can_manage`: the add card with the two numbered boxes of step 8's upload card (copy its behaviour: click or drop, a ✓ name with Remove, box 2 faded for a `.sqlite`), a name box filled by `defaultName`, the button `Add to the options`, and `Add the draft on step 8 as an option` (greyed with the hint `There is no draft on step 8.` when `draft` is false; it asks for a name in the page's dialog, filled with `Draft · <today>`).
  - `Published timetable` first when there is one (Open goes to `/timetable`, Compare to the compare page), then the options newest first.
  - Buttons: Open, Compare (hidden when `compareHref` is `""`), and for `can_manage` Work on this one, Rename, Download (two links when there is a workbook), Delete. Delete asks `Delete “<name>”? This cannot be undone.` Work on this one asks `workQuestion` and afterwards goes to `/` (step 8).
  - Without `can_manage` the page shows only Open and Compare, and no add card.
  - Every sentence from the server is shown as text in a message line at the top; a 401 sends the page to `/login`.
- [ ] **Step 4: Run** `node tests/optionsview.test.js`, `node --check static/options.js`, `node --check static/app.js`, `$PY tests/test_options.py`, `$PY tests/test_topbar.py`. Expected: exit 0. Then the browser check: a scratch server on its own hostname with made-up data; with REAL pointer actions (`left_click`, not console `.click()`): add a pair, add the draft, rename, delete, Work on this one (the dialog's two forms), sign in as a reader with only the tick and see no add card; repeat at a 375 px width. Write one line per check saying which kind of action it was. Re-try step 8's Versions button after the `app.js` edit.
- [ ] **Step 5: Commit** `feat: the Timetable options page, its tile and its place in the bar`.

---

### Task 7: Two timetables side by side

**Files:**
- Create: `static/options-compare.html`, `static/options-compare.js`
- Modify: `options.py` (`sources`, `week_of`, `names_of`), `app.py` (`GET /options/compare`, `GET /api/options/week`), `static/optionsview.js`, `static/style.css`
- Test: `tests/test_options.py`, `tests/optionsview.test.js`

**Interfaces:**
- Consumes: `ttgen.export.class_view(m, c)`, `teacher_view(m, t)`, `room_view(m, r)` (what the published page and the PDFs draw: lessons, the day structure's breaks, and for a teacher the teacher-only periods of `staff_cells`); read them first and shape `week_of` from them. `compare.week` is NOT enough (lessons only). `compare._published_model(rec)` is NOT used (it needs the live setup): the published side is `store.published()["model"]`.
- Produces:
  - A source is `"published"` or `"o:<id>"`.
  - `options.sources() -> [dict(src, label)]`: "Published timetable" first when there is one, then every readable option newest first.
  - `options.names_of(src) -> dict(class=[...], teacher=[...], room=[...])` in the model's own order; `options.week_of(src, view, name) -> week or None` (`None` when that timetable has no such name). `week = dict(days=[day names], cells=[dict(d=day index, m0=start in minutes of the day, m1=end, kind="lesson"|"break"|"staff", title, detail)])`: `title` is the subject's short name (or the break's or teacher-only period's name), `detail` what the published page writes under it for that view (room and teacher).
  - `GET /api/options/week?a=&b=&view=class|teacher|room&name=` (needs `options`) -> `dict(sources, a=dict(src, label, week), b=dict(src, label, week), view, name, names=[...], gone=bool)`. `names` is `a`'s names followed by those only `b` has. A missing or deleted `a` or `b` falls back to the first source (for `a`) and the first other source (for `b`) with `gone=True`; a missing `name` is the first of `names`; a bad `view` is `class`. Fewer than two sources: 400 `There is nothing to compare with yet.`
  - `OptionsView.scale(weekA, weekB) -> {from, to}` in minutes of the day: the smallest `m0` and the largest `m1` of any cell of either week (a `null` week is skipped).
  - `OptionsView.ends(week) -> [{day, text}]`: for each day, the largest `m1` among its `lesson` and `staff` cells (a break never counts), as `"<day> ends <time>"` with the time as `schooltime.js` writes it; a day with neither is left out.
  - `OptionsView.address(state) -> string`: `/options/compare?a=…&b=…&view=…&name=…`, each value through `encodeURIComponent`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_two_weeks_come_back_each_on_its_own_days():
    j = READER.get(f"/api/options/week?a=o:{A5}&b=o:{B10}&view=class&name={CLASSES[0]}").get_json()   # A5: a 5-day setup; B10: the same school on 10 days with longer periods
    assert len(j["a"]["week"]["days"]) == 5 and len(j["b"]["week"]["days"]) == 10 and j["gone"] is False
    assert all(c["m0"] < c["m1"] and c["kind"] in ("lesson", "break", "staff") for side in "ab" for c in j[side]["week"]["cells"])
def test_a_name_only_one_side_has():                       # a teacher only in B10: j["a"]["week"] is None, j["b"]["week"] has cells, the name is in j["names"]
def test_a_week_holds_breaks_and_teacher_only_periods():   # a class's week has kind "break" cells from its day structure; a teacher's week in an option whose setup has a teacher-only period has one kind "staff" cell with that period's name; a class's week has none
def test_published_is_a_side():                            # publish ROWS (as tests/test_compare.py's test_published_compares does); a=published works and is first in sources
def test_published_side_needs_no_live_setup():             # with the setup file moved away the same call still answers 200
def test_a_deleted_option_falls_back():                    # b=o:<deleted id>: 200, gone True, b is another source
def test_nothing_to_compare_with():                        # one option and nothing published: 400 "There is nothing to compare with yet."
def test_week_needs_the_right():                           # TEACHER 401
```

Node tests: `scale` of a 7.30–1.30 week and a 7.30–3.20 week is `{from: 450, to: 920}`; `scale(null, w)` is `w`'s own; `ends` leaves out a day with only a break, counts a `staff` cell that ends after the last lesson, and writes `"Mon ends 2.40 pm"`; `address` escapes `&` and spaces in a name.

- [ ] **Step 2: Run.** Expected: 404 for `/api/options/week`; `OptionsView.scale is not a function`.
- [ ] **Step 3: Implement** the page as the mockup's third screen: two source pickers, the Class / Teacher / Room switch, one name picker driving both sides; each side's week drawn on its own days with lessons placed by clock time on the shared `scale`; `Not in this timetable` for a `null` week; `ends` under each side; when `gone`, the line `That timetable is no longer among the options.`; the address kept up to date with `history.replaceState(null, "", address(state))`; two columns above 760 px, one below. No marks for differences. Look first at how `static/compare.js` (`grid`) and the published page draw a week, and reuse what fits.
- [ ] **Step 4: Run** `$PY tests/test_options.py`, `node tests/optionsview.test.js`, `node --check static/options-compare.js`. Expected: exit 0. Browser check with real pointer actions on the scratch server: change each picker, the switch and the name; a 5-day beside a 10-day timetable; a name only one side has; open a copied address in a new tab; a 375 px width.
- [ ] **Step 5: Commit** `feat: two timetables side by side on one clock scale`.

---

### Task 8: Real files, every suite, the notes

**Files:**
- Create: `docs/superpowers/plans/2026-12-15-timetable-options-notes.md`

- [ ] **Step 1: Real files, counts only.** (Before the build, 2026-12-15: a real database written again with `write_db(m, spec=m["setup"])` and read back with no `spec` kept all 2,000 rows and the same counts.) On a scratch `DATA_DIR`, add the three real databases from `~/Desktop/CTSS/CTSS_TIMETABLE/2027 Timetable Generation/` (`Final V1`, `Final V1 (No lunch)`, `Final V1 (No lunch Mon-Tue)`) with `options.add_files(None, path, …)`. Expected counts against each one's own setup, measured on 2026-12-15 before the build: `0 critical, 225 warnings`; `0, 255`; `0, 230`. Time `add_files`, `listing()` (first and second call), `page(oid)` and one `/api/options/week`; anything over 1 s goes in the notes with its cause. Delete the scratch folder. Print no name from the files.
- [ ] **Step 2: Every suite.** Run each `tests/test_*.py` and `tests/smoke.py` with `PY`, each `tests/*.test.js` with node, and `node --check` on every changed script, one at a time, judging each by its exit status. Run the slow ones (`--full` on test_typed, test_helper, test_fixes, smoke) last and alone; a failure there is compared with the same suite on `origin/main` in a detached scratch worktree before it is called a fault of this branch.
- [ ] **Step 3: The names check.** `git diff origin/main --stat` and a grep of the diff for the school's full name and for real people's names: expect 0 hits.
- [ ] **Step 4: Write the notes file:** every ruling made during the build, known limits, what was not tried in a browser, the real-file numbers, and the spec's eleven calls still waiting for the lead's word.
- [ ] **Step 5: Commit** `docs: notes of the Timetable options build`.
