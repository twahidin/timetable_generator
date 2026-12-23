# My views: build notes

Built 2026-12-23 on branch `department-views` (from main 2e39084), subagent-driven: five build tasks, each built and reviewed.
Design: `docs/superpowers/specs/2026-12-23-department-views-design.md`. Plan: `2026-12-23-department-views.md`.

## Where things are

- `accounts/views.py`: the shape of a view, its checks (4 views, a name of 1 to 30 characters) and `rename`. Kept as `views` on
  the person's record in `accounts/people.json`.
- `accounts/renames.py` `moves`, and `_rename_in_views` in `app.py`: names that change at publish.
- Right `views` (`accounts/rights.py`): group hod or sh, signed in by password, Google or the hub.
- `GET` and `PUT /api/timetable/views`. `APP.views` on a head's `/timetable` puts in `static/myviews.js` and `static/myviews.css`.
- `static/myviews.js`: what a view picks, the drawing (no page access), the print sheets, and the tab, in that order.

## Rulings made during the build

1. The kept `/timetable` page is shared by all heads, so it holds only the flag. The views come by their own call.
2. An accounts file that cannot be read signs people out first (as everywhere), so the page usually sees a 401, not a 503.
3. A department change moves a name that is no longer on the timetable to the added teachers. Left among the ticked ones, it
   would empty the new department. Other ticks stay, and may narrow the new department.
4. Class rows are only for classes that the Levels and Classes choices keep: a lesson shared with 4B brings no 4B row when only
   3A is chosen.
5. The Week choice does not change the rows or the length of the days, so the page does not jump.
6. The narrowest period, 11.5 px, is for the screen. A printed sheet is drawn at its full size and shrunk as a whole.
7. In a special week a class row shows the lessons that the Classes tab shows.
8. A save that gets no answer in 25 seconds is given up, and the next change tries again.

## Known limits

- With the page open on two computers, the last change wins.
- A save given up after 25 seconds may still have been taken, so the warning can then be wrong until the next change.
- Two renames in one publish that hand a name on (B becomes C, then A becomes B): a view holding B then means the new B. The
  accounts work the same way.
- "The same person" renamed onto a name that already has its own sign-in: the new sign-in's own views stay and the old
  account's views go with it.
- On class rows a long teacher's name is cut to its first letters; pointing at the lesson gives it whole. A word of 13 or more
  letters in a narrow teacher-only period can lose its end.
- Start times print at about 5.3 pt, and at about 4.5 pt when a day runs to period 25.

## Checked

- In a browser, on a made-up school (24 teachers, 12 classes, 26 periods): every control but a Levels tick; a second head sees
  none of the first one's views; a plain teacher has no tab; 1366 and 375 px wide, light and dark.
- PDFs by headless Chrome: 17 rows 2 pages, 18 rows 4, 12 classes 2, a day to period 25, and from the dark theme. A class
  timetable prints as it did.
- On the solved October timetable (402 lessons, 52 teachers, 16 classes; counts only): the coloured lessons equal the Lessons
  tab's for all 11 departments, by teacher and by class; the whole school is drawn in under 0.05 s; a start time is missing
  only on 16 of 852 lessons, when every class is shown at 1366 px.

## Not tried

- The newest timetable (the file was out of reach), Safari and Edge printing, and a real print window.
- The branch `names-in-google` changes some of the same files. Whichever merges second brings `main` in and runs the suites again.
