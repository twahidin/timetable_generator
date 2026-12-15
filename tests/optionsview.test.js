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

/* made-up weeks, in the shape GET /api/options/week sends: times in minutes of the day */
const cell = (d, m0, m1, kind, title) => ({ d, m0, m1, kind: kind || "lesson", title: title || "EL", detail: "" });
const W = (days, cells) => ({ days, cells });
const A = W(["Mon", "Tue"], [cell(0, 450, 510), cell(0, 780, 810), cell(1, 480, 540)]);                   // 7.30 to 1.30
const B = W(["Mon", "Tue"], [cell(0, 450, 510), cell(0, 860, 920), cell(1, 480, 540)]);                   // 7.30 to 3.20

t("scale: the earliest start and the latest end of either week", () => {
  assert.deepStrictEqual(OptionsView.scale(A, B), { from: 450, to: 920 });
  assert.deepStrictEqual(OptionsView.scale(B, A), { from: 450, to: 920 });
});
t("scale: a week that is not there is skipped", () => {
  assert.deepStrictEqual(OptionsView.scale(null, A), { from: 450, to: 810 });
  assert.deepStrictEqual(OptionsView.scale(A, null), { from: 450, to: 810 });
});
t("scale: a break and a teacher-only period count too; two weeks with no cells have no scale", () => {
  assert.deepStrictEqual(OptionsView.scale(W(["Mon"], [cell(0, 540, 600), cell(0, 420, 450, "break", "Assembly"), cell(0, 600, 1000, "staff", "Meeting")]), null), { from: 420, to: 1000 });
  assert.strictEqual(OptionsView.scale(null, null), null);
  assert.strictEqual(OptionsView.scale(W(["Mon"], []), W(["Mon"], [])), null);
});
t("ends: the last lesson of each day, written the school's way", () => {
  assert.deepStrictEqual(OptionsView.ends(W(["Mon", "Tue"], [cell(0, 450, 510), cell(0, 780, 880), cell(1, 480, 540)])), [{ day: "Mon", text: "Mon ends 2.40 pm" }, { day: "Tue", text: "Tue ends 9.00 am" }]);
});
t("ends: a day with only a break is left out, and a break never counts", () => {
  const w = W(["Mon", "Tue", "Wed"], [cell(0, 450, 540, "break", "Assembly"), cell(1, 450, 510), cell(1, 600, 1000, "break", "Lunch")]);
  assert.deepStrictEqual(OptionsView.ends(w), [{ day: "Tue", text: "Tue ends 8.30 am" }]);
});
t("ends: a teacher-only period that ends after the last lesson counts", () => {
  const w = W(["Mon"], [cell(0, 450, 780), cell(0, 780, 900, "staff", "Staff meeting")]);
  assert.deepStrictEqual(OptionsView.ends(w), [{ day: "Mon", text: "Mon ends 3.00 pm" }]);
  assert.deepStrictEqual(OptionsView.ends(null), []);
});
t("clock: noon, midnight and the morning", () => {
  assert.strictEqual(OptionsView.clock(720), "12.00 pm"); assert.strictEqual(OptionsView.clock(0), "12.00 am"); assert.strictEqual(OptionsView.clock(450), "7.30 am"); assert.strictEqual(OptionsView.clock(965), "4.05 pm");
});
t("address: each value is escaped, so a name with & and spaces comes back whole", () => {
  const u = OptionsView.address({ a: "published", b: "o:a1b2c3d4e5f6", view: "teacher", name: "Tan & Lim, Mr" });
  assert.strictEqual(u, "/options/compare?a=published&b=o%3Aa1b2c3d4e5f6&view=teacher&name=Tan%20%26%20Lim%2C%20Mr");
  const q = new URLSearchParams(u.split("?")[1]); assert.strictEqual(q.get("name"), "Tan & Lim, Mr"); assert.strictEqual(q.get("b"), "o:a1b2c3d4e5f6");
  assert.strictEqual(OptionsView.address({ a: "x" }), "/options/compare?a=x&b=&view=class&name=");
});

t("lanes: a single cell is one lane", () => {
  assert.deepStrictEqual(OptionsView.lanes([cell(0, 450, 510)]), { count: 1, items: [{ lane: 0 }] });
  assert.deepStrictEqual(OptionsView.lanes([]), { count: 1, items: [] });
});
t("lanes: two cells that overlap in time take two lanes", () => {
  const r = OptionsView.lanes([cell(0, 450, 510), cell(0, 480, 540)]);
  assert.strictEqual(r.count, 2); assert.deepStrictEqual(r.items.map(i => i.lane), [0, 1]);
});
t("lanes: touching cells (one ends when the next starts) do not overlap", () => {
  const r = OptionsView.lanes([cell(0, 450, 480), cell(0, 480, 510), cell(0, 510, 540)]);
  assert.strictEqual(r.count, 1); assert.deepStrictEqual(r.items.map(i => i.lane), [0, 0, 0]);
});
t("lanes: a third cell that fits back goes into lane 0; items follow the order given", () => {
  const cs = [cell(0, 540, 600), cell(0, 450, 540), cell(0, 450, 510)];   // not in time order
  const r = OptionsView.lanes(cs);
  assert.strictEqual(r.count, 2);
  assert.deepStrictEqual(r.items.map(i => i.lane), [0, 0, 1]);
  const r2 = OptionsView.lanes([cell(0, 450, 540), cell(0, 450, 510), cell(0, 510, 570)]);   // the short one frees lane 1 for the third
  assert.deepStrictEqual(r2.items.map(i => i.lane), [0, 1, 1]); assert.strictEqual(r2.count, 2);
});
t("lanes: a break spans the row and takes no lane; a teacher-only period over a lesson does", () => {
  const r = OptionsView.lanes([cell(0, 450, 540, "break", "Recess"), cell(0, 450, 510), cell(0, 450, 510, "staff", "Meeting")]);
  assert.strictEqual(r.count, 2); assert.deepStrictEqual(r.items, [{ lane: null }, { lane: 0 }, { lane: 1 }]);
  assert.strictEqual(OptionsView.lanes([cell(0, 450, 540, "break", "Recess")]).count, 1);
});
t("lanes: the day's count is the most lanes any run of overlapping cells needs", () => {
  const r = OptionsView.lanes([cell(0, 450, 510), cell(0, 450, 510), cell(0, 450, 510), cell(0, 600, 660)]);
  assert.strictEqual(r.count, 3); assert.deepStrictEqual(r.items.map(i => i.lane), [0, 1, 2, 0]);
});
t("rowHeight: grows with the lanes and never goes under a readable minimum per lane", () => {
  assert.strictEqual(OptionsView.rowHeight(1), 42); assert.strictEqual(OptionsView.rowHeight(2), 50); assert.strictEqual(OptionsView.rowHeight(4), 94);
});

t("dropped: nothing extra when every lesson came across, else how many did not and why", () => {
  assert.strictEqual(OptionsView.dropped(0), "");
  assert.strictEqual(OptionsView.dropped(undefined), "");
  assert.strictEqual(OptionsView.dropped(1), "Made the draft. 1 lesson did not come across: its day or period is not in steps 1 to 7.");
  assert.strictEqual(OptionsView.dropped(7), "Made the draft. 7 lessons did not come across: their days or periods are not in steps 1 to 7.");
});

console.log(n + " optionsview tests passed");
