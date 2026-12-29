# My views: a department on one Odd and Even week page

Date: 2026-12-23. Status: approved by the lead on 2026-12-23. Nothing is built.
Mockup: `2026-12-23-department-views-mockup.html` (made-up names).

## What was asked, and why

A head of department wants a page of their own that shows the department's lessons for the Odd and Even weeks, with chosen
teachers, classes or levels, and up to four such views kept. The reason: not to scroll through one teacher or one class at a time.

Decided by the lead: a row for each teacher or class (not one shared calendar); periods and times shown on the page; teachers
from the whole school can be added to a view; a way to print a view or keep it as a PDF (added after the approval).
Everything else below is Claude's proposal, shown in the mockup or listed at the end.

## Approaches

1. **A new tab, "My views", on the published timetable (proposed).** The page already holds every lesson, so choosing is instant,
   and special timetables and the sign-in rules already work there.
2. **Add to the Lessons tab.** Less to build, but that tab has a dozen filters and three looks already, and everyone uses it.
3. **A separate page.** The most freedom, but it would repeat the timetable's drawing and its rules about who sees what.

## What it does

**The page.** Tabs along the top, one for each saved view, then "+ New view" until there are four. A new view starts with the
head's own first department (the first in the list if theirs is not there, or they have none), a row for each teacher, and
everything chosen. Below: the view's name, Department, One row for each
(Teacher or Class), Week (Both, Odd or Even), Teachers, Levels, Classes, and Delete view. Department is one department or Whole
school. Levels and Classes each take many choices; none ticked means all.

**Teachers: the whole school.** The list holds every teacher, under department headings, the view's department first, with a box
to find a name. Ticks inside the view's department narrow it (none ticked there: all of it). A tick in another department adds
that teacher. The button says which, for example "All of Mathematics + 2 added". With Whole school chosen, none ticked means
everyone.

**The grid.** Odd week, then Even week; Monday to Friday side by side. Above each week: a Time row (hours) and a Period row
(the timetable's own period numbers). Each weekday ends at the last lesson on it, in either week. A period is
never narrower than about 11.5 pixels; when the days do not fit, the grid scrolls sideways. The names and the Time and Period
rows stay in sight while scrolling. Breaks are striped, as on the other pages.

**A lesson's block.**
- Teacher row: class, subject short name, start time. Several classes together: the first, then "+2".
- Class row: the teacher's short name, subject short name, start time. Several of the department's groups at once share the
  slot as one block that says how many.
- A click opens the lesson box the other tabs use: full names, start and end time, room, and now the period numbers.
- A start time or subject that does not fit is left out, never cut in the middle. A long teacher's name on a class row is cut to
  its first letters; pointing at it or clicking gives the full name.

**What is chosen.**
- A lesson belongs to a department by its subject, as on the Lessons tab. The department's teachers are those who teach one of
  its lessons and those whose own department it is.
- For an added teacher, all their lessons count, whatever the subject.
- A lesson is in colour when it fits every choice. Every other lesson on the row is grey, so a blank space means free.
  Where a coloured and a grey lesson share a slot, the coloured one is on top.
  Teacher-only periods are grey too, with their name in the box.
- Class rows: only classes with a coloured lesson. Teacher rows: only teachers with one, except that a teacher ticked by name
  always has a row.

**Saving.** Each change is saved at once to the person's own record, with no Save button. If it cannot be saved, the page says so
and keeps the choices on screen. If the views were changed somewhere else since they were read (another computer, a rename at
publish, another person signed in), the change is refused, the views are read again, and the page says so. A view keeps the choices, not the lessons, so it follows each newly published timetable and any
special timetable in use that week.

**Who.** HODs and SHs signed in by name (password, Google or the hub), whatever other committees they are on. Each sees only their own views and may choose any
department, since they already see the whole timetable. The shared heads' code has no person behind it, so it does not get the tab.

**Names that change.** A teacher renamed as "the same person" at publish is renamed in every saved view. A teacher, class, level
or department no longer on the timetable is shown in the list as "not on this timetable" and can be unticked. It is not removed
silently, and a view whose choices have all gone shows a sentence, not the whole department.

**Print or save as PDF.** One button beside Delete view opens the computer's print window, where Save as PDF is one of the choices.
A4 landscape, in colour, one week to a sheet, at most 17 rows a sheet; more rows go on to further sheets, each with the week, Time
and Period headings again. The view's name, "Printed" and the date, and the count line are at the top of each sheet. It prints
the weeks the view shows. Tried on the mockup: 17 rows fit one A4 sheet and can be read.

**Phone.** The grid scrolls sideways with the names fixed. No separate phone layout.

## Not included

Sharing a view with someone, a PDF made by the server, changing lessons from it, views for teachers or the committee,
Saturday or other new filters.

## For the builder

- Page: `ttgen/timetable_page.html` (and its identical copy under `skill/`); a new tab key in `TABS_ALL`. Reuse `L`, `STAFF`,
  `deptOf`, `short`, `tshort` and the lesson box. The tab's own code is in the app (`static/myviews.js`), so the skill's page only
  gains the few lines that show the tab, and its version stays.
- `/timetable` keeps one page for each kind of viewer (`pub["views"]`), so a person's views must never be written into it, and
  the tab needs its own kind of page or must be shown only after the server answers.
- Store in the person's record as `views` in `accounts/people.py`: add to `_defaults` and `_clean`, carry in `join`. A rename must
  also change the teacher's name inside other people's views, also when the teacher has no account of their own.
- Two calls: read my views, and save my views (whole list). The server takes the person from the sign-in, never from the request;
  it refuses anyone else, more than four, a name over 30 characters, and lists that are too long or not text.
- Saving a view is not written to the History: it changes nothing for anyone else.

## How we will know it works

- Tests: each filter alone and together; an added teacher; Whole school; grey and coloured; four at most; one person cannot read or change another's; the shared
  code is refused; a rename; a name that has gone; an unreadable accounts file changes nothing.
- On the school's real timetable, counts only: the largest department (17 teachers) and the whole school are drawn quickly, and every coloured lesson agrees with the Lessons tab for the same choices.
- By eye at 1366 pixels wide and at phone width.

## Known limits

- Tall: the largest department is one laptop screen a week. All 32 classes are about two screens a week, and the whole school's 99
  teachers about six; the Week switch, Levels and Classes shorten this.
- Wide: the school's day has 26 periods. The mockup ends the days at 3.10 and Friday at 12.50, and then almost fits a 1366-pixel
  laptop, with a small scroll. One later lesson on a day makes that day wider for the whole page.
- Most teachers' short names have 5 to 9 letters, and a 40-minute block holds about 4, so many names on class rows are cut.
- About half the setup's lesson rows are shared by several classes, so "+2" and the like will be common on teacher rows.
- These counts are from the October copy of the setup in the project. The newest timetable must be counted before the build.
