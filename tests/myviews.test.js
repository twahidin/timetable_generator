const assert = require("assert");
const fs = require("fs");
const path = require("path");
const dom = require("./dom.js");
const MyViews = require("../static/myviews.js");
let n = 0; const t = (name, f) => { f(); n++; };

/* A made-up school of two weeks. Ong teaches in two departments, Menon's department has no lesson, 3I comes
   before 3C in the school's order, and lesson 3 is one band lesson of three classes in two groups. */
const SUBJECTS = { Maths: ["Ma", "MA"], "Add Maths": ["AM", "MA"], English: ["EL", "EL"], Physics: ["Phy", "SC"], CCE: ["CCE", ""] };
const teacher = (name, short, dept) => ({ name, short, dept });
const lesson = (id, d, p, level, classes, subject, group, teachers) => ({ id, d, p, n: 2, level, block: "", classes, subject, group, teachers, room: "", i: 0 });
const L1 = lesson(1, 0, 0, "Sec 3", ["3I"], "Maths", "Entire Class", ["Tan Ah"]);
const L2 = lesson(2, 0, 2, "Sec 3", ["3C"], "Maths", "Entire Class", ["Tan Ah", "Lim Bee"]);
const B1 = lesson(3, 1, 0, "Sec 3", ["4B", "3C", "3I"], "Maths", "M1", ["Tan Ah"]);
const B2 = lesson(3, 1, 0, "Sec 3", ["4B", "3C", "3I"], "Add Maths", "M2", ["Ong Cee"]);
const L4 = lesson(4, 2, 0, "Sec 4", ["4A"], "Add Maths", "Entire Class", ["Lim Bee"]);
const L5 = lesson(5, 0, 4, "Sec 4", ["4A"], "Physics", "Entire Class", ["Ong Cee"]);
const L6 = lesson(6, 1, 2, "Sec 4", ["4B"], "English", "Entire Class", ["Nair Dee"]);
const L7 = lesson(7, 3, 2, "Sec 4", ["4A"], "Physics", "Entire Class", ["Koh Eng"]);
const L8 = lesson(8, 2, 2, "Sec 3", ["3I"], "CCE", "Entire Class", ["Tan Ah"]);
const MEETING = ["Tan Ah", 0, 6, 2, "Staff meeting", "Hall", "2.00", "3.00", false, false, 840, 900];
const ZONE = ["Tan Ah", 2, null, 0, "Zone class", "", "4.00", "5.00", false, true];
const T = {
  lessons: [L1, L2, B1, B2, L4, L5, L6, L7, L8],
  staff: [MEETING, ZONE, ["Koh Eng", 0, 6, 2, "Staff meeting", "Hall", "2.00", "3.00", false, false, 840, 900]],
  teachers: [teacher("Tan Ah", "Tan", "MA"), teacher("Lim Bee", "Lim", "MA"), teacher("Ong Cee", "Ong", "SC"),
             teacher("Nair Dee", "Nair", "EL"), teacher("Koh Eng", "Koh", "SC"), teacher("Menon Fay", "Menon", "PE")],
  classes: [{ name: "3I", level: "Sec 3" }, { name: "3C", level: "Sec 3" }, { name: "4A", level: "Sec 4" }, { name: "4B", level: "Sec 4" }],
  levels: ["Sec 3", "Sec 4"],
  deptOf: s => (SUBJECTS[s] || [])[1] || "",
  short: s => (SUBJECTS[s] || [s])[0],
  days: ["Odd Mon", "Odd Tue", "Even Mon", "Even Tue"],
};
const view = over => Object.assign({ name: "View 1", dept: "MA", rows: "teacher", week: "", teachers: [], added: [], levels: [], classes: [] }, over);
const fitting = over => T.lessons.filter(MyViews.fits(T, view(over)));
const rows = over => MyViews.rowsOf(T, view(over));
const blocks = (over, row) => MyViews.blocksOf(T, view(over), row);
const look = bs => bs.map(b => [b.id, b.on, b.main, b.sub]);
const freeze = o => { Object.values(o).forEach(v => { if (v && typeof v === "object") freeze(v); }); return Object.freeze(o); };

t("depts: the subjects' departments, sorted, with no blank one", () => {
  assert.deepStrictEqual(MyViews.depts(T), ["EL", "MA", "SC"]);
});
t("deptTeachers: who teaches it or belongs to it; no department gives everyone", () => {
  assert.deepStrictEqual(MyViews.deptTeachers(T, "MA"), ["Tan Ah", "Lim Bee", "Ong Cee"]);
  assert.deepStrictEqual(MyViews.deptTeachers(T, "SC"), ["Ong Cee", "Koh Eng"]);
  assert.deepStrictEqual(MyViews.deptTeachers(T, ""), ["Tan Ah", "Lim Bee", "Ong Cee", "Nair Dee", "Koh Eng", "Menon Fay"]);
});

t("a department alone", () => {
  assert.deepStrictEqual(fitting({}), [L1, L2, B1, B2, L4]);
  assert.deepStrictEqual(rows({}), ["Lim Bee", "Tan Ah", "Ong Cee"]);
});
t("two of its teachers", () => {
  assert.deepStrictEqual(fitting({ teachers: ["Tan Ah", "Lim Bee"] }), [L1, L2, B1, L4]);
  assert.deepStrictEqual(rows({ teachers: ["Tan Ah", "Lim Bee"] }), ["Lim Bee", "Tan Ah"]);
});
t("a department plus one added: all of the added teacher's lessons, any subject", () => {
  assert.deepStrictEqual(fitting({ added: ["Koh Eng"] }), [L1, L2, B1, B2, L4, L7]);
  assert.deepStrictEqual(rows({ added: ["Koh Eng"] }), ["Lim Bee", "Tan Ah", "Koh Eng", "Ong Cee"]);
  assert.deepStrictEqual(fitting({ dept: "EL", added: ["Tan Ah"] }), [L1, L2, B1, L6, L8]);
});
t("Whole school", () => {
  assert.deepStrictEqual(fitting({ dept: "" }), T.lessons);
  assert.deepStrictEqual(rows({ dept: "" }), ["Nair Dee", "Lim Bee", "Tan Ah", "Koh Eng", "Ong Cee"]);
  assert.deepStrictEqual(rows({ dept: "", rows: "class" }), ["3I", "3C", "4A", "4B"]);
});
t("teachers with no department come last", () => {
  const T2 = Object.assign({}, T, { teachers: T.teachers.map(x => x.name === "Nair Dee" ? teacher(x.name, x.short, "") : x) });
  assert.deepStrictEqual(MyViews.rowsOf(T2, view({ dept: "" })), ["Lim Bee", "Tan Ah", "Koh Eng", "Ong Cee", "Nair Dee"]);
});
t("level and class together", () => {
  const v = { dept: "", levels: ["Sec 4"], classes: ["3I", "4A"] };
  assert.deepStrictEqual(fitting(v), [L4, L5, L7]);
  assert.deepStrictEqual(rows(Object.assign({ rows: "class" }, v)), ["4A"]);
});
t("any class of a shared lesson fits, but only the chosen classes get a row", () => {
  assert.deepStrictEqual(fitting({ classes: ["3I"] }), [L1, B1, B2]);
  assert.deepStrictEqual(rows({ classes: ["3I"], rows: "class" }), ["3I"]);
  assert.deepStrictEqual(rows({ levels: ["Sec 3"], rows: "class" }), ["3I", "3C"]);
});
t("an added teacher with a level", () => {
  assert.deepStrictEqual(fitting({ added: ["Koh Eng"], levels: ["Sec 4"] }), [L4, L7]);
  assert.deepStrictEqual(rows({ added: ["Koh Eng"], levels: ["Sec 4"] }), ["Lim Bee", "Koh Eng"]);
});
t("a ticked or added teacher with no fitting lesson still has a row", () => {
  assert.deepStrictEqual(rows({ teachers: ["Lim Bee"], classes: ["4B"] }), ["Lim Bee"]);
  assert.deepStrictEqual(rows({ added: ["Menon Fay"], classes: ["4B"] }), ["Tan Ah", "Menon Fay", "Ong Cee"]);
});
t("a ticked teacher's co-teacher has no row", () => {
  assert.deepStrictEqual(rows({ teachers: ["Tan Ah"] }), ["Tan Ah"]);
});
t("a view whose only ticked teacher has left gives no rows, not the whole department", () => {
  assert.deepStrictEqual(rows({ teachers: ["Gone Person"] }), []);
  assert.deepStrictEqual(rows({ teachers: ["Gone Person"], rows: "class" }), []);
});
t("a department with no lessons", () => {
  assert.deepStrictEqual(MyViews.deptTeachers(T, "PE"), ["Menon Fay"]);
  assert.deepStrictEqual(rows({ dept: "PE" }), []);
  assert.deepStrictEqual(rows({ dept: "PE", added: ["Koh Eng"] }), ["Koh Eng"]);
});
t("a school with no departments", () => {
  const T2 = Object.assign({}, T, { deptOf: () => "", teachers: T.teachers.map(x => teacher(x.name, x.short, "")) });
  assert.deepStrictEqual(MyViews.depts(T2), []);
  assert.strictEqual(MyViews.blank(T2, [], 1).dept, "");
  assert.deepStrictEqual(MyViews.rowsOf(T2, view({ dept: "" })), ["Koh Eng", "Lim Bee", "Nair Dee", "Ong Cee", "Tan Ah"]);
});

