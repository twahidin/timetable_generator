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
assert.ok(!h.includes("/files/db") && !h.includes("No Railway volume") && !h.includes("being refreshed"));
h = V.publishedHTML(null, Object.assign({}, po, { status: { codes: {}, volume: false } }));
assert.ok(h.includes("Nothing published yet.") && h.includes("No Railway volume") && !h.includes("/files/excel"));
assert.ok(V.publishedHTML({ at: "x", files: {}, students: 0 }, Object.assign({}, po, { filesBehind: true, typed: 2 })).includes("The setup has 2 typed rules"));
console.log("publishview: passed");
