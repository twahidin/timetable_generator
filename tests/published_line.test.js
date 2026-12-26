// The "Published now" line across the committee's page (static/app.js, pubLineHTML), and the mark on that version in step 8's Versions list.
// Lifts the functions out of static/app.js. Run with `node tests/published_line.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const lift = name => { const i = src.search(new RegExp(`(async )?function ${name}\\(`)); assert.ok(i >= 0, `${name} not found in static/app.js`); return src.slice(i, src.indexOf("\n}\n", i) + 3); };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const line = new Function("esc", lift("vsWhen") + lift("pubLineHTML") + "; return pubLineHTML;")(esc);
const text = h => h.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
const pub = (v, more) => Object.assign({ at: "25 Dec 2026, 21:05", source: "Test rev 7.sqlite", fixes: ["a", "b"], version: Object.assign({ id: "abc", name: "Main timetable, published Fri 25 Dec 2026", fixes: 2, saved_as: null, draft: "same" }, v) }, more);

const same = line(pub({}));
assert.strictEqual(text(same), "Published now: Test rev 7.sqlite with 2 changes made in the app · published 25 Dec 2026, 9.05 pm The draft on step 8 is this version. Open the timetable");
assert.ok(same.includes('href="/timetable"'));
assert.ok(text(line(pub({ saved_as: "Final <V7>" }))).startsWith("Published now: Final &lt;V7&gt; from Test rev 7.sqlite, with 2 changes"), "the name the committee gave it comes first, escaped");
assert.ok(text(line(pub({}, { fixes: ["a"] }))).includes("with 1 change made in the app"));
assert.ok(text(line(pub({}, { fixes: [] }))).startsWith("Published now: Test rev 7.sqlite · published"));
assert.ok(text(line(pub({ draft: "changed" }))).includes("The draft on step 8 has been changed since."));
assert.ok(text(line(pub({ draft: "other" }))).includes("The draft on step 8 is a different one."));
assert.ok(!text(line(pub({ draft: null }))).includes("step 8"), "no draft: nothing said of it");
assert.ok(!text(line(pub({}, { version: null }))).includes("step 8"), "the copy is not known (an old publish, or a head's page): the file and the time still show");
assert.ok(text(line(pub({}, { source: null, version: null }))).startsWith("Published now: 2 changes made in the app · published"), text(line(pub({}, { source: null, version: null }))));
assert.strictEqual(text(line(null)), "Nothing is published yet.");

const vsHTML = (list) => new Function("VS", "G", "esc", "vsDefaultName", lift("vsWhen") + lift("vsKeptBy") + src.slice(src.indexOf("function vsCounts(v)"), src.indexOf("\n", src.indexOf("function vsCounts(v)")) + 1) + lift("vsHTML") + "; return vsHTML();")({ list, busy: false, name: "" }, { st: {} }, esc, () => "");
const v = id => ({ id, name: "Copy " + id, kind: "published", saved_at: "25 Dec 2026, 21:05", fixes: 0, critical: 0, warnings: 0 });
const rows = l => vsHTML(l).split("<tr>").filter(r => r.includes("Copy "));
const marked = rows({ versions: [v("a1"), v("b2")], draft: null, published: null, published_version: "b2" });
assert.deepStrictEqual(marked.map(r => r.includes("published now")), [false, true]);
assert.ok(!rows({ versions: [v("a1")], draft: null, published: null, published_version: null })[0].includes("published now"));

const html = fs.readFileSync(path.join(__dirname, "../static/index.html"), "utf8");
assert.ok(html.indexOf('id="pubLine"') > 0 && html.indexOf('id="pubLine"') < html.indexOf('id="steps"'), "the line stands above the steps");
assert.ok(lift("poll").includes("pubLinePaint()"), "drawn with every reading of the status");
console.log("published_line: passed");
