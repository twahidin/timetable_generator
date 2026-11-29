# Step 8: a Rooms list, and drop-downs for the board

2026-11-29. Asked for by the timetable committee lead.

## Why

On step 8 the lead edits the uploaded timetable. Today a room is changed one lesson at a time: click the lesson on the
board, then pick a room in the Lesson page on the right. The only shortcut is the "all this group's lessons" tick box, and
it refuses the whole change if the room is taken at any one of them. There is no way to see one department's lessons
together, so re-rooming a department means hunting through the board day by day.

The lead's words: the step 8 controls are "a bit clunky, it should be more filter, like drop down with a list of classes,
teachers, TGs", and they want "one where I can filter the department and see all the venues at once by TGs or Classes" and
"make changes to the venues/teachers at one go instead of clicking it one by one". Asked what they would use it for, the
answer was: **"Change all the room allocations for specific TGs."** Asked whether a TG's rooms change as one room for all
its lessons or lesson by lesson: **"Both."** Asked how to build it: **"A: a Rooms list"**. Asked whether the board's drop-downs and a teacher and day filter in the
Rooms list come in the same piece of work: **"Yes, both together"**.

## Goals

1. A **Rooms list** on step 8: pick a department and see every teaching group (TG) of it with each of its lessons and the
   room of each, listed by TG or by class.
2. Change rooms there **for one lesson, for a whole TG ("Set all"), or for several ticked TGs at once**, and save them as
   one change (one Undo takes them all back).
3. A taken room does not stop the rest: the free changes are made, the taken ones are listed with their reason and a
   "Put it here anyway".
4. The board's controls become **drop-downs** (what to show, which one, which day) in place of the rows of buttons, with
   TGs as a new thing to show. Built in the same piece of work, after the Rooms list (the lead, asked whether to build both
   together: **"Yes, both together"**).

## Non-goals

- No change of lesson times in the Rooms list (that stays on the board).
- No new setup data: departments come from step 2's subjects, rooms from step 1's venues.
- No change to what the published timetable shows.
- No bulk change of teachers (see "Teachers in the Rooms list" below: one TG at a time, as the Lesson page does today).

## Anti-goals (a failure even if it works)

- A bulk change that silently drops lessons it could not move. Every lesson not changed is said, with why.
- A bulk change that silently forces a clash. Forcing stays one lesson at a time, after a click on "Put it here anyway".
- The board, Changes, Undo, warnings and counters disagreeing with the Rooms list after a save. Both read the same draft.

## Constraints

- Step 8 is for the `committee` right only (every `/api/draft/*` route has `@need("committee")`); the Rooms list is too.
- The board payload (`draft.board()`, `GET /api/draft/board`) already carries what the list needs: every card with its
  rows (`group`, `subject`, `teachers`, `room`, `key`), `subjects` with each subject's department (`[short, colour, dept]`),
  `rooms` grouped by kind (`_room_groups`), `levels` with their classes, `days`, `times`, and `unplaced` cards.
- A TG is a step 5 row key: `G:{code}` for a teaching group, `C:{class}:{subject}` for a whole-class lesson
  (`fixes._key`, `Board.keyName`). Both appear in the list; the second is shown as "{class} {subject short}".
- Room fixes exist: `{kind: "room", id, group, room}` through `draft.fix` (judged, may be forced with `why`), and
  `draft._room_all` (all lessons of a key, never forced, all or nothing). `draft.fix_many` takes only one or two fixes.
- Fixes saved together carry one `batch` id; Undo takes a batch back at once, and Changes shows it as one entry.
- A combined venue is busy in each of its rooms (`Busy.rooms`); judging already handles it.
- The draft has a `stamp`; a request made on an older draft is refused with `MOVED`.

## Approaches considered

- **A. A Rooms list beside the board on step 8 (chosen by the lead).** A switch above the board: Board / Rooms list. The list
  is built in the page from the board payload; the server gains one route that judges many room changes in order and
  saves the free ones as one batch. Shares the draft, Changes, Undo and the side panel with the board.
- B. Put rooms into the setup (step 5/6) and re-fit. Dropped: a re-fit can move lessons the lead did not touch, and it changes
  far more than rooms.
- C. Tick lessons on the board (Shift-click) and pick one room. Dropped: quicker to build but still hunts day by day and
  never shows one department's lessons together, which is the problem asked about.

## Stage 1: the Rooms list

### Where it sits

