// Plain-assert tests for static/specials.js (the Special timetable list and the New special timetable form): run with `node tests/specials_page.test.js`.
// The page is one closure, so the pure helpers are cut out of the file by their braces and run on their own (as tests/exams.test.js does).
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const SRC = fs.readFileSync(path.join(__dirname, "..", "static", "specials.js"), "utf8");
function cut(name) {
  const at = SRC.indexOf(`function ${name}(`); assert(at >= 0, name);
  let i = SRC.indexOf("{", at), depth = 0;
  for (; i < SRC.length; i++) { if (SRC[i] === "{") depth++; else if (SRC[i] === "}" && --depth === 0) break; }
  return SRC.slice(at, i + 1);
}
const line = name => { const m = new RegExp(`^\\s*const ${name} = .*;\\s*$`, "m").exec(SRC); assert(m, name); return m[0]; };
const load = (consts, fns, out) => new Function(`${consts.map(line).join("\n")}\n${fns.map(cut).join("\n")}\nreturn {${out.join(",")}};`)();
const H = load(["WEEK", "MONTHS", "NO_CALENDAR", "MAIN_BACK", "READ_ONLY", "STRONG_NEEDED", "NOBODY_APPROVES", "NEEDS_NOTE", "SAVING", "ENTIRE"], ["esc", "fmtDate", "plural", "chipClass", "rowHTML", "listHTML", "periodOptions", "whoHTML", "newFormHTML", "lastFor",
  "cellAction", "mainsHTML", "mainsKey", "runOf", "sel", "isWhole", "formFromMain", "formFromLesson", "formFromEmpty", "gridHTML", "groupChoices", "groupOptions", "lessonFormHTML", "boxHTML", "sendLabel", "sendShown", "actionsHTML", "daysHTML", "approvalHTML", "reliefLine", "canDelete", "enter", "saveRequest", "dayState", "dayBack"],
  ["formFromMain", "formFromLesson", "formFromEmpty", "lastFor", "esc", "fmtDate", "rowHTML", "listHTML", "newFormHTML", "periodOptions", "cellAction", "gridHTML", "groupChoices", "lessonFormHTML", "boxHTML", "sendShown", "sendLabel", "actionsHTML", "daysHTML", "approvalHTML", "canDelete", "enter", "saveRequest", "SAVING", "dayState", "dayBack"]);

let n = 0; const t = (name, f) => { try { f(); } catch (e) { e.message = `${name}: ${e.message}`; throw e; } n++; };
const row = (o) => Object.assign({ id: "ab12cd34ef56", name: "Orientation week", in_charge: "Ms Test Maker", first: "2027-01-04", last: "2027-01-08", who: "Sec 3", periods: "periods 1 to 6",
  lessons: 46, relief: 0, label: "Draft", status: "draft", can_change: true }, o);
const info = (o) => Object.assign({ specials: [], can_make: true, approver: false, strong: false, nobody_approves: false, levels: ["Sec 3", "Sec 4"],
  classes: [["3A", "Sec 3"], ["3B", "Sec 3"], ["4A", "Sec 4"]], teachers: ["Ms Test Maker", "Mr Test Other"], times: [["07:30", "08:10"], ["08:10", "08:50"], ["08:50", "09:30"]], calendar_ok: true }, o);

