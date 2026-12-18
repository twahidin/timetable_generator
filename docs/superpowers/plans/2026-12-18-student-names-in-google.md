# Student Names in a Google Sheet Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** No student's name is ever written to the site's disk; names are read from a Google Sheet into memory and put onto pages and on-demand files as they are made.

**Architecture:** Names are taken off on the way in and put on on the way out, both in the site's own layer. `nonames.py` strips setups, ops and uploaded files; `student_names.py` holds the `{id: name}` copy read from Google. `ttgen/` keeps its ability to carry a name (the skill's copy must stay equal), and a model built from a name-free setup already has `name == id`.

**Tech Stack:** Python 3 / Flask, plain JavaScript, openpyxl, sqlite3, reportlab; new: `google-auth[requests]`.

**Spec:** `docs/superpowers/specs/2026-12-18-student-names-in-google-design.md`. Read it before any task.

## Global Constraints

- Two stages, each its own pull request: Stage 1 = Tasks 1 to 7 (deployable alone, the site shows IDs); Stage 2 = Tasks 8 to 14.
- Student names only. Teacher names are untouched.
- The Student ID alone is a student's key, compared as trimmed text. No "id or name" fallback in the site's layer.
- Nothing under `DATA_DIR`, no log line and no history word carries a student's name.
- `ttgen/` and `skill/school-timetable-generator/scripts/ttgen/` stay byte-equal (`tests/test_rules.py`); the two `ttgen` edits (the checks text in Task 2, the page template in Task 9) are made in both copies and the skill version goes from `2026-11.13` to `2026-12.1`.
- No test calls Google, uses a real key, or calls a model API. Tests use made-up names only; the repo never gets the school's full name or real people's names.
- Variables: `STUDENT_NAMES_SHEET`, `STUDENT_NAMES_TAB` (optional), `STUDENT_NAMES_KEY`. Never shown, logged or sent to a browser.
- The sentinel is one made-up word, `SENT = "Zyxwvqponm"`, so no line wrap can split it.
- Tests that look for leftover temporary folders set `tempfile.tempdir` to their own scratch folder first, so another session's `tt-*` folders are never counted.
- Tests are plain-assert scripts on a scratch `DATA_DIR`, run as `../timetable_generator/.venv/bin/python tests/<name>.py` (written `PY` below); page tests as `node tests/<name>.test.js`.
- Builders and reviewers: NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`; never `pkill`/`killall` by name; stop only processes you started, by PID. Commit trailer: `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
- After any edit of `ttgen/timetable_page.html`: cut out the last `<script>` and run `node --check` on it; use `/* */` comments inside its long lines.
- Messages are in the site's plain words, as given in this plan where quoted.

## Review Focus

1. **A student with no ID in an uploaded file**: the name would sit in the ID's place. Expected: the upload is refused with the count, nothing kept. (Test in Task 3.)
2. **A request that fails half way through an upload**: expected: its temporary folder is gone. (Test in Task 3.)
3. **Old data on the volume with names**: expected: the one-off clean removes every one, once, and the site starts even when a file cannot be cleaned. (Tests in Task 6.)
4. **Google slow, down, or the sheet unshared**: expected: every page opens within its usual time and shows IDs; the last good copy is kept. (Tests in Task 8.)
5. **The sheet has an ID twice, an ID with spaces around it, a numeric-looking ID, or a row with no ID**: expected: first row wins, trimmed text match, counted on the card. (Tests in Task 8.)

## File Structure

| File | Responsibility |
|---|---|
| `nonames.py` (new) | Take names off a setup, ops, a workbook, a database; count no-ID students |
| `names_clean.py` (new) | The one-off clean of the volume |
| `student_names.py` (new) | The memory copy of `{id: name}`, its reader, its status |
| `store.py`, `history.py`, `students.py`, `draft.py`, `options.py`, `versions.py`, `app.py` | Call the above at their save and show points |
| `static/app.js`, `static/admin.js`, `static/exams.js`, `ttgen/timetable_page.html` | ID as key; names from a block the server adds |
| `tests/test_no_names.py` (new) | The sentinel test |
| `tests/test_student_names.py` (new) | The names source and the way out |

---

# Stage 1: stop saving names

### Task 1: `nonames.py`, the strippers

**Files:** Create `nonames.py`; Test `tests/test_nonames.py`.

