# Exam planner, stage 2: notes

Design: `docs/superpowers/specs/2026-12-31-exam-planner-with-ai-design.md`. Plan: `2027-01-01-exam-planner-stage-2-document-and-questions.md`.

## What it does

- `/plan` has a third way in, **Start from a document**: drop or choose a PDF, Word or Excel file, or paste its text. The same in the chat.
- The app takes out the text, replaces the names it knows with codes, and the AI reads it in pieces. Papers whose words are the
  timetable's own go in at once. The rest waits for answers in the chat: words it had to interpret, fixed times that differ, missing
  lengths, and whether the document's dates are settled or may move. Lines that gave no paper are listed under "Not used".
- By chat: wishes, usual start times, drafting, "try another".
- Each change has Take it back.

## Where it is

| File | What |
|---|---|
| `plan/docchild.py`, `plan/docread.py` | a file to blocks of text; a PDF is opened in a child process with caps |
| `plan/docgrid.py` | blocks to numbered lines; grids (dates down, levels across, or the other way) |
| `plan/listread.py` | rows of the AI to papers: levels, subjects, dates, lengths |
| `plan/listjob.py` | the job: read, three pieces at once, then start or put in |
| `plan/docput.py`, `plan/docask.py` | putting papers in; the questions and their answers |
| `plan/talkdo.py` | the chat's wishes, start times, drafting, lengths, "may move" |
| `plan/mock.py` | the practice stand-in (`TYPED_REQUEST_MODEL=mock`) |

## Measured

In the image the `Dockerfile` builds, held to one processor and 1 GB, with the practice stand-in:

- a 20-page PDF with a grid on each page: everything in after 1.3 s. Other pages took 5 ms in the middle and 16 ms at most
  meanwhile (7 and 18 ms when quiet).
- the image: 504 MB before, 544 MB after. Memory in use after that PDF: 87 MB (a made-up school of 90 students).
- **Not measured:** how long the real AI takes, and how well it reads a real rough document. No test may call it.

## Tried in a browser, on made-up data

A PDF grid, a Word table, an Excel grid, a PDF list without lines, a scan, a PDF with one scanned page, one with a password, a picture;
a document without the exam's name and dates; settled, then may move; a newer document that differs from a fixed time; a wish, start
times and a draft by chat; Stop while reading; Take it back to the start; pasting with the keyboard alone; a phone's width; the AI off.

## To know

- Questions wait in the server's memory with the talk. A restart of the app loses them; the exam and what went in are safe.
- The practice reader knows only a few layouts. It shows that the parts fit, not how well a document is read.
- The log has each piece's seconds and number of lines, to look at with the first real document. It has no words of it.
- Of a name that a narrow column of a PDF table with no drawn lines cut inside a word, pieces of up to three letters ("m") can go as
  typed, and so can "Bin". Longer pieces, and the rest of the name, are hidden.
- A single word of a name that stands far from the rest of it, and a name the app does not know, go as typed.
- Words about extra time with no known name beside them go as written. Take such lines out of the file first.

## Fixed after the review

One reviewer read the whole branch: one critical thing, four to fix, six small ones. Fixed, each with a test that failed first:

- A known name broken over two lines, or over the lines of a cell, reached the AI in part. Names are now made codes before a line gets
  its number, what is left of a broken name goes too, pieces of its words included (`Names.across`), and a word a narrow column cut is made whole first (`Names.mend`).
- A talk did not notice a new account, and a document was read with the names of the last message. Both are looked at again now.
- After "They may move", a second version of the document fixed nearly every paper for good.
- A second document with another name, other dates or start times the app does not take was passed over without a word.
- After the start of the exam was taken back, the page stayed on the exam that was gone, also when the right document came.

Left as they are (small): on the start screen, words typed in the other cards go when a file is dropped; lengths given by chat are not
repeated in minutes; papers that a document ties together after the check can have different times; a second document's start times
replace those set by hand, with Take it back; the start cannot be taken back after the calendar's Undo; a long table with only weekday
names loses its levels after the first 40 lines.

## Every decision made while building

What was decided, why, and what it costs if it was wrong.

