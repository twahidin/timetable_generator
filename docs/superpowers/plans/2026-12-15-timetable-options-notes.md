# Timetable options: build notes

Branch `timetable-options`, from main 3c12249 (2026-12-15). Design: `docs/superpowers/specs/2026-12-15-timetable-options-design.md`, with its mockup. Plan: `2026-12-15-timetable-options.md`. Built subagent by subagent, task by task, each reviewed and re-reviewed where a review asked for a fix. Made-up names only in the tests and in these notes. Nothing is pushed, merged or deployed.

## What was built

There is a new page, Timetable options. It keeps up to 20 timetables beside the published one, each with its own setup, so management can look at "what if" timetables without touching the real one. You add one by uploading files, or by adding the draft from step 8. You can open any option in the published timetable's own look, under a purple banner that says it is not the published timetable. You can put two timetables side by side, for one class, one teacher or one room, on one shared clock scale. The timetable committee can do everything, including making an option the working draft ("Work on this one"). Anyone else is given a tick on the admin page ("Timetable options"); a person with only the tick can open and compare, and sees classes, teachers and rooms but no students and no planning figures. Nothing here changes the live setup, the draft, saved versions or the published timetable, except "Work on this one", which is the same as sending that timetable to the draft.

## How to try it

1. Sign in with your password as a member of the Timetable Committee. On the Home page, open the tile "Timetable options". (On step 8 there is also a button "Timetable options" beside the upload box.)
2. On the options page, the published timetable is the first row. Add a timetable: put its file in box 1 (and its setup workbook in box 2 unless box 1 is a .sqlite, which holds its own setup), give it a name, press "Add to the options". The row shows its counts: critical problems and warnings against its own setup.
3. Or press "Add the draft on step 8 as an option". It keeps the draft as it is at that moment. Answers you gave to warnings on step 8 are not carried over, so its counts can differ from step 8's.
4. Press "Open" on a row. You see the timetable as the published page looks, with a purple banner. All tabs are there, including Students and Checks. Use the top bar's menu (More, then "Timetable options") to come back.
5. Press "Compare" on a row. Pick Class, Teacher or Room, then a name. Both timetables are drawn on one clock scale, one beside the other. A name that is not in one of them shows "Not in this timetable" on that side. The address of the page can be copied: it keeps both choices.
6. "Rename" changes the name, "Download" (or "Download timetable" and "Download setup workbook") gives the files back, and "Delete" removes the option after asking in its own window.
7. To work on an option, press "Work on this one". The page asks first. It then becomes the draft on step 8. The published timetable is not touched until you publish it yourself.
8. To let another person look and compare: open the Admin page, find the person, tick "Timetable options" and save. They must sign in with a password or Google; a code sign-in shows the tile greyed. They get Open and Compare only, with no add card.

## Rulings made during the build

Each was made for the lead while building, with what it costs if wrong.

- **R1. An option that cannot be read answers 409.** Its page is the small "Not readable" page and the status is 409, not 200. Cost if wrong: a status code.
- **R2. The design, mockup and plan went in one commit** before Task 1, so the code reviews saw code only. Cost: none.
- **R3. A workbook sent together with a database is that option's setup.** The files are read with the workbook, written into the database, and the workbook is kept. Only a database sent alone is kept byte for byte. Cost if wrong: the option shows the workbook's setup where the lead meant the database's own.
- **R4. The builders did not run the browser check; the controller did one, after all pages existed.** One scratch server and one walk instead of three. Cost: a page fault would have been found two tasks later.
- **R5. A bare compare page (no choice in the address) opens on the first two timetables,** and says nothing about "no longer there", since nothing asked for is gone. Cost: none seen.
- **R6. The compare page's subtitle says "own days".** Each timetable has several days. Cost: one word.

## Known limits and small things left

Seen by a person:

- A reader's option page shows no "problems" line and also loses check lines about teachers or rooms only (double-bookings). This follows "no planning data for readers".
- On the compare page, a span of less than an hour with no whole hour draws no tick, and the first tick label can poke out on a narrow screen.
- A 5-day timetable beside a 10-day one ends shorter. This is cosmetic.
- After a failed reload of the compare page, the pickers show the new choice over the old drawing.
- If a timetable has no names at all, the compare page shows "Not in this timetable" beside an empty picker, with no sentence of its own.
- A teacher whose only teacher-only period lies outside the day's periods is listed with an empty week.
- The tick's row on the Admin page and its label both read "Timetable options". The bulk "give or take" menu there has no option for it. The step 8 link is shown only to people who have the right.
- An opened option with the top bar shows no "Back to the options" link on the page; the way back is the bar's menu (More).
- "Counts are against its own setup." is shown under an option whose setup is not the live one. Counts of an option made from the draft are against the live setup when it was added.
- The top bar's title reads "More" on these pages. That is the bar's group name.

Seen only in odd cases:

