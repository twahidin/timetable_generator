# My views Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An HOD or SH keeps up to four views of the published timetable, each a row for every chosen teacher or class over the Odd and Even weeks, and can print them.

**Architecture:** The choices are kept on the person's record in the accounts file and reached by two calls. The published page already holds every lesson, so the browser picks and draws. The picking (no page needed) and the drawing live in `static/myviews.js`; `ttgen/timetable_page.html` only gains the tab.

**Tech Stack:** Python (Flask), plain browser JavaScript with no build step, plain-assert tests. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-23-department-views-design.md`, with `2026-12-23-department-views-mockup.html` for the look.

## Global Constraints

- At most 4 views; a view's name is 1 to 30 characters.
- Only group `hod` or `sh`, signed in by password, Google or the hub. Never the shared heads' code.
- The person comes from the sign-in, never from the request. A person's views are never written into the kept page (`pub["views"]`).
- Every name from the timetable or the person is escaped before it goes into the page.
- Times are written the school's way ("8.10", "1.00"), with the page's own `clk`.
- A period is never narrower than 11.5 px. A printed sheet is A4 landscape with at most 17 rows.
- `ttgen/timetable_page.html` and `ttgen/export.py` stay byte-identical to their copies under `skill/school-timetable-generator/scripts/ttgen/`. The skill version stays 2026-11.13.
- In the page template many statements share one line: never put a `//` comment inside a line. Run the page test after every edit.
- No real names, codes or the school's full name in code, tests, commits or notes. Real files: counts only.
- Never run `git stash`, `git stash pop` or `git checkout -- <file>`.
- Work in a new worktree `~/Developer/tt-generator/tt-department-views`, branch `department-views`, cut from `origin/main`. Commit there; push, pull request, merge and deploy each wait for the lead's word.

## Review Focus

1. A renamed teacher who has no account: other heads' views must still follow the new name (Task 1).
2. Two quick changes in a row: the last one is what stays saved (Task 4).
3. Signed out or offline in the middle of a change: a sentence is shown and the choices stay on screen (Task 4).
4. A name holding `<`, `&` or a quote shows as text and can still be ticked (Task 4).
5. A school with one week, or with no departments: no Week switch, no empty Department list, no crash (Task 3 and 4).

## A view

```
{name: "All Mathematics", dept: "MA", rows: "teacher", week: "", teachers: [], added: [], levels: [], classes: []}
```

`dept` "" is Whole school. `rows` is `teacher` or `class`. `week` is "" (both) or the week's word in the day names ("Odd"). `teachers` narrows the department (empty: all of it). `added` holds teachers from outside it. They are two lists so that a name which later leaves the timetable still counts as what it was.

## Files

| File | Change |
|---|---|
| `accounts/views.py` | new: clean, check and rename views |
| `accounts/people.py`, `accounts/rights.py`, `accounts/renames.py` | the `views` field; the `views` right; which renames to carry |
| `app.py` | the two calls, the tab's flag on `/timetable`, the rename at publish |
| `ttgen/export.py`, `ttgen/timetable_page.html` + skill copies | load the script; the tab |
| `static/myviews.js`, `static/myviews.css` | new: picking, drawing, saving, printing |
| `tests/test_department_views.py`, `tests/myviews.test.js` | new |

---

### Task 1: Views on the person's record

**Files:** Create `accounts/views.py`, `tests/test_department_views.py`. Modify `accounts/people.py` (`_defaults`, `_clean`, `join`), `accounts/renames.py`, `app.py` (`draft_publish`).

**Interfaces (produces):**
- `views.MOST = 4`, `views.clean(got) -> list`: the readable views, forced to the shape above, unknown keys dropped, at most 4; anything unreadable is left out.
- `views.check(got) -> str | None`: why a sent list is refused. Exact sentences: `You can keep 4 views.`, `Give the view a name of 1 to 30 characters.`, `That view could not be read.` The last covers a wrong type, a missing key, a bad `rows`, a string over 80 characters, more than 300 names in a list.
- `views.rename(data, moves) -> int`: inside a `people.update`, changes each old teacher name to the new in `teachers` and `added` of everyone's views, no name twice; returns how many records changed.
- `renames.moves(old_names, spec, choices) -> {old: new}`: each `earlier_names` entry that was on the timetable published before, that no row has now, first row that claims it wins, left out when its choice is `different`. It does not ask whether the old name has an account.

