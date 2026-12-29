# Publish from the School calendar: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publishing moves from step 9 of the committee page to the School calendar part of Relief settings.

**Architecture:** Step 9's drawing becomes a pure script, `static/publishview.js`, used by both pages. A second script, `static/publish-box.js`, runs it on Relief settings against the publish routes that exist today. Step 9 comes off the committee page last, so no commit is without a way to publish.

**Tech stack:** Flask, plain JavaScript, no build step. Python tests are plain scripts; page tests run with Node and `tests/dom.js`.

**Spec:** `docs/superpowers/specs/2026-12-24-publish-on-calendar-design.md`. (`2026-12-24-publish-by-term-design.md` is set aside: build nothing from it.)

## Global Constraints

- What a publish does, who may publish, how the calendar is saved, and how anything reads the timetable stay as they are. `store.py`, `draft.publish` and `students.py` are not touched.
- Publish, downloads and codes are the timetable committee's only, on the page and on the server.
- The server's sentences are shown word for word. A 401 goes to `/login`.
- Every text from the server goes through `esc()`.
- Dates in new sentences: `26 Nov to 30 Dec 2026`; the first year only when the years differ. "Today" is `relief_lessons.today()` from the server, never the browser's clock.
- Made-up names in tests. The repository says only "CTSS". No em dashes in new sentences on the page.
- `static/app.js` is also changed on the unmerged branch `names-in-google`: move code, do not tidy lines around it.
- Commit on the local branch `publish-by-term` only. No push, pull request, merge or deploy without the lead's word.
- Python: `PY=../timetable_generator/.venv/bin/python`. Every command runs from the worktree's root.

## Review Focus

1. Someone types a holiday, does not save, and opens Publish: nothing typed is lost, and Publish says why it waits. (Task 3)
2. Another tab changes the draft while Publish is open: a refusal shows the new list, never the old one with a working button. (Task 3)
3. A change made on step 8 a moment before pressing "Publish on the School calendar" is sent before the page is left. (Task 4)
4. A relief team member, or a head with settings, opens the page: no publish, no codes, and no error from asking for them. (Tasks 2, 3)
5. A browser that last stood on step 9, or an old History line, lands somewhere sensible. (Task 4)

## Files

| File | Change |
|---|---|
| `static/publishview.js` | new: pure drawing, moved out of `app.js`, and the words about terms |
| `static/publish-box.js` | new: state, fetches and clicks of the Published timetable part |
| `static/relief-settings.js`, `.html` | the part's place in School calendar, the Terms table's width |
| `static/app.js`, `static/index.html` | uses `publishview.js`; step 9 goes; step 8 gets Printouts and the button |
| `app.py` | `published` and `today` in the settings reply; two counts in the status; history wording |
| `static/history.js`, `static/renames.js`, `static/draft.js`, `README.md`, `docs/DEPLOY.md`, `skill/school-timetable-generator/SKILL.md` | wording and links |

---

### Task 1: Step 9's drawing in its own script

No change that anyone can see.

**Files:** Create `static/publishview.js`, `tests/publishview.test.js`. Modify `static/app.js` (4116-4180, 3607-3620, 4046, 6348-6373), `static/index.html:48`.

**Interfaces:**
- Consumes: `Draft` (`static/draft.js`) and `Renames` (`static/renames.js`), as globals in a page and by `require` under Node.
- Produces the global `PublishView`, exported for Node as `renames.js` does:
  - `esc(s)`, `draftHead(j)`, `warnHead(w)`, `fixList(fl, newest)`, `otherSchool(j)`, `configLine(j, link)`, `choicesUsedHTML(used, problems, n)`, `ruleReportHTML(report, typed)`, `renamedHTML(xs)`, `publishedMsg(j)`: moved as they are.
  - `draftHTML(j, o) -> string`: `publishHTML` without `!j`, loading and `j.published`. `o = {published, pairs, picks, stepBtn(w), hold, after}`. `stepBtn` gives a critical line's button. `hold` is a sentence that also turns Publish off, shown when nothing critical or renamed does. `after` is HTML drawn in place of the button row, or `""`.
  - `publishedHTML(p, o) -> string`: `paintPublished`'s HTML after its `<h2>`. `o = {status, filesBehind, typed, choices}`.

- [ ] **Step 1: Failing test.** `tests/publishview.test.js`, plain asserts, one made-up draft and published record:

