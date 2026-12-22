/* Step 8's "Change some days": for some classes on some days, take lunch away (or put it back), shift lessons and put a note on the lesson.
   The dialog asks the server what the change does (POST /api/draft/days), shows it, and saves it as one change (one Undo takes it all back).
   body and resultHTML are pure, for the tests; open uses app.js's S, esc, postTry, bdSend, bdDraw and Grid. */
const DayChange = (function () {
  /* what the form says, as the server takes it, or {error: a sentence} */
  function body(f) {
    if (!f.classes.length) return { error: "Choose the classes." };
    if (!f.days.length) return { error: "Choose the days." };
    const out = { classes: f.classes.slice(), days: f.days.slice(), lunch: f.lunch, shift: f.shift, note: f.note.trim() };
    if (f.shift === "from") {
      const n = Number(f.by);
      if (!Number.isInteger(n) || n < 1) return { error: "Say by how many periods the lessons move." };
      out.p = Number(f.p); out.n = f.way === "later" ? n : -n;
    }
    if (!out.lunch && !out.shift && !out.note) return { error: "Choose what to change." };
    return out;
  }
  const list = (xs, esc, most) => `<ul>${xs.slice(0, most).map(x => `<li>${esc(x)}</li>`).join("")}${xs.length > most ? `<li>and ${xs.length - most} more</li>` : ""}</ul>`;
  function resultHTML(r, esc) {
    if (r.error) return `<p class="bdwhy">${esc(r.error)}</p>`;
    return `<h4>What this does</h4>${list(r.texts, esc, 60)}`
      + (r.left.length ? `<h4>Left as they are</h4>${list(r.left, esc, 30)}` : "")
      + (r.clashes.length ? `<h4 class="bdwhy">${r.clashes.length === 1 ? "1 mistake" : `${r.clashes.length} mistakes`} to settle before you can publish</h4>${list(r.clashes, esc, 30)}` : `<p class="dcok">No clashes.</p>`);
  }
  let F = null, sent = null, seq = 0;
  const fresh = () => ({ classes: [], days: [], lunch: "off", shift: "lunch", p: 0, by: 1, way: "earlier", note: "" });
  function html(d) {
    const weeks = Grid.weeks(d.days || []), at = p => ((d.times || [])[p] || [])[0] || "", opt = (v, l, cur) => `<option value="${esc(v)}"${String(v) === String(cur) ? " selected" : ""}>${esc(l)}</option>`;
    const box = (k, v, l) => `<label class="dcbox"><input type="checkbox" data-dc="${k}" value="${esc(v)}"${F[k].map(String).includes(String(v)) ? " checked" : ""}> ${esc(l)}</label>`;
    return `<h2 id="dcTitle">Change some days</h2>
      <fieldset><legend>Classes</legend>${(d.levels || []).filter(v => v.classes.length && v.level !== "Not in the setup").map(v => `<div class="dcrow"><button type="button" data-dcall="${esc(v.level)}">${esc(v.level)}</button>${v.classes.map(c => box("classes", c, c)).join("")}</div>`).join("")}</fieldset>
      <fieldset><legend>Days</legend>${weeks.map(w => `<div class="dcrow">${weeks.length > 1 && w.name ? `<b>${esc(w.name)}</b>` : ""}${w.days.map(x => box("days", x.i, x.label)).join("")}</div>`).join("")}</fieldset>
      <div class="dcform">
        <label>Lunch <select data-dc="lunch">${opt("off", "No lunch on these days", F.lunch)}${opt("", "Leave lunch as it is", F.lunch)}${opt("on", "Put lunch back", F.lunch)}</select></label>
        <label>Lessons <select data-dc="shift">${opt("lunch", "Move the lessons after lunch up into its place", F.shift)}${opt("from", "Shift the lessons from a period on", F.shift)}${opt("", "Do not move any", F.shift)}</select></label>
        ${F.shift === "from" ? `<label>From <select data-dc="p">${Array.from({ length: d.NP }, (_, p) => opt(p, `Period ${p} (${at(p)})`, F.p)).join("")}</select></label>
        <label>By <input type="number" min="1" max="${d.NP - 1}" data-dc="by" value="${esc(F.by)}"> periods</label><label>Which way <select data-dc="way">${opt("earlier", "Earlier", F.way)}${opt("later", "Later", F.way)}</select></label>` : ""}
        <label>Note on the lesson <input type="text" maxlength="40" data-dc="note" value="${esc(F.note)}" placeholder="e.g. Snack Break"></label>
      </div>
      <p class="muted small">The note goes on each class's first lesson that moves; when none move, on its first lesson from lunch on. To put a note on any other lesson, click it on the board.</p>
      <div id="dcOut" aria-live="polite"></div>
      <div class="row dcfoot"><button type="button" class="primary" data-dcgo="look">See what changes</button><button type="button" class="primary" data-dcgo="save" hidden>Save</button><button type="button" data-dcgo="close">Close</button></div>`;
  }
  function dialog() {
    let el = document.getElementById("dayChange");
    if (el) return el;
    el = document.createElement("dialog"); el.id = "dayChange"; el.setAttribute("aria-labelledby", "dcTitle"); document.body.appendChild(el);
    el.addEventListener("input", take); el.addEventListener("change", take); el.addEventListener("click", click);
    return el;
  }
  const data = () => S.board && S.board.data;
  function stale() { sent = null; seq++; const o = document.getElementById("dcOut"), s = document.querySelector('[data-dcgo="save"]'); if (o) o.innerHTML = ""; if (s) s.hidden = true; }   // the form moved on: the answer was for another change
  function take(e) {
    const el = e.target, k = el.dataset && el.dataset.dc; if (!k || !F) return;
    e.stopPropagation();   // the page's own listeners are for the setup
    if (k === "classes" || k === "days") F[k] = [...document.querySelectorAll(`#dayChange [data-dc="${k}"]:checked`)].map(x => k === "days" ? Number(x.value) : x.value);
    else F[k] = el.value;
    stale();
    if (k === "shift" && e.type === "change") { draw(); const s = document.querySelector('#dayChange [data-dc="shift"]'); if (s) s.focus(); }
  }
  function draw() { dialog().innerHTML = html(data()); }
  async function click(e) {
    const b = e.target.closest("button"); if (!b) return; e.stopPropagation();
    if (b.dataset.dcall !== undefined) {
      const cs = data().levels.find(v => v.level === b.dataset.dcall).classes, all = cs.every(c => F.classes.includes(c));
      F.classes = all ? F.classes.filter(c => !cs.includes(c)) : F.classes.concat(cs.filter(c => !F.classes.includes(c)));
      stale(); draw(); return;
    }
    if (b.dataset.dcgo === "close") { dialog().close(); return; }
    if (b.dataset.dcgo === "look") return look();
    if (b.dataset.dcgo === "save" && sent) {
      b.disabled = true; const n = sent.texts.length;
      const ok = await bdSend("/api/draft/days", Object.assign({}, sent.body, { save: true, anyway: sent.clashes.length > 0 }), null, false, { note: `Changed some days: ${n} ${n === 1 ? "change" : "changes"}.` });
      if (ok) dialog().close(); else stale();
      b.disabled = false;
    }
  }
  async function look() {
    const out = document.getElementById("dcOut"), save = document.querySelector('[data-dcgo="save"]'), q = body(F); stale();
    if (q.error) { out.innerHTML = resultHTML(q, esc); return; }
    const n = ++seq; out.innerHTML = `<p class="muted">Checking…</p>`;
    if (S.draft && S.draft.stamp) q.stamp = S.draft.stamp;
    let r; try { r = await postTry("/api/draft/days", q); } catch (e) { r = { error: "Could not reach the server: " + e.message }; }
    if (n !== seq) return;
    const j = r.j || { error: r.error || "Something went wrong." };
    out.innerHTML = resultHTML(j, esc);
    if (r.j) { sent = { body: q, texts: j.texts, clashes: j.clashes }; save.hidden = false; save.textContent = j.clashes.length ? "Save anyway" : "Save"; }
    out.scrollIntoView({ block: "nearest" });
  }
  function open() { if (!data()) return; F = fresh(); stale(); draw(); dialog().showModal(); }
  return { body, resultHTML, open };
})();
if (typeof module !== "undefined") module.exports = DayChange;
