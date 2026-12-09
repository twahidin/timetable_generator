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
const H = load(["WEEK", "MONTHS", "NO_CALENDAR", "MAIN_BACK", "READ_ONLY", "STRONG_NEEDED", "NOBODY_APPROVES", "NEEDS_NOTE", "SAVING"], ["esc", "fmtDate", "plural", "chipClass", "rowHTML", "listHTML", "periodOptions", "whoHTML", "newFormHTML", "lastFor",
  "cellAction", "mainsHTML", "sel", "formFromMain", "formFromLesson", "formFromEmpty", "gridHTML", "lessonFormHTML", "boxHTML", "sendLabel", "sendShown", "actionsHTML", "daysHTML", "approvalHTML", "reliefLine", "canDelete", "enter", "saveRequest"],
  ["formFromMain", "formFromLesson", "formFromEmpty", "lastFor", "esc", "fmtDate", "rowHTML", "listHTML", "newFormHTML", "periodOptions", "cellAction", "gridHTML", "lessonFormHTML", "boxHTML", "sendShown", "sendLabel", "actionsHTML", "daysHTML", "approvalHTML", "canDelete", "enter", "saveRequest", "SAVING"]);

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
t("Change fills the form from the main lesson, group and frees with it; a kept free period does not throw", () => {
  const mains = [{ subject: "Chem", teachers: ["Ms A"], room: "Lab 1", group: "Band 1A" }, { subject: "Bio", teachers: ["Mr B"], room: "Lab 2", group: "Band 1B" }];
  const f = H.formFromMain("2027-01-04", "1A", 3, mains, 0);
  assert.deepStrictEqual([f.name, f.classes, f.p, f.n, f.teachers, f.room, f.group], ["Chem", ["1A"], 3, 1, ["Ms A"], "Lab 1", "Band 1A"]);
  assert.deepStrictEqual(f.frees, { date: "2027-01-04", classes: ["1A"], p: 3, n: 1 });
  assert.strictEqual(H.formFromMain("2027-01-04", "1A", 3, mains, 1).group, "Band 1B");
  const free = H.formFromMain("2027-01-04", "1A", 2, [], 0);
  assert.strictEqual(free.name, ""); assert.deepStrictEqual(free.classes, ["1A"]); assert(free.frees);
  const e = H.formFromLesson({ id: 7, date: "d", p: 1, n: 2, name: "x", classes: ["1A"], teachers: ["T"], room: "R", group: "G1" });
  assert.strictEqual(e.id, 7); assert.strictEqual(e.group, "G1");
  assert(!("frees" in H.formFromEmpty("d", "1A", 0)));
  assert(/if \(f\.group\) body\.group = f\.group/.test(SRC), "the group is sent back");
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
console.log(`${n} specials page tests passed`);
