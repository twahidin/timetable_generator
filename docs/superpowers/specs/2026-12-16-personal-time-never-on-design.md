# Personal Time: "Never on" days (short design)

## Why

On 16 Dec 2026 the lead said Personal Time cannot be on Even Fridays, because that is the school's home-based learning
(HBL) day. The setup still has lessons on Even Friday, so nothing keeps the step 6 button from choosing it: 9 of the 98
hours fell there. The files were corrected by hand that day. The button must keep off such days by itself.

## Goals

- The committee ticks the days Personal Time must never fall on. The button never chooses them.
- Hours already saved on a ticked day are found and can be moved with one press.
- The ticks stay when a setup workbook is uploaded.

Not goals: a general "HBL day" mark for other parts of the app (relief, teacher-only periods, the published
timetable); any change to the workbook or to the skill.

Would make this a failure: an hour on a ticked day after "Save these hours"; ticks lost without a word.

## Approaches

1. **Tick boxes on the Personal Time card, kept with the setup on the site (chosen).** Small, sits where the hours
   are chosen, uses the setup's existing "any other top-level key" change, so History, Put back and other open tabs
   work as they do now.
2. A mark on step 2's day structure ("HBL day") that the button reads. Reads well, but it is a new workbook column and
   a new skill version, and nothing else would use it today.
3. No choice in the app; corrected files by hand each time. Already done once; "Everyone afresh" undoes it.

## The design

**On the page (step 6, Teachers tab, the Personal Time card).** A line "Never on:" with one tick box for each day of
the timetable ("Odd Mon" … "Even Fri"; "Mon" … "Fri" for a one-week school). The same boxes are in the panel that
opens on Give / Choose again. Ticking a box in the panel chooses the hours again at once, so the counts shown are for
the ticks as they stand. The card names the ticked days when the panel is closed: "Never on Even Fri".

**The rule (`personal.py`).** A ticked day is not a possible day for anyone. Everything else is as now: the same
weekday and time in every week when the teacher has such an hour, else one hour per week. So with Even Fri ticked, a
teacher gets Friday only in the Odd week, and only when they have no hour that is the same in both weeks.

**Hours already on a ticked day.** They count as hours that "fall on something", with the reason "a day Personal Time
is not given". The card counts them with the others, and "Only the teachers whose hour now falls on a lesson" moves
them. That choice is renamed "Only the teachers whose hour must move".

**Where it is kept.** The setup's top-level key `personal_off`: a list of day names as the timetable writes them.
Saved with the hours in the same one History line; the sentence ends "; never on Even Fri" when the ticks changed.
Ticks changed with no hour to move are saved by the same button, which then reads "Save". A day name the timetable no
longer has is ignored and dropped at the next save.

**Upload and download.** The workbook does not hold the ticks. When a workbook is opened on the site, the page keeps
the ticks the setup had. A downloaded workbook has none; the skill does not choose Personal Time, so it needs none.

**Every day ticked, or no hour left for a teacher.** The teacher is named in the panel as having no possible hour, as
now.

## My calls (not asked)

- Only Personal Time reads the ticks. Staff meetings and other teacher-only periods are placed by hand and are not
  checked against them.
- Remove all leaves the ticks as they are.
- Heads see nothing of it: the whole Personal Time card and its routes are for the committee only.
- No new skill version; `ttgen/` is not touched.

## Left to the builder

The exact layout of the boxes; test names; how the page carries the key across a workbook upload.
