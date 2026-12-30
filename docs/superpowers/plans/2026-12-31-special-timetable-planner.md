# Special timetable planner: implementation plan

> **For agentic workers:** executed natively in one session (superpowers:executing-plans), then one fresh reviewer on the whole
> branch. Steps use checkbox (`- [ ]`) syntax.

**Goal:** a teacher makes a special day by dragging activities onto levels, from blank, a template or an Excel sheet, choosing only free teachers.

**Architecture:** an activity (a "block") is saved as rows of `sp["lessons"]`, so approval, fingerprint, relief and the site work as now. The
planner always saves whole days ("these are Monday's blocks") through one route, so move, stretch, undo, copy a day, templates and
Excel are the same call. The overlay lays breaks as a class's own day (`cgrid`) and several places as one row whose joined name is in the laid
model's `room_parts`.

**Tech stack:** Python 3 / Flask / openpyxl, plain JavaScript, plain-assert test scripts.

**Spec:** `docs/superpowers/specs/2026-12-31-special-timetable-planner-design.md`; mockup beside it.

**Run tests with** `../timetable_generator/.venv/bin/python tests/<name>.py` and `node tests/<name>.test.js` (this worktree has no `.venv`).

## Global constraints

- Public repository: made-up names only; the school is only "CTSS". Before the first push, search the branch's whole diff for real names.
- Rights are checked on the server for every route; the page's `rev` goes with every save.
- With no special timetable approved, every answer is what main 63619d0 gives: `tests/temp_snapshot.json` unchanged, `store.at` returns the main object.
- A record without the new fields has the same fingerprint as before: new keys are written on a row only when they hold something.
- An older app reads the new records safely: `room` stays a string; a break has a name and no teacher.
- `ttgen/` and `skill/school-timetable-generator/scripts/ttgen/` stay byte-identical (`cmp`).
- Period times come from `exams.days.bounds(model)`, never `model["times"]`. Periods are 0-based in data, 1-based in sentences.
- Never show the reason for an absence: "Not available".
- Commit after each task. No push, merge or deploy without the lead's word.

## Review focus

1. A block moved away: the main lesson at its old place comes back (Task 2 test).
2. A row of a block edited on the class-by-class page: the rest of the block stays, the edited row becomes its own block (Task 2 test).
3. A Class Parent whose band lesson keeps running for another level: not free, and the class is listed as having nobody (Task 5 test).
4. Editing an approved special timetable whose teachers have planned absences because of it: they still read as free for it (Task 5 test).
5. A sheet with a changed heading, a hidden tab, text for a time or 100,000 cells: a sentence, never a fault (Task 3 test).

## The row, the block (used by every task)

A row of `sp["lessons"]` keeps its nine fields (`id, date, p, n, name, classes, teachers, room, group`) and may have:

| key | holds |
|---|---|
| `block` | the activity's number (from `_take_id`); none: the row's own id |
| `kind` | `"break"` (Recess or Lunch), `"home"` (goes home), `"free"` (nothing then); none: a lesson |
| `own` | True: in its class's home room |
| `cps` | True: teachers were filled from Class Parents |
| `named` | with `cps`, the teachers added by name |
| `rooms` | two or more places; `room` is then `" / ".join(rooms)` |

A block (what the page sends and gets): `dict(id, p, n, name, kind, own, places, cps, teachers, classes, group)`; `id` None for a new one,
`teachers` the named ones, `classes` in model order. `n` of a "home" block runs to the day's last period.

---

### Task 1: a special lesson may sit on a break, and breaks are laid

**Files:** modify `specials/rules.py`, `specials/overlay.py`, `specials/review.py`, `ttgen/export.py`, `ttgen/timetable_page.html` (and
their `skill/` copies), `app.py` (`_special_grid`, `_timetable_lines`), `hubrooms.py`; create `tests/test_specials_breaks.py`.

**Produces:**
- `rules.place_slots(model, cls, d) -> set`: `lesson_slots` plus the class's R and U periods; never F or ".".
- `rules.space(sp, model, cal, iso, place=False)`: `place=True` uses `place_slots`. Checks, pruning and `refusals` use `place=True`;
  "Start empty" fills with `place=False`.
- `rules.rooms_of(model, row) -> list`: the single rooms of a row, from `rooms` or `room`.
- laid model: `cgrid` holds a copy for each touched class, `joined = {joined name: [single rooms]}`, both also in `room_parts` for `joined`.
- `html_data`: `d["joined"]` only when there is one.

