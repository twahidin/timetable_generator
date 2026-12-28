# Note under students' timetables: design and plan

**Approved by the lead in chat, 2026-12-28.** Built in one sitting in this branch.

**Goal:** a note at the bottom of students' timetables, so a student who does not take MTL in school knows they have self-study then.

**Wording (exact, filled in from the start):** Students who do not attend MTL lessons in school (including students exempted from MTL, students taking NTIL and MTL-in-lieu) will have self-study periods during the scheduled MTL lessons.

## Design
- Shows under the subject list of every class timetable and every student's own timetable (Build my timetable too): on screen, on a phone, in single PDFs and in the class and student books. Not on teacher or room timetables.
- One box on Admin, Settings: "Note under students' timetables". An empty box means no note. Saved by an admin, with a History line.
- Kept in its own file (`student_note.json`), apart from the setup: a new workbook never wipes it and a change needs no Publish.

## Approaches weighed
Fixed words in the app (every change needs a deploy); a row in the setup workbook (lost by an upload without it, needs publishing again). Picked: its own setting.

## How
- `store.student_note() -> str`, `store.save_student_note(text) -> str` (one paragraph, a typed "Note:" dropped, 600 characters at most, else ValueError).
- The model carries it as `model["student_note"]`: `store.published()` puts it on as it loads (its stamp includes the note's file, so kept pages and laid weeks are made again), `publish`, `remake_files`, the draft's preview and an option's page likewise.
- `ttgen.export`: `class_view` and `student_view` give `note` only when there is one; `draw_page` draws it under the legend; `html_data` gives `note`. No note: pages and PDFs exactly as before. `ttgen` and the skill's copy stay the same.
- The stored files record the note they were made with (`files_note`); `files_stale` is true when it differs, so the books are made again after a change and once after the first deploy.
- `GET`/`POST /api/admin/student-note`, right `admin`.

## Review focus (each has a test in `tests/test_student_note.py`)
1. A note changed while the books are being made: they are made once more.
2. A cleared note stays cleared after a restart and a publish.
3. A long note on a full two-week page does not run over the legend or the footer.
4. Markup typed in the box is shown as text.
5. A week with a special timetable laid on it still has the note.
