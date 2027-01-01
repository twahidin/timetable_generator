const assert = require("assert");
const AdminView = require("../static/adminview.js");
let n = 0; const t = (name, f) => { f(); n++; };

/* made-up people, in the shape GET /api/admin/people sends */
const P = (name, group, x, more) => Object.assign({ name, group, depts: [], staff_only: false, off: false, gives: [], strong: false,
  extras: Object.assign({ timetable: false, relief: false, exams: null, events: null, admin: false }, x || {}) }, more || {});
const ALL = P("Lim Wei Jie", "hod", { timetable: true, relief: true, exams: "2026-12-31", events: "2026-12-31", admin: true }, { depts: ["MA"] });
const NONE = P("Chloe Yeo", "teacher", {}, { depts: ["SC"] });
const OFF = P("Marcus Goh", "teacher", {}, { off: true, depts: ["HUM"] });
const OFF_RELIEF = P("Farah Ismail", "teacher", { relief: true }, { off: true, depts: ["EL"] });
const ADDED = P("Nora Pillai", "executive", {}, { staff_only: true });
const EXAMS = P("Siti Aminah", "sh", { exams: "2026-01-05" }, { depts: ["MT"] });
const EVENTS = P("Ravi Nair", "teacher", { events: "2026-01-05" }, { depts: ["EL"] });
const PEOPLE = [ALL, NONE, OFF, OFF_RELIEF, ADDED, EXAMS, EVENTS];
const names = list => list.map(p => p.name);
const F = o => Object.assign({ q: "", role: "", committee: "", dept: "" }, o);

t("committees: all four and Admin, in order, with the exams day written out", () => {
  assert.deepStrictEqual(AdminView.committees(ALL), [
    { key: "timetable", text: "Timetable committee" }, { key: "relief", text: "Relief team" },
    { key: "exams", text: "Exam committee · to 31 Dec 2026" }, { key: "events", text: "Events committee · to 31 Dec 2026" },
    { key: "admin", text: "Admin" }]);
});
t("committees: none gives an empty list", () => {
  assert.deepStrictEqual(AdminView.committees(NONE), []);
  assert.deepStrictEqual(AdminView.committees({ name: "No extras" }), []);
});
t("committees: the Timetable options tick shows after Admin", () => {
  assert.deepStrictEqual(AdminView.committees(P("Ivy Ong", "teacher", { options: true })), [{ key: "options", text: "Timetable options" }]);
  assert.deepStrictEqual(AdminView.committees(P("Ivy Ong", "hod", { timetable: true, admin: true, options: true })).map(c => c.key), ["timetable", "admin", "options"]);
});
t("committees: a passed exams day still shows", () => {
  assert.deepStrictEqual(AdminView.committees(EXAMS), [{ key: "exams", text: "Exam committee · to 5 Jan 2026" }]);
  assert.deepStrictEqual(AdminView.committees(EVENTS), [{ key: "events", text: "Events committee · to 5 Jan 2026" }]);
});

t("shown: no filter shows everyone", () => { assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({}))), names(PEOPLE)); });
t("shown: search ignores capitals and spaces around it", () => {
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ q: "  LIM wei " }))), ["Lim Wei Jie"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ q: "zzz" }))), []);
});
t("shown: category, for the staff who have one", () => {
  const list = [...PEOPLE, Object.assign(P("Omar Lim", "executive", {}, { staff_only: true }), { category: "labs" })];
  assert.deepStrictEqual(names(AdminView.shown(list, F({ category: "labs" }))), ["Omar Lim"]);
  assert.deepStrictEqual(names(AdminView.shown(list, F({ category: "none" }))), ["Nora Pillai"]);
});
t("shown: role and department", () => {
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ role: "teacher" }))), ["Chloe Yeo", "Marcus Goh", "Farah Ismail", "Ravi Nair"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ dept: "MA" }))), ["Lim Wei Jie"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ role: "sh", dept: "MA" }))), []);
});
t("shown: each committee and Admin", () => {
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "timetable" }))), ["Lim Wei Jie"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "relief" }))), ["Lim Wei Jie", "Farah Ismail"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "exams" }))), ["Lim Wei Jie", "Siti Aminah"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "events" }))), ["Lim Wei Jie", "Ravi Nair"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "admin" }))), ["Lim Wei Jie"]);
});
t("shown: switched off people under Switched off, and under No committee only when they have none", () => {
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "off" }))), ["Marcus Goh", "Farah Ismail"]);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "exams" }))).includes("Ravi Nair"), false);
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "none" }))), ["Chloe Yeo", "Marcus Goh", "Nora Pillai"]);
});
t("shown: filters add up", () => {
  assert.deepStrictEqual(names(AdminView.shown(PEOPLE, F({ committee: "off", q: "farah" }))), ["Farah Ismail"]);
});

