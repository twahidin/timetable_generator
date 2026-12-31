"use strict";
/* Clear test requests, a card on Relief settings (relief/clearweb.py): every relief request, the newest first, with a tick each; what
   is ticked goes once CLEAR is typed, is kept 30 days with Put back, and nobody is messaged. The reason and the remarks are never
   sent here. Only what is on screen can be ticked: a filter that hides a request takes its tick off. Nothing here is part of the
   page's Save. Nothing is drawn for whoever may not clear (401); someone signed in with a shared code is told to use their own name. */
(function () {
  const box = document.querySelector("#clearReq"), API = "/api/relief/clear", MOST = 100;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const NET = "Could not reach the server. Check the connection and try again.", WRONG = "Something went wrong. Try again.";
  /* open: the list is shown; ticked: ids; ask: the question is up; more: rows past MOST are drawn too */
  const C = { data: null, open: false, ticked: new Set(), ask: false, word: "", busy: false, msg: null, name: "", from: "", to: "", only: false, more: false, held: false };
  const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MO = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const day = iso => { const [y, m, d] = String(iso).slice(0, 10).split("-").map(Number); return y ? `${WD[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]} ${d} ${MO[m - 1]}` : ""; };
  const dates = v => v.dates.length < 3 ? v.dates.map(day).join(", ") : `${day(v.dates[0])} to ${day(v.dates[v.dates.length - 1])} (${v.dates.length} days)`;
  const many = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;

  function shown() {
    const q = C.name.trim().toLowerCase();
    return C.data.rows.filter(v => (!q || v.teacher.toLowerCase().includes(q) || v.by.toLowerCase().includes(q)) && (!C.only || v.state === "Cancelled")
      && (!C.from || v.dates.some(d => d >= C.from)) && (!C.to || v.dates.some(d => d <= C.to)));
  }
  const drawn = () => C.more ? shown() : shown().slice(0, MOST);
  const chosen = () => C.data.rows.filter(v => C.ticked.has(v.id));
  const off = () => C.busy ? " disabled" : "";

  function row(v) {
    return `<tr><td class="b" data-label="Clear"><input type="checkbox" data-cl="tick" data-id="${esc(v.id)}"${C.ticked.has(v.id) ? " checked" : ""}${off()} aria-label="Clear the request of ${esc(v.teacher)}, ${esc(dates(v))}"></td>
      <td data-label="Away">${esc(v.teacher)}</td><td data-label="Dates">${esc(dates(v))}</td><td data-label="Lessons">${v.eas ? v.taught ? "none to cover" : "none (EAS absence)" : v.lessons}</td>
      <td data-label="Sent by">${esc(v.by)}, ${esc(day(v.at))}</td><td data-label="State">${esc(v.state)}</td></tr>`;
  }
  function question() {
    const L = chosen(), next = L.filter(v => v.state === "To come").length, told = [...new Set(L.flatMap(v => v.told))];
    return `<div class="ask" id="clAsk" role="group" aria-label="Clear the ticked requests"><span class="q">${many(L.length, "request")} will be cleared, with ${L.length === 1 ? "its" : "their"} relief and files. ${next ? `<b>${next} ${next === 1 ? "is" : "are"} still to come.</b> ` : ""}${told.length ? `<b>Told of their relief already: ${esc(told.join(", "))}.</b> They will not be told that it is off. ` : "Nobody is messaged. "}You can put ${L.length === 1 ? "it" : "them"} back for ${C.data.days} days.</span>
      <label>Type CLEAR <input id="clWord" autocomplete="off" autocapitalize="characters" value="${esc(C.word)}" size="8"></label>
      <button type="button" class="danger" data-cl="go"${C.busy || C.word.trim() !== "CLEAR" ? " disabled" : ""}>${C.busy ? "Clearing…" : "Clear"}</button><button type="button" data-cl="no"${off()}>Keep them</button></div>`;
  }
  function list() {
    return `<div class="line"><input type="search" id="clName" value="${esc(C.name)}" placeholder="Name" aria-label="Name"><label>From <input type="date" id="clFrom" value="${esc(C.from)}"></label><label>to <input type="date" id="clTo" value="${esc(C.to)}"></label>
        <label><input type="checkbox" id="clOnly"${C.only ? " checked" : ""}> Cancelled only</label></div><div id="clList">${found()}</div>`;
  }
  function found() {
    const all = shown(), L = drawn(), n = C.ticked.size;
    return `${L.length ? `<div class="tablewrap cal"><table><thead><tr><th></th><th>Away</th><th>Dates</th><th>Lessons</th><th>Sent by</th><th>State</th></tr></thead><tbody>${L.map(row).join("")}</tbody></table></div>` : `<p class="muted">No request matches.</p>`}
      ${all.length > L.length ? `<button type="button" class="small" data-cl="more">Show all ${all.length}</button>` : ""}
      ${C.ask ? question() : `<div class="line"><button type="button" data-cl="all"${C.busy || !L.length ? " disabled" : ""}>Tick all ${L.length} shown</button><button type="button" class="danger" data-cl="ask"${C.busy || !n ? " disabled" : ""}>Clear the ticked${n ? ` (${n})` : ""}</button></div>`}`;
  }
  function kept() {
    const L = C.data.held;
    return L.length ? `<details id="clHeld"${C.held ? " open" : ""}><summary>Cleared, kept for now (${L.length})</summary><ul>${L.map(v => `<li><span>${esc(v.teacher)}, ${esc(dates(v))}. Cleared by ${esc(v.by)}, ${esc(day(v.at))}; kept until ${esc(day(v.until))}.</span> <button type="button" class="small" data-cl="back" data-id="${esc(v.id)}"${off()} aria-label="Put back the request of ${esc(v.teacher)}, ${esc(dates(v))}">Put back</button></li>`).join("")}</ul></details>` : "";
  }

  function draw(focus) {
    const a = document.activeElement, had = focus || (a && a.id && box.contains(a) ? "#" + a.id : "");
    const d = document.querySelector("#clHeld"); if (d) C.held = d.open;
    box.hidden = !C.data && !C.msg;
    box.innerHTML = box.hidden ? "" : `<div class="card tg"><h2>Clear test requests</h2>
      ${C.data ? `<p class="small muted">Takes relief requests, and absences of EAS staff, that were only tests out of the app, for good after ${C.data.days} days. Requests from an exam or event are not here: change its schedule instead.</p>
      ${C.data.rows.length ? `<button type="button" data-cl="open" aria-expanded="${C.open}">${C.open ? "Hide the requests" : `Show the requests (${C.data.rows.length})`}</button>` : `<p>There are no requests.</p>`}
      ${C.open && C.data.rows.length ? list() : ""}` : ""}
      <p class="msg${C.msg && C.msg.bad ? " bad" : ""}" id="clMsg" role="status">${C.msg ? esc(C.msg.text) : ""}</p>${C.data ? kept() : ""}</div>`;
    const el = had && box.querySelector(had);
    if (el && !el.disabled) el.focus({ preventScroll: true });
  }
  function tidy() { const on = new Set(drawn().map(v => v.id)); C.ticked = new Set([...C.ticked].filter(i => on.has(i))); }

  async function call(url, body) {   /* -> the answer's data, or null with C.msg said */
    let r;
    try { r = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" }); } catch (e) { C.msg = { text: NET, bad: true }; return null; }
    let j = {}; try { j = await r.json(); } catch (e) { /* no answer to read */ }
    if (r.ok && Array.isArray(j.rows)) return j;
    C.msg = r.status === 401 && !body ? null : { text: j.error || WRONG, bad: true };
    return null;
  }
  async function step(url, body, said) {
    C.busy = true; C.msg = null; draw();
    const j = await call(url, body); C.busy = false;
    if (j) { C.data = j; C.ticked = new Set(); C.ask = false; C.word = ""; C.msg = { text: said(j) }; }
    draw(j ? '[data-cl="open"]' : "");
  }

  box.addEventListener("click", e => {
    const b = e.target.closest("[data-cl]"); if (!b || b.disabled) return;
    const act = b.dataset.cl;
    if (act === "tick") { if (b.checked) C.ticked.add(b.dataset.id); else C.ticked.delete(b.dataset.id); C.ask = false; C.msg = null; draw(`[data-cl="tick"][data-id="${b.dataset.id}"]`); }
    else if (act === "open") { C.open = !C.open; C.ask = false; C.ticked = new Set(); C.msg = null; draw('[data-cl="open"]'); }
    else if (act === "more") { C.more = true; draw('[data-cl="all"]'); }
    else if (act === "all") { drawn().forEach(v => C.ticked.add(v.id)); draw('[data-cl="ask"]'); }
    else if (act === "ask") { C.ask = true; C.word = ""; C.msg = null; draw("#clWord"); }
    else if (act === "no") { C.ask = false; draw('[data-cl="ask"]'); }
    else if (act === "go") step(API, { rows: chosen().map(v => ({ id: v.id, mark: v.mark })), word: C.word.trim() }, j => `${many(j.cleared, "request")} cleared.${j.left ? ` ${many(j.left, "request")} changed since you opened the list, so ${j.left === 1 ? "it was" : "they were"} left.` : ""}`);
    else if (act === "back") step(API + "/back", { id: b.dataset.id }, () => "Put back.");
  });
  box.addEventListener("input", e => {   /* only the list is drawn anew: a date half typed keeps its box */
    const el = e.target;
    if (el.id === "clWord") { C.word = el.value; const go = box.querySelector('[data-cl="go"]'); go.disabled = C.busy || C.word.trim() !== "CLEAR"; return; }
    const k = { clName: "name", clFrom: "from", clTo: "to", clOnly: "only" }[el.id]; if (!k) return;
    C[k] = k === "only" ? el.checked : el.value; C.ask = false; tidy();
    box.querySelector("#clList").innerHTML = found();
  });

  call(API).then(j => { C.data = j; draw(); });
})();
