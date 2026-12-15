# Timetable options: several timetables to look at and compare

Date: 2026-12-15. Base: `main` 3c12249. Mockup: `2026-12-15-timetable-options-mockup.html` (made-up data, three screens).

## Intent and why

The lead wants several whole timetables in the app at once, each with the setup it was made from, so that people can look at them and compare them without anything being published.

The lead's words:

- "is there a way to upload many versions of timetable, with their setup files for people to compare"
- "the management committee can compare the different types of timetable"
- "Or the timetable committee might want to look at it without republishing"
- "Level 1 is enough to start with" (look at each in full, two side by side; no summary page yet)
- "Yes, go with B" (a separate place for these timetables, apart from step 8's Versions)

"Different types" means timetables built on different setups: for example one with no lunch on Monday to Wednesday beside the normal one, or one with Personal Time beside one without. Between two such timetables almost every lesson has moved, so the lesson-by-lesson Compare page of step 8 is of little use and is not what this builds on.

## How it works today (main 3c12249)

- The app holds one setup (`store.setup_record()`), one draft (step 8), saved versions of the draft (`versions.py`, copies of the draft folder) and one published timetable.
- Every version, the draft and the published timetable are read and checked against the one live setup: `draft.model_in` and `compare._load` call `model_from_files(None, path, spec=<live spec>)`.
- An upload's setup workbook is copied into the draft folder as `setup.xlsx`, but only lends its configuration id.
- `/compare` and `/api/compare` need the `committee` right and match lessons through the live setup.
- `/draft/preview` (`draft.preview_page`) already draws a model in the published look with a banner: `render_html(m, "full", app=dict(mode="committee", pdf=False, files=[], banner=..., topbar=...))`.
- `ttgen.export.model_from_files(setup_path, timetable_path)` with no `spec` reads a timetable against its own setup: the workbook when given, or the setup a `.sqlite` written by `write_db` carries inside it.
- `compare.week(m, view, name)` gives one class's, teacher's or room's week from any model, with that model's own days and times.
- Rights come from each person's record on every request (`accounts/rights.py`); ticks on the admin page are `extras` (`timetable`, `relief`, `exams`, `admin`). School leaders, HODs and SHs already see the whole published timetable (`sees_all`).
- Special timetables (`specials/`, the Special Timetable tab) are a different thing: lessons laid over the main timetable on certain dates. Nothing here touches them.

## Goals

1. A page, **Timetable options** (`/options`), that lists timetables kept for looking at. Each holds its lessons and its own setup.
2. The timetable committee adds one by uploading a timetable file with its setup workbook, or by copying the draft on step 8 as it stands.
3. Any option opens in the published look (classes, teachers, rooms), under a banner that says it is an option and not the published timetable.
4. Two timetables can be put side by side for one class, teacher or room. The published timetable is always one of the choices.
5. Named people outside the timetable committee (the management committee) can open and compare, and can do nothing else.
6. Each option's counts of critical mistakes and warnings are worked out against its own setup.
7. "Work on this one" makes an option the draft on step 8.

## Non-goals (this stage)

- A summary page of figures across options (dismissal times, periods per teacher and so on). That is stage 2, once the lead says which figures management wants.
- Marks for what differs between the two sides. The two weeks are shown together and that is all.
- Editing an option. It is read-only; editing happens on step 8 after "Work on this one".
- Printouts or PDFs of an option.
- Any change for teachers and students, to relief, exams, special timetables, step 8's Versions or `/compare`.
- Putting an option's setup into steps 1 to 7.
- Uploading several timetables in one go. One timetable and its setup per upload (my call: the lead said "upload many", which adding them one after another satisfies).

## Anti-goals

- An option mistaken for the published timetable. Every view of an option carries the banner, in a colour no other page uses.
- Adding, opening, comparing or deleting an option changing the live setup, the draft, the saved versions or the published timetable. Only "Work on this one" changes the draft, and it says so first.
- A management reader gaining any committee power through the new tick.
- An option's counts shifting because someone changed steps 1 to 7.

## Constraints

- The public repository names the school only as "CTSS". Tests and the mockup use made-up names. Real files are measured as counts only.
- One web worker: nothing here may hold a request for long. Opening a saved version takes about 0.2 s on the real file (1,026 lessons); an option should cost the same order.
- Data lives under `store.DATA` on the volume.
- The built-in browser pane answers No to `confirm()`: use the page's own dialog, as other pages do.
- `ttgen/timetable_page.html` keeps many statements on one line: comments inside it are `/* */`, and its script is checked with `node --check` after any edit.

## Approaches

**A. Grow step 8's saved versions.** Each version keeps and uses its own setup and gains "Open as published". Least new to learn. But a timetable only gets there through step 8: uploading a different type replaces the working draft and is checked against the live setup first, which shows a wall of warnings for a timetable built on another setup. Rejected: the wrong way round for the request.

**B. A separate list of timetables to look at (chosen by the lead: "Yes, go with B").** A new page and store. An upload goes straight there with its own setup and touches nothing else. More to build than A.

**C. A whole workspace per type** (its own steps 1 to 9). Most complete, far the biggest, and switching workspaces by mistake would let someone edit the wrong one. Rejected for something meant for looking.

## The design

### What an option is

A folder `DATA/options/<id>/` (`<id>` 12 hex characters, as versions) holding:

- `timetable.sqlite`: the option's lessons and its setup. An uploaded database that carries its setup is kept byte for byte; a Lessons workbook with its setup workbook, and the draft, are written with `write_db(model, path, spec=<its own setup>)`. So one read path serves all: `model_from_files(None, timetable.sqlite)` with no `spec`.
- `setup.xlsx`: the workbook as uploaded, when one was. Kept only to be downloaded.
- `option.json`: name, the uploaded file's name, where it came from (`upload` or `draft`), who added it and when, and the counts with the age of the checking code (as `versions.CHECKS`), so a deploy that changes the checks has them worked out again.

A new module `options.py` owns this (list, add from files, add from the draft, rename, delete, model of one, counts). It takes the draft's lock only where it reads the draft.

Limits: 20 options. At the limit, adding is refused with "There are 20 timetable options: delete one first." A name is one line, at most 60 characters (`timetables.clean_name` has the length rule and the sentence; a line break in a name is squeezed to a space first); two options may share a name and are told apart by date and time, as versions are.

### Adding one

- **By upload** (timetable committee): a timetable file and its setup workbook, in the two numbered boxes step 8's upload card uses.
  - A `.sqlite` that carries its setup needs no workbook; the second box fades, as on step 8.
  - A `.xlsx` timetable needs its workbook. Without one it is refused: "Add this timetable's setup workbook too."
  - A `.sqlite` without a setup inside it and without a workbook is refused with the same sentence.
  - The file is read against its own setup before anything is stored. A file that cannot be read is refused with the reader's sentence and nothing is kept.
  - The name box is filled from the file's name and can be changed before adding.
- **From step 8**: "Add the draft on step 8 as an option". The draft with its changes applied, and the live setup as it is at that moment, are written into a new option. Lessons waiting in Not placed are not on it; the option's line says how many were left out. Refused when there is no draft.
- The published timetable is not stored as an option. It appears in the list and in both pickers as "Published timetable", read from the published model each time.

### The list (`/options`)

As the mockup's first screen: the add card (committee only), then "Published timetable", then the options, newest first. Each line shows the name, the two counts ("against its own setup"), the file or "The draft on step 8", who added it and when.

Buttons on each option: Open, Compare (opens the compare page with this option on the right and the published timetable on the left; when nothing is published, the next option), and for the committee Work on this one, Rename, Download (the `timetable.sqlite`, and the workbook when there is one) and Delete (asks first; cannot be undone).

### One option opened (`/options/<id>`)

The published timetable page drawn from the option's model, as `draft.preview_page` does: committee mode, no files, no PDFs, a "Back to the options" link, and the banner "Timetable option “<name>”. This is not the published timetable." The banner's colour is the option colour (purple in the mockup).

### Two side by side (`/options/compare`)

As the mockup's third screen:

- Two pickers (each lists "Published timetable" and every option), a switch Class / Teacher / Room, and one name picker that drives both sides. The names offered are those of either timetable; a side that has no such name shows "Not in this timetable".
- Each side is that timetable's week as the published page draws it for that class, teacher or room (`ttgen.export.class_view`, `teacher_view`, `room_view`): lessons, the breaks of the day structure, and on a teacher's week the teacher-only periods (staff meeting, Personal Time). `compare.week` holds lessons only, so it is not enough. Each side is on its own days and times; both are drawn on one clock scale so that the same time of day sits at the same place on both sides, and a shorter day is visibly shorter.
- Under each side, each day's end time for that class, teacher or room: the end of the last lesson that day, after-school lessons included, and on a teacher's week the last lesson or teacher-only period. Breaks do not count.
- No marks for differences.
- Side by side on a wide screen, one above the other on a narrow one.
- The choice (both sides, the view, the name) is in the page's address, so a link to a comparison can be sent to someone with the right.

### Work on this one (timetable committee)

Makes the option the draft on step 8 through the same path as an upload (`draft.save` with the option's `timetable.sqlite`): it is checked against the live setup, and the draft it replaces is kept as a version. The option stays in the list.

The page asks first, in its own dialog: "Make “<name>” the draft on step 8? The draft there now is kept as a version. Steps 1 to 7 are not changed." When the option's setup is not the live one (its configuration id differs, or it has none), it adds: "This timetable was made on another setup, so step 8 will list where it differs from steps 1 to 7."

### Who may do what

Two new rights in `RIGHTS`:

- `options`: open the list, open an option, compare.
- `options.manage`: add, rename, delete, download, Work on this one.

Who holds them:

- Anyone with the `committee` right holds both. That includes the shared committee code, which already gives every committee power.
- A person with the new tick **Timetable options** on the admin page (a new `extras` key, `options`) holds `options` only, and only when signed in with a password or a Google account. `gives()` gains the sentence "Timetable options: looks at and compares timetables that are not published, beside the published one." marked strong. Signed in with a code, a ticked person sees the Home tile greyed ("Sign in with your password to open this.").
- Nobody else. A School leader, HOD or SH does not get it without the tick (my call: an unpublished timetable is for whom the lead names, not for every head by role).

What an opened option shows depends on who opens it (my call after the builder check):

- The timetable committee (`options.manage`) sees it as the committee's preview does: everything, planning data and the option's own student list included.
- A reader with only the tick sees every class, teacher and room with their lessons, breaks and teacher-only periods, and nothing else: no students, no allowances, class sizes, after-school marks or notes (`render_html` with a mode that is not `committee`, on a copy of the model with no students). No files either way.
- The tick also opens the published timetable's side on the compare page for every class, teacher and room, whatever the reader's role: that is what the tick is for, and the admin page's sentence says so.

Where the page is reached: a Home tile "Timetable options" for anyone with `options`; a place in the top bar's Timetable Committee area for the committee; and a link beside Versions on step 8.

### Counts

Worked out when the option is added, against its own setup, with the same checking code as the draft (`draft.counts` on the option's model; the setup checked is the model's own).

An option made from the draft is counted as the timetable stands: answers given to warnings on step 8 are not carried over, so its warnings can be more than step 8 showed. Its line says "Answers given on step 8 are not carried over." (my call: an option is a timetable, not a working draft). They are stored and never redone because the live setup changed; they are redone only when the checking code changes.

### History

One line each, by the person who did it, where "Timetable options": added (with the file's name or "from the draft on step 8"), renamed (old and new name), deleted, and made the draft. Shown to those who see the committee's history.

## Left to the builder

- Whether the side-by-side page reuses `static/compare.js`'s week drawing or the published page's clock-scale grid. The requirement is one clock scale across both sides.
- An in-memory cache of option models (keyed by id and file time) if opening one costs more than about half a second on the real file.
- Route names under `/api/options`.
- Tried on 2026-12-15 (before the build) on the three real `.sqlite` files (the published one, no lunch Monday to Wednesday, no lunch Monday and Tuesday), counts only: `model_from_files(None, file)` with no `spec` read each with the setup it carries (2,000 lesson rows, 32 classes, 98 teachers, 10 days of 26 periods) in about 0.1 s, and `render_html` drew each in the published look (a page of about 420 KB, 1 s at most). `draft.counts` on each, against its own setup, gave 0 critical and 225, 255 and 230 warnings in 0.2 s each, which agrees with the outside check (225 and 255 were known). The build's last task repeats this through the finished store.

## How it is checked

- A new `tests/test_options.py`: add by upload (`.sqlite` alone, `.xlsx` with workbook, each refusal), add from the draft, the limit, rename, delete, the rights (committee, the tick with and without a strong sign-in, a teacher, a student, the shared codes), that adding and deleting leave the setup, draft, versions and published timetable byte for byte as they were, that counts do not move when the live setup changes, and Work on this one.
- Node tests for the page's pure functions (the name list of two timetables, the shared clock scale).
- Every existing suite.
- Browser checks with real pointer actions on a scratch server (own hostname) with made-up data: the three screens, a narrow width, the dialog of Work on this one, and a reader with only the tick.
- The real pair, counts and timings only.

## Changed after the lead's approval (2026-12-15)

The lead approved this design before the builder check came back. The check raised three points, settled as my calls and still waiting for the lead's word:

1. **Who sees what.** A reader with only the tick sees classes, teachers and rooms and no students or planning figures. The tick also lets them see any class's or teacher's published week on the compare page, whatever their role.
2. **What a week shows.** Breaks and teacher-only periods are drawn, and a day's end is the last lesson or teacher-only period.
3. **Counts of an option made from the draft.** Answers given to warnings on step 8 are not carried over.

Also changed: an uploaded database is kept byte for byte rather than rewritten.

## My calls for the lead to check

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
