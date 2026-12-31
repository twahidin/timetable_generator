# Relief: SMC sees and assigns early, dated exclusions, EAS absences, and the daily email

> **Narrowed, once approved,** by `2026-12-30-relief-ro-and-two-heads-design.md`: who may assign, and who may submit for somebody else.
>
> **Changed by the lead on 31 December 2026:**
> - Only the person's RO and the relief team read an absence's reason ("RO and Relief Team"). So the daily email of piece 4, which
>   goes to all of SMC, carries no reason, and in piece 3 SMC sees neither the reason nor the remarks.
> - An RO may be someone who is not a school leader, HOD or SH ("Yes they an RO too"). Piece 3 lets anyone who is set as a person's
>   RO submit for that person, and open those people's requests, whatever their own group.

Date: 30 December 2026. Status: **approved by the lead on 30 December 2026** ("Approve, SHs in").

Everything below that is not in the lead's own words is marked **my call**, with its reason. The lead may change any of them.

## What the lead said

The request, as written:

1. "Under relief, I need a way for EAS staff to submit their attendance ( ie they are executive so they do not need relief as
   they are not teacher but their RO should be informed of their absence reason )"
2. "Daily report for SLs and SMC for all absences, email them daily by a certain time ( relief settings )"
3. "Need a way for certain people to be excluded for relief for a certain period of time so that we can exclude them from
   relief ( Under relief settings )"
4. "Allow SMC members and school leaders to see all the relief arrangements for today but cannot edit unless it is planned
   relief, SMC members can see all the relief requests too but view only, can I check if teacher asks for relief early, would it
   appear for planned relief so that SMC members can assigned before the timetable team"

Then, asked:

5. When SMC assigns relief for a teacher's early request, is that final, or does the relief team approve it: "Final, no approval".
6. Which app sends the emails, the hub or this one: "Hub sends".

Then, on reading the plan for piece 1:

7. "AI should not assign until 7 pm SG time before so that heads can start assigning first."

The answer given to the question in 4: no. An early request is on Planned Relief Assignments, which only the relief team can
open; Relief Planning lists only what a head entered themselves.

## Words

- **SMC and school leaders**: everyone whose group in this app is School leader, HOD or SH (`accounts.people.MANAGEMENT`), the
  people who hold `relief.plan` today. One definition for the view, the assigning and the email (**my call**: the hub's role
  list is a second one, and the two differ while `HUB_ROLES` is off). SHs are in: the lead's decision.
- **EAS staff**: people whose group is Executive.
- **No-cover absence**: an absence with no lesson to cover: every EAS absence, and a teacher's, HOD's or school leader's when they
  have no lesson or duty in that time. The lead asked for "all absences", and today the app refuses these, so the daily email would
  leave those people out without saying so.
- **Early request**: a teacher's own request, for a lesson on a date after today (school time).
- **RO**: the reporting officer.

## Goals, non-goals, anti-goals

Goals: SMC can settle relief for an early request before the relief team gets to it; the people in charge know each morning who
is away; EAS absences are recorded and their RO told; a person can be left out of relief for some dates without anyone having to
remember to put them back.

Non-goals: leave approval or leave balances; medical certificates; attendance taking (who is present); EAS absences on
Telegram's `/relief`; the Term Relief Report and Weekly summary for SMC; a choice of email layout; emails to anyone outside the staff.

Anti-goals (a failure even if it works): a typed reason or a remark in any email or in what an RO is sent; an EAS absence that
makes a relief pick or is counted as a lesson to cover; SMC able to change today's arrangements they did not plan; two copies of
the day's email; an email that silently stops going; a real staff name in the repository or the tests.

## Constraints

- As the relief module: Flask, plain JavaScript, JSON files, school time, the existing test style; no real model call and no
  real email in a test.
- The hub is a separate app. A keyed call from this app to it already exists for student names
  (`people/student_names.py`, header `X-Hub-Key`: `HUB_API_KEY` here, `TIMETABLE_APP_KEY` there). The email uses the same key.
