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

console.log(`${n} studyperiods tests passed`);
