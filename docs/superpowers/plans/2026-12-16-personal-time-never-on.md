# Personal Time "Never on" days Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The committee ticks days Personal Time must never fall on (HBL day = Even Fri); the step 6 button never chooses them and moves hours already there.

**Architecture:** The ticks are the setup's top-level key `personal_off` (a list of day names as the timetable writes them), changed with the existing `["top", key, value]` operation inside the Personal Time save's one tagged batch. `personal.py` treats a ticked day as not possible and as a reason an hour must move. The page shows tick boxes on the Personal Time card and panel and carries the key across a workbook upload.

**Tech Stack:** Flask `app.py`, root `personal.py`, `static/app.js`, `static/staffperiods.js`, plain-assert tests (`tests/test_*.py`, `tests/*.test.js`). Python: `~/Developer/tt-generator/timetable_generator/.venv/bin/python`.

**Spec:** `docs/superpowers/specs/2026-12-16-personal-time-never-on-design.md`. The button itself: `docs/superpowers/specs/2026-12-15-personal-time-button-design.md` and `docs/superpowers/plans/2026-12-15-personal-time-button-notes.md`.

## Global Constraints

- `ttgen/` and `skill/` are not touched (`tests/test_rules.py` keeps them equal); no workbook column, no skill version.
- The key is exactly `personal_off`. Its value is a list of day names in the timetable's day order, or the key is absent (never an empty list saved: an empty choice removes the key with `["top", "personal_off", None]`).
- The new reason text is exactly `a day Personal Time is not given`.
- The renamed choice reads exactly `Only the teachers whose hour must move`.
- A save stays ONE `store.apply_changes` batch tagged `personal: <sentence>`.
- The public repo may hold only "CTSS" as the school's name and no real person's name. Tests use made-up names.
- Never run `git stash`, `git stash pop`, `git checkout -- <file>`, `pkill`, `killall`. Commit on branch `personal-never-on` only; do not push.
- A scratch server is opened as `http://<name>.localhost:<port>`, never plain localhost.

## Review Focus

- A tick sent to `choose` but not yet saved: the proposal and the save must both use the ticks in the request, and the save must write them.
- Mode `clash` with a new tick: an hour on the newly ticked day moves, an hour elsewhere does not.
- A day name the timetable does not have (`"Sat"`, `"Even Fri"` in a one-week school, a non-string): ignored, never an error, dropped at the next save.
- Every day ticked: every teacher is in `none`, rows stay, no error.
- A workbook opened on the site: `personal_off` is the same after as before; a progress file's own value wins.

---

### Task 1: The rule reads the ticks

**Files:**
- Modify: `personal.py`
- Test: `tests/test_personal.py`

**Interfaces:**
- Produces:
  - `OFF_KEY = "personal_off"`, `WHY_OFF = "a day Personal Time is not given"` (appended last to `_WHY`).
  - `off_days(spec, days, off=None) -> list[str]`: `off` when it is given, else `spec.get(OFF_KEY)`; kept only if a list; only strings equal to a name in `days`; each once; in `days` order.
  - `clashes(spec, lessons, days, off=None)`, `choose(spec, lessons, days, mode, off=None)`: `off=None` means the saved ticks.
  - `choose(...)` result gains `off` (the list used) and `off_changed` (bool: differs from `off_days(spec, days)`).
  - `ops(spec, proposal)` ends with `["top", OFF_KEY, proposal["off"] or None]` when `proposal.get("off_changed")`.

