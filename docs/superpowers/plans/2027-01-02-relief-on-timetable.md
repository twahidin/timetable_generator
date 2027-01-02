# Reliefs on the Published Timetable Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Staff signed in by name see sent-out reliefs on the published timetable, and absent teachers not on Telegram get the "Covered" message by email.

**Architecture:** A new module, `relief/onpage.py`, turns absence records into small rows tied to lessons by their index in the shown timetable. `app.py` serves them for the page's week and inside `/api/day` for one date. The page draws them over the views it already builds; the kept page itself never holds a relief.

**Tech Stack:** Python/Flask, plain browser JS in `ttgen/timetable_page.html`, plain-assert test scripts.

**Spec:** `docs/superpowers/specs/2027-01-02-relief-on-timetable-design.md`

## Global Constraints

- Worktree `/Users/joetay/Developer/tt-generator/tt-relief-on-timetable`, branch `relief-on-timetable`. Commit on this branch only; never push, merge or switch branches.
- NEVER run `git stash`, `git stash pop`, `git reset` or `git checkout -- <file>`. Never use pkill/killall; stop only processes you started, by PID.
- Public repository: the school is only "CTSS"; made-up names, classes and codes only.
- Python is `../timetable_generator/.venv/bin/python`. Tests are scripts: `… tests/<name>.py`, `node tests/<name>.test.js`.
- `ttgen/` and `skill/school-timetable-generator/scripts/ttgen/` stay byte-identical: copy the page after every edit and check with `cmp`.
- In `timetable_page.html` use only `/* */` comments inside a line, and run `node --check` on its last `<script>` after every edit.
- Never sent to the page: the reason, remarks, work set, a pick, a request to change, a relief that has not reached its teacher.
- Nothing for a student, the shared student code or any shared code.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. A relief for one week of the fortnight must not appear on the same weekday of the other week, nor after its week is over (Task 1, Task 3).
2. The timetable was published again after the absence was written and the lesson moved: no wrong lesson is marked; the relief teacher still has the box (Task 1).
3. Reliefs cannot be read: the page says so and the timetable still draws (Task 2, Task 3).
4. A class box that stands for several groups, or a lesson with two teachers: the line says whom the relief is for (Task 3).
5. Teacher names holding `<`, `&` or quotes are escaped in the line, the box and the hover text (Task 3).

---

### Task 1: The rows (`relief/onpage.py`)

**Files:** Create `relief/onpage.py`, `tests/test_relief_onpage.py`.

**Interfaces:**
- Consumes: `absences.all_records/self_study`, `cover.covers/state/reached/stopped/room/own_room/with_whom`, `lessons._key`, `words.class_group/times`, `calendar.school_day`.
- Produces: `rows(pub, shown, settings, start, end, now, links=None) -> list[dict]`. `pub` is the book of timetables, `shown` the page's timetable, `start`/`end` are `datetime.date`. Each dict has exactly: `date` (ISO), `d` (day index), `p`, `n` (the cover's own), `start`, `end` ("HH:MM" or ""), `rows` (indexes into `shown["model"]["lessons"]`), `kind` ("relief" | "self"), `absent`, `relief` ("" for self), `lesson` (`words.class_group`), `room` (where the class goes), `combined` (`with_whom`, or ""). Sorted by `(date, p, absent)`.

Rules: skip cancelled records, dates outside start..end, dates that are no school day, and lessons `cover.stopped` by links. A needed lesson gives one row for each cover `cover.reached(...)`; a self-study lesson gives one `kind="self"` row with `room` = `own_room(x)`. `rows` holds every lesson of `shown` on that day whose `lessons._key(date, day, p, n, classes, subject, group)` equals the stored `key` and whose teachers include the absent teacher; `[]` when none match. One unreadable record raises: the caller decides.

