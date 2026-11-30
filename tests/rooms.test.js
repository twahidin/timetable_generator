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

t("filter: venue narrows lessons and rows", () => {
  const tgs = Rooms.tgs(board());
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "LAB1" })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3-CHEM-1", [5, 1]]]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "R1" })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3A MA", [3]]]);
  assert.strictEqual(Rooms.filter(tgs, F({ venue: "LAB1", noroom: true })).length, 0);
  assert.strictEqual(Rooms.filter(tgs, F({ venue: "" })).length, 4);
});
t("filter: a combined venue shows under each of its rooms", () => {
  const b = board(); b.cards.push(card(7, 0, 4, 1, ["3B"], [row("Entire Class", "Art", ["Mrs Ho"], "HALL", "C:3B:Art")]));
  const tgs = Rooms.tgs(b), parts = { HALL: ["LAB1", "LAB2"] };
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "LAB2", parts })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["3-PHY-1", [1]], ["3B ART", [7]]]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "HALL", parts })).map(s => s.tg.name), ["3B ART"]);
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

const sb = () => ({
  days: ["Mon", "Tue"], NP: 8, levels: [{ level: "Sec 4", classes: ["4A", "4B", "4C"] }], teachers: [], rooms: [],
  subjects: { English: ["EL", 1, "EL"], Art: ["ART", 2, "Art"], Maths: ["MA", 3, "Maths"] },
  cards: [
    card(10, 0, 1, 2, ["4A", "4B"], [row("A1", "English", [], "R1", "G:A1"), row("A2", "English", [], "R2", "G:A2")]),   // one band lesson, two rows
    card(11, 0, 1, 1, ["4C"], [row("Entire Class", "Art", [], "R3", "C:4C:Art")]),
    card(12, 0, 4, 2, ["4A"], [row("D", "English", [], "R4", "G:D")]),                                                  // a double ...
    card(13, 0, 4, 1, ["4B"], [row("Entire Class", "Maths", [], "R5", "C:4B:Maths")]),                                // ... against two singles in two rooms
    card(14, 0, 5, 1, ["4B"], [row("Entire Class", "Maths", [], "R6", "C:4B:Maths")]),
    card(15, 1, 6, 1, ["4A"], [row("A1", "English", [], "R1", "G:A1")]),                                              // Tue: A1 again ...
    card(17, 1, 6, 1, ["4C"], [row("Entire Class", "Art", [], "R7", "C:4C:Art")]),                                    // ... with 4C Art then
    card(18, 0, 2, 1, ["4C"], [row("Entire Class", "Maths", [], "R1", "C:4C:Maths")]),                               // in A1's room at a shared time: nothing to trade
    card(19, 0, 7, 1, ["4C"], [row("Entire Class", "Maths", [], "", "C:4C:Maths")])
  ],
  unplaced: [Object.assign(card(16, null, null, 1, ["4A"], [row("A2", "English", [], "R2", "G:A2")]), { d: null, p: null })]
});
const TG = (all, k) => all.find(x => x.key === k), SH = (all, k, f) => Rooms.filter(all, F(f || {})).find(s => s.tg.key === k).lessons;
const W = r => r.wait.map(w => [w.id, w.group, w.room, w.was]).sort();

