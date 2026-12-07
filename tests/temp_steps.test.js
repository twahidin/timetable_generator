// Step 8 for a temporary timetable (static/app.js): the banner and the Start form at the top of the step, a difference from step 5 shown as
// information (no Update step 5, no Ways to settle this, not counted), the Add a new lesson form in the Not placed tab and the fix it posts,
// the board's lists the form offers, and the Versions list's lines for a version a publish kept. The functions are cut out of app.js by name
// and run as written, with Draft and Board as the page has them. Made-up names only. Run with `node tests/temp_steps.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const Draft = require("../static/draft.js"), Board = require("../static/board.js");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const one = name => { const m = src.match(new RegExp("^const " + name + " = .*$", "m")); assert.ok(m, name + " not found in static/app.js"); return m[0]; };
const block = head => { const at = src.indexOf("\n" + head + "("); assert.ok(at >= 0, head + " not found in static/app.js"); return src.slice(at + 1, src.indexOf("\n}\n", at) + 2); };
const NAMES = ["purposeBannerHTML", "tpStartHTML", "decideBtnsHTML", "nlLists", "newLessonHTML", "nlBoxHTML", "newLessonFix", "vsKeptBy", "vsDelHTML"];
const body = [one("esc"), one("fxCan"), one("VS_NAMED")].concat(NAMES.map(n => block("function " + n))).join("\n");
const P = new Function("Draft", body + "; return { esc, fxCan, VS_NAMED, " + NAMES.join(", ") + " };")(Draft);
let n = 0; const t = (name, f) => { try { f(); } catch (e) { console.error("FAILED: " + name); throw e; } n++; };
const has = (html, s) => assert.ok(html.includes(s), `expected ${JSON.stringify(s)} in ${html}`);
const lacks = (html, s) => assert.ok(!html.includes(s), `did not expect ${JSON.stringify(s)} in ${html}`);

/* ---------------------------------------------------------------- the top of step 8 */
t("the banner: none for a main draft or no draft; the sentence and Use it for the main timetable for a temporary one", () => {
  for (const p of [{ kind: "main" }, null, undefined, {}]) assert.strictEqual(P.purposeBannerHTML(p), "", JSON.stringify(p));
  const h = P.purposeBannerHTML({ kind: "temporary", name: "Orientation week" });
  has(h, "This draft is for a temporary timetable: Orientation week");
  has(h, `<button data-tp="main">Use it for the main timetable</button>`);
  lacks(h, "Start a timetable for some dates");
  has(P.purposeBannerHTML({ kind: "temporary", name: "Camp <&> \"week\"" }), "This draft is for a temporary timetable: Camp &lt;&amp;&gt; &quot;week&quot;");
});
t("Start a timetable for some dates: a button, then a small form; from the main timetable ticked when one is published", () => {
  const shut = { open: false, name: "", main: true };
  assert.strictEqual(P.tpStartHTML(shut, false, false), "");                      // nothing published, no draft: nothing to start from
  for (const [pub, dr] of [[true, true], [true, false], [false, true]]) {
    const h = P.tpStartHTML(shut, pub, dr);
    has(h, `<button data-tp="open">Start a timetable for some dates</button>`); lacks(h, "tpName");
  }
  const open = { open: true, name: "Orientation week", main: true };
  let h = P.tpStartHTML(open, true, true);
  has(h, `id="tpName"`); has(h, `value="Orientation week"`); has(h, `maxlength="60"`); has(h, "Start from the main timetable");
  assert.match(h, /<input type="checkbox" id="tpMain" checked>/);                 // ticked, and it can be unticked: the draft as it is then
  has(h, `data-tp="start"`); has(h, `data-tp="cancel"`);
  assert.match(P.tpStartHTML(Object.assign({}, open, { main: false }), true, true), /<input type="checkbox" id="tpMain">/);
  assert.match(P.tpStartHTML(open, false, true), /<input type="checkbox" id="tpMain" disabled>/);          // nothing published: the draft as it is
  assert.match(P.tpStartHTML(Object.assign({}, open, { main: false }), true, false), /<input type="checkbox" id="tpMain" checked disabled>/);   // no draft: only from the main one
  has(P.tpStartHTML({ open: true, name: "<x>", main: true }, true, true), `value="&lt;x&gt;"`);
});