t("weeksOf: both weeks, or the one chosen; a word the timetable lacks gives every week", () => {
  assert.deepStrictEqual(MyViews.weeksOf(T, view({})), [0, 1]);
  assert.deepStrictEqual(MyViews.weeksOf(T, view({ week: "Odd" })), [0]);
  assert.deepStrictEqual(MyViews.weeksOf(T, view({ week: "Even" })), [1]);
  assert.deepStrictEqual(MyViews.weeksOf(T, view({ week: "Third" })), [0, 1]);
});
t("a one-week school has one week, whatever the view says", () => {
  const T2 = Object.assign({}, T, { days: ["Mon", "Tue"] });
  assert.deepStrictEqual(MyViews.weeksOf(T2, view({})), [0]);
  assert.deepStrictEqual(MyViews.weeksOf(T2, view({ week: "Odd" })), [0]);
});
t("the week does not change the rows or the blocks", () => {
  assert.deepStrictEqual(rows({ week: "Odd", dept: "SC" }), ["Koh Eng", "Ong Cee"]);   // Koh teaches in the Even week only
  assert.deepStrictEqual(blocks({ week: "Odd" }, "Tan Ah"), blocks({}, "Tan Ah"));
});

t("a teacher's blocks: grey lessons, then teacher-only periods, then colour on top", () => {
  assert.deepStrictEqual(look(blocks({}, "Tan Ah")), [
    [8, false, "3I", "CCE"],
    [null, false, "Staff meeting", "Hall"],
    [null, false, "Zone class", ""],
    [1, true, "3I", "Ma"],
    [2, true, "3C", "Ma"],
    [3, true, "3I +2", "Ma"],
  ]);
  const one = blocks({}, "Tan Ah")[3];
  assert.deepStrictEqual(one, { d: 0, p: 0, n: 2, id: 1, on: true, main: "3I", sub: "Ma", rows: [L1] });
});
t("a teacher-only period keeps its own day, periods and minutes", () => {
  const [meeting, zone] = blocks({}, "Tan Ah").filter(b => b.staff);
  assert.deepStrictEqual(meeting, { d: 0, p: 6, n: 2, id: null, on: false, main: "Staff meeting", sub: "Hall", rows: [], staff: true, a: 840, b: 900 });
  assert.deepStrictEqual(zone, { d: 2, p: null, n: 0, id: null, on: false, main: "Zone class", sub: "", rows: [], staff: true, a: undefined, b: undefined });
});
t("a class's blocks: the teacher's short name, a co-teacher, or how many groups; no teacher-only periods", () => {
  assert.deepStrictEqual(look(blocks({ rows: "class" }, "3I")), [
    [8, false, "Tan", "CCE"],
    [1, true, "Tan", "Ma"],
    [3, true, "2 groups", "Ma + AM"],
  ]);
  assert.deepStrictEqual(look(blocks({ rows: "class" }, "3C"))[0], [2, true, "Tan +1", "Ma"]);
  assert.deepStrictEqual(blocks({ rows: "class" }, "3I")[2].rows, [B1, B2]);
});
t("a band block is written from the fitting rows when it is on, from all of them when grey", () => {
  const on = blocks({ rows: "class", teachers: ["Ong Cee"] }, "3I").find(b => b.id === 3);
  assert.deepStrictEqual([on.on, on.main, on.sub, on.rows.length], [true, "Ong", "AM", 2]);
  const grey = blocks({ rows: "class", dept: "EL" }, "3I").find(b => b.id === 3);
  assert.deepStrictEqual([grey.on, grey.main, grey.sub], [false, "2 groups", "Ma + AM"]);
});
t("one group taught by two rows is one group; three subjects are the first and how many more", () => {
  const xs = [["Maths", "G", "Tan Ah"], ["Add Maths", "G", "Lim Bee"], ["English", "G", "Nair Dee"]]
    .map(([s, g, who]) => lesson(9, 0, 0, "Sec 3", ["3I"], s, g, [who]));
  const T2 = Object.assign({}, T, { lessons: xs });
  assert.deepStrictEqual(look(MyViews.blocksOf(T2, view({ dept: "", rows: "class" }), "3I")), [[9, true, "Tan +2", "Ma +2"]]);
  const T3 = Object.assign({}, T, { lessons: xs.map((x, i) => Object.assign({}, x, { group: "G" + i })) });
  assert.strictEqual(MyViews.blocksOf(T3, view({ dept: "", rows: "class" }), "3I")[0].main, "3 groups");
});

