# Exam planner stage 1: notes from building it

Plan: `2026-12-31-exam-planner-stage-1-calendar-and-drafting.md`. Built on 31 December 2026, natively in one session, with one
independent review of the whole branch at the end.

## Decided on the way

- `origin/main` (a relief change) was merged into the new branch at the start.
- `exams/drafting.py` began in task 3 with `put` and `applied`, so that a draft goes into the exam by one rule in one place.
- The drafting is three files, not one: the solver (`drafting.py`), its rules (`drafting_rules.py`) and why a paper is left out
  (`drafting_why.py`).
- A date or a start the person gave alone (`given`) is kept only while its paper is suggested.
- "As last time" keeps this exam's own start times when the last exam has none.
- A draft that changes no paper saves nothing. A second press then solves again, which takes a few seconds.
- More than five changes by hand between two messages are told to the AI as one "read the exam again".
- A session without the exam right gets 401, as on every other route of the app. The plan said 403.
- A place shows the worst of the card and of the papers it sits with, so a green place never makes a partner red.
- "Needs a date and a start time" is not among the calendar's checks: those papers are under No time yet.
- A wish also says when it is broken. An "if possible" one that does not hold would not show otherwise.
- A make-up dated after the exam gets a day row of its own.
- Tasks 6 and 7 were built and tested together: one page, one test file, one commit.
- A drop counts by its row. The column does not matter, since a paper can only be in its own level's.
- The length is read-only in the chosen card's panel, with a link to All details.
- Still to do comes with the calendar's own answer, so it is there before a talk and with no AI.
- The old new-exam form's check that the calendar has the exam's dates is gone: the planner says what is missing.

## Found by using it in a browser

- The first draft put most papers at 1.00 with the mornings empty. The design gives no order for the time of day. Now, when
  nothing else decides, each paper starts as early as its day allows. A school that likes afternoons adds a wish.
- Choosing a card opens a box in every place, and the rows grew under the pointer in the middle of a drag, so a drop landed on
  the wrong time. While a card is dragged its places are now coloured where they are, and the card in hand says the reason.
- "Fill from the subjects" is also in the empty No time yet box, and the chosen card's panel stays in view.
- A date inside a sentence reads "Tue 6 Oct", not "2026-10-06".

## Fixed after the review

One reviewer read the whole branch: nothing critical, five things to fix, ten small ones. Fixed, each with a test that failed first:

- "Try another" often ended with nothing on a big school and said that there was no other draft. It now begins from a whole
  draft with some papers moved, and says "in time" when only the time ran out.
- Start times, Agreed and a move now say what the page showed, for every paper that moves along, and are refused when someone
  else changed it meanwhile.
- After any refusal, or an answer that got lost, the calendar is read again.
- A half-filled wish stays for the papers it was chosen for when papers are added.
- When only a student's extra time keeps a paper out, the page says so.
- Uploading a corrected paper list no longer fixes every suggested time. An older test (`test_exams.py`) held the opposite, which
  no design had asked for; it now holds the new rule.

Left for later:

- A timetable published in the seconds while a draft is worked out is not noticed until the next look at the calendar.
- A second draft once moved 69 of 74 papers where about six had to; not seen again in some twenty tries.
- After a card is placed with the keyboard, the focus does not go to the card.
- A restart of the app during a draft ends it without a word.
- A time typed in the chosen card's panel is lost when the calendar is read again.
- A draft of an exam that is already running may use a day that has passed.
- A make-up dated before the exam is headed "after the exam".
- A month-long exam with six start times and twenty wishes takes about two seconds to show a card's places.

## Timed on a Mac that was busy with other work

A made-up school of 1,200 students, 74 papers with no time, three weeks:

- Draft the rest: 12.9 seconds, every paper placed. Stop: half a second, nothing changed.
- The calendar: 0.13 to 0.3 seconds alone, 0.15 to 0.7 seconds while a draft runs.

The live server's own speed is not known until it is there.
