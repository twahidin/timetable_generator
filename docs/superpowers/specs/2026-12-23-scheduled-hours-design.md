# Scheduled hours

Status: approved by the lead on 2026-12-23 ("Approve, plan it"). Nothing is built yet.

## Why

Some teachers (Flexi Adjunct Teachers above all) come in late, leave early or are not in on some days. Relief looks for gaps in the
published timetable, so a teacher who has gone home looks free and can be given relief. The relief team needs relief to know
when these teachers are in school, without changing the timetable, and wants the teachers to key it in themselves.

**It works when** a teacher whose confirmed hours end at 13:00 is never offered or picked for a relief that runs past 13:00, and a
teacher nobody asked is treated exactly as today.

## What the lead decided (2026-12-23)

- The relief team chooses a teacher and asks for their hours. The teacher fills them in on a new option under Relief,
  **Scheduled hours**, or uploads a CSV for the term.
- Not filled in means school hours.
- The hours are **a weekly pattern plus the dates that differ**, not a row for every date.
- They count **after the relief team confirms them**.
- They are for **relief only**, not for choosing invigilators.
- **Added after the design was approved:** before pressing Confirm, the team downloads the hours as a PDF and sends it to the HODs to verify. During the term a teacher
  tells the team before changing the tab, so that the team can verify with the HOD and confirm again.

Everything below that is not in this list is a proposal ("my call" where it was not shown to the lead before this document).

## What is seen

### The teacher

The tab **Scheduled hours** shows on the Relief page only to a teacher who has been asked, and to the relief team.

```
Scheduled hours                                Term 1, 2027
The relief team asked for your hours. Until they confirm them, school hours apply.

Each week            [ ] Odd and even weeks are different
  Mon   In       from 07:30  to 13:00
  Tue   In       school hours
  Wed   Not in
  Thu   In       from 10:00  to end of school
  Fri   In       school hours

Dates that are different
  Tue 16 Feb   Not in                         remove
  Wed 24 Feb   In   from 07:30  to 12:00      remove
  + Add a date

[Download the CSV form]   [Upload a CSV]      [Send]
```

- Each weekday starts as school hours. Each is one of: school hours, not in, or in with a from, a to, or both. An empty from
  means from the start of school; an empty to means to the end of school.
- With "Odd and even weeks are different" ticked there are two sets of five weekdays. The tick shows only on a two-week timetable.
- A different date replaces the weekly pattern for that date alone. "School hours" is a choice there too.
- **After Send the hours are locked**, waiting or confirmed, so what the HOD verified is what the team confirms. The page says it is waiting for the relief team,
  then who confirmed it and when.
- **To change them, the teacher asks first:** "Ask to change my hours", with a line on what changes. The team presses **Let them change**, and only then can
  the teacher edit and send. A teacher who told the team in person needs no request: the team can open the hours itself. The last confirmed hours stay in force until
  the new ones are confirmed. Hours sent back by the team are open too.
