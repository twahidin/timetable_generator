// Plain-assert tests for the Telegram card of the Relief settings page (static/relief-settings.js): run with `node tests/relief_settings.test.js`.
// The page's own HTML and script run in a small stand-in for the browser (tests/dom.js), against answers written here.
const assert = require("assert");
const { open, later, run } = require("./dom.js");

const URL = "/api/relief/telegram", ADMIN = `${URL}/admin`, BASE = "https://ctss.example";
const SAM = "Mr Sam Tan", MAYA = "Ms Maya Lee", EVE = "Ms Evelyn Koh", RUTH = "Ms Ruth Goh";
const NOT_SET = "Not set up yet. The bot's token goes in Railway's variables (TELEGRAM_BOT_TOKEN) of the copy the school uses; then come back here and press Connect. How to make the bot is in docs/DEPLOY.md.";
const SET = "The token is set. Connect points Telegram at this copy of the app.", ONE = "The bot works on one copy of the app only. Connect it on the copy the school uses.", PRACTICE = "Practice mode: nothing is sent to Telegram.";
const ON = `Connected as @made_up_bot since Mon 12 Oct: ${BASE}`, SURE = "Disconnect? Nobody gets messages until it is connected again.";
const ok = data => ({ status: 200, data }), no = (status, error) => ({ status, data: { error } });
const OFF = { token_set: false, practice: false, connected: false, bot: null, base: null, at: null, linked: [], not_linked: [EVE, MAYA, RUTH, SAM], people: 4 };
const TOKEN = Object.assign({}, OFF, { token_set: true });
const link = (name, handle = null, at = "2026-10-12T09:15:00+08:00") => ({ name, handle, at });
const CONNECTED = Object.assign({}, TOKEN, { connected: true, bot: "made_up_bot", base: BASE, at: "2026-10-12T08:00:00+08:00", linked: [link(MAYA), link(SAM, "sam_made_up")], not_linked: [EVE, RUTH] });
const SETTINGS = { settings: { rules: ["Use planned relief first."], limits: { fat_per_day: 3, other_per_day: null, never: [] }, times: { report_after: 30, weekly_day: "Fri", weekly_at: "15:00", morning_at: "06:30", send_from: "06:45", cut_off: "14:00", work_at: "07:30" },
  calendar: { terms: [], holidays: [] }, fat_role: "", missing: [], saved_at: "", saved_by: "" }, lists: { management: [], team: [], added: [] }, can_admin: false, people: [], roles: [], weeks: 2, can_save: true, can_codes: true };

/* the settings page; api: "GET admin", "POST connect", … -> an answer, a promise of one, or a function of the call */
async function opened(api, settings = ok(SETTINGS)) {
  const p = open("relief-settings.html", { server: call => {
    if (!call.url.startsWith(URL)) return typeof settings === "function" ? settings(call) : settings;
    const a = p.api[`${call.method} ${call.url.slice(URL.length + 1)}`];
    return typeof a === "function" ? a(call) : a;
  } });
  p.api = api;
  p.run("draft.js", "renames.js", "publishview.js", "publish-box.js", "sgcalendar.js", "relief-settings.js");
  await p.settle();
  p.card = () => p.text("#telegram");
  p.top = () => p.text("#tgTop");
  p.live = () => p.all("#telegram [aria-live]").map(e => `${e.id}: ${p.text(e)}`);
  p.sent = () => p.calls.filter(c => c.url.startsWith(URL)).map(c => `${c.method} ${c.url.slice(URL.length + 1)}${c.body && Object.keys(c.body).length ? " " + JSON.stringify(c.body) : ""}`);
  p.buttons = () => p.all("#telegram button").map(b => p.text(b) + (b.disabled ? " (off)" : ""));
  p.row = name => p.all("#telegram li").find(li => p.text(li).includes(name));
  p.in = (name, label) => p.click([...p.row(name).querySelectorAll("button")].find(b => p.text(b) === label));
  return p;
}
const all = []; const t = (name, f) => all.push([name, f]);
const none = p => { assert.strictEqual(p.$("#telegram").innerHTML, ""); assert.ok(p.$("#telegram").hidden, "no empty region called Telegram"); };

