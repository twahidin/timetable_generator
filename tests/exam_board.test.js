// Plain-assert tests for the exam planner's calendar (static/exam-board-core.js, exam-board.js): node tests/exam_board.test.js. Made-up names only.
const assert = require("assert");
const { open, later, run, css } = require("./dom.js");
const C = require("../static/exam-board-core.js");
const MON = "2026-10-05", TUE = "2026-10-06", WED = "2026-10-07";
const BAD = `<script>alert("x")</script>`, same = assert.deepStrictEqual;
const copy = x => JSON.parse(JSON.stringify(x));

const paper = o => Object.assign({ id: "a", label: "Sec 3 English", level: "Sec 3", subject: "English", paper: "", minutes: 60, date: null, start: null, end: null, suggested: false, makeup: false, together: "", count: 60, colour: "", why: "" }, o);
const day = (date, nice, o) => Object.assign({ date, nice, school: true, outside: false, levels: ["Sec 3", "Sec 4"], whole: true, window: ["07:40", "16:20"], starts: ["08:00", "10:30"] }, o);
const view = o => Object.assign({
  exam: { id: "e1", name: "Mid-Year", kind: "exam", status: "Draft", rev: 3, start: MON, end: WED, link: "/exams/e1" }, levels: ["Sec 3", "Sec 4"],
  days: [day(MON, "Mon 5 Oct"), day(TUE, "Tue 6 Oct", { levels: ["Sec 4"] }), day(WED, "Wed 7 Oct", { school: false, starts: [] })],
  papers: [paper({ date: MON, start: "08:00", end: "09:00" }), paper({ id: "b", label: "Sec 4 Art", level: "Sec 4", subject: "Art", paper: "", date: MON, start: "10:30", end: "11:30", suggested: true }), paper({ id: "c", label: "Sec 3 History", subject: "History" }), paper({ id: "d", label: "Sec 4 Drama", level: "Sec 4", subject: "Drama", date: TUE })],
  waiting: {}, wishes: [], together: [], starts: ["08:00", "10:30"], checks: { errors: [], warnings: [] }, can: { change: true, draft: true, why_change: "", why_draft: "" }, undo: null, draft: { state: "none", text: "" } }, o);
const SPOTS = [{ date: MON, start: "08:00", colour: "red", why: "60 students have English then" }, { date: MON, start: "10:30", colour: "green", why: "" }, { date: TUE, start: "08:00", colour: "amber", why: "3 papers that day" }];

/* the calendar on a page of its own, against a server of this test */
async function board(v = view(), more = {}) {
  const p = open(null, { text: `<body><div id="side"></div><div id="panel"></div><div id="main"></div></body>`, server: call => {
    const got = p.answer && p.answer(call); if (got) return got;
    if (call.url.includes("/spots/")) return { status: 200, data: { spots: p.spots } };
    if (call.url.endsWith("/draft") && call.method === "GET") return { status: 200, data: p.view.draft };
    if (call.url.endsWith("/draft") || call.url.endsWith("/stop")) return { status: 200, data: p.view.draft = { state: "working", text: "" } };
    return { status: 200, data: p.view };
  } });
  Object.assign(p, { view: v, spots: SPOTS, changed: 0 }, more);
  p.document.elementFromPoint = () => p.under || null; p.window.scrollBy = () => {}; p.window.innerHeight = 800;
  p.run("schooltime.js", "exam-board-core.js", "exam-board.js");
  p.window.changed = () => { p.changed++; };
  p.eval(`ExamBoard.open(document.querySelector("#main"), "e1", { side: document.querySelector("#side"), panel: document.querySelector("#panel"), changed: () => window.changed() })`);
  await p.settle();
  p.posts = () => p.calls.filter(c => c.method === "POST").map(c => [c.url.replace("/api/plan/exams/e1/", ""), c.body]);
  p.at = (date, start, level) => p.find(`td[data-date="${date}"][data-start="${start}"][data-level="${level}"]`);
  p.fire = async (el, type, more2) => { const e = Object.assign({ type, target: el, pointerId: 1, pointerType: "mouse", button: 0, clientX: 0, clientY: 0, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } }, more2);
    for (const f of (p.document.on[type] || []).slice()) f(e); await p.settle(); return e; };
  p.drag = async (id, to, o = {}) => { await p.fire(p.find(`[data-p="${id}"]`), "pointerdown", o); p.under = to; await p.fire(to, "pointermove", Object.assign({ clientX: 50, clientY: 50 }, o)); await p.fire(to, "pointerup", Object.assign({ clientX: 50, clientY: 50 }, o)); };
  return p;
}
const T = [];
const t = (name, f) => T.push([name, f]);

