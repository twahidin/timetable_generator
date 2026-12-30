// Plain-assert tests for the relief team's Planned Relief Assignments page (static/relief-ahead.js): run with `node tests/relief_ahead.test.js`.
// The page's script runs, with the real relief-form.js, in a small stand-in for the page, against an /api/relief/ahead answer written here.
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const read = f => fs.readFileSync(path.join(__dirname, "..", "static", f), "utf8");
const TODAY = "2026-10-12";
const SAM = "Mr Sam Tan", MAYA = "Ms Maya Lee", EVE = "Ms Evelyn Koh", TEAM = "Mr Hugo Ong";
const counts = more => Object.assign({ need: 0, waiting: 0, approved: 0, unsent: 0, held: 0, acknowledged: 0, change: 0, nobody: 0, open: 0 }, more);
const row = more => Object.assign({ id: "a1", ckey: "k5", key: "k5", split: false, absent: EVE, classes: ["1A"], subject: "Science", group: "", room: "R1", p: 5, n: 2, start: "10:30", end: "11:30", work_set: true,
  state: "approved", pick: { who: SAM, by: "team", reason: "Chosen by the relief team." }, approved: { by: TEAM, at: "2026-10-12T07:15:00+08:00" }, ack: null, change: null, stopped: "", duty: "", out: "sent", goes_at: null, sent_out: null, planned_by: "", away: false }, more);
const dayOf = (date, rows, c) => ({ date, away: new Set(rows.map(r => r.absent)).size, counts: counts(Object.assign({ need: rows.length }, c)), rows });