t("nothing for whoever cannot read it, and no way off the page", async () => {
  for (const a of [no(403, "No."), no(401, "Please sign in again."), { status: 401 }]) { const p = await opened({ "GET admin": a }); none(p); assert.strictEqual(p.location.href, ""); assert.ok(p.text("#main").includes("Relief rules"), "the settings are there"); }
});
t("it cannot be read just now: why, and Try again", async () => {
  for (const [a, text] of [[no(500, "Made up."), "Made up."], [new Error("x"), "Could not reach the server. Check the connection and try again."], [{ status: 503 }, "Something went wrong. Try again."]]) {
    const p = await opened({ "GET admin": a }); assert.strictEqual(p.card(), `Telegram ${text} Try again`); assert.ok(p.$("#tgTop .msg.bad")); p.api["GET admin"] = ok(TOKEN); await p.click("#telegram button", "Try again"); assert.strictEqual(p.card(), `Telegram ${SET} ${ONE} Connect the bot`);
    assert.strictEqual(p.focus(), p.find("button", "Connect the bot"));
  }
  const p = await opened({ "GET admin": no(500, "Made up.") }), wait = later(); p.api["GET admin"] = wait.answer; await p.click("#telegram button", "Try again"); assert.deepStrictEqual(p.buttons(), ["Try again (off)"]); wait.give(403, { error: "No." }); await p.settle(); none(p);
});
t("the settings cannot be read: the card does not need them", async () => {
  const p = await opened({ "GET admin": ok(TOKEN) }, no(409, "Publish the timetable first.")); assert.ok(p.text("#main").includes("Publish the timetable first.")); assert.ok(p.card().includes(SET));
});
t("the card's place is hidden until there is something in it, and again when there is not", async () => {
  const wait = later(), p = await opened({ "GET admin": wait.answer });
  none(p);
  wait.give(500, { error: "Made up." });
  await p.settle();
  assert.ok(!p.$("#telegram").hidden);
  p.api["GET admin"] = no(403, "No.");
  await p.click("#telegram button", "Try again");
  none(p);
  const q = await opened({ "GET admin": ok(TOKEN) });
  assert.ok(!q.$("#telegram").hidden);
});
t("what the settings say of the reporting officer", async () => {
  const p = await opened({ "GET admin": ok(OFF) });
  assert.ok(p.text("#main").includes("Reporting officer Is told on Telegram, when they have linked it, when someone who names them asks for relief."));
  assert.ok(!p.text("#main").includes("Is told when someone"));
});
t("no token", async () => {
  const p = await opened({ "GET admin": ok(OFF) }); assert.strictEqual(p.card(), `Telegram ${NOT_SET}`); assert.deepStrictEqual(p.buttons(), []); assert.strictEqual(p.text("#telegram h2"), "Telegram"); assert.deepStrictEqual(p.sent(), ["GET admin"]);
});
t("a token, not connected; Connect the bot", async () => {
  const wait = later(), p = await opened({ "GET admin": ok(TOKEN), "POST connect": wait.answer }); assert.strictEqual(p.card(), `Telegram ${SET} ${ONE} Connect the bot`);
  await p.click("button", "Connect the bot"); assert.deepStrictEqual(p.buttons(), ["Connect the bot (off)"]); await p.click("button", "Connect the bot"); assert.deepStrictEqual(p.sent(), ["GET admin", "POST connect"]);
  wait.give(200, CONNECTED); await p.settle(); assert.strictEqual(p.top(), `${ON} 2 of 4 linked ${ONE}`); assert.deepStrictEqual(p.buttons().slice(0, 2), ["Connect again", "Disconnect"]); assert.strictEqual(p.text("#tgSay"), "Connected."); assert.strictEqual(p.focus(), p.find("button", "Connect again"));
});
t("connected: the lists", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED) }); assert.strictEqual(p.top(), `${ON} 2 of 4 linked ${ONE}`);
  assert.deepStrictEqual(p.all("#telegram summary").map(s => p.text(s)), ["Not linked (2)", "Linked (2)"]); assert.deepStrictEqual(p.all("#telegram details").map(d => d.open), [false, false]);
  assert.deepStrictEqual(p.all("#telegram li").map(li => p.text(li)), [EVE, RUTH, `${MAYA} since Mon 12 Oct Unlink`, `${SAM} @sam_made_up · since Mon 12 Oct Unlink`]);
  const q = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { linked: [link("Mr Gone Away"), link(MAYA), link(SAM)], not_linked: [], people: 2 })) }); assert.ok(q.top().includes("2 of 2 linked")); assert.deepStrictEqual(q.all("#telegram summary").map(s => p.text(s)), ["Not linked (0)", "Linked (3)"], "whoever left can be unlinked too");
  const r = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { linked: [] })) }); assert.ok(r.top().includes("2 of 4 linked")); assert.ok(r.card().includes("Linked (0)"));
  for (const odd of [{ linked: null, not_linked: "x", people: null }, { linked: "x", not_linked: null, people: 0 }, { linked: [], not_linked: [], people: 0, at: null, base: null }]) { const s = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, odd)) }); assert.ok(s.top().includes("0 of 0 linked") && !/undefined|NaN|null/.test(s.card()), s.card()); }
  const u = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { at: null, base: null, linked: [link(SAM, null, null)] })) }); assert.strictEqual(u.top(), `Connected as @made_up_bot 2 of 4 linked ${ONE}`); assert.strictEqual(u.text(u.row(SAM)), `${SAM} Unlink`);
});
t("practice mode is said on top, whatever the state", async () => {
  for (const d of [TOKEN, CONNECTED]) { const p = await opened({ "GET admin": ok(Object.assign({}, d, { practice: true })) }); assert.ok(p.top().startsWith(PRACTICE)); assert.ok(p.$("#tgTop .notice")); }
  for (const d of [OFF, TOKEN, CONNECTED]) { const p = await opened({ "GET admin": ok(d) }); assert.ok(!p.card().includes("Practice")); }
});
t("Connect again", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED), "POST connect": ok(Object.assign({}, CONNECTED, { base: "https://other.example" })) }); await p.click("button", "Connect again"); assert.deepStrictEqual(p.sent(), ["GET admin", "POST connect"]);
  assert.ok(p.top().startsWith("Connected as @made_up_bot since Mon 12 Oct: https://other.example")); assert.strictEqual(p.text("#tgSay"), "Connected."); assert.strictEqual(p.focus(), p.find("button", "Connect again"));
});
t("Disconnect asks first", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED) }); await p.click("button", "Disconnect"); assert.deepStrictEqual(p.sent(), ["GET admin"]); assert.ok(p.card().includes(`${SURE} Disconnect Keep it`)); assert.strictEqual(p.focus(), p.find("button", "Keep it"), "a second Return does not disconnect");
  await p.click("button", "Keep it"); assert.ok(!p.card().includes(SURE)); assert.strictEqual(p.focus(), p.find("button", "Disconnect")); await p.click("button", "Disconnect"); assert.strictEqual((await p.key(p.find("button", "Keep it"), "Escape")).defaultPrevented, true); assert.ok(!p.card().includes(SURE));
  p.api["POST connect"] = ok(CONNECTED); await p.click("button", "Disconnect"); await p.click("button", "Connect again"); assert.ok(!p.card().includes(SURE), "done something else: the question goes"); p.calls.pop();
  const wait = later(); p.api["POST disconnect"] = wait.answer; await p.click("button", "Disconnect"); await p.click("button", "Disconnect"); assert.deepStrictEqual(p.sent(), ["GET admin", "POST disconnect"]); assert.ok(p.buttons().every(b => b.endsWith("(off)")), p.buttons().join());
  await p.click("button", "Disconnect"); await p.click("button", "Keep it"); await p.key(p.find("button", "Keep it"), "Escape"); assert.ok(p.card().includes(SURE)); assert.strictEqual(p.sent().length, 2); wait.give(200, TOKEN); await p.settle();
  assert.strictEqual(p.card(), `Telegram ${SET} ${ONE} Connect the bot`); assert.strictEqual(p.focus(), p.find("button", "Connect the bot"));
});
t("Unlink asks first, in its own row", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED) }), ask = `Stop relief messages to ${SAM}?`; await p.click("#telegram summary", "Linked (2)"); await p.in(SAM, "Unlink"); assert.strictEqual(p.text(p.row(SAM)), `${SAM} @sam_made_up · since Mon 12 Oct ${ask} Unlink Keep it`);
  assert.strictEqual(p.focus(), p.find("button", "Keep it")); assert.ok(p.find('details[data-k="yes"]').open, "the list stays open"); await p.in(SAM, "Keep it"); assert.ok(!p.card().includes(ask)); assert.strictEqual(p.focus(), [...p.row(SAM).querySelectorAll("button")][0]);
  await p.in(MAYA, "Unlink"); await p.in(SAM, "Unlink"); assert.ok(!p.card().includes(`Stop relief messages to ${MAYA}?`), "one question at a time"); await p.click("button", "Disconnect"); assert.ok(!p.card().includes(ask)); await p.click("button", "Keep it"); await p.in(SAM, "Unlink");
  const wait = later(); p.api["POST unlink"] = wait.answer; await p.in(SAM, "Unlink"); assert.deepStrictEqual(p.sent(), ["GET admin", `POST unlink {"name":"${SAM}"}`]); assert.ok(p.buttons().every(b => b.endsWith("(off)"))); await p.in(SAM, "Unlink"); assert.strictEqual(p.sent().length, 2);
  wait.give(200, Object.assign({}, CONNECTED, { linked: [link(MAYA)], not_linked: [EVE, RUTH, SAM] })); await p.settle(); assert.ok(p.top().includes("1 of 4 linked")); assert.deepStrictEqual(p.all("#telegram summary").map(s => p.text(s)), ["Not linked (3)", "Linked (1)"]);
  assert.strictEqual(p.focus(), p.find('details[data-k="yes"] summary')); assert.deepStrictEqual(p.all("#telegram details").map(d => d.open), [false, true]); assert.strictEqual(p.$("#tgSay").innerHTML, "");
});
t("a name that looks like another's, and one with quotes", async () => {
  const odd = `Mr "Sam" O'Tan <b>`, p = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { linked: [link(odd), link(SAM)] })), "POST unlink": ok(CONNECTED) }); await p.in(odd, "Unlink"); assert.ok(p.row(odd).querySelector(".ask") && !p.row(SAM).querySelector(".ask")); assert.strictEqual(p.focus(), p.find("button", "Keep it"));
  await p.in(odd, "Keep it"); assert.strictEqual(p.focus(), p.row(odd).querySelector("button")); await p.in(odd, "Unlink"); await p.in(odd, "Unlink"); assert.deepStrictEqual(p.calls[p.calls.length - 1].body, { name: odd });
});
t("a refusal is the server's sentence, and what there is now is read again", async () => {
  const off = "Disconnected here, but Telegram did not answer. The app reads and sends nothing now.", p = await opened({ "GET admin": ok(CONNECTED), "POST disconnect": () => { p.api["GET admin"] = ok(TOKEN); return no(502, off); } });
  await p.click("button", "Disconnect"); await p.click("button", "Disconnect"); assert.strictEqual(p.card(), `Telegram ${SET} ${ONE} Connect the bot ${off}`); assert.deepStrictEqual(p.sent(), ["GET admin", "POST disconnect", "GET admin"]); assert.ok(p.$("#tgSay .msg.bad")); assert.strictEqual(p.focus(), p.find("button", "Connect the bot"));
  for (const text of ["Add the bot's token in Railway variables first (TELEGRAM_BOT_TOKEN).", "Telegram needs a secure address: open the app at its https address and press Connect there."]) { p.api["POST connect"] = no(409, text); await p.click("button", "Connect the bot"); assert.strictEqual(p.text("#tgSay"), text); assert.deepStrictEqual(p.buttons(), ["Connect the bot"]); }
  p.api["POST connect"] = ok(CONNECTED); await p.click("button", "Connect the bot"); assert.strictEqual(p.text("#tgSay"), "Connected."); assert.ok(p.$("#tgSay .msg.ok"));
  const gone = "That person has no Telegram linked."; p.api["POST unlink"] = () => { p.api["GET admin"] = ok(Object.assign({}, CONNECTED, { linked: [link(MAYA)], not_linked: [EVE, RUTH, SAM] })); return no(404, gone); }; await p.in(SAM, "Unlink"); await p.in(SAM, "Unlink"); assert.strictEqual(p.text("#tgSay"), gone); assert.ok(p.card().includes("Linked (1)") && !p.card().includes("Stop relief"));
  p.api["POST unlink"] = new Error("x"); await p.in(MAYA, "Unlink"); await p.in(MAYA, "Unlink"); assert.strictEqual(p.text("#tgSay"), "Could not reach the server. Check the connection and try again."); assert.ok(p.row(MAYA).querySelector(".ask"), "the question is still there"); assert.strictEqual(p.focus(), p.find("button", "Keep it")); assert.ok(p.buttons().every(b => !b.endsWith("(off)")));
  await p.in(MAYA, "Keep it"); assert.strictEqual(p.text("#tgSay"), "", "and the sentence goes with it");
});
t("a question about what is no more does not come back", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED), "POST disconnect": () => { p.api["GET admin"] = ok(TOKEN); return no(502, "x"); } }); await p.click("button", "Disconnect"); await p.click("button", "Disconnect");
  p.api["POST connect"] = () => { p.api["GET admin"] = ok(CONNECTED); return no(502, "No answer."); }; await p.click("button", "Connect the bot"); assert.ok(p.top().startsWith(ON) && !p.card().includes(SURE));
  p.api["POST unlink"] = () => { p.api["GET admin"] = ok(Object.assign({}, CONNECTED, { linked: [link(MAYA)] })); return no(404, "Gone."); }; await p.in(SAM, "Unlink"); await p.in(SAM, "Unlink"); p.api["GET admin"] = ok(CONNECTED); p.api["POST connect"] = no(502, "x"); await p.click("button", "Connect again"); assert.ok(p.row(SAM) && !p.card().includes("Stop relief"));
  p.api["POST unlink"] = () => { p.api["GET admin"] = ok(TOKEN); return no(502, "x"); }; await p.in(SAM, "Unlink"); await p.in(SAM, "Unlink"); p.api["POST connect"] = () => { p.api["GET admin"] = ok(CONNECTED); return no(502, "x"); }; await p.click("button", "Connect the bot"); assert.ok(p.row(SAM) && !p.card().includes("Stop relief"));
  p.api["POST unlink"] = () => { p.api["GET admin"] = ok(Object.assign({}, CONNECTED, { linked: "x" })); return no(502, "x"); }; await p.in(SAM, "Unlink"); await p.in(SAM, "Unlink"); assert.ok(!p.card().includes("Stop relief")); assert.ok(p.buttons().every(b => !b.endsWith("(off)")));
});
t("the focus: where it was, in the card or not, unless what had it is gone", async () => {
  const start = async () => { const p = await opened({ "GET admin": ok(CONNECTED) }), wait = later(); p.api["POST connect"] = wait.answer; await p.click("button", "Connect again"); return [p, () => { wait.give(200, Object.assign({}, CONNECTED, { linked: [link(MAYA)], not_linked: [EVE, RUTH, SAM] })); return p.settle(); }]; };
  let [p, give] = await start(); p.find('textarea[data-rule="0"]').focus(); await give(); assert.strictEqual(p.focus(), p.find('textarea[data-rule="0"]'), "in the form");
  for (const k of ["no", "yes"]) { [p, give] = await start(); p.find(`details[data-k="${k}"] summary`).focus(); await give(); assert.strictEqual(p.focus(), p.find(`details[data-k="${k}"] summary`), k); }
  [p, give] = await start(); p.focused = null; await give(); assert.strictEqual(p.focus(), p.find("button", "Connect again"));
  p = await opened({ "GET admin": ok(CONNECTED), "POST connect": ok(CONNECTED) }); await p.in(SAM, "Unlink"); p.find("button", "Disconnect").focus(); await p.key(p.focus(), "Escape"); assert.strictEqual(p.focus(), p.find("button", "Disconnect")); await p.click("button", "Connect again"); assert.strictEqual(p.focus(), p.find("button", "Connect again"));
  await p.in(SAM, "Unlink"); const maya = () => p.row(MAYA).querySelector("button"), was = maya(); was.focus(); await p.key(was, "Escape"); assert.notStrictEqual(maya(), was, "the list was drawn again"); assert.strictEqual(p.focus(), maya(), "and Maya's button has the focus still");
});
t("what was said goes when something else is asked for", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED), "POST connect": no(502, "No answer.") }), wait = later(); await p.click("button", "Connect again"); assert.strictEqual(p.text("#tgSay"), "No answer."); p.api["POST connect"] = wait.answer; await p.click("button", "Connect again"); assert.strictEqual(p.text("#tgSay"), ""); wait.give(200, CONNECTED); await p.settle();
  assert.strictEqual(p.text("#tgSay"), "Connected."); await p.click("button", "Disconnect"); assert.strictEqual(p.text("#tgSay"), "");
});
t("off while it is read again after a refusal; what cannot be read again stays as it was", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED), "POST connect": no(502, "No answer.") }), wait = later(); p.api["GET admin"] = wait.answer; await p.click("button", "Connect again"); assert.ok(p.buttons().every(b => b.endsWith("(off)"))); wait.give(500, { error: "x" }); await p.settle();
  assert.ok(p.top().startsWith(ON)); assert.strictEqual(p.text("#tgSay"), "No answer."); assert.ok(p.buttons().every(b => !b.endsWith("(off)")));
});
t("signed out: said, with a way to sign in that does not leave the page", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED) }); p.api["GET admin"] = p.api["POST connect"] = no(401, "Please sign in again."); await p.click("button", "Connect again"); assert.ok(p.text("#tgSay").startsWith("Please sign in again."));
  const a = p.find("#tgSay a"); assert.deepStrictEqual([a.getAttribute("href"), a.getAttribute("target")], ["/login", "_blank"]); assert.strictEqual(p.location.href, ""); assert.ok(p.top().startsWith(ON));
});
t("what is typed in the settings is never lost, and is not saved by this card", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED), "POST connect": ok(CONNECTED), "POST unlink": ok(CONNECTED), "POST disconnect": no(502, "x") }); await p.type('textarea[data-rule="0"]', "A rule not saved yet."); await p.type("#limFat", "5"); const area = p.find('textarea[data-rule="0"]');
  await p.click("button", "Connect again"); await p.in(SAM, "Unlink"); await p.in(SAM, "Unlink"); await p.click("button", "Disconnect"); await p.click("button", "Disconnect"); await p.key(p.find("button", "Keep it"), "Escape");
  assert.strictEqual(p.find('textarea[data-rule="0"]'), area); assert.deepStrictEqual([area.value, p.find("#limFat").value], ["A rule not saved yet.", "5"]); assert.ok(p.text('[data-bar]').includes("Changes not saved.")); assert.ok(p.calls.every(c => c.method !== "PUT"));
  const el = p.find("#tgState"), drawn = p.drawn.filter(x => x === el).length; await p.click('.savebar.first button[data-act="save"]'); assert.deepStrictEqual(p.calls.filter(c => c.method === "PUT").map(c => [c.url, c.body.rules[0], "telegram" in c.body]), [["/api/relief/settings", "A rule not saved yet.", false]]); assert.ok(p.find("#tgState") === el && p.drawn.filter(x => x === el).length === drawn, "nor does Save touch the card");
});
t("only what changes is drawn, and only the lines that change are live, each on its own", async () => {
  const p = await opened({ "GET admin": ok(CONNECTED) });
  assert.deepStrictEqual(p.live(), [`tgState: ${ON}`, "tgCount: 2 of 4 linked", "tgSay: "]);
  assert.ok(p.all("#telegram [aria-live]").every(e => e.getAttribute("aria-live") === "polite"));
  assert.ok(!p.live().join().includes(ONE) && p.card().includes(ONE));
  const state = p.find("#tgState"), count = p.find("#tgCount"), writes = el => p.drawn.filter(x => x === el).length, was = writes(state);
  p.api["POST unlink"] = ok(Object.assign({}, CONNECTED, { linked: [link(MAYA)], not_linked: [EVE, RUTH, SAM] }));
  await p.in(SAM, "Unlink");
  await p.in(SAM, "Unlink");
  assert.strictEqual(p.text(count), "1 of 4 linked");
  assert.strictEqual(writes(state), was, "how it is connected has not changed, and is not said again");
  p.api["POST connect"] = ok(Object.assign({}, CONNECTED, { linked: [link(MAYA)], not_linked: [EVE, RUTH, SAM] }));
  const n = writes(count);
  await p.click("button", "Connect again");
  assert.deepStrictEqual([writes(state), writes(count)], [was, n]);
  assert.strictEqual(p.text("#tgSay"), "Connected.");
  assert.ok(p.find("#tgState") === state && p.find("#tgCount") === count);
  p.api["POST disconnect"] = ok(TOKEN);
  await p.click("button", "Disconnect");
  await p.click("button", "Disconnect");
  assert.deepStrictEqual([p.text("#tgState"), p.text("#tgCount")], [SET, ""]);
  assert.ok(p.buttons().every(x => /[A-Za-z]/.test(x)));
});
t("everything is escaped", async () => {
  const mark = x => `<u title="${x}">'${x}'</u>&`, d = Object.assign({}, CONNECTED, { bot: mark("bot"), base: mark("base"), at: mark("at"), linked: [link(mark("name"), mark("handle"), mark("when"))], not_linked: [mark("free")] });
  const p = await opened({ "GET admin": ok(d), "POST unlink": no(400, mark("refusal")) }); await p.in(mark("name"), "Unlink"); await p.in(mark("name"), "Unlink"); for (const x of ["bot", "base", "at", "name", "handle", "when", "free", "refusal"]) assert.ok(p.card().includes(mark(x)), x); assert.strictEqual(p.all("#telegram u").length, 0);
  const q = await opened({ "GET admin": no(500, mark("error")) }); assert.ok(q.card().includes(mark("error"))); assert.strictEqual(q.all("#telegram u").length, 0);
});