- [ ] Tests (`tests/test_specials_breaks.py`, on `specials_fixture.school()`, whose period 11 is "." for all: give the grid an R at 11 and a U at 16):
  - a lesson on the usual recess: `refusals == []`, it is in the laid day, the laid `cgrid["3A"][d][11] == "L"`, the main model's `cgrid` and `grid` unchanged (`copy.deepcopy` before, equal after)
  - a lesson on F or ".": `NOT_LESSON`
  - `new(start="empty")`: 11 is not in `changed`; review does not say the class is free then
  - a "break" row Recess at 5: laid `cgrid["3A"][d][5] == "R"`, no lesson row, no relief, no "nothing in period"
  - a "home" row from 14: laid codes are "." from 14, no main lesson of the class from 14, `told` says `"3A goes home at 12:20."`
  - a class whose recess and lunch are both used up: `told` says `"3A has no recess or lunch on this day."`
  - `check_model(laid)` says no "sits in a break" for a special lesson
  - a teacher's and a room's view have "L" at a special lesson on recess (`export.teacher_view`, `room_view`)
  - two places `["Hall", "LT1"]`: one lesson row; `room_view` of each has it; the joined name is not in `m["rooms"]`, nor in `hubrooms.holds(...)["taken"]`, whose rooms include Hall, LT1 and LT1&2
  - a room in two rows then, one inside `rooms`: `ROOM_TWICE` names the single room
  - page line: a class that goes home early does not read "The rest of the day is the main timetable."
- [ ] Run: fails. Implement. Run it, every `test_specials*`, `test_hub*`, the snapshot test: pass. `cmp` the twins. Commit.

### Task 2: blocks

**Files:** create `specials/blocks.py`, `tests/test_specials_blocks.py`; modify `rules.put_lesson`, `rules.drop_lesson`, `files._rename_one`, `app.py`.

**Produces (`specials/blocks.py`, pure):**
- `blocks_of(sp, iso) -> [block]` in (p, id) order.
- `set_days(sp, model, cal, days, fresh=(), people=None) -> dict(ids={iso: [block ids in the order sent]})`; `days = {iso: [block]}`. Per date: the
  cells its old rows held go back to kept (when `start` is "empty", lesson time stays changed), `fresh` classes get every cell back,
  then the new rows are written. A row that has the same block, classes and position keeps its id. Raises the rules' sentences, with nothing changed, when a block is bad.
- `people` is `{iso: {name: person}}` (Task 5); None: every Class Parent counts as free.
- Own classrooms: one row a class with `home`; `cps`: that class's parents; a named teacher goes to their own class, else to the first class with nobody, else the first class.
- Limits: 200 blocks a date, 14 dates a call, 12 places, `TEXT_MAX`, `TEACHERS_MAX`.

