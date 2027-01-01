// Plain-assert tests for Plan with AI beside the special timetable planner (static/special-chat.js with planner.js): node tests/special_chat.test.js.
// The page's own HTML and scripts run in tests/dom.js against a made-up server. Made-up names only.
const assert = require("assert");
const { open, later, run, read } = require("./dom.js");
const same = assert.deepStrictEqual, D5 = "2026-10-05", ID = "0123456789ab", copy = x => JSON.parse(JSON.stringify(x));
const ok = data => ({ status: 200, data }), no = (status, error) => ({ status, data: { error } }), BAD = `<img src=x onerror=alert(1)>`;
const row = (id, p, name) => ({ id, p, n: 2, name, kind: "", own: false, places: [], cps: false, teachers: [], classes: ["3A"], group: "Entire Class" });
const LINE = o => Object.assign({ n: 1, kind: "me", text: "", step: null, undo: null, buttons: [], table: null, quick: [] }, o);

async function page(o = {}) {
  const kept = {}; if (o.kept) kept["special.talk"] = JSON.stringify(o.kept);
  const p = open("planner.html", { server: call => {
    const got = p.answer && p.answer(call); if (got) return got;
    const u = call.url.split("?")[0], S = p.srv;
    if (u === `/api/specials/${ID}/plan`) return ok({ special: { id: ID, name: "Camp", status: "draft", classes: ["3A"], link: "" }, rev: S.rev, label: "Draft", clashes: [], checked: [], note: "", unsent: true, can_change: true, ai: o.ai !== false, parents: {}, homes: {}, room_parts: {}, rooms: [], levels: [["Sec 3", ["3A"]]],
      times: Array.from({ length: 20 }, (_, i) => ["t" + i, "t" + (i + 1)]), days: { [D5]: { blocks: S.blocks, people: {}, empty: {}, codes: { "3A": "L".repeat(20) }, place: { "3A": [...Array(20).keys()] } } } });
    if (u.endsWith("/blocks")) { if (S.refuse) return no(503, "x"); if (call.body.rev !== S.rev) return no(409, "changed"); S.blocks = call.body.days[D5].map(b => Object.assign(b, { id: b.id || S.next++ })); S.rev++; return ok({ special: { rev: S.rev, status: "draft" }, label: "Draft", clashes: [], numbers: { [D5]: S.blocks.map(b => b.id) } }); }
    if (u.endsWith("/talks")) return ok({ id: "T1", view: p.view() });
    if (u.includes("/talks/")) { if (call.method === "POST") p.said(call); return ok(p.view()); }
    return ok({ rev: -1 });
  }, more: { FormData, PlannerCore: require("../static/planner-core.js"), SpecialsFree: require("../static/specials-free.js"), addEventListener: () => {}, removeEventListener: () => {}, sessionStorage: { getItem: k => (k in kept ? kept[k] : null), setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; } } } });
  p.location.pathname = `/specials/${ID}`; p.srv = { rev: 1, blocks: [row(1, 2, "Mine")], next: 10, refuse: false };
  p.t = { lines: [], working: !!o.working, progress: "", can: {} };
  p.view = () => { const t = p.t; return { lines: copy(t.lines), working: t.working, progress: t.working ? "Putting activities in" : "", can: Object.assign({ say: !t.working, list: !t.working, stop: t.working, why: "" }, t.can), last: t.lines.length, special: { id: ID, rev: p.srv.rev, label: "Draft" } }; };
  p.said = call => { if (/say|document/.test(call.url)) { p.t.lines.push(LINE({ n: p.t.lines.length + 1, text: (call.body && call.body.text) || "a file" })); p.t.working = true; } };
  p.window.innerWidth = 1200; p.window.confirm = () => true;
  p.run(...[...read("planner.html").matchAll(/<script src="\/static\/([\w-]+\.js)"/g)].map(m => m[1]).filter(f => !["topbar.js", "planner-core.js", "specials-free.js"].includes(f)));
  await p.settle(); await p.settle();
  const click = p.click; p.click = async (sel, label) => { const el = await click(sel, label); if (!el.disabled && el.onclick) { await el.onclick({ target: el }); await p.settle(); } return el; };      // planner.js sets onclick, which the stand-in does not know
  p.sent = () => p.calls.filter(c => c.method !== "GET").map(c => c.url.split("?")[0].replace(`/api/specials/${ID}`, ""));
  p.type = async text => { p.$("#ai-box").value = text; await p.click("#ai-send"); await p.settle(); };
  p.waits = () => p.$("#main").classes().includes("waits");
  p.drop = name => { p.srv.blocks.push(row(p.srv.next++, 9, name)); p.srv.rev++; };                 // the AI puts one in
  p.end = (...lines) => { lines.forEach(l => p.t.lines.push(LINE(Object.assign({ n: p.t.lines.length + 1 }, l)))); p.t.working = false; };
  p.drag = () => { p.$("[data-tile]").onkeydown({ key: "Enter", preventDefault() {} }); const a = p.$(".area"); a.getBoundingClientRect = () => ({ left: 0, top: 0, right: 100, bottom: 600, width: 100, height: 600 }); a.onpointerdown({ button: 0, target: { closest: () => null }, clientX: 5, clientY: 30 * 5 + 2 }); };      // a tile put on the day by hand
  p.kept = () => JSON.parse(kept["special.talk"] || "{}");
  return p;
}
const T = [], t = (name, f) => T.push([name, f]);

