# Exam planner, stage 1: calendar and drafting. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** an exam is seen and changed on a calendar, and one press gives every paper without a time a suggested one with no clash, all without AI.

**Architecture:** `exams/papers.findings` is today's check with the papers each line is about; the calendar's colours, the drag places and the
draft's last word all come from it. `exams/drafting.py` (pure, CP-SAT) works on a copy; the result goes in as one step of `plan/steps.py`, so it is
saved, recorded and taken back like the chat's steps. New routes under `/api/plan/exams/<id>/` need the exam right and no AI. The page `/plan`
holds the calendar (`static/exam-board*.js`) with today's chat (`static/plan.js`) beside it when there is an AI.

**Tech stack:** Python 3 / Flask / ortools (already installed), plain JavaScript, plain-assert test scripts. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-31-exam-planner-with-ai-design.md` (stage 1 of 4); mockup beside it.

**Branch:** `exam-planner`, made from this worktree's `special-upload` as it stands (`origin/main` 1d95dbd plus the design and this plan).

**Run tests with** `../timetable_generator/.venv/bin/python tests/<name>.py` and `node tests/<name>.test.js` (this worktree has no `.venv`).

## Not in this stage

"Start from a document", "settled or may they move?", keeping a rough document's times, and wishes or drafting by chat are stage 2; the start page
does not show the document card until then. Make on this page is stage 3.

## Global constraints

- Public repository: made-up names only, in code, tests, docs and commits; the school is only "CTSS".
- No test, probe or review calls a real AI.
- `papers.check(...)` returns exactly what it returns today, for every input. Make's rules do not change.
- A fixed time never moves unless the person moves it. Fixed: a paper with a date and a start whose id is not in `suggested`.
- A draft adds no error, no warning and no broken must-wish. If it would, nothing is saved.
- Drafting runs only when the person presses it, at most 15 seconds, one at a time for the whole server, one solver thread, fixed seed.
- `schedules.editing()` is never held while solving.
- `wishes`, `given`, `drafted` and `times.starts` never make made seats stale (`make._USED` unchanged) and are optional: an old exam has none of them.
- Every route needs the rights `("exams", "committee")`, checked again in the step (`env.may()`).
- With no AI on the server the page, its tile and every new route work; only the chat is hidden.
- Exact words: **Exam planner**, **Answer a few questions**, **Fill it in myself**, **Carry on**, **Draft the rest**, **Try another**, **Undo**, **Agreed**, **Take out**,
  **All details**, **Make seats and duties**, **No time yet**, **No start yet**, "Nobody sits this in the published timetable. Check who sits it."
- `board.view` and `board.spots` each answer in under 1 second on the big made-up school, also with no paper timed.
- Commit after each task. No push, merge or deploy without the lead's word.

## Review focus

1. A paper with a date and no start: drafting keeps the date, chooses the start, and still keeps the date when drafting again (Task 4 test).
2. Fixed papers that already clash or already give a student three in a day: drafting still works, and adds nothing to it (Task 4 test).
3. Someone saves the exam while a draft is being worked out: nothing is put in, and the page says so (Task 5 test).
4. A "Sits with" group with one fixed member, or a make-up paper in it: the others go to that time or stay out, never elsewhere (Task 4 test).
5. Undo after someone else changed the same paper: their change stays, the sentence says so, and Undo then goes on to the step before (Task 3 test).

## Measured before writing this (throwaway trial, made-up data, on a Mac)

74 papers, 1,200 students, 13 dates with 2 part days, 5% with extra time, one "sits with" per level: all placed, no line added to the check, 10 s + 3 s on one
thread. With 4 s all were placed too, with slightly more two-paper days. Other threads never waited more than 0.02 s. One whole check took 0.02 s, so checking every place for
a card is affordable. Wishes, and papers fixed beforehand, were not in the trial. The live server's speed is not known.

## Files

| File | Holds |
|---|---|
| `exams/papers.py` (modify) | `findings`; `check` made from it |
| `exams/days.py` (modify) | `usual_starts`, `day_starts` |
| `exams/wishes.py` (new) | what a wish is, its words, whether it holds |
| `exams/schedules.py`, `app.py` (modify) | the new fields checked, cleaned and kept |
| `plan/steps.py` (modify), `plan/undo.py` (new) | the hand and draft steps; the last 20 steps by person and exam |
| `exams/drafting.py` (new) | the draft, and why a paper has no time |
| `plan/board.py`, `plan/draftjob.py`, `plan/boardweb.py` (new) | the calendar as data; the one running draft; the routes |
| `static/exam-board-core.js`, `exam-board.js`, `exam-board.css` (new) | sums and HTML that Node can test; the page's events; its look |
| `static/plan.html`, `plan.js`, `exams.js` (modify) | the start cards, the chat beside the calendar, the links |
| `tests/test_drafting.py`, `tests/test_exam_board.py`, `tests/exam_board.test.js` (new) | |

`plan.js` stays the chat. The board talks to it through one object: `window.ExamBoard = { open(el, examId, opts), reload(), close() }`.

---

### Task 1: the check says which papers each line is about

**Files:** modify `exams/papers.py` (`check`); test `tests/test_exams.py`.

**Produces:**
- `findings(sched, model, cal, rules=None, sits=None, cuts=True) -> list[dict(kind, text, papers)]`; `kind` is `"error"` or `"warning"`, `papers` the ids it is about.
  `sits` is `{paper id: set of student ids}`, worked out when None. `cuts=False` leaves out the lines about lessons cut in the middle (they name no paper).
- `check(...)` unchanged for callers.

- [ ] **Step 1: write the failing tests** in `tests/test_exams.py`, with that file's own helpers for a schedule:

```python
def findings_name_the_papers_of_each_line():
    # Sec 3, 2026-10-05, every paper who="level" (in the sample school 3A alone has English lessons and 3B alone Mathematics):
    # English 60 min 08:00 (id "a"), Mathematics 60 min 08:00 ("b"), Pure Chemistry 60 min 09:10 ("c")
    got = P.findings(s, model, CAL)
    clash = next(f for f in got if "at the same time" in f["text"])
    assert clash["kind"] == "error" and set(clash["papers"]) == {"a", "b"}
    three = next(f for f in got if "have 3 papers" in f["text"])
    assert three["kind"] == "warning" and set(three["papers"]) == {"a", "b", "c"}
    untimed = P.findings(dict(s, papers=[dict(s["papers"][0], date=None, start=None)]), model, CAL)
    assert [(f["kind"], f["papers"]) for f in untimed if "needs a date" in f["text"]] == [("error", ["a"])]

