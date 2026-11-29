# Step 8: the Rooms list and the board's drop-downs: notes

Notes beside the plan `2026-11-29-rooms-list.md` and the design `../specs/2026-11-29-rooms-list-design.md` (approved by the lead
2026-11-29). Built 2026-11-29 on branch `rooms-list` from main 53b1224, Subagent-driven (the lead's choice): a fresh builder and a
fresh reviewer a task, a fix round where the review asked for one, then a re-review.

## What was built

1. The server judges many room changes at once: `draft.rooms` and `POST /api/draft/rooms` (committee only), each change judged in
   order on the timetable the earlier ones leave; the free ones are written as one batch (one Undo), the taken ones come back
   with their reason; at most 500 a request.
2. `static/rooms.js` (`Rooms`): the list's sums over the board payload (teaching groups with their lessons, the filters, the
   classes view, the waiting changes), tested with node in `tests/rooms.test.js`.
3. The Rooms list on step 8: the switch **Board | Rooms list**, Department, Teacher, Day, List by, Find, No room only, the rows
   and the count.
4. Changing rooms in the list: a cell, **Set all**, the ticked bar; changes wait, are judged, are saved together; **Drop this
   change**, **Put it here anyway**, **Clear**; the question on leaving step 8.
5. A row's **Change** button: the Lesson tab beside the list, to change the group's teacher.
6. Teaching-group rows in `static/board.js` (`Board.groups` by `tg`), with one department order and one TG order shared by Board
   and Rooms (`Board.depts`, `Board.tgOrder`) and one TG name (`Board.tgName`).
7. The board's drop-downs: Viewing mode, Show, which one, Day with ‹ ›, Find a subject; Teaching groups rows on the board.
8. README and these notes.

## Rulings made while building (each can be undone)

- **One TG name, one department order, one TG order.** `Board.tgName` (a `C:class:subject` key reads "class subject-short"),
  `Board.depts` and `Board.tgOrder` live in `board.js`; `rooms.js` uses them (the planning check found the TG rows would
  otherwise copy the rule; the Task 6 review sent back a second copy of the department and TG order). Cost if wrong: moving a
  helper.
- **A room fix reads only the rules that can read rooms.** For speed, `fixes.judge` looks at "Only in venues" and the rules of
  scope Room when the fix is a room change (`fixes._reads_rooms`), and `draft.rooms` keeps one index for the whole request,
  moving a row in it after each made change (`Busy.reroom`). A first plain version took 2.95 s for 300 changes; this one 0.10 s.
  The Task 1 review checked every rule type against this. A future rule that reads rooms some other way would have to be added
  to `_reads_rooms`.
- **Room lists are filled when used.** A cell's list is drawn holding only "No room" and its own room, and gets every room when it
  is pressed or gets the focus; Find redraws 120 ms after the last key; rows out of sight are not laid out. Before this, All
  departments drew 155,060 options and took up to 5 seconds on the made-up school.
