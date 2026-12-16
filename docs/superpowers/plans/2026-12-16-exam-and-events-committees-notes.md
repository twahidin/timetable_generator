# Exam committee and Events committee: build notes

Built 2026-12-16 on branch `committee-split` (from main b1aa246), subagent-driven: four tasks, each built and reviewed, one
whole-branch review, one fix wave and one guard fix. Head 942be9c. Every suite passes on it (95 test files, and
`tests/smoke.py --full`: 108 checks).

## What it does

- `extras.exams` (right `exams`) is the **Exam committee**: Exam Timetable, Plan with AI, Exam settings. Unchanged.
- `extras.events` (right `events`) is the **Events committee**: changes every special timetable; approves, sends back, withdraws
  and hands over with a password or Google sign-in; gets the Special Timetable waiting count; the Home tile says "Until <day>".
- Each has its own end date and ends on its own; each ending is its own History line.
- A stored record with no `events` key is from before the split and is read as `events` = its `exams` date.
- The Admin page: two ticks with dates, two chips, two filter choices, both in Add to / Take off a committee.

## Rulings made during the build

1. The builder wrote the Put back and special-timetable tests from the cases the plan stated in words.
2. Local commits per task, nothing pushed (the lead chose the subagent build; push, merge and deploy each need their own word).
3. `people.migrate` (the one-shot move of the old exams committee list) gives a moved person both ticks and its line reads
   "Exam committee and Events committee until …". It has already run on the live site, so this matters only on a fresh install.
4. The browser check was done by the controller, not a builder.
5. Put back of a History line from before the split (no `split` mark, field `exams`) restores both ticks, but leaves Events
   alone when any later History line changed that person's Events, or when Events no longer holds the line's value. Lines
   written after the split restore only their own field.
6. The whole-branch review's fix wave introduced a crash on a malformed later History line; it was fixed in one more small
   commit (942be9c) with a test, read by the controller, not sent to a third reviewer.

## Checked in a browser

On a scratch server with the sample school and four made-up password accounts (code as of 1ab6fba; the two later commits
change Put back, the old list's move and words only):

- The Committee filter lists Exam committee and Events committee.
- Edit panel: Events committee ticked, the date typed key by key; it saved at the whole date, focus stayed, the chip and the
  "What this gives them" line appeared.
- Add to a committee, Exam committee: "Pick the last day first." with no date; with a date the preview line, the chip and
  a History line.
- Events teacher by password: Exam duties only, no exam pages, "1 waiting" on Special Timetable, opened and approved the
  waiting special timetable.
- Exam teacher by password: Exam Timetable and Exam settings, tile "Until 28 Feb 2027", no waiting count, no special
  timetable listed, the special timetable 404, send-back refused with the Events committee sentence.

Not tried in a browser: unticking, Take off a committee, Add to a committee for Events, a record from before the split,
Put back on the History page, a narrow window, a personal-code sign-in. The tests cover each of these on the server.

## To tell the lead when it goes live

- Everyone ticked "Exams and events" today has both committees with the same end date. Untick, per person, the one they
  should not have.
- An Events committee member sees the whole published timetable, as the old tick allowed.
- A head cannot reset the password of someone on either committee.
- Ticking the second date box while the first is still empty closes the first (nothing was saved, so nothing is lost).
- Rolling back to an older version: the file still works, but the older version follows the exam tick for special
  timetables again, so exam-only people would approve them and events-only people would not.
- After the deploy, check by hash that `static/admin.js` and `static/adminview.js` are served.

## Left as they are

`_tiles`' one-line conditional; the `dateOpen` single pending box; one filter assertion sitting in the "none" test.