Above the board, at the left of the title line: a two-way switch **Board | Rooms list**. Rooms list replaces the board and
its controls (Rows, days, Four panels, Find a subject, the "How to change" box) with the list's own controls. The counters
row stays (a click on "No room 51" while the list shows sets the "No room only" tick, below). The side panel stays, with
Not placed, Warnings and Changes; Lesson and Ask appear only on the board. Full screen works in both. The choice is kept
while step 8 is open, as the side panel's tab is.

### Controls

```
Department [Science ▾]  Teacher [All teachers ▾]  Day [All days ▾]  List by (•) TG ( ) Class  Find [chem]  ☐ No room only   12 TGs, 58 lessons
```

- **Department:** "All departments", then each department of step 2's subjects in the setup's order, then "No department"
  when a subject has none. Defaults to the first department (not All: All on the real setup is hundreds of rows).
- **Teacher:** "All teachers", then the teachers by department as the board's `teachers` lists them. One teacher: only
  the TGs whose lesson rows name that teacher. It works with Department (choose "All departments" to see every TG of a
  teacher).
- **Day:** "All days", then the cycle's days as the board labels them. One day: only lessons on that day, and only TGs
  with a lesson on it; a lesson not placed is hidden while a day is chosen.
- **List by:** TG (one row a TG, in department then code order) or Class (a heading a class, by level as on the board, and
  under it a row for each TG that class takes in the chosen department; a band's TG appears under each of its classes and
  is the same row: a change in one shows in both).