def check_is_the_findings_in_the_order_it_always_had():
    # over 200 random exams (seeded; times, part days, extra time, together, make-ups) against a copy of today's check kept in the test
    assert P.check(s, model, CAL) == old_check(s, model, CAL)
    sits = {p["id"]: set(P.who_sits(p, model)) for p in s["papers"]}
    assert P.findings(s, model, CAL, sits=sits) == P.findings(s, model, CAL)
```

- [ ] **Step 2:** run `tests/test_exams.py`; expect a failure on `findings`.
- [ ] **Step 3:** turn the body of `check` into `findings`, keeping the order inside errors and inside warnings; `check` splits it by kind.
- [ ] **Step 4:** run `tests/test_exams.py` and `tests/test_plan.py`; both pass.
- [ ] **Step 5:** commit `refactor(exams): the check says which papers each line is about`.

---

### Task 2: start times, wishes and what the person gave, kept with the exam

**Files:** create `exams/wishes.py`; modify `exams/days.py`, `exams/schedules.py` (`_check`, `save`), `app.py` (`exams_put`, `_drop_moved_suggestions`),
`plan/facts.py` (`checklist`, `_times_text`); test `tests/test_exam_board.py` (new), `tests/test_plan.py`.

**Stored:**

| Field | Holds |
|---|---|
| `times["starts"]` | the usual start times, `["08:00", "10:30"]`: sorted, each once, at most 6; missing on an old exam |
| `wishes` | a list of at most 60 wishes (below) |
| `given` | `{paper id: dict(date, start)}`, one of the two None: the part the person fixed on a paper whose other part drafting chose |
| `drafted` | a short hash of what the last draft left (Task 4) |

A wish: `dict(id, kind, must, who)` and by kind:

| `kind` | More keys | Holds when |
|---|---|---|
| `days` | `only: bool`, `dates: [iso]`, `weekdays: [0..6]` | the date is (only) or is not one of them |
| `before`, `after` | `date` | the paper's date is earlier, or later, than it (never on it) |
| `early` | | it is in the first third of the exam's school days, rounded up |
| `start` | `rule`: `morning`, `afternoon`, `at`, `from`; `time` for the last two | starts before 12:00; at 12:00 or later; at that time; at that time or later |
| `apart` | `other` (a second `who`), `days: 0..14` | for each student who sits both: 0, not on one date; n, at least n whole days between, weekends counted |

`who` is `dict(level, subject, paper)`; `""` means any; not all three empty. Words are compared as `steps._fold` does. Make-up papers are never matched.
"Sit together" is not a stored wish: it is the papers' own `together` text, shown in the same list.

**Produces:**
- `wishes.shape(w) -> dict`: the clean wish, or `ValueError` with a sentence (`"Say which papers this is for."`, `"Pick at least one day."`, `"Give a time such as 08:00."`).
- `wishes.text(w) -> str`, for example `"Physics: not on a Friday"`, `"Sec 4: only on Mon 5 Oct, Tue 6 Oct"`, `"Mathematics: early in the exam, if possible"`,
  `"Physics and Chemistry: not on one day for the same student"`, `"English Paper 1 and English Paper 2: at least 2 days between"`. No ending means must.
- `wishes.matches(who, sched) -> list[paper]`; `wishes.allows(w, date, start_minutes, school_days) -> bool` for every kind but `apart`.
- `wishes.broken(sched, model, cal, sits=None) -> list[dict(wish, must, text, papers)]`, over papers with a date and a start.
- `days.usual_starts(sched) -> list[int]`: `times.starts`, else the distinct starts of its timed papers that are not make-ups, else `[]`.
- `days.day_starts(day, starts, bnds, arrive) -> list[int]`: `day` an entry of `days.dates`. The starts with `first <= start < day["end"]`, where `first` is the day's start, plus `arrive` rounded up to 5
  minutes when the day begins after the school does. When none is left, `[first]`. When `starts` is empty, `[]`.

- [ ] **Step 1: write the failing tests:**

```python
def a_part_day_uses_the_starts_inside_it_or_its_earliest():
    bn = D.bounds(model)                                           # 07:40 to 16:20
    whole, late = dict(start=460, end=980), dict(start=660, end=980)      # late: from 11:00
    assert D.day_starts(whole, [480, 630], bn, 15) == [480, 630]
    assert D.day_starts(late, [480, 630], bn, 15) == [675]              # 11:15
    assert D.day_starts(late, [480, 780], bn, 15) == [780]
    assert D.day_starts(whole, [], bn, 15) == []

