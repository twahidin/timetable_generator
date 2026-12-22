// Plain-assert tests for static/daychange.js (step 8's Change some days): run with `node tests/daychange.test.js`
const assert = require("assert");
const DayChange = require("../static/daychange.js"), Board = require("../static/board.js");
let n = 0; const t = (name, f) => { f(); n++; };
const F = o => Object.assign({ classes: ["1A"], days: [0], lunch: "off", shift: "lunch", p: "0", by: "1", way: "earlier", note: " Snack Break " }, o);
const esc = s => String(s).replace(/</g, "&lt;");
t("the form as the server takes it", () => {
  assert.deepEqual(DayChange.body(F()), { classes: ["1A"], days: [0], lunch: "off", shift: "lunch", note: "Snack Break" });
  const b = DayChange.body(F({ shift: "from", p: "7", by: "2" })); assert.deepEqual([b.p, b.n], [7, -2]);
  assert.equal(DayChange.body(F({ shift: "from", p: "7", by: "2", way: "later" })).n, 2);
});
t("what is missing is said", () => {
  [F({ classes: [] }), F({ days: [] }), F({ shift: "from", by: "" }), F({ shift: "from", by: "0" }), F({ lunch: "", shift: "", note: " " })].forEach(f => assert.ok(DayChange.body(f).error));
});
t("the answer, escaped", () => {
  const h = DayChange.resultHTML({ texts: ["<b>"], left: ["L"], clashes: [] }, esc); assert.ok(h.includes("&lt;b>") && h.includes("Left as they are") && h.includes("No clashes."));
  assert.ok(DayChange.resultHTML({ texts: ["a"], left: [], clashes: ["x", "y"] }, esc).includes("2 mistakes"));
});
t("a card's note is its first line", () => {
  const c = { classes: ["1A"], rows: [{ subject: "Art", tshorts: ["T"], room: "R" }], note: "Snack Break" }, d = { subjects: { Art: ["Art", 1] } };
  assert.deepEqual(Board.lines(c, d).lines, ["Snack Break", "T", "R"]); delete c.note; assert.deepEqual(Board.lines(c, d).lines, ["T", "R"]);
});
console.log(`${n} checks passed`);
