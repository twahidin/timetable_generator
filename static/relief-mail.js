"use strict";
/* Emails, a card on Relief settings (relief/mailweb.py): the day's absences to the staff chosen here by name and the addresses typed in, and reporting officers and relief teachers who are
   not on Telegram; all off until switched on. It has a Save of its own, apart from the page's. Who gets none is asked of the hub when the card
   is opened by a press, since the hub may be slow. Nothing is drawn for whoever may not change it (401). */
(function () {
  const box = document.querySelector("#emails"), API = "/api/relief/email";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const NET = "Could not reach the server. Check the connection and try again.", WRONG = "Something went wrong. Try again.";
  const E = { data: null, f: null, dirty: false, busy: "", msg: null, who: null, text: "", pick: "", name: "", addr: "" };   /* busy: "save", "test", "who" or "today"; text: today's report, once copied; pick: the name in the list, not yet added; name, addr: what is typed, not yet added */
  const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MO = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const day = iso => { const [y, m, d] = String(iso).slice(0, 10).split("-").map(Number); return y ? `${WD[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]} ${d} ${MO[m - 1]}` : ""; };
  const people = n => `${n} ${n === 1 ? "person" : "people"}`;
  const off = () => E.busy ? " disabled" : "";

  function last() {   /* how the last one went */
    const r = E.data.result; if (!r) return "None sent yet.";
    const bad = (r.failed || []).length, said = [`${day(r.day)}, ${String(r.at).slice(11, 16)}: sent to ${people(r.sent)}.`];
    if (r.unsure) said.push(`${people(r.unsure)} may not have it: the hub could not tell.`);
    if ((r.none || []).length) said.push(`No address: ${r.none.join(", ")}.`);
    if (bad) said.push(`Not sent to ${r.failed.join(", ")}. ${r.why || "The hub could not send it."} ${r.over ? "It was tried for an hour." : "It is being tried again."}`);
    return `<span class="${bad ? "msg bad" : ""}">${esc(said.join(" "))}</span>`;
  }
  function who() {
    const w = E.who; if (!w) return "";
    const line = (what, L) => `<p class="small">${L.length ? `${what} the hub has no address for: ${esc(L.join(", "))}.` : `${what}: the hub has an address for everybody.`}</p>`;
    return line("Chosen for the daily email", w.readers) + line("Reporting officers not on Telegram", w.officers) + line("Teachers not on Telegram", w.teachers || []) +
      (w.readers.length + w.officers.length + (w.teachers || []).length ? `<p class="small muted">They get one once they link their Google account on the hub, and open this app from the hub once.</p>` : "");
  }

  function readers() {   /* who gets the daily email */
    const f = E.f, d = E.data, gone = (d.gone || []).filter(n => f.to.includes(n)), left = d.staff.filter(p => !f.to.includes(p.name));
    return `<div class="line"><b>Who gets it (${f.to.length})</b>${f.to.length ? "" : ` <span class="small muted">Nobody chosen yet.</span>`}</div>
      ${f.to.length ? `<div class="line" id="emTo">${f.to.map(n => `<span class="chip spchip">${esc(n)}<button type="button" class="spx" data-untake="${esc(n)}" title="Take off" aria-label="${esc(`Take ${n} off`)}"${off()}>✕</button></span>`).join(" ")}</div>` : ""}
      ${gone.length ? `<p class="notice">${esc(gone.join(", "))} can no longer get it: they have left or are switched off.</p>` : ""}
      <div class="line"><select id="emPick" aria-label="Add somebody to the daily email"${off()}><option value="">Choose a name</option>${left.map(p => `<option value="${esc(p.name)}"${p.name === E.pick ? " selected" : ""}>${esc(p.role ? `${p.name} · ${p.role}` : p.name)}</option>`).join("")}</select>
        <button type="button" id="emAdd"${E.busy || !E.pick ? " disabled" : ""}>Add</button></div>`;
  }
  const ends = () => (E.data.domains || []).map(d => "@" + d).join(" or ");
  function mails() {   /* addresses typed in, for those with no Google account on the hub */
    const L = E.f.mails;
    return `<div class="line"><b>Also send to these email addresses (${L.length})</b></div>
      <p class="small muted">For people who have not linked a Google account on the hub. They need no account. Only addresses ending in ${esc(ends())}.</p>
      ${L.length ? `<div id="emMails">${L.map(m => `<div class="line"><span class="chip spchip">${esc(`${m.name}, ${m.address}`)}<button type="button" class="spx" data-unmail="${esc(m.address)}" title="Take off" aria-label="${esc(`Take ${m.address} off`)}"${off()}>✕</button></span>
        <button type="button" data-testmail="${esc(m.address)}" aria-label="${esc(`Send a test to ${m.address}`)}"${off()}>Send a test</button></div>`).join("")}</div>` : ""}
      <div class="line"><input id="emName" placeholder="Name" aria-label="Name of whoever the address belongs to" maxlength="100" value="${esc(E.name)}"${off()}> <input id="emAddr" type="email" placeholder="Email address" aria-label="Email address" maxlength="100" autocomplete="off" value="${esc(E.addr)}"${off()}>
        <button type="button" id="emMAdd"${E.busy || !E.name.trim() || !E.addr.trim() ? " disabled" : ""}>Add</button></div>`;
  }
  function addMail() {   /* -> whether there is nothing wrong with what is typed; the server checks it again */
    const name = E.name.trim().replace(/\s+/g, " "), address = E.addr.trim().toLowerCase(); if (!name && !address) return true;
    const at = address.indexOf("@"), bad = !name ? "Type the name of whoever the address belongs to." : !/^[a-z0-9._%+-]+@[^@\s]+$/.test(address) || !(E.data.domains || []).includes(address.slice(at + 1)) ? `Only addresses ending in ${ends()} can be added.`
      : E.f.mails.some(m => m.address === address) ? `${address} is already on the list.` : "";
    if (bad) { E.msg = { text: bad, bad: true }; return false; }
    E.f.mails = [...E.f.mails, { name, address }].sort((a, b) => a.name < b.name ? -1 : 1); E.name = E.addr = ""; E.dirty = true; return true;
  }
  function add() { if (!E.pick) return; if (!E.f.to.includes(E.pick)) E.f.to = [...E.f.to, E.pick].sort(); E.pick = ""; E.dirty = true; }

  function draw(focus) {
    const a = document.activeElement, had = focus || (a && a.id && box.contains(a) ? "#" + a.id : ""), d = E.data, f = E.f;
    box.hidden = !d && !E.msg;
    box.innerHTML = box.hidden ? "" : `<div class="card tg"><h2>Emails</h2>
      ${d ? `${d.set_up ? "" : `<p class="msg bad">This app is not connected to the hub, so no email can be sent.</p>`}
      <div class="line"><label><input type="checkbox" id="emOn"${f.on ? " checked" : ""}${off()}> Email the day's absences to everybody listed below</label></div>
      <div class="line"><label>Every school day at <input type="time" id="emAt" min="06:00" max="11:55" value="${esc(f.at)}"${off()}></label></div>
      <p class="small muted">Who is away, for how long, the reason picked from the list, and how much of their relief is arranged. Nothing typed. Everybody listed below sees the reasons.</p>
      ${readers()}
      ${mails()}
      <div class="line"><label><input type="checkbox" id="emRo"${f.ros ? " checked" : ""}${off()}> Email reporting officers who are not on Telegram</label></div>
      <p class="small muted">What Telegram would tell them: who is away, when, and the reason picked from the list. Nothing typed.</p>
      <div class="line"><label><input type="checkbox" id="emRe"${f.reliefs ? " checked" : ""}${off()}> Email relief teachers who are not on Telegram, and absent teachers once their relief is acknowledged</label></div>
      <p class="small muted">Each relief sent out to them, to acknowledge in the app, and its reminders. For a relief today, still call whoever has not acknowledged. An absent teacher is told once who covers each lesson.</p>
      <div class="line"><button type="button" class="primary" id="emSave"${E.busy || !E.dirty ? " disabled" : ""}>${E.busy === "save" ? "Saving…" : "Save emails"}</button>
        <button type="button" id="emTest"${off()}>${E.busy === "test" ? "Sending…" : "Send me a test"}</button><button type="button" id="emWho"${off()}>${E.busy === "who" ? "Asking the hub…" : "Who has no address?"}</button></div>
      <div class="line"><button type="button" id="emToday"${off()}>${E.busy === "today" ? "Making it…" : "Copy today's report"}</button><span class="small muted">The same words as the daily email, to send yourself.</span></div>` : ""}
      <p class="msg${E.msg && E.msg.bad ? " bad" : ""}" id="emMsg" role="status">${E.msg ? esc(E.msg.text) : E.dirty ? "Changes not saved." : ""}</p>
      ${d && E.text ? `<textarea id="emText" rows="12" readonly aria-label="Today's report" style="width:100%"></textarea><div class="line"><button type="button" id="emHide">Hide the report</button></div>` : ""}
      ${d ? `${who()}<p class="small" id="emLast">Last daily email: ${last()}</p>${(d.ro_failed || []).length ? `<p class="small msg bad">Reporting officers who could not be emailed about an absence: ${esc(d.ro_failed.map(x => `${x.name} (${day(x.day)})`).join(", "))}. Please tell them yourself.</p>` : ""}${d.saved_by ? `<p class="small muted">Saved by ${esc(d.saved_by)}, ${esc(day(d.saved_at))}</p>` : ""}` : ""}</div>`;
    const ta = box.querySelector("#emText"); if (ta) ta.value = E.text;
    const el = had && box.querySelector(had); if (el && !el.disabled) el.focus({ preventScroll: true });
  }

  async function call(url, method, body) {   /* -> the answer's data, or null with E.msg said */
    let r;
    try { r = await fetch(url, method ? { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) } : { cache: "no-store" }); } catch (e) { E.msg = { text: NET, bad: true }; return null; }
    let j = {}; try { j = await r.json(); } catch (e) { /* no answer to read */ }
    if (r.ok) return j;
    E.msg = r.status === 401 && !E.data ? null : { text: j.error || WRONG, bad: true };
    return null;
  }
  function take(j) { E.data = j; E.f = { on: j.on, at: j.at, ros: j.ros, reliefs: !!j.reliefs, to: [...j.to], mails: [...(j.mails || [])] }; E.pick = E.name = E.addr = ""; E.dirty = false; }
  async function step(what, id, f) { E.busy = what; E.msg = null; draw(); const j = await f(); E.busy = ""; if (j) id(j); draw(`#em${what[0].toUpperCase()}${what.slice(1)}`); }

  async function today() {
    E.text = ""; await step("today", j => { E.text = j.text; }, () => call(API + "/today", "POST")); if (!E.text) return;
    let done = false;
    try { await navigator.clipboard.writeText(E.text); done = true; }
    catch (e) { try { box.querySelector("#emText").select(); done = document.execCommand("copy"); } catch (x) { done = false; } }   /* not allowed here: the old way, from the box */
    E.msg = done ? { text: "Copied. Check it, then paste it in your email or message." } : { text: "It could not be copied here. Select the text below and copy it.", bad: true }; draw("#emToday");
  }

  box.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b || b.disabled) return;
    if (b.id === "emAdd") { add(); E.msg = null; draw("#emPick"); }
    else if (b.dataset.untake) { E.f.to = E.f.to.filter(n => n !== b.dataset.untake); E.dirty = true; E.msg = null; draw("#emPick"); }
    else if (b.id === "emMAdd") { E.msg = null; draw(addMail() ? "#emName" : "#emAddr"); }
    else if (b.dataset.unmail) { E.f.mails = E.f.mails.filter(m => m.address !== b.dataset.unmail); E.dirty = true; E.msg = null; draw("#emName"); }
    else if (b.dataset.testmail) step("test", j => { E.msg = { text: j.said }; }, () => call(API + "/test", "POST", { address: b.dataset.testmail }));
    else if (b.id === "emSave" && !addMail()) draw("#emAddr");
    else if (b.id === "emSave") add(), step("save", j => { take(j); E.msg = { text: "Saved." }; }, () => call(API, "PUT", E.f));
    else if (b.id === "emTest") step("test", j => { E.msg = { text: j.said }; }, () => call(API + "/test", "POST"));
    else if (b.id === "emToday") today();
    else if (b.id === "emHide") { E.text = ""; E.msg = null; draw("#emToday"); }
    else if (b.id === "emWho") step("who", j => { E.who = j; }, () => call(API + "/who"));
  });
  box.addEventListener("change", e => {
    if (e.target.id === "emPick") { E.pick = e.target.value; draw("#emPick"); return; }
    if (e.target.id === "emName" || e.target.id === "emAddr") { E[e.target.id === "emName" ? "name" : "addr"] = e.target.value; box.querySelector("#emMAdd").disabled = !!E.busy || !E.name.trim() || !E.addr.trim(); return; }
    const el = e.target, k = { emOn: "on", emRo: "ros", emRe: "reliefs", emAt: "at" }[el.id]; if (!k) return;
    E.f[k] = k === "at" ? el.value : el.checked; E.dirty = true; E.msg = null; draw("#" + el.id);
  });
  box.addEventListener("input", e => {   /* the Add button follows what is typed, with the box left as it is */
    const k = { emName: "name", emAddr: "addr" }[e.target.id]; if (!k) return;
    E[k] = e.target.value; box.querySelector("#emMAdd").disabled = !!E.busy || !E.name.trim() || !E.addr.trim();
  });
  window.addEventListener("beforeunload", e => { if (E.dirty) { e.preventDefault(); e.returnValue = ""; } });

  call(API).then(j => { if (j) take(j); draw(); });
})();