def a_wish_says_what_it_is_and_holds_or_not():
    # Physics on Fri 2026-10-09 08:00, exam 5 to 9 Oct
    w = W.shape(dict(id="w1", kind="days", must=True, who=dict(level="", subject="physics", paper=""), only=False, dates=[], weekdays=[4]))
    assert W.text(w) == "physics: not on a Friday"
    assert [b["papers"] for b in W.broken(s, model, CAL)] == [["p"]]
    apart = dict(kind="apart", days=2)                             # Mon and Thu hold; Mon and Wed do not; Fri and Mon hold
    raises(ValueError, lambda: W.shape(dict(w, who=dict(level="", subject="", paper=""))), "Say which papers this is for.")

def the_new_fields_are_kept_and_never_make_seats_stale():
    # made exam: adding wishes, given, times.starts and drafted leaves make.stale(...) False
    # PUT /api/exams/<id> without wishes, given or times.starts (a page from before): the stored ones are still there
    # PUT that changes the date or start of a paper: its entry in given is gone; the others stay
    # a wish for a subject with no paper is still there after the paper list is uploaded again
    # starts "8.00", 7 of them, or a wish of an unknown kind: 400 with a sentence, nothing saved
```

- [ ] **Step 2:** run `tests/test_exam_board.py`; expect failures on the missing names.
- [ ] **Step 3:** write `exams/wishes.py` and the two functions in `exams/days.py`. `_check` runs `wishes.shape` on each wish and checks `starts` and `given`; `save` drops `given` of papers that are gone, beside `clean_suggested`.
  `exams_put` puts back `wishes`, `given`, `drafted` and `times["starts"]` when the body has no such key.
- [ ] **Step 4:** in `plan/facts.py` compare `times` without `starts` with `OWN_TIMES`, so an exam with only start times set still offers "As last time"; `_times_text` adds "Papers start at 08:00 and 10:30." when there are any.
- [ ] **Step 5:** run `test_exam_board.py`, `test_exams.py`, `test_plan.py`; all pass. Commit `feat(exams): usual start times and wishes are kept with an exam`.

---

### Task 3: changes by hand, and Undo

**Files:** modify `plan/steps.py`, `plan/talk.py`, `plan/listjob.py` (where it keeps its step), `plan/web.py` (`signed_out`), `app.py` (`AppEnv`); create `plan/undo.py`; test `tests/test_exam_board.py`, `tests/test_plan.py`.

**Consumes:** `wishes.shape`, `papers.fill_from_subjects`.

**Produces:** new actions of `steps.run(env, st, action, args)`; `st` for a hand change is `steps.Hand(exam)` (the same four fields as a talk):

| Action | `args` | Does |
|---|---|---|
| `move` | `id, date, start, was=[date, start]` | sets them (either may be None) on the paper and all that sit with it; they become fixed; their `given` goes |
| `agree` | `ids` | takes the suggested mark and `given` off |
| `together` | `ids` (2 or more) or `name` | gives them one "Sits with" text (one they have, else the first one's subject, with a number when taken); or clears the text `name` |
| `wishes` | `add: [wish]`, `remove: [ids]` | a new wish that matches no paper is refused: `"No paper in this exam matches that."` |
| `starts` | `starts` | sets `times.starts` |
| `fill` | | `fill_from_subjects`; none to add: `"Every subject has a paper already."` |
| `draft` | `rev, times: {id: [date, start]}, out: [ids], given: {id: dict}, mark` | Task 5's job only: refused unless the stored revision is `rev`; the times are marked suggested; those `out` lose theirs; `mark` is stored as `drafted` |

- `move` refuses a date outside the exam (`"{nice} is not a date of this exam."`) and a paper whose stored time is not `was` (`"That paper was changed since you looked. Look again."`).
- The AI's tools do not reach these: `plan/ai.py` is unchanged.
- `parts_of`, `_value`, `_put` and `_units` learn `wish:<id>` (each alone) and `given:<id>` (with its paper). `_unmark` also drops `given`.
- `AppEnv(snap, hand=False)`: with `hand=True` the history entry is by the person alone, without ", with Plan with AI". `steps._entry` reads `getattr(env, "hand", False)`.
- `plan/undo.py`: `push(owner, step)` (never a `start` or an `undo`), `top(owner, exam) -> step | None`, `back(owner, env, exam) -> line`, `drop_owner(owner)`; the last 20 by (owner, exam), 12 hours idle,
  in memory. It keeps the talk's own step object, so a step taken back in one place is taken back in the other. After `back`, whatever could not be put back leaves the list with its step. Nothing left: `Refused("There is nothing to undo.")`.
- `talk.tell(owner, exam, text)`: in this owner's talks on that exam, earlier offers are dropped and the AI is told `text` at the next message. Called after every hand step, draft and Undo. Each step of a talk or a list is also pushed.

- [ ] **Step 1: write the failing tests:**

```python
def a_paper_moved_by_hand_is_fixed_and_takes_its_partners_along():
    # "a" and "b" share together "Art"; both suggested, "a" in given
    step = ST.run(env, ST.Hand(ex), "move", dict(id="a", date="2026-10-06", start="10:30", was=["2026-10-05", "08:00"]))
    s = env.load(ex); assert [(p["date"], p["start"]) for p in s["papers"][:2]] == [("2026-10-06", "10:30")] * 2
    assert s["suggested"] == [] and s["given"] == {}
    assert env.history[-1]["by"] == "Ms Ivy Teo"                      # env.hand is True
    raises(Refused, lambda: ST.run(env, ST.Hand(ex), "move", dict(id="a", date=None, start=None, was=["2026-10-05", "08:00"])), "That paper was changed since you looked. Look again.")

