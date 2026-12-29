# Student names in a Google Sheet, Stage 1: build notes

Built 2026-12-18 on branch `names-in-google` (worktree `tt-names-in-google`, from main 097e89e), subagent-driven (the lead's
word: "yes subagent"). Stage 1 is Tasks 1 to 7 of the plan: the site stops saving student names. Stage 2 (Tasks 8 to 14) reads
the names from the Google Sheet and shows them; it is not built. Nothing is pushed. The lead merges and deploys.

## What Stage 1 does

No student's name is written to the site's disk any more. A student is known by the Student ID alone, compared as trimmed text.
The setup, its history, restore points, drafts, saved versions, options and the published timetable (and every file made from
it) hold IDs only. Uploaded workbooks and databases are cleaned before they are kept, or refused in words. A one-off clean on
the first start takes names out of everything already saved. Until Stage 2, everyone sees IDs where a name was shown, Plan with
AI does not start on a timetable that has students, and seating by name is refused.

Commit range: `097e89e..fcd2aba` (23 commits: the design, the plan and its fixes, the build, the first version of these notes
at 328b27c, then the final fix wave: fe10756 code and tests, fcd2aba docs). The first version of these notes was written at
8ffb1b6 (20 commits to there); the final fix wave came after the whole-branch review, below.

## Rulings made during the build

Each is the controller's, written in the ledger at the time.

1. **The zip and PDF label rule (Task 3).** A student's label is the ID alone when the name is empty or equal to the ID, and
   `<id> <name>` otherwise. The spec says `<id>.pdf`; with names gone the old rule would have written `S001 S001.pdf`. This
   needed a third edit in `ttgen/export.py` (a helper `student_label`), made in both copies. If wrong: one more place where the
   two `ttgen` copies must stay equal, and a student's file name differs from the spec's wording.
2. **The co-author trailer rule.** A builder's commit carries the Co-Authored-By line of the model that wrote it, not the single
   line the plan's constraints name (Fable 5.2). `rules.md` was changed to say so. If wrong: trailers differ between commits.
   In the log, the first four builder commits (Tasks 1 and 2: cab30ec, 79f292a, 1ccb4ac, 0a4f18b) carry the Fable 5.2 line, although
   the ledger records those builders as running on Sonnet; they were made before the ruling. Later commits name Sonnet 5.5 or Opus 5.5.
3. **A seat remake with stored order "name" orders by ID (Task 5).** A remake after a move, an invigilator change or "use anyway"
   of an exam whose stored order is "name" is not refused when no names are read. Refusing would block every move on such an
   exam. If wrong: seats on such an exam are reordered by ID on a remake. Making seats with order "name" is still refused.
4. **Plan with AI is refused on every message and paste (Task 5, fix round).** Not only at the start. Review found that a talk
   opened on a timetable with no students, then republished with students, would send typed text to the model unhidden. The
   check runs at open, at the top of every message and pick, and at paste. If wrong: a message is refused that would have been
   safe. The confirm-a-list step sends no typed text and is not guarded.
5. **The leftover-folder put-back overrides the plan (Task 6).** The plan said leftover folders are deleted first. The reviewer
   showed that if a worker died between publish's two renames, the leftover can be the only copy of the published timetable. Ruling:
   when `published/` is missing, put the most complete leftover back (`published.new`, then `published.files*`, else
   `published.old`, each only if it has a readable meta and a model that loads), and delete leftovers only when `published/`
   exists. The draft gets the same rule. If wrong: a stale leftover is put back; the cost of the plan's way was an unrecoverable loss.
6. **`railway.json` `healthcheckTimeout` is now 600.** This is a deploy setting changed in the repository. Railway's default is
   300 seconds; gunicorn's timeout is 600, and the first-start clean runs before the worker answers. If wrong: a slower failure
   signal on a bad deploy. The lead should be told.
