// Plain-assert tests for the Published timetable part of the Relief settings page (static/publish-box.js with static/relief-settings.js):
// run with `node tests/publish_box.test.js`. The page's own HTML and scripts run in a small stand-in for the browser (tests/dom.js).
const assert = require("assert");
const { open, later, run } = require("./dom.js");

const ok = data => ({ status: 200, data }), no = (status, error, more) => ({ status, data: Object.assign({ error }, more) });
const TERM = { id: "t1", name: "Test Term", start: "2026-11-26", end: "2026-12-30", starts_as: "Odd", open: false };
const settings = (more = {}, cal = {}) => Object.assign({ settings: { rules: [], limits: { fat_per_day: 3, other_per_day: null, never: [] }, times: { remind_at: "15:00", report_every: 15, weekly_day: "Fri", weekly_at: "15:00", morning_at: "06:30", send_from: "06:45", cut_off: "13:00", work_eve: "18:00", work_day: "07:00" },
  whatsapp: "", ask_change: false, calendar: Object.assign({ terms: [TERM], holidays: [{ name: "Christmas", start: "2026-12-25", end: "2026-12-25" }] }, cal), fat_role: "", missing: [], saved_at: "", saved_by: "" },
  lists: { management: [], team: [], added: [] }, can_admin: false, people: [], roles: [], weeks: 2, can_save: true, can_codes: true, published: { at: "24 Dec 2026, 10:15", source: "made-up.sqlite" }, today: "2026-12-24" }, more);
const PUBLISHED = { at: "24 Dec 2026, 10:15", ok: true, source: "made-up.sqlite", classes: 1, students: 3, personal: true, files: { books: { classes: "x" } }, typed: 0, choices: 0 };
const STATUS = { role: "committee", codes: { committee: true }, code_problems: [], volume: true, published: PUBLISHED };
const DRAFT = { school: "Test School", timetable: "2027", lessons: 2, classes: 1, teachers: 1, students: 0, config_state: "same", config_id: "c1", setup_version: "v1", warnings: [], critical: 0, fixes: [] };
const BAD = Object.assign({}, DRAFT, { critical: 1, warnings: [{ key: "a|1", crit: "room", kind: "room", group: "g", text: "Room twice", strength: "Must", where: { cls: "1A" } }] });
const PAIR = { old: "Ms A Tan", new: "Ms B Tan", account: true, has: ["an account"] };
const HOLD = "Save your changes on this page first.", ASK = "Publish this timetable? Teachers and students will see it straight away, in place of what they see now. It covers Test Term.";
const DONE = "Published. Teachers and students now see this timetable.", NONE = "Publish the timetable first: relief reads the teachers from it.";

async function opened(more = {}, hash = "") {
  const api = Object.assign({ "GET /api/relief/settings": ok(settings()), "GET /api/status": ok(STATUS), "GET /api/draft": ok(DRAFT), "GET /api/draft/renames": ok({ renames: [] }), "POST /api/draft/publish": ok(Object.assign({ published: true }, DRAFT)) }, more);
  const p = open("relief-settings.html", { hash, server: call => { const a = api[`${call.method} ${call.url}`]; return a === undefined ? no(403, "No.") : typeof a === "function" ? a(call) : a; } });
  p.api = api;
  p.run("draft.js", "renames.js", "publishview.js", "publish-box.js", "sgcalendar.js", "relief-settings.js");
  await p.settle();
  p.box = () => p.text("#publish");
  p.sent = () => p.calls.filter(c => !c.url.includes("telegram")).map(c => `${c.method} ${c.url}`);
  p.press = label => p.click("#publish button", label);
  p.button = label => p.all("#publish button").find(b => p.text(b) === label);
  p.show = () => p.press("Publish the step 8 draft");
  return p;
}
const all = []; const t = (name, f) => all.push([name, f]);

