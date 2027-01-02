# Deploy for your school

Each school runs its own copy of the app: one Railway service with its own volume and its own access codes. Nothing is
shared between schools. The setup, the student list and the published timetable stay on that school's server and
volume. The timetable itself is made outside the app, by an AI agent the committee gives the setup to (see
[What leaves the server](#what-leaves-the-server)).

You need a Railway account and about 20 minutes.

## 1. Create the service

1. On GitHub, fork this repository (or copy it into a repository of your own). Railway deploys from it, and you choose
   when to take updates.
2. In Railway: **New Project → GitHub repo** (link GitHub if it asks), and pick your repository. Choose **Add
   variables** instead of **Deploy Now** if you want to do step 3 first.
3. Railway builds it with the `Dockerfile`. `railway.json` sets the health check (`/healthz`) and restarts the app if it
   crashes. Nothing needs changing. Each push to the connected branch deploys again.

If the first deploy starts without a volume or variables, that is fine: the sign-in page lists what is missing (step 6).

## 2. Attach a volume

The setup, its restore points and the published timetable are files on the volume. Without
one, everything is lost on the next deploy.

1. Add a volume to the service: in the project canvas, right-click the service → **Attach Volume** (or open the command
   palette with ⌘K / Ctrl K, create a volume and pick the service).
2. Set the **mount path** to `/data`.

Railway then sets `RAILWAY_VOLUME_MOUNT_PATH=/data` and the app keeps everything there. On the volume:

| Folder or file | What |
|---|---|
| `setup.json` | the school's setup, including the Students sheet, as the committee and heads last changed it |
| `setup_history/` | restore points: one about every 10 minutes while people work (the last 48 are kept), and one before every whole-setup action (starting blank, opening a workbook, loading from a file, restoring a copy) |
| `runs/` | only on a volume used by an earlier version, which generated in the app. No longer written; safe to leave |
| `published/` | the published timetable, PDFs, workbooks and the personal codes |
| `relief/telegram.db` | Telegram for relief (section 6): who has linked (name, the number Telegram gives their chat, their @name), the messages sent and waiting (kept about 400 days), and the conversations the bot is in the middle of (what was typed goes when one ends). Not the bot's token. `telegram.db-wal` and `telegram.db-shm` beside it belong to it |

A school's data is small. The CTSS test copy (two runs and 48 restore points) is about 5 MB before publishing; publishing
adds the PDFs and workbooks (about 30 MB for the 624-student sample school). The smallest volume Railway offers is
plenty.

A service with a volume runs one replica (Railway does not allow more), which is what the app needs: publishing is
guarded by a lock in the web process. Because of the volume, each redeploy has a short downtime. After a redeploy, open
browsers carry on; any that missed changes fetch the setup again, and changes not yet sent are sent.

## 3. Set the variables

In the service, open **Variables**. **New Variable** adds one at a time; the **Raw Editor** takes the lines below in one paste. Replace every value; never put
real values in the repository.

```
SECRET_KEY=paste-a-long-random-string-here
COMMITTEE_CODE=
TEACHER_CODE=
STUDENT_CODE=
HEADS_CODE=
SCHOOL_NAME=
ANTHROPIC_API_KEY=
```

To make a random string, run `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`, or use a password
manager's generator.

| Variable | Needed? | What it does | Safe default |
|---|---|---|---|
| `SECRET_KEY` | **yes** | Signs the sign-in cookies, and makes each student's personal code from their Student ID. Keep it once set: changing it signs everyone out and changes every personal code. | none: set a long random string. Without it, sign-ins end at every restart and personal codes are off: made without a key, anyone who knows a Student ID could work out that student's code. |
| `COMMITTEE_CODE` | **yes** | The timetable committee's code: setup editor, downloads, publish, personal codes. | none. At least 6 letters or digits. |
| `TEACHER_CODE` | **yes** | Teachers' code: every class, teacher, room and student timetable, Who's free, PDFs. | none. At least 6 letters or digits. |
| `STUDENT_CODE` | **yes** | Students' code: class timetables and **Build my timetable**. | none. At least 6 letters or digits. |
| `HEADS_CODE` | no | Heads of department's code. With it set, the sign-in page has a fourth choice, **Department heads**. A head sees every step except Download, Edit and Publish and Students, and can change everything on step 5's department map and table (who teaches which class and group, teaching groups, bands); they can add a teacher (marked provisional until the committee confirms them) and edit a teacher who is still provisional. The server refuses any other change: a refused change is skipped and reported to the head, and the rest of their work is kept. | none: leave it out and there is no heads' sign-in. At least 6 letters or digits, different from the other codes. |
| `ANTHROPIC_API_KEY` | no | With it set, the Fix card on step 8 has a box to type a request in your own words. The committee adds it in Railway themselves; the app never shows it. Only the words typed in the box (at most 300 characters) and a fixed instruction go to Anthropic: no list of teachers, classes, students or lessons. A name the lead types is part of their words. The same key and model also make the relief picks (see What leaves the server). A server that still holds `AI_PROVIDER=anthropic` and `AI_API_KEY` from an earlier version has the box too: that key is used when `ANTHROPIC_API_KEY` is not set. | none: leave it out and the box is not there; the Fix card works as before. |
| `TYPED_REQUEST_MODEL` | no | The model that reads the words in the box. `mock` turns on a practice reader that needs no key and understands two sentence shapes, for trying the box locally. When the key in use is the earlier `AI_API_KEY`, `AI_MODEL` names the model unless this is set. | `claude-opus-5-5` |
| `TELEGRAM_BOT_TOKEN` | no | With it set, the school's own Telegram bot can be connected in **Relief settings**: people are told of their relief on Telegram and answer there. [Section 6](#6-telegram-for-relief) has the steps. The app never shows it. It is a password: whoever has it can write as the bot and read what people send it. **On one service only**: the one the school uses. The word `practice` in place of a token tries everything with nothing sent. | none: leave it out and there is no Telegram; relief works in the app as before. |
| `RELIEF_JOBS` | no | `on` starts a one-minute background timer that makes relief picks: every lesson still open is picked for from 19:00 on the school day before it (**The AI starts picking at** in Relief settings), or at once when it comes after that. With `TELEGRAM_BOT_TOKEN` set and the bot connected, it also sends the Telegram messages, the morning message, the reports and the weekly summary, each at its time (section 6, "When messages go"). The Dockerfile sets it. | off outside the container: a local run picks only on **Fill now**, and no relief message goes out at all (**Today's Relief Assignments** stays at "Being sent…") |
| `HUB_API_URL` | no | The address of the school hub's API (CTSS Hub). With it set, staff who open this app from the hub are signed in without a second password: the hub sends a token that works once, this app asks the hub who it is, and signs in the person whose record is linked to that hub account. A link is made when the person signs in here once with their password after arriving from the hub and confirms the hub account shown is theirs, or by an admin on **Admin → Hub sign-in**; a hub name alone never links anyone. A hub session lasts 12 hours and opens what the person's password opens. A student who opens this app from the student app sees their own timetable, as with a personal code: the Student ID on step 8 must be the student's hub username. | none: leave it out and `/login/hub` sends everyone to the sign-in page. |
| `HUB_URL` | no | The address people open the hub at, such as `https://hub.example.edu` (`https://` and the host name alone). With it and `HUB_API_URL` set, the buttons under Telegram messages that open Relief let in whoever is signed in here already, and send everyone else through the hub, which signs its user in here and opens the same tab. **Set it only once the hub's own page `/go/timetable` sends someone not signed in to the hub to its sign-in page and back**: until then they are only told to sign in and open it again. Buttons on messages sent before it was set go straight here, as before. | none: the buttons open this app, and whoever is not signed in gets its sign-in page. |
| `HUB_ROLES` | no | `on` lets the hub decide each person's role here. At every sign-in from the hub the person's group, a head's departments and the Timetable committee, Relief team, Exam committee, Events committee and Admin ticks are set from their hub role and hub groups (`timetable-team`, `relief`, `exam-committee`, `events-committee`; a hub administrator is Timetable committee and Admin). **Fill those hub groups before turning it on**: the first sign-in from the hub takes away a tick the hub does not give. The only admin here stays an admin whatever the hub says. Signing in here directly still works and uses the roles as the hub last set them. | off: the hub says who a person is, and the admin page here says what they may do. |
| `HUB_API_KEY` | no | A long random secret (24 characters or more) the hub also holds. With it the hub's assistant may read the planned relief of a range of days from `/api/hub/relief` (date, absent teacher, class, periods, time and the relief teacher once approved; never the reason or the remarks), the hub's calendar may read a linked person's lessons from `/api/hub/lessons`, the hub's home page may read what one linked person covers, has to plan and, for the relief team, how many reliefs wait, from `/api/hub/relief-mine` (never why somebody is away, the remarks, the work set or a relief not sent out yet), and the hub's room booking may read which rooms the timetable holds and which terms are open for booking from `/api/hub/rooms` (rooms, dates and times, and a lesson's classes and subject). It signs nobody in. The one thing it can change is the room of a lesson on one date: the hub's timetable committee moves or swaps lessons there (`/api/hub/rooms/change`) and puts them back (`/api/hub/rooms/undo`); the hub decides who may, and the weekly timetable is never changed. | The hub cannot read relief, lessons or rooms, or change a room for a day: every such call is refused. |
| `SCHOOL_NAME` | no | Shown on the sign-in page until a timetable is published (then the published school name is shown), and used to name a blank setup. | `School timetable` on the sign-in page |
| `DATA_DIR` | no | Where the data goes, if not the volume. Do not set it on Railway. | the volume's mount path, else `data/` in the app folder |

The access codes are compared ignoring case, spaces and dashes, and must all be different. After ten wrong codes in ten
minutes from one address, that address has to wait (up to ten minutes).

Railway sets `PORT`, `RAILWAY_ENVIRONMENT_NAME`, `RAILWAY_VOLUME_MOUNT_PATH` and `RAILWAY_PUBLIC_DOMAIN` itself; don't set them.

Variable changes are staged: Railway shows them, and **Deploy** applies them with a redeploy.

## 4. Memory and CPU

The app is light: it does not solve timetables. Publishing (making the PDFs, the Excel workbook and the pages) takes
about a minute for a 600-student school and uses one vCPU.

- **Memory:** about 1 GB is enough for a 1,500-student school.
- **A rough exam document** given to the exam planner as a PDF is read by a small program of its own, one at a time, held to
  256 MB and 20 seconds. Nothing of the file is kept on the volume or in the logs.
- **Keep one gunicorn worker** (the `Dockerfile` runs `--workers 1 --threads 8`). Publishing swaps the files in under a
  lock held in the web process, so more workers or replicas could publish over each other.

## 5. First sign-in and loading the setup

1. In the service: **Settings → Networking → Public Networking → Generate Domain**, then open the domain.
2. The sign-in page lists anything missing in amber: a code or `SECRET_KEY` not set, codes too short or the same, or no
   volume. Fix those first. The service's deploy logs show the same list at startup.
3. Choose **Build and publish the timetable** and enter the committee code. (Heads of department choose **Department
   heads** and use their own code, once `HEADS_CODE` is set.)
4. Load your setup. On **Start**:
   - **Open a setup workbook (.xlsx)** reads a setup workbook into every step. It reads the app's own template and the
     CTSS layout (G-levels, "Class (2027)" on Students, Block and "Floor / level" on Venues, and extra sheets such as Roles,
     Combinations and notes). A school starting from the CTSS template can open a copy of it with its own data.
   - **Secondary school · blank** starts with typical subjects and a day shape, and you add rooms, classes, teachers and
     lessons. **Secondary school · sample** is a made-up 16-class school, to see how everything fits.
   - Blank and sample workbooks to fill in Excel are on step 7, **Download → Templates to share**.
5. The panel on the right lists anything that does not add up. Every change is saved on the server by itself, and the
   setup opens by itself for the committee and the heads on any browser. The header shows Saved, Saving or Offline.
6. On step 7, **Download**, get the configuration workbook and the timetable skill, and give both to an AI agent that
   can run code. It hands back the timetable file.
7. On step 8, **Edit and Publish**, upload that file, press **Upload and check** and read what it found; fix what it lists there.
   Then press **Publish here** at the foot of step 8 (or **Publish on the School calendar**, and **Publish the step 8 draft** there), read the critical mistakes and warnings and press **Publish this timetable**: it is
   off while a critical mistake remains. Give teachers the teacher code and students the student code.
8. Once the timetable is out, add students class by class on the Students step (optional; with them, no student gets two lessons at once and, with `SECRET_KEY` set, each
   gets a personal code). Once published, **Downloads and codes** in the same place has the slips to print, one page per
   class, and the list as a CSV.

## 6. Telegram for relief

This part is optional. The school's own Telegram bot tells people about relief on their phones, and they can answer
there. Whoever does not use it finds their reliefs and absences in the app, as before. (Reporting officers are told on
Telegram alone.) It is set up once, by one person with Telegram on a phone, on the copy of the app the school uses. It
takes about 10 minutes.

### Make the bot

1. Open Telegram and search for **@BotFather**. Take the one with the blue tick: it is Telegram's own.
2. Send `/newbot`.
3. It asks for a name. Type one people will recognise, such as "CTSS Relief".
4. It asks for a username. It has to end in "bot" and nobody else may have it.
5. BotFather answers with a token. The token is a password. Copy it straight into Railway (next part). Never put it in a
   chat, an email, a picture or the app's code on GitHub.

Whoever makes the bot owns it: only their Telegram can send `/revoke` for it. Choose somebody who stays.

If somebody else has ever seen the token, send `/revoke` to BotFather and pick the bot. The old token stops working
and BotFather gives a new one. ("When something changes", below, has the order once the bot is in use.)

### Give the token to the app

1. In Railway, open the service the school uses. One service only: a second copy must not have the token.
2. Open **Variables**. Check that `SECRET_KEY` is there. The app makes a password out of it that Telegram has to show
   with everything it passes on, so nobody else can pretend to be Telegram.
3. Press **New Variable**, name it `TELEGRAM_BOT_TOKEN`, paste the token, and press **Deploy**.

### Connect the bot

1. Open the app at the address the school uses. Sign in as the timetable committee or as somebody on the relief team,
   and open **Relief settings** (the link at the top of the committee's page, or of the Relief page for the relief team).
   The **Telegram** card is at the bottom.
2. It says "The token is set. Connect points Telegram at this copy of the app." Press **Connect the bot**.
3. It says "Connected." and "Connected as @", the bot's username, the day and the app's address. Look at the address: it
   has to be the one people use. Under it is how many people have linked, and two lists: **Not linked** and **Linked**.

Connecting tells Telegram to pass on what people send the bot to this copy of the app, and gives the bot its menu
(`/relief`, `/absent`, `/stop`, `/help`; a later version's commands are sent by themselves). The address is the one Railway gives the service, or the one you opened when Railway
gives none. Nobody gets anything yet: each person links first. Reliefs sent out before then are sent too, in school
hours, as long as their lessons are still to come; so are a request to change that still waits for the team, and a
reminder still to come. An absence planned, asked for or cancelled before the bot was connected is not told afterwards,
and neither is a reminder to set work whose time came before it. An acknowledgement made before then is not told to the
teacher who is away; one made after it is, even for a relief sent out earlier.

| If it says | Do this |
|---|---|
| "Not set up yet. The bot's token goes in Railway's variables (TELEGRAM_BOT_TOKEN) …" | The app has no token. Do the part above, and wait until the deploy is done. |
| "Set SECRET_KEY in Railway variables first: the bot needs it." | Set `SECRET_KEY`, deploy, and press **Connect the bot** again. |
| "Telegram needs a secure address: open the app at its https address and press Connect there." | Open the app at the address that starts with https. |
| "Telegram did not answer, or did not accept the bot. Check TELEGRAM_BOT_TOKEN in Railway variables and try again." | The token was pasted wrongly or has been revoked, or Telegram is down for the moment. |

### Each person links their own Telegram

Everyone does this once, on their own phone.

1. Sign in to the app with your own name (your personal code, or your username and password). Open **Relief**, then
   **My absences**. The **Telegram** card is at the top. It is not there until the bot is connected.
2. Press **Link Telegram**, then **Open the bot**. Telegram opens: press **Start** there.
3. The bot answers "Linked:" and your name, and the card in the app says that you are linked and since when.

If Telegram is not on that computer, send the code on the card to the bot from your phone instead (the card says the
bot's @name). The code works once and runs out in 15 minutes; **Get a new code** makes another.

- Never send the bot your personal code: that one opens the app. The bot asks for a code from the card only. It deletes
  what looks like a code and is not one, and says so. There are two exceptions. After five wrong ones in ten minutes it
  does nothing in that chat for a while: no answer, nothing deleted. And while it waits for an answer it has asked you for, whatever
  you type is the answer, a code too.
- One person has one Telegram account. The same account on a new phone goes on by itself. Linking another Telegram
  account moves it there, and the old one is told.
- To stop, press **Unlink** on the card, or send `/stop` to the bot.
- The bot reads its buttons, a code, `/relief`, `/absent`, `/stop`, `/help` and the answers to its own questions, nothing else. To
  any other line (a "Noted", a sticker) it answers "I can't read messages here. To answer a relief, press a button under
  it. Send /relief to ask for relief."
- Staff with no lessons (EAS staff, and leaders and heads who teach nothing) send `/absent` to submit an absence: the days, the
  whole day or from one time to another, the reason, and **Send**. It is the same absence as **Submit an absence** on the page, and
  their reporting officer is told. A teacher who sends `/absent` is pointed to `/relief`. A leave longer than the days offered is
  submitted on the page.
- The relief team and the timetable committee can unlink anyone: **Relief settings**, the **Telegram** card, **Linked**,
  **Unlink**. Do this at once when somebody has lost their phone. Before they link again with the same account, they end
  Telegram on the lost phone (in Telegram: Settings, Devices), or the messages come to it again. What went there before
  stays on it.
- Somebody who blocks the bot is unlinked by the next message that cannot reach them. Their **Telegram** card in My
  absences then says why ("Your Telegram was unlinked on {day}: the bot was blocked there. Unblock it in Telegram, then
  link again."), until they link again. The relief team is told on Telegram as well (the blocked-bot alert, below), and
  the **History** has the line "Telegram unlinked for {name}: the bot was blocked", by "The app".
- The relief team sees on **Today's Relief Assignments** who is not on Telegram. Those people see their relief in the app, in **Reliefs I'm
  covering**.

### When messages go

These times in **Relief settings**, under **Times**, decide it. Each is a setting; the defaults are:

| Setting | Default | What it does |
|---|---|---|
| Morning message to the relief team at | 06:30 | One message to each of the relief team on Telegram with everything waiting for today. Not on weekends or holidays. |
| Earliest send-out to relief teachers | 06:45 | Nothing reaches a relief teacher before this time of a school day. |
| Cut-off for the day's relief | 14:00 | After it nobody on the team is pinged about today, and Today's Relief Assignments opens on the next school day. |
| Remind the absent teacher to set work at | 07:30 on the day itself | Once, and only while a lesson of that day has no work. |
| Report "not yet acknowledged" | 30 minutes after the send-out | To the relief team, once for each relief. |
| The AI starts picking at | 19:00 the school day before | Until then the two heads of the department can assign first. |
| Remind the two heads (under **Who assigns relief in each department**) | 3 and 1 school days before, at 07:30 | Only while a lesson of their department is not dealt with. Not sent after the last reminder's time. |
| The heads' last reminder at | 18:00 the school day before | Whenever somebody of theirs is away: what is open, left to the relief team, and assigned. Not sent after 22:00. |

Saving checks the order: "The morning message comes at or before the earliest send-out, and both before the cut-off."
"The heads' last reminder comes before the AI starts picking."
The old time "Fill open lessons at" is gone; **The AI starts picking at** (19:00 on the school day before) is a new one of its own. Its value stays in the settings file,
unread.

- **Approve, then Send out.** Approve no longer tells the relief teacher. **Send out** (on a row of **Today's Relief Assignments**, **Send
  out {n} approved** at the top, or **📤 Send out to {name}** on Telegram after **Approve**) does. In school hours it goes
  at once; outside them it is held, and Today's Relief Assignments says "Will be sent at 06:45". The message is made when it goes, from the
  record as it is then: a change or a cancel before then is what goes, or nothing goes. One of the two heads
  of a department who assigns a relief teacher needs no Approve or Send out: the choice is approved and sent out at once.
- **The two heads of a department** are told of a new request from the earliest send-out time to 22:00 (until midnight when it has a
  lesson the next school day), and of an MC sent in today from 06:00. Nothing sent before a department's heads were chosen is told as new.
- **Before the two heads can work** (once, when this version goes live): 1. fill in each person's **reporting officer** on the admin page: filter **Staff** by department, tick
  them, then **Set reporting officer**; the filter **No reporting officer** shows who is left.
  2. The heads link Telegram: somebody chosen first and linked later is told of every request still open since they were chosen, each as
  new. 3. Choose up to two heads for each department in **Relief settings**, which names those not on Telegram (they get no reminder). Until
  then heads can neither submit for others nor assign, and the relief team and the AI arrange everything. Relief already assigned and
  requests already sent stay as they are.
- **The first days of a term.** The heads' reminders go on school days only, so a lesson on the first school day of a term has none, and one
  on its next days has fewer: only the new-request message, and nothing for a request sent before the heads were chosen. They look at
  **My department** on Planned Relief Assignments before the term starts.
- **Before rolling back**, copy `settings.json` of the relief data: the first Relief settings save of the older version drops the heads and
  their reminder times.
- **School hours for relief teachers** are from the earliest send-out time to the cut-off of a school day. After the
  cut-off, only a message about a lesson of that same day still to come goes. Anything to a relief teacher (the relief,
  its reminders, moved, kept, no longer needed, not happening, on again) that falls due outside them waits for the next
  start of school hours, and is not sent if it is no longer true by then. **Remind** outside them sends nothing and says
  "Not sent outside school hours: remind them from {at}."
- **A relief told before its day** is told again 24 hours before its lesson (moved earlier to the last cut-off when that
  falls outside school hours: Friday 14:00 for a Monday lesson) and on the morning itself at the earliest send-out
  time, unless the relief was told less than 12 hours before.
- **The relief team** is not pinged between the cut-off and the next school day's morning message. The morning message
  takes the place of everything asked for in the evening, the night or at a weekend. A request for today that comes
  after the morning message time and before the cut-off is the late request, once its picks are in. A request to change,
  and the "not yet acknowledged" report, still reach the team after the cut-off for a lesson of today until it starts.
  The team's copy of "Cancelled" and the blocked-bot alert wait for the next morning time. A member of the team who is
  away the whole day today (an absence that is not cancelled and not an exam's or event's backup) gets no morning
  message; one away for some periods does. When everyone on the team who is on Telegram is away the whole day, all of them get it. Their
  own absence is counted and named in it as any other, and every other message of the team still reaches them.
- **The "not yet acknowledged" report** names each relief once: when it is still not acknowledged 30 minutes (a setting) after
  it was sent out, and not before an hour before the first period. A reminder does not start the 30 minutes again. It also lists, under "Approved, not sent out ({n}):", each relief of today that is
  approved and not sent out and whose lesson has not started: nobody has told that teacher yet. A morning with only such
  a relief still gets its report, and no all clear goes while one is left. A relief sent out and held is not listed: it
  goes by itself. Once the lesson of such a relief has started, still never sent out, the next report lists it once
  under "Started, never sent out:", and the all clear counts it ("No reliefs are waiting now: 1 never sent out.").
  **Remind them again** reminds only those not acknowledged.
- **After the cut-off**, when Today's Relief Assignments shows the next school day and today still has lessons to come that are open,
  waiting for approval, or approved and not sent out, the page says "Today still has {n} to arrange: show today." above
  the rows. Nobody is pinged for them.
- **The teacher who is away** is told at once, as before: "Relief planned for you". They are reminded once to set
  work, at 07:30 on the day itself (a setting), and only while a lesson of that day has no work. "Who covers you" goes when a relief teacher acknowledges, from the earliest send-out time
  (06:45) to before 18:00, on any day; an acknowledgement after 18:00 or in the night is told at
  06:45 the next morning, if it is still so then. My absences shows the name from the acknowledgement on, at any hour.
- **Files are no longer sent on Telegram.** The relief message says how many there are and has **Open in the app**; they
  are downloaded in **Reliefs I'm covering**. A message queued with files before this version still sends them.

**At the deploy of this version (relief send-out, stage 1), nothing is to be done.** No variable, no step, no change to
the volume. What is already in the data:
- A relief approved before the deploy counts as sent out at its approval: a relief teacher already told of it is not
  told again, it stays in Reliefs I'm covering, and no 24-hours-before or morning reminder is made of it. One approved
  and never told, because no bot was connected then, goes at the first school hours after connecting.
- A relief planned by a head before the deploy, still waiting for the team, keeps waiting for the team's Approve and
  Send out.
- A ping of the kind before ("Relief asked for today") still waiting to go is dropped. If such a ping went on the day of
  the deploy, the same absence can be pinged once more as a late request.
- If the bot is already connected, the first minute after the deploy sends "Covered" to the teacher who is away for each
  lesson acknowledged since the bot was connected and not yet over, and "Please set work" for each reminder to set work
  whose time it is then.
- The settings keep their values; the three new times start at their defaults.

**Rolling back** to the version before. Worked out from the older code, not tried. The older version tells every
approved relief at once, at any hour, and does not read the sent-out mark: sending out or changing first stops nothing.
So roll back between the earliest send-out time (06:45) and the cut-off (14:00) of a school day, because every approved
relief, sent out or not, is then told at once. Messages of the new kinds still queued (the morning message, a late
request, a reminder of a relief, Relief needed again, Who covers you, the alert, Please set work) go when they are
sent. A Relief settings save made while rolled back drops the new times; forward again, they are at their defaults.
Going forward again: a relief the older version told reads "Approved · not sent out" on Today's Relief Assignments, and is not in that
teacher's Reliefs I'm covering, until someone presses **Send out**; that press sends no second message. A takeover done
by the older version (a teacher's own absence taking over the lesson of an exam's or event's backup) drops the mark, so a cover it moved counts as
sent out. A relief on an absence asked for while rolled back has no mark at all: it too counts as sent out at its
approval, as any relief from before this version.

### Turning it off

Press **Disconnect** on the **Telegram** card. It asks "Disconnect? Nobody gets messages until it is connected again."
Press **Disconnect** there too. If it then says "Disconnected here, but Telegram did not answer. The app reads and sends
nothing now.", it is off all the same. Or delete `TELEGRAM_BOT_TOKEN` in Railway and press **Deploy**. Either way nobody
is unlinked, and relief goes on in the app.

After a **Disconnect**, **Connect the bot** turns it on again, and what was done while it was off is told or not told as
at the first time (above). With the variable put back (the same token), the bot is connected again by itself.

### When something changes

| What changes | What happens | What to do |
|---|---|---|
| The app's address | Messages still go out, but their buttons open the old address, and what people press or type goes there. | Redeploy the service first, so that the app learns its new address. Then press **Connect again** on the card and look at the address it shows: it has to be the new one. |
| `SECRET_KEY` | The bot is off: nothing is sent and nothing people press is answered. (Everyone is also signed out, and every personal code changes.) Nobody is unlinked. | Press **Connect the bot**. |
| The token of the same bot (`/revoke`) | Telegram refuses the old token, so nothing goes out. Nothing is given up either: what was to go out waits, and goes once the bot is connected with the new token, as long as it is still true then. Nobody is unlinked. | Press **Disconnect** first. Then `/revoke`, put the new token in Railway, deploy, and press **Connect the bot**. |
| Another bot | The new bot can write to nobody yet: a bot may write only to people who have pressed **Start** in it. | While the old bot is still connected, everyone sends `/stop` to it or presses **Unlink** (the relief team can do it for them on the card, under **Linked**). Then press **Disconnect**, put the new token in Railway, deploy, press **Connect the bot**, and everyone links again: each then gets what is still to come. Whoever is still linked when the new bot is connected cannot be written to, and what was meant for them fails and is not sent again by itself. |

After any of the last three, what was planned, asked for or cancelled while the bot was off is not told afterwards;
reliefs still to come are. Connecting drops what people sent the bot while it could not be answered: they press or type
it again.

**When Telegram is down** (or refuses the token), nothing is given up and no try is counted: the app asks Telegram every 20
seconds whether it is back, and what waits goes within half a minute of that, oldest first. What is no longer true by then
(a relief moved meanwhile, a lesson that is over) is not sent. A report or an all clear more than 30 minutes late is not
sent. A message to a relief teacher held up past the end of their school hours waits for the next school hours, and goes
then if it is still true; so does the team's copy of "Cancelled", and "Who covers you" held up past 18:00 waits for
06:45. The morning message goes when the app or Telegram is
back, until the cut-off. A late request, Relief needed again and Relief teacher no longer free are made only inside the team's window (the last also on an evening or a day off to the head who chose, from the earliest send-out time to 22:00), and the
blocked-bot alert only in the first team window after the block was found: one the app was down for is not made later.
If the outage began while a message was on its way and no answer came, that one message shows as "May not have been sent"
(press **Remind**); the rest wait as above. The log has one line when it begins ("network", or "unsure" in that case) and
"Telegram answers again" once when it ends. A message that fails by
itself, again and again while others go, is tried six times over about 43 minutes and then shows as "Could not be sent".
**Relief settings**, on the **Telegram** card, lists the messages that could not be sent, or may not have been, since
Monday, by kind, name and time, never their text: all but reliefs (their line is on **Today's Relief Assignments**), reports and all clears. The
list is shown to the relief team alone, since it names who was away; the timetable committee sees the card without it.

**When `relief/telegram.db` is damaged** (the Telegram cards say only "Something went wrong. Try again.", **Today's Relief Assignments** looks as
it does without a bot, and the log says "the message sender failed" or "a message could not be sent"), relief goes on in the app, but nothing goes to Telegram
and nothing people press there is answered. To start Telegram again: delete `relief/telegram.db`, `relief/telegram.db-wal`
and `relief/telegram.db-shm` on the volume (for example from a shell on the service, in `/data/relief/`), redeploy, press
**Connect the bot**, and everyone links again. What is lost: who had linked, the messages waiting and what was sent before
(so **Today's Relief Assignments** shows the earlier reliefs as not sent), and any conversation with the bot in the middle. The absences, the
reliefs and the History are kept: they are in other files.

**One copy only.** Telegram passes what people send a bot to one address. If somebody puts the same token on a second
copy and presses Connect there, what people press and type goes to that copy, which knows nobody. To put it right, take
the token off the second copy and press **Connect again** on the one the school uses.

### Trying it without a bot

Set `TELEGRAM_BOT_TOKEN=practice` (with `SECRET_KEY`) on a copy for trying things, such as a local run. The card says
"Practice mode: nothing is sent to Telegram." Press **Connect the bot** to see the Telegram cards in Relief settings and
My absences, and **Today's Relief Assignments** with a bot connected. Nobody can link there: there is no bot to open, so **Link Telegram**
shows the code but no **Open the bot** button, and there is nothing to send the code to. So no message is made, and **Today's Relief Assignments** says "Not on Telegram" for
everybody. To see the messages too, a developer has to stand in for Telegram (with `RELIEF_JOBS=on`). Never use it on the
copy the school uses: those who are linked there would be marked as told, with nothing sent. With a real token
afterwards, press **Connect the bot** once more.

## What leaves the server

Nothing, unless you set `ANTHROPIC_API_KEY` (or the server still holds `AI_PROVIDER=anthropic` with `AI_API_KEY` from an earlier version, which counts as the same thing) or `TELEGRAM_BOT_TOKEN`. The app has no AI inside, and these two are the only places outside the server it calls: Anthropic's API and Telegram's. With `ANTHROPIC_API_KEY` set, two things go to Anthropic's API at its usual address (do not set `ANTHROPIC_BASE_URL` on the service, which would send them to another address):

- **The box on the Fix card** sends the words the lead types in it (at most 300 characters) and a fixed instruction, and nothing else: no list of teachers, classes, students or lessons, and no part of the timetable. A name the lead types is part of their words. Nothing typed is stored.
- **Relief picks** (relief stage 3) send, for each lesson to cover, the teachers who are free as labels ("Teacher 4"), their departments, subjects, teaching and relief period counts, and the school's relief rules text with names replaced by labels. They never send staff names, absence reasons, work or remarks. Write people in the rules by their full name, so the app can replace them. The model is the same `ANTHROPIC_API_KEY` and `TYPED_REQUEST_MODEL` as the typed requests. With no key, every pick uses the app's own order. Open lessons are picked for from 19:00 on the school day before (**The AI starts picking at** in Relief settings), the nearest first; one that comes after that is picked for at once. The app makes at most 60 AI picks in any 10 minutes for the whole server; past that, a lesson of today is picked by the app's own order at once, and a lesson of a later date waits for the next runs, minute by minute.

With `TELEGRAM_BOT_TOKEN` set and the bot connected, **Telegram** gets these messages, each for one person who has linked their own Telegram. Somebody not linked who writes to the bot is told that their Telegram is not linked, or that their code is not right; somebody whose link moved, or who sends `/stop`, is told so; somebody linked who writes what the bot does not read is told that it cannot read messages there.

| For | What the message holds |
|---|---|
| the relief teacher, once the relief team has approved the relief and sent it out (or a head chose them when planning), in school hours alone | the absent teacher's name, the day, the lesson (classes, subject, group), its periods, times and room, the work text and the link the absent teacher left, and how many work files there are ("Files: {n}. Open the app to download them."): no file is sent on Telegram, and the button **Open in the app** opens Reliefs I'm covering. For a relief told before its day, a reminder 24 hours before and one on the morning itself: the relief message again while it is not acknowledged, else a short line with the lesson, its times and room, and "For {absent}. The work is in the app.". Later, when that changes: that the relief was moved, kept, is no longer needed, or that the lesson is not happening (with the name of the exam or event and the class) or is on again. A reminder from the team is the relief message once more |
| the absent teacher | for relief somebody else planned: the dates, whole day or which periods, who planned it, how many lessons will be covered, and to set work (they acknowledge nothing: the relief teacher does). **Who covers you**, once a relief teacher acknowledges one of their lessons, from 06:45 to before 18:00 (an acknowledgement in the evening or the night is told at 06:45 the next morning): the lesson, its start, and that relief teacher's name (never for an exam's or event's backup). **Please set work**, once, at 07:30 on the day while a lesson of that day has no work: the lessons without work (class, subject, periods), with **Open in the app** (never for a backup) |
| the reporting officer | who is away, on which dates, whole day or which periods, and the kind of reason (Medical, Child sick, Course or Other). This is the only message to somebody else that says anything of why a person is away |
| the one or two heads of a department | of their own people's requests, never an exam's or event's: who is away, on which days and how many lessons each day; the evening before also each lesson assigned (class, subject, periods) with its relief teacher; for an MC sent in today, who is away and how many lessons; for a relief teacher they chose who is no longer free then, what the relief team is told. Never the reason or the remarks |
| the relief team | **the morning message**, at the morning time of a school day when a lesson of today is to cover (not to a member away the whole day, unless the whole team is): the day, how many absences and lessons, how many wait for approval, are approved and not sent out, are sent out and held (with when they go), have nobody free, or are sent out already, and who is away with whole day or which periods (the first eight, then how many more); **the late request**, for an absence for today sent between the morning time and the cut-off, once its picks are in or five minutes after it was sent: whose absence, whole day or which periods, and how many lessons wait for approval (not to who sent it or the absent teacher, never for a backup); **Relief needed again**, when an approved relief's teacher is away then: the day, the lesson, whose absence, who was to cover it, and whether a new pick waits; **Relief teacher no longer free**, when they can no longer take it (an exam duty, an event, a lesson, another relief, their scheduled hours): the day, the lesson, whose absence, who is to cover it, and why (the exam's or event's name, or their hours that day). Once for each cause, so the same one coming back is not told again; relief that clashes already when this goes live is told then; **the blocked-bot alert**: who blocked the bot and which message they did not get (a relief by its lesson, any other by its kind), one a person a day, not to that person; a request to change: who asks, the lesson, the line they typed, the new pick's name and the reason for it; who has not acknowledged which lesson and when they were told, which are approved and not sent out, and once which started and were never sent out; that all have; whose absence was cancelled, for which dates and by whom (not of an exam's or event's backup that the app ended itself, when a schedule is withdrawn or a duty changes); and once a week the numbers of the week, with the three teachers who took most relief and the departments. Between the cut-off and the morning time the team gets only a request to change and the report for a lesson of today still to come, and the weekly summary at its own time |
| whoever was told of an absence, and whoever planned it (for an event's backup, its teacher in charge at that moment) | whose absence was cancelled, for which dates and by whom. A backup the app ended itself is told only to the person on duty and the reporting officer, if they were told of it, and to its relief teachers (as no longer needed) |
| anyone submitting an absence with `/absent` | the questions and their buttons: their own name, dates, times, the kinds of reason, the names of staff who match what they type for a reporting officer, and what was chosen before **Send**; after it, its days and times, and whether the reporting officer will be told. A typed reason is never said back |
| anyone asking for relief with `/relief` | the questions and their buttons: their own name, dates, periods, the kinds of reason, the names of staff who match what they type for a reporting officer, their lessons (a lesson takes several messages, each followed by its question again saying what is set, until **Next**), and a list of what was chosen before **Send**; after it, how many lessons were sent, the reporting officer's name when they are not on Telegram (so the teacher tells them), and the names of files that could not be attached |

Telegram also gets everything people type or send to the bot: the line for **Other**, why they ask to change (which goes on to the relief team; only while Relief settings let them ask) or cancel (which is shown back to them before they confirm), the work they type for a lesson, and the files and photos they send as work (the app fetches those from Telegram after **Send**). Of what Telegram knows about a person, the app keeps the number of their chat and their @name. Connecting sends Telegram the app's address, the password made from SECRET_KEY (section 6, Give the token to the app) and the bot's menu, and the buttons that open the app hold its address.

The app never sends Telegram the typed line of an absence's reason, the remarks for the relief team, anybody's phone number (it has none and asks for none), anybody's password or personal code (for one a person types, see below), the student list or the timetable. A code for linking (one use, 15 minutes) is in the link that opens the bot.

Chats with a bot are not end-to-end encrypted: Telegram, the company, can read them, and what was sent stays in the chat and on Telegram's servers after somebody unlinks. Work for a lesson and reasons typed to the bot should hold nothing that must not leave the school. A personal code sent to the bot by mistake is deleted from the chat when Telegram allows it (section 6), but has passed through Telegram by then. One typed while the bot waits for an answer is not deleted: it is the answer, and goes to the relief teacher (work) or the relief team (why).

**The relief timer.** `RELIEF_JOBS=on` (the Dockerfile sets it) starts a background timer that makes picks when due and, with `TELEGRAM_BOT_TOKEN`, sends the Telegram messages. The unused second Railway copy builds from the same Dockerfile, so it runs its own timer on its own data. Without the token it sends nothing on Telegram: do not add it there. The emails below run on the same variable, with or without the token. Importing `app` in the container (for example running `tests/smoke.py` in a Railway shell) starts a timer too. Picks are made from **The AI starts picking at** (19:00) on the school day before the lesson, and at once for one that comes after that; the other times in Relief settings decide when people are told.

Who sees what inside the app: a head's browser receives the whole setup, because the editor works on all of it, including
the student list once students are added, although the Students, Download and Edit and Publish steps are hidden from heads and
the server refuses their changes to anything but groups, bands, who teaches which class and group, and new teachers. Give `HEADS_CODE`
only to people who may see the student list. Teachers and students never receive the setup.

What an outside AI agent sees is what the committee gives it: the configuration workbook from step 7. That workbook
holds teachers' names, and the **Students** sheet once students have been added: each student's Student ID, class,
level and groups, with no name, because names are not saved on the site. The timetable does not need the student
list: download the workbook before adding students, or delete the Students sheet from the copy you hand over,
if the agent should not see the student list at all.

## Emails

**Relief settings → Emails** has three switches, all off until somebody on the timetable committee or the relief team turns them on. The school's hub sends the
emails from the school's own mailbox; this app says what and to whom (by hub account) with `HUB_API_URL` and `HUB_API_KEY`, and holds no email address but those typed in for the day's absences (below).
The mailbox is set on the hub (`SMTP_USERNAME` and `SMTP_PASSWORD` on its API service).

- **The day's absences**, to the staff chosen by name under **Who gets it**, whatever their role (nobody at first; one switched off gets none), every school day at the time set (08:00): who is
  away, for how long, the reason picked from the list, how many of their lessons have relief arranged, and anybody reported after the last email. Never anything typed (the line for **Other**, a remark), the
  reporting officer or who relieves whom. Everybody chosen sees the reasons. The subject holds no name or reason.
  Under **Also send to these email addresses** it also goes to addresses typed in with a name (50 at most), for those with no Google account on the hub. Only `schools.gov.sg` and `moe.gov.sg` are
  taken, here and by the hub, which must be a version that knows them. They are kept in this app's data and shown only to whoever may change them; the History says who added or took off which. Nobody
  is taken off by themselves: take off whoever leaves. **Send a test** beside one sends it the made-up example.
- **Reporting officers who are not on Telegram**: the words Telegram would give them, with the reason picked from the list and never anything typed.
- **Relief teachers who are not on Telegram**: each relief once it is sent out, in the hours Telegram has, to acknowledge in the app (signed in: a link that did it by itself would be pressed by what
  scans the school's mail); then its reminders, the team's **Remind**, and that it is theirs no more. The work the absent teacher typed is not in it. What failed is tried for 20 minutes, then the row on
  Today's Relief Assignments says so and the relief team is told. Email is slow for a relief of today: still call whoever has not acknowledged.

**Copy today's report** gives the day's email as text, to paste and send by hand; it needs no mailbox and no hub, and sends nothing.

Somebody chosen by name gets one only when their account here is linked to the hub and the hub has an address for them: **Who has no address?** lists the rest. When the hub cannot
send, it is tried for an hour (the day's email never after noon), then the card says so and the relief team is told on Telegram. A copy of every email stays in the Sent folder of the school's mailbox, so whoever can open that mailbox can read who was away and why.

## Student names

Students are known by **Student ID** only, and the ID is required (a row with no ID is refused). The site saves no student's name: a Name column in a
pasted or uploaded list, a setup workbook, a timetable workbook or a database is emptied before the file is kept (so is any column headed with "name",
such as "Student Name"). Names are read from the school's hub at the moment a page or file is made, and kept in memory only.

**Where names come from.** The hub holds every student's account, and a student's hub username is their Student ID on the Students step (letter case
and spaces aside). This site asks the hub for the names with the key the two already share: `HUB_API_URL` (the hub API's address) and `HUB_API_KEY`
here, the same key as `TIMETABLE_APP_KEY` on the hub. No Google Sheet and no Google key are needed. With either variable missing, or the hub not
answering, everything works and shows the Student ID in the name's place; the Admin page's **Student names** card says how many names were read and,
when a read fails, why.

**The first start with this version runs a one-off clean before the site answers.** It rewrites the files already on the volume (the setup, restore
points, history, drafts, saved versions, options, the published timetable and its files, exam schedules) without student names, and removes any student
with no ID. It prints two lines in the deploy log, counts only (no names, no file paths):

- `The clean of student names took N s and changed M files, removed K students with no ID.` the rewrites are done and the site starts answering.
- `The clean of student names found L files to look at.` printed later, from a background pass that only looks over every file on the volume for what is
  left and changes nothing. Until it ends, `names_clean.json` says `"listing"`. L files are ones the clean could not rewrite (for example an unreadable
  restore point) or that still hold a name; their paths are in `names_clean.json`, never in the log.

A line `warning: the clean of student names left a file as it was (…)` names only the kind of error. The clean is marked done in `names_clean.json` in the data
folder (state `done`); it never runs again once it says so, and delete nothing there. `railway.json` sets `healthcheckTimeout` to 600 seconds so a long clean
does not fail the health check. If a deploy still fails its health check, deploy again: the clean is cut short safely, and the next start finishes it in
the background (and, if it was only the listing that was cut short, does the listing alone) while the site answers.

**A second one-off clean follows it (`notes_clean.py`).** One line of the setup's "2027 notes" sheet named a student, and every saved copy of the setup carries
that sheet. The first start with this version puts "One student" there, in every file that has the line, before the site answers, and prints
`The clean of the notes sheet took N s and changed M files.` Then it searches the volume again with the names the hub gives and prints
`The search after the clean of the notes sheet found L files to look at.`; the Admin page's Student names card then shows that new list. If the hub cannot be
read for ten minutes the old list stays, and the next start tries the search again. A file where the line has another shape is not changed and is put on the list;
a file already on the list stays on it unless that line was the reason (the hub does not know students who have left). If the first clean has not ended, this one
prints `The clean of the notes sheet waits for the first clean to end` and the next start does it. It is marked done in `notes_clean.json`. A workbook that still has the
name in that line brings it back when it is uploaded: change the line in the workbook too.

## Coming from an earlier version

Earlier versions generated the timetable inside the app, with an optional AI timetabler.

- These variables are no longer read and can be deleted in Railway: `AI_EFFORT`, `AI_BASE_URL`, `SOLVE_SECONDS`,
  `SOLVE_MAX_SECONDS`, `SOLVE_WORKERS`, `STAGED_FROM_CLASSES`, `MOCK_SOLVE_SECONDS`. Leaving them set does no harm.
- `AI_PROVIDER`, `AI_API_KEY` and `AI_MODEL` are read for one thing only: with `AI_PROVIDER=anthropic` and a key in
  `AI_API_KEY`, the Fix card on step 8 has the box to type a request in (see `ANTHROPIC_API_KEY` above), read by the
  model `AI_MODEL` names. A key with another provider, or with no provider named, is never used. Delete
  `AI_API_KEY` if you do not want the box.
- A timetable already published stays published.
- The `runs/` folder on the volume is no longer written and can be left.
- Generate, the chat and Adjust timetable are gone: make the timetable with the skill outside the app, then upload it on step 8
  and publish it on the School calendar (Relief settings).