def undo_goes_back_step_by_step_by_hand_and_by_chat():
    # a chat step (papers added), then a hand move, then a wish: back() three times gives the first exam again, the talk's line says Taken back
    # another owner's top() is None; 21 pushes keep 20; after drop_owner, None

def undo_leaves_someone_elses_change_and_goes_on():                  # Review focus 5
    for i in ("a", "b"): U.push("p:1", ST.run(env, ST.Hand(ex), "move", dict(id=i, date="2026-10-06", start="08:00" if i == "a" else "10:30", was=[None, None])))
    env.by_hand(ex, edit=lambda s: s["papers"][1].update(date="2026-10-07"))          # Mr Page Person, on the exam page
    try: U.back("p:1", env, ex); assert False
    except Refused as e: assert str(e).startswith("Nothing was taken back: ") and "Mr Page Person" in str(e)
    U.back("p:1", env, ex); a, b = env.load(ex)["papers"][:2]
    assert (a["date"], a["start"]) == (None, None) and (b["date"], b["start"]) == ("2026-10-07", "10:30")
    raises(Refused, lambda: U.back("p:1", env, ex), "There is nothing to undo.")
```

- [ ] **Step 2:** run them; expect failures. **Step 3:** write the code. **Step 4:** run `test_exam_board.py` and `test_plan.py`; both pass.
- [ ] **Step 5:** commit `feat(exams): move a paper by hand, and undo the last 20 changes`.

---

### Task 4: drafting

**Files:** create `exams/drafting.py`; modify `exams/fake.py` (add `big_pub(levels=5, per_level=240, seed=3) -> (pub, sched)`, a made-up school with option subjects, two part days and extra time); test `tests/test_drafting.py`.

**Consumes:** `papers.findings`, `papers.who_sits`, `papers.ends`, `days.usual_starts`, `days.day_starts`, `wishes.matches/allows/broken`.

**Produces:**
- `drafting.draft(sched, pub, cal, xset, another=False, halt=None, seconds=12.0) -> dict(times, out, given, placed, same, stopped)`. `sched` is not changed. `same`: nothing changed since the last draft, so nothing was tried.
  Raises `drafting.Failed` when its result would add a line to the check.
- `drafting.reasons(sched, pub, cal, xset) -> {paper id: dict(why, help)}`, for each paper with no date or no start that fits nowhere as the exam stands; a paper that fits somewhere is not in it.
- `drafting.applied(sched, got) -> dict`: a copy of the exam with a draft's result put in, as the `draft` step leaves it.
- `drafting.mark(sched, pub, xset) -> str`: the hash for `drafted` (the job works it out on `applied(...)` and gives it to the step), over papers, `suggested`, `given`, `wishes`, days, dates, levels, classes, `times` without `report`, access, the arrive and stay rules, and who sits each paper.
- `drafting.Halt`: `stop()` may be called from another thread; it ends the solve at once.
- `drafting.need(sched, pub) -> str`: why drafting cannot run, or `""`: no students (`facts.NO_STUDENTS`'s first sentence), no papers (`"Add the papers first."`), no usual start times (`"Set the usual start times first."`).

**How it works (the parts the tests do not settle):**
1. An *item* is a paper, or all papers with one `together` text. Movable: papers with no full time, and suggested ones; never make-ups. A paper nobody sits is left as it is. An item with a fixed member (a make-up counts) may only go to that member's date and start;
   two fixed members at different times, or two members sharing a student: left out.
2. An item's places are each school day where all its levels sit × `day_starts`, inside the window with arrive, stay and extra time as `papers.findings` warns; then cut by `given`, by a date or start the paper already has alone, and by must-wishes. A paper's date alone becomes `given`.
3. CP-SAT: a Boolean per item and place, at most one each. Two items sharing a student may not take places on one day unless the later starts at least `min_break` after the earlier one's latest finish among the shared students. Students
   are grouped by the set of items they sit; per group and day at most `max_papers`, with fixed papers counted; a day already over the limit takes no more of them. `apart` musts forbid pairs of places.
4. First solve, up to three quarters of `seconds`, one weighted sum, each weight larger than all below it can add up to: items placed; if-possible wishes broken; suggested papers moved (left out for `another`); students with two or more papers in a day.
   Hint: where the papers are now. Second solve, the rest of the time: the first result held, minimise the sum of students × minutes × day number, so large papers come early.
   `num_workers = 1`, `random_seed = 1`; for `another` the seed comes from `drafted` and the present arrangement of the suggested papers is forbidden.
5. Any item still out that fits somewhere goes in its first such place. Then `findings` are compared by text (`Counter`): the exam with the draft in, against the exam **with every movable paper's time taken
   out**, never against the exam as it stood (a line holds a count, "3 students have 3 papers", so moving a suggested paper off a full day would read as a new line). A new line, or any broken must-wish on a movable paper, raises `Failed`.
6. `reasons` works out who is busy when once for the whole exam, then tries each place with plain sums (as `plan/facts._slots` does), never a whole check for each. Each place of the item gets the first of: outside the time, a clash, less than the break, too many that day, a must-wish. The sentence counts them: `"At 9 of 14 starts its students have another paper; at 5 they would have 3 papers that day."`
   No place at all: `"Sec 3 has no exam day it can be on."`, `"It is longer than the exam time of every day it can be on."`, or `"The wish “…” leaves no day for it."`. Nobody: the fixed sentence above.
   `help` is the first of these that gives it a place with everything else where it is: `"One more paper a day would make room."`, `"A 10-minute break would make room."`, `"One more exam day, Fri 9 Oct, would make room."`, else `""`.

- [ ] **Step 1: write the failing tests:**

```python
def judge(s, got):          # used by every test: against the exam with only its fixed times, nothing new is said and nothing fixed has moved
    after, bare = D.applied(s, got), only_fixed(s)
    new = Counter(f["text"] for f in P.findings(after, m, CAL)) - Counter(f["text"] for f in P.findings(bare, m, CAL))
    assert not new, new
    assert all(b == a for b, a in zip(s["papers"], after["papers"]) if fixed(s, b))
    assert not [b for b in W.broken(after, m, CAL) if b["must"] and any(not fixed(s, p) for p in named(after, b["papers"]))]
    return after