t("the button opens the panel, nothing is asked by looking, and one who may not change it has no button", async () => {
  const p = await page(); assert(p.$("#aichat").hidden); await p.click("#aib"); assert(!p.$("#aichat").hidden && p.text("#aichat").includes("Say what the day is")); same(p.sent(), []); assert(p.$("#ai-new").hidden); same(p.$("#aib").getAttribute("aria-expanded"), "true");
  await p.click("#aichat button", "Close"); assert(p.$("#aichat").hidden); const q = await page({ ai: false }); same(q.all("#aib").length, 0);
});
t("said: the days wait, each change is read in, and they are free again at the end", async () => {
  const p = await page(); await p.click("#aib"); await p.type("a talk at 9"); same(p.sent(), ["/talks", "/talks/T1/say"]); assert(p.waits() && p.$("#ai-box").disabled && !p.$("#ai-stop").hidden); same(p.$("#ai-box").value, "");
  p.drop("Hall talk"); await p.tick(1100); assert(p.text("#main").includes("Hall talk") && p.waits(), "shown while it still works"); assert(p.text("#aichat").includes("Putting activities in"));
  p.end({ kind: "did", text: "Put in: Hall talk.", step: "s1", undo: true }, { kind: "ai", text: BAD, quick: ["Yes"] }); await p.tick(1100); await p.tick(10);
  assert(!p.waits() && !p.$("#ai-box").disabled && p.$("#ai-stop").hidden); assert(!p.$("#ai-log").innerHTML.includes("<img")); same(p.all("#ai-log [data-act=\"undo\"]").length, 1);
  const n = p.calls.length; await p.tick(60000); same(p.calls.length, n, "and nothing is asked when nothing runs");
});
t("what was dragged is saved before a message goes; when it cannot be, nothing goes and the words stay", async () => {
  const p = await page(); await p.click("#aib"); p.drag(); await p.type("and a quiz"); same(p.sent(), ["/blocks", "/talks", "/talks/T1/say"]); same(p.srv.blocks.length, 2);
  const q = await page(); q.srv.refuse = true; await q.click("#aib"); q.drag();
  await q.type("and a quiz"); await q.tick(100); assert(!q.sent().some(x => x.includes("talks"))); same(q.$("#ai-box").value, "and a quiz"); assert(q.text("#ai-alert").includes("not saved yet")); assert(!q.waits());
});
t("Take it back and a quick answer go to the talk, and the days are read again", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.drop("Quiz"); p.end({ kind: "did", text: "Put in: Quiz.", step: "s1", undo: true }, { kind: "ai", text: "Which room?", quick: ["Hall"] }); await p.tick(1100); await p.tick(10);
  await p.click("#ai-log button", "Hall"); same(p.calls.filter(c => c.url.endsWith("/say")).pop().body.pick, "Hall"); p.end({ kind: "ai", text: "Done." }); await p.tick(1100); await p.tick(10);
  p.answer = c => { if (c.url.endsWith("/undo")) { p.answer = null; p.srv.blocks.pop(); p.srv.rev++; p.t.lines[1].undo = false; } return null; };
  await p.click("#ai-log button", "Take it back"); await p.settle(); assert(!p.text("#main").includes("Quiz") && p.text("#ai-log").includes("Taken back") && !p.waits());
});
t("a lost talk: the days stay, and the next message starts another", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.answer = c => c.url.includes("/talks/T1") ? no(410, "This talk was lost.") : null; await p.tick(1100); await p.tick(100);
  assert(p.text("#ai-alert").includes("lost") && !p.waits() && p.text("#main").includes("Mine")); same(p.kept().id, null); p.answer = null; p.t.lines = []; p.t.working = false; await p.type("again"); same(p.sent().filter(x => x === "/talks").length, 2);
});
t("the app out of reach: after a while it says so and the days are free", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.answer = () => no(502, ""); await p.tick(25000); assert(!p.$("#ai-touch").hidden && !p.waits()); const n = p.calls.length; await p.tick(60000); same(p.calls.length, n);
});
t("a reload goes on with the same talk, and waits when it still works", async () => {
  const p = await page({ kept: { special: ID, id: "T1", open: true } }); assert(!p.$("#aichat").hidden); same(p.sent(), []);
  const w = await page({ kept: { special: ID, id: "T1", open: true }, working: true }); assert(w.waits() && w.$("#ai-box").disabled); w.drop("Late"); w.end({ kind: "ai", text: "Done." }); await w.tick(1100); await w.tick(10); assert(!w.waits() && w.text("#main").includes("Late"));
  const q = await page({ kept: { special: "ffffffffffff", id: "T9", open: true } }); assert(q.$("#aichat").hidden && !q.calls.some(c => c.url.includes("talks")), "another one's talk is not this one's");
  const start = open("planner.html", { server: () => ok({}) }); assert(start.$("#aichat").hidden);
});
t("a programme: pasted or a file goes to the talk; an Excel sheet in the planner's layout is shown on the days without it", async () => {
  const p = await page(); await p.click("#aib"); await p.click("#aichat button", "Paste the programme"); p.$("#ai-text").value = "8.00 Talk"; await p.click("#ai-read"); same(p.calls.filter(c => c.url.endsWith("/document")).pop().body.text, "8.00 Talk"); p.end({ kind: "ai", text: "In." }); await p.tick(1100); await p.tick(10);
  const file = (name, size = 10) => new File([new Uint8Array(size)], name), give = async (...fs) => { const el = p.$("#ai-in"); el.files = fs; (p.$("#aichat").on.change || []).forEach(f => f({ target: el })); await p.settle(); await p.settle(); };
  await give(file("a.png")); await p.tick(100); assert(p.text("#ai-alert").includes("PDF, Word or Excel")); await give(file("a.pdf"), file("b.pdf")); await p.tick(100); assert(p.text("#ai-alert").includes("one file"));
  const docs = () => p.calls.filter(c => c.url.includes("/document")).length, was = docs(); await give(file("a.pdf")); same(docs(), was + 1); p.end({ kind: "ai", text: "In." }); await p.tick(1100); await p.tick(10);
  p.answer = c => c.url.endsWith("/specials/sheet") ? no(400, "No such table.") : null; await give(file("a.xlsx")); same(docs(), was + 2, "not its layout: the AI reads it"); p.end({ kind: "ai", text: "In." }); await p.tick(1100); await p.tick(10);
  p.answer = c => c.url.endsWith("/specials/sheet") ? ok({ tabs: ["A"], tab: "A", first: D5, last: D5, levels: ["Sec 3"], classes: ["3A"], looks: [], left: [], days: { [D5]: [Object.assign(row(null, 4, "From the sheet"), {})] } }) : null;
  await give(file("b.xlsx")); same(docs(), was + 2); assert(p.text("#sheet").includes("Nothing is saved yet") && p.text("#main").includes("From the sheet")); assert(p.$("#ai-box").disabled, "the talk waits for the sheet");
  await p.click("#xno"); assert(!p.$("#ai-box").disabled);
});
t("opened again, the talk stands at its newest line", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.end({ kind: "ai", text: "Done." }); await p.tick(1100); await p.tick(10);
  const log = p.$("#ai-log"); await p.click("#aichat button", "Close"); log.scrollTop = 0; Object.defineProperty(log, "scrollHeight", { value: 900, configurable: true }); await p.click("#aib"); same(log.scrollTop, 900);
});
t("Stop, and a new talk", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.answer = c => { if (c.url.includes("/stop")) p.t.working = false; return null; }; await p.click("#ai-stop"); await p.settle(); await p.tick(10); assert(!p.waits());
  await p.click("#ai-new"); await p.settle(); same(p.calls.filter(c => c.method === "DELETE").length, 1); same(p.all("#ai-log .ln").length, 0); assert(p.$("#ai-new").hidden && !p.$("#ai-box").disabled);
});
t("Stop goes also when a change cannot be saved", async () => {
  const p = await page(); await p.click("#aib"); await p.type("x"); p.srv.refuse = true; p.$("#main").inert = false; p.drag();
  await p.click("#ai-stop"); await p.settle(); assert(p.sent().some(x => x.endsWith("/stop")), p.sent().join()); });
t("an Excel file of several tables: the chat says to choose the tab", async () => {
  const p = await page(); await p.click("#aib"); p.answer = c => c.url.endsWith("/specials/sheet") ? ok({ tabs: ["A", "B"], tab: "" }) : null;
  const el = p.$("#ai-in"); el.files = [new File([new Uint8Array(9)], "a.xlsx")]; p.$("#aichat").on.change.forEach(f => f({ target: el })); await p.settle(); await p.settle();
  assert(p.text("#ai-why").includes("Choose the tab") && !p.text("#ai-why").includes("Put these in"), p.text("#ai-why"));
});
t("the words of the page", async () => { const js = read("special-chat.js"); assert(!js.includes("—") && !/innerHTML\s*=\s*[a-z]+\.j\b/.test(js)); });
run(T);