/* ---------------------------------------------------------------- a difference from step 5 on a temporary draft is information */
const DEP = { key: "dep:C:1A:Art:missing", kind: "deployment", text: "Step 5 plans Art for 1A; it is not on the timetable.", ops: [["add", "lessons", { classes: "1A" }, null]], decision: null, where: { cls: "1A", day: "Mon", period: 2, id: 4, row: "Entire Class" } };
t("a warning with info: true draws no data-decide button, and says Information", () => {
  const h = P.decideBtnsHTML(Object.assign({}, DEP, { info: true }));
  lacks(h, "data-decide"); lacks(h, "Update step 5"); has(h, "Information");
  const plain = P.decideBtnsHTML(DEP);                                            // the same warning on a main draft: as before
  has(plain, `<button data-decide="step5|dep:C:1A:Art:missing">Update step 5</button>`); lacks(plain, "Information");
});
t("decideBtnsHTML keeps the answers a main draft had: Step 5 updated, Reopen, Still met", () => {
  const s5 = P.decideBtnsHTML(Object.assign({}, DEP, { decision: { answer: "step5" } }));
  lacks(s5, "data-decide"); has(s5, `<span class="chip decision step5">Step 5 updated</span>`);
  const rule = { key: "rule:3:x:again", kind: "rule", ops: null, decision: null };
  assert.strictEqual(P.decideBtnsHTML(rule), `<button data-decide="met|rule:3:x:again">Still met</button>`);
  has(P.decideBtnsHTML(Object.assign({}, rule, { decision: { answer: "met" } })), `<button data-decide="open|rule:3:x:again">Reopen</button>`);
  assert.strictEqual(P.decideBtnsHTML({ key: "clash:t:x", kind: "clash", ops: null, decision: null }), "");
});
t("draftHTML's rows draw their answers with decideBtnsHTML only", () => {
  const d = block("function draftHTML");
  has(d, "decideBtnsHTML(w)"); lacks(d, "data-decide");
});
t("information has no Ways to settle this, is not counted, and puts no badge on its lesson", () => {
  assert.strictEqual(P.fxCan(DEP), true);
  assert.strictEqual(P.fxCan(Object.assign({}, DEP, { info: true })), false);
  has(block("function draftHTML"), "Draft.others(ws.filter(w => !w.info))");
  has(one("bdOpenWarnings"), "!w.info"); has(one("bdWarned"), "!w.info");
});

