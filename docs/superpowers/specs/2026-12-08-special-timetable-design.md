# Special timetables, laid over the main timetable: design

Written 8 December 2026 for the lead. Branch `special-timetable` from main 91b2599 (PR #137 merged and live). Mockup beside
this file: `2026-12-08-special-timetable-mockup.html`. Made-up names only, here and in the mockup.

## Why

PR #137 made "a timetable for some dates only" on the Timetable Committee page (step 8 Start, step 9 For some dates
only). The lead expected it on the Exams and Events page, under New event, and said what they want instead:

- The Timetable Committee does the core timetable only.
- The other committees can override the main timetable for certain periods only.
- The Exams and Events page has two core things: an **exam timetable** (certain levels, the whole school or certain
  classes, at a date and time) and a **special timetable** (two weeks, a week, a day, or certain periods only, for certain
  classes, one level or the whole school).

The first use is orientation week, Mon 4 to Fri 8 Jan 2027. It must be possible to make, approve and see it before then.

## What the lead decided (8 December 2026, in order)

1. Whole days or certain periods: "Can be both."
2. Two core things on the page: an exam timetable and a special timetable (their words above).
3. The special timetable replaces events: "Yes, replace events".
4. A teacher makes it, the Exams and Events committee approves it ("Teacher makes, E&E approves").
5. The playback, including my eight proposals, "Looks right":
   1. exams are approved by the Exams and Events committee too;
   2. an exam can be for certain classes;
   3. a special timetable is made by picking who, the dates and the periods (whole day or e.g. periods 1 to 4), then
      starting from the main timetable's lessons in that space, or empty;
   4. inside it, lessons can be moved, deleted or added (any name, teachers and room optional);
   5. a teacher given a special lesson while their main lesson elsewhere runs: relief covers that lesson, as for an
      event today; a teacher whose class is in the special timetable is free then;
   6. teachers' and students' timetables, PDFs, relief and the Telegram bot show the special lessons on those dates;
   7. step 8's Start and step 9's For some dates only come off the Timetable Committee page;
   8. old events stay as they are for past dates; New event goes; the empty Orientation Week draft is deleted and made
      again as a special timetable.
6. Approach A, "laid on top" (below).

## Goals

- A teacher can make a special timetable for some classes, a level or the whole school, for one or more dates, for whole
  days or some periods, fill it with lessons, and send it for approval.
- The Exams and Events committee approves it. From then, on its dates, everyone sees its lessons in place of the main
  ones in its space, and the main timetable everywhere else, including changes made to the main timetable later.
- Several special timetables can run in the same week for different classes.
- Relief, the Telegram bot, exams, the main site and teachers' and students' pages all read the same laid-over timetable
  for a date.
- With no special timetable approved, every answer is exactly what main 91b2599 gives today, at the same speed.

## Non-goals

- No change to how the core timetable is made, checked or published (steps 1 to 9), apart from taking PR #137's step 8
  and 9 pieces off.
- No solver run for a special timetable. Its lessons are placed by hand.
- No different days or period times inside a special timetable. It uses the main timetable's days and periods.
- No events of the old kind for future dates (but old event files stay readable).
- Not the AI planning chat (Plan with AI is left as it is).

## Anti-goals (failures even if it works)

- The main timetable or its downloads change because a special timetable was approved.
- A teacher's main lesson elsewhere silently has nobody, because the teacher is at a special lesson and relief was not
  told.
- A class sees two lessons at once, or none where the main timetable has one, outside a special timetable's space.
- A lesson that made way vanishes without trace, so a relief plan or a Telegram message about it points at nothing.
- Nobody can approve, because the approver right lapsed, and nobody can tell why.
- A rolled-back older app reads a special timetable as an exam or an event.

## Constraints

- The repository is public: made-up names in code, tests, docs and commits; the school is only "CTSS".
- Rights are checked on the server for every route.
- The school's date (`relief_lessons.today()` / `accounts.rights.school_today()`), never the server's UTC date.
- Period times come from `school.start_time` plus `period_minutes` (`exams.days.bounds`), never from `model["times"]`
  (12-hour "1.00" means 13:00).
