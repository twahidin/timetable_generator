// Plain-assert tests for the Exam planner page as a whole (static/plan.html with plan.js, exam-board.js): node tests/plan_page.test.js.
// The page's own HTML and scripts run in tests/dom.js against answers written here. Made-up names only.
const assert = require("assert");
const { open, later, run, read } = require("./dom.js");
const same = assert.deepStrictEqual, MON = "2026-10-05", EXAM = "ab12cd34", ok = data => ({ status: 200, data }), no = (status, error) => ({ status, data: { error } });
const START = { enabled: true, levels: ["Sec 3", "Sec 4"], classes: [{ name: "3A", level: "Sec 3" }, { name: "4A", level: "Sec 4" }], missing: [], exams: [{ id: EXAM, name: "Mid-Year", status: "Draft" }, { id: "ff00ff00", name: "CT 2", status: "Withdrawn" }] };
const TODO = [{ key: "what", title: "Exam, levels, dates", state: "done", text: "Mid-Year", link: `/exams/${EXAM}#when` }, { key: "papers", title: "Papers and times", state: "todo", text: "No papers yet.", link: `/exams/${EXAM}#papers` }];
const boardOf = o => Object.assign({ exam: { id: EXAM, name: "Mid-Year", kind: "exam", status: "Draft", rev: 1, start: MON, end: MON, link: `/exams/${EXAM}` }, levels: ["Sec 3"], days: [{ date: MON, nice: "Mon 5 Oct", school: true, outside: false, levels: ["Sec 3"], whole: true, window: ["07:40", "16:20"], starts: ["08:00", "10:30"] }],
  papers: [{ id: "p1", label: "Sec 3 English", level: "Sec 3", subject: "English", paper: "", minutes: 60, date: MON, start: "08:00", end: "09:00", suggested: false, makeup: false, together: "", count: 60, colour: "", why: "" }], waiting: {}, wishes: [], together: [], starts: ["08:00", "10:30"], checks: { errors: [], warnings: [] },
  can: { change: true, draft: true, why_change: "", why_draft: "" }, undo: null, draft: { state: "none", text: "" }, todo: TODO }, o);
const talkOf = o => Object.assign({ lines: [], working: false, progress: "", exam: null, checklist: [], missing: [], can: { say: true, list: true, stop: false, why: "" }, last: 0 }, o);
const ONIT = { id: EXAM, name: "Mid-Year", status: "Draft", link: `/exams/${EXAM}` };

async function page(o = {}) {
  const kept = {}; if (o.kept) kept["plan.talk"] = JSON.stringify(o.kept);
  const p = open("plan.html", { search: o.search || "", server: call => {
    const got = p.answer && p.answer(call); if (got) return got;
    const u = call.url.split("?")[0];
    if (u === "/api/plan/start") return p.start.status ? p.start : ok(p.start);
    if (u === "/api/plan/exams") return ok({ exam: EXAM });
    if (u.endsWith("/spots/p1")) return ok({ spots: [] });
    if (u.startsWith("/api/plan/exams/")) return p.board.status ? p.board : ok(p.board);
    if (u === "/api/plan/talks") return ok({ id: "T1", view: p.talk });
    if (call.method === "DELETE") return ok({ ok: true });
    return p.talk.status ? p.talk : ok(p.talk);
  }, more: { sessionStorage: { getItem: k => (k in kept ? kept[k] : null), setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; } } } });
  Object.assign(p, { start: START, board: boardOf(), talk: talkOf(), kept }, o.with);
  p.document.elementFromPoint = () => null; p.window.scrollBy = () => {}; p.window.innerHeight = 800; p.window.innerWidth = o.wide || 1200; p.window.confirm = () => true;
  p.run(...[...read("plan.html").matchAll(/<script src="\/static\/([\w-]+\.js)"/g)].map(m => m[1]).filter(f => f !== "topbar.js"));
  await p.settle();
  p.sent = () => p.calls.filter(c => c.method !== "GET").map(c => [c.method, c.url.split("?")[0].replace("/api/plan/", ""), c.body]);
  p.boards = () => p.calls.filter(c => c.url.endsWith("/board")).length;
  p.talkKept = () => (kept["plan.talk"] ? JSON.parse(kept["plan.talk"]) : null);
  return p;
}
const T = [];
const t = (name, f) => T.push([name, f]);

