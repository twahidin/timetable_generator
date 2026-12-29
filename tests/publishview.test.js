// Plain-assert tests for static/publishview.js (what publishing shows, as HTML text): run with `node tests/publishview.test.js`
const assert = require("assert");
const V = require("../static/publishview.js");

/* ---- the draft to publish */
const j = { school: "Test School", timetable: "2027", lessons: 2, classes: 1, teachers: 1, students: 0, config_state: "same", config_id: "c1", setup_version: "v1",
  warnings: [{ key: "a|1", crit: "room", kind: "room", group: "g", text: "Room <1> twice", strength: "Must", where: { cls: "1A" } }], critical: 1, fixes: [] };
const o = { published: { at: "24 Dec 2026, 10:15" }, pairs: [], picks: {}, stepBtn: w => `<button data-k="${V.esc(w.key)}">x</button>`, hold: "", after: "" };
const off = h => /id="pbPublish" disabled/.test(h);
let h = V.draftHTML(j, o);
assert.ok(h.includes("Critical mistakes · 1") && h.includes("Room &lt;1&gt; twice") && h.includes('data-k="a|1"'));
assert.ok(off(h) && h.includes("1 critical mistake to settle on step 8 first."));
const clean = Object.assign({}, j, { warnings: [], critical: 0 }), HOLD = "Save your changes on this page first.";
h = V.draftHTML(clean, o);
assert.ok(h.includes('id="pbPublish"') && !off(h) && h.includes("Publishing replaces the timetable published 24 Dec 2026, 10:15."));
assert.ok(V.draftHTML(clean, Object.assign({}, o, { published: null })).includes("Nothing is published yet."));
h = V.draftHTML(clean, Object.assign({}, o, { hold: HOLD }));
assert.ok(off(h) && h.includes(HOLD));
h = V.draftHTML(j, Object.assign({}, o, { hold: HOLD }));
assert.ok(off(h) && !h.includes(HOLD), "a critical mistake is said first");
h = V.draftHTML(clean, Object.assign({}, o, { after: "<b>sure</b>" }));
assert.ok(h.includes("<b>sure</b>") && !h.includes("pbPublish"));
h = V.draftHTML(clean, Object.assign({}, o, { pairs: [{ old: "Ms A", new: "Ms B", account: true, has: ["an account"] }] }));
assert.ok(off(h) && h.includes("Ms A is now Ms B.") && h.includes("Choose for each teacher with a new name first."));

/* ---- what is published now */
const st = { codes: { committee: true }, volume: true }, po = { status: st, filesBehind: false, typed: 0, choices: 0 };
h = V.publishedHTML({ at: "24 Dec 2026, 10:15", ok: true, classes: 1, students: 3, personal: true, files: { books: { classes: "x" } } }, po);
for (const x of ["/files/excel", "/files/zip", "/files/book/classes", "/api/code-slips.pdf", "/api/codes.csv", "Access codes", "Committee: set"]) assert.ok(h.includes(x), x);
assert.ok(!h.includes("Open the timetable"), "the part above it has that button"); assert.ok(!h.includes("/files/db") && !h.includes("No Railway volume") && !h.includes("being refreshed"));
assert.ok(!h.includes("/files/html"), "no link to a file that is not there");
h = V.publishedHTML({ at: "x", ok: true, classes: 1, students: 3, personal: true, files: { html: "a.html", books: {} } }, po);
assert.ok(h.includes('<a href="/files/html"') && h.includes("works without internet") && h.includes("student list and teachers' loads"), "the offline web page, and what it holds");
h = V.publishedHTML(null, Object.assign({}, po, { status: { codes: {}, volume: false } }));
assert.ok(h.includes("Nothing published yet.") && h.includes("No Railway volume") && !h.includes("/files/excel"));
assert.ok(V.publishedHTML({ at: "x", files: {}, students: 0 }, Object.assign({}, po, { filesBehind: true, typed: 2 })).includes("The setup has 2 typed rules"));

/* ---- the terms it covers */
const T = (name, start, end) => ({ name, start, end });
const test = T("Test Term", "2026-11-26", "2026-12-30"), t1 = T("Term 1", "2027-01-04", "2027-03-12"), LATER = "No term after 30 Dec 2026. Later dates are not school days until you add one.";
assert.deepStrictEqual(V.covers([test], "2026-12-24"), { names: ["Test Term"], line: "Covers: Test Term, 26 Nov to 30 Dec 2026", warn: LATER });
assert.strictEqual(V.covers([test], "2026-12-02").warn, LATER);   // 28 days before the end
assert.strictEqual(V.covers([test], "2026-12-01").warn, "");      // 29 days
assert.deepStrictEqual(V.covers([t1, test], "2026-12-24"), { names: ["Test Term", "Term 1"], line: "Covers: Test Term, 26 Nov to 30 Dec 2026; Term 1, 4 Jan to 12 Mar 2027", warn: "" });
assert.strictEqual(V.covers([test, t1], "2027-01-01").warn, "");  // between terms, one to come
assert.strictEqual(V.covers([test], "2026-12-30").names.length, 1, "the last day is still covered");
assert.deepStrictEqual(V.covers([test], "2027-01-02"), { names: [], line: "Covers no dates yet.", warn: LATER });
assert.deepStrictEqual(V.covers([], "2026-12-24"), { names: [], line: "Covers no dates yet.", warn: "No terms yet. Dates are not school days until you add one." });
assert.strictEqual(V.covers([T("Long", "2026-12-01", "2027-01-20")], "2026-12-05").line, "Covers: Long, 1 Dec 2026 to 20 Jan 2027");
const SURE = "Publish this timetable? Teachers and students will see it straight away, in place of what they see now.";
assert.strictEqual(V.sure([]), SURE);
assert.strictEqual(V.sure(["Test Term"]), SURE + " It covers Test Term.");
assert.strictEqual(V.sure(["A", "B"]), SURE + " It covers A and B.");
assert.strictEqual(V.sure(["A", "B", "C"]), SURE + " It covers A, B and C.");
console.log("publishview: passed");
