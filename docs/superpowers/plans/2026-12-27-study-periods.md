# Study periods Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The committee lists weekly study periods for classes or teaching groups, with no teacher or room; they show on class and student timetables, and a lesson put there gives a warning.

**Architecture:** A new setup list `spec["study_periods"]`, read by one new module `ttgen/study.py`. It works out the periods and, against a timetable model, who is really free then. The exporter, the published page and `verify.warnings` read only that module's results. Nothing is added to `m["lessons"]` or to the rules.

**Tech Stack:** Python 3 (Flask, openpyxl, reportlab), plain browser JavaScript, plain-assert tests.

**Spec:** `docs/superpowers/specs/2026-12-27-study-periods-design.md`

## Global Constraints

- Public repository: the school is only "CTSS"; made-up names, classes and group codes only in code, tests, notes and commits.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Open a scratch server as `http://<name>.localhost:<port>`, never plain localhost.
- NEVER run `git stash`, `git checkout -- <file>`, `git reset`, `pkill` or `killall`. Commit on branch `study-periods` only; never push.
- This worktree has no `.venv`: Python is `../timetable_generator/.venv/bin/python`, written `$PY` below.
- After any change under `ttgen/`, copy the changed files to `skill/school-timetable-generator/scripts/ttgen/`; `diff -rq -x __pycache__ ttgen skill/school-timetable-generator/scripts/ttgen` prints nothing.
- `ttgen/timetable_page.html`: only `/* */` comments inside a line; after an edit, cut out the last `<script>` and run `node --check` on it.
- Row shape: `dict(_id, name, classes=[...], groups=[...], week="Both"|"Odd"|"Even", days=["Mon",...], times=["09:40","10:40"])`. No groups = the whole class.
- Words: heading "Study periods", button "+ Add a study period", default name "Self-study", name at most 60 letters.
- Warning text: `{group or class} has {lesson} on {day} period {p} during {name} ({from} to {to}).` with `kind="rule"`, `strength="Prefer"`, `crit=""`.
- Legend line: `{name} · {groups or "whole class"} · {week and days} · {from} to {to}`.
- A setup with no study periods gives the same configuration ID, warnings and views as before.
- Skill version becomes `2026-11.14`.

## Review Focus

1. A setup saved before this work, or with a broken list (`None`, text, non-dict rows): treated as empty. (Task 1)
2. A student in two groups, one free and one with a lesson then ("G/B" and "G/B 1"): only the lesson shows. (Task 2)
3. A group code with a space or slash ("G/B 1") must survive the workbook and the page. (Tasks 1, 2)
4. A teaching group renumbered or removed on step 5 after the row was made: step 7 says so, nothing raises. (Tasks 1, 3)
5. The chosen-date view on a day whose exam or special lesson overlaps the study period: no error, and the lesson or exam stays readable. (Task 2)

## Files

| File | What it does |
|---|---|
| `ttgen/study.py` (new) | rows, faults, items, who is free, warnings |
| `ttgen/template.py`, `ttgen/reader.py` | the "Study periods" sheet, out and in |
| `ttgen/verify.py` | adds the warnings to the list |
| `ttgen/export.py`, `ttgen/timetable_page.html` | the box on class and student views |
| `static/studyperiods.js` (new), `static/app.js`, `static/index.html` | the step 6 list |
| `static/sync.js`, `sync.py`, `history.py`, `store.py`, `app.py` | shared editing, history, configuration ID |
| `tests/test_study_periods.py`, `tests/studyperiods.test.js` (new) | tests |

---

### Task 1: The list, the workbook and the warnings

**Files:**
- Create: `ttgen/study.py`, `tests/test_study_periods.py`
- Modify: `ttgen/template.py` (sheet after Teacher-only periods, README row 99, sheet order 589), `ttgen/reader.py` (215 to 222, 269, `KNOWN_SHEETS`), `ttgen/verify.py` (`warnings`), `store.py` (`_strip`), `app.py` (`normalise`), `ttgen/spec.py` (`SKILL_VERSION`), `SKILL.md`, `README.md`, and each test that names version 2026-11.13