- The hub's email sender (`services/comms/email_service.py`) is on its staging branch only. **A real send has never been
  confirmed**, nor that Railway lets it reach Gmail.
- The hub knows an address only for staff who linked Google sign-in (`google_email`).

## Approaches

**Who sends the email.** (a) *The hub sends; this app writes the report.* **The lead's choice.** Addresses follow people's hub
accounts, and one mailbox is set up once. It needs both apps changed. (b) *This app sends by itself*, to addresses typed in the
settings: one app, but the list goes out of date, and someone who changes role keeps getting absence reasons.

**Where a no-cover absence is kept.** (a) *A store of its own* (its own folder under `DATA/relief`, its own module), read by the few pages
that show both. **My call.** (b) *An absence record with no lessons*: about thirty places read every absence record, and each
would have to learn to skip it; one missed is a wrong count or a wrong message. `absences.new` also refuses dates outside the
school calendar and an absence with nothing to cover, both normal for EAS. (c) *In the hub*: two places for staff absences.

**The order (my call).** Four pieces, each its own branch, plan, review and pull request. Only piece 4 touches the hub and waits
on email that is not yet proven, so it holds up nothing else.

## Piece 1: SMC and school leaders see everything, and assign early requests

**What they see.** Three more tabs, view only: Today's Relief Assignments, All Relief Requests, Planned Relief Assignments. They
see what the relief team sees there, reasons included (they may already open any absence). A new right, `relief.view`, goes to
School leaders, HODs, SHs and the relief team, and opens only the reads behind those tabs. Every existing write on them stays
the relief team's, refused by the server, not merely hidden. "Waiting for you" reads "Waiting for the relief team" for a viewer.
Today's WhatsApp message and Remind are not shown. "New since you last looked" on All Relief Requests is kept for each person
as now, so a viewer has their own.

**What they can change.** On Planned Relief Assignments each lesson dated after today that has nobody approved has **Assign**: the
same ranked "free then" list as Relief Planning, with combining. It is for any teacher in the school (**my call**: SMC already
plans for any teacher), and covers every row on that tab: teachers' own requests, requests another head entered, and exam or
event backups (**my call**: all of these are planned relief).

- **It is final.** The choice is approved and sent out in the assigner's name, exactly as a head's own planned choice is
  (`cover.chose`), and reaches the relief teacher at the same times and with the same repeats.
- A pick by the AI still waiting is replaced. The AI never moves a head's choice.
- If the relief team has approved someone already, or another head has assigned: refused with the existing sentence that it is
  approved already. Whoever saves first stands. A split lesson stays the relief team's.
- The assigner may change or take off their own choice until the lesson starts, as with relief they planned (as built: on Planned Relief
  Assignments, so up to the evening before; on the day itself Today is view only for them, as the lead asked, and they tell the relief team). Taken off, the
  lesson is open again and the AI picks for the relief team to approve.
- The relief team gets no extra message. The row says "Planned by {name}" and they can still Change it.
- **On the lesson's own day** only the relief team assigns, whoever entered the request, exam and event backups included (**my
  call**: the team is rearranging everything then, and two groups assigning at once would collide). The one exception is the
  lead's "unless it is planned relief": a head keeps, on the day too, what they can do now with a request they entered
  themselves, and with a choice that is already their own. The server lets a head choose on others' requests that day at present;
  that is closed.
- **Nobody has the final word on their own cover** (**my call**). When the head is the absent person, whoever entered the absence
  and also for their own exam or event backup, their choice waits for the relief team. Another SMC member may make it final.

**The AI waits until 19:00.** Today it picks the moment a request comes in, so heads never go first. From now on it picks for a
lesson from 19:00, school time, on the school day before it.

