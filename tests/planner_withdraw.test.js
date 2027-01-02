// node tests/planner_withdraw.test.js : the planner's Options menu: who sees Withdraw, and that nothing comes off before the pop-up is answered
const assert = require("assert"), R = require("path").join(__dirname, "../static/");
const els = {}, asked = [];
const mk = () => ({ _html: "", listeners: {}, style: { setProperty() {} }, dataset: {}, open: false, hidden: false, value: "", textContent: "", classList: { toggle() {}, add() {}, remove() {}, contains: () => false },
  get innerHTML() { return this._html; }, set innerHTML(v) { this._html = String(v); if (this === els["#main"]) delete els["#wd"]; }, addEventListener(k, f) { (this.listeners[k] = this.listeners[k] || []).push(f); }, querySelector: () => mk(), querySelectorAll: () => [], focus() {},
  showModal() { this.open = true; }, close() { this.open = false; }, getBoundingClientRect: () => ({ left: 0, top: 0, right: 100, bottom: 600, width: 100, height: 600 }) });
const $ = s => els[s] || (els[s] = mk());
global.document = { querySelector: s => s === "#wd" && !/id="wd"/.test($("#main")._html) ? null : $(s), querySelectorAll: () => [], activeElement: { tagName: "BODY" } };
const keys = []; global.window = global; global.addEventListener = (k, f) => { if (k === "keydown") keys.push(f); }; global.removeEventListener = () => {}; global.location = { pathname: "/specials/0123456789ab", search: "" }; global.FormData = class {};
const DAYS = ["2027-01-04", "2027-01-05"], server = { status: "approved", approver: true, strong: true, can_change: true, answer: 200, blocks: 200, slow: 0 };
global.fetch = async (url, o) => {
  const j = (s, b) => ({ status: s, ok: s < 300, json: async () => JSON.parse(JSON.stringify(b)) });
  if (url.includes("/plan")) return j(200, { special: { id: "x", name: "Camp <b>", status: server.status, classes: ["3A"] }, rev: 7, label: server.status, clashes: [], checked: [], note: "", unsent: false, approver: server.approver, strong: server.strong, can_change: server.can_change,
    parents: {}, homes: {}, room_parts: {}, rooms: [], levels: [["Sec 3", ["3A"]]], times: Array.from({ length: 20 }, (_, i) => ["t" + i, "t" + (i + 1)]), days: Object.fromEntries(DAYS.map(d => [d, { blocks: [], people: {}, empty: {}, codes: { "3A": "L".repeat(20) }, place: { "3A": [...Array(20).keys()] } }])) });
  if (url.endsWith("/blocks")) { asked.push([url]); await wait(server.slow); return server.blocks === 409 ? j(409, { error: "Someone changed it" }) : j(200, { special: { rev: 8, status: "changes" }, clashes: [], label: "x", numbers: Object.fromEntries(DAYS.map(d => [d, []])) }); }
  if (o && o.method === "POST") { asked.push([url, JSON.parse(o.body)]); if (url.endsWith("/withdraw")) { if (server.answer === 200) server.status = "withdrawn"; return j(server.answer, server.answer === 200 ? {} : { error: "No <i>" }); } }
  return j(200, { rev: -1 });
};
global.SpecialsFree = require(R + "specials-free.js"); global.PlannerCore = require(R + "planner-core.js");
const wait = ms => new Promise(r => setTimeout(r, ms)), page = () => $("#main")._html;
const open = async o => { Object.assign(server, { status: "approved", approver: true, strong: true, can_change: true, answer: 200, blocks: 200, slow: 0 }, o); delete require.cache[require.resolve(R + "planner.js")]; for (const k of Object.keys(els)) delete els[k]; asked.length = 0; require(R + "planner.js"); await wait(40); };
const button = () => (/<button type="button" id="wdb"[^>]*>.*?<\/button>/.exec(page()) || [""])[0];
(async () => {
  await open({}); assert(page().includes("<summary>Options</summary>") && !page().includes("<summary>More</summary>"));
  assert(button().includes("Withdraw") && !button().includes("disabled"), button());
  $("#wdb").onclick(); assert.strictEqual($("#wd").open, true, "the pop-up"); assert.deepStrictEqual(asked, [], "nothing sent yet");
  assert(page().includes("Withdraw “Camp &lt;b&gt;”?") && !page().includes("Camp <b>”"), "its name, escaped");
  $("#wdno").onclick(); await wait(20); assert.strictEqual($("#wd").open, false); assert.deepStrictEqual(asked, [], "Cancel sends nothing");
  $("#wdb").onclick(); const a = $("#wdyes").onclick(), b = $("#wdyes").onclick(); await a; await b;
  assert.deepStrictEqual(asked, [["/api/specials/0123456789ab/withdraw", { rev: 7 }]], "once, with the page's rev"); assert.strictEqual($("#toast").textContent, "Withdrawn. It is off the timetable."); assert.strictEqual(button(), "", "nothing left to withdraw");
  await open({ answer: 403 }); $("#wdb").onclick(); await $("#wdyes").onclick(); assert.strictEqual($("#toast").textContent, "No <i>"); assert(button(), "a refusal leaves it there");
  await open({ status: "changes" }); assert(button() && !button().includes("disabled"), "approved with changes waiting: still on the timetable");
  for (const status of ["draft", "waiting", "withdrawn"]) { await open({ status }); assert.strictEqual(button(), "", status); }
  await open({ approver: false }); assert(button().includes("disabled") && button().includes("Only the Events committee can withdraw it"), button());
  await open({ strong: false }); assert(button().includes("disabled") && button().includes("Sign in with your password first"), button());
  await open({ can_change: false, approver: false }); assert.strictEqual(button(), "", "read only");
  // with a change not saved yet: the buttons are dead once Withdraw is pressed, Esc too, and it goes once with the rev the save gave
  const sent = () => asked.map(a => a[0].split("/").pop()).join();
  await open({ slow: 60 }); $("#copy").onclick(); $("#wdb").onclick(); const p = $("#wdyes").onclick(); let held = false;
  $("#wd").oncancel({ preventDefault() { held = true; } }); assert(held && $("#wdno").disabled && $("#wdyes").disabled, "no way out that does nothing");
  await p; assert.strictEqual(sent(), "blocks,withdraw"); assert.deepStrictEqual(asked[1][1], { rev: 8 }); assert(!$("#wdno").disabled);
  // that save is refused as somebody else changed it: nothing is withdrawn, and the page's own words stay, on the timetable still or not
  for (const status of ["approved", "withdrawn"]) { await open({ blocks: 409 }); $("#copy").onclick(); server.status = status; $("#wdb").onclick(); await $("#wdyes").onclick(); assert.strictEqual(sent(), "blocks", status); assert.strictEqual($("#toast").textContent, "Someone changed it", status); }
  // Undo's keys do nothing behind the pop-up; nothing is withdrawn while the AI works
  const undo = () => keys[keys.length - 1]({ metaKey: true, key: "z", preventDefault() {} });
  await open({}); $("#copy").onclick(); $("#wdb").onclick(); undo(); assert.strictEqual($("#wd").open, true, "still asking"); $("#wdno").onclick(); undo(); $("#wdb").onclick(); await $("#wdyes").onclick(); assert.strictEqual(sent().split(",").pop(), "withdraw");
  await open({}); $("#wdb").onclick(); window.SpecialPlanner.wait(true); await $("#wdyes").onclick(); assert.strictEqual(sent(), ""); window.SpecialPlanner.wait(false);
  console.log("planner withdraw tests passed"); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
