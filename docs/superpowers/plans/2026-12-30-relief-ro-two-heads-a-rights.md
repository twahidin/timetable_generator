# Relief: RO, two heads and NTL (plan A of 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Heads submit relief only for people whose RO they are, and only the two chosen heads of a department assign relief or mark NTL, on requests, before the day.

**Architecture:** `relief.plan` stays the right to open the planning screens. Whether a person may act on *this* absence is worked out in one new module, `relief/heads.py`, from the accounts (RO, departments) and Relief settings (the two heads), and asked by every route. NTL is a mark on the lesson. Plan B adds the reminders on top.

**Tech Stack:** Flask, JSON files, plain JS; plain-assert tests.

**Spec:** `docs/superpowers/specs/2026-12-30-relief-ro-and-two-heads-design.md`

## Global Constraints

- Works on branch `relief-smc-view`, on top of piece 1. Nothing is pushed, merged or deployed without the lead's word. Piece 1 does not go live before both plans are in.
- No real staff name in code, tests or documents; made-up names only.
- The server refuses; hiding a button is never the protection.
- "Relief team" in the app's words is the lead's Timetable Team. The mark is written **NTL**, "non teaching relief" said once beside it.
- Run Python tests as `../timetable_generator/.venv/bin/python tests/test_x.py`, page tests as `node tests/x.test.js`.
- Commit trailer: `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Rulings made here (the spec leaves them open)

1. **On the lesson's own day only the relief team chooses**, also over a head's own request or own earlier choice (piece 1 let whoever entered a request choose that day).
2. **An RO who is not one of the two heads** may correct and cancel the request they entered, not choose, and not mark self-study.
3. **A choice made earlier stands.** Its maker may change it only while they are one of the two heads; otherwise the relief team does. The same holds for backups heads chose under piece 1.
4. **Requests a head entered before this** stay theirs to open, correct and cancel. Relief Planning shows for them while one is still to come, with no form when they are nobody's RO.
5. **A person's departments** are those relief already shows: a head's ticked ones, else step 4's; everyone else's are step 4's.
6. **NTL** may be put on a lesson that is open or has only a waiting pick. Choosing somebody, not needed, self-study and cancelling clear it. A correction that keeps the lesson keeps it. Taking it off leaves a waiting pick where it is, and a head may still assign over it.
7. **A relief team member** keeps every power, head or not. A head's own request is never theirs to assign, unless they are on the team, as now.
8. **A request the relief team enters** carries the person's RO from the account, who is told as for the person's own request. An RO who entered it is not told.

## Review Focus

1. A Relief settings page open since before the deploy is saved: the two heads and the AI's time stay as they were.
2. A teacher is renamed at a publish: they stay the RO of their people, and one of the two heads.
3. The RO, or a chosen head, is switched off, removed, or no longer a head: they count as none, and nobody is locked out of asking for relief.
4. A head calls the free list or the save directly for another department's teacher: refused, and nothing about who is free is told.
5. Two heads press Assign and NTL at the same moment: whoever saves first stands, the other is told in words.

## File map

| File | What changes |
|---|---|
| `relief/heads.py` (new) | who may submit for, and assign for, whom; NTL; what is still to deal with |
| `accounts/people.py`, `app.py` | the RO on a record, on People, through a rename; `/api/relief/me` |
| `relief/settings.py` | `heads`, and times a stale page does not send |
| `relief/absences.py`, `relief/web.py`, `relief/fill.py`, `relief/asking.py` | ask `heads`; NTL; the RO from the account |
| `static/admin.js`, `static/relief-settings.js`, `static/relief.js`, `static/relief-plan.js`, `static/relief-ahead.js` | the pages |

---

### Task 1: The RO on each person

**Files:** Modify `accounts/people.py`, `app.py` (`_wanted`, `_change`, `_said`, `_what`, `admin_people`, `_rename_in_views`), `static/admin.js`. Test: `tests/test_accounts.py`, `tests/test_admin.py`, `tests/adminview.test.js`.

**Interfaces — Produces:**
- record field `ro: str | None`; `people.ro_of(name, pub, data=None) -> str | None` (None when unset, unknown, switched off, or themselves)
- `people.reports(name, pub, data=None) -> list[str]`: the people whose RO they are
- `people.departments(pub, data=None) -> dict[str, list[str]]` (ruling 5); `app._relief_depts` uses it
- `people.rename_ro(data, moves) -> bool`: True when it changed something
- `/api/admin/people` items gain `ro` and `ro_was` (the officer on their last request, else null)

- [ ] **Step 1: Failing tests.** `ro_of_is_none_when_off_removed_or_themselves`; `reports_lists_only_their_people`; `departments_are_a_heads_ticked_ones_else_step_4s` (a head ticked English, Maths on step 4 → `["English"]`; none ticked → `["Maths"]`); `an_admin_sets_and_clears_an_ro` (POST `/api/admin/person` `{"name", "ro"}`; history text `"{name}: reporting officer {ro}"` and `"{name}: reporting officer taken away"`, kind `ro`); `an_ro_must_be_on_the_staff_list_and_not_themselves` (400, "Choose a reporting officer from the staff list." / "Nobody is their own reporting officer."); `a_renamed_ro_is_still_the_ro` (publish with a rename, then `ro_of` gives the new name); `the_listing_for_other_pages_has_no_ro`.
- [ ] **Step 2: Run them.** Expected: FAIL, no attribute `ro_of`.
- [ ] **Step 3: Implement.** `rename_ro` runs in the same `people.update` as `saved_views.rename`; the file is written when either changed something.
- [ ] **Step 4: Page.** A failing test, then: People's panel has **Reporting officer**, a searchable select with "None set"; when none is set and `ro_was` is there, a button "Use {ro_was}, from their last request". A filter "No reporting officer" lists who has none.
- [ ] **Step 5: Run** `test_accounts.py`, `test_admin.py`, `adminview.test.js`, `test_relief_requests.py`. Expected: all pass. **Commit** `feat(accounts): a reporting officer for each person`.

### Task 2: The two heads in Relief settings

**Files:** Modify `relief/settings.py`, `app.py` (`_relief_settings_reply`, the rename), `static/relief-settings.js`. Test: `tests/test_relief.py`, `tests/relief_settings.test.js`.

**Interfaces — Produces:**
- `settings["heads"]: dict[str, list[str]]`, department → 0 to 2 names; default `{}`
- `settings["heads_at"]: dict[str, str]`, department → ISO time its heads last changed (written by `save`, never sent; plan B reads it)
- `settings.rename_heads(moves) -> bool`
- the settings reply gains `departments: [str]` and `can_head: [str]` (School leaders, HODs, SHs not switched off)

- [ ] **Step 1: Failing tests.** `a_page_from_before_keeps_the_heads_and_every_time` (save heads and `pick_from="18:30"`; save again with neither key; both unchanged); `at_most_two_heads_and_only_management` ("Choose at most two heads for {dept}." / "{name} is not a school leader, HOD or SH."); `the_same_head_twice_is_one`; `a_head_who_left_or_was_switched_off_is_missing_not_kept` (`load` drops the name and lists it in `missing`); `a_renamed_head_stays_a_head`; `heads_at_moves_only_for_a_department_that_changed`.
- [ ] **Step 2: Run.** Expected: FAIL; the first with `heads` gone and `pick_from` back at 19:00.
- [ ] **Step 3: Implement.** `heads` joins `SINCE`; a time not sent takes the saved one, not the default. `load` drops a name no longer in management.
- [ ] **Step 4: Page.** Failing test, then a block **Who assigns relief in each department**: a row a department with two selects, "No heads chosen: the relief team and the AI arrange it" when empty, and the count of departments without heads at the top.
- [ ] **Step 5: Run** `test_relief.py`, `relief_settings.test.js`. Expected: pass. **Commit** `feat(relief): two heads a department, in Relief settings`.

### Task 3: Who may, in one place

**Files:** Create `relief/heads.py`. Test: create `tests/test_relief_heads.py`; its `world()` helper follows `tests/test_relief_team.py`.

**Interfaces — Consumes:** Tasks 1 and 2. **Produces:**
- `heads.Who(pub, settings, me, team)`, built once a request; reads the accounts once
  - `.may_submit_for(absent) -> bool`: `me == absent`, `team`, or `me` is the RO of `absent`
  - `.heads_for(absent) -> list[str]`: the heads of all their departments, without `absent`
  - `.may_assign_for(absent) -> bool`: `team`, or `me in heads_for(absent)`
  - `.may_assign(r, x) -> bool`: `team`, or `may_assign_for(r["teacher"])`, `r` no backup (`exams`), and `x["date"]` after today
  - `.departments -> list[str]`: those `me` is a head for
- `heads.unsettled(r, x, links) -> bool`: still to deal with: needed, not cancelled or stopped, no NTL, and a cover open or waiting
- sentences: `NOT_RO = "You can submit relief only for staff you are the reporting officer of."`, `NOT_HEAD = "Only the two heads of {name}'s department and the relief team assign this relief."`

- [ ] **Step 1: Failing tests,** one for each line of the table:

| me | absent | submit | assign |
|---|---|---|---|
| their RO, not a chosen head | teacher | yes | no |
| chosen head, not their RO | teacher | no | yes |
| HOD of the department, not chosen | teacher | no | no |
| chosen head | themselves | yes | no |
| the other chosen head | that head | no | yes |
| head of the second department | teacher in two | no | yes |
| relief team | anyone | yes | yes |

  Also `a_backup_is_the_teams`, `today_is_the_teams`, `no_heads_chosen_leaves_it_to_the_team`, and `unsettled` for: open, waiting pick, assigned by a head, NTL, self-study, not needed, cancelled, stopped.
- [ ] **Step 2: Run.** Expected: FAIL, no module `relief.heads`. **Step 3: Implement.** **Step 4: Run.** Expected: pass.
- [ ] **Step 5: Commit** `feat(relief): who may submit and who may assign, in one place`.

### Task 4: Every route asks it

**Files:** Modify `relief/web.py`, `relief/absences.py`, `app.py` (`relief_me`), `relief/asking.py`. Test: `tests/test_relief_heads.py`; older tests as Step 1 finds them.

**Interfaces — Consumes:** `heads.Who`. **Produces:** `absences.choose(..., may: Callable[[dict, dict], bool])`, `absences.may_choose_again(r, x, me, pub, may)` and `absences.new(..., may_choose, team)`, in place of the entered-it and own-choice rules; `/api/relief/me` gains `reports: [str]`, `heads_for: [str]`, `ro: str | null`; `can_plan` is true for the relief team, an RO with the right, or a head with a request they entered still to come.

- [ ] **Step 1: Give the shared helpers standing.** In `test_relief_team.py`, `test_relief_requests.py`, `test_relief_change.py`, `test_relief_combine.py`, `test_exams_relief.py` and `test_relief.py`, make the acting head an RO and chosen head of the made-up teachers. Run them all before any route changes. Expected: pass.
- [ ] **Step 2: Failing route tests,** each as a head with neither standing, expecting 403 and the sentence:

| Route | Rule |
|---|---|
| `POST /absences` for a colleague | `may_submit_for`, `NOT_RO` |
| `POST /absences` with a relief teacher chosen | `may_assign_for`, `NOT_HEAD`; also refused for a lesson today |
| `GET /lessons?teacher=` | `may_submit_for` or `may_assign_for` |
| `GET /free`, `GET /combine` | `may_assign_for`, asked before anything is worked out |
| `PUT …/relief` | `may_assign(r, x)`; on the day the existing `DAY_OF` |
| `POST …/self-study` | `may_assign(r, x)` |

  Plus: `the_ro_corrects_and_cancels_but_does_not_choose`; `a_head_reaches_what_they_entered_before`; `a_head_chosen_on_a_backup_before_cannot_change_it`; `ahead_builds_who_once` (one accounts read for 200 rows); `the_ro_comes_from_the_account` (a body naming somebody else is ignored when one is set, used when none is; the same on Telegram); `a_request_the_team_enters_tells_the_ro` (today the planning form sends none, so nobody is told).
- [ ] **Step 3: Run.** Expected: FAIL, 200 in place of 403.
- [ ] **Step 4: Implement.** The checks inside `absences` run under its lock, on the record read there. `_assign` in `/ahead` uses the same `may_assign`.
- [ ] **Step 5: Run the six files again.** A test that now fails pins a rule rulings 1 to 3 reverse: change it, and name it in the commit message. Any other failure is a fault in the code.
- [ ] **Step 6: Commit** `feat(relief): the RO submits, and only the two heads assign`.

### Task 5: NTL

**Files:** Modify `relief/heads.py`, `relief/absences.py`, `relief/fill.py` (`waits_until`), `relief/web.py`. Test: `tests/test_relief_heads.py`.

**Interfaces — Produces:** lesson field `ntl: {"by", "at"}` or absent; `absences.set_ntl(id, keys, on, by, pub, may) -> record`; `PUT /api/relief/absences/<id>/ntl` with `{"keys": [...], "on": bool}`; `/ahead` rows gain `ntl` (that dict or null), `may_ntl` and `mine` (`me` is a head for the absent person).

- [ ] **Step 1: Failing tests.** `ntl_lets_the_ai_pick_before_19_00` (`waits_until` is None, and a run picks it as *waiting* for the relief team, never approved); `ntl_for_a_whole_request_is_one_save_and_one_history_entry`; `one_key_refused_changes_none`; `ntl_is_refused_once_somebody_is_approved` (`APPROVED_ALREADY`); `ntl_is_refused_on_the_day` (`DAY_OF`); `either_head_takes_it_off`; `choosing_somebody_not_needed_self_study_and_cancel_clear_it`; `a_correction_that_keeps_the_lesson_keeps_it`; `taking_it_off_leaves_the_waiting_pick`; `assign_and_ntl_at_once_first_save_stands`.
- [ ] **Step 2: Run.** Expected: FAIL, 404. **Step 3: Implement;** after the save, `_soon()` as other saves do. **Step 4: Run** with `test_relief_team.py`. Expected: pass.
- [ ] **Step 5: Commit** `feat(relief): NTL leaves a lesson to the relief team`.

### Task 6: The pages

**Files:** Modify `static/relief-ahead.js`, `static/relief-plan.js`, `static/relief.js`. Test: `tests/relief_ahead.test.js`, `tests/relief_plan.test.js`, `tests/relief_home.test.js`.

- [ ] **Step 1: Failing tests, Planned Relief Assignments.** A chosen head opens on **My department** with **Whole school** beside it; anybody else sees no switch. An open row of theirs has **Assign**, **Combine**, **NTL**; an NTL row reads "NTL: left to the relief team by {by}", has **Take NTL off**, and no "The AI picks from". Above the days, each request with two or more lessons to deal with has "NTL for all {n} of {name}'s lessons". Another department's row has no button. An empty My department reads "Nobody in your department needs relief on these days."
- [ ] **Step 2: Failing tests, the forms.** Relief Planning offers only `reports` (the relief team: everyone); no relief teacher is offered for someone `me` does not assign for, and it says "The two heads of their department assign the relief teacher." With no `reports` the form is replaced by the list of what they entered. Ask shows "Reporting officer: {ro}" as text when one is set, the picker when none is.
- [ ] **Step 3: Run.** Expected: FAIL. **Step 4: Implement.** **Step 5: Run** all `tests/relief_*.test.js`. Expected: pass.
- [ ] **Step 6: Commit** `feat(relief): My department, NTL and the RO on the pages`.

### Task 7: Documents and the whole suite

- [ ] **Step 1:** README, `DEPLOY.md` and the module docs of `relief/web.py` say who submits, who assigns, what NTL does; `DEPLOY.md` lists the spec's going-live order.
- [ ] **Step 2:** Run every test file, five at a time, with real exit codes. Expected: all pass; `test_rooms.py` is judged against its result on the untouched copy.
- [ ] **Step 3: Commit** `docs: relief, who submits and who assigns`. Then plan B.
