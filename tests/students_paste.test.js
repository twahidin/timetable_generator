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

const SENT = "Zyxwvqponm";
t("a Name column is left out: no student has a name, and the count says how many were left", () => {
  const r = readStudents("ID\tName\tClass\tGroups\nS1\tAna " + SENT + "\t1A\t1ELP\nS2\tBen Koh\t1B\t1EMP");
  assert.ok(!r.error, r.error);
  assert.strictEqual(r.left_out_names, 2);
  r.students.forEach(s => assert.ok(!("name" in s), "a student has a name key: " + JSON.stringify(s)));
  assert.ok(!JSON.stringify(r).includes(SENT), "the sentinel name is in what was read");
  assert.deepStrictEqual(r.students.map(s => s.id), ["S1", "S2"]);
  assert.deepStrictEqual(r.issues, []);
});

t("no Name column: nothing was left out", () => {
  const r = readStudents("Student ID\tClass\tGroups\nS1\t1A\t1ELP");
  assert.strictEqual(r.left_out_names, 0); assert.deepStrictEqual(r.students.map(s => s.id), ["S1"]);
});

t("no ID column: every row has the issue and no ID is made up", () => {
  const r = readStudents("Name\tClass\tGroups\nAna Lim\t1A\t1ELP\nBen Koh\t1B\t1EMP");
  assert.ok(!r.error, r.error);
  assert.deepStrictEqual(r.issues, ["Row 1: no Student ID.", "Row 2: no Student ID."]);
  r.students.forEach(s => { assert.ok(!s.id, "an ID was made up: " + s.id); assert.ok(!("name" in s)); });
});

t("a row with an empty ID cell has the issue; the others do not", () => {
  const r = readStudents("Student ID\tClass\tGroups\nS1\t1A\t1ELP\n\t1A\t1EMP");
  assert.deepStrictEqual(r.issues, ["Row 2: no Student ID."]);
});

t("no header row naming the columns: nothing is read, the first row must name them", () => {
  const MSG = "The first row must name the columns, and one must be Student ID.";
  for (const first of ["S001, 1A, 1ELP", SENT + ", 1A, 1ELP"]) {
    const r = readStudents(first + "\nS002, 1B, 1EMP");
    assert.strictEqual(r.error, MSG); assert.ok(!r.students);
  }
});

// stuApply: the line about names left out describes only the paste just read
const stuApply = (() => {
  const S = { spec: { students: [] }, stu: {} }, els = { "#stuMsg": { textContent: "" }, "#stuPaste": { value: "" } }, toasts = [];
  const f = new Function("S", "$", "toast", "confirm", "readStudents", "pubHasStudents", "unpick", "save", "render", "stuKey", "PUB_KEEPS", "PUB_REPLACE",
    block("function stuApply") + "\nreturn stuApply;")(S, q => els[q], m => toasts.push(m), () => true, readStudents, () => false, () => {}, () => {}, () => {}, s => s.id, "", "");
  return { run: (mode, text) => { els["#stuPaste"].value = text; f(mode); return els["#stuMsg"].textContent; }, S, toasts };
})();
t("the names line shows after a paste that had names, and is gone after a refused paste", () => {
  assert.strictEqual(stuApply.run("replace", "ID\tName\tClass\tGroups\nS1\tAna Lim\t1A\t1ELP"), "Names were left out: the site reads them from the Google Sheet.");
  assert.strictEqual(stuApply.run("replace", "S1, 1A, 1ELP\nS2, 1B, 1EMP"), "");   /* no header row */
  assert.strictEqual(stuApply.run("replace", "ID\tName\tClass\tGroups\nS1\tAna Lim\t1A\t1ELP"), "Names were left out: the site reads them from the Google Sheet.");
  assert.strictEqual(stuApply.run("replace", "Name\tClass\tGroups\nAna Lim\t1A\t1ELP"), "");   /* a row with no ID */
  assert.strictEqual(stuApply.run("replace", "ID\tClass\tGroups\nS1\t1A\t1ELP"), "");   /* a paste with no names */
});

console.log(`students_paste: ${n} passed`);
