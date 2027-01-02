# Show main timetable: staff can hide the special lessons on their own view

**Why:** some teachers want to see their usual week while a special timetable is laid on it. Approved by the lead 2027-01-02 ("Build it").

**What they see.** On /timetable and /timetable/mine, in a week with a special timetable laid on it, the first "Special timetable: ..." line has a
**Show main timetable** button. It opens the same view, week and picked date without the special lessons, under the line "Main timetable only.
Special lessons are hidden: <names>." with **Show special timetable** to go back.

**Rules**
- Staff only: never the shared student code, nor a student's own page (/me).
- Only what is shown changes, and the PDFs, dates, own periods and reliefs asked for from that page. Relief, Telegram, students and other people follow the special timetable.
- Not remembered: it is in the page's address (`main=1`), so opening the timetable again shows the special timetable. A teacher cannot forget it off and miss a lesson.
- One-day room changes stay: they are not part of a special timetable.
- `main=1` in a week with no special timetable does nothing, and is not carried on.

**Approaches.** (1) In the address: chosen. (2) Kept for each teacher: saves a click, but a special lesson can be missed. (3) Hidden by the page's
script: the page would have to hold both weeks, and the PDFs would not follow.

**Limit:** Who's free, while hidden, counts people by the main timetable. The line above the page says special lessons are hidden.

**Also:** a date picked on the hidden page names the special timetables hidden on it. A printout keeps the "Main timetable only" line. A relief on
a special lesson shows in the relief teacher's own box, but not on the absent teacher's hidden page, where that lesson is not drawn.

# Options and Withdraw on the planner

Asked by the lead 2027-01-02: "Change the more to options and add a withdraw under the options cause it is not obvious and put a pop out dialogue
before removing". On /specials/<id> **More** is now **Options**, with **Withdraw...** last in it while the special timetable is on the timetable.
A pop-up says what happens (off at once, past dates too; relief from today on cancelled; not deleted) with **Keep it** and **Withdraw**. Nothing is
sent before the answer. Who may is as before: the Events committee, signed in with a password, Google or the hub. Anyone else who can change it sees
the button greyed with the reason. The class by class page keeps its own Withdraw.
