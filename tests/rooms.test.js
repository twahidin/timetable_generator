// Plain-assert tests for static/rooms.js (the Rooms list's sums): run with `node tests/rooms.test.js`
const assert = require("assert");
const Rooms = require("../static/rooms.js");
let n = 0; const t = (name, f) => { try { f(); } catch (e) { console.error("FAILED: " + name); throw e; } n++; };

const row = (group, subject, teachers, room, key) => ({ group, subject, teachers, tshorts: teachers.map(x => x.toUpperCase().slice(0, 3)), room, key });
const card = (id, d, p, k, classes, rows) => ({ id, d, p, n: k, classes, rows });
const board = () => ({
  days: ["Mon", "Tue"], NP: 6,
  levels: [{ level: "Sec 3", classes: ["3A", "3B"] }, { level: "Sec 4", classes: ["4A"] }],
  subjects: { Chemistry: ["CHEM", 1, "Science"], Physics: ["PHY", 2, "Science"], Mathematics: ["MA", 3, "Maths"], Art: ["ART", 4, ""] },
  teachers: [], rooms: [{ kind: "Labs", rooms: ["LAB1", "LAB2"] }, { kind: "Not in the setup", rooms: ["OLD"] }],
  cards: [
    card(1, 1, 2, 2, ["3A", "3B"], [row("3-CHEM-1", "Chemistry", ["Mr Lee"], "LAB1", "G:3-CHEM-1"), row("3-PHY-1", "Physics", ["Ms Ng"], "LAB2", "G:3-PHY-1")]),
    card(2, 0, 1, 1, ["3A"], [row("Entire Class", "Mathematics", ["Mr Tan"], "TBC", "C:3A:Mathematics")]),
    card(3, 0, 3, 1, ["3A"], [row("Entire Class", "Mathematics", ["Mr Tan"], "R1", "C:3A:Mathematics")]),
    card(4, 1, 1, 1, ["4A"], [row("Entire Class", "Art", ["Mrs Ho"], "", "C:4A:Art")]),
    card(5, 0, 5, 1, ["3B"], [row("3-CHEM-1", "Chemistry", ["Mr Lee"], "LAB1", "G:3-CHEM-1")])
  ],
  unplaced: [Object.assign(card(6, null, null, 1, ["3A"], [row("Entire Class", "Mathematics", ["Mr Tan"], "R2", "C:3A:Mathematics")]), { d: null, p: null })]
});

t("tgs: one per key in subjects order then name, lessons by d then p, unplaced last, TBC is empty", () => {
  const tgs = Rooms.tgs(board());
  assert.deepStrictEqual(tgs.map(x => x.key), ["G:3-CHEM-1", "G:3-PHY-1", "C:3A:Mathematics", "C:4A:Art"]);
  assert.deepStrictEqual(tgs.map(x => x.name), ["3-CHEM-1", "3-PHY-1", "3A MA", "4A ART"]);
  const m = tgs[2];
  assert.deepStrictEqual(m.lessons.map(l => l.id), [2, 3, 6]);
  assert.deepStrictEqual(m.lessons.map(l => l.placed), [true, true, false]);
  assert.strictEqual(m.lessons[0].room, "");
  assert.strictEqual(m.lessons[2].d, null);
  assert.strictEqual(m.lessons[2].p, null);
  assert.strictEqual(m.dept, "Maths");
  assert.strictEqual(m.short, "MA");
  assert.deepStrictEqual(tgs[0].classes, ["3A", "3B"]);
  assert.deepStrictEqual(tgs[0].lessons.map(l => [l.id, l.group, l.d, l.p, l.n, l.room]), [[5, "3-CHEM-1", 0, 5, 1, "LAB1"], [1, "3-CHEM-1", 1, 2, 2, "LAB1"]]);
  assert.strictEqual(tgs[3].dept, "");
});

t("depts: first appearance, No department last", () => {
  assert.deepStrictEqual(Rooms.depts(board()), ["Science", "Maths", "No department"]);
  const b = board(); delete b.subjects.Art;
  assert.deepStrictEqual(Rooms.depts(b), ["Science", "Maths"]);
});

t("roomGroups drops the group not in the setup", () => {
  assert.deepStrictEqual(Rooms.roomGroups(board()), [{ kind: "Labs", rooms: ["LAB1", "LAB2"] }]);
});

const F = (o) => Object.assign({ dept: "", teacher: "", day: "", find: "", noroom: false }, o);

t("filter: department, teacher, find, day, noroom", () => {
  const tgs = Rooms.tgs(board());
  assert.strictEqual(Rooms.filter(tgs, F({})).length, 4);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ dept: "Science" })).map(s => s.tg.name), ["3-CHEM-1", "3-PHY-1"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ dept: "No department" })).map(s => s.tg.name), ["4A ART"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ teacher: "Mr Tan" })).map(s => s.tg.name), ["3A MA"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ find: "chem" })).map(s => s.tg.name), ["3-CHEM-1"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ find: "4a" })).map(s => s.tg.name), ["4A ART"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ find: "physics" })).map(s => s.tg.name), ["3-PHY-1"]);
  const nr = Rooms.filter(tgs, F({ noroom: true }));
  assert.deepStrictEqual(nr.map(s => s.tg.name), ["3A MA", "4A ART"]);
  assert.deepStrictEqual(nr[0].lessons.map(l => l.id), [2]);
});

