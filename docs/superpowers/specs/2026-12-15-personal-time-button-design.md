# Personal Time button on step 6: design

Status: draft for the lead's approval (2026-12-15), read once by a builder; its points are folded in. Nothing is built.

## Why

The school leader wants every teacher to have one hour a week inside their timetable, labelled "Personal Time", for marking
and lesson preparation, so that nobody calls them to a meeting then. The hours must not all fall at the same time, and
enough teachers must stay free for relief every day.

On 2026-12-15 this was done once by a script outside the app (`personal_time.py`): it read the published timetable, chose
an hour for each of the 98 teachers and wrote 98 rows on the setup's "Teacher-only periods" sheet. The lead uploaded it
and published. It works, but only Claude can run it, and the hours go stale whenever lessons move (the same day, a change
to Monday's and Tuesday's lunch made a second run necessary).

This design puts the same thing inside the app, so the committee can choose the hours, see what they do to the relief
pool, and choose again after lessons move.

## What already exists and is not changed

A Personal Time hour is an ordinary row of step 6's "Teacher-only periods" (PR #123): name, one teacher, week, day, from,
to. Such a row already shows on the teacher's timetable, keeps lessons away (step 8 warns "… during Personal Time"),
makes relief list the teacher as busy with the period's name, and puts a mark on them for exam duties. None of that
changes. The workbook sheet, the published page, relief and exams are not touched.

## Goals

1. On step 6, one button gives every teacher a Personal Time hour, spread out.
2. Before anything is saved, the committee sees what was chosen and what it does to the number of teachers free.
3. After lessons move, one button re-chooses only the hours that now clash.
4. The same timetable and setup always give the same hours.

## Non-goals

- No random choice and no AI model: a fixed rule spreads the hours better (random put up to 15 teachers on one hour;
  the rule at most 5).
- The app does not book or refuse meetings. The label shows the hour is taken; that is all.
- No length other than one hour (as many whole periods as cover 60 minutes: 3 at 20 minutes, 2 at 30 or 40), and no
  name other than "Personal Time".
- No dates: the hour is weekly, like every teacher-only period.
- The relief settings' daily limits and never-list are not used. "Teachers free" means teachers with no lesson, no
  block-out and no teacher-only period then.
- Hours are not re-chosen by themselves when a lesson moves.

## Anti-goals (it has failed if)

- a teacher's hour moves without someone pressing a button and seeing the result first;
- an hour is saved on top of that teacher's lesson or block-out;
- the 98 rows bury the committee's own teacher-only periods (staff meeting, zone class) in the list.

## Approaches considered

- **A. A file made outside the app** (done on 2026-12-15). Fast, no build; needs Claude each time lessons move.
- **B. A button on step 6 that makes ordinary Teacher-only periods rows** (this design). The committee runs it; everything
  downstream already works because the rows are ordinary.
- **C. A new kind of period that the app places by itself at publish.** No stale hours, but a teacher's hour could move at
  every publish without anyone seeing it, and it needs changes in the timetable page, relief and exams. Rejected.

The lead chose "A now, B later" on 2026-12-15, then asked for B to be built.

## What the committee sees

Step 6, Teachers tab, above the "Teacher-only periods" table:

```
Personal Time                                             [ Give every teacher Personal Time ]
One hour a week for each teacher, spread out so that few are away together.
```

Pressing it opens a panel in place (no pop-out):

```
Personal Time: choosing from the draft on step 8 (uploaded 15 Dec, 4.02 pm)

  Teachers given an hour            98 of 98
  Same day and time in both weeks   98
  Most teachers away together       5
  Fewest teachers free in a period  27 now  ->  23 with Personal Time   (Even Tue, 8.00)
  By day                            Mon 22 · Tue 24 · Wed 24 · Thu 19 · Fri 9

  [ Show each teacher's hour ]

  [ Save these hours ]   [ Cancel ]            Nothing is saved yet.
```

"Show each teacher's hour" opens a plain list: teacher, day, time, sorted by teacher.

