# Publish from the School calendar: short design

Asked for by the lead on 24 December 2026. Branch `publish-by-term`, from main d28c553.

## Why

The terms and holidays that say which dates the timetable covers are in Relief settings, and publishing is on step 9. The
lead wants them together: "published timetable should be here instead of step 9 where I can determine the term and dates of
the published timetable and holidays".

## What the lead decided

- Publishing moves from step 9 to the School calendar part of Relief settings.
- The smaller version: one published timetable at a time. Publishing replaces it straight away, for every term.

## What changes

The School calendar part starts with the published timetable, above the terms:

```
School calendar     Published timetable
                    Published 24 Dec 2026, 10.15 am, from CTSS timetable.sqlite
                    Covers: Test Term, 26 Nov to 30 Dec 2026
                    ! No term after 30 Dec 2026. Later dates are not school days until you add one.
                    [Publish the step 8 draft]  [Open the timetable]  [Downloads and codes]

                    Terms       (as now)
                    Holidays    (as now)
```

- **Covers** lists the saved terms that have not ended. The dates are set in the Terms table, as now.
- **The line about the next term** shows when no term starts after the current one ends, from four weeks before that end. It
  also shows when today is in no term and none is coming. *(my call)*
- **Publish the step 8 draft** opens what step 9 shows today, on this page: critical mistakes, warnings, changes made in the
  app, renamed teachers, Preview, and Publish. The same things block publishing. It asks first: "Publish this timetable?
  Teachers and students will see it straight away, in place of what they see now. It covers Test Term." With no draft, it
  links to step 8. A warning's "Show on step 8" opens step 8 at that warning.
- **Downloads and codes** opens the rest of step 9's "Published now" card: open warnings, fixes, files, student code slips,
  access codes and the storage warning. *(my call)*
- **Who:** the three buttons that publish, download or show codes are the timetable committee's only. The relief team sees the
  first lines and Open the timetable, and edits the calendar as now.
- **Unsaved calendar edits** stay as typed when a timetable is published. "Covers" uses saved dates. Publish waits until they
  are saved, and says so. *(my call)*
- **Nothing published yet:** Relief settings refuses to open its form today. It then shows only the Published timetable part, so
  the first timetable can be published there. The calendar appears after that. *(my call)*
- **The Terms table fits** without the sideways scroll seen in the lead's picture. *(my call)*
- **Step 9 leaves the step list.** Step 8 gets a "Publish on the School calendar" button that opens this part of the page. Step
  9's Printouts card moves to step 8. An old link to step 9 leads to the new place. *(my call)*
- Every sentence that says "step 9" is reworded: the app, README, `docs/DEPLOY.md` and the timetable skill. History lines
  already written keep their words, and their link opens the new place.

## What does not change

What a publish does, who may publish, how the calendar is saved, and how relief, exams, sign-in, student changes, renames and
room booking read the timetable. A new term's timetable is published by hand just before the term starts.

## Approaches

1. **Step 9's content on the Relief settings page (chosen).** The drawing of step 9 moves out of `static/app.js` into its own
   file, used by Relief settings. The server's publish routes stay as they are. It is what the lead asked for.
2. **A link from the School calendar to step 9.** Hours less work, but publishing would still be somewhere else.
3. **A timetable for each term, side by side.** Set aside by the lead as not worth the work now.

## How we know it is right

- Every check that stops a publish on step 9 today stops it here, with the same sentence.
- The relief team cannot publish, download or see codes, on the page or by calling the server.
- The first publish works on an empty app.
- Publishing with calendar edits typed but not saved loses none of them.
- No "step 9" is left in the app's own words.
- The Python and page suites pass, and a walk in a browser covers publish, a refused publish, a renamed teacher and phone width.
