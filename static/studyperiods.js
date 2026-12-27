/* Study periods on step 6: the blank row, its faults and what its drop-downs offer.
   Plain functions over the setup, no page access, so they run under Node (tests/studyperiods.test.js).
   faults gives the same sentences as ttgen/study.py study_faults, and two of its own: a group step 5 does not have, and one that none of the row's classes has.
   codes: [{code, classes}], the teaching groups of step 5. */
var StudyPeriods = (function () {
  "use strict";

  function arr(v) { return Array.isArray(v) ? v : []; }
  function slist(v) { return arr(v).filter(function (x) { return typeof x === "string" && x.trim(); }).map(function (x) { return x.trim(); }); }
  function sstr(v) { return typeof v === "string" ? v : ""; }
  function clock(v) {
    var m = typeof v === "string" ? /^(\d{1,2}):(\d{2})$/.exec(v.trim()) : null;
    return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null;
  }
  function classNames(spec) {
    var out = [];
    arr(spec && spec.classes).forEach(function (c) {
      var nm = c ? String(c["class"] == null ? "" : c["class"]).trim() : "";
      if (nm && out.indexOf(nm) < 0) out.push(nm);
    });
    return out;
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
    return { name: "Self-study", classes: [], groups: [], week: "Both", days: [], times: ["09:40", "10:40"] };
  }

  function faults(spec, row, codes) {
    if (!row || typeof row !== "object") return [];
    var have = classNames(spec), known = arr(codes).map(function (c) { return c && c.code; }), out = [];
    var soft = function (text) { out.push({ hard: false, text: text }); }, hard = function (text) { out.push({ hard: true, text: text }); };
    slist(row.classes).forEach(function (x) { if (have.indexOf(x) < 0) soft(x + " is not on step 2."); });
    slist(row.days).forEach(function (x) { if (day(x) === null) soft(x + " is not a weekday."); });
    var mine = slist(row.classes).filter(function (x) { return have.indexOf(x) >= 0; });
    slist(row.groups).forEach(function (x) {
      if (known.indexOf(x) < 0) soft(x + " is not a teaching group on step 5.");
      else if (mine.length && !arr(codes).some(function (c) { return c && c.code === x && arr(c.classes).some(function (k) { return mine.indexOf(k) >= 0; }); })) soft(x + " is not in any of these classes.");
    });
    var name = sstr(row.name).trim();
    if (!name) hard("It has no name.");
    if (Array.from(name).length > 60) hard("Its name is longer than 60 letters.");
    if (!mine.length) hard("No class is in it.");
    if (!days(row).length) hard("It has no day.");
    var tm = Array.isArray(row.times) && row.times.length === 2 ? row.times : [null, null], a = clock(tm[0]), b = clock(tm[1]);
    var sc = (spec && spec.school) || {}, st = clock(sc.start_time), pl = parseInt(sc.period_minutes, 10), np = parseInt(sc.periods_per_day, 10);
    if (a === null || b === null) hard("Its From and To times are not times.");
    else if (b <= a) hard("Its To time is not after its From time.");
    else if (st !== null && pl > 0 && np > 0 && (b <= st || a >= st + np * pl)) hard("It is outside the school day.");
    return out;
  }

  function options(spec, row, codes) {
    var chosen = slist(row && row.classes), taken = slist(row && row.groups), groups = [];
    arr(codes).forEach(function (c) {
      if (c && taken.indexOf(c.code) < 0 && groups.indexOf(c.code) < 0 && arr(c.classes).some(function (x) { return chosen.indexOf(x) >= 0; })) groups.push(c.code);
    });
    return { classes: classNames(spec).filter(function (x) { return chosen.indexOf(x) < 0; }), groups: groups };
  }

  return { blank: blank, days: days, faults: faults, options: options };
})();
if (typeof module !== "undefined") module.exports = StudyPeriods;
