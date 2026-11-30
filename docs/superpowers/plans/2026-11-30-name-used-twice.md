# A name used on two rows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A room, class or teacher name on two rows is a critical line on its own step, on Will it fit?, and on steps 8
and 9 (Publish off, server refuses in the same words); any other Publish failure is said in words.

**Architecture:** One pure check, `ttgen/spec.names_twice(spec)`, with a page twin `static/names.js` `Names.twice(spec)`
in the same words. The server's twin feeds `ttgen/checks.findings` (step 7 and the skill) and `draft._warned` (steps 8 and
9, crit `"name"`); the page's feeds `issues()` (steps 1, 2, 4). `draft_publish` gains a catch-all.

**Tech Stack:** Python 3.11 / Flask, plain JavaScript (Node for unit tests), plain-assert test files.

**Spec:** `docs/superpowers/specs/2026-11-30-name-used-twice-design.md`

## Global Constraints

- Work in the worktree `/Users/joetay/Developer/tt-generator/tt-name-twice` (branch `name-used-twice`). Python is
  `../timetable_generator/.venv/bin/python`. Commit with the trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. Never `pkill`/`killall` by name or pattern; stop only
  processes you started, by PID. Never push.
- Names are compared after `clean_name` (runs of whitespace made one space, ends trimmed) and `.lower()` (JS
  `toLowerCase()`); a blank name is never compared.
- Exact words, `{n}` in digits, wheres joined by `"; "`:
  - `{name} is on {n} rows of step 1 (Venues): {where}; {where}. Each room needs its own name: rename or delete all but one.`
  - `{name} is on {n} rows of step 2 (Classes): {where}; {where}. Each class needs its own name: rename or delete all but one.`
  - `{name} is on {n} rows of step 4 (Teachers): {where}; {where}. Each teacher needs its own name: rename or delete all but one.`
  - `{name}`: the cleaned name of the first row that has it, as written.
  - `{where}` for a venue: place = `building` and `level {floor}` joined by a space (each only when not blank), then
    `", {capacity} seats"` when capacity, as text and trimmed, is all ASCII digits and not zero; for a class: its `level`;
    for a teacher: its `dept`. Each part cleaned with `clean_name`. When the where is empty: `row {i + 1}`.
- The skill's `ttgen` copy (`skill/school-timetable-generator/scripts/ttgen/`) stays byte-identical to `ttgen/`
  (`tests/test_rules.py` `the_skill_copy_is_identical`): copy every changed `ttgen/*.py` there in the same commit.
- Skill version becomes `2026-11.13`.
- The school is only ever "CTSS" in code, docs and commits; made-up names only in tests.

## Review Focus

- Names that differ only in capitals or spaces ("Chemistry lab 1" and " Chemistry  Lab 1") are one name: line given.
- Three rows of one name: one line naming all three wheres, given to each of the three rows; step 9 lists it once.
- Several blank names (rows being typed): no line.
- The line goes when the setup is fixed, with no new upload: step 9 and Publish follow the setup as it is now.
- A step 8/9 warning with `where = {step}` and no class must not break step 8's board panel, "Ways to settle this" or
  "Show me" (none of them offered for it).

---

### Task 1: The server's check, Will it fit?, the skill

**Files:**
- Modify: `ttgen/spec.py` (new `names_twice` after `venue_problems`; `SKILL_VERSION = "2026-11.13"`)
- Modify: `ttgen/checks.py` (`findings`: one CRITICAL finding per repeated name, right after the `venue_problems` line)
- Copy both to `skill/school-timetable-generator/scripts/ttgen/`
- Modify: `skill/school-timetable-generator/SKILL.md` (version line; a changelog line after the 2026-11.12 one:
  `In 2026-11.13 the check names a room, class or teacher name used on two rows of Venues, Classes or Teachers as Critical: rename or delete all but one before generating.`),
  `README.md` (version in the line that names it)
- Modify version asserts: `tests/test_check_sums.py:207,212`, `tests/test_combined.py:370`, `tests/test_parents.py:182-184`,
  `tests/test_staff_periods.py:232`, `tests/test_rules.py:17` (2026-11.12 → 2026-11.13)
- Create: `tests/test_names_twice.py` (plain-assert, `t(f)` runner as `tests/test_combined.py`)

**Interfaces:**
- Produces: `names_twice(spec: dict) -> list[dict]`, each `dict(list="venues"|"classes"|"teachers", rows=[int, ...]
  (0-based row indexes in row order, two or more), name=str, text=str)`; ordered venues, classes, teachers, then by the
  first row of each name. Name fields: venues `room`, classes `class`, teachers `name`. Missing lists count as empty.