const UNSENT = { failed: 2, unsure: 1, since: "2026-10-12", more: 0, items: [
  { what: "Relief planned", name: EVE, at: "2026-10-13T07:10:00+08:00", state: "failed" }, { what: "To the reporting officer", name: "Ms Rosa <b>Ng", at: "2026-10-12T15:00:00+08:00", state: "unsure" }] };
t("what could not be sent is said, by kind, name and time alone", async () => {
  const p = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { unsent: UNSENT })) });
  for (const x of ["2 messages could not be sent, 1 may not have been sent, since Mon 12 Oct.", `Relief planned · ${EVE} · Tue 13 Oct 07:10 · could not be sent`,
                   "To the reporting officer · Ms Rosa <b>Ng · Mon 12 Oct 15:00 · may not have been sent"]) assert.ok(p.card().includes(x), x);
  assert.ok(!p.$("#telegram").innerHTML.includes("<b>Ng"), "escaped");
  const one = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { unsent: Object.assign({}, UNSENT, { failed: 1, unsure: 0, items: UNSENT.items.slice(0, 1) }) })) });
  assert.ok(one.card().includes("1 message could not be sent since Mon 12 Oct."));
  const unsure = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { unsent: Object.assign({}, UNSENT, { failed: 0, unsure: 1, more: 5, items: UNSENT.items.slice(1) }) })) });
  assert.ok(unsure.card().includes("1 message may not have been sent since Mon 12 Oct.") && unsure.card().includes("and 5 more"));
  for (const none of [null, undefined, {}, 7]) { const q = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { unsent: none })) }); assert.ok(!/could not be sent|may not have been sent/.test(q.card()), String(none)); }
});

