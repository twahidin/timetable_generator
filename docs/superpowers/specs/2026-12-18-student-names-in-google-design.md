# Student names kept in a Google Sheet, never saved on the site

> **Superseded in part, 2026-12-19.** The names are read from the school's hub, not from a Google Sheet: the hub already
> holds every student's name against the same ID (a student's hub username is their Student ID), and this site already
> shares a key with it. `student_names.py` asks `HUB_API_URL` + `/timetable-app/student-names` with `HUB_API_KEY`; there is
> no service account, no `STUDENT_NAMES_*` variable and no `google-auth`. IDs are matched letter case and spaces aside, as
> a student from the hub is signed in. Everything below about what is saved, the way in, the way out, the one-off clean
> and the checks still holds; read "the sheet" as "the hub". Where this document and the code disagree, the code wins.

Draft for the lead's approval, 2026-12-18. Base: main 097e89e. Worktree `tt-names-in-google`, branch `names-in-google`.

## Why

Privacy. The lead's words: "I don't want names stored on Railway." The real student list (about 1,250 students) arrives in
mid-December and has not been loaded; the site holds made-up test students only. The change must be live before the real
list goes in.

## What the lead decided

- Names still show on the pages ("option 2"): read from a Google Sheet when a page or file is made, never saved on Railway.
- The site reaches the sheet with a read-only Google service account ("robot account") whose key the lead puts in Railway.
  The sheet is in the lead's personal Google account, shared with the robot as Viewer.
- The Student ID is a school-made number, so it may stay on the site.
- The files saved on Railway after a publish (Excel, timetable finder, PDF books, zip, database) hold IDs only.

## Goals

1. No student name is ever written to the site's disk: not in the setup, restore points, drafts, saved versions, options,
   the published timetable, its files to download, history, or any log line.
2. People see names where they see them today on pages and on files made at the moment of asking, as long as the sheet
   can be read. The one exception, the lead's choice: the ready-made files kept after a publish (`/files/...`: Excel,
   timetable finder, PDF books, zip, database) hold IDs only and are sent as they are.
3. With the sheet unreachable or not set up, everything works and shows the Student ID in the name's place.

## Not goals

- Teacher names: unchanged, saved as today.
- Hiding names from signed-in people who see them today. Who sees what does not change.
- The sheet as the home of classes or teaching groups. Those stay on the Students step.
- Writing to the sheet. The robot only reads.
- Railway's own backups of the volume made before this change: the lead's to delete in Railway if any exist.

## What would make this a failure

- A name found in any file under the data folder after any path through the site.
- A student's name reaching the AI in Plan with AI because the site no longer knew it was a name.
- A timetable that cannot be opened because Google is slow.

## What is honest to say about the protection

- Names are in the running site's memory and are sent to the browsers of the people who see them today.
- The key in Railway can read the sheet. Someone who got into Railway's variables could read the names through it. The
  gain is that the stored data, its copies and its downloads hold no name, and taking the key away (or unsharing the sheet)
  cuts the site off at once.

## Approaches

How the site reaches the names (the lead picked the first):

1. **A service account with a key (picked).** The sheet stays private; the robot is a Viewer of that one sheet. About 15
   minutes of setup in Google Cloud.
2. A small script attached to the sheet that answers a caller who knows a secret. No Google Cloud, but slower and one more
   thing to keep.
3. A secret "publish to web" link. Easiest; anyone who gets the link reads every name. Rejected for a privacy job.

How the names are held (my call): the whole sheet is read into memory and read again every few minutes. Asking Google once
per student is too slow and runs into Google's per-minute limit when the school signs in together.

Where the work is done in the code (my call): **take names off on the way in, put them on on the way out, both in the
site's own layer.** `ttgen/` (which the skill's copy must equal, `tests/test_rules.py`) keeps its ability to carry a name,
because the skill runs on the lead's own computer where names are fine. A model built from a setup with no names already
gives each student `name = id` (`ttgen/export.py:127`, `students.record`), which is the "Google is down" look for free.

## The sheet

- One tab. A header row with a column whose header is "Student ID" (or "ID") and one whose header is "Name". Other columns
  are ignored. Cells are read as shown (text), so an ID with leading zeros matches.
- IDs are compared as trimmed text, exactly as typed on the Students step.
- The lead keeps it: a new student is one new row there and one on the Students step.

## Settings (Railway variables, set by the lead)

- `STUDENT_NAMES_SHEET`: the sheet's ID (the long part of its link). Optional `STUDENT_NAMES_TAB`: the tab's name, else the first tab.
- `STUDENT_NAMES_KEY`: the robot's key (the JSON file's text).
- Neither is ever shown, logged or sent to a browser. With either missing, the site runs with IDs only.

## The names source (new module, `student_names.py`)

