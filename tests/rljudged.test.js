// The Rooms list's judging state (static/app.js: rlSaid, rlJudged, rlForget, rlJudgeOne, rlAfterBoard), run as written with the page around it stubbed:
// a reason judged alone (judged.alone, after Put it here anyway was refused) is kept through the whole list's answers only while they still refuse the
// change, and goes with "same", rlForget, a new board, or an answer that no longer refuses it; a cell is repainted when only its words or its way out change.
// The same for a wet-weather change (key id|group|rain). Run with `node tests/rljudged.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path");
const Rooms = require("../static/rooms.js");
const src = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const one = name => { const m = src.match(new RegExp("^const " + name + " = .*$", "m")); assert.ok(m, name + " not found in static/app.js"); return m[0]; };
const block = head => { const at = src.indexOf("\n" + head + "("); assert.ok(at >= 0, head + " not found in static/app.js"); return src.slice(at + 1, src.indexOf("\n}\n", at) + 2); };
const body = [one("rlK"), one("rlBase"), one("rlSaid"), one("rlForget"), block("function rlJudged"), block("async function rlJudgeOne"), block("function rlAfterBoard")].join("\n");
const page = () => {   // a fresh copy of the functions with their own stubs: painted (the keys each rlPaint got), dry (the answer rlDry gives)
  const st = { painted: [], dry: null, soon: 0 }, S = { board: null }, RL = { les: new Map(), all: [], round: 0 };
  const f = new Function("S", "RL", "Rooms", "rlPaint", "rlGuard", "rlTake", "rlJudgeSoon", "rlDry", "rlMoved", body + "; return { rlK, rlBase, rlSaid, rlForget, rlJudged, rlJudgeOne, rlAfterBoard };")(
    S, RL, Rooms, keys => st.painted.push(keys.slice().sort()), () => {}, () => {}, () => { st.soon++; }, async () => st.dry, () => {});
  return Object.assign(f, { st, S, RL });
};
let n = 0; const t = async (name, f) => { try { await f(); } catch (e) { console.error("FAILED: " + name); throw e; } n++; };
const list = wait => ({ wait, ver: 0, prev: null, dropped: 0, judged: { refused: new Map(), said: new Map(), wet: new Map(), alone: new Set() } });
const ROOM = { id: 1, group: "Entire Class", room: "R2", was: "R1" }, RAIN = { id: 1, group: "Entire Class", kind: "rain", rain: ["R6"], was: ["R5"] };
const KR = "1|Entire Class", KW = "1|Entire Class|rain";
const no = (i, why, said, then, wet) => Object.assign({ i, why, said, then }, wet ? { wet } : {});
const WET = { id: 2, group: "Entire Class", rain: ["R2"], at: 0, free: ["R7"] };