const ON_TT = "is on the published timetable, so they cannot be removed: they would come straight back. Switch them off instead.";
t("canRemove: a person added by name can be removed", () => {
  assert.deepStrictEqual(AdminView.canRemove(ADDED, "Lim Wei Jie"), { ok: true, why: "" });
});
t("canRemove: a person on the timetable cannot, with the sentence", () => {
  assert.deepStrictEqual(AdminView.canRemove(NONE, "Lim Wei Jie"), { ok: false, why: `Chloe Yeo ${ON_TT}` });
});
t("canRemove: the admin themselves cannot", () => {
  const me = P("Hafiz Osman", "executive", { timetable: true, admin: true }, { staff_only: true });
  assert.deepStrictEqual(AdminView.canRemove(me, "Hafiz Osman"), { ok: false, why: "You cannot remove yourself." });
});
t("canRemove: the admin on the timetable gets the timetable sentence", () => {
  assert.deepStrictEqual(AdminView.canRemove(ALL, "Lim Wei Jie"), { ok: false, why: `Lim Wei Jie ${ON_TT}` });
});

t("noPassword: a strong line and no password account", () => {
  const p = P("Grace Ong", "hod", {}, { gives: [{ text: "Sees the published timetable and the files.", strong: false }, { text: "Setup: no department ticked yet, so nothing to change.", strong: true }] });
  assert.strictEqual(AdminView.noPassword(p), "The lines marked ✱ need a password account. Grace Ong has none yet.");
  assert.strictEqual(AdminView.noPassword(Object.assign({}, p, { strong: true })), "");
});
t("noPassword: no strong line, nothing to say", () => {
  assert.strictEqual(AdminView.noPassword(P("Arjun Menon", "teacher", {}, { gives: [{ text: "Sees the published timetable and the files.", strong: false }] })), "");
  assert.strictEqual(AdminView.noPassword(P("Arjun Menon", "teacher")), "");
  assert.strictEqual(AdminView.noPassword({ name: "No gives" }), "");
});

t("wholeDay: only a whole date from the year 2000 on", () => {
  assert.strictEqual(AdminView.wholeDay("2026-12-31"), true);
  assert.strictEqual(AdminView.wholeDay("2000-01-01"), true);
  assert.strictEqual(AdminView.wholeDay("2028-02-29"), true);
  assert.strictEqual(AdminView.wholeDay("0002-12-31"), false);   /* Chrome's value at the first digit of a typed year */
  assert.strictEqual(AdminView.wholeDay("0202-12-31"), false);
  assert.strictEqual(AdminView.wholeDay("1999-12-31"), false);
  assert.strictEqual(AdminView.wholeDay(""), false);
  assert.strictEqual(AdminView.wholeDay(null), false);
  assert.strictEqual(AdminView.wholeDay("31/12/2026"), false);
  assert.strictEqual(AdminView.wholeDay("2026-02-30"), false);
  assert.strictEqual(AdminView.wholeDay("2026-13-01"), false);
});

/* a ways answer in the shape GET /api/admin/ways sends; times are seconds, at noon UTC so the day is the same in every time zone */
const NOON = Date.UTC(2026, 10, 26, 12) / 1000;
const WAYS = o => Object.assign({ secret_key: true, personal_codes: true, password_accounts: 9, staff_codes: { off: null, waiting: 92 },
  students: 1284, staff: 99, staff_chosen: 7,
  shared: [{ code: "committee", set: true, off: NOON, used_week: 0 }, { code: "head", set: true, off: null, used_week: 1 }, { code: "teacher", set: false, off: null, used_week: 0 }],
  recovery_set: false, recovery_short: false, recovery_warn: null }, o || {});
