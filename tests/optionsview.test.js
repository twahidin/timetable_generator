const assert = require("assert");
const OptionsView = require("../static/optionsview.js");
let n = 0; const t = (name, f) => { f(); n++; };

/* made-up options, in the shape GET /api/options sends */
const E = (o) => Object.assign({ id: "a1b2c3d4e5f6", name: "No lunch Mon to Wed", kind: "upload", source: "plan.xlsx", by: "Mrs Lim", added_at: "14 Dec 2026, 15:10",
  critical: 0, warnings: 12, left_out: 0, config_id: "v3", has_workbook: true, other_setup: false }, o || {});

t("line: the title, the counts, where it came from and when", () => {
  const l = OptionsView.line(E());
  assert.strictEqual(l.title, "No lunch Mon to Wed");
  assert.strictEqual(l.counts, "0 critical · 12 warnings");
  assert.strictEqual(l.from, "plan.xlsx · added by Mrs Lim, 14 Dec 2026, 3.10 pm");
  assert.strictEqual(l.note, "");
});
t("line: the time is written the school's way (noon, midnight, the morning)", () => {
  assert.ok(OptionsView.line(E({ added_at: "3 Jan 2027, 12:05" })).from.endsWith("3 Jan 2027, 12.05 pm"));
  assert.ok(OptionsView.line(E({ added_at: "3 Jan 2027, 00:05" })).from.endsWith("3 Jan 2027, 12.05 am"));
  assert.ok(OptionsView.line(E({ added_at: "3 Jan 2027, 09:30" })).from.endsWith("3 Jan 2027, 9.30 am"));
  assert.ok(OptionsView.line(E({ added_at: "not a time" })).from.endsWith("added by Mrs Lim, not a time"));
});
t("line: an unreadable timetable says so instead of counts", () => {
  assert.strictEqual(OptionsView.line(E({ critical: null, warnings: null })).counts, "This timetable could not be read.");
  assert.strictEqual(OptionsView.line(E({ critical: 2, warnings: 0 })).counts, "2 critical · 0 warnings");
});
t("line: one lesson left out and three", () => {
  assert.strictEqual(OptionsView.line(E({ left_out: 1 })).note, "1 lesson in Not placed was left out.");
  assert.strictEqual(OptionsView.line(E({ left_out: 3 })).note, "3 lessons in Not placed were left out.");
});
t("line: a draft's note ends with the answers sentence, an upload's does not", () => {
  const d = E({ kind: "draft", source: "The draft on step 8" });
  assert.strictEqual(OptionsView.line(d).note, "Answers given on step 8 are not carried over.");
  assert.strictEqual(OptionsView.line(E({ kind: "draft", left_out: 2 })).note, "2 lessons in Not placed were left out. Answers given on step 8 are not carried over.");
  assert.strictEqual(OptionsView.line(E({ kind: "draft", left_out: 1 })).note, "1 lesson in Not placed was left out. Answers given on step 8 are not carried over.");
  assert.ok(!/Answers given/.test(OptionsView.line(E({ left_out: 2 })).note));
});
t("line: a missing source or person leaves no stray dots", () => {
  assert.strictEqual(OptionsView.line(E({ source: "" })).from, "added by Mrs Lim, 14 Dec 2026, 3.10 pm");
  assert.strictEqual(OptionsView.line(E({ by: "" })).from, "plan.xlsx · added 14 Dec 2026, 3.10 pm");
});

t("defaultName: the file's name without its extension", () => {
  assert.strictEqual(OptionsView.defaultName("Final V1 no lunch.sqlite"), "Final V1 no lunch");
  assert.strictEqual(OptionsView.defaultName("plan.v2.xlsx"), "plan.v2");
  assert.strictEqual(OptionsView.defaultName("noextension"), "noextension");
  assert.strictEqual(OptionsView.defaultName(""), "");
  assert.strictEqual(OptionsView.defaultName(null), "");
});
t("defaultName: cut to 60 characters", () => {
  const long = "x".repeat(90) + ".xlsx", got = OptionsView.defaultName(long);
  assert.strictEqual(got.length, 60); assert.strictEqual(got, "x".repeat(60));
  assert.strictEqual(OptionsView.defaultName("y".repeat(60) + ".db"), "y".repeat(60));
  assert.strictEqual(OptionsView.defaultName("z".repeat(61)), "z".repeat(60));
});

t("workQuestion: the draft is kept and steps 1 to 7 stay", () => {
  assert.strictEqual(OptionsView.workQuestion(E({ other_setup: false })),
    "Make “No lunch Mon to Wed” the draft on step 8? The draft there now is kept as a version. Steps 1 to 7 are not changed.");
});
t("workQuestion: made on another setup says where step 8 will differ", () => {
  assert.strictEqual(OptionsView.workQuestion(E({ other_setup: true })),
    "Make “No lunch Mon to Wed” the draft on step 8? The draft there now is kept as a version. Steps 1 to 7 are not changed. This timetable was made on another setup, so step 8 will list where it differs from steps 1 to 7.");
});

t("compareHref: against the published timetable when there is one", () => {
  const a = E({ id: "aaaaaaaaaaaa" }), b = E({ id: "bbbbbbbbbbbb" });
  assert.strictEqual(OptionsView.compareHref(a, [a, b], true), "/options/compare?a=published&b=o:aaaaaaaaaaaa");
  assert.strictEqual(OptionsView.compareHref(a, [a], true), "/options/compare?a=published&b=o:aaaaaaaaaaaa");
});
t("compareHref: with nothing published, against the next other option", () => {
  const a = E({ id: "aaaaaaaaaaaa" }), b = E({ id: "bbbbbbbbbbbb" }), c = E({ id: "cccccccccccc" });
  assert.strictEqual(OptionsView.compareHref(a, [a, b, c], false), "/options/compare?a=o:bbbbbbbbbbbb&b=o:aaaaaaaaaaaa");
  assert.strictEqual(OptionsView.compareHref(b, [a, b, c], false), "/options/compare?a=o:cccccccccccc&b=o:bbbbbbbbbbbb");
  assert.strictEqual(OptionsView.compareHref(c, [a, b, c], false), "/options/compare?a=o:aaaaaaaaaaaa&b=o:cccccccccccc");
});
t("compareHref: nothing to compare with is an empty string", () => {
  const a = E({ id: "aaaaaaaaaaaa" });
  assert.strictEqual(OptionsView.compareHref(a, [a], false), "");
  assert.strictEqual(OptionsView.compareHref(a, [], false), "");
});

t("nothing it returns is markup: names pass through as they are", () => {
  const l = OptionsView.line(E({ name: "<b>x</b> & \"y\"" }));
  assert.strictEqual(l.title, "<b>x</b> & \"y\"");
});

console.log(n + " optionsview tests passed");
