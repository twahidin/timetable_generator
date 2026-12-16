// Plain-assert tests for static/staffperiods.js (teacher-only periods on step 6): run with `node tests/staffperiods.test.js`
const assert = require("assert");
const SP = require("../static/staffperiods.js");
let n = 0; const t = (name, f) => { f(); n++; };
const school = { start_time: "07:40", period_minutes: 20, periods_per_day: 26 };
const spec = { school, teachers: [{ name: "Mr Arjun Rao", dept: "English" }, { name: "Mr Farhan Aziz", dept: "Mathematics" }, { name: "Ms Mei Ling Koh", dept: "Science", dept2: "English" }] };
const ZONE = { name: "Zone class", all: false, depts: [], teachers: ["Mr Arjun Rao", "Mr Farhan Aziz"], week: "Both", days: ["Tue"], times: ["15:00", "17:30"], place: "Hall" };

t("people and faults agree with the server's", () => {
  assert.deepStrictEqual(SP.people(spec, ZONE), ["Mr Arjun Rao", "Mr Farhan Aziz"]);
  assert.deepStrictEqual(SP.people(spec, { ...ZONE, teachers: [], depts: ["English"] }), ["Mr Arjun Rao", "Ms Mei Ling Koh"]);
  assert.deepStrictEqual(SP.faults(spec, SP.blank()), [{ hard: true, text: "It has no name." }, { hard: true, text: "Nobody is in it." }, { hard: true, text: "It has no day." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, teachers: ["Mr Gone", "Mr Arjun Rao"] }), [{ hard: false, text: "Mr Gone is not on step 4." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, times: ["15:00", "14:00"] }), [{ hard: true, text: "Its To time is not after its From time." }]);
  assert.deepStrictEqual(SP.faults({ teachers: spec.teachers }, null), []);
});
t("every sentence of the faults", () => {
  const long = "x".repeat(61);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, depts: ["Art"] }), [{ hard: false, text: "Department Art has no teacher." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, name: " " }), [{ hard: true, text: "It has no name." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, name: long }), [{ hard: true, text: "Its name is longer than 60 letters." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, place: long }), [{ hard: true, text: "Its place is longer than 60 letters." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, teachers: [] }), [{ hard: true, text: "Nobody is in it." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, days: [" "] }), [{ hard: true, text: "It has no day." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, times: ["15:00", "x"] }), [{ hard: true, text: "Its From and To times are not times." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, times: ["٣:00", "17:30"] }), [{ hard: true, text: "Its From and To times are not times." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, teachers: "Mr Arjun Rao", days: null }), [{ hard: true, text: "Nobody is in it." }, { hard: true, text: "It has no day." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, teachers: ["Mr Gone"], depts: ["Art"], name: "" }).map(f => f.text),
    ["Mr Gone is not on step 4.", "Department Art has no teacher.", "It has no name.", "Nobody is in it."]);
});
t("the lines under a row", () => {
  assert.strictEqual(SP.whoLine(spec, ZONE), "");
  assert.strictEqual(SP.whoLine(spec, { ...ZONE, all: true }), "3 teachers now. A new teacher is included.");
  assert.strictEqual(SP.whoLine(spec, { ...ZONE, teachers: [], depts: ["English"] }), "2 teachers now.");
  assert.strictEqual(SP.whoLine(spec, { ...ZONE, teachers: [], depts: ["Mathematics"] }), "1 teacher now.");
  assert.strictEqual(SP.blocksLine(school, ZONE), "blocks periods 22 to 25 · after the last period (4.20 pm)");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["14:20", "15:20"] }), "blocks periods 20 to 22");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["15:00", "15:20"] }), "blocks period 22");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["17:00", "18:00"] }), "after the last period (4.20 pm): it blocks no lesson");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["07:00", "08:00"] }), "blocks period 0 · before the first period (7.40 am)");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["06:00", "07:20"] }), "before the first period (7.40 am): it blocks no lesson");
  assert.strictEqual(SP.blocksLine(school, { ...ZONE, times: ["", "x"] }), "");
});
t("what can still be added", () => {
  assert.deepStrictEqual(SP.options(spec, ZONE), { all: true, depts: ["English", "Mathematics", "Science"], teachers: ["Ms Mei Ling Koh"] });
  assert.deepStrictEqual(SP.options(spec, { ...ZONE, all: true }), { all: false, depts: [], teachers: [] });
});
t("weekdays are read by their first three letters", () => {
  assert.deepStrictEqual(["Tuesday", "tues", " THU ", "Mon", "Sat", "x", "", null, 3].map(SP.day), ["Tue", "Tue", "Thu", "Mon", null, null, null, null, null]);
  assert.deepStrictEqual(SP.days({ days: ["Thursday", "tues", "Tue", "Sat", " "] }), ["Tue", "Thu"]);
  assert.deepStrictEqual(SP.days({ days: "Tue" }), []);
  assert.deepStrictEqual(SP.days(null), []);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, days: ["Tuesday", "Tue", "Sat"] }), [{ hard: false, text: "Sat is not a weekday." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, days: ["Sat"] }), [{ hard: false, text: "Sat is not a weekday." }, { hard: true, text: "It has no day." }]);
  assert.deepStrictEqual(SP.faults(spec, { ...ZONE, teachers: ["Mr Gone"], days: ["x"], name: "" }).map(f => f.text),
    ["Mr Gone is not on step 4.", "x is not a weekday.", "It has no name.", "Nobody is in it.", "It has no day."]);
});
t("Personal Time rows are told apart as the server does", () => {
  const r = { name: "Personal Time", all: false, depts: [], teachers: ["Mr Arjun Rao"], week: "Both", days: ["Mon"], times: ["10:40", "11:40"], place: "" };
  assert.strictEqual(SP.isPersonal(r), true);
  assert.strictEqual(SP.isPersonal({ ...r, name: "  Personal Time " }), true);
  [{ all: true }, { depts: ["English"] }, { teachers: ["Mr Arjun Rao", "Mr Farhan Aziz"] }, { teachers: [] }, { teachers: [3] }, { name: "Zone class" }, { name: "personal time" }, { name: 5 }].forEach(o => assert.strictEqual(SP.isPersonal({ ...r, ...o }), false, JSON.stringify(o)));
  [null, undefined, "x", [], 3].forEach(x => assert.strictEqual(SP.isPersonal(x), false));
  assert.deepStrictEqual(SP.split([ZONE, r, { ...r, name: "Staff meeting" }, { ...r, teachers: ["Mr Farhan Aziz"] }]), { own: [0, 2], personal: [1, 3] });
  assert.deepStrictEqual(SP.split(null), { own: [], personal: [] });
});
t("the card, the folded line and the mode labels", () => {
  assert.strictEqual(SP.cardText(0, 0, 0), "");
  assert.strictEqual(SP.cardText(98, 5, 0), "98 teachers \u00b7 at most 5 away together");
  assert.strictEqual(SP.cardText(98, 5, 7), "98 teachers \u00b7 7 now fall on a lesson");
  assert.strictEqual(SP.cardText(1, 1, 1), "1 teacher \u00b7 1 now falls on a lesson");
  assert.strictEqual(SP.cardText(1, 1, 0), "1 teacher \u00b7 at most 1 away together");
  assert.strictEqual(SP.cardText(98, 0, 0, true), "98 teachers", "no timetable: the count alone");
  assert.strictEqual(SP.cardText(1, 0, 0, true), "1 teacher");
  assert.strictEqual(SP.cardText(0, 0, 0, true), "");
  assert.strictEqual(SP.groupLine(98), "Personal Time \u00b7 98 teachers");
  assert.strictEqual(SP.groupLine(1), "Personal Time \u00b7 1 teacher");
  assert.deepStrictEqual(SP.modeLabels(7, 3, 98), ["Only the teachers whose hour must move", "Also the 3 teachers with no hour", "Everyone afresh (replaces all 98, also those changed by hand)"]);
  assert.deepStrictEqual(SP.modeLabels(1, 1, 1), ["Only the teachers whose hour must move", "Also the 1 teacher with no hour", "Everyone afresh (replaces all 1, also those changed by hand)"]);
});
t("the panel's lines", () => {
  const stats = { teachers: 98, with_hour: 98, same_slot: 98, most_together: 5, free_now: 27, free_after: 23, tightest: { day: "Even Tue", time: "08:00" }, by_day: { Mon: 22, Tue: 24, Wed: 24, Thu: 19, Fri: 9 }, changed: 0 };
  const src = { kind: "draft", text: "the draft on step 8 (uploaded 15 Dec 2026, 4.02 pm)" };
  assert.strictEqual(SP.sourceLine(src), "Personal Time: choosing from the draft on step 8 (uploaded 15 Dec 2026, 4.02 pm)");
  assert.deepStrictEqual(SP.statLines(stats, src, 0), [["Teachers given an hour", "98 of 98"], ["Same day and time in both weeks", "98"], ["Most teachers away together", "5"],
    ["Fewest teachers free in a period", "27 now \u2192 23 with Personal Time (Even Tue, 8.00)"], ["By day", "Mon 22 \u00b7 Tue 24 \u00b7 Wed 24 \u00b7 Thu 19 \u00b7 Fri 9"]]);
  const lines = SP.statLines({ ...stats, tightest: null }, src, 12);
  assert.strictEqual(lines[3][1], "27 now \u2192 23 with Personal Time");
  assert.deepStrictEqual(lines[5], ["", "12 lessons are not placed yet: their teachers' hours may clash once they are placed."]);
  assert.strictEqual(lines.length, 6);
  assert.strictEqual(SP.statLines(stats, src, 1)[5][1], "1 lesson is not placed yet: its teacher's hour may clash once it is placed.");
});
t("one line for a new hour or a changed one", () => {
  assert.strictEqual(SP.changeLine({ teacher: "A", week: "Both", day: "Mon", times: ["10:40", "11:40"], id: null, was: null }), "Mon 10.40\u201311.40");
  assert.strictEqual(SP.changeLine({ teacher: "A", week: "Both", day: "Thu", times: ["12:40", "13:40"], id: "r1", was: { week: "Both", days: ["Tue"], times: ["08:00", "09:00"] } }), "Tue 8.00\u20139.00 \u2192 Thu 12.40\u20131.40");
  assert.strictEqual(SP.changeLine({ day: "Fri", times: ["00:00", "01:00"], id: "r1", was: { days: [], times: [] } }), "Fri 12.00\u20131.00");
  assert.strictEqual(SP.changeLine({ day: "Mon", times: ["12:30", "13:30"], id: "r1", was: { week: "Both", days: ["Mon", "Tue"], times: ["12:30", "13:30"] } }), "Mon, Tue 12.30\u20131.30 \u2192 Mon 12.30\u20131.30");
  assert.strictEqual(SP.changeLine({ week: "Odd", day: "Tue", times: ["09:00", "10:00"], id: "r1", was: { week: "Even", days: ["Mon"], times: ["08:00", "09:00"] } }), "Even Mon 8.00\u20139.00 \u2192 Odd Tue 9.00\u201310.00", "each side has its own week");
  assert.strictEqual(SP.changeLine({ week: "Even", day: "Wed", times: ["10:40", "11:40"], id: null, was: null }), "Even Wed 10.40\u201311.40");
  assert.strictEqual(SP.changeLine({ week: "Both", day: "Thu", times: ["09:00", "10:00"], id: "r1", was: { week: "Odd", days: ["Thu"], times: ["09:00", "10:00"] } }), "Odd Thu 9.00\u201310.00 \u2192 Thu 9.00\u201310.00");
});
t("teachers counted once, and the lines for no hour, a gone teacher and Remove all", () => {
  const r = { name: "Personal Time", all: false, depts: [], teachers: ["Mr Arjun Rao"], week: "Odd", days: ["Mon"], times: ["10:40", "11:40"], place: "" };
  assert.deepStrictEqual(SP.owners([r, { ...r, week: "Even" }, { ...r, teachers: [" Mr Farhan Aziz "] }, ZONE, null]), ["Mr Arjun Rao", "Mr Farhan Aziz"]);
  assert.deepStrictEqual(SP.owners(undefined), []);
  assert.strictEqual(SP.clashCount([{ id: "a", teacher: "X", why: "lesson" }, { id: "b", teacher: "X", why: "lesson" }, { id: "c", teacher: "Y", why: "not on step 4" }]), 2);
  assert.strictEqual(SP.clashCount(null), 0);
  assert.strictEqual(SP.noneLine([]), "");
  assert.strictEqual(SP.noneLine(["Ms A", "Mr B", "Ms C"]), "3 teachers could not be given an hour: Ms A, Mr B, Ms C.");
  assert.strictEqual(SP.noneLine(["Ms A"]), "1 teacher could not be given an hour: Ms A.");
  assert.strictEqual(SP.goneLine(0), "");
  assert.strictEqual(SP.goneLine(1), "1 row names a teacher who is no longer on step 4");
  assert.strictEqual(SP.goneLine(2), "2 rows name teachers who are no longer on step 4");
  assert.strictEqual(SP.removeAsk(98), "Remove Personal Time for 98 teachers?");
  assert.strictEqual(SP.removeAsk(1), "Remove Personal Time for 1 teacher?");
});
t("the Never on line and the Save label", () => {
  assert.strictEqual(SP.neverLine(["Even Fri"]), "Never on Even Fri");
  assert.strictEqual(SP.neverLine(["Odd Mon", "Even Fri"]), "Never on Odd Mon, Even Fri");
  assert.strictEqual(SP.neverLine([]), "");
  assert.strictEqual(SP.neverLine(null), "");
  assert.strictEqual(SP.neverLine("Fri"), "");
  assert.strictEqual(SP.saveLabel([{ teacher: "A" }], false), "Save these hours");
  assert.strictEqual(SP.saveLabel(2, true), "Save these hours");
  assert.strictEqual(SP.saveLabel([], true), "Save");
  assert.strictEqual(SP.saveLabel(0, true), "Save");
  assert.strictEqual(SP.saveLabel([], false), "");
  assert.strictEqual(SP.saveLabel(0, false), "");
  assert.strictEqual(SP.saveLabel(undefined, undefined), "");
});
console.log(`${n} cases passed`);
