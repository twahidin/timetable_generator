// Plain-assert tests for the absences with no relief on the Relief page (static/relief-away.js): Submit absence, My absences, My staff,
// Ask for relief for somebody else, and their rows on All Relief Requests: run with `node tests/relief_away.test.js`.
const assert = require("assert");
const { open, run } = require("./dom.js");
const TODAY = "2026-10-13", OLA = "Ms Ola Office", PIA = "Mr Pia Office", QUIN = "Mdm Quin Office", EVE = "Ms Evelyn Koh", ok = data => ({ status: 200, data });
const AWAY = "/api/relief/away";
const rec = more => Object.assign({ id: "w1", eas: true, may_change: true, teacher: OLA, by: OLA, dates: ["2026-10-14"], start: null, end: null, reason: "EAS Only - Annual Leave", reason_text: "", remarks: "", reporting_officer: QUIN,
  at: "2026-10-12T08:00:00+08:00", changed_at: null, changes: [], cancelled: null }, more);
const relief = more => Object.assign({ id: "r1", teacher: EVE, by: EVE, how: "asked", dates: ["2026-10-14"], periods: null, lessons: [], reason: "Medical", at: "2026-10-12T09:00:00+08:00", cancelled: null }, more);
const EAS = { eas: true, away_for: [], ask_for: [], can_staff: false, ro: QUIN, reports: [] };
const TEAM = { can_team: true, can_plan: true, can_view: true, away_for: [OLA, PIA], away_ro: { [OLA]: QUIN, [PIA]: null } };

async function home(me, { hash = "", mine = [], staff = {}, inbox = [], every = [], today = TODAY, answer } = {}) {
  const p = open("relief.html", { hash, now: `${today}T07:20:00+08:00`, server: c => {
    const a = answer && answer(c); if (a) return a;
    if (c.url === "/api/relief/me") return ok(Object.assign({ name: OLA, depts: [], published: true, today }, me));
    if (c.url === AWAY + "/mine") return ok({ absences: mine });
    if (c.url === AWAY + "/staff") return ok(Object.assign({ people: [], away: [], relief: [] }, staff));
    if (c.url === AWAY && c.method === "GET") return ok({ absences: every });
    if (c.method === "POST" && c.url.startsWith(AWAY)) return ok(rec({ dates: c.body.dates || ["2026-10-14"] }));
    if (c.url === "/api/relief/absences" && c.method === "GET") return ok({ absences: inbox, as_of: "2026-10-13T07:00:00+08:00" });
    if (c.url === "/api/relief/people") return ok([{ name: OLA, depts: [] }, { name: QUIN, depts: [] }]);
    return ok({ absences: [], lessons: [], periods: [] });
  } });
  p.run("relief-form.js", "relief-dates.js", "relief-change.js", "relief.js", "relief-away.js", "relief-telegram.js", "relief-covering.js", "relief-hours.js", "relief-plan.js", "relief-inbox.js", "relief-today.js", "relief-ahead.js");
  await p.settle();
  p.tabs = () => p.all("#tabs button").filter(b => !b.hidden).map(b => p.text(b));
  p.posts = () => p.calls.filter(c => c.method === "POST" && !c.url.endsWith("/seen")).map(c => [c.url, c.body]);
  p.send = () => p.$('[data-aw="send"]');
  return p;
}
const all = []; const t = (name, f) => all.push([name, f]);

