// Plain-assert tests for the "free then" list the Relief page draws (Relief.freeList in static/relief-plan.js): run with `node tests/relief_plan.test.js`.
// The page's own scripts run in a small stand-in for the browser (tests/dom.js), against a free-route answer written here.
const assert = require("assert");
const { open, run, css } = require("./dom.js");

const SAM = "Mr Sam Tan", MAYA = "Ms Maya Lee", RUTH = "Ms Ruth Goh";
const LESSON = { date: "2026-10-13", p: 5, n: 2, classes: ["1A"], subject: "Science", group: "" };
const OLD = "on an exam duty or at an event then", LABEL = "busy then (an exam duty, an event, a teacher-only period or not in school)";
const UNREAD = "Scheduled hours could not be read, so the app is not choosing by itself. Check with the teacher before you choose one who leaves early.";

function list(busy) {
  const p = open("relief.html", { server: () => ({ status: 200, data: {} }), hash: "" });
  p.run("relief-form.js", "relief.js", "relief-plan.js");
  const data = { groups: [{ title: "Other departments", people: [{ name: RUTH, depts: [], subjects: [], fat: false, week: 1, today: 0, term: 0, marks: [], over: false }] }], teaching: [], busy };
  return p.window.Relief.freeList({ data, x: LESSON, chosen: "", also: new Map(), busy: false, teaching: false, duty: true });
}

