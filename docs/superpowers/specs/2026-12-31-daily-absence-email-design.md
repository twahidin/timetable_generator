# The daily email of absences

Date: 31 December 2026. Status: **waiting for the lead's approval.** It replaces piece 4 of
`2026-12-30-relief-eas-email-and-smc-view-design.md`, brought up to date with what was decided and built since. Whatever is not in
the lead's own words is marked **my call**.

## What the lead said

- "Daily report for SLs and SMC for all absences, email them daily by a certain time ( relief settings )"
- Which app sends it: "Hub sends". SHs are in: "Approve, SHs in".
- Who reads why somebody is away: "RO and Relief Team". So this email says nothing about why.

## What it is

Each school day at a set time, every school leader, HOD and SH is emailed who is away that day.

    Subject: Staff absences · Mon 11 Jan · 4 away

    TEACHERS (3)
    Teacher A · whole day · relief arranged for 4 of 5 lessons
    Teacher B · 08:00 to 10:00 · relief arranged for 2 of 2 lessons
    Teacher C · whole day · no lessons to cover

    EAS (1)
    Officer D · 14:00 to 17:00

    REPORTED AFTER THE LAST EMAIL
    Fri 8 Jan · Teacher E · whole day

    Open All Relief Requests: (link)

- **Changed 2027-01-01, at the lead's word:** the reason picked from the list is in it now; anything typed still never is.
- **Never in it (as first decided):** the reason, listed or typed; remarks; the RO; who relieves whom. No name is in the subject.
- "Arranged" is approved by the relief team or assigned by a head. Lessons that need no relief, or that an exam or event stops, are not counted.
- Left out: cancelled absences, test entries that were cleared, and backups made for exams and events.
- **My call:** school days always get one, saying "Nobody is away" when so; then no email means something is wrong. A weekday
  that is not a school day gets one only if somebody is away. Never on a weekend.
- **My call:** an absence sent in after the email went is in the next one, under the last heading. No second email that day.

## In Relief settings

- "Email the day's absences to school leaders and SMC": off until switched on. The time: 08:00 to start with (**my call**: after the
  07:40 acknowledgements, with most of the day's relief settled).
- When the last one went, to how many, or that it failed.
- Who gets none, by name, because the hub has no address for them.
- **Send me a test:** made-up names, to the person who presses it only.

## Whose address

**Changed 2027-01-01, at the lead's word:** some who need it have no Google account, so addresses can be typed in too, for the day's email
only, at `schools.gov.sg` and `moe.gov.sg` and nowhere else. This app and the hub each refuse any other. What follows is as first decided.

The hub knows an address only for people who linked their Google account there. **My call:** it stays the only source. Whoever has
not linked is listed in the settings, and does it once in the hub's own settings. Typing addresses in was not chosen: a list by
hand goes out of date, and a slip of the finger sends staff absences to a stranger.

## Teachers with no lessons then

"All absences" needs these too, and today the app refuses them ("There are no lessons to cover in that time").

- The form then says "You have no lessons then, so no relief will be arranged", and takes it. It is kept with the EAS absences
  (`relief/away.py`), and the RO is told, as for EAS staff. So for anybody who teaches, HODs and school leaders included.
- A school leader or HOD who teaches nothing gets the EAS form.
- Days that are not school days stay refused for people who teach. Several days with a lesson on only some stay one ordinary request.
- Changing one to a time with lessons is refused: "You have lessons then. Cancel this and ask for relief."
- **If the timetable changes** and there are lessons then after all, All Relief Requests marks it "Has lessons now, no relief asked
  for", the email says the same, and the relief team is told once on Telegram.
- **Found while building:** nobody away this way is given relief for those hours, and relief approved to them before opens again. Left as it was, a person
  with no lessons would have looked free.
- **My call:** the bot's `/relief` does not take them; it says to use the page.

## ROs by email

**My call**, a switch of its own, off to start with: an RO who is not on Telegram is emailed the words the bot would have sent
them, for a teacher's or an EAS absence. That has the reason picked from the list, which an RO may read, and never what was typed.

## How it is sent

Considered: (a) this app writes the report and asks the hub to email it; (b) the hub asks this app for the report on a clock of its
own; (c) this app emails by itself. (a): the time, the switch and the test button are all here, and people's addresses never
leave the hub. (b) splits one setting over two apps. (c) the lead decided against.

- The call carries `X-Hub-Key`, the key the two apps share already, and names people by their hub user id, never an address. The
  hub mails only active staff, each their own copy, and answers for each: accepted, no address, or failed.
- Each email has a key (what, date, person). The hub sends a key once, so asking again after a lost answer makes no second copy.
  When the hub cannot tell whether one went, it is not sent again.
- A failure is tried again for an hour; then the settings say so and the relief team is told on Telegram. If this app was down at the
  time, it sends when it is back, until noon.
- Neither app logs an address or the text.

The hub's sender is written, for loan forms, but is only on its staging branch. It goes to the hub's main by itself, without the
loan form feature. **It has never sent a real email.**

## Order of work

1. **Hub:** the sender and the keyed call. Off until the mailbox is set, so it can go live quietly.
2. **This app:** teachers with no lessons; the report; the settings; the test button; ROs by email.
3. **Before switching on:** the lead puts the school Gmail address and its app password in the hub's Railway settings, presses Send me
   a test, looks at the list of people with no address, then switches it on.

Each email also stays in the school Gmail's Sent folder: whoever can open that account can read who was away, and, once ROs are
emailed, why.

## Tests

No reason, typed text or remark in the email, whatever the absence; each kind of absence in or out; the counts against the page's; late
ones listed once; school days, holidays, weekends; a restart, a lost answer and a down hub make no second copy; a person switched off
or no longer SMC gets none; the hub refuses a wrong key and an unknown id; the test reaches only its presser; a teacher with no
lessons in no relief count; a timetable changed under one. No real email in any test.

## Not in this round

Emails to anybody outside the staff; a choice of layout; a weekly or monthly report; attachments.