t("the start: two cards and Carry on; without an AI only the form and Carry on", async () => {
  const p = await page(); for (const s of ["Answer a few questions", "Fill it in myself", "Carry on", "Mid-Year", "Withdrawn"]) assert(p.text("#main").includes(s), s);
  same(p.all("#main a").map(a => a.getAttribute("href")).filter(h => h.startsWith("/plan")), [`/plan?exam=${EXAM}`, "/plan?exam=ff00ff00"]); same(p.sent(), []);
  const q = await page({ with: { start: Object.assign({}, START, { enabled: false }) } }); assert(!q.text("#main").includes("Answer a few questions") && q.text("#main").includes("Fill it in myself") && q.text("#main").includes("Carry on")); assert(!q.$("#box"));
});
t("what is missing is said, and stops both cards", async () => {
  const p = await page({ with: { start: Object.assign({}, START, { missing: [{ text: "No timetable is published yet.", link: "/", stops: true }] }) } }); assert(p.text("#main").includes("No timetable is published yet.")); assert(!p.$("#box") && !p.$("#nf-name"));
});
t("Fill it in myself makes the exam and opens its calendar", async () => {
  const p = await page(); await p.type("#nf-name", "Mid-Year"); await p.change("#nf-kind", "test"); await p.change('[name="nf-level"][value="Sec 3"]', true); await p.change("#nf-start", MON); await p.change("#nf-end", MON); await p.click("#nf-go");
  same(p.sent(), [["POST", "exams", { kind: "test", name: "Mid-Year", levels: ["Sec 3"], classes: [], start: MON, end: MON }]]); same(p.location.href, `/plan?exam=${EXAM}`);
});
t("a refused form says why and keeps what was typed", async () => {
  const p = await page(); p.answer = c => c.method === "POST" ? no(400, "Say when it starts and ends.") : null; await p.type("#nf-name", "Mid-Year"); await p.change('[name="nf-class"][value="4A"]', true); await p.click("#nf-go");
  same(p.sent()[0][2].classes, ["4A"]); assert(p.text("#nf-msg").includes("Say when it starts and ends.")); same([p.find("#nf-name").value, p.find("#nf-go").disabled, p.location.href], ["Mid-Year", false, ""]);
});
t("an exam's address opens its calendar with the chat beside it, and starts no talk by looking", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); assert(p.$('#board [data-p="p1"]')); assert(p.$("#box")); same(p.sent(), []); assert(/Still to do/.test(p.text("#todo")) && p.text("#todo").includes("No papers yet.")); assert(p.text("#board").includes("Mid-Year")); same(p.document.title, "Mid-Year · Exam planner"); assert(!p.$("#todo").open, "folded while there is a chat");
});
t("without an AI there is no chat, and Still to do is open", async () => {
  const p = await page({ search: `?exam=${EXAM}`, with: { start: Object.assign({}, START, { enabled: false }) } }); assert(!p.$("#box") && !p.$("#chat")); assert(p.$("#todo").open && p.text("#todo").includes("Papers and times")); const h = p.$("#main").innerHTML; assert(h.indexOf('id="boardside"') < h.indexOf('id="todo"'), "the start times and wishes come first");
});
t("the first message opens the talk on that exam and says it", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); p.talk = talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "Move English" }], last: 1 }); await p.type("#box", "Move English"); await p.click("#send");
  same(p.sent(), [["POST", "talks", { exam: EXAM }], ["POST", "talks/T1/say", { text: "Move English", after: 0 }]]); same(p.talkKept(), { id: "T1", exam: EXAM }); same(p.location.hash, "", "the address stays"); assert(p.text("#log").includes("Move English")); same(p.find("#box").value, "");
});
t("a talk that cannot start says why and keeps the words", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); p.answer = c => c.url === "/api/plan/talks" ? no(400, "Plan with AI cannot start now.") : null; await p.type("#box", "Move English"); await p.click("#send"); await p.tick(100);
  assert(p.text("#alert").includes("cannot start now")); same(p.find("#box").value, "Move English"); assert(p.$('#board [data-p="p1"]')); same(p.sent().length, 1);
});
t("a list pasted first opens the talk too", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); await p.click("#pastelist"); await p.type("#pastetext", "English 1h"); await p.click("#readlist"); same(p.sent().map(x => x[1]), ["talks", "talks/T1/list"]);
});
t("this tab's talk opens again on its own exam only", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T7", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "Before the reload" }], last: 1 }) } }); assert(p.text("#log").includes("Before the reload")); assert(p.$('#board [data-p="p1"]'));
  const q = await page({ search: `?exam=${EXAM}`, kept: { id: "T7", exam: "ff00ff00" } }); assert(!q.calls.some(c => c.url.includes("/talks/T7")));
});
t("a talk with no exam yet: when it starts one, its calendar and its address come up", async () => {
  const p = await page(); await p.click("#main button", "Plan an exam"); same(p.sent(), [["POST", "talks", {}], ["POST", "talks/T1/say", { text: "Plan an exam", after: 0 }]]); same(p.talkKept(), { id: "T1", exam: null }); assert(!p.$('#board [data-p]'));
  p.talk = talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "Sec 3, 5 Oct" }, { n: 2, kind: "did", text: "Started Mid-Year", step: "s1", undo: true }], last: 2 }); await p.type("#box", "Sec 3, 5 Oct"); await p.click("#send");
  assert(p.$('#board [data-p="p1"]')); assert(p.text("#log").includes("Started Mid-Year")); same(p.talkKept(), { id: "T1", exam: EXAM }); same(p.location.hash, `/plan?exam=${EXAM}`);
});
t("each step of the talk reads the calendar again, and a talk with no step does not", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, last: 0 }) } }), first = p.boards();
  p.talk = talkOf({ exam: ONIT, lines: [{ n: 1, kind: "ai", text: "Which paper?" }], last: 1 }); await p.type("#box", "Hello"); await p.click("#send"); same(p.boards(), first);
  p.talk = talkOf({ exam: ONIT, lines: [{ n: 2, kind: "did", text: "Moved it", step: "s1", undo: true }], last: 2 }); await p.type("#box", "Move it"); await p.click("#send"); same(p.boards(), first + 1);
  p.talk = talkOf({ exam: ONIT, lines: [{ n: 2, kind: "did", text: "Moved it", step: "s1", undo: false }], last: 2 }); await p.click("#log button", "Take it back"); same(p.boards(), first + 2);
});
t("a change by hand brings Still to do and the talk up to date, and leaves the focus alone", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [{ n: 1, kind: "did", text: "Moved it", step: "s1", undo: true }], last: 1 }), board: boardOf({ undo: "Moved it" }) } });
  p.board = boardOf({ todo: [{ key: "papers", title: "Papers and times", state: "done", text: "1 paper", link: "" }] }); p.talk = talkOf({ exam: ONIT, lines: [{ n: 1, kind: "did", text: "Moved it", step: "s1", undo: false }], last: 1 });
  await p.click('[data-eb="undo"]'); await p.tick(10); assert(p.text("#todo").includes("1 paper")); assert(p.text("#log").includes("Taken back")); assert(p.focus().id !== "box"); const n = p.calls.length; await p.tick(20000); same(p.calls.length, n, "read once");
});
t("a talk that is lost leaves the calendar, and the next message starts another", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT }) } }); p.answer = c => c.url.includes("/talks/T1") ? no(410, "This talk was lost when the app restarted. Your exam is safe: press Carry on.") : null;
  await p.type("#box", "Hello"); await p.click("#send"); await p.tick(100); assert(p.$('#board [data-p="p1"]')); assert(p.text("#chat").includes("Your exam is safe")); same(p.talkKept(), null); same(p.find("#box").value, "Hello"); p.answer = null; await p.click("#send"); same(p.sent().slice(-2).map(x => x[1]), ["talks", "talks/T1/say"]);
});
t("New talk closes the talk and keeps the calendar", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "Old words" }], last: 1 }) } }); await p.click("#newtalk"); same(p.sent(), [["DELETE", "talks/T1", undefined]]); assert(!p.text("#log").includes("Old words")); assert(p.$('#board [data-p="p1"]')); same(p.talkKept(), null);
});
t("an exam that may not change has its calendar to read and no chat", async () => {
  const p = await page({ search: `?exam=${EXAM}`, with: { board: boardOf({ can: { change: false, draft: false, why_change: "This exam is on the main site.", why_draft: "x" } }) } }); assert(p.text("#board").includes("on the main site")); assert(p.$("#chat").hidden);
});
t("an exam that is gone says so, with the way back", async () => {
  const p = await page({ search: "?exam=zz", with: { board: no(400, "That exam is not there any more.") } }); assert(p.text("#board").includes("That exam is not there any more.")); assert(p.$('#board a[href="/plan"]')); assert(p.$("#chat").hidden);
});
t("the AI taken off the server while the page is open: the calendar stays", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); p.answer = c => c.url.startsWith("/api/plan/talks") ? no(404, "Plan with AI is not set up on this server.") : null; await p.type("#box", "Hello"); await p.click("#send"); assert(p.$('#board [data-p="p1"]')); assert(!p.$("#box")); assert(p.text("#main").includes("Plan with AI is not set up on this server."));
});
t("on a phone the chat is folded", async () => { const p = await page({ search: `?exam=${EXAM}`, wide: 390 }); assert(!p.$("#chat").open); assert((await page({ search: `?exam=${EXAM}` })).$("#chat").open); });
t("coming back to the page reads the calendar again", async () => { const p = await page({ search: `?exam=${EXAM}` }), n = p.boards(); await p.show(false); await p.show(true); same(p.boards(), n + 1); });
t("a script tag in any answer is only words", async () => {
  const BAD = "<script>alert(1)</script>", p = await page({ with: { start: { enabled: true, levels: [BAD], classes: [{ name: BAD, level: BAD }], missing: [{ text: BAD, link: "javascript:x", stops: false }], exams: [{ id: BAD, name: BAD, status: BAD }] } } }); same(p.all("script").length, 0); assert(p.text("#main").includes(BAD));
  const q = await page({ search: `?exam=${EXAM}`, with: { board: boardOf({ todo: [{ key: BAD, title: BAD, state: BAD, text: BAD, link: BAD }] }) } }); same(q.all("script").length, 0);
});
run(T);
