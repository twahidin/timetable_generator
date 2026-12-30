# Relief piece 1: SMC view and early assigning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** School leaders, HODs and SHs see Today's Relief Assignments, All Relief Requests and Planned Relief Assignments view only, and assign relief, finally, for lessons after today, with the AI holding back until 19:00 on the school day before.

**Architecture:** A new right `relief.view` opens only the reads behind the three tabs. Assigning reuses the existing `PUT /api/relief/absences/<id>/lessons/<key>/relief` (`relief.plan`), whose rules in `relief/absences.py` change: who may choose and when, and when the choice is final (`cover.chose`). The pages hide what a viewer may not do; the server refuses it regardless.

**Tech Stack:** Flask, plain JavaScript, JSON files, plain-assert Python tests, node tests with `tests/dom.js`.

**Spec:** `docs/superpowers/specs/2026-12-30-relief-eas-email-and-smc-view-design.md` (Piece 1). Pieces 2 to 4 have plans of their own.

## Global Constraints

- "Every existing write on them stays the relief team's, refused by the server, not merely hidden."
- "SMC and school leaders": group School leader, HOD or SH, the holders of `relief.plan`.
- "On the lesson's own day only the relief team assigns", except a request the head entered themselves (not an exam or event backup) and a choice already their own.
- "Nobody has the final word on their own cover": the absent person's own choice waits for the relief team, whoever entered the absence.
- "AI should not assign until 7 pm SG time before so that heads can start assigning first." 19:00 on the school day before the lesson; Fill now is the one exception.
- The AI never moves a head's choice; the relief team can still Change it. No extra message to the relief team.
- School time everywhere (`lessons.today()`, `absences._now()`). No real staff name in code, tests or docs. No real model call or Telegram send in a test.
- Python tests: `../timetable_generator/.venv/bin/python tests/<file>.py`. JavaScript tests: `node tests/<file>.test.js`.
- Work on branch `relief-smc-view`, cut from `relief-eas-design`, in this worktree. Do not push or deploy without the lead's word.

## Review Focus

1. The relief team approves someone while SMC's list is open: SMC's Choose is refused with `APPROVED_ALREADY` and the team's choice stands (Task 1).
2. SMC opens the list the evening before and presses Choose after midnight: refused with the day-of sentence, nothing saved (Task 1).
3. A relief teacher asks to change a relief SMC assigned: it goes to the relief team, and the assigner may still choose again before the lesson (Task 1).
4. SMC opens a direct link such as `/relief#today` or a request's day: the page opens view only, with no error and no dead button (Task 3).
5. A Monday lesson, or one after a holiday, waits for 19:00 on the last school day before it, and a request sent at 19:01 is picked at once (Task 5).
6. Assign is pressed twice, or saves after the page has moved on to another span: one save, and the list shown is the newest (Task 4).

---

### Task 1: Who may choose, and when it is final

**Files:**
- Modify: `relief/absences.py` (`_may_choose`, `may_choose_again`, `choose`), `relief/web.py` (`_planned`, `_lesson_out`, `_choose`)
- Test: `tests/test_relief_team.py`; adjust any test in `tests/test_relief_requests.py` and `tests/test_exams_relief.py` that pins the old rule

**Interfaces:**
- Produces: `absences.DAY_OF = "Only the relief team chooses on the day itself: ask them."`
- Produces: `absences._may_choose(r, x, by, team=False) -> bool`, `absences.may_choose_again(r, x, me, pub, team=False) -> bool`, `absences.choose(id, key, relief_name, by, pub, links=None, combine=False, team=False)`

The rule, in order:

1. The choice is already `by`'s own (`cover.planned_by(x) == by`): yes, whatever `how` is.
2. The cover is neither open nor waiting: no (`APPROVED_ALREADY`).
3. `team`, or `by` entered the request (`r["by"] == by` and not `r.get("exams")`): yes.
4. Otherwise only when the lesson's date is after `lessons.today()`; `choose` refuses it with `DAY_OF`.

A choice is final (`cover.chose`) when `by != r["teacher"]`; otherwise it is the waiting pick of today's code. `absences.new` is unchanged.

- [ ] **Step 1: Write the failing tests** in `tests/test_relief_team.py` (its `fresh`, `absent`, `at`, `st`, `raises`, `PUB`; K5 is Tue 13 Oct, `NOW` is Mon 12 Oct)