**Interfaces, produced by `ttgen/study.py`:**
- `study_rows(spec) -> list[dict]`
- `study_faults(spec, row) -> list[(hard: bool, text: str)]`
- `study_items(spec) -> list[dict]`: one per good row per weekday, `dict(id, row, name, classes, groups, week, day, times, minutes=(a, b), periods=(first, last))`
- `study_cells(m) -> list[dict]`: one per item per model day, `dict(d, p, n, name, t0, t1, m0, m1, who, row)`, where `who` is `{class: [free groups]}`, `[]` meaning the whole class. A class with nobody free is not in `who`; a cell with an empty `who` is left out. Reads `m["setup"]`; none gives `[]`.
- `study_line(row, groups) -> str`: the legend line
- `study_warnings(m, spec) -> list[dict]`

Reuse from `spec.py`: `staff_row_days`, `staff_day_indexes`, `staff_days_text`, `clock12`, `_clock_min`, `_slist`, `_sstr`. A one-week school makes every row "Both", as `staff_items` does.

**Who is free:** take the lessons on that day that overlap the periods, hold class `c` in `classes`, and pass `export._for_student(x, c)`.
- No groups named: any such lesson means `c` is not free.
- Groups named, and `m["students"]` has students of `c` in group `g`: `g` is free when at least one of them has no overlapping lesson, by `export.student_rows(m, c, their groups)`. None free: `g` is out.
- Groups named, no such student listed: a whole-class lesson (`ENTIRE`) means `c` is not free, and a lesson of `g` takes `g` out.

`study_warnings` warns once for each class and group (or whole class) taken out, naming the first lesson in the way. Import from `export.py` inside the functions, because `export.py` will import this module.

**Faults** (soft first, then hard; a hard one hides the row):
- soft: `{x} is not on step 2.` · `{x} is not a weekday.`
- hard: `It has no name.` · `Its name is longer than 60 letters.` · `No class is in it.` (no named class is on step 2) · `It has no day.` · `Its From and To times are not times.` · `Its To time is not after its From time.` · `It is outside the school day.`

- [ ] **Step 1: Write the failing tests** in `tests/test_study_periods.py`, with the header, `model_for` and `_sample` helpers of `tests/test_staff_periods.py`.

```python
ROW = dict(_id="s1", name="Self-study", classes=["1A"], groups=[], week="Both", days=["Tue"], times=["09:40", "10:40"])

def broken_lists_are_empty():            # absent, None, "x", [None, 3]: rows, items and cells are all []
def faults_say_what_is_wrong():          # one assert per sentence above, and [] for ROW
def items_fall_on_the_right_periods():   # start 07:40, 20 minutes: periods == (6, 8); minutes == (580, 640)
def a_lesson_wins():
    # no lesson then: who == {"1A": []}; a whole-class lesson then: study_cells == []
    # groups ["G A", "G/B 1"], a lesson of "G A" then: who == {"1A": ["G/B 1"]}
    # no students listed, a lesson of a group the row does not name: still free
    # students listed: every student of "G A" in 1A has a lesson of "SCI 1" then: "G A" is out, and one warning
    # students listed: one of two students of "G/B" also has "G/B 1" then: "G/B" stays, and no warning
def one_warning_for_each_group_taken_out():
    # kind "rule", strength "Prefer", crit "", where has cls, day, period, id and row; exact text as in Global Constraints
    # helper.suggest(m, spec, days, w) does not raise
    # verify.warnings with no study rows equals the list from before
def the_workbook_keeps_the_rows():       # round trip equal without _id, group "G/B 1" included; a workbook without the sheet gives []
def no_rows_keep_the_configuration_id(): # store._strip(dict(a=1, study_periods=[])) == store._strip(dict(a=1))
def the_check_still_passes():            # m["checks"]["ok"] and every planned count equal with and without ROW
```