```js
const V = require("../static/publishview.js");
const j = { school: "Test School", timetable: "2027", lessons: 2, classes: 1, teachers: 1, students: 0, config_state: "same", config_id: "c1", setup_version: "v1",
  warnings: [{ key: "a|1", crit: "room", kind: "room", group: "g", text: "Room <1> twice", strength: "Must", where: { cls: "1A" } }], critical: 1, fixes: [] };
const o = { published: { at: "24 Dec 2026, 10:15" }, pairs: [], picks: {}, stepBtn: w => `<button data-k="${V.esc(w.key)}">x</button>`, hold: "", after: "" };
let h = V.draftHTML(j, o);
assert.ok(h.includes("Critical mistakes · 1") && h.includes("Room &lt;1&gt; twice") && h.includes('data-k="a|1"'));
assert.ok(/id="pbPublish" disabled/.test(h) && h.includes("1 critical mistake to settle on step 8 first."));
const clean = Object.assign({}, j, { warnings: [], critical: 0 });
h = V.draftHTML(clean, o);
assert.ok(!/id="pbPublish" disabled/.test(h) && h.includes("Publishing replaces the timetable published 24 Dec 2026, 10:15."));
h = V.draftHTML(clean, Object.assign({}, o, { hold: "Save your changes on this page first." }));
assert.ok(/id="pbPublish" disabled/.test(h) && h.includes("Save your changes on this page first."));
assert.ok(!V.draftHTML(clean, Object.assign({}, o, { after: "<b>sure</b>" })).includes("pbPublish"));
h = V.publishedHTML({ at: "24 Dec 2026, 10:15", ok: true, classes: 1, students: 3, personal: true, files: { books: { classes: "x" } } }, { status: { codes: {}, volume: true }, filesBehind: false, typed: 0, choices: 0 });
for (const x of ["/files/excel", "/files/zip", "/files/book/classes", "/api/code-slips.pdf", "/api/codes.csv", "Access codes"]) assert.ok(h.includes(x), x);
```

- [ ] **Step 2:** `node tests/publishview.test.js`. Expected: cannot find module.
- [ ] **Step 3: Move the code.** `app.js` takes the names it still uses with one `const { ... } = PublishView;` and deletes its own copies. `publishHTML(j)` and `paintPublished()` stay in `app.js` as short callers until Task 4. `index.html` loads the script after `draft.js`. Keep every sentence as it is.
- [ ] **Step 4:** `for f in tests/*.test.js; do node $f || echo FAIL $f; done`. Expected: no FAIL.
- [ ] **Step 5:** Commit: `Step 9's drawing in its own script`.

### Task 2: What the page needs from the server

**Files:** Modify `app.py` (`_relief_settings_reply`, `pub_info`). Test: `tests/test_relief.py`, `tests/test_routes.py`.

**Interfaces, produced:**
- `GET` and `PUT /api/relief/settings` also answer `published: {at, source}` and `today: "YYYY-MM-DD"`.
- `/api/status` `published` also has `typed` and `choices` (whole numbers): the setup's typed rules and valid second choices, counted as `draft.info` counts them (`draft.py:274-275`), 0 with no setup.

- [ ] **Step 1: Failing tests** in `test_relief.py`, using its `committee()`, `staff()` and `published()`:
  - `the_settings_say_what_is_published`: the reply's `published == {"at": <meta published_at>, "source": <meta source or None>}` and `today == relief.lessons.today().isoformat()`, for the committee and for a relief team member. The team member's reply has no `files`, `problems` or `students` under `published`.
  - `the_relief_team_cannot_publish_or_take_codes`: a relief team member gets 403 from `POST /api/draft/publish`, `GET /api/draft`, `/api/draft/renames`, `/files/excel`, `/api/codes.csv` and `/api/code-slips.pdf`.
  - In `test_routes.py`, `status_counts_typed_rules_and_choices`: a setup with one "In words" rule and no choices gives `typed == 1`, `choices == 0`.
- [ ] **Step 2:** `$PY tests/test_relief.py; $PY tests/test_routes.py`. Expected: the first and third fail; the second should pass already, and is kept as a guard.
- [ ] **Step 3:** Add the fields.
- [ ] **Step 4:** Both files pass.
- [ ] **Step 5:** Commit: `Relief settings says what is published`.

### Task 3: The Published timetable part on Relief settings

