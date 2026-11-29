# One top bar on every page: design

Date: 2026-11-29. Branch `top-bar`, from main 03d9f67.
Mockups: `2026-11-29-top-bar-mockups.html` in this folder (clickable; the names and numbers in it are made up).

## Why

The lead, in their words: "right now all the home button appears, some do not .. it is not very consistent, I need to change the navigation bar and it should be consistent, visible and intuitive." In the same message: "change the Ways In under People and Access to Settings."

Today every page writes its own header by hand, so each page offers a different set of buttons:

| Page | Way back to Home today | Its other header buttons today |
|---|---|---|
| Home `/home` | is Home | Change password, Sign out (links in the greeting) |
| Committee page `/` | Home, only when signed in by name | Published timetable (new tab), Relief settings, Exams, History, Admin, Sign out |
| Published timetable `/timetable` | "Committee page" for the committee, "Home" for others, "Relief" for a relief stage 1 session, none for a shared code | Excel (all), PDFs (zip), Sign out |
| Relief `/relief` | none | Your timetable, Relief settings, Sign out |
| Relief settings `/relief/settings` | none | Committee page + Published timetable, or Relief + Your timetable; Sign out |
| Exams `/exams`, `/exams/<id>`, `/events/<id>` | none | Exams (the same page), Exam settings, Sign out |
| Exam settings `/exams/settings` | none | Exams, Sign out |
| Plan with AI `/plan` | none | Exams, Sign out |
| Admin `/admin` | Home | Sign out (and a History link among its tabs) |
| History `/history` | Home | Sign out |
| Compare versions `/compare` | Home | Sign out |
| Student codes `/student-codes`, Reset a password `/staff-reset` | "← Back" link inside the card | no header at all |

Also: Exams, Admin and History all show the relief logo ⇄. The Admin button opens a page titled "People and access". The person's name shows only on the committee page.

## Goals

1. One bar at the top of every signed-in page, in the same place, in the same order and with the same look.
2. Home is always the first tab for anyone who has a Home page.
3. The bar lists what the person can open, and it is built from the same list as their Home tiles (`TILES` / `_tiles` in `app.py`), so the bar and Home can never disagree.
4. From any page to any area in one click.
5. On a phone the bar folds into one Menu button that lists the same things.
6. The Admin page's "Ways in" tab is called "Settings".

## Non-goals

- No change to who may open what. Every page and call still checks rights on the server as today (`need()`).
- No change to the inside of the pages: Relief's own row of tabs, the published timetable's own tabs, step 1 to 9, the Admin page's Staff and Students tabs all stay as they are.
- The sign-in pages (`/login`, `/login/password`, `/login/recover`, `/account/password`, `/student`, `/admin/first`) and the one-line message pages made by `page()` (for example "Not published yet", "Code no longer valid") stay as they are, without the bar.
- The timetable HTML that the skill and the downloads make for use away from the app gets no bar.

## Anti-goals (a failure even if it works)

- A tab that leads to a page the person cannot open (a refusal behind a tab).
- The bar and the Home tiles disagreeing about what someone can open.
- A page losing a way somewhere it has today. Every header button that goes away must be in the bar, in its area's switch, or stay on the page.
- A page that waits for the bar. The page must work, and look settled, while the bar is still loading or if it fails.

## Approaches

**What the lead saw (mockups) and picked:**

- **A. One bar with your areas** (picked on 2026-11-29). The bar is the Home page in a strip; the area you are in is lit; pages that belong to an area sit in a small switch under the page title.
- **B. Home and a trail.** The same Home button on every page plus "Home › Exams › Exam settings"; each page keeps its own buttons. Smaller change, but no one-click move between areas and the page buttons still differ.
- **C. A menu down the left side.** Dropped before the mockups: the committee page and the published timetable already use the left side for the steps and the lists.

**How it is built (my call; the lead talked about outcomes, not the how):**

