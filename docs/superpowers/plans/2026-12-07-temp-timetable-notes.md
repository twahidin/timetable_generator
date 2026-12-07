# A temporary timetable for some dates: build notes

Branch `temp-timetable`, from main 77d9469. Spec: `docs/superpowers/specs/2026-12-07-temp-timetable-design.md` (approved by
the lead on 7 December 2026). Plan: `2026-12-07-temp-timetable.md`. Built subagent-driven on 7 December 2026 (the lead's
choice):
- a builder and a reviewer for each of the 12 tasks, with fix rounds where reviews asked;
- a whole-branch review on the most capable model, including a run on the school's real timetable (counts only);
- one fix wave and its re-review;
- a browser walk by the controller.

Made-up names only in the tests and in these notes.

## What was built

- **Store.**
  - `timetables.py` (new) holds the rules and every sentence.
  - `store.Timetables` is the main timetable's own dict plus `.on(date)`; `store.at(pub, date)`; versions live in
    `DATA/published_temp/<12 hex>/`.
  - The main folder `DATA/published/` and its layout are unchanged.
- **Date readers.** Relief (`on_date`, `free_then`, `Links._read_day`), exams and events (`day_view`, `merged_view`, the
  lesson lists, invigilation) and the main site (`?t=`, the line at the top, the date box, PDFs, files) read the timetable
  in use on each date.
- **People.** Student changes and renamed teachers reach every timetable that has not ended. Ended timetables are frozen.
- **Step 8.** A draft can be for a temporary timetable:
  - it offers no change to step 5;
  - it has **Add a new lesson**, for whole classes, with any name, and teachers and room optional;
  - Start keeps the current draft as a saved copy called "Step 8 before {name}".
- **Step 9.** "As the main timetable" or "For some dates only", a live check of the name and dates, the **Published** list
  (Open on step 8, Downloads, Take it off, Ended), and confirm boxes that say what will happen.

## Rulings (every decision made on the lead's behalf, with what it costs if wrong)

1. **Students' catch-up after a publish:** the catch-up ran after a main publish only until Task 8 added it for a version.
   Cost: none now.
2. **Test wording:** "a 3A student" in Task 10's test means a CA student of the real fixture. Cost: none.
3. **Task 1's snapshot test:** it compares against itself by design; it guards every later task. Cost: none.
4. **Task 6's invigilation test:** it uses an explicit 12:20–13:00 window. Cost: none.
5. **Student groups on a version:** a group neither timetable has is taken by a version and refused by the main. Cost: a
   student in an empty group sits harmlessly on a version.
6. **The no-teacher check:** it was edited in both copies of `ttgen/verify.py`. Cost: none.
7. **Take-off sentence and step 9 rows:** the "during" sentence applies once a name's run has started, and step 9's rows
   are runs of adjacent versions. Cost: none.
8. **A store publish without today's date:** it checks ended versions too. The app always passes today. Cost: a future
   caller without today could be refused wrongly.
9. **Old test stand-ins:** five of them were edited so the route can pass who published and today. Cost: none.
10. **What `versions.keep` returns:** the version dict, not its id. Cost: none.
11. **When a name has started:** an ended run of a name does not make a later one count as started. Cost: none.
12. **The publish answer:** it carries `published_as`, so `timetable` keeps the title. Otherwise "[object Object]" showed
    after every main publish. Cost: none.
13. **Saved copies from publishing:** they are trimmed like the automatic ones, except copies a published timetable
    names. Cost: an older main publish's copy goes after ten newer ones.
14. **The step 9 check:** it uses the store's own rules, so the check and the publish always agree. Cost: none.
15. **The browser check:** I did it myself at the end, not per task. Cost: a fault found late costs one more round.
16. **An ended timetable:** it can be opened with `?t=`, and a past date of it shows what ran that day. It is never listed
    on the main site. Cost: none.
17. **A version's downloads:** they are named after it ("Sports week - …"). Cost: none.
18. **Links on the main site:** while a version is live, a page's links carry its own timetable, so a tab left open
    across the first or last day keeps its timetable. Cost: none.
19. **Where renames come from:** the published setup's earlier names, not only the account pairs. Cost: none.
20. **Renames and the main timetable:** a version publish may rename a teacher in the main timetable, as the spec's People
    rule says. Cost: the main's files change only when a rename was made.
21. **Forcing a new lesson:** it can be forced on a clash like any added lesson; the clash still shows as a critical
    mistake. Cost: none.
22. **Switching back to the main timetable:** "Use it for the main timetable" is refused while the draft has new
    lessons. Cost: the lead deletes them by hand first.
