# Scheduled Hours Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a teacher's confirmed scheduled hours keep relief from being given to them when they are not in school.

**Architecture:** a pure module works out whether a teacher is in for a stretch of a date; the record is one JSON file under `DATA/relief`.
`settings.load(pub)` attaches the confirmed hours as `settings["in_hours"]`, so every caller of `free.free_then` (they all pass those settings) sees
them with no change of its own. A new blueprint serves the tab; the page is one new script on `/relief`.

**Tech Stack:** Python/Flask, plain JavaScript, the repo's plain-assert tests (Python run directly, JavaScript with `node`).

**Spec:** `docs/superpowers/specs/2026-12-23-scheduled-hours-design.md`

## Global Constraints

- Work in the worktree `tt-scheduled-hours`, branch `scheduled-hours`. Run Python with `../timetable_generator/.venv/bin/python`. Never push, open a PR, merge or deploy: each needs the lead's word.
- Made-up names only, in tests, examples and notes (public repo). The school is only ever "CTSS".
- Only **confirmed** hours count. No confirmed hours for the date's term: today's behaviour, unchanged.
- Relief only: nothing in `exams/invigilate.py` or `exams/events.py` changes.
- Times are kept and shown as "13:00". No reason is ever asked for.
- `relief/hours.py` is the send-out times. The new modules are `relief/inschool.py`, `relief/incsv.py`, `relief/inpdf.py`, `relief/inweb.py`.
- The server refuses by right itself, whatever the page shows. Every ask, send, confirm, send back, request to change, opening, fill-in, report and removal is one History line.
- Hours are locked once sent. What the HOD verified on paper is what Confirm confirms.
- A damaged record is never overwritten and never read as "nobody has hours".
- Files that people change while others read: write through `store.write_json`, change under the module's lock.

## Review Focus

- The team presses Confirm on hours a colleague has just filled in again or opened for changes: refused, and the page shows the new ones. (Task 5)
- An old Relief settings page, open since before this change, saves terms without their marks: the marks, and so the hours, survive. (Task 1)
- A CSV saved by Excel: semicolons, a byte-order mark, 13:30:00, 1:30 PM, blank rows at the end. (Task 3)
- A special timetable in use on the date, with other period times or no odd and even weeks: its own times, and the calendar's week. (Task 2, Task 4)
- Something typed and not sent when the page is left or the tab redraws: kept, and leaving asks first. (Task 8)

## Shapes used throughout

```python
slot  = dict(kind="school" | "out" | "in", start="07:30" | "", end="13:00" | "")   # start and end only for "in"; "" = start / end of school
hours = dict(two=False, week={"Mon": slot, ... "Fri": slot}, dates={"2027-02-16": slot})   # two=True: keys "Odd Mon" ... "Even Fri"
entry = dict(asked=dict(by, at), sent=dict(hours, by, at) | None, confirmed=dict(hours, by, at) | None, back=dict(note, by, at) | None,
             change=dict(note, by, at) | None, opened=dict(by, at) | None,
             kept=dict(by, at) | None)          # change: asked for; opened: the team let them; kept: the team did not
file  = {"people": {teacher name: {term id: entry}}}                                # DATA/relief/school_hours.json
settings["in_hours"] = dict(people={teacher name: {term id: hours}}, unread=False)   # confirmed only
```

---

### Task 1: a lasting mark for each term

**Files:** Modify `relief/settings.py` (`_check`, `save`), `static/relief-settings.js` only if a term's `id` does not survive its form. Test: `tests/test_relief.py`, `tests/relief_settings.test.js`

**Interfaces — Produces:** every saved term has `id` (8 hex characters, unique). `settings.ensure_term_ids(pub) -> None`: under `_LOCK`, writes ids into a saved file whose terms have none, changing nothing else.

