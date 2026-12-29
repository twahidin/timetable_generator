// Plain-assert tests for combining a class with one a teacher teaches then, and for self-study, on Today's Relief Assignments, Relief Planning and My
// absences: run with `node tests/relief_combine.test.js`. The pages' own scripts run in tests/dom.js; the server's answers are written here.
const assert = require("assert");
const { open, run } = require("./dom.js");

const TODAY = "2026-10-13", NOW = "2026-10-13T07:30:00+08:00", ME = "Ms Grace Wong", EVE = "Ms Evelyn Koh", SAM = "Mr Sam Tan", RUTH = "Ms Ruth Goh";
const ok = data => ({ status: 200, data });
const person = more => Object.assign({ name: SAM, classes: ["3B"], subject: "Chemistry", group: "", room: "Lab 1", students: 45, seats: 40, full: true }, more);
const LIST = { groups: [{ title: "Same band", people: [person()] }, { title: "Other lessons", people: [person({ name: RUTH, classes: ["2B"], subject: "History", room: "R7", students: null, seats: null, full: false })] }], left: [{ name: "Mr Never Yap", why: "never given relief (relief settings)" }] };
const row = more => Object.assign({ id: "a1", ckey: "k5", key: "k5", split: false, absent: EVE, classes: ["3A"], subject: "Physics", group: "", room: "R1", p: 5, n: 2, start: "10:30", end: "11:30", work_set: true,
  state: "open", pick: null, approved: null, ack: null, change: null, stale: false, over_now: false, nobody: false, warn: null, stopped: "", duty: "", told: null, linked: false, combined: null, over: false }, more);
const day = rows => ({ date: TODAY, filling: false, counts: { need: 1, waiting: 0, approved: 0, unsent: 0, held: 0, acknowledged: 0, change: 0, nobody: 0, open: 1 }, rows, telegram: false });
const lesson = more => Object.assign({ key: "k5", date: TODAY, p: 5, n: 2, classes: ["3A"], subject: "Physics", group: "", room: "R1", start: "10:30", end: "11:30", others: [], stopped: "" }, more);
const saved = (x, more) => Object.assign({ id: "a1", teacher: EVE, by: ME, how: "planned", dates: [TODAY], periods: null, reason: "Other", reason_text: "", remarks: "", cancelled: null, acknowledged: null,
  lessons: [Object.assign(lesson({ needed: true, not_needed: null, work: { text: "", link: "", files: [] }, may_choose: true, covers: [{ state: "open", relief: null, planned: null, p: 5, n: 2 }] }), x)] }, more);

async function page(tab, answers = {}, name = ME) {
  const p = open("relief.html", { now: NOW, hash: "#" + tab, server: c => {
    if (c.url === "/api/relief/me") return ok({ name, depts: [], published: true, today: TODAY, can_team: true, can_plan: true, can_settings: false });
    for (const [part, a] of Object.entries(answers)) if (`${c.method} ${c.url}`.includes(part)) return typeof a === "function" ? a(c) : ok(a);
    return ok(c.url === "/api/relief/people" ? [{ name: EVE, depts: [] }] : { absences: [], covers: [], lessons: [], periods: [] });
  } });
  p.run("relief-form.js", "relief.js", "relief-dates.js", "relief-day.js", "relief-plan.js", "relief-today.js", "relief-change.js");
  await p.settle();
  p.posts = () => p.calls.filter(c => c.method !== "GET").map(c => [c.method, c.url, c.body]);
  p.press = async (label, box = "#pane-" + tab) => { const b = [...p.find(box).querySelectorAll("button")].find(x => p.text(x) === label); assert.ok(b, `no button “${label}” in: ${p.text(box)}`); await p.click(b); await p.settle(); };
  p.has = (label, box = "#pane-" + tab) => [...p.find(box).querySelectorAll("button")].some(x => p.text(x) === label);
  return p;
}
const COVER = "/api/relief/absences/a1/covers/k5", LES = "/api/relief/absences/a1/lessons/k5";