t("the committee sees what is published, what it covers, and the three buttons", async () => {
  const p = await opened();
  assert.strictEqual(p.box(), "Published timetable Published 24 Dec 2026, 10:15, from made-up.sqlite Covers: Test Term, 26 Nov to 30 Dec 2026 No term after 30 Dec 2026. Later dates are not school days until you add one. Publish the step 8 draft Open the timetable Downloads and codes");
  const words = p.text("#main"); assert.ok(words.indexOf("Published timetable") < words.indexOf("Starts as") && words.indexOf("Published timetable") > words.indexOf("School calendar"));
  assert.ok(!p.sent().includes("GET /api/draft"), "the draft is not asked for until the panel opens");
});
t("the relief team sees what is published and nothing to press but Open the timetable", async () => {
  for (const a of [no(401, "Please sign in again."), no(403, "No."), ok({ role: "head", published: PUBLISHED })]) {
    const p = await opened({ "GET /api/status": a });
    assert.ok(p.box().endsWith("until you add one. Open the timetable"), p.box());
    assert.deepStrictEqual(p.all("#publish button").length, 0); assert.strictEqual(p.location.href, "");
    assert.ok(!p.sent().some(x => x.includes("/api/draft"))); assert.ok(p.find("#publish a", "Open the timetable"));
  }
});
t("who may publish cannot be read: said, and the settings are there", async () => {
  const p = await opened({ "GET /api/status": no(500, "x") });
  assert.ok(p.box().includes("Publishing could not be checked just now. Reload the page to try again.")); assert.ok(p.text("#main").includes("Relief rules"));
});
t("publish asks first, then sends the picks", async () => {
  const wait = later(), p = await opened({ "GET /api/draft/renames": ok({ renames: [PAIR] }), "POST /api/draft/publish": wait.answer });
  await p.show();
  assert.ok(p.button("Publish this timetable").disabled);
  await p.change("#rn0same", true);
  assert.ok(!p.button("Publish this timetable").disabled && p.$("#rn0same").checked);
  await p.press("Publish this timetable");
  assert.ok(p.box().includes(ASK));
  await p.press("Not now");
  assert.ok(!p.box().includes(ASK) && !p.sent().includes("POST /api/draft/publish") && p.button("Publish this timetable"));
  await p.press("Publish this timetable"); await p.press("Publish");
  assert.ok(p.box().includes("Publishing: making the PDFs")); assert.ok(p.$("#form").disabled, "nothing can be typed while it runs");
  assert.ok(p.all("#publish button").every(b => b.disabled)); assert.ok(p.all("[data-act=\"save\"]").every(b => b.disabled));
  assert.deepStrictEqual(p.calls.find(c => c.method === "POST").body, { renames: [{ old: "Ms A Tan", new: "Ms B Tan", choice: "same" }] });
  p.api["GET /api/relief/settings"] = ok(settings({ published: { at: "24 Dec 2026, 11:00", source: "new.sqlite" } }));
  wait.give(200, Object.assign({ published: true }, DRAFT)); await p.settle();
  assert.ok(p.box().includes(DONE) && p.box().includes("Published 24 Dec 2026, 11:00, from new.sqlite")); assert.ok(!p.$("#form").disabled);
  assert.strictEqual(p.sent().filter(x => x === "GET /api/relief/settings").length, 2); assert.strictEqual(p.sent().filter(x => x === "POST /api/draft/publish").length, 1);
});
t("a typed holiday holds Publish and is not lost", async () => {
  const p = await opened(); await p.show();
  assert.ok(!p.button("Publish this timetable").disabled);
  await p.type('[data-hol="name"]', "Christmas Day");
  assert.ok(p.button("Publish this timetable").disabled && p.box().includes(HOLD)); assert.strictEqual(p.$('[data-hol="name"]').value, "Christmas Day");
  const saved = settings({}, { holidays: [{ name: "Christmas Day", start: "2026-12-25", end: "2026-12-25" }] });
  p.api["PUT /api/relief/settings"] = ok(saved); p.api["GET /api/relief/settings"] = ok(saved);
  await p.click(p.all('[data-act="save"]')[0]);
  assert.ok(!p.button("Publish this timetable").disabled && !p.box().includes(HOLD)); assert.strictEqual(p.$('[data-hol="name"]').value, "Christmas Day");
});
t("typing while the question is asked takes the question away", async () => {
  const p = await opened(); await p.show(); await p.press("Publish this timetable");
  await p.type('[data-hol="name"]', "X"); assert.ok(!p.box().includes(ASK) && p.button("Publish this timetable").disabled);
});
t("Covers follows the saved terms, not what is being typed", async () => {
  const p = await opened(); await p.type('[data-term="name"]', "Other"); assert.ok(p.box().includes("Covers: Test Term,"));
});
t("a refusal shows the list as it is now", async () => {
  for (const [why, more] of [["1 critical mistake left.", { critical: 1 }], ["1 lesson is not placed.", { unplaced: 1 }], ["This draft is for some dates only.", {}], ["Choose for Ms B Tan first.", { renames: [PAIR] }]]) {
    const p = await opened({ "POST /api/draft/publish": () => { p.api["GET /api/draft"] = ok(BAD); return no(409, why, more); } }); await p.show(); await p.press("Publish this timetable");
    await p.press("Publish");
    assert.ok(p.box().includes("Room twice") && p.box().includes(why)); assert.ok(p.button("Publish this timetable").disabled); assert.ok(!p.box().includes(ASK));
  }
});
t("renames that came meanwhile are asked", async () => {
  const p = await opened({ "POST /api/draft/publish": no(409, "Choose for Ms B Tan first.", { renames: [PAIR] }) }); await p.show(); await p.press("Publish this timetable"); await p.press("Publish");
  assert.ok(p.box().includes("Ms A Tan is now Ms B Tan.") && p.box().includes("Choose for Ms B Tan first.")); assert.ok(p.button("Publish this timetable").disabled);
});
t("the draft was taken away meanwhile: a refusal leaves nothing to press", async () => {
  const p = await opened({ "POST /api/draft/publish": () => { p.api["GET /api/draft"] = ok({ draft: null }); return no(404, "There is no draft to publish."); } });
  await p.show(); await p.press("Publish this timetable"); await p.press("Publish");
  assert.ok(p.box().includes("Nothing to publish yet.") && !p.button("Publish this timetable"));
});
t("a draft changed since it was shown is not published: the new one is shown first", async () => {
  const MORE = Object.assign({}, DRAFT, { lessons: 3 }), SAYS = "The draft or a teacher's name has changed since you opened this. Look through it as it is now, then publish.";
  for (const [url, now] of [["GET /api/draft", ok(MORE)], ["GET /api/draft/renames", ok({ renames: [PAIR] })]]) {
    const p = await opened(); await p.show(); await p.press("Publish this timetable");
    p.api[url] = now; await p.press("Publish");
    assert.ok(!p.sent().includes("POST /api/draft/publish"), url); assert.ok(p.box().includes(SAYS), p.box()); assert.ok(!p.box().includes(ASK) && !p.$("#form").disabled);
    if (now.data.lessons) { assert.ok(p.box().includes("3 lessons")); await p.press("Publish this timetable"); assert.ok(!p.box().includes(SAYS)); await p.press("Publish"); assert.ok(p.box().includes(DONE)); }
  }
});
t("the draft cannot be read just before publishing: nothing is sent", async () => {
  const p = await opened(); await p.show(); await p.press("Publish this timetable"); p.api["GET /api/draft"] = no(500, "Made up."); await p.press("Publish");
  assert.ok(!p.sent().includes("POST /api/draft/publish") && p.box().includes("Made up.") && p.button("Try again") && !p.$("#form").disabled);
});
t("any other refusal, or no answer, is said and can be tried again", async () => {
  for (const [a, says] of [[new Error("x"), "Could not reach the server."], [no(500, "Made up."), "Made up."], [{ status: 502 }, "Could not publish the timetable."]]) {
    const p = await opened({ "POST /api/draft/publish": a }); await p.show(); await p.press("Publish this timetable"); await p.press("Publish");
    assert.ok(p.box().includes(says), p.box()); assert.ok(!p.button("Publish this timetable").disabled && !p.$("#form").disabled);
  }
});
t("the draft cannot be read: said, and Try again", async () => {
  const p = await opened({ "GET /api/draft": no(500, "Made up.") }); await p.show(); assert.ok(p.box().includes("Made up."));
  p.api["GET /api/draft"] = ok(DRAFT); await p.press("Try again"); assert.ok(p.button("Publish this timetable"));
});
t("no draft links to step 8", async () => {
  const p = await opened({ "GET /api/draft": ok({ draft: null }) }); await p.show();
  assert.ok(p.box().includes("Nothing to publish yet. Upload a timetable on step 8.")); assert.strictEqual(p.find("#publish a", "Go to step 8").attrs.href, "/#edit");
});
t("Show on step 8 carries the warning's key, in a new tab while something is not saved", async () => {
  const p = await opened({ "GET /api/draft": ok(BAD) }); await p.show();
  const a = () => p.find("#publish a", "Show on step 8");
  assert.strictEqual(a().attrs.href, "/#warn=a%7C1"); assert.ok(!("target" in a().attrs));
  await p.type('[data-hol="name"]', "X"); assert.strictEqual(a().attrs.target, "_blank");
  p.api["GET /api/draft"] = ok(Object.assign({}, BAD, { warnings: [{ key: "n", crit: "name", kind: "name", group: "g", text: "Name twice", strength: "Must", where: { step: "teachers" } }] }));
  await p.show(); await p.show(); assert.strictEqual(p.find("#publish a", "Go to step 4").attrs.href, "/#step=4");
});
t("downloads and codes, one panel at a time, and it survives a redraw", async () => {
  const p = await opened(); await p.show(); await p.press("Downloads and codes");
  assert.ok(!p.button("Publish this timetable")); assert.ok(p.all("#publish a").some(a => a.attrs.href === "/api/code-slips.pdf"));
  await p.click("button", "+ Add a term"); assert.ok(p.all("#publish a").some(a => a.attrs.href === "/files/excel"));
  await p.press("Downloads and codes"); assert.ok(!p.all("#publish a").some(a => a.attrs.href === "/files/excel"), "pressed again, it shuts");
});
t("nothing published: the committee can publish, then the settings appear", async () => {
  const p = await opened({ "GET /api/relief/settings": no(409, NONE), "GET /api/status": ok(Object.assign({}, STATUS, { published: null })) });
  assert.ok(p.box().startsWith("Published timetable Nothing published yet.") && !p.$("#form") && !p.button("Open the timetable") && !p.box().includes("Covers"));
  await p.show(); await p.press("Publish this timetable"); assert.ok(p.box().includes("in place of what they see now.") && !p.box().includes("It covers"));
  p.api["GET /api/relief/settings"] = ok(settings({}, { terms: [], holidays: [] })); await p.press("Publish");
  assert.ok(p.$("#form") && p.box().includes(DONE) && p.box().includes("No terms yet."));
});
t("nothing published: anyone else sees the server's sentence", async () => {
  const p = await opened({ "GET /api/relief/settings": no(409, NONE), "GET /api/status": no(401, "x") }); assert.ok(p.text("#main").includes(NONE) && !p.$("#publish"));
});
t("#publish in the address is scrolled to once", async () => {
  const p = await opened({}, "#publish"); assert.ok(p.$("#publish").seen); await p.click("button", "+ Add a term"); assert.ok(!p.$("#publish").seen);
  const q = await opened(); assert.ok(!q.$("#publish").seen);
});

