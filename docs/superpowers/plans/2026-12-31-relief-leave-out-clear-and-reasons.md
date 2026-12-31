# Relief: leave out for some dates, clear test requests, who reads the reason

> **For agentic workers:** built inline (superpowers:executing-plans), one fresh review of the whole branch at the end.

**Spec:** `docs/superpowers/specs/2026-12-31-relief-leave-out-and-clear-test-requests-design.md` (and Piece 2 of the 30 December one).

## Global constraints

- Test first. Made-up names only. The server leaves private things out; the page never only hides them.
- Relief already approved stays with its teacher. Nobody is messaged about a clearing.

## Review focus

- A route that still sends the reason to a head: list, one, planned by me, after a save, the download.
- A settings page open since before this wipes the list, or a person who has left stops the save.
- An approved relief of a person left out: flagged, refused at send-out, dropped, or told as a clash.
- Clearing while a sweep or the AI runs: the request comes back, or its relief teacher is told it is gone.
- Put back: everybody is told everything again.

## Task 1: the reason and remarks

`heads.Who.may_read(r) -> bool`: team, an exam's, or me is the teacher, the sender, `r["reporting_officer"]` or `officer(teacher)`.
`web._out`: without it no `reason`, `reason_text`, `remarks`, and `private=True`. `planned_rows(pub, start, end, read=None)`: remarks only
where `read(r)`. `Relief.reason(r)`: the sentence when private. Tests: `test_relief_heads.py`, `relief_reasons.test.js`.

## Task 2: left out for some dates

`settings["left_out"] = [dict(who, start, end, note)]`, in `SINCE`; `settings.left_out(settings, name, iso) -> last day (iso) or ""`.
`free.free_then(..., keep=None)`: keep is not kept out by it; others are in `busy` with `free.LEFT_OUT`. `combine.find(..., kept=False)`.
`cover.holds` keeps an approved one. The settings answer has `left_out_stays`. A save asks for a run of picks. The page: lines
under "Never give relief to", past ones folded. Tests: `test_relief_team.py`, `test_relief_telegram.py`, `test_relief.py`,
`relief_settings.test.js`.

## Task 3: clearing

`relief/cleared.py`: `rows(now)`, `clear(ids, by)`, `held()`, `put_back(id)`, `expire()`; `DATA/relief/cleared/<id>.json` = record, by, at and
its Telegram rows; the work files stay where they are until the 30 days end. Under `tell._going`, then `absences._LOCK`.
`relief/clearweb.py`: `GET/POST /api/relief/clear`, `POST /api/relief/clear/back`; `relief.save` and signed in by name. `static/relief-clear.js`:
a card on Relief settings. Tests: `test_relief_cleared.py`, `relief_clear.test.js`, the route map.

## Task 4: README, DEPLOY, the pages looked at, review, every test