t("filter: a day hides the unplaced lesson", () => {
  const tgs = Rooms.tgs(board());
  const mon = Rooms.filter(tgs, F({ day: 0 }));
  const m = mon.find(s => s.tg.name === "3A MA");
  assert.deepStrictEqual(m.lessons.map(l => l.id), [2, 3]);
  assert.deepStrictEqual(mon.map(s => s.tg.name), ["3-CHEM-1", "3A MA"]);
  assert.strictEqual(Rooms.filter(tgs, F({ day: "" })).find(s => s.tg.name === "3A MA").lessons.length, 3);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ day: 1 })).map(s => s.tg.name), ["3-CHEM-1", "3-PHY-1", "4A ART"]);
});

t("byClass: levels order, then other classes; the same objects as shown", () => {
  const shown = Rooms.filter(Rooms.tgs(board()), F({}));
  const by = Rooms.byClass(shown, board().levels);
  assert.deepStrictEqual(by.map(x => x.cls), ["3A", "3B", "4A"]);
  const chem = shown.find(s => s.tg.name === "3-CHEM-1");
  assert.strictEqual(by[0].rows.find(r => r === chem), chem);
  assert.strictEqual(by[1].rows.find(r => r === chem), chem);
  const odd = Rooms.byClass(shown, [{ level: "Sec 3", classes: ["3B"] }]);
  assert.deepStrictEqual(odd.map(x => x.cls), ["3B", "3A", "4A"]);
});

t("count", () => {
  assert.deepStrictEqual(Rooms.count(Rooms.filter(Rooms.tgs(board()), F({}))), { tgs: 4, lessons: 7 });
  assert.deepStrictEqual(Rooms.count([]), { tgs: 0, lessons: 0 });
});

const L = (id, group, room) => ({ id, group, room });

t("want: replaces, and back to the old room empties the list", () => {
  const l = L(1, "g", "A");
  let w = Rooms.want([], l, "B");
  assert.deepStrictEqual(w, [{ id: 1, group: "g", room: "B", was: "A" }]);
  w = Rooms.want(w, l, "C");
  assert.deepStrictEqual(w, [{ id: 1, group: "g", room: "C", was: "A" }]);
  assert.deepStrictEqual(Rooms.want(w, l, "A"), []);
  const input = [{ id: 2, group: "g", room: "X", was: "" }];
  Rooms.want(input, l, "B");
  assert.strictEqual(input.length, 1);
  assert.strictEqual(Rooms.want(input, l, "B").length, 2);
});

t("want: TBC on a lesson of room empty leaves nothing", () => {
  assert.deepStrictEqual(Rooms.want([], L(1, "g", ""), "TBC"), []);
  assert.deepStrictEqual(Rooms.want([], L(1, "g", "TBC"), ""), []);
});

t("setAll", () => {
  const ls = [L(1, "g", "A"), L(2, "g", "B"), L(3, "g", "C")];
  const w = Rooms.setAll([], ls, "B");
  assert.deepStrictEqual(w.map(x => x.id), [1, 3]);
  assert.deepStrictEqual(Rooms.setAll(w, ls, "A").map(x => x.id), [2, 3]);
});

t("prune: drops entries whose lesson is gone or whose room changed, and counts them", () => {
  const tgs = Rooms.tgs(board());
  const wait = [{ id: 5, group: "3-CHEM-1", room: "LAB2", was: "LAB1" },
                { id: 1, group: "3-CHEM-1", room: "LAB2", was: "OTHER" },
                { id: 99, group: "x", room: "LAB2", was: "" },
                { id: 2, group: "Entire Class", room: "R9", was: "" }];
  const r = Rooms.prune(wait, tgs);
  assert.deepStrictEqual(r.wait.map(x => x.id), [5, 2]);
  assert.strictEqual(r.gone, 2);
});

t("payload", () => {
  assert.deepStrictEqual(Rooms.payload([{ id: 1, group: "g", room: "B", was: "A" }]), [{ id: 1, group: "g", room: "B" }]);
});

t("classesOf: a class, a level, or none", () => {
  const lv = board().levels;
  assert.deepStrictEqual(Rooms.classesOf(lv, "", ""), []);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 3", ""), ["3A", "3B"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 3", "3B"), ["3B"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "", "4A"), ["4A"]);
  assert.deepStrictEqual(Rooms.classesOf(lv, "Sec 9", ""), []);
});
t("filter: classes, with the other filters", () => {
  const tgs = Rooms.tgs(board());
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["3B"] })).map(s => s.tg.name), ["3-CHEM-1", "3-PHY-1"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["3A", "3B"], dept: "Maths" })).map(s => s.tg.name), ["3A MA"]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ classes: ["4A"] })).map(s => s.tg.name), ["4A ART"]);
  assert.strictEqual(Rooms.filter(tgs, F({ classes: [] })).length, 4);
});
t("byClass: only the chosen classes get a heading", () => {
  const b = board(), shown = Rooms.filter(Rooms.tgs(b), F({ classes: ["3B"] }));
  assert.deepStrictEqual(Rooms.byClass(shown, b.levels, ["3B"]).map(g => g.cls), ["3B"]);
  assert.deepStrictEqual(Rooms.byClass(shown, b.levels).map(g => g.cls), ["3A", "3B"]);
});

console.log(`${n} cases passed`);
