"use strict";
/* The Exam planner (/plan, and /plan?exam=<id> for one exam). The start screen: what is missing, Start from a document and Answer
   a few questions (both with an AI on the server), Fill it in myself, and Carry on. An exam: its calendar (exam-board.js) on the left; on the right the card
   that is chosen, the chat (Plan with AI), Still to do, and the calendar's start times and wishes. The chat: its lines (one pure
   function draws each kind), Stop and the progress while the AI works (the page polls every second then, and not at all
   otherwise), the box with Paste a list and Add a file (or drop
   one on the chat). A talk is opened by its first message, never by looking. Every text of
   the server goes through esc; nothing of it is put in as HTML, and a link is a link only when it is one of the app's own
   ("/..."). The buttons that change something come only from the app's fields: undo, ask with its buttons, quick. */
(function () {
  const $ = (s, el = document) => el.querySelector(s);
  const OFF = "Plan with AI is not set up on this server.";
  const CODES = "Teachers go as codes. A name the app does not know is sent as typed.";
  const TOUCH = "The page lost touch with the app. Reload to carry on.";
  const DOCS = "PDF, Word or Excel. Not a photo or a scan.";
  const BAD_FILE = "Give a PDF, Word or Excel file, or paste the list.";       /* as plan/listread.py and docread.py say it */
  const BIG_PDF = "Give a PDF of at most 20 pages and 5 MB.";
  const ONE_FILE = "Give one file at a time.";
  const EMPTY_LIST = "Paste the list, or give a PDF, Word or Excel file.";
  const WAIT = "Wait for the answer, or press Stop.";
  const NEW_TALK = "Start a new talk? The exam stays as it is.";
  const LOST = "This talk was lost when the app restarted. Your exam is safe: press Carry on.";
  const LOST_HERE = "The talk was lost when the app restarted. Your exam is safe: type to start a new one.";
  const EMPTY = "Type what you want to say first.";
  const NO_SERVER = "Could not reach the server. Check the connection and try again.";
  const WRONG = "Something went wrong. Try again.";
  const MOST_BYTES = 5 * 1024 * 1024, COUNT_FROM = 1800;
  const KEEP = "plan.talk";       /* sessionStorage: {id, exam} of the talk this tab is in, and nothing else of a talk */
  const P = {
    start: null, exam: null, on: null, steps: null, quiet: false, shown: 0, answered: false, id: null, lines: [], view: null, last: 0, tok: 0, timer: null, fails: 0, needFull: false, sending: false,
    alert: "", alertTimer: null, file: "", touch: false, drawn: new WeakMap()
  };

  /* ---------------------------------------------------------------- pure helpers (tests/plan.test.js cuts them out) */
  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  /* a link of the app's own: one "/" and a path, never "//elsewhere" or "/\\elsewhere", and no space or control character
     anywhere (a browser drops a tab or a new line, so "/<tab>/host" would be "//host") */
  function isLocal(href) {
    return typeof href === "string" && /^\/(?![\/\\])[^\s\x00-\x1f\x7f]*$/.test(href);
  }

  /* a link when it is the app's own, opened in a new tab: every link the page draws leaves /plan, and the talk stays open in
     this tab. Anything else is its label as plain text; no link, nothing */
  function linkHtml(href, label) {
    if (!href) return "";
    return isLocal(href) ? `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(label)}</a>` : esc(label);
  }

  /* what the page opens on: the calendar of the exam the address names (talk: the talk this tab had on that exam, or null), the
     talk this tab was in when it had no exam yet, or the start screen. remembered: '{"id","exam"}' or anything else.
     -> {how: "exam", exam, talk} | {how: "reopen", id} | {how: "start"} */
  function bootChoice(search, remembered) {
    const exam = new URLSearchParams(search || "").get("exam");
    let kept = null;
    try { kept = JSON.parse(remembered); } catch (e) { /* not one of ours */ }
    const id = kept && typeof kept.id === "string" && kept.id ? kept.id : null;
    if (exam) return { how: "exam", exam, talk: id && kept.exam === exam ? id : null };
    if (id && !kept.exam) return { how: "reopen", id };
    return { how: "start" };
  }

  /* the table of a list line: the head it gives and its rows, or nothing */
  function readAsTable(table) {
    if (!table || !Array.isArray(table.head) || !Array.isArray(table.rows) || !table.rows.length) return "";
    const head = table.head.map(h => `<th scope="col">${esc(h)}</th>`).join("");
    const rows = table.rows.map(r => `<tr>${(Array.isArray(r) ? r : []).map(c => `<td>${esc(c)}</td>`).join("")}</tr>`).join("");
    return `<div class="tablewrap pl-table"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  /* the lines of a document that gave no paper: those that look like one in sight, each with why, and the rest in a fold */
  function notUsedHtml(left) {
    const all = (Array.isArray(left) ? left : []).filter(x => x), seen = all.filter(x => x.open), rest = all.filter(x => !x.open);
    const list = xs => `<ul class="left">${xs.map(x => `<li>${esc(x.text)}${x.why ? `<span class="muted"> ${esc(x.why)}</span>` : ""}</li>`).join("")}</ul>`;
    const what = `${seen.length ? "The other" : "Show the"} ${rest.length === 1 ? "line" : seen.length ? `${rest.length} lines` : "lines"}`;
    return (seen.length ? list(seen) : "") + (rest.length ? `<details><summary>${what}</summary>${list(rest)}</details>` : "");
  }

  /* why a file is not sent, or "": its kind by its name, and its size. The server looks at what is in it */
  function fileProblem(name, size) {
    const kind = /[^.]\.(pdf|docx|xlsx)$/i.exec(name || "");
    if (!kind || !size) return BAD_FILE;
    return size > MOST_BYTES ? (kind[1].toLowerCase() === "pdf" ? BIG_PDF : BAD_FILE) : "";
  }

  /* one line of the talk. isLast: the talk's last line (its quick answers show there only); working: the AI is answering
     (no quick answers, and Take it back and a question's buttons wait); examLink: the exam page (view.exam.link), for a done
     step's "See it" when the line has no place of its own (link) */
  function lineHtml(line, isLast, working, examLink) {
    const l = line || {}, kind = ["me", "ai", "did", "sys", "list", "ask", "unused"].includes(l.kind) ? l.kind : "sys", off = working ? " disabled" : "";
    let body = `<div class="tx">${kind === "did" ? "✓ " : ""}${esc(l.text)}</div>`;
    if (kind === "did" && (l.step || l.link)) {
      const to = l.link || examLink, see = isLocal(to) ? linkHtml(to, "See it") : "";
      const back = l.undo === true ? `<button type="button" class="small" data-act="undo" data-a="${esc(l.step)}"${off}>Take it back</button>`
        : l.undo === false ? `<span class="muted small">Taken back</span>` : "";
      if (see || back) body += `<div class="acts">${see}${see && back ? " · " : ""}${back}</div>`;
    }
    if (kind === "unused") body += notUsedHtml(l.left);
    if (kind === "list" || kind === "ask") {
      body += readAsTable(l.table);
      const b = Array.isArray(l.buttons) ? l.buttons : [];
      if (b.length && typeof l.ask === "string" && l.ask)
        body += `<div class="row acts">${b.map((x, i) => `<button type="button" data-act="ask" data-a="${esc(l.ask)}" data-b="${i === 0 ? "yes" : "no"}"${off}>${esc(x)}</button>`).join("")}</div>`;
    }
    const quick = kind === "ai" && isLast && !working && Array.isArray(l.quick) ? l.quick.slice(0, 4) : [];
    if (quick.length) body += `<div class="row qk">${quick.map(q => `<button type="button" data-act="pick" data-a="${esc(q)}">${esc(q)}</button>`).join("")}</div>`;
    return `<div class="ln ${kind}" data-n="${esc(l.n)}">${body}</div>`;
  }

  /* the lines of Still to do: a mark and words by state, the title, the text, and Open when the line has a link */
  function checklistHtml(items) {
    const WORDS = { done: "✓", check: "To check", todo: "Still to do", last: "As last time", form: "On the exam page" };
    const CHIP = { done: "ok", check: "amber", todo: "", last: "amber", form: "" };
    return `<ul class="pl-list">${(Array.isArray(items) ? items : []).map(it => {
      const x = it || {}, st = WORDS[x.state] ? x.state : "todo", open = linkHtml(x.link, "Open");
      const mark = st === "done" ? `✓<span class="sr"> Done</span>` : WORDS[st];
      return `<li><div class="ckhead"><b>${esc(x.title)}</b><span class="chip ${CHIP[st]}">${mark}</span></div>`
        + `<div class="muted small">${esc(x.text)}${open ? " " + open : ""}</div></li>`;
    }).join("")}</ul>`;
  }

  /* how long until the next poll: a second while the AI works, none when it is done; after a failed poll 3 s, five times, then none */
  function nextWait(working, fails) {
    if (fails > 5) return null;
    if (fails > 0) return 3000;
    return working ? 1000 : null;
  }

  function sizeText(bytes) {
    const b = Number(bytes) || 0;
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${Math.round(b / 1024)} KB`;
    return `${(b / (1024 * 1024)).toFixed(1)} MB`;
  }

  /* the folded list's summary: how many lines are not done */
  function summaryText(items) {
    const all = Array.isArray(items) ? items : [];
    return all.length ? `Still to do: ${all.filter(x => !x || x.state !== "done").length} of ${all.length}` : "Still to do";
  }

  /* the talk's lines in order by n: a later copy of a line replaces it; full: the reply holds the whole talk */
  function mergeLines(old, incoming, full) {
    const by = new Map();
    if (!full) (old || []).forEach(l => by.set(l.n, l));
    (Array.isArray(incoming) ? incoming : []).forEach(l => { if (l && Number.isInteger(l.n)) by.set(l.n, l); });
    return Array.from(by.values()).sort((a, b) => a.n - b.n);
  }

  function counterText(n) {
    return `${Number(n).toLocaleString("en-US")} of 2,000 characters`;
  }

  /* the chip's class from the server's label */
  function chipClass(label) {
    const l = String(label || "");
    if (l === "Ended") return "ended";
    if (l === "Withdrawn") return "withdrawn";
    if (l.startsWith("Waiting")) return "waiting";
    if (l.startsWith("Approved")) return "approved";
    return "";
  }

  /* the talk this tab is in, by its id and its exam's; a browser may refuse the storage, and the page then works without it */
  function remember(id) { try { sessionStorage.setItem(KEEP, JSON.stringify({ id, exam: P.exam })); } catch (e) { /* no storage */ } }
  function forget() { try { sessionStorage.removeItem(KEEP); } catch (e) { /* no storage */ } }
  function remembered() { try { return sessionStorage.getItem(KEEP); } catch (e) { return null; } }

  /* ---------------------------------------------------------------- the server */
  /* -> {ok, status, j}; status 0 when the server could not be reached; 401 goes to the sign-in page */
  async function api(method, url, body, form) {
    let r, j = {};
    try {
      const o = { method, cache: "no-store" };
      if (form) o.body = form;
      else if (body !== undefined) { o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(body); }
      r = await fetch(url, o);
      j = await r.json().catch(() => ({}));
    } catch (err) {
      return { ok: false, status: 0, j: { error: NO_SERVER } };
    }
    if (r.status === 401) location.href = "/login";
    return { ok: r.ok, status: r.status, j: j && typeof j === "object" ? j : {} };
  }
  function talkUrl(rest) { return `/api/plan/talks/${encodeURIComponent(P.id)}${rest || ""}`; }

  /* a reply that ends what the page shows: signed out, no AI on the server, or the talk lost. -> whether it was one */
  function ended(r) {
    if (r.status === 401) { stopPoll(); return true; }
    if (r.status === 404) { drawOff(); return true; }
    if (r.status === 410) { lost(r.j.error); return true; }
    return false;
  }

  function stopPoll() { P.tok++; clearTimeout(P.timer); P.timer = null; }

  /* no AI on the server any more: the calendar stays, without the chat */
  function drawOff() {
    stopPoll(); P.id = null; forget(); P.start = Object.assign({}, P.start, { enabled: false });
    if (!P.exam) { drawStart(OFF); return; }
    const c = $("#chat"); if (c) c.outerHTML = `<p class="pl-sys" role="alert">${esc(OFF)}</p>`;
    $("#todo").open = true;
  }

  function drawFail(text) {
    stopPoll(); P.id = null;
    $("#main").innerHTML = `<div class="card"><p class="msg bad">${esc(text || WRONG)}</p><p><a href="/exams">Back to Exams</a></p></div>`;
  }

  async function loadStart() {
    const r = await api("GET", "/api/plan/start");
    if (r.status === 401) return false;
    if (!r.ok) { drawFail(r.j.error); return false; }
    P.start = r.j;
    return true;
  }

  /* ---------------------------------------------------------------- the start screen */
  /* said: a sentence over it (a talk that was lost, an AI taken off) */
  function drawStart(said, alertText) {
    stopPoll(); P.id = null; P.exam = null; P.steps = null; P.lines = []; P.view = null; P.last = 0; P.alert = alertText || ""; P.file = ""; P.touch = false;
    document.title = "Exam planner";
    const st = P.start || {}, missing = Array.isArray(st.missing) ? st.missing : [], exams = Array.isArray(st.exams) ? st.exams : [];
    const stops = missing.some(m => m && m.stops);
    const lines = missing.map(m => { const a = linkHtml(m && m.link, "Open"); return `<p class="pl-sys">${esc(m && m.text)}${a ? " " + a : ""}</p>`; }).join("");
    const doc = !st.enabled ? "" : `<section class="card" id="drop"><h2>Start from a document</h2><p class="muted">Your rough timetable or list of papers. The AI reads it and fills in the calendar; you check what it was not sure of.</p>
      <div class="pl-drop"><p>Drop a file here</p><div class="row pl-starts"><button type="button" class="primary" data-act="file">Choose a file</button><button type="button" id="pastelist" data-act="pasteopen" aria-expanded="false" aria-controls="pastebox">Paste the text</button></div></div>
      <div id="pastebox" class="pl-paste" hidden><textarea id="pastetext" rows="8" aria-label="The text of the document" placeholder="Paste the text here"></textarea>
        <div class="row"><button type="button" class="primary" id="readlist" data-act="readlist">Read it</button><button type="button" id="pasteback" data-act="pasteback">Back</button></div></div>
      <p id="docalert" class="msg bad" role="alert"></p><p class="muted small">${esc(DOCS)} ${esc(CODES)}</p><input type="file" id="file" accept=".pdf,.docx,.xlsx" hidden></section>`;
    const ask = !st.enabled ? "" : `<section class="card"><h2>Answer a few questions</h2><p class="muted">Say what you would like to plan. The AI asks for the rest and fills it in; you change it on the calendar.</p>
      <div class="row pl-starts"><button type="button" data-act="plan" data-a="Plan an exam">Plan an exam</button><button type="button" data-act="plan" data-a="Plan a common test">Plan a common test</button></div>
      <div class="pl-type"><textarea id="box" rows="2" aria-label="What you would like to plan" placeholder="Or type here. For example: Sec 3 common test in the first week of March"></textarea><button type="button" class="primary" id="send" data-act="send">Send</button></div>
      <p id="count" class="muted small"></p><p id="alert" class="msg bad" role="alert">${esc(P.alert)}</p><p class="muted small">${esc(CODES)}</p></section>`;
    const carry = exams.length ? `<section class="card"><h2>Carry on</h2><ul class="pl-list">${exams.map(x => `<li><div class="ckhead"><a href="/plan?exam=${encodeURIComponent(x.id)}">${esc(x.name)}</a><span class="chip ${chipClass(x.status)}">${esc(x.status)}</span></div></li>`).join("")}</ul></section>` : "";
    $("#main").innerHTML = `${said ? `<p class="pl-sys" role="alert">${esc(said)}</p>` : ""}${lines}${stops ? "" : `<div class="pl-cards">${doc}${ask}${formHtml(st)}</div>${carry}`}`;
  }

  /* Fill it in myself: what an exam or a common test is; its papers and times come on its calendar */
  function formHtml(st) {
    const tick = (name, v, title) => `<label class="tick"${title ? ` title="${esc(title)}"` : ""}><input type="checkbox" name="${name}" value="${esc(v)}"> ${esc(v)}</label>`;
    return `<section class="card" id="nf"><h2>Fill it in myself</h2><p class="muted">Say what it is and when. Its papers and times come next, on the calendar.</p>
      <label class="fl">What is it <select id="nf-kind"><option value="exam">Exam</option><option value="test">Common test</option></select></label>
      <label class="fl">Name <input type="text" id="nf-name" maxlength="120" placeholder="e.g. Sec 3 End-of-Year Exam"></label>
      <div class="fl">Levels <span class="pl-ticks">${(st.levels || []).map(l => tick("nf-level", l)).join("")}</span></div>
      <details class="fl"><summary>Or pick classes</summary><span class="pl-ticks">${(st.classes || []).map(c => tick("nf-class", c.name, c.level)).join("")}</span></details>
      <div class="row"><label class="fl">First day <input type="date" id="nf-start"></label><label class="fl">Last day <input type="date" id="nf-end"></label></div>
      <p id="nf-msg" class="msg bad" role="alert"></p><button type="button" class="primary" id="nf-go" data-act="make">Open the calendar</button></section>`;
  }
  async function make() {
    const on = name => Array.from(document.querySelectorAll(`[name="${name}"]`)).filter(x => x.checked).map(x => x.getAttribute("value")), b = $("#nf-go"), v = id => $(id).value;
    b.disabled = true; $("#nf-msg").textContent = "";
    const r = await api("POST", "/api/plan/exams", { kind: v("#nf-kind") || "exam", name: v("#nf-name"), levels: on("nf-level"), classes: on("nf-class"), start: v("#nf-start"), end: v("#nf-end") });
    if (r.status === 401) return;
    if (!r.ok || !r.j.exam) { b.disabled = false; $("#nf-msg").textContent = r.j.error || WRONG; return; }
    location.href = `/plan?exam=${encodeURIComponent(r.j.exam)}`;
  }

  function startBusy(on) { document.querySelectorAll("#main button, #main textarea").forEach(el => { el.disabled = on; }); }

  /* a talk with no exam yet, from the start screen. first: what is said or given in it at once; where: where a refusal is said */
  async function openTalk(first, where) {
    startBusy(true);
    const r = await api("POST", "/api/plan/talks", {});
    if (r.status === 401 || r.status === 404 || r.status === 410) { ended(r); return; }
    if (!r.ok || !r.j.id) { startBusy(false); setAlert(r.j.error || WRONG, where); return; }
    drawTalk(); showTalk(r.j.id, r.j.view);
    await first();
  }
  function sayFirst(text) { return openTalk(() => { $("#box").value = text; paintCount(); return send(); }); }

  /* the first message about the exam on the page: its talk is opened. -> whether there is one now */
  async function begin() {
    if (!P.exam || P.sending) return false;
    P.sending = true; paintControls();
    const r = await api("POST", "/api/plan/talks", { exam: P.exam });
    P.sending = false;
    if (r.status === 401 || r.status === 404 || r.status === 410) { ended(r); return false; }
    if (!r.ok || !r.j.id) { paintControls(); setAlert(r.j.error || WRONG); focusBox(); return false; }
    showTalk(r.j.id, r.j.view); return true;
  }

  /* the talk of this id is drawn in the chat from a whole view of it, and remembered */
  function showTalk(id, view) {
    noTalk(); P.id = id; remember(id);
    apply(view, true);
  }
  function noTalk() { stopPoll(); P.id = null; P.on = null; P.lines = []; P.view = null; P.last = 0; P.fails = 0; P.needFull = false; P.quiet = false; P.steps = null; P.alert = ""; P.file = ""; P.touch = false; }

  /* the talk this tab was in (a reload, or back from another page): shown again; gone (410), the page goes on quietly without it */
  async function reopen(id) {
    const r = await api("GET", `/api/plan/talks/${encodeURIComponent(id)}?after=0`);
    if (r.status === 401) return;
    if (r.status === 404) { drawOff(); return; }
    if (r.status === 410) { forget(); if (!P.exam) { drawStart(); focusBox(); } return; }
    if (!r.ok) { if (P.exam) setAlert(r.j.error || WRONG); else drawStart("", r.j.error || WRONG); return; }
    if (P.id) return;                                         /* a message was sent meanwhile: its talk is the one now */
    if (!P.exam) drawTalk();
    showTalk(id, r.j);
    if (!P.exam && !(P.view && P.view.working)) focusBox();
    schedule();
  }

  /* ---------------------------------------------------------------- an exam: the calendar and what is beside it */
  function showExam(id) {
    P.exam = id;
    const ai = !!(P.start && P.start.enabled);
    $("#main").innerHTML = `<div class="pl-cols"><section class="pl-board" id="board" aria-label="The calendar"></section>
      <div class="pl-side"><div id="picked"></div>${ai ? chatHtml(!(window.innerWidth <= 760)) : ""}
      <div class="card" id="boardside"></div><details class="card" id="todo"${ai ? "" : " open"}><summary id="todo-sum">Still to do</summary><div id="todo-body"></div></details></div></div>`;
    if (ai) paintControls();
    ExamBoard.open($("#board"), id, { side: $("#boardside"), panel: $("#picked"), changed: byHand, viewed });
  }
  /* the calendar was read again (null: it could not be) */
  function viewed(v) {
    const c = $("#chat"); if (c) c.hidden = !P.id && !(v && v.can.change);          /* an exam that may not change is not talked about */
    $("#todo").hidden = $("#boardside").hidden = !v;
    if (!v) return;
    document.title = `${v.exam.name} · Exam planner`;
    const items = Array.isArray(v.todo) ? v.todo : [], html = checklistHtml(items), el = $("#todo-body");
    if (P.drawn.get(el) !== html) { P.drawn.set(el, html); el.innerHTML = html; }
    setText("#todo-sum", summaryText(items));
  }
  /* a change by hand: the talk is read once more, for its Take it back */
  function byHand() { if (P.id && !(P.view && P.view.working)) { P.needFull = P.quiet = true; schedule(); } }

  /* what a reply of the talk changes on the page: the exam it started comes up; when its start was taken back the chat goes on
     alone; each step made or taken back is read into the calendar */
  function follow(v) {
    const now = P.lines.filter(l => l.kind === "did").map(l => `${l.n} ${l.undo}`).join(), to = v.exam && v.exam.id ? v.exam.id : null;
    if (to && to !== P.exam) swap(() => showExam(to));
    else if (!to && P.exam && P.on === P.exam) swap(() => { ExamBoard.close(); P.exam = null; document.title = "Exam planner"; drawTalk(); });
    else if (P.exam && P.steps !== null && P.steps !== now && !P.quiet) ExamBoard.reload();
    P.steps = now; P.on = to;                                /* P.on: the exam this talk was on when it was last heard of */
  }
  /* the page is drawn for another exam, or for none: the talk goes on in it, with what was being typed */
  function swap(draw) {
    const typed = ["#box", "#pastetext"].map(id => [id, $(id) ? $(id).value : ""]), pasting = !!($("#pastebox") && !$("#pastebox").hidden);
    draw(); remember(P.id); P.shown = 0; paint();
    typed.forEach(([id, text]) => { if ($(id)) $(id).value = text; });
    if (pasting && $("#pastebox")) pasteBox(true, false);
    paintCount();
    if ($("#chat")) $("#chat").open = true;                   /* on a phone too: the talk that brought the exam goes on */
    try { history.replaceState(null, "", P.exam ? `/plan?exam=${encodeURIComponent(P.exam)}` : "/plan"); } catch (e) { /* the address stays */ }
  }

  /* ---------------------------------------------------------------- the talk */
  function drawTalk() { $("#main").innerHTML = `<div class="pl-one">${chatHtml(true)}</div>`; }
  function chatHtml(open) {
    return `<details class="card" id="chat"${open ? " open" : ""}><summary>Plan with AI</summary>
        <div id="log" class="pl-log" role="log" aria-live="polite" aria-label="The talk"></div>
        <p id="touch" class="pl-sys" role="alert" hidden>${esc(TOUCH)}</p>
        <div class="pl-work"><span id="progress" class="muted small" role="status"></span><button type="button" id="stop" data-act="stop" hidden>Stop</button></div>
        <div class="pl-type"><textarea id="box" rows="2" aria-label="Your message" placeholder="Ask for a change, or a question"></textarea><button type="button" class="primary" id="send" data-act="send">Send</button></div>
        <div class="row pl-more"><button type="button" id="pastelist" data-act="pasteopen" aria-expanded="false" aria-controls="pastebox">Paste a list</button><button type="button" id="addfile" data-act="file">Add a file</button><button type="button" id="newtalk" data-act="newtalk">New talk</button><span id="fileline" class="muted small"></span><span id="count" class="muted small"></span></div>
        <div id="pastebox" class="pl-paste" hidden><textarea id="pastetext" rows="10" aria-label="The list of papers" placeholder="Paste the list of papers here"></textarea>
          <div class="row"><button type="button" class="primary" id="readlist" data-act="readlist">Read the list</button><button type="button" id="pasteback" data-act="pasteback">Back</button></div></div>
        <p id="alert" class="msg bad" role="alert"></p>
        <p id="why" class="muted small"></p>
        <p class="muted small">${esc(CODES)}</p>
        <input type="file" id="file" accept=".pdf,.docx,.xlsx" hidden>
      </details>`;
  }

  /* what a reply of the talk says. full: its lines are the whole talk */
  function apply(v, full) {
    if (!v || typeof v !== "object") return;
    const was = !!(P.view && P.view.working);
    P.lines = mergeLines(P.lines, v.lines, full);
    P.last = full ? (Number.isInteger(v.last) ? v.last : 0) : Math.max(P.last, Number.isInteger(v.last) ? v.last : 0);
    P.view = v;
    if (full) P.needFull = false;
    else if (was && !v.working) P.needFull = true;     /* an answer ended: the whole talk is read once more (Take it back, a list's buttons) */
    paint(); follow(v);
  }

  function paint() { paintLog(); paintControls(); }

  /* only what changed is drawn again, so the log's reader does not say a line twice */
  function fromHtml(html) { const d = document.createElement("div"); d.innerHTML = html; return d.firstElementChild; }
  function paintLog() {
    const log = $("#log"); if (!log) return;
    const working = !!(P.view && P.view.working), have = new Map();
    Array.from(log.children).forEach(el => have.set(el.dataset.n, el));
    P.lines.forEach((l, i) => {
      const html = lineHtml(l, i === P.lines.length - 1, working, P.view && P.view.exam ? P.view.exam.link : null);
      let el = have.get(String(l.n));
      have.delete(String(l.n));
      if (!el) { el = fromHtml(html); P.drawn.set(el, html); }
      else if (P.drawn.get(el) !== html) {
        const nu = fromHtml(html);
        if (el.className !== nu.className) { el.replaceWith(nu); el = nu; }
        else {                                  /* the same line: only its parts that changed (Taken back, quick answers coming or going) */
          const parts = Array.from(nu.children);
          parts.forEach((c, k) => { const old = el.children[k]; if (!old) el.appendChild(c); else if (old.outerHTML !== c.outerHTML) old.replaceWith(c); });
          while (el.children.length > parts.length) el.lastElementChild.remove();
        }
        P.drawn.set(el, html);
      }
      if (log.children[i] !== el) log.insertBefore(el, log.children[i] || null);
    });
    have.forEach(el => el.remove());
    if (P.lines.length !== P.shown) {       /* the newest line is in sight; or the first question that waits: of those that just came, or, when one was answered, of all since anyone spoke */
      const from = P.answered ? 0 : P.shown; P.shown = P.lines.length; P.answered = false;
      const spoke = P.lines.reduce((at, l, i) => (l.kind === "me" || l.kind === "ai" ? i : at), -1), q = P.lines.findIndex((l, i) => i >= from && i > spoke && l.ask);
      log.scrollTop = q < 0 ? log.scrollHeight : log.children[q].offsetTop - log.children[0].offsetTop;
    }
  }

  function setText(sel, text) { const el = $(sel); if (el && el.textContent !== text) el.textContent = text; }
  /* the alert line is emptied, then filled a moment later, so the same refusal twice is said again. where: "#docalert", the
     start screen's card of a document; the other lines are emptied */
  function setAlert(text, where) {
    P.alert = text || ""; clearTimeout(P.alertTimer); P.alertTimer = null;
    for (const id of ["#alert", "#docalert"]) if ($(id)) $(id).textContent = "";
    if (P.alert) P.alertTimer = setTimeout(() => { const e = $(where || "#alert"); if (e) e.textContent = P.alert; }, 60);
  }
  function paintCount() { const b = $("#box"); if (b && $("#count")) setText("#count", b.value.length > COUNT_FROM ? counterText(b.value.length) : ""); }

  function paintControls() {
    if (!$("#log")) return;
    const v = P.view || {}, can = v.can || {}, working = !!v.working, busy = working || P.sending;
    const noSay = busy || can.say === false, noList = busy || can.list === false;
    $("#box").disabled = noSay; $("#send").disabled = noSay;
    $("#pastelist").disabled = noList; $("#addfile").disabled = noList; $("#readlist").disabled = noList;
    $("#stop").hidden = !working; $("#stop").disabled = P.sending;
    $("#newtalk").hidden = !P.id; $("#newtalk").disabled = P.sending;
    setText("#progress", working ? String(v.progress || "") : "");
    setText("#why", !working && can.why && can.why !== P.alert ? String(can.why) : "");
    setText("#fileline", P.file);
    $("#touch").hidden = !P.touch;
    paintCount();
  }

  function focusBox() { const b = $("#box"); if (b && !b.disabled) b.focus(); }

  /* ---------------------------------------------------------------- polling */
  function schedule() {
    clearTimeout(P.timer); P.timer = null;
    if (!P.id) return;
    const working = !!(P.view && P.view.working);
    const wait = P.needFull && !P.fails ? 0 : nextWait(working || P.needFull, P.fails);
    if (wait === null) { if (P.fails > 5) { P.touch = true; paintControls(); } return; }
    const tok = P.tok;
    P.timer = setTimeout(() => poll(tok), wait);
  }

  async function poll(tok) {
    if (tok !== P.tok || !P.id) return;
    const full = P.needFull;
    const r = await api("GET", talkUrl(`?after=${full ? 0 : P.last}`));
    if (tok !== P.tok) return;
    if (r.status === 401 || r.status === 404 || r.status === 410) { ended(r); return; }
    if (!r.ok) { P.fails++; schedule(); return; }    /* quietly, and again after 3 s */
    P.fails = 0;
    apply(r.j, full);
    if (full && !P.quiet && !(P.view && P.view.working)) focusBox();
    if (full) P.quiet = false;
    schedule();
  }

  /* one of the person's actions on the talk. full: the reply is the whole talk (after 0); fileText: "{name}, {size}" while a
     file is on its way (the line goes once the answer is back) */
  async function act(rest, body, full, form, fileText) {
    if (P.sending || (!P.id && !(await begin()))) return false;
    stopPoll(); P.sending = true; P.file = fileText || ""; paintControls();
    const r = await api("POST", talkUrl(rest), body, form);
    P.sending = false; P.file = "";
    if (r.status === 401 || r.status === 404 || r.status === 410) { ended(r); return false; }
    if (!r.ok) { paintControls(); setAlert(r.j.error || WRONG); focusBox(); schedule(); return false; }
    setAlert(""); P.fails = 0; P.touch = false;
    apply(r.j, full);
    if (!(P.view && P.view.working)) focusBox();
    schedule();
    return true;
  }

  async function send() {
    const box = $("#box"); if (!box || box.disabled) return;
    const text = box.value;
    if (!P.id) {
      if (!text.trim()) { setAlert(EMPTY); box.focus(); return; }
      if (!P.exam) { sayFirst(text); return; }
    }
    if (await act("/say", { text, after: P.last }, false)) { const b = $("#box"); if (b) { b.value = ""; paintCount(); } }
  }

  async function readList() {
    const t = $("#pastetext"), text = t && t.value; if (!t) return;
    if (!$("#log")) {                                          /* the start screen: in the talk it stands in the box too, should it be refused */
      if (!text.trim()) { setAlert(EMPTY_LIST, "#docalert"); t.focus(); return; }
      openTalk(() => { $("#pastetext").value = text; pasteBox(true, false); return readList(); }, "#docalert"); return;
    }
    if (await act("/list", { text, after: P.last }, false)) { t.value = ""; pasteBox(false, false); }
  }

  function pasteBox(open, focus) {
    const box = $("#pastebox"), b = $("#pastelist"); if (!box) return;
    box.hidden = !open; b.setAttribute("aria-expanded", String(open));
    if (focus) (open ? $("#pastetext") : b).focus();
  }

  /* files chosen or dropped, on the start screen or in the chat. What cannot be read is said here, and nothing is sent */
  function addFile(files) {
    const f = files && files[0], start = !$("#log"), where = start ? "#docalert" : "#alert"; if (!f) return;
    const text = `${f.name}, ${sizeText(f.size)}`, can = (P.view && P.view.can) || {}, no = files.length > 1 ? ONE_FILE : fileProblem(f.name, f.size);
    if (P.sending || (start && $("#readlist").disabled)) return;
    if (!start && ((P.view && P.view.working) || can.list === false)) { setAlert(can.why || WAIT); return; }
    if (no) { if (!start) { P.file = text; paintControls(); } setAlert(no, where); return; }
    if (start) { openTalk(() => addFile([f]), where); return; }
    const form = new FormData(); form.append("file", f, f.name);
    return act(`/list?after=${P.last}`, undefined, false, form, text);
  }

  async function newTalk() {
    if (P.sending || !window.confirm(NEW_TALK)) return;
    const id = P.id; stopPoll();
    P.sending = true; P.id = null; forget(); paintControls();    /* nothing more is sent to the talk being closed */
    if (id) { const r = await api("DELETE", `/api/plan/talks/${encodeURIComponent(id)}`); if (r.status === 401) return; if (r.status === 404) { P.sending = false; drawOff(); return; } }
    P.sending = false;
    if (P.exam) { noTalk(); paint(); setAlert(""); focusBox(); return; }
    if (await loadStart()) { drawStart(); focusBox(); }
  }

  /* 410: the talk is gone (the app restarted, or it was closed). On an exam its calendar stays and the next message starts another */
  async function lost(text) {
    forget();
    if (P.exam) { noTalk(); paint(); setAlert(LOST_HERE); return; }
    noTalk(); if (await loadStart()) drawStart(text || LOST);
  }

  /* ---------------------------------------------------------------- events */
  function onClick(e) {
    const b = e.target.closest("button[data-act]"); if (!b || b.disabled) return;
    const a = b.dataset.act, v = b.dataset.a;
    if (a === "send") send();
    else if (a === "plan") sayFirst(v);
    else if (a === "make") make();
    else if (a === "pick") act("/say", { pick: v, after: P.last }, false);
    else if (a === "undo") act("/undo", { step: v, after: 0 }, true);
    else if (a === "ask") { P.answered = true; act(`/ask/${encodeURIComponent(v)}`, { answer: b.dataset.b, after: 0 }, true); }
    else if (a === "stop") act("/stop?after=0", undefined, true);
    else if (a === "newtalk") newTalk();
    else if (a === "pasteopen") pasteBox($("#pastebox").hidden, true);
    else if (a === "pasteback") pasteBox(false, true);
    else if (a === "readlist") readList();
    else if (a === "file") $("#file").click();
  }

  function onKey(e) {
    if (e.target.id !== "box" || e.key !== "Enter" || e.shiftKey || e.isComposing) return;
    e.preventDefault(); send();     /* Enter sends; Shift+Enter makes a new line */
  }

  document.addEventListener("click", onClick);
  document.addEventListener("keydown", onKey);
  document.addEventListener("input", e => { if (e.target.id === "box") paintCount(); });
  document.addEventListener("change", e => { if (e.target.id === "file") { const fs = Array.from(e.target.files || []); e.target.value = ""; addFile(fs); } });

  /* a file dragged over the page: dropped on the card or the chat it is read; anywhere else nothing happens, and the browser
     does not open it in the page's place. Words dragged are the browser's */
  const files = e => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files"), zone = el => (el && el.closest ? el.closest("#drop, #chat") : null);
  function over(el) { for (const z of document.querySelectorAll("#drop, #chat")) z.classList.toggle("over", z === el); }
  document.addEventListener("dragover", e => { if (!files(e)) return; e.preventDefault(); const z = zone(e.target); e.dataTransfer.dropEffect = z ? "copy" : "none"; over(z); });
  document.addEventListener("dragleave", e => { if (files(e) && !zone(e.relatedTarget)) over(null); });
  document.addEventListener("drop", e => { if (!files(e)) return; e.preventDefault(); over(null); if (zone(e.target)) addFile(Array.from(e.dataTransfer.files || [])); });

  /* back on this page: what was changed on the exam's own page meanwhile is read */
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && P.exam) ExamBoard.reload(); });
  window.addEventListener("pageshow", e => { if (e.persisted && P.exam) ExamBoard.reload(); });

  (async function boot() {
    if (!(await loadStart())) return;
    const go = bootChoice(location.search, remembered());
    if (go.how === "exam") { showExam(go.exam); if (go.talk && P.start.enabled) reopen(go.talk); }
    else if (go.how === "reopen" && P.start.enabled) reopen(go.id);
    else drawStart();
  })();
})();