After saving, the card reads:

```
Personal Time    98 teachers · at most 5 away together                 [ Choose again ]  [ Remove all ]
Publish again on step 9 for teachers to see it.
```

and the Teacher-only periods table shows the Personal Time rows as ONE folded line, under the committee's own rows:

```
> Personal Time · 98 teachers                                                        [ Show rows ]
```

Opened, each is an ordinary row and can be changed or deleted by hand like any other.

When the timetable has moved and some hours now fall on a lesson, the card says so:

```
Personal Time    98 teachers · 7 now fall on a lesson                   [ Choose again ]  [ Remove all ]
```

"Choose again" opens the same panel with a choice above the counts:

```
  (o) Only the 7 teachers whose hour now falls on a lesson      ( ) Also teachers with no hour      ( ) Everyone afresh
```

The counts and the list then also say which teachers' hours change, from what to what. Nothing changes until "Save these
hours".

"Remove all" asks once ("Remove Personal Time for 98 teachers?") and deletes the rows.

## Which timetable it reads

The draft on step 8 with its changes applied, when there is one; otherwise the published timetable. The panel's first line
says which, with its date. With neither: "There is no timetable yet. Upload one on step 8 first." and no button.
A special timetable (some dates only) is never read.

## How an hour is chosen (the rule of the script, unchanged)

Periods are the school's own; 60 minutes is as many periods in a row as cover it (3 at 20 minutes).

1. An hour sits inside the periods that are lesson time for at least one level that day.
2. Never on a period where the teacher has a lesson, a "Not available" block-out of any strength (Must or Prefer, as the
   script), or another teacher-only period.
3. The same weekday and time in every week when the teacher has such an hour; otherwise one hour per week.
4. Teachers with the fewest possible hours are placed first (ties: by name).
5. Each teacher takes the candidate with, in this order: no recess period of any level in it; the fewest teachers already
   on Personal Time in its busiest period; the most teachers free in its tightest period; the earlier weekday; the earlier
   time.
6. A teacher with no possible hour gets none and is listed ("3 teachers could not be given an hour: …").
7. With "Only the teachers whose hour now falls on a lesson", every other Personal Time row is kept as it is and counts
   as already placed in step 5.

## When an hour "now falls on a lesson"

A saved Personal Time row clashes when any of its periods is: on a lesson of that teacher, on a "Not available" block-out
of theirs, on another teacher-only period of theirs, or no longer lesson time for any level. A row whose teacher is no
longer on step 4 is listed apart ("1 row names a teacher who is no longer on step 4") and is removed by Choose again.
The card's short text says "fall on a lesson" for all of these; the panel's list says which.

## The counts

- Counts are of teachers, not rows (a teacher with one hour per week, in two rows, counts once).
- "Fewest teachers free ... now" is the timetable with NO Personal Time at all; "with Personal Time" is with the hours
  shown in the panel. So the two numbers mean the same thing on a first run and on Choose again.
- Lessons waiting in step 8's "Not placed" are not read (they have no time). The panel then adds: "12 lessons are not
  placed yet: their teachers' hours may clash once they are placed."

## What a Personal Time row is

A Teacher-only periods row whose name is exactly "Personal Time" and that names exactly one teacher (no "All teachers",
no department). No new field and no new workbook column: the rows made by the script on 2026-12-15 are recognised as
they are, and the workbook and skill version stay unchanged. A row the committee names "Personal Time" by hand for one
teacher is treated the same; a row for a department or for all teachers is not.

A Personal Time row changed by hand (another time, several days, another length) is kept as it is and counts as that
teacher's hour. It is re-chosen only when it clashes, or with "Everyone afresh", whose text says "replaces all 98,
also those changed by hand". Re-choosing changes the row in place (same row, new day and time), so answers given to
step 8 warnings about other rows are not reopened; rows are deleted and added only for "Remove all" and for teachers
who gain or lose a row.

