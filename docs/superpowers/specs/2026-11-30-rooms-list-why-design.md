# Step 8 Rooms list: say why a room is refused, and let the person decide (design)

Date: 2026-11-30. Asked by the timetable committee lead after "B2-5 is in use then." blocked 2R3's Character Education at
Odd Mon 15–17 while the Venue = B2-5 list showed nothing then. The cause was 2R2's PE in the Hall, whose wet-weather room
is B2-5 (2R2's home room). The lead: "I need to be able to know why instead of just blocking", then chose **B**.

## Intent

When the Rooms list refuses a room change, the red box says what is in the way and what happens if the person goes ahead,
and offers **Put it here anyway** at once. The lead decides on the spot instead of being blocked by a sentence that does not
say why.

## What exists today (main 7a0145a)

- `draft.rooms` / `_rooms_judge` judge the waiting list together and return `refused: [dict(i, why)]`. `why` is the judge's
  sentence. For a room in use it is always `"{room} is in use then."` (`fixes.Busy._why`), whatever the cause: a lesson in
  the room, a lesson whose wet-weather room it is, a combined venue sharing a single room, another waiting change moving
  into it, or a row that stays because its own change is refused (a Venue swap whose other side a step 6 rule refuses).
- A forced fix (`draft.fix` with `force` and `why`) is accepted only when `why` equals the judgement on the saved draft
  alone. `why` must therefore stay exactly as it is.
- **Put it here anyway** shows only after a Save (`L.judged.tried`), because a red reason before Save can come from another
  waiting change (ruling 6 of the Rooms list notes).
- The Venue filter (`Rooms.filter`) lists lessons whose room is the venue or a combined venue made of it. It never shows
  wet-weather uses. The board payload's rows carry no wet-weather room.
- The board's Lesson tab names the holder (`draft.lesson` rooms' `holding`) and asks "B2-5 holds {what} then.", which
  is wrong for a wet-weather room.

## Approaches

- **A. Reason only**: the box names the cause; Put it here anyway still waits for a Save. Safer, keeps the extra step.
- **B. Reason, the consequence, and Put it here anyway at once** (chosen by the lead). The forced fix stays one lesson at a
  time and the server still checks the reason, so it stays safe; a reason that came from the whole list and differs from
  the lesson judged alone is refused on the first click, the cell is judged again alone, and the second click works (as
  today after a Save).

## The design (B)

### Server

1. **`said` and `then` beside `why`.** Each refused Rooms list change returns `dict(i, why, said, then)`. `why` is
   unchanged. For a room-in-use refusal (`why == f"{room} is in use then."`, room the change's room), `said` names the
   first lesson in the way on the timetable the Save would leave (the final pass's index: changes made put in, held rows
   in their own rooms), and `then` says what happens if it goes there anyway. For any other refusal (a step 6 rule),
   `said = why` and `then = ""`.
2. **The sentences** (W is `fixes.what(row)`, e.g. "Physical Education for 2R2" or "group 2EMA"):
   - a lesson in the room: `"{room} holds {W} then."`
   - through a combined venue V containing the chosen room: `"{room} is part of {V}, which holds {W} then."`; the chosen
     room is a combined venue taking single room S that holds W: `"{room} takes in {S}, which holds {W} then."`; both
     combined, sharing S: `"{room} and {V} share {S}, and {V} holds {W} then."`
   - a lesson whose wet-weather room it is: `"{room} is the wet-weather room of {W} then (on a dry day it is in {Y})."`,
     Y the holder's room; the bracket left out when it has none. A wet-weather room met through a combined venue uses the
     same "is part of / takes in / share" opening with "the wet-weather room of".
   - the holder is there by a change made in this list: the sentence ends `", moved there by a change waiting in this list."`
     instead of `"."`; the holder stays because its own change in this list is refused: it ends
     `", and its own change in this list is refused."`
   - more lessons in the way (other lesson ids, in the room or wet-weather): a second sentence `"1 more lesson uses it
     then."` / `"{k} more lessons use it then."`
   - a room that takes more than one lesson at once (`room_cap` > 1), full: `"{room} already holds {k} lessons then, the
     most it takes at once."`
   - `then`: in the room or staying: `"If it goes here anyway, both are in {room} then."` (a room for k: `"If it goes here
     anyway, {room} holds one more than it takes then."`); wet-weather: `"If it goes here anyway, on a wet day both are in
     {room}."`; moved there by a waiting change: `"If it goes here anyway, it is saved now and that waiting change cannot go
     there."`
   - another row of the same lesson in the room (a band's other group; found on the real setup: 639 of 1394 refusals in a
     rotation of every department): `"{room} holds {W} of this same lesson then."`, `then = "If it goes here anyway, both groups
     are in {room} then."` (added 2026-11-30 after the real-setup check).
   - No lesson found in the way at all: `said = why`, `then = ""`.
3. **The Lesson tab** (`draft.lesson` rooms): a room in use also gets `said` (the same sentence, this lesson set aside, no
   waiting list); `holding` stays as it is for the option label.
4. **The board payload**: each card row gets `rain`, the list of its wet-weather rooms (`_split_list`, "TBC" left out).

### Page

5. **The red box** shows `said` then `then` (falls back to `why`), with **Put it here anyway** and **Drop this change**
   at once, before any Save. The forced fix still sends `why`. A first click refused (the reason alone differs) says the
   server's sentence and judges the cell again alone, as today.
6. **The Lesson tab's question** for a room in use uses `said` when present.
7. **Venue filter**: when a venue is chosen and lessons have it as their wet-weather room (directly or through a combined
   venue sharing a single room) on the shown day(s), the list ends with a greyed, read-only block:
   `On a wet day B2-5 is also the wet-weather room of:` and a line each: `Odd Mon 15–17 · {TG name} · {classes} (in {room})`.
   No room list, tick box, Set all or Venue swap there. (My call: the block follows the Day filter only, since it is about
   the venue; the department, teacher, level, class and Find filters do not hide it.)

## Goals, non-goals, anti-goals

- Goal: every refusal in the Rooms list says what is in the way, in the school's own words, and the person can go ahead.
- Non-goals: changing a lesson's wet-weather room on step 8; changing what the judge refuses; changing the Set all /
  ticked bar (a room for many lessons is still never forced).
- Anti-goals: a forced change that the server did not check against its own reason; a wet-weather line that can be swapped,
  ticked or re-roomed as if it were a lesson in the venue.

## Left to the builder

Where the sentence function lives (fixes.py beside `Busy`), how the page stores `said`/`then` beside `why`, the block's
look (greyed like the list's muted text), and tests with made-up names only.