7. **The `started` rule (Task 6).** The clean's marker records `started`, the time the first clean began, kept across resumes.
   A history line written at or after `started` is the new code's, so names are never taken from it. A line at or after `started`
   is still cleaned if it holds a known name (fix round 2). Without that, a failed first deploy followed by a roll-back (a main-written
   line after `started`) would be skipped. If wrong: a name in a line written after `started` by old code is missed, or a new line is rewritten.
8. **The kept-file check refuses only on three things (Task 7 fixes).** After cleaning an upload, the site refuses it only if an
   `<id> <name>` phrase of a known student is still anywhere in a kept file, or the setup's Students sheet still has a filled Name
   column, or a timetable workbook still has a Students grid sheet. Nothing else refuses. The first version searched whole files for
   any bare student name and refused ordinary uploads (a student named like a teacher's surname, a subject or a class code; 297 of
   605 real names are one word). If wrong: a bare name written somewhere unexpected in a hand-edited file is kept. The site's own
   exporter writes none.

9. **The final listing scan runs in the background (final wave, I3).** The clean's rewrites run before the site answers; the
   scan that lists what is left (it changes nothing, and reads the whole volume, attachments too) now runs in a thread. The
   marker says `listing` until it ends, then `done`. Why: the start time must not grow with attachments. If wrong: for a few
   minutes after the first start `left` is not yet known.
10. **Every Students column with "name" in its heading is a name column (final wave, I2).** Emptied on clean, checked after
    cleaning. The first rule looked at a column headed exactly "Name" only; a column headed "Student Name" or "Full name" kept
    names on disk (probed by the whole-branch review). The real Students sheet has one column with "name" in its heading.

Smaller rulings recorded in the ledger:

- Task 4 (the page file only) was built before Task 3 while Task 2 was under review, because the files do not overlap.
- `nonames.holds` is the one search; `tests/no_names_scan.scan` is a thin call of it. A hit is "to look at": a student's name can equal part of a teacher's.
- A stored check text (`problems`, "<id> <name>") in a database's meta and in a model is scrubbed. A bare student name is never replaced by text, so a teacher with the same word is safe.
- PY is the dev checkout's `.venv` Python (this worktree has none).

## What was checked and what it showed

**The suites.** On fcd2aba, run by the controller: 106 of 106 passed, 0 failed. That covers every `tests/test_*.py`, `tests/smoke.py`, every `node tests/*.test.js`,
`node --check static/app.js`, and the `--full` runs of `test_typed`, `test_helper`, `test_fixes` and `smoke` (smoke full: 108 checks).
`ttgen/timetable_page.html` is unchanged since 97021b3, where its script was `node --check`ed in Task 3. Earlier runs: 106 of 106
on 8ffb1b6 (the controller, before the final fix wave), 102 of 102 on d80e6cd (a background run for the controller), and
105 of 106 on fd27a3c, where `smoke.py --full` failed (below).

**The browser check** (an agent dispatched by the controller, a scratch server, made-up data, in Task 7 step 2, before the Task 7 fixes):

| Looked at | Result |
|---|---|
| 7 things | Pass (the ledger gives the count, not a list of the seven) |
| Plan with AI sentence | Not seen on screen (no AI key) |
| Seat-by-name sentence | Not seen on screen (no calendar) |
| File upload on the Students step | Not tried |
| Downloads | Not tried |
| Print | Not tried |
| Phone width | Not tried |

It saw: the Admin Students "Name" column repeated the ID; the "Names were left out" line stayed after a refused paste;
`/api/students/skeleton` answered 404 before a publish (the same route answers the same on main 097e89e). The first two were
fixed afterwards (fec22f6); the third is old behaviour. The pane answers No to `confirm()`, so the agent replaced `window.confirm` by script to publish.
The browser check was not repeated after the Task 7 fixes, nor after fec22f6 and the commits after it (so the Admin Students
change was never seen on screen).

