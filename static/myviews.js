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

  // the weeks' words, the first word of the day names; none in a one-week school
  function weekWords(T) {
    return uniq(T.days.map(function (d) { return String(d).split(" "); })
      .filter(function (p) { return p.length > 1; }).map(function (p) { return p[0]; }));
  }

  // the indexes of the weeks to draw; a one-week school has only week 0
  function weeksOf(T, v) {
    var words = weekWords(T), chosen = words.indexOf(v.week);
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

  /* the view with its department changed. A name that has left the timetable goes with the added ones: there it is
     still listed as missing, while among the ticked it would empty the new department */
  function sortTicks(T, v, dept) {
    var here = new Set(names(T.teachers)), inside = new Set(deptTeachers(T, dept)), seen = new Set();
    var out = Object.assign({}, v, { dept: dept, teachers: [], added: [], levels: v.levels.slice(), classes: v.classes.slice() });
    ["teachers", "added"].forEach(function (from) {
      v[from].forEach(function (name) {
        if (seen.has(name)) return;
        seen.add(name);
        out[here.has(name) && (!dept || inside.has(name)) ? "teachers" : "added"].push(name);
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

  // ---- Drawing: the grid as HTML, from T, a view and the page's own functions. No page access. ----

  var NAMES = 92, LEAST = 11.5, ROW = 47;   // px: the names' column, the narrowest period, and a row's height (also in myviews.css)

  // the days of each week as [week][weekday] -> index in T.days
  function weekDays(T) {
    var words = weekWords(T), all = T.days.map(function (d, i) { return i; });
    if (!words.length) return [all];
    return words.map(function (w) { return all.filter(function (i) { return String(T.days[i]).split(" ")[0] === w; }); });
  }

  /* what the whole view draws, both weeks: its rows, each row's blocks with their start and end in minutes, and how many
     periods each weekday has, up to the last block on it in any week. Kept for the last choices, so that the week
     switch, a resize and each printed sheet do not work it out again */
  var kept = null;
  function plan(T, v, page) {
    var key = JSON.stringify([v.rows, v.dept, v.teachers, v.added, v.levels, v.classes]);
    if (kept && kept.T === T && kept.key === key) return kept;
    var rows = rowsOf(T, v), blocks = new Map(), lit = new Set(), weekday = new Map(), ends = [];
    weekDays(T).forEach(function (days) { days.forEach(function (d, i) { weekday.set(d, i); ends[i] = 3; }); });   // an empty day keeps room for its name
    rows.forEach(function (row) {
      blocks.set(row, blocksOf(T, v, row).filter(function (b) { return b.p != null; }).map(function (b) {   // null: outside the day's periods
        var at = b.a === undefined ? page.edge(b.p, b.n) : [b.a, b.b], end = Math.min(page.NP, b.p + b.n), i = weekday.get(b.d);
        while (end < page.NP && page.edge(end - 1, 1)[1] < at[1]) end++;
        ends[i] = Math.max(ends[i], end);
        if (b.on) lit.add(b.id);
        return Object.assign({}, b, { a: at[0], b: at[1] });
      }));
    });
    kept = { T: T, key: key, rows: rows, blocks: blocks, ends: ends, lessons: lit.size, periods: ends.reduce(function (a, b) { return a + b; }, 0) };
    return kept;
  }

  // the narrowest the grid may be on the screen
  function leastWidth(T, v, page) { return Math.ceil(NAMES + plan(T, v, page).periods * LEAST); }

  // a row's coloured blocks as [lane, lanes], and its height in px: more than two at once make it taller
  function litLanes(blocks, page) { return page.lanes(blocks.filter(function (b) { return b.on; })); }
  function rowHeight(lanes) {
    var most = Math.max.apply(null, [1].concat(Array.from(lanes.values(), function (l) { return l[1]; })));
    return most > 2 ? 20 * most : ROW;
  }

  function periods(b) { return b.n > 1 ? "periods " + b.p + " to " + (b.p + b.n - 1) : "period " + b.p; }

  // the full words of a block, for its title
  function title(b, page) {
    if (b.staff) return [b.main, page.clk(b.a) + "–" + page.clk(b.b), b.sub].filter(Boolean).join("\n");
    return b.rows.map(function (x) { return [x.subject, x.classes.join(", "), x.teachers.join(", "), x.room, x.note].filter(Boolean).join(" · "); })
      .concat(page.when(b.rows[0]) + " (" + periods(b) + ")").join("\n");
  }

  /* a block's words by its width in px: the main one always, the subject and the start time only when they fit whole. When
     "3A +2" does not fit side by side the "+2" has a line of its own, and what does not fit across at all, as in a single
     period, is written upwards. A teacher-only period's name may take several lines, in place of its room. one: there is
     room for one line only */
  function words(b, width, one, page) {
    var esc = page.esc, main = b.main, tight = main.length * 6 > width, h = "<b>" + esc(main) + "</b>", time = page.clk(b.a);
    if (one) return h;
    var longest = Math.max.apply(null, main.split(" ").map(function (w) { return w.length; }));
    var more = /^(.+)( \+\d+)$/.exec(main);
    if (tight && b.staff && longest * 5.4 > width) return '<b class="up"' + (longest > 9 ? ' style="font-size:' + Math.max(6.5, 80 / longest).toFixed(1).replace(".0", "") + 'px"' : "") + ">" + esc(main) + "</b>";   // a long word is written smaller, to stay whole
    if (tight && !b.staff && width < 17) return '<b class="up">' + esc(more ? more[1].slice(0, 8 - more[2].length) + more[2] : main) + "</b>";   // the name is cut, not how many more
    var two = tight && !b.staff && /^(.+) (\+\d+|groups)$/.exec(main);
    if (two) h = "<b>" + esc(two[1]) + "</b><small" + (two[2] === "groups" ? ' class="gr"' : "") + ">" + esc(two[2]) + "</small>";
    if (b.sub && !(b.staff && tight) && b.sub.length * 5.8 <= width) h += "<small>" + esc(b.sub) + "</small>";
    return time.length * 4.4 <= width ? h + '<small class="tm">' + time + "</small>" : h;
  }

  /* the grid at this width, a section for each week the view shows, with these rows of rowsOf(T, v): all of them on the
     screen, some on a printed sheet. The days are as wide on every sheet. "" when there is no row */
  function gridHTML(T, v, page, width, rows) {
    if (!rows.length) return "";
    var esc = page.esc, all = plan(T, v, page), fit = fits(T, v), weeks = weekDays(T), heads = weekWords(T), start = page.edge(0, 1)[0], codes = new Map();
    var cols = all.ends.map(function (n) { return (width - NAMES) * n / all.periods; });
    var last = all.ends.map(function (n) { return page.edge(n - 1, 1)[1]; });
    function pc(i, m) { return +((Math.min(last[i], Math.max(start, m)) - start) / (last[i] - start) * 100).toFixed(2); }
    function place(i, a, b) { return "left:" + pc(i, a) + "%;width:" + +(pc(i, b) - pc(i, a)).toFixed(2) + "%"; }
    function perDay(f) { return all.ends.map(function (n, i) { return '<div class="mv-d">' + f(i, n) + "</div>"; }).join(""); }
    var hours = perDay(function (i) {
      var h = "", px = cols[i] / (last[i] - start);
      for (var m = Math.ceil(start / 60) * 60; (last[i] - m) * px >= 14; m += 60) h += '<i style="left:' + pc(i, m) + '%">' + page.clk(m).split(".")[0] + "</i>";
      return h;
    });
    var numbers = perDay(function (i, n) {
      var h = "";
      for (var p = 0; p < n; p++) h += '<i style="' + place(i, page.edge(p, 1)[0], page.edge(p, 1)[1]) + '">' + p + "</i>";
      return h;
    });
    // the breaks as the page's own views find them: a class's from its own day, a teacher's from the levels they teach
    function codesOf(row, blocks) {
      if (v.rows === "class") return page.classView(row).codes;
      var levels = uniq([].concat.apply([], blocks.map(function (b) { return b.rows.map(function (x) { return x.level; }); }))).sort(), key = levels.join("\n");
      if (!codes.has(key)) codes.set(key, page.codesFor(levels));
      return codes.get(key);
    }
    function block(b, i, lane) {
      var one = lane && lane[1] > 1, w = cols[i] * (b.b - b.a) / (last[i] - start), say = ' title="' + esc(title(b, page)) + '"';
      var css = "left:" + pc(i, b.a) + "%;width:calc(" + +(pc(i, b.b) - pc(i, b.a)).toFixed(2) + "% - 1px)";
      if (one) css += ";top:calc(" + +(lane[0] / lane[1] * 100).toFixed(2) + "% + 1px);height:calc(" + +(100 / lane[1]).toFixed(2) + "% - 2px)";
      if (b.staff) return '<div class="mv-x pale staff" style="' + css + '"' + say + ">" + words(b, w, one, page) + "</div>";
      if (b.on) { var pal = page.pal(page.colorOf(b.rows.filter(fit)[0].subject)); css += ";--t:#" + pal[0] + ";--a:#" + pal[1]; }
      return '<button type="button" class="mv-x' + (b.on ? "" : " pale") + '" data-mv="lesson" data-n="' + b.id + '" style="' + css + '"' + say + ">" + words(b, w, one, page) + "</button>";
    }
    var drawn = rows.map(function (row) {
      var blocks = all.blocks.get(row) || [], lanes = litLanes(blocks, page), high = rowHeight(lanes), of = { codes: codesOf(row, blocks), cells: blocks };
      return function (days) {
        return '<div class="mv-r"' + (high !== ROW ? ' style="--mv-h:' + high + 'px"' : "") + '><div class="mv-nm" title="' + esc(row) + '"><span>' + esc(row) + "</span></div>" + perDay(function (i) {
          if (days[i] === undefined) return "";
          return page.bandsOf(of, days[i]).map(function (x) { return '<div class="mv-bk" style="' + place(i, x.a, x.b) + '"></div>'; }).join("") +
            blocks.filter(function (b) { return b.d === days[i]; }).map(function (b) { return block(b, i, lanes.get(b)); }).join("");
        }) + "</div>";
      };
    });
    var size = ' style="width:' + width + "px;--mv-c:" + NAMES + "px " + cols.map(function (c) { return c.toFixed(2) + "px"; }).join(" ") + '"';
    return weeksOf(T, v).map(function (w) {
      var days = weeks[w], name = heads.length ? heads[w] + " week" : "Week";
      return '<section class="mv-wk" aria-label="' + esc(name) + '"><div class="mv-top"><div' + size + '><div class="mv-r mv-hd"><div class="mv-nm">' + esc(name) + "</div>" +
        all.ends.map(function (n, i) { return '<div class="mv-d">' + esc(days[i] === undefined ? "" : String(T.days[days[i]]).split(" ").pop()) + "</div>"; }).join("") +
        '</div><div class="mv-r mv-time"><div class="mv-nm">Time</div>' + hours + '</div><div class="mv-r mv-per"><div class="mv-nm">Period</div>' + numbers + "</div></div></div>" +
        '<div class="mv-rows"><div' + size + ">" + drawn.map(function (f) { return f(days); }).join("") + "</div></div></section>";
    }).join("");
  }

  // what is drawn, in words
  function countLine(T, v, page) {
    var all = plan(T, v, page), weeks = weekWords(T).length;
    function many(k, one, more) { return k + " " + (k === 1 ? one : more); }
    return (v.rows === "class" ? many(all.rows.length, "class", "classes") : many(all.rows.length, "teacher", "teachers")) + " · " + many(all.lessons, "lesson", "lessons") +
      " over the " + (weeks < 2 ? "week" : weeks === 2 ? "two weeks" : weeks + " weeks") + ". Grey: a lesson outside your choices.";
  }

  /* the view on paper: at most 17 rows and one week a sheet, "" when there is no row. A sheet is drawn as wide as the days need
     and then made smaller as a whole, all of them by the same amount, to fit A4 landscape within its margins: a start time fits
     its block as it does on the screen */
  var PAPER = [1062, 730], HEADS = 108, MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");   // px: 281 mm by a little under 194, and all that is above a sheet's first row
  function printHTML(T, v, page, today) {
    var esc = page.esc, all = plan(T, v, page), parts = sheets(all.rows, 17), heads = weekWords(T);
    var tallest = Math.max.apply(null, parts.map(function (rows) {
      return rows.reduce(function (sum, row) { return sum + rowHeight(litLanes(all.blocks.get(row), page)) + 1; }, HEADS);
    }));
    var scale = Math.floor(Math.min(1, PAPER[0] / leastWidth(T, v, page), PAPER[1] / tallest) * 1e4) / 1e4, width = Math.floor(PAPER[0] / scale);
    var day = "Printed " + today.getDate() + " " + MONTHS[today.getMonth()] + " " + today.getFullYear();
    return weeksOf(T, v).map(function (w) {
      var one = heads.length ? Object.assign({}, v, { week: heads[w] }) : v;
      return parts.map(function (rows) {
        return '<section class="mv-sheet"><div style="width:' + width + "px;transform:scale(" + scale + ')"><div class="mv-ph"><b>' + esc(v.name) + "</b> " + (heads.length ? "<b>" + esc(heads[w]) + " week</b> " : "") +
          "<span>" + day + '</span></div><p class="count mv-count">' + countLine(T, v, page) + "</p>" + gridHTML(T, one, page, width, rows) + "</div></section>";
      }).join("");
    }).join("");
  }

  // ---- The tab. ----

  var API = "/api/timetable/views", MOST = 4, PATIENCE = 25000;   // ms a call may wait for its answer
  var UNSAVED = "Your change is not saved. Sign in again or try once more.";
  var CHANGED = "Your views were changed somewhere else, so they were read again. Your last change is not saved.";
  /* the head's views, read once and kept while the page is open. Nothing is drawn that could change a view, and nothing is
     saved, before views is a list: a list that was never read must not be saved over the one that is kept. stamp: the server's,
     of the list as it was read or last saved. lost: the lists sent since then with no word that they were kept */
  function fresh() { return { views: null, own: [], stamp: "", lost: [], cur: 0, failed: false, asked: false, note: "", out: false, waiting: false, open: "", items: [], sure: false }; }
  var st = fresh();
  var root = null, page = null, T = null, width = 0;

  function $(sel) { return root.querySelector(sel); }
  function on() { return st.views[st.cur]; }

  /* nothing of the views is held or shown any more: they may be another person's by now. An answer to a call made before this is
     for an st that has gone, and is left alone */
  function forget() { st = fresh(); root.innerHTML = ""; emptyPaper(); }

  // -> the answer's views and all when it is one, else {why: the server's sentence for a refused view, or "", changed: not the list that was read}
  function ask(method, body) {
    var stop = new AbortController(), o = { method: method, credentials: "same-origin", cache: "no-store", signal: stop.signal };
    var late = setTimeout(function () { stop.abort(); }, PATIENCE);   // a save that is never answered would hold back every later one
    if (body) { o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(body); }
    return fetch(API, o).then(function (r) {
      return r.json().then(function (j) {
        if (r.status === 200 && j && Array.isArray(j.views)) return j;
        return { why: r.status === 400 && j && j.error || "", changed: r.status === 409 };
      });
    }).catch(function () { return { why: "" }; }).then(function (j) { clearTimeout(late); return j; });
  }

  /* at: the name of the view to show, the first when there is none. was: what was held when a save was refused. When the same person's
     list is now one that was sent and never answered, the change was this page's own: what was held goes on from there */
  function load(at, was) {
    var now = st, mine = false;
    st.asked = true; st.failed = false;
    draw();
    ask("GET").then(function (j) {
      if (st !== now) return;
      if (j.views) {
        mine = !!was && person(was.stamp) === person(j.stamp) && was.lost.indexOf(asText(j.views)) >= 0;
        st.views = mine ? was.views : j.views; st.own = j.depts || []; st.stamp = j.stamp;
        st.cur = mine ? was.cur : Math.max(0, names(st.views).indexOf(at));
        if (mine) st.note = "";
      } else st.failed = true;
      if (document.body.contains(root)) draw();   // not when another tab is open by now
      if (mine) save();
    });
  }
  function person(stamp) { return String(stamp).split("-")[0]; }
  function asText(views) { return JSON.stringify(views, ["name", "dept", "rows", "week", "teachers", "added", "levels", "classes"]); }   // the same for the same views, whatever the order of their keys
  function shown() { return st.views && st.views.length ? on().name : ""; }

  // one save at a time; a change made while one is out waits, and what is sent then is the views as they are by then
  function save() {
    if (st.out) { st.waiting = true; return; }
    var now = st, sent = asText(st.views);
    st.out = true; st.waiting = false;
    ask("PUT", { views: st.views, stamp: st.stamp }).then(function (j) {
      if (st !== now) return;
      if (j.changed) { var at = shown(); forget(); st.note = CHANGED; load(at, now); return; }
      if (j.views) { st.stamp = j.stamp; st.lost = []; } else st.lost.push(sent);
      st.out = false; st.note = j.views ? "" : j.why || UNSAVED;
      say();
      if (st.waiting) save();
    });
  }
  function say() { if ($(".mv-say")) $(".mv-say").textContent = st.note; }

  function show(box, given) {
    page = given; T = given.T; st.open = ""; st.sure = false;
    box.innerHTML = '<div class="card mv"></div>';
    root = box.querySelector(".mv");
    root.addEventListener("click", clicked);
    root.addEventListener("change", changed);
    root.addEventListener("input", function (e) { if (e.target.matches(".mv-find")) find(e.target.value); });
    root.addEventListener("scroll", scrolled, true);
    listen();
    if (st.asked) draw(); else load();
  }

  var listening = false;
  function listen() {   // once, for as long as the page is open: root is always the last one drawn
    if (listening) return;
    listening = true;
    document.addEventListener("click", function (e) { if (st.open && !$('[data-field="' + st.open + '"]').contains(e.target)) shut(); });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (st.open) { var b = button(st.open); shut(); b.focus(); } else if (st.sure) keep();
    });
    window.addEventListener("pageshow", function (e) {   // Back to a page the browser kept: someone else may have signed in since
      if (!e.persisted) return;
      var at = shown(); forget();
      if (document.body.contains(root)) load(at);
    });
    window.addEventListener("beforeprint", fillPaper);
    window.addEventListener("afterprint", emptyPaper);
    var wait = 0;
    window.addEventListener("resize", function () {
      clearTimeout(wait);
      wait = setTimeout(function () { if (document.body.contains(root) && $(".mv-grid")) { under(); if ($(".mv-grid").clientWidth !== width) drawGrid(); } }, 120);
    });
  }

  /* what is printed from this tab, by the button or by the browser's own Print: a box of the sheets at the end of the page, there only
     while it prints. The page's size and what is hidden are a style inside the box, so they go with it and no other tab's printing
     changes. A later @page takes the place of the page's own in every browser that knows @page; a named page needs a newer one. The
     page's body is as high as the window, which Safari would print as one more, empty, page */
  function fillPaper() {
    emptyPaper();
    if (!document.body.contains(root) || !st.views || !st.views.length) return;
    var h = printHTML(T, on(), page, new Date());
    if (!h) return;
    var box = document.createElement("div");
    box.className = "mv mv-print";
    box.innerHTML = "<style>@media print{@page{size:A4 landscape;margin:8mm}body{min-height:0!important}body>:not(.mv-print){display:none!important}}</style>" + h;
    document.body.appendChild(box);
  }
  function emptyPaper() { var box = document.querySelector(".mv-print"); if (box) box.remove(); }

  // how far down the week's headings stop: under what the page keeps at the top, which is less on a narrow screen
  function under() {
    var head = document.querySelector("header.top");
    root.style.setProperty("--mv-top", (getComputedStyle(head).position === "sticky" ? head.offsetHeight : 0) + "px");
  }

  function draw() {
    var h = "<h1>My views</h1>";
    if (!st.views) {
      h += st.failed ? '<p class="badline">Your views could not be read. Sign in again or try once more.</p><button type="button" class="btn" data-mv="again">Try again</button>'
        : '<p class="count">Loading your views…</p>';
      root.innerHTML = h; return;
    }
    h += '<div class="mv-tabs"></div><p class="mv-say badline" role="status"></p>';
    h += st.views.length ? '<div class="mv-bar"></div><div class="mv-grid"></div>' : '<p class="mv-first">Choose the teachers, classes or levels you want to see on one page.</p>';
    root.innerHTML = h;
    drawTabs(); say();
    if (st.views.length) { under(); drawBar(); drawGrid(); }
  }

  function drawTabs() {
    $(".mv-tabs").innerHTML = st.views.map(function (v, i) { return '<button type="button" data-mv="view" data-n="' + i + '" aria-pressed="' + (i === st.cur) + '">' + page.esc(v.name) + "</button>"; }).join("") +
      (st.views.length < MOST ? '<button type="button" data-mv="new">+ New view</button>' : "");
  }

  function field(name, label, inner) { return '<div class="mv-f" data-field="' + name + '"><span id="mv-l-' + name + '">' + label + "</span>" + inner + "</div>"; }
  function seg(name, label, choices, now) {
    return field(name, label, '<div class="mv-seg" role="group" aria-labelledby="mv-l-' + name + '">' + choices.map(function (c) {
      return '<button type="button" data-mv="' + name + '" data-n="' + page.esc(c[0]) + '" aria-pressed="' + (c[0] === now) + '">' + page.esc(c[1]) + "</button>";
    }).join("") + "</div>");
  }
  function list(name, label) {
    return field(name, label, '<button type="button" id="mv-b-' + name + '" data-mv="pop" data-n="' + name + '" aria-expanded="false" aria-labelledby="mv-l-' + name + " mv-b-" + name + '"></button>');
  }

  function drawBar() {
    var v = on(), esc = page.esc, ds = depts(T), weeks = weekWords(T);
    if (v.dept && ds.indexOf(v.dept) < 0) ds.push(v.dept);
    $(".mv-bar").innerHTML = '<label class="mv-f">View name<input class="mv-name" maxlength="30" size="17" autocomplete="off" value="' + esc(v.name) + '"></label>' +
      (ds.length ? '<label class="mv-f">Department<select class="mv-dept"><option value="">Whole school</option>' + ds.map(function (d) {
        return '<option value="' + esc(d) + '"' + (d === v.dept ? " selected" : "") + ">" + esc(d) + (missing(T, v).dept && d === v.dept ? " (not on this timetable)" : "") + "</option>";
      }).join("") + "</select></label>" : "") +
      seg("rows", "One row for each", [["teacher", "Teacher"], ["class", "Class"]], v.rows) +
      (weeks.length > 1 ? seg("week", "Week", [["", "Both"]].concat(weeks.map(function (w) { return [w, w]; })), weeks.indexOf(v.week) < 0 ? "" : v.week) : "") +
      list("teachers", "Teachers") + list("levels", "Levels") + list("classes", "Classes") +
      '<div class="mv-f"><button type="button" data-mv="print">Print or save as PDF</button></div><div class="mv-f mv-del"></div>';
    drawDelete(); sayLists();
  }
  function drawDelete() {
    $(".mv-del").innerHTML = st.sure ? '<span>Delete this view?</span><button type="button" data-mv="yes">Delete</button><button type="button" data-mv="keep">Keep</button>'
      : '<button type="button" data-mv="del">Delete view</button>';
  }
  function button(name) { return $("#mv-b-" + name); }

  // what the three list buttons say
  function sayLists() {
    var v = on();
    function some(list) { return list.length ? list.length < 3 ? list.join(", ") : list.length + " chosen" : "All"; }
    var t = v.teachers.length ? v.teachers.length + " chosen" : v.dept ? "All of " + v.dept : "Everyone";
    if (v.dept && v.added.length) t += " + " + v.added.length + " added";
    [["teachers", t], ["levels", some(v.levels)], ["classes", some(v.classes)]].forEach(function (x) { button(x[0]).textContent = x[1] + " ▾"; });
  }

  function drawGrid() {
    var v = on(), box = $(".mv-grid"), was = $(".mv-rows"), left = was ? was.scrollLeft : 0, all = plan(T, v, page), n = all.rows.length;
    $('[data-mv="print"]').disabled = !n;
    if (!n) { box.innerHTML = '<div class="empty">No lesson fits these choices.</div>'; width = box.clientWidth; return; }
    for (var go = 0; go < 2; go++) {   // again when the grid itself brought a scroll bar that took some of the room
      width = box.clientWidth;
      box.innerHTML = '<p class="count mv-count">' + countLine(T, v, page) + "</p>" + gridHTML(T, v, page, Math.max(width, leastWidth(T, v, page)), all.rows);
      if (box.clientWidth === width) break;
    }
    if (left) lineUp(left);
  }

  // the headings and both weeks move sideways together
  function lineUp(left) { root.querySelectorAll(".mv-top, .mv-rows").forEach(function (e) { if (e.scrollLeft !== left) e.scrollLeft = left; }); }
  function scrolled(e) { if (e.target.matches && e.target.matches(".mv-top, .mv-rows")) lineUp(e.target.scrollLeft); }

  // ---- the three lists ----

  /* what a list offers, as headings with their names. to: the view's list a tick goes in. Each name is ticked, unticked and
     found by its place in st.items, never by its text */
  function sections(name) {
    var v = on(), gone = missing(T, v), out = [];
    function add(head, note, list, to) { if (list.length) out.push({ head: head, note: note, names: list, to: to }); }
    if (name === "teachers") {
      var inside = new Set(v.dept ? deptTeachers(T, v.dept) : []), groups = new Map();
      if (v.dept) add(v.dept, "", Array.from(inside).sort(byName), "teachers");
      T.teachers.forEach(function (t) {
        if (inside.has(t.name)) return;
        if (!groups.has(t.dept || "")) groups.set(t.dept || "", []);
        groups.get(t.dept || "").push(t.name);
      });
      Array.from(groups.keys()).sort(function (a, b) { return !a - !b || byName(a, b); }).forEach(function (d) {
        add(d || "Other", v.dept ? " (tick to add)" : "", groups.get(d).sort(byName), v.dept ? "added" : "teachers");
      });
      add("Not on this timetable", "", gone.teachers, "teachers");
      add("Not on this timetable", "", gone.added, "added");
      if (gone.teachers.length && gone.added.length) out[out.length - 1].head = "";
      return out;
    }
    add("", "", name === "levels" ? T.levels : names(T.classes.filter(function (c) { return !v.levels.length || v.levels.indexOf(c.level) >= 0; })), name);
    add("Not on this timetable", "", gone[name], name);
    return out;
  }
  function byName(a, b) { return a.localeCompare(b); }

  function openList(name) {
    var v = on(), esc = page.esc, ticked = new Set(name === "teachers" ? v.teachers.concat(v.added) : v[name]);
    shut();
    st.open = name; st.items = [];
    var h = name === "teachers" ? '<input type="search" class="mv-find" placeholder="Find a teacher" aria-label="Find a teacher" autocomplete="off">' : "";
    sections(name).forEach(function (s) {
      h += "<section>" + (s.head ? "<h4>" + esc(s.head) + (s.note ? "<small>" + s.note + "</small>" : "") + "</h4>" : "") + s.names.map(function (n) {
        st.items.push({ name: n, to: s.to });
        return '<label><input type="checkbox" data-n="' + (st.items.length - 1) + '"' + (ticked.has(n) ? " checked" : "") + ">" + esc(n) + "</label>";
      }).join("") + "</section>";
    });
    var box = document.createElement("div");
    box.className = "mv-pop"; box.innerHTML = h + (name === "teachers" ? '<p class="mv-none count" hidden>Nothing matches.</p>' : "");
    $('[data-field="' + name + '"]').appendChild(box);
    button(name).setAttribute("aria-expanded", "true");
    var over = box.getBoundingClientRect().right - (document.documentElement.clientWidth - 8);   // a list by the right edge moves in from it
    if (over > 0) box.style.left = -over + "px";
  }
  function shut() {
    if (!st.open) return;
    button(st.open).setAttribute("aria-expanded", "false");
    $(".mv-pop").remove();
    st.open = "";
  }
  function find(text) {
    var q = text.trim().toLowerCase(), any = false;
    root.querySelectorAll(".mv-pop section").forEach(function (s) {
      var shown = false;
      s.querySelectorAll("label").forEach(function (l) {
        l.hidden = st.items[+l.querySelector("input").dataset.n].name.toLowerCase().indexOf(q) < 0;
        shown = shown || !l.hidden;
      });
      s.hidden = !shown; any = any || shown;
    });
    $(".mv-none").hidden = any;
  }
  function tick(item, checked) {
    var v = on(), from = item.to === "teachers" || item.to === "added" ? ["teachers", "added"] : [item.to];
    from.forEach(function (k) { v[k] = v[k].filter(function (n) { return n !== item.name; }); });
    if (checked) v[item.to].push(item.name);
    if (item.to === "levels" && v.levels.length) {   // a class of a level that is not chosen could only empty the view
      var level = new Map(T.classes.map(function (c) { return [c.name, c.level]; }));
      v.classes = v.classes.filter(function (c) { return !level.has(c) || v.levels.indexOf(level.get(c)) >= 0; });
    }
    choice();
  }

  // ---- what is pressed ----

  function choice() { sayLists(); drawGrid(); save(); }   // a view's choices have changed
  function press(name, now) { root.querySelectorAll('[data-mv="' + name + '"]').forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.n === now)); }); }
  function keep() { st.sure = false; drawDelete(); $('[data-mv="del"]').focus(); }
  function openView(i) { st.cur = i; st.open = ""; st.sure = false; draw(); var b = $('[data-mv="view"][aria-pressed="true"]') || $('[data-mv="new"]'); b.focus(); }

  function clicked(e) {
    var b = e.target.closest("[data-mv]");
    if (!b) return;
    var act = b.dataset.mv, n = b.dataset.n;
    if (act === "lesson") {
      var x = T.lessons.find(function (l) { return l.id === +n; });
      page.lessonDialog(x.id, periods(x));
    } else if (act === "pop") { if (st.open === n) shut(); else openList(n); }
    else if (act === "view") openView(+n);
    else if (act === "new") {
      var used = names(st.views), k = 1;
      while (used.indexOf("View " + k) >= 0) k++;
      st.views.push(blank(T, st.own, k));
      openView(st.views.length - 1); save();
    }
    else if (act === "rows") { on().rows = n; press(act, n); choice(); }
    else if (act === "week") { on().week = n; press(act, n); choice(); }
    else if (act === "print") window.print();
    else if (act === "del") { st.sure = true; drawDelete(); $('[data-mv="keep"]').focus(); }
    else if (act === "keep") keep();
    else if (act === "yes") { st.views.splice(st.cur, 1); openView(Math.max(0, Math.min(st.cur, st.views.length - 1))); save(); }
    else if (act === "again") load();
  }

  function changed(e) {
    if (!st.views) return;   // a box that is left as it is taken off the page
    var t = e.target, v = on();
    if (t.matches(".mv-name")) {
      var name = t.value.trim() || v.name;
      t.value = name;
      if (name === v.name) return;
      v.name = name; $('[data-mv="view"][aria-pressed="true"]').textContent = name; save();
    } else if (t.matches(".mv-dept")) { shut(); st.views[st.cur] = sortTicks(T, v, t.value); choice(); }   // an open Teachers list ticks for the old department
    else if (t.closest(".mv-pop") && t.dataset.n !== undefined) tick(st.items[+t.dataset.n], t.checked);
  }

  return { show: show, gridHTML: gridHTML, printHTML: printHTML, depts: depts, deptTeachers: deptTeachers, fits: fits, rowsOf: rowsOf, blocksOf: blocksOf, weeksOf: weeksOf,
    missing: missing, blank: blank, sortTicks: sortTicks, sheets: sheets };
})();
if (typeof module !== "undefined") module.exports = MyViews;
