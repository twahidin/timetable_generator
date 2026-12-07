# Readers of the published timetable (non-test Python, origin/main 77d9469)

Format: file:line | serves | date in hand? | suggested read | note
Only store.py reads the folder (PUB = DATA/published: meta.json, model.pkl, files). Everyone else goes through store.published()
(a cached dict(meta, model, codes, views), one slot keyed on meta.json mtime), plus app.py:1876/1879 and compare.py:80 which read PUB directly.
ttgen/*, accounts/*, plan/*, helper.py, ask.py, putback.py, history.py, versions.py, draft.py do NOT read it (they get `pub` passed in, or never see it).

## store.py (the only reader of the folder)
store.py:285 | published(): loads meta.json+model.pkl, builds codes, caches views | none | (the function to change) | cache has ONE slot; "views" dict is keyed (view, role, home) with no date
store.py:298 | published_note(key,value): writes one key into meta.json (used for "renamed" lines after a publish) | none | MAIN (the one just published) | writer
store.py:309-342 | publish(): writes PUB.new then swaps folders (writer) | none | n/a | must write the main or a temporary folder
store.py:356 | swap_model(): replaces model.pkl + meta keys (student updates) | none | ALL | writer, held under _publishing
store.py:378 | remake_files(): rebuilds the downloads (excel, zip, html, db, books) inside PUB, rewrites meta.json | none | ALL | writer
store.py:374,420 | files_stale(meta), codes_csv(model): pure helpers on a meta/model passed in | none | n/a

## app.py
app.py:77 | _check(): every signed-in request: is this person still on the timetable's staff | none | MAIN | roster of staff
app.py:244 | school_name() for page titles | none | MAIN |
app.py:331 | _note_signin: staff name exists | none | MAIN |
app.py:363 | _sign_in_with_code (POST /student, /staff...): shared code -> pub["codes"] student id; staff codes | none | MAIN | HARD SPOT: student code login
app.py:609 | _bar_items: show Exams link? (rights via people.find) | none | MAIN |
app.py:628 | _bar_waiting: count of exams/events waiting, compares each schedule to published_at | a range of dates (every schedule's own dates) | EACH-DATE | published_at stamp is per timetable
app.py:1424 | _compare_sources: offer "Published" as a compare source | none | MAIN | maybe one source per timetable
app.py:1518 | POST /api/draft/publish: after publish, apply renames | none | MAIN (the one just published) | HARD: renames apply to which timetable(s)
app.py:1520 | store.published_note("renamed") | none | MAIN (just published) |
app.py:1580 | pub_info(): committee page "what is published" (/api/status) | none | MAIN | needs a list of all timetables with ranges
app.py:1618 | GET /api/codes.csv | none | MAIN | student ids same across timetables
app.py:1627 | GET /api/code-slips.pdf | none | MAIN |
app.py:1645 | _codes_page (GET /student-codes) | none | MAIN |
app.py:1671 | POST /student-codes (one student's code) | none | MAIN |
app.py:1704 | _reset_page (staff-reset list) | none | MAIN |
app.py:1726 | POST /staff-reset | none | MAIN |
app.py:1769 | _my_teacher: is the signed-in teacher in pub["model"]["teacher_ix"] (staff page "My timetable") | none | TODAY | must match the timetable the page is drawn from
app.py:1776 | GET /timetable: whole page, one cached HTML per (role,home); browser JS then asks /api/day for a date | none (page); date comes later from JS | TODAY | HARD: cached views
app.py:1818 | GET /me: a student's personal page | none | TODAY |
app.py:1826 | _pdf(): bytes of a PDF from pub["model"] | none | TODAY | caller views (pdf_me, pdf_custom, pdf_one)
app.py:1832 | GET /pdf/me | none | TODAY |
app.py:1841 | GET /pdf/custom (a class selection) | none | TODAY |
app.py:1853 | GET /pdf/<kind>/<key> (class/teacher/room) | none | TODAY | if page shows a temp timetable, PDF should follow it (needs a date param)
app.py:1870 | GET /files/<what>[/<kind>]: reads meta["files"] | none | MAIN | HARD: downloads
app.py:1876 | send_file(PUB/books/...) | none | MAIN | direct folder read
app.py:1879 | send_file(PUB/excel|zip|html|db) | none | MAIN | direct folder read
app.py:1902 | move_relief_lists: people.migrate | none | MAIN |
app.py:1932 | GET relief_me | none | MAIN |
app.py:1940 | GET /relief/settings page rights | none | MAIN |
app.py:1960 | GET /api/relief/settings | none | MAIN | settings use pub for names, weeks
app.py:1971 | PUT /api/relief/settings | none | MAIN |
app.py:1992 | GET /api/relief/codes.csv | none | MAIN |
app.py:2001 | GET /api/relief/code-slips.pdf | none | MAIN |
app.py:2321 | _ways(): counts of students/staff for admin | none | MAIN |
app.py:2476 | _put_back_account: Put back of an admin change | none | MAIN | accounts only
app.py:2562 | GET /api/admin/people | none | MAIN |
app.py:2582 | POST /api/admin/person | none | MAIN |
app.py:2623 | POST /api/admin/remove (and 2635 again under lock) | none | MAIN |
app.py:2635 | admin_remove recheck | none | MAIN |
app.py:2672 | _rename_pairs: old names on the published timetable vs setup | none | ALL | teacher renames must cover every timetable
app.py:2767 | POST /api/admin/bulk | none | MAIN |
app.py:2785 | POST /api/admin/reset | none | MAIN |
app.py:2859 | POST /api/admin/staff-slips | none | MAIN |
app.py:2968 | GET /api/admin/students | none | MAIN |
app.py:2974 | _first_page (admin/first, name list) | none | MAIN |
app.py:2994 | POST /admin/first | none | MAIN |
app.py:3031 | _plan_snapshot: exams rights for the AI plan chat thread | none | MAIN |
app.py:3049 | AppEnv.may(): rights check for plan | none | MAIN |
app.py:3058 | AppEnv.pub(): the pub the exams-plan AI works on (cal(), settings(), people()) | a range of dates (exam dates the plan sets) | EACH-DATE | HARD: AI helper
app.py:3173 | _exams_gate(): hands pub to ~40 exam routes (make, review, seating, invigilate, printouts) | a range of dates (a schedule's start..end) | EACH-DATE | pass-through
app.py:3184 | _event_gate(): same for events/programmes | a range of dates | EACH-DATE | pass-through
app.py:3275 | GET /exams page rights | none | MAIN |
app.py:3292 | GET /api/exams/me | none | MAIN |
app.py:3579 | GET /api/day?date=YYYY-MM-DD&published_at=: the timetable on a date + exams | a date from the request | ON-DATE | stamp check 409 must use the stamp of that date's timetable
app.py:3598 | GET /api/today: school date and which timetable day it is | today | TODAY |
app.py:3607 | GET /api/published/exams: approved exams/events list | a range of dates | EACH-DATE |
app.py:3614 | GET /api/published/exams/<id>/print/<what>.pdf | a range of dates (event's own) | EACH-DATE |
app.py:3630 | GET /api/exams/my-duties | a range of dates | EACH-DATE |
app.py:3642 | GET /api/timetable/my-periods: staff-only periods for the staff page | none | TODAY | page-linked
app.py:3652 | GET /api/me/exams: a student's own exams | a range of dates | EACH-DATE |

## compare.py
compare.py:41 | _published_model: the model of "Published" as a compare source (writes sqlite, re-reads) | none | MAIN | HARD
compare.py:77 | published_counts: critical/warnings of published vs current setup (committee page) | none | MAIN | check against setup
compare.py:80 | reads PUB/meta.json mtime for cache key | none | MAIN | direct folder read; cache keyed (mtime, setup v)

## students.py (student changes)
students.py:81 | swap_model after a student update | none | ALL |
students.py:128 | _files_run background thread: remake files when stale | none | ALL |
students.py:130 | store.remake_files() | none | ALL |
students.py:149 | wrapper remake_files for tests | none | ALL |
students.py:154 | resume_files at start | none | ALL |
students.py:165 | follow(): setup edits followed on students | none | ALL |
students.py:221 | status(): list vs published | none | ALL |
students.py:243 | update_all | none | ALL |
students.py:263 | catch_up after a full publish | none | ALL |
students.py:301 | skeleton(): shape for the student screen | none | MAIN | choices screen uses setup shape

## relief/
relief/fill.py:180 | _run: automatic pick of relief teachers for dates | a range of dates | EACH-DATE |
relief/morning.py:124 | _fresh: is a morning message still valid | today | TODAY |
relief/web.py:143 | _gate: 27 relief routes; hands pub to lessons.on_date, free, hours, school-days | a range of dates / a date from the request | EACH-DATE | pass-through
relief/links.py:256 | _there(name): person for Telegram | none | MAIN |
relief/links.py:301 | reachable(pub): who can be messaged | none | MAIN |
relief/asking.py:96 | Ctx.pub via bot._published(): Telegram "ask for relief" talk | a range of dates (talk's dates) | EACH-DATE | Telegram
relief/asking.py:640 | _send: submit the absence from the talk | a range of dates | EACH-DATE |
relief/absences.py:89 | _pub(pub): fallback inside absence functions | a range of dates | EACH-DATE |
relief/tgweb.py:227 | _admin: who holds relief but is not linked | none | MAIN |
relief/bot.py:346-347 | _published(): every Telegram button press fetches it (raises if none) | see callers | ON-DATE | hub
relief/bot.py:401 | _ack (Acknowledge button) | a date from the request (the lesson's date) | ON-DATE | Telegram
relief/bot.py:414 | _approve | lesson date | ON-DATE |
relief/bot.py:428 | _send_out | lesson date | ON-DATE |
relief/bot.py:450 | _ask_change | lesson date | ON-DATE |
relief/bot.py:459 | _change | lesson date | ON-DATE |
relief/bot.py:471 | _may_cancel: only asserts something is published | none | MAIN |
relief/bot.py:500 | _yes | lesson date | ON-DATE |
relief/tell.py:955 | _sweep: outbox sweep over many dates | a range of dates | EACH-DATE |
relief/tell.py:1137 | _exams(): (pub, cal, links) for all queued messages | a range of dates | EACH-DATE |
relief/tell.py:1167 | _repeat_true (queued repeat check) | a date (ref) | ON-DATE |
relief/tell.py:1301 | _needed_true | a date (ref) | ON-DATE |
relief/tell.py:1311 | _unlinked_true | a date (ref) | ON-DATE |
relief/tell.py:1329 | still_true (gate for every queued message) | a date (ref) | ON-DATE |
relief/report.py:125 | _common(now): the tick for reports/reminders | a range of dates | EACH-DATE |
relief/report.py:393 | _remind(date,...) | a date | ON-DATE |

## exams/
exams/schedules.py:81 | new(): student ids to start an exam/event | start date known | MAIN | ids, not lessons
exams/schedules.py:395 | elsewhere(): busies of other schedules on the published model when model is None | a range of dates | EACH-DATE |

## no reads (checked)
ttgen/*, accounts/*, plan/*, draft.py, history.py, putback.py, versions.py, helper.py, ask.py, fixes.py, typed.py, sync.py, refit*.py, checks.py, access.py: no store.published()/PUB reads.
Strings only: exams/approval.py:14, plan/talk.py:40, exams/published.py:278.

## Pass-through receivers of `pub` (no direct read, but they decide per date)
relief/lessons.py:22 on_date(pub,cal,teacher,date); relief/free.py:51,107 (week_so_far, free_then, _week_dates); relief/hours.py (school/duty_day/_span/starts);
relief/calendar.py:27,44 school_day/school_days(cal, model days, date) (maps a date to a day name of the model's cycle);
relief/pick.py:84; exams/make.py, exams/events.py, exams/review.py, exams/seating.py, exams/invigilate.py, exams/published.py, exams/printouts.py, exams/relief_links.py.

## Totals (102 call sites incl. store writers)
MAIN 51, TODAY 10, ON-DATE 12, EACH-DATE 17, ALL 12

## /timetable
GET /timetable renders ONE cached HTML (ttgen.export.render_html over the whole model, key ("view",role,home) in pub["views"]); no date or week from the browser.
Browser JS (ttgen/timetable_page.html, copied from skill/school-timetable-generator/scripts/ttgen/timetable_page.html): `Show the timetable on a date` input (#onDate, line ~840) -> pickDate(iso) -> GET /api/day?date=&published_at=. Week/day selection (S.pd, S.whole, pickWeek) is client-side over D.days only (weeks as cycle weeks, not dates). /api/today gives today's date and cycle-day on narrow screens. /api/published/exams lists approved exams/events; /api/timetable/my-periods; /api/me/exams.
So yes: it already shows dated items (exams/events) for a chosen date via /api/day, using one published model and a stamp check (409 if the page's published_at differs).
