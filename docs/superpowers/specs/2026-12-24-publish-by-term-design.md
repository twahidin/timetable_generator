# A timetable for each term, published from the School calendar: design

**Set aside on 24 December 2026.** The lead asked whether it was worth the work and chose a smaller version:
`2026-12-24-publish-on-calendar-design.md`. Kept in case each term needs its own timetable later.

Asked for by the lead on 24 December 2026. Branch `publish-by-term`, from main d28c553.

## Why

The app keeps one published timetable. It has no dates of its own, every term uses it, and publishing replaces it at once.
The terms and holidays that say which dates it covers are on another page (Relief settings, School calendar), and
publishing is on step 9. So the next term's timetable cannot be published until the current one is finished with, and
nobody can see in one place which timetable covers which dates.

The lead's words: "published timetable should be here instead of step 9 where I can determine the term and dates of the
published timetable and holidays". On 6 December 2026 they had already said that the published timetable "should have a
date right for how long the timetable should last".

## What the lead decided

- **Publishing sits with the School calendar**, beside the terms, their dates and the holidays, instead of on step 9.
- **Each term can have its own timetable.**
- **Kept side by side, picked by date** (approach 1 below).

The lead was shown these as proposals on 24 December and raised no objection. They are for the lead to confirm here:

- A term with nothing published uses the timetable of the term before it.
- Between terms, the last timetable stays until the next term's first day.
- Step 9 goes away. What it shows moves with publishing, and step 8 links there.
- The timetable published today carries on for every term until another is published.
- Teachers and students can look at a coming term's timetable early, by picking a date in it.
- Only the timetable committee publishes. The relief team sees the Timetable column. It still edits
  the calendar, except (added after the lead saw this) the dates of a term that has its own timetable.

Everything marked *(my call)* below was not put to the lead before this document.

## Goals

1. A committee member can see, for each term, its dates and which timetable it uses, and can publish the step 8 draft for a
   term, on one page.
2. A term's timetable can be published weeks early. It takes over on the term's first day with nobody pressing anything.
3. On any date, everything that deals with that date uses that date's timetable: the timetable pages and PDFs, relief and its
   Telegram messages, exams and special timetables, Who's free, room booking and the hub. This holds for dates ahead and for
   dates gone by.
4. A change to a student or a teacher's name reaches the timetables it is meant for, and on the date it is meant for.
5. Until a second timetable is published, everything answers as main d28c553 does.

## Non-goals

- A setup (steps 1 to 7) for each term. There is one setup and one step 8 draft, as now. Timetable options already keeps
  whole timetables with their own setups.
- A timetable starting in the middle of a term. The committee can split the term into two rows, or use a special timetable
  for some days.
- Moving the School calendar out of Relief settings. The lead pointed at it there, though on 6 December they had asked why it
  is there. *(my call)*
- Changing how special timetables or exams are made and approved.

## Anti-goals

- Publishing Term 1 early changes a lesson, a room or relief on a date before Term 1. (Its new people can sign in early and its
  rooms are known for booking: see below.)
- Relief entered in December for a January lesson silently goes by December's timetable once Term 1's is published.
- Getting the student list ready for next year moves or removes students on the timetable in use, when the committee chose
  the coming term only.
- Someone who is only on the current timetable, or only on the coming one, loses their sign-in, code or relief record because
  of the other.
- Saving a calendar edit publishes something, or pressing Publish saves half-typed calendar edits.
- A page shows a half-published timetable, or an old one after midnight on a term's first day.
- With no terms, or nothing published yet, there is no way to publish.

## Constraints

- Flask and plain JavaScript, no build step. Published data stays on the Railway volume under `DATA`.
- The timetable already published must stay readable where it is (`DATA/published`), with no conversion step at deploy. If the
  deploy is rolled back, the older app must still start and show that timetable. It will not know about term timetables.
- "Today" is the school's date (Singapore), from `relief.lessons.today()`, never the server's.
- Tests use made-up names. The repository is public and says only "CTSS".
- **Order with other work.** The branch `names-in-google` is not merged and changes `students.py`, `store.py` and the Students
  step, which this work also changes. It should be merged first, and this branch brought up to date with it before building.
  Its rule that no student name is saved on Railway must then hold for every term's timetable, the ended ones too.
  `relief-auto-split` changes `relief/free.py` and `relief/fill.py`, and should also go first.
- January does not wait for this. The committee can add Term 1 to the calendar and publish on step 9 today.

## Approaches

1. **Side by side, picked by date (chosen by the lead).** Each term's timetable is stored and `store.published().on(date)`
   answers with the right one. Special timetables already made the lessons of a date in relief, exams and room booking go
   through `store.at`. Still reading one timetable, and to be changed: relief's load (`relief/left.py`), exam making
   (`exams/make.py`), the review of special timetables (`specials/review.py`), who the hub counts as linked (`app.py`),
   student changes, renames, printouts and downloads. It is the larger job.
