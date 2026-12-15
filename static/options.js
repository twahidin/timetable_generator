"use strict";
/* The Timetable options page (/options): the published timetable and the timetables kept beside it, to open and compare. Every text on it (a name, a file's name, a person's name)
   was typed by people, so the page is built with textContent only, never innerHTML. Only the timetable committee may add, rename, download, delete or work on one (the server decides). */
(function () {
  const $ = s => document.querySelector(s);
  const V = OptionsView;
  const AGAIN = "Please sign in again.", UNREACHED = "The server could not be reached. Try again.", WRONG = "Something went wrong. Try again.";
  const DB_RE = /\.(sqlite3?|db)$/i, BOOK_RE = /\.(xlsx|sqlite3?|db)$/i;
  const S = { d: null, tt: null, su: null, typed: false, busy: false, gen: 0 };

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const k in attrs || {}) {
      if (k === "text") el.textContent = attrs[k];
      else if (k === "class") el.className = attrs[k];
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== false && attrs[k] != null) el.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    }
    for (const c of kids.flat()) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(String(c)));
    return el;
  }
  function note(text) { const m = $("#msg"); m.replaceChildren(); if (text) m.append(h("div", { class: "opmsg", text })); if (text) window.scrollTo(0, 0); }

  /* one request: its answer (null when the server could not be reached or answered no JSON); a 401 sends the page to the sign-in page */
  async function call(url, opt) {
    let r, j = null;
    try { r = await fetch(url, Object.assign({ credentials: "same-origin" }, opt || {})); } catch (e) { return { ok: false, j: { error: UNREACHED } }; }
    if (r.status === 401) { location.href = "/login"; return { ok: false, j: { error: AGAIN }, gone: true }; }
    try { j = await r.json(); } catch (e) { j = null; }
    return { ok: r.ok, r, j: j || (r.ok ? {} : { error: WRONG }) };
  }
  const post = (url, body) => call(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

  /* ---- the page's own question window: text, a name box when o.input is given, and a button that does the thing (o.go returns a sentence when the server refused it) */
  function ask(o) {
    return new Promise(resolve => {
      const back = document.activeElement;
      const ov = h("div", { class: "vsov opov" });
      const title = h("h2", { id: "opTitle", text: o.title });
      const input = o.input === undefined ? null : h("input", { type: "text", maxlength: "60", value: o.input, "aria-label": o.label || "Name" });
      const err = h("p", { class: "operr", role: "alert" });
      const body = h("p", { text: o.text || "", hidden: !o.text });
      const cancel = h("button", { type: "button", text: "Cancel" });
      const ok = h("button", { type: "button", class: o.danger ? "danger" : "primary", text: o.ok });
      const pop = h("div", { class: "vspop opdlg", role: "dialog", "aria-modal": "true", "aria-labelledby": "opTitle", tabindex: "-1" },
        h("div", { class: "vshead" }, title), body, input, err, h("div", { class: "row" }, cancel, ok));
      ov.append(pop);
      let working = false, finished = false;
      const close = () => { document.removeEventListener("keydown", key, true); ov.remove(); document.body.classList.remove("vslock"); if (back && back.focus && document.contains(back)) back.focus(); resolve(); };
      async function go() {
        if (working) return;
        working = true; ok.disabled = cancel.disabled = true; err.textContent = "";
        const bad = await o.go(input ? input.value : null);
        working = false; ok.disabled = cancel.disabled = false;
        if (bad && typeof bad === "object") done(bad);
        else if (bad) { err.textContent = bad; (input || ok).focus(); } else close();
      }
      /* the thing is done but there is something to say first (o.go returned { text, ok, next }): the window keeps only that sentence and one button, which does next */
      function done(d) {
        finished = true; err.textContent = ""; if (input) input.remove(); cancel.remove();
        body.textContent = d.text; body.hidden = false; ok.textContent = d.ok; ok.className = "primary";
        ok.removeEventListener("click", go); ok.addEventListener("click", d.next); ok.focus();
      }
      function key(e) {
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); if (!working && !finished) close(); return; }
        if (e.key === "Enter" && input && e.target === input) { e.preventDefault(); go(); return; }
        if (e.key === "Tab") {
          const f = [...pop.querySelectorAll("button:not([disabled]), input")]; if (!f.length) return;
          const i = f.indexOf(document.activeElement), last = f.length - 1;
          if (e.shiftKey && i <= 0) { e.preventDefault(); f[last].focus(); } else if (!e.shiftKey && (i === -1 || i === last)) { e.preventDefault(); f[0].focus(); }
        }
      }
      cancel.addEventListener("click", () => { if (!working) close(); });
      ok.addEventListener("click", go);
      ov.addEventListener("click", e => { if (e.target === ov && !working && !finished) close(); });
      document.addEventListener("keydown", key, true);
      document.body.append(ov); document.body.classList.add("vslock");
      if (input) { input.focus(); input.select(); } else ok.focus();
    });
  }

  /* ---- the list */
  async function load() {
    const my = ++S.gen, a = await call("/api/options");
    if (my !== S.gen || a.gone) return;
    if (!a.ok) { note(a.j.error || WRONG); if (!S.d) $("#list").replaceChildren(); return; }
    note(""); S.d = a.j; drawAdd(); drawList();
  }

  function row(e, list, d) {
    const l = V.line(e), href = V.compareHref(e, list, !!d.published);
    const ok = e.critical === 0;
    const main = h("div", { class: "opmain" }, h("b", { text: l.title }), h("span", { class: "optag " + (e.critical === null || e.critical === undefined ? "warn" : ok ? "ok" : "warn"), text: l.counts }),
      h("div", { class: "muted small opfrom", text: l.from }), l.note ? h("div", { class: "muted small", text: l.note }) : null,
      e.other_setup ? h("div", { class: "muted small", text: "Counts are against its own setup." }) : null);
    const btns = [h("a", { class: "filebtn", href: "/options/" + e.id, text: "Open" })];
    if (href) btns.push(h("a", { class: "filebtn", href, text: "Compare" }));
    if (d.can_manage) {
      btns.push(h("button", { type: "button", text: "Work on this one", onclick: ev => work(e, ev.currentTarget) }));
      btns.push(h("button", { type: "button", text: "Rename", onclick: ev => rename(e, ev.currentTarget) }));
      if (e.has_workbook) btns.push(dlLink(e, "timetable", "Download timetable"), dlLink(e, "setup", "Download setup workbook"));
      else btns.push(dlLink(e, "timetable", "Download"));
      btns.push(h("button", { type: "button", class: "danger", text: "Delete", onclick: ev => del(e, ev.currentTarget) }));
    }
    return h("div", { class: "card oprow" }, main, h("div", { class: "opbtns" }, btns));
  }

  function drawList() {
    const d = S.d, list = d.options, out = [];
    if (d.published) {
      const newest = list[0], href = newest ? V.compareHref(newest, list, true) : "";
      const at = d.published.published_at ? V.when(d.published.published_at) : "";
      out.push(h("div", { class: "card oprow" },
        h("div", { class: "opmain" }, h("b", { text: "Published timetable" }), h("span", { class: "optag pub", text: at ? "published " + at : "published" }),
          h("div", { class: "muted small", text: "Always in the list, so every option can be put beside it." })),
        h("div", { class: "opbtns" }, h("a", { class: "filebtn", href: "/timetable", text: "Open" }), href ? h("a", { class: "filebtn", href, text: "Compare" }) : null)));
    }
    for (const e of list) out.push(row(e, list, d));
    if (!list.length) out.push(h("p", { class: "muted", text: "No timetable options yet." }));
    $("#list").replaceChildren(...out);
    if (window.SchoolTime) SchoolTime.walk($("#list"));
  }

  /* ---- Download: the file, or the server's sentence in the message line (a link still works for a right-click) */
  function dlLink(e, which, text) {
    const url = "/api/options/" + e.id + "/download?file=" + which;
    return h("a", { class: "filebtn", href: url, download: "", text, onclick: ev => { ev.preventDefault(); download(url); } });
  }
  async function download(url) {
    let r;
    try { r = await fetch(url, { credentials: "same-origin" }); } catch (e) { note(UNREACHED); return; }
    if (r.status === 401) { location.href = "/login"; return; }
    if (!r.ok) { const j = await r.json().catch(() => ({})); note(j.error || WRONG); return; }
    const cd = r.headers.get("Content-Disposition") || "", star = cd.match(/filename\*=UTF-8''([^;]+)/i), plain = cd.match(/filename="?([^";]+)"?/);
    let name = "timetable"; try { name = star ? decodeURIComponent(star[1]) : plain ? plain[1] : name; } catch (e) { /* the plain name stays */ }
    const a = h("a", { href: URL.createObjectURL(await r.blob()), download: name });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  /* ---- what each button does: ask in the page's own window, then the server; the sentence of a refusal stays in the window */
  const ending = async (r, then) => { if (r.gone) return null; if (!r.ok) return r.j.error || WRONG; if (then) await then(r.j); return null; };
  /* on to step 8 ("#edit" opens it there); when some lessons did not come across the window says how many first, with one button */
  function work(e, from) {
    const step8 = () => { location.href = "/#edit"; };
    return ask({ title: "Work on this one", text: V.workQuestion(e), ok: "Work on this one", go: async () => {
      const r = await post("/api/options/" + e.id + "/work");
      if (r.gone) return null;
      if (!r.ok) return r.j.error || WRONG;
      const said = V.dropped(r.j.dropped);
      if (!said) { step8(); return null; }
      return { text: said, ok: "Go to step 8", next: step8 };   /* never a field called then: await would call it at once */
    } });
  }
  /* the list is drawn again before the window closes, so the button that opened it is gone: the focus goes to the same option's first button when it is still there, else the list's first button, else the heading */
  function refocus(id) {
    const row = [...document.querySelectorAll("#list .oprow")].find(r => r.querySelector('a[href="/options/' + id + '"]'));
    const t = (row && row.querySelector(".opbtns a, .opbtns button")) || $("#list .opbtns a, #list .opbtns button");
    if (t) { t.focus(); return; }
    const hd = $(".tb-title"); if (hd) { hd.setAttribute("tabindex", "-1"); hd.focus(); }
  }
  function rename(e, from) {
    let done = false;
    return ask({ title: "Rename", ok: "Rename", input: e.name, label: "New name", go: async name => ending(await post("/api/options/" + e.id + "/rename", { name }), async () => { await load(); done = true; }) }).then(() => { if (done) refocus(e.id); });
  }
  function del(e, from) {
    let done = false;
    return ask({ title: "Delete", text: "Delete “" + e.name + "”? This cannot be undone.", ok: "Delete", danger: true,
      go: async () => ending(await call("/api/options/" + e.id, { method: "DELETE" }), async () => { await load(); done = true; }) }).then(() => { if (done) refocus(e.id); });
  }

  /* ---- the add card: step 8's two numbered boxes (a click or a dropped file; box 2 is faded for a .sqlite, which holds its setup), a name and the buttons */
  function texts() {
    const a = S.su, b = S.tt, db = !!b && DB_RE.test(b.name), ready = !!b && (!!a || db);
    return { ready, dim: db && !a,
      hint: !b ? "Choose the timetable file first." : !ready ? "Add its setup workbook (box 2)." : "Ready." };
  }
  function nameLine(f, which) {
    return h("span", null, h("span", { class: "upok", text: "✓ " + f.name }), " ", h("button", { type: "button", class: "small ghost", title: "Take this file off", text: "Remove", onclick: () => { S[which] = null; if (which === "tt" && !S.typed) $("#opName").value = ""; paintAdd(); } }));
  }
  function paintAdd() {
    const a = $("#opSu"); if (!a) return;
    const t = texts(), db = !!S.tt && DB_RE.test(S.tt.name);
    $("#opTTName").replaceChildren(S.tt ? nameLine(S.tt, "tt") : h("span", { class: "muted", text: "No file chosen yet." }));
    $("#opSuName").replaceChildren(S.su ? nameLine(S.su, "su") : h("span", { class: "muted", text: S.tt && !db ? "Needed: a timetable workbook comes with its setup workbook." : "Not needed for a .sqlite: it holds its setup." }));
    $("#opHint").textContent = t.hint; $("#opAdd").disabled = !t.ready || S.busy;
    [["#opTT", S.tt], ["#opSu", S.su]].forEach(([id, f]) => { const box = $(id).closest(".upbox"); box.classList.toggle("has", !!f); box.querySelector(".upgo").replaceChildren(...(f ? ["Change file…"] : ["Choose file…", h("span", { class: "muted small", text: " or drop it here" })])); });
    $("#opSu").closest(".upbox").classList.toggle("dim", t.dim);
    const dr = $("#opDraft"); dr.disabled = !S.d.draft || S.busy; $("#opDraftHint").textContent = S.d.draft ? "" : "There is no draft on step 8.";
  }
  function choose(which, f) {
    if (!f) return;
    if (!(which === "su" ? /\.xlsx$/i.test(f.name) : BOOK_RE.test(f.name))) { note(which === "su" ? "The setup workbook is an .xlsx file." : "The timetable is an .xlsx workbook or a .sqlite database."); return; }
    note(""); S[which] = f;
    if (which === "tt" && !S.typed) $("#opName").value = V.defaultName(f.name);
    paintAdd();
  }
  function box(n, which, id, title, kinds, accept) {
    const input = h("input", { type: "file", id, accept, hidden: true, onchange: e => { choose(which, e.target.files[0]); e.target.value = ""; } });
    const lab = h("label", { class: "upbox" + (which === "su" ? " dim" : ""), "data-upbox": which }, h("span", { class: "upn", text: String(n) }),
      h("span", { class: "upt" }, h("b", { text: title }), h("span", { class: "muted small", text: kinds })), h("span", { class: "upgo" }, "Choose file…", h("span", { class: "muted small", text: " or drop it here" })), input);
    ["dragover", "dragleave", "drop"].forEach(ev => lab.addEventListener(ev, e => {
      e.preventDefault();
      if (ev === "dragover") { lab.classList.add("over"); return; }
      if (ev === "dragleave" && lab.contains(e.relatedTarget)) return;
      lab.classList.remove("over"); if (ev === "drop") choose(which, e.dataTransfer && e.dataTransfer.files[0]);
    }));
    return lab;
  }
  function drawAdd() {
    const slot = $("#add");
    if (!S.d.can_manage) { slot.replaceChildren(); return; }
    if (!$("#opSu")) {   // built once: the chosen files and the typed name stay while the list is drawn again
      slot.replaceChildren(h("div", { class: "card opadd" }, h("h2", { text: "Add a timetable" }),
        h("div", { class: "upboxes" },
          h("div", null, box(1, "tt", "opTT", "Timetable file", ".sqlite or .xlsx", ".xlsx,.sqlite,.sqlite3,.db"), h("div", { class: "upname", id: "opTTName" })),
          h("div", null, box(2, "su", "opSu", "Its setup workbook", ".xlsx · only with a timetable workbook", ".xlsx"), h("div", { class: "upname", id: "opSuName" }))),
        h("div", { class: "opname" }, h("label", { class: "f" }, "Name", h("input", { type: "text", id: "opName", maxlength: "60", placeholder: "Name, e.g. No lunch Mon–Wed", oninput: () => { S.typed = $("#opName").value !== ""; } })),
          h("button", { type: "button", class: "primary", id: "opAdd", text: "Add to the options", disabled: true, onclick: addFiles }), h("span", { class: "muted small", id: "opHint" })),
        h("div", { class: "opdraft" }, h("button", { type: "button", id: "opDraft", text: "Add the draft on step 8 as an option", onclick: addDraft }), h("span", { class: "muted small", id: "opDraftHint" }))));
    }
    paintAdd();
  }
  function busy(on) { S.busy = on; paintAdd(); }
  async function addFiles() {
    const t = texts(); if (!t.ready || S.busy) return;
    const fd = new FormData(); if (S.su) fd.append("setup", S.su); fd.append("timetable", S.tt); fd.append("name", $("#opName").value);
    busy(true); note("");
    const r = await call("/api/options", { method: "POST", body: fd });
    busy(false);
    if (r.gone) return;
    if (!r.ok) { note(r.j.error || WRONG); return; }
    S.tt = S.su = null; S.typed = false; $("#opName").value = ""; paintAdd(); await load();
  }
  function addDraft(ev) {
    if (S.busy || !S.d.draft) return;
    const today = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
    return ask({ title: "Add the draft on step 8 as an option", ok: "Add to the options", input: "Draft · " + today, label: "Name", go: async name => ending(await post("/api/options/draft", { name }), load) });
  }

  load();
})();