/* ---- Send-out, Task 1 ---- */
t("the times card: the three times in place of Fill open lessons at, and the work reminders", async () => {
  const p = await opened({ "GET admin": ok(TOKEN) }), text = p.text("#main");
  for (const x of ["Morning message to the relief team at", "One message on Telegram with everything waiting for today. Not on weekends or holidays.",
                   "Earliest send-out to relief teachers", "Nothing reaches a relief teacher before this time of a school day, whenever Send out was pressed. School hours for relief teachers run from here to the cut-off.",
                   "Cut-off for the day's relief", "After it, nobody on the team is pinged about today, and the team works on the next school day. Until the next morning message, the team is not disturbed.",
                   "Remind the absent teacher to set work at", "Once, on the day itself, and only while a lesson of that day has no work. Any absence, asked or planned.", "minutes after the relief was sent out", "To the relief team, once for each relief."]) assert.ok(text.includes(x), x);
  assert.ok(!text.includes("Fill open lessons at") && !text.includes("to acknowledge and set work") && !text.includes("the evening before") && !text.includes("every"+" 15"));
  for (const x of ["The AI starts picking at", "On the school day before the lesson. Until then the two heads of the department can assign first. A request sent after it, or on the day, is picked for at once, and Fill now never waits."]) assert.ok(text.includes(x), x);
  for (const k of ["morning_at", "send_from", "cut_off", "work_at", "report_after", "pick_from"]) assert.ok(p.$(`input[data-t="${k}"]`), k);
  for (const k of ["remind_at", "report_every", "work_eve", "work_day"]) assert.ok(!p.$(`[data-t="${k}"]`), k);
});

