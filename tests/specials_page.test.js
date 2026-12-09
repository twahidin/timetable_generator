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
const H = load(["WEEK", "MONTHS", "NO_CALENDAR"], ["esc", "fmtDate", "plural", "chipClass", "rowHTML", "listHTML", "periodOptions", "whoHTML", "newFormHTML", "lastFor"],
  ["lastFor", "esc", "fmtDate", "rowHTML", "listHTML", "newFormHTML", "periodOptions"]);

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
console.log(`${n} specials page tests passed`);