// ---------------------------------------------------------------- the HTML
t("a card is in its own level and row and in no other", async () => {
  const p = await board();
  same(p.all("[data-p=\"a\"]").length, 1); assert(p.at(MON, "08:00", "Sec 3").querySelector("[data-p=\"a\"]")); assert(p.at(MON, "10:30", "Sec 4").querySelector("[data-p=\"b\"]"));
  same(p.text(p.at(MON, "08:00", "Sec 3")), "English8.00 to 9.00"); same(p.text(p.at(MON, "08:00", "Sec 4")), "");
});
t("only a suggested card is dashed, a make-up says so, and red and amber say why", () => {
  const is = (o, cls) => C.cardHTML(paper(o)).match(/class="([^"]*)"/)[1].split(" ").includes(cls);
  assert(is({ suggested: true }, "s") && !is({}, "s")); assert(C.cardHTML(paper({ suggested: true })).includes("suggested")); assert(C.cardHTML(paper({ makeup: true })).includes("make-up"));
  const h = C.cardHTML(paper({ colour: "red", why: "60 students at 13:00" })); assert(is({ colour: "red", why: "x" }, "red") && h.includes("60 students at 1.00") && h.includes("Clash")); assert(C.cardHTML(paper({ colour: "amber", why: "x" })).includes("Warning"));
});
t("every text of the server is escaped", () => {
  const v = view({ levels: [BAD], days: [day(MON, BAD, { levels: [BAD] })], papers: [paper({ id: BAD, label: BAD, level: BAD, subject: BAD, paper: BAD, date: MON, start: "08:00", end: "09:00", colour: "red", why: BAD, together: BAD }), paper({ id: "z", label: BAD, level: BAD, subject: BAD })],
    waiting: { z: { why: BAD, help: BAD } }, wishes: [{ id: BAD, text: BAD, must: true, none: true, broken: true }], together: [{ name: BAD, text: BAD }], starts: [BAD], checks: { errors: [BAD], warnings: [BAD] }, undo: BAD, draft: { state: "done", text: BAD },
    can: { change: true, draft: false, why_change: BAD, why_draft: BAD } });
  v.exam.name = v.exam.status = v.exam.link = BAD;
  const all = [C.gridHTML(v, BAD, [{ date: MON, start: "10:30", colour: "red", why: BAD }]), C.waitingHTML(v), C.sideHTML(v), C.panelHTML(v, BAD), C.panelHTML(v, "z"), C.barHTML(v, { note: BAD }), C.madeHTML(Object.assign({}, v, { made: { state: "made", made_at: "1" } }), { state: "made", made_at: "1", lines: [BAD], missing: [] }), C.madeHTML(v, { stop: true, missing: [{ text: BAD, link: BAD }] }), C.checksHTML(v)].concat(C.KINDS.map(([k]) => C.formHTML(v, { kind: k }))).join("");
  assert(!all.includes("<script"), all.match(/.{60}<script/)); assert(all.includes("&lt;script"));
});
t("days with no school are one grey line, and a level that does not sit is grey", () => {
  const h = C.gridHTML(view(), null, null); assert(/Wed 7 Oct[^]*?No school/.test(h)); assert(/class="off"[^>]*data-date="2026-10-06"[^>]*data-level="Sec 3"/.test(h), h); assert(!/class="off"[^>]*data-date="2026-10-05"/.test(h));
});
t("a paper with a date only is under its day, and one with neither is above the calendar with its reason", () => {
  const v = view({ waiting: { c: { why: "At all 2 starts its students have another paper.", help: "One more paper a day would make room." }, d: { why: "It does not fit.", help: "" } } }), w = C.waitingHTML(v), g = C.gridHTML(v, null, null);
  assert(w.includes("No time yet") && w.includes("data-p=\"c\"") && w.includes("One more paper a day would make room.") && !w.includes("data-p=\"d\"") && !w.includes("data-p=\"a\""));
  assert(/No start yet[^]*data-p="d"/.test(g) && g.includes("It does not fit.") && !g.includes("data-p=\"c\""));
  const none = C.waitingHTML(view({ papers: [] })); assert(none.includes("No papers yet") && none.includes("data-eb=\"fill\"") && none.includes("/exams/e1#papers")); assert(!C.waitingHTML(view({ papers: [], can: { change: false, draft: false } })).includes("<button")); same(C.waitingHTML(view({ papers: [paper({ date: MON, start: "08:00", end: "09:00" })] })), "");
});
t("places are only on days the level sits, each with its word as well as its colour", () => {
  const v = view(); same(C.targets(v, v.papers[0]).map(x => x.date + x.start), [MON + "08:00", MON + "10:30"]); same(C.targets(v, v.papers[1]).length, 4); same(C.targets(v, paper({ makeup: true })).length, 4);
  same(C.targets(view({ days: [day(MON, "x", { outside: true })] }), v.papers[1]), []);
  const g = C.gridHTML(v, "c", SPOTS); same((g.match(/data-spot=/g) || []).length, 2); assert(/class="spot red"[^>]*>[^]*?Clash[^]*?60 students have English then/.test(g)); assert(/class="spot green"[^>]*>[^]*?Fits/.test(g));
  assert(!C.gridHTML(v, "a", SPOTS).includes(`data-spot="${MON}|08:00"`), "not where it stands"); assert(C.gridHTML(v, "c", null).includes("data-spot"), "a place can be chosen before its colour is known");
});
t("a read-only calendar has nothing that changes anything", async () => {
  const p = await board(view({ can: { change: false, draft: false, why_change: "This exam is on the main site. Change it on the exam page.", why_draft: "x" }, wishes: [{ id: "w1", text: "Art: early", must: true, none: false, broken: false }], together: [{ name: "x", text: "y" }], undo: "Moved" }));
  assert(p.text("#main").includes("This exam is on the main site.")); await p.click("[data-p=\"b\"]"); assert(p.text("#panel").includes("Sec 4 Art"));
  same(p.all("[data-spot]").length, 0); same(p.all("button").filter(b => b.dataset.p === undefined && !["letgo"].includes(b.dataset.eb)).map(b => p.text(b)), []); await p.drag("a", p.at(MON, "10:30", "Sec 3")); same(p.posts(), []);
});