- [ ] **Step 1: Write the failing tests** in `tests/test_personal.py`, on the file's existing two-week sample helpers:
  - `test_off_days_filters`: `off_days` with `["Even Fri", "Sat", 3, "Even Fri"]` gives `["Even Fri"]`; with `"Even Fri"` (not a list) gives `[]`; order follows `days`.
  - `test_ticked_day_never_chosen`: afresh with `off=["Even Fri"]`: no pick has day `Fri` with week `Both` or `Even`; `stats["with_hour"]` equals the count without ticks.
  - `test_friday_only_teacher_gets_odd_friday`: a teacher free only on Fridays, `off=["Even Fri"]`: one pick, week `Odd`, day `Fri`.
  - `test_hour_on_ticked_day_is_a_clash`: a saved row on `Both Fri`; `clashes(..., off=["Even Fri"])` lists it with `why == WHY_OFF`; mode `clash` moves that row only and leaves a `Both Mon` row out of `picks`.
  - `test_lesson_reason_wins`: a row on a lesson on a ticked day gives `why == "lesson"`.
  - `test_all_days_ticked`: every teacher in `none`, `picks == []`, no exception.
  - `test_ops_write_the_ticks`: spec without the key, `off=["Even Fri"]`: `ops` ends with `["top", "personal_off", ["Even Fri"]]`; spec with the key and `off=[]`: ends with `["top", "personal_off", None]`; unchanged ticks: no `top` op.
  - `test_saved_ticks_are_the_default`: `spec["personal_off"] = ["Even Fri"]`, no `off` argument: same picks as passing it; `off_changed` is False.
- [ ] **Step 2: Run** `python tests/test_personal.py`. Expected: the new tests fail (unexpected keyword `off` / missing name).
- [ ] **Step 3: Implement.** `_ctx(spec, lessons, days, off=None)` holds `off = set(off_days(...))`; in `choose`, `free[n][d][p]` is False when `d` is in it; `why()` adds `WHY_OFF` when any cell's day is in it; `clashes`, `choose`, `together` pass `off` through (`together` needs none).
- [ ] **Step 4: Run** `python tests/test_personal.py`. Expected: all pass (25 old + 8 new).
- [ ] **Step 5: Commit** `feat: Personal Time never falls on a ticked day (the rule)`.

### Task 2: The routes carry and save the ticks

**Files:**
- Modify: `app.py` (the `# ---- Personal Time` block)
- Test: `tests/test_personal_routes.py`