**Interfaces (Produces):**
- `NO_ID = "{n} students have no Student ID. Give every student their Student ID: it is how the site finds the name."` (singular form `"1 student has no Student ID. …"`)
- `NEED_ID = "Give every student their Student ID: it is how the site finds the name."`
- `strip_spec(spec: dict) -> int`: removes the key `name` from every dict in `spec["students"]`, in place; returns how many had one.
- `strip_ops(ops: list) -> list`: a new list; an `["add","students",row,…]` op gets a copy of the row without `name`; a `["set","students",rid,"name",…]` or `["merge","students",rid,"name",…]` op is dropped; every other op is the same object.
- `no_id(spec: dict) -> int`: student rows whose `id` is empty after `str().strip()`.
- `clean_workbook(path: str) -> int`: if the workbook has a `Students` sheet, empties every cell under its `Name` header (header found as `ttgen/reader.py` finds it), saves in place; returns cells emptied. A workbook with no Students sheet is left untouched (not re-saved).
- `clean_db(path: str) -> int`: in a timetable database (`ttgen/database.py` layout), `UPDATE students SET name = id`, and the stored setup in `meta` rewritten through `strip_spec`; returns rows changed. A file that is not such a database raises `ValueError`.
- `clean_files(setup_path: str | None, timetable_path: str) -> None`: reads the setup the files carry (workbook via `ttgen.reader.read_template`, database via `ttgen.database.read_db`), raises `ValueError(NO_ID…)` when `no_id` > 0, then cleans each file in place by its kind. Idempotent.
- `clean_model(model: dict) -> int`: for a published model: each `model["students"][i]["name"] = id`; `strip_spec` on `model["setup"]` and `model["checked_setup"]` when present; returns names removed.

- [ ] **Step 1: Write the failing tests** in `tests/test_nonames.py` (plain asserts, sentinel `SENT = "Zyxwvqponm"`): `strip_spec` on two students returns 2 and `SENT not in json.dumps(spec)`, teachers' `name` untouched; `strip_ops` drops a set-name op, strips an add, leaves a teachers add identical (`is`); `no_id` counts `""`, `"  "` and a missing `id`; a workbook made with `ttgen.template.write_template` from a spec with named students: after `clean_workbook`, `read_template(path)` students have no name and classes, groups and IDs are equal to before; a database made with `ttgen.database.write_db`: after `clean_db`, `SENT.encode()` is not in the file's bytes and `read_db` students' names equal their IDs; `clean_files` raises `ValueError` whose text starts `"1 student has no Student ID"` for a workbook with one ID-less named student and leaves the file's bytes unchanged; `clean_files` twice gives equal bytes for the database.
- [ ] **Step 2: Run** `PY tests/test_nonames.py`. Expected: `ModuleNotFoundError: nonames`.
- [ ] **Step 3: Implement `nonames.py`** to the interfaces above. After `clean_db`, run `VACUUM` so removed text does not stay in free pages.
- [ ] **Step 4: Run** `PY tests/test_nonames.py`. Expected: ends `ok`.
- [ ] **Step 5: Commit** `feat: nonames, take student names off setups, ops and uploaded files`.

### Task 2: the server never saves a name; saved words use the ID

**Files:** Modify `store.py` (`_load`, `replace_setup`, `apply_changes`, `restore`), `history.py:27` (`_NAME_FIELD`), `students.py` (`key`, `record`, `why_not`, `_text`, `people_stamp`), `app.py` (past-setups key near `:1094`, the look-up line near `:2006`, `/api/students/published` text), `ttgen/export.py:403` and the skill's copy, `skill/school-timetable-generator/SKILL.md:8`; Test `tests/test_no_names.py` (new, grows in later tasks), update `tests/test_students.py`, `tests/test_history.py`, `tests/test_putback.py`, `tests/test_codes_resets.py` expectations.