(async () => {
  await t("rlK: a lesson row's key; a wet-weather change's has |rain; rlBase gives the row's", () => {
    const p = page();
    assert.deepStrictEqual([p.rlK(ROOM), p.rlK(RAIN), p.rlK({ id: 1, group: "Entire Class", room: "R1" })], [KR, KW, KR]);
    assert.deepStrictEqual([p.rlBase(KW), p.rlBase(KR)], [KR, KR]);
  });
  await t("rlSaid: said then then, else the reason", () => {
    const p = page();
    assert.strictEqual(p.rlSaid({ why: "R2 is in use then.", said: "R2 has 2A Maths then.", then: "If it goes here anyway, both are in R2." }), "R2 has 2A Maths then. If it goes here anyway, both are in R2.");
    assert.strictEqual(p.rlSaid({ why: "R2 is in use then.", said: "R2 has 2A Maths then.", then: "" }), "R2 has 2A Maths then.");
    assert.strictEqual(p.rlSaid({ why: "R2 is in use then." }), "R2 is in use then.");
  });
  for (const [w, k, what] of [[ROOM, KR, "a room change"], [RAIN, KW, "a wet-weather change"]]) {
    const alone = async (p, L) => {   // the change judged alone after Put it here anyway was refused: its reason kept apart
      p.S.board = { list: L }; p.st.dry = { j: { refused: [no(0, "ALONE", "said alone", "then alone", WET)], same: [] } };
      await p.rlJudgeOne(p.S.board, w);
      assert.deepStrictEqual([L.judged.refused.get(k), L.judged.said.get(k), L.judged.wet.get(k), L.judged.alone.has(k)], ["ALONE", "said alone then alone", WET, true]);
    };
    await t(`${what}: the reason judged alone is kept through a whole-list answer with another reason`, async () => {
      const p = page(), L = list([w]); await alone(p, L); p.st.painted = [];
      p.rlJudged(L, [w], { refused: [no(0, "LIST", "said list", "")], same: [] });
      assert.deepStrictEqual([L.judged.refused.get(k), L.judged.said.get(k), L.judged.wet.get(k), L.judged.alone.has(k)], ["ALONE", "said alone then alone", WET, true]);
      assert.deepStrictEqual(p.st.painted, [[]]);   // nothing changed on the page
    });
    await t(`${what}: the reason judged alone goes when the list no longer refuses it`, async () => {
      const p = page(), L = list([w]); await alone(p, L); p.st.painted = [];
      p.rlJudged(L, [w], { refused: [], same: [] });
      assert.deepStrictEqual([L.judged.refused.has(k), L.judged.said.has(k), L.judged.wet.has(k), L.judged.alone.has(k)], [false, false, false, false]);
      assert.deepStrictEqual(p.st.painted, [[k]]);   // blue again
      p.rlJudged(L, [w], { refused: [no(0, "LIST", "said list", "")], same: [] });   // refused again later: the list's reason now
      assert.deepStrictEqual([L.judged.refused.get(k), L.judged.said.get(k), L.judged.alone.has(k)], ["LIST", "said list", false]);
    });
    await t(`${what}: the reason judged alone goes with "same"`, async () => {
      const p = page(), L = list([w]); await alone(p, L); p.st.painted = [];
      p.rlJudged(L, [w], { refused: [], same: [0] });
      assert.deepStrictEqual([L.wait, L.judged.refused.has(k), L.judged.wet.has(k), L.judged.alone.has(k), L.ver], [[], false, false, false, 1]);
      assert.deepStrictEqual(p.st.painted, [[k]]);
    });
    await t(`${what}: the reason judged alone goes with rlForget`, async () => {
      const p = page(), L = list([w]); await alone(p, L);
      p.rlForget(L, k);
      assert.deepStrictEqual([L.judged.refused.has(k), L.judged.said.has(k), L.judged.wet.has(k), L.judged.alone.has(k)], [false, false, false, false]);
    });
    await t(`${what}: the reason judged alone goes when a new board comes`, async () => {
      const p = page(), L = list([w]); await alone(p, L);
      const les = { id: 1, group: "Entire Class", room: "R1", rain: ["R5"], placed: true };
      p.RL.all = [{ key: "C:2A:PE", lessons: [les] }]; p.RL.les = new Map([[KR, { l: les, t: p.RL.all[0] }]]);
      p.rlAfterBoard({ list: L, data: {} });
      assert.deepStrictEqual([L.wait, L.judged.alone.size, L.judged.refused.get(k), p.st.soon], [[w], 0, "ALONE", 2]);   // kept waiting, judged again by the whole list
      p.rlJudged(L, [w], { refused: [no(0, "LIST", "said list", "")], same: [] });
      assert.deepStrictEqual([L.judged.refused.get(k), L.judged.said.get(k), L.judged.wet.has(k)], ["LIST", "said list", false]);
    });
    await t(`${what}: a repaint when only the words change, or only the way out`, () => {
      const p = page(), L = list([w]);
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2A Maths then.", "")], same: [] });
      assert.deepStrictEqual(p.st.painted.pop(), [k]);
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2A Maths then.", "")], same: [] });
      assert.deepStrictEqual(p.st.painted.pop(), []);   // the same answer: nothing
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2B Art then.", "")], same: [] });
      assert.deepStrictEqual([p.st.painted.pop(), L.judged.said.get(k)], [[k], "R2 has 2B Art then."]);
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2B Art then.", "", WET)], same: [] });
      assert.deepStrictEqual([p.st.painted.pop(), L.judged.wet.get(k)], [[k], WET]);
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2B Art then.", "", Object.assign({}, WET, { free: [] }))], same: [] });
      assert.deepStrictEqual([p.st.painted.pop(), L.judged.wet.get(k).free], [[k], []]);
      p.rlJudged(L, [w], { refused: [no(0, "R2 is in use then.", "R2 has 2B Art then.", "")], same: [] });
      assert.deepStrictEqual([p.st.painted.pop(), L.judged.wet.has(k)], [[k], false]);
    });
  }
  await t("a row's room change and wet-weather change are judged apart", () => {
    const p = page(), L = list([ROOM, RAIN]);
    p.rlJudged(L, [ROOM, RAIN], { refused: [no(1, "R6 is in use then.", "R6 has 2B Art then.", "If it goes here anyway, on a wet day both are in R6.")], same: [] });
    assert.deepStrictEqual([L.judged.refused.has(KR), L.judged.refused.get(KW), L.judged.said.get(KW)], [false, "R6 is in use then.", "R6 has 2B Art then. If it goes here anyway, on a wet day both are in R6."]);
    assert.deepStrictEqual(p.st.painted.pop(), [KW]);
    p.rlJudged(L, [ROOM, RAIN], { refused: [], same: [0] });   // the room change is the row's own: it leaves, the wet-weather one stays
    assert.deepStrictEqual([L.wait, L.judged.refused.size], [[RAIN], 0]);
    assert.deepStrictEqual(p.st.painted.pop(), [KR, KW]);
  });
  // every reset of the judging state builds what rlNew builds (rlJudgedNew), so rlForget works at once after it: a new upload's reset in bdLoad, the empty list's in rlJudge
  const fn1 = head => { const m = src.match(new RegExp("^" + head + "\\(.*$", "m")); assert.ok(m, head + " not found in static/app.js"); return m[0]; };   // a function written on one line
  const fresh = () => new Function(fn1("function rlJudgedNew") + "\n" + fn1("function rlNew") + "\nreturn { rlJudgedNew, rlNew };")();
  const shape = j => Object.keys(j).sort().map(k => [k, j[k] instanceof Map ? "Map" : j[k] instanceof Set ? "Set" : typeof j[k], j[k].size]);
  const stale = () => ({ refused: new Map([[KR, "R2 is in use then."]]), said: new Map([[KR, "R2 has 2A Maths then."]]), alone: new Set([KR]) });   // a judged without wet, as an older reset left it
  await t("rlNew's judging state: refused, said, wet and alone, all empty", () => {
    const f = fresh();
    assert.deepStrictEqual(shape(f.rlNew().judged), [["alone", "Set", 0], ["refused", "Map", 0], ["said", "Map", 0], ["wet", "Map", 0]]);
    assert.deepStrictEqual(shape(f.rlJudgedNew()), shape(f.rlNew().judged));
    assert.notStrictEqual(f.rlJudgedNew().refused, f.rlJudgedNew().refused);   // a new one each time
  });
  await t("a new upload's reset (bdLoad) builds rlNew's judging state, and rlForget works right after it", () => {
    const at = src.indexOf("\nasync function bdLoad("), end = src.indexOf("\n}\n", at), line = src.slice(at, end).split("\n").find(x => /^\s*if \(other\) \{/.test(x));
    assert.ok(line, "the reset for another upload not found in bdLoad");
    const f = fresh(), p = page(), L = Object.assign(list([ROOM, RAIN]), { judged: stale(), ver: 3 }), b = { list: L, sel: 1, note: "x", about: {}, place: {} };
    new Function("b", "air", "other", "rlDroppedSay", "rlGuard", "rlJudgedNew", line)(b, false, true, () => {}, () => {}, f.rlJudgedNew);
    assert.deepStrictEqual([L.wait, L.ver], [[], 4]);
    assert.deepStrictEqual(shape(L.judged), shape(f.rlNew().judged));
    p.rlForget(L, KR); p.rlForget(L, KW);   // threw "reading 'delete'" when the reset left wet out
    p.rlJudged(L, [], { refused: [], same: [] });
  });
  await t("the empty list's reset (rlJudge) builds rlNew's judging state", async () => {
    const f = fresh(), L = Object.assign(list([]), { judged: stale() }), painted = [];
    const judge = new Function("S", "RL", "rlPaint", "rlJudgedNew", block("async function rlJudge") + "\nreturn rlJudge;")({ board: { data: {}, list: L } }, { jt: 0 }, k => painted.push(k), f.rlJudgedNew);
    await judge();
    assert.deepStrictEqual(shape(L.judged), shape(f.rlNew().judged));
    assert.deepStrictEqual(painted, [[KR]]);   // the cell that was red is painted again
  });
  await t("no judging state is built by hand outside rlJudgedNew", () => {
    const body = fn1("function rlJudgedNew"), rest = src.replace(body, "");
    assert.deepStrictEqual(rest.match(/judged(\s*=|:)\s*\{/g), null);
    assert.deepStrictEqual(rest.match(/judged\.(refused|said|wet)\s*=\s*new /g), null);   // (rlAfterBoard empties judged.alone alone, on purpose)
  });
  console.log(`${n} cases passed`);
})().catch(e => { console.error(e); process.exit(1); });