2. **Swap on the first day.** The next timetable waits and replaces the current one that morning. Much smaller, but relief
   planned ahead for January would read December's lessons, which defeats publishing early.
3. **A special timetable for the whole term (ruled out).** Special timetables are laid over the main one for chosen classes
   and dates. They do not replace it.

## Which timetable a date uses

- **The first timetable** is what is in `DATA/published` when this goes live, or the first one ever published. On an empty app
  the first publish always covers every date from the moment it is published, whichever row it is pressed on, and the
  question before publishing says so. *(my call)*
- **A term's own timetable** is one published for that term. It is filed under the term's lasting mark (`id` in the calendar),
  so renaming a term or changing its dates keeps it.
- For a date: take the latest term that starts on or before that date and has its own timetable. If there is none, use the
  first timetable. This gives "same as the term before", and covers the days between terms.
- **When no date is asked for,** read the timetable in use today, changing at midnight, never the first timetable as such. That
  covers the staff lists, the admin pages, the codes, the school's name and the number of weeks. Two things read every
  timetable in use or to come together: who can sign in or is known as staff or a student, and the list of rooms for booking.
  The map of readers made on 7 December (`2026-12-07-temp-timetable-readers.md`) is the starting list. Its line numbers are old,
  and readers added since have to be found.
- Special timetables are laid on that week's timetable, as they are laid on the main one now. A calendar week that holds the
  end of one term and the start of another uses each date's own timetable. *(my call)*

Example:

| Term | Own timetable | Dates use |
|---|---|---|
| Test Term, 26 Nov to 30 Dec | none | the first timetable |
| (31 Dec to the day before Term 1) | | the first timetable |
| Term 1 | published 28 Dec | Term 1's |
| Term 2 | none | Term 1's |

## The page

The School calendar part of Relief settings gets a Timetable column:

```
Terms
Name        First day   Last day    Starts as  Room booking  Timetable
Test Term   26/11/2026  30/12/2026  Odd        [ ]           Published 24 Dec, in use now   [Publish]  [Details]
Term 1      (dates)     (dates)     Odd        [ ]           Same as Test Term              [Publish]
+ Add a term
Holidays and no-school days   (as now)
```

- **Column wording.** "Published 24 Dec, in use now", "Published 28 Dec, starts Mon 4 Jan", "Same as Test Term", or "Nothing
  published yet". Anyone who can open the page sees it.
- **Publish** (timetable committee only) opens a panel under the table, for that term. It holds what step 9 has today: the
  critical mistakes, the warnings, the changes made in the app, the renamed-teacher choices, Preview, and the Publish button.
  The same things block publishing as now. Before publishing it asks, naming the term, its dates and what it replaces: "Publish
  this timetable for Term 1 (4 Jan to 12 Mar)? Term 2 will use it too, until it has its own."
- With no draft, the panel says so and links to step 8.
- **Details** (committee only) opens a panel with that timetable's "Published now" card from step 9: when and from what, open
  warnings, fixes, downloads, and Open the timetable. *(my call)*
- **Go back to the term before** is in Details for a term that has its own timetable and has not started. It removes that
  timetable after asking. A running term can only be published over. An ended term has no Publish button. *(my call)*
- **Calendar edits not saved yet:** Publish is off and says "Save the calendar first". Publishing uses the saved dates and
  leaves the settings form alone.
- **The table must fit** without the sideways scroll in the lead's picture at normal laptop width. On a phone each term becomes
  a block. *(my call)*
- **No terms, or nothing published yet:** the page opens for the committee and shows the School calendar with a Publish button
  for "every date". Today this page refuses until something is published, so that has to change. The rest of Relief settings
  appears once there is a timetable. *(my call)*
- Student codes (slips and list), access codes and the storage warning move into one "Codes" part below the calendar, for the
  committee only. They belong to no single term. *(my call)*

**Step 8 and step 9.** Step 9 leaves the step list. An old link to it opens step 8. Step 8 gets a "Publish on the School
calendar" button that opens this part of the page, and the draft's Printouts card moves to step 8. Every sentence that says
"step 9" is reworded, in the app, the README and the timetable skill's files.

## Publishing over, and changing the calendar

- **Publishing for a term that is running** replaces that term's timetable for all its dates, those gone by too, as publishing
  does today. If the term was using an earlier one, the earlier one stays for the dates before this term. *(my call)*
