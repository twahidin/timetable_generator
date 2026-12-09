# Special timetables, stage 1: build notes

Branch `special-timetable`, from main 91b2599. Spec: `docs/superpowers/specs/2026-12-08-special-timetable-design.md`
(approved by the lead on 8 December 2026). Mockup: `2026-12-08-special-timetable-mockup.html`. Plan:
`2026-12-08-special-timetable-stage-1.md`.

It was built subagent-driven from 8 to 9 December 2026, the lead's choice:
- a builder and a reviewer for each of the 12 tasks, with fix rounds where reviews asked;
- the controller ran every Python and node suite itself after each task;
- a whole-branch review on the most capable model, then one fix wave and its re-review;
- a check on the school's real timetable (counts and hashes only, on copies that were then deleted);
- a browser walk on a made-up school, two more small fix rounds from what it found, each re-reviewed and walked again.

Made-up names only, in the tests and in these notes.

## What was built

- **The record.** A special timetable has a name, a teacher in charge, a space (classes × school dates × periods) and
  special lessons. It lives in `DATA/specials/<id>.json` (`specials/files.py`). The rules and every sentence are in
  `specials/rules.py`. Nothing is written under `DATA/exams/schedules/`, so 91b2599 keeps working on the same data.
- **Laying it on top.**
  - `specials/overlay.lay_on` lays the approved copies over the main timetable a week at a time:
    - special lessons are added;
    - main lessons in the changed cells make way, either stopped whole or cut;
    - checks and student groups are made again.
  - `store.at(pub, date)` and `Timetables.on(monday)` are the only way in. With nothing approved they return the main
    timetable itself.
  - A week that cannot be laid (a fault) falls back to the main timetable. It logs once per week, giving the exception type
    and file:line frames, never the message. Relief then leaves that week's backups as they are (R31, R36).
- **Relief.**
  - A lesson that makes way frees its teacher.
  - A teacher busy in a special lesson becomes a planned absence with `exams = {id, kind: "special"}`, so relief plans
    cover as for anyone away.
  - The wording reads "The special timetable was withdrawn." / "The special timetable changed."
  - A lesson that made way wholly is not shown as "changed" on the relief pages.
- **The Exams and Events pages.**
  - The switch reads Exam timetable · Special timetable · Plan with AI · Exam settings.
  - New event is gone. Old events fold away, and a draft one offers Delete only.
  - `/specials` lists the special timetables. `/specials/<id>` is the editor:
    - one date at a time, the grid readable at 26 periods with each lesson drawn once across its periods;
    - Change / Put the main lesson back, and the lesson form with "Who in the class";
    - each day's periods, Copy this day to…;
    - "Change name, who or dates";
    - the review box (what makes way, who is free, relief needed, rooms, students left with nothing);
    - Send, Approve, Send back, Withdraw, Hand to another teacher;
    - "Changes not sent yet" and "Changes waiting".
  - The approvers are people with Exams and events ticked, signed in with a password. The Timetable Committee sees every
    special timetable, read-only.
- **The main site.**
  - `?on=` on /timetable, /me, /api/day, /api/today and the person PDFs. Saturday and Sunday show the coming week.
  - In a laid week there is a banner, and special lessons are marked in light blue in every theme. The day line names the
    special timetable for a view it touches.
  - A page left open over a week's edge draws itself again.
  - A student sees only their own class's special timetables.
- **Publishing the main timetable.** Teacher renames reach special timetables (same-person renames only), and each
  approved copy is checked again. A fault there never turns a good publish into an error.
- **PR #137's path is gone.** Step 8/9's "for some dates only" is removed. Its main-publish keep pool stays (R5).

## How it was checked

- **Suites.** The controller ran every Python file, smoke and node suite on the final head: no FAIL. The three ttgen copies
  are cmp-equal. `tests/temp_snapshot.json` and the golden page digests are unchanged against 91b2599.