```python
@t
def a_heads_choice_on_an_early_request_is_final():
    fresh(); i = absent()["id"]                                   # Evelyn asks for herself, the day before
    AB.choose(i, K5, SAM, GRACE, PUB)
    x = AB._lesson(AB.load(i), K5)
    assert st(i, K5) == "approved" and CV.planned_by(x) == GRACE
    assert x["approved"]["by"] == x["sent_out"]["by"] == GRACE
    AB.choose(i, K5, MAYA, GRACE, PUB)                            # her own choice: she may choose again
    assert AB._lesson(AB.load(i), K5)["relief"] == MAYA
    raises(ValueError, lambda: AB.choose(i, K5, SAM, HEAD2, PUB), AB.APPROVED_ALREADY)
    AB.choose(i, K5, None, GRACE, PUB); assert st(i, K5) == "open"

@t
def the_relief_teams_approval_stands_against_a_head():
    fresh(); i = absent()["id"]
    CV.change(i, K5, SAM, TEAMER, PUB, ST)
    raises(ValueError, lambda: AB.choose(i, K5, MAYA, GRACE, PUB), AB.APPROVED_ALREADY)
    assert AB._lesson(AB.load(i), K5)["relief"] == SAM

@t
def on_the_day_only_the_team_and_the_one_who_entered_it_choose():
    fresh(); asked = absent(lessons=())["id"]
    with at("2026-10-13T00:05:00+08:00"):
        before = snap()
        raises(ValueError, lambda: AB.choose(asked, K5, SAM, GRACE, PUB), AB.DAY_OF)
        assert snap() == before
        AB.choose(asked, K5, SAM, TEAMER, PUB, team=True); assert st(asked, K5) == "approved"
    fresh(); mine = absent(by=GRACE)["id"]
    with at("2026-10-13T00:05:00+08:00"):
        raises(ValueError, lambda: AB.choose(mine, K5, SAM, HEAD2, PUB), AB.DAY_OF)
        AB.choose(mine, K5, SAM, GRACE, PUB); assert st(mine, K5) == "approved"

@t
def a_head_away_does_not_settle_their_own_cover():
    for by in (None, GRACE):                                      # asked by the absent person, and entered by another head
        fresh(); i = absent(by=by)["id"]
        AB.choose(i, K5, SAM, EVE, PUB)
        assert st(i, K5) == "waiting" and not AB._lesson(AB.load(i), K5).get("approved")
        AB.choose(i, K5, MAYA, GRACE, PUB); assert st(i, K5) == "approved"

@t
def a_request_to_change_an_assigned_relief_goes_to_the_team():
    fresh(); i = absent()["id"]; AB.choose(i, K5, SAM, GRACE, PUB)
    CV.ask_change(i, K5, "A meeting", SAM)
    assert st(i, K5) == "change"
    AB.choose(i, K5, MAYA, GRACE, PUB); assert (st(i, K5), AB._lesson(AB.load(i), K5)["relief"]) == ("approved", MAYA)
```

