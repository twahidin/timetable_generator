// Plain-assert tests for the Reason field of Ask for relief and Plan relief: run with `node tests/relief_reasons.test.js`.
// The page's own scripts run in a small stand-in for the browser (tests/dom.js).
const assert = require("assert");
const { open } = require("./dom.js");

const p = open("relief.html", { server: () => ({ status: 200, data: {} }), hash: "" });
p.run("relief-form.js");
const RF = p.window.ReliefForm, box = p.$("#pane-today");
const draw = (idp, reason, text) => { box.innerHTML = RF.reasonField(idp, reason, text); return box; };

draw("ask", "", "");
const options = [...box.querySelectorAll("option")];
assert.strictEqual(options.length, 15, "Choose a reason, then the fourteen");
assert.strictEqual(p.text(options[0]), "Choose a reason");
assert.strictEqual(p.text(options[1]), "EAS Only - Annual Leave");
assert.strictEqual(p.text(options[14]), "Others");
assert.strictEqual(options[14].getAttribute("value"), "Other", "kept as it always was");
assert.ok(!box.querySelector("#askWhy"), "no line to type until Others is chosen");

draw("pl", "Personal - Reservist", "typed before");
assert.ok(!box.querySelector("#plWhy"));
assert.deepStrictEqual([...box.querySelectorAll("option")].filter(o => o.getAttribute("selected") !== null && o.getAttribute("selected") !== undefined).map(o => p.text(o)), ["Personal - Reservist"]);

draw("pl", "Other", 'A "quoted" <b>why</b>');
assert.strictEqual(box.querySelector("#plWhy").getAttribute("value"), 'A "quoted" <b>why</b>');

p.run("relief.js");
const R = p.window.Relief;
assert.strictEqual(R.reason({ reason: "Other", reason_text: "Made up" }), "Made up");
assert.strictEqual(R.reason({ private: true }), "Only their RO and the relief team can see the reason.");
assert.strictEqual(R.cancelledWhy({ by: "x" }), ""); assert.strictEqual(R.cancelledWhy({ by: "x", why: "Made up" }), ": Made up");
console.log("relief reasons: all passed");
