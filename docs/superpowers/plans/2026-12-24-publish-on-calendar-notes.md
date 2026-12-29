# Publish on the School calendar: notes

Built 2026-12-24 on branch `publish-by-term` from main d28c553. Design and plan beside this file. The bigger design (a timetable for each term) is set aside.

**What changed**
- Relief settings, School calendar, starts with Published timetable: what is published, the terms it covers, a warning when no term follows. The committee
  also gets Publish the step 8 draft, and Downloads and codes. The relief team sees only what is published.
- Step 9 is gone. Step 8 ends with Publish on the School calendar, and holds Printouts. Old links and a browser left on step 9 lead on.
- The terms table fits its place, and is a list of boxes on a phone.
- The terms do not choose between timetables: one is published at a time and replaces the last one at once, on every date.

**Rulings**
- Publishing waits while something typed on Relief settings is not saved, and the settings cannot be typed in while a publish runs.
- When Publish is pressed the draft and the new names are read again. If they are not what was shown, nothing is published and the new list is shown.
- After any refusal the list is read again.
- The server answers 401 to someone without the right, so the page takes 401 and 403 as "not the committee" and never sends them to sign in.
- Links to the School calendar in the committee page's sentences go the button's way: what is not saved yet is sent first. A practice copy sends nothing.
- The time is written as elsewhere in the app ("24 Dec 2026, 10:15").

**Checked**
- Every test file and the full smoke check, on the last code.
- A person whose only right is the timetable tick can open and save Relief settings and publish (asked of the server, not clicked).
- In a browser with the made-up sample school: nothing published, first publish, two terms, a holiday typed with Publish open, a critical mistake and its link to step 8,
  a renamed teacher (shared code refused, admin's choice), a second publish, the relief team's view, a draft changed while the question was open, step 8's
  button and link, Back, History. Widths 1440, 1024 and 375.

**Known limits**
- Leaving step 8 by a top tab does not send a change made in the last half second. It is kept in the browser and sent when the page is next opened.
- If the connection drops during the minute of publishing, the page says it could not reach the server though the publish may have gone through. Reload to see.
- Something typed in Relief settings while a Save is on its way is replaced by the reply, as before.
- Not tried: a real phone, a browser that keeps the whole page for the Back button (tests only), the real timetable.

**Added after the lead read the report (24 Dec 2026)**
- The lead confirmed step 9 goes, and asked for every file to be there to download, with an offline web page of the class and teacher timetables.
  Each publish already made that page and `/files/html` served it, but no page ever linked to it. Downloads and codes now has the link, and says that the
  Excel file, the web page and the database also hold the student list and teachers' loads.
- Step 8 is called "Edit and Publish", as the lead asked. The publishing itself stays on the School calendar. New history lines carry the new name;
  lines already written keep "Upload and edit", and the history page's Where list offers both.
- Checked in a browser: the saved page opened with only its own file to load, and all eight downloads answered.

**Publish on step 8 too, and Singapore's dates (24 Dec 2026)**
- The lead asked for both ways. Step 8's **Publish here** opens the same panel under the board. It follows the board while it is open. What is published now
  and the terms it covers stand just before Publish, as the lead asked.
- The page sends the stamp of the draft it showed, and the server refuses to publish any other. Before, a lesson moved in the second after Publish could go out unseen.
- The history line still says "School calendar · Publish" whichever page it came from, so one filter finds every publish.
- **Add MOE's 2027 terms** and **Add MOE's 2027 holidays** fill in the School calendar. The dates are typed into `static/sgcalendar.js` from MOE's release of 14 Jul 2026
  and MOM's of 18 Jun 2026, never fetched. Rows already there stay, and what they cover is left out. Odd or Even is the school's to choose. 2028 has to be added by hand.
- A school used for the SEC written examinations ends Term 4 on 29 Oct 2027, not 19 Nov. The page says so and leaves the date to the school.
