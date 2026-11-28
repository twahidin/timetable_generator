# Step 8 Rooms list and board drop-downs: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On step 8, a Rooms list where the committee re-rooms one lesson, a whole TG or several ticked TGs at once (saved as one change), and drop-downs (Viewing mode, Show, which one, Day) in place of the board's button rows.

**Architecture:** One new server function `draft.rooms` and route `POST /api/draft/rooms` judge many room fixes in order and write the free ones as one batch. A new pure module `static/rooms.js` (`Rooms`, tested with node) turns the existing board payload into TG rows, filters and the waiting list; `static/app.js` draws the list beside the side panel. Part 2 adds a fourth row kind `"tg"` to `static/board.js` and replaces the board's controls with drop-downs.

**Tech Stack:** Python 3 / Flask (`app.py`, `draft.py`, `fixes.py`), plain browser JavaScript (`static/*.js`, no build step), plain-assert tests (`.venv/bin/python tests/x.py`, `node tests/x.test.js`).

**Spec:** `docs/superpowers/specs/2026-11-29-rooms-list-design.md` (with the mock-up `step8-rooms-list-mockup.html` and pictures `rooms-list-1..5` beside it). Read it first; every task argues from it.

## Global Constraints

- Branch `rooms-list`, worktree `~/Developer/tt-generator/tt-rooms-list`, from main 53b1224.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. To see a test fail on old code, write the test first. After each task the controller runs `git stash list` and expects the same two entries as before.
- Never stop processes by name or pattern (`pkill`, `killall`); stop only processes you started, by PID.
- Every commit ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- The Rooms list and its route are for the `committee` right only (`@need("committee")`, as every `/api/draft/*` route).
- Words on the page, exactly: `Board`, `Rooms list`, `Department`, `All departments`, `No department`, `Teacher`, `All teachers`, `Day`, `All days`, `List by`, `TG`, `Class`, `Find`, `No room only`, `{n} TGs, {m} lessons` (`1 TG`, `1 lesson` in the singular), `Tick all shown`, `Set all`, `Choose a room`, `No room`, `Not placed`, `Change`, `{n} changes waiting` (`1 change waiting`), `Save changes`, `Clear`, `Drop this change`, `Put it here anyway`, `{n} TGs ticked, {m} lessons`, `Untick all`, `Viewing mode`, `Single`, `Four panels`, `Show`, `Classes`, `Teachers`, `Rooms`, `Teaching groups`, `All classes`, `All rooms`, `All teaching groups`.
- Plain words in every sentence shown; no technical terms. Step numbers as on the page ("step 8").
- `static/board.js` and `static/rooms.js` stay free of the DOM (they run under node).
- A room a lesson names that is not on step 1 is never offered in the Rooms list's room lists (`fixes._room` refuses it).
- No change to the published timetable, the setup, or any other step.
- Never print or open the school's real setup or timetable in a browser; real-data checks print counts only.

## Review Focus

1. **The draft changes while changes wait** (a colleague saves, or the lead moves a lesson on the Board): waiting changes stay, are judged again on the new draft, and a waiting change whose lesson or group is gone is dropped and said. Pinned in Task 2 (`Rooms.prune`) and Task 4 (re-judge after every board fetch).
2. **A band lesson holds several TGs** (one lesson id, rows G1, G2): a change to G1's room must leave G2's room alone. Pinned in Task 1 (`test_a_band_row_changes_alone`).
3. **One TG shown under several classes** (List by Class): a choice in one place shows in all, because the waiting list is keyed by lesson id and group, never by a place on the page. Pinned in Task 2 (`byClass` returns the same lesson objects; `want` keyed by id and group).
4. **A whole department at once** (a few hundred changes): the dry run answers in under 2 seconds on a made-up 300-change request. Pinned in Task 1 (`test_three_hundred_changes_are_judged_quickly`).
5. **A lesson not placed**: its room can change (it shows last as `Not placed`), and a chosen Day hides it. Pinned in Task 1 (`test_a_lesson_not_placed_takes_a_room`) and Task 2 (`filter` with a day).

---

## Part 1: the Rooms list

### Task 1: The server judges and saves many room changes

