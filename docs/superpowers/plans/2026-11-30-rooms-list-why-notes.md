# Rooms list: say why, and change wet-weather rooms by hand (notes)

Branch `room-why` from main 7a0145a. Designs: `docs/superpowers/specs/2026-11-30-rooms-list-why-design.md` and
`docs/superpowers/specs/2026-11-30-wet-weather-room-design.md`; plan: `2026-11-30-rooms-list-why.md` (tasks 1–6).

## What the lead asked (2026-11-30)

- Screenshot of step 8's Rooms list: 2R3 Character Education 2 at Odd Mon 15–17 set to B2-5, red "B2-5 is in use then.", while
  Venue = B2-5 showed nothing then. "trying to swap B2-5 to odd Monday why cannot?" Cause: B2-5 is 2R2's home room and the
  wet-weather room of 2R2's PE in the Hall then.
- "I need to be able to know why instead of just blocking" → chose **B** (the reason, what happens, Put it here anyway at once).
- "Is there a way to change the wet weather venue so that a swap can take place", "I do not want to re edit the file I just do
  manual swapping", then after a mock-up (`mockups/wet-weather-choice-mockup.html`): "Build all 4".

## What was built

1. The Rooms list's red box names what is in the way (a lesson in the room; another class's wet-weather room; a combined venue
   sharing a room; another group of the same lesson; a change waiting in the list; a row whose own change is refused; a room
   for more than one that is full, with what is in it) and what happens if it goes there anyway. `why` is unchanged, so the
   server still checks every forced change. Put it here anyway and Drop this change show at once, before any Save.
2. The board's Lesson tab asks with the same sentence.
3. Venue filter: a greyed, read-only block lists the lessons that have the venue as their wet-weather room (Day filter only).
4. A new kind of step 8 change, `rain` (a lesson row's wet-weather rooms), checked, saved, undone, forced and written in the
   history like a room change, and judged together with room changes in the Rooms list (one Save, one Undo).
5. Rooms list: a Wet weather list under the room of every lesson that has (or had, in the uploaded file) a wet-weather room.
6. The red box's way out: "Give {classes} another wet-weather room", with the rooms free then.
7. Venue swap: "{TG} · its wet-weather room" trades the shown lessons' room with that lesson's wet-weather room.
8. Lesson tab: a Wet-weather room list (Free then / In use then / No wet-weather room).
9. The judge is stricter where it was wrong before: a band's other group in a combined venue counts on each of its rooms, and
   a group cannot be put in its own band's other group's wet-weather room (both were saved as double uses before).
10. Step 8's check gains "Wet-weather room used twice: …" (two classes' wet-weather rooms in one room at once).
11. History, Save toast, dropped toast and the leave question count room changes and wet-weather room changes apart.
12. README updated.

## Calls I made (the lead may want to check these)

- "Go ahead with B" taken as approval to build; built subagent-driven as every earlier piece.
- The Rooms list's Wet weather lists are not split "Free then / In use then" (speed on a big school); the check after a choice
  says when the room is in use. The red box's way out and the Lesson tab are split as in the mock-up.
- The red box's way out lists only rooms free then (plus "No wet-weather room"); when none is free it says "No room is free for
  it then."
- "No wet-weather room" on one class of a several-class lesson drops that entry (the saved value has no per-class slots).
- A lesson whose wet-weather room was set to none on step 8 keeps its Wet weather list (so it can have one again); a lesson that
  never had one in the uploaded file gets none (no wet-weather room is given to lessons the generator gave none).
- The full-room sentence gives the room's limit ("already holds 2 lessons then (A and B), the most it takes at once").
- A wet-weather change refused for the lesson's own room or a room given twice shows the bare reason (no "if it goes here
  anyway" line, since no other lesson is involved).
- A wet-weather change is refused against every waiting room change of its own row (so the order the changes were made in does
  not matter).