const brief = rows => rows.map(r => [r.name, r.state, r.cls, r.buttons.map(b => b.text)]);

t("waysRows: student codes, staff codes and username and password come first, then the rows there were", () => {
  assert.deepStrictEqual(brief(AdminView.waysRows(WAYS())), [
    ["Student codes", "On · 1,284 students", "", ["Print slips"]],
    ["Staff codes", "On · 92 staff without a password yet", "", ["Print code slips", "Turn off"]],
    ["Username and password", "On · 7 of 99 staff", "", ["Make accounts and print slips"]],
    ["Recovery code", "Not set", "", []],
    ["Shared committee code", "Off since 26 Nov 2026", "on", ["Turn on"]],
    ["Shared heads' code", "Still on · used 1 time this week", "stillon", ["Turn off"]],
    ["Shared teacher code", "Not set", "w", []]]);
});
t("wholeRow: on or off, what it means now, and that it waits for staff codes to go off", () => {
  let r = AdminView.wholeRow(WAYS());
  assert.deepStrictEqual([r.state, r.button.text, r.button.off], ["Off", "Turn on", false]);
  assert(r.note.startsWith("Staff codes are still on, so every teacher sees the whole timetable now.") && r.note.includes("will then see only their own"), r.note);
  r = AdminView.wholeRow(WAYS({ staff_codes: { off: NOON, waiting: 0 } }));
  assert(r.note.startsWith("Teachers see only their own timetable, the classes, and their own exam duties."), r.note);
  r = AdminView.wholeRow(WAYS({ staff_codes: { off: NOON, waiting: 0 }, teachers_whole: NOON }));
  assert.deepStrictEqual([r.state, r.cls, r.button.text, r.button.off], ["On", "on", "Turn off", true]);
  assert(r.note.startsWith("Teachers can open every class") && r.note.includes("The load (periods a cycle, allowance, most in a day) shows only to"), r.note);
});
t("waysRows: the buttons say what they do", () => {
  const [stu, staff, pw, , shared] = AdminView.waysRows(WAYS());
  assert.deepStrictEqual(stu.buttons.map(b => b.act), ["slipsstu"]);
  assert.deepStrictEqual(staff.buttons.map(b => b.act), ["slipsall", "staffask"]);
  assert.deepStrictEqual(pw.buttons.map(b => b.act), ["mkslips"]);
  assert.deepStrictEqual(shared.buttons.map(b => [b.act, b.code, b.off]), [["shared", "committee", false]]);
  assert.deepStrictEqual([stu.bold, staff.bold, pw.bold, shared.bold], [true, true, true, false]);
});
t("waysRows: staff codes off show the day in green and Turn on; their code slips go", () => {
  const staff = AdminView.waysRows(WAYS({ staff_codes: { off: NOON, waiting: 12 } }))[1];
  assert.deepStrictEqual(brief([staff]), [["Staff codes", "Off since 26 Nov 2026", "on", ["Turn on"]]]);
  assert.deepStrictEqual(staff.buttons.map(b => [b.act, b.off]), [["staffcodes", false]]);
});
t("waysRows: one of each, none, and no accounts", () => {
  const rows = AdminView.waysRows(WAYS({ students: 1, staff_codes: { off: null, waiting: 1 }, staff: 0, staff_chosen: 0, secret_key: false, personal_codes: false, recovery_set: true }));
  assert.deepStrictEqual(rows.slice(0, 4).map(r => r.state), ["Off · 1 student", "Off · 1 staff without a password yet", "Off · 0 of 0 staff", "Set in Railway variables"]);
  assert.strictEqual(AdminView.waysRows(WAYS({ students: 0 }))[0].state, "On · 0 students");
  assert.strictEqual(AdminView.waysRows(WAYS({ recovery_short: true }))[3].state, "Too short: recovery is off");
});

