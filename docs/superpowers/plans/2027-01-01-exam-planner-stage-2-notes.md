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
- A name cut in the middle of a word, in a PDF table with no drawn lines, can reach the AI as typed: its columns are mixed in the text.
- Words about extra time with no known name beside them go as written. Take such lines out of the file first.

## Fixed after the review

One reviewer read the whole branch: one critical thing, four to fix, six small ones. Fixed, each with a test that failed first:

- A known name broken over two lines, or over the lines of a cell, reached the AI in part. Names are now made codes before a line gets
  its number, what is left of a broken name goes too (`Names.across`), and a word a narrow column cut is made whole first (`Names.mend`).
- A talk did not notice a new account, and a document was read with the names of the last message. Both are looked at again now.
- After "They may move", a second version of the document fixed nearly every paper for good.
- A second document with another name, other dates or start times the app does not take was passed over without a word.
- After the start of the exam was taken back, the page stayed on the exam that was gone, also when the right document came.

Left as they are (small): on the start screen, words typed in the other cards go when a file is dropped; lengths given by chat are not
repeated in minutes; papers that a document ties together after the check can have different times; a second document's start times
replace those set by hand, with Take it back; the start cannot be taken back after the calendar's Undo; a long table with only weekday
names loses its levels after the first 40 lines.
