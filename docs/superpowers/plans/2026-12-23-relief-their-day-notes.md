# Their day: notes

Built 2026-12-23 on branch `relief-their-day` from main 2e39084. Design and plan beside this file.

**Rulings**
- The two free routes add `day` ({periods, people}) beside `groups`; `free_then` is unchanged, so nothing new reaches the AI.
- The day ends at the last level's Day structure, or a later lesson; a block-out wholly after that is not drawn.
- A block-out says "Not available" and an absence "Away", never why. Another relief names the absent teacher.
- A choice not yet sent in Relief Planning is drawn by the page, as the server does not know it.
- If the days cannot be worked out, `day` is null, one line is logged and the list is as before.

**Checked**
- All 100 quick suites on the first version; the relief suites again after the review's fixes.
- In the browser with a made-up school, real clicks: both tabs, choosing from the opened day, a relief just given showing on the
  next lesson's strips, unsaved choices, 375 px.
- The newest real timetable, counts only: 98 teachers, 1,953 lessons, 290 lists; no block over a relief; 11 ms a list more.

**Known limits**
- The colours' names need a mouse on the block; on a phone, press the strip.
- An exam's own times are shown in the opened day; on the strip it fills whole periods.
- Exam duties, events and teacher-only periods were checked by tests, not looked at in the browser. Not tried: a real phone, a screen reader.
- Not built (piece 3 of the 27 Nov design): the long-run mark, Ask AI again, Notify all, "Their day" on a filled row.

## The search box (added 2026-12-23, branch `relief-free-search`)

The lead asked for a quick way to find one teacher on the list. The box is above the strips on both tabs.
- Every word typed must be in the name, department or subjects. Order and groups stay as they were; an empty group is not drawn.
- Someone it fits who is teaching or busy then is named under "Not free then", with why. For anyone else the page says only that
  they may be away, not available, on another relief or never given relief: the server does not send which.
- The words stay through a background reload and an opened day; closing the list forgets them. Escape clears them, then closes the list.
