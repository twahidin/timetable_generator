# Exam committee and Events committee Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the one "Exams and events" tick into an Exam committee tick (the exam pages) and an Events committee tick (special timetables), each with its own end date.

**Architecture:** `extras.exams` and the `exams` right keep their meaning for the exam pages. A second dated extra `extras.events` gives a new right `events`, and only the special timetable checks move to it. A stored record without an `events` key is read as `events` = its `exams` date, so nobody loses access on the deploy.

**Tech Stack:** Flask (`app.py`), plain Python modules (`accounts/`, `putback.py`, `specials/`), plain browser JavaScript (`static/`), plain-assert test scripts (`tests/test_*.py`, `tests/*.test.js`).

**Spec:** `docs/superpowers/specs/2026-12-16-exam-and-events-committees-design.md`

## Global Constraints

- Worktree `~/Developer/tt-generator/tt-committee-split`, branch `committee-split` (from main b1aa246). Nothing is pushed.
- The public repo names the school only as "CTSS"; tests use made-up people only.
- Labels, exactly: `Exam committee`, `Events committee`. In sentences: "the exam committee", "the Events committee" (special timetable pages keep the capital, as "the Exams and Events committee" had).
- No route's `@need(...)` changes. No exam page changes. The Timetable committee's rights do not change.
- Write in the app's style: one-line docstrings that say why, no new files unless a task names one.
- Every suite must pass at the end of every task:
  `O=$(mktemp); for f in tests/test_*.py; do .venv/bin/python $f > $O 2>&1 || { echo FAIL $f; tail -5 $O; }; done; for f in tests/*.test.js; do node $f > $O 2>&1 || { echo FAIL $f; tail -5 $O; }; done`
  (each file's output goes into a file, never through a pipe; no line starting FAIL means pass).
- **Fixture rule.** A stored record with an `exams` date and no `events` key is read as having both. A test person meant to be on the exam committee only must be written with `events=None` (for example `ELI` in `tests/test_topbar.py`). When an old test fails because such a person now also has `events`, fix the fixture, not the expected rights and not the code.
- The checks of the tick in `app.py` are all sorted here; there are no others. Exam (unchanged): `_bar_subs` (621), `_bar_waiting`'s exams count, `_exams_rights` (3550), `_exams_committee` and the exam settings reply (3739 to 3748), `_tiles`' exam line (520). Special timetable (move to `events`): `_bar_waiting`'s specials count (648), `_special_gate` (4406), `_special_ee` (4416), `_special_state` (4491).

## Review Focus

1. A record from before the split (no `events` key), Exam committee unticked by an admin: the person keeps Events committee with the old date.
2. A person with only Events committee opens `/exams` pages and APIs: refused as any teacher is; their Home tile is "My exam and event duties".
3. A person with only Exam committee: cannot approve a special timetable, does not see other teachers' special timetables, gets no "specials" waiting count.
4. A record from before the split whose date has passed: the daily tidy ends both ticks and writes a History line for each.
5. Put back of a History line from before the split, after Events committee was changed on its own: only Exam committee goes back, and it is not refused.
6. A teacher renamed (records joined): each of the two dates keeps the later one on its own.

---

### Task 1: The record and the rights

**Files:**
- Modify: `accounts/people.py` (`COMMITTEES`, `_defaults`, `_KNOWN_EXTRAS`, `_clean`, `sweep`, the rename join near line 290, `drop`)
- Modify: `accounts/renames.py` (`kept`)
- Modify: `accounts/rights.py` (`rights`, `sees_all`, `gives`)
- Modify: `app.py` only where `people.sweep`'s new answer is read (the daily tidy, near line 690) and `RIGHTS` (line 147, add `"events"`)
- Test: `tests/test_accounts.py`, `tests/test_renames.py`, `tests/test_history.py` (the tidy's lines)

**Interfaces — Produces:**
- `people.DATED = ("exams", "events")`: the extras that hold an ISO end date or `None`.
- `people.COMMITTEES = (("timetable", "Timetable committee"), ("relief", "Relief team"), ("exams", "Exam committee"), ("events", "Events committee"))`
- `_defaults()["extras"]` gains `"events": None`.
- `_clean(got)`: `events = _iso(ex["events"])` when the stored extras has the key `events`; otherwise `events = exams` (the record is from before the split).
- `people.sweep(data, today) -> [(name, field, until)]`: sets to `None` every dated extra whose date is before today and answers one tuple per tick ended. On a raw record with no `events` key and a passed `exams` date it writes `events: None` too and answers both tuples.
- Rename join: for each field of `DATED`, the later date wins, recorded as its own change `{name, field, was, now}`.
- `drop()` answer and `renames.kept()` include `events` ("Exam committee", "Events committee" in `kept`, in that order, where "Exams and events" was).
- `rights()`: `events` added while `extras.events >= today`; `exams` as now. `sees_all()`: true for either current date.
- `gives()`: the committee line becomes `"Exams: plans them and approves them."` (strong); with `exams` and not `committee`: `"Exams: plans exams and tests, until 3 Jan 2027."`; with `events`: `"Special timetables: changes every one and approves them, until 3 Jan 2027."` (dates in `_day` form).
- The daily tidy writes one History entry per tuple: `changes: [{name, field, was: until, now: None}]`, text `"Exam committee access ended (until 3 Jan 2027)"` or `"Events committee access ended (until …)"`.

- [ ] **Step 1: Write the failing tests** in `tests/test_accounts.py` (follow the file's own style and helpers):

```python
def a_record_from_before_the_split_has_both():
    r = P._clean({"extras": {"exams": "2027-01-03"}})
    assert r["extras"]["exams"] == "2027-01-03" and r["extras"]["events"] == "2027-01-03"
    r = P._clean({"extras": {"exams": "2027-01-03", "events": None}})          # split already: unticked stays unticked
    assert r["extras"]["events"] is None
    r = P._clean({"extras": {"exams": None, "events": "2027-02-01"}})
    assert r["extras"] == dict(timetable=False, relief=False, exams=None, events="2027-02-01", admin=False, options=False)

def each_tick_gives_its_own_right():
    day = datetime.date(2026, 12, 20)
    NONE = dict(timetable=False, relief=False, exams=None, events=None, admin=False, options=False)
    ex = lambda **x: {"group": "teacher", "extras": dict(NONE, **x)}
    assert "exams" in R.rights(ex(exams="2026-12-20"), "code", today=day) and "events" not in R.rights(ex(exams="2026-12-20"), "code", today=day)
    assert "events" in R.rights(ex(events="2026-12-20"), "code", today=day) and "exams" not in R.rights(ex(events="2026-12-20"), "code", today=day)
    assert "events" not in R.rights(ex(events="2026-12-19"), "code", today=day)
    assert R.sees_all(ex(events="2026-12-20"), today=day) and not R.sees_all(ex(events="2026-12-19"), today=day)
    texts = [g["text"] for g in R.gives(ex(exams="2027-01-03", events="2027-02-01"), [], today=day)]
    assert "Exams: plans exams and tests, until 3 Jan 2027." in texts
    assert "Special timetables: changes every one and approves them, until 1 Feb 2027." in texts

def the_sweep_ends_each_tick_on_its_own_day():
    d = {"people": {"A": {"extras": {"exams": "2026-12-01"}},                                   # before the split: both end
                    "B": {"extras": {"exams": "2026-12-01", "events": "2027-01-01"}},
                    "C": {"extras": {"exams": None, "events": "2026-12-01"}}}}
    got = P.sweep(d, datetime.date(2026, 12, 10))
    assert sorted(got) == [("A", "events", "2026-12-01"), ("A", "exams", "2026-12-01"), ("B", "exams", "2026-12-01"), ("C", "events", "2026-12-01")]
    assert d["people"]["A"]["extras"] == {"exams": None, "events": None} and d["people"]["B"]["extras"]["events"] == "2027-01-01"
```

Add to `tests/test_renames.py` a case where the old name holds `exams="2027-03-01", events=None` and the new name `exams="2027-01-01", events="2027-02-01"`: after the join the record has `exams="2027-03-01", events="2027-02-01"` and the changes list holds exactly one dated change, for `exams`. In `tests/test_history.py` (or wherever the tidy is tested: `grep -n "access ended" tests/*.py`) expect the two new texts.

- [ ] **Step 2: Run** `.venv/bin/python tests/test_accounts.py` — expected: fails on the new functions.
- [ ] **Step 3: Implement** the Interfaces above. Update every existing assertion in these test files that names "Exams and events" as a label or spells out an extras dict.
- [ ] **Step 4: Run every suite** (Global Constraints). Other files fail only where they spell out an extras dict or the old label (fix the assertion) or where an exam-only person lacks `events=None` (fix the fixture, by the Fixture rule).
- [ ] **Step 5: Commit** `feat: Exam committee and Events committee are two dated ticks on the record`

### Task 2: The admin routes, the History and Put back

**Files:**
- Modify: `app.py` (`EXTRA_LABELS`, `SIGNS_OUT`, `EXAMS_UNTIL`, `_until`, `_wanted`, `_change`, `_said`, `_what`, `_BULK_SAY`, `_bulk_lines`, `_bulk`, `_field_now`, the two `was = dict(...)` of a removal, `_group_label`, `_account_entry`, `_put_back_account`)
- Modify: `putback.py` (`PUTTABLE`, the passed-date check in `why_not`)
- Test: `tests/test_admin.py`, `tests/test_putback.py`

**Interfaces — Consumes:** `people.DATED`, `people.COMMITTEES` (Task 1).

**Produces (exact words):**
- `EXTRA_LABELS["exams"] = "Exam committee"`, `EXTRA_LABELS["events"] = "Events committee"`; `SIGNS_OUT` gains `"events"`.
- `UNTIL_NEEDED = {"exams": "Give the last day of the exam committee access.", "events": "Give the last day of the events committee access."}` replaces `EXAMS_UNTIL`; `_until(v, today, key)` raises `Refused(UNTIL_NEEDED[key])`.
- `/api/admin/person` body `extras: {events: "<iso>" | null}` works as `exams` does; a change is recorded with field `events`.
- `_said`: `"Exam committee until 3 Jan 2027"` / `"Exam committee taken away"`, the same for `Events committee`.
- Bulk, give (key in `DATED`, `until` needed): `"{names} join(s) the exam committee until {day}."`, `"{n} is on it already: their end date moves to {day}."`, `"{n} is on it already, until {day}: nothing changes for them."`; with "the Events committee" for `events`. Take: `"{names} leave(s) the exam committee."`, `"{} is not on the exam committee."`; the same for "the Events committee".
- `_group_label`: a dated committee shows only while its date is today or later (as `exams` now).
- `_account_entry` adds `split=True` to every entry it writes. The daily tidy's lines (written by `history.add_many`) get `"split": True` too.
- `_resettable` needs no change (it compares rights), but its docstring says "nor anyone with a current Exam committee or Events committee tick", and a test in `tests/test_codes_resets.py` or `tests/test_staff_passwords.py` (where the reset list is tested) shows a teacher with only a current `events` date is not in a head's reset list.
- `putback.PUTTABLE` gains `"events"`; the refusal reads `"Can't put back: the Exam committee date (3 Jan 2027) has passed."` / `"… the Events committee date …"`.
- `_put_back_account(unit, e)`: when `e` has no `split` mark and a person's changes hold `exams` and not `events`, `events` goes back to the same `was`, but only if that person's `events` now equals the entry's `now`; otherwise `events` is left alone and the put back goes on.

- [ ] **Step 1: Write the failing tests** in `tests/test_admin.py` (use the file's `change`, `post`, `rec`, `day` helpers; `EVENTS_DATE = "Give the last day of the events committee access."`, `EXAMS_DATE` reworded):

```python
def events_committee_is_its_own_tick():
    j, e = change(name=NUR, extras=dict(events=UNTIL))
    assert j["extras"]["events"] == UNTIL and j["extras"]["exams"] is None
    assert e["changes"] == [dict(name=NUR, field="events", was=None, now=UNTIL)] and e["split"] is True
    assert e["text"] == f"{NUR}: Events committee until {day(UNTIL)}"
    for bad in ("", YESTERDAY, True, "20271114"): refused(dict(name=NUR, extras=dict(events=bad)), EVENTS_DATE)   # the file's own refusal helper
    j, e = change(name=NUR, extras=dict(events=None))
    assert e["text"] == f"{NUR}: Events committee taken away"

def unticking_exam_on_an_old_record_keeps_events():          # Review Focus 1
    P.update(lambda d: d["people"].__setitem__(WEI, {"extras": {"exams": RAVI_UNTIL}}))
    j, e = change(name=WEI, extras=dict(exams=None))
    assert j["extras"]["exams"] is None and j["extras"]["events"] == RAVI_UNTIL
    assert P.load()["people"][WEI]["extras"]["events"] == RAVI_UNTIL          # written in the new shape
```

Bulk: copy the file's existing exams bulk test for `extra="events"` and expect `f"{RAVI}, {NUR}, {WEI} and {GRACE} join the Events committee until {day(UNTIL)}."`; reword the exams one to "join the exam committee until". The committees list assertion (line ~600) becomes the four of `people.COMMITTEES`.

In `tests/test_putback.py` (Review Focus 5), with the file's own way of writing a history entry and pressing Put back:

```python
def an_old_exams_line_puts_back_both_or_only_exams():
    # entry without "split": exams None -> D1. Record now exams=D1, events=D1: put back leaves both None.
    # same entry, record now exams=D1, events=D2 (changed on its own since): put back answers done, exams None, events still D2.
    # an entry with split=True and field exams: events is never touched.
```

- [ ] **Step 2: Run** both files — expected: fail.
- [ ] **Step 3: Implement.** Loops over `("timetable", "relief", "exams", "admin", "options")` gain `"events"`; where `exams` is special-cased as dated, test `key in people.DATED`.
- [ ] **Step 4: Run every suite.**
- [ ] **Step 5: Commit** `feat: the admin routes give, take and put back the two committees apart`

### Task 3: Special timetables ask for the events right

**Files:**
- Modify: `app.py`: `_special_gate` (`every = has("events")`), `_special_ee`, `_special_state` (`approver=has("events")`, `nobody_approves=not _events_committee(pub)`), `_bar_waiting` (the `specials` count needs `events`; the answer is `None` only with neither `committee` nor `events`, so the exam committee alone gets `None`), `_tiles` (the Special timetable tile's line is `Until <day>` for a current `extras.events`), the constants `ONLY_EE`, `READ_ONLY`, `WITH_COMMITTEE`, and docstrings that say "Exams and events right" about special timetables
- Modify: `specials/rules.py` (`LABELS["waiting"]` and the module docstring), `static/specials.js` (lines 92, 95, 348, 357)
- Modify: `README.md` (the "Exams and events." paragraph near line 140: the two ticks and what each gives)
- Test: `tests/test_specials_routes.py`, `tests/test_topbar.py`, `tests/specials_page.test.js`, `tests/test_specials_relief.py`

**Interfaces — Produces:**
- `_events_committee(pub) -> [[name, last day]]`, as `_exams_committee` for `extras.events`.
- Words: every "the Exams and Events committee" about special timetables becomes "the Events committee": `ONLY_EE = "Only the Events committee can approve, send back, withdraw or hand it over."`, `READ_ONLY = "Read-only: the Events committee approves special timetables."`, `WITH_COMMITTEE = "It is with the Events committee: ask them to send it back or delete it."`, `LABELS["waiting"] = "Waiting for the Events committee"`, `NOBODY_APPROVES = "Nobody can approve it yet: no one has Events committee ticked on the Admin page today. Ask an admin."`, "Changes waiting for the Events committee".
- Exam pages, `_exams_rights`, `_exams_committee`, `subs.exams` and the `exams` waiting count do not change.

- [ ] **Step 1: Write the failing tests.** In `tests/test_specials_routes.py`, wherever a person is given `exams` so as to approve or see every special timetable, give `events` instead, and add (Review Focus 2 and 3), in the file's style:

```python
def exam_committee_alone_does_not_run_special_timetables():
    # a teacher with extras.exams current and events None, signed in by password:
    #   GET /api/specials -> approver False, and another teacher's special timetable is not in the list
    #   POST /api/specials/<id>/approve -> 403, {"error": "Only the Events committee can approve, send back, withdraw or hand it over."}

def events_committee_alone_does_not_open_the_exam_pages():
    # a teacher with extras.events current and exams None, signed in by password:
    #   GET /api/specials -> approver True; approve of a waiting one -> 200
    #   the exam API the file already uses for a refused teacher (for example GET /api/exams/settings) -> the same refusal a plain teacher gets
```

In `tests/test_topbar.py`: add a person "teacher on events until tomorrow" (`events=TOMORROW`); expect rights `BASE | {"codes.look", "events", "history.own"}`, `waiting == {"specials": 0}`, the exams tab labelled "Exam duties" with `subs.exams == []`; "teacher on exams until tomorrow" now has `waiting is None`. The `CORA` waiting test sets `events=TOMORROW` in place of `exams`. Add the Home tile line: `Until <day>` on Special timetable for the events teacher.

- [ ] **Step 2: Run** the four files — expected: fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run every suite**, then `grep -rni "exams and events" app.py specials accounts static README.md` and decide each line: about special timetables or the tick, reword; `static/exams-settings.js:31` becomes "the Exam committee tick"; the History's place name "Exams and events", the relief load column, `static/exams.js` and the README's stage notes stay.
- [ ] **Step 5: Commit** `feat: special timetables are the Events committee's`

### Task 4: The Admin page

**Files:**
- Modify: `static/adminview.js` (`committees`, `committeeOk`), `static/admin.js` (state, the panel near line 398, the handlers near 710, the bulk menu near 224 to 252), `static/admin.html` (chip colour)
- Test: `tests/adminview.test.js`

**Interfaces — Consumes:** `/api/admin` people with `extras.events`; `committees` list of four from the server (Task 1); body `extras: {events}` and bulk `extra: "events", until` (Task 2).

**Produces:**
- `AdminView.committees(p)`: chips in the order timetable, relief, exams, events, admin, options; `{key: "exams", text: "Exam committee · to 31 Dec 2026"}`, `{key: "events", text: "Events committee · to 31 Dec 2026"}`; a passed day still shows.
- `AdminView.committeeOk(p, "events")` true when `extras.events` is set; `"none"` means none of timetable, relief, exams, events.
- Panel: two rows, each a tick and, when ticked, "until" and a date box (`data-pc="exams"` / `data-pc="events"`, date boxes `data-puntil="exams"` / `data-puntil="events"`, aria-labels "Last day of the exam committee access" / "Last day of the events committee access"). `S.examsOpen` becomes `S.dateOpen = {name, key}` so a tick just pressed shows its date box before anything is saved. Unticking saves `{extras: {<key>: null}}`; a whole date saves `{extras: {<key>: value}}` (keep `AdminView.wholeDay`).
- Bulk menu: the date box and "Pick the last day first." apply when the chosen extra is `exams` or `events`.
- `.ad .c.events{background:#fde4ec;color:#8a1c44}` beside `.c.exams`.

- [ ] **Step 1: Write the failing tests** in `tests/adminview.test.js`: add `events: null` to the `P` helper's defaults; `ALL` gets `events: "2026-12-31"` and its chips are the six in order with the two texts above; a person with only `events: "2026-01-05"` gives `[{ key: "events", text: "Events committee · to 5 Jan 2026" }]`, is shown by `committee: "events"`, not by `committee: "exams"` and not by `committee: "none"`.
- [ ] **Step 2: Run** `node tests/adminview.test.js` — expected: fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run every suite.**
- [ ] **Step 5: Browser check** on a scratch server with made-up people, opened as `http://committee-split.localhost:<port>` (never plain localhost): tick Events committee with a date for one teacher and Exam committee for another; the chips, the filter's two choices, Add to a committee with a date for several people; sign in as each (password) and see that the events teacher approves a waiting special timetable and has no Exam Timetable pages, and the exam teacher the reverse. Say what was and was not tried.
- [ ] **Step 6: Commit** `feat: the Admin page ticks Exam committee and Events committee apart`

### After the tasks

One fresh review of the whole branch against the spec and Review Focus, every suite once more (plus `--full` of `tests/smoke.py`), the names check on the branch's commits, then ask the lead about pushing and a pull request. The merge and the deploy each need the lead's own word.
