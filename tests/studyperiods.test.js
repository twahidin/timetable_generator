// Plain-assert tests for static/studyperiods.js (study periods on step 6): run with `node tests/studyperiods.test.js`
const assert = require("assert");
const SP = require("../static/studyperiods.js");
let n = 0; const t = (name, f) => { f(); n++; };
const school = { start_time: "07:40", period_minutes: 20, periods_per_day: 26 };
const spec = { school, classes: [{ class: "1A" }, { class: "1B" }, { class: "1C" }] };
const codes = [{ code: "1EN1", classes: ["1A", "1B"] }, { code: "1EN2", classes: ["1A"] }, { code: "1MA1", classes: ["1C"] }, { code: "1SC1", classes: ["1B"] }];
const ROW = { name: "Self-study", classes: ["1A"], groups: [], week: "Both", days: ["Tue"], times: ["09:40", "10:40"] };
const faults = (o, s) => SP.faults(s || spec, { ...ROW, ...o }, codes);
const hard = text => [{ hard: true, text }], soft = text => [{ hard: false, text }];

t("blank", () => {
  assert.deepStrictEqual(SP.blank(), { name: "Self-study", classes: [], groups: [], week: "Both", days: [], times: ["09:40", "10:40"] });
  assert.notStrictEqual(SP.blank().classes, SP.blank().classes);
  assert.deepStrictEqual(SP.faults(spec, SP.blank(), codes), [{ hard: true, text: "No class is in it." }, { hard: true, text: "It has no day." }]);
});
t("a row with nothing wrong", () => {
  assert.deepStrictEqual(faults({}), []);
  assert.deepStrictEqual(faults({ groups: ["1EN1"] }), []);
});
t("every sentence of the faults", () => {
  assert.deepStrictEqual(faults({ classes: ["1A", "9Z"] }), soft("9Z is not on step 2."));
  assert.deepStrictEqual(faults({ days: ["Tue", "Sat"] }), soft("Sat is not a weekday."));
  assert.deepStrictEqual(faults({ groups: ["1EN1", "9XX1"] }), soft("9XX1 is not a teaching group on step 5."));
  assert.deepStrictEqual(faults({ name: " " }), hard("It has no name."));
  assert.deepStrictEqual(faults({ name: "x".repeat(61) }), hard("Its name is longer than 60 letters."));
  assert.deepStrictEqual(faults({ classes: [] }), hard("No class is in it."));
  assert.deepStrictEqual(faults({ classes: ["9Z"] }), [...soft("9Z is not on step 2."), ...hard("No class is in it.")]);
  assert.deepStrictEqual(faults({ days: [] }), hard("It has no day."));
  assert.deepStrictEqual(faults({ times: ["x", null] }), hard("Its From and To times are not times."));
  assert.deepStrictEqual(faults({ times: ["09:40"] }), hard("Its From and To times are not times."));
  assert.deepStrictEqual(faults({ times: ["10:40", "10:40"] }), hard("Its To time is not after its From time."));
  assert.deepStrictEqual(faults({ times: ["06:00", "07:40"] }), hard("It is outside the school day."));
  assert.deepStrictEqual(faults({ times: ["16:20", "17:00"] }), hard("It is outside the school day."));
  assert.deepStrictEqual(faults({ times: ["07:00", "08:00"] }), []);
  assert.deepStrictEqual(faults({ times: ["06:00", "07:00"] }, { ...spec, school: {} }), []);
});
t("a group that none of the row's classes has", () => {
  const none = x => soft(x + " is not in any of these classes.");
  assert.deepStrictEqual(faults({ groups: ["1EN1", "1MA1", "9XX1", "1SC1"] }), [...none("1MA1"), ...soft("9XX1 is not a teaching group on step 5."), ...none("1SC1")]);
  assert.deepStrictEqual(faults({ classes: ["1A", "1C"], groups: ["1MA1"] }), []);
  assert.deepStrictEqual(faults({ classes: ["9Z"], groups: ["1MA1"] }), [...soft("9Z is not on step 2."), ...hard("No class is in it.")]);
  const twice = [...codes, { code: "1MA1", classes: ["1A"] }];   // a code on two step 5 rows: either one's classes count
  assert.deepStrictEqual(SP.faults(spec, { ...ROW, groups: ["1MA1"] }, twice), []);
});
t("the name is counted trimmed", () => {
  assert.deepStrictEqual(faults({ name: "x".repeat(60) + " " }), []);
  assert.deepStrictEqual(faults({ name: " " + "x".repeat(61) }), hard("Its name is longer than 60 letters."));
});
t("options for two chosen classes", () => {
  assert.deepStrictEqual(SP.options(spec, { ...ROW, classes: ["1A", "1B"], groups: ["1EN1"] }, codes), { classes: ["1C"], groups: ["1EN2", "1SC1"] });
  assert.deepStrictEqual(SP.options(spec, SP.blank(), codes), { classes: ["1A", "1B", "1C"], groups: [] });
  const twice = [...codes, { code: "1MA1", classes: ["1A"] }];   // a code on two step 5 rows is offered once
  assert.deepStrictEqual(SP.options(spec, ROW, twice).groups, ["1EN1", "1EN2", "1MA1"]);
});
t("a missing or broken list", () => {
  assert.deepStrictEqual(SP.faults(spec, null, codes), []);
  assert.deepStrictEqual(SP.faults({}, {}, undefined).map(f => f.text), ["It has no name.", "No class is in it.", "It has no day.", "Its From and To times are not times."]);
  assert.deepStrictEqual(SP.faults(spec, { name: "A", classes: "1A", groups: 3, days: "Tue", times: null }, null).map(f => f.text), ["No class is in it.", "It has no day.", "Its From and To times are not times."]);
  assert.deepStrictEqual(SP.options({}, null, undefined), { classes: [], groups: [] });
  assert.deepStrictEqual(SP.options({ classes: "x" }, { classes: 1 }, [null]), { classes: [], groups: [] });
});
t("days in weekday order", () => assert.deepStrictEqual(SP.days({ days: ["thursday", "Tue", "Sat"] }), ["Tue", "Thu"]));

