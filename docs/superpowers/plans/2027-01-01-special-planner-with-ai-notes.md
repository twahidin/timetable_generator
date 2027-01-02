# Plan with AI on the special timetable: notes

- One loop, one talk, two desks: `plan/talk.py` and `plan/ai.py` are the exam planner's; `plan/specialdesk.py` says what the AI may do with one special timetable, and `plan/specialops.py` does it.
- The rights are the special timetable's own (in charge, or the Events committee, signed in by name) and are asked again at every step. The shared committee code has no chat.
- No tool takes or gives a teacher, sends, approves, or changes the dates, the classes or the name. The AI is never told who is free or who is in charge.
- The page saves what was dragged before a message goes; when it cannot, nothing goes. While the AI works the days wait, and they are read again whenever they changed. That ends the page's own Undo; each of the AI's changes has Take it back instead, which leaves alone what was changed by hand since.
- An Excel file in the planner's own layout goes to the reader the page had, without the AI. Any other file, or a pasted programme, becomes numbered lines, one for each box, and the timed lines nothing came from are shown under "Not used".
- A table pasted from Excel keeps its empty places. Joined boxes are lost in such a copy, so the chat says to check the levels.
- Walked with the practice helper and a made-up school, 1280 and 390 wide: a request, a pasted programme, a reload while it works, a clash, a block moved by hand and then Take it back, and accounts with no right to it.
- Not tried: a real AI on a real programme, and the live site.
- The review found five faults, all fixed with a test first: Take it back on more than 14 dates; a move taken back after the activity was dragged left it on both dates; a time such as "9am - 10am" lost its levels; one name of over 120 letters stopped the rest of an answer; a change by hand was not always told to the AI. Days across the top of a table now stay with their boxes as well.
- Left as they are: when the last read of the days fails the page must be reloaded; "A list is being read" shows while a programme is read; a talk lost in a restart is not mentioned after a page reload; New talk pressed while the AI is changing something can leave its last change unseen until the next drag reads the days again. Nothing saved is lost in any of them.
- Quick answers always have their question above them, as in the exam planner: the AI gives the question with the answers, and the app adds it when its own text does not end with one.
