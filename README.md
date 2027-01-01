# School timetable app

One deployment per school. The timetable committee builds the setup step by step and downloads it with the timetable
skill; an AI agent outside the app (Claude with the skill, say) makes the timetable from them; the committee uploads
the result, checks it and **publishes**. Teachers and students then open the published timetable and download PDFs.
Everyone signs in on one page: staff with their own name (a username and password, or their personal code), students
with their personal or the shared student code. The **Admin page** (below) decides who is who. The shared codes in the
table keep working until an admin turns them off on the admin page's **Ways in**. The app does not generate timetables itself.

| Code (Railway variable) | Who | What they see |
|---|---|---|
| `COMMITTEE_CODE` | timetable committee | the setup editor, the downloads, Edit and Publish, publishing, the personal student codes |
| `TEACHER_CODE` | teachers | every class, teacher, room and student timetable, the lesson search, Who's free (at a time, or a time when chosen teachers are all free), PDFs |
| `HEADS_CODE` (optional) | heads of department | every step to read except Download, Edit and Publish and Students; everything on step 5 (who teaches which class and group, new groups and bands, moving rows between bands), and new teachers (marked provisional until the committee confirms them) to change; a refused change is skipped and reported, and the rest of their work is kept |
| `ANTHROPIC_API_KEY` (optional) | the committee, in Railway | with it set, step 8's Warnings tab has a box to type a request in words (**Ask in words**); only those words go to Anthropic. A server that still has `AI_PROVIDER=anthropic` and `AI_API_KEY` from an earlier version has the box too |
| `TYPED_REQUEST_MODEL` (optional) | the committee, in Railway | the model that reads the words, `claude-opus-5-5` unless set (with the earlier `AI_API_KEY`, the model `AI_MODEL` names); `mock` is a practice reader that needs no key |
| `STUDENT_CODE` | students | class timetables and **Build my timetable** (pick class and groups), PDFs of those |
| personal codes (made by the app) | one student each | only that student's own timetable and its PDF |
| personal teacher codes (made by the app) | one teacher each | the Relief module and everything the teacher code opens |

**Relief.** The home page has a **Relief** tile for a teacher signed in with their own personal code or password. Stage 1 gives each teacher a
code and a Relief home (their name, their timetable, and for the relief team the way to the settings). Stage 2 adds
relief requests on the Relief home, in tabs that show only to those who may use them:
- **Every teacher:** **Ask for relief** (today, tomorrow or up to 10 dates; the whole day or some periods; a reason;
  their lessons then, read from the published timetable, each with work: text, a link or files; the reporting
  officer), and **My absences**: everything asked or planned for them, where they set or change the work
  (the relief teacher acknowledges; the absent teacher only sets work), mark a lesson not needed, or cancel with a line saying why.
- **Who submits.** Everybody asks for themselves. A school leader, HOD or SH also submits for the staff whose **reporting officer** they are
  (set for each person on the admin page, **Staff**), on **Relief Planning**; the relief team for anyone. The officer in the account is the one told; a
  teacher with none there names one when they ask.
- **Who assigns.** Up to **two heads a department** are chosen in **Relief settings**. Only they, and the relief team, assign the relief of its
  people: on a request, before the lesson's day, never for themselves (the other head does), and never for an exam or event. Their choice is
  final. They do it on **Planned Relief Assignments**, which opens for them on **My department**: **Assign**, **Combine**, or **NTL** (non
  teaching relief), which leaves a lesson, or every lesson of a request, to the relief team and the AI, which then need not wait for
  19:00. **Take NTL off** undoes it until somebody is approved. On the day itself only the relief team assigns.
- **What the two heads are told** on Telegram: each new request; what is still to deal with, 3 and 1 school days before at 07:30; at 18:00
  the school day before, what is open and who was assigned; and, for their information, an MC sent in today. Never the reason or remarks.
- **Relief Planning** (the relief team, and reporting officers among school leaders, HODs and SHs): relief for a colleague; whoever may assign it also chooses a
  relief teacher for each lesson from its "free then" list (same department and subject first, most periods left first,
  Flexi Adjunct Teachers marked, anyone over a checked limit dimmed but still choosable) or leaves it open; **Planned by me**, where each absence opens with Choose on its open lessons; and **Download** of the relief
  sheet for a range of dates (every absence with lessons then; never the reason). A bar beside each name on the list
  shows the periods they have left: their allowance less their lessons, other duties and relief in the two weeks (an Odd
  week and the Even week after it). The app's own picks use the same order.
  Two other ways to settle a lesson: **Combine with another class** and **Self-study** (below).
- **The relief team:** **All Relief Requests**: every absence, who sent it and how, the work,
  the relief chosen or open, cancellations, and what is new since they last looked, with **Edit** on each request that is
  still to come (below, "Changing a request").

**Combining classes and self-study** are for the relief team (**Combine** and **Self-study** on a row of Today's Relief
Assignments) and for the two heads of the department (**Combine** on Planned Relief Assignments, both on Relief Planning).
- **Combine** lists the teachers who teach another class through the whole of that lesson: the same band first, then the same
  subject and level, then the rest, each with their class, room, how many students the two classes make and the seats of the room
  (said when they may not all fit, never refused). The one chosen takes the class in with their own, in their own room; they are told
  and acknowledge as for any relief, and it adds nothing to their relief count. The app never combines classes by itself. For part of a
  lesson, split it first. If the teacher is away, or no longer teaches then, the row says they can no longer take both classes.
- **Self-study** means no relief teacher: the class works on its own. The lesson stays on the day's list and on the relief sheet as
  "Self-study, no relief teacher", the absent teacher is told and can still set work for it, and **Relief needed after all** undoes it.
  A lesson that already has a relief teacher lets them go, and they are told.

