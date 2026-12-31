// Plain-assert tests for Clear test requests on Relief settings (static/relief-clear.js): run with `node tests/relief_clear.test.js`.
const assert = require("assert");
const { open, run } = require("./dom.js");
const EVE = "Ms Evelyn Koh", SAM = "Mr Sam Tan", MAYA = "Ms Maya Lee";
const row = (id, teacher, date, state, told = []) => ({ id, mark: "m" + id, teacher, dates: [date], lessons: 2, by: teacher, at: "2026-10-12T09:00:00+08:00", state, told });
const ROWS = [row("a", EVE, "2026-10-13", "To come", [MAYA]), row("b", SAM, "2026-10-01", "Past"), row("c", SAM, "2026-10-02", "Cancelled")];
const HELD = [{ id: "h", teacher: EVE, dates: ["2026-09-01", "2026-09-02", "2026-09-03"], lessons: 1, by: MAYA, at: "2026-10-10T09:00:00+08:00", until: "2026-11-09", state: "Past", told: [] }];
const ok = data => ({ status: 200, data }), LIST = { rows: ROWS, held: HELD, days: 30 };
async function opened(answer) {
  const p = open("relief-settings.html", { server: call => typeof answer === "function" ? answer(call) : answer });
  p.run("relief-clear.js"); await p.settle();
  p.card = () => p.text("#clearReq"); p.posts = () => p.calls.filter(c => c.method === "POST").map(c => [c.url, c.body]);
  p.tick = async id => { const b = p.$(`[data-cl="tick"][data-id="${id}"]`); b.checked = !b.checked; await p.click(b); };
  return p;
}
const all = []; const t = (name, f) => all.push([name, f]);

t("nothing for whoever may not, and a shared code is told why", async () => {
  const p = await opened({ status: 401, data: { error: "Please sign in again." } }); assert.ok(p.$("#clearReq").hidden); assert.strictEqual(p.card(), "");
  const q = await opened({ status: 403, data: { error: "Sign in with your own name to clear requests." } }); assert.ok(q.card().includes("Sign in with your own name to clear requests.")); assert.ok(!q.$("[data-cl]"));
});
t("nothing is ticked at first, and only what is on screen can be", async () => {
  const p = await opened(ok(LIST)); assert.ok(!p.$('[data-cl="tick"]')); await p.click("button", "Show the requests (3)");
  assert.strictEqual(p.all('[data-cl="tick"]').length, 3); assert.ok(p.all('[data-cl="tick"]').every(b => !b.checked)); assert.ok(p.$('[data-cl="ask"]').disabled);
  await p.click("button", "Tick all 3 shown"); assert.strictEqual(p.text('[data-cl="ask"]'), "Clear the ticked (3)");
  await p.type("#clName", "sam"); assert.strictEqual(p.text('[data-cl="ask"]'), "Clear the ticked (2)"); await p.type("#clName", ""); assert.strictEqual(p.text('[data-cl="ask"]'), "Clear the ticked (2)", "the hidden one is not ticked again");
  const box = p.$("#clFrom"); await p.type("#clFrom", "0002-10-06"); assert.strictEqual(p.$("#clFrom"), box, "a date half typed: its box is not drawn anew");
  await p.type("#clFrom", "2026-10-02"); assert.strictEqual(p.all('[data-cl="tick"]').length, 2); await p.type("#clTo", "2026-10-05"); assert.strictEqual(p.all('[data-cl="tick"]').length, 1);
});
t("CLEAR is typed, what was shown is sent, and what was left is said", async () => {
  const p = await opened(call => call.method === "POST" ? ok({ rows: [ROWS[1]], held: HELD, days: 30, cleared: 1, left: 1 }) : ok(LIST));
  await p.click("button", "Show the requests (3)"); await p.click("button", "Tick all 3 shown"); await p.click("button", "Clear the ticked (3)");
  const q = p.text("#clAsk"); for (const s of ["3 requests will be cleared", "1 is still to come.", `Told of their relief already: ${MAYA}.`, "for 30 days"]) assert.ok(q.includes(s), q);
  assert.ok(p.$('[data-cl="go"]').disabled); await p.type("#clWord", "clear"); assert.ok(p.$('[data-cl="go"]').disabled); await p.type("#clWord", "CLEAR"); assert.ok(!p.$('[data-cl="go"]').disabled);
  await p.click(p.$('[data-cl="go"]')); assert.deepStrictEqual(p.posts(), [["/api/relief/clear", { rows: [{ id: "a", mark: "ma" }, { id: "b", mark: "mb" }, { id: "c", mark: "mc" }], word: "CLEAR" }]]);
  assert.ok(p.card().includes("1 request cleared. 1 request changed since you opened the list, so it was left."), p.card()); assert.ok(!p.$("#clAsk")); assert.ok(p.$('[data-cl="ask"]').disabled);
});
t("put back, and a refusal is said", async () => {
  let no = true;
  const p = await opened(call => call.method !== "POST" ? ok(LIST) : no ? { status: 400, data: { error: "Made up refusal." } } : ok({ rows: ROWS, held: [], days: 30 }));
  assert.ok(p.card().includes(`${EVE}, Tue 1 Sep to Thu 3 Sep (3 days). Cleared by ${MAYA}, Sat 10 Oct; kept until Mon 9 Nov.`), p.card());
  await p.click(p.$('[data-cl="back"]')); assert.strictEqual(p.text("#clMsg"), "Made up refusal."); assert.ok(p.$('[data-cl="back"]'));
  no = false; await p.click(p.$('[data-cl="back"]')); assert.strictEqual(p.text("#clMsg"), "Put back."); assert.ok(!p.$("#clHeld")); assert.deepStrictEqual(p.posts()[1], ["/api/relief/clear/back", { id: "h" }]);
});
t("an absence of EAS staff is in the list too, with no lessons", async () => { const p = await opened(ok({ rows: [Object.assign(row("w", SAM, "2026-10-13", "To come"), { eas: true, lessons: 0 })], held: [], days: 30 })); await p.click("button", "Show the requests (1)"); assert.ok(p.card().includes("none (EAS absence)"), p.card()); });
t("a name is text, never HTML", async () => { const p = await opened(ok({ rows: [row("x", "<b>Made</b>", "2026-10-13", "Past")], held: [], days: 30 })); await p.click("button", "Show the requests (1)"); assert.ok(p.card().includes("<b>Made</b>")); });
run(all);
