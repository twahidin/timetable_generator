// Step 9 publishes the main timetable only: its confirm sentence is the one it always had, and nothing of "a timetable for some
// dates" made on the committee's steps 8 and 9 is left in the page (that now lives on the Exams and Events page). The version
// list's line says where a version came from, a published one included (the server keeps one at each main publish).
// Reads static/app.js as text. Run with `node tests/step9_main.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");

const CONFIRM = "Publish this timetable? Teachers and students will see it straight away, in place of what they see now.";
assert.ok(src.includes(`confirm("${CONFIRM}")`), "step 9's confirm sentence is not the one in the page's click handler");

for (const bad of ["data-tp", "data-nl", "/api/timetables", "/api/draft/purpose"]) assert.ok(!src.includes(bad), `static/app.js still holds ${bad}`);

const start = src.indexOf("function vsKeptBy(v)");
assert.ok(start >= 0, "vsKeptBy(v) not found in static/app.js");
const end = src.indexOf("\n}\n", start) + 3;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const vsKeptBy = new Function("esc", src.slice(start, end) + "; return vsKeptBy;")(esc);
assert.strictEqual(vsKeptBy({ kind: "published", name: "Main timetable, published Mon 4 Jan 2027" }), "kept by the app when it was published");
assert.strictEqual(vsKeptBy({ kind: "saved", by: "Ms Test Maker" }), "by Ms Test Maker");
assert.strictEqual(vsKeptBy({ kind: "upload" }), "kept by the app before uploading");
console.log("step 9 main timetable: passed");