The tabs are in three groups, and people see the ones they can use: **For me** (My absences, Ask for relief, Reliefs I'm covering,
Scheduled hours), **Daily relief** (Today's Relief Assignments, All Relief Requests, Planned Relief Assignments) and **Planning and
reports** (Relief Planning, Term Relief Report, Weekly summary). A red number on Reliefs I'm covering counts the reliefs from today
on that the person has not acknowledged.

Stage 3 is the relief team's module and everyone's cover list:
- **Today's Relief Assignments** (the relief team; school leaders, HODs and SHs look only): the page for a date. Every lesson needing cover, with its pick: the planner's choice, the
  AI's pick by the school's rules, or the app's own order when there is no AI. The team can **Approve**, **Approve all
  waiting**, **Change** the pick, **Split** a lesson into parts (each with its own relief teacher) and **Join again**,
  **Keep** the relief when a teacher asks to change it, or **Fill now** to pick at once. **Copy WhatsApp message** copies the
  team's morning message with the date of the day shown and the name of whoever is on duty (changed in the box that opens); its wording
  is in Relief settings, with `{date}` and `{name}` where those go.
- **Planned Relief Assignments** (the relief team, school leaders, HODs and SHs): every relief on the school days after today, by date, for the next two weeks or the rest of the term. School leaders, HODs and SHs assign here before the day itself: **Assign**, **Combine**, and **Change** or **Take off** on their own choice. What they choose is final, with no approval, except on their own absence, where it is a suggestion the relief team approves. They cannot change a relief that somebody else has settled. For the relief team the tab only shows. **Open this day** goes to Today's Relief Assignments on that date. A relief teacher who has since been given a duty, an event or a lesson then is marked "no longer free then: change it", and the day's heading counts them; the relief stays theirs until somebody changes it.
- **Reliefs I'm covering** (every teacher): the reliefs sent out to them (below), with **Acknowledge**, the work and its files.
  **Request to change** shows only while **Let relief teachers ask to change** is ticked in Relief settings (it starts off); else
  they are told to contact the relief team directly. Requests already made stay for the team to settle.
- **Term Relief Report** (the relief team): how many relief periods each teacher has this week and this term, by department, with a
  Download; a name opens that teacher's reliefs.
- **All Relief Requests** (the relief team; school leaders, HODs and SHs look only): click a request, or one of its dates, to open that day on Today's Relief Assignments. It also shows "Not acknowledged" (an absence a head planned that the absent teacher has not acknowledged, or one with a relief today that has reached its relief teacher and is not acknowledged) and each absence's relief status.

Stage 4 is Telegram: the school's own bot tells people about relief on their phones, and they answer there. It is off
until somebody makes the bot, sets `TELEGRAM_BOT_TOKEN` and presses **Connect the bot** in Relief settings
([docs/DEPLOY.md](docs/DEPLOY.md#6-telegram-for-relief) has the steps). Each person links their own Telegram with
**Link Telegram** at the top of My absences (and unlinks it there, or with `/stop`). Whoever is not linked finds their
reliefs and absences in the app, as before; somebody unlinked because they blocked the bot sees why on their Link
Telegram card.
- **Relief teachers** get their relief once the relief team has approved it and sent it out (or a head chose them when
  planning), in school hours alone, with the work and a link, and **Open in the app** for the files (no file is sent on
  Telegram), and press **Acknowledge**, or **Request to change** when Relief settings let them (they say why in one line). A relief told before its day
  is told again 24 hours before and on the morning itself. They are told when it is moved, kept or no longer needed, and
  when an exam or event stops the lesson or it is on again.
- **Absent teachers** are told of relief somebody else planned, with a button that opens the app to set work and one to
  cancel (one line saying why, then a second press; not for an exam or event duty's backup, which the exams committee
  or the event's teacher in charge stops). They are told who covers each lesson once that relief
  teacher acknowledges (when that is in the evening or at night, they are told at 06:45 the next morning), and are reminded once to set work, at 07:30 on the day itself, while a lesson of that day has
  none. `/relief` asks for relief on Telegram with the
  app's own questions, work and files included; a lesson takes as many messages as wanted (a text, then a file) until
  **Next**; All Relief Requests then says "asked on Telegram".
  A question that does not go is sent again by itself a few times; if it still does not, the bot says to type anything, which has
  it asked again.
- **Reporting officers** are told who is away and when, with the kind of reason alone; the Ask for relief form and
  `/relief` say when the reporting officer is not on Telegram, so the teacher tells them.
- **The relief team** gets the morning message (06:30, a setting; not a member away the whole day) with everything
  waiting for today and who is away; a
  late request for an absence for today sent after the morning message and before the cut-off (14:00, a setting), once
  its picks wait for approval; "Relief needed again" when an approved relief's teacher is away then; "Relief teacher no longer free" when they have something else then (to the head who chose them, too); an alert when a
  teacher blocks the bot; each request to change with its new pick and an **Approve** button, a report of who has not
  acknowledged (once for each relief, 30 minutes after it was sent out, a setting, and not before an hour before the first period) with **Remind them again**, one all
  clear, what was cancelled by a person, and a weekly summary (Friday 15:00, a setting). Between the cut-off and the
  next morning message nobody on the team is pinged about a new request.
- On **Today's Relief Assignments** a relief is approved with **Approve**, then told with **Send out** (a row's own, or **Send out {n}
  approved** at the top; on Telegram, **📤 Send out to {name}** after **Approve**). Sent out outside school hours (from
  the earliest send-out time, 06:45, to the cut-off of a school day), it is held and goes at the next school day's
  earliest send-out time (06:45; sent out on a Friday evening, on Monday). A head's own choice in
  Relief Planning (for a colleague) is approved and sent out when it is planned. A relief sent out says when its teacher was
  told, or that they are not on Telegram, with **Remind** beside it and **Remind all not acknowledged** at the top. After
  the cut-off Today's Relief Assignments opens on the next school day. **Weekly summary** is a new tab with any week's numbers.

What people do there is checked as on the app's own pages and written in the **History** (by that person, "Telegram"). A
message goes once: when it cannot be known whether it went, Today's Relief Assignments says "May not have been sent: remind them" and it is
not sent again by itself. While Telegram is down nothing is given up: what waits goes when it is back, if still true.
A line the bot does not read (not a button, code, command or answer) is answered "I can't read messages here."

Nothing reaches a relief teacher before the relief team approves it and sends it out, or a head chooses them when
planning, in the app or on Telegram, and nothing reaches them on Telegram outside school hours. The AI picks from
19:00 on the school day before the lesson (**The AI starts picking at** in Relief settings), so that the two heads of the department
can assign first; a request sent after that, or on the day, is picked for at once, and **Fill now** never waits. The teacher who is away sees the relief teacher's name in My absences once it is sent
out, with "not acknowledged yet" until that teacher acknowledges ("not told yet" when it was sent out outside school hours and has
not reached them; "Being arranged" before it is sent out, and while the relief teacher asks to change). The times are in **Relief settings**; `docs/DEPLOY.md` (section 6, "When messages go") has what
goes when. The published timetable on a date, with the relief in it, comes later.

**Changing a request.** The absent teacher (on My absences, **Change dates or times**), the head who planned it (on
Planned by me, the same button) and the relief team (on All Relief Requests, **Edit**) can change a request's dates or
times with the controls of Ask for relief: Today, Tomorrow or Pick dates, and the whole day or some periods. Before
**Save the change**, "What this change does" lists each lesson: **Kept** (it keeps its relief teacher, approval,
acknowledgement and work), **Added** (a relief teacher is picked for it, as for a new request) or **No longer needed**
(its relief ends, and a relief teacher already told is told so). A lesson of an earlier day, or one of today that has
started, always stays. The checks are those of a new request (school days only, no overlap with the teacher's other
absences, a lesson shared with a co-teacher who is there needs no relief: tick **Ask for relief anyway** on it to ask for
relief all the same), and a reason for the change is optional. Opening the controls again starts from the dates and times
last chosen, so a request cut back today (a lesson under way stays) shows "Nothing changes yet." When
somebody else saves from an older list, the save is refused with "look again". All Relief Requests then says who changed
it and when, and shows it as new. A backup made for an exam duty or an event cannot be changed this way: it follows the
exam or event schedule, so change the duty instead.
- **Relief not needed** on one lesson takes an optional reason everywhere: My absences, Planned by me, the Edit view
  ("Or change one lesson", with **Needed again** to undo it, or **Ask for relief anyway** on a lesson the app marked because
  a co-teacher is there) and a button on each row of Today's Relief Assignments. On a row that is one part of a split lesson
  it reads **Relief not needed for the whole lesson** and ends every part. Once a lesson is over, neither can be marked. In
  the Edit view a lesson's step keeps the Edit open (what was chosen above it stays); the Edit sits under the table, the
  width of the card, so a phone reaches every control.
- **Cancel** the whole request is on the Edit view too ("Or cancel the whole request"), and needs a reason, as before.
- **On Telegram:** when somebody other than the absent teacher changes the request, marks one of its lessons not needed
  or cancels it, the absent teacher is told what changed and by whom (never the reason typed). When a change adds a lesson
  to a request, the absent teacher is asked to set work for it. The head who planned a request is told the same way when somebody else
  (the relief team, or the absent teacher) changes it or marks one of its lessons not needed; a head who is also on the
  relief team gets the team's message alone for a change of today. When anyone changes a request for today, the rest of
  the relief team is told (who changed it, when it was not the absent teacher). The counts in these messages are of lessons that need relief:
  a lesson a co-teacher is there for counts for nothing, and a change of today that moves only such lessons pings nobody. A reporting officer who was told of the absence is told the new dates and times (with the kind of reason alone). Relief teachers already
  told hear "no longer needed" or "cancelled", as before. When several changes come close together, only the last is told.

Relief also knows what approved exams and events do to a date (stage 3 of exams and events): a lesson whose every period stops for an exam or event shows as "Not happening" and needs no relief while it is stopped (if the exam is withdrawn, an absence sent meanwhile asks for its relief again); someone on an exam duty or going to an event is not offered as free then (a fold under the list says who and why) and cannot be chosen; their duty minutes count in "week so far"; and an absence may be sent even when every lesson stops, because the duty must be replaced and the exams committee sees who is away. The forms list the teacher's duties on each date. An absence sent before the exam or event was approved shows such a lesson as "Not happening", and it cannot be given a relief teacher. The relief team's pages know the same: such a lesson is not picked for, approved or counted (Today's Relief Assignments and Reliefs I'm covering say "Not happening", and a relief given before stands again if the exam is withdrawn); nobody on an exam duty or at an event is picked, and an approved relief who is given a duty then is flagged; Today's Relief Assignments says which duty the teacher of a backup is on; and Term Relief Report's "Week so far" and the numbers the AI is given count exam and event duties and leave out lessons that stop.

The reason for an absence, and its remarks, and whatever is typed as the why of a cancel or a change, are seen only by the absent teacher (not the remarks), whoever entered it, their reporting officer and the relief team; other school leaders, HODs and SHs see who is away, when and which lessons, not why; on
Telegram the reporting officer is told its kind alone (the one chosen from the list; for Others, "Other", never what was typed). The list is the school's own,
kept in `relief/absences.py` and `static/relief-form.js` (the two are the same). Each
relief save is one line in the **History**, never with the reason. Relief reads the teachers from the published timetable, so publish first. **Relief settings**
(the committee page's header link, or the Relief home for the relief team) hold the Flexi Adjunct Teachers' role, the
relief rules in words, the limits the app checks, who is left out of relief from one day to another (**+ Leave someone out**, under "Never give relief to": nobody, the AI included, can give
them relief on those dates, it ends by itself, and relief approved to them already stays and is listed there), the times and the school calendar (terms, which week each term
starts as, holidays; **Add MOE's 2027 terms** and **Add MOE's 2027 holidays** fill in the dates kept in `static/sgcalendar.js`, where each new year is added
by hand from MOE's and MOM's releases, and nothing is saved until Save); they connect the Telegram bot, list who is linked and who is not, and show the relief team the messages
that could not be sent, or may not have been, since Monday (not reliefs, reports or all clears); they show management, the
relief team and the other staff who teach no lessons, which are set
on the admin page (roles, the **Relief team** tick, and the staff added there). The committee downloads the
personal teacher codes there as a list (CSV) or as slips to print. Like the personal student codes, they are made from
each name and `SECRET_KEY`, and are off without it.
**Clear test requests**, on the same page, takes relief requests that were only tests out of the app: whoever may save the settings ticks them,
types CLEAR, and they go with their relief, files and Telegram messages; nobody is messaged. A request changed since the list was opened is left.
They are kept 30 days with **Put back**, then deleted for good. Requests that come from an exam or event are not offered. The History says who cleared how many.

**My views.** On the published timetable, a head of department or subject head who signs in by name has a **My views** tab:
up to 4 saved views, each a row for every chosen teacher or class over the Odd and Even weeks on one page. A view starts from
a department (or the whole school) and takes teachers, levels and classes; lessons that fit are in colour, the others grey.
Each change is saved at once on the person's own account (`views` in `accounts/people.json`), and only they see it. A teacher
renamed as the same person at publish is renamed in every view. **Print or save as PDF** gives A4 pages, one week and at most
17 rows a page. The shared heads' code does not get the tab.

**Exams and events.** The home page has an **Exam timetable** tile (`/exams`) for the exams committee and the timetable committee, and a **Special timetable** tile (`/specials`) for everyone signed in by name, who can make one there; the top bar has a tab for each. For exams, everyone else signed in by name has a **My exam and event duties** tile instead, which opens the same page for their own exam and event duties and the events they are in charge of (stage 4, below). Two ticks on the admin page's Staff list, each with an end date, give the committees, and each stops by itself after that day: **Exam committee** (the exam pages; the Exam timetable tile then says "Until" and the date) and **Events committee** (special timetables: it changes and approves every one, and the Special timetable tile then says "Until" and the date). One tick does not give the other. No one else can use the exams themselves, because they show student names, seats and access arrangements. The exam settings page shows that list but does not change it. Stage 1 is the committee's own working: set up an exam or a test, say which levels and days it covers (a whole day or part of a day), fill in the papers (by hand or from an uploaded paper list) and their times, and check the paper times. **Make** then stops the lessons that fall inside the exam, frees their teachers, seats the students in the exam rooms, and picks invigilators (or leaves the teacher of the lesson in the room, for a test). The committee can move a class to another room, set the invigilators by hand, and print the seating plans, the roster by day and the lessons sheet, or download the Excel. It needs the Relief **school calendar** (to know which timetable day a date is) and the personal teacher codes (to know who is on the staff), and reads everything from the published timetable. Stage 2 adds approval: the exams committee presses **Send to the timetable committee** once Make is done, nothing has changed since Make, and the paper times have no errors (the other checks are for the timetable committee to weigh), and the timetable committee approves it, sends it back with a note, or withdraws it; later changes wait for a second approval, except an invigilator who is away, who can be replaced at once and is listed as done without approval. Only the approved copy reaches the main site: the published page gets a **date box** (lessons that do not happen are crossed out and the papers and duties are drawn in), a banner, an **Exams** tab, a teacher's **My exam duties** and a student's **My exam timetable**. Sending, approving, sending back, withdrawing and replacing someone away are also written to the **History**. The shared student code sees classes, rooms and times only, never teacher names, duty rooms, rosters or prints. No message is sent to students or teachers about papers, seats or duties yet.

Stage 4 adds **events** (a learning journey, a camp): anyone signed in by name (with their code or their password) starts one with **+ New event** and is its teacher in charge (the timetable committee may too, naming one); only the teacher in charge and the timetable committee open or change it, and the exams committee does not manage events. The timetable committee can give an event to another teacher in charge (**Change** beside the name in its heading): at once, with no approval, and the one before no longer opens it. The event says which classes and days (a whole day or part of one), where it is, and which school rooms it takes; the teacher in charge fills the **going** list (form teachers, teachers who would teach those classes then, a department, or picked people) and sees who is free then and whose lessons need a backup. The lessons of the event's classes stop, and a lesson that uses a taken room is flagged. It goes through the same approval (each save and each step is written to the **History**), and only the approved copy reaches the main site: event blocks on the date box, the banner and the **Exams and events** tab, a teacher's **My exam and event duties** and a student's own timetable. The shared student code sees only the event's name, where and time. When a schedule is approved, the lessons of each person on duty or going that still run during their duty become **backups sent to the relief team as planned absences** ("Invigilating: {name}" or "At event: {name}", by the exams committee or the teacher in charge), one record per person. Backups show in the relief team's All Relief Requests and to the person on duty, who sets work; the relief team's picks cover them like any other planned absence. The Lessons tab shows where each backup stands and gives the committee a **Handled ourselves** tick for cover it arranges itself (nothing is sent for it; each tick is written to the **History**): that is how the committee stops a backup, since a backup cancelled inside relief comes back at the next sync (which runs straight after the cancel). Someone's own absence wins over a backup, and when it is cancelled the lesson goes back to the backup at once; a withdrawn or changed schedule removes only lessons still to come, and a new publish brings the backups in step at once. On Telegram (relief stage 4) a backup is told as any planned absence is: the person on duty hears that relief is planned for them and is reminded once, its relief teacher hears once the relief team has approved them. When the app ends a backup (a withdrawn schedule, a changed duty, **Handled ourselves**), the person on duty and the reporting officer hear it if they were told of it, and its relief teacher hears that the relief is no longer needed; the relief team and the event's teacher in charge are not messaged. A backup cannot be cancelled on Telegram. Giving the event to another teacher in charge is told to nobody. The relief teacher of a lesson an exam or event stops is told that it is not happening, and that it is on again after a withdrawal. Nobody is messaged about a duty itself (given, moved or taken away), and the exams committee gets no messages.

**The special timetable planner.** **+ New special timetable** (`/specials/new`) starts from a blank day, a template (three ready ones, the person's own, and the ones the Events committee keeps for the whole school) or an Excel sheet with the times down the side and the levels across. The planner (`/specials/<id>`) then shows each date with a column per level (or per class, with **Split**): drag an activity on, drag it to move it, drag its edges to make it longer or add levels, or draw one on an empty space; on a phone, tap a tile and then the place. An activity has its places (the classes' own rooms, or one or more rooms) and its teachers, listed in the order Class Parents, teachers who teach those levels, everyone else, and only those free then; Class Parents, once ticked, are worked out again each time it is saved, so a class goes on with its own. A recess, a lunch and going home are activities too. Clashes are red and stop it being sent; "worth a look" does not. Everything is saved as it is changed, **Undo** takes a step back, **Copy this day to the next** and **Save as a template** are under **More**, and nothing reaches the main timetable until the Events committee approves it. From a sheet, the page first shows what it read and what to check (a place it does not know, a level with nothing after its last activity, cells left out), and saves nothing until **Put these in**. **Class by class** (`?view=classes`) is the page for one class's cells, certain periods, the name and dates, and the approval. The records are `DATA_DIR/specials/`, as before, and the templates `DATA_DIR/special_templates/` (`specials/blocks.py`, `sheet.py`, `people.py`, `templates.py`; `static/planner.js`, `planner-core.js`). **Dismissal** ends a level's or class's day; where normal lessons start again after an activity the day says **Normal lessons resume** by itself. **Attach the programme** keeps a web link with the special timetable: the approver sees it, and once approved it is on the line above the timetable of everyone who has that line.

**Preview before publishing.** On step 8 and on the School calendar (**Relief settings**), **Preview as it will be published** opens the draft as the published timetable page would show it, in a new tab, for the committee only. A banner says it is a preview, how many lessons are waiting in Not placed (they are not on it) and whether a critical mistake still stops publishing. Nothing is published, and the preview has no PDF or file links.

**The published timetable's Lessons tab.** One filter (week, day, time, level, class, department, subject, teacher, room, band, or any word) and three ways to see what it finds: **Class grids** (each class's timetable as on its own page, one under another, with the lessons that match in colour and the rest faded; a class with no match is left out), **One page** (every class at once as a small timetable of blocks; a click opens the class) and **Table** (sortable, with the CSV download). The address keeps the filter and the view, so a link can be shared.

**The steps.** Start · School & day · 1 Venues · 2 Classes · 3 Subjects · 4 Teachers · 5 Teacher & TG deployment ·
6 Configuration & constraints (the school-wide settings, teacher block-outs, fixed lessons and every other rule) ·
7 Download · 8 Edit and Publish · Students. Steps 1 to 4 have the same numbers as the workbook's sheets (1 Venues to 4 Teachers);
step 5 fills its 5 Blocks and 6 Lessons sheets, and step 6 its Settings, Teacher availability, Teacher-only periods (a weekly period for teachers with no students), Study periods (time for students to study on their own, with no teacher and no room), Fixed lessons and More
rules sheets. On step 6's Teachers tab, **Give every teacher Personal Time** adds a one-hour Teacher-only period named Personal Time for each teacher, chosen from the timetable on step 8 (or the published one) and spread out so that few are away together; **Choose again** moves the hours that now fall on a lesson, and **Remove all** takes them off. Days Personal Time must never fall on (a home-based learning day) are ticked on the same card, and the ticks stay when a workbook is opened. Step 4 shows the teachers two ways, **Cards** (a column per department, a card per teacher; with one department shown its cards go across in three columns) and **Table**; the choice is
remembered in your browser. The **Roles** card is below the teachers: the teacher list is checked against it. A teacher can
have a **second department** beside their own (the committee gives it, and a head cannot): drag a department chip from
the row above the columns onto a teacher's card, or pick it in the **Second department** box (in the open card or in the
Table), or take it off with the ✕ on its chip. They then have a card in both departments' columns and are on both
departments' pages on step 5. A click on a card opens it in place to change it. A stored list of subjects a teacher could teach, from an older setup,
stays in the file untouched; the page no longer shows or changes it. Step 1 shows the rooms two ways, **Blocks** (a panel per block, a row per floor, a tile per room) and **Table**; the choice is remembered in your browser. On Blocks, tick rooms (a box on each tile, or **Tick all** on a floor) and a bar moves them together to a block and a floor, picked from the lists or typed as new ones; an open room's own **Block** and **Floor** are lists too, each with a **New …** choice. A room can carry **Equipment** and a **Configuration**, two plain notes that are only shown (in the table, on the Blocks tile, in the workbook and on the room's page) and that no check reads. On Blocks, a click on a room opens it to change; **+ Room** on a floor, **+ Floor** on a block and **+ Block** add a room (each in one step you can undo), and **New kind…** in a room's Kind box adds a kind to the school's list.

**Renaming a teacher.** Type a new name over a teacher's name on step 4 (on the card or in the Table view) and the new name goes onto their groups (step 5), their form-teacher places (step 2) and any rule that names them (step 6), in the same save. The toast says what moved, for example "New Teacher 3 is now Mdm Lee: on 6 groups, form teacher of 2A, 1 rule. Undo, at the top, brings it back." **Undo** takes all of it back, and **Put back** on the History page puts the whole rename back too. A name another teacher already has is refused ("Mdm Lee is already a teacher.") and nothing is saved. The short name beside the name follows only when it was the same as the name. Any other short name stays as it is, and the message says so, so change it too if it should be different (the short name is what the timetable prints). Sentences people typed are not changed: a typed rule or a note that holds the old name is named in the message, so it can be checked. If two teacher rows had the same old name, the name changes and their groups are left for a person to sort out. The draft on step 8 and every saved version follow by themselves: a timetable that still names the old teacher is read with the new name, with no **Re-fit**, and a timetable made by an agent from a workbook downloaded before the rename can still be uploaded.

A head of department can rename only a teacher they added themselves (one still marked provisional), and only when everything that names the teacher is theirs to change; otherwise the message says what stands in the way. Before you publish, the School calendar's Publish lists each renamed teacher who has an account or a Telegram link, under "New names since the last publish", and asks **Same person** or **A different person**. An account here means any of the things listed under **Same person** below, so a teacher with only a role is asked about too. **Publish this timetable** stays off until each one is answered. A renamed teacher who has neither is not asked about. **Same person**: their role (with its departments), committees, Admin, username, password, Google sign-in, note, "switched off" and Telegram link go to the new name. If the new name already has a Telegram link of their own, they keep it. They are signed out everywhere (if it is the person publishing, they stay signed in). **A different person**: the old account and Telegram link are removed, and the new name starts fresh. When the new name already has a username, a password or a Google sign-in of their own, the old account is removed either way. Only an admin can publish when an account is involved, and anyone else is told so there. The personal code is made from the name, so the teacher needs a new code slip either way. Not built yet: their reliefs and exam duties stay under the old name (planned).

**Form teachers.** A class can have form teachers, who take its lessons together. **School & day** has two settings for
them: what the school calls them (**What your school calls a class's form teachers**, default "Form teachers"; a school
may type "Class Parents" and that word then takes the place of "Form teachers" everywhere below) and **Most a class can
have** (1 to 6, default 2; lowering it below what a class already has is refused). On step 2 each class's form teachers
are picked in order from the step 4 list. When some class has none, **Take them from the lessons** (it asks first) fills
the classes that have none from the teachers already on their lessons of the subjects step 6 names. A line above the
table counts the lessons changed by hand and offers **Put the Form teachers on all of them** (it asks first). Only the
committee changes any of this.

**Step 2's three views.** Step 2 shows the classes as **Cards** (one card per class under its level, with its home room, its form teachers and its subjects; a click opens the card to change it), as **Bands** (a picture of how each level's subjects are banded) or as the **Table** (every field in a row). On Bands, pick a level: whole-class subjects are filled cells, and each band is a bar across its classes with its groups and sizes; a click on a bar opens it on step 5's **Banding & TG Group Editor**, which has a button back to the picture. The choice is remembered in your browser; department heads see all three and can change nothing.