**Files:**
- Modify: `draft.py` (new `rooms()` near `fix_many`, `ROOMS_MAX`, `NOTHING_TO_CHANGE`)
- Modify: `app.py` (new route after `draft_fixes`)
- Create: `tests/test_rooms.py` (plain-assert, built like `tests/test_board.py`: its own `DATA_DIR`, signs in, `PUT /api/setup` of `A.sample("primary")`, `save_draft(rows)` with the same `workbook()` helper copied in)

**Interfaces:**
- Produces: `draft.rooms(changes: list, stamp: str | None = None, save: bool = False) -> dict` returning `dict(made=[i...], refused=[dict(i=i, why=str)], same=[i...], **info())` when `save` (info() after the write) and `dict(made, refused, same)` when not; raises `ValueError(sentence)` for a request refused whole.
- Produces: `POST /api/draft/rooms` body `{changes: [{id, group, room}], stamp, save}` → 200 with the dict above; 400 `{error: sentence}` for `ValueError`. Uses `_checked(..., sentences=True)` as the other draft routes. When `save` and `made` is not empty, writes one history entry `_draft_entry("fix", f"{n} room changes: " + "; ".join(texts))` (`"1 room change: …"` for one).

- [ ] **Step 1: Write the failing tests** in `tests/test_rooms.py`. Made-up rows: two classes, a band lesson with groups G1 and G2, a plain lesson with a room, a plain lesson with none, two lessons at the same time in different classes; one lesson lifted to the pool with `draft.fix(dict(kind="lift", id=…))`. Tests (each starts from a fresh draft):
  - `test_a_dry_run_writes_nothing`: `fixes_stored()` the same before and after `draft.rooms([...], save=False)`; `made == [0]`.
  - `test_changes_are_judged_in_order`: the two same-time lessons both sent to room R → `made == [0]`, `refused == [dict(i=1, why=<the busy sentence fixes.judge gives>)]` (assert `why` starts with R).
  - `test_saving_writes_one_batch_and_undo_takes_it_back`: three free changes, `save=True` → three new stored fixes with one `batch` id; `draft.undo()` → every room back as before.
  - `test_refused_changes_are_not_written`: one free, one busy, `save=True` → one fix stored.
  - `test_none_made_writes_nothing_and_is_not_an_error`: only busy changes → `made == []`, refused listed, nothing stored.
  - `test_a_room_it_has_already_is_left_out`: `same == [0]`, nothing stored for it.
  - `test_a_band_row_changes_alone`: change G1's room → G2's room unchanged on `draft.board()`.
  - `test_a_lesson_not_placed_takes_a_room`: the pool lesson → made.
  - `test_refused_whole`: a room not on step 1 → `ValueError` `"{room} is not on the setup's list of rooms."`; an unknown id → `"There is no lesson with that id on the timetable."`; `[]` → `"There is nothing to change."`; 501 changes → `"Send at most 500 room changes at once."`; an old stamp → `draft.MOVED`'s sentence; in every case nothing stored.
  - `test_the_route`: `NOSE.post(...)` → 401; committee post with `save` → 200, history has one entry starting `"3 room changes: "`; a refused-whole request → 400 with the sentence.
  - `test_three_hundred_changes_are_judged_quickly`: a made-up draft of 300 one-period lessons over the sample's days and classes, all sent to rooms in turn, `save=False`, `time.perf_counter()` under 2.0 seconds.
  - `test_a_combined_venue_is_busy_in_its_rooms`: with a setup whose venues have a combined venue as `tests/test_combined.py` builds one, a change into the combined venue while one of its rooms holds another lesson then → refused.

- [ ] **Step 2: Run** `.venv/bin/python tests/test_rooms.py` — expect `AttributeError: module 'draft' has no attribute 'rooms'`.

- [ ] **Step 3: Implement `draft.rooms`** under `_lock`, with `_moved(stamp, rec)` first, then: check the list (not a list or empty → `NOTHING_TO_CHANGE = "There is nothing to change."`; more than `ROOMS_MAX = 500` → `"Send at most 500 room changes at once."`); make each one whole with `_whole(dict(kind="room", id, group, room))`; every lesson and group must exist (the sentences `fix` and `_room_all` use); then judge in order as `_room_all` does (`fixes.judge` on a copy of `m["lessons"]` and the pool, `fixes.apply_one` on the copies for a `"ok"`/`"prefer"` one so the next is judged on it). `_has_room` → `same`. `"na"` → `ValueError(j["why"])` for the whole request (that covers a room not on step 1). `"no"` → `refused`. When `save` and `made`: write the made fixes as `_room_all` writes them (one `secrets.token_hex(4)` batch, `store.now()`, each with its `text`) and return `dict(made, refused, same, **info())`. Never forced.

