# A programme inside an event: build notes

Branch `event-programme`, from main c032cfc. Spec: `docs/superpowers/specs/2026-12-04-event-programme-design.md` (approved by
the lead on 4 December 2026). Plan: `2026-12-04-event-programme.md`. Built subagent-driven on 4–5 December 2026 (the lead's
choice): a builder and a reviewer for each task, a whole-branch review on the most capable model, one fix wave, and a
re-review. Made-up names only in the tests and in these notes.

## What was built

- `exams/programme.py` (new): the stored rows and everything worked out from them. That covers each class's spans, the
  programme hours, the team and a row's leaders on a date (stand-ins applied), busy lists, clashes, cut lines, the
  summary, vanished rows and change lines.
- `days.spans` / `days.stop_spans` replace `days._windows` everywhere. Spans that stop lessons are widened to period edges
  at the source, so the old containment rule stays as it was.
- Approval: the programme keys go into `public()` only for a programme. Stand-ins apply by date, at once, in both copies.
  A new publish is flagged for programme events only.
- Routes: create with `runs`, fill with `classes`, away with `dates`, `stand-in-off`, `who?away=&dates=`, the view's
  programme payload, and two PDFs (the programme day by day; one sheet per class).
- Pages:
  - How it runs, the Programme tab and Whole school;
  - the programme team with Which classes, Someone is away with Which days, and the stand-ins list;
  - the listing's place sentence and the re-published warning;
  - the main site's class, teacher and room items;
  - a student's `/me` and a teacher's duties card.

## Rulings (all in the build ledger, each with what it costs if wrong)

1. Task 1's snapshot keeps only the class names of `day_view`'s `window`. Task 2 changed that value's shape on purpose.
2. PDF pages are counted with `/Type\s*/Page\b(?!s)`.
3. Timing bar: under 1 s, and no more than 10% or 50 ms (whichever is larger) slower than main.
4. Page browser checks were run by the controller, right after each page task's review.
5. The one allowed edit to an old test: `tests/test_exams.py:159` (`window` as a list, same value).
6. A programme's busies follow the stored row order; `check` keeps rows sorted.
7. The team busy carries no classes, and every row gives its own busy. An exam paper in a class's gap between rows is
   therefore not a clash.
8. For a programme, `/who` without `away` or dates answers with empty groups.
9. `tests/test_routes.py` gained the three new route names (additions only).
10. The teacher's duties card in `static/exams.js` was found in the browser after the final review. It was fixed as a
    round on Task 9, not as a second final fix wave.

## Checks

- Every suite on the final code: 43 Python suites, 38 node page suites, `node --check` on every page script, and
  `test_typed`, `test_helper`, `test_fixes` and `smoke` with `--full`. All exit 0.
- The one-block snapshot still matches. One-block events, exams and the common test give exactly what they gave on main.
- **The school's newest timetable database** (a scratch copy; counts and hashes only; the copy was deleted afterwards):
  - a made-up one-block event gives the same answers on main and on the branch (hash `16af9d4b4f1dabae`);
  - a made-up orientation week for the first level (5 days, 31 rows, a team of 18 form teachers) gives 260 lessons
    stopped, 117 relief backups, 20 busy people, 0 clashes and 0 send errors;
  - timings: event view 0.044 s, `/api/day` 0.002 s (main 0.001 s), relief's busy and stopped lessons for a whole day
    0.005 s (main 0.002 s).
- **Browser checks** (scratch server, made-up school, made-up 2027 term, real clicks and typing):
  - every Programme tab control, Copy this day, both PDFs, and switching to one block and back;
  - the team fill, send and approve, a Monday-only stand-in and taking it off;
  - a date that stops being a school day (red chip, ✕, grey again);
  - changes sent and approved;
  - the main site for a class, a row leader and a team member on 4 Jan 2027, and at phone width;
  - a student's `/me` and a teacher's duties card;
  - every old control of a one-block event.

## Not tried in a browser

- The main site page's own duties panel for a teacher (staff mode). Page tests cover it.
- Relief's Today page with a programme approved. Its calculations were timed directly; the route needs a relief-team
  sign-in.
- Taking the "Yes" answer of the confirm boxes (narrowing Who under a row, moving the dates, copying over rows). The
  browser pane answers No to `confirm()`. The logic is tested in node (`narrowRows`).

## Left for later (minor, from the reviews)

- Code: small code tidy-ups (a duplicated `_merge`, the room loop written three times, stale docstrings).
- Wording: a renamed row's change line does not name the old activity.
- Gone names: a class name the new timetable dropped cannot be unticked in the For box. `vanished` checks classes, rooms
  and leaders, but not a row's levels or the team.
- Small gaps: no "Loading…" while Who takes it loads, and the page's date is the browser's.
- Not in this version (spec non-goals): student leaders, a rotation planner, copying a programme to next year.

## For the lead after the deploy

Before orientation week, check one real student's page and one class sheet. The lists of lessons that stop and need
relief come from the timetable on the main site, so they are right only once the 2027 timetable is published there.
