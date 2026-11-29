# One top bar: build notes

Branch `top-bar`, from main 03d9f67. Design `docs/superpowers/specs/2026-11-29-top-bar-design.md`, plan `2026-11-29-top-bar.md`.
Built subagent-driven on 2026-11-29: a builder and a reviewer per task, one fix round on Tasks 2, 4 and 8.

## Rulings made while building

- **Slot order on the published timetable:** link, script, then the placeholder, so the placeholder sits right before the page's own `header.top` and `#topbar + header.top` matches. (The plan's order put the script in between.)
- **Pages without a switch:** Home, Student codes and Reset a password have the placeholder but no title row; the script draws the switch only where `#tbswitch` exists.
- **The committee page's pinned row** holds the title only (no subtitle), so it stays one line (52px, `--tb-row-h`); the setup badge shrinks with an ellipsis.
- **Stacking:** the bar is z-index 19 and the pinned row 18, under every overlay, dialog, popup and toast on every page (the lowest is 20), above all sticky page content (the highest is 6). The published timetable's own header is 17 when the bar is there, so the bar's menus open over it.
- **Phone, published timetable:** the page's header is `position:relative; top:0` at 900px and below (not pinned, but its z-index still applies), so its search results open over the page. The plan said `static`, which put the results under the tabs and cards.
- **Fallback:** the timetable template writes `var(--tb-h,52px)`, so its header stays pinned if `/static/topbar.css` fails to load.
- **Keyboard:** opening or closing a menu keeps focus on its button; Escape closes and returns focus.
- **The committee page's waiting count** now comes from `/api/topbar` (`waiting`), counting exams, tests and events waiting or with changes, for sessions with the committee right; the page's own `examsWaiting()` is gone.
- **Relief stage 1 sessions** get the bar their rights give them (Home, Timetable, Relief, …), like everyone else.
- One wording beyond the design's table, agreed in the plan: a person's card on the Staff tab says "Way to sign in" too.

## Tests changed beyond the new ones

- `tests/test_routes.py`: the route table lists `/api/topbar`; the Home and committee-page assertions now check the bar's placeholder instead of the removed links and greeting line.
- `tests/test_relief.py`, `tests/test_exams.py`, `tests/exams.test.js`, `tests/test_board.py`: assertions on removed header text or the removed waiting counter now check the bar (or were dropped with the Plan button).

## Checked in a browser (built-in browser, scratch server with made-up data, real clicks)

- The lead (SH, timetable committee, relief team, admin): Home, the committee page (practice copy of the sample), Relief, Relief settings, Exams, Admin's Settings tab, History, Student codes, the published timetable. The right tab is lit on each; the switch on Relief and Exams.
- More, the person menu and the phone Menu: open with a click and stay open; close by a click outside, Escape (focus back) and Close.
- Committee page scrolled: the bar and the Undo row stay; the step list and warnings sit 12px under them. Undo and Redo work from the pinned row. A student's panel covers the bar and the Undo row.
- Widths 1150, 1000 and 901: the lead's full bar on one line, nothing cut or overlapping (the name becomes initials below about 1150). 900 and below: the phone layout.
- Published timetable: the bar follows dark mode; the page's own header is pinned under it with Excel and PDFs only; the More menu opens over that header; on a phone the search results open over the page.
- A teacher by code: Home, Timetable, Relief, Exam duties, History, More (Student codes); no switch on Exams.
- A student's own timetable (`/me`): logo, Your timetable, Student, Sign out; no Home; the page renders on a real model.
- No console errors on any page opened.
- The waiting count: "Exams · 2 waiting" on Home, Relief, Exams, Admin and the published timetable, from a scratch server whose count was stubbed to 2 (the count itself was checked by the final reviewer against real schedule files: an exam waiting, a test with changes and an event waiting give 3 for the committee, nothing for a teacher). Not seen: the 30-second refresh changing the number while a page is open (unit-tested).
- Widths seen: 1440, 1150, 1000, 901 (one line) and 375 (phone). The final reviewer checked 901, 1151 and 1200 with a 66-character school name, a 50-character person name and "Exams · 12 waiting": nothing overlaps; 1200, where the school name appears, is the tightest, with 10px to spare.

## Not tried in a browser

- Printing (the timetable hides the bar in print; other pages have no print rule for it).
- `/draft/preview` with a real draft (the slot is tested in `tests/test_board.py`).
- Plan with AI with the AI switched on (the scratch server had it off; the switch entry is tested).
- Safari and iOS (`:has()` is used for the dark title row and the timetable's scroll padding; older browsers fall back to the light row and today's scrolling).
- A slow `/api/topbar` (the placeholder keeps the bar's height from the start).

## Whole-branch review (opus): ready to merge, no Critical or Important

Fixed after it, in one round (5380c1f): the bar's script no longer holds up Home, Student codes, Reset a password, the published timetable and a student's own timetable (`defer`); a teacher's Exams page is titled "Exam duties"; on the committee page "Show on step 8" and other jumps no longer land under the pinned row (scroll padding); the 30-second refresh redraws only when something changed; the switch has a name for screen readers; printing hides the bar on every page; three test-hygiene points. Not seen in a browser: the teacher's title, the scroll padding, printing.

## Small points left

- **For the lead:** the committee page's Timetable tab now opens in the same browser tab (the design's call), so leaving the committee page that way loses Undo/Redo history; before, "Published timetable" opened a new tab and Undo survived. The step 8/9 Preview still opens a new tab.
- The committee page's pinned row looks crowded at about 901px while the app is offline (the offline note wraps the title); nothing overlaps or escapes the row.
- Old `.top` header rules in `static/style.css` are now unused (keep `.sub`: the admin page still uses it).
- Tests: the timetable slot text is spelled out by hand in two tests; `PAGES` does not cover the 503 reset page or the Student codes pages when codes are off or nothing is published.
- An empty line left inside Home's greeting header.
- `tests/test_students.py` can fail when run at the same time as other suites (a race in its folder reset; it was already there).
- `tests/test_typed.py`, `test_helper.py` and `test_fixes.py` `--full` failed once on a very busy computer with "the solve did not finish in the time given"; the branch does not touch the solver. See the comparison with main below.

## The slow suites, compared with main (2026-11-29, evening)

| Suite (`--full`) | Branch | main 03d9f67 |
|---|---|---|
| test_typed | failed once (the solve), then passed: 34 typed checks | passed: 34 |
| test_helper | passed: 22 | passed: 22 |
| test_fixes | passed: 77 | passed: 77 |
| smoke | passed: 104 | not run |

Earlier the same day, with the computer very busy (load average about 29), test_typed, test_helper and test_fixes all failed with "the solve did not finish in the time given". These suites solve a sample afresh with a time limit, and the branch does not touch the solver. Every quick suite passes on the final code (81 of 81, Python and Node, with `node --check` and both skill copies equal).