def every_paper_gets_a_time_and_a_second_press_changes_nothing():
    a = judge(s, D.draft(s, pub, CAL, XS)); assert all(p["date"] and p["start"] for p in a["papers"])
    assert D.draft(dict(a, drafted=D.mark(a, pub, XS)), pub, CAL, XS)["same"]
    b = judge(a, D.draft(a, pub, CAL, XS, another=True)); assert times(b) != times(a)

def a_big_school_with_extra_time_and_part_days_is_placed_in_time():
    pub, s = F.big_pub(); t = time.time(); got = D.draft(s, pub, CAL, XS, seconds=6)
    judge(s, got); assert got["placed"] == len(s["papers"]) and time.time() - t < 9

def a_date_with_no_start_keeps_its_date_however_often():             # Review focus 1
    # "a" has the date 2026-10-07 and no start
    one = judge(s, D.draft(s, pub, CAL, XS)); a = one["papers"][0]
    assert a["date"] == "2026-10-07" and a["start"] in ("08:00", "10:30") and "a" in one["suggested"]
    assert one["given"] == {"a": dict(date="2026-10-07", start=None)}
    two = judge(one, D.draft(one, pub, CAL, XS, another=True)); assert two["papers"][0]["date"] == "2026-10-07"

def fixed_papers_that_break_the_rules_do_not_stop_it():              # Review focus 2
    # all of Sec 3; fixed on Mon: "a" and "b" both 08:00 (a clash), "c" 10:30 (three that day). "d" is suggested on Mon 13:00 (four), "e" has no time
    after = judge(s, D.draft(s, pub, CAL, XS)); by = {p["id"]: p for p in after["papers"]}
    assert [by[i]["date"] for i in "abc"] == ["2026-10-05"] * 3
    assert by["d"]["date"] not in (None, "2026-10-05") and by["e"]["date"] not in (None, "2026-10-05")

