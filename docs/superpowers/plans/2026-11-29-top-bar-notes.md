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

## Not tried in a browser

- Printing (the timetable hides the bar in print; other pages have no print rule for it).
- `/draft/preview` with a real draft (the slot is tested in `tests/test_board.py`).
- Plan with AI with the AI switched on (the scratch server had it off; the switch entry is tested).
- Safari and iOS (`:has()` is used for the dark title row and the timetable's scroll padding; older browsers fall back to the light row and today's scrolling).
- A slow `/api/topbar` (the placeholder keeps the bar's height from the start).

## Small points left (for the whole-branch review to sort)

- `static/topbar.css` has no print rule, so pages other than the timetable print the bar.
- A teacher's Exams page is titled "Exams" while their tab says "Exam duties" (the page title was "Exams" before too).
- Old `.top` header rules in `static/style.css` are now unused.
- Test hygiene: `admin_says_settings` reads `static/admin.js` by a relative path and pins the missing History link weakly; the timetable slot text is spelled out by hand in two tests; `PAGES` does not cover the 503 reset page or the Student codes pages when codes are off or nothing is published.
- An empty line left inside Home's greeting header.
- `tests/test_students.py` can fail when run at the same time as other suites (a race in its folder reset; it was already there).
