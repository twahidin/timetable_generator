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
- Modify: `fixes.py` (new `room_said` beside `class Busy`; `room_options` near line 704)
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
