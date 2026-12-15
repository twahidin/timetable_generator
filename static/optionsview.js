/* OptionsView: pure helpers for the Timetable options page. No document, no window: functions over the plain objects GET /api/options sends,
   so Node can test them. Every check that matters is the server's; these only decide what the page says. They return text, never markup. */
var OptionsView = (function () {
  "use strict";

  var UNREADABLE = "This timetable could not be read.";
  var NOT_CARRIED = "Answers given on step 8 are not carried over.";
  var NAME_MAX = 60;

  // "14 Dec 2026, 15:10" as the app writes it -> "14 Dec 2026, 3.10 pm" (versions.when on the server); any other text as it is
  function when(s) {
    var m = /^(.+), (\d{1,2}):(\d{2})$/.exec(String(s || ""));
    if (!m) return String(s || "");
    var h = Number(m[2]);
    return m[1] + ", " + (h % 12 || 12) + "." + m[3] + " " + (h < 12 ? "am" : "pm");
  }

  function leftOut(n) {
    return n === 1 ? "1 lesson in Not placed was left out." : n + " lessons in Not placed were left out.";
  }

  // what a row says under its name: the counts, where it came from and when, and a note (lessons left out, answers not carried over)
  function line(e) {
    var counts = e.critical === null || e.critical === undefined ? UNREADABLE
      : e.critical + " critical · " + (e.warnings === null || e.warnings === undefined ? "?" : e.warnings) + " warnings";
    var at = when(e.added_at), by = e.by ? "added by " + e.by + (at ? ", " + at : "") : at ? "added " + at : "";
    var from = [e.source, by].filter(Boolean).join(" · ");
    var note = [];
    if (e.left_out > 0) note.push(leftOut(e.left_out));
    if (e.kind === "draft") note.push(NOT_CARRIED);
    return { title: e.name, counts: counts, from: from, note: note.join(" ") };
  }

  // the name box's first text for a chosen file: its name without the extension, at most 60 characters
  function defaultName(fileName) {
    var s = String(fileName == null ? "" : fileName).split(/[\\/]/).pop(), i = s.lastIndexOf(".");
    if (i > 0) s = s.slice(0, i);
    return s.slice(0, NAME_MAX);
  }

  // the question Work on this one asks before it replaces the draft
  function workQuestion(e) {
    return "Make “" + e.name + "” the draft on step 8? The draft there now is kept as a version. Steps 1 to 7 are not changed."
      + (e.other_setup ? " This timetable was made on another setup, so step 8 will list where it differs from steps 1 to 7." : "");
  }

  // what Work on this one says when some of the option's lessons did not come across to the draft (the server's dropped); "" when every one did
  function dropped(n) {
    n = Number(n) || 0;
    if (n <= 0) return "";
    return n === 1 ? "Made the draft. 1 lesson did not come across: its day or period is not in steps 1 to 7."
      : "Made the draft. " + n + " lessons did not come across: their days or periods are not in steps 1 to 7.";
  }

  // where Compare goes: the published timetable (a) against this option (b), else the next other option; "" when there is nothing to compare with
  function compareHref(e, list, hasPublished) {
    if (hasPublished) return "/options/compare?a=published&b=o:" + e.id;
    var ls = list || [], i = ls.findIndex(function (x) { return x.id === e.id; });
    var others = ls.filter(function (x) { return x.id !== e.id; });
    if (!others.length) return "";
    var next = ls.slice(i + 1).find(function (x) { return x.id !== e.id; }) || others[0];
    return "/options/compare?a=o:" + next.id + "&b=o:" + e.id;
  }

  // a time in minutes of the day as schooltime.js writes it: 880 is "2.40 pm", 0 is "12.00 am"
  function clock(m) {
    var h = Math.floor(m / 60), mm = m % 60;
    return (h % 12 || 12) + "." + (mm < 10 ? "0" : "") + mm + " " + (h < 12 ? "am" : "pm");
  }

  // the clock scale both weeks are drawn on: the earliest start and the latest end of any cell of either week (a null week is skipped); null when there is no cell at all
  function scale(a, b) {
    var from = null, to = null;
    [a, b].forEach(function (w) {
      ((w && w.cells) || []).forEach(function (c) {
        if (from === null || c.m0 < from) from = c.m0;
        if (to === null || c.m1 > to) to = c.m1;
      });
    });
    return from === null ? null : { from: from, to: to };
  }

  // under a week: for each day, when its last lesson or teacher-only period ends ("Mon ends 2.40 pm"); a break never counts, and a day with neither is left out
  function ends(w) {
    var last = {};
    ((w && w.cells) || []).forEach(function (c) {
      if (c.kind === "break") return;
      if (!(c.d in last) || c.m1 > last[c.d]) last[c.d] = c.m1;
    });
    return Object.keys(last).map(Number).sort(function (x, y) { return x - y; }).map(function (d) {
      var day = w.days[d]; return { day: day, text: day + " ends " + clock(last[d]) };
    });
  }

  // the page's own address for what it shows, to copy or reload: every value through encodeURIComponent
  function address(s) {
    var e = function (v) { return encodeURIComponent(v == null ? "" : v); };
    return "/options/compare?a=" + e(s.a) + "&b=" + e(s.b) + "&view=" + e(s.view || "class") + "&name=" + e(s.name);
  }

  // one day's cells that overlap in time share the row, as on the printout: items[i] = { lane } for cells[i] (null for a break, which spans the whole row), count = the most lanes
  // any run of overlapping cells needs (at least 1). Cells that only touch (one ends when the next starts) do not overlap.
  function lanes(cells) {
    var items = (cells || []).map(function () { return { lane: null }; }), count = 1;
    var ix = []; (cells || []).forEach(function (c, i) { if (c.kind !== "break") ix.push(i); });
    ix.sort(function (x, y) { return cells[x].m0 - cells[y].m0 || cells[y].m1 - cells[x].m1 || x - y; });
    var ends = [], runEnd = -Infinity;
    ix.forEach(function (i) {
      var c = cells[i];
      if (c.m0 >= runEnd) { ends = []; runEnd = -Infinity; }   // a new run: nothing before it reaches it
      var l = ends.findIndex(function (e) { return e <= c.m0; });
      if (l < 0) { ends.push(c.m1); l = ends.length - 1; } else ends[l] = c.m1;
      items[i].lane = l; runEnd = Math.max(runEnd, c.m1);
      count = Math.max(count, ends.length);
    });
    return { count: count, items: items };
  }

  // a day row's height in pixels: 42 for one lane, and 22 for each lane more than that, so a crowded day grows rather than making its cells thin
  function rowHeight(count) { return Math.max(42, 22 * count + 6); }

  return { lanes: lanes, rowHeight: rowHeight, scale: scale, ends: ends, address: address, clock: clock, line: line, defaultName: defaultName, workQuestion: workQuestion, dropped: dropped, compareHref: compareHref, when: when };
})();
if (typeof module !== "undefined") module.exports = OptionsView;
