# A name used on two rows: said on its step, critical on step 9 (design)

Date: 2026-11-30. Asked by the timetable committee lead: "Why I cannot publish the timetable", then, after the cause was
found, "Yes, design it" to "the step 1 'room used twice' warning and a worded Publish error", and "Approved, plan it" to
the short design below. A small change.

## Intent

On 30 Nov the lead could not publish. Step 9 showed 0 critical mistakes and the Publish button was on; pressing it gave
only "Could not publish the timetable." The cause: step 1 (Venues) had Chemistry Lab 1 on two rows and Chemistry Lab 2 on
two rows (a committee member re-laid the Block C labs and left the old level-4 rows), and the timetable database that every
publish makes holds each room name once (`sqlite3.IntegrityError: UNIQUE constraint failed: rooms.name`). Nothing on any
step said so. The lead deleted the two old rows and published (30 Nov, 05:42 on the site).

The committee should be told where the mistake is made, as soon as it is made, and Publish should never fail without
saying why.

## What exists (main 5d92ff8)

- `ttgen/export.model_from_files` takes every row of step 1 (venues), step 2 (classes) and step 4 (teachers) as one room,
  class or teacher, with no merging. `ttgen/database.write_db` makes `rooms`, `classes` and `teachers` tables whose name is
  the primary key, so a name on two rows stops every export: Publish, the draft's printouts, the stored files made again.
  Students are safe: `write_db` skips a repeated ID, and step "Students" already warns ("this ID is on the list twice").
  Subjects are a dict by name.
- Step 1 adds rooms through a form that skips names already there ("That room is there already."), but a row's name box
  takes any name. Step 4's rename in Cards refuses another teacher's name; a typed name in the table does not. No step
  lists a repeated room, class or teacher name.
- The steps' lists of things to fix come from `issues()` in `static/app.js` (`add(list, row, text, hard)`, hard =
  critical). Combined-venue problems are said in the same words by the page (`VenueView.problems`) and the server
  (`ttgen/spec.venue_problems`, used by `ttgen/checks.findings`, which is step 7's Will it fit? and the skill's check).
- Steps 8 and 9 list the draft's warnings from `draft._build` (the timetable checked against the setup); `crit` marks the
  critical ones (`teacher`, `class`, `room`, `break`, `noteacher`, `notplaced`). Publish is off on the page while any is
  open and `draft.publish` refuses (`Critical`, 409, with the sentence). Nothing there looks at the setup's own lists.
- `app.draft_publish` turns only named errors into a sentence; any other error is a bare 500, which the page shows as
  "Could not publish the timetable." `/api/draft/printouts` already says "Could not make the printouts: {error}".

## Goals, non-goals, anti-goals

- Goal: a room, class or teacher name on two rows is a critical line on its own step (1, 2 or 4), on step 7's Will it fit?
  (and so the skill's check), and on steps 8 and 9, where Publish stays off and the server refuses with the same words.
- Goal: Publish never fails with only "Could not publish the timetable.": any failure says what went wrong.
- Non-goal: merging rows, or picking one of them, by itself. Non-goal: refusing a name while it is typed. Non-goal: other
  lists (subjects, bands, group codes, students), the on-page question box (a separate proposal, not approved).
- Anti-goal: a line that fires on something that publishes fine today. On the real setup (v1948) no room, class or teacher
  name repeats, even ignoring capitals and spaces; at v1944 the two Chemistry Labs would each have given one line.

## Approaches

- **A. Say it where it is made, and stop Publish with the same words** (chosen): the shared check finds it on every step
  that checks the setup; step 9 lists it as critical; Publish says any other failure in words.
- B. Keep the first row and publish anyway, with a warning: Publish works, but which row's seats, level or department is
  right is a guess, and the mistake hides. Rejected.
- C. Only a worded Publish error: the cheapest; the committee still learns at the last step, from a database message.
  Kept as the safety net inside A, not alone.
- D. Refuse a repeated name as it is typed: stops it at the start, but a swap of two names needs a moment where both rows
  share one, and a repeat already saved (or read from a workbook) would still go unsaid. Rejected.

## The design

1. **One check, page and server in the same words.** Names are compared as the app already cleans them (`clean_name`:
   spaces trimmed and run together) and ignoring capital letters. Blank names are left to the checks that exist.
   For each name on two or more rows, one critical line, given to every row that has it (so each row shows it):
   - step 1: `{name} is on {n} rows of step 1 (Venues): {where}; {where}. Each room needs its own name: rename or delete all but one.`
     where = the row's block and level and seats as given, e.g. "Block C level 1, 40 seats" (parts left out when blank).
   - step 2: `{name} is on {n} rows of step 2 (Classes): {level}; {level}. Each class needs its own name: rename or delete all but one.`
   - step 4: `{name} is on {n} rows of step 4 (Teachers): {department}; {department}. Each teacher needs its own name: rename or delete all but one.`
   `{name}` is the first row's name as written. The server's version lives in `ttgen/spec.py` beside `venue_problems`
   (so `checks.findings` and the skill's copy get it); the page's in the same file family as `VenueView.problems`, with a
   test that the two give the same lines for the same setup.
2. **Steps 8 and 9.** `draft._build` adds the setup's lines to the draft's warnings, critical, with a crit kind of their
   own (word: "Name used twice"), never answerable (no "Update step 5", no "Still met"). On step 9 each has a
   **Go to step N** button in place of "Show on step 8". Publish is off; `draft.publish` refuses with the sentence; the
   draft's printouts and its download refuse with the same sentence instead of the database error.
3. **Any other failure is said.** `draft_publish` catches what it does not name, logs it, and answers
   `Could not publish the timetable: {error}` (the error's own text, as the printouts do); the page shows the server's
   sentence. Nothing is published when it fails, as today.

## Left to the builder

The exact place of the page's twin (a function in an existing `static/*.js` module or a new small one), the warning key
(stable across fixes, e.g. by list and lowered name), how the line reaches step 8's warnings panel, the skill version bump
(the skill's `ttgen` copy changes), and tests: unit tests for the check (rooms, classes, teachers; capitals; blank names;
three rows), the page/server words test, a draft test that Publish and printouts refuse with the sentence, and a test of
the worded catch-all. A browser check on a scratch copy: a repeated room on step 1, its line on step 1, 7, 8 and 9, Publish
off, and gone after a rename. Counts on the real setup at the end: no line today.
