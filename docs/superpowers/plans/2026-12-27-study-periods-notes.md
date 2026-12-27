# Study periods: notes on the build

Design: `../specs/2026-12-27-study-periods-design.md`. Plan: `2026-12-27-study-periods.md`.

## What was built

- **Step 6, Teachers tab, "Study periods":** a list of rows (name, classes, groups, week, days, from and to). No teacher and no room. No groups means the whole class.
- **Class and student timetables:** a light grey dashed box, on the page, the phone day list, the PDFs and the Excel file. A class sees the groups that are free. A student sees only their own.
- **Step 8:** a warning, never critical, for each class or group that has a lesson then. The lesson shows and the box does not.
- **Setup workbook:** a "Study periods" sheet, both ways. Skill version 2026-11.14. A setup without the list keeps its configuration ID.
- **Shared editing and History** know the list.

Also changed, because the browser check found it: a time could not be typed into the time boxes of step 6 (study periods, and the older teacher-only periods and block-outs). The page was redrawn at the first digit. It is now redrawn when the last time box is left.

## Decisions made while building

- A group counts only for the classes that have it (a listed student or a lesson). The plan missed this: a row for two classes named every group on both.
- The options page works the boxes out before it takes the students away, so every reader sees the same boxes.
- The "One page" map of lessons leaves the boxes out.
- Step 5's message about renumbered codes counts the study periods that name them. Nothing is changed for the person.
- Step 8's helper says it has no suggestion for these warnings.

## Known limits

- The board and Re-fit do not look at study periods when they choose a place. The warning comes afterwards, in the list.
- On a chosen date, a study box is not crossed out when an exam or event stops the day's lessons.
- Two people adding a class or group to the same row at the same moment: the last one wins (the same as teacher-only periods).
- The legend names all the row's days, also for a student who has a lesson on one of them. The boxes are right.
- A group with no listed student and no lesson in the timetable shown counts for every class of its row.
- A typed Keep code, and deleting a row in step 5's Table view, renumber codes without a message (as before, for rules and students too).
- Other time boxes (school start, recess window, "Lessons end by", the choices form) redraw in the old way and probably cannot be typed into digit by digit. Not changed here.
- A page with the dark theme chosen prints dark, as its lessons do.

## What was tried

- On the school's newest setup and timetable, read only, counts only: eight asked-for times. Seven gave boxes, one gave none and a warning for each of its two classes. No new critical mistakes, all other warnings and all period counts the same, under 10 ms each.
- In a browser, on a scratch server with the sample school: adding a row, days, typed times (with real keys, Tab, a click from one time box into another and onto a day), taking a class off, Undo, removing the row, the two step 8 warnings, publishing, a class and a student at desktop width, the phone day list, light and dark. The classes and groups were chosen through the browser tool's form filling, not the open drop-down.

Not tried in a browser: a student signed in with their own code, the Excel file opened in Excel, printing from the page, two people on step 6 at once, the clock picker, the step 5 message, the helper's sentence. The first, second, sixth and seventh have tests.

## Tests

All 113 test files pass on the final code, and the slow `--full` runs of smoke, fixes, combined and staff periods. Two slow runs fail, on `main` (7b66205) as well:

- `test_helper.py --full`, on some runs: the timetable is solved afresh each time, and the helper can offer a swap of two lessons of the same subject and class, which does not clear the warning.
- `test_typed.py --full`: the secondary sample's solve does not finish in the time given.