// ---------------------------------------------------------------- moving
t("press a card, then a place", async () => {
  const p = await board(); await p.click("[data-p=\"c\"]"); assert(p.text("#panel").includes("Sec 3 History")); same(p.all("[data-spot]").length, 2);
  p.view = copy(p.view); Object.assign(p.view.papers[2], { date: MON, start: "10:30", end: "11:30" }); p.view.undo = "Sec 3 History set";
  await p.click(`[data-spot="${MON}|10:30"]`); same(p.posts(), [["move", { id: "c", date: MON, start: "10:30", was: [null, null] }]]); assert(p.at(MON, "10:30", "Sec 3").querySelector("[data-p=\"c\"]")); same(p.changed, 1); same(p.all("[data-spot]").length, 0);
});
t("the card moves at once, and goes back with the sentence when the server refuses", async () => {
  const p = await board(), wait = later(); p.answer = c => c.url.endsWith("/move") ? wait.answer : null;
  await p.click("[data-p=\"b\"]"); await p.click(`[data-spot="${TUE}|08:00"]`);
  const el = p.at(TUE, "08:00", "Sec 4").querySelector("[data-p=\"b\"]"); assert(el && !el.classes().includes("s") && el.classes().includes("amber"), "solid now, with the place's colour");
  await p.drag("a", p.at(MON, "10:30", "Sec 3")); same(p.posts().length, 1);                      // one change at a time
  wait.give(400, { error: "That paper is odd." }); await p.settle(); assert(p.at(MON, "10:30", "Sec 4").querySelector("[data-p=\"b\"]").classes().includes("s")); assert(p.text("#main").includes("That paper is odd.")); same(p.changed, 0);
});
t("what someone else moved is read again", async () => {
  const p = await board(); p.answer = c => c.url.endsWith("/move") ? { status: 400, data: { error: "That paper was changed since you looked. Look again." } } : null;
  const reads = () => p.calls.filter(c => c.url.endsWith("/board")).length; same(reads(), 1); await p.click("[data-p=\"b\"]"); p.view = copy(p.view); Object.assign(p.view.papers[1], { start: "08:00", end: "09:00" });
  await p.click(`[data-spot="${TUE}|08:00"]`); same(reads(), 2); assert(p.at(MON, "08:00", "Sec 4").querySelector("[data-p=\"b\"]")); assert(p.text("#main").includes("Look again."));
});
t("a card is dragged with a mouse, by finger only once chosen, and nothing moves on a day its level does not sit", async () => {
  const p = await board(); await p.drag("b", p.at(TUE, "10:30", "Sec 3")); same(p.posts(), [["move", { id: "b", date: TUE, start: "10:30", was: [MON, "10:30"] }]]);            // the row counts, not the column
  await p.drag("a", p.at(TUE, "10:30", "Sec 4")); same(p.posts().length, 1); assert(p.text("#main").includes("Sec 3 does not sit on Tue 6 Oct."));
  const q = await board(), touch = { pointerType: "touch" }; await q.drag("b", q.at(TUE, "10:30", "Sec 4"), touch); same(q.posts(), []);
  await q.click("[data-p=\"b\"]"); await q.drag("b", q.at(TUE, "10:30", "Sec 4"), touch); same(q.posts().length, 1);
  const r = await board(); await r.fire(r.find("[data-p=\"b\"]"), "pointerdown"); r.under = r.at(TUE, "08:00", "Sec 4"); await r.fire(r.under, "pointermove", { clientX: 40 }); await r.fire(r.under, "keydown", { key: "Escape" }); await r.fire(r.under, "pointerup"); same(r.posts(), []);
});
t("while a card is dragged nothing on the calendar changes its size: its places are tinted, and the card in hand says what the place under it does", async () => {
  const p = await board(), wait = later(), grid = () => p.$("#eb-grid").innerHTML.replace(/ (class|data-word)="[^"]*"/g, ""), was = grid(), to = p.at(MON, "08:00", "Sec 4"); p.answer = c => c.url.includes("/spots/") ? wait.answer : null;
  await p.fire(p.find("[data-p=\"b\"]"), "pointerdown"); p.under = to; await p.fire(to, "pointermove", { clientX: 40 }); same(p.all("[data-spot]").length, 0); same(grid(), was); assert(p.at(TUE, "10:30", "Sec 4").classes().includes("to"));
  wait.give(200, { spots: SPOTS }); await p.settle(); same(grid(), was); assert(to.classes().includes("red")); same([to.dataset.word, p.at(MON, "10:30", "Sec 4").classes().includes("to")], ["Clash", false]);
  await p.fire(to, "pointermove", { clientX: 41 }); same(p.text(".eb-ghost"), "Sec 4 Art Clash: 60 students have English then"); await p.fire(to, "keydown", { key: "Escape" }); same([p.all(".to").length, p.all(".eb-ghost").length], [0, 0]);
});
t("what the document said of a paper is on its panel, and under No time yet", () => {
  const SAID = "The document says Tue 6 Oct, 8.00", v = view({ papers: [paper({ date: MON, start: "08:00", end: "09:00", suggested: true, rough: SAID }), paper({ id: "c", label: "Sec 3 History", subject: "History", rough: SAID }), paper({ id: "d", label: "Sec 4 Art", rough: "" })] });
  assert(C.panelHTML(v, "a").includes(`<p>${SAID}.</p>`) && !C.panelHTML(v, "d").includes("document")); same(C.waitingHTML(v).split(SAID).length, 2); assert(!C.cardHTML(v.papers[0]).includes("document"), "a card on the calendar keeps to its own time");
  const w = C.waitingHTML(view({ papers: [paper({ id: "c", rough: BAD })], waiting: { c: { why: "No room that day.", help: "" } } })); assert(w.includes("No room that day. &lt;script&gt;") && !w.includes("<script"));
});
t("a date in a sentence of the server is said as a day", () => { assert(C.cardHTML(paper({ colour: "red", why: "20 students on 2026-10-06." })).includes("on Tue 6 Oct.")); });
t("the click that ends a drag chooses nothing", async () => {
  const p = await board(); await p.drag("b", p.at(TUE, "10:30", "Sec 4")); await p.click("[data-p=\"a\"]"); same(p.all(".on").length, 0); await p.tick(400); await p.click("[data-p=\"a\"]"); same(p.all(".on").length, 1);
});
t("dropped above the calendar, a card loses its time", async () => {
  const p = await board(); await p.drag("b", p.$("#eb-tray")); same(p.posts(), [["move", { id: "b", date: null, start: null, was: [MON, "10:30"] }]]);
});
t("after any refusal the exam is read again and the sentence stays, also when the answer to a saved change was lost", async () => {
  const p = await board(view({ undo: "Sec 4 Art set" })), reads = () => p.calls.filter(c => c.url.endsWith("/board")).length; p.answer = c => c.url.endsWith("/undo") ? { status: 400, data: { error: "Nothing was taken back: Sec 4 Art changed since." } } : null;
  p.view = view({ undo: "The step before" }); Object.assign(p.view.papers[1], { start: "08:00", end: "09:00" }); await p.click("[data-eb=\"undo\"]");
  same(reads(), 2); assert(p.at(MON, "08:00", "Sec 4").querySelector("[data-p=\"b\"]")); assert(p.text("#main").includes("Nothing was taken back: Sec 4 Art changed since.") && p.$("#main").innerHTML.includes("The step before"));
  p.answer = c => c.url.endsWith("/move") ? { status: 502, data: {} } : null; await p.click("[data-p=\"b\"]"); p.view = copy(p.view); Object.assign(p.view.papers[1], { date: TUE, suggested: false }); await p.click(`[data-spot="${TUE}|08:00"]`);
  assert(p.at(TUE, "08:00", "Sec 4").querySelector("[data-p=\"b\"]"), "it was saved, and the calendar shows it");
});
t("a move says how the papers it takes along were seen", async () => {
  const v = view(); v.papers[0].together = v.papers[1].together = "Art"; const p = await board(v); await p.drag("b", p.at(TUE, "10:30", "Sec 4")); same(p.posts(), [["move", { id: "b", date: TUE, start: "10:30", was: [MON, "10:30"], others: { a: [MON, "08:00"] } }]]);
});
t("partners move along at once", async () => {
  const v = view(); v.papers[0].together = v.papers[1].together = "Art"; Object.assign(v.papers[1], { start: "08:00", end: "09:00" }); const p = await board(v); p.answer = c => c.url.endsWith("/move") ? later().answer : null;
  await p.click("[data-p=\"b\"]"); await p.click(`[data-spot="${MON}|10:30"]`); assert(p.at(MON, "10:30", "Sec 3").querySelector("[data-p=\"a\"]") && p.at(MON, "10:30", "Sec 4").querySelector("[data-p=\"b\"]"));
});
t("the panel: Agreed, an exact time, Take out, apart again, Esc", async () => {
  const v = view(); v.papers[1].together = "Art"; const p = await board(v); await p.click("[data-p=\"b\"]"); assert(p.text("#panel").includes("60 students"));
  await p.click("#panel button", "Agreed"); await p.change("#eb-date", TUE); await p.change("#eb-start", "09:15"); await p.click("#panel button", "Put it there");
  await p.click("[data-p=\"b\"]"); await p.change("#eb-date", MON); await p.change("#eb-start", ""); await p.click("#panel button", "Put it there"); await p.click("[data-p=\"b\"]"); await p.click("#panel button", "Take out"); await p.click("[data-p=\"b\"]"); await p.click("#panel button", "No longer together");
  same(p.posts(), [["agree", { ids: ["b"], was: [[MON, "10:30"]] }], ["move", { id: "b", date: TUE, start: "09:15", was: [MON, "10:30"] }], ["move", { id: "b", date: MON, start: null, was: [MON, "10:30"] }], ["move", { id: "b", date: null, start: null, was: [MON, "10:30"] }], ["together", { name: "Art" }]]);
  same(p.all(".on").length, 1); await p.key(p.document.body, "Escape"); same([p.all(".on").length, p.text("#panel")], [0, ""]);
});
t("the keyboard alone: Enter chooses, and the first place has the focus", async () => {
  const p = await board(), el = p.find("[data-p=\"c\"]"); el.focus(); await p.fire(el, "click", { detail: 0 }); assert(p.focus().dataset.spot, "on a place"); same(p.focus().getAttribute("aria-label"), "Sec 3 History, Mon 5 Oct, 8.00: Clash. 60 students have English then");
});
t("Undo is a button with the step's words, and Cmd+Z outside a text box", async () => {
  const p = await board(view({ undo: "Sec 4 Art moved" })); same(p.find("[data-eb=\"undo\"]").getAttribute("title"), "Sec 4 Art moved"); await p.click("[data-eb=\"undo\"]");
  await p.fire(p.document.body, "keydown", { key: "z", metaKey: true }); same(p.posts().map(x => x[0]), ["undo", "undo"]); await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "at"); await p.fire(p.find("#eb-time"), "keydown", { key: "z", metaKey: true }); await p.fire(p.document.body, "keydown", { key: "z", metaKey: true, shiftKey: true });
  same(p.posts().length, 2); same((await board()).find("[data-eb=\"undo\"]").disabled, true);
});

