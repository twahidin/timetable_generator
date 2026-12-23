const assert = require("assert");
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
t("sortTicks: a changed department puts every ticked name where it belongs, and leaves the old view alone", () => {
  const old = freeze(view({ teachers: ["Tan Ah", "Ong Cee", "Gone Person"], added: ["Koh Eng", "Left Too"], levels: ["Sec 3"] }));
  assert.deepStrictEqual(MyViews.sortTicks(T, old, "SC"), view({ dept: "SC", teachers: ["Ong Cee", "Gone Person", "Koh Eng"], added: ["Tan Ah", "Left Too"], levels: ["Sec 3"] }));
  assert.deepStrictEqual(MyViews.sortTicks(T, old, ""), view({ dept: "", teachers: ["Tan Ah", "Ong Cee", "Gone Person", "Koh Eng"], added: ["Left Too"], levels: ["Sec 3"] }));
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

console.log(n + " tests passed");
