# Relief: reminders to the two heads (plan B of 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The two heads are told on Telegram of new requests, 3 and 1 school days before, at 18:00 the school day before, and of an MC sent in on the day.

**Architecture:** One new module, `relief/headtell.py`, makes the messages from the records as they are at each sweep, and says whether a queued one is still true. `relief/tell.py` calls it and registers its kinds; the outbox sends as now.

**Tech Stack:** Flask, JSON files, SQLite outbox, plain JS; plain-assert tests.

**Spec:** `docs/superpowers/specs/2026-12-30-relief-ro-and-two-heads-design.md`, "Reminders"

## Global Constraints

As plan A, and: no message carries the reason, the typed reason or the remarks. School days are counted by the calendar. Email is not in this plan. Plan A is built first.

## Rulings made here

1. A **new request** is one message for each request; the 3-day, 1-day and 18:00 ones are one message for each head with everything in it.
2. A reminder's moment passes: 07:30 ones are made until 18:00 that day, the 18:00 one until 22:00, never later.
3. A request counts as new only when it was sent, or opened again, after its department's heads were last changed (`heads_at`): going live, or a new head, brings no flood. Older open requests come up in the 3-day, 1-day and 18:00 reminders.
4. An absence with lessons today and later sends both the MC message (today's lessons) and the new-request one (the later ones).
5. When the head is the one who assigned, or entered the request, they are not told it is new.

## Review Focus

1. The app was down at 18:00 and is back at 18:20: the reminder goes once.
2. The other head deals with the last lesson while a message is queued: it is dropped, but the 18:00 one still goes, saying who was assigned.
3. A long weekend, a holiday or a term break: Friday's reminder speaks of Monday, or of the first day back.
4. A head of two departments with the same teacher in both gets one message.
5. A message of 60 lessons stays inside Telegram's length: it lists the first 20 and says how many more.

---

### Task 1: The times, and who gets what

**Files:** Create `relief/headtell.py`; modify `relief/settings.py`, `relief/hours.py`, `static/relief-settings.js`. Test: create `tests/test_relief_headtell.py`; `tests/relief_settings.test.js`.

**Interfaces — Consumes:** `heads.unsettled`, `heads.Who.heads_for`, `settings["heads_at"]`. **Produces:**
- `times`: `head_first=3`, `head_second=1` (school days, 1 to 10, first above second), `head_at="07:30"`, `head_eve="18:00"`, `head_eve < pick_from`, refused with "The heads' last reminder comes before the AI starts picking."
- `headtell.day_before(settings, pub, date, n) -> date`: the n-th school day before
- `headtell.due(w) -> list[item]`, `w` being the sweep's namespace in `tell.due`; kinds `headnew`, `headsoon`, `headeve`, `headday`
- keys: `headnew:{id}:{stamp}:{name}`, `headsoon:{n}:{today}:{name}`, `headeve:{today}:{name}`, `headday:{id}:{name}`

- [ ] **Step 1: Failing tests for the moments.** `three_school_days_before_a_monday_is_wednesday`; `a_holiday_is_skipped`; `soon_goes_at_07_30_only_while_something_is_open`; `soon_is_not_sent_late` (request sent at 09:00 that day → no `headsoon`); `eve_goes_at_18_00_even_when_all_is_settled`; `no_eve_when_nobody_is_away`; `back_at_18_20_sends_eve_once_and_at_22_01_never`; `new_waits_for_06_45_but_not_for_the_next_school_day`; `a_lesson_opened_again_is_told_again`; `mc_today_from_06_00_once`; `no_flood_when_heads_are_first_chosen`; `the_absent_head_is_not_told_the_other_is`; `two_departments_one_message`; `not_on_telegram_makes_nothing`; `the_settings_order_is_checked`.
- [ ] **Step 2: Run.** Expected: FAIL, no module. **Step 3: Implement.** **Step 4: Run.** Expected: pass.
- [ ] **Step 5: Page.** Failing test, then the four times in the department block, and "Not on Telegram: {names}" under it, from the linked list the page already reads.
- [ ] **Step 6: Commit** `feat(relief): when the two heads are reminded`.

### Task 2: The words, and sending them

**Files:** Modify `relief/headtell.py`, `relief/tell.py` (`due`, `GATES` or `ANY_HOUR`, `CHECKS`, `TOLD`), `relief/words.py` (`KINDS`). Test: `tests/test_relief_headtell.py`, `tests/test_relief_telegram.py`.

**Interfaces — Produces:** `headtell.CHECKS: dict[str, Callable[[ref, name], bool]]`. The exact texts, `{list}` being lines "• {name}, Tue 13 Oct: 3 lessons":

| Kind | Text |
|---|---|
| `headnew` | "Relief needed in your department\n{list}\nAssign a relief teacher, or press NTL to leave it to the relief team." |
| `headsoon` | "Still to assign, for {day}\n{list}\nAssign a relief teacher, or press NTL to leave it to the relief team." |
| `headeve` | "Relief for {day}\nStill open:\n{list}\nThe AI picks for these from {pick_from}.\nAssigned:\n{lines '• 1A Science, P6–P7: {relief}'}" (a part with nothing in it is left out) |
| `headday` | "{name} is away today: {n} lessons. The relief team is arranging relief. There is nothing for you to do." |

Button: `OPEN`, to `/relief#ahead`; none on `headday`.

- [ ] **Step 1: Failing tests.** The four texts exactly; `no_reason_or_remark_in_any` (reason text "ZZREASON", remarks "ZZREMARK"); `sixty_lessons_list_twenty_and_and_40_more`; `every_kind_is_registered` (the existing test that holds each kind to `GATES`/`ANY_HOUR` and `CHECKS`); `a_queued_new_is_dropped_once_settled`; `a_queued_eve_still_goes_once_settled`; `dropped_for_someone_no_longer_a_head`; `dropped_when_the_absence_is_cancelled`; `one_going_out_is_not_made_twice`; `an_unsent_one_shows_in_relief_settings_by_its_label`.
- [ ] **Step 2: Run.** Expected: FAIL. **Step 3: Implement.** Labels in `KINDS`: "New request, to the heads", "Reminder to the heads", "Evening reminder to the heads", "MC today, to the heads". **Step 4: Run** both files (the Telegram file in four parts at once). Expected: pass.
- [ ] **Step 5: Commit** `feat(relief): the two heads are told on Telegram`.

### Task 3: Documents, the whole suite, the review

- [ ] **Step 1:** README and `DEPLOY.md`: the reminders, their times, and that heads link Telegram first. **Commit.**
- [ ] **Step 2:** The whole suite as plan A, Task 7.
- [ ] **Step 3:** One fresh reviewer over both plans' commits, then one fix pass.
- [ ] **Step 4:** With the lead's word: a look in the browser on made-up data, phone width included.