- `get()` gives `{id: name}` from memory. The first call after a start, and any call when the copy is older than 5 minutes,
  reads the sheet again; a read that fails keeps the last good copy and tries again after a minute. No call ever waits on
  Google longer than a few seconds; a page made meanwhile shows IDs.
- `name(id)` gives the name, or the ID when there is none.
- `status()`: set up or not, when last read, how many names, and counts of: IDs on the site with no name in the sheet,
  IDs twice in the sheet (the first row wins), rows with no ID. Shown on the Admin page (below).
- Nothing in it writes a file. A test's fake reader takes the place of Google; no test calls Google or uses a real key.

## On the way in: names are taken off

- **The Students step.** The list saved is ID, class, level, groups, combination, note. The Student ID is required: a row
  with no ID is refused in words ("Give every student their Student ID: it is how the site finds the name"). The made-up
  IDs like "1A-01" (`fillIds`) and the "ID or name" key (`stuKey`, `students.key`, `app.py` past setups) go: the ID alone is the key.
- **Paste or upload a list.** A Name column is accepted and left out before anything is sent to be saved, with a line
  saying so ("Names were left out: the site reads them from the Google Sheet"). The upload of an .xlsx still passes through
  `/api/read-table`, which stores nothing.
- **The server refuses to save a name whatever the browser sends.** One function takes `name` off every student row of a
  setup and off every student op; it runs in `store` before `setup.json`, a restore point, the op log or history is written.