// app.js, lifted as written: the teaching groups it gives this module, and what it says before codes renumber
const src = require("fs").readFileSync(require("path").join(__dirname, "../static/app.js"), "utf8");
const line = name => { const m = src.match(new RegExp("^const " + name + " = .*$", "m")); assert.ok(m, name + " not found in static/app.js"); return m[0]; };
const block = head => { const at = src.indexOf("\n" + head + "("); assert.ok(at >= 0, head + " not found in static/app.js"); return src.slice(at + 1, src.indexOf("\n}\n", at) + 2); };
t("studyCodes: trimmed, without whole-class rows and rows with no subject", () => {
  const S = { spec: { lessons: [{ classes: ["1A"] }, { classes: ["1A"] }, { classes: ["1B"] }, {}, { classes: ["1A"] }] } };
  const info = [{ code: " 1EN1 " }, { code: "Entire Class" }, { code: "1??1" }, { code: "" }, { code: "  " }];
  assert.deepStrictEqual(new Function("S", line("studyCodes") + "\nreturn studyCodes;")(S)(info), [{ code: "1EN1", classes: ["1A"] }]);
});
t("renumbered codes that study periods name are said before the move, not in the toast after", () => {
  let asked = "";
  const f = new Function("confirm", "listing", [line("renumbered"), line("describeShift"), block("function askShift"), line("shiftNote"), "return { askShift, shiftNote };"].join("\n"))(q => { asked = q; return false; }, xs => xs.join(", "));
  const sh = o => ({ changes: [["l2", "1EN2", "1EN1"]], students: 0, rules: 0, study: 0, ...o });
  assert.strictEqual(f.askShift(sh({ study: 1 })), false);
  assert.strictEqual(asked, "This changes 1 group code: 1EN2 → 1EN1. 1 study period on step 6 names the old codes. Go on?");
  f.askShift(sh({ rules: 1, study: 2 }));
  assert.strictEqual(asked, "This changes 1 group code: 1EN2 → 1EN1. 1 rule on step 6 names the old codes, and 2 study periods on step 6 name the old codes. Go on?");
  assert.strictEqual(f.shiftNote(sh({ study: 1 })), "");
  assert.strictEqual(f.shiftNote(sh({})), " Codes changed: 1EN2 → 1EN1.");
  asked = ""; assert.strictEqual(f.askShift(sh({})), true); assert.strictEqual(asked, "");
});
t("chips are drawn for the text entries only", () => {
  const text = new Function(line("textEntries") + "\nreturn textEntries;")();
  assert.deepStrictEqual(text(["1A", 7, null, "", " ", { a: 1 }, "1B"]), ["1A", "1B"]);
  assert.deepStrictEqual(text("1A"), []);
});

console.log(`${n} studyperiods tests passed`);
