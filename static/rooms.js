/* The Rooms list's sums: teaching groups with their lessons and rooms, the filters, the classes view and the waiting room changes.
   Plain functions over the board payload, no page access, so they run under Node (tests/rooms.test.js). None changes its input. */
var Rooms = (function () {
  "use strict";
  var B = typeof Board !== "undefined" ? Board : require("./board.js");

  var NONE = "No department";

  function own(room) { return !room || room === "TBC" ? "" : room; }

  function order(board) {
    var o = {}, i = 0;
    Object.keys((board && board.subjects) || {}).forEach(function (s) { o[s] = i++; });
    return o;
  }

  function byWhen(a, b) {
    if (a.placed !== b.placed) return a.placed ? -1 : 1;
    return (a.d - b.d) || (a.p - b.p) || (a.id - b.id);
  }

  /* every teaching group of the draft, with its lessons: [{key, name, subject, short, dept, classes, teachers, tshorts, lessons}] */
  function tgs(board) {
    var by = {}, keys = [], ord = order(board), subj = (board && board.subjects) || {};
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
        tg.lessons.push({ id: card.id, group: r.group, d: placed ? card.d : null, p: placed ? card.p : null, n: card.n, room: own(r.room), placed: placed });
      });
    }
    ((board && board.cards) || []).forEach(function (c) { add(c, true); });
    ((board && board.unplaced) || []).forEach(function (c) { add(c, false); });
    var out = keys.map(function (k) { return by[k]; });
    out.forEach(function (tg) { tg.lessons.sort(byWhen); });
    out.sort(function (a, b) {
      var x = ord[a.subject], y = ord[b.subject];
      x = x === undefined ? 1e9 : x; y = y === undefined ? 1e9 : y;
      return (x - y) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
    });
    return out;
  }

  /* the departments of the subjects in first-appearance order, "No department" last when a subject has none */
  function depts(board) {
    var out = [], none = false;
    Object.keys((board && board.subjects) || {}).forEach(function (s) {
      var d = board.subjects[s][2];
      if (!d) none = true;
      else if (out.indexOf(d) < 0) out.push(d);
    });
    if (none) out.push(NONE);
    return out;
  }

  function roomGroups(board) {
    return ((board && board.rooms) || []).filter(function (g) { return g.kind !== "Not in the setup"; });
  }

  /* the groups that pass the filters, each with the lessons that pass: [{tg, lessons}] */
  function filter(list, f) {
    f = f || {};
    var find = String(f.find || "").toLowerCase(), day = f.day === "" || f.day === null || f.day === undefined ? null : Number(f.day);
    var out = [];
    list.forEach(function (tg) {
      if (f.dept && (tg.dept || NONE) !== f.dept) return;
      if (f.teacher && tg.teachers.indexOf(f.teacher) < 0) return;
      if (find && ![tg.name, tg.subject].concat(tg.classes).some(function (s) { return String(s).toLowerCase().indexOf(find) >= 0; })) return;
      var lessons = tg.lessons.filter(function (l) {
        if (day !== null && !(l.placed && l.d === day)) return false;
        return !(f.noroom && l.room);
      });
      if (lessons.length) out.push({ tg: tg, lessons: lessons });
    });
    return out;
  }

  /* the shown groups under each of their classes: [{cls, rows}] in level order, then the classes no level lists */
  function byClass(shown, levels) {
    var order = [], by = {};
    (levels || []).forEach(function (lv) { (lv.classes || []).forEach(function (c) { if (order.indexOf(c) < 0) order.push(c); }); });
    var extra = [];
    shown.forEach(function (s) {
      s.tg.classes.forEach(function (c) {
        if (!by[c]) { by[c] = []; if (order.indexOf(c) < 0 && extra.indexOf(c) < 0) extra.push(c); }
        by[c].push(s);
      });
    });
    return order.concat(extra.sort()).filter(function (c) { return by[c]; }).map(function (c) { return { cls: c, rows: by[c] }; });
  }

  function count(shown) {
    var n = 0;
    shown.forEach(function (s) { n += s.lessons.length; });
    return { tgs: shown.length, lessons: n };
  }

  /* the waiting changes with this lesson set to room (replacing its earlier entry; none when it is its own room again) */
  function want(wait, lesson, room) {
    var out = wait.filter(function (w) { return !(w.id === lesson.id && w.group === lesson.group); });
    if (own(room) !== own(lesson.room)) out.push({ id: lesson.id, group: lesson.group, room: room, was: own(lesson.room) });
    return out;
  }

  function setAll(wait, lessons, room) {
    return lessons.reduce(function (w, l) { return want(w, l, room); }, wait.slice());
  }

  /* drop the entries whose lesson is gone or whose room is no longer the one they were made against */
  function prune(wait, list) {
    var now = {};
    list.forEach(function (tg) { tg.lessons.forEach(function (l) { now[l.id + "\u0000" + l.group] = l.room; }); });
    var out = wait.filter(function (w) {
      var k = w.id + "\u0000" + w.group;
      return Object.prototype.hasOwnProperty.call(now, k) && now[k] === own(w.was);
    });
    return { wait: out, gone: wait.length - out.length };
  }

  function payload(wait) {
    return wait.map(function (w) { return { id: w.id, group: w.group, room: w.room }; });
  }

  return { tgs: tgs, depts: depts, roomGroups: roomGroups, filter: filter, byClass: byClass, count: count, want: want, setAll: setAll, prune: prune, payload: payload };
})();
if (typeof module !== "undefined") module.exports = Rooms;