Put `HEAD2 = RUTH` beside `GRACE, TEAMER` (these functions take a name; the right is the route's to check). Also add, in the file's own style: an exam or event backup refuses the absent head's final choice and, on the day, any head (in `tests/test_exams_relief.py`, with its backup fixtures: the state is `waiting`, then `DAY_OF`); and a relief assigned this way two or more days ahead makes the same messages from `tell.due` as one on a planned absence, `:before` and `:morning` included (in `tests/test_relief_telegram.py`, beside the existing repeat tests).

- [ ] **Step 2: Run to see them fail:** `../timetable_generator/.venv/bin/python tests/test_relief_team.py`. Expected: AssertionError in `a_heads_choice_on_an_early_request_is_final` (state is `waiting`).
- [ ] **Step 3: Implement the rule** in `relief/absences.py`, and rewrite the docstrings of the three functions to say it. In `relief/web.py`: `_planned` drops its `how == "planned"` condition for approved covers; `_choose` passes `team=_has("relief.team")`, and so does `_lesson_out` to `may_choose_again`.
- [ ] **Step 4: Run** `tests/test_relief_team.py`, `test_relief_requests.py`, `test_relief_change.py`, `test_relief_combine.py`, `test_exams_relief.py`, `test_relief_telegram.py`. Expected: each prints its "… tests passed" line. A failing older test is changed only when it pins "a head's choice on a teacher's own request waits" or "another head chooses on the day"; say which in the commit message.
- [ ] **Step 5: Commit** `feat(relief): a head's choice on an early request is final, and the day itself is the relief team's`

---

### Task 2: The right to look, and its reads

**Files:**
- Modify: `accounts/rights.py` (`rights`, `gives`), `relief/web.py` (`whats_in`, `seen`, `today`, `ahead`), `app.py` (`relief_me`)
- Test: `tests/test_accounts.py`, `tests/test_relief_team.py`, `tests/test_relief_requests.py`, `tests/test_routes.py` if its map names the right

**Interfaces:**
- Consumes: `absences.may_choose_again(..., team=False)`
- Produces: right `relief.view` (leader, hod, sh, and the Relief team extra)
- Produces: `web.VIEW_ONLY = "Only management and the relief team can open this."`, `web.VIEW = ("relief.view", VIEW_ONLY)`
- Produces: `/api/relief/me` gains `can_view: bool`
- Produces: each row of `/api/relief/ahead` gains `assign: "choose" | "change" | None` and `own: bool` (the viewer is the absent person, so a choice waits for the relief team)
- Produces: for a caller without `relief.team`, `/api/relief/today` answers `telegram: false`, `whatsapp: ""`, and `told: null` on every row

`assign` is None unless the row is `open`, `waiting`, or the caller's own approved choice (acknowledged and change included), the lesson is not split and still stands on the timetable (`absences.matches_now`: not changed), and `may_choose_again` says yes; "change" when it is the caller's own approved choice, else "choose". It is None for everyone on the relief team: they use Open this day.

- [ ] **Step 1: Write the failing tests**
  - `test_accounts.py`: `relief.view` is in the rights of leader, hod, sh and an executive with the Relief team extra; not of a teacher, nor of someone with the timetable tick alone. `gives()` for a head reads "Relief: plans cover, as management, and sees every request and arrangement."
  - `test_relief_team.py`, `a_head_looks_and_changes_nothing`: signed in as GRACE, `GET /today?date=2026-10-13`, `/ahead`, `/absences` answer 200 and `POST /absences/seen` answers 200; then every entry of `TEAM_ROUTES` except the `GET /today` one is still `403 TEAM_ONLY` with `snap()` unchanged. As SAM the four reads are `403 VIEW_ONLY`.
  - `today_for_a_viewer_leaves_out_the_teams_tools`: `telegram is False`, `whatsapp == ""`, every `told is None`, and `rows` otherwise equal the relief team's.
  - `ahead_says_what_a_head_may_assign`: with Evelyn's own request for the 13th on the 12th, GRACE's rows for K2 and K5 have `assign == "choose"`, `own is False`; after `AB.choose(i, K5, SAM, GRACE, PUB)` K5 is `"change"` for GRACE and None for HEAD2 (Ruth, given group `hod` in the accounts for this test); a split lesson, a self-study one and one the relief team approved are None; TEAMER's are all None.
  - `each_viewer_has_their_own_new_marks`: GRACE posting `/absences/seen` leaves TEAMER's `new` as it was.
  - Replace `ahead_is_the_relief_teams` and the GRACE lines of `approve_routes_need_the_team` and `test_relief_requests.py:833-835` with the new answers.
- [ ] **Step 2: Run the three files; expected:** the new tests fail with 403 or a missing key.
- [ ] **Step 3: Implement.** The four reads use `_gate(*VIEW)`; nothing else changes its gate.
- [ ] **Step 4: Run** the three files, `tests/test_routes.py` and `tests/test_admin.py`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(relief): management sees today, every request and what is planned`

---

### Task 3: Today and All Relief Requests, view only

**Files:**
- Modify: `static/relief.js` (`TABS`), `static/relief-today.js`, `static/relief-inbox.js`
- Test: `tests/relief_home.test.js`, `tests/relief_today.test.js`, `tests/relief_inbox.test.js`

**Interfaces:**
- Consumes: `R.me.can_view`, `R.me.can_team`
- Produces: tabs `today`, `inbox`, `ahead` open with `me.can_view || me.can_team`; `load` and `summary` stay `me.can_team`

For a viewer (`!R.me.can_team`):
- Today: no row buttons, Approve all, Send out all, Fill now, Remind all or WhatsApp button; only the day controls, Refresh and "show today". "Waiting for you" reads "Waiting for the relief team" in the count and on the row. The hours lines that tell the reader to act (Fill now, Approve, Send out) are not shown.
- All Relief Requests: the Edit column is empty, `showRequest` opens the view without an Edit, and a click on a request still opens its day.

- [ ] **Step 1: Write the failing tests**
  - `relief_home`: `{can_view: true, can_plan: true, can_team: false}` shows `#tab-today`, `#tab-inbox`, `#tab-ahead`, `#tab-plan` and hides `#tab-load`, `#tab-summary`; a teacher sees none of these; opening at `#today` as a viewer lands on today, as a teacher on `mine`.
  - `relief_today`: with an open, a waiting, an approved-unsent, a held and a change row, a viewer's pane has no `data-td` outside `["day", "reload"]` (and "show today"'s own), the text has "Waiting for the relief team" and not "Waiting for you"; the relief team's page is as before.
  - `relief_inbox`: a viewer's pane has no `[data-in="edit"]`; clicking a row calls `showDay` with its date; `/absences/seen` is still posted.