- [ ] **Step 4: Add the route** `@app.post("/api/draft/rooms")`, `@need("committee")`, body read as `draft_fixes` does (`changes`, `stamp` via `_stamp_of`, `save` as `bool(body.get("save"))`), and the history entry above when `save` and `made`.

- [ ] **Step 5: Run** `tests/test_rooms.py`, then `tests/test_board.py`, `tests/test_fixes.py`, `tests/test_history_draft.py` — all pass.

- [ ] **Step 6: Commit** `feat: the server judges and saves many room changes at once (step 8 Rooms list)`.

### Task 2: `Rooms`, the list's sums, in `static/rooms.js`

**Files:**
- Create: `static/rooms.js` (an IIFE `var Rooms = (function () { … })();` with `module.exports` as `static/board.js` ends)
- Modify: `static/index.html` (script tag after `board.js`)
- Create: `tests/rooms.test.js` (style of `tests/board.test.js`)

**Interfaces:**
- Consumes: the board payload of `GET /api/draft/board` (`cards`, `unplaced`, `subjects {name: [short, colour, dept]}`, `teachers [{dept, teachers:[{name, short}]}]`, `rooms [{kind, rooms}]`, `levels`, `days`); card rows carry `group, subject, teachers, tshorts, room, key`.
- Produces (all pure, none changes its input):
  - `Rooms.tgs(board) -> [TG]`, `TG = {key, name, subject, short, dept, classes, teachers, tshorts, lessons: [L]}`, `L = {id, group, d, p, n, room, placed}`; one TG per row `key`, in `board.subjects` order then name; a lesson per card row of that key; lessons by `d` then `p`, lessons not placed last (`placed: false`, `d`/`p` null). `name`: `G:code` → `code`; `C:class:subject` → `class + " " + short`. `room` `"TBC"` is `""`.
  - `Rooms.depts(board) -> [string]`: departments in first-appearance order of `board.subjects`, `"No department"` last when a subject has none (a TG with `dept ""` is in `"No department"`).
  - `Rooms.roomGroups(board) -> [{kind, rooms}]`: `board.rooms` without the `"Not in the setup"` group.
  - `Rooms.filter(tgs, f) -> [{tg, lessons}]`, `f = {dept, teacher, day, find, noroom}` (`""`/`null`/`false` = no filter; `day` a day index or `""`): a TG is shown when its department matches, a teacher is among its `teachers`, `find` (case-blind) is in its name, subject or a class, and at least one of its lessons is shown; a lesson is shown when on that day (a lesson not placed never is while a day is chosen) and, with `noroom`, has no room.
  - `Rooms.byClass(shown, levels) -> [{cls, rows: [{tg, lessons}]}]`: classes in `levels` order, then classes no level lists; the same `{tg, lessons}` objects as `shown`.
  - `Rooms.count(shown) -> {tgs, lessons}`.
  - `Rooms.want(wait, lesson, room) -> wait'`: `wait` is `[{id, group, room, was}]`; replaces any entry of that `id`+`group`; leaves none when `room` equals the lesson's own room (`""` and `"TBC"` the same).
  - `Rooms.setAll(wait, lessons, room) -> wait'`: `want` for each.
  - `Rooms.prune(wait, tgs) -> {wait, gone}`: drops entries whose `id`+`group` is no longer in `tgs` or whose `was` differs from the lesson's room now (`gone` counts them).
  - `Rooms.payload(wait) -> [{id, group, room}]`.

- [ ] **Step 1: Write the failing tests** in `tests/rooms.test.js` with a small made-up board (a band card with rows G:3-CHEM-1 and G:3-PHY-1, a whole-class card `C:3A:Maths`, a card with room `"TBC"`, one unplaced card, a subject with no department): one `t(...)` per function above, with these exact checks among them: `tgs` puts the unplaced lesson last and maps `"TBC"` to `""`; `byClass` returns the very object `shown` holds for a TG under two classes (`assert.strictEqual`); `filter` with `day` hides the unplaced lesson; `want` back to the old room empties the list; `want` with `"TBC"` on a lesson of room `""` leaves nothing; `prune` drops an entry whose lesson's room changed meanwhile and counts it; `depts` ends with `"No department"`.
- [ ] **Step 2: Run** `node tests/rooms.test.js` — fails (`Cannot find module '../static/rooms.js'`).
- [ ] **Step 3: Implement** `static/rooms.js` and add `<script src="/static/rooms.js"></script>` after `board.js` in `static/index.html`.
- [ ] **Step 4: Run** `node tests/rooms.test.js` and `node tests/board.test.js` — pass.
- [ ] **Step 5: Commit** `feat: the Rooms list's sums (static/rooms.js)`.

