// Plain-assert tests for static/names.js (a name used on two rows of step 1, 2 or 4): run with `node tests/names.test.js`
// The twin of tests/test_names_twice.py: the same setups and the same expected words, so the page and the server say the same thing.
const assert = require("assert");
const Names = require("../static/names.js");
let n = 0; const t = (name, f) => { f(); n++; };

const twoRoomsSchool = () => ({
  venues: [{ room: "Lab A", building: "Block C", floor: "1", capacity: 40 },
           { room: " lab  a ", building: "Block C", floor: "4", capacity: 44 },
           { room: "Lab B", building: "Block C", floor: "1", capacity: 40 }],
  classes: [{ class: "1A", level: "Sec 1" }, { class: "1B", level: "Sec 1" }],
  teachers: [{ name: "Mr Lim", dept: "Science" }, { name: "Ms Ong", dept: "Maths" }]
});
const TWO_ROOMS = { list: "venues", rows: [0, 1], name: "Lab A", text: "Lab A is on 2 rows of step 1 (Venues): Block C level 1, 40 seats; Block C level 4, 44 seats. Each room needs its own name: rename or delete all but one." };

t("two_rooms", () => { assert.deepStrictEqual(Names.twice(twoRoomsSchool()), [TWO_ROOMS]); });

t("three_rows_one_line", () => {
  const sp = twoRoomsSchool();
  sp.classes = ["Sec 1", "Sec 2", "Sec 3"].map(lv => ({ class: "1A", level: lv })).concat([{ class: "1B", level: "Sec 1" }]);
  const got = Names.twice(sp).filter(x => x.list === "classes");
  assert.deepStrictEqual(got, [{ list: "classes", rows: [0, 1, 2], name: "1A", text: "1A is on 3 rows of step 2 (Classes): Sec 1; Sec 2; Sec 3. Each class needs its own name: rename or delete all but one." }]);
});

t("teachers_by_department", () => {
  const sp = twoRoomsSchool();
  sp.teachers = [{ name: "Mr Tan", dept: "Science" }, { name: "mr  tan", dept: "Maths" }, { name: "Ms Ong", dept: "Maths" }];
  const got = Names.twice(sp).filter(x => x.list === "teachers");
  assert.strictEqual(got.length, 1);
  assert.deepStrictEqual(got[0].rows, [0, 1]); assert.strictEqual(got[0].name, "Mr Tan");
  assert.ok(got[0].text.endsWith("step 4 (Teachers): Science; Maths. Each teacher needs its own name: rename or delete all but one."), got[0].text);
});

t("blank_and_missing_parts", () => {
  const where = (...rows) => Names.twice({ venues: rows })[0].text.split("(Venues): ")[1].split(". Each")[0];
  assert.strictEqual(where({ room: "X" }, { room: "X" }), "row 1; row 2");
  assert.strictEqual(where({ room: "X", capacity: "0" }, { room: "X", capacity: "40.0" }), "row 1; row 2");
  assert.strictEqual(where({ room: "X", capacity: null }, { room: "X", building: "Block D" }), "row 1; Block D");
  assert.strictEqual(where({ room: "X", capacity: " 30 " }, { room: "X", floor: "2" }), "30 seats; level 2");
});

t("blank_names_never_count", () => {
  assert.deepStrictEqual(Names.twice({ venues: [{ room: "" }, { room: "  " }, { room: "" }] }), []);
  assert.deepStrictEqual(Names.twice({}), []);
});

t("clean_setup_is_clean", () => {
  const sp = twoRoomsSchool(); sp.venues.splice(1, 1);
  assert.deepStrictEqual(Names.twice(sp), []);
});

t("order_venues_classes_teachers_and_not_arrays", () => {
  const sp = { teachers: [{ name: "A" }, { name: "a" }], classes: [{ class: "Z" }, { class: "Z" }], venues: [{ room: "R" }, { room: "r" }, null] };
  assert.deepStrictEqual(Names.twice(sp).map(x => x.list), ["venues", "classes", "teachers"]);
  assert.deepStrictEqual(Names.twice({ venues: "x", classes: null }), []);
});

t("floats_and_booleans_read_as_the_server_reads_them", () => {
  const got = Names.twice({ venues: [{ room: "X", capacity: 40.0, floor: 2.0 }, { room: "x", capacity: 44, building: true }] });
  assert.deepStrictEqual(got, [{ list: "venues", rows: [0, 1], name: "X", text: "X is on 2 rows of step 1 (Venues): level 2, 40 seats; 44 seats. Each room needs its own name: rename or delete all but one." }]);
  assert.deepStrictEqual(Names.twice({ venues: [{ room: true }, { room: true }, { room: false }] }), []);
});

console.log(n + " cases passed");
