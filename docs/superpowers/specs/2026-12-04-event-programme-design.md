# A programme inside an event: orientation week and other days of activities

Date: 4 December 2026. Status: **approved by the committee lead on 4 December 2026** ("Approved, plan it"). Read once by a builder's check; its
three questions are answered below (two as my calls, one by the lead). Builds on the exams and events
design (`2026-11-20-exams-and-events-design.md`, events: its mockup tab 8), which is live. All names below are made up.

## Why

On 3 December 2026 the lead asked: "How do I create say a special timetable for orientation week, right now when I
create an event, it is not very intuitive." Asked whether to design something better, the lead answered: "it so that for
example it only applies to certain levels only or whole school. It should be flexible and easy enough for people to set
it up. Example certain teachers who run the programme cannot be put down for something .. etc".

What makes it awkward today: an event holds **one block per class per day**: one name, one time window each day (whole
day, or part with times only at period starts and ends), one place, and one list of people going, who are busy for the
whole window. That fits a learning journey. Orientation week is a programme: several activities a day, each with its own
time, place, classes and teachers. The event has nowhere to hold that, so the class timetables on the main site show one
"Sec 1 Orientation" block, rooms are held all day, and anyone helping with one activity is blocked for the whole day or
not at all. The only place for the programme today is the free-text Duties list, which changes nobody's timetable.

Orientation for 2027 is in the first week of January 2027 (I have taken Monday 4 January as its first day; the lead has
not given the date). The teacher in charge needs this live, set up and approved by the timetable committee before then.

## What the lead decided (3 and 4 December 2026)

- **Classes mostly move together** ("Mostly together"), so each programme row says who it is for: everyone in the
  event, a level, or some classes. A split or a rotation is just a few rows. No station or rotation planner.
- **Two kinds of busy people** ("Yes, two kinds"):
  - the **programme team** (for orientation: the form teachers and the organisers) is busy for all the programme hours
    of each day: their lessons with other classes then go to relief as backups, and they cannot be picked for relief,
    invigilation or another event;
  - **row leaders** (say, the teacher running the library visit) are busy only during the rows they lead and free for
    everything else.
- **Student leaders are not in the first version** ("Not now, note it"): older students helping (peer support leaders)
  are written into a row's text, e.g. "with 12 student leaders". The app does not track which students are away.
- **Built inside the existing event** ("Inside the event"), not as a separate kind and not as many small events.
- **A replacement for someone away covers only the days they are away** ("Only days away", 4 December), not the rest
  of the programme.

Accepted without objection when proposed (3 December), the same as events today:

- The teacher in charge sets it up and sends it to the timetable committee; every later change that shows on the main
  site waits for approval again; replacing someone who is away goes on at once.
- Students see their class's rows on their own page; teachers see the rows they lead, or the whole programme if they are
  on the team; the relief team sees the lessons that need cover.
- Printing: the whole programme day by day, and a one-page sheet per class for form teachers to hand out.
- A row may have no leader (e.g. "10.00–10.30 Recess, Canteen").
- Programme times may be any time, not only period starts and ends; lessons a time cuts into are flagged.
- Outside its rows a class has its usual lessons.

## Goals

1. A teacher in charge who has never done it can set up a five-day orientation programme for one level, with a
   whole-school assembly on day one, without help, in well under an hour.
2. The main site shows each class's real day: the programme's activities with their times and places, and its usual
   lessons in the gaps.
3. The people running it are protected exactly as decided: the team for the programme hours, leaders for their rows.
   Relief, invigilation and other events never put them down for something then.
4. Lessons that stop, lessons that need backup and rooms held are worked out from the rows, so relief and exams see the
   truth.
5. One thing for the committee to approve, with changes listed in plain lines.

## Non-goals (not in this version)

- Student leaders or any single students pulled out of lessons (noted for later).
- A station or rotation planner.
- Copying last year's programme into next year's event.
- Bringing a programme in from Excel.
- Sending the programme by Telegram or e-mail.
- Attendance.

## Anti-goals (failures even if it works)

- **An event without a programme changes in any way.** Every event made so far, and every new "one block" event, must
  give exactly what it gives today: same lessons stopped, same busy people, same pages, same approval lines.
- A protected person shown as free to relief or to the exams committee during their busy time.
- A setup screen that needs the builder to explain it. If a teacher in charge has to ask how to add the second day, it
  has failed.
- Exam or relief pages slowed down noticeably by programme events.

## Constraints

