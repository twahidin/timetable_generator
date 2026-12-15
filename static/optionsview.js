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

  // where Compare goes: the published timetable (a) against this option (b), else the next other option; "" when there is nothing to compare with
  function compareHref(e, list, hasPublished) {
    if (hasPublished) return "/options/compare?a=published&b=o:" + e.id;
    var ls = list || [], i = ls.findIndex(function (x) { return x.id === e.id; });
    var others = ls.filter(function (x) { return x.id !== e.id; });
    if (!others.length) return "";
    var next = ls.slice(i + 1).find(function (x) { return x.id !== e.id; }) || others[0];
    return "/options/compare?a=o:" + next.id + "&b=o:" + e.id;
  }

  return { line: line, defaultName: defaultName, workQuestion: workQuestion, compareHref: compareHref, when: when };
})();
if (typeof module !== "undefined") module.exports = OptionsView;