- Pre-flight: the child's memory and time caps are set by a fixed prelude (python -c) that then runs docchild.py, not inside docchild.py — the plan's hurt test swaps the child's script, so a cap inside it could never be tested — nothing lost if wrong.
- Pre-flight: docread.read takes an extra keyword stop=None (a threading.Event) — Task 1's text says "the parent ends it at Stop", its signature has no way to hear it — nothing lost if wrong.
- Pre-flight: listread.match takes an extra keyword spans={line: [levels]} (not `over`, which Task 5 uses for a time) with the levels of lines that cover several — Task 3 needs them, and only docgrid knows them — nothing lost if wrong.
- Task 1: docread refuses a second PDF that could not get its turn with "Another document is being read. Try again in a moment." — the plan's only sentence ("could not be read, save it again") would send the person off to fix a good file — nothing lost if wrong.
- Task 1: an Excel merged cell that would hide words or another merged cell is read as separate cells — no words of a file may vanish silently — one odd merge shows twice.
- Task 1: an Excel file with over 2,000 merged cells is refused (the plan said "at most 2,000" are read) — openpyxl itself takes ~25 s over 90,000 of them — a real sheet with more is refused with the plain sentence.
- Task 2: title rows above a grid do not count among its first three rows; a later row that names levels is a new heading; a blank date cell stands under the date above it — real sheets have these and would otherwise lose level or date — a row wrongly put under the date above.
- Task 2: a piece that starts in the middle of a plain list says the level and date it stands under ("Above these lines: ...") — at 40 lines a piece the reader would lose them — a few more words sent.
- Task 3: read_piece takes only the new answer (a dict with rows) from a stand-in, so the tests' readers were changed; no old list form is kept — one form is simpler — none.
- Task 3: "Secondary 3" or "S3" for a level is read as its own words; a line whose own words name two levels ("Sec 1 and 2") is spread like a merged cell, and asks — the plan named only merged cells — a wrong spread is seen in the table before it goes in.
- Task 3: a start and end give the length only when no length is written; a written one stands even when they differ — a written length is the clearer word — a length that leaves out reading time.
- Task 4: a rough start that is not a usual start is also a place for its paper on that date — the document's time would else never be kept — a paper at an unusual start, as the document had it.
- Task 4: a time the person takes from the AI's offers takes the rough time off too — they chose another — the next draft no longer leans to the document's time.
- Task 4: Stop is also looked at while a big draft is being set up (not in the plan) — measured 2 to 6 s before, 0.4 s after on a busy Mac — none.
- Task 5: a date the person set is also "fixed" when a draft chose the start beside it (given) — the design says ask before a fixed time changes — one more question for such a paper.
- Task 5: a line that gives a date and no start, for a paper fixed at that date, changes nothing, and a line with no date asks for nothing — the document says less than the exam knows — none.
- Task 5: a make-up paper (students sit it) is never loosened — the draft never places those — it stays fixed.
- Task 6: three files, not two: listjob.py reads, docput.py puts in, docask.py starts and asks — one file of questions would have been 705 lines against the limit of 500 — nothing if wrong, only where code sits.
- Task 6: a PDF is opened inside the job, Word and Excel at once as before — a PDF can take many seconds and must not hold the request — a bad PDF is told in the chat instead of under the box.
- Task 6: the year of dates written without one is the exam's; with no exam the year the document names most, else this year, or next year when all its dates are over — cost if wrong: dates a year off, seen at once because the exam cannot start with them.
- Task 6: a pasted list is asked about its dates as well — it may be rough too; the question never blocks — one more line to ignore.
- Task 6: a paper the exam already has with a length is not asked for one when a document names it without — the exam's length stands — a changed length written nowhere is not noticed.
- Task 6: a second document given while one waits for its exam takes its place, and the person is told — two waiting documents could not be told apart — give the first again.
- Task 6: dates in a document the exam cannot start with (last day before the first) are asked for, not an error — cost: one more question.
- Task 6: taking back the start of the exam ends its open questions — they belong to that exam — none.
- Task 6: a table of one day is not read as a grid (Task 2's rule); the AI still reads its rows — cost: weaker reading of a one-day paper.
- Task 6: the log of a piece is at warning level — info is not shown on the server — a few more lines in the log, with no words of the document.
- Task 7: the five actions live in a new plan/talkdo.py — talk.py is over 600 lines already — only where code sits.
- Task 7: give_lengths takes the paper's "number", not "line" — the question shows numbers, and one line can hold two papers — none.
- Task 7: set_wishes also takes the kind "other", so the app itself refuses it with the design's sentence — the AI need not remember it — none.
- Task 7: give_lengths does not need the person's own words copied — the plan gives it no such field; the brief forbids inventing — cost if wrong: a length the person sees and corrects.
- Task 7: the practice reader also reads a grid's cells and a line that names the exam — so the browser try can use a grid — practice only.
- Task 8: the page checks a file's kind by its name and its size before sending; the server still looks at what is in it — the brief says the page says it first — none.
- Task 8: two files at once are refused ("Give one file at a time.") — one document is read at a time — cost if wrong: one more drop.
- Task 8: "Not used" lines are shown by their words and why, without a line number — the number is the app's own count of the text, which means nothing in a PDF — none.
- Task 8: on a phone the chat opens by itself when a document starts the exam — its questions would be folded away otherwise — none.
- Task 8: pasted text that is refused stays in the chat's paste box — nothing typed is lost — none.
- Final: in a document, a word of a known name is hidden when the rest of that name stands within four lines (or another word of it on its line or the next) — a broken name must not go out — an ordinary word that is also part of a name near by, such as "Grace", goes as a code; the person still sees the real words.
- Final: a date with no start, for a paper that may move on that same date, settles the date (Task 5 had it change nothing) — the document names that date — one more "may it move" answer.
- Final: the exam keeps its name, dates and levels when a later document gives others; the person is told and changes them under All details — a document must not change the exam's frame by itself — one more step by hand.
- Final: of a name cut inside a word by a narrow column of a PDF table with no drawn lines, pieces of up to three letters stay — they name nobody, and hiding every short scrap would spoil the text — a scrap such as "m" or "Bin" reaches the AI.
- Final: "please do not draft the rest yet" passes the check of the person's words if the AI quotes only "draft the rest" — the check is on words, the reading is the AI's — one draft that Take it back undoes.
- Final: words about extra time in a document, with no known name beside them, go to the AI as written — the app's own records never go, and it cannot know such words — the committee should take such lines out of the file first.
- Final: the provider's short error reason in the log, questions lost at a restart, and the sentence for a PDF far over 5 MB sent without the page stay — older code, by design, and the page says it first — none.
- Final: the commits carry the git settings' email in a public repository, as all earlier ones do — not rewritten, for the owner to decide — the address is readable by anyone.
- Final: the reviewer did not run the container; the numbers in the notes are my own from before the fixes — the fixes add 0.2 s for 1,500 lines — a slower page than written.

## After the trial with three published timetables (1 Jan 2027)

Three finished timetables were given to the live planner. What it read was right, but it left out many papers. Each cause has a
made-up twin in the tests; the documents themselves are not kept.

- **White boxes behind cells** (some Excel sheets saved as PDF) cut a merged date into pieces, so rows lost their date.
  `docchild._whole` makes such cells one again: only where a white box's edge is what divides them, where the line between them is
  drawn in other columns and not in theirs, and where their words make one date or only one of them has words.
- **Letters that are only codes** (`(cid:54)`, or the private letters of a symbol font). The AI could work them out, but the app
  could not hide a name in them. Each becomes "?" in every kind of document, and a PDF with more than 1 letter in 10 in such words
  is refused. Bullets and ticks count for nothing. A font that says the wrong letter cannot be noticed.
- **A level written once at the top.** Each later piece of a table begins "Above this table: ...". A title holds until the next
  one, whether the app can read that or not ("4 EXPRESS", "O-LEVEL"): a list of spellings is never complete. A row that the reader
  gives no level gets the one of the title right over it, and only when nothing in the document speaks of another level
  (`docgrid.level_of_rows`). Otherwise it is shown: "Row 7 has no level."
- **"2", "P2" and "Paper 2"** are one paper where papers are compared (`exams.papers.paper_key`) and go in as "Paper 2". An exam
  that already has both keeps both (`steps._finder`: the very name first).
- **A paper in several rooms** is a row for each: those are counted in one line and not as lines that were not used. A row that
  repeats a paper at another time or of another length is still shown.

### After the same documents were tried on the live page

- **The same words, read in one piece and not in another.** A long document is read in pieces, and the reader could match "Maths (G3)" in
  one and not in the next. A row whose words were not matched takes the subjects that another row of the same level has for the
  same words, unless they were read two ways (`listread._meant`). It is in the table that needs a yes, never put in at once.
- **The first talk after a restart** was refused because the students' names had not been read yet. It now starts the read and waits a few
  seconds for it (`talk._need_names`), and is refused as before when they do not come.
