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
  // a row saved with no wet-weather room (rain [], rainable: it had one in the uploaded timetable) still has one Wet weather list, in the Rooms list and on the
  // Lesson tab, and choosing a room there sends [room]; a row that never had one has none
  const Board = require("../static/board.js");
  const draw = () => {   // the Rooms list's cell drawing and its change handler's wet-weather line, run as written; posted: the fixes the Lesson tab sent
    const st = { wait: null, posted: [], asked: [] }, RL = { les: new Map(), groups: [{ kind: "classroom", rooms: ["R1", "R2", "R3"] }], src: { room_parts: {} } };
    const S = { spec: { classes: [{ class: "2A", home_room: "R1" }] }, board: { data: { room_parts: {} } } };
    const line = src.split("\n").find(x => x.startsWith("  if (ds.rlrain !== undefined) { const x = RL.les.get(ds.rlrain);")); assert.ok(line, "the Rooms list's wet-weather change line not found");
    const fns = [one("esc"), one("rlK"), one("rlWaitMap"), one("rlWhen"), one("rlBtnsHTML"), one("rlRainable"), one("bdSaidOf"), block("function rlRoomOpts"), block("function rlRainOpts"), block("function rlCls"), block("function rlHome"),
      block("function rlRainWho"), block("function rlOutHTML"), block("function rlRainHTML"), block("function rlCellHTML"), block("function bdLessonRainHTML"), block("function bdLessonRain"),
      `function rlChange(ds, el, L) {\n${line}\n}`].join("\n");
    const f = new Function("S", "RL", "Rooms", "Board", "FX", "bdCard", "rlDay", "rlWaitSet", "bdYesNo", "bdLessonPost", "BDWHY",
      fns + "; return { rlCellHTML, rlRainOpts, rlChange, bdLessonRainHTML, bdLessonRain };")(
      S, RL, Rooms, Board, { busy: false }, id => ({ id, classes: ["2A"] }), () => "Mon", w => { st.wait = w; }, q => st.asked.push(q), (c, fix) => st.posted.push(fix), { useAnyway: "Use it anyway?" });
    return Object.assign(f, { st, RL });
  };
  const PE = (rainable, rain) => ({ id: 1, group: "Entire Class", d: 0, p: 1, n: 1, room: "R5", placed: true, rain: rain || [], rainable }), TG = { name: "2A PE", classes: ["2A"] };
  await t("Rooms list: a row saved with no wet-weather room has one Wet weather list, No wet-weather room chosen; a row that never had one has none", () => {
    const d = draw(), h = d.rlCellHTML(PE(true), TG, list([]));
    assert.strictEqual(h.split("data-rlrain=").length - 1, 1, h);
    assert.ok(h.includes(`<select data-rlrain="1|Entire Class" data-rlat="0" data-rlfill aria-label="Wet-weather room for 2A PE, Mon 1"><option value="">No wet-weather room</option></select>`), h);
    assert.ok(!d.rlCellHTML(PE(false), TG, list([])).includes("data-rlrain"));
    assert.ok(d.rlRainOpts(PE(true), 0, [], true).includes(`<optgroup label="Home room"><option value="R1">R1</option></optgroup>`));   // pressed: the whole list, the class's home room first
  });
  await t("Rooms list: choosing a room for that row waits as [room] and is sent so", () => {
    const d = draw(), l = PE(true), L = list([]); d.RL.les.set("1|Entire Class", { l, t: TG });
    d.rlChange({ rlrain: "1|Entire Class", rlat: "0" }, { value: "R3" }, L);
    assert.deepStrictEqual(d.st.wait, [{ id: 1, group: "Entire Class", kind: "rain", rain: ["R3"], was: [] }]);
    assert.deepStrictEqual(Rooms.payload(d.st.wait), [{ id: 1, group: "Entire Class", rain: ["R3"] }]);
    const h = d.rlCellHTML(l, TG, list(d.st.wait));   // blue, the old none struck through
    assert.ok(h.includes(`<div class="rlrain wait" data-rlk="1|Entire Class|rain">`) && h.includes(`<s class="rlwas">No wet-weather room</s>`), h);
    d.rlChange({ rlrain: "1|Entire Class", rlat: "0" }, { value: "" }, list(d.st.wait));   // back to none: nothing waits
    assert.deepStrictEqual(d.st.wait, []);
  });
  const J = (rainable, rain) => ({ id: 1, group: "Entire Class", what: "2A PE", rain: rain || [], rainable, rains: [{ room: "R1", free: true, holding: "", said: "" }, { room: "R2", free: false, holding: "2B Art", said: "R2 holds 2B Art then." }, { room: "R3", free: true, holding: "", said: "" }] });
  const opt = (val, text, on) => `<option value="${val}"${on ? " selected" : ""}>${text}</option>`, group = (label, l) => l ? `<optgroup label="${label}">${l}</optgroup>` : "";
  await t("Lesson tab: a row saved with no wet-weather room has one Wet-weather room list, No wet-weather room chosen; choosing a room posts [room]", () => {
    const d = draw(), r = { group: "Entire Class" }, c = { id: 1 }, h = d.bdLessonRainHTML({ id: 1 }, r, J(true), opt, group, "");
    assert.strictEqual(h, `<p class="bdlh">Wet-weather room</p><label class="bdll"><select data-bdlrain="Entire Class" data-i="0" aria-label="Wet-weather room"><option value="none" selected>No wet-weather room</option>`
      + `<optgroup label="Free then"><option value="w:R1">R1</option><option value="w:R3">R3</option></optgroup><optgroup label="In use then"><option value="w:R2">R2 · 2B Art</option></optgroup></select></label>`);
    assert.strictEqual(d.bdLessonRainHTML({ id: 1 }, r, J(false), opt, group, ""), "");   // never had one: no list
    assert.ok(d.bdLessonRainHTML({ id: 1 }, r, J(true, ["R1"]), opt, group, "").includes(`<option value="none">No wet-weather room</option><optgroup label="Free then"><option value="w:R1" selected>R1</option>`));   // one now: as before
    d.bdLessonRain(c, r, J(true), 0, "w:R3");
    assert.deepStrictEqual(d.st.posted, [{ kind: "rain", id: 1, group: "Entire Class", rain: ["R3"] }]);
    d.bdLessonRain(c, r, J(true), 0, "w:R2");   // in use: asked first, then posted
    assert.deepStrictEqual([d.st.asked.length, d.st.asked[0].text, d.st.posted.length], [1, "R2 holds 2B Art then.", 1]);
    d.st.asked[0].run(); assert.deepStrictEqual(d.st.posted[1], { kind: "rain", id: 1, group: "Entire Class", rain: ["R2"] });
  });
  // what the page says of the changes counts the two kinds apart; with room changes only the words are as they always were
  const words = () => {   // rlDroppedSay, rlLeaveOk and rlSave run as written: said, what toast and confirm were given
    const said = [], S = { board: null, draft: { stamp: "s1" } }, RL = { les: new Map(), jt: 0, round: 0 };
    const f = new Function("S", "RL", "Rooms", "FX", "toast", "confirm", "BDWHY", "bdSig", "fxBusy", "rlBarsPaint", "postTry", "fxAfter", "rlMoved", "RLMOVED", "rlGuard", "rlForget", "rlJudged", "rlPaint",
      [one("rlK"), one("rlBase"), one("rlVal"), block("function rlDroppedSay"), block("function rlLeaveOk"), block("async function rlSave")].join("\n") + "; return { rlDroppedSay, rlLeaveOk, rlSave };")(
      S, RL, Rooms, { busy: false }, x => said.push(x), x => { said.push(x); return true; }, { busy: "Busy." }, () => "sig", () => {}, () => {},
      async (url, body) => ({ j: { made: body.changes.map((x, i) => i), refused: [], same: [] } }), async () => {}, () => {}, "The timetable changed. Ask again.", () => {}, () => {}, () => {}, () => {});
    return Object.assign(f, { said, S });
  };
  const R = i => ({ id: i, group: "Entire Class", room: "R2", was: "R1" }), H = i => ({ id: i, group: "Entire Class", kind: "rain", rain: ["R6"], was: ["R5"] });
  const kinds = [["room changes only", [R(1)], [R(1), R(2), R(3)]], ["a wet-weather change only", [H(1)], [H(1), H(2)]], ["both", [R(1), H(2)], [R(1), R(2), R(3), H(4)]]];
  await t("the dropped toast and the leave-step-8 question count room changes and wet-weather room changes apart", () => {
    const want = {
      "room changes only": ["The timetable was replaced: 1 waiting room change was dropped.", "The timetable was replaced: 3 waiting room changes were dropped.",
        "1 room change is not saved. Leave step 8 and drop it?", "3 room changes are not saved. Leave step 8 and drop them?"],
      "a wet-weather change only": ["The timetable was replaced: 1 waiting wet-weather room change was dropped.", "The timetable was replaced: 2 waiting wet-weather room changes were dropped.",
        "1 wet-weather room change is not saved. Leave step 8 and drop it?", "2 wet-weather room changes are not saved. Leave step 8 and drop them?"],
      "both": ["The timetable was replaced: 1 waiting room change and 1 wet-weather room change were dropped.", "The timetable was replaced: 3 waiting room changes and 1 wet-weather room change were dropped.",
        "1 room change and 1 wet-weather room change are not saved. Leave step 8 and drop them?", "3 room changes and 1 wet-weather room change are not saved. Leave step 8 and drop them?"] };
    for (const [what, a, b] of kinds) {
      const w = words(); w.rlDroppedSay({ wait: a }, "replaced"); w.rlDroppedSay({ wait: b }, "replaced");
      w.S.board = { list: { wait: a } }; w.rlLeaveOk(); w.S.board = { list: { wait: b } }; w.rlLeaveOk();
      assert.deepStrictEqual(w.said, want[what], what);
    }
  });
  await t("the Save toast counts them apart too", async () => {
    const want = { "room changes only": ["1 room change saved. Undo takes it back.", "3 room changes saved as one. Undo takes them back."],
      "a wet-weather change only": ["1 wet-weather room change saved. Undo takes it back.", "2 wet-weather room changes saved as one. Undo takes them back."],
      "both": ["1 room change and 1 wet-weather room change saved as one. Undo takes them back.", "3 room changes and 1 wet-weather room change saved as one. Undo takes them back."] };
    for (const [what, a, b] of kinds) {
      const w = words();
      for (const wait of [a, b]) { w.S.board = { data: {}, list: Object.assign(list(wait.slice()), { ticked: new Set() }), sig: "sig", note: "" }; await w.rlSave(); }
      assert.deepStrictEqual(w.said, want[what], what);
    }
  });
  console.log(`${n} cases passed`);
})().catch(e => { console.error(e); process.exit(1); });
