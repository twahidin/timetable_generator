// The Students step's list reader (static/app.js: splitRow, readStudents), run as written with the page around it stubbed:
// the groups a pasted or uploaded list gives each student. Run with `node tests/students_paste.test.js`
const assert = require("assert"), fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const block = head => { const at = src.indexOf("\n" + head + "("); assert.ok(at >= 0, head + " not found in static/app.js"); return src.slice(at + 1, src.indexOf("\n}\n", at) + 2); };

const CLASSES = [["1A", "Sec 1"], ["1B", "Sec 1"]];
const CODES = ["1ELP", "1EMP", "1MLP/HMP", "1MLP/HMP 1", "1CLA1", "Entire Class"];   // step 5's group codes, two with a space
const readStudents = new Function("classNames", "lessonInfo", "clsLevel",
  block("function splitRow") + "\n" + block("function readStudents") + "\nreturn readStudents;")(
  () => CLASSES.map(c => c[0]), () => CODES.map(code => ({ code })), c => (CLASSES.find(x => x[0] === c) || [])[1]);
const groups = (rows, head = "Student ID\tName\tClass\tGroups") => {
  const r = readStudents(head + "\n" + rows); assert.ok(!r.error, r.error); return r.students.map(s => s.groups);
};
let n = 0; const t = (name, f) => { f(); n++; };

t("a group code with a space in it is read whole", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1MLP/HMP 1, 1CLA1"), [["1MLP/HMP 1", "1CLA1"]]);
});

t("the code without the number stays itself beside its band copy", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1MLP/HMP, 1MLP/HMP 1"), [["1MLP/HMP", "1MLP/HMP 1"]]);
});

t("codes separated by spaces alone are still read one by one, a spaced code among them", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1ELP 1EMP 1MLP/HMP 1"), [["1ELP", "1EMP", "1MLP/HMP 1"]]);
});

t("any case and extra spaces find the code as step 5 writes it", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1mlp/hmp   1; 1cla1"), [["1MLP/HMP 1", "1CLA1"]]);
});

t("a word that is no group code is kept as typed and does not take the next code with it", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1XYZ 1ELP, 1MLP/HMP 2"), [["1XYZ", "1ELP", "1MLP/HMP", "2"]]);
});

t("one code per column: a spaced code in its own cell", () => {
  assert.deepStrictEqual(groups("S1\tAna Lim\t1A\t1MLP/HMP 1\t1ELP", "Student ID\tName\tClass\tGroup 1\tGroup 2"), [["1MLP/HMP 1", "1ELP"]]);
});

console.log(`students_paste: ${n} passed`);