def a_group_follows_its_fixed_member_or_stays_out():                 # Review focus 4
    # "a" (Sec 3 Art, fixed 2026-10-06 10:30) and "b" (Sec 4 Art) share "Art"; 10:30 is not a usual start here
    assert D.draft(s, pub, CAL, XS)["times"]["b"] == ("2026-10-06", "10:30")
    s["papers"].append(sec4_fixed_paper("2026-10-06", "10:30"))      # b's students now have another paper then
    got = D.draft(s, pub, CAL, XS); assert "b" not in got["times"] and "b" in D.reasons(s, pub, CAL, XS)
    # the same with "a" a make-up paper: with a time, "b" follows it; with none, "b" is placed freely, and "a" is never in times or out

def wishes_that_must_hold_hold_and_the_others_are_kept_where_they_can():   # one test per kind; an if-possible one that cannot hold still leaves the paper placed
def after_a_wish_only_what_must_move_moves():                        # "not on Monday" for one paper: the others with a free choice stay
def what_does_not_fit_says_why_and_what_would_help():                # 1 day, 1 start, 3 subjects of one class: 2 out; "why" counts clashes; "help" names one more day
def a_paper_nobody_sits_is_left_and_named():
def stop_ends_it_at_once():                                          # halt.stop() from a thread after 0.5 s on the big school: back within 1 s, stopped is True
```

- [ ] **Step 2:** run `tests/test_drafting.py`; expect an import failure. **Step 3:** write it. Keep the file under 400 lines; when it grows past that, `reasons` moves to `exams/drafting_why.py`.
- [ ] **Step 4:** run it again; it passes in under a minute. Then once, not in the suite: 100 random small exams through `judge` with `seconds=1`.
- [ ] **Step 5:** commit `feat(exams): draft the times of the papers that have none`.

---

### Task 5: the calendar as data, and its routes

**Files:** create `plan/board.py`, `plan/draftjob.py`, `plan/boardweb.py`; modify `plan/web.py` (`start`, `init`), `app.py` (`plan_web.init`, import `plan.boardweb` before the blueprint is registered); test `tests/test_exam_board.py`, `tests/test_routes.py`, `tests/test_plan.py`.

**Produces:**
- `board.view(sched, pub, cal, xset, today) -> dict`:
  `exam` (id, name, kind, status label, rev, start, end, link), `levels`, `days` (`date, nice, school, whole, window, levels, starts`: `day_starts` and every start in use that day, in order), `papers` (`id, label, level, subject, paper, minutes, date, start, end, suggested,
  makeup, together, count, colour, why`), `waiting` (`{paper id: dict(why, help)}` from `drafting.reasons`), `wishes` (`id, text, must, none`), `together` (`name, text`), `starts`, `checks` (errors, warnings), `can` (`change`, `draft`, and the sentence for each that is off).
- A placed paper's `colour`: `red` when it is in an error, `amber` in a warning or a broken must-wish, else `""`; `why` its first such line, and "and 2 more" when there are.
- `board.spots(sched, pub, cal, xset, paper_id) -> list[dict(date, start, colour, why)]` for every row of every school day its level sits: the colour and reason
  the card itself would have in `view` once it and its partners were put there (`green` where the card has none). A place on a day that already has a warning about this paper's students is amber, though the move adds no line.
- `draftjob.start(owner, env, exam, another)`, `state(owner, exam) -> dict(state, text)` (`none`, `working`, `done`, `failed`), `stop(owner, exam)`. One runs on the whole server; another: `"Another draft is being worked out. Try again in a moment."` It solves on a
  copy with no lock (through the module's `DRAFT`, which is `drafting.draft`; tests put a stand-in), then runs the `draft` step with the revision it read, pushes it for Undo and tells the talks. Changed meanwhile: `"The exam was changed while the draft was being worked out, so nothing was put in. Press Draft the rest again."`
  `Failed`: `"Drafting did not work, and nothing was changed. Place the papers by hand, or try again."` Done: `"Gave 5 papers a time. 1 has none yet."` Stopped: `"Stopped. Nothing was changed."` Same: `"Nothing changed since the last draft. Try another gives a different one."`

| Route (all under `/api/plan/exams`) | Body | Runs |
|---|---|---|
| `POST ""` | `kind, name, levels, classes, start, end` | the `start` step by hand; answers `{exam: id}` |
| `GET /<id>/board` | | `view`, with `undo` (the top step's text or null) and `draft` (the job's state) |
| `GET /<id>/spots/<paper>` | | `spots` |
| `POST /<id>/move`, `/agree`, `/together`, `/wishes`, `/starts`, `/fill` | that action's `args` | the step; answers the board |
| `POST /<id>/undo` | | `undo.back`; answers the board and `said` |
| `POST /<id>/draft`, `GET /<id>/draft`, `POST /<id>/draft/stop` | `another` | the job |

`GET /api/plan/start` answers without an AI too (`enabled: false`), and gives `levels` and `classes` for the form. All other talk routes stay 404 without one.

- [ ] **Step 1: write the failing tests:**

```python
def the_places_are_what_the_whole_check_would_say():
    # English fixed Mon 08:00 to 09:00; Mathematics (same 60 students) picked up; starts 08:00, 09:10, 10:30
    at = {(x["date"], x["start"]): x for x in B.spots(s, pub, CAL, XS, "b")}
    assert at["2026-10-05", "08:00"]["colour"] == "red" and "at the same time" in at["2026-10-05", "08:00"]["why"]
    assert at["2026-10-05", "09:10"]["colour"] == "amber" and "less than 20 minutes" in at["2026-10-05", "09:10"]["why"]
    assert at["2026-10-05", "10:30"]["colour"] == "green"
    # and for 50 random exams with wishes, every place: put the paper there with the move step; view's colour and why for that card are the spot's