**Interfaces:**
- Consumes: `nonames.strip_spec`, `strip_ops`, `NEED_ID`.
- Produces: `students.key(row) -> str` = `str(row.get("id") or "").strip()`; `students.record(row)` with `id=key(row)`, `name=key(row)`; history label of a student row = its ID; `store.replace_setup` raises `ValueError(nonames.NO_ID…)` for a setup with a no-ID student (so `PUT /api/setup`, `/api/import` and `store.restore` answer 400 with it and change nothing).
- Produces, in `tests/no_names_scan.py` (shared by the later tests): `SENT`; `scan(folder) -> list[str]`, the relative paths that hold the sentinel. It looks at: every file's and folder's own name; raw bytes as UTF-8 and UTF-16 (both byte orders); zip members (xlsx included) by member name and inflated content, recursively; every text cell of every table of a sqlite file; a pickle by `pickle.load` then `json.dumps(default=str)`; a PDF's inflated streams (`zlib` over each `stream…endstream`), which reaches its outline, title and file names. **A PDF's page text cannot be read this way** (the export embeds Carlito as a TrueType subset, `ttgen/export.py:639-643`): page text is covered by `watch_models()`, a context manager that wraps `ttgen.export.export_all`, `write_pdfs`, `student_view`, `code_slips_pdf` as imported by `store`, `students` and `app`, records each model or view handed to them, and whose `.dirty()` lists the calls whose argument held the sentinel.

- [ ] **Step 0: Prove the scan can see.** In `tests/test_no_names_scan.py`: plant the sentinel, one at a time, in a file name, a JSON file, a UTF-16 text file, an xlsx cell, a zip member's name, a zip member's content, a zip inside a zip, a sqlite cell, a pickle, a PDF outline entry made by `ttgen.export.write_pdfs` and that PDF inside a zip; assert `scan` names each. Assert `watch_models().dirty()` is non-empty when `export_all` is given a model whose student has the sentinel as name. Run it: expected `ok`. No later "scan is empty" claim counts without this.
- [ ] **Step 1: Write the failing tests** in `tests/test_no_names.py`: `PUT /api/setup`, `/api/import` and a restore of a restore point, each with one no-ID named student, answer 400 starting `"1 student has no Student ID"` and leave the setup as it was. Then, through the signed-in test client, `PUT /api/setup` with a spec whose student has `name=SENT`, then `POST /api/setup/changes` with an add of a second named student, a `set` of `name`, a delete of the first (a restore point is made: lower `store.POINT_EVERY` to 0), and a refused op carrying `SENT`; assert `scan(DATA) == []`, `GET /api/setup` students have no `name`, the history text of the add is `"Added S002"`, and a put back of the delete works. An add of a student with `id=""` is refused with `nonames.NEED_ID`; so is a `set` of `id` to `""`. `students._text` for one updated student reads `"Published timetable updated for S001."`. The checks text reads `"…e.g. S001, S002."`.
- [ ] **Step 2: Run** `PY tests/test_no_names.py`. Expected: FAIL at the first `scan`.
- [ ] **Step 3: Implement.** `store`: `strip_spec` in `replace_setup` and in `_load` (bump `v` and rewrite when it removed any, as `ensure_ids` does); `strip_ops` first thing in `apply_changes`, before the check, the log, history and `_refused_entries`; the ID rule inside the same place refusals are collected. `history._NAME_FIELD["students"] = "id"`. `students`: key, record, `why_not` ("no Student ID"), `_text` with IDs only. `app.py`: past-setups groups keyed by ID; look-up line `f"Looked up the code of {sid} ({cls})"`. `ttgen/export.py:403`: `', '.join(s['id'] for s in sclash[:5])`, same edit in the skill's copy, skill version to `2026-12.1`.
- [ ] **Step 4: Run** `PY tests/test_no_names.py`, `test_students.py`, `test_history.py`, `test_putback.py`, `test_codes_resets.py`, `test_rules.py`. Expected: each ends `ok`.
- [ ] **Step 5: Commit** `feat: the setup, its history and the published students hold no student name`.

### Task 3: uploads are cleaned before anything is kept

**Files:** Modify `app.py` (`_uploaded_timetable` `:1110`, `/api/import` `:776`, every `tempfile.mkdtemp(prefix="tt-")` user at `:1136, :1175, :1344, :1407, :1655, :1861`), `draft.py:78` (`save`), `options.py` (the upload add near `:108`), `store.py:374` (`publish`), `store.py:421` (`swap_model`), `store.py:443` (`remake_files`); Test `tests/test_no_names.py`.

**Interfaces:** Consumes `nonames.clean_files`, `clean_model`, `strip_spec`.