### Task 3: The Rooms list on the page, to look at

**Files:**
- Modify: `static/app.js` (the step 8 card: `bdHTML`, `bdTitleHTML`, the click and change handlers near `d.bdrows`), `static/style.css`
- Test: `node --check static/app.js`; browser check

**Interfaces:**
- Consumes: `Rooms.*` (Task 2), `S.board.data` (the board payload), `Grid.weeks(days)` for day labels.
- Produces: `S.board.list` = `{on: bool, dept, teacher, day, by: "tg"|"class", find, noroom, ticked: Set<key>, wait: [], judged: {refused: Map<"id|group", why>, tried: Set<"id|group">}}` created with `S.board` (`on` false); `bdListHTML()` returns the list and its controls; `rlDay(d)` returns a day's label as the board's day tabs write it with its week name in front when there are two weeks (`"Odd Mon"`).

- [ ] **Step 1: The switch.** In the title line, left of Full screen: a two-button group `Board` | `Rooms list` (`aria-pressed`), `data-bdlist="0"|"1"`. With `list.on`, `bdHTML` draws (in place of the Rows row, the day/cycle row, the How box, the line under it and the board) the list's control row and the list; the counters row and the side panel stay; the side panel shows only Not placed, Warnings, Changes (Lesson only in the Task 5 case). Full screen keeps working. The choice lives in `S.board` for as long as step 8 is open, like the side panel's tab.
- [ ] **Step 2: The controls** as the spec's "Controls": Department (`Rooms.depts`, `All departments` first, default the first department), Teacher (`All teachers`, then `board.teachers` as `<optgroup>` per department), Day (`All days`, then every day by `rlDay`), List by TG | Class, Find (text box, filters as typed), No room only (tick box), and at the right `{n} TGs, {m} lessons`. The counter `No room` while the list shows toggles No room only instead of stepping through the board.
- [ ] **Step 3: The rows** as the spec's "A row": tick box, TG name, subject short and classes, teachers' short names, then one cell a shown lesson: `rlDay(d)` and the period (`p`, or `p–p+n-1`), or `Not placed`; a room `<select>` (`No room`, then `Rooms.roomGroups` as optgroups; a lesson whose room is not offered shows it as its own selected option); amber when the lesson has no room; then `Set all` with `Choose a room` first. By Class: a heading a class (sticky), its rows under it. Cells wrap, no sideways scrolling in a row. An empty result says `No TG matches.`
- [ ] **Step 4: Styles** in `static/style.css` matching the mock-up's look (cell 132px min, amber/blue/red from the page's existing warning colours); the list scrolls inside itself and is as tall as the side panel.
- [ ] **Step 5: Check.** `node --check static/app.js`; `node tests/board.test.js`; open step 8 on the made-up secondary sample (a temporary launch entry the controller names), switch with real clicks, try each filter; the board's controls, drag and Four panels still work after switching back.
- [ ] **Step 6: Commit** `feat: step 8 Rooms list: the list and its filters`.

### Task 4: Changing rooms in the list

**Files:**
- Modify: `static/app.js`, `static/style.css`

**Interfaces:**
- Consumes: `POST /api/draft/rooms` (Task 1), `Rooms.want/setAll/prune/payload` (Task 2), `S.board.list` (Task 3), `bdSend`-style refresh after a write (`fxAfter(j)` and the board fetch the other writes use), the existing `/api/draft/fix` with `force` and `why`.
- Produces: `rlJudge()` (dry run, latest answer wins by a round number), `rlSave()`, `rlAnyway(id, group)`.

