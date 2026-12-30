// Plain-assert tests for the Relief page's groups of tabs, the red number on Reliefs I'm covering, that tab itself, and opening a
// request's day from All Relief Requests: run with `node tests/relief_home.test.js`. The page's own HTML and scripts, in tests/dom.js.
const assert = require("assert");
const { open, run } = require("./dom.js");
const TODAY = "2026-10-13", SAM = "Mr Sam Tan", EVE = "Ms Evelyn Koh", ok = data => ({ status: 200, data });
const cover = more => Object.assign({ id: "a1", ckey: "k5", date: TODAY, start: "10:30", end: "11:30", p: 5, n: 2, classes: ["1A"], subject: "Science", group: "", room: "R1", absent: EVE,
  work: { text: "", link: "", files: [] }, state: "approved", ack: null, change: null, stopped: "" }, more);
const request = more => Object.assign({ id: "r1", teacher: EVE, by: EVE, how: "asked", dates: [TODAY], periods: null, lessons: [], reason: "Medical", at: "2026-10-12T08:00:00+08:00", cancelled: null }, more);

async function home(me, { hash = "", covers = [], ask = false, absences = [] } = {}) {
  const p = open("relief.html", { hash, server: c => {
    if (c.url === "/api/relief/me") return ok(Object.assign({ name: SAM, depts: [], published: true, today: TODAY }, me));
    if (c.url === "/api/relief/covering") return ok({ covers: p.covers, ask_change: ask });
    if (c.url.startsWith("/api/relief/today")) return ok({ date: (/date=(.*)/.exec(c.url) || [0, TODAY])[1], rows: [], counts: {}, filling: false });
    if (c.url === "/api/relief/people") return ok([]);
    if (c.url === "/api/relief/absences" && c.method === "GET") return ok({ absences, as_of: "2026-10-13T07:00:00+08:00" });
    return ok({ absences: [], lessons: [], periods: [] });
  } });
  p.covers = covers;
  p.run("relief-form.js", "relief-dates.js", "relief-change.js", "relief.js", "relief-covering.js", "relief-hours.js", "relief-plan.js", "relief-inbox.js", "relief-today.js", "relief-ahead.js", "relief-load.js", "relief-summary.js");
  await p.settle();
  p.groups = () => p.all(".rgroup").filter(g => !g.hidden).map(g => [p.text(g.querySelector(".rg-name")), ...g.querySelectorAll("button").filter(b => !b.hidden).map(b => p.text(b))]);
  return p;
}
const TEAM = { can_team: true, can_plan: true };
const HEAD = { can_view: true, can_plan: true, can_team: false };
const all = []; const t = (name, f) => all.push([name, f]);