- [ ] **Step 2: Run** `$PY tests/test_study_periods.py`. Expected: fails, no module `ttgen.study`.
- [ ] **Step 3: Write `ttgen/study.py`.** Warning keys are `rule:study-{row _id or index}:{lesson id}|{class}|{group}|{d}`: `helper._rule_row` finds no rule for them, so the helper offers no fix, and `fixes._subject` keeps two rows apart.
- [ ] **Step 4: Add the sheet.** Columns: Name, Classes, Teaching groups, Week, Days, From, To. Lists are separated by commas, times written and read as on Teacher-only periods. The reader sets `study_periods` on the spec.
- [ ] **Step 5: Add `study_warnings(m, spec)` after the rule warnings in `verify.warnings`,** the `[]` case in `store._strip`, and the key in `normalise`.
- [ ] **Step 6: Set version 2026-11.14** in `spec.py`, `SKILL.md` (version line, sheet list, sheet table, one history line), `README.md` and the version asserts found by `grep -rln "2026-11.13" tests`.
- [ ] **Step 7: Add a step 8 test** to `tests/test_board.py`, `a_lesson_moved_onto_a_study_period_warns`: save a setup with a study row through `/api/setup`, move a lesson onto it through the draft's fix route, and assert the warning is in the draft's list with the exact text and that publishing is not blocked by it.
- [ ] **Step 8: Copy to the skill and run** `test_study_periods`, `test_board`, `test_staff_periods`, `test_rules`, `test_verify`, `test_helper`, `test_parents`, `test_combined`, `test_check_sums`. Expected: all pass.
- [ ] **Step 9: Commit** `feat: study periods in the setup, the workbook and the timetable check`.

### Task 2: The box on class and student timetables

**Files:**
- Modify: `ttgen/export.py` (`class_view`, `student_view`, `html_data`, `draw_page`, `write_excel`), `ttgen/timetable_page.html` (`classView`, `personalView`, the cell, day list, legend and CSS lines that read `.staff`)
- Test: `tests/test_study_periods.py`, `tests/timetable_page.test.js`, `tests/test_routes.py`

**Interfaces:**
- Consumes: `study_cells`, `study_line`.
- Produces: view cells `dict(d, p, n, title=name, lines=[", ".join(groups)] or [], color=None, ext=False, id=None, study=True, m0, m1, time, start)`; page data `d["study"] = [[d, p, n, name, t0, t1, m0, m1, who, line], ...]`, a key present only when there is at least one row.

**Rules:**
- Class view: a box for each cell whose `who` holds the class, listing the free groups.
- Student view: only when `who` holds their class, the groups are `[]` or include one of theirs, and none of their own lessons that day overlaps it. `lines` is `[]`.
- Boxes come after the lessons and never enter `stats` or any count. One legend line per row.
- `html_data`: every view gets `study`; `personal` gets only that student's rows, with `who` cut to their class and their groups.
- Look: light grey `F4F6F8` with a dashed `8A94A3` outline and dark text in every theme, on the page and in the PDF; Excel uses the same fill with a thin dashed border. Where Excel's study period shares a slot with a lesson, the lesson keeps the cell and the name is added after " / ", as for `staff`.
- On the page a study box opens nothing: treat `c.study` as `c.staff` wherever a `data-id` or a palette colour is taken.

- [ ] **Step 1: Write the failing Python tests.**

```python
def the_class_view_shows_the_box_and_no_new_count():       # one box a week-day, stats equal to the view without the row, legend line exact
def a_student_sees_only_their_own():
    # in the free group: one box; in another group: none; in the free group and in one with a lesson then: none
def teacher_and_room_views_are_unchanged():                 # equal to the views without the row
def page_data():
    # "study" not in html_data(m0); personal data names no other class or group; student, staff and full views hold the rows
def the_printouts_are_made():                               # pdf_bytes of both views; write_excel's Classes sheet holds "Self-study"; a lesson in the slot keeps its fill
```

