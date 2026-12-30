# A special timetable from an Excel sheet: design

Written 31 December 2026 for the lead. Branch `special-upload` from main 63619d0. Made-up names only.
Status: waiting for the lead's approval. Changes `2026-12-08-special-timetable-design.md` where "What this reverses" says so.

## Why

The lead finds making a special timetable hard: the page has a row per class and takes one lesson at a time. Schools plan such
days on a sheet: time down the side, a column per level, a block per activity. One orientation sheet (three days, four levels, 31
classes) needs about 202 hand-made lessons today, 19 of its 63 activities sit on the usual recess or lunch and are refused,
and an activity in several places cannot be entered.

The first use is orientation, Mon 4 to Wed 6 Jan 2027. It must be uploaded, checked, approved and showing before Monday.

## What the lead decided

1. Any teacher should find it easy to make a timetable for certain levels and classes (30 December).
2. For Monday: the upload and the recess fix first, the planner after (31 December, "Yes, by Monday").

## Goals

- A teacher fills a special timetable from a sheet like the lead's, checks it on one page, and sends it for approval.
- An activity can sit on a usual recess or lunch, and recess can be put at another time.
- "Own classrooms" gives each class its home room and its Class Parents without typing.
- An activity can be in several places at once.
- With no special timetable approved, every answer is what main 63619d0 gives.

## Non-goals (this stage)

- The planner (draw blocks on a levels-by-time page). It is stage 2, with its own design and a clickable mockup first.
- Anything outside the timetable's day (07:40 to 16:20): an evening for parents stays out.
- Lessons that start or end off the 20-minute periods.
- Reading the sheet with AI. Approval, rights, relief and Telegram work as they do now.

## Anti-goals (failures even if it works)

- An activity on the sheet is left out and nobody is told.
- An upload changes what is already approved without a new approval.
- A class loses its usual recess and gets no other, and nobody is told.
- A guess (a place, a level, a class) is saved as if the sheet had said it.

## Approaches

- **A. Upload first, planner after (picked by the lead for Monday).** A reader turns the sheet into the special lessons the app
  already has. Least new page; gives the exact programme by Monday. Changing a block means changing the sheet and uploading
  again, or editing lessons one by one on today's page.
- **B. Planner first.** The better page for the long run, but the most new screen, and the one the lead most needs to try
  before it is built. Too much to get right before Monday.
- **C. Enter this one sheet by script.** Fastest for Monday, but still needs the recess change, and helps no other teacher.

## The design

### Fill from Excel

On a special timetable's page, for whoever may change it: **Fill from Excel**. It takes an .xlsx and answers with the check
page. Nothing is saved until **Put these in**.

**What it reads.** On each visible tab, a table with a heading row holding "Time" and level names, a date above it, times like
"0800 - 0820" down the side, and activities in the cells. A merged cell is one activity for its whole length. "Sec 4/5" reads as
the levels the timetable has. More than one tab with such tables: the person picks the tab. Notes beside or below are not read.

The lead's sheet, for the reader and its made-up test copy: one tab holds three days one under another. A date row ("4 JAN MONDAY
2027") sits above each day's heading row. The Time column comes twice (before the first level and again after it). Every row is 20
minutes except the first (0730 - 0800). An activity shared by levels is written again in each column, never merged across.
Places are in square brackets or after "@", sometimes on the second line. A cell with neither has no place, and the check page says so.

**Each cell becomes an activity:**

| Sheet says | Becomes |
|---|---|
| first line, less the place | the name |
| "[Hall]", "@ Hall" | that venue, matched to the timetable's venues whatever the capitals |
| "[CCE Classes]", "own classrooms", "in CCE Class" | own classrooms: one lesson a class, in its home room, with its Class Parents |
| "[Hall / Studio / Gym]" | all of those places |
| "Recess", "Lunch" | a break |
| same name, place and time in several levels (not own classrooms) | one activity for those levels |
| blacked-out cells after the last activity | school ends there for that level |
| the assembly before the first lesson | nothing: it is on every day already |

### The check page

Laid out like the sheet: a tab per date, time down the side, a column per level. Above it, what needs a look:

- a place that is not a venue ("West Room"): pick one or more, or leave it with no room;
- several places that may mean a choice ("Gym / own classrooms"): pick;
- class names inside the text ("1E, 1F / 1A-1D"): kept as text; the activity is for the whole level;
- a time that does not fit the periods, a date that is not a school day, a level the timetable does not have: listed as left out;
- two activities in one place at once: named here. They can be put in, but not sent until sorted, as now;
- a class with no break at all on a date;
- for own classrooms, a class with no home room or no Class Parents (its lesson goes in without), or sharing either with another class.

Clicking an activity changes its name, places and who is with the class: **Class Parents**, named teachers, or nobody. Own
classrooms start with Class Parents, everything else with nobody. The page says that a teacher on no activity shows as free, so
relief may pick them; **Class Parents are with their classes for everything** sets every activity but breaks.

**When school ends.** Cells blacked out after a level's last activity mean its students go home then: the rest of that day is empty
for those classes, after-school lessons too. The check page says it for each date and level ("Sec 1 go home at 13:40") and
offers *Normal lessons carry on* instead. Where the sheet has blank cells after the last activity and no black, the person must
choose. A blank gap between two activities is listed; normal lessons run in it unless the person picks "nothing".