- **Uploaded workbooks and databases** (import, the draft, saved versions, options, publish). The setup read from them has
  its names taken off, and the copy the site keeps is rewritten without them (the Students sheet's Name cells emptied; a
  database's `students.name` set to the ID and its stored setup rewritten). If a file cannot be rewritten, the upload is
  refused in words; a file with names is never kept.
- **The published timetable.** The model is built from the setup without names, so `model.pkl` (its students and both
  setups inside), `meta.json`, and every file to download hold IDs only. A student's PDF in the zip is `<id>.pdf`.
- **Words that are saved** name a student by ID only: history lines and labels ("Added S1234", "Published timetable
  updated for S1234"), the saved problem text ("e.g. S1234"), the code look-up line ("Looked up the code of S1234 (3A)").
  The problem text is made in `ttgen` and so changes in both copies (the skill's version goes up).
- **Log lines** never carry a name.
- **A student row with no ID.** `ttgen` puts the name in the ID's place for such a row, so taking `name` off is not enough.
  An uploaded workbook or database with any such row is refused in words that give the count ("3 students have no Student
  ID"); nothing of it is kept. (My call: dropping the rows silently would change the clash counts.)
- **Temporary files.** An upload is written to a temporary folder outside the data folder while it is read
  (`_uploaded_timetable`, `/api/export`). That stays (my call): the file lives for one request and is deleted in a
  `finally`, also when the request fails. The sentinel test checks that the temporary folders it used are gone.
- **`/api/export`** keeps nothing and gives the uploader back files made from their own workbook; it is unchanged and may
  carry the names that workbook had (my call).

## On the way out: names are put on

Each of these reads `student_names` at the moment it is made, and stores nothing:

| Where | How |
|---|---|
| The published timetable page (committee and teachers' full view) | The page is kept in memory without names as today; at each request a small `{id: name}` block is put into it. The page's script reads names from that block. |
| A student's own page and PDF (`/me`, `/pdf/me`) | That one student's name. |
| One student's PDF, staff side (`/pdf/students/<id>`) | Made on demand with the name. |
| Code slips and the codes CSV | Made on demand with names; not saved. |
| Student codes look-up (`/student-codes`) | Names joined, sorted by name; by ID when there are none. |
| Admin page student list | Names joined; search by name works in the browser. |
| Students step | A read-only Name column from the sheet, search by name, "no name in the sheet" marked on a row. Not editable: the line under the table says where names are kept. |
| Draft preview, options pages (full view) | As the published page. |
| Exam pages and exam printouts (seat plans, lists, Excel) | Names joined at request. Seat order "by name" needs the names: with none, it is refused in words and the other orders work. What is saved stays IDs. |
| Plan with AI | Its name-hiding list is built from `student_names`. With no names read, Plan with AI does not start and says why. Its "has the list changed" stamp counts the sheet's names too. |
| Setup workbook downloaded from the site | The Students sheet's Name column is there and empty. |

History shows IDs; the History page may show the name beside an ID when it can (builder's choice, on the way out only).

## The Admin page: a "Student names" card

- Not set up: says so, with the steps (below) and "the site shows Student IDs until this is done".
- Set up: "1,246 names read from the Google Sheet at 10:42", the counts from `status()`, any error from Google in plain
  words (not shared with the robot, tab not found, key refused), and a **Read again now** button.
- Admin right only. It never shows the key or the sheet's link.

## The one-off clean

On the first start with this code, before the site answers, every file on the volume that can hold a student's name is
rewritten without it: `setup.json`, `setup_history/`, `runs/*/work.json`, `draft/`, `draft_versions/`, `options/`,
`published/` (the model, the kept uploads, `meta.json`; the files to download are then made again), and `history/`.

- History entries about students made before the change: names are taken out of their stored rows, and their words are
  made again from the ID where the entry has it; where it does not, the words become "A student change (name removed)".
  Put back for those old student entries may no longer work; it says so.
- A student row with no ID in old data (its name sits in the ID's place) is removed, with that ID's entries in the exam
  schedules (`exams/schedules`: papers' lists, access arrangements, made seats); the card gives the count. The live
  site's students are made-up ones with IDs, so the count is expected to be 0.
- A file that cannot be cleaned is left where it is and named on the Student names card for the lead to delete; the site
  still starts.
- A marker file records that the clean ran; it does not run twice. The card says when it ran and how many files it changed.

## Checks the build must pass

- **The sentinel test.** A made-up name that appears nowhere else is pushed through every way in: typed on the step, paste,
  `/api/read-table`, import, a draft upload (workbook and database), a saved version, an option, publish, a student change
  that follows onto the published timetable, the files being made again, a refused op, a put back. Then every file under
  the scratch data folder is opened (inside the pickle, workbooks, zip, PDFs' text, databases, history) and the sentinel
  must be absent. The same test seeds old-format files with the sentinel and runs the one-off clean.
- With the fake reader giving names, each row of the "on the way out" table shows the name; with it failing, each shows the ID.
- Plan with AI refuses to start with no names; a typed student name never reaches the fake model.
- Every existing suite, quick and `--full`; the skill's copy of `ttgen` equal to the site's.
- A browser check on made-up data of the Students step, the published page, a student's own page, the Admin card, an exam seat plan.
- The whole-branch review runs the counts on the school's real setup (counts only).

## Order of building (my call)

1. **Stop saving names**: the way in, the ID-only words, the one-off clean, the sentinel test, and Plan with AI refusing
   to start (the site then knows no names to hide). On its own this is safe to deploy; everyone sees IDs, a student's
   own page included, and exam seating "by name" is refused. The real list may be loaded once this is live.
2. **Read the sheet and show names**: the names source, the way out, the Admin card, Plan with AI starting again when
   names are read.

Each stage is its own pull request. Whether stage 1 is deployed alone or the two together is the lead's choice at deploy
time; the real list must not go in before stage 1 is live.

## Setting up the robot account (for the lead; checked against Google's pages on 2026-12-18)

1. Google Cloud console: Menu > IAM & Admin > Create a Project.
2. APIs & Services > Library > Google Sheets API > Enable (it must be on before the site can read).
3. IAM & Admin > Service Accounts > Create service account: a name, Done. No project role is needed.
4. Click the account's address > Keys > Add key > Create new key > JSON > Create. The file that downloads is the only copy.
5. In the Google Sheet: Share, paste the service account's address, Viewer, untick "Notify people".
6. Format the Student ID column as plain text, so an ID with leading zeros is read as typed.
7. In Railway, add `STUDENT_NAMES_SHEET` and `STUDENT_NAMES_KEY` (the JSON file's text), then Deploy.
8. On the Admin page, the Student names card should say how many names were read.

Sources: developers.google.com/workspace/guides/create-project, /enable-apis, /create-credentials;
developers.google.com/workspace/sheets/api/limits (no cost; 300 reads a minute per project, 60 per user: one read every
5 minutes is far inside it); /sheets/api/scopes (`spreadsheets.readonly`); /reference/rest/v4/spreadsheets.values/get
(`FORMATTED_VALUE`, the default, gives cells as shown).

Not settled by Google's pages: whether a personal account with no organisation is ever stopped from making a key (the
block is described for organisations made after 3 May 2024). If step 4 is refused, the script approach (2 above) is the
fall-back, and the names source is built so only its reader would change.

The Google call: the `google-auth` package with its `requests` extra (new lines in `requirements.txt`), or a hand-signed
request, which needs an RSA library anyway. The builder picks.

## Left to the builder

- The exact rewrite of kept workbooks and databases; the shape of the `{id: name}` block in the page.
- How the Google call is made (the `google-auth` package, or the smallest thing that signs the request), with a short
  timeout and the read-only scope.
- Wording of messages, in the site's plain style.

## My calls (not the lead's words)

Memory copy refreshed every 5 minutes; IDs shown when Google fails; ID-only saved words; names taken off uploads rather
than uploads refused; Plan with AI refusing to start without names; the one-off clean; Student ID required and made-up IDs
removed; the Name column on the Students step read-only; the two build stages; the variable names; "the access code leads
to the ID and the ID to the name", so the sheet needs no code column.
