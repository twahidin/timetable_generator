# Study periods: design

Approved by the timetable lead on 2026-12-27 (short design). Points marked "my call" were settled while writing it down.

## Why

Some students are free while the rest of their band has a lesson. The school wants that time shown as time to study on their own, with no teacher and no room.
In the newest timetable no class is free as a whole between lessons: the free students are teaching groups inside a class (the G3 English group while the G2 groups have English).

## What it does

- **Step 6, Teachers tab, under Teacher-only periods:** a "Study periods" list. A row has a name, the classes, the teaching groups (none = the whole class), the week, the days, and From and To. No teacher, no place.
- **The setup workbook** has a "Study periods" sheet that reads back the same.
- **Class and student timetables** (page, phone day list, PDF, Excel, a student's own page, Build my timetable) show a light box, "Self-study", with the groups and the times. A student sees it only if it is for them.
- **Checks:** a lesson of those students at that time gives a warning on step 8. It never stops publishing.
- **Not touched:** loads and period counts, relief, rooms, Who's free, teachers' timetables, the solver.

## Settled while writing (my calls)

- A row may name several groups: students of one subject level can be spread over a few groups.
- **A lesson wins over a study period.** Where a group (or the whole class) has a lesson then, the box is left out for it. This also covers a special timetable's week. A student in two groups, one with a lesson then, sees the lesson, not the box.
- **A group is free when at least one of its students in that class has no lesson then.** Where the setup lists no students for it, the lessons of the group and of the whole class decide. When nobody is free, there is no box and step 8 warns.
- **In a row for several classes, a group counts only for the classes that have it:** those with a listed student in it or one of its lessons on any day. A group with no student and no lesson anywhere counts for every class of the row, so it does not disappear without a word.
- Step 7 lists a row that is not filled in properly as a warning, never critical. Such a row shows nowhere.
- A row whose time is wholly outside the school day shows nowhere, and step 7 says so.
- Step 8's board does not draw the box; its warning list does the work.
- Only the committee changes the list, as with Teacher-only periods.
- A changed list reaches the published timetable at the next publish.

## Failure would be

A "No teacher" mistake, a changed count, a teacher marked busy, a student seeing another group's study period, or a setup with no study periods changing in any way.

## Approaches

1. **A list of its own (chosen):** nothing that reads lessons can be affected.
2. A lesson marked "no teacher needed": reaches loads, relief, Re-fit and the critical checks.
3. Label every gap automatically: the school could not choose who gets it.

## Not in this work

Entering the school's own rows: the committee does that on step 6.