- Speed: relief over a term took 0.34 s and the day view 1.3 ms on the real timetable; with nothing approved these must
  not change.
- An older app (a rollback to 91b2599) must keep working on data this one writes.
- Every suite passes; no real model calls in tests; real workbooks only as counts.

## Approaches

- **A. Laid on top (chosen by the lead).** A special timetable stores only its space (classes, dates, each date's
  periods) and its own lessons. The store's one place that answers "the timetable on this date" (`store.Timetables.on`,
  added by PR #137) lays every approved special timetable over the main one. Main changes reach everything outside the
  space at once; several can run at once; nothing is copied; the date readers stay.
- **B. Full copies.** On approval, save a full copy of the main timetable with the special part swapped in (PR #137's
  versions, moved). Reuses the most code, but a later main change does not reach the special dates, two special
  timetables in one week for different classes must be merged into one copy, and each copy is about 43 MB.
- **C. Grow the event programme.** Programme rows (time, activity, classes, place, leaders) become lessons. Least code
  for "certain periods", but at most 40 rows a day, so "whole days for two weeks, started from the main timetable" does
  not fit.

## Stages

- **Stage 1, before 4 Jan 2027:** the special timetable end to end. The Special timetable tab, making, the lessons grid,
  send and approve by the Exams and Events committee, laying on top, relief and Telegram, the main site, renames. New
  event goes (no event is waiting or approved). PR #137's step 8 and 9 pieces come off **in the same deploy**, so there is always
  one way to make orientation week.
- **Stage 2, after:** exams for certain classes; exam approval moves to the Exams and Events committee; a special
  timetable's own printout; removing event code no longer needed.

## The design

### Words

- **Special timetable:** a name, its teacher in charge, its **space** and its **special lessons**.
- **Space:** who (whole school, levels, or some classes; stored as the list of classes it covers) × its dates (school days
  only) × for each date, its periods (the whole day, or periods *a* to *b*).
- **Kept / changed cell:** a cell (a class, a date, a period) of the space is kept (the main lesson runs) or changed
  (a special lesson, or nothing).
- **Special lesson:** a name (shown where a subject is shown), classes (inside the space), a date, a first period and a
  length, teachers (optional), a room (optional), and a group when it was moved from a group lesson.
- **Laid on top:** what a reader of a date gets once a special timetable is approved.
- **Makes way:** a main lesson of a class in the space, during the space's periods on that date.

### The Exams and Events page (mockup 1)

- The page's switch becomes **Exam timetable · Special timetable · Plan with AI · Exam settings**. The heading reads
  "Exams and special timetables". The top bar's tab keeps the lead's name, "Create Exams and Events Timetable".
- **Exam timetable** is today's list and New exam or test (stage 1 unchanged; certain classes in stage 2).
- **Special timetable** lists special timetables: name, teacher in charge, dates, who, periods, a count of lessons, the
  lessons needing relief, and its state (Draft, Waiting for approval, Changes waiting, Approved, Ended). Ended and **Old
  events** fold away below. **+ New special timetable** opens the form.
- Who sees what: anyone signed in by name sees the ones they are in charge of; the Exams and Events committee sees all;
  the Timetable Committee sees all, read-only (my call: they should know what sits on top of their timetable).

### Making one (mockup 2)

- **Who may:** anyone signed in by name (as starting an event today). Not the shared codes, not students.
- **The form:** Name (1 to 60 characters, as `timetables.clean_name`); Who (Whole school, level ticks, or Some classes…);
  Dates (first and last; days that are not school days in the calendar are left out and said, e.g. "5 school days");
  Periods (Whole days, or periods *a* to *b*, shown with that level's clock times); Start from (the main timetable's
  lessons in this space, or empty); Teacher in charge (the maker; the Exams and Events committee may pick another).
- **Each date's periods:** the form sets every date the same. In the grid, a day's periods can be changed for that day
  only (whole day, periods *a* to *b*, or not on this day). My call: orientation days are rarely all alike.