t("missing: what is no longer on the timetable", () => {
  const v = view({ dept: "PE", teachers: ["Tan Ah", "Gone Person"], added: ["Also Gone", "Koh Eng"], levels: ["Sec 1", "Sec 3"], classes: ["3I", "1A"] });
  assert.deepStrictEqual(MyViews.missing(T, v), { teachers: ["Gone Person"], added: ["Also Gone"], levels: ["Sec 1"], classes: ["1A"], dept: true });
  assert.deepStrictEqual(MyViews.missing(T, view({})), { teachers: [], added: [], levels: [], classes: [], dept: false });
  assert.strictEqual(MyViews.missing(T, view({ dept: "" })).dept, false);
});
t("blank: the head's own first department that is on the timetable, else the first one", () => {
  assert.deepStrictEqual(MyViews.blank(T, ["PE", "SC", "MA"], 2), { name: "View 2", dept: "SC", rows: "teacher", week: "", teachers: [], added: [], levels: [], classes: [] });
  assert.strictEqual(MyViews.blank(T, [], 1).dept, "EL");
  assert.strictEqual(MyViews.blank(T, ["PE"], 1).dept, "EL");
});
t("a lesson taught by teachers of two departments is one lesson for both", () => {
  const both = lesson(10, 0, 8, "Sec 3", ["3I"], "Maths", "Entire Class", ["Tan Ah", "Nair Dee"]);
  const T2 = Object.assign({}, T, { lessons: T.lessons.concat(both) });
  assert.deepStrictEqual(MyViews.rowsOf(T2, view({})), ["Nair Dee", "Lim Bee", "Tan Ah", "Ong Cee"]);
  assert.deepStrictEqual(look(MyViews.blocksOf(T2, view({}), "Nair Dee")), [[6, false, "4B", "EL"], [10, true, "3I", "Ma"]]);
  assert.deepStrictEqual(look(MyViews.blocksOf(T2, view({ dept: "EL" }), "Nair Dee")), [[10, false, "3I", "Ma"], [6, true, "4B", "EL"]]);
});
t("a teacher and a class on a lesson but not in the lists get no row and break nothing", () => {
  const T2 = Object.assign({}, T, { lessons: T.lessons.concat(lesson(11, 0, 8, "Sec 3", ["9Z", "3I"], "Maths", "Entire Class", ["Relief One", "Tan Ah"])) });
  assert.deepStrictEqual(MyViews.rowsOf(T2, view({})), rows({}));
  assert.deepStrictEqual(MyViews.rowsOf(T2, view({ rows: "class" })), rows({ rows: "class" }));
  assert.strictEqual(MyViews.blocksOf(T2, view({}), "Tan Ah").find(b => b.id === 11).main, "3I +1");
  assert.strictEqual(MyViews.blocksOf(T2, view({ rows: "class" }), "3I").find(b => b.id === 11).main, "Relief One +1");
});
t("sortTicks: a changed department puts every ticked name where it belongs, one who has left with the added, and leaves the old view alone", () => {
  const old = freeze(view({ teachers: ["Tan Ah", "Ong Cee", "Gone Person"], added: ["Koh Eng", "Left Too"], levels: ["Sec 3"] }));
  assert.deepStrictEqual(MyViews.sortTicks(T, old, "SC"), view({ dept: "SC", teachers: ["Ong Cee", "Koh Eng"], added: ["Tan Ah", "Gone Person", "Left Too"], levels: ["Sec 3"] }));
  assert.deepStrictEqual(MyViews.sortTicks(T, old, ""), view({ dept: "", teachers: ["Tan Ah", "Ong Cee", "Koh Eng"], added: ["Gone Person", "Left Too"], levels: ["Sec 3"] }));
  const twice = MyViews.sortTicks(T, view({ teachers: ["Tan Ah"], added: ["Tan Ah"] }), "MA");
  assert.deepStrictEqual([twice.teachers, twice.added], [["Tan Ah"], []]);
  const copy = MyViews.sortTicks(T, old, "MA");
  assert.ok(copy !== old && copy.levels !== old.levels && copy.classes !== old.classes);
});
t("sheets: 18 rows are 17 and 1", () => {
  const all = Array.from({ length: 18 }, (_, i) => "row " + i);
  assert.deepStrictEqual(MyViews.sheets(all, 17), [all.slice(0, 17), ["row 17"]]);
  assert.deepStrictEqual(MyViews.sheets(all.slice(0, 17), 17), [all.slice(0, 17)]);
  assert.deepStrictEqual(MyViews.sheets([], 17), []);
});

/* ---- The tab, on the published page itself: its own HTML and script in the small stand-in for a browser. The day starts
   at 7.30 in periods of 20 minutes, with lunch in periods 8 and 9. Ann (MA) has a lesson of her own department, an English
   one and a meeting; Odd's name would be HTML if it were not escaped. */
const PAGE = fs.readFileSync(path.join(__dirname, "..", "ttgen", "timetable_page.html"), "utf8");
const SCRIPT = PAGE.split("<script>").pop().split("</script>")[0];
const HTML = PAGE.replace(/<script>[\s\S]*?<\/script>/g, "").replace(/<svg[\s\S]*?<\/svg>/g, "");
const API = "/api/timetable/views", UNSAVED = "Your change is not saved. Sign in again or try once more.";
const ANN = "Ann Lee", BOB = "Bob Tan", CAT = "Cat Ng", ODD = 'A <b>"B" & C';
function school() {
  const clock = m => `${((Math.floor(m / 60) + 11) % 12) + 1}.${String(m % 60).padStart(2, "0")}`, E = "Entire Class";
  const days = ["Odd", "Even"].flatMap(w => ["Mon", "Tue", "Wed", "Thu", "Fri"].map(d => `${w} ${d}`)), row = "LLLLLLLLUU" + "L".repeat(16);
  return {
    school: { name: "Sample School", timetable: "2027", weeks: 2, period_minutes: 20, start_time: "07:30" }, generated: "1 Oct 2026", days, NP: 26,
    times: Array.from({ length: 26 }, (_, p) => [clock(450 + 20 * p), clock(470 + 20 * p)]),
    grid: { "Sec 3": days.map(() => row), "Sec 4": days.map(() => row) }, cgrid: {}, levels: ["Sec 3", "Sec 4"], palette: [["DDEEFF", "3366AA"], ["FFEEDD", "AA6633"]],
    classes: [["3A", "Sec 3", "", "", []], ["3B", "Sec 3", "", "", []], ["3C", "Sec 3", "", "", []], ["4A", "Sec 4", "", "", []]],
    teachers: [[ANN, "Ann", "MA", ""], [BOB, "Bob", "MA", ""], [CAT, "Cat", "SC", ""], [ODD, "Odd", "EL", ""]], rooms: [], students: [], parents_name: "",
    subjects: { Mathematics: ["Ma", 0, "MA"], English: ["EL", 1, "EL"], Science: ["Sci", 1, "SC"] }, checks: { ok: true, problems: [], after: [], notes: [] },
    lessons: [[1, 0, 1, 2, "Sec 3", "", ["3A"], "Mathematics", E, [ANN], "R1", 0], [2, 0, 6, 2, "Sec 3", "", ["3A", "3B", "3C"], "Mathematics", "M1", [BOB], "R2", 0],
              [3, 5, 6, 1, "Sec 3", "", ["3B"], "English", E, [ANN], "R1", 0], [4, 0, 12, 2, "Sec 4", "", ["4A"], "Science", E, [CAT], "Lab", 0],
              [5, 6, 0, 3, "Sec 4", "", ["4A"], "English", E, [ODD], "R4", 0], [6, 8, 0, 6, "Sec 4", "", ["4A"], "Mathematics", E, [BOB], "R4", 0]],
    staff: [[ANN, 0, 10, 3, "Dept meeting", "Hall", "11.00", "11.45", false, false, 660, 705], [ANN, 1, null, 0, "Late duty", "", "5.00", "6.00", false, true, null, null]], staff_lines: {}
  };
}
const saved = over => view(Object.assign({ name: "All Maths" }, over));
const CHANGED = "Your views were changed somewhere else, so they were read again. Your last change is not saved.";
/* the page of a head whose record holds these views. p.put: what a PUT is answered with; p.puts(): the views each PUT sent.
   p.keep: the stored views of each person, p.me the one signed in; p.get and p.put answer from them as the server does: a
   save only with the stamp of the list as it is now, and each view's keys sorted by name */
