"use strict";
/* The compare page (/options/compare): two timetables side by side for one class, teacher or room, each drawn on its own days and both on one clock scale.
   Every text on it (a timetable's name, a class, a teacher, a room, a subject) was typed by people, so the page is built with textContent only, never innerHTML.
   It only reads: it changes nothing. The address always says what is shown, so it can be copied or reloaded. */
(function () {
  const $ = s => document.querySelector(s);
  const V = OptionsView;
  const AGAIN = "Please sign in again.", UNREACHED = "The server could not be reached. Try again.", WRONG = "Something went wrong. Try again.";
  const GONE = "That timetable is no longer among the options.", NOT_IN = "Not in this timetable";
  const VIEWS = [["class", "Class"], ["teacher", "Teacher"], ["room", "Room"]];
  const q = new URLSearchParams(location.search);
  const S = { a: q.get("a") || "", b: q.get("b") || "", view: q.get("view") || "class", name: q.get("name") || "", d: null, gen: 0, built: false };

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
  function note(text) { const m = $("#msg"); m.replaceChildren(); if (text) m.append(h("div", { class: "opmsg", text })); }

  /* ---- one request: the answer, or a sentence; a 401 sends the page to the sign-in page */
  async function load() {
    const my = ++S.gen, p = new URLSearchParams();
    if (S.a) p.set("a", S.a);
    if (S.b) p.set("b", S.b);
    p.set("view", S.view); if (S.name) p.set("name", S.name);
    let r, j = null;
    try { r = await fetch("/api/options/week?" + p, { credentials: "same-origin" }); } catch (e) { if (my === S.gen) fail(UNREACHED); return; }
    if (r.status === 401) { location.href = "/login"; return; }
    try { j = await r.json(); } catch (e) { j = null; }
    if (my !== S.gen) return;   // a newer choice was made meanwhile: its answer is the one to draw
    if (!r.ok || !j) { fail((j && j.error) || WRONG); return; }
    S.d = j; S.a = j.a.src; S.b = j.b.src; S.view = j.view; S.name = j.name;
    note(j.gone ? GONE : "");
    draw();
    history.replaceState(null, "", V.address(S));
  }
  /* a refusal or a lost connection: the sentence only; what is built and drawn stays, so there is something to try again with. With nothing drawn yet, the page is the sentence and its link */
  function fail(text) { note(text); if (!S.built) $("#sides").replaceChildren(); }

  /* ---- the choices: built once, so the keyboard focus stays where it is while the answer is drawn again */
  function select(id, label, onchange) { return h("select", { id, "aria-label": label, onchange: e => onchange(e.target.value) }); }
  function fill(sel, items, value) {
    sel.replaceChildren(...items.map(([v, t]) => h("option", { value: v, text: t })));
    sel.value = value;
  }
  function build() {
    const sw = h("div", { class: "opsw", role: "group", "aria-label": "Show" }, VIEWS.map(([v, t]) => h("button", { type: "button", "data-view": v, text: t, onclick: () => { if (S.view !== v) { S.view = v; load(); } } })));
    $("#pick").replaceChildren(h("div", { class: "card oppick" }, h("span", { text: "Show" }), sw,
      h("label", { class: "opnamepick" }, h("span", { id: "opNameLabel" }), select("opName", "Name", v => { S.name = v; load(); }))));
    $("#sides").replaceChildren(side("a"), side("b"));
    S.built = true;
  }
  function side(k) {
    return h("div", { class: "opside", id: "side-" + k }, select("opSrc-" + k, k === "a" ? "First timetable" : "Second timetable", v => { S[k] = v; load(); }), h("div", { class: "opweek", id: "week-" + k }), h("div", { class: "opends muted small", id: "ends-" + k }));
  }
  function draw() {
    if (!S.built) build();
    const d = S.d, srcs = d.sources.map(s => [s.src, s.label]);
    document.querySelectorAll(".opsw button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === d.view)));
    const label = VIEWS.find(x => x[0] === d.view)[1]; $("#opNameLabel").textContent = label;
    fill($("#opName"), d.names.map(n => [n, n]), d.name); $("#opName").setAttribute("aria-label", label); $("#opName").disabled = !d.names.length;
    const sc = V.scale(d.a.week, d.b.week), need = [];   // need[i]: the most lanes day i needs on either side, so the two sides keep one row height for that day
    for (const k of ["a", "b"]) if (d[k].week) d[k].week.days.forEach((_, i) => { need[i] = Math.max(need[i] || 1, V.lanes(d[k].week.cells.filter(c => c.d === i)).count); });
    for (const k of ["a", "b"]) {
      fill($("#opSrc-" + k), srcs, d[k].src);
      $("#week-" + k).replaceChildren(...weekEl(d[k].week, sc, need));
      $("#ends-" + k).replaceChildren(...V.ends(d[k].week).map(e => h("span", { text: e.text })));
    }
    if (window.SchoolTime) SchoolTime.walk($("#sides"));
  }

  /* ---- a week: each day is a row; a cell sits at its clock time on the scale both sides share */
  const tint = t => { let n = 0; for (const ch of String(t)) n = (n * 31 + ch.charCodeAt(0)) % 6; return "opc" + n; };
  function weekEl(w, sc, rowLanes) {
    if (!w) return [h("p", { class: "opnot", text: NOT_IN })];
    sc = sc || { from: 450, to: 900 };   // a timetable with no lesson at all: the days are drawn empty
    const span = sc.to - sc.from, pc = m => (100 * (m - sc.from)) / span;
    const rows = w.days.map((day, i) => {
      const mine = w.cells.filter(c => c.d === i), ln = V.lanes(mine), hgt = V.rowHeight(rowLanes[i] || 1), each = (hgt - 6) / ln.count;
      const cells = mine.map((c, j) => {
        const l = ln.items[j].lane, top = l === null ? 3 : 3 + l * each, ht = l === null ? hgt - 6 : each - (ln.count > 1 ? 2 : 0);
        return h("span", { class: "opcell " + (c.kind === "lesson" ? tint(c.title) : c.kind === "break" ? "opbrk" : "opstaff"), title: [c.title, c.detail, V.clock(c.m0) + " to " + V.clock(c.m1)].filter(Boolean).join(" · "),
          style: "left:" + pc(c.m0).toFixed(3) + "%;width:" + (pc(c.m1) - pc(c.m0)).toFixed(3) + "%;top:" + top.toFixed(1) + "px;height:" + ht.toFixed(1) + "px" },
          h("b", { text: c.title }), c.detail && ht >= 30 ? h("i", { text: c.detail }) : null);
      });
      return h("div", { class: "opday" }, h("b", { class: "opdn", text: day }), h("div", { class: "optrack", style: "height:" + hgt + "px" }, cells));
    });
    const ticks = []; for (let m = Math.ceil(sc.from / 60) * 60; m <= sc.to; m += 60) {   // a mark for each whole hour, as the printout has; the end labels stay inside the row
      const x = pc(m); ticks.push(h("span", { class: x < 4 ? "first" : x > 96 ? "last" : "", style: "left:" + x.toFixed(3) + "%", text: V.clock(m) }));
    }
    return [h("div", { class: "opgrid" }, rows, h("div", { class: "opday opaxis" }, h("b", { class: "opdn" }), h("div", { class: "optrack" }, ticks)))];
  }

  load();
})();
