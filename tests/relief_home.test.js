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
    if (/^\/api\/relief\/absences(\/mine)?$/.test(c.url) && c.method === "GET") return ok({ absences, as_of: "2026-10-13T07:00:00+08:00" });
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
const people = [{ name: EVE, depts: ["Science"] }, { name: "Ms Ruth Goh", depts: ["Art"] }];
const lesson = date => ({ key: `${date}/k5`, date, p: 5, n: 2, start: "10:30", end: "11:30", classes: ["1A"], subject: "Science", group: "", room: "R1", others: [], stopped: "" });
async function planning(me) {
  const p = open("relief.html", { hash: "#plan", now: "2026-10-13T07:20:00+08:00", server: c => c.url === "/api/relief/me" ? ok(Object.assign({ name: SAM, depts: [], published: true, today: TODAY, can_plan: true }, me))
    : c.url === "/api/relief/people" ? ok(people) : c.url.startsWith("/api/relief/lessons?") ? ok({ lessons: /dates=2026-10-14/.test(c.url) ? [lesson("2026-10-14")] : [lesson(TODAY)], periods: [], duties: {} }) : ok({ absences: [], lessons: [], periods: [] }) });
  p.run("relief-form.js", "relief-dates.js", "relief.js", "relief-day.js", "relief-plan.js"); await p.settle();
  p.names = () => p.all('#plWho [data-pp="pick"]').map(b => b.dataset.name); p.pick = () => p.click(`#plWho [data-pp="pick"][data-name="${EVE}"]`); p.free = () => p.all('#plLessonList [data-pl="free"]').length;
  return p;
}
const HEADS_DO = "Before the day, the heads chosen for their department assign the relief teacher. On the day, the relief team does.";
t("Relief Planning offers the people whose reporting officer one is, the relief team everybody; a relief teacher only where one assigns", async () => {
  const ro = await planning({ reports: [EVE] }); assert.deepStrictEqual(ro.names(), [EVE]); await ro.pick(); assert.strictEqual(ro.free(), 0); assert.ok(ro.text("#pane-plan").includes(HEADS_DO)); assert.ok(ro.text("#plSend").includes("Send: 1 lesson") && !ro.text("#plSend").includes("chosen"));
  const both = await planning({ reports: [EVE], heads_for: ["Science"] }); await both.pick(); assert.strictEqual(both.free(), 0, "today is the relief team's"); assert.ok(both.text("#plLessonList").includes("On the day itself, the relief team assigns."));
  await both.click('#plDay [data-v="tomorrow"]'); assert.strictEqual(both.free(), 1); assert.ok(!both.text("#pane-plan").includes(HEADS_DO)); assert.ok(both.text("#plSend").includes("Send: 0 chosen, 1 still to assign"));
  const team = await planning({ can_team: true }); assert.deepStrictEqual(team.names(), people.map(x => x.name)); await team.pick(); assert.strictEqual(team.free(), 1); assert.ok(team.text("#plSend").includes("1 for the relief team"));
});
t("nobody's reporting officer: no form, only what they entered", async () => {
  const p = await planning({ reports: [] }); assert.ok(p.$("#plForm").hidden && !p.$("#plPlanned").hidden); assert.ok(p.text("#pane-plan").includes("You ask for relief for the staff you are the reporting officer of. Nobody has you as theirs yet."));
});
t("Ask names the officer the account has, and asks for one when it has none", async () => {
  const p = await home({ ro: EVE }, { hash: "#ask" }); assert.strictEqual(p.text("#askRO"), EVE); assert.strictEqual(p.all("#askRO input").length, 0);
  const none = await home({ ro: null }, { hash: "#ask" }); assert.strictEqual(none.all("#askRO input").length, 1);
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
const own = (date, work) => Object.assign(lesson(date), { needed: true, cover: { state: "none" }, work: Object.assign({ text: "", link: "", files: [] }, work) });
const planned = more => request(Object.assign({ how: "planned", by: "Mr Hugo Ong", teacher: SAM, acknowledged: null, lessons: [own(TODAY)], editable: true }, more));
t("My absences asks the absent teacher to set work, never to acknowledge", async () => {
  const p = await home({}, { absences: [planned()] }), pane = p.text("#pane-mine");
  assert.ok(pane.includes("Please set work") && !/acknowledge/i.test(pane), pane);
  const labels = p.all("#pane-mine button").map(b => p.text(b)); assert.ok(labels.includes("Save the work") && !labels.some(x => /acknowledge/i.test(x)), labels.join());
  assert.strictEqual(p.text("#mineN"), "1");
});
t("work set, a lesson past, or a cancelled absence: nothing to set, no red number", async () => {
  for (const more of [{ lessons: [own(TODAY, { text: "p. 5" })] }, { lessons: [own(TODAY, { link: "https://x.org" })] }, { dates: ["2026-10-12"], lessons: [own("2026-10-12")] }, { cancelled: { by: SAM, why: "x", at: "2026-10-12T09:00:00+08:00" } }]) {
    const p = await home({}, { absences: [planned(more)] }); assert.ok(!p.text("#pane-mine").includes("Please set work"), JSON.stringify(more)); assert.strictEqual(p.text("#mineN"), "");
  }
});
run(all);
