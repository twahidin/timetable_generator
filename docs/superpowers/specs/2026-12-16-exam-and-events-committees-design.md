# Exam committee and Events committee: two ticks in place of one

Approved by the lead on 2026-12-16 ("Approved, plan it"), as laid out in the conversation. Base: main b1aa246.

## Why

Two different groups do the two jobs. One tick, "Exams and events" (with an end date), gives both today: the exam pages, and
changing and approving every special timetable (special timetables replaced events, PR #138). The lead wants to give each job
to its own people.

## What changes

| | Exam committee | Events committee |
|---|---|---|
| Stored as | `extras.exams` (as today) | `extras.events` (new), an end date or nothing |
| Right | `exams` (as today) | `events` (new) |
| Opens | Exam Timetable, Plan with AI, Exam settings | every special timetable, to change |
| Does | plans exams and tests | approves, sends back, withdraws, hands over special timetables (password or Google sign-in, as today) |
| Top bar count | none (as today) | Special Timetable waiting |
| Sees the whole published timetable | yes, until its date | yes, until its date |

- Each tick has its own end date, ends at midnight school time after its last day, and its ending is written in the History.
- The Admin page: two ticks with dates in the Edit panel, two chips in the Committees column ("Exam committee · to 3 Jan 2027",
  "Events committee · to …"), two choices in the Committee filter and in Add to / Take off a committee. "No committee" means none
  of the four.
- Words teachers see on special timetables say "the Events committee" where they said "the Exams and Events committee".
- The Home tile "Special timetable" says "Until <date>" for an Events committee member, as the exam tile does.

## What does not change

- The Timetable committee: opens the exam pages, approves exams, only reads special timetables.
- Teachers make their own special timetables.
- Old events (made before special timetables) stay on the exam pages with the `exams` right. My call: that code is due to come out.
- Plan with AI, Exam settings and every `@need("exams", ...)` route.

## People ticked today

A stored record whose extras has no `events` key is from before the split: it is read as `events` = its `exams` date, so everyone
ticked today has both and nobody loses access on the deploy. The record is written in the new shape at its next save. An admin
unticks what a person should not have. The daily tidy ends both on such a record.

Put back of a History line from before the split whose field is `exams` restores both ticks. Lines written after the split
carry a mark (`split: true`) and restore only their own field.

Rolling back to an older version is safe: it keeps the `events` key untouched and reads `exams` as before.

## Approaches

1. **A second dated tick beside the first (chosen).** `exams` keeps its name and meaning for the exam pages, so about fifty
   routes and their tests are untouched; only the special timetable checks move to `events`.
2. Rename both (`exam`, `events`) and convert every record. Cleaner names, but every exam route, test and old History line
   changes for no gain.
3. One tick with a choice inside it (Exams / Events / Both). Fewer boxes on the page, but one end date for both jobs and
   harder to filter and to change for many people at once.

## Left to the builder

The exact sentences, kept in the app's plain style; where the date boxes sit in the panel.