- [ ] **Step 1: Failing tests**
  - `a_new_term_gets_a_mark`: save two terms without ids; both get different ids; saving `load()`'s answer again keeps them.
  - `a_mark_survives_a_rename_and_new_dates`: change the name and dates of a term sent with its id; the id is the same.
  - `an_old_page_does_not_lose_the_marks`: send the terms with no `id` key; one with the same start, or the same name and overlapping dates, as a saved term takes that term's id; each saved id is used once.
  - `a_made_up_mark_is_not_taken`: an id not in the saved file, or used twice in one save, is replaced by a new one.
  - `a_term_typed_in_again_is_new`: remove a term, save, add it again, save: another id.
  - `marks_are_added_to_an_old_file`: a file with no ids, `ensure_term_ids`, then every term has one and all else is byte-for-byte the same value; a second call writes nothing.
  - JS: the terms the page saves still carry the ids it was given; an added term has none.
- [ ] **Step 2:** Run `../timetable_generator/.venv/bin/python tests/test_relief.py` and `node tests/relief_settings.test.js`: FAIL on the new tests.
- [ ] **Step 3:** Implement. The marks are settled in `save`, under `_LOCK`, from the file as it is then, not in `_check`.
- [ ] **Step 4:** Both pass. **Step 5:** Commit `feat: each school term keeps a lasting mark`.

### Task 2: the rules of the hours

**Files:** Create `relief/inschool.py`; modify `relief/calendar.py`. Test: create `tests/test_relief_inschool.py`

**Interfaces — Produces:**
- `calendar.odd_even(cal, date) -> "Odd" | "Even" | None` (None outside every term), factored out of `school_day`, which uses it.
- `inschool.clean(hours, term, cal, days, two, keep=()) -> hours`: ValueError with one sentence. `days`: the published model's. `keep`: ISO dates already on record, allowed even when no longer school days.
- `inschool.slot_on(hours, cal, date) -> slot`: the different date, else the weekday.
- `inschool.of(settings, name, date) -> slot | None`: from `settings["in_hours"]`, by the id of `term_of(cal, date)`; None when there are no confirmed hours.
- `inschool.why_out(slot, start, end) -> str`: minutes after midnight; "" when in for all of it.
- `inschool.with_hours(settings, name, term_id, hours) -> settings`: a copy in which these count as confirmed.

- [ ] **Step 1: Failing tests** (`t` and the calendar as in `tests/test_relief_requests.py`)

```python
IN = lambda a="", b="": dict(kind="in", start=a, end=b)
M = lambda t: int(t[:2]) * 60 + int(t[3:])
def why(slot, a, b): return S.why_out(slot, M(a), M(b))

@t
def in_for_the_whole_relief():
    assert why(IN("", "13:00"), "12:00", "13:00") == ""
    assert why(IN("", "13:00"), "12:40", "13:20") == "Not in school then (in until 13:00)"
    assert why(IN("10:00", ""), "10:00", "10:30") == ""
    assert why(IN("10:00", ""), "09:30", "10:30") == "Not in school then (in from 10:00)"
    assert why(IN("10:00", "13:00"), "14:00", "14:30") == "Not in school then (in 10:00 to 13:00)"
    assert why(dict(kind="out", start="", end=""), "08:00", "08:30") == "Not in school that day"
    assert why(dict(kind="school", start="", end=""), "08:00", "20:00") == ""
```

  - `a_different_date_comes_first`: it replaces the weekday, "school" included.
  - `odd_and_even_weeks`: with `two`, "Odd Tue" and "Even Tue" differ over two weeks of a term that starts Odd and of one that starts Even; the week is the calendar's when the timetable's days are plain "Mon" to "Fri".
  - `hours_belong_to_their_term`: a date in the next term, or whose term has another id: `of` is None.
  - `what_clean_refuses`: a from not before its to ("On Mon, the from time must be before the to time."); a time not HH:MM; a date outside the term ("Tue 16 Feb is not in Term 1."); a date that is not a school day, unless in `keep`; a wrong shape (a list, None, an unknown kind); `two` on a one-week timetable. "in" with neither time becomes "school"; a missing weekday becomes "school".
