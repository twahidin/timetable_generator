# Special timetables, stage 1: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a teacher makes a special timetable on the Exams and Events pages (some classes, a level or the whole school;
some dates; whole days or some periods), the Exams and Events committee approves it, and from then every reader of a
date (main site, relief, Telegram, exams) sees it laid over the main timetable. PR #137's step 8/9 way of making a
timetable for some dates comes off, and New event goes.

**Architecture:** a special timetable is a JSON record in `DATA/specials/<id>.json` (its space, its changed cells, its
lessons, its approval state). `store.Timetables.on(date)` (PR #137's one door for "the timetable on this date") returns
the main timetable with every approved special timetable laid on for that date's **calendar week**, built by a pure
function (`specials/overlay.py`) and cached per week; with nothing approved that week it returns the main object itself.
Relief, exams and the main site already read through that door. Relief also learns which main lessons made way, and
sends a planned absence for a teacher at a special lesson whose main lesson elsewhere runs (as events do today).

**Tech Stack:** Python 3 / Flask, plain JavaScript pages, plain-assert test scripts (`.venv/bin/python tests/<name>.py`,
`node tests/<name>.test.js`).

**Spec:** `docs/superpowers/specs/2026-12-08-special-timetable-design.md` (approved by the lead on 8 December 2026).
Mockup: `docs/superpowers/specs/2026-12-08-special-timetable-mockup.html`. Stage 2 (exams for certain classes, exam
approval moving, a special timetable's printout, removing event code) is a later plan.

## Global Constraints

- The repository is public: made-up names only in code, tests, docs and commit messages; the school is only "CTSS".
- Rights are checked on the server for every route.
- The school's date is `relief.lessons.today()` / `accounts.rights.school_today()`, never the server's UTC date.
- Period times come from `exams.days.bounds(model)` (`school.start_time` + `period_minutes`), never from
  `model["times"]` (12-hour: "1.00" means 13:00).
- With no special timetable approved, every answer equals main 91b2599: `tests/temp_snapshot.json` keeps passing
  unchanged, and `store.at(pub, date)` returns the main object itself (`is`, not a copy).
- Speed: relief over a term 0.34 s and the day view 1.3 ms on the real timetable must not change with nothing approved.
- An older app (91b2599) keeps working on data this one writes: special timetables live only in `DATA/specials/`, which
  it never reads; nothing new is written under `DATA/exams/schedules/`. The planned absences a special timetable sends
  relief (`exams = {id, kind: "special"}`) are ones 91b2599 reads as it reads an event's: relief reads that field by
  its presence, never by looking the id up; 91b2599's sync leaves them as they are.
- Approving, sending back, withdrawing and handing over need the `exams` right **and** a password or Google sign-in
  (`via() in accounts.rights.STRONG`).
- Every suite passes; no real model calls in tests; real workbooks only as counts.
- Commit after each task; never `git stash`, never `git checkout -- <file>`, never `pkill`/`killall` by pattern.
- `ttgen/verify.py`, `ttgen/export.py` and `ttgen/timetable_page.html` each have a byte-identical copy under
  `skill/school-timetable-generator/scripts/ttgen/`: edit both, keep them equal (`cmp`).

## Review Focus

1. A band lesson whose cells are changed for some of its classes only, and a three-period lesson with only its middle
   period changed: it keeps running for the rest, same teacher and room (tests in Task 4).
2. A relief request made for a main lesson before a special timetable made it give way: relief says "Not happening: …"
   and the request is not lost (test in Task 6).
3. A teacher at a special lesson whose main lesson elsewhere runs: relief gets a planned absence on approval and again
   after a main publish; the special lesson itself is never sent (tests in Tasks 6 and 8).
4. One calendar week with a Sec 3 special timetable on Mon–Tue and a Sec 4 one on Wed–Fri: the week grid, relief's
   week so far and each day agree (test in Task 5).
5. The Exams and events tick lapsed for everyone: approving is refused, and the page says why and who can fix it
   (test in Task 7).

## Words (exact sentences)

- States (`specials.rules.LABELS`): `draft="Draft"`, `waiting="Waiting for the Exams and Events committee"`,
  `approved="Approved · laid on top"`, `changes="Approved · changes waiting"`, `withdrawn="Withdrawn"`; `label()` also
  gives `"Ended"` (approved, last date before today) and `"Sent back"` (a draft with a note).
- Refusals (`specials.rules`), dates by `exams.days.nice` ("Mon 5 Oct"), periods shown 1-based:
  - `CLASS_TWICE = "{cls} has two special lessons at once ({date}, period {p})."`
  - `TEACHER_TWICE = "{teacher} is in two special lessons at once ({date}, period {p})."`
  - `ROOM_TWICE = "{room} has two special lessons at once ({date}, period {p})."`
  - `OVERLAP = "{cls} is already in {other} then ({date}, period {p})."`
  - `OUTSIDE = "{cls} is not in this special timetable on {date}, period {p}."`
  - `NOT_LESSON = "{cls} has no lesson time in period {p} on {date}."`
  - `LESSON_THERE = "{name} is there: delete it first."`
  - `NO_CLASSES = "Pick at least one level or class."`, `NO_SCHOOL_DAY = "None of these dates is a school day."`,
    `BAD_PERIODS = "Pick periods the day has."`; names are checked by `timetables.clean_name` (its own sentences).
  - `CHANGED_SINCE_SENT = "This special timetable changed after it was sent. Ask the teacher in charge to send it again."`
  - `NEEDS_NOTE = "Say what to change."`, `WITHDRAW_FIRST = "Withdraw it first."`
- Said, not refused (`specials.review`):
  - `RELIEF_NEEDED = "{teacher}: {name} with {classes} in period {p}, and {main} on the main timetable then: relief needed."`
  - `ROOM_USED = "{room}: {name} in period {p}, and {main} uses it on the main timetable then."`
  - `FREE = "{cls} has nothing in period {p}: the class is free then."`
  - `CUT = "{cls} {subject}, periods {a} to {b}: only {runs} runs."` (`runs` "period 8" or "periods 6 and 8")
  - `MADE_WAY = "{n} main lessons make way. Free then: {teachers}."` (`"1 main lesson makes way."` for one; the
    second sentence only when someone is freed)
  - `CHECKED_AGAIN = "Checked again for the timetable published on {stamp}:"`, then lines
    `"{name} on {date}, period {p}: {cls} is no longer on the timetable."` /
    `"{name} on {date}, period {p}: no longer lesson time for {cls}."`
- Rights and pages:
  - `ONLY_EE = "Only the Exams and Events committee can approve, send back, withdraw or hand it over."`
  - `STRONG_NEEDED = "Sign in with your password to approve."`
  - `NOBODY_APPROVES = "Nobody can approve it yet: no one has Exams and events ticked on the Admin page today. Ask an admin."`
  - `READ_ONLY = "Read-only: the Exams and Events committee approves special timetables."`
  - `REV_CONFLICT = "Someone changed it since you opened it. Reload the page."`
  - `SCHOOL_DAYS = "{n} school days"` (`"1 school day"`)
  - `TEMP_DRAFT = "This draft was started for some dates. Make it again as a special timetable, or open a saved version."`
- Relief: `AT_SPECIAL = "At %s"` (the special timetable's name). Ruling: the design's example adds the lesson's name, but
  `relief_links.sync` keeps one backup per person per schedule over all its dates, so one reason must fit every lesson
  in it. A made-way lesson's why: `"{classes} is on {name}"` / `"{classes} are on {name}"` (the shape of `Links._why`).
- Main site: `"Special timetable: {name} · {who}, {periods}, {span}. The rest of the day is the main timetable."`
  (`who`: "Whole school", "Sec 3" / "Sec 3, Sec 4", or "3A, 3B"; `periods`: "whole days" or "periods 1 to 6";
  `span`: `timetables.span_text(first, last, year=False)`, e.g. "Mon 5 – Fri 9 Oct"); when the shown week is not
  today's: `"You are looking at the week of {nice(monday)}."` with the link "Back to today's timetable".

## The record (`DATA/specials/<id>.json`)

```
id            12 lowercase hex                       kind      "special"
name          timetables.clean_name                   in_charge a person's name; created_by, created_at
who           {"whole": bool, "levels": [str], "classes": [str]}   as picked
classes       [str]  the classes covered, worked out from who at each save, model order
first, last   ISO dates as typed
days          {iso: [from, to]}  school days only; 0-based inclusive; whole day = [0, NP-1]
start         "main" | "empty"
changed       {iso: {class: [period, ...]}}  changed cells; every other cell of the space is kept
lessons       [{id:int, date, p:int, n:int, name, classes:[str], teachers:[str], room:str, group:str}]
status        "draft" | "waiting" | "approved" | "changes" | "withdrawn"
approved      the public copy laid on top, or null; approved_at, approved_by
sent_at, sent_by, sent_fp, note, log[], checked {published_at, lines[]}, saved_at, saved_by, rev
```

`group` is `"Entire Class"` (what main lessons hold for a whole class) unless the lesson was moved from a group lesson,
when it keeps that lesson's group, so the group's students follow it. A lesson's cells are always changed cells.

**Students** need no remaking of their groups (the design's "student groups made again"): a student belongs to a class
and to groups, a special lesson carries its classes and its group, and a main group lesson that some classes left
carries `left` (Task 4), which keeps those classes' students off it. Today a student's group lessons are matched by
group code alone (`ttgen/export.py` `student_rows`, line 590, and the personal view, line 1152), so without `left` a 3A
student in a band group would still see the band lesson 3A left.

## Test fixtures

- **The sample school:** `tests/specials_fixture.py` `school()` returns `exams.fake.sample_pub()` with what the real
  model has and the sample lacks: `grid = {level: ["L" * 11 + "." + "L" * 14] * ND}` (period 11 a break for every level
  and day; the fixture asserts no sample lesson covers period 11), `cgrid = {}`, and `class_ix` / `teacher_ix` /
  `room_ix` built as `ttgen/export.py` `_model` builds them. Calendar `exams.fake.CAL` (Term 4, 7 Sep to 20 Nov 2026,
  starting Odd). Dates: the week of Mon 5 Oct 2026 (Odd Mon is day 0). Tests pick lessons from the model by shape
  (the first lesson with two classes and `n == 3`, the first with classes `["3A", "4A"]`), never by a subject name.
- **A special timetable:** `sp(pub, name="Orientation week", who=None, first="2026-10-05", last="2026-10-09",
  periods=None, start="empty", **over)` builds one with `specials.rules.new` (who defaults to `{"levels": ["Sec 3"]}`);
  `approve_now(sp)` sends and approves it as "Ms Test Approver".

---

### Task 1: Take PR #137's versions out of the server

PR #137 is `git diff 77d9469 91b2599`. Take its server-side changes back out, using that diff as the guide, file by
file: `store.py`, `draft.py`, `fixes.py`, `versions.py`, `students.py`, `timetables.py`, `app.py`, and the tests it
changed. Its changes to `exams/*.py`, `relief/*.py`, `helper.py` and `refit_plan.py` are the date readers: keep them,
taking out only a hunk that names versions, `?t=` or a temporary draft.

**Keep** (do not revert):
- `store.Timetables` with `.main` and `.on(date)` (returning `self.main` for now), `store.at(pub, date)`, and
  `store.published()` returning a `Timetables`;
- every reader's `store.at(pub, date)` / `.on(date)` call (exams, relief, helper, refit plan, students' date readers);
- `tests/temp_snapshot.json` and its test, renamed `nothing_laid_on_same_answers`, built on `store.Timetables(main_pub())`;
- `timetables.py`'s `Refused`, `NAME_MAX`, `NO_NAME`, `clean_name`, `span_text`, `_d`, `_day` (Tasks 3 and 9 use them);
- `ttgen/verify.py`'s skip of a no-teacher lesson with `x.get("new")` (both copies; special lessons use it).

**Files:**
- Modify: the files above
- Delete: `tests/test_temp_published.py`
- Modify: `tests/test_temp_timetable.py` (only the snapshot test stays; the reader tests come back in Task 5),
  `tests/test_routes.py`, `tests/smoke.py`, `tests/test_ask.py`, `tests/test_exams_relief.py`,
  `tests/test_history_draft.py`, `tests/test_programme.py` (back to what the remaining signatures need)
- Create: `tests/test_temp_guard.py`

**Interfaces:**
- Produces: `draft.TEMP_DRAFT`; `store.Timetables(main)`; the pre-PR-#137 `store.publish` signature.

- [ ] **Step 1: Write the failing guard test** `tests/test_temp_guard.py`: a draft whose meta holds PR #137's
  `purpose={"kind": "temporary", "name": "Orientation week"}` is refused by `POST /api/draft/publish` with 409 and
  `{"error": draft.TEMP_DRAFT}`; the same draft without `purpose` publishes (200). Set the draft up as
  `git show 91b2599:tests/test_temp_published.py` does.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_temp_guard.py` → FAIL (no `TEMP_DRAFT`).
- [ ] **Step 3: Revert PR #137's server pieces** as above, and add the guard in `draft.py`'s publish path (reads
  `meta.purpose.kind == "temporary"` from the draft on disk). Then
  `grep -rn "published_temp\|version_ids\|plan_publish\|take_off\|timetable_list\|set_purpose\|/api/timetables" --include='*.py' .`
  finds nothing outside `tests/` and `docs/`, and
  `git diff 77d9469 -- store.py draft.py fixes.py versions.py students.py timetables.py app.py` shows only the Keep
  items and the guard.
- [ ] **Step 4: Run every Python suite:**
  `for f in tests/test_*.py tests/smoke.py; do .venv/bin/python $f >/dev/null 2>&1 || echo FAIL $f; done` → no FAIL.
- [ ] **Step 5: Commit** `git commit -m "Take out the timetables for some dates (PR #137's versions) from the server; guard old temporary drafts"`.

### Task 2: Take PR #137's step 8 and 9 pieces out of the committee page

**Files:**
- Modify: `static/app.js`, `static/style.css` (take PR #137's changes back out, `git diff 77d9469 91b2599 -- static/`
  as the guide: the Start form, purpose banner, Add a new lesson, step 9's choice, Published list, Take it off)
- Delete: `tests/temp_steps.test.js`
- Test: the node suite that covers step 9's publish text (`grep -ln "pbConfirmText\|decideBtnsHTML" tests/*.test.js`)

- [ ] **Step 1:** in that suite, assert step 9's confirm text is the one at `git show 77d9469:static/app.js`, and that
  drawing steps 8 and 9 for a sample draft leaves no `data-tp` or `data-nl` attribute in the HTML.
- [ ] **Step 2: Run** it → FAIL.
- [ ] **Step 3: Take the pieces out.** `node --check static/app.js`;
  `grep -n "data-tp\|data-nl\|/api/timetables\|/api/draft/purpose" static/*.js` finds nothing.
- [ ] **Step 4: Run** `for f in tests/*.test.js; do node $f >/dev/null 2>&1 || echo FAIL $f; done` → no FAIL.
- [ ] **Step 5: Commit** `git commit -m "Step 8 and 9: take out Start a timetable for some dates and For some dates only"`.

### Task 3: The special timetable record and its rules

**Files:**
- Create: `specials/__init__.py` (empty), `specials/rules.py` (pure: reads no files), `specials/files.py`
- Create: `tests/specials_fixture.py`, `tests/test_specials.py`

**Interfaces** (`specials/rules.py`; every sentence in Words is a module constant):
- `who_classes(model, who) -> list[str]`: whole school, the levels' classes, or the named classes that exist; model
  order; raises `ValueError(NO_CLASSES)` when none.
- `lesson_slots(model, cls, d) -> set[int]`: the periods of day index `d` that are lesson time for `cls`, by the test
  `fixes.py` uses (lines 516–519): `model["grid"][level][d][q] in "LA"` and not `model["cgrid"][cls][d][q] == "R"`;
  every period when the level has no grid.
- `new(name, who, first, last, periods, start, by, in_charge, model, cal, now) -> dict`: `periods` None (whole days) or
  `[from, to]`; `days` holds only dates `relief.calendar.school_day(cal, model["days"], d)` is not None for;
  `NO_SCHOOL_DAY` when none, `BAD_PERIODS` when outside `0..NP-1` or from > to; `start="empty"` puts every lesson-time
  cell of the space in `changed`, `"main"` leaves it `{}`; id `secrets.token_hex(6)`; status "draft".
- `set_space(sp, model, cal, name=None, who=None, first=None, last=None, periods=None) -> int`: the form's fields again;
  changed cells and lessons that fall outside the new space are dropped; returns how many lessons went.
- `set_day(sp, model, cal, iso, periods) -> int`: one date's periods (`[from, to]`), or `None` for "not on this day"
  (the date leaves `days`); drops what falls outside; returns how many lessons went.
- `space(sp, model, cal, iso) -> dict[str, set[int]]`: per class, the lesson-time periods of the space that date.
- `set_cells(sp, model, cal, iso, cls, periods, kept) -> None`: `OUTSIDE` / `NOT_LESSON` refusals; making a cell kept
  that a lesson holds raises `LESSON_THERE`.
- `put_lesson(sp, model, cal, lesson, frees=None) -> int`: adds (no `id`) or replaces (with `id`) a lesson; each of its
  cells must be in the space and lesson time; its cells become changed. `frees` (`{date, classes, p, n}`, for moving a
  main lesson) marks those cells changed in the same call. New ids are `1 + max(ids)`, never reused; `teachers` and
  `room` may be empty; `group` defaults to `"Entire Class"`.
- `drop_lesson(sp, lesson_id) -> None`: its cells stay changed, now empty.
- `copy_day(sp, model, cal, src, dests) -> None`: each destination date gets the source's changed cells and lessons
  (new ids); what the destination had is replaced.
- `refusals(sp, model, cal, others) -> list[str]`: inside `sp`, `CLASS_TWICE`, `TEACHER_TWICE`, `ROOM_TWICE`; against
  `others` (each other special timetable's approved copy, or its record while waiting), `OVERLAP` where changed cells
  meet, `TEACHER_TWICE` / `ROOM_TWICE` across their lessons; `OUTSIDE` / `NOT_LESSON` for a lesson the current model
  no longer allows. Date then period order.
- `public(sp) -> dict` (a deep copy of `name, who, classes, first, last, days, start, changed, lessons`; not
  `in_charge`, so handing over never needs a new approval), `fp(sp) -> str` (sha256 of `public` as sorted JSON, first
  16 hex).
- `as_approved(sp) -> dict | None`: `dict(approved, id, kind="special", approved_at, in_charge=sp["in_charge"])` (the
  current teacher in charge, so relief's `by` follows a hand-over), or None; `last_date(ap) -> str`.
- States, the shape of `exams/approval.py`: `send(sp, by, now, refused)` (raises with `refused[0]` when any),
  `approve(sp, by, now, refused)` (raises with `refused[0]`, or `CHANGED_SINCE_SENT` when `fp(sp) != sp["sent_fp"]`),
  `send_back(sp, note, by, now)` (`NEEDS_NOTE` when blank), `withdraw(sp, by, now)` (`approved = None`),
  `set_in_charge(sp, name, by, now)` (no new approval needed), `label(sp, today) -> str`. Each appends to `log`.

**Interfaces** (`specials/files.py`):
- `DIR = os.path.join(store.DATA, "specials")`; `editing()` (one `threading.RLock`, held by a route from load to save);
  `load(id) -> dict | None`; `save(sp, by) -> dict` (`saved_at`, `saved_by`, `rev + 1`; `store.write_json`);
  `all_saved() -> list[dict]` (an unreadable file is skipped with one log line); `delete(id)`;
  `approved_copies() -> list[dict]` (`as_approved` of each); `stamp() -> tuple`: sorted `(name, mtime_ns, size)` from
  one `os.scandir(DIR)`, reading no file (it runs on every `store.published()` call).

- [ ] **Step 1: Write the fixtures and the failing tests** in `tests/test_specials.py`:
  - `new_sec3_whole_days_empty`: `classes == ["3A", "3B"]`; `days` = the five dates 5–9 Oct, each `[0, 25]`; on
    2026-10-05 `changed["2026-10-05"]["3A"]` holds every period but 11; status "draft".
  - `new_start_main_keeps_everything`: `start="main"` → `changed == {}`.
  - `new_refuses`: who `{}` → `NO_CLASSES`; 10–11 Oct (a weekend) → `NO_SCHOOL_DAY`; periods `[3, 99]` → `BAD_PERIODS`;
    name "" → `timetables.clean_name`'s sentence.
  - `set_day_and_space`: `set_day(…, "2026-10-06", [0, 5])` keeps a lesson at period 2 and drops one at period 8
    (returns 1); `set_day(…, "2026-10-07", None)` removes the date; `set_space(who={"classes": ["3A"]})` drops 3B's
    lessons and cells.
  - `put_lesson_marks_cells`: with `start="main"`, a 3A lesson on 2026-10-05 at period 2, `n=2`, name
    "Welcome assembly", no teachers, no room → id 1, `group == "Entire Class"`, cells 2 and 3 changed; a second 3A lesson
    at period 3 → `refusals` holds `"3A has two special lessons at once (Mon 5 Oct, period 4)."`
  - `lesson_on_break_refused`: a 3A lesson at period 11 → `"3A has no lesson time in period 12 on Mon 5 Oct."`
  - `move_frees_cells`: `put_lesson` with `frees={"date": "2026-10-05", "classes": ["3A"], "p": 0, "n": 2}` marks 0
    and 1 changed and empty.
  - `teacher_and_room_twice`: 3A and 3B lessons at one period with the same teacher and room → `TEACHER_TWICE`,
    `ROOM_TWICE`.
  - `overlap_with_another`: `others=[approve_now(sp(who={"classes": ["3A"]}))["approved"]]` and this one changing 3A at
    the same date and period → `OVERLAP` naming "Orientation week"; 3B at that time → no refusal.
  - `copy_day`: two lessons on 5 Oct copied to 6 and 7 Oct → each date has both, new ids, same names.
  - `cell_with_lesson_cannot_be_kept`: `set_cells(…, kept=True)` on a lesson's cell → `LESSON_THERE`.
  - `states`: send → "waiting"; approve → "approved", `approved == public(sp)`; a change then send → "changes", the
    approved copy unchanged until approved again; `send_back` with "" → `NEEDS_NOTE`; withdraw → `approved is None`;
    `label` gives "Ended" after the last date and "Sent back" on a draft with a note; `set_in_charge` keeps "approved".
  - `approve_refused`: changed after send → `CHANGED_SINCE_SENT`; with an `OVERLAP` in `refused` → that sentence.
  - `hand_over_then_approve`: send, `set_in_charge(…, "Mr Test Other", …)`, approve → "approved" (no
    `CHANGED_SINCE_SENT`); `as_approved(sp)["in_charge"] == "Mr Test Other"`.
  - `files_round_trip` (temp `DATA_DIR`): `save` then `load` equal but for `saved_at` / `rev`; `rev` rises; `stamp()`
    changes after a save and after a delete; a file of bad JSON is skipped by `all_saved`.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_specials.py` → FAIL (no module `specials`).
- [ ] **Step 3: Implement** `specials/rules.py` and `specials/files.py`.
- [ ] **Step 4: Run** it → PASS.
- [ ] **Step 5: Commit** `git commit -m "Special timetables: the record, its rules and its folder"`.

### Task 4: Laying special timetables on a week (pure)

**Files:**
- Create: `specials/overlay.py`
- Modify: `ttgen/export.py` and its skill copy (`student_rows`, the personal view filter)
- Test: `tests/test_specials_overlay.py`

**Interfaces:**
- Consumes: `specials.rules.as_approved` copies, `specials.rules.lesson_slots`, `relief.calendar.school_day`,
  `exams.relief_links.key_of`.
- Produces:
  - `ID_BASE = 1_000_000`; `week_of(d) -> list[date]` (Monday to Friday of d's calendar week).
  - `lay_on(pub, copies, cal, d) -> dict`: `pub` itself when no copy has a school date in d's week. Else a new
    `dict(meta=…, model=…, codes=pub["codes"], views={})`, for each school date of the week, on that date's cycle day,
    for each copy whose `days` holds it:
    - **making way:** each class leaves the main lesson in each of its changed cells. For each main lesson touched,
      per period of it, the classes still in it; consecutive periods with the same non-empty set make one run. Each
      run is a lesson (same subject, group, teachers, room) with those classes and `left` = the lesson's other classes
      (which keeps their students off it; no `left` when none left). The first run keeps the id; later runs take ids
      from `ID_BASE` up. No run: the lesson is removed. (A band lesson some classes left keeps running for the rest; a
      three-period lesson with its middle changed for every class becomes two; a class leaving one period of a band
      gives a run without it and a run with it.)
    - **special lessons** come in as model lessons: `id` = `ID_BASE + k` (k counting over the copies in id order, then
      lesson id order, after the split runs), `d`, `p`, `n`, `level` (its first class's), `block` "", `classes`,
      `subject` = its name, `group`, `teachers`, `room`, `ext` False, `rain` "", `new` True, `special` = the copy's id.
      A class no longer in the model is dropped from the lesson (none left: the lesson is left out); a lesson on a
      period that is no longer lesson time for any of its classes is left out (rule 9).
    - **model:** `dict(main model, lessons=…)`; `teachers`, `rooms` and `subjects` extended for names the main lacks
      (as `ttgen/export.py` `_model` does, lines 93–126); `class_ix` / `teacher_ix` / `room_ix` rebuilt when the main
      has them; `checks = ttgen.export.check_model(laid)` when the main has `checks`. Everything else shared.
    - **meta:** `dict(main meta, published_at = main's + "".join(" + %s, approved %s" % (name, approved_at)),
      specials={iso: [dict(id, name, classes, periods=[from, to])]}, made_way={iso: [dict(key, p, n, classes, subject,
      group, teachers, left, runs, whole, special)]})`, where `key` = `key_of(main model, row, iso, day)` of the main
      lesson, `left` the classes that left, `runs` the periods still running (`[]` when `whole`), `special` the name.
  - `day_lessons(laid, iso) -> list[dict]`: the laid model's lessons on that date's cycle day (for tests and review).
  - `ttgen/export.py` (both copies): `student_rows` and the personal view's filter (line 1152) leave out a lesson whose
    `left` holds the student's class. Main lessons have no `left`, so main answers do not change.

- [ ] **Step 1: Write the failing tests** (sample school, `F.CAL`, `D5 = date(2026, 10, 5)`):
  - `nothing_laid_returns_same_object`: `lay_on(p, [], cal, D5) is p`; a copy dated 19–23 Oct → `is p`.
  - `empty_whole_days_for_3A`: a 3A copy, empty, whole days, no lessons → on Odd Mon no lesson holds 3A; 3A-only
    lessons are gone; lessons without 3A are equal to the main's; `made_way["2026-10-05"]` lists each, `whole` true for
    3A-only ones.
  - `band_keeps_running` (Review Focus 1): the lesson with classes `["3A", "4A"]`; a 3A copy changing its cell → it
    runs for `["4A"]`, same teachers and room, with `left == ["3A"]`; its `made_way` entry has `left == ["3A"]`,
    `whole` false.
  - `students_follow_their_class`: a copy changing periods 6 to 8 for 3A only (the two-class band lessons are there)
    → a 3A student in group 3PC1 gets no band lesson from `student_rows(laid_model, "3A", ["3PC1"])` nor in the
    personal view's lessons; a 3B student in 3PC1 still gets it; a 3A student gets a special lesson of group
    "Entire Class" put there.
  - `one_class_leaves_one_period`: 3A changes only period 6 of a band lesson → a run at period 6 with `["3B"]` and
    `left == ["3A"]`, and a run at periods 7–8 with `["3A", "3B"]`.
  - `middle_period_cut` (Review Focus 1): the lesson with two classes and `n == 3` (periods 6–8); a Sec 3 copy changing
    period 7 for both → that lesson becomes two runs, periods 6 and 8, `n == 1`, the second id ≥ `ID_BASE`; its
    `made_way` entry has `runs == [6, 8]`.
  - `kept_cells_change_nothing`: start "main", one special lesson for 3A at period 2 (free on Odd Mon) → main lessons
    unchanged, one added with `special` = the copy's id and `new` True.
  - `ids_and_names`: two copies, three lessons → ids in the order above, none equal to a main id; a new subject in
    `model["subjects"]`, a new room in `room_ix`, a new teacher in `teacher_ix`.
  - `gone_class_and_break_left_out` (rule 9): a lesson for `["3A", "9Z"]` keeps only 3A; one at period 11 is left out.
  - `only_its_dates`: a copy on Mon 5 Oct only → Odd Tue equals the main's; a date the copy has not → main.
  - `meta_lists`: `published_at` ends " + Orientation week, approved …"; `specials` and `made_way` keyed by ISO date.
- [ ] **Step 2: Run** `.venv/bin/python tests/test_specials_overlay.py` → FAIL.
- [ ] **Step 3: Implement** `specials/overlay.py`.
- [ ] **Step 4: Run** it → PASS.
- [ ] **Step 5: Commit** `git commit -m "Special timetables: laid on a week, pure"`.

### Task 5: The store lays approved special timetables on each week

**Files:**
- Modify: `store.py` (`Timetables`, `published()`), `relief/lessons.py` (`on_date` items carry `special`)
- Test: `tests/test_temp_timetable.py`, `tests/test_specials_store.py` (new)

**Interfaces:**
- Consumes: `specials.files.approved_copies()` / `stamp()`, `specials.overlay.lay_on` / `week_of`,
  `relief.settings.load(main)["calendar"]` (imported inside the function: relief imports store).
- Produces:
  - `store.Timetables(main, copies=(), cal=None)`: the main timetable's dict as now, plus `.main`, `.copies`, `.cal`;
    `.on(d)` → `lay_on(main, copies, cal, d)`, cached on the object per week (key: the week's Monday); `self.main` when
    `copies` is empty or `cal` has no terms.
  - `store.published()` → the same `Timetables` object while the main stamp, `specials.files.stamp()` and the relief
    settings file's mtime are unchanged; a new one (empty cache) when any changes.
  - `relief.lessons.on_date` items gain `special` (the lesson's `special`, else "").

- [ ] **Step 1: Write the failing tests:**
  - `tests/test_temp_timetable.py`: bring back PR #137's reader tests (`git show 91b2599:tests/test_temp_timetable.py`)
    with its `book()` replaced by `laid(*copies) = store.Timetables(main_pub(), copies, F.CAL)`: relief `on_date` on a
    laid date lists the special lesson (with `special`) and not the made-way one; exams `day_view` and `merged_view` on
    a laid date use the laid lessons; `nothing_laid_on_same_answers` equals the snapshot both for
    `store.Timetables(main_pub())` and for `laid(copy dated 19–23 Oct)`; `store.at(laid(), D5) is laid().main`.
  - `half_week_two_levels` (Review Focus 4): copy A for Sec 3 on 5–6 Oct, copy B for Sec 4 on 7–9 Oct →
    `t.on(Mon) is t.on(Fri)`; Monday has A's lessons, not B's; Thursday has B's; `relief.free.week_so_far` for a Sec 3
    teacher on Friday counts A's special lessons of theirs.
  - `exam_on_top` (rule 8): an exam schedule for 3A over a special lesson's period (built as
    `tests/test_exams_relief.py` builds its schedule) → `exams.days.merged_view(t, cal, [sched], "2026-10-05")` marks
    the special lesson's row not running.
  - `tests/test_specials_store.py` (temp `DATA_DIR`): saving an approved record makes `store.published()` a new object
    whose `.on(D5)` has the special lesson; saving it withdrawn → `published().on(D5) is published().main`; 200 calls of
    `.on()` within one laid week take under 0.05 s after the first; with 20 drafts saved and nothing approved, 200
    calls of `store.published()` take under 0.05 s after the first and read no special timetable file.
- [ ] **Step 2: Run** both → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** both plus `tests/test_relief*.py`, `tests/test_exams*.py`, `tests/test_programme.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "The store lays approved special timetables on each week"`.

### Task 6: Relief learns what made way and who is at a special lesson

**Files:**
- Modify: `exams/relief_links.py`
- Test: `tests/test_specials_relief.py` (new)

**Interfaces:**
- Consumes: the laid pub's `meta["made_way"]` (Task 4), `specials.rules.as_approved` / `last_date`,
  `specials.files.all_saved()`.
- Produces:
  - `Links._day`: its early returns (no schedules; no schedule that date) do not skip a date whose laid pub
    (`store.at(self.pub, iso)`) has `made_way` for it. `Links._read_day`: every made-way entry registers the main
    lesson's own key, as exams do for a lesson they stop: `runs[key] = set(entry["runs"])`, and for a `whole` entry
    also `stopped[key]` = the why `"{left} is/are on {special}"`. So a relief record made before approval keeps
    working under its old key: `stopped()` finds the key in `runs` and answers the why (whole) or "" (a band lesson
    some classes left, a lesson cut into runs: it still happens for its teacher). The laid runs' own new keys are what
    relief lists from then on.
  - `_windows_of(ap, model)`: for `ap["kind"] == "special"`, one window per teacher per special lesson
    (`(name, iso, start, end)` from `exams.days.bounds`).
  - `backups`, `sync`, `to_sync`: for a record of kind "special", `as_approved` / `last_date` from `specials.rules` in
    place of `exams.approval`'s; its `Links` is built over the exam schedules only (a special is not an exam window);
    `backups` skips a lesson whose `special` is the record's id; `sync` sends `by` = its `in_charge`,
    `text = AT_SPECIAL % name`, `source = dict(id, kind="special")`. A special timetable has no "Handled ourselves"
    list in stage 1, so `handled` is empty for it.
  - `sync_all(pub, cal, today, first=None)`: `to_sync` runs over `_schedules.all_saved() + specials.files.all_saved()`.

- [ ] **Step 1: Write the failing tests** (sample school, `F.CAL`, today 2026-10-01, temp `DATA_DIR` set up as
  `tests/test_exams_relief.py` does):
  - `made_way_not_happening` (Review Focus 2): a relief request made on 1 Oct for 3A's first lesson on 5 Oct (Odd Mon); then a 3A
    special timetable, empty, on 5 Oct, approved → `Links.load(store.published(), cal).stopped(that lesson) ==
    "3A is on Orientation week"`; `relief.tell.stopped_text(...)` for it starts "❌ Not happening:"; the request is still
    in `relief.absences.all_records()`, not cancelled.
  - `teacher_at_special_gets_backup` (Review Focus 3): the teacher of 4A's lesson at periods 1–2 on Odd Mon teaches a
    3A special lesson at period 2 on 5 Oct; approve; `sync_all` → one planned absence for them, 5 Oct, holding exactly
    that 4A lesson, `reason_text == "At Orientation week"`, `by` = the teacher in charge; the special lesson not in it.
  - `withdraw_cancels_backup`: withdraw and `sync_all` → that backup cancelled "The schedule was withdrawn."
  - `band_still_runs`: a relief request made on 1 Oct for the `["3A", "4A"]` lesson on 5 Oct; then a 3A special
    changing it, approved → `stopped()` of the request's lesson (old key) is ""; its teacher gets no backup.
  - `cut_still_runs`: the same for the two-class `n == 3` lesson with period 7 changed for both → "".
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** it plus `tests/test_exams_relief.py`, `tests/test_relief_telegram.py`, `tests/test_relief_change.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Relief: made-way lessons and teachers at special lessons"`.

### Task 7: The routes

**Files:**
- Modify: `app.py`
- Test: `tests/test_specials_routes.py` (new), `tests/test_routes.py` (a role entry per new route)

**Interfaces:**
- Consumes: Tasks 3–6.
- Produces (JSON; errors `{"error": sentence}`; every saving route takes the page's `rev` and answers 409
  `REV_CONFLICT` when it differs; each holds `specials.files.editing()` from load to save):
  - `_special_gate()` on the pattern of `_event_gate()`: `(pub, who, every, err)`, `every` = the `exams` right;
    signed in by name, or the committee right (read-only).
  - `GET /api/specials`: `{specials: [row], can_make, approver, strong, nobody_approves, levels, classes: [[name, level]],
    teachers, times: [[start, end]], calendar_ok}`; a row: id, name, in_charge, first, last, who text, periods text,
    lessons count, relief count, label, status, `can_change`. Rows: the asker's own; all for the `exams` right; all,
    `can_change` false, for the `committee` right. `times` from `exams.days.bounds`.
  - `GET /api/specials/school-days?first=&last=` → `{dates: [iso], text: SCHOOL_DAYS}`.
  - `POST /api/specials` `{name, who, first, last, periods, start, in_charge?}` → 201 with the record. Anyone signed in
    by name; `in_charge` only from the `exams` right (checked as `_may_be_in_charge`), else the asker.
  - `GET /api/specials/<id>?date=` → `{special, rev, label, review, grid, can_change, approver, strong, readonly,
    nobody_approves}`; `grid` for that date: per class of the model's order (the space's classes first), per period:
    the main lesson there (subject, teachers, room, group), `space` true/false, `kept` true/false, `lesson` (the special
    lesson's id there, or null), `slot` (lesson time or not).
  - `PUT /api/specials/<id>` `{rev, name?, who?, first?, last?, periods?}` → `{special, dropped}`.
  - `POST /api/specials/<id>/day` `{rev, date, periods}` (null = not on this day) → `{special, dropped}`.
  - `POST /api/specials/<id>/lessons` `{rev, lesson, frees?}`; `DELETE /api/specials/<id>/lessons/<lid>?rev=`;
    `POST /api/specials/<id>/cells` `{rev, date, class, periods, kept}`; `POST /api/specials/<id>/copy-day`
    `{rev, from, to: [iso]}`.
  - `POST /api/specials/<id>/send` (the teacher in charge or the `exams` right; the refusals against the others).
  - `POST /api/specials/<id>/approve`, `/send-back` `{note}`, `/withdraw`, `/in-charge` `{name}`: the `exams` right and
    a strong sign-in, else 403 `ONLY_EE` (no `exams` right) or `STRONG_NEEDED` (right, but no password or Google).
  - `DELETE /api/specials/<id>`: the teacher in charge while draft, sent back or withdrawn; the `exams` right unless
    approved; an approved one → 409 `WITHDRAW_FIRST`.
  - Open and change: the teacher in charge and the `exams` right; read-only: the `committee` right; anyone else 404.
  - After send, approve, send back, withdraw, in charge: a history line by `_exams_entry` (link `/specials/<id>`).
    After approve, withdraw, and a saved change to an approved one: `_relief_sync(store.published())` with
    `first` = the record (holding `specials.files.editing()` then `exams_schedules.editing()`).
  - `_bar_waiting`: the committee's exam count as now, plus, for the `exams` right, special timetables "waiting" or
    "changes"; None when neither right.
  - `nobody_approves`: no account in `accounts.people` has an `exams` extra dated today or later.
  - `POST /api/events` answers 410 `{"error": "New events are made as special timetables now."}`; an old event's other
    routes (open, delete) stay.

- [ ] **Step 1: Write the failing tests** (made-up accounts: "Ms Test Maker" by password; "Mr Test Other" by password;
  "Ms Test Approver" with Exams and events until 2026-12-31, by password, and again by code; the shared committee code):
  - `make_and_list`: the maker makes a Sec 3 whole-days empty one → 201; the list shows it to the maker and the
    approver, to the committee code with `can_change` false, and not to Mr Test Other; Mr Test Other's GET of it → 404.
  - `school_days`: 5–11 Oct → 5 dates, "5 school days".
  - `editing_routes`: add a lesson, set a cell back to kept, copy the day, set a day to periods 1–6 (`[0, 5]`), move a
    main lesson with `frees`; a stale `rev` → 409 `REV_CONFLICT`.
  - `send_and_approve`: the maker sends (200), the approver by password approves (200) → `store.published().on(D5)`
    holds the special lesson; history has "approved"; a planned absence exists for a teacher at a special lesson whose
    main lesson elsewhere runs.
  - `approve_needs_strong`: the approver by code → 403 `STRONG_NEEDED`; the maker → 403 `ONLY_EE`.
  - `tick_lapsed` (Review Focus 5): the approver's Exams and events date set to yesterday → the approver gets 403
    `ONLY_EE`; `GET /api/specials` and the special's GET answer `nobody_approves: true`.
  - `delete_rules`: the maker deletes a draft (200); an approved one → 409 `WITHDRAW_FIRST`; the approver deletes a
    waiting one (200).
  - `badge`: one waiting → `_bar_waiting()` counts it for the approver, not for the maker.
  - `old_app_untouched`: nothing was written under `DATA/exams/schedules/`.
  - `no_new_events`: `POST /api/events` → 410 with that sentence; deleting an old event draft still works.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `app.py`; route bodies stay thin (rules in `specials/`).
- [ ] **Step 4: Run** it plus `tests/test_routes.py`, `tests/test_accounts.py`, `tests/test_topbar.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Special timetables: routes, rights, approval and history"`.

### Task 8: The review, a main publish after approval, renamed teachers

**Files:**
- Create: `specials/review.py`
- Modify: `app.py` (`draft_publish`; the special's GET fills `review`), `specials/files.py` (`rename_teachers`)
- Test: `tests/test_specials_review.py` (new)

**Interfaces:**
- Produces:
  - `specials.review.review(sp, pub, cal, others) -> dict(lessons:int, made_way:int, freed:{iso: [str]},
    relief:[dict(teacher, date, p, n, classes, subject)], rooms:[str], told:{iso: [str]}, refused:[str])`: works on
    `lay_on(main, [public(sp) shaped as as_approved gives] + others, cal, d)` for each week of `sp`; `relief` = each
    teacher at a special lesson whose main lesson (kept, or outside the space) runs then; `told[iso]` holds `MADE_WAY`,
    `RELIEF_NEEDED`, `ROOM_USED`, `FREE` and `CUT` lines in period order; `refused` = `rules.refusals(...)`.
  - `specials.review.checked_again(sp, pub, cal) -> list[str]`: the `CHECKED_AGAIN` lines (class gone; no longer lesson
    time). A room or teacher no longer in the setup is kept as written, not named.
  - `specials.files.rename_teachers(pairs) -> int`: in every record's lessons, its approved copy's lessons and
    `in_charge`; saves those changed; returns how many.
  - `draft_publish`, after the main publish and its renames: `rename_teachers` with the same pairs; for each record with
    an approved copy, `checked = dict(published_at=<new stamp>, lines=checked_again(...))`, saved; then the relief sync
    already there (which now syncs specials, Task 6).

- [ ] **Step 1: Write the failing tests:**
  - `review_counts`: a Sec 3 empty special with three lessons, one taught by 4A's period 1–2 teacher at period 2 →
    `lessons == 3`; `made_way` = 3A's and 3B's main lessons on those dates; `relief` = that one 4A lesson; `told`
    has its `RELIEF_NEEDED` line and a `FREE` line for an empty changed cell.
  - `cut_line`: Task 4's middle-period case gives, per class, a `CUT` line in `told` with 1-based periods
    ("periods 7 to 9: only periods 7 and 9 run.").
  - `checked_again_after_publish` (Review Focus 3): publish a main timetable where period 2 of 3A's Odd Mon is no longer
    lesson time → `checked_again` names the special lesson there; the laid model leaves it out; `sync_all` takes the
    4A teacher's lesson out of the backup (cancelled "The duty changed." when it held nothing else).
  - `renames_reach_specials`: `rename_teachers([("Ms Old Name", "Ms New Name")])` changes a lesson's teacher, the
    approved copy's, and `in_charge`; returns 1.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** it plus `tests/test_specials_routes.py`, `tests/test_history_draft.py`, `tests/smoke.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Special timetables: the review, checked again after a publish, renamed teachers"`.

### Task 9: The main site shows the laid-on week

**Files:**
- Modify: `app.py` (`/timetable`, `/me`, `/api/day`, `/api/today`, the person and class `/pdf/...` routes)
- Modify: `ttgen/timetable_page.html` and its skill copy (marks special lessons; carries `on` in its own links)
- Test: `tests/test_specials_site.py` (new), `tests/timetable_page.test.js`

**Interfaces:**
- Produces:
  - `?on=YYYY-MM-DD` on `/timetable`, `/me`, `/api/day`, `/api/today` and a person's or class's PDF: the page shows
    `store.at(pub, on)` (today when absent); a bad date → 400 `{"error": "Use a date like 2027-01-04."}`. The ready-made
    downloads (class book, all teachers) stay the main timetable's.
  - `/api/day?date=` answers `{"href": "/timetable?on=<date>"}` (or `/me?on=`) when `store.at(pub, date)` is not the
    page's own pub; else the day as now.
  - Lines above the page: one main-site line per special timetable in the shown week, then the "You are looking at"
    line when `on`'s week is not today's.
  - The page draws a special lesson's cell with class `sp` (`#e3edfb`, border `#9db4cf`, as the mockup).

- [ ] **Step 1: Write the failing tests:**
  - `tests/test_specials_site.py` (an approved 3A special on 5–9 Oct, today 2026-10-01): `/timetable` has no special
    line; `/timetable?on=2026-10-05` has "Special timetable: Orientation week · 3A, whole days, Mon 5 – Fri 9 Oct. The
    rest of the day is the main timetable." and "You are looking at the week of Mon 5 Oct."; `/api/day?date=2026-10-05`
    from today's page → `href == "/timetable?on=2026-10-05"`; with `on=2026-10-05` → the day; 3A's PDF with
    `on=2026-10-05` differs from today's, the class book does not; `?on=2026-13-01` → 400; today 2026-10-05 → the
    special line without "You are looking at".
  - `tests/timetable_page.test.js`: PR #137's `t` tests rewritten for `on`; a lesson with `special` gets class `sp`.
- [ ] **Step 2: Run** both → FAIL.
- [ ] **Step 3: Implement**; `cmp ttgen/timetable_page.html skill/school-timetable-generator/scripts/ttgen/timetable_page.html`.
- [ ] **Step 4: Run** both plus `tests/test_routes.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Main site: the week with its special timetables, ?on= a date"`.

### Task 10: The Special timetable list and New special timetable

**Files:**
- Create: `static/specials.html` (the shell of `static/exams.html`), `static/specials.js`
- Modify: `app.py` (page route `GET /specials`; `_bar_subs`), `static/exams.js` (New event goes; Old events fold),
  `static/style.css`
- Test: `tests/specials_page.test.js` (new), `tests/exams.test.js`, `tests/test_topbar.py`

**Interfaces:**
- Consumes: `GET/POST /api/specials`, `/api/specials/school-days` (Task 7).
- Produces:
  - `_bar_subs()["exams"]`: **Exam timetable** (`/exams`, the `exams` or `committee` right), **Special timetable**
    (`/specials`, anyone signed in by name or the `committee` right), Plan with AI, Exam settings (as now). The heading
    of both list pages: "Exams and special timetables".
  - `/specials` (mockup 1): rows (name, teacher in charge, dates, who, periods, lessons, lessons needing relief, the
    state); Ended folded; **+ New special timetable** when `can_make`. The form (mockup 2): Name; Who (Whole school,
    level ticks, Some classes…); first and last date with the school-days text; Periods (Whole days, or from–to with
    clock times from `times`); Start from (the main timetable's lessons, preselected; Empty); Teacher in charge (the
    asker; a picker for the `exams` right).
  - `/exams`: no **+ New event**; saved events listed under a folded "Old events", each opening its page with only
    Delete offered for a draft.
  - Pure helpers for tests: `listHTML(rows)`, `rowHTML(row)`, `newFormHTML(info)`.

- [ ] **Step 1: Write the failing tests:** `rowHTML` of a waiting row shows "Waiting for the Exams and Events
  committee" and "3 lessons need relief"; `newFormHTML` with levels Sec 3 and Sec 4 has Whole school, two level ticks,
  "Some classes…", and Start from with the main timetable's lessons checked; `listHTML` folds Ended rows; the exams
  list HTML has no New event button and folds events under "Old events"; `tests/test_topbar.py`: a teacher signed in
  by name gets Special timetable in `_bar_subs()["exams"]`, and the approver gets all four in order.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `node --check static/specials.js`; `node --check static/exams.js`.
- [ ] **Step 4: Run** every node suite and `tests/test_topbar.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Special timetable list and form; New event goes"`.

### Task 11: A special timetable's page: putting in its lessons

**Files:**
- Modify: `static/specials.js`, `app.py` (page route `GET /specials/<id>`, rights as Task 7), `static/style.css`
- Test: `tests/specials_page.test.js`

**Interfaces:**
- Consumes: the special's GET, PUT, `/day`, `/lessons`, `/cells`, `/copy-day`, `/send` (Task 7).
- Produces (mockup 3): a tab per date; for the chosen date, its periods (whole day / periods a to b / not on this day);
  the grid (classes down, periods across; non-lesson slots drawn and not clickable; outside the space grey). A kept
  cell shows the main lesson with **Change** (opens the lesson form filled from the main lesson, with `frees` its
  cells); a changed cell shows its special lesson (spanning its periods) or "+", with **Put the main lesson back**.
  The side form: Name, Classes (the space's classes), first period and length, Teachers (published teachers), Room
  (venues, or none), Save, Delete, Cancel. **Copy this day to…** (date ticks). The box under the grid: `told[date]`
  and `refused`. **Send for approval** enabled when `refused` is empty. The state, the note when sent back, and the
  checked-again lines when present. A 409 shows its sentence and reloads.
- Pure helpers: `gridHTML(grid, day)`, `cellAction(cell) -> "change" | "edit" | "add" | "none"`,
  `lessonFormHTML(form, space)`, `boxHTML(review, iso)`.

- [ ] **Step 1: Write the failing tests:** `gridHTML` for a day with a kept cell, a two-period special lesson (one cell,
  `colspan=2`), an empty changed cell ("+"), a break, and a cell outside the space; `cellAction` of each ("change",
  "edit", "add", "none", "none"); `lessonFormHTML` lists only the space's classes; `boxHTML` shows that date's `told`
  lines, relief lines marked `warn`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `node --check static/specials.js`.
- [ ] **Step 4: Run** every node suite → PASS.
- [ ] **Step 5: Commit** `git commit -m "A special timetable's page: the grid and its lessons"`.

### Task 12: Approving on the special timetable's page

**Files:**
- Modify: `static/specials.js`, `static/style.css`
- Test: `tests/specials_page.test.js`

**Interfaces:**
- Consumes: approve, send-back, withdraw, in-charge, DELETE (Task 7); `review` (Task 8).
- Produces (mockup 4): `approvalHTML(sp, review, who)` with `who = {approver, strong, readonly, in_charge,
  nobody_approves}`: for an approver with a strong sign-in, while waiting or changes waiting, tiles (special lessons,
  main lessons making way, lessons needing relief, clashes = `refused.length`), the relief list, the rooms, **Approve**
  and **Send back with a note**; when approved, **Withdraw** and **Hand to another teacher**; an approver by code gets
  `STRONG_NEEDED` in place of the buttons; read-only gets `READ_ONLY` and no form or button anywhere on the page; the
  teacher in charge, while waiting, gets `NOBODY_APPROVES` when `nobody_approves`.

- [ ] **Step 1: Write the failing tests** for `approvalHTML`: approver + strong + waiting → Approve and Send back;
  approver by code → `STRONG_NEEDED`, no Approve; read-only → `READ_ONLY`, no button; in charge + nobody approves →
  `NOBODY_APPROVES`; approved → Withdraw and Hand to another teacher.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** every node suite → PASS.
- [ ] **Step 5: Commit** `git commit -m "A special timetable's page: approving"`.

## Finishing (the controller)

- Every Python and node suite; `node --check` on every page script; `--full` for test_typed, test_helper, test_fixes
  and smoke (test_typed and test_helper also fail on main 91b2599: compare on the same machine).
- The real timetable (a scratch copy of the Final V1 data, counts and hashes only, deleted after): with nothing
  approved, relief for every teacher over 10 dates, `/api/day`, `/api/today` and `/api/status` equal main 91b2599 by
  hash at the same timings; a made-up Sec 1 orientation week 4–8 Jan 2027 (2027 Term 1 in a scratch calendar) with kept
  and changed cells, copied and new lessons: lessons per date, made-way counts, planned absences, the next week unchanged.
- An older app (91b2599) started on the data written: it starts, publishes and shows the main timetable, and with a
  live planned absence from a special timetable its relief page, its report and the bot's `due()` load without error.
- A browser walk on a made-up school at `http://<name>.localhost:<port>`: make, fill, send, approve as the committee,
  the main site inside and outside the week, phone width, a main publish after approval.
- The names check on the branch before any push; a notes file
  `docs/superpowers/plans/2026-12-08-special-timetable-stage-1-notes.md`.
- For the lead at the deploy: tick Exams and events with an end date for the approvers; add 2027 Term 1; delete the
  empty Orientation Week event.
