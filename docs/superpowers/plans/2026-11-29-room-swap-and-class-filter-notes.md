# Step 8 Rooms list: Level, Class and Venue filters, and Venue swap — notes

Built 2026-11-29 to 30 on branch `room-swap` (from main 03d9f67), subagent-driven: five tasks each built and reviewed, a
whole-branch review on the most capable model, one fix wave, one re-review. Design:
`docs/superpowers/specs/2026-11-29-room-swap-and-class-filter-design.md`; plan beside this file.

## What the lead gets

- **Level, Class and Venue** drop-downs in the Rooms list, after Teacher. They narrow the list with Department, Teacher, Day,
  Find and No room only. Venue narrows to the lessons in that venue (a combined venue's lessons show under each of its rooms).
- **Venue swap** beside each row's Change: a list "Swap rooms with" of the TGs and classes that have a lesson at the same time
  ("1ELA · 8 at the same time"), the row's own department first. Choosing one trades the rooms of every lesson the two share in
  time; the changes wait in blue with the others and are saved with Save changes (one Undo).
- **Waiting changes are judged together.** A swap, or three rooms rotating, is made in one Save. A change is no longer refused
  only because a later change in the list frees its room (the Rooms list notes' call 13 is gone).

## Calls for the lead (made while designing and building; each can be changed)

1. Level and Class leave Department alone: to see every lesson of a class, choose All departments.
2. A swap follows the filters for the clicked row only (with Day = Odd Wed, only Odd Wednesday's lessons trade). The other row's
   lessons at those times trade even if the filters hide them; the waiting bar counts them as "not shown".
3. The swap list holds rows of every department, the row's own first, then the most shared first.
4. The rooms that trade are the rooms the cells show, a waiting (blue) room included.
5. No room on one side: the other side waits to have No room there.
6. A double against two singles in two different rooms (two rooms on one side at one time) is left as it is, both sides; the
   message says how many lessons were left and why.
7. A swap never moves a lesson into a room that is not on step 1: those lessons are left and the message names the room.
8. The Venue filter goes by the saved room, so a lesson waiting to leave the venue stays in the list until it is saved.
9. A choice made with keys on the swap list waits until the keys stop for a second (or the list is left), as Set all does.
10. After the swap list closes, the cursor goes back to the Venue swap button of the copy of the row that was used.
11. When some changes of a list are refused, Save keeps trying the rest until nothing more can be made, and every red reason is
    true of the timetable the Save leaves.

## Known limits

- **A refused swap names the room, not the rule.** When a step 6 rule refuses one side of a swap, that side stays in its room,
  so both cells say "{room} is in use then.". On the school's real setup 36 of the 261 two-group band swaps are refused this way
  (24 of them involve a combined venue); all are true refusals by "Only in venues" rules, none names the rule.
- Two Must room rules on one band lesson: the red reason can name the other of two true breaches, so the first "Put it here
  anyway" is refused and the cell judged again; the second click works. (Needs two room rules on one band lesson; none on the
  real setup.)
- Leaving the swap list within a second of a key-made choice (Tab, or a click elsewhere in the list) makes the swap; the message
  says it, and Undo or Drop this change take it back.
- A long chain of changes that frees its rooms only in Save's last passes is judged one link per pass (slow only for very long
  chains; on the real setup every department settles in two rounds).
- `tests/test_rooms.py`'s timing bound (3.0 s on a cascading list; 1.46 s measured) can fail on a busy computer: run it alone.
- In the test browser the tab stopped twice on a click on the swap list (once in the fix wave, once in the controller's check);
  four more tries did not repeat it and the page logged no error. Not seen as a page fault.

## On the school's real setup (newest setup and timetable, scratch copy, counts only, deleted afterwards)

1014 lessons, 1994 lesson rows, 0 rooms not on step 1.
- Two-group band swaps: 283 pairs, 22 already in one room, 261 tried, 225 made, 36 refused by rules (see above).
- Every department's rooms rotated (each TG to the next TG's main room, up to 500 changes a department): made 355 with the old
  judging, 529 now; more or as many in every department; every department settles in 2 rounds; the largest 0.40 s at a load
  average of 7 (was 5.47 s before the fix wave, 0.19 s with the old one-by-one judging); 500 random changes 0.30 s. After saving
  every rotation: no room holds two lessons at once (0 before, 0 after). Counted again on the final code 86a6b6d.

## Checks on the final code

Every suite passes on 86a6b6d: 75 quick suites (Python and node, `test_rooms` 30, `rooms.test.js` 27), `node --check
static/app.js`, and the slow runs `test_typed --full` 34, `test_helper --full` 22, `test_fixes --full` 77, `smoke --full` 104.
Reviewers' fuzzing: 200 random lists (578 made), 150 with a combined venue, 120 of chains and cycles: no Save double-booked, no
red reason differed from the single judgement a forced fix is checked against.

## Not tried in a browser

Phone width; the Down key on a closed list on Windows (pinned by the key wait, checked with typed keys on a Mac); a room not on
step 1 (the made-up school has none; node tests cover it); "Put it here anyway" after a swap's refused side.