- [ ] **Step 1: Write the failing tests**, reusing the school of `tests/test_relief_hubmine.py` by running its source up to its first test, as `tests/test_relief_mailrelief.py` does with `test_relief_mail.py`. `W = lambda a=MON12, b="2026-10-16": OP.rows(PUB, PUB, RS.load(PUB), date(a), date(b), NOW[0])`.

```python
def a_sent_out_relief_is_one_row():
    r = ask(); send(r, K2)
    i = next(i for i, x in enumerate(PUB["model"]["lessons"]) if EVE in x["teachers"] and x["d"] == DAYS.index(TUE) and x["p"] == 2)
    assert W() == [dict(date=TUE13, d=DAYS.index(TUE), p=2, n=2, start="09:00", end="10:00", rows=[i], kind="relief",
                        absent=EVE, relief=FAY, lesson="1C Science", room="R1", combined="")]
def nothing_before_it_reaches_them():      # a pick; then approved but not sent out; then sent out at 21:00: each W() == []; at 07:00 next day one row
def never_the_reason():                    # "private" not in json.dumps(W()).lower()
def only_its_own_week():                   # W("2026-10-05", "2026-10-09") == [] and W("2026-10-19", "2026-10-23") == []
def asked_to_change_still_shows():         # after CV.ask_change(r["id"], K2, "Busy", FAY): relief == FAY
def cancelled_or_stopped_is_left_out():    # as the same test of test_relief_hubmine.py does both
def a_split_lesson_has_a_row_a_part():     # CV.split(r["id"], K2, 3, TIM), one part sent: one row, n == 1, its own p and times
def self_study_is_said():                  # AB.set_self_study(r["id"], K2, TIM, team=True, pub=PUB): kind "self", relief "", room "R1"
def combined_names_the_room():             # CV.change(..., combine=True) to SAM (teaches 2A then), sent out: combined == CV.with_whom(c), room == CV.room(x, c)
def a_lesson_that_moved_marks_nothing():   # shown = a deep copy whose lesson has p 9: rows == [], the other fields as before
```

- [ ] **Step 2:** Run `tests/test_relief_onpage.py`. Expected: ImportError for `onpage`.
- [ ] **Step 3:** Write `rows`.
- [ ] **Step 4:** Run it again. Expected: all pass; `tests/test_relief_hubmine.py` still says 24 passed.
- [ ] **Step 5:** Commit `feat(relief): the reliefs of a week, tied to the timetable's lessons`.

### Task 2: Serving them (`app.py`)

**Files:** Modify `app.py` (`exams_day`, and a new route after `timetable_my_periods`). Test: `tests/test_relief_onpage.py`.

**Interfaces:**
- Consumes: `onpage.rows`.
- Produces:
  - `GET /api/timetable/reliefs?on=&published_at=` -> `{"published_at", "from", "to", "reliefs": [row]}` for Monday to Friday of the shown week (`_on_asked()` or `_default_day()`).
  - `/api/day` gains `"reliefs": [row]` for that date, or `"reliefs": null` when they could not be read. The key is absent for anyone not signed in by name.
  - `RELIEFS_UNREAD = "Reliefs could not be loaded, so they are not shown."`

Both `@need("timetable")`. `who()` is None: the new route answers 403 `{"error": "Sign in with your own code or password to see reliefs."}`. Another publish: 409 `REPUBLISHED`, as `/api/day`. No terms in the calendar: `reliefs: []`. Any exception: logged by its type name only, 503 `{"error": RELIEFS_UNREAD}`. Exams that cannot be read count as none (`relief_web._links_or_none`). Both answers go through `_no_store`.

- [ ] **Step 1: Write the failing tests**

