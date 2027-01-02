# Reliefs on the published timetable: notes

Design: `../specs/2027-01-02-relief-on-timetable-design.md`. Plan: `2027-01-02-relief-on-timetable.md`.

## Decided while building
- **Self-study on a box with more than one teacher** says whose lesson it is: "Self-study for A's lesson, no teacher". The plan had only "Self-study, no teacher".
- **Print** draws the view again without reliefs and then puts them back; the CSS rule is the fallback.
- **The grid's relief line takes two lines**, and a lesson's pop-up says the relief too: in short boxes the name was cut, and a tablet has no hover text.
- **A page that is left** takes its reliefs off, and asks again when the browser brings it back; a tab seen again asks again when the answer is over 5 minutes old.
- **A combined relief whose joined lesson is stopped** by an exam or event is not shown. Only that reason counts, not every reason of `cover.holds`.
- **An absence file that cannot be read** stops the whole answer, and the page says so; the log gives the file's id. Relief settings that cannot be read do the same.
- **"Covered" emails** go only for acknowledgements made after this is first running (`covered_since` in email-reliefs.json), so the first deploy sends nothing old.
- On a picked date, no `reliefs` in the answer means a viewer who is not told them (nothing is said); `null` means they could not be read (the sentence).

## Limits
- A relief teacher who then becomes absent is still shown until the next fill run puts the lesson back to open.
- When a special timetable takes one class out of a shared lesson after the absence was written, the lesson may carry no line. The relief teacher still has the box.
- In a narrow box that shares its row with another, a two-line relief leaves no room for the subject; the pop-up has it. A split lesson with two reliefs gives each one line, which can cut a long name; the pop-up has both in full.
- Each opening of the page reads every absence file of the year. Made-up timetable of a real school's size, 200 absences, 399 reliefs: 0.2 s of processor time. Late in the year it will be more; keeping parsed files by their modified time would fix it.
- Somebody fully signed out whose page asks again sees the server's "Please sign in again."
- Ordinary teachers see other teachers' and rooms' timetables only while "Teachers see the whole timetable" is on. Class timetables and their own always show reliefs.

## Checked
- In a browser with a made-up school: plain, split, one group of a band, combined and self-study; wide and 375 px light; a picked date and the lesson's pop-up; Who's free; the shared student code (no relief, no request, 403 by hand); Back after signing out (the sign-in page).
- In headless Chrome by the builder: 375 px dark, a printed PDF, box sizes.

## Not tried
- The live site and its data, a real phone, a real printer, a real email through the hub.

## Tests
Every test file was run. `test_rooms.py` and `test_relief_telegram.py` missed their own time limits on a very busy computer, and missed them by about as much on main (81413b9).
