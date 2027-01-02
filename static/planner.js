"use strict";
/* The special timetable planner: /specials/new (start from a blank day, a template or an Excel sheet) and /specials/<id> (the days, to drag
   activities on). Its sums are in planner-core.js, who is free in specials-free.js. Every change is drawn at once and saved a moment later,
   whole days at a time, one save after another (POST .../blocks). The class-by-class page is /specials/<id>?view=classes. */
(function () {
  const C = PlannerCore, esc = C.esc, ROW = 30;
  const $ = (s, el) => (el || document).querySelector(s), $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const WEEK = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const TILES = [["Class time", "own", "Own classrooms · Class Parents", 3], ["Hall talk", "hall", "Hall", 2], ["Workshop", "other", "Pick a place", 4], ["Recess", "break", "", 2], ["Lunch", "break", "", 2], ["Dismissal", "home", "No lessons after this", 0]];
  const CHANGED = "It was changed somewhere else, so this page was loaded again. Check your last change.";
  const NEW = "New activity";
  const fmt = iso => { const d = new Date(iso + "T00:00:00Z"); return `${WEEK[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };

  async function api(method, url, body) {
    let r, j = {};
    try {
      const o = { method, cache: "no-store", headers: {} };
      if (body instanceof FormData) o.body = body; else if (body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
      r = await fetch(url, o);
      try { j = await r.json(); } catch (e) { j = {}; }
    } catch (e) { return { ok: false, status: 0, j: { error: "Could not reach the server. Check the connection and try again." } }; }
    if (r.status === 401) location.href = "/login";
    return { ok: r.ok, status: r.status, j };
  }
  const wrong = r => r.j.error || "That did not work. Try again.";
  function fail(text) { $("#main").innerHTML = `<div class="card"><p class="msg bad">${esc(text)}</p><p><a href="/specials">All special timetables</a></p></div>`; }
  function toast(t) { const x = $("#toast"); x.textContent = t; x.style.display = "block"; clearTimeout(toast.t); toast.t = setTimeout(() => { x.style.display = "none"; }, Math.max(3200, t.length * 55)); }

  /* ================================================================ the start page */
  const N = { info: null, templates: [], school: false, pick: "blank", name: "", first: "", days: 1, levels: [], classes: null, sheet: null, file: null, busy: false, asked: 0 };

  function miniHTML(t) {
    const all = N.info.levels, NP = N.info.times.length, min = x => +x.slice(0, 2) * 60 + +x.slice(3), a = min(N.info.times[0][0]), z = min(N.info.times[NP - 1][1]);
    const half = Math.ceil(all.length / 2), who = { all, low: all.slice(0, half), high: all.slice(half), first: all.slice(0, 1), last: all.slice(1).slice(-1), middle: all.slice(1, -1) }, level = Object.fromEntries(N.info.classes);
    const bar = b => {
      const cols = b.who ? who[b.who] : [...new Set(b.levels.concat(b.classes.map(c => level[c])))].filter(l => all.includes(l));
      const top = b.who ? (b.start - a) / (z - a) : b.p / NP, tall = b.who ? (b.minutes === null ? 1 - top : b.minutes / (z - a)) : b.n / NP;
      return cols.map(l => `<i class="k-${C.kindOf(b)}" style="left:${all.indexOf(l) / all.length * 100}%;width:${100 / all.length}%;top:${top * 100}%;height:${tall * 100}%"></i>`).join("");
    };
    return `<span class="mini">${(t.days[0] || []).map(bar).join("")}</span>`;
  }

  function startHTML() {
    const I = N.info, card = (id, mini, name, note, tools) => `<div class="tslot"><button type="button" class="tcard ${N.pick === id ? "on" : ""}" data-t="${esc(id)}" aria-pressed="${N.pick === id}">${mini}<b>${esc(name)}</b><span class="muted">${esc(note)}</span></button>${tools || ""}</div>`;
    const note = t => t.ready ? t.note : `${t.days.length === 1 ? "1 day" : `${t.days.length} days`} · ${t.school ? "for the whole school" : "yours"}`;
    const tools = t => t.ready ? "" : `<div class="tools">${N.school ? `<button type="button" data-school="${esc(t.id)}" data-on="${t.school ? "" : "1"}">${t.school ? "Not for the school" : "For the whole school"}</button>` : ""}${N.school || (t.mine && !t.school) ? `<button type="button" data-gone="${esc(t.id)}">Delete</button>` : ""}</div>`;
    const x = N.pick === "excel" ? N.sheet : null, some = N.classes !== null;
    const when = x ? `<span>Dates</span><span>${x.first === x.last ? esc(fmt(x.first)) : `${esc(fmt(x.first))} to ${esc(fmt(x.last))}`}, from the sheet</span><span>Classes</span><span>${esc(x.levels.join(", ") || x.classes.join(", "))}, from the sheet</span>`
      : `<label for="fd">First day</label><div class="line"><input type="date" id="fd" value="${esc(N.first)}"><select id="nd" aria-label="How many days">${Array.from({ length: 10 }, (_, i) => i + 1).map(k => `<option value="${k}"${k === N.days ? " selected" : ""}>${k === 1 ? "1 day" : `${k} school days`}</option>`).join("")}</select></div>
        <span>${some ? "Classes" : "Levels"}</span><div class="line">${some ? I.classes.map(([c]) => `<button type="button" class="chip ${N.classes.includes(c) ? "on" : ""}" data-cl="${esc(c)}" aria-pressed="${N.classes.includes(c)}">${esc(c)}</button>`).join("") : I.levels.map(l => `<button type="button" class="chip ${N.levels.includes(l) ? "on" : ""}" data-lv="${esc(l)}" aria-pressed="${N.levels.includes(l)}">${esc(l)}</button>`).join("")}<button type="button" data-some="1">${some ? "Whole levels" : "Only some classes"}</button></div>`;
    return `<div class="line"><h1>New special timetable</h1><span class="grow"></span><a href="/specials">All special timetables</a></div><p class="muted">For any day that is different: a talk, a half day, a camp, orientation.</p>
      <h2>1. Start from</h2><div class="cards">${card("blank", `<span class="mini"></span>`, "Blank", "Normal lessons everywhere. Add what is different.")}${N.templates.map(t => card(t.id, miniHTML(t), t.name, note(t), tools(t))).join("")}${card("excel", `<span class="mini xl">.xlsx</span>`, "An Excel sheet", x ? `${N.file.name}` : "One you already have: time down the side, levels across")}</div>
      <input type="file" id="xf" accept=".xlsx" hidden>${N.tabs ? `<div class="box"><b>Which tab?</b> <span class="line" style="display:inline-flex">${N.tabs.map(t => `<button type="button" class="chip" data-tab="${esc(t)}">${esc(t)}</button>`).join("")}</span></div>` : ""}
      <h2>2. When and who</h2><div class="box f"><label for="nm">Name</label><input type="text" id="nm" maxlength="80" value="${esc(N.name)}" placeholder="What teachers will see">${when}</div>
      <p class="msg bad" id="nMsg" role="status"></p><p><button type="button" class="primary" id="go"${N.busy ? " disabled" : ""}>Open the planner</button></p>`;
  }
  function keepStart() { if ($("#nm")) N.name = $("#nm").value; if ($("#fd")) { N.first = $("#fd").value; N.days = +$("#nd").value; } }
  function drawStart(msg) {
    $("#main").innerHTML = startHTML(); $("#nMsg").textContent = msg || "";
    $$("[data-t]").forEach(b => { b.onclick = () => { keepStart(); N.tabs = null; if (b.dataset.t === "excel") { $("#xf").value = ""; $("#xf").click(); return; } N.pick = b.dataset.t; const t = N.templates.find(x => x.id === N.pick); N.days = t ? t.days.length : 1; drawStart(); }; });
    $$("[data-lv]").forEach(b => { b.onclick = () => { keepStart(); const l = b.dataset.lv; N.levels = N.levels.includes(l) ? N.levels.filter(x => x !== l) : N.info.levels.filter(x => x === l || N.levels.includes(x)); drawStart(); }; });
    $$("[data-cl]").forEach(b => { b.onclick = () => { keepStart(); const c = b.dataset.cl; N.classes = N.classes.includes(c) ? N.classes.filter(x => x !== c) : N.classes.concat(c); drawStart(); }; });
    $$("[data-some]").forEach(b => { b.onclick = () => { keepStart(); N.classes = N.classes === null ? [] : null; drawStart(); }; });
    $$("[data-tab]").forEach(b => { b.onclick = () => { keepStart(); readFile(b.dataset.tab); }; });
    $$("[data-gone]").forEach(b => { b.onclick = async () => { keepStart(); const t = N.templates.find(x => x.id === b.dataset.gone); if (!confirm(`Delete the template "${t.name}"? Special timetables made from it stay.`)) return; tookTemplates(await api("DELETE", `/api/special-templates/${t.id}`)); }; });
    $$("[data-school]").forEach(b => { b.onclick = async () => { keepStart(); tookTemplates(await api("POST", `/api/special-templates/${b.dataset.school}/school`, { school: !!b.dataset.on })); }; });
    $("#xf").onchange = e => { keepStart(); N.file = e.target.files[0] || null; if (N.file) readFile(); };
    $("#go").onclick = () => { keepStart(); create(); };
  }
  function tookTemplates(r) { if (r.ok) { N.templates = r.j.templates; if (N.pick !== "excel" && !N.templates.some(t => t.id === N.pick)) N.pick = "blank"; } drawStart(r.ok ? "" : wrong(r)); }
  async function askSheet(file, tab) { const f = new FormData(); f.append("file", file); if (tab) f.append("tab", tab); return api("POST", "/api/specials/sheet", f); }
  async function readFile(tab) {
    const r = await askSheet(N.file, tab);
    if (!r.ok) { N.tabs = null; return drawStart(wrong(r)); }
    if (!r.j.tab) { N.tabs = r.j.tabs; return drawStart(); }
    N.tabs = null;
    if (!r.j.first || !r.j.classes.length) return drawStart((r.j.left[0] || "Nothing on that sheet could be read."));
    N.sheet = r.j; N.pick = "excel"; if (!N.name.trim()) N.name = N.file.name.replace(/\.xlsx$/i, "").slice(0, 80); drawStart();
  }
  const whoOf = classes => {
    const I = N.info, full = I.levels.filter(l => I.classes.filter(c => c[1] === l).every(c => classes.includes(c[0]))), rest = classes.filter(c => !full.includes(Object.fromEntries(I.classes)[c]));
    return full.length === I.levels.length ? { whole: true } : { levels: full, classes: rest };
  };
  async function create() {
    if (N.busy) return;
    const say = t => { N.busy = false; drawStart(t); }, level = Object.fromEntries(N.info.classes), x = N.pick === "excel" ? N.sheet : null;
    const t = N.templates.find(y => y.id === N.pick), name = N.name.trim() || (t ? t.name : "");
    const classes = x ? x.classes : N.classes !== null ? N.classes : N.info.classes.map(c => c[0]).filter(c => N.levels.includes(level[c]));
    if (!name) return say("Give it a name.");
    if (!classes.length) return say("Pick who it is for.");
    if (!x && !N.first) return say("Pick the first day.");
    N.busy = true; $("#go").disabled = true;
    let first = x ? x.first : N.first, last = x ? x.last : first;
    if (!x) {
      const far = new Date(first + "T00:00:00Z"); far.setUTCDate(far.getUTCDate() + N.days * 2 + 60);
      const r = await api("GET", `/api/specials/school-days?first=${first}&last=${far.toISOString().slice(0, 10)}`);
      if (!r.ok) return say(wrong(r));
      if (r.j.dates[0] !== first) return say(r.j.dates.length ? `${fmt(first)} is not a school day. The next one is ${fmt(r.j.dates[0])}.` : `${fmt(first)} is not a school day.`);
      last = r.j.dates[Math.min(N.days, r.j.dates.length) - 1];
    }
    const r = await api("POST", "/api/specials", { name, who: whoOf(classes), first, last, periods: null, start: "main" });
    if (!r.ok) return say(wrong(r));
    history.replaceState(null, "", `/specials/${r.j.id}`); S.id = r.j.id;
    if (!await load()) return;
    if (x) preview(x);
    else if (t) await useTemplate(t.id);
  }
  async function startNew() {
    const [a, b] = await Promise.all([api("GET", "/api/specials"), api("GET", "/api/special-templates")]);
    if (!a.ok || !b.ok) return fail(wrong(a.ok ? b : a));
    N.info = a.j; N.templates = b.j.templates; N.school = b.j.school; N.levels = a.j.levels.slice();
    drawStart(a.j.calendar_ok ? "" : "Set the school calendar in Relief settings first: a special timetable needs to know which day a date is.");
  }

  /* ================================================================ the planner */
  const S = { id: "", d: null, rev: 0, day: "", dates: [], ctx: null, np: 0, first: 0, last: 0, sel: null, open: {}, undo: [], armed: null, drag: null, find: "", more: false, rooms: false, sheet: null,
    bars: {}, held: false, shut: false, dirty: new Set(), saving: false, timer: 0, failed: false, clashes: [], told: {}, saved: {}, seen: {}, loads: 0 };
  let nextKey = 1;
  const day = iso => S.d.days[iso || S.day], blocks = () => day().blocks, chosen = () => blocks().find(b => b.key === S.sel) || null, may = () => S.d.can_change;
  const keyed = b => Object.assign({ key: nextKey++ }, b);
  const cols = () => C.units(S.ctx.levels, S.open);

  async function load() {
    const r = await api("GET", `/api/specials/${S.id}/plan${S.day ? `?date=${S.day}` : ""}`);
    if (!r.ok) { fail(r.status === 404 ? "That special timetable is not there any more." : wrong(r)); return false; }
    const d = S.d = r.j; S.loads++;
    S.dates = Object.keys(d.days).sort(); S.rev = d.rev; S.np = d.times.length; S.clashes = d.clashes; S.dirty.clear(); S.failed = false; S.seen = {}; S.told = {};
    S.ctx = { parents: d.parents, homes: d.homes, parts: d.room_parts, times: d.times, levels: d.levels };
    S.dates.forEach(iso => { d.days[iso].blocks = d.days[iso].blocks.map(keyed); S.saved[iso] = C.clone(d.days[iso].blocks); });
    if (!S.dates.includes(S.day)) S.day = S.dates[0] || "";
    const open = S.dates.flatMap(iso => Object.values(d.days[iso].place).flatMap(q => q));
    S.first = open.length ? Math.max(0, Math.min(...open) - 1) : 0; S.last = open.length ? Math.max(...open) + 1 : S.np;
    S.undo = []; S.sel = null;      // an older day put back over what was just read would take out what someone else saved
    if (!S.dates.length) { fail("None of its dates is a school day. Change its dates on the class by class page."); return false; }
    draw(); return true;
  }
  /* past the first dates, who is free is asked for the date opened */
  async function people() { const iso = S.day; if (day().people || !may()) return; const r = await api("GET", `/api/specials/${S.id}/plan?date=${iso}`); if (r.ok) { day(iso).people = r.j.days[iso].people; S.seen = {}; if (S.day === iso) { paint(); panel(); } } }

  /* ---------------------------------------------------------------- saving and undo */
  function remember() { S.undo.push(C.clone(Object.fromEntries(S.dates.map(d => [d, day(d).blocks])))); if (S.undo.length > 60) S.undo.shift(); }
  function touched(...dates) { if (S.sheet) return; (dates.length ? dates : [S.day]).forEach(d => S.dirty.add(d)); clearTimeout(S.timer); S.timer = setTimeout(flush, 500); savedText(); }
  function savedText() { const x = $("#saved"); if (!x) return; x.textContent = S.sheet ? "Not saved yet" : S.failed ? "Not saved. Trying again…" : S.saving || S.dirty.size ? "Saving…" : "Saved"; x.className = `saved${S.failed ? " no" : ""}`; }
  async function flush() {
    clearTimeout(S.timer);
    if (S.saving) { const ok = await S.saving; return ok === true ? flush() : false; }      // whoever waits (Send, a template) waits for what was changed since, too
    if (!S.dirty.size || S.sheet) return true;
    S.saving = post([...S.dirty], []); savedText();
    const ok = await S.saving; S.saving = false; savedText();
    if (ok === "again") { S.timer = setTimeout(flush, 4000); return false; }
    if (S.dirty.size && ok) return flush();
    if (ok) told();
    return ok;
  }
  /* one save: these days whole. The server's numbers go on the blocks (and on undo's copies), so a day put back is the same day */
  async function post(dates, fresh, sheet) {
    dates.forEach(d => S.dirty.delete(d));
    const out = Object.fromEntries(dates.map(d => [d, C.clone(day(d).blocks).map(b => Object.assign(b, { name: b.name.trim() || NEW }))]));
    const r = await api("POST", `/api/specials/${S.id}/blocks`, { rev: S.rev, fresh, days: Object.fromEntries(dates.map(d => [d, out[d].map(C.sent)])) });
    if (r.ok) {
      S.failed = false; S.rev = r.j.special.rev; S.clashes = r.j.clashes; S.d.label = r.j.label; S.d.special.status = r.j.special.status; S.d.unsent = true;
      const ids = {}; dates.forEach(d => out[d].forEach((b, i) => { ids[b.key] = b.id = r.j.numbers[d][i]; }));
      const mark = b => { if (b.key in ids) b.id = ids[b.key]; };
      S.dates.forEach(d => day(d).blocks.forEach(mark)); S.undo.forEach(u => Object.values(u).forEach(bs => bs.forEach(mark)));
      dates.forEach(d => { S.saved[d] = out[d]; });
      Object.entries(r.j.empty || {}).forEach(([d, e]) => { day(d).empty = e; });
      headline(); says(); return true;
    }
    if (sheet) return r;
    if (r.status === 0 || r.status >= 500) { dates.forEach(d => S.dirty.add(d)); S.failed = true; return "again"; }
    if (r.status === 409) { await load(); toast(r.j.error || CHANGED); return false; }
    dates.forEach(d => { S.dirty.delete(d); day(d).blocks = C.clone(S.saved[d]); }); S.sel = null; draw(); toast(`Not saved: ${wrong(r)}`); return false;
  }
  function undo() {
    if (S.waits || ($("#wd") && $("#wd").open)) return;
    const was = S.undo.pop(); if (!was) return;
    const moved = S.dates.filter(d => JSON.stringify(day(d).blocks) !== JSON.stringify(was[d]));
    moved.forEach(d => { day(d).blocks = was[d]; }); if (!chosen()) S.sel = null;
    draw(); if (moved.length) touched(...moved);
  }
  /* what the server says approving this day would do (rooms in use, main lessons that make way) */
  async function told() { const iso = S.day, rev = S.rev; if (S.dirty.size || S.sheet) return; const r = await api("GET", `/api/specials/${S.id}?date=${iso}`); if (r.ok && r.j.rev === rev && r.j.review) { S.told = r.j.review.told; says(); } }

  /* ---------------------------------------------------------------- drawing */
  const sendText = () => { const s = S.d.special.status; return s === "waiting" ? "Send again" : s === "approved" || s === "changes" ? "Send changes for approval" : "Send for approval"; };
  const chip = () => { const s = S.d.special.status, l = S.d.label; return l === "Ended" ? "ended" : s === "waiting" || s === "changes" ? "waiting" : s === "approved" ? "approved" : s === "withdrawn" ? "withdrawn" : "draft"; };
  function headline() { const x = $("#state"); if (x) { x.textContent = S.d.label; x.className = `chip ${chip()}`; } const b = $("#send"); if (b) { b.textContent = sendText(); b.disabled = !S.d.unsent || !!S.sheet; } savedText(); }
  function draw() {
    const d = S.d, ro = !may(), classes = `/specials/${S.id}?view=classes&date=${S.day}`, one = S.dates.length < 2 || S.day === S.dates[S.dates.length - 1];
    const waiting = d.special.status === "waiting" || d.special.status === "changes";
    $("#main").innerHTML = `<div class="line"><h1>${esc(d.special.name)}</h1><span id="state"></span><span id="saved" class="saved" role="status"></span><span class="grow"></span>
        ${ro ? `<a href="${classes}">Class by class</a>` : `${d.ai ? `<button type="button" id="aib" aria-controls="aichat">Plan with AI</button>` : ""}<button type="button" id="un">Undo</button><details class="menu"><summary>Options</summary><div>
          <button type="button" id="copy"${one || S.sheet ? " disabled" : ""}>Copy this day to the next</button><button type="button" id="usetpl"${S.sheet ? " disabled" : ""}>Use a template from this day on</button><button type="button" id="tpl"${S.sheet ? " disabled" : ""}>Save as a template</button><button type="button" id="xl"${S.sheet ? " disabled" : ""}>Fill from an Excel sheet</button>
          <a href="${classes}">Class by class</a><a href="${classes}">Change its name, dates or classes</a><a href="/specials">All special timetables</a>${withdrawButton()}</div></details><input type="file" id="xf" accept=".xlsx" hidden>
          <button type="button" class="primary" id="send"></button>`}</div>
      ${d.approver && waiting ? `<div class="say hm"><b>Waiting for approval.</b> <a href="${classes}">See what it changes and approve it</a></div>` : ""}${!ro && waiting && d.nobody_approves ? `<div class="say hm">Nobody can approve it yet: no one has Events committee ticked on the Admin page today. Ask an admin.</div>` : ""}
${d.note ? `<div class="say no"><b>Sent back:</b> ${esc(d.note)}</div>` : ""}${d.checked.length ? `<div class="say hm"><b>${esc(d.checked[0])}</b><ul>${d.checked.slice(1).map(t => `<li>${esc(t)}</li>`).join("")}</ul></div>` : ""}
      <div class="line prog">${d.special.link ? `<a href="${esc(d.special.link)}" target="_blank" rel="noopener noreferrer">See the programme</a>${ro ? "" : `<button type="button" id="lk"${S.sheet ? " disabled" : ""}>Change the link</button>`}` : ro ? "" : `<button type="button" id="lk"${S.sheet ? " disabled" : ""}>Attach the programme</button>`}</div>
      ${ro ? "" : withdrawBox()}<div id="ask"></div><div id="sheet"></div>
      <div class="line" style="margin-top:10px">${S.dates.map(x => `<button type="button" class="chip ${x === S.day ? "on" : ""}" data-day="${x}" aria-pressed="${x === S.day}"${S.sheet && !S.sheet.dates.includes(x) ? ` disabled title="Not on the sheet. Put it in or cancel first."` : ""}>${esc(fmt(x))}</button>`).join("")}</div>
      <div id="say"></div>
      <div class="plan${ro ? " ro" : ""}">${ro ? "" : `<div class="pal"><h3>Drag onto the day</h3>${TILES.map((t, i) => `<button type="button" class="tile k-${t[1] === "hall" ? "place" : t[1]}" data-tile="${i}">${t[0]}${t[2] ? `<small>${t[2]}</small>` : ""}</button>`).join("")}<p class="muted">Or drag on an empty space to draw a block.</p></div>`}
        <div class="wrap"><div class="sheet"><div></div><div class="heads"></div><div class="times"></div><div class="area"></div></div><p class="muted" style="margin:8px 4px 0">Blank space means normal lessons as usual, and those teachers stay busy. Stripes are the usual recess and lunch. Where it says "nothing then", the normal lesson is taken out and nothing is in its place.</p><div id="told"></div></div>
        <div class="side"></div></div>`;
    $$("[data-day]").forEach(b => { b.onclick = () => { S.day = b.dataset.day; S.sel = null; draw(); people(); if (!S.told[S.day]) told(); }; });
    if (!ro) {
      $("#un").onclick = undo; $("#send").onclick = send; $("#copy").onclick = copyNext; $("#usetpl").onclick = askTemplate; $("#tpl").onclick = askSave; $("#lk").onclick = askLink;
      if (onIt()) { $("#wdb").onclick = () => $("#wd").showModal(); $("#wdno").onclick = () => $("#wd").close(); $("#wdyes").onclick = withdraw; $("#wd").oncancel = e => { if (S.leaving) e.preventDefault(); }; }
      $("#xl").onclick = () => { $("#xf").value = ""; $("#xf").click(); }; $("#xf").onchange = e => { if (e.target.files[0]) fillFrom(e.target.files[0]); };
      $$(".menu button").forEach(b => b.addEventListener("click", () => { $(".menu").open = false; }));
      $$("[data-tile]").forEach(b => { b.onpointerdown = e => tileDown(e, +b.dataset.tile, b); b.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); arm(+b.dataset.tile); } }; });
    }
    $(".area").onpointerdown = areaDown;
    headline(); sheetBox(); paint(); panel();
    if ($("#aib")) $("#aib").onclick = () => window.SpecialChat && window.SpecialChat.toggle();
    if (window.SpecialPlanner.drawn) window.SpecialPlanner.drawn();
  }

  const at = p => (p - S.first) * ROW;
  function paint() {
    const u = cols(), W = 100 / u.length, D = day(), list = D.blocks.slice().sort((a, b) => a.p - b.p || a.key - b.key), bad = found(S.day).bad, A = $(".area"), T = S.d.times, ro = !may();
    $(".sheet").style.setProperty("--minw", `${Math.max(300, 52 + u.length * 104)}px`);
    $(".heads").innerHTML = S.ctx.levels.map(([l, cs]) => S.open[l] ? cs.map((c, i) => `<div>${esc(c)}${i ? "" : `<button type="button" data-open="${esc(l)}">Join</button>`}</div>`).join("") : `<div>${esc(l)}${cs.length > 1 ? `<button type="button" data-open="${esc(l)}" title="Show each class of ${esc(l)}">Split</button>` : ""}</div>`).join("");
    $$("[data-open]").forEach(b => { b.onclick = () => { S.open[b.dataset.open] = !S.open[b.dataset.open]; paint(); }; });
    const rows = Array.from({ length: S.last - S.first }, (_, i) => S.first + i);
    $(".times").innerHTML = rows.map(p => `<div>${esc(T[p][0])}</div>`).join(""); A.style.height = `${rows.length * ROW}px`;
    let h = "";
    const none = (x, p) => x.classes.filter(c => (D.empty[c] || []).includes(p) && !D.blocks.some(b => b.classes.includes(c) && b.p <= p && p < b.p + b.n));      // its main lesson was taken out and nothing is there
    const word = { F: "assembly", R: "usual recess", U: "usual lunch" };
    u.forEach((x, i) => rows.forEach(p => {
      const code = D.codes[x.classes[0]] || "", ch = code[p] || ".", can = x.classes.some(c => (D.place[c] || []).includes(p)), brk = "RU".includes(ch), gone = none(x, p), again = !gone.length && C.resumes(D, x.classes, p);
      h += `<div class="cell ${can ? gone.length ? "none" : brk ? "br" : again ? "re" : "" : "as"}" style="left:${i * W}%;width:${W}%;top:${at(p)}px">${gone.length ? none(x, p - 1).join() !== gone.join() || p === S.first ? `nothing then${gone.length < x.classes.length ? `: ${esc(gone.join(", "))}` : ""}` : "" : again ? "Normal lessons resume" : word[ch] && (p === S.first || code[p - 1] !== ch) ? word[ch] : ""}</div>`;
    }));
    const by = u.map(x => C.lanes(list, x));
    list.forEach(b => C.pieces(b, u, by).forEach((s, k, ss) => {
      const w = (s.b - s.a + 1) * W, cs = u.slice(s.a, s.b + 1).flatMap(x => x.classes), i = D.blocks.indexOf(b);
      const part = s.full ? "" : b.classes.filter(c => cs.includes(c)).join(", "), where = b.own ? "Own classrooms" : b.places.join(", "), them = C.act(b) && D.people ? C.withThem(D, i, S.ctx) : b.teachers;
      const ppl = !them.length ? "" : them.length > 2 ? `${them.length} ${b.cps && !b.teachers.length ? "Class Parents" : "teachers"}` : them.join(", "), tm = `${C.start(T, b.p)} to ${C.end(T, b.p, b.n)}`, small = [part, where].filter(Boolean), tall = Math.min(b.n, S.last - b.p);
      h += `<div class="b k-${C.kindOf(b)}${b.key === S.sel ? " sel" : ""}${bad.has(b.key) ? " bad" : ""}${S.drag === b.key ? " drag" : ""}${b.n === 1 ? " one" : ""}" tabindex="0" role="button" aria-label="${esc(b.name)}, ${tm}" data-b="${b.key}" style="left:calc(${s.a * W + w * s.lane / s.of}% + 2px);width:calc(${w / s.of}% - 4px);top:${at(b.p) + 1}px;height:${tall * ROW - 2}px"><b>${esc(b.name)}${b.n === 1 && small.length ? `<span> · ${esc(small.join(" · "))}</span>` : ""}</b>${b.n > 1 ? small.map(t => `<div>${esc(t)}</div>`).join("") : ""}${b.n > 2 && ppl ? `<div>${esc(ppl)}</div>` : ""}${b.n > 3 && b.kind !== "home" ? `<div style="opacity:.7">${tm}</div>` : ""}${ro || b.kind === "home" ? "" : `<span class="h s" data-h="s"></span>`}${!ro && k === ss.length - 1 && s.full ? `<span class="h e" data-h="e"></span>` : ""}</div>`;
    }));
    A.innerHTML = h;
    $$(".b", A).forEach(e => { e.onkeydown = blockKey; });
    says();
  }
  /* a day's clashes and notes, worked out again only when its blocks change */
  function found(iso) { const k = JSON.stringify(day(iso).blocks), was = S.seen[iso]; if (was && was.k === k) return was.r; const r = C.problems(day(iso), S.ctx, fmt(iso)); S.seen[iso] = { k, r }; return r; }
  function says() {
    const box = $("#say"); if (!box || S.held) return;      // nothing above the day may move it while something is dragged
    const got = S.dates.map(iso => [iso, found(iso)]), out = got.flatMap(([iso, r]) => r.out.map(x => [iso, x])), notes = got.flatMap(([iso, r]) => r.notes.map(x => [iso, x]));
    const li = ([iso, x]) => `<li>${esc(x.text)}${x.key ? `<button type="button" data-show="${iso} ${x.key}">Show</button>` : ""}</li>`, list = (xs, k) => xs.slice(0, k).map(li).join("") + (xs.length > k ? `<li>and ${xs.length - k} more</li>` : "");
    const server = !out.length && !S.dirty.size && !S.sheet ? S.clashes : [], told = (S.told[S.day] || []).filter(t => !/(^Dismissal at| no recess or lunch)/.test(t));
    /* one line, always as high as it was: the first of each, and the rest under it once opened */
    const bar = (k, cls, title, xs, lis) => `<details class="say ${cls}" data-bar="${k}"${S.bars[k] ? " open" : ""}><summary><b>${title}</b><span>${esc(xs[0])}</span></summary><ul>${lis}</ul></details>`;
    box.innerHTML = (out.length ? bar("no", "no", `${out.length} to sort out before sending`, out.map(x => x[1].text), list(out, 12)) : server.length ? bar("no", "no", `${server.length} to sort out before sending`, server, server.slice(0, 12).map(t => `<li>${esc(t)}</li>`).join("")) : `<div class="say ok">No clashes.</div>`)
      + (notes.length ? bar("hm", "hm", `${notes.length} worth a look`, notes.map(x => x[1].text), `${list(notes, 12)}<li class="muted">You can still send it with these.</li>`) : "");
    $$("[data-bar]", box).forEach(d => { d.ontoggle = () => { S.bars[d.dataset.bar] = d.open; }; });
    $("#told").innerHTML = told.length && !S.sheet ? `<details class="muted"><summary>What this changes on ${esc(fmt(S.day))}</summary><ul>${told.map(t => `<li>${esc(t)}</li>`).join("")}</ul></details>` : "";
    $$("[data-show]", box).forEach(b => { b.onclick = () => { const [iso, k] = b.dataset.show.split(" "); show(iso, +k); }; });
    const s = $("#send"); if (s) s.title = out.length || server.length ? "Sort out the red items first" : "";
    const un = $("#un"); if (un) un.disabled = !S.undo.length;
  }
  function show(iso, key) { if (S.sheet && !S.sheet.dates.includes(iso)) return toast("That day is not on the sheet. Put the sheet in or cancel first."); S.day = iso; S.sel = key; draw(); const e = $(`[data-b="${key}"]`); if (e && e.scrollIntoView) e.scrollIntoView({ block: "center" }); people(); }
  function choose(key) { if (S.sel !== key) { S.find = ""; S.more = S.rooms = false; } S.sel = key; S.shut = false; paint(); panel(); }
  function change(f) { remember(); f(); touched(); paint(); panel(); }
  function remove(key) { change(() => { day().blocks = blocks().filter(b => b.key !== key); S.sel = null; }); toast("Deleted. Undo puts it back."); }
  function put(b, to) { if (!to) return false; b.p = to.p; b.n = to.n; return true; }
  const noFit = b => toast(`${C.some(b.classes, "classes")} cannot have it then: that is assembly, or after the day ends.`);
  function blockKey(e) {
    const b = blocks().find(x => x.key === +e.currentTarget.dataset.b), k = e.key; if (!b) return;
    if (k === "Enter" || k === " ") { e.preventDefault(); choose(b.key); return; }
    if (!may()) return;
    if (k === "Delete" || k === "Backspace") { e.preventDefault(); remove(b.key); return; }
    if (k !== "ArrowDown" && k !== "ArrowUp") return;
    e.preventDefault(); const by = k === "ArrowDown" ? 1 : -1;
    if (e.shiftKey && b.kind !== "home") change(() => { b.n = C.stretch(b, b.n + by, day().place, S.np); });
    else { const to = C.moveTo(b, b.p + by, day().place, S.np); if (!to) return noFit(b); change(() => put(b, to)); }
    S.sel = b.key; paint(); panel(); const f = $(`[data-b="${b.key}"]`); if (f) f.focus();
  }

  /* ---------------------------------------------------------------- the panel */
  function panel(focus) {
    const s = $(".side"), b = chosen(), D = day(), T = S.d.times; s.classList.toggle("open", !!b && !S.shut);
    if (!b) { s.innerHTML = `<h3>Nothing selected</h3><p class="muted">Click a block to ${may() ? "change its name, place or teachers. Drag it to move it. Drag its bottom edge to make it longer, or its right edge to add levels" : "see who is with it and where"}.</p>`; return; }
    const act = C.act(b), title = { home: "Dismissal", break: "Break", free: "Nothing then" }[b.kind] || "Activity", tm = `${C.start(T, b.p)} to ${C.end(T, b.p, b.n)}`;
    if (!may()) { s.innerHTML = `<button type="button" class="closeside" id="cl">Done</button><h3>${esc(b.name)}</h3><p>${tm}<br>${esc(b.classes.join(", "))}</p>${act ? `<p>${esc(b.own ? "Own classrooms" : b.places.join(", ") || "No place given")}</p><p>${esc(b.rows ? [...new Set(b.rows.flatMap(r => r.teachers))].join(", ") : "")}</p>` : ""}`; $("#cl").onclick = () => choose(null); return; }
    const on = x => x ? "on" : "", usable = p => b.classes.every(c => (D.place[c] || []).includes(p));
    s.innerHTML = `<button type="button" class="closeside" id="cl">Done</button><h3>${title}</h3>
      ${b.kind === "home" ? "" : `<label for="bn">Name</label><input type="text" id="bn" maxlength="80" value="${esc(b.name)}">`}
      <label>Time</label><div class="line"><select id="bp" aria-label="Starts">${T.map((t, i) => usable(i) || i === b.p ? `<option value="${i}"${i === b.p ? " selected" : ""}>${esc(t[0])}</option>` : "").join("")}</select>${b.kind === "home" ? "" : `<button type="button" id="mi" aria-label="Shorter">−</button><span>to ${esc(C.end(T, b.p, b.n))}</span><button type="button" id="pl" aria-label="Longer">+</button>`}</div>
      ${act ? `<label>Where (tap all that apply)</label>${placesHTML(b)}${whoHTML(b)}` : ""}${b.group && b.group !== C.ENTIRE ? `<p class="muted">Only for students in ${esc(b.group)}. Change that on the class by class page.</p>` : ""}
      <label>Classes</label>${S.ctx.levels.map(([l, cs]) => `<div><button type="button" class="chip ${on(cs.every(c => b.classes.includes(c)))}" data-l="${esc(l)}" aria-pressed="${cs.every(c => b.classes.includes(c))}"><b>${esc(l)}</b></button>${cs.map(c => `<button type="button" class="chip ${on(b.classes.includes(c))}" data-c="${esc(c)}" aria-pressed="${b.classes.includes(c)}">${esc(c)}</button>`).join("")}</div>`).join("")}
      <div class="line" style="margin-top:12px"><button type="button" id="du">Duplicate</button><button type="button" class="danger" id="de">Delete</button></div>`;
    $("#cl").onclick = () => { S.shut = true; panel(); };      // on a phone the panel lies over the day: Done puts it away and the block stays chosen, to drag
    const n = $("#bn"); if (n) {
      let had = b.name; n.onfocus = () => { had = b.name; };
      n.oninput = () => { if (b.name === had) remember(); b.name = n.value; if (n.value.trim()) touched(); paint(); };
      n.onblur = () => { if (!n.value.trim()) { b.name = had.trim() || NEW; n.value = b.name; touched(); paint(); } };
      n.onkeydown = e => { if (e.key === "Enter") n.blur(); }; if (focus) { n.focus(); n.select(); }
    }
    $("#bp").onchange = e => { const to = C.moveTo(b, +e.target.value, D.place, S.np); if (to) change(() => put(b, to)); else { noFit(b); panel(); } };
    if ($("#mi")) { $("#mi").onclick = () => change(() => { b.n = C.stretch(b, b.n - 1, D.place, S.np); }); $("#pl").onclick = () => { const k = C.stretch(b, b.n + 1, D.place, S.np); if (k === b.n) return noFit(b); change(() => { b.n = k; }); }; }
    $$("[data-own]", s).forEach(x => { x.onclick = () => change(() => { b.own = !b.own; if (b.own) { b.places = []; if (!b.teachers.length) b.cps = true; } }); });
    $$("[data-pl]", s).forEach(x => { x.onclick = () => change(() => { const p = x.dataset.pl; b.own = false; b.places = b.places.includes(p) ? b.places.filter(y => y !== p) : b.places.concat(p); }); });
    if ($("#mr")) $("#mr").onclick = () => { S.rooms = !S.rooms; panel(); };
    whoClicks(b, s);
    const set = cs => { if (!cs.length) return toast("An activity needs at least one class."); const order = S.ctx.levels.flatMap(l => l[1]), next = Object.assign({}, b, { classes: order.filter(c => cs.includes(c)) }); if (!C.fits(next, D.place)) return noFit(next); change(() => { b.classes = next.classes; }); };
    $$("[data-c]", s).forEach(x => { x.onclick = () => set(b.classes.includes(x.dataset.c) ? b.classes.filter(c => c !== x.dataset.c) : b.classes.concat(x.dataset.c)); });
    $$("[data-l]", s).forEach(x => { x.onclick = () => { const cs = S.ctx.levels.find(l => l[0] === x.dataset.l)[1]; set(cs.every(c => b.classes.includes(c)) ? b.classes.filter(c => !cs.includes(c)) : b.classes.concat(cs)); }; });
    $("#du").onclick = () => { const c = Object.assign(C.clone(b), { key: nextKey++, id: null }), to = C.moveTo(c, b.p + b.n, D.place, S.np, 3) || C.moveTo(c, b.p, D.place, S.np); change(() => { put(c, to); blocks().push(c); S.sel = c.key; }); };
    $("#de").onclick = () => remove(b.key);
  }
  /* own classrooms, the places it has, then the big ones; classrooms after "All rooms" */
  function placesHTML(b) {
    const chip = p => `<button type="button" class="chip ${b.places.includes(p) ? "on" : ""}" data-pl="${esc(p)}" aria-pressed="${b.places.includes(p)}">${esc(p)}</button>`, all = S.d.rooms, big = all.filter(r => r[1] !== "classroom").map(r => r[0]), rest = all.filter(r => r[1] === "classroom").map(r => r[0]);
    const first = [...new Set(big.filter(p => /hall|gym|studio|field|court|library|theat|lt|room$/i.test(p)).slice(0, 8).concat(b.places))];
    return `<button type="button" class="chip ${b.own ? "on" : ""}" data-own="1" aria-pressed="${!!b.own}">Own classrooms</button>${first.map(chip).join("")}${S.rooms ? big.concat(rest).filter(p => !first.includes(p)).map(chip).join("") : ""}<button type="button" id="mr" style="padding:2px 10px;font-size:13px">${S.rooms ? "Fewer rooms" : "All rooms"}</button>`;
  }
  /* who can be with it: its classes' Class Parents, teachers of its levels, the rest; only those free then */
  function whoHTML(b) {
    const D = day(); if (!D.people) return `<label>Who is with them</label><p class="muted">${b.teachers.map(esc).join(", ") || "Loading…"}</p>`;
    const i = D.blocks.indexOf(b), level = Object.fromEntries(S.ctx.levels.flatMap(([l, cs]) => cs.map(c => [c, l]))), got = C.freeList(D.people, D.blocks, i, S.ctx.parents, level, D.empty), them = C.withThem(D, i, S.ctx), cps = C.cpsOf(b, S.ctx);
    const q = S.find.trim().toLowerCase(), fit = t => !q || t.toLowerCase().includes(q), has = t => them.includes(t);
    const tag = t => { const cs = b.classes.filter(c => (S.ctx.parents[c] || []).includes(t)); return cs.length ? ` <small>${esc(cs.join(", "))}</small>` : ""; };
    const chip = x => `<button type="button" class="chip ${has(x.name) ? "on" : ""}" data-wh="${esc(x.name)}" aria-pressed="${has(x.name)}">${esc(x.name)}${tag(x.name) || (x.freed ? " <small>freed</small>" : "")}</button>`;
    const listed = got.groups.flatMap(g => g.people.map(x => x.name)), extra = b.teachers.filter(t => !listed.includes(t)).map(name => ({ name })), g = k => (got.groups.find(k) || { people: [] }).people.filter(x => fit(x.name));
    const g1 = g(x => x.title === "Class Parents"), g2 = g(x => x.title.startsWith("Teachers of")), g3 = g(x => x.title === "Other teachers"), full = q || S.more, head = (t, n) => `<div class="gh">${esc(t)} <span class="muted">${n} free</span></div>`;
    const busy = got.not.filter(x => !b.teachers.includes(x.name) && fit(x.name)), mine = busy.filter(x => cps.includes(x.name)), T = S.d.times;
    return `<label for="fi">Who is with them${them.length ? ` · ${them.length} chosen` : ""}</label><input type="text" id="fi" placeholder="Find a teacher" value="${esc(S.find)}"><div class="who">${extra.length ? `<div class="gh">Chosen, not free then</div>${extra.map(chip).join("")}` : ""}
      ${head("Class Parents", g1.length)}${cps.length && !q ? `<button type="button" class="chip ${b.cps ? "on" : ""}" data-cp="1" aria-pressed="${!!b.cps}"><b>All of them</b></button>` : ""}${g1.map(chip).join("")}
      ${head(`Teach ${[...new Set(b.classes.map(c => level[c]))].join(", ")}`, g2.length)}${(full ? g2 : g2.slice(0, 8).concat(g2.slice(8).filter(x => has(x.name)))).map(chip).join("")}
      ${full ? head("Other teachers", g3.length) + g3.map(chip).join("") : g3.filter(x => has(x.name)).map(chip).join("")}
      ${!q && (g2.length > 8 || g3.length) ? `<button type="button" id="mo" style="padding:2px 10px;font-size:13px">${S.more ? "Show fewer" : `Show ${Math.max(0, g2.length - 8) + g3.length} more`}</button>` : ""}</div>
      ${busy.length ? `<details class="muted"><summary>${busy.length} not free from ${esc(C.start(T, b.p))} to ${esc(C.end(T, b.p, b.n))}${mine.length ? `, ${mine.length} of them Class Parents here` : ""}</summary>${mine.concat(busy.filter(x => !mine.includes(x))).map(x => `<div>${esc(x.name)}${tag(x.name)}: ${esc(x.why)}</div>`).join("")}</details>` : ""}`;
  }
  function whoClicks(b, s) {
    const D = day(), y = () => { const w = $(".who"); return w ? w.scrollTop : 0; }, back = v => { const w = $(".who"); if (w) w.scrollTop = v; };
    $$("[data-cp]", s).forEach(x => { x.onclick = () => { const v = y(), cps = C.cpsOf(b, S.ctx); change(() => { b.cps = !b.cps; if (b.cps) b.teachers = b.teachers.filter(t => !cps.includes(t)); }); back(v); }; });
    $$("[data-wh]", s).forEach(x => { x.onclick = () => {
      const t = x.dataset.wh, v = y(), them = C.withThem(D, D.blocks.indexOf(b), S.ctx);
      change(() => { if (b.cps && them.includes(t) && !b.teachers.includes(t)) { b.cps = false; b.teachers = them.filter(w => w !== t); } else b.teachers = b.teachers.includes(t) ? b.teachers.filter(w => w !== t) : b.teachers.concat(t); }); back(v);
    }; });
    const f = $("#fi"); if (f) f.oninput = () => { S.find = f.value; panel(); const g = $("#fi"); g.focus(); g.setSelectionRange(S.find.length, S.find.length); };
    if ($("#mo")) $("#mo").onclick = () => { S.more = !S.more; panel(); };
  }

  /* ---------------------------------------------------------------- the pointer: a mouse, a pen or a finger */
  function spot(e) { const r = $(".area").getBoundingClientRect(), u = cols(); return { i: Math.max(0, Math.min(u.length - 1, Math.floor((e.clientX - r.left) / r.width * u.length))), p: Math.max(S.first, Math.min(S.last - 1, S.first + Math.floor((e.clientY - r.top) / ROW))), inside: e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom }; }
  function track(move, up) {
    const loads = S.loads;      // the days were read again while it was held: what is held is no longer on them, so it ends as a drag called off
    S.held = true; const stop = (e, gone) => { S.held = false; removeEventListener("pointermove", move); removeEventListener("pointerup", end); removeEventListener("pointercancel", cancel); up(e, gone || S.loads !== loads); }, end = e => stop(e, false), cancel = e => stop(e, true);
    addEventListener("pointermove", move); addEventListener("pointerup", end); addEventListener("pointercancel", cancel);
  }
  const block = o => Object.assign({ key: nextKey++, id: null, p: 0, n: 1, name: NEW, kind: "", own: false, places: [], cps: false, teachers: [], classes: [], group: C.ENTIRE }, o);
  function make(t, w) {
    const x = TILES[t], hall = S.d.rooms.map(r => r[0]).find(r => /^hall$/i.test(r)) || S.d.rooms.map(r => r[0]).find(r => /hall/i.test(r));
    const b = block({ p: w.p, n: x[3] || 1, name: x[0], kind: x[1] === "break" || x[1] === "home" ? x[1] : "", own: x[1] === "own", cps: x[1] === "own", places: x[1] === "hall" && hall ? [hall] : [], classes: cols()[w.i].classes.slice() });
    let to = null; for (let k = b.n; k > 0 && !to; k--) to = C.moveTo(Object.assign({}, b, { n: k }), w.p, day().place, S.np, k === 1 ? 2 : 0);
    if (!to) return noFit(b);
    change(() => { put(b, to); blocks().push(b); S.sel = b.key; });
  }
  function arm(i) { S.armed = S.armed === i ? null : i; $$("[data-tile]").forEach(b => b.classList.toggle("armed", +b.dataset.tile === S.armed)); if (S.armed !== null) toast(`Now tap where ${TILES[i][0]} goes.`); }
  function tileDown(e, i, el) {
    const g = $("#ghost"), x0 = e.clientX, y0 = e.clientY; let moved = false; if (e.pointerType === "mouse") e.preventDefault();
    track(ev => { if (!moved && Math.hypot(ev.clientX - x0, ev.clientY - y0) < 6) return; moved = true; g.className = el.className.replace("tile", ""); g.textContent = TILES[i][0]; Object.assign(g.style, { display: "block", left: `${ev.clientX + 8}px`, top: `${ev.clientY + 8}px` }); },
      (ev, gone) => { g.style.display = "none"; if (gone) return; if (!moved) return arm(i); const w = spot(ev); if (w.inside) make(i, w); });
  }
  function areaDown(e) {
    if (e.button) return;
    const w = spot(e), el = e.target.closest(".b"), D = day();
    if (!may()) { if (el) choose(+el.dataset.b); return; }
    if (S.armed !== null) { const t = S.armed; arm(t); make(t, w); return; }
    if (!el) {
      if (e.pointerType !== "mouse") { const x = e.clientX, y = e.clientY; track(() => {}, (ev, gone) => { if (!gone && Math.hypot(ev.clientX - x, ev.clientY - y) < 8) { if (S.sel !== null) return choose(null); addNew(w); } }); return; }
      e.preventDefault(); let to = w; const b = block({}), was = C.clone(blocks());
      const set = () => { const a = Math.min(w.i, to.i), z = Math.max(w.i, to.i), next = Object.assign({}, b, { p: Math.min(w.p, to.p), n: Math.abs(w.p - to.p) + 1, classes: cols().slice(a, z + 1).flatMap(x => x.classes) }); if (C.fits(next, D.place)) Object.assign(b, next); };
      set(); if (!b.classes.length) return noFit({ classes: cols()[w.i].classes });
      remember(); D.blocks.push(b); S.sel = b.key; paint();
      track(ev => { to = spot(ev); set(); paint(); }, (ev, gone) => { if (gone) { D.blocks = was; S.undo.pop(); S.sel = null; return paint(); } if (b.n === 1) b.n = C.stretch(b, 2, D.place, S.np); touched(); paint(); panel(true); });
      return;
    }
    if (e.pointerType !== "mouse" && +el.dataset.b !== S.sel) { const x = e.clientX, y = e.clientY; track(() => {}, (ev, gone) => { if (!gone && Math.hypot(ev.clientX - x, ev.clientY - y) < 8) choose(+el.dataset.b); }); return; }      // a finger: a tap chooses it, then it can be dragged; a swipe scrolls the page
    e.preventDefault(); const b = blocks().find(x => x.key === +el.dataset.b), h = e.target.dataset.h, b0 = C.clone(b), u = cols(), was = C.clone(Object.fromEntries(S.dates.map(d => [d, day(d).blocks])));
    const cover = u.map((x, i) => x.classes.every(c => b0.classes.includes(c)) ? i : -1).filter(i => i >= 0), whole = cover.flatMap(i => u[i].classes).length === b0.classes.length; let moved = false, last = "";
    track(ev => {
      const q = spot(ev), k = `${q.i} ${q.p}`; if (k === last || (!moved && q.i === w.i && q.p === w.p)) return; last = k; moved = true; S.drag = b.key;
      if (h === "s") b.n = C.stretch(Object.assign({}, b0, { n: 1 }), Math.max(1, q.p - b0.p + 1), D.place, S.np);
      else if (h === "e") { const next = Object.assign({}, b, { classes: u.slice(cover[0], Math.max(cover[0], q.i) + 1).flatMap(x => x.classes) }); if (C.fits(next, D.place)) b.classes = next.classes; }
      else {
        const lo = cover[0], hi = cover[cover.length - 1], dx = whole ? Math.max(-lo, Math.min(u.length - 1 - hi, q.i - w.i)) : 0, next = Object.assign({}, b0, whole ? { classes: cover.flatMap(i => u[i + dx].classes) } : {});
        const to = C.moveTo(next, b0.p + q.p - w.p, D.place, S.np, 1); if (to) Object.assign(b, { p: to.p, n: to.n, classes: to.classes });
      }
      S.sel = b.key; paint();
    }, (ev, gone) => { S.drag = null; if (gone) Object.assign(b, b0); else if (JSON.stringify(b) !== JSON.stringify(b0)) { S.undo.push(was); touched(); } choose(b.key); if (moved && e.pointerType !== "mouse") { S.shut = true; panel(); } });
  }
  function addNew(w) { const b = block({ n: 2, classes: cols()[w.i].classes.slice() }), to = C.moveTo(b, w.p, day().place, S.np) || C.moveTo(Object.assign({}, b, { n: 1 }), w.p, day().place, S.np); if (!to) return noFit(b); change(() => { put(b, to); blocks().push(b); S.sel = b.key; }); panel(true); }

  /* ---------------------------------------------------------------- whole days: copy, templates, a sheet, sending */
  function copyNext() {
    const from = S.day, to = S.dates[S.dates.indexOf(from) + 1]; if (!to) return;
    const lost = [], got = blocks().map(b => Object.assign(C.clone(b), { key: nextKey++, id: null })).filter(b => { const ok = C.fits(b, day(to).place); if (!ok) lost.push(b.name); return ok; });
    remember(); day(to).blocks = got; S.day = to; S.sel = null; draw(); touched(to); people();
    toast(lost.length ? `Copied to ${fmt(to)}, but these do not fit that day: ${lost.join(", ")}.` : `Copied to ${fmt(to)}. Undo puts it back.`);
  }
  function ask(html, on) { const x = $("#ask"); x.innerHTML = html ? `<div class="box"><div class="line">${html}<button type="button" id="askno">Cancel</button></div><p class="msg bad" id="askMsg" role="status"></p></div>` : ""; if (html) { $("#askno").onclick = () => ask(""); on(); } }
  function askSave() {
    ask(`<label for="tn">Name of the template</label><input type="text" id="tn" maxlength="60" value="${esc(S.d.special.name)}"><button type="button" class="primary" id="tgo">Save as a template</button>`, () => {
      $("#tn").focus(); $("#tgo").onclick = async () => { const name = $("#tn").value; if (await flush() !== true) return; const r = await api("POST", "/api/special-templates", { special: S.id, name }); if (!r.ok) { $("#askMsg").textContent = wrong(r); return; } ask(""); toast("Saved. It is on the New special timetable page, ready for any date."); };
    });
  }
  function askLink() {
    const had = S.d.special.link || "";
    ask(`<label for="lv">Link to the programme</label><input type="url" id="lv" maxlength="1000" style="flex:1;min-width:220px" placeholder="Paste a Google Drive, OneDrive or other web link" value="${esc(had)}"><button type="button" class="primary" id="lgo">Save</button>${had ? `<button type="button" id="lno">Take it off</button>` : ""}<p class="muted" style="order:9;flex-basis:100%;margin:4px 0 0">Everyone who sees this special timetable sees the link once it is approved, students too. Check that the file is shared with them.</p>`, () => {
      const save = async link => {
        if (S.sheet) { $("#askMsg").textContent = "Put the sheet in or cancel it first."; return; }
        if (await flush() !== true) return;
        const r = await api("POST", `/api/specials/${S.id}/link`, { rev: S.rev, link }); if (!r.ok) { if (r.status === 409) { await load(); return toast(wrong(r)); } $("#askMsg").textContent = wrong(r); return; }
        if (await load()) toast(link.trim() ? "Link saved." : "Link taken off.");
      };
      $("#lv").focus(); $("#lv").onkeydown = e => { if (e.key === "Enter") save($("#lv").value); }; $("#lgo").onclick = () => $("#lv").value.trim() ? save($("#lv").value) : ($("#askMsg").textContent = "Paste a link first."); if (had) $("#lno").onclick = () => save("");
    });
  }
  async function askTemplate() {
    const r = await api("GET", "/api/special-templates"); if (!r.ok) return toast(wrong(r));
    ask(`<label for="ts">Use</label><select id="ts">${r.j.templates.map(t => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join("")}</select><span>from ${esc(fmt(S.day))}, in place of what is there</span><button type="button" class="primary" id="tuse">Use it</button>`, () => { $("#tuse").onclick = () => { const id = $("#ts").value; ask(""); useTemplate(id); }; });
  }
  async function useTemplate(id) {
    const r = await api("POST", `/api/specials/${S.id}/template`, { template: id, date: S.day }); if (!r.ok) return toast(wrong(r));
    const dates = Object.keys(r.j.days).filter(d => S.d.days[d]); if (!dates.length) return toast(r.j.gone.join(" ") || "Nothing on it fits these days.");
    remember(); dates.forEach(d => { day(d).blocks = r.j.days[d].map(keyed); }); S.sel = null; draw(); touched(...dates);
    if (r.j.gone.length) toast(`Not everything fitted: ${r.j.gone.join(" ")}`);
  }
  async function send() {
    if (S.sheet) return;
    if (S.dates.some(d => found(d).out.length)) return toast("Sort out the red items first.");
    if (await flush() !== true) return toast("Your last change is not saved yet. Try again in a moment.");
    const r = await api("POST", `/api/specials/${S.id}/send`, { rev: S.rev }); if (!r.ok) { if (r.status === 409) await load(); return toast(wrong(r)); }
    await load(); toast("Sent to the Events committee. Nothing changes on the timetable until they approve it.");
  }

  /* taking it off the timetable: in Options while it is on it, for the Events committee signed in with a password or Google (as the server asks);
     anyone else who can change it sees why they cannot. Nothing is sent until the pop-up is answered */
  const onIt = () => S.d.special.status === "approved" || S.d.special.status === "changes";
  function withdrawButton() {
    if (!onIt()) return "";
    const why = !S.d.approver ? "Only the Events committee can withdraw it" : !S.d.strong ? "Sign in with your password first" : "";
    return `<button type="button" id="wdb" class="danger"${why || S.sheet ? " disabled" : ""}>Withdraw…${why ? `<small>${why}</small>` : ""}</button>`;
  }
  function withdrawBox() {
    return onIt() ? `<dialog id="wd" aria-labelledby="wdt"><h2 id="wdt">Withdraw “${esc(S.d.special.name)}”?</h2>
      <ul><li>It comes off the timetable at once, for everyone and on all its dates, past ones too.</li><li>Relief asked for because of it, from today on, is cancelled.</li><li>It is not deleted. You can send it for approval again later.</li></ul>
      <div class="line"><span class="grow"></span><button type="button" id="wdno">Keep it</button><button type="button" id="wdyes" class="stop">Withdraw</button></div></dialog>` : "";
  }
  async function withdraw() {
    if (S.leaving || S.waits) return;
    S.leaving = true; $("#wdno").disabled = $("#wdyes").disabled = true;      // once pressed it goes through: Keep it can no longer be pressed
    try {
      const box = $("#wd");
      if (await flush() !== true) {                          // drawn again: the page has said why itself
        if ($("#wd") !== box) return;
        box.close(); return toast("Your last change is not saved yet. Try again in a moment.");
      }
      const r = await api("POST", `/api/specials/${S.id}/withdraw`, { rev: S.rev });
      if ($("#wd")) $("#wd").close();
      if (!r.ok) { if (r.status === 409) await load(); return toast(wrong(r)); }
      await load(); toast("Withdrawn. It is off the timetable.");
    } finally { S.leaving = false; if ($("#wdyes")) $("#wdno").disabled = $("#wdyes").disabled = false; }
  }

  async function fillFrom(file, tab) {
    if (await flush() !== true) return;
    const r = await askSheet(file, tab); if (!r.ok) return toast(wrong(r));
    sheetCame(file, r);
  }
  function sheetCame(file, r) {
    if (!r.j.tab) return ask(`<b>Which tab?</b>${r.j.tabs.map(t => `<button type="button" class="chip" data-tab="${esc(t)}">${esc(t)}</button>`).join("")}`, () => { $$("[data-tab]").forEach(b => { b.onclick = () => { ask(""); fillFrom(file, b.dataset.tab); }; }); });
    preview(r.j);
  }
  /* the sheet shown on the days, not saved: what needs a look above it, then Put these in */
  function preview(x) {
    const keys = Object.fromEntries(Object.entries(x.days).map(([d, bs]) => [d, bs.map(keyed)]));
    lay({ classes: x.classes, left: x.left, looks: x.looks.map(l => Object.assign({}, l, { key: l.block === null ? null : keys[l.date][l.block].key })), open: {} }, keys);
  }
  /* X's activities (made: date -> blocks) over the days as they are now */
  function lay(X, made) {
    const ours = S.d.special.classes, all = Object.keys(made), dates = X.dates = all.filter(d => S.d.days[d]);
    X.was = C.clone(Object.fromEntries(S.dates.map(d => [d, day(d).blocks])));
    X.gone = dates.reduce((n, d) => n + X.was[d].filter(b => b.classes.some(c => X.classes.includes(c))).length, 0);
    X.no = all.filter(d => !S.d.days[d]).map(fmt).concat(X.classes.filter(c => !ours.includes(c)));
    X.looks = X.looks.filter(l => dates.includes(l.date));
    dates.forEach(d => { day(d).blocks = C.compose(day(d).blocks, made[d].filter(b => b.classes.every(c => ours.includes(c))), X.classes); });
    S.sheet = X; S.undo = []; S.sel = null; if (dates.length && !dates.includes(S.day)) S.day = dates[0]; draw();
  }
  /* the sheet and every answer given on it stay until the server has them */
  async function putIn(X) {
    $("#xgo").disabled = true; const r = await post(X.dates, X.classes, true);
    if (r === true) { S.sheet = null; await load(); toast("Put in and saved. Send it for approval when it is ready."); told(); return; }
    if (r.status !== 409) { draw(); return toast(r.status === 0 || r.status >= 500 ? "Could not reach the server. Nothing was saved: try again." : `Nothing was saved: ${wrong(r)}`); }
    const made = Object.fromEntries(X.dates.map(d => [d, day(d).blocks.filter(b => b.classes.some(c => X.classes.includes(c)))]));      // someone saved meanwhile: the sheet again, over what is there now
    S.sheet = null; if (!await load()) return;
    lay(X, made); toast("Someone else changed it meanwhile. Your sheet is on top of their changes now: check it, then put it in.");
  }
  function sheetBox() {
    const box = $("#sheet"), X = S.sheet; if (!box) return; if (!X) { box.innerHTML = ""; return; }
    const many = X.looks.filter(l => l.kind === "noplace"), homes = X.looks.filter(l => l.kind === "home"), rest = X.looks.filter(l => l.kind === "end").concat(X.looks.filter(l => !["noplace", "home", "end"].includes(l.kind))), must = X.looks.filter(l => l.kind === "end").length;
    const btn = (i, v, t) => `<button type="button" data-look="${i} ${esc(v)}">${esc(t)}</button>`;
    const answers = (l, i) => l.kind === "place" ? l.choices.map(c => btn(i, `+${c}`, c)).join("") + btn(i, "ok", "No room") : l.kind === "mixed" ? btn(i, "own", "Own classrooms") + l.places.map(c => btn(i, `+${c}`, c)).join("")
      : l.kind === "home" ? btn(i, "ok", "Yes") + btn(i, "normal", "Normal lessons resume") : l.kind === "end" ? btn(i, "home", "Dismissal") + btn(i, "ok", "Normal lessons resume") : l.kind === "gap" ? btn(i, "ok", "Yes") + btn(i, "free", "Nothing then") : l.kind === "rest" ? btn(i, "brk", "It is a break") + btn(i, "ok", "It is an activity") : btn(i, "ok", "OK");
    const li = l => { const i = X.looks.indexOf(l); return `<li>${esc(fmt(l.date))}: ${esc(l.text)}${l.key ? `<button type="button" data-show="${l.date} ${l.key}">Show</button>` : ""}${answers(l, i)}</li>`; };
    const fold = (k, xs, t) => xs.length ? `<details data-fold="${k}"${X.open[k] ? " open" : ""}><summary>${t}</summary><ul>${xs.map(li).join("")}</ul><button type="button" data-okall="${k}">OK to all of these</button></details>` : "";
    box.innerHTML = `<div class="say xl"><div class="line"><b>Read from your sheet. Nothing is saved yet.</b><span class="grow"></span><button type="button" class="wide" id="xall">Class Parents are with their classes for everything</button><button type="button" class="wide" id="xno">Cancel</button><button type="button" class="primary" id="xgo"${must || X.no.length || !X.dates.length ? " disabled" : ""}>Put these in</button></div>
      <p class="muted">${X.gone ? `${X.gone} ${X.gone === 1 ? "activity" : "activities"} already on these days for these classes will be replaced. ` : ""}A teacher on no activity shows as free, so relief may pick them.</p>
      ${X.no.length ? `<p class="msg bad">This special timetable does not cover ${esc(C.and(X.no))}. Cancel, then add them with Options, Change its name, dates or classes.</p>` : ""}${must ? `<p class="msg bad">${must} ${must === 1 ? "level needs" : "levels need"} an answer first: what happens after its last activity.</p>` : ""}
      ${X.left.length ? `<b>Left out</b><ul>${X.left.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : `<p>Everything on the sheet was read.</p>`}
      ${rest.length ? `<b>Check these</b><ul>${rest.map(li).join("")}</ul>` : ""}${fold("homes", homes, `Dismissal, from the black cells: ${homes.length === 1 ? "1 time" : `${homes.length} times`} to check`)}${fold("many", many, `${many.length} ${many.length === 1 ? "activity has" : "activities have"} no place on the sheet`)}</div>`;
    $$("[data-fold]", box).forEach(d => { d.ontoggle = () => { X.open[d.dataset.fold] = d.open; }; });
    $$("[data-okall]", box).forEach(b => { b.onclick = () => { const kind = b.dataset.okall === "homes" ? "home" : "noplace"; X.looks = X.looks.filter(l => l.kind !== kind); sheetBox(); }; });
    $$("[data-show]", box).forEach(b => { b.onclick = () => { const [iso, k] = b.dataset.show.split(" "); show(iso, +k); }; });
    $$("[data-look]", box).forEach(b => { b.onclick = () => { const m = b.dataset.look, i = m.indexOf(" "); look(X.looks[+m.slice(0, i)], m.slice(i + 1)); }; });
    $("#xall").onclick = () => { remember(); X.dates.forEach(iso => day(iso).blocks.forEach(b => { if (C.act(b) && b.classes.some(c => X.classes.includes(c))) b.cps = true; })); draw(); };
    $("#xno").onclick = () => { S.dates.forEach(iso => { day(iso).blocks = X.was[iso]; }); S.sheet = null; S.undo = []; S.sel = null; draw(); };
    $("#xgo").onclick = () => putIn(X);
  }
  function look(l, v) {
    const X = S.sheet, D = day(l.date), b = D.blocks.find(x => x.key === l.key);
    remember();
    if (b && v[0] === "+") { const p = v.slice(1); b.own = false; b.places = b.places.includes(p) ? b.places : b.places.concat(p); }
    else if (b && v === "own") Object.assign(b, { own: true, places: [], cps: true });
    else if (b && v === "brk") Object.assign(b, { kind: "break", own: false, places: [], cps: false, teachers: [] });
    else if (b && v === "normal") D.blocks = D.blocks.filter(x => x !== b);
    else if (v === "home") D.blocks.push(block({ name: "Dismissal", kind: "home", p: l.p, n: S.np - l.p, classes: l.classes }));
    else if (v === "free") D.blocks.push(block({ name: "Nothing then", kind: "free", p: l.p, n: l.n, classes: l.classes }));
    if (!(l.kind === "place" && v[0] === "+")) X.looks = X.looks.filter(x => x !== l);      // several rooms may be picked for one
    draw();
  }

  /* ---------------------------------------------------------------- for the chat beside it (special-chat.js) */
  window.SpecialPlanner = {
    drawn: null,                                            // the chat's own: called when the page was drawn again
    get id() { return S.id; }, get ai() { return !!(S.d && S.d.ai); }, get rev() { return S.rev; }, get sheet() { return !!S.sheet; },
    async saved() { return S.d ? (await flush()) === true : false; },
    /* while the AI works the days are to read only; what it changed is read in, and never under a change that is not saved */
    wait(on) { S.waits = on; const m = $("#main"); m.inert = on; m.classList.toggle("waits", on); },
    async reload() { if (S.dirty.size || S.saving || S.sheet) return; if (await load()) people(); },
    /* an Excel file in the planner's own layout is shown on the days, with no AI -> "shown", or "tab" when the page asks which table; false: it is not one; null: not asked (said on the page) */
    async excel(file) {
      const r = await askSheet(file); if (r.status === 0 || r.status >= 500) { toast(wrong(r)); return null; }
      if (!r.ok || (r.j.tab && (!r.j.first || !r.j.classes.length))) return false;
      sheetCame(file, r); return r.j.tab ? "shown" : "tab";
    }
  };
  addEventListener("keydown", e => { if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.key.toLowerCase() === "z" && S.d && may() && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); undo(); } });
  addEventListener("beforeunload", e => { if (S.dirty.size || S.saving || S.sheet) { flush(); e.preventDefault(); e.returnValue = ""; } });
  const one = /^\/specials\/([0-9a-f]{12})\/?$/.exec(location.pathname);
  if (one) { S.id = one[1]; S.day = new URLSearchParams(location.search).get("date") || ""; load().then(ok => { if (ok) { people(); told(); } }); } else startNew();
})();
