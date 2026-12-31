# Exam planner with AI: from a rough document to a draft you can drag

Date: 31 December 2026. Status: **approved by the lead on 31 December 2026** ("Yes, plan it"); nothing is built. Mockup, all made-up data:
`2026-12-31-exam-planner-with-ai-mockup.html` beside this file. Read once by a builder against the code, and corrected.

## What the lead asked for

> "Could you also have to redesign the exam timetable. Maybe at the start the AI could ask them some requirements or they can
> have take a rough PDF working documents and then generate a draft timetable, they can continue to iterate and then create
> the timetable, if this is successful, implement this AI for special timetable."

Shown what the app does today and the approach below, and asked for a sample document, the lead said: "Start without it, write
up the design".

## Why

The app can already hold a whole exam and make its seats and invigilators, and **Plan with AI** (`/plan`) already asks
questions and fills the draft. But the person must arrive with a finished list of dates and times. What the committee has at
the start is a rough document and some requirements. Turning that into dates with no student in two papers at once is the hard
part, and the app leaves it to them. There is also no picture of the exam that can be changed by hand: only a table of papers.

## What this changes in the design of 22 November

`2026-11-22-ai-planning-chat-design.md` stands, except:

| It said | Now |
|---|---|
| Not a goal: working out a whole exam timetable from nothing | The app drafts it. Times the school has settled are still never moved by the app or the AI. |
| Not a goal: reading PDFs | PDFs with real text are read. Photos and scans are still not. |
| Stage 2 (settings cards, Make from the chat, what came out explained) | Becomes stage 3 here, as designed there |
| Without AI on the server, the page and its tile are hidden | The page is the **Exam planner** and always there; only the chat is hidden |
| "Filled in so far" fills the right of the page | It folds up under the chat, as "Still to do" |
| A list changes the time of a paper that is already there | It asks first when that time is fixed (see "A second document") |
| In a list, teachers' short names are sent as typed | They go as codes, in lists and documents |
| A list or file holds at most 20,000 characters | A file may hold 60,000; pasted text stays at 20,000 |
| Stage 3 (after Make; exams waiting or on the main site) | Still later, after the special timetable |

Its rules on names as codes, extra time, nothing kept, the limits, who may use it, and what the AI may never do all apply here.

## Goals

- Start from a document (PDF, Word, Excel or pasted text), from questions, or with no AI at all.
- One press gives every paper without a time a suggested one, with no student in two papers at once.
- The exam is seen as a calendar. A paper is moved by dragging it, or by asking.
- Settled times stay put however often the rest is drafted again.
- When a paper cannot be placed, the app says which and why.
- From the finished draft, go on to seats, invigilators and approval without looking for the next page.

## Non-goals

- Photos and scans. The app cannot replace names in a picture before it goes to the AI.
- The AI choosing times, rooms, seats or invigilators. The app's own rules do.
- A draft proven to be the best one. It is a good one that keeps every rule.
- Changing how seats, duties, approval, relief or printing work.
- Requirements outside the list under "Wishes".

## It has failed, even if it works, when

- a settled time moves without the person moving it;
- the page or the AI says a draft is clear when the app's own check does not;
- the AI agrees to a requirement the app cannot keep;
- part of a document is skipped and nobody is told;
- a file, or its unreplaced text, reaches the AI, the disk or a log;
- the page needs the AI to be usable.

## Approaches

| | How | For | Against |
|---|---|---|---|
| **A. The AI reads and asks; the app places (chosen)** | The AI turns the document and the answers into papers and wishes. The app's solver chooses times, and the app's check has the last word. | No clashes. The same input gives a similar draft. Hand changes are safe. Works with the AI off. | Only the wishes on the list can be kept |
| B. The AI writes the whole timetable | The AI gets everything and returns dates | Any wish can be tried | It would need to know who takes what, it makes clashes the app must then repair, and each change costs another long answer |
| C. A new tool beside the chat | A separate page for drafting | A clean start | Two places to plan one exam; names, limits and checks built twice |

A was my recommendation, shown before this was written; the lead asked for the write-up without choosing another.

## What they see

### 1. Starting

`/plan` opens with three cards: **Start from a document**, **Answer a few questions**, **Fill it in myself**. Below them,
**Carry on** lists the exams that are not on the main site. "New exam" on the exams page leads here too. Without AI on the
server, only the third card and Carry on are shown.