- [ ] **Step 1: Waiting changes.** A cell's choice → `Rooms.want`; `Set all` → `Rooms.setAll` over that TG's shown lessons; the ticked bar (pinned at the list's foot while a TG is ticked: `{n} TGs ticked, {m} lessons → [Choose a room] Untick all`, counting shown lessons only) → `setAll` over every ticked TG's shown lessons; `Tick all shown` in the list's head. A waiting cell is blue, shows the new room selected and the old struck through. The bar at the top: `{n} changes waiting` plus `· {k} in a taken room` when some are red, plus ` ({h} not shown)` when filters hide some, then `Save changes`, `Clear`; with none waiting it says `Choose a room in any list. Changes wait here until you save them together.` Waiting changes stay when filters change and when switching to Board and back.
- [ ] **Step 2: Judging.** After every change to the waiting list (250 ms after the last), `rlJudge` posts `{changes: Rooms.payload(wait), stamp, save: false}`; refused ones turn red with their `why` and a `Drop this change` button. A refused-whole answer is toasted and the last change is taken back. After every board fetch (any write, a colleague's change found by the poll) `Rooms.prune` runs first; when it dropped some, the line says `{n} waiting changes were dropped: their lesson changed meanwhile.` and the rest are judged again.
- [ ] **Step 3: Save.** `rlSave` posts with `save: true`; made ones leave the waiting list; the toast says `{n} room changes saved as one. Undo takes them back.` plus ` {k} not saved: the room is taken then.` when some were refused; the refused stay waiting, red, and now marked `tried`. An old stamp (`MOVED`) refetches the board, prunes, judges again and toasts the server's sentence. While a request is out the buttons are disabled (`FX.busy`, as other writes).
- [ ] **Step 4: Put it here anyway.** Only on a red cell that is `tried`: posts `/api/draft/fix` `{kind: "room", id, group, room, force: true, why}` with the `why` of the last judgement on the saved draft; on success the change leaves the list; on a refusal the server's sentence is toasted and the cell is judged again.
- [ ] **Step 5: Leaving step 8** with changes waiting: `confirm("{n} room changes are not saved. Leave step 8 and drop them?")` in the step buttons' handler (`b.dataset.step`); Cancel stays. A new upload drops them without asking (the lessons are new).
- [ ] **Step 6: Check.** `node --check static/app.js`; browser on the made-up secondary sample with real clicks (say per check which kind): one cell, Set all, two TGs ticked into one lab with a clash, Save, Undo on Changes (all of them back), Put it here anyway, Drop this change, Clear, a filter change with changes waiting, leaving step 8.
- [ ] **Step 7: Commit** `feat: step 8 Rooms list: change many rooms and save them together`.

### Task 5: The teacher button in a row

**Files:**
- Modify: `static/app.js`

**Interfaces:**
- Consumes: the Lesson page (`akOpen` with the lesson as the card click builds it; `bdLessonLists`, `bdLessonTeacher`).
- Produces: `data-rlteach="<key>"` buttons.

- [ ] **Step 1:** `Change` beside a row's teachers opens the side panel's Lesson tab inside the Rooms list for that TG's first placed lesson in cycle order, else its first lesson not placed, with that row's group chosen. The Lesson tab shows in the list only while it was opened this way; its teacher list works as today (saves at once; the waiting room changes stay and are pruned and judged again after the write). Its room list and Lift out / Delete stay as on the board.
- [ ] **Step 2: Check** in the browser: change a teacher from the list; the row shows the new teacher after the write; waiting changes kept.
- [ ] **Step 3: Commit** `feat: step 8 Rooms list: change a TG's teacher from its row`.

---

## Part 2: drop-downs for the board

### Task 6: TG rows in `Board`

**Files:**
- Modify: `static/board.js` (`matching`, `inRow`, `personRow`, `used`, `peopleGroups`, `lines`, `same`/`hand`/`handText`, any `by === "teacher" … : room` fall-through)
- Test: `tests/board.test.js`

**Interfaces:**
- Produces: row kind `by: "tg"`, `name` = the row `key` (`"G:3-CHEM-1"`), label = the TG's name as `Rooms.tgs` names it. `Board.groups(board, {kind: "day", d, by: "tg"})` → a group per department (in `board.subjects` order, `"No department"` last), a row per TG with a lesson on that day; `{kind: "cycle", by: "tg", name}` → a row per day with only that TG's lessons. `Board.of(card, row)` for a tg row → the rows with that key. `Board.lines` for a tg row: title = subject short, lines = classes and room (or `No room`). `Board.hand` and `handText` → `null` for tg rows (a drop between TG rows moves the time only, never hands the lesson).

- [ ] **Step 1: Failing tests** in `tests/board.test.js`: `groups` by tg on a day (departments in order, a band card in each of its TGs' rows, a TG with no lesson that day absent); by tg for a cycle; `of`; `lines`; `hand` → `null` between two tg rows.
- [ ] **Step 2: Run** `node tests/board.test.js` — fails.
- [ ] **Step 3: Implement**; every place that treats "not class" as "teacher, else room" gets a tg branch (grep `by === "teacher"`, `!== "class"`).
- [ ] **Step 4: Run** `node tests/board.test.js`, `node tests/rooms.test.js` — pass.
- [ ] **Step 5: Commit** `feat: board rows by teaching group`.

### Task 7: The board's drop-downs

**Files:**
- Modify: `static/app.js` (`BDROWS`, `BDALL`, `BDKIND`, `bdHTML`'s controls, the `d.bdrows`/`d.bdday`/`d.bdall`/Four panels handlers, `bdInRow`, `akRowName`, `bdHowShut`, the full-screen lean line), `static/style.css`

**Interfaces:**
- Consumes: Task 6's tg rows.
- Produces: one control line `Viewing mode [Single|Four panels]  Show [Classes|Teachers|Rooms|Teaching groups]  [All …|one]  Day [‹] [day] [›]  Find a subject […]`.

- [ ] **Step 1:** Replace the Rows button row, the day tabs, the `All …` / name line and the Four panels button with the line above. Viewing mode Four panels = today's Four panels button (same `Board.panelsFor` choice); while it shows, Show, the second list and Day are hidden. The second list: `All classes|All teachers|All rooms|All teaching groups`, then classes by level, teachers by department (`No teacher` first when a lesson has none), rooms by kind (`No room` first likewise), TGs by department, as `<optgroup>`s; one chosen = its cycle (the same mode a click on a row's name gives, which still works and sets the list). Day: the cycle's days as the tabs label them, ‹ › step and wrap; shown only for `All …`. In full screen with Four panels the lean line keeps Viewing mode and Find a subject.
- [ ] **Step 2:** TG rows wired: `bdInRow` and drop handling treat `tg` like a class row for moving a time (a drop on another TG's row is refused with the line `A lesson moves along its own row here.`); an empty period on a TG row asks nothing and the line says `Ask about an empty period on Classes, Teachers or Rooms.`; the counters step through Classes rows as today (they switch Show to Classes).
- [ ] **Step 3:** The "How to change the timetable" box starts folded (its Show button stays; a choice the person made is kept as today).
- [ ] **Step 4: Check.** `node --check static/app.js`; `node tests/board.test.js`; browser on the made-up secondary sample with real clicks and drags: each Show and each list, ‹ ›, Four panels and back, a drag on Classes, Teachers and TG rows, a hand-over drag on Teachers rows, full screen with both modes, the counters.
- [ ] **Step 5: Commit** `feat: step 8 board controls as drop-downs, with teaching groups`.

### Task 8: README, notes, suites, real-data check

**Files:**
- Modify: `README.md` (the step 8 section near "full screen, which is not remembered when step 8 is left": a paragraph on the Rooms list and one on the drop-downs)
- Create: `docs/superpowers/plans/2026-11-29-rooms-list-notes.md` (rulings, calls for the lead, what was checked and how, what was not)

- [ ] **Step 1:** README paragraphs in the README's plain style.
- [ ] **Step 2:** Every suite: the Python suites and `node tests/*.test.js` one by one, `node --check static/app.js`, and the slow runs with `--full` (run the slow ones alone; compare a failure of `test_helper --full`/`test_typed --full` with main in a scratch worktree before calling it the branch's).
- [ ] **Step 3: Real data, counts only:** on a scratch copy of the school's newest setup and draft: every lesson row appears in exactly one TG of `Rooms.tgs` (sum equals the number of card rows plus unplaced rows); every department's TGs dry-run re-roomed into one lab gives the same made/refused counts as judging each change one by one in that order; time of the largest dry run. Print counts and seconds only.
- [ ] **Step 4:** Notes file, including the calls for the lead: leaving step 8 asks with a two-way question (`Leave step 8 and drop them?`) rather than Save / Leave / Stay; waiting changes survive filter changes and switching to Board (so changing Department does not ask); Set all and the ticked bar change shown lessons only; the empty-period and other-TG-row lines on TG rows.
- [ ] **Step 5: Commit** `docs: Rooms list and board drop-downs in the README; build notes`.