t("EAS staff see two tabs, their reporting officer a third; nothing of relief", async () => {
  const p = await home(EAS); assert.deepStrictEqual(p.tabs(), ["My absences", "Submit absence"]); assert.ok(p.text("#mineAway").includes("No absences yet.")); assert.ok(!p.text("#pane-mine").includes("Ask for relief"), p.text("#pane-mine"));
  assert.ok(p.$("#ttLink").hidden, "no timetable of their own"); assert.ok(!p.text("#pane-mine").includes("Get your reliefs"), p.text("#pane-mine"));
  assert.deepStrictEqual((await home(Object.assign({}, EAS, { can_staff: true }))).tabs(), ["My absences", "Submit absence", "My staff"]);
  assert.deepStrictEqual((await home(Object.assign({}, EAS, { can_staff: true, ask_for: [EVE] }))).tabs(), ["My absences", "Ask for relief", "Submit absence", "My staff"]);
  assert.deepStrictEqual((await home({ eas: false, away_for: [], ask_for: [], can_staff: false })).tabs(), ["My absences", "Ask for relief", "Reliefs I'm covering"], "a teacher's page is as it was");
  assert.ok((await home(TEAM)).tabs().includes("Submit absence for EAS staff"));
});
t("a whole day today: the officer is shown, no relief is said, and what is sent", async () => {
  const p = await home(EAS, { hash: "#away" }); const s = p.text("#pane-away"); assert.ok(s.includes("No relief will be arranged.") && s.includes(QUIN), s); assert.strictEqual(p.all("#awRO input").length, 0); assert.ok(!p.$("#awFor"), "for nobody else");
  await p.change("#awReasonPick", "EAS Only - Annual Leave"); await p.type("#awRemarks", " A made-up remark "); await p.click(p.send());
  assert.deepStrictEqual(p.posts(), [[AWAY, { teacher: "", dates: [TODAY], start: null, end: null, reason: "EAS Only - Annual Leave", reason_text: "", remarks: "A made-up remark", reporting_officer: QUIN }]]);
  assert.ok(p.text("#awSend").includes("Sent.")); assert.strictEqual(p.$("#awReasonPick").value, ""); assert.strictEqual(p.$("#awRemarks").value, "");
});
t("single days: each added, one taken off, and one typed but not added counts", async () => {
  const p = await home(EAS, { hash: "#away" }); await p.click('[data-rc="mode"]', "Pick days"); assert.ok(p.send().disabled); assert.ok(p.text("#awSend").includes("Choose the days first."));
  for (const d of ["2026-10-16", "2026-10-14"]) { await p.type('[data-rc="pend"]', d); await p.click('[data-rc="add"]'); }
  await p.type('[data-rc="pend"]', "2026-10-19"); assert.ok(p.text(".aw-sum").includes("3 days"), p.text(".aw-sum")); await p.click('[data-rc="less"][data-v="2026-10-16"]');
  await p.change("#awReasonPick", "EAS Only - Annual Leave"); await p.click(p.send()); assert.deepStrictEqual(p.posts()[0][1].dates, ["2026-10-14", "2026-10-19"]);
});
t("a long leave: its first and last day, with the hours", async () => {
  const p = await home(EAS, { hash: "#away" }); await p.click('[data-rc="mode"]', "First and last day"); await p.type('[data-rc="first"]', "2026-11-02"); assert.ok(p.send().disabled); await p.type('[data-rc="last"]', "2026-12-18"); assert.ok(!p.send().disabled);
  await p.click('[data-rc="away"]', "Some hours"); assert.ok(p.send().disabled && p.text("#awSend").includes("Choose the times first")); await p.type('[data-rc="start"]', "14:00"); await p.type('[data-rc="end"]', "17:00");
  await p.change("#awReasonPick", "Other"); await p.type("#awWhy", "Made up"); await p.click(p.send()); const b = p.posts()[0][1];
  assert.deepStrictEqual([b.first, b.last, b.dates, b.start, b.end, b.reason, b.reason_text], ["2026-11-02", "2026-12-18", undefined, "14:00", "17:00", "Other", "Made up"]);
});
t("on a weekend Today is not offered; on a Friday, not Tomorrow", async () => {
  const modes = async today => (await home(EAS, { hash: "#away", today })).all('[data-rc="mode"]').map(b => b.textContent);
  assert.deepStrictEqual(await modes("2026-10-17"), ["Pick days", "First and last day"]); assert.deepStrictEqual(await modes("2026-10-16"), ["Today", "Pick days", "First and last day"]); assert.deepStrictEqual(await modes("2026-10-18"), ["Tomorrow", "Pick days", "First and last day"]);
});
t("with no officer on the account one is chosen; a refusal keeps what was typed; one not on Telegram is said", async () => {
  let no = true; const p = await home(Object.assign({}, EAS, { ro: null }), { hash: "#away", answer: c => c.method === "POST" && c.url === AWAY ? (no ? { status: 400, data: { error: "Made-up refusal." } } : ok(rec({ officer_not_told: "Mdm Quin Office is not on Telegram: please tell them yourself." }))) : null });
  await p.click(`#awRO [data-pp="pick"][data-name="${QUIN}"]`); await p.change("#awReasonPick", "EAS Only - Annual Leave"); await p.type("#awRemarks", "Kept"); await p.click(p.send());
  assert.ok(p.text("#awSend").includes("Made-up refusal.") && p.$("#awRemarks").value === "Kept"); assert.strictEqual(p.posts()[0][1].reporting_officer, QUIN);
  no = false; await p.click(p.send()); assert.ok(p.text("#awSend").includes("Sent. Mdm Quin Office is not on Telegram: please tell them yourself."), p.text("#awSend"));
});
t("for somebody else: themselves or one of theirs; the relief team chooses first", async () => {
  const p = await home(Object.assign({}, EAS, { name: QUIN, ro: null, reports: [OLA], away_for: [OLA], can_staff: true }), { hash: "#away" }); assert.deepStrictEqual(p.$("#awFor").querySelectorAll("option").map(o => o.textContent), ["Myself", OLA]);
  await p.change("#awFor", OLA); assert.strictEqual(p.all("#awRO input").length, 0); assert.ok(p.text("#awRO").includes("You are")); await p.change("#awReasonPick", "EAS Only - Annual Leave"); await p.click(p.send());
  assert.strictEqual(p.posts()[0][1].teacher, OLA); await p.click("#awSend button", "Open My staff"); assert.ok(!p.$("#pane-staff").hidden);
  const q = await home(TEAM, { hash: "#away" }); assert.ok(q.send().disabled && q.text("#awSend").includes("Choose who it is for first.")); await q.change("#awFor", PIA); assert.ok(!q.send().disabled);
});
t("My absences: each as a card, the newest first; a cancelled one says so; a name or a reason is text", async () => {
  const p = await home(EAS, { mine: [rec({ reason: "Other", reason_text: "<b>x</b>", remarks: "Made up", start: "14:00", end: "17:00" }), rec({ id: "w2", may_change: false, cancelled: { at: "2026-10-12T09:00:00+08:00", by: QUIN, why: "Not away" } })] });
  const [a, b] = p.all("#mineAway .ab").map(x => p.text(x)); for (const s of ["Wed 14 Oct", "14:00 to 17:00", "<b>x</b>", "Remarks: Made up", "No relief needed", "Change or cancel"]) assert.ok(a.includes(s), a);
  assert.ok(b.includes(`Cancelled by ${QUIN}: Not away`) && b.includes("whole day") && !b.includes("Change or cancel"), b);
});
t("changed in its card: its days are there to start from, and the saved one takes its place", async () => {
  const p = await home(EAS, { mine: [rec({ dates: ["2026-10-14", "2026-10-19"] })], answer: c => c.url === `${AWAY}/w1/change` ? ok(rec({ dates: ["2026-10-19"], officer_not_told: "Made-up line.", changes: [{ at: "2026-10-13T07:20:00+08:00", by: OLA, why: "", dates: ["2026-10-14"] }] })) : null });
  await p.click("#mineAway button", "Change or cancel"); assert.strictEqual(p.all('.aw-edit [data-rc="less"]').length, 2); assert.ok(p.$('[data-aw="save"]').disabled, "nothing changed yet"); await p.click('.aw-edit [data-rc="less"][data-v="2026-10-14"]');
  await p.type('[data-aw="why"]', "Made up"); await p.click('[data-aw="save"]'); assert.deepStrictEqual(p.posts(), [[`${AWAY}/w1/change`, { dates: ["2026-10-19"], start: null, end: null, why: "Made up", seen: 0 }]]);
  const s = p.text("#mineAway"); assert.ok(s.includes("Changed. Made-up line.") && s.includes("Mon 19 Oct") && !s.includes("Wed 14 Oct") && s.includes("Changed by you, Tue 13 Oct") && !p.$(".aw-edit"), s);
});
t("a leave that has begun is changed as its first and last day; its past days stay", async () => {
  const dates = ["2026-10-08", "2026-10-09", "2026-10-12", "2026-10-13", "2026-10-14"]; const p = await home(EAS, { mine: [rec({ dates })] }); await p.click("#mineAway button", "Change or cancel");
  assert.deepStrictEqual([p.$('[data-rc="first"]').value, p.$('[data-rc="last"]').value], ["2026-10-08", "2026-10-14"]); await p.type('[data-rc="last"]', "2026-10-16"); await p.click('[data-aw="save"]');
  assert.deepStrictEqual(p.posts()[0][1], { first: "2026-10-08", last: "2026-10-16", start: null, end: null, why: "", seen: 0 });
  const q = await home(EAS, { mine: [rec({ dates: ["2026-10-08", "2026-10-20"] })] }); await q.click("#mineAway button", "Change or cancel"); assert.deepStrictEqual(q.all('.aw-edit [data-rc="less"]').map(b => b.dataset.v), ["2026-10-20"]); assert.ok(q.text(".aw-edit").includes("Days already past stay."));
});
t("cancelled only after it is asked, and a refusal is said in its card", async () => {
  let no = true; const p = await home(EAS, { mine: [rec()], answer: c => c.url === `${AWAY}/w1/cancel` ? (no ? { status: 400, data: { error: "Made-up refusal." } } : ok(rec({ may_change: false, cancelled: { at: "x", by: OLA, why: "" } }))) : null });
  await p.click("#mineAway button", "Change or cancel"); await p.click('[data-aw="cancel"]'); assert.strictEqual(p.posts().length, 0); await p.click('[data-aw="cancel-go"]'); assert.ok(p.text(".aw-edit").includes("Made-up refusal."));
  no = false; await p.click('[data-aw="cancel-go"]'); assert.ok(p.text("#mineAway").includes("Cancelled by you")); assert.ok(!p.$(".aw-edit"));
});
t("My staff: both kinds with their reasons; what is over or cancelled is behind the other button; nothing to change of what others sent", async () => {
  const p = await home(Object.assign({}, EAS, { name: QUIN, can_staff: true, reports: [OLA, EVE] }), { hash: "#staff", staff: { people: [OLA, EVE], away: [rec({ may_change: false }), rec({ id: "w0", may_change: false, dates: ["2026-10-01"] })], relief: [relief(), relief({ id: "r0", dates: ["2026-10-02"] })] } });
  const s = p.text("#pane-staff"); for (const x of [`${OLA}, ${EVE}`, "EAS Only - Annual Leave", "Medical", "No relief needed"]) assert.ok(s.includes(x), s); assert.ok(!s.includes("Thu 1 Oct") && !s.includes("Fri 2 Oct") && !s.includes("Change or cancel"), s);
  await p.click('[data-st="past"]'); const b = p.text("#pane-staff"); assert.ok(b.includes("Thu 1 Oct") && b.includes("Fri 2 Oct") && !b.includes("Wed 14 Oct"), b);
  const none = await home(Object.assign({}, EAS, { can_staff: true }), { hash: "#staff", staff: { people: [OLA] } }); assert.ok(none.text("#pane-staff").includes("Nobody is away."));
});
t("Ask for relief for one of theirs: their lessons are read, and the request goes in their name", async () => {
  const lesson = { key: "k5", date: TODAY, p: 5, n: 2, start: "10:30", end: "11:30", classes: ["1A"], subject: "Science", group: "", room: "R1", others: [], stopped: "" };
  const p = await home(Object.assign({}, EAS, { name: QUIN, ask_for: [EVE], can_staff: true, reports: [EVE] }), { hash: "#ask", answer: c => c.url.startsWith("/api/relief/lessons") ? ok({ lessons: [lesson], periods: [], duties: {} }) : c.method === "POST" ? ok(relief({ how: "planned", by: QUIN })) : null });
  assert.ok(p.$('[data-a="send"]').disabled && p.text("#askSend").includes("Choose who it is for first.")); assert.ok(!p.calls.some(c => c.url.startsWith("/api/relief/lessons")));
  await p.change("#askForPick", EVE); assert.ok(p.calls.some(c => c.url === `/api/relief/lessons?dates=${TODAY}&teacher=${encodeURIComponent(EVE)}`), JSON.stringify(p.calls.map(c => c.url))); await p.change("#askReasonPick", "Other"); await p.type("#askWhy", "Made up"); await p.click('[data-a="send"]');
  const [url, b] = p.posts()[0]; assert.deepStrictEqual([url, b.teacher, b.reporting_officer], ["/api/relief/absences", EVE, QUIN]); assert.ok(p.text("#askSend").includes("Open My staff"));
  const q = await home({ name: EVE, ask_for: ["Mr Sam Tan"], can_staff: true, ro: QUIN }, { hash: "#ask" }); assert.deepStrictEqual(q.$("#askForPick").querySelectorAll("option").map(o => o.textContent), ["Myself", "Mr Sam Tan"]); assert.ok(q.calls.some(c => c.url === `/api/relief/lessons?dates=${TODAY}`));
});
t("All Relief Requests has them too, marked, by when they came in; a click opens no day", async () => {
  const p = await home(Object.assign({}, TEAM, { can_team: false }), { hash: "#inbox", inbox: [relief()], every: [rec({ may_change: false, private: true, reason: undefined, new: true, at: "2026-10-12T10:00:00+08:00" })] });
  const rows = p.all("tr[data-row]"); assert.deepStrictEqual(rows.map(r => r.dataset.row), ["w1", "r1"]); const s = p.text(rows[0]); assert.ok(s.includes("EAS") && s.includes("No relief needed") && s.includes("Only their RO and the relief team can see the reason."), s);
  assert.strictEqual(p.all('tr[data-row="w1"] [data-in="edit"]').length, 0); assert.strictEqual(p.all('tr[data-row="w1"] [data-in="day"]').length, 0); await p.click(rows[0].querySelectorAll("td")[4]); assert.ok(!p.$("#pane-inbox").hidden);
});
t("the relief team changes one there, under the table", async () => {
  const p = await home(TEAM, { hash: "#inbox", every: [rec()], answer: c => c.url === `${AWAY}/w1/cancel` ? ok(rec({ may_change: false, cancelled: { at: "x", by: "Tim", why: "" } })) : null }); await p.click('tr[data-row="w1"] [data-in="edit"]'); assert.ok(p.$(".in-edit .aw-edit"));
  await p.click('[data-in="reload"]'); assert.ok(p.$(".in-edit .aw-edit"), "still open after Refresh"); await p.click('.in-edit [data-aw="cancel"]'); await p.click('.in-edit [data-aw="cancel-go"]'); assert.ok(!p.$(".in-edit")); assert.ok(p.text(".in-said").includes("Cancelled."), p.text("#inBox"));
});
t("the relief team sees who the person's officer is, and chooses one when there is none", async () => {
  const p = await home(TEAM, { hash: "#away" }); await p.change("#awFor", OLA); assert.strictEqual(p.text("#awRO"), QUIN); await p.change("#awFor", PIA); assert.ok(p.text("#awRO").includes("None is set on their account. Choose one, or nobody is told."), p.text("#awRO"));
  await p.click(`#awRO [data-pp="pick"][data-name="${QUIN}"]`); await p.change("#awReasonPick", "EAS Only - Annual Leave"); await p.click(p.send()); assert.deepStrictEqual([p.posts()[0][1].teacher, p.posts()[0][1].reporting_officer], [PIA, QUIN]);
  await p.change("#awFor", OLA); assert.strictEqual(p.text("#awRO"), QUIN);
});
t("changed by somebody else meanwhile: said, and the card shows it as it is now", async () => {
  const lists = { mine: [rec()] }; const p = await home(EAS, { answer: c => c.url === AWAY + "/mine" ? ok({ absences: lists.mine }) : c.url === `${AWAY}/w1/change` ? { status: 400, data: { error: "Made-up: it has changed.", stale: true } } : null });
  await p.click("#mineAway button", "Change or cancel"); await p.type('[data-rc="pend"]', "2026-10-15"); const now = rec({ dates: ["2026-10-20"], changes: [{ at: "2026-10-13T07:20:00+08:00", by: QUIN, why: "", dates: ["2026-10-14"] }] }); lists.mine = [now];
  await p.click('[data-aw="save"]'); let s = p.text("#mineAway"); assert.ok(s.includes("Made-up: it has changed.") && s.includes("Tue 20 Oct") && !p.$(".aw-edit"), s);
  await p.click("#mineAway button", "Change or cancel"); lists.mine = [rec({ dates: ["2026-10-21"], changes: now.changes.concat(now.changes) })]; await p.click("#tab-away"); await p.click("#tab-mine"); s = p.text("#mineAway"); assert.ok(!p.$(".aw-edit") && s.includes("Wed 21 Oct") && s.includes("changed since you opened it"), s);
});
t("the relief team's Edit of one that changed meanwhile closes and says so", async () => {
  const lists = { every: [rec()] }; const p = await home(TEAM, { hash: "#inbox", answer: c => c.url === AWAY && c.method === "GET" ? ok({ absences: lists.every }) : c.url.endsWith("/cancel") ? { status: 400, data: { error: "Made-up: it has changed.", stale: true } } : null });
  await p.click('tr[data-row="w1"] [data-in="edit"]'); await p.click('.in-edit [data-aw="cancel"]'); await p.click('.in-edit [data-aw="cancel-go"]'); assert.ok(!p.$(".in-edit") && p.text(".in-said").includes("Made-up: it has changed."));
  await p.click('tr[data-row="w1"] [data-in="edit"]'); lists.every = [rec({ changes: [{ at: "2026-10-13T07:20:00+08:00", by: QUIN, why: "" }] })]; await p.click('[data-in="reload"]'); assert.ok(!p.$(".in-edit") && p.text(".in-said").includes("changed since you opened it"), p.text("#inBox"));
});
t("a leave with a gap behind it starts from its days to come", async () => {
  const dates = ["2026-10-08", "2026-10-19", "2026-10-20", "2026-10-21"]; const p = await home(EAS, { mine: [rec({ dates })] }); await p.click("#mineAway button", "Change or cancel"); assert.deepStrictEqual([p.$('[data-rc="first"]').value, p.$('[data-rc="last"]').value], ["2026-10-19", "2026-10-21"]);
});
t("while it is on its way nothing can be typed over", async () => {
  let give; const wait = new Promise(f => { give = f; }); const p = await home(EAS, { hash: "#away", answer: c => c.method === "POST" && c.url === AWAY ? wait : null }); await p.click(p.send()); assert.ok(p.$("#awForm").disabled); give(ok(rec())); await p.settle(); assert.ok(!p.$("#awForm").disabled);
});
const LESSON = { key: "k1", date: TODAY, p: 2, n: 1, start: "09:00", end: "09:30", classes: ["1C"], subject: "Science", group: "", room: "R1", others: [], stopped: "" };
const lessonsAre = (lessons, nothing) => c => c.url.startsWith("/api/relief/lessons") ? ok({ lessons, periods: [], duties: {}, nothing }) : null;
const TEACHER = { eas: false, away_self: false, name: EVE, ro: QUIN, away_for: [], ask_for: [], can_staff: false };
t("a teacher with nothing to cover sends an absence with no relief, from Ask for relief", async () => {
  const p = await home(TEACHER, { hash: "#ask", answer: lessonsAre([], true) }); assert.ok(p.text("#pane-ask").includes("You have no lessons then, so no relief will be arranged."), p.text("#pane-ask"));
  assert.strictEqual(p.text('[data-a="send"]'), "Send"); await p.change("#askReasonPick", "Other"); await p.type("#askWhy", "Made up"); await p.click('[data-a="send"]');
  assert.deepStrictEqual(p.posts(), [[AWAY, { dates: [TODAY], periods: null, reason: "Other", reason_text: "Made up", reporting_officer: QUIN, remarks: "" }]]);
  assert.ok(p.text("#askSend").includes("Sent. No relief will be arranged."), p.text("#askSend"));
});
t("a lesson with a co-teacher there: no relief, unless it is asked for anyway", async () => {
  const p = await home(TEACHER, { hash: "#ask", answer: lessonsAre([Object.assign({}, LESSON, { others: [PIA] })], true) }); assert.ok(p.text("#askSend").includes("No lesson needs covering then") && p.text('[data-a="send"]') === "Send", p.text("#askSend"));
  const any = p.all("#askLessonList button").find(b => /anyway/.test(b.textContent)); assert.ok(any, p.text("#askLessonList")); await p.click(any); assert.strictEqual(p.text('[data-a="send"]'), "Send to the relief team"); await p.click('[data-a="send"]'); assert.strictEqual(p.posts()[0][0], "/api/relief/absences");
});
t("with a lesson to cover it is a relief request, as ever", async () => {
  const p = await home(TEACHER, { hash: "#ask", answer: lessonsAre([LESSON], false) }); assert.strictEqual(p.text('[data-a="send"]'), "Send to the relief team"); await p.click('[data-a="send"]'); assert.strictEqual(p.posts()[0][0], "/api/relief/absences");
});
t("a leader who teaches nothing has the EAS form as their own", async () => {
  const p = await home(Object.assign({}, TEACHER, { away_self: true }), { hash: "#away" }); assert.deepStrictEqual(p.tabs(), ["My absences", "Ask for relief", "Submit absence", "Reliefs I'm covering"], "Ask for relief too: a duty at an exam needs it"); assert.ok(!p.$("#awFor") && !p.send().disabled);
});
t("lessons that came up are said on All Relief Requests and on the card", async () => {
  const w = rec({ teacher: EVE, by: EVE, taught: true, needs: ["2026-10-14"] }), q = await home(TEAM, { hash: "#inbox", every: [w] }), row = q.text("#pane-inbox tbody"); assert.ok(row.includes("Has lessons now, no relief asked for: ") && !row.includes("Koh EAS") && !row.includes("No relief needed"), row);
  const p = await home(TEACHER, { mine: [w] }); assert.ok(p.text("#mineAway").includes("Cancel this and ask for relief."), p.text("#mineAway"));
});
t("planning for somebody with nothing to cover", async () => {
  const p = await home(Object.assign({}, TEAM, { name: QUIN }), { hash: "#plan", answer: lessonsAre([], true) }); await p.click(`#plWho [data-pp="pick"][data-name="${OLA}"]`); assert.ok(p.text("#pane-plan").includes("so no relief will be arranged"), p.text("#pane-plan")); await p.click('[data-pl="send"]');
  assert.strictEqual(p.posts()[0][0], AWAY); assert.strictEqual(p.posts()[0][1].teacher, OLA); assert.ok(p.text("#plSend").includes("Sent. No relief will be arranged."), p.text("#plSend"));
});

run(all);