// ---------------------------------------------------------------- drafting
t("Draft the rest asks once a second, can be stopped, then says what it did", async () => {
  const p = await board(); await p.click("#main button", "Draft the rest"); same(p.posts(), [["draft", { another: false }]]); assert(p.text("#main").includes("Working out the times…"));
  await p.click("[data-p=\"a\"]"); same(p.all("[data-spot]").length, 0); await p.drag("a", p.at(MON, "10:30", "Sec 3")); same(p.posts().length, 1); assert(p.find("[data-eb=\"undo\"]").disabled);          // to read, not to change
  const asks = () => p.calls.filter(c => c.method === "GET" && c.url.endsWith("/draft")).length; await p.tick(2100); same(asks(), 2); await p.click("#main button", "Stop"); same(p.posts()[1][0], "draft/stop");
  p.view = copy(p.view); p.view.draft = { state: "done", text: "Gave 5 papers a time. 1 has none yet." }; await p.tick(1100); const n = asks(); await p.tick(5000); same(asks(), n);
  assert(p.text("#main").includes("Gave 5 papers a time. 1 has none yet. The app did not look at seats: you will know after Make.")); same(p.changed, 1); await p.click("#main button", "Try another"); same(p.posts()[2], ["draft", { another: true }]);
});
t("a draft that failed says so and is asked about no more", async () => {
  const p = await board(); await p.click("#main button", "Draft the rest"); p.view.draft = { state: "failed", text: "Stopped. Nothing was changed." }; await p.tick(1100); assert(p.text("#main").includes("Stopped. Nothing was changed.") && !p.text("#main").includes("seats: you")); const n = p.calls.length; await p.tick(9000); same(p.calls.length, n);
});
t("asking goes on after a reload, over a lost connection, and ends when the calendar is closed", async () => {
  const p = await board(view({ draft: { state: "working", text: "" } })), asks = () => p.calls.filter(c => c.method === "GET" && c.url.endsWith("/draft")).length; await p.tick(1100); same(asks(), 1);
  p.answer = c => new Error("nobody"); await p.tick(1100); await p.tick(3100); assert(asks() >= 3); p.answer = null; const n = asks(); p.eval("ExamBoard.close()"); await p.tick(9000); same(asks(), n);
});
t("Try another is there only after a draft with suggested times", () => {
  const has = v => C.barHTML(v, {}).includes("Try another"); assert(!has(view())); assert(has(view({ draft: { state: "done", text: "" } }))); assert(!has(view({ draft: { state: "failed", text: "" } }))); assert(!has(view({ draft: { state: "done", text: "" }, papers: [paper({ date: MON, start: "08:00", end: "09:00" })] })));
});
t("Draft is off with its reason", async () => {
  const p = await board(view({ can: { change: true, draft: false, why_change: "", why_draft: "The published timetable has no students yet." } })); assert(p.find("[data-eb=\"draft\"]").disabled); assert(p.text("#main").includes("The published timetable has no students yet."));
});
const CAME = { state: "made", made_at: "1", lines: ["60 seats given, 2 duties made.", "Hall on Mon 5 Oct, 08:00 to 09:00, is short of 1 invigilator."], missing: [], links: { plans: "/exams/e1#schedule", approval: "/exams/e1#approval" } };
t("Make is pressed by the bar, and what came out stands under it with the way on", async () => {
  const p = await board(); p.answer = c => c.url.endsWith("/make") ? { status: 200, data: Object.assign(copy(p.view), { made: CAME }) } : null; same(p.all(".eb-made").length, 0);
  await p.click("#main button", "Make seats and duties"); same(p.posts(), [["make", {}]]); const said = p.text("#eb-made"); assert(said.includes("60 seats given") && said.includes("short of 1 invigilator") && said.includes("8.00 to 9.00"), said); same(p.changed, 1);
  const h = p.$("#eb-made").innerHTML; assert(h.includes(`href="/exams/e1#schedule"`) && h.includes(`href="/exams/e1#approval"`) && h.includes("Seating plans and duties") && h.includes("Send for approval"));
  p.answer = null; p.view = copy(p.view); p.view.made = { state: "made", made_at: "1" }; await p.eval("ExamBoard.reload()"); await p.settle(); assert(p.text("#eb-made").includes("60 seats given"), "a read of the same Make keeps it");
  p.view = copy(p.view); p.view.made = { state: "stale", made_at: "1" }; await p.eval("ExamBoard.reload()"); await p.settle(); const now = p.text("#eb-made"); assert(now.includes("press Make again") && !now.includes("60 seats given") && !now.includes("Send for approval"), now);
});
t("what is missing for Make is said, each with the way to it, and ✕ puts it away", async () => {
  const p = await board(); p.answer = c => c.url.endsWith("/make") ? { status: 400, data: { error: "Choose the exam rooms and their seats first." } } : c.url.endsWith("/made") ? { status: 200, data: { state: "none", lines: [], links: {}, missing: [{ text: "Choose the exam rooms and their seats first.", link: "/exams/settings" }, { text: BAD, link: "//host/x" }] } } : null;
  await p.click("#main button", "Make seats and duties"); const h = p.$("#eb-made").innerHTML; assert(h.includes("Choose the exam rooms") && h.includes(`href="/exams/settings"`) && !h.includes("//host") && !h.includes(BAD), h); same(p.changed, 0); same(p.all("#eb-bar .bad").length, 0);
  await p.click("#eb-made button"); same(p.text("#eb-made"), "");
  p.answer = c => c.url.endsWith("/make") ? { status: 400, data: { error: "You cannot change this exam." } } : c.url.endsWith("/made") ? { status: 200, data: { state: "none", lines: [], links: {}, missing: [] } } : null;
  await p.click("#main button", "Make seats and duties"); assert(p.text("#eb-bar").includes("You cannot change this exam."));
});
t("what was missing goes when the calendar is read again, and an answer about an older Make is not shown", async () => {
  const p = await board(), lost = { state: "none", lines: [], links: {}, missing: [{ text: "Choose the exam rooms and their seats first.", link: "/exams/settings" }] };
  p.answer = c => c.url.endsWith("/make") ? { status: 400, data: { error: "Choose the exam rooms and their seats first." } } : c.url.endsWith("/made") ? { status: 200, data: lost } : null;
  await p.click("#main button", "Make seats and duties"); assert(p.text("#eb-made").includes("Choose the exam rooms")); await p.eval("ExamBoard.reload()"); await p.settle(); same(p.text("#eb-made"), "");
  const q = await board(view({ made: { state: "made", made_at: "1" } })); let free; const held = new Promise(f => { free = f; });
  q.answer = c => c.url.endsWith("/made") ? held.then(() => ({ status: 200, data: CAME })) : null; await q.click("#eb-made button", "What came out");
  q.view = copy(q.view); q.view.made = { state: "stale", made_at: "1" }; await q.eval("ExamBoard.reload()"); await q.settle(); free(); await q.settle();
  const now = q.text("#eb-made"); assert(now.includes("press Make again") && !now.includes("60 seats given") && !now.includes("Send for approval"), now);
});
t("an exam made before says so and what came out is read when asked; one that cannot be changed has no Make", async () => {
  const p = await board(view({ made: { state: "made", made_at: "1" } })); assert(p.text("#eb-made").includes("made") && !p.text("#eb-made").includes("60 seats")); same(p.calls.filter(c => c.url.endsWith("/made")).length, 0);
  p.answer = c => c.url.endsWith("/made") ? { status: 200, data: CAME } : null; await p.click("#eb-made button", "What came out"); assert(p.text("#eb-made").includes("60 seats given"));
  const ro = C.barHTML(view({ can: { change: false, draft: false, why_change: "Approved.", why_draft: "" } }), {}); assert(!ro.includes("Make seats")); assert(!C.madeHTML(view({ made: { state: "made", made_at: "1" }, can: { change: false, draft: false } }), null, false).includes("Send for approval"));
});
t("Make waits while something is being saved or worked out", async () => {
  assert(/data-eb="make"[^>]*disabled/.test(C.barHTML(view(), { busy: true })) && /data-eb="make"[^>]*disabled/.test(C.barHTML(view(), { working: true })) && !/data-eb="make"[^>]*disabled/.test(C.barHTML(view(), {})));
  const p = await board(), slow = later(); p.answer = c => c.url.endsWith("/make") ? slow.answer : null; await p.click("#main button", "Make seats and duties"); assert(p.text("#eb-bar").includes("Making the seats and duties") && p.find("[data-eb=\"make\"]").disabled);
});
t("All details leads to the exam page", () => { const h = C.barHTML(view(), {}); assert(h.includes(`href="/exams/e1"`) && h.includes("All details")); });