- [ ] **Step 2: Write the failing page tests** in `tests/timetable_page.test.js`: the class view has one `cell study` with "Self-study" and no `data-id`; the day list has `it study`; `personalView` follows the three student cases; a chosen date with an exam over the box draws both; page data with no `study` key draws as before.
- [ ] **Step 3: Write the failing route test** in `tests/test_routes.py`: a student's `/me` holds their row and not another group's.
- [ ] **Step 4: Run all three.** Expected: the new tests fail.
- [ ] **Step 5: Implement in `export.py`, then in the page.**
- [ ] **Step 6: Copy to the skill, `node --check` the page's script, and run** `test_study_periods`, `test_staff_periods`, `test_look`, `test_routes`, `test_options`, `test_specials_overlay`, `test_department_views` and `node tests/timetable_page.test.js`. Expected: all pass.
- [ ] **Step 7: Commit** `feat: study periods show on class and student timetables, on screen and in print`.

### Task 3: The list on step 6

**Files:**
- Create: `static/studyperiods.js`, `tests/studyperiods.test.js`
- Modify: `static/index.html` (after `staffperiods.js`), `static/app.js` (`LIST_KEYS`, `issues` 665 and 696, `stepAt`, the Teachers tab and its count, clicks near 2036, changes near 2201, `addRow`, the row jump at 2084), `static/sync.js` and `sync.py` (`LISTS`, the head's refusal), `history.py` (`WHERE`, the label)
- Test: also `tests/test_sync.py`, `tests/sync.test.js`, `tests/test_history.py`

**Interfaces, produced by `StudyPeriods`:**
- `blank()` gives `{ name: "Self-study", classes: [], groups: [], week: "Both", days: [], times: ["09:40", "10:40"] }`
- `faults(spec, row, codes) -> [{hard, text}]`: the sentences of `study_faults`, plus the soft `{group} is not a teaching group on step 5.`; `codes` is the list of `{code, classes}` from the page's `lessonInfo()`
- `options(spec, row, codes) -> {classes, groups}`: classes not chosen yet, and groups that hold a chosen class and are not chosen yet

**Rules:** the table's columns are Name, Classes, Groups ("Whole class" when none), Week, Days, From and To, delete. Chips and drop-downs work as on Teacher-only periods, with their own data names `stx`, `stadd`, `stday`, `sttime`. The lead line reads: "Time for students to study on their own, with no teacher and no room. It shows on class and student timetables. If those students have a lesson then, the lesson shows and you get a warning on step 8. A change here shows on the published timetable after you publish again on the School calendar." A head of department gets "Department heads cannot change study periods."

- [ ] **Step 1: Write the failing tests**: `blank`, each fault sentence, `options` for two chosen classes, a missing or broken list; `LISTS` equal in `sync.py` and `sync.js`; add, set and del of a study row; the head's refusal; a history line labelled with the row's name.
- [ ] **Step 2: Run them.** Expected: fail.
- [ ] **Step 3: Implement.** `node --check static/app.js` passes.
- [ ] **Step 4: Run** `test_sync`, `test_history`, `test_putback`, `test_admin`, `node tests/studyperiods.test.js`, `node tests/sync.test.js`, `node tests/staffperiods.test.js`. Expected: all pass.
- [ ] **Step 5: Try it in the browser** on the sample school, on a scratch data folder, with real clicks: add a row, choose two classes and a group, set a day and times, reload, undo, delete. Then publish and look at the class page at full width and at phone width.
- [ ] **Step 6: Commit** `feat: study periods on step 6`.

### Task 4: Real timetable and every suite

**Files:**
- Create: `docs/superpowers/plans/2026-12-27-study-periods-notes.md`

- [ ] **Step 1: Try the sheet's times on V3.12 rev 10,** read only, in a scratch script, printing counts and group codes only. The controller gives the rows in the dispatch; they are not written in this repository. The rows that fit: a box for every group and class with a free student, 0 warnings, 0 new critical mistakes, period counts equal. The one time that does not fit: no box in either class, and a warning for each. A shared group whose listed students all have a lesson then is left out, with a warning.
- [ ] **Step 2: Run every suite** in `tests/` (Python and Node), the slow `--full` ones on their own afterwards. Expected: all pass; compare any failure with `origin/main` in a scratch worktree.
- [ ] **Step 3: Write the notes:** what was built, known limits, what was not tried.
- [ ] **Step 4: Commit** `docs: study periods notes`.
