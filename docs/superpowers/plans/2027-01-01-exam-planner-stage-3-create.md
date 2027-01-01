# Exam planner, stage 3: create the exam timetable from the planner

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, task by task, tests first. One fresh review at the end.

**Goal:** a committee member goes from a finished draft to seats and duties without leaving the planner, and is told in plain words what
came out and why a duty is short.

**Architecture:** a person's press does both new things: changing the exam settings (a card in the chat) and Make (the bar's button, or a
card in the chat). The AI only prepares a card. Make stays `exams/make.py`; the refusals the exam page makes before it move there,
so that page and planner share them. What came out is worked out by a new `exams/outcome.py`, as figures and counts by category.

**Spec:** `docs/superpowers/specs/2026-12-31-exam-planner-with-ai-design.md` section 6, and
`docs/superpowers/specs/2026-11-22-ai-planning-chat-design.md` ("What the chat may do", "Take it back", "Make, and what came out",
"What is sent to the AI").

## Global constraints

- Public repository: made-up names only. The school is "CTSS".
- **Press only.** No tool of the AI changes the exam settings or makes seats and duties, whatever the person typed.
- **Never sent to the AI:** who has extra time, an own room, a reader or a scribe; seats; names; why a teacher is away; the end of a duty
  and the number needed in an access room (both follow from extra time and readers).
- No test calls a real AI. `editing()` is never held while an AI is waited for.
- Only a draft (or a sent-back or withdrawn exam) is made here. One that is waiting or on the main site is made on the exam page, as now.
- The AI never sends and never approves. "Send for approval" is a link to the Approval tab.
- The 800-line habit: new code goes in new files.

## My calls, for the lead to change

- With no AI on the server the planner links to the **Exam settings page** (it opens beside the planner, which reads itself again on
  return). It is the "short form" of the design: a second form for the same settings would be one more thing to keep right.
- Make needs at least one exam room, and a date and a time for every paper, as on the exam page. A paper whose time is taken out later is told in the result.
- A card in the chat changes the settings only when they are as they were when it was shown.
- People and rooms that have left the timetable are dropped when a card is pressed, as on the settings page; the card says so first.

## Review focus

1. Two people change the settings at once (the page and a card, or two cards): the later one is refused with who and when; nothing is undone silently.
2. A card pressed twice, or after the exam was sent for approval, or after the right ended: one change at most, a sentence otherwise.
3. Extra time, readers or an own room: nothing in any tool result or note tells who or how many.
4. Make with errors only extra time causes: the person gets the sentence, the AI gets "There are points the app does not show you".
5. A name of someone who is not a teacher (a backup from the office) goes as a code.

---

### Task 1: the exam settings have a revision, and a change of part of them

**Files:** `exams/settings.py`, `app.py` (PUT route), `static/exams-settings.js`, `tests/test_exams.py`.

**Produces:** `settings.load(pub)["rev"] -> int` (0 when never saved) · `save(data, pub, by)`: when `data` has a `rev` that is not the
stored one, `Changed` · `class Changed(ValueError)` · `change(fn, pub, by) -> (before, after)`: under the lock loads, runs `fn(copy)`, checks and
saves; `NOTHING_NEW` ("That is how it is already.") when nothing changed.

- [ ] Tests: a save raises `rev` by one; a save with the old `rev` is refused with "The exam settings were changed by X on D since you opened
  them. Reload to carry on." and the file is as it was; a save with no `rev` still works (a page from before); `change` keeps what `fn` did not
  touch, and two at once both hold; the route answers 409.
- [ ] Build; the settings page sends `rev` already (it sends back what it was given): a page test that it does, and that 409 keeps what was typed.
- [ ] Commit.

### Task 2: Make's refusals in one place

**Files:** `exams/make.py`, `app.py` (`_exam_make`), `tests/test_exams.py`.

**Produces:** `make.ready(pub, cal, sched, xset) -> (kind, sentence)`; `("", "")` when it may be made. Kinds: `students`, `names`, `times`.
`_exam_make` answers from it with the same words and codes as today (409 for `students`, 400 for the others).

- [ ] Test each kind; the existing route tests stay green unchanged. Commit.

### Task 3: what came out

**Files:** create `exams/outcome.py`; `exams/invigilate.py`; `tests/test_outcome.py`.

**Produces:**
- `invigilate.why_not(name, view, start, end, duties, xset, elsewhere, skip) -> (kind, sentence, running)`, and `_free` as its last two.
  Kinds: `left_out`, `unavailable`, `duty`, `away`, `relief`, `other_exam`, `most`, `""`.