- An option whose folder holds a damaged `option.json`, or a leftover half-made folder, is invisible and cannot be deleted from the page.
- If the disk is full while the list works out counts, the whole list fails rather than one row.
- Counts shown at the moment of adding come from the file as read in memory, and later counts from the stored file. They agree for the real files.
- A history line for "Work on this one" can name the option's old name if it was renamed during that very request.
- A name written like a page tag inside a comment (`<!--<script`) could break the page's reading of its data. Fixed after the whole-branch review (see the last section).
- A file dropped outside the two upload boxes opens in the browser, as it does on step 8.
- Bigger ones to know about: the page's script has no automated test (the browser walk below stands in for it), and a later edit to the published page template must be copied into the skill's copy (a test checks they are equal).

## What was and was not tried in a browser

The controller walked a scratch server (its own host name, made-up data, real pointer actions); no console errors on any page.

Tried:

- As a committee member (password sign-in): the Home tile; the list page with its add card, the published row first, count chips and per-row buttons; the Rename dialog (a name with a tag in it shows as text, and the focus returns to the row); the "Add the draft on step 8 as an option" dialog and its new row; an opened option (purple banner, every tab including Students and Checks, the problems chip); the way back through the menu.
- The compare page: both sides on one scale, day-end lines, the Class, Teacher and Room switch, the name picker, the "Not in this timetable" box, the address kept in step, three lessons at once drawn in three lanes with the other side's row growing to match, and a 375 px wide screen with no sideways scroll.
- As a reader with only the tick (password sign-in): the Home tile; the list with no add card and only Open and Compare; an opened option with no Students tab, no Checks tab and no problems chip.

Not tried in a browser:

- Uploading files through the two boxes (the browser pane cannot pick files).
- Download, Delete and "Work on this one".
- The tick box on the Admin page and the step 8 link.
- The greyed tile for a code sign-in.
- Print and Download CSV on an opened option.

These parts are covered by tests, but a person should press them once before the lead relies on them.

## The real files (counts and timings only)

Three real databases were added to a scratch data folder (read only, deleted afterwards). They are called "Final V1", "No lunch" and "No lunch Mon-Tue". Each has 2,000 lessons. Each was counted against its own setup, and each count equals the one measured before the build.

| File | Critical | Warnings | Add (s) | Page, committee (s) | Page, reader (s) |
|---|---|---|---|---|---|
| Final V1 | 0 | 225 | 0.19 | 0.06 | 0.00 |
| No lunch | 0 | 255 | 0.21 | 0.06 | 0.00 |
| No lunch Mon-Tue | 0 | 230 | 0.22 | 1.07 | 0.98 |

- The options list, first and second call: under a millisecond each (the counts are kept with each option). The options answer of `/api/options`: under a millisecond. Reading an option's file into memory the first time: 0.07 to 0.09 s.
- One week for a class, a teacher and a room (`/api/options/week`): 0.003 to 0.066 s each.
- **One thing over a second: "No lunch Mon-Tue" opened as a page takes about 1 s** (1.07 s for the committee, 0.98 s for a reader, on a cold start). Cause: older code in the page builder (`ttgen/export.py`) works out each of the 98 teachers' teacher-only-period lines one teacher at a time, and each of those runs through all the staff periods again. This file has staff periods and the other two do not, which is why only it is slow. This branch did not change that code, and the published timetable's own page pays the same. It is not a fault of the options.
- Readers' pages hold nothing of students. For each real option, of its 443 student ids and 443 student names, 0 ids and 0 names appear anywhere in the reader's page text, and 0 and 0 appear in the `/api/options/week` answers for a class, a teacher and a room. The three files gave 0 and 0 each.

## The suites

Run one at a time, each judged by its exit status; the slow four (typed, helper, fixes, smoke) last and alone, plain and with `--full`.

**`tests/test_renames.py` failed when these notes were first written:** one expected record in it did not yet carry the new `options` tick. The test was brought up to date after the whole-branch review and now passes (see the last section).

Everything else passed:

