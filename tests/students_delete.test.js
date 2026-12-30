// "Delete ticked" on the Students page (static/app.js, stuDelTicked): only the ticked students go, asked first, and the question says what it touches.
// Lifts the function out of static/app.js. Run with `node tests/students_delete.test.js`. Every student is made up.
const assert = require("assert"), fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const lift = name => { const i = src.search(new RegExp(`(async )?function ${name}\\(`)); assert.ok(i >= 0, `${name} not found in static/app.js`); return src.slice(i, src.indexOf("\n}\n", i) + 3); };
const KEEPS = " KEEPS";
function go(ix, { yes = true, published = false, cls = "", q = "" } = {}) {
  const log = [], S = { spec: { students: [["S1", "1A"], ["S2", "1A"], ["S3", "1B"], ["S4", null], ["S5", "1B"]].map(([id, c]) => ({ id, class: c })) }, stu: { cls, q }, pick: { students: new Set(ix) } };
  const env = { S, confirm: m => { log.push("ask " + m); return yes; }, pubHasStudents: () => published, PUB_KEEPS: KEEPS, stuHit: (s, t) => s.id.toLowerCase().includes(t), stuTrim: v => String(v || "").trim(),
    unpick: () => { S.pick.students.clear(); log.push("unpick"); }, save: () => log.push("save"), syncNow: () => log.push("sync"), render: () => log.push("render"), toast: m => log.push("toast " + m) };
  new Function(...Object.keys(env), lift("stuDelOk") + lift("stuDelTicked") + "; return stuDelTicked;")(...Object.values(env))(ix);
  return { left: S.spec.students.map(s => s.id).join(), log, ticks: S.pick.students.size };
}
let r = go([0, 2, 3]);
assert.strictEqual(r.left, "S2,S5"); assert.strictEqual(r.ticks, 0, "no tick is left on the students who moved up");
assert.deepStrictEqual(r.log, ["ask Delete the 3 ticked students from the list (1A: 1, 1B: 1, no class: 1)? Their hub accounts are not touched.", "unpick", "save", "render", "toast Deleted 3 students. Undo takes it back."]);
r = go([0, 2], { yes: false }); assert.strictEqual(r.left, "S1,S2,S3,S4,S5"); assert.strictEqual(r.ticks, 2); assert.strictEqual(r.log.length, 1, "No: nothing is changed or saved");
r = go([0, 1], { published: true }); assert.ok(r.log[0].endsWith(KEEPS), "the published timetable keeps several until it is updated"); assert.ok(!r.log.includes("sync"));
assert.ok(go([0, 1, 2], { cls: "1A" }).log[0].includes("? 1 of them is not shown now."), "ticked, then another class was picked");
assert.ok(go([0, 1, 2], { q: "s1" }).log[0].includes("? 2 of them are not shown now."), "ticked, then a search");
assert.ok(!go([0, 1], { cls: "1A" }).log[0].includes("not shown"));
r = go([1], { published: true });
assert.strictEqual(r.left, "S1,S3,S4,S5"); assert.deepStrictEqual(r.log, ["ask Remove S2 from the list and from the published timetable?", "unpick", "save", "sync", "render", "toast Deleted 1 student. Undo takes it back."], "one alone goes as its own ✕ does");
assert.strictEqual(go([1], { published: true, yes: false }).left, "S1,S2,S3,S4,S5");
assert.ok(lift("stuBar").includes('data-bulk="sdel"') && lift("bulk").includes('if (k === "sdel") { stuDelTicked(ix); return; }'), "the button is on the bar and does it");
console.log("students_delete: passed");