- [ ] **Step 1: Write the failing tests** (header as `tests/test_renames.py`: scratch `DATA_DIR`, made-up codes)

```python
V = dict(name="All Maths", dept="MA", rows="teacher", week="", teachers=[], added=["Priya Nair"], levels=[], classes=[])
assert VW.check([V] * 4) is None and VW.check([V] * 5) == "You can keep 4 views."
assert VW.check([dict(V, name=" ")]) == VW.check([dict(V, name="x" * 31)]) == "Give the view a name of 1 to 30 characters."
for bad in ("x", [1], [dict(V, rows="room")], [dict(V, teachers="Priya Nair")], [dict(V, teachers=["x" * 81])], [dict(V, classes=["1A"] * 301)]):
    assert VW.check(bad) == "That view could not be read.", bad
assert VW.clean([V, 7, dict(V, extra=1)]) == [V, V] and VW.clean("x") == []
# the record: missing reads as [], a damaged one is cleaned, a join carries the old name's views, a drop loses them
# rename: Priya Nair (no account) -> Priya Menon changes another head's view; both names ticked leaves one
# moves: a "different" choice, a name still on a row, and a name never published are all left out
```

Write the three commented groups as tests of their own, with those names and `people.update`.

- [ ] **Step 2: Run** `.venv/bin/python tests/test_department_views.py`. Expected: fails, no module `accounts.views`.
- [ ] **Step 3: Implement.** `join` takes the old record's views when the new has none, and does not list them in the History changes. In `draft_publish`, take `_pub_names(store.published())` before the publish, inside `_PUBLISHING`; after `_apply_renames`, when `pub` and there are moves, `people.update` with `views.rename`. A failure here prints a warning and never fails the publish. Skip the update when no record would change.
- [ ] **Step 4: Add a publish test** through the app: a head's view holds a teacher with no account, step 4 renames them, publish, the view holds the new name.
- [ ] **Step 5: Run** the new file with `test_renames.py`, `test_accounts.py`, `test_admin.py`. Expected: pass.
- [ ] **Step 6: Commit** `feat: a person's saved timetable views, kept on their record`, with the design, mockup and this plan copied into the branch.

### Task 2: The right, the calls and the flag

**Files:** Modify `accounts/rights.py`, `app.py` (`RIGHTS`, `timetable()`, two routes beside `/api/timetable/my-periods`), `ttgen/export.py` and its copy. Test: `tests/test_department_views.py`.

**Interfaces:**
- Consumes: Task 1's `views.clean`, `views.check`.
- Produces: right `views`. `GET /api/timetable/views` → `{"views": [...], "depts": [their own departments]}`. `PUT` the same path with `{"views": [...]}` → `{"views": [...]}` as kept; 400 `{"error": <check's sentence>}`; 503 with `people.UNREADABLE`. `APP.views === true` on the page for those with the right. `render_html` puts `<link rel="stylesheet" href="/static/myviews.css"><script src="/static/myviews.js"></script>` right after `<body>` only when `app["views"]` is true, not deferred, so that it runs before the page's own script.

- [ ] **Step 1: Write the failing tests:** HOD and SH by password get 200; a teacher, a school leader, a committee member who is not a head, the shared heads' code and a student get 401; one head's PUT never changes another's record, even with a `name` in the body; five views get 400 and leave the file as it was; an unreadable accounts file gives 503 and is not overwritten; a PUT from another site's Origin is refused (as today); a head's `/timetable` has `"views":true` and the script; a teacher's and `/draft/preview` have neither; neither head's view names are in the page text, and a second head's page equals the first's.
- [ ] **Step 2: Run it.** Expected: the new tests fail.
- [ ] **Step 3: Implement.** In `rights()`: inside `via in STRONG`, `hod` and `sh` gain `views`. In `gives()`: the line `My views: keeps up to 4 views of the timetable.` marked strong. In `timetable()`, not for `mine`: the kept page's key gains `"myviews"`, and `app_cfg["views"] = True`. Saving is not written to the History.
- [ ] **Step 4: Run** the new file, `test_accounts.py`, `test_admin.py`, `test_staff_passwords.py`, `test_topbar.py`, `test_look.py`. Correct expected lists there only for the new right and line. Expected: pass.
- [ ] **Step 5: Commit** `feat: heads read and save their own timetable views`.