### 2. Reading a document

1. The person drops a file. The app takes out the text, replaces names with codes, and the AI reads it into papers. It also
   reads, where written: the exam's name, whether it is an exam or a common test, the levels, first and last day, the report
   time, the usual start times, and any requirement.
2. When the document gives the name, levels and dates, the draft is started at once, with Take it back. When one is missing,
   the chat asks for it.
3. Papers go in as they do today: the timetable's own words at once; words the AI had to interpret in one table, "As written /
   Read as", for a yes.
4. If any paper came with a date or time, the chat asks **once**: "The document has dates for 31 of the 38 papers. Are those settled, or
   may they move?" **Settled**: they are fixed. **They may move**: they go in as suggested, and drafting keeps them where it can.
   No answer yet counts as settled.
5. Papers with no length are named together and asked about once. A length is worked out when the document gives a start and an
   end.
6. Every line of the document that gave no paper is kept in view, folded: "Not used (14 lines)", with its words. Lines that look like a paper
   but could not be read come first, unfolded. They live in the server's memory with the talk, never on disk.
7. A **date with no start** is common in a rough document. The date is taken as given (settled or not, as answered in 4), the paper waits under that day
   as "No start yet", and drafting chooses only its start.

**A second document**, or a newer version of the first: new papers go in, and papers whose time was only suggested take the document's. Where it
gives another time for a paper whose time is **fixed**, nothing changes until the person says yes to a table, "In the exam / In the document".

Layouts to read: a list (one paper a row) and a **grid** (dates down the side, levels across, or the other way round). In a
grid, a cell across two levels is a paper for each, sat together; these always go in the "Read as" table for a yes.

Said in plain words, with nothing sent to the AI: a PDF that is only pictures ("This PDF is a scan, so the app cannot read it. Save it
as a PDF from Word or Excel, or paste the text."), one with a password, one over 5 MB or 20 pages. When only some pages are pictures,
the page names them.

### 3. Requirements: the questions and the wishes

The chat asks only for what is still missing, one question at a time, about: the levels and dates; which days are whole and which
are part of a day; the usual start times; the papers and their lengths; most papers a day and the least break; then "Anything
to keep to? For example, a subject that should finish early."

**Wishes** are a fixed list, because each one must be something the app can really keep:

| Wish | Example |
|---|---|
| Days allowed or not | "No Physics on Friday", "Sec 4 only in the first week" |
| Before or after a date | "All Maths before 10 May" |
| Early in the exam | "English early: it takes long to mark" |
| Morning or afternoon, or one start time | "Orals after 1.00" |
| Same time (always must) | "Sec 3 and Sec 4 Art together". This is today's Sits with; papers of the same name pair up, else the AI asks |
| Not on the same day | "Not Physics and Chemistry on one day": no student sits both on one day |
| Days between | "Two days between English Paper 1 and Paper 2": at least two whole days in between, weekends counted, for every student who sits both |

- Each is for a paper, a subject or a level, and is **must** or **if possible**. The AI picks "if possible" unless the words say
  otherwise ("no", "only", "must").
- They are listed beside the calendar in plain words, each with ✕, and are saved with the exam. Without AI they are added from a
  short form with the same choices.
- For anything else the AI says: "The app cannot keep to that by itself. You can move those papers by hand."
- A must-wish that a hand move breaks turns that card amber. It never blocks Make.
- A wish names the level, subject and paper, so it holds when the paper list is uploaded again. One that matches no paper stays, marked "no such paper now".

### 4. Drafting

**Draft the rest** gives a time to every paper that has none, and may move papers whose time is only suggested.
It runs only when the person presses it or asks for it in their own words, which the server checks. After a new wish the AI offers it and waits.

- **Never moved:** a time from a settled document, one the person said, dragged or typed, and one they marked **Agreed**.
- **Always kept:** the paper is on a school day its level sits, inside that day's exam time, at a usual start time; no student has two
  papers at once; the least break; the most papers a day; papers that sit together; every must-wish. Students' extra time counts.
- **Usual start times** are one list for the whole exam. On a day where none of them falls inside the exam time, the earliest start that day allows is used.
- **Then, in this order:** place as many papers as possible; keep the if-possible wishes; keep a rough document's times; leave papers where the last draft put them; as few
  students as possible with two papers in a day; the largest papers earlier, for marking.
- **The last word is the app's own check**, the one Make uses. If the draft would add any line to it, nothing is put in and the page says
  drafting did not work.
- It takes up to 15 seconds, with Stop, and goes in as **one step** with Take it back. Every time it gives is marked **suggested**.
- **Pressed again** with nothing changed, it changes nothing. After a wish, a day or a paper changes, it moves only what it needs to.
  **Try another** drops "leave papers where the last draft put them"; the document's times still count.
- **What does not fit** stays under "No time yet" with a reason and, when one change would help, that change (one more paper a
  day, a shorter break, one more day). It is never made without the person.
- **A paper nobody sits** (its groups are empty in the published timetable) is not placed: "Nobody sits this in the published timetable. Check who sits it." The rest go on.
- **Seats are not looked at.** The page says so: whether everyone has a seat is known only after Make.
- With no students in the published timetable the button is off, and says why.

### 5. The calendar

- Days down the side, each with a row for every usual start time that day allows and any other start in use; levels across. A paper is a card in its level's column.
- **Solid** cards are fixed; **dashed** ones are suggested. Clicking a card gives its date, exact start, length, "sits with",
  **Agreed**, and Take out.
- **Dragging** shows three colours, with the reason in a few words. **Green:** it fits. **Amber:** the app's check gives a warning (a short break, a third
  paper that day, extra time running over) or a must-wish is broken; Make still works. **Red:** a clash or outside the exam time; Make refuses until it is
  sorted, as today. It can be dropped on any of them, and the card keeps the colour. Make's own rules do not change. Papers that sit together move together.