- **Changing the dates of a term that has its own timetable** moves the timetable with it, so only the committee may do it. The
  relief team can still edit the other terms and the holidays. If the change alters which timetable today or an earlier date
  uses, saving asks first and names the dates. *(my call)*
- **Removing a term that has its own timetable** is refused once the term has started. Before that, the committee may remove it
  after being asked, and its dates then use the term before. *(my call)*
- **Timetables of ended terms are kept**, so relief reports and past dates still read right. They no longer change. *(my call)*
- **Saving the calendar** runs the same checks as a publish when it changes which timetable any date uses. *(my call)*
- **Relief already entered for dates that get a new timetable** is handled as after any publish today: a lesson the teacher no
  longer has is marked as changed, and the relief team enters it again. Nothing is worked out again by itself. The answer to
  the publish says how many are marked, with a link. *(my call)*
- Each publish keeps a saved version on step 8, named for its term: "Term 1, published 28 Dec 2026".
- After a publish, the checks that run today run for the dates that now read a different timetable: approved special
  timetables are checked again against it, and relief is brought into step.

## What follows from several timetables

- **Who can sign in:** everyone on the timetable in use or on one still to come. A new teacher can sign in before their first
  term. A teacher who is leaving stays until their last one ends. Student codes come from the student ID, so they are the same
  across terms. *(my call)*
- **No lessons on the shown timetable:** a teacher or student who is only on a coming one sees "Your timetable starts on
  Mon 4 Jan" with a link to that date. *(my call)*
- **Student changes: the lead's to settle.** There is one student list. Getting it ready for next year (new classes, leavers
  taken off) would move or remove those students on the timetable in use at once, because a change follows wherever the class
  and groups exist. Recommended: a choice at the top of the Students step, "Changes here go to: every timetable, now" (as
  today) or "the coming term only". With the second, the timetable in use keeps its students as they are until the term
  starts, whether or not the coming one is published yet. The step shows which is on, and says for each timetable which
  students do not fit it and why.
- **Renamed teachers.** The choice is made once, at the publish, and remembered, so later publishes do not ask again. *(my call)*
  - The timetable in use keeps the old name until the coming term's first day.
  - "The same person": until then the app treats the two names as one person, for signing in, Telegram, relief and duties, so
    relief entered under the old name still finds their lessons after the change. The account takes the new name on the first
    day.
  - "A different person": the old account and Telegram link are removed the day after the last timetable with the old name
    ends. The last admin's account is never removed this way: the admin page says it is waiting.
  - A rename published for the running term takes effect at once, as today.
- **Exams and events** use the timetable of their first date for classes, rooms and students, and each date's own timetable for
  the lessons they stop. "The timetable was published again" shows only when that timetable changed. *(my call)*
- **Room booking** is told the rooms of every timetable in use or to come, and each date's own lessons. The "Open for room
  booking" tick stays separate and is never ticked by publishing. *(my call)*
- **A student's own page** has no date box today, so it gets one, for this. *(my call)*
- **The timetable page** opens on today's timetable. Picking a date in another term moves to that term's, with a line above it:
  "Term 1's timetable, from Mon 4 Jan" and a way back to today. A page left open past midnight on a first day reloads.
- **PDFs and downloads:** a PDF follows the date the page shows. Teachers' books on the page do too. The committee gets every
  term's files in Details.
- **Compare, Timetable options and Personal Time** mean the timetable in use today when they say "published". Compare also
  offers each coming one by its term's name. *(my call)*
- **Odd and Even:** each term still says which week it starts in when any timetable in use or to come has two weeks. *(my call)*
- **History** says which term: "Published the timetable for Term 1".

## How we know it is right

- With only the first timetable published, the existing tests pass, except those that describe what this design changes on
  purpose (step 9, Relief settings with nothing published, the name of a published version). A snapshot of the
  main pages, relief lists, exam lists and hub answers equals main d28c553's.
- With two published, tests cover the day before, the first day, a week holding both, a gap between terms, and a term with
  none of its own. Each is read by the timetable page, relief, an exam, a special timetable and room booking.
- The change at midnight happens without a restart.
- A student change under each choice, and a rename under each choice, are checked on both timetables, before and after the
  first day.
- The first publish works on an empty app.
- A walk in a browser: publish for a coming term, look at a date on each side, publish over, go back to the term before.
- A check on the real timetable, counts only.

## Left to the builder

- Folder layout for term timetables, caching, and how a publish is swapped in whole.
- Telling apart two timetables published in the same minute (today's time is to the minute).
- Whether the files to download are kept for every ended term, after measuring their size on the volume.
- Sharing step 9's drawing code with the settings page.
- Splitting the work into stages. Each stage must be safe to deploy alone, and the Publish button for a coming term must not
  appear before relief, exams and sign-in handle two timetables.
