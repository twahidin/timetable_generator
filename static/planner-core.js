/* The special timetable planner's own sums, with nothing of the page in them: Node tests them (tests/planner_page.test.js).
   A block: {key, id, p, n, name, kind, own, places, cps, teachers, classes, group}, as specials/blocks.py; key is the page's own.
   ctx: {parents, homes, parts, times, levels: [[level, [classes]]]}; a day: {blocks, place: {class: [periods]}, codes: {class: letters}, people, empty}. */
(function (root) {
  "use strict";
  const Free = typeof module !== "undefined" && module.exports ? require("./specials-free.js") : root.SpecialsFree;
  const LOOSE = ["home", "free"], ENTIRE = "Entire Class";
  const meet = Free.meet, act = b => !b.kind;
  const clone = x => JSON.parse(JSON.stringify(x));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const and = xs => xs.length < 2 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1];
  const some = (xs, word) => xs.length > 3 ? `${xs.length} ${word}` : and(xs);
  const start = (times, p) => (times[Math.min(p, times.length - 1)] || ["", ""])[0], end = (times, p, n) => (times[Math.min(p + n, times.length) - 1] || ["", ""])[1];

  /* the columns: a level, or each class of a level that is split */
  function units(levels, open) { return levels.flatMap(([l, cs]) => open[l] ? cs.map(c => ({ level: l, name: c, classes: [c] })) : [{ level: l, name: l, classes: cs }]); }

  /* how blocks share one column: those that overlap in time, one after the other, stand side by side. {key: {lane, of}} */
  function lanes(blocks, col) {
    const out = {}, mine = blocks.filter(b => col.classes.some(c => b.classes.includes(c))).sort((a, b) => a.p - b.p || a.key - b.key);
    let group = [], ends = [], last = -1;
    const close = () => { group.forEach(b => { out[b.key].of = ends.length; }); group = []; ends = []; };
    for (const b of mine) {
      if (b.p >= last) close();
      let k = ends.findIndex(e => e <= b.p); if (k < 0) k = ends.length;
      ends[k] = b.p + b.n; last = group.length ? Math.max(last, b.p + b.n) : b.p + b.n; group.push(b); out[b.key] = { lane: k, of: 1 };
    }
    close(); return out;
  }

  /* the pieces a block is drawn in, column by column; whole columns side by side that it has to itself are one */
  function pieces(b, cols, by) {
    const out = [];
    cols.forEach((x, i) => {
      const n = x.classes.filter(c => b.classes.includes(c)).length; if (!n) return;
      const at = by[i][b.key], full = n === x.classes.length, last = out[out.length - 1];
      if (full && at.of === 1 && last && last.full && last.of === 1 && last.b === i - 1) last.b = i; else out.push({ a: i, b: i, full, lane: at.lane, of: at.of });
    });
    return out;
  }

  /* may it be there: every period of it is one each of its classes can have; for going home, and "nothing then", at least one for each */
  function fits(b, place) {
    const span = Array.from({ length: b.n }, (_, i) => b.p + i);
    return b.n > 0 && b.classes.length > 0 && b.classes.every(c => { const ok = q => (place[c] || []).includes(q); return LOOSE.includes(b.kind) ? ok(b.p) || (b.kind === "free" && span.some(ok)) : span.every(ok); });
  }

  /* b at period p, or the nearest place it fits up to `reach` away (towards first); null when there is none */
  function moveTo(b, p, place, np, reach) {
    for (let d = 0; d <= (reach || 0); d++) for (const q of d ? [p - d, p + d] : [p]) {
      const at = Object.assign({}, b, { p: q, n: b.kind === "home" ? np - q : b.n });
      if (q >= 0 && q + at.n <= np && fits(at, place)) return at;
    }
    return null;
  }

  /* the longest it can be, up to n */
  function stretch(b, n, place, np) {
    let best = b.n;
    for (let k = 1; k <= Math.min(n, np - b.p); k++) if (fits(Object.assign({}, b, { n: k }), place)) best = k; else break;
    return Math.min(best, Math.max(n, 1));
  }

  function singles(places, parts) { return [...new Set(places.flatMap(p => parts[p] && parts[p].length ? parts[p] : [p]))]; }
  const roomsOf = (b, ctx) => b.own ? singles(b.classes.map(c => ctx.homes[c]).filter(Boolean), ctx.parts) : singles(b.places, ctx.parts);

  function why(name, day, i, ctx) {
    const me = (day.people || {})[name];
    return me ? Free.whyNot(me, name, day.blocks, i, ctx.parents, day.empty) : "";
  }
  const cpsOf = (b, ctx) => [...new Set(b.classes.flatMap(c => ctx.parents[c] || []))];
  /* who is there: its classes' Class Parents who are free (when it has them), and those named */
  function withThem(day, i, ctx) {
    const b = day.blocks[i];
    return [...new Set((b.cps ? cpsOf(b, ctx).filter(t => !why(t, day, i, ctx)) : []).concat(b.teachers))];
  }

  /* one day's clashes ({text, key}: red, they stop Send) and what is worth a look (it can still be sent); bad: the keys to draw red */
  function problems(day, ctx, label) {
    const out = [], notes = [], bad = new Set(), bs = day.blocks, at = b => `${label}, ${start(ctx.times, b.p)}`;
    bs.forEach((a, i) => bs.slice(i + 1).forEach(b => {
      if (!meet(a, b)) return;
      const when = `${label}, ${start(ctx.times, Math.max(a.p, b.p))}`, both = a.classes.filter(c => b.classes.includes(c));
      const rooms = act(a) && act(b) ? roomsOf(a, ctx).filter(r => roomsOf(b, ctx).includes(r)) : [];
      if (both.length) out.push({ text: `${some(both, "classes")} ${both.length > 1 ? "have" : "has"} two things at once: ${a.name} and ${b.name} (${when})`, key: b.key });
      if (rooms.length) out.push({ text: `${some(rooms, "rooms")} ${rooms.length > 1 ? "are" : "is"} used twice: ${a.name} and ${b.name} (${when})`, key: b.key });
      if (both.length || rooms.length) bad.add(a.key).add(b.key);
    }));
    bs.forEach((b, i) => {
      if (!act(b)) return;
      for (const t of b.teachers) {
        const w = why(t, day, i, ctx); if (!w) continue;
        if (w.startsWith("at ")) { out.push({ text: `${t} is ${w} then too: ${b.name} (${at(b)})`, key: b.key }); bad.add(b.key); }
        else if (w === "not available") notes.push({ text: `${t} is not available then: ${b.name} (${at(b)})`, key: b.key });
        else notes.push({ text: `${t} is ${w} then: pick someone else, or that lesson needs relief: ${b.name} (${at(b)})`, key: b.key });
      }
      if (b.own) {
        const got = day.people ? withThem(day, i, ctx) : [], named = b.teachers.filter(t => !cpsOf(b, ctx).includes(t)).length;
        const none = b.classes.filter(c => !(ctx.parents[c] || []).some(t => got.includes(t)));
        if (day.people && none.length > named) notes.push({ text: `${some(none, "classes")} ${none.length > 1 ? "have" : "has"} no teacher: ${b.name} (${at(b)})`, key: b.key });
        const homeless = b.classes.filter(c => !ctx.homes[c]);
        if (homeless.length) notes.push({ text: `${some(homeless, "classes")} ${homeless.length > 1 ? "have" : "has"} no home room: ${b.name} (${at(b)})`, key: b.key });
      }
    });
    const none = [...new Set(bs.flatMap(b => b.classes))].filter(c => {
      const mine = bs.filter(b => b.classes.includes(c)), usual = [...(day.codes[c] || "")].map((ch, q) => "RU".includes(ch) ? q : -1).filter(q => q >= 0);
      return usual.length && !mine.some(b => b.kind === "break") && usual.every(q => mine.some(b => b.p <= q && q < b.p + b.n));
    });
    if (none.length) notes.push({ text: `${some(none, "classes")} ${none.length > 1 ? "have" : "has"} no recess or lunch (${label})`, key: null });
    return { out, notes, bad };
  }

  /* what a day holds once a sheet's activities for these classes go in: the other classes keep theirs */
  function compose(old, sheet, classes) {
    const left = old.map(b => Object.assign(clone(b), { classes: b.classes.filter(c => !classes.includes(c)) })).filter(b => b.classes.length);
    return left.concat(sheet);
  }

  /* the block as the server takes it */
  function sent(b) { const { id, p, n, name, kind, own, places, cps, teachers, classes, group } = b; return { id: id == null ? null : id, p, n, name, kind, own, places, cps, teachers, classes, group: group || ENTIRE }; }

  /* do the normal lessons of all these classes start again at p, after an activity? (a usual recess or lunch between the two does not count) */
  function resumes(D, classes, p) {
    return classes.length > 0 && classes.every(c => {
      const free = q => !D.blocks.some(b => b.classes.includes(c) && b.p <= q && q < b.p + b.n), brk = q => "RU".includes((D.codes[c] || "")[q] || "-");
      if (!free(p) || brk(p) || !(D.place[c] || []).includes(p) || ((D.empty || {})[c] || []).includes(p)) return false;
      let q = p - 1; while (q >= 0 && free(q) && brk(q)) q--;
      return q >= 0 && !free(q);
    });
  }
  function kindOf(b) { return b.kind || (b.own ? "own" : b.places.length ? "place" : "other"); }

  const api = { ENTIRE, meet, act, clone, esc, and, some, start, end, units, lanes, pieces, fits, moveTo, stretch, singles, roomsOf, why, cpsOf, withThem, problems, compose, sent, resumes, kindOf, freeList: Free.freeList };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.PlannerCore = api;
})(typeof window !== "undefined" ? window : this);