t("offSince: the day a code was turned off", () => {
  assert.strictEqual(AdminView.offSince(NOON), "Off since 26 Nov 2026");
  assert.strictEqual(AdminView.offSince(Date.UTC(2027, 0, 5, 12) / 1000), "Off since 5 Jan 2027");
});

t("staffOffAsk: the question before staff codes are turned off", () => {
  assert.strictEqual(AdminView.staffOffAsk(12), "Staff codes stop working at once, on every device. 12 staff have not signed in with a password yet: they will need their slip.");
  assert.strictEqual(AdminView.staffOffAsk(1), "Staff codes stop working at once, on every device. 1 staff has not signed in with a password yet: they will need their slip.");
  assert.strictEqual(AdminView.staffOffAsk(0), "Staff codes stop working at once, on every device. Every staff member has chosen their own password.");
});

t("barSlips: Print username slips always; Print their code slips only while staff codes are on", () => {
  assert.deepStrictEqual(AdminView.barSlips(false), [{ act: "slips", text: "Print their code slips" }, { act: "menu", kind: "uslips", text: "Print username slips" }]);
  assert.deepStrictEqual(AdminView.barSlips(true), [{ act: "menu", kind: "uslips", text: "Print username slips" }]);
});

t("slipsSaved: what the message line says once the two files are saved", () => {
  assert.strictEqual(AdminView.slipsSaved(3), "Sign-in slips for 3 staff are saved: sign-in slips.pdf to print, and sign-in slips.csv for a mail merge.");
  assert.strictEqual(AdminView.slipsSaved(1), "Sign-in slips for 1 staff are saved: sign-in slips.pdf to print, and sign-in slips.csv for a mail merge.");
});

/* the Students tab: names joined in memory from GET /api/student-names (the list itself carries IDs only) */
const STUS = [{ id: "S10", class: "1B" }, { id: "S2", class: "1A" }, { id: "S3", class: "1A" }, { id: "S1", class: "1A" }];
const NM = { S10: "ann bee", S2: "Ann Bee", S1: "Ödön Kis" };
t("studentRows: with names read, sorted by name (locale-aware, ties by ID), a student the hub lacks shows the muted mark", () => {
  const r = AdminView.studentRows(STUS, NM, true, "");
  assert.strictEqual(r.named, true);
  assert.deepStrictEqual(r.rows.map(x => x.id), ["S2", "S10", "S1", "S3"]);   // "Ann Bee" and "ann bee" tie (the ID breaks it, S2 before S10), then Ödön; S3 has no name and goes last
  assert.deepStrictEqual(r.rows.map(x => x.name), ["Ann Bee", "ann bee", "Ödön Kis", ""]);
  assert.strictEqual(AdminView.NO_NAME, "no name in the hub");
});
t("studentRows: names not read (not ready): no Name column, sorted by ID, a name in the answer is not used", () => {
  const r = AdminView.studentRows(STUS, NM, false, "");
  assert.strictEqual(r.named, false);
  assert.deepStrictEqual(r.rows.map(x => x.id), ["S1", "S2", "S3", "S10"]);
  assert.ok(r.rows.every(x => x.name === ""));
});
t("studentRows: search matches the ID, the name (only while names are read) and the class", () => {
  const ids = (q, ready) => AdminView.studentRows(STUS, NM, ready, q).rows.map(x => x.id);
  assert.deepStrictEqual(ids("ödön", true), ["S1"]);
  assert.deepStrictEqual(ids("ödön", false), []);
  assert.deepStrictEqual(ids("  ANN ", true), ["S2", "S10"]);
  assert.deepStrictEqual(ids("1b", true), ["S10"]);
  assert.deepStrictEqual(ids("s3", true), ["S3"]);
});
t("studentRows: an ID is looked up as trimmed text and the answer's names are left as they were", () => {
  const nm = { S1: "Kim" }; const r = AdminView.studentRows([{ id: " S1 ", class: "1A" }], nm, true, "");
  assert.strictEqual(r.rows[0].name, "Kim"); assert.deepStrictEqual(nm, { S1: "Kim" });
});
t("studentRows: nothing in the list is an own property of the names object (an ID like constructor has no name)", () => {
  const r = AdminView.studentRows([{ id: "constructor", class: "1A" }, { id: "toString", class: "1A" }], {}, true, "");
  assert.deepStrictEqual(r.rows.map(x => x.name), ["", ""]);
});