def a_filled_exam_with_nothing_timed_opens_quickly():
    pub, s = F.big_pub(); t = time.time(); B.view(s, pub, CAL, XS, TODAY); assert time.time() - t < 1

def a_draft_that_meets_a_change_puts_nothing_in():        # Review focus 3; J.DRAFT is a stand-in that waits for go.set()
    J.start("p:1", env, ex, False); env.by_hand(ex, edit=lambda s: s["papers"][0].update(date="2026-10-07", start="08:00"))
    was = env.load(ex); go.set(); wait_done("p:1", ex)
    assert J.state("p:1", ex) == dict(state="failed", text="The exam was changed while the draft was being worked out, so nothing was put in. Press Draft the rest again.")
    assert env.load(ex) == was and U.top("p:1", ex) is None
def one_draft_at_a_time_and_undo_takes_it_back_whole():
def the_routes_need_the_exam_right_and_no_ai():           # every route above: 200 with AI off for the exam committee; 403 for a teacher; 401 signed out
def an_exam_on_the_main_site_is_read_only():              # view.can.change is False with steps' sentence; every POST 400 with it, nothing saved
def odd_bodies_get_a_sentence():                          # not JSON, a list, wrong types, an unknown paper, a wish of 10,000 characters: 400, never 500
```

- [ ] **Step 2:** run; expect failures. **Step 3:** write it. `spots` and `view` work out who sits each paper once.
- [ ] **Step 4:** add the endpoints to the maps in `tests/test_routes.py`; change the `W_ROUTES` test in `test_plan.py` so `/api/plan/start` answers 200 with `enabled` false. Run `test_exam_board.py`, `test_routes.py`, `test_plan.py`; all pass.
  Time `spots` on the big school: under 1 second.
- [ ] **Step 5:** commit `feat(exams): the calendar's routes, with or without an AI`.

---

### Task 6: the calendar on the page

**Files:** create `static/exam-board-core.js`, `static/exam-board.js`, `static/exam-board.css`; test `tests/exam_board.test.js`.

**Consumes:** Task 5's routes; `static/schooltime.js` for times ("8.00").

**Produces:** `ExamBoard.open(el, examId, opts)` with `opts.changed()` called after each change; `reload()`; `close()`. In the core file (also a Node module): `gridHTML(view, picked, spots)`, `cardHTML(paper)`, `waitingHTML(view)`, `sideHTML(view)`, `panelHTML(view, id)`, `targets(view, paper)`.

- Days down the side, a row per start, levels across; a level that does not sit that day is grey, a day with no school is one grey line with "No school".
- Cards: solid when fixed, dashed with "suggested" when not; label, times, and the reason when red or amber. Make-up papers say "make-up".
- Above the grid: **No time yet** with its reasons; a paper with a date only sits under its day as **No start yet**.
- Pressing a card opens its panel: date, exact start, length, sits with, **Agreed**, **Take out**; and its places light up, each with its colour, its word (Fits, Warning, Clash) and its reason, never by colour alone.
- Placing: drag with a mouse, pen or finger; or choose a card, then press a place; or Tab and Enter. Esc lets go. On a finger, a card must be chosen before it drags, so the page still scrolls (as `static/planner.js`).
- The card moves at once; when the server refuses, it goes back and the sentence shows. One change is sent at a time. A `was` refusal reloads the board.
- Undo also on Cmd/Ctrl+Z outside text boxes. Its tooltip is the step's own words.
- Everything from the server goes through `esc`.

- [ ] **Step 1: write the failing tests** (Node, made-up view): a card in its own level and row and in no other; dashed only when suggested; a script tag in a subject, a wish and a reason comes out escaped; a paper with a date only under its day;
  `targets` gives no place on a day its level does not sit; each place has its word as well as its colour; a read-only view has no button that changes anything; a refused move puts the card back (with a stand-in `fetch`).