**Route:** `POST /api/specials/<id>/blocks {days, fresh?, rev}` → the usual `_special_do` answer. `GET /api/specials/<id>` also answers `blocks` (the date's), `parents` {class: [names]}, `homes` {class: room}.

- [ ] Tests: round trip of each kind; one route call for 30 classes makes one `rev`; moving gives the main lesson back in the laid day; undo (sending the
  old list) restores `rules.fp`; `put_lesson` on one row of a block detaches it and keeps `rooms`; renaming a teacher follows into `named`; a bad block in the second date changes nothing; another person's special is 404, a read-only one 403, an old rev 409.
- [ ] Implement, run, commit.

### Task 3: the sheet reader

**Files:** create `specials/sheet.py`, `tests/test_specials_sheet.py` (builds its own made-up workbook with openpyxl in the lead's shape).

**Produces:** `read(data: bytes, model, cal, bounds, tab=None) -> dict(tabs, tab, days={iso: [block]}, levels, classes, looks=[dict(kind, date, level, text, block?, choices?)], left=[text], first, last)`; `ValueError` with a sentence for a file it cannot read. `block` is an index into `days[date]`.
`looks` kinds: `place`, `mixed`, `noplace`, `gap`, `end`, `classes`, `break`, `cps`.

- [ ] Tests: each row of the design's "Sheet says / Becomes" table; "Sec 4/5"; several levels sharing one activity join, own classrooms do not; black fill
  after the last activity becomes "home", blank does not and is an `end` look; an activity off the 20 minutes, off the day or on a non-school date is in `left`; hidden tabs skipped; two tabs with tables give `tabs` and no days until `tab`; not an xlsx, too many cells: a sentence.
- [ ] Implement from the design (limits: 8 MB, 60,000 cells, `data_only`). Run, commit.

### Task 4: put the sheet in, and the checkpoint

**Route:** `POST /api/specials/sheet` (file, tab?) → `read(...)`, saves nothing; `_special_gate`, and named people only. Put these in is the blocks route with `fresh`.

- [ ] Route tests: nothing is written; no file, a wrong file: 400 with the sentence.
- [ ] **Checkpoint (go or no-go for Monday's fallback), today:** a script in the scratch folder runs the real sheet through `read` and `set_days` on a scratch copy of the live data. Counts only: 63 activities in or listed; exactly two place clashes, both in the hall on the Wednesday; about 202 class lessons; Thursday, Friday and the next week unchanged.

### Task 5: who is free

**Files:** create `specials/people.py`, `static/specials-free.js`, `tests/free_vectors.json`, `tests/test_specials_people.py`, `tests/specials_free.test.js`; modify `relief/free.py`, `app.py`.

**Produces:**
- `relief.free.kept_out(settings, records, links, rules, who, day, date, p, n, bnds, key=None, absent=None) -> dict(why, silent, marks)`, used by `free_then` (its answers unchanged) and by:
- `specials.people.day_people(pub, settings, records, links, sp, others, cal, iso) -> {name: dict(levels, main=[dict(p, n, classes, subject)], other=[dict(p, n, name)], off=[periods])}`. `main` and `other` are read from the main timetable with `others` laid; relief's planned absences made by `sp` itself are left out; the "never give relief" list is not used.
- `why_not(person, name, blocks, block) -> ""` or `"teaching 2B Maths"`, `"at Hall talk"`, `"not available"`; the same function in Python and JavaScript, tested on `tests/free_vectors.json`. A main lesson runs in a period unless every class of it is on a block then.
- `GET /api/specials/<id>?date=` also answers `people`.
- `review` adds to `told`, for a teacher who is on a special lesson and "not available" then: `"{teacher}: not available in period {p}, and is with {name}."`

- [ ] First pin `free_then`'s answers: a test that hashes them for every lesson of the sample school before the split and compares after.
- [ ] Tests: freed level frees its teachers and no others; a band that keeps one class keeps its teacher; exam duty, absence, relief, Must block-out, outside hours are "not available"; review focus 3 and 4; `set_days` fills Class Parents only with the free.
- [ ] Implement, run, commit.

### Task 6: templates

**Files:** create `specials/templates.py`, `tests/test_specials_templates.py`; modify `app.py`.

**Produces:** `READY` (Long assembly, Half day, Orientation), `save(name, by, days)`, `visible(name) `, `delete`, `set_school`, `fill(template, model, sp, iso) -> dict(days, gone=[text])`. Stored in `DATA/special_templates/`. A block in a template holds `levels` and the `classes` that are not a whole level.
**Routes:** `GET/POST /api/special-templates`, `DELETE /api/special-templates/<id>`, `POST .../<id>/school` (Events right), `POST /api/specials/<id>/template {template, date}` → `{days, gone}`, saving nothing (the page then sends blocks).

- [ ] Tests: own and school ones are seen, others' are not; changing a copy never changes the template; a class or place that is gone is in `gone`; next year's Class Parents fill in. Commit.

### Task 7: the planner page

**Files:** create `static/planner.js`, `static/planner.css`, `tests/planner_page.test.js`; modify `static/specials.html`, `static/specials.js` (export what the
planner reuses as `window.Specials`; `/specials/<id>` opens the planner, `?view=classes` the class page, which gets "This is a break").

Built from the mockup's code and behaviour. Pointer events throughout; tap a tile then tap a place on a phone; the panel and keyboard do everything the mouse does. Saves are queued one at a time, each with the `rev` from the last answer; a refused save puts the last saved day back and says why. The page draws a move at once.

- [ ] Pure helpers with Node tests: `problems(blocks, ctx)`, `lanes`, `move`, `stretch`, `whoGroups(people, blocks, block, levels, parents)` (Class Parents, level, others; freed first; only the free), `looksHTML`.
- [ ] Start page: Blank, template, Excel; then name, first day, days, levels. Save as template. Copy to next day. Fill from Excel with the look list and Put these in.
- [ ] Browser walk on a made-up school served locally: the design's list, 1280 px and phone width. Commit.

### Task 8: all of it

- [ ] Every suite against the baseline; snapshot and timings; `cmp` twins; README section; real-name search.
- [ ] A fresh reviewer on the whole branch; fix what is real.
- [ ] The design's scratch-copy checks on the finished code. Then stop: push, merge and deploy need the lead's word.

If time runs short, drop in the design's order; choices kept between uploads is not in this plan (its first to drop).
