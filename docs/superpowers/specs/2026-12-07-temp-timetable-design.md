# A temporary timetable for some dates: design

Asked for by the lead on 6–7 December 2026. Branch `temp-timetable`, from main 77d9469. The map of every place that reads the
published timetable today is in `2026-12-07-temp-timetable-readers.md` next to this file.

## Why

The school has a main timetable for the term. For some stretches of days, such as orientation week (Mon 4 – Fri 8 Jan 2027),
the whole school follows a different timetable of lessons. After that stretch the main timetable comes back.

Today the app keeps only one published timetable. Publishing replaces it whole, and the old one is gone. The only way to run
orientation week is to publish its timetable before 4 January and publish the main one again for 11 January. Anything
planned ahead across that switch reads whichever timetable is live at the time. That covers relief and leave entered in
December for orientation week, and the exams' and events' lists. Someone also has to remember to switch back.

The lead's own words: "I have the base timetable but there is a temp timetable to replace it for the time being", and "under
the published timetable it should have a date right for how long the timetable should last".

## What the lead decided

- **A second timetable of lessons.** This is not a programme of activities like the orientation event. It is a timetable of
  lessons, made through the steps like the main one.
- **Students and teachers both follow it.** On its dates every class, student and teacher is on it.
- **Same periods and times as the main timetable.** Only the lessons in them change, so it starts as a copy of the main
  timetable and is changed on step 8. It does not need a day structure of its own.
- **Approach A: the app keeps both timetables and picks by date** (see Approaches).
- **New lessons too** (7 December 2026). The temporary timetable can have lessons the main timetable's plan does not have,
  such as an orientation session, besides the main timetable's lessons moved, dropped, or with another teacher or room.
- **The rest of the playback was accepted on 7 December 2026** ("Yes write it up"), including the calls marked *(my call)*
  below that were in it.

## Goals

1. **Publish for dates.** On step 9 a timetable can be published as the main timetable, as today, or for some dates only, with
   a name and a first and last date.
2. **Right on every date.** On a date inside a temporary timetable's dates, everything that deals with that date uses the
   temporary timetable. On every other date it uses the main timetable. That covers the main site, students' and teachers'
   pages, relief (its pages, its automatic pick, its reports, the outbox and the Telegram bot), exams and events (the lessons
   that stop, backups, duties, printouts), and Who's free. This holds whenever the question is asked, including weeks ahead.
3. **The main timetable comes back by itself** after the last date. Nobody publishes anything to switch back.
4. **People changes reach both.** A student change (a group moved, students added or removed) and a teacher rename reach
   every published timetable that has not ended.
5. **The calendar gap is visible.** Publish warns when dates are not inside a term in the school calendar.
6. **New lessons on a temporary timetable.** Step 8 can add a lesson that step 5 does not have, to a temporary timetable
   only, and everything treats it as a lesson.

## Non-goals

- A temporary timetable with a different day structure (other periods or times). The lead's case keeps the periods.
- A temporary timetable for only some levels or classes. The lead said everyone follows it.
- A main timetable that starts on a later date, so Semester 2 is published ahead and takes over on its first day. The same
  machinery could carry it later, but it is not asked for now.
- Moving the school calendar out of Relief settings. It stays there; this work only adds the warning.
- Making the orientation Programme tab say why a date is not a school day. It was offered earlier and is not part of this.

## Anti-goals (failures even if it works)

- **With no temporary timetable published, anything changes.** Every page, answer, file, relief pick, exam list and Telegram
  message must be exactly what main 77d9469 gives. This is the most important test.
- **A date outside a temporary timetable's dates reads it,** or a date inside reads the main one. That includes relief for
  next week asked during the temporary week.
- **Publishing, replacing or taking off a temporary timetable changes or loses the main one.**
- **A reader sees a half-published timetable.** The app's swap-in-whole rule holds for temporary timetables too.
- **Anything about a day before today changes** because a temporary timetable ended, was taken off, was replaced, or was
  published late. Days already gone keep the timetable they had.
- **Shaping a temporary timetable on step 8 quietly changes the main timetable's plan** (the setup).
- **The live data moves** in a way that an older app (a rolled-back deploy) cannot read. The main timetable stays where it
  is on disk.

