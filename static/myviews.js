/* My views: a head of department's saved views of the published timetable, a row for each chosen teacher or class.
   T is the page's own data, {lessons, staff, teachers, classes, levels, deptOf, short, days}. A view is
   {name, dept, rows: "teacher" | "class", week, teachers, added, levels, classes}: dept "" is the whole school,
   teachers narrows the department (none: all of it) and added holds teachers from outside it. */
var MyViews = (function () {
  "use strict";

  // ---- Picking: what a view takes from the timetable. No page access. ----

  function uniq(a) { return Array.from(new Set(a)); }
  function names(list) { return list.map(function (x) { return x.name; }); }
  function plus(list) { return list.length > 1 ? list[0] + " +" + (list.length - 1) : list[0] || ""; }
  function all(lists) { return uniq([].concat.apply([], lists)); }

  function depts(T) {
    return uniq(T.lessons.map(function (x) { return T.deptOf(x.subject); }).filter(Boolean)).sort();
  }

  function deptTeachers(T, dept) {
    if (!dept) return names(T.teachers);
    var teaching = new Set(all(T.lessons.filter(function (x) { return T.deptOf(x.subject) === dept; })
      .map(function (x) { return x.teachers; })));
    return names(T.teachers.filter(function (t) { return t.dept === dept || teaching.has(t.name); }));
  }

  /* whether one lesson row is in colour. "None ticked" is judged on the view as saved, so a ticked teacher who
     has left does not turn into the whole department */
  function fits(T, v) {
    var ticked = new Set(v.teachers), added = new Set(v.added), levels = new Set(v.levels), classes = new Set(v.classes);
    function has(set) { return function (name) { return set.has(name); }; }
    return function (x) {
      var mine = (!v.dept || T.deptOf(x.subject) === v.dept) && (!ticked.size || x.teachers.some(has(ticked)));
      return (mine || x.teachers.some(has(added))) && (!levels.size || levels.has(x.level)) &&
        (!classes.size || x.classes.some(has(classes)));
    };
  }

  // The week does not count here or in blocksOf, so rows and day lengths stay put when the week is switched.
  function rowsOf(T, v) {
    var byClass = v.rows === "class", found = new Set();
    T.lessons.filter(fits(T, v)).forEach(function (x) {
      (byClass ? x.classes : x.teachers).forEach(function (name) { found.add(name); });
    });
    if (byClass) {
      // a band lesson fits by any of its classes, but only the chosen ones get a row
      return names(T.classes.filter(function (c) {
        return found.has(c.name) && (!v.levels.length || v.levels.indexOf(c.level) >= 0) &&
          (!v.classes.length || v.classes.indexOf(c.name) >= 0);
      }));
    }
    var named = new Set(v.teachers.concat(v.added));
    var pool = new Set((v.teachers.length ? v.teachers : deptTeachers(T, v.dept)).concat(v.added));
    return names(T.teachers.filter(function (t) { return pool.has(t.name) && (named.has(t.name) || found.has(t.name)); })
      .sort(function (a, b) {
        return !a.dept - !b.dept || String(a.dept || "").localeCompare(String(b.dept || "")) || a.name.localeCompare(b.name);
      }));
  }

  /* one block for each lesson time on the row, from the lesson rows that share its id. Grey ones come first, so
     that colour is drawn on top */
  function blocksOf(T, v, row) {
    var byClass = v.rows === "class", fit = fits(T, v), times = new Map(), grey = [], lit = [];
    T.lessons.forEach(function (x) {
      if ((byClass ? x.classes : x.teachers).indexOf(row) < 0) return;
      if (times.has(x.id)) times.get(x.id).push(x);
      else times.set(x.id, [x]);
    });
    var shorts = new Map(T.teachers.map(function (t) { return [t.name, t.short || t.name]; }));
    var order = new Map(T.classes.map(function (c, i) { return [c.name, i]; }));
    function rank(c) { return order.has(c) ? order.get(c) : order.size; }
    function classMain(used) {
      var groups = uniq(used.map(function (x) { return x.group; }));
      if (groups.length > 1) return groups.length + " groups";
      return plus(all(used.map(function (x) { return x.teachers; })).map(function (t) { return shorts.get(t) || t; }));
    }
    function teacherMain(used) {
      return plus(all(used.map(function (x) { return x.classes; })).sort(function (a, b) { return rank(a) - rank(b); }));
    }
    times.forEach(function (rows, id) {
      var fitting = rows.filter(fit), on = fitting.length > 0, used = on ? fitting : rows;
      var subs = uniq(used.map(function (x) { return T.short(x.subject); }));
      (on ? lit : grey).push({ d: rows[0].d, p: rows[0].p, n: rows[0].n, id: id, on: on,
        main: byClass ? classMain(used) : teacherMain(used), sub: subs.length > 2 ? plus(subs) : subs.join(" + "), rows: rows });
    });
    // teacher-only periods, in the columns the page's STAFF rows have
    var staff = byClass ? [] : T.staff.filter(function (r) { return r[0] === row; }).map(function (r) {
      return { d: r[1], p: r[2], n: r[3], id: null, on: false, main: r[4], sub: r[5], rows: [], staff: true,
        a: r[10] == null ? undefined : r[10], b: r[11] == null ? undefined : r[11] };
    });
    return grey.concat(staff, lit);
  }

  // the indexes of the weeks to draw, from the first word of the day names; a one-week school has only week 0
  function weeksOf(T, v) {
    var words = uniq(T.days.map(function (d) { return String(d).split(" "); })
      .filter(function (p) { return p.length > 1; }).map(function (p) { return p[0]; }));
    var chosen = words.indexOf(v.week);
    if (chosen >= 0) return [chosen];
    return words.length ? words.map(function (w, i) { return i; }) : [0];
  }

  function missing(T, v) {
    var teachers = new Set(names(T.teachers)), classes = new Set(names(T.classes)), levels = new Set(T.levels);
    function gone(set) { return function (name) { return !set.has(name); }; }
    return { teachers: v.teachers.filter(gone(teachers)), added: v.added.filter(gone(teachers)),
      levels: v.levels.filter(gone(levels)), classes: v.classes.filter(gone(classes)),
      dept: !!v.dept && depts(T).indexOf(v.dept) < 0 };
  }

  function blank(T, own, n) {
    var list = depts(T), mine = (own || []).filter(function (d) { return list.indexOf(d) >= 0; })[0];
    return { name: "View " + n, dept: mine || list[0] || "", rows: "teacher", week: "", teachers: [], added: [], levels: [], classes: [] };
  }

  // the view with its department changed; a name that has left the timetable stays in the list it was in
  function sortTicks(T, v, dept) {
    var here = new Set(names(T.teachers)), inside = new Set(deptTeachers(T, dept)), seen = new Set();
    var out = Object.assign({}, v, { dept: dept, teachers: [], added: [], levels: v.levels.slice(), classes: v.classes.slice() });
    ["teachers", "added"].forEach(function (from) {
      v[from].forEach(function (name) {
        if (seen.has(name)) return;
        seen.add(name);
        out[!here.has(name) ? from : !dept || inside.has(name) ? "teachers" : "added"].push(name);
      });
    });
    return out;
  }

  // the rows cut into printed sheets of at most `size` rows
  function sheets(rows, size) {
    var out = [];
    for (var i = 0; i < rows.length; i += size) out.push(rows.slice(i, i + size));
    return out;
  }

  return { depts: depts, deptTeachers: deptTeachers, fits: fits, rowsOf: rowsOf, blocksOf: blocksOf, weeksOf: weeksOf,
    missing: missing, blank: blank, sortTicks: sortTicks, sheets: sheets };
})();
if (typeof module !== "undefined") module.exports = MyViews;