- **Kept and changed cells.** Every cell of the space (a class, a date, a period) is either **kept** (the main
  timetable's lesson runs there, whatever the main timetable holds at the time, later changes included) or **changed**
  (a special lesson, or nothing). **Start from the main timetable** makes every cell kept; **Empty** makes every cell
  changed, with nothing in it. My call (after the builder check): it carries out "start from the main timetable" without
  copying anything, so a lesson nobody touched keeps following the main timetable, and a band or combined lesson shared
  with classes outside the space stays one lesson with one teacher, never a copy beside the original.
- A special timetable starts as a **Draft**. Nothing is laid on top until it is approved.

### Putting in its lessons (mockup 3)

- **The grid:** one day at a time (a tab per date). Classes down the side, periods across. In the space, a kept cell
  shows the main lesson as it runs (with **Change**), a changed cell shows its special lesson or is empty (with **Put the
  main lesson back**). Outside the space, cells show the main lesson in grey and cannot be changed here. Breaks and
  recess (any slot that is not a lesson slot in that class's day) cannot hold a special lesson.
- **Moving a lesson** inside the space: its cells become changed and empty, and the cells it moves to get a special
  lesson with the same name, teachers, room and group.
- **A special lesson's form:** name, classes (any of the space's classes; a ticked class must be in the space on that
  date and period), first period and length, teachers (from the published teachers, optional), room (from the venues,
  optional). Save, Delete. **Copy this day to…** copies a day's lessons to other dates of it.
- **Refused (must be sorted before sending):** a class in two special lessons at once; a teacher or a room in two
  special lessons at once, within this special timetable or against another approved or waiting one; a lesson outside
  the space; a class or period that is not there.
- **Said, not refused (the box under the grid):**
  - how many main lessons make way and which teachers are free then;
  - a teacher in a special lesson whose main lesson with a class outside the space runs then: "relief needed";
  - a room in a special lesson that a main lesson outside the space uses then;
  - a changed cell with nothing in it: the class is free then;
  - a main lesson cut at the space's edge (see Laid on top, rule 4).
- **Send for approval** is offered when nothing is refused.

### Sending and approving (mockup 4)

- The states are today's (exams/approval.py): Draft → **Waiting for approval** (Send) → **Approved** (laid on top). A
  change after approval makes **Changes waiting**: the approved copy stays laid on top until the change is approved or
  sent back. **Send back with a note** returns it. **Withdraw** takes an approved one off at once. A fingerprint of what
  is public is checked at approval, as now.
- **Approved by** the Exams and Events committee: the `exams` right (the Exams and events tick on the Admin page, until
  its date) **and** a password or Google sign-in, as committee approval needs today. Someone with the tick who signed in
  with a personal staff code sees "Sign in with your password to approve." My call: the `exams` right alone also comes
  with a code sign-in (`accounts/rights.py`), which would make approving weaker than any approval today. The
  committee's review shows the counts (special lessons, main lessons making way, lessons needing relief,
  clashes), the relief list and rooms used. The waiting badge in the top bar counts special timetables waiting for
  those with the `exams` right.
- **Needs approval again:** a change to the name, the space or any special lesson. **Does not:** handing it to another
  teacher in charge (the Exams and Events committee does this at once), and relief's own replacements.
- **Approval is refused** when another approved special timetable already covers the same class at the same date and
  period, or shares a teacher or room at the same time (rule 6).
- **Delete:** the teacher in charge deletes a Draft; an approved one is withdrawn first. The Exams and Events committee
  may delete any one that is not approved.
- History records each step as exams and events do now (`_exams_entry`, kind "exams", where "Exams and events").

### Laid on top (the store)

1. **Nothing approved:** `on(date)` returns the main timetable's own object, as now. The snapshot test of PR #137
   (`tests/temp_snapshot.json`) and the timings hold.
2. **A week at a time:** `on(date)` returns the main timetable with every approved special timetable laid on for every
   school date of **that calendar week**, each on the cycle day that date falls on (Odd Mon, Even Tue …). The week grid,
   relief's week so far and every day reader then agree. The other cycle days stay main.