- A paper dropped somewhere becomes fixed. **Undo** takes back the person's own last change to this exam, by hand, by the chat or by Draft
  the rest, then the one before it, up to 20. It is the same step as "Take it back" in the talk, so the line there then says it was taken back. It survives a
  reload, not a restart of the app or 12 hours, and it never undoes someone else's change.
- It works by touch and by keyboard: choose a card, then choose a place.
- Levels with different classes sitting, make-up papers and picked students stay as the exam page has them; make-up papers show on the
  calendar and can be dragged, but are never placed by Draft the rest.

### 6. Going on to create it

The bar over the calendar has **Make seats and duties**. Until stage 3 it opens the exam page's Schedule tab, where Make is today. From stage 3 it happens
here: the chat or a short form asks for exam rooms, chiefs and backup invigilators if they are not set, the person presses Make, and
the result is explained. Then **Send for approval** opens the Approval tab, as now: the AI never sends or approves.

The exam page and its eight tabs stay as they are, reached by **All details**. A draft opens on the calendar first; an exam that is
waiting or on the main site opens on the exam page, as now.

## Then: the special timetable

Built only after the lead says the exam planner works for them. The test: the committee plans one real common test or exam with
it, from their own document to Make.

The same chat goes beside the special timetable planner. A person drops a programme or describes the day ("Sec 1 in the hall from 8 to
10, then own classrooms, Dismissal at 1"). Activities go on the planner at once, with Take it back; the planner's own checks find classes, rooms and
teachers used twice, and dragging works as it does now. The AI never picks teachers: the planner's own order (Class Parents, level
teachers, the rest) lists who is free. It gets its own short design first, because its wishes and actions are different.

## Stages

Each is its own plan and pull request, and goes live only on the lead's word.

1. **Calendar and drafting.** The calendar, dragging, Undo, start times, wishes by form, Draft the rest. No AI needed.
2. **Document and questions.** PDFs and grids, starting an exam from a document, settled or may move, wishes and drafting by chat.
   After this, what the lead asked for works up to the finished draft.
3. **Create from here.** Settings cards, Make, and what came out explained (stage 2 of the November design).
4. **Special timetable**, after the test above.

Stage 2 is not finished until a real document from the committee has been read correctly, checked by the lead. The layouts above
are my guess until then.

## My calls, for the lead to change