```python
def a_teacher_signed_in_gets_the_week():        # as_(SAM): 200, one row, from "2026-10-12", to "2026-10-16", Cache-Control "private, no-store"
def a_weekend_gives_the_coming_week():          # NOW Sat 2026-10-10: from "2026-10-12"
def shared_codes_and_students_get_none():       # teacher, head, committee, student codes: 403 (or the gate's refusal) and "reliefs" not in /api/day's answer
def the_day_carries_its_reliefs():              # /api/day?date=2026-10-13 one row; ?date=2026-10-14 []
def unreadable_says_so():                       # onpage.rows patched to raise: 503 with RELIEFS_UNREAD; /api/day still 200 with reliefs None
def another_publish_is_refused():               # published_at=old: 409
def the_kept_page_holds_no_relief():            # after a relief is sent out, FAY's name occurs in as_(SAM).get("/timetable") as often as before it
```

- [ ] **Step 2:** Run. Expected: 404 on the new route.
- [ ] **Step 3:** Write the route and the addition to `exams_day`.
- [ ] **Step 4:** Run `test_relief_onpage.py`, `test_exams_relief.py`, `test_temp_timetable.py`, `test_day_changes.py`. Expected: all pass.
- [ ] **Step 5:** Commit `feat(timetable): reliefs served to staff signed in by name`.

### Task 3: Drawing them (`ttgen/timetable_page.html`)

**Files:** Modify `ttgen/timetable_page.html` and its copy under `skill/…/scripts/ttgen/`. Test: `tests/timetable_page.test.js`.

