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
  }, more: { FormData, sessionStorage: { getItem: k => (k in kept ? kept[k] : null), setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; } } } });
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

t("the start: three cards and Carry on; without an AI only the form and Carry on", async () => {
  const p = await page(); same(p.all("#main h2").map(h => p.text(h)), ["Start from a document", "Answer a few questions", "Fill it in myself", "Carry on"]); for (const s of ["PDF, Word or Excel. Not a photo or a scan.", "Answer a few questions", "Fill it in myself", "Carry on", "Mid-Year", "Withdrawn"]) assert(p.text("#main").includes(s), s);
  same(p.all("#main a").map(a => a.getAttribute("href")).filter(h => h.startsWith("/plan")), [`/plan?exam=${EXAM}`, "/plan?exam=ff00ff00"]); same(p.sent(), []);
  const q = await page({ with: { start: Object.assign({}, START, { enabled: false }) } }); assert(!q.text("#main").includes("Answer a few questions") && !q.text("#main").includes("Start from a document") && !q.$("#file") && q.text("#main").includes("Fill it in myself") && q.text("#main").includes("Carry on")); assert(!q.$("#box"));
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
const PDF = () => new File(["%PDF"], "rough.pdf"), JPG = () => new File(["x"], "photo.jpg"), DOCS = "Give a PDF, Word or Excel file, or paste the list.";
const READING = talkOf({ lines: [{ n: 1, kind: "me", text: "Gave the file rough.pdf." }], working: true, progress: "Reading the document: 80 of 214 lines", can: { say: false, list: false, stop: true, why: "" }, last: 1 });
t("a PDF dropped on the card opens a talk and is sent; while it is read, how far it is and Stop", async () => {
  const p = await page(); p.answer = c => c.url.startsWith("/api/plan/talks/T1/list") ? ok(READING) : null; const over = await p.drag("dragover", "#drop"); assert(over.defaultPrevented && p.$("#drop").classList.contains("over")); await p.drag("dragleave", "#drop"); assert(!p.$("#drop").classList.contains("over"));
  const e = await p.drag("drop", "#drop", [PDF()]); assert(e.defaultPrevented); same(p.sent().map(x => x.slice(0, 2)), [["POST", "talks"], ["POST", "talks/T1/list"]]); same(p.sent()[1][2].get("file").name, "rough.pdf"); same(p.talkKept(), { id: "T1", exam: null });
  same(p.text("#progress"), "Reading the document: 80 of 214 lines"); assert(!p.$("#stop").hidden); assert(p.text("#log").includes("Gave the file rough.pdf."));
});
t("a picture, or two files, are not sent and it says why, on the card and in the chat", async () => {
  const p = await page(); await p.drag("drop", "#drop", [JPG()]); await p.tick(100); same(p.sent(), []); same(p.text("#docalert"), DOCS); await p.drag("drop", "#drop", [PDF(), PDF()]); await p.tick(100); same(p.sent(), []); same(p.text("#docalert"), "Give one file at a time.");
  const q = await page({ search: `?exam=${EXAM}` }); await q.give("#file", JPG()); await q.tick(100); same(q.sent(), []); same(q.text("#alert"), DOCS);
});
t("a file is chosen with the keyboard too, and its box takes the three kinds", async () => {
  const p = await page(); same(p.$("#file").getAttribute("accept"), ".pdf,.docx,.xlsx"); await p.click("#main button", "Choose a file"); same(p.pressed.length, 1); await p.give("#file", PDF()); same(p.sent().map(x => x[1]), ["talks", "talks/T1/list"]);
});
t("the text pasted on the card opens a talk; refused, it is kept for another try", async () => {
  const p = await page(); await p.click("#main button", "Paste the text"); await p.click("#readlist"); await p.tick(100); same(p.sent(), []); same(p.text("#docalert"), "Paste the list, or give a PDF, Word or Excel file.");
  p.answer = c => c.url.includes("/T1/list") ? no(400, "Too long.") : null; await p.type("#pastetext", "Sec 3 English 1h"); await p.click("#readlist"); await p.tick(100); same(p.sent().slice(-1), [["POST", "talks/T1/list", { text: "Sec 3 English 1h", after: 0 }]]); same([p.find("#pastetext").value, p.$("#pastebox").hidden, p.text("#alert")], ["Sec 3 English 1h", false, "Too long."]);
  p.answer = null; await p.click("#readlist"); same([p.find("#pastetext").value, p.$("#pastebox").hidden], ["", true]);
});
t("no talk can be opened: the card says why, and its buttons work again", async () => {
  const p = await page(); p.answer = c => c.url === "/api/plan/talks" ? no(400, "Plan with AI cannot start now.") : null; await p.drag("drop", "#drop", [PDF()]); await p.tick(100); same(p.text("#docalert"), "Plan with AI cannot start now."); assert(!p.find("#main button", "Choose a file").disabled); same(p.sent().length, 1);
});
t("a file dropped on the chat is sent; beside it nothing happens and the page stays; while the AI works it waits", async () => {
  const p = await page({ search: `?exam=${EXAM}` }); const e = await p.drag("drop", "#board", [PDF()]); assert(e.defaultPrevented, "the browser does not open it"); same(p.sent(), []); const words = await p.drag("drop", "#box", [], ["text/plain"]); assert(!words.defaultPrevented, "words dragged into the box are the browser's");
  p.answer = c => c.url.startsWith("/api/plan/talks/T1/list") ? ok(Object.assign({}, READING, { exam: ONIT })) : null; await p.drag("drop", "#log", [PDF()]); same(p.sent().map(x => x[1]), ["talks", "talks/T1/list"]); await p.drag("drop", "#log", [PDF()]); await p.tick(100); same(p.sent().length, 2); same(p.text("#alert"), "Wait for the answer, or press Stop.");
});
t("a document that starts an exam brings up its calendar once, with the talk beside it and open on a phone", async () => {
  const p = await page({ wide: 390 }); p.answer = c => c.url.startsWith("/api/plan/talks/T1/list") ? ok(READING) : null; await p.drag("drop", "#drop", [PDF()]); same(p.location.hash, ""); p.eval("globalThis.moved = []; history.replaceState = (a, b, to) => moved.push(to);");
  p.talk = Object.assign({}, READING, { exam: ONIT, lines: [{ n: 2, kind: "did", text: "Started the exam Mid-Year", step: "s1", undo: null }], last: 2 }); await p.tick(1000); p.talk = Object.assign({}, p.talk, { lines: [{ n: 3, kind: "list", text: "26 papers are in." }], last: 3 }); await p.tick(1000);
  same(JSON.parse(p.eval("JSON.stringify(moved)")), [`/plan?exam=${EXAM}`]); assert(p.$('#board [data-p="p1"]')); assert(p.text("#log").includes("Gave the file") && p.text("#log").includes("26 papers are in.")); assert(p.$("#chat").open, "its questions are in sight"); same(p.talkKept(), { id: "T1", exam: EXAM });
});
t("what came last is in sight, or the first question that waits when it just came, also when the calendar comes up", async () => {
  const ASK = (n, q) => ({ n, kind: "ask", q, ask: "ab" + n, text: q, buttons: ["Yes", "No"] }), did = n => ({ n, kind: "did", text: "Put 3 papers in", step: null, undo: null }), at = p => { const log = p.$("#log"); return log.scrollTop === log.scrollHeight ? "end" : log.kids.filter(k => k.tag)[log.scrollTop / 100].dataset.n; };
  p_: { const p = await page(); p.answer = c => c.url.startsWith("/api/plan/talks/T1/list") ? ok(Object.assign({}, READING, { lines: [1, 2, 3].map(n => ({ n, kind: "sys", text: "x" })), last: 3 })) : null; await p.drag("drop", "#drop", [PDF()]); same(at(p), "end");
    p.talk = talkOf({ exam: ONIT, lines: [did(4), ASK(5, "words"), ASK(6, "dates"), { n: 7, kind: "unused", text: "Not used", left: [] }], last: 7 }); const was = [1, 2, 3].map(n => ({ n, kind: "sys", text: "x" })); p.answer = c => c.url.endsWith("after=0") || c.method === "POST" ? ok(Object.assign({}, p.talk, { lines: was.concat(p.talk.lines) })) : null; await p.tick(1000); same(at(p), "5");
    p.talk.lines = [did(4), Object.assign(ASK(5, "words"), { ask: null, buttons: [] }), p.talk.lines[2], p.talk.lines[3], Object.assign(did(8), { step: "s1", undo: true })]; await p.click(p.all("#log button")[0]); same(at(p), "6", "one answered: on to the next");
    p.talk.lines = p.talk.lines.slice(0, 4).concat(Object.assign(did(8), { step: "s1", undo: false }), did(9)); await p.click("#log button", "Take it back"); same(at(p), "end", "anything else: its own line"); }
  const q = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [did(1), ASK(2, "dates"), { n: 3, kind: "me", text: "Move Art" }, { n: 4, kind: "ai", text: "Where to?" }], last: 4 }) } }); same(at(q), "end", "a question left behind is not gone back to");
});
t("the settled question's buttons send its own id and the answer, and go after it", async () => {
  const Q = { n: 1, kind: "ask", q: "dates", ask: "ab12", text: "Are those settled, or may they move?", buttons: ["Settled", "They may move"] }, p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [Q], last: 1 }) } });
  p.talk = talkOf({ exam: ONIT, lines: [Object.assign({}, Q, { ask: null, buttons: [] })], last: 1 }); await p.click("#log button", "They may move"); same(p.sent(), [["POST", "talks/T1/ask/ab12", { answer: "no", after: 0 }]]); same(p.all("#log button").length, 0); assert(p.text("#log").includes("may they move?"));
});
t("a script tag in any answer is only words", async () => {
  const BAD = "<script>alert(1)</script>", p = await page({ with: { start: { enabled: true, levels: [BAD], classes: [{ name: BAD, level: BAD }], missing: [{ text: BAD, link: "javascript:x", stops: false }], exams: [{ id: BAD, name: BAD, status: BAD }] } } }); same(p.all("script").length, 0); assert(p.text("#main").includes(BAD));
  const q = await page({ search: `?exam=${EXAM}`, with: { board: boardOf({ todo: [{ key: BAD, title: BAD, state: BAD, text: BAD, link: BAD }] }) } }); same(q.all("script").length, 0);
});
t("the start of the exam taken back, then the right document: its calendar comes up, and the words typed stay", async () => {
  const DID = [{ n: 1, kind: "me", text: "Gave the file" }, { n: 2, kind: "did", text: "Started the exam", step: "s1", undo: true }];
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: DID, last: 2 }) } }); assert(p.$("#board")); await p.type("#box", "half a sentence");
  p.talk = talkOf({ lines: [DID[0], Object.assign({}, DID[1], { undo: false }), { n: 3, kind: "did", text: "Taken back" }], last: 3 }); p.board = no(400, "That exam is not there any more.");
  await p.click("#log button", "Take it back"); await p.tick(50);
  assert(!p.$("#board") && p.text("#log").includes("Taken back"), "the chat goes on alone"); same([p.find("#box").value, p.talkKept(), p.find("#addfile").disabled, p.location.hash], ["half a sentence", { id: "T1", exam: null }, false, "/plan"]);
  const NEW = { id: "99887766", name: "Right exam", status: "Draft", link: "/exams/99887766" }; p.answer = c => c.url.startsWith("/api/plan/exams/99887766") ? ok(boardOf({ exam: Object.assign({}, boardOf().exam, NEW) })) : null;
  p.talk = talkOf({ exam: NEW, lines: [{ n: 4, kind: "me", text: "again" }, { n: 5, kind: "did", text: "Started the exam Right exam", step: "s9", undo: true }], last: 5 }); await p.click("#send"); await p.tick(1500);
  assert(p.text("#board").includes("Right exam"), p.text("#main").slice(0, 200)); same([p.talkKept(), p.location.hash], [{ id: "T1", exam: "99887766" }, "/plan?exam=99887766"]);
});
t("a talk that is already on another exam brings that one up", async () => {
  const NEW = { id: "99887766", name: "Right exam", status: "Draft", link: "/exams/99887766" }, p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "x" }], last: 1 }) } });
  p.answer = c => c.url.startsWith("/api/plan/exams/99887766") ? ok(boardOf({ exam: Object.assign({}, boardOf().exam, NEW) })) : null; p.talk = talkOf({ exam: NEW, lines: [{ n: 2, kind: "me", text: "y" }], last: 2 }); await p.type("#box", "y"); await p.click("#send"); await p.tick(1500); assert(p.text("#board").includes("Right exam"));
});
t("an exam that someone else deleted: the chat says so alone, and New talk goes back to the start", async () => {
  const p = await page({ search: `?exam=${EXAM}`, kept: { id: "T1", exam: EXAM }, with: { talk: talkOf({ exam: ONIT, lines: [{ n: 1, kind: "me", text: "x" }], last: 1 }) } });
  p.talk = talkOf({ lines: [{ n: 2, kind: "me", text: "y" }, { n: 3, kind: "sys", text: "That exam is not there any more." }], last: 3 }); p.board = no(400, "That exam is not there any more."); await p.type("#box", "y"); await p.click("#send"); await p.tick(1500);
  assert(!p.$("#board") && p.text("#log").includes("That exam is not there any more.")); await p.click("#newtalk"); await p.tick(50); assert(p.text("#main").includes("Start from a document"), p.text("#main").slice(0, 200));
});
run(T);