- **Where the answers come from.** Every part of the app that asks which classes are out, and when, gets the answer from
  one function, `exams.days._windows(sched, date, model, bnds)`, which returns one `(start, end)` per class (11 callers in
  `exams/days.py`, `events.py`, `published.py`, `relief_links.py`, `schedules.py`). Who is busy comes from
  `exams.schedules.event_busy`, which feeds `elsewhere`/`busies` (other events' and exams' clash checks, invigilator
  picks) and `relief_links._windows_of` / `Links` (relief's Free then, its picks, Who's free, week so far, backups).
  `days._rows` already accepts several windows per class (`{class: [(start, end), ...]}`).
- **The 12-hour clock trap.** The published model's `times` are written as a 12-hour clock with no am/pm ("1.00" is
  13:00). Build period times from `exams.days.bounds(model)` only. Store programme times as 24-hour "HH:MM".
- The lists are worked out from the timetable on the main site. They are only right for January once the 2027
  timetable is published there; the existing "weekly timetable changed since the schedule was made" check applies.
- "+ New event" needs the school calendar's terms (relief settings). 4 January 2027 must be inside a term there.
- Times shown on pages follow what each page already does (the published timetable and its phone day list write
  "1.00"; the exams pages write their own way).
- The repository is public: made-up names only in tests, notes and screenshots; check for the school's full name and real
  people's names before any push.

## Approaches considered

1. **A Programme tab inside the existing event (chosen).** The rows become the answer to "which classes are out, when"
   and "who is busy, when", in the same two places every module already asks, so relief, exams, the main site and the
   own pages pick them up together. Today's "Who goes" becomes the programme team; row leaders are added. Approval,
   relief backups and the pages are reused. Trade-off: it changes the heart of events, which relief and exams lean on,
   so it needs careful testing, including on the school's real timetable. Chosen by the lead: one thing to approve, the
   team protected all day, and the best chance of being ready for 4 January.
2. **A separate "Programme" kind next to Exam, Common test and Event.** Cannot disturb today's events, but approval,
   relief links, the main-site layer and printing would all be built a second time: the largest job and the least
   likely to be ready for January.
3. **A programme screen that makes one plain event per row behind the scenes.** Nothing at the heart changes, but the
   committee would approve twenty events instead of one, and the team could not be kept busy in the gaps between rows,
   which breaks the two kinds of busy people. Dropped.

## The design

### Choosing a programme

The event's **What and when** tab gets one new line, **How it runs**: `One block each day` | `A programme of activities`.
Every existing event, and a new one by default, is "One block each day" and works exactly as today. The New event form
gets the same line, so orientation can be a programme from the start.

When an event is a programme:

- The **Each day** table, **Where** and **Venues in school** leave What and when (each row has its own place). In their
  place: "The Programme tab sets each day's activities, times and places."
- A **Programme** tab appears between What and when and Who goes.
- **Who** stays: it says who can be in the programme. A new tick **Whole school** ticks every level (and is ticked when
  every level is). "Or pick classes" stays.
- "Who goes" is renamed **Programme team** for a programme event. Its four ways of filling it stay, but the two that
  follow classes get a pick of **which classes**, because a programme's Who is often the whole school (for a day-one
  assembly) while the team is only one level's form teachers: "Form teachers of [Sec 1 ▾]" and "Teachers who'd teach
  [Sec 1 ▾] then". The pick lists the event's levels, then "Some classes…"; nothing is picked until the person picks.
  "Teachers who'd teach them then" adds the teachers whose lessons with those classes stop during the rows those
  classes are in. (My call, from the builder check: without the pick, one click would put every form teacher in the
  school on the team, busy all week, with their other lessons sent to relief.)
- Switching back to one block keeps the rows (unused) so switching again brings them back. (My call.)

### The Programme tab

```
 Programme                                    Mon 4 · Tue 5 · Wed 6 · Thu 7 · Fri 8
                                               (5)    (4)    (3)    (0)    (2)     ← rows each day

 Monday 4 January · Week A Monday
 From   To     Activity           For             Where                 Led by
 07:30  08:30  Opening assembly   Everyone        Hall                  Mr A ✕  Ms B ✕   +
 08:30  10:00  Form time          Sec 1           Own classrooms        ☑ Form teachers
 10:00  10:30  Recess             Sec 1           Canteen               (none)
 10:30  12:00  School tour        1A, 1B, 1C, 1D  Around the school     Mr C ✕            +
 10:30  12:00  Library visit      1E, 1F, 1G, 1H  Library               Ms D ✕            +
                                                                                   ⧉ copy row   ✕ remove
 [+ Add a row]   [Copy this day to…]   [Print the programme]  [Print class sheets]

 Classes on Monday: 1A–1H in the programme 07:30–12:00, lessons as usual after.
 Everyone else: in the programme 07:30–08:30, lessons as usual after.
```

