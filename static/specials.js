"use strict";
/* Special timetables (/specials): the list of the ones this person may see and the New special timetable form.
   The helpers that make HTML (esc, rowHTML, listHTML, newFormHTML) are pure: Node tests them (tests/specials_page.test.js).
   The page of one special timetable (/specials/<id>) is in the same file: its helpers (cellAction, gridHTML, lessonFormHTML, boxHTML,
   daysHTML, actionsHTML) are pure too; the page is picked by the URL path at the bottom. */
(function () {
  const WEEK = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const NO_CALENDAR = "Set the school calendar in Relief settings first: exams need it to know which timetable day a date is.";

  /* ---------------------------------------------------------------- pure helpers: text to HTML */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function fmtDate(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ""); if (!m) return iso || "";
    const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return `${WEEK[d.getUTCDay()]} ${+m[3]} ${MONTHS[+m[2] - 1]}`;
  }

  function plural(n, one, many) { return `${n} ${n === 1 ? one : many}`; }

  /* the colour of the state chip: by what the server says it is */
  function chipClass(row) {
    if (row.label === "Ended") return "ended";
    if (row.status === "waiting" || row.status === "changes") return "waiting";
    if (row.status === "approved") return "approved";
    if (row.status === "withdrawn") return "withdrawn";
    return "draft";
  }

  /* one special timetable of the list: its page opens on a click on the name */
  function rowHTML(row) {
    const dates = row.first === row.last ? fmtDate(row.first) : `${fmtDate(row.first)} to ${fmtDate(row.last)}`;
    const relief = row.relief > 0 ? ` · <span class="relief">${row.relief === 1 ? "1 lesson needs relief" : `${row.relief} lessons need relief`}</span>` : "";
    const line = [esc(dates), esc(row.who), esc(row.periods), plural(row.lessons || 0, "special lesson", "special lessons")].join(" · ");
    return `<div class="card scard"><div><span class="chip kind">Special</span> <a class="name" href="/specials/${esc(row.id)}">${esc(row.name)}</a><span class="muted small"> · teacher in charge ${esc(row.in_charge || "")}</span><br>
      <span class="muted small">${line}${relief}</span></div>
      <div><span class="chip ${chipClass(row)}">${esc(row.label)}</span></div></div>`;
  }

  /* the rows in the open, then the Ended ones folded away */
  function listHTML(rows) {
    const live = rows.filter(r => r.label !== "Ended"), ended = rows.filter(r => r.label === "Ended");
    const fold = ended.length ? `<details class="fold"><summary>Ended (${ended.length})</summary>${ended.map(rowHTML).join("")}</details>` : "";
    const none = !live.length && !ended.length ? `<div class="card"><p class="muted">No special timetables yet.</p></div>` : "";
    return `${live.map(rowHTML).join("")}${none}${fold}`;
  }

  /* the last day starts as the first: an empty (or earlier) last date takes the first date, so a one-day special takes one entry */
  function lastFor(first, last) { return first && (!last || last < first) ? first : last; }

  /* the options of a periods select: the 0-based index is the value, the label says the number and the clock times */
  function periodOptions(times, cur) {
    return times.map((t, i) => `<option value="${i}"${i === cur ? " selected" : ""}>${i + 1} (${esc(t[0])}–${esc(t[1])})</option>`).join("");
  }

  /* Whole school, a tick per level, and Some classes… which opens the class ticks, grouped by level. cur (the Change form): the
     special timetable's who, ticked; without it nothing is ticked (the New form) */
  function whoHTML(info, cur) {
    const levels = info.levels || [], classes = info.classes || [], w = cur || {};
    const on = (list, x) => (list || []).includes(x) ? " checked" : "", some = !w.whole && (w.classes || []).length > 0;
    const order = levels.concat(classes.map(c => c[1]).filter((l, i, a) => a.indexOf(l) === i && !levels.includes(l)));
    const groups = order.map(l => ({ l, cs: classes.filter(c => c[1] === l) })).filter(g => g.cs.length)
      .map(g => `<div class="grp"><b>${esc(g.l)}</b>${g.cs.map(c => `<label class="tick"><input type="checkbox" data-class="${esc(c[0])}"${on(some && w.classes, c[0])}> ${esc(c[0])}</label>`).join("")}</div>`).join("");
    return `<label class="tick"><input type="checkbox" data-whole${w.whole ? " checked" : ""}> Whole school</label>${levels.map(l => `<label class="tick"><input type="checkbox" data-level="${esc(l)}"${on(!w.whole && w.levels, l)}> ${esc(l)}</label>`).join("")}<label class="tick"><input type="checkbox" data-some${some ? " checked" : ""}> Some classes…</label>
      <div class="classes" id="spClasses"${some ? "" : " hidden"}>${groups || `<span class="muted small">The published timetable has no classes.</span>`}</div>`;
  }

  /* the New special timetable form; info is GET /api/specials. Read from the page when it is made (readForm), so typing never redraws it */
  function newFormHTML(info) {
    const times = info.times || [], last = Math.max(times.length - 1, 0);
    const calOk = info.calendar_ok !== false;
    const charge = info.approver
      ? `<select data-f="in_charge" aria-label="Teacher in charge"><option value="">Me</option>${(info.teachers || []).map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("")}</select>`
      : `You`;
    return `<div class="card form" id="spForm"><h2>New special timetable</h2>
      ${calOk ? "" : `<p class="notice">${esc(NO_CALENDAR)} <a href="/relief/settings">Relief settings</a></p>`}
      <div class="line"><b>Name</b><input type="text" data-f="name" maxlength="120" placeholder="e.g. Orientation week" aria-label="Name"></div>
      <div class="line"><b>Who</b><div>${whoHTML(info)}</div></div>
      <div class="line"><b>Dates</b><div class="row"><input type="date" data-f="first" aria-label="First day"> to <input type="date" data-f="last" aria-label="Last day"><span class="muted small" id="spDays" role="status"></span></div></div>
      <div class="line"><b>Periods</b><div><label class="tick"><input type="radio" name="periods" value="whole" checked> Whole days</label><label class="tick"><input type="radio" name="periods" value="some"> Periods</label>
        <select data-f="from" aria-label="From period" disabled>${periodOptions(times, 0)}</select> to <select data-f="to" aria-label="To period" disabled>${periodOptions(times, last)}</select></div></div>
      <div class="line"><b>Start from</b><div><label class="plain"><input type="radio" name="start" value="main" checked> The main timetable's lessons in these periods</label>
        <label class="plain"><input type="radio" name="start" value="empty"> Empty</label></div></div>
      <div class="line"><b>Teacher in charge</b><div>${charge}</div></div>
      <div class="row"><button type="button" class="primary" data-act="create"${calOk ? "" : " disabled"}>Make it</button><button type="button" data-act="cancel">Cancel</button><span class="msg bad" id="spMsg" role="status"></span></div></div>`;
  }

  /* ---------------------------------------------------------------- pure helpers: one special timetable's page */
  const READ_ONLY = "Read-only: the Events committee approves special timetables.";
  const MAIN_BACK = "Put the main lesson back";
  const STRONG_NEEDED = "Sign in with your password to approve.";
  const NOBODY_APPROVES = "Nobody can approve it yet: no one has Events committee ticked on the Admin page today. Ask an admin.";
  const NEEDS_NOTE = "Say what to change.";
  const SAVING = ["save", "send", "copy-do", "delete", "delete-special", "approve", "send-back", "withdraw", "hand", "back", "sp-edit-save", "spday"];
  const ENTIRE = "Entire Class";

  /* "Entire Class" (what a main lesson for the whole class holds) and an empty group both mean the whole class */
  function isWhole(g) { return !g || g === ENTIRE; }

  /* what a click on a cell does: a break or a cell outside the space does nothing; a kept cell is changed; a changed cell holding a special lesson edits it, an empty one adds */
  function cellAction(c) {
    if (c.slot === false || c.space === false) return "none";
    if (c.kept) return "change";
    return c.lesson != null ? "edit" : "add";
  }

  function mainsHTML(mains) {
    return (mains || []).map(m => {
      const w = [(m.teachers || []).join(", "), m.room].filter(Boolean).join(" · ");
      return `<div class="m">${esc(m.subject)}${w ? `<div class="w">${esc(w)}</div>` : ""}</div>`;
    }).join("");
  }

  /* what a cell shows of the main timetable, to tell whether the next period shows the same: its main lessons' ids (their words when the
     server sent no id) */
  function mainsKey(c) {
    return JSON.stringify((c.mains || []).map(m => m.id != null ? m.id : [m.subject, m.teachers, m.room, m.group]));
  }

  /* R39: how many periods from q on are one cell: a kept cell, or a grey one outside the space, runs on while the next period does the
     same (cellAction) with the same main lessons. A break is never in a run; an empty changed cell is never merged (each has its own
     + and put-back) */
  function runOf(periods, q) {
    const x = periods[q], act = cellAction(x);
    if (x.slot === false || (act !== "change" && act !== "none")) return 1;
    if (act === "change" && !(x.mains || []).length) return 1;      // W9: a free period is its own cell, with its own Change
    let k = 1;
    while (q + k < periods.length) {
      const y = periods[q + k];
      if (y.slot === false || cellAction(y) !== act || mainsKey(y) !== mainsKey(x)) break;
      k++;
    }
    return k;
  }

  /* the grid of one date: classes down, periods across, in its own box that scrolls sideways. opts: {lessons, times, readonly, sel} (an
     array is the lessons). Consecutive cells of one special lesson are ONE cell, and so are periods in a row that show the same main
     lessons kept, or the same outside the space (R39); Change on such a cell carries its first period (data-p) and length (data-n) */
  function gridHTML(grid, opts) {
    const o = Array.isArray(opts) ? { lessons: opts } : (opts || {});
    const byId = {}; (o.lessons || []).forEach(x => { byId[x.id] = x; });
    const ro = !!o.readonly, times = o.times || [];
    const classes = grid.classes || [], np = classes.length ? classes[0].periods.length : 0;
    let head = "<th></th>";
    for (let q = 0; q < np; q++) head += `<th>${q + 1}${times[q] ? `<br>${esc(times[q][0])}` : ""}</th>`;
    const rows = classes.map(c => {
      let tds = "";
      for (let q = 0; q < c.periods.length; q++) {
        const x = c.periods[q], act = cellAction(x), at = `data-class="${esc(c.name)}" data-p="${q}"`;
        if (act === "none") {
          if (x.slot === false) { tds += `<td class="cell br" title="Not lesson time">·</td>`; continue; }
          const k = runOf(c.periods, q);
          tds += `<td class="cell main out"${k > 1 ? ` colspan="${k}"` : ""}>${mainsHTML(x.mains)}</td>`;
          q += k - 1;
        } else if (act === "change") {
          const k = runOf(c.periods, q);
          tds += `<td class="cell main kept"${k > 1 ? ` colspan="${k}"` : ""}>${mainsHTML(x.mains) || (x.brk ? `<div class="m">${esc(x.brk)}</div>` : "")}${ro ? "" : `<button type="button" class="small" data-act="change" ${at} data-n="${k}">Change</button>`}</td>`;
          q += k - 1;
        } else if (act === "edit") {
          let k = 1; while (q + k < c.periods.length && c.periods[q + k].lesson === x.lesson && c.periods[q + k].kept === false) k++;
          const L = byId[x.lesson] || {}, w = [L.room, (L.teachers || []).join(", ")].filter(Boolean).join(" · ");
          const on = o.sel != null && o.sel === x.lesson ? " sel" : "";
          tds += `<td class="cell sp${on}"${k > 1 ? ` colspan="${k}"` : ""}${ro ? "" : ` data-act="edit" ${at} data-id="${esc(x.lesson)}" tabindex="0" role="button"`}>${esc(L.name || "Special lesson")}${w ? `<div class="w">${esc(w)}</div>` : ""}</td>`;
          q += k - 1;
        } else {
          tds += ro ? `<td class="cell empty"></td>`
            : `<td class="cell empty" data-act="add" ${at} tabindex="0" role="button"><span class="plus">+</span><button type="button" class="small" data-act="back" ${at}>${MAIN_BACK}</button></td>`;
        }
      }
      return `<tr><th>${esc(c.name)}</th>${tds}</tr>`;
    }).join("");
    return `<div class="gridbox"><table class="grid"><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  function sel(v, cur) { return v === cur ? " selected" : ""; }

  /* W3/R41: who in the class a special lesson is for: the whole class, then each group of the main lessons of the ticked classes in
     periods p to p+n-1 of that date's grid (in class, period and lesson order, each once), then cur when it is a group not listed
     (the lesson's own group stays a choice) -> [{value, label}] */
  function groupChoices(grid, classes, p, n, cur) {
    const out = [{ value: ENTIRE, label: "The whole class" }], seen = new Set([ENTIRE]);
    for (const c of (grid && grid.classes) || []) {
      if (!(classes || []).includes(c.name)) continue;
      for (let q = p; q < p + (n || 1); q++) for (const m of ((c.periods || [])[q] || {}).mains || []) {
        if (isWhole(m.group) || seen.has(m.group)) continue;
        seen.add(m.group); out.push({ value: m.group, label: `${m.group} (${m.subject})` });
      }
    }
    if (!isWhole(cur) && !seen.has(cur)) out.push({ value: cur, label: cur });
    return out;
  }
  function groupOptions(choices, cur) {
    const on = isWhole(cur) ? ENTIRE : cur;
    return choices.map(c => `<option value="${esc(c.value)}"${c.value === on ? " selected" : ""}>${esc(c.label)}</option>`).join("");
  }

  /* the side form. form: {id?, date, p, n, name, classes, teachers, room, group, mains?}; space: {classes, teachers, rooms, times, range:[first, last period of the date],
     groups: groupChoices'} or just the list of class names */
  function lessonFormHTML(form, space) {
    const sp = Array.isArray(space) ? { classes: space } : (space || {});
    const times = sp.times || [], rng = sp.range || [0, Math.max(times.length - 1, (form.p || 0) + (form.n || 1) - 1)];
    const lo = rng[0], hi = rng[1], p = form.p || 0, n = form.n || 1;
    const label = q => `${q + 1}${times[q] ? ` (${esc(times[q][0])}–${esc(times[q][1])})` : ""}`;
    let firsts = "", lens = "";
    for (let q = lo; q <= hi; q++) firsts += `<option value="${q}"${q === p ? " selected" : ""}>${label(q)}</option>`;
    for (let k = 1; k <= Math.max(hi - p + 1, 1); k++) lens += `<option value="${k}"${k === n ? " selected" : ""}>${k}</option>`;
    const have = form.classes || [];
    const ticks = (sp.classes || []).map(c => `<label class="tick"><input type="checkbox" data-lc="${esc(c)}"${have.includes(c) ? " checked" : ""}> ${esc(c)}</label>`).join("");
    const names = (sp.teachers || []).concat((form.teachers || []).filter(x => !(sp.teachers || []).includes(x)));
    const teachers = names.map(x => `<option value="${esc(x)}"${(form.teachers || []).includes(x) ? " selected" : ""}>${esc(x)}</option>`).join("");
    const rooms = (sp.rooms || []).slice(); if (form.room && !rooms.includes(form.room)) rooms.push(form.room);
    const roomOpts = `<option value=""${sel("", form.room || "")}>none</option>` + rooms.map(r => `<option value="${esc(r)}"${r === form.room ? " selected" : ""}>${esc(r)}</option>`).join("");
    const mains = form.mains && form.mains.length > 1
      ? `<label>Fill from</label><select data-lf="main">${form.mains.map((m, i) => `<option value="${i}">${esc(m.subject)}${m.teachers && m.teachers.length ? ` (${esc(m.teachers.join(", "))})` : ""}</option>`).join("")}</select>` : "";
    const groups = sp.groups || groupChoices(null, [], 0, 1, form.group);
    return `<div class="side" id="spLesson"><h3>Special lesson</h3>
      ${mains}
      <label>Name</label><input type="text" data-lf="name" maxlength="120" value="${esc(form.name)}">
      ${form.kind === "home" || form.kind === "free" ? "" : `<label class="tick"><input type="checkbox" data-lf="brk"${form.kind === "break" ? " checked" : ""}> This is a break</label>`}
      <label>Classes</label><div>${ticks || `<span class="muted small">No classes.</span>`}</div>
      <label>Who in the class</label><select data-lf="group" aria-label="Who in the class">${groupOptions(groups, form.group)}</select>
      <label>First period and length</label><div class="row"><select data-lf="p" aria-label="First period">${firsts}</select> for <select data-lf="n" aria-label="Number of periods">${lens}</select> period(s)</div>
      <label>Teachers (optional)</label><select multiple size="6" data-lf="teachers" aria-label="Teachers">${teachers}</select>
      <label>Room (optional)</label><select data-lf="room" aria-label="Room">${roomOpts}</select>
      <div class="row" style="margin-top:10px"><button type="button" class="primary" data-act="save">Save</button>${form.id != null ? `<button type="button" class="danger" data-act="delete">Delete</button>` : ""}<button type="button" data-act="cancel">Cancel</button></div>
      <p class="msg bad" id="spLessonMsg" role="status"></p></div>`;
  }

  /* the lesson form's start values (pure): "Change" on a kept cell (n periods in a row of the same main lessons, R39) fills the name,
     teachers and room from one of its main lessons (i) and frees those n periods. Who in the class (R41): a cell of exactly one group
     lesson keeps its group, so the group's students follow it; a band (two or more main lessons) or a whole-class lesson starts as the
     whole class. "+" starts empty, for the whole class; a special lesson fills from itself */
  function formFromMain(date, c, q, mains, i, n) {
    const mn = mains && mains.length ? mains : [{ subject: "", teachers: [], room: "", group: "" }], m = mn[i || 0] || mn[0], len = n > 1 ? n : 1;
    const group = (mains || []).length === 1 && !isWhole(mains[0].group) ? mains[0].group : ENTIRE;
    return { date, p: q, n: len, name: m.subject || "", classes: [c], teachers: (m.teachers || []).slice(), room: m.room || "", group, mains: mn,
      frees: { date, classes: [c], p: q, n: len } };
  }
  function formFromLesson(L) {
    return { id: L.id, date: L.date, p: L.p, n: L.n, name: L.name, classes: (L.classes || []).slice(), teachers: (L.teachers || []).slice(), room: L.room || "", group: L.group || ENTIRE, kind: L.kind || "" };
  }
  function formFromEmpty(date, c, q) { return { date, p: q, n: 1, name: "", classes: [c], teachers: [], room: "", group: ENTIRE }; }

  /* the box under the grid: the refusals (they stop it being sent) first, then what that date's lessons do; a relief line is marked warn */
  function boxHTML(review, iso) {
    if (!review) return "";
    const told = (review.told && review.told[iso]) || [], refused = review.refused || [];
    const li = refused.map(x => `<li class="refused">${esc(x)}</li>`).concat(told.map(x => `<li${/relief needed\.\s*$/.test(String(x)) ? ' class="warn"' : ""}>${esc(x)}</li>`)).join("");
    return `<div class="info"><b>What it changes on ${esc(fmtDate(iso))}</b>${li ? `<ul>${li}</ul>` : `<p class="muted small">Nothing to say about this day.</p>`}</div>`;
  }

  /* the date tabs */
  function daysHTML(dates, cur, off) {
    return `<div class="days">${(dates || []).map(d => `<button type="button" class="day${d === cur ? " on" : ""}${(off || []).includes(d) ? " off" : ""}" data-act="day" data-date="${esc(d)}"${d === cur ? ' aria-current="true"' : ""}>${esc(fmtDate(d))}</button>`).join("")}</div>`;
  }

  /* who may send it, and what the button says: a draft or withdrawn one is sent; one waiting or already laid is sent again with what changed since */
  function sendShown(d) { return !!d.can_change && !d.readonly; }
  function sendLabel(d) {
    const st = (d.special || {}).status;
    return st === "waiting" ? "Send again" : (st === "approved" || st === "changes") ? "Send changes for approval" : "Send for approval";
  }
  function actionsHTML(d) {
    if (!sendShown(d)) return "";
    const refused = ((d.review || {}).refused || []).length > 0;
    return `<div class="row"><button type="button" data-act="copy">Copy this day to…</button><button type="button" class="primary" data-act="send"${refused ? " disabled" : ""}>${esc(sendLabel(d))}</button></div>`;
  }

  /* I7: "Change name, who or dates" for one who can change it (as Send): a button, or (open) the form, filled from the special timetable.
     d is its GET answer (levels, classes, times, special). Periods: each date keeps its own unless Whole days or Periods is picked */
  function editHTML(d, open) {
    if (!sendShown(d)) return "";
    if (!open) return `<div class="row"><button type="button" data-act="sp-edit">Change name, who or dates</button></div>`;
    const sp = d.special || {}, times = d.times || [], last = Math.max(times.length - 1, 0);
    return `<div class="card form" id="spEdit"><h3>Change name, who or dates</h3>
      <div class="line"><b>Name</b><input type="text" data-f="name" maxlength="120" value="${esc(sp.name)}" aria-label="Name"></div>
      <div class="line"><b>Who</b><div>${whoHTML(d, sp.who)}</div></div>
      <div class="line"><b>Dates</b><div class="row"><input type="date" data-f="first" value="${esc(sp.first)}" aria-label="First day"> to <input type="date" data-f="last" value="${esc(sp.last)}" aria-label="Last day"><span class="muted small" id="spDays" role="status"></span></div></div>
      <div class="line"><b>Periods</b><div><label class="tick"><input type="radio" name="periods" value="keep" checked> Keep each date's periods</label><label class="tick"><input type="radio" name="periods" value="whole"> Whole days</label><label class="tick"><input type="radio" name="periods" value="some"> Periods</label>
        <select data-f="from" aria-label="From period" disabled>${periodOptions(times, 0)}</select> to <select data-f="to" aria-label="To period" disabled>${periodOptions(times, last)}</select></div></div>
      <div class="row"><button type="button" class="primary" data-act="sp-edit-save">Save</button><button type="button" data-act="sp-edit-cancel">Cancel</button><span class="msg bad" id="spEditMsg" role="status"></span></div></div>`;
  }

  /* what PUT /api/specials/<id> is sent from the form's values v ({name, who, first, last, periods: keep|whole|some, from, to}): only
     what changed; periods "whole" is a present null (R7: whole days), "some" is [from, to], "keep" is left out. {} when nothing changed */
  function editRequest(sp, v) {
    const body = {}, list = a => (a || []).slice().sort().join("\n");
    if (String(v.name || "").trim() !== sp.name) body.name = v.name;
    const a = sp.who || {}, b = v.who || {};
    if (!!a.whole !== !!b.whole || list(a.levels) !== list(b.levels) || list(a.classes) !== list(b.classes)) body.who = v.who;
    if (v.first !== sp.first) body.first = v.first;
    if (v.last !== sp.last) body.last = v.last;
    if (v.periods === "whole") body.periods = null;
    else if (v.periods === "some") body.periods = [+v.from, +v.to];
    return body;
  }

  /* the answer's dropped count, said after a change of name, who or dates, or of one day: "" for none */
  function droppedText(n) {
    return !(n > 0) ? "" : n === 1 ? "1 special lesson was taken out: it no longer fits." : `${n} special lessons were taken out: they no longer fit.`;
  }

  /* ---- W5/R42: what changed since it was approved. More than MANY lines of one kind (the days' periods, the days whose made-way cells
     changed, the special lessons added, taken out or changed) are one count line */
  const MANY = 5;
  function whoText(w) { w = w || {}; return w.whole ? "Whole school" : (w.levels || []).concat(w.classes || []).join(", ") || "nobody"; }   // as specials.rules.who_text
  function datesText(a, b) { return a === b ? fmtDate(a) : `${fmtDate(a)} to ${fmtDate(b)}`; }
  function rangeText(r, np) { return !r ? "not on this day" : r[0] === 0 && r[1] === np - 1 ? "whole day" : r[0] === r[1] ? `period ${r[0] + 1}` : `periods ${r[0] + 1} to ${r[1] + 1}`; }
  function lessonWhere(x) { return `${fmtDate(x.date)}, ${x.n > 1 ? `periods ${x.p + 1} to ${x.p + x.n}` : `period ${x.p + 1}`}`; }
  /* a value as text with every object's keys in order: two copies that hold the same compare equal whatever order they were written in */
  function canon(v) {
    return JSON.stringify(v, (k, x) => x && typeof x === "object" && !Array.isArray(x) ? Object.keys(x).sort().reduce((o, key) => { o[key] = x[key]; return o; }, {}) : x);
  }
  /* the changed cells of a copy as "date|class|period", leaving out the cells its special lessons hold (their own lines say those) */
  function cellsOf(c, held) {
    const out = new Set();
    for (const [d, per] of Object.entries(c.changed || {})) for (const [cls, qs] of Object.entries(per || {})) for (const q of qs || []) if (!held.has(`${d}|${cls}|${q}`)) out.add(`${d}|${cls}|${q}`);
    return out;
  }
  /* approved: the copy laid on top (special.approved); working: the special timetable now; np: the periods a day has -> plain lines */
  function changesSince(approved, working, np) {
    if (!approved || !working) return [];
    const ap = approved, cur = working, out = [];
    const push = (lines, many) => { if (lines.length > MANY) out.push(many(lines.length)); else out.push(...lines); };
    if (ap.name !== cur.name) out.push(`Name: ${ap.name} → ${cur.name}.`);
    if (ap.first !== cur.first || ap.last !== cur.last) out.push(`Dates: ${datesText(ap.first, ap.last)} → ${datesText(cur.first, cur.last)}.`);
    if (whoText(ap.who) !== whoText(cur.who)) out.push(`Who: ${whoText(ap.who)} → ${whoText(cur.who)}.`);
    if ((ap.link || "") !== (cur.link || "")) out.push(!cur.link ? "The programme's link was taken off." : `Programme's link: ${cur.link}`);
    const da = ap.days || {}, db = cur.days || {}, dates = Array.from(new Set(Object.keys(da).concat(Object.keys(db)))).sort();
    const moved = dates.filter(d => canon(da[d] || null) !== canon(db[d] || null));
    push(moved.map(d => `${fmtDate(d)}: ${rangeText(da[d], np)} → ${rangeText(db[d], np)}.`), n => `The periods changed on ${n} days.`);
    const held = new Set();
    for (const x of (ap.lessons || []).concat(cur.lessons || [])) for (const c of x.classes || []) for (let q = x.p; q < x.p + (x.n || 1); q++) held.add(`${x.date}|${c}|${q}`);
    const ca = cellsOf(ap, held), cb = cellsOf(cur, held), cellDays = new Set();
    for (const k of ca) if (!cb.has(k)) cellDays.add(k.split("|")[0]);
    for (const k of cb) if (!ca.has(k)) cellDays.add(k.split("|")[0]);
    push(Array.from(cellDays).filter(d => !moved.includes(d)).sort().map(d => `${fmtDate(d)}: the main lessons that make way changed.`), n => `The main lessons that make way changed on ${n} days.`);
    const la = new Map((ap.lessons || []).map(x => [x.id, x])), lb = new Map((cur.lessons || []).map(x => [x.id, x]));
    const by = (a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.p - b.p || a.id - b.id);
    push(Array.from(lb.values()).filter(x => !la.has(x.id)).sort(by).map(x => `Added: ${x.name}, ${lessonWhere(x)}.`), n => `${n} special lessons added.`);
    push(Array.from(la.values()).filter(x => !lb.has(x.id)).sort(by).map(x => `Taken out: ${x.name}, ${lessonWhere(x)}.`), n => `${n} special lessons taken out.`);
    push(Array.from(lb.values()).filter(x => la.has(x.id) && canon(la.get(x.id)) !== canon(x)).sort(by)
      .map(x => `Changed: ${la.get(x.id).name !== x.name ? `${la.get(x.id).name} → ` : ""}${x.name}, ${lessonWhere(x)}.`), n => `${n} special lessons changed.`);
    return out;
  }
  /* the card above the approving part: for one who can send it, approved with changes not sent (d.unsent: the server's test, as Send's),
     "Changes not sent yet"; while changes wait, "Changes waiting for you" for the Events committee and "…for the Events
     committee" for anyone else who sees it. d is the special's GET answer */
  function changesHTML(d) {
    const sp = d.special || {}, ap = sp.approved;
    if (!ap) return "";
    const lines = changesSince(ap, sp, (d.times || []).length), li = lines.length ? `<ul>${lines.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
    if (sp.status === "approved" && d.unsent && sendShown(d))
      return `<div class="info changes"><b>Changes not sent yet</b><p>${esc(`The approved copy (${ap.name}, ${datesText(ap.first, ap.last)}) stays on the main timetable until these changes are sent and approved.`)}</p>${li}</div>`;
    if (sp.status === "changes")
      return `<div class="info changes"><b>${d.approver ? "Changes waiting for you" : "Changes waiting for the Events committee"}</b>${li}</div>`;
    return "";
  }

  /* M6: asked before Withdraw */
  function withdrawAsk(name) { return `Withdraw the special timetable "${name}"? It comes off the main timetable at once.`; }

  /* W7: asked before "Not on this day" takes out the day's special lessons */
  function offAsk(iso, n) { return n === 1 ? `${fmtDate(iso)} holds 1 special lesson. Take it out?` : `${fmtDate(iso)} holds ${n} special lessons. Take them out?`; }

  /* ---- approving. who = {approver (the exams right), strong (password or Google), readonly, in_charge (can change), nobody_approves, teachers} */
  function reliefLine(r) {
    return `${esc(r.teacher)} — ${esc(r.subject)} with ${esc((r.classes || []).join(", "))}, ${esc(fmtDate(r.date))}, period ${(+r.p || 0) + 1}`;
  }

  /* the Delete button: the exams right unless it is laid on the main timetable; the teacher in charge only while it is theirs (draft, sent back, withdrawn) */
  function canDelete(sp, who) {
    if (who.readonly) return false;
    const st = sp.status || "draft";
    if (st === "approved" || st === "changes") return false;
    return !!who.approver || (!!who.in_charge && (st === "draft" || st === "withdrawn"));
  }

  function approvalHTML(sp, review, who) {
    who = who || {};
    if (who.readonly) return `<p class="notice">${esc(READ_ONLY)}</p>`;
    const st = sp.status || "draft", waiting = st === "waiting" || st === "changes", laid = st === "approved" || st === "changes";
    const parts = [];
    if (who.approver) {
      const r = review || {}, relief = r.relief || [], rooms = r.rooms || [];
      if (waiting) {
        const tile = (n, text) => `<div><b>${n}</b>${text}</div>`;
        parts.push(`<div class="sum">${tile(r.lessons || 0, "special lessons")}${tile(r.made_way || 0, "main lessons make way")}${tile(relief.length, "lessons need relief")}${tile((r.refused || []).length, "clashes")}</div>`);
        parts.push(`<div class="card appr"><div><b>Needs relief</b> (relief plans them as for anyone away)${relief.length ? `<ul>${relief.map(x => `<li>${reliefLine(x)}</li>`).join("")}</ul>` : `: nobody.`}</div>
          <div><b>Rooms</b>: ${rooms.length ? rooms.map(esc).join(", ") + `. <span class="muted">The main timetable uses them then.</span>` : `none taken from the main timetable.`}</div></div>`);
      }
      if (waiting || laid) {
        if (!who.strong) parts.push(`<p class="notice">${esc(STRONG_NEEDED)}</p>`);
        else {
          if (waiting) parts.push(`<div class="card appr"><label for="spNote">Note for the teacher (needed to send it back)</label><textarea id="spNote" data-note rows="2" maxlength="500" aria-label="Note for the teacher"></textarea>
            <div class="row"><button type="button" data-act="send-back">Send back with a note</button><button type="button" class="primary" data-act="approve">Approve</button></div></div>`);
          if (laid) {
            const names = (who.teachers || []).concat(sp.in_charge && !(who.teachers || []).includes(sp.in_charge) ? [sp.in_charge] : []);
            parts.push(`<div class="row appr"><button type="button" data-act="withdraw">Withdraw</button>
              <select data-hand aria-label="Teacher in charge">${names.map(n => `<option value="${esc(n)}"${n === sp.in_charge ? " selected" : ""}>${esc(n)}</option>`).join("")}</select><button type="button" data-act="hand">Hand to another teacher</button></div>`);
          }
        }
      }
    } else if (who.in_charge && waiting && who.nobody_approves) parts.push(`<p class="notice">${esc(NOBODY_APPROVES)}</p>`);
    if (canDelete(sp, who)) parts.push(`<div class="row"><button type="button" class="danger" data-act="delete-special">Delete this special timetable</button></div>`);
    return parts.join("");
  }

  /* one saving click at a time: false while another saving step is running (state.busy), true otherwise (and the step is then ours) */
  function enter(state, act) {
    if (!SAVING.includes(act)) return true;
    if (state.busy) return false;
    state.busy = true; return true;
  }

  /* the call a saving step makes: the page's rev always goes with it (the body, or the query of a DELETE) */
  function saveRequest(id, rev, method, path, body) {
    const url = `/api/specials/${id}${path}`;
    if (method === "DELETE") return { method, url: `${url}${url.includes("?") ? "&" : "?"}rev=${encodeURIComponent(rev)}` };
    return { method, url, body: Object.assign({}, body, { rev }) };
  }

  /* ---------------------------------------------------------------- the page */
  const $ = (s, el = document) => el.querySelector(s);
  const S = { info: null, open: false, tok: 0 };

  /* -> {ok, status, j}; 401 goes to the sign-in page, as on the exams page */
  async function api(method, url, body) {
    let r, j = {};
    try {
      const o = { method, cache: "no-store", headers: {} };
      if (body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
      r = await fetch(url, o);
      try { j = await r.json(); } catch (e) { j = {}; }
    } catch (e) { return { ok: false, status: 0, j: { error: "Could not reach the server. Check the connection and try again." } }; }
    if (r.status === 401) { location.href = "/login"; return { ok: false, status: 401, j }; }
    return { ok: r.ok, status: r.status, j };
  }

  function fail(text) {
    $("#main").innerHTML = `<div class="card"><p class="msg bad">${esc(text || "Something went wrong.")}</p><p><a href="/home">Back to Home</a></p></div>`;
  }

  function draw() {
    const I = S.info;
    $("#main").innerHTML = `<div class="head"><h2>Special timetables</h2>
      <div class="row">${I.can_make ? `<button type="button" data-act="open"${S.open ? " disabled" : ""}>Certain periods only</button><a class="btn primary" href="/specials/new">+ New special timetable</a>` : ""}</div></div>
      ${S.open ? newFormHTML(I) : ""}${listHTML(I.specials)}`;
  }

  async function start() {
    const r = await api("GET", "/api/specials");
    if (r.status === 401) return;
    if (!r.ok) { fail(r.j.error); return; }
    S.info = r.j; draw();
  }

  /* what the form holds, as POST /api/specials takes it */
  function readForm() {
    const f = k => { const el = $(`[data-f="${k}"]`); return el ? el.value : ""; };
    const form = $("#spForm");
    const ticked = attr => Array.from(form.querySelectorAll(`[${attr}]:checked`)).map(el => el.getAttribute(attr));
    const whole = !!$("[data-whole]", form).checked;
    const some = !!$("[data-some]", form).checked;
    const checked = n => (form.querySelector(`input[name="${n}"]:checked`) || {}).value;
    const body = {
      name: f("name"),
      who: { whole, levels: whole ? [] : ticked("data-level"), classes: whole || !some ? [] : ticked("data-class") },
      first: f("first"), last: f("last"),
      periods: checked("periods") === "some" ? [+f("from"), +f("to")] : null,
      start: checked("start") || "main"
    };
    if (S.info.approver && f("in_charge")) body.in_charge = f("in_charge");
    return body;
  }

  async function create() {
    const msg = $("#spMsg"), btn = $('[data-act="create"]');
    msg.textContent = ""; btn.disabled = true;
    const r = await api("POST", "/api/specials", readForm());
    if (r.status === 401) return;
    if (!r.ok) { btn.disabled = S.info.calendar_ok === false; msg.textContent = r.j.error || "That did not work. Try again."; return; }
    location.href = `/specials/${r.j.id}?view=classes`;      // made for certain periods or empty: the class by class page
  }

  /* the school-days sentence under the dates, once both are set; an answer that arrives late for older dates is dropped */
  async function showDays() {
    const first = $('[data-f="first"]').value, last = $('[data-f="last"]').value, out = $("#spDays"), tok = ++S.tok;
    if (!first || !last) { out.textContent = ""; return; }
    const r = await api("GET", `/api/specials/school-days?first=${encodeURIComponent(first)}&last=${encodeURIComponent(last)}`);
    if (tok !== S.tok || r.status === 401) return;
    out.textContent = r.ok ? r.j.text : (r.j.error || "");
  }

  function onClick(e) {
    const b = e.target.closest("button[data-act]"); if (!b || b.disabled) return;
    if (b.dataset.act === "open") { S.open = true; draw(); const n = $('[data-f="name"]'); if (n) n.focus(); }
    else if (b.dataset.act === "cancel") { S.open = false; draw(); }
    else if (b.dataset.act === "create") create();
  }

  function onChange(e) {
    const el = e.target, form = el.closest && el.closest("#spForm, #spEdit"); if (!form) return;     // the New form, or the Change form of one
    if (el.matches("[data-whole]") && el.checked) form.querySelectorAll("[data-level],[data-class]").forEach(x => { x.checked = false; });
    else if (el.matches("[data-level],[data-class]") && el.checked) $("[data-whole]", form).checked = false;
    if (el.matches("[data-some]")) $("#spClasses").hidden = !el.checked;
    if (el.matches('input[name="periods"]')) form.querySelectorAll('[data-f="from"],[data-f="to"]').forEach(x => { x.disabled = el.value !== "some"; });
    if (el.matches('[data-f="first"]')) { const l = $('[data-f="last"]'); l.value = lastFor(el.value, l.value); }
    if (el.matches('[data-f="first"],[data-f="last"]')) showDays();
  }

  /* ---------------------------------------------------------------- the page of one special timetable */
  const SP = { id: "", date: "", d: null, dates: [], form: null, copy: false, edit: false, tok: 0, busy: false };

  function spOpts() {
    const d = SP.d, rng = (d.special.days || {})[SP.date];
    return { lessons: d.special.lessons || [], times: d.times || [], readonly: !d.can_change || d.readonly, sel: SP.form && SP.form.id != null ? SP.form.id : null, range: rng };
  }

  /* the saved day for a date as the day controls show it: rng is [first, last period] or nothing (not on this day); last is the day's last
     period -> {kind: "whole"|"some"|"off", a, z} (the two period selects' values) */
  function dayState(rng, last) {
    if (!rng) return { kind: "off", a: 0, z: last };
    if (rng[0] === 0 && rng[1] === last) return { kind: "whole", a: 0, z: last };
    return { kind: "some", a: rng[0], z: rng[1] };
  }
  /* put the day controls (root = #spDayCtl) back to a dayState, without drawing anything else */
  function dayBack(root, st) {
    Array.from(root.querySelectorAll('input[name="spday"]')).forEach(r => { r.checked = r.value === st.kind; });
    const a = root.querySelector('[data-dp="from"]'), z = root.querySelector('[data-dp="to"]');
    a.value = String(st.a); z.value = String(st.z);
    a.disabled = z.disabled = st.kind !== "some";
  }

  function dayControlHTML(d) {
    if (!d.can_change || d.readonly) return "";
    const rng = (d.special.days || {})[SP.date], times = d.times || [], last = Math.max(times.length - 1, 0);
    const whole = rng && rng[0] === 0 && rng[1] === last, some = rng && !whole;
    const opt = cur => periodOptions(times, cur);
    return `<div class="row dayctl" id="spDayCtl"><b>This day</b>
      <label class="plain"><input type="radio" name="spday" value="whole"${whole ? " checked" : ""}> Whole day</label>
      <label class="plain"><input type="radio" name="spday" value="some"${some ? " checked" : ""}> Periods</label>
      <select data-dp="from" aria-label="From period"${some ? "" : " disabled"}>${opt(some ? rng[0] : 0)}</select> to <select data-dp="to" aria-label="To period"${some ? "" : " disabled"}>${opt(some ? rng[1] : last)}</select>
      <label class="plain"><input type="radio" name="spday" value="off"${rng ? "" : " checked"}> Not on this day</label></div>`;
  }

  function copyHTML(d) {
    const others = SP.dates.filter(x => x !== SP.date && (d.special.days || {})[x]);
    if (!SP.copy) return "";
    return `<div class="card" id="spCopy"><b>Copy ${esc(fmtDate(SP.date))} to</b><div>${others.map(x => `<label class="tick"><input type="checkbox" data-copy="${esc(x)}"> ${esc(fmtDate(x))}</label>`).join("") || `<span class="muted small">No other date to copy to.</span>`}</div>
      <p class="muted small">What those dates held is replaced by this day's lessons.</p>
      <div class="row"><button type="button" class="primary" data-act="copy-do">Copy</button><button type="button" data-act="copy-cancel">Cancel</button></div></div>`;
  }

  function stateHTML(d) {
    const sp = d.special, notes = [];
    if (sp.note) notes.push(`<p class="notice"><b>Sent back:</b> ${esc(sp.note)}</p>`);
    const ck = sp.checked;
    if (ck && ck.lines && ck.lines.length) notes.push(`<div class="info"><b>${esc(ck.lines[0])}</b><ul>${ck.lines.slice(1).map(x => `<li class="warn">${esc(x)}</li>`).join("")}</ul></div>`);   // lines[0] is the server's CHECKED_AGAIN heading
    return notes.join("");
  }

  function whoOf(d) {
    return { approver: !!d.approver, strong: !!d.strong, readonly: !!d.readonly || !d.can_change, in_charge: !!d.can_change, nobody_approves: !!d.nobody_approves, teachers: d.teachers || [] };
  }

  function drawOne() {
    const d = SP.d, sp = d.special, ro = !d.can_change || d.readonly;
    const chip = chipClass({ label: d.label, status: sp.status });
    const cols = SP.form && !ro ? `<div class="cols"><div>${gridHTML(d.grid, spOpts())}${boxHTML(d.review, SP.date)}</div>${lessonFormHTML(SP.form, { classes: sp.classes || [], teachers: d.teachers, rooms: d.rooms, times: d.times, range: (sp.days || {})[SP.date] || [0, Math.max((d.times || []).length - 1, 0)],
      groups: groupChoices(d.grid, SP.form.classes, SP.form.p, SP.form.n, SP.form.group) })}</div>`
      : `<div>${gridHTML(d.grid, spOpts())}${boxHTML(d.review, SP.date)}</div>`;
    $("#main").innerHTML = `<div class="head"><div><h2>${esc(sp.name)} <span class="chip ${chip}">${esc(d.label)}</span></h2>
        <div class="muted small">${esc(fmtDate(sp.first))}${sp.first === sp.last ? "" : ` to ${esc(fmtDate(sp.last))}`} · ${esc((sp.classes || []).join(", "))} · teacher in charge ${esc(sp.in_charge || "")} ${sp.link ? `· <a href="${esc(sp.link)}" target="_blank" rel="noopener noreferrer">See the programme</a> ` : ""}· <a href="/specials/${esc(sp.id)}?date=${esc(SP.date)}">Back to the planner</a> · <a href="/specials">All special timetables</a></div></div>
      ${actionsHTML(d)}</div>
      ${editHTML(d, SP.edit)}${changesHTML(d)}${approvalHTML(sp, d.review, whoOf(d))}${stateHTML(d)}${copyHTML(d)}${daysHTML(SP.dates, SP.date, SP.dates.filter(x => !(sp.days || {})[x]))}${dayControlHTML(d)}
      <p class="msg bad" id="spMsg" role="status"></p>${cols}`;
  }

  function oneMsg(text) { const m = $("#spMsg"); if (m) m.textContent = text || ""; }

  async function loadOne(date) {
    const tok = ++SP.tok;
    const r = await api("GET", `/api/specials/${SP.id}${date ? `?date=${encodeURIComponent(date)}` : ""}`);
    if (tok !== SP.tok || r.status === 401) return false;
    if (!r.ok) { fail(r.status === 404 ? "That special timetable is not there any more." : r.j.error); return false; }
    SP.d = r.j; SP.date = r.j.grid.date;
    if (typeof history !== "undefined" && history.replaceState) history.replaceState(null, "", `${location.pathname}?view=classes&date=${encodeURIComponent(SP.date)}`);
    const days = Object.keys(r.j.special.days || {});
    if (!SP.dates.length || days.some(x => !SP.dates.includes(x))) await loadDates(days);
    drawOne();
    return true;
  }

  /* one tab per school date between its first and last day (a date taken out stays as a tab, to be put back); the days it holds if that cannot be asked */
  async function loadDates(days) {
    const sp = SP.d.special;
    const r = await api("GET", `/api/specials/school-days?first=${encodeURIComponent(sp.first)}&last=${encodeURIComponent(sp.last)}`);
    const all = r.ok && Array.isArray(r.j.dates) ? r.j.dates : [];
    SP.dates = Array.from(new Set(all.concat(days))).sort();
  }

  /* one saving step: the page's rev goes with it; the answer reloads the same date. A 409 says its sentence, then reloads. keepForm:
     a refusal is said in the open form (true: the lesson form; a selector: that line) */
  async function save(method, path, body, keepForm, onOk) {
    const q = saveRequest(SP.id, SP.d.rev, method, path, body);
    const r = await api(q.method, q.url, q.body);
    if (r.status === 401) return null;
    if (!r.ok) {
      const text = r.j.error || "That did not work. Try again.";
      if (r.status === 409) { SP.form = null; await loadOne(SP.date); oneMsg(text); return null; }
      if (keepForm) { const m = $(typeof keepForm === "string" ? keepForm : "#spLessonMsg"); if (m) m.textContent = text; } else oneMsg(text);
      return null;
    }
    SP.form = null;
    if (onOk && onOk() === "stop") return r.j;
    await loadOne(SP.date);
    return r.j;
  }

  function readLessonForm() {
    const f = SP.form, root = $("#spLesson");
    const v = k => root.querySelector(`[data-lf="${k}"]`);
    const body = { date: f.date, p: +v("p").value, n: +v("n").value, name: v("name").value,
      classes: Array.from(root.querySelectorAll("[data-lc]:checked")).map(x => x.getAttribute("data-lc")),
      teachers: Array.from(v("teachers").selectedOptions).map(o => o.value), room: v("room").value,
      group: v("group") ? v("group").value : f.group || ENTIRE, kind: v("brk") ? (v("brk").checked ? "break" : "") : f.kind || "" };     // R41: always sent, so the whole class can replace an old group
    if (f.id != null) body.id = f.id;
    return body;
  }

  /* R41: the lesson form's group choices for the classes ticked and the periods picked now, keeping what is chosen and the lesson's own group */
  function refreshGroups() {
    const root = $("#spLesson"), box = root && root.querySelector('[data-lf="group"]'); if (!box || !SP.form) return;
    const classes = Array.from(root.querySelectorAll("[data-lc]:checked")).map(x => x.getAttribute("data-lc"));
    const p = +root.querySelector('[data-lf="p"]').value, n = +root.querySelector('[data-lf="n"]').value, cur = box.value;
    const choices = groupChoices(SP.d.grid, classes, p, n, cur);
    if (!isWhole(SP.form.group) && !choices.some(c => c.value === SP.form.group)) choices.push({ value: SP.form.group, label: SP.form.group });
    box.innerHTML = groupOptions(choices, cur);
  }

  /* the Change form's values, as editRequest takes them */
  function readEdit() {
    const form = $("#spEdit"), f = k => (form.querySelector(`[data-f="${k}"]`) || { value: "" }).value;
    const ticked = attr => Array.from(form.querySelectorAll(`[${attr}]:checked`)).map(el => el.getAttribute(attr));
    const whole = !!$("[data-whole]", form).checked, some = !!$("[data-some]", form).checked;
    return { name: f("name"), who: { whole, levels: whole ? [] : ticked("data-level"), classes: whole || !some ? [] : ticked("data-class") },
      first: f("first"), last: f("last"), periods: (form.querySelector('input[name="periods"]:checked') || {}).value || "keep", from: +f("from"), to: +f("to") };
  }

  /* the lesson form just opened: brought into view (under the grid on a narrow page, R39) */
  function showForm() { const f = $("#spLesson"); if (f && f.scrollIntoView) f.scrollIntoView({ block: "nearest" }); }

  function cellOf(el) {
    const c = el.getAttribute("data-class"), q = +el.getAttribute("data-p");
    return { c, q, cell: SP.d.grid.classes.find(x => x.name === c).periods[q] };
  }

  /* a saving click: refused while another saving step runs; the saving buttons are off until the answer is in (those that were on come back on) */
  async function onOneClick(e) {
    const b = e.target.closest("[data-act]"); if (!b || b.disabled || !SP.d) return;
    const act = b.dataset.act;
    if (!enter(SP, act)) return;
    const off = SAVING.includes(act) ? Array.from(document.querySelectorAll("#main button[data-act]")).filter(x => SAVING.includes(x.dataset.act) && !x.disabled) : [];
    off.forEach(x => { x.disabled = true; });
    try { await onOneAct(e, b, act); }
    finally { if (SAVING.includes(act)) { SP.busy = false; off.forEach(x => { x.disabled = false; }); } }
  }

  async function onOneAct(e, b, act) {
    const ro = !SP.d.can_change || SP.d.readonly;
    if (act === "day") { SP.form = null; SP.copy = false; loadOne(b.dataset.date); return; }
    if (ro) return;
    if (act === "change") { const { c, q, cell } = cellOf(b); SP.form = formFromMain(SP.date, c, q, cell.mains, 0, +b.getAttribute("data-n") || 1); drawOne(); showForm(); }
    else if (act === "add") { const { c, q } = cellOf(b); SP.form = formFromEmpty(SP.date, c, q); drawOne(); showForm(); }
    else if (act === "edit") {
      const L = (SP.d.special.lessons || []).find(x => String(x.id) === b.dataset.id); if (!L) return;
      SP.form = formFromLesson(L); drawOne(); showForm();
    }
    else if (act === "back") { e.stopPropagation(); const { c, q } = cellOf(b); await save("POST", "/cells", { date: SP.date, class: c, periods: [q], kept: true }); }
    else if (act === "cancel") { SP.form = null; drawOne(); }
    else if (act === "save") {
      const body = readLessonForm(), f = SP.form, post = { lesson: body };
      if (f.frees && f.id == null) post.frees = f.frees;
      await save("POST", "/lessons", post, true);
    }
    else if (act === "delete") { if (SP.form.id != null) await save("DELETE", `/lessons/${SP.form.id}`); }
    else if (act === "copy") { SP.copy = true; drawOne(); }
    else if (act === "copy-cancel") { SP.copy = false; drawOne(); }
    else if (act === "copy-do") {
      const to = Array.from(document.querySelectorAll("[data-copy]:checked")).map(x => x.getAttribute("data-copy"));
      if (!to.length) { oneMsg("Tick a date to copy to."); return; }
      await save("POST", "/copy-day", { from: SP.date, to }, false, () => { SP.copy = false; });
    }
    else if (act === "send") { await save("POST", "/send", {}); }
    else if (act === "approve") { await save("POST", "/approve", {}); }
    else if (act === "send-back") {
      const note = ($("[data-note]") || { value: "" }).value.trim();
      if (!note) { oneMsg(NEEDS_NOTE); return; }
      await save("POST", "/send-back", { note });
    }
    else if (act === "withdraw") {
      if (!confirm(withdrawAsk(SP.d.special.name))) return;
      await save("POST", "/withdraw", {});
    }
    else if (act === "sp-edit") { SP.edit = true; drawOne(); const n = $('#spEdit [data-f="name"]'); if (n) n.focus(); showDays(); }
    else if (act === "sp-edit-cancel") { SP.edit = false; drawOne(); }
    else if (act === "sp-edit-save") {
      const body = editRequest(SP.d.special, readEdit());
      if (!Object.keys(body).length) { SP.edit = false; drawOne(); return; }
      const j = await save("PUT", "", body, "#spEditMsg", () => { SP.edit = false; SP.dates = []; return "stop"; });   // its dates may have moved: asked again
      if (!j) return;
      const sp = j.special || {};
      await loadOne(sp.first <= SP.date && SP.date <= sp.last ? SP.date : "");      // a date now outside it: its first day
      oneMsg(droppedText(j.dropped));
    }
    else if (act === "hand") {
      const name = ($("[data-hand]") || { value: "" }).value;
      if (!name) { oneMsg("Pick a teacher."); return; }
      await save("POST", "/in-charge", { name });
    }
    else if (act === "delete-special") {
      if (!confirm(`Delete the special timetable "${SP.d.special.name}"? Its lessons go with it and this cannot be undone.`)) return;
      await save("DELETE", "", undefined, false, () => { location.href = "/specials"; return "stop"; });
    }
  }

  /* a cell clicked or pressed Enter/Space acts as its button */
  function onOneKey(e) {
    if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("td[data-act]")) { e.preventDefault(); onOneClick({ target: e.target, stopPropagation() {} }); }
  }

  async function onOneChange(e) {
    const el = e.target; if (!SP.d) return;
    if (el.closest && el.closest("#spEdit")) { onChange(e); return; }      // the Change form: as the New form
    if (el.matches('input[name="spday"]')) {
      const times = SP.d.times || [], last = Math.max(times.length - 1, 0), root = $("#spDayCtl");
      const a = root.querySelector('[data-dp="from"]'), z = root.querySelector('[data-dp="to"]');
      if (el.value === "some") { a.disabled = z.disabled = false; return; }
      const held = (SP.d.special.lessons || []).filter(x => x.date === SP.date).length;
      const back = () => dayBack(root, dayState((SP.d.special.days || {})[SP.date], last));      // a day change that does not go ahead: the controls show the saved day again, nothing else is drawn
      if (el.value === "off" && held > 0 && !confirm(offAsk(SP.date, held))) { back(); return; }      // W7: No puts the radio back
      if (!enter(SP, "spday")) { back(); return; }
      a.disabled = z.disabled = true;
      try {
        const j = await save("POST", "/day", { date: SP.date, periods: el.value === "off" ? null : [0, last] });
        if (j) oneMsg(droppedText(j.dropped));
      } finally { SP.busy = false; }
    } else if (el.matches("[data-dp]")) {
      const root = $("#spDayCtl"), a = +root.querySelector('[data-dp="from"]').value, z = +root.querySelector('[data-dp="to"]').value;
      if (a > z) { oneMsg("Pick periods the day has."); return; }
      if (!enter(SP, "spday")) { dayBack(root, dayState((SP.d.special.days || {})[SP.date], Math.max((SP.d.times || []).length - 1, 0))); return; }
      try {
        const j = await save("POST", "/day", { date: SP.date, periods: [a, z] });
        if (j) oneMsg(droppedText(j.dropped));
      } finally { SP.busy = false; }
    } else if (el.matches('[data-lf="p"]') && SP.form) {
      const hi = ((SP.d.special.days || {})[SP.date] || [0, 0])[1], n = $('[data-lf="n"]'), p = +el.value, keep = +n.value;
      n.innerHTML = Array.from({ length: Math.max(hi - p + 1, 1) }, (_, i) => `<option value="${i + 1}"${i + 1 === keep ? " selected" : ""}>${i + 1}</option>`).join("");
      if (+n.value > hi - p + 1) n.value = String(Math.max(hi - p + 1, 1));
      refreshGroups();
    } else if ((el.matches('[data-lf="n"]') || el.matches("[data-lc]")) && SP.form) {
      refreshGroups();
    } else if (el.matches('[data-lf="main"]') && SP.form && SP.form.mains) {     // the name, teachers and room only: who in the class is its own choice (R41)
      const m = SP.form.mains[+el.value]; if (!m) return;
      $('[data-lf="name"]').value = m.subject; $('[data-lf="room"]').value = m.room || "";
      Array.from($('[data-lf="teachers"]').options).forEach(o => { o.selected = (m.teachers || []).includes(o.value); });
    }
  }

  function startOne(id) {
    SP.id = id;
    document.addEventListener("click", onOneClick);
    document.addEventListener("keydown", onOneKey);
    document.addEventListener("change", onOneChange);
    const q = new URLSearchParams(location.search).get("date");
    loadOne(q || "");
  }

  if (typeof document !== "undefined" && document.getElementById && document.getElementById("main")) {
    const one = /^\/specials\/([0-9a-f]{12})\/?$/.exec(location.pathname);     // the page of one special timetable, else the list
    if (one) startOne(one[1]);
    else {
      document.addEventListener("click", onClick);
      document.addEventListener("change", onChange);
      start();
    }
  }
})();
