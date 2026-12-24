// Publishing is on the School calendar (Relief settings), not on the committee's page: static/app.js has no step 9 left, old links and the
// kept step lead on, and step 8's button sends what is waiting before it leaves. Nothing of "a timetable for some dates" is left either
// (that lives on the Exams and Events page). The version list's line says where a version came from, a published one included.
// Reads static/app.js as text. Run with `node tests/publish_moved.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");

for (const bad of ["data-tp", "data-nl", "/api/timetables", "/api/draft/purpose"]) assert.ok(!src.includes(bad), `static/app.js still holds ${bad}`);

const start = src.indexOf("function vsKeptBy(v)");
assert.ok(start >= 0, "vsKeptBy(v) not found in static/app.js");
const end = src.indexOf("\n}\n", start) + 3;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const vsKeptBy = new Function("esc", src.slice(start, end) + "; return vsKeptBy;")(esc);
assert.strictEqual(vsKeptBy({ kind: "published", name: "Main timetable, published Mon 4 Jan 2027" }), "kept by the app when it was published");
assert.strictEqual(vsKeptBy({ kind: "saved", by: "Ms Test Maker" }), "by Ms Test Maker");
assert.strictEqual(vsKeptBy({ kind: "upload" }), "kept by the app before uploading");

assert.ok(!/"9 Publish"|\["publish"/.test(src), "the step list still has Publish");
assert.ok(src.includes('["edit", "8 Edit and Publish"]') && src.includes("<h1>Step 8 · Edit and Publish</h1>") && !/upload and edit/i.test(src), "step 8's name");
assert.deepStrictEqual(src.split("\n").filter(l => /steps? 9|8 and 9/i.test(l)), [], "step 9 is still spoken of");
assert.ok(/publish: "edit"/.test(src.slice(src.indexOf("function saved()"), src.indexOf("function saved()") + 600)), "a browser that last stood on step 9 opens step 8");
const lift = name => { const i = src.search(new RegExp(`(async )?function ${name}\\(`)); assert.ok(i >= 0, `${name} not found in static/app.js`); return src.slice(i, src.indexOf("\n}\n", i) + 3); };

const landing = new Function(lift("landing") + "; return landing;")();
assert.deepStrictEqual(landing("#warn=a%7C1"), { step: "edit", warn: "a|1" });
assert.deepStrictEqual(landing("#edit"), { step: "edit" });
assert.deepStrictEqual(["#step=1", "#step=2", "#step=4"].map(h => landing(h).step), ["venues", "classes", "teachers"]);
assert.deepStrictEqual(landing("#publish"), { go: "/relief/settings#publish" });
for (const h of ["", "#", "#step=9", "#step=", "#warn=%", "#warn=", "#other"]) assert.strictEqual(landing(h), null, h);

/* step 8's button. w: what the page has: waiting (changes not sent), busy (a send under way), offline; send(w): what a send does */
async function pressed(w, send, leave = true) {
  let now = 0; const said = [], loc = { href: "" }, SYNC = { state: w.state || "saved", busy: !!w.busy, base: {} };
  const btn = { disabled: false }, win = { off: 0, removeEventListener: () => { win.off++; } };
  const env = { S: { practice: !!w.practice }, rlUnload: null, window: win, SYNC, FX: { busy: false }, Sync: { diff: () => Array(w.waiting || 0).fill(1) }, working: () => ({}), rlLeaveOk: () => leave, toast: t => said.push(t), $: () => btn, location: loc, Date: { now: () => now },
    setTimeout: f => { now += 200; if (w.tick) w.tick(SYNC, w, now); setImmediate(f); }, syncNow: () => { w.sends = (w.sends || 0) + 1; send(SYNC, w); } };
  const on = await new Function(...Object.keys(env), `let rlUnloadOn = ${!!w.guard}; ` + lift("sendWaiting") + lift("goPublish") + "; return goPublish().then(() => rlUnloadOn);")(...Object.values(env));
  assert.strictEqual(btn.disabled, false, "the button works again: after a refusal, and on a page the Back button brings back");
  w.guardLeft = on; w.off = win.off;
  return { href: loc.href, said, sends: w.sends || 0 };
}
const NEW = "/relief/settings#publish", LATE = ["Some changes have not reached the server yet. Try again in a moment."];
(async () => {
  assert.deepStrictEqual(await pressed({}, () => {}), { href: NEW, said: [], sends: 0 }, "nothing waits: it goes");
  assert.deepStrictEqual(await pressed({ waiting: 2 }, (S, w) => { w.waiting = 0; }), { href: NEW, said: [], sends: 1 }, "what waits is sent first");
  assert.deepStrictEqual(await pressed({ waiting: 1, busy: true, tick: (S, w, t) => { if (t >= 600) { S.busy = false; w.waiting = 0; } } }, () => {}), { href: NEW, said: [], sends: 0 }, "a send under way is waited for");
  assert.deepStrictEqual(await pressed({ waiting: 1 }, S => { S.state = "offline"; }), { href: "", said: LATE, sends: 1 }, "offline: it stays");
  const stuck = await pressed({ waiting: 1 }, S => { S.busy = true; }); assert.deepStrictEqual([stuck.href, stuck.said], ["", LATE], "no answer in 10 seconds: it stays");
  assert.deepStrictEqual(await pressed({}, () => {}, false), { href: "", said: [], sends: 0 }, "the person chose to stay");
  const g = { guard: true }; await pressed(g, () => {}); assert.deepStrictEqual([g.guardLeft, g.off], [false, 1], "the browser does not ask a second time, and the guard can come back on");
  assert.ok(/addEventListener\("pageshow", e => \{ if \(e\.persisted\) rlGuard\(\); \}\)/.test(src), "a page brought back asks again before room changes are lost");
  assert.deepStrictEqual(await pressed({ waiting: 1, practice: true }, () => {}), { href: NEW, said: [], sends: 0 }, "a practice copy sends nothing, so nothing is waited for");

  /* the links to the School calendar in the page's sentences go the button's way; opened in a new tab they are left alone */
  let went = 0, stopped = 0;
  const toCalendar = new Function("goPublish", lift("toCalendar") + "; return toCalendar;")(() => { went++; });
  const click = (hit, more) => toCalendar(Object.assign({ button: 0, target: { closest: q => (assert.strictEqual(q, 'a[href="/relief/settings#publish"]'), hit) }, preventDefault: () => { stopped++; } }, more));
  assert.strictEqual(click({}), true); assert.deepStrictEqual([went, stopped], [1, 1]);
  for (const [hit, more] of [[null, {}], [{}, { metaKey: true }], [{}, { ctrlKey: true }], [{}, { shiftKey: true }], [{}, { button: 1 }]]) assert.strictEqual(click(hit, more), false);
  assert.deepStrictEqual([went, stopped], [1, 1]);
  assert.ok(/if \(toCalendar\(e\)\) return;/.test(src), "the page's click handler asks it");
  /* publishing on step 8 itself: what waits is sent first, room changes not saved keep it back, and the panel opens over the draft */
  const here = async (rooms, sent, settings) => {
    const did = [], PB = { o: {}, el: { scrollIntoView: () => did.push("seen") }, seen: 0 };
    const env = { $: () => ({}), S: { draft: { a: 1 }, board: { list: { wait: Array(rooms).fill(1) } } }, PB, toast: t => did.push(t), sendWaiting: async () => (did.push("send"), sent), pubFollow: () => did.push("follow"), pubNow: () => "now",
      fetch: async u => (did.push(u), settings), PublishBox: { open: async () => { did.push("open"); } } };
    const f = new Function(...Object.keys(env), lift("pubReady") + lift("pubDates") + lift("pubOpen") + "; return pubOpen();"); await f(...Object.values(env));
    return { did, o: PB.o };
  };
  const cal = { ok: true, json: async () => ({ published: "then", today: "2026-12-24", settings: { calendar: { terms: [1] } } }) };
  assert.deepStrictEqual(await here(0, true, cal), { did: ["send", "/api/relief/settings", "follow", "open", "seen"], o: { published: "then", terms: [1], today: "2026-12-24" } });
  assert.deepStrictEqual((await here(0, true, { ok: false, json: async () => ({ error: "x" }) })).o, { published: "now", terms: null, today: "" }, "no settings yet, or not to be read: the dates are left out");
  assert.deepStrictEqual((await here(0, false, cal)).did, ["send"], "not sent: it does not open");
  assert.deepStrictEqual((await here(2, true, cal)).did, ["Save or drop the room changes in the Rooms list first."]);
  const foot = lift("draftHTML"); assert.ok(foot.includes('id="pubOpen">Publish here</button>') && foot.includes('id="goPublish">Publish on the School calendar</button>'), "both ways at the foot of step 8");
  assert.ok(/<div id="pubHere"><\/div>/.test(src) && lift("render").includes("pubFollow()") && lift("drawDraft").includes("pubFollow()"), "the panel is there after every redraw");
  assert.ok(/publishview\.js"><\/script>\s*<script src="\/static\/publish-box\.js"/.test(fs.readFileSync(path.join(__dirname, "../static/index.html"), "utf8")));
  assert.ok(!/step 9|steps 1 to 9/i.test(fs.readFileSync(path.join(__dirname, "../static/options.html"), "utf8")), "Timetable options speaks of 8 steps");
  console.log("publish moved: passed");
})().catch(e => { console.error(e); process.exit(1); });
