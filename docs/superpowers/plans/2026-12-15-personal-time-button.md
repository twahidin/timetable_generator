# Personal Time button Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On step 6's Teachers tab the committee gives every teacher a one-hour "Personal Time" teacher-only period, sees the counts before saving, and re-chooses the hours that clash after lessons move.

**Architecture:** A pure rule module (`ttgen/personal.py`) works on a setup and the placed lessons of a model. Two committee-only routes in `app.py` make a proposal and save it as ONE tagged change through `store.apply_changes`. The page (`static/staffperiods.js` helpers, `static/app.js` card/panel/folded group) only shows and asks; History draws a tagged save as one line.

**Note (final fix wave):** the rule module now lives at `personal.py` in the repository root (beside `draft.py` and `sync.py`), not `ttgen/personal.py`: `ttgen/` must stay file-for-file equal to the skill's copy. Read `ttgen/personal.py` below as `personal.py`.

**Tech Stack:** Python 3 / Flask (`app.py`), plain JS in `static/`, plain-assert tests (`tests/test_*.py` run with `.venv/bin/python tests/<name>.py`, `tests/*.test.js` run with `node`).

**Spec:** `docs/superpowers/specs/2026-12-15-personal-time-button-design.md` (read it whole before any task).

## Global Constraints

- A Personal Time row is a `spec["staff_periods"]` row with `name.strip() == "Personal Time"`, `all` not true, no `depts`, and exactly one entry in `teachers`. No new field, no workbook column, no skill version change.
- One hour = `ceil(60 / period_minutes)` whole periods. The name and length are not settings.
- No random choice, no model call. Same inputs give the same result.
- Nothing is saved without the panel's "Save these hours"; a stale proposal is refused with exactly: `The setup or the timetable changed since these hours were chosen. Choose again.`
- Texts on the page are copied verbatim from the spec ("What the committee sees").
- The repository is public: never write a real person's or the school's full name; test names are made up, as in `tests/test_staff_periods.py`.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`; never `pkill`/`killall` by name. Stop only processes you started, by PID.
- In `ttgen/timetable_page.html` nothing changes. `ttgen/spec.py`, `relief/`, `exams/` are not changed.
- Commit messages end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. Nothing is pushed.
- Before a task is called done: its own tests, `node --check static/app.js`, `.venv/bin/python tests/test_staff_periods.py`, `node tests/staffperiods.test.js`, `.venv/bin/python tests/test_routes.py`.

## Review Focus

1. A teacher renamed on step 4 since the timetable was published or uploaded: their lessons must still count as theirs (Task 2 test `published_source_follows_renames`).
2. A school with one week (`weeks == 1`, day names without "Odd"/"Even") and day names "Tues"/"Thurs": hours still chosen and written as `Tue`/`Thu` (Task 1 tests `one_week_school`, `long_day_names`).
3. Two people on step 6: one saves Personal Time while the other has unsent edits to a teacher-only row; neither loses work (Task 5 browser check 7).
4. A Personal Time row changed by hand to two days or 40 minutes: kept, counted once, never duplicated by "Also teachers with no hour" (Task 1 test `hand_changed_row_kept`).
5. A saved hour whose periods are no longer lesson time after a Day structure change: counted as a clash and re-chosen (Task 1 test `clash_kinds`).

---

### Task 1: The rule (`ttgen/personal.py`)

**Files:**
- Create: `ttgen/personal.py`
- Test: `tests/test_personal.py` (new, plain-assert style of `tests/test_staff_periods.py`)

**Interfaces:**
- Consumes: `ttgen.spec.staff_rows`, `staff_items`, `staff_people`, `_clock_min`; a model's `lessons` (`dict(d, p, n, teachers=[names], ...)`, 0-based periods) and `days` (list of day names).
- Produces:
  - `NAME = "Personal Time"`
  - `is_personal(row) -> bool`
  - `run_length(school) -> int`
  - `clashes(spec, lessons, days) -> list[dict(id, teacher, why)]`, `why` one of `"lesson" | "not available" | "teacher-only period" | "not lesson time" | "not on step 4"`; `id` is the row's `_id`.
  - `choose(spec, lessons, days, mode) -> dict`, `mode` in `("afresh", "clash", "missing")`:
    `dict(picks=[dict(teacher, week, day, times=[hh:mm, hh:mm], id=<row _id or None>, was=<dict(week, days, times) or None>)], remove=[row _id], none=[teacher], stats=dict(teachers, with_hour, same_slot, most_together, free_now, free_after, tightest=dict(day, time), by_day={"Mon": n, ...}, changed))`.
    `picks` holds only rows that are new or change. `free_now` is computed with no Personal Time row at all; `free_after` with every Personal Time row as it will be.
  - `ops(spec, proposal) -> list` of sync operations: `["set", "staff_periods", id, field, value]` for a changed row (fields `week`, `days`, `times`), `["add", "staff_periods", row, after]` for a new one, `after` = the `_id` of the last row of `staff_periods` so it is appended (`""` would put it first; the row carries a fresh `_id` from `sync.new_id()`), `["del", "staff_periods", id]` for `remove`.
  - `remove_all(spec) -> list` of `del` operations for every Personal Time row.

- [ ] **Step 1: Write the failing tests** in `tests/test_personal.py`, on a small made-up school (3 to 6 teachers, `start_time="07:40"`, `period_minutes=20`, `periods_per_day=26`, two weeks, hand-written `day_structure` and lessons). One test per line:
  - `recognises_rows`: `is_personal` true only for name "Personal Time" (surrounding spaces allowed) with one teacher; false for `all=True`, a department, two teachers, another name.
  - `hour_is_whole_periods`: `run_length` is 3, 2, 2 for 20-, 30-, 40-minute periods.
  - `never_on_lesson_blockout_or_other_period`: after `choose(..., "afresh")` no pick overlaps the teacher's lesson, a "Not available" rule of strength Must, one of strength Prefer, or another teacher-only period; every period of a pick is `L` for some level.
  - `same_slot_both_weeks_else_one_per_week`: a teacher free at the same time in both weeks gets one pick `week="Both"`; a teacher with no common slot gets two picks `Odd` and `Even`; `stats["with_hour"]` counts teachers, not rows.
  - `fewest_choices_first_and_spread`: with two teachers and two possible hours where teacher A has only one, A gets it and B the other; `stats["most_together"] == 1`.
  - `avoids_recess_when_possible`: a pick does not cover an `R` period when the teacher has another candidate, and does when it is the only one.
  - `tie_order`: equal candidates go to the earlier weekday, then the earlier time.
  - `none_listed`: a teacher with no candidate is in `none`, not in `picks`.
  - `clash_kinds`: `clashes` reports each of the five `why` values for rows built to hit them.
  - `mode_clash_keeps_the_rest`: with saved rows where one clashes, `choose(..., "clash")` gives exactly one pick with that row's `id` and its `was`; the others are untouched and counted as placed.
  - `mode_missing_adds`: a teacher with no row gets a pick with `id=None` under `"missing"` and none under `"clash"`.
  - `mode_afresh_replaces_all`: every existing row is either changed in place (same `id`) or unchanged; a teacher's second row is in `remove` when one row now suffices.
  - `hand_changed_row_kept`: a Personal Time row with two days or 40 minutes is not in `picks` under `"clash"`/`"missing"` when it does not clash, and the teacher counts once.
  - `gone_teacher_removed`: a row naming a teacher not on step 4 is in `remove` under every mode.
  - `one_week_school`, `long_day_names`: `weeks=1` with days `Mon..Fri`, and days named `Odd Tues`/`Even Thurs`: picks carry `Tue`/`Thu` and `week="Both"`.
  - `deterministic`: two calls return equal results.
  - `ops_apply`: `sync.apply(copy_of_spec, ops(spec, proposal))` returns nothing refused, and afterwards `clashes` is empty and `[r for r in staff_rows if is_personal(r)]` covers every teacher not in `none`.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_personal.py`; expected: fails on `import ttgen.personal`.
