# Relief page: tabs in groups, a request opens its day, asking to change, the WhatsApp message (2026-12-24)

**Asked for by the committee's lead**, and approved in the chat on 2026-12-24. Built on the Scheduled hours branch.

**Tabs in three groups:** For me (My absences, Ask for relief, Reliefs I'm covering, Scheduled hours) · Daily relief (Today's Relief
Assignments, All Relief Requests, Planned Relief Assignments) · Planning and reports (Relief Planning, Term Relief Report, Weekly
summary). A group with no tab for the person is not shown, and a group alone has no name. The red number on Reliefs I'm covering counts
reliefs from today on, sent out and not acknowledged; it goes once they are.

**A request opens its day:** a click on its row opens Today's Relief Assignments on today, else its next day to come, else its last.
Each date is a button too (more than three fold away). Edit is as it was.

**Asking to change** (`ask_change`, Relief settings) starts OFF, for schools with settings saved before it too. Off: no Request to
change in the app or in new Telegram messages, reminders included; the teacher reads "If you cannot take this relief, contact the relief
team directly.", and an old Telegram button answers with that. Requests already made stay for the team to settle.

**The WhatsApp message** (`whatsapp`, Relief settings, 2000 characters; emptied, the first wording is back) with `{date}` and `{name}`.
Copy WhatsApp message on Today's Relief Assignments copies at one press, then shows the text with the name to change (whoever is signed
in, to begin with), and warns when reliefs are not all sent out, because the message says they are.

**Ways considered:** sending to WhatsApp from the app (needs a paid business account, and cannot post in a group), and the name typed in
Relief settings (it changes each day). Neither was taken.

## Notes from the build

- Remind makes its message by its own way in (`tell.relief_item`), without the settings: it would have sent nothing. It now has them,
  and a test sends a reminder with asking off.
- A settings page open since before does not send the two new settings: the saved ones are kept.
- The older tests are of a school that lets teachers ask; tests of a school that does not were added beside them.
- From the review: Copy reads the day again after copying, so the warning is not from when the page was opened; it also counts reliefs
  whose Telegram message may not have gone; "Copied" shows only while the text is the one copied; "On again" says whom to contact too.
- A Telegram message queued before asking is turned off still has the button; pressing it is refused with the same sentence.
- Checked with made-up staff only (computer and phone width), not on the school's own timetable, nor on a real iPhone.
