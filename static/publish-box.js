"use strict";
/* The Published timetable part of Relief settings' School calendar: what is published now and the terms it covers, for everyone who has the
   page; for the timetable committee also Publish the step 8 draft (its critical mistakes, warnings and renamed teachers, then a question) and
   Downloads and codes. Drawn by static/publishview.js into the place relief-settings.js gives it, and drawn again after each redraw of that page.
   Whether the person is the committee is the server's answer to GET /api/status; the server decides again on every request. */
var PublishBox = (function () {
  const V = PublishView, esc = V.esc, STEP = { venues: 1, classes: 2, teachers: 4 };
  const CHANGED = "The draft or a teacher's name has changed since you opened this. Look through it as it is now, then publish.";
  const HOLD = "Save your changes on this page first.", LOST = "Could not reach the server. Try again.";
  const WORKING = "Publishing: making the PDFs, the Excel workbook and the timetable pages (about a minute for a school with 600 students)…";
  /* o: what the page gave (mount); status: /api/status, for the committee only; panel: "publish", "details" or null; draft: undefined while it is
     read, null when there is none; pairs, picks: the renamed teachers and the person's choices; ask: the question shows; say: {text, bad}; gen: the
     reading under way, so an older answer is dropped */
  const B = { el: null, o: null, status: null, unsure: false, panel: null, draft: undefined, pairs: [], picks: {}, ask: false, busy: false, say: null, failed: "", gen: 0 };

  const link = (href, label) => `<a class="filebtn" href="${esc(href)}"${B.o.dirty ? ` target="_blank" rel="noopener"` : ""}>${esc(label)}</a>`;   /* away from this page: beside it while something typed is not saved */
  const button = (act, label, cls) => `<button type="button" class="${cls || ""}" data-pub="${act}"${B.busy ? " disabled" : ""}>${esc(label)}</button>`;

  function stepBtn(w) {
    const s = Draft.stepOf(w);
    return s ? link(`/#step=${STEP[s.step]}`, s.label) : link(`/#warn=${encodeURIComponent(w.key)}`, Draft.fixTarget(w) ? "Show on step 8" : "Find it on step 8");
  }

  function publishPanel() {
    if (B.failed) return `<p class="msg bad">${esc(B.failed)}</p>${button("again", "Try again", "small")}`;
    if (B.draft === undefined) return `<p class="muted">Loading the draft…</p>`;
    if (!B.draft) return `<p class="muted">Nothing to publish yet. Upload a timetable on step 8.</p><div class="row">${link("/#edit", "Go to step 8")}</div>`;
    if (B.draft.published) return V.publishedMsg(B.draft);
    const names = B.o.published ? V.covers(B.o.terms, B.o.today).names : [], q = V.sure(names);
    const after = B.busy ? `<p class="muted small" role="status">${esc(WORKING)}</p>`
      : B.ask ? `<div class="pubask" role="group" aria-label="${esc(q)}"><p>${esc(q)}</p><div class="row">${button("yes", "Publish", "primary")}${button("no", "Not now")}</div></div>` : "";
    return V.draftHTML(B.draft, { published: B.o.published, pairs: B.pairs, picks: B.picks, stepBtn, hold: B.o.dirty ? HOLD : "", after })
      + (B.say ? `<p class="msg ${B.say.bad ? "bad" : "ok"}" role="status">${esc(B.say.text)}</p>` : "");
  }

  function detailsPanel() {
    const p = B.status.published;
    return V.publishedHTML(p, { status: B.status, filesBehind: !!p && p.files_behind, typed: p ? p.typed : 0, choices: p ? p.choices : 0 });
  }

  function paint() {
    if (!B.el) return;
    const o = B.o, c = o.published ? V.covers(o.terms, o.today) : null;
    B.el.innerHTML = `<h3>Published timetable</h3>`
      + (o.published ? `<p>Published ${esc(o.published.at)}${o.published.source ? `, from ${esc(o.published.source)}` : ""}</p>` : `<p>Nothing published yet.</p>`)
      + (c ? `<p class="muted small">${esc(c.line)}</p>${c.warn ? `<p class="issue">${esc(c.warn)}</p>` : ""}` : "")
      + `<div class="row">${B.status ? button("publish", "Publish the step 8 draft", "primary") : ""}${o.published ? `<a class="filebtn" href="/timetable" target="_blank" rel="noopener">Open the timetable</a>` : ""}${B.status ? button("details", "Downloads and codes") : ""}</div>`
      + (B.unsure ? `<p class="muted small">Publishing could not be checked just now. Reload the page to try again.</p>` : "")
      + (B.panel && B.status ? `<div class="pubpanel">${B.panel === "publish" ? publishPanel() : detailsPanel()}</div>` : "");
  }

  async function get(url) {   /* {ok, status, data}, or null when nobody answers */
    try { const r = await fetch(url, { cache: "no-store" }); return { ok: r.ok, status: r.status, data: await r.json().catch(() => ({})) }; }
    catch (err) { return null; }
  }

  /* who the person is, and what is published with its files. 401 and 403 are the server's "not the committee": the page's own reading of the
     settings is what finds a person signed out */
  async function start() {
    const r = await get("/api/status"), denied = r && (r.status === 401 || r.status === 403);
    if (r && r.ok) B.status = r.data.role === "committee" ? r.data : null;
    B.unsure = !(r && r.ok) && !denied;
    if (denied) B.status = null;
    paint();
    return !!B.status;
  }

  function takePairs(list) {   /* the picks are forgotten when the set of pairs changes */
    const keys = x => JSON.stringify(x.map(Renames.key).sort()), now = (Array.isArray(list) ? list : []).filter(p => p && typeof p === "object");
    if (keys(now) !== keys(B.pairs)) B.picks = {};
    B.pairs = now;
  }

  async function read() {   /* the draft, the renamed teachers and what is published, as they are now; true when they could be read */
    const gen = ++B.gen;
    const [d, n, s] = await Promise.all([get("/api/draft"), get("/api/draft/renames"), get("/api/status")]);
    if (gen !== B.gen) return false;
    const bad = [d, n].find(r => !r || !r.ok);
    if (bad !== undefined) {
      if (bad && bad.status === 401) { location.href = "/login"; return false; }
      B.failed = bad ? bad.data.error || "The draft could not be read." : LOST; paint(); return false;
    }
    if (s && s.ok && s.data.role === "committee") B.status = s.data;
    B.failed = ""; B.draft = d.data && d.data.school !== undefined ? d.data : null; takePairs(n.data.renames);
    paint(); return true;
  }

  function setBusy(on) { B.busy = on; B.o.onBusy(on); paint(); }

  async function publish() {
    if (B.busy || B.o.dirty) return;
    const shown = () => JSON.stringify([B.draft, B.pairs]), was = shown();
    B.ask = false; B.say = null; setBusy(true);
    if (!await read()) { setBusy(false); return; }
    if (shown() !== was) { B.say = { bad: true, text: CHANGED }; setBusy(false); return; }   /* only what the person has seen is published */
    let r = null, j = {};
    try {
      r = await fetch("/api/draft/publish", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Renames.body(B.pairs, B.picks)) });
      j = await r.json().catch(() => ({}));
    } catch (err) { r = null; }
    if (r && r.status === 401) { location.href = "/login"; return; }
    if (r && r.ok) {
      B.draft = Object.assign({}, j, { published: true }); B.picks = {}; B.pairs = [];
      await Promise.all([start(), B.o.onPublished()]);
      setBusy(false); return;
    }
    B.say = { bad: true, text: r ? j.error || "Could not publish the timetable." : LOST };
    if (r) await read();   /* refused: something came meanwhile (a mistake, a lesson not placed, a new name, no draft): the list as it is now */
    if (r && r.status === 409 && Array.isArray(j.renames)) takePairs(j.renames);
    setBusy(false);
  }

  function onClick(e) {
    const b = e.target.closest("button"); if (!b || b.disabled || B.busy) return;
    if (b.id === "pbPublish") { B.ask = true; B.say = null; paint(); const y = B.el.querySelector('[data-pub="yes"]'); if (y) y.focus(); return; }
    const act = b.dataset.pub; if (!act) return;
    if (act === "yes") { publish(); return; }
    if (act === "no") { B.ask = false; paint(); const p = B.el.querySelector("#pbPublish"); if (p) p.focus(); return; }
    B.ask = false; B.say = null; B.failed = "";
    B.panel = act === "again" ? "publish" : B.panel === act ? null : act;
    if (B.panel === "publish") { B.draft = undefined; read(); }
    if (B.panel === "details") start();
    paint();
    const again = B.el.querySelector(`[data-pub="${act}"]`); if (again) again.focus();
  }

  function onChange(e) {
    const at = e.target.dataset && e.target.dataset.rn; if (!at) return;
    const [i, v] = at.split("|"), id = e.target.id;
    B.picks[Renames.key(B.pairs[Number(i)])] = v; B.say = null;
    paint();
    const el = B.el.querySelector("#" + id); if (el) el.focus();
  }

  /* o = {published, terms, today, dirty, onPublished(), onBusy(on)}: published and terms are the saved ones */
  function mount(el, o) {
    B.el = el; B.o = o; if (o.dirty) B.ask = false;
    el.addEventListener("click", onClick); el.addEventListener("change", onChange);
    paint();
  }

  function setDirty(on) {
    if (!B.o || B.o.dirty === on) return;
    B.o.dirty = on; if (on) B.ask = false;
    paint();
  }

  return { mount, setDirty, start };
})();