/* the same part on step 8 (o.here): only the panel, shut until it is opened, over the draft step 8 holds. before(): what step 8 does first */
async function onStep8(more = {}, o = {}) {
  const p = await opened(more); p.eval("document.querySelector('#main').innerHTML = '<div id=\"publish\"></div>'; PublishBox.mount(document.querySelector('#publish'), globalThis.O = " + JSON.stringify(Object.assign({ here: true, published: { at: "1 Dec 2026, 9:00", source: "" }, terms: [TERM], today: "2026-12-24", dirty: false }, o)) + ")");
  p.eval("O.log = []; O.onBusy = on => O.log.push(on); O.onPublished = async () => { O.log.push('published'); }; O.stepBtn = w => '<button data-pubwarn=\"' + w.key + '\">Show me</button>'; O.ready = true; O.before = async () => O.ready");
  p.open8 = async () => { p.eval("PublishBox.open()"); await p.settle(); }; p.refresh = async () => { p.eval("PublishBox.refresh()"); await p.settle(); };
  p.log = () => JSON.parse(p.eval("JSON.stringify(O.log)"));
  return p;
}
t("step 8: shut until opened, then the panel with the terms, and Close shuts it", async () => {
  const p = await onStep8(); assert.strictEqual(p.box(), ""); assert.ok(p.$("#publish").hidden);
  await p.open8(); assert.ok(!p.$("#publish").hidden);
  assert.ok(p.box().startsWith("Publish Close Test School"), p.box());
  assert.ok(p.box().includes("Published timetable Published 1 Dec 2026, 9:00 Covers: Test Term, 26 Nov to 30 Dec 2026 No term after 30 Dec 2026. Later dates are not school days until you add one. Publish this timetable"), "what is published, just before Publish: " + p.box());
  assert.ok(!p.box().includes("Publishing replaces") && !p.box().includes("Downloads and codes") && !p.button("Publish the step 8 draft"));
  await p.press("Close"); assert.strictEqual(p.box(), "");
});
t("step 8: terms that could not be read are not spoken of", async () => {
  const p = await onStep8({}, { terms: null }); await p.open8();
  assert.ok(!p.box().includes("Covers") && !p.box().includes("No terms")); await p.press("Publish this timetable"); assert.ok(!p.box().includes("It covers"));
});
t("step 8: asks, publishes, tells the page, and says what is not in it", async () => {
  const wait = later(), p = await onStep8({ "POST /api/draft/publish": wait.answer }); await p.open8();
  await p.press("Publish this timetable"); assert.ok(p.box().includes(ASK)); await p.press("Publish");
  assert.ok(p.box().includes("A change made on step 8 meanwhile waits until this is done, and is not in it.")); assert.ok(p.button("Close").disabled);
  wait.give(200, Object.assign({ published: true }, DRAFT)); await p.settle();
  assert.ok(p.box().includes(DONE)); assert.deepStrictEqual(p.log(), [true, "published", false]);
});
t("the stamp of the draft that was shown goes with the publish, and the focus stays through a redraw", async () => {
  const p = await opened({ "GET /api/draft": ok(Object.assign({ stamp: "abc" }, DRAFT)) }); await p.show(); await p.press("Publish this timetable"); await p.press("Publish");
  assert.strictEqual(p.calls.find(c => c.method === "POST").body.stamp, "abc");
  const q = await onStep8(); await q.open8(); await q.press("Publish this timetable"); assert.strictEqual(q.eval("document.activeElement.dataset.pub"), "yes"); await q.refresh(); assert.strictEqual(q.eval("document.activeElement.dataset.pub"), "yes");
});
t("step 8: what could not be sent first stops the publish", async () => {
  const p = await onStep8(); await p.open8(); p.eval("O.ready = false"); await p.press("Publish this timetable"); await p.press("Publish");
  assert.ok(!p.sent().includes("POST /api/draft/publish")); assert.ok(!p.button("Publish this timetable").disabled); assert.deepStrictEqual(p.log(), [true, false]);
});
t("step 8: a critical mistake keeps Publish off and its button is the page's own", async () => {
  const p = await onStep8({ "GET /api/draft": ok(BAD) }); await p.open8();
  assert.ok(p.button("Publish this timetable").disabled); assert.strictEqual(p.find("#publish button", "Show me").attrs["data-pubwarn"], "a|1");
});
t("step 8: the open panel follows the board, and a question about another draft is taken back", async () => {
  const p = await onStep8(); await p.refresh(); assert.strictEqual(p.box(), "", "shut, nothing is read");
  await p.open8(); await p.press("Publish this timetable"); await p.refresh(); assert.ok(p.box().includes(ASK), "the same draft: the question stays");
  p.api["GET /api/draft"] = ok(BAD); await p.refresh();
  assert.ok(!p.box().includes(ASK) && p.box().includes("Room twice") && p.button("Publish this timetable").disabled);
  p.api["GET /api/draft"] = ok(DRAFT); await p.refresh(); await p.press("Publish this timetable"); await p.press("Publish"); assert.ok(p.box().includes(DONE));
  await p.refresh(); assert.ok(p.box().includes(DONE) && p.box().includes("The draft has changed since then."), "a change after the publish: what was said stays");
  await p.open8(); assert.ok(!p.box().includes(DONE) && !p.box().includes("since then"));
});
run(all);
