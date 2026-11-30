/* The Rooms list's sums: teaching groups with their lessons and rooms, the filters, the classes view and the waiting changes (rooms, and wet-weather rooms).
   Plain functions over the board payload, no page access, so they run under Node (tests/rooms.test.js). None changes its input. */
var Rooms = (function () {
  "use strict";
  var B = typeof Board !== "undefined" ? Board : require("./board.js");

  var NONE = "No department";

  function own(room) { return !room || room === "TBC" ? "" : room; }

  function byWhen(a, b) {
    if (a.placed !== b.placed) return a.placed ? -1 : 1;
    return (a.d - b.d) || (a.p - b.p) || (a.id - b.id);
  }

  /* every teaching group of the draft, with its lessons: [{key, name, subject, short, dept, classes, teachers, tshorts, lessons}]; a lesson's rain: its row's wet-weather rooms (a copy, TBC kept);
     rainable: it may be given wet-weather rooms (it has some, or the board says its row had some in the uploaded timetable) */
  function tgs(board) {
    var by = {}, keys = [], subj = (board && board.subjects) || {};
    function add(card, placed) {
      (card.rows || []).forEach(function (r) {
        var k = r.key, tg = by[k];
        if (!tg) {
          var s = subj[r.subject];
          tg = by[k] = { key: k, name: B.tgName(board, k), subject: r.subject, short: s ? s[0] : r.subject, dept: (s && s[2]) || "", classes: [], teachers: [], tshorts: [], lessons: [] };
          keys.push(k);
        }
        (card.classes || []).forEach(function (c) { if (tg.classes.indexOf(c) < 0) tg.classes.push(c); });
        (r.teachers || []).forEach(function (x, i) {
          if (tg.teachers.indexOf(x) < 0) { tg.teachers.push(x); tg.tshorts.push((r.tshorts || [])[i] || x); }
        });
        var rain = (r.rain || []).filter(function (h) { return !!h; });
        tg.lessons.push({ id: card.id, group: r.group, d: placed ? card.d : null, p: placed ? card.p : null, n: card.n, room: own(r.room), placed: placed, rain: rain, rainable: !!r.rainable || rain.length > 0 });
      });
    }
    ((board && board.cards) || []).forEach(function (c) { add(c, true); });
    ((board && board.unplaced) || []).forEach(function (c) { add(c, false); });
    var out = keys.map(function (k) { return by[k]; });
    out.forEach(function (tg) { tg.lessons.sort(byWhen); });
    out.sort(B.tgOrder(board));
    return out;
  }

  /* the departments of the subjects in first-appearance order, "No department" last when a subject has none */
  function depts(board) { return B.depts(board); }

  function roomGroups(board) {
    return ((board && board.rooms) || []).filter(function (g) { return g.kind !== "Not in the setup"; });
  }

  /* the classes a Level and Class choice means: the class alone, else the level's classes in order, else none (any class) */
  function classesOf(levels, level, cls) {
    if (cls) return [cls];
    if (!level) return [];
    for (var i = 0; i < (levels || []).length; i++) if (levels[i].level === level) return (levels[i].classes || []).slice();
    return [];
  }

  /* the groups that pass the filters, each with the lessons that pass: [{tg, lessons}] */
  function filter(list, f) {
    f = f || {};
    var find = String(f.find || "").toLowerCase(), day = f.day === "" || f.day === null || f.day === undefined ? null : Number(f.day);
    var venue = f.venue || "", parts = f.parts || {};
    var out = [];
    list.forEach(function (tg) {
      if (f.dept && (tg.dept || NONE) !== f.dept) return;
      if (f.teacher && tg.teachers.indexOf(f.teacher) < 0) return;
      if (f.classes && f.classes.length && !tg.classes.some(function (c) { return f.classes.indexOf(c) >= 0; })) return;
      if (find && ![tg.name, tg.subject].concat(tg.classes).some(function (s) { return String(s).toLowerCase().indexOf(find) >= 0; })) return;
      var lessons = tg.lessons.filter(function (l) {
        if (day !== null && !(l.placed && l.d === day)) return false;
        if (venue && !(l.room === venue || (parts[l.room] || []).indexOf(venue) >= 0)) return false;
        return !(f.noroom && l.room);
      });
      if (lessons.length) out.push({ tg: tg, lessons: lessons });
    });
    return out;
  }

  /* the placed lessons the venue is the wet-weather room of: one of a lesson's rain rooms (not TBC) shares a single room with the venue (a combined venue's single
     rooms are parts[it]; any other room is its own), on f.day when set, in day and period order (the list's order within) -> [{tg, lesson}]. Only the venue and
     the day count: the department, teacher, class, Find and No room filters do not hide them. f = {venue, parts, day} */
  function wet(list, f) {
    f = f || {};
    var venue = f.venue || "", parts = f.parts || {}, day = f.day === "" || f.day === null || f.day === undefined ? null : Number(f.day);
    if (!venue) return [];
    var single = function (x) { return parts[x] || [x]; }, mine = single(venue), out = [];
    (list || []).forEach(function (tg) {
      tg.lessons.forEach(function (l) {
        if (!l.placed || (day !== null && l.d !== day)) return;
        if ((l.rain || []).some(function (h) { return !!own(h) && single(h).some(function (s) { return mine.indexOf(s) >= 0; }); })) out.push({ tg: tg, lesson: l });
      });
    });
    return out.sort(function (a, b) { return (a.lesson.d - b.lesson.d) || (a.lesson.p - b.lesson.p); });
  }

  /* the shown groups under each of their classes (only: just these classes; empty or absent: all): [{cls, rows}] in level order, then the classes no level lists */
  function byClass(shown, levels, only) {
    var order = [], by = {};
    (levels || []).forEach(function (lv) { (lv.classes || []).forEach(function (c) { if (order.indexOf(c) < 0) order.push(c); }); });
    var extra = [];
    shown.forEach(function (s) {
      s.tg.classes.forEach(function (c) {
        if (!by[c]) { by[c] = []; if (order.indexOf(c) < 0 && extra.indexOf(c) < 0) extra.push(c); }
        by[c].push(s);
      });
    });
    return order.concat(extra.sort()).filter(function (c) { return by[c] && (!only || !only.length || only.indexOf(c) >= 0); }).map(function (c) { return { cls: c, rows: by[c] }; });
  }

  function count(shown) {
    var n = 0;
    shown.forEach(function (s) { n += s.lessons.length; });
    return { tgs: shown.length, lessons: n };
  }

  var isRain = function (w) { return w.kind === "rain"; };
  var sameRow = function (w, l) { return w.id === l.id && w.group === l.group; };

  /* the waiting changes with this lesson set to room (replacing its earlier room entry, its wet-weather entry kept; none when it is its own room again) */
  function want(wait, lesson, room) {
    var out = wait.filter(function (w) { return isRain(w) || !sameRow(w, lesson); });
    if (own(room) !== own(lesson.room)) out.push({ id: lesson.id, group: lesson.group, room: room, was: own(lesson.room) });
    return out;
  }

  function setAll(wait, lessons, room) {
    return lessons.reduce(function (w, l) { return want(w, l, room); }, wait.slice());
  }

  function sameList(a, b) { return a.length === b.length && a.every(function (x, i) { return x === b[i]; }); }
  var filled = function (rain) { return rain.filter(function (h) { return !!h; }); };   // the list as sent: an entry set to none ("") left out

  /* the waiting changes with this lesson's row given the wet-weather rooms rain (in its entries' order; "" an entry set to none, kept in its place), replacing
     only its earlier wet-weather entry (its room entry kept); none when the list sent would be the row's own: {id, group, kind: "rain", rain, was} */
  function wantRain(wait, lesson, rain) {
    var out = wait.filter(function (w) { return !isRain(w) || !sameRow(w, lesson); }), was = (lesson.rain || []).slice();
    if (!sameList(filled(rain), was)) out.push({ id: lesson.id, group: lesson.group, kind: "rain", rain: rain.slice(), was: was });
    return out;
  }

  /* the wet-weather rooms a lesson shows now, entry by entry: its waiting entry's ("" an entry set to none), else its own (a copy) */
  function rainOf(wait, lesson) {
    for (var i = 0; i < wait.length; i++) if (isRain(wait[i]) && sameRow(wait[i], lesson)) return wait[i].rain.slice();
    return (lesson.rain || []).slice();
  }

  /* a refusal's way out (wet = {rain, at}: the list of the row in the way the server judged, and its entry in the way): the list it changes, its waiting list when
     that is the list judged (at counts its entries that are not none), else the list judged; and the entry's index in it (-1: no such entry) -> {base, k} */
  function outSlot(wait, lesson, wet) {
    var shown = rainOf(wait, lesson), judged = ((wet && wet.rain) || []).slice(), at = wet ? Number(wet.at) : -1, k = -1;
    if (!sameList(filled(shown), judged)) return { base: judged, k: at >= 0 && at < judged.length ? at : -1 };
    for (var i = 0, seen = -1; i < shown.length; i++) if (shown[i] && ++seen === at) { k = i; break; }
    return { base: shown, k: k };
  }
  function outAt(wait, lesson, wet) { return outSlot(wait, lesson, wet).k; }

  /* the waiting changes with that row given room for that entry ("" none), as wantRain; an entry that is not there changes nothing */
  function wantOut(wait, lesson, wet, room) {
    var o = outSlot(wait, lesson, wet);
    if (o.k < 0) return wait.slice();
    o.base[o.k] = room;
    return wantRain(wait, lesson, o.base);
  }

  /* the rooms the list of entry at offers: home (the class's home room, when offered and free of the others) first, then each kind's rooms (groups: Rooms.roomGroups),
     leaving out the row's other entries and every venue sharing a single room with one of them (parts: a combined venue's single rooms) -> {home, groups} */
  function rainRooms(groups, rain, at, home, parts) {
    parts = parts || {};
    var single = function (x) { return parts[x] || [x]; }, taken = {};
    (rain || []).forEach(function (h, i) { if (i !== at && own(h)) { taken[h] = true; single(h).forEach(function (s) { taken["\u0000" + s] = true; }); } });
    var free = function (r) { return !taken[r] && !single(r).some(function (s) { return taken["\u0000" + s]; }); };
    var offered = (groups || []).some(function (g) { return (g.rooms || []).indexOf(home) >= 0; }), first = home && offered && free(home) ? home : "";
    var out = (groups || []).map(function (g) { return { kind: g.kind, rooms: (g.rooms || []).filter(function (r) { return r !== first && free(r); }) }; })
      .filter(function (g) { return g.rooms.length; });
    return { home: first, groups: out };
  }

  /* drop the entries whose lesson is gone or whose room (a wet-weather entry: whose row's wet-weather rooms) is no longer the one they were made against */
  function prune(wait, list) {
    var now = {};
    list.forEach(function (tg) { tg.lessons.forEach(function (l) { now[l.id + "\u0000" + l.group] = l; }); });
    var out = wait.filter(function (w) {
      var k = w.id + "\u0000" + w.group, l = Object.prototype.hasOwnProperty.call(now, k) ? now[k] : null;
      if (!l) return false;
      return isRain(w) ? sameList(l.rain || [], w.was || []) : l.room === own(w.was);
    });
    return { wait: out, gone: wait.length - out.length };
  }

  /* two lessons that are both placed, on one day, and share a period */
  function overlaps(a, b) {
    return !!(a.placed && b.placed && a.d === b.d && a.p < b.p + b.n && b.p < a.p + a.n);
  }

  /* the room a lesson shows now: its waiting room entry's room, else its own ("" for none) */
  function shownRoom(wait, l) {
    for (var i = 0; i < wait.length; i++) if (!isRain(wait[i]) && sameRow(wait[i], l)) return own(wait[i].room);
    return own(l.room);
  }

  function roomSet(wait, ls) {
    var seen = {}, out = [];
    ls.forEach(function (l) { var r = shownRoom(wait, l); if (!seen[r]) { seen[r] = true; out.push(r); } });
    return out;
  }

  /* a test of the rooms offered (a Set or an array of the rooms on step 1; absent: every room may be traded) */
  function offeredTest(offered) {
    return !offered ? function () { return true; } : typeof offered.has === "function" ? function (r) { return offered.has(r); } : function (r) { return offered.indexOf(r) >= 0; };
  }

  /* the groups of lessons that meet: A's shown placed lessons and row B's placed lessons, joined while they share a period; only the groups with lessons of both,
     in A's order -> [{ga, gb}] (each in its side's order) */
  function meet(shownA, B) {
    var as = shownA.filter(function (l) { return l.placed; }), bs = B.lessons.filter(function (l) { return l.placed; });
    var items = [], parent = [];
    as.forEach(function (l) { items.push({ l: l, side: "A" }); });
    function find(i) { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; }
    var bIdx = bs.map(function () { return -1; });
    bs.forEach(function (bl, j) {
      if (as.some(function (al) { return overlaps(al, bl); })) { bIdx[j] = items.length; items.push({ l: bl, side: "B" }); }
    });
    items.forEach(function (x, i) { parent[i] = i; });
    as.forEach(function (al, i) {
      bs.forEach(function (bl, j) {
        if (bIdx[j] >= 0 && overlaps(al, bl)) { var x = find(i), y = find(bIdx[j]); if (x !== y) parent[x] = y; }
      });
    });
    var groups = {}, order = [];
    items.forEach(function (x, i) {
      if (x.side === "A" && !items.some(function (y, k) { return y.side === "B" && find(k) === find(i); })) return;
      var r = find(i);
      if (!groups[r]) { groups[r] = []; order.push(r); }
      groups[r].push(x);
    });
    var of = function (g, side) { return g.filter(function (x) { return x.side === side; }).map(function (x) { return x.l; }); };
    return order.map(function (r) { return { ga: of(groups[r], "A"), gb: of(groups[r], "B") }; });
  }

  /* the rooms A's shown lessons and row B's lessons trade, group by group of lessons that meet; groups with two or more rooms on a side are left (left,
     who: the side with two rooms), and so are groups that would trade a room not offered (offered: a Set or an array of the rooms on step 1; absent:
     every room may be traded; No room always may) -> {wait, n, left, who, off: how many lessons were left for a room not offered, offRoom: one such room} */
  function swap(wait, shownA, B, offered) {
    var has = offeredTest(offered), out = wait.slice(), n = 0, left = 0, aMany = false, bMany = false, off = 0, offRoom = "";
    meet(shownA, B).forEach(function (g) {
      var ga = g.ga, gb = g.gb, size = ga.length + gb.length;
      var ra = roomSet(wait, ga), rb = roomSet(wait, gb);
      var not = ra.length === 1 && rb.length === 1 && ra[0] !== rb[0] ? [rb[0], ra[0]].filter(function (x) { return x && !has(x); }) : [];
      if (not.length) {   // a room the server would refuse the whole list for: the group is left as it is
        off += size;
        if (!offRoom) offRoom = not[0];
      } else if (ra.length === 1 && rb.length === 1) {
        ga.forEach(function (l) { if (shownRoom(wait, l) !== rb[0]) n++; out = want(out, l, rb[0]); });
        gb.forEach(function (l) { if (shownRoom(wait, l) !== ra[0]) n++; out = want(out, l, ra[0]); });
      } else {
        left += size;
        if (ra.length >= 2) aMany = true;
        if (rb.length >= 2) bMany = true;
      }
    });
    return { wait: out, n: n, left: left, who: !left ? "" : aMany && !bMany ? "A" : "B", off: off, offRoom: offRoom };
  }

  /* A's shown lessons take row B's wet-weather room and B's lessons get A's room as their wet-weather room, group by group of lessons that meet: a group trades
     when A's lessons there show one room and B's lessons there each show exactly one wet-weather room (not TBC), all the same one; B's entry becomes A's room
     ("" when A's lessons have none: on a wet day B's class then has no room to go to, and [] is sent). Other groups are left (left; who: "A" when A shows two
     rooms there and B is fine, else "B"), and so are groups that would trade a room not offered (offered, off, offRoom: as swap)
     -> {wait, n, left, who, off, offRoom, rooms: the wet-weather rooms A's lessons take, in order} */
  function swapRain(wait, shownA, B, offered) {
    var has = offeredTest(offered), out = wait.slice(), n = 0, left = 0, aMany = false, bBad = false, off = 0, offRoom = "", rooms = [];
    meet(shownA, B).forEach(function (g) {
      var ga = g.ga, gb = g.gb, size = ga.length + gb.length, ra = roomSet(wait, ga);
      var lists = gb.map(function (l) { return filled(rainOf(wait, l)); });
      var one = lists.every(function (x) { return x.length === 1 && x[0] !== "TBC" && x[0] === lists[0][0]; }) ? lists[0][0] : "";
      if (ra.length !== 1 || !one) {
        left += size;
        if (ra.length >= 2) aMany = true;
        if (!one) bBad = true;
        return;
      }
      if (ra[0] === one) return;   // A is in that room already: nothing to trade
      var not = [one, ra[0]].filter(function (x) { return x && !has(x); });
      if (not.length) { off += size; if (!offRoom) offRoom = not[0]; return; }
      ga.forEach(function (l) { if (shownRoom(wait, l) !== one) n++; out = want(out, l, one); });
      gb.forEach(function (l) { n++; out = wantRain(out, l, rainOf(wait, l).map(function (h) { return h ? ra[0] : h; })); });
      if (rooms.indexOf(one) < 0) rooms.push(one);
    });
    return { wait: out, n: n, left: left, who: !left ? "" : aMany && !bBad ? "A" : "B", off: off, offRoom: offRoom, rooms: rooms };
  }

  /* the rows A could swap with (a swap that changes a room, with only the rooms offered: see swap): [{key, name, dept, k}], A's department first, then the
     others in the order they first appear, larger k first; after them, in the same order, the rows whose wet-weather room A's lessons could take (swapRain):
     {key, name, dept, k, rain: true, rooms} */
  function swapCands(all, A, shownA, wait, offered) {
    var as = shownA.filter(function (l) { return l.placed; }), list = [], wet = [];
    all.forEach(function (row, i) {
      if (row === A || row.key === A.key) return;
      var k = function () { return as.filter(function (al) { return row.lessons.some(function (bl) { return overlaps(al, bl); }); }).length; };
      if (swap(wait, shownA, row, offered).n > 0) list.push({ key: row.key, name: row.name, dept: row.dept, k: k(), i: i });
      var r = swapRain(wait, shownA, row, offered);
      if (r.n > 0) wet.push({ key: row.key, name: row.name, dept: row.dept, k: k(), i: i, rooms: r.rooms });
    });
    var depts = [];
    all.forEach(function (row) { if (depts.indexOf(row.dept) < 0) depts.push(row.dept); });
    function rank(d) { return d === A.dept ? -1 : d === "" ? depts.length + 1 : depts.indexOf(d); }
    var by = function (x, y) { return rank(x.dept) - rank(y.dept) || y.k - x.k || x.i - y.i; };
    list.sort(by); wet.sort(by);
    return list.map(function (c) { return { key: c.key, name: c.name, dept: c.dept, k: c.k }; })
      .concat(wet.map(function (c) { return { key: c.key, name: c.name, dept: c.dept, k: c.k, rain: true, rooms: c.rooms }; }));
  }

  /* the changes as /api/draft/rooms takes them: {id, group, room}, or {id, group, rain} with the entries set to none left out ([]: none) */
  function payload(wait) {
    return wait.map(function (w) { return isRain(w) ? { id: w.id, group: w.group, rain: filled(w.rain) } : { id: w.id, group: w.group, room: w.room }; });
  }

  /* how many changes of each kind the list holds, as the page says them: "3 room changes", "1 wet-weather room change", "3 room changes and 1 wet-weather room
     change" ("" for none); adj (e.g. "waiting ") goes before the first count's words: "2 waiting room changes and 1 wet-weather room change" */
  function said(wait, adj) {
    var nw = wait.filter(isRain).length, nr = wait.length - nw, a = adj || "", out = [];
    var part = function (n, what) { var s = n + " " + a + what + (n === 1 ? "" : "s"); a = ""; return s; };
    if (nr) out.push(part(nr, "room change"));
    if (nw) out.push(part(nw, "wet-weather room change"));
    return out.join(" and ");
  }

  return { tgs: tgs, depts: depts, roomGroups: roomGroups, classesOf: classesOf, filter: filter, wet: wet, byClass: byClass, count: count, want: want, setAll: setAll,
           wantRain: wantRain, rainOf: rainOf, wantOut: wantOut, outAt: outAt, rainRooms: rainRooms, prune: prune, overlaps: overlaps, swap: swap, swapRain: swapRain, swapCands: swapCands, payload: payload, said: said };
})();
if (typeof module !== "undefined") module.exports = Rooms;
