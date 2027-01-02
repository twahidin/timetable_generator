# Stage 4: Plan with AI beside the special timetable planner

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. One fresh review of the whole branch at the end.

**Goal:** a teacher in charge describes a special day or gives its programme, and the activities go on the planner, with Take it back.

**Architecture:** `plan/talk.py` keeps the talks, the hiding and the limits for both planners; a talk may have a `desk` that gives its tools, first notes,
handler, view and undo. The special desk and its pure operations are new files. `app.py` gives an Env for one special timetable. The chat is its own
script beside `planner.js`, outside what that redraws.

**Spec:** `docs/superpowers/specs/2027-01-01-special-planner-with-ai-design.md`

## Global constraints

- Public repo: made-up names in code, tests, docs and commits. No test calls a real AI. Tests are plain-assert scripts.
- `tests/test_plan.py` and `tests/test_routes.py` stay green; `test_routes.py` changes only for the new routes, `test_plan.py` not at all.
- Lock order: specials, then exams. A talk's lock is never held while a step runs.
- No tool field, result, line or note holds a teacher's name except as a code, `people`, or `in_charge`.
- No push, merge or deploy without the lead's word.

## Review focus

1. A drag just before or during an answer: the drag is saved first, or nothing is sent; no change of the AI or the person is lost.
2. A teacher in charge with no exam right can use it; the shared code, a student and another teacher cannot, and learn nothing.
3. The right ends, or the record is deleted, while the AI works: no further read or write.
4. A talk of one planner used on the other's routes, or on another special timetable's: refused as lost.
5. A document whose cells hold orders to the AI, a student's name, or a teacher's name.
6. Take it back after the same activity was dragged, deleted, or changed by a later answer.

## Tasks

### 1. The save without a request
`app.py`: `_special_saved(sp, name, what, sync, by_=None)` holds the end of `_special_do` (save, history line, relief sync), called from there. `AppEnv._rights() -> set`
is taken out of `may()`. `SpecialEnv(snap, id)`: `may()`, `name`, `pub()`, `cal()`, `people()`, `today()`, `load()`, `others(sp)`, `free(sp, dates)`, `change(fn, words) -> (before, after)`.
History: `<name>, with Plan with AI`.
Tests (`tests/test_special_ai.py`): who may (in charge, Events committee, each of those refused); `change` runs on a plain thread with no request;
an approved one's relief sync runs; `tests/test_specials_routes.py` unedited and green.

### 2. The operations (`plan/specialops.py`, pure)
`snap(start, end, bnds) -> (p, n, said)`; `classes_of(sp, model, levels, classes) -> (classes, unknown)`; `place_of(model, words) -> name | None`;
`put(sp, model, cal, items, free)`, `change(...)`, `remove(...)` -> `dict(parts, done, left, notes)`; `back(sp, model, cal, parts, free) -> dict(back, stay, moved)`;
`read(sp, model, cal, dates, clashes) -> dict`.
`parts`: `{"<date>:<number>": [before, after]}`, a block as the planner sends it, or None.
Tests: the spec's example sentence gives three activities; a time off a period's edge; assembly time refused with the rules' sentence while the other items go in;
an unknown room; the same activity twice is left; teachers on a changed activity stay; `back` after a drag, a delete, and with a number that moved.

### 3. The desk (`plan/specialdesk.py`) and the seam
`talk.open(owner, env, exam=None, desk=None)`, `talk.get(id, owner, desk=None)`, `ai.run_loop(..., brief=None)` with `brief = dict(system, tools, mock)`.
Tools: `read_planner`, `put_activities`, `change_activities`, `remove_activities`, `offer_answers`. A mock with phrases for the walk-through.
The record's `rev` against the talk's last one tells the AI the person changed something by hand.
Tests: each tool through the mock; hiding both ways; a talk of each kind on the other's `get`; right ended mid-answer; Take it back; no tool names a teacher.

### 4. Documents (`plan/docday.py`, `plan/specialdoc.py`)
`docday.lines(blocks, levels, classes) -> [dict(n, text, timed)]`: a time-down, class-across table as one line a cell. `specialdoc.give(talk, env, text=None, filename=None, data=None, call=None)`.
Tests: merged cells across and down; two dates in one document; a title over the table; a table of another shape; Not used lists exactly the timed lines no item named;
a scan refused; stopped while reading; names hidden when broken over cells.

### 5. Routes (`plan/specialweb.py`)
`/api/specials/<id>/talks`, `/<tid>` (GET, DELETE), `/say`, `/document`, `/undo`, `/stop`; the view has the record's `rev`. `/api/specials/<id>/plan` gains `ai`.
Tests: `tests/test_routes.py` map; refusals of the review focus 2 and 4; a file parsed in memory only.

### 6. The page (`static/talk-lines.js`, `static/special-chat.js`, `static/planner.js`, `planner.html`, `planner.css`)
The pure line drawing moves out of `plan.js` only if its tests stay unedited; otherwise it is loaded by both. `window.SpecialPlanner = {id, may, busy, flush, hold, reload, excel}`.
Tests (`tests/special_chat.test.js`): saves before sending and sends nothing when that fails; the days are held while it works and let go after an error;
reads the days again when `rev` moved; an Excel sheet in the planner's layout opens the preview and sends nothing.

### 7. Walk, suite, review
A walk with the practice helper at 1280 and 390 wide; the full suite; one fresh review; its Critical and Important findings each fixed with a test that failed first.
