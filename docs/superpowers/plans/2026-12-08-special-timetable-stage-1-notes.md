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

- **Suites.** The controller ran every Python file, smoke and node suite on the final head: no FAIL. The two copies of
  `ttgen/verify.py`, `ttgen/export.py` and `ttgen/timetable_page.html` are cmp-equal. `tests/temp_snapshot.json` and
  the golden page digests are unchanged against 91b2599.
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

    Each is in the appendix below, word for word from the build ledger, with its reason. Cost: none known beyond a
    small code change.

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

## Appendix: every ruling, word for word from the build ledger

The ledger itself was a scratch file and is deleted. I, M and W numbers are findings of the whole-branch review (I, M)
and of the browser walk (W).

- R1: Task 1 leaves `ttgen/timetable_page.html` (both copies) and `tests/timetable_page.test.js` as they are; their `t` handling is inert once app.py ignores `?t=`, and Task 9 turns it into `on`. — the plan gives that file to Task 9 — cost if wrong: Task 9 removes a few dead lines.
- R2: Task 3 adds `rules.as_laid(sp) -> dict(public(sp), id, kind="special", approved_at="", in_charge)` (the current record shaped like an approved copy); `as_approved` uses the same shape on the approved copy. Task 8's review lays `as_laid(sp)`. — the plan's "public(sp) shaped as as_approved gives" needs one named helper — cost: one small function.
- R3: Task 9 marks special lessons with a top-level page field `special: [lesson ids]`, present only when the shown model has special lessons (never a new per-row field), so main page data stays byte-equal. — rows are positional arrays with an optional trailing field — cost if wrong: Task 9 reworks one field.
- R4: Task 5's laid tests may use the Task 3 fixture's `school()` (sample + grid + indexes); the snapshot test keeps `main_pub()` unchanged. — the snapshot must stay byte-equal; laying needs a grid — cost: none.
- R5 (to carry into Task 1's fix round): keep versions.py's kind "published" and a main publish keeping "{name}, published {date}" (always=True) in a pool of its own (AUTO_KEEP), without store.version_ids. — PR #137 is live: each main publish since the 2026-12-08 deploy kept such a version; a full revert makes them count as automatic copies and trims them; the design's removal list does not name it and the guard sentence says "open a saved version" — cost if wrong: a few kept copies of published drafts stay listed on step 8.
- R6 (Task 2): the only node test of step 9's publish text is tests/temp_steps.test.js, which Task 2 deletes; Task 2 writes a new tests/step9_main.test.js reading static/app.js's source (the pattern of tests/split.test.js). The step 9 confirm sentence is 77d9469's inline one: "Publish this timetable? Teachers and students will see it straight away, in place of what they see now." The version list keeps a line for kind "published" (R5): "kept by the app when it was published"; VS_NAMED and the `named` Delete branch go (the server no longer sends `named`). — cost if wrong: one label's wording.
- R7: set_space(periods=None) keeps each date's periods (None = field not given, like name/who/first/last). Task 7's PUT /api/specials/<id> maps a present "periods": null ("whole days") to [0, NP-1] and an absent key to None — carry to Task 7 — cost if wrong: a one-line change in the route.
- R8: lesson ids never reused (the brief says "never reused"; 1 + max(current) reuses a dropped top id, and relief/approved copies key special lessons by id). Record gets `next_id` (int, starts 1, only goes up; not in public/fp); put_lesson and copy_day take ids from it — cost if wrong: one extra field in the record.
- R9: ROOM_TWICE compares single rooms via ttgen.spec.single_rooms(room, model.get("room_parts") or {}) inside sp and against others, so LT1&2 clashes with LT1; the sentence names the single room where they meet — why: the school has combined venues (PR #72/#78) and the sample has LT1&2 — cost if wrong: a stricter refusal.
- R10: one rule "is this lesson for a student of class cls?" in ttgen/export.py (both copies): not when `left` holds cls, and a lesson with `special` only when cls is in its classes. student_rows, the personal view and check_model's student gathering all use it — why: the design (line 196) says checks are made again on the laid model, and without it a laid week shows "N students have two lessons at the same time" that is false; a 3A-only special lesson keeping group 3PC1 reached 3B students — cost if wrong: a few lines in export.py; main answers unchanged (no left/special on main lessons). True lines stay (a made-way subject's "0 periods timetabled", a special teacher's double-booking that relief covers).
- R11 (Task 9): the page's own student timetable (timetable_page.html ~line 310) must honour the same rule without a per-row field (R3): a top-level page field `left: {lesson id: [classes]}`, present only when some shown lesson has `left`, next to R3's `special: [ids]`; the page's student builder skips a lesson whose left holds the student's class and a special lesson outside its classes — cost if wrong: Task 9 picks another top-level shape.
- R12 (plan-mandated finding): among all rows of one main id on one day (cut or not), each distinct span (p, n) gets one id: the original id goes to the earliest-starting, then longest span; every other span takes a new id, shared by the rows that have it. Same as the plan when there is one row or the rows are cut alike (brief tests unchanged) — why: an id must keep one span, or the class page drops periods (reachable: block placements give several rows one id) — cost if wrong: side-by-side band cells on a partly cut band, which the page already draws for bands with separate ids.
- R13 (Task 5): store imports specials.files / specials.overlay inside functions (as relief.settings), not at module top — why: overlay reaches store via specials.rules → exams.days (`import store`), a top-level import makes a cycle that works only by luck of call-time lookups — cost if wrong: a few local imports.
- R14: relief `on_date` items carry `special` only when the lesson has one (never `special: ""`) — why: the global constraint (snapshot byte-equal) outranks the brief's `else ""` — cost if wrong: readers use `x.get("special")`; carry to Tasks 6+.
- R15 (Task 7): every special-timetable route that changes approval (approve, withdraw, send back of a changes copy, hand-over) saves the record, THEN reads a fresh `store.published()` and runs the relief sync for it while holding the exams lock (`exams.schedules.editing()`) as sync_all's contract requires — never a pub read before the save — why: a stale Timetables lays nothing new and sends no backup until the next sync — cost if wrong: one extra published() read per approval.
- R16 (final fix wave, must fix before merge): static/relief.js lessonRow shows "The lesson has changed since this was planned" only when the lesson is not `stopped` (a made-way request otherwise shows both lines) — why: Review Focus 2's reader should see one clear "Not happening" line — cost: one condition plus a node test.
- R17 (Task 7): GET /api/specials/<id> answers `review: null` (Task 8 fills it); a list row's relief count = lessons held in that special's live (not cancelled) planned absences in relief (0 when not approved) — cheap, no laying per list call — cost if wrong: Task 8/10 refine the count.
- R18: `approver` = has("exams") (the right alone); `strong` stays separate; GET answers `approver: true, strong: false` for an approver by code — why: Task 10 must show STRONG_NEEDED in place of the buttons (design line 175) — cost: none.
- R19: every route that saves requires the page's `rev` (absent or different → 409 REV_CONFLICT): the edit routes as now, plus send, approve, send-back, withdraw, in-charge and DELETE /api/specials/<id>. Tasks 10–12 always send `rev` — why: brief line 9 "every saving route takes the page's rev"; a stale page must not approve a version it never saw — cost: pages send rev.
- R20 (plan-mandated finding): grid cells carry `mains`: every main lesson at that class and period, in model order (each `subject, teachers, room, group`), replacing the singular `main` — why: split-group periods are common and moving a lesson must keep its group (spec 151–152) — cost: Task 11 reads a list.
- R21 (Task 8): draft_publish order — (1) publish and main renames under _PUBLISHING as now; (2) after _PUBLISHING is released, under specials.files.editing() alone: rename_teachers(pairs), then for each record with an approved copy save `checked` (checked_again on a fresh store.published()); (3) read a fresh store.published(); (4) with specials.files.editing() then exams_schedules.editing(): _relief_sync(fresh) — the R15 lock order; never take the specials lock while holding the exams lock or _PUBLISHING — why: Task 7 routes take specials → exams; the reverse would deadlock; a stale pub lays old teacher names — cost: a short window where an edit lands between publish and the specials renames.
- R22: specials.files.rename_teachers takes only the pairs whose choice is "same" (as _apply_rename carries only "same"; "different" means another person took over, so a special lesson keeps the old name as written) — fix before review.
- R23: `.cell.sp` and `.dlist .it.sp` are pinned light in every theme, as `.cell.staff` is (#e3edfb box, #9db4cf border, dark text) — why: matches the mockup and the staff-period cells; one look on every phone — cost: a light cell on a dark page.
- R24 (from ⚠️ weekend): with no `on`, Saturday and Sunday show the coming week (the next Monday's week), for `store.at`, the special lines and "You are looking at" — why: the day list already opens on Monday at weekends (startDay → 0), so on Sun 3 Jan it must show the orientation week starting Mon 4 Jan — cost: a weekend page never shows the week just ended without `?on=`.
- R25 (from ⚠️ other classes' lines): a student's `/me` lists only the special timetables whose classes include the student's class; staff and committee pages list all — why: "The rest of the day is the main timetable" tells a 4A student their day changed when it did not — cost: none.
- R26: spec line 261 binds ("lists any event left under 'Old events' with Delete only"): a draft's Old events card offers only Delete and does not open the editor; a non-draft's card opens its page to read, as now. Server event routes unchanged (stage 2 removes event code; the lead deletes the one empty draft) — why: no draft can be edited or sent from the list, without churning test_exams/test_programme — cost: a typed /events/<id> URL still opens a draft's editor.
- R27 (Task 11): the special's GET also answers `teachers` (published teachers, as the list's), `rooms` (model room names, in model order) and `times` (as the list's), so the lesson form needs one call — why: the brief's form needs teachers and venues and the GET carries neither — cost: a slightly larger answer.
- R28 (Task 11): `boxHTML` marks a told line `warn` when it ends with "relief needed." (RELIEF_NEEDED's fixed ending in Words) — why: `told[iso]` is plain sentences, and review.relief would need re-formatting to match — cost: the mark follows that wording.
- R29 (Task 12): approvalHTML's `who.in_charge` = the GET's `can_change` (the teacher in charge or an approver; an approver sees the approval part anyway) — why: the GET carries no asker name and NOBODY_APPROVES suits both — cost: none.
- R30: I1 fixed in all three places (relief.js lessonRow, relief-inbox.js:59, relief-plan.js:359: `&& !x.stopped`) — why: a lesson that made way wholly is not "changed", it is not happening — cost: none.
- R31: I2 — `Timetables.on` catches a lay fault, logs once per week, keeps the main timetable for that week (setdefault), and marks the week as not laid; relief's sync leaves a special's backups and made-way runs as they are for a marked week; `_special_review` guarded (review null) — why: a page must never fail because of a special timetable, and a fallback must not silently cancel cover — cost: during a fault the main site shows main lessons for that week while relief keeps its plan.
- R32: I7 is in the final wave — a small "Change name, who or dates" form on the special's page using the existing PUT, showing `dropped` (and /day's `dropped`) — why: spec line 180 counts such a change as one needing approval again, and teachers build orientation week in December — cost: a larger wave.
- R33: M2 (the committee's Checks list in a special week) goes to the lead as a question, not into the wave.
- R34: wave also takes I3, I4, I5 (keep the old Timetables when only the specials stamp changed and the approved copies and calendar are equal), I6, M3, M4, M5, M6, M7, M8, M9 (special-specific relief wording), M11; M1, M10, M12 wait (M12 → the relief guide doc).
- R35 (revises R34): I5 waits — the cost of dropping laid weeks on any specials save is ≈21–38 ms per kind of request on the real timetable — why: well under the reviewer's one-second bar — cost: a few tens of ms after each draft save during the special's week. M1 waits (≤64 × 425 KB ≈ 27 MB worst case).
- R36 (amends R31): while a week cannot be laid, every sync holding a date in it (exams' and events' too) leaves its backups as they are; an exam approved or changed then gets its planned absences only at the first sync after the fault — why: syncing against the fallback main week would strip special-lesson keys and chosen reliefs from exam backups and not undo it; the freeze writes nothing, matches the existing rule for an unreadable date, and recovers on withdraw or the next sync — cost: an exam approved during a fault waits for cover until the fault clears (the ERROR line shows it).
- R37: the two new Minors (the early return skipping the sync — set saved=[] and fall through; logger.exception with traceback for the lay fault) are fixed in one small dispatch together with anything the browser walk finds, then a scoped re-review — why: the early return is a regression the wave introduced, and a lay fault on the live site must be diagnosable — cost: one small extra round beyond the single wave.
- R38 (amends R37): a second fix wave, one fresh opus implementer, with W1, W2, W3, W5, W6, W7 and R37's two Minors; then a scoped re-review of its diff AND the controller's own re-walk at 26 periods with the lesson form open (a diff reviewer cannot see W1/W2/W5) and full loop — why: the walk found four Important faults a teacher meets on day one — cost: a third review seat and the time of one more round.
- R39 (W1): the editor grid scrolls sideways inside its own wrapper with the class column kept in view; each period column has a minimum width so a name breaks between words only; consecutive periods of a class that show the same main lessons with the same action are one cell (colspan), as special lessons are already, and Change on such a cell starts the form with that run's first period and length; the lesson form never squeezes the grid (it goes under the grid when the page is narrow) — why: 26 twenty-minute periods (the real school) cannot be read at 33 px; the approved mockup merges a lesson across its periods — cost: a larger gridHTML change and its tests.
- R40 (W2): the day line is per view. When the special timetable touches the view that day (a class in the space that date, or a teacher, room or student with a special lesson that day or a main lesson that made way, wholly or partly), the line names it instead of saying "This is the usual … timetable."; otherwise unchanged. Nothing-approved pages stay byte-equal and the two page copies cmp-equal — why: the line contradicts the banner for exactly the people affected — cost: per-view data in the laid page.
- R41 (W3): (a) the lesson form shows who in the class it is for: "The whole class" or a group, defaulting to the whole class when filled from a cell holding two or more main lessons for that class (a band), and keeping the group when filled from a cell holding exactly one group lesson (spec: a group only when moved from a group lesson); (b) the review says (not refuses) when a changed cell leaves some of a class's students with nothing: students of a group whose main lesson made way there, or a whole-class lesson that made way, with only group-only special lessons in its place; consecutive periods grouped as M5. "Entire Class" (and empty) means the whole class. FIRST on the Rulings list for the lead — why: a band cell is the usual case (science, Mother Tongue), and two thirds of a class silently got free periods in the walk — cost: if the lead wants a group-only special lesson to leave the other groups' main lessons running, the make-way rule changes (not done here).
- R42 (W5): a pure changesSince(approved, working) gives short lines (name, dates, who, a day's periods, special lessons added / taken out / changed); the maker's page shows "Changes not sent yet" (status approved, fp differs) saying the approved copy stays on the main timetable until they are sent and approved; the approver's page shows "Changes waiting for you" (status changes) with the same lines — why: exams do this (static/exams.js:1702-1704) and both people were blind in the walk — cost: new words.
- R43: W6 only if the top bar has a refresh hook; W7 asks a confirm naming the date and the count; W8 waits. R37's Minors: `_after_publish` falls through (saved = []) instead of returning; the lay fault's log line gains the exception type and the traceback's file:line frames, never the message (it may hold a name).
- R44: Minor (1) stays — Change on a kept lesson means it gives way where it stood (spec: "Moving a lesson … its cells become changed and empty"), the review says any leftover, and "Put the main lesson back" undoes it — cost: a teacher shortening a replaced band gets a told line and one click.
- R45: a last small fix (static/specials.js and its node tests only, one sonnet implementer): W9 (kept periods with no main lessons are never merged; each keeps its own Change starting at length 1), W10 + Minors (2) and (3) (when a day change does not go ahead — Cancel or refused by the busy guard — the day controls go back to the saved state without redrawing an open lesson form). Then a scoped re-review (sonnet), the controller's re-walk of exactly these, and the full loop — why: W9 makes a wrong 11-period lesson the default — cost: one more small round.