23. **Two builders at once:** they worked on separate files at the same time. Cost: none.
24. **Publishing new lessons as main:** a main publish is refused while the draft has new lessons. Cost: none.
25. **A period-times mismatch:** it is a refusal on step 9, and Publish is off. Cost: none.
26. **The version confirm box:** it reads "Publish {name} for {span}? On those dates everyone sees it in place of the
    main timetable; on other dates nothing changes." Cost: wording only.
27. **Step 9's main row:** it gets Open on step 8 when it has a saved copy. Cost: none.
28. **A temporary draft as main:** a main publish is refused while the draft is for a timetable for some dates ("On step
    8, use it for the main timetable first."). Cost: one extra click.
29. **Moving a running week to later dates:** if the new dates do not carry straight on from the running one, the running
    one ends yesterday, and the confirm box says so. If they carry straight on (inside it, or from its next weekday), it
    keeps going. Cost: someone moving a week sees today switch to the main timetable at once.
30. **The "Use it for the main timetable" confirm box:** it says new lessons must be deleted first. Cost: none.
31. **Exams' "published again" lines:** they name the last part of a combined publish date. Cost: wording only.
32. **Start keeps a saved copy:** starting a timetable for some dates keeps the step 8 draft as a saved copy. Cost: it
    uses one of the 30 saved slots.
33. **One change with no temporary timetable:** the event programme's "Checked again for the timetable published on …"
    now prints the whole date, where it used to be cut off at "30 Sep 202". Cost: none. This is the only change anyone
    sees before a temporary timetable is published.

## Parked (real, rare, not fixed)

- **Republishing a running name for its next week:** the week is extended, but the confirm box still says "This replaces
  …".
- **"Main timetable back on {date}":** it names the next weekday, even when another timetable starts that day.
- **An ended week and a same-name week starting its next weekday:** they share one row on step 9.
- **Exams' "published again" sentence:** it may name the wrong publish after an unusual order of publishes.
- **A tab opened before any version was live:** its PDFs follow today's timetable once a version is published.
- **Who sees changes late:**
  - step 9's list refreshes only on a new main publish or when step 9 is opened again;
  - a second tab sees a purpose-only change late.
- **Student and rename edge cases:**
  - a failed write to a version shows on the server log only;
  - a timetable already holding the new name keeps the old one for that teacher;
  - free text (notes, rule report) keeps old names.

## Checks

- **Suites:** every Python suite (45) and node suite (39), plus `node --check` on every page script, pass on the final
  code.
- **Slow `--full` runs:** test_fixes (77) and smoke (108) pass. test_typed and test_helper fail with `--full`, and they
  fail the same way on main 77d9469, run alone on the same computer straight afterwards (the solver's 30-second limit,
  and a "Swap …" suggestion the suite's own check rejects). So the failures are not this branch's.
- **The school's real timetable** (published 30 Nov 2026; a scratch copy; counts and hashes only; deleted afterwards):
  - With no temporary timetable, every answer equals main 77d9469: relief for 98 teachers × 10 dates (equal hash),
    `/api/day`, `/api/today` and `/api/status`.
  - A made-up week for 4–8 Jan 2027 (6 lessons deleted, one new lesson for a level) published in 22 s:
    - the main folder's 12 files were unchanged;
    - lessons read per date were 248, 228, 237, 211 and 257, against the main's 260, 228, 237, 211 and 269;
    - the next week was unchanged.
  - Timings were equal to main: relief over a term 0.34 s; the day view 1.3 ms.
  - An older app (a rolled-back deploy) reads everything this one writes.
  - The diff names no real person, no real class and not the school's full name.
- **Browser walk** (made-up school, made-up December and Term 1 terms):
  - step 8 Start, information rows, Add a new lesson (a break refused, then added);
  - step 9 refusals, publish for this week, the Published list;
  - the main site during the week, See it, the date box both ways, links, download names, phone width;
  - Take it off.

## Not tried in a browser

- Relief's pages and Telegram with a version published.
- An exam or event on a version's dates.
- The "Use it for the main timetable" click.
- The "Open on step 8" click.
- An ended version's own page.

All of these are covered by tests.

## For the lead

- **Add 2027 Term 1** in Relief → Settings → School calendar. Without it, no date in January is a school day for
  timetables of either kind.
- **Disk space:** each timetable for some dates takes about 43 MB and is kept for ever after it ends.
- **The Orientation Week event:** an approved whole-school event still crosses out lessons during its hours. With the
  orientation timetable in place, decide whether you still want the event.
