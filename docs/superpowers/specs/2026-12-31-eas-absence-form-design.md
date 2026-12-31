# Relief: the absence form for EAS staff

Date: 31 December 2026. Status: **approved by the lead on 31 December 2026** ("Yes, build it").

This is Piece 3 of `2026-12-30-relief-eas-email-and-smc-view-design.md` (approved 30 December), brought up to date with what the lead
decided since and with what the code does today. Where the two differ, this one counts. **My call** marks what the lead has not said.

## What the lead said

- "I need a way for EAS staff to submit their attendance ( ie they are executive so they do not need relief as they are not teacher
  but their RO should be informed of their absence reason )"
- Who reads reasons: "RO and Relief Team". May any RO submit for their people, whatever their own role: "Yes they an RO too".
- The RO is set per person.

## What stops this today

- An Executive cannot open Relief, and cannot link the relief bot: both need the right `relief`, which their role does not give.
  So an RO who is an Executive is never told of anything.
- Submitting for somebody else needs `relief.plan` (school leader, HOD, SH, relief team) before the RO is even looked at.
- An absence with no lesson to cover, or on a day that is not a school day, is refused.

## The form

An Executive opens Relief and sees **My absences** and **Submit absence**; an RO also sees **My staff**.

- Days: up to 20 single days, or a first and last day up to 6 months apart. Today or later, Monday to Friday, school holidays included.
- The whole day, or from and to a clock time.
- The reason, from the teachers' list with "EAS Only - Annual Leave" first; "Other" takes a line.
- Remarks, optional.
- The RO is shown, taken from their account. Only when none is set do they choose one, for this absence (as teachers do now).
- It says: "No relief will be arranged."

It works when no timetable is published. Two absences of one person that overlap are refused. An Executive who teaches on the
published timetable gets the teachers' form, so that their lessons are covered.

## Who may do what

| | Submit | See it | See the reason and remarks | Change or cancel |
|---|---|---|---|---|
| The person | for themselves | yes | yes | yes |
| Their RO | for them | yes, on My staff | yes | what they entered |
| Relief team | for anyone | yes | yes | yes |
| School leaders, HODs, SHs | no, unless their RO | yes, on All Relief Requests | no | no |

- Being someone's RO gives this, not the role. An RO who is not a school leader, HOD or SH may also submit for a teacher they are
  the RO of, with the teachers' form, and see that teacher's requests on My staff. It never lets them assign relief.
- The typed why of a cancel or a change is as private as the reason. The server leaves all of it out, as since 31 December.
- A change or a cancel is possible until the last day is over.

## Who is told

- The RO, at once on Telegram: who, which days, what time, and the reason as chosen from the list ("Other" says only "Other"; never
  what was typed, never the remarks). Again when the dates change or it is cancelled.
- The person, when somebody else submits, changes or cancels it for them.
- An RO not on Telegram: the form says so, so that the person tells them. (Email comes with the daily email piece.)
- **My call:** Executives, and anyone who is an RO, may link the relief bot, for these messages only. They get none of its relief
  buttons, and `/relief` stays closed to them.

## Where it shows

On My absences, My staff and All Relief Requests (marked "EAS" and "No relief needed"). Not on Today's or Planned Relief Assignments,
and in no relief count, morning message, summary, term report, AI work, or answer of the hub's assistant.

**Clear test requests** (Relief settings) lists them too, with the same 30 days to put back (**my call**).

## How it is kept

(a) **A store of its own** under `DATA/relief`, with its own module. The choice of 30 December, and it stands: more than fifty places
read the relief requests, and one that forgot to skip an EAS absence would be a wrong count or a wrong message.
(b) A relief request with no lessons: gets the rest for free, at that price. Not chosen.

What (a) has to be given again, each with a test: who reads the reason (one rule, `heads.Who.may_read`, asked for both kinds); a
name that changes at a publish; clearing and putting back; the RO last named, offered on People; the history line (never the reason).
A person made a teacher later keeps their earlier EAS absences.

## Not in this round

- **My call:** teachers, HODs and school leaders who have no lessons in the time chosen. It changes the live teachers' form and
  the bot's `/relief`, and matters only for the daily email, so it goes with that piece.
- Email; leave approval and balances; medical certificates; submitting on Telegram.

## Before it can be used

Each EAS person needs, from an admin: an account here with the role Executive, linked to the hub, and an RO. The hub's Timetable Relief
link already shows to all staff.

## Tests

Each row of the table above asked of the server as each kind of person; the reason in no list, message or history line it should not be in;
an Executive refused every other relief page and button; an Executive RO linked and told; holidays, a long leave, clock times that run
backwards, overlaps; nothing published; no EAS absence in any relief count or AI request; clear and put back; a changed name.