t("overlaps: same day, shared period, both placed", () => {
  const L = TG(Rooms.tgs(sb()), "G:D").lessons[0], M = Rooms.tgs(sb());
  assert.strictEqual(Rooms.overlaps(L, TG(M, "C:4B:Maths").lessons[1]), true);    // p4-5 against p5
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[0], TG(M, "C:4C:Art").lessons[0]), true);
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[0], L), false);       // p1-2 against p4-5
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A1").lessons[1], TG(M, "C:4C:Art").lessons[0]), false);   // Tue against Mon
  assert.strictEqual(Rooms.overlaps(TG(M, "G:A2").lessons[1], TG(M, "G:A1").lessons[0]), false);       // not placed
});
t("swap trades two rows of one band lesson", () => {
  const all = Rooms.tgs(sb()), r = Rooms.swap([], SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual(W(r), [[10, "A1", "R2", "R1"], [10, "A2", "R1", "R2"]]);   // id 15 (no A2 then) and id 16 (not placed) untouched
  assert.deepStrictEqual([r.n, r.left, r.who], [2, 0, ""]);
});
t("swap: a double against two singles in two rooms is left, both sides", () => {
  const all = Rooms.tgs(sb()), r = Rooms.swap([], SH(all, "G:D"), TG(all, "C:4B:Maths"));
  assert.deepStrictEqual([r.wait, r.n, r.left, r.who], [[], 0, 3, "B"]);
});
t("swap: No room on one side gives the other No room there", () => {
  const b = sb(); b.cards.push(card(20, 0, 7, 1, ["4A"], [row("D", "English", [], "R4", "G:D")]));
  const all = Rooms.tgs(b), r = Rooms.swap([], SH(all, "G:D").filter(l => l.id === 20), TG(all, "C:4C:Maths"));
  assert.deepStrictEqual(W(r), [[19, "Entire Class", "R4", ""], [20, "D", "", "R4"]]);
});
t("swap trades the rooms the cells show, and a lesson back in its saved room leaves the list", () => {
  const all = Rooms.tgs(sb()), A1 = TG(all, "G:A1").lessons[0];
  const r = Rooms.swap([{ id: 10, group: "A1", room: "R9", was: "R1" }], SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual(W(r), [[10, "A1", "R2", "R1"], [10, "A2", "R9", "R2"]]);
  const back = Rooms.swap(Rooms.swap([], SH(all, "G:A1"), TG(all, "G:A2")).wait, SH(all, "G:A1"), TG(all, "G:A2"));
  assert.deepStrictEqual([back.wait, back.n], [[], 2]);
  assert.strictEqual(A1.room, "R1");   // inputs unchanged
});
t("swap with Day chosen: only the shown lessons of A count", () => {
  const all = Rooms.tgs(sb());
  assert.deepStrictEqual(W(Rooms.swap([], SH(all, "G:A1"), TG(all, "C:4C:Art"))), [[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"], [15, "A1", "R7", "R1"], [17, "Entire Class", "R1", "R7"]]);
  assert.deepStrictEqual(W(Rooms.swap([], SH(all, "G:A1", { day: 0 }), TG(all, "C:4C:Art"))), [[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"]]);
});
t("swap: who is A when the clicked row shows two rooms in a left group", () => {
  const all = Rooms.tgs(sb()), r = Rooms.swap([], SH(all, "C:4B:Maths"), TG(all, "G:D"));
  assert.deepStrictEqual([r.wait, r.n, r.left, r.who], [[], 0, 3, "A"]);
});
t("swap: a group whose traded room is not on step 1 is left whole, and said", () => {
  const all = Rooms.tgs(sb()), offered = ["R1", "R2", "R3", "R4", "R5", "R6"];   // not R7 (4C Art's Tuesday room)
  [offered, new Set(offered)].forEach(o => {
    const r = Rooms.swap([], SH(all, "G:A1"), TG(all, "C:4C:Art"), o);
    assert.deepStrictEqual(W(r), [[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"]]);   // the Tuesday pair (15 in R1, 17 in R7) is left
    assert.deepStrictEqual([r.n, r.left, r.who, r.off, r.offRoom], [2, 0, "", 2, "R7"]);
  });
  const from = Rooms.swap([], SH(all, "C:4C:Art"), TG(all, "G:A1"), offered);   // R7 on the clicked side: the same pair left
  assert.deepStrictEqual([W(from), from.off, from.offRoom], [[[10, "A1", "R3", "R1"], [11, "Entire Class", "R1", "R3"]], 2, "R7"]);
  const all4 = Rooms.swap([], SH(all, "G:A1"), TG(all, "C:4C:Art"));   // no list given: every room may be traded
  assert.deepStrictEqual([all4.n, all4.off, all4.offRoom], [4, 0, ""]);
  const b = sb(); b.cards.push(card(20, 0, 7, 1, ["4A"], [row("D", "English", [], "R4", "G:D")]));   // No room is not a room of step 1, and always allowed
  const t2 = Rooms.tgs(b), nr = Rooms.swap([], SH(t2, "G:D").filter(l => l.id === 20), TG(t2, "C:4C:Maths"), offered);
  assert.deepStrictEqual([W(nr), nr.off], [[[19, "Entire Class", "R4", ""], [20, "D", "", "R4"]], 0]);
  const same = Rooms.swap([{ id: 15, group: "A1", room: "R7", was: "R1" }], SH(all, "G:A1", { day: 1 }), TG(all, "C:4C:Art"), offered);   // both show R7: nothing to trade, nothing left
  assert.deepStrictEqual([same.n, same.off], [0, 0]);
});
t("swapCands: a row whose only trades need a room not on step 1 is not listed", () => {
  const all = Rooms.tgs(sb()), A = TG(all, "G:A1"), offered = new Set(["R1", "R2", "R3", "R4", "R5", "R6"]);
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1", { day: 1 }), [], offered), []);
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1"), [], offered).map(c => [c.key, c.k]), [["G:A2", 1], ["C:4C:Art", 2]]);
});
t("swapCands: own department first, most shared first, nothing-to-trade rows left out", () => {
  const all = Rooms.tgs(sb()), A = TG(all, "G:A1");
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1"), []).map(c => [c.key, c.k]), [["G:A2", 1], ["C:4C:Art", 2]]);   // not C:4C:Maths (R1 already), not G:D, not A
  assert.deepStrictEqual(Rooms.swapCands(all, A, SH(all, "G:A1", { day: 1 }), []).map(c => [c.key, c.k]), [["C:4C:Art", 1]]);
});

// the wet-weather rooms: a row's rain (its wet-weather rooms, TBC left out by the server) and the lessons a venue is the wet-weather room of
const rainRow = (group, subject, teachers, room, key, rain) => Object.assign(row(group, subject, teachers, room, key), { rain });
const wb = () => ({
  days: ["Mon", "Tue"], NP: 8, levels: [{ level: "Sec 2", classes: ["2A", "2B"] }], teachers: [], rooms: [],
  subjects: { PE: ["PE", 1, "PE"], Art: ["ART", 2, "Art"], Maths: ["MA", 3, "Maths"] },
  cards: [
    card(30, 1, 3, 2, ["2B"], [rainRow("Entire Class", "PE", ["Mr Ong"], "FIELD", "C:2B:PE", ["R5"])]),    // Tue 3-4 on the field; on a wet day in R5
    card(31, 0, 2, 1, ["2A"], [rainRow("Entire Class", "PE", ["Mr Ong"], "FIELD", "C:2A:PE", ["HALL"])]),  // Mon 2; on a wet day in the Hall (R5 and R6)
    card(32, 0, 1, 1, ["2A"], [rainRow("Entire Class", "Art", ["Ms Lim"], "", "C:2A:Art", ["R6"])]),       // Mon 1, no room; on a wet day in R6
    card(33, 0, 4, 1, ["2B"], [row("Entire Class", "Maths", ["Mr Tan"], "R5", "C:2B:Maths")])               // in R5 itself, no wet-weather room
  ],
  unplaced: [Object.assign(card(34, null, null, 1, ["2B"], [rainRow("Entire Class", "PE", ["Mr Ong"], "FIELD", "C:2B:PE", ["R5"])]), { d: null, p: null })]
});
const WET = (r) => r.map(x => [x.tg.name, x.lesson.id]);

t("tgs: each lesson has its row's wet-weather rooms, a copy; none when the row has none", () => {
  const b = wb(), tgs = Rooms.tgs(b), pe = TG(tgs, "C:2B:PE");
  assert.deepStrictEqual(pe.lessons.map(l => [l.id, l.rain]), [[30, ["R5"]], [34, ["R5"]]]);
  assert.notStrictEqual(pe.lessons[0].rain, b.cards[0].rows[0].rain);
  assert.deepStrictEqual(TG(tgs, "C:2B:Maths").lessons[0].rain, []);
  assert.deepStrictEqual(Rooms.tgs(board())[0].lessons[0].rain, []);
  pe.lessons[0].rain.push("X");
  assert.deepStrictEqual(b.cards[0].rows[0].rain, ["R5"]);   // the input is not changed
});
t("wet: the placed lessons whose wet-weather room is the venue, in day and period order", () => {
  const tgs = Rooms.tgs(wb()), r = Rooms.wet(tgs, { venue: "R5", parts: {} });
  assert.deepStrictEqual(WET(r), [["2B PE", 30]]);   // not 34 (not placed), not 33 (in R5, no wet-weather room)
  assert.strictEqual(r[0].tg, TG(tgs, "C:2B:PE"));
  assert.strictEqual(r[0].lesson, TG(tgs, "C:2B:PE").lessons[0]);
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R6" })), [["2A ART", 32]]);
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R9", parts: {} })), []);
});
t("wet: through a combined venue either way, and two combined venues sharing a room", () => {
  const tgs = Rooms.tgs(wb()), parts = { HALL: ["R5", "R6"], STAGE: ["R6", "R7"] };
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R5", parts })), [["2A PE", 31], ["2B PE", 30]]);   // 31's Hall takes in R5: Mon 2 before Tue 3
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "HALL", parts })), [["2A ART", 32], ["2A PE", 31], ["2B PE", 30]]);   // the Hall takes in R5 and R6
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "STAGE", parts })), [["2A ART", 32], ["2A PE", 31]]);   // shares R6 with the Hall
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R7", parts })), []);
});
t("wet: none for no venue", () => {
  const tgs = Rooms.tgs(wb());
  assert.deepStrictEqual(Rooms.wet(tgs, { venue: "", parts: { HALL: ["R5", "R6"] } }), []);
  assert.deepStrictEqual(Rooms.wet(tgs, {}), []);
  assert.deepStrictEqual(Rooms.wet(tgs), []);
});
t("wet: the Day filter's day when set", () => {
  const tgs = Rooms.tgs(wb()), parts = { HALL: ["R5", "R6"] };
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R5", parts, day: 1 })), [["2B PE", 30]]);
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R5", parts, day: "0" })), [["2A PE", 31]]);
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R5", parts, day: "" })), [["2A PE", 31], ["2B PE", 30]]);
  assert.deepStrictEqual(WET(Rooms.wet(tgs, { venue: "R5", parts, day: null })), [["2A PE", 31], ["2B PE", 30]]);
});
t("wet: the department, teacher, class, find and No room filters do not hide it", () => {
  const tgs = Rooms.tgs(wb()), parts = { HALL: ["R5", "R6"] };
  const f = { venue: "R5", parts, dept: "Maths", teacher: "Mr Tan", classes: ["2B"], find: "zzz", noroom: true };
  assert.deepStrictEqual(WET(Rooms.wet(tgs, f)), [["2A PE", 31], ["2B PE", 30]]);
});
t("wet is not in filter: the Venue filter does not list a lesson only because the venue is its wet-weather room", () => {
  const tgs = Rooms.tgs(wb()), parts = { HALL: ["R5", "R6"] };
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "R5", parts })).map(s => [s.tg.name, s.lessons.map(l => l.id)]), [["2B MA", [33]]]);
  assert.deepStrictEqual(Rooms.filter(tgs, F({ venue: "R6", parts })).map(s => s.tg.name), []);
});

console.log(`${n} cases passed`);
