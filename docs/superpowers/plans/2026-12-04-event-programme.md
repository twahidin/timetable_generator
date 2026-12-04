# A programme inside an event (implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** an event can run as a day-by-day programme of activities (rows of time, activity, who for, where, led by), so
orientation week shows each class's real day, holds rooms only while used, keeps the programme team busy for the
programme hours and row leaders busy only in their rows, and lets a stand-in cover someone away on the days they are away.

**Architecture:** one new pure module, `exams/programme.py`, owns the stored rows and everything worked out from them
(class spans, programme hours, team and leaders on a date with stand-ins, busy lists, clashes, change lines). The
event's per-class window becomes a list of spans everywhere (`days.spans` replaces `days._windows`, and its old callers
change shape so none can read a single span by mistake); spans that stop lessons are widened to period edges at the
source (`days.stop_spans`), so `_rows`, `relief_links._held` and the `runs` set keep today's containment rule. Events
that run as one block go through the same code and must give byte-for-byte today's answers: Task 1 freezes them.

**Tech Stack:** Python 3 / Flask (`exams/*.py`, `app.py`), reportlab (printouts), plain JS (`static/exams.js`,
`ttgen/timetable_page.html`), plain-assert tests (`.venv/bin/python tests/<name>.py`, `node tests/<name>.test.js`).

**Spec:** `docs/superpowers/specs/2026-12-04-event-programme-design.md` (approved 4 December 2026; read it first).

## Global Constraints

- **One-block events, exams and common tests do not change at all.** `tests/one_block_snapshot.json` (Task 1) must
  still match after every task. `approval.public()` gains programme keys **only** when `runs == "programme"`, so every
  stored event's `fp()` and `sent_fp` stay as they are.
- An old stored event has no `runs`, `programme`, `stand_ins` or `published_at`: read it as `runs="block"`,
  `programme={}`, `stand_ins={}`; `_check_event_body` fills those defaults, never refuses the record for lacking them.
- Programme times are stored as 24-hour `"HH:MM"`, any minute, from `06:00` to `20:00`. Period times come only from
  `exams.days.bounds(model)`; never read the model's `times` (a 12-hour clock: "1.00" is 13:00).
- Limits: at most 40 rows a day; activity at most 80 characters; typed place at most 80 characters.
- Programme sentences are exactly the ones in the section **Words** below.
- Tests, samples and notes use made-up names only (the sample school in `exams/fake.py`). Never the school's name, real
  staff or real class codes. On the real setup, report counts and hashes only.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. To see a test fail on old code use
  `git show REV:path` into a scratch file. After your task `git stash list` must still show exactly two entries.
- Never use `pkill`/`killall` by name or pattern; stop only processes you started, by PID.
- `ttgen/timetable_page.html` keeps long one-line statements: comments there are `/* */`, never `//`; after editing,
  cut out its last `<script>` and run `node --check` on it; open the page in a browser (no test runs that script).
- Browser checks: a scratch `DATA_DIR`, `AI_PROVIDER=mock`, never the repo's `data/`; open the server as
  `http://<name>.localhost:<port>/`; real pointer actions; `<input type=time>` is filled by clicking the hour part and key
  presses.
- Run Python with the worktree's `.venv/bin/python` (a link to the dev checkout's `.venv`).
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Two events' rows meeting mid-period** (event A's row for 3A ends 09:50, event B's row for 3A starts 09:50, period
   09:40–10:00): no clash is reported between them, and the period stops for 3A. (Task 4,
   `adjacent_rows_of_two_events_are_not_a_clash`.)
2. **Rows outside the period grid** (07:30–08:00 before the first period, 16:30–17:00 after the last): exact times on
   every page, grid position clamped (`p` 0.0 / 26.0, never negative), no lesson stopped after school. (Task 6,
   `rows_outside_the_period_grid`.)
3. **Who narrowed under a row**: a row's For names a level or class no longer in the event's Who: the save is refused
   with "Sec 4 is not in this event." (the page asks first and takes it off the rows). (Task 3,
   `programme_check_refuses_bad_rows`.)
4. **A stand-in left on a day the person no longer works** (rows deleted, or the person taken off the team): the stand-in
   does nothing that day, nothing crashes, and it still shows on the Someone is away card so it can be taken off.
   (Task 5, `a_stand_in_on_a_day_without_the_person_does_nothing`.)
5. **An "Everyone" row beside one-level rows**: the whole school is out 07:30–08:00, then only Sec 3; 4A's Mathematics
   08:00–08:40 runs and no Sec 4 teacher is sent to relief. (Task 4, `everyone_row_then_one_level`.)

## Words

Every programme sentence, exactly (dates as `days.nice`, e.g. "Mon 5 Oct"; times `HH:MM`):

