# Two tabs: Exam Timetable and Special Timetable

Asked by the lead on 11 December 2026, after special timetables (PR #138) went live: "should I have two menu Exam Timetable
and Special Timetable, both are created by two different groups and the button create exam timetable only versus exam and
event timetable which can be confusing". Approved the same day ("Yes, two tabs").

## Why

- The top bar's one tab, "Create Exams and Events Timetable", is out of date: events are gone, and its button makes exams only.
- Two groups of people use it. Exams are made by the people with Exams and events ticked. Special timetables are made by any
  teacher.
- **A fault in stage 1:** a teacher has no link to /specials. The switch under the page title is drawn only for two or more
  pages, and a teacher has one there.

## Approaches

1. **Two tabs (chosen).** Each group finds its own page, and a teacher's link no longer hangs on the switch.
2. Rename the one tab. Quicker, but a teacher still has no link.
3. Draw the switch for one page too. Gives the link, but under a tab called "Exam duties", where nobody would look.

## The design

| | Exam Timetable (`/exams`) | Special Timetable (`/specials`) |
|---|---|---|
| Who sees the tab | the `exams` right and the `committee` right; everyone else signed in by name keeps "Exam duties" | everyone signed in by name, and the `committee` right (read only); never a shared head, teacher or student code |
| The switch | Exam timetable, Plan with AI, Exam settings | none (one page) |
| Waiting count | exams waiting, for the `committee` right | special timetables waiting, for the `exams` right |
| Page title | Exam timetable | Special timetable |
| Home tile | Exam timetable | Special timetable |

- Home and the bar keep the same order: Special timetable comes right after the exams one.
- `GET /api/topbar`: `waiting` is `{"exams": n}`, `{"specials": n}`, both, or null when this session has neither right.
- Whoever may open /specials has a tab that leads there. A test holds this for every kind of sign-in.

## Not changed

- The one **Exams and events** tick on the Admin page: it still makes exams and approves special timetables.
- Who approves exams (the Timetable Committee until stage 2), the addresses, the pages' own working, and History's
  "Exams and events".
