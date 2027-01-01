"use strict";
/* The exam planner's calendar on a page: window.ExamBoard = {open(el, examId, {side, panel, changed(), viewed(view)}), reload(), close()}. Its HTML and sums
   are in exam-board-core.js; its data and rules on the server (plan/board.py). One change is sent at a time: it is drawn at once,
   and put back with the server's sentence when it is refused. */
(function () {
  const C = ExamBoardCore, NO_SERVER = "Could not reach the server. Check the connection and try again.", WRONG = "That did not work. Try again.";
  const SEATS = "The app did not look at seats: you will know after Make.", SAVING = "The last change is still being saved.";
  let S = null;                                     // the open calendar, or null
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s)), copy = x => JSON.parse(JSON.stringify(x));

  async function ask(s, method, rest, body) {
    let r, j = {};
    try {
      const o = { method, cache: "no-store" };
      if (body !== undefined) { o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(body); }
      r = await fetch(`/api/plan/exams/${encodeURIComponent(s.id)}/${rest}`, o);
      try { j = await r.json(); } catch (e) { j = {}; }
    } catch (e) { return { ok: false, status: 0, j: { error: NO_SERVER } }; }
    if (r.status === 401) location.href = "/login";
    return { ok: r.ok, status: r.status, j: j && typeof j === "object" ? j : {} };
  }

  /* ---------------------------------------------------------------- open, read, close */
  function open(el, id, opts) {
    close();
    const o = opts || {};
    S = { el, id, side: o.side, panel: o.panel, changed: o.changed || (() => {}), viewed: o.viewed || (() => {}), again: false, came: null, view: null, picked: null, spots: null, busy: false, note: "", bad: false, form: null, drag: null, hush: 0, reads: 0, asks: 0, timer: null, fails: 0, html: new Map() };
    el.innerHTML = `<div class="eb"><div id="eb-bar"><p class="muted">Loading…</p></div><div id="eb-made"></div><div id="eb-tray"></div><div id="eb-grid"></div><p class="muted eb-key" id="eb-key" hidden>Solid: fixed, it stays there. Dashed: suggested, Draft the rest may move it.</p><div id="eb-checks"></div></div>`;
    if (S.side) S.side.innerHTML = `<div id="eb-side"></div><div id="eb-form"></div>`;
    return reload();
  }
  function close() {
    if (!S) return;
    clearTimeout(S.timer); drop(); [S.el, S.side, S.panel].forEach(x => { if (x) x.innerHTML = ""; }); S = null;
  }
  async function reload() {
    const s = S; if (!s) return;
    if (s.busy) { s.again = true; return; }                                             // read once the change on its way is done
    const n = ++s.reads, r = await ask(s, "GET", "board");
    if (s !== S || n !== s.reads) return;           // closed, or something newer was read or changed meanwhile
    if (!r.ok) { if (s.view) say(r.j.error || WRONG, true); else s.el.innerHTML = `<p class="eb-say bad" role="alert">${C.esc(r.j.error || WRONG)}</p><p><a href="/plan">Back to the exam planner</a></p>`; if (!s.view) s.viewed(null); return; }
    take(r.j);
  }
  /* a whole view of the server's */
  function take(view) {
    S.reads++; S.view = view;
    const m = view.made || {};
    if (Array.isArray(m.lines)) S.came = m;                                            // this is the answer of a Make: what came out is in it
    else if (S.came && S.came.stop) { if (S.came.fresh) S.came.fresh = false; else S.came = null; }      // what was missing may be there now
    else if (S.came && (S.came.state !== m.state || S.came.made_at !== m.made_at)) S.came = null;
    if (S.picked && !C.find(view, S.picked)) S.picked = null;
    if (view.draft.state === "working") { if (!S.timer) wait(1000); } else { clearTimeout(S.timer); S.timer = null; }
    paint(); places(); S.viewed(view);
  }

  const working = () => S.view.draft.state === "working";
  const still = () => S.busy || working() || !S.view.can.change;                       // to read, not to change
  function say(note, bad) { S.note = note; S.bad = !!bad; paint(); }

  function put(sel, html) { const e = $(sel); if (e && S.html.get(sel) !== html) { S.html.set(sel, html); e.innerHTML = html; } }
  function paint() {
    if (!S || !S.view || (S.drag && S.drag.on)) return;                                // nothing is drawn under a card that is being dragged
    const v = S.view, at = document.activeElement, key = at && at.getAttribute && at.getAttribute("data-k");
    put("#eb-bar", C.barHTML(v, { busy: S.busy, working: working(), note: S.note, bad: S.bad }));
    put("#eb-made", C.madeHTML(v, S.came, S.busy || working()));
    put("#eb-tray", C.waitingHTML(v, S.picked, S.busy || working())); put("#eb-grid", C.gridHTML(v, S.picked, S.spots, !v.can.change || working())); put("#eb-checks", C.checksHTML(v));
    $("#eb-key").hidden = !v.papers.some(C.timed);
    const typed = $("#eb-newstart") ? $("#eb-newstart").value : ""; put("#eb-side", C.sideHTML(v, S.busy || working())); if (typed && $("#eb-newstart")) $("#eb-newstart").value = typed;
    if (S.form && $("#eb-kind")) readForm();                                           // what is ticked stays ticked when the form is drawn again
    put("#eb-form", S.form ? C.formHTML(v, S.form, S.busy || working()) : "");
    if (S.panel) { const html = S.picked ? C.panelHTML(v, S.picked, S.busy || working()) : ""; if (S.html.get("panel") !== html) { S.html.set("panel", html); S.panel.innerHTML = html; } }
    if (key) { const again = $$("[data-k]").find(e => e.getAttribute("data-k") === key); if (again && again !== document.activeElement) again.focus(); }
  }

  /* ---------------------------------------------------------------- choosing a card */
  function pick(id, focus) {
    S.picked = id; S.spots = null; paint();
    if (focus) { const e = $("[data-spot]"); if (e) e.focus(); }
    return places();
  }
  async function places() {
    const s = S, id = s.picked; if (!id || !s.view.can.change || working()) return;
    const n = ++s.asks, r = await ask(s, "GET", `spots/${encodeURIComponent(id)}`);
    if (s !== S || n !== s.asks || s.picked !== id) return;
    if (r.ok) { s.spots = Array.isArray(r.j.spots) ? r.j.spots : []; paint(); tint(); }        // without them a place can still be chosen
  }

  /* ---------------------------------------------------------------- a change */
  /* draw: the view as it will be, drawn while the server is asked. -> whether it was done */
  async function change(action, body, draw) {
    const s = S; if (still()) { if (s.busy) say(SAVING); return false; }
    const was = s.view, picked = s.picked;
    s.busy = true; s.reads++; s.note = ""; s.bad = false; if (draw) { s.view = draw(copy(was)); s.picked = null; } paint();
    const r = await ask(s, "POST", action, body);
    if (s !== S) return r.ok;
    s.busy = false; s.again = false;
    if (!r.ok) {                                                                       // refused, or its answer was lost: what the exam is now is read, and the sentence stays
      s.view = was; s.picked = picked; say(r.j.error || WRONG, true); await reload();
      return false;
    }
    if (s.came && s.came.stop) s.came = null;                                          // something changed: what was missing may be there now
    s.note = r.j.said || ""; take(r.j); s.changed(); return true;
  }
  function move(id, date, start) {
    const p = C.find(S.view, id); if (!p) return false;
    date = date || null; start = start || null;
    if (p.date === date && p.start === start && !p.suggested) return pick(null);
    const others = S.view.papers.filter(q => q.id !== id && p.together && q.together === p.together), body = { id, date, start, was: [p.date, p.start] };
    if (others.length) body.others = Object.fromEntries(others.map(q => [q.id, [q.date, q.start]]));
    const spot = (S.picked === id && S.spots || []).find(x => x.date === date && x.start === start);
    return change("move", body, v => {
      v.papers.forEach(q => { if (q.id === id || (p.together && q.together === p.together)) Object.assign(q, { date, start, end: start ? ending(start, q.minutes) : null, suggested: false, rough: "", colour: "", why: "" }); });
      if (spot && spot.colour !== "green") Object.assign(C.find(v, id), { colour: spot.colour, why: spot.why });
      return v;
    });
  }
  function ending(start, minutes) { const [h, m] = start.split(":").map(Number), t = h * 60 + m + minutes, two = n => String(n).padStart(2, "0"); return `${two(Math.floor(t / 60) % 24)}:${two(t % 60)}`; }

  /* ---------------------------------------------------------------- drafting */
  async function draft(another) {
    const s = S; if (still()) return;
    s.busy = true; s.note = ""; s.bad = false; s.picked = null; paint();
    const r = await ask(s, "POST", "draft", { another });
    if (s !== S) return;
    s.busy = false;
    if (!r.ok) { say(r.j.error || WRONG, true); await reload(); return; }
    s.view.draft = { state: "working", text: "" }; s.fails = 0; paint(); wait(1000);
  }
  function wait(ms) { const s = S; clearTimeout(s.timer); s.timer = setTimeout(() => look(s), ms); }
  async function look(s) {
    if (s !== S) return;
    const r = await ask(s, "GET", "draft");
    if (s !== S || r.status === 401) return;
    if (!r.ok || r.j.state === "working") { s.fails = r.ok ? 0 : s.fails + 1; wait(r.ok ? 1000 : 3000); return; }
    clearTimeout(s.timer); s.timer = null;
    s.bad = r.j.state === "failed"; s.note = r.j.text ? r.j.text + (/^(Gave|Moved)/.test(r.j.text) ? ` ${SEATS}` : "") : ""; s.view.draft = r.j; paint();
    await reload(); if (s === S) s.changed();
  }

  /* ---------------------------------------------------------------- seats and duties: made by this press, for the exam as it is now */
  async function make() {
    const s = S; if (still()) return;
    s.busy = true; s.reads++; s.came = null; s.note = "Making the seats and duties…"; s.bad = false; paint();
    const r = await ask(s, "POST", "make", {}), no = r.ok || s !== S ? null : await ask(s, "GET", "made");      // refused: all that is missing, each with its place
    if (s !== S) return;
    s.busy = false; s.again = false; s.note = "";
    if (r.ok) { take(r.j); s.changed(); return; }
    const gone = no.ok && Array.isArray(no.j.missing) ? no.j.missing : [];
    if (gone.length) { s.came = { stop: true, missing: gone, fresh: true }; paint(); } else say(r.j.error || WRONG, true);
    await reload();
  }
  async function cameOut() {
    const s = S, n = s.reads, r = await ask(s, "GET", "made"); if (s !== S) return;
    const m = s.view.made || {}; if (n !== s.reads && r.ok && (m.state !== r.j.state || m.made_at !== r.j.made_at)) return;      // the exam changed meanwhile, and the calendar says so
    if (!r.ok || !Array.isArray(r.j.lines)) { say(r.j.error || WRONG, true); return; }
    s.came = r.j; s.view.made = { state: r.j.state, made_at: r.j.made_at }; paint();
  }

  /* ---------------------------------------------------------------- dragging: the pointer is held by the calendar, so a card drawn again does not lose it */
  function down(e) {
    const c = S && S.view && e.target.closest && e.target.closest("[data-p]");
    if (!c || e.button || still() || S.drag) return;
    if (e.pointerType === "touch" && S.picked !== c.dataset.p) return;                  // by finger a card is chosen first: the page still scrolls
    S.drag = { id: c.dataset.p, pointer: e.pointerId, x: e.clientX, y: e.clientY, on: false, ghost: null, over: null };
  }
  function moving(e) {
    const d = S && S.drag; if (!d || e.pointerId !== d.pointer) return;
    if (!d.on) {
      if (Math.abs(e.clientX - d.x) + Math.abs(e.clientY - d.y) < 8) return;
      const p = C.find(S.view, d.id); d.on = true;                                      // from here nothing is drawn again: the rows keep their places under the pointer
      if (S.picked !== d.id) { S.picked = d.id; S.spots = null; places(); }
      tint();
      if (S.el.setPointerCapture) { try { S.el.setPointerCapture(d.pointer); } catch (x) { /* the pointer has gone */ } }
      d.ghost = document.createElement("div"); d.ghost.className = "eb-ghost"; d.ghost.innerHTML = `<b>${C.esc(p.label)}</b>`; document.body.appendChild(d.ghost);
      document.body.classList.add("eb-dragging");
    }
    e.preventDefault(); d.ghost.style.left = `${e.clientX + 10}px`; d.ghost.style.top = `${e.clientY + 8}px`;
    const to = under(e), row = to && to.closest("tr"); if (d.over !== row) { if (d.over) d.over.classList.remove("over"); d.over = row; if (row) row.classList.add("over"); }
    const at = to && to.dataset.start ? (S.spots || []).find(x => x.date === to.dataset.date && x.start === to.dataset.start) : null, says = at ? `${C.WORD[at.colour] || ""}${at.why ? `: ${C.words(at.why)}` : ""}` : "";
    if (d.says !== says) { d.says = says; d.ghost.innerHTML = `<b>${C.esc(C.find(S.view, d.id).label)}</b>${says ? `<div class="${C.esc(at.colour)}">${C.esc(says)}</div>` : ""}`; }
    const h = window.innerHeight; if (e.clientY < 90) window.scrollBy(0, -14); else if (e.clientY > h - 50) window.scrollBy(0, 14);
  }
  /* while a card is dragged its places are coloured where they are, each with its word, and take no room */
  function tint() {
    if (!S.drag || !S.drag.on) return;
    const p = C.find(S.view, S.drag.id), cells = new Map($$("#eb-grid td[data-start]").filter(c => c.dataset.level === p.level).map(c => [`${c.dataset.date}|${c.dataset.start}`, c]));
    C.targets(S.view, p).forEach(t => {
      const c = cells.get(`${t.date}|${t.start}`), s = (S.spots || []).find(x => x.date === t.date && x.start === t.start); if (!c || (p.date === t.date && p.start === t.start)) return;
      c.classList.add("to"); if (s) { c.classList.add(s.colour); c.setAttribute("data-word", C.WORD[s.colour] || ""); }
    });
  }
  function under(e) { const x = document.elementFromPoint(e.clientX, e.clientY); return x ? x.closest("td[data-date], #eb-tray") : null; }
  function up(e) {
    const d = S && S.drag; if (!d || e.pointerId !== d.pointer) return;
    const to = d.on && under(e); drop(); if (!d.on) return;
    S.hush = Date.now() + 300;                                                          // the click that ends the drag chooses nothing
    if (!to) { paint(); return; }
    const p = C.find(S.view, d.id); if (!p) return;
    if (!to.dataset.date) { if (p.date || p.start) move(d.id, null, null); else paint(); return; }
    const { date, start } = to.dataset, day = S.view.days.find(x => x.date === date);
    if (!start) { paint(); return; }
    if (!C.targets(S.view, p).some(t => t.date === date && t.start === start)) { say(day.school && !day.outside ? `${p.level} does not sit on ${day.nice}.` : `${day.nice} is not a day of this exam.`, true); return; }
    move(d.id, date, start);
  }
  function drop() {
    const d = S && S.drag; if (!d) return;
    S.drag = null; if (d.ghost) d.ghost.remove(); if (d.over) d.over.classList.remove("over"); document.body.classList.remove("eb-dragging");
    $$("#eb-grid td.to").forEach(c => { ["to", "green", "amber", "red"].forEach(x => c.classList.remove(x)); c.removeAttribute("data-word"); });
  }

  /* ---------------------------------------------------------------- the wish form */
  function readForm() {
    const f = S.form, v = id => $(id) ? $(id).value : "", on = name => $$(`[name="${name}"]`).filter(x => x.checked).map(x => x.getAttribute("value"));
    f.kind = v("#eb-kind") || f.kind; if ($("#eb-who")) f.who = v("#eb-who"); if ($("#eb-other")) f.other = v("#eb-other"); if ($("#eb-must")) f.must = v("#eb-must") === "1";
    if ($("#eb-wdate")) f.date = v("#eb-wdate"); if ($("#eb-time")) f.time = v("#eb-time"); if ($("#eb-days")) f.days = Number(v("#eb-days"));
    if ($("[name=\"eb-wd\"]")) { f.weekdays = on("eb-wd").map(Number); f.dates = on("eb-dt"); } if ($("[name=\"eb-tg\"]")) f.ids = on("eb-tg");
    return f;
  }
  async function addWish() {
    const f = readForm(), first = S.view.days.find(d => d.school && !d.outside), b = C.wishBody(Object.assign({ must: false, dates: [], weekdays: [], ids: [], days: 1, time: "", date: first ? first.date : "" }, f), S.view);
    if (b.error) { f.error = b.error; paint(); return; }
    const s = S; if (await change(b.path, b.body)) { if (s === S) { s.form = null; paint(); } } else if (s === S && s.note !== SAVING) { f.error = s.note; s.note = ""; paint(); }
  }

  /* ---------------------------------------------------------------- events: one set for the page, asleep while no calendar is open */
  function click(e) {
    if (!S || !S.view || !e.target.closest) return;
    const spot = e.target.closest("[data-spot]"), card = e.target.closest("[data-p]"), b = e.target.closest("[data-eb]");
    if (S.hush && Date.now() < S.hush && (spot || card)) return;
    if (spot) { const [date, start] = spot.dataset.spot.split("|"); if (S.picked) move(S.picked, date, start); return; }
    if (card) { pick(S.picked === card.dataset.p ? null : card.dataset.p, e.detail === 0); return; }
    if (!b || b.disabled) return;
    const a = b.dataset.a, v = S.view, id = S.picked;
    ({
      undo: () => change("undo", {}), draft: () => draft(false), make, cameout: cameOut, camehide: () => { S.came = null; paint(); }, another: () => draft(true), stop: () => ask(S, "POST", "draft/stop", {}), letgo: () => pick(null),
      agree: () => { const p = C.find(v, id); return change("agree", { ids: [id], was: [[p.date, p.start]] }); }, takeout: () => move(id, null, null), putthere: () => { if ($("#eb-start").value && !$("#eb-date").value) say("Choose a date too.", true); else move(id, $("#eb-date").value, $("#eb-start").value); },
      apart: () => change("together", { name: a }), wishout: () => change("wishes", { remove: [a] }), wishopen: () => { S.form = { kind: "notdays", must: false, days: 1 }; paint(); if ($("#eb-kind")) $("#eb-kind").focus(); }, wishclose: () => { S.form = null; paint(); }, wishadd: addWish,
      startadd: () => { const t = $("#eb-newstart").value; if (!t) return say("Give a time first.", true); $("#eb-newstart").value = ""; return change("starts", { starts: [...new Set(v.starts.concat(t))].sort(), was: v.starts }); }, startout: () => change("starts", { starts: v.starts.filter(x => x !== a), was: v.starts }), fill: () => change("fill", {}),
    }[b.dataset.eb] || (() => {}))();
  }
  function key(e) {
    if (!S || !S.view) return;
    if (e.key === "Escape") { if (S.drag && S.drag.on) { drop(); S.hush = Date.now() + 300; paint(); } else if (S.picked) pick(null); return; }
    const tag = String(e.target.tagName || e.target.tag || "").toLowerCase();
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && String(e.key).toLowerCase() === "z" && !["input", "textarea", "select"].includes(tag) && S.view.undo && !still()) { e.preventDefault(); change("undo", {}); }
  }
  document.addEventListener("click", click); document.addEventListener("keydown", key);
  document.addEventListener("pointerdown", down); document.addEventListener("pointermove", moving); document.addEventListener("pointerup", up);
  document.addEventListener("pointercancel", e => { if (S && S.drag && e.pointerId === S.drag.pointer) { drop(); paint(); } });
  document.addEventListener("change", e => { if (S && S.form && e.target.id === "eb-kind") { readForm(); S.form.error = ""; paint(); const k = $("#eb-kind"); if (k) k.focus(); } });
  globalThis.ExamBoard = { open, reload, close };
})();