| Where | Sentence |
|---|---|
| check: empty activity | `Give each activity a name.` |
| check: activity too long | `An activity name can be at most 80 characters.` |
| check: place too long | `Where can be at most 80 characters.` |
| check: to ≤ from | `On {date}, {what} ends before it starts.` |
| check: outside 06:00–20:00 | `Programme times are between 06:00 and 20:00.` |
| check: too many rows | `A day can have at most 40 activities.` |
| check: date outside the event | `{date} is not a date of the event.` (date as `days.nice`) |
| check: For not in the event | `{level or class} is not in this event.` |
| check: unknown room / name | today's `{x} is not a room of the published timetable.` / `{x} is not on the published timetable or the staff list.` |
| check: anything malformed | `schedules.EVENT_WRONG` |
| clash: class in two rows | `{class} is in {what A} and {what B} at {later start} on {date}.` (A before B in the day's row order) |
| clash: leader in two rows | `{name} leads {what A} and {what B} at {later start} on {date}.` (same order) |
| clash: leader not free | `{name}, {date} {from}–{to} ({what}): {why}.` (`why` from `invigilate._free`) |
| cut | `{date}: {what} {starts|ends} at {time}, in the middle of {a}–{b}; that period stops for {classes}.` |
| vanished | `{date}, {what}: {name} is not on the timetable now.` (send stops until fixed) |
| summary line | `{classes}: in the programme {a}–{b}[ and {c}–{d}…]; usual lessons the rest of the day.` |
| change: added / removed | `{date}: {row}: added.` / `{date}: {row}: removed.` |
| change: changed | `{date}: {what}: now {row without what}.` |
| change: how it runs | `How it runs: one block each day → a programme of activities.` (or the reverse) |
| change: re-checked | `Checked again for the timetable published on {date}.` |
| listing place | `Programme: {n} activities over {d} days` (`1 activity`, `1 day` when one) |
| stand-in log | `{date}: {away} (away) → {name}` and `{date}: {away} is back` (log `what="replaced"`) |
| stand-in refusals | `{away} is not in the programme on {date}.` / `{name} is in the programme already on {date}.` / `Pick at least one day.` / `There is no stand-in for {away} on {date}.` |
| away notice (relief) | `Away (from relief): {name} on {date}, in the programme. Choose a stand-in under Someone is away.` |
| re-published warning | `The timetable was published again since this was approved. Check the Programme and Lessons tabs.` |
| backup note | team: `{name} is at {event}`; leader: `{name} is at {event}: {what}` |

`{row}` is `{what} {from}–{to} for {for}[ in {place}][, led by {leaders}]`, where `{for}` is `everyone`, the levels or the
classes joined with ", "; `{place}` is the row's rooms, then `own classrooms` when ticked, then the typed place, joined
with ", "; `{leaders}` is the names, then `the form teachers` when ticked, joined with ", ".

## The stored shape

```
event["runs"]       "block" | "programme"            (missing: "block")
event["programme"]  {"2026-10-05": [row, ...]}        (missing: {})
row                 {id: 6 hex, from: "HH:MM", to: "HH:MM", what: str,
                     for: {"all": true} | {"levels": [..]} | {"classes": [..]},
                     rooms: [..], place: str, own_rooms: bool, leaders: [..], form_teachers: bool}
event["stand_ins"]  {"2026-10-06": {"<away>": "<stand-in>"}}   (missing: {}; changed only by its routes)
event["published_at"]  the timetable publish the event was last sent for (programme events only)
```

A programme event keeps its `days`, `where` and `venues` (unused while it is a programme). `going` is the programme team.

## The test fixture (used from Task 3 on)

In `tests/test_programme.py`, on `exams.fake.sample_pub()` (20-minute periods from 07:40; Mon 5 Oct 2026 is Odd Mon,
Tue 6 Oct is Odd Tue; 3A/3B are Sec 3 with homes 3-01/3-02 and form teachers Ms Aisha Rahman/Ms Chloe Tan; 4A is Sec 4):

```python
def _prog(**kw):
    e = SC.new_event("Sec 3 Orientation", ["Sec 3", "Sec 4"], [], "2026-10-05", "2026-10-06", "Ms Aisha Rahman", "Ms Aisha Rahman")
    e.update(runs="programme", going=["Ms Aisha Rahman", "Ms Chloe Tan"], programme={"2026-10-05": [
        _row("r1", "07:30", "08:00", "Opening assembly", {"all": True}, rooms=["Hall"], leaders=["Mr Hafiz Rahman"]),
        _row("r2", "08:00", "09:50", "Form time", {"levels": ["Sec 3"]}, own_rooms=True, form_teachers=True),
        _row("r3", "10:00", "10:40", "School tour", {"classes": ["3A"]}, place="Around the school", leaders=["Mr Daniel Koh"]),
        _row("r4", "10:00", "11:00", "Library visit", {"classes": ["3B"]}, rooms=["LT1"], leaders=["Ms Grace Yeo"])]})
    e.update(kw)
    return e
```

`_row(id, a, b, what, for_, rooms=(), place="", own_rooms=False, leaders=(), form_teachers=False)` builds a row dict.

---

### Task 1: Freeze what one-block events, exams and tests give today

**Files:**
- Create: `tests/test_programme.py` (the new suite; plain asserts, the `@t` pattern and env set-up of `tests/test_exams.py`)
- Create: `tests/one_block_snapshot.json`

**Interfaces:**
- Produces: `_snapshot() -> dict` in `tests/test_programme.py`, and the test `one_block_answers_unchanged`; every later task
  runs it.

- [ ] **Step 1: Write `_snapshot()`** returning, after `json.loads(json.dumps(x, sort_keys=True, default=str))`, a dict of
  these answers on `F.sample_pub()` / `F.CAL`, with fixed ids (`"ev1"`, the exam's own id replaced by `"ex1"`):
  - the one-block event of `test_exams._ev()` (copy its body; going Aisha, Grace, Hafiz; part day 07:40–10:40): `EV.on_dates`,
    `EV.going(..., [])`, `EV.lesson_lists`, `EV.freed`, `EV.flags` (with `venues=["LT1&2", "Hall"]`), `EV.cuts` (with
    the 07:40–08:00 day), `EV.who_free(..., [])`, `EV.send_errors(..., [], [])`, `EV.review` after `AP.send`,
    `SC.busies([approved copy], M)`, `sorted(AP.public(e))`, `AP.fp(e)`, `AP.changes` after the edit in
    `test_exams.event_changes_list`;
  - the same event over two dates (Mon and Tue, both 07:40–10:40);
  - `F.approved_exam()` as the main site reads it: `PB.day(pub, CAL, [copy], "2026-10-05", True)`, the same with
    `full=False, only="Ms Grace Yeo"`, `PB.my_duties(..., "Ms Grace Yeo", date(2026, 10, 1))`,
    `PB.my_exams(..., "3A-01", date(2026, 10, 1))`, `PB.listing(pub, [copy, approved event], date(2026, 10, 1), True, CAL)`;
  - `D.day_view` and `D.merged_view` of the exam and the event together on 2026-10-05;
  - `relief_links.Links(pub, CAL, [exam copy, event copy])`: `.busy(n, "2026-10-05", p, 1)` for every teacher and
    every period 0–25, and `.stopped(x)` for every lesson of Odd Mon (`x` = date, `key` from `key_of`, p, n, classes).
- [ ] **Step 2: Write the test** `one_block_answers_unchanged`: `_snapshot() == json.load(open(SNAPSHOT))`, and
  `AP.fp(<the one-block event>) == "<literal>"` with the literal copied from Step 3's output.
- [ ] **Step 3: Write the snapshot** on today's code: `.venv/bin/python tests/test_programme.py --write` writes
  `tests/one_block_snapshot.json` and prints the fp. Put the literal into the test. The fixtures make ids with
  `secrets.token_hex` (schedule and paper ids): replace it with a counter while `_snapshot()` builds them, so ids are
  the same every run. Run `--write` twice and check the two files are equal (`cmp`) before committing.
- [ ] **Step 4: Run** `.venv/bin/python tests/test_programme.py` → `1 programme tests passed`.
- [ ] **Step 5: Commit** both files: `test: freeze one-block events, exams and tests before the programme`.

### Task 2: A list of spans everywhere

**Files:**
- Modify: `exams/days.py` (`_windows` → `spans`, new `stop_spans`, `merged_view`, `day_view`)
- Modify: `exams/events.py` (`on_dates`, `other_lines`), `exams/schedules.py` (`event_busy`, `shared_line`),
  `exams/relief_links.py` (`_read_day`, `_why`, `stopped`, `relief_busies.held`), `exams/published.py` (`_ev_dates`,
  `_class_items`, `day`, `_event_row`, `my_duties`, `my_exams`)
- Test: `tests/test_programme.py`

**Interfaces:**
- Produces: `days.spans(sched, date, model, bnds) -> dict[str, list[tuple[int, int]]]`: each class's exact spans that
  date, sorted, touching spans merged; a one-block schedule gives a list of one (today's window). `days.stop_spans(sched,
  date, model, bnds)`: the same shape, used wherever lessons are stopped; for a one-block schedule it equals `spans`.
  `day_view(...)["window"]` becomes `{class: [spans]}`. `days._windows` no longer exists.

- [ ] **Step 1: Write the failing tests** `spans_are_lists`:
  `D.spans(_sched(days=SEC3), "2026-10-05", M, b) == {"3A": [(460, 980)], "3B": [(460, 980)]}`,
  `D.stop_spans(...)` equal to it, `not hasattr(D, "_windows")`.
- [ ] **Step 2: Run** → fail (`spans` not defined).
- [ ] **Step 3: Implement** `spans` and `stop_spans` (block only for now: from `_levels` and `_window` as `_windows` did)
  and change every caller listed under Files. `merged_view`, `day_view` and `relief_busies.held` use `stop_spans`;
  `_read_day` keeps `wins` (exact, for `_why`) and adds `holds` (stop spans, for `stopped()`'s `_held` fallback);
  `_why` tests overlap against any of a class's spans; `published` callers read the first span's start and the last
  span's end where they showed one window. No caller may index a single span.
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py`, `tests/test_exams_relief.py`, `tests/test_relief.py`
  → all pass, the snapshot unchanged. No existing test calls `_windows` (checked 4 Dec): this task changes no file under
  `tests/` except `tests/test_programme.py`. If an old test fails, the code is wrong, not the test; the reviewer reads
  the task's `tests/` diff to confirm.
- [ ] **Step 5: Commit** `refactor: event and exam windows are lists of spans`.

### Task 3: The programme record and its spans

**Files:**
- Create: `exams/programme.py`
- Modify: `exams/schedules.py` (`new_event`, `_check_event_body`), `exams/days.py` (`spans`, `stop_spans`, `_window`,
  `_levels` dispatch to `programme` with a function-level import; `programme` imports `days`)
- Test: `tests/test_programme.py`

**Interfaces:**
- Produces (all in `exams/programme.py`; `s` an event, `model` the published model, dates ISO):
  - `is_programme(s) -> bool` (`s.get("runs") == "programme"`)
  - `check(s, model, known: set[str]) -> None`: validates and normalises `runs`, `programme`, `stand_ins` with the
    Words sentences; sorts each day's rows by (from, what); fills missing row keys; called by `_check_event_body`
    (which first defaults the three keys: a missing key **or `None`** becomes `"block"`, `{}`, `{}`; a page save copies
    `None` into kept keys of an old record, and that must never be refused).
  - `rows_on(s, date) -> list[dict]`; `row_classes(row, s, model) -> list[str]` (in the model's class order)
  - `class_spans(s, date, model) -> dict[str, list[tuple[int, int]]]` (exact, merged);
    `stop_spans(s, date, model, bnds)` (a start `t` with `a <= t < b` for a period `(a, b)` moves to `a`; an end `t` with
    `a < t <= b` moves to `b`; a time outside every period stays; touching or overlapping spans then merge)
  - `hours(s, date) -> tuple[int, int] | None` (first row's from, last row's to)
  - `team_on(s, date) -> list[str]`; `leaders_on(row, s, date, model) -> list[str]` (names, then the row classes' form
    teachers when ticked, stand-ins for that date applied, no repeats)
  - `row_rooms(row, s, model) -> list[str]` (rooms, then home rooms of the row's classes when `own_rooms`);
    `row_text(row, s, model, with_what=True) -> str` (the `{row}` of Words)
- `new_event(...)` gains `runs="block", programme={}, stand_ins={}`; the create route passes `runs` (Task 7).

- [ ] **Step 1: Write the failing tests:**
  - `programme_spans_and_hours`: on `_prog()`, `P.class_spans(e, "2026-10-05", M) == {"3A": [(450, 590), (600, 640)],
    "3B": [(450, 590), (600, 660)], "4A": [(450, 480)]}`; `P.stop_spans(e, "2026-10-05", M, b) == {"3A": [(450, 640)],
    "3B": [(450, 660)], "4A": [(450, 480)]}` (09:50 moves to 10:00, the end of 09:40–10:00; 07:30 is before every period
    and stays; touching spans merge); `P.hours(e, "2026-10-05") == (450, 660)`; `P.hours(e, "2026-10-06") is None`;
    `D.spans(e, "2026-10-06", M, b) == {}`.
  - `programme_leaders_and_rooms`: `P.leaders_on(r2, e, "2026-10-05", M) == ["Ms Aisha Rahman", "Ms Chloe Tan"]`;
    `P.row_rooms(r2, e, M) == ["3-01", "3-02"]`; with `stand_ins={"2026-10-05": {"Ms Chloe Tan": "Mr Ben Ong"}}`,
    `team_on` Mon is `["Ms Aisha Rahman", "Mr Ben Ong"]` and `leaders_on(r2, …)` is `["Ms Aisha Rahman", "Mr Ben Ong"]`;
    `P.row_text(r4, e, M) == "Library visit 10:00–11:00 for 3B in LT1, led by Ms Grace Yeo"`.
  - `programme_check_refuses_bad_rows`: one `_bad(sentence, change)` per Words check sentence, including
    `levels=["Sec 3"]` with r1 for everyone kept and r-x `{"levels": ["Sec 4"]}` → `Sec 4 is not in this event.`,
    `"16:00"–"15:00"` → `On Mon 5 Oct, Form time ends before it starts.`, 41 rows → the 40 sentence, a row on
    2026-10-07 → `Wed 7 Oct is not a date of the event.`
  - `an_old_event_reads_as_one_block`: a stored event dict without the three keys passes `_check` and comes out with
    `runs == "block"`, and `AP.fp` of it equals its fp before the check.
- [ ] **Step 2: Run** → fail (`exams.programme` missing).
- [ ] **Step 3: Implement** `exams/programme.py` and the dispatch: `days.spans`/`stop_spans` return
  `programme.class_spans`/`stop_spans` for a programme event inside its dates; `days._window` gives `hours` (or the full
  day when None) and `days._levels` the levels of the classes in that date's rows. While `runs == "block"` the stored
  rows are kept and checked for shape only (switching back keeps them), so a Who narrowed then is not refused.
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py` → pass, snapshot unchanged.
- [ ] **Step 5: Commit** `feat: the programme record of an event and its spans`.

### Task 4: Who is busy, clashes and the three lesson lists

**Files:**
- Modify: `exams/programme.py`, `exams/schedules.py` (`event_busy`, `shared_line`), `exams/events.py` (`on_dates`,
  `fill`, `going`, `lesson_lists`, `freed`, `flags`, `cuts`, `clashes`, `send_errors`, `who_free`, `_what`)
- Test: `tests/test_programme.py`

**Interfaces:**
- Consumes: Task 3's functions.
- Produces:
  - `programme.busy_spans(s, date, model) -> dict[str, list[tuple[int, int, str]]]`: team → `(hours, "")`, each
    leader not on the team that date → `(from, to, what)` per row.
  - `programme.busies(s, model) -> list[dict]`: per date in order, first the team (`start, end` = hours, `names` = team,
    `classes` = every class in a row that date, `room=""`), then per row its leaders not on the team (only when any) and
    one busy per `row_rooms` room (`names=[]`, `classes=[]`); each with today's base keys (`id, name, status, date,
    start, end, kind="event"`). `schedules.event_busy` returns this for a programme event.
  - `programme.inside_clashes(s, model) -> list[str]`, `programme.cut_lines(s, model, bnds) -> list[str]`,
    `programme.summary(s, date, model) -> list[str]` (Words).
  - `events.leader_lines(pub, cal, s, elsewhere) -> list[str]`; `events.fill(pub, cal, s, way, dept="", names=(),
    classes=())` (for "form teachers" and "teachers then", `classes` is required for a programme event and limits
    them: empty → `ValueError("Pick which classes.")`); `events.who_free(pub, cal, s, elsewhere, away=None, dates=())`
    (a programme event: free over `away`'s busy spans on each of `dates`, not in the programme those dates).
  - `schedules.shared_line` and `events.other_lines` compare exact spans of both schedules per class.

- [ ] **Step 1: Write the failing tests:**
  - `programme_busies`: `SC.busies([dict(_prog(), id="p1", status="approved")], M)` equals, in order: team 450–660
    (Aisha, Chloe; 3A, 3B, 4A), r1 Hafiz 450–480 (3A, 3B, 4A), Hall 450–480, 3-01 480–590, 3-02 480–590, r3 Daniel
    600–640 (3A), r4 Grace 600–660 (3B), LT1 600–660.
  - `programme_lesson_lists`: `lesson_lists(_prog())["backup"] == [one item: 4A English 10:40–11:20, teacher
    "Ms Grace Yeo", note "Ms Grace Yeo is at Sec 3 Orientation: Library visit"]`; English 3A and Mathematics 3B, Pure
    Chemistry and Combined Science are in `none`; 4A Mathematics 08:00, Literature, PE and Assembly are in `runs`.
  - `everyone_row_then_one_level` (Review Focus 5): `backup` holds only that one item (nobody is sent to relief for the
    07:30–08:00 Everyone row), and `D.day_view(_PUB, CAL, e, "2026-10-05")` has 4A Mathematics 08:00–08:40 with
    `stopped == []`.
  - `programme_clashes`: a fifth row `r5` 10:00–10:40 "Quiz" for 3A → `3A is in Quiz and School tour at 10:00 on Mon 5
    Oct.` (equal starts sort by activity); r5 for 4A led by Ms Grace Yeo 10:30–10:50 → `Ms Grace Yeo leads Library visit
    and Quiz at 10:30 on Mon 5 Oct.`; Mr Ivan Lee leading r1 → `Mr Ivan Lee, Mon 5 Oct 07:30–08:00 (Opening assembly): is not available then (a
    Must rule).`; each one stops `send_errors` with `Fix the clashes first: …`.
  - `programme_cuts_and_summary`: `cut_lines` == `["Mon 5 Oct: Form time ends at 09:50, in the middle of 09:40–10:00;
    that period stops for 3A, 3B."]`; `summary(e, "2026-10-05", M)` == `["3A: in the programme 07:30–09:50 and
    10:00–10:40; usual lessons the rest of the day.", "3B: in the programme 07:30–09:50 and 10:00–11:00; usual lessons the
    rest of the day.", "4A: in the programme 07:30–08:00; usual lessons the rest of the day."]` (classes with equal spans
    share a line).
  - `adjacent_rows_of_two_events_are_not_a_clash` (Review Focus 1): event A (Who Sec 3, one row 08:00–09:50 for
    everyone) approved, event B (Who Sec 3, one row 09:50–10:40 for everyone): `EV.other_lines(_PUB, CAL, B,
    SC.busies([A], M), [A]) == []`, and `D.merged_view(_PUB, CAL, [A, B], "2026-10-05")` has Combined Science (3A, 3B,
    09:40–10:40) with `running == []`.
  - `team_fill_by_classes`: on `_prog()` with `going=[]`, `EV.fill(..., "form teachers", classes=["3A", "3B"]) ==
    ["Ms Aisha Rahman", "Ms Chloe Tan"]`; without classes → `Pick which classes.`; "teachers then" for `["3B"]` gives
    the teachers whose lessons with 3B stop during 3B's rows.
  - `who_may_stand_in`: `who_free(..., away="Ms Grace Yeo", dates=["2026-10-05"])` lists nobody busy 10:00–11:00 that
    day and nobody in the programme that day.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.** `send_errors`' duty check ("Pick a person going for every duty.") accepts the team and
  any row leader for a programme event. `lesson_lists` marks a backup when a running span overlaps the teacher's
  `busy_spans` (a one-block event keeps `going × window`); `freed` counts a room as used when a row that date holds it; `flags` checks
  each row's rooms over that row; `cuts` returns `cut_lines` for a programme event; `clashes` = people lines (team, over
  hours) + `leader_lines` + `inside_clashes` + `other_lines`.
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py`, `tests/test_exams_relief.py` → pass, snapshot unchanged.
- [ ] **Step 5: Commit** `feat: who a programme keeps busy, its clashes and its lessons`.

### Task 5: Approval, stand-ins and a new publish

**Files:**
- Modify: `exams/approval.py` (`public`, `changes`, `retimed`, new `stand_in`, `stand_in_off`), `exams/schedules.py`
  (`listing`'s `retimed`), `exams/events.py` (`send_errors` adds vanished lines; `review` for a programme),
  `exams/relief_links.py` (`away_on` text for a programme event)
- Test: `tests/test_programme.py`

**Interfaces:**
- Produces: `approval.PROGRAMME_KEYS = ("runs", "programme", "stand_ins", "published_at")`, in `public()` only for a
  programme event; `approval.stand_in(sched, away, name, dates, by, now, model) -> str` and
  `approval.stand_in_off(sched, away, date, by, now) -> str` (both copies changed at once, `sent_fp` recomputed when it
  matched, log `what="replaced"`, return the log detail); `approval.retimed` reads `published_at` for a programme event;
  `programme.vanished(s, model, known) -> list[str]`; `programme.change_lines(old, new, model) -> list[str]`.

- [ ] **Step 1: Write the failing tests:**
  - `programme_keys_only_on_a_programme`: `set(AP.public(_ev()))` unchanged from Task 1; `set(AP.public(_prog())) ==
    set(AP.SNAP + AP.EVENT_KEYS + AP.PROGRAMME_KEYS)`.
  - `programme_changes_list`: approve `_prog()`, then move r3 to 10:15, remove r4, add a row, switch nothing else →
    `[c["text"] for c in AP.changes(e, M)]` is the three Words lines in row order by date, e.g. `Mon 5 Oct: School tour:
    now 10:15–10:40 for 3A in Around the school, led by Mr Daniel Koh.`; a stand-in adds no line.
  - `stand_in_only_on_the_days_away`: `_prog()` over Mon–Tue with the same rows on Tue, approved;
    `AP.stand_in(e, "Ms Chloe Tan", "Mr Ben Ong", ["2026-10-06"], "x", NOW, M) == "Tue 6 Oct: Ms Chloe Tan (away) → Mr Ben
    Ong"`; `P.team_on` Mon still has Chloe, Tue has Ben, in both copies; `AP.done_without(e)` has it; `stand_in_off` →
    `"Tue 6 Oct: Ms Chloe Tan is back"`; each refusal sentence of Words raises.
  - `a_stand_in_on_a_day_without_the_person_does_nothing` (Review Focus 4): a stand-in for Chloe on Tue, then Tue's rows
    removed: `busies` for Tue is empty, nothing raises, and `e["stand_ins"]` still holds it.
  - `a_new_publish_is_flagged_on_a_programme`: `SC.listing(...)` says `retimed=True` for an approved programme event whose
    `published_at` differs from `published_at(pub)`, and `False` for a one-block event; a row whose leader is no longer
    on the staff list → `send_errors` has `Mon 5 Oct, Library visit: Ms Grace Yeo is not on the timetable now.`
  - `relief_names_an_away_leader`: an absence record for Mr Daniel Koh on Mon 5 Oct covering 10:00–10:40 (made as
    `tests/test_exams_relief.py` makes them), today 1 Oct → `away_on` gives the Words away notice for him.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.** In `changes()`, a programme event gives the how-it-runs line, then `change_lines`, then
  the re-checked line; it gives no `days`, `where` or `venues` lines.
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py`, `tests/test_exams_relief.py` → pass, snapshot unchanged.
- [ ] **Step 5: Commit** `feat: approval and stand-ins for a programme`.

### Task 6: What the main site, the own pages and relief show

**Files:**
- Modify: `exams/published.py` (`_class_items`, `day`, `_event_row`, `my_duties`, `my_exams`)
- Test: `tests/test_programme.py`

**Interfaces:**
- Produces: for a programme event, `_class_items` gives one item per row of the class (`label` = what, `room` = the
  row's place for that class: its rooms, its own home room when Own classrooms is ticked, the typed place; `exam` =
  event name, `kind="event"`); `day()` gives the team one teacher item over the hours (`role` "At event", `room`
  "Programme", `label` event name) and each leader one item per row (`label` "{event}, {what}", `room` the row's place);
  rooms one item per row; `my_exams` gives `days` as one item per row (`date, start, end, label, where, note`), `note`
  "then lessons as usual" when a period lies wholly between this row's end and the class's next row (or the last
  period's end) and the class's stop spans do not hold it, else ""; `my_duties` gives a team member every row of each
  day (the whole programme: `duty` = what, `room` = place, `for` = the For text) and a leader each row they lead (same
  fields); `_event_row`'s `where` is the listing place sentence.

- [ ] **Step 1: Write the failing tests:**
  - `programme_on_a_date`: `PB.day(_PUB, CAL, [approved _prog()], "2026-10-05", True)["exams"]`: classes 3A has items
    Opening assembly 07:30–08:00 Hall, Form time 08:00–09:50 3-01, School tour 10:00–10:40 Around the school; teachers
    Mr Daniel Koh has one item 10:00–10:40 "Sec 3 Orientation, School tour"; Ms Chloe Tan one item 07:30–11:00; rooms
    LT1 one item 10:00–11:00.
  - `rows_outside_the_period_grid` (Review Focus 2): a row 16:30–17:00 for 3A: its class item has `start "16:30"`,
    `p == 26.0`, `n == 0.0`; r1's item has `p == 0.0`; no lesson after 16:20 changes.
  - `my_pages_for_a_programme`: `my_exams(..., "3A-01")` days are 3A's three rows (Opening assembly in Hall, Form time
    in 3-01, School tour in Around the school) with notes `["", "", "then lessons as usual"]` (09:40–10:00 is held, so
    nothing runs between Form time and School tour); `my_duties` for Mr Daniel Koh is one row 10:00–10:40 "School tour"
    in "Around the school"; for Ms Aisha Rahman the four rows of Monday.
  - `relief_reads_a_programme`: `Links(_PUB, CAL, [approved _prog()])`: `.busy("Mr Daniel Koh", "2026-10-05", 7, 1) ==
    "At event: Sec 3 Orientation"`, `.busy("Mr Daniel Koh", "2026-10-05", 1, 1) == ""`, `.busy("Ms Chloe Tan",
    "2026-10-05", 12, 1) == ""`; `.stopped` of 4A Mathematics is `""` and of 3A English names the event.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py`, `tests/test_exams_relief.py`, `tests/test_relief.py`
  → pass, snapshot unchanged.
- [ ] **Step 5: Commit** `feat: a programme on the main site, the own pages and relief`.

### Task 7: Routes and printouts

**Files:**
- Modify: `app.py` (`events_create`, `EVENT_KEEPS`, `events_fill`, `_event_send`, `_event_free`, `_event_away`,
  `events_who`, `_event_view`, new `events_stand_in_off`, new `events_print`), `exams/printouts.py`
- Test: `tests/test_programme.py`

**Interfaces:**
- Produces:
  - `POST /api/events` accepts `runs` (`"block"` default, `"programme"`).
  - `EVENT_KEEPS` gains `"stand_ins"` and `"published_at"` (a page save never changes them).
  - `POST /api/events/<id>/fill` accepts `classes` (list of class names).
  - `_event_send` stamps `published_at = exams_make.published_at(pub)` on a programme event before sending.
  - `POST /api/events/<id>/away`: a programme event takes `{away, name, dates}` and calls `approval.stand_in`, after
    checking `name` is in `who_free(..., away, dates)`; a one-block event works as today.
  - `GET /api/events/<id>/who?away=<name>&dates=<iso>,<iso>` for a programme event.
  - `POST /api/events/<id>/stand-in-off` `{away, date}` → `approval.stand_in_off`; same rights as `/away`, and through
    the same `_exam_approval` wrapper, which runs `_relief_sync` after the action (so relief's backups follow every
    stand-in set or taken off).
  - `GET /api/events/<id>/view` adds, for a programme event: `runs`, `programme_days` (per school date of the event:
    `date, day, rows` with each row's `text` and resolved `leaders` and `rooms`, `summary` lines), `cuts` (the Words cut
    lines), `vanished`, `retimed`, and `stand_ins`.
  - `GET /api/events/<id>/print/<what>.pdf`, `what` in `printouts.EVENT_WHATS = ("programme", "classes")`, titles
    `{"programme": "Programme", "classes": "Class sheets"}`; same rights as the event; 409 `{"error": "This event has no
    programme."}` for a one-block event.
  - `printouts.event_pdf(what, pub, cal, sched, out) -> None`: "programme" = one page per date with rows (from–to,
    activity, for, where, led by) and the team at the top; "classes" = one page per class of the event, its rows on
    every date with "Lessons as usual" lines for the gaps, its form teachers and the teacher in charge at the top.
- [ ] **Step 1: Write the failing tests** `programme_routes` (with the `published(pub)`, `staff`, `committee` helpers
  copied from `tests/test_exams.py`): create with `runs="programme"`; PUT the fixture's rows → 200; a PUT that changes
  `stand_ins` keeps the stored ones; an event stored without `runs`, `programme`, `stand_ins` and `published_at` PUT
  back from its own GET → 200 and `AP.fp` unchanged; fill with classes; send stamps `published_at`; approve, and relief's
  records hold a backup for Ms Grace Yeo's 4A English 10:40–11:20 on Mon 5 Oct; away `{away: "Ms Grace Yeo", name:
  "Mr Ben Ong", dates: ["2026-10-05"]}` → 200, the stand-in on the approved copy, and that backup gone from relief's
  records (Mr Ben Ong's lessons then stop, so he gets none); `stand-in-off` → 200 and the backup is back (check relief's
  records the way `tests/test_exams_relief.py` does); `/who` lists candidates; both PDFs start with `b"%PDF"` and
  have as many `/Type /Page` objects as dates with rows / classes of the event; the PDF route on a one-block event → 409;
  `/view` has `programme_days` with the summary lines of Task 4.
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `tests/test_programme.py`, `tests/test_exams.py`, `tests/test_exams_relief.py`, `tests/test_routes.py`,
  `tests/smoke.py` → pass.
- [ ] **Step 5: Commit** `feat: programme routes and printouts`.

### Task 8: How it runs and the Programme tab

**Files:**
- Modify: `static/exams.js` (New event form, `tabEvWhen`, `EV_TABS`, new `tabEvProgramme`, `onEventField` and click
  handlers), `static/style.css`
- Test: `tests/exams.test.js`

**Interfaces:**
- Consumes: Task 7's `/view` payload and routes.
- Produces (pure, cut out by name in `tests/exams.test.js`): `progSort(rows) -> rows` (by from, then what);
  `forText(row) -> string` ("Everyone", the levels, or the classes, joined ", "); `copyTargets(days, from) -> [{date,
  label, has}]` (the other school days and how many rows each has); `newRow(rows) -> row` (from = the last row's to, or
  "08:00" when none; to = from + 30 minutes; for Everyone; empty what).
- The page, as the spec's sketch: **How it runs** segmented control on New event and What and when (a programme hides
  Each day, Where and Venues in school and says "The Programme tab sets each day's activities, times and places.");
  **Whole school** tick on Who; the **Programme** tab between What and when and Who goes: day chips with row counts
  ("Not a school day" greyed), the rows table (From/To time inputs, Activity, For as the event's Who control defaulting
  to Everyone, Where = rooms picker + Own classrooms tick + typed place, Led by = names + Form teachers tick), ⧉ copy
  row, ✕ remove, + Add a row, Copy this day to… (one `confirm()` naming the rows replaced), Print the programme and Print
  class sheets (links to Task 7's PDFs), the summary lines, then Clashes and the cut lines. Removing a level or class a
  row uses asks first and takes it off those rows; changing the dates so rows fall outside asks first and drops them.
- [ ] **Step 1: Write the failing node tests** for the four helpers (one `t(...)` each, exact outputs).
- [ ] **Step 2: Run** `node tests/exams.test.js` → fail.
- [ ] **Step 3: Implement** the helpers and the page.
- [ ] **Step 4: Run** `node tests/exams.test.js`, `node --check static/exams.js` → pass.
- [ ] **Step 5: Browser check** on a scratch server with the sample school (made-up names), by real clicks and typing:
  make a programme event with the fixture's rows; copy Monday to Tuesday (confirm shown); see the summary and the cut
  line; tick Whole school; narrow Who under a row (asked first). Then, on a **one-block** event, use every old control
  of What and when: Each day (Whole/Part, times), Where, Venues in school, save. Screenshot each; say per check which
  kind of action it was.
- [ ] **Step 6: Commit** `feat: how an event runs and its Programme tab`.

### Task 9: The programme team, Someone is away and the listing

**Files:**
- Modify: `static/exams.js` (`tabEvGoes`, `dutyEvRow`, `awayEv`, `loadEvAway`, `evReplace`, the listing's event card
  and re-published warning), `static/style.css`
- Test: `tests/exams.test.js`

**Interfaces:**
- Consumes: Task 7's `/fill` with `classes`, `/away` with `dates`, `/who?away=&dates=`, `/stand-in-off`, the view's
  `stand_ins` and `retimed`, the listing's `where` and `retimed`.
- Produces (pure, tested): `awayDays(days, today) -> [{date, label, checked}]` (the programme days from today on, today
  ticked first).
- The page: "Who goes" titled **Programme team** for a programme event; "Form teachers of [level ▾ / Some classes…]"
  and "Teachers who'd teach [ … ] then" with nothing picked until the person picks; Duties' Who offers the team and
  the row leaders; **Someone is away** for a programme event: Who is away (team and leaders), Which days (ticks),
  Who takes it (from `/who` for those days), Replace now; the stand-ins listed by date with **Take off**; the listing
  shows the place sentence and, for a re-published programme event, the Words warning (also on the event's heading).
- [ ] **Step 1: Write the failing node test** for `awayDays`.
- [ ] **Step 2: Run** `node tests/exams.test.js` → fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `node tests/exams.test.js`, `node --check static/exams.js` → pass.
- [ ] **Step 5: Browser check**, real clicks: fill the team with "Form teachers of Sec 3"; send; approve as the
  committee; set a Monday stand-in for Ms Grace Yeo and take it off. Then, on a **one-block** event, use every old
  control of Who goes (the four fills, pick, ✕), Duties (add, who, remove), send, approve, and Someone is away with
  today's Replace now. Screenshot each; say which kind of action each was.
- [ ] **Step 6: Commit** `feat: the programme team and stand-ins on the event pages`.

### Task 10: The own pages on the main site

**Files:**
- Modify: `ttgen/timetable_page.html` (`evRow` uses `d.label` and `d.where` when given; the duties row uses
  `d.room || s.where`)

**Interfaces:**
- Consumes: Task 6's `my_exams` and `my_duties` shapes.
- [ ] **Step 1: Implement** (comments `/* */` only).
- [ ] **Step 2: Check the script**: cut out the last `<script>` of `ttgen/timetable_page.html` into a scratch file and run
  `node --check` on it → no error.
- [ ] **Step 3: Browser check** on the scratch server with the approved programme event: the main site on 5 Oct as
  class 3A (three activities with places, usual lessons after), as Mr Daniel Koh (one item 10:00–10:40), as student
  3A-01 on `/me` (three rows, the last noted "then lessons as usual"), and a teacher's own duties rows; then the same
  pages with a **one-block** event only (today's rows unchanged); the phone width (375 px) for `/me`. Screenshot each.
- [ ] **Step 4: Run** `.venv/bin/python tests/smoke.py` → pass.
- [ ] **Step 5: Commit** `feat: a programme on students' and teachers' own pages`.

### Task 11: Finish

- [ ] **Step 1: Every suite** on the final code: each `tests/test_*.py`, `tests/smoke.py`, `--full` for `test_typed`,
  `test_helper`, `test_fixes` and `smoke` (alone, on a quiet machine; a failure there is compared with main in a
  detached scratch worktree), each `tests/*.test.js`, `node --check static/exams.js`. Judge each by its exit status.
- [ ] **Step 2: The real setup** (the dev checkout's `data/`, read through the server's functions, counts and hashes
  only): run Task 1's snapshot functions on the real model with a made-up one-block event and a made-up exam (the
  stored data may hold no events) on main (a detached scratch worktree) and on this branch, and compare the hashes;
  then a made-up orientation week for the first level (5 days, 6 rows a day, an Everyone row on day 1) gives counts of
  rows, lessons stopped, backups and busy people. Time the event view, relief's Today page and Who's free with that
  programme event approved: each under 1 s, and within 10% of main without it.
- [ ] **Step 3: Whole-branch review** on the most capable model, with the spec, this plan and Review Focus; one fix wave;
  re-review.
- [ ] **Step 4: Notes** in `docs/superpowers/plans/2026-12-04-event-programme-notes.md`: rulings, limits, what was not
  tried in a browser; the private-name check (school name and real names) on every file before any push.