/* ---------------------------------------------------------------- Add a new lesson */
const BOARD = {
  days: ["Mon", "Tue", "Wed"], NP: 6,
  levels: [{ level: "Sec 1", classes: ["1A", "1B"] }, { level: "Sec 3", classes: ["3A", "3B"] }, { level: "Not in the setup", classes: ["9Z"] }],
  teachers: [{ dept: "Maths", teachers: [{ name: "Ms Aisha Rahman", short: "AR" }, { name: "Mr Ivan Lee", short: "IL" }] }, { dept: "", teachers: [{ name: "Mr Ben Koh", short: "BK" }] }, { dept: "Not in the setup", teachers: [{ name: "Mr Gone", short: "MG" }] }],
  rooms: [{ kind: "classroom", rooms: ["R1", "R2"] }, { kind: "hall", rooms: ["Hall"] }, { kind: "Not in the setup", rooms: ["Old Hut"] }],
  subjects: { Maths: ["MA", 1, "Maths"], English: ["EL", 2, "Languages"] },
};
const L = P.nlLists(BOARD);
t("nlLists: the setup's classes, levels, teachers and rooms, in its order, without what is not in the setup", () => {
  assert.deepStrictEqual(L.classes, ["1A", "1B", "3A", "3B"]);
  assert.deepStrictEqual(L.levels, [{ level: "Sec 1", classes: ["1A", "1B"] }, { level: "Sec 3", classes: ["3A", "3B"] }]);
  assert.deepStrictEqual(L.teachers.map(g => [g.dept, g.teachers.map(x => x.name)]), [["Maths", ["Ms Aisha Rahman", "Mr Ivan Lee"]], ["", ["Mr Ben Koh"]]]);
  assert.deepStrictEqual(L.rooms, [{ kind: "classroom", rooms: ["R1", "R2"] }, { kind: "hall", rooms: ["Hall"] }]);
  assert.deepStrictEqual([L.days, L.np, L.subjects], [["Mon", "Tue", "Wed"], 6, ["English", "Maths"]]);
  assert.deepStrictEqual(P.nlLists({}), { classes: [], levels: [], teachers: [], rooms: [], days: [], np: 0, subjects: [] });
});
const sel = (h, k) => { const m = h.match(new RegExp(`<select data-nlf="${k}"[^>]*>([\\s\\S]*?)</select>`)); assert.ok(m, "no list " + k); return m[1]; };   // the options of one of the form's lists
const html = (form) => P.newLessonHTML(L.classes, L.levels, L.teachers, L.rooms, L.days, L.np, form, L.subjects);
t("newLessonHTML: Name, Classes with All of each level and Whole school, Teachers (none allowed), Room (none allowed), When", () => {
  const h = html();
  has(h, "Add a new lesson"); has(h, `id="nlName"`); has(h, `list="nlSubjects"`); has(h, `<option value="Maths">`); has(h, `<option value="English">`);
  for (const c of ["1A", "1B", "3A", "3B"]) has(h, `data-nlf="class" value="${c}"`);
  lacks(h, "9Z");
  has(h, `data-nlf="all" value="Sec 1"`); has(h, "All of Sec 1"); has(h, `data-nlf="all" value="Sec 3"`); has(h, "All of Sec 3"); has(h, "Whole school");
  for (const x of ["Ms Aisha Rahman", "Mr Ivan Lee", "Mr Ben Koh"]) has(h, `<option value="${x}">${x}</option>`);
  lacks(h, "Mr Gone"); has(h, `<option value="">No teacher</option>`); has(h, `data-nl="teacher"`);
  has(h, `<option value="">No room</option>`); lacks(h, "Old Hut");
  assert.strictEqual(sel(h, "d"), `<option value="0" selected>Mon</option><option value="1">Tue</option><option value="2">Wed</option>`);
  assert.strictEqual(sel(h, "p"), [0, 1, 2, 3, 4, 5].map(p => `<option value="${p}"${p ? "" : " selected"}>${p}</option>`).join(""));   // periods as the board's header numbers them
  assert.strictEqual(sel(h, "n"), [1, 2, 3, 4, 5, 6].map(k => `<option value="${k}"${k === 1 ? " selected" : ""}>${k}</option>`).join(""));
  has(h, `data-nl="add"`); has(h, `data-nl="cancel"`);
});
t("newLessonHTML lists every room of the setup, and offers no teaching group", () => {
  const h = html();
  for (const r of ["R1", "R2", "Hall"]) has(h, `<option value="${r}">${r}</option>`);
  has(h, `<optgroup label="classroom">`); has(h, `<optgroup label="hall">`);
  assert.ok(!/teaching group|data-nlf="group"|>\s*Group\b/i.test(h), "a group choice is offered");
});
t("newLessonHTML shows the form's values, and the classes they come to", () => {
  const h = html({ name: "Orientation <1>", classes: ["1B"], all: ["Sec 3"], whole: false, teachers: ["Mr Ivan Lee", ""], room: "Hall", d: 1, p: 4, n: 2 });
  has(h, `value="Orientation &lt;1&gt;"`);
  has(h, `data-nlf="class" value="1B" checked`); has(h, `data-nlf="class" value="1A">`); has(h, `data-nlf="all" value="Sec 3" checked`);
  has(h, `<option value="Mr Ivan Lee" selected>`); assert.strictEqual((h.match(/data-nlf="teacher"/g) || []).length, 2);
  has(h, `data-nl="tx|1"`);                                                        // a second teacher's list can be taken away
  has(h, `<option value="Hall" selected>`); has(sel(h, "d"), `<option value="1" selected>Tue</option>`); has(sel(h, "p"), `<option value="4" selected>4</option>`); has(sel(h, "n"), `<option value="2" selected>2</option>`);
  has(h, "For 1B, 3A, 3B");
  has(html({ whole: true }), "For 1A, 1B, 3A, 3B"); has(html({}), "No class yet.");
});
t("nlBoxHTML: Add a new lesson in the tray only on a temporary draft; the form while it is open", () => {
  for (const p of [{ kind: "main" }, null, undefined]) assert.strictEqual(P.nlBoxHTML(p, BOARD, null), "");
  const tmp = { kind: "temporary", name: "Orientation week" };
  const shut = P.nlBoxHTML(tmp, BOARD, null);
  has(shut, `<button data-nl="open">Add a new lesson</button>`); lacks(shut, "nlForm");
  const open = P.nlBoxHTML(tmp, BOARD, { name: "", classes: [], all: [], whole: false, teachers: [""], room: "", d: 0, p: 0, n: 1 });
  has(open, `id="nlForm"`); has(open, `<option value="Hall">Hall</option>`);
  assert.strictEqual(P.nlBoxHTML(tmp, null, null), "");                          // no board yet
});
const LV = L.levels, base = { name: "Orientation", classes: [], all: [], whole: false, teachers: [""], room: "", d: 0, p: 2, n: 2, levels: LV };
const fix = o => P.newLessonFix(Object.assign({}, base, o));
t("newLessonFix: All of Sec 3 is 3A and 3B; Whole school is every class; picks are de-duplicated in setup order", () => {
  assert.deepStrictEqual(fix({ all: ["Sec 3"] }).classes, ["3A", "3B"]);
  assert.deepStrictEqual(fix({ whole: true }).classes, ["1A", "1B", "3A", "3B"]);
  assert.deepStrictEqual(fix({ whole: true, classes: ["3B"], all: ["Sec 1"] }).classes, ["1A", "1B", "3A", "3B"]);
  assert.deepStrictEqual(fix({ classes: ["3B", "1A", "3B"], all: ["Sec 1"] }).classes, ["1A", "1B", "3B"]);
  assert.deepStrictEqual(fix({ classes: [] }).classes, []);                         // the server says "Pick at least one class."
  assert.deepStrictEqual(fix({ classes: ["X9", "1A"] }).classes, ["1A", "X9"]);     // a name the setup does not have is sent, for the server's sentence
});
t("newLessonFix: no teacher is []; teachers once each; no room is \"\"; the fix of Task 10", () => {
  assert.deepStrictEqual(fix({}).teachers, []);
  assert.deepStrictEqual(fix({ teachers: ["", "Ms Aisha Rahman", "", "Ms Aisha Rahman", "Mr Ben Koh"] }).teachers, ["Ms Aisha Rahman", "Mr Ben Koh"]);
  assert.deepStrictEqual(fix({ name: "  Orientation ", classes: ["1A", "1B"], teachers: ["Ms Aisha Rahman"], room: "Hall", d: "1", p: "4", n: "2" }),
    { kind: "new", name: "Orientation", classes: ["1A", "1B"], teachers: ["Ms Aisha Rahman"], room: "Hall", d: 1, p: 4, n: 2 });
  assert.deepStrictEqual(fix({ classes: ["1A"] }), { kind: "new", name: "Orientation", classes: ["1A"], teachers: [], room: "", d: 0, p: 2, n: 2 });
});
t("the form posts the fix through the board's sender, and a refusal is said as the board says it", () => {
  const s = block("async function nlAdd");
  has(s, `bdSend("/api/draft/fix", f`); lacks(s, "force");
});
t("a card of a made-up lesson name, with no teacher and no room, draws on the board", () => {
  const c = { id: 9, d: 0, p: 2, n: 2, classes: ["1A", "1B"], band: "", what: "Orientation for 1A, 1B", rows: [{ group: "Entire Class", subject: "Orientation", teachers: [], tshorts: [], room: "" }] };
  const bd = Object.assign({}, BOARD, { cards: [c], palette: [] });
  assert.deepStrictEqual(Board.lines(c, bd), { title: "Orientation", lines: ["No teacher", "No room"], color: 0 });
  assert.ok(Board.finds(bd).some(o => o.value === "s:Orientation"));
  assert.strictEqual(Board.matches(c, "s:Orientation", bd), true);
});