- [ ] **Step 2:** run `node tests/exam_board.test.js`; expect a missing file. **Step 3:** write it. **Step 4:** run it; it passes.
- [ ] **Step 5:** commit `feat(exams): the exam as a calendar you can drag`.

---

### Task 7: drafting, start times and wishes on the page

**Files:** modify `static/exam-board-core.js`, `exam-board.js`, `exam-board.css`; test `tests/exam_board.test.js`.

- The bar: name, status and dates; **Undo**, **Draft the rest**, **Make seats and duties** (opens `/exams/<id>#schedule`), **All details** (opens `/exams/<id>`). After a draft, **Try another** beside it.
- While drafting: "Working out the times…" and **Stop**; the page asks once a second, the calendar can be read and not changed. Then the job's sentence, and "The app did not look at seats: you will know after Make."
- With `can.draft` off, the button is off and its reason is under it.
- Beside the calendar: **Usual start times** (each with ✕, and Add); **Wishes** in plain words with ✕, "no such paper now" where `none`, and the "sits together" lines; **Add a wish**: a short form with the choices of Task 2 and Sit together, for a paper, a subject or a level, and "Must" or "If possible" (first);
  **Papers**: Fill from the subjects, and links to upload a list and to set the days on the exam page (`#papers`, `#when`).

- [ ] **Step 1: write the failing tests:** the form for each kind sends exactly that kind's keys; ✕ sends the wish's id; Draft is off with its reason when there are no students; polling stops at `done`, `failed` and when the board is closed; Try another shows only when `draft` was done and papers are suggested.
- [ ] **Step 2:** run; expect failures. **Step 3:** write it. **Step 4:** run; it passes.
- [ ] **Step 5:** commit `feat(exams): draft the rest, start times and wishes on the calendar`.

---

### Task 8: the Exam planner page and the way in

**Files:** modify `static/plan.html`, `static/plan.js`, `static/exams.js`, `app.py` (`TILES`, `_tiles`, `_bar_subs`, comments), `README.md`; tests `plan.test.js`, `exams.test.js`, `topbar.test.js`, `test_topbar.py`, `test_routes.py`, `test_plan.py`.

- The page, tile and tab are called **Exam planner** ("Plan an exam or a common test on a calendar"), and are there with or without an AI. The chat's own heading stays **Plan with AI**.
- `/plan`: the cards **Answer a few questions** (with an AI only; opens a talk) and **Fill it in myself** (a form: exam or common test, name, levels or classes, dates; then the calendar). Below, **Carry on** with each draft.
- `/plan?exam=<id>`: the calendar on the left; the chat on the right with "Filled in so far" folded under it as **Still to do**. On a phone the chat folds below. Without an AI the chat is not there and Still to do is.
- The address stays `/plan?exam=<id>`. A talk is opened by the first message, not by looking. The tab remembers its talk with its exam (`{id, exam}`), and opens it again only for that exam. A talk that starts an exam brings up its calendar and that address.
- After each step of the talk the calendar reloads; after each hand change the talk's checklist does.
- `exams.js`: a draft or withdrawn exam in the list opens the calendar, all others the exam page as now; **New exam or test** opens `/plan` and the old form goes; an exam's head says "Open in the exam planner", with or without an AI.
- `README.md`: a short section on the exam planner.

- [ ] **Step 1: write the failing tests** for the points above, changing the tests that pin the old name, the hidden tile (`test_routes.py`, `test_topbar.py`), the address and the new-exam form (`exams.test.js`).
- [ ] **Step 2:** run them; expect failures. **Step 3:** write it. **Step 4:** run the six test files; all pass.
- [ ] **Step 5:** commit `feat(exams): the Exam planner page, with or without an AI`.

---

### Task 9: the whole thing, tried

- [ ] **Step 1:** run every test file in `tests/` (Python and Node), in parallel groups that do not overload the machine. Known on this Mac: `test_relief_telegram.py`'s sweep check is slow, and `test_specials_store.py` and `test_rooms.py` miss time limits only under load; run those alone.
- [ ] **Step 2:** run the app locally on made-up data and go through it in a browser, with the AI off and then with the stand-in (`TYPED_REQUEST_MODEL=mock`): a new exam by hand; fill; start times; three wishes; draft; drag to green, amber and red; Undo to the start; a date with no start; Try another;
  Stop; a phone width by touch; the keyboard alone; two browsers on one exam; All details and Make.
- [ ] **Step 3:** time a draft of the big made-up school while another request loads pages, and write down both. The live server's own speed stays unknown until it is there; say so.
- [ ] **Step 4:** search the whole diff from `origin/main` for real names. One fresh reviewer reads the whole branch against the design; fix what is found.
- [ ] **Step 5:** write `docs/superpowers/plans/2026-12-31-exam-planner-stage-1-notes.md` (what differs from this plan and why), commit, and report to the lead. Pushing, merging and going live wait for the lead's word.
