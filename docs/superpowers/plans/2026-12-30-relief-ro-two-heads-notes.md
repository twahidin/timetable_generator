# Relief, who submits and who assigns: notes from building it

Plans: `2026-12-30-relief-ro-two-heads-a-rights.md` and `…-b-reminders.md`. Built on 30 December 2026 in one session, with one independent
review of the whole at the end, which found nothing critical.

## Decided on the way (besides the plans' own rulings)

- The heads may mark a lesson self-study before its day, and take that off again when one of the two marked it; the relief team's mark is the
  relief team's to take off.
- A backup for an exam or event has its own sentence for a head, and is in none of the heads' messages.
- A reporting officer who is not a school leader, HOD or SH is told of absences but cannot submit.
- On Telegram, with nothing published for a moment, a teacher is asked who their officer is, as before.
- NTL is not shown to the absent teacher. Assign after NTL stands and takes it off; NTL after Assign is refused.
- Somebody on the relief team who is also a head opens Planned on Whole school. For a lesson of today, Relief Planning offers a head no
  relief teacher. The empty Relief Planning says why.
- A chosen head who is one no more is listed apart from one no longer on the timetable.
- The 18:00 message has a part "Left to the relief team:" for NTL lessons, and is not sent when none of the lessons needs relief.
- A request sent after 18:00 (or 07:30) is told as new, not in that moment's reminder. New ones go from the earliest send-out time; an MC
  from 06:00, only when a lesson today needs relief, also for a request made longer today.
- Heads with no recorded date of being chosen (a file changed by hand) are told of no new request and no MC. NTL taken off is not "new".
- A Relief settings page open since before another save is refused whole, naming who saved, not only its heads: the second person reloads and
  makes their change again.
- Tasks A4 and A5 share a commit, and B1 and B2.
- B1's tests were written together with its code, not before. The code was then broken in 16 ways: 14 were caught, one showed a gap (closed),
  one was not a real change.

## Found by the review, left for later

- The admin page's "No reporting officer" filter misses those whose officer left or is switched off.
- A department renamed on step 4 loses its heads until they are chosen again; Relief settings takes a department name that does not exist.
- Relief Planning goes by step 4's departments, the server by a head's ticked ones: for an absent HOD or SH whose two differ, the page may
  offer a choice that is refused, or hide one that is allowed.
- A head who links Telegram after being chosen is told of each open request at once.
- A request sent in the last minute before midnight for the next day may reach no head; the first days of a term have few or no reminders.
- An 18:00 message held up on its way goes out as it was written at 18:00.
- A head with something open both 3 and 1 school days ahead gets two messages at 07:30.
- NTL stays marked when the relief team's relief falls through later.
- Whoever pressed NTL is not told when the other head then assigns.
- No test covers a renamed head being kept at a publish.
- A head who is nobody's reporting officer no longer sees the Download of the relief sheet, which is on Relief Planning.
- The History says that Relief settings were saved, not that the heads changed.
- Rolling back: the first Relief settings save drops the heads and their times; messages to heads already queued still go.
- "The AI starts picking at" already set at 18:00 or earlier refuses every save until one of the two times is changed.
- The page may offer a head "Relief needed after all" on a lesson that the relief team marked self-study; the server refuses it.

## Looked at and left as it is

- Any school leader, HOD or SH can open any absence and read its reason and remarks, as before this work.
- A head may see who is free for a lesson of today in their own department, which they cannot assign.
- New requests are told on Saturdays and Sundays too, in their hours.
- A head who is away still gets the reminders. One who is on the relief team as well gets both sets of messages.
- The heads of both departments are told of all lessons of a teacher in two.
- Absences keep a teacher's old name after a rename.
- The time that checking a message takes as it is sent was not measured. Working out what is due took 0.02 s for 300 requests.