async function head({ views = [], depts = ["MA"], tweak, get, hash = "#views" } = {}) {
  const p = dom.open("", { text: HTML, hash, more: {
    matchMedia: () => ({ matches: false }), CSS: { escape: s => s }, navigator: {}, URL, Blob: function () {}, getComputedStyle: () => ({ position: "sticky" }) },
    server: c => c.url === API ? (c.method === "PUT" ? p.put(c) : p.get(c)) : { status: 404, data: { error: "x" } } });
  p.me = "A"; p.keep = { A: views, B: [] };
  const answer = more => ({ status: 200, data: Object.assign({ views: p.keep[p.me].map(v => Object.fromEntries(Object.entries(v).sort())), stamp: `${p.me}-${JSON.stringify(p.keep[p.me])}` }, more) });
  p.read = () => answer({ depts });
  p.save = c => { if (c.body.stamp !== answer().data.stamp) return { status: 409, data: { error: "Your views were changed somewhere else." } }; p.keep[p.me] = c.body.views; return answer(); };
  p.get = get || p.read; p.put = p.save;
  p.puts = () => p.calls.filter(c => c.method === "PUT").map(c => c.body.views);
  const d = Object.assign(school(), { app: { mode: "teacher", tabs: ["classes", "teachers", "lessons", "free"], views: true, dates: false, exams: false } });
  if (tweak) tweak(d);
  p.run("myviews.js"); p.eval(`const DATA = ${JSON.stringify(d)}, NAMES = null;`); p.eval(SCRIPT);
  await p.settle();
  p.names = () => p.all(".mv-rows .mv-nm").map(e => p.text(e));
  p.blocks = () => p.all(".mv-x").map(e => (e.classes().includes("pale") ? "grey " : "") + p.text(e));
  p.tabs = () => p.all(".mv-tabs button").map(e => p.text(e));
  p.pass = p.tick;   // time passes, in milliseconds
  p.tick = async (label, on) => { const l = p.all(".mv-pop label").find(e => p.text(e) === label); assert(l, label); return p.change(l.querySelector("input"), on); };
  return p;
}
const last = xs => xs[xs.length - 1];
const TAB = [
  ["the grid: a Time and a Period row for each week, colour and grey, and the start times", async () => {
    const p = await head({ views: [saved()] });
    assert.deepStrictEqual([p.all(".mv-time").length, p.all(".mv-per").length], [2, 2]);
    assert.deepStrictEqual(p.names(), [ANN, BOB, ANN, BOB]);
    assert.deepStrictEqual(p.blocks(), ["grey Dept meeting", "3A Ma 7.50", "3A +2 Ma 9.30", "grey 3B", "4A Ma 7.30"]);
    assert.strictEqual(p.text(".mv-count"), "2 teachers · 3 lessons over the two weeks. Grey: a lesson outside your choices.");
    assert.deepStrictEqual(p.$(".mv-time .mv-d").querySelectorAll("i").map(e => p.text(e)), ["8", "9", "10", "11"]);
    assert.deepStrictEqual(p.$(".mv-per .mv-d").querySelectorAll("i").map(e => p.text(e)).slice(0, 3), ["0", "1", "2"]);
    assert.ok(!p.text("#view").includes("Late duty"), "a teacher-only period outside the day's periods is not drawn");
    assert.ok(p.$(".mv-x").getAttribute("title").startsWith("Dept meeting\n11.00–11.45"));
    assert.ok(p.all(".mv-x")[2].getAttribute("title").includes("3A, 3B, 3C") && p.all(".mv-x")[2].getAttribute("title").includes(BOB));
    assert.strictEqual(p.puts().length, 0, "looking saves nothing");
  }],
  ["words that do not fit: a single period is written upwards and keeps its +1, a long name is not dropped, a wide block says it all", async () => {
    const one = (id, d, p, n, who, group) => [id, d, p, n, "Sec 4", "", ["4A"], "Mathematics", group || "Entire Class", who, "R9", 0];
    const p = await head({ views: [saved({ rows: "class", classes: ["4A"] })], tweak: d => { d.teachers[1][1] = "Bobbington"; d.lessons = [one(1, 0, 0, 1, [BOB, ANN]), one(2, 1, 0, 2, [BOB]), one(3, 2, 0, 6, [BOB, ANN]), one(4, 3, 0, 2, [BOB], "G1"), one(4, 3, 0, 2, [ANN], "G2")]; } });
    assert.deepStrictEqual(p.blocks(), ["Bobbi +1", "Bobbington Ma 7.30", "Bobbington +1 Ma 7.30", "2 groups Ma 7.30"]);
    assert.deepStrictEqual(p.all(".mv-x").map(e => !!e.querySelector(".up")), [true, false, false, false]);
  }],
  ["a long word of a teacher-only period written upwards is written smaller, not cut; a short one is not", async () => {
    const p = await head({ views: [saved()], tweak: d => { d.staff[0].splice(3, 2, 2, "Department meeting"); d.staff.push([BOB, 0, 10, 1, "Zone class", "", "11.00", "11.20", false, false, 660, 680]); d.staff[0][11] = 700; } });
    const up = p.all(".mv-x").filter(e => e.classes().includes("staff")).map(e => e.querySelector(".up"));
    assert.deepStrictEqual(up.map(e => [p.text(e), e.getAttribute("style")]), [["Department meeting", "font-size:8px"], ["Zone class", null]]);
  }],
  ["each weekday ends at its last block in either week, whatever rows are drawn", async () => {
    const p = await head({ views: [saved()] });
    const ends = i => p.all(".mv-per")[i].querySelectorAll(".mv-d").map(d => d.querySelectorAll("i").length);
    assert.deepStrictEqual(ends(0), ends(1));
    assert.deepStrictEqual([ends(0)[0], ends(0)[3]], [13, 6], "Mon ends with the Odd week's meeting, Thu with the Even week's lesson");
    const cols = h => /--mv-c:([^;"]+)/.exec(h)[1];
    const draw = rows => p.eval(`MyViews.gridHTML(viewsPage().T, ${JSON.stringify(saved())}, viewsPage(), 1400, ${JSON.stringify(rows)})`);
    assert.strictEqual(cols(draw([BOB])), cols(draw([ANN, BOB])));
    assert.ok(!draw([BOB]).includes(ANN) && draw([]) === "");
  }],
  ["coloured blocks that overlap share the height; a grey one does not", async () => {
    const p = await head({ views: [saved()], tweak: d => { d.lessons.push([7, 0, 6, 2, "Sec 4", "", ["4A"], "Mathematics", "Entire Class", [BOB], "R9", 0], [8, 0, 6, 2, "Sec 4", "", ["4A"], "English", "Entire Class", [BOB], "R9", 0]); } });
    const bob = p.all(".mv-x").filter(e => e.getAttribute("title").includes(BOB) && e.getAttribute("title").includes("Odd Mon 9.30"));
    assert.deepStrictEqual(bob.map(e => [e.classes().includes("pale"), /height:/.test(e.getAttribute("style"))]), [[true, false], [false, true], [false, true]]);
  }],
  ["a click on a coloured or a grey lesson opens the lesson box, with its periods", async () => {
    const p = await head({ views: [saved()] });
    await p.click(p.all(".mv-x")[2]);
    assert.ok(p.$("#dlg").open && p.text("#dlgT").endsWith("Odd Mon 9.30–10.10 · periods 6 to 7"), p.text("#dlgT"));
    await p.click(p.all(".mv-x")[3]);
    assert.ok(p.text("#dlgT").endsWith("Even Mon 9.30–9.50 · period 6"), p.text("#dlgT"));
    p.$("#dlg").close(); await p.click(p.all(".mv-x")[0]);
    assert.ok(!p.$("#dlg").open, "a teacher-only period has no lesson box");
    p.eval("lessonDialog(1)"); assert.ok(p.text("#dlgT").endsWith("7.50–8.30"), "the other tabs' box is as it was");
  }],
  ["the Teachers list: the view's own department first, a name to find, a tick that redraws only the grid and the button", async () => {
    const p = await head({ views: [saved()] });
    const words = () => p.text('[data-mv="pop"][data-n="teachers"]');
    assert.strictEqual(words(), "All of MA ▾");
    await p.click('[data-mv="pop"][data-n="teachers"]');
    assert.deepStrictEqual(p.all(".mv-pop h4").map(e => p.text(e)), ["MA", "EL (tick to add)", "SC (tick to add)"]);
    assert.deepStrictEqual(p.all(".mv-pop label").map(e => p.text(e)), [ANN, BOB, ODD, CAT], "a name is shown as text");
    const list = p.$(".mv-pop");
    await p.tick(ODD, true);
    assert.strictEqual(p.$(".mv-pop"), list, "the open list is not drawn again");
    assert.deepStrictEqual([words(), p.names().slice(0, 3), last(p.puts())[0].added], ["All of MA + 1 added ▾", [ODD, ANN, BOB], [ODD]]);
    await p.tick(BOB, true);
    assert.deepStrictEqual([words(), p.names().slice(0, 2), last(p.puts())[0].teachers], ["1 chosen + 1 added ▾", [ODD, BOB], [BOB]]);
    await p.tick(ODD, false); await p.tick(BOB, false);
    assert.deepStrictEqual([words(), last(p.puts())[0].teachers, last(p.puts())[0].added], ["All of MA ▾", [], []]);
    await p.type(".mv-find", "ANN"); assert.deepStrictEqual(p.all(".mv-pop label").filter(e => !e.hidden).map(e => p.text(e)), [ANN]);
    assert.deepStrictEqual(p.all(".mv-pop section").map(e => e.hidden), [false, true, true]);
    await p.type(".mv-find", "zz"); assert.strictEqual(p.$(".mv-none").hidden, false);
  }],
  ["the lists close on Escape, on a click outside and when another opens", async () => {
    const p = await head({ views: [saved()] }), open = () => p.all('[data-mv="pop"]').filter(b => b.getAttribute("aria-expanded") === "true").map(b => b.dataset.n);
    await p.click('[data-mv="pop"][data-n="teachers"]'); assert.deepStrictEqual(open(), ["teachers"]);
    await p.click('[data-mv="pop"][data-n="levels"]'); assert.deepStrictEqual([open(), p.all(".mv-pop").length], [["levels"], 1]);
    await p.key(p.$(".mv-pop input"), "Escape"); assert.deepStrictEqual([open(), p.all(".mv-pop").length, p.focus().dataset.n], [[], 0, "levels"]);
    await p.click('[data-mv="pop"][data-n="classes"]'); await p.click(p.$("#school")); assert.deepStrictEqual([open(), p.all(".mv-pop").length], [[], 0]);
    await p.click('[data-mv="pop"][data-n="classes"]'); await p.click('[data-mv="pop"][data-n="classes"]'); assert.strictEqual(p.all(".mv-pop").length, 0);
  }],
  ["a new department closes an open Teachers list, whose ticks were the old department's", async () => {
    const p = await head({ views: [saved()] }), open = '[data-mv="pop"][data-n="teachers"]';
    await p.click(open); await p.change(".mv-dept", "SC");
    assert.deepStrictEqual([p.all(".mv-pop").length, p.$(open).getAttribute("aria-expanded")], [0, "false"]);
    await p.click(open);
    assert.deepStrictEqual(p.all(".mv-pop h4").map(e => p.text(e)), ["SC", "EL (tick to add)", "MA (tick to add)"]);
    await p.tick(ANN, true);
    assert.deepStrictEqual([last(p.puts())[0].dept, last(p.puts())[0].teachers, last(p.puts())[0].added], ["SC", [], [ANN]]);
  }],
  ["levels and classes: the classes offered are the chosen levels', and one of another level is unticked", async () => {
    const p = await head({ views: [saved({ rows: "class", classes: ["3B", "4A"] })] });
    assert.deepStrictEqual([p.names(), p.text('[data-mv="pop"][data-n="classes"]')], [["3B", "4A", "3B", "4A"], "3B, 4A ▾"]);
    await p.click('[data-mv="pop"][data-n="levels"]'); await p.tick("Sec 3", true);
    assert.deepStrictEqual([last(p.puts())[0].levels, last(p.puts())[0].classes, p.names()], [["Sec 3"], ["3B"], ["3B", "3B"]]);
    await p.click('[data-mv="pop"][data-n="classes"]');
    assert.deepStrictEqual(p.all(".mv-pop label").map(e => p.text(e)), ["3A", "3B", "3C"]);
    for (const c of ["3A", "3C"]) await p.tick(c, true);
    assert.strictEqual(p.text('[data-mv="pop"][data-n="classes"]'), "3 chosen ▾");
  }],
  ["names that have left are listed, can be unticked, and do not turn into the whole department", async () => {
    const p = await head({ views: [saved({ teachers: ["Gone <i>One</i>"], levels: ["Sec 9"], classes: ["9Z"] })] });
    assert.strictEqual(p.text(".mv-grid"), "No lesson fits these choices.");
    for (const [k, gone] of [["teachers", "Gone <i>One</i>"], ["levels", "Sec 9"], ["classes", "9Z"]]) {
      await p.click(`[data-mv="pop"][data-n="${k}"]`);
      assert.strictEqual(p.text(last(p.all(".mv-pop h4"))), "Not on this timetable");
      await p.tick(gone, false); assert.deepStrictEqual(last(p.puts())[0][k], []);
    }
    assert.deepStrictEqual(p.names().slice(0, 2), [ANN, BOB]);
  }],
  ["department, rows and week", async () => {
    const p = await head({ views: [saved({ added: [CAT] })] });
    assert.deepStrictEqual(p.all(".mv-dept option").map(o => p.text(o)), ["Whole school", "EL", "MA", "SC"]);
    await p.change(".mv-dept", "SC");
    assert.deepStrictEqual([last(p.puts())[0].dept, last(p.puts())[0].teachers, last(p.puts())[0].added, p.names()], ["SC", [CAT], [], [CAT, CAT]]);
    await p.change(".mv-dept", ""); await p.click('[data-mv="rows"][data-n="class"]');
    assert.deepStrictEqual([p.names().slice(0, 1), last(p.puts())[0].rows], [["4A"], "class"]);
    await p.click('[data-mv="week"][data-n="Even"]');
    assert.deepStrictEqual([p.all(".mv-per").length, last(p.puts())[0].week, p.find('[data-mv="week"][data-n="Even"]').getAttribute("aria-pressed")], [1, "Even", "true"]);
    await p.click('[data-mv="week"][data-n=""]'); assert.deepStrictEqual([p.all(".mv-per").length, last(p.puts())[0].week], [2, ""]);
  }],
  ["a department that has left stays in the box; an unknown week is Both; one week has no Week; no departments have no Department", async () => {
    const p = await head({ views: [saved({ dept: "PE", week: "Third" })] });
    assert.ok(p.all(".mv-dept option").map(o => p.text(o)).includes("PE (not on this timetable)") && p.text(".mv-grid") === "No lesson fits these choices.");
    assert.strictEqual(p.find('[data-mv="week"][data-n=""]').getAttribute("aria-pressed"), "true");
    const one = await head({ views: [saved()], tweak: d => { d.days = d.days.slice(0, 5).map(x => x.split(" ")[1]); d.school.weeks = 1; d.lessons = d.lessons.filter(x => x[1] < 5); Object.keys(d.grid).forEach(k => { d.grid[k].length = 5; }); } });
    assert.deepStrictEqual([one.all('[data-mv="week"]').length, one.all(".mv-per").length, one.text(".mv-count").includes("2 lessons over the week.")], [0, 1, true]);
    const bare = await head({ views: [saved({ dept: "" })], tweak: d => { Object.values(d.subjects).forEach(s => { s[2] = ""; }); d.teachers.forEach(x => { x[2] = ""; }); } });
    assert.deepStrictEqual([bare.all(".mv-dept").length, bare.text('[data-mv="pop"][data-n="teachers"]')], [0, "Everyone ▾"]);
  }],
  ["no views yet, a new one, four at most, and the lowest free number", async () => {
    const p = await head({ depts: ["SC"] });
    assert.ok(p.text("#view").includes("Choose the teachers, classes or levels you want to see on one page.") && !p.$(".mv-grid"));
    await p.click("button", "+ New view");
    assert.deepStrictEqual(p.puts(), [[Object.assign(saved(), { name: "View 1", dept: "SC" })]]);
    for (let i = 0; i < 3; i++) await p.click("button", "+ New view");
    assert.deepStrictEqual(p.tabs(), ["View 1", "View 2", "View 3", "View 4"]);
    await p.click(p.all('[data-mv="view"]')[1]); await p.click("button", "Delete view"); await p.click("button", "Keep");
    assert.strictEqual(p.tabs().length, 4);
    await p.click("button", "Delete view"); await p.click("button", "Delete");
    assert.deepStrictEqual([p.tabs(), last(p.puts()).length], [["View 1", "View 3", "View 4", "+ New view"], 3]);
    await p.click("button", "+ New view"); assert.strictEqual(p.tabs()[3], "View 2");
    for (let i = 0; i < 4; i++) { await p.click("button", "Delete view"); await p.click("button", "Delete"); }
    assert.ok(p.text("#view").includes("Choose the teachers") && last(p.puts()).length === 0);
  }],
  ["the name is saved when the box is left; an emptied one goes back", async () => {
    const p = await head({ views: [saved()] }), box = p.$(".mv-name");
    assert.strictEqual(box.getAttribute("maxlength"), "30");
    await p.type(".mv-name", "Upper <b>sec</b>"); assert.strictEqual(p.puts().length, 0);
    await p.change(".mv-name", " Upper <b>sec</b> ");
    assert.deepStrictEqual([last(p.puts())[0].name, p.tabs()[0], box.value], ["Upper <b>sec</b>", "Upper <b>sec</b>", "Upper <b>sec</b>"]);
    await p.change(".mv-name", "  "); assert.deepStrictEqual([box.value, p.puts().length], ["Upper <b>sec</b>", 1]);
  }],
  ["one save at a time: the changes made meanwhile wait, and the newest state goes", async () => {
    const p = await head({ views: [saved()] }), first = dom.later();
    p.put = () => first.answer;
    for (const b of ['[data-mv="rows"][data-n="class"]', '[data-mv="week"][data-n="Odd"]', '[data-mv="week"][data-n="Even"]']) await p.click(b);
    assert.deepStrictEqual(p.puts().map(v => [v[0].rows, v[0].week]), [["class", ""]]);
    p.put = p.save;
    const one = p.save(p.calls.find(c => c.method === "PUT")); first.give(one.status, one.data); await p.settle();
    assert.deepStrictEqual(p.puts().map(v => [v[0].rows, v[0].week]), [["class", ""], ["class", "Even"]]);
    assert.deepStrictEqual([last(p.calls).body.stamp, p.keep.A[0].week, p.text(".mv-say")], [one.data.stamp, "Even", ""], "the waiting save goes with the stamp of the answer before it");
    assert.strictEqual(p.find('[data-mv="week"][data-n="Even"]').getAttribute("aria-pressed"), "true", "an old answer does not undo the screen");
  }],
  ["a save that fails keeps the choices, says so, and goes again with the next change; a refusal shows its own sentence", async () => {
    for (const bad of [{ status: 401, data: { error: "Please sign in again." } }, new Error("no network"), { status: 503, data: { error: "x" } }, { status: 200, data: "a sign-in page" }]) {
      const p = await head({ views: [saved()] });
      p.put = () => bad;
      await p.click('[data-mv="rows"][data-n="class"]');
      assert.deepStrictEqual([p.text(".mv-say"), p.names()[0], p.puts().length], [UNSAVED, "3A", 1]);
      p.eval('show("free", null)'); p.eval('show("views", null)'); assert.deepStrictEqual([p.text(".mv-say"), p.names()[0]], [UNSAVED, "3A"], "and on coming back to the tab");
      p.put = p.save;
      await p.click('[data-mv="week"][data-n="Odd"]');
      assert.deepStrictEqual([p.text(".mv-say"), last(p.puts())[0].rows, last(p.puts())[0].week], ["", "class", "Odd"]);
      p.put = () => ({ status: 400, data: { error: "Give the view <a> name." } });
      await p.click('[data-mv="week"][data-n=""]'); assert.strictEqual(p.text(".mv-say"), "Give the view <a> name.");
    }
  }],
  ["a save that gets no answer is given up after 25 seconds: the sentence is shown and the next change goes", async () => {
    const p = await head({ views: [saved()] });
    p.put = () => new Promise(() => {});
    await p.click('[data-mv="rows"][data-n="class"]');
    await p.pass(24900); assert.deepStrictEqual([p.text(".mv-say"), p.puts().length], ["", 1]);
    await p.pass(200); assert.deepStrictEqual([p.text(".mv-say"), p.names()[0], p.puts().length], [UNSAVED, "3A", 1]);
    p.put = p.save;
    await p.click('[data-mv="week"][data-n="Odd"]');
    assert.deepStrictEqual([p.text(".mv-say"), last(p.puts())[0].rows, last(p.puts())[0].week], ["", "class", "Odd"]);
    assert.deepStrictEqual(p.timers, [], "nothing is left to give up an answered save");
  }],
  ["views that are never answered are given up after 25 seconds too, and Try again reads them", async () => {
    const p = await head({ get: () => new Promise(() => {}) });
    await p.pass(24900); assert.ok(p.text("#view").includes("Loading your views…"));
    await p.pass(200); assert.ok(p.text("#view").includes("Your views could not be read. Sign in again or try once more."), p.text("#view"));
    p.get = () => ({ status: 200, data: { views: [saved()], depts: [] } }); await p.click("button", "Try again");
    assert.deepStrictEqual([p.tabs()[0], p.timers], ["All Maths", []]);
  }],
  ["both calls carry the sign-in and are never kept by the browser", async () => {
    const p = await head({ views: [saved()] }); await p.click('[data-mv="week"][data-n="Odd"]');
    assert.deepStrictEqual(p.calls.filter(c => c.url === API).map(c => [c.method, c.opts.credentials, c.opts.cache]), [["GET", "same-origin", "no-store"], ["PUT", "same-origin", "no-store"]]);
  }],
  ["views changed somewhere else: nothing more is sent, they are read again on the same view, and the sentence goes with the next save", async () => {
    const p = await head({ views: [saved(), saved({ name: "Two" })] }), first = dom.later(), held = dom.later();
    await p.click("button", "Two"); await p.click('[data-mv="pop"][data-n="teachers"]');
    p.keep.A = [saved({ name: "New" }), saved(), saved({ name: "Two", week: "Even" })];
    p.put = () => first.answer; await p.click('[data-mv="rows"][data-n="class"]'); await p.click('[data-mv="week"][data-n="Odd"]');
    const box = p.$(".mv-name"); p.put = p.save; p.get = () => held.answer; first.give(409, { error: "x" }); await p.settle();
    box.value = "Half typed"; p.$(".mv").on.change[0]({ target: box });   /* as a browser says of a box taken off the page while it is typed in */
    assert.ok(p.text("#view").endsWith("Loading your views…") && p.puts().length === 1, "the waiting change is dropped with the rest");
    await p.click(p.$("#school")); await p.key(p.$("#school"), "Escape");
    p.window.on.beforeprint.forEach(f => f({})); assert.ok(!p.$(".mv-print"));
    held.give(200, p.read().data); await p.settle();
    assert.deepStrictEqual([p.tabs().slice(0, 3), p.text('[data-mv="view"][aria-pressed="true"]'), p.text(".mv-say")], [["New", "All Maths", "Two"], "Two", CHANGED]);
    assert.deepStrictEqual([p.find('[data-mv="week"][data-n="Even"]').getAttribute("aria-pressed"), p.puts().length], ["true", 1]);
    await p.click('[data-mv="rows"][data-n="class"]');
    assert.deepStrictEqual([p.text(".mv-say"), p.puts().length, p.keep.A.map(v => v.rows + v.week)], ["", 2, ["teacher", "teacher", "classEven"]]);
    p.get = p.read; p.keep.A = [saved({ name: "Other" })]; await p.click('[data-mv="rows"][data-n="teacher"]');
    assert.deepStrictEqual([p.tabs()[0], p.text('[data-mv="view"][aria-pressed="true"]'), p.keep.A.length], ["Other", "Other", 1], "a view that has gone: the first one");
  }],
  ["views changed somewhere else that cannot be read again: Try again, and then the sentence", async () => {
    const p = await head({ views: [saved()] }); p.keep.A = []; p.get = () => new Error("no network");
    await p.click('[data-mv="rows"][data-n="class"]'); assert.deepStrictEqual(p.all("#view button").map(b => p.text(b)), ["Try again"]);
    p.get = p.read; await p.click("button", "Try again"); assert.deepStrictEqual([p.text(".mv-say"), p.puts().length], [CHANGED, 1]);
  }],
  ["someone else signed in by now: their views are read, and nothing of the first head's is sent for them", async () => {
    const p = await head({ views: [saved({ name: "A's" })] }); p.keep.B = [saved({ name: "B's" })]; p.me = "B";
    await p.click('[data-mv="rows"][data-n="class"]');
    assert.deepStrictEqual([p.tabs()[0], p.text(".mv-say"), p.puts().length, p.keep.B], ["B's", CHANGED, 1, [saved({ name: "B's" })]]);
  }],
  ["a save that was taken but never answered: the next one is refused once, and goes again when it was this page's own", async () => {
    for (const [who, stored, kept, mine] of [["A", null, "classOdd", true], ["A", [saved({ rows: "class", week: "Even" })], "classOdd", true], ["A", [saved({ week: "Even" })], "teacherEven", false], ["B", null, "class", false]]) {
      const p = await head({ views: [saved()] });
      p.put = c => { p.save(c); return new Error("the answer is lost"); };
      await p.click('[data-mv="rows"][data-n="class"]'); assert.strictEqual(p.text(".mv-say"), UNSAVED);
      p.put = () => new Error("lost on the way"); await p.click('[data-mv="week"][data-n="Even"]');
      p.put = p.save; if (stored) p.keep.A = stored; p.keep.B = p.keep.A; p.me = who;   /* B's list is the very list this page sent for A */
      const again = dom.later(); p.put = c => (p.puts().length > 3 ? again.answer.then(() => p.save(c)) : p.save(c));
      await p.click('[data-mv="week"][data-n="Odd"]');
      assert.strictEqual(p.text(".mv-say"), mine ? "" : CHANGED, "not said of a change that goes again"); again.give(); await p.settle();
      assert.deepStrictEqual(p.keep[who].map(v => v.rows + v.week), [kept], who);
      assert.deepStrictEqual([p.text(".mv-say"), p.puts().length, p.find(`[data-mv="week"][data-n="${kept.replace(/class|teacher/, "")}"]`).getAttribute("aria-pressed")], [mine ? "" : CHANGED, mine ? 4 : 3, "true"]);
    }
  }],
  ["a page the browser kept: what it held is cleared at once and read again, and a late answer from before changes nothing", async () => {
    const p = await head({ views: [saved({ name: "A's" }), saved({ name: "A's two" })] }), old = dom.later(), held = dom.later();
    await p.click("button", "A's two"); await p.click('[data-mv="pop"][data-n="teachers"]');
    p.put = () => old.answer; await p.click('[data-mv="rows"][data-n="class"]'); await p.click('[data-mv="week"][data-n="Odd"]');
    p.window.on.beforeprint.forEach(f => f({})); assert.ok(p.$(".mv-print"));
    p.keep.B = [saved({ name: "B's" })]; p.me = "B"; p.get = () => held.answer; p.put = p.save;
    await p.back(false); assert.strictEqual(p.tabs()[0], "A's", "a page loaded anew is left alone");
    await p.back(true);
    assert.ok(p.text("#view").endsWith("Loading your views…") && !p.$(".mv-print") && !p.document.body.textContent.includes("A's"));
    await p.click(p.$("#school")); await p.key(p.$("#school"), "Escape");
    old.give(200, { views: [saved({ name: "A's" })], stamp: "A-old" }); await p.settle();
    assert.ok(p.text("#view").endsWith("Loading your views…") && p.puts().length === 1, "the waiting save is dropped");
    held.give(200, p.read().data); await p.settle();
    assert.deepStrictEqual([p.tabs(), p.text(".mv-say")], [["B's", "+ New view"], ""]);
    await p.click('[data-mv="week"][data-n="Odd"]');
    assert.deepStrictEqual([p.puts().length, p.keep.B.map(v => v.name + v.week), p.keep.A.length], [2, ["B'sOdd"], 2], "a save out at the time does not hold back the next");
  }],
  ["a page kept while its views were being read, or while another tab was open, reads them again", async () => {
    const old = dom.later(), p = await head({ get: () => old.answer }); p.me = "B"; p.keep.B = [saved({ name: "B's" })]; p.get = p.read;
    await p.back(true); assert.strictEqual(p.tabs()[0], "B's");
    old.give(200, { views: [saved({ name: "A's" })], depts: [], stamp: "A-" }); await p.settle(); assert.strictEqual(p.tabs()[0], "B's", "the late answer");
    const gets = () => p.calls.filter(c => c.url === API).length, was = gets();
    await p.click('[data-tab="free"]'); p.me = "A"; p.keep.A = [saved({ name: "A's" })]; await p.back(true);
    assert.ok(p.text("#view").startsWith("Who's free") && gets() === was);
    await p.click('[data-tab="views"]'); assert.deepStrictEqual([gets(), p.tabs()[0]], [was + 1, "A's"]);
    const never = await head({ hash: "" }); await never.back(true); assert.ok(!never.calls.some(c => c.url === API));
  }],
  ["a page the browser kept while a save was out: its answer, or its refusal, that comes after the new views were read changes nothing", async () => {
    for (const status of [200, 409]) {
      const p = await head({ views: [saved({ name: "A's" })] }), old = dom.later(); p.put = () => old.answer; await p.click('[data-mv="rows"][data-n="class"]');
      p.keep.B = [saved({ name: "B's" })]; p.me = "B"; p.put = p.save; await p.back(true); const gets = p.calls.length;
      old.give(status, { views: [saved({ name: "A's" })], stamp: "A-old" }); await p.settle();
      assert.deepStrictEqual([p.tabs()[0], p.text(".mv-say"), p.calls.length], ["B's", "", gets], String(status));
      await p.click('[data-mv="week"][data-n="Odd"]'); assert.deepStrictEqual([p.text(".mv-say"), p.keep.B[0].week], ["", "Odd"]);
    }
  }],
  ["a list that was lost before a save that was kept is no longer taken for this page's own", async () => {
    const p = await head({ views: [saved()] }); p.put = () => new Error("lost on the way"); await p.click('[data-mv="rows"][data-n="class"]');
    p.put = p.save; await p.click('[data-mv="week"][data-n="Odd"]');
    p.keep.A = [saved({ rows: "class" })]; await p.click('[data-mv="week"][data-n="Even"]');
    assert.deepStrictEqual([p.text(".mv-say"), p.keep.A[0].week, p.puts().length], [CHANGED, "", 3]);
  }],
  ["the same head back on a kept page is on the same view", async () => {
    const p = await head({ views: [saved(), saved({ name: "Two" })] }); await p.click("button", "Two"); await p.back(true);
    assert.strictEqual(p.text('[data-mv="view"][aria-pressed="true"]'), "Two");
  }],
  ["views that cannot be read: a sentence and Try again, and nothing is ever saved over them", async () => {
    for (const bad of [{ status: 401, data: { error: "Please sign in again." } }, new Error("no network"), { status: 503, data: { error: "x" } }, { status: 200, data: { error: "x" } }]) {
      const p = await head({ get: () => bad });
      assert.ok(p.text("#view").includes("Your views could not be read. Sign in again or try once more."));
      assert.deepStrictEqual(p.all("#view button").map(b => p.text(b)), ["Try again"], "no control that could change a view");
      p.get = () => ({ status: 200, data: { views: [saved()], depts: [] } });
      await p.click("button", "Try again");
      assert.deepStrictEqual([p.tabs(), p.puts().length], [["All Maths", "+ New view"], 0]);
    }
  }],
  ["the views are read once, and only when the tab is opened; an answer that comes late does not draw over another tab", async () => {
    const held = dom.later(), p = await head({ hash: "", get: () => held.answer }), gets = () => p.calls.filter(c => c.url === API).length;
    assert.strictEqual(gets(), 0);
    await p.click('[data-tab="views"]'); assert.deepStrictEqual([gets(), p.location.hash], [1, "#views"]);
    await p.click('[data-tab="free"]'); held.give(200, { views: [saved()], depts: [] }); await p.settle();
    assert.ok(p.text("#view").startsWith("Who's free"));
    await p.click('[data-tab="views"]'); assert.deepStrictEqual([gets(), p.tabs()[0]], [1, "All Maths"]);
  }],
  ["a window made wider or narrower draws the grid again while the tab is open, and not after it is left", async () => {
    const p = await head({ views: [saved()] }), grid = p.$(".mv-grid");
    let wide = 900, drawn = 0;
    Object.defineProperty(grid, "clientWidth", { get: () => wide });
    const size = async w => { wide = w; p.drawn.length = 0; p.window.on.resize.forEach(f => f({ type: "resize" })); await p.pass(200); drawn = p.drawn.filter(e => e === grid).length; };
    await size(1000); assert.strictEqual(drawn, 1);
    await size(1000); assert.strictEqual(drawn, 0, "the same width");
    await p.click('[data-tab="free"]'); await size(0); assert.strictEqual(drawn, 0, "the grid is no longer on the page");
  }],
  ["the page's and the window's listeners are added once, however often the tab is shown", async () => {
    const p = await head({ hash: "", views: [saved()] });
    const count = () => [p.document, p.window].map(x => Object.fromEntries(Object.entries(x.on).map(([k, l]) => [k, l.length])));
    const before = count(); p.eval('show("views", null)'); await p.settle(); const once = count();
    assert.ok(once[0].keydown === before[0].keydown + 1 && once[1].resize === 1, "the first time does add them");
    for (let i = 0; i < 3; i++) { p.eval('show("free", null)'); p.eval('show("views", null)'); }
    assert.deepStrictEqual(count(), once);
  }],
  ["printing: a sheet for each week and 17 rows, the Odd ones first, each with its headings", async () => {
    const all = Array.from({ length: 18 }, (_, i) => `Staff ${String(i).padStart(2, "0")} <i>`), eighteen = d => {
      d.teachers = all.map(x => [x, x, "MA", ""]);
      d.lessons = all.map((x, i) => [i + 1, i % 10, 1, 2, "Sec 3", "", ["3A"], "Mathematics", "Entire Class", [x], "R1", 0]); d.staff = [];
    };
    const draw = async (over, tweak) => {
      const p = await head({ views: [saved(over)], tweak }), box = p.document.createElement("div");
      box.innerHTML = p.eval(`MyViews.printHTML(viewsPage().T, ${JSON.stringify(saved(over))}, viewsPage(), new Date(2026, 11, 23, 9))`);
      return box.querySelectorAll(".mv-sheet").map(e => ({ head: p.text(e.querySelector(".mv-ph")), count: p.text(e.querySelector(".mv-count")), week: p.text(e.querySelector(".mv-hd .mv-nm")), names: e.querySelectorAll(".mv-rows .mv-nm").map(x => p.text(x)),
        strips: [e.querySelectorAll(".mv-hd").length, e.querySelectorAll(".mv-time").length, e.querySelectorAll(".mv-per").length], cols: /--mv-c:([^;"]+)/.exec(e.innerHTML)[1],
        scale: +/scale\(([\d.]+)\)/.exec(e.innerHTML)[1] }));
    };
    const four = await draw({ name: "All <b>Maths</b>" }, eighteen);
    assert.deepStrictEqual(four.map(s => s.head), ["Odd", "Odd", "Even", "Even"].map(w => `All <b>Maths</b> ${w} week Printed 23 Dec 2026`));
    assert.deepStrictEqual(four.map(s => s.week), ["Odd week", "Odd week", "Even week", "Even week"]);
    assert.deepStrictEqual(four.map(s => s.names), [all.slice(0, 17), all.slice(17), all.slice(0, 17), all.slice(17)]);
    assert.ok(four.every(s => String(s.strips) === "1,1,1" && s.cols === four[0].cols && s.scale === four[0].scale), "the same columns and size on every sheet");
    assert.ok(four.every(s => s.count === "18 teachers · 18 lessons over the two weeks. Grey: a lesson outside your choices."), four[0].count);
    assert.deepStrictEqual((await draw({ week: "Odd" }, eighteen)).map(s => [s.week, s.names.length]), [["Odd week", 17], ["Odd week", 1]]);
    assert.strictEqual((await draw({}, d => { eighteen(d); d.teachers.pop(); d.lessons.pop(); })).length, 2, "17 rows are one sheet a week");
    assert.deepStrictEqual(await draw({ teachers: ["Gone"] }), [], "no row, no sheet");
    const one = await draw({}, d => { d.days = d.days.slice(0, 5).map(x => x.split(" ")[1]); d.school.weeks = 1; d.lessons = d.lessons.filter(x => x[1] < 5); Object.keys(d.grid).forEach(k => { d.grid[k].length = 5; }); });
    assert.deepStrictEqual(one.map(s => s.head), ["All Maths Printed 23 Dec 2026"], "a one-week school has no week's name");
  }],
  ["a sheet is the page's width whatever the days' length, and shorter when a row is taller", async () => {
    const size = async tweak => {
      const p = await head({ views: [saved()], tweak }), h = p.eval('MyViews.printHTML(viewsPage().T, ' + JSON.stringify(saved()) + ', viewsPage(), new Date())'), m = /width:(\d+)px;transform:scale\(([\d.]+)\)/.exec(h);
      return { wide: +m[1], scale: +m[2], paper: m[1] * m[2] };
    };
    const day = [0, 1, 2, 3, 4], long = await size(d => { day.forEach(i => d.lessons.push([20 + i, i, 24, 2, "Sec 3", "", ["3A"], "Mathematics", "Entire Class", [ANN], "R1", 0])); });
    const short = await size(), tall = await size(d => { for (let i = 0; i < 40; i++) d.lessons.push([20 + i, 0, 1, 2, "Sec 3", "", ["3A"], "Mathematics", "Entire Class", [ANN], "R1", 0]); });
    assert.deepStrictEqual([short.scale, short.wide], [1, 1062], "a view that fits is not made larger or smaller");
    assert.ok(long.wide >= 92 + 5 * 26 * 11.5 && long.scale < .7, "a period keeps its least width, and the whole is made smaller: " + JSON.stringify(long));
    for (const s of [long, tall]) assert.ok(s.paper > 1058 && s.paper <= 1062, JSON.stringify(s));
    assert.ok(tall.scale * (41 * 20 + 47) < 733, "41 lessons at once still fit the page's height: " + JSON.stringify(tall));
  }],
  ["Print or save as PDF: the button opens the print window once; the sheets are there from beforeprint to afterprint, for Ctrl+P too, on this tab alone", async () => {
    const p = await head({ views: [saved({ week: "Odd" })] }), fire = k => p.window.on[k].forEach(f => f({ type: k })), sheets = () => p.all(".mv-print .mv-sheet").length;
    let opened = 0; p.window.print = () => { opened++; fire("beforeprint"); assert.strictEqual(sheets(), 1); assert.ok(p.text(".mv-ph").endsWith("Printed 13 Oct 2026"), p.text(".mv-ph")); fire("afterprint"); };
    assert.ok(!p.$(".mv-print"));
    await p.click("button", "Print or save as PDF");
    assert.deepStrictEqual([opened, p.all(".mv-print").length, p.puts().length], [1, 0, 0]);
    fire("beforeprint"); fire("beforeprint"); assert.deepStrictEqual([sheets(), p.$(".mv-print").parent === p.document.body], [1, true]);
    fire("afterprint"); assert.ok(!p.$(".mv-print") && p.names().length === 2, "the tab itself is as it was");
    p.eval('show("classes", "3A")'); fire("beforeprint"); assert.ok(!p.$(".mv-print"), "another tab prints as it always did"); fire("afterprint");
  }],
  ["no row to draw: the button is off, and on again with a row; views not read or none kept fill nothing", async () => {
    const p = await head({ views: [saved({ teachers: ["Gone"] })] }), off = () => p.find("button", "Print or save as PDF").disabled, fire = (q, k) => q.window.on[k].forEach(f => f({ type: k }));
    assert.strictEqual(off(), true); fire(p, "beforeprint"); assert.ok(!p.$(".mv-print"));
    await p.click('[data-mv="pop"][data-n="teachers"]'); await p.tick("Gone", false); assert.strictEqual(off(), false);
    for (const q of [await head({ views: [] }), await head({ get: () => ({ status: 401, data: {} }) })]) { fire(q, "beforeprint"); assert.ok(!q.$(".mv-print") && !q.all("button").some(b => q.text(b).startsWith("Print or"))); fire(q, "afterprint"); }
  }],
];

(async () => {
  let now = "";
  process.on("exit", c => { if (now && !c) { console.error(`${now}: never ended`); process.exitCode = 1; } });
  for (const [name, f] of TAB) { now = name; try { await f(); } catch (e) { console.error(name + ":"); throw e; } n++; }
  now = "";
  console.log(n + " tests passed");
})().catch(e => { console.error(e); process.exit(1); });
