/* AdminView: pure helpers for the admin page's Staff and Ways in tabs. No document, no window:
   functions over the plain objects GET /api/admin/people and /api/admin/ways send, so Node can test them.
   Every check that matters is the server's; these only decide what the page shows. */
var AdminView = (function () {
  "use strict";

  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var ON_TIMETABLE = " is on the published timetable, so they cannot be removed: they would come straight back. Switch them off instead.";
  var SELF = "You cannot remove yourself.";

  function day(iso) {
    var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(iso || "");
    return m ? (+m[3]) + " " + MONTHS[+m[2] - 1] + " " + m[1] : String(iso || "");
  }

  // a date box's value that is a whole date: Chrome fires "change" while a year is still being typed ("0002-12-31")
  function wholeDay(v) {
    var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(typeof v === "string" ? v : "");
    if (!m || +m[1] < 2000) return false;
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
  }

  function extras(p) { return (p && p.extras) || {}; }

  // the chips of the Committees column, in this order (Timetable options last); a passed exams or events day still shows (the page always has)
  function committees(p) {
    var x = extras(p), out = [];
    if (x.timetable) out.push({ key: "timetable", text: "Timetable committee" });
    if (x.relief) out.push({ key: "relief", text: "Relief team" });
    if (x.exams) out.push({ key: "exams", text: "Exam committee · to " + day(x.exams) });
    if (x.events) out.push({ key: "events", text: "Events committee · to " + day(x.events) });
    if (x.admin) out.push({ key: "admin", text: "Admin" });
    if (x.options) out.push({ key: "options", text: "Timetable options" });
    return out;
  }

  // committee: "", "timetable", "relief", "exams", "events", "admin", "none" (none of the four committees) or "off"
  function committeeOk(p, c, here) {   // here: the names an officer can be (not switched off); one who left counts as none
    if (c === "noro") return !p.off && (!p.ro || !here[p.ro]);
    var x = extras(p);
    if (!c) return true;
    if (c === "off") return !!p.off;
    if (c === "none") return !x.timetable && !x.relief && !x.exams && !x.events;
    return !!x[c];
  }

  function shown(people, f) {
    f = f || {};
    var q = String(f.q || "").trim().toLowerCase(), here = Object.create(null);
    (people || []).forEach(function (p) { if (!p.off) here[p.name] = true; });
    return (people || []).filter(function (p) {
      return (!q || String(p.name).toLowerCase().indexOf(q) !== -1) && (!f.role || p.group === f.role) &&
        (!f.category || (f.category === "none" ? p.group === "executive" && !p.category : p.category === f.category)) &&
        (!f.dept || (p.depts || []).indexOf(f.dept) !== -1) && committeeOk(p, f.committee, here);
    });
  }

  // the reporting officer to set for every ticked person
  function officerFor(people, chosen) {
    return '<select data-bro="1"><option value="">Choose someone</option>' + (people || []).filter(function (x) { return !x.off; }).map(function (x) { return x.name; }).sort(compare).map(function (n) {
      return '<option value="' + escOf(n) + '"' + (n === chosen ? " selected" : "") + ">" + escOf(n) + "</option>"; }).join("") + "</select>";
  }

  // the reporting officer on a person's panel: a list of the staff, and their last request's officer to accept when none is set
  function officer(p, people) {
    var here = (people || []).filter(function (x) { return x.name !== p.name && !x.off; }).map(function (x) { return x.name; }).sort(compare);
    var gone = !!p.ro && here.indexOf(p.ro) === -1;
    var h = '<select id="pro" data-pro="1"><option value="">None set</option>' + here.map(function (n) {
      return '<option value="' + escOf(n) + '"' + (n === p.ro ? " selected" : "") + ">" + escOf(n) + "</option>"; }).join("") + "</select>";
    if (gone) h += '<div class="w" role="status">' + escOf(p.ro) + " is no longer on the staff list or is switched off. Choose someone else.</div>";
    if ((!p.ro || gone) && p.ro_was && here.indexOf(p.ro_was) !== -1) h += '<div style="margin-top:4px"><button type="button" class="small" data-act="useofficer">Use ' + escOf(p.ro_was) + ", from their last request</button></div>";
    return h;
  }

  // the timetable's sentence wins over "yourself": the server checks in that order too
  function canRemove(p, me) {
    if (!p.staff_only) return { ok: false, why: p.name + ON_TIMETABLE };
    if (p.name === me) return { ok: false, why: SELF };
    return { ok: true, why: "" };
  }

  function noPassword(p) {
    var strong = (p.gives || []).some(function (g) { return g && g.strong; });
    return strong && !p.strong ? "The lines marked ✱ need a password account. " + p.name + " has none yet." : "";
  }

  /* ---- the Ways in tab */
  var SHARED_NAMES = { committee: "Shared committee code", head: "Shared heads' code", teacher: "Shared teacher code", student: "Shared student code" };
  var USERNAME_SLIPS = { act: "menu", kind: "uslips", text: "Print username slips" };

  function escOf(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
  function count(n) { return String(+n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }   /* 1284 -> "1,284" */

  // t in seconds since 1970 -> "Off since 26 Nov 2026", the day where the page is open
  function offSince(t) {
    var d = new Date(t * 1000);
    return "Off since " + d.getDate() + " " + MONTHS[d.getMonth()] + " " + d.getFullYear();
  }

  function staffOffAsk(waiting) {
    var first = "Staff codes stop working at once, on every device. ";
    if (!waiting) return first + "Every staff member has chosen their own password.";
    return first + count(waiting) + " staff " + (waiting === 1 ? "has" : "have") + " not signed in with a password yet: they will need their slip.";
  }

  /* the table's rows, in order: {name, bold, state, cls ("" plain, "on" green, "stillon", "w" grey), buttons [{act, text, cls, code?, off?}]} */
  function waysRows(w) {
    var on = w.personal_codes ? "On" : "Off", sc = w.staff_codes || {}, staffOff = sc.off != null, students = +w.students || 0;
    var rows = [
      { name: "Student codes", bold: true, state: on + " · " + count(students) + (students === 1 ? " student" : " students"), cls: "",
        buttons: [{ act: "slipsstu", text: "Print slips", cls: "small" }] },
      staffOff
        ? { name: "Staff codes", bold: true, state: offSince(sc.off), cls: "on", buttons: [{ act: "staffcodes", text: "Turn on", cls: "small", off: false }] }
        : { name: "Staff codes", bold: true, state: on + " · " + count(sc.waiting) + " staff without a password yet", cls: "",
            buttons: [{ act: "slipsall", text: "Print code slips", cls: "small" }, { act: "staffask", text: "Turn off", cls: "small danger" }] },
      { name: "Username and password", bold: true, state: (w.secret_key ? "On" : "Off") + " · " + count(w.staff_chosen) + " of " + count(w.staff) + " staff", cls: "",
        buttons: [{ act: "mkslips", text: "Make accounts and print slips", cls: "small" }] },
      { name: "Recovery code", bold: true, state: w.recovery_set ? "Set in Railway variables" : w.recovery_short ? "Too short: recovery is off" : "Not set", cls: "", buttons: [] }];
    (w.shared || []).forEach(function (r) {
      var off = r.off != null;
      rows.push({ name: SHARED_NAMES[r.code] || r.code, bold: false,
        state: !r.set ? "Not set" : off ? offSince(r.off) : "Still on · used " + r.used_week + (r.used_week === 1 ? " time" : " times") + " this week",
        cls: !r.set ? "w" : off ? "on" : "stillon",
        buttons: !r.set ? [] : [off ? { act: "shared", text: "Turn on", cls: "small", code: r.code, off: false } : { act: "shared", text: "Turn off", cls: "small danger", code: r.code, off: true }] });
    });
    return rows;
  }

  /* under the table: whether teachers see the whole published timetable -> {name, state, cls, note, button} */
  function wholeRow(w) {
    var on = w.teachers_whole != null, codes = (w.staff_codes || {}).off == null;
    return { name: "Teachers see the whole timetable", state: on ? "On" : "Off", cls: on ? "on" : "",
      note: (codes ? "Staff codes are still on, so every teacher sees the whole timetable now. This switch counts once you turn staff codes off. " : "")
        + (on ? "Teachers can open every class, teacher, room and student, Who's free, and all exam duties. "
          : codes ? "While it is off, teachers will then see only their own timetable, the classes, and their own exam duties. "
            : "Teachers see only their own timetable, the classes, and their own exam duties. ")
        + "The load (periods a cycle, allowance, most in a day) shows only to school leaders, HODs, SHs and the timetable committee.",
      button: { act: "whole", text: on ? "Turn off" : "Turn on", cls: "small", off: on } };
  }

  // the slip buttons of the dark bar: relief code slips only while staff codes are on (the server refuses them once off)
  function barSlips(staffOff) {
    return staffOff ? [USERNAME_SLIPS] : [{ act: "slips", text: "Print their code slips" }, USERNAME_SLIPS];
  }

  function slipsSaved(n) {
    return "Sign-in slips for " + count(n) + " staff are saved: sign-in slips.pdf to print, and sign-in slips.csv for a mail merge.";
  }

  /* ---- the Students tab: the list (IDs and classes) with the names read from the hub, in memory only */
  var NO_NAME = "no name in the hub";
  var collator = typeof Intl !== "undefined" ? new Intl.Collator(undefined, { sensitivity: "accent", numeric: true }) : null;
  function compare(a, b) { return collator ? collator.compare(a, b) : a < b ? -1 : a > b ? 1 : 0; }

  /* {named, rows: [{id, name, class}]}. named: the Name column is shown (the hub has been read); name is "" for an ID the hub lacks.
     Sorted by name (ties by ID, students without a name after them, by ID); by ID when no names are read. q filters on ID, name and class */
  function studentRows(list, names, ready, q) {
    var named = !!ready, want = String(q || "").trim().toLowerCase(), has = Object.prototype.hasOwnProperty;
    var rows = (list || []).map(function (s) {
      var id = String(s.id == null ? "" : s.id).trim();
      return { id: id, name: named && names && has.call(names, id) && typeof names[id] === "string" ? names[id] : "", "class": s["class"] };
    }).filter(function (r) { return !want || (r.id + " " + r.name + " " + (r["class"] == null ? "" : r["class"])).toLowerCase().indexOf(want) !== -1; });
    rows.sort(function (a, b) {
      if (named && !a.name !== !b.name) return a.name ? -1 : 1;
      return (named && a.name ? compare(a.name, b.name) : 0) || compare(a.id, b.id);
    });
    return { named: named, rows: rows };
  }

  /* ---- the Settings tab's "Student names" card: what GET /api/admin/student-names says, in words. Nothing here ever holds the hub's address, the key or a name */
  var NAMES_OFF = "Student names are not set up. The site shows Student IDs until this is done.";
  var NAMES_STEPS = [
    "Names come from the school's hub, where every student has an account. A student's hub username must be their Student ID on the Students step.",
    "In the hub's Railway service, set TIMETABLE_APP_KEY to a long made-up key (24 characters or more), then press Deploy.",
    "In this site's Railway service, add the variables HUB_API_URL (the hub API's address) and HUB_API_KEY (the same key), then press Deploy.",
    "Come back to this page: this card says how many names were read."
  ];
  var NAMES_CLEANING = "Old saved copies are being cleaned of names.";
  var NAMES_NOT_LISTED = "The final check for left-over names could not be run.";
  function num(n) { return typeof n === "number" && isFinite(n) ? n : 0; }
  /* d: the server's answer (null: not read yet); when: the read time as the page writes it. -> {off, steps, lines: [{text, bad}], clean: {lines: [text], left: [path]} | null} */
  function namesCard(d, when) {
    var out = { off: null, steps: null, lines: [], clean: null };
    if (!d) return out;
    var c = d.clean;
    if (c && typeof c === "object") {
      if (c.state === "running" || c.state === "listing") out.clean = { lines: [NAMES_CLEANING], left: [] };
      else if (c.state === "done") out.clean = { lines: ["Old saved copies were cleaned of names on " + c.at + ": " + num(c.changed) + " files changed."].concat(c.listed === false ? [NAMES_NOT_LISTED] : []),
                                                 left: Array.isArray(c.left) ? c.left.filter(function (x) { return typeof x === "string"; }) : [] };
    }
    if (!d.set_up) { out.off = NAMES_OFF; out.steps = NAMES_STEPS; return out; }
    var names = num(d.names);
    if (d.read_at_ts || d.read_at) out.lines.push({ text: names.toLocaleString("en-US") + " names read from the hub at " + when + "." });
    else if (!d.error) out.lines.push({ text: "No names have been read yet. Press Read again now." });
    if (d.read_at && names === 0 && !d.error) out.lines.push({ text: "No names were read. Check that the hub has active students.", bad: true });
    if (num(d.missing)) out.lines.push({ text: num(d.missing) + " students on the site have no name in the hub." });
    if (num(d.twice)) out.lines.push({ text: num(d.twice) + " Student IDs are in the hub twice; the first is used." });
    if (num(d.no_id)) out.lines.push({ text: num(d.no_id) + " students in the hub have no Student ID." });
    if (d.error) out.lines.push({ text: String(d.error), bad: true });
    return out;
  }

  return { namesCard: namesCard, NAMES_OFF: NAMES_OFF, NAMES_STEPS: NAMES_STEPS, studentRows: studentRows, NO_NAME: NO_NAME, day: day, wholeDay: wholeDay, committees: committees, shown: shown, officer: officer, officerFor: officerFor, canRemove: canRemove, noPassword: noPassword,
           SHARED_NAMES: SHARED_NAMES, offSince: offSince, staffOffAsk: staffOffAsk, waysRows: waysRows, wholeRow: wholeRow, barSlips: barSlips, slipsSaved: slipsSaved };
})();
if (typeof module !== "undefined") module.exports = AdminView;
