// Step 8 for a temporary timetable (static/app.js): the banner and the Start form at the top of the step, a difference from step 5 shown as
// information (no Update step 5, no Ways to settle this, not counted), the Add a new lesson form in the Not placed tab and the fix it posts,
// the board's lists the form offers, and the Versions list's lines for a version a publish kept. Step 9: the choice before Publish (as the main
// timetable, or for some dates with a name and dates) with the check's answers under it, the confirm box, the publish body, the Published list
// with Ended folded, and t=main on the main timetable's own files. The functions are cut out of app.js by name
// and run as written, with Draft and Board as the page has them. Made-up names only. Run with `node tests/temp_steps.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const Draft = require("../static/draft.js"), Board = require("../static/board.js");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const one = name => { const m = src.match(new RegExp("^const " + name + " = .*$", "m")); assert.ok(m, name + " not found in static/app.js"); return m[0]; };
const block = head => { const at = src.indexOf("\n" + head + "("); assert.ok(at >= 0, head + " not found in static/app.js"); return src.slice(at + 1, src.indexOf("\n}\n", at) + 2); };
const NAMES = ["purposeBannerHTML", "tpStartHTML", "tpMainConfirm", "decideBtnsHTML", "nlLists", "newLessonHTML", "nlBoxHTML", "newLessonFix", "vsKeptBy", "vsDelHTML"];
const body = [one("esc"), one("fxCan"), one("VS_NAMED"), one("vsKeptSay")].concat(NAMES.map(n => block("function " + n))).join("\n");
const P = new Function("Draft", body + "; return { esc, fxCan, VS_NAMED, vsKeptSay, " + NAMES.join(", ") + " };")(Draft);
let n = 0; const t = (name, f) => { try { f(); } catch (e) { console.error("FAILED: " + name); throw e; } n++; };
const has = (html, s) => assert.ok(html.includes(s), `expected ${JSON.stringify(s)} in ${html}`);
const esc0 = s => String(s).replace(/'/g, "&#39;");   // the page's esc on a sentence with no other special letter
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

t("Use it for the main timetable: the box never says new lessons stay; with new lessons it says they are deleted first (ruling 30)", () => {
  const ask = "Use this draft for the main timetable? Its differences from step 5 become warnings to settle again.";
  for (const f of [undefined, null, [], [{ kind: "move" }, { kind: "delete" }]]) assert.strictEqual(P.tpMainConfirm(f), ask);
  const k = P.tpMainConfirm([{ kind: "new" }, { kind: "move" }, { kind: "new" }]);
  assert.strictEqual(k, ask + " Only a timetable for some dates can have new lessons: delete them first, or this is refused.");
  lacks(k, "stay");
  has(block("async function tpAction"), "confirm(tpMainConfirm(");
});
t("starting a timetable for some dates: the draft before is saved as a version, and the toast says saved (ruling 32)", () => {
  assert.strictEqual(P.vsKeptSay({ kind: "saved", name: "Step 8 before Orientation week" }), "The draft you had is saved as version “Step 8 before Orientation week”.");
  assert.strictEqual(P.vsKeptSay({ kind: "open", name: "Draft · 7 Dec" }), "The draft you had is kept as version “Draft · 7 Dec”.");
  assert.strictEqual(P.vsKeptSay({ name: "x" }), "The draft you had is kept as version “x”.");
  has(P.tpStartHTML({ open: true, name: "", main: true }, true, true), "The draft you have now is saved as a version first.");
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

/* ---------------------------------------------------------------- step 9: the choice before Publish, and the Published list */
const line = name => { const m = src.match(new RegExp("^function " + name + "\\(.*\\}$", "m")); assert.ok(m, name + " not found in static/app.js"); return m[0]; };   // a function on one line
const NAMES9 = ["spanText", "vsWhen", "pbCheckURL", "publishBody", "pbConfirmText", "pbRefusal", "pbOff", "pbCheckFor", "publishNotesHTML", "publishChoiceHTML", "pbDownloadsHTML", "publishedListHTML", "publishedSay", "publishedMsg"];
const body9 = [one("esc"), one("PB_CONFIRM"), one("PB_PENDING"), one("pbKey"), one("renamedHTML"), line("draftHead")].concat(NAMES9.map(n => block("function " + n))).join("\n");
const Q = new Function(body9 + "; return { PB_CONFIRM, PB_PENDING, pbKey, " + NAMES9.join(", ") + " };")();
const WEEK = { kind: "temporary", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" };
const btn = h => { const m = h.match(/<button class="primary" id="pbPublish"[^>]*>/); assert.ok(m, "no Publish button in " + h); return m[0]; };
t("spanText is timetables.span_text: one day, one month, across months and years, without the year", () => {
  assert.strictEqual(Q.spanText("2027-01-04", "2027-01-08"), "Mon 4 – Fri 8 Jan 2027");
  assert.strictEqual(Q.spanText("2027-01-04", "2027-01-04"), "Mon 4 Jan 2027");
  assert.strictEqual(Q.spanText("2026-12-28", "2027-01-08"), "Mon 28 Dec 2026 – Fri 8 Jan 2027");
  assert.strictEqual(Q.spanText("2027-01-28", "2027-02-02"), "Thu 28 Jan 2027 – Tue 2 Feb 2027");
  assert.strictEqual(Q.spanText("2027-01-04", "2027-01-08", false), "Mon 4 – Fri 8 Jan");
  assert.strictEqual(Q.spanText("2026-11-02", "2026-11-06"), "Mon 2 – Fri 6 Nov 2026");
});
t("the check asks for the main timetable with no name at all, and for some dates always with a name, even an empty one", () => {
  assert.strictEqual(Q.pbCheckURL({ kind: "main", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" }), "/api/timetables/check");
  assert.strictEqual(Q.pbCheckURL(WEEK), "/api/timetables/check?name=Orientation%20week&first=2027-01-04&last=2027-01-08");
  assert.strictEqual(Q.pbCheckURL({ kind: "temporary", name: "", first: "", last: "" }), "/api/timetables/check?name=&first=&last=");
  assert.strictEqual(Q.pbCheckURL({ kind: "temporary", name: "A&B", first: "2027-01-04" }), "/api/timetables/check?name=A%26B&first=2027-01-04&last=");
});
t("the publish body has \"for\" only for some dates, and always then, even with nothing typed", () => {
  const rn = { renames: [{ old: "Mr A", new: "Mr B", choice: "same" }] };
  const main = Q.publishBody({ kind: "main", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" }, rn);
  assert.deepStrictEqual(main, rn); assert.ok(!("for" in main));
  assert.deepStrictEqual(Q.publishBody(WEEK, rn), { renames: rn.renames, for: { name: "Orientation week", first: "2027-01-04", last: "2027-01-08" } });
  assert.deepStrictEqual(Q.publishBody({ kind: "temporary" }, { renames: [] }), { renames: [], for: { name: "", first: "", last: "" } });
  assert.deepStrictEqual(rn, { renames: [{ old: "Mr A", new: "Mr B", choice: "same" }] });              // the renames' body is not changed
});
t("the confirm box: the main timetable's is today's sentence then stay; for some dates its own sentence then replaces and moved (ruling 26)", () => {
  assert.strictEqual(Q.PB_CONFIRM, "Publish this timetable? Teachers and students will see it straight away, in place of what they see now.");
  const MAIN = { kind: "main", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" };
  for (const c of [MAIN, undefined]) { assert.strictEqual(Q.pbConfirmText({}, c), Q.PB_CONFIRM); assert.strictEqual(Q.pbConfirmText(null, c), Q.PB_CONFIRM); }
  const rep = "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027).", mv = "Days before today keep the timetable they had.";
  const stay = "These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027), Camp week (Mon 1 – Fri 5 Feb 2027).";
  const all = { error: "", replaces: rep, moved: mv, gaps: "Mon 4 Jan 2027 is not in any term", days: "x use these timetable days: Odd Mon.", periods: "", stay };
  assert.strictEqual(Q.pbConfirmText({ stay }, MAIN), Q.PB_CONFIRM + "\n\n" + stay);
  assert.strictEqual(Q.pbConfirmText(all, MAIN), Q.PB_CONFIRM + "\n\n" + stay);                 // the main timetable: never replaces or moved
  const head = "Publish Orientation week for Mon 4 – Fri 8 Jan 2027? On those dates everyone sees it in place of the main timetable; on other dates nothing changes.";
  assert.strictEqual(Q.pbConfirmText({}, WEEK), head);
  assert.strictEqual(Q.pbConfirmText(all, WEEK), head + "\n\n" + rep + "\n\n" + mv);              // for some dates: never stay, gaps or days
  assert.strictEqual(Q.pbConfirmText({}, Object.assign({}, WEEK, { name: "  Camp week ", first: "2026-12-28", last: "2027-01-08" })),
    "Publish Camp week for Mon 28 Dec 2026 – Fri 8 Jan 2027? On those dates everyone sees it in place of the main timetable; on other dates nothing changes.");
  assert.strictEqual(Q.pbConfirmText({}, Object.assign({}, WEEK, { last: "2027-01-04" })), "Publish Orientation week for Mon 4 Jan 2027? On those dates everyone sees it in place of the main timetable; on other dates nothing changes.");
});
t("a draft for a temporary timetable as the main timetable: the check's refusal is said and Publish is off (ruling 28)", () => {
  const tm = "This draft is for a timetable for some dates. On step 8, use it for the main timetable first.";
  const h = Q.publishChoiceHTML({ kind: "main" }, { error: tm, replaces: "", replaces_today: "", moved: "", gaps: "", days: "", periods: "", stay: "" });
  has(h, `<p class="issue crit" id="pbWhy">${tm}</p>`); has(btn(h), ` disabled title="${tm}"`);
});
t("the confirm box and the notes say when a running one ends today: after the replaces line (ruling 29)", () => {
  const LATER = Object.assign({}, WEEK, { first: "2027-01-18", last: "2027-01-22" });
  const rep = "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027).", during = "From today the main timetable is in use. Days before today keep Orientation week.";
  const c = { error: "", replaces: rep, replaces_today: during, moved: "", gaps: "", days: "", periods: "", stay: "" };
  assert.strictEqual(Q.pbConfirmText(c, LATER), "Publish Orientation week for Mon 18 – Fri 22 Jan 2027? On those dates everyone sees it in place of the main timetable; on other dates nothing changes."
    + "\n\n" + rep + "\n\n" + during);
  assert.strictEqual(Q.pbConfirmText(c, { kind: "main" }), Q.PB_CONFIRM);                          // the main timetable: never
  const h = Q.publishNotesHTML(c);
  has(h, esc0(during)); assert.ok(h.indexOf(esc0(rep)) < h.indexOf(esc0(during)), h);
  lacks(Q.publishNotesHTML(Object.assign({}, c, { replaces_today: "" })), "From today");
});
t("the choice: As the main timetable, or For some dates only with name, from and to; a draft for a temporary timetable starts on its name", () => {
  for (const p of [null, undefined, { kind: "main" }]) {
    const h = Q.publishChoiceHTML(p, null);
    assert.match(h, /<input type="radio" name="pbFor" value="main" checked>/); assert.match(h, /<input type="radio" name="pbFor" value="temporary">/);
    has(h, "As the main timetable"); has(h, "For some dates only");
    assert.match(h, /id="pbName"[^>]* disabled/); assert.match(h, /type="date" id="pbFirst"[^>]* disabled/); assert.match(h, /type="date" id="pbLast"[^>]* disabled/);
    lacks(btn(h), "disabled");
  }
  const h = Q.publishChoiceHTML({ kind: "temporary", name: "Orientation week" }, null);
  assert.match(h, /<input type="radio" name="pbFor" value="temporary" checked>/); assert.match(h, /<input type="radio" name="pbFor" value="main">/);
  assert.match(h, /<input type="text" id="pbName" maxlength="60" value="Orientation week"[^>]*>/); assert.doesNotMatch(h, /id="pbName"[^>]* disabled/);
  assert.match(Q.publishChoiceHTML(WEEK, null), /type="date" id="pbFirst" value="2027-01-04">/); assert.match(Q.publishChoiceHTML(WEEK, null), /type="date" id="pbLast" value="2027-01-08">/);
  has(Q.publishChoiceHTML({ kind: "temporary", name: "Camp \"<x>\"" }, null), `value="Camp &quot;&lt;x&gt;&quot;"`);
  has(h, `id="pbCheck"`); has(h, `id="pbMsg"`); has(h, `href="/draft/preview"`);
});
t("a refusal is said in the error style and Publish is off; the other answers are notes and Publish stays on", () => {
  const no = "These dates overlap Camp week (Mon 4 – Fri 8 Jan 2027).";
  const h = Q.publishChoiceHTML(WEEK, { error: no, replaces: "", moved: "", gaps: "", days: "", periods: "", stay: "" });
  has(h, `<p class="issue crit" id="pbWhy">${no}</p>`); has(btn(h), ` disabled title="${no}"`);
  const notes = { error: "", replaces: "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027).", moved: "Days before today keep the timetable they had.",
    gaps: "Mon 4 – Fri 8 Jan 2027 are not in any term in the school calendar. Add the term in Relief settings, or those days are not school days.",
    days: "Mon 4 – Fri 8 Jan 2027 use these timetable days: Odd Mon, Odd Tue.", periods: "", stay: "" };
  const g = Q.publishChoiceHTML(WEEK, notes);
  for (const k of ["replaces", "moved", "gaps", "days"]) has(g, esc0(notes[k]));
  lacks(g, "pbWhy"); lacks(btn(g), "disabled");
  const m = Q.publishChoiceHTML({ kind: "main" }, { error: "", stay: "These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027).", gaps: "The school calendar has no terms. Add them in Relief settings, or no day is a school day." });
  has(m, "These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027)."); has(m, "The school calendar has no terms."); lacks(btn(m), "disabled");
  assert.strictEqual(Q.publishNotesHTML(null), ""); assert.strictEqual(Q.publishNotesHTML({ error: "", replaces: "", moved: "", gaps: "", days: "", periods: "", stay: "" }), "");
});
t("the period times are a refusal: said in the error style, Publish off (ruling 25); so is a new lesson on the main timetable (ruling 24)", () => {
  const vp = "The main timetable has other period times. A timetable for some dates keeps the main timetable's periods.";
  const h = Q.publishChoiceHTML(WEEK, { error: "", replaces: "This replaces Orientation week (Mon 4 – Fri 8 Jan 2027).", moved: "", gaps: "", days: "", periods: vp, stay: "" });
  has(h, `<p class="issue crit" id="pbWhy">${esc0(vp)}</p>`); has(btn(h), ` disabled title="${esc0(vp)}"`);
  const mp = "Orientation week (Mon 4 – Fri 8 Jan 2027) was made with other period times. Take it off first, or publish it again with these periods.";
  const m = Q.publishChoiceHTML({ kind: "main" }, { error: "", periods: mp, stay: "These stay in place: Orientation week (Mon 4 – Fri 8 Jan 2027)." });
  has(m, `<p class="issue crit" id="pbWhy">${mp}</p>`); has(btn(m), ` disabled title="${mp}"`);
  assert.strictEqual(Q.pbRefusal({ error: "", periods: mp }), mp); assert.strictEqual(Q.pbRefusal({ error: "x", periods: mp }), "x");
  assert.strictEqual(Q.pbRefusal(null), ""); assert.strictEqual(Q.pbRefusal({ error: "", periods: "" }), "");
  const nm = "This draft has new lessons, which only a timetable for some dates can have. Delete them first, then publish it as the main timetable.";
  const n2 = Q.publishChoiceHTML({ kind: "main" }, { error: nm, replaces: "", moved: "", gaps: "", days: "", periods: "", stay: "" });
  has(n2, `<p class="issue crit" id="pbWhy">${nm}</p>`); has(btn(n2), ` disabled title="${nm}"`);
});
t("while the check of what was typed is on its way, Publish is off and the notes say so: a stale answer never shows Publish on", () => {
  const ok = { error: "", replaces: "", moved: "", gaps: "", days: "", periods: "", stay: "" }, k = Q.pbKey(WEEK);
  assert.strictEqual(Q.pbCheckFor(ok, k, WEEK), ok);                                                // the answer for what is typed
  assert.deepStrictEqual(Q.pbCheckFor(ok, k, Object.assign({}, WEEK, { name: "Orientation wee" })), { pending: true });   // typed since
  assert.deepStrictEqual(Q.pbCheckFor(ok, k, Object.assign({}, WEEK, { last: "2027-01-09" })), { pending: true });
  assert.strictEqual(Q.pbCheckFor(null, k, WEEK), null); assert.strictEqual(Q.pbCheckFor(null, null, WEEK), null);   // none asked yet: the click asks
  assert.strictEqual(Q.pbCheckFor(ok, Q.pbKey({ kind: "main" }), { kind: "main", name: "typed while main" }), ok);   // the main timetable's check does not hang on the boxes
  const h = Q.publishChoiceHTML(WEEK, { pending: true });
  has(btn(h), ` disabled title="${Q.PB_PENDING}"`); has(h, `<p class="muted small">${Q.PB_PENDING}</p>`); lacks(h, "pbWhy");
  assert.strictEqual(Q.pbOff("", { pending: true }), Q.PB_PENDING); assert.strictEqual(Q.pbOff("why", { pending: true }), "why"); assert.strictEqual(Q.pbOff("", ok), "");
  const tk = block("function pbTake"); assert.ok(tk.indexOf("pbPaintCheck()") >= 0 && tk.indexOf("pbPaintCheck()") < tk.indexOf("pbWant()"), "a typed letter does not turn Publish off at once: " + tk);
});
t("Publish is off too for the critical mistakes and the renamed teachers, with their reason", () => {
  const why = "1 critical mistake to settle on step 8 first.";
  has(btn(Q.publishChoiceHTML(WEEK, null, why)), ` disabled title="${why}"`);
  has(btn(Q.publishChoiceHTML({ kind: "main" }, { error: "" }, why)), ` disabled title="${why}"`);
});
const MAIN_ROW = { id: null, name: "Main timetable", published_at: "30 Nov 2026, 10:00" };
const LIVE = { id: "a1a1a1a1a1a1", name: "Orientation week", first: "2027-01-04", last: "2027-01-08", ids: ["a1a1a1a1a1a1"], ended: false, published_at: "18 Dec 2026, 09:00", version: "b2b2b2b2b2b2", take_off: "Orientation week will be taken off. Its dates use the main timetable." };
const OLD = { id: "c3c3c3c3c3c3", name: "Camp week", first: "2026-11-02", last: "2026-11-06", ids: ["c3c3c3c3c3c3"], ended: true, published_at: "1 Oct 2026, 09:00", version: null, take_off: "" };
t("the Published list: the main row, a live timetable for some dates with its buttons, and Ended folded", () => {
  const h = Q.publishedListHTML([MAIN_ROW, LIVE, OLD], "2026-12-15");
  has(h, "<h2>Published</h2>");
  has(h, "<b>Main timetable</b> · published 30 Nov 2026, 10.00 am");
  has(h, "<b>Orientation week</b> · Mon 4 – Fri 8 Jan 2027 · published 18 Dec 2026, 9.00 am");
  has(h, `<button data-pbopen="b2b2b2b2b2b2">Open on step 8</button>`);
  has(h, `<button data-pbtake="Orientation week">Take it off</button>`);
  for (const f of ["excel", "zip", "db"]) { has(h, `href="/files/${f}?t=a1a1a1a1a1a1"`); has(h, `href="/files/${f}?t=c3c3c3c3c3c3"`); }
  const main = h.slice(h.indexOf("<b>Main timetable</b>"), h.indexOf("</li>", h.indexOf("<b>Main timetable</b>")));
  lacks(main, "<button"); lacks(main, "/files/");                                 // no version kept: nothing to open; its files are in Published now
  const at = h.indexOf(`<details class="pbended" data-pbfold="ended">`); assert.ok(at > h.indexOf("Orientation week"), "Ended is not folded after the live ones: " + h);
  has(h, `<summary>Ended (1)</summary>`);
  const ended = h.slice(at);
  has(ended, "<b>Camp week</b> · Mon 2 – Fri 6 Nov 2026 · published 1 Oct 2026, 9.00 am"); lacks(ended, "Take it off"); lacks(ended, "data-pbopen"); lacks(ended, "Orientation week");
  assert.strictEqual((h.match(/data-pbtake=/g) || []).length, 1); assert.strictEqual((h.match(/data-pbopen=/g) || []).length, 1);
});
t("the main row opens its kept version on step 8 (ruling 27), and has no Downloads or Take it off", () => {
  const h = Q.publishedListHTML([Object.assign({}, MAIN_ROW, { version: "e5e5e5e5e5e5" }), LIVE], "2026-12-15");
  const main = h.slice(h.indexOf("<b>Main timetable</b>"), h.indexOf("</li>", h.indexOf("<b>Main timetable</b>")));
  has(main, `<button data-pbopen="e5e5e5e5e5e5">Open on step 8</button>`); lacks(main, "/files/"); lacks(main, "Take it off");
  has(Q.publishedListHTML([Object.assign({}, MAIN_ROW, { version: "e5e5e5e5e5e5" })], "2026-12-15", {}, true), `<button data-pbopen="e5e5e5e5e5e5" disabled>`);
  lacks(Q.publishedListHTML([Object.assign({}, MAIN_ROW, { version: null })], "2026-12-15"), "data-pbopen");
});
t("the Published list: Ended open when asked, a row past its last date is ended, an ended row with a version opens on step 8, buttons off while busy", () => {
  has(Q.publishedListHTML([MAIN_ROW, OLD], "2026-12-15", { ended: true }), `<details class="pbended" data-pbfold="ended" open>`);
  has(Q.publishedListHTML([MAIN_ROW, LIVE], "2026-12-15", { "dl:a1a1a1a1a1a1": true }), `data-pbfold="dl:a1a1a1a1a1a1" open>`);
  const late = Q.publishedListHTML([MAIN_ROW, LIVE], "2027-01-09");                 // the page left open past its last date
  has(late, `<summary>Ended (1)</summary>`); lacks(late, "Take it off");
  has(Q.publishedListHTML([MAIN_ROW, Object.assign({}, OLD, { version: "d4d4d4d4d4d4" })], "2026-12-15"), `<button data-pbopen="d4d4d4d4d4d4">Open on step 8</button>`);
  const busy = Q.publishedListHTML([MAIN_ROW, LIVE], "2026-12-15", {}, true);
  has(busy, `<button data-pbopen="b2b2b2b2b2b2" disabled>`); has(busy, `<button data-pbtake="Orientation week" disabled>`);
  lacks(Q.publishedListHTML([MAIN_ROW], "2026-12-15"), "Ended");
  assert.strictEqual(Q.publishedListHTML([], "2026-12-15"), ""); assert.strictEqual(Q.publishedListHTML(null, "2026-12-15"), "");
  has(Q.publishedListHTML([MAIN_ROW, Object.assign({}, LIVE, { name: "<i>x</i>" })], "2026-12-15"), `data-pbtake="&lt;i&gt;x&lt;/i&gt;"`);
});
t("once published: the main timetable as before; a timetable for some dates says its name and dates, and opens itself", () => {
  const j = { school: "Sample School", timetable: "2027 Term 1", lessons: 3, classes: 2, teachers: 2, students: 0 };
  assert.strictEqual(Q.publishedSay({ id: null, name: "Main timetable", first: null, last: null }), "Published. Teachers and students now see this timetable.");
  assert.strictEqual(Q.publishedSay(undefined), "Published. Teachers and students now see this timetable.");
  assert.strictEqual(Q.publishedSay({ id: "a1a1a1a1a1a1", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" }), "Published Orientation week for Mon 4 – Fri 8 Jan 2027.");
  const m = Q.publishedMsg(Object.assign({ published: true, published_as: { id: null, name: "Main timetable", first: null, last: null } }, j));
  has(m, "Published. Teachers and students now see this timetable."); has(m, `<a href="/timetable" target="_blank">`);
  const v = Q.publishedMsg(Object.assign({ published: true, published_as: { id: "a1a1a1a1a1a1", name: "Orientation week", first: "2027-01-04", last: "2027-01-08" } }, j));
  has(v, "Published Orientation week for Mon 4 – Fri 8 Jan 2027."); has(v, `<a href="/timetable?t=a1a1a1a1a1a1" target="_blank">`); lacks(v, "now see this timetable");
});
t("step 9 is wired to them: no information in its warnings, the choice in place of the old button, the check before the confirm box", () => {
  const p = block("function publishHTML");
  has(p, "ws.filter(w => !w.crit && !w.info)"); has(p, "publishChoiceHTML("); lacks(p, `id="pbPublish"`);
  lacks(src, `confirm("Publish this timetable?`);                                  // the confirm box is pbConfirmText's, after the check
  const go = block("async function pbPublish");
  assert.ok(go.indexOf("pbFetchCheck(") >= 0 && go.indexOf("pbFetchCheck(") < go.indexOf("confirm(pbConfirmText(x.j, c))"), "the check is not asked for before the confirm box");
  has(go, "pbRefusal(x.j)");                                                        // the period times refuse too
  has(go, "publishDraft(c)");
  has(go, "finally { PB.busy = false; pbPaintList(); }");                            // a step drawn while the check was out drew the list's buttons off: on again
  const pd = block("async function publishDraft");
  has(pd, "publishBody(c, Renames.body(RNP.list, RN))");
  has(pd, "PB.busy = false; pbPaintList(); }");                                      // the same after a publish refused, or one that failed
  const off = block("async function pbTakeOff");
  has(off, `"/api/timetables/take-off"`); has(off, "confirm(r.take_off)");
  const op = block("async function pbOpen");
  has(op, "/api/draft/versions/${encodeURIComponent(vid)}/open"); has(op, `stepAt("edit")`);
});
t("the main timetable's own files say t=main: Published now, and a student's PDF on step 5", () => {
  const pp = block("function paintPublished");
  for (const f of ["excel", "zip", "db"]) { has(pp, `href="/files/${f}?t=main"`); lacks(pp, `href="/files/${f}"`); }
  has(pp, "/files/book/${k}?t=main");
  has(src, "/pdf/students/${encodeURIComponent(said.pdf)}?t=main");
});

console.log(`${n} temporary timetable step 8 and 9 checks passed`);