- [ ] **Step 1: Write the failing tests** in `tests/test_names_twice.py`, on `ttgen.samples.secondary()` with rows changed:
  - `two_rooms`: venue rows 0 and 1 renamed "Lab A" (building "Block C", floor "1", capacity 40) and " lab  a " (building
    "Block C", floor "4", capacity 44) → exactly one entry `dict(list="venues", rows=[0, 1], name="Lab A", text="Lab A is on 2 rows of step 1 (Venues): Block C level 1, 40 seats; Block C level 4, 44 seats. Each room needs its own name: rename or delete all but one.")`.
  - `three_rows_one_line`: three classes named "1A" → one entry, rows of all three, wheres their levels.
  - `teachers_by_department`: two teachers "Mr Tan" with depts "Science" and "Maths" → text ends `step 4 (Teachers): Science; Maths. Each teacher needs its own name: rename or delete all but one.`
  - `blank_and_missing_parts`: two venues "X" with no building, floor or capacity → wheres `row {i+1}`; capacity "0",
    "40.0" and None give no seats part; only building given → `Block D`.
  - `blank_names_never_count`: three venues with room "" or "  " → `[]`.
  - `sample_is_clean`: `names_twice(secondary()) == []`.
  - `findings_say_it_critical`: `checks.findings(sp)` for `two_rooms` holds exactly one finding with that text,
    `level == checks.CRITICAL`, `area == "venues"`.
- [ ] **Step 2: Run** `../timetable_generator/.venv/bin/python tests/test_names_twice.py` — expect an ImportError /
  AttributeError for `names_twice`.
- [ ] **Step 3: Implement** `names_twice` in `ttgen/spec.py` and the `findings` line in `ttgen/checks.py`
  (`for x in names_twice(spec): add(CRITICAL, x["list"], x["text"])`); bump the version and the asserts; copy the two
  files to the skill copy.
- [ ] **Step 4: Run** `tests/test_names_twice.py`, `tests/test_rules.py`, `tests/test_check_sums.py`,
  `tests/test_combined.py`, `tests/test_parents.py`, `tests/test_staff_periods.py` — all pass.
- [ ] **Step 5: Commit** `feat: the setup check names a room, class or teacher name used on two rows (skill 2026-11.13)`.

### Task 2: The page's twin on steps 1, 2 and 4

**Files:**
- Create: `static/names.js` (`var Names = (function () { ... })();` and `module.exports` for Node, as `static/venueview.js`)
- Modify: `static/index.html` (`<script src="/static/names.js"></script>` before `app.js`)
- Modify: `static/app.js` `issues()` (after the `VenueView.problems` line, ~753)
- Create: `tests/names.test.js` (as `tests/venueview.test.js`)

**Interfaces:**
- Consumes: Task 1's words and order.
- Produces: `Names.twice(spec) -> [{list, rows, name, text}]`, the same entries as `names_twice` for the same spec.
  Cleaning as `VenueView.cleanName`; seats test `/^[0-9]+$/` on `String(cap == null ? "" : cap).trim()` and not zero.

- [ ] **Step 1: Write the failing tests** in `tests/names.test.js`: the same seven cases as Task 1 (minus `findings`),
  with the same expected strings written out (a comment names `tests/test_names_twice.py` as the twin).
- [ ] **Step 2: Run** `node tests/names.test.js` — expect `Cannot find module '../static/names.js'`.
- [ ] **Step 3: Implement** `Names.twice`; in `issues()` add
  `Names.twice(S.spec).forEach(x => x.rows.forEach(i => add(x.list, i, x.text, true)));`.
- [ ] **Step 4: Run** `node tests/names.test.js`, `node tests/venueview.test.js`, `node --check static/app.js` — pass.
- [ ] **Step 5: Commit** `feat: steps 1, 2 and 4 say a name used on two rows, as the server does`.

### Task 3: Steps 8 and 9 refuse on the server, and any other Publish failure is said

**Files:**
- Modify: `draft.py` (`Critical`, `_warned`, `publish`, `printouts`, `database`; new `NamesTwice`, `names_refusal`,
  `_setup_warnings`, `SETUP_GROUP`)
- Modify: `app.py` (`draft_publish` ~1491, `draft_printouts` ~1521, `draft_download` ~1198)
- Test: `tests/smoke.py` (new `test_` functions near `test_publish_is_refused_while_a_critical_mistake_remains`)

