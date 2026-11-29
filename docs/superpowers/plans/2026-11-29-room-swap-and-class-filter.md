# Step 8 Rooms list: Level and Class filters, and Venue swap — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In step 8's Rooms list, Level and Class drop-downs that narrow the list, and a Venue swap button that trades the rooms of two rows (TG or class lesson) wherever they meet at the same time, saved with the other waiting changes because the server now judges waiting changes together.

**Architecture:** `static/rooms.js` (pure, node-tested) gains the class filter and the swap's sums; `static/app.js` gains the two drop-downs, the Venue swap button and its chooser line. On the server, `draft.rooms` keeps its request and answer but judges in rounds with the changing rows taken out of the room index only (`fixes.Busy.unroom`), then repeated last passes, so swaps and rotations are made in one Save.

**Tech Stack:** Python 3 / Flask (`draft.py`, `fixes.py`), plain browser JavaScript (`static/*.js`, no build step), plain-assert tests (`.venv/bin/python tests/x.py`, `node tests/x.test.js`).

**Spec:** `docs/superpowers/specs/2026-11-29-room-swap-and-class-filter-design.md`. Read it first; every task argues from it. It builds on `docs/superpowers/specs/2026-11-29-rooms-list-design.md` and the notes `docs/superpowers/plans/2026-11-29-rooms-list-notes.md`.

## Global Constraints

- Branch `room-swap`, worktree `~/Developer/tt-generator/tt-room-swap`, from main 03d9f67. `.venv` there is a link to the main checkout's (git-ignored).
- NEVER run `git stash`, `git stash pop` or `git checkout -- <file>`. To see a test fail on old code, write the test first. After each task the controller runs `git stash list` and expects the same entries as before the task.
- Never stop processes by name or pattern (`pkill`, `killall`); stop only processes you started, by PID.
- Every commit ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Committee right only; no new route (`POST /api/draft/rooms` keeps its request `{changes, stamp, save}` and answer `{made, refused: [{i, why}], same}`).
- Words on the page, exactly: `Level`, `All levels`, `Class`, `All classes`, `Venue swap`, `Swap rooms with`, `Choose a TG or class`, `{name} · {k} at the same time`, `No other TG or class has a lesson at the same time.`, `Cancel`; the toast `{A} ↔ {B}: {n} room changes waiting. Save changes to keep them.` (`1 room change` for one), with ` {k} left as they are: {who} has two rooms then.` added when some were left (`1 lesson left as it is` for one).
- Plain words in every sentence shown; no technical terms.
- `static/rooms.js` stays free of the DOM and in its ES5 style (`var`, `function`); it runs under node.
- No change to the published timetable, the setup, the board, or any other step.
- Never print or open the school's real setup or timetable in a browser; real-data checks print counts only.

## Review Focus

1. **A band's TG listed under several class headings** (List by Class): the chooser opens on every copy of the row, and a swap made from one copy shows in all, because the waiting list is keyed by lesson id and group. Pinned in Task 4's browser check.
2. **Two rows of one band lesson** (same lesson id, groups G1 and G2, same day and periods): they overlap, so each is a candidate for the other and the swap trades them. Pinned in Task 2 (`swap trades two rows of one band lesson`) and Task 3 (`test_a_band_swap_is_made`).
3. **A swap over lessons that already have waiting changes**: the shown (waiting) room is the one traded; a lesson swapped back to its saved room leaves the waiting list. Pinned in Task 2 (`swap trades the rooms the cells show`).
4. **A partner refused for a reason that is not a room** (a step 6 rule): both sides end red, each with a reason true after the Save (each names the other lesson still in the room; the rule itself is not named, a known limit for the notes). Pinned in Task 3 (`test_a_swap_whose_one_side_a_rule_refuses`).
5. **A lesson that already breaks "Only in venues"** swapping into another room outside the venues: made, as a single change is today. Pinned in Task 3 (`test_rules_keep_todays_meaning`).

---

### Task 1: Level and Class drop-downs

