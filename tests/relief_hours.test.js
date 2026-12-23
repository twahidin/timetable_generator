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
const has = (p, ...texts) => texts.forEach(x => assert.ok(p.pane().includes(x), `${x} not in: ${p.pane()}`));
const hasNot = (p, ...texts) => texts.forEach(x => assert.ok(!p.pane().includes(x), `${x} in: ${p.pane()}`));
const all = []; const t = (name, f) => all.push([name, f]);
const SCHOOL = Object.fromEntries(DAYS.map(d => [d, "school"]));

t("the tab: after Reliefs I'm covering, for someone asked and for the relief team, opened by its address", async () => {
  let p = await opened(view(entry()));
  assert.ok(!p.$("#pane-hours").hidden && !p.$("#tab-hours").hidden); assert.strictEqual(p.text("#tab-hours"), "Scheduled hours");
  const ids = p.all("#tabs button").map(b => b.id); assert.strictEqual(ids.indexOf("tab-hours"), ids.indexOf("tab-covering") + 1);
  p = await opened(view(entry()), {}, { me: { hours_asked: false } }); assert.ok(p.$("#tab-hours").hidden && p.$("#pane-hours").hidden); assert.ok(!p.calls.some(c => c.url.startsWith(URL)));
  p = await opened(view(null, { list: [] }), {}, { me: { hours_asked: false, can_team: true } }); assert.ok(!p.$("#tab-hours").hidden);
  has(p, "Nobody has been asked for their hours here yet."); assert.strictEqual(p.all("#pane-hours button").length, 0);
  p = await opened(view(null, { list: [{ name: RUTH }] }), {}, { me: { hours_asked: false, can_team: true } }); has(p, "You have not been asked for your hours."); hasNot(p, "Nobody");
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
  const form = async () => { const wait = later(), p = await opened(view(null, { list: [] }), { "read-csv": wait.answer }, { me: { hours_asked: false, can_team: true } });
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
  const p = await opened(view(null, { list: [] }), { look: ok({ lessons: [`${RUTH} teaches 1A Art on Mon`] }), "read-csv": ok({ hours: SENT }), "form.csv": { status: 200, data: "csv" } }, { me: { hours_asked: false, can_team: true } });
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
  assert.ok(rule(".sh-times input", PHONE).includes("min-width:0") && rule(".sh-note").includes("overflow-wrap:anywhere"));
});
run(all);