3. **The answer** is a full published-timetable dict (meta, model, codes, views) with its own views cache, built from
   the main one: lessons, the class, teacher and room lists and indexes, checks and student groups made again; days,
   periods, grid, school, levels and codes shared. Cached by (main stamp, the stamps of the special timetables laid on
   that week, the week's date-to-cycle-day map). Its meta names the special timetables laid on, per date.
4. **Making way:** only changed cells make way. In a changed cell, the class leaves the main lesson that is there.
   Kept cells, and everything outside the space, run the main timetable.
   - A lesson of several classes (a band, a combined lesson) keeps running, same teacher and room, for the classes that
     did not leave it. This differs from events today, where a lesson stops only when every one of its classes is held
     (`exams/days.py` `_rows`): an event had no lessons of its own to send a class to, a special timetable does.
   - A lesson longer than one period with only some of its periods changed (the real setup has three-period lessons)
     runs only in its kept periods, and the grid and the review list it as cut ("1A Science, periods 6 to 8: only
     period 8 runs").
   - A teacher whose class left all of a lesson is free then.
5. **Made-way lessons stay knowable.** The answer keeps, per date, the main lessons that made way (wholly, or for some
   classes or periods) and which special timetable they made way for. A lesson that no longer runs at all is treated by
   relief and the Telegram bot as a lesson an event stops today ("Not happening: … Orientation week. You're free then.");
   a lesson that only lost some classes still happens for its teacher. A relief plan already made for a lesson that no
   longer runs is not lost.
6. **Overlap:** two approved special timetables never cover the same class at the same date and period, and never put a
   teacher or room in two special lessons at once (approval refuses the second). Different classes at the same time are
   fine.
7. **Special lessons' ids** never collide with main lesson ids. Each special lesson has its own id inside its special
   timetable, kept through edits, and the laid-over model gives it an id from its own range.
8. **Exams on top:** the order is main → special timetables → exams. An exam crosses out a special lesson of a class
   sitting it, as it crosses out a main lesson today.
9. **The main timetable published again after approval:** the laying on is redone at once (the cache key changes).
   Special lessons whose class is gone, or which now sit on a slot that is not a lesson slot, are left out; a room or
   teacher no longer in the setup stays as written. Either way the special timetable shows "Checked again for the
   timetable published on …" lines to its teacher in charge and the Exams and Events committee (the event programme's
   pattern). Relief is synced again (as `_relief_sync` does for a publish today).

### Relief and the Telegram bot

- Relief reads `on(date)`, so special lessons are lessons: a teacher away is covered for them, and freed teachers are free.
- **A teacher at a special lesson while their main lesson elsewhere runs:** on approval (and after every change, approval
  or main publish), the special timetable sends relief a planned absence for that main lesson, as events send their
  going teachers today (`exams/relief_links.py` `sync`). The reason reads "At Orientation week: Welcome assembly".
- The Telegram bot's morning message and "my lessons" read `on(date)` and so list special lessons. Made-way lessons get
  today's "Not happening" text.

### The main site

- **The day list and Today** (phone and screen) show the laid-over day. A line on those days: "Special timetable:
  Orientation week · Sec 1, periods 1 to 6, Mon 4 Jan to Fri 8 Jan. The rest of the day is the main timetable." (mockup 5).
- **The week grid** shows the week the page is on, laid over (rule 2), with the same line for each special timetable in
  that week. Special lessons are marked as such.
- **A person's PDF** from the page is made for the week shown, when asked (so in a special week it shows the special
  lessons). The main timetable's ready-made downloads (class book, all teachers) stay the main timetable's.
- PR #137's `?t=`, "Main timetable back on …" and per-version download names go.

### People

- **Renamed teachers** reach special lessons and the teacher in charge, through the same pass that renames them in the
  published timetable (`store.rename_teachers` / `accounts/renames.py`).
- **Students** follow their class. A copied group lesson keeps its group, so its students follow it.

### Exams (stage 2)

- **Certain classes:** the exam record already stores `classes` (exams/schedules.py `_check`); the form gets "Some
  classes…" and seating and invigilation are checked to honour it.
- **Approval** of exams moves to the `exams` right (`_exams_can_approve`, `ONLY_APPROVE`, the waiting badge).