- **Days**: a chip for each date of the event that is a school day, with its number of rows; a date that is not a school
  day shows greyed out with "Not a school day". A day with no rows means the event does nothing that day.
- **A row**: From, To (24-hour, any minute; From before To), Activity (1 to 80 characters), For, Where, Led by.
- **For**: the same control as the event's Who, defaulting to **Everyone** (all classes of the event); or one or more of
  the event's levels; or some of its classes.
- **Where**: one or more school rooms from the published timetable; or **Own classrooms** (each class in its home room,
  `model.classes[].home`); or typed words for somewhere that is not a room ("Around the school", "Field", "Science
  Centre"); rooms and words together are allowed ("Hall, then the field").
- **Led by**: names from the same list as the team (published teachers and staff added in the accounts), and a
  **Form teachers** tick that makes the form teachers of the row's classes its leaders. No leader is fine.
- Rows are kept in order of From, then Activity.
- **⧉ copy row** puts a copy just below, for the next group (change its For and Where).
- **Copy this day to…** opens a list of the event's other school days with ticks. Days that already have rows say so;
  copying replaces their rows after one confirm ("Replace the 4 rows on Tue 5 Jan?").
- Under the rows, a plain summary of each class group's day, so the person can see what they made.
- Saving works as on the other event tabs today.

### What a class's day becomes

- A class is in the programme during each row whose For includes it; the event's window for that class that day is its
  rows (several spans), not one block.
- **Its lessons stop** in every period a row of it overlaps, even partly (my call: a class cannot be in two places; a
  row ending at 10.00 stops a 9.50–10.30 period). As today, a lesson with several classes stops only when every one of
  its classes is held. Each cut is listed under Clashes ("Mon 4 Jan: Form time ends at 10.00, in the middle of 9.50–10.30;
  that period stops for 1A–1H.").
- Periods no row touches run as usual.
- A class in two rows of the same event at the same time is a **clash** that stops the event from being sent ("1E is in
  School tour and Library visit at 10.30 on Mon 4 Jan.").
- A class held by another exam, test or event at the same time is a clash, as today.

### Who is busy

- **Programme team**: busy each programme day from the start of that day's first row to the end of its last row (the
  "programme hours" of that day), gaps included. Their lessons with classes outside the programme then need backup; their
  lessons with classes in the programme stop.
- **Row leaders**: busy during each row they lead. Their lessons with other classes during the row need backup.
- Someone on the team who also leads a row is busy as the team (the longer).
- **Busy means**, everywhere the event's "going" list counts today: left out of relief's Free then and its picks; not
  picked or offered as an invigilator; flagged by other events; counted busy in Who's free; their programme periods
  counted in relief's "week so far"; lessons needing backup sent to relief as backups on approval, as today.
- **Clashes that stop sending**: a leader or team member not free (away, a "Not available" Must rule, another duty or
  event) during their busy time (as today's people lines, per row for leaders); a leader leading two rows that overlap.
- **Duties at the event** stay as today (free text); "Who" picks from the team and the leaders.

### Rooms

- A room in a row's Where is held only during that row. "Own classrooms" holds each class's home room during the row.
- A lesson still running in a held room then (its room, or its wet-weather room) is flagged, not moved, as today.
- Rooms freed by stopped lessons are listed on the Lessons tab, as today.

### Lessons tab

The three lists as today (lessons that stop, lessons that need backup, lessons that run), from the rows; each backup says
who and why ("Ms D is at Sec 1 Orientation: Library visit").

### On the main site and the own pages

- **A class's timetable on a date**: one block per row, with the activity and place ("Library visit · Library"), headed
  by the event's name; its usual lessons in the gaps. Crossed-out lessons as today.
- **A teacher's timetable on a date**: the team sees one block "At event: Sec 1 Orientation" over the programme hours;
  a leader sees "At event: Sec 1 Orientation, Library visit · Library" over each row they lead.
- **A room's timetable**: held during the rows that use it.
- **A student's own page (`/me`)**: for each day, their class's rows with times and places, and "lessons as usual" for
  the gaps and after the last row.
- **A teacher's "My exam and event duties"**: the team sees each day's whole programme; a leader sees the rows they lead
  (with who else leads them); both see their lessons that need backup and who covers them, as today.
- The banner during an approved event, and the event's row on the Exams and events listing, as today; the listing's
  place says "Programme: 14 activities over 5 days".

### Printing (Programme tab)

- **Print the programme**: a PDF, one page per day: every row with times, activity, for, where and led by; the team
  listed once at the top.
- **Print class sheets**: a PDF, one page per class of the event: its rows for every day, with "Lessons as usual" in the
  gaps, its form teachers and the teacher in charge at the top.
- Made the way exam printouts are made (`exams/printouts.py`, reportlab).

### Approval and later changes

- Sending, approving, sending back and withdrawing as today.
- The committee's list of what it changes on the main site gains programme lines, one per changed row, by date:
  "Mon 4 Jan: Library visit 10.30–12.00 for 1E–1H in Library, led by Ms D: added." / "…: removed." / "School tour: now
  10.45–12.00." Changing How it runs is one line.
- **When the timetable is published again** after a programme event was sent or approved (likely before January: the
  real student list comes mid-December), it works as for exams today, and only for programme events (one-block events
  stay as they are): the event and its line on the Exams and events listing say "The timetable was published again
  since this was approved. Check the Programme and Lessons tabs." The approved programme stays on the main site,
  worked out against the new timetable. A row naming a class, room or leader the new timetable no longer has is shown
  in red on the Programme tab ("1H is not on the timetable now") and listed under Clashes, and the event cannot be
  sent until it is fixed. Fixing it is an ordinary change that waits for approval. The stamp is kept on programme
  events only, so one-block events' approval fingerprints do not change. (My call, from the builder check, following
  the exams rule.)
- **Someone is away** (approved event): the person away may be on the team or a row leader. The lead decided (4
  December 2026, "Only days away") that **a replacement covers only the days the person is away**:
  - The card asks **Who is away**, **Which days** (ticks of the programme days from today on; today ticked first), and
    **Who takes it**, which offers people free for the whole of the away person's busy time on each ticked day.
  - The replacement stands in on the team, or in every row the person leads, on those days only. On the other days the
    person is back as before, with no approval needed. It goes on at once and is listed under Done without approval
    ("Ms E stands in for Mr F on the team on Tue 5 Jan."), as today.
  - The event keeps a list of stand-ins by date (for the team and for each row); every list of who is busy, the pages
    and the printouts read the stand-in on that date. A row led through the Form teachers tick takes a stand-in the same
    way, by date, for the form teacher who is away.
  - A stand-in can be taken off again (the person came in after all) from the same card, also at once.
  - This differs from one-block events, which keep today's rule (the replacement takes the person's place for the
    rest of the event).

### Limits and checks on save (my calls)

- At most 40 rows a day; times "HH:MM" between 06:00 and 20:00; From before To.
- A row's For only from the event's own classes; rooms only from the published timetable; names only from the published
  teachers and the staff list; typed place at most 80 characters.
- Removing a level or class from the event's Who that a row uses asks first and takes it off those rows.
- Rows on dates outside the event's dates are dropped when the dates change, after one confirm.

## Left to the builder

- The stored shape of the rows. A guide:
  `runs: "block" | "programme"` (missing means block) and
  `programme: {"2027-01-04": [{id, from, to, what, for: {all} | {levels} | {classes}, rooms: [], place: "",
  own_rooms: bool, leaders: [], form_teachers: bool}]}`.
- How `_windows` and `event_busy` give several spans per class and per person, and how their 11 callers and the relief
  links take them. One way: a new function that gives `{class: [spans]}` used everywhere, with the old one-block events
  giving a list of one, so the "one block" path is provably unchanged.
- Stopping a period a row only partly covers: e.g. widen each row's span to the period edges it touches before it is
  given to `_rows`, while pages show the exact times.
- The tests: a programme event and a one-block event side by side through every list (lessons, backups, busy, relief
  Free then, invigilator picks, published day, `/me`, my duties, approval lines); the one-block outputs compared with
  today's code for the existing test events; a check on the school's real timetable (counts only) with a made-up
  orientation week for Sec 1.
- Build order. If time runs short before January, printing can go in a second pull request; everything else is needed
  for 4 January.

## Not decided, to watch

- Whether a programme should be copyable from one event to another (next year's orientation): not in this version.
- Whether the teacher in charge should see the committee's approval lines before sending: as today, they do not.