- **The real timetable** (a copy, counts and hashes only, deleted afterwards):
  - **With nothing approved,** every answer equals 91b2599 by hash (98 teachers × 10 dates of relief, the day, today,
    status and page data). Relief over a term took 0.345 s and the day view 1.15 ms, on both versions.
  - **A made-up Sec 1 orientation week passed 38/38 checks:**
    - 1 lesson stopped and 26 cut;
    - one planned absence;
    - the next week unchanged;
    - first laying 23 ms, first page 29 ms.
  - **Rollback.** 91b2599 runs on the data this version writes: 46/46 route calls, a republish and relief's reminders.
- **The browser walk** (made-up school, 1024 px wide and phone width):
  - making one, its lessons, sending and approving;
  - the main site inside and outside the week;
  - the committee read-only;
  - changing the name and dates after approval, and its approval;
  - Withdraw answered No;
  - Cancel on "Not on this day".
  - A main publish after approval was not walked; it is covered by tests and the real-data check.

## Rulings (decisions made on the lead's behalf, with what each costs if wrong)

Most important first:

1. **Groups in a special lesson (R41).**
   - "Change" on a band (science, Mother Tongue groups) starts the lesson for the whole class. On a single group lesson it
     keeps that group. The form shows "Who in the class".
   - The review says when some students would have nothing. For example: "3A: students in 3CS1 have nothing in periods 7
     to 9: they are free then."
   - Cost: a lesson for one group still makes the other groups' main lessons give way. If the lead wants the other groups
     to keep their lessons, the make-way rule must change.
2. **A week that cannot be laid (R31, R36).** The main site shows the main timetable for that week, and relief keeps what
   it had. Cost: an exam approved during such a fault gets its cover only once the fault is fixed.
3. **Changing an approved one (R42).** The approved copy stays on the main timetable until the changes are approved. Both
   people see what changed. Cost: none known.
4. **The day line is per view (R40).** Cost: none known.
5. **Change on a merged lesson replaces its whole run (R44).** If the new lesson is shorter, the rest is left empty and the
   review says so. "Put the main lesson back" undoes it. Cost: one click.
6. **Approval needs the `exams` right and a password sign-in (R18).** Cost: an approver signed in by code must sign in again
   to approve.
7. **Every save carries the page's revision (R19).** Two people editing get "Someone changed it since you opened it."
   Cost: a reload.
8. **A room is checked as its single rooms (R9),** so LT1&2 clashes with LT1. Cost: a stricter refusal.
9. **PR #137's keep pool for main publishes stays (R5).** Cost: none.
10. **Smaller choices.** R1–R4, R6–R8, R10–R17, R20–R30, R32–R35, R37–R39 and R43–R45 settle:
    - data shapes and ids;
    - lock order, and the order a publish runs in;
    - test fixtures;
    - where the page reads its fields;
    - the weekend's week, and the grid's look;
    - which minor findings were fixed or wait.

    Each is in the build ledger, with its reason. Cost: none known beyond a small code change.

## Waits (not done in stage 1)

- I5: any save of a special timetable makes the app lay its week again. That is 20–40 ms on the real timetable.
- M1: pages are kept for other weeks. At most about 27 MB.
- M10: a holiday added to the calendar after approval silently stops that date being laid; nothing tells the teacher in
  charge.
- M12: an old relief request on a band lesson that lost one class must be made again (as for any lesson a publish
  changed). A line for the relief guide doc.
- W6: the top bar's waiting count refreshes only on reload.
- W8: the banner names the first date even when that day is "not on".

## For the lead

- **Question (M2).** In a special week, should the committee's Checks list show that week's warnings? For example, subjects
  with no lessons because orientation replaced them. Or should it keep the main timetable's checks?
- **After the deploy:**
  - tick Exams and events, with an end date, for the approvers;
  - add 2027 Term 1 to the calendar;
  - delete the empty Orientation Week event;
  - confirm nothing was published "for some dates" on the live site;
  - check the live site by hash.