**Step 3's two views.** Step 3 shows the subjects as **Cards** (a subject and its G-levels are one card: the name is typed once, the G-levels are ticked, and one periods grid has a row per G-level) or as the **Table** (a row per subject and G-level). To make a subject with its G-levels, press **+ Add a subject** in a department, type the name and code, and tick the G-levels; unticking one, or Delete, asks first when step 5 uses it, and Undo takes any of these back. The choice is remembered in your browser; department heads see both and can change nothing.

The student list goes in on the **Students** step, after the timetable is made (it is not needed to make one): paste it from Excel or a CSV, or upload an .xlsx or
.csv, with each student's ID, class and group codes; the committee can then edit each student's groups there. A student is known by their
**Student ID** only and the ID is required: a row with no ID is refused. A Name column in what you paste or upload is left out, and names are
not saved on the site (it reads them from the school's hub as a page is made). See "Student names" in docs/DEPLOY.md for what a deploy does about names already saved.
To fill groups in the app, tick students (shift-click for a run, or the top box for everyone shown) and **Add to group**,
**Remove from group** or **Move to class** for all of them at once; a group in a band replaces the student's other group
in that band. **Delete ticked** takes them off the list after a question; their hub accounts are not touched, and several deleted
together stay on the published timetable until **Update the published timetable** is pressed.
Things to fix lists students who are in none of the groups of a band over their class (so they would miss that
subject), one note per band. Having the subject in another band counts; a Note with "Exempt" and the subject ("Exempt
from MTL") excuses them; untick **Everyone takes one** on a band that is an option (it starts unticked for a band named
Option or Elective).

**Restoring.** The server keeps restore points of the setup in `setup_history/` (see Saving the setup below). When
students have no groups or bands no classes, the Students step shows **Restore from an earlier copy**: pick a copy and it
fills only those students (by Student ID) and bands; nothing else changes and Undo takes it back. To go back to an
earlier copy of the whole setup, use **Restore an earlier copy** on step 7, Download.
The student list is optional, but with it the checks make sure no student has two lessons at once, and every student
gets a personal code. Personal codes are made from each student's ID and `SECRET_KEY`, so they stay the same when the
timetable is republished; without `SECRET_KEY` they are off. The committee downloads them as a list (CSV) or as slips
to print, one page per class. Students not on the list use the general student code and Build my timetable.

## From setup to published timetable

1. **Build the setup** on the steps. The **Things to fix** panel lists what does not add up. *Critical* (red): no
   timetable can be made until it is fixed (a teacher on two groups of one band, a fixed lesson outside lesson time,
   fixed lessons that put one teacher in two places). *Warnings* (amber): a timetable can still be made, but a person
   should look (a teacher over their allowance, a room that seats too few, a rule that matches no lesson). Form teachers add
five lines: a class with none yet ("3I4 has no Form teachers yet."), a form teacher who is not on the teacher list, a
teacher who is a form teacher of two classes (a warning: their lessons cannot be at the same time), a named subject that
is not on step 3, and a named subject the class has only in groups.
2. **Will it fit?** Step 7 opens with the sums on the setup as it stands, before anything goes to an agent: each
   class's periods against the lesson periods of its days, lessons against the stretches between breaks (a 3-period
   lesson cannot run across recess), a lesson longer than any stretch, special rooms against the lessons that need
   them, each teacher's lessons against the times they can teach, and floating recess that cannot work. Critical
   first, each with a button to the step that fixes it; it runs again whenever the setup changes (`ttgen/checks.py`; the skill's own
   `python -m ttgen check` prints the same list, critical first, and ends with an error while something critical stays).
