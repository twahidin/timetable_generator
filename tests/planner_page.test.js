// node tests/planner_page.test.js : the special timetable planner's sums (static/planner-core.js), and that its page asks for what the server has
const assert = require("assert"), fs = require("fs"), path = require("path"), C = require("../static/planner-core.js");
let n = 0; const t = (name, f) => { try { f(); } catch (e) { e.message = `${name}: ${e.message}`; throw e; } n++; };
let key = 0;
const B = o => Object.assign({ key: ++key, id: null, p: 1, n: 1, name: "Talk", kind: "", own: false, places: [], cps: false, teachers: [], classes: ["3A"], group: C.ENTIRE }, o);
const range = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
const place = { "3A": range(1, 9), "3B": range(1, 9), "4A": range(1, 7) }, levels = [["Sec 3", ["3A", "3B"]], ["Sec 4", ["4A"]]];
const times = range(0, 10).map(p => [`${8 + p}:00`, `${9 + p}:00`]);
const ctx = { parents: { "3A": ["Ann"], "3B": ["Bob"], "4A": ["Dan"] }, homes: { "3A": "R1", "3B": "R2", "4A": "R1&2" }, parts: { "R1&2": ["R1", "R2"], Hall: [] }, times, levels };
const P = o => Object.assign({ levels: ["Sec 3"], main: [], other: [], off: [] }, o);
const day = (blocks, people) => ({ blocks, place, codes: { "3A": "FLLLRLLLL.", "3B": "FLLLRLLLL.", "4A": "FLLLRLL..." }, people: people || { Ann: P(), Bob: P(), Dan: P(), Eve: P() }, empty: {} });
const texts = r => [r.out.map(x => x.text), r.notes.map(x => x.text)];

