# EAS absences: build plan

> Executed inline (superpowers:executing-plans), each task test first, one fresh review at the end.

**Goal:** EAS staff send an absence that needs no relief; their RO is told and can see it.
**Spec:** `docs/superpowers/specs/2026-12-31-eas-absence-form-design.md`
**Shape:** `relief/away.py` (store and rules), `relief/awaytell.py` (messages), `relief/awayweb.py` (routes), `static/relief-away.js`
(form, cards, My staff). Records in `DATA/relief/away/<id>.json`, under `absences._LOCK`.

Record: `dict(id, teacher, dates: [iso], start, end: "HH:MM" or None, reason, reason_text, remarks, reporting_officer, by, at, changed_at,
changes: [{at, by, why, dates, start, end}], cancelled: {at, by, why} or None)`. A long leave is its weekdays.

1. **Store and rules** (`tests/test_relief_away.py`): `new(data, pub, who)`, `change(id, data, who)`, `cancel(id, why, who)`, `view(r, who)`,
   `eas(pub)`, `rename(moves)`. Days, times, overlaps, who may, what is left out. Past days of a leave stay when it is changed.
2. **Rights**: `absence.own` for the Executive role; an Executive who teaches gets `relief`. `/relief`, the menu, `/api/relief/me`
   (`eas`, `away_for`, `ask_for`, `can_staff`). An RO without `relief.plan` may send a teacher's request. Route map and menu tests.
3. **Telegram**: `links.chat_of/reachable(own=True)` for the kinds `away`, `officer`, `cancelled` alone; `use` and `again` link whoever has either
   right; the bot answers an Executive that it only tells. Keys `away:{id}:new:{name}`, `away:{id}:{at}:{name}`, `away:{id}:off:{name}`.
4. **Pages**: Submit absence, My absences, My staff; Ask for relief gains "For" for an RO without `relief.plan`.
5. **All Relief Requests and Clear test requests** take both kinds.

**Review focus:** a leave already begun that is changed; an Executive with an old teacher's requests; an RO changed after the absence; an absence
changed before its first message went; two people changing one at once.