- The list of wishes, and that anything else is refused.
- Asking once whether a document's dates are settled, and treating no answer as settled.
- Two papers a day and a 20-minute break stay the starting limits (today's), and drafting never goes past them.
- The order drafting goes by, above all fewer two-paper days before larger papers early.
- A dragged paper counts as fixed.
- "Not on the same day" is for each student, not for the whole school; "days between" counts weekends.
- A newer document asks before it changes a fixed time.
- Drafting does not look at seats, and runs only when asked.
- Drafts open on the calendar; the eight tabs stay.
- PDFs up to 20 pages; no scans.
- The AI stays on the model chosen in November (Opus 5.5, high effort). A newer one is a separate change.

## Left to the builder

File names, exact words except those quoted, how the solver is written, how long "early in the exam" is (suggested: the first third), and how
the calendar is drawn.

Facts and limits the builder needs:

- **The check decides.** `exams/papers.check` with access arrangements is the judge, before and after. All of its time warnings are hard
  rules when drafting (as in `plan/facts.slots`), so a draft adds no error and no warning.
- **Extra time and the AI.** Reasons sent to the AI follow the November rule: worked out as if nobody had extra time. When extra time is why a
  paper does not fit, the page tells the person and the AI hears only that there is a reason it cannot see.
- **New step actions** beside those in `plan/steps.py`: draft many times at once, move by hand, wishes, start times. `pick_suggested`
  takes only offered times, so drafting needs its own. Undo compares parts as today. Hand moves must work with no talk open.
- **Marks:** `suggested` in the draft already means "not agreed". A paper with a date and a start that is not in it is fixed. `suggested` is only a list of ids, so
  what the document gave (date, start or none, settled or not) is stored beside it for each paper: drafting needs it to keep a settled date whose start it chose, and
  to go on preferring a rough document's times. A person moving the paper clears it.
- **Undo needs a home of its own.** Steps live only in a talk today, and a talk cannot open while student names are not loaded. Keep them in
  the server's memory by person and exam, and let the talk point at them.
- **New stored fields:** wishes, what the document gave, and the usual start times in `times` (so "Keep as last time?" brings those along, on purpose). They must survive an exam page left open from before, must not
  make made seats stale (`make._USED`). Old drafts have neither: start times then come
  from the papers' own starts, else the person is asked.
- **A paper must have a length to be saved** (`schedules._check`), so papers without one wait in the talk until it is given.
- **Never hold `schedules.editing()` while solving.** Solve on a copy, then apply under the lock only if the revision is the same;
  if not, say the exam was changed and offer to draft again.
- **Solver:** `ortools` is already installed. A trial with 60 made-up papers, 1,200 students, 12 days and 2 starts a day gave a clash-free
  draft within 5 seconds on a Mac, but quality still varied with time and threads, and it left out extra time, part days, "sits with" and
  wishes. Measure those on the live server's size first. One draft at a time for the whole server, fixed seed, a time cap; other pages
  must stay quick meanwhile (one process, 8 threads).
- **Reasons and helpful changes** are worked out by the app: count what blocks each start, and try each single change again within the same time cap.
- **PDF reading:** the trial read a grid cell by cell with `pdfplumber` (built on `pdfminer.six`, MIT); it is a new dependency, with its
  own pinned versions. Do not use PyMuPDF: its licence does not suit this repository. Plain text extraction mixed the
  lines of neighbouring cells, so use tables where there are any. A merged cell comes back empty: use the cell's edges to tell it from a blank one. A table
  that runs over pages repeats its heading.
- **Flatten grids before the AI:** one line per cell with its date, level and words, so the 40-line pieces, name replacement and the "Read as"
  table keep working. The same for Word and Excel grids, which today lose their column headings after the first piece.
- **A PDF is untrusted:** read it outside the web process, with a time and memory cap. The file is never written to disk or sent to the AI.
- **Short names:** `plan/names.py` leaves them alone in a list today. Make them codes there too, except where one is also a word of the timetable (a subject
  code, a level, a class, a room). Test it against every published subject code.
- **Unread lines:** the reader today gives no row for a line that is no paper, and the app drops it unseen. The app must work out which lines gave nothing.
- **Long documents:** each 40-line piece counts as one of the 60 answers an hour. A document should count as one; the 5-minute limit stays, so piece size must be measured.
- **Without AI:** the tile, the button and every `/api/plan` route are off today when there is no AI. The calendar's routes need the exam right only.
- **Reading before there is an exam:** `listjob.paste` refuses when the talk has no exam (`NEED_EXAM`). That order changes.
- **The calendar works in minutes.** `static/planner-core.js` works in periods, so only its approach to dragging, touch and Undo is reused.
  Which places are green comes from the server, once per card picked up, from the same check.
- The AI's tool limits (20 strict tools and the others noted in `plan/ai.py`) apply to the new tools.
- No test, probe or review calls a real AI. Made-up names only: this repository is public.
