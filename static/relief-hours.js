"use strict";
/* Scheduled hours (/relief#hours), for a teacher the relief team asked, and the relief team: the times the teacher is in school this
   term, a weekly pattern and the dates that differ, keyed in or read from a CSV, sent to the relief team, then locked until the team
   lets them be changed. From /api/relief/school-hours, whose every change answers with how things are now.

   Relief.hoursForm(box, {hours, two, term, name, lessons, idle, onChange}) draws the hours to fill in, in box: the week, the dates, the CSV
   form and its upload, and the lessons the hours leave out. two: the timetable has odd and even weeks. term: {id, name, start, end}.
   name: whose hours, when they are someone else's (sent with every question to the server). lessons and idle, as the server gives
   them: the lessons these hours leave out, and the dates that do nothing now. onChange() is called on every edit, and when
   a file begins and ends being read. It gives {hours(): as the server takes them, dirty(): typed and not sent, why(): the sentence why they cannot be sent as they stand, or "",
   reading(): a file is being read, lock(on): nothing can be typed, and a file still being read is given up, stop(): its answers still
   to come are dropped}. Sending, and what the page says of it, is the caller's. */
(function () {
  const R = window.Relief, RF = window.ReliefForm, esc = RF.esc, day = RF.day, say = R.say;
  const $ = (s, el) => el.querySelector(s);
  const URL_ = "/api/relief/school-hours", UNREAD = "The scheduled hours could not be read. Tell the timetable committee.";
  const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"], WEEKS = ["Odd", "Even"], KINDS = [["school", "School hours"], ["out", "Not in"], ["in", "In, with times"]];
  const IDLE = "Does nothing now: not a school day in this term.", LOOK_AFTER = 800;
  const school = () => ({ kind: "school", start: "", end: "" });
  const keysOf = two => (two ? WEEKS.flatMap(w => DAYS.map(d => `${w} ${d}`)) : DAYS);
  const post = (path, body) => R.api(`${URL_}/${path}`, R.json("POST", body));
  let made = 0;

  /* ================================================================ hours to read */
  function slotWords(s) {
    if (s.kind !== "in") return s.kind === "out" ? "Not in" : "School hours";
    return s.start && s.end ? `In ${s.start} to ${s.end}` : s.start ? `In from ${s.start}` : s.end ? `In until ${s.end}` : "School hours";
  }

  const weekParts = (two, rows) => (two ? WEEKS.map(w => `<div class="sh-h">${w} weeks</div>${DAYS.map(d => rows(`${w} ${d}`, d)).join("")}`).join("") : DAYS.map(d => rows(d, d)).join(""));
  const idleLine = `<div class="sh-idle small">${IDLE}</div>`;

  function hoursRead(h, idle) {   /* the hours, with nothing to press */
    const row = (label, s, off) => `<div class="sh-row"><span class="sh-day">${esc(label)}</span> <span>${esc(slotWords(s || school()))}</span>${off ? idleLine : ""}</div>`;
    const dates = Object.keys(h.dates).sort().map(iso => row(day(iso), h.dates[iso], (idle || []).includes(iso))).join("");
    return `<div class="sh-read"><h3>Each week</h3>${weekParts(h.two, (k, d) => row(d, h.week[k]))}${dates ? `<h3>Dates that are different</h3>${dates}` : ""}</div>`;
  }

  function lessonsOut(list, name) {
    if (!list || !list.length) return "";
    return `<div class="notice"><div>${name ? "These hours leave out lessons. They can still be sent, and the lessons stay with the teacher." : "These hours leave out lessons of yours. You can still send them, and the lessons stay yours."}</div>
      <ul class="sh-list">${list.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  }

  /* ================================================================ the form */
  /* What is typed is kept in F: week and dates (key -> slot, its times kept while another choice hides them). A row is drawn once and
     never again while it stays: a choice shows or hides its times, a date is put in or taken out alone. Only another number of
     weeks, or an upload, draws the rows anew. */
  function form(box, opts) {
    const F = { two: false, week: {}, dates: {}, seq: 0, timer: null, out: "", file: 0, busy: false }, id = `sh${++made}`, term = opts.term, idle = opts.idle || [];
    const about = more => Object.assign({ term: term.id }, opts.name ? { name: opts.name } : {}, more);
    const slotOf = k => F.week[k] || F.dates[k], label = k => (F.dates[k] ? day(k) : k);
    box.innerHTML = `<fieldset class="sh-form"><h3>Each week</h3>
      ${opts.two || opts.hours.two ? `<label class="sh-two"><input type="checkbox" data-sh="two"> Odd and even weeks are different</label><div data-sh="ask"></div>` : ""}
      <div data-sh="week"></div><p class="small muted sh-note">With times: leave from empty for the start of school, and to empty for the end.</p>
      <h3>Dates that are different</h3><p class="small muted sh-note">School days when the hours are not those of the week above.</p><div data-sh="dates"></div>
      <button type="button" data-sh="add">+ Add a date</button>
      <div class="ab-ask" data-sh="add-box" hidden><label for="${id}-date">The date that is different</label><input type="date" id="${id}-date" data-sh="date" min="${esc(term.start)}" max="${esc(term.end)}">
        <button type="button" class="primary" data-sh="add-go">Add</button><button type="button" data-sh="add-off">Back</button><div class="rf-err" role="status" data-sh="add-say"></div></div>
      <div class="bar sh-csv"><button type="button" data-sh="download">Download the CSV form</button><button type="button" data-sh="upload">Upload a CSV</button><input type="file" data-sh="file" accept=".csv,text/csv" aria-label="The CSV form, filled in" hidden></div>
      <div class="sh-note" data-sh="say" role="status"></div><div class="sh-note" data-sh="lessons" role="status"></div></fieldset>`;
    const root = $(".sh-form", box), at = name => $(`[data-sh="${name}"]`, root);

    function row(k) {
      const s = slotOf(k), name = label(k), date = !!F.dates[k], rid = `${id}-${k.replace(" ", "-")}`;
      const time = (side, word) => `<label for="${rid}-${side}">${word}</label><input type="time" id="${rid}-${side}" data-sh="${side}" data-k="${k}" value="${esc(s[side])}" aria-label="${esc(name)}, ${word}">`;
      return `<div class="sh-row${date ? " sh-date" : ""}" data-row="${k}"><label class="sh-day" for="${rid}">${esc(date ? name : k.split(" ").pop())}</label>
        <select id="${rid}" data-sh="kind" data-k="${k}" aria-label="${esc(name)}">${KINDS.map(([v, words]) => `<option value="${v}"${v === s.kind ? " selected" : ""}>${words}</option>`).join("")}</select>
        <span class="sh-times"${s.kind === "in" ? "" : " hidden"}>${time("start", "from")}${time("end", "to")}</span>${date ? `<button type="button" class="sh-x" data-sh="remove" data-k="${k}" title="Remove ${esc(name)}" aria-label="Remove ${esc(name)}">✕</button>${idle.includes(k) ? idleLine : ""}` : ""}</div>`;
    }

    function paintWeek() {
      at("week").innerHTML = weekParts(F.two, row);
      if (at("two")) at("two").checked = F.two;
    }

    function fill(h) {
      F.two = h.two; F.week = {}; F.dates = {};
      for (const k of keysOf(h.two)) F.week[k] = Object.assign(school(), h.week[k]);
      for (const iso of Object.keys(h.dates).sort()) F.dates[iso] = Object.assign(school(), h.dates[iso]);
      paintWeek(); askWeeks(false);
      at("dates").innerHTML = Object.keys(F.dates).map(row).join("");
    }

    const sent = s => (s.kind === "in" ? { kind: "in", start: s.start, end: s.end } : { kind: s.kind, start: "", end: "" });
    function hours() {
      return { two: F.two, week: Object.fromEntries(keysOf(F.two).map(k => [k, sent(F.week[k])])), dates: Object.fromEntries(Object.keys(F.dates).sort().map(k => [k, sent(F.dates[k])])) };
    }

    const half = el => !!(el.validity && el.validity.badInput);   /* begun and not finished: the browser gives it as empty */
    function why() {
      if (F.busy) return "The file is still being read. Wait a moment, then try again.";
      const el = [...root.querySelectorAll('input[type="time"]')].find(x => slotOf(x.dataset.k).kind === "in" && half(x));
      if (el) return `On ${label(el.dataset.k)}, finish the time or clear it.`;
      return at("date").value || half(at("date")) ? "Press Add for the date you typed, or Back to leave it out." : "";
    }

    /* ---- what the hours leave out, asked a moment after the last change; only the latest answer counts. Hours
       the server refuses are said there; when it cannot be asked, the lessons last named stay. None of it stops Send */
    const edited = () => { if (opts.onChange) opts.onChange(); };
    function changed() {
      F.seq++; clearTimeout(F.timer);
      F.timer = setTimeout(look, LOOK_AFTER);
      edited();
    }

    async function look() {
      const seq = F.seq, r = await post("look", about({ hours: hours() }));
      if (seq !== F.seq) return;
      if (r.ok) F.out = lessonsOut(r.data.lessons, opts.name);
      at("lessons").innerHTML = r.ok ? F.out : r.status === 400 ? `<div class="notice">${esc(r.error)}</div>` : `${F.out}<p class="small muted">Could not check again which lessons these hours leave out.</p>`;
    }

    /* ---- the weeks and the dates */
    function askWeeks(on) {
      if (at("ask")) at("ask").innerHTML = on ? `<div class="ab-ask" role="group" aria-label="Use the odd week for every week?"><span class="q">Use the odd week for every week? What the even week says is lost.</span>
        <button type="button" data-sh="one-week">Use the odd week</button><button type="button" data-sh="two-weeks">Keep both weeks</button></div>` : "";
    }

    function weeks(two) {
      const from = F.week;
      F.week = Object.fromEntries(keysOf(two).map(k => [k, Object.assign({}, from[two ? k.split(" ")[1] : `Odd ${k}`])]));
      F.two = two;
      paintWeek(); askWeeks(false); changed();
    }

    function adding(on, text) {
      at("add").hidden = on; at("add-box").hidden = !on; at("add-say").textContent = text || "";
      if (!on) at("date").value = "";
    }

    function dateWhy(iso) {
      if (!iso) return "Choose a date.";
      if (F.dates[iso]) return `${day(iso)} is already in the list.`;
      if (iso < term.start || iso > term.end) return `${day(iso)} is not in ${term.name}.`;
      return day(iso).startsWith("S") ? `${day(iso)} is not a school day in the calendar.` : "";   /* Sat, Sun; a holiday is the server's to say */
    }

    function addDate() {
      const iso = at("date").value, no = dateWhy(iso);
      if (no) { adding(true, no); at("date").focus(); return; }
      F.dates[iso] = { kind: "out", start: "", end: "" };
      const made_ = document.createElement("div"), list = at("dates"), next = [...list.querySelectorAll(".sh-row")].find(x => x.dataset.row > iso);
      made_.innerHTML = row(iso);
      const el = $(".sh-row", made_);
      if (next) next.before(el); else list.appendChild(el);
      adding(false); $("select", el).focus(); changed();
    }

    function removeDate(k) {
      delete F.dates[k];
      $(`[data-row="${k}"]`, root).remove();
      (at("add").hidden ? at("date") : at("add")).focus(); changed();
    }

    /* ---- the CSV */
    function tell(m) {
      const rows = (m && m.rows) || [];
      at("say").innerHTML = !m ? "" : (m.wait ? `<span class="small muted">${esc(m.text)}</span>` : say(m)) + (rows.length ? `<ul class="sh-list">${rows.map(x => `<li>${esc(`Row ${x.row}: ${x.text}`)}</li>`).join("")}</ul>` : "");
    }

    async function download() {
      const no = why();
      if (no) { tell({ text: no, bad: true }); return; }
      tell({ text: "Making the file…", wait: true });
      let r;
      try { r = await fetch(`${URL_}/form.csv`, Object.assign({ cache: "no-store" }, R.json("POST", about({ hours: hours() })))); }
      catch (e) { tell({ text: "Could not reach the server. Check the connection and try again.", bad: true }); return; }
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        tell({ text: (j && j.error) || "The file could not be made.", bad: true, status: r.status }); return;
      }
      const blob = await r.blob(), cd = r.headers.get("Content-Disposition") || "", m = /filename="?([^";]+)"?/.exec(cd);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob); link.download = m ? m[1] : "scheduled hours.csv";
      document.body.appendChild(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 10000);
      tell(null);
    }

    async function upload(input) {
      const file = (input.files || [])[0], fd = new FormData();
      if (!file) return;
      for (const [k, v] of Object.entries(about())) fd.append(k, v);
      fd.append("file", file, file.name);
      input.value = "";   /* the same file, put right, can be chosen again */
      const mine = ++F.file;
      F.busy = true; root.disabled = true; tell({ text: `Reading ${file.name}…`, wait: true }); edited();
      const r = await R.api(`${URL_}/read-csv`, { method: "POST", body: fd });
      if (mine !== F.file) return;   /* locked or stopped meanwhile: given up */
      F.busy = false; root.disabled = false;
      if (r.ok) { fill(r.data.hours); adding(false); changed(); tell({ text: "Check these, then press Send.", bad: false }); }
      else { tell({ text: r.error, bad: true, status: r.status, rows: r.data && r.data.rows }); edited(); }
      at("upload").focus();
    }

    /* ---- events */
    root.addEventListener("click", e => {
      const b = e.target.closest("button[data-sh]");
      if (!b || b.disabled) return;
      switch (b.dataset.sh) {
        case "one-week": weeks(false); at("two").focus(); return;
        case "two-weeks": askWeeks(false); at("two").focus(); return;
        case "add": adding(true); at("date").focus(); return;
        case "add-go": addDate(); return;
        case "add-off": adding(false); at("add").focus(); return;
        case "remove": removeDate(b.dataset.k); return;
        case "download": download(); return;
        case "upload": at("file").click(); return;
      }
    });

    function typed(e) {
      const el = e.target, what = el.dataset.sh, s = el.dataset.k && slotOf(el.dataset.k);
      if (!s || s[what] === el.value) return;   /* a browser tells of one choice twice */
      s[what] = el.value;
      if (what === "kind") $(".sh-times", el.closest(".sh-row")).hidden = s.kind !== "in";
      changed();
    }
    root.addEventListener("input", typed);
    root.addEventListener("change", e => {
      const el = e.target;
      if (el.dataset.sh === "file") { upload(el); return; }
      if (el.dataset.sh !== "two") { typed(e); return; }
      if (el.checked && !F.two) weeks(true);
      else if (!el.checked && F.two) { el.checked = true; askWeeks(true); $('[data-sh="two-weeks"]', root).focus(); }   /* both weeks stay until it is answered */
    });
    root.addEventListener("keydown", e => {
      if (e.target.dataset.sh !== "date") return;
      if (e.key === "Enter") { e.preventDefault(); addDate(); }
      if (e.key === "Escape") { e.preventDefault(); adding(false); at("add").focus(); }
    });

    fill(opts.hours);
    at("lessons").innerHTML = F.out = lessonsOut(opts.lessons, opts.name);
    const start = JSON.stringify(hours());
    return {
      hours, why,
      dirty: () => !!why() || JSON.stringify(hours()) !== start,
      reading: () => F.busy,
      lock(on) {
        if (on && F.busy) { F.file++; F.busy = false; tell({ text: "The file was not filled in. Upload it again.", bad: true }); }
        root.disabled = on;
      },
      stop() { F.file++; F.seq++; clearTimeout(F.timer); },
    };
  }
  R.hoursForm = form;

  /* ================================================================ my own hours */
  /* data: the server's last answer ({terms, term, pending} while another term is read); form: the open form, for the term formTerm,
     started from key; stuck: what is typed in it can no longer be sent; ask, note: the request to change being written; leave: the term
     to open once what is typed is left; drawn: part of the page -> its HTML, so that only what changed is drawn again. */
  const H = { pane: null, data: null, err: null, seq: 0, form: null, formTerm: null, key: "", stuck: false, ask: false, note: "", leave: null, busy: "", msg: null, drawn: {} };
  const cur = () => (H.data && H.data.term) || "";
  const termName = id => ((H.data.terms || []).find(x => x.id === id) || {}).name || "";
  const termWords = x => {   /* "Term 1, 4 Jan to 12 Mar 2027": its name may not say the year */
    const from = x.start.slice(0, 4), to = x.end.slice(0, 4);
    return `${x.name}, ${day(x.start).slice(4)}${from === to ? "" : ` ${from}`} to ${day(x.end).slice(4)} ${to}`;
  };
  const dirty = () => !!(H.busy || (H.form && H.form.dirty()) || (H.ask && H.note.trim()));

  /* What an entry means for its teacher, worked out here only. open: they may send (nothing sent or confirmed yet, or sent back, or
     opened for changes), else the hours are locked. held: the hours shown, the sent ones, else the confirmed. chip and lines: said
     of it. The confirmed hours, else school hours, apply until new ones are confirmed. */
  function stateOf(e) {
    const c = e.confirmed, held = e.sent || c, open = !!(e.back || e.opened) || !held, by = x => (x.by === R.me.name ? "you" : x.by);
    const now = c ? `the hours confirmed by ${by(c)} on ${day(c.at)} apply.` : "school hours apply.", lines = [];
    let chip;
    if (!held) {
      chip = ["Not sent yet", "st-amber"]; lines.push("The relief team asked for your hours. Until they confirm them, school hours apply.");
    } else if (open) {
      chip = e.back ? ["Sent back", "st-warn"] : ["Open for changes", "st-amber"];
      lines.push(e.back ? `The relief team sent these back on ${day(e.back.at)}: “${e.back.note}”` : `The relief team opened your hours for changes on ${day(e.opened.at)}.`, `Change them, then press Send. Until the new ones are confirmed, ${now}`);
    } else if (e.sent) {
      chip = ["Waiting for the relief team", "st-blue"];
      lines.push(`${e.sent.by === R.me.name ? "Sent" : `${e.sent.by} filled these in for you`} on ${day(e.sent.at)}. Waiting for the relief team to confirm.`, `Until then, ${now}`);
    } else {
      chip = ["Confirmed", "st-ok"]; lines.push(`Confirmed by ${by(c)} on ${day(c.at)}. These hours apply.`);
    }
    if (!open && e.change) lines.push(`You asked to change them on ${day(e.change.at)}: “${e.change.note}”. The relief team has not answered yet.`);
    else if (!open && e.kept && (e.sent || e.kept.at > c.at)) lines.push(`The relief team kept your hours as they are on ${day(e.kept.at)}.`);
    return { open, held: held && held.hours, chip, lines };
  }

  function drop() { if (H.form) H.form.stop(); H.form = null; H.stuck = false; $("#shForm", H.pane).innerHTML = ""; }

  function take(d) {   /* how things are now: the form is made, kept as it was typed, or goes */
    const e = d.mine, s = e && stateOf(e);
    H.data = d; H.err = null;
    if (!d.unread && (!s || s.open || e.change)) { H.ask = false; H.note = ""; }
    if (!d.unread) {
      if (H.form && H.formTerm === d.term && H.form.dirty()) H.stuck = !(s && s.open);
      else if (!s || !s.open) drop();
      else {
        const key = JSON.stringify([d.term, s.held, d.two, e.lessons, e.idle]);
        if (!H.form || H.key !== key) {
          drop(); H.key = key; H.formTerm = d.term;
          H.form = form($("#shForm", H.pane), { hours: s.held || { two: false, week: {}, dates: {} }, two: d.two, term: d.terms.find(x => x.id === d.term), lessons: e.lessons, idle: e.idle,
            onChange() { if (!H.busy) H.msg = null; paint(); } });
        }
      }
    }
    if (d.unread || !dirty()) H.leave = null;
    paint();
  }

  /* ---------------------------------------------------------------- drawing */
  function put(id, html) {
    if (H.drawn[id] === html) return false;
    $(`#${id}`, H.pane).innerHTML = H.drawn[id] = html;
    return true;
  }

  const button = (act, words, cls) => `<button type="button" class="${cls || ""}" data-ho="${act}">${esc(words)}</button>`;

  function acts(d, s) {
    if (H.stuck) return `<p class="notice">${s ? "The relief team has your hours now" : "You are no longer asked for these hours"}, so what you typed here cannot be sent.</p>${button("drop", "Leave what I typed")}`;
    if (!s) return "";
    if (s.open) return `<div class="bar">${button("send", H.busy === "send" ? "Sending…" : "Send", "primary")}</div>`;
    if (d.mine.change) return "";
    if (!H.ask) return `<div class="bar">${button("ask", "Ask to change my hours")}</div>`;
    return `<div class="ab-ask"><label for="shNote">What will change? The relief team reads this, and then lets you change your hours.</label><input id="shNote" data-ho="note" maxlength="300" autocomplete="off">
      ${button("ask-go", "Send to the relief team", "primary")}${button("ask-off", "Back")}</div>`;
  }

  function paint() {
    const d = H.data, live = d && !d.unread && !d.pending, e = live ? d.mine : null, s = e && stateOf(e);
    const terms = d && !d.unread ? (d.terms || []).filter(x => x.asked || x.id === d.term) : [];
    put("shTerm", terms.length > 1 ? `<label for="shPick" class="vh">Term</label><select id="shPick" data-ho="term">${terms.map(x => `<option value="${esc(x.id)}">${esc(termWords(x))}</option>`).join("")}</select>` : terms.length ? `<span class="muted">${esc(termWords(terms[0]))}</span>` : "");
    if (terms.length > 1) $("#shPick", H.pane).value = d.term;
    put("shLeave", H.leave ? `<div class="ab-ask" role="group" aria-label="Leave what you typed?"><span class="q">${esc(`What you typed for ${termName(d.term)} has not been sent.`)}</span>${button("leave", `Leave it and open ${termName(H.leave)}`)}${button("stay", `Stay on ${termName(d.term)}`)}</div>` : "");
    put("shErr", H.err ? `<p>${say(H.err)} <button type="button" data-ho="reload">Try again</button></p>` : "");
    put("shState", !d || d.pending ? (H.err ? "" : `<p class="muted">Loading…</p>`) : d.unread ? `<p>${say({ text: UNREAD, bad: true })}</p>`
      : !s ? `<p class="muted">${Array.isArray(d.list) && !d.list.length ? "Nobody has been asked for their hours here yet." : "You have not been asked for your hours."}</p>`
      : `<p><span class="chip ${s.chip[1]}">${esc(s.chip[0])}</span></p>${s.lines.map(x => `<p>${esc(x)}</p>`).join("")}`);
    $("#shForm", H.pane).hidden = !live;
    put("shRead", s && !s.open && !H.stuck ? hoursRead(s.held, e.idle) + lessonsOut(e.lessons) : "");
    if (put("shAct", live ? acts(d, s) : "") && $("#shNote", H.pane)) $("#shNote", H.pane).value = H.note;
    put("shSay", live && H.msg ? say(H.msg) : "");
    for (const b of H.pane.querySelectorAll("button[data-ho]")) b.disabled = !!H.busy || !!(b.dataset.ho === "send" && H.form && H.form.reading());
    if ($("#shNote", H.pane)) $("#shNote", H.pane).readOnly = !!H.busy;   /* not disabled, which would close a phone's keyboard */
  }

  function focusOn(...sels) {   /* what had the focus is gone: the first of these there is */
    const a = document.activeElement, el = sels.map(x => $(x, H.pane)).find(Boolean);
    if (el && (!a || a === document.body)) el.focus({ preventScroll: true });
  }

  /* ---------------------------------------------------------------- the server */
  async function load(term) {   /* "": the term the server opens on */
    const seq = ++H.seq, r = await R.api(URL_ + (term ? `?term=${encodeURIComponent(term)}` : ""));
    if (seq !== H.seq) return;
    if (r.ok) { take(r.data); return; }
    if (r.status === 400 && term && !dirty()) { load(""); return; }   /* that term is over, or gone */
    H.err = { text: r.error, bad: true, status: r.status }; paint();
  }

  async function step(path, body, said) {   /* one change; a refusal keeps everything typed, and how things are is read again under it */
    H.seq++; H.busy = path; H.msg = null; paint();
    if (H.form) H.form.lock(true);
    const r = await post(path, Object.assign({ term: cur() }, body));
    H.busy = "";
    if (r.ok) {
      drop(); H.ask = false; H.note = "";
      H.msg = { text: said, bad: false }; take(r.data); focusOn("#shHead");
      return;
    }
    if (H.form) H.form.lock(false);
    H.msg = { text: r.error, bad: true, status: r.status }; paint(); focusOn('[data-ho="send"]', "#shNote");
    if (r.status === 400 || r.status === 403) await load(cur());
  }

  function send() {
    const no = H.form.why();
    if (no) { H.msg = { text: no, bad: true }; paint(); return; }
    step("send", { hours: H.form.hours() }, "Sent. The relief team can see them.");
  }

  function askChange() {
    const note = H.note.trim();
    if (!note) { H.msg = { text: "Say what will change.", bad: true }; paint(); $("#shNote", H.pane).focus(); return; }
    step("ask-change", { note }, "Sent to the relief team.");
  }

  function openTerm(id) {
    drop(); Object.assign(H, { leave: null, ask: false, note: "", msg: null, err: null, data: { terms: H.data.terms, term: id, pending: true } });
    paint(); load(id);
  }

  function asking(on) { H.ask = on; H.note = ""; H.msg = null; paint(); focusOn(on ? "#shNote" : '[data-ho="ask"]'); }

  /* ---------------------------------------------------------------- events */
  function onClick(e) {
    const b = e.target.closest("button[data-ho]");
    if (!b || b.disabled) return;
    switch (b.dataset.ho) {
      case "send": send(); return;
      case "ask": asking(true); return;
      case "ask-off": asking(false); return;
      case "ask-go": askChange(); return;
      case "drop": drop(); H.msg = null; take(H.data); focusOn("#shHead"); return;
      case "leave": openTerm(H.leave); focusOn("#shPick"); return;
      case "stay": H.leave = null; paint(); focusOn("#shPick"); return;
      case "reload": H.err = null; paint(); load(cur()); return;
    }
  }

  function onChange(e) {
    if (e.target.dataset.ho !== "term") return;
    const id = e.target.value;
    if (H.busy || dirty()) { H.leave = !H.busy && id !== cur() ? id : null; paint(); return; }   /* paint puts the choice back */
    openTerm(id);
  }

  function onKey(e) {
    if (e.target.dataset.ho !== "note" || H.busy) return;
    if (e.key === "Enter") { e.preventDefault(); askChange(); }
    if (e.key === "Escape") { e.preventDefault(); asking(false); }
  }

  R.tab("hours", {
    init(pane) {
      H.pane = pane;
      pane.innerHTML = `<div class="card sh"><div class="ab-top"><h2 id="shHead" tabindex="-1">Scheduled hours</h2><div id="shTerm"></div></div><div id="shLeave"></div><div id="shErr"></div><div id="shState" class="sh-note"></div>
        <div id="shForm"></div><div id="shRead" class="sh-note"></div><div id="shAct"></div><div id="shSay" class="bar" aria-live="polite"></div></div>`;
      pane.addEventListener("click", onClick);
      pane.addEventListener("change", onChange);
      pane.addEventListener("input", e => { if (e.target.dataset.ho !== "note") return; H.note = e.target.value; if (H.msg && !H.busy) { H.msg = null; paint(); } });
      pane.addEventListener("keydown", onKey);
      paint(); load("");
    },
    shown() { if (H.busy) return; if (H.msg && !H.msg.bad) H.msg = null; load(cur()); },
    dirty,
  });
})();