**Files:**
- Modify: `static/rooms.js` (`filter`, `byClass`; add `classesOf`)
- Modify: `static/app.js` (`rlNew`, `rlFit`, `rlShown`, `rlCtlHTML`, `rlBodyHTML`'s `byClass` call, the `change` listener near `if (el.id === "rlDay")`)
- Test: `tests/rooms.test.js`

**Interfaces:**
- Produces: `Rooms.classesOf(levels, level, cls) -> string[]` (`cls` set: `[cls]`; else `level` set: that level's classes in order; else `[]`). `Rooms.filter(list, f)` reads `f.classes` (array; empty or absent: any row). `Rooms.byClass(shown, levels, only)` (`only`: the same array; empty or absent: every class).
- Page state: `rlNew()` gains `level: ""`, `cls: ""`.

- [ ] **Step 1: Write the failing tests** in `tests/rooms.test.js`, using the file's `board()` (levels Sec 3: 3A, 3B; Sec 4: 4A):

```js
t("classesOf: a class, a level, or none", () => {
  const lv = board().levels;
  assert.deepStrictEqual(Rooms.classesOf(lv, "", ""), []);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 3", ""), ["3A", "3B"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 3", "3B"), ["3B"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "", "4A"), ["4A"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 9", ""), []);
});
t("filter: classes, with the other filters", () => {
  const tgs = Rooms.tgs(board());
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["3B"] })).map(s => s.tg.name), ["3-CHEM-1", "3-PHY-1"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["3A", "3B"], dept: "Maths" })).map(s => s.tg.name), ["3A MA"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["4A"] })).map(s => s.tg.name), ["4A ART"]);
  assert.strictEqual(Rooms.filter(tgs, F({ classes: [] })).length, 4);
});
t("byClass: only the chosen classes get a heading", () => {
  const b = board(), shown = Rooms.filter(Rooms.tgs(b), F({ classes: ["3B"] }));
  assert.deepStrictEqual(Rooms.byClass(shown, b.levels, ["3B"]).map(g => g.cls), ["3B"]);
  assert.deepStrictEqual(Rooms.byClass(shown, b.levels).map(g => g.cls), ["3A", "3B"]);
});
```

- [ ] **Step 2: Run** `node tests/rooms.test.js` — expect `FAILED: classesOf: a class, a level, or none` (`Rooms.classesOf is not a function`).

- [ ] **Step 3: Implement** `classesOf`, the `f.classes` test in `filter` (a row passes when one of `tg.classes` is in it), and `only` in `byClass` (keep a class's heading only when `only` is empty or holds it). Export `classesOf`.

- [ ] **Step 4: Run** `node tests/rooms.test.js` — expect `rooms.test.js: … passed` with every earlier test still passing.

- [ ] **Step 5: The page.** In `rlCtlHTML`, after Teacher: `<label>Level <select id="rlLevel">` ("All levels" then each `d.levels[i].level`) and `<label>Class <select id="rlCls">` ("All classes" then, with a level chosen, its classes; with All levels, every class under an `<optgroup label="{level}">` per level). `rlShown` passes `classes: Rooms.classesOf(d.levels, L.level, L.cls)`; `rlBodyHTML` passes the same array to `byClass`. `rlFit`: a level not in `d.levels` → `""`; a class not in `classesOf(d.levels, L.level, "")` (or in no level when Level is All) → `""`. In the `change` listener: `rlLevel` sets `L.level`, puts `L.cls` back to `""` when the new level does not hold it, rebuilds `#rlCls`'s options in place, then `rlDraw(false)`; `rlCls` sets `L.cls`, then `rlDraw(false)`. Department is never changed by either.

- [ ] **Step 6: Check** `node --check static/app.js` (no output) and `node tests/board.test.js` (passes).

- [ ] **Step 7: Commit**

```bash
git add static/rooms.js static/app.js tests/rooms.test.js
git commit -m "feat: step 8 Rooms list: Level and Class drop-downs"
```

---

### Task 2: The swap's sums

**Files:**
- Modify: `static/rooms.js` (add `overlaps`, `swap`, `swapCands`)
- Test: `tests/rooms.test.js`

**Interfaces:**
- Consumes: `Rooms.tgs` rows (`{key, name, dept, classes, lessons: [{id, group, d, p, n, room, placed}]}`), `Rooms.want(wait, lesson, room)` (replaces a lesson's entry; none when it is its saved room), wait entries `{id, group, room, was}`.
- Produces:
  - `Rooms.overlaps(a, b) -> bool`: both placed, same `d`, periods `[p, p+n)` intersect.
  - `Rooms.swap(wait, shownA, B) -> {wait, n, left, who}`: `shownA` the clicked row's shown lessons (from `filter`), `B` a row of `tgs`. `wait` the new waiting list; `n` how many lessons were given a new room; `left` how many lessons were left as they are; `who` `"A"` or `"B"` (the side showing two or more rooms in a left group; `"B"` when both; `""` when `left` is 0).
  - `Rooms.swapCands(all, A, shownA, wait) -> [{key, name, dept, k}]`: every row of `all` but `A` whose `swap(wait, shownA, row).n > 0`; `k` = how many of `shownA`'s placed lessons overlap a lesson of that row. Order: `A.dept` first, then the other departments in `Rooms.depts` order ("" last as "No department"); inside a department, larger `k` first, then the order of `all`.

The shown room of a lesson is its waiting entry's room when it has one, else its own room (`""` for none). The swap's groups:

```
lessons = A's placed shownA lessons + B's placed lessons overlapping any of them
groups  = connected components of "overlaps" between an A lesson and a B lesson
for each group: RA = set of A-side shown rooms, RB = set of B-side shown rooms
  |RA| == 1 and |RB| == 1: each A lesson -> the one RB room, each B lesson -> the one RA room (via want; n counts those whose shown room differs)
  else: left += lessons in the group (both sides); who = side(s) with two or more rooms
```

- [ ] **Step 1: Write the failing tests** in `tests/rooms.test.js` with a small board of their own, built with the file's `row` and `card` helpers (fixtures may clash; only times and rooms matter here):

```js
const sb = () => ({
  days: ["Mon", "Tue"], NP: 8, levels: [{ level: "Sec 4", classes: ["4A", "4B", "4C"] }], teachers: [], rooms: [],
  subjects: { English: ["EL", 1, "EL"], Art: ["ART", 2, "Art"], Maths: ["MA", 3, "Maths"] },
  cards: [
    card(10, 0, 1, 2, ["4A", "4B"], [row("A1", "English", [], "R1", "G:A1"), row("A2", "English", [], "R2", "G:A2")]),   // one band lesson, two rows
    card(11, 0, 1, 1, ["4C"], [row("Entire Class", "Art", [], "R3", "C:4C:Art")]),
    card(12, 0, 4, 2, ["4A"], [row("D", "English", [], "R4", "G:D")]),                                                  // a double ...
    card(13, 0, 4, 1, ["4B"], [row("Entire Class", "Maths", [], "R5", "C:4B:Maths")]),                                // ... against two singles in two rooms
    card(14, 0, 5, 1, ["4B"], [row("Entire Class", "Maths", [], "R6", "C:4B:Maths")]),
    card(15, 1, 6, 1, ["4A"], [row("A1", "English", [], "R1", "G:A1")]),                                              // Tue: A1 again ...
    card(17, 1, 6, 1, ["4C"], [row("Entire Class", "Art", [], "R7", "C:4C:Art")]),                                    // ... with 4C Art then
    card(18, 0, 2, 1, ["4C"], [row("Entire Class", "Maths", [], "R1", "C:4C:Maths")]),                               // in A1's room at a shared time: nothing to trade
    card(19, 0, 7, 1, ["4C"], [row("Entire Class", "Maths", [], "", "C:4C:Maths")])
  ],
  unplaced: [Object.assign(card(16, null, null, 1, ["4A"], [row("A2", "English", [], "R2", "G:A2")]), { d: null, p: null })]
});
const TG = (all, k) => all.find(x => x.key === k), SH = (all, k, f) => Rooms.filter(all, F(f || {})).find(s => s.tg.key === k).lessons;
const W = r => r.wait.map(w => [w.id, w.group, w.room, w.was]).sort();

t("overlaps: same day, shared period, both placed", () => {
  const L = TG(Rooms.tgs(sb()), "G:D").lessons[0], M = Rooms.tgs(sb());
  assert.strictEqual(Rooms.overlaps(L, TG(M, "C:4B:Maths").lessons[1]), true);    // p4-5 against p5
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[0], TG(M, "C:4C:Art").lessons[0]), true);
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[0], L), false);       // p1-2 against p4-5
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[1], TG(M, "C:4C:Art").lessons[0]), false);   // Tue against Mon
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A2").lessons[1], TG(M, "G:A1").lessons[0]), false);       // not placed
});
t("swap trades two rows of one band lesson", () => {
  const all = Rooms.tgs(sb()), r = Rooms.swap([], SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual(W(r), [[10, "A1", "R2", "R1"], [10, "A2", "R1", "R2"]]);   // id 15 (no A2 then) and id 16 (not placed) untouched
  assert.deepStrictEqual([r.n, r.left, r.who], [2, 0, ""]);
});
t("swap: a double against two singles in two rooms is left, both sides", () => {
  const all = Rooms.tgs(sb()), r = Rooms.swap([], SH(all, "G:D"), TG(all, "C:4B:Maths"));
  assert.deepStrictEqual([r.wait, r.n, r.left, r.who], [[], 0, 3, "B"]);
});
t("swap: No room on one side gives the other No room there", () => {
  const b = sb(); b.cards.push(card(20, 0, 7, 1, ["4A"], [row("D", "English", [], "R4", "G:D")]));
  const all = Rooms.tgs(b), r = Rooms.swap([], SH(all, "G:D").filter(l => l.id === 20), TG(all, "C:4C:Maths"));
  assert.deepStrictEqual(W(r), [[19, "Entire Class", "R4", ""], [20, "D", "", "R4"]]);
});
t("swap trades the rooms the cells show, and a lesson back in its saved room leaves the list", () => {
  const all = Rooms.tgs(sb()), A1 = TG(all, "G:A1").lessons[0];
  const r = Rooms.swap([{ id: 10, group: "A1", room: "R9", was: "R1" }], SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual(W(r), [[10, "A1", "R2", "R1"], [10, "A2", "R9", "R2"]]);
  const back = Rooms.swap(Rooms.swap([], SH(all, "G:A1"), TG(all, "G:A2")).wait, SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual([back.wait, back.n], [[], 2]);
  assert.strictEqual(A1.room, "R1");   // inputs unchanged
});
t("swap with Day chosen: only the shown lessons of A count", () => {
  const all = Rooms.tgs(sb());
  assert.deepStrictEqual(W(Rooms.swap([], SH(all, "G:A1"), TG(all, "C:4C:Art"))), [[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"], [15, "A1", "R7", "R1"], [17, "Entire Class", "R1", "R7"]]);
  assert.deepStrictEqual(W(Rooms.swap([], SH(all, "G:A1", { day: 0 }), TG(all, "C:4C:Art"))), [[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"]]);
});
t("swapCands: own department first, most shared first, nothing-to-trade rows left out", () => {
  const all = Rooms.tgs(sb()), A = TG(all, "G:A1");
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1"), []).map(c => [c.key, c.k]), [["G:A2", 1], ["C:4C:Art", 2]]);   // not C:4C:Maths (R1 already), not G:D, not A
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1", { day: 1 }), []).map(c => [c.key, c.k]), [["C:4C:Art", 1]]);
});
```

- [ ] **Step 2: Run** `node tests/rooms.test.js` — expect `FAILED: overlaps: …` (`Rooms.overlaps is not a function`).

- [ ] **Step 3: Implement** `overlaps`, `swap`, `swapCands` in `static/rooms.js` (ES5), and export them. `swap` never changes its inputs.

- [ ] **Step 4: Run** `node tests/rooms.test.js` — expect every test passing.

- [ ] **Step 5: Commit**

```bash
git add static/rooms.js tests/rooms.test.js
git commit -m "feat: step 8 Rooms list: the sums of a venue swap"
```

---

### Task 3: The server judges waiting changes together

**Files:**
- Modify: `fixes.py` (`Busy`: add `unroom`)
- Modify: `draft.py` (`rooms`: the judging part only)
- Modify: `docs/superpowers/plans/2026-11-29-rooms-list-notes.md` (call 13: now made in one Save, with this branch's name)
- Test: `tests/test_rooms.py`

**Interfaces:**
- Produces: `Busy.unroom(self, x) -> None`: takes row `x` out of the index of rooms for every period of it (`self.at["r", s, d, q]` for each single room `s` of `x["room"]`); `x["room"]` is not changed. A later `reroom(x, was)` with `was` its saved room then puts it in its new room (the removal of `was` finds nothing, as now).
- `draft.rooms(changes, stamp=None, save=False)`: same signature, same refusals of the whole request, same `same`, same batch write. `made` lists indexes in the order the changes were put in (round order, then last-pass order). `refused[i].why` is the judgement of the final last pass.

The judging (spec Part 3), on deep copies of the saved lessons and pool, a fresh `fixes._ctx` per round:

```
held = set()
loop (round):
    lessons, pool, ctx = fresh copies and index
    for each changing placed row with a change not in held (and not same): ctx.busy.unroom(row)   # index only: the rules still see the saved room
    made_round, refused_new = [], []
    for i in order sent, i not in held and not same:
        judge on (lessons, pool, ctx); "na" refuses the whole request (ValueError, as today)
        "no" -> refused_new; else apply_one + busy.reroom(row, was) + drop ctx memo except "depts" (as today); made_round.append(i)
    if not refused_new: break
    held |= refused_new
made = made_round
repeat (last pass) until it makes nothing:
    for i in held, order sent: judge on the round's lessons/ctx; ok/prefer -> apply, reroom, made.append(i), held.discard(i); "no" -> why[i]
refused = [dict(i=i, why=why[i]) for i in sorted(held)]
```

A row with several changes in the list (the page never sends that; `test_a_room_change_meets_the_rules_that_read_rooms` does) is taken out while any of its changes is not held, and its changes are judged in order like any others. Keep `ROOMS_MAX`, `NOTHING_TO_CHANGE`, the stamp check and the write exactly as they are.

- [ ] **Step 1: Write the failing tests** in `tests/test_rooms.py` (helpers `fresh`, `ch`, `room_of`, `with_rules`, `at_l1` exist). Rows at one time need different classes and no shared teacher: `LEVEL` (P1 in the primary sample) has three classes and lesson periods `L1`, `L1+1`, `L1+2` on `DAYS[0]`; give rows no teachers when a test needs three at once.

```python
def test_a_swap_is_made_in_one_save():   # a in R0, b in R1, same time: [a->R1, b->R0]: dry run made [0, 1]; save: rooms traded, one batch, Undo puts both back
def test_a_band_swap_is_made():          # lesson 3's G1 (give it R3) and G2 (R4): [G1->R4, G2->R3] made [0, 1]
def test_three_rooms_rotate():           # a R0, b R1, c R2 at one time: [a->R1, b->R2, c->R0] made [0, 1, 2]
def test_a_change_freed_by_a_later_one_is_made():   # [a->R1 (b is in R1), b->R2]: made [0, 1] (today: 0 refused)
def test_a_swap_whose_one_side_a_rule_refuses():    # with_rules Room R0 "Not available" at L1: [a->R1, b->R0]: made [], nothing written; the reasons are the final pass's,
    # true of the saved draft and equal to what a forced fix is checked against: i 0 why starts with R1 (b is still there), i 1 why starts with R0 (a is still there)
def test_the_last_pass_makes_a_held_one():
    # day DAYS[0], two adjacent lesson periods P, P+1 of LEVEL: Z double P..P+1 in R5 -> R3; X P in R1 -> R2; Y P in R2 -> R3; W P+1 in R3 -> R4; V P+1 in R4 unchanged
    # draft.rooms([Z->R3, X->R2, Y->R3, W->R4], save=True): made == [2, 1]; sorted refused i == [0, 3]; refused 3 why starts with R4; X in R2, Y in R3, Z in R5, W in R3
def test_rules_keep_todays_meaning():
    # with_rules "Only in venues" Must for SUBJ at L1, venues R2, R3; a (SUBJ) in R0, b (SUBJ2) in R1, same time: [a->R1, b->R0] made [0, 1]
```

Write each in full with exact asserts; keep every existing test unchanged (`test_changes_are_judged_in_order`, `test_three_hundred_changes_are_judged_quickly` with its 2.0 s limit, `test_a_combined_venue_is_busy_in_its_rooms` included).

- [ ] **Step 2: Run** `.venv/bin/python tests/test_rooms.py` — expect an `AssertionError` in `test_a_swap_is_made_in_one_save` (today both sides are refused: made `[]`).

- [ ] **Step 3: Implement** `Busy.unroom` in `fixes.py` and the rounds and last passes in `draft.rooms` as above (a helper `_rooms_judge(m, spec, days, pool, fl) -> (made, refused, same, lessons, pool, mf, texts)` keeps `rooms` short).

- [ ] **Step 4: Run** `.venv/bin/python tests/test_rooms.py` — expect `test_rooms: N passed` and the printed `300 changes judged in …s` under 2.0.

- [ ] **Step 5: Run the suites that judge fixes:** `.venv/bin/python tests/test_fixes.py`, `.venv/bin/python tests/test_helper.py`, `.venv/bin/python tests/smoke.py` — each ends with its passed line.

- [ ] **Step 6: Update the notes' call 13** in `docs/superpowers/plans/2026-11-29-rooms-list-notes.md`: "Changes are judged together since branch room-swap: a swap or a rotation is made in one Save."

- [ ] **Step 7: Commit**

```bash
git add fixes.py draft.py tests/test_rooms.py docs/superpowers/plans/2026-11-29-rooms-list-notes.md
git commit -m "feat: the Rooms list's changes are judged together, so rooms can be swapped in one Save"
```

---

### Task 4: The Venue swap button and its chooser

**Files:**
- Modify: `static/app.js` (`rlNew`, `rlRowHTML`, the click handler near `if (d.rlteach !== undefined)`, the `change` listener, an Escape key handler)
- Modify: `static/style.css` (the chooser line, within the list's look)

**Interfaces:**
- Consumes: `Rooms.swapCands`, `Rooms.swap` (Task 2), `rlWaitSet(next)`, `RL.shown` (each `{tg, lessons}`), `RL.all`, `toast`, `FX.busy`.
- Page state: `rlNew()` gains `swap: null` (the key of the row whose chooser is open).

- [ ] **Step 1: The button.** In `rlRowHTML`, after the Change button: `<button data-rlswap="{key}" aria-label="Swap the rooms of {name} with another TG or class">Venue swap</button>`. A click sets `L.swap` to that key (or `null` when it was already open) and redraws with `rlDraw(true)`.

- [ ] **Step 2: The chooser line.** When `L.swap === t.key`, the row gets, under its name, `Swap rooms with <select data-rlswapto="{key}">` with a first option `Choose a TG or class` (value `__`) and `Rooms.swapCands(RL.all, t, s.lessons, L.wait)` as `<optgroup label="{dept or No department}">` of `<option value="{key}">{name} · {k} at the same time</option>`, then `<button data-rlswapx="1">Cancel</button>`; with no candidates, the sentence `No other TG or class has a lesson at the same time.` and Cancel. Disabled while `FX.busy`. Every copy of the row (List by Class) shows it.

- [ ] **Step 3: The swap.** On `change` of `data-rlswapto` (value not `__`): `r = Rooms.swap(L.wait, <the row's shown lessons>, <B from RL.all>)`; `L.swap = null`; `rlWaitSet(r.wait)`; `rlDraw(true)`; the toast as in Global Constraints (`{who}`: the name of the row `r.who` names). Cancel, Escape, and a Venue swap click on another row close it (`L.swap = null`, `rlDraw(true)`). A filter change keeps it open when the row is still shown (its candidates are worked out again in the draw).

- [ ] **Step 4: Check** `node --check static/app.js` (no output), `node tests/rooms.test.js` and `node tests/board.test.js` (pass).

- [ ] **Step 5: Browser check on the made-up secondary sample** (the controller names the scratch launch entry; real mouse clicks with `left_click`, one line per check saying which kind): Level and Class with List by TG and Class; Venue swap TG ↔ TG (two rows of one band), TG ↔ class, class ↔ class; a swap with Day chosen; a swap where one side turns red; Save changes (both made, one Changes entry); Undo (both back); Drop this change on one side; Cancel and Escape; every other control of the list still works (Set all, ticks, Change, Find).

- [ ] **Step 6: Commit**

```bash
git add static/app.js static/style.css
git commit -m "feat: step 8 Rooms list: the Venue swap button"
```

---

### Task 5: The Venue filter (spec Part 1b)

**Files:**
- Modify: `static/rooms.js` (`filter`)
- Modify: `static/app.js` (`rlNew`, `rlFit`, `rlShown`, `rlCtlHTML`, the `change` listener)
- Test: `tests/rooms.test.js`

**Interfaces:**
- `Rooms.filter(list, f)` reads `f.venue` (a room name; `""` or absent: any) and `f.parts` (the payload's `room_parts`: `{combined venue: [its rooms]}`; absent: none). A lesson passes when its saved room is `f.venue`, or is a combined venue whose parts include `f.venue`.
- Page state: `rlNew()` gains `venue: ""`.

- [ ] **Step 1: Write the failing tests** in `tests/rooms.test.js`, on the file's `board()` (LAB1 holds id 1's 3-CHEM-1 row and id 5; LAB2 holds id 1's 3-PHY-1 row; R1 holds id 3):

```js
t("filter: venue narrows lessons and rows", () => {
  const tgs = Rooms.tgs(board());
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "LAB1" })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3-CHEM-1", [5, 1]]]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "R1" })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3A MA", [3]]]);
  assert.strictEqual(Rooms.filter(tgs, F({ venue: "LAB1", noroom: true })).length, 0);
  assert.strictEqual(Rooms.filter(tgs, F({ venue: "" })).length, 4);
});
t("filter: a combined venue shows under each of its rooms", () => {
  const b = board(); b.cards.push(card(7, 0, 4, 1, ["3B"], [row("Entire Class", "Art", ["Mrs Ho"], "HALL", "C:3B:Art")]));
  const tgs = Rooms.tgs(b), parts = { HALL: ["LAB1", "LAB2"] };
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "LAB2", parts })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3-PHY-1", [1]], ["3B ART", [7]]]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "HALL", parts })).map(s => s.tg.name), ["3B ART"]);
});
```

- [ ] **Step 2: Run** `node tests/rooms.test.js` — expect `FAILED: filter: venue narrows lessons and rows`.

- [ ] **Step 3: Implement** the venue test in `filter`'s lesson test (beside the Day test).

- [ ] **Step 4: Run** `node tests/rooms.test.js` — all pass.

- [ ] **Step 5: The page.** In `rlCtlHTML`, after Class: `<label>Venue <select id="rlVenue">` with `All venues` then each group of `d.rooms` as `<optgroup label="{kind}">` (the "Not in the setup" group included). `rlShown` passes `venue: L.venue, parts: d.room_parts || {}`. `rlFit`: a venue in no group of `d.rooms` → `""`. The `change` listener: `rlVenue` sets `L.venue`, then `rlDraw(false)`. Words: `Venue`, `All venues`.

- [ ] **Step 6: Check** `node --check static/app.js` and `node tests/board.test.js`; in the browser on the scratch server: Venue alone, with Department, with Tick all shown and a room for every ticked lesson, with Venue swap.

- [ ] **Step 7: Commit**

```bash
git add static/rooms.js static/app.js tests/rooms.test.js
git commit -m "feat: step 8 Rooms list: a Venue filter"
```

---

## After the tasks (the controller)

- Whole-branch review on the most capable model, one fix wave, one re-review.
- Every suite, quick and `--full`, on the final code.
- Real setup and newest draft, counts only (spec's checks): every band pair's swap made by a dry run; a whole department re-roomed: no new room clashes, made count at least the old one-by-one count; timing of the largest department and of a 500-change list.
- A notes file beside this plan: rulings, the calls for the lead, what was not tried in a browser.
