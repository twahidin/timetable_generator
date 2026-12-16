/* Teacher-only periods on step 6: the blank row, who a row means, its faults and the lines under it.
   Plain functions over the setup, no page access, so they run under Node (tests/staffperiods.test.js).
   people and faults give the same answers and sentences as ttgen/spec.py staff_people and staff_faults. */
var StaffPeriods = (function () {
  "use strict";

  function slist(v) {
    return Array.isArray(v) ? v.filter(function (x) { return typeof x === "string" && x.trim(); }).map(function (x) { return x.trim(); }) : [];
  }
  function sstr(v) { return typeof v === "string" ? v : ""; }
  function len(v) { return Array.from(sstr(v)).length; }
  function clock(v) {
    var m = typeof v === "string" ? /^(\d{1,2}):(\d{2})$/.exec(v.trim()) : null;
    return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null;
  }
  function clock12(min) {
    return ((Math.floor(min / 60) % 12) || 12) + "." + ("0" + (min % 60)).slice(-2) + (min >= 720 ? " pm" : " am");
  }
  function tdepts(t) {
    var out = [];
    ["dept", "dept2"].forEach(function (k) {
      var d = String(t[k] == null ? "" : t[k]).trim();
      if (d && out.indexOf(d) < 0) out.push(d);
    });
    return out;
  }
  function teachers(spec) {
    var v = spec && spec.teachers;
    return Array.isArray(v) ? v.filter(function (t) { return t && typeof t === "object" && !Array.isArray(t); }) : [];
  }

  var WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];
  function day(v) {
    var k = typeof v === "string" ? v.trim().slice(0, 3).toLowerCase() : "";
    for (var i = 0; i < WEEKDAYS.length; i++) if (WEEKDAYS[i].toLowerCase() === k) return WEEKDAYS[i];
    return null;
  }
  function days(row) {
    var got = slist(row && row.days).map(day);
    return WEEKDAYS.filter(function (d) { return got.indexOf(d) >= 0; });
  }

  function blank() {
    return { name: "", all: false, depts: [], teachers: [], week: "Both", days: [], times: ["15:00", "16:00"], place: "" };
  }

  function people(spec, row) {
    row = row || {};
    var depts = slist(row.depts), names = slist(row.teachers), out = [];
    teachers(spec).forEach(function (t) {
      var nm = String(t.name == null ? "" : t.name).trim();
      if (nm && out.indexOf(nm) < 0 && (row.all === true || names.indexOf(nm) >= 0 || tdepts(t).some(function (d) { return depts.indexOf(d) >= 0; }))) out.push(nm);
    });
    return out;
  }

  function faults(spec, row) {
    if (!row || typeof row !== "object") return [];
    var ts = teachers(spec), have = {}, haveD = {}, out = [];
    ts.forEach(function (t) { have[String(t.name == null ? "" : t.name).trim()] = true; tdepts(t).forEach(function (d) { haveD[d] = true; }); });
    slist(row.teachers).forEach(function (x) { if (!have[x]) out.push({ hard: false, text: x + " is not on step 4." }); });
    slist(row.depts).forEach(function (x) { if (!haveD[x]) out.push({ hard: false, text: "Department " + x + " has no teacher." }); });
    slist(row.days).forEach(function (x) { if (day(x) === null) out.push({ hard: false, text: x + " is not a weekday." }); });
    if (!sstr(row.name).trim()) out.push({ hard: true, text: "It has no name." });
    if (len(row.name) > 60) out.push({ hard: true, text: "Its name is longer than 60 letters." });
    if (len(row.place) > 60) out.push({ hard: true, text: "Its place is longer than 60 letters." });
    if (!people(spec, row).length) out.push({ hard: true, text: "Nobody is in it." });
    if (!days(row).length) out.push({ hard: true, text: "It has no day." });
    var tm = Array.isArray(row.times) && row.times.length === 2 ? row.times : [null, null];
    var a = clock(tm[0]), b = clock(tm[1]);
    if (a === null || b === null) out.push({ hard: true, text: "Its From and To times are not times." });
    else if (b <= a) out.push({ hard: true, text: "Its To time is not after its From time." });
    return out;
  }

  function whoLine(spec, row) {
    row = row || {};
    if (row.all !== true && !slist(row.depts).length) return "";
    var n = people(spec, row).length;
    return n + (n === 1 ? " teacher now." : " teachers now.") + (row.all === true ? " A new teacher is included." : "");
  }

  function blocksLine(school, row) {
    school = school || {}; row = row || {};
    var tm = Array.isArray(row.times) && row.times.length === 2 ? row.times : [null, null];
    var st = clock(sstr(school.start_time)), pl = parseInt(school.period_minutes, 10), np = parseInt(school.periods_per_day, 10);
    var a = clock(tm[0]), b = clock(tm[1]);
    if (a === null || b === null || b <= a || st === null || !(pl > 0) || !(np > 0)) return "";
    var lo = Math.floor((a - st) / pl), hi = Math.ceil((b - st) / pl) - 1;
    var before = a < st, after = b > st + np * pl;
    var endWord = "after the last period (" + clock12(st + np * pl) + ")", startWord = "before the first period (" + clock12(st) + ")";
    if (lo > np - 1) return endWord + ": it blocks no lesson";
    if (hi < 0) return startWord + ": it blocks no lesson";
    lo = Math.max(0, lo); hi = Math.min(np - 1, hi);
    var s = lo === hi ? "blocks period " + lo : "blocks periods " + lo + " to " + hi;
    if (before) s += " · " + startWord;
    if (after) s += " · " + endWord;
    return s;
  }

  function options(spec, row) {
    row = row || {};
    var depts = [], names = [], haveD = slist(row.depts), haveT = slist(row.teachers);
    teachers(spec).forEach(function (t) {
      tdepts(t).forEach(function (d) { if (depts.indexOf(d) < 0 && haveD.indexOf(d) < 0) depts.push(d); });
      var nm = String(t.name == null ? "" : t.name).trim();
      if (nm && names.indexOf(nm) < 0 && haveT.indexOf(nm) < 0) names.push(nm);
    });
    return row.all === true ? { all: false, depts: [], teachers: [] } : { all: true, depts: depts, teachers: names };
  }

  var PERSONAL = "Personal Time";
  function isPersonal(row) {
    if (!row || typeof row !== "object" || Array.isArray(row) || typeof row.name !== "string" || row.name.trim() !== PERSONAL || row.all === true) return false;
    if (Array.isArray(row.depts) ? row.depts.length : row.depts) return false;
    return Array.isArray(row.teachers) && row.teachers.length === 1 && typeof row.teachers[0] === "string";
  }
  function split(rows) {
    var out = { own: [], personal: [] };
    (Array.isArray(rows) ? rows : []).forEach(function (r, i) { out[isPersonal(r) ? "personal" : "own"].push(i); });
    return out;
  }
  function count(n, one, many) { return n + " " + (n === 1 ? one : many); }
  function cardText(n, together, clashes, noTimetable) {   // noTimetable: no draft and nothing published, so there is nothing to count against: the teachers alone
    if (!(n > 0)) return "";
    if (noTimetable) return count(n, "teacher", "teachers");
    return count(n, "teacher", "teachers") + " \u00b7 " + (clashes > 0 ? clashes + (clashes === 1 ? " now falls" : " now fall") + " on a lesson" : "at most " + together + " away together");
  }
  function groupLine(n) { return PERSONAL + " \u00b7 " + count(n, "teacher", "teachers"); }
  function modeLabels(clashes, missing, all) {
    return ["Only the teachers whose hour must move",
      "Also the " + count(missing, "teacher", "teachers") + " with no hour",
      "Everyone afresh (replaces all " + all + ", also those changed by hand)"];
  }
  function hm(v) {
    var m = clock(v);
    return m === null ? "" : ((Math.floor(m / 60) % 12) || 12) + "." + ("0" + (m % 60)).slice(-2);
  }
  function span(d, times) { return d + " " + hm(times && times[0]) + "\u2013" + hm(times && times[1]); }
  function sourceLine(source) { return PERSONAL + ": choosing from " + sstr(source && source.text); }
  function statLines(stats, source, unplaced) {
    stats = stats || {};
    var t = stats.tightest, by = stats.by_day || {};
    var out = [["Teachers given an hour", stats.with_hour + " of " + stats.teachers], ["Same day and time in both weeks", String(stats.same_slot)], ["Most teachers away together", String(stats.most_together)],
      ["Fewest teachers free in a period", stats.free_now + " now \u2192 " + stats.free_after + " with " + PERSONAL + (t ? " (" + t.day + ", " + hm(t.time) + ")" : "")],
      ["By day", WEEKDAYS.map(function (d) { return d + " " + (by[d] || 0); }).join(" \u00b7 ")]];
    if (unplaced > 0) out.push(["", unplaced === 1 ? "1 lesson is not placed yet: its teacher's hour may clash once it is placed." : unplaced + " lessons are not placed yet: their teachers' hours may clash once they are placed."]);
    return out;
  }
  function wk(w) { return w === "Odd" || w === "Even" ? w + " " : ""; }   // a week stands before its own day: "Odd Mon"; both weeks say nothing
  function changeLine(pick) {
    var was = pick && pick.was, now = span(wk(pick.week) + pick.day, pick.times);
    var wd = was && Array.isArray(was.days) ? was.days.map(day).filter(Boolean) : [];   // a row changed by hand may hold several days: all of them, so the change shows
    return wd.length && was.times && was.times.length === 2 ? span(wk(was.week) + wd.join(", "), was.times) + " \u2192 " + now : now;
  }

  function owners(rows) {   // the teachers with a Personal Time row, each once, as the server counts them
    var out = [];
    (Array.isArray(rows) ? rows : []).forEach(function (r) { if (isPersonal(r)) { var t = r.teachers[0].trim(); if (out.indexOf(t) < 0) out.push(t); } });
    return out;
  }
  function clashCount(clashes) {   // teachers, not rows
    var out = [];
    (Array.isArray(clashes) ? clashes : []).forEach(function (c) { if (c && out.indexOf(c.teacher) < 0) out.push(c.teacher); });
    return out.length;
  }
  function noneLine(names) {
    names = slist(names);
    return names.length ? count(names.length, "teacher", "teachers") + " could not be given an hour: " + names.join(", ") + "." : "";
  }
  function goneLine(n) {
    return n > 0 ? (n === 1 ? "1 row names a teacher who is no longer on step 4" : n + " rows name teachers who are no longer on step 4") : "";
  }
  function neverLine(off) { return Array.isArray(off) && off.length ? "Never on " + off.join(", ") : ""; }
  function saveLabel(changes, offChanged) {   // changes: the hours to write or remove (a list or a count); "" = nothing to save
    var n = Array.isArray(changes) ? changes.length : Number(changes) || 0;
    return n > 0 ? "Save these hours" : offChanged ? "Save" : "";
  }
  function removeAsk(n) { return "Remove " + PERSONAL + " for " + count(n, "teacher", "teachers") + "?"; }

  return { blank: blank, day: day, days: days, people: people, faults: faults, whoLine: whoLine, blocksLine: blocksLine, options: options,
    isPersonal: isPersonal, split: split, cardText: cardText, groupLine: groupLine, modeLabels: modeLabels, sourceLine: sourceLine, statLines: statLines, changeLine: changeLine,
    owners: owners, clashCount: clashCount, noneLine: noneLine, goneLine: goneLine, removeAsk: removeAsk, neverLine: neverLine, saveLabel: saveLabel };
})();
if (typeof module !== "undefined") module.exports = StaffPeriods;