t("columns are levels, or a split level's classes", () => {
  assert.deepStrictEqual(C.units(levels, {}).map(u => u.name), ["Sec 3", "Sec 4"]);
  assert.deepStrictEqual(C.units(levels, { "Sec 3": true }).map(u => u.name), ["3A", "3B", "Sec 4"]);
});
t("a block's pieces, and side by side only where they overlap", () => {
  const u = C.units(levels, {}), all = B({ classes: ["3A", "3B", "4A"], n: 2 }), part = B({ classes: ["3A"] }), other = B({ classes: ["3B"], p: 2, n: 2 }), late = B({ p: 5 }), list = [all, part, other, late], by = u.map(x => C.lanes(list, x));
  assert.deepStrictEqual(C.pieces(all, u, u.map(x => C.lanes([all], x))), [{ a: 0, b: 1, full: true, lane: 0, of: 1 }], "alone: one piece");
  assert.deepStrictEqual(C.pieces(all, u, by), [{ a: 0, b: 0, full: true, lane: 0, of: 2 }, { a: 1, b: 1, full: true, lane: 0, of: 1 }], "narrow in Sec 3 only");
  assert.deepStrictEqual([part, other, late].map(b => C.pieces(b, u, by)[0]).map(x => [x.lane, x.of]), [[1, 2], [1, 2], [0, 1]], "one after the other share a lane");
});
t("it may only be where every class can have it", () => {
  assert(!C.fits(B({ p: 0 }), place) && C.fits(B({ p: 1, n: 8 }), place) && !C.fits(B({ p: 5, n: 3, classes: ["3A", "4A"] }), place) && !C.fits(B({ classes: [] }), place));
  assert(C.fits(B({ kind: "home", p: 6, n: 4, classes: ["3A", "4A"] }), place) && !C.fits(B({ kind: "home", p: 7, n: 3, classes: ["3A", "4A"] }), place));
});
t("moving, to the nearest place it fits", () => {
  assert.strictEqual(C.moveTo(B({ n: 2 }), 5, place, 10).p, 5); assert.strictEqual(C.moveTo(B({ n: 2 }), 0, place, 10), null); assert.strictEqual(C.moveTo(B({ n: 2 }), 0, place, 10, 2).p, 1);
  assert.strictEqual(C.moveTo(B({ kind: "home" }), 6, place, 10).n, 4); assert.strictEqual(C.moveTo(B({ n: 2 }), 40, place, 10, 2), null);
});
t("making it longer stops where the day does", () => { assert.strictEqual(C.stretch(B({ p: 6 }), 9, place, 10), 3); assert.strictEqual(C.stretch(B({ p: 2, n: 4 }), 2, place, 10), 2); assert.strictEqual(C.stretch(B({ p: 2, n: 4 }), -3, place, 10), 1); });
t("a class or a room in two at once is red", () => {
  const a = B({ name: "One", places: ["R1&2"] }), b = B({ name: "Two", places: ["R2"], classes: ["3A", "3B"] }), r = C.problems(day([a, b]), ctx, "Mon 4 Jan");
  assert.deepStrictEqual(texts(r)[0], ["3A has two things at once: One and Two (Mon 4 Jan, 9:00)", "R2 is used twice: One and Two (Mon 4 Jan, 9:00)"]); assert.deepStrictEqual([...r.bad], [a.key, b.key]);
  assert.deepStrictEqual(texts(C.problems(day([a, B({ p: 2, places: ["R2"] })]), ctx, "x"))[0], []);
  assert(texts(C.problems(day([B({ own: true, cps: true }), B({ classes: ["3B"], places: ["R1"] })]), ctx, "x"))[0][0].startsWith("R1 is used twice"), "a home room too");
});
t("teachers: on two is red, teaching or away is worth a look", () => {
  const ppl = { Ann: P(), Bob: P({ main: [{ p: 1, n: 1, classes: ["4A"], subject: "Maths" }] }), Eve: P({ off: [1] }) };
  const [red, look] = texts(C.problems(day([B({ name: "One", teachers: ["Ann", "Bob", "Eve"] }), B({ name: "Two", classes: ["3B"], teachers: ["Ann"] })], ppl), ctx, "Mon"));
  assert.deepStrictEqual(red, ["Ann is at Two then too: One (Mon, 9:00)", "Ann is at One then too: Two (Mon, 9:00)"]);
  assert.deepStrictEqual(look, ["Bob is teaching 4A Maths then: pick someone else, or that lesson needs relief: One (Mon, 9:00)", "Eve is not available then: One (Mon, 9:00)"]);
});
t("own classrooms: who is there, and a class with nobody", () => {
  const ppl = { Ann: P(), Bob: P({ main: [{ p: 1, n: 1, classes: ["4A"], subject: "Maths" }] }), Eve: P() }, b = B({ own: true, cps: true, classes: ["3A", "3B"] });
  assert.deepStrictEqual(C.withThem(day([b], ppl), 0, ctx), ["Ann"]);
  assert.deepStrictEqual(texts(C.problems(day([b], ppl), ctx, "Mon"))[1], ["3B has no teacher: Talk (Mon, 9:00)"]);
  assert.deepStrictEqual(texts(C.problems(day([Object.assign({}, b, { teachers: ["Eve"] })], ppl), ctx, "Mon"))[1], []);
});
t("a class left with no break", () => {
  assert.deepStrictEqual(texts(C.problems(day([B({ p: 4 })]), ctx, "Mon"))[1], ["3A has no recess or lunch (Mon)"]);
  assert.deepStrictEqual(texts(C.problems(day([B({ p: 4 }), B({ p: 6, kind: "break", name: "Recess" })]), ctx, "Mon"))[1], []);
});
t("a sheet takes the place of its classes' activities only", () => {
  const got = C.compose([B({ name: "Both", classes: ["3A", "4A"] }), B({ name: "Mine" })], [B({ name: "New" })], ["3A", "3B"]);
  assert.deepStrictEqual(got.map(b => [b.name, b.classes.join()]), [["Both", "4A"], ["New", "3A"]]);
});
t("where normal lessons start again after an activity", () => {
  const d = day([B({ p: 2, n: 2 }), B({ p: 8, kind: "home", n: 4 })]), at = (D, cs) => Array.from({ length: 12 }, (_, p) => p).filter(p => C.resumes(D, cs, p)), lesson = p => (d.place["3A"] || []).includes(p) && !"RU".includes(d.codes["3A"][p]);
  const first = [4, 5, 6, 7].find(lesson);
  assert.deepStrictEqual(at(d, ["3A"]), first === undefined ? [] : [first], "once, after the activity; never after dismissal, nor before the first activity");
  assert.deepStrictEqual(at(day([]), ["3A"]), [], "a day with nothing on it");
  assert.deepStrictEqual(at(Object.assign({}, d, { empty: { "3A": [first] } }), ["3A"]), [], "not where the lesson was taken out");
  assert.deepStrictEqual(at(d, ["3A", "3B"]), [], "not while only some of the column's classes had something");
});
t("what is sent has no key of the page's, and text is escaped", () => { assert.deepStrictEqual(Object.keys(C.sent(B({}))), ["id", "p", "n", "name", "kind", "own", "places", "cps", "teachers", "classes", "group"]); assert.strictEqual(C.esc(`<b>"O'N"`), "&lt;b&gt;&quot;O&#39;N&quot;"); });
t("every address the page asks is one the server has", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "static", "planner.js"), "utf8"), app = fs.readFileSync(path.join(__dirname, "..", "app.py"), "utf8");
  for (const tail of ["/plan", "/blocks", "/template", "/send", "/withdraw", "/link"]) assert(src.includes(`${tail}`) && app.includes(`"/api/specials/<id>${tail}"`), tail);
  for (const whole of ["/api/special-templates", "/api/specials/sheet", "/api/specials/school-days"]) assert(src.includes(whole) && app.includes(`"${whole}"`), whole);
});
console.log(`${n} planner tests passed`);