- [ ] **Step 1: Write the failing tests** (append): a setup workbook and a timetable database, both carrying `SENT`, uploaded through each route: `/api/import` (answer's students have no `name`), the draft upload, Save a version, Open a version, an option added by upload and by "from the draft", Publish from the draft, a student change that follows onto the published timetable, then `store.remake_files()`. After each: `scan(DATA) == []`. The published zip holds `Students/<class>/S001.pdf`. An upload whose workbook has one named student with no ID answers 400 with text starting `"1 student has no Student ID"`, and the draft is as before. With `nonames.clean_files` patched to raise `RuntimeError`, the request answers 500 and `glob(tempfile.gettempdir() + "/tt-*") == []` (the test's own scratch temp folder); the same glob is empty after every successful upload above. Every `scan` in this task is paired with `watch_models().dirty() == []` around the flow.
- [ ] **Step 2: Run** `PY tests/test_no_names.py`. Expected: FAIL at the draft upload's `scan`.
- [ ] **Step 3: Implement.** `_uploaded_timetable(work, keep_names=False)` calls `nonames.clean_files(sp, tp)` right after `_save_uploads` and before `model_from_files`; `/api/export` (`app.py:1130`, which uses it and keeps nothing) passes `keep_names=True` and is otherwise unchanged; `/api/import` cleans its file the same way; and again (idempotent, defence in depth) at the top of `draft.save`, the option upload and `store.publish`. `store.publish`, `swap_model` and `remake_files` call `nonames.clean_model(m)` before `export_all` and before the pickle. Every `mkdtemp` user removes its folder in a `finally`. `/api/export` is left as it is (spec: it keeps nothing).
- [ ] **Step 4: Run** `PY tests/test_no_names.py`, `test_options.py`, `test_history_draft.py`, `test_routes.py`, `smoke.py`. Expected: each ends `ok`.
- [ ] **Step 5: Commit** `feat: uploaded workbooks and databases are kept without student names`.

### Task 4: the Students step works by ID

**Files:** Modify `static/app.js` (`stuKey` `:817`, issues `:770-801`, the table `:1915-1928`, the panel `:3007-3032`, `readStudents` `:3276`, `fillIds` `:3321`, `stuApply` `:3330`); Test `tests/students_paste.test.js`, `tests/studentview.test.js`.

**Interfaces (Produces):** `stuKey(s)` = `String(s.id || "").trim()`; `readStudents(text)` returns `{students, left_out_names: n, …}` where no student has `name`; `fillIds` is deleted.

- [ ] **Step 1: Write the failing tests** in `tests/students_paste.test.js`: a paste with header `ID, Name, Class, Groups` gives students with no `name` key and `left_out_names === 2`; a paste with no ID column gives every row the issue `"Row 1: no Student ID."` and no made-up ID; a paste with no header row naming an ID column (`S001, 1A, 1EL1`, or `Zyxwvqponm, 1A, 1EL1`: the two cannot be told apart) reads no students and gives the message `"The first row must name the columns, and one must be Student ID."`; the old guess of a headerless layout is removed. In `tests/studentview.test.js`: the new-student panel has no Name box and refuses Save with an empty ID with the toast `"Give the Student ID."`.
- [ ] **Step 2: Run** `node tests/students_paste.test.js`. Expected: FAIL (a `name` key is present).
- [ ] **Step 3: Implement.** Remove `fillIds` and its call; after a paste that left names out, the status line under the box reads `"Names were left out: the site reads them from the Google Sheet."`; the table has no Name column and search matches ID and class (Stage 2 adds the read-only column); the page never sends an add of a student row with an empty ID (a new row exists only once its panel is saved with an ID). After removing `fillIds`, grep that no caller is left; `node --check static/app.js`.
- [ ] **Step 4: Run** every `node tests/*.test.js` one by one. Expected: all pass.
- [ ] **Step 5: Commit** `feat: the Students step takes the Student ID as the key and leaves names out`.

### Task 5: `student_names` skeleton; what needed names says so

**Files:** Create `student_names.py`; Modify `plan/talk.py` (talk start near `:133`), `exams/seating.py:203` and its route in `app.py`, `app.py` `/student-codes` sort `:1986`, `static/exams.js:878`, `static/admin.js:720`; Test `tests/test_student_names.py` (new), `tests/test_plan.py`, `tests/test_exams.py`.