/* the list with days: periods of 30 minutes from 08:00 */
const at = m => `${String(8 + Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const PERIODS = [...Array(12).keys()].map(p => ({ p, start: at(p * 30), end: at(p * 30 + 30) }));
const block = more => Object.assign({ kind: "lesson", title: "", classes: ["2A"], subject: "Art", group: "", room: "R1", who: "" }, { start: PERIODS[more.p || 0].start, end: PERIODS[(more.p || 0) + (more.n || 1) - 1].end }, more);
function withDays(blocks, o = {}, name = RUTH) {
  const p = open("relief.html", { server: () => ({ status: 200, data: {} }), hash: "" });
  p.run("relief-form.js", "relief.js", "relief-day.js", "relief-plan.js");
  const data = { groups: [{ title: "Other departments", people: [{ name, depts: [], subjects: [], fat: false, week: 1, today: 0, term: 0, marks: [], over: false }] }], teaching: [], busy: [], day: { periods: PERIODS, people: { [name]: blocks } } };
  const box = p.$("#pane-today");
  box.innerHTML = p.window.Relief.freeList(Object.assign({ data, x: LESSON, chosen: "", also: new Map(), busy: false }, o));
  return { box, p, bars: [...box.querySelectorAll(".day-strip .day-b")].map(b => [b.getAttribute("class").split("k-")[1], b.getAttribute("style"), b.getAttribute("title")]),
           lines: [...box.querySelectorAll(".day-full li")].map(l => p.text(l)) };
}

run([
  ["the strip has each block and this relief at their places, named", () => {
    const { bars, box } = withDays([block({ p: 0, n: 3 }), block({ kind: "relief", p: 9, n: 3, who: SAM })]);
    assert.deepStrictEqual(bars, [["lesson", "left:0%;width:25%", "2A Art, P1–P3"], ["now", "left:41.667%;width:16.667%", "This relief: 1A Science, P6–P7"], ["relief", "left:75%;width:25%", `Relief: 2A Art, for ${SAM}, P10–P12`]]);
    assert.ok(!box.querySelector(".day-full") && box.querySelector(".day-strip").getAttribute("aria-expanded") === "false");
  }],
  ["the opened day lists the blocks, the gaps and this relief, with Choose and the timetable", () => {
    const { lines, box, p } = withDays([block({ p: 0, n: 3 }), block({ kind: "duty", p: null, n: 0, start: "18:20", end: "19:00", title: "Invigilating: Maths", room: "" })], { their: RUTH });
    assert.deepStrictEqual(lines, ["08:00–09:30P1–P32A Art · R1", "09:30–10:30P4–P5free", "10:30–11:30P6–P71A Science This relief", "11:30–14:00P8–P12free", "18:20–19:00Invigilating: Maths"]);
    assert.ok(p.text(box.querySelector(".day-full")).includes("3 periods teaching · 2 relief (this one) · 1 exam duty or event"), p.text(box.querySelector(".day-full")));
    assert.strictEqual(box.querySelectorAll(".day-full [data-pl=\"choose\"]").length, 1);
    assert.strictEqual(box.querySelector(".day-full a").getAttribute("href"), `/timetable#teachers/${encodeURIComponent(RUTH)}`);
  }],
  ["the one already chosen has no second Choose, and only the open name opens", () => {
    assert.strictEqual(withDays([], { their: RUTH, chosen: RUTH }).box.querySelectorAll('[data-pl="choose"]').length, 0);
    assert.ok(!withDays([], { their: SAM }).box.querySelector(".day-full"));
  }],
  ["the time outside someone's hours is hatched, not as off or away are; the key says not in and the opened day Not in school", () => {
    const { bars, box, lines, p } = withDays([block({ p: 0, n: 2 }), block({ kind: "notin", p: 9, n: 3, title: "Not in school", classes: [], subject: "", room: "" })], { their: RUTH });
    assert.deepStrictEqual(bars[2], ["notin", "left:75%;width:25%", "Not in school, P10–P12"]); assert.strictEqual(lines[lines.length - 1], "12:30–14:00P10–P12Not in school");
    assert.deepStrictEqual([...box.querySelectorAll(".day-key span")].map(e => p.text(e)).slice(0, 3), ["their lesson", "not in", "this relief"]);
    const rule = css("relief.html", ".day-b.k-notin"); assert.ok(rule.includes("repeating-linear-gradient") && rule !== css("relief.html", ".day-b.k-off"), rule); assert.ok(css("relief.html", ".day-full li.k-notin"));
    assert.ok(!p.text(withDays([block({ p: 0 })]).box.querySelector(".day-key")).includes("not in"), "only the kinds on this list");
  }],
  ["the planner's own choices are on the strip", () => {
    const { bars } = withDays([], { mine: new Map([[RUTH, [{ p: 1, n: 1, classes: ["3C"], subject: "Music" }]]]) });
    assert.deepStrictEqual(bars.map(b => b[0] + " " + b[2]), ["relief Relief: 3C Music, P2", "now This relief: 1A Science, P6–P7"]);
  }],
  ["names and lessons are text, never markup", () => {
    const odd = 'Ms "Quo" <b>Te', { box, p } = withDays([block({ p: 0, subject: "<img src=x>", room: "<i>" })], { their: odd }, odd);
    assert.ok(!box.querySelector("img") && box.querySelectorAll(".day-full").length === 1);
    assert.strictEqual(p.window.Relief.day.sel('a"b\\c'), '.day-strip[data-name="a\\"b\\\\c"]');
  }],
  ["an answer with no days gives the list as it was", () => {
    assert.ok(!list([]).includes("day-") && !list([]).includes("has-day"));
  }],
  ["the fold counts the busy people and says what they may be busy with", () => {
    const html = list([{ name: SAM, why: "Invigilating: Maths" }, { name: MAYA, why: "Teacher-only period: Staff meeting" }]);
    assert.ok(html.includes(`the 2 ${LABEL}`), html);
    assert.ok(!html.includes(OLD), html);
    assert.ok(html.includes(`${SAM} (Invigilating: Maths), ${MAYA} (Teacher-only period: Staff meeting)`), html);
  }],
  ["someone not in then is in the fold, with why", () => {
    const html = list([{ name: SAM, why: "Not in school then (in until 13:00)" }]); assert.ok(html.includes(`the 1 ${LABEL}`) && html.includes(`${SAM} (Not in school then (in until 13:00))`), html);
  }],
  ["hours that could not be read are said on the list, in Relief Planning and in Today's Change alike, also when nobody is free", () => {
    const { box, p } = withDays([]), f = p.window.Relief.freeList, o = data => ({ data, x: LESSON, chosen: "", also: new Map(), busy: false });
    assert.ok(!p.text(box).includes(UNREAD)); assert.ok(!f(o({ groups: [], teaching: [], busy: [], hours_unread: false })).includes(UNREAD)); assert.ok(f(o({ groups: [], teaching: [], busy: [], hours_unread: true })).includes(UNREAD));
  }],
  ["the search keeps those whose name, department or subject has every word, and says who is not free", () => {
    const p = open("relief.html", { server: () => ({ status: 200, data: {} }), hash: "" });
    p.run("relief-form.js", "relief.js", "relief-day.js", "relief-plan.js");
    const who = (name, depts, subjects) => ({ name, depts, subjects, fat: false, week: 1, today: 0, term: 0, marks: [], over: false });
    const data = { groups: [{ title: "Science", people: [who(SAM, ["SC"], ["Physics"])] }, { title: "Others", people: [who(RUTH, ["AR"], ["Art"])] }], teaching: [MAYA], busy: [{ name: "Mr <b>Lee", why: "Staff meeting" }] };
    const see = (find, d = data) => { const box = p.$("#pane-today"); box.innerHTML = p.window.Relief.freeList({ data: d, x: LESSON, chosen: "", also: new Map(), busy: false, find }); return { box, names: [...box.querySelectorAll(".cand b")].map(b => p.text(b)), tiers: [...box.querySelectorAll(".tier")].map(t => p.text(t)), all: p.text(box.querySelector(".pl-found")) }; };
    assert.deepStrictEqual(see("").names, [SAM, RUTH]); assert.deepStrictEqual(see("  ").names, [SAM, RUTH]);
    assert.deepStrictEqual(see(SAM.toUpperCase()).names, [SAM]); assert.deepStrictEqual(see(SAM).tiers, ["Science"], "an empty group is not drawn");
    assert.deepStrictEqual(see("ar art").names, [RUTH]); assert.deepStrictEqual(see("sc art").names, []);
    assert.ok(see(MAYA).all.includes("No free teacher matches") && see(MAYA).all.includes(`Not free then: ${MAYA}: teaching then`), see(MAYA).all);
    assert.ok(see("lee").all.includes("Mr <b>Lee: Staff meeting")); assert.ok(see("zzz").all.includes("may be away") && see("zzz").all.includes("finds only those who are free"));
    assert.ok(see('"<img>').box.querySelector("img") === null && see('"<img>').box.querySelector(".pl-find").getAttribute("value") === '"<img>');
    assert.ok(see("", { groups: [] }).all.includes("No one is free then.") && !see("", { groups: [] }).box.querySelector(".pl-find"));
  }],
  ["Relief Planning: typing filters and keeps the focus; Escape clears it, then closes the list; it opens again empty", async () => {
    const who = name => ({ name, depts: [], subjects: [], fat: false, week: 1, today: 0, term: 0, marks: [], over: false });
    const lesson = Object.assign({ key: "2026-10-13|1", room: "R1", start: "10:30", end: "11:30" }, LESSON);
    const p = open("relief.html", { now: "2026-10-13T07:20:00+08:00", hash: "#plan", server: c => {
      const ok = data => ({ status: 200, data });
      if (c.url === "/api/relief/me") return ok({ name: SAM, depts: [], published: true, today: "2026-10-13", can_plan: true, can_team: true });
      if (c.url === "/api/relief/people") return ok([{ name: MAYA, depts: [] }]);
      if (c.url.startsWith("/api/relief/lessons?")) return ok({ lessons: [lesson], periods: PERIODS, duties: {} });
      if (c.url.startsWith("/api/relief/free?")) return ok({ groups: [{ title: "Others", people: [who(SAM), who(RUTH)] }], teaching: [], busy: [] });
      return ok({ absences: [], lessons: [], periods: [], days: ["2026-10-13"], off: {} });
    } });
    p.run("relief-form.js", "relief-dates.js", "relief.js", "relief-day.js", "relief-plan.js"); await p.settle();
    await p.click(`#plWho [data-pp="pick"][data-name="${MAYA}"]`);
    const list = "#plLessonList", find = `${list} [data-pl="find"]`, names = () => p.all(`${list} .pl-found .cand b`).map(b => p.text(b));
    await p.click(`${list} [data-pl="free"]`); assert.deepStrictEqual(names(), [SAM, RUTH]);
    await p.type(find, "ruth"); assert.deepStrictEqual(names(), [RUTH]); assert.strictEqual(p.focus(), p.$(find));
    await p.key(p.$(find), "Escape"); assert.deepStrictEqual(names(), [SAM, RUTH]); assert.strictEqual(p.$(find).value, "");
    await p.type(find, "ruth"); await p.key(p.$(find), "Escape"); await p.key(p.$(find), "Escape"); assert.ok(!p.$(find));
    await p.click(`${list} [data-pl="free"]`); assert.deepStrictEqual(names(), [SAM, RUTH]);
  }],
  ["the bar shows the periods left, and the sum behind it", () => {
    const p = open("relief.html", { server: () => ({ status: 200, data: {} }), hash: "" });
    p.run("relief-form.js", "relief.js", "relief-day.js", "relief-plan.js");
    const load = (left, more) => Object.assign({ left, allowance: 40, lessons: 20, other: 0, relief: 0, exams: 0 }, more);
    const who = (name, l) => ({ name, depts: [], subjects: [], fat: false, week: 1, today: 0, term: 0, marks: [], over: false, load: l });
    const people = [who("A", load(60)), who("B", load(15, { other: 3, relief: 2 })), who("C", load(0)), who("D", load(-1, { exams: -4 })), who("E", null)];
    const data = { groups: [{ title: "Other departments", people }], teaching: [], busy: [], day: { periods: PERIODS, people: { B: [] } } };
    const box = p.$("#pane-today");
    box.innerHTML = p.window.Relief.freeList({ data, x: LESSON, chosen: "", also: new Map(), busy: false, their: "B" });
    const all = [...box.querySelectorAll(".cand-left")];
    assert.deepStrictEqual(all.map(x => p.text(x)), ["60 left", "15 left", "0 left", "over by 1", "no allowance set"]);
    assert.deepStrictEqual([...box.querySelectorAll(".left-bar i")].map(x => x.getAttribute("style")), ["width:100%", "width:50%", "width:0%", "width:0%"]);
    assert.deepStrictEqual(all.map(x => / none/.test(x.getAttribute("class"))), [false, false, true, true, false]);
    const sum = "15 periods left these two weeks: allowance 40 − 20 lessons − 3 other duties − 2 relief";
    assert.strictEqual(all[1].getAttribute("title"), sum);
    assert.strictEqual(all[3].getAttribute("title"), "Over by 1 period these two weeks: allowance 40 − 20 lessons − 0 relief + 4 exams and events");
    assert.ok(p.text(box.querySelector(".day-full")).includes(sum), "a phone has no pointing: the opened day says it too");
    assert.ok(!/\bweek \d/.test(p.text(box)));
  }],
  ["no one busy shows no fold", () => {
    assert.ok(!list([]).includes("busy then"));
  }],
]);
