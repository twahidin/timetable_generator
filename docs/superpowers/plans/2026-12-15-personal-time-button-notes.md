# Personal Time button: notes

What was decided while building the "Give every teacher Personal Time" button on step 6, what it does not do, and what
was not tried in a browser. The plan is `2026-12-15-personal-time-button.md`, the spec
`../specs/2026-12-15-personal-time-button-design.md`.

## Where the code is

- The rule is `personal.py` in the repository root, beside `draft.py` and `sync.py`. It was first written as
  `ttgen/personal.py`, but `ttgen/` must stay file for file the same as the skill's copy (`tests/test_rules.py`), and
  the spec asks for no new skill version.
- The routes are in `app.py` (`/api/personal-time`, `/choose`, `/save`). The page is `static/staffperiods.js` (helpers)
  and `static/app.js` (the card, the panel and the folded group).

## Rulings

The rule:
- "Also the teachers with no hour" (missing) = the clash handling, plus an hour for every step 4 teacher with no usable
  Personal Time row.
- A Personal Time row with a hard fault (no day, bad times) is kept as it is. It is not counted as an hour and not
  listed as a clash, and its teacher counts as having no row.
- A row that names a teacher no longer on step 4 is removed under every mode, and listed as "not on step 4".
- A teacher with no possible hour is named in the panel. Their rows stay as they are and are not counted.
- A teacher with several rows under "Only the teachers whose hour now falls on a lesson": only the rows that clash are
  chosen again, for the weeks they covered. The other rows stay.
- When several reasons apply, the first one is given: lesson, not available, teacher-only period, not lesson time. A
  row partly outside the school day, or on a weekday the school does not have, is "not lesson time".
- Rows are matched to picks in order. A pick equal to its row is left out. Extra rows are removed and extra picks are
  new rows.

The routes:
- A wrong right answers 401 "Please sign in again.", as every other route of the app does. The plan said 403.
- The source line keeps the app's own date with the year ("15 Dec 2026, 4.02 pm"), as steps 8 and 9 write it.
- A save with nothing to change answers 200 with "Nothing to change." and writes no History line.
- The sentence counts each teacher once: the teachers in the picks plus the teachers of removed rows. It says "Gave"
  only when no Personal Time row existed before.
- The proposal is never read from the page. The save works it out again on the setup as it is under the store's lock,
  and it also checks the timetable's stamp there, so a step 8 fix landing at the same moment is refused.
