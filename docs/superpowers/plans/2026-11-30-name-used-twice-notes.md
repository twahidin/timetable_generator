# A name used on two rows: build notes

Branch `name-used-twice` (from main 5d92ff8). Design `docs/superpowers/specs/2026-11-30-name-used-twice-design.md`,
plan `docs/superpowers/plans/2026-11-30-name-used-twice.md`. Built subagent-driven (four tasks, each reviewed), a
whole-branch review, one fix wave and its re-review. Skill version 2026-11.13.

## What it does

- Steps 1, 2 and 4: a room, class or teacher name on two or more rows (spaces and capitals ignored) is a red critical
  line on every row that has it, in the same words the server uses.
- Step 7 Will it fit? and the skill's own check: the same line, critical.
- Steps 8 and 9: one critical warning per repeated name under "The setup's lists" ("Name used twice"), with a
  "Go to step 1/2/4" button. Publish stays off; the server refuses Publish, the draft's printouts, its download and a
  saved version's download with the line's sentence. The red line above Publish, step 9's intro and the preview banner
  name the step where the critical lines are settled.
- Any other Publish failure answers "Could not publish the timetable: {what went wrong}" and is logged.
- Rows with a blank name on steps 1, 2 or 4 are left out of what is published (as the workbook path already left them
  out), so two blank rows no longer stop Publish.

## Rulings made during the build

- The browser check, the real-setup count, the suites and these notes were done by the controller, not Task 4's builder.
- Page and server read values the same way: a blank or a true/false value is no name; a whole number written as 40.0
  reads 40. A 6000-setup random comparison of the two checks gave no difference.
- Blank-named rows are left out of the published model (the final review found two blank rows still broke Publish).
- The final fix wave also took the gate wording, the saved-version download refusal, a comment, a narrower
  "no setup" answer on Publish (a KeyError is now said as itself) and two README lines.

## Known limits, left as they are

- Only the first repeated name's sentence is in the Publish/printouts/download refusal; step 9 lists them all.
- Names that differ only in capitals are flagged although the database would accept them (the design asks for it).
- Step 1 counts the line once per row (Critical · 2 for one repeated name); steps 7 and 9 count it once.
- Saved versions, Compare and the published page's counts are checked against today's setup, so a repeat shows there too.
- `/api/export` (a setup workbook plus a timetable, outside the draft) still fails without a sentence on a repeat.
- The saved-version download keeps a broad `except LookupError` (pre-existing).
- Python's and the browser's idea of whitespace and lower case differ on a few exotic characters only.

## Checks run

- Browser (scratch server, sample school, real clicks): step 1 line on both rows for "a1-01 " against "A1-01";
  step 7 critical; step 8 "The setup's lists" with only "Go to step 1"; step 9 Critical mistakes 1, Publish off,
  "Go to step 1" opens step 1; after the fix wave the gate line, step 9 intro and preview banner say step 1;
  renamed back: no line, Publish on; no console errors.
- The school's newest real setup (CTSS, counts only): 0 repeated names in each list today; one simulated repeat in each
  list gives exactly one critical line.
- Not tried in a browser: classes and teachers repeats (tested on the server and in Node only), the saved-version
  download refusal, a real Publish refusal message on the page (the server answer is tested in smoke).