- [ ] **Step 2:** Run the file: FAIL (no module). **Step 3:** Implement; no Flask, no file reading in these functions.
- [ ] **Step 4:** It passes, and so does `tests/test_relief.py` (the calendar). **Step 5:** Commit `feat: the rules of a teacher's scheduled hours`.

### Task 3: the record and the CSV

**Files:** Modify `relief/inschool.py`; create `relief/incsv.py`. Test: `tests/test_relief_inschool.py`

**Interfaces — Consumes:** Task 2. **Produces**, in `inschool` (all changes under its `_LOCK`; `at` stamps from `absences._now()`, made in the caller and passed in):
- `read() -> (people: dict, unread: bool)`: missing file `({}, False)`; not JSON or the wrong shape `({}, True)`.
- `confirmed() -> dict(people, unread)`: the `in_hours` shape.
- `ask(names, term_id, by, at) -> list[str]` (those newly asked), `send(name, term_id, hours, by, at)`, `fill_in(name, term_id, hours, by, at)` (the team's; leaves them waiting), `may_send(entry) -> bool`, `ask_change(name, term_id, note, by, at)`, `open_up(name, term_id, by, at)`, `keep(name, term_id, by, at)`, `confirm(name, term_id, sent_at, by, at)`, `send_back(name, term_id, sent_at, note, by, at)`, `remove(name, term_id)`. ValueError with a sentence on refusal.
- `incsv.form(hours) -> str`; `incsv.read(raw: bytes, two: bool, date_ok=None) -> hours`, raising `incsv.Unreadable` with `.rows = [(row number as Excel counts it, sentence)]`. `date_ok(iso) -> str`: why a date cannot be used, "" when it can (`inschool.date_why(iso, term, cal, days) -> str`, which `clean` uses too), so such a date is named by its row.

- [ ] **Step 1: Failing tests** for the record
  - `sent_hours_do_not_count_until_confirmed`: ask, send: `confirmed()` has nobody; confirm: it has them, and `sent` is None. Hours sent again, once opened, leave the first confirmed hours in force until confirmed.
  - `sent_hours_are_locked`: `may_send` is true only when nothing was ever sent, or they were sent back, or opened; else send is refused: "Your hours are with the relief team. Ask to change them first." A send clears `opened`, `change` and `back`.
  - `asking_to_change`: needs a note of 1 to 300 characters, only while locked; it changes nothing in force. `open_up` works with or without a request and clears `change`; opening hours still waiting takes them off waiting but keeps them in the form. `keep` clears `change` and leaves the lock.
  - `confirm_only_what_was_shown`: another fill-in between the look and the press: "These hours were changed while you were looking. Check them again." Nothing saved. The same for `send_back`.
  - `sent_back_with_a_note`: an empty note is refused ("Say what to change."), over 300 characters is refused; `sent` is None, `back` holds the note, the confirmed hours stay; the next send clears `back`.
  - `only_someone_asked`: send, fill_in and confirm refuse a name not asked for that term. Asking twice keeps the first record. Fill-in, locked or not, replaces `sent`, clears `back`, `change` and `opened`, and does not count until confirmed. Remove deletes the entry.
  - `a_damaged_file_is_left_alone`: `read()` says unread, every change refuses with "The scheduled hours could not be read. Tell the timetable committee.", and the file's bytes do not change.
- [ ] **Step 2: Failing tests** for the CSV
  - `the_form_reads_back`: `read(form(h))` equals `h`, with one week, with two, and with dates. The header is exactly `Day or date,In or not,From,To`, the file starts with a byte-order mark, and lines end `\r\n`.
  - `what_excel_does`: `16/2/2027` and `16/2/27` and `2027-02-16` are the same date; `13.00`, `13`, `13:00:00`, `1:00 PM`, `1.00` and `1` are 13:00; `1.3` is 13:30; `7.3` is 07:30; `6:45` stays 06:45. Semicolons, tabs, any case, spaces, and blank rows are read.
  - `each_bad_row_is_named`: a file with "Mun", "maybe", "25:00", Not in with a time, the same day twice, and `2/16/2027` raises six rows with their numbers; one bad row means nothing is returned. "Odd Mon" on a one-week form, and "Mon" on a two-week form, are bad rows.
  - `not_a_csv`: an .xlsx's bytes or an empty file: one row, number 1, "This is not the CSV form. Download the form and use that."
- [ ] **Step 3:** Run: FAIL. **Step 4:** Implement. An hour from 1 to 5 without PM is afternoon. **Step 5:** It passes. **Step 6:** Commit `feat: the scheduled hours record and its CSV form`.

### Task 4: relief follows the confirmed hours

**Files:** Modify `relief/settings.py` (`load`), `app.py` (`_relief_settings_reply`), `relief/free.py`, `relief/day.py`, `relief/fill.py` (`_run`), `relief/absences.py`, `relief/asking.py`, `relief/web.py`. Test: `tests/test_relief_inschool.py`, `tests/test_exams_relief.py`

**Interfaces — Consumes:** Tasks 2 and 3. **Produces:** `settings.load(pub)["in_hours"]`. `there_then(..., links=None, settings=None, pub=None)` and `as_now(records, x, links, settings=None, pub=None)`. `day.days` blocks of a new kind `"notin"`, title "Not in school". `hours_unread: bool` in the answers of `/api/relief/today`, `/api/relief/free` and the cover's `/free`.

- [ ] **Step 1: Failing tests** (the `world`, `settings` and `rec` helpers' pattern; the Science lesson is 10:30 to 11:30)
  - `someone_not_in_is_busy_with_why`: hours to 11:30: listed. To 11:00: not in any group, and in `busy` with "Not in school then (in until 11:00)". Not confirmed: `free_then`'s answer is equal to the answer without the key.
  - `the_same_answer_everywhere`: for that person `pick.shortlist` and `pick.app_order` leave them out; `cover.approve`, `cover.send_out`, `cover.change` and a planned choice refuse them.
  - `a_waiting_pick_is_made_again_and_an_approved_one_stays`: confirm hours, `fill.run()`: the waiting cover has another pick; the approved cover is unchanged and `/api/relief/today` gives it `stale` true.
  - `a_special_timetable_s_own_times`: a dated timetable whose periods end later than the main one's: the check goes by the dated one.
  - `the_strip_says_not_in`: `notin` covers exactly the periods not wholly inside the hours that no other block of that person covers; their own lesson outside the hours is still drawn as a lesson.
  - `a_co_teacher_not_in_is_not_there`: a new request, the form's lessons, a changed request's added lessons, the Telegram conversation and an exam backup each give `needed` for a shared lesson whose co-teacher's hours leave out any of it, and "{name} is there" when they are in for all of it. A request already saved is not changed.
  - `a_damaged_file_stops_the_app_s_own_picks`: `fill.run()` picks and drops nothing and returns `dict(picked=0, nobody=0)`; `hours_unread` is true; approving by hand still works.
  - `the_settings_answer_has_no_hours`: `/api/relief/settings` has no `in_hours`.
- [ ] **Step 2:** Run: FAIL. **Step 3:** Implement. The check in `free_then` comes after teaching, duty and absence, with `bounds(model)` of the dated model. `grep -rn "there_then\|as_now(" relief exams app.py` must show no caller left without `settings`.
- [ ] **Step 4:** Run `tests/test_relief_inschool.py`, `test_relief_requests.py`, `test_relief_team.py`, `test_relief_change.py`, `test_relief_telegram.py`, `test_exams_relief.py`, `test_specials_relief.py`: all pass. **Step 5:** Commit `feat: relief leaves out teachers who are not in`.

### Task 5: the routes

**Files:** Create `relief/inweb.py`; modify `app.py` (register it, `relief_me`), `tests/test_routes.py`. Test: create `tests/test_relief_inweb.py`

**Interfaces — Consumes:** Tasks 1 to 4. **Produces:** a blueprint with `init(has, me, need, note)`, as `relief/web.py`; every route `need("relief")`; names travel in the body, never the URL.

| Route | Body or query | Answer |
|---|---|---|
| GET `/api/relief/school-hours` | `?term=` (left out: the term now, else the next) | `terms=[{id, name, start, end}]` (not over), `term`, `two`, `mine` (entry + `lessons`, `idle`) or null, `unread`; the team also `list=[{name, entry, gone}]`, `people`, `fat` (names with the Flexi Adjunct role), `fat_role` |
| POST `…/ask` | `{term, names}` | the GET answer |
| POST `…/send` | `{term, name?, hours}` | the GET answer; no name, or your own: sent, refused while locked. The team for another: filled in, waits for Confirm |
| POST `…/ask-change` | `{term, note}` | the GET answer; your own only |
| POST `…/open`, `…/keep` | `{term, name}` | the GET answer; the team |
| POST `…/look` | `{term, name?, hours?}` | `lessons`; the team also `reliefs`, `shared`, `changes` |
| POST `…/confirm` | `{term, name, sent_at}` | the GET answer |
| POST `…/send-back` | `{term, name, sent_at, note}` | the GET answer |
| POST `…/remove` | `{term, name}` | the GET answer |
| POST `…/form.csv` | `{term, name?, hours}` | the file |
| POST `…/read-csv` | multipart `term`, `name?`, `file` (64 KB at most) | `{hours}`, or 400 `{error, rows: [{row, text}]}` |

`lessons`: sentences, one for each weekly lesson the hours leave out ("You teach 3B English on Wed, 11:00 to 12:00, when you are not in", with "Odd Wed" when it is one week's; "{name} teaches…, when they are not in" to the team). `idle`:
different dates now outside the term or not school days. `reliefs`: from today on, `{date, periods, time, classes, subject, absent, state}` of covers that book them and the hours leave out. `shared`: from today on, `{date, periods, classes, subject, absent, id}` of requests
where the app marked a lesson not needed because this teacher is there, and the hours leave it out. `changes`: `[{day, was, now}]` against the hours in force. `/api/relief/me` gains `hours_asked` (asked for a term not over) and, for the team, `hours_waiting` (waiting to be confirmed or asking to change).

- [ ] **Step 1: Failing tests**
  - `who_may`: every row of the spec's rights table, as a teacher asked, one not asked, a head who only plans, and the team; 401 signed out; a teacher sending another's name is 403; the list and `reliefs` never reach a teacher.
  - `ask_send_confirm_end_to_end`: then `/api/relief/free` leaves the teacher out for a lesson after their hours, and a History line exists for each step, naming who did it.
  - `changing_during_the_term`: confirmed; send is refused (400); ask-change; the free list still goes by the confirmed hours; open; send; still the confirmed ones; confirm; now the new ones.
  - `the_team_s_own_hours_wait_too`: a team member who sends their own hours has them waiting, and may confirm them.
  - `confirm_lists_what_it_rules_out`: one approved relief, one planned ahead and one "is there" request are listed, a past one and one inside the hours are not.
  - `no_term_yet`: no term now or to come: `terms` empty, ask refused with "Add the term in Relief settings first."
  - `gone_from_the_timetable`: a name on the list and not published: `gone` true, removable, not askable.
  - `csv_over_the_wire`: form, edit, read gives the edited hours and saves nothing; a bad file names its rows; a date outside the term is named by its row; one too large is refused.
  - `malformed_bodies_are_400`: a list, null, numbers for names, an unknown term.
- [ ] **Step 2:** Run: FAIL. **Step 3:** Implement. Call `settings.ensure_term_ids(pub)` before a term is chosen. After confirm, fill-in and remove, picks follow within a minute by the ticker: start no run here.
- [ ] **Step 4:** It passes, with `tests/test_routes.py`. **Step 5:** Commit `feat: the scheduled hours routes`.

### Task 6: the report for HODs

**Files:** Create `relief/inpdf.py`; modify `relief/inweb.py`, `tests/test_routes.py`. Test: `tests/test_relief_inweb.py`

**Interfaces — Consumes:** `inschool.read()`; Task 5's `lessons` and `changes`. **Produces:** `inpdf.report(school: str, term: dict, rows: list, made_at: str, out) -> None` with reportlab, as `accounts/slips.py` does; `rows=[dict(name, depts, role, sent_at, sent_by, hours, waiting, lessons, changes)]`.
POST `/api/relief/school-hours/report.pdf` `{term, names, dept?}`, the team only, named "scheduled hours {term} {dept or 'all'}.pdf". It holds the hours waiting; for a teacher with none waiting, the confirmed ones, marked "Confirmed". Nothing sent: refused, naming them.

- [ ] **Step 1: Failing tests** (the text read back from the PDF)
  - `a_department_starts_a_page`: two departments, two pages; a teacher in both is on both; `dept` gives its page alone; a teacher with none comes under "No department".
  - `it_says_what_was_sent`: the weekdays, both weeks, dates, lessons left out, changes from the hours in force, when they were sent, and "Verified by", "Signature" and "Date".
  - `it_is_what_confirm_confirms`: the report's hours, then confirm with the same `sent_at`: `confirmed()` holds exactly those.
  - `long_and_odd`: sixty different dates run on to the next page with the name repeated; a name with an accent or a "<" prints as it is.
  - `the_report_is_the_team_s`: a teacher and a head who only plans are 403; a History line names who made it, and for how many teachers.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** Pass; look at a two-department report as a picture. **Step 5:** Commit `feat: a report of scheduled hours for HODs to verify`.

### Task 7: Telegram

**Files:** Modify `relief/tell.py`, `relief/inweb.py`. Test: `tests/test_relief_telegram.py`

**Interfaces — Consumes:** `inschool.read()`, `tell.soon()`. **Produces:** `due(..., school_hours=None)`: `dict(people, terms)`; kinds `hoursask`, `hoursok`, `hoursback`, `hoursopen`, `hourskept`, keys `hours:{name}:{term id}:{kind}:{at}`; `"hours:"` added to `TOLD`; `inweb` calls `tell.soon()` after each change.

Texts, each with a button to `/relief#hours`: "The relief team asks for your scheduled hours for {term}. Until you send them and they are confirmed, school hours apply." ·
"Your scheduled hours for {term} are confirmed." · "The relief team sent your scheduled hours for {term} back: {note}" ·
"You can change your scheduled hours for {term} now. Send them when you are done." · "Your scheduled hours for {term} stay as they are. Speak to the relief team if you still need a change."

`keep` sets `kept`, cleared by the next request, opening or send: `hourskept` goes by its `at`.

- [ ] **Step 1: Failing tests:** each is queued once, for a linked teacher only, and only for what happened since the bot was connected; between `send_from` and `work_eve` on any day, a holiday included, and held outside it (`_covered_may`); a queued one is dropped when the entry was removed or its `at` changed; an unreadable record sends none and does not stop the other messages; every kind is in `CHECKS` and `GATES`; the team gets nothing.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** `tests/test_relief_telegram.py` passes. **Step 5:** Commit `feat: a teacher hears about their scheduled hours on Telegram`.

### Task 8: the teacher's tab

**Files:** Create `static/relief-hours.js`; modify `static/relief.html` (tab, pane, script, styles), `static/relief.js` (`TABS`). Test: create `tests/relief_hours.test.js`

**Interfaces — Consumes:** Task 5's answers; `Relief.tab`, `Relief.api`, `Relief.json`, `Relief.say`, `ReliefForm.esc`. **Produces:** `Relief.tab("hours", {init, shown, dirty})`, after Reliefs I'm covering, shown when `me.hours_asked || me.can_team`; `form(box, {hours, two, term, name})` in the same file, giving `{hours(), dirty()}`, which Task 9 uses.

- [ ] **Step 1: Failing tests:** the page as the spec sketches it, for one and two weeks; ticking "Odd and even weeks are different" copies the week to both, and unticking keeps the odd week after a question; times show only for "In" with times; a date added, changed and removed, and refused twice; Send posts exactly the `hours` shape; the states (not sent, waiting, confirmed by whom and when, sent back with the note, asked to change, opened); while locked the hours are shown without controls, with "Ask to change my hours" and its note; the lessons left out are named and Send still works; an upload fills the form, says "Check these, then press Send", and posts nothing to `send`; bad rows are listed and the form is as it was; a redraw keeps what is typed, `dirty()` is true until sent; a server refusal keeps everything; names and notes are escaped.
- [ ] **Step 2:** `node tests/relief_hours.test.js`: FAIL. **Step 3:** Implement. Every control has a label; the weekday rows stack at 375 px. **Step 4:** Pass, with `node tests/relief_plan.test.js`. **Step 5:** Commit `feat: teachers key in their scheduled hours`.

### Task 9: the team's list, and the notices

**Files:** Modify `static/relief-hours.js`, `static/relief-today.js`, `static/relief-plan.js`, `static/relief-day.js`, `static/relief.html`. Test: `tests/relief_hours.test.js`, `tests/relief_today.test.js`, `tests/relief_plan.test.js`

**Interfaces — Consumes:** Task 8's `form`; `look`, `confirm`, `send-back`, `ask`, `open`, `keep`, `report.pdf`, `remove`; `hours_unread`; the `notin` block.

- [ ] **Step 1: Failing tests**
  - The list: the term choice; "Asked 4 Jan, not filled in", "Waiting for you to confirm", "Confirmed 6 Jan", "Sent back 5 Jan", "Asks to change" with the note, "Open for changes since 3 Mar", and "Not on the timetable any more: ask again under the new name"; those waiting or asking come first; the number on the tab.
  - Ask a teacher: several names, "Every {fat_role}" ticks the role's people and is not drawn without a role; those asked already are not offered.
  - Confirm shows, before the press, the hours, `changes`, `lessons`, `reliefs` and `shared` (each with a link to its request), and posts the `sent_at` shown; a refusal reloads the list and says why. Send back needs a note. Remove asks first. Fill in for them opens the form and says it waits for Confirm. Confirm says "Has the HOD verified these hours?" beside its button. Let them change and Keep as they are are there when the spec's sketch has them.
  - The report: ticks, those waiting ticked first; All departments or one; the button is off with nobody ticked; a refusal is shown.
  - A team member who was asked sees their own form above the list.
  - `hours_unread` on Today and on the free list: "Scheduled hours could not be read, so the app is not choosing by itself. Check with the teacher before you choose one who leaves early." The words show on the tab too.
  - The free list's fold says "busy then (an exam duty, an event, a teacher-only period or not in school)", and names each with why.
  - The strip draws `notin` hatched, as "not in"; the opened day reads "Not in school".
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** The three files pass. **Step 5:** Commit `feat: the relief team asks for and confirms scheduled hours`.

### Task 10: everything together

- [ ] **Step 1:** Every quick suite in `README.md`'s list passes; add the new files to that list.
- [ ] **Step 2:** On a scratch server with the made-up school, at `http://hours.localhost:<port>`, with real clicks: ask, send, confirm, see the teacher under "Not free then" with why; upload a CSV saved by Excel or Numbers; send back; download the report; ask to change, open, send and confirm again; two weeks; a phone at 375 px. Change `.claude/launch.json` only for the run, then restore it byte for byte.
- [ ] **Step 3:** On the newest real timetable, counts only, in a scratch data folder: with no hours, every `free_then` answer equals main's; with hours for the Flexi Adjunct Teachers, nobody is listed outside them; the time a list takes.
- [ ] **Step 4:** Write `docs/superpowers/plans/2026-12-23-scheduled-hours-notes.md` (rulings, checks, limits, what was not tried). Search the branch for real names: none. Commit.
- [ ] **Step 5:** Whole-branch review by a fresh reviewer, one wave of fixes, the suites again.
