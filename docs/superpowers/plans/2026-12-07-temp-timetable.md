# A temporary timetable for some dates (implementation plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the committee can publish a timetable "for some dates only" (such as orientation week) next to the main
timetable, and everything that deals with a date (the main site, students' and teachers' pages, relief, the Telegram
bot, exams and events) uses the timetable in use on that date; the main timetable comes back by itself afterwards.

**Architecture:** the main timetable stays in `DATA/published/`; each temporary version lives in its own folder under
`DATA/published_temp/<12 hex>/` with the same layout and a `temp` key in its `meta.json`. `store.published()` returns a
`store.Timetables` object: a `dict` that *is* the main timetable's dict (so the 51 main-only readers change nothing) and
also answers `.on(date)`. Readers that deal with a date call `store.at(pub, date)` at the innermost place that knows the
date (a plain dict passes through unchanged, so every existing test fake keeps working). The rules (dates, replacing,
taking off, periods, calendar gaps, every sentence) live in one new pure module, `timetables.py`.

**Tech Stack:** Python 3 / Flask (`app.py`, `store.py`, `draft.py`, `fixes.py`, `versions.py`, `students.py`,
`relief/*.py`, `exams/*.py`), the published page template `ttgen/timetable_page.html` (and its skill copy), plain JS
(`static/app.js`), plain-assert tests (`.venv/bin/python tests/<name>.py`, `node tests/<name>.test.js`).

**Spec:** `docs/superpowers/specs/2026-12-07-temp-timetable-design.md` (approved 7 December 2026; read it first). The map
of every reader is `docs/superpowers/specs/2026-12-07-temp-timetable-readers.md`.

## Global Constraints

- **With no temporary timetable, nothing changes.** `tests/temp_snapshot.json` (Task 1) must still match after every
  task, given the plain sample dict, a `Timetables` with no versions, and a `Timetables` whose only version lies outside
  the dates asked. Every existing suite must still pass unchanged (the only allowed edits to old tests are named in a
  task).
- **The main folder stays `DATA/published/` with today's layout.** An older app must still read it (a rolled-back deploy
  ignores `published_temp/`). Keep `store.PUB`, `store._cache` and `store._turns` working as they do: many tests call
  `store._cache.update(stamp=None, value=None)` and write `PUB/model.pkl` / `PUB/meta.json` directly.
- **Dates** are ISO `"YYYY-MM-DD"` strings in storage and between functions (accept `datetime.date` where a reader
  already has one). The school's date is `relief.lessons.today()` (Singapore), never `datetime.date.today()`; store and
  `timetables.py` never read the clock: callers pass `today`.