t("a waiting row shows its state and the lessons needing relief", () => {
  const h = H.rowHTML(row({ label: "Waiting for the Exams and Events committee", status: "waiting", relief: 3 }));
  assert(h.includes("Waiting for the Exams and Events committee"), h);
  assert(h.includes("3 lessons need relief"), h);
  assert(h.includes('href="/specials/ab12cd34ef56"') && h.includes("Orientation week") && h.includes("Ms Test Maker"), h);
  assert(h.includes("Mon 4 Jan") && h.includes("Fri 8 Jan") && h.includes("Sec 3") && h.includes("periods 1 to 6") && h.includes("46 special lessons"), h);
});
t("one lesson needs relief, none says nothing", () => {
  assert(H.rowHTML(row({ relief: 1 })).includes("1 lesson needs relief"));
  assert(!H.rowHTML(row({ relief: 0 })).includes("relief"));
  assert(H.rowHTML(row({ lessons: 1 })).includes("1 special lesson<"), "one lesson, singular");
});
t("a name and a teacher from the server are escaped", () => {
  const h = H.rowHTML(row({ name: "<b>O'Neil</b> & Co", in_charge: '"><img src=x>', who: "<i>3A</i>" }));
  assert(!h.includes("<b>O'Neil") && !h.includes("<img") && !h.includes("<i>3A"), h);
  assert(h.includes("&lt;b&gt;O&#39;Neil&lt;/b&gt; &amp; Co"), h);
});
t("listHTML folds the Ended rows and keeps the others in the open", () => {
  const h = H.listHTML([row({ id: "aaaaaaaaaaaa", name: "Live one" }), row({ id: "bbbbbbbbbbbb", name: "Old one", label: "Ended", status: "approved" })]);
  const at = h.indexOf("<details");
  assert(at > h.indexOf("Live one") && h.indexOf("Ended (1)") > at, h);
  assert(h.indexOf("Old one") > at, "the ended row is inside the fold");
  assert(!h.slice(0, at).includes("Old one"));
  assert(!/<details[^>]* open/.test(h), "folded");
});
t("no rows and no ended: a plain sentence, no fold", () => {
  const h = H.listHTML([]);
  assert(h.includes("No special timetables yet.") && !h.includes("<details"), h);
});
t("the new form has Whole school, a tick per level and Some classes", () => {
  const h = H.newFormHTML(info());
  assert(h.includes("Whole school") && h.includes("Some classes…"), h);
  assert(h.includes('data-level="Sec 3"') && h.includes('data-level="Sec 4"') && !h.includes('data-level="Sec 1"'), h);
  assert((h.match(/data-level="/g) || []).length === 2, "two level ticks");
  assert(h.includes('data-class="3A"') && h.includes('data-class="4A"'), "class ticks grouped by level");
});
t("Start from has the main timetable's lessons checked, and Empty", () => {
  const h = H.newFormHTML(info());
  assert(/<input[^>]*name="start"[^>]*value="main"[^>]* checked/.test(h), h);
  assert(/<input[^>]*name="start"[^>]*value="empty"(?![^>]* checked)/.test(h), h);
  assert(h.includes("The main timetable's lessons in these periods") && h.includes("Empty"), h);
});
t("periods carry their number and clock times, whole days is one choice", () => {
  const h = H.newFormHTML(info());
  assert(h.includes("1 (07:30–08:10)") && h.includes("3 (08:50–09:30)"), h);
  assert(h.includes("Whole days") && /<option value="2"/.test(h), "0-based values");
  assert(H.periodOptions([["07:30", "08:10"]], 0).includes('value="0"'));
});
t("the teacher in charge is a picker only for the Exams and Events right", () => {
  const a = H.newFormHTML(info({ approver: true })), b = H.newFormHTML(info());
  assert(a.includes('data-f="in_charge"') && a.includes("Mr Test Other"), a);
  assert(!b.includes('data-f="in_charge"') && b.includes("You"), b);
});
t("no school calendar: the sentence, and Make it is off", () => {
  const h = H.newFormHTML(info({ calendar_ok: false }));
  assert(h.includes("Set the school calendar in Relief settings first"), h);
  assert(/<button[^>]*data-act="create"[^>]* disabled/.test(h), h);
  assert(!/<button[^>]*data-act="create"[^>]* disabled/.test(H.newFormHTML(info())));
});
t("names from the server are escaped in the form", () => {
  const h = H.newFormHTML(info({ levels: ["<s>Sec</s>"], classes: [["<3A>", "<s>Sec</s>"]], teachers: ["<u>X</u>"], approver: true }));
  assert(!h.includes("<s>") && !h.includes("<u>") && !h.includes("<3A>"), h);
});
t("the last date starts as the first, and is never before it", () => {
  assert.strictEqual(H.lastFor("2027-01-04", ""), "2027-01-04");
  assert.strictEqual(H.lastFor("2027-01-04", "2027-01-02"), "2027-01-04");
  assert.strictEqual(H.lastFor("2027-01-04", "2027-01-08"), "2027-01-08");
  assert.strictEqual(H.lastFor("", ""), "");
  assert(/lastFor\(el\.value, l\.value\)/.test(SRC) && SRC.indexOf("lastFor(el.value") < SRC.indexOf("showDays();\n  }"), "onChange fills it before the school days are asked");
});
/* ------------------------------------------------------------ the page of one special timetable */
const main = (subject, teachers, room) => ({ subject, teachers: teachers || [], room: room || "", group: "Entire Class" });
const cell = (o) => Object.assign({ mains: [], space: true, kept: true, lesson: null, slot: true }, o);
const brk = () => cell({ slot: false, space: true, kept: false });
// 1A: kept Maths, a two-period lesson 7 (periods 2, 3), an empty changed cell, a break; 9Z: outside the space
const grid = () => ({ date: "2027-01-04", day: "Mon", classes: [
  { name: "1A", level: "Sec 1", in_space: true, periods: [cell({ mains: [main("Maths", ["Mr Lee"], "R1")] }), cell({ kept: false, lesson: 7, mains: [main("English")] }), cell({ kept: false, lesson: 7 }),
    cell({ kept: false }), brk()] },
  { name: "9Z", level: "Sec 9", in_space: false, periods: [cell({ space: false, kept: false, mains: [main("Art", ["Ms Ng"])] }), cell({ space: false, kept: false, mains: [main("Art")] }),
    cell({ space: false, kept: false }), brk(), brk()] }] });
const lessons = () => [{ id: 7, date: "2027-01-04", p: 1, n: 2, name: "Welcome <b>assembly</b>", classes: ["1A"], teachers: ["Mr Lim", "Ms Rao"], room: "Hall", group: "Entire Class" }];

t("cellAction: change, edit, add, none, none", () => {
  const g = grid().classes[0].periods, o = grid().classes[1].periods;
  assert.strictEqual(H.cellAction(g[0]), "change");
  assert.strictEqual(H.cellAction(g[1]), "edit");
  assert.strictEqual(H.cellAction(g[3]), "add");
  assert.strictEqual(H.cellAction(g[4]), "none", "a break");
  assert.strictEqual(H.cellAction(o[0]), "none", "outside the space");
});
t("gridHTML: a kept cell with Change, a two-period lesson as one colspan=2 cell, + for an empty changed cell, a break, a cell outside the space", () => {
  const h = H.gridHTML(grid(), { lessons: lessons() });
  assert(h.includes("Maths") && h.includes("Mr Lee") && h.includes("R1"), h);
  assert(/data-act="change"[^>]*data-p="0"|data-p="0"[^>]*data-act="change"/.test(h), "Change on the kept cell");
  assert((h.match(/colspan="2"/g) || []).length === 1, "one cell for the two periods");
  assert((h.match(/Welcome &lt;b&gt;assembly&lt;\/b&gt;/g) || []).length === 1 && !h.includes("<b>assembly"), "name once, escaped");
  assert(h.includes("Hall") && h.includes("Mr Lim"), h);
  assert(h.includes('<span class="plus">+</span>'), "+ for the empty changed cell");
  assert(h.includes("Put the main lesson back"), h);
  assert(/class="[^"]*\bbr\b/.test(h), "a break is drawn");
  assert(/class="[^"]*\bout\b/.test(h), "outside the space is grey");
  const rowA = h.split("<tr").find(r => r.includes(">1A<"));
  assert(!/data-class="9Z"[^>]*data-act/.test(h) && !h.split("<tr").find(r => r.includes(">9Z<")).includes("data-act"), "outside the space has nothing to click");
  assert(rowA.includes('data-act="edit"') && rowA.includes('data-act="add"'), rowA);
});
t("gridHTML: a split kept cell lists both main lessons", () => {
  const g = grid(); g.classes[0].periods[0].mains = [main("Chemistry", ["Ms Test Maker"], "Lab 1"), main("Biology", ["Mr Test Other"], "Lab 2")];
  const h = H.gridHTML(g, { lessons: lessons() });
  for (const x of ["Chemistry", "Ms Test Maker", "Lab 1", "Biology", "Mr Test Other", "Lab 2"]) assert(h.includes(x), x);
});
t("gridHTML: read-only has no Change, no +, no put-back and nothing to click", () => {
  const h = H.gridHTML(grid(), { lessons: lessons(), readonly: true });
  assert(h.includes("Maths") && h.includes("Welcome"), "still shows the lessons");
  assert(!h.includes("<button") && !h.includes("data-act") && !h.includes("Put the main lesson back") && !h.includes(">+<"), h);
});
t("gridHTML: the period heads carry the number and the start time", () => {
  const h = H.gridHTML(grid(), { lessons: lessons(), times: [["07:30", "08:10"], ["08:10", "08:50"], ["08:50", "09:30"], ["09:30", "10:00"], ["10:00", "10:30"]] });
  assert(h.includes("07:30") && h.includes(">1<") || h.includes("1<br>07:30"), h);
});
/* W1 / R39: at 26 periods a class's row merges the periods in a row that show the same main lessons with the same action */
const withId = (id, subject, teachers, room, group) => Object.assign(main(subject, teachers, room), { id }, group ? { group } : {});
const runRow = (periods) => ({ date: "2026-12-14", day: "Odd Mon", classes: [{ name: "3A", level: "Sec 3", in_space: true, periods }] });
const tdsOf = h => h.split("<tbody>")[1].match(/<td[^>]*>/g) || [];
t("W1: a run of 3 equal kept periods is one td with colspan=3 and one Change button carrying p and n", () => {
  const sci = () => [withId(3, "Pure Chemistry", ["Mr Ben Ong"], "Lab 3-08", "3PC1"), withId(4, "Combined Science", ["Ms Grace Yeo"], "3-01", "3CS1")];
  const h = H.gridHTML(runRow([cell({ mains: [withId(1, "English", ["Ms Aisha Rahman"], "3-01")] }), cell({ mains: sci() }), cell({ mains: sci() }), cell({ mains: sci() })]), { lessons: [] });
  const tds = tdsOf(h);
  assert.strictEqual(tds.length, 2, tds.join("\n"));
  assert(/colspan="3"/.test(tds[1]) && !/colspan/.test(tds[0]), tds.join("\n"));
  assert.strictEqual((h.match(/data-act="change"/g) || []).length, 2, "one Change a cell: " + h);
  assert(/<button type="button" class="small" data-act="change" data-class="3A" data-p="1" data-n="3">Change<\/button>/.test(h), h);
  assert(/data-act="change" data-class="3A" data-p="0" data-n="1"/.test(h), h);
  assert.strictEqual((h.match(/Pure Chemistry/g) || []).length, 1, "the band's lessons once, in the one cell");
  const f = H.formFromMain("2026-12-14", "3A", 1, sci(), 0, 3);
  assert.deepStrictEqual([f.p, f.n, f.frees.p, f.frees.n], [1, 3, 1, 3], "Change starts the form with the run's first period and length, and frees the run");
  assert(/const \{ c, q, cell \} = cellOf\(b\); SP\.form = formFromMain\(SP\.date, c, q, cell\.mains, 0, \+b\.getAttribute\("data-n"\) \|\| 1\)/.test(SRC), "the page passes data-n");
});
t("W1: two different main lessons side by side stay two cells, and so do two lessons of one subject with different ids", () => {
  const h = H.gridHTML(runRow([cell({ mains: [withId(1, "English")] }), cell({ mains: [withId(2, "Maths")] }), cell({ mains: [withId(5, "Maths")] }), cell({ mains: [withId(5, "Maths")] })]), { lessons: [] });
  const tds = tdsOf(h);
  assert.strictEqual(tds.length, 3, tds.join("\n"));
  assert(/data-p="0" data-n="1"/.test(h) && /data-p="1" data-n="1"/.test(h) && /data-p="2" data-n="2"/.test(h), h);
});
t("W1: a break splits a run, grey cells outside the space merge, empty changed cells and a kept cell beside an outside one stay apart", () => {
  const m = () => [withId(9, "Maths", ["Mr Lee"])];
  const h = H.gridHTML(runRow([cell({ mains: m() }), cell({ mains: m(), slot: false, kept: false }), cell({ mains: m() }), cell({ mains: m() })]), { lessons: [] });
  const tds = tdsOf(h);
  assert.strictEqual(tds.length, 3, "kept, the break, kept: " + tds.join("\n"));
  assert(/class="cell br"/.test(tds[1]) && !/colspan/.test(tds[0]) && /colspan="2"/.test(tds[2]), tds.join("\n"));
  const out = { space: false, kept: false };
  const g = H.gridHTML(runRow([cell(Object.assign({ mains: m() }, out)), cell(Object.assign({ mains: m() }, out)), cell(Object.assign({ mains: m(), slot: false }, out)), cell({ mains: m() }),
    cell({ kept: false }), cell({ kept: false })]), { lessons: [] });
  const gt = tdsOf(g);
  assert.strictEqual(gt.length, 5, "outside x2 as one, the break, kept, two empty changed cells: " + gt.join("\n"));
  assert(/class="cell main out" colspan="2"/.test(gt[0]) && /class="cell br"/.test(gt[1]) && /class="cell main kept"/.test(gt[2]) && !/colspan/.test(gt[2]), gt.join("\n"));
  assert(/data-act="add"[^>]*data-p="4"/.test(gt[3]) && /data-act="add"[^>]*data-p="5"/.test(gt[4]), "empty changed cells are left as they are");
  const ro = H.gridHTML(runRow([cell({ mains: m() }), cell({ mains: m() })]), { lessons: [], readonly: true });
  assert(/colspan="2"/.test(ro) && !ro.includes("<button"), "read-only merges too, with nothing to click");
});
t("W1: the grid scrolls sideways in its own box with the class column kept in view; periods have a minimum width; names break between words only", () => {
  const h = H.gridHTML(grid(), { lessons: lessons() });
  assert(/^<div class="gridbox"><table class="grid">/.test(h) && h.endsWith("</table></div>"), h.slice(0, 80));
  const css = fs.readFileSync(path.join(__dirname, "..", "static", "style.css"), "utf8");
  assert(/\.sptt \.gridbox\{[^}]*overflow-x:auto/.test(css), "the box scrolls sideways");
  assert(!/\.sptt table\.grid\{[^}]*table-layout:fixed/.test(css) && !/\.sptt \.grid td\{[^}]*overflow-wrap:anywhere/.test(css), "no fixed layout, no letter-by-letter breaks");
  assert(/\.sptt \.grid thead th\{[^}]*width:72px;min-width:72px/.test(css), "each period at least 72px wide");
  assert(/\.sptt \.grid thead th:first-child,\.sptt \.grid tbody th\{[^}]*position:sticky;left:0/.test(css), "the class column stays in view");
  assert(/@media \(max-width:1100px\)\{\.sptt \.cols\{grid-template-columns:minmax\(0,1fr\)\}\}/.test(css), "narrower than 1100px: the form goes under the grid");
});
t("lessonFormHTML lists only the space's classes and ticks the lesson's", () => {
  const sp = { classes: ["1A", "1B"], teachers: ["Mr Lim", "Ms <Rao>"], rooms: ["Hall", "R1"], times: [["07:30", "08:10"], ["08:10", "08:50"], ["08:50", "09:30"]], range: [0, 2] };
  const h = H.lessonFormHTML({ id: 7, date: "2027-01-04", p: 1, n: 2, name: "Assembly", classes: ["1A"], teachers: ["Mr Lim"], room: "Hall" }, sp);
  assert(h.includes('data-lc="1A"') && h.includes('data-lc="1B"') && !h.includes('data-lc="9Z"') && (h.match(/data-lc="/g) || []).length === 2, h);
  assert(/data-lc="1A"[^>]* checked/.test(h) && !/data-lc="1B"[^>]* checked/.test(h), h);
  assert(h.includes("Ms &lt;Rao&gt;") && !h.includes("<Rao>"), "escaped");
  assert(h.includes("none") && h.includes('value="Hall" selected'), h);
  assert(h.includes("Save") && h.includes("Delete") && h.includes("Cancel"), h);
  const fresh = H.lessonFormHTML({ date: "2027-01-04", p: 0, n: 1, name: "", classes: ["1A"], teachers: [], room: "" }, sp);
  assert(!fresh.includes(">Delete<"), "a new lesson has nothing to delete");
  assert(H.lessonFormHTML({ p: 0, n: 1, classes: [] }, ["1A", "1B"]).includes('data-lc="1B"'), "the space may be the list of class names");
});
t("lessonFormHTML: first period and length stay inside the date's periods", () => {
  const sp = { classes: ["1A"], teachers: [], rooms: [], times: [["a", "b"], ["c", "d"], ["e", "f"], ["g", "h"], ["i", "j"]], range: [1, 3] };
  const h = H.lessonFormHTML({ p: 2, n: 1, classes: ["1A"], teachers: [], room: "", name: "" }, sp);
  const first = /data-lf="p"[^>]*>(.*?)<\/select>/s.exec(h)[1], len = /data-lf="n"[^>]*>(.*?)<\/select>/s.exec(h)[1];
  assert.deepStrictEqual([...first.matchAll(/value="(\d+)"/g)].map(m => +m[1]), [1, 2, 3], first);
  assert.deepStrictEqual([...len.matchAll(/value="(\d+)"/g)].map(m => +m[1]), [1, 2], "from period 3 of 4 to 4: at most 2");
});
t("lessonFormHTML: a kept cell with several main lessons offers a choice", () => {
  const sp = { classes: ["1A"], teachers: [], rooms: [], times: [["a", "b"]], range: [0, 0] };
  const h = H.lessonFormHTML({ p: 0, n: 1, classes: ["1A"], teachers: [], room: "", name: "Chemistry", mains: [main("Chemistry"), main("Biology")] }, sp);
  assert(h.includes('data-lf="main"') && h.includes("Biology"), h);
  assert(!H.lessonFormHTML({ p: 0, n: 1, classes: ["1A"], teachers: [], room: "", name: "Maths", mains: [main("Maths")] }, sp).includes('data-lf="main"'));
});
t("boxHTML shows that date's told lines, relief ones marked warn, refusals first", () => {
  const rv = { told: { "2027-01-04": ["17 main lessons make way.", "Mr Lee: Form time with 1C in period 6, and 3B Maths on the main timetable then: relief needed.", "1B has nothing in period 6: the class is free then."], "2027-01-05": ["Other day."] },
    refused: ["1A has two special lessons at once (Mon 4 Jan, period 1)."] };
  const h = H.boxHTML(rv, "2027-01-04");
  assert(h.includes("17 main lessons make way.") && !h.includes("Other day."), h);
  assert(/class="[^"]*warn[^"]*"[^>]*>[^<]*Mr Lee/.test(h) && !/class="[^"]*warn[^"]*"[^>]*>[^<]*17 main/.test(h) && !/warn[^>]*>[^<]*has nothing/.test(h), h);
  assert(h.indexOf("two special lessons at once") < h.indexOf("17 main lessons") && /refused/.test(h), "refusals first, marked");
  assert.strictEqual(H.boxHTML(null, "2027-01-04"), "");
  assert(H.boxHTML({ told: {}, refused: [] }, "2027-01-04").includes("Nothing to say about this day."), "the empty box says so");
  assert(!H.boxHTML({ told: { "2027-01-04": ["<i>x</i> relief needed."] }, refused: ["<u>y</u>"] }, "2027-01-04").includes("<i>"), "escaped");
});
t("Send for approval: off while anything is refused, shown to someone who can change, by state", () => {
  const sp = (status) => ({ special: { status }, can_change: true, readonly: false, review: { refused: [] } });
  assert.strictEqual(H.sendShown(sp("draft")), true);
  assert.strictEqual(H.sendShown(sp("withdrawn")), true);
  assert.strictEqual(H.sendShown(Object.assign(sp("draft"), { can_change: false })), false);
  assert.strictEqual(H.sendShown(Object.assign(sp("draft"), { readonly: true })), false);
  const a = H.actionsHTML(sp("draft")), b = H.actionsHTML(Object.assign(sp("draft"), { review: { refused: ["no"] } }));
  assert(/data-act="send"(?![^>]* disabled)/.test(a) && /data-act="send"[^>]* disabled/.test(b), a + b);
  assert(a.includes("Copy this day to"), a);
  const ro = H.actionsHTML({ special: { status: "draft" }, can_change: false, readonly: true, review: { refused: [] } });
  assert(!ro.includes("<button"), ro);
});
t("the date tabs: one per date, the chosen one marked", () => {
  const h = H.daysHTML(["2027-01-04", "2027-01-05"], "2027-01-05");
  assert(h.includes("Mon 4 Jan") && h.includes("Tue 5 Jan") && /data-date="2027-01-05"[^>]*aria-current|on[^>]*data-date="2027-01-05"|data-date="2027-01-05"[^>]*\bon\b/.test(h), h);
});
/* R41 rewrote this test: a cell of two or more main lessons (a band) starts as the whole class, not as its first lesson's group */
t("Change fills the form from the main lesson and frees with it; a band starts as the whole class; a kept free period does not throw", () => {
  const mains = [{ subject: "Chem", teachers: ["Ms A"], room: "Lab 1", group: "Band 1A" }, { subject: "Bio", teachers: ["Mr B"], room: "Lab 2", group: "Band 1B" }];
  const f = H.formFromMain("2027-01-04", "1A", 3, mains, 0);
  assert.deepStrictEqual([f.name, f.classes, f.p, f.n, f.teachers, f.room, f.group], ["Chem", ["1A"], 3, 1, ["Ms A"], "Lab 1", "Entire Class"]);
  assert.deepStrictEqual(f.frees, { date: "2027-01-04", classes: ["1A"], p: 3, n: 1 });
  assert.strictEqual(H.formFromMain("2027-01-04", "1A", 3, mains, 1).group, "Entire Class", "Fill from picks the name, teachers and room, never the group");
  assert.strictEqual(H.formFromMain("2027-01-04", "1A", 3, mains, 1).name, "Bio");
  const free = H.formFromMain("2027-01-04", "1A", 2, [], 0);
  assert.strictEqual(free.name, ""); assert.deepStrictEqual(free.classes, ["1A"]); assert(free.frees); assert.strictEqual(free.group, "Entire Class");
  const e = H.formFromLesson({ id: 7, date: "d", p: 1, n: 2, name: "x", classes: ["1A"], teachers: ["T"], room: "R", group: "G1" });
  assert.strictEqual(e.id, 7); assert.strictEqual(e.group, "G1");
  assert.strictEqual(H.formFromLesson({ id: 8, date: "d", p: 1, n: 1, name: "x", classes: ["1A"] }).group, "Entire Class");
  assert(!("frees" in H.formFromEmpty("d", "1A", 0))); assert.strictEqual(H.formFromEmpty("d", "1A", 0).group, "Entire Class");
});
/* W3 / R41 (a): the walk's band cell, 3PC1 Pure Chemistry and 3CS1 Combined Science in 3A and 3B, periods 7 to 9 (0-based 6 to 8) */
const band = () => [{ id: 3, subject: "Pure Chemistry", teachers: ["Mr Ben Ong"], room: "Lab 3-08", group: "3PC1" }, { id: 4, subject: "Combined Science", teachers: ["Ms Grace Yeo"], room: "3-01", group: "3CS1" }];
const bandGrid = () => ({ date: "2026-12-14", day: "Odd Mon", classes: ["3A", "3B", "4A"].map(name => ({ name, level: name[0] === "3" ? "Sec 3" : "Sec 4", in_space: name !== "4A",
  periods: Array.from({ length: 10 }, (_, q) => cell({ space: name !== "4A", kept: name !== "4A", mains: name === "4A" ? (q === 6 ? [main("Art", ["Ms Ng"])] : []) : q >= 6 && q <= 8 ? band() : q < 2 ? [main("English", ["Ms Aisha Rahman"])] : [] })) })) });
t("W3: Change on a band cell starts as the whole class; on a cell of one group lesson keeps that group; on a whole-class lesson the whole class", () => {
  const f = H.formFromMain("2026-12-14", "3A", 6, band(), 0);
  assert.strictEqual(f.group, "Entire Class", "a band: the whole class");
  assert.strictEqual(f.name, "Pure Chemistry");
  const one = H.formFromMain("2026-12-14", "3A", 6, [band()[0]], 0);
  assert.strictEqual(one.group, "3PC1", "one group lesson moved: its group goes with it (spec: a group when moved from a group lesson)");
  assert.strictEqual(H.formFromMain("2026-12-14", "3A", 0, [main("English")], 0).group, "Entire Class");
  assert.strictEqual(H.formFromMain("2026-12-14", "3A", 0, [Object.assign(main("English"), { group: "" })], 0).group, "Entire Class", "an empty group is the whole class");
});
t("W3: the lesson form shows who in the class it is for: the whole class, the groups of the ticked classes' main lessons in those periods, and its own group", () => {
  const g = bandGrid();
  const ch = H.groupChoices(g, ["3A", "3B"], 6, 2, "Entire Class");
  assert.deepStrictEqual(ch.map(c => c.value), ["Entire Class", "3PC1", "3CS1"], JSON.stringify(ch));
  assert.deepStrictEqual(ch.map(c => c.label), ["The whole class", "3PC1 (Pure Chemistry)", "3CS1 (Combined Science)"]);
  assert.deepStrictEqual(H.groupChoices(g, ["3A"], 0, 2, "").map(c => c.value), ["Entire Class"], "a whole-class lesson has no group to offer");
  assert.deepStrictEqual(H.groupChoices(g, ["4A"], 6, 1, "").map(c => c.value), ["Entire Class"], "4A's Art is for the whole class");
  assert.deepStrictEqual(H.groupChoices(g, ["3A"], 0, 2, "3XY9").map(c => c.value), ["Entire Class", "3XY9"], "the lesson's own group stays a choice");
  assert.deepStrictEqual(H.groupChoices(g, [], 6, 1, "3PC1").map(c => c.value), ["Entire Class", "3PC1"]);
  const sp = { classes: ["3A", "3B"], teachers: [], rooms: [], times: [], range: [0, 9], groups: ch };
  const h = H.lessonFormHTML(H.formFromMain("2026-12-14", "3A", 6, band(), 0), sp);
  assert(h.includes("Who in the class") && /<select data-lf="group"[^>]*>/.test(h), h);
  assert(/<option value="Entire Class" selected>The whole class<\/option>/.test(h) && h.includes('<option value="3PC1">3PC1 (Pure Chemistry)</option>') && h.includes('<option value="3CS1">3CS1 (Combined Science)</option>'), h);
  const kept = H.lessonFormHTML(H.formFromMain("2026-12-14", "3A", 6, [band()[0]], 0), Object.assign({}, sp, { groups: H.groupChoices(g, ["3A"], 6, 1, "3PC1") }));
  assert(/<option value="3PC1" selected>/.test(kept) && !/value="Entire Class" selected/.test(kept), kept);
  assert(H.lessonFormHTML({ p: 0, n: 1, classes: ["1A"], group: "<b>" }, { classes: ["1A"], groups: H.groupChoices({ classes: [] }, [], 0, 1, "<b>") }).includes('value="&lt;b&gt;" selected'), "escaped");
  assert(H.lessonFormHTML({ p: 0, n: 1, classes: ["1A"] }, ["1A"]).includes('<option value="Entire Class" selected>The whole class</option>'), "no groups given: the whole class alone");
});
t("W3: the group goes from the select (the whole class too, so an old group can be cleared), and Fill from no longer sets it", () => {
  const read = SRC.slice(SRC.indexOf("function readLessonForm"), SRC.indexOf("function readEdit"));
  assert(/group: v\("group"\) \? v\("group"\)\.value : f\.group \|\| ENTIRE/.test(read), read);
  assert(!/if \(f\.group\) body\.group/.test(read), "no longer only when set");
  const fill = SRC.slice(SRC.indexOf(`el.matches('[data-lf="main"]')`), SRC.indexOf("function startOne"));
  assert(fill.length > 0 && !/SP\.form\.group =/.test(fill), fill);
  assert(/\[data-lc\]/.test(SRC.slice(SRC.indexOf("async function onOneChange"))) && /refreshGroups\(\)/.test(SRC), "a change of classes or periods offers that cell's groups");
});
t("the page route is picked by the url", () => {
  assert(SRC.includes("specials\\/([0-9a-f]{12})") && /location\.pathname/.test(SRC), "page chosen by path");
});
t("every save sends the rev: what is sent is built by saveRequest", () => {
  const a = H.saveRequest("ab12cd34ef56", 5, "POST", "/send", {});
  assert.deepStrictEqual(a, { method: "POST", url: "/api/specials/ab12cd34ef56/send", body: { rev: 5 } });
  const b = H.saveRequest("ab12cd34ef56", 5, "POST", "/lessons", { lesson: { n: 1 }, rev: 1 });
  assert.deepStrictEqual(b.body, { lesson: { n: 1 }, rev: 5 }, "the page's rev wins");
  const c = H.saveRequest("ab12cd34ef56", 5, "DELETE", "/lessons/7");
  assert.deepStrictEqual(c, { method: "DELETE", url: "/api/specials/ab12cd34ef56/lessons/7?rev=5" });
  assert.strictEqual(H.saveRequest("ab12cd34ef56", 5, "DELETE", "").url, "/api/specials/ab12cd34ef56?rev=5");
  assert(/saveRequest\(SP\.id, SP\.d\.rev,/.test(SRC), "save builds its call with it");
});
/* ------------------------------------------------------------ approving */
const who = (o) => Object.assign({ approver: false, strong: false, readonly: false, in_charge: false, nobody_approves: false, teachers: ["Ms Test Maker", "Mr Test Other"] }, o);
const spec = (status, o) => Object.assign({ id: "ab12cd34ef56", name: "Orientation week", status, in_charge: "Ms Test Maker" }, o);
const rv = () => ({ lessons: 46, made_way: 85, freed: {}, relief: [{ teacher: "Mr Lee", date: "2027-01-04", p: 5, n: 1, classes: ["3B"], subject: "Maths" }, { teacher: "Ms Ng", date: "2027-01-04", p: 4, n: 1, classes: ["2A"], subject: "History" }],
  rooms: ["Hall"], told: {}, refused: [] });
const btn = (h, act) => new RegExp(`<button[^>]*data-act="${act}"`).test(h);

t("approver, strong, waiting: the four tiles, the relief list, the rooms, Approve and Send back with a note", () => {
  const h = H.approvalHTML(spec("waiting"), rv(), who({ approver: true, strong: true }));
  for (const x of ["46", "special lessons", "85", "main lessons make way", ">2<", "lessons need relief", ">0<", "clashes"]) assert(h.includes(x), x);
  assert(h.includes("Mr Lee — Maths with 3B, Mon 4 Jan, period 6"), h);
  assert(h.includes("Ms Ng — History with 2A, Mon 4 Jan, period 5") && h.includes("Hall"), h);
  assert(btn(h, "approve") && h.includes(">Approve<") && btn(h, "send-back") && h.includes("Send back with a note"), h);
  assert(/<textarea[^>]*data-note/.test(h), "a note box");
  assert(!h.includes("Sign in with your password") && !btn(h, "withdraw"), h);
});
t("the clash tile counts refused", () => {
  const r = rv(); r.refused = ["a", "b", "c"];
  assert(/<b>3<\/b>\s*clashes/.test(H.approvalHTML(spec("waiting"), r, who({ approver: true, strong: true }))));
});
t("approver, strong, changes waiting: Approve and Send back, and Withdraw", () => {
  const h = H.approvalHTML(spec("changes"), rv(), who({ approver: true, strong: true }));
  assert(btn(h, "approve") && btn(h, "send-back") && btn(h, "withdraw") && btn(h, "hand"), h);
});
t("approver by code: STRONG_NEEDED in place of the buttons, the tiles and lists still show", () => {
  const h = H.approvalHTML(spec("waiting"), rv(), who({ approver: true, strong: false }));
  assert(h.includes("Sign in with your password to approve."), h);
  assert(!btn(h, "approve") && !btn(h, "send-back") && !h.includes("<textarea"), h);
  assert(h.includes("special lessons") && h.includes("Mr Lee — Maths") && h.includes("Hall"), h);
  const c = H.approvalHTML(spec("changes"), rv(), who({ approver: true, strong: false }));
  assert(!btn(c, "withdraw") && !btn(c, "hand") && c.includes("Sign in with your password"), c);
  const a = H.approvalHTML(spec("approved"), rv(), who({ approver: true, strong: false }));
  assert(!btn(a, "withdraw") && !btn(a, "hand") && a.includes("Sign in with your password"), a);
  assert((a.match(/Sign in with your password/g) || []).length === 1 && (c.match(/Sign in with your password/g) || []).length === 1, "said once");
});
t("read-only: READ_ONLY, and no form or button", () => {
  for (const status of ["draft", "waiting", "approved", "changes"]) {
    const h = H.approvalHTML(spec(status), rv(), who({ readonly: true, approver: true, strong: true }));
    assert(h.includes("Read-only: the Exams and Events committee approves special timetables."), h);
    assert(!/<button|<textarea|<select|<input/.test(h), h);
  }
});
t("the teacher in charge, waiting, with nobody to approve: NOBODY_APPROVES", () => {
  const h = H.approvalHTML(spec("waiting"), rv(), who({ in_charge: true, nobody_approves: true }));
  assert(h.includes("Nobody can approve it yet: no one has Exams and events ticked on the Admin page today. Ask an admin."), h);
  assert(!H.approvalHTML(spec("waiting"), rv(), who({ in_charge: true })).includes("Nobody can approve"));
  assert(!H.approvalHTML(spec("draft"), rv(), who({ in_charge: true, nobody_approves: true })).includes("Nobody can approve"), "only while waiting");
  assert(!H.approvalHTML(spec("waiting"), rv(), who({ approver: true, strong: true, in_charge: true, nobody_approves: true })).includes("Nobody can approve"), "an approver can");
  assert(!btn(h, "approve"), "no approve button for the maker");
});
t("approved: Withdraw and Hand to another teacher (a select of the teachers)", () => {
  const h = H.approvalHTML(spec("approved"), rv(), who({ approver: true, strong: true }));
  assert(btn(h, "withdraw") && h.includes(">Withdraw<") && btn(h, "hand") && h.includes("Hand to another teacher"), h);
  assert(/<select[^>]*data-hand/.test(h) && h.includes("Mr Test Other") && h.includes('value="Ms Test Maker" selected'), h);
  assert(!btn(h, "approve") && !btn(h, "send-back") && !h.includes("lessons need relief"), "nothing waits, no tiles");
});
t("the maker sees no approval buttons", () => {
  for (const status of ["draft", "waiting", "approved", "changes", "withdrawn"]) {
    const h = H.approvalHTML(spec(status), rv(), who({ in_charge: true }));
    assert(!btn(h, "approve") && !btn(h, "send-back") && !btn(h, "withdraw") && !btn(h, "hand"), status + h);
  }
});
t("approvalHTML escapes what the server sent", () => {
  const r = rv(); r.relief[0].teacher = "<i>T</i>"; r.relief[0].subject = "<u>S</u>"; r.rooms = ["<b>Hall</b>"];
  const h = H.approvalHTML(spec("waiting", { in_charge: "<x>" }), r, who({ approver: true, strong: true, teachers: ["<s>N</s>"] }));
  assert(!/<i>|<u>|<b>Hall|<s>|<x>/.test(h), h);
  assert(H.approvalHTML(spec("waiting"), null, who({ approver: true, strong: true })).includes("Approve"), "a null review still draws");
});
t("Delete this special timetable: shown by the rule", () => {
  const d = (status, o) => H.canDelete(spec(status), who(o));
  assert.strictEqual(d("draft", { in_charge: true }), true);
  assert.strictEqual(d("withdrawn", { in_charge: true }), true);
  assert.strictEqual(d("waiting", { in_charge: true }), false, "with the committee");
  assert.strictEqual(d("approved", { in_charge: true }), false);
  assert.strictEqual(d("waiting", { approver: true, strong: true, in_charge: true }), true, "the exams right, not approved");
  assert.strictEqual(d("draft", { approver: true }), true, "no strong sign-in needed");
  assert.strictEqual(d("approved", { approver: true, strong: true, in_charge: true }), false, "withdraw it first");
  assert.strictEqual(d("changes", { approver: true, strong: true, in_charge: true }), false);
  assert.strictEqual(d("draft", { in_charge: true, readonly: true }), false);
  assert.strictEqual(d("draft", {}), false);
  const yes = H.approvalHTML(spec("draft"), rv(), who({ in_charge: true })), no = H.approvalHTML(spec("approved"), rv(), who({ in_charge: true }));
  assert(btn(yes, "delete-special") && yes.includes("Delete this special timetable"), yes);
  assert(!btn(no, "delete-special"), no);
});
t("double submit: a second saving click while one runs is refused, other clicks are not", () => {
  const st = { busy: false };
  for (const a of ["save", "send", "copy-do", "delete", "delete-special", "approve", "send-back", "withdraw", "hand"]) assert(H.SAVING.includes(a), a);
  assert.strictEqual(H.enter(st, "approve"), true); assert.strictEqual(st.busy, true);
  assert.strictEqual(H.enter(st, "send-back"), false, "another saving button");
  assert.strictEqual(H.enter(st, "approve"), false, "the same button");
  assert.strictEqual(H.enter(st, "day"), true, "a date tab is not a save");
  assert.strictEqual(H.enter(st, "cancel"), true);
  st.busy = false; assert.strictEqual(H.enter(st, "send"), true);
  assert(/finally\s*\{[^}]*SP\.busy = false/.test(SRC), "it is let go when the call ends, whatever the answer");
});
t("a refused copy keeps its box: it closes only on success", () => {
  const at = SRC.indexOf('act === "copy-do"'), body = SRC.slice(at, SRC.indexOf('act === "send"', at));
  assert(!/SP\.copy = false;\s*await save/.test(body), body);
  assert(/save\("POST", "\/copy-day"[^\n]*SP\.copy = false/.test(body), "closed by the success callback");
});

/* I7, M4, M6: the Change name, who or dates form, the checked-again box and the withdraw question */
const E = load(["WEEK", "MONTHS", "SAVING"], ["esc", "fmtDate", "periodOptions", "whoHTML", "sendShown", "editHTML", "editRequest", "droppedText", "withdrawAsk", "stateHTML"],
  ["whoHTML", "periodOptions", "editHTML", "editRequest", "droppedText", "withdrawAsk", "stateHTML", "SAVING"]);
const got = (o) => Object.assign({ can_change: true, readonly: false, levels: ["Sec 3", "Sec 4"], classes: [["3A", "Sec 3"], ["3B", "Sec 3"], ["4A", "Sec 4"]],
  times: [["07:30", "08:10"], ["08:10", "08:50"], ["08:50", "09:30"]],
  special: { id: "ab12cd34ef56", name: "Orientation <week>", who: { whole: false, levels: ["Sec 3"], classes: [] }, first: "2026-10-05", last: "2026-10-09", status: "draft" } }, o);
t("I7: the Change name, who or dates button and form are there only for one who can change it", () => {
  assert.strictEqual(E.editHTML(got({ can_change: false, readonly: true }), false), "");
  assert.strictEqual(E.editHTML(got({ can_change: false, readonly: true }), true), "", "open or not");
  assert.strictEqual(E.editHTML(got({ readonly: true }), true), "");
  const b = E.editHTML(got(), false);
  assert(/<button type="button" data-act="sp-edit">Change name, who or dates<\/button>/.test(b) && !b.includes('id="spEdit"'), b);
  const h = E.editHTML(got(), true);
  assert(h.includes('id="spEdit"') && h.includes("Change name, who or dates") && !h.includes('data-act="sp-edit"'), h);
  assert(h.includes('data-f="name"') && h.includes('value="Orientation &lt;week&gt;"') && h.includes('maxlength="120"'), "the name, escaped: " + h);
  assert(h.includes('data-f="first"') && h.includes('value="2026-10-05"') && h.includes('data-f="last"') && h.includes('value="2026-10-09"'), "the dates");
  assert(h.includes('id="spDays"'), "the school days sentence goes under the dates");
  assert(h.includes(E.whoHTML(got(), got().special.who)), "the who ticks are whoHTML's");
  assert(/<input type="checkbox" data-level="Sec 3" checked>/.test(h) && /<input type="checkbox" data-level="Sec 4">/.test(h), "its levels ticked: " + h);
  assert(/id="spClasses" hidden/.test(h), "no classes picked: the class ticks are folded");
  assert(h.includes(`<select data-f="from" aria-label="From period" disabled>${E.periodOptions(got().times, 0)}</select>`) && h.includes(E.periodOptions(got().times, 2)), "periodOptions");
  assert(/name="periods" value="keep" checked/.test(h) && /name="periods" value="whole"/.test(h) && /name="periods" value="some"/.test(h), "keep each date's periods unless asked");
  assert(h.includes("Keep each date's periods") && h.includes("Whole days"), h);
  assert(/data-act="sp-edit-save"/.test(h) && /data-act="sp-edit-cancel"/.test(h) && h.includes('id="spEditMsg"'), h);
  const c = E.editHTML(got({ special: Object.assign(got().special, { who: { whole: false, levels: [], classes: ["3B", "4A"] } }) }), true);
  assert(/data-some checked/.test(c) && /data-class="3B" checked/.test(c) && /data-class="4A" checked/.test(c) && /data-class="3A">/.test(c) && !/id="spClasses" hidden/.test(c), "some classes: open and ticked: " + c);
  const w = E.editHTML(got({ special: Object.assign(got().special, { who: { whole: true, levels: [], classes: [] } }) }), true);
  assert(/data-whole checked/.test(w) && !/data-level="Sec 3" checked/.test(w), w);
  assert.strictEqual(E.whoHTML(got()), E.whoHTML(got(), undefined), "the new form's ticks start empty, as before");
  assert(!/ checked/.test(E.whoHTML(got())), "nothing ticked without a who");
});
t("I7: the body sends only what changed, with periods as asked (null: whole days)", () => {
  const sp = got().special, v = o => Object.assign({ name: sp.name, who: { whole: false, levels: ["Sec 3"], classes: [] }, first: sp.first, last: sp.last, periods: "keep", from: 0, to: 2 }, o);
  assert.deepStrictEqual(E.editRequest(sp, v()), {}, "nothing changed");
  assert.deepStrictEqual(E.editRequest(sp, v({ name: "  Orientation <week> " })), {}, "spaces round the name are no change");
  assert.deepStrictEqual(E.editRequest(sp, v({ name: "Camp week" })), { name: "Camp week" });
  assert.deepStrictEqual(E.editRequest(sp, v({ who: { whole: false, levels: ["Sec 3", "Sec 4"], classes: [] } })), { who: { whole: false, levels: ["Sec 3", "Sec 4"], classes: [] } });
  assert.deepStrictEqual(E.editRequest(Object.assign({}, sp, { who: { whole: false, levels: ["Sec 4", "Sec 3"], classes: [] } }), v({ who: { whole: false, levels: ["Sec 3", "Sec 4"], classes: [] } })), {}, "the same levels in another order");
  assert.deepStrictEqual(E.editRequest(sp, v({ first: "2026-10-06", last: "2026-10-08" })), { first: "2026-10-06", last: "2026-10-08" });
  assert.deepStrictEqual(E.editRequest(sp, v({ last: "2026-10-16" })), { last: "2026-10-16" });
  const whole = E.editRequest(sp, v({ periods: "whole" }));
  assert.deepStrictEqual(whole, { periods: null }); assert("periods" in whole && JSON.stringify(whole) === '{"periods":null}', "R7: a present null");
  assert.deepStrictEqual(E.editRequest(sp, v({ periods: "some", from: 1, to: 2 })), { periods: [1, 2] });
  assert.deepStrictEqual(E.editRequest(sp, v({ periods: "keep", from: 1, to: 2 })), {}, "keep: from and to are not sent");
  const q = H.saveRequest("ab12cd34ef56", 7, "PUT", "", E.editRequest(sp, v({ name: "Camp week", periods: "whole" })));
  assert.deepStrictEqual(q, { method: "PUT", url: "/api/specials/ab12cd34ef56", body: { name: "Camp week", periods: null, rev: 7 } });
  assert.strictEqual(JSON.stringify(q.body), '{"name":"Camp week","periods":null,"rev":7}', "what goes on the wire: rev, and a present null");
  assert(/sp-edit-save/.test(SRC) && E.SAVING.includes("sp-edit-save") && !E.SAVING.includes("sp-edit"), "its Save is guarded against a double click; opening is not a save");
  const at = SRC.indexOf('act === "sp-edit-save"'), body = SRC.slice(at, SRC.indexOf("else if", at + 30));
  assert(at > 0 && /editRequest\(SP\.d\.special, readEdit\(\)\)/.test(body) && /save\("PUT", "", /.test(body) && /droppedText\(j\.dropped\)/.test(body), "PUT /api/specials/<id> (save adds rev), then the dropped sentence: " + body);
});
t("I7: what was taken out is said in a short plain sentence, after a change of dates and after a change of one day", () => {
  assert.strictEqual(E.droppedText(0), ""); assert.strictEqual(E.droppedText(undefined), "");
  assert.strictEqual(E.droppedText(1), "1 special lesson was taken out: it no longer fits.");
  assert.strictEqual(E.droppedText(3), "3 special lessons were taken out: they no longer fit.");
  const day = SRC.slice(SRC.indexOf("async function onOneChange"), SRC.indexOf("function startOne"));
  assert.strictEqual((day.match(/await save\("POST", "\/day"[^\n]*\n?[^\n]*droppedText\(j\.dropped\)/g) || []).length, 2, "both /day saves say it: " + day);
});
t("M6: Withdraw asks first, naming the timetable and saying it comes off the main timetable at once", () => {
  assert.strictEqual(E.withdrawAsk("Orientation week"), 'Withdraw the special timetable "Orientation week"? It comes off the main timetable at once.');
  const at = SRC.indexOf('act === "withdraw"'), body = SRC.slice(at, SRC.indexOf("else if", at + 20));
  assert(/if \(!confirm\(withdrawAsk\(SP\.d\.special\.name\)\)\) return;\s*await save\("POST", "\/withdraw"/.test(body), body);
});
t("W7: Not on this day asks first when the day holds special lessons, naming the date and how many; No puts the radio back", () => {
  const W = load(["WEEK", "MONTHS", "SAVING"], ["esc", "fmtDate", "offAsk", "enter"], ["offAsk", "enter", "SAVING"]);
  assert.strictEqual(W.offAsk("2026-12-14", 2), "Mon 14 Dec holds 2 special lessons. Take them out?");
  assert.strictEqual(W.offAsk("2026-12-14", 1), "Mon 14 Dec holds 1 special lesson. Take it out?");
  const day = SRC.slice(SRC.indexOf("async function onOneChange"), SRC.indexOf("function startOne"));
  assert(/const held = \(SP\.d\.special\.lessons \|\| \[\]\)\.filter\(x => x\.date === SP\.date\)\.length;/.test(day), "the day's special lessons are counted: " + day);
  assert(/if \(el\.value === "off" && held > 0 && !confirm\(offAsk\(SP\.date, held\)\)\) \{ back\(\); return; \}/.test(day), "asked before the save; No puts the day controls back: " + day);
  assert(!/drawOne/.test(day), "a day change that does not go ahead redraws nothing");
  assert(day.indexOf("confirm(offAsk") < day.indexOf('await save("POST", "/day"'), "asked before anything is saved");
  assert(day.indexOf("confirm(offAsk") < day.indexOf("a.disabled = z.disabled = true"), "asked before the periods are turned off");
  // the day's saves are one saving step at a time, as the buttons are (enter, SP.busy)
  assert(W.SAVING.includes("spday"), "a change of one day is a saving step");
  assert.strictEqual((day.match(/if \(!enter\(SP, "spday"\)\) \{/g) || []).length, 2, "both /day saves wait their turn: " + day);
  assert.strictEqual((day.match(/finally \{ SP\.busy = false; \}/g) || []).length, 2, "and let go, whatever the answer");
  const st = { busy: true }; assert.strictEqual(W.enter(st, "spday"), false);
});
/* W9: a free stretch (no main lesson) is never one wide cell: each period keeps its own Change, starting at length 1 */
t("W9: 4 free kept periods are 4 cells each with Change n=1; a 3-period run of one lesson still merges; a grey run with no lessons still merges", () => {
  const h = H.gridHTML(runRow([cell({ mains: [] }), cell({ mains: [] }), cell({ mains: [] }), cell({ mains: [] })]), { lessons: [] });
  assert.strictEqual(tdsOf(h).length, 4, tdsOf(h).join("\n"));
  assert.strictEqual((h.match(/data-act="change"[^>]*data-n="1"/g) || []).length, 4, h);
  assert(!/colspan/.test(h) && !/data-n="[2-9]/.test(h), h);
  const free = cell({}); delete free.mains;
  assert.strictEqual(tdsOf(H.gridHTML(runRow([free, Object.assign({}, free)]), { lessons: [] })).length, 2, "no mains list at all is free too");
  const m = () => [withId(9, "Maths", ["Mr Lee"])];
  const k = H.gridHTML(runRow([cell({ mains: m() }), cell({ mains: m() }), cell({ mains: m() })]), { lessons: [] });
  assert(/colspan="3"/.test(k) && /data-n="3"/.test(k) && tdsOf(k).length === 1, k);
  const out = { space: false, kept: false };
  const g = H.gridHTML(runRow([cell(Object.assign({ mains: [] }, out)), cell(Object.assign({ mains: [] }, out)), cell(Object.assign({ mains: [] }, out))]), { lessons: [] });
  assert(/colspan="3"/.test(g) && tdsOf(g).length === 1, g);
});
/* W10 / Minors 2, 3: a day change that does not go ahead puts the day controls back to the saved day, and touches nothing else */
t("W10: dayState gives the saved day's kind; dayBack puts radio, selects and disabled back", () => {
  assert.deepStrictEqual(H.dayState([0, 5], 5), { kind: "whole", a: 0, z: 5 });
  assert.deepStrictEqual(H.dayState([1, 3], 5), { kind: "some", a: 1, z: 3 });
  assert.strictEqual(H.dayState(undefined, 5).kind, "off");
  assert.strictEqual(H.dayState(null, 5).kind, "off");
  const mk = (value) => ({ value, checked: false });
  const radios = [mk("whole"), mk("some"), mk("off")], a = { value: "0", disabled: true }, z = { value: "5", disabled: true };
  const root = { querySelectorAll: () => radios, querySelector: s => (s.includes("from") ? a : z) };
  radios[2].checked = true;
  H.dayBack(root, { kind: "some", a: 1, z: 3 });
  assert.deepStrictEqual(radios.map(r => r.checked), [false, true, false]);
  assert.deepStrictEqual([a.value, z.value, a.disabled, z.disabled], ["1", "3", false, false]);
  H.dayBack(root, { kind: "whole", a: 0, z: 5 });
  assert.deepStrictEqual(radios.map(r => r.checked), [true, false, false]);
  assert.deepStrictEqual([a.value, z.value, a.disabled, z.disabled], ["0", "5", true, true]);
});
const pending = [];
pending.push((async () => {
  const body = cut("onOneChange");
  const run = (confirmAnswer, busy, rng) => {
    const log = { drawn: 0, saved: 0, msg: [] };
    const radios = ["whole", "some", "off"].map(v => ({ value: v, checked: v === "off" }));
    const a = { value: "0", disabled: true }, z = { value: "5", disabled: true };
    const root = { querySelectorAll: () => radios, querySelector: s => (s.includes("from") ? a : z) };
    const formInput = { value: "typed by hand" };
    const SP = { d: { times: [1, 2, 3, 4, 5, 6], special: { lessons: [{ date: "2026-12-14" }], days: { "2026-12-14": rng } } }, date: "2026-12-14", busy, form: { name: "x" } };
    const fn = new Function("SP", "$", "confirm", "enter", "offAsk", "save", "oneMsg", "droppedText", "onChange", "refreshGroups", "drawOne", "dayState", "dayBack",
      `return async ${body};`)(SP, () => root, () => confirmAnswer, (st, act) => { if (st.busy) return false; st.busy = true; return true; }, () => "ask?",
      async () => { log.saved++; return { dropped: [] }; }, m => log.msg.push(m), () => "", () => {}, () => {}, () => { log.drawn++; }, H.dayState, H.dayBack);
    const el = { value: "off", matches: s => s === 'input[name="spday"]', closest: () => null };
    return fn({ target: el }).then(() => ({ log, radios, a, z, SP, formInput }));
  };
  await Promise.all([run(false, false, [1, 3]), run(true, true, [1, 3]), run(true, true, [0, 5])]).then(([c, r, w]) => {
    assert.strictEqual(c.log.drawn, 0, "Cancel does not redraw the page"); assert.strictEqual(c.log.saved, 0);
    assert.deepStrictEqual(c.radios.map(x => x.checked), [false, true, false], "Cancel: the radio is back on Periods");
    assert.deepStrictEqual([c.a.value, c.z.value, c.a.disabled, c.z.disabled], ["1", "3", false, false]);
    assert.strictEqual(c.SP.busy, false, "Cancel leaves busy clear");
    assert.strictEqual(r.log.saved, 0); assert.strictEqual(r.SP.busy, true, "a refusal leaves the other save's busy as it was");
    assert.deepStrictEqual(r.radios.map(x => x.checked), [false, true, false], "refused: the radio is back");
    assert.deepStrictEqual([r.a.disabled, r.z.disabled], [false, false]);
    assert.strictEqual(r.log.drawn, 0);
    assert.deepStrictEqual(w.radios.map(x => x.checked), [true, false, false], "refused on a whole day: back on Whole day");
    assert.strictEqual(w.a.disabled, true);
  });
})().catch(e => { e.message = "W10: Cancel/refused day change: " + e.message; throw e; }));
t("M4: the checked-again box draws its lines once: the first is its heading", () => {
  const lines = ["Checked again for the timetable published on Wed 30 Sep:", "Welcome talk on Mon 5 Oct, period 3: 3C is no longer on the timetable.", "Quiz on Tue 6 Oct, period 12: no longer lesson time for 3A."];
  const h = E.stateHTML({ special: { checked: { published_at: "30 Sep 2026, 10:00", lines } } });
  assert.strictEqual((h.match(/Checked again for the timetable published on/g) || []).length, 1, h);
  assert(h.includes("<b>Checked again for the timetable published on Wed 30 Sep:</b>") && !h.includes("10:00"), h);
  assert.strictEqual((h.match(/<li class="warn">/g) || []).length, 2, h);
  assert(h.includes("3C is no longer on the timetable.") && h.includes("no longer lesson time for 3A."), h);
  assert.strictEqual(E.stateHTML({ special: { checked: { published_at: "x", lines: [] } } }), "");
  assert.strictEqual(E.stateHTML({ special: {} }), "");
  assert(E.stateHTML({ special: { note: "<b>Fix it</b>" } }).includes("&lt;b&gt;Fix it"), "the sent-back note still shows");
});
/* W5 / R42: what changed since it was approved, for the maker before sending and for the committee while it waits */
const C = load(["WEEK", "MONTHS", "SAVING", "MANY"], ["esc", "fmtDate", "sendShown", "whoText", "datesText", "rangeText", "lessonWhere", "canon", "cellsOf", "changesSince", "changesHTML"],
  ["changesSince", "changesHTML", "MANY"]);
const ap = () => ({ name: "Orientation week", who: { whole: false, levels: ["Sec 3"], classes: [] }, classes: ["3A", "3B"], first: "2026-12-14", last: "2026-12-18",
  days: { "2026-12-14": [2, 7], "2026-12-15": [2, 7] }, start: "main", changed: { "2026-12-14": { "3A": [6, 7] }, "2026-12-15": {} },
  lessons: [{ id: 1, date: "2026-12-14", p: 6, n: 2, name: "Science fair", classes: ["3A"], teachers: ["Mr Ben Ong"], room: "Hall", group: "Entire Class" },
    { id: 2, date: "2026-12-15", p: 2, n: 1, name: "Welcome talk", classes: ["3A", "3B"], teachers: [], room: "", group: "Entire Class" }] });
const work = (f) => { const w = Object.assign(ap(), { status: "approved" }); w.approved = ap(); if (f) f(w); return w; };
t("W5: changesSince is empty when nothing changed, whatever order the days are in", () => {
  assert.deepStrictEqual(C.changesSince(ap(), ap(), 26), []);
  const w = ap(); w.days = { "2026-12-15": [2, 7], "2026-12-14": [2, 7] };
  assert.deepStrictEqual(C.changesSince(ap(), w, 26), []);
  assert.deepStrictEqual(C.changesSince(null, ap(), 26), []);
});
t("W5: changesSince says the name, the dates, who and a day's periods, one plain line each", () => {
  const w = ap(); w.name = "Walk orientation days"; w.last = "2026-12-16"; w.who = { whole: false, levels: [], classes: ["3A"] };
  w.days = { "2026-12-14": [0, 25], "2026-12-16": [4, 4] }; w.lessons = w.lessons.slice(0, 1);   // the server takes out what no longer fits
  assert.deepStrictEqual(C.changesSince(ap(), w, 26), ["Name: Orientation week → Walk orientation days.", "Dates: Mon 14 Dec to Fri 18 Dec → Mon 14 Dec to Wed 16 Dec.",
    "Who: Sec 3 → 3A.", "Mon 14 Dec: periods 3 to 8 → whole day.", "Tue 15 Dec: periods 3 to 8 → not on this day.", "Wed 16 Dec: not on this day → period 5.",
    "Taken out: Welcome talk, Tue 15 Dec, period 3."]);
  const x = ap(); x.who = { whole: true, levels: [], classes: [] }; x.first = x.last = "2026-12-14";
  assert(C.changesSince(ap(), x, 26).includes("Who: Sec 3 → Whole school.") && C.changesSince(ap(), x, 26).includes("Dates: Mon 14 Dec to Fri 18 Dec → Mon 14 Dec."), C.changesSince(ap(), x, 26).join("|"));
});
t("W5: changesSince says each special lesson added, taken out or changed, matched by id", () => {
  const w = ap();
  w.lessons[0] = Object.assign({}, w.lessons[0], { name: "Science <fair> day", n: 3 });
  w.lessons.splice(1, 1);
  w.lessons.push({ id: 3, date: "2026-12-15", p: 4, n: 2, name: "House games", classes: ["3B"], teachers: [], room: "", group: "Entire Class" });
  w.changed = { "2026-12-14": { "3A": [6, 7, 8] }, "2026-12-15": { "3B": [4, 5] } };
  assert.deepStrictEqual(C.changesSince(ap(), w, 26), ["Added: House games, Tue 15 Dec, periods 5 to 6.", "Taken out: Welcome talk, Tue 15 Dec, period 3.",
    "Changed: Science fair → Science <fair> day, Mon 14 Dec, periods 7 to 9."], "the cells a lesson takes are said by its line, not again");
  const g = ap(); g.lessons[1] = Object.assign({}, g.lessons[1], { group: "3PC1" });
  assert.deepStrictEqual(C.changesSince(ap(), g, 26), ["Changed: Welcome talk, Tue 15 Dec, period 3."], "any field of it");
});
t("W5: a main lesson put back or a cell emptied with no lesson is a line of its own: the card is never empty for a change Send would send", () => {
  const w = ap(); w.changed = { "2026-12-14": { "3A": [6, 7], "3B": [2] }, "2026-12-15": {} };
  assert.deepStrictEqual(C.changesSince(ap(), w, 26), ["Mon 14 Dec: the main lessons that make way changed."]);
  const b = ap(); b.changed = { "2026-12-14": { "3A": [6, 7] }, "2026-12-15": { "3B": [5] } };
  assert.deepStrictEqual(C.changesSince(ap(), b, 26), ["Tue 15 Dec: the main lessons that make way changed."]);
});
t("W5: more than MANY of one kind is one count line", () => {
  assert.strictEqual(C.MANY, 5);
  const w = ap();
  for (let i = 0; i < 6; i++) w.lessons.push({ id: 10 + i, date: "2026-12-14", p: 2, n: 1, name: "Talk " + i, classes: ["3B"], teachers: [], room: "", group: "Entire Class" });
  assert.deepStrictEqual(C.changesSince(ap(), w, 26), ["6 special lessons added."]);
  const d = ap(); d.days = {}; d.changed = {}; d.lessons = [];
  for (let i = 1; i <= 6; i++) d.days[`2026-12-0${i}`] = [0, 25];
  const got = C.changesSince(ap(), d, 26);
  assert.deepStrictEqual(got, ["The periods changed on 8 days.", "Taken out: Science fair, Mon 14 Dec, periods 7 to 8.", "Taken out: Welcome talk, Tue 15 Dec, period 3."], "two taken out: one line each");
  const five = ap(); for (let i = 0; i < 5; i++) five.lessons.push({ id: 20 + i, date: "2026-12-14", p: 2, n: 1, name: "Talk " + i, classes: ["3B"], teachers: [], room: "", group: "Entire Class" });
  assert.strictEqual(C.changesSince(ap(), five, 26).length, 5, "five: one line each");
});
const page = (w, o) => Object.assign({ special: w, can_change: true, readonly: false, approver: false, unsent: true, times: Array.from({ length: 26 }, () => ["07:40", "08:00"]) }, o);
t("W5: the maker's page, approved with changes not sent: Changes not sent yet, the approved copy's name and dates, then the lines", () => {
  const w = work(x => { x.name = "Walk <orientation> days"; });
  const h = C.changesHTML(page(w));
  assert(h.includes("<b>Changes not sent yet</b>"), h);
  assert(h.includes("The approved copy (Orientation week, Mon 14 Dec to Fri 18 Dec) stays on the main timetable until these changes are sent and approved."), h);
  assert(h.includes("<li>Name: Orientation week → Walk &lt;orientation&gt; days.</li>") && !h.includes("<orientation>"), "escaped: " + h);
  assert.strictEqual(C.changesHTML(page(w, { unsent: false })), "", "nothing differs (the server's test): no card");
  assert.strictEqual(C.changesHTML(page(w, { can_change: false, readonly: true })), "", "only one who can send it");
  assert.strictEqual(C.changesHTML(page(Object.assign(w, { approved: null, status: "draft" }))), "", "never approved");
  const same = work(); assert(C.changesHTML(page(same)).includes("Changes not sent yet") && !C.changesHTML(page(same)).includes("<li>"), "the server says it differs: the card, with no line to give");
});
t("W5: changes waiting: for the committee 'Changes waiting for you', for anyone else who sees it 'Changes waiting for the Exams and Events committee', with the same lines", () => {
  const w = work(x => { x.status = "changes"; x.name = "Walk orientation days"; });
  const a = C.changesHTML(page(w, { approver: true, unsent: false }));
  assert(a.includes("<b>Changes waiting for you</b>") && a.includes("<li>Name: Orientation week → Walk orientation days.</li>") && !a.includes("not sent yet"), a);
  const m = C.changesHTML(page(w, { unsent: false }));
  assert(m.includes("<b>Changes waiting for the Exams and Events committee</b>") && m.includes("<li>Name: Orientation week → Walk orientation days.</li>"), m);
  const ro = C.changesHTML(page(w, { can_change: false, readonly: true, unsent: false }));
  assert(ro.includes("Changes waiting for the Exams and Events committee"), "read-only too: " + ro);
  assert.strictEqual(C.changesHTML(page(work(x => { x.status = "waiting"; }), { approver: true })), "", "a first approval: the tiles say it");
  assert(/\$\{editHTML\(d, SP\.edit\)\}\$\{changesHTML\(d\)\}\$\{approvalHTML\(/.test(SRC), "drawn on the page, outside approvalHTML");
});
Promise.all(pending).then(() => { n += pending.length; console.log(`${n} specials page tests passed`); }, e => { console.error(e); process.exit(1); });
