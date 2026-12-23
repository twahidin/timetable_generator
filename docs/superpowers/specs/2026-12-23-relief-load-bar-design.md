# Relief: the periods each free teacher has left (2026-12-23)

**Asked for by the committee's lead:** beside each teacher on the "free then" list, a small bar for how much relief they can
still take, the most first, instead of "week 0", which said little. Approved in the chat on 2026-12-23.

**The figure** (`relief/left.py`): allowance (setup step 4, periods a cycle) − lessons in the cycle − other duties − relief that
books them in the cycle, with exam duties and events as the list always counted them.

- The cycle is an Odd week and the Even week after it: it starts afresh each Odd Monday. A one-week timetable has one week.
- Relief planned for later in the cycle counts. The relief being chosen for does not.
- Lessons are summed as the setup's load is, so the figure agrees with step 4 (two groups at one time count twice there).
- Lessons are the main timetable's whole cycle: a holiday or a special timetable does not give periods back.
- No allowance: "no allowance set", after those with one, lightest week first as before.

**The list:** the groups stay (department and subject first); in each, most left first. Marked teachers ("prefers not", over a
daily limit) stay last. The bar is full at 30 or more. The sum shows on pointing at the bar and in the opened day (for phones).

**The app's own picks** use the same order (`left.order`), and the AI is sent each teacher's periods left. The app's old third
rule ("lightest week first") reads as the new one where a school left it word for word; a rule it wrote itself is untouched.

**Ways considered:** the last 14 days running (never resets, so nobody could check it against the setup), or one list with no
groups (a teacher of another subject would come before the department's own). Neither was taken.

**Who sees it:** those who choose relief teachers (management and the relief team); allowances reach nobody else.
