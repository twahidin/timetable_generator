# Their day Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** the "free then" list shows each free teacher's day with the relief marked in it.

**Architecture:** a new pure module `relief/day.py` works out the days of the listed people in one pass; only the two free routes
attach it (`day` beside `groups`), never `free_then`, which also feeds the AI's shortlist. `static/relief-day.js` draws it for
`Relief.freeList`.

**Tech Stack:** Flask, plain JavaScript, the repo's plain-assert tests.

**Spec:** `docs/superpowers/specs/2026-12-23-relief-their-day-design.md`

## Global Constraints
- Made-up names only (public repo). No reason of an absence or block-out in an answer.
- `free_then`'s answer is unchanged.
- `data-pl="day"` is taken in relief-plan.js: the strip's button is `data-pl="their-day"`.

## Review Focus
- An exam duty that starts mid-period, or lies outside the periods: shown by its own times, on the strip where it overlaps.
- A split part, or Change on a relief already chosen: "this relief", never also "another relief".
- A teacher freed by an exam: the stopped lesson is not on the strip.
- A short day: nothing drawn after the school day's end.
- An answer without `day` (a failure): the list as before.

### Task 1: the day (relief/day.py, relief/web.py; tests/test_relief_requests.py, tests/test_exams_relief.py)
**Produces:** `days(pub, settings, records, names, date, skip=None, links=None) -> dict(periods=[dict(p, start, end)], people={name: [block]})`;
block = `dict(kind, p, n, start, end, title, classes, subject, group, room, who)`, kind one of lesson, relief, duty, staff, off, away; p None and
n 0 when a duty meets no period. Both free routes answer `day`.
- [ ] Tests: lessons, relief (skip left out, split part), duty in minutes, staff, off, away, short day, no overlap with the relief for anyone listed, routes, a failure gives `day: null`
- [ ] Implement, run, commit

### Task 2: the strip and the day (static/relief-day.js, relief-plan.js, relief-today.js, relief.html; tests/relief_plan.test.js)
**Produces:** `Relief.day = { scale(day, x), strip(day, name, x, extra, open), full(day, name, x, extra, foot), sel(name) }`; `freeList` takes `their` (the open
name) and `mine` (Map name -> [{p, n, classes, subject, group}]).
- [ ] Tests: strip places, titles, gaps, escaped names, no `day`, planner's own choices, press opens and closes on both tabs
- [ ] Implement, run, commit

### Task 3: every suite, the browser with made-up data (real clicks; wide, phone), the real timetable by numbers only, review, notes