**Interfaces:**
- Consumes: Task 1's `off_days`, `choose(..., off)`, `clashes(..., off)`, `ops`.
- Produces:
  - `GET /api/personal-time` adds `days` (the timetable's day names; with no timetable the keys of the first level of `day_structure`, else `[]`) and `off` (`personal.off_days(spec, days)`).
  - `POST /api/personal-time/choose` and `/save` take an optional body `off`. Absent or `None` = the saved ticks. Anything that is not a list of strings: 400 `Choose the days as they are named on the timetable.` The choose reply carries `off` and `off_changed`.
  - Sentences: hours changed and ticks changed → the old sentence + `; never on Even Fri` (days joined with `, `) or `; any day again` when the ticks were emptied. Only the ticks changed → `Personal Time is never on Even Fri` or `Personal Time may fall on any day again`. Mode `remove` ignores `off`.

- [ ] **Step 1: Write the failing tests:**
  - `test_get_gives_days_and_off`: after saving a tick, GET has `off == ["Even Fri"]` and `days` of 10 names; clashes list the Friday rows with the new reason.
  - `test_choose_with_ticks_not_saved`: choose with `off` returns `off_changed` True, and the setup on disk still has no `personal_off`.
  - `test_save_writes_ticks_in_one_change`: save with mode `clash`, `off=["Even Fri"]`: the setup has the key, the Friday rows moved, History has ONE new entry whose tag sentence ends `; never on Even Fri`.
  - `test_save_ticks_only`: no row on a ticked day: reply sentence `Personal Time is never on Even Fri`, one History entry, rows unchanged.
  - `test_untick`: save with `off=[]` removes the key; sentence `Personal Time may fall on any day again`.
  - `test_bad_off`: `off="Even Fri"` and `off=[1]` answer 400 on both routes; `off=["Sat"]` is accepted and nothing is written (`Nothing to change.`).
  - `test_put_back_restores_ticks`: Put back of the save removes the key and the moved rows return.
  - `test_remove_keeps_ticks`: mode `remove` leaves `personal_off` as it was.
- [ ] **Step 2: Run** `python tests/test_personal_routes.py`. Expected: new tests fail.
- [ ] **Step 3: Implement** in the three routes; the save recomputes with the body's `off` under the same stamp check as now.
- [ ] **Step 4: Run** `python tests/test_personal_routes.py` and `python tests/test_routes.py`. Expected: pass.
- [ ] **Step 5: Commit** `feat: Personal Time routes take and save the Never on days`.

### Task 3: The page

**Files:**
- Modify: `static/staffperiods.js`, `static/app.js`, `static/style.css`
- Test: `tests/staffperiods.test.js`

**Interfaces:**
- Consumes: Task 2's `days`, `off`, `off_changed`, and the body field `off`.
- Produces in `StaffPeriods`:
  - `neverLine(off)` → `"Never on Even Fri"` (`, ` between days), `""` for none.
  - `modeLabels(...)`: the clash choice now reads `Only the teachers whose hour must move`.
  - `saveLabel(picks, offChanged)` → `"Save these hours"` when there are picks or removals, `"Save"` when only the ticks changed, `""` (button off, "Nothing to change.") otherwise.

- [ ] **Step 1: Write the failing tests** in `tests/staffperiods.test.js` for the three helpers with the exact strings above.
- [ ] **Step 2: Run** `node tests/staffperiods.test.js`. Expected: fail.
- [ ] **Step 3: Implement the helpers**, then in `static/app.js`:
  - `PT.days`, `PT.off` from the GET; `PT.panel.off` starts as a copy of `PT.off`.
  - The card: a line `Never on:` with one tick box per `PT.days` name (`data-ptoff="<day>"`), ticked from `PT.off`; with the panel closed, ticking a box opens the panel with that tick applied. Boxes are disabled for a head, in practice mode, with no timetable, and while busy.
  - The panel: the same boxes bound to `PT.panel.off`; a change calls `ptChoose(PT.panel.mode)` again; `ptChoose` and `ptSave` send `off: PT.panel.off`.
  - The save button uses `saveLabel`.
  - `adopt(spec, msg, why)`: when `why === "Opened a workbook"` and the incoming spec has no `personal_off`, copy the current setup's value into it before it is adopted.
- [ ] **Step 4: Run** `node tests/staffperiods.test.js` and every `tests/*.test.js`. Expected: pass.
- [ ] **Step 5: Check in a browser** on a scratch server (`http://ptoff.localhost:<port>`, made-up two-week sample with Personal Time rows on Friday), with real pointer clicks: tick Even Fri → the panel opens, the count of hours to move is right → Save → the card reads `Never on Even Fri`, no Friday row is `Both` or `Even`; History shows one line; Put back restores; open a workbook → the tick is still there. No console errors.
- [ ] **Step 6: Commit** `feat: Never on days on the Personal Time card`.

### Task 4: Finish

**Files:**
- Modify: `docs/superpowers/plans/2026-12-15-personal-time-button-notes.md` (a "Never on days" section: rulings, limits, what was not tried), `README.md` (one sentence beside the Personal Time one)

- [ ] **Step 1:** Run every quick suite (`tests/test_*.py`, `tests/*.test.js`) and `--full` for test_typed, test_fixes, smoke. Expected: pass (`test_helper --full` is unsteady on main; report, do not chase).
- [ ] **Step 2:** Real-files check by hand, counts only, no names printed: the `Final V1` setup "with Personal Time" and its `.sqlite`; mode `clash` with `off=["Even Fri"]` must change exactly 9 rows, leave 0 hours on Even Fri, and report at most 6 together.
- [ ] **Step 3:** grep the branch for the school's full name and real teacher names: 0.
- [ ] **Step 4: Commit** `docs: Never on days notes and one README sentence`.