- [ ] **Step 2: Run the three; expected:** the new tests fail.
- [ ] **Step 3: Implement**, with one `const team = () => !!(R.me && R.me.can_team)` in each file, and correct the header comments that say "for the relief team".
- [ ] **Step 4: Run** the three and `relief_telegram`, `relief_combine`, `relief_change`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(relief): today and every request, view only for management`

---

### Task 4: Assign on Planned Relief Assignments

**Files:**
- Modify: `static/relief-ahead.js`; `static/relief.html` only if the row needs a style
- Test: `tests/relief_ahead.test.js`

**Interfaces:**
- Consumes: row `assign`, `own`; `R.freeList`, `R.combineList`, `R.freeTyped`, `R.freeEscape` (`static/relief-plan.js`); `GET /api/relief/free?absent=&key=`, `GET /api/relief/combine?absent=&key=`; `PUT /api/relief/absences/<id>/lessons/<key>/relief` with `{relief: name | null, combine: true?}`

What a head sees on a row with `assign`:
- `choose`: **Assign** and **Combine**. `change`: **Change**, **Combine** and **Take off**.
- The list opens under the row, one at a time, as on Today. After a save the row's line says "{name} is assigned. They are told at the usual time." or, when `own`, "{name} is suggested. The relief team approves it, since this is your own absence."; after Take off, "Taken off. The relief team will assign."
- A refusal shows the server's sentence, and the list is read again.
- "waiting for you" reads "waiting for the relief team". The team still sees the tab as it is now.
- A row the AI has picked shows the pick as now, with Assign beside it.

- [ ] **Step 1: Write the failing tests** (extend `open(...)` so its stand-in `Relief` has `me`, `freeList`, `combineList` and an `api` that records method and body)
  - a head's row with `assign: "choose"` has Assign, one with null has no button, and a team member's page has no Assign anywhere;
  - Assign asks `/api/relief/free?absent=…&key=…`, both encoded, and Choose sends `PUT …/lessons/<encoded key>/relief` with `{relief: SAM}`; from Combine with `{relief: SAM, combine: true}`; Take off with `{relief: null}`;
  - pressing Choose twice before the answer sends one PUT;
  - a 400 shows its sentence and reads `/api/relief/ahead` again;
  - changing to This term while a save is on its way ends with the newest list shown;
  - the `own` row's line is the "suggested" one.
- [ ] **Step 2: Run** `node tests/relief_ahead.test.js`; expected: the new tests fail.
- [ ] **Step 3: Implement.** Hold one open list, `{id, key, combine, loading, data, err, busy, find}`; drop an answer whose list has been closed or replaced, as `load` does with `seq`.
- [ ] **Step 4: Run** it with `relief_plan` and `relief_today`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(relief): management assigns relief ahead on Planned Relief Assignments`

---

### Task 5: The AI waits until 19:00

**Files:**
- Modify: `relief/settings.py` (`defaults`, `TIMES`), `static/relief-settings.js`, `relief/fill.py` (`run`, `_run`, `soon`, `_queued`, `tick`), `relief/web.py` (`fill_now`, `_row`), `static/relief-today.js`, `static/relief-ahead.js`
- Test: `tests/test_relief.py` (settings), `tests/test_relief_team.py`, `tests/relief_settings.test.js`, `tests/relief_today.test.js`, `tests/relief_ahead.test.js`

