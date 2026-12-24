// Plain-assert tests for Scheduled hours on the Relief page (static/relief-hours.js): run with `node tests/relief_hours.test.js`.
// The page's own HTML and scripts run in a small stand-in for the browser (tests/dom.js), against answers written here.
const assert = require("assert");
const { open, later, run, css } = require("./dom.js");

const URL = "/api/relief/school-hours", FLEX = "Mr Flex Ng", RUTH = "Ms Ruth Goh", TUE = "2027-02-16", WED = "2027-02-24", PHONE = "(max-width:640px)";
const T1 = { id: "t1", name: "Term 1", start: "2027-01-04", end: "2027-03-12", asked: true }, T2 = { id: "t2", name: "Term 2", start: "2027-03-22", end: "2027-05-28", asked: false };
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"], TOLD = "Check these, then press Send.";
const ok = data => ({ status: 200, data }), no = (status, error, more) => ({ status, data: Object.assign({ error }, more) });
const slot = (kind = "school", start = "", end = "") => ({ kind, start, end });
const hours = (week = {}, dates = {}) => ({ two: false, week: Object.assign(Object.fromEntries(DAYS.map(d => [d, slot()])), week), dates });
const twoWeeks = (week = {}, dates = {}) => ({ two: true, week: Object.assign(Object.fromEntries(["Odd", "Even"].flatMap(w => DAYS.map(d => [`${w} ${d}`, slot()]))), week), dates });
const at = d => `2027-01-0${d}T09:15:00+08:00`;
const SENT = hours({ Mon: slot("in", "07:30", "13:00"), Wed: slot("out"), Thu: slot("in", "10:00", "") }, { [TUE]: slot("out"), [WED]: slot("in", "07:30", "12:00") });
const entry = more => Object.assign({ asked: { by: RUTH, at: at(4) }, sent: null, confirmed: null, back: null, change: null, opened: null, kept: null, lessons: [], idle: [] }, more);
const sent = (h = SENT, d = 5, by = FLEX) => ({ hours: h, by, at: at(d) }), confirmed = (h = SENT, d = 6) => ({ hours: h, by: RUTH, at: at(d) });
const view = (mine, more) => Object.assign({ terms: [T1, T2], term: "t1", two: false, mine, unread: false }, more);

/* the Relief page on #hours. first: the GET's answer, or a function of the call; api: "send", "look"... -> an answer, a promise of one, or a function of the call */
async function opened(first, api = {}, more = {}) {
  const p = open("relief.html", { now: "2027-01-07T08:00:00+08:00", hash: more.hash === undefined ? "#hours" : more.hash, more: { FormData, URL: { createObjectURL: b => { p.file = b.of; return "blob:1"; }, revokeObjectURL() {} } }, server: c => {
    if (c.url === "/api/relief/me") return ok(Object.assign({ name: FLEX, depts: [], published: true, today: "2027-01-07", hours_asked: true }, more.me));
    if (c.url.startsWith(URL)) {
      const a = c.method === "GET" ? p.first : p.api[c.url.slice(URL.length + 1)] || (c.url.endsWith("/look") ? ok({ lessons: [] }) : undefined);
      assert.ok(a, `nothing answers ${c.url}`);
      return typeof a === "function" ? a(c) : a;
    }
    return ok({ absences: [], lessons: [], periods: [], covers: [] });
  } });
  Object.assign(p, { first: first.status ? first : typeof first === "function" ? first : ok(first), api });
  p.run("relief-form.js", "relief.js", "relief-hours.js");
  await p.settle();
  p.pane = () => p.text("#pane-hours");
  p.posts = what => p.calls.filter(c => c.method === "POST" && c.url === `${URL}/${what}`);
  p.kind = async (k, v) => p.change(`select[data-k="${k}"]`, v);
  p.time = async (k, side, v) => p.type(`[data-sh="${side}"][data-k="${k}"]`, v);
  p.shown = () => Object.fromEntries(p.all(".sh-form .sh-row").map(r => {   /* what each row of the form says */
    const s = r.querySelector("select"), v = s.typed !== undefined ? s.typed : (s.querySelectorAll("option").find(o => "selected" in o.attrs) || { attrs: {} }).attrs.value;
    const times = r.querySelector(".sh-times"), of = x => r.querySelector(`[data-sh="${x}"]`).value;
    return [s.dataset.k, times.hidden ? v : `${v} ${of("start")}-${of("end")}`];
  }));
  p.addDate = async iso => { if (p.$('[data-sh="add-box"]').hidden) await p.click('[data-sh="add"]'); await p.type('[data-sh="date"]', iso); await p.click('[data-sh="add-go"]'); };
  p.send = () => p.click('[data-ho="send"]');
  p.upload = async (text = "x") => { const el = p.$('[data-sh="file"]'); el.files = [new File([text], "my hours.csv")]; return p.change(el, "C:\\my hours.csv"); };
  p.dirty = () => p.window.Relief.dirtyAny();
  p.leaving = () => { const e = { preventDefault() { this.asked = true; } }; p.window.on.beforeunload.forEach(f => f(e)); return !!e.asked; };
  return p;
}
/* the same page for the relief team: list: [name, entry, gone] each */
const IRENE = "Ms Irene Chua", LEO = "Mr Leonard Teo", PILLAI = "Mdm K. Pillai", HUGO = "Mr Hugo Ong", CONFIRMS = { lessons: [], reliefs: [], shared: [], changes: [] }, AGAIN = "Check them again.";
const PEOPLE = [[FLEX, ["Science"]], [IRENE, ["Maths", "Science"]], [LEO, ["Maths"]], [PILLAI, []], [HUGO, ["Art"]], [RUTH, ["Art"]]].map(([name, depts]) => ({ name, depts }));
const waits = e => !!(e.change || e.sent && !e.back && !e.opened);
const teamView = (list, more) => { const n = list.filter(x => waits(x[1])).length; return view(null, Object.assign({ terms: [Object.assign({}, T1, { asked: false, waiting: n }), Object.assign({}, T2, { waiting: 0 })], list: list.map(([name, e, gone]) => { const { lessons, idle, ...x } = e; return { name, entry: x, gone: !!gone }; }), people: PEOPLE, fat: [FLEX, IRENE, LEO], fat_role: "Flexi Adjunct Teacher" }, more)); };
async function team(list, api = {}, more = {}) {
  const p = await opened(Array.isArray(list) ? teamView(list, more.view) : list, Object.assign({ look: ok(CONFIRMS) }, api), { me: Object.assign({ name: HUGO, hours_asked: false, can_team: true, hours_waiting: 0 }, more.me) });
  p.rows = () => p.all("#slList .sl-row").map(r => p.text(r.querySelector("b")));
  p.row = name => p.all("#slList .sl-row").find(r => r.dataset.name === name);
  p.says = name => p.text(p.row(name));
  p.acts = name => p.row(name).querySelectorAll("button").map(b => p.text(b));
  p.press = (name, label) => p.click(p.row(name).querySelectorAll("button").find(b => p.text(b) === label));
  p.panel = () => (p.$("#slPanel").hidden ? "" : p.text("#slPanel"));
  p.go = label => p.click("#slPanel button", label);
  p.btn = label => p.all("#slPanel button").find(b => p.text(b) === label);
  p.box = name => p.all('#slPanel [data-sl="tick"]').find(b => b.dataset.name === name);
  p.reads = () => p.calls.filter(c => c.method === "GET" && c.url.startsWith(URL)).length;
  p.back = async () => { await p.click("#tab-mine"); await p.click("#tab-hours"); };
  return p;
}
const has = (p, ...texts) => texts.forEach(x => assert.ok(p.pane().includes(x), `${x} not in: ${p.pane()}`));
const hasNot = (p, ...texts) => texts.forEach(x => assert.ok(!p.pane().includes(x), `${x} in: ${p.pane()}`));
const all = []; const t = (name, f) => all.push([name, f]);
const SCHOOL = Object.fromEntries(DAYS.map(d => [d, "school"]));