### Events retired

- **New event** goes in stage 1.
- The lead confirmed (8 December) that no event is waiting or approved; the only event is the empty Orientation Week
  draft. So stage 1 lists any event left under "Old events" with Delete only, and the code that lays events over the
  timetable (`exams/events.py`, the event branches of `exams/days.py`, `exams/published.py`, `exams/relief_links.py`)
  stays untouched in stage 1 and comes out in stage 2. An event file found later is ignored, never read as an exam.
- The empty Orientation Week draft is deleted by the lead and made again as a special timetable.

### PR #137's pieces come off (stage 1)

- Step 8: the Start form, the purpose banner, Add a new lesson, the temporary draft handling. Step 9: the choice, the
  Published list, Take it off. Routes `/api/timetables*`, `/api/draft/purpose`, publish's `for`.
- The store: the `published_temp` versions, publish's `temp=`, take-off, the version file names and `?t=`.
- Kept: `store.Timetables`, `on()` and `at()`, every date reader, the snapshot test, `timetables.py` helpers that are
  still used (names, dates, calendar warnings).
- **A guard whatever the live data:** a step 8 draft still marked for some dates is refused on step 9 with a sentence
  ("This draft was started for some dates. Make it again as a special timetable, or open a saved version."), so it can
  never be published as the main timetable. My call after the builder check.
- **Data already on the live site:** none (the lead, 8 December: no step 8 draft started for some dates, nothing
  published for some dates, no event waiting or approved). Nothing moves; the guard above stays anyway.

### Rights

| What | Who |
|---|---|
| See the Special timetable tab and make one | anyone signed in by name |
| Open and change one | its teacher in charge; the Exams and Events committee |
| See every one (read-only) | the Timetable Committee |
| Approve, send back, withdraw, hand to another teacher | the Exams and Events committee (`exams` right, signed in with a password or Google) |
| Delete | teacher in charge (Draft); Exams and Events committee (not approved) |
| Approve exams | Timetable Committee in stage 1; Exams and Events committee from stage 2 |

### Left to the builder

- Where a special timetable is stored, as long as an older app never reads it as an exam or an event (a folder of its
  own, e.g. `DATA/specials/<id>.json`, is the plain way).
- How the laid-over model is made again (reuse what step 8 uses to remake a model after a change).
- The grid's look within the mockup's shape; phone width.
- How made-way lessons are carried to relief (rule 5), once relief's lesson keys are read.

## Review focus (most likely to bite)

1. A band lesson whose cells are changed for some of its classes only, and a three-period lesson with only some
   periods changed (rule 4), on the real timetable.
2. Relief planned for a lesson before a special timetable made it give way (rule 5), and the Telegram text for it.
3. A teacher at a special lesson whose main lesson elsewhere runs: relief gets the planned absence, and again after a
   main publish (rule 9).
4. A week half in one special timetable and half in another, for different levels, on the week grid and relief's week
   so far (rule 2).
5. The Exams and events tick lapsing: approval refused with a sentence that says why and who can fix it.

## Checks before handing over

- Every suite, including `--full` (test_typed and test_helper also fail on main, see PR #137's notes).
- The real timetable (a scratch copy, counts and hashes only): with nothing approved, every answer equals main 91b2599
  (relief for every teacher over 10 dates, `/api/day`, `/api/today`, `/api/status`) at the same timings; a made-up Sec 1
  orientation week laid on 4 to 8 Jan with copied and new lessons: counts of lessons per date, made-way lessons, relief
  planned absences, and the next week unchanged.
- An older app (91b2599) reads the data written.
- A browser walk on a made-up school: make, fill, send, approve as the committee, the main site in and out of the week,
  phone width, a main publish after approval.
- The names check on the branch before any push.

## For the lead at the deploy

- Tick **Exams and events** on the Admin page, with an end date, for the people who approve special timetables. The
  shared committee code does not approve them.
- Add **2027 Term 1** in Relief → Settings → School calendar (otherwise no January date is a school day).
- Delete the empty **Orientation Week** event and make it again as a special timetable.
