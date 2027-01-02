// Plain-assert tests for the Emails card on Relief settings (static/relief-mail.js): run with `node tests/relief_mail.test.js`.
const assert = require("assert");
const { open, run } = require("./dom.js");
const MAYA = "Ms Maya Lee", SAM = "Mr Sam Tan", API = "/api/relief/email";
const ok = data => ({ status: 200, data }), IS = { on: false, at: "08:00", ros: false, reliefs: false, saved_by: null, saved_at: null, result: null, set_up: true, to: [], mails: [], domains: ["one.example", "two.example"], gone: [], staff: [{ name: SAM, role: "HOD" }, { name: MAYA, role: "Executive" }] };
async function opened(is, answer = () => null, more = {}) {
  const p = open("relief-settings.html", { ...more, server: c => answer(c) || (is.status ? is : ok(Object.assign({}, IS, is))) });
  p.run("relief-mail.js"); await p.settle(); p.card = () => p.text("#emails"); p.sent = () => p.calls.filter(c => c.method && c.method !== "GET").map(c => [c.method, c.url, c.body]);
  p.set = async (id, on) => { p.$(id).checked = on; await p.change(id); };
  return p;
}
const all = []; const t = (name, f) => all.push([name, f]);

t("nothing for whoever may not, and a shared code is told why", async () => {
  const p = await opened({ status: 401, data: { error: "Please sign in again." } }); assert.ok(p.$("#emails").hidden); assert.strictEqual(p.card(), "");
  const q = await opened({ status: 403, data: { error: "Sign in with your own name to change the emails." } }); assert.ok(q.card().includes("Sign in with your own name")); assert.ok(!q.$("#emSave"));
});
t("both are off at first; a switch is saved by the card's own Save", async () => {
  const p = await opened({}, c => c.method === "PUT" ? ok(Object.assign({}, IS, c.body, { saved_by: MAYA, saved_at: "2026-10-12T09:00" })) : null);
  assert.ok(!p.$("#emOn").checked && !p.$("#emRo").checked && p.$("#emSave").disabled); assert.ok(p.card().includes("Nobody chosen yet.") && p.card().includes("None sent yet."), p.card());
  await p.set("#emOn", true); assert.ok(p.card().includes("Changes not saved.") && !p.$("#emSave").disabled); await p.change("#emAt", "07:45"); await p.click("#emSave");
  assert.deepStrictEqual(p.sent(), [["PUT", API, { on: true, at: "07:45", ros: false, reliefs: false, to: [], mails: [] }]]); assert.ok(p.card().includes("Saved.") && p.card().includes(`Saved by ${MAYA}, Mon 12 Oct`) && p.$("#emSave").disabled, p.card());
});
t("who gets the daily email is chosen by name, and taken off", async () => {
  const p = await opened({ to: [SAM] }, c => c.method === "PUT" ? ok(Object.assign({}, IS, c.body)) : null);
  assert.ok(p.card().includes("Who gets it (1)") && p.$("#emAdd").disabled); assert.deepStrictEqual(p.all("#emPick option").map(o => o.value), ["", MAYA]); assert.ok(p.text("#emPick").includes("Ms Maya Lee · Executive"));
  await p.change("#emPick", MAYA); assert.ok(!p.$("#emAdd").disabled && p.$("#emSave").disabled, "choosing is not adding"); await p.click("#emAdd"); assert.ok(p.card().includes("Who gets it (2)") && p.card().includes("Changes not saved."));
  await p.click(`[data-untake="${SAM}"]`); assert.ok(p.card().includes("Who gets it (1)")); await p.click("#emSave"); assert.deepStrictEqual(p.sent()[0][2].to, [MAYA]);
});
t("a name picked and not added is not lost at Save", async () => {
  const p = await opened({ to: [SAM] }); await p.change("#emPick", MAYA); await p.set("#emOn", true); assert.strictEqual(p.$("#emPick").value, MAYA); await p.click("#emSave"); assert.deepStrictEqual(p.sent()[0][2].to, [MAYA, SAM].sort());
});
const TAN = { name: "Made-up Tan", address: "tan@one.example" };
t("an address is typed in with a name, saved and taken off", async () => {
  const p = await opened({}, c => c.method === "PUT" ? ok(Object.assign({}, IS, c.body)) : null);
  assert.ok(p.card().includes("Also send to these email addresses (0)") && p.card().includes("@one.example or @two.example") && p.$("#emMAdd").disabled, p.card());
  await p.change("#emName", TAN.name); assert.ok(p.$("#emMAdd").disabled); await p.change("#emAddr", " Tan@One.example "); assert.ok(!p.$("#emMAdd").disabled && p.$("#emSave").disabled, "typing is not adding");
  await p.click("#emMAdd"); assert.ok(p.card().includes("Made-up Tan, tan@one.example") && p.$("#emAddr").value === "" && p.card().includes("Changes not saved."), p.card());
  await p.click("#emSave"); assert.deepStrictEqual(p.sent()[0][2].mails, [TAN]);
  await p.click(`[data-unmail="${TAN.address}"]`); await p.click("#emSave"); assert.deepStrictEqual(p.sent()[1][2].mails, []);
});
t("another domain is refused at once, and one already there is not added twice", async () => {
  const p = await opened({ mails: [TAN] }); await p.change("#emName", "X");
  for (const bad of ["x@gmail.com", "x@sub.one.example", "x@one.example.evil", "x y@one.example", "one.example"]) { await p.change("#emAddr", bad); await p.click("#emMAdd"); assert.ok(p.$("#emMsg.bad") && p.text("#emMsg").includes("Only addresses ending in @one.example or @two.example"), bad); assert.strictEqual(p.$("#emAddr").value, bad); }
  await p.change("#emAddr", "TAN@one.example"); await p.click("#emMAdd"); assert.strictEqual(p.text("#emMsg"), "tan@one.example is already on the list."); assert.ok(p.$("#emSave").disabled);
});
t("an address typed and not added is not lost at Save, nor saved when it is wrong", async () => {
  const p = await opened({}, c => c.method === "PUT" ? ok(Object.assign({}, IS, c.body)) : null); await p.set("#emRo", true); await p.change("#emName", TAN.name); await p.change("#emAddr", "x@gmail.com"); await p.click("#emSave"); assert.deepStrictEqual(p.sent(), []);
  await p.change("#emAddr", TAN.address); await p.click("#emSave"); assert.deepStrictEqual(p.sent()[0][2].mails, [TAN]);
});
t("a test goes to one address", async () => {
  const p = await opened({ mails: [TAN] }, c => c.url === API + "/test" ? ok({ said: "Test sent." }) : null); await p.click(`[data-testmail="${TAN.address}"]`);
  assert.deepStrictEqual(p.sent(), [["POST", API + "/test", { address: TAN.address }]]); assert.strictEqual(p.text("#emMsg"), "Test sent.");
});
t("one who left is said", async () => { const p = await opened({ to: [SAM, "Mx Gone"], gone: ["Mx Gone"] }); assert.ok(p.card().includes("Mx Gone can no longer get it: they have left or are switched off."), p.card()); });
t("a refusal keeps what was chosen", async () => {
  const p = await opened({}, c => c.method === "PUT" ? { status: 400, data: { error: "Choose a time from 06:00 to 11:55." } } : null); await p.set("#emRo", true); await p.click("#emSave");
  assert.strictEqual(p.text("#emMsg"), "Choose a time from 06:00 to 11:55."); assert.ok(p.$("#emRo").checked && !p.$("#emSave").disabled);
});
t("how the last one went", async () => {
  const R = { day: "2026-10-13", at: "2026-10-13T08:00+08:00", sent: 7, unsure: 1, none: [SAM], failed: [], why: null, over: true };
  const p = await opened({ result: R }); assert.ok(p.text("#emLast").includes("Tue 13 Oct, 08:00: sent to 7 people. 1 person may not have it: the hub could not tell. No address: Mr Sam Tan."), p.text("#emLast")); assert.ok(!p.$("#emLast .bad"));
  const q = await opened({ result: Object.assign({}, R, { unsure: 0, none: [], failed: [SAM], why: "The hub could not be reached.", over: false }) }); assert.ok(q.text("#emLast .bad").includes("Not sent to Mr Sam Tan. The hub could not be reached. It is being tried again."), q.text("#emLast"));
});
t("a test, and who has no address", async () => {
  const p = await opened({}, c => c.url === API + "/test" ? ok({ said: "Sent. Look in your inbox, and in Spam." }) : c.url === API + "/who" ? ok({ readers: [SAM], officers: [], teachers: [MAYA] }) : null);
  await p.click("#emTest"); assert.strictEqual(p.text("#emMsg"), "Sent. Look in your inbox, and in Spam."); await p.click("#emWho");
  assert.ok(p.card().includes("Chosen for the daily email the hub has no address for: Mr Sam Tan.") && p.card().includes("Reporting officers not on Telegram: the hub has an address for everybody.") && p.card().includes("Teachers not on Telegram the hub has no address for: Ms Maya Lee."), p.card());
});
t("an officer who could not be emailed is named", async () => { const p = await opened({ ro_failed: [{ name: SAM, day: "2026-10-12" }] }); assert.ok(p.card().includes("could not be emailed about an absence: Mr Sam Tan (Mon 12 Oct). Please tell them yourself."), p.card()); });
const TODAY = "Staff absences · Tue 13 Oct · 1 away\n\nTEACHERS (1)\nMr Sam Tan · whole day", report = c => c.url === API + "/today" ? ok({ day: "2026-10-13", text: TODAY }) : null;
t("today's report is copied, and shown", async () => {
  const copied = [], p = await opened({}, report, { more: { navigator: { clipboard: { writeText: async v => { copied.push(v); } } } } }); assert.ok(!p.$("#emText"));
  await p.click("#emToday"); assert.deepStrictEqual(copied, [TODAY]); assert.strictEqual(p.$("#emText").value, TODAY); assert.strictEqual(p.text("#emMsg"), "Copied. Check it, then paste it in your email or message."); assert.deepStrictEqual(p.sent(), [["POST", API + "/today", {}]]);
  await p.set("#emOn", true); assert.strictEqual(p.$("#emText").value, TODAY, "it stays"); await p.click("#emHide"); assert.ok(!p.$("#emText"));
});
t("one that cannot be copied is there to copy by hand", async () => {
  const p = await opened({}, report, { more: { navigator: { clipboard: { writeText: async () => { throw new Error("no"); } } } } }); await p.click("#emToday");
  assert.strictEqual(p.$("#emText").value, TODAY); assert.strictEqual(p.text("#emMsg"), "It could not be copied here. Select the text below and copy it."); assert.ok(p.$("#emMsg.bad"));
});
t("no report: why, and no old one left", async () => {
  let bad = false; const p = await opened({}, c => c.url === API + "/today" && bad ? { status: 500, data: { error: "The report could not be made." } } : report(c), { more: { navigator: { clipboard: { writeText: async () => {} } } } });
  await p.click("#emToday"); bad = true; await p.click("#emToday"); assert.strictEqual(p.text("#emMsg"), "The report could not be made."); assert.ok(!p.$("#emText"));
});
t("relief teachers have a switch of their own", async () => { const p = await opened({}); assert.ok(!p.$("#emRe").checked); assert.ok(p.card().includes("Email relief teachers who are not on Telegram, and absent teachers once their relief is acknowledged"), p.card()); assert.ok(p.card().includes("For a relief today, still call whoever has not acknowledged. An absent teacher is told once who covers each lesson."), p.card()); await p.set("#emRe", true); await p.click("#emSave"); assert.strictEqual(p.sent()[0][2].reliefs, true); });
t("no hub is said", async () => { const p = await opened({ set_up: false }); assert.ok(p.card().includes("not connected to the hub")); });

run(all);