t("the tab: after Reliefs I'm covering, for someone asked and for the relief team, opened by its address", async () => {
  let p = await opened(view(entry()));
  assert.ok(!p.$("#pane-hours").hidden && !p.$("#tab-hours").hidden); assert.strictEqual(p.text("#tab-hours"), "Scheduled hours");
  const ids = p.all("#tabs button").map(b => b.id); assert.strictEqual(ids.indexOf("tab-hours"), ids.indexOf("tab-covering") + 1);
  p = await opened(view(entry()), {}, { me: { hours_asked: false } }); assert.ok(p.$("#tab-hours").hidden && p.$("#pane-hours").hidden); assert.ok(!p.calls.some(c => c.url.startsWith(URL)));
  p = await team([]); assert.ok(!p.$("#tab-hours").hidden);
  has(p, "Nobody has been asked for their hours here yet."); assert.deepStrictEqual(p.all("#pane-hours button").filter(b => p.text(b)).map(b => p.text(b)), ["+ Ask a teacher"]); hasNot(p, "You have not been asked");
});
t("not sent yet: the form starts at school hours every day, one week", async () => {
  const p = await opened(view(entry()));
  has(p, "Scheduled hours", "Term 1", "The relief team asked for your hours. Until they confirm them, school hours apply.", "Each week", "Dates that are different");
  assert.deepStrictEqual(p.shown(), SCHOOL); assert.ok(!p.$('[data-sh="two"]') && !p.$('[data-ho="term"]') && !p.dirty() && !p.leaving());
  assert.deepStrictEqual(p.posts("look"), [], "nothing was changed: nothing is asked");
});
t("every control has a label", async () => {
  const p = await opened(view(entry({ sent: sent(), back: { note: "x", by: RUTH, at: at(6) } }), { two: true, terms: [T1, Object.assign({}, T2, { asked: true })] }));
  await p.click('[data-sh="add"]');
  const controls = p.all("#pane-hours select, #pane-hours input"); assert.ok(controls.length > 20);
  for (const c of controls) assert.ok(c.attrs["aria-label"] || c.closest("label") || c.id && p.$(`label[for="${c.id}"]`), c.outerHTML);
  for (const b of p.all("#pane-hours button")) assert.ok(b.attrs["aria-label"] || p.text(b));
});
t("two weeks: the tick copies the week to both; unticking asks, and keeps the odd week", async () => {
  const p = await opened(view(entry(), { two: true })), tick = '[data-sh="two"]';
  has(p, "Odd and even weeks are different"); await p.kind("Mon", "out"); await p.kind("Tue", "in"); await p.time("Tue", "start", "09:00");
  await p.change(tick, true); has(p, "Odd weeks", "Even weeks");
  assert.deepStrictEqual(p.shown(), { "Odd Mon": "out", "Odd Tue": "in 09:00-", "Odd Wed": "school", "Odd Thu": "school", "Odd Fri": "school", "Even Mon": "out", "Even Tue": "in 09:00-", "Even Wed": "school", "Even Thu": "school", "Even Fri": "school" });
  await p.kind("Odd Fri", "out"); await p.time("Even Tue", "start", "10:00"); assert.strictEqual(p.shown()["Odd Tue"], "in 09:00-", "each week is its own");
  await p.change(tick, false); has(p, "Use the odd week for every week?"); assert.ok(p.$(tick).checked); assert.strictEqual(Object.keys(p.shown()).length, 10, "nothing goes before the answer");
  await p.click("button", "Keep both weeks"); hasNot(p, "Use the odd week for every week?"); assert.strictEqual(p.shown()["Even Tue"], "in 10:00-");
  await p.change(tick, false); await p.click("button", "Use the odd week"); assert.ok(!p.$(tick).checked);
  assert.deepStrictEqual(p.shown(), { Mon: "out", Tue: "in 09:00-", Wed: "school", Thu: "school", Fri: "out" });
});
t("hours of two weeks on a timetable that has one now can still be made one", async () => {
  const p = await opened(view(entry({ confirmed: confirmed(twoWeeks({ "Odd Mon": slot("out") })), opened: { by: RUTH, at: at(6) } })));
  await p.change('[data-sh="two"]', false); await p.click("button", "Use the odd week"); assert.strictEqual(p.shown().Mon, "out");
});
t("the times show only for In with times, and choosing never draws the boxes again", async () => {
  const p = await opened(view(entry())), box = p.$('[data-sh="start"][data-k="Mon"]'), other = p.$('[data-sh="end"][data-k="Tue"]');
  assert.ok(box.closest(".sh-times").hidden); await p.kind("Mon", "in"); assert.ok(!box.closest(".sh-times").hidden && other.closest(".sh-times").hidden);
  await p.time("Mon", "start", "09:00"); await p.kind("Mon", "out"); assert.ok(box.closest(".sh-times").hidden); await p.kind("Mon", "in");
  assert.strictEqual(p.shown().Mon, "in 09:00-", "what was typed is still there"); assert.strictEqual(p.$('[data-sh="start"][data-k="Mon"]'), box);
});
t("a date is added in its place, changed and removed; twice, outside the term or on a weekend is refused", async () => {
  const p = await opened(view(entry())), tuesday = '[data-sh="end"][data-k="Tue"]', box = p.$(tuesday), dates = () => Object.keys(p.shown()).slice(5);
  await p.addDate(WED); assert.strictEqual(p.shown()[WED], "out"); has(p, "Wed 24 Feb"); assert.strictEqual(p.focus(), p.$(`select[data-k="${WED}"]`));
  const typed = p.$(`[data-sh="start"][data-k="${WED}"]`);
  await p.addDate(TUE); assert.deepStrictEqual(dates(), [TUE, WED]); assert.ok(p.$(tuesday) === box && p.$(`[data-sh="start"][data-k="${WED}"]`) === typed, "the other rows are not drawn again");
  await p.kind(WED, "in"); await p.time(WED, "end", "12:00"); assert.strictEqual(p.shown()[WED], "in -12:00");
  await p.addDate(TUE); has(p, "Tue 16 Feb is already in the list."); assert.deepStrictEqual(dates(), [TUE, WED]); assert.strictEqual(p.$('[data-sh="date"]').value, TUE);
  for (const [iso, why] of [["2027-03-15", "Mon 15 Mar is not in Term 1."], ["2027-02-20", "Sat 20 Feb is not a school day in the calendar."], ["", "Choose a date."]]) { await p.addDate(iso); has(p, why); assert.strictEqual(dates().length, 2); }
  await p.click('[data-sh="add-off"]'); hasNot(p, "Choose a date.");
  await p.click(`[data-sh="remove"][data-k="${TUE}"]`); assert.deepStrictEqual(dates(), [WED]); assert.strictEqual(p.focus(), p.$('[data-sh="add"]'));
  await p.click('[data-sh="add"]'); await p.type('[data-sh="date"]', TUE); await p.key(p.$('[data-sh="date"]'), "Enter"); assert.deepStrictEqual(dates(), [TUE, WED]);
});
t("Send posts exactly the hours, once, and the page is then what the server answered", async () => {
  const wait = later(), p = await opened(view(entry()), { send: wait.answer });
  await p.kind("Mon", "in"); await p.time("Mon", "start", "07:30"); await p.time("Mon", "end", "13:00"); await p.kind("Wed", "in"); await p.time("Wed", "start", "09:00"); await p.kind("Wed", "out");
  await p.kind("Thu", "in"); await p.time("Thu", "start", "10:00"); await p.addDate(WED); await p.kind(WED, "in"); await p.time(WED, "start", "07:30"); await p.time(WED, "end", "12:00"); await p.addDate(TUE);
  assert.ok(p.dirty() && p.leaving()); await p.send(); await p.send();
  assert.deepStrictEqual(p.posts("send").map(c => c.body), [{ term: "t1", hours: SENT }]); assert.deepStrictEqual(Object.keys(p.posts("send")[0].body.hours.dates), [TUE, WED]);
  assert.ok(p.$(".sh-form").disabled, "nothing more can be typed while it is sent"); assert.ok(p.dirty());
  wait.give(200, view(entry({ sent: sent() }))); await p.settle();
  has(p, "Sent.", "Waiting for the relief team"); assert.ok(!p.$(".sh-form") && !p.dirty() && !p.leaving());
  await p.tick(5000); assert.strictEqual(p.posts("look").length, 0, "a question about what was sent is dropped");
});
t("a refusal keeps everything typed, says why and reads again how things are", async () => {
  const p = await opened(view(entry()), { send: no(400, "On Mon, the from time must be before the to time.") });
  await p.kind("Mon", "in"); await p.time("Mon", "start", "13:00"); await p.time("Mon", "end", "09:00"); const box = p.$('[data-sh="end"][data-k="Mon"]');
  await p.send(); has(p, "On Mon, the from time must be before the to time."); assert.strictEqual(p.shown().Mon, "in 13:00-09:00"); assert.strictEqual(p.$('[data-sh="end"][data-k="Mon"]'), box);
  assert.ok(p.dirty() && !p.$(".sh-form").disabled && !p.$('[data-ho="send"]').disabled);
  p.api.send = new Error("nobody"); await p.send(); has(p, "Could not reach the server."); assert.ok(p.dirty());
  p.api.send = no(401, "Please sign in again."); await p.send(); has(p, "Sign in again (opens a new tab)"); assert.strictEqual(p.shown().Mon, "in 13:00-09:00");
  await p.time("Mon", "end", "14:00"); hasNot(p, "Please sign in again.");
});
t("the team filled them in while they were typed: said, and what was typed is there until it is left", async () => {
  const p = await opened(view(entry()), { send: no(400, "Your hours are with the relief team. Ask to change them first.") });
  await p.kind("Fri", "out"); p.first = ok(view(entry({ sent: sent(SENT, 6, RUTH) }))); await p.send();
  has(p, "Your hours are with the relief team.", "what you typed here cannot be sent"); assert.strictEqual(p.shown().Fri, "out"); assert.ok(!p.$('[data-ho="send"]') && p.dirty());
  await p.click("button", "Leave what I typed"); assert.ok(!p.$(".sh-form") && !p.dirty()); has(p, `${RUTH} filled these in for you`, "In 07:30 to 13:00", "Ask to change my hours");
});
t("half a time, or a date not added yet, is said before anything is sent", async () => {
  const p = await opened(view(entry())), box = p.$('[data-sh="start"][data-k="Mon"]');
  await p.kind("Mon", "in"); box.validity = { badInput: true }; await p.send(); has(p, "On Mon, finish the time or clear it."); assert.strictEqual(p.posts("send").length, 0);
  box.validity = { badInput: false }; await p.click('[data-sh="add"]'); await p.type('[data-sh="date"]', TUE); await p.send(); has(p, "Press Add for the date you typed, or Back to leave it out."); assert.strictEqual(p.posts("send").length, 0);
  await p.kind("Mon", "school"); assert.ok(p.dirty(), "a date typed and not added counts as typed");
});
t("the states, each with what applies until then", async () => {
  let p = await opened(view(entry({ sent: sent() })));
  has(p, "Sent on Tue 5 Jan. Waiting for the relief team to confirm.", "Until then, school hours apply.");
  p = await opened(view(entry({ sent: sent(), confirmed: confirmed(hours(), 4) }))); has(p, "Waiting for the relief team", `Until then, the hours confirmed by ${RUTH} on Mon 4 Jan apply.`, "In 07:30 to 13:00");
  p = await opened(view(entry({ confirmed: confirmed() }))); has(p, `Confirmed by ${RUTH} on Wed 6 Jan. These hours apply.`); hasNot(p, "Until then", "Waiting");
  p = await opened(view(entry({ sent: sent(), back: { note: "Which Friday?", by: RUTH, at: at(6) } }))); has(p, "sent these back on Wed 6 Jan: “Which Friday?”", "Until the new ones are confirmed, school hours apply."); assert.strictEqual(p.shown().Mon, "in 07:30-13:00"); assert.strictEqual(p.shown()[TUE], "out");
  p = await opened(view(entry({ confirmed: confirmed(), opened: { by: RUTH, at: at(7) } }))); has(p, "The relief team opened your hours for changes on Thu 7 Jan.", `Until the new ones are confirmed, the hours confirmed by ${RUTH} on Wed 6 Jan apply.`); assert.strictEqual(p.shown().Wed, "out");
  p = await opened(view(entry({ sent: sent(hours({ Fri: slot("out") })), confirmed: confirmed(), opened: { by: RUTH, at: at(7) } }))); assert.strictEqual(p.shown().Fri, "out", "the sent hours, not the confirmed ones");
  p = await opened(view(entry({ confirmed: confirmed(), change: { note: "No Fridays", by: FLEX, at: at(7) } }))); has(p, "You asked to change them on Thu 7 Jan: “No Fridays”"); assert.ok(!p.$('[data-ho="ask"]') && !p.$(".sh-form"));
  p = await opened(view(entry({ confirmed: confirmed(), kept: { by: RUTH, at: at(7) } }))); has(p, "The relief team kept your hours as they are on Thu 7 Jan."); assert.ok(p.$('[data-ho="ask"]'));
  p = await opened(view(entry({ confirmed: confirmed(SENT, 7), kept: { by: RUTH, at: at(6) } }))); hasNot(p, "kept your hours");
  p = await opened(view(entry({ opened: { by: RUTH, at: at(7) } }))); has(p, "The relief team asked for your hours."); assert.deepStrictEqual(p.shown(), SCHOOL);
});
t("locked: the hours without controls, the lessons they leave out, and a request to change with its note", async () => {
  const LESSON = "You teach 3B English on Wed, 11:00 to 12:00, when you are not in", p = await opened(view(entry({ sent: sent(), lessons: [LESSON], idle: [TUE] })), { "ask-change": no(400, "Keep it under 300 characters.") });
  assert.strictEqual(p.all("#pane-hours input, #pane-hours select").length, 0); assert.deepStrictEqual(p.all("#pane-hours button").map(b => p.text(b)), ["Ask to change my hours"]);
  assert.deepStrictEqual(p.all(".sh-read .sh-row").map(r => p.text(r)), ["Mon In 07:30 to 13:00", "Tue School hours", "Wed Not in", "Thu In from 10:00", "Fri School hours", "Tue 16 Feb Not in Does nothing now: not a school day in this term.", "Wed 24 Feb In 07:30 to 12:00"]); has(p, LESSON);
  await p.click("button", "Ask to change my hours"); assert.ok(p.$(`label[for="${p.$('[data-ho="note"]').id}"]`) && p.focus() === p.$('[data-ho="note"]')); assert.ok(!p.dirty());
  await p.click('[data-ho="ask-go"]'); has(p, "Say what will change."); assert.strictEqual(p.posts("ask-change").length, 0);
  await p.type('[data-ho="note"]', "Fridays off <b>now"); assert.ok(p.dirty()); await p.click('[data-ho="ask-go"]'); has(p, "Keep it under 300 characters."); assert.strictEqual(p.$('[data-ho="note"]').value, "Fridays off <b>now");
  const box = p.$('[data-ho="note"]'); await p.click("#tab-mine"); await p.click("#tab-hours"); assert.strictEqual(p.$('[data-ho="note"]'), box, "reading again does not draw it again");
  p.api["ask-change"] = ok(view(entry({ sent: sent(), change: { note: "Fridays off <b>now", by: FLEX, at: at(7) } }))); await p.key(box, "Enter");
  assert.deepStrictEqual(p.posts("ask-change")[1].body, { term: "t1", note: "Fridays off <b>now" }); has(p, "You asked to change them on Thu 7 Jan: “Fridays off <b>now”"); assert.ok(!p.dirty() && !p.$('[data-ho="note"]'));
});
t("the lessons left out: that they can still be sent is said only while they can", async () => {
  const LESSON = "You teach 3B English on Wed", STILL = "You can still send them", lessons = [LESSON];
  for (const e of [{ sent: sent() }, { confirmed: confirmed() }]) { const p = await opened(view(entry(Object.assign({ lessons }, e)))); has(p, LESSON, "These hours leave out lessons of yours. The lessons stay yours."); hasNot(p, STILL); }
  const p = await opened(view(entry({ lessons, sent: sent(), back: { note: "x", by: RUTH, at: at(6) } }))); has(p, LESSON, `${STILL}, and the lessons stay yours.`);
  await p.kind("Mon", "out"); p.first = ok(view(entry({ lessons, sent: sent(SENT, 7, RUTH) }))); await p.click("#tab-mine"); await p.click("#tab-hours"); has(p, "so what you typed here cannot be sent", LESSON); hasNot(p, STILL);
});
t("the lessons left out are named a moment after the last change, only the latest answer, and Send still works", async () => {
  const LESSON = "You teach 3B English on Wed, 11:00 to 12:00, when you are not in", one = later(), two = later(), waits = [one, two], p = await opened(view(entry()), { look: () => waits.shift().answer, send: ok(view(entry({ sent: sent() }))) });
  await p.kind("Mon", "out"); await p.tick(200); await p.kind("Wed", "out"); assert.strictEqual(p.posts("look").length, 0); await p.tick(1500); assert.strictEqual(p.posts("look").length, 1);
  assert.deepStrictEqual(p.posts("look")[0].body, { term: "t1", hours: hours({ Mon: slot("out"), Wed: slot("out") }) });
  await p.kind("Mon", "school"); await p.tick(1500); two.give(200, { lessons: [LESSON] }); await p.settle(); has(p, LESSON, "You can still send them"); one.give(200, { lessons: ["old"] }); await p.settle(); hasNot(p, "old"); has(p, LESSON);
  p.api.look = new Error("nobody"); await p.kind("Fri", "out"); await p.tick(1500); has(p, LESSON, "Could not check again which lessons these hours leave out."); assert.ok(!p.$('[data-ho="send"]').disabled);
  await p.send(); assert.strictEqual(p.posts("send").length, 1);
});
t("hours the server refuses are said where the lessons are named, before Send, and do not stop it", async () => {
  const WHY = "Mon 8 Feb is not a school day in the calendar.", p = await opened(view(entry()), { look: no(400, WHY), send: no(400, WHY) });
  await p.addDate("2027-02-08"); await p.tick(1500); assert.strictEqual(p.text('[data-sh="lessons"]'), WHY); await p.send(); assert.strictEqual(p.posts("send").length, 1);
  p.api.look = ok({ lessons: [] }); await p.click('[data-sh="remove"]'); await p.tick(1500); hasNot(p, WHY); assert.strictEqual(p.text('[data-sh="lessons"]'), "");
  for (const a of [new Error("nobody"), no(500, "Broken."), no(401, "Please sign in again.")]) { p.api.look = a; await p.kind("Mon", p.shown().Mon === "out" ? "school" : "out"); await p.tick(1500); assert.strictEqual(p.text('[data-sh="lessons"]'), "Could not check again which lessons these hours leave out."); }
});
t("hours sent back: the lessons they leave out are named at once", async () => {
  const p = await opened(view(entry({ sent: sent(), back: { note: "x", by: RUTH, at: at(6) }, lessons: ["You teach 3B English on Wed"], idle: [TUE] })));
  has(p, "You teach 3B English on Wed", "Does nothing now: not a school day in this term."); assert.strictEqual(p.all(".sh-idle").length, 1); assert.strictEqual(p.shown()[TUE], "out", "it stays in the form");
});
t("an upload fills the form and sends nothing; the same file can be chosen again", async () => {
  const p = await opened(view(entry(), { two: true }), { "read-csv": ok({ hours: twoWeeks({ "Even Mon": slot("in", "09:00", "") }, { [TUE]: slot("out") }) }) });
  assert.strictEqual(p.$('[data-sh="file"]').attrs.accept.split(",")[0], ".csv"); await p.kind("Fri", "out"); await p.click("button", "Upload a CSV"); assert.strictEqual(p.pressed[0], p.$('[data-sh="file"]'));
  const el = await p.upload("Day"), body = p.posts("read-csv")[0].body; assert.strictEqual(body.get("term"), "t1"); assert.strictEqual(body.get("file").name, "my hours.csv"); assert.strictEqual(body.get("name"), null); assert.strictEqual(el.value, "");
  has(p, TOLD); assert.ok(p.$('[data-sh="two"]').checked && p.dirty()); assert.strictEqual(p.shown()["Even Mon"], "in 09:00-"); assert.strictEqual(p.shown()["Odd Fri"], "school"); assert.strictEqual(p.shown()[TUE], "out");
  assert.strictEqual(p.posts("send").length, 0); await p.tick(1500); assert.strictEqual(p.posts("look").length, 1); await p.upload(); assert.strictEqual(p.posts("read-csv").length, 2);
});
t("Send waits while a file is being read, then sends the file's hours", async () => {
  const wait = later(), p = await opened(view(entry()), { "read-csv": wait.answer, send: ok(view(entry({ sent: sent() }))) });
  await p.upload(); assert.ok(p.$('[data-ho="send"]').disabled); await p.send(); assert.strictEqual(p.posts("send").length, 0); assert.ok(p.dirty());
  wait.give(200, { hours: SENT }); await p.settle(); assert.ok(!p.$('[data-ho="send"]').disabled && !p.$(".sh-form").disabled); has(p, TOLD); await p.send(); assert.deepStrictEqual(p.posts("send")[0].body.hours, SENT);
  const bad = await opened(view(entry()), { "read-csv": no(400, "Broken.") }); await bad.upload(); assert.ok(!bad.$('[data-ho="send"]').disabled, "a refused file gives Send back");
});
t("a file's answer that comes after the form was locked or stopped changes nothing", async () => {
  const form = async () => { const wait = later(), p = await opened(view(null), { "read-csv": wait.answer }, { me: { hours_asked: false, can_team: true } });
    const f = p.window.Relief.hoursForm(p.$("#pane-hours"), { hours: hours(), two: false, term: T1, name: RUTH }); await p.upload(); return { p, f, give: async () => { wait.give(200, { hours: SENT }); await p.settle(); } }; };
  let { p, f, give } = await form(); assert.strictEqual(f.why(), "The file is still being read. Wait a moment, then try again.");
  f.lock(true); await give(); assert.ok(p.$(".sh-form").disabled, "the caller's lock stands"); assert.deepStrictEqual(p.shown(), SCHOOL); hasNot(p, TOLD); has(p, "The file was not filled in. Upload it again.");
  f.lock(false); assert.ok(!p.$(".sh-form").disabled && f.why() === ""); p.api["read-csv"] = ok({ hours: SENT }); await p.upload(); assert.strictEqual(p.shown().Wed, "out", "and it can be uploaded again");
  ({ p, f, give } = await form()); f.lock(true); f.lock(false); await give(); assert.deepStrictEqual(p.shown(), SCHOOL, "locked and unlocked before the answer"); assert.ok(!f.dirty() && !p.$(".sh-form").disabled);
  ({ p, f, give } = await form()); f.stop(); await give(); assert.deepStrictEqual(p.shown(), SCHOOL); hasNot(p, TOLD); await p.tick(1500); assert.strictEqual(p.posts("look").length, 0);
});
t("a file with bad rows fills in nothing and names each row", async () => {
  const p = await opened(view(entry()), { "read-csv": no(400, "The file could not be read, so nothing was filled in.", { rows: [{ row: 3, text: "25 is not a time like 15:00." }, { row: 5, text: "<b>x is not a weekday." }] }) });
  await p.kind("Fri", "out"); const box = p.$('select[data-k="Fri"]'); await p.upload();
  has(p, "The file could not be read, so nothing was filled in.", "Row 3: 25 is not a time like 15:00.", "Row 5: <b>x is not a weekday."); hasNot(p, TOLD); assert.ok(p.$('select[data-k="Fri"]') === box && !p.$(".sh-form").disabled); assert.deepStrictEqual(p.shown(), Object.assign({}, SCHOOL, { Fri: "out" }));
  p.api["read-csv"] = no(400, "This file is too large. The form is a small file."); await p.upload(); has(p, "This file is too large."); hasNot(p, "Row 3");
});
t("the CSV form is made of the hours on the page and saved under the server's name", async () => {
  const p = await opened(view(entry()), { "form.csv": { status: 200, data: "csv", headers: { "Content-Disposition": 'attachment; filename="scheduled hours Term 1.csv"' } } });
  await p.kind("Fri", "out"); await p.click("button", "Download the CSV form"); assert.deepStrictEqual(p.posts("form.csv")[0].body, { term: "t1", hours: hours({ Fri: slot("out") }) });
  assert.strictEqual(p.pressed[0].download, "scheduled hours Term 1.csv"); assert.strictEqual(p.file, "csv"); hasNot(p, "Making the file…");
  p.api["form.csv"] = no(400, "On Mon, 25:00 is not a time like 15:00."); await p.click("button", "Download the CSV form"); has(p, "On Mon, 25:00 is not a time like 15:00."); assert.strictEqual(p.pressed.length, 1); assert.ok(p.dirty());
});
t("coming back to the tab reads again and keeps what is typed; untouched, it shows what is new", async () => {
  const p = await opened(view(entry())), box = p.$('[data-sh="start"][data-k="Mon"]');
  await p.kind("Mon", "in"); await p.time("Mon", "start", "09:00"); await p.click("#tab-mine"); p.first = ok(view(entry({ sent: sent(), back: { note: "New note", by: RUTH, at: at(6) } }))); await p.click("#tab-hours");
  has(p, "New note"); assert.ok(p.$('[data-sh="start"][data-k="Mon"]') === box && p.dirty()); assert.strictEqual(p.shown().Mon, "in 09:00-");
  p.first = no(500, "Broken."); await p.click("#tab-mine"); await p.click("#tab-hours"); has(p, "Broken."); assert.strictEqual(p.$('[data-sh="start"][data-k="Mon"]'), box);
  const q = await opened(view(entry())); await q.click("#tab-mine"); q.first = ok(view(entry({ sent: sent(), back: { note: "x", by: RUTH, at: at(6) } }))); await q.click("#tab-hours"); assert.strictEqual(q.shown().Wed, "out");
});
t("a choice of term when asked for more than one; with something unsent it asks first", async () => {
  const both = { terms: [T1, Object.assign({}, T2, { asked: true })] }, p = await opened(c => ok(view(c.url.endsWith("term=t2") ? entry({ confirmed: confirmed() }) : entry(), Object.assign({ term: c.url.endsWith("term=t2") ? "t2" : "t1" }, both))));
  const pick = '[data-ho="term"]'; assert.deepStrictEqual(p.all(`${pick} option`).map(o => p.text(o)), ["Term 1, 4 Jan to 12 Mar 2027", "Term 2, 22 Mar to 28 May 2027"]); assert.strictEqual(p.calls.find(c => c.url.startsWith(URL)).url, URL, "it opens on the term the server chooses");
  await p.kind("Mon", "out"); await p.change(pick, "t2"); has(p, "What you typed for Term 1 has not been sent."); assert.strictEqual(p.$(pick).value, "t1"); assert.strictEqual(p.shown().Mon, "out");
  await p.click("button", "Stay on Term 1"); hasNot(p, "has not been sent"); await p.change(pick, "t2"); await p.click("button", "Leave it and open Term 2");
  assert.strictEqual(p.calls[p.calls.length - 1].url, `${URL}?term=t2`); has(p, "Confirmed by"); assert.ok(!p.dirty() && !p.$(".sh-form")); await p.change(pick, "t1"); assert.deepStrictEqual(p.shown(), SCHOOL);
});
t("hours that could not be read: said, and nothing to press; what was typed comes back with them", async () => {
  let p = await opened(view(null, { unread: true })); has(p, "The scheduled hours could not be read."); assert.strictEqual(p.all("#pane-hours button, #pane-hours input, #pane-hours select").length, 0);
  p = await opened(view(entry())); await p.kind("Mon", "out"); await p.click("#tab-mine"); p.first = ok(view(null, { unread: true })); await p.click("#tab-hours"); assert.ok(p.$("#shForm").hidden && !p.$('[data-ho="send"]') && p.dirty());
  p.first = ok(view(entry())); await p.click("#tab-mine"); await p.click("#tab-hours"); assert.ok(!p.$("#shForm").hidden); assert.strictEqual(p.shown().Mon, "out");
});
t("while a request to change is sent its box stays, with what is in it, and takes nothing more", async () => {
  const wait = later(), p = await opened(view(entry({ confirmed: confirmed() })), { "ask-change": wait.answer }); await p.click("button", "Ask to change my hours"); await p.type('[data-ho="note"]', "No Fridays");
  const box = p.$('[data-ho="note"]'); await p.key(box, "Enter"); assert.ok(p.$('[data-ho="note"]') === box && box.readOnly && p.focus() === box, "the same box, still with the focus"); assert.ok(p.$('[data-ho="ask-go"]').disabled && p.$('[data-ho="ask-off"]').disabled);
  await p.key(box, "Enter"); assert.strictEqual(p.posts("ask-change").length, 1); wait.give(400, { error: "Broken." }); await p.settle(); has(p, "Broken."); assert.ok(p.$('[data-ho="note"]') === box && !box.readOnly && box.value === "No Fridays" && !p.$('[data-ho="ask-go"]').disabled);
});
t("the heading says the term's dates and year, both years when it runs over", async () => {
  let p = await opened(view(entry())); assert.strictEqual(p.text("#shTerm"), "Term 1, 4 Jan to 12 Mar 2027");
  p = await opened(view(entry(), { terms: [Object.assign({}, T1, { start: "2026-12-28" })] })); assert.strictEqual(p.text("#shTerm"), "Term 1, 28 Dec 2026 to 12 Mar 2027");
});
t("a request being written, or a question about another term, while the hours cannot be read", async () => {
  const two = { terms: [T1, Object.assign({}, T2, { asked: true })] }, locked = ok(view(entry({ confirmed: confirmed() }), two)), p = await opened(locked), again = async a => { p.first = a; await p.click("#tab-mine"); await p.click("#tab-hours"); };
  await p.click("button", "Ask to change my hours"); await p.type('[data-ho="note"]', "No Fridays"); await p.change('[data-ho="term"]', "t2"); has(p, "What you typed for Term 1 has not been sent.");
  await again(ok(view(null, { unread: true }))); assert.strictEqual(p.all("#pane-hours button, #pane-hours input, #pane-hours select").length, 0, "nothing to press"); assert.ok(p.dirty());
  await again(locked); assert.strictEqual(p.$('[data-ho="note"]').value, "No Fridays"); hasNot(p, "has not been sent");
});
t("what was said of a save goes when the tab is opened again; a refused note's line goes as it is typed", async () => {
  const p = await opened(view(entry()), { send: ok(view(entry({ sent: sent() }))) }); await p.send(); has(p, "Sent. The relief team can see them."); p.first = p.api.send; await p.click("#tab-mine"); await p.click("#tab-hours"); hasNot(p, "can see them");
  await p.click("button", "Ask to change my hours"); await p.click('[data-ho="ask-go"]'); has(p, "Say what will change."); const box = p.$('[data-ho="note"]'); await p.type('[data-ho="note"]', "x"); hasNot(p, "Say what will change."); assert.strictEqual(p.$('[data-ho="note"]'), box);
});
t("the form for someone else: every question to the server names them, and it says how it stands", async () => {
  const p = await opened(view(null), { look: ok({ lessons: [`${RUTH} teaches 1A Art on Mon`] }), "read-csv": ok({ hours: SENT }), "form.csv": { status: 200, data: "csv" } }, { me: { hours_asked: false, can_team: true } });
  let edits = 0; const box = p.$("#pane-hours"), f = p.window.Relief.hoursForm(box, { hours: hours(), two: false, term: T1, name: RUTH, onChange: () => edits++ }), plain = x => JSON.parse(JSON.stringify(x));
  assert.deepStrictEqual(plain(f.hours()), hours()); assert.ok(!f.dirty() && f.why() === "" && !p.$('[data-ho="send"]'));
  await p.kind("Mon", "out"); assert.ok(f.dirty() && edits === 1); await p.tick(1500); has(p, `${RUTH} teaches 1A Art on Mon`, "stay with the teacher");
  await p.click("button", "Download the CSV form"); await p.upload(); assert.deepStrictEqual([p.posts("look")[0].body.name, p.posts("form.csv")[0].body.name, p.posts("read-csv")[0].body.get("name")], [RUTH, RUTH, RUTH]);
  assert.deepStrictEqual(plain(f.hours()), SENT); f.stop(); await p.tick(1500); assert.strictEqual(p.posts("look").length, 1);
});
t("the first reading fails: said, with Try again", async () => {
  const p = await opened(no(500, "Broken.")); has(p, "Broken."); p.first = ok(view(entry())); await p.click("button", "Try again"); assert.deepStrictEqual(p.shown(), SCHOOL); hasNot(p, "Broken.");
});
t("names, notes and terms are text, never markup", async () => {
  const BAD = '<img src=x>"', term = Object.assign({}, T1, { name: BAD }), who = { hours: SENT, by: BAD, at: at(5) };
  for (const e of [{ sent: who, confirmed: who, lessons: [BAD] }, { confirmed: who, change: { note: BAD, by: FLEX, at: at(6) } }, { sent: who, confirmed: who, back: { note: BAD, by: BAD, at: at(6) }, lessons: [BAD] }]) {
    const p = await opened(view(entry(e), { terms: [term] })); assert.ok(!p.$("#pane-hours img")); has(p, BAD);
  }
});
t("the phone style rules are there: the times on their own line, boxes that may shrink, controls 44 px high (no layout is checked)", () => {
  const rule = (sel, within) => css("relief.html", sel, within);
  assert.ok(rule(".sh-times", PHONE).includes("grid-column:1 / -1")); assert.ok(rule(".sh-form").includes("min-width:0"), "a fieldset is as wide as its longest line otherwise");
  assert.ok(/min-height:4[4-9]px/.test(rule(".sh button", PHONE)) && /min-height:4[4-9]px/.test(rule(".sh select", PHONE)) && /min-height:4[4-9]px/.test(rule(".sh input", PHONE)));
  assert.ok(/display:grid;grid-template-columns:auto minmax\(0,1fr\)/.test(rule(".sh-times", PHONE)), "from and to on two lines: a 12-hour clock's 10:00 AM needs the room");
  assert.ok(rule(".sh-times input", PHONE).includes("min-width:0") && rule(".sh-note").includes("overflow-wrap:anywhere"));
});
/* ---- the relief team's list */
t("the list: what each line says, those waiting or asking first, and its buttons", async () => {
  const mar = { by: RUTH, at: "2027-03-03T09:00:00+08:00" }, p = await team([["A Asked", entry()], ["B Back", entry({ sent: sent(), back: { note: "Which <b>Friday?", by: RUTH, at: at(5) }, confirmed: confirmed(SENT, 4) })], ["C Confirmed", entry({ confirmed: confirmed() })], ["D Waiting", entry({ sent: sent() })],
    ["E Change", entry({ confirmed: confirmed(), change: { note: "Fridays off", by: "E", at: at(7) } })], ["F Open", entry({ confirmed: confirmed(), opened: mar })], ["G Both", entry({ sent: sent(), change: { note: "No Mondays", by: "G", at: at(7) } })], ["H Gone", entry({ sent: sent() }), true], ["I Empty", entry({ opened: mar })], ["J Kept", entry({ confirmed: confirmed(), kept: mar })]]);
  assert.deepStrictEqual(p.rows(), ["D Waiting", "E Change", "G Both", "H Gone", "A Asked", "B Back", "C Confirmed", "F Open", "I Empty", "J Kept"]);
  const line = (name, words, acts) => { for (const w of words) assert.ok(p.says(name).includes(w), `${name}: ${p.says(name)}`); assert.deepStrictEqual(p.acts(name), acts, name); };
  line("A Asked", ["Asked 4 Jan, not filled in"], ["Fill in for them", "Remove"]); line("I Empty", ["Asked 4 Jan, not filled in"], ["Fill in for them", "Remove"]);
  line("B Back", ["Sent back 5 Jan", "Which <b>Friday?", "The hours confirmed 4 Jan apply until new ones are confirmed."], ["See the hours", "Fill in for them", "Remove"]);
  line("C Confirmed", ["Confirmed 6 Jan"], ["See the hours", "Let them change", "Remove"]); line("J Kept", ["Confirmed 6 Jan"], ["See the hours", "Let them change", "Remove"]);
  line("D Waiting", ["Waiting for you to confirm"], ["See the hours", "Confirm", "Send back", "Let them change", "Remove"]);
  line("E Change", ["Asks to change", "“Fridays off”"], ["See the hours", "Let them change", "Keep as they are", "Remove"]);
  line("G Both", ["Waiting for you to confirm", "Asks to change", "“No Mondays”"], ["See the hours", "Confirm", "Send back", "Let them change", "Keep as they are", "Remove"]);
  line("F Open", ["Open for changes since 3 Mar"], ["See the hours", "Fill in for them", "Remove"]);
  line("H Gone", ["Not on the timetable any more: ask again under the new name"], ["See the hours", "Remove"]);
  assert.ok(!p.says("C Confirmed").includes("timetable") && !p.dirty());
});
t("the number on the tab: before it is opened from the page's own reading, then after each change, over all the terms", async () => {
  let p = await opened(teamView([]), {}, { hash: "", me: { can_team: true, hours_asked: false, hours_waiting: 3 } }); assert.strictEqual(p.text("#hoursN"), "3"); assert.strictEqual(p.$("#hoursN").attrs.title, "Scheduled hours waiting for you");
  p = await opened(view(entry()), {}, { me: { can_team: false } }); assert.strictEqual(p.text("#hoursN"), "");
  const two = n => ({ terms: [Object.assign({}, T1, { waiting: n }), Object.assign({}, T2, { waiting: 2 })] }), w = [[FLEX, entry({ confirmed: confirmed(), change: { note: "x", by: FLEX, at: at(7) } })]];
  p = await team(w, { keep: ok(teamView([[FLEX, entry({ confirmed: confirmed() })]], two(0))) }, { view: two(1), me: { hours_waiting: 9 } }); assert.strictEqual(p.text("#hoursN"), "3");
  await p.press(FLEX, "Keep as they are"); assert.strictEqual(p.text("#hoursN"), "2"); p.first = ok(teamView([])); await p.back(); assert.strictEqual(p.text("#hoursN"), "");
});
t("the team is offered every term not over; another with some waiting says so", async () => {
  const p = await team([], {}, { view: { terms: [Object.assign({}, T1, { waiting: 4 }), Object.assign({}, T2, { waiting: 2 })] } });
  assert.deepStrictEqual(p.all('[data-ho="term"] option').map(o => p.text(o)), ["Term 1, 4 Jan to 12 Mar 2027", "Term 2, 22 Mar to 28 May 2027: 2 waiting"]); has(p, "Also waiting: 2 in Term 2");
  p.first = ok(teamView([[LEO, entry()]], { term: "t2" })); await p.change('[data-ho="term"]', "t2"); assert.strictEqual(p.calls[p.calls.length - 1].url, `${URL}?term=t2`); assert.deepStrictEqual(p.rows(), [LEO]); hasNot(p, "Also waiting");
  const q = await team([], {}, { view: { terms: [], term: null } }); has(q, "Add the term in Relief settings first."); assert.strictEqual(q.all("#pane-hours button").length, 0);
});
t("Ask a teacher: several, found by name or department, every one of the role, those asked already not offered", async () => {
  const p = await team([[FLEX, entry()]], { ask: ok(teamView([[FLEX, entry()], [IRENE, entry()], [LEO, entry()], [RUTH, entry()]])) }), names = () => p.all('#slPanel [data-sl="tick"]').map(b => b.dataset.name);
  await p.click("button", "+ Ask a teacher"); assert.deepStrictEqual(names(), [IRENE, LEO, PILLAI, HUGO, RUTH]); assert.ok(p.btn("Ask").disabled && !p.dirty());
  await p.type('[data-sl="find"]', "maths"); assert.deepStrictEqual(names(), [IRENE, LEO]); const find = p.$('[data-sl="find"]'); await p.type('[data-sl="find"]', "zz"); assert.ok(p.panel().includes("No teacher matches “zz”.")); assert.strictEqual(p.$('[data-sl="find"]'), find);
  await p.type('[data-sl="find"]', ""); await p.go("Every Flexi Adjunct Teacher"); assert.deepStrictEqual(names().filter(n => p.box(n).checked), [IRENE, LEO]);
  const box = p.box(RUTH); await p.change(box, true); assert.strictEqual(p.box(RUTH), box, "a tick does not draw the list again"); assert.ok(p.dirty() && p.panel().includes(`${IRENE}, ${LEO}, ${RUTH}`));
  await p.type('[data-sl="find"]', "ruth"); await p.change(p.box(RUTH), false); await p.change(p.box(RUTH), true); await p.go("Ask 3 teachers");
  assert.deepStrictEqual(p.posts("ask").map(c => c.body), [{ term: "t1", names: [IRENE, LEO, RUTH] }]); has(p, "Asked 3 teachers."); assert.strictEqual(p.rows().length, 4); assert.ok(p.panel() === "" && !p.dirty());
});
t("Ask a teacher: no role, no such button; a refusal keeps the ticks; one asked meanwhile is offered no more", async () => {
  const p = await team([], { ask: no(400, `${LEO} is not on the published timetable.`) }, { view: { fat: [], fat_role: "" } }); await p.click("button", "+ Ask a teacher"); assert.ok(!p.panel().includes("Every"));
  await p.change(p.box(LEO), true); await p.change(p.box(IRENE), true); p.first = ok(teamView([[IRENE, entry()]])); await p.go("Ask 2 teachers"); assert.ok(p.panel().includes("is not on the published timetable.")); assert.ok(p.box(LEO).checked && !p.box(IRENE)); assert.ok(p.btn("Ask 1 teacher"));
});
const RELIEF = { date: "2027-01-12", periods: "P6–P7", time: "10:30–11:30", classes: ["1A"], subject: "Science", absent: RUTH, state: "approved", id: "r1" }, SHARED = { date: "2027-01-13", periods: "P2", classes: ["2B"], subject: "Art", absent: LEO, id: "r2", key: "2027-01-13/2B/Art#1" };
const FULL = { lessons: [`${FLEX} teaches 3B English on Wed, 11:00 to 12:00, when they are not in`], reliefs: [RELIEF], shared: [SHARED], changes: [{ day: "Wed", was: "School hours", now: "Not in" }] };
t("Confirm shows everything first, waits for it, then posts the stamp of the hours shown", async () => {
  const look = later(), p = await team([[FLEX, entry({ sent: sent(), confirmed: confirmed(hours(), 4) })]], { look: look.answer, confirm: ok(teamView([[FLEX, entry({ confirmed: confirmed() })]])) });
  await p.press(FLEX, "Confirm"); assert.deepStrictEqual(p.posts("look")[0].body, { term: "t1", name: FLEX }); assert.ok(p.panel().includes("In 07:30 to 13:00") && p.panel().includes("Has the HOD verified these hours?")); assert.ok(p.btn("Confirm").disabled); await p.go("Confirm"); assert.strictEqual(p.posts("confirm").length, 0);
  look.give(200, FULL); await p.settle(); const says = p.panel();
  for (const w of ["What changes from the hours in force", "Wed: was School hours, now Not in", FULL.lessons[0], `Tue 12 Jan, P6–P7, 10:30–11:30: 1A Science, for ${RUTH}`, "approved", `Wed 13 Jan, P2: 2B Art, for ${LEO}`]) assert.ok(says.includes(w), `${w} not in ${says}`);
  assert.strictEqual(p.all('#slPanel [data-sl="request"]').length, 2); await p.go("Confirm"); assert.deepStrictEqual(p.posts("confirm").map(c => c.body), [{ term: "t1", name: FLEX, sent_at: at(5) }]);
  has(p, `${FLEX}'s hours are confirmed.`, "Confirmed 6 Jan"); assert.strictEqual(p.panel(), "");
});
t("Ask for relief anyway on a shared lesson, an exam's request too: one step at a time, then the lines are read again; a refusal is said and the note stays", async () => {
  const wait = later(), two = Object.assign({}, FULL, { shared: [SHARED, Object.assign({}, SHARED, { id: "r3", key: "k3", absent: PILLAI })] }), p = await team([[FLEX, entry({ sent: sent() })]], { look: ok(two) }), first = p.server, asked = [], ASK = "Ask for relief anyway";
  let answer = wait.answer; p.server = c => { if (!c.url.startsWith("/api/relief/absences/")) return first(c); asked.push(c); return answer; }; const asks = () => p.all('#slPanel [data-sl="needed"]');
  await p.press(FLEX, "Send back"); await p.type('[data-sl="note"]', "Which Friday?"); const box = p.$('[data-sl="note"]'); assert.strictEqual(asks().length, 2); assert.ok(p.panel().includes("Press Ask for relief anyway if the lesson needs relief") && !p.panel().includes("Open the request and press")); assert.ok(asks().every(b => p.text(b) === ASK && b.attrs["aria-label"].startsWith(ASK)));
  await p.click(asks()[0]); assert.ok(p.all("#slPanel button").every(b => b.disabled) && p.all("#slList button").every(b => b.disabled)); await p.click(asks()[1]); assert.deepStrictEqual(asked.map(c => [c.method, c.url]), [["POST", "/api/relief/absences/r2/lessons/2027-01-13%2F2B%2FArt%231/needed"]]);
  const again = later(); p.api.look = again.answer; wait.give(200, { id: "r2", lessons: [] }); await p.settle(); assert.strictEqual(p.posts("look").length, 2); assert.ok(asks().every(b => b.disabled), "off until the lines are read again"); again.give(200, Object.assign({}, two, { shared: two.shared.slice(1) })); await p.settle();
  assert.strictEqual(asks().length, 1); assert.ok(p.panel().includes("Relief asked for: 2B Art on Wed 13 Jan, for Mr Leonard Teo.") && !asks()[0].disabled); assert.ok(p.$('[data-sl="note"]') === box && box.value === "Which Friday?" && !box.readOnly && p.dirty());
  p.api.look = ok(Object.assign({}, two, { shared: two.shared.slice(1) })); answer = no(400, "This lesson is over."); await p.click(asks()[0]); assert.ok(p.panel().includes("This lesson is over.") && asks().length === 1 && !asks()[0].disabled); assert.strictEqual(p.posts("look").length, 3, "refused: how things are is read again");
  answer = new Error("nobody"); await p.click(asks()[0]); assert.ok(p.panel().includes("Could not reach the server.") && asks().length === 1 && box.value === "Which Friday?"); assert.strictEqual(p.posts("look").length, 3); assert.strictEqual(p.reads(), 1, "the list is as it was");
  await p.go("Back"); await p.go("Leave it"); await p.go("Confirm"); assert.strictEqual(asked.length, 3, "Confirm asks for nothing by itself");
});
t("after Confirm, See the hours still has the lessons with no relief and the reliefs left out, each with its step", async () => {
  const p = await team([[FLEX, entry({ sent: sent(SENT, 5) })]], { look: ok(Object.assign({}, FULL)), confirm: ok(teamView([[FLEX, entry({ confirmed: confirmed() })]])) }), first = p.server, asked = []; p.server = c => { if (!c.url.startsWith("/api/relief/absences/")) return first(c); asked.push(c.url); return ok({}); };
  await p.press(FLEX, "Confirm"); assert.ok(p.panel().includes("After you confirm, See the hours shows these again.")); await p.go("Confirm"); assert.strictEqual(p.panel(), "");
  p.api.look = ok(Object.assign({}, FULL, { changes: [] })); await p.press(FLEX, "See the hours"); assert.deepStrictEqual(p.posts("look")[1].body, { term: "t1", name: FLEX, hours: SENT }, "the hours in force"); assert.ok(p.panel().includes(`2B Art, for ${LEO}`) && p.panel().includes(`1A Science, for ${RUTH}`) && !p.btn("Confirm")); assert.ok(!p.panel().includes("What changes") && !p.panel().includes("After you confirm"));
  p.api.look = ok(CONFIRMS); await p.go("Ask for relief anyway"); assert.strictEqual(asked.length, 1); assert.ok(p.panel().includes("Relief asked for: 2B Art") && !p.btn("Ask for relief anyway"));
});
t("each relief and shared lesson opens its request on All Relief Requests", async () => {
  const rec = more => Object.assign({ id: "r1", teacher: RUTH, by: RUTH, how: "asked", at: at(6), dates: ["2027-01-12"], periods: null, reason: "Medical", reason_text: "", lessons: [], cover: { total: 0 } }, more);
  const p = await team([[FLEX, entry({ sent: sent() })]], { look: ok(FULL) }), first = p.server; let list = [rec(), rec({ id: "r2", teacher: LEO, dates: ["2027-01-13"], exams: true })];
  p.server = c => (c.url === "/api/relief/absences" ? ok({ absences: list, as_of: at(7) }) : first(c)); p.run("relief-dates.js", "relief-change.js", "relief-inbox.js"); await p.settle();
  await p.press(FLEX, "See the hours"); const link = id => p.click(p.all('[data-sl="request"]').find(b => b.dataset.id === id));
  await link("r1"); assert.ok(!p.$("#pane-inbox").hidden); assert.strictEqual(p.text("#pane-inbox .in-for b"), `Edit: ${RUTH}'s request`);
  await p.click("#tab-hours"); assert.ok(p.panel().includes("Has the HOD verified")); assert.strictEqual(p.posts("look").length, 2, "read again: a relief may have been changed"); await link("r1"); assert.ok(p.$("#pane-inbox .in-edit"), "still open, not closed by a second press"); assert.ok(p.focus() && p.focus().closest(".in-edit"), "and the focus is in it"); assert.strictEqual(p.$("#pane-inbox .in-edit").seen, true, "brought into view");
  await p.click("#tab-hours"); await link("r2"); assert.ok(p.text("#pane-inbox").includes(`${LEO}'s request, Wed 13 Jan, cannot be changed here.`)); list = []; await p.click("#tab-hours"); await link("r1"); assert.ok(p.text("#pane-inbox").includes("That request is not on the list any more."));
});
t("Open the request while another request's Edit is open: that one closes, asked about first when it holds unsaved choices", async () => {
  const rec = (id, teacher, date, more) => Object.assign({ id, teacher, by: teacher, how: "asked", at: at(6), dates: [date], periods: null, reason: "Medical", reason_text: "", lessons: [], cover: { total: 0 } }, more);
  const p = await team([[FLEX, entry({ sent: sent() })]], { look: ok(Object.assign({}, FULL, { shared: [SHARED, Object.assign({}, SHARED, { id: "r3", absent: PILLAI })] })) }), first = p.server, list = [rec("r1", RUTH, "2027-01-12"), rec("r2", LEO, "2027-01-13", { exams: true }), rec("r3", PILLAI, "2027-01-14")];
  p.server = c => (c.url === "/api/relief/absences" ? ok({ absences: list, as_of: at(7) }) : first(c)); p.run("relief-dates.js", "relief-change.js", "relief-inbox.js"); await p.settle();
  const link = async id => { await p.click("#tab-hours"); await p.click(p.all('[data-sl="request"]').find(b => b.dataset.id === id)); }, title = () => p.text("#pane-inbox .in-for b");
  await p.press(FLEX, "See the hours"); await p.click("#tab-inbox"); await p.click(p.all('[data-in="edit"]').find(b => b.dataset.id === "r3")); assert.strictEqual(title(), `Edit: ${PILLAI}'s request`);
  await link("r1"); assert.strictEqual(title(), `Edit: ${RUTH}'s request`); assert.strictEqual(p.all("#pane-inbox .in-edit").length, 1);
  await link("r2"); assert.ok(p.text("#pane-inbox").includes(`${LEO}'s request, Wed 13 Jan, cannot be changed here.`));
  const asked = []; let answer = false; p.window.confirm = q => { asked.push(q); return answer; }; await link("r1"); await p.type('#pane-inbox .in-edit input[data-rc="why"]', "Moved"); await link("r3");
  assert.deepStrictEqual(asked, [`Close the Edit of ${RUTH}'s request? What you chose there is not saved.`]); assert.strictEqual(title(), `Edit: ${RUTH}'s request`); assert.strictEqual(p.$('#pane-inbox .in-edit input[data-rc="why"]').value, "Moved");
  answer = true; await link("r3"); assert.strictEqual(title(), `Edit: ${PILLAI}'s request`);
});
t("a relief whose new pick is this teacher is said to be one, not an approved relief asked to change", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })]], { look: ok(Object.assign({}, FULL, { reliefs: [Object.assign({}, RELIEF, { state: "change", new_pick: true }), Object.assign({}, RELIEF, { state: "change", id: "r9" })] })) }); await p.press(FLEX, "See the hours");
  const lines = p.all("#slPanel li").map(x => p.text(x)).filter(x => x.includes("1A Science")); assert.ok(lines[0].includes("(new pick, waiting for you)") && !lines[0].includes("asked to change"), lines[0]); assert.ok(lines[1].includes("(asked to change)")); assert.ok(p.panel().includes("one waiting for you, a new pick too, is picked again"));
});
t("nothing to say is said; without confirmed hours it is against school hours; the look that fails says so and can be tried again", async () => {
  const p = await team([[FLEX, entry({ sent: sent(SENT, 5, RUTH) })]], { look: new Error("nobody") }); await p.press(FLEX, "See the hours"); assert.ok(p.panel().includes(`Filled in by ${RUTH} on Tue 5 Jan.`) && p.panel().includes("Could not reach the server.") && p.btn("Confirm").disabled);
  p.api.look = ok(CONFIRMS); await p.go("Try again"); assert.ok(p.panel().includes("What changes from school hours") && p.panel().includes("Nothing.") && !p.btn("Confirm").disabled);
});
t("confirmed or sent-back hours are shown without Confirm; only what the hours in force leave out is asked", async () => {
  const p = await team([[FLEX, entry({ confirmed: confirmed() })], [LEO, entry({ sent: sent(), back: { note: "Which Friday?", by: RUTH, at: at(6) } })]]);
  await p.press(FLEX, "See the hours"); assert.ok(p.panel().includes(`Confirmed by ${RUTH} on Wed 6 Jan.`) && p.panel().includes("In 07:30 to 13:00") && !p.btn("Confirm")); await p.press(LEO, "See the hours"); assert.ok(p.panel().includes("Which Friday?") && !p.btn("Confirm") && !p.panel().includes("HOD verified"));
  await p.go("Close"); assert.strictEqual(p.panel(), ""); assert.deepStrictEqual(p.posts("look").map(c => c.body), [{ term: "t1", name: FLEX, hours: SENT }]); assert.strictEqual(p.focus().dataset.sl, "see");
});
t("filled in again by a colleague: Confirm is refused, says why, and the new hours are shown and looked at again", async () => {
  const MOVED = "These hours were changed while you were looking. Check them again.", p = await team([[FLEX, entry({ sent: sent() })]], { confirm: no(400, MOVED) }); await p.press(FLEX, "Confirm");
  p.first = ok(teamView([[FLEX, entry({ sent: sent(hours({ Mon: slot("out") }), 7, RUTH) })]])); const look = later(); p.api.look = look.answer; await p.go("Confirm");
  assert.ok(p.panel().includes(MOVED) && p.panel().includes("Mon Not in") && !p.panel().includes("In 07:30") && p.btn("Confirm").disabled); look.give(200, CONFIRMS); await p.settle(); p.api.confirm = ok(teamView([])); await p.go("Confirm"); assert.deepStrictEqual(p.posts("confirm").map(c => c.body.sent_at), [at(5), at(7)]);
});
t("opened, confirmed or removed by a colleague while they are looked at", async () => {
  const start = [[FLEX, entry({ sent: sent() })]], p = await team(start); await p.press(FLEX, "Confirm"); p.first = ok(teamView([[FLEX, entry({ sent: sent(), opened: { by: RUTH, at: at(7) } })]])); await p.back(); assert.ok(!p.btn("Confirm") && p.panel().includes("These hours are not waiting for you any more."));
  p.first = ok(teamView([])); await p.back(); assert.strictEqual(p.panel(), ""); has(p, `${FLEX} is not on the list any more.`);
  const q = await team(start, { look: no(400, "No hours have been sent yet.") }); q.first = ok(teamView([[FLEX, entry({ confirmed: confirmed() })]])); await q.press(FLEX, "Confirm"); assert.ok(!q.btn("Confirm") && q.panel().includes("not waiting for you any more")); has(q, "Confirmed 6 Jan");
  const r = await team(start, { look: no(400, "Broken.") }); await r.press(FLEX, "Confirm"); assert.ok(r.panel().includes("Broken.") && r.btn("Try again")); assert.strictEqual(r.posts("look").length, 1, "it does not ask over and over");
});
t("Send back needs a note, posts the stamp shown, keeps the note through a refusal and asks before it is left", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })], [LEO, entry({ confirmed: confirmed() })]], { "send-back": no(400, "Keep it under 300 characters.") }), note = '[data-sl="note"]';
  await p.press(FLEX, "Send back"); assert.ok(p.panel().includes("In 07:30 to 13:00") && p.focus() === p.$(note) && p.$(`label[for="${p.$(note).id}"]`)); await p.click('[data-sl="back-go"]'); assert.ok(p.panel().includes("Say what to change.")); assert.strictEqual(p.posts("send-back").length, 0);
  await p.type(note, "Which Friday?"); assert.ok(p.dirty() && p.leaving() && !p.panel().includes("Say what to change.")); const box = p.$(note); await p.key(box, "Enter"); assert.deepStrictEqual(p.posts("send-back")[0].body, { term: "t1", name: FLEX, sent_at: at(5), note: "Which Friday?" });
  assert.ok(p.panel().includes("Keep it under 300 characters.") && p.$(note) === box && box.value === "Which Friday?"); await p.back(); assert.strictEqual(p.$(note), box);
  await p.press(LEO, "See the hours"); assert.ok(p.panel().includes(`What you typed for ${FLEX} has not been sent.`) && p.$(note).value === "Which Friday?"); await p.go("Stay"); assert.ok(!p.panel().includes("has not been sent")); await p.change('[data-ho="term"]', "t2"); has(p, "What you typed for Term 1 has not been sent."); await p.click("button", "Stay on Term 1");
  p.api["send-back"] = ok(teamView([[FLEX, entry({ sent: sent(), back: { note: "Which Friday?", by: HUGO, at: at(7) } })]])); await p.click('[data-sl="back-go"]'); has(p, `Sent back to ${FLEX}.`, "Sent back 7 Jan"); assert.ok(!p.dirty() && p.panel() === "");
});
t("Let them change on the hours being looked at says it is done, not that a colleague changed them", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })]], { open: ok(teamView([[FLEX, entry({ sent: sent(), opened: { by: HUGO, at: at(7) } })]])) }); await p.press(FLEX, "See the hours"); await p.press(FLEX, "Let them change");
  has(p, `${FLEX} can change their hours now.`); hasNot(p, "not waiting for you any more"); assert.ok(p.panel().includes("In 07:30 to 13:00") && !p.btn("Confirm"));
});
t("a note that is left goes; one for hours no longer waiting stays until it is left", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })], [LEO, entry({ confirmed: confirmed() })]]), note = '[data-sl="note"]'; await p.press(FLEX, "Send back"); await p.type(note, "x"); await p.press(LEO, "Remove"); await p.go("Leave it"); assert.ok(p.panel().includes(`Take ${LEO} off the list`) && !p.dirty());
  await p.press(FLEX, "Send back"); await p.type(note, "Which Friday?"); p.first = ok(teamView([[FLEX, entry({ confirmed: confirmed() })]])); await p.back(); assert.ok(p.dirty() && p.panel().includes("What you typed cannot be sent now: “Which Friday?”") && !p.$('[data-sl="back-go"]')); await p.go("Leave what I typed"); assert.ok(!p.dirty() && p.panel() === "");
});
t("Fill in for them: the form, its words, what it posts, and that it waits for Confirm", async () => {
  const p = await team([[FLEX, entry()]], { "read-csv": ok({ hours: SENT }), send: no(400, "On Mon, 25:00 is not a time like 15:00.") }); await p.press(FLEX, "Fill in for them"); assert.ok(p.panel().includes("waits for Confirm") && !p.dirty()); assert.deepStrictEqual(p.shown(), SCHOOL);
  await p.upload(); assert.ok(p.panel().includes("Check these, then press Save.") && !p.panel().includes("press Send")); assert.strictEqual(p.posts("read-csv")[0].body.get("name"), FLEX); const box = p.$('select[data-k="Mon"]');
  await p.go("Save"); assert.deepStrictEqual(p.posts("send")[0].body, { term: "t1", name: FLEX, hours: SENT, sent_at: null }); assert.ok(p.panel().includes("On Mon, 25:00 is not a time like 15:00.") && p.$('select[data-k="Mon"]') === box && !p.$(".sh-form").disabled && p.dirty());
  await p.go("Close"); assert.ok(p.panel().includes(`What you typed for ${FLEX} has not been sent.`)); await p.go("Stay"); p.api.send = ok(teamView([[FLEX, entry({ sent: sent(SENT, 7, HUGO) })]])); await p.go("Save"); has(p, "They wait for Confirm.", "Waiting for you to confirm"); assert.ok(!p.$(".sh-form") && !p.dirty());
});
t("Fill in for them: off while a file is read, a time not finished is said, hours that came in since are said, and one removed cannot be saved", async () => {
  const wait = later(), p = await team([[FLEX, entry({ sent: sent(), back: { note: "x", by: RUTH, at: at(6) } })]], { "read-csv": wait.answer }); await p.press(FLEX, "Fill in for them"); assert.strictEqual(p.shown().Wed, "out", "it starts at the hours they sent"); await p.upload(); assert.ok(p.btn("Save").disabled); wait.give(200, { hours: hours() }); await p.settle(); assert.ok(!p.btn("Save").disabled);
  await p.kind("Mon", "in"); const box = p.$('[data-sh="start"][data-k="Mon"]'); box.validity = { badInput: true }; await p.go("Save"); assert.ok(p.panel().includes("On Mon, finish the time or clear it.")); assert.strictEqual(p.posts("send").length, 0);
  p.first = ok(teamView([[FLEX, entry({ sent: sent(SENT, 7) })]])); await p.back(); assert.ok(p.panel().includes("Hours have come in since you opened this. What you save takes their place.") && p.$('[data-sh="start"][data-k="Mon"]') === box);
  p.first = ok(teamView([])); await p.back(); assert.ok(p.panel().includes("cannot be sent now") && !p.btn("Save") && p.dirty()); await p.go("Leave what I typed"); assert.ok(!p.dirty() && !p.$(".sh-form"));
});
t("a step on another line leaves what is being typed, and it can still be typed", async () => {
  const change = { note: "x", by: LEO, at: at(7) }, p = await team([[FLEX, entry()], [LEO, entry({ confirmed: confirmed(), change })]], { keep: ok(teamView([[FLEX, entry()], [LEO, entry({ confirmed: confirmed() })]])) }); await p.press(FLEX, "Fill in for them"); await p.kind("Mon", "out");
  const box = p.$('select[data-k="Mon"]'); await p.press(LEO, "Keep as they are"); has(p, `${LEO}'s hours stay as they are.`); assert.ok(p.$('select[data-k="Mon"]') === box && p.shown().Mon === "out" && !p.$(".sh-form").disabled && p.dirty());
});
t("a note for hours taken off waiting is there again when new ones are sent", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })]]), note = '[data-sl="note"]'; await p.press(FLEX, "Send back"); await p.type(note, "Which Friday?"); p.first = ok(teamView([[FLEX, entry({ sent: sent(), opened: { by: RUTH, at: at(6) } })]])); await p.back(); assert.ok(!p.$(note));
  p.first = ok(teamView([[FLEX, entry({ sent: sent(SENT, 7) })]])); await p.back(); assert.strictEqual(p.$(note).value, "Which Friday?"); p.api["send-back"] = ok(teamView([])); await p.click('[data-sl="back-go"]'); assert.strictEqual(p.posts("send-back")[0].body.sent_at, at(7));
});
t("nothing of one panel is in the next: a note, ticks, a search, a fill-in", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })], [LEO, entry({ sent: sent() })], [IRENE, entry()], [PILLAI, entry()]], { "send-back": ok(teamView([])) }), note = '[data-sl="note"]', find = '[data-sl="find"]';
  await p.press(FLEX, "Send back"); await p.type(note, "For Flex only"); await p.press(LEO, "Send back"); await p.go("Leave it"); assert.strictEqual(p.text("#slTitle"), `${LEO}'s hours`); assert.strictEqual(p.$(note).value, ""); assert.ok(!p.dirty());
  await p.type(note, "For Leo"); await p.press(LEO, "Send back"); await p.go("Leave it"); assert.strictEqual(p.$(note).value, "", "the same teacher again");
  await p.click("button", "+ Ask a teacher"); await p.type(find, "art"); assert.strictEqual(p.box(HUGO).checked, false); await p.click("button", "+ Ask a teacher"); assert.strictEqual(p.$(find).value, ""); assert.ok(p.box(HUGO) && p.box(RUTH));
  await p.type(find, "ruth"); await p.change(p.box(RUTH), true); await p.click("button", "+ Ask a teacher"); await p.go("Leave it"); assert.strictEqual(p.$(find).value, ""); assert.ok(!p.box(RUTH).checked && p.btn("Ask").disabled);
  await p.click("button", "Download the report for HODs"); await p.change(p.box(FLEX), false); await p.change('[data-sl="dept"]', "Maths"); await p.click("button", "Download the report for HODs"); assert.ok(p.box(FLEX).checked); assert.strictEqual(p.$('[data-sl="dept"]').value, "");
  await p.press(IRENE, "Fill in for them"); await p.kind("Mon", "out"); await p.press(PILLAI, "Fill in for them"); await p.go("Leave it"); assert.strictEqual(p.text("#slTitle"), `Fill in for ${PILLAI}`); assert.deepStrictEqual(p.shown(), SCHOOL); assert.ok(!p.dirty());
  await p.press(LEO, "Send back"); await p.type(note, "Which day?"); await p.key(p.$(note), "Enter"); assert.deepStrictEqual(p.posts("send-back").map(c => c.body), [{ term: "t1", name: LEO, sent_at: at(5), note: "Which day?" }]);
});
t("what the hours change is read all the same when a step fails, or the list cannot be read, on coming back", async () => {
  const list = [[FLEX, entry({ sent: sent() })], [LEO, entry({ confirmed: confirmed() })]], slow = later(), p = await team(list, { open: no(500, "Broken.") }); await p.press(FLEX, "Confirm");
  p.first = () => slow.answer; await p.back(); assert.ok(p.btn("Confirm").disabled); await p.press(LEO, "Let them change"); has(p, "Broken."); assert.strictEqual(p.posts("look").length, 2); assert.ok(!p.btn("Confirm").disabled && !p.panel().includes("Reading"));
  p.first = no(500, "Down."); await p.back(); has(p, "Down."); assert.ok(!p.btn("Confirm").disabled && !p.panel().includes("Reading"));
});
t("a file cut off part-way is said, and the tab goes on: the report and the CSV form", async () => {
  const cut = { status: 200, data: "x", cut: true }, p = await team([[FLEX, entry({ sent: sent() })], [LEO, entry()]], { "report.pdf": cut, "form.csv": cut }); await p.click("button", "Download the report for HODs"); await p.go("Download the PDF");
  assert.ok(p.panel().includes("Could not reach the server.") && !p.btn("Download the PDF").disabled && !p.dirty()); assert.strictEqual(p.pressed.length, 0);
  await p.press(LEO, "Fill in for them"); await p.click('[data-sh="download"]'); assert.ok(p.panel().includes("Could not reach the server.") && !p.panel().includes("Making the file"));
});
t("a fill-in says which sent hours it replaces: refused when others came in, kept, and saved over those once they are shown", async () => {
  const MOVED = "These hours were changed while you were looking. Check them again.", p = await team([[FLEX, entry({ sent: sent(SENT, 5), opened: { by: RUTH, at: at(6) } })]], { send: no(400, MOVED) }); await p.press(FLEX, "Fill in for them"); await p.kind("Fri", "out");
  p.first = ok(teamView([[FLEX, entry({ sent: sent(hours({ Tue: slot("in", "08:15", "10:45") }), 7) })]])); await p.go("Save"); assert.ok(p.panel().includes(MOVED) && p.panel().includes("Hours have come in since you opened this") && p.panel().includes("In 08:15 to 10:45")); assert.ok(p.shown().Fri === "out" && p.dirty());
  p.api.send = ok(teamView([])); await p.go("Save"); assert.deepStrictEqual(p.posts("send").map(c => c.body.sent_at), [at(5), at(7)]);
  const q = await team([[FLEX, entry({ sent: sent(SENT, 5), opened: { by: RUTH, at: at(6) } })]], { send: no(400, MOVED) }); await q.press(FLEX, "Fill in for them"); q.first = ok(teamView([[FLEX, entry({ confirmed: confirmed() })]])); await q.go("Save");
  assert.ok(q.panel().includes("The hours sent have been confirmed since you opened this.")); await q.go("Save"); assert.strictEqual(q.posts("send")[1].body.sent_at, null);
});
t("Remove asks first; a refusal keeps the question", async () => {
  const p = await team([[FLEX, entry({ confirmed: confirmed() })]], { remove: no(500, "Broken.") }); await p.press(FLEX, "Remove"); assert.ok(p.panel().includes(`Take ${FLEX} off the list for Term 1?`) && p.panel().includes("school hours apply again")); assert.strictEqual(p.posts("remove").length, 0);
  await p.go("Take them off"); assert.ok(p.panel().includes("Broken.") && p.panel().includes("off the list")); await p.go("Keep them on the list"); assert.strictEqual(p.panel(), ""); await p.press(FLEX, "Remove"); p.api.remove = ok(teamView([])); await p.go("Take them off"); assert.deepStrictEqual(p.posts("remove")[1].body, { term: "t1", name: FLEX, sent_at: null }); has(p, `${FLEX} is off the list.`); assert.deepStrictEqual(p.rows(), []);
});
t("Remove says which sent hours the page showed: refused when others came in, which are shown before it is pressed again", async () => {
  const MOVED = "These hours were changed while you were looking. Check them again.", p = await team([[FLEX, entry()]], { remove: no(400, MOVED) }); await p.press(FLEX, "Remove"); assert.ok(!p.panel().includes("since you opened this"));
  p.first = ok(teamView([[FLEX, entry({ sent: sent(hours({ Tue: slot("in", "08:15", "10:45") }), 7) })]])); await p.go("Take them off"); assert.strictEqual(p.posts("remove")[0].body.sent_at, null); assert.ok(p.panel().includes(MOVED) && p.panel().includes("Hours have come in since you opened this. They go too.") && p.panel().includes("In 08:15 to 10:45") && p.panel().includes("Their hours for the term go too"));
  p.api.remove = ok(teamView([])); await p.go("Take them off"); assert.strictEqual(p.posts("remove")[1].body.sent_at, at(7)); has(p, `${FLEX} is off the list.`);
});
t("Let them change and Keep as they are; one step at a time, everything off meanwhile", async () => {
  const wait = later(), change = { note: "x", by: LEO, at: at(7) }, list = [[FLEX, entry({ sent: sent() })], [LEO, entry({ confirmed: confirmed(), change })]], p = await team(list, { open: wait.answer });
  await p.press(FLEX, "Let them change"); assert.ok(p.all("#slList button").every(b => b.disabled) && p.find("button", "+ Ask a teacher").disabled); await p.press(LEO, "Keep as they are"); assert.strictEqual(p.posts("keep").length, 0); await p.back(); assert.strictEqual(p.reads(), 1, "nothing is read under a step");
  wait.give(200, teamView([[FLEX, entry({ sent: sent(), opened: { by: HUGO, at: at(7) } })], list[1]])); await p.settle(); assert.deepStrictEqual(p.posts("open")[0].body, { term: "t1", name: FLEX }); has(p, `${FLEX} can change their hours now.`, "Open for changes since 7 Jan"); assert.ok(p.all("#slList button").every(b => !b.disabled));
  p.api.keep = no(400, "There is no request to change these hours."); p.first = ok(teamView([[LEO, entry({ confirmed: confirmed() })]])); await p.press(LEO, "Keep as they are"); has(p, "There is no request to change these hours."); assert.deepStrictEqual(p.rows(), [LEO], "read again"); assert.ok(!p.says(LEO).includes("Asks to change"));
});
t("a reading that was on its way when a step ended does not put the old list back", async () => {
  const p = await team([[FLEX, entry({ confirmed: confirmed() })]], { open: ok(teamView([[FLEX, entry({ confirmed: confirmed(), opened: { by: HUGO, at: at(7) } })]])) }), slow = later(); p.first = () => slow.answer;
  await p.back(); await p.press(FLEX, "Let them change"); slow.give(200, teamView([[FLEX, entry({ confirmed: confirmed() })]])); await p.settle(); has(p, "Open for changes since 7 Jan");
});
t("the report: those waiting ticked and first, all departments or one of the ticked, off with nobody ticked", async () => {
  const p = await team([[FLEX, entry({ sent: sent() })], [IRENE, entry({ confirmed: confirmed(), change: { note: "x", by: IRENE, at: at(7) } })], [LEO, entry()], [PILLAI, entry({ confirmed: confirmed() })], [RUTH, entry({ sent: sent() })], ["Mr Gone", entry({ sent: sent() }), true]], { "report.pdf": { status: 200, data: "pdf", headers: { "Content-Disposition": 'attachment; filename="scheduled hours Term 1 all.pdf"' } } });
  await p.click("button", "Download the report for HODs"); const names = () => p.all('#slPanel [data-sl="tick"]').map(b => b.dataset.name), depts = () => p.all('[data-sl="dept"] option').map(o => p.text(o)), DL = "Download the PDF";
  assert.deepStrictEqual(names(), [FLEX, RUTH, IRENE, PILLAI]); assert.deepStrictEqual(names().filter(n => p.box(n).checked), [FLEX, RUTH]); assert.deepStrictEqual(depts(), ["All departments", "Art", "Science"]);
  await p.go(DL); assert.deepStrictEqual(p.posts("report.pdf")[0].body, { term: "t1", names: [FLEX, RUTH] }); assert.strictEqual(p.pressed[0].download, "scheduled hours Term 1 all.pdf"); assert.strictEqual(p.file, "pdf"); assert.ok(!p.dirty());
  await p.change(p.box(IRENE), true); assert.deepStrictEqual(depts(), ["All departments", "Art", "Maths", "Science"]); await p.change('[data-sl="dept"]', "Maths"); await p.go(DL); assert.deepStrictEqual(p.posts("report.pdf")[1].body, { term: "t1", names: [FLEX, RUTH, IRENE], dept: "Maths" });
  await p.change(p.box(IRENE), false); assert.strictEqual(p.$('[data-sl="dept"]').value, ""); await p.go(DL); assert.ok(!("dept" in p.posts("report.pdf")[2].body)); p.api["report.pdf"] = no(400, `There are no hours to report for ${RUTH}: nothing is waiting or confirmed.`); await p.go(DL); assert.ok(p.panel().includes("There are no hours to report for") && p.box(FLEX).checked); assert.strictEqual(p.pressed.length, 3);
  await p.change(p.box(FLEX), false); await p.change(p.box(RUTH), false); assert.ok(p.btn(DL).disabled);
});
t("a team member who was asked: their own form above the list, kept while the team's steps go on", async () => {
  const list = [[HUGO, entry()], [LEO, entry({ sent: sent() })]], mine = { mine: entry() }, p = await team(list, { open: ok(teamView([list[0], [LEO, entry({ sent: sent(), opened: { by: HUGO, at: at(7) } })]], mine)), send: ok(teamView([[HUGO, entry({ sent: sent() })], list[1]], { mine: entry({ sent: sent() }) })) }, { view: mine });
  has(p, "Your own hours", "The relief team asked for your hours."); assert.ok(p.pane().indexOf("Each week") < p.pane().indexOf(LEO)); assert.deepStrictEqual(p.acts(HUGO), ["Remove"], "their form is above");
  await p.kind("Mon", "out"); const box = p.$('select[data-k="Mon"]'); await p.press(LEO, "Let them change"); assert.ok(p.$('select[data-k="Mon"]') === box && p.shown().Mon === "out" && p.dirty()); await p.press(LEO, "See the hours"); await p.send(); assert.deepStrictEqual(p.posts("send")[0].body, { term: "t1", hours: hours({ Mon: slot("out") }) }); has(p, "Sent. The relief team can see them."); assert.ok(p.acts(HUGO).includes("Confirm"));
});
t("the team while the hours cannot be read: said, nothing to press, and a note comes back with them", async () => {
  const list = [[FLEX, entry({ sent: sent() })]], p = await team(list); await p.press(FLEX, "Send back"); await p.type('[data-sl="note"]', "Which Friday?"); p.first = ok(teamView([], { unread: true })); await p.back(); has(p, "The scheduled hours could not be read. Tell the timetable committee.");
  assert.strictEqual(p.all("#pane-hours button, #pane-hours input, #pane-hours select").length, 0); assert.ok(p.dirty()); p.first = ok(teamView(list)); await p.back(); assert.strictEqual(p.$('[data-sl="note"]').value, "Which Friday?"); await p.settle(); assert.ok(p.$('[data-sl="back-go"]'));
});
t("the team's part: every control has a label, and names, notes and requests are text", async () => {
  const BAD = '<img src=x>"', w = entry({ sent: { hours: SENT, by: BAD, at: at(5) }, change: { note: BAD, by: BAD, at: at(6) } }), p = await team([[BAD, w]], { look: ok({ lessons: [BAD], reliefs: [Object.assign({}, RELIEF, { absent: BAD, subject: BAD, id: BAD })], shared: [Object.assign({}, SHARED, { absent: BAD })], changes: [{ day: BAD, was: BAD, now: BAD }] }) }, { view: { people: [{ name: BAD, depts: [BAD] }, { name: "x", depts: [BAD] }], fat: ["x"], fat_role: BAD } });
  const labelled = () => { assert.ok(!p.$("#pane-hours img")); for (const c of p.all("#pane-hours select, #pane-hours input")) assert.ok(c.attrs["aria-label"] || c.closest("label") || c.id && p.$(`label[for="${c.id}"]`), c.outerHTML); for (const b of p.all("#pane-hours button")) assert.ok(b.attrs["aria-label"] || p.text(b)); };
  await p.press(BAD, "Confirm"); labelled(); await p.press(BAD, "Send back"); labelled(); await p.press(BAD, "Remove"); labelled(); await p.click("button", "+ Ask a teacher"); labelled(); await p.click("button", "Download the report for HODs"); labelled(); assert.ok(p.box(BAD).checked);
});
t("the team's phone rules are there: a line's parts under each other, nothing wider than the page (no layout is checked)", () => {
  assert.ok(css("relief.html", ".sl-row", PHONE).includes("minmax(0,1fr)")); assert.ok(css("relief.html", ".sl-row").includes("overflow-wrap:anywhere")); assert.ok(/min-height:0/.test(css("relief.html", '.sh .sl-tick input', PHONE)));
});
run(all);