/* ---- Send-out, final fix wave ---- */
t("the sentence that is always true names Send out and a head's own choice", async () => {
  const p = await opened({ "GET admin": ok(TOKEN) }), text = p.text("#main");
  assert.ok(text.includes("Always true, whatever the rules say: only teachers free at that time · never someone away that day · nothing reaches a relief teacher until the relief team approves it and sends it out, or a head chooses them when planning."), text);
  assert.ok(!text.includes("approves before anything is sent"));
});

/* ---- Scheduled hours, Task 1 ---- */
t("saving sends each term's mark back; a term added on the page sends a null one", async () => {
  const term = (id, name, start, end) => ({ id, name, start, end, starts_as: "Odd", open: false });
  const terms = [term("aaaa1111", "Term 1", "2027-01-04", "2027-03-12"), term("bbbb2222", "Term 2", "2027-03-22", "2027-05-28"), term("cccc3333", "Term 3", "2027-06-28", "2027-09-03")];
  const reply = ok(Object.assign({}, SETTINGS, { settings: Object.assign({}, SETTINGS.settings, { calendar: { terms, holidays: [] } }) }));
  const p = await opened({ "GET admin": ok(TOKEN) }, reply);
  await p.type('input[data-term="name"][data-i="0"]', "Semester 1");
  await p.click('button[data-unterm="1"]'); await p.click('button[data-act="addTerm"]'); await p.click(p.all('button[data-act="save"]')[0]);
  const sent = JSON.parse(JSON.stringify(p.calls.find(c => c.method === "PUT").body));   /* out of the page's own realm */
  assert.deepStrictEqual(sent.calendar.terms.map(x => [x.name, x.id]), [["Semester 1", "aaaa1111"], ["Term 3", "cccc3333"], ["", null]]);
  assert.ok("id" in sent.calendar.terms[2], "the key is there: it says the term is new");
});