**Interfaces (Produces, final signatures; Stage 2 fills the reader):**
- `student_names.get() -> dict[str, str]` (Stage 1: `{}`), `name(sid: str) -> str` (the name, else `sid`), `ready() -> bool` (Stage 1: `False`), `join(model: dict) -> dict` (a shallow copy of a published model whose `students` are copies with `name` set by `name(id)`; the model given is never changed).
- `plan.talk.NO_NAMES = "Plan with AI cannot start: the site has not read the student names, so it could not hide one typed here."`
- `exams` seat order refusal: `"Seat by name needs the student names from the Google Sheet. Pick another order."`

- [ ] **Step 1: Write the failing tests**: `student_names.name("S001") == "S001"`, `join(m)["students"][0]["name"] == "S001"` and `m` unchanged; starting a talk with a published timetable that has students raises/answers `NO_NAMES` when `ready()` is False, and starts when the timetable has no students; making seats with order `"name"` answers 400 with the sentence above, other orders work; `/student-codes` lists by ID.
- [ ] **Step 2: Run** `PY tests/test_student_names.py`. Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement** the skeleton and the three refusals; sorts that used the name fall back to the ID without error.
- [ ] **Step 4: Run** `PY tests/test_student_names.py`, `test_plan.py`, `test_exams.py`, `test_codes_resets.py`, `node tests/exams.test.js`, `node tests/plan.test.js`. Expected: pass.
- [ ] **Step 5: Commit** `feat: Plan with AI and seat-by-name say they need the student names`.

### Task 6: the one-off clean

**Files:** Create `names_clean.py`; Modify `app.py` near `:4857` (before `students.resume_files()`); Test `tests/test_names_clean.py`.

**Interfaces (Produces):**
- `names_clean.MARK = os.path.join(store.DATA, "names_clean.json")`
- `names_clean.run() -> dict | None`: `None` when `MARK` exists; else cleans and writes `MARK` as `dict(at=store.now(), changed=<files rewritten>, removed_students=<no-ID students removed>, left=[<relative paths that could not be cleaned>])` and returns it.
- `names_clean.report() -> dict | None`: `MARK`'s content.
- Covers, under `DATA`: `setup.json`; `setup_history/*.json`; `runs/*/work.json`; `draft/` and each `draft_versions/<id>/` (`setup.xlsx`, `timetable.*`); `options/<id>/`; `published/` (`model.pkl` via `nonames.clean_model`, `setup.xlsx`, `timetable.*`, `meta.json` `problems` rebuilt from the cleaned model's checks, then `meta["files_behind"] = True` so `resume_files` remakes the downloads); `history/*` (student entries: `name` removed from `was`/`now`/`op` rows; `label` and `text` made again from the ID when the entry's row has one, else `"A student change (name removed)"`); `exams/schedules/*.json` only for IDs of removed no-ID students.
- A student row with no ID is removed everywhere (its name is its ID). A file that raises while being cleaned goes to `left` and is not touched.
- Every rewrite goes to a temporary file beside the original, is read back, then renamed over it; `published/` is done under `store._publishing` and `store._lock`; leftover `published.new`, `published.old`, `published.files*`, `draft.new` and `*.new` folders are deleted first.
- Before cleaning, every student name found (setup, restore points, published model, uploads) is held in memory as a set; after cleaning, the whole of `DATA` is searched for each (the Task 2 `scan`, moved into `nonames.py` as `nonames.holds(folder, words) -> list[str]` so the site can use it) and any path still holding one is added to `left`. The names are never written or logged.
- Time: gunicorn runs with `--timeout 600` and one worker (`Dockerfile:9`) and the clean runs at import, before the worker answers. The marker is written with `state="running"` before the first rewrite and `state="done"` at the end; a start that finds `"running"` does not clean again at import: it starts the site and runs the rest in one background thread, so a slow clean cannot loop the worker. `report()` gives the state.

