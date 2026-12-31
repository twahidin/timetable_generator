# Relief: leaving someone out for some dates, clearing test requests, and who reads the reason

Date: 31 December 2026. Status: **approved by the lead on 31 December 2026** ("Yes, build all three"). What is not in the lead's words is marked **my call**.

## What the lead said

- "Need a way for certain people to be excluded for relief for a certain period of time so that we can exclude them from relief
  ( Under relief settings )"
- "also I need a purge data entry as some of it are test data"
- Asked who can read absence reasons, now any school leader, HOD or SH: "RO and Relief Team".
- Asked whether the head who pressed NTL is told when somebody else assigns the lesson: "No need". Nothing changes.
- Asked whether EAS staff report to someone who is not a school leader, HOD or SH: "Yes they an RO too". For the EAS piece: see the
  note at the top of `2026-12-30-relief-eas-email-and-smc-view-design.md`.

## Part 1: leaving someone out for some dates

As approved on 30 December: Piece 2 of `2026-12-30-relief-eas-email-and-smc-view-design.md`, whole. What has changed since:

- **Relief teacher no longer free** (live since 31 December) must not fire for this reason alone: neither the red line on Planned
  Relief Assignments nor the Telegram message. The approved design keeps a relief already approved; saving lists those that stay.
- The places that ask are `free.free_then`, `combine._why_not`, `cover.still_free`/`stale`/`clash`; all go through one function.

## Part 2: clearing test requests

"Data" is read as **relief requests in this app** (**my call**: exam and event schedules can be deleted already). Today a request
can only be cancelled, and a cancelled one stays in the lists.

**The page.** In Relief settings, **Clear test requests**: every relief request, newest first, with who is away, the dates, how
many lessons, who sent it, when, and its state. Filters: name, dates, cancelled only. Nothing is ticked to start with. The reason
and remarks are not shown.

**Clearing.** Tick, press **Clear the ticked**, read what will go (how many, how many are still to come, whose relief teachers
have been told already), type CLEAR, confirm. The server clears exactly the requests that were shown: one changed since is left,
and said.

**What goes**: the request, its lessons and relief, its work files, and its Telegram messages, waiting and sent, from the app.
Relief counts, the Term Relief Report and the weekly summary are worked out from the requests, so they follow by themselves.

**What stays**: messages already in people's Telegram; the lines in History (they never hold the reason), plus one new line: who
cleared how many. Nobody is messaged about a clearing (**my call**: they are test entries).

**Not offered**: requests that come from an exam or event. They follow its schedule; delete that instead.

**Undo.** Cleared requests are kept aside for 30 days with **Put back**, then deleted for good (**my call**: a real request ticked
by mistake can be saved). A request whose teacher has another over the same lessons by then is refused.

**Who.** The timetable committee and the relief team, those who can save Relief settings now, signed in by name (**my call**).

## Part 3: who reads the reason

The reason of an absence, chosen and typed, is sent only to: the absent teacher, their RO, the relief team, and whoever entered the
request (**my call**: they typed it). The RO is the one on the request, or the one set for the person now.

- Every other school leader, HOD and SH, the department's two heads too, still opens the request, sees who is away, when and which
  lessons, and assigns as now. In place of the reason: "Only their RO and the relief team can see the reason."
- The remarks follow the same rule (**my call**: people write the reason there), in the planned relief download too.
- The server leaves them out; the page does not merely hide them. What an exam or event writes as its reason (the duty) is not
  private and stays.
- Telegram: nothing to change. Only the RO's message has the kind of reason.
- The daily email, not built, goes to all of SMC, so it will carry no reason.

## Approaches

1. A list to tick, with 30 days to put back. **Recommended.** Test and real entries sit side by side, and only a person can tell.
2. Clear everything before a date. Quicker, but takes real requests too.
3. A one-time clearing by hand on the server. No page to build, but no undo, and again each time somebody tests.

## Tests that matter

Out on the first and last day, in the day before and after; a page left open does not wipe the list; an approved relief stays,
goes out and is not flagged; clearing touches no other request; no message is sent; put back restores it whole, files included;
someone without the right is refused; every route that sends a request, asked as each kind of person, for the reason and remarks; a clearing while the AI is picking does not bring the request back.

## Settled while building (31 December 2026)

- What a person types as the why of a cancel, a change or a lesson not needed can hold the reason too, so it is kept from the same people.
- Somebody whose name changes at a publish stays left out (and stays on "Never give relief to").
- The clearing box also names whoever was told of a relief that is off since, and has not been told so yet.
- The note on a leave-out line is sent only to who may save Relief settings.