/* the planning form with Ms Koh chosen, today, and one lesson */
async function form(answers) {
  const p = await page("plan", Object.assign({ "/api/relief/lessons": { lessons: [lesson()], periods: [], duties: {} }, "/api/relief/combine": LIST }, answers));
  const box = p.find("#plWho input"); await p.type("#plWho input", "Evelyn");
  const opt = [...p.find("#plWho").querySelectorAll("button")].find(x => p.text(x).includes(EVE)); assert.ok(opt || box, "the name can be picked");
  await p.click(opt); await p.settle();
  return p;
}

run([
  ["Today: Combine lists who teaches then with class, room and seats, and sends combine", async () => {
    const p = await page("today", { "/combine": LIST, "/api/relief/today": () => ok(p0.day) }), box = "#tdRows";
    await p.press("Combine", box);
    const text = p.text(".pl-both");
    for (const s of ["Same band", `${SAM} teaching 3B Chemistry, Lab 1`, "45 students, 40 seats: they may not all fit", `${RUTH} teaching 2B History, R7`, "Mr Never Yap: never given relief (relief settings)", "does not add to the teacher's relief count"]) assert.ok(text.includes(s), `${s} in ${text}`);
    assert.ok(p.has("Choose", ".pl-both") && p.has("Close the list", box));
    await p.press("Choose", ".pl-both");
    assert.deepStrictEqual(p.posts(), [["PUT", COVER + "/relief", { relief: SAM, combine: true }]]);
    assert.ok(!p.$(".pl-both"), "the list closes");
  }],
  ["Today: a free teacher is still sent without combine, and closing gives the focus back to Combine", async () => {
    const p = await page("today", { "/free": { groups: [{ title: "Free", people: [{ name: RUTH, depts: [], subjects: [], marks: [], today: 0 }] }], teaching: [], busy: [] }, "/combine": LIST, "/api/relief/today": () => ok(p0.day) });
    await p.press("Combine", "#tdRows"); await p.press("Close the list", ".pl-both");
    assert.strictEqual(p.text(p.focus()), "Combine");
    await p.press("Choose", "#tdRows .td-btns"); await p.press("Choose", ".pl-found");
    assert.deepStrictEqual(p.posts(), [["PUT", COVER + "/relief", { relief: RUTH }]]);
  }],
  ["Today: a combined relief says with which class and room", async () => {
    const p = await page("today", { "/api/relief/today": day([row({ state: "approved", out: "unsent", pick: { who: SAM, by: "team", reason: "Chosen." }, approved: { by: ME, at: NOW }, combined: { what: "3B Chemistry, Lab 1", room: "Lab 1" } })]) });
    assert.ok(p.text(".td-relief b") && p.text("#tdRows").includes(`${SAM}Combined with 3B Chemistry, Lab 1`) || p.text("#tdRows").includes("Combined with 3B Chemistry, Lab 1"), p.text("#tdRows"));
  }],
  ["Today: Self-study asks once more, says who is let go, and the row stays with a way back", async () => {
    let now = day([row({ state: "acknowledged", pick: { who: SAM, by: "team", reason: "" }, ack: { by: SAM, at: NOW } })]);
    const p = await page("today", { "/api/relief/today": () => ok(now) });
    await p.press("Self-study", "#tdRows");
    assert.deepStrictEqual(p.posts(), [], "nothing is sent by the first press");
    assert.ok(p.text(".td-under").includes(`${SAM} will no longer take it.`), p.text(".td-under"));
    await p.press("Back", ".td-under"); assert.strictEqual(p.text(p.focus()), "Self-study");
    await p.press("Self-study", "#tdRows"); now = day([row({ state: "self-study", self_study: { by: ME, at: NOW } })]);
    await p.press("Mark as self-study", ".td-under");
    assert.deepStrictEqual(p.posts(), [["POST", LES + "/self-study", {}]]);
    const text = p.text("#tdRows"); assert.ok(text.includes("No relief teacher: the class works on its own.") && text.includes("Self-study"), text);
    assert.ok(!p.has("Combine", "#tdRows") && !p.has("Relief not needed", "#tdRows"));
    now = day([row()]); await p.press("Relief needed after all", "#tdRows");
    assert.deepStrictEqual(p.posts()[1], ["POST", LES + "/needed", {}]);
  }],
  ["Planning: a combined choice is kept in the form and sent with combine", async () => {
    const p = await form({ "POST /api/relief/absences": saved({}) });
    await p.press("Combine with another class", "#plLessonList"); await p.press("Choose", ".pl-both");
    assert.ok(p.text("#plLessonList").includes("combined with 3B Chemistry, Lab 1"), p.text("#plLessonList"));
    await p.press("Send: 1 chosen, 0 for the relief team", "#plSend");
    const body = p.posts()[0][2]; assert.deepStrictEqual([body.lessons[0].relief, body.lessons[0].combine, body.lessons[0].self_study], [SAM, true, undefined]);
  }],
  ["Planning: Self-study is kept in the form, can be undone, and is sent", async () => {
    const p = await form({ "POST /api/relief/absences": saved({}) });
    await p.press("Self-study", "#plLessonList"); assert.ok(p.text("#plLessonList").includes("Self-study, no relief teacher"));
    await p.press("Relief needed after all", "#plLessonList"); assert.ok(p.has("Send: 0 chosen, 1 for the relief team", "#plSend"));
    await p.press("Self-study", "#plLessonList"); await p.press("Send: 0 chosen, 0 for the relief team, 1 self-study", "#plSend");
    const l = p.posts()[0][2].lessons[0]; assert.deepStrictEqual([l.self_study, l.relief, l.combine], [true, undefined, undefined]);
  }],
  ["Planned by me: an opened plan combines and marks self-study at once", async () => {
    const both = saved({ relief: SAM, planned: SAM, covers: [{ state: "approved", relief: SAM, planned: SAM, combined: "3B Chemistry, Lab 1", p: 5, n: 2 }] });
    const alone = saved({ needed: false, not_needed: { by: ME, why: "Self-study", self_study: true, at: NOW } });
    let one = saved({});
    const p = await page("plan", { "/planned": () => ok({ absences: [one] }), "GET /api/relief/absences/a1": () => ok(one), "/api/relief/combine": LIST, [`PUT ${LES}/relief`]: c => ok(c.body.relief ? both : saved({})), [`POST ${LES}/self-study`]: alone });
    await p.press("Open", "#plPlannedList");
    await p.press("Combine with another class", "#plDetail"); await p.press("Choose", "#plDetail .pl-both");
    assert.deepStrictEqual(p.posts()[0], ["PUT", LES + "/relief", { relief: SAM, combine: true }]);
    assert.ok(p.text("#plDetail").includes("combined with 3B Chemistry, Lab 1"), p.text("#plDetail"));
    assert.ok(p.text("#plDetail").includes("Lab 1 not acknowledged yet") && !p.text("#plDetail").includes("waiting for the relief team"), p.text("#plDetail"));
    assert.ok(!p.has("Self-study", "#plDetail"), "take the teacher off first");
    await p.click("#plDetail [data-pl=\"clear\"]"); await p.settle(); await p.press("Self-study", "#plDetail");
    assert.deepStrictEqual(p.posts().slice(-1)[0], ["POST", LES + "/self-study", {}]);
    assert.ok(p.text("#plDetail").includes("Self-study, no relief teacher · set by you") && p.has("Relief needed after all", "#plDetail"), p.text("#plDetail"));
  }],
  ["the absent teacher reads both, and can set work for a self-study class", async () => {
    const p = await page("today", {}), R = p.window.Relief;
    assert.ok(p.text((p.$("#pane-plan").innerHTML = R.reliefLines({ covers: [{ state: "approved", relief: SAM, combined: "3B Chemistry, Lab 1", told: true, p: 5, n: 2 }] }), "#pane-plan")).includes("combined with 3B Chemistry, Lab 1 · not acknowledged yet"));
    const alone = saved({ needed: false, not_needed: { by: ME, why: "Self-study", self_study: true, at: NOW } }), v = R.absences({ load: async () => ({ ok: true, data: [alone] }) });
    v.mount(p.$("#pane-plan")); await v.load(); await p.settle();
    assert.ok(p.$("#pane-plan textarea") && !p.has("Relief not needed", "#pane-plan"), p.text("#pane-plan"));
  }],
]);
const p0 = { day: day([row()]) };
