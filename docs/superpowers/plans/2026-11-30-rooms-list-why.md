# Rooms list: say why a room is refused (implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a refused change in step 8's Rooms list names what is in the way and what happens if it goes there anyway,
offers Put it here anyway at once, and the Venue filter shows the venue's wet-weather uses.

**Architecture:** the server builds the sentences (`fixes.room_said`) from the same room index the judge used, and returns
them beside the unchanged `why` (`said`, `then`); the page only shows them. The board payload's rows gain `rain`, and
`static/rooms.js` gains `Rooms.wet` for a read-only block under the list.

**Tech Stack:** Python 3 / Flask (`fixes.py`, `draft.py`), plain JS (`static/rooms.js`, `static/app.js`, `static/style.css`),
plain-assert tests (`.venv/bin/python tests/<name>.py`, `node tests/<name>.test.js`).

**Spec:** `docs/superpowers/specs/2026-11-30-rooms-list-why-design.md` (read it first; its sentences are exact copy).

## Global Constraints

- `why` stays exactly the judge's sentence everywhere: a forced fix is accepted only when its `why` equals the judgement
  on the saved draft alone (`draft.fix`, line ~568).
- The sentences are the spec's, word for word (section "The sentences").
- Tests, samples and docs use made-up names only: never the school's name, real staff or real class codes.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. To see a test fail on old code use
  `git show REV:path` into a scratch file. After your task `git stash list` must still show exactly two entries.
- Never use `pkill`/`killall` by name or pattern; stop only processes you started, by PID.
- Browser checks: a scratch `DATA_DIR`, `AI_PROVIDER=mock`, never the repo's `data/`; open the server as
  `http://<name>.localhost:<port>/`; real pointer actions (`left_click`), and say per check which kind it was.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Put it here anyway before a Save whose list reason differs from the lesson alone**: the first click is refused by
   the server, the cell is judged again alone and shows that reason, the second click saves it; nothing is ever saved
   unchecked. (Task 2, browser check 3.)
2. **A Venue swap whose other side a step 6 rule refuses**: the staying cell says "…, and its own change in this list is
   refused." and the rule's own cell keeps the rule's sentence. (Task 1, `test_said_names_a_row_whose_own_change_is_refused`.)
3. **Combined venues**: each of the three openings ("is part of", "takes in", "share") and a wet-weather room met through
   a combined venue. (Task 1, `test_said_through_a_combined_venue`.)
4. **Wet-weather lines are never lessons of the list**: not counted, not ticked by Tick all shown, not changed by Set all,
   the ticked bar or Venue swap. (Task 2, `rooms.test.js` "wet is not in filter", browser check 4.)
5. **Two waiting changes into one room**: the refused one says "…, moved there by a change waiting in this list." and its
   Put it here anyway saves it at once; the other then turns red. (Task 1, `test_said_names_a_waiting_change`; Task 2,
   browser check 2.)

---

### Task 1: The server's sentences, the Lesson tab's `said`, the board's `rain`

**Files:**
- Modify: `fixes.py` (new `room_said` beside `class Busy`; `choices` (what `draft.lesson` returns, where `holding` is built))
- Modify: `draft.py` (`_rooms_judge` near line 605, its final `return`; `board()` row dict near line 479)
- Test: `tests/test_rooms.py`, `tests/test_board.py` (lines ~429–431, ~560–569 exact dicts gain `said`), `tests/smoke.py`
  (line ~524 key set gains `"said"`; any board row key set gains `"rain"`), `tests/test_combined.py` if it compares room dicts.

**Interfaces:**
- Produces: `fixes.room_said(b: Busy, room: str, d: int, p: int, n: int, ignore=(), moved=(), stays=()) -> tuple[str, str] | None`.
  `ignore`: lesson ids set aside (the changed lesson). `moved`/`stays`: sets of `(lesson id, group)` keys: rows put in
  their room by a change made in this judging / rows whose own change in this list is refused. Returns `(said, then)` per
  the spec, or `None` when no other lesson is in the way.