**Put these in** starts the sheet's dates afresh for the classes of its levels: what was put there before, by upload or by hand,
goes (the page says how many), every cell goes back to the main timetable's lesson, then the activities, breaks and
dismissals are laid. So an activity taken off the sheet gives the main lesson back. Time before the first activity stays as on the main
timetable. Other dates, and levels not on the sheet, are not touched.
Dates or classes the special timetable does not cover are named, and the button is off until its Change form covers them. Uploading a changed
sheet again does the same; the choices made on the check page are kept for an activity with the same date, level and name.
On an approved one this makes Changes waiting only when sent, as an edit does now.

### Breaks (what this reverses)

The 8 December design said breaks and recess cannot hold a special lesson. Now:

- A special lesson may sit on a usual recess or lunch (codes R and U) of its classes. Never on assembly (F) or after that
  level's usual day ends. An activity that starts in assembly and runs on begins after it; one past the end is left out. Both are listed.
- A special timetable can hold a **break**: Recess or Lunch, classes and a time, no teacher and no room. It is not a lesson: nobody
  needs relief for it.
- On the laid-over day, a class's breaks follow: a period with a special lesson is lesson time, a period with a placed break is a
  break, and everything else is as on the main timetable. A usual recess with nothing put on it stays a recess.
- Classes' and students' pages, PDFs and the phone show the breaks that way. A teacher's or room's page must not draw the usual recess
  over a special lesson; it does not show a moved recess.
- The line on those days no longer says "The rest of the day is the main timetable." for a class that goes home early.
- The page's own lesson form gets the same freedom and a "This is a break" tick.

### Several places

A special lesson holds a list of places; one that is a combined venue counts as its rooms. Every place is counted on its own: in the
clash checks here, on each room's page, and in the hub's room booking, where a combined venue holding one of them is taken too.
Pages show the places joined ("Hall / Studio / Gym"), but that joined name is never a room of its own in a list, on a room page or to the hub.
A list of places means all of them; the person is asked only when "own classrooms" is one of the list.

### Rules kept

A class, teacher or room in two special lessons at once is still refused at Send. Approval by the Events committee, the
fingerprint, Withdraw and History are unchanged.

## For the builder

- `rules.lesson_slots` answers "is this lesson time"; add a second answer for "may a special lesson go here" and use it in
  `space`, `_check_cells`, `refusals`, `overlay._special_lessons`, `review` and `checked_again`. "Start empty" must not mark an
  untouched recess as an empty lesson period.
- The laid model needs its own `cgrid` for touched classes on the laid cycle days (copy; never change the main model's). Today's
  live `cgrid` is empty, so start from the level's grid. `check_model` reads the level's grid and would call these lessons
  "in a break": it must read the laid day. Others that draw breaks from the level's grid: `_codes_for`, `timetable_page.html`,
  `students.py`, `relief/day.py` (`_end`). `ttgen/` and `skill/.../ttgen/` hold the same files; change both.
- Several places: `rules._rooms` looks a name up in the main model's `room_parts`, and `overlay._model` adds an unknown room with no parts, so
  a joined name alone would miss clashes. `hubrooms.py` and `exams/seating.py` read the laid model too.
- Teacher and room pages draw breaks from the level's grid, never `cgrid` (`export.py`, `timetable_page.html`).
- The new parts of a record (break, rooms, check-page choices) must leave an older app reading it safely: `room` stays a string,
  a break has a name and no teacher.
- The reader is a pure module over openpyxl, with a size and cell limit; the file is not kept.
- Period times come from `exams.days.bounds`, never from `model["times"]`.

## Checks before handing over

- Every suite. New tests on a made-up workbook of the same shape.
- The lead's real sheet, on a scratch copy of the live data, counts only: all 63 activities are in or listed; exactly two place
  clashes, both in the hall on the Wednesday; about 202 class
  lessons; no main lesson lost outside the space; the Thursday, the Friday and the next week unchanged.
- With nothing approved: the snapshot test and timings hold.
- A browser walk on a made-up school, computer and phone: upload, check, put in, send, approve, a class's, a teacher's and a
  student's day, Withdraw.

## If time runs short

Everything must be on the live site by Saturday 2 January, evening, so the lead has Sunday to check and approve. First to drop:
choices kept between uploads, then changing an activity on the check page (today's lesson form does it). Never dropped: the list
of what was left out, breaks, own classrooms, several places. If the page is not walked through in a browser by then, the same
reader fills the existing draft by script, with the lead's word, and the page follows.

## Going live

0. **Nobody holds the Events committee tick on the live site today (31 December), so nobody can approve.** An admin gives it, with an
   end date, on the Admin page.
1. Merge, then deploy (the service does not deploy by itself).
2. The lead opens the existing empty Orientation Week draft (4 to 8 January, whole school, normal lessons kept), uses Fill from
   Excel, checks it, sends it, and it is approved by someone with the Events right signed in with a password, Google or the hub.
3. Way back: Withdraw puts the main timetable back at once.

## My calls, for the lead to correct

- No teacher is put on hall activities unless the person says so.
- Breaks show no teacher on duty.
- Owners listed on another tab are not read.
- Blacked-out cells mean students go home.