**Files:** Create `static/publish-box.js`, `tests/publish_box.test.js`. Modify `static/publishview.js`, `static/relief-settings.js` (`calendar`, `render`, `fail`, `changed`, `save`, `start`), `static/relief-settings.html`. Test also `tests/publishview.test.js`, `tests/relief_settings.test.js`.

**Interfaces:**
- Consumes: Task 1's `PublishView`, Task 2's fields.
- Produces, in `PublishView`: `covers(terms, today) -> {names: [string], line: string, warn: string}`, and `sure(names) -> string`.
- Produces the global `PublishBox`:
  - `mount(el, o)`: draws into `el` and may be called again after every redraw without losing the open panel or the picks. `o = {published, terms, today, dirty, onPublished()}`; `published` null means nothing is published.
  - `setDirty(bool)`: redraws only the Publish row.
  - `start() -> Promise<boolean>`: reads `/api/status`; true when its `role` is `"committee"`. A 403 is false and shows nothing.

**Exact words**
- `covers`, from saved terms whose `end >= today`, in date order:
  - `line`: `Covers: Test Term, 26 Nov to 30 Dec 2026` (several joined with `; `), or `Covers no dates yet.` with none.
  - `warn`, with no terms at all: `No terms yet. Dates are not school days until you add one.`
  - `warn`, when no term starts after today and either today is in no term or the current term ends within 28 days (28 included): `No term after 30 Dec 2026. Later dates are not school days until you add one.` The date is the latest end of all the terms.
  - Otherwise `warn` is `""`.
- `sure(names)`: `Publish this timetable? Teachers and students will see it straight away, in place of what they see now.` then, with names, ` It covers Test Term.` (`A and B`; `A, B and C`).
- First line: `Published {at}, from {source}` (no `from` without a source), or `Nothing published yet.`
- Buttons: `Publish the step 8 draft`, `Open the timetable`, `Downloads and codes`. Hold: `Save your changes on this page first.` Question's buttons: `Publish` and `Not now`. No draft: `Nothing to publish yet. Upload a timetable on step 8.` with `Go to step 8`.

