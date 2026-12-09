"use strict";
/* Special timetables (/specials): the list of the ones this person may see and the New special timetable form.
   The helpers that make HTML (esc, rowHTML, listHTML, newFormHTML) are pure: Node tests them (tests/specials_page.test.js).
   The page of one special timetable (/specials/<id>) is added to this file by its own task. */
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

  /* Whole school, a tick per level, and Some classes… which opens the class ticks, grouped by level */
  function whoHTML(info) {
    const levels = info.levels || [], classes = info.classes || [];
    const order = levels.concat(classes.map(c => c[1]).filter((l, i, a) => a.indexOf(l) === i && !levels.includes(l)));
    const groups = order.map(l => ({ l, cs: classes.filter(c => c[1] === l) })).filter(g => g.cs.length)
      .map(g => `<div class="grp"><b>${esc(g.l)}</b>${g.cs.map(c => `<label class="tick"><input type="checkbox" data-class="${esc(c[0])}"> ${esc(c[0])}</label>`).join("")}</div>`).join("");
    return `<label class="tick"><input type="checkbox" data-whole> Whole school</label>${levels.map(l => `<label class="tick"><input type="checkbox" data-level="${esc(l)}"> ${esc(l)}</label>`).join("")}<label class="tick"><input type="checkbox" data-some> Some classes…</label>
      <div class="classes" id="spClasses" hidden>${groups || `<span class="muted small">The published timetable has no classes.</span>`}</div>`;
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
      <div class="row">${I.can_make ? `<button type="button" class="primary" data-act="open"${S.open ? " disabled" : ""}>+ New special timetable</button>` : ""}</div></div>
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
    location.href = "/specials/" + r.j.id;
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
    const el = e.target, form = el.closest && el.closest("#spForm"); if (!form) return;
    if (el.matches("[data-whole]") && el.checked) form.querySelectorAll("[data-level],[data-class]").forEach(x => { x.checked = false; });
    else if (el.matches("[data-level],[data-class]") && el.checked) $("[data-whole]", form).checked = false;
    if (el.matches("[data-some]")) $("#spClasses").hidden = !el.checked;
    if (el.matches('input[name="periods"]')) form.querySelectorAll('[data-f="from"],[data-f="to"]').forEach(x => { x.disabled = el.value !== "some"; });
    if (el.matches('[data-f="first"]')) { const l = $('[data-f="last"]'); l.value = lastFor(el.value, l.value); }
    if (el.matches('[data-f="first"],[data-f="last"]')) showDays();
  }

  if (typeof document !== "undefined" && document.getElementById && document.getElementById("main")) {
    document.addEventListener("click", onClick);
    document.addEventListener("change", onChange);
    start();
  }
})();