"Also teachers with no hour" gives an hour to every teacher of step 4 who has none, whether they never had one or their
row was deleted; its text carries the number ("Also the 3 teachers with no hour"), and the list names them before saving.

## How it is saved

The server works out a proposal and gives it a stamp of the setup's version and of the timetable it read. "Save these
hours" sends the proposal back to a committee-only route of its own, which:

1. refuses when the setup or the timetable has changed since ("The setup or the timetable changed since these hours
   were chosen. Choose again."), so a stale hour is never saved onto a lesson;
2. applies the rows as ONE change to the setup, by the same change operations the page uses, tagged with its own
   sentence, as Put back does today. History shows one line ("Gave 98 teachers Personal Time" / "Chose Personal Time
   again for 7 teachers" / "Removed Personal Time for 98 teachers"), and Put back undoes it as one.

Before asking for a proposal and before saving, the page first sends any edits it has not sent yet, so the proposal is
made from what the committee sees. The page's own Undo button is not offered for this save (History's Put back is).
A second person editing the setup at the same time receives the rows as any other change. Only the committee can do
it; department heads cannot (they cannot change teacher-only periods today).

## Parts

- `personal.py` (new, in the repository root, not under `ttgen/`, which must stay equal to the skill's copy): the rule as pure functions on a setup and a list of placed lessons. `choose(spec, lessons,
  mode, keep)` returns the proposal and the counts; `clashes(spec, lessons)` returns the Personal Time rows that fall on
  a lesson or block-out. The script `personal_time.py` (kept outside the repository) is the reference for a first run:
  the tests in the repository fix the rule on the sample school; equality with the script is checked once by hand on the
  school's real files, counts only (see Tests). The three Choose again modes have no script and are fixed by tests alone.
- `app.py`: a committee-only route that reads the draft with its changes applied (or the published timetable, its
  teachers matched to the setup's names of now as publish matches renamed teachers), calls `choose` and returns the
  proposal, the counts, the source line and the stamp; a committee-only save route (above); the clash count rides on
  an answer step 6 already asks for, or its own small route. A draft started for some dates is not read: the published
  timetable is.
- `static/staffperiods.js`: which rows are Personal Time rows; the folded group; the texts. The Teachers tab's count
  badge counts the folded group as one; a "Things to fix" jump to a Personal Time row opens the group first.
- `static/app.js` and `static/style.css`: the card, the panel, the folded line, saving through the change operations.
- Tests: the rule on the sample school (every rule above, both modes, a teacher with no possible hour, a one-week school,
  30- and 40-minute periods); the route's rights and its three sources; the page's helpers in `tests/staffperiods.test.js`;
  by hand, not in the repository, on the school's real files (the setup downloaded 2026-12-15 without Personal Time and
  the published timetable of 30 Nov), counts only: 98 teachers, at most 5 together, fewest free 27 to 23.

## My calls (the lead has not decided these)

1. Everyone gets an hour; to leave someone out, delete their row. "Choose again" by default does not give them one back.
2. The length is fixed at 60 minutes and the name at "Personal Time".
3. Recess is avoided when there is another choice, not forbidden.
4. The folded line sits under the committee's own teacher-only periods.
5. "Remove all" exists and asks once.
6. The panel reads the draft before the published timetable, because the draft is what will be published next.
7. No "keep at least N teachers free" setting: the panel shows the number, and the rule already keeps it as high as the
   timetable allows.
8. The card's count of hours that "now fall on a lesson" is worked out when step 6 opens and after a save, not live.
9. A "Not available" block-out marked Prefer is avoided like a Must one.
10. Saving goes through its own route so that History shows one line, and it refuses a stale proposal.
11. A hand-changed Personal Time row is left alone unless it clashes; "Everyone afresh" replaces it and says so.
12. "Now" in the counts means with no Personal Time at all.

## Left to the builder

File layout inside the parts above, the route's name and JSON shape, the exact markup and styles (following step 6's
existing table and buttons), and how the clash count reaches the page.
