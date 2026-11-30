# Step 8: change a lesson's wet-weather room by hand (design)

Date: 2026-11-30. Asked by the timetable committee lead: "Is there a way to change the wet weather venue so that a swap can
take place", "I do not want to re edit the file I just do manual swapping", then, after a mock-up
(`mockups/wet-weather-choice-mockup.html`, four parts), "Build all 4". Builds on
`2026-11-30-rooms-list-why-design.md` (the red box says why; Put it here anyway at once; the Venue filter's wet-weather block).

## Intent

On step 8 the committee can give a PE lesson another wet-weather room (or none), by hand, checked like a room change, and
can trade a lesson's room with another lesson's wet-weather room. The case that started it: 2R3 wants B2-5 at Odd Mon
15–17, B2-5 is 2R2's wet-weather room then (2R2 is in the Hall); the lead wants 2R3 in B2-5 and 2R2's wet weather moved.

## What exists (main 7a0145a)

- A row's wet-weather rooms are `x["rain"]`, a string: one room per class of the row in class order, joined ", "
  ("TBC" when the generator could not keep the home room free; "" for none). The generator sets it from the step 6 setting
  "PE goes to the home room in rain" (`ttgen/solver.rain_rooms`); step 8 reads it from the uploaded file and cannot change it.
- `fixes.Busy` indexes wet-weather uses as `at["h", single room, d, q]`; a lesson put in a room that is someone's
  wet-weather room then is refused ("{room} is in use then.").
- Step 8 changes are fixes (`draft.FIELDS`), saved to meta.json with a text, undone by batch, forced only with the
  judgement's own `why` (`draft.fix`). The Rooms list judges its waiting room changes together (`draft._rooms_judge`).

## Approaches

- **A. A new kind of change, `rain`, judged together with room changes in the Rooms list** (chosen): one Save and one
  Undo for "2R3 into B2-5 and 2R2's wet weather to B2-6"; the existing rounds (rows with waiting changes taken out of
  the index first) make swaps and chains work in either order.
- B. Save wet-weather changes on their own, at once: simpler, but the 2R3/2R2 trade needs two saves in the right order,
  and a swap that needs both at once (each frees the other's room) could not be made. Rejected.
- C. Edit the uploaded file: the lead does not want to.

## The design

### The change

1. **`rain` fix**: `dict(kind="rain", id, group, rain=[room, ...])`, the row's whole new list of wet-weather rooms in
   class order (`[]`: none). Each entry must be a room on step 1 (else refused for the whole request, as a room not on
   step 1 is: "{room} is not on the setup's list of rooms."). Stored joined ", ". Text for history and Undo:
   `"{what} on {when}: wet-weather room {new or 'none'}, not {old or 'none'}."` (old/new joined ", ").
2. **Checked**: each new entry, in each of its single rooms over the lesson's periods, must have no other lesson in it,
   no other lesson's wet-weather use, not be the lesson's own room, and not appear twice in the list. Refused with
   `why = "{entry} is in use then."` (so the page's forcing rule holds), `said` from `fixes.room_said` (the lesson set
   aside), and `then = "If it goes here anyway, on a wet day both are in {entry}."`. No step 6 rule reads wet-weather
   rooms: none is judged. A change to none is always allowed. It can be forced (`FORCED` gains "rain").
3. **Judged together in the Rooms list**: `/api/draft/rooms` changes may be room changes `dict(id, group, room)` or
   wet-weather changes `dict(id, group, rain=[...])`. A row with a waiting wet-weather change leaves the wet-weather index
   at the start of a round (as a row with a waiting room change leaves the room index) and is put back with its new
   list when made; held changes, chains and the last passes work for both kinds; a row may have one of each waiting.
   `same` for a list equal to the row's own.

### The four places (the mock-up's parts)

4. **Rooms list, a second list** (part 1): a lesson whose row has wet-weather rooms (rain not empty, "TBC" included) shows,
   under its room list, one "Wet weather" list per entry: "No wet-weather room", the class's home room first, then every
   room by kind (as the room lists). A choice waits (blue), is judged with the others (red with its reason, Put it here
   anyway, Drop this change), and is saved with Save changes. A waiting change to none shows a muted line:
   "On a wet day {classes} would have no room to go to." (My call: the Rooms list's lists are not split into "Free then /
   In use then", unlike the mock-up's note: working that out for every cell would slow the list; the check after a choice
   says when the room is in use, and the red box's and the Lesson tab's lists are split.)
5. **The red box's way out** (part 2): when the lesson named in the way is there as a wet-weather use, the refusal also
   carries that row (`wet`: its id, group, list, which entry, and the rooms free for that entry then, the class's home room
   first). The box shows "Give {classes} another wet-weather room" with those free rooms and "No wet-weather room"; a choice
   adds that row's wet-weather change to the waiting list (both then judged together; one Save, one Undo).
6. **Venue swap** (part 3): the chooser also lists, after the rows it lists today, "{TG} · its wet-weather room" for each TG
   with lessons at the same time as the shown ones whose rows have exactly one wet-weather room each, one per group of
   lessons that meet; choosing it makes the shown lessons' room that row's wet-weather room and that wet-weather room the
   shown lessons' room (both waiting). When the shown lessons have no room, that row's change is to none and the muted line
   of (4) shows.
7. **The Lesson tab** (part 4): under Room, a "Wet-weather room" list per entry for a row that has wet-weather rooms:
   "No wet-weather room", then "Free then" (the class's home room first) and "In use then" (with what holds each, from
   `draft.lesson`). A free choice saves at once; one in use asks with its `said` ("Use it anyway?" / "Yes, use it"), then
   saves forced.

## Goals, non-goals, anti-goals

- Goal: every wet-weather room on step 8 can be changed and traded by hand, checked, saved and undone like a room.
- Non-goals: giving a wet-weather room to a lesson that has none (a lesson with no rain list); changing the step 6
  setting; the published pages (they already show a lesson's wet-weather room from the draft).
- Anti-goals: two uses of one room on a wet day without the person agreeing to it; a wet-weather change the Undo does
  not take back.