t("whether relief teachers can ask to change, and the message for WhatsApp, are saved with the rest", async () => {
  const set = Object.assign({}, SETTINGS, { settings: Object.assign({}, SETTINGS.settings, { ask_change: false, whatsapp: "For {date}, <{name}>" }) });
  const p = await opened({ "GET admin": no(403, "No.") }, ok(set)), box = p.find("[data-ask]");
  assert.ok(!box.checked); assert.strictEqual(p.find("[data-wa]").value, "For {date}, <{name}>");
  box.checked = true; await p.type("[data-ask]", "on"); await p.type("[data-wa]", "New {date}");
  await p.click(p.all('[data-act="save"]')[0]);
  const sent = p.calls.find(c => c.method === "PUT").body; assert.deepStrictEqual([sent.ask_change, sent.whatsapp], [true, "New {date}"]);
  set.settings.ask_change = true; assert.ok((await opened({ "GET admin": no(403, "No.") }, ok(set))).find("[data-ask]").checked, "the saved tick shows");
});

t("Singapore's terms and holidays are filled in beside what is there, and nothing is saved until Save", async () => {
  const cal = { terms: [{ name: "Test Term", start: "2026-11-26", end: "2026-12-30", starts_as: "Odd", open: false, id: "a" }], holidays: [{ name: "Christmas", start: "2026-12-25", end: "2026-12-25" }] };
  const data = more => ok(Object.assign({}, SETTINGS, { today: "2026-12-24", settings: Object.assign({}, SETTINGS.settings, { calendar: cal }) }, more));
  const names = p => p.all('[data-hol="name"]').map(e => e.value), terms = p => p.all('[data-term="name"]').map(e => e.value);
  const p = await opened({}, data()), n = p.calls.length;
  p.click('[data-act="sgHolidays"]');
  assert.strictEqual(names(p).length, 17); assert.strictEqual(names(p)[0], "Christmas"); assert.ok(names(p).includes("Good Friday") && !names(p).includes("Children's Day"));
  assert.deepStrictEqual(terms(p), ["Test Term"], "the holidays button adds holidays only");
  assert.ok(p.text("#sgHolidaysSaid").startsWith("16 holidays of 2027 added."), p.text("#sgHolidaysSaid")); assert.strictEqual(p.calls.length, n, "nothing sent");
  p.click('[data-act="sgHolidays"]'); assert.strictEqual(names(p).length, 17); assert.ok(p.text("#sgHolidaysSaid").includes("already here"));
  p.click('[data-act="sgTerms"]'); assert.deepStrictEqual(terms(p), ["Test Term", "Term 1", "Term 2", "Term 3", "Term 4"]);
  assert.ok(p.text("#sgTermsSaid").includes("Odd or Even") && p.text("#sgTermsSaid").includes("29 Oct 2027"), p.text("#sgTermsSaid"));
  const m = JSON.parse(JSON.stringify(cal)); m.terms[0].end = "2027-01-08"; const o = await opened({}, ok(Object.assign({}, SETTINGS, { today: "2026-12-24", settings: Object.assign({}, SETTINGS.settings, { calendar: m }) })));
  o.click('[data-act="sgTerms"]'); assert.ok(o.text("#sgTermsSaid").startsWith("3 terms of 2027 added. 1 left out: its dates overlap a term here."), o.text("#sgTermsSaid"));
  const q = await opened({}, data({ primary: true, weeks: 1 })); q.click('[data-act="sgHolidays"]'); assert.ok(names(q).includes("Children's Day"));
  q.click('[data-act="sgTerms"]'); assert.ok(!q.text("#sgTermsSaid").includes("Odd or Even"));
  const r = await opened({}, data({ today: "2030-01-01" })); assert.strictEqual(r.$('[data-act="sgHolidays"]'), null, "no dates known: no button"); assert.strictEqual(r.$('[data-act="sgTerms"]'), null);
});