### Task 3: What a view picks

**Files:** Create `static/myviews.js` (the picking half), `tests/myviews.test.js`.

**Interfaces (produces):** a global `MyViews`, exported for node as `static/people.js` is. `T` is `{lessons, staff, teachers, classes, levels, deptOf, days}` in the page's own shapes (`L`, `STAFF`, `TCH`, `CLS`, `D.levels`, `deptOf`, `DAYS`).
- `depts(T) -> [name]`: the subjects' departments, sorted.
- `deptTeachers(T, dept) -> [name]`: those who teach a lesson of it, or whose own department it is; "" gives all.
- `fits(T, v) -> lesson => bool`: levels and classes (any of a shared lesson's classes), and either the teacher is in `added`, or the subject is the department's and `teachers` is empty or holds one of the lesson's teachers.
- `rowsOf(T, v) -> [name]`: teacher rows by department then name, class rows in the school's order; only rows with a fitting lesson, plus every teacher named in `teachers` or `added` who is on the timetable. Teacher rows come from `teachers` when any are ticked, else from `deptTeachers`, and always `added`: someone who only shares a ticked teacher's lesson gets no row.
- `blocksOf(T, v, row) -> [{d, p, n, id, on, main, sub, rows}]`: one block for each lesson time; `on` false is grey. `main`: teacher row, the first class then `+2`; class row, the teacher's short name, or `3 groups` when several fitting groups share the lesson. `sub`: the subject's short name. Teacher-only periods are grey blocks with `staff: true` and minutes `a`, `b`. Grey first, so colour is drawn on top.
- `missing(T, v) -> {teachers, added, levels, classes, dept}`: what is no longer on the timetable.
- `blank(T, own, n) -> view`: name `View n`, the first of `own` that is in `depts(T)`, else the first department, else "".
- `sortTicks(T, v, dept) -> view`: a changed department; every ticked name goes to `teachers` or `added` again.
- `sheets(rows, 17) -> [[row]]`.

- [ ] **Step 1: Write the failing tests** on a made-up school of two weeks, three departments, six teachers (one teaching in two departments), four classes, one band lesson of three classes with two groups. One test a function, and these cases with exact lists: a department alone; two of its teachers; a department plus one added (all of the added teacher's lessons, any subject); Whole school; level and class together; an added teacher with a level; a ticked teacher with no fitting lesson still has a row; a ticked teacher's co-teacher has none; a view whose only ticked teacher has left gives no rows, not the whole department; a department with no lessons; a school with no departments; a one-week school; 18 rows give sheets of 17 and 1.
- [ ] **Step 2: Run** `node tests/myviews.test.js`. Expected: fails, no such file.
- [ ] **Step 3: Implement** the functions. No page access in this half.
- [ ] **Step 4: Run it.** Expected: pass.
- [ ] **Step 5: Commit** `feat: what a saved view picks from the timetable`.

### Task 4: The tab

**Files:** Modify `static/myviews.js`, `ttgen/timetable_page.html` and its copy. Create `static/myviews.css`. Test: `tests/myviews.test.js`, `tests/timetable_page.test.js` (its `boot` gains an option to run `static/myviews.js` first).

**Interfaces:**
- Consumes: Task 2's calls and `APP.views`; Task 3's functions; the page's `clk`, `edge`, `bandsOf`, `codesFor`, `classView`, `lanes`, `pal`, `esc`, `lessonDialog`.
- Produces: `MyViews.show(box, page)`, where `page` holds the page functions above and `T`. `MyViews.gridHTML(T, v, page, width, rows)` is the drawing alone, used on screen and in print.

- [ ] **Step 1: Write the failing tests:** the tab `My views` is there with `APP.views` and not without; it is wide; `#views` opens it; one Time and one Period row for each week; a block at 7.50 says `7.50`; a click on a coloured or grey lesson opens the lesson box, which for this tab adds `periods 6 to 7`; a teacher called `A <b>"B" & C` is shown as text and can be ticked; no views yet shows `Choose the teachers, classes or levels you want to see on one page.` and `+ New view`; a fifth cannot be added; two quick changes make the second PUT wait for the first and the last one wins; a 401 and a failed request each show `Your change is not saved. Sign in again or try once more.` with the choices kept; one week has no Week switch; no departments has no Department list.
- [ ] **Step 2: Run both files.** Expected: the new tests fail.
- [ ] **Step 3: Implement the page's part:** `["views", "My views", ""]` in `TABS_ALL` only when `APP.views`, let through `APP_TABS`, in the `wide` list, in `show` and in `route`.
- [ ] **Step 4: Implement the tab:**
  - Controls as in the mockup. Teachers is a list under department headings, the view's own first, with `Find a teacher`. Ticking redraws the grid and the button's words only, so the open list keeps its place. Names from `missing` are listed under `Not on this timetable`.
  - Grid: weekdays side by side; each ends at its last block in either week; width is the larger of the room there is and 11.5 px a period. Names stay at the left; the headings stay under the top bar.
  - A block shows `main`, then `sub` when it is at least 5.8 px a letter wide, then the start time when at least 4.4 px a letter. The full names are in its `title`.
  - Coloured blocks that overlap share the height through `lanes`. Colours are the page's own for each subject; grey and the striped breaks work in the dark theme.
  - Delete view asks first, in the page itself, with `Delete` and `Keep`.
  - No row to draw: `No lesson fits these choices.`
- [ ] **Step 5: Run** both files, `test_exams.py` and `test_look.py` (they compare the skill copy). Expected: pass.
- [ ] **Step 6: Look at it** on a scratch server (`http://views.localhost:<port>`, made-up school), 1366 px and phone width, light and dark: make four views, reload, sign in as a second head and see none of them.
- [ ] **Step 7: Commit** `feat: My views, a department on one Odd and Even week page`.

### Task 5: Print or save as PDF

**Files:** Modify `static/myviews.js`, `static/myviews.css`. Test: `tests/myviews.test.js`.

**Interfaces:** Consumes `sheets`, `gridHTML`. Produces `MyViews.printHTML(T, v, page, today) -> string`.

- [ ] **Step 1: Write the failing tests:** 18 teachers and both weeks give 4 sheets, each with the week's name, a Time row, a Period row, the view's name and `Printed 23 Dec 2026`; Week set to Odd gives 2; the button says `Print or save as PDF` and calls `window.print` once.
- [ ] **Step 2: Run it.** Expected: fail.
- [ ] **Step 3: Implement.** The button fills a print-only box with `printHTML`, prints, and empties it on `afterprint`. While it is filled only that box prints: A4 landscape, 8 mm margins, colours kept, light colours in the dark theme, each sheet on its own page and shrunk to the page's width. The other tabs' printing is unchanged.
- [ ] **Step 4: Run it.** Expected: pass.
- [ ] **Step 5: Make a PDF** with headless Chrome (`--print-to-pdf`) for 17 and 18 rows and for a day that runs to period 25; look at every page: no blank page, no cut heading, start times readable.
- [ ] **Step 6: Commit** `feat: print a view or save it as a PDF`.

### Task 6: Finish

**Files:** Create `docs/superpowers/plans/2026-12-23-department-views-notes.md`. Modify `README.md` (what My views is; the two new test files in the list).

- [ ] **Step 1: Run every suite**, `tests/test_*.py` and `tests/*.test.js`, several at a time (each uses its own scratch folder), then the `--full` ones. Expected: pass; `test_helper --full` is known to be unsteady, so run it again alone if it fails.
- [ ] **Step 2: Check on the school's newest timetable** (the lead provides the file), counts only: for each department, the coloured lessons equal the Lessons tab's count for that department; time to draw the largest department and the whole school, each under one second; how many blocks lose their start time at 1366 px; how many sheets each prints.
- [ ] **Step 3: Search the branch** for the school's full name and real people's names. Expected: none.
- [ ] **Step 4: Write the notes** (rulings, limits, what was not tried) and the README lines. Name the known limit: with the page open on two computers, the last change wins.
- [ ] **Step 5: Whole-branch review**, one round of fixes, the touched suites again.
- [ ] **Step 6: Commit** `docs: My views notes and README`. Then ask the lead before pushing.

## Order with other work

The unmerged branch `names-in-google` also changes `app.py`, `ttgen/export.py` and `ttgen/timetable_page.html`. Whichever merges second brings `main` in and runs the suites again.