- [ ] **Step 3: Implement** `ttgen/personal.py`. The candidate order of a teacher's hour is the tuple `(covers a recess period of any level, the largest count of teachers already on Personal Time in any of its periods, minus the smallest count of free teachers in any of its periods, weekday index, first period)`, smallest first; teachers are placed in order of `(number of both-weeks candidates, name)`. "Free" = lesson time for some level and the teacher has no lesson, no Teacher "Not available" rule (any strength, rows carrying a `staff` key excluded), and no other teacher-only period. Times are written from `school.start_time` and `period_minutes`.
- [ ] **Step 4: Run** the tests; expected: all pass, last line `N passed`.
- [ ] **Step 5: Commit** `feat: the Personal Time rule (ttgen/personal.py)`.

### Task 2: Routes (`app.py`)

**Files:**
- Modify: `app.py` (new routes beside the setup routes near `post_setup_changes`)
- Modify: `tests/test_routes.py` (list the new routes where every route is listed, committee-only)
- Test: `tests/test_personal_routes.py` (new; Flask test client on a temp data folder, as `tests/test_staff_periods.py`'s route tests and `tests/test_putback.py` do)

**Interfaces:**
- Consumes: Task 1; `draft.exists()`, `draft.model_now()`, `draft.stamp()`, `draft.started_for_some_dates(meta)`, `store.published()`, `store.setup_record()`, `store.apply_changes(ops, client, check=, since=, by=, tag=)`, the renamed-teacher matching `ttgen.spec.renamed_teachers` (as `ttgen.export.model_from_files` uses it).
- Produces:
  - `GET /api/personal-time` (committee) -> `{teachers: <how many have a row>, together: <most together>, clashes: [{id, teacher, why}], source: {kind: "draft"|"published"|null, text}}`.
  - `POST /api/personal-time/choose` body `{mode}` (committee) -> `{mode, stamp, source, picks, remove, none, stats, unplaced: <lessons in Not placed>}`; `409 {error: "There is no timetable yet. Upload one on step 8 first."}` with neither a draft nor a published timetable.
  - `POST /api/personal-time/save` body `{mode, stamp, client}` with `mode` also `"remove"` (committee) -> `{v, sentence}`; `409 {error: <the stale sentence>}` when the stamp no longer matches. The server works the proposal out again itself (the body carries no rows) and applies `personal.ops` (or `remove_all`) as one change tagged `{"personal": sentence}`.
  - Source: the draft with its fixes applied when a draft exists and was not started for some dates; else the main published timetable's model; a special timetable never. `source.text` is `the draft on step 8 (uploaded 15 Dec, 4.02 pm)` or `the published timetable (published 15 Dec, 4.02 pm)`, dates written as the app writes them elsewhere on step 8/9.
  - Stamp: 12 hex of sha1 over `[setup version, source kind, draft.stamp() or the published meta's published_at]`.
  - Sentences: `Gave {n} teachers Personal Time` (first save: no Personal Time row before), `Chose Personal Time again for {n} teachers`, `Removed Personal Time for {n} teachers`; `n` counts teachers; "1 teacher" in the singular.

- [ ] **Step 1: Write the failing tests** in `tests/test_personal_routes.py`:
  - `committee_only`: a head's and a teacher's session get 403 on all three routes.
  - `no_timetable`: 409 with the sentence above.
  - `reads_the_draft_first`, `reads_published_without_a_draft`, `some_dates_draft_is_skipped`: `source.kind` and that picks avoid the lessons of the right timetable.
  - `published_source_follows_renames`: a teacher renamed on step 4 after publishing still has their lessons avoided.
  - `save_applies_one_change`: after choose then save, the setup has one Personal Time row per teacher, the setup version rose by exactly 1, every history entry of that batch carries `personal` equal to `Gave N teachers Personal Time`, and `GET /api/personal-time` reports no clash.
  - `stale_is_refused`: a setup change (or a draft fix) between choose and save gives 409 with the stale sentence and no row is added.
  - `choose_again_changes_in_place`: after moving a lesson onto one teacher's hour in the draft, `mode="clash"` then save changes that row only, keeps its `_id`, and the sentence is `Chose Personal Time again for 1 teacher`.
  - `remove_all`: `mode="remove"` deletes every Personal Time row and no other teacher-only period.
  - `put_back_undoes_the_save`: History's Put back on any entry of the batch restores the rows as before (uses the existing put-back route).
  - `unplaced_counted`: a draft with a lesson in Not placed reports `unplaced == 1`.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_personal_routes.py`; expected: 404s.
- [ ] **Step 3: Implement** the three routes with `@need("committee")`, the source and stamp helpers, and add the routes to `tests/test_routes.py`.
- [ ] **Step 4: Run** `tests/test_personal_routes.py`, `tests/test_routes.py`, `tests/test_putback.py`, `tests/test_history.py`; expected: all pass.
- [ ] **Step 5: Commit** `feat: Personal Time routes: propose, save as one change, remove`.

### Task 3: History shows a tagged save as one line

**Files:**
- Modify: `static/history.js` (`drawList` and `row`)
- Test: `tests/history.test.js`

**Interfaces:**
- Consumes: history entries of kind `setup` carrying `personal: "<sentence>"` and a shared `batch` (Task 2).
- Produces: in the list, the entries of one batch that carry `personal` are drawn as ONE row: the sentence as its text, the time and person of the batch, and the batch's Put back control once. Entries without `personal` are drawn as today.

- [ ] **Step 1: Write the failing test** `a personal batch is one row`: 98 entries with one batch and `personal: "Gave 98 teachers Personal Time"` among ordinary entries produce one row whose text is that sentence, with one Put back; the ordinary entries still produce one row each. Use the test file's existing way of calling the drawing helpers (export a pure helper if the file needs one).
- [ ] **Step 2: Run** `node tests/history.test.js`; expected: the new test fails.
- [ ] **Step 3: Implement**; keep filters and paging as they are (a batch cut by a page boundary shows one row per page part).
- [ ] **Step 4: Run** `node tests/history.test.js` and `.venv/bin/python tests/test_history.py`; expected: pass.
- [ ] **Step 5: Commit** `feat: History draws a Personal Time save as one line`.

### Task 4: Page helpers (`static/staffperiods.js`)

**Files:**
- Modify: `static/staffperiods.js`
- Test: `tests/staffperiods.test.js`

**Interfaces:**
- Produces (added to the exported object):
  - `isPersonal(row) -> boolean` (the same rule as `ttgen.personal.is_personal`)
  - `split(rows) -> { own: [index], personal: [index] }` (indexes into `spec.staff_periods`, in order)
  - `cardText(n, together, clashes) -> string`: `""` for `n == 0`; `98 teachers · at most 5 away together`; `98 teachers · 7 now fall on a lesson` when `clashes > 0`; singular `1 teacher`, `1 now falls on a lesson`.
  - `groupLine(n) -> string`: `Personal Time · 98 teachers`.
  - `modeLabels(clashes, missing, all) -> [string, string, string]`: `Only the 7 teachers whose hour now falls on a lesson`, `Also the 3 teachers with no hour`, `Everyone afresh (replaces all 98, also those changed by hand)`.
  - `statLines(stats, source, unplaced) -> [[label, value]]` for the panel, with the labels of the spec's panel sketch, plus the line `12 lessons are not placed yet: their teachers' hours may clash once they are placed.` when `unplaced > 0`.
  - `changeLine(pick) -> string`: `Mon 10.40–11.40` for a new hour, `Tue 8.00–9.00 → Thu 12.40–1.40` for a changed one (times as `clock12` writes them).

- [ ] **Step 1: Write the failing tests** for each helper with the exact strings above, and one test that `isPersonal` agrees with the server on the rows of Task 1's `recognises_rows`.
- [ ] **Step 2: Run** `node tests/staffperiods.test.js`; expected: new tests fail.
- [ ] **Step 3: Implement** in the file's existing ES5 style.
- [ ] **Step 4: Run** it again; expected: pass.
- [ ] **Step 5: Commit** `feat: step 6 helpers for Personal Time rows`.

### Task 5: The card, the panel and the folded group (`static/app.js`, `static/style.css`)

**Files:**
- Modify: `static/app.js` (step 6 Teachers tab near the `staffRow` code around line 1716; the tab count at line ~1708; the "Things to fix" jump near line 1930)
- Modify: `static/style.css`

**Interfaces:**
- Consumes: Task 2's routes, Task 4's helpers, the page's own `syncNow()` and `takeSpec`/change polling.

- [ ] **Step 1: Build the card** above the Teacher-only periods table (committee only; not in practice mode, not on a head's page): the two sketches of the spec ("before" and "after saving"), its numbers from `GET /api/personal-time`, asked when the Teachers tab opens and after a save.
- [ ] **Step 2: Build the panel** in place under the card: on the button, first `await syncNow()` (unsent edits go first), then `POST /api/personal-time/choose`; show `statLines`, the three-way choice when Personal Time rows exist (default: the first; re-asks on change), "Show each teacher's hour" (a list sorted by teacher, `changeLine` per row, the `none` teachers named under it), `Save these hours`, `Cancel`, and `Nothing is saved yet.`
- [ ] **Step 3: Save**: `await syncNow()`, then `POST /api/personal-time/save` with the stamp; on 409 show the server's sentence in the panel and keep it open; on success close the panel, fetch the setup changes at once (the page's existing polling call) so the rows appear, and refresh the card. The save is not pushed onto the page's Undo list.
- [ ] **Step 4: Fold the rows**: the table lists the committee's own rows as today, then one line `groupLine(n)` with `Show rows` / `Hide rows`; opened, each Personal Time row is an ordinary editable row. The Teachers tab badge counts the group as one. A "Things to fix" jump to a Personal Time row opens the group first.
- [ ] **Step 5: Remove all**: `confirm("Remove Personal Time for 98 teachers?")`, then save with `mode: "remove"`.
- [ ] **Step 6: Browser check** on a scratch server with the sample secondary school (own hostname `http://<name>.localhost:<port>`, a temporary launch entry on a scratch data folder; real pointer actions, one line per check saying which kind):
  1. The card shows; the button opens the panel; counts appear; nothing saved (step 6 table unchanged, History empty).
  2. Save: rows appear folded; card text; History shows one line; Put back removes them.
  3. Open the group, change one row's time by hand, close: still one teacher counted.
  4. On step 8 move a lesson onto a teacher's hour; back on step 6 the card says `1 now falls on a lesson`; Choose again, default choice, the list shows one change; save; step 8's warning is gone.
  5. Change the setup in a second tab between Choose and Save: the stale sentence shows, nothing saved.
  6. Remove all: asks once; the committee's own teacher-only period (add one first) stays.
  7. A second tab with an unsent edit to another teacher-only row while the first saves Personal Time: both survive.
  8. Every existing control of the Teacher-only periods table (add, who, days, times, delete) and of Teacher availability still works; a head's page shows no card.
  9. At 375 px width the card and the panel are readable without sideways scrolling.
- [ ] **Step 7: Run** `node --check static/app.js` and every `tests/*.test.js`; expected: pass.
- [ ] **Step 8: Commit** `feat: step 6 Personal Time card, panel and folded rows`.

### Task 6: Finish

**Files:**
- Create: `docs/superpowers/plans/2026-12-15-personal-time-button-notes.md` (rulings made while building, known limits, what was not tried in a browser)
- Modify: `README.md` or the step 6 help text only if one already describes Teacher-only periods (then one sentence on Personal Time)

- [ ] **Step 1: Run every suite**: each `tests/test_*.py` with `.venv/bin/python` (quick mode), each `tests/*.test.js` with `node`, `tests/smoke.py`; then `--full` for `test_typed`, `test_helper`, `test_fixes`, `smoke`, one at a time on a quiet computer. Judge each by its exit status and its last line. Expected: all pass (a `--full` failure is compared with the same suite on `origin/main` in a detached scratch worktree before it is called a fault).
- [ ] **Step 2: Real-files check, by hand, outside the repository, counts only** (done by the controller, not a builder): on the school's setup without Personal Time and the published timetable of 30 Nov, `personal.choose(..., "afresh")` gives 98 teachers, at most 5 together, fewest free 27 to 23, equal row for row to `personal_time.py`'s output.
- [ ] **Step 3: Names check**: grep the branch's diff for the school's full name and real people's names; expected: none.
- [ ] **Step 4: Write the notes file and commit** `docs: Personal Time button notes`.