/* the page, opened on this answer; the stand-in records each URL asked and each call of go and showDay */
async function open(answer, span = "weeks") {
  const els = {}, on = {}, urls = [], shows = [], gos = [];
  const el = id => els[id] || (els[id] = { innerHTML: "", querySelector: () => null });
  const pane = { innerHTML: "", contains: x => !!x && x.inPane, querySelector: s => (s[0] === "#" ? el(s.slice(1)) : { focus: () => focusLog.push(s) }), addEventListener: (k, f) => { on[k] = f; } };
  const focusLog = [], doc = { querySelector: q => (q === "#tab-today" ? { focus: () => focusLog.push("#tab-today") } : null), activeElement: null };
  const window = {}, ctx = vm.createContext({ window, document: doc });
  vm.runInContext(read("relief-form.js"), ctx);
  const RF = window.ReliefForm;
  RF.setToday(TODAY);
  let tab = null;
  const p = { answer, doc, focusLog, urls, shows, gos, html: () => el("ahBox").innerHTML };
  window.Relief = { me: { can_team: true }, cur: "ahead", tab: (name, mod) => { assert.strictEqual(name, "ahead"); tab = mod; }, plural: (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`, say: m => (m ? RF.esc(m.text) : ""), json: (method, body) => ({ method, body }),
    api: async url => { urls.push(url); const a = await (typeof p.answer === "function" ? p.answer(url) : p.answer); return a.ok === false ? a : { ok: true, data: a }; },
    go: n => gos.push(n), showDay: d => shows.push(d) };
  vm.runInContext(read("relief-ahead.js"), ctx);
  const settle = () => new Promise(f => setImmediate(f));
  p.press = async (attrs) => { const b = { dataset: attrs, disabled: false }; on.click({ target: { closest: () => b } }); await settle(); };
  p.shown = async () => { tab.shown(pane); await settle(); };
  tab.init(pane);
  await settle();
  return p;
}
const answer = (days, more) => Object.assign({ as_of: "2026-10-12T09:00:00+08:00", span: "weeks", until: "2026-10-26", days }, more);
const flat = s => s.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");

let n = 0; const all = []; const t = (name, f) => all.push([name, f]);

t("a day's heading counts teachers, lessons and what waits", async () => {
  const two = dayOf("2026-10-13", [row({ state: "waiting", approved: null, out: null }), row({ ckey: "k2", p: 1, n: 1, state: "open", pick: null, approved: null, out: null })], { waiting: 1, open: 1 });
  const done = dayOf("2026-10-14", [row({ state: "acknowledged", ack: { by: SAM, at: "2026-10-12T08:00:00+08:00" } })], { acknowledged: 1 });
  const p = await open(answer([two, done])), html = p.html(), text = flat(html);
  assert.ok(html.includes("Tue 13 Oct") && text.includes("1 teacher away · 2 lessons") && text.includes("1 waiting for you") && text.includes("1 no relief teacher yet"), text);
  assert.ok(text.includes("Wed 14 Oct") && text.includes("1 teacher away · 1 lesson") && text.includes("all approved"), text);
  assert.strictEqual(text.split("all approved").length, 2, "only the day with nothing left says all approved");
  assert.ok(text.includes("Planned Relief Assignments") && text.includes("Every relief on the school days after today, up to Mon 26 Oct · as of Mon 12 Oct, 09:00"), text);
  assert.ok(html.includes('data-ah="open" data-date="2026-10-13"') && html.includes('data-ah="open" data-date="2026-10-14"'));
});
t("the chip for approved and not yet sent out, and no all approved while any is unsent", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row({ out: "unsent" })], { unsent: 1 })])), text = flat(p.html());
  assert.ok(text.includes("1 approved, not sent out") && !text.includes("all approved"), text);
});
t("a relief teacher who is no longer free is marked, under their name and on the day's heading", async () => {
  const w = `${SAM} is no longer free then: change it`;
  const p = await open(answer([dayOf("2026-10-13", [row({ stale: true, warn: w }), row({ ckey: "k2", state: "acknowledged" })])])), html = p.html(), text = flat(html);
  assert.ok(html.includes(`<div class="td-warn">${w}</div>`) && text.includes("1 no longer free") && !text.includes("all approved"), text);
  const c = { why: "x", at: "2026-10-12T08:00:00+08:00", pick: { who: MAYA }, stale: true };
  assert.ok(flat((await open(answer([dayOf("2026-10-13", [row({ state: "change", change: c })])]))).html()).includes(`${MAYA} is no longer free then`));
  const q = flat((await open(answer([dayOf("2026-10-13", [row()])]))).html()); assert.ok(!q.includes("no longer free") && q.includes("all approved"), q);
});
t("each status reads as Today says it", async () => {
  const days = [dayOf("2026-10-13", [
    row({ ckey: "a", state: "open", pick: null, approved: null, out: null }),
    row({ ckey: "b", state: "waiting", approved: null, out: null }),
    row({ ckey: "c", out: "unsent" }),
    row({ ckey: "d", out: "held", goes_at: "2026-10-14T06:45:00+08:00" }),
    row({ ckey: "e", out: "held", goes_at: null }),
    row({ ckey: "f", out: "sent" }),
    row({ ckey: "g", state: "acknowledged", ack: { by: SAM, at: "2026-10-12T08:00:00+08:00" } }),
    row({ ckey: "h", state: "change", change: { why: "A talk", at: "2026-10-12T08:00:00+08:00", pick: null, stale: false } }),
    row({ ckey: "i", state: "stopped", pick: null, approved: null, out: null, stopped: "1A are on an exam" }),
    row({ ckey: "j", state: "cancelled", pick: null, approved: null, out: null }),
  ])];
  const text = flat((await open(answer(days))).html());
  for (const s of ["No relief teacher yet", "Waiting for you", "Approved · not sent out", "Approved · will be sent Wed 14 Oct, 06:45", "Approved · sent out", "✓ Acknowledged", "Asked to change", "Not happening", "1A are on an exam"])
    assert.ok(text.includes(s), s + " | " + text);
  assert.ok(!text.includes("stopped"), "the reason is shown, never the bare word | " + text);
  assert.strictEqual(text.split("Approved · sent out").length - 1, 1, "only a sent one reads as sent out");
  assert.strictEqual(text.split("Approved · not sent out").length - 1, 2, "a held one with no goes_at reads as Today reads it");
});
t("the time, lesson, room and the relief teacher's planner are written", async () => {
  const text = flat((await open(answer([dayOf("2026-10-13", [row({ planned_by: TEAM })])]))).html());
  assert.ok(text.includes("P6–P7") && text.includes("10:30–11:30") && text.includes("1A Science") && text.includes("R1") && text.includes(EVE) && text.includes(SAM) && text.includes(`Planned by ${TEAM}`), text);
});
t("a request to change shows the old name struck and the new pick", async () => {
  const c = { why: "A talk", at: "2026-10-12T08:00:00+08:00", pick: { who: MAYA, by: "ai", reason: "x" }, stale: false };
  const html = (await open(answer([dayOf("2026-10-13", [row({ state: "change", change: c })])]))).html();
  assert.ok(html.includes('<s class="muted">Mr Sam Tan</s>') && html.includes("New pick: Ms Maya Lee"), html);
});
t("This term asks the server for the term", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  assert.strictEqual(p.urls[0], "/api/relief/ahead?span=weeks");
  await p.press({ ah: "span", v: "term" });
  assert.strictEqual(p.urls[p.urls.length - 1], "/api/relief/ahead?span=term");
  const btn = p.html().match(/<button[^>]*data-v="term"[^>]*>/)[0], other = p.html().match(/<button[^>]*data-v="weeks"[^>]*>/)[0];
  assert.ok(btn.includes('aria-pressed="true"') && other.includes('aria-pressed="false"'), btn + other);
  assert.ok(flat(p.html()).includes("Next 2 weeks") && flat(p.html()).includes("This term"));
});
t("Open this day hands the date to Today", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  await p.press({ ah: "open", date: "2026-10-13" });
  assert.deepStrictEqual(p.shows, ["2026-10-13"]);
});
t("a stopped lesson with no reason has no small line", async () => {
  const text = flat((await open(answer([dayOf("2026-10-13", [row({ state: "stopped", pick: null, approved: null, out: null, stopped: "" })])]))).html());
  assert.ok(text.includes("Not happening") && !text.includes("stopped"), text);
});
t("a backup for an exam duty or event says which duty, as Today does", async () => {
  const html = (await open(answer([dayOf("2026-10-13", [row({ duty: "Invigilating: Sec 3 End-of-Year Exam", state: "waiting", approved: null, out: null }), row({ ckey: "z", duty: "" })])]))).html();
  assert.ok(flat(html).includes("(Invigilating: Sec 3 End-of-Year Exam)"), html);
  assert.strictEqual(html.split("Invigilating").length - 1, 1, "a row with no duty has no line");
  const bad = (await open(answer([dayOf("2026-10-13", [row({ duty: "<b>x</b>" })])]))).html();
  assert.ok(!bad.includes("<b>x") && bad.includes("&lt;b&gt;x"), bad);
});
t("a day with requests to change has a chip for them", async () => {
  const c = { why: "A talk", at: "2026-10-12T08:00:00+08:00", pick: null, stale: false };
  const text = flat((await open(answer([dayOf("2026-10-13", [row({ state: "change", change: c }), row({ ckey: "q", state: "change", change: c })], { change: 2 }), dayOf("2026-10-14", [row()], { approved: 1 })]))).html());
  assert.ok(text.includes("2 asked to change") && text.split("asked to change").length === 2 && !text.includes("all approved asked"), text);
});
t("the line under the heading says how far the list reaches", async () => {
  const text = flat((await open(answer([dayOf("2026-10-13", [row()])], { until: "2026-10-26" }))).html());
  assert.ok(text.includes("Every relief on the school days after today, up to Mon 26 Oct · as of Mon 12 Oct, 09:00"), text);
  for (const until of [undefined, null, "", "soon", "26/10/2026"]) {
    const t2 = flat((await open(answer([dayOf("2026-10-13", [row()])], { until }))).html());
    assert.ok(t2.includes("Every relief on the school days after today · as of Mon 12 Oct, 09:00") && !t2.includes("up to"), String(until) + " | " + t2);
  }
});
t("Open this day names its date, and the focus goes to the Today tab", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])])), html = p.html();
  assert.ok(html.includes('aria-label="Open Tue 13 Oct on Today&#39;s Relief Assignments"'), html);
  p.focusLog.length = 0;
  await p.press({ ah: "open", date: "2026-10-13" });
  assert.deepStrictEqual(p.shows, ["2026-10-13"]); assert.deepStrictEqual(p.focusLog, ["#tab-today"]);   /* the stand-in's document gives #tab-today a focus() that is logged */
});
t("Refresh and showing the tab read again", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  await p.press({ ah: "reload" }); await p.shown();
  assert.strictEqual(p.urls.length, 3);
});
t("nothing of a name is written into the page as markup", async () => {
  const r = row({ absent: "<b>x</b>", pick: { who: "<i>y</i>", by: "team", reason: "" }, planned_by: "<u>z</u>", subject: "<em>w</em>", room: "<q>r</q>" });
  const html = (await open(answer([dayOf("2026-10-13", [r, row({ state: "change", absent: "<b>x</b>", change: { why: "", at: "", pick: { who: "<i>n</i>" }, stale: false } })])]))).html();
  for (const bad of ["<b>x", "<i>y", "<u>z", "<em>w", "<q>r", "<i>n"]) assert.ok(!html.includes(bad), bad + " | " + html);
  assert.ok(html.includes("&lt;b&gt;x"));
});
t("an empty answer says so for each span", async () => {
  const p = await open(answer([]));
  assert.ok(flat(p.html()).includes("No relief on the school days after today."), p.html());
  p.answer = answer([], { span: "term" });
  await p.press({ ah: "span", v: "term" });
  assert.ok(flat(p.html()).includes("No relief for the rest of the term.") && !flat(p.html()).includes("after today."), p.html());
});
t("the first read says Loading… under the controls", async () => {
  const p = await open(() => new Promise(() => {})), html = p.html();
  assert.ok(html.includes("Loading…") && html.includes("Planned Relief Assignments") && html.includes('data-v="term"') && html.includes('data-ah="reload" disabled>Reading…'), html);
});
t("a later read keeps the old list and Refresh reads Reading… and is off", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  let release; p.answer = () => new Promise(f => { release = f; });
  const again = p.press({ ah: "reload" });
  const html = p.html();
  assert.ok(html.includes("Tue 13 Oct") && !html.includes("Loading…") && html.includes('data-ah="reload" disabled>Reading…'), html);
  release(answer([dayOf("2026-10-14", [row()])])); await again; await new Promise(f => setImmediate(f));
  assert.ok(p.html().includes("Wed 14 Oct") && p.html().includes(">Refresh<") && !p.html().includes("disabled"), p.html());
});
t("a failed read shows the server's sentence and Try again", async () => {
  const p = await open({ ok: false, error: "Only the relief team can open this.", status: 403 });
  const html = p.html();
  assert.ok(html.includes("Only the relief team can open this.") && html.includes("Try again") && html.includes('data-ah="reload"') && html.includes('data-v="term"') && html.includes("<h2>Planned Relief Assignments</h2>"), html);
  p.answer = answer([dayOf("2026-10-13", [row()])]);
  await p.press({ ah: "reload" });
  assert.ok(!p.html().includes("Try again") && p.html().includes("Tue 13 Oct"), p.html());
});
t("a failed Refresh keeps the last list under the sentence", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  p.answer = { ok: false, error: "Could not reach the server.", status: 0 };
  await p.press({ ah: "reload" });
  const html = p.html();
  assert.ok(html.includes("Could not reach the server.") && html.includes("Try again") && html.includes("Tue 13 Oct"), html);
  assert.ok(html.indexOf("Try again") < html.indexOf("Tue 13 Oct"));
});
t("when two reads are out, the last asked one's answer stays", async () => {
  const p = await open(answer([]));
  const waits = []; p.answer = () => new Promise(f => waits.push(f));
  const one = p.press({ ah: "reload" }), two = p.press({ ah: "reload" });
  waits[1](answer([dayOf("2026-10-14", [row()])])); await two;
  waits[0](answer([dayOf("2026-10-13", [row()])])); await one; await new Promise(f => setImmediate(f));
  assert.ok(p.html().includes("Wed 14 Oct") && !p.html().includes("Tue 13 Oct"), p.html());
});
t("an answer with no days, and a day with no rows, do not throw", async () => {
  const p = await open({ as_of: "2026-10-12T09:00:00+08:00", span: "weeks" });
  assert.ok(flat(p.html()).includes("No relief on the school days after today."), p.html());
  const q = await open(answer([{ date: "2026-10-13", away: 0, counts: counts() }]));
  assert.ok(q.html().includes("Tue 13 Oct") && flat(q.html()).includes("0 teachers away · 0 lessons"), q.html());
});
t("the lessons of a day are counts.need, not every row", async () => {
  const d = dayOf("2026-10-13", [row(), row({ ckey: "z", state: "stopped", stopped: "x", pick: null, out: null })]); d.counts.need = 1;
  assert.ok(flat((await open(answer([d]))).html()).includes("1 lesson") && !flat((await open(answer([d]))).html()).includes("2 lessons"));
});
t("the focus stays on Refresh and on the span button after their reads", async () => {
  const p = await open(answer([dayOf("2026-10-13", [row()])]));
  p.focusLog.length = 0;
  await p.press({ ah: "reload" });
  assert.deepStrictEqual(p.focusLog, ['[data-ah="reload"]']);
  p.focusLog.length = 0;
  await p.press({ ah: "span", v: "term" });
  assert.deepStrictEqual(p.focusLog, ['[data-ah="span"][data-v="term"]']);
  p.focusLog.length = 0; p.doc.activeElement = { inPane: true, dataset: { ah: "reload" } };   /* a read started by showing the tab */
  await p.shown();
  assert.deepStrictEqual(p.focusLog, ['[data-ah="reload"]']);
  p.focusLog.length = 0; p.doc.activeElement = { inPane: false, dataset: { ah: "reload" } };
  await p.shown();
  assert.deepStrictEqual(p.focusLog, [], "focus elsewhere is left alone");
});
t("every day's table has the one fixed layout", async () => {
  const html = (await open(answer([dayOf("2026-10-13", [row()]), dayOf("2026-10-14", [row()])]))).html();
  assert.strictEqual(html.split('<table class="rtable ah">').length - 1, 2);
  assert.ok(/table\.ah\{[^}]*table-layout:fixed[^}]*min-width:640px/.test(fs.readFileSync(path.join(__dirname, "..", "static", "relief.html"), "utf8")));
});

/* ---------------------------------------------------------------- a head assigns, on the Relief page itself (tests/dom.js) */
const dom = require("./dom.js"), GRACE = "Ms Grace Wong", D13 = "2026-10-13", KEY = "2026-10-13/Even Tue/5/2/1A/Science/";
const ok = data => ({ status: 200, data }), refused = error => ({ status: 400, data: { error } });
const LIST = { groups: [{ title: "Teaches Science", people: [SAM, MAYA].map(name => ({ name, depts: ["Science"], subjects: [], today: 0 })) }], teaching: [], busy: [] };
const BOTH = { groups: [{ title: "Teaches Science", people: [{ name: SAM, classes: ["2A"], subject: "Science", room: "R2" }] }], left: [] };
const openRow = more => row(Object.assign({ key: KEY, ckey: KEY, state: "open", pick: null, approved: null, out: null, assign: "choose", own: false }, more));
async function head(rows, me) {
  const p = dom.open("relief.html", { now: "2026-10-12T09:00:00+08:00", hash: "#ahead", server: c => {
    if (c.url === "/api/relief/me") return ok(Object.assign({ name: GRACE, depts: [], published: true, today: TODAY, can_team: false, can_view: true, can_plan: true }, me));
    if (c.url.startsWith("/api/relief/ahead")) return typeof p.list === "function" ? p.list(c) : ok(answer([dayOf(D13, p.list)]));
    if (c.url.startsWith("/api/relief/free")) return p.free;
    if (c.url.startsWith("/api/relief/combine")) return ok(BOTH);
    if (c.method === "PUT") return typeof p.put === "function" ? p.put(c) : p.put;
    return ok(c.url === "/api/relief/people" ? [] : { absences: [], covers: [], lessons: [], periods: [] });
  } });
  p.list = rows; p.free = ok(LIST); p.put = ok({});
  p.run("relief-form.js", "relief.js", "relief-day.js", "relief-plan.js", "relief-ahead.js");
  await p.settle();
  p.labels = () => p.all("#pane-ahead table button").map(b => p.text(b));
  p.puts = () => p.calls.filter(c => c.method === "PUT").map(c => [c.url, c.body]);
  p.reads = () => p.calls.filter(c => c.url.startsWith("/api/relief/ahead")).length;
  p.said = () => p.all("#pane-ahead table .msg").map(e => p.text(e));
  p.choose = name => p.click(p.all('#pane-ahead [data-pl="choose"]').find(b => b.dataset.name === name));
  return p;
}
const URL = `/api/relief/absences/a1/lessons/${encodeURIComponent(KEY)}/relief`;

t("a head has Assign and Combine where they may choose, Change and Take off on their own choice, nothing elsewhere; the team has none", async () => {
  assert.deepStrictEqual((await head([openRow()])).labels(), ["Assign", "Combine"]);
  assert.deepStrictEqual((await head([row({ assign: "change", planned_by: GRACE })])).labels(), ["Change", "Combine", "Take off"]);
  assert.deepStrictEqual((await head([openRow({ assign: null })])).labels(), []); assert.deepStrictEqual((await head([openRow()], { can_team: true })).labels(), []);
});
t("whom a relief waits for: the relief team, for a head", async () => {
  const p = await head([openRow({ state: "waiting", pick: { who: SAM, by: "ai", reason: "x" } })]); assert.ok(p.text("#pane-ahead").includes("Waiting for the relief team") && !p.text("#pane-ahead").includes("for you"));
});
t("Assign asks who is free, under the day's table, and Choose saves that name once; the list is read again", async () => {
  const p = await head([openRow()]); await p.click("#pane-ahead button", "Assign");
  assert.ok(p.calls.some(c => c.url === `/api/relief/free?absent=${encodeURIComponent(EVE)}&key=${encodeURIComponent(KEY)}`)); assert.strictEqual(p.find("#pane-ahead .pl-list").closest("table"), null, "a phone reaches every button");
  assert.strictEqual(p.text(p.focus()), "Close the list");
  const wait = dom.later(); p.put = wait.answer; const n = p.reads(); await p.choose(SAM); assert.ok(p.all('#pane-ahead [data-pl="choose"]').every(b => b.disabled)); await p.choose(SAM); await p.choose(MAYA);
  p.list = [row({ key: KEY, ckey: KEY, assign: "change", planned_by: GRACE })]; wait.give(200, {}); await p.settle();
  assert.deepStrictEqual(p.puts(), [[URL, { relief: SAM }]]); assert.strictEqual(p.reads(), n + 1); assert.strictEqual(p.all("#pane-ahead .pl-list").length, 0);
  assert.deepStrictEqual(p.said(), [`${SAM} is assigned. They are told at the usual time.`]); assert.deepStrictEqual(p.labels(), ["Change", "Combine", "Take off"]); assert.strictEqual(p.text(p.focus()), "Change");
});
t("the person the app picked can be chosen too", async () => {
  const p = await head([openRow({ state: "waiting", pick: { who: SAM, by: "ai", reason: "x" } })]); await p.click("#pane-ahead button", "Assign"); await p.choose(SAM); assert.deepStrictEqual(p.puts(), [[URL, { relief: SAM }]]);
});
t("Combine sends that it is combined; Take off sends nobody", async () => {
  const p = await head([row({ key: KEY, ckey: KEY, assign: "change", planned_by: GRACE })]); await p.click("#pane-ahead button", "Combine"); assert.ok(p.calls.some(c => c.url.startsWith("/api/relief/combine?absent="))); await p.choose(SAM);
  await p.click("#pane-ahead button", "Take off"); assert.deepStrictEqual(p.puts(), [[URL, { relief: SAM, combine: true }], [URL, { relief: null }]]); assert.deepStrictEqual(p.said(), ["Taken off. Nobody is assigned now."]);
});
t("a lesson the AI waits for says from when it picks", async () => {
  const ai_from = "2026-10-12T19:00:00+08:00", p = await head([openRow({ ai_from }), row({ id: "a2", state: "change", ai_from, change: { why: "x", at: ai_from, pick: null } }), openRow({ id: "a3", ai_from: null })]);
  assert.strictEqual(p.text("#pane-ahead").split("The AI picks from Mon 12 Oct, 19:00").length - 1, 2);
});
/* the two heads of a department: My department, and NTL */
const CHOSEN = { heads_for: ["Science"] }, NTL_URL = "/api/relief/absences/a1/ntl", mineRow = more => openRow(Object.assign({ mine: true, may_ntl: true, ntl: null }, more));
const LEFT = { by: "Ms Ruth Goh", at: "2026-10-12T09:00:00+08:00" };
t("a chosen head opens on My department; anybody else sees no switch", async () => {
  const p = await head([mineRow(), openRow({ id: "a2", absent: MAYA, assign: null, mine: false })], CHOSEN), on = () => p.all('[data-ah="who"]').filter(b => b.getAttribute("aria-pressed") === "true").map(b => p.text(b));
  assert.deepStrictEqual(p.all('[data-ah="who"]').map(b => p.text(b)), ["My department", "Whole school"]); assert.deepStrictEqual(on(), ["My department"]);
  assert.ok(p.text("#pane-ahead").includes("1 teacher away · 1 lesson") && !p.text("#pane-ahead table").includes(MAYA), p.text("#pane-ahead"));
  await p.click('[data-ah="who"][data-v="all"]'); assert.deepStrictEqual(on(), ["Whole school"]); assert.ok(p.text("#pane-ahead table").includes(MAYA)); assert.deepStrictEqual(p.labels(), ["Assign", "Combine", "NTL"], "nothing on another department's row");
  assert.strictEqual((await head([openRow()])).all('[data-ah="who"]').length, 0); assert.strictEqual((await head([mineRow()], { can_team: true, heads_for: ["Science"] })).all('[data-ah="who"][data-v="all"][aria-pressed="true"]').length, 1, "the relief team opens on everybody");
});
t("an empty My department says so", async () => {
  const p = await head([openRow({ assign: null, mine: false })], CHOSEN); assert.ok(p.text("#pane-ahead").includes("Nobody in your department needs relief on these days.") && p.all("#pane-ahead table").length === 0);
});
t("NTL on a row, and Take NTL off", async () => {
  const p = await head([mineRow({ ai_from: "2026-10-12T19:00:00+08:00" })], CHOSEN); assert.ok(p.text("#pane-ahead table").includes("The AI picks from"));
  p.list = [mineRow({ ntl: LEFT })]; await p.click("#pane-ahead table button", "NTL"); assert.deepStrictEqual(p.puts(), [[NTL_URL, { keys: [KEY], on: true }]]); assert.deepStrictEqual(p.said(), ["Left to the relief team."]);
  assert.ok(p.text("#pane-ahead table").includes("NTL: left to the relief team by Ms Ruth Goh") && !p.text("#pane-ahead table").includes("The AI picks from")); assert.deepStrictEqual(p.labels(), ["Assign", "Combine", "Take NTL off"]); assert.strictEqual(p.text(p.focus()), "Take NTL off");
  p.list = [mineRow()]; await p.click("#pane-ahead table button", "Take NTL off"); assert.deepStrictEqual(p.puts()[1], [NTL_URL, { keys: [KEY], on: false }]); assert.deepStrictEqual(p.labels(), ["Assign", "Combine", "NTL"]);
});
t("NTL for a whole request, with two or more lessons to deal with", async () => {
  const two = [mineRow(), mineRow({ key: "k2", ckey: "k2", p: 1 }), mineRow({ key: "k3", ckey: "k3", p: 8, ntl: LEFT }), mineRow({ id: "a2", key: "x", ckey: "x", absent: MAYA })], p = await head(two, CHOSEN), all = () => p.all('[data-ah="ntl-all"]');
  assert.deepStrictEqual(all().map(b => p.text(b)), [`NTL for all 2 of ${EVE}'s lessons`]); p.list = two.map(r => (r.id === "a1" ? Object.assign({}, r, { ntl: LEFT }) : r)); await p.click(all()[0]);
  assert.deepStrictEqual(p.puts(), [[NTL_URL, { keys: [KEY, "k2"], on: true }]]); assert.strictEqual(all().length, 0); assert.ok(p.text("#pane-ahead").includes(`${EVE}'s 2 lessons are left to the relief team.`));
});
t("a refused NTL is said on its row; a split lesson has NTL alone", async () => {
  const p = await head([mineRow({ assign: null, split: true })], CHOSEN); assert.deepStrictEqual(p.labels(), ["NTL"]); p.put = refused("This lesson's relief is approved already: ask the relief team to change it."); await p.click("#pane-ahead table button", "NTL");
  assert.deepStrictEqual(p.said(), ["This lesson's relief is approved already: ask the relief team to change it."]);
});
t("a refusal is said as it is, and the list is read again", async () => {
  const p = await head([openRow()]); await p.click("#pane-ahead button", "Assign"); const n = p.reads(); p.put = refused("This lesson's relief is approved already: ask the relief team to change it."); p.list = [row({ key: KEY, ckey: KEY, assign: null })];
  await p.choose(SAM); assert.strictEqual(p.reads(), n + 1); assert.deepStrictEqual(p.said(), ["This lesson's relief is approved already: ask the relief team to change it."]); assert.strictEqual(p.all("#pane-ahead .pl-list").length, 0);
});
t("a refusal whose lesson has left the list is said above it, until the list is read again", async () => {
  const DAY_OF = "Only the relief team chooses on the day itself: ask them.", p = await head([openRow()]); await p.click("#pane-ahead button", "Assign"); p.put = refused(DAY_OF); p.list = () => ok(answer([]));
  await p.choose(SAM); assert.ok(p.text("#pane-ahead").includes(`1A Science, P6–P7, Tue 13 Oct: ${DAY_OF}`), p.text("#pane-ahead"));
  await p.click('[data-ah="span"][data-v="term"]'); assert.ok(!p.text("#pane-ahead").includes(DAY_OF));
});
t("a refusal on a lesson still open brings who is free now", async () => {
  const p = await head([openRow()]); await p.click("#pane-ahead button", "Assign"); p.put = refused(`${SAM} is not free for 1A Science then.`); p.free = ok({ groups: [{ title: "x", people: [{ name: MAYA, today: 0 }] }], teaching: [], busy: [] });
  await p.choose(SAM); assert.deepStrictEqual(p.said(), [`${SAM} is not free for 1A Science then.`]); assert.deepStrictEqual(p.all('#pane-ahead [data-pl="choose"]').map(b => b.dataset.name), [MAYA]);
});
t("another span chosen while a save is on its way: the newest list stays", async () => {
  const p = await head([openRow()]); await p.click("#pane-ahead button", "Assign"); const wait = dom.later(); p.put = wait.answer; await p.choose(SAM);
  p.list = c => ok(answer([dayOf(c.url.endsWith("term") ? "2026-11-02" : D13, [row({ assign: null })])])); await p.click('[data-ah="span"][data-v="term"]'); wait.give(200, {}); await p.settle();
  assert.ok(p.text("#pane-ahead").includes("Mon 2 Nov") && !p.text("#pane-ahead").includes("Tue 13 Oct")); assert.strictEqual(p.puts().length, 1); assert.strictEqual(p.all("#pane-ahead .pl-list").length, 0);
});
t("who is free answered after the list was closed is dropped; one that fails can be tried again", async () => {
  const p = await head([openRow()]), wait = dom.later(); p.free = wait.answer; await p.click("#pane-ahead button", "Assign"); await p.click('#pane-ahead [data-pl="close"]'); wait.give(200, LIST); await p.settle(); assert.strictEqual(p.all("#pane-ahead .pl-list").length, 0); assert.strictEqual(p.text(p.focus()), "Assign");
  p.free = refused("Try again."); await p.click("#pane-ahead button", "Assign"); assert.ok(p.text("#pane-ahead .pl-list").includes("Try again.")); p.free = ok(LIST); await p.click('#pane-ahead .pl-list [data-pl="free"]'); assert.strictEqual(p.all('#pane-ahead [data-pl="choose"]').length, 2);
});

(async () => {
  for (const [name, f] of all) {
    try { await f(); n++; } catch (e) { console.error("FAIL", name); throw e; }
  }
  console.log(`${n} relief Planned Relief Assignments tests passed`);
})().catch(e => { console.error(e); process.exit(1); });