- **Find:** narrows to TGs whose code, subject or class contains the typed text.
- **No room only:** only TGs with at least one lesson with no room, and in them only those lessons.
- **What you see is what changes:** Set all and the ticked bar change only the lessons the filters show (with Day = Odd Wed,
  Set all changes the TG's Odd Wednesday lessons only; with No room only, only its lessons with no room). The ticked bar
  says how many lessons that is. (My call: the lead sees exactly what a change touches.)
- At the right, how many TGs and lessons are shown.

### A row

```
☐ 3C1-CHEM  Chemistry · Tan, Lim   Mon 1–2 [Lab 2 ▾]  Wed 4 [Rm 3-05 ▾]  Fri 3 [Lab 2 ▾]          Set all [Choose ▾]
```

- The tick box, the TG's name, its subject short and its teachers' short names.
- One cell a lesson of that TG in cycle order (day label as the board's day tabs write it, then the period or periods),
  each with its room as a drop-down. A lesson not placed comes last, written "Not placed". A lesson with no room says
  "No room" in the amber of the "No room" counter.
- The drop-down lists "No room", then the setup's rooms by kind in the setup's order (as `rooms` in the payload). A room
  only a lesson names (not on step 1) is not offered, because `fixes._room` refuses it for every room fix; a lesson that is in
  such a room shows it as its current choice, and choosing it again changes nothing. (My call, after the builder check.)
  It does not say free or busy (that is judged when a change is chosen, below).
- **Set all:** the same drop-down; choosing a room sets every lesson of the row to it.
- Rows wrap their cells onto more lines when a TG has many lessons; no sideways scrolling inside a row.

### Ticked TGs

When at least one row is ticked, a bar is pinned at the bottom of the list:
`2 TGs ticked, 6 lessons → [Choose a room ▾]  Untick all`. Choosing a room sets every lesson of every ticked TG to it,
just as Set all does for one row. A "Tick all shown" box sits in the list's head.

### Changes wait, then are saved together

A chosen room does not save at once. The cell turns blue ("waiting") and shows the new room with the old one struck
through. A bar at the top of the list says `7 changes waiting  [Save changes]  [Clear]`. Each time the waiting list
changes, the page asks the server to judge it (nothing saved) and the cells it would refuse turn red at once with the
reason under them (e.g. "Lab 3 holds 3C2-CHEM then.") and a **Drop this change** button. Saving makes the free ones as one
batch; the red ones stay in the list as waiting, red, judged again on the saved draft, and only now each also has
**Put it here anyway**. (My call, after the builder check: before a Save, a red reason can come from another waiting change
that is not saved yet, and a forced fix is accepted only when its `why` is the judgement on the saved draft.)

"Put it here anyway" saves that one lesson forced, exactly as the Lesson page's "Yes, use it" does today (`draft.fix` with
`force` and the `why` the page showed). A waiting change that sets a lesson to the room it already has is not kept.
Waiting changes stay while the filters change and while the Board is shown (the bar says how many are not shown).
Leaving step 8 with changes waiting asks first: "7 room changes are not saved. Leave step 8 and drop them?" (My call while
planning: the page's questions are two-way, and nothing is lost by changing a filter.)

### The server: one new route

`POST /api/draft/rooms` (committee), body `{changes: [{id, group, room}], stamp, save: bool}`.

- Each change is made whole (`_whole`, kind room); every lesson and group must exist; a room not on the setup's list is
  refused as `fixes._room` refuses it today ("na": the whole request is refused with its sentence). The page never sends
  one (see the drop-down above).
- Changes are judged in the order sent, each on the timetable the earlier ones leave (so two changes into one room at one
  time: the second is refused). A change whose lesson already has that room is dropped quietly.
- Answer: `{made: [indexes], refused: [{i, why}], ...info()}`. With `save` false nothing is written. With `save` true the
  made ones are written as one batch (one `batch` id, one history line "{n} room changes: …" as `/api/draft/fixes` writes)
  and the refused ones are not written. None made: nothing written, still 200 with the refused list.
- Judged and written under `draft._lock`, with the `stamp` check, as `fix_many`.
- A limit of 500 changes a request (the real setup's whole timetable is well under it; a larger request is refused with a
  sentence).

### Teachers in the Rooms list

Each row also shows its teachers with a small "Change" button. It opens the Lesson tab in the side panel, inside the Rooms
list (the one case where Lesson shows there), for the TG's first placed lesson in cycle order, or its first lesson not placed
when none is placed; the Lesson page's teacher list already changes every lesson of the TG. It is not a waiting change: it
saves at once as today, and the waiting changes stay. No bulk teacher change. (My call: the lead's answer narrowed the job to rooms; the teachers button costs little and keeps the
first ask in reach.)

## Stage 2: drop-downs for the board

Built in the same branch, after the Rooms list's tasks, so the Rooms list can be tried while the board's controls change.
It changes the whole board's controls and adds a fourth kind of row the drag code must learn, so its tasks get the board's
existing tests run after each one.

The two button rows above the board become one line:

```
Viewing mode [Single ▾]  Show [Classes ▾]  [All classes ▾]  Day [‹] [Odd Mon ▾] [›]   Find a subject [All subjects ▾]
```

- **Viewing mode:** Single or Four panels (the lead, 2026-11-29: "Under Viewing Mode you can drop down to single or four
  panes"). It replaces the Four panels button. Four panels is today's view (three classes, both weeks each, the side panel
  fourth; each panel chooses its class as today); while it shows, Show, the second list and Day are hidden.

- **Show:** Classes, Teachers, Rooms, Teaching groups.
- **Which:** "All …" first (the day view, as today), then every class by level, teacher by department, room by kind, or TG by
  department, as groups in the list. Choosing a name shows its whole cycle (as clicking a name at the left does today,
  which still works).
- **Day:** a drop-down of the cycle's days with ‹ and › to step; shown only for "All …".
- **Teaching groups** is new: "All teaching groups" on a day is one row a TG, grouped and foldable by department as teacher
  rows are; one TG shows its whole cycle with only that TG's lessons. Lessons move on TG rows as on class rows.
- The counters row stays. The "How to change the timetable" box is folded by default (its Show button stays).
- Native `<select>` lists with groups (typing a few letters jumps in a list; they work on a phone and with a keyboard).

## Left to the builder

- Exact styles, sizes and colours, within the page's look (`static/style.css`).
- Where the list's code lives (a new `static/rooms.js` like `board.js`, pure functions tested with node, is expected).
- Test cases: server route (order, refused, batch, stamp, limit, na, a combined venue), list sums in node, smoke.
- The mock-up of stage 1 on a made-up school is beside this document: `step8-rooms-list-mockup.html`, with
  `rooms-list-1-waiting.jpg` (two TGs ticked and given Lab 3: five waiting, two red), `rooms-list-2-after-save.jpg`
  (five saved as one change, two left red with Put it here anyway), `rooms-list-3-teacher-filter.jpg` (one teacher, all
  departments), `rooms-list-4-board-dropdowns.jpg` (the board's new controls, Single) and `rooms-list-5-four-panels.png`
  (Viewing mode Four panels). The 1 and 2 pictures predate the Teacher and Day lists.

## Checks before it is called done

- Every suite, quick and `--full`; the whole-branch review on the school's real setup and draft (counts only: every
  lesson of every TG appears once in the list; a dry run of re-rooming a whole department gives the same made/refused
  counts as judging each change one by one in that order).
- A browser check with a real mouse on the made-up secondary sample: Set all, tick two TGs, a refused change, Put it here
  anyway, Save, Undo, leave with changes waiting.