const HEADS = Object.assign({}, SETTINGS, { departments: ["English", "Science"], can_head: [EVE, MAYA], settings: Object.assign({}, SETTINGS.settings, { heads: { Science: [EVE] }, heads_missing: [] }) });
t("the two heads of each department: who is chosen, who can be, and how many departments have none", async () => {
  const p = await opened({ "GET admin": ok(OFF) }, ok(HEADS)), text = p.text("#main");
  assert.ok(text.includes("Who assigns relief in each department") && text.includes("1 department has no heads chosen"), text);
  assert.ok(text.includes("No heads chosen: the relief team and the AI arrange it."), text);
  const first = p.$('select[data-head="Science"][data-i="0"]'), second = p.$('select[data-head="Science"][data-i="1"]');
  const chosen = el => [...el.innerHTML.matchAll(/<option value="([^"]*)" selected/g)].map(m => m[1]);
  assert.deepStrictEqual([chosen(first), chosen(second)], [[EVE], [""]]);
  await p.type('select[data-head="Science"][data-i="1"]', MAYA);
  await p.click(p.all('[data-act="save"]')[0]);
  assert.deepStrictEqual(p.calls.filter(c => c.method === "PUT")[0].body.heads, { Science: [EVE, MAYA] });
});
t("a head who is one no more is named", async () => {
  const p = await opened({ "GET admin": ok(OFF) }, ok(Object.assign({}, HEADS, { settings: Object.assign({}, HEADS.settings, { heads: {}, heads_missing: [SAM] }) })));
  assert.ok(p.text("#main").includes(`${SAM} can no longer assign relief: they have left, are switched off, or are no longer a school leader, HOD or SH.`), p.text("#main"));
  assert.ok(p.text("#main").includes("2 departments have no heads chosen"));
});

