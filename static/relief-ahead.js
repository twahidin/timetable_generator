"use strict";
/* Planned Relief Assignments (/relief#ahead), for the relief team (me.can_team) and management (me.can_view): every relief on the school days after
   today, one block a day (the teachers away, the lessons, what is waiting, open or approved and not sent out) over a table of its
   covers with the relief teacher and a status in the words Today uses. Next 2 weeks or This term; the list is read with a GET,
   which never writes, and read again each time the tab is shown. "Open this day" hands the date to Today's Relief Assignments
   (Relief.showDay), where the relief team's Approve, Change and Split are: for them nothing on this tab changes a record.
   A head assigns here, on a row the server says they may (assign: "choose" for a lesson nobody is approved for, "change" for their
   own choice): Assign or Change opens who is free then, Combine who could take the class in (Relief.freeList and combineList, as
   on Relief Planning), under the day's table so that a phone reaches every button; Take off lets their own choice go. The server
   decides again on every save. A choice is final. One of the two heads of a department (me.heads_for) opens on My department, the
   rows whose absent teacher is theirs (mine), with Whole school beside it. NTL leaves a lesson of theirs, or every lesson of a request
   still to deal with, to the relief team and the AI, until somebody is approved (may_ntl); the row then says who left it (ntl). */
(function () {
  const R = window.Relief, RF = window.ReliefForm, esc = RF.esc, day = RF.day, enc = encodeURIComponent;
  const $ = (s, el = document) => el.querySelector(s);
  const A = { pane: null, data: null, err: null, span: "weeks", seq: 0, loading: false, keep: "",
    all: null, note: null, list: null, busy: new Set(), msg: new Map(), lost: null };   /* all: the whole school is listed, not My department (null: not chosen yet); note: what to say above the days; list: the open list, {k, combine, loading, data, err, find, teaching, duty, their}; busy: the rows (rowId) a save is on its way for; msg: what to say on a row; lost: a refusal whose row has left the list, said above it */
  const SPANS = [["weeks", "Next 2 weeks"], ["term", "This term"]];
  const EMPTY = { weeks: "No relief on the school days after today.", term: "No relief for the rest of the term." };
  const num = v => Number(v) || 0;
  const isHead = () => !!(R.me && Array.isArray(R.me.heads_for) && R.me.heads_for.length);
  const ofMine = () => isHead() && !(A.all === null ? team() : A.all);   /* My department is listed: a head opens on it, one on the relief team on everybody */

  const team = () => !!(R.me && R.me.can_team);
  const waitsFor = () => `waiting for ${team() ? "you" : "the relief team"}`;
  const rowId = r => `${r.id}\n${r.key}`;
  const findRow = k => { for (const d of (A.data && Array.isArray(A.data.days) ? A.data.days : [])) for (const r of Array.isArray(d.rows) ? d.rows : []) if (r.assign && rowId(r) === k) return Object.assign({}, r, { date: d.date }); return null; };

  const anyRow = k => { for (const d of A.data && Array.isArray(A.data.days) ? A.data.days : []) for (const r of Array.isArray(d.rows) ? d.rows : []) if (rowId(r) === k) return r; return null; };
  const listed = k => (A.data && Array.isArray(A.data.days) ? A.data.days : []).some(d => (Array.isArray(d.rows) ? d.rows : []).some(r => rowId(r) === k));

  function stamp(iso) {   /* "Mon 12 Oct, 09:00" from a school-time stamp */
    const s = String(iso || ""), d = s.slice(0, 10), t = s.slice(11, 16);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return "";
    return `${day(d)}${/^\d{2}:\d{2}$/.test(t) ? `, ${t}` : ""}`;
  }

  const aiFrom = r => (stamp(r.ai_from) ? `The AI picks from ${stamp(r.ai_from)}` : "");   /* it waits, so that heads assign first */

  const ntlBy = r => (r.ntl && r.ntl.by ? `NTL: left to the relief team by ${r.ntl.by}` : "");

  function status(r) {   /* [words, chip class, small line under it] */
    switch (r.state) {
      case "open": return ["No relief teacher yet", "st-amber", ntlBy(r) || aiFrom(r)];
      case "waiting": return [waitsFor().replace("w", "W"), "st-amber", ntlBy(r)];
      case "approved":
        if (r.out === "unsent") return ["Approved · not sent out", ""];
        if (r.out === "held" && stamp(r.goes_at)) return [`Approved · will be sent ${stamp(r.goes_at)}`, ""];
        return r.out === "sent" ? ["Approved · sent out", ""] : ["Approved · not sent out", ""];
      case "acknowledged": return ["✓ Acknowledged", "st-ok"];
      case "change": return ["Asked to change", "st-blue", aiFrom(r)];
      case "stopped": return ["Not happening", "st-off", r.stopped];
      case "self-study": return ["Self-study", "st-off", "No relief teacher: the class works on its own"];
      default: return null;
    }
  }

  const lostPick = r => !!(r.change && r.change.stale && r.change.pick);
  const notFree = r => r.stale === true || lostPick(r);   /* the relief teacher has something else then since: the server says so */
  const warn = r => (r.stale === true && r.warn ? `<div class="td-warn">${esc(r.warn)}</div>` : "") + (lostPick(r) ? `<div class="td-warn">${esc(`${r.change.pick.who} is no longer free then. Choose someone else.`)}</div>` : "");

  function teacher(r) {
    const who = r.pick && r.pick.who, planned = r.planned_by ? `<div class="small muted">${esc(`Planned by ${r.planned_by}`)}</div>` : "";
    if (r.state === "change") {
      const np = r.change && r.change.pick && r.change.pick.who;
      return `${who ? `<s class="muted">${esc(who)}</s>` : `<span class="muted">—</span>`}${np ? `<div><b>${esc(`New pick: ${np}`)}</b></div>` : ""}${planned}`;
    }
    if (r.state === "open" || r.state === "cancelled" || !who) return `<span class="muted">—</span>`;
    return `<b>${esc(who)}</b>${r.combined ? `<div class="small">${esc(`Combined with ${r.combined.what}`)}</div>` : ""}${planned}`;
  }

  function steps(r) {   /* what a head may do about the row's relief, and what came of the last step */
    const k = rowId(r), m = A.msg.get(k), off = A.busy.has(k) ? " disabled" : "", L = A.list && A.list.k === k ? A.list : null;
    const b = (act, label, open) => `<button type="button" class="small" data-ah="${act}" data-k="${esc(k)}"${open === undefined ? "" : ` aria-expanded="${open ? "true" : "false"}"`}${off}>${label}</button>`;
    const said = m ? `<div class="small">${R.say(m)}</div>` : "";
    const does = (team() || !r.assign ? "" : `${b("assign", r.assign === "change" ? "Change" : "Assign", !!L && !L.combine)}${b("combine", "Combine", !!L && L.combine)}${r.assign === "change" ? b("off", "Take off") : ""}`)
      + (r.may_ntl ? b("ntl", r.ntl ? "Take NTL off" : "NTL") : "");
    return does ? `${said}<div class="bar">${does}</div>` : said;
  }

  /* what the shared list is drawn from: the name chosen now is only ever their own choice, so the app's pick can be chosen too */
  const listOpts = (r, L) => ({ data: L.data, x: r, chosen: r.assign === "change" && r.pick && !r.combined === !L.combine ? r.pick.who : "", busy: A.busy.has(L.k), teaching: L.teaching, duty: L.duty, their: L.their, find: L.find });
  function listHTML(d) {   /* the open list, when its lesson is one of the day's */
    const L = A.list, r = L && findRow(L.k);
    if (!r || r.date !== d.date) return "";
    const name = `<div class="small"><b>${esc(`${RF.title(r)}, ${RF.periods(r)}`)}</b> <span class="muted">${esc(`for ${r.absent}`)}</span></div>`, close = `<button type="button" class="small" data-pl="close">Close the list</button>`;
    if (L.loading) return `<div class="pl-list">${name}<p class="small muted">${L.combine ? "Finding who teaches then…" : "Finding who is free…"}</p>${close}</div>`;
    if (L.err) return `<div class="pl-list">${name}<p>${R.say(L.err)}</p><div class="bar"><button type="button" class="small" data-pl="free">Try again</button>${close}</div></div>`;
    return `<div class="ah-list">${name}${L.combine ? R.combineList(listOpts(r, L)) : R.freeList(listOpts(r, L))}</div>`;
  }

  function row(r) {
    const s = status(r), time = RF.time(r);
    const state = s ? `<span class="chip ${s[1]}">${esc(s[0])}</span>${s[2] ? `<div class="small muted">${esc(s[2])}</div>` : ""}` : `<span class="muted">—</span>`;
    return `<tr><td><b>${esc(RF.periods(r))}</b>${time ? `<div class="small muted">${esc(time)}</div>` : ""}</td>
      <td><b>${esc(RF.title(r))}</b>${r.room ? ` <span class="small muted">· ${esc(r.room)}</span>` : ""}</td>
      <td>${esc(r.absent)}${r.duty && typeof r.duty === "string" ? `<div class="small muted">${esc(`(${r.duty})`)}</div>` : ""}</td><td>${teacher(r)}${warn(r)}${steps(r)}</td><td>${state}</td></tr>`;
  }

  function block(d) {
    const c = d.counts || {}, rows = Array.isArray(d.rows) ? d.rows : [], lost = rows.filter(notFree).length;
    const chips = [lost ? `<span class="chip st-warn">${esc(`${lost} no longer free`)}</span>` : "", num(c.waiting) ? `<span class="chip st-amber">${esc(`${num(c.waiting)} ${waitsFor()}`)}</span>` : "", num(c.open) ? `<span class="chip st-amber">${esc(`${num(c.open)} no relief teacher yet`)}</span>` : "",
      num(c.unsent) ? `<span class="chip">${esc(`${num(c.unsent)} approved, not sent out`)}</span>` : "", num(c.change) ? `<span class="chip st-blue">${esc(`${num(c.change)} asked to change`)}</span>` : "",
      num(c.need) > 0 && !lost && !num(c.waiting) && !num(c.open) && !num(c.unsent) && !num(c.change) ? `<span class="chip st-ok">all approved</span>` : ""].filter(Boolean).join(" ");
    return `<div class="ah-day"><div class="ah-h"><b>${esc(day(d.date))}</b> <span class="small muted">${esc(`${R.plural(num(d.away), "teacher")} away · ${R.plural(typeof c.need === "number" ? c.need : rows.length, "lesson")}`)}</span> ${chips}</div>
      <button type="button" class="small" data-ah="open" data-date="${esc(d.date)}" aria-label="${esc(`Open ${day(d.date)} on Today's Relief Assignments`)}">Open this day</button></div>
      <div class="tablewrap"><table class="rtable ah"><thead><tr><th>Time</th><th>Lesson</th><th>For</th><th>Relief teacher</th><th>Status</th></tr></thead><tbody>${rows.map(row).join("")}</tbody></table></div>${listHTML(d)}`;
  }

  function countsOf(rows) {   /* the numbers of a day's heading, of My department's rows alone, as the server counts everybody's */
    const c = { need: 0, waiting: 0, open: 0, unsent: 0, change: 0 }, live = rows.filter(r => !["cancelled", "stopped", "self-study"].includes(r.state));
    for (const r of live) { c.need++; if (r.state in c) c[r.state]++; if (r.out === "unsent") c.unsent++; }
    return c;
  }
  const shown = () => {   /* the days as they are listed: everybody's, or My department's rows with a day left out that has none */
    const days = A.data && Array.isArray(A.data.days) ? A.data.days : [];
    return !ofMine() ? days : days.map(d => { const rows = (Array.isArray(d.rows) ? d.rows : []).filter(r => r.mine);
      return { date: d.date, rows, counts: countsOf(rows), away: new Set(rows.filter(r => r.state !== "stopped" && r.state !== "cancelled").map(r => r.absent)).size }; }).filter(d => d.rows.length);
  };

  function requests() {   /* the requests of theirs with two or more lessons still to deal with: {id, absent, keys, dates} */
    const m = new Map();
    for (const d of A.data && Array.isArray(A.data.days) ? A.data.days : []) for (const r of Array.isArray(d.rows) ? d.rows : []) {
      if (!r.may_ntl || r.ntl) continue;
      const q = m.get(r.id) || { id: r.id, absent: r.absent, keys: new Set(), dates: new Set() };
      q.keys.add(r.key); q.dates.add(d.date); m.set(r.id, q);
    }
    return [...m.values()].filter(q => q.keys.size > 1);
  }
  const ntlAll = () => requests().map(q => `<div class="bar"><button type="button" class="small" data-ah="ntl-all" data-id="${esc(q.id)}"${A.busy.has(q.id) ? " disabled" : ""}>${esc(`NTL for all ${q.keys.size} of ${q.absent}'s lessons`)}</button> <span class="small muted">${esc(RF.dayRuns([...q.dates]))}</span></div>`).join("");

  const sel = b => (b.dataset.ah === "span" || b.dataset.ah === "who" ? `[data-ah="${b.dataset.ah}"][data-v="${b.dataset.v}"]` : b.dataset.ah === "reload" ? `[data-ah="reload"]` : "");
  function focused() {   /* the selector of the span button or Refresh that has the focus, if it is in this pane */
    const a = typeof document !== "undefined" ? document.activeElement : null;
    return a && a.dataset && A.pane && A.pane.contains && A.pane.contains(a) ? sel(a) : "";
  }

  function paint() {
    const box = $("#ahBox", A.pane);
    if (!box) return;
    const D = A.data, days = shown(), own = ofMine();
    const seg = SPANS.map(([k, label]) => `<button type="button" data-ah="span" data-v="${k}" class="${k === A.span ? "on" : ""}" aria-pressed="${k === A.span ? "true" : "false"}">${esc(label)}</button>`).join("");
    const whose = isHead() ? `<div class="seg" role="group" aria-label="Whose relief">${[["mine", "My department", own], ["all", "Whole school", !own]].map(([k, label, on]) => `<button type="button" data-ah="who" data-v="${k}" class="${on ? "on" : ""}" aria-pressed="${on ? "true" : "false"}">${label}</button>`).join("")}</div>` : "";
    const body = (A.note ? `<p>${R.say(A.note)}</p>` : "") + (A.lost ? `<p>${R.say(A.lost)}</p>` : "") + (A.err ? `<p>${R.say(A.err)} <button type="button" data-ah="reload">Try again</button></p>` : "")
      + (D ? (days.length ? ntlAll() + days.map(block).join("") : A.err ? "" : `<p class="muted">${esc(own ? "Nobody in your department needs relief on these days." : EMPTY[A.span] || EMPTY.weeks)}</p>`) : A.err ? "" : `<p class="muted">Loading…</p>`);
    box.innerHTML = `<div class="card">
      <div class="ab-top"><div><h2>Planned Relief Assignments</h2><div class="small muted">${esc(`Every relief on the school days after today${D && /^\d{4}-\d{2}-\d{2}$/.test(String(D.until)) ? `, up to ${day(D.until)}` : ""}${D && stamp(D.as_of) ? ` · as of ${stamp(D.as_of)}` : ""}`)}</div></div>
        <div class="row">${whose}<div class="seg" role="group" aria-label="How far ahead">${seg}</div><button type="button" class="small" data-ah="reload" ${A.loading ? "disabled" : ""}>${A.loading ? "Reading…" : "Refresh"}</button></div></div>
      ${body}
      </div>`;
    if (A.keep && !A.loading) { const el = $(A.keep, A.pane); A.keep = ""; if (el && el.focus) el.focus(); }
  }

  async function load() {
    const seq = ++A.seq;
    A.keep = A.keep || focused();   /* a repaint rewrites the box: the control in use is given the focus again once the read is in */
    A.loading = true; paint();
    const r = await R.api(`/api/relief/ahead?span=${A.span}`);
    if (seq !== A.seq) return;
    A.loading = false;
    if (!r.ok) { A.err = { text: r.error, bad: true, status: r.status }; paint(); return; }   /* the last list stays under the sentence */
    A.err = null; A.data = r.data || {};
    if (A.list && !findRow(A.list.k)) A.list = null;   /* no longer theirs to choose for */
    paint();
  }

  function focusOn(k, act) {   /* a row's step, or a control of the open list (act: its data-pl) when k is null */
    const el = k === null ? $(`.pl-list [data-pl="${act}"]`, A.pane) : [...A.pane.querySelectorAll(`[data-ah="${act}"]`)].find(b => b.dataset.k === k);
    if (el && !el.disabled) el.focus();
  }

  async function openList(k, combine) {
    const r = findRow(k);
    if (!r) return;
    const L = A.list = { k, combine: !!combine, loading: true, data: null, err: null, find: "", teaching: false, duty: false, their: "" };
    paint(); focusOn(null, "close");
    const res = await R.api(`/api/relief/${combine ? "combine" : "free"}?absent=${enc(r.absent)}&key=${enc(r.key)}`);
    if (A.list !== L) return;   /* closed, or another opened, since */
    L.loading = false;
    if (res.ok) L.data = res.data; else L.err = { text: res.error, bad: true, status: res.status };
    paint(); focusOn(null, "close");
  }

  function closeList() {
    const L = A.list;
    A.list = null;
    if (L) { paint(); focusOn(L.k, L.combine ? "combine" : "assign"); }
  }

  /* name: who takes the lesson, or null to let the choice go. The list of days is read again whatever the answer; refused while the
     lesson is still theirs to choose for, the open list is read again too */
  async function save(k, name) {
    const r = findRow(k), L = A.list && A.list.k === k ? A.list : null;
    if (!r || A.busy.has(k)) return;
    A.busy.add(k); A.msg.delete(k); A.lost = null; paint();
    const res = await R.api(`/api/relief/absences/${enc(r.id)}/lessons/${enc(r.key)}/relief`, R.json("PUT", name && L && L.combine ? { relief: name, combine: true } : { relief: name }));
    A.busy.delete(k);
    if (!res.ok) A.msg.set(k, { text: res.error, bad: true, status: res.status });
    else {
      A.msg.set(k, { bad: false, text: !name ? "Taken off. Nobody is assigned now." : `${name} is assigned. They are told at the usual time.` });
      if (L && A.list === L) A.list = null;
    }
    await load();
    if (!res.ok && !A.err && !listed(k)) { A.lost = { text: `${RF.title(r)}, ${RF.periods(r)}, ${day(r.date)}: ${res.error}`, bad: true, status: res.status }; paint(); }
    if (!res.ok && L && A.list === L) await openList(k, L.combine);
    else if (!document.activeElement || document.activeElement === document.body) focusOn(k, "assign");
  }

  /* the lessons with these keys left to the relief team, or not any more; k: the row it was pressed on, null for a whole request */
  async function saveNtl(id, keys, on, k, says) {
    const mark = k === null ? id : k;
    if (A.busy.has(mark)) return;
    A.busy.add(mark); A.note = null; A.lost = null; if (k !== null) A.msg.delete(k); paint();
    const res = await R.api(`/api/relief/absences/${enc(id)}/ntl`, R.json("PUT", { keys, on }));
    A.busy.delete(mark);
    const m = res.ok ? { bad: false, text: says } : { text: res.error, bad: true, status: res.status };
    if (k === null) A.note = m; else A.msg.set(k, m);
    await load();
    if (k !== null && !listed(k)) { A.note = m; paint(); }
    if (!document.activeElement || document.activeElement === document.body) focusOn(k, k === null ? "none" : "ntl");
  }

  function onList(b) {   /* a button of the open list */
    const L = A.list, a = b.dataset.pl;
    if (!L) return;
    if (a === "close") closeList();
    else if (a === "free") openList(L.k, L.combine);
    else if (a === "choose") { if (b.dataset.name) save(L.k, b.dataset.name); }
    else if (a === "teaching" || a === "duty") { L[a] = !L[a]; paint(); focusOn(null, a); }
    else if (a === "their-day") {
      const name = b.dataset.name || "";
      L.their = L.their === name ? "" : name; paint();
      const el = $(R.day.sel(name), A.pane); if (el) el.focus();
    }
  }

  function typed(el) {   /* the free list's search: only the people under it are drawn again */
    const L = A.list, r = L && findRow(L.k);
    if (r && L.data) { L.find = el.value; R.freeTyped(el, listOpts(r, L)); }
  }

  function onKey(e) {
    if (e.key !== "Escape" || !A.list || !e.target.closest || !e.target.closest(".pl-list")) return;
    e.preventDefault();
    if (R.freeEscape(e.target)) typed(e.target); else closeList();
  }

  function onClick(e) {
    const b = e.target.closest("button[data-ah],button[data-pl]");
    if (!b || b.disabled) return;
    if (b.dataset.pl) { onList(b); return; }
    const a = b.dataset.ah;
    if (a === "span") {
      if (!SPANS.some(s => s[0] === b.dataset.v) || b.dataset.v === A.span) return;
      A.span = b.dataset.v; A.data = null; A.err = null; A.list = null; A.lost = null; A.note = null; A.msg.clear(); A.keep = sel(b);   /* the other span's list is not kept: it would be under the wrong name */
      load();
      return;
    }
    if (a === "who") { A.all = b.dataset.v === "all"; A.list = null; A.keep = sel(b); paint(); return; }
    if (a === "ntl") { const r = anyRow(b.dataset.k); if (r) saveNtl(r.id, [r.key], !r.ntl, b.dataset.k, r.ntl ? "NTL taken off." : "Left to the relief team."); return; }
    if (a === "ntl-all") { const q = requests().find(x => x.id === b.dataset.id); if (q) saveNtl(q.id, [...q.keys], true, null, `${q.absent}'s ${q.keys.size} lessons are left to the relief team.`); return; }
    if (a === "reload") { A.lost = null; A.note = null; A.keep = sel(b) || `[data-ah="reload"]`; load(); return; }
    if (a === "assign" || a === "combine") {
      const L = A.list, k = b.dataset.k;
      if (L && L.k === k && L.combine === (a === "combine")) closeList(); else { A.msg.delete(k); openList(k, a === "combine"); }
      return;
    }
    if (a === "off") { save(b.dataset.k, null); return; }
    if (a === "open") { R.showDay(b.dataset.date); const t = document.querySelector("#tab-today"); if (t && t.focus) t.focus(); }   /* this pane is hidden now: the focus goes to the tab that was opened */
  }

  R.tab("ahead", {
    init(pane) {
      A.pane = pane;
      pane.innerHTML = `<div id="ahBox"></div>`;
      pane.addEventListener("click", onClick);
      pane.addEventListener("keydown", onKey);
      pane.addEventListener("input", e => { if (e.target.dataset && e.target.dataset.pl === "find") typed(e.target); });
      load();
    },
    shown() { load(); },
    dirty() { return false; },
  });
})();
