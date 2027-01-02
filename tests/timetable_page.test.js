// Plain-assert tests for the published page's dates (ttgen/timetable_page.html): run with `node tests/timetable_page.test.js`.
// The page's last script runs in a small fake DOM, on a made-up school, against /api/day answers written here.
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const PAGE = fs.readFileSync(path.join(__dirname, "..", "ttgen", "timetable_page.html"), "utf8");
const SCRIPT = PAGE.split("<script>").pop().split("</script>")[0];
const STAMP = "2026-10-01T08:00:00";

/* a made-up school: 26 periods of 20 minutes from 07:40, written as the published model writes them ("12.40", "1.00") */
function data(app) {
  const NP = 26, clock = m => `${((Math.floor(m / 60) + 11) % 12) + 1}.${String(m % 60).padStart(2, "0")}`;
  const times = Array.from({ length: NP }, (_, p) => [clock(460 + 20 * p), clock(480 + 20 * p)]);
  const days = ["Odd Mon", "Odd Tue", "Odd Wed", "Odd Thu", "Odd Fri", "Even Mon", "Even Tue", "Even Wed", "Even Thu", "Even Fri"];
  const row = Array.from({ length: NP }, (_, p) => ({ 4: "R", 10: "U", 11: "U" }[p] || "L")).join("");
  const E = "Entire Class";
  const lessons = [
    [0, 0, 0, 2, "Sec 3", "", ["3A"], "English", E, ["Ms Aisha Rahman"], "3-01", 0],
    [1, 0, 1, 2, "Sec 4", "", ["4A"], "Mathematics", E, ["Mr Daniel Koh"], "4-01", 0],
    [2, 0, 6, 3, "Sec 3", "", ["3A", "3B"], "Combined Science", "3CS1", ["Ms Grace Yeo"], "3-02", 0],
    [3, 0, 9, 2, "Sec 4", "", ["4A"], "English", E, ["Mr Ben Ong"], "LT2", 0]
  ];
  const students = [["3A-01", "Student 3A-01", "3A", ["3CS1"]], ["3B-01", "Student 3B-01", "3B", ["3CS1"]], ["4A-01", "Student 4A-01", "4A", []]];
  return {
    school: { name: "Sample School", timetable: "2027", weeks: 2, period_minutes: 20, start_time: "07:40" }, generated: "1 Oct 2026",
    days, NP, times, grid: { "Sec 3": days.map(() => row), "Sec 4": days.map(() => row) }, cgrid: {}, levels: ["Sec 3", "Sec 4"],
    classes: [["3A", "Sec 3", 30, "3-01", []], ["3B", "Sec 3", 30, "3-02", []], ["4A", "Sec 4", 30, "4-01", []]], parents_name: "Form teachers",
    teachers: ["Ms Aisha Rahman", "Mr Ben Ong", "Mr Daniel Koh", "Ms Grace Yeo"].map(n => [n, n, "Teaching", ""]),
    rooms: [["3-01", "classroom", 1, [], "", []], ["3-02", "classroom", 1, [], "", []], ["4-01", "classroom", 1, [], "", []],
      ["LT1", "classroom", 1, [], "", []], ["LT2", "classroom", 1, [], "", []], ["LT1&2", "classroom", 1, [], "", ["LT1", "LT2"]]],
    subjects: { English: ["EL", 0, ""], Mathematics: ["MA", 1, ""], "Combined Science": ["CS", 2, ""] }, palette: [["dde", "223"], ["ded", "232"], ["edd", "322"]], ext: ["eee", "555"],
    lessons, students, checks: { ok: true, problems: [], after: [], notes: [] }, app
  };
}

const item = (o) => Object.assign({ exam: "Sec 3 Exam" }, o);
/* what /api/day gives for Mon 5 Oct: 3A's English and the science band stop, 4A's maths runs only in part, papers and duties */
const DAY = {
  date: "2026-10-05", day: "Odd Mon", published_at: STAMP,
  exams: {
    classes: { "3A": [item({ start: "07:50", end: "08:50", label: "Sec 3 English Paper 1", room: "3-01", seat_note: "", p: 0.5, n: 3 })] },
    stopped: [0, 2, 1], shortened: [[1, "08:20", "08:40"]],
    teachers: { "Ms Aisha Rahman": [item({ start: "07:35", end: "09:00", label: "Sec 3 English Paper 1", room: "3-01", role: "Invigilate", p: 0, n: 4 })] },
    rooms: { "3-01": [item({ start: "07:35", end: "09:00", label: "Sec 3 English Paper 1", p: 0, n: 4 })],
      "LT1": [item({ start: "09:45", end: "11:10", label: "Sec 3 Pure Chemistry Paper 1", p: 6.25, n: 4.25 })] },
    banner: "Sec 3 Exam"
  }
};
const HOLIDAY = { date: "2026-10-12", day: null, published_at: STAMP, exams: { classes: {}, stopped: [], shortened: [], teachers: {}, rooms: {}, banner: "" } };
/* an event on Mon 5 Oct, as /api/day gives it to staff: 3A goes out, Ms Grace Yeo goes with a duty, LT2 is a venue it takes */
const TRIP = "Sec 3 Learning Journey", ev = o => Object.assign({ exam: TRIP, kind: "event", p: 0, n: 9, start: "07:40", end: "10:40", label: TRIP }, o);
const EVDAY = {
  date: "2026-10-05", day: "Odd Mon", published_at: STAMP,
  exams: {
    classes: { "3A": [ev({ room: "Off site (museum)", seat_note: "" })] }, stopped: [0], shortened: [],
    teachers: { "Ms Grace Yeo": [ev({ room: "Off site (museum)", role: "At event", duty: "Bus marshal 07:45" })] },
    rooms: { LT2: [ev({})] }, banner: TRIP
  }
};
const QUIET = { date: "2026-10-06", day: "Odd Tue", published_at: STAMP, exams: { classes: {}, stopped: [], shortened: [], teachers: {}, rooms: {}, banner: "" } };
/* /api/published/exams with an event: the staff row has the teacher in charge, who goes and the duties; a student's row has none of them */
const EVROW = { id: "ev1", name: TRIP, kind: "event", start: "2026-10-05", end: "2026-10-05", classes: ["3A", "3B"], where: "Off site (museum)",
  days: [{ date: "2026-10-05", start: "07:40", end: "10:40" }], in_charge: "Ms Grace Yeo", going: ["Ms Grace Yeo", "Mr Ben Ong"],
  duties: [{ duty: "Bus marshal", who: "Ms Grace Yeo", time: "07:45" }] };
const STUROW = { id: "ev2", name: "Sec 3 <i>Trip</i>", kind: "event", start: "2026-10-06", end: "2026-10-07", classes: ["3B"], where: "Science Centre & museum",
  days: [{ date: "2026-10-06", start: "07:40", end: "13:00" }, { date: "2026-10-07", start: "07:40", end: "10:40" }] };

function boot(answers, app, tweak, narrow, opt = {}) {   /* opt.day: the device weekday (0 Sun to 6 Sat, Monday when not given); opt.t: the device clock in ms (changeable later); opt.hold: a promise that holds back /api/today; opt.noFocus: the page finds no button to focus */   /* narrow: the screen is 700px wide or less (only that query matches) */
  const reg = new Map(), fetched = [];
  const el = (id, tag) => {
    const cls = new Set();
    return { id, tagName: (tag || "div").toUpperCase(), _html: "", textContent: "", style: {}, dataset: {}, hidden: false, value: "", className: "", listeners: {},
      classList: { add: c => cls.add(c), remove: c => cls.delete(c), toggle: (c, on) => (on === undefined ? (cls.has(c) ? cls.delete(c) : cls.add(c)) : on ? cls.add(c) : cls.delete(c)), contains: c => cls.has(c) },
      get innerHTML() { return this._html; }, set innerHTML(v) { this._html = String(v); this.writes = (this.writes || 0) + 1; scan(this); },
      insertAdjacentHTML(pos, h) { this._html = pos === "afterbegin" ? h + this._html : this._html + h; scan(this); },
      before(o) { adopt(o); }, after(o) { adopt(o); }, addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
      scrollIntoView() {}, focus() {}, showModal() {}, close() {}, querySelectorAll: () => [], open: false };
  };
  const adopt = o => { if (o.id) reg.set(o.id, o); scan(o); };
  const scan = e => { for (const m of e._html.matchAll(/id="([^"]+)"/g)) if (!reg.has(m[1])) reg.set(m[1], el(m[1])); };
  for (const id of ["q", "results", "status", "theme", "tabs", "main", "browse", "fq", "chips", "list", "view", "dlg", "dlgT", "dlgB", "school", "ttl"]) reg.set(id, el(id));
  const mq = { matches: !!narrow, ls: [], addEventListener(t, f) { if (t === "change") this.ls.push(f); } }, focused = [];
  const header = el("", "header"), on = {}, wins = {}, made = [];   /* on: the page's own document listeners (click, keydown), to call with a fake event; made: every element the page makes */
  const document = {
    documentElement: { classList: el("html").classList, dataset: {} },
    querySelector: sel => sel === "header.top" ? header : sel === ".search" ? el("") : /^\[data-p[dwv]="[^"]*"\]$/.test(sel) ? opt.noFocus ? null : { focus(o) { focused.push(sel + JSON.stringify(o || null)); } } : (/^#([\w-]+)$/.exec(sel) ? reg.get(sel.slice(1)) || null : null),
    querySelectorAll: () => [], createElement: t => { const e = el("", t); made.push(e); return e; }, addEventListener: (t, f) => { (on[t] = on[t] || []).push(f); }, activeElement: { tagName: "BODY" }, visibilityState: "visible"
  };
  const loc = { hash: "", href: "http://x/timetable", search: opt.search || "", reloads: 0, reload() { this.reloads++; } };   /* opt.search: the page's query (?t=…&on=…); reloads: how often the page asked to be drawn again */
  const ctx = {
    document, location: loc, history: { replaceState: (a, b, h) => { loc.hash = h; } }, window: { addEventListener(t, f) { (wins[t] = wins[t] || []).push(f); }, print() {} },
    localStorage: { getItem: () => null, setItem() {} }, matchMedia: q => q === "(max-width:700px)" ? mq : { matches: false }, CSS: { escape: s => s }, navigator: {},
    Date: class extends Date { constructor(...a) { if (a.length) super(...a); else super(opt.t == null ? Date.UTC(2026, 9, 8, 12) : opt.t); } getDay() { return opt.day == null ? 1 : opt.day; } },
    setTimeout, clearTimeout, URL, Blob: function () {}, console,
    fetch: url => {
      fetched.push(url);
      const k = url in answers ? url : Object.keys(answers).find(a => url.startsWith(a + "&"));
      if (!k && url.startsWith("/api/timetable/reliefs")) return Promise.resolve({ ok: false, status: 403, json: () => Promise.resolve({ error: "Sign in with your own code or password to see reliefs." }) });   /* a test that is not about reliefs: a viewer who is not told them */
      if (!k) return Promise.reject(new Error("no answer for " + url));
      const [status, body, held] = answers[k];   /* held: a promise that holds this answer back */
      if (held) return held.then(() => ({ ok: status < 400, status, json: () => Promise.resolve(JSON.parse(JSON.stringify(body))) }));
      if (opt.hold && k === "/api/today") return opt.hold.then(() => ({ ok: status < 400, status, json: () => Promise.resolve(JSON.parse(JSON.stringify(body))) }));
      return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(JSON.parse(JSON.stringify(body))) });
    }
  };
  ctx.dlg = reg.get("dlg");
  vm.createContext(ctx);
  const d = data(app); if (tweak) tweak(d);   /* tweak: the data as the server cuts it for this view */
  vm.runInContext(`const DATA = ${JSON.stringify(d)}, NAMES = null;`, ctx);
  const shown = [];   /* opt.views: the app put static/myviews.js before the page's script; the tab's own drawing is tests/myviews.test.js's */
  if (opt.views) { vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "static", "myviews.js"), "utf8"), ctx); ctx.MyViews.show = (box, page) => { shown.push(page); box.innerHTML = "<div>My views here</div>"; }; }
  if (opt.hash) loc.hash = opt.hash;
  vm.runInContext(SCRIPT, ctx);
  const tick = () => new Promise(r => setImmediate(r)).then(() => new Promise(r => setImmediate(r))).then(() => new Promise(r => setImmediate(r)));
  const pick = async iso => { reg.get("onDate").listeners.change[0]({ target: { value: iso } }); await tick(); };
  return { run: c => vm.runInContext(c, ctx), view: () => reg.get("view")._html, el: id => reg.get(id), fetched, shown, tick, pick, on, wins, opt, document, focused, made, loc, answers, setNarrow: m => { mq.matches = m; mq.ls.forEach(f => f({ matches: m })); } };
}

const APP = { mode: "teacher", tabs: ["classes", "teachers", "rooms", "students", "lessons", "free", "exams"], pdf: true, logout: "/logout", files: [], dates: true, exams: true, published_at: STAMP };
const LIST = [200, { schedules: [], banner: null }];
const count = (s, w) => s.split(w).length - 1;
/* a page's day list (the phone's drawing) and its grid, each alone: a count in one does not meet the other */
const list = s => s.slice(s.indexOf('class="dwrap"'), s.indexOf('class="gridwrap"'));
const grid = s => s.indexOf('class="gridwrap"') < 0 ? "" : s.slice(s.indexOf('class="gridwrap"'));
const keys = h => [...h.matchAll(/data-key="([^"]+)"/g)].map(m => m[1]).join(",");
const names = (v, from, to) => [...v.split(from)[1].split(to)[0].matchAll(/data-key="([^"]+)"/g)].map(m => m[1]);
let n = 0; const t = async (name, f) => { await f(); n++; };

/* node timetable_page.test.js --views, asked by tests/test_study_periods.py: page data the server made comes in on stdin, and the study boxes and legend lines the page draws from it go out */
function views(asked) {
  const drawn = (P, v) => JSON.parse(P.run(`(v => JSON.stringify({ boxes: v.cells.filter(c => c.study).map(c => [c.d, c.p, c.n, c.title, c.lines]), lines: v.legend.filter(e => e.study).map(e => e.text) }))(${v})`));
  return asked.map(({ data: real, classes, students }) => {
    const P = boot({}, null, d => { for (const k of Object.keys(d)) delete d[k]; Object.assign(d, real); }), all = (keys, f) => Object.fromEntries(keys.map(k => [k, drawn(P, `${f}(${JSON.stringify(k)})`)]));
    return { classes: all(classes, "classView"), students: all(students, "studentView") };
  });
}
if (process.argv[2] === "--views") { console.log(JSON.stringify(views(JSON.parse(fs.readFileSync(0, "utf8"))))); return; }