- 52 Python runs passed (51 of the 52 test files, and smoke): accounts 24, admin 56, ask 52, board 67, check sums 22, choices 16, codes and resets 11, combined 40, compare 21, exams 214, exams and relief 104, history 49, history draft 9, look 16, names twice 8, options 65, parents 35, plan 216, programme 39, putback 38, refit 171, relief 46, relief change 27, relief requests 71, relief team 91, relief telegram 459, rooms 67, routes 22, rules 11, sign-in 34, specials 21, specials overlay 20, specials relief 9, specials review 14, specials routes 23, specials site 14, specials store 9, staff passwords 45, staff periods 30, students 66, sync 33, teachers 9, temp guard 4, temp timetable 14, top bar 16, venues 4, verify 58, versions 47, and typed 33, helper 21, fixes 75, smoke 107.
- With `--full`: typed 34, helper 22, fixes 77, smoke 108: all passed.
- All 41 node test files passed (among them the new one for the page's helpers).
- `node --check` passed on every script in the static folder (including the three new pages' scripts) and on the last script of the published page template, in both copies.
- The two copies of the published page template are the same file.
- Names check: the diff against origin/main (26 files) has 0 hits for the school's full name, and 0 for the lead's own name as a word. Of the 541 teacher and student names in one real database, 0 appear in the diff, and 0 teacher-name parts that are not ordinary words appear in it. One thing to know: a plan document in the diff gives a local folder path to the Python program, and that path contains the account's login name (one line, in the plan). Take it out before the branch is pushed.

## The eleven calls still waiting for the lead's word

These were made while designing and building, and nothing in the site depends on the lead having answered yet. Calls 9 to 11 were added after the lead approved the design.

1. The page is called "Timetable options", and the tick on the admin page has the same name.
2. Management gets in by a named tick, not by role; a ticked person must sign in with a password or Google.
3. Readers with the tick can open and compare only.
4. One timetable and its setup per upload; at most 20 options.
5. The published timetable is always offered for comparing and is not stored as an option.
6. "Add the draft on step 8 as an option" keeps the setup as it is at that moment.
7. "Work on this one" does not change steps 1 to 7.
8. No difference marks and no printouts at this stage.
9. A reader with only the tick sees classes, teachers and rooms, and no students or planning figures; the committee sees everything.
10. A day's end time is the end of the last lesson (or teacher-only period on a teacher's week); breaks do not count.
11. An option made from the draft does not carry over the answers given to warnings on step 8.

## After the whole-branch review

A final review of the whole branch found these. All are fixed, before anything was pushed.

- **An option's name could run script.** A name typed in a certain way could have run script in the page of whoever opened that option. Nobody outside the committee can name an option, and it was found before anything was pushed. It is fixed: a name is now always shown as text. The same fix covers the published timetable page, so a name in an uploaded file cannot do it either.
- **A name could blank a page.** A name with a certain mix of signs in it (the start of a page comment) made the whole page blank. Fixed, for option names and for every name in an uploaded file. One older place is left as it was: on the published timetable, a teacher whose own name in the timetable is written that way would get a blank page when signed in. It runs nothing and touches only that teacher. It is one line to fix and was not part of this build.
- **"Work on this one" now lands on step 8.** Before, it opened whichever step this browser had open last. If some of the option's lessons are on days or periods that steps 1 to 7 do not have, the page now says how many did not come across before you go on to step 8. If none of its lessons fit, it refuses and says why; the draft is not touched.
- **The Admin page's list shows who has the tick.** A person with the Timetable options tick now has a "Timetable options" chip in the list.
- A fault on the server no longer shows a folder name of the server in a sentence. It says "Could not do that. Try again." instead.
- A very long file name is cut to 120 characters in the list and the history.
- `tests/test_renames.py` passes again.

Three places where the build differs from the design. Please accept them or say what to change:

1. "Timetable options" sits under More in the top bar for everyone. The design put it in the Timetable Committee area for the committee.
2. The history line for adding the draft reads: Added timetable option “X” (The draft on step 8).
3. A database sent together with a setup workbook is stored with that workbook as its setup. It is not kept byte for byte as it came.
- **The number of lessons that did not come across** after Work on this one is the option's lesson count less the draft's. It counts lessons on days steps 1 to 7 do not have. If each setup has days the other lacks, the number can be too low.
- **Tried in a browser after the fixes** (made-up data): uploading a timetable workbook with its setup workbook through the two boxes; Work on this one with a timetable that only partly fits (the message and its Go to step 8 button); landing on step 8 whatever step the browser last had open; the Timetable options chip on the admin list. This pass found one more fault, now fixed: the message was skipped and the page went straight to step 8.
- **An older fault, not from this build:** a school name that holds a certain piece of the staff page's own data text would make a teacher's page fail to open. Nobody would type such a name by accident.
- **Still not tried in a browser:** the Download buttons, the greyed tile for a person signed in with a code, Print and Download CSV on an opened option.

## At the end (15 Dec 2026)

- **Main moved while this was built.** Personal Time (pull request #140) was merged into main. Main has been brought into this branch. Only the import lines at the top of app.py clashed; both sides are kept.
- **Every suite was run on the combined code.** All pass. One slow suite (test_helper with --full) failed once while the other suites were running beside it, then passed when run alone, on this branch and on main alone. It is a time-limited search, so a busy machine can tip it.
- **One call made at the last check (R7).** The older blank-page place on the published timetable (a teacher's own name written like a page comment) was left as it was, because the build allows one round of fixes after the whole-branch review. It is one line to fix.
- **Nothing is pushed.** The branch is local and waits for the lead's word.
- **The older blank-page place is fixed too (R7 closed).** On the lead's word, a teacher's own name on the published timetable now gets the same two escapes as the rest of the page's data. Ordinary names give the same bytes as before.
- **Pushed** as pull request #141 on the lead's word.