**Interfaces:**
- Consumes: the two answers of Task 2. Lesson objects' `x.i` and cells' `c.ix` are the indexes in a row's `rows`.
- Produces: `loadReliefs()`; `withReliefs(v)`, called in `show` after `dated(v)` has or has not run; `S.reliefs` (the week's rows).

Behaviour:
- Ask `withOn("/api/timetable/reliefs?published_at=…")` once at start and again in `dayChanged`, when `DATES` and `MODE` is not "student" or "personal". A 403 is silent; any other error shows its sentence with `onMsg`. An answer redraws the view in front, as the teacher-only periods do.
- On a picked date use `S.on.reliefs` (null: `onMsg` with "Reliefs could not be loaded, so they are not shown."), else `S.reliefs`. Nothing on a `noday` view or a student view.
- A cell holding any index of `rows` gets `c.rl`, an array of lines, drawn first inside the box and in the phone list as `<span class="rlf">` and put in the hover text:
  - `Relief: B · Mon 11 Jan`; on a picked date no ` · Mon 11 Jan`.
  - `Relief for A: B · …` when the cell's lessons have more than one teacher.
  - `Relief 9.00–9.30: B · …` when the cover is shorter than its cell; with both, `Relief for A 9.00–9.30: B · …`.
  - combined: `Relief: B, combined with 3B Physics, Lab 1 · …`
  - self-study: `Self-study, no teacher · …`
- A teacher view whose key is `relief` gains a box `{relief: true, ix: [], d, p, n}` placed by `edge(p, n)`, title `RELIEF · 2B Science`, lines: the room (combined: `joins your 3B Physics, Lab 1`), `for A`, and the date in the week view. No `data-id`. Class `rl`; it reads apart from a lesson, an exam and a teacher-only period in light and dark. Recompute `v.span` when the box falls outside it.
- `v.rows`, `v.stats` and `v.legend` do not change, so CSV and PDFs do not.
- `dayBusy` counts each `kind: "relief"` row of `S.on.reliefs` as busy for `relief`, over its `p`, `n`. The Find a time note on a date says "So do duties, events and reliefs on this date".
- `@media print`: `.rlf` and `.cell.rl` are not shown.

- [ ] **Step 1: Write the failing tests** with the file's `boot` and its made-up school. The relief: Mon 5 Oct, lesson index 0 (3A English, Ms Aisha Rahman), relief Mr Ben Ong.

Assert: the class 3A, teacher Aisha and room 3-01 views hold `Relief: Mr Ben Ong · Mon 5 Oct` once, on Odd Mon and not on Even Mon; Ben's view holds `RELIEF · 3A English`, `for Ms Aisha Rahman`; each line form above, word for word; picking the date drops the date words and uses only `S.on.reliefs`; Ben is not among the free teachers for periods 0 to 1 on that date; `S.current.rows` is equal with and without reliefs; student and personal modes never ask; 403 shows nothing and 503 shows its sentence with the grid still drawn; `reliefs: null` shows the sentence; a name `A <b>"&` is escaped in all three places; the print rule names `.rlf` and `.cell.rl`.

- [ ] **Step 2:** Run `node tests/timetable_page.test.js`. Expected: the new tests fail, the 45 old ones pass.
- [ ] **Step 3:** Write the page's part; copy it to the skill; `cmp`; `node --check`.
- [ ] **Step 4:** Run it again, and `daychange.test.js`, `specials_page.test.js`, `tests/test_sync.py`. Expected: all pass.
- [ ] **Step 5:** Commit `feat(timetable): reliefs on teacher, class and room timetables`.

### Task 4: The "Covered" email

**Files:** Modify `relief/mailrelief.py`, `static/relief-mail.js`. Test: `tests/test_relief_mailrelief.py`, `tests/relief_mail.test.js`.

**Interfaces:** Consumes `tell.due`'s item of kind "covered" (`covered_text` holds nothing that was typed). Produces `KINDS["covered"] = "Your lesson is covered"`.

- `_text`: for "covered" the body is the item's own text and the last line is `Open in the app: {base}/relief#mine` (no base: `Open in the app.`). The other kinds keep `#covering`.
- `_one`: a "covered" email given up after `GIVE_UP` tells the relief team nothing.
- The switch's label: `Email relief teachers who are not on Telegram, and absent teachers once their relief is acknowledged`.

- [ ] **Step 1: Write the failing tests**

```python
def acknowledged_the_absent_teacher_is_emailed_once():
    # EVE has hub="hub-eve", not on Telegram; SAM acknowledges; two ticks: one email to hub-eve,
    # subject "Your lesson is covered", text starting "✅ Covered · Tue 13 Oct", naming SAM, ending with /relief#mine and WHY_YOU; no WHY, no NOTE
def on_telegram_no_covered_email():         # bot(EVE): nothing to hub-eve
def not_acknowledged_none():                # sent out only: nothing to hub-eve
def not_after_six_in_the_evening():         # acknowledged 18:30: none; 06:45 next morning: one
def moved_and_acknowledged_anew_is_told_anew():   # UMA takes it and acknowledges: a second email, naming UMA
def one_given_up_tells_nobody():            # the hub fails past GIVE_UP: no message to the team
def off_none():                             # switch(False): none
```

- [ ] **Step 2:** Run. Expected: the new tests fail; the 31 old ones pass.
- [ ] **Step 3:** Make the three changes, and say so in the module's opening words.
- [ ] **Step 4:** Run both files and `test_relief_mail.py`, `test_relief_telegram.py`. Expected: all pass.
- [ ] **Step 5:** Commit `feat(relief emails): absent teachers not on Telegram are told who covers them`.

### Task 5: The whole of it

**Files:** Create `docs/superpowers/plans/2027-01-02-relief-on-timetable-notes.md`.

- [ ] **Step 1:** Run every file in `tests/` (Python and node), in parallel groups, judging each by its exit status. Expected: all pass. Run any failure on `origin/main` too before calling it this branch's.
- [ ] **Step 2:** On a scratch server with made-up data at `http://relief-page.localhost:<port>`, with real clicks: one relief, one combined, one self-study and one split lesson, as a teacher in no way involved; at full width and 375 px; light and dark; on a picked date; Who's free; print preview. Then the shared student code: no relief, and no call to the new route.
- [ ] **Step 3:** With the school's real timetable on that scratch server (counts only, data deleted afterwards): time `/api/timetable/reliefs` with 200 absences. Expected: under 1 second.
- [ ] **Step 4:** Write the notes: rulings, limits, what was not tried. Commit `docs: notes on reliefs on the timetable`.
