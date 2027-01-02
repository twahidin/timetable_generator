"use strict";
/* Plan with AI beside the special timetable planner (planner.js draws the days; talk-lines.js the lines): a panel the button opens. What is
   said or given goes to /api/specials/<id>/talks; before anything goes, what was dragged is saved, and while the AI works the days wait
   (SpecialPlanner.wait) and are read again whenever it changed them. A talk is opened by its first message. Every text of the server goes
   through TalkLines' esc. Kept in this tab: the talk's id and whether the panel is open, nothing of what was said. */
(function () {
  const L = TalkLines, D = window.SpecialPlanner, $ = s => document.querySelector(s), box = $("#aichat");
  const KEEP = "special.talk", COUNT_FROM = 1800;
  const WRONG = "Something went wrong. Try again.", NO_SERVER = "Could not reach the server. Check the connection and try again.";
  const NOT_SAVED = "Your last change is not saved yet. Try again in a moment.", SHEET = "Put your Excel sheet in, or cancel it, first.";
  const TOUCH = "The page lost touch with the app. Reload to carry on.", WAIT = "Wait for the answer, or press Stop.", ONE_FILE = "Give one file at a time.";
  const EMPTY = "Type what you want to say first.", EMPTY_LIST = "Paste the programme first.", NEW_TALK = "Start a new talk? The days stay as they are.";
  const SHOWN = "Your Excel sheet is shown on the days. Look at it there, then press Put these in.";
  const TAB = "Your Excel file has more than one table. Choose the tab on the page.";
  const HELLO = "Say what the day is, or give its programme. For example: Sec 1 in the hall from 8 to 10, then own classrooms, Dismissal at 1. The activities go on the days at once, and you can take each back.";
  const CODES = "Teachers go to the AI as codes, and students' names are taken out. A name the app does not know is sent as typed.";
  const T = { id: null, lines: [], view: null, last: 0, tok: 0, timer: null, fails: 0, full: false, sending: false, file: "", touch: false, alert: "", drawn: new WeakMap(), shown: 0, was: null };

  async function api(method, rest, body, form) {
    let r, j = {};
    try {
      const o = { method, cache: "no-store" };
      if (form) o.body = form; else if (body !== undefined) { o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(body); }
      r = await fetch(`/api/specials/${D.id}/talks${rest}`, o); j = await r.json().catch(() => ({}));
    } catch (e) { return { ok: false, status: 0, j: { error: NO_SERVER } }; }
    if (r.status === 401) location.href = "/login";
    return { ok: r.ok, status: r.status, j: j && typeof j === "object" ? j : {} };
  }
  const url = rest => `/${encodeURIComponent(T.id)}${rest}`;
  function keep() { try { sessionStorage.setItem(KEEP, JSON.stringify({ special: D.id, id: T.id, open: !box.hidden })); } catch (e) { /* no storage */ } }
  function kept() { try { const k = JSON.parse(sessionStorage.getItem(KEEP)); return k && k.special === D.id ? k : {}; } catch (e) { return {}; } }

  /* ---------------------------------------------------------------- drawing */
  function build() {
    box.innerHTML = `<div class="aihead"><b>Plan with AI</b><button type="button" class="small" id="ai-new" data-ai="new">New talk</button><button type="button" class="small" data-ai="close" aria-label="Close the chat">Close</button></div>
      <p id="ai-hello" class="muted">${L.esc(HELLO)}</p><div id="ai-log" class="pl-log" role="log" aria-live="polite" aria-label="The talk"></div>
      <p id="ai-touch" class="pl-sys" role="alert" hidden>${L.esc(TOUCH)}</p>
      <div class="pl-work"><span id="ai-progress" class="muted small" role="status"></span><button type="button" class="small" id="ai-stop" data-ai="stop" hidden>Stop</button></div>
      <div class="pl-type"><textarea id="ai-box" rows="2" aria-label="Your message" placeholder="Say what to put in or change"></textarea><button type="button" class="primary" id="ai-send" data-ai="send">Send</button></div>
      <div class="row pl-more"><button type="button" id="ai-file" data-ai="file">Add a file</button><button type="button" id="ai-paste" data-ai="paste" aria-expanded="false" aria-controls="ai-pastebox">Paste the programme</button><span id="ai-fileline" class="muted small"></span><span id="ai-count" class="muted small"></span></div>
      <div id="ai-pastebox" class="pl-paste" hidden><textarea id="ai-text" rows="6" aria-label="The programme" placeholder="Paste the programme here"></textarea><div class="row"><button type="button" class="primary" id="ai-read" data-ai="read">Read it</button><button type="button" data-ai="back">Back</button></div></div>
      <p id="ai-alert" class="msg bad" role="alert"></p><p id="ai-why" class="muted small"></p><p class="muted small">${L.esc(CODES)}</p><input type="file" id="ai-in" accept=".pdf,.docx,.xlsx" hidden>`;
  }
  const working = () => !!(T.view && T.view.working), waits = () => T.sending || working() || T.full;
  function text(sel, t) { const e = $(sel); if (e.textContent !== t) e.textContent = t; }
  function say(t) { T.alert = t || ""; text("#ai-alert", ""); if (t) setTimeout(() => { if (T.alert === t) text("#ai-alert", t); }, 60); }      // emptied first, so the same refusal twice is said again
  function paint() {
    if (!$("#ai-log")) return;
    const v = T.view || {}, can = v.can || {}, no = waits() || D.sheet, log = $("#ai-log");
    if (T.was !== waits()) { T.was = waits(); D.wait(T.was); }
    L.drawLines(log, T.lines, waits() || D.sheet, null, T.drawn);
    if (T.lines.length !== T.shown) { T.shown = T.lines.length; log.scrollTop = log.scrollHeight; }
    $("#ai-hello").hidden = T.lines.length > 0; $("#ai-touch").hidden = !T.touch;
    $("#ai-box").disabled = $("#ai-send").disabled = no || can.say === false;
    $("#ai-file").disabled = $("#ai-paste").disabled = $("#ai-read").disabled = no || can.list === false;
    $("#ai-stop").hidden = !working(); $("#ai-stop").disabled = T.sending; $("#ai-new").hidden = !T.id; $("#ai-new").disabled = T.sending;
    text("#ai-progress", working() ? String(v.progress || "") : ""); text("#ai-fileline", T.file);
    text("#ai-why", D.sheet ? SHEET : !working() && can.why && can.why !== T.alert ? String(can.why) : "");
    const n = $("#ai-box").value.length; text("#ai-count", n > COUNT_FROM ? `${n.toLocaleString("en-US")} of 2,000 characters` : "");
  }
  function focus() { const b = $("#ai-box"); if (b && !b.disabled && !box.hidden) b.focus(); }
  function show(on) { if (on && !$("#ai-log")) build(); box.hidden = !on; T.shown = -1;      /* opened: at the newest line */
    document.body.classList.toggle("ai-open", on); const b = $("#aib"); if (b) b.setAttribute("aria-expanded", String(on)); paint(); keep(); if (on) focus(); else if (b) b.focus(); }
  function pasteBox(on) { $("#ai-pastebox").hidden = !on; $("#ai-paste").setAttribute("aria-expanded", String(on)); (on ? $("#ai-text") : $("#ai-paste")).focus(); }

  /* ---------------------------------------------------------------- the talk */
  function halt() { T.tok++; clearTimeout(T.timer); T.timer = null; }
  function none() { halt(); Object.assign(T, { id: null, lines: [], view: null, last: 0, fails: 0, full: false, sending: false, file: "", touch: false, shown: 0 }); keep(); }
  /* a reply that ends the talk: signed out, lost (the days stay, and the next message starts another), or this special timetable may not be changed any more */
  async function over(r) {
    if (r.status === 401) { halt(); return true; }
    if (r.status !== 404 && r.status !== 410) return false;
    none(); paint(); say(r.j.error || WRONG); await D.reload(); paint(); return true;
  }
  /* a view of the server's. full: its lines are the whole talk */
  async function took(v, full) {
    const was = working();
    T.lines = L.mergeLines(T.lines, v.lines, full); T.last = full ? v.last || 0 : Math.max(T.last, v.last || 0); T.view = v;
    if (full) T.full = false; else if (was && !v.working) T.full = true;          // an answer ended: the whole talk once more, for its Take it back
    if (v.special && v.special.rev === D.rev) { paint(); return; }
    const hold = T.sending; T.sending = true; paint(); await D.reload(); T.sending = hold; paint();      // the days are still to wait while they are read
  }
  function next() {
    clearTimeout(T.timer); T.timer = null; if (!T.id) return;
    const wait = T.full && !T.fails ? 0 : L.nextWait(working() || T.full, T.fails);
    if (wait === null) { if (T.fails > 5) { T.touch = true; T.full = false; if (T.view) T.view.working = false; paint(); } return; }      // the days go free: a save over what the AI changed is refused and they are read again
    const tok = T.tok; T.timer = setTimeout(() => poll(tok), wait);
  }
  async function poll(tok) {
    if (tok !== T.tok || !T.id) return;
    const full = T.full, r = await api("GET", url(`?after=${full ? 0 : T.last}`));
    if (tok !== T.tok) return;
    if (await over(r)) return;
    if (!r.ok) { T.fails++; next(); return; }
    T.fails = 0; await took(r.j, full); if (tok !== T.tok) return;
    if (full && !working()) focus();
    next();
  }
  /* one of the person's actions: what was dragged is saved first, and when it cannot be, nothing goes. -> whether it went */
  async function act(rest, body, o = {}) {
    if (T.sending || D.sheet) return false;
    halt(); T.sending = true; T.file = o.file || ""; say(""); paint();
    const stop = text => { T.sending = false; T.file = ""; paint(); say(text); focus(); next(); return false; };
    if (!o.anyway && !await D.saved()) return stop(NOT_SAVED);
    if (!T.id) {
      const r = await api("POST", "", {});
      if (await over(r)) return false;
      if (!r.ok || !r.j.id) return stop(r.j.error || WRONG);
      T.id = r.j.id; T.view = r.j.view; keep();
    }
    const r = await api("POST", url(rest()), body ? body() : undefined, o.form);
    if (await over(r)) return false;
    if (!r.ok) return stop(r.j.error || WRONG);
    T.fails = 0; T.touch = false; T.file = ""; await took(r.j, !!o.full); T.sending = false; paint();
    if (!working()) focus();
    next(); return true;
  }
  const words = text => act(() => "/say", () => ({ text, after: T.last }));
  async function send() {
    const b = $("#ai-box"); if (b.disabled) return;
    if (!b.value.trim()) { say(EMPTY); return b.focus(); }
    if (await words(b.value)) { b.value = ""; paint(); }
  }
  async function read() {
    const t = $("#ai-text"); if (!t.value.trim()) { say(EMPTY_LIST); return t.focus(); }
    if (await act(() => "/document", () => ({ text: t.value, after: T.last }))) { t.value = ""; $("#ai-pastebox").hidden = true; $("#ai-paste").setAttribute("aria-expanded", "false"); }
  }
  async function give(files) {
    const f = files[0]; if (!f) return;
    if (waits() || D.sheet || $("#ai-file").disabled) return say(D.sheet ? SHEET : (T.view && T.view.can && T.view.can.why) || WAIT);
    const no = files.length > 1 ? ONE_FILE : L.fileProblem(f.name, f.size); if (no) return say(no);
    if (/\.xlsx$/i.test(f.name)) {                          // in the planner's own layout it is read without the AI, and shown before it goes in
      T.sending = true; paint(); const ok = await D.saved(), got = ok ? await D.excel(f) : null; T.sending = false; paint();
      if (!ok) return say(NOT_SAVED);
      if (got === null) return;
      if (got) { say(""); if (window.innerWidth <= 980) show(false); text("#ai-why", got === "tab" ? TAB : SHOWN); return; }
    }
    const form = new FormData(); form.append("file", f, f.name);
    return act(() => `/document?after=${T.last}`, null, { form, file: `${f.name}, ${L.sizeText(f.size)}` });
  }
  async function fresh() {
    if (T.sending || !window.confirm(NEW_TALK)) return;
    const id = T.id, was = working(); none(); T.sending = true; paint(); say("");
    if (id) await api("DELETE", `/${encodeURIComponent(id)}`);
    if (was) await D.reload();
    T.sending = false; paint(); focus();
  }

  /* ---------------------------------------------------------------- events */
  box.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b || b.disabled) return;
    const a = b.dataset.ai || b.dataset.act, v = b.dataset.a;
    if (a === "send") send(); else if (a === "close") show(false); else if (a === "new") fresh(); else if (a === "read") read();
    else if (a === "paste") pasteBox($("#ai-pastebox").hidden); else if (a === "back") pasteBox(false); else if (a === "file") $("#ai-in").click();
    else if (a === "stop") act(() => "/stop?after=0", null, { full: true, anyway: true });
    else if (a === "pick") act(() => "/say", () => ({ pick: v, after: T.last }));
    else if (a === "undo") act(() => "/undo", () => ({ step: v, after: 0 }), { full: true });
  });
  box.addEventListener("keydown", e => { if (e.target.id === "ai-box" && e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } });
  box.addEventListener("input", paint);
  box.addEventListener("change", e => { if (e.target.id === "ai-in") { const fs = Array.from(e.target.files || []); e.target.value = ""; give(fs); } });
  const files = e => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files"), on = el => !box.hidden && !!(el && el.closest && el.closest("#aichat"));
  document.addEventListener("dragover", e => { if (box.hidden || !files(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = on(e.target) ? "copy" : "none"; box.classList.toggle("over", on(e.target)); });
  document.addEventListener("dragleave", e => { if (files(e) && !on(e.relatedTarget)) box.classList.remove("over"); });
  document.addEventListener("drop", e => { if (box.hidden || !files(e)) return; e.preventDefault(); box.classList.remove("over"); if (on(e.target)) give(Array.from(e.dataTransfer.files || [])); });

  /* the planner drew the page: the button says whether the panel is open. The first time, the talk this tab was in comes back */
  let begun = false;
  D.drawn = async () => {
    const b = $("#aib"); if (!D.ai) { if (!box.hidden) show(false); return; }
    if (b) b.setAttribute("aria-expanded", String(!box.hidden));
    paint(); if (begun) return; begun = true;
    const k = kept(); if (!k.id) { if (k.open) show(true); return; }
    const r = await api("GET", `/${encodeURIComponent(k.id)}?after=0`); if (!r.ok || T.id || T.sending) return;
    T.id = k.id; if (k.open) show(true); else build();
    await took(r.j, true); next();
  };
  window.SpecialChat = { toggle: () => show(box.hidden) };
})();