- The old words "Rain room in use: … is the home room of a class at PE …" are kept, although a wet-weather room may now be
  another room: step 8 keys each warning by its text, so new words would reopen warnings the committee already answered.
- No skill version bump: the skill's copy of the check gains one warning line only.

## Known limits

- **Banded PE** (PE taught as a band, each group row listing all the band's classes): the new "Wet-weather room used twice"
  line fires falsely, and most wet-weather changes on such a lesson are refused (each group row counts the other's wet-weather
  rooms). The committee's setup has no banded PE (0 of 32 PE-venue rows in a block). Fix later by counting distinct
  (lesson, class) uses.
- A forced change is checked by its sentence only: every room-in-use cause gives the same sentence, so in a rare list (the
  red box names a wet-weather use while, alone, a lesson that a waiting change moves away is also in the room) a forced change
  can leave a dry-day double use until that waiting change is saved; dropped, it shows as a critical warning.
- Version compare does not show wet-weather room differences (the README says so).
- On a lesson with several wet-weather rooms (none in the committee's setup): the Lesson tab puts every class's home room
  first; another entry already forced into use makes a choice on a different entry refused with that entry's sentence; the
  red box's way out may put the wrong class's home room first after an entry was dropped.
- The way out may offer a room the holder's own refused waiting room change targets (then refused, with its reason).
- A group code used twice in one lesson can get a wrong "moved there" ending (wording only).
- "At most 500 room changes can wait at once." also counts wet-weather changes (wording).
- A Venue swap with a wet-weather room can offer B its own room when A and B share a room then (the server refuses it: red).

## On the school's real setup (newest setup and timetable, scratch copy, counts only, deleted afterwards)

1016 lessons, 2000 rows, 128 rows with a wet-weather room (all single-entry, 0 TBC).
- The lead's case: refused with "B2-5 is the wet-weather room of Physical Education for 2R2 then (on a dry day it is in Hall).
  If it goes here anyway, on a wet day both are in B2-5."; the way out offers 38 free rooms. 2R3 into B2-5 with 2R2's wet-weather
  room moved to B2-6: made in one list in either order; one Undo puts both back. To B2-7 or B2-4: both refused, each naming
  what holds it.
- Room rotation of every department, saved and undone: 1791 sent, 397 made, 1394 refused, as on main; every "in use" refusal
  names something (639 named nothing before the same-lesson sentence); 0 new double uses after any Save; Undo restored exactly.
- Wet-weather rotations (128 rows, saved and undone): to the next row's room 37 made / 91 refused; to the first free room
  49 / 79; trades with rooms 95 / 159 (of 254); 0 new double uses; every refusal names something.
- The Lesson tab agrees with the judge on 120,802 room pairs and 9,856 wet-weather pairs (main had disagreements).
- Helper 38 suggestions before and after; re-fit unchanged; draft.lesson 42 ms (main 41); board payload +4.7%.

## Checks on the final code

On 54221f4: all 78 quick suites pass (every `tests/test_*.py` and `smoke.py`, every `node tests/*.test.js`, `node --check
static/app.js`); slow runs `test_fixes --full` 77, `smoke --full` 104, `test_typed --full` 34 pass. `test_helper --full`
failed once on a "Swap group …" suggestion (the known flaky solve of the sample, seen on main before) and then passed twice on
this branch and twice on main 7a0145a. On the real setup the draft shows 0 "Wet-weather room used twice" warnings (220
warnings as before). Name check: 0 of 112 staff names and 0 hits of the school's name in the branch's added lines and
commit messages.

Built subagent-driven: six tasks each reviewed (fix rounds on tasks 1 and 5), a whole-branch review on the real setup, one
fix wave (the wet-weather "moved there" sentence; a lesson set to none can have one again; the check line; the two kinds
counted apart; README), its re-review (all addressed; banded PE parked above).

## Not tried in a browser

Phone width; a several-class PE lesson's lists (the sample and the real setup have none); the red box's way out with no free
room (code and node tests only); banded PE.