## Constraints

- **Timing:** it must be live on ct-timetable before Mon 4 Jan 2027, with time for the lead's "Deploy Latest Commit", a check
  by hash, and the lead publishing the orientation timetable.
- **Stack:** Flask with plain JS pages, as now. Tests: the Python suites and the node page tests (`tests/*.test.js`, which cut
  functions out of the page scripts by name). Made-up names only in tests and docs, and only "CTSS" in the public repo.
- **The school's date** is the Singapore date (`relief.lessons.today()`), never the server's UTC date.
- **Speed:** relief and exams loop over many dates. Picking the timetable for a date must cost next to nothing, and each
  timetable is loaded once and cached as `store.published()` is today.
- **One publish at a time,** as now (`store._publishing`, `app._PUBLISHING`).

## Approaches

- **A. Keep both and pick by date (chosen).** The main timetable and any temporary ones are kept side by side. Every reader
  that deals with a date asks which timetable is in use on that date. It is the right answer to "plan ahead", and it is the
  biggest build. The map counts 102 reading places: 51 are about the main timetable only, 10 about today, 12 about one date,
  17 loop over dates, and 12 must act on every timetable.
- **B. Swap them over on the dates (rejected).** One live timetable: the app sets the main one aside on the first date and
  brings it back after the last. It is much smaller, but anything planned ahead across the swap reads the wrong timetable.
  That is exactly the relief and leave entered in December for orientation week.
- **Show the week as an event on top of the main timetable (ruled out).** This is how the orientation programme works.
  Relief would not treat the temporary week's lessons as lessons that need cover.

## The design

### Words

- **The main timetable:** the one published "as the main timetable". There is always at most one.
- **A temporary timetable:** published "for some dates only", with a name such as "Orientation week" and a first and last
  date. There may be several, but their dates never overlap.
- **In use on a date:** the temporary timetable whose dates hold that date, otherwise the main one.
- **Ended:** a temporary timetable whose last date is before today.

### Making it (step 8)

The lead starts from the main timetable on step 8, changes the lessons, and publishes it for dates. Step 8 holds one draft at
a time. *(my call)* So every publish, main or temporary, keeps a saved version of step 8 under the timetable's name (for
example "Orientation week, published 18 Dec 2026"). The other timetable can then be opened on step 8 again later. These saved
versions are not removed by the automatic trim of ten. Saved versions already exist (`versions.py`). The kind and the
trimming rule are the builder's.

The main timetable published before this change has no saved version. Step 8 can still start from it, for example from the
published timetable database, which step 8's upload already reads.

*(my call, from the reviewer's check)* **Step 8 knows when its draft is for a temporary timetable.**
- That is set when the lead starts a temporary timetable from the main one, or opens a temporary timetable's saved version.
- It shows at the top of step 8: "This draft is for a temporary timetable: Orientation week".
- On such a draft, step 8 offers no change to the setup ("Update step 5" and the like). Its differences from step 5 are
  expected, so they show as information, never as something to settle.
- Step 9 then starts on "For some dates only", with its name.

The setup is shared by every timetable, and a temporary week must never rewrite the main timetable's plan. (Today, deleting
a lesson on step 8 brings a warning whose fix deletes it from step 5, too: `ttgen/verify.py`, the `dep:…:missing`
warnings.)

### New lessons (step 8, temporary drafts only)

Today step 8 can add only a lesson that step 5 has (`fixes.py`, kind `add`: "Step 5 has no lesson for …"). On a draft for a
temporary timetable, step 8 also offers **Add a new lesson** *(the details are my call)*:

```
Add a new lesson
  Name      [Orientation              ]   (any words, or pick a subject)
  Classes   [1A] [1B] [1C] …   or  [All of Sec 1]  [Whole school]
  Teachers  [pick a teacher ▾] [+ another] (from the staff list; none is allowed)
  Room      [Hall ▾]                      (from the room list; none is allowed)
  When      [Mon ▾] period [1 ▾] for [2 ▾] periods
```

- It is a step 8 change like the others (a new kind of fix), kept with the draft and its saved versions. It is never written
  into the setup.