**Interfaces:**
- Consumes: `ttgen.spec.names_twice`.
- Produces: warnings `verify.warning(f"setup:{list}:{name.lower()}", "setup", text, group=SETUP_GROUP[list],
  where=dict(step=list), crit="name")`, one per entry, first in the list; `SETUP_GROUP = {"venues": "Step 1 · Venues",
  "classes": "Step 2 · Classes", "teachers": "Step 4 · Teachers"}`. `class NamesTwice(Exception)`;
  `names_refusal(spec) -> str` (first entry's text, else ""). `Critical(count, text=None)`: message `text or critical_text(count)`.

- [ ] **Step 1: Write the failing tests** in `tests/smoke.py`:
  - `test_a_name_used_twice_is_critical_on_step_9`: `_clash_draft()` then `_settle_clash()` (critical 0); rename one
    venue to another's name with `POST /api/setup/changes` as smoke.py:1189 does (`client`, `since` = the setup's `v`,
    `ops = [["set", "venues", <its _id>, "room", <the other's room>]]`); `GET /api/draft`
    has `critical >= 1` and one warning with `crit == "name"`, `kind == "setup"`, `where == {"step": "venues"}`;
    `POST /api/draft/publish` → 409, `error` == that warning's text, nothing published; `POST /api/draft/printouts` and
    `GET /api/draft/download` → 409 with the same `error`; `POST /api/draft/decide` with `answer "step5"` → refused.
    Rename back: no `crit == "name"` warning, publish → 200.
  - `test_an_unexpected_publish_error_is_said`: replace `A.draft.publish` with a function raising
    `RuntimeError("disk full")` (restore in `finally`); `POST /api/draft/publish` → 500 and
    `{"error": "Could not publish the timetable: disk full"}`.
- [ ] **Step 2: Run** `../timetable_generator/.venv/bin/python tests/smoke.py` — the two new tests fail.
- [ ] **Step 3: Implement**: `_warned` puts `_setup_warnings(m["checked_setup"])` first; `publish` raises
  `Critical(j["critical"], names_refusal(rec["spec"]) or None)`; `printouts` and `database` raise
  `NamesTwice(names_refusal(spec))` before any export when it is not ""; the three routes answer
  `{"error": str(e)}, 409` for `NamesTwice` (before their generic handlers); `draft_publish` ends its `try` with
  `except Exception as e: app.logger.exception("publishing the draft"); return {"error": f"Could not publish the timetable: {e}"}, 500`.
- [ ] **Step 4: Run** `tests/smoke.py`, `tests/test_fixes.py`, `tests/test_verify.py`, `tests/test_helper.py`,
  `tests/test_refit.py`, `tests/test_versions.py`, `tests/test_compare.py`, `tests/test_routes.py` — pass (the setup
  warnings reach every list `_warned` makes, saved versions' counts included).
- [ ] **Step 5: Commit** `feat: steps 8 and 9 list a name used twice as critical; Publish says any failure in words`.

### Task 4: Steps 8 and 9 on the page, a browser check, the real setup

**Files:**
- Modify: `static/draft.js` (`KINDS` gets `"setup"` first; `KIND_TEXT.setup = "The setup's lists"`; `critWord("name")`
  = `"Name used twice"`; new `stepOf(w)`, exported)
- Modify: `static/app.js` (`publishHTML` row ~3987 and step 8's warning `row` ~3958: a `Go to step N` button)
- Test: `tests/draft.test.js`

**Interfaces:**
- Consumes: Task 3's warning shape.
- Produces: `Draft.stepOf(w) -> {step: "venues"|"classes"|"teachers", label: "Go to step 1"|"Go to step 2"|"Go to step 4"} | null`
  (null unless `w.crit === "name"` and `w.where.step` is one of the three). The button is
  `<button data-step="${stepAt(s.step)}">${esc(s.label)}</button>` (the existing `data-step` click handler moves there),
  in place of "Show on step 8"/"Find it on step 8" on step 9, and added on step 8.

- [ ] **Step 1: Write the failing tests** in `tests/draft.test.js`: `group` puts a `"setup"` warning's kind first with
  title "The setup's lists"; `critWord("name") === "Name used twice"`; `stepOf` gives the three labels and null for a
  `crit "room"` warning, a `where` of null, and a `where.step` of `"lessons"`.
- [ ] **Step 2: Run** `node tests/draft.test.js` — fail.
- [ ] **Step 3: Implement** in `draft.js` and the two rows in `app.js`.
- [ ] **Step 4: Run** `node tests/draft.test.js`, `node --check static/app.js` — pass.
- [ ] **Step 5: Browser check** on a scratch server (sample secondary school, own data folder, a temporary launch entry,
  opened as `http://names.localhost:<port>/`, real `left_click`s): rename a room on step 1 to another's name → a red line
  on both rows in step 1's things to fix; step 7 Will it fit? lists it as critical; upload the sample's timetable on
  step 8 → "The setup's lists" with the line and "Go to step 1" (no "Show me", no "Ways to settle this"); step 9 lists
  it under Critical mistakes with "Go to step 1", Publish is off; the button opens step 1; rename back → the lines go
  and Publish is on. A screenshot of step 9 for the lead (sample data only).
- [ ] **Step 6: Real setup, counts only**: `names_twice` on the reader's output of the newest CTSS setup workbook
  (highest `vN` in its folder) → print only the number of entries per list (expect 0).
- [ ] **Step 7: Commit** `feat: steps 8 and 9 show a name used twice with a way to its step`; then every suite (quick
  and `--full`), notes file `docs/superpowers/plans/2026-11-30-name-used-twice-notes.md` with rulings and what was not
  tried in a browser.