- **A warning, never a refusal:** when the hours leave out a lesson the teacher has, the page names it ("You teach 3B
  English on Wed, 11:00 to 12:00, when you are not in"). The team sees the same line beside Confirm. The lesson stays theirs.

### The CSV

One file for one teacher and one term, in the same shape as the page. The form downloads with the weekdays (ten rows with odd
and even weeks) already in it, and what is on the page filled in.

```
Day or date,In or not,From,To
Mon,In,07:30,13:00
Tue,In,,
Wed,Not in,,
Thu,In,10:00,
Fri,In,,
2027-02-16,Not in,,
2027-02-24,In,07:30,12:00
```

- With odd and even weeks the first column reads "Odd Mon", "Even Mon".
- **Uploading fills the page and saves nothing.** The teacher checks it, then presses Send.
- A file with a row that cannot be read fills in nothing. The page names each such row by its number and what is wrong with it.
- Excel changes what is typed, so these are read too: dates as 16/2/2027 (day first), times as 13.00, 13 or 1.3. An hour from 1 to 5 is read as the
  afternoon, as the school's timetable writes 1.00 for 13:00. The page always shows times as 13:00, so a wrong reading is seen before Send.
- A weekday left out of the file is school hours.

### The relief team

The same tab, with the list first:

```
Scheduled hours                                Term 1, 2027  v
Mr Flex Ng       Waiting for you to confirm    [See the hours] [Confirm] [Send back]
Ms Irene Chua    Confirmed 6 Jan               [See the hours] [Let them change] [Remove]
Mr Leonard Teo   Asks to change: "Fridays off  [Let them change] [Keep as they are]
                 from March"
Mdm K. Pillai    Asked 4 Jan, not filled in    [Fill in for them] [Remove]
+ Ask a teacher                                [Download the report for HODs]
```

- **Ask a teacher** takes one or several names from the published teachers, for the term chosen. "Every {the Flexi Adjunct role in Relief settings}"
  ticks them all at once (my call).
- **Confirm** shows the hours first, and beside them what changes from the hours in force now, and the lessons left out.
- **Send back** needs a short note, which the teacher sees. The confirmed hours, if there are any, stay in force (my call).
- **Fill in for them** opens the teacher's form, CSV upload included. What the team saves waits for Confirm like any other, since the HOD verifies it first.
- **Download the report for HODs** makes one PDF of the teachers ticked; those waiting are ticked to start with. Each department starts on a new page, so its pages can go to its
  HOD, and one department can be downloaded alone. A teacher in two departments is in both. For each teacher: the term, when the hours were sent, the week
  (both weeks when they differ), the dates that differ, the lessons the hours leave out, what changes from the hours in force, and a line for the HOD's name, signature and date.
- The team sends the PDF itself; the app does not email it. Confirm carries the reminder "Has the HOD verified these hours?", and does not check it (my call).
- **Remove** takes the teacher off the list for that term, after a question. School hours apply again.
- The tab carries the number waiting to be confirmed or asking to change, as other tabs do.
- A teacher on the list who is no longer on the published timetable is shown with that said, and can be removed. Hours do not follow a changed name; nor do
  relief records today. The line says to ask again under the new name, so they are not dropped unseen.

## The rules

1. **In for the whole relief.** The clock times of the relief's periods on that date must all lie inside the teacher's hours on that date. Hours to 13:00
   allow a relief ending at 13:00, not one ending at 13:20. The times are those of the timetable in use on the date, special timetables included.
2. **Which hours apply on a date:** the confirmed hours for its term: the different date if there is one, else the weekday of that odd or even week,
   by the school calendar. None confirmed: school hours, that is, today's behaviour.
3. **One check for all.** The AI's pick, the app's own order, Change, planned relief, the picks made on Telegram, and the check made at approval and at
   send-out give the same answer, because they all ask who is free in the same place
   (`relief/free.py`, `free_then`). Whether a co-teacher is there is a second place (`there_then`): see rule 6.
4. **Said, not hidden.** On the "free then" list the teacher is among those not free, with the reason: "Not in school then
   (in until 13:00)". In a day strip the time outside the hours is drawn as "not in".
5. **A relief the new hours rule out**, as relief already treats anyone no longer free:
   - Still waiting for approval, or the new pick of a request to change: dropped at the next run and picked again, one that management planned too.
   - Approved, sent out or not: it stays, and Today's Relief Assignments warns on it. One not sent out yet cannot be sent out to that teacher. One
     sent out and held until the morning still goes, unless the team changes it.
   - Planned Relief Assignments does not check who is free (it is kept quick over a term), so it gets no warning. Instead Confirm lists the
     teacher's reliefs from today on that the new hours rule out, with their dates, before the team presses it (my call).
6. **The teacher's own lessons, absences, teaching load and relief limits do not change**, but for a shared lesson (the lead approved this on 2026-12-23): when one of
   its teachers is away, the app says "{name} is there" and asks for no relief. A co-teacher whose confirmed hours leave out any of the lesson is not counted as there, so
   the lesson needs relief. Requests sent before the hours were confirmed stay as they are; Confirm lists those of them that counted on this teacher, for the team to press
   needed again.
7. **Relief that comes from exams** (a teacher on exam duty whose class needs cover) follows the hours: it is relief. Who is chosen as an invigilator does not.
8. **One term.** Hours are asked for and confirmed for one term of the school calendar and end with it. A term must be in Relief settings
   first. If the team renames a term or changes its dates, its hours stay with it, so each term gets a
   lasting mark of its own (terms have none today). A term taken out of the settings keeps its hours on record, doing nothing; one typed in again is a new term. After a change of dates, a different date outside the term, or on
   a day that is not a school day, is kept but does nothing, and the page says so.

## Who may do what

| | A teacher who was asked | A teacher who was not | Relief team | Management who only plan relief |
|---|---|---|---|---|
| See their own hours, send them while open, ask to change | yes | no tab | if asked | if asked |
| See the list; ask, fill in, download the report, confirm, send back, let them change, remove | no | no | yes | no |
| See "Not in school then" on the free list | no | no | yes | yes |

The server refuses each of these itself, whatever the page shows. A relief team member may confirm their own hours; History says who did (my call).
Every ask, send, confirm, send back, request to change, opening, fill-in, report and removal is one line in History.

## Telegram

To the teacher, when theirs is linked: when asked, when confirmed, when sent back with the note, and when their hours are opened for changes or kept as they are. Each is sent once, on any day,
between the earliest send-out time and the evening work time, so one asked in the holidays arrives before the term starts. The team gets no message: the number on the tab tells them (my call, to keep the pings few).

## Approaches

- **A. Relief's own record, read where relief works out who is free (chosen).** Takes effect on Confirm, holds single dates, touches no
  timetable. It costs a new record, a tab and one more thing for the check to read.
- **B. "Not available" rules on step 6.** They already keep a teacher out of relief. But every change needs publishing again, a rule cannot
  hold one date, and rules can move lessons when a timetable is fitted.
- **C. Absences for the hours not in.** These raise relief requests for the teacher's own lessons and fill the team's lists.

Claude said it would go with A on 2026-12-23, and the lead went on without objecting.

## Limits

- Not for invigilators or events, not for placing lessons, not a record of attendance or of hours worked.
- No reasons are asked for: a teacher says when, never why.
- One teacher to a file. No single file for the whole staff, and no Excel upload.
- No reminder to a teacher who has not filled it in; the team can fill it in for them.
- **What would make it a failure:** a teacher taken off relief by hours nobody confirmed; a relief given outside confirmed hours with no warning; the free list,
  the AI and the approval giving different answers.

## If something cannot be read

If the hours record cannot be read, the pages of relief keep working and say that scheduled hours could not be read. Relief must
not quietly go on as if everyone were in school all day: the team sees the notice on Today's Relief Assignments, and the app picks nobody by itself until it is mended. People may still
choose, approve and send out with that notice in front of them, so one damaged file never stops the day's relief (my call). A damaged file must be told apart from a missing one:
`store.read_json` gives the same answer for both.

## What is left to the builder

The shape of the record and how it reaches the check, route names, the wording of small messages, and the layout on a phone (it must work there: teachers will
use one). Real names never go into tests, examples or notes.

**Tests must show:** rule 1 at its edges (ending exactly at, one period past, and starting before the hours); odd and even weeks and a different date over the
pattern; nothing changed for a teacher with no confirmed hours, or with hours only sent; the same answer from the free list, the AI's shortlist,
the app's order, approval and send-out; a shared lesson whose co-teacher is not in; a renamed term; a changed file from Excel; every refusal in the table above; locked hours refused when changed; the report holding exactly what is waiting; a file that cannot be read.