- Remove all needs no timetable: its stamp is the setup's version, plus the timetable's when there is one.
- A setup the rule cannot read (step 0's period minutes blank, a start time not written as a time) answers 400 with
  step 8's sentence "Could not read the files: …" on the card's check and on Choose. The save is not covered (see
  Known limits).
- A Put back of a Personal Time save is one History line, "Put back: " and the sentence. Putting that back again says
  "Put back: " once.

The page:
- The first run sends "Everyone afresh". After that, Choose again opens on "Only the teachers whose hour now falls on a
  lesson", even when that number is 0. Save these hours is then off and the panel says "Nothing to change."
- With rows and no timetable, the card gives the teacher count alone and offers Remove all.
- "Publish again on step 9 for teachers to see it." is always on the card once there are rows.
- In the list, a week stands before its own day on each side of a change ("Even Mon 8.00–9.00 → Odd Tue 9.00–10.00").
  Times are written without am or pm, as the spec's sketch is.
- Save and Remove send their own client id, so the rows arrive on every tab, this one too, as another person's change.
  The page's Undo never holds them; History's Put back does.
- Leaving and coming back to the Teachers tab closes an open panel, since it may be out of date. Whether the folded
  group is open is kept. A head can open the group but not change anything.
- When the page cannot send its own changes first, it says "Your changes could not be sent yet, so nothing was asked.
  Try again in a moment." Other words of the builder's own: "Choosing…", "Working…", "Could not check Personal Time: …".

## Known limits

- A teacher who has a possible hour in one week only (a two-week school) gets that one hour, is counted as given an
  hour, and is named nowhere. It needs a teacher with no free hour in a whole week, so it is rare.
- The proposal works out how many teachers' hours change, and the panel does not show it.
- Rows that will be removed (a teacher's second row under Everyone afresh) are not named in the list. Rows of teachers
  no longer on step 4 are only counted, and the first choice's count includes them.
- After the stale refusal ("Choose again."), the panel has no button of that name. The card's Choose again button asks
  again.
- The folded line does not show that a row inside it has a fault. "Things to fix" does, and opens the group.
- A row with `depts: {}` counts as Personal Time in Python and not in the page. No path writes it.
- Opening the Teachers tab now builds the draft's model, once for each setup version, and Choose asks for the check and
  the proposal together. Not timed on the real school.
- The save route still answers a server error when the setup cannot be read (period minutes blank) at the moment of
  saving. Choose fails first in that case, so the page does not normally get there.
- The draft's source follows renamed teachers through existing code (`ttgen/export.py`), which this work does not test.
  The published source is tested.
- Department "Keep free together" times and the relief settings are not read (a non-goal in the spec).

## Not tried in a browser

The builder ran the nine browser checks of the plan. These were checked in code and tests only:
- practice mode;
- the card with rows and no timetable (the count alone and Remove all);
- Save these hours turned off when there is nothing to change;
- the week on each side of a changed hour in the list;
- the 400 sentence on the card when step 0 is half typed.

The rule was checked once by hand on CTSS's own files, counts only, outside the repository: a first run on the setup
and the published timetable gave the same rows as the reference script.

## Never on days (16 Dec 2026)

The lead said Personal Time cannot fall on Even Friday (the home-based learning day). The committee now ticks days
Personal Time must never fall on. The design is `../specs/2026-12-16-personal-time-never-on-design.md`.

### Where the code is

- The ticks are the setup's top-level key `personal_off`, a list of day names as the timetable writes them.
- They are saved by the existing `["top", key, value]` change, inside the Personal Time save's one tagged batch, so
  they share its one History line. An empty choice removes the key. Nothing is written to the workbook, to `ttgen/` or
  to the skill.
- The rule is `personal.py` (`off_days`, and `off` passed through `choose`, `clashes` and `ops`). The routes are in
  `app.py` (`_pt_off`, `_pt_ticks`). The page is `static/app.js` (`ptBoxes`, `ptTick`, `ptFlip`, `ptOpen`) and
  `static/staffperiods.js` (`neverLine`, `saveLabel`).

### Rulings

The rule:
- A ticked day is never chosen for anyone.
- A Personal Time row on a ticked day is a clash with the reason "a day Personal Time is not given". It is the last of
  the five reasons, after lesson, not available, teacher-only period and not lesson time, so an older reason wins when
  two apply.
- The free-teacher counts ("Fewest teachers free", the tightest period) still count every lesson day, ticked or not.
  A tick does not make the school look emptier than it is.

The routes:
- The GET answer gives `days` (the timetable's day names) and `off` (the saved ticks that the timetable has).
- Choose and save take `off`. Left out, they use the saved ticks.
- The sentence ends "; never on Even Fri" when hours change and the ticks changed, or "; any day again" when the ticks
  were cleared. When only the ticks changed, the whole sentence is "Personal Time is never on Even Fri" or "Personal
  Time may fall on any day again".
- An `off` that is not a list of text answers 400 "Choose the days as they are named on the timetable."
- A day name the timetable does not have is ignored.
- Remove all leaves the ticks as they are (it does not read `off`).

The page:
- The boxes ("Never on:", one for each day) are on the card. Ticking one opens the panel with that one tick applied to
  the saved ticks and the hours chosen again. Nothing is saved until the save button.
- The panel has the same boxes. The panel's Save always sends the ticks its proposal on screen was made with. After a
  failed ask the boxes go back to those ticks.
- The choice "Only the teachers whose hour now falls on a lesson" is renamed "Only the teachers whose hour must move".
- The save button reads "Save these hours", or "Save" when only the ticks changed.
- Opening a workbook on the site keeps the ticks (`adopt` copies them over). A progress file that has its own
  `personal_off` keeps its own value.

### Known limits

- A saved key that holds only days the timetable no longer has is dropped only at a save that changes the ticks.
- Only Personal Time reads the ticks. Staff meetings and other teacher-only periods are not checked against them.
- The History line of a save that carries ticks is filed with step 6's teacher-only periods ("Step 6 · Configuration & constraints"), like the hours.
- Opening a workbook carries the ticks from the page's own copy of the setup (a workbook has no ticks).
- A progress file saved before this feature has no ticks, so loading it removes them (History records the replacement).
- The school setting "Teachers may take two lessons at once on" (the home-based learning day) is not read by the
  ticks. The committee ticks the day itself.
- A downloaded workbook has no ticks. The skill does not choose Personal Time, so it needs none.

### Tried in a browser

The controller tried it on a made-up two-week school:
- a tick on the card opened the panel and the counts changed (Friday 0, 6 hours to move);
- two ticks one after the other;
- Save left no Personal Time row on Friday, the card read "Never on Even Fri", and History showed one line, "Chose
  Personal Time again for 6 teachers; never on Even Fri";
- the tick was still there after a workbook was opened. This was run from the page's own `adopt`, because the browser
  pane cannot answer the page's confirm question.

Not tried in a browser: Put back (the route test covers it), a head's view, practice mode, and a school with no
timetable.
