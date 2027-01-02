# Plan with AI beside the special timetable planner (stage 4)

The short design promised in `2026-12-31-exam-planner-with-ai-design.md`, "Then: the special timetable". The lead said "just do all
steps and review along the way". The earlier condition, that the committee first plans one real exam with the exam planner, has not
been met: building goes ahead, and the lead is reminded of it when asked about going live.

## What a teacher gets

On a special timetable's planner, a button **Plan with AI** opens a chat at the side. They can

- say what the day is: "Sec 1 in the hall from 8 to 10, then own classrooms, Dismissal at 1";
- give the programme: a PDF, Word or Excel file, or pasted text;
- change it by saying so: "move the talk to 9", "Sec 2 joins too", "take out Tuesday's workshop".

Activities go on the days at once, each answer's changes with **Take it back**. Dragging works as now. The start page is as it was: a name, the
dates and the classes, then the planner, with the chat one press away.

## Approaches

| | |
|---|---|
| **A. The server writes each change, as in the exam planner (chosen)** | The AI is told what really went in and what was refused; Take it back works after a reload. The page must not save over it, so it waits. |
| B. The AI returns days and the page puts them in, as the Excel sheet does | No race with the page, but the AI never learns what was refused, and a closed page loses the answer. |
| C. A separate reader, then a table to confirm | Most careful, most pressing. A special day is short and every change can be taken back. |

## Rules

1. **Small changes only.** A tool adds, changes or removes activities on the record as it is under the lock. It never sends a whole day.
2. **The page saves first.** Before a message or a file goes, what was dragged is saved. When that fails, nothing is sent.
3. **The days wait.** While the AI works the days cannot be edited. Stop ends it. After each change the days are read again, so the page's own Undo
   starts afresh; the chat's Take it back is the way back.
4. **Who may.** Whoever may change this special timetable: its teacher in charge and the Events committee, signed in by name, read from the records again at
   every step. No exam right is needed, and one gives nothing here. The timetable committee's shared code reads only, so it has no chat.
5. **Never a teacher.** No tool takes or gives a teacher. An activity in own classrooms is with its Class Parents, as the tile is; for others
   the AI may set "with their Class Parents" when asked. Teachers already on an activity stay. To pick others the person uses the planner's list.
   The AI is never told who is free, why someone is not, or who is in charge.
6. **Never sends.** No tool sends, approves, withdraws or changes the dates, the classes or the name. The AI says where those are.
7. **Hidden as before.** Names go as codes, students' names and numbers are taken out, nothing of a talk is kept on disk or in a log. One
   piece of code does this for both planners, and both share the limits on how many answers run.

## Times and places

A tool takes clock times. A time that is not where a period starts or ends goes to the nearest one, and the answer says so. A time a class
cannot have is refused with the planner's own sentence. A place that is not a room of the timetable is not put in: the answer names it, and the
AI may keep it in the activity's name.

## A document

- **Excel in the planner's own layout** goes to the reader that is there, with no AI, and its "Put these in" table.
- **Anything else** is opened as in the exam planner. A table of times down and classes across becomes one line for each cell: its classes, its whole
  time and its words, a merged cell once. Other tables and text are lines as they stand. The lines go to the chat with names hidden.
- It **adds** to the days. When a day already has something for those classes then, the AI asks before it takes anything out.
- After the answer, every line that has a time and gave no activity is shown under **Not used**, with its words.
- Dates this special timetable does not have are named, and nothing is put there.

## Take it back

As in the exam planner: an activity goes back only when it is still as that change left it. One changed since stays, and the line says so.

## Not in this stage

Starting a special timetable from a document; picking teachers; templates by chat; a photo or a scan.
