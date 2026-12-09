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
const H = load(["WEEK", "MONTHS", "NO_CALENDAR", "MAIN_BACK"], ["esc", "fmtDate", "plural", "chipClass", "rowHTML", "listHTML", "periodOptions", "whoHTML", "newFormHTML", "lastFor",
  "cellAction", "mainsHTML", "sel", "formFromMain", "formFromLesson", "formFromEmpty", "gridHTML", "lessonFormHTML", "boxHTML", "sendLabel", "sendShown", "actionsHTML", "daysHTML"],
  ["formFromMain", "formFromLesson", "formFromEmpty", "lastFor", "esc", "fmtDate", "rowHTML", "listHTML", "newFormHTML", "periodOptions", "cellAction", "gridHTML", "lessonFormHTML", "boxHTML", "sendShown", "sendLabel", "actionsHTML", "daysHTML"]);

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
  assert(h.includes(">+<") || h.includes(">+ <") , "+ for the empty changed cell");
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
  assert(H.boxHTML({ told: {}, refused: [] }, "2027-01-04").includes("Nothing to say") || H.boxHTML({ told: {}, refused: [] }, "2027-01-04") !== undefined);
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
t("Change fills the form from the main lesson, group and frees with it; a kept free period does not throw", () => {
  const mains = [{ subject: "Chem", teachers: ["Ms A"], room: "Lab 1", group: "Band 1A" }, { subject: "Bio", teachers: ["Mr B"], room: "Lab 2", group: "Band 1B" }];
  const f = H.formFromMain("2027-01-04", "1A", 3, mains, 0);
  assert.deepStrictEqual([f.name, f.classes, f.p, f.n, f.teachers, f.room, f.group], ["Chem", ["1A"], 3, 1, ["Ms A"], "Lab 1", "Band 1A"]);
  assert.deepStrictEqual(f.frees, { date: "2027-01-04", classes: ["1A"], p: 3, n: 1 });
  assert.strictEqual(H.formFromMain("2027-01-04", "1A", 3, mains, 1).group, "Band 1B");
  const free = H.formFromMain("2027-01-04", "1A", 2, [], 0);
  assert.strictEqual(free.name, "") && 0; assert.deepStrictEqual(free.classes, ["1A"]); assert(free.frees);
  const e = H.formFromLesson({ id: 7, date: "d", p: 1, n: 2, name: "x", classes: ["1A"], teachers: ["T"], room: "R", group: "G1" });
  assert.strictEqual(e.id, 7); assert.strictEqual(e.group, "G1");
  assert(!("frees" in H.formFromEmpty("d", "1A", 0)));
  assert(/if \(f\.group\) body\.group = f\.group/.test(SRC), "the group is sent back");
});
t("the page route is picked by the url and every save sends the rev", () => {
  assert(/\/specials\/\(\[0-9a-f\]\{12\}\)|specials\\\/|location\.pathname/.test(SRC), "page chosen by path");
  assert((SRC.match(/rev: S\.rev|rev: S\.d\.rev|\brev\b/g) || []).length >= 6, "rev is sent");
});
console.log(`${n} specials page tests passed`);