1. **Chosen: one shared bar, filled by one server answer.** A new `static/topbar.js` and `static/topbar.css` that every page loads. Each page has an empty placeholder at the top and says which area and which page it is. The script asks the server once (`GET /api/topbar`) what this person can open and draws the bar. The server works the list out from the same `TILES` list and rights as the Home tiles.
2. Dropped: the server writes the bar into each page. Most pages are sent as plain files (`send_static_file`), and the published timetable page is cached per kind of viewer (`pub["views"]`), not per person, so a per-person bar written by the server would break that cache.
3. Dropped: fixing each page's hand-written header. That is how the pages drifted apart in the first place.

## The bar

Left to right (see the mockups, option A):

1. **The logo ▦**, the same on every page, and on wide screens the school's name from the setup beside it (cut short with "…" when long). It takes a person to Home. For a session with no Home page (a shared code, a student code) it is not a link.
2. **The tabs**, in this order, each shown only when the person can open it:
   Home · Committee · Timetable · Relief · Exams · Admin · History · More ▾
   - The order is the Home tiles' order, with Home first.
   - "Exams" is called "Exam duties" for someone who has the duties page in place of Exams (the `DUTIES_TILE` case on Home).
   - For a student, the Timetable tab is called "Your timetable".
   - **More ▾** holds Student codes and Reset a password, when the person has them. When a person has neither, there is no More.
   - **Plan with AI** is not a tab. It is in the Exams switch (below), and only when the server has the AI on (`plan_ai.enabled()`), as on Home today.
   - A tile that Home shows greyed (signed in with a code, the page needs the password: Committee page, Admin, Reset a password) is shown greyed in the bar too, with the same words as a tooltip ("Sign in with your password to open this.") and the same link (`/login/password`).
   - Each tab opens the first page of its area the person can open (for example the shared committee code's Relief tab opens Relief settings, because `/relief` sends that code there).
3. **The person**, on the right: initials in a circle and their name, which opens a small menu with
   - who they are: group and committees, as a line (for example "SH · Timetable committee, Relief team, Admin"),
   - how they signed in ("Signed in with your password" / "with your code", today's line on Home),
   - Change password, only for a password session (as on Home today).
   For a shared code there is no person: the bar shows the code's name instead (`SHARED_AS`, for example "Shared committee code"), with no menu.
4. **Sign out**, always visible, last.

The tab of the area the page belongs to is lit (white, navy text, a blue line under it) and carries `aria-current="page"`.

### Which area each page belongs to

| Page | Area lit | The switch under the page title |
|---|---|---|
| `/home` | Home | none |
| `/` committee page, `/compare`, `/draft/preview` | Committee | none |
| `/timetable`, `/me` | Timetable | none |
| `/relief`, `/relief/settings` | Relief | Relief · Relief settings, when the person can open both; no switch when only one |
| `/exams`, `/exams/<id>`, `/events/<id>`, `/plan`, `/exams/settings` | Exams | Exams and events · Plan with AI · Exam settings, each only when the person can open it; an exam or event page lights "Exams and events" |
| `/admin` | Admin | none; the page keeps its own tabs (below) |
| `/history` | History | none |
| `/student-codes`, `/staff-reset` | More (lit, with the page's name in the open menu marked) | none |

### Under the bar: the page title row

Each page keeps its own title and one-line description, moved out of today's header block into a row under the bar (left), with the area's switch and the page's own buttons on the right. Today's per-page logos (⇄ on Relief, Exams, Admin, History, Plan with AI, Compare; ▦ on the committee page) go; the bar's logo is the only one.

### What moves where, page by page

- **Committee page:** Published timetable, Relief settings, Exams, History, Admin, the name, Home and Sign out leave the header (all are in the bar now; Relief settings through the Relief tab). Staying on the page, in the title row: the setup kind badge ("Secondary · …"), Undo, Redo, the saved state, the "others editing" badge. The shared-code warning and the "No admin account yet" notice stay where they are.
  - **The waiting count moves to the bar.** Today the committee page's Exams button reads "Exams · 2 waiting" when exams, tests or events wait for the committee's approval (`examsWaiting()` in `static/app.js`, looked up about every half minute from `/api/exams` and `/api/events`). In the bar, the Exams tab carries the same count ("Exams · 2 waiting", or a small number badge on the tab; the phone Menu shows it beside Exams), on every page, for the same people who see it today, refreshed about every half minute while a page is open. It is not shown when nothing waits.
- **Published timetable:** the way-back button ("Committee page" / "Home" / "Relief") and Sign out move to the bar. Search, the problems count, Excel (all), PDFs (zip) or Class PDFs, the date and the light/dark switch stay in the page's own row. The bar follows the page's light/dark choice. A relief stage 1 session (`_relief_stage_1()`) gets the bar its rights give it, like everyone else.
- **Relief:** "Relief settings" moves to the switch. "Your timetable" stays on the page, in the title row, because it opens the person's own timetable directly (`/timetable#teachers/<name>`), which the Timetable tab does not.
- **Relief settings:** its links (Committee page, Published timetable, Relief, Your timetable) go; all are in the bar or the switch.
- **Exams:** "Exams" and "Exam settings" move to the switch; the "Plan with AI" button on the list goes (it is in the switch). "Open in Plan with AI" inside an exam stays.
- **Exam settings, Plan with AI:** their "Exams" link goes (it is the switch).
- **Admin:** "Home" goes. The History link among its tabs goes (History is in the bar). The title row says "Admin", with the line "People and access: who can do what, and how they sign in." so the page has one name.
- **History, Compare versions:** "Home" goes.
- **Student codes, Reset a password:** get the bar above their card; the "← Back" link goes.
- **Home:** the greeting stays ("Hello, …"), with the tiles and the "Since you last signed in" box. The line under it ("Signed in with your password · Change password · Sign out") goes: those are in the person menu and the bar.

Links inside page bodies (for example "Back to Home" at the foot of the exam duties list, "Back" in error cards) stay as they are.

### What stays on screen while scrolling

Today every page's header is pinned to the top of the screen while the page scrolls (`.top` in `static/style.css`, `header.top` in the timetable template), except on a phone (`.top` is not pinned below 640 pixels).

- **The bar is pinned on every page**, at every width, so it is always visible.
- **On the committee page and the published timetable, the page's title row is pinned too**, directly under the bar, because it holds what stays on screen there today: Undo, Redo and the saved state; the timetable's search, problems count and downloads. On these two pages the title row is one line, kept as short as it can be, so that the bar and the row together cover little more of the screen than today's header. The things pinned below the header today follow the new height (on the committee page `.steps`, `.issues` and `.bulk` at 76 pixels, and `.issues`' height; on the timetable `.browse` at 122 pixels and its height).
- **On every other page the title row scrolls away with the page.** Its header buttons today are only links, and those move into the bar.
- **On a phone** only the bar is pinned (one slim line); the title row scrolls, on every page.

### On a phone

Below a width where the tabs no longer fit on one line (about 900 CSS pixels; the builder sets the exact value), the bar shows: the logo, the name of the area you are in, and a Menu button. Menu opens a panel listing the same tabs (the lit one marked), then the More items, then the person's line, Change password and Sign out. The panel closes with Close, with Escape and when a link in it is used. The page's switch becomes a row that scrolls sideways.

### Loading and failure

- The placeholder has the bar's height from the start, so nothing on the page jumps when the bar arrives.
- If `/api/topbar` fails or is slow, the bar shows the logo and Sign out only, and nothing else on the page waits for it.
- When the session has ended (`401`), the bar shows Sign in in place of Sign out.

## The server answer `GET /api/topbar`

Open to every signed-in session (any right). It returns, worked out from the session's rights and `TILES`:

- whether there is a Home (a person signed in by name),
- the tabs, in order, each with its key, label, link and whether it is greyed (and the greyed words),
- the More items,
- the Relief and Exams switches (label and link of each page the person can open),
- the person (name, initials, the group and committees line, the signed-in-with line, whether Change password applies), or the shared code's name, or the student line,
- the school's name for the logo.

Nothing private beyond what the Home page already shows the same person. The list must come from the same code that makes the Home tiles, so a change to `TILES` changes both.

## The Admin page: Ways in becomes Settings

| Where | Now | After |
|---|---|---|
| Admin tab | Ways in | Settings |
| Admin subtitle (today's header) | Who can do what, and the ways in. | People and access: who can do what, and how they sign in. |
| Admin tile line on Home (`TILES`) | Staff, students and the ways in | Staff, students and sign-in settings |
| First column of the Settings table | Way in | Way to sign in |
| A person's card on the Staff tab (added while planning) | Way in | Way to sign in |

What the tab does does not change. Code names inside (`ways`, `/api/admin/ways`) stay; only words people read change. The Admin tabs become Staff (n) · Students (n) · Settings.

## The published timetable page template

`ttgen/timetable_page.html` is also the page the skill writes for use away from the app, and the skill keeps an identical copy (`skill/school-timetable-generator/scripts/ttgen/timetable_page.html`). The bar is added only when the app serves the page and asks for it (a new key in the page's `APP` settings, for example `topbar: true`, set by `/timetable`, `/me` and `/draft/preview`); without it the page is exactly as today. Both copies stay identical. The bar is drawn by the page loading `/static/topbar.js` at serve time, so the cached page (`pub["views"]`) stays one page per kind of viewer.

## Checks the build must pass

1. For every kind of session (committee lead by password; a head by password and by code; a teacher by password and by code; the shared committee, heads', teacher and student codes; a student's personal code; a relief stage 1 session; someone with Exams and events access until a date): the tabs in `/api/topbar` match the Home tiles for that session, and every tab, More item and switch link opens for that session (no refusal). Greyed items match Home's greyed tiles.
2. Every page in the "Which area" table has the placeholder, loads the two files and names its area; every page in the non-goals list does not.
3. The script's drawing is a pure function tested on its own (like `adminview.test.js`): given an answer and an area, the right tabs, the lit one, More, the person, the phone panel.
4. The timetable template: the last `<script>` passes `node --check`; without `topbar` in `APP` the page's HTML is unchanged; both copies are identical.
5. Every existing suite, quick and `--full`.
6. In a browser, with real clicks: every page at computer and phone width; the published timetable in light and dark; the More and person menus and the phone panel open and close (click, Escape, outside click); the committee page's Undo, Redo and saved state still work; no layout jump when the bar arrives.
7. In a browser, scrolled down: the bar stays on screen on every page; on the committee page and the published timetable the title row stays under it, and the step list, the warnings list, the bulk bar and the timetable's list sit just below without being covered or leaving a gap.
8. The Exams tab shows the waiting count when something waits (make one waiting exam on a scratch data folder), on a page other than the committee page too, and nothing when nothing waits; someone who does not see the count today does not see it.

## Decided by the lead

- Option A (2026-11-29).
- "Ways in" becomes "Settings" (2026-11-29).

## My calls, which the lead can change

These were listed on the mockups page under "Calls I made":

- The tab names: Home, Committee, Timetable, Relief, Exams (Exam duties for teachers), Admin, History. (Asked on the mockups page; not yet answered.)
- Student codes and Reset a password sit under More.
- Plan with AI sits under Exams; Relief settings under Relief.
- Sign out stays a visible button; the name opens the small menu.
- One logo on every page, which also takes you Home.
- The published timetable opens in the same tab, like every other area (today the committee page opens it in a new one).
- A student or a shared code has no Home page, so their bar shows only what they can open and Sign out.
- The History link leaves the Admin page's tabs.

Settled after a fresh reader checked this document (both follow from the anti-goal "a page losing something it has today"):

- The committee page's "Exams · 2 waiting" count moves to the Exams tab in the bar, on every page, for the people who see it today.
- The bar is pinned on every page; on the committee page and the published timetable the title row is pinned under it, so Undo, the saved state and the timetable's search stay on screen as today; elsewhere the title row scrolls away.

## Left to the builder

The exact look within the mockups' style (sizes, the phone width), the placeholder's markup, how each page names its area (for example `data-area` / `data-page` on the placeholder), how the published timetable page loads the script, and the order of the work.