/* ---------------------------------------------------------------- the Versions list */
t("a version a publish kept reads Published as its name; the others as before", () => {
  assert.strictEqual(P.vsKeptBy({ kind: "published", name: "Orientation week, published Fri 18 Dec 2026" }), "Published as Orientation week, published Fri 18 Dec 2026");
  assert.strictEqual(P.vsKeptBy({ kind: "published", name: "<b>" }), "Published as &lt;b&gt;");
  assert.strictEqual(P.vsKeptBy({ kind: "saved", by: "Ms Aisha Rahman" }), "by Ms Aisha Rahman");
  assert.strictEqual(P.vsKeptBy({ kind: "upload" }), "kept by the app before uploading");
  assert.strictEqual(P.vsKeptBy({ kind: "open" }), "kept by the app before opening a version");
  assert.strictEqual(P.vsKeptBy({ kind: "refit" }), "kept by the app before a re-fit");
});
t("a version a published timetable opens cannot be deleted from the list", () => {
  assert.strictEqual(P.VS_NAMED, "This copy is what a published timetable opens on step 8, so it cannot be deleted.");
  assert.strictEqual(P.vsDelHTML({ id: "a1b2c3d4e5f6" }, ""), `<button class="vsdel" data-vs="delete" data-id="a1b2c3d4e5f6">Delete</button>`);
  assert.strictEqual(P.vsDelHTML({ id: "a1b2c3d4e5f6" }, " disabled"), `<button class="vsdel" data-vs="delete" data-id="a1b2c3d4e5f6" disabled>Delete</button>`);
  const h = P.vsDelHTML({ id: "a1b2c3d4e5f6", named: true }, "");
  lacks(h, "data-vs"); has(h, " disabled"); has(h, `title="${P.VS_NAMED}"`);
  const v = block("function vsHTML");
  has(v, "vsKeptBy(v)"); has(v, "vsDelHTML(v, off)"); lacks(v, "The app keeps the newest 10 of the versions it saves itself");
});

console.log(`${n} temporary timetable step 8 checks passed`);