- For a Monday lesson that is Friday 19:00 (**my call**: "before" read as the school day before, as the app's reminders do, so
  the relief team does not meet Monday's picks for the first time on Monday morning). A head may still assign over the AI's pick
  until the day itself, unless the relief team has approved it.
- A request that comes in after that time, or on the day, is picked at once, as now.
- The time is in Relief settings, "The AI starts picking at", 19:00 to start with (**my call**).
- The same wait holds for every pick the AI makes by itself, a new pick after a relief teacher asks to change included. The one
  exception is **Fill now**, a deliberate press by the relief team (**my call**).
- Until then an open lesson says when: "The AI picks from Mon 12 Oct, 19:00". A pick already made when this goes live stays.

This changes three earlier decisions: that every open lesson is picked as soon as it is there; that on a teacher's own request a head's choice waits for the relief team (20 November), and
that Planned Relief Assignments is the relief team's and view only (27 November). The code pairs "planned by a head" with the
absence's `how == "planned"` in several places (`absences._may_choose`, `absences.choose`, `web._planned`); on an asked absence
the cover's own `cover.planned_by` must decide instead.

## Piece 2: leaving someone out of relief for some dates

In Relief settings, under "Never give relief to": **Leave out for some dates**. Each line is a person, a first and last day (both
counted, both needed) and an optional note of up to 100 characters, shown on the settings page only. A person may have several
lines. Whoever can save Relief settings today can change it: the relief team and the timetable committee (**my call**: SMC and
school leaders see it, as they see the settings now).

- On those dates the person is not free for relief to anyone: not to the AI, the relief team, a head, or for combining. Where
  people who are busy are listed, they show as "Left out of relief until {last day}", never with the note.
- It is by the lesson's date, not the day the choice is made. It ends by itself. Past lines are folded away, not deleted.
- **Relief already given** inside the dates: a pick still waiting is dropped and picked again. An approved one stays and can be
  sent out (**my call**: the teacher may have been told), so the check that
  someone is still free when a relief is sent out must not refuse it, nor Today mark it as out of date, for this reason alone. Saving lists those that stay, so the relief team can change them.
- Their own absences, exam duties and events are not affected, and their lessons are still covered when they are away.
- A settings page left open since before this must not wipe the list when it is saved (`settings.SINCE`).

## Piece 3: EAS absences, and others with nothing to cover

**The form.** EAS staff open Relief (the hub's Timetable Relief link already shows for all staff) and see two tabs, **My
absences** and **Submit absence**:

- which days: one or several, up to 20 at once, today or later, any Monday to Friday, school holidays and term breaks included
  (**my call**: EAS work through them). A longer leave is given as a first and last day, up to 6 months;
- the whole day, or from and to a clock time, not periods;
- the reason, from the same list as teachers with "EAS Only - Annual Leave" first; "Others" takes a line;
- the RO, from the staff list, remembered on that device as now;
- remarks (optional), for the relief team and SMC only.

It says plainly: "No relief will be arranged." A new right, `absence.own`, opens this and nothing else of relief. An executive who
is also on the relief team keeps the team's tabs and uses this form for themselves.

**Others with nothing to cover** (**my call**, from "all absences"). A school leader or HOD who teaches nothing gets the same short
form. A teacher keeps the form they have; when they have no lesson or duty in the time chosen, it no longer refuses but says
"You have no lessons then, so no relief will be arranged", sends the absence as a no-cover one and tells the RO. Dates that are not
school days stay refused for people who teach. An Executive who does teach gets the teacher's form, so their lessons are covered.

**The RO is told at once** on Telegram: who, which days, what time, and the reason as chosen from the list; "Other" says only
"Other", as for teachers today. If the RO is not on Telegram the form says so, so the person tells them (piece 4 adds the email). A change of dates or a
cancellation is told to an RO who was told of the absence.

**Changing it.** The person, and the relief team, may change the days and times or cancel, until the last day is over; a cancel
takes an optional reason. The relief team, SMC and school leaders may submit for an EAS colleague who has rung in sick (**my
call**); as for teachers, whoever entered it may correct or cancel it too, and the colleague is told on Telegram if they are on
it. Two absences of one person that overlap are refused.

**Where it shows.** On All Relief Requests, marked "No relief needed" (and "EAS" for EAS staff), for the relief team, SMC and school leaders; not on
Today's or Planned Relief Assignments. It is in the daily email. It is in none of the relief counts, the morning message, the
weekly summary, the term report, the AI's work, or what the hub's assistant reads.

**Before it can be used**, each EAS person needs a record in this app, group Executive, linked to their hub account. An admin does
this on People and Hub sign-in ("Link many at once"). Someone who arrives unlinked gets the existing waiting page.

## Piece 4: the daily email

**In Relief settings**: "Email the day's absences to SMC and school leaders", off until switched on, and its time, 08:00 to start
with (**my call**: after the 07:00 cut-off and the 07:40 acknowledgements). Below it: when the last one went and to how many, or
that it failed; who will get none because the hub has no address for them; and **Send me a test**, which emails only the person
who presses it, with made-up names.

**The email**, plain text:

    Subject: Staff absences · Mon 11 Jan · 4 away

    TEACHERS (3)
    Teacher A · whole day · Personal - Medical Leave / Hospitalisation Leave · relief arranged for 4 of 5 lessons
    Teacher B · 08:00 to 10:00 · Professional - Courses / Briefings · relief arranged for 2 of 2 lessons
    Teacher C · whole day · Other · no lessons to cover

    EAS (1)
    Officer D · 14:00 to 17:00 · EAS Only - Annual Leave

    REPORTED AFTER THE LAST EMAIL
    Fri 8 Jan · Teacher E · whole day · Other

    Open All Relief Requests: (link)

- The reason is the one chosen from the list. Never what was typed for "Others", nor remarks, the RO or who relieves whom. No
  name is in the subject. Cancelled absences and exam or event backups are left out.
- "Arranged" is approved by the relief team or assigned by a head.
- It goes every school day, saying "Nobody is away" when so, so that no email means something is wrong (**my call**). On other
  weekdays it goes only if someone is away. Never at the weekend.
- An absence sent in after the email is in the next one, under the last heading (**my call**: no second email the same day).
- Recipients: school leaders, HODs and SHs who are not switched off, worked out each morning. Each gets their own copy.

**How it is sent.** This app makes the report once a day at the set time and asks the hub to email it, giving the recipients as
hub user ids, never addresses. The hub answers only the shared key, mails only active staff at their own linked address, and
says for each whether it was accepted or has no address. Each email carries a key (what it is, the date, the person): the hub
sends a key once, so a repeat after a lost answer is not a second copy. A failure is tried again for up to an hour; then the
settings page says so and the relief team is told on Telegram. If this app was down at the time it sends when it is back, until
noon. Neither app writes the email's text or an address in its logs.

**The RO by email**, with a switch of its own in Relief settings, off to start with (**my call**: turning the daily email off must
not stop ROs being told, and nothing goes to staff before the lead has seen the test). Once on, an RO who is not on Telegram, for a teacher's or an EAS absence, is emailed the same words instead. Only when
the hub has no address either does the form say to tell them yourself.

**Getting it live, in this order**: the hub's sender goes to its production without the loan form feature it was written with; the
lead sets the Gmail address and app password in Railway; Send me a test arrives in the lead's inbox; the lead looks at the list of
people with no address; the two settings are switched on. The staging hub holds copies of real staff and has no key for this app, so the
test button is how it is checked, not staging. `docs/DEPLOY.md` says what is emailed, to whom, and that every copy also stays in
the school Gmail's Sent folder, so whoever can open that account can read the reasons.

## Left to the builder

File layout, route names, wording not given here, the look of Assign and of the exclusion lines (follow the existing pickers and
chips), how the hub records keys already sent, and tests. Each new right is added to `rights()`, to `gives()` and to the route map test.