- A version's `first`..`last` is **inclusive**. A version is **ended** when `last < today`. Ended versions are kept for
  ever (read for their own past days, never changed, hidden everywhere but step 9's Ended list).
- **Days before today never change**: nothing a publish, a replace or a take-off does may change which timetable is in
  use on a date before `today`.
- **Same periods:** every timetable that has not ended has equal `days`, `NP`, `times`, `school.start_time` and
  `school.period_minutes`.
- Sentences are exactly those in **Words** below. Dates in sentences: `timetables.span_text` (with the year) on the
  committee pages; without the year on the main site.
- `render_html(model, view, app=None)` keeps its signature (`tests/test_routes.py` stubs it).
- `ttgen/export.py` and `ttgen/timetable_page.html` stay byte-identical to their copies under
  `skill/school-timetable-generator/scripts/ttgen/` (three tests check it): edit both. That template keeps long one-line
  statements: comments there are `/* */`, never `//`; after editing, cut out its last `<script>` and run `node --check`.
- Tests, samples and notes use made-up names only (`exams/fake.py`'s sample school). Never the school's name beyond
  "CTSS", real staff or real class codes. On the school's real data report counts and hashes only.
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>` (to see a test fail on old code use
  `git show REV:path` into a scratch file). After your task `git stash list` must still show exactly the entries it showed
  before you started.
- Never use `pkill`/`killall` by name or pattern; stop only processes you started, by PID.
- Browser checks: a scratch `DATA_DIR`, `AI_PROVIDER=mock`, never the repo's `data/`; open the server as
  `http://<name>.localhost:<port>/`; real pointer actions (`left_click`), and say per check which kind it was.
- Run Python with the worktree's `.venv/bin/python` (a link to the dev checkout's `.venv`).
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Relief for a date in the temporary week, asked before it** (today 1 Oct, the version 19–23 Oct): `on_date`, the
   free-teacher check and the exams-to-relief links read the version on 19–23 Oct and the main one on 26 Oct. (Task 5,
   `relief_reads_the_temporary_week_ahead`.)
2. **A week across the edge** (version Thu 22 – Fri 23 Oct): teaching periods for the week of 19 Oct are the main
   timetable's Mon–Wed plus the version's Thu–Fri. (Task 5, `teaching_periods_across_the_edge`.)
3. **Taken off during its week** (today Wed 6 Jan 2027 on the real fixture): 4–5 Jan still read the version, 6 Jan on
   read the main one; and a stored relief lesson that is only on the version shows as changed once the version no longer
   holds its date. (Task 3, `take_off_during_its_dates_ends_it_yesterday`; Task 5, `changed_after_take_off` and
   `absences_mark_changed_lessons`.)
4. **A student moved into a group that has no lessons on the version** follows onto the version and onto the main one;
   only the main one may refuse with "group X is not on the published timetable". (Task 8,
   `student_follows_onto_a_week_without_their_group`.)
5. **A new lesson whose teacher is away**: relief lists it on that date under its name, and a student of its class sees
   it. (Task 10, `a_new_lesson_is_a_lesson_everywhere`.)

## Words

Every new sentence, exactly. `{span}` is `span_text(first, last)`: `Mon 4 – Fri 8 Jan 2027`; one day `Mon 4 Jan 2027`;
across months or years `Mon 28 Dec 2026 – Fri 8 Jan 2027` (en dash with spaces). `{span-}` is the same without the year.

| Where | Sentence |
|---|---|
| refusal: name empty | `Give the timetable a name.` |
| refusal: name longer than 60 | `A name can be at most 60 characters.` |
| refusal: a date missing or not a date | `Pick a first and a last date.` |
| refusal: first after last | `The first date is after the last date.` |
| refusal: last before today | `The last date is before today.` |
| refusal: no main timetable | `Publish the main timetable first.` |
| refusal: overlap | `These dates overlap {name} ({span}).` |
| refusal: version's periods differ from the main | `The main timetable has other period times. A timetable for some dates keeps the main timetable's periods.` |
| refusal: main's periods differ from a live version | `{name} ({span}) was made with other period times. Take it off first, or publish it again with these periods.` |
| confirm: replaces | `This replaces {name} ({span}).` |
| confirm: first moved to today | `Days before today keep the timetable they had.` |
| step 9 note: the days its dates use (a timetable with more than 5 days only) | `{span} use these timetable days: {names joined ", "}.` |
| confirm: main publish while versions live | `These stay in place: {name} ({span})[, {name} ({span})…].` |
| warning: calendar gaps (one day) | `{span} is not in any term in the school calendar. Add the term in Relief settings, or that day is not a school day.` |
| warning: calendar gaps (more) | `{span}[, {span}…] are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days.` (each run of weekdays one `{span}`; a weekend inside a run does not break it) |
| warning: main, no term ahead | `The school calendar has no term after {span of the last term's end}. Add the next term in Relief settings, or no day after it is a school day.` |
| warning: main, no terms | `The school calendar has no terms. Add them in Relief settings, or no day is a school day.` |
| take off: before its first date | `{name} will be taken off. Its dates use the main timetable.` |
| take off: during its dates | `From today the main timetable is in use. Days before today keep {name}.` |
| take off: nothing to take off | `{name} has ended, so there is nothing to take off.` |
| History | `Published {name} for {span}` · `{name}: taken off` |
| main site: a version ahead or running, not shown | `{name} timetable · {span-} · See it` |
| main site: a version shown | `Main timetable back on {next weekday after its last date, as exams.days.nice} · See it` |
| main site: not today's timetable shown | `You are looking at {name} ({span-}). · Back to today's timetable` / `You are looking at the main timetable. · Back to today's timetable` |
| main site: unknown or ended `?t=` | 404 `That timetable is not published.` |
| step 8 banner | `This draft is for a temporary timetable: {name}` |
| step 8 refusal: decide on such a draft | `This draft is for a temporary timetable, so step 5 is not changed.` |
| new lesson: not a temporary draft | `A new lesson can only be added to a draft for a temporary timetable.` |
| new lesson: name | `Give the lesson a name.` / `A lesson name can be at most 60 characters.` |
| new lesson: classes | `Pick at least one class.` / `{x} is not a class of the setup.` |
| new lesson: teacher | `{x} is not on the staff list.` |
| new lesson: done (fix text) | `Added a new lesson, {name} for {classes}, on {when} ({n} period[s]) {in room|with no room}.` (`{when}` as `fixes.when` gives it, as the `add` text does; classes joined with ", ") |

## The two test fixtures

Each task says which one its tests use. Do not invent a third.

### The sample fixture (Tasks 1, 2, 3's `Timetables` tests, 5, 6): plain dicts, no folders

In `tests/test_temp_timetable.py`, on `exams.fake.sample_pub()` and `exams.fake.CAL` (Term 4 2026-09-07 to 2026-11-20,
starts Odd, holiday 2026-10-12; Mon 5 Oct and Mon 19 Oct are Odd Mon, `d=0`; Tue 20 Oct is Odd Tue, `d=1`):

```python
def main_pub():                       # the sample with a publish stamp
    p = F.sample_pub(); p["meta"]["published_at"] = "30 Sep 2026, 10:00"; return p

def week_pub():                       # orientation week: 3A's Mon English (id 0) and Mr Ivan Lee's Tue English (id 9)
    p = main_pub()                    # are gone; a new lesson "Orientation" for 3A and 3B, Mon periods 14-15, Ms Aisha Rahman, Hall
    m = p["model"]; m["lessons"] = [x for x in m["lessons"] if x["id"] not in (0, 9)]
    m["lessons"].append(dict(id=10, d=0, p=14, n=2, level="Sec 3", block="", classes=["3A", "3B"], subject="Orientation",
                             group="Entire Class", teachers=["Ms Aisha Rahman"], room="Hall", ext=False, rain=""))
    p["meta"]["published_at"] = "1 Oct 2026, 09:00"; p["views"] = {}; return p

def book(*versions):                  # versions: (first, last) or (first, last, name, id)
    return store.Timetables(main_pub(), [dict(id=v[3] if len(v) > 3 else "%012x" % i, name=v[2] if len(v) > 2 else "Orientation week",
                                              first=v[0], last=v[1], published_at="1 Oct 2026, 09:00", pub=week_pub())
                                         for i, v in enumerate(versions, 1)])
```

### The real fixture (Tasks 3's folder tests, 4, 7, 8, 9, 10): real publishes into the suite's scratch `DATA_DIR`

In a new suite `tests/test_temp_published.py` (made in Task 3), copying `tests/test_students.py`'s set-up: the setup is
`A.sample("primary")` put through `PUT /api/setup`; `LEVEL, CA, CB, DAYS, L1, SUBJ, SUBJ2, T1, T2, R1, R2`, `workbook`,
`setup_bytes`, `ROWS` and `PEOPLE` exactly as there. Then:

```python
ROWS_WEEK = [r for r in ROWS if r["id"] not in (1, 3)] + [     # no CA lesson in DAYS[0]'s slot, no GB1 lessons;
    dict(id=5, day=DAYS[0], p=L1, n=1, level=LEVEL, classes=[CA, CB], subject="Orientation", teachers=[T1], room=R1)]  # a new lesson there
CAL_REAL = dict(terms=[dict(name="Term 1", start="2027-01-04", end="2027-03-12", starts_as="Odd")], holidays=[])
TODAY = date(2026, 12, 15)                                       # patched into relief.lessons.today (and A.relief_lessons.today)
WEEK = dict(name="Orientation week", first="2027-01-04", last="2027-01-08")
def publish_main(rows=ROWS): ...   # store.publish(sp, tp, spec=spec, log=…) as test_students' publish()
def publish_week(rows=ROWS_WEEK, **temp): ...   # the same with temp=dict(WEEK, **temp), today=TODAY.isoformat()
```

The relief calendar is `CAL_REAL` (`store.write_json(RS.PATH, dict(calendar=CAL_REAL))`). The first date of the week maps
to `DAYS[0]` (check it with `relief.calendar.school_day` in the suite's first test and say so in your report; if the sample
is a two-week timetable, `starts_as` decides it).

---

### Task 1: Freeze what the app gives today

**Files:**
- Create: `tests/test_temp_timetable.py` (plain asserts; the env set-up lines and the `t` decorator of
  `tests/test_programme.py`: tests run at decoration, a final `print(f"{COUNT} temp timetable checks passed")`)
- Create: `tests/temp_snapshot.json`

**Interfaces:**
- Produces: `answers(pub) -> dict` in the test file: everything below, JSON-ready (tuples as lists, dates ISO), for
  Mon 5 – Fri 16 Oct 2026, with `store.published` patched to return `pub` (the `published(pub)` context manager of
  `tests/test_programme.py`) and `relief.lessons.today` patched to `date(2026, 10, 1)`:
  - `relief.lessons.on_date(pub, F.CAL, t, d)` for every teacher of `F.TEACHERS` on every school date (keys and periods;
    `ValueError` text for a non-school day such as 12 Oct);
  - `relief.lessons.teaching_periods(pub, F.CAL, t, date(2026, 10, 5))` and `(…, date(2026, 10, 12))` per teacher;
  - for `s = F.approved_exam(pub)`: `exams.days.day_view(pub, F.CAL, s, d)` and `exams.days.merged_view(pub, F.CAL, [s], d)`
    for 5 and 6 Oct; `exams.make.lesson_lists(pub, F.CAL, s)`; `exams.published.day(pub, F.CAL, [s], d, True)` for every
    school date; `exams.relief_links.Links(pub, F.CAL, [s])`'s `stopped(x)` for each lesson `x` of each teacher's
    `on_date` on 5 Oct and `busy(t, date(2026, 10, 5), 0, 26)` per teacher;
  - the JSON of `GET /api/day?date=2026-10-05` and `GET /api/today` through `A.app.test_client()` signed in as the
    committee (the sign-in of `tests/test_exams.py`), with the relief calendar set to `F.CAL` as `tests/test_exams.py`
    sets it (`store.write_json(RS.PATH, dict(calendar=F.CAL))`).
- `--write` writes `tests/temp_snapshot.json` from `answers(main_pub())`; without it the suite compares.

- [ ] **Step 1:** write `answers` and the test `today_is_frozen`: `assert answers(main_pub()) == json.load(SNAPSHOT)`.
- [ ] **Step 2:** run `.venv/bin/python tests/test_temp_timetable.py --write`, then without `--write`. Expected: the file
  is written; the second run prints `1 temp timetable checks passed`.
- [ ] **Step 3:** check the snapshot is not trivial: it holds at least one stopped lesson, one exam row on 5 Oct and the
  12 Oct holiday text. Commit `tests/test_temp_timetable.py tests/temp_snapshot.json` ("Freeze today's answers before
  temporary timetables").

### Task 2: The rules for dated timetables

**Files:**
- Create: `timetables.py` (pure: no clock, no files, no imports from `store`, `relief` or `exams`)
- Test: `tests/test_temp_timetable.py`

**Interfaces:**
- Produces (all dates ISO strings; `versions` are `dict(id, name, first, last)`):
  - `class Refused(ValueError)`: its `str()` is one sentence of **Words**.
  - `NAME_MAX = 60`
  - `span_text(first: str, last: str, year: bool = True) -> str`
  - `next_weekday(iso: str) -> str` (the next Mon–Fri after it)
  - `plan_publish(versions: list, has_main: bool, name: str, first: str, last: str, today: str) -> dict` returning
    `dict(name=<stripped>, first=<first, or today when earlier>, last, moved: bool, end: {id: <yesterday>},
    remove: [id], replaces: str)`, raising `Refused`. Checks in this order: name, dates, first ≤ last, last ≥ today,
    `has_main`, then overlap. Same name = equal after `strip().casefold()`. Versions of the same name that have not ended
    are replaced: not yet started (`first ≥ today`) → `remove`; running → `end` at the day before the new first date
    (so at yesterday when the new first is today), never later than its own last. `replaces` is
    `This replaces {name} ({span of that name's versions not ended, earliest first to latest last}).` or `""`. Overlap is
    checked against every other version that is not ended and not being replaced.
  - `plan_take_off(versions: list, name: str, today: str) -> dict` returning `dict(end={id: yesterday}, remove=[id],
    text=<the take-off sentence>)`, raising `Refused` with the "nothing to take off" sentence when every version of
    that name has ended (or none exists).
  - `same_periods(a: dict, b: dict) -> bool` on two models (the five fields of Global Constraints).
  - `calendar_gaps(cal: dict, first: str, last: str) -> list` (weekdays in `first..last` inside no term of
    `cal["terms"]`; holidays inside a term are not gaps)
  - `gaps_warning(gaps: list) -> str` (`""` for none)
  - `main_calendar_warning(cal: dict, today: str) -> str` (`""` when a term ends on or after today)
  - `days_sentence(first: str, last: str, names: list) -> str`: `""` when `names` is empty, else the days-used
    sentence of **Words** (the caller works out `names` with `relief.calendar.school_day`, one per school date, in order,
    without repeats).
  - `current(versions: list, today: str) -> list` — step 9's rows: one per name, `dict(name, first, last, ids, ended)`,
    `first`/`last` spanning all that name's versions, `ended` when all have ended; not ended first (by first date),
    then ended (latest first).

- [ ] **Step 1: tests** (each a `@t` function; today `"2026-10-01"` unless said):
  - `span_text_forms`: `span_text("2027-01-04","2027-01-08") == "Mon 4 – Fri 8 Jan 2027"`; one day
    `"Mon 4 Jan 2027"`; `("2026-12-28","2027-01-08") == "Mon 28 Dec 2026 – Fri 8 Jan 2027"`;
    `span_text("2027-01-04","2027-01-08", year=False) == "Mon 4 – Fri 8 Jan"`; `next_weekday("2027-01-08") == "2027-01-11"`.
  - `plan_refusals`: each refusal of **Words** with its exact text, in the order above (e.g. an empty name with bad
    dates gives the name sentence); a 61-character name refused, 60 allowed.
  - `plan_moves_a_past_first_date`: first `2026-09-28`, today `2026-10-01` → `first == "2026-10-01"`, `moved` True.
  - `plan_replaces_by_name`: versions `a` (5–9 Oct, "Orientation week") and today 7 Oct, new " orientation WEEK " 7–16 Oct
    → `end == {"a": "2026-10-06"}`, `remove == []`, `replaces == "This replaces Orientation week (Mon 5 – Fri 9 Oct 2026)."`;
    with today 1 Oct → `remove == ["a"]`, `end == {}`; with today 7 Oct and the new one 8–16 Oct → `end == {"a": "2026-10-07"}`
    (today stays on the old version).
  - `plan_overlap`: another name 12–16 Oct and new 14–20 Oct → `Refused("These dates overlap Sports week (Mon 12 – Fri 16 Oct 2026).")`;
    an ended version of another name never refuses.
  - `take_off_plans`: before its first date → `remove`, before-text; running (today inside) → `end` at yesterday,
    during-text; ended → `Refused` nothing-to-take-off.
  - `periods_compare`: `same_periods(m, copy)` True; a changed `times` entry, `NP` or day name → False.
  - `calendar_words`: `F.CAL` with 2026-11-23..27 → gaps are those five dates and `gaps_warning` is
    `"Mon 23 – Fri 27 Nov 2026 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days."`;
    12 Oct (a holiday in the term) is not a gap; `main_calendar_warning(F.CAL, "2026-11-23") ==
    "The school calendar has no term after Fri 20 Nov 2026. Add the next term in Relief settings, or no day after it is a school day."`;
    `""` on `"2026-11-20"`; the no-terms sentence for `dict(terms=[], holidays=[])`.
  - `current_rows`: two versions of one name (5–6 Oct ended at 6 Oct, 7–9 Oct) give one row 5–9 Oct; an ended name comes
    after the live ones.
- [ ] **Step 2:** run the suite; expected: fails on the missing module.
- [ ] **Step 3:** write `timetables.py`.
- [ ] **Step 4:** run; expected: all pass (`today_is_frozen` still passes).
- [ ] **Step 5:** commit ("The rules for timetables for some dates").

### Task 3: The store keeps temporary timetables

**Files:**
- Modify: `store.py` (`published`, `published_note`, `publish`, `swap_model`, `remake_files`; new `TEMP`, `Timetables`,
  `at`, `folder_of`, `take_off`, `timetable_list`)
- Test: `tests/test_temp_timetable.py` (sample fixture) and `tests/test_temp_published.py` (create it: the real fixture)

**Interfaces:**
- Consumes: Task 2's `plan_publish`, `plan_take_off`, `same_periods`, `current`, `Refused`.
- Produces:
  - `TEMP = os.path.join(DATA, "published_temp")`
  - `class Timetables(dict)`: `Timetables(main: dict, versions: list)` with versions `dict(id, name, first, last,
    published_at, pub)`; it holds the main dict's own keys (the same `views` dict object, so the page cache works as
    now). `.main -> dict`, `.versions -> list` (sorted by first), `.on(date) -> dict` (the version holding the date,
    inclusive, else `.main`; `date` a `datetime.date` or ISO string), `.live(today) -> list` of `(None, main)` then
    `(id, pub)` per version with `last >= today`, `.version(vid) -> dict | None` (the version dict, ended ones too).
  - `at(pub, date) -> dict | None`: `pub.on(date)` for a `Timetables`, anything else returned as it is.
  - `published() -> Timetables | None`: `None` when the main folder has no `meta.json`. One cached object while
    nothing changed (stamp: main `meta.json` mtime plus every version folder's name and `meta.json` mtime); each folder's
    pub dict cached on its own stamp (the main one in `_cache` as now).
  - `folder_of(vid: str | None) -> str` (`PUB` for `None`; `TEMP/<vid>` for 12 lowercase hex, else `ValueError`).
  - `publish(setup_xlsx, timetable_path, run_id=None, source=None, log=print, spec=None, extra=None, edit=None, temp=None,
    today=None) -> dict`: unchanged when `temp is None` except that it raises `timetables.Refused` (main sentence) when a
    live version fails `same_periods` with the new model. With `temp=dict(name, first, last)` (and `today` required):
    under `_publishing`, `plan_publish` on the stored versions, the new model checked against the main
    (`same_periods`, version sentence), built in `TEMP/<new 12 hex>.new` and renamed in under `_lock`, `meta.json` as a
    main publish plus `temp=dict(name, first, last)`; then each `end` written into that version's `meta["temp"]["last"]`
    and each `remove` folder deleted. Returns the model with `m["temp_id"]` set to the new id.
  - `take_off(name: str, today: str) -> dict`: `plan_take_off` applied the same way; returns the plan.
  - `published_note(key, value, vid=None)`, `swap_model(model, vid=None, **meta)`, `remake_files(vid=None)`: today's
    behaviour on `folder_of(vid)`; the `.new` / `.old` / `.files` working names derive from that folder; a version has its
    own `_turns`-like counters so a version publish never looks like a main publish to a main remake.
  - `timetable_list(today: str) -> list`: `dict(id=None, name="Main timetable", published_at)` then
    `timetables.current(...)` rows, each with `id` (its newest version's id), `published_at`, `version` (that version's
    `meta["version"]`, or `None`) and `take_off` (the `plan_take_off` sentence, `""` when ended).
- [ ] **Step 1: tests** (`no_version_same_answers` and `on_is_inclusive` in `tests/test_temp_timetable.py` on the sample
  fixture; the rest in the new `tests/test_temp_published.py` on the real fixture, dates 4–8 Jan 2027 in place of the
  October ones below, today `TODAY` unless said):
  - `no_version_same_answers`: `answers(store.Timetables(main_pub(), [])) == snapshot` and
    `answers(book(("2026-10-19", "2026-10-23"))) == snapshot`.
  - `on_is_inclusive`: `book(("2026-10-19","2026-10-23")).on("2026-10-19")` and `.on(date(2026,10,23))` are the week
    pub; `.on("2026-10-18")` and `.on("2026-10-24")` are `.main`; `store.at(F.sample_pub(), "2026-10-19")` is the dict
    given; `store.at(None, "2026-10-19") is None`.
  - `published_is_the_main_dict`: after a main publish, `store.published()["model"]` is the main model,
    `isinstance(store.published(), dict)`, two calls give the same object, and a version publish gives a new object
    whose `.on(first)` is the version.
  - `a_version_publish_leaves_the_main_folder_alone`: the bytes of every file under `PUB` are equal before and after
    a version publish, a replace and a take-off.
  - `take_off_during_its_dates_ends_it_yesterday`: `publish_week()`, `take_off("Orientation week", "2027-01-06")` →
    `.on("2027-01-05")` is the version, `.on("2027-01-06")` is the main; the folder is still there; taken off on
    `TODAY` (before its first date) the folder is gone.
  - `replace_keeps_days_gone`: `publish_week()`, then `publish_week(rows=ROWS)` with today 6 Jan 2027 → 4–5 Jan read the
    old version, 6–8 Jan the new one; `timetable_list` shows one row 4–8 Jan.
  - `refusals_from_the_store`: a version with other `times` → the version-periods sentence; a main publish with other
    `times` while a version lives → the main-periods sentence naming it; nothing written in either case.
  - `swap_and_note_per_folder`: `swap_model(m, vid=v, students_at="x")` changes only that folder; `published_note("k", 1,
    vid=v)` too.
- [ ] **Step 2:** run; expected: the new tests fail.
- [ ] **Step 3:** implement in `store.py`.
- [ ] **Step 4:** run this suite and every Python suite that touches the store (`test_students`, `test_routes`,
  `test_admin`, `test_codes_resets`, `test_renames`, `test_signin`, `test_exams`, `test_relief*`, `test_versions`);
  expected: all pass.
- [ ] **Step 5:** commit ("The store keeps timetables for some dates").

### Task 4: Publishing for dates

**Files:**
- Modify: `draft.py` (`publish`), `versions.py` (`KINDS`, `keep`, `_trim`), `app.py` (`draft_publish`; new routes),
  `tests/test_routes.py` (add the new route names only)
- Test: `tests/test_temp_published.py` (real fixture)

**Interfaces:**
- Consumes: Task 3's `store.publish(temp=, today=)`, `store.take_off`, `store.timetable_list`, `store.published_note`;
  Task 2's sentences.
- Produces:
  - `versions.KINDS` gains `"published"`; `keep(kind, by, name=None, protect=None, always=False) -> str | None`
    (`always=True` keeps a version even when one with the same identity exists); `_trim` never drops a `"published"`
    version.
  - `draft.publish(temp=None, by=None, today=None) -> dict`: as today, passing `temp`/`today` to `store.publish`; after
    it, `versions.keep("published", by, name=f"{name}, published {date}", always=True)` (name `"Main timetable"` for the
    main) and `store.published_note("version", vid, vid=<the timetable just published>)`; `students.catch_up(vid)`
    (Task 8 gives it the parameter; until then call it for the main only). Returns today's answer plus
    `timetable=dict(id, name, first, last)` (id `None` for the main).
  - `POST /api/draft/publish` body may carry `"for": {"name", "first", "last"}`; `timetables.Refused` → 409
    `{"error": <sentence>}`; renames applied once, `published_note("renamed", lines, vid=<just published>)`,
    `_relief_sync`; History line `Published {name} for {span}` for a version (the main keeps today's line).
  - `GET /api/timetables` (committee) → `{"timetables": store.timetable_list(today), "calendar":
    main_calendar_warning(cal, today)}`.
  - `GET /api/timetables/check?name=&first=&last=` (committee) → `{"error", "replaces", "moved", "gaps", "days",
    "periods", "stay"}` (`days`: `days_sentence` for the dates, worked out with `relief.calendar.school_day` on the main
    model, only when the main has more than 5 days *(my call, so the lead edits the right week of a two-week
    timetable)*): for a version, the `plan_publish` refusal or plan, `gaps_warning(calendar_gaps(...))`, and the period
    sentence for the current step 8 model against the main; with no `name`, the main case: `periods` against live
    versions and `stay` (the "These stay in place" sentence, `""` when none).
  - `POST /api/timetables/take-off` (committee) body `{"name"}` → `{"done": <take-off sentence>}` or 409 `{"error"}`;
    History `{name}: taken off` (no Put back: it comes back by publishing again); `_relief_sync` after.
  - The calendar is `relief_settings.load(pub)["calendar"]` (as `app._exam_cal`); today is `relief_lessons.today()`.
- [ ] **Step 1: tests** (in `tests/test_temp_published.py`, real fixture, through `A.app.test_client()` signed in as the
  committee, on a real draft uploaded from `setup_bytes(spec)` and `workbook(ROWS)` with the upload helpers of
  `tests/test_versions.py`):
  - `publish_for_dates_round_trip`: publish the main, then `for` `WEEK` → 200, `timetable.name == "Orientation week"`;
    `GET /api/timetables` lists both; a `"published"` version exists named `Orientation week, published …`; the History
    has `Published Orientation week for Mon 4 – Fri 8 Jan 2027`.
  - `publish_refusals_are_409`: no main → `Publish the main timetable first.`; overlap → its sentence; nothing written.
  - `check_says_before_publishing`: `replaces`, `moved`, a gap sentence for dates after 12 Mar 2027, `stay` for the
    main; `days` is `""` for a one-week sample and the sentence for a two-week one.
  - `take_off_route`: before its first date → `done` before-text, gone from the list, History line; a second take-off
    → 409 nothing-to-take-off.
  - `published_versions_are_never_trimmed`: twelve `"upload"` keeps after a `"published"` keep leave the published one.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement; add `api_timetables`, `api_timetables_check`, `api_timetables_take_off` (or the names you
  give them) to `tests/test_routes.py`'s list.
- [ ] **Step 4:** run this suite, `test_versions`, `test_routes`, `test_history_draft`, `test_renames`; expected: pass.
- [ ] **Step 5:** commit ("Publish a timetable for some dates").

### Task 5: Relief reads the timetable of each date

**Files:**
- Modify: `relief/lessons.py` (`on_date`), `relief/free.py` (`free_then`), `exams/relief_links.py` (`Links._read_day`)
- Test: `tests/test_temp_timetable.py`

**Interfaces:**
- Consumes: `store.at`.
- Produces: `on_date(pub, cal, teacher, date, periods=None)` starts with `pub = store.at(pub, date)`; `free_then(pub,
  settings, records, lesson, absent, links=None)` resolves on the lesson's date; `Links._read_day(iso, d)` reads
  `store.at(self.pub, iso)["model"]`. Nothing else in relief changes: `still_there`, `teaching_periods`, `week_so_far`,
  the bot, the outbox, reports, `fill` and `asking` all reach these three (see the readers map). If you find a relief
  path that reads `pub["model"]["lessons"]` for a date without passing one of these, resolve it there and say so in
  your report.
- [ ] **Step 1: tests** (`relief.lessons.today` patched to the test's today):
  - `relief_reads_the_temporary_week_ahead`: today 1 Oct, `T = book(("2026-10-19","2026-10-23"))`:
    `on_date(T, F.CAL, "Ms Aisha Rahman", date(2026,10,19))` has the `Orientation` lesson and not 3A's English; on 26 Oct
    (Even Mon) the main lessons; `Links(T, F.CAL, []).stopped(x)` for the Orientation lesson works without
    `IndexError`; a `free_then` call for a lesson on 19 Oct sees Ms Aisha Rahman busy at periods 14–15.
  - `teaching_periods_across_the_edge`: `book(("2026-10-22","2026-10-23"))` → `teaching_periods(T, F.CAL, t,
    date(2026,10,19))` equals the main's Mon–Wed sum plus the version's Thu–Fri sum, for every teacher.
  - `changed_after_take_off`: a stored lesson (`dict(date="2026-10-19", key=<Orientation key>)`) is `still_there` under
    `book(("2026-10-19","2026-10-23"))` and not under a book whose version ended 18 Oct.
  - `ended_versions_still_read_their_days`: a version 5–9 Oct with today 21 Oct still gives its lessons for 5 Oct.
  - `absences_mark_changed_lessons`: a relief record holding the Orientation lesson on 19 Oct (keys from `on_date` under
    `book(("2026-10-19","2026-10-23"))`): `relief.absences.matches_now(record, T, F.CAL)` marks it `changed` False under
    that book and True under a book whose version ended 18 Oct (today 1 Oct in both).
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** run this suite and every relief suite (`test_relief`, `test_relief_change`, `test_relief_requests`,
  `test_relief_team`, `test_relief_telegram`, `test_exams_relief`); expected: pass, snapshot unchanged.
- [ ] **Step 5:** commit ("Relief reads the timetable in use on each date").

### Task 6: Exams and events read the timetable of each date

**Files:**
- Modify: `exams/days.py` (`merged_view`, `day_view`), `exams/make.py` (`lesson_lists`, `published_at`),
  `exams/events.py` (`lesson_lists`), `exams/invigilate.py` (`candidates`, `assign`), `exams/schedules.py` (`listing`),
  `exams/review.py`, `app.py` (the `published_at` callers at about lines 630, 3336, 3905, 3930, 4021)
- Test: `tests/test_temp_timetable.py`

**Interfaces:**
- Produces:
  - `merged_view(pub, cal, scheds, date)` and `day_view(pub, cal, sched, date)` start with `pub = store.at(pub, date)`;
    `make.lesson_lists` and `events.lesson_lists` resolve per date inside their date loop (the row numbers they key
    index the dated model); `invigilate.candidates` uses `_taught(store.at(pub, date)["model"])`; `assign` passes
    `store.at(pub, sit["date"])["model"]` to `_lesson_teachers`.
  - `make.published_at(pub, sched=None) -> str | None`: with no `sched`, or a plain dict, or no version overlapping the
    schedule's `start`..`approval.last_date(sched)`: exactly today's answer. Otherwise the main stamp and each overlapping version's
    `published_at`, joined with `" | "`, versions in first-date order.
  - `schedules.listing(today, published_at=None, …)`: `published_at` may also be a callable `f(sched) -> str`; every
    caller that compares or stores a stamp for a schedule passes that schedule (`make.py:231` `made.published_at`,
    `app.py` programme `s["published_at"]`, `review.py:115`, the listing callers).
- [ ] **Step 1: tests**:
  - `an_exam_in_the_week_reads_it`: `s = F.approved_exam(...)` on 5–6 Oct and `T = book(("2026-10-05","2026-10-09"))`:
    `day_view(T, F.CAL, s, "2026-10-05")` and `make.lesson_lists(T, F.CAL, s)` name the version's lessons (no 3A English
    at period 0, the Orientation lesson where it overlaps the exam) and never raise `IndexError`;
    `invigilate.candidates` counts Ms Aisha Rahman as teaching at periods 14–15 on 5 Oct.
  - `stamp_per_schedule`: `make.published_at(main_pub(), s) == "30 Sep 2026, 10:00"`;
    `make.published_at(book(("2026-10-19","2026-10-23")), s)` is the same (no overlap);
    `make.published_at(book(("2026-10-05","2026-10-09")), s) == "30 Sep 2026, 10:00 | 1 Oct 2026, 09:00"`, so an
    approved exam made before that version shows as `retimed` in `listing`.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** run this suite, `test_exams`, `test_exams_relief`, `test_programme` (its one-block snapshot must still
  match); expected: pass. Then list every remaining read of a model's lessons in `relief/`, `exams/` and `app.py`
  (`grep -n '\["lessons"\]\|get("lessons")'`) and put each in your report with one line on why it has no date or
  already gets a dated model; resolve any that deal with a date.
- [ ] **Step 5:** commit ("Exams and events read the timetable in use on each date").

### Task 7: The main site shows the timetable of the day

**Files:**
- Modify: `app.py` (`timetable`, `me`, `_pdf` and its three routes, `files`, `api_day`, `api_today`,
  `api_timetable_my_periods`, `_my_teacher`), `ttgen/timetable_page.html` and its skill copy
- Test: `tests/test_temp_published.py` (real fixture)

**Interfaces:**
- Produces:
  - Every page and route here takes an optional `?t=` (`main`, or a version id). Without it: the timetable in use today
    (`store.at(pub, today)`). An unknown or ended `t`: 404 `That timetable is not published.`
  - `_timetable_lines(pub, shown: str | None, today: str) -> str`: the HTML of the lines of **Words** (each "See it" /
    "Back to today's timetable" a link to `/timetable?t=…` or `/timetable`); `""` when no version is live and `t` is
    not given. It is injected into the page after the top bar per request (like the staff `me` replace), so the cached
    page in each timetable's own `views` never holds a date-dependent line, and with no live version the HTML is
    byte-identical to today's.
  - PDF links, file links and `/api/day` calls from a page carry its `t` (the page learns it from `app_cfg["t"]`, absent
    for today's timetable so today's page data does not change).
  - `GET /api/day?date=&published_at=&t=`: the stamp check is against the page's own timetable (`t`); when the date's
    timetable is another one, 200 `{"other": {"id", "name"}, "href": "/timetable?t=<id>&on=<date>"}` and the page goes
    there; the page opens the date given in `on` on load. The page's own second stamp check (`ttgen/timetable_page.html`
    about line 714) must not refuse such an answer.
  - `/files/<what>?t=` serves from `store.folder_of(t)`.
- [ ] **Step 1: tests** (in `tests/test_temp_published.py`, real fixture, test client; the dates below become 4–8 Jan
  2027 with `Mon 11 Jan` for the back line and today `TODAY` (ahead) or 5 Jan 2027 (inside)):
  - `no_version_no_change`: with no version, `/timetable`, `/me` (a student) and `/api/day` answers are byte-equal to
    what they were before this task (record them in the test from a run on the parent commit, or compare with a
    `store.published` patched to the plain main dict).
  - `today_is_inside_the_week`: today 20 Oct, version 19–23 Oct → `/timetable` shows the version's lessons and the
    `Main timetable back on Mon 26 Oct · See it` line; `?t=main` shows the main and `You are looking at the main
    timetable. · Back to today's timetable`.
  - `ahead_line_and_see_it`: today 1 Oct → the main page with `Orientation week timetable · Mon 19 – Fri 23 Oct · See it`;
    `?t=<id>` the version.
  - `day_box_switches`: on the main page, `/api/day?date=2027-01-04&t=` gives `other` and the `href`; a stale
    `published_at` for the page's own timetable is still 409; `/api/day?date=2027-01-04&t=<id>` lists the Orientation
    lesson (through `exams.published.day` on the version).
  - `files_and_pdfs_follow_t`: `/files/db?t=<id>` sends the version's file; `/pdf/me?t=<id>` differs from the main's.
  - `ended_or_unknown_is_404`.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement; edit the template in both copies; cut out its last `<script>` and `node --check` it.
- [ ] **Step 4:** run this suite, `test_routes`, `test_topbar`, `test_rules` (`the_skill_copy_is_identical`),
  `test_exams` (`the_published_page_has_the_date_choice`), `test_look`, `node tests/timetable_page.test.js`; expected:
  pass.
- [ ] **Step 5:** browser check (scratch server, made-up school, made-up term covering the dates): the line, See it, the
  date box across the edge, a PDF, at desktop and phone width. Commit ("The main site shows the timetable in use").

### Task 8: Students and renamed teachers reach every timetable

**Files:**
- Modify: `students.py` (`why_not`, `_commit`, `_write`, `follow`, `update_all`, `catch_up`, the files thread), `store.py`
  (new `rename_teachers`), `app.py` (`_rename_pairs`, `draft_publish`'s renames)
- Test: `tests/test_temp_published.py` (real fixture; `rename_reaches_every_name` also on the sample model)

**Interfaces:**
- Produces:
  - `why_not(row, model, counts, strict=True)`: `strict=False` skips the group check (lines 31–33 today).
  - `follow`, `update_all`: under `store._publishing`, apply to the main (strict) and every live version (not strict),
    each through `store.swap_model(..., vid=)`; one History line as today. `catch_up(vid=None)` on that one timetable.
    The files thread remakes every stale folder (`store.remake_files(vid)`); `resume_files` checks every live folder.
    `status()` stays on the main.
  - `store.rename_teachers(model, pairs: list) -> dict`: a new model in which every old name of `pairs` (`dict(old,
    new)`) is the new one everywhere the model holds a teacher's name (lessons, teachers, `teacher_ix`, the setup's
    teachers and rules, class parents, and any other place `ttgen/export.py`'s `_model` puts one); the indexes rebuilt
    as `_model` builds them.
  - `draft_publish`: after a publish with rename pairs, every other live timetable still holding an old name gets
    `swap_model(store.rename_teachers(m, pairs), vid=…)` and a files remake. `_rename_pairs` compares the setup with the
    names on every live timetable.
- [ ] **Step 1: tests**:
  - `student_follows_onto_a_week_without_their_group` (real fixture): `S003` moved into `GB1` (no `GB1` lessons in
    `ROWS_WEEK`) follows onto the main and the version; on the main a group it lacks still refuses with today's
    sentence.
  - `student_change_reaches_live_not_ended`: an ended version's `model.pkl` bytes do not change.
  - `rename_reaches_every_name` (sample model): `json.dumps(store.rename_teachers(m, [dict(old="Mr Ivan Lee", new="Mr
    Ivan Lim")]), default=str)` has no `Mr Ivan Lee` and has `Mr Ivan Lim`; `teacher_ix` has the new key. The same on a
    real published model with `T2`.
  - `rename_at_a_publish_reaches_the_other`: publishing the main with a renamed teacher renames them on the live
    version too.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** run this suite, `test_students`, `test_renames`, `test_teachers`, `test_staff_passwords`; expected:
  pass.
- [ ] **Step 5:** commit ("Student changes and renames reach every timetable").

### Task 9: A step 8 draft for a temporary timetable

**Files:**
- Modify: `draft.py` (`info`/`_finish`, `decide`, new `set_purpose`), `fixes.py` (`judge`), `app.py` (new route)
- Test: `tests/test_temp_published.py` (real fixture; the draft upload helpers of `tests/test_versions.py`)

**Interfaces:**
- Produces:
  - The draft's `meta.json` key `purpose`: missing or `{"kind": "main"}`, or `{"kind": "temporary", "name": str}`. It
    travels with saved versions (they copy `meta.json`).
  - `draft.set_purpose(kind: str, name: str = "", by=None, from_main: bool = False) -> dict`: keeps a version of the
    current draft first (`versions.keep("open", by)`); with `from_main` loads the main timetable's own database
    (`PUB/<files["db"]>`) into step 8 through `draft.save(None, <that path>, "Main timetable", spec, …)`; then writes
    `purpose`. Name rules as `timetables.plan_publish`'s.
  - `POST /api/draft/purpose` (committee) body `{"kind", "name", "from_main"}`.
  - `info()` returns `purpose`; on a temporary draft every deployment warning (`kind == "deployment"`) has `ops = None`
    and `info = True` and does not count as open.
  - `decide()` on a temporary draft refuses `answer == "step5"` with the step 8 refusal sentence; nothing is applied
    to the setup.
  - `fixes.judge(…, temporary=False)`: with `temporary=True` the step 5 period-count check (lines ~700–703) is skipped;
    `draft.fix` / `fix_many` pass it from `purpose`.
- [ ] **Step 1: tests**:
  - `purpose_travels_with_versions`: set temporary, save a version, open another, open it back → `purpose` is back.
  - `from_main_starts_from_the_published`: after a main publish, `set_purpose("temporary", "Orientation week",
    from_main=True)` gives a draft whose lessons equal the main published lessons.
  - `no_step5_change_from_a_temporary_draft`: deleting a lesson gives a `dep:…:missing` warning with `ops None`,
    `info True`; `decide(key, "step5", …)` refuses with the sentence; the setup's version number is unchanged.
  - `deleting_on_a_temporary_draft_is_not_refused`: a delete that a main draft's period-count check refuses passes on
    a temporary draft.
  - `a_week_with_lessons_dropped_publishes`: a temporary draft with two lessons deleted has `critical == 0`, and
    `draft.publish(temp=WEEK, today=TODAY.isoformat())` succeeds (real fixture, a main published first).
  - `main_drafts_unchanged`: the same steps on a main draft give today's warnings, ops and refusals.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** run this suite, `test_fixes`, `test_board`, `test_versions`, `test_verify`, `test_history_draft`;
  expected: pass.
- [ ] **Step 5:** commit ("A step 8 draft can be for a temporary timetable").

### Task 10: New lessons on a temporary draft

**Files:**
- Modify: `fixes.py` (`KINDS`, `apply_one`, `apply`), `helper.py` (~line 64), `refit_plan.py` (~line 52), `draft.py`
  (`FIELDS`, `_whole`, `fix`)
- Test: `tests/test_temp_published.py` (real fixture)

**Interfaces:**
- Consumes: Task 9's `purpose`, `judge(temporary=)`.
- Produces:
  - fix kind `"new"`: `dict(kind="new", name: str, classes: [str], teachers: [str], room: str, d: int, p: int, n: int)`.
    `apply_one` builds `dict(id, d, p, n, level=<first class's level>, block="", classes, subject=name, group="Entire
    Class", teachers, room, ext=<as add>, rain="", new=True)`, pushing out as `add` does (only new lessons carry
    `new`); refusals from **Words** (classes from the
    setup's classes, teachers from the setup's teachers, `_room` and `_slot` as `add`). The fix text is the done
    sentence.
  - Every replay counter that advances on `"add"` (`fixes.apply`, `helper.py`, `refit_plan.py`) advances on `"new"`
    too, so ids never shift on replay.
  - `draft.fix` refuses `"new"` on a draft that is not temporary (the sentence); clashes judged as for `add`.
  - `ttgen/verify.py`'s "No teacher" check (about line 156, critical `noteacher`) skips a row with `new` true: the spec
    allows a new lesson with no teacher, and it must not block publishing. Edit the skill copy of `verify.py` too if
    the copies test covers it.
- [ ] **Step 1: tests**:
  - `new_lesson_round_trip`: on a temporary draft add "Orientation" for 3A and 3B; it is on the board, survives a reload
    and a version save/open, can be moved and deleted; ids of later fixes do not shift on replay.
  - `new_lesson_refusals`: each sentence; on a main draft the not-temporary sentence.
  - `a_new_lesson_without_a_teacher_publishes`: a new lesson with `teachers=[]` leaves `critical == 0`, publishes for
    `WEEK`, and relief lists nothing for it.
  - `a_new_lesson_is_a_lesson_everywhere`: publish that draft for `WEEK`; `relief.lessons.on_date` for its teacher on
    4 Jan 2027 lists it with subject `Orientation`; the student page of a 3A student for that timetable shows it; the files to
    download are made without error.
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** run this suite, `test_fixes`, `test_helper`, `test_refit`, `test_board`, `test_verify`, `test_rules`;
  expected: pass.
- [ ] **Step 5:** commit ("New lessons on a temporary draft").

### Task 11: The step 8 page

**Files:**
- Modify: `static/app.js` (`VIEWS.edit`, `draftHTML` row buttons, `bdTray`, `bdAct`)
- Create: `tests/temp_steps.test.js` (cut functions out of `static/app.js` by name, as `tests/rljudged.test.js` does)

**Interfaces:**
- Consumes: Task 9's `purpose` in `/api/draft`, `POST /api/draft/purpose`; Task 10's fix kind.
- Produces (pure helpers the test cuts out):
  - `purposeBannerHTML(purpose) -> string`: `""` for main; the banner sentence and a "Use it for the main timetable"
    button for a temporary draft; on a main draft a "Start a timetable for some dates" button opening a small form
    (name, and "Start from the main timetable" ticked when one is published).
  - `draftHTML`'s row draws no "Update step 5" button when `w.info`; those rows read as information.
  - `newLessonHTML(classes, levels, teachers, rooms, days, np) -> string`: the **Add a new lesson** form of the spec
    (Name; Classes with "All of Sec N" per level and "Whole school"; Teachers, any number, none allowed; Room, none
    allowed; When: day, period, length).
  - `newLessonFix(form) -> object`: the fix of Task 10 from the form's values (classes de-duplicated in setup order).
  - The tray shows "Add a new lesson" only on a temporary draft; it posts through `bdSend("/api/draft/fix", …)` and a
    refusal shows its sentence where the board shows refusals today.
- [ ] **Step 1: tests** (node): banner per purpose; `newLessonFix` for "All of Sec 3" gives `["3A","3B"]`, for
  "Whole school" every class, no teacher gives `[]`; `newLessonHTML` lists every room and has no group choice; a warning
  with `info: true` draws no `data-decide` button.
- [ ] **Step 2:** `node tests/temp_steps.test.js`; expected: fail.
- [ ] **Step 3:** implement; `node --check static/app.js`.
- [ ] **Step 4:** run it and every node suite; expected: pass.
- [ ] **Step 5:** browser check on a scratch server: start a timetable for some dates from the main one, delete a lesson
  (no Update step 5), add a new lesson by real clicks, see it on the board, undo it. Commit ("Step 8 for a temporary
  timetable").

### Task 12: The step 9 page

**Files:**
- Modify: `static/app.js` (`VIEWS.publish`, `publishHTML`, `publishDraft`)
- Test: `tests/temp_steps.test.js`

**Interfaces:**
- Consumes: Task 4's routes; Task 9's `purpose` (it picks the starting choice and name).
- Produces:
  - `publishChoiceHTML(purpose, check) -> string`: the two choices of the spec; "For some dates only" with name, from and
    to; under it the `check` answers (refusal in the error style and the Publish button disabled; `replaces`, `moved`,
    `gaps`, `days`, `periods`, `stay` as notes).
  - `publishedListHTML(rows, today) -> string`: the **Published** list of the spec: the main row; each live version with
    its span, published date, "Open on step 8" (when it has a `version`), "Downloads" (`/files/…?t=<id>`), "Take it
    off" (its confirm box shows the row's `take_off` sentence); "Ended (n)" folded.
  - `publishDraft` sends `for` when "For some dates only" is chosen; the confirm box text is today's plus `replaces`,
    `moved` and `stay`; "Take it off" posts `/api/timetables/take-off` after its confirm box.
  - The check is fetched again when name or dates change (debounced) and before publishing.
- [ ] **Step 1: tests** (node): choice HTML disables Publish on a refusal; list HTML for one main row, one live and one
  ended row (Ended folded, no Take it off on ended, no Open on step 8 without a version).
- [ ] **Step 2:** run; expected: fail.
- [ ] **Step 3:** implement; `node --check static/app.js`.
- [ ] **Step 4:** run every node suite; expected: pass.
- [ ] **Step 5:** browser check: publish the main, publish "Orientation week" for dates in the made-up term (a gap
  warning when outside it), see it listed, Open on step 8, Take it off before its first date. Commit ("Step 9 publishes
  for some dates").

---

## Finishing (the controller)

- Every suite on the final code: every `tests/test_*.py`, `smoke.py`, every `node tests/*.test.js`, `node --check` on every
  page script, and `--full` for `test_typed`, `test_helper`, `test_fixes`, `smoke` (if a `--full` run fails, run it on
  `origin/main` in a detached scratch worktree before blaming the branch).
- The school's newest timetable database, scratch copy, counts and hashes only: `temp_snapshot`-style answers on the
  real model equal with and without a `Timetables` wrapper; a made-up version (a copy of the main with five lessons deleted
  and one new lesson) for the first week of Term 1 2027: lessons per date read, relief keys that change, and timings of
  `on_date` over a term and of `/api/day` (no more than 10% or 50 ms slower than main, whichever is larger).
- A browser walk on a scratch server (made-up school, made-up 2027 Term 1): steps 8 and 9 end to end, the main site
  before, during and after the week (today patched by the server's env if the code offers one, else by dates chosen
  around the real today), a student and a teacher, relief for a date in the week, an approved event on those dates.
- Notes file `docs/superpowers/plans/2026-12-07-temp-timetable-notes.md`: rulings, known limits, what was not tried in
  a browser.
