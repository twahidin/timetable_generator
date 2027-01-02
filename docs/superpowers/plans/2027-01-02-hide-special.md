# Show main timetable: plan

**Goal:** staff can look at the main timetable in a special week. **Spec:** `docs/superpowers/specs/2027-01-02-hide-special-design.md`.
Built natively, one task, on branch `hide-special` from `relief-on-timetable` (e56263e), whose page lines it touches.

- `store.Timetables.plain()`: the same timetables with no special copies (rooms kept); one object per book, so its weeks and pages are kept.
- `app._as_asked(pub)`: `store.published()`, or its `plain()` for `?main=1` from anyone but the shared student code. Used by /timetable, /pdf/custom,
  /pdf/<kind>/<key>, /api/day, /api/today, /api/timetable/my-periods and /api/timetable/reliefs. Reliefs are still worked out from the full timetables.
- The page carries `app.main` (and is kept apart) only when the week has special lessons to hide; `withOn` adds `main=1`.
- Tests: `tests/test_specials_site.py` (routes), `tests/timetable_page.test.js` (`withOn`, the button's address).

**Review focus:** a room change in the same week; a picked date leading to another week; the student code sending `main=1`; the kept page of the
main timetable not mixed with the hidden one; a page left open not reloading in a loop.