- Produces: `/api/draft/rooms` and `draft.rooms` → `refused: [dict(i, why, said, then)]`.
- Produces: `draft.lesson(...)["rooms"][k]` gains `said` (`""` when free; the judge's sentence when `room_said` gives None).
- Produces: `/api/draft/board` card rows gain `rain: [str]` (the row's wet-weather rooms, `_split_list`, `"TBC"` left out).

- [ ] **Step 1: Write the failing tests** in `tests/test_rooms.py` (use the file's `save_draft`/`workbook` helpers; the
  workbook's last column is "Rain room"). Each asserts exact strings built from the file's made-up names:
  - `test_said_names_a_lesson_in_the_room`: R1 holds lesson A; change lesson B (same time) to R1 →
    `refused == [dict(i=0, why=f"{R1} is in use then.", said=f"{R1} holds {what(A)} then.", then=f"If it goes here anyway, both are in {R1} then.")]`.
  - `test_said_names_a_wet_weather_room`: lesson A in R0 with Rain room R1; change B to R1 → `said == f"{R1} is the wet-weather room of {what(A)} then (on a dry day it is in {R0}).")`,
    `then == f"If it goes here anyway, on a wet day both are in {R1}."`; and with A in no room the bracket is gone.
  - `test_said_names_a_waiting_change`: B and C at one time both sent to R2 → B made, C refused with
    `said == f"{R2} holds {what(B)} then, moved there by a change waiting in this list."`,
    `then == f"If it goes here anyway, it is saved now and that waiting change cannot go there."`.
  - `test_said_names_a_row_whose_own_change_is_refused`: extend the existing "swap whose one side a rule refuses" set-up;
    the staying side's `said` ends `", and its own change in this list is refused."`; the rule side's `said == why`, `then == ""`.
  - `test_said_counts_more_lessons`: two other lessons in the way → `said` ends with `" 1 more lesson uses it then."`.
  - `test_said_for_a_rule_is_the_rule`: an "Only in venues" refusal → `said == why` and `then == ""`.
  - `test_said_through_a_combined_venue` (the file's combined-venue set-up near line 462): the three openings of the spec,
    and a wet-weather room met through a combined venue.
  - `test_said_for_a_room_of_two`: a room with `room_cap` 2 holding 2 → `said == f"{room} already holds 2 lessons then, the most it takes at once."`.
  In `tests/test_board.py`: `draft.lesson` rooms in use carry the same `said` (one in the room, one wet-weather), free
  ones `said == ""`; a board card row carries `rain == [R]` and `[]` for none and for "TBC".
- [ ] **Step 2: Run them to see them fail**: `.venv/bin/python tests/test_rooms.py`, `.venv/bin/python tests/test_board.py`
  → fail on the missing `said` / `rain` keys.
- [ ] **Step 3: Implement `fixes.room_said`.** Walk the room's single rooms (`b.rooms(room)`) over periods p..p+n-1:
  first the rows in the room (`b.at["r", s, d, q]`), then the wet-weather rows (`b.at["h", s, d, q]`), skipping ids in
  `ignore`; the first such row is the one named (a row in the room before any wet-weather row), the distinct other lesson
  ids give "more". The combined-venue opening compares the chosen room, the holder's venue (its `room`, or the wet-weather
  entry that reaches s) and s. A room with `m["room_cap"].get(s, 1) > 1` that is full uses the capacity sentence.
- [ ] **Step 4: Wire it.** `_rooms_judge`'s final return: for each refused i whose `why == f"{fl[i]['room']} is in use then."`,
  `room_said(st["ctx"]["busy"], fl[i]["room"], x["d"], x["p"], x["n"], ignore={fl[i]["id"]}, moved={key(fl[j]) for j in st["made"]}, stays={key(fl[j]) for j in held} - {key(fl[i])})`
  with x = `st["rows"][key(fl[i])]`; otherwise or on None: `said = why`, `then = ""`. `room_options`: `said` from
  `room_said(b, room, row d/p/n, ignore={lesson_id})[0]`, else the judge's sentence. `board()`: `rain` on each row.
- [ ] **Step 5: Run the tests to see them pass**: `.venv/bin/python tests/test_rooms.py`, `tests/test_board.py`,
  `tests/test_combined.py`, `tests/smoke.py`, `tests/test_fixes.py` → all pass (update only key sets and exact dicts
  that gained `said`/`rain`).
- [ ] **Step 6: Commit** `feat: the Rooms list's refusals say what is in the way (said, then); board rows carry rain`.

### Task 2: The page: the red box, Put it here anyway at once, the Lesson tab, the wet-weather block

**Files:**
- Modify: `static/rooms.js` (`tgs`: each lesson gains `rain`; new `wet`; export it)
- Modify: `static/app.js` (`rlCellHTML`, `rlJudged`, `rlJudgeOne`, `rlAnyway`, `bdLessonRoom`, `rlBodyHTML`/`rlDraw`)
- Modify: `static/style.css` (the block's look)
- Test: `tests/rooms.test.js`

**Interfaces:**
- Consumes: Task 1's `refused[].said/then`, rooms' `said`, card rows' `rain`.
- Produces: `Rooms.wet(list, f) -> [{tg, lesson}]`, f = `{venue, parts, day}`: placed lessons one of whose `rain` entries
  shares a single room with the venue (`single(x) = parts[x] || [x]`), on the Day filter's day when set, in `(d, p)` order.

- [ ] **Step 1: Write the failing tests** in `tests/rooms.test.js`: `tgs` copies `rain`; `wet` finds a lesson whose rain
  is the venue, one through a combined venue either way, none for "" venue, obeys `day`, ignores the department, teacher,
  class and find filters; "wet is not in filter": `filter` with that venue does not return the wet-only lesson.
- [ ] **Step 2: Run** `node tests/rooms.test.js` → fails (`wet` not a function).
- [ ] **Step 3: Implement** `tgs`'s `rain` and `Rooms.wet`.
- [ ] **Step 4: The page.**
  - Keep `L.judged.refused` as key → `why` (the forced fix sends it unchanged); keep the shown text beside it (e.g. a second
    map key → `said + " " + then`, trimmed), filled by `rlJudged` and `rlJudgeOne`, repainting a cell when its text changes.
  - `rlCellHTML`: the red box shows that text (falls back to `why`); **Put it here anyway** and **Drop this change** whenever
    the cell is refused, before any Save. `rlAnyway` no longer needs the cell to have been tried by a Save. If `tried` is then
    unused, remove it, and grep that every removed name is no longer used.
  - `bdLessonRoom`: the question's text is `x.said` when present, else today's text.
  - When `L.venue` is set and `Rooms.wet(rlAll(d), {venue: L.venue, parts: d.room_parts || {}, day: L.day})` is not empty,
    after `#rlRows` (outside the lazily drawn rows): a block `<div class="rlwet">` with the heading
    `On a wet day {venue} is also the wet-weather room of:` and one line each `{rlWhen(l)} · {tg.name} · {classes joined ", "} (in {l.room})`
    (the bracket left out when it has no room). Redrawn whenever the list is (filter changes, board fetch).
  - `style.css`: `.rlwet` muted and greyed like the list's muted text, no controls.
- [ ] **Step 5: Run** `node tests/rooms.test.js`, `node --check static/app.js`, `node tests/board.test.js`,
  `node tests/draft.test.js` → pass.
- [ ] **Step 6: Browser checks** on a scratch server (made-up sample school with lessons given rooms and a Rain room by
  upload, like `tests/test_rooms.py`'s `workbook`), real clicks:
  1. A lesson set to a room another lesson holds: the red box says "{room} holds … then. If it goes here anyway, both are in
     {room} then." with both buttons before any Save; Put it here anyway saves it (the board shows it in the room).
  2. Two waiting changes into one room: the second's text ends "moved there by a change waiting in this list."; its Put it
     here anyway saves it; the other turns red.
  3. A list reason that differs from the lesson alone (e.g. check 2 before the first is saved, if it applies; else say what
     was tried): first click refused with the server's sentence, cell judged again, second click works.
  4. Venue = a room that is some lesson's wet-weather room: the greyed block lists it; Tick all shown, the count and Venue
     swap leave it alone; the Day filter hides it on other days.
  5. The Lesson tab's room list: choosing a wet-weather-held room asks with the wet-weather sentence.
- [ ] **Step 7: Commit** `feat: the Rooms list shows why, offers Put it here anyway at once, and lists a venue's wet-weather uses`.

---

## Part 2: change a wet-weather room by hand (tasks 3–6)

**Spec for tasks 3–6:** `docs/superpowers/specs/2026-11-30-wet-weather-room-design.md` (read it with the first spec; its
sentences are exact copy). The Global Constraints above bind these tasks too.

**Review Focus for part 2** (each pinned by a test in its task):
1. **The 2R3/2R2 trade in one Save, either order**: a room change into a room that is another row's wet-weather room, sent
   with that row's wet-weather change away from it, is made in one Save whichever is sent first; one Undo takes both back.
   (Task 3, `test_a_room_and_a_wet_weather_room_trade_in_one_save`.)
2. **Two rows' wet-weather rooms in one room on a wet day** are refused (not only lessons in it). (Task 3,
   `test_a_wet_weather_room_already_someones_is_refused`.)
3. **A forced wet-weather change** is accepted only with the judgement's own `why`. (Task 3,
   `test_a_wet_weather_change_is_forced_only_with_its_why`.)
4. **A row with both a room change and a wet-weather change waiting**: both judged, neither drops the other on the page.
   (Task 3 test `test_one_row_room_and_wet_weather_both_wait`; Task 5 `rooms.test.js` "wantRain keeps the room change".)
5. **A swap with a wet-weather room when the shown lessons have no room** leaves that row with none and says so. (Task 6,
   `rooms.test.js` "swap with a wet-weather room from no room", browser check.)

### Task 3: The `rain` change on the server

**Files:**
- Modify: `draft.py` (`FIELDS`, `FORCED`, `_whole`, `fix`, `rooms`, `_rooms_judge`), `fixes.py` (`Busy`: `unrain`/`rerain`;
  `judge`: a `rain` branch; `apply_one`: a `rain` branch), `app.py` only if `/api/draft/rooms` validates item shapes.
- Test: `tests/test_rooms.py`, `tests/test_fixes.py` (if it lists fix kinds), `tests/smoke.py` (if it lists kinds).

**Interfaces:**
- Consumes: Task 1's `fixes.room_said(b, room, d, p, n, ignore=(), moved=(), stays=())`.
- Produces: fix `dict(kind="rain", id: int, group: str, rain: list[str])`; `draft.FIELDS["rain"] == ("id", "group", "rain")`;
  "rain" in `draft.FORCED`; `/api/draft/rooms` items `dict(id, group, room)` or `dict(id, group, rain)`; refused entries as
  Task 1's (`i, why, said, then`). `Busy.unrain(x)` / `Busy.rerain(x, was: str)` mirror `unroom` / `reroom` for `at["h", ...]`.

- [ ] **Step 1: Write the failing tests** in `tests/test_rooms.py` (made-up rows; a "Rain room" column value; `ch_rain(i, rooms)`
  helper building `dict(id=i, group=..., rain=rooms)`):
  - `test_a_wet_weather_change_is_made_and_undone`: A in R0 with rain R1 → rain [R2] saved; the row's rain is `R2`; history
    text `f"{what(A)} on {when}: wet-weather room {R2}, not {R1}."`; one Undo puts back `R1`. To none: text ends
    `"wet-weather room none, not {R1}."`.
  - `test_a_wet_weather_room_with_a_lesson_in_it_is_refused`: B in R2 then → `why == f"{R2} is in use then."`,
    `said == f"{R2} holds {what(B)} then."`, `then == f"If it goes here anyway, on a wet day both are in {R2}."`.
  - `test_a_wet_weather_room_already_someones_is_refused`: C has rain R2 then → refused, `said` the wet-weather sentence.
  - `test_its_own_room_or_twice_is_refused`: rain [R0] for a lesson in R0 → refused `f"{R0} is in use then."`; a two-class row
    given `[R2, R2]` → refused.
  - `test_a_room_not_on_step_1_refuses_the_whole`: rain ["Nowhere Hall"] → ValueError "Nowhere Hall is not on the setup's list of rooms."
  - `test_a_room_and_a_wet_weather_room_trade_in_one_save`: A (PE) in R0 with rain R1; B at the same time in R2: changes
    `[ch(B, R1), ch_rain(A, [R2])]` and the reverse order → both made in one batch; rooms B=R1, A rain=R2; one Undo
    takes both back.
  - `test_one_row_room_and_wet_weather_both_wait`: one row with a room change and a wet-weather change in one list → both made.
  - `test_a_wet_weather_change_is_forced_only_with_its_why`: `/api/draft/fix` with kind rain, force True and the refusal's
    why → made; with another why → 400 with the judgement's sentence.
  - `test_a_wet_weather_room_through_a_combined_venue`: rain into a single room of a pair while a lesson is in the pair → refused.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_rooms.py` → fail ("This kind of fix is not known.").
- [ ] **Step 3: Implement** the kind: `_whole` validates `rain` is a list of strings (each through `fixes._room`, so a room not on
  step 1 is refused for the whole request); `apply_one` sets `x["rain"] = ", ".join(new)` with the spec's text; `judge`'s
  `rain` branch checks each new entry per the spec (rows in it, other wet-weather uses, own room, twice), reads no step 6 rule,
  and uses `room_said` for `said`; `fix` passes force as for a room.
- [ ] **Step 4: Judge both kinds together** in `_rooms_judge`: the waiting entry's key is `(id, group, kind)`; at a round's start
  a row with a waiting rain change is `unrain`ed (as `unroom` for a room change), and `put` `rerain`s it; `cells` and
  `hold_blocked` treat a wet-weather entry as occupying its single rooms (one use each); `same` for a list equal to the row's;
  the last passes as today. Keep every existing test of `test_rooms.py` passing unchanged.
- [ ] **Step 5: Run** `.venv/bin/python tests/test_rooms.py`, `tests/test_fixes.py`, `tests/test_board.py`, `tests/smoke.py`,
  `tests/test_history_draft.py` → pass.
- [ ] **Step 6: Commit** `feat: a wet-weather room can be changed on step 8 (fix kind rain), judged with room changes`.

### Task 4: What the page needs to offer wet-weather rooms

**Files:**
- Modify: `fixes.py` (`choices`: wet-weather choices), `draft.py` (`_rooms_judge`'s refused entries: `wet`)
- Test: `tests/test_board.py`, `tests/test_rooms.py`, `tests/smoke.py` (key sets)

**Interfaces:**
- Produces: `draft.lesson(...)` gains `rain: [str]` (the row's entries, "TBC" kept) and `rains: [dict(room, free, holding,
  said)]`, one per venue, for a wet-weather choice of this row (this lesson set aside; ordered: the row's classes' home rooms
  first, then free, then in use, each in the setup's order); both `[]` when the row has no wet-weather rooms.
- Produces: a refused entry whose named lesson is there as a wet-weather use gains
  `wet = dict(id, group, rain: [str], at: int, free: [str])`: that row, its list, the index of the entry that hits, and the
  rooms free for that entry then on the timetable the Save would leave (its class's home room first, then the setup's order).

- [ ] **Step 1: Failing tests**: `draft.lesson` of a PE row gives `rain == [R1]` and `rains` with R1's entry free, a room
  holding a lesson `free=False` with its `said`; a non-PE row gives `[]`, `[]`. A refusal caused by A's wet-weather use gives
  `wet == dict(id=A, group=..., rain=[R1], at=0, free=[...])` whose `free` excludes rooms in use then and starts with A's class's
  home room when free; a refusal caused by a lesson in the room has no `wet`.
- [ ] **Step 2: Run** them → fail.
- [ ] **Step 3: Implement** both (reuse Task 3's rain check for "free").
- [ ] **Step 4: Run** `tests/test_board.py`, `tests/test_rooms.py`, `tests/smoke.py` → pass.
- [ ] **Step 5: Commit** `feat: the Lesson tab's wet-weather choices and a refusal's way out (wet)`.

### Task 5: The Rooms list's wet-weather lists and the red box's way out

**Files:**
- Modify: `static/rooms.js` (`wantRain`, `prune`, `payload`, the waiting entries), `static/app.js` (`rlCellHTML`, the
  waiting/judged maps, `rlAnyway`, `rlFill` for the wet-weather lists), `static/style.css`
- Test: `tests/rooms.test.js`

**Interfaces:**
- Consumes: card rows' `rain` (Task 1, as `lesson.rain` from `Rooms.tgs`), refused `wet` (Task 4), the server items of Task 3.
- Produces: waiting entries `{id, group, kind: "rain", rain: [str], was: [str]}` beside room entries `{id, group, room, was}`
  (kind absent = room); `Rooms.wantRain(wait, lesson, rain) -> wait` (replaces only that row's rain entry; none when equal to
  its own); `Rooms.payload` sends `{id, group, rain}` for rain entries; `prune` drops a rain entry whose row's rain changed.

- [ ] **Step 1: Failing tests** in `tests/rooms.test.js`: `wantRain` adds, replaces, removes when equal, and keeps the same
  row's room entry ("wantRain keeps the room change"); `want` keeps the row's rain entry; `payload` shapes; `prune` for rain.
- [ ] **Step 2: Run** `node tests/rooms.test.js` → fail.
- [ ] **Step 3: Implement** rooms.js.
- [ ] **Step 4: The page**: a cell of a row with rain shows one "Wet weather" list per entry under its room list (options per the
  spec: "No wet-weather room", the class's home room first, then every room by kind; filled lazily like the room lists); its own
  waiting/red state and buttons, keyed `${id}|${group}|rain`; Put it here anyway sends `{kind: "rain", id, group, rain, force,
  why}`; a waiting change to none shows the spec's muted line. A refused room cell whose entry has `wet` shows
  "Give {classes} another wet-weather room" with `wet.free` and "No wet-weather room"; a choice adds `wantRain` for that row
  (entry `at` replaced) and the list is judged again. `Board.busyRefusal` accepts kind "rain" like "room".
- [ ] **Step 5: Run** `node tests/rooms.test.js`, `node tests/board.test.js`, `node --check static/app.js` → pass.
- [ ] **Step 6: Browser checks** (scratch server, made-up school, real clicks): (1) a PE cell's Wet weather list: choose a free
  room → blue → Save → the board's lesson shows it; Undo puts it back. (2) choose a room in use → red with the wet-weather
  sentence, Put it here anyway works. (3) the trade: a lesson set to a PE row's wet-weather room → red with "Give … another
  wet-weather room" → choose a free room → both blue → Save → both made; one Undo takes both back. (4) a waiting change to none
  shows the muted line.
- [ ] **Step 7: Commit** `feat: the Rooms list changes wet-weather rooms and offers a way out in the red box`.

### Task 6: Venue swap with a wet-weather room, and the Lesson tab's list

**Files:**
- Modify: `static/rooms.js` (`swapRain`, `swapCands`), `static/app.js` (the swap chooser lines and `rlSwapDo`; `bdLessonLists`,
  a wet-weather choice handler beside `bdLessonRoom`), `static/board.js` (a `rainFix` beside `roomFix`)
- Test: `tests/rooms.test.js`, `tests/board.test.js`

**Interfaces:**
- Consumes: Task 5's `wantRain`/entries; `draft.lesson`'s `rain`/`rains` (Task 4).
- Produces: `Rooms.swapRain(wait, shownA, B) -> {wait, n, left}`: for each group of meeting lessons where the shown lessons have
  one room and B's meeting lessons each have exactly one wet-weather room and all the same one, the shown lessons get that room
  and B's rows get the shown room as their wet-weather room (`[]` when the shown room is none); other groups are left.
  `Rooms.swapCands` returns, after today's entries, `{key, name, dept, k, rain: true}` for rows where `swapRain(...).n > 0`.
  `Board.rainFix(lesson, r, rain) -> {kind: "rain", id, group, rain}`.

- [ ] **Step 1: Failing tests**: `swapRain` trades a room with a wet-weather room; from no room gives `rain: []` ("swap with a
  wet-weather room from no room"); leaves a group whose B rows have two wet-weather rooms; `swapCands` lists a rain candidate
  after the room candidates; `Board.rainFix` shape.
- [ ] **Step 2: Run** `node tests/rooms.test.js`, `node tests/board.test.js` → fail.
- [ ] **Step 3: Implement** rooms.js and board.js.
- [ ] **Step 4: The page**: the chooser shows a rain candidate as "{name} · its wet-weather room" (the room in the right-hand
  column), choosing it applies `swapRain` (waiting, judged); the Lesson tab shows the spec's "Wet-weather room" list per entry
  from `j.rain`/`j.rains` (groups "Free then", "In use then" with holding, "No wet-weather room"); a free choice posts at once,
  one in use asks with `said` (`BDWHY.useAnyway`, "Yes, use it") then posts forced with the server's why.
- [ ] **Step 5: Run** the node suites and `node --check static/app.js` → pass.
- [ ] **Step 6: Browser checks**: (1) Venue swap on a lesson at the same time as a PE lesson: the rain line shows; choosing it
  makes both waiting; Save makes both. (2) from a lesson with no room: the PE row's change to none shows the muted line. (3) the
  Lesson tab of a PE lesson: the list, a free choice saved at once, an in-use one asked then forced; Undo.
- [ ] **Step 7: Commit** `feat: Venue swap trades with a wet-weather room; the Lesson tab changes it`.