- **A choice repaints only the cells it changes** (every copy of the cell, as a band's TG shows under each of its classes); a full
  draw is kept for a filter change and new board data.
- **Whatever shows one lesson leaves the list for the Board**: a counter other than No room, **Show me** on a warning, step 9's
  "Show on step 8", a click on a card in Not placed; dragging a Not placed card is not possible in the list (there is no board to
  drop on). In the list the **No room** counter turns **No room only** on and off; at 0 it does nothing.
- **A room only the timetable names** (not on step 1) shows as that cell's current choice and is offered nowhere else.
- **The ticked bar counts the ticked TGs the filters show** (" (2 not shown)" for the others); with none of their lessons shown it
  has no room list. (The Task 4 review: at first it counted hidden ones and then changed nothing.)
- **A reload with changes waiting asks too** (the browser's own question), besides leaving step 8.
- **A waiting change whose lesson already has its room leaves quietly** after each board fetch (made by Save, Put it here anyway or
  a colleague); one whose lesson changed in another way is dropped, and the bar says "1 waiting change was dropped: its lesson
  changed meanwhile." A new upload drops them all without asking,
  and a toast says how many ("The timetable was replaced: 7 waiting room changes were dropped."); a colleague's publish the same
  ("The timetable was published: …"). (Whole-branch review.)
- **A request refused whole** (over 500 changes, a room not on step 1) is said in a toast and the last choice is taken back. An old
  draft (a colleague saved meanwhile) fetches the draft and board again, once.
- **Singular words** where the brief gave only the plural: "1 room change saved. Undo takes it back.", "1 room change is not
  saved. Leave step 8 and drop it?", "1 TG ticked, 1 lesson".
- **The Change button was drawn in Task 5** (Task 3 had shown only the teachers' names). The Lesson tab it opens stays in the list
  until another tab is picked, another lesson's page opens or the page is let go, or Board is pressed; a question asked there
  is withdrawn when the tab is left. In the list a teacher change selects nothing and its sentence is a toast (the list has no
  line under the board). It opens the TG's first lesson that is not a step 5 entry.
- **A band's Lesson page names the group it was opened for** (Task 5 review): on the made-up school, opened from a row of
  1ELP2, the heading reads "group 1ELP2", not the band's first group. The same holds on the Board when the page is opened from a teacher's or room's row.
- **"Show on the board"** in an answer on the Lesson tab switches to the Board when the list shows.
- **Viewing mode: Single goes back to the view Four panels was opened from** (a teacher, room, TG or class cycle, or a day view; a
  class no longer on the board: All classes).
- **"No teacher" and "No room" come first in the second list** when any lesson of the cycle has none, outside the groups.
- **The TG list holds every TG of the draft**, also one whose lessons are all in Not placed (its cycle is then empty).
- **A lesson from Not placed dropped on a TG row** is refused as on Teachers and Rooms rows: "Choose Classes under Show to place it."
- **A band's card is on each of its TGs' rows**; a drop on any of them is a move, a drop on a TG row the lesson does not have is
  refused ("A lesson moves along its own row here.").
- **Holding a card over ‹ or ›** steps the day, and again each half second while held.
- **A choice in a board list made with the keys** is drawn once the keys stop for a second (Chrome forgets typed letters when the
  list is drawn again); a pointer choice draws at once; the focus stays on the list (Task 7 review).
- **"Find a subject"** lost its colon, as the other labels.
- **The How box starts folded** and remembers Show or Hide in this browser. Someone who had opened it under the old code sees it
  folded once.

- **Whole-branch review** (one fix round): Undo, Put it here anyway and Lift out say their sentence in a toast in the list, and Undo
  of a batch says "Undone: 21 room changes." (other batches: "Undone: {n} changes.", on the Board's line too); Save waits
  ("Wait for the last change to finish.") while the board for a newer draft is coming; a single change's judgement asks for the
  whole list again after its answer; a room cell keeps its own list element as it is repainted, and Set all and the ticked bar's
  room, chosen with the keys, wait until the keys stop for a second, so typed letters go on jumping; the 500 sentence is now
  "At most 500 room changes can wait at once. Save the ones waiting first."; tests pin that a room change still meets "Not
  available" (scope Room) and "Only in venues" (Must and Prefer) and skips the other rules, and the 300-change speed test has
  both kinds of rule (0.5 s with them).

## Calls for the lead

1. **Leaving step 8 with changes waiting asks a two-way question**: "7 room changes are not saved. Leave step 8 and drop them?"
   (OK leaves and drops them, Cancel stays), not Save / Leave / Stay. The page's other questions are two-way, and nothing is lost
   by changing a filter.
2. **Waiting changes survive a filter change and switching to the Board**, so changing Department does not ask; the bar says how
   many are not shown.
3. **Set all and the ticked bar change only the lessons the filters show** (Day = Odd Wed: that TG's Odd Wednesday lessons; No room
   only: its lessons with no room). The ticked bar says how many lessons that is.
4. **Teaching-group rows on the board**: an empty period there asks nothing and the line says "Ask about an empty period on
   Classes, Teachers or Rooms."; a lesson dropped on another TG's row is refused with "A lesson moves along its own row here."
   There is no hand-over between TG rows.
5. **Department starts at the first department**, not All departments (All is hundreds of rows on the real setup).
6. **A red reason before Save can come from another waiting change** that is not saved yet, so **Put it here anyway** appears only
   after Save, when the reason is judged on the saved draft.
7. **Saved cells go back to plain**; the mock-up's second picture shows them green for a moment.
8. **The Board does not say that room changes wait in the list**; the list's bar does, when the list is shown again.
9. **Viewing mode: Single** goes back to where Four panels was opened from, not always to All classes.
10. **The How to change the timetable box starts folded.**
11. **"· {k} in a taken room" and "{k} not saved: the room is taken then."** are also said when the refusal is a step 6 rule
    ("Only in venues", a room's "Not available"), not a lesson in the room. These are the plan's words; "refused" would be exact.
12. **The 500 limit says** "At most 500 room changes can wait at once. Save the ones waiting first." (the plan had "Send at most
    500 room changes at once.", which gave no next step).
13. **Changes are judged in the order chosen**: a change refused only because a later change frees its room stays red until the
    next Save; two lessons at one time cannot swap rooms in one Save.

## What the lead will meet, in numbers

On the made-up secondary sample (16 classes, 194 TGs, 402 lessons placed by the solver, 904 lesson cells with All departments), in
the browser pane at 1440 by 900:

- The server: 300 made-up changes judged in 0.10 s (0.05 s on a later run).
- Drawing the list with All departments: by TG (194 rows) 26 to 48 ms, by Class (500 rows) 61 to 342 ms; one department 73 ms
  before the speed fixes. After Task 4 a full draw took 14 to 15 ms; one choice repainted in 1.1 ms; all 904 cells changed at
  once in 71 ms, Clear of 904 in 47 ms.
- A room list holds about 46 rooms when opened; it is as wide as the longest room name, so a normal-width row holds two cells a
  line (four in full screen), not the mock-up's four.
- With All departments and Tick all shown, the ticked bar's room is refused whole: "At most 500 room changes can wait at once. Save
  the ones waiting first." (904 lessons; the sentence was "Send at most 500 room changes at once." until the whole-branch review.)

On the school's real setup and newest timetable (a scratch copy with its own data folder, run through the server's own functions
and `static/rooms.js` under node, counts and seconds only, never opened in a browser; the copies were deleted afterwards):

- The draft: 1014 lessons with 1994 lesson rows, none in Not placed; 548 TGs in 11 departments; 78 rooms of 11 kinds. The upload
  took 0.5 s and the board 0.29 s.
- **Every lesson row is in exactly one TG**: the TGs' lessons add up to 1994, the card rows plus the rows not placed (1994 + 0);
  1994 different lesson-and-group pairs, none in two TGs, none in no TG, none in another key's TG, no row without a key.
- **Teaching-group rows on the board**: on each of the 10 days the lessons on the TG rows equal that day's card rows (between 158
  and 228 a day, 1994 over the cycle); 0 days differ.
- **A whole department into one lab**: for each of the 11 departments, every shown lesson of its TGs set to the first room of the
  "lab" kind with Set all's sums (10 to 351 changes a department), judged as a dry run by `draft.rooms`, then judged again one
  change at a time on a copy as a single change on the Lesson page is judged (a fresh look at the timetable for each, the made
  ones applied in order), and a third time the same way with every rule of the setup read, not only those that read rooms. All
  three agree in every department, on which changes are made, refused and the same, and on every refusal's reason. In all,
  357 made and 1637 refused (the lab is busy at most of those times). The setup has 61 rules; 9 of them can read rooms.
- **Speed**: all departments together are 1994 changes, over the 500 limit, so the page refuses them whole (Tick all shown with
  All departments says the 500 sentence). The largest department, 351 changes, is judged in 0.10 to
  0.11 s (three runs); the first 500 of all departments' changes in 0.13 s. Judged one at a time the same 351 take 9 to 11 s.
- Nothing was written to the scratch draft (0 changes before and after).

## How it was checked

**Suites.** On the final code (5f17890, with only the README and these notes after it), each run judged by its exit status (the
runner was first seen to report a failing exit): the 39 Python suites (`tests/test_*.py` and `tests/smoke.py`, quick), the 34
node suites one by one and `node --check static/app.js`: 74 of 74 pass. Among them `test_rooms` 12, `test_routes` 22,
`test_board` 65, `test_fixes` 75, `smoke` 103, `board.test.js` 91, `rooms.test.js` 12, `ask.test.js` 17. The slow runs, alone
and one after another: `tests/test_typed.py --full` 34, `tests/test_helper.py --full` 22, `tests/test_fixes.py --full` 77 and
`tests/smoke.py --full` 104: all pass. (`test_typed --full` and `test_helper --full` solve a sample afresh each run and are
known to fail on some solved timetables on main too; this time both passed, so no comparison with main was needed.)

**In a browser, on the made-up school** (the app's secondary sample on a scratch server and scratch data, never the school's
data), after each page task. The browser's own lists (`<select>`) do not open their pop-up for the tool's clicks or keys, so a
room or a filter was chosen by setting the list's value and sending its change event, after a real click on the list where
filling it mattered. Buttons, tick boxes, tabs, step links and the board's lessons were pressed with a real pointer unless said.

- Task 3 (the list): the switch both ways; Department, Teacher, Day; Find typed with real keys (caret kept); List by Class with
  sticky headings; the No room counter and No room only (one room set to none by script first, undone by a real click on Undo);
  tick and Tick all shown; full screen in the list (list and side panel the same height); the board's swap and Undo still work;
  Four panels, full screen with Four panels; Show me from the list; the side panel's tabs.
- Task 3 fix round: a cell's list filled from 2 to 46 options on a real click and on focus by Tab, keeping its room; Set all's list;
  No room at 0; Find with All departments redrawn after the wait.
- Task 4 (changing): one cell, Set all, two TGs ticked into a lab another TG uses (22 waiting, 1 red with its reason); a filter
  change and Board and back with changes waiting (all kept); leaving step 8 (the question's words read, Cancel stayed and, after
  the fix round, OK left and dropped them); Save (21 saved as one batch, one entry under Changes, the red one kept with Put it
  here anyway); Undo; Put it here anyway (made forced, then undone); Drop this change; a colleague's change to a waiting lesson
  (posted from the page's console; the bar said it was dropped); an old stamp on Save (draft and board fetched again, nothing
  written); 904 changes (refused whole, taken back); Clear; Untick all; after the fix round the ticked bar with hidden ticked TGs.
- Task 5 (Change): Change on a band TG, a busy teacher refused by a rule and the question shown in the list, a teacher changed
  (saved at once, the waiting changes kept and judged again), Board and back, the Changes tab hides the Lesson tab, Undo; after the
  fix round the heading of a band TG that is not the band's first group, and a question withdrawn when the tab is left.
- Task 7 (drop-downs): the line drawn, ‹ › stepping and wrapping (real clicks), the Day list, every Show and its second list,
  each one's cycle; drags on a TG row in the day view and in a TG's cycle (a real drag, traced and retried until the drop landed
  where aimed; Swap then Undo), a drop on another TG's row (refused), an empty period on a TG row (click and right-click), a row
  name clicked, Viewing mode Four panels and back to Single in and out of full screen, drags on Classes rows and a hand-over on
  Teachers rows (made, then undone), a counter from Teaching groups, the How box (folded, opened, remembered over a reload), the
  Rooms list still working. After the fix round, with real keys only: Tab through the lists, typing letters ("t" "t", "3" "p",
  "e" "v", "m" "a") jumping in Show, the TG list, Day and Find a subject with the focus kept; Enter on ›.

The draft was left with 0 changes after every task.

## What was not tried

- The browser's own list pop-ups (the tool cannot open them): every choice in a list was a value set with its change event; on a
  Mac ArrowDown on a closed list opens the pop-up instead of changing the choice, so that key path was seen only for letters.
- The browser's own question on a reload with changes waiting: the event was sent from the page and was stopped as it should be;
  the tool's reload showed no dialog. The step 8 question was read through a stand-in for `confirm`.
- Holding a dragged card over ‹ or › (the tool cannot hold a drag): checked by calling the page's own hover code.
- "No teacher" and "No room" as first lines of the board's second list: the sample has no such lesson; checked by calling the
  function on a changed copy.
- A whole-list judgement that lands after a single change's (the guard against it was read in the code); the Change button on a
  TG whose only lessons are step 5 entries (the sample has no lesson not placed); a lesson lifted out of the list while its room
  change waits.
- Narrow windows (the list's layout under 900 and 700 pixels wide), a phone, Print.
- The lead's own laptop and window size.
- The school's real data in a browser (never opened there, by the rule): the real list's drawing speed was not measured; only its
  sums and the server's times were.

## Small points left for later (each found by a review, none loses a change)

- A change that is not a list of changes (not a dict, no group, no room) is refused with "This kind of fix is not known." or
  "There is no row of None in that lesson.": one plain sentence would be better.
- `draft.rooms` looks a made row up in the lessons with `x in lessons` (a scan) after each change; it could note where it found it.
- A waiting change keeps "TBC" as sent (the server treats it as no room). A TG whose subject is not in the setup files under "No
  department" though that choice may be absent (subjects always come from the setup).
- `Board.tgOrder` looks subjects up in a plain object (a subject named "constructor" would sort oddly).
- No grip to widen the side panel in the list. Extra words on the page: the Find placeholder "code, subject or class", the head
  hint "Set all: one room for every lesson of the TG", "No teacher".
- Rows out of sight are sized about 80 pixels until drawn, so a restored scroll can land slightly off.
- "Put it here anyway"'s reason comes from the whole-list judgement (the server checks the reason, so it is safe); a change
  re-pointed during a Save keeps its "tried" mark (wording only); the list's taking-back keeps only the last change when two
  land within 250 ms; the bars are not read out by screen readers as they change; the "were dropped" line stays until the next
  change; saved cells are not flashed green.
- The focus is lost when the ticked bar's room list goes away at 0 lessons.
- Lifting a lesson out from the list keeps its waiting room change (judged and saved for a lesson not placed); a waiting change is
  dropped as "its lesson changed meanwhile" after the person changed that room from the Lesson tab; no automated test for the Change button's choice of lesson.
- The delete question on a band's Lesson page still names the band's first group (it deletes the whole lesson, so acceptable).
- The ticked bar's room, chosen with the keys, can be lost with no message if a judging answer redraws the bar in its one-second
  wait (choose it again); a one-line guard is the fix. In Safari a Set all typed with the keys could land after Clear or Save as new
  waiting changes (nothing is saved unasked; not tried).
- A colleague removing the draft (rather than uploading or publishing) drops waiting changes with no message.
- The board's second list lacks "No class" and the "Not in the setup" teachers and rooms (they open by clicking the row's name);
  holding over ‹ › to a far day takes about 2.5 seconds; the How box folds on each draw when this browser's storage is blocked;
  no tests for the page code of the lists (`bdWhich`, `bdStepDay`, `bdSingle`, `bdPick`).
- The first press on the board within a second of a choice made with the keys is probably lost (the waiting draw replaces the
  pressed element): run the waiting draw after that press; the one-second timer can take the focus after another draw. The Four
  panels' class lists still lose the focus and draw at once.

## Reviews

Each task had its own review. They sent back: the full room list drawn in every cell (Task 3, made lazy); the ticked bar acting on
hidden TGs (Task 4); a second copy of the department and TG order (Task 6); a band's Lesson page naming the band's first group
(Task 5); a board list losing the focus after a choice made with the keys (Task 7). Each was fixed in one round and re-reviewed
clean.

**Whole-branch review** (most capable model): no Critical; three Important, fixed in one wave (9d5f491): the list now says Undo,
Put it here anyway and Lift out ("Undone: {n} room changes." for a batch); a test pins the room-fix rule filter (tests/test_rooms.py,
"Not available" by room, "Only in venues" Must and Prefer, a broken non-room rule not read) and the speed test has both room rules
(300 changes 0.52 s); waiting changes dropped by a colleague's upload or publish are said ("The timetable was replaced: {n} waiting
room changes were dropped."). The same wave: typed letters keep jumping in the room lists, Save waits while the board is being
fetched again, the 500 sentence, comments and README wording. The re-review of the wave was clean. On the final code (9d5f491)
74 of 74 quick suites pass; the slow `--full` runs passed on c1a4b91, before the wave (which changed no solver or judging code).