3. **Download** (step 7): the configuration workbook and the timetable skill. Use the skill zip when the agent can run
   code: its scripts make a timetable file this app publishes as it is. `SKILL.md` alone is for an agent that cannot.
   `SKILL.md` carries a version line (`Skill version: 2026-12.1`) and the workbook's README sheet names the version it
   was made for. When the setup has second choices (step 6), step 7 counts them and asks **If the first choices do not
   fit:** **Fall back only when needed** (the default) or **Make one timetable for each**; the workbook carries the pick
   on its Choices sheet. Every downloaded workbook also carries a **Configuration id** row on Settings (`v14`, or `v14+`
   when it was downloaded with changes not yet saved). A **Starter prompt** card has the text to paste into the chatbot
   with the two files, with a **Copy** button: use the attached skill, check first, hand back the database or a Lessons
   workbook, fill in the rule report and the Choices used sheet.
4. **Make the timetable outside**: give the agent both, and ask it to generate the timetable and report anything that
   does not fit. It hands back a timetable database (`.sqlite`) or a timetable workbook (a Lessons sheet).
5. **Edit and Publish** (step 8): upload that file (a workbook comes with its setup workbook; a database made by the skill holds
   its setup) and press **Upload and check** (each of the two boxes takes a click or a dropped file). The upload becomes the **draft**, kept on the server, and the app checks it four ways
   against the setup as it is now: clashes (teacher, class, room and student double-booked, lessons outside lesson time),
   differences from the deployment (who teaches what, periods placed against periods planned, rooms; other teachers than the
   form teachers on a lesson they take show here like any other, and **Update step 5** keeps the timetable's teachers and
   marks the lesson "Changed by hand"), the setup's rules,
   and the typed rules and choices used that the agent reported. A warning for another school than the saved setup, and
   which configuration the timetable was made from, are shown too. Below the upload, the timetable is shown as a board
   of one day, the periods across, with a row per class, per teacher, per room or per teaching group (chosen under **Show**: Classes,
   Teachers, Rooms, Teaching groups; a "No teacher" and a "No room" row hold the lessons with none), or of one class's, teacher's,
   room's or teaching group's whole cycle; a lesson is dragged to another time
   on its row, or clicked and then a place clicked, and **Undo the last timetable change** (at the end of the counters, or
   Ctrl or Cmd+Z) puts it back. Each place is coloured: green is clean, amber bends a Prefer, red lands with a problem (a
   clash or a broken rule), blue has another lesson there and asks, grey cannot take it (a break, outside the day).
   A lesson dropped where it clashes lands there and is marked on its card with the first thing that is in two places
   (**Teacher in two places**: one of its teachers has another lesson then; **Class in two places**: the class has another
   lesson then, though two groups of one band, or of one class, at the same time are not counted; **Room in two places**: the room
   holds more lessons then than it takes). A card shows the first of these that applies, and the title on hover starts with it. The
   Warnings list keeps its own words ("Teacher in two places", "Class clash", "Room used twice"). The counters above the board (Not placed,
   No teacher, In two places, In a break, No room) count what is wrong; a click on one steps through its lessons. A drop
   on another lesson asks first and lists every collision at that place (a teacher, a class, shared students, a room), at most 8 and then "and n more".
   It offers to swap with the lesson, to put the dropped one beside it (when nothing collides), or **Put it here anyway**, which leaves both lessons
   there and shows the collisions as critical mistakes until fixed. It never pushes the other lesson out: to clear a place, lift that lesson out. A place
   where the classes are free but a teacher or room collides is still dropped at once, with its first problem said. Held over the **‹** or
   **›** beside the day for half a second, a dragged lesson goes to the day before or after (and on, each half second while held). **Lift out** (or Ctrl or Cmd+X) takes a lesson off the
   board: it waits in **Not placed**, a tab of the panel beside the board, until they
   are dragged or pasted (Ctrl or Cmd+V, where the pointer is) back onto their row, deleted, or undone. **Delete this
   lesson** asks first and says why when it should not go (step 5 asks for the lesson, or the rule it breaks); the tray's **Step 5 asks for these** lists the lessons
   step 5 plans that the timetable lacks, to drag onto a free place. Nothing is published, printed or downloaded while a
   lesson waits in Not placed: Publish says how many and sends you back here. The panel beside the board (under it on a
   narrow window) has three tabs: **Not placed**, **Warnings** and **Changes**, and a fourth while the board is about something (below); it is as tall as the board and scrolls on
   its own, and a lesson dragged from the board onto any of its tabs is lifted out. A lesson with a warning is marked on
   the board (its mark, or "1 warning"), the **Lesson** tab lists the lesson's warnings, and **Show me** on a warning
   goes to its lesson (or its class's whole cycle) and flashes it. **Changes** lists the changes made in the app, newest
   first, with **Undo the last timetable change**. The warnings are listed by
   kind and then by class, teacher or group, with the timetable's side and step 5's side. For each one, **Update step
   5** changes the setup to match the timetable, and a rule in words that reads **Check again** has a **Still met**
   button for when you have looked (**Reopen** takes it back). The summary line reads critical, other warnings open (the two add up to the Warnings tab's number) and
   settled on step 5. A **critical mistake** is a lesson with no teacher, a teacher in two places, a class clash, a room
   used by more lessons than it takes, a lesson in a break or outside the day, or a room, class or teacher name used on two
   rows of step 1, 2 or 4; each shows its kind in words before
   its sentence, and every one is listed. Everything else is a warning and never stops publishing. Two bands, or two
   groups, of one class at the same time are not a clash. A click on the board opens no pop-out. A lesson clicked (or right-clicked) puts everything about it on one tab,
   **Lesson**; an empty period does the same on a tab named **Empty period**. The tab stays about the last thing pointed at, so its
   answers are still there after Esc lets go of the lesson. The **Lesson** tab has **Lift out** and **Delete this lesson**, the lesson's warnings,
   a band's groups as chips (one group at a time), the starter questions with their answers, and its teachers and its room, each chosen from a list with **None** (no teacher is a critical mistake, no room a
   warning), free ones first; a change of teacher is for all that class's or group's lessons of the subject (the tab
   says how many), a change of room for that lesson or, ticked, all the group's lessons. **Who else could teach it?** lists only teachers who
   are free at every lesson of the group, the subject's department first; when no one near is free it says so, then how many others are.
   **Who could I trade this class with?** tries teachers of the subject, then its department, and reads **Direct swap**, **Direct swap, bends a rule**
   or **Not a direct swap** with the reason.
   On the Teachers or Rooms rows a lesson dropped on another teacher's or room's row is handed to them, after a
   question. A teacher or room busy then is given only when you say so, and both lessons are marked. **Show me** on a
   teacher in two places opens the Teachers rows on that day with that teacher's lessons marked. On a warning about a
   class or a teacher, **Ways to settle this** opens under the warning, in the panel: up to three ways, each already
   checked, with what each one disturbs and whether it is clean or bends a Prefer; **Close** (or the button again)
   shuts them, and opening another warning's ways shuts the first. **Preview** opens **Before you apply** under that
   way: the sentences, and the week of each class the fixes touch with the moved, changed or new lessons outlined;
   **Apply** makes the fixes, **Cancel** leaves everything as it was. After a change the ways follow their warning:
   **Settled.**, or its new sentence and new ways. Where one fix is not enough a way can be two fixes made together;
   they are one entry under **Changes** and are undone together. A fix that would cause a clash, change a subject's
   periods from the plan or newly break a Must rule is never offered, so a clean draft stays clean. When no way settles a
   warning the panel says so and lists the nearest ways with what each breaks; those are blocked and have no button.
   With `ANTHROPIC_API_KEY` set, the foot of the Warnings tab has **Ask in words**: type what you want in your own words
   ("move PE for 2A off Friday", "give 2A maths to Mdm Lee"). It takes three kinds of request: move lessons, change who
   teaches a lesson, change a lesson's room. A language model only reads the words into a small request; the app finds
   the lessons and people itself, asks which one when a name could be several, and runs the same checks as **Ways to
   settle this**, showing up to three ways per lesson with **Preview** and **Apply**. Nothing changes until you press
   Apply, and anything else you ask to keep is repeated back as not checked. The whole site can send 30 requests in 10
   minutes. If the words cannot be read, the box says so; without the key the box is not there. Every change made on
   step 8 is kept with its sentence under **Changes**, and **Undo the last timetable change** takes the last one back.
   There is no other editor: everything is done on the board and in its panel. At the foot of the timetable card,
   under the upload's notes, are the two ways to publish: **Publish here** opens the School calendar's own Publish in a card under the board, and **Publish on the
   School calendar** goes there (either way, what the page has not sent yet goes first). Below is **Printouts**. Step 8 does not show the setup's "Things to fix" column, so the
   timetable has the page's width.

   **Four panels and full screen.** On the one-day board and on a whole cycle, whatever is shown (from Teachers, Rooms or Teaching
   groups it opens them on Classes), **Viewing mode: Four panels** shows three classes at once, each with its whole cycle (every week), and the side panel as the fourth panel. A list at the top of a class
   panel changes its class or empties it ("No class here"); **Viewing mode: Single** goes back to the view the panels were opened from. The classes shown are
   remembered in this browser. Pressed with a lesson on the board chosen, the panels always show one of its classes (in an empty
   panel, else in the third panel's place). Each class panel is edited as one class's cycle is (drag, click then click, the drop box, Undo), but
   a lesson goes only on its own class's rows: dropped on another class's panel it is refused ("This lesson is 1A's. It can only
   go on 1A's rows."). A band shows in each of its classes' panels and is one lesson. The rows share each panel's height, a lesson
   is one line on a small window, and a panel scrolls when its rows do not fit; under 900 pixels wide the panels are one column. A counter's
   step or **Show me** keeps the panels when the lesson's class is shown, else puts the class into an empty panel, else goes to the
   one-day board. **Full screen** (at the right of the timetable card's title, in every view; **Exit full screen** leaves) makes the card
   fill the browser window and hides the green box and the notes under the board; with the four panels only three lines stay above
   them. **Esc** first closes a question and lets go of the chosen lesson or empty period; pressed with nothing chosen it leaves
   full screen, which is not remembered when step 8 is left.

   **The board's lists.** One line above the board chooses what it shows: **Viewing mode** (Single or Four panels), **Show**
   (Classes, Teachers, Rooms, Teaching groups), which one (**All classes**, **All teachers**, **All rooms** or **All teaching
   groups** is the one-day board; under it every class by level, teacher by department, room by kind or teaching group by
   department, and "No teacher" or "No room" first when a lesson has none; a name shows its whole cycle, as a click on a name at the
   left does), **Day** with **‹** and **›** to step (only on the one-day board) and **Find a subject**. They are the browser's own
   lists: typing a few letters jumps in them, and a choice made with the keys is drawn when the keys stop for a second. On the
   **Teaching groups** rows each teaching group has its own row, grouped and folded by department as the teachers are, and a whole
   class's lesson is named by class and subject. A lesson moves along its own teaching group's row only ("A lesson moves along its own
   row here."); it is not handed to another group, and an empty period there asks nothing ("Ask about an empty period on Classes,
   Teachers or Rooms."). The green **How to change the timetable** box starts folded; **Show** opens it, and this browser remembers
   the choice.

   **Change some days.** The button beside the timetable's title changes the day of some classes on some days: take their lunch
   away (or put it back), move the lessons after lunch up into its place or shift the lessons from a period on earlier or later,
   and put a note such as "Snack Break" on the lesson. **See what changes** lists every change, the lessons left where they are
   (one shared with a class not chosen) and any new mistake; **Save** makes it all as one change, so one Undo takes it back. The
   note is part of the lesson: it moves with it, and shows on the published timetable, the PDFs and the Excel file. A lesson's
   page on the board has **Note on this lesson** for any other lesson.

   **Rooms list.** The switch **Board | Rooms list** beside the timetable's title puts a list of teaching groups in the board's
   place (the counters and the side panel stay; full screen works in both). **Department** (the first one to start with, **All
   departments**, or **No department**), **Teacher**, **Level**, **Class**, **Venue**, **Day**, **List by** (**TG**, or **Class**:
   a heading for each class with its teaching groups under it, a band's group under each of its classes), **Find** and **No room
   only** choose what is shown; the count at the right says how many TGs and lessons. With a **Venue** chosen, a grey block after
   the rows lists the lessons it is the wet-weather room of ("On a wet day 2-02 is also the wet-weather room of:", then "Mon 1–2 ·
   2B PE · 2B (in Field)"), on the Day chosen; the other filters do not hide them, and they are not changed there. A row has a tick
   box, the group's name, subject, classes and teachers, then a cell for each lesson in cycle order ("Not placed" last) with its
   room in a list: **No room**, then step 1's rooms by kind (a room only the timetable names is not offered). A lesson whose row
   has wet-weather rooms (PE on the field, say) also has a **Wet weather** list under its room, one for each class of the row: **No
   wet-weather room**, the class's home room, then step 1's rooms by kind (a "TBC" shows as it is); a row given none on step 8 keeps
   one list, so it can have one again (a lesson that never had a wet-weather room has none). A room is chosen for one lesson
   in its cell, for the whole row with **Set all**, or for every ticked row with the bar at the foot (**{n} TGs ticked, {m}
   lessons**, **Untick all**); Set all and that bar change only the lessons the filters show (a Day chosen: that day's lessons; No
   room only: the lessons with no room). A choice is not saved at once: the cell (or the Wet weather list) turns blue with the old
   room struck through, and the bar at the top says **{n} changes waiting** with **Save changes** and **Clear**; a wet-weather room
   set to none says so ("On a wet day 2A would have no room to go to."). The waiting changes are judged together as they are
   chosen; one whose room is taken turns red and says what is in the way and what happens if it goes there anyway, whatever is in
   the way: a lesson in the room ("2-03 holds English Language for 2C then. If it goes here anyway, both are in 2-03 then."),
   another class's wet-weather room ("2-03 is the wet-weather room of PE for 2B then (on a dry day it is in Field). If it goes
   here anyway, on a wet day both are in 2-03."), a combined venue ("Studio 1 is part of Studio 1&2, which holds Art for 3A
   then.") or another change waiting in the list ("2-03 holds English Language for 2C then, moved there by a change waiting in
   this list. If it goes here anyway, it is saved now and that waiting change cannot go there."); a red Wet weather list says the
   same of the room it was given (a lesson in it: "If it goes here anyway, on a wet day both are in 2-03."). Each has **Put it
   here anyway** (that one change is made at once and marks a clash or a broken rule, as **Yes, use it** on the Lesson tab does)
   and **Drop this change**.
   When what is in the way is another lesson's wet-weather room, the red box also offers **Give {classes} another wet-weather
   room**, with the rooms free then and **No wet-weather room**: a choice there waits beside the first change, and both are saved
   together. **Save changes** makes all the free ones as one change (one entry under **Changes**, one **Undo** takes them all back)
   and keeps the red ones waiting. At most 500 changes can wait at once. **Undo** (and Ctrl or Cmd+Z) says in a note what it took
   back ("Undone: 21 room changes."). Waiting changes stay while the filters change and while the Board is shown (the bar says how
   many are not shown); they are judged again whenever the timetable changes, and a change whose lesson is gone or was given
   another room (or other wet-weather rooms) meanwhile (by a colleague, or on the Board) is dropped and said. Leaving step 8 by its
   buttons with changes waiting asks first ("7 room changes are not saved. Leave step 8 and drop them?"; wet-weather room changes
   are counted apart, here, when they are saved and in the history: "3 room changes and 1 wet-weather room change"); reloading or
   closing the page asks the browser's own question. A new upload or a publish drops them and says how many ("The timetable was
   replaced: 7 waiting room changes were dropped."). A row's **Venue swap** lists the rows with lessons at the same time whose
   rooms it can trade with ("2B PE · 1 at the same time"), and after them the rows whose wet-weather room its lessons can take
   ("2B PE · its wet-weather room 2-02"); choosing one makes the trade as waiting changes (2A Math into 2-02, and 2A Math's room becomes 2B PE's
   wet-weather room; from a lesson with no room, 2B PE is left with none, and its list says so). A row's **Change** opens the
   **Lesson** tab beside the list for the group's first lesson, to change its teacher for all its lessons at once; that is saved at
   once, as on the board. On the Lesson tab (here or on the board) a lesson with wet-weather rooms (or given none on step 8) has a
   **Wet-weather room** list under Room, one for each class of the row (one when it has none): **No wet-weather room**, **Free
   then** (the home room first) and **In use then** with what holds each. A free room is saved at once; one in use asks first ("1-02 holds English Language for 1B then. Use it anyway?",
   **Yes, use it**). Anything that shows one lesson (a counter other than No room, **Show me** on a warning, a card in Not placed)
   goes to the Board; in the list the **No room** counter turns **No room only** on and off.

   **What a lesson is tied to.** In the four panels, with a lesson chosen, the same teacher's lessons get a purple outline, lessons in
   the same room (a combined venue counts with its rooms) a dotted teal one in the other classes' panels, and the rest of those
   panels fade a little; a key under the counters names them (not in full screen, where the rows get the height). With the pointer resting on a red place of the lesson's own rows, the
   lessons in the way there get a red dashed outline in whichever panels show them (a place red because of a rule outlines nothing).
   The **Lesson** tab gains **Where it can go** (how many clean places, how many that bend a Prefer, how many with another lesson of
   the class) and **Tied to** (for each teacher, the other classes they teach and how many lessons; in the four panels a class shown
   reads "shown" and another has a **Show 2A** button that puts it in an empty panel; a band says it moves in all its classes at once).

   **Saved versions and Compare.** Step 8 keeps one draft and, beside it, named versions of it that can be opened again. **Compare** (the
   page `/compare`, for the committee) sets two of them side by side: the draft, a saved version or the published timetable. Lessons are matched
   by what they are (the planned lesson of step 5), never by lesson number, so two uploads that number their lessons differently still compare.
   Six tiles count the lessons at another time, the lessons with a different teacher or room, the critical mistakes, the warnings and the longest
   day of a teacher. Critical and warnings are "checked now": each timetable is checked against the setup as it is today, so a version saved
   before step 5 changed can show warnings it did not have then. **Show** picks a class, a teacher or a room: its week on each side is drawn in
   two grids (stacked on a phone), with **mark what differs** outlining in orange the places that are not the same, bands in light blue, and a
   sentence for each difference below. **Download the differences (Excel)** lists every difference, class by class. Wet-weather rooms are not
   compared: two timetables that differ only in a lesson's wet-weather room show no difference. Comparing only reads: nothing is changed. The **Versions** button on the upload card (**Versions (3)** when there are three) opens the list over the page: **Save the draft
   as** names a copy of the draft (**Save version**; at most 30 are saved by hand); each version has **Open**, **Compare…**, **Download**
   (the timetable as a database) and **Delete** (it asks first). **Open** never loses the draft you had: the draft is kept first as a version of
   its own, and step 8 is drawn from the one opened. The app also keeps the draft as a version before an upload replaces it and before a version
   is opened (the newest 10 of these are kept, the older ones go). The version that is published now is marked **published now**, and a line across the top of every step says the same: the file it came from (or the name it was saved under), the changes made in the app, when it was published and whether the draft on step 8 is still that one. The list also shows the published timetable, to compare with. The list only
   reads and saves: nothing in it publishes. **Re-fit to the setup** (beside **Versions**; greyed with the reason when the timetable already fits the
   setup) works out the fewest lesson changes that settle what step 5 or the rules now ask for: a teacher who changed (two who change places on step 5
   **trade classes** in one step), a teacher added to a subject or taken off it, a lesson missing or extra, a venue, a clash, a Must rule.
   It never moves a band, and a lesson keeps its day unless
   nothing works on it: only then may it move to another day, or change places with a lesson of another day, and each such step is flagged **another
   day** (a lesson barred from every period of its own day may move to another at once). The window shows the work as it runs, then the list: what does
   not fit now, each group's steps with the sentence and its reason, what the changes settle too, and **Needs you** for what the app cannot settle (a
   change to a band itself, a judge's refusal, more than it looked at in time), with the totals before and after. Typed rules (step 6) may be touched:
   each such step says **check T{n} again**, and Apply sets those rules back to be checked. **Preview on the board** draws the changed classes with the
   moved lessons outlined. Nothing changes until **Apply all N changes**: the draft is kept first as a version "Before re-fit …", and the changes are
   made as one batch, so one **Undo** takes the whole re-fit back. A list for a draft that has changed since is refused, with **Run Re-fit again**. A teacher renamed on step 4 needs no Re-fit: the draft is read with the new name.
6. **Publish**, on step 8 with **Publish here** or in Relief settings (**School calendar**, **Published timetable**): the same panel, checks and result. On step 8 it
   follows the board while it is open, and room changes still waiting in the Rooms list have to be saved or dropped first. What is published now, the terms it
   covers and a warning when no term follows stand just before **Publish this timetable**. A draft changed by anyone after it was shown is refused. The Relief settings part says what is published now and the terms it
   covers, and warns when no term follows. **Publish the step 8 draft** shows the timetable as it will be published, read-only: the critical mistakes (each with
   **Show on step 8**, which opens step 8 with the warning marked in the panel's Warnings tab and its lesson selected on
   the board, or a lesson that is not placed selected in the Not placed tab; a name used on two rows has **Go to step 1**,
   **2** or **4** instead, and has to be mended there), every other
   open warning, and the changes made in the app. While a lesson waits in Not placed, the printouts and the draft's
   download are replaced by how many are waiting. **Publish
   this timetable** is off while a critical mistake remains, with the reason above it, and the server refuses as well
   (it says how many critical mistakes are left), so a second tab cannot get round it. It also waits until the page's own changes are saved. If the draft
   has changed since it was opened there, nothing is published and the draft is shown as it is now. With none, it makes the draft what teachers and students see,
   with every download and the personal student codes (about a minute), even with warnings open: **Downloads and codes**
   has the PDFs, the Excel file, the database and the timetable as one web page that works without internet, and says which setup version it was checked against, how many warnings were open when it was published and what they
   said, and lists the fixes made in the app. **Make printouts (.zip)** on step 8 makes every timetable of the draft,
   with the fixes made in the app, without publishing; **Download the draft (.sqlite)** carries the draft elsewhere. The rule report and the choices used stay with the published timetable. If a teacher was renamed on step 4 and has an account or a Telegram link, Publish asks first whether it is the same person (see "Renaming a teacher").
   The published class timetable names the class's form teachers under its title (on the PDF as a line of its own), and a
   teacher's timetable says which classes they are a form teacher of; both come from the setup it was checked against.
   For an agent, `python -m ttgen check-timetable
   TIMETABLE [--setup SETUP.xlsx]` prints the same check.

**Timetable database.** Publishing (and every export, in the app or with `python -m ttgen export`) also writes the
timetable as a SQLite database: every lesson with its day, times, classes, teachers and room, plus the classes,
teachers, rooms and the setup itself, for importing into other systems. **Make printouts** on step 8 makes every output again from the draft, which may be a database
made by this app or the skill (it holds its setup).

**What a timetable compromises.** An overloaded teacher still gets every lesson: allowance is not a limit the solver
keeps, and Prefer rules bend when they must. The Excel workbook lists what was given up on a **Compromises** sheet
(teachers over their allowance, each Prefer rule not kept, Max periods in a row), and its Teacher load sheet shows other
duties and a red "Over allowance by" column.

**The department map (step 5).** The step opens on the department's page; **Table** at the top switches to the
15-column table of the same rows, for bulk edits, bands and new groups (the choice is remembered in the browser).
At the top, a strip: a department switcher (every head sees every department), the number of teachers and how many are
ticked, **Select all** (it shows a dash when only some are ticked), **Deselect all** and **No lessons yet** (ticks the
teachers who are on no lesson row), and below them the department's teachers, home or second department, as chips that
wrap: a tick box, avatar, name, a load bar (periods deployed plus other duties against the allowance; red when over)
and the figures. A teacher whose home department is another one carries that department as a tag, and a teacher a head
added carries "provisional" until the committee confirms them on step 4. Shift-click ticks a run. The search box finds
a teacher in the strip, and lists matching teachers of other departments under **Others** with **+ Add**, to place a
teacher who teaches a subject outside their own department; adding them to the page does not change their departments.
**+ New teacher** adds a hire or a post still to be filled: name (or a placeholder such as "New Mathematics
teacher 1"), short name, department, role and allowance (the role's guide when left empty); a head's new teacher is
provisional until the committee confirms them on step 4.
Below the strip, **where they teach**: a level box ("All levels"), then each level as a section, and inside it each of
the department's subjects in step 3's order, with a card for each class of a whole-class lesson and for each teaching
group that is in no band. A band is a lane under its name, its groups inside (a teacher on two groups of one band is
flagged on the lane). Each card shows the class or the group's code, its students and periods, and each teacher on a
line of their own, with a ✕. Click a card, or drop teachers on it, to place the ticked teachers (dragging a ticked
teacher drags every ticked teacher): placing **adds** (co-teaching), never replaces; a card that would go past three
says so and takes none; the ✕ takes that teacher off. A whole-class row that lists several classes shows one card
per class, and changing one class's teachers moves that class to a row of its own in the table (the solver already
treats each class's lesson separately). Every click or drop is one change: one Undo takes it back.
Clicking any avatar (not its tick box) opens the teacher's **profile** in place of the cards: avatar with **New look**,
name, role, department, load against allowance and **Teaches** (every class and group they are on, ✕ to take them
off). Details are changed on step 4.

**Banding & TG Group Editor (step 5).** The second view, **Banding & TG Group Editor** (it was called Groups and bands), is where teaching
groups and bands are made. It shows each group's teachers but does not change them: teachers are deployed in the first view, the
**Teacher Deployment Editor** (it was called Map), where a band's groups are light blue cards in a light blue lane, a whole class on
its own is a green card. Beside Level are three filters, **Teacher**, **TG** and **Class** (each lists only what this department's
cards at that level have), and a search box that finds a TG code, a teacher or a class; they work together, and **Clear** shows every card again.
Across the top are two cards. **New teaching group**: level, G-level (filters the subjects), subject, band (none = a whole-class
lesson), classes (empty = the band's classes) and students; the group code forms as you pick (level digit, subject
code, G-level letter, running number, as the workbook has it) and **Add** makes the row. **Add one per class** makes a
whole-class row for each class picked, or for every class of the level, skipping classes that have the subject already.
Beside it, **New band**: level, the subjects it covers, its classes (every class of the level unless you change them) and
a name that forms from the level and subjects ("Sec 2 Mathematics"; "Sec 3 Option A" for a band of several subjects,
the next free letter) and can be typed over; a name already used is refused. **Everyone takes one** is on unless the
name says Option. **Add band** makes it and sets the group form's band to it.
Under the two cards, one filter governs both lists below it: **Level** (one level, or **All levels**, which puts each
list under a heading for each level), **Department** (the department of the subject; the subjects and teachers on
offer are then that department's), **Subject**, **Teacher** (a teacher, or **No teacher** for the rows nobody
teaches yet) and **Band** (one band alone). **Show all** clears the department, the subject, the teacher and the band.
Below the filter are two tabs, each with how many it shows. On both, a small ✕ beside a teacher's name takes that teacher off that
teaching group.
**Single teaching groups** are the whole-class rows and pull-out groups that are in no band, each with who teaches it,
with **Select all shown** and **Deselect all**. Tick rows and **Move** them into a band of their own level: a whole
class moved into a band becomes a group of it, and the band's classes widen to cover it. **Delete** removes a row.
**Banded teaching groups** are the bands as lanes, side by side, each with its groups (code, subject, students,
teachers). A click on a band's name opens a box to change it there (Enter saves, Escape leaves it); its groups and the rules
on step 6 that name it follow the new name. On a group, **Take out** makes it a single teaching group again and **Delete** removes it. **Delete band**
asks in the band itself: delete the band and its groups, or delete the band and keep its groups as single teaching
groups; it says when rules on step 6 name the band. With a subject or a teacher chosen, only the bands with a group
that matches are shown, each whole, with the groups that do not match faded. A delete is taken back by **Undo** at the
top. A teacher on two groups of one band is flagged on the lane. Moving a row changes later codes of that
subject (1MAP3 becomes 1MAP2): the page says which, and when a student list names the old codes it asks first and
says how many students are affected. The table view keeps the 15-column rows for bulk edits; its list of bands has a filter of its own (a level, a word of
the name, and only the bands with something to fix).

**How a group's periods split into lessons.** The Lessons column on step 5's table view shows the usual split in grey (20 periods with a
3-period lesson: 6×3 + 1×2). Type your own, such as `5x3 + 2x2` or `4x3 + 4x2`, on one row or on all ticked rows, or clear it to
go back. It must add up to the row's periods, and a band's groups should share a pattern; Things to fix flags both. The
workbook carries it in the Lesson pattern column on the Lessons sheet.

**Deploying in the table view.** On the same view, filter the teaching groups by level, subject or teacher, tick rows (shift-click
for a run), pick a teacher and **Make Teacher 1**, **Add as co-teacher** or **Take off** for all of them at once. The bar shows
the teacher's load now and with those groups; two groups of one band are flagged. In the teacher boxes and the bar's box,
the teachers of the subject's department (home or second) come first, then the others.
On step 4 (Teachers), filter by department (either department of a teacher counts), tick teachers and set their department,
role or allowance together.
A row may name up to three teachers (co-teaching), each blocked for the lesson and counted the full periods.
A lesson the form teachers take may hold as many as the school's most (never fewer than three). On the map its card shows
the school's word as a badge, and the table row shows "Changed by hand" when it applies. The committee can still
change one such lesson by hand; it is then marked "Changed by hand" and no longer follows step 2 until **Back to the
Form teachers** puts them on again. Heads of
department see these lessons and cannot change them.

**The teacher list.** On step 4 the committee can upload the school's teacher list. In a practice copy (the sample
school, to try things on) a head of department can too; on the school's own setup a head cannot. Paste
it, or choose a .csv file or, with the committee's code, an .xlsx file: for an Excel file the sheet is the first one
whose name contains "teacher", else the first sheet. The columns are Name, Short name, Department, Role, Allowance,
Other duties and Note, with the usual spellings of each heading (Teacher, Dept, Initials, Remarks and so on) read too.
Only Name is needed, and with no heading row the columns are read in that order. A column you leave out is not
changed: a list of names and roles leaves everyone's allowance as it is. A new teacher with no short name gets the
first word of the name. One with no allowance gets the guide allowance of their role when the row names a role on the
Roles table that has a guide; otherwise the allowance is left blank.
**Read the list** changes nothing: it shows "N new · M to update · K unchanged", names the new teachers, says what the
updates change (for example "Changes: allowance 80 · short name 12"), notes a row with no name or a name that is in the
list twice (that row is left out), and says if it cannot find a name column. A new name that looks like a teacher who
is not in the list ("Tan Wei-Ming" and "Tan Wei Ming") gets a warning: if they are one person, make the two names
match and read the list again, or Apply adds a second teacher. A role or department that is not yet on the setup is
listed, with **Add these roles** or **Add these departments**. **Apply** adds and updates in one step (one Undo takes
it back); an updated teacher keeps their lessons. Before a list that makes 10 or more
changes to the teachers, the server keeps a restore point (**Restore an earlier copy**, on step 7, brings it back).
Teachers who are not in the list are never removed by Apply: they are listed as "not in this list", and **Remove**
asks first, saying how many lessons on step 5 name them.
Removing a teacher takes them off the lessons they were on: those lessons lose that teacher, and a shared lesson keeps
its other teacher. Availability rules on step 6 that name them stay, and step 6 flags them.

**Teacher avatars.** Each teacher has a small face, on step 4 and on the map on step 5. It is worked out from
the teacher's name, so the same name has the same face wherever it is shown, and it is drawn in the browser from fixed
parts: no picture is uploaded or stored, and nothing is sent to an outside service. **New look**, on the teacher's
profile on step 5 (click any avatar on the map), gives the teacher another one by adding one to a number kept on the
teacher's row. The committee can do this for any teacher; a head of department only for a provisional teacher. The number is part of the saved setup only, so the workbook does not carry it and a setup opened
from a workbook starts with the faces the names give.

## The exam planner

`/plan`, for whoever may change exams. An exam or a common test is a calendar: days down, start times within each day, a column
for each level. Every paper is a card. Drag it, or press it and then press a place: each place says **Fits**, **Warning** or
**Clash**, and why. A solid card is fixed; a dashed one is suggested.

- **Draft the rest** gives every paper that has no fixed time a time, within the exam's rules and your wishes, and says why when
  one does not fit. **Try another** gives a different one. It uses no AI (`exams/drafting.py`, OR-Tools). It does not look at
  seats: Make does that.
- **Usual start times** are the only times it uses. **Wishes** are "Art early in the exam", "not on Fridays" and so on, if
  possible or must. Papers that **sit together** start together.
- **Undo** takes back the last change, by hand or by the AI, for as long as you are signed in and the app is not restarted.
- With an AI on the server (`plan/ai.py`), the chat **Plan with AI** is beside the calendar and changes the same exam.
- **Start from a document**, with an AI: drop your rough timetable or list (PDF, Word or Excel with real text, at most 5 MB, a PDF at
  most 20 pages), or paste its text. The app reads lists and grids, puts in the papers whose words are the timetable's own, and asks
  about the rest: words it had to interpret, lengths that are missing, and whether the document's dates are settled or may move.
  Lines that gave no paper are listed under "Not used". A scan or a photo is refused.
- **What goes to the AI:** the document's words, with the names of staff and students that the app knows replaced by codes. A name it does not
  know goes as typed. The file itself is never sent or kept: its text stays in the server's memory with the talk. Extra time and own
  rooms are never sent.
- **Make seats and duties** and **All details** open the exam's own page.

## Deploy on Railway

Each school runs its own copy: one Railway service with its own volume and access codes.
**[docs/DEPLOY.md](docs/DEPLOY.md)** walks through it: every variable with a safe default, memory, the first sign-in
and loading the setup. In short:

1. Fork this repository. Railway: **New Project → GitHub repo** → pick it (it has a `Dockerfile` and `railway.json`).
2. **Attach a volume** to the service, mounted at `/data`. The saved setup and the published timetable live there;
   without a volume they are lost on every deploy.
3. **Variables:** `SECRET_KEY` (a long random string; keep it), `COMMITTEE_CODE`, `TEACHER_CODE` and `STUDENT_CODE` (at
   least 6 letters or digits each, all different).
4. **Settings → Networking → Generate Domain**, open it and sign in with the committee code, then press "Make the first admin" on the committee page (or open `/admin/first`; see Admin page below). The sign-in page and the
   deploy logs list anything still missing (a code, `SECRET_KEY` or the volume).

### Admin page

`/admin` is for the named admins (people on the Timetable committee with Admin ticked, signed in with a username and
password). It has **Staff**, **Students**, **Ways in** and a link to the **History**. A person has **one role** (School
leader, HOD, SH, Teacher or Executive) and **any number of committees** (Timetable committee, Relief team, Exam committee and
Events committee, each until a date); each committee adds its own access and none takes any away, so an HOD can also be on the
Timetable committee and the Relief team. On Staff you search and filter by role, committee and department, and press a
name or its **Edit** button to open that person's panel: their role, the departments a head changes the teaching groups
of, their committees, Admin (it needs the Timetable committee), **What this gives them** in plain sentences (the lines
marked ✱ need a password account), their username (changed later with **Change username**: they keep their password
and are signed out), a one-time password, a note, and Switch off. Or tick several people and use **Add to a committee**,
**Take off a committee** or **Set role**, print their code slips or switch them off, reading a preview of what it will
do before pressing the button. A change to a person's role, departments, committees or Admin signs them out everywhere.
**Remove this person** is at the foot of the panel for anyone who is not on the published timetable (added by name, or
left on the list after leaving the timetable): their username and password go, their code stops working, their
Telegram chat is unlinked and every session of theirs ends; what they changed stays in the History, and a removal cannot
be put back (add the person again with **Add a person**; the same name gets the same personal code as before). People on
the published timetable come from it, so they are switched off instead. A renamed teacher's account is moved or removed when the timetable is published, not here. **Ways in** shows each way to sign in and lets
you turn a shared code off or on, with its week's use. It needs `SECRET_KEY`.

**Staff passwords (the Staff codes switch).** Until the switch is used nothing changes: staff sign in on `/login` with a username and password, or with a personal or shared code, and students use their code. To move staff to passwords, an admin opens **Ways in** and:
1. presses **Make accounts and print slips** for the staff who have no account yet. Each gets a username made from their name (titles such as "Ms" are left out, so "Ms Alice Tan" becomes something like `alicetan`) and a temporary password, printed once on a slip (a PDF, with a CSV beside it). The password is not kept anywhere and cannot be shown again;
2. hands the slips out. A person signs in with the slip and is asked to choose their own password at once;
3. checks each head's role on the Staff tab: an HOD or SH whose role there is still Teacher gets the teacher's narrow view once staff codes are off;
4. when everyone has chosen (the row says, for example, "7 of 99 staff"), presses **Turn off staff codes** (it asks first). From then on a staff member's personal code is refused with a line telling staff to ask the committee for a slip, and the front page `/login` asks for a username and password, with a link "Students: sign in with your code". The shared codes are not changed by this: each keeps its own row on Ways in, and `/student` still accepts the shared student code while its row is on.
Someone who forgot their password: tick them on the Staff list and use **Print username slips**; that gives each ticked person a new temporary password and a new slip. It signs out only the people who had chosen their own password (their old one stops working, and the preview names them). When everyone has chosen a password there is no slip to print and the button says so.

**Forgotten codes and passwords.** **Student codes** (a home tile for any staff member) shows one student's forgotten code at a time: pick the class, then press **Show code** beside the student. Each look-up is recorded in the History (who looked up whose code, never the code). It needs the timetable to be published and personal codes to be on. **Reset a password** (a home tile for an HOD or SH who signed in with a username and password) gives a staff member in one of their own departments a new temporary password, shown once on that page, which the head hands over themselves; the person must choose their own at their next sign-in, and a username is made if they have none. A head cannot reset themselves, another head, an SH, a school leader, an admin, a member of the Timetable committee or the Relief team, anyone with a current Exam committee or Events committee tick, or someone switched off: those go to an admin. Staff who are not on the published timetable (no departments) are reset by an admin, not a head. Each reset is recorded in the History (the name, never the password).

Students never need a password. They sign in on `/student` with their personal code or the shared student code (the shared code keeps working while the Student codes row is on); staff see a blue "Staff Sign In" button there. A staff code typed on `/student` is refused the same way as on `/login`.

**Note under students' timetables** (Admin, Settings, the last box) is a short note shown after "Note:" at the bottom of every class timetable and every student's own timetable, on screen, on a phone and in the PDFs; not on a teacher's or a room's, and not in the Excel workbook. It starts with the school's words about self-study during MTL lessons; an empty box means no note. It is kept apart from the setup (`student_note.json` in the data folder), so an uploaded workbook never changes it and a change needs no publish: the pages have it at once, and the books to download are made again about a minute later.

Once staff codes are off, what a person sees follows their role. A plain teacher sees **My timetable** (their own lessons, first), **Classes** and **Exams and events** (with **Your duties**: their own invigilation, the room, and the classes); other teachers' timetables, rooms, the lesson search and Who's free are not theirs to open, and another teacher's name in a lesson box is plain text. Management (school leaders, HODs, SHs) and members of the Timetable committee and other committees see everything their role and committees give them, as before. Relief pages are not narrowed. **Teachers see the whole timetable** (Admin, Settings, under the ways to sign in; off until pressed) gives every teacher signed in by name the whole published timetable again: every class, teacher, room and student, the lesson search, Who's free and everyone's exam duties. An executive and the shared teacher code stay narrow. The teachers' load (periods a cycle, allowance, most in a day, days teaching, and the periods taught beside each name on Who's free) shows only to management (school leaders, HODs, SHs, the shared heads' code) and the Timetable committee, whether the switch is on or off; for everyone else the server leaves the allowances out of the page. To make the first admin, sign in with the committee code: until an admin exists the
committee page says "No admin account yet. Make the first admin" (and `/admin` goes there too); you give your name, a
username and a password, and you are signed in as the first admin, on the Timetable committee with Admin ticked and
your role left as it was. If every admin forgets their password, set
`ADMIN_RECOVERY_CODE` in Railway variables (at least 16 letters or digits; a shorter one is ignored) and use
`/login/recover` once with an admin's username; then remove the variable.

### History

The history page keeps who changed what, and when, for two years. A change to the setup can be put back from there,
and an admin can put back a change made on the admin page (a role, departments, a committee, Admin, a note, switched off or on;
not a removal, not a change to a person who was removed since, and not an old entry that moved someone into or out of
the Timetable committee group). The
committee sees everything; a head of department sees changes to their departments and their own; everyone else who can
change something sees their own. After signing in, the home page shows "Since you last signed in", a short summary of
what changed since the person's previous sign-in. The committee can download the history as an Excel file.

Coming from a version that generated in the app: the `AI_*` and `SOLVE_SECONDS` variables are no longer read
([details](docs/DEPLOY.md#coming-from-an-earlier-version)).

## What the setup can say

These are read by the skill's solver (`ttgen`), which the outside agent runs, and checked again by the app on Publish.

A venue can be **made of** two or more rooms used together (a combined venue). On step 1, in the Blocks view, tick two or
more rooms of one kind and press **Combine**. The new venue's card shows "made of ..."; its seats start as the sum of its rooms'
and can be changed, and its kind follows its rooms. Deleting it leaves its rooms. Rules ("Only in venues") can pick it.
A room is in at most one combined venue, a combined venue is not made of combined venues, and it and its rooms take one group at a time.
A lesson in it is in each of its rooms, so it clashes with any lesson in either; the timetable names the combined venue.

A room holds one class at a time unless step 6 has a "Room · At most N at once" rule; a note on a Settings row such as
"Field and Hall take 2 classes each" is read as those rules.

**Constraints (step 6):** below the Configuration card, the constraints sit under five tabs by what they apply to:
**School** (whole-school fixed lessons such as CCE, the HBL day, school-wide rules), **Levels and classes** (fixed
lessons for a class or a group, rules for a level, class, band or group), **Subjects** (rules for a subject or a
department, such as lessons late in the day only in some rooms), **Venues** (room limits and bookings) and **Teachers**
(block-outs and teachers' rules). Each tab has its **Standard rules** table (the rule types below, with the Applies to
list narrowed to the tab), a **Typed rules** table and, folded away, the rule types that apply to the tab. **+ Add
rule** and **+ Typed rule** on a tab add a row for that tab.

**Typed rules** are anything the list cannot say: **Must** or **Prefer**, what it applies to (the whole school, a level,
a class, a subject, a venue or a teacher, from the same lists as other rules) and a sentence, such as "Must · Sec 1 ·
No PE in the first period". They are numbered T1, T2… in setup order and go to the workbook as More rules rows with
Rule = **In words** and the sentence in the **In words** column (an older workbook without the column still opens). The
timetable scripts never enforce them: `python -m ttgen check` lists each one "for the agent to honour", `SKILL.md` tells
the agent to honour every Must, try every Prefer and hand back a rule report, and step 7 counts them. A typed rule with
no sentence is flagged on step 6 and by `check`.

**Form teachers' lessons (step 6):** in the Configuration card, **Form teachers take these lessons** names subjects (tick
them from step 3). For every class, its whole-class lesson of each named subject then has the class's form teachers, all
of them together and in the order of the box on step 2, and follows that box. A missing lesson is made when the subject
has periods at the class's level. This is a default, and typed teachers are never replaced: when the class has form teachers and the lesson holds other
people, the lesson keeps its teachers and is marked "Changed by hand"; a lesson with nobody on it takes the form teachers;
a lesson with the same people simply follows. Turn it off by naming no subject; the lessons then stay as they are. The agent sees ordinary
lessons. A subject taught in groups is left alone. In the workbook, the Lessons sheet has as many Teacher columns as the
widest lesson needs (never fewer than three) and a **Changed by hand** column; the Classes sheet has one column per form
teacher, headed with the school's word and a number; Settings has three rows for the word, the most and the subjects. An
older workbook reads as before: no form teachers, the rule off, and teachers typed on a named subject's lessons kept.

**First and second choices (step 6):** below the constraints, **If it does not fit, give way in this order** lists items
that have a second choice. **+ Add a second choice** picks the item (a setting that is Yes/No or a number, a rule, or a
level's recess) and what to do instead: a setting takes the other value; a rule is made **Prefer**, replaced by another
rule (**Use this instead**) or **Drop**ped; a recess becomes floating between two times (recess for a level that has a
fixed recess). Drag the rows, or use the arrows, to set the order; an item has one second choice. Deleting a rule on step 6
removes its second choice; a workbook row whose rule or level has gone says what is missing. The workbook carries them on a **Choices** sheet (First choice and Second choice
columns, in order) with the pick from step 7. The agent tries the first choices; if no timetable fits, `python -m
ttgen solve` gives way one item at a time from the top of the list and stops at the first timetable that fits, never
changing anything that is not on the list (the setup's own rows are not changed: each fallback is applied to a copy).
With **Make one timetable for each** it makes the first-choices timetable and one more after each step of the list
(`... - after choice 2.xlsx`, or one folder each with `--export`) for the committee to compare. It hands back a
**Choices used** sheet (item, First or Second choice, how), also written to the database, which Publish reads. Step 7's
"Will it fit?" also says whether the sums pass after giving way ("With the first choices, 1 thing will not fit. Giving
way in your order, the sums pass after choice 3: ...") or that they fail even after every second choice. Heads of
department see the list but cannot change it.

**Rules (step 6):** besides teacher block-outs, three common school rules have their own one-click rows. **Every
class at one time** puts a subject at one slot for every class of a level, or of the whole school (Fixed lessons, Class
"Every class", Level All), such as whole-school CCE: one row per slot. **HBL day** (the rule *Only these subjects*) lets
only the subjects ticked be taught in those periods; tick a department for all its subjects, or a subject for all its
G1/G2/G3 groups. **Lessons late in the day only in some rooms** (*Only in venues*) keeps a subject's lessons that run into
the periods picked to the rooms picked, such as PE after 11.00 only in the hall. Under every rule the solver cannot use
as written (a rule name it does not know, a level or subject not on the setup, a rule that matches no lesson) step 6
says what is wrong and what happens to it; opening a workbook says how many there are, and `ttgen check` lists them.
Fixed lessons that put one teacher or one class in two places (a whole-school CCE slot when a teacher takes CCE for two
classes) are critical, with the teacher named.

**Rooms:** a group only goes in a room of its subject's kind that seats it (Venues **Capacity** = seats; the group size
is the Students sheet count for its code, the row's Students, or the class size). A room's **For** column keeps it for
some subjects, departments or levels (blank = anyone). A lesson row's **Special room weeks** (Odd or Even) gives the
group its lab or studio on that week only and a classroom on the other. The solver keeps enough suitable rooms free at
every period; afterwards each group gets the smallest free room that seats it (whole-class lessons their home room,
and a group keeps its room where it can). The checks flag a room too small, a room used against its purpose, a lesson
with no free room, and groups bigger than every room they may use (fix the seats or split the group). About 1 GB of
memory is enough for a 1,500-student school.

**Floating recess:** paint **W** (recess window) periods on Day structure where the recess may go, for example
periods 5-10 instead of a fixed recess at 7-8. The solver places the recess inside each window and uses the rest of
the window for lessons. Settings: **Floating recess goes by** Level (the whole level goes together, its time may
differ by day) or Class (each class on its own); **Floating recess length (periods)**; **Most classes at recess at
once** (canteen space; fixed R recess counts too; blank = no limit). Make each window the recess plus whole lessons
(2 + 3 + 3 periods with 3-period lessons), so the lessons still fit wherever the recess goes: on a full school, a
recess that leaves an odd period beside it costs a lesson, and a tight canteen limit can then leave no timetable. With "Every teacher gets at least one recess a day"
on, every teacher is free for a whole R recess, or the recess length inside a W window, each day. The class timetables,
PDFs and pages show each class's own recess; the timetable workbook lists them on a Recess sheet.

A big, tight school (30 or more classes) is best solved level by level, hardest level first: the skill's
`python -m ttgen solve --staged` (`ttgen/staged.py`). One whole-school search can find nothing for hours.

## Run locally

```bash
pip install -r requirements.txt
export SECRET_KEY=dev COMMITTEE_CODE=COMMIT1 TEACHER_CODE=TEACH1 STUDENT_CODE=STUDY1 HEADS_CODE=HEADS1   # HEADS_CODE is optional
python app.py            # http://localhost:8000  (or: gunicorn app:app --workers 1 --threads 8 --timeout 600)
.venv/bin/python tests/smoke.py          # server checks; add --full for the slow publish check (SMOKE_NO_HEADS=1: without a heads' code)
.venv/bin/python tests/test_sync.py      # the setup changes, in Python
node tests/sync.test.js                  # the same changes, in the browser's JavaScript
.venv/bin/python tests/test_day_changes.py   # step 8's Change some days and a lesson's note
node tests/daychange.test.js            # the same, in the browser's JavaScript
node tests/people.test.js                # reading a teacher list and the avatars
node tests/split.test.js                 # periods cut into lessons, as ttgen cuts them
node tests/classview.test.js            # step 2's cards and band picture
node tests/myviews.test.js              # My views: what a view shows, the tab, saving and printing
.venv/bin/python tests/test_department_views.py   # My views: who has it, saving, and names that change
node tests/venueview.test.js            # step 1's blocks view
node tests/subjectview.test.js          # step 3's subject cards
node tests/teacherview.test.js          # step 4's teacher cards and the second department
node tests/relief_telegram.test.js      # relief: the Link Telegram card
node tests/relief_today.test.js         # relief: Today's Relief Assignments, what was sent and Remind
node tests/publish_box.test.js          # publishing from the School calendar
node tests/sgcalendar.test.js           # Singapore's school terms and holidays, a year at a time
node tests/publishview.test.js          # what publishing shows, and the terms it covers
node tests/publish_moved.test.js        # the committee page: old links, step 8's button
node tests/relief_settings.test.js      # relief: the Telegram card in Relief settings
node tests/relief_summary.test.js       # relief: the weekly summary
node tests/relief_combine.test.js       # relief: Combine and Self-study on the pages
node tests/relief_inbox.test.js         # relief: All Relief Requests, how an absence was asked for
node tests/relief_ahead.test.js         # relief: Planned Relief Assignments, the days after today
node tests/relief_change.test.js        # relief: changing a request's dates or times, the Edit view
.venv/bin/python tests/test_venues.py   # equipment and configuration through the workbook
.venv/bin/python tests/test_combined.py # venues made of two or more rooms (add --full for the solve)
.venv/bin/python tests/test_teachers.py # the Teachers sheet: Department 2, an older workbook read as before
.venv/bin/python tests/test_typed.py     # the typed request: reading the words, matching names, the ways
.venv/bin/python tests/test_relief.py    # relief: personal teacher codes, people, settings, calendar, routes
.venv/bin/python tests/test_relief_requests.py  # relief requests: lessons, the free-then list, absences, work files, routes
.venv/bin/python tests/test_relief_hubmine.py  # relief: what the hub's home page is told of one person
.venv/bin/python tests/test_relief_heads.py  # relief: who submits, who assigns, and NTL
.venv/bin/python tests/test_relief_headtell.py  # relief: what the two heads of a department are told, and when
.venv/bin/python tests/test_relief_combine.py   # relief: combining a class with another, and self-study
.venv/bin/python tests/test_relief_change.py    # relief: changing a request, its preview and save routes
.venv/bin/python tests/test_relief_inschool.py  # relief: scheduled hours, the rules, the record and the CSV form
.venv/bin/python tests/test_relief_inweb.py  # relief: scheduled hours, the routes and the report for HODs
node tests/relief_home.test.js           # relief: the groups of tabs, the red number, Reliefs I'm covering, opening a request's day
node tests/relief_hours.test.js          # relief: the Scheduled hours tab, a teacher's and the relief team's
.venv/bin/python tests/test_relief_telegram.py  # relief on Telegram: the client, linking, the queue, messages, answers, reports (no network, no token)
.venv/bin/python tests/test_exams.py     # exams and events: days, papers, seating, invigilators, routes
```
To try the **Ask in words** box without a key, start with `TYPED_REQUEST_MODEL=mock`: it understands "move <subject> for <class> off <day>" and "give <class> <subject> to <teacher>".
To try relief's Telegram pages without a bot, start with `TELEGRAM_BOT_TOKEN=practice`: nothing is sent to Telegram, and nobody can link there, so no message is made.

Keep one gunicorn worker (with threads): publishing swaps files in under a lock held in the web process.

**Saving the setup.** There is no Save button: every change is saved for the school by itself, on the volume, and the
setup opens by itself after signing in, on any browser. Several people can work in it at once. Changes to different
things all stay; if two people change the same field, the later one wins and the other sees it within a few seconds.
The header shows **Saved**, **Saving** or **Offline**, and how many others are in the setup. **Undo** / **Redo**
(⌘Z / ⇧⌘Z) take back only your own changes. Changes made while the server cannot be reached are kept in the browser
and sent when it can. While people work the server keeps a restore point about every 10 minutes (the last 48), and one
before every whole-setup action; **Restore an earlier copy** on step 7, Download, brings one back. The sample schools
open as a practice copy: nothing in it is saved for the school. Starting blank, opening a setup workbook, loading from
a file and restoring an earlier copy replace the setup for everyone: they are for the committee only, they ask first,
and an earlier copy is kept. **Save to file** and **Load from file**, on step 7, keep copies as files.

## What's inside

| Path | What |
|---|---|
| `app.py` | routes: sign-in, the committee's editor, the downloads, check and publish, the timetable pages, PDFs |
| `access.py` | access codes (committee, heads, teachers, students), personal codes, wrong-code limit (10 per 10 minutes per address) |
| `relief/` | relief: the people it knows (the published teachers and other staff), personal teacher codes, the settings, the school calendar; a teacher's lessons on a date, the free-then list, absence records, work files and the request routes (`web.py`); on Telegram: `tg.py` (the one place that calls Telegram), `tgdb.py` (its file on the volume), `links.py` (who is linked), `outbox.py` (the queue and the sender), `tell.py` (what there is to tell), `bot.py` and `asking.py` (what people press and type, `/relief`), `report.py` and `summary.py` (the reports and the week), `tgweb.py` (its routes); teachers' scheduled hours: `inschool.py` (the rules and the record), `incsv.py` (the CSV form), `inpdf.py` (the report for HODs), `inweb.py` (their routes) |
| `static/relief.html`, `static/relief-settings.html` | the Relief home (`relief.js`: My absences, Ask for relief; `relief-plan.js`: Relief Planning, Planned by me; `relief-day.js`: a free teacher's day on the "free then" list; `relief-hours.js`: Scheduled hours; `relief-inbox.js`: All Relief Requests; `relief-ahead.js`: Planned Relief Assignments; `relief-telegram.js`: Link Telegram; `relief-summary.js`: Weekly summary; `relief-form.js`: shared) and the Relief settings page, with their scripts |
| `tests/test_relief.py` | relief: codes, people, calendar, settings and the routes |
| `tests/test_relief_requests.py` | relief requests: lessons, the free-then list, absences, files and their routes |
| `tests/test_relief_hubmine.py` | relief: what the hub's home page is told of one person (`relief/hubmine.py`) |
| `tests/test_relief_heads.py`, `tests/test_relief_headtell.py` | relief: who submits and who assigns (`relief/heads.py`), NTL, and the messages to the two heads (`relief/headtell.py`) |
| `tests/test_relief_combine.py`, `tests/relief_combine.test.js` | relief: combining a class with one a teacher teaches then (`relief/combine.py`), and self-study |
| `tests/test_relief_inschool.py`, `tests/test_relief_inweb.py` | relief: teachers' scheduled hours, the rules and the routes |
| `tests/test_relief_telegram.py` | relief on Telegram, on the server: no network, and never a real token |
| `tests/relief_*.test.js`, `tests/dom.js` | relief's page scripts, run with Node in a small stand-in for the browser |
| `ttgen/checks.py` | will it fit: the sums on a setup before it is downloaded (class periods, breaks, rooms, teachers' time); in the package, so the skill's check runs them too (`checks.py` at the root is a name for it) |
| `store.py` | the shared setup (version, change log, restore points) and the published timetable on the volume |
| `sync.py` | setup changes as small operations: apply, merge, and what a head may change |
| `static/sync.js` | the same operations in the browser; Node can run it for the tests |
| `tests/smoke.py` | server checks, run with plain Python (no test runner) |
| `tests/test_sync.py`, `tests/sync.test.js` | the setup changes, checked in Python and in JavaScript against the same cases |
| `static/people.js` | reading a teacher list, matching it to the teachers already there, and drawing the avatars; Node can run it for the tests |
| `typed.py` | the typed request (**Ask in words** on step 8): the one place a language model is called (the words in, a small request out), then the names matched to the draft and the ways checked, with no model |
| `tests/test_typed.py` | those, with no network and no key |
| `tests/myviews.test.js`, `tests/test_department_views.py` | My views on the published timetable: the page with Node, the saving with Python |
| `tests/people.test.js` | those checks, run with Node |
| `static/parents.js`, `ttgen/parents.py` | the form teachers' rule, written twice for the page and the server and kept in step by `tests/parents_cases.json` |
| `tests/parents.test.js`, `tests/test_parents.py` | those cases, run with Node and with Python |
| `tests/split.test.js`, `tests/split_cases.json` | how a subject's periods are cut into lessons, the same on the page and in `ttgen` |
| `static/` | the committee's step-by-step editor and the sign-in page style |
| `ttgen/` | the Python package: template, reader, solver, checks and the Excel/PDF/HTML outputs |
| `skill/school-timetable-generator/` | the skill (`SKILL.md` + `scripts/ttgen`) for any AI agent outside the app |

`ttgen/` and `skill/school-timetable-generator/scripts/ttgen/` are the same package; change both together.

## Command line (without the app)

```bash
cd skill/school-timetable-generator/scripts
pip install -r requirements.txt
python -m ttgen check  My_School_Timetable_Setup.xlsx
python -m ttgen solve  My_School_Timetable_Setup.xlsx --out My_School_Timetable.xlsx --time 300 --export My_School_Outputs
python -m ttgen export My_School_Timetable_Setup.xlsx My_School_Timetable.xlsx --out My_School_Outputs
```
