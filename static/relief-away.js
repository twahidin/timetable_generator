"use strict";
/* The absences with no relief, the EAS staff's (relief/away.py, awayweb.py), on the Relief page. Loaded after relief.js:
   Submit absence (#away): one's own (me.eas), or of the EAS staff one may submit for (me.away_for);
   on My absences, above the relief cards: Relief.mineAway({init(box), shown(), dirty(), empty()});
   My staff (#staff, me.can_staff): the absences of both kinds of the people whose reporting officer one is, the relief requests as the
   cards of relief.js (Relief.absences), which gives their buttons only to whoever entered them;
   Relief.awayEdit(box, rec, {onDone(rec, said), onStale(said): it is not as it was shown}): the editor of one, for All Relief Requests too, with the attach, dirty, busy and
   stop of ReliefChange's. Days and hours are chosen in one part (picker) by the form and the editor. The server says who may change one
   (may_change) and leaves out what one may not read (private); it refuses, this only keeps a press that cannot work from being made. */
(function () {
  const R = window.Relief, RF = window.ReliefForm, esc = RF.esc, day = RF.day, API = "/api/relief/away";
  const $ = (s, el) => el.querySelector(s);
  const el = (tag, cls) => { const x = document.createElement(tag); x.className = cls; return x; };
  const seg = (what, v, on, label) => `<button type="button" data-rc="${what}" data-v="${v}" class="${on ? "on" : ""}" aria-pressed="${on ? "true" : "false"}">${esc(label)}</button>`;
  const weekday = iso => { const w = new Date(iso + "T00:00:00Z").getUTCDay(); return w > 0 && w < 6; };
  const last = r => (r.dates || []).slice().sort().pop() || "";
  const who = n => n === R.me.name ? "you" : n;
  const hours = r => r.start ? `${r.start} to ${r.end}` : "whole day";

  /* ---------------------------------------------------------------- the days and the hours */
  const MODES = { today: "Today", tomorrow: "Tomorrow", pick: "Pick days", range: "First and last day" };

  /* had: the dates of a record that is changed (then no Today or Tomorrow; three weekdays or more in a row start as first and last) */
  function picker(box, o) {
    const t = RF.today(), had = (o.rec && o.rec.dates || []).slice().sort(), one = d => d.length > 2 && RF.dayRuns(d).split(", ").length === 1, run = one(had) ? had : had.filter(d => d >= t), row = one(run);
    const quick = o.rec ? [] : [["today", t], ["tomorrow", RF.addDays(t, 1)]].filter(x => weekday(x[1]));
    const f = { mode: o.rec ? (row ? "range" : "pick") : quick.length ? quick[0][0] : "pick", picked: had.filter(d => d >= t), pend: "", first: row ? run[0] : "", last: row ? run[run.length - 1] : "",
                away: o.rec && o.rec.start ? "some" : "whole", start: (o.rec && o.rec.start) || "", end: (o.rec && o.rec.end) || "" };
    const picked = () => [...new Set(f.picked.concat(f.pend || []))].sort();
    const dates = () => f.mode === "pick" ? picked() : [quick.find(x => x[0] === f.mode)[1]];

    function sum() {   /* said in words; a day typed and not added counts */
      if (f.mode === "range") return f.first && f.last && f.first <= f.last ? `${day(f.first)} to ${day(f.last)}, Monday to Friday` : "Up to 6 months. Saturdays and Sundays are left out.";
      const d = dates();
      return f.mode === "pick" ? (d.length ? `${R.plural(d.length, "day")}: ${RF.dayRuns(d)}` : "Up to 20 days, school holidays too.") : day(d[0]);
    }
    const input = (what, label, min) => `<label>${label} <input type="date" data-rc="${what}" value="${esc(f[what])}" min="${esc(min)}"></label>`;
    function paint() {
      const modes = quick.map(x => x[0]).concat("pick", "range");
      const under = f.mode === "pick" ? `<div class="line">${input("pend", "Day", t)}<button type="button" data-rc="add">Add another day</button></div>
          ${f.picked.length ? `<div class="line">${f.picked.slice().sort().map(d => `<span class="chip rf-file">${esc(day(d))}<button type="button" data-rc="less" data-v="${d}" aria-label="Take off ${esc(day(d))}">×</button></span>`).join("")}</div>` : ""}`
        : f.mode === "range" ? `<div class="line">${input("first", "First day", had[0] && had[0] < t ? had[0] : t)}${input("last", "Last day", t)}</div>` : "";
      box.innerHTML = `<div class="field"><div class="flabel">Which days?</div><div class="seg" role="group" aria-label="Which days">${modes.map(m => seg("mode", m, m === f.mode, MODES[m])).join("")}</div>${under}
          <div class="small muted under aw-sum" role="status">${esc(sum())}</div>${had[0] < t ? `<div class="small muted under">Days already past stay.</div>` : ""}</div>
        <div class="field"><div class="flabel">Away for</div><div class="seg" role="group" aria-label="Away for">${seg("away", "whole", f.away === "whole", "Whole day")}${seg("away", "some", f.away === "some", "Some hours")}</div>
          ${f.away === "some" ? `<div class="line"><label>From <input type="time" data-rc="start" value="${esc(f.start)}"></label><label>to <input type="time" data-rc="end" value="${esc(f.end)}"></label></div>` : ""}</div>`;
    }
    function touched() { $(".aw-sum", box).textContent = sum(); o.onChange(); }
    function again(sel) { paint(); const x = sel && $(sel, box); if (x) x.focus(); o.onChange(); }
    box.addEventListener("click", e => {
      const b = e.target.closest("button[data-rc]"); if (!b || b.disabled) return;
      const a = b.dataset.rc, v = b.dataset.v;
      if (a === "mode" || a === "away") { if (f[a] !== v) { f[a] = v; again(`[data-rc="${a}"][data-v="${v}"]`); } }
      else if (a === "add") { f.picked = picked(); f.pend = ""; again('[data-rc="pend"]'); }
      else if (a === "less") { f.picked = f.picked.filter(d => d !== v); again('[data-rc="pend"]'); }
    });
    for (const type of ["input", "change"]) box.addEventListener(type, e => { const k = e.target.dataset.rc; if (["pend", "first", "last", "start", "end"].includes(k) && f[k] !== e.target.value) { f[k] = e.target.value; touched(); } });
    paint();
    const body = () => Object.assign(f.mode === "range" ? { first: f.first, last: f.last } : { dates: dates() }, { start: f.away === "some" ? f.start : null, end: f.away === "some" ? f.end : null });
    return { body, why() {   /* why it cannot be sent yet, "" when it can */
      if (f.mode === "range" ? !f.first || !f.last : !dates().length) return f.mode === "range" ? "Choose the first and the last day." : "Choose the days first.";
      return f.away === "some" && (!f.start || !f.end) ? "Choose the times first: from and to." : "";
    } };
  }

  /* ---------------------------------------------------------------- changing or cancelling one */
  function awayEdit(box, rec, o) {
    const root = el("div", "rc aw-edit"), url = `${API}/${encodeURIComponent(rec.id)}`, S = { busy: false, gone: false, ask: false, was: "" }, seen = (rec.changes || []).length;   /* the server refuses when it has changed since */
    root.innerHTML = `<h3>Change the days or hours</h3><div class="aw-pick"></div><div class="rc-why"><label>Why, in a line (you may leave it out) <input data-aw="why" maxlength="200" autocomplete="off"></label></div><div class="bar" data-aw="acts"></div><div class="rc-cancel" data-aw="off"></div>`;
    const P = picker($(".aw-pick", root), { rec, onChange: () => { S.msg = null; paint(); } }), state = () => JSON.stringify(P.body()), why = $('[data-aw="why"]', root);
    S.was = state();
    function paint() {
      const no = P.why(), same = state() === S.was, off = S.busy ? " disabled" : "";
      $('[data-aw="acts"]', root).innerHTML = `<button type="button" class="primary" data-aw="save"${S.busy || no || same ? " disabled" : ""}>Save the change</button><button type="button" data-aw="close"${off}>Close</button>${no ? `<span class="small muted">${esc(no)}</span>` : ""}${R.say(S.msg)}`;
      $('[data-aw="off"]', root).innerHTML = S.ask ? `<div class="ab-ask" role="group" aria-label="Cancel this absence?"><span class="q">Cancel the whole absence?</span><button type="button" class="danger" data-aw="cancel-go"${off}>Yes, cancel it</button><button type="button" data-aw="keep"${off}>Keep it</button></div>`
        : `<button type="button" class="danger" data-aw="cancel"${off}>Cancel the absence</button>`;
    }
    async function step(path, body, said) {
      if (S.busy) return;
      S.busy = true; S.msg = null; paint();
      const r = await R.api(url + path, R.json("POST", body));
      S.busy = false;
      if (r.ok) { S.gone = true; o.onDone(r.data, said + (r.data.officer_not_told ? " " + r.data.officer_not_told : "")); return; }
      if (r.data && r.data.stale) { S.gone = true; o.onStale(r.error); return; }
      S.msg = { text: r.error, bad: true, status: r.status }; paint();
    }
    root.addEventListener("click", e => {
      const b = e.target.closest("button[data-aw]"); if (!b || b.disabled) return;
      const a = b.dataset.aw;
      if (a === "save") step("/change", Object.assign(P.body(), { why: why.value.trim(), seen }), "Changed.");
      else if (a === "close") { S.gone = true; o.onDone(null, ""); }
      else if (a === "cancel" || a === "keep") { S.ask = a === "cancel"; paint(); $(`[data-aw="${S.ask ? "cancel-go" : "cancel"}"]`, root).focus(); }
      else if (a === "cancel-go") step("/cancel", { why: why.value.trim(), seen }, "Cancelled.");
    });
    paint(); box.appendChild(root);
    return { attach(b) { if (root.parentElement !== b) b.appendChild(root); }, stop() { S.gone = true; }, busy: () => S.busy, dirty: () => !S.gone && (state() !== S.was || why.value.trim() !== "") };
  }
  const changes = r => (r.changes || []).length;
  R.awayEdit = awayEdit;
  R.CHANGED_SINCE = "This absence was changed since you opened it. Here it is as it is now.";

  const own = () => !!(R.me.eas || R.me.away_self);   /* Submit absence is their own form */
  /* the timetable changed after it was sent in, and nobody asked for relief since (awaylessons.came_up) */
  const needs = R.awayNeeds = r => !r.cancelled && (r.needs || []).length ? `Has lessons now, no relief asked for: ${RF.dayRuns(r.needs)}` : "";
  /* ---------------------------------------------------------------- the cards */
  function card(r, open) {
    const c = r.cancelled, ch = (r.changes || [])[(r.changes || []).length - 1], sub = [`Sent by ${who(r.by)}`];
    if (r.remarks) sub.push(`Remarks: ${r.remarks}`);
    if (ch) sub.push(`Changed by ${who(ch.by)}, ${day(String(ch.at).slice(0, 10))}${ch.why ? `: ${ch.why}` : ""}`);
    const head = [r.teacher === R.me.name ? "" : `<b>${esc(r.teacher)}</b>`, `<b>${esc(RF.dayRuns(r.dates))}</b>`, esc(hours(r)), esc(R.reason(r))].filter(Boolean).join(" · ");
    return `<div class="card ab${c ? " cancelled" : ""}" data-id="${esc(r.id)}"><div class="ab-top"><div>${head}</div><span class="chip st-off">${esc(c ? `Cancelled by ${who(c.by)}${R.cancelledWhy(c)}` : "No relief needed")}</span></div>${needs(r) ? `<p class="pl-changed">${esc(`${needs(r)}. Cancel this and ask for relief.`)}</p>` : ""}
      <div class="small muted ab-sub">${esc(sub.join(" · "))}</div>${open ? `<div class="aw-box"></div>` : r.may_change ? `<div class="bar"><button type="button" data-aw="edit">Change or cancel</button></div>` : ""}</div>`;
  }

  /* the cards of a list in a box, one with its editor open at most, kept when they are drawn again; o.empty() is drawn when there are none */
  function cards(o) {
    const M = { box: null, list: null, err: null, edit: null, said: null };
    function paint() {
      if (!M.box) return;
      if (!M.list) { M.box.innerHTML = M.err ? `<div class="card"><p>${R.say(M.err)}</p><p><button type="button" data-aw="reload">Try again</button></p></div>` : ""; return; }
      const rows = M.list.filter(r => !o.show || o.show(r)), e = M.edit && rows.find(r => r.id === M.edit.id && r.may_change);
      if (!e) M.edit = null;
      M.box.innerHTML = (M.said ? `<p class="in-said">${R.say(M.said)}</p>` : "") + (M.err ? `<div class="card"><p>${R.say(M.err)}</p></div>` : "") + (rows.length ? rows.map(r => card(r, r === e)).join("") : o.empty());
      if (e) { const b = $(".aw-box", M.box); if (M.edit.ed) M.edit.ed.attach(b); else M.edit.ed = awayEdit(b, e, { onDone: done, onStale: said => { M.edit = null; M.said = { text: said, bad: true }; paint(); o.load(); } }); }
    }
    function meanwhile() {   /* the open editor's absence was changed by somebody else: what it holds is of days that are no more */
      const e = M.edit && M.list.find(r => r.id === M.edit.id);
      if (!e || (M.edit.ed && M.edit.ed.busy()) || changes(e) === M.edit.seen) return;
      M.edit = null; M.said = { text: R.CHANGED_SINCE, bad: true };
    }
    function done(rec, said) {
      M.edit = null;
      if (rec) { M.list = M.list.map(r => r.id === rec.id ? rec : r); M.said = { text: said }; }
      paint();
    }
    return { paint, set(r, pickList) { M.err = r.ok ? null : { text: r.error, bad: true, status: r.status }; if (r.ok) { M.list = pickList(r.data); meanwhile(); } paint(); }, list: () => M.list, dirty: () => !!(M.edit && M.edit.ed && (M.edit.ed.dirty() || M.edit.ed.busy())),
      quiet() { M.said = null; },
      mount(box) {
        M.box = box; paint();
        box.addEventListener("click", e => {
          const b = e.target.closest("button[data-aw]"), a = b && b.dataset.aw;
          if (a === "reload") o.load();
          if (a !== "edit" || (M.edit && M.edit.ed && (M.edit.ed.busy() || (M.edit.ed.dirty() && !window.confirm("Close the other change? What you chose there is not saved."))))) return;
          const id = b.closest(".ab").dataset.id; M.edit = { id, ed: null, seen: changes(M.list.find(r => r.id === id)) }; M.said = null; paint();
          const first = $(".aw-edit button.on", box); if (first) first.focus();
        });
      } };
  }

  /* ---------------------------------------------------------------- My absences */
  async function loadMine() { mine.set(await R.api(API + "/mine"), d => d.absences || []); }
  const mine = cards({ load: loadMine, empty: () => own() && !R.reliefOfMine() ? `<div class="card"><p class="muted">No absences yet. When you submit one, or your reporting officer does for you, it shows here.</p><button type="button" class="primary" data-go="away">Submit an absence</button></div>` : "" });
  R.mineAway({
    init(box) { mine.mount(box); box.addEventListener("click", e => { if (e.target.closest('[data-go="away"]')) R.go("away"); }); loadMine(); },
    shown() { mine.quiet(); loadMine(); }, dirty: mine.dirty, painted: mine.paint,
  });

  /* ---------------------------------------------------------------- Submit absence */
  const A = { pane: null, P: null, who: "", reason: "", text: "", remarks: "", ro: "", people: null, perr: null, busy: false, dirty: false, msg: null };
  const self = () => A.who ? A.who === R.me.name : own();
  const others = () => R.me.away_for || [];

  function paintFor() {
    $("#awForBox", A.pane).innerHTML = others().length ? `<div class="flabel">Who is away?</div><select id="awFor" class="reason-pick" aria-label="Who is away"><option value="">${own() ? "Myself" : "Choose a person"}</option>${others().map(n => `<option value="${esc(n)}"${n === A.who ? " selected" : ""}>${esc(n)}</option>`).join("")}</select>` : "";
  }
  function paintReason() { $("#awReason", A.pane).innerHTML = RF.reasonField("aw", A.reason, A.text); }
  function paintRO() {
    const box = $("#awRO", A.pane);
    const own = self(), ro = own ? R.me.ro : (R.me.away_ro || {})[A.who];
    if (!own && !A.who) { box.innerHTML = ""; return; }
    if (!own && (R.me.reports || []).includes(A.who)) { box.innerHTML = "<span>You are.</span>"; return; }
    if (ro) { box.innerHTML = `<b>${esc(ro)}</b>`; return; }
    if (!A.people) { box.innerHTML = A.perr ? `${R.say(A.perr)} <button type="button" class="small" data-aw="people">Try again</button>` : `<span class="small muted">Loading…</span>`; if (!A.perr) loadPeople(); return; }
    box.innerHTML = (own ? "" : `<p class="small muted">None is set on their account. Choose one, or nobody is told.</p>`) + "<div></div>";
    RF.person($("div", box), { people: A.people, value: A.ro, exclude: [own ? R.me.name : A.who], label: own ? "Find your reporting officer" : "Find their reporting officer", onPick: name => { A.ro = name; touched(); } });
  }
  async function loadPeople() {
    const r = await R.people();
    if (r.ok) A.people = r.data || []; else A.perr = { text: r.error, bad: true, status: r.status };
    paintRO();
  }
  function paintSend() {
    const no = A.busy ? "" : !A.who && !own() ? "Choose who it is for first." : A.P.why(), line = A.msg && !A.msg.bad ? "" : no, to = A.msg && A.msg.to;
    $("#awSend", A.pane).innerHTML = `<div class="bar"><button type="button" class="primary" data-aw="send"${A.busy || no ? " disabled" : ""}>${A.busy ? "Sending…" : "Submit"}</button>${line ? `<span class="small muted">${esc(line)}</span>` : ""}${R.say(A.msg)}${to ? `<button type="button" class="small" data-aw="open" data-v="${to[0]}">${esc(to[1])}</button>` : ""}</div>`;
  }
  function touched() { A.dirty = true; if (!A.busy) { A.msg = null; paintSend(); } }
  function fresh() { $("#awDaysBox", A.pane).innerHTML = `<div id="awDays"></div>`; A.P = picker($("#awDays", A.pane), { onChange: touched }); paintFor(); paintReason(); $("#awRemarks", A.pane).value = ""; paintRO(); paintSend(); }

  async function send() {
    const own = self(), body = Object.assign({ teacher: own ? "" : A.who }, A.P.body(), { reason: A.reason, reason_text: A.reason === "Other" ? A.text.trim() : "", remarks: A.remarks.trim(), reporting_officer: own ? R.me.ro || A.ro : A.ro });
    const form = $("#awForm", A.pane);
    A.busy = form.disabled = true; A.msg = null; paintSend();
    const r = await R.api(API, R.json("POST", body));
    A.busy = form.disabled = false;
    if (!r.ok) { A.msg = { text: r.error, bad: true, status: r.status }; paintSend(); return; }
    const to = own ? ["mine", "Open My absences"] : (R.me.reports || []).includes(A.who) ? ["staff", "Open My staff"] : R.me.can_view || R.me.can_team ? ["inbox", "Open All Relief Requests"] : null;
    Object.assign(A, { who: "", ro: "", reason: "", text: "", remarks: "", dirty: false, msg: { text: "Sent." + (r.data.officer_not_told ? " " + r.data.officer_not_told : ""), to } });
    fresh();
  }

  R.tab("away", {
    init(pane) {
      A.pane = pane;
      pane.innerHTML = `<div class="card"><h2>Submit absence</h2><p class="small muted">No relief will be arranged. The reporting officer is told.</p><fieldset id="awForm" style="border:0;margin:0;padding:0;min-width:0"><div class="field" id="awForBox"></div><div id="awDaysBox"></div>
        <div class="field"><div class="flabel">Reason</div><div id="awReason"></div></div><div class="field"><div class="flabel">Remarks (you may leave this out)</div><input id="awRemarks" class="reason-line" maxlength="300" autocomplete="off" aria-label="Remarks"></div>
        <div class="field"><div class="flabel">Reporting officer</div><div id="awRO"></div></div></fieldset><div id="awSend"></div></div>`;
      pane.addEventListener("click", e => {
        const b = e.target.closest("button[data-aw]"), a = b && !b.disabled && b.dataset.aw;
        if (a === "send") send(); else if (a === "open") R.go(b.dataset.v); else if (a === "people") { A.perr = null; paintRO(); }
      });
      pane.addEventListener("input", e => { if (e.target.id === "awWhy") { A.text = e.target.value; touched(); } if (e.target.id === "awRemarks") { A.remarks = e.target.value; touched(); } });
      pane.addEventListener("change", e => {
        if (e.target.id === "awFor") { A.who = e.target.value; A.ro = ""; paintRO(); touched(); }
        if (e.target.id === "awReasonPick") { A.reason = e.target.value; touched(); paintReason(); $(A.reason === "Other" ? "#awWhy" : "#awReasonPick", pane).focus(); }
      });
      fresh();
    },
    dirty() { return A.dirty || A.busy; },
  });

  /* ---------------------------------------------------------------- My staff */
  const T = { pane: null, view: "next", people: [], read: null };
  const next = r => !r.cancelled && last(r) >= RF.today(), shown = r => next(r) === (T.view === "next");
  async function loadStaff() {   /* one answer for both lists: relief.js's cards ask for theirs (load), and wait for it */
    T.read = R.api(API + "/staff");
    const r = await T.read;
    if (r.ok) T.people = r.data.people || [];
    head(); theirs.set(r, d => d.away || []); await relief.load(); theirs.paint();
  }
  const theirs = cards({ load: loadStaff, show: shown, empty: () => (relief.list() || []).some(shown) ? "" : `<div class="card"><p class="muted">${T.view === "next" ? "Nobody is away." : "Nothing here."}</p></div>` });
  const relief = R.absences({ show: shown, load: () => T.read.then(r => r.ok ? { ok: true, status: r.status, data: r.data.relief || [] } : { ok: true, status: 200, data: [] }) });   /* a refusal is said once, by theirs */
  function head() {
    $("#stHead", T.pane).innerHTML = `<div class="ab-top"><div><h2>My staff</h2><p class="small muted">${esc(T.people.length ? `You are the reporting officer of ${T.people.join(", ")}.` : "")}</p></div>
      <div class="seg" role="group" aria-label="Which absences">${[["next", "Coming up"], ["past", "Earlier or cancelled"]].map(([k, label]) => `<button type="button" data-st="${k}" class="${k === T.view ? "on" : ""}" aria-pressed="${k === T.view ? "true" : "false"}">${label}</button>`).join("")}</div></div>`;
  }
  R.tab("staff", {
    init(pane) {
      T.pane = pane; pane.innerHTML = `<div class="card" id="stHead"></div><div id="stAway"></div><div id="stRelief"></div>`;
      head(); theirs.mount($("#stAway", pane)); T.read = Promise.resolve({ ok: true, status: 200, data: {} }); relief.mount($("#stRelief", pane));
      $("#stHead", pane).addEventListener("click", e => { const b = e.target.closest("[data-st]"); if (!b || b.dataset.st === T.view) return; T.view = b.dataset.st; theirs.quiet(); head(); theirs.paint(); relief.paintAll(); $(`[data-st="${T.view}"]`, pane).focus(); });
      loadStaff();
    },
    shown() { theirs.quiet(); loadStaff(); },
    dirty() { return theirs.dirty() || relief.dirty(); },
    reload() { loadStaff(); },
  });
})();