(async () => {
  await t("a class on a date: one day, lessons that don't happen crossed out, a shortened one says when it runs, the paper drawn", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick();
    P.run('show("classes", "3A")');
    assert.strictEqual(count(P.view(), 'class="row'), 10, "the usual timetable: ten days");
    await P.pick("2026-10-05");
    const v = P.view();
    assert(v.includes('<p class="onday">On Mon 5 Oct (Odd Mon): Sec 3 Exam. Lessons that don&#39;t happen are crossed out.</p>'), v);
    assert.strictEqual(count(v, 'class="row'), 1, "only that day");
    assert.strictEqual(count(v, 'class="cell x"'), 2, "English and the science band are crossed out");
    assert.strictEqual(count(v, 'class="cell exam"'), 1, v);
    assert(v.includes('<span class="t"><span class="tf">7.50–8.50</span><span class="ts">7.50</span></span><b>Sec 3 English Paper 1</b><span class="m">3-01</span>'), v);
    P.run('show("classes", "4A")');
    assert(grid(P.view()).includes("runs 8.20–8.40 only") && !P.view().includes('class="cell x"'), P.view());
  });

  await t("a teacher and a room on a date; a combined venue shows the paper held in one of its rooms", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick(); await P.pick("2026-10-05");
    P.run('show("teachers", "Ms Aisha Rahman")');
    assert(P.view().includes('<span class="t"><span class="tf">7.35–9.00</span><span class="ts">7.35</span></span><b>Invigilate · 3-01</b><span class="m">Sec 3 English Paper 1</span>'), P.view());
    P.run('show("rooms", "3-01")');
    assert(P.view().includes('<b>Exam</b><span class="m">Sec 3 English Paper 1</span>'), P.view());
    P.run('show("rooms", "LT1&2")');
    assert(P.view().includes('<span class="t"><span class="tf">9.45–11.10</span><span class="ts">9.45</span></span><b>Exam</b><span class="m">Sec 3 Pure Chemistry Paper 1 · in LT1</span>'), P.view());
    P.run('show("rooms", "LT2")');
    assert(!P.view().includes("Pure Chemistry"), "LT2 is not part of LT1");
  });

  await t("who's free on a date: duties and exam rooms are busy, a lesson that doesn't happen is not", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick(); await P.pick("2026-10-05");
    P.run("S.ff = { d: 0, from: 1, to: 3 }; show('free', null)");
    let v = P.view();
    assert(v.includes("Duties, events and the rooms they take count as busy; lessons that don't happen do not.") && !v.includes('data-ff="d"'), v);
    let tf = names(v, "Teachers free", "Rooms free");
    assert(!tf.includes("Ms Aisha Rahman") && !tf.includes("Mr Daniel Koh"), "a duty; maths still runs 08:20–08:40: " + tf);
    P.run("S.ff = { d: 0, from: 6, to: 8 }; show('free', null)");
    v = P.view(); tf = names(v, "Teachers free", "Rooms free");
    const rf = names(v, "Rooms free", "Classes with no lesson");
    assert(tf.includes("Ms Grace Yeo") && tf.includes("Ms Aisha Rahman"), "the science band stops: " + tf);
    assert(!rf.includes("LT1") && !rf.includes("LT1&2") && rf.includes("LT2") && rf.includes("3-02"), "LT1 holds a paper: " + rf);
  });

  await t("the load: management's page shows a teacher's figures and the counts on Who's free; a teacher's page has none; the rest stays the committee's", async () => {
    const allow = d => { d.teachers.forEach(r => { r[3] = 24; }); };
    const see = async app => { const P = boot({ "/api/published/exams": LIST }, app, app.load || app.mode === "committee" ? allow : null); await P.tick();
      P.run('show("teachers", "Mr Ben Ong")'); const tv = P.view(); P.run("S.ff = { d: 0, from: 20, to: 21 }; show('free', null)"); const fv = P.view(); P.run('show("classes", "4A")'); return { tv, fv, cv: P.view() }; };
    const plain = await see(APP), head = await see(Object.assign({ load: true }, APP)), com = await see(Object.assign({}, APP, { mode: "committee", tabs: null }));
    for (const w of ["periods a cycle", "allowance", "most in a day", "days teaching", "2 periods"]) {
      assert(!plain.tv.includes(w), "a teacher sees no " + w); assert(head.tv.includes(w), "management sees " + w); assert(com.tv.includes(w), "the committee sees " + w); }
    assert(head.tv.includes("<b>24</b><span>allowance</span>"), head.tv);
    assert(!plain.fv.includes("how many periods they teach") && !plain.fv.includes("<small>") && names(plain.fv, "Teachers free", "Rooms free").length === 4, plain.fv);
    for (const x of [head, com]) assert(x.fv.includes("Teachers show how many periods they teach that day.") && x.fv.includes(">Mr Ben Ong</a> <small>2</small>"), x.fv);
    assert(!head.cv.includes("2 periods") && com.cv.includes("2 periods"), "a class's figures stay with the committee");
  });

  /* Find a time for these teachers: the finder's own tests. ROWS: what the result table says, a line per day; act: a real press on one of its buttons */
  const act = (P, d) => { const b = { dataset: d, matches: () => false, classList: { contains: () => false }, closest: () => null }; P.on.click.forEach(f => f({ target: { closest: s => s.includes("data-act") ? b : null } })); };
  const enter = (P, d, o) => P.on.input.forEach(f => f({ target: Object.assign({ dataset: d, value: "" }, o) }));
  const ZONED = d => { d.staff = [["Mr Ben Ong", 0, 14, 2, "Staff meeting", "", "12.20", "1.00", false, false, 740, 780]]; };
  await t("find a time: the free list and the finder agree on every teacher, day and period, on the usual timetable and on a date", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP, ZONED); await P.tick();
    const all = ["Ms Aisha Rahman", "Mr Ben Ong", "Mr Daniel Koh", "Ms Grace Yeo"];
    const same = days => { let busy = 0; for (const d of days) for (let p = 0; p < 26; p++) {
      P.run(`S.fmode = "time"; S.ff = { d: ${d}, from: ${p}, to: ${p} }; show("free", null)`); const free = names(P.view(), "Teachers free", "Rooms free");
      for (const n of all) { const b = P.run(`dayBusy(${d}).get(${JSON.stringify(n)})`), is = !!(b && b.has(p)); busy += is; assert.strictEqual(free.includes(n), !is, `${n} day ${d} period ${p}`); } } return busy; };
    assert.strictEqual(same([0, 1, 9]), 2 + 2 + 3 + 2 + 2);
    await P.pick("2026-10-05"); assert(same([0]) > 0);
  });
  await t("find a time: only the times every chosen teacher is free, long enough, inside curriculum hours, breaks named", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP, d => { ZONED(d);
      const cut = r => r.slice(0, 18) + "AAAA....";   /* lessons end at 1.40, then after-school periods */
      d.grid["Sec 3"] = d.grid["Sec 3"].map(cut); d.grid["Sec 4"] = d.grid["Sec 4"].map((r, i) => i === 1 ? ".".repeat(26) : cut(r).replace("R", "L")); }); await P.tick();
    P.run('show("free", null)'); act(P, { act: "fmode", v: "find" });
    assert(P.view().includes("<h1") && P.view().includes("Who's free") && P.el("ftout")._html.includes("Choose the teachers"), P.view());
    enter(P, { fp: "Mr Ben Ong" }, { checked: true, type: "checkbox" }); enter(P, { fp: "Ms Grace Yeo" }, { checked: true, type: "checkbox" });
    assert.strictEqual(count(P.el("fpick")._html, 'data-act="fdrop"'), 2);
    const slots = d => P.run(`JSON.stringify(sharedFree(${d}).map(x => [x.from, x.to, x.note]))`);
    /* Mon: science 6-8, English 9-10, the meeting 14-15; what is left is 0-5, 11-13 and 16-17 (too short for an hour) */
    assert.strictEqual(slots(0), JSON.stringify([["7.40", "9.40", "recess for Sec 3"], ["11.20", "12.20", "lunch"]]));
    enter(P, { ft: "n" }, { value: "4" }); assert.strictEqual(slots(0), JSON.stringify([["7.40", "9.40", "recess for Sec 3"]]));
    enter(P, { ft: "n" }, { value: "2" }); assert.strictEqual(JSON.parse(slots(0)).length, 3);
    assert.strictEqual(slots(1), JSON.stringify([["7.40", "1.40", "recess, lunch"]]), "the day ends with the last lesson period; only the levels in school that day are counted");
    const out = P.el("ftout")._html; assert(out.includes("<th>Odd</th>") && out.includes("<th>Even</th>") && count(out, "<tr>") === 6, out);
    act(P, { act: "fdrop", v: "Mr Ben Ong" }); assert.strictEqual(slots(0), JSON.stringify([["7.40", "9.40", "recess for Sec 3"], ["10.40", "1.40", "lunch"]]));
    act(P, { act: "fclear" }); assert(P.el("ftout")._html.includes("Choose the teachers"));
    act(P, { act: "fdept", v: "Teaching" }); assert.strictEqual(count(P.el("fpick")._html, 'data-act="fdrop"'), 4);
    enter(P, { ft: "q" }, { value: "grace" }); const l = P.el("fplist")._html; assert(l.includes("Ms Grace Yeo") && !l.includes("Mr Ben Ong"), l);
    act(P, { act: "fmode", v: "time" }); assert(P.view().includes("Teachers free") && !P.view().includes('id="ftout"'));
  });
  await t("find a time on a date: that day alone, its duties busy, a lesson that stops free", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY], "/api/day?date=2026-10-12": [200, HOLIDAY] }, APP); await P.tick();
    P.run('S.fmode = "find"; S.ft.names = ["Ms Aisha Rahman", "Ms Grace Yeo"]; S.ft.n = 3; show("free", null)'); await P.pick("2026-10-05");
    const out = P.el("ftout")._html; assert(out.includes("Mon 5 Oct") && count(out, "<tr>") === 2 && !out.includes("Even"), out);
    assert(out.includes("9.00–4.20") && !out.includes("7.40"), "the duty is periods 0 to 3, the science band stops: " + out);
    await P.pick("2026-10-12"); assert(P.view().includes("Not a school day."));
  });
  await t("find a time: nobody free together says so, and a name is written safely", async () => {
    const BAD = 'Ms <b>"O\'Neil"</b>';
    const P = boot({ "/api/published/exams": LIST }, APP, d => { d.teachers.push([BAD, BAD, "Teaching", ""]); for (let i = 0; i < 10; i++) d.lessons.push([90 + i, i, 0, 26, "Sec 4", "", ["4A"], "English", "Entire Class", [BAD], "", 0]); }); await P.tick();
    P.run(`S.fmode = "find"; S.ft.names = [${JSON.stringify(BAD)}, "Mr Ben Ong"]; show("free", null)`);
    assert(P.el("ftout")._html.includes("no time when they are all free"), P.el("ftout")._html);
    assert(![P.el("fpick"), P.el("fplist"), P.el("ftout")].some(e => e._html.includes("<b>\"")));
  });

  await t("a holiday says it is not a school day; Usual timetable goes back", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-12": [200, HOLIDAY] }, APP);
    await P.tick(); P.run('show("classes", "3A")'); await P.pick("2026-10-12");
    assert(P.view().includes("<b>Not a school day.</b><br>Mon 12 Oct is outside the terms or a holiday in the school calendar."), P.view());
    P.run("show('free', null)");
    assert(P.view().includes("Not a school day."), P.view());
    P.run('show("classes", "3A")');
    P.el("onUsual").onclick(); await P.tick();
    assert.strictEqual(count(P.view(), 'class="row'), 10);
  });

  await t("a page left open across a publish says so instead of drawing the new answer on the old timetable", async () => {
    const REPUB = "The timetable was published again: reload the page.";
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, Object.assign({}, DAY, { published_at: "2026-10-09T10:00:00" })],
      "/api/day?date=2026-10-06": [409, { error: REPUB, published_at: "2026-10-09T10:00:00" }] }, APP);
    await P.tick(); P.run('show("classes", "3A")');
    await P.pick("2026-10-05");
    assert.strictEqual(P.fetched.pop(), "/api/day?date=2026-10-05&published_at=2026-10-01T08%3A00%3A00", "the page sends the timetable it was drawn from");
    assert.strictEqual(P.el("onmsg").textContent, REPUB);
    assert(!P.view().includes('class="cell x"') && !P.view().includes("onday") && count(P.view(), 'class="row') === 10, P.view());
    await P.pick("2026-10-06");
    assert.strictEqual(P.el("onmsg").textContent, REPUB);
    const Q = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, Object.assign({}, APP, { published_at: null }));
    await Q.tick(); await Q.pick("2026-10-05");
    assert.strictEqual(Q.fetched.pop(), "/api/day?date=2026-10-05", "a page with no stamp (a sample) sends none");
  });

  await t("an event on a date: the class's block, the teacher's duty, the venue, and who's free", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, EVDAY], "/api/day?date=2026-10-06": [200, QUIET] }, APP);
    await P.tick(); await P.pick("2026-10-05");
    P.run('show("classes", "3A")');
    let v = P.view();
    assert(v.includes('<span class="t"><span class="tf">7.40–10.40</span><span class="ts">7.40</span></span><b>Sec 3 Learning Journey</b><span class="m">Off site (museum)</span>'), v);
    assert(v.includes('<p class="onday">On Mon 5 Oct (Odd Mon): Sec 3 Learning Journey. Lessons that don&#39;t happen are crossed out.</p>') && count(v, 'class="cell x"') === 1, v);
    P.run('show("teachers", "Ms Grace Yeo")');
    v = P.view();
    assert(v.includes('<span class="t"><span class="tf">7.40–10.40</span><span class="ts">7.40</span></span><b>At event · Off site (museum)</b><span class="m">Sec 3 Learning Journey · Bus marshal 7.45</span>') && !v.includes("07:45"), v);
    P.run('show("rooms", "LT2")');
    assert(P.view().includes('<span class="t"><span class="tf">7.40–10.40</span><span class="ts">7.40</span></span><b>Event</b><span class="m">Sec 3 Learning Journey</span>') && !P.view().includes("<b>Exam</b>"), P.view());
    P.run('show("rooms", "LT1&2")');
    assert(P.view().includes('<span class="t"><span class="tf">7.40–10.40</span><span class="ts">7.40</span></span><b>Event</b><span class="m">Sec 3 Learning Journey · in LT2</span>'), "a combined venue holds its room's event: " + P.view());
    P.run("S.ff = { d: 0, from: 0, to: 3 }; show('free', null)");
    v = P.view();
    assert(v.includes("Duties, events and the rooms they take count as busy; lessons that don't happen do not."), v);
    const tf = names(v, "Teachers free", "Rooms free"), rf = names(v, "Rooms free", "Classes with no lesson");
    assert(!tf.includes("Ms Grace Yeo") && tf.includes("Ms Aisha Rahman") && tf.includes("Mr Ben Ong"), "she is at the event; 3A's English does not happen: " + tf);
    assert(!rf.includes("LT2") && !rf.includes("LT1&2") && rf.includes("LT1") && rf.includes("3-01"), "the event takes LT2: " + rf);
    await P.pick("2026-10-06");
    P.run('show("classes", "3A")');
    assert(P.view().includes('<p class="onday">On Tue 6 Oct (Odd Tue): no exams, tests or events. This is the usual Odd Tue timetable.</p>'), P.view());
    P.run("show('free', null)");
    assert(P.view().includes('<p class="onday">On Tue 6 Oct (Odd Tue): no exams, tests or events.</p>'), P.view());
  });

  await t("the Exams and events tab draws an event; a student's row has no one going; My exam timetable lists the event's day", async () => {
    const P = boot({ "/api/published/exams": [200, { schedules: [EVROW, STUROW], banner: "Sec 3 Learning Journey: Mon 5 Oct." }] }, APP);
    await P.tick();
    assert(P.el("tabs").innerHTML.includes('data-tab="exams">Exams and events</button>'), P.el("tabs").innerHTML);
    assert(P.el("exbanner").innerHTML === 'Sec 3 Learning Journey: Mon 5 Oct. <a href="#exams" data-tab="exams">See Exams and events</a>', P.el("exbanner").innerHTML);
    P.run("show('exams', null)");
    const v = P.view(), [one, two] = v.split("<h2>").slice(1);
    assert(v.includes('<h1 style="margin:0 0 4px;font-size:20px">Exams and events</h1>'), v);
    assert(one.startsWith("Sec 3 Learning Journey<small>Event · Mon 5 Oct</small></h2>") && one.includes("Classes 3A, 3B · Off site (museum)"), one);
    assert(one.includes("<th>Date</th><th>Time</th>") && one.includes("<tr><td>Mon 5 Oct</td><td>7.40–10.40</td></tr>"), one);
    assert(one.includes("Teacher in charge: Ms Grace Yeo") && one.includes("Going: Ms Grace Yeo, Mr Ben Ong"), one);
    assert(one.includes("<th>Duty</th><th>Who</th><th>Time</th>") && one.includes("<tr><td>Bus marshal</td><td>Ms Grace Yeo</td><td>7.45</td></tr>") && !/\d\d:\d\d/.test(one), one);
    assert(two.startsWith("Sec 3 &lt;i&gt;Trip&lt;/i&gt;<small>Event · Tue 6 Oct–Wed 7 Oct</small></h2>") && two.includes("Classes 3B · Science Centre &amp; museum"), "names are escaped: " + two);
    assert(two.includes("<tr><td>Tue 6 Oct</td><td>7.40–1.00</td></tr><tr><td>Wed 7 Oct</td><td>7.40–10.40</td></tr>"), two);
    assert(!two.includes("Teacher in charge") && !two.includes("Going") && !two.includes("<th>Duty</th>") && !v.includes("<i>"), "a student's row: no one going: " + two);
    const Q = boot({ "/api/published/exams": [200, { schedules: [], banner: null }] }, APP);
    await Q.tick(); Q.run("show('exams', null)");
    assert(Q.view().includes('<div class="empty">No exams, tests or events on the main site now.</div>'), Q.view());
    const ME = { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] };
    const trip = { id: "ev1", name: TRIP, kind: "event", where: "Off site (museum)", papers: [], days: [{ date: "2026-10-05", start: "07:40", end: "10:40", note: "then lessons from 10:40" }] };
    const R = boot({ "/api/me/exams": [200, { schedules: [trip, { id: "x9", name: "Sec 4 Exam", kind: "exam", papers: [] }] }] }, ME);
    await R.tick();
    const m = R.view();
    assert(R.fetched.includes("/api/me/exams") && !R.fetched.includes("/api/published/exams"), R.fetched.join(", "));
    assert(m.startsWith('<div class="card myexams" id="myexams"><h2>My exam timetable</h2><h3>Sec 3 Learning Journey</h3>'), m);
    assert(m.includes("<tr><td>Mon 5 Oct</td><td>Sec 3 Learning Journey · Off site (museum) · 7.40–10.40</td><td>then lessons from 10.40</td></tr>") && !m.includes("10:40"), m);
    assert(!m.includes("Sec 4 Exam"), "a schedule with no papers and no days does not show");
    const N = boot({ "/api/me/exams": [200, { schedules: [Object.assign({}, trip, { days: [] })] }] }, ME);
    await N.tick();
    assert(!N.view().includes("myexams"), "an event with no day for this class shows nothing");
  });

  await t("a teacher's own page (staff mode): My timetable opens first and lists only them; the classes are all there", async () => {
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong", files: [["Class PDFs", "/files/book/classes"]] });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };   /* html_data's staff view */
    const P = boot({ "/api/published/exams": LIST }, STAFF, cut);
    await P.tick();
    const tabs = P.el("tabs").innerHTML;
    assert(tabs.includes('data-tab="teachers">My timetable</button>') && !tabs.includes(">Teachers<"), tabs);
    assert(tabs.indexOf('data-tab="teachers"') < tabs.indexOf('data-tab="classes"'), "My timetable comes first: " + tabs);
    assert.strictEqual(P.run("location.hash"), "#teachers/Mr%20Ben%20Ong");
    assert(P.view().includes("Mr Ben Ong") && count(P.view(), 'class="row') === 10, P.view());
    assert.strictEqual(keys(P.el("list").innerHTML), "Mr Ben Ong");
    assert(!P.el("list").innerHTML.includes('class="grp"'), "no empty department heading: " + P.el("list").innerHTML);
    assert(!P.view().includes("allowance") && !P.view().includes("periods a cycle"), "a staff page has no figures at all (planning figures are the committee's)");
    const box = id => { P.run(`lessonDialog(${id})`); return P.el("dlgB").innerHTML; };
    let b = box(3);
    assert(b.includes('<a data-go="teachers" data-key="Mr Ben Ong">Mr Ben Ong</a>') && b.includes('<a data-go="classes" data-key="4A">4A</a>') && !b.includes('data-go="rooms"') && b.includes("LT2"), b);
    b = box(2);
    assert(!b.includes('data-go="teachers"') && b.includes("Ms Grace Yeo") && !b.includes('data-go="rooms"') && !b.includes('data-go="lessons"') && b.includes("3-02"), "another teacher, the room and all lessons are plain text: " + b);
    P.run('show("teachers", "Ms Grace Yeo")');
    assert.strictEqual(P.run("S.key"), "Mr Ben Ong", "another teacher's timetable is not shown");
    P.run('show("classes", null)');
    assert.strictEqual(keys(P.el("list").innerHTML), "3A,3B,4A");
    assert.strictEqual(P.run('INDEX_OK.filter(e => e.t === "teachers").map(e => e.k).join(",")'), "Mr Ben Ong", "the search finds only them");
    const F = boot({ "/api/published/exams": LIST }, APP);
    F.run('show("teachers", "Mr Ben Ong")'); assert(!F.view().includes("allowance"), "a teacher-mode page has no allowance: it is the committee's figure");
    F.run("lessonDialog(2)"); b = F.el("dlgB").innerHTML;
    assert(b.includes('data-go="teachers" data-key="Ms Grace Yeo"') && b.includes('data-go="rooms" data-key="3-02"') && b.includes('data-go="lessons"'), "the full page keeps every link: " + b);
    const ST = boot({ "/api/published/exams": LIST }, Object.assign({}, APP, { mode: "student", tabs: ["classes", "students", "exams"] }), cut);
    ST.run("lessonDialog(2)"); b = ST.el("dlgB").innerHTML;
    assert(!b.includes('data-go="teachers"') && !b.includes('data-go="rooms"') && !b.includes('data-go="lessons"') && b.includes('data-go="classes" data-key="3A"'), "a student's page: only the classes link: " + b);
    const X = boot({ "/api/published/exams": LIST }, Object.assign({}, STAFF, { tabs: ["classes", "exams"], me: null }), cut);
    await X.tick();
    assert(!X.el("tabs").innerHTML.includes('data-tab="teachers"') && X.run("S.tab") === "classes", X.el("tabs").innerHTML);
  });
  await t("a teacher's Exams tab shows their own duties above the exams; none, no section", async () => {
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };
    const EL = [200, { schedules: [STUROW], banner: null }];
    const DU = { schedules: [{ id: "a1", name: "Sec 3 Exam", kind: "exam", duties: [
      { date: "2026-10-05", start: "09:45", end: "11:10", room: "3-01", label: "Sec 3 Pure Chemistry Paper 1", role: "Chief invigilator" },
      { date: "2026-10-05", start: "07:35", end: "09:00", room: "3-02", label: "Sec 3 English Paper 1 <b>", role: "Invigilate" }] }], lessons: [] };
    const P = boot({ "/api/published/exams": EL, "/api/exams/my-duties": [200, DU] }, STAFF, cut);
    await P.tick(); P.run("show('exams', null)");
    const v = P.view(), i = v.indexOf("Your duties");
    assert(i > 0 && i < v.indexOf("Science Centre"), "the duties come above the exam list: " + v);
    assert(v.includes("<td>7.35–9.00</td><td>3-02</td><td>Sec 3 English Paper 1 &lt;b&gt;</td><td>Invigilate</td>") && v.includes("<td>3-01</td><td>Sec 3 Pure Chemistry Paper 1</td><td>Chief invigilator</td>"), v);
    assert(v.indexOf("7.35–9.00") < v.indexOf("9.45–11.10") && !v.includes("07:35"), "in time order");
    const N = boot({ "/api/published/exams": EL, "/api/exams/my-duties": [200, { schedules: [], lessons: [] }] }, STAFF, cut);
    await N.tick(); N.run("show('exams', null)");
    assert(!N.view().includes("Your duties") && N.view().includes("Science Centre"), N.view());
    const E = boot({ "/api/published/exams": EL, "/api/exams/my-duties": [403, { error: "x" }] }, STAFF, cut);
    await E.tick(); E.run("show('exams', null)");
    assert(!E.view().includes("Your duties"), "no section on an error");
    const F = boot({ "/api/published/exams": LIST }, APP);
    await F.tick(); assert(!F.fetched.includes("/api/exams/my-duties"), "only staff mode asks");
  });
  await t("a programme on the own pages: a row with no place shows none (never the listing's sentence); a leader's duty says who else leads it", async () => {
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Ms Grace Yeo" });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };
    const PW = "Programme: 3 activities over 1 day";
    const DU = { schedules: [
      { id: "p1", name: "Sec 3 Orientation", kind: "event", where: PW, in_charge: "Ms Aisha Rahman", minutes: 100, duties: [
        { date: "2026-10-05", start: "07:30", end: "08:00", duty: "Opening assembly", room: "Hall", for: "everyone", leaders: ["Ms Grace Yeo", "Mr Ben Ong", "Mr Daniel <b>"] },
        { date: "2026-10-05", start: "09:50", end: "10:00", duty: "Recess", room: "", for: "Sec 3", leaders: [] },
        { date: "2026-10-05", start: "10:00", end: "11:00", duty: "Library visit", room: "LT1", for: "3B", leaders: ["Ms Grace Yeo"] }] },
      { id: "ev1", name: TRIP, kind: "event", where: "Off site (museum)", minutes: 180, duties: [{ date: "2026-10-06", start: "07:40", end: "10:40", duty: "Bus marshal" }] }], lessons: [] };
    const P = boot({ "/api/published/exams": [200, { schedules: [], banner: null }], "/api/exams/my-duties": [200, DU] }, STAFF, cut);
    await P.tick(); P.run("show('exams', null)");
    const v = P.view();
    assert(v.includes("<td>7.30–8.00</td><td>Hall</td><td>Sec 3 Orientation</td><td>Opening assembly · with Mr Ben Ong, Mr Daniel &lt;b&gt;</td>"), v);
    assert(v.includes("<td>9.50–10.00</td><td></td><td>Sec 3 Orientation</td><td>Recess</td>") && !v.includes(PW), "no place, and never the listing's sentence: " + v);
    assert(v.includes("<td>10.00–11.00</td><td>LT1</td><td>Sec 3 Orientation</td><td>Library visit</td>"), "led alone: no one else named");
    assert(v.includes("<td>7.40–10.40</td><td>Off site (museum)</td><td>Sec 3 Learning Journey</td><td>Bus marshal</td>"), "a one-block event's day keeps the event's where");
    const ME = { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] };
    const prog = { id: "p1", name: "Sec 3 Orientation", kind: "event", where: PW, papers: [], days: [
      { date: "2026-10-05", start: "07:30", end: "08:00", label: "Opening assembly", where: "Hall", note: "" },
      { date: "2026-10-05", start: "09:50", end: "10:00", label: "Recess", where: "", note: "then lessons as usual" }] };
    const R = boot({ "/api/me/exams": [200, { schedules: [prog] }] }, ME);
    await R.tick();
    const m = R.view();
    assert(m.includes("<tr><td>Mon 5 Oct</td><td>Sec 3 Orientation · Opening assembly · Hall · 7.30–8.00</td><td></td></tr>"), m);
    assert(m.includes("<tr><td>Mon 5 Oct</td><td>Sec 3 Orientation · Recess · 9.50–10.00</td><td>then lessons as usual</td></tr>") && !m.includes(PW), m);
  });
  await t("a teacher-only period: a box on the teacher's own timetable, its line in the legend, nothing in the counts, none on a class, and the teacher busy in Who's free", async () => {
    const ROW = ["Mr Ben Ong", 1, 22, 4, "Zone computing class", "West Zone centre", "3.00", "5.30", false, true, 900, 1050];   /* Odd Tue, periods 22 to 25, runs on to 5.30 */
    const LINE = "Zone computing class · Tue · 3.00 to 5.30 · West Zone centre";
    const withStaff = d => { d.staff = [ROW, ["Mr Ben Ong", 0, null, 0, "Briefing", "", "7.00", "7.30", true, false]]; d.staff_lines = { "Mr Ben Ong": [LINE, "Briefing · Mon · 7.00 to 7.30"] }; };
    const P = boot({ "/api/published/exams": LIST }, APP, withStaff), Q = boot({ "/api/published/exams": LIST }, APP);
    await P.tick(); await Q.tick();
    const tv = P.run('teacherView("Mr Ben Ong")'), tq = Q.run('teacherView("Mr Ben Ong")');
    assert.strictEqual(JSON.stringify(tv.stats), JSON.stringify(tq.stats)); assert.strictEqual(tv.rows.length, tq.rows.length);
    const boxes = tv.cells.filter(c => c.staff);
    assert.strictEqual(boxes.length, 1, "the period with no periods has no box"); assert.strictEqual(boxes[0].title, "Zone computing class");
    assert.strictEqual(JSON.stringify(boxes[0].lines), JSON.stringify(["West Zone centre"])); assert.strictEqual(boxes[0].time, "3.00–5.30"); assert.strictEqual(boxes[0].after, true);   /* the look: the time words are the box's first line, the place its one detail line */
    assert.strictEqual(JSON.stringify(tv.legend.filter(e => e.staff).map(e => e.text)), JSON.stringify([LINE, "Briefing · Mon · 7.00 to 7.30"]));
    assert.strictEqual(tv.cells.length, tq.cells.length + 1);
    P.run('show("teachers", "Mr Ben Ong")'); const h = P.view();
    const box = h.match(/<div class="cell staff"[^>]*>.*?<\/div>/)[0];
    assert(!box.includes("data-id") && box.includes("Zone computing class") && box.includes("3.00–5.30") && !box.includes("(to ") && box.includes("West Zone centre"), box);
    assert(h.includes('<i class="sw staff"></i><span>Zone computing class · Tue · 3.00 to 5.30 · West Zone centre</span>'), "the legend line");
    assert(!Q.view().includes("staff"), "no staff data: as it was");
    const cv = P.run('classView("4A")'); assert(!cv.cells.some(c => c.staff) && !cv.legend.some(e => e.staff));
    P.run('S.ff = { d: 1, from: 22, to: 23 }; show("free", null)'); assert(!P.view().includes('data-key="Mr Ben Ong"'), "busy in the period: " + P.view());
    P.run('S.ff = { d: 1, from: 1, to: 3 }; show("free", null)'); assert(P.view().includes('data-key="Mr Ben Ong"'), "free at the start of the day");
    P.run('S.ff = { d: 0, from: 22, to: 23 }; show("free", null)'); assert(P.view().includes('data-key="Mr Ben Ong"'), "another day");
    P.run('S.ff = { d: 1, from: 18, to: 21 }; show("free", null)'); assert(P.view().includes('data-key="Mr Ben Ong"'), "the period has not begun");
  });

  await t("a teacher-only period on the new look: placed by its real minutes (not cut to the day), counted by the page's span, and a lesson for the break rule", async () => {
    const BOX = ["Mr Ben Ong", 1, 22, 4, "Zone computing class", "West Zone centre", "3.00", "5.30", false, true, 900, 1050];   /* Tue 3.00 to 5.30, past the day's end */
    const LATE = d => { d.staff = [BOX]; d.staff_lines = { "Mr Ben Ong": ["Zone computing class · Tue · 3.00 to 5.30 · West Zone centre"] }; };
    const P = boot({ "/api/published/exams": LIST }, APP, LATE), Q = boot({ "/api/published/exams": LIST }, APP);
    await P.tick(); await Q.tick();
    const tv = P.run('teacherView("Mr Ben Ong")'), tq = Q.run('teacherView("Mr Ben Ong")');
    const box = tv.cells.find(c => c.staff);
    assert.strictEqual(JSON.stringify([box.a, box.b]), JSON.stringify([900, 1050]), "placed by its own minutes, to its real end");
    assert.strictEqual(box.time, "3.00–5.30"); assert.strictEqual(box.start, "3.00");
    assert.strictEqual(JSON.stringify(P.run('(v => [cellTime(v.cells.find(c => c.staff)), cellStart(v.cells.find(c => c.staff))])(teacherView("Mr Ben Ong"))')), JSON.stringify(["3.00–5.30", "3.00"]));
    /* the span: the page runs to the box when it ends after the last lesson; a period with no box does not stretch it */
    const last = Math.max(...tq.cells.map(c => c.b)), spanQ = Q.run('spanOf(teacherView("Mr Ben Ong"))'), spanP = P.run('spanOf(teacherView("Mr Ben Ong"))');
    assert(last < 980 && spanQ[1] === last, "the lessons end before 4.20: " + last);
    assert.strictEqual(spanP[1], 1050, "the page reaches the box's real end, 5.30");
    const ONLYLINE = d => { d.staff = [["Mr Ben Ong", 0, null, 0, "Briefing", "", "7.00", "7.30", true, false, null, null]]; d.staff_lines = { "Mr Ben Ong": ["Briefing · Mon · 7.00 to 7.30"] }; };
    const R = boot({ "/api/published/exams": LIST }, APP, ONLYLINE); await R.tick();
    assert.strictEqual(JSON.stringify(R.run('spanOf(teacherView("Mr Ben Ong"))')), JSON.stringify(spanQ), "a legend-only period does not stretch the page");
    assert.strictEqual(R.run('teacherView("Mr Ben Ong").cells.filter(c => c.staff).length'), 0);
    /* a break before a box: drawn on that day when the box is what follows it, not without the box */
    const day = box.d, bandsP = P.run(`bandsOf(teacherView("Mr Ben Ong"), ${day})`), bandsQ = Q.run(`bandsOf(teacherView("Mr Ben Ong"), ${day})`);
    const lastQ = Math.max(0, ...tq.cells.filter(c => c.d === day).map(c => c.a));
    assert(bandsP.length >= bandsQ.length, "the box can only add bands");
    const early = P.run(`(v => { v.cells = v.cells.filter(c => c.staff || c.d !== ${day}); return [bandsOf(v, ${day}).map(x => x.name), v.cells.filter(c => c.d === ${day}).length]; })(teacherView("Mr Ben Ong"))`);
    assert.strictEqual(early[1], 1, "the box alone on its day"); assert(early[0].length > 0, "bands before a box that is all that follows them: " + JSON.stringify(early));
    const none = P.run(`(v => { v.cells = v.cells.filter(c => !c.staff && c.d !== ${day}); v.cells.push({ d: ${day}, a: 460, b: 480, title: "x", lines: [] }); return bandsOf(v, ${day}).map(x => x.name); })(teacherView("Mr Ben Ong"))`);
    assert.strictEqual(none.length, 0, "no later lesson or box: no band: " + JSON.stringify(none));
    /* the page: a staff box has its own look, no data-id, the time first, then the name, then the place */
    P.run('show("teachers", "Mr Ben Ong")'); const h = P.view(), cell = h.match(/<div class="cell staff[^"]*"[^>]*>.*?<\/div>/)[0]; assert(!cell.includes("cut-r") && !cell.includes("cut-l"), "nothing is cut: " + cell);
    assert(!cell.includes("data-id") && /class="tf">3\.00–5\.30</.test(cell) && /class="ts">3\.00</.test(cell), cell);
    const inner = cell.slice(cell.indexOf('><span class="t">')); assert(inner.indexOf("3.00–5.30") < inner.indexOf("<b>Zone computing class</b>") && inner.indexOf("<b>") < inner.indexOf("West Zone centre"), cell);
    assert(cell.includes('title="Zone computing class\n3.00–5.30\nWest Zone centre"'), "the hover holds the name, the time words and the place: " + cell);
  });

  await t("in staff mode a teacher's own periods come by a request of their own; a failed answer changes nothing", async () => {
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };
    const ROW = ["Mr Ben Ong", 1, 22, 4, "Zone computing class", "West Zone centre", "3.00", "5.30", false, true];
    const EL = [200, { schedules: [], banner: null }];
    const P = boot({ "/api/published/exams": EL, "/api/exams/my-duties": [200, { schedules: [], lessons: [] }], "/api/timetable/my-periods": [200, { staff: [ROW], lines: ["Zone computing class · Tue · 3.00 to 5.30 · West Zone centre"] }] }, STAFF, cut);
    await P.tick(); P.run('show("teachers", "Mr Ben Ong")'); await P.tick();
    const v = P.view(); assert(P.fetched.includes("/api/timetable/my-periods"));
    assert(v.includes('class="cell staff"') && v.includes("Zone computing class") && v.includes("Zone computing class · Tue · 3.00 to 5.30"), v);
    const F = boot({ "/api/published/exams": EL, "/api/timetable/my-periods": [403, { error: "x" }] }, STAFF, cut);
    await F.tick(); F.run('show("teachers", "Mr Ben Ong")'); assert(!F.view().includes("staff") && F.view().includes('class="cell'), "a refusal leaves the page as it was");
    const G = boot({ "/api/published/exams": EL }, STAFF, cut); await G.tick(); G.run('show("teachers", "Mr Ben Ong")'); assert(!G.view().includes("cell staff"), "no answer at all");
    const O = boot({ "/api/published/exams": LIST }, APP); await O.tick(); assert(!O.fetched.includes("/api/timetable/my-periods"), "only staff mode asks");
  });

  await t("a teacher-only period in the phone's day list: in time order with the time words, no lesson id, a lesson for the break rule, only on the teacher's own page, and in staff mode after the fetch", async () => {
    const BOX = ["Mr Ben Ong", 1, 22, 4, "Zone computing class", "West Zone centre", "3.00", "5.30", false, true, 900, 1050];   /* Odd Tue */
    const MON = ["Mr Ben Ong", 0, 3, 2, "Staff meeting", "Hall", "9.40", "10.20", false, false, 580, 620];   /* Odd Mon, beside the date's lesson */
    const LATE = d => { d.staff = [BOX, MON, ["Mr Ben Ong", 0, null, 0, "Briefing", "", "7.00", "7.30", true, false, null, null]]; d.staff_lines = { "Mr Ben Ong": ["Zone computing class · Tue · 3.00 to 5.30 · West Zone centre", "Briefing · Mon · 7.00 to 7.30"] }; };
    const P = boot({ "/api/published/exams": LIST }, APP, LATE); await P.tick();
    P.run('show("teachers", "Mr Ben Ong")'); P.run("pickDay(1)");
    const L = list(P.view()), ITEM = '<div class="tm">3.00–5.30</div><div class="it staff"><b>Zone computing class</b><span>West Zone centre</span></div>';
    assert(L.includes(ITEM), "the time words at the left, the name, the place; no lesson id, no tab stop: " + L);
    assert(!/class="it staff"[^>]*(data-id|tabindex|style)/.test(L), "no id, no subject colour");
    assert(!L.includes("Briefing") && count(L, "Zone computing class") === 1, "a period with no box is not listed");
    assert(PAGE.includes(".dlist .it.staff") && /\.dlist \.it\.staff[^{]*\{[^}]*background:#fff;border:1\.5px solid #5B6677/.test(PAGE), "white with the dark outline");
    assert(/:root\[data-theme="dark"\] \.dlist \.it\.staff/.test(PAGE) && /\.dlist \.it\.staff b\{color:#1B2330\}/.test(PAGE), "the same in the dark theme, with dark text");
    /* time order with a lesson at the same time beside it; neither hides the other */
    const order = P.run(`(v => { v.cells.push({ d: 1, a: 905, b: 940, title: "Sample lesson", lines: [], color: "Sample", id: 99, ix: [] }); return dayItems(v, 1).map(x => [x.a, x.name || x.c.title, !!(x.c && x.c.staff)]); })(teacherView("Mr Ben Ong"))`);
    const ia = order.findIndex(x => x[1] === "Zone computing class"), ib = order.findIndex(x => x[1] === "Sample lesson");
    assert(ia >= 0 && ib === ia + 1 && order[ia][2] === true && order.every((x, i) => !i || x[0] >= order[i - 1][0]), "both listed, in time order: " + JSON.stringify(order));
    /* a tap on it opens nothing: it does not match the list's lesson selector, and no dialog text appears */
    P.el("dlgT").innerHTML = ""; P.el("dlgB").innerHTML = "";
    P.on.click[0]({ target: { dataset: {}, closest: () => null, matches: () => false, classList: { contains: () => false } } });
    for (const f of P.on.keydown) f({ key: "Enter", target: { closest: () => null } });
    assert.strictEqual(P.el("dlgT").innerHTML + P.el("dlgB").innerHTML, "", "no dialog");
    assert.strictEqual(P.run("lessonDialog(NaN)"), undefined, "a period has no lesson to open");
    assert.strictEqual(P.el("dlgT").innerHTML, "");
    /* it is no lesson: nothing counts it */
    const Q = boot({ "/api/published/exams": LIST }, APP); await Q.tick();
    assert.strictEqual(JSON.stringify(P.run('teacherView("Mr Ben Ong").stats')), JSON.stringify(Q.run('teacherView("Mr Ben Ong").stats')));
    /* a break before it: listed when the period is the only thing after the break */
    const only = P.run(`(v => { v.cells = v.cells.filter(c => c.staff || c.d !== 1); return dayItems(v, 1).map(x => x.name || x.c.title); })(teacherView("Mr Ben Ong"))`);
    assert(only.length > 1 && only[only.length - 1] === "Zone computing class" && only.slice(0, -1).every(x => x !== "Zone computing class"), "the breaks before the period: " + JSON.stringify(only));
    const none = P.run(`(v => { v.cells = v.cells.filter(c => !c.staff && c.d !== 1); v.cells.push({ d: 1, a: 460, b: 480, title: "x", lines: [] }); return dayItems(v, 1).map(x => x.name || x.c.title); })(teacherView("Mr Ben Ong"))`);
    assert.strictEqual(JSON.stringify(none), JSON.stringify(["x"]), "no later lesson or period: no break");
    /* a class's list holds no period; the grid keeps it for the teacher */
    P.run('show("classes", "4A")'); P.run("pickDay(1)"); assert(!list(P.view()).includes("Zone computing class"), "no period on a class's list");
    /* the view on one date: that timetable day's period */
    const D = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP, LATE); await D.tick();
    D.run('show("teachers", "Mr Ben Ong")'); await D.pick("2026-10-05");
    assert(list(D.view()).includes('<div class="tm">9.40–10.20</div><div class="it staff"><b>Staff meeting</b><span>Hall</span></div>'), "the date's list: " + list(D.view()));
    /* staff mode: after the fetch answers, the viewer's own period is in the list */
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };
    const S2 = boot({ "/api/published/exams": LIST, "/api/exams/my-duties": [200, { schedules: [], lessons: [] }], "/api/timetable/my-periods": [200, { staff: [BOX], lines: ["Zone computing class · Tue · 3.00 to 5.30 · West Zone centre"] }] }, STAFF, cut);
    S2.run('show("teachers", "Mr Ben Ong")'); assert(!list(S2.view()).includes("Zone computing class"), "before the answer");
    await S2.tick(); S2.run("pickDay(1)"); assert(list(S2.view()).includes(ITEM), "after the answer: " + list(S2.view()));
    await S2.tick(); S2.run("S.pd = 0; redraw()");
    const S3 = boot({ "/api/published/exams": LIST, "/api/exams/my-duties": [200, { schedules: [], lessons: [] }], "/api/timetable/my-periods": [200, { staff: [BOX], lines: [] }] }, STAFF, cut);
    S3.run('show("teachers", "Mr Ben Ong")'); S3.run("S.pd = 1"); await S3.tick(); assert(list(S3.view()).includes(ITEM), "the fetch's own redraw draws the list too: " + list(S3.view()));
  });

  /* study periods: [day, first period, periods, name, from, to, start and end in minutes, who (class -> its free groups, none = the whole class), week and days with the times, the row's index] */
  const STUDY = (who, d = 1, p = 6, n = 3, row = 0) => [d, p, n, "Self-study", "9.40", "10.40", 580, 640, who, "Odd Tue \u00b7 9.40 to 10.40", row];
  const studyBoxes = (P, code) => JSON.parse(P.run(`JSON.stringify(${code}.cells.filter(c => c.study).map(c => [c.d, c.a, c.b, c.title, c.lines]))`));
  const studyLines = (P, code) => JSON.parse(P.run(`JSON.stringify(${code}.legend.filter(e => e.study).map(e => e.text))`));
  await t("a study period: a box on the class's timetable and its day list, one legend line for each row, no lesson id, nothing in the counts", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP, d => { d.study = [STUDY({ "3A": ["3XY1", "3XY2"], "3B": [] }), STUDY({ "3A": ["3XY2"] }, 6)]; }), Q = boot({ "/api/published/exams": LIST }, APP);
    await P.tick(); await Q.tick();
    assert.deepStrictEqual(studyBoxes(P, 'classView("3A")'), [[1, 580, 640, "Self-study", ["3XY1, 3XY2"]], [6, 580, 640, "Self-study", ["3XY2"]]]);
    assert.deepStrictEqual(studyLines(P, 'classView("3A")'), ["Self-study \u00b7 3XY1, 3XY2 \u00b7 Odd Tue \u00b7 9.40 to 10.40"]);
    assert.deepStrictEqual(studyLines(P, 'classView("3B")'), ["Self-study \u00b7 whole class \u00b7 Odd Tue \u00b7 9.40 to 10.40"]);
    assert.strictEqual(P.run('JSON.stringify([classView("3A").stats, classView("3A").rows.length, classView("4A")])'), Q.run('JSON.stringify([classView("3A").stats, classView("3A").rows.length, classView("4A")])'));
    P.run('show("classes", "3A")'); P.run("pickDay(1)"); const h = P.view(), g = grid(h), box = g.match(/<div class="cell study"[^>]*>.*?<\/div>/)[0];
    assert.strictEqual(count(g, 'class="cell study"'), 2); assert(!box.includes("data-id") && !box.includes("--t:") && box.includes("<b>Self-study</b>") && box.includes("9.40\u201310.40") && box.includes("3XY1, 3XY2"), box);
    assert(box.includes('title="Self-study\n9.40\u201310.40\n3XY1, 3XY2"'), box);
    assert(list(h).includes('<div class="tm">9.40\u201310.40</div><div class="it study"><b>Self-study</b><span>3XY1, 3XY2</span></div>'), list(h));
    assert.strictEqual(count(h, '<i class="sw study"></i><span>Self-study'), 1);
    /* the dark theme, chosen or the system's: a dark grey box with the dashed outline and light text */
    for (const [r, from] of [[':root[data-theme="dark"]', "\n"], [':root:not([data-theme="light"])', "\n@media (prefers-color-scheme:dark){"]]) {
      const all = (...s) => s.map(x => `${r} ${x}`).join(",");
      assert(PAGE.includes(from + all(".cell.study", ".dlist .it.study", ".legend .sw.study") + "{--a:#8792A2;background:var(--soft);border-color:#8792A2}" + all(".cell.study b", ".dlist .it.study b") + "{color:var(--ink)}"
        + all(".cell.study .t", ".cell.study .m", ".dlist .it.study span") + "{color:var(--sub)}"), "dark: " + r);
    }
    assert(/\.cell\.study\{[^}]*background:#F4F6F8;border:1\.5px dashed #8A94A3/.test(PAGE) && /\.it\.study\{[^}]*background:#F4F6F8;border:1\.5px dashed #8A94A3/.test(PAGE), "light grey with a dashed outline in the light theme");
    /* teachers, rooms and the lists are as they were */
    for (const v of ['teacherView("Ms Grace Yeo")', 'roomView("3-02")']) assert.strictEqual(P.run(`JSON.stringify(${v})`), Q.run(`JSON.stringify(${v})`));
    /* the Lessons tab: the box on the class grids, faded with a filter on; the one-page map holds lessons only */
    P.run('show("lessons", null, { filters: { cls: "3A" } })'); const G = P.el("ltab").innerHTML; assert(G.includes('class="cell dim study"'), G);
    for (const X of [P, Q]) X.run('S.lview = "page"; show("lessons", null, { filters: {} })');
    assert.strictEqual(P.el("ltab").innerHTML, Q.el("ltab").innerHTML, "the one-page map is as it was");
  });
  await t("a study period on a student's timetable: only for their class and group, and not when their own lesson is then", async () => {
    const at = (who, d, p, n) => async (cls, groups) => { const P = boot({ "/api/published/exams": LIST }, APP, x => { x.study = [STUDY(who, d, p, n)]; }); await P.tick(); const v = `personalView("${cls}", ${JSON.stringify(groups)}, {})`; return [studyBoxes(P, v), studyLines(P, v)]; };
    const tue = at({ "3A": ["3XY1", "3XY2"] }, 1, 6, 3), box = [[1, 580, 640, "Self-study", []]];
    assert.deepStrictEqual(await tue("3A", ["3XY1"]), [box, ["Self-study \u00b7 3XY1 \u00b7 Odd Tue \u00b7 9.40 to 10.40"]]);
    assert.deepStrictEqual(await tue("3A", ["3CS1"]), [[], []], "another group"); assert.deepStrictEqual(await tue("3B", ["3XY1"]), [[], []], "another class");
    assert.deepStrictEqual(await at({ "3A": [] }, 1, 6, 3)("3A", []), [box, ["Self-study \u00b7 whole class \u00b7 Odd Tue \u00b7 9.40 to 10.40"]]);
    const mon = at({ "3A": ["3XY1"] }, 0, 8, 3);   /* Odd Mon: 3CS1 has periods 6 to 8 */
    assert.deepStrictEqual(await mon("3A", ["3XY1", "3CS1"]), [[], []], "their own lesson then"); assert.strictEqual((await mon("3A", ["3XY1"]))[0].length, 1);
    assert.strictEqual((await at({ "3A": ["3XY1"] }, 0, 9, 3)("3A", ["3XY1", "3CS1"]))[0].length, 1, "a lesson that ends as the box starts");
    /* a student's own page, and one where the box is all there is */
    const me = Object.assign({}, APP, { mode: "personal", tabs: [], exams: false, dates: false });
    const M = boot({}, me, d => { d.students = [["3A-01", "Student 3A-01", "3A", ["3XY1"]]]; d.lessons = []; d.study = [STUDY({ "3A": ["3XY1"] })]; }); await M.tick();
    assert(count(M.view(), 'class="cell study"') === 1 && !M.view().includes("No lessons.</div>\n") && count(M.view(), 'class="sw study"') === 1, M.view());
  });
  await t("a study period on a date with an exam over it: both are drawn, the box not crossed out", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP, d => { d.study = [[0, 1, 3, "Self-study", "8.00", "9.00", 480, 540, { "3A": [] }, "Odd Mon \u00b7 8.00 to 9.00", 0]]; });
    await P.tick(); P.run('show("classes", "3A")'); await P.pick("2026-10-05");
    for (const [part, c] of [[grid(P.view()), "cell"], [list(P.view()), "it"]]) assert(count(part, `class="${c} study"`) === 1 && count(part, `class="${c} exam"`) === 1, part);
  });
  await t("page data with no study key draws no study box", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP); await P.tick(); P.run('show("classes", "3A")'); assert(!P.view().includes("study"), P.view());
  });

  await t("the clock sums: times in minutes, breaks kept only before a later lesson, the page's span and hour marks", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP);
    await P.tick();
    assert.strictEqual(P.run('clk(480) + " " + clk(780) + " " + clk(760)'), "8.00 1.00 12.40");
    /* 3A: English at p0 n2 on Odd Mon */
    assert.strictEqual(P.run('JSON.stringify(classView("3A").cells.filter(c => c.d === 0).map(c => [c.a, c.b, cellTime(c)]))'),
      JSON.stringify([[460, 500, "7.40–8.20"], [580, 640, "9.40–10.40"]]));
    assert.strictEqual(P.run('cellTime({ a: 740, b: 760 })'), "12.20–12.40");   /* the full time for every lesson: the box's real width decides what shows */
    assert.strictEqual(P.run('cellStart({ a: 740, b: 760 })'), "12.20");
    /* recess (9.00–9.20) has the science band after it; lunch (11.00–11.40) has nothing after it */
    assert.strictEqual(P.run('JSON.stringify(bandsOf(classView("3A"), 0))'), JSON.stringify([{ a: 540, b: 560, name: "Recess" }]));
    assert.strictEqual(P.run('JSON.stringify(bandsOf(classView("3A"), 1))'), "[]");   /* a day with no lessons: no bands */
    assert.strictEqual(P.run('JSON.stringify(spanOf(classView("3A")))'), "[460,640]");
    assert.strictEqual(P.run('spanOf({ cells: [], codes: null })'), null);
    assert.strictEqual(P.run('JSON.stringify(bandsOf({ cells: [], codes: null }, 0))'), "[]");
    assert.strictEqual(P.run('JSON.stringify(hourMarks(460, 800).map(h => h.text + (h.sub ? " " + h.sub : "")))'),
      JSON.stringify(["8 am", "9", "10", "11", "12 noon", "1 pm"]));
    assert.strictEqual(P.run('JSON.stringify(hourMarks(790, 900).map(h => h.text + (h.sub ? " " + h.sub : "")))'), JSON.stringify(["2 pm", "3"]));
    assert.strictEqual(P.run('JSON.stringify(hourMarks(460, 800).map(h => h.m))'), JSON.stringify([480, 540, 600, 660, 720, 780]));
    /* lanes: lessons that overlap in time share a row, the rest do not */
    assert.strictEqual(P.run('const ls = lanes([{ d: 0, a: 460, b: 500, p: 0, n: 2 }, { d: 0, a: 480, b: 540, p: 1, n: 3 }, { d: 0, a: 540, b: 560, p: 4, n: 1 }]); JSON.stringify([...ls.values()])'),
      JSON.stringify([[0, 2], [1, 2], [0, 1]]));
  });

  await t("the clock sums on a school of 35-minute periods, and on one with no start time", async () => {
    const clock = m => `${((Math.floor(m / 60) + 11) % 12) + 1}.${String(m % 60).padStart(2, "0")}`;
    const A = boot({ "/api/published/exams": LIST }, APP, d => {
      d.school.period_minutes = 35; d.school.start_time = "07:30";
      d.times = d.times.map((_, p) => [clock(450 + 35 * p), clock(485 + 35 * p)]);
    });
    await A.tick();
    assert.strictEqual(A.run('JSON.stringify(hourMarks(450, 660).map(h => h.m))'), JSON.stringify([480, 540, 600, 660]));
    assert.strictEqual(A.run('JSON.stringify(classView("4A").cells.filter(c => c.p === 1).map(cellTime))'), JSON.stringify(["8.05–9.15"]));
    const B = boot({ "/api/published/exams": LIST }, APP, d => { delete d.school.start_time; delete d.school.period_minutes; d.lessons.push([4, 0, 20, 1, "Sec 4", "", ["4A"], "English", "Entire Class", ["Mr Ben Ong"], "LT2", 0]); });
    await B.tick();
    assert.strictEqual(B.run('classView("3A").cells[0].a'), 460, "the fallback reads the times");
    assert.strictEqual(B.run('classView("4A").cells.filter(c => c.p === 20)[0].a'), 860, "after noon the minutes go on past 720");
  });

  await t("the date view's span: the whole page's, widened by that day's exam, event or duty", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick();
    P.run('show("classes", "3A")'); await P.pick("2026-10-05");
    assert.strictEqual(P.run("JSON.stringify(S.current.span)"), "[460,640]");
    assert.strictEqual(P.run("JSON.stringify(S.current.cells.filter(c => c.exam).map(c => [c.a, c.b]))"), "[[470,530]]");
    P.run('show("teachers", "Ms Aisha Rahman")'); await P.tick();
    assert.strictEqual(P.run("S.current.span[0]"), 455);
    /* a room with no lesson at all: its span is its paper's start and end */
    P.run('show("rooms", "LT1")'); await P.tick();
    assert.strictEqual(P.run("JSON.stringify(S.current.span)"), "[585,670]");
  });

  await t("spanOf starts at a kept band that comes before the first lesson", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP, d => { d.grid["Sec 3"][0] = "F" + d.grid["Sec 3"][0].slice(1); d.lessons[0][2] = 1; });
    await P.tick();
    assert.strictEqual(P.run('JSON.stringify(bandsOf(classView("3A"), 0)[0])'), JSON.stringify({ a: 460, b: 480, name: "Assembly" }));
    assert.strictEqual(P.run('spanOf(classView("3A"))[0]'), 460, "the assembly, not the lesson's 480");
  });
  await t("the grid on the clock: an hour row above each week, the time first in a lesson's box, a band only before a lesson, the new note", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP);
    await P.tick();
    P.run('show("classes", "3A")'); let h = P.view();
    assert(count(h, 'class="ruler"') === 2 && h.includes(">ODD WEEK<") && h.includes(">EVEN WEEK<"), "an hour row above each week");
    assert(count(h, 'class="row') === 10, "ten day rows");
    assert(h.includes('<span class="t"><span class="tf">7.40–8.20</span><span class="ts">7.40</span></span><b>EL</b>'), "the time comes first in a lesson's box");
    assert(count(grid(h), ">Recess<") === 1 && !grid(h).includes(">Lunch<"), "a band only where a lesson follows: " + count(grid(h), ">Recess<"));
    assert(h.includes("8<small>am</small>") && !h.includes(">noon<"), "3A's page ends at 10.40");
    assert(!h.includes("after school") && !/class="cell[^"]* ext/.test(h), "no after-school mark");
    assert(h.includes("Striped bands are breaks. Click a lesson for every group, teacher and room in it."));
    assert(!h.includes("Times are period start times"));
    assert(h.includes('<div class="gridwrap"><div class="tt" style="--w:324px">'), "the span, 7.40 to 10.40, at 1.8 pixels a minute");
    assert(/@container \(max-width:\s*\d+px\)\s*\{\s*\.cell \.tf\{display:none\}\s*\.cell \.ts\{display:inline\}/.test(PAGE) && PAGE.includes(".cell{container-type:inline-size}"), "a narrow box shows the start alone, judged by its real width");
    assert(/\.tt \.dl,\.tt \.wk\{position:sticky;left:0;z-index:3;background:/.test(PAGE), "the day names stay in place when the grid moves sideways");
    /* a lone zero-length cell: the span is one minute, nothing divides by zero */
    const z = P.run('gridHTML({ cells: [{ d: 0, a: 500, b: 500, exam: true, title: "X", lines: [], when: "w" }], codes: null })');
    assert(z.includes('--w:1.8px') && !/NaN|Infinity/.test(z), z.slice(0, 300));
    assert(h.includes('<div class="bk v"') && h.includes("<span>Recess</span>"), "a 20-minute band is turned on its side, its name whole");
    assert(h.includes('<b>EL</b><span class="m">3-01 · Ms Aisha Rahman</span></div>'), "one detail line, joined with a dot: the room, then the teacher");
    assert(count(h, '<i class="vl h"') === 3 * 10 && h.includes('<i class="vl"'), "a strong line at 8, 9 and 10 on each day, faint lines at period edges");
    assert(count(h, 'class="track" style="--h:62px"') === 10, "a row with nothing side by side is 62px");
    assert(PAGE.includes(".tt .track{position:relative;height:var(--h)}"), "the track's height comes from --h");
    assert(/@media print\{[^\n]*\.tt \.track\{height:calc\(var\(--h\) \* 56 \/ 62\)\}\.tt \.row\{break-inside:avoid\}\.tt \.ruler\{break-after:avoid\}/.test(PAGE), "print: 56px rows, a row never split, an hour row kept with its row");
  });

  await t("the phone's day list: ties, no breaks, focus kept, and which day it opens on", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP);
    await P.tick();
    assert.strictEqual(P.run('JSON.stringify(dayItems({ cells: [{ d: 0, a: 540, b: 560, title: "X" }], codes: null }, 0).map(x => x.name || x.c.title))'), '["X"]', "no codes: the lessons only");
    assert.strictEqual(P.run('JSON.stringify(dayItems({ cells: [{ d: 0, a: 540, b: 560, title: "X" }], codes: null }, 1))'), "[]");
    P.run('bandsOf = (v, d) => [{ a: 540, b: 560, name: "Recess" }]');
    assert.strictEqual(P.run('JSON.stringify(dayItems({ cells: [{ d: 0, a: 540, b: 560, title: "X" }] }, 0).map(x => x.name || x.c.title))'), '["Recess","X"]', "same start and end: the break first");
    P.run('show("classes", "3A")');
    P.run("pickDay(2)"); P.run("pickWeek(1)"); P.run("pickWhole(true)"); P.run("pickWhole(false)");
    assert.deepStrictEqual(P.focused, ['[data-pd="2"]{"preventScroll":true}', '[data-pw="1"]{"preventScroll":true}', '[data-pv="week"]{"preventScroll":true}', '[data-pv="day"]{"preventScroll":true}'], "focus goes back to the button just pressed (the fake DOM only shows that the page asks for it)");
    const O = boot({ "/api/published/exams": LIST }, APP, d => { d.days = ["Mon", "Tue", "Wed", "Thu", "Fri"]; d.school.weeks = 1; d.lessons = d.lessons.filter(r => r[1] < 5); });
    const sd = (a, w) => P.run(`startDay(${a}, "${w}")`);
    assert.strictEqual(sd('{ date: "2026-10-08", day: "Odd Thu", calendar: true }', "Mon"), 3);
    assert.strictEqual(sd('{ date: "2026-10-22", day: "Even Thu", calendar: true }', "Mon"), 8);
    assert.strictEqual(sd('{ date: "2026-10-10", day: null, calendar: true }', "Sat"), 0, "not a school day: the first day");
    assert.strictEqual(sd('{ date: "2026-10-08", day: null, calendar: false }', "Thu"), 3, "the calendar cannot say: the device's weekday, first week");
    assert.strictEqual(sd("null", "wed"), 2);
    assert.strictEqual(sd("null", "Sun"), 0);
    assert.strictEqual(sd('{ date: "2026-10-08", day: "Odd Xyz", calendar: true }', "Fri"), 4, "a day that is not one of ours: the device's weekday");
    assert.strictEqual(O.run('startDay({ day: "Wed", calendar: true }, "Mon")'), 2, "a one-week school, bare day names");
    assert.strictEqual(O.run('startDay(null, "Fri")'), 4);
    const TODAY = [200, { date: "2026-10-08", day: "Odd Thu", calendar: true }];
    const THU = { day: 4 };   /* the device says Thursday, so the fallback must give 3 and cannot pass by leaving 0 */
    /* narrow: asked once, opens on the app's day */
    const N = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true);
    await N.tick(); N.run('show("classes", "3A")');
    assert(list(N.view()).includes('<button data-pd="3" aria-pressed="true" class="on">Thu</button>'), list(N.view()));
    N.run('show("classes", "3B")'); await N.tick();
    assert.deepStrictEqual(N.fetched.filter(u => u === "/api/today"), ["/api/today"], "once, also after a second show");
    N.setNarrow(true); await N.tick(); assert.strictEqual(N.fetched.filter(u => u === "/api/today").length, 1, "nothing after its first answer");
    /* failures: the device's weekday, and no message */
    for (const ans of [{ "/api/today": [401, { error: "Sign in again" }] }, { "/api/today": [403, { error: "Choose a new password first." }] }, {}, { "/api/today": [200, { error: "x" }] }]) {
      const F = boot(Object.assign({ "/api/published/exams": LIST }, ans), APP, null, true, THU); await F.tick(); F.run('show("classes", "3A")');
      assert.strictEqual(F.run("S.pd"), 3); assert(!/Sign in again|error|Choose a new password/i.test(F.view()), F.view().slice(0, 300));
    }
    /* the answer arrives late: the shown page is drawn again by itself, on Thursday; other tabs and a date are left alone */
    let go; const hold = new Promise(r => { go = r; });
    const WED = [200, { date: "2026-10-07", day: "Odd Wed", calendar: true }];
    const H = boot({ "/api/published/exams": LIST, "/api/today": WED, "/api/day?date=2026-10-05": [200, DAY] }, APP, null, true, { hold, day: 4 });
    await H.tick(); H.run('show("classes", "3A")');
    assert(list(H.view()).includes('<button data-pd="3" aria-pressed="true" class="on">Thu</button>'), "before the answer: the device's Thursday, first week: " + list(H.view()));
    go(); await H.tick();
    assert(list(H.view()).includes('<button data-pd="2" aria-pressed="true" class="on">Wed</button>'), "the late answer redraws the shown page: " + list(H.view()));
    assert.deepStrictEqual(H.focused, [], "the redraw moves no focus");
    let g2; const hold2 = new Promise(r => { g2 = r; });
    const H2 = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true, { hold: hold2, day: 1 });
    await H2.tick(); H2.run('show("exams", null)'); const before = H2.view(), w = H2.el("view").writes;
    g2(); await H2.tick();
    assert.strictEqual(H2.view(), before, "the Exams tab is left alone"); assert.strictEqual(H2.el("view").writes, w); assert.strictEqual(H2.run("S.pd"), 3);
    let g3; const hold3 = new Promise(r => { g3 = r; });
    const H3 = boot({ "/api/published/exams": LIST, "/api/today": TODAY, "/api/day?date=2026-10-05": [200, DAY] }, APP, null, true, { hold: hold3, day: 1 });
    await H3.tick(); H3.run('show("classes", "3A")'); await H3.pick("2026-10-05");
    const dv = H3.view(); g3(); await H3.tick();
    assert.strictEqual(H3.view(), dv, "a date view is kept, and the list on it still has no buttons"); assert.strictEqual(H3.run("S.pd"), 3);
    /* an answer that names the day already shown draws nothing again */
    let g4; const hold4 = new Promise(r => { g4 = r; });
    const H4 = boot({ "/api/published/exams": LIST, "/api/today": [200, { date: "2026-10-05", day: "Odd Mon", calendar: true }] }, APP, null, true, { hold: hold4, day: 1 });
    await H4.tick(); H4.run('show("classes", "3A")'); const w4 = H4.el("view").writes; g4(); await H4.tick();
    assert.strictEqual(H4.el("view").writes, w4, "same day: no redraw");
    /* focusBack with no such button in the new view does not throw */
    const NF = boot({ "/api/published/exams": LIST }, APP, null, false, { noFocus: true }); await NF.tick(); NF.run('show("classes", "3A")'); NF.run("pickDay(2)"); assert.deepStrictEqual(NF.focused, []);
    /* an answer that never comes: the device's weekday stays */
    const NV = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true, { hold: new Promise(() => {}), day: 5 });
    await NV.tick(); NV.run('show("classes", "3A")'); await NV.tick(); assert.strictEqual(NV.run("S.pd"), 4, "Friday, first week");
    /* every page starts on the device's weekday, narrow or not */
    const WD = boot({ "/api/published/exams": LIST }, APP, null, false, { day: 3 }); assert.strictEqual(WD.run("S.pd"), 2);
    /* a staff page asks and opens on the answered day */
    const ST = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" }), null, true, { day: 1 });
    await ST.tick(); assert(ST.fetched.includes("/api/today")); assert.strictEqual(ST.run("S.pd"), 3);
    /* the builder: a late answer redraws only its timetable part, the choice boxes stay */
    let g5; const hold5 = new Promise(r => { g5 = r; });
    const BU = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true, { hold: hold5, day: 1 });
    await BU.tick(); BU.run('show("students", "__build")'); const bw = BU.el("bview").writes, vw = BU.el("view").writes;
    g5(); await BU.tick();
    assert.strictEqual(BU.run("S.pd"), 3); assert(list(BU.el("bview").innerHTML).includes('data-pd="3" aria-pressed="true" class="on"'), "the builder's list moved to Thursday");
    assert.strictEqual(BU.el("view").writes, vw, "the choice boxes were not written again"); assert(BU.el("bview").writes > bw);
    /* a tab kept open: shown again on the same date nothing changes; on a new date it asks again */
    const DAY0 = Date.UTC(2026, 9, 8, 12);
    const TM = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true, { day: 4, t: DAY0 });
    await TM.tick(); TM.run('show("classes", "3A")'); TM.run("pickDay(1)");
    TM.wins.pageshow.forEach(f => f({})); await TM.tick();
    assert.strictEqual(TM.fetched.filter(u => u === "/api/today").length, 1, "same date: not asked again"); assert.strictEqual(TM.run("S.pd"), 1, "a pressed day stays");
    TM.opt.t = DAY0 + 24 * 3600e3; TM.opt.day = 5; TM.document.visibilityState = "hidden"; TM.on.visibilitychange.forEach(f => f()); await TM.tick();
    assert.strictEqual(TM.fetched.filter(u => u === "/api/today").length, 1, "hidden: nothing yet");
    TM.document.visibilityState = "visible"; TM.on.visibilitychange.forEach(f => f()); await TM.tick();
    assert.strictEqual(TM.fetched.filter(u => u === "/api/today").length, 2, "a new date: asked again"); assert.strictEqual(TM.run("S.pdBy"), false);
    assert.strictEqual(TM.run("S.pd"), 3, "the new answer's day"); assert(list(TM.view()).includes('data-pd="3" aria-pressed="true" class="on"'));
    TM.opt.t += 24 * 3600e3; TM.wins.pageshow.forEach(f => f({})); await TM.tick();
    assert.strictEqual(TM.fetched.filter(u => u === "/api/today").length, 3, "pageshow on yet another date");
    /* a new date whose answer is the device's own weekday: the reset itself must draw the list again */
    const TN = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true, { day: 4, t: DAY0 });
    await TN.tick(); TN.run('show("classes", "3A")'); TN.run("pickDay(1)");
    assert(list(TN.view()).includes('data-pd="1" aria-pressed="true" class="on"'));
    TN.opt.t = DAY0 + 24 * 3600e3; TN.wins.pageshow.forEach(f => f({})); await TN.tick();
    assert(list(TN.view()).includes('data-pd="3" aria-pressed="true" class="on"') && !list(TN.view()).includes('data-pd="1" aria-pressed="true"'), "the old day is not left lit: " + list(TN.view()));
    /* a line with a dot inside: the list ties the dot to the word before it, the grid keeps the plain text */
    const DT = boot({ "/api/published/exams": LIST }, APP);
    await DT.tick(); DT.run('const cv1 = classView; classView = c => { const v = cv1(c); if (c === "3A") v.cells = v.cells.map((x, i) => i === 0 ? Object.assign({}, x, { lines: ["Chinese · Malay"] }) : x); return v; }; show("classes", "3A")');
    assert(list(DT.view()).includes("<span>Chinese\u00a0· Malay</span>") && !list(DT.view()).includes("Chinese · Malay"), "the list: the dot stays with the word before it");
    assert(grid(DT.view()).includes("Chinese · Malay") && !grid(DT.view()).includes("\u00a0"), "the grid keeps its plain dot");
    assert(/\.dlist \.it span:not\(:last-child\)::after\{content:"\\00a0·"\}/.test(PAGE) && !PAGE.includes('span + span::before{content:" · "}'), "the separator between spans sits after the earlier span");
    /* a date view has no Day / Whole week switch; the page keeps the css for old phones */
    assert(PAGE.includes(".seg button{min-height:36px}") && /\.dlist \.it\{background:var\(--panel\);background:color-mix/.test(PAGE), "tap height and a plain dark background first");
    /* a button pressed before the answer wins */
    const B = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP, null, true);
    B.run('show("classes", "3A")'); B.run("pickDay(1)"); await B.tick();
    assert.strictEqual(B.run("S.pd"), 1); assert(list(B.view()).includes('<button data-pd="1" aria-pressed="true" class="on">Tue</button>'));
    /* not narrow: never asks; narrow later: asks then */
    const W = boot({ "/api/published/exams": LIST, "/api/today": TODAY }, APP); await W.tick();
    assert(!W.fetched.includes("/api/today")); W.setNarrow(true); await W.tick(); assert(W.fetched.includes("/api/today"), "the screen became narrow");
    assert.strictEqual(W.run("S.pd"), 3);
    /* a saved copy asks nothing and opens on the device's weekday */
    const C = boot({ "/api/today": TODAY }, null, null, true, THU); await C.tick();
    assert(!C.fetched.includes("/api/today")); assert.strictEqual(C.run("S.pd"), 3, "a saved copy: the device's Thursday");
    /* a personal page asks and opens on today */
    const R = boot({ "/api/today": TODAY }, Object.assign({}, APP, { mode: "personal", tabs: [], exams: false, dates: false }), null, true);
    await R.tick(); assert(R.fetched.includes("/api/today")); assert.strictEqual(R.run("S.pd"), 3);
    /* a date: that day only, no week or day buttons, the exam and the stopped lessons; back to the usual */
    const D = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await D.tick(); D.run('show("classes", "3A")'); await D.pick("2026-10-05");
    let L = list(D.view());
    assert(!L.includes('class="seg pw"') && !L.includes('class="seg pdy"') && L.includes('class="it exam"') && L.includes("7.50–8.50"), L);
    assert(L.includes('class="it x"'), "a stopped lesson is crossed out in the list: " + L);
    D.el("onDate").listeners.change[0]({ target: { value: "" } }); await D.tick();
    assert(list(D.view()).includes('class="seg pdy"'), "Usual timetable: the day buttons are back");
  });

  await t("the phone's day list: drawn before the grid, the week and day buttons, a lesson's time beside it, Whole week", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP);
    await P.tick();
    P.run('show("classes", "3A")'); let h = P.view();
    assert(h.indexOf('class="dwrap"') > 0 && h.indexOf('class="dwrap"') < h.indexOf('class="gridwrap"'), "the list comes before the grid, and both are drawn");
    let L = list(h);
    assert(L.includes('<button data-pv="day" aria-pressed="true" class="on">Day</button><button data-pv="week" aria-pressed="false">Whole week</button>'), L);
    assert(L.includes('<button data-pw="0" aria-pressed="true" class="on">Odd week</button><button data-pw="1" aria-pressed="false">Even week</button>'), L);
    assert(L.includes('<button data-pd="0" aria-pressed="true" class="on">Mon</button>') && L.includes('<button data-pd="4" aria-pressed="false">Fri</button>') && !L.includes('data-pd="5"'), "the shown week's days only");
    assert.strictEqual(P.run('JSON.stringify(dayItems(classView("3A"), 0).map(x => [x.a, x.b, x.name || x.c.title]))'),
      JSON.stringify([[460, 500, "EL"], [540, 560, "Recess"], [580, 640, "CS"]]));
    assert(L.includes('<div class="tm">7.40–8.20</div><div class="it" data-id="0"') && L.includes('<div class="tm q">9.00–9.20</div><div class="bkr">Recess</div>') && !L.includes("Lunch"), L);
    assert(L.includes('<div class="tm">9.40–10.40</div><div class="it" data-id="2" tabindex="0" style="--t:#edd;--a:#322"><b>CS</b><span>3CS1</span><span>3-02</span><span>Ms Grace Yeo</span></div>') && !L.includes("…"), "the title and every line whole (the room before the teacher): " + L);
    assert.strictEqual(P.run("S.pdBy"), false, "no button pressed yet");
    P.run("pickDay(1)"); L = list(P.view());
    assert(L.includes('<button data-pd="1" aria-pressed="true" class="on">Tue</button>') && L.includes('<div class="empty">No lessons this day.</div>') && P.run("S.pdBy") === true, L);
    P.run("pickWeek(1)"); assert.strictEqual(P.run("S.pd"), 6, "the same weekday in the other week");
    L = list(P.view());
    assert(L.includes('<button data-pw="0" aria-pressed="false">Odd week</button><button data-pw="1" aria-pressed="true" class="on">Even week</button>') && L.includes('<button data-pd="6" aria-pressed="true" class="on">Tue</button>') && L.includes('<button data-pd="5" aria-pressed="false">Mon</button>') && !L.includes('data-pd="4"'), L);
    assert(!/class="card[^"]* whole/.test(P.view()), "Day is the start");
    P.run("pickWhole(true)"); assert(/class="card[^"]* whole/.test(P.view()) && list(P.view()).includes('<button data-pv="week" aria-pressed="true" class="on">Whole week</button>'), P.view().slice(0, 300));
    assert.strictEqual(P.run("location.hash"), "#classes/3A", "the same page");
    P.run("pickWhole(false)"); assert(!/class="card[^"]* whole/.test(P.view()));
    /* the buttons and a list item through the page's own click and Enter handling */
    const fake = (ds, match) => { const o = { dataset: ds, closest: s => s.split(",").some(x => x.trim() === match) ? o : null, matches: s => s === match, classList: { contains: c => c === "it" && match === ".it[data-id]" } }; return o; };
    P.on.click[0]({ target: fake({ pd: "7" }, "[data-pd]") }); assert.strictEqual(P.run("S.pd"), 7);
    P.on.click[0]({ target: fake({ pw: "0" }, "[data-pw]") }); assert.strictEqual(P.run("S.pd"), 2);
    P.on.click[0]({ target: fake({ pv: "week" }, "[data-pv]") }); assert.strictEqual(P.run("S.whole"), true);
    P.on.click[0]({ target: fake({ pv: "day" }, "[data-pv]") }); assert.strictEqual(P.run("S.whole"), false);
    P.on.click[0]({ target: fake({ id: "2" }, ".it[data-id]") });
    assert(P.el("dlgT").innerHTML.includes(">CS</b>") && P.el("dlgB").innerHTML.includes("<b>Combined Science</b>") && P.el("dlgB").innerHTML.includes("3CS1"), "a click on a list item opens the lesson's box: " + P.el("dlgT").innerHTML);
    P.el("dlgT").innerHTML = "";
    for (const f of P.on.keydown) f({ key: "Enter", target: fake({ id: "0" }, ".it[data-id]") });
    assert(P.el("dlgT").innerHTML.includes("EL") && P.run("S.tab") === "classes", "Enter on a list item opens it too: " + P.el("dlgT").innerHTML);
    /* the Lessons tab's class grids stay grids; a class with no lessons says so, with no list */
    P.run('show("lessons", null)');
    assert(!P.view().includes('class="dwrap"') && !P.el("ltab").innerHTML.includes('class="dwrap"') && P.el("ltab").innerHTML.includes('class="gridwrap"'), P.el("ltab").innerHTML.slice(0, 300));
    P.run('const cv0 = classView; classView = c => c === "3B" ? Object.assign(cv0(c), { cells: [] }) : cv0(c); show("classes", "3B")');
    assert(P.view().includes('<div class="empty">No lessons.</div>') && !P.view().includes('class="dwrap"'), P.view());
    /* the styles: the list on a narrow screen only, the grid when printed */
    assert(PAGE.includes(".dwrap{display:none}") && /@media \(max-width:700px\)\{[^\n]*\.dwrap\{display:block\}[^\n]*\.card:not\(\.whole\) \.gridwrap\{display:none\}/.test(PAGE), "the list shows on a narrow screen, in place of the grid");
    assert(/@media \(max-width:700px\)\{[^\n]*\.card \.lcls \.gridwrap\{display:block\}/.test(PAGE), "the Lessons tab's class grids stay grids on a phone");
    assert(/@media print\{[^\n]*\n[^\n]*\.dwrap\{display:none!important\}\.gridwrap\{display:block!important\}/.test(PAGE), "print: the grid, never the list");
  });

  await t("the day list with one week, on a date, on a built timetable and on a student's own page", async () => {
    const ONE = d => { d.school.weeks = 1; d.days = ["Mon", "Tue", "Wed", "Thu", "Fri"]; d.grid["Sec 3"] = d.grid["Sec 3"].slice(0, 5); d.grid["Sec 4"] = d.grid["Sec 4"].slice(0, 5); };
    const A = boot({ "/api/published/exams": LIST }, APP, ONE);
    await A.tick(); A.run('show("classes", "3A")');
    let L = list(A.view());
    assert(!L.includes('class="seg pw"') && !L.includes("data-pw") && count(L, "data-pd=") === 5 && L.includes('<button data-pd="0" aria-pressed="true" class="on">Mon</button>'), "no week buttons, five days: " + L);
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick(); P.run('show("classes", "3A")'); P.run("pickDay(3)"); await P.pick("2026-10-05");
    L = list(P.view());
    assert(!L.includes("data-pw") && !L.includes("data-pd") && !L.includes("data-pv"), "a date shows its own day: no switch, week or day buttons: " + L);
    assert(L.includes('<div class="tm">7.40–8.20</div><div class="it x" data-id="0"') && L.includes('<div class="tm">7.50–8.50</div><div class="it exam"><b>Sec 3 English Paper 1</b><span>3-01</span></div>'), "the crossed-out lesson and the paper: " + L);
    P.run("pickWhole(true)");
    assert(P.view().includes('<p class="onday">') && !/class="card[^"]* whole/.test(P.view()) && !P.view().includes("data-pv") && P.run("S.whole") === true && P.run("S.on.date") === "2026-10-05", "a date draws no switch and no whole-week card, S.whole kept: " + P.view().slice(0, 400));
    P.el("onDate").listeners.change[0]({ target: { value: "" } }); await P.tick();
    assert(/class="card[^"]* whole/.test(P.view()) && list(P.view()).includes('data-pv="week" aria-pressed="true" class="on"'), "the usual timetable: the choice is back");
    P.run("pickWhole(false)");
    P.run('show("students", "__build")'); P.run("pickWhole(true)");
    assert(P.view().startsWith('<div class="card whole">') && P.el("bview").innerHTML.startsWith("<div>") && P.el("bview").innerHTML.includes('class="dwrap"'), "the built timetable: the outer card switches, no card inside: " + P.el("bview").innerHTML.slice(0, 200));
    assert(P.run("location.hash").startsWith("#build/"), P.run("location.hash"));
    const ME = boot({ "/api/me/exams": [200, { schedules: [] }] }, { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] });
    await ME.tick();
    assert(list(ME.view()).includes('<button data-pd="0" aria-pressed="true" class="on">Mon</button>'), ME.view().slice(0, 300));
    ME.run("pickDay(2)");
    assert(list(ME.view()).includes('<button data-pd="2" aria-pressed="true" class="on">Wed</button>') && ME.view().includes("Student 3A-01"), "a student's own page draws again: " + ME.view().slice(0, 300));
  });

  await t("an after-school lesson looks like any other; three lessons at once make a taller row", async () => {
    const cellsOf = h => [...h.matchAll(/<div class="cell[\s\S]*?<\/div>/g)].map(m => m[0]).join("\n");
    const COM = Object.assign({}, APP, { mode: "committee" });
    const A = boot({ "/api/published/exams": LIST }, COM); await A.tick(); A.run('show("classes", "3A")');
    const B = boot({ "/api/published/exams": LIST }, COM, d => { d.lessons[0][11] = 1; }); await B.tick(); B.run('show("classes", "3A")');
    assert(B.run("L[0].ext") === true, "the mark is read");
    assert.strictEqual(cellsOf(B.view()), cellsOf(A.view()), "the same cells with and without the mark");
    assert(!B.view().includes("after school") && !B.view().includes("--t:#eee"), "no after-school colour or words");
    const C = boot({ "/api/published/exams": LIST }, APP, d => {
      const E = "Entire Class";
      d.lessons.push([10, 1, 0, 2, "Sec 3", "", ["3A"], "English", E, ["Ms Aisha Rahman"], "3-01", 0],
        [11, 1, 0, 2, "Sec 3", "", ["3A"], "Mathematics", E, ["Mr Daniel Koh"], "3-02", 0],
        [12, 1, 0, 2, "Sec 3", "", ["3A"], "Combined Science", E, ["Ms Grace Yeo"], "LT1", 0]);
    });
    await C.tick(); C.run('show("classes", "3A")');
    assert(C.view().includes('class="track" style="--h:144px"') && count(C.view(), 'class="track" style="--h:62px"') === 9, "three side by side: 48px each");
  });

  await t("the grid on a date: an exam shows its time first, written as a lesson's; a duty before 8 starts the page", async () => {
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await P.tick(); P.run('show("classes", "3A")'); await P.pick("2026-10-05");
    let v = P.view();
    assert(v.includes('<span class="t"><span class="tf">7.50–8.50</span><span class="ts">7.50</span></span><b>Sec 3 English Paper 1</b><span class="m">3-01</span>') && !v.includes("07:50"), v);
    assert(count(v, 'class="ruler"') === 1 && v.includes('<div class="wk"></div>'), "one hour row, no week name, on a date");
    P.run('show("teachers", "Ms Aisha Rahman")');
    v = P.view();
    const first = v.split('<span class="hr"')[1] || "";
    assert(/^ style="left:[\d.]+%">8<small>am<\/small><\/span>/.test(first), first.slice(0, 80));
    assert(/<div class="cell exam" tabindex="0" style="left:0%;/.test(v), "the duty from 7.35 starts the page: " + v);
  });
  await t("a 20-minute lesson keeps its whole start time; a shortened lesson's times are written as the school writes them; an empty class grid says so", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP, d => { d.lessons.push([10, 0, 3, 1, "Sec 3", "", ["3A"], "Mathematics", "Entire Class", ["Mr Daniel Koh"], "3-01", 0]); });
    await P.tick(); P.run('show("classes", "3A")');
    const v = P.view();
    assert(/<div class="cell s" data-id="10"[^>]*><span class="t"><span class="tf">8\.40–9\.00<\/span><span class="ts">8\.40<\/span><\/span><b>MA<\/b>/.test(v), "a short box has its class and its whole start time: " + v);
    assert.strictEqual(count(v, 'class="cell s"'), 1, "only the 20-minute lesson is short");
    const Q = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, APP);
    await Q.tick(); await Q.pick("2026-10-05"); Q.run('show("classes", "4A")');
    assert(grid(Q.view()).includes("runs 8.20–8.40 only") && !Q.view().includes("08:20"), Q.view());
    const R = boot({ "/api/published/exams": LIST }, APP);
    await R.tick();
    R.run('const cv0 = classView; classView = c => c === "3B" ? Object.assign(cv0(c), { cells: [] }) : cv0(c); show("lessons", null)'); await R.tick();
    const g = (R.el("ltab") || {}).innerHTML || "";
    assert(/Class 3B<\/a><small><\/small><\/h2><div class="empty">No lessons\.<\/div><\/section>/.test(g), "an empty class grid says No lessons.: " + g.slice(0, 400));
  });

  await t("who sees what: figures, period counts and after-school words show to the committee only", async () => {
    const lessonsOf = d => { d.lessons[0][11] = 1; };
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], r[2], ""]); d.classes = d.classes.map(r => [r[0], r[1], "", ...r.slice(3)]); d.lessons.forEach(r => { r[11] = 0; }); d.checks.after = []; d.checks.notes = []; };   /* html_data for a page that is not the committee's */
    const tabs = ["classes", "teachers", "rooms", "students", "lessons", "free", "exams"];
    const COM = boot({ "/api/published/exams": LIST }, Object.assign({}, APP, { mode: "committee" }), lessonsOf);
    const TEA = boot({ "/api/published/exams": LIST }, APP, cut);
    const STF = boot({ "/api/published/exams": LIST }, Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" }), cut);
    const STU_ = boot({ "/api/published/exams": LIST }, Object.assign({}, APP, { mode: "student", tabs: ["classes", "students", "exams"] }), cut);
    const PER = boot({ "/api/me/exams": [200, { schedules: [] }] }, { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] }, cut);
    const SAVED = boot({}, undefined, lessonsOf);
    for (const X of [COM, TEA, STF, STU_, SAVED]) { X.run('show("classes", "3A")'); const h = X.view();
      assert(!h.includes("periods a cycle") && !h.includes(" students") && !h.includes('class="stats"><div>'), "no figures on a class page: " + h);
      assert(h.includes("Sec 3 · home room 3-01")); }
    COM.run('show("teachers", "Mr Ben Ong")'); assert(COM.view().includes("periods a cycle") && COM.view().includes("most in a day") && / · \d+ periods/.test(COM.view()));
    SAVED.run('show("teachers", "Mr Ben Ong")'); assert(SAVED.view().includes("periods a cycle") && / · \d+ periods/.test(SAVED.view()), "a saved copy with no APP is the committee's");
    COM.run('show("rooms", "3-01")'); assert(COM.view().includes("periods used") && COM.view().includes("of lesson time"));
    for (const X of [TEA, STF]) { X.run('show("teachers", "Mr Ben Ong")'); const h = X.view();
      assert(!h.includes("periods a cycle") && !h.includes("allowance") && !h.includes("most in a day") && !/\d+ periods/.test(h), h); }
    for (const X of [TEA, STU_]) { X.run('show("rooms", "3-01")'); assert(!X.view().includes("periods used") && !/\d+ periods/.test(X.view()), X.view()); }
    COM.run('show("classes", "3A")'); assert(/ · \d+ periods/.test(COM.view()), "the committee's list under a class has the count");
    COM.run('show("classes", "3A")'); COM.run("S.current.legend.forEach(e => { if (!e.count || /periods/.test(e.text)) throw new Error('legend entry ' + JSON.stringify(e)); })");
    COM.run('const bv = classView("3A"); if (!bv.legend.every(e => /^\\d+ periods$/.test(e.count))) throw new Error("count")');
    COM.run("lessonDialog(3)"); assert(/ · \d+ periods/.test(COM.el("dlgT").innerHTML) && !COM.el("dlgT").innerHTML.includes("after school"), COM.el("dlgT").innerHTML);
    TEA.run("lessonDialog(3)"); assert(!TEA.el("dlgT").innerHTML.includes("periods") && !TEA.el("dlgT").innerHTML.includes("after school"), TEA.el("dlgT").innerHTML);
    COM.run('show("lessons", null)'); assert(COM.view().includes("After school only"));
    TEA.run('show("lessons", null)'); assert(!TEA.view().includes("After school only") && !TEA.view().includes("after school"));
    /* the Table's small words and the CSV */
    for (const X of [COM, TEA]) X.run('S.lview = "table"; show("lessons", null)');
    assert.strictEqual(count(COM.el("ltab").innerHTML, "after school</small>"), 1, "one lesson is marked after school");
    assert(!TEA.el("ltab").innerHTML.includes("after school") && TEA.el("ltab").innerHTML.includes("--t:#"), "the Table's swatch has the subject's colour");
    const csv = X => { X.run('globalThis.__csv = null; Blob = function (a) { globalThis.__csv = a[0]; }; URL = { createObjectURL: () => "blob:x", revokeObjectURL() {} }; document.createElement = () => ({ click() {} }); csvDownload(filteredLessons(), "x")'); return X.run("globalThis.__csv").split("\r\n"); };
    const cc = csv(COM), tc = csv(TEA);
    assert(cc[0].includes("After school") && !tc[0].includes("After school"), cc[0] + " | " + tc[0]);
    assert(cc[0].split(",").includes("Periods") && !tc[0].split(",").includes("Periods"), "the count of periods is the committee's: " + cc[0] + " | " + tc[0]);
    assert.strictEqual(cc[1].split(",").length - 2, tc[1].split(",").length, "each row has two values fewer (periods, after school)");
    assert.strictEqual(cc[0].split(",").length, cc[1].split(",").length, "the committee's header and rows line up");
    assert(COM.el("ltab").innerHTML.includes('<th data-sort="n">Periods') && !TEA.el("ltab").innerHTML.includes(">Periods<") && !TEA.el("ltab").innerHTML.includes('data-sort="n"'), "the Table's Periods column is the committee's");
    const cols = X => { const h = X.el("ltab").innerHTML; return [count(h.split("</thead>")[0], "<th "), count(h.split("<tbody>")[1].split("</tr>")[0], "<td")]; };
    assert.deepStrictEqual(cols(COM), [9, 9]); assert.deepStrictEqual(cols(TEA), [8, 8]);
    /* the filter and the link */
    COM.run("S.lf = { ext: true }"); assert.strictEqual(COM.run("filteredLessons().length"), 1);
    TEA.run("S.lf = { ext: true }"); assert.strictEqual(TEA.run("filteredLessons().length"), 4, "the filter does nothing for others");
    TEA.run('location.hash = "#lessons?ext=true"; route()'); assert.strictEqual(TEA.run("JSON.stringify(S.lf)"), "{}", "the link does nothing");
    /* a student's own page: no figures, no counts */
    PER.run("showPersonal()"); const ph = PER.view();
    assert(!ph.includes('class="stats"') && !/\d+ periods/.test(ph) && !ph.includes("periods a cycle"), ph);
  });

  await t("the exam parts of the page write a time as the grid does", async () => {
    const P = boot({ "/api/published/exams": LIST }, APP); await P.tick();
    const h = x => P.run(`hmAll(${JSON.stringify(x)})`);
    assert.strictEqual(h("Bus marshal 07:45"), "Bus marshal 7.45");
    assert.strictEqual(h("13:00 to 14:30"), "1.00 to 2.30");
    assert.strictEqual(h("Hall"), "Hall"); assert.strictEqual(h("2026-10-05"), "2026-10-05");
    assert.strictEqual(h("07:45,08:00"), "7.45,8.00"); assert.strictEqual(h("07:45–08:00"), "7.45–8.00");
    assert.strictEqual(h("1207:45"), "1207:45", "a time right after a digit is not a time");
    /* no lookbehind in the page's script: Safari before 16.4 cannot parse one, and then the whole page would be blank */
    assert(!SCRIPT.includes("(?<!") && !SCRIPT.includes("(?<="), "the script holds a regex lookbehind");
    assert.strictEqual(h("Room 12: 30 seats"), "Room 12: 30 seats");
    assert.strictEqual(P.run("hmAll(null)"), ""); assert.strictEqual(P.run("hmAll(undefined)"), "");
    /* the Exams and events tab for staff: the event, its day and its duty */
    const STAFF = Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Mr Ben Ong" });
    const cut = d => { d.teachers = d.teachers.map(r => [r[0], r[1], "", ""]); d.rooms = []; d.students = []; };
    const PAPER = { date: "2026-10-05", start: "07:50", end: "08:50", label: "Sec 3 English Paper 1", room: "3-01" };
    const EXR = { id: "x1", name: "Sec 3 Exam", kind: "exam", start: "2026-10-05", end: "2026-10-05", levels: { "Sec 3": [PAPER] },
      roster: [{ date: "2026-10-05", start: "13:00", end: "14:30", room: "3-01", label: "Sec 3 English Paper 1", names: ["Mr Ben Ong"], chief: "Mr Ben Ong" }] };
    const S1 = boot({ "/api/published/exams": [200, { schedules: [EVROW, EXR], banner: null }] }, STAFF, cut);
    await S1.tick(); S1.run("show('exams', null)");
    const v = S1.view();
    assert(v.includes("7.40–10.40") && v.includes("<td>7.45</td>") && v.includes("<td>7.50–8.50</td>") && v.includes("<td>1.00–2.30</td>"), v);
    assert(!/\d\d:\d\d/.test(v), "no 24-hour time on the tab: " + v);
    /* a student's My exam timetable: paper, report time, event day */
    const ME = { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] };
    const trip = { id: "ev1", name: TRIP, kind: "event", where: "Off site (museum)", papers: [], days: [{ date: "2026-10-05", start: "07:40", end: "13:00" }] };
    const ex = { id: "x1", name: "Sec 3 Exam", kind: "exam", days: [], papers: [Object.assign({}, PAPER, { report: "07:30", seat: "A4" })] };
    const R = boot({ "/api/me/exams": [200, { schedules: [ex, trip] }] }, ME); await R.tick();
    const m = R.view();
    assert(m.includes("report 7.30") && m.includes("<td>7.50–8.50</td>") && m.includes("Off site (museum) · 7.40–1.00"), m);
    assert(!/\d\d:\d\d/.test(m), "no 24-hour time in My exam timetable: " + m);
    /* a teacher's date view: the event duty */
    const D = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, EVDAY] }, APP); await D.tick(); await D.pick("2026-10-05");
    D.run('show("teachers", "Ms Grace Yeo")');
    assert(D.view().includes("Bus marshal 7.45") && !D.view().includes("07:45"), D.view());
    /* Your duties: two on one day, the morning one first although it is written second */
    const DU = { schedules: [{ id: "a1", name: "Sec 3 Exam", kind: "exam", duties: [
      { date: "2026-10-05", start: "13:00", end: "14:00", room: "3-01", label: "Paper B", role: "Invigilate" },
      { date: "2026-10-05", start: "08:00", end: "09:00", room: "3-02", label: "Paper A", role: "Invigilate" }] }], lessons: [] };
    const Y = boot({ "/api/published/exams": LIST, "/api/exams/my-duties": [200, DU] }, STAFF, cut);
    await Y.tick(); Y.run("show('exams', null)");
    const y = Y.view();
    assert(y.includes("<td>8.00–9.00</td>") && y.includes("<td>1.00–2.00</td>") && y.indexOf("<td>8.00–9.00</td>") < y.indexOf("<td>1.00–2.00</td>") && !/\d\d:\d\d/.test(y), y);
  });

  await t("with the shared top bar the header box has no way back and no Sign out; the files and the date stay; without it, as before", async () => {
    const BAR = { area: "timetable", page: "" }, FILES = [["Excel (all)", "/files/excel"], ["PDFs (zip)", "/files/zip"]];
    const box = P => { const b = P.made.filter(e => e.className === "applinks"); assert.strictEqual(b.length, 1, "one header box"); return b[0].innerHTML; };
    const WAY = Object.assign({}, APP, { files: FILES, home: "/home", homeLabel: "Home" });
    const on = boot({ "/api/published/exams": LIST }, Object.assign({}, WAY, { topbar: BAR })); await on.tick();
    const h = box(on);
    assert(!h.includes("Sign out") && !h.includes('href="/logout"') && !h.includes('href="/home"'), h);
    assert.strictEqual(h, '<a class="btn" href="/files/excel">Excel (all)</a><a class="btn" href="/files/zip">PDFs (zip)</a>', h);
    assert(on.el("onDate") && on.el("onUsual"), "the date stays");
    const off = boot({ "/api/published/exams": LIST }, WAY); await off.tick();
    assert.strictEqual(box(off), h + '<a class="btn" href="/home">Home</a><a class="btn" href="/logout">Sign out</a>', box(off));
    /* the step 8 preview: no way back to the committee page with the bar, the way back without it */
    const PRE = { mode: "committee", tabs: null, pdf: false, files: [], home: "/", homeLabel: "Back to the committee page", banner: "Preview: this is the draft as it stands, not the published timetable." };
    const pv = boot({}, Object.assign({}, PRE, { topbar: { area: "committee", page: "" } })); await pv.tick();
    assert.strictEqual(box(pv), "", box(pv));
    const pv0 = boot({}, PRE); await pv0.tick();
    assert.strictEqual(box(pv0), '<a class="btn" href="/">Back to the committee page</a>', box(pv0));
    /* a student's own timetable: no Sign out with the bar */
    const ME = { mode: "personal", exams: true, pdf: true, logout: "/logout", files: [] };
    const me = boot({ "/api/me/exams": [200, { schedules: [] }] }, Object.assign({}, ME, { topbar: BAR })); await me.tick();
    assert(!box(me).includes("Sign out"), box(me));
    const me0 = boot({ "/api/me/exams": [200, { schedules: [] }] }, ME); await me0.tick();
    assert(box(me0).includes('<a class="btn" href="/logout">Sign out</a>'), box(me0));
  });

  await t("a class's and a student's boxes give the room, then the teachers' full names; a room's timetable keeps the short ones", async () => {
    const SH = n => n.split(" ")[1].slice(0, 3) + "X";   /* short names unlike the full ones: "AisX" for Ms Aisha Rahman */
    const tw = d => { d.teachers = d.teachers.map(r => [r[0], SH(r[0]), r[2], r[3]]);
      d.lessons.push([4, 1, 0, 2, "Sec 4", "Sec 4 Band", ["4A"], "Mathematics", "4MA1", ["Mr Daniel Koh", "Ms Grace Yeo"], "4-01", 0],
                     [4, 1, 0, 2, "Sec 4", "Sec 4 Band", ["4A"], "English", "4EL1", ["Mr Ben Ong"], "LT2", 0]);
      d.students[2][3] = ["4MA1"]; };
    const P = boot({ "/api/published/exams": LIST }, APP, tw); await P.tick();
    const lines = (v, d, p) => P.run(`JSON.stringify(${v}.cells.filter(c => c.d === ${d} && c.p === ${p}).map(c => c.lines))`);
    assert.strictEqual(lines('classView("3A")', 0, 0), JSON.stringify([["3-01", "Ms Aisha Rahman"]]));
    assert.strictEqual(lines('classView("3A")', 0, 6), JSON.stringify([["3CS1", "3-02", "Ms Grace Yeo"]]));
    assert.strictEqual(lines('studentView("3A-01")', 0, 0), JSON.stringify([["3-01", "Ms Aisha Rahman"]]));
    assert.strictEqual(lines('studentView("4A-01")', 1, 0), JSON.stringify([["4-01", "Mr Daniel Koh, Ms Grace Yeo"]]));
    const band = P.run('classView("4A").legend.find(e => e.text.includes("4MA1")).text');
    assert(band.includes("(Mr Daniel Koh, Ms Grace Yeo, 4-01)") && band.includes("(Mr Ben Ong, LT2)"), band);
    assert.strictEqual(P.run('roomView("3-01").cells[0].lines[1]'), "AisX");
    P.run('show("students", "3A-01")');
    assert(grid(P.view()).includes("3-01 · Ms Aisha Rahman") && !P.view().includes("AisX"), grid(P.view()));
    P.run('show("students", "__build")');
    assert(P.view().includes("3CS1 · Combined Science · Ms Grace Yeo") && !P.view().includes("GraX"), P.view());
  });
  await t("a page's own on: its PDFs, dates, today and own periods carry it; today's page has none", async () => {
    const ON = "2026-10-05", TODAY = [200, { date: "2026-10-05", day: "Odd Mon", calendar: true }];
    let P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY], "/api/today": TODAY }, APP, null, true);
    await P.tick(); P.run('show("classes", "3A")');
    assert(P.view().includes('href="/pdf/classes/3A" download'), "no on on today's page");
    await P.pick("2026-10-05");
    assert.deepStrictEqual(P.fetched.filter(u => !u.startsWith("/api/published")), ["/api/timetable/reliefs?published_at=" + encodeURIComponent(STAMP), "/api/today", "/api/day?date=2026-10-05&published_at=" + encodeURIComponent(STAMP)]);
    P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY], "/api/today": TODAY }, Object.assign({}, APP, { on: ON }), null, true);
    await P.tick(); P.run('show("classes", "3A")');
    assert(P.view().includes(`href="/pdf/classes/3A?on=${ON}" download`), P.view().slice(0, 300));
    await P.pick("2026-10-05");
    assert.deepStrictEqual(P.fetched.filter(u => !u.startsWith("/api/published")), [`/api/timetable/reliefs?published_at=${encodeURIComponent(STAMP)}&on=${ON}`, `/api/today?on=${ON}`, `/api/day?date=2026-10-05&published_at=${encodeURIComponent(STAMP)}&on=${ON}`]);
    assert(P.view().includes("Sec 3 English Paper 1"), "the day is drawn");
    P.run('show("students", "__build", { build: { cls: "3A", groups: [] } })');
    assert(P.el("bview")._html.includes(`/pdf/custom?cls=3A&groups=&on=${ON}`), P.el("bview")._html.slice(0, 300));
    const me = boot({ "/api/me/exams": [200, { schedules: [] }] }, { mode: "personal", tabs: [], pdf: true, logout: "/logout", exams: true, on: ON }); await me.tick();
    assert(me.view().includes(`href="/pdf/me?on=${ON}" download`), me.view().slice(0, 300));
    const ST = boot({ "/api/published/exams": LIST, "/api/exams/my-duties": [200, { schedules: [] }], [`/api/timetable/my-periods?on=${ON}`]: [200, { staff: [], lines: [] }] },
      Object.assign({}, APP, { mode: "staff", tabs: ["classes", "teachers", "exams"], me: "Ms Aisha Rahman", on: ON }));
    await ST.tick(); assert(ST.fetched.includes(`/api/timetable/my-periods?on=${ON}`), ST.fetched.join(" "));
  });

  await t("a date of another week opens that week's page on that date, on the same view; a page opened with on= shows that date", async () => {
    const OTHER = [200, { href: "/timetable?on=2027-01-04" }];
    let P = boot({ "/api/published/exams": LIST, "/api/day?date=2027-01-04": OTHER }, Object.assign({}, APP, { on: "2026-10-05" }));
    await P.tick(); P.run('show("classes", "3A")'); const hash = P.run("location.hash");
    await P.pick("2027-01-04");
    assert.strictEqual(P.run("location.href"), "/timetable?on=2027-01-04" + hash, "the stamp check does not refuse it");
    assert.strictEqual(P.el("onmsg").hidden, true, "no refusal shown");
    P = boot({ "/api/published/exams": LIST, "/api/day?date=2027-01-04": [200, { href: "https://elsewhere.example/" }] }, APP);
    await P.tick(); await P.pick("2027-01-04");
    assert.strictEqual(P.run("location.href"), "http://x/timetable", "only a /timetable? page");
    P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY] }, Object.assign({}, APP, { on: "2026-10-05" }), null, false, { search: "?on=2026-10-05" });
    await P.tick();
    assert(P.fetched.includes(`/api/day?date=2026-10-05&published_at=${encodeURIComponent(STAMP)}&on=2026-10-05`), P.fetched.join(" "));
    assert.strictEqual(P.el("onDate").value, "2026-10-05"); assert.strictEqual(P.el("onUsual").hidden, false);
    P.run('show("classes", "3A")'); assert(P.view().includes("Sec 3 English Paper 1"), "drawn on that date");
    P = boot({ "/api/published/exams": LIST }, APP, null, false, { search: "?on=2026-10-5" });
    await P.tick(); assert(!P.fetched.some(u => u.startsWith("/api/day")), "a malformed on= is left alone");
  });

  await t("a special lesson's cell and list item have class sp, in the grid and the day list; a main lesson has none", async () => {
    const tweak = d => { d.lessons.push([900, 0, 12, 2, "Sec 3", "", ["3A"], "Welcome talk", "Entire Class", ["Mr Ben Ong"], "Hall", 0]); d.special = [900]; };
    const P = boot({ "/api/published/exams": LIST }, APP, tweak); await P.tick();
    P.run('show("classes", "3A")');
    const g = grid(P.view()), l = list(P.view());
    assert(/<div class="cell sp"[^>]*data-id="900"/.test(g) && count(g, "cell sp") === 1, "the special cell alone: " + g.slice(0, 600));
    assert(/<div class="cell"[^>]*data-id="0"/.test(g), "the main lesson keeps its own colours");
    assert(/<div class="it sp"[^>]*data-id="900"/.test(l) && count(l, "it sp") === 1, "the day list item: " + l.slice(0, 600));
    const M = boot({ "/api/published/exams": LIST }, APP); await M.tick(); M.run('show("classes", "3A")');
    for (const sel of ['.cell.sp,:root:not([data-theme="light"]) .cell.sp,:root[data-theme="dark"] .cell.sp{', '.dlist .it.sp,:root:not([data-theme="light"]) .dlist .it.sp,:root[data-theme="dark"] .dlist .it.sp{'])
      assert(PAGE.includes(sel) && PAGE.slice(PAGE.indexOf(sel), PAGE.indexOf("}", PAGE.indexOf(sel))).includes("background:#e3edfb"), "pinned light in every theme: " + sel);
    assert(!grid(M.view()).includes("cell sp") && !list(M.view()).includes("it sp"), "a page with no special field marks nothing");
  });

  await t("W2: on a laid date the day line names the special timetable for a view it touches, and is as before for one it does not", async () => {
    /* Tue 6 Oct: "Walk orientation days" has 3A in its space; 3A left the 3CS1 band (Ms Grace Yeo, 3-02), its talk is in LT1 with Mr Ben Ong.
       Mon 5 Oct (the exam day): "Sports heats" touches 4A only, and "Walk orientation days" 3A only */
    const WALK = { name: "Walk orientation days", classes: ["3A"], teachers: ["Mr Ben Ong", "Ms Grace Yeo"], rooms: ["3-02", "LT1"], groups: [["3A", "3CS1"], ["3A", "Entire Class"]] };
    const tweak = d => { d.touched = { "2026-10-06": [WALK], "2026-10-05": [Object.assign({}, WALK, { teachers: ["Mr Ben Ong"], rooms: ["LT1"] }),
      { name: "Sports heats", classes: ["4A"], teachers: ["Mr Ben Ong", "Mr Daniel Koh"], rooms: ["4-01"], groups: [["4A", "Entire Class"]] }] }; };
    const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-05": [200, DAY], "/api/day?date=2026-10-06": [200, QUIET] }, APP, tweak);
    await P.tick(); await P.pick("2026-10-06");
    const line = () => (P.view().match(/<p class="onday">([^<]*)<\/p>/) || [])[1];
    const NAMED = "On Tue 6 Oct (Odd Tue): no exams, tests or events. The special timetable Walk orientation days changes some lessons.";
    const USUAL = "On Tue 6 Oct (Odd Tue): no exams, tests or events. This is the usual Odd Tue timetable.";
    P.run('show("classes", "3A")'); assert.strictEqual(line(), NAMED, "a class in its space");
    P.run('show("teachers", "Ms Grace Yeo")'); assert.strictEqual(line(), NAMED, "a teacher whose band lesson 3A left: touched in part");
    P.run('show("rooms", "3-02")'); assert.strictEqual(line(), NAMED, "the room of that lesson");
    P.run('show("rooms", "LT1&2")'); assert.strictEqual(line(), NAMED, "a combined venue made with the talk's room");
    P.run('show("students", "3A-01")'); assert.strictEqual(line(), NAMED, "a 3A student in 3CS1");
    P.run('show("classes", "3B")'); assert.strictEqual(line(), USUAL, "3B, still in the band: untouched");
    P.run('show("students", "3B-01")'); assert.strictEqual(line(), USUAL, "a 3B student in 3CS1: untouched");
    P.run('show("teachers", "Mr Daniel Koh")'); assert.strictEqual(line(), USUAL, "a teacher it does not touch");
    P.run('show("rooms", "4-01")'); assert.strictEqual(line(), USUAL, "a room it does not touch");
    await P.pick("2026-10-05");
    P.run('show("classes", "3A")');
    assert.strictEqual(line(), "On Mon 5 Oct (Odd Mon): Sec 3 Exam. Lessons that don&#39;t happen are crossed out. The special timetable Walk orientation days changes some lessons.", "the exam banner kept, the sentence added");
    P.run('show("teachers", "Mr Ben Ong")');
    assert.strictEqual(line(), "On Mon 5 Oct (Odd Mon): Sec 3 Exam. Lessons that don&#39;t happen are crossed out. The special timetables Walk orientation days and Sports heats change some lessons.", "two");
    P.run('show("teachers", "Ms Aisha Rahman")');
    assert.strictEqual(line(), "On Mon 5 Oct (Odd Mon): Sec 3 Exam. Lessons that don&#39;t happen are crossed out.", "untouched: as before");
    const N = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-06": [200, QUIET] }, APP);
    await N.tick(); await N.pick("2026-10-06"); N.run('show("classes", "3A")');
    assert((N.view().match(/<p class="onday">([^<]*)<\/p>/) || [])[1] === USUAL, "a page with no touched field: as before");
  });

  await t("a student's own timetable leaves out a lesson their class left, and a special lesson of other classes", async () => {
    /* lesson 2 is the 3CS1 band of 3A and 3B; a special timetable lifted 3B out of it (left) and laid 3CS1 lessons: 901 and 902 for 3A, 903 for both */
    const tweak = d => {
      d.lessons.push([901, 1, 2, 2, "Sec 3", "", ["3A"], "Special Science", "3CS1", ["Ms Grace Yeo"], "3-02", 0]);
      d.lessons.push([902, 1, 6, 2, "Sec 3", "", ["3A"], "Special Maths", "3CS1", ["Mr Ben Ong"], "3-01", 0]);
      d.lessons.push([903, 2, 2, 2, "Sec 3", "", ["3A", "3B"], "Special Talk", "3CS1", ["Mr Ben Ong"], "Hall", 0]);
      d.special = [901, 902, 903]; d.left = { 2: ["3B"] };
    };
    const P = boot({ "/api/published/exams": LIST }, APP, tweak); await P.tick();
    const seen = id => P.run(`studentView("${id}").cells.map(c => c.id).sort((a, b) => a - b).join(",")`);
    assert.strictEqual(seen("3A-01"), "0,2,901,902,903", "3A keeps its band lesson and every special lesson");
    assert.strictEqual(seen("3B-01"), "903", "3B left lesson 2 and is not in 901 or 902: only the lesson that holds 3B");
    assert.strictEqual(P.run('personalView("3B", ["3CS1"], { key: "custom" }).cells.map(c => c.id).join(",")'), "903", "the builder follows the same rule");
    const N = boot({ "/api/published/exams": LIST }, APP, d => { tweak(d); delete d.special; delete d.left; }); await N.tick();
    assert.strictEqual(N.run('studentView("3B-01").cells.map(c => c.id).sort((a, b) => a - b).join(",")'), "2,901,902,903", "with no marks every group lesson is the group's, as before");
  });

  await t("I4: a page left open into another week is drawn again when today's week is laid differently from the page's", async () => {
    const LAID = "30 Sep 2026, 10:00 + Orientation week, approved 2026-10-01T09:00:00", OTHER = "30 Sep 2026, 10:00 + Sec 4 days, approved 2026-10-02T09:00:00";
    const DAY0 = Date.UTC(2026, 9, 8, 12), MAIN = [200, { date: "2026-10-09", day: "Odd Fri", calendar: true }];
    const at = laid => [200, Object.assign({ date: "2026-10-12", day: "Even Mon", calendar: true }, laid ? { published_at: laid } : {})];
    /* the decision alone */
    const P = boot({ "/api/published/exams": LIST }, APP); await P.tick();
    const moved = (app, a) => P.run(`weekMoved(${JSON.stringify(app)}, ${JSON.stringify(a)})`);
    assert.strictEqual(moved({ laid: LAID }, at(null)[1]), true, "drawn laid, today's week is the main one");
    assert.strictEqual(moved({}, at(LAID)[1]), true, "drawn main, today's week is laid");
    assert.strictEqual(moved({ laid: LAID }, at(OTHER)[1]), true, "both laid, another stamp");
    assert.strictEqual(moved({ laid: LAID }, at(LAID)[1]), false, "the same laid week");
    assert.strictEqual(moved({}, at(null)[1]), false, "main both times");
    assert.strictEqual(moved({ on: "2026-10-05", laid: LAID }, at(null)[1]), false, "a page for another week (on) stays");
    assert.strictEqual(moved(null, at(LAID)[1]), false, "a saved copy stays");
    for (const a of [null, {}, { error: "x" }, "x", 7]) assert.strictEqual(moved({ laid: LAID }, a), false, "no answer: nothing is known");
    /* the page: only when the date changes, on every screen width, never at its first answer */
    for (const narrow of [true, false]) {
      for (const [app, now, want] of [[{ laid: LAID }, at(null), 1], [{}, at(LAID), 1], [{ laid: LAID }, at(OTHER), 1], [{ laid: LAID }, at(LAID), 0], [{}, at(null), 0],
                                      [{ laid: LAID, on: "2026-10-05" }, at(null), 0]]) {
        const X = boot({ "/api/published/exams": LIST, "/api/today": app.laid ? [200, { date: "2026-10-09", day: "Odd Fri", calendar: true, published_at: app.laid }] : MAIN }, Object.assign({}, APP, app), null, narrow, { day: 5, t: DAY0 });
        await X.tick();
        assert.strictEqual(X.loc.reloads, 0, "the first answer never reloads");
        X.answers["/api/today"] = now;
        X.wins.pageshow.forEach(f => f({})); await X.tick();
        assert.strictEqual(X.loc.reloads, 0, "same date: nothing");
        X.opt.t = DAY0 + 3 * 24 * 3600e3; X.opt.day = 1; X.wins.pageshow.forEach(f => f({})); await X.tick();
        assert(X.fetched.some(u => u.startsWith("/api/today")), `asked on a new date (narrow ${narrow})`);
        assert.strictEqual(X.loc.reloads, want, `${JSON.stringify(app)} -> ${JSON.stringify(now[1])} (narrow ${narrow})`);
      }
    }
    /* a wide page still never asks at its first load, and narrowing it asks without reloading */
    const W = boot({ "/api/published/exams": LIST, "/api/today": at(LAID) }, APP, null, false, { day: 5, t: DAY0 }); await W.tick();
    assert(!W.fetched.includes("/api/today")); W.setNarrow(true); await W.tick();
    assert(W.fetched.includes("/api/today") && W.loc.reloads === 0, "the narrow change is no date change");
    /* the personal page (/me) does the same */
    const R = boot({ "/api/today": [200, { date: "2026-10-09", day: "Odd Fri", calendar: true, published_at: LAID }] }, Object.assign({}, APP, { mode: "personal", tabs: [], exams: false, dates: false, laid: LAID }), null, false, { day: 5, t: DAY0 });
    await R.tick(); R.answers["/api/today"] = at(null); R.opt.t = DAY0 + 3 * 24 * 3600e3; R.wins.pageshow.forEach(f => f({})); await R.tick();
    assert.strictEqual(R.loc.reloads, 1, "a student's page left open into a main week");
  });
  await t("My views: a wide tab on a head's page alone, opened by #views; any other page is as it was", async () => {
    const V = Object.assign({}, APP, { views: true });
    const P = boot({ "/api/published/exams": LIST }, V, null, false, { views: true }); await P.tick();
    assert(P.el("tabs")._html.includes('data-tab="views">My views</button>'), P.el("tabs")._html);
    assert(!P.shown.length && P.run("S.tab") === "classes", "the page opens where it did");
    P.run('show("views", null)');
    assert(P.view().includes("My views here") && P.el("main").classList.contains("wide") && P.loc.hash === "#views");
    const page = P.shown[0];
    assert.deepStrictEqual(Object.keys(page.T).sort(), ["classes", "days", "deptOf", "lessons", "levels", "short", "staff", "teachers"]);
    assert(page.T.lessons.length === 4 && page.T.days.length === 10 && page.clk(470) === "7.50");
    P.run('show("classes", "3A")'); assert(!P.el("main").classList.contains("wide"));
    const H = boot({ "/api/published/exams": LIST }, V, null, false, { views: true, hash: "#views" }); await H.tick();
    assert.strictEqual(H.shown.length, 1);
    const N = boot({ "/api/published/exams": LIST }, V, null, false, { hash: "#views" }); await N.tick();   /* its script did not load */
    assert(N.view().includes("My views could not be opened. Load the page again."), N.view());
    assert(N.wins.pageshow, "the page's last lines, after its first tab, still run");
    N.run('show("classes", "3A")'); assert(N.view().includes("Class 3A"));
    const C = boot({}, { mode: "committee", tabs: null, views: true }, null, false, { views: true }); assert(C.el("tabs")._html.includes("My views"), "a head on the committee");
    for (const app of [APP, null, Object.assign({}, APP, { views: "yes" })]) {   /* no MyViews on these pages: a mention of it would throw */
      const Q = boot({ "/api/published/exams": LIST }, app, null, false, { hash: "#views" }); await Q.tick();
      assert(!Q.el("tabs")._html.includes("My views") && Q.run("S.tab") === "classes" && Q.view().includes("Class 3A"));
    }
  });

  /* ---------------------------------------------------------------- reliefs on the timetable: what /api/timetable/reliefs gives for the week, and /api/day for a date */
  const AISHA = "Ms Aisha Rahman", BEN = "Mr Ben Ong", RLURL = "/api/timetable/reliefs?published_at=" + encodeURIComponent(STAMP), NOREAD = "Reliefs could not be loaded, so they are not shown.";
  const RL = o => Object.assign({ date: "2026-10-05", d: 0, p: 0, n: 2, start: "07:40", end: "08:20", rows: [0], kind: "relief", absent: AISHA, relief: BEN, lesson: "3A English", room: "3-01", combined: "" }, o);
  const week = (rows, o) => [200, Object.assign({ published_at: STAMP, from: "2026-10-05", to: "2026-10-09", reliefs: rows }, o)];
  const TWIN = d => { d.lessons.push([4, 5, 0, 2, "Sec 3", "", ["3A"], "English", "Entire Class", [AISHA], "3-01", 0]); };   /* the same lesson in the even week */
  const rboot = (rows, o = {}) => boot(Object.assign({ "/api/published/exams": LIST, [RLURL]: typeof rows[0] === "number" ? rows : week(rows) }, o.answers), Object.assign({}, APP, o.app), o.tweak || TWIN, o.narrow, o.opt);
  const see = (P, tab, key) => { P.run(`show(${JSON.stringify(tab)}, ${JSON.stringify(key)})`); return P.view(); };
  const said = h => [...h.matchAll(/<span class="rlf">(.*?)<\/span>/g)].map(m => m[1]);   /* the lines as written in a part of the page */
  const at = (P, key) => JSON.parse(P.run(`JSON.stringify(S.current.cells.filter(c => ${key}).map(c => ({ d: c.d, p: c.p, n: c.n, a: c.a, b: c.b, title: c.title, lines: c.lines, rl: c.rl, ix: c.ix })))`));
  const QDAY = (reliefs, o) => { const j = Object.assign({}, QUIET, { date: "2026-10-05", day: "Odd Mon" }, o); if (reliefs !== undefined) j.reliefs = reliefs; return [200, j]; };
  const DURL = "/api/day?date=2026-10-05";

  await t("a relief in the week: on the class's, the absent teacher's and the room's lesson, that week of the fortnight only", async () => {
    const P = rboot([RL()]); await P.tick();
    for (const [tab, key] of [["classes", "3A"], ["teachers", AISHA], ["rooms", "3-01"]]) {
      const v = see(P, tab, key), line = "Relief: Mr Ben Ong · Mon 5 Oct";
      assert.deepStrictEqual(said(grid(v)), [line], key + ": " + grid(v).slice(0, 900));
      assert.deepStrictEqual(said(list(v)), [line], key + ", the phone's list on Odd Mon");
      assert.strictEqual(count(grid(v), line), 2, "the line and the hover text, no more");
      assert(new RegExp(`data-id="0"[^>]*title="[^"]*\\n${line}\\n[^"]*"><span class="rlf">${line}</span><span class="t">`).test(grid(v)), "first inside the box, and in its hover text: " + grid(v).slice(0, 1500));
      assert(/class="it" data-id="0"[^>]*><span class="rlf">[^<]*<\/span><b>/.test(list(v)), "first in the list's box");
      assert(PAGE.indexOf(".dlist .it span.rlf::after{content:none}") > PAGE.indexOf(".dlist .it span:not(:last-child)::after"), "no dot after the line: the same weight, so it must come later");
      assert.deepStrictEqual(at(P, "c.rl && c.rl.length").map(c => c.d), [0], "Odd Mon, never Even Mon");
      assert.deepStrictEqual(at(P, "c.ix.includes(4)").length, 1, "the even week's lesson is there, with no line");
      P.run("pickDay(5)"); assert.deepStrictEqual(said(list(P.view())), [], "Even Mon in the phone's list"); P.run("pickDay(0)");
    }
    assert.deepStrictEqual(said(see(P, "classes", "4A")), [], "another class");
    assert.deepStrictEqual(said(see(P, "students", "3A-01")), [], "a student's timetable");
    P.run('show("students", "__build", { build: { cls: "3A", groups: [] } })'); assert(!P.el("bview")._html.includes("Relief"), "nor the one being built");
  });

  await t("the relief teacher's own timetable has a RELIEF box: no lesson to open, a class of its own", async () => {
    const P = rboot([RL()]); await P.tick(); const v = see(P, "teachers", BEN);
    assert.deepStrictEqual(at(P, "c.relief"), [{ d: 0, p: 0, n: 2, a: 460, b: 500, title: "RELIEF · 3A English", lines: ["3-01", "for Ms Aisha Rahman", "Mon 5 Oct"], ix: [] }]);
    const box = /<div class="cell rl"[^>]*>.*?<\/div>/.exec(grid(v))[0], it = /<div class="it rl"[^>]*>.*?<\/div>/.exec(list(v))[0];
    assert(box.includes("<b>RELIEF · 3A English</b>") && box.includes("3-01 · for Ms Aisha Rahman · Mon 5 Oct") && box.includes("7.40–8.20"), box);
    assert(!box.includes("data-id") && !box.includes("--t:") && !it.includes("data-id") && !it.includes("--t:"), box + it);
    assert(it.includes("<b>RELIEF · 3A English</b><span>3-01</span><span>for Ms Aisha Rahman</span><span>Mon 5 Oct</span>"), it);
    assert(!see(P, "teachers", "Mr Daniel Koh").includes("RELIEF"), "nobody else's");
    const M = rboot([RL({ rows: [] })]); await M.tick();   /* published again since, and the lesson moved */
    assert(!see(M, "classes", "3A").includes("Relief:") && see(M, "teachers", BEN).includes("RELIEF · 3A English"), "no lesson marked; the box stays");
    for (const w of ['.cell.rl{', ':root:not([data-theme="light"]) .cell.rl', ':root[data-theme="dark"] .cell.rl', '.dlist .it.rl', ':root:not([data-theme="light"]) .dlist .it.rl', ':root[data-theme="dark"] .dlist .it.rl']) assert(PAGE.includes(w), w);
  });

  await t("each form of the line, word for word", async () => {
    const two = d => { TWIN(d); d.lessons[0][9] = [AISHA, "Ms Grace Yeo"]; };
    const line = async (o, tweak) => { const P = rboot([RL(o)], { tweak }); await P.tick(); const x = said(grid(see(P, "classes", "3A"))); assert.strictEqual(x.length, 1, x.join("|")); return x[0]; };
    assert.strictEqual(await line({}), "Relief: Mr Ben Ong · Mon 5 Oct");
    assert.strictEqual(await line({}, two), "Relief for Ms Aisha Rahman: Mr Ben Ong · Mon 5 Oct");
    assert.strictEqual(await line({ p: 1, n: 1, start: "08:00", end: "08:20" }), "Relief 8.00–8.20: Mr Ben Ong · Mon 5 Oct");
    assert.strictEqual(await line({ n: 1, end: "08:00" }, two), "Relief for Ms Aisha Rahman 7.40–8.00: Mr Ben Ong · Mon 5 Oct");
    assert.strictEqual(await line({ combined: "3B Physics, Lab 1", room: "Lab 1" }), "Relief: Mr Ben Ong, combined with 3B Physics, Lab 1 · Mon 5 Oct");
    assert.strictEqual(await line({ combined: "3B Physics, Lab 1", room: "Lab 1" }, two), "Relief for Ms Aisha Rahman: Mr Ben Ong, combined with 3B Physics, Lab 1 · Mon 5 Oct");
    assert.strictEqual(await line({ kind: "self", relief: "" }), "Self-study, no teacher · Mon 5 Oct");
    assert.strictEqual(await line({ kind: "self", relief: "" }, two), "Self-study for Ms Aisha Rahman&#39;s lesson, no teacher · Mon 5 Oct");
    const S2 = rboot([RL({ n: 1, end: "08:00" }), RL({ p: 1, n: 1, start: "08:00", relief: "Mr Daniel Koh" })]); await S2.tick();
    assert.deepStrictEqual(said(grid(see(S2, "classes", "3A"))), ["Relief 7.40–8.00: Mr Ben Ong · Mon 5 Oct", "Relief 8.00–8.20: Mr Daniel Koh · Mon 5 Oct"], "a split lesson: a line a part");
    const band = d => { TWIN(d); d.lessons.push([2, 0, 6, 3, "Sec 3", "", ["3A", "3B"], "Combined Science", "3CS2", ["Mr Daniel Koh"], "3-01", 0]); };   /* a class box that stands for two groups */
    const B = rboot([RL({ rows: [2], p: 6, n: 3, absent: "Ms Grace Yeo", start: "09:40", end: "10:40" })], { tweak: band }); await B.tick();
    assert.deepStrictEqual(said(grid(see(B, "classes", "3A"))), ["Relief for Ms Grace Yeo: Mr Ben Ong · Mon 5 Oct"]);
    assert.deepStrictEqual(said(grid(see(B, "teachers", "Ms Grace Yeo"))), ["Relief: Mr Ben Ong · Mon 5 Oct"], "her own group has one teacher");
    assert.deepStrictEqual(said(grid(see(B, "teachers", "Mr Daniel Koh"))), [], "the other group's teacher");
    const own = RL({ rows: [2], p: 6, n: 3, absent: "Ms Grace Yeo", relief: "", kind: "self" }), G = rboot([own], { tweak: band, answers: { [DURL]: QDAY([own]) } }); await G.tick();
    assert.deepStrictEqual(said(grid(see(G, "classes", "3A"))), ["Self-study for Ms Grace Yeo&#39;s lesson, no teacher · Mon 5 Oct"], "one group of the box: whose it is");
    assert.deepStrictEqual(said(grid(see(G, "teachers", "Ms Grace Yeo"))), ["Self-study, no teacher · Mon 5 Oct"]);
    await G.pick("2026-10-05"); assert.deepStrictEqual(said(grid(see(G, "classes", "3A"))), ["Self-study for Ms Grace Yeo&#39;s lesson, no teacher"]);
    const C = rboot([RL({ combined: "3B Physics, Lab 1", room: "Lab 1" })]); await C.tick(); see(C, "teachers", BEN);
    assert.deepStrictEqual(at(C, "c.relief")[0].lines, ["joins your 3B Physics, Lab 1", "for Ms Aisha Rahman", "Mon 5 Oct"]);
    const N = rboot([RL({ room: "" })]); await N.tick(); see(N, "teachers", BEN);
    assert.deepStrictEqual(at(N, "c.relief")[0].lines, ["for Ms Aisha Rahman", "Mon 5 Oct"], "no room: no empty line");
  });

  await t("a picked date: its own reliefs alone, without the date words; they come and go with the date", async () => {
    const P = rboot([RL({ relief: "Mr Daniel Koh" })], { answers: { [DURL]: QDAY([RL()]), "/api/day?date=2026-10-06": [200, Object.assign({}, QUIET, { reliefs: [] })] } }); await P.tick();
    see(P, "classes", "3A"); await P.pick("2026-10-05");
    assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Ben Ong"]); assert.deepStrictEqual(said(list(P.view())), ["Relief: Mr Ben Ong"]);
    see(P, "teachers", BEN); assert.deepStrictEqual(at(P, "c.relief")[0].lines, ["3-01", "for Ms Aisha Rahman"]);
    assert(!see(P, "teachers", "Mr Daniel Koh").includes("RELIEF"), "not the week's");
    await P.pick("2026-10-06"); assert(!see(P, "classes", "3A").includes("Relief"), "a date with none");
    await P.pick(""); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Daniel Koh · Mon 5 Oct"], "the usual timetable: the week's again");
    const H = rboot([RL()], { answers: { "/api/day?date=2026-10-12": [200, Object.assign({}, HOLIDAY, { reliefs: [RL({ date: "2026-10-12" })] })] } }); await H.tick();
    see(H, "teachers", BEN); await H.pick("2026-10-12"); assert(H.view().includes("Not a school day.") && !H.view().includes("RELIEF"), H.view().slice(0, 900));
    const X = rboot([RL()], { answers: { [DURL]: [200, Object.assign({}, DAY, { reliefs: [RL()] })] } }); await X.tick(); await X.pick("2026-10-05");
    assert(!see(X, "classes", "3A").includes("Relief"), "a lesson crossed out says no relief");
  });

  await t("a relief box outside the lessons' span widens the page, on a date and in the week", async () => {
    const far = RL({ p: 20, n: 2, start: "14:20", end: "15:00", rows: [] }), P = rboot([far], { answers: { [DURL]: QDAY([far]) } }); await P.tick();
    const ends = () => JSON.parse(P.run("JSON.stringify(S.current.span || spanOf(S.current))"));
    see(P, "teachers", BEN); assert.strictEqual(ends()[1], 900); assert(grid(P.view()).includes("RELIEF"));
    await P.pick("2026-10-05"); see(P, "teachers", BEN); assert.strictEqual(ends()[1], 900, "on the date too");
    const left = /class="cell rl" tabindex="0" style="left:([\d.]+)%;width:calc\(([\d.]+)%/.exec(grid(P.view())); assert(+left[1] + +left[2] <= 100.01 && +left[2] > 1, left[0]);
    see(P, "teachers", AISHA); assert(ends()[1] < 900, "only where the box is");
  });

  await t("who's free on a date: the relief teacher is busy, self-study keeps nobody, and Find a time says so", async () => {
    const free = (P, a, b) => { P.run(`S.fmode = "time"; S.ff = { d: 0, from: ${a}, to: ${b} }; show("free", null)`); return names(P.view(), "Teachers free", "Rooms free"); };
    const P = rboot([RL({ relief: "Mr Daniel Koh" })], { answers: { [DURL]: QDAY([RL()]) } }); await P.tick();
    assert(free(P, 0, 0).includes(BEN) && free(P, 0, 0).includes("Mr Daniel Koh"), "without a date reliefs do not count");
    await P.pick("2026-10-05");
    assert(!free(P, 0, 1).includes(BEN) && !free(P, 1, 1).includes(BEN) && free(P, 2, 2).includes(BEN) && free(P, 0, 0).includes("Mr Daniel Koh"));
    const busy = Q => { free(Q, 0, 0); return Q.view(); }, WITH = " Duties, events, reliefs and the rooms they take count as busy; lessons that don't happen do not.", WITHOUT = " Duties, events and the rooms they take count as busy; lessons that don't happen do not.";
    assert(busy(P).includes(WITH), "a list of reliefs: named");
    for (const r of [undefined, null]) { const Q = rboot([], { answers: { [DURL]: QDAY(r) } }); await Q.tick(); await Q.pick("2026-10-05"); assert(busy(Q).includes(WITHOUT), "not told or not read: not named"); }
    const note = Q => { Q.run(`S.fmode = "find"; S.ft.names = ["${BEN}"]; show("free", null); drawShared()`); return Q.el("ftout")._html; };
    assert(note(P).includes("So do duties, events and reliefs on this date; lessons that don't happen do not."), note(P));
    for (const r of [undefined, null]) { const Q = rboot([], { answers: { [DURL]: QDAY(r) } }); await Q.tick(); await Q.pick("2026-10-05"); assert(note(Q).includes("So do duties and events on this date;"), "reliefs are not known here: " + note(Q)); }
    const Z = rboot([], { answers: { [DURL]: QDAY([RL({ kind: "self", relief: "" })]) } }); await Z.tick(); await Z.pick("2026-10-05"); assert.strictEqual(Z.run("dayBusy(0).has('')"), false);
  });

  await t("the downloads' rows, the figures and the legend are the same with and without reliefs", async () => {
    const P = rboot([RL()]), Q = rboot([]); await P.tick(); await Q.tick();
    for (const [tab, key] of [["classes", "3A"], ["teachers", AISHA], ["teachers", BEN], ["rooms", "3-01"]]) {
      const same = X => { see(X, tab, key); return X.run("JSON.stringify([S.current.rows, S.current.stats, S.current.legend, S.current.codes])"); };
      assert.strictEqual(same(P), same(Q), key);
    }
  });

  await t("who asks: a page with dates, never a student's or a personal one; the week asked for is the page's", async () => {
    const asks = P => P.fetched.filter(u => u.startsWith("/api/timetable/reliefs"));
    for (const mode of ["teacher", "committee", "staff"]) { const P = rboot([], { app: { mode, me: BEN } }); await P.tick(); assert.deepStrictEqual(asks(P), [RLURL], mode); }
    for (const app of [{ mode: "student", tabs: ["classes", "students"] }, { dates: false }]) { const P = rboot([RL()], { app, answers: { [DURL]: QDAY([RL()]) } }); await P.tick(); assert.deepStrictEqual(asks(P), []);
      if (app.mode) { await P.pick("2026-10-05"); assert(!see(P, "classes", "3A").includes("Relief"), "a student's page draws none, whatever comes"); } }
    const me = boot({ "/api/me/exams": [200, { schedules: [] }] }, { mode: "personal", tabs: [], dates: true, exams: true, published_at: STAMP }); await me.tick(); assert.deepStrictEqual(asks(me), []);
    const saved = boot({}, null); await saved.tick(); assert.deepStrictEqual(asks(saved), [], "a saved copy");
    const ns = boot({ "/api/published/exams": LIST }, Object.assign({}, APP, { published_at: undefined })); await ns.tick(); assert.deepStrictEqual(asks(ns), ["/api/timetable/reliefs"], "no stamp: none sent");
    /* another week with nothing laid over it: the page has no APP.on, its address has the date */
    const O = rboot([RL({ relief: "Mr Daniel Koh" })], { opt: { search: "?on=2026-10-21" }, answers: { [RLURL + "&on=2026-10-21"]: week([RL({ date: "2026-10-19" })], { from: "2026-10-19", to: "2026-10-23" }), "/api/day?date=2026-10-21": [200, Object.assign({}, QUIET, { date: "2026-10-21", day: "Odd Wed", reliefs: [] })] } });
    await O.tick(); assert.deepStrictEqual(asks(O), [RLURL + "&on=2026-10-21"]); await O.pick("");
    assert.deepStrictEqual(said(grid(see(O, "classes", "3A"))), ["Relief: Mr Ben Ong · Mon 19 Oct"]);
    const A = rboot([], { app: { on: "2026-10-19" }, opt: { search: "?on=2026-10-21" } }); await A.tick(); assert.deepStrictEqual(asks(A), [RLURL + "&on=2026-10-19"], "the page's own on comes first, once");
    const B = rboot([], { opt: { search: "?on=2026-10-5" } }); await B.tick(); assert.deepStrictEqual(asks(B), [RLURL], "a malformed on= is not sent");
    /* the answer is of another week than the page's */
    const W = rboot([], { app: { on: "2026-10-19" }, answers: { [RLURL]: week([RL()]) } }); await W.tick();
    assert(!see(W, "classes", "3A").includes("Relief:") && W.el("onmsg").textContent === NOREAD, W.el("onmsg").textContent);
    const E = rboot([], { opt: { search: "?on=2026-10-24" }, answers: { [RLURL]: week([RL({ date: "2026-10-19" })], { from: "2026-10-19", to: "2026-10-23" }) } }); await E.tick();
    await E.pick(""); assert(see(E, "classes", "3A").includes("Relief:"), "a Saturday asked for shows the week before it, as the server reads it");
  });

  await t("reliefs refused or not read: a 403 says nothing, anything else its sentence, and the timetable is drawn", async () => {
    const see3 = async a => { const P = rboot(a); await P.tick(); assert.strictEqual(count(grid(see(P, "classes", "3A")), 'class="row'), 10, "the grid"); assert(!P.view().includes("Relief")); return P; };
    const no = await see3([403, { error: "Sign in with your own code or password to see reliefs." }]); assert.strictEqual(no.el("onmsg").hidden, true); assert.strictEqual(no.el("onmsg").textContent, "");
    const un = await see3([503, { error: NOREAD }]); assert.strictEqual(un.el("onmsg").textContent, NOREAD); assert.strictEqual(un.el("onmsg").hidden, false);
    const re = await see3([409, { error: "The timetable was published again: reload the page." }]); assert.strictEqual(re.el("onmsg").textContent, "The timetable was published again: reload the page.");
    for (const body of [null, {}, { reliefs: "x" }]) assert.strictEqual((await see3([200, body])).el("onmsg").textContent, NOREAD);
    const off = boot({ "/api/published/exams": LIST, [RLURL]: [200, null, Promise.reject(new Error("no network"))] }, APP); await off.tick(); assert.strictEqual(off.el("onmsg").textContent, NOREAD);
    un.answers[DURL] = QDAY([]); await un.pick("2026-10-05"); assert.strictEqual(un.el("onmsg").hidden, true, "the date's own reliefs were read");
    await un.pick(""); assert.strictEqual(un.el("onmsg").textContent, NOREAD, "back on the week they are still not shown");
    await un.pick("2026-11-02"); assert.strictEqual(un.el("onmsg").textContent, "The timetable on that date could not be loaded. Try again.", "a date's own trouble is said first");
    const say = async (r, day) => { const P = rboot([RL()], { answers: { [DURL]: QDAY(r, day) } }); await P.tick(); await P.pick("2026-10-05"); assert(!see(P, "classes", "3A").includes("Relief:"), "never the week's in their place"); return P.el("onmsg"); };
    assert.strictEqual((await say(null)).textContent, NOREAD); assert.strictEqual((await say(null)).hidden, false);
    assert.strictEqual((await say(undefined)).hidden, true, "not told: nothing said");
    assert.strictEqual((await say(null, { day: null })).hidden, true, "no school that day: none to miss");
  });

  await t("late answers: not on a picked date, not over a newer one; a new day asks again", async () => {
    let go; const held = new Promise(r => { go = r; });
    const P = rboot([...week([RL({ relief: "Mr Daniel Koh" })]), held], { answers: { [DURL]: QDAY([RL()]) } }); await P.tick();
    see(P, "classes", "3A"); await P.pick("2026-10-05"); go(); await P.tick();
    assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Ben Ong"]); await P.pick(""); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Daniel Koh · Mon 5 Oct"]);
    let fail; const F = rboot([503, { error: NOREAD }, new Promise(r => { fail = r; })], { answers: { [DURL]: QDAY([RL()]) } }); await F.tick(); await F.pick("2026-10-05"); fail(); await F.tick();
    assert.strictEqual(F.el("onmsg").hidden, true, "the week's trouble is not said on a date"); await F.pick(""); assert.strictEqual(F.el("onmsg").textContent, NOREAD);
    /* open over midnight: the first answer comes after the second */
    let old; const M = rboot([...week([RL({ relief: "Mr Daniel Koh" })]), new Promise(r => { old = r; })], { opt: { t: Date.UTC(2026, 9, 5, 12) } }); await M.tick(); see(M, "classes", "3A");
    const wake = async P => { P.opt.t += 864e5; P.on.visibilitychange.forEach(f => f()); await P.tick(); };
    M.answers[RLURL] = week([RL()]); await wake(M); assert.deepStrictEqual(said(grid(M.view())), ["Relief: Mr Ben Ong · Mon 5 Oct"], "drawn in the view in front");
    old(); await M.tick(); assert.deepStrictEqual(said(grid(M.view())), ["Relief: Mr Ben Ong · Mon 5 Oct"]);
    M.answers[RLURL] = [503, { error: NOREAD }]; await wake(M); assert.deepStrictEqual(said(grid(M.view())), [], "the old week's do not stay"); assert.strictEqual(M.el("onmsg").textContent, NOREAD);
    M.answers[RLURL] = week([]); await wake(M); assert.strictEqual(M.el("onmsg").hidden, true, "read again: the sentence goes");
    assert.strictEqual(M.fetched.filter(u => u === RLURL).length, 4);
    /* another tab is in front when the answer comes: it stays */
    let late; const L2 = rboot([...week([RL()]), new Promise(r => { late = r; })]); await L2.tick(); L2.run('show("lessons", null)'); const w = L2.el("view").writes; late(); await L2.tick();
    assert(L2.run("S.tab") === "lessons" && L2.el("view").writes === w); assert.deepStrictEqual(said(grid(see(L2, "classes", "3A"))).length, 1);
  });

  await t("names are escaped in the line, the box and the hover text", async () => {
    const BAD = 'A <b>"&', SAFE = "A &lt;b&gt;&quot;&amp;", tweak = d => { d.lessons[0][9] = [BAD, "Ms Grace Yeo"]; d.teachers.push([BAD, "AB", "", null]); d.lessons.push([5, 1, 0, 1, "Sec 4", "", ["4A"], "English", "Entire Class", [BAD], "4-01", 0]); };
    const P = rboot([RL({ absent: BAD, relief: BAD, lesson: BAD, room: BAD, combined: "" }), RL({ absent: BAD, relief: BAD, combined: BAD })], { tweak }); await P.tick();
    let v = see(P, "classes", "3A"); const line = `Relief for ${SAFE}: ${SAFE} · Mon 5 Oct`;
    for (const part of [grid(v), list(v)]) assert(part.includes(`<span class="rlf">${line}</span><span class="rlf">Relief for ${SAFE}: ${SAFE}, combined with ${SAFE} · Mon 5 Oct</span>`), part.slice(0, 1500));
    assert(new RegExp(`title="[^"]*\\n${line}\\n`).test(grid(v)), "the hover text"); assert(!v.includes(BAD));
    v = see(P, "teachers", BAD);
    for (const part of [grid(v), list(v)]) assert(part.includes(`<b>RELIEF · ${SAFE}</b>`) && part.includes(`for ${SAFE}`) && part.includes(`joins your ${SAFE}`), part.slice(0, 1500));
    assert(grid(v).includes(`title="RELIEF · ${SAFE}\n${SAFE}\nfor ${SAFE}\nMon 5 Oct`), grid(v).slice(0, 1500)); assert(!v.includes(BAD));
  });

  await t("the line reads on a special lesson in the dark theme: its colour comes after the box's own", async () => {
    const rule = ".dlist .it.sp .rlf{color:var(--ink)}"; assert(PAGE.indexOf(rule) > PAGE.indexOf(".dlist .it.sp span{color:#3b4a5e}"), "there, and later");
    assert(!/\.cell\.sp span\{/.test(PAGE), "the grid's special box recolours no plain span");
  });

  await t("the line in a box may take two lines, and the other lines give way (measured in a browser; here the rule is there, after the one that cuts a box's spans)", async () => {
    const rule = (/\n\.cell \.rlf\{([^}]*)\}/.exec(PAGE) || [])[1] || ""; for (const w of ["flex:none", "max-width:100%", "-webkit-line-clamp:2", "white-space:normal", "overflow-wrap:anywhere"]) assert(rule.includes(w), w + ": " + rule);
    assert(PAGE.indexOf("\n.cell .rlf{") > PAGE.indexOf(".cell span{white-space:nowrap")); assert(PAGE.includes(".cell:has(.rlf ~ .rlf) .rlf{-webkit-line-clamp:1}"), "a box with more lines: one each"); assert(!/\.dlist \.it \.rlf\{[^}]*clamp/.test(PAGE), "the phone's list has room: all of it");
  });

  await t("printing draws the view in front as the usual timetable, and again with its reliefs after", async () => {
    const far = [RL({ rows: [3], p: 9, n: 2, combined: "4A English, LT2" }), RL({ p: 20, n: 2, rows: [] }), RL()];   /* one over Ben's own lesson (two lanes), one after the last lesson, one on 3A's English */
    const both = (rows) => rboot(rows, { answers: { [DURL]: QDAY(rows) } }), fire = (X, w) => (X.wins[w] || []).forEach(f => f());
    const P = both(far), U = both([]); await P.tick(); await U.tick();
    const state = X => X.run("JSON.stringify([S.current.rows, S.current.cells, S.current.span, S.on, S.onWant, S.pd, S.pdBy, S.whole, S.tab, S.key, S.reliefs, location.hash])") + X.el("onmsg").textContent + X.el("onmsg").hidden + X.el("onDate").value;
    for (const date of ["", "2026-10-05"]) {
      if (date) { await P.pick(date); await U.pick(date); }
      P.run("pickDay(3)"); U.run("pickDay(3)"); P.run('onMsg("A message")'); U.run('onMsg("A message")');
      for (const [tab, key] of [["teachers", BEN], ["classes", "3A"], ["teachers", AISHA], ["rooms", "3-01"]]) {
        const v = see(P, tab, key), was = state(P), asked = P.fetched.length, usual = see(U, tab, key); assert.notStrictEqual(v, usual);
        fire(P, "beforeprint"); assert.strictEqual(P.view(), usual, `${key} ${date}: lanes, hours and all as the usual timetable`); assert.strictEqual(state(P), was);
        fire(P, "afterprint"); assert.strictEqual(P.view(), v, "as it was"); assert.strictEqual(state(P), was); assert.strictEqual(P.fetched.length, asked, "nothing asked");
      }
    }
    see(P, "teachers", BEN); assert(grid(P.view()).includes("--h:96px")); fire(P, "beforeprint"); assert(!P.view().includes("--h:96px") && grid(P.view()).includes("--h:62px")); fire(P, "afterprint");
    const still = (X, why) => { const w = X.el("view").writes; fire(X, "beforeprint"); fire(X, "afterprint"); assert.strictEqual(X.el("view").writes, w, why); };
    see(P, "classes", "4A"); await P.pick(""); see(P, "teachers", "Mr Daniel Koh"); still(P, "no relief on it: not drawn again");
    see(P, "classes", "3A"); P.run('show("lessons", null)'); still(P, "another tab in front"); see(U, "classes", "3A"); still(U, "no reliefs at all");
  });

  /* ------------ a page that is left and comes back. place: everything of the view but the reliefs themselves */
  const leave = P => (P.wins.pagehide || []).forEach(f => f({ type: "pagehide" })), back = async P => { P.wins.pageshow.forEach(f => f({ type: "pageshow", persisted: true })); await P.tick(); };
  const wakeUp = async (P, min) => { P.opt.t += min * 6e4; P.on.visibilitychange.forEach(f => f()); await P.tick(); };
  const asks = P => ["/api/timetable/reliefs", "/api/day"].map(u => P.fetched.filter(x => x.startsWith(u)).length), NOTOLD = [403, { error: "Sign in with your own code or password to see reliefs." }];
  const place = P => P.run("JSON.stringify([S.tab, S.key, S.onWant, S.on && S.on.date, S.pd, S.pdBy, S.whole, S.fq, S.ft, S.ff, S.fmode, location.hash])") + P.el("onDate").value + P.el("list").writes + "/" + P.el("tabs").writes;
  const KOH = "Mr Daniel Koh", DAYGONE = "The timetable was published again: reload the page.";
  const opened = async (o = {}) => { const P = rboot([RL({ relief: KOH })], Object.assign({ opt: { t: Date.UTC(2026, 9, 5, 2) }, answers: { [DURL]: QDAY([RL()]) } }, o)); await P.tick(); return P; };

  await t("a page that is left holds no relief; brought back it asks again, in the same place", async () => {
    const P = await opened(); see(P, "classes", "3A"); P.run("pickDay(3)"); P.run('S.fq = "3"'); const was = place(P);
    leave(P); assert(!P.view().includes("Relief") && P.run("S.reliefs.length") === 0 && !P.run("JSON.stringify(S.current)").includes("Relief")); assert.strictEqual(place(P), was); assert.deepStrictEqual(asks(P), [1, 0], "leaving asks nothing");
    P.answers[RLURL] = week([RL()]); await back(P);
    assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Ben Ong · Mon 5 Oct"]); assert.strictEqual(place(P), was); assert.deepStrictEqual(asks(P), [2, 0]);
    leave(P); P.answers[RLURL] = NOTOLD; await back(P);
    assert(!P.view().includes("Relief")); assert.strictEqual(P.el("onmsg").hidden, true, "a 403 says nothing"); assert.strictEqual(place(P), was);
    see(P, "teachers", BEN); assert(!P.view().includes("RELIEF"));
    P.wins.pageshow.forEach(f => f({})); await P.tick(); assert.deepStrictEqual(asks(P), [3, 0], "a page just opened asks once, as it loads");
  });

  await t("left on a picked date: its reliefs go and are asked again, the date, its event and the view kept", async () => {
    const DAYR = reliefs => [200, Object.assign({}, EVDAY, { reliefs })], MINE = RL({ rows: [1], p: 2, n: 2, absent: KOH, relief: "Ms Grace Yeo" });
    const P = await opened({ answers: { [DURL]: DAYR([MINE]) } }); await P.pick("2026-10-05"); P.el("onDate").value = "2026-10-05"; see(P, "teachers", "Ms Grace Yeo"); const was = place(P), v = P.view(); assert(v.includes("RELIEF"));
    leave(P); assert(!P.view().includes("RELIEF") && P.view().includes(TRIP)); assert.strictEqual(P.run("'reliefs' in S.on"), false); assert.strictEqual(place(P), was);
    await back(P); assert.strictEqual(P.view(), v); assert.strictEqual(place(P), was); assert.deepStrictEqual(asks(P), [2, 2]);
    leave(P); P.answers[RLURL] = NOTOLD; P.answers[DURL] = QDAY(undefined); await back(P);
    assert(!P.view().includes("RELIEF") && P.view().includes(TRIP)); assert.strictEqual(P.el("onmsg").hidden, true); assert.strictEqual(place(P), was);
    for (const [a, msg] of [[DAYR(null), NOREAD], [[409, { error: DAYGONE, published_at: "x" }], DAYGONE], [QDAY([MINE], { published_at: "x" }), DAYGONE], [[500, null], NOREAD], [[200, { href: "/timetable?on=2026-10-05" }], DAYGONE]]) {
      leave(P); P.answers[DURL] = a; await back(P); assert(!P.view().includes("RELIEF")); assert.strictEqual(P.el("onmsg").textContent, msg); assert.strictEqual(place(P), was, "the date stays"); assert.strictEqual(P.loc.href, "http://x/timetable"); }
    P.answers[RLURL] = week([RL({ relief: KOH })]); P.answers[DURL] = DAYR([]); leave(P); await back(P); assert.strictEqual(P.el("onmsg").hidden, true, "read again: the sentence goes");
    await P.pick(""); assert.deepStrictEqual(said(grid(see(P, "classes", "3A"))), ["Relief: Mr Daniel Koh · Mon 5 Oct"], "the week's, read again too");
  });

  await t("an answer asked for before the page was left is not taken after", async () => {
    let w, d; const hw = new Promise(r => { w = r; }), hd = new Promise(r => { d = r; });
    const P = await opened(); see(P, "classes", "3A"); P.answers[RLURL] = [...week([RL()]), hw]; P.opt.t += 864e5; P.on.visibilitychange.forEach(f => f());   /* a new day asks */
    leave(P); w(); await P.tick(); assert(!P.view().includes("Relief") && P.run("S.reliefs.length") === 0);
    P.answers[RLURL] = NOTOLD; await back(P); assert(!P.view().includes("Relief"));
    const Q = await opened({ answers: { [DURL]: [...QDAY([RL()]), hd] } }); see(Q, "classes", "3A"); await Q.pick("2026-10-05"); leave(Q); d(); await Q.tick();
    assert.strictEqual(Q.run("S.on"), null); assert(!Q.view().includes("Relief"));
    Q.answers[RLURL] = NOTOLD; Q.answers[DURL] = QDAY(undefined); await back(Q); assert.strictEqual(Q.run("S.on.date"), "2026-10-05", "the date that was being picked is asked for again"); assert(!Q.view().includes("Relief")); assert.deepStrictEqual(asks(Q), [2, 2]);
  });

  await t("seen again after five minutes it asks again, the date too; sooner, nothing; never twice at once", async () => {
    const P = await opened(); see(P, "classes", "3A"); const was = place(P); P.answers[RLURL] = week([RL()]);
    await wakeUp(P, 5); assert.deepStrictEqual(asks(P), [1, 0], "five minutes is not more than five"); assert.strictEqual(said(grid(P.view()))[0], "Relief: Mr Daniel Koh · Mon 5 Oct");
    P.document.visibilityState = "hidden"; await wakeUp(P, 1); assert.deepStrictEqual(asks(P), [1, 0], "hidden"); P.document.visibilityState = "visible";
    await wakeUp(P, 0); assert.deepStrictEqual(asks(P), [2, 0]); assert.strictEqual(said(grid(P.view()))[0], "Relief: Mr Ben Ong · Mon 5 Oct"); assert.strictEqual(place(P), was);
    const writes = P.el("view").writes; await wakeUp(P, 4); assert.deepStrictEqual(asks(P), [2, 0]); assert.strictEqual(P.el("view").writes, writes);
    await P.pick("2026-10-05"); await wakeUp(P, 2); assert.deepStrictEqual(asks(P), [3, 1], "the date was answered two minutes ago");
    P.answers[DURL] = QDAY([RL({ relief: KOH })]); await wakeUp(P, 6); assert.deepStrictEqual(asks(P), [4, 2]); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Daniel Koh"]);
    let w, d; P.answers[RLURL] = [...week([RL()]), new Promise(r => { w = r; })]; P.answers[DURL] = [...QDAY([RL()]), new Promise(r => { d = r; })];
    await wakeUp(P, 6); await wakeUp(P, 6); await back(P); assert.deepStrictEqual(asks(P), [5, 3], "one is out: no second"); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Daniel Koh"], "the last answer's until the new one");
    w(); d(); await P.tick(); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Ben Ong"]); P.answers[RLURL].pop(); P.answers[DURL].pop(); await wakeUp(P, 6); assert.deepStrictEqual(asks(P), [6, 4], "answered: asked again when old");
    /* left and back over midnight, where the browser says both: a new day, an old answer and a page brought back are one question */
    for (const first of ["pageshow", "visible"]) { const M = await opened(); await M.pick("2026-10-05"); leave(M); M.opt.t += 864e5;
      const show = () => M.wins.pageshow.forEach(f => f({ persisted: true })), seen = () => M.on.visibilitychange.forEach(f => f());
      if (first === "pageshow") { show(); seen(); } else { seen(); show(); }
      await M.tick(); assert.deepStrictEqual(asks(M), [2, 2], first); }
  });

  await t("who's free and find a time on a date: reliefs taken off do not count, and count again after", async () => {
    const P = await opened(), isFree = () => names(P.view(), "Teachers free", "Rooms free").includes(BEN); await P.pick("2026-10-05"); P.run('S.ff = { d: 0, from: 0, to: 1 }; show("free", null)'); const v = P.view(), was = place(P); assert(!isFree());
    leave(P); assert(isFree() && !P.view().includes("reliefs")); await back(P); assert.strictEqual(P.view(), v); assert.strictEqual(place(P), was);
    P.run('S.fmode = "find"; S.ft = { names: [' + JSON.stringify(BEN) + '], q: "be", n: 1 }; show("free", null)'); const f = P.el("ftout").innerHTML, w = [P.el("view").writes, P.el("fplist").writes], here = place(P); assert(f.includes("events and reliefs") && !f.includes("<b>7.40"), f);
    leave(P); assert(P.el("ftout").innerHTML.includes("<b>7.40") && !P.el("ftout").innerHTML.includes("reliefs")); await back(P); assert.strictEqual(P.el("ftout").innerHTML, f);
    assert.deepStrictEqual([P.el("view").writes, P.el("fplist").writes], w, "the typed name and the ticks are not drawn again"); assert.strictEqual(place(P), here);
    P.run('show("lessons", null)'); const l = P.el("view").writes; leave(P); await back(P); assert.strictEqual(P.el("view").writes, l, "another tab is left alone");
  });

  await t("a question that failed is asked again the next time the tab is seen, however soon; a 403 is an answer", async () => {
    const P = await opened(); await P.pick("2026-10-05"); P.answers[RLURL] = [503, { error: NOREAD }]; P.answers[DURL] = [500, null]; await wakeUp(P, 6); assert.deepStrictEqual(asks(P), [2, 2]); assert.strictEqual(P.el("onmsg").textContent, NOREAD);
    P.answers[RLURL] = week([RL()]); P.answers[DURL] = QDAY([RL()]); await wakeUp(P, 1); assert.deepStrictEqual(asks(P), [3, 3]); assert.deepStrictEqual(said(grid(see(P, "classes", "3A"))), ["Relief: Mr Ben Ong"]); assert.strictEqual(P.el("onmsg").hidden, true);
    await wakeUp(P, 1); assert.deepStrictEqual(asks(P), [3, 3], "answered"); P.answers[RLURL] = P.answers[DURL] = NOTOLD; await wakeUp(P, 6); await wakeUp(P, 1); assert.deepStrictEqual(asks(P), [4, 4]);
  });

  await t("a date's reliefs, none and then not read: who's free no longer says they count", async () => {
    const P = await opened({ answers: { [DURL]: QDAY([]) } }); await P.pick("2026-10-05"); P.run('S.ff = { d: 0, from: 0, to: 1 }; show("free", null)'); assert(P.view().includes("events, reliefs and"));
    P.answers[DURL] = QDAY(null); await wakeUp(P, 6); assert(!P.view().includes("reliefs"), "drawn again"); assert.strictEqual(P.el("onmsg").textContent, NOREAD);
  });

  await t("left, and still there without being brought back: the next time it is shown or seen it asks for all of it, once", async () => {
    for (const how of ["visible", "pageshow"]) { const back1 = async P => { if (how === "visible") P.on.visibilitychange.forEach(f => f()); else P.wins.pageshow.forEach(f => f({ persisted: false })); await P.tick(); };
      const P = await opened(); await P.pick("2026-10-05"); see(P, "classes", "3A"); leave(P); await back1(P); assert.deepStrictEqual(asks(P), [2, 2], how); assert.deepStrictEqual(said(grid(P.view())), ["Relief: Mr Ben Ong"]);
      await back1(P); assert.deepStrictEqual(asks(P), [2, 2], "once");
      const Q = await opened({ answers: { [DURL]: [...QDAY([RL()]), new Promise(() => {})] } }); await Q.pick("2026-10-05"); leave(Q); Q.answers[DURL] = QDAY([RL()]); await back1(Q); assert.strictEqual(Q.run("S.on && S.on.date"), "2026-10-05", "the date that was being picked"); assert.deepStrictEqual(asks(Q), [2, 2]); }
  });

  await t("a student's page never asks, left, back or seen again", async () => {
    for (const mode of ["student", "personal"]) { const P = await opened({ app: { mode }, answers: { [DURL]: QDAY(undefined), "/api/me/exams": LIST } }); if (mode === "student") await P.pick("2026-10-05");
      const n = P.fetched.length, w = P.el("view").writes; leave(P); await back(P); await wakeUp(P, 9); assert.strictEqual(P.fetched.length, n, mode); assert.strictEqual(P.el("view").writes, w, mode); }
  });

  await t("the lesson's pop-up says the relief lines of the box it was opened from, and no others", async () => {
    const press = (P, id) => { const c = { dataset: { id: String(id) }, matches: () => false, classList: { contains: k => k === "cell" }, closest: () => null }; P.on.click.forEach(f => f({ target: { closest: s => s.includes(".cell") ? c : null } })); return P.el("dlgT").innerHTML; };
    const BAD = 'A <b>"&', rows = [RL(), RL({ relief: BAD }), RL({ rows: [2], p: 6, n: 3, absent: "Ms Grace Yeo" })], band = d => { TWIN(d); d.lessons.push([2, 0, 6, 3, "Sec 3", "", ["3A", "3B"], "Combined Science", "3CS2", [KOH], "3-01", 0]); }, P = await opened({ tweak: band, answers: { [RLURL]: week(rows), [DURL]: QDAY(rows) } });
    for (const [tab, key] of [["classes", "3A"], ["teachers", AISHA], ["rooms", "3-01"]]) { see(P, tab, key);
      assert(press(P, 0).includes('</div><div><span class="rlf">Relief: Mr Ben Ong · Mon 5 Oct</span></div><div><span class="rlf">Relief: A &lt;b&gt;&quot;&amp; · Mon 5 Oct</span></div>'), P.el("dlgT").innerHTML); }
    see(P, "classes", "3A"); const key = { dataset: { id: "0" } }; P.el("dlgT").innerHTML = ""; P.on.keydown.forEach(f => f({ key: "Enter", target: { closest: s => s.startsWith(".cell") ? key : null } })); assert(P.el("dlgT").innerHTML.includes("Relief: Mr Ben Ong"), "the keyboard opens it too");
    /* the science band has two groups at the same lesson time: only the box that holds Ms Yeo's says her relief */
    see(P, "classes", "3A"); assert(press(P, 2).includes("Relief for Ms Grace Yeo: Mr Ben Ong")); see(P, "teachers", KOH); assert(!press(P, 2).includes("Relief"), "only its own box's lines");
    await P.pick("2026-10-05"); see(P, "classes", "3A"); assert(press(P, 0).includes('<span class="rlf">Relief: Mr Ben Ong</span>'), "a date: as its box says it"); await P.pick("");
    see(P, "classes", "3A"); const T = press(P, 0), plain = T.replace(/<div><span class="rlf">.*?<\/span><\/div>/g, ""); assert.notStrictEqual(T, plain);
    P.run('show("lessons", null)'); assert.strictEqual(press(P, 0), plain, "from Lessons"); see(P, "classes", "3A"); P.run('lessonDialog(0, "periods 1 to 2")'); assert(!P.el("dlgT").innerHTML.includes("Relief"), "from My views");
    see(P, "students", "3A-01"); assert(!press(P, 0).includes("Relief"));
    /* open when the page is left: its lines go, and come with the new answer; it is not opened again */
    see(P, "classes", "3A"); press(P, 0); let times = 0; const body = P.el("dlgB").writes; P.el("dlg").showModal = () => times++; leave(P); assert.strictEqual(P.el("dlgT").innerHTML, plain); await back(P); assert.strictEqual(P.el("dlgT").innerHTML, T); assert.deepStrictEqual([times, P.el("dlgB").writes], [0, body]);
    leave(P); P.answers[RLURL] = NOTOLD; await back(P); assert.strictEqual(press(P, 0), plain, "opened after they were taken off: none");
  });

  await t("Print leaves reliefs out", async () => {
    const print = PAGE.slice(PAGE.indexOf("@media print{@page")).split("</style>")[0];
    assert(/\.rlf,\.cell\.rl\{display:none!important\}/.test(print), print);
  });
  await t("a page with its special lessons hidden: what it asks for follows, and the button keeps the view and the date", async () => {
    const on = "2026-10-05", H = { ...APP, on, main: true };
    const P = boot({ "/api/published/exams": LIST, ["/api/day?date=" + on]: [200, DAY] }, H); await P.tick();
    assert.strictEqual(P.run('withOn("/pdf/classes/3A")'), "/pdf/classes/3A?on=2026-10-05&main=1");
    assert(P.fetched.some(u => u.startsWith("/api/timetable/reliefs") && u.endsWith("on=2026-10-05&main=1")), P.fetched.join(" "));
    assert.strictEqual(boot({}, { ...APP, main: true }).run('withOn("/pdf/classes/3A")'), "/pdf/classes/3A?main=1", "this week's");
    assert.strictEqual(boot({}, APP).run('withOn("/pdf/classes/3A")'), "/pdf/classes/3A");
    const press = (lay, href) => { const a = { dataset: { lay }, href, getAttribute: () => href }; P.on.click.forEach(f => f({ target: { closest: s => s === "a[data-lay]" ? a : null } })); return a.href; };
    P.run('show("teachers", "Mr Ben Ong")');
    assert.strictEqual(press("", "/timetable?on=2026-10-05"), "/timetable?on=2026-10-05#teachers/Mr%20Ben%20Ong");
    await P.pick(on); P.run('S.onWant = "2026-10-06"');
    assert.strictEqual(press("1", "/timetable/mine"), "/timetable/mine?on=2026-10-06&main=1#teachers/Mr%20Ben%20Ong", "the date picked");
    assert.strictEqual(press("", "/timetable?on=2026-10-05"), "/timetable?on=2026-10-06#teachers/Mr%20Ben%20Ong");
  });
  await t("a date on a page with its special lessons hidden says so, and never calls it the usual timetable", async () => {
    const say = async hidden => { const P = boot({ "/api/published/exams": LIST, "/api/day?date=2026-10-06": [200, { ...QUIET, hidden }] }, { ...APP, main: true }); await P.tick(); P.run('show("classes", "3A")'); await P.pick("2026-10-06"); return P.view(); };
    let v = await say(["Orientation week", "Exam prep"]); assert(v.includes("Special lessons are hidden: Orientation week, Exam prep.") && !v.includes("This is the usual"), v);
    v = await say([]); assert(v.includes("This is the usual Odd Tue timetable.") && !v.includes("are hidden"), v);
  });
})().then(() => console.log(`${n} published page tests passed`), e => { console.error(e); process.exit(1); });