- [ ] **Step 0: Make the old-shape fixture with main's own code.** `tests/make_old_data.py <checkout of main> <out folder>`: run from a detached scratch worktree of main 097e89e (`git worktree add --detach <scratch> 097e89e`, removed afterwards), it drives main's app through its test client with the sentinel as a student's name: save, add, rename a student (the entry's `was`/`now` are name strings), edit a field (the name is the label inside `text`), delete, a refused op, a restore point, a draft upload, a saved version, an option, publish, a followed student change, a code look-up. The folder it makes is the fixture; it is built in the test run, never committed.
- [ ] **Step 1: Write the failing tests** in `tests/test_names_clean.py`, on that fixture plus these hand-made additions (a `setup.json` with named students and one no-ID named student; one restore point; a `runs/x/work.json`; a draft and a saved version from named files; an option; a published folder made with `nonames.clean_model` patched to a no-op; history lines "Added Zyxwvqponm", "Published timetable updated for Zyxwvqponm (S001)." and a look-up line; an exam schedule seating the no-ID student; one unreadable `setup_history/1.json` with `SENT` in garbage bytes). Then `r = names_clean.run()`: `scan(DATA)` equals exactly that one unreadable file; `r["left"] == ["setup_history/1.json"]`; `r["removed_students"] == 1`; `watch_models().dirty() == []` for the remake that follows; a start that finds the marker `"running"` answers `/healthz` at once and finishes in the background; the history texts read `"Added S001"` / `"Published timetable updated for S001."`; a second `run()` is `None`; importing `app` on a fresh old-shape folder runs it before the first request.
- [ ] **Step 2: Run** `PY tests/test_names_clean.py`. Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement** `names_clean.py`; call `names_clean.run()` in `app.py` inside its own `try` that prints a warning without a name and lets the site start.
- [ ] **Step 4: Run** `PY tests/test_names_clean.py`, `test_no_names.py`. Expected: `ok`.
- [ ] **Step 5: Commit** `feat: a one-off clean takes student names out of everything already saved`.

### Task 7: Stage 1 finish

- [ ] **Step 1:** Run every suite, quick then `--full` (`test_typed`, `test_helper`, `test_fixes`, `smoke`), each judged by its exit status; every `node tests/*.test.js`; `node --check static/app.js`; the cut-out script of `ttgen/timetable_page.html` through `node --check`.
- [ ] **Step 2:** Browser check on a scratch server with made-up data, opened as `http://<name>.localhost:<port>`, with real pointer actions: paste a list with names on the Students step (names left out, line shown), add one student by the panel, publish, open the published page and a student's own page (IDs shown), History (IDs).
- [ ] **Step 3:** On the school's real setup, counts only: students with no ID (expected 0), names removed by `strip_spec`, files the clean would change.
- [ ] **Step 4:** Write `docs/superpowers/plans/2026-12-18-student-names-in-google-notes.md` (rulings, limits, what was not tried). Commit.

---

# Stage 2: read the sheet and show names

### Task 8: the names source

**Files:** Modify `student_names.py`, `requirements.txt` (`google-auth[requests]>=2.30,<3`); Test `tests/test_student_names.py`.

**Interfaces (Produces):**
- `REFRESH = 300`, `RETRY = 60`, `TIMEOUT = 5` (seconds).
- `fetch() -> list[list[str]]`: the tab's rows as shown text. The only function that talks to Google: service-account credentials from `STUDENT_NAMES_KEY` with scope `https://www.googleapis.com/auth/spreadsheets.readonly`, `GET https://sheets.googleapis.com/v4/spreadsheets/{id}/values/{tab or first tab}` (`FORMATTED_VALUE`). Tests replace `student_names.fetch`.
- `parse(rows) -> (dict[str, str], dict)`: header row found by a cell equal (case-blind, trimmed) to `Student ID` or `ID` and one equal to `Name`; IDs trimmed text; first row wins for an ID met twice; second value = `dict(twice=n, no_id=n)`. Raises `ValueError("The sheet needs a column headed Student ID and one headed Name.")` when no header row is found.
- `get()`, `name()`, `ready()`, `join()` as in Task 5, now real: `get()` never blocks longer than `TIMEOUT`; a copy older than `REFRESH` is refreshed by one background thread while the old copy is served; a failed read keeps the last good copy and is tried again after `RETRY`.
- `refresh() -> dict`: read now (blocking, for the Admin button); returns `status()`.
- `status(site_ids: Iterable[str] = ()) -> dict(set_up: bool, read_at: str | None, names: int, missing: int, twice: int, no_id: int, error: str | None)`; `error` is one of: `"The sheet is not shared with the robot account."` (403), `"The sheet or its tab was not found."` (404), `"Google refused the key."` (401 or a credentials error), `"Google could not be reached."` (anything else), or `parse`'s sentence. Never the key, the sheet ID or a name.
- `stamp() -> str`: a hash that changes when the names change (for Plan with AI and the page cache key).

