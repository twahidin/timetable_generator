# Relief piece 1: notes from building it

Plan: `2026-12-30-relief-smc-view-and-early-assign.md`. Built on 30 December 2026, natively in one session, with one independent
review of the whole branch at the end.

## Decided on the way

- Tasks 1 and 2 share a commit: their tests are in the same files.
- A head's choice on a backup of an exam or event stays theirs when the teacher's own absence takes the lesson over. An older
  test said that it did not; who chose it (`cover.planned_by`) now decides.
- "Relief needed again" on Telegram says "The AI picks from Mon 12 Oct, 19:00, or choose someone in the app" while the AI waits.
  It would have said that nobody else is free, which nobody had looked at yet.
- The list of who is free opens under the day's table, not in the row: the table scrolls sideways on a phone, and the buttons
  would be out of reach.

## Older tests that changed, and why

- A head's choice on a teacher's own request was waiting; it is now approved (`test_relief_team.py`, `test_relief_requests.py`,
  `test_relief_telegram.py`).
- Heads were refused on Today, All Relief Requests and Planned; they now look at them (`test_accounts.py`, `test_routes.py`,
  `test_relief.py`, `test_relief_requests.py`, `test_relief_telegram.py`).
- A lesson of a later date was picked for at once. Tests about how a run works now ask as Fill now does (`early=True`), and those
  about a request to change let the picks start at 09:00 (`pick_from`).
- On the lesson's own day a head has no Change or Take off on the page, even for their own choice: the lead asked that Today be view
  only. The server would still allow it.

## The whole suite, on this branch and on the untouched copy (a282c7b)

Every test file passed but two time limits, both missed on the untouched copy as well, on a busy machine: `test_specials_store.py`
(passed when run alone) and `test_rooms.py` (3.2 s when run alone). This branch changes no rooms code. After the fix below only
the page tests of the changed file and the relief pages were run again: the fix is in `static/relief-ahead.js` alone.

## The review of the whole branch

Nothing critical; no way for a viewer to write. Fixed: a refusal for a lesson that had left the list (Choose pressed after midnight) was
shown nowhere; it is now said above the list. Not done yet: a look in the browser (plan, Task 6 step 3).

Left as they are, all minor:
- A request to change still says "No new pick yet: open the app." on Telegram while the AI waits.
- Today shows a viewer the warnings that tell the relief team to choose someone.
- A settings page open since before the deploy puts the AI's time back to 19:00 when saved.
- A head's suggestion on their own absence has no Take off; what a row says about the last step stays until the span is changed.
- An unreadable time in the settings file falls back to 15:00. Take off asks for no confirmation.