**Behaviour**
- The part is the first thing in the School calendar's right column, under `<h3>Published timetable</h3>`, in `<div id="publish">`. `#publish` in the address scrolls to it once, after the first draw.
- One panel open at a time. Opening Publish reads `/api/draft`, `/api/draft/renames` and `/api/status`. The radios of `Renames.card` keep their picks by `Renames.key`; the picks are forgotten when the set of pairs changes.
- Pressing Publish asks on the page (as the Telegram card's Disconnect does), not with `confirm()`. While it runs, the buttons are off and the page says `Publishing: making the PDFs, the Excel workbook and the timetable pages (about a minute for a school with 600 students)…`
- The answer: 409 with `critical` or `unplaced` reads the draft again and shows the server's sentence; 409 with `renames` takes that list and shows the sentence; any other refusal shows the sentence and changes nothing. On success `publishedMsg` shows and `onPublished()` runs.
- `onPublished` reads the settings again. Publish is off while the form is dirty, so nothing typed can be lost.
- Links to steps: `/#edit`, `/#step=<1|2|4>`, `/#warn=<encodeURIComponent(key)>`. While the form is dirty they open in a new tab.
- Settings answer 409 (nothing published): `start()` true shows a card with only this part, and the settings appear after the first publish. False shows today's sentence as now.
- A person who is not the committee sees the first line, `Covers`, `warn` and Open the timetable.

**Terms table:** the heading becomes `Room booking` (its checkbox keeps the label "Open for room booking"). Inputs lose their minimum widths, so the table has no sideways scroll from 901px up. At 900px and below each term and holiday is a block with a label before each field, from `data-label` on the cells.

- [ ] **Step 1: Failing tests for the words,** in `publishview.test.js`:

```js
const T = (name, start, end) => ({ name, start, end });
const test = T("Test Term", "2026-11-26", "2026-12-30"), t1 = T("Term 1", "2027-01-04", "2027-03-12");
assert.deepStrictEqual(V.covers([test], "2026-12-24"), { names: ["Test Term"], line: "Covers: Test Term, 26 Nov to 30 Dec 2026", warn: "No term after 30 Dec 2026. Later dates are not school days until you add one." });
assert.strictEqual(V.covers([test], "2026-12-02").warn !== "", true);    // 28 days before the end
assert.strictEqual(V.covers([test], "2026-12-01").warn, "");             // 29 days
assert.deepStrictEqual(V.covers([t1, test], "2026-12-24"), { names: ["Test Term", "Term 1"], line: "Covers: Test Term, 26 Nov to 30 Dec 2026; Term 1, 4 Jan to 12 Mar 2027", warn: "" });
assert.strictEqual(V.covers([test, t1], "2027-01-01").warn, "");         // between terms, one to come
assert.deepStrictEqual(V.covers([test], "2027-01-02"), { names: [], line: "Covers no dates yet.", warn: "No term after 30 Dec 2026. Later dates are not school days until you add one." });
assert.strictEqual(V.covers([], "2026-12-24").warn, "No terms yet. Dates are not school days until you add one.");
assert.strictEqual(V.covers([T("Long", "2026-12-01", "2027-01-20")], "2026-12-05").line, "Covers: Long, 1 Dec 2026 to 20 Jan 2027");
assert.ok(V.sure(["A", "B", "C"]).endsWith(" It covers A, B and C.") && V.sure([]).endsWith("in place of what they see now."));
```

- [ ] **Step 2: Failing tests for the part,** in `publish_box.test.js`, opening `relief-settings.html` with `tests/dom.js` as `relief_settings.test.js` does. One test each:
  - `the relief team sees what is published and nothing to press but Open the timetable`: `/api/status` answers 403; no request goes to `/api/draft`; the page shows no error.
  - `publish asks first, then sends the picks`: one renamed pair; Publish is off until a pick; `Not now` sends nothing; `Publish` posts `{"renames":[{"old":…,"new":…,"choice":"same"}]}`; the settings are read again after it.
  - `a typed holiday holds Publish and is not lost`: typing in a holiday name with the panel open turns Publish off with the hold sentence; the typed value is still there; after Save, Publish is on.
  - `a refusal shows the list as it is now`: the publish answers 409 `{error, critical: 1}` and the next draft has the critical mistake; it is listed, and Publish is off.
  - `renames that came meanwhile are asked`: 409 with `renames` shows the card and the server's sentence.
  - `a failed request can be tried again`: a network error shows `Could not reach the server.` and Publish is on again.
  - `nothing published: the committee can publish, then the settings appear`; `nothing published: anyone else sees today's sentence`.
  - `no draft links to step 8`.
  - `Show on step 8 carries the warning's key`: for key `a|1` the href is `/#warn=a%7C1`, with `target="_blank"` only while the form is dirty.
  - `the open panel survives a redraw`: pressing `+ Add a term` keeps Downloads and codes open.
- [ ] **Step 3:** `node tests/publishview.test.js; node tests/publish_box.test.js`. Expected: both fail on the missing names.
- [ ] **Step 4:** Implement. `relief-settings.html` loads `draft.js`, `renames.js`, `publishview.js`, `publish-box.js`, then `relief-settings.js`. The page's subtitle ends `… the times, the school calendar and publishing the timetable.`
- [ ] **Step 5:** All node tests pass, `relief_settings.test.js` included (its helper loads the new scripts and answers `/api/status`).
- [ ] **Step 6:** Commit: `Publish from the School calendar`.

### Task 4: Step 9 goes

**Files:** Modify `static/app.js`, `static/history.js:11,167`, `app.py:2011,2454`, comments in `static/renames.js` and `static/draft.js`, `README.md`, `docs/DEPLOY.md:119-122,400`, `skill/school-timetable-generator/SKILL.md:104`. Test: `tests/step9_main.test.js` (renamed `tests/publish_moved.test.js`), `tests/history.test.js`, `tests/test_history.py`, `tests/test_history_draft.py`.

**Interfaces:**
- Consumes: the links of Task 3 (`/#edit`, `/#step=N`, `/#warn=KEY`) and `/relief/settings#publish`.
- Produces: `landing(hash) -> {step: id} | {step: "edit", warn: key} | {go: "/relief/settings#publish"} | null` in `app.js`. `#edit` as now; `#step=1|2|4` gives `venues`, `classes`, `teachers`; `#publish` gives `go`; anything else, or a key that cannot be decoded, gives null.

- [ ] **Step 1: Failing tests.** `publish_moved.test.js` keeps the `vsKeptBy` and "for some dates" checks, and adds, reading `app.js` as text:

```js
assert.ok(!/"9 Publish"|\["publish"/.test(src));
assert.ok(!/[Ss]teps? 9|8 and 9/.test(src));
assert.deepStrictEqual(landing("#warn=a%7C1"), { step: "edit", warn: "a|1" });
assert.deepStrictEqual(landing("#step=4"), { step: "teachers" });
assert.deepStrictEqual(landing("#publish"), { go: "/relief/settings#publish" });
assert.strictEqual(landing("#step=9"), null); assert.strictEqual(landing("#warn=%"), null);
```

  History: a new publish is written with `where` `"School calendar · Publish"` and `link` `"/relief/settings#publish"`. The page offers both that and `"Step 9 · Publish"` as filters, and both kinds of line link to `/relief/settings#publish` with `Open the School calendar`.
- [ ] **Step 2:** Run the four files. Expected: failures on the new assertions.
- [ ] **Step 3: Implement.**
  - Take `publish` out of `STEPS`, `VIEWS`, `HEAD_HIDDEN`, `onDraftStep` and `render`, with `publishHTML`, `paintPublished`, `publishDraft`, `RNP`, `RN`, `loadRenames` and their clicks. `saved()` maps an old `publish` step to `edit`.
  - Step 8 shows `printoutsCard()` below the board while there is a draft that is not published, for the committee and not in a practice copy. A change on the board that alters how many lessons are not placed redraws it.
  - Step 8's foot button is `Publish on the School calendar`. It sends what is pending, then goes to `/relief/settings#publish`. (`syncNow()` returns at once while another send is running, so wait until nothing is pending, for at most 10 seconds.) If something could not be sent, it stays and says `Some changes have not reached the server yet. Try again in a moment.` An unsaved step (`rlLeaveOk()`) is asked about as now.
  - `openPage` uses `landing`. `warn` opens step 8 through the code of `data-pbshow`, once the draft is loaded; a key no longer in the draft just opens step 8.
- [ ] **Step 4: Wording.** `on step 9` becomes `on the School calendar` (link it to `/relief/settings#publish` where the sentence is HTML). README's list item 6 describes the new place. `SKILL.md` line 104: `then publish it from **Publish on the School calendar** at the foot of step 8`. The skill's version stays `2026-11.13`: only the app's directions change.
- [ ] **Step 5:** `grep -rniE "step 9|steps 8 and 9" static app.py README.md docs/DEPLOY.md skill` finds only `static/history.js`'s old `where`. Run every node test, then `for f in tests/test_*.py; do $PY $f >/dev/null 2>&1 || echo FAIL $f; done`. Expected: no FAIL. (`test_typed.py` and `test_helper.py` have failed under load on main too: run one of them again alone before calling it a fault.)
- [ ] **Step 6:** Commit: `Step 9 goes: publishing is on the School calendar`.

### Task 5: Walk it in a browser, review, notes

**Files:** Create `docs/superpowers/plans/2026-12-24-publish-on-calendar-notes.md`.

- [ ] **Step 1:** Start the app on a scratch data folder with the sample secondary school, opened as `http://publish.localhost:<port>` (never plain `localhost`: its sign-in cookie is shared with other copies). Nothing real is loaded.
- [ ] **Step 2: Walk,** as the committee:
  1. Nothing published: Relief settings shows only the part. Publish the first timetable there. The settings appear.
  2. Add a term ending within four weeks: the warning shows. Add the next one: it goes.
  3. Upload a draft with a critical mistake: Publish is off, and Show on step 8 lands on the warning.
  4. Rename a teacher who has an account: the choice is asked, and publishing carries it.
  5. Type a holiday, open Publish, save, publish: the holiday is there.
  6. Downloads and codes: open one file and the code slips.
  7. Printouts on step 8. An old `/#publish` link.
- [ ] **Step 3:** As a relief team member: only the first lines, Open the timetable, and the calendar.
- [ ] **Step 4:** At 1440, 1024 and 375 wide: `scrollWidth <= clientWidth` for the page, and for the Terms table at 1440 and 1024. Screenshots of the page at 1440 and 375.
- [ ] **Step 5:** One review of the whole branch against the design, by a fresh reviewer. Fix what it finds and run the suites again.
- [ ] **Step 6:** Write the notes: what was built, any change from the design, what was not tried. Check that the diff has no real names and no full school name. Commit: `Notes for publishing from the School calendar`. Then ask the lead about a pull request.
