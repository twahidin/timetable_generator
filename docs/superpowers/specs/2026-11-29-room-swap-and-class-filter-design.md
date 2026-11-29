# Step 8 Rooms list: Level and Class filters, and Venue swap

2026-11-29. Asked for by the timetable committee lead, the day the Rooms list (PR #127) was merged.

## Why

The Rooms list on step 8 shows a department's teaching groups (TGs) with each lesson's room, and changes rooms one lesson, one TG
("Set all") or several ticked TGs at a time; the changes wait, are judged by the server, and are saved together as one Undo.

The lead's words (with a screenshot of the list on department EL, List by Class, heading 1A1, rows 1ELK in B1-1 and 1ELA in B1-3):
"Is there a way to filter the class, drop down list for class and level and also can I have a button to say venue swap besides the
change button so that i can swap one venue for a class to another class or TG to TG or TG to class or Class to TG".

1. Today a class can only be narrowed to by typing it in Find. The lead wants **drop-down lists for Level and Class**.
2. Two rows that meet at the same time cannot trade rooms: the list judges waiting changes one after another, so 1ELK → B1-3 is
   refused while 1ELA is still in B1-3 (the Rooms list notes, call 13: "two lessons at one time cannot swap rooms in one Save").
   The lead wants a **Venue swap** button beside the teacher's **Change** button, for any pair of rows: TG and TG, TG and class
   lesson, class lesson and class lesson.

A "TG" row is a step 5 teaching group (key `G:{code}`, e.g. 1ELK); a "class" row is a whole-class lesson (key `C:{class}:{subject}`,
shown as "1A1 MA"). Both are rows of the Rooms list today (`Rooms.tgs`).

Answers from the lead:
- What a swap trades: **"Same time only"** (asked: only the lessons the two rows have at the same time, or every lesson of each).
- Asked how "every lesson" would be done: a swap, then Set all on each row (see "Every lesson" below). Not built as its own button.
- How the swap saves: **"A: waits with others"** (the swap's changes wait with the other changes and are saved by Save changes, one
  Undo; the list learns to judge waiting changes together).

## Goals

1. **Level** and **Class** drop-downs in the Rooms list's controls that narrow the list with the other filters.
2. A **Venue swap** button on every row: choose a second row, and every lesson the two have at the same time trades rooms.
3. The swap's changes are ordinary waiting changes (blue, judged, Save changes, Drop this change, one Undo with the rest).
4. Waiting changes are **judged together**, so changes that free each other's rooms (a swap, or a rotation of three) are made in one
   Save. This also ends call 13 of the Rooms list notes.

## Non-goals

- No swap of lessons at different times ("every lesson"); a swap then Set all does it (below).
- No swap on the board or in the side panel's Lesson page; no swap of times or teachers.
- No change to what the published timetable shows; no new setup data.

## Anti-goals (a failure even if it works)

- A Save that puts two lessons in one room at one time without "Put it here anyway". Judging together must never let two made
  changes, or a made change and an unchanged lesson, share a room at a time.
- A swap that changes lessons the lead cannot see without saying so: the toast says how many changes it added, and the waiting bar's
  "(n not shown)" counts the ones the filters hide.
- A red reason that is not true of the timetable the Save would leave.

## Constraints

- Committee right only, as every `/api/draft/*` route.
- The page has what it needs in the board payload: `levels` (`[{level, classes}]`, in the setup's order, with a "Not in the
  setup" level last when some class is in no level), and each lesson row's `id`, `group`, `d`, `p`, `n`, `room` (`Rooms.tgs`).
- Server: `draft.rooms(changes, stamp, save)` (`POST /api/draft/rooms`) judges changes with `fixes.judge` and a shared index
  (`fixes._ctx`, whose `busy.reroom(x, was)` moves a row in the index of rooms). It refuses the whole request ("na") for a room not
  on step 1, a missing lesson or group, an old stamp, an empty list or more than 500 changes. The page uses it twice: a dry run
  (`save: false`) after every change to the waiting list, and Save (`save: true`).
- A band lesson is one lesson id with a row per group, so 1ELK and 1ELA of one band are two rows of the same id.
- A combined venue is busy in each of its rooms; the index already handles it.

## Approaches considered (how the swap saves)

- **A. The swap's changes wait with the others; the server judges waiting changes together (chosen by the lead).** Same look and
  Undo as every other change in the list. Needs the server's judging changed (below), which also fixes the old order limit.
- B. The swap saves at once, as the teacher's Change does, with its own Undo. Fewer moving parts on the page, but it does not mix
  with waiting changes: a row with a change waiting would have to be saved or cleared first.
- C. A "swap room with…" list in the side panel's Lesson page, per lesson. Dropped: it trades one lesson, not every shared lesson of
  two rows, and the lead asked for a button beside Change in the list.

## Part 1: Level and Class

```
Department [EL ▾]  Teacher [All teachers ▾]  Level [All levels ▾]  Class [All classes ▾]  Day [All days ▾]  List by (TG)(Class)  Find [ ]  ☐ No room only   64 TGs, 318 lessons
```

- **Level:** "All levels", then each level of `levels` in its order (a "Not in the setup" level as the board shows it).
- **Class:** "All classes", then: with a level chosen, that level's classes; with All levels, every class, grouped by level
  (`<optgroup>` per level).
- A row passes **Level** when one of its classes is in that level, and **Class** when its classes include that class. Both work
  together with Department, Teacher, Day, Find and No room only (a row must pass all).
- **List by Class:** headings only for the chosen class (Class chosen), or for the chosen level's classes (Level chosen). A band's
  TG then appears only under the headings that pass.
- Choosing a Level that does not hold the chosen class puts Class back to All classes. Choosing a class leaves Level as it is.
  (My call.)
- Department is not changed by Level or Class: to see every lesson of a class, choose All departments (said to the lead
  2026-11-29, no objection). Department still starts at the first department.
- A level or class the board no longer has goes back to All (as `rlFit` does for a teacher or day).
- The controls may wrap onto a second line in a narrow window.

## Part 1b: Venue (added later on 2026-11-29)

The lead, during the build: "add one more filter by venues".

- A **Venue** drop-down after Class: "All venues", then the rooms by kind as the board lists them (the payload's `rooms`, the
  "Not in the setup" rooms that only a lesson names included, since lessons sit in them).
- One venue chosen: only the lessons whose room is that venue, or a combined venue made of it (the payload's `room_parts`), and
  only the rows with at least one such lesson. It narrows lessons as Day does, so Set all, the ticked bar and Venue swap change only
  the lessons shown. Example: Venue = Lab 1, Tick all shown, choose Lab 3: every lesson in Lab 1 waits to move to Lab 3.
- The saved room counts, not a waiting one: a lesson waiting to leave the venue stays in the list until it is saved, so the list does
  not jump while changes are made. (My call.)
- It works with every other filter (with No room only it shows nothing, as a lesson with no room is in no venue).
- A venue the board no longer has goes back to All venues.

## Part 2: Venue swap

### Where it sits

On each row, after the teacher's **Change**: a **Venue swap** button (the lead's words). Clicking it opens a line under the row's name:

```
☐ 1ELK   EL G1 · 1A1, 1A2, 1A3, 1A4, 1A5
         Peter [Change] [Venue swap]
         Swap rooms with [Choose a TG or class ▾] [Cancel]
                          ─ EL ─────────────────
                          1ELA · 8 at the same time
                          1ELP · 8 at the same time
                          ─ MA ─────────────────
                          2A1 MA · 1 at the same time
```

One chooser is open at a time; Cancel, Escape, or opening another row's closes it. Choosing a line makes the swap and closes it.

### Who can be chosen

- The **shown lessons** of the clicked row (A) count: the ones the filters show, placed ones only (a lesson not placed has no time).
  With Day = Odd Wed, only A's Odd Wednesday lessons trade (as Set all changes only what is shown).
- Every other row (B) of the whole timetable, **whatever the filters**, that has a placed lesson overlapping in time (same day, a
  shared period) with one of A's shown lessons, and where at least one lesson would change room (below). Rows that would change
  nothing are not listed.
- Each line: B's name and "· {k} at the same time" (k: how many of A's shown lessons overlap B's lessons).
- Grouped by department (`<optgroup>`): A's department first, then the rest in department order; inside a group, most shared
  first, then the board's TG order. (My call.)
- None: the chooser says "No other TG or class has a lesson at the same time." in place of the list.

### What the swap does

The rooms traded are the rooms the cells show: a lesson with a change waiting counts with its waiting room. (My call: what you see
is what trades.)

- Each of A's shown placed lessons `a`: the lessons of B overlapping it. If they all show one room `r` (No room counts as a room)
  and `r` is not `a`'s room, `a` waits to take `r`.
- Each lesson `b` of B that overlaps one of A's shown lessons: those of A's shown lessons overlapping it. If they all show one room
  `r'` and `r'` is not `b`'s room, `b` waits to take `r'`.
- **Lessons are traded by overlap groups** (my call, after the builder check): A's shown lessons and B's lessons that overlap,
  joined through each other (a double and the two singles it overlaps are one group). A group where each side shows one room
  trades as above. A group where either side shows two or more rooms (a double against two singles in two rooms) is left as it
  is, every lesson of it on both sides, so the swap never adds a change certain to be red. The toast says how many lessons were
  left and why.
- The new entries replace any earlier waiting change of the same lesson (as Set all does). A lesson set back to its saved room
  leaves the waiting list (as today).
- No room on one side: the other side waits to have No room there.
- Partial overlap (a double at periods 1–2 against a single at 2): the whole lesson trades; a third lesson holding the room at the
  period they do not share makes that change red, as any change.
- The toast: "1ELK ↔ 1ELA: 16 room changes waiting. Save changes to keep them." (plus "· 2 left: 1ELA has two rooms then." when
  some were left). Nothing is sent but the usual dry run.

### Every lesson

Not a button. A swap trades the shared times; then Set all on each row moves its other lessons into the new room. Where a third
lesson holds that room at one of those times, that cell turns red with its reason, with Drop this change, and after Save, Put it
here anyway, as Set all works today.

## Part 3: judging waiting changes together (server)

`draft.rooms` keeps its request, answer (`made`, `refused` with `i` and `why`, `same`), refusals of the whole request, the 500 limit,
the batch write and the history line. Only the judging changes:

1. Leave out the changes whose lesson already has that room (`same`), as today.
2. **A round:** start from the saved timetable. Every changing row not yet held is taken out of its room (`room` "" in the working
   copy, `busy.reroom`). Each of those changes is judged in the order sent, on the timetable the earlier ones leave, and put in its
   new room when made. Rows "held" stay in their old rooms throughout.
   **Step 6 rules keep today's meaning** (my call, after the builder check): taking a row out of its room is only for the room
   index (who holds a room when). A change's rules are judged as today, "broken anew" against the lesson in its saved room, so a
   lesson that already breaks "Only in venues" in its saved room and moves to another room that also breaks it is made, as today.
   (`fixes.judge` reads the rules' "before" from the timetable it is given; with the row's room emptied it would call every such
   breach new and refuse a swap that today's rules allow. The judging needs the rules' "before" from the saved rooms while the
   index has the row out: a change to `judge`'s inputs or a wrapper.)
3. If the round refused any change, those become held and a new round starts from step 2. When a round refuses none, its made
   changes are the answer's made ones.
4. **Last pass:** each held change is judged again, in the order sent, on the timetable the last round left (made ones in their
   new rooms, held ones in their old). One that passes now is made and put in (freeing its old room for the next). **The pass is
   repeated until it makes nothing more** (my call, after the builder check: once is not enough when a held change is refused for a
   room that a later held change then leaves); the rest are refused with the reason of the final pass's judgement, so every red
   reason is true of the timetable the Save leaves.
5. "na" for any change still refuses the whole request, as today.
6. The rounds and passes are bounded (each adds a held change or makes one); a guard on their count is left to the builder.

So a swap pair, or a rotation of three rooms, is made in one Save; a change refused only because a later one frees its room is made.
The dry run and Save run the same code, so the red cells before Save are the ones Save refuses. "Put it here anyway" still appears
only after a Save (call 6 of the Rooms list notes stands): a forced fix is judged alone on the saved draft.

The Rooms list notes' call 13 ("two lessons at one time cannot swap rooms in one Save") is no longer true; the notes are updated.

## Left to the builder

- Exact look within `static/style.css`; where the chooser line sits in a row.
- The swap's sums as pure functions in `static/rooms.js` (candidates, the changes a swap makes), tested in `tests/rooms.test.js`;
  the Level and Class filters in `Rooms.filter` and `Rooms.byClass`.
- Server tests in `tests/test_rooms.py`: a swap pair made in one Save (dry run and save), a three-room rotation, a swap whose one side
  is held by a third lesson (both refused, reasons true), the last pass making a held one, order of `made`, "na" still refusing the
  whole, a combined venue, a band's two rows.
- Keep the judging fast: time it on the real setup (below); a round count guard if a list can cascade.

## Checks before it is called done

- Every suite, quick and `--full`.
- On the school's real setup and newest draft (counts only, nothing printed by name): for every band, a dry run of swapping two of
  its rows makes every change; re-rooming a whole department in one list: after applying the made ones, no room holds two lessons at
  a time that did not before; the made count is at least the old one-by-one count; time of the largest department and of a
  500-change list.
- A browser check with a real mouse on the made-up secondary sample: Level and Class (both List by), Venue swap TG ↔ TG, TG ↔ class,
  class ↔ class, a swap with Day chosen, a swap where one side is refused, Save, Undo, Drop this change on one side.