- **Whole classes only:** one class or several together. Part of a class (a teaching group) is not offered.
- **Checks as for any lesson:** the same clashes for a class, teacher or room, and inside the day.
- Once added, it can be moved, swapped, deleted and re-teachered or re-roomed like any lesson.
- **Everywhere afterwards it is a lesson:**
  - the main site, students' and teachers' pages and the PDFs show it under its name;
  - relief covers it when its teacher is away, as for any lesson with that many teachers;
  - exams and events stop it as any lesson.
- The "on the timetable but not on step 5" warning it brings is shown as information on a temporary draft, like the other
  differences.
- Not offered on a draft for the main timetable: step 5 stays the main timetable's plan.
- A name that is not a subject in the setup must work everywhere a subject name is used (short names, colours, the files to
  download, relief's words). That is the builder's to make work.

### Publishing it (step 9)

Step 9 gains a choice before the Publish button:

```
Publish
( ) As the main timetable
(•) For some dates only:  name [Orientation week]  from [Mon 4 Jan 2027]  to [Fri 8 Jan 2027]
```

- The same checks as today: critical mistakes refuse, warnings are shown, and renamed teachers need their choice.
- **Refused, with the reason in words:**
  - the first date is after the last;
  - the last date is before today;
  - there is no main timetable published yet *(my call)*;
  - the dates overlap another temporary timetable that is not being replaced.
- **Replacing** *(my call)*: publishing for dates with the same name as a temporary timetable that has not ended replaces it.
  The dates may change, and the confirm box says so: "This replaces Orientation week (Mon 4 – Fri 8 Jan)." That is how a
  mistake in the temporary timetable is fixed, even in the middle of its week.
- **Days before today never change** *(my call, from the reviewer's check)*:
  - a first date before today is moved to today, and the confirm box says "Days before today keep the timetable they had.";
  - replacing during its dates ends the old version at the end of yesterday, and the new version runs from today to its
    last date under the same name;
  - so the store may hold more than one version of one name. Step 9 shows the name once, with its current dates.
- **Same days and period times** *(my call, from the reviewer's check; it follows from the lead's "same periods")*:
  - every timetable that has not ended has the same days and period times;
  - a publish that would break this is refused, naming the other timetable: "Orientation week (Mon 4 – Fri 8 Jan) was made
    with other period times. Take it off first, or publish it again with these periods.";
  - that includes publishing the main timetable with a changed day structure while a temporary one has not ended. The lead
    then takes the temporary one off and publishes the main one. After that, they open the temporary one's saved version on
    step 8, fix what the new periods break, and publish it again;
  - ended timetables are not checked, because they are frozen.
- **Warning, not refusal:** any weekday in its dates that is not inside a term in the school calendar is named: "Mon 4 – Fri 8
  Jan 2027 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days."
  For the main timetable, a warning shows when the calendar has no term that ends on or after today. Weekends are never
  named.
- Publishing the main timetable again leaves the temporary ones in place. Its confirm box lists them with their dates.
- **What publishing a temporary timetable does afterwards** is what a publish does today:
  - renamed teachers' accounts and Telegram links follow;
  - relief sync runs;
  - approved exams and events on any of its dates get the "published again" mark they get today.

Step 9 lists what is published:

```
Published
  Main timetable · published 30 Nov 2026
  Orientation week · Mon 4 – Fri 8 Jan 2027 · published 18 Dec 2026   [Open on step 8] [Take it off]
  ▸ Ended (1)
```

**Take it off** *(my call, refined from the playback)*:
- before its first date, it removes the temporary timetable;
- during its dates, it ends it at the end of yesterday, so today and later use the main timetable;
- each case has a confirm box naming the effect, and a History line ("Orientation week: taken off").
- There is no Put back; to bring it back, publish it again from its saved version.
- An ended temporary timetable is **kept**, not deleted, so that relief's reports and anything else about past days stay
  right. It is shown only under "Ended" on step 9. The playback said it "goes away by itself"; it stops showing everywhere
  else, but the app keeps it.

### On the main site

```
  Orientation week timetable · Mon 4 – Fri 8 Jan · [See it]
  ┌ the timetable in use today ┐
```

- `/timetable`, a student's `/me`, a teacher's own timetable, the PDFs and Who's free show the timetable in use **today**.
- Each temporary timetable that has not ended gets a line at the top with its name, its dates and **See it**. See it shows that
  timetable on the same page, with a line naming it and a way back. During a temporary week the line instead reads "Main
  timetable back on Mon 11 Jan · [See it]".
- **Picking a date** (the page's date box, `/api/day`) shows the lessons of the timetable in use on that date, with its name
  when that is not the one on the page. Today a page drawn from an older publish gets a 409 and is asked to reload. That rule
  keeps working, judged against the timetable of that date.
- The PDFs a page offers follow the timetable the page shows.
- **Downloads:** each timetable has its own files (Excel, PDFs, class books, the timetable database). The committee and the
  main site offer the temporary ones next to the main ones, named after the timetable.

### Relief, the Telegram bot, exams and events

- Every reader that deals with a date uses the timetable in use on that date. Readers that loop over dates (a request's
  days, a week's teaching periods, an exam's days, the outbox, reports) pick per date. The map lists them (ON-DATE and
  EACH-DATE).
- **Relief already entered** for a date whose timetable changed gets relief's existing "changed" mark, because its stored
  lesson is no longer there. This happens when a temporary timetable is published, replaced or taken off. Nothing new is
  needed beyond reading the right timetable.
- **Exams and events:** an approved exam or event whose dates fall in a temporary timetable's dates reads that timetable on
  those dates. That covers lessons that stop, backups, duties, Who takes it and printouts. The "published again" mark
  compares each date against the timetable in use on it.
- **Teaching periods per week** (relief's fairness counts) are counted per date from the timetable in use on that date.

### People

- **Students:**
  - a student change follows onto every timetable that has not ended, under the same lock and with the same History line;
  - ended timetables are frozen;
  - student codes and sign-in read the main timetable, because the students are the same;
  - a student whose group has no lessons on a temporary timetable still follows onto it (that group simply has no lessons
    that week). Only the main timetable keeps today's refusal "group X is not on the published timetable".
- **Teachers:**
  - a teacher rename made at a publish reaches every timetable that has not ended;
  - the check for renamed teachers compares against the names on all of them;
  - accounts and Telegram links follow once, as today.
- **Admin, accounts, staff resets, codes and slips** read the main timetable.

### Left to the builder

- Where temporary timetables live on disk. The main folder stays at `DATA/published/` and keeps its layout.
- The store's new functions (for example, all timetables, and the one in use on a date) and the cache per timetable.
- How each reader is changed, including the pass-through functions that receive `pub` from far up.
- How `/api/day`'s check and the main site's See it are built.
- The saved-version kind and its trimming, and the exact wording of lines not quoted here.
- Whether step 8's "compare with the published timetable" offers each timetable or only the main one. The main only is
  enough.

## Review focus (most likely to bite)

1. **Relief for a date in the temporary week, asked before it.** The automatic pick, the Telegram bot and the outbox must
   all use the temporary timetable.
2. **A week that straddles the edge,** for example Fri 8 and Mon 11 Jan. Teaching-period counts and a relief request running
   across both days pick per day.
3. **Take it off during the week:** yesterday keeps the temporary timetable and today uses the main one, with relief's
   "changed" marks on the right requests.
4. **A student moved into a group with no lessons in the temporary timetable** still follows onto it.
5. **No temporary timetable** gives exactly what main 77d9469 gives everywhere. This needs a snapshot test, as the
   event-programme build had.
6. **A new lesson whose teacher is away.** Relief asks for cover, the Telegram message names it, and a student's page shows
   it under its name.

## Checks before handing over

- Every suite, plus `--full` for test_typed, test_helper, test_fixes and smoke.
- A scratch server with a made-up school and made-up 2027 Term 1: publish a main and a temporary timetable, then go through
  the main site, a student, a teacher, relief for a date in the temporary week asked from December, the Telegram flows that
  can be driven, and an approved event on those dates.
- The school's newest timetable database, as a scratch copy with counts only: answers with no temporary timetable equal
  main's. Then a made-up temporary week copied from the main with a few lessons changed, giving counts of lessons per date
  read and timings.