// ---------------------------------------------------------------- start times and wishes
t("each kind of wish sends exactly its own keys", () => {
  const v = view(), who = l => C.whos(v).find(x => x.label === l).key, W = { level: "Sec 3", subject: "", paper: "" }, A = { level: "", subject: "Art", paper: "" };
  const base = { who: who("Sec 3"), other: who("Art"), must: false, dates: [MON], weekdays: [4], date: TUE, time: "13:00", days: 2, ids: ["a", "b"] }, sent = (kind, o) => C.wishBody(Object.assign({}, base, { kind }, o), v);
  const add = w => ({ path: "wishes", body: { add: [Object.assign({ kind: "x", must: false, who: W }, w)] } });
  same(sent("notdays"), add({ kind: "days", only: false, dates: [MON], weekdays: [4] })); same(sent("onlydays", { must: true }), add({ kind: "days", must: true, only: true, dates: [MON], weekdays: [4] }));
  same(sent("before"), add({ kind: "before", date: TUE })); same(sent("after"), add({ kind: "after", date: TUE })); same(sent("early"), add({ kind: "early" })); same(sent("morning"), add({ kind: "start", rule: "morning" })); same(sent("afternoon"), add({ kind: "start", rule: "afternoon" }));
  same(sent("at"), add({ kind: "start", rule: "at", time: "13:00" })); same(sent("from"), add({ kind: "start", rule: "from", time: "13:00" })); same(sent("apart"), add({ kind: "apart", other: A, days: 2 })); same(sent("sameday"), add({ kind: "apart", other: A, days: 0 }));
  same(sent("together"), { path: "together", body: { ids: ["a", "b"] } }); same(C.KINDS.map(k => k[0]).sort(), ["after", "afternoon", "apart", "at", "before", "early", "from", "morning", "notdays", "onlydays", "sameday", "together"]);
  assert(sent("notdays", { dates: [], weekdays: [] }).error && sent("at", { time: "" }).error && sent("together", { ids: ["a"] }).error && sent("early", { who: "" }).error && sent("apart", { other: "gone" }).error && sent("before", { date: "" }).error && sent("apart", { days: NaN }).error);
});
t("a wish is for a level, a subject, a subject of a level or one paper", () => {
  const v = view({ papers: [paper({ paper: "Paper 1" }), paper({ id: "b", paper: "Paper 2" }), paper({ id: "c", level: "Sec 4" })] });
  same(C.whos(v).map(x => x.label), ["Sec 3", "Sec 4", "English", "Sec 3 English", "Sec 4 English", "Sec 3 English Paper 1", "Sec 3 English Paper 2"]);
});
t("a wish is added from the form: if possible unless said, and ✕ takes one out", async () => {
  const p = await board(view({ wishes: [{ id: "w1", text: "Art: early in the exam", must: true, none: true, broken: false }, { id: "w2", text: "Drama: at 13:00", must: false, none: false, broken: true }], together: [{ name: "x y", text: "A and B sit together" }] }));
  const said = p.text("#side"); assert(said.includes("Art: early in the exam") && said.includes("no such paper now") && said.includes("A and B sit together") && said.includes("at 1.00") && said.includes("not kept now"), said);
  await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "notdays"); await p.change("#eb-who", C.whos(p.view).find(x => x.label === "Art").key); await p.change("[name=\"eb-wd\"][value=\"4\"]", true); await p.click("#eb-form button", "Add it");
  same(p.posts(), [["wishes", { add: [{ kind: "days", must: false, who: { level: "", subject: "Art", paper: "" }, only: false, dates: [], weekdays: [4] }] }]]); same(p.text("#eb-form"), "");
  await p.click("[data-eb=\"wishout\"][data-a=\"w1\"]"); await p.click("[data-eb=\"apart\"]"); same(p.posts().slice(1), [["wishes", { remove: ["w1"] }], ["together", { name: "x y" }]]);
});
t("a half-filled form keeps its ticks while a card is moved", async () => {
  const p = await board(); await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "notdays"); await p.change("[name=\"eb-wd\"][value=\"2\"]", true); await p.drag("b", p.at(TUE, "10:30", "Sec 4")); assert(p.find("[name=\"eb-wd\"][value=\"2\"]").checked);
});
t("a half-filled wish stays for the papers it was chosen for when others are added, and asks again when they are gone", async () => {
  const p = await board(); await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "early"); await p.change("#eb-who", C.whos(p.view).find(x => x.label === "Art").key);
  p.view = copy(p.view); p.view.papers.unshift(paper({ id: "n", label: "Sec 1 Biology", level: "Sec 1", subject: "Biology" })); await p.click("#side button", "Fill from the subjects"); await p.click("#eb-form button", "Add it");
  same(p.posts().pop(), ["wishes", { add: [{ kind: "early", must: false, who: { level: "", subject: "Art", paper: "" } }] }]);
  await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "early"); await p.change("#eb-who", C.whos(p.view).find(x => x.label === "Art").key); p.view = copy(p.view); p.view.papers = p.view.papers.filter(x => x.subject !== "Art"); await p.click("#side button", "Fill from the subjects");
  const n = p.posts().length; await p.click("#eb-form button", "Add it"); same(p.posts().length, n); assert(p.text("#eb-form").includes("Say which papers this is for."));
});
t("a refused wish stays in the form", async () => {
  const p = await board(); p.answer = c => c.url.endsWith("/wishes") ? { status: 400, data: { error: "No paper in this exam matches that." } } : null; await p.click("[data-eb=\"wishopen\"]"); await p.change("#eb-kind", "early"); await p.click("#eb-form button", "Add it");
  assert(p.text("#eb-form").includes("No paper in this exam matches that.")); assert("selected" in p.find("#eb-kind option[value=\"early\"]").attrs);
});
t("start times are added and taken out, and papers filled from the subjects", async () => {
  const p = await board(); await p.type("#eb-newstart", "13:00"); await p.click("[data-eb=\"startadd\"]"); await p.click("[data-eb=\"startout\"][data-a=\"08:00\"]"); await p.click("#side button", "Fill from the subjects");
  same(p.posts(), [["starts", { starts: ["08:00", "10:30", "13:00"], was: ["08:00", "10:30"] }], ["starts", { starts: ["10:30"], was: ["08:00", "10:30"] }], ["fill", {}]]); assert(p.$("#side").innerHTML.includes("/exams/e1#papers") && p.$("#side").innerHTML.includes("/exams/e1#when"));
});
t("a calendar that cannot be read says why, and a late answer never draws over a newer one", async () => {
  const p = await board(view(), { answer: () => ({ status: 400, data: { error: "That exam is not there any more." } }) }); assert(p.text("#main").includes("That exam is not there any more."));
  const q = await board(), slow = later(); q.answer = c => c.url.endsWith("/board") ? slow.answer : null; q.eval("ExamBoard.reload()"); await q.settle(); q.answer = null; q.view = copy(q.view); q.view.papers[0].start = "10:30"; await q.click("[data-eb=\"undo\"]"); q.eval("ExamBoard.reload()"); await q.settle(); slow.give(200, view()); await q.settle();
  assert(q.at(MON, "10:30", "Sec 3").querySelector("[data-p=\"a\"]"));
});
t("a chosen card can be dragged by finger without scrolling the page", () => { assert(/touch-action:none/.test(css("exam-board.css", ".eb-p.on"))); });
run(T);
