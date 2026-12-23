# Scheduled hours: notes

Built 2026-12-23 on branch `scheduled-hours` from main 5e15114, with main ed1bad4 (the relief load bar) merged in. Design and plan beside this file.

**Rulings**
- Hours sent back, or opened for a change, are kept in the form and stay editable. Until new ones are confirmed the last confirmed hours apply.
- A term is known by its own mark (`id`), not its name or dates. A term taken off and typed in again is a new one: ask again.
- The CSV's rows say whether odd and even weeks differ. Any bad row means nothing is filled in. Mon, Monday, Tues and the like are all read.
- Any damage makes the whole hours file unread. Then the app picks nobody by itself, Today and the free lists say so, Telegram messages about hours wait,
  and a lesson shared with a co-teacher asks for relief.
- Confirm, Remove and a fill-in go by the stamp of the hours the page showed: if others were sent meanwhile, nothing is done and the page shows them.
- Confirm and Remove bring exam relief up to date at once.
- "Ask for relief anyway" is on the Confirm panel itself, as a request made from an exam cannot be edited.
- A member of the relief team may confirm their own hours; History names who confirmed.
- The browser's own time box stays: on a device with a 12-hour clock it shows "1:00 PM" while typing. Everywhere else it is 13:00.

**Checked**
- Every quick suite and the smoke test on the last code commit (see the pull request for the count).
- In a browser with a made-up school, real clicks: ask (one press for every Flexi Adjunct Teacher), fill in at 375 px, a holiday date, send; a bad CSV and one
  as Excel saves it (semicolons, 1.3 for 1.30), two weeks; send back; confirm with a relief and a shared lesson; the free list and the strips; ask to change, let them
  change, fill in, confirm again; a damaged file on the tab and on Today; Ask for relief anyway. The report's pages were looked at as pictures.
- The newest real timetable, counts only: 98 teachers, 1,953 lessons, 402 lists. With no hours, every list equals main's. With hours for 10 teachers they were
  listed 956 times, never outside them, and held back 1,270 times. No slower (40 ms a list).

**Known limits**
- The term must be in Relief settings before anyone can be asked for it.
- "Every Flexi Adjunct Teacher" needs the teachers' role in the setup; without it, tick the names.
- While the hours file cannot be read, a teacher's own tab is not shown. A lesson that was made to need relief then stays so after the file is mended.
- Remove and a fill-in do not notice hours that were sent and also confirmed by a colleague since the page was read.
- Ask for relief anyway overrides a colleague who marked the lesson not needed a moment before.
- Asking many teachers at once can put a relief approved just after behind those messages on Telegram.
- Letters the PDF's font lacks (Chinese, Tamil) are left out, as in the app's other PDFs.
- After a return to an older version of the app, do not save Relief settings: it would drop the terms' marks, and the hours with them.
- On a computer screen "no allowance set" touches "0 relief today" on the free list. It came with the load bar and is not changed here.
- Not tried: a real phone, a screen reader, a real Telegram message, a CSV saved by Excel itself, an exam's request in the browser (tests only).
