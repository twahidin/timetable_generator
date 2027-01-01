"use strict";
/* The admin page (/admin): Staff, Students and Ways in. Every check is the server's: this page shows its sentences.
   Names, notes and every server text are untrusted, so they go into the page through esc(). A one-time password is
   kept in S.once only: never stored, never logged, and cleared when the panel closes or another person is picked. The
   temporary passwords of sign-in slips never reach the page's text or S: they go from the one answer straight to two files. */
(function () {
  const $ = (s, el = document) => el.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const AGAIN = "Please sign in again.";
  const SEEN = "admin-moved-seen";
  const DATED = { exams: "exam committee", events: "events committee" }, DATED_TICK = { exams: "Exam committee", events: "Events committee" };   /* the two ticks that carry a last day */
  const GONE = /is not on the published timetable or the staff list\.$/;   /* someone else removed them: the list is read again */
  const S = { tab: "staff", people: [], depts: [], groups: [], committees: [], hints: {}, moved: [], me: "", students: null, ways: null,
              q: "", fr: "", fd: "", fc: "", fg: "", categories: [], sq: "", ticked: new Set(), sel: null, menu: null, once: null, dateOpen: null,
              confirmReset: null, rename: null, ask: null, rmBusy: false, pmsg: null, msg: null, out: false, token: 0,
              staffOff: false, staffAsk: false, wslip: null };
  /* the four committees from the server, then Admin: the choices of the dark bar's two committee menus */
  const category = key => (S.categories.find(c => c[0] === key) || [key, key])[1];
  const committeeChoices = () => [...S.committees, ["admin", "Admin"]];
  const narrow = () => window.matchMedia("(max-width:900px)").matches;

  /* ---------------------------------------------------------------- small helpers */
  const dayStart = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  function fmtTime(t) {
    if (!t) return "Never";
    const d = new Date(t * 1000), now = new Date(), days = Math.round((dayStart(now) - dayStart(d)) / 864e5);
    const tm = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    if (days === 0) return "Today " + tm;
    if (days === 1) return "Yesterday";
    return `${d.getDate()} ${MONTHS[d.getMonth()]}` + (d.getFullYear() !== now.getFullYear() ? " " + d.getFullYear() : "");
  }
  const label = key => (S.groups.find(g => g[0] === key) || [key, key])[1];
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const person = name => S.people.find(p => p.name === name);
  const ticks = () => [...S.ticked];
  const cssq = v => String(v).replace(/["\\]/g, "\\$&");   /* a value inside a [data-…="…"] selector */
  const slipsUrl = names => "/api/relief/code-slips.pdf" + (names ? "?names=" + names.map(encodeURIComponent).join(",") : "");
  const MOST_SLIPS = 200;
  function focusKey() {   /* the table, bar, menu or panel control that has focus, so a redraw can give it back */
    const a = document.activeElement; if (!a || !a.closest || !a.closest("#tbl,#bar,#menu,#panel")) return null;
    const d = a.dataset, q = v => String(v).replace(/["\\]/g, "\\$&");
    if (a.id === "ptitle") return "#ptitle";
    if (d.tick != null) return `[data-tick="${q(d.tick)}"]`;
    if (d.act === "pick") return `[data-act="pick"][data-name="${q(d.name)}"]${d.ed ? '[data-ed="1"]' : ":not([data-ed])"}`;
    if (d.act === "menu") return `[data-act="menu"][data-kind="${q(d.kind)}"]`;
    if (d.act === "swoff" || d.act === "swon") return `[data-act="swoff"],[data-act="swon"]`;   /* the same button, its other way */
    if (d.act) return `[data-act="${q(d.act)}"]`;
    for (const k of ["bx", "dept", "pc"]) if (d[k] != null) return `[data-${k}="${q(d[k])}"]`;
    if (d.puntil != null) return `[data-puntil="${q(d.puntil)}"]`;
    for (const k of ["until", "bgroup", "bro", "prole", "pnote"]) if (d[k] != null) return `[data-${k}]`;
    return null;
  }
  function keepFocus(draw) { const k = focusKey(); draw(); if (k) { const el = $(k); if (el) el.focus(); } }

  async function api(path, body) {
    let r, d = null;
    try { r = await fetch(path, body === undefined ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
    catch (e) { throw new Error("The server could not be reached. Try again."); }
    try { d = await r.json(); } catch (e) { d = null; }
    if (r.status === 401) { S.out = true; S.once = null; drawMsg(); throw new Error(AGAIN); }
    if (!r.ok) throw new Error((d && d.error) || "Something went wrong. Reload the page and try again.");
    return d;
  }

  async function printSlips(url, n) {
    if (n > MOST_SLIPS) { note(`Print slips for at most ${MOST_SLIPS} people at a time.`, true); return; }
    try {
      const r = await fetch(url, { credentials: "same-origin" });
      if (r.status === 401) { S.out = true; S.once = null; drawMsg(); return; }
      if (!r.ok) {
        let d = null; try { d = await r.json(); } catch (e) { d = null; }
        note((d && d.error) || "The slips could not be made. Try again.", true); return;
      }
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await r.blob()); a.download = "code-slips.pdf"; a.rel = "noopener";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
      note(null);
    } catch (e) { note("The server could not be reached. Try again.", true); }
  }

  /* the made slips -> two files saved: the PDF to print and the CSV for a mail merge. Nothing of them is kept */
  function saveFile(blob, name) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name; a.rel = "noopener";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  function saveSlips(d) {
    const bin = atob(d.pdf), bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    saveFile(new Blob([bytes], { type: "application/pdf" }), "sign-in slips.pdf");
    saveFile(new Blob([d.csv], { type: "text/csv;charset=utf-8" }), "sign-in slips.csv");
  }
  const SLIPS = "/api/admin/staff-slips";

  function note(text, bad) { S.msg = text ? { text, bad: !!bad } : null; drawMsg(); }

  /* ---------------------------------------------------------------- loading */
  async function loadPeople() {
    const d = await api("/api/admin/people");
    S.people = d.people; S.depts = d.departments; S.groups = d.groups; S.committees = d.committees || []; S.categories = d.categories || []; S.hints = d.hints || {}; S.moved = d.moved || []; S.me = d.me;
    for (const n of [...S.ticked]) if (!person(n)) S.ticked.delete(n);
    if (S.sel && !person(S.sel)) closePanel();
  }
  /* the list (IDs and classes) and, once, the names for it: they are held in memory here and nowhere else, and a failed names answer only means "not read" */
  async function loadStudents() {
    const [list, nm] = await Promise.all([api("/api/admin/students"), api("/api/student-names?for=admin").catch(() => null)]);
    S.students = list; S.names = nm && nm.ready && nm.names && typeof nm.names === "object" ? nm.names : {}; S.namesReady = !!(nm && nm.ready);
  }
  function setWays(w) { S.ways = w; S.staffOff = !!(w && w.staff_codes && w.staff_codes.off != null); }
  async function loadWays() { setWays(await api("/api/admin/ways")); }
  async function loadNote() { const d = await api("/api/admin/student-note"); S.snote = { saved: d.text, text: d.text, most: d.most, busy: false }; }

  async function reload(which) {
    try { await Promise.all([loadPeople(), which === "all" ? loadStudents() : null]); }
    catch (e) { if (!S.out) note(e.message, true); }
    drawAll();
  }

  /* ---------------------------------------------------------------- top: messages, moved lines, tabs */
  function drawMsg() {
    const el = $("#msg");
    if (S.out) { el.innerHTML = `<div class="msg bad">${esc(AGAIN)} <a href="/login">Sign in</a></div>`; return; }
    el.innerHTML = S.msg ? `<div class="msg ${S.msg.bad ? "bad" : "ok"}">${esc(S.msg.text)}</div>` : "";
  }

  function drawMoved() {
    let seen = null;
    try { seen = localStorage.getItem(SEEN); } catch (e) { seen = null; }
    const key = JSON.stringify(S.moved);
    const el = $("#moved");
    if (!S.moved.length || seen === key) { el.innerHTML = ""; return; }
    el.innerHTML = `<div class="hint"><b>Moved into the accounts:</b><ul style="margin:4px 0 6px 18px;padding:0">${S.moved.map(l => `<li>${esc(l)}</li>`).join("")}</ul>
      <button type="button" data-act="dismiss">Dismiss</button></div>`;
  }

  function drawTabs() {
    const ns = S.students ? S.students.length.toLocaleString() : "…";
    const t = (k, text) => `<button type="button" data-tab="${k}" class="${S.tab === k ? "on" : ""}" ${S.tab === k ? 'aria-current="page"' : ""}>${text}</button>`;
    $("#tabs").innerHTML = t("staff", `Staff (${S.people.length})`) + t("students", `Students (${ns})`) + t("ways", "Settings");
  }

  /* ---------------------------------------------------------------- staff */
  const shown = () => AdminView.shown(S.people, { q: S.q, role: S.fr, committee: S.fc, dept: S.fd, category: S.fg });

  function skeleton() {
    const opt = (v, cur, text) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(text)}</option>`;
    const depts = [...new Set([...S.depts, ...S.people.flatMap(p => p.depts || [])])].sort();
    $("#view").innerHTML = `<div id="hint"></div>
      <div class="row" style="justify-content:flex-end;margin:0 0 8px"><button type="button" class="filebtn" id="slipsAll" data-act="slipsall">Print code slips</button><button type="button" class="primary" data-act="addopen">Add a person</button></div>
      <div id="addbox"></div>
      <div class="filters">
        <input type="search" id="q" placeholder="Search a name" aria-label="Search a name" value="${esc(S.q)}" autocomplete="off">
        <select id="fr" aria-label="Role">${opt("", S.fr, "Role: all")}${S.groups.map(g => opt(g[0], S.fr, g[1])).join("")}</select>
        <select id="fg" aria-label="EAS category">${opt("", S.fg, "EAS category: all")}${S.categories.map(c => opt(c[0], S.fg, c[1])).join("")}${opt("none", S.fg, "No category")}</select>
        <select id="fc" aria-label="Committee">${opt("", S.fc, "Committee: any")}${committeeChoices().map(c => opt(c[0], S.fc, c[1])).join("")}${opt("none", S.fc, "No committee")}${opt("noro", S.fc, "No reporting officer")}${opt("off", S.fc, "Switched off")}</select>
        <select id="fd" aria-label="Department">${opt("", S.fd, "Department: all")}${depts.map(d => opt(d, S.fd, d)).join("")}</select>
        <button type="button" data-act="tickall" id="tickall"></button>
      </div>
      <div id="bar"></div><div id="menu"></div>
      <div class="wrap" id="wrap"><div class="tw" id="tbl"></div><div id="panel"></div></div>`;
  }

  function drawHint() {
    const heads = (S.hints.heads_on_step4 || []).filter(n => person(n) && person(n).group === "teacher");
    const nod = (S.hints.heads_no_dept || []).filter(n => person(n));
    let h = "";
    if (heads.length) h += `<div class="hint">Step 4 lists <b>${esc(plural(heads.length, "teacher", "teachers"))}</b> as HOD or SH whose role here is still Teacher. <button type="button" data-act="makemgmt">Make them management</button></div>`;
    if (nod.length) h += `<div class="hint">${esc(nod.join(", "))} ${nod.length === 1 ? "is" : "are"} HOD or SH with no department, so they change no teaching groups. Press Edit and tick their departments.</div>`;
    $("#hint").innerHTML = h;
  }

  function chips(p) {   /* "Switched off" first, then a chip for each committee and Admin; a dash when there is nothing */
    const c = AdminView.committees(p).map(x => `<span class="c ${esc(x.key)}">${esc(x.text)}</span>`).join("");
    return (p.off ? `<span class="w">Switched off</span> ` : "") + (c || (p.off ? "" : `<span class="w">–</span>`));
  }

  function drawTable() { keepFocus(drawTableNow); }
  function drawTableNow() {
    const list = shown(), all = list.length && list.every(p => S.ticked.has(p.name));
    $("#tickall").textContent = `Tick all shown (${list.length})`;
    $("#slipsAll").hidden = !!S.ticked.size || S.staffOff;   /* relief code slips: refused once staff codes are off */
    const rows = list.map(p => `<tr data-row="${esc(p.name)}" class="${p.name === S.sel ? "sel" : ""}${p.off ? " off" : ""}">
      <td class="ck"><input type="checkbox" data-tick="${esc(p.name)}" aria-label="Tick ${esc(p.name)}" ${S.ticked.has(p.name) ? "checked" : ""}></td>
      <td><button type="button" class="linkbtn" data-act="pick" data-name="${esc(p.name)}" aria-expanded="${p.name === S.sel}">${esc(p.name)}</button>${p.name === S.me ? `<span class="you">you</span>` : ""}${p.staff_only ? `<div class="w">added by name</div>` : ""}</td>
      <td><span class="g ${esc(p.group)}">${esc(label(p.group))}</span>${p.category ? `<div class="w">${esc(category(p.category))}</div>` : ""}</td>
      <td>${chips(p)}</td>
      <td>${(p.depts || []).length ? esc(p.depts.join(", ")) : `<span class="w">–</span>`}</td>
      <td class="w">${esc(fmtTime(p.last))}</td>
      <td class="ed"><button type="button" class="small" data-act="pick" data-ed="1" data-name="${esc(p.name)}" aria-label="Edit ${esc(p.name)}" aria-expanded="${p.name === S.sel}">Edit</button></td></tr>`).join("");
    $("#tbl").innerHTML = `<table><thead><tr><th class="ck"><input type="checkbox" data-act="tickhead" aria-label="Tick everyone shown" ${all ? "checked" : ""}></th><th>Name</th><th>Role</th><th>Committees</th><th>Department</th><th>Last signed in</th><th class="ed"><span class="sr">Edit</span></th></tr></thead>
      <tbody>${rows || `<tr><td colspan="7" class="w" style="padding:14px">No one matches.</td></tr>`}</tbody></table>`;
  }

  /* ---- the dark bar and its menus (every action previews first) */
  function drawBar() { keepFocus(drawBarNow); }
  function drawBarNow() {
    const n = S.ticked.size, bar = $("#bar");
    if (!n) { bar.innerHTML = ""; $("#menu").innerHTML = ""; return; }
    const k = S.menu && S.menu.kind, b = (kind, text, cls) => `<button type="button" data-act="menu" data-kind="${kind}" class="${k === kind ? "on " : ""}${cls || ""}">${text}</button>`;
    const anyOff = ticks().some(x => (person(x) || {}).off);
    const slips = AdminView.barSlips(S.staffOff).map(x => x.kind ? b(x.kind, esc(x.text)) : `<button type="button" data-act="${esc(x.act)}">${esc(x.text)}</button>`).join("");
    bar.innerHTML = `<div class="bar"><b>${n} ticked</b>${b("give", "Add to a committee ▾")}${b("take", "Take off a committee ▾")}${b("group", "Set role ▾")}${b("ro", "Set reporting officer ▾")}
      ${slips}${b("off", "Switch off", "warn")}${anyOff ? b("on", "Switch on") : ""}
      <button type="button" class="clr" data-act="clear">Clear ticks</button></div>`;
    drawMenu();
  }

  const these = n => n === 1 ? "this person" : `these ${n} people`;   /* not "Add 3 people", which reads like Add a person */
  const VERB = { give: n => `Add ${these(n)}`, take: n => `Take off ${these(n)}`,
                 group: n => `Set the role for ${plural(n, "person", "people")}`, ro: n => `Set the reporting officer for ${plural(n, "person", "people")}`, off: n => `Switch off ${plural(n, "person", "people")}`, on: n => `Switch on ${plural(n, "person", "people")}`,
                 uslips: () => "Print" };
  const SLIP_SAYS = "Each slip has a username and a temporary password: the person chooses their own when they first sign in.";

  function menuSum() {
    const m = S.menu;
    const fail = m.fail ? `<div class="sum bad">${esc(m.fail)}</div>` : "";
    const sum = fail + (m.err ? `<div class="sum bad">${esc(m.err)}</div>` : m.lines ? `<div class="sum">${m.lines.map(l => `<p>${esc(l)}</p>`).join("")}</div>` : m.hold ? `<div class="sum">${esc(m.hold)}</div>` : `<div class="sum">Reading what it would do…</div>`);
    const ready = m.lines && !m.busy && (m.kind !== "uslips" || m.count > 0);   /* no slip to print: Print stays off */
    return `${sum}<div class="go"><button type="button" class="primary" data-act="apply" ${ready ? "" : "disabled"}>${esc(VERB[m.kind](S.ticked.size))}</button><button type="button" data-act="cancelmenu"${m.busy && m.kind === "uslips" ? " disabled" : ""}>Cancel</button></div>`;
  }

  /* full: rebuild the choices too; otherwise only the preview and buttons, so a date being typed keeps its focus */
  function drawMenu(full = true) {
    const m = S.menu, el = $("#menu");
    if (!m || !S.ticked.size) { el.innerHTML = ""; return; }
    if (!full && $("#msum")) { $("#msum").innerHTML = menuSum(); return; }
    let opts = "";
    if (m.kind === "give" || m.kind === "take") {
      opts = committeeChoices().map(([k, t]) => `<div class="it"><label><input type="radio" name="bx" data-bx="${esc(k)}" ${m.extra === k ? "checked" : ""}> ${esc(t)}</label>
        ${m.kind === "give" && k === m.extra && DATED[k] ? `until <input type="date" data-until="1" value="${esc(m.until)}" aria-label="Last day of the ${DATED[k]} access">` : ""}</div>`).join("");
    } else if (m.kind === "uslips") {
      opts = `<div class="w">${esc(SLIP_SAYS)}</div>`;
    } else if (m.kind === "group" && m.mgmt) {
      opts = `<div class="w">Each person gets the role step 4 names for them: HOD or SH.</div>`;
    } else if (m.kind === "group") {
      opts = `<div class="it"><label>Role <select data-bgroup="1">${S.groups.map(g => `<option value="${esc(g[0])}"${g[0] === m.group ? " selected" : ""}>${esc(g[1])}</option>`).join("")}</select></label></div>`;
    } else if (m.kind === "ro") {
      opts = `<div class="it"><label>Reporting officer ${AdminView.officerFor(S.people, m.ro)}</label></div><div class="w">Told of their absences, and may ask for relief for them.</div>`;
    } else {
      opts = `<div class="w">${m.kind === "off" ? "They are signed out and cannot sign in until switched on." : "They can sign in again."}</div>`;
    }
    el.innerHTML = `<div class="menu">${opts}<div id="msum">${menuSum()}</div></div>`;
  }

  function bulkBodies(preview) {
    const m = S.menu, b = { names: ticks(), action: m.kind, preview };
    if (m.kind === "give" || m.kind === "take") b.extra = m.extra;
    if (m.kind === "give" && DATED[m.extra]) b.until = m.until;
    if (m.kind === "group" && !m.mgmt) b.group = m.group;
    if (m.kind === "ro") b.ro = m.ro;
    if (!(m.kind === "group" && m.mgmt)) return [b];
    const by = { hod: [], sh: [] };   /* "Make them management": each one's own role, one call for HOD and one for SH */
    for (const n of b.names) { const r = String((person(n) || {}).role || "").trim().toLowerCase(); if (by[r]) by[r].push(n); }
    return Object.keys(by).filter(g => by[g].length).map(g => ({ names: by[g], action: "group", group: g, preview }));
  }

  async function previewMenu() {
    const m = S.menu; if (!m) return;
    const my = ++S.token;
    m.lines = null; m.err = null; m.hold = null;
    if (m.kind === "give" && DATED[m.extra] && !m.until) { m.hold = "Pick the last day first."; drawMenu(false); return; }
    if (m.kind === "ro" && !m.ro) { m.hold = "Choose the reporting officer first."; drawMenu(false); return; }
    drawMenu(false);
    try {
      if (m.kind === "uslips") {
        const d = await api(SLIPS, { names: ticks(), preview: true });
        if (my !== S.token || S.menu !== m) return;
        m.lines = d.lines; m.chosen = d.chosen; m.count = d.count;
        drawMenu(false); return;
      }
      const lines = [];
      for (const b of bulkBodies(true)) {
        const d = await api("/api/admin/bulk", b);
        if (my !== S.token || S.menu !== m) return;
        if (m.mgmt) lines.push(`${label(b.group)}: ${b.names.join(", ")}.`);
        lines.push(...d.lines);
      }
      m.lines = lines;
    } catch (e) {
      if (my !== S.token || S.menu !== m) return;
      if (GONE.test(e.message) && await barGone(e.message)) return;
      m.err = e.message;
    }
    drawMenu(false);
  }

  /* a bar call refused because a ticked person is no longer on the staff list (someone else removed them): the list is
     read again, which drops their tick; the sentence goes on the message line, and the menu closes when no tick is left or
     previews again. false when no tick went, so the caller shows the sentence as it is (no loop) */
  async function barGone(text) {
    const before = S.ticked.size;
    try { await loadPeople(); } catch (e) { return false; }
    if (S.ticked.size >= before) return false;
    note(text, true);
    if (!S.ticked.size) S.menu = null;
    else if (S.menu) { S.menu.fail = null; S.menu.busy = false; }
    drawAll();
    if (S.menu) previewMenu();
    return true;
  }

  function openMenu(kind, mgmt) {
    if (S.menu && S.menu.kind === kind && !mgmt) { S.menu = null; drawBar(); return; }
    const first = ticks().map(person).filter(Boolean)[0], r = first && String(first.role || "").trim().toLowerCase();
    S.menu = { kind, extra: "relief", until: "", ro: "", group: r === "sh" ? "sh" : r === "hod" ? "hod" : "teacher", lines: null, err: null, hold: null, busy: false, fail: null, mgmt: !!mgmt,
               chosen: [], count: 0 };
    drawBar(); previewMenu();
  }

  async function applyMenu() {
    const m = S.menu; if (!m || !m.lines || m.busy) return;
    if (m.kind === "uslips") return printUsernameSlips(m);
    m.busy = true; m.fail = null; drawMenu(false);
    const said = []; let did = false;
    try {
      for (const b of bulkBodies(false)) {
        const d = await api("/api/admin/bulk", b);
        did = did || d.applied; said.push(...d.lines);
      }
    } catch (e) {
      if (S.out) return;
      if (GONE.test(e.message) && await barGone(e.message)) return;
      m.busy = false; m.fail = e.message;
      if (did) { try { await loadPeople(); } catch (x) { /* the preview below reports it */ } drawTable(); }
      previewMenu();   /* the buttons live again once the preview is read */
      return;
    }
    S.menu = null; S.ticked.clear(); S.token++;
    note(did ? said.join(" ") : "Nothing changed: " + said.join(" "), false);
    try { await loadPeople(); }
    catch (e) { if (!S.out) note((did ? said.join(" ") + " " : "") + "The list could not be refreshed. Reload the page.", true); }
    drawAll();
  }

  /* the dark bar's Print username slips, after its preview: the ticked people who chose a password are sent back as the
     preview named them, so a person who chose one since is refused (409) and the preview is read again with them named */
  async function printUsernameSlips(m) {
    if (!m.count) return;
    m.busy = true; m.fail = null; drawMenu(false);
    let n;
    try { const d = await api(SLIPS, { names: ticks(), preview: false, chosen: m.chosen }); saveSlips(d); n = d.count; }
    catch (e) {
      if (S.out) { m.busy = false; drawMenu(false); return; }
      if (GONE.test(e.message) && await barGone(e.message)) return;
      m.busy = false; m.fail = e.message;
      if (S.menu === m) previewMenu();
      else note(e.message, true);   /* the menu was replaced meanwhile: the failure still reaches the message line */
      return;
    }
    if (S.menu === m) { S.menu = null; S.ticked.clear(); S.token++; }
    note(AdminView.slipsSaved(n), false);
    try { await Promise.all([loadPeople(), loadWays()]); }
    catch (e) { if (!S.out) note(AdminView.slipsSaved(n) + " The list could not be refreshed. Reload the page.", true); }
    drawAll();
  }

  /* ---- one person's panel */
  function closePanel() { S.sel = null; S.once = null; S.confirmReset = null; S.rename = null; S.pmsg = null; S.dateOpen = null; S.ask = null; }

  /* a redraw while the until date is being typed would wipe it: wait until focus leaves the box (focusout below) */
  function typingDay() {
    const a = document.activeElement, el = $("#panel");
    if (!a || !a.dataset || a.dataset.puntil == null || !el || !el.contains(a) || el.dataset.who !== S.sel) return false;
    const p = person(S.sel), stored = (p && p.extras && p.extras[a.dataset.puntil]) || "";
    return !!(a.validity && a.validity.badInput) || (!AdminView.wholeDay(a.value) && a.value !== stored);   /* a whole date redraws (a refusal shows) */
  }
  function drawPanel() {
    if (typingDay()) { S.panelLate = true; return; }
    S.panelLate = false; keepFocus(drawPanelNow);
  }
  function focusLost() { const a = document.activeElement; return !a || a === document.body; }
  function drawPanelNow() {
    const el = $("#panel"), p = S.sel && person(S.sel);
    $("#wrap").classList.toggle("nopanel", !p);
    el.dataset.who = p ? p.name : "";
    if (!p) { el.innerHTML = ""; return; }
    const head = p.group === "hod" || p.group === "sh";
    const sub = p.staff_only ? "Added by name: not on the published timetable" : "On the published timetable";
    const x = p.extras || {}, dated = k => !!x[k] || (S.dateOpen && S.dateOpen.name === p.name && S.dateOpen.key === k);
    const map = head ? `<div class="r"><div class="l" id="deptsl">Changes the teaching groups of</div><div class="depts" role="group" aria-labelledby="deptsl">${S.depts.map(d => `<label class="ck2"><input type="checkbox" data-dept="${esc(d)}" ${(p.depts || []).includes(d) ? "checked" : ""}> ${esc(d)}</label>`).join("") || `<span class="w">The setup has no departments yet.</span>`}</div>
      <div class="w">From step 4; tick more if they look after two.</div></div>` : "";
    const gives = (p.gives || []).map(g => `<li>${g.strong ? `<span class="mark" aria-hidden="true">✱</span><span class="sr">Needs a password account: </span>` : ""}${esc(g.text)}</li>`).join("");
    const noPw = AdminView.noPassword(p), can = AdminView.canRemove(p, S.me);
    const rm = !can.ok ? `<div class="rm w">${esc(can.why)}</div>`
      : `<div class="rm">${S.ask === p.name
          ? `<div class="ask" role="alert">Remove ${esc(p.name)}? Their username and password go, their code stops working and their Telegram chat is unlinked. What they changed stays in the History. This cannot be put back.</div><button type="button" class="danger" data-act="rmgo"${S.rmBusy ? " disabled" : ""}>Yes, remove</button> <button type="button" data-act="rmno"${S.rmBusy ? " disabled" : ""}>Cancel</button>`
          : `<button type="button" class="danger" data-act="rmask">Remove this person</button>`}</div>`;
    const suggest = p.name.toLowerCase().replace(/\s+/g, ".").replace(/[^a-z0-9._-]/g, "").slice(0, 40);
    const acct = p.username
      ? (S.rename && S.rename.name === p.name
        ? `<div class="row"><input id="uname2" type="text" value="${esc(S.rename.value)}" aria-label="New username" maxlength="40" autocomplete="off" autocapitalize="none" spellcheck="false" style="max-width:220px"><button type="button" class="primary small" data-act="renamego"${S.rename.busy ? " disabled" : ""}>Save</button><button type="button" class="small" data-act="renameno"${S.rename.busy ? " disabled" : ""}>Cancel</button></div>
          <div class="w">${p.name === S.me ? "Saving keeps you signed in here; your other sessions end." : `${p.has_password ? "Saving keeps their password" : "They have no password yet"}, and signs them out everywhere.`}</div>`
        : `<div>Username <b>${esc(p.username)}</b> <span class="w">· ${p.has_password ? "password set" : "no password yet"}</span> <button type="button" class="small" data-act="rename">Change username</button></div>`)
      : `<div class="w" style="margin-bottom:4px">No username yet.</div><div class="row"><input id="uname" type="text" value="${esc(suggest)}" aria-label="Username" autocomplete="off" style="max-width:220px"></div>`;
    const resetBtn = p.username ? (S.confirmReset === p.name
      ? `<span class="w">Give ${esc(p.name)} a new one-time password and sign them out everywhere?</span> <button type="button" class="primary small" data-act="reset">Yes, reset it</button> <button type="button" class="small" data-act="resetno">Cancel</button>`
      : `<button type="button" data-act="resetask">Reset password</button>`)
      : `<button type="button" data-act="mkaccount">Make a password account</button>`;
    const once = S.once && S.once.name === p.name ? `<div class="once" role="status">Shown once. Give it to ${esc(p.name)}; they pick their own when they next sign in. They are signed out everywhere now.<code>${esc(S.once.value)}</code></div>` : "";
    el.innerHTML = `<div class="side" role="region" aria-labelledby="ptitle"><div class="row" style="justify-content:space-between;flex-wrap:nowrap"><h2 id="ptitle" tabindex="-1">${esc(p.name)}</h2><button type="button" class="small" data-act="closepanel" aria-label="Close">✕</button></div>
      <div class="sub">${esc(sub)}${p.off ? " · switched off" : ""}</div>
      ${S.pmsg ? `<div class="msg ${S.pmsg.bad ? "bad" : "ok"}" style="margin:8px 0" role="status">${esc(S.pmsg.text)}</div>` : ""}
      <div class="r"><div class="l"><label for="prole">Role</label> <span class="w">· one</span></div><select id="prole" data-prole="1">${S.groups.map(g => `<option value="${esc(g[0])}"${g[0] === p.group ? " selected" : ""}>${esc(g[1])}</option>`).join("")}</select></div>
      ${p.group === "executive" ? `<div class="r"><div class="l"><label for="pcat">EAS category</label> <span class="w">· a label only: it changes nothing they can do</span></div><select id="pcat" data-pcat="1"><option value="">None</option>${S.categories.map(c => `<option value="${esc(c[0])}"${c[0] === p.category ? " selected" : ""}>${esc(c[1])}</option>`).join("")}</select></div>` : ""}
      ${map}
      <div class="r"><div class="l"><label for="pro">Reporting officer</label> <span class="w">· told of their absences, and may ask for relief for them</span></div>${AdminView.officer(p, S.people)}</div>
      <div class="r" role="group" aria-labelledby="pcoml"><div class="l"><span id="pcoml">Committees</span> <span class="w">· tick any number</span></div>
        <label class="ck2"><input type="checkbox" data-pc="timetable" ${x.timetable ? "checked" : ""}> Timetable committee</label>
        <label class="ck2"><input type="checkbox" data-pc="relief" ${x.relief ? "checked" : ""}> Relief team</label>
        ${["exams", "events"].map(k => `<div class="ck2"><label><input type="checkbox" data-pc="${k}" ${dated(k) ? "checked" : ""}> ${DATED_TICK[k]}</label>${dated(k) ? ` <span class="w">until</span> <input type="date" data-puntil="${k}" value="${esc(x[k] || "")}" aria-label="Last day of the ${DATED[k]} access">` : ""}</div>`).join("")}</div>
      <div class="r"><div class="l">Timetable options</div>
        <label class="ck2"><input type="checkbox" data-pc="options" ${x.options ? "checked" : ""} aria-describedby="poptw"> Timetable options <span class="w" id="poptw">· Looks at and compares timetables that are not published, and every class's and teacher's published timetable beside them. Nothing else.</span></label></div>
      <div class="r"><div class="l">Admin</div>
        <label class="ck2"><input type="checkbox" data-pc="admin" ${x.admin ? "checked" : ""}${x.timetable ? "" : " disabled"} aria-describedby="padmw"> Admin <span class="w" id="padmw">${x.timetable ? "· opens this page" : "· needs the Timetable committee"}</span></label></div>
      <div class="r"><div class="l">What this gives them</div><div class="can"><ul>${gives}</ul></div>${noPw ? `<div class="w" style="margin-top:4px">${esc(noPw)}</div>` : ""}</div>
      <div class="r"><div class="l">Way to sign in</div>${acct}</div>
      <div class="r"><div class="l">Note</div><input type="text" data-pnote="1" maxlength="200" value="${esc(p.note || "")}" aria-label="Note" style="width:100%" placeholder="Only admins see this"></div>
      <div class="btns">${resetBtn}<a class="filebtn" href="/history?who=${encodeURIComponent(p.name)}">Their changes</a>
        <button type="button" class="${p.off ? "" : "danger"}" data-act="${p.off ? "swon" : "swoff"}">${p.off ? "Switch on" : "Switch off"}</button></div>
      ${once}${rm}</div>`;
  }

  /* a refusal saying the person is no longer on the staff list: someone else removed them, so the list is read again
     (the panel closes in loadPeople) and the sentence moves to the message line when the panel has gone */
  async function ifGone(text) {
    if (!GONE.test(text)) return;
    try { await loadPeople(); } catch (e) { /* the sentence below still says what happened */ }
    if (!S.sel) note(text, true);
  }

  /* every refusal redraws from S.people, so the control shows the stored value again */
  async function savePerson(body, ok) {
    S.pmsg = null;
    try {
      await api("/api/admin/person", body);
      S.pmsg = ok ? { text: ok, bad: false } : null;
      await loadPeople();
    } catch (e) { if (!S.out) { S.pmsg = { text: e.message, bad: true }; await ifGone(e.message); } }
    drawAll();
  }

  async function removePerson(p) {
    if (S.rmBusy || S.ask !== p.name) return;   /* one press, one call */
    const name = p.name;
    S.rmBusy = true; S.pmsg = null; drawPanel(); focusPanel();   /* "Yes, remove" is disabled now: focus to the heading */
    let said = null, failed = null;
    try { said = (await api("/api/admin/remove", { name })).text; }
    catch (e) { if (S.out) { S.rmBusy = false; drawPanel(); return; } failed = e.message; }
    S.rmBusy = false;
    const here = S.sel === name;   /* the admin may have opened someone else while it was sent */
    if (said) { if (here) closePanel(); note(said, false); }
    else if (here) { S.ask = null; S.pmsg = { text: failed, bad: true }; }
    else note(failed, true);
    try { await loadPeople(); }
    catch (e) { if (!S.out) note((said ? said + " " : "") + "The list could not be refreshed. Reload the page.", true); }
    if (failed && here && !S.sel) note(failed, true);   /* the person has gone already: the panel closed with the reload */
    if (S.menu && !S.ticked.size) S.menu = null;
    drawAll();
    if (S.menu) previewMenu();   /* the preview must not still name the person who went */
    if (said && here) { const q = $("#q"); if (q) q.focus({ preventScroll: true }); }   /* their row and its Edit button are gone */
    else if (S.sel === name && focusLost()) focusPanel();
  }

  const BAD_NAME = "A username is 3 to 40 letters, digits, dots, dashes or underscores.";
  function focusName() { const i = $("#uname2"); if (i) i.focus(); }
  async function rename(p) {
    const r = S.rename;
    if (!r || r.name !== p.name || r.busy) return;   /* one save at a time: a second press must not send again */
    const typed = ($("#uname2") || {}).value || "", u = typed.trim().toLowerCase();
    r.value = typed; S.pmsg = null;
    if (!/^[a-z0-9._-]{3,40}$/.test(u)) { S.pmsg = { text: u ? BAD_NAME : "Type a username.", bad: true }; drawPanel(); return focusName(); }
    if (u === p.username) { S.rename = null; return drawPanel(); }
    r.busy = true; drawPanel();
    const mine = p.name === S.me;
    const say = mine ? `Your username is now ${u}. You stay signed in here; your other sessions end.`
      : `${p.name}: username is now ${u}. ${p.has_password ? "They keep their password and are" : "They are"} signed out everywhere.`;
    try { await api("/api/admin/person", { name: p.name, username: u }); }
    catch (e) {
      r.busy = false;
      if (!S.out && S.sel === p.name) { S.pmsg = { text: e.message, bad: true }; await ifGone(e.message); }
      drawAll(); if (S.rename === r && S.sel === p.name) focusName();
      return;
    }
    if (S.rename === r) S.rename = null;
    if (S.sel === p.name) S.pmsg = { text: say, bad: false };
    try { await loadPeople(); }
    catch (e) { if (!S.out) note(say + " The list could not be refreshed. Reload the page.", true); }
    drawAll();
  }

  async function reset(body) {
    S.pmsg = null; S.confirmReset = null; S.once = null;
    try {
      const d = await api("/api/admin/reset", body);
      S.once = { name: body.name, value: d.once };
      await loadPeople();
    } catch (e) { if (!S.out) { S.pmsg = { text: e.message, bad: true }; await ifGone(e.message); } }
    drawAll();
    if (S.sel === body.name && focusLost()) focusPanel();   /* "Yes, reset it" has gone: the password box or the sentence replaced it */
  }

  /* ---- add a person */
  function drawAdd(open) {
    const el = $("#addbox");
    if (!open) { el.innerHTML = ""; return; }
    el.innerHTML = `<div class="menu add" style="margin-top:0"><div class="l">Add a person who is not on the timetable</div>
      <div class="row"><input id="addName" type="text" maxlength="100" placeholder="Their name" aria-label="Name" autocomplete="off">
      <select id="addGroup" aria-label="Role">${S.groups.map(g => `<option value="${esc(g[0])}"${g[0] === "executive" ? " selected" : ""}>${esc(g[1])}</option>`).join("")}</select>
      <button type="button" class="primary" data-act="addgo">Add</button><button type="button" data-act="addno">Cancel</button></div>
      <div id="addMsg" class="sum bad" hidden></div></div>`;
    $("#addName").focus();
  }

  async function addPerson() {
    const name = $("#addName").value.trim(), group = $("#addGroup").value, m = $("#addMsg");
    m.hidden = true;
    try {
      const item = await api("/api/admin/person", { name, group, added: true });
      await loadPeople();
      closePanel(); S.sel = item.name; S.q = ""; S.fr = ""; S.fd = ""; S.fc = ""; S.fg = "";
      note(`${item.name} is on the staff list.`, false);
      skeleton(); drawAll(); focusPanel();
    } catch (e) { if (!S.out) { m.textContent = e.message; m.hidden = false; } }
  }

  /* ---------------------------------------------------------------- students and ways in */
  function drawStudents() {
    const named = !!S.namesReady;
    $("#view").innerHTML = `<div class="row" style="margin:0 0 10px"><input type="search" id="sq" placeholder="${named ? "Search an ID, name or class" : "Search an ID or class"}" aria-label="Search students" value="${esc(S.sq)}" autocomplete="off" style="min-width:220px">
      <span class="w" id="sn"></span><span style="margin-left:auto"></span><button type="button" class="filebtn" data-act="slipsstu">Print code slips</button></div>
      <div class="tw"><div id="stbl"></div></div>`;
    drawStudentRows();
  }
  function drawStudentRows() {   /* the table from what is in memory and the search box: no request */
    const total = (S.students || []).length, v = AdminView.studentRows(S.students, S.names, S.namesReady, S.sq), named = v.named;
    $("#sn").textContent = `${v.rows.length} of ${total}`;
    const shownRows = v.rows.slice(0, 500);
    $("#stbl").innerHTML = `<table><thead><tr><th>ID</th>${named ? "<th>Name</th>" : ""}<th>Class</th></tr></thead><tbody>${shownRows.map(s => `<tr><td>${esc(s.id)}</td>${named ? `<td>${s.name ? esc(s.name) : `<span class="w">${esc(AdminView.NO_NAME)}</span>`}</td>` : ""}<td>${esc(s.class)}</td></tr>`).join("")
      || `<tr><td colspan="${named ? 3 : 2}" class="w" style="padding:14px">${total ? "No one matches." : "No students list is published yet."}</td></tr>`}</tbody></table>${v.rows.length > shownRows.length ? `<div class="w" style="padding:8px">Showing the first 500. Search to narrow it.</div>` : ""}${named ? `<div class="w" style="padding:8px">Names are kept in the hub and cannot be changed here.</div>` : ""}`;
  }

  const SHARED_NAMES = AdminView.SHARED_NAMES;

  function wayButton(b) {
    return `<button type="button" class="${esc(b.cls)}" data-act="${esc(b.act)}"${b.code ? ` data-code="${esc(b.code)}"` : ""}${b.off != null ? ` data-off="${b.off ? 1 : 0}"` : ""}>${esc(b.text)}</button>`;
  }

  /* the box under the table: the question before staff codes go off, or the preview of the sign-in slips */
  function waysBox() {
    const w = S.ways, m = S.wslip;
    if (S.staffAsk) return `<div class="menu" role="alert"><div>${esc(AdminView.staffOffAsk((w.staff_codes || {}).waiting || 0))}</div>
      <div class="go"><button type="button" class="danger" data-act="staffcodes" data-off="1">Turn off staff codes</button><button type="button" data-act="staffno">Cancel</button></div></div>`;
    if (!m) return "";
    const fail = m.fail ? `<div class="sum bad">${esc(m.fail)}</div>` : "";
    const sum = m.err ? `<div class="sum bad">${esc(m.err)}</div>` : m.busy ? `<div class="sum">Making the slips…</div>`
      : m.lines ? `<div class="sum">${m.lines.map(l => `<p>${esc(l)}</p>`).join("")}</div>` : `<div class="sum">Reading what it would do…</div>`;
    return `<div class="menu"><div class="w">${esc(SLIP_SAYS)}</div><div role="status" id="wsum" tabindex="-1">${fail}${sum}</div>
      <div class="go"><button type="button" class="primary" data-act="wslipgo" ${m.lines && m.count && !m.busy ? "" : "disabled"}>Print</button><button type="button" data-act="wslipno"${m.busy ? " disabled" : ""}>Cancel</button></div></div>`;
  }

  /* ---------------------------------------------------------------- the Student names card (Settings tab): one look when the tab opens, one read per press, never a poll */
  function fmtReadAt(ts) {   /* the time of the last read in this browser's clock: "10:42 am", with the day when it was not today */
    if (!ts) return "";
    const d = new Date(ts * 1000), tm = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    return dayStart(d).getTime() === dayStart(new Date()).getTime() ? tm : `${d.getDate()} ${MONTHS[d.getMonth()]}, ${tm}`;
  }
  function namesCardHtml() {
    const nc = S.nc || {}, v = AdminView.namesCard(nc.d, nc.d ? fmtReadAt(nc.d.read_at_ts) : "");
    const line = l => `<p class="${l.bad ? "bad" : ""}">${esc(l.text)}</p>`;
    let h = `<h2>Student names</h2>`;
    if (!nc.d) h += `<p class="w">${nc.fail ? "" : "Looking…"}</p>`;
    if (v.off) h += `<p>${esc(v.off)}</p><ol>${v.steps.map(x => `<li>${esc(x)}</li>`).join("")}</ol>`;
    h += v.lines.map(line).join("");
    if (nc.fail) h += `<p class="bad">${esc(nc.fail)}</p>`;
    if (nc.d && nc.d.set_up) h += `<div class="go"><button type="button" data-act="namesread"${nc.busy ? " disabled" : ""}>Read again now</button>${nc.busy ? ` <span class="w" role="status">Reading from the hub…</span>` : ""}</div>`;
    if (v.clean) h += `<div class="sum">${v.clean.lines.map(x => `<p>${esc(x)}</p>`).join("")}${v.clean.left.length ? `<p>These files may still hold a name:</p><ul>${v.clean.left.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}</div>`;
    return h;
  }
  function drawNamesCard() {
    const el = $("#namescard"); if (!el) return;
    const had = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.act === "namesread";
    el.innerHTML = namesCardHtml();
    if (had) { const b = $('[data-act="namesread"]', el); if (b) b.focus(); }
  }
  async function loadNames(post) {
    S.nc = S.nc || {}; S.nc.fail = null; S.nc.busy = !!post; drawNamesCard();
    try { S.nc.d = await api(post ? "/api/admin/student-names/read" : "/api/admin/student-names", post ? {} : undefined); }
    catch (e) { S.nc.fail = S.out ? null : e.message; }   /* the last good answer stays on the card */
    S.nc.busy = false;
    drawNamesCard();
  }

  function drawWays() {
    const w = S.ways;
    if (!w) { $("#view").innerHTML = `<p class="muted">Loading…</p>`; return; }
    const rows = AdminView.waysRows(w).map(r => `<tr><td>${r.bold ? `<b>${esc(r.name)}</b>` : esc(r.name)}</td><td>${r.cls ? `<span class="${esc(r.cls)}">${esc(r.state)}</span>` : esc(r.state)}</td>
      <td><span style="display:inline-flex;gap:6px;flex-wrap:wrap">${r.buttons.map(wayButton).join("")}</span></td></tr>`).join("");
    $("#view").innerHTML = `${w.secret_key ? "" : `<div class="hint">Accounts need SECRET_KEY in Railway variables.</div>`}
      ${w.recovery_warn ? `<div class="hint">${esc(w.recovery_warn)}</div>` : ""}
      <div class="tw ways"><table><thead><tr><th style="width:34%">Way to sign in</th><th>State</th><th></th></tr></thead><tbody>
      ${rows}</tbody></table></div>
      <div id="wbox" style="margin-top:10px">${waysBox()}</div>
      <div class="w" style="margin-top:8px">"Used … times" counts sign-ins with the shared code in the last week, so you can see when it is safe to turn off.</div>${wholeBox(w)}${noteBox()}
      <div class="side" id="namescard" style="margin-top:14px"></div>`;
    drawNamesCard();
  }
  function noteBox() {   /* the typed words live in S.snote, so a redraw of the tab keeps them */
    const n = S.snote; if (!n) return "";
    return `<div class="tw ways" style="margin-top:18px"><table><thead><tr><th><label for="snote">Note under students' timetables</label></th></tr></thead><tbody>
      <tr><td><textarea id="snote" rows="4" maxlength="${n.most}" style="width:100%;box-sizing:border-box;font:inherit;line-height:1.5;padding:8px 10px;border:1px solid var(--line);border-radius:8px">${esc(n.text)}</textarea>
      <div style="margin-top:8px"><button class="small" data-act="snotesave"${n.busy || n.text === n.saved ? " disabled" : ""}>Save the note</button></div></td></tr></tbody></table></div>
      <div class="w" style="margin-top:8px">Shown after "Note:" at the bottom of every class and student timetable, on screen and in the PDFs. Leave the box empty for no note. No need to publish again; the class and student books take a few minutes to follow.</div>`;
  }
  async function saveNote() {
    const n = S.snote; if (!n || n.busy) return;
    n.busy = true; $('[data-act="snotesave"]').disabled = $("#snote").readOnly = true;   /* nothing typed is lost to the answer */
    try {
      const d = await api("/api/admin/student-note", { text: n.text });
      n.saved = d.text; n.text = d.text; note(d.text ? "The note is saved." : "The note is removed.", false);
    } catch (e) { if (!S.out) note(e.message, true); }
    n.busy = false;
    drawWaysFocus("#snote");
  }
  function wholeBox(w) {
    const r = AdminView.wholeRow(w);
    return `<div class="tw ways" style="margin-top:18px"><table><thead><tr><th style="width:34%">What teachers see</th><th style="width:33%">State</th><th></th></tr></thead><tbody>
      <tr><td><b>${esc(r.name)}</b></td><td>${r.cls ? `<span class="${esc(r.cls)}">${esc(r.state)}</span>` : esc(r.state)}</td><td>${wayButton(r.button)}</td></tr></tbody></table></div>
      <div class="w" style="margin-top:8px">${esc(r.note)}</div>`;
  }
  const onWays = () => S.tab === "ways";
  function drawWaysFocus(sel) {   /* redraw, and put focus on sel when the pressed button has gone */
    if (!onWays()) return;
    drawWays();
    if (sel && focusLost()) { const el = $(sel); if (el) el.focus(); }
  }

  async function turnShared(code, off) {
    try { setWays(await api("/api/admin/shared-off", { code, off })); note(`${SHARED_NAMES[code] || "The code"} is ${off ? "off" : "on"}.`, false); }
    catch (e) { if (!S.out) note(e.message, true); }
    if (onWays()) drawWays();
  }

  async function turnStaff(off) {
    S.staffAsk = false;
    try { setWays(await api("/api/admin/staff-codes", { off })); note(off ? "Staff codes are off: staff sign in with a username and password." : "Staff codes are on.", false); }
    catch (e) { if (!S.out) note(e.message, true); }
    drawWaysFocus('[data-act="staffask"],[data-act="staffcodes"]');
  }

  async function turnWhole(on) {
    try { setWays(await api("/api/admin/teachers-whole", { on })); note(on ? "Teachers see the whole timetable, without the load." : "Teachers see their own timetable and the classes once staff codes are off.", false); }
    catch (e) { if (!S.out) note(e.message, true); }
    drawWaysFocus('[data-act="whole"]');
  }

  /* Make accounts and print slips: a preview of everyone who gets a slip, then Print makes them and saves the two files */
  async function previewWays(fail) {
    const m = { lines: null, chosen: [], count: 0, err: null, fail: fail || null, busy: false };
    S.wslip = m; S.staffAsk = false; drawWaysFocus();
    try {
      const d = await api(SLIPS, { names: null, preview: true });
      if (S.wslip !== m) return;
      m.lines = d.lines; m.chosen = d.chosen; m.count = d.count;
    } catch (e) { if (S.wslip !== m) return; m.err = S.out ? AGAIN : e.message; }
    drawWaysFocus('[data-act="wslipgo"]:not([disabled]),[data-act="wslipno"]');
  }

  async function printWays() {
    const m = S.wslip; if (!m || !m.lines || !m.count || m.busy) return;
    m.busy = true; m.fail = null; drawWaysFocus("#wsum");   /* both buttons are off until the answer: the server cannot be stopped */
    let n;
    try { const d = await api(SLIPS, { names: null, preview: false, chosen: m.chosen }); saveSlips(d); n = d.count; }
    catch (e) {
      if (S.wslip !== m) { if (!S.out) note(e.message, true); return; }
      if (S.out) { m.busy = false; drawWaysFocus(); return; }
      return previewWays(e.message);   /* the error stays above the preview, read again */
    }
    if (S.wslip === m) S.wslip = null;
    note(AdminView.slipsSaved(n), false);
    try { await Promise.all([loadWays(), loadPeople()]); }
    catch (e) { if (!S.out) note(AdminView.slipsSaved(n) + " The counts could not be refreshed. Reload the page.", true); }
    drawWaysFocus('[data-act="mkslips"]');
  }

  /* ---------------------------------------------------------------- drawing it all */
  function drawStaff() { drawHint(); drawTable(); drawBar(); drawPanel(); }
  function drawAll() {
    drawMsg(); drawMoved(); drawTabs();
    if (S.tab === "staff") { if (!$("#tbl")) skeleton(); drawStaff(); }
    else if (S.tab === "students") drawStudents();
    else drawWays();
  }

  async function showTab(tab) {
    if (tab === S.tab) return;
    S.tab = tab; S.menu = null; S.once = null; S.confirmReset = null; S.rename = null; S.staffAsk = false; S.wslip = null; note(null);
    if (tab === "staff") skeleton();
    if (tab === "ways") { S.ways = null; S.snote = null; S.nc = null; }
    drawAll();
    if (tab === "ways") { loadNames(false); }
    if (tab === "ways") { try { await Promise.all([loadWays(), loadNote()]); } catch (e) { if (!S.out) note(e.message, true); } if (onWays()) drawWays(); }
  }

  /* ---------------------------------------------------------------- events */
  /* Name, Edit or the row open a person's panel; pressing the same person again closes it. Focus goes to the panel's
     heading when it opens, and back to that row's Edit button when it closes */
  function focusPanel() { const h = $("#ptitle"); if (h) h.focus({ preventScroll: true }); }
  function pick(name) {
    if (S.sel === name) return shut();
    closePanel(); S.sel = name; drawTable(); drawPanel(); focusPanel();
  }
  function shut() {
    const n = S.sel; if (!n) return;
    closePanel(); drawTable(); drawPanel();
    const b = $(`[data-act="pick"][data-ed="1"][data-name="${cssq(n)}"]`); if (b) b.focus();
  }

  document.addEventListener("click", e => {
    if (e.target.id === "panel" && S.sel && narrow()) return void shut();   /* a press on the dimmed page beside the panel */
    const t = e.target.closest("[data-act],[data-tab],tr[data-row]");
    if (!t || t.tagName === "INPUT" && !t.dataset.act) return;
    if (t.dataset.tab) return void showTab(t.dataset.tab);
    if (!t.dataset.act) { if (!e.target.closest("input,button,a")) pick(t.dataset.row); return; }
    const a = t.dataset.act, p = S.sel && person(S.sel);
    if (a === "pick") pick(t.dataset.name);
    else if (a === "closepanel") shut();
    else if (a === "dismiss") { try { localStorage.setItem(SEEN, JSON.stringify(S.moved)); } catch (x) { /* kept for this visit only */ } $("#moved").innerHTML = ""; }
    else if (a === "tickall") { const l = shown(); const all = l.every(x => S.ticked.has(x.name)); l.forEach(x => all ? S.ticked.delete(x.name) : S.ticked.add(x.name)); S.menu = null; drawTable(); drawBar(); }
    else if (a === "clear") { S.ticked.clear(); S.menu = null; drawTable(); drawBar(); }
    else if (a === "makemgmt") { S.ticked.clear(); (S.hints.heads_on_step4 || []).forEach(n => person(n) && S.ticked.add(n)); S.menu = null; drawTable(); openMenu("group", true); }
    else if (a === "menu") openMenu(t.dataset.kind);
    else if (a === "cancelmenu") { S.menu = null; S.token++; drawBar(); }
    else if (a === "apply") applyMenu();
    else if (a === "slips") printSlips(slipsUrl(ticks()), ticks().length);
    else if (a === "slipsall") printSlips(slipsUrl(null), 0);
    else if (a === "namesread") { if (!(S.nc && S.nc.busy)) loadNames(true); }
    else if (a === "slipsstu") printSlips("/api/code-slips.pdf", 0);
    else if (a === "addopen") drawAdd(true);
    else if (a === "addno") drawAdd(false);
    else if (a === "addgo") addPerson();
    else if (a === "rename") { S.rename = { name: p.name, value: p.username }; S.pmsg = null; S.confirmReset = null; drawPanel(); const i = $("#uname2"); if (i) { i.focus(); i.select(); } }
    else if (a === "renameno") { S.rename = null; S.pmsg = null; drawPanel(); }
    else if (a === "renamego") rename(p);
    else if (a === "useofficer" && p.ro_was) savePerson({ name: p.name, ro: p.ro_was }, "Saved.");
    else if (a === "resetask") { S.confirmReset = p.name; S.rename = null; drawPanel(); }
    else if (a === "resetno") { S.confirmReset = null; drawPanel(); }
    else if (a === "reset") reset({ name: p.name });
    else if (a === "mkaccount") reset({ name: p.name, username: ($("#uname") || {}).value || "" });
    else if (a === "swoff") savePerson({ name: p.name, off: true }, `${p.name} is switched off and signed out.`);
    else if (a === "swon") savePerson({ name: p.name, off: false }, `${p.name} is switched on.`);
    else if (a === "rmask") { S.ask = p.name; S.pmsg = null; drawPanel(); const c = $('[data-act="rmno"]'); if (c) c.focus(); }
    else if (a === "rmno") { S.ask = null; drawPanel(); const r = $('[data-act="rmask"]'); if (r) r.focus(); }
    else if (a === "rmgo") removePerson(p);
    else if (a === "shared") turnShared(t.dataset.code, t.dataset.off === "1");
    else if (a === "staffask") { S.staffAsk = true; S.wslip = null; drawWays(); const c = $('[data-act="staffno"]'); if (c) c.focus(); }
    else if (a === "staffno") { S.staffAsk = false; drawWays(); const b = $('[data-act="staffask"]'); if (b) b.focus(); }
    else if (a === "whole") turnWhole(t.dataset.off !== "1");
    else if (a === "staffcodes") turnStaff(t.dataset.off === "1");
    else if (a === "mkslips") previewWays();
    else if (a === "snotesave") saveNote();
    else if (a === "wslipgo") printWays();
    else if (a === "wslipno") { S.wslip = null; drawWays(); const b = $('[data-act="mkslips"]'); if (b) b.focus(); }
  });

  document.addEventListener("keydown", e => {   /* Enter in the new username saves it; Esc closes the panel */
    const at = document.activeElement, inside = !at || at === document.body || !!(at.closest && at.closest("#panel,#tbl"));
    if (e.key === "Escape" && S.tab === "staff" && S.sel && (inside || narrow())) { e.preventDefault(); return void shut(); }
    const p = e.key === "Enter" && e.target.id === "uname2" && S.sel && person(S.sel);
    if (p) { e.preventDefault(); rename(p); }
  });

  document.addEventListener("change", e => {
    const t = e.target, d = t.dataset, p = S.sel && person(S.sel);
    if (t.id === "fr") { S.fr = t.value; drawTable(); }
    else if (t.id === "fd") { S.fd = t.value; drawTable(); }
    else if (t.id === "fg") { S.fg = t.value; drawTable(); }
    else if (t.id === "fc") { S.fc = t.value; drawTable(); }
    else if (d.tick != null) { t.checked ? S.ticked.add(d.tick) : S.ticked.delete(d.tick); S.menu = null; drawTable(); drawBar(); }
    else if (d.act === "tickhead") { shown().forEach(x => t.checked ? S.ticked.add(x.name) : S.ticked.delete(x.name)); S.menu = null; drawTable(); drawBar(); }
    else if (d.bx) { S.menu.extra = d.bx; S.menu.fail = null; keepFocus(() => drawMenu()); previewMenu(); }
    else if (d.until) {   /* no preview until the typed date is whole: Chrome sends "0002-12-31" at the first digit of the year */
      clearTimeout(S.wait); S.menu.fail = null;
      if (!AdminView.wholeDay(t.value)) { S.menu.until = ""; previewMenu(); }
      else { S.menu.until = t.value; S.menu.lines = null; S.menu.err = null; S.menu.hold = "Reading what it would do…"; drawMenu(false); S.wait = setTimeout(previewMenu, 350); }
    }
    else if (d.bro) { S.menu.ro = t.value; S.menu.fail = null; previewMenu(); }
    else if (d.bgroup) { S.menu.group = t.value; S.menu.fail = null; previewMenu(); }
    else if (!p) return;
    else if (d.prole) savePerson({ name: p.name, group: t.value });
    else if (d.dept != null) savePerson({ name: p.name, depts: [...document.querySelectorAll("[data-dept]")].filter(c => c.checked).map(c => c.dataset.dept) });
    else if (d.pc === "timetable" || d.pc === "relief" || d.pc === "admin" || d.pc === "options") savePerson({ name: p.name, extras: { [d.pc]: t.checked } });   /* unticking the committee takes Admin too: the answer shows it */
    else if (DATED[d.pc]) { if (t.checked) { S.dateOpen = { name: p.name, key: d.pc }; drawPanel(); } else { S.dateOpen = null; savePerson({ name: p.name, extras: { [d.pc]: null } }); } }
    else if (DATED[d.puntil]) { if (AdminView.wholeDay(t.value)) savePerson({ name: p.name, extras: { [d.puntil]: t.value } }, "Saved."); }   /* a half-typed date: leave the box alone */
    else if (d.pro) savePerson({ name: p.name, ro: t.value || null }, "Saved.");
    else if (d.pcat) savePerson({ name: p.name, category: t.value || null }, "Saved.");
    else if (d.pnote) savePerson({ name: p.name, note: t.value }, "Note saved.");
  });

  document.addEventListener("input", e => {
    if (e.target.id === "snote" && S.snote) { S.snote.text = e.target.value; const b = $('[data-act="snotesave"]'); if (b) b.disabled = S.snote.busy || S.snote.text === S.snote.saved; }
    else if (e.target.id === "uname2" && S.rename) S.rename.value = e.target.value;   /* kept through a redraw of the panel */
    else if (e.target.id === "q") { S.q = e.target.value; drawTable(); }
    else if (e.target.id === "sq") { S.sq = e.target.value; drawStudentRows(); }
  });

  document.addEventListener("focusout", e => {   /* a redraw held back while the until date was typed */
    if (e.target.dataset && e.target.dataset.puntil != null && S.panelLate) setTimeout(() => { if (S.panelLate && !typingDay()) drawPanel(); }, 0);
  });

  window.addEventListener("pagehide", () => { S.once = null; });

  (async function init() {
    drawTabs();
    try { await loadPeople(); } catch (e) { if (!S.out) note(e.message, true); }
    drawAll();
    try { await loadStudents(); } catch (e) { S.students = null; }
    drawTabs();
    if (!S.ways) {   /* whether staff codes are off: the Staff tab's code slip buttons go once they are */
      try { await loadWays(); } catch (e) { /* the Ways in tab reads it again */ }
      if (S.tab === "staff" && $("#tbl")) { drawTable(); drawBar(); }
    }
  })();
})();