/* the Students tab as admin.js draws it (drawStudentRows, run as written with the page around it stubbed) */
const fs = require("fs"), path = require("path");
const adminSrc = fs.readFileSync(path.join(__dirname, "../static/admin.js"), "utf8");
const fnSrc = head => { const at = adminSrc.indexOf("  function " + head + "("); assert.ok(at >= 0, head + " not found in static/admin.js"); return adminSrc.slice(at, adminSrc.indexOf("\n  }\n", at) + 5); };
const drawn = (S) => {
  const els = { "#sn": { textContent: "" }, "#stbl": { innerHTML: "" } };
  const esc = x => String(x ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  new Function("S", "AdminView", "$", "esc", fnSrc("drawStudentRows") + "\ndrawStudentRows();")(S, AdminView, q => els[q], esc);
  return { count: els["#sn"].textContent, html: els["#stbl"].innerHTML };
};
const HOSTILE = "Zyxwvqponm <img src=x onerror=alert(1)> & \"q\"";
t("the Students tab with names read: a Name column, the muted mark, the note under the table, a name escaped", () => {
  const { count, html } = drawn({ students: STUS, names: { S2: HOSTILE, S1: "Ödön Kis" }, namesReady: true, sq: "" });
  assert.strictEqual(count, "4 of 4");
  assert.ok(html.includes("<th>Name</th>") && html.includes('<span class="w">no name in the hub</span>'), html);
  assert.ok(html.includes("Names are kept in the hub and cannot be changed here."), html);
  assert.ok(!html.includes("<img") && html.includes("&lt;img src=x onerror=alert(1)&gt; &amp; &quot;q&quot;"), html);
  assert.ok(html.indexOf("Ödön") < html.indexOf("&lt;img") && html.indexOf("&lt;img") < html.indexOf(">S3<"), "sorted by name, the one with no name last");
});
t("the Students tab with names not read: no Name column, no mark, no note", () => {
  const { html } = drawn({ students: STUS, names: {}, namesReady: false, sq: "" });
  assert.ok(!html.includes("Name") && !html.includes("no name in the hub") && !html.includes("the hub"), html);
  assert.ok(html.indexOf(">S1<") < html.indexOf(">S2<") && html.indexOf(">S2<") < html.indexOf(">S10<"), "by ID");
});
t("the Students tab: a search that matches no one, and no list published", () => {
  assert.ok(drawn({ students: STUS, names: NM, namesReady: true, sq: "zzz" }).html.includes('colspan="3" class="w" style="padding:14px">No one matches.'));
  assert.ok(drawn({ students: [], names: {}, namesReady: true, sq: "" }).html.includes("No students list is published yet."));
});
t("admin.js keeps names in memory only: no storage, and no name goes into a request body", () => {
  const lines = adminSrc.split("\n");
  assert.ok(lines.filter(l => /localStorage|sessionStorage/.test(l)).every(l => !/S\.names|S\.students|namesReady/.test(l)), "a name is stored");
  assert.ok(lines.filter(l => /JSON\.stringify|body:/.test(l)).every(l => !/S\.names|namesReady/.test(l)), "a name is sent");
});


/* the Student names card (Settings tab): its words from AdminView.namesCard, drawn as admin.js writes it (namesCardHtml, run as written) */
const SH = "Sheet" + "Zyxwvqponm", KEYV = "Key" + "Zyxwvqponm", TABV = "Tab" + "Zyxwvqponm", NAMEV = "Kim Zyxwvqponm";
const CARD = o => Object.assign({ set_up: true, read_at: "2026-12-18 10:42", read_at_ts: 1766000000, names: 1246, missing: 0, twice: 0, no_id: 0, error: null, clean: null }, o || {});
const cardHtml = (nc) => {
  const esc = x => String(x ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  return new Function("S", "AdminView", "esc", "fmtReadAt", fnSrc("namesCardHtml") + "\nreturn namesCardHtml();")({ nc }, AdminView, esc, () => "10:42 am");
};
t("the card, not set up: the sentence and the four steps, with the hub's variables", () => {
  const v = AdminView.namesCard(CARD({ set_up: false, names: 0, read_at: null, read_at_ts: null }), "");
  assert.strictEqual(v.off, "Student names are not set up. The site shows Student IDs until this is done.");
  assert.strictEqual(v.steps.length, 4); assert.deepStrictEqual(v.lines, []);
  const all = v.steps.join(" ");
  for (const w of ["HUB_API_URL", "HUB_API_KEY", "TIMETABLE_APP_KEY", "hub username", "Student ID"]) assert.ok(all.includes(w), w);
  const html = cardHtml({ d: CARD({ set_up: false }) });
  assert.ok(html.includes("Student names are not set up.") && html.split("<li>").length === 5 && !html.includes("Read again now"), html);
});
t("the card, set up: the count with the time, one line for each non-zero count, the button", () => {
  let v = AdminView.namesCard(CARD(), "10:42 am");
  assert.deepStrictEqual(v.lines, [{ text: "1,246 names read from the hub at 10:42 am." }]);
  v = AdminView.namesCard(CARD({ missing: 3, twice: 2, no_id: 1 }), "10:42 am");
  assert.deepStrictEqual(v.lines.map(l => l.text), ["1,246 names read from the hub at 10:42 am.", "3 students on the site have no name in the hub.", "2 Student IDs are in the hub twice; the first is used.", "1 students in the hub have no Student ID."]);
  const html = cardHtml({ d: CARD({ missing: 3 }) });
  assert.ok(html.includes("1,246 names read from the hub at 10:42 am.") && html.includes('data-act="namesread">Read again now</button>') && !html.includes("<ol>"), html);
});
t("the card: no names and no error warns; an error shows its sentence and keeps the last good count; busy disables the button", () => {
  let v = AdminView.namesCard(CARD({ names: 0 }), "10:42 am");
  assert.ok(v.lines.some(l => l.bad && l.text === "No names were read. Check that the hub has active students."), JSON.stringify(v.lines));
  v = AdminView.namesCard(CARD({ names: 0, error: "The hub does not give student names yet." }), "10:42 am");
  assert.ok(!v.lines.some(l => /No names were read/.test(l.text)) && v.lines.some(l => l.bad && l.text === "The hub does not give student names yet."));
  v = AdminView.namesCard(CARD({ error: "The hub refused this site's key." }), "10:42 am");
  assert.strictEqual(v.lines[0].text, "1,246 names read from the hub at 10:42 am."); assert.strictEqual(v.lines[1].text, "The hub refused this site's key.");
  v = AdminView.namesCard(CARD({ read_at: null, read_at_ts: null, names: 0 }), "");
  assert.ok(v.lines.length === 1 && /not been read yet|No names have been read/.test(v.lines[0].text) && !v.lines[0].bad);
  assert.ok(cardHtml({ d: CARD(), busy: true }).includes('data-act="namesread" disabled>Read again now</button>'));
  assert.ok(cardHtml({ d: CARD(), fail: "The server could not be reached. Try again." }).includes("The server could not be reached."));
});
t("the card: the clean, in each state", () => {
  assert.strictEqual(AdminView.namesCard(CARD({ clean: null }), "x").clean, null);
  for (const s of ["running", "listing"]) assert.deepStrictEqual(AdminView.namesCard(CARD({ clean: { state: s, at: "a", changed: 1, left: [], listed: true } }), "x").clean, { lines: ["Old saved copies are being cleaned of names."], left: [] });
  let c = AdminView.namesCard(CARD({ clean: { state: "done", at: "1 Dec 2026, 09:05", changed: 7, left: ["setup_history/a.json"], listed: true } }), "x").clean;
  assert.deepStrictEqual(c, { lines: ["Old saved copies were cleaned of names on 1 Dec 2026, 09:05: 7 files changed."], left: ["setup_history/a.json"] });
  c = AdminView.namesCard(CARD({ clean: { state: "done", at: "a", changed: 0, left: [], listed: false } }), "x").clean;
  assert.deepStrictEqual(c.lines, ["Old saved copies were cleaned of names on a: 0 files changed.", "The final check for left-over names could not be run."]);
  const html = cardHtml({ d: CARD({ clean: { state: "done", at: "a", changed: 2, left: ["x/<b>.json"], listed: true } }) });
  assert.ok(html.includes("These files may still hold a name:") && html.includes("<li>x/&lt;b&gt;.json</li>") && !html.includes("<b>.json"), html);
  assert.ok(!cardHtml({ d: CARD({ clean: { state: "done", at: "a", changed: 2, left: [], listed: true } }) }).includes("may still hold"));
});
t("the card: every text from the server is escaped, and no key, sheet, tab or name is on the card", () => {
  const html = cardHtml({ d: CARD({ error: HOSTILE, clean: { state: "done", at: HOSTILE, changed: 1, left: [HOSTILE], listed: true } }), fail: HOSTILE });
  assert.ok(!html.includes("<img") && html.includes("&lt;img src=x onerror=alert(1)&gt;"), html);
  for (const d of [CARD(), CARD({ set_up: false }), CARD({ names: 0, missing: 5, twice: 1, no_id: 2, error: "The hub refused this site's key." })])
    for (const bad of [SH, KEYV, TABV, NAMEV]) assert.ok(!cardHtml({ d }).includes(bad) && !JSON.stringify(AdminView.namesCard(d, "t")).includes(bad));
});
t("admin.js: the card asks once when the Settings tab opens and once for each press (no timer)", () => {
  assert.ok(/loadNames\(false\)/.test(adminSrc) && (adminSrc.match(/loadNames\(/g) || []).length === 3, "the definition, the tab opening and the button");
  assert.ok(!/setInterval|setTimeout\([^)]*loadNames/.test(adminSrc));
});

t("shown: who has no reporting officer", () => {
  const list = [P("A", "teacher", {}, { ro: "B" }), P("B", "hod", {}, { ro: null }), P("C", "teacher", {})];
  assert.deepStrictEqual(names(AdminView.shown(list, F({ committee: "noro" }))), ["B", "C"]);
  const left = [P("A", "teacher", {}, { ro: "Gone" }), P("B", "teacher", {}, { ro: "Off" }), P("C", "teacher", {}, { ro: "A" }), P("Off", "hod", {}, { ro: "A", off: true })];
  assert.deepStrictEqual(names(AdminView.shown(left, F({ committee: "noro" }))), ["A", "B"], "one who left or is switched off counts as none");
});
t("the reporting officer of several: anyone not switched off, nobody chosen at first", () => {
  const h = AdminView.officerFor([P("Ann <x>", "teacher", {}), P("Ben", "hod", {}), P("Cal", "teacher", {}, { off: true })], "Ben");
  assert.ok(h.includes('data-bro="1"') && h.includes(">Choose someone<") && h.includes("Ann &#60;x&#62;") && /<option value="Ben" selected>/.test(h) && !h.includes("Cal"), h);
  assert.ok(!AdminView.officerFor([P("Ben", "hod", {})], "").includes('"Ben" selected'));
});
t("the reporting officer: everyone but themselves and the switched off, and the last request's offered", () => {
  const list = [P("Ann <x>", "teacher", {}), P("Ben", "hod", {}), P("Cal", "teacher", {}, { off: true })];
  const h = AdminView.officer(Object.assign({}, list[0], { ro: null, ro_was: "Ben" }), list);
  assert.ok(h.includes('data-pro="1"') && h.includes(">None set<") && h.includes(">Ben<") && !h.includes(">Cal<") && !h.includes("Ann <x>"), h);
  assert.ok(h.includes("Use Ben, from their last request") && h.includes('data-act="useofficer"'), h);
  const set = AdminView.officer(Object.assign({}, list[0], { ro: "Ben", ro_was: "Ben" }), list);
  assert.ok(/<option value="Ben" selected>/.test(set) && !set.includes("useofficer"), set);
  const gone = AdminView.officer(Object.assign({}, list[0], { ro: "Left Person", ro_was: null }), list);
  assert.ok(gone.includes("Left Person is no longer on the staff list or is switched off"), gone);
});

console.log(`adminview: ${n} passed`);