- [ ] **Step 1: Write the failing tests**: `parse` with a header on row 2, extra columns, `" S001 "` trimmed, `"007"` kept as text, a twice-met ID (first wins, `twice == 1`), a nameless-ID row (`no_id == 1`), no header (the `ValueError`); `get()` with a fake `fetch` returns the names and `ready()` is True; a `fetch` that sleeps 30 s makes `get()` return within 6 s with `{}`; after a good read, a failing `fetch` leaves the old names and `status()["error"] == "Google could not be reached."`; time moved past `REFRESH` triggers exactly one new `fetch`; with either variable unset `status()["set_up"] is False` and `fetch` is never called; `status()` text never contains the key or sheet ID (a made-up value is searched for).
- [ ] **Step 2: Run.** Expected: FAIL (`parse` missing).
- [ ] **Step 3: Implement.** Nothing in the module opens a file for writing.
- [ ] **Step 4: Run** `PY tests/test_student_names.py`. Expected: `ok`.
- [ ] **Step 5: Commit** `feat: student names read from the Google Sheet into memory`.

### Task 9: names on the timetable pages

**Files:** Modify `ttgen/timetable_page.html` (and the skill's copy) to read names from an optional block; `app.py` `timetable` `:2185-2209`, `/me` `:2224`, `draft.py:388` preview, `options.py:210`; Test `tests/test_student_names.py`, `tests/test_personal_routes.py`.

**Interfaces:**
- The page template gains, beside `/*__DATA__*/null`, a second placeholder `/*__NAMES__*/null`; its script uses `NAMES && NAMES[id]` over the student row's own name wherever a student's name is shown or searched (lines near 185, 323, 494, 503, 782, 847). `render_html` leaves the second placeholder as `null` (the skill's offline page keeps the model's own names).
- `app.py` `names_block(text: str, ids: Iterable[str]) -> str`: replaces `/*__NAMES__*/null` with a JSON `{id: name}` for those IDs from `student_names.get()` (`</` escaped), or returns `text` unchanged when there are none.
- `pub["views"]` keeps the name-free text; `names_block` runs per request: every student for the full view, the one student for `/me`, nothing for the `student` and `staff` views.

- [ ] **Step 1: Write the failing tests**: with a fake `fetch` giving `S001 → SENT`, `GET /timetable` as committee contains `SENT`, as the shared student code does not, `GET /me` for S001 contains `SENT` and not S002's name; `pub["views"]` values never contain `SENT`; with `fetch` failing the pages are 200 and contain `"S001"`; `scan(DATA) == []` after all of it.
- [ ] **Step 2 to 4:** run, implement, run (plus the template's cut-out script through `node --check`, `test_rules.py` for the equal copies, `test_look.py`).
- [ ] **Step 5: Commit** `feat: timetable pages show student names read at the moment of asking`.

### Task 10: names on files made on demand, and on exam pages

**Files:** Modify `app.py`: `/pdf/me` `:2245`, `/pdf/students/<id>` `:2280`, `/api/code-slips.pdf` `:1955`, `/api/codes.csv` `:1947` (and `store.codes_csv`), `_exam_view` `:3680`, the seat-making route; `exams/printouts.py:30` (`_names`), `exams/seating.py:203`; Test `tests/test_student_names.py`, `tests/test_exams.py`.

**Interfaces:** Each consumer builds from `student_names.join(model)`; nothing joined is ever passed to a function that writes under `DATA`. Seat order `"name"` sorts by the joined names when `ready()`, else the Task 5 refusal; the saved seats are IDs.

- [ ] **Step 1: Write the failing tests**: each route's bytes hold `SENT` (PDF text extracted, CSV row `1A,S001,Zyxwvqponm,<code>`), the PDF download name is `"Zyxwvqponm timetable.pdf"`; `/files/book/students` and the zip do not hold `SENT`; an exam's seat plan printout and its Excel hold `SENT`, the stored schedule file does not; seat order `"name"` orders by name with names read; with `fetch` failing every route answers 200 with IDs; `scan(DATA) == []`.
- [ ] **Step 2 to 4:** run, implement, run (`test_exams.py`, `test_exams_relief.py`, `test_personal_routes.py`, `test_codes_resets.py`).
- [ ] **Step 5: Commit** `feat: PDFs, slips, the codes file and exam printouts carry names when made`.

### Task 11: names on the Students step, the code look-up and the Admin list

**Files:** Modify `app.py` (new `GET /api/student-names`, `/student-codes` `:1994-2011`, `/api/admin/students` `:3393`), `static/app.js` (the Students table), `static/admin.js:520,720`; Test `tests/test_student_names.py`, `tests/studentview.test.js`, `tests/adminview.test.js`.

**Interfaces:**
- `GET /api/student-names` (the `setup` right or the `admin` right; 403 otherwise) → `{"names": {id: name}, "ready": bool}`; `Cache-Control: no-store`.
- Students step: a read-only Name column filled from that answer, search matches it, a row whose ID has no name while `ready` shows `"no name in the sheet"` in muted text; under the table: `"Names are kept in the Google Sheet and cannot be changed here."`
- `/student-codes` and the Admin list join names and sort by name, by ID when there are none; their history line stays ID-only.

- [ ] **Step 1: Write the failing tests** (route answers and rights; the page tests for the column, the muted mark and that no save op ever carries `name`).
- [ ] **Step 2 to 4:** run, implement, run (every `node tests/*.test.js`, `test_admin.py`, `test_codes_resets.py`, `test_no_names.py`).
- [ ] **Step 5: Commit** `feat: the Students step, the code look-up and the Admin list show names from the sheet`.

### Task 12: the Admin page's "Student names" card

**Files:** Modify `app.py` (`GET /api/admin/student-names`, `POST /api/admin/student-names/read`), `static/admin.js`, the admin page's markup; Test `tests/test_admin.py`, `tests/adminview.test.js`.

**Interfaces:** `GET` → `student_names.status(<published student IDs>)` plus `clean=names_clean.report()`; `POST` → `student_names.refresh()` then the same answer. Admin right only. Card words: not set up: `"Student names are not set up. The site shows Student IDs until this is done."` with the eight setup steps of the spec; set up: `"{names} names read from the Google Sheet at {read_at}."`, then one line per non-zero count (`"{missing} students on the site have no name in the sheet."`, `"{twice} Student IDs are in the sheet twice; the first row is used."`, `"{no_id} rows in the sheet have no Student ID."`), the error sentence when there is one, the button **Read again now**; and `"Old saved copies were cleaned of names on {at}: {changed} files changed."` with the `left` paths listed when any.

- [ ] **Step 1: Write the failing tests** (rights; both states; the answer never holds the key, the sheet ID or a name).
- [ ] **Step 2 to 4:** run, implement, run.
- [ ] **Step 5: Commit** `feat: the Admin page says whether the student names are being read`.

### Task 13: Plan with AI hides names from the sheet

**Files:** Modify `plan/talk.py:80-88` (`_names`, `_stamp`), `students.py:262` (`people_stamp`); Test `tests/test_plan.py`.

**Interfaces:** `_names` builds `Names` from `student_names.join(model)["students"]`; `_stamp` includes `student_names.stamp()`; a talk starts when `ready()` or the timetable has no students, else `NO_NAMES`.

- [ ] **Step 1: Write the failing tests**: with names read, a typed line holding `SENT` reaches the fake model without `SENT`; with `fetch` failing from the start, the talk does not start (`NO_NAMES`) and the fake model is never called; the names changing in the sheet moves `_stamp`.
- [ ] **Step 2 to 4:** run, implement, run (`test_plan.py`, `node tests/plan.test.js`, `node tests/names.test.js`).
- [ ] **Step 5: Commit** `feat: Plan with AI hides the student names read from the sheet`.

### Task 14: Stage 2 finish

- [ ] **Step 1:** Extend `tests/test_no_names.py`: with names read, walk every "on the way out" row of the spec once, then `scan(DATA) == []` and no `tt-*` temporary folder is left.
- [ ] **Step 2:** Every suite, quick and `--full`, as in Task 7 Step 1.
- [ ] **Step 3:** Browser check on made-up data with a fake reader set by a test-only variable `STUDENT_NAMES_FAKE=<path to a CSV>` (refused when `store.on_railway()`): the Students step column, the published page's search by name, a student's own page, the Admin card and Read again now, an exam seat plan; then the same pages with the fake reader failing (IDs).
- [ ] **Step 4:** Counts on the school's real setup (counts only). Update the notes file. Write the lead's setup steps from the spec into `README.md` under a "Student names" heading. Commit.