t("when the two heads are reminded, and who of them is not on Telegram", async () => {
  const times = Object.assign({}, SETTINGS.settings.times, { head_first: 3, head_second: 1, head_at: "07:30", head_eve: "18:00" });
  const s = Object.assign({}, HEADS, { settings: Object.assign({}, HEADS.settings, { heads: { Science: [EVE, MAYA] }, times }) }), p = await opened({ "GET admin": ok(CONNECTED) }, ok(s));
  assert.strictEqual(p.text("#headsTg"), `Not on Telegram, so not reminded: ${EVE}`);
  await p.type('[data-t="head_first"]', "5"); await p.type('[data-t="head_eve"]', "17:30"); assert.strictEqual(p.text("#headsTg"), `Not on Telegram, so not reminded: ${EVE}`);
  await p.click(p.all('[data-act="save"]')[0]); const sent = p.calls.filter(c => c.method === "PUT")[0].body.times; assert.deepStrictEqual([sent.head_first, sent.head_second, sent.head_at, sent.head_eve], [5, 1, "07:30", "17:30"]);
  await p.type('select[data-head="Science"][data-i="0"]', ""); assert.strictEqual(p.text("#headsTg"), "", "drawn again with who is chosen now");
  const all = await opened({ "GET admin": ok(Object.assign({}, CONNECTED, { not_linked: [RUTH] })) }, ok(s)); assert.strictEqual(all.text("#headsTg"), "");
  const cannot = await opened({ "GET admin": no(403, "No.") }, ok(s)); assert.strictEqual(cannot.text("#headsTg"), "");
});

t("who is left out of relief for some dates: lines, the past ones folded, and which reliefs stay", async () => {
  const people = [{ name: MAYA, depts: ["Maths"] }, { name: SAM, depts: ["Science"] }], set = Object.assign({}, SETTINGS.settings, { left_out: [{ who: SAM, start: "2026-10-01", end: "2026-10-09", note: "" }, { who: MAYA, start: "2026-10-13", end: "2026-10-20", note: "Made up" }] });
  const base = Object.assign({}, SETTINGS, { settings: set, people, today: "2026-10-12", left_out_stays: [] }); let sent = null;
  const p = await opened({ "GET admin": no(403, "No.") }, call => {
    if (call.method === "PUT") { sent = call.body; return ok(Object.assign({}, base, { settings: sent, left_out_stays: [{ who: MAYA, absent: EVE, date: "2026-10-13", lesson: "1A Science", periods: "P6–P7" }] })); }
    return ok(base);
  });
  assert.ok(p.$('[data-out="who"][data-i="1"]').innerHTML.includes(`<option value="${MAYA}" selected`)); assert.strictEqual(p.$('[data-out="note"][data-i="1"]').value, "Made up");
  assert.strictEqual(p.text("#outPast summary"), "Past (1)"); assert.ok(p.$('#outPast [data-out="who"][data-i="0"]'), "kept, and folded away"); assert.ok(!p.text("#main").includes("stays with them"));
  await p.click("button", "+ Leave someone out"); assert.ok(p.$('[data-out="who"][data-i="2"]'));
  await p.type('[data-out="who"][data-i="2"]', SAM); await p.type('[data-out="start"][data-i="2"]', "2026-10-14"); await p.type('[data-out="end"][data-i="2"]', "2026-10-15"); await p.click(p.all("button").find(b => p.text(b) === "Save"));
  assert.deepStrictEqual(sent.left_out[2], { who: SAM, start: "2026-10-14", end: "2026-10-15", note: "" }); assert.strictEqual(sent.left_out.length, 3);
  assert.ok(p.text("#main").includes("Relief approved already stays with them. Change it if they should not take it: Ms Maya Lee · Tue 13 Oct · P6–P7 · 1A Science, for Ms Evelyn Koh"), p.text("#main"));
  await p.click(p.$('[data-unout="1"]')); assert.ok(!p.$('[data-out="who"][data-i="2"]'));
});

run(all);