**Interfaces:**
- Produces: setting `times.pick_from`, default `"19:00"`, label "The AI starts picking at". A new key: the old `fill_at` still in saved files is never read.
- Produces: `fill.picks_from(settings, pub, date, today) -> datetime`, which is `due_at(calendar, days, date, times["pick_from"], today=today)`
- Produces: `fill.run(ids=None, date=None, call=None, now=None, early=True)`, `fill.soon(ids=None, date=None, force=False, early=False)`; `tick` runs with `early=False`; only `fill_now` passes `early=True` to `soon`. `early` is part of the key by which two asked-for runs are one.
- Produces: an `open` row, or a `change` row with no new pick, of `/today` and `/ahead` gains `ai_from: ISO | None`: when the AI may first pick, None once that has come

With `early=False`, `_run` leaves out of its picks every cover whose `picks_from` is later than now. Dropping picks and reliefs that no longer hold (its part 1) is not delayed.

- [ ] **Step 1: Write the failing tests** (Evelyn's K5 is Tue 13 Oct; `first` stands in for the model)
  - `the_ai_waits_for_the_evening_before`: `FL.tick(now="2026-10-12T18:59:00+08:00")` leaves K5 `open`; at `19:00:00` it is `waiting`.
  - `a_monday_lesson_waits_for_friday_evening`: a lesson on Mon 19 Oct is open at Fri 16 Oct 18:59 and picked at 19:00; with that Friday a holiday, at Thu 15 Oct 19:00.
  - `after_the_time_or_on_the_day_it_picks_at_once`: `FL.ON = True`, a request sent Mon 12 Oct 19:01 for the 13th, and one sent on the 13th for the 13th, are `waiting` after `POST /absences`; one sent at 10:00 for the 13th is `open`, and `CALLS == []`.
  - `a_head_who_chose_first_is_left_alone`: chosen by GRACE at 10:00, the 19:00 tick makes no call and the relief is hers.
  - `a_request_to_change_waits_too`, and `fill_now_does_not_wait`.
  - `a_relief_whose_teacher_is_away_still_ends_at_once`: back to open at 10:00, picked again at 19:00.
  - `ai_from` is `"2026-10-12T19:00:00+08:00"` on the open rows at 10:00 and None at 19:00.
  - settings: `pick_from` defaults to `"19:00"`, is saved, refuses "7pm" with the existing sentence, and a saved `fill_at` of "15:00" changes nothing.
  - pages: an open row reads "The AI picks from Mon 12 Oct, 19:00", in place of "Not picked yet.", on both tabs.
- [ ] **Step 2: Run them; expected:** K5 is `waiting` at 18:59.
- [ ] **Step 3: Implement.** Check the Telegram texts to the relief team for a lesson still open because the AI is waiting (`tell`'s `needed` and `ask`): they must not say that nobody is free; add a test if one does.
- [ ] **Step 4: Run** `test_relief.py`, `test_relief_team.py`, `test_relief_requests.py`, `test_relief_change.py`, `test_exams_relief.py`, `test_relief_telegram.py`, and the three node files. Older tests that pin "picked at once" for a later date move their clock past 19:00.
- [ ] **Step 5: Commit** `feat(relief): the AI picks from 19:00 on the school day before, so heads go first`

---

### Task 6: Words, the whole suite, and a look in the browser

**Files:**
- Modify: `README.md` (the relief tabs and who opens them), `relief/web.py` module docstring (rights, and that a head's choice on an early request is final), `docs/DEPLOY.md` ("The AI picks as soon as" and its table rows, the new time) and the README's same sentence
- Create: `docs/superpowers/plans/2026-12-30-relief-smc-view-and-early-assign-notes.md` (test runs, tests changed and why, anything decided on the way)

- [ ] **Step 1:** Update the words. The two earlier specs (20 and 27 November) each get one line saying the new spec replaces that decision.
- [ ] **Step 2:** Run every `tests/test_*.py` and `tests/*.test.js`, and the same on `origin/main` for any that fails. Expected: no failure that `origin/main` does not have. Record both in the notes.
- [ ] **Step 3:** With the lead's word to start a local copy, on made-up data: as a head, open the three tabs, assign, change, take off, combine; as the relief team, see "Planned by" and Change it; at phone width, check the list under a row.
- [ ] **Step 4: Commit** `docs: relief piece 1, words and notes`