t("the relief team's tabs are in three groups, in this order", async () => {
  const p = await home(TEAM); assert.ok(!p.$("#tabs").classes().includes("one"));
  assert.deepStrictEqual(p.groups(), [["For me", "My absences", "Ask for relief", "Reliefs I'm covering", "Scheduled hours"], ["Daily relief", "Today's Relief Assignments", "All Relief Requests", "Planned Relief Assignments"],
    ["Planning and reports", "Relief Planning", "Term Relief Report", "Weekly summary"]]);
});
t("a teacher has the first group alone, its name not shown; a head has Relief Planning too", async () => {
  const p = await home({}); assert.deepStrictEqual(p.groups(), [["For me", "My absences", "Ask for relief", "Reliefs I'm covering"]]); assert.ok(p.$("#tabs").classes().includes("one"));
  assert.deepStrictEqual((await home({ can_plan: true })).groups()[1], ["Planning and reports", "Relief Planning"]);
});
t("the red number: from the first open, then what the tab has read; nothing for none", async () => {
  assert.strictEqual((await home({})).text("#coveringN"), "");
  const p = await home({ covering: 2 }, { covers: [cover(), cover({ ckey: "k6", state: "acknowledged" }), cover({ ckey: "k7", date: "2026-10-12" }), cover({ ckey: "k8", stopped: "Exam" })] });
  assert.strictEqual(p.text("#coveringN"), "2"); await p.click("#tab-covering"); assert.strictEqual(p.text("#coveringN"), "1");
  p.covers = [cover({ state: "acknowledged" })]; await p.click("button", "Acknowledge"); assert.strictEqual(p.text("#coveringN"), "");
});
t("Request to change only while the settings let them ask; else whom to contact", async () => {
  const labels = p => p.all("#pane-covering .cv button").map(b => p.text(b)), CONTACT = "If you cannot take a relief, contact the relief team directly.";
  const on = await home({}, { hash: "#covering", covers: [cover()], ask: true }); assert.deepStrictEqual(labels(on), ["Acknowledge", "Request to change"]); assert.ok(!on.text("#pane-covering").includes(CONTACT));
  const off = await home({}, { hash: "#covering", covers: [cover()] }); assert.deepStrictEqual(labels(off), ["Acknowledge"]); assert.ok(off.text("#pane-covering").includes(CONTACT));
  const asked = await home({}, { hash: "#covering", covers: [cover({ state: "change", change: { why: "A talk", at: "2026-10-13T07:00:00+08:00" } })] }); assert.ok(asked.text("#pane-covering").includes("You asked to change"), "one made before stays");
});
const days = p => p.calls.filter(c => c.url.startsWith("/api/relief/today")).map(c => c.url.slice(-10));
t("a click on a request opens its day: today, else the next to come, else its last", async () => {
  for (const [dates, want] of [[["2026-10-12", TODAY, "2026-10-14"], TODAY], [["2026-10-15", "2026-10-14"], "2026-10-14"], [["2026-10-14", "2026-10-15"], "2026-10-14"]]) {
    const p = await home(TEAM, { hash: "#inbox", absences: [request({ dates })] }); await p.click(p.find("tr[data-row]").querySelectorAll("td")[4]);
    assert.deepStrictEqual(days(p), [want]); assert.ok(!p.$("#pane-today").hidden); assert.strictEqual(p.focus(), p.$("#tab-today"));
  }
  const p = await home(TEAM, { hash: "#inbox", absences: [request({ dates: ["2026-10-08", "2026-10-09"] })] }); await p.click('[data-in="view"][data-v="earlier"]'); await p.click(p.find("tr[data-row]").querySelectorAll("td")[4]); assert.deepStrictEqual(days(p), ["2026-10-09"]);
});
t("each of its dates opens on its own; many fold away; Edit does not leave the tab", async () => {
  const p = await home(TEAM, { hash: "#inbox", absences: [request({ dates: [TODAY, "2026-10-14"] })] }); assert.deepStrictEqual(p.all('[data-in="day"]').map(b => p.text(b)), ["Today", "Wed 14 Oct"]);
  await p.click('[data-in="edit"]'); assert.ok(!p.$("#pane-inbox").hidden); await p.click('[data-in="day"]', "Wed 14 Oct"); assert.deepStrictEqual(days(p), ["2026-10-14"]);
  const q = await home(TEAM, { hash: "#inbox", absences: [request({ dates: [13, 14, 15, 16, 19, 20].map(d => `2026-10-${d}`) })] }); await q.click("summary", "Open one of 6 days"); assert.ok(q.$(".in-more").open && !q.$("#pane-inbox").hidden && days(q).length === 0);
  await q.click('[data-in="reload"]'); assert.ok(q.$(".in-more").open, "still folded out after Refresh");
});
t("a head has the three pages to look at, and Relief Planning; not the reports", async () => {
  const p = await home(HEAD);
  assert.deepStrictEqual(p.groups(), [["For me", "My absences", "Ask for relief", "Reliefs I'm covering"], ["Daily relief", "Today's Relief Assignments", "All Relief Requests", "Planned Relief Assignments"], ["Planning and reports", "Relief Planning"]]);
  assert.ok(!(await home(HEAD, { hash: "#today" })).$("#pane-today").hidden); assert.ok((await home({}, { hash: "#today" })).$("#pane-today").hidden && !(await home({}, { hash: "#today" })).$("#pane-mine").hidden);
});
t("a head's requests have no Edit, and a click still opens the day", async () => {
  const p = await home(HEAD, { hash: "#inbox", absences: [request({ dates: [TODAY, "2026-10-14"], new: true })] });
  assert.strictEqual(p.all('[data-in="edit"]').length, 0); assert.ok(p.text("#pane-inbox").includes("1 new since you last looked"));
  assert.ok(p.calls.some(c => c.method === "POST" && c.url === "/api/relief/absences/seen"), "seen is kept for them too");
  await p.click(p.find("tr[data-row]").querySelectorAll("td")[4]); assert.deepStrictEqual(days(p), [TODAY]); assert.ok(!p.$("#pane-today").hidden);
});
t("a head sent to one request sees the list, with nothing said to be wrong", async () => {
  const p = await home(HEAD, { absences: [request()] }); p.window.Relief.showRequest("r1"); await p.settle();
  assert.ok(!p.$("#pane-inbox").hidden && !p.$("#inBox .in-edit") && !p.$("#inBox .in-said"), p.text("#pane-inbox"));
});
run(all);