**The real setup, counts only** (the controller, the newest real setup, on a data folder made by main's code: setup load, a draft upload, one saved version, publish):

- First run (on fd27a3c's code): 605 students, 0 with no ID, 605 with a name. The data folder was 61 MB, 28 files. The clean on a copy took 20 s, changed 16 files, removed 0 students, left 0. Published students: 605, all name equal to ID. An independent search with the 605 names found 15 hits in the uncleaned folder (the control), 0 after the clean, 0 after the downloads were remade (the remake took 169 s, 5 files).
- Repeat at 8ffb1b6, the data now also holding the site's own Excel export of the timetable (names inside), uploaded as a draft and a version: 17 files held names before (control). The clean took 92 s, changed 18 files, removed 0, left 0. 0 hits after the clean and 0 after the downloads were remade. The 3 kept `timetable.xlsx` have no Students sheet and keep Lessons.
- Through the branch's own upload path at fe122b2 (a real setup and a database timetable): import 200, 605 students with 0 name keys, save 200, draft 200 with 0 critical, publish 200.
- Through the branch's own upload paths at 328b27c, the controller, with the real setup files and main's own Excel export of the timetable (names inside), uploaded as draft, version, option and publish: files holding a name 0 after import and save, 0 after a database draft, version and option, 0 after publish and downloads, 0 after the Excel export upload; the 4 kept `timetable.xlsx` have no Students sheet and keep Lessons. The pairs seen by the kept-file check were 605 on the setup-only import, on each database upload and on each Excel upload, and 0 only at publish (the files were already clean). Main's export itself holds names (the control).
- **At fcd2aba, the controller, counts only.** A data folder made by main 097e89e's code (setup load, a database draft, version and publish, then main's own Excel export with names inside as a draft and version): 17 files held a name before. The clean's rewrites took 73 s and changed 18 files, removed 0 students. The site-start call returned at 73 s in state "listing". The listing ended at 76 s with 0 files to look at. 0 files held a name after the clean and 0 after the downloads were remade. The kept Excel timetables have no Students sheet and keep Lessons. 605 published students.
- **Whole-change privacy search, the controller (097e89e..fcd2aba, 50 files, 3,395 lines added):** 0 hits for the school's full name, private paths or the site's address; 0 of 605 real student names and 0 of 98 real teacher names appear in the added lines.

**Red runs shown** (the new test fails on the old code):

- Task 1: `ModuleNotFoundError` (the module did not exist). Task 6: the same, with `names_clean.py` moved aside.
- Task 3: the new tests run against the code before the change fail at the first step (the `/api/import` answer still held a name).
- Task 4: `students_paste.test.js` run against the old `app.js` fails.
- Task 6 fix round 2: the new test s5 fails with the old one-line `started` skip.
- Task 7 gap: the new upload test fails with `['draft/timetable.xlsx']` (builder).
- Task 7 fix round 1: `test_names_clean` run on the fec22f6 code in a scratch clone fails at the `left` assertion (builder).
- Task 7 smoke fix: the grid-sheet unit test failed first (builder).
- Final fix wave (builder, red output in `task-7-fixes-report.md`): item 1 (a Students list sheet kept) fails with the "still in an uploaded file after cleaning" refusal; item 2 (name columns) fails at `tests/test_nonames.py` with `('Student Name', None)`; item 3 (listing in the background) fails because the first run answers `done`, not `listing`.

Not shown red: the Task 5 fix (below), the three test points of the final wave (they add checks to existing tests), and `test_names_clean` against the first gap fix ("not re-run on old code", the builder says).

## Faults found late, and how

**1. The `smoke.py --full` failure.** On fd27a3c, the full suite failed at `smoke.py:1114`: `POST /api/draft` answered "The Students
sheet could not be read: its heading row is missing." Root cause (the Task 7 fixes builder): a solved timetable workbook has its own
"Students" sheet (the grids of per-student timetables, no "Student ID" heading), and `nonames` took it for the setup's student list.
Setups were never affected. Fix (2d1f315): a Students sheet in a workbook that has a Lessons sheet and no "Student ID" heading
in rows 1 to 8 is skipped; setups are read as before. Tests were added; the grid one failed first.

**2. The timetable-workbook gap.** An uploaded timetable `.xlsx` made from a setup with names holds `<id> <name>` and the name in its
Students grid. It was kept uncleaned as `timetable.xlsx` in the draft, saved versions, options and published folders. Every earlier
check missed it: the sentinel tests and the controller's real-data check used only database (`.sqlite`) timetables, never a timetable workbook, and the
one-off clean's fixture had none either. Found by the controller. Fixed in fe122b2: the Students grid sheet is removed
(the site reads only Lessons, Rule report, Read me, Recess and Choices used from the workbook), `<id> <name>` is scrubbed in every
other cell, link, comment and defined name, and the one-off clean does the same. The clean's fixture now makes its timetable with main's own Excel writer.

**3. The over-broad refusal.** The fix for the gap first added a whole-file search for any bare student name after cleaning,
refusing the upload if one was found. The review (opus, fd27a3c..fe122b2) called it Critical: it refused ordinary uploads, reproduced
on made-up data with a student named like a teacher's surname, a subject, a class code or a template word, for a setup-only import
and a database too. The controller's own real-setup run at fe122b2 was not refused, so the check had not hit on the real files; the
rule was still wrong. Replaced in 8ffb1b6 by the three-part rule in ruling 8, with a test for four such words through `/api/import`
and `/api/draft`. The review's smaller points went in the same round: sheet titles and defined names scrubbed, a workbook is a
timetable when it has Lessons and no Settings, `names_clean` checks a kept setup has Settings and a timetable has Lessons.

**4. Found by the whole-branch review (opus, 097e89e..328b27c): no Critical; ready after fixes.** All six were fixed in the
final fix wave (fe10756, fcd2aba) and a scoped re-review (opus, 328b27c..fcd2aba) found all six addressed and no new Critical or
Important. No second wave was run.
- I1: a Students list sheet in a timetable workbook was always refused with a misleading sentence. Now refused only when it is a grid (no Student ID heading in rows 1 to 8); a list sheet gets the same name-column check as a setup, and `clean_workbook` always cleans a timetable workbook (the list sheet and its links are kept).
- I2, a real leak: a Students column headed "Student Name" or "Full name" was never emptied or checked, so names stayed on disk (probed). Now every heading containing "name" is a name column (ruling 10); `workbook_students` also yields those columns' names so the clean can find them.
- I3: the clean's final listing scan read the whole volume before the site answered. Now in the background (ruling 9). A restart that finds `listing` does only the listing; with no names left on disk it cannot look, so it marks done with `listed: false`, keeps the earlier counts and `left`, and prints "could not look for what is left".
- M1: the printed line lacked the counts. There are now two lines, counts only: "... took N s and changed M files, removed K students with no ID." after the rewrites, and "... found L files to look at." after the listing.
- M2: README and `docs/DEPLOY.md` lines were false; fixed, and a DEPLOY section "Student names" added.
- Three weak tests strengthened: `test_no_names` now calls `student_view` and `code_slips_pdf` and asserts they are watched; the bare-word loop asserts the kept setup's Name column is empty; the sentinel placed only in the timetable file is scanned clean after upload.

Earlier, smaller faults found by reviews and fixed before each task closed: Task 1 (a bare-name replace could rewrite a teacher's name;
a Students sheet whose header row was deleted was read but not cleaned); Task 3 (the "S001 S001" label); Task 5 (Plan with AI rebuilt its names
with no check, ruling 4); Task 6 (the leftover sweep could delete the only published copy, ruling 5; a search blind to JSON `\u`-escaped and
differently-composed non-ASCII names; history words, memory use of the search, an unreadable `meta.json` now leaves the folder alone and lists it).

## Limits and what was NOT tried

Be blunt: these are not covered.

**Not seen in a browser or by hand**
- Plan with AI's refusal sentence and the seat-by-name sentence were not seen on screen (no AI key, no calendar). Tests cover them on the server.
- File upload on the Students step, downloads, print and phone width were not tried.
- The browser check was done before the Task 7 fixes and not repeated, and not re-opened after commits fec22f6 and later: the Admin Students change was never seen on screen.
- The inline ID-box refusal and a paste with an ID-less row (`stuApply`) have no test (Task 4 minor); the ledger asks that both be checked by hand.

**How the new tests were judged**
- The Task 5 re-reviewer judged by reading, not by running, that the new tests fail on the pre-fix code.

**Not tried at all**
- The 600-second edge (a clean cut off by the health check and finished in the background on the next deploy) was tried on made-up data only.
- Whether Railway keeps the old version serving after a failed health check, with a volume attached, is unverified.
- The clean is one-way on the only volume. A Railway backup first is the lead's call, and it would hold names until it is deleted.

**What the clean cannot do**
- The live volume's size is unknown. The real-setup copy was 61 MB; the live volume has more kept copies (versions, options, restore points, runs, history). The measured cost was about 20 s per 60 MB without kept Excel timetables, and 73 s of rewrites once they were in; each kept Excel timetable with 605 student grids costs tens of seconds. A live volume with many kept Excel timetables could pass 600 s.
- A PDF's page text cannot be searched (the embedded font is a subset). PDFs are checked through their outlines, titles and file names, and the downloads are deleted and remade.
- Files outside the list (`runs/` outputs, relief attachments, specials, `exams/` other than schedules) are searched, never rewritten. So `left` may not be empty on the live site; the lead is told the paths.
- A name typed in a Note column (or any other free-text place) is out of scope.
- Re-saving a kept `setup.xlsx` through openpyxl drops features it does not support.
- A resumed clean knows only the names still on disk (they are never written).
- A foreground clean that raises is not retried until the next restart. The site still starts.
- Names stored as JSON `\u` escapes are searched in the escaped and unescaped form; gzip, bz2, base64 and ASCII85 forms are not decoded.
- `/api/export` still returns the names a user's own workbook had (it keeps nothing; the spec leaves it so).

**Deferred minors, by task** (the ledger's list)

- Task 1: `clean_files` can leave the setup file cleaned when a later file raises (the files are in a temp folder; harmless). `clean_model` builds its scrub pairs from model students only. A stored setup value that is not a JSON dict is only pair-scrubbed. The Name header is matched after trimming where the reader uses the raw text; a mismatch shows as a refusal.
- Task 2: the scan's docstring says literal strings are parsed (only hex are); gzip, bz2, base64 and ASCII85 are not decoded.
- Task 3: `_uploaded_timetable`'s cleaning branch has no caller. Dead test lines (`books`, an `ol` alias). A weak "original is back" check for `code_slips_pdf`.
- Task 4: no test of `stuApply` refusing a paste with an ID-less row, nor of the inline ID-box refusal. `fn()` slicing in `studentview.test.js` is fragile. A header with no ID column gives per-row issues, not the one sentence.
- Task 5: `name()` with a `None` id; `name()` per row (carry below). The talk's step can set order "name" without a warning. `confirm_list` proceeds when names are no longer read (it sends no typed text).
- Task 6: `back()` prefers `published.new` by presence, not by time. Test s1 cannot tell which draft was put back (a marker was added in round 2). `_a_student` misses NFC/NFD forms (the final scan still lists them). The put-back of the hand-made no-ID add (entry 004) is no longer exercised: its id sorts after the ids the site writes, so it answers 404 (give it a lower id). The files-outside-the-list, PDF and openpyxl limits above.
- Task 7: a scrubbed sheet title equal to another sheet's name. (The `_clean_timetable` and `_students_list` docstrings were fixed in the final wave.)
- Parked after the last re-review (the controller's rulings, left as they are):
  1. `removed_students` may count a no-ID row with two name columns twice (old files; the figure is only a count).
  2. `docs/DEPLOY.md` line 73 says a database's Name is "emptied" when `clean_db` sets it to the ID; wording only.
  3. `clean_files` takes its pairs from the "Name" column only, so names under another "name" heading are emptied in the setup but not scrubbed from a timetable workbook made from a different copy. The Students grid is removed anyway and nothing else in the site's own workbook holds a name. Cost if wrong: an `<id> <name>` phrase with such a name in a hand-made workbook is kept.

**The earlier open minor is fixed.** A timetable workbook that carries a Students *list* sheet was always refused with a misleading
sentence (open on 8ffb1b6). Fixed in fe10756 (final wave, I1 above).

## For the deploy

What the lead will see on the first start:
- The rewrites run before the site answers; the site does not answer while they run. Measured on a copy: 20 s for 61 MB, and 73 s (rewrites) once kept Excel timetables were in it (fcd2aba). The listing of what is left then runs in the background (76 s in that run).
- Two printed lines, counts only, no name or path: "The clean of student names took N s and changed M files, removed K students with no ID." after the rewrites, and "... found L files to look at." after the listing. If a restart finds the listing unfinished and no names left on disk, it prints that it could not look for what is left.
- A marker file, `names_clean.json`, with the state, the time, the first start, counts, and `left` (relative paths cut short before any part that could hold a name). It says `running` while the rewrites work, `listing` while the background listing runs, and `done` at the end. A second start finds `done` and does nothing.
- Until the listing ends (a few minutes after the first start), `left` is not yet known, and the downloads are missing while they are remade.
- `left` may list paths the clean could not rewrite: an unreadable restore point, or files outside the list (relief attachments, specials) that still hold a name. Those are the lead's to look at.
- A paste, an upload or a seat remake that meets a student with no ID is refused with the count. The site had been keeping such a student by name. An old draft with a no-ID student refuses to publish until it is cleaned or replaced; the clean removes such rows (the live site's students are expected to have IDs, count 0).

If the deploy fails its healthcheck (the rewrites passed 600 s): deploy again. The marker is still `running`, and the next start does not
clean at import; it starts the site and finishes the clean in a background thread. This was tried on made-up data only; whether
Railway keeps the old version serving after a failed health check with a volume attached is unverified.
The clean is one-way on the only volume: a Railway backup first is the lead's call, and it would hold names until deleted. If the lead rolls back after a failed first deploy, the `started` rule (ruling 7) still
cleans a line the old code wrote afterwards when it holds a known name.

`railway.json` now says `"healthcheckTimeout": 600` (ruling 6).

The real student list must not be loaded before Stage 1 is live. Stage 1 alone is safe to deploy: everyone sees IDs and the Student ID is required.

**What Stage 1 looks like on its own until Stage 2** (from the whole-branch review): Plan with AI is off while students are
published; seating by name is refused; the ID shows twice on code slips, exam seat cards and attendance lists; lists are by ID, so
form teachers cannot hand out code slips by name; downloads are missing for a few minutes after the first start while they are
remade; old history lines may read "A student change (name removed)".

A skill version change goes with it: the skill's version moves from `2026-11.13` to `2026-12.1`
(the checks text now names IDs), and `ttgen/` and the skill's copy stay byte-equal (`tests/test_rules.py` passes).

## Carried to Stage 2

- **Task 9:** edit `ttgen/timetable_page.html` in both copies (the second edit). The page's Students list already shows no second ID when the name equals the ID; the names block must keep that.
- **Task 10:** gate the `exams.js` "seat by name needs the names" sentence on `ready()`; today it shows whenever "name" is chosen. Seat-by-name is refused only in Make; the remake orders by ID (ruling 3). Consider whether `plan/ai.py`, which still offers seat order "name", should stop offering it without names.
- **Task 11:** `name()` is called per row; use `get()` once per page. `static/admin.js` shows its Name column only when some row's name differs from its ID (`hasNames`); the read-only Name column on the Students step goes where Task 4 left a comment in `students()`. The Students step's search placeholder reads "Search ID or class".
- **Task 12:** the Student names card reads `names_clean.report()` (state, `started`, changed, removed, left; state can now be `listing`, and `listed: false` when a restart could not look). `left` holds paths only; the card lists them.
- **Task 13:** the talk's step can set order "name" without a warning (Task 5 minor).
- **Task 14:** extend the sentinel test with names read. Run the browser check again, including the pieces not tried here (the two refusal sentences, upload on the Students step, downloads, print, phone width). Counts on the real setup again.
- The deferred and parked minors above, if the lead wants them.

## 2026-12-19: the names source is the hub, not a Google Sheet

The lead's decision once students could sign in from the hub: the hub already holds each student's name against the same
ID, so a sheet would be a third list to keep. Changed, not committed:

- `student_names.py`: `_settings`, `_set_up` and `fetch()` only. `fetch()` asks the hub (`HUB_API_URL` +
  `/timetable-app/student-names`, header `X-Hub-Key: HUB_API_KEY`) and still gives rows under a heading row, so `parse`,
  the copy in memory and every test's fake `fetch` are as they were. The copy is a `Names` mapping that finds an ID
  whatever its letter case and spaces (`key`), because hub usernames are in small letters. No redirect is followed.
- The hub (repo CTSS portal, `ctss-hub-api`): `GET /timetable-app/student-names`, answered only to `TIMETABLE_APP_KEY`.
- Words on the Students step, the Admin list, the Admin card and the exam seat order say "the hub". The card's steps are
  the two Railway variables. `google-auth` is out of `requirements.txt`.
- New: `tests/test_names_hub.py`.

- Plan with AI (`plan/talk.py`): the list of names it hides is made from the names read from the hub (the published
  student holds the ID only), and its stamp counts them. With the hub's two variables already set, names are readable as
  soon as this is deployed, so this could not wait.

Still to do: the plan's Task 14 walk (every "on the way out" row, then the no-names scan). This branch is from main 097e89e, before hub sign-in (`accounts/hub.py`). Main must be merged in and every
suite run again, the no-names sentinel included, before a pull request. `tests/adminview.test.js` has one failing case
from the unfinished Admin card (it counts four `loadNames(` in `static/admin.js`; there are three).

## 2026-12-29: the lead's word "The hub", main merged in, the build finished

The lead asked again about a Google file, was shown both, and chose the hub. Main 02a0e98 is merged into this branch (103 commits;
18 files in conflict, both sides kept in each). The skill version stays 2026-12.1, newer than main's 2026-11.14.

- **Admin card test:** `tests/adminview.test.js` counted four `loadNames(`; the definition, the tab opening and the button are three.
- **Students step:** the names were asked for once per page, so a student added afterwards was marked "no name in the hub" until a
  reload. They are asked for again when a save, or someone else's, brings a new Student ID (`stuNewIds`).
- **`tests/test_names_source.py`:** the tests of how a read is started, kept, retried and reported, deleted by mistake in Task 11,
  are back and speak of the hub.
- **`tests/test_names_walk.py` (Task 14, step 1):** every GET address, as each kind of person, with names read; then the disk is
  searched. A student and a signed-out visitor get no name but their own; the kept downloads hold IDs only.
- One line on the Students step still said "the Google Sheet".
- **Browser, made-up data and a pretend hub:** search by name on the published timetable, the Students step's Name column, a student
  added while the page is open. Not tried in a browser: the Admin card, exam seating by name, a phone. Not tried at all: the real hub.

**Running the suites side by side:** the solver suites and those with a speed limit (`dt < 3`) fail when the machine is busy.
Run those one at a time.