- `invigilate.short_of(pub, cal, sched, xset, elsewhere) -> {(key, room): {kind: count}}` for the made duties that are short; besides the kinds above
  `subject` (teaches the subject, when that rule is on), `lesson` (a backup invigilator whose lesson runs) and `could` (could take it now).
- `outcome.of(pub, cal, sched, xset) -> dict`: `state` ("none", "stale", "made"), `made_at`, `seated`, `unseated`, `duties`, `short`, `backup`, `over`, `untimed`,
  `not_free`, `gaps` [dict(date, nice, start, end, room, papers, short, why [[kind, count]], access)], `left` [dict(nice, start, papers, count)].
- `outcome.lines(o) -> [str]`: the sentences a person reads. `outcome.for_ai(o) -> dict`: figures, the gaps of rooms that are not for access
  arrangements without their start, end or number needed, and `hidden` when one that is was left out.

- [ ] Tests with the made-up school: everyone seated and no gap; one teacher short with each kind counted once; a room with too few exam
  seats gives `left`; settings changed since gives `stale`; seats cut after Make gives `over`; an access room's gap is in `lines` and not in `for_ai`;
  `for_ai` holds no student, no name, no "extra", "reader", "scribe".
- [ ] Commit.

### Task 4: Make in the planner, by the bar

**Files:** create `plan/making.py`; `plan/boardweb.py`, `plan/board.py` (nothing but the state), `app.py` (`AppEnv.change(..., what)`), `tests/plan_env.py`,
`tests/test_making.py`, `tests/test_routes.py`.

**Produces:** `making.missing(env, sched) -> [dict(text, link)]` (empty: it may be made) · `making.make(env, exam) -> outcome` (through `env.change`, so locked,
checked for the right and for an exam that may change, and in the history as "seats and duties made"; refused with the first missing text) ·
`POST /api/plan/exams/<id>/make` -> the board with `made` · `GET /api/plan/exams/<id>/made` -> `dict(state, lines, gaps, missing, links)`.
The board's reply gains `made: dict(state)`.

- [ ] Tests: no rooms; no paper with a time; no students; a clash; waiting and on the site refused; made and saved once, `rev` up by one; the talks on that exam are told.
- [ ] Commit.

### Task 5: the chat's two cards

**Files:** create `plan/cards.py`; `plan/docask.py` (`answer` hands "settings" and "make" over, and refuses an unknown kind), `plan/talk.py`, `plan/talkdo.py`, `plan/ai.py`,
`plan/facts.py` (`school`: the timetable's rooms and the settings; checklist line `seats`), `plan/undo.py`, `plan/mock.py`, `tests/test_cards.py`, `tests/test_plan.py`.

**Produces:** tools `change_settings` (loose: `rooms`, `take_out_rooms`, `chiefs`, `backups`, `left_out`, `numbers`), `offer_make` (strict, no input), `read_made` (strict, no input).
`AppEnv.change_settings(fn, words) -> (before, after)`. A step with `action="settings"`, kept in the talk and never in the calendar's Undo; its
Take it back puts back each part that is still as the step left it.

- [ ] Tests: `change_settings` shows a card and changes nothing; Yes changes exactly those fields, once; changed since: refused and the card is over; Not now; Take it back, whole
  and with one part changed since; `offer_make` shows a card only when nothing is missing, else gives what is missing, the hidden form for a point only extra time makes; Yes
  makes it and says the lines; **no tool, with any input, changes the settings file or `made`**; every tool result and note goes through the privacy check, with a reader, an own
  room and 50% extra time in the exam; a member of staff who does not teach goes as a code.
- [ ] The brief: what it may do now, ask for exam seats and never work them out from the size of a room, say leave goes into relief before "left out", explain only from `read_made`.
- [ ] Commit.

### Task 6: the page

**Files:** `static/exam-board-core.js`, `static/exam-board.js`, `static/plan.js`, `static/plan.css` or where its styles are, `tests/exam_board.test.js`, `tests/plan.test.js`, `tests/plan_page.test.js`.

- [ ] **Make seats and duties** is a button: says what is missing with its link, or makes it, and the result stands in a card beside the calendar: the lines, the gaps with their
  reasons, **Seating plans and duties** and **Send for approval** (links to the exam page's tabs). Changed since: "Changed since: press Make again."
- [ ] The chat draws the two cards with their own button words; a settings line's "See it" goes to the settings page.
- [ ] Walk it in a real browser with the practice stand-in: draft, rooms by chat, Make, read the result, Take it back, at 1280 and 390 wide.
- [ ] Commit. Notes file beside this plan. All tests. Fresh review. Fix. Then ask the lead before it goes live.
