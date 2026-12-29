"use strict";
/* Scheduled hours (/relief#hours), for a teacher the relief team asked, and the relief team: the times the teacher is in school this
   term, a weekly pattern and the dates that differ, keyed in or read from a CSV, sent to the relief team, then locked until the team
   lets them be changed. From /api/relief/school-hours, whose every change answers with how things are now.
   The relief team has the list of the teachers asked under it, those waiting for the team first: ask, see and confirm the hours, send
   them back, let them be changed, fill them in, remove, and the report for the heads of department. The number on the tab is how
   many wait, over every term not over. Confirm shows first what the hours change and leave out, and confirms only the hours it shows. The lessons
   that ask for no relief because the teacher is there each have Ask for relief anyway, before Confirm and, on See the hours, after it.

   Relief.hoursForm(box, {hours, two, term, name, button, lessons, idle, onChange}) draws the hours to fill in, in box: the week, the dates, the CSV
   form and its upload, and the lessons the hours leave out. two: the timetable has odd and even weeks. term: {id, name, start, end}.
   name: whose hours, when they are someone else's (sent with every question to the server). button: the words on the caller's button, "Send" when left out. lessons and idle, as the server gives
   them: the lessons these hours leave out, and the dates that do nothing now. onChange() is called on every edit, and when
   a file begins and ends being read. It gives {hours(): as the server takes them, dirty(): typed and not sent, why(): the sentence why they cannot be sent as they stand, or "",
   reading(): a file is being read, lock(on): nothing can be typed, and a file still being read is given up, over(on): they can no longer be sent, stop(): its answers still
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

  async function save(path, body, name) {   /* a file the server makes, saved under its name (else name) -> null, or what went wrong */
    let r, blob;
    try {
      r = await fetch(`${URL_}/${path}`, Object.assign({ cache: "no-store" }, R.json("POST", body)));
      if (r.ok) blob = await r.blob();   /* the connection can go part-way through the file too */
    } catch (e) { return { text: "Could not reach the server. Check the connection and try again.", bad: true }; }
    if (!r.ok) {
      const j = await r.json().catch(() => ({}));
      return { text: (j && j.error) || "The file could not be made.", bad: true, status: r.status };
    }
    const cd = r.headers.get("Content-Disposition") || "", m = /filename="?([^";]+)"?/.exec(cd);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob); link.download = m ? m[1] : name;
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    return null;
  }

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

  function lessonsOut(list, name, open) {   /* open: they can still be sent */
    if (!list || !list.length) return "";
    return `<div class="notice"><div>${name ? "These hours leave out lessons. They can still be saved, and the lessons stay with the teacher." : `These hours leave out lessons of yours. ${open ? "You can still send them, and the" : "The"} lessons stay yours.`}</div>
      <ul class="sh-list">${list.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  }

  /* ================================================================ the form */
  /* What is typed is kept in F: week and dates (key -> slot, its times kept while another choice hides them). A row is drawn once and
     never again while it stays: a choice shows or hides its times, a date is put in or taken out alone. Only another number of
     weeks, or an upload, draws the rows anew. */
  function form(box, opts) {
    const F = { two: false, week: {}, dates: {}, seq: 0, timer: null, out: [], over: false, file: 0, busy: false }, id = `sh${++made}`, term = opts.term, idle = opts.idle || [];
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

    const out = () => lessonsOut(F.out, opts.name, !F.over);
    async function look() {
      const seq = F.seq, r = await post("look", about({ hours: hours() }));
      if (seq !== F.seq) return;
      if (r.ok) F.out = r.data.lessons;
      at("lessons").innerHTML = r.ok ? out() : r.status === 400 ? `<div class="notice">${esc(r.error)}</div>` : `${out()}<p class="small muted">Could not check again which lessons these hours leave out.</p>`;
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
      tell(await save("form.csv", about({ hours: hours() }), "scheduled hours.csv"));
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
      if (r.ok) { fill(r.data.hours); adding(false); changed(); tell({ text: `Check these, then press ${opts.button || "Send"}.`, bad: false }); }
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
    F.out = opts.lessons || []; at("lessons").innerHTML = out();
    const start = JSON.stringify(hours());
    return {
      hours, why,
      dirty: () => !!why() || JSON.stringify(hours()) !== start,
      reading: () => F.busy,
      lock(on) {
        if (on && F.busy) { F.file++; F.busy = false; tell({ text: "The file was not filled in. Upload it again.", bad: true }); }
        root.disabled = on;
      },
      over(on) { if (F.over !== on) { F.over = on; at("lessons").innerHTML = out(); } },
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
  const dirty = () => !!(H.busy || (H.form && H.form.dirty()) || (H.ask && H.note.trim()) || unsent());

  /* How an entry stands, by the rules of relief/inschool.py (waiting, may_send), for its teacher and for the team alike. held: the hours
     there are, the sent ones, else the confirmed. open: the teacher may send. waiting: the team may confirm. */
  function standing(e) {
    const held = e.sent || e.confirmed;
    return { held, open: !!(e.back || e.opened) || !held, waiting: !!e.sent && !e.back && !e.opened };
  }

  /* What an entry means for its teacher, worked out here only. open: they may send (nothing sent or confirmed yet, or sent back, or
     opened for changes), else the hours are locked. held: the hours shown, the sent ones, else the confirmed. chip and lines: said
     of it. The confirmed hours, else school hours, apply until new ones are confirmed. */
  function stateOf(e) {
    const c = e.confirmed, { held, open, waiting } = standing(e), by = x => (x.by === R.me.name ? "you" : x.by);
    const now = c ? `the hours confirmed by ${by(c)} on ${day(c.at)} apply.` : "school hours apply.", lines = [];
    let chip;
    if (!held) {
      chip = ["Not sent yet", "st-amber"]; lines.push("The relief team asked for your hours. Until they confirm them, school hours apply.");
    } else if (open) {
      chip = e.back ? ["Sent back", "st-warn"] : ["Open for changes", "st-amber"];
      lines.push(e.back ? `The relief team sent these back on ${day(e.back.at)}: “${e.back.note}”` : `The relief team opened your hours for changes on ${day(e.opened.at)}.`, `Change them, then press Send. Until the new ones are confirmed, ${now}`);
    } else if (waiting) {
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
      if (H.form && H.formTerm === d.term && H.form.dirty()) { H.stuck = !(s && s.open); H.form.over(H.stuck); }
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
    if (!d.unread) {   /* the team's part: the number on the tab, and what is open under the list */
      if (Array.isArray(d.list)) R.hoursCount((d.terms || []).reduce((n, x) => n + (x.waiting || 0), 0));
      if (T.open && (!isTeam(d) || T.term !== d.term)) shut();
      T.term = d.term; settle();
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
    const terms = d && !d.unread ? (d.terms || []).filter(x => x.asked || x.id === d.term || x.waiting !== undefined) : [];   /* the team is offered them all */
    const more = terms.filter(x => x.id !== d.term && x.waiting);
    put("shTerm", terms.length > 1 ? `<label for="shPick" class="vh">Term</label><select id="shPick" data-ho="term">${terms.map(x => `<option value="${esc(x.id)}">${esc(termWords(x) + (more.includes(x) ? `: ${x.waiting} waiting` : ""))}</option>`).join("")}</select>${more.length ? `<p class="small sh-more">${esc(`Also waiting: ${more.map(x => `${x.waiting} in ${x.name}`).join(", ")}`)}</p>` : ""}` : terms.length ? `<span class="muted">${esc(termWords(terms[0]))}</span>` : "");
    if (terms.length > 1) $("#shPick", H.pane).value = d.term;
    put("shLeave", H.leave ? `<div class="ab-ask" role="group" aria-label="Leave what you typed?"><span class="q">${esc(`What you typed for ${termName(d.term)} has not been sent.`)}</span>${button("leave", `Leave it and open ${termName(H.leave)}`)}${button("stay", `Stay on ${termName(d.term)}`)}</div>` : "");
    put("shErr", H.err ? `<p>${say(H.err)} <button type="button" data-ho="reload">Try again</button></p>` : "");
    put("shState", !d || d.pending ? (H.err ? "" : `<p class="muted">Loading…</p>`) : d.unread ? `<p>${say({ text: UNREAD, bad: true })}</p>`
      : !s ? (isTeam(d) ? "" : `<p class="muted">You have not been asked for your hours.</p>`)
      : `${isTeam(d) ? "<h3>Your own hours</h3>" : ""}<p><span class="chip ${s.chip[1]}">${esc(s.chip[0])}</span></p>${s.lines.map(x => `<p>${esc(x)}</p>`).join("")}`);
    $("#shForm", H.pane).hidden = !live;
    put("shRead", s && !s.open && !H.stuck ? hoursRead(s.held, e.idle) + lessonsOut(e.lessons) : "");
    if (put("shAct", live ? acts(d, s) : "") && $("#shNote", H.pane)) $("#shNote", H.pane).value = H.note;
    put("shSay", live && H.msg ? say(H.msg) : "");
    for (const b of H.pane.querySelectorAll("button[data-ho]")) b.disabled = !!H.busy || !!(b.dataset.ho === "send" && H.form && H.form.reading());
    if ($("#shNote", H.pane)) $("#shNote", H.pane).readOnly = !!H.busy;   /* not disabled, which would close a phone's keyboard */
    paintTeam();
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
    H.err = { text: r.error, bad: true, status: r.status }; settle(); paint();
  }

  const OWN = {   /* a step on my own hours: its form, where it is said, what goes once it is saved, and the focus after it */
    form: () => H.form, say: m => { H.msg = m; }, done() { drop(); H.ask = false; H.note = ""; },
    focus: ok => (ok ? focusOn("#shHead") : focusOn('[data-ho="send"]', "#shNote")),
  };

  async function step(path, body, said, who = OWN) {   /* one change at a time; a refusal keeps everything typed, and how things are is read again under it */
    const f = who.form();
    H.seq++; H.busy = path; H.msg = T.msg = null; paint();
    if (f) f.lock(true);
    const r = await post(path, Object.assign({ term: cur() }, body));
    H.busy = ""; H.seq++;   /* a reading that began before this answer says less than it */
    if (r.ok) { who.done(); who.say({ text: said, bad: false }); take(r.data); who.focus(true); return; }
    if (f) f.lock(false);
    who.say({ text: r.error, bad: true, status: r.status }); settle(); paint(); who.focus(false);   /* settle: the reading this step put aside may have been the one to ask what the hours shown change */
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
    drop(); shut(); Object.assign(H, { leave: null, ask: false, note: "", msg: null, err: null, data: { terms: H.data.terms, term: id, pending: true } });
    paint(); load(id);
  }

  function asking(on) { H.ask = on; H.note = ""; H.msg = null; paint(); focusOn(on ? "#shNote" : '[data-ho="ask"]'); }

  /* ================================================================ the relief team's list */
  /* open: what is open under the list, one thing at a time: {kind, name?, ...}. kind "see": someone's hours, with Confirm or Send back
     (foot) while they wait; at: the stamp of the sent hours shown, which is what is confirmed; of: the hours looked at, those or the ones in
     force; look: what they change and leave out, as the server said, err: why it could not (reading: it is being asked); note: the note to send back. "fill": the form for
     them (form; at: the stamp of what was sent when it was opened). "remove": the question (at: the same). "ask": the teachers ticked (picked) and
     what is searched (find). "report": the ticks changed by hand (ticks: name -> on), and dept. leave: {next}, what to open once what
     is typed is left. msg: what is said, in the panel or above the list (list: true); seen: by a reading, so that the next may say otherwise. term: the term all of it is for. */
  const T = { open: null, leave: null, msg: null, term: "" };
  const isTeam = d => !!d && !d.pending && !d.unread && Array.isArray(d.list);
  const rowFor = name => (isTeam(H.data) && H.data.list.find(x => x.name === name)) || null;
  const short = at => day(at).slice(4);   /* "4 Jan" */
  const live = x => !!x && !x.gone && standing(x.entry).waiting;   /* these can be confirmed or sent back */
  const inForce = x => !!x && !x.gone && !x.entry.sent && !!x.entry.confirmed;   /* the hours shown are the confirmed ones */
  const asks = x => standing(x.entry).waiting || !!x.entry.change;   /* it waits for the team, as the server counts it */
  const sl = (act, words, cls, more) => `<button type="button" class="${cls || ""}" data-sl="${act}"${more || ""}>${esc(words)}</button>`;
  const listHTML = list => (list.length ? `<ul class="sh-list">${list.join("")}</ul>` : `<p class="muted">Nothing.</p>`);

  function lineOf(x) {   /* what a line of the list says: [[chip, class]], [lines] */
    const e = x.entry, s = standing(e), c = e.confirmed, chips = [], lines = [];
    if (s.waiting) chips.push(["Waiting for you to confirm", "st-amber"]);
    else if (!s.held) chips.push([`Asked ${short(e.asked.at)}, not filled in`, ""]);
    else if (e.back) { chips.push([`Sent back ${short(e.back.at)}`, "st-warn"]); lines.push(`“${e.back.note}”`); }
    else if (e.opened) chips.push([`Open for changes since ${short(e.opened.at)}`, ""]);
    else chips.push([`Confirmed ${short(c.at)}`, "st-ok"]);
    if (e.change) { chips.push(["Asks to change", "st-blue"]); lines.push(`“${e.change.note}”`); }
    if (c && (s.waiting || s.open)) lines.push(`The hours confirmed ${short(c.at)} apply until new ones are confirmed.`);
    if (x.gone) lines.push("Not on the timetable any more: ask again under the new name");
    return [chips, lines];
  }

  function actsOf(x) {
    const s = standing(x.entry), out = [];
    if (s.held) out.push(["see", "See the hours"]);
    if (live(x)) out.push(["confirm", "Confirm"], ["back", "Send back"]);
    if (!x.gone && !s.open) out.push(["open", "Let them change"]);
    if (!x.gone && !s.open && x.entry.change) out.push(["keep", "Keep as they are"]);
    if (!x.gone && s.open && x.name !== R.me.name) out.push(["fill", "Fill in for them"]);   /* one's own form is above the list */
    return out.concat([["remove", "Remove"]]);
  }

  function lineHTML(x) {
    const [chips, lines] = lineOf(x);
    return `<div class="sl-row" role="listitem" data-name="${esc(x.name)}"><div><b>${esc(x.name)}</b></div>
      <div>${chips.map(([text, tone]) => `<span class="chip td-chip ${tone}">${esc(text)}</span>`).join(" ")}${lines.map(l => `<div class="small">${esc(l)}</div>`).join("")}</div>
      <div class="bar">${actsOf(x).map(([act, words]) => sl(act, words, "small", ` data-name="${esc(x.name)}" aria-label="${esc(`${words}: ${x.name}`)}"`)).join("")}</div></div>`;
  }

  /* ---------------------------------------------------------------- what is open under the list */
  function unsent() {   /* something typed or ticked there and not sent */
    const p = T.open;
    return !!p && (p.kind === "fill" ? p.form.dirty() : p.kind === "ask" ? p.picked.size > 0 : p.kind === "see" && !!p.note.trim());
  }
  const stuck = p => unsent() && (p.kind === "fill" ? !rowFor(p.name) : p.kind === "see" && !live(rowFor(p.name)));   /* and it can no longer be sent */
  const see = (name, foot) => ({ kind: "see", name, foot, at: "", of: "", look: null, err: null, reading: false, note: "", seq: 0 });
  const offered = () => { const on = new Set(H.data.list.map(x => x.name)); return (H.data.people || []).filter(x => !on.has(x.name)); };   /* who can be asked still */
  const everyone = () => { const role = new Set(H.data.fat || []); return H.data.fat_role ? offered().filter(x => role.has(x.name)) : []; };
  const reported = () => { const l = H.data.list.filter(x => !x.gone && (live(x) || x.entry.confirmed)); return l.filter(live).concat(l.filter(x => !live(x))); };
  const isTicked = (p, x) => (p.ticks.has(x.name) ? p.ticks.get(x.name) : live(x));
  const ticked = p => reported().filter(x => isTicked(p, x)).map(x => x.name);
  const deptsOf = names => [...new Set((H.data.people || []).filter(x => names.includes(x.name)).flatMap(x => x.depts || []))].sort();

  function shut() {   /* the panel is emptied, not only hidden: the next may have the same HTML, and would keep this one's note, search or ticks */
    if (T.open && T.open.form) T.open.form.stop();
    $("#slForm", H.pane).innerHTML = "";
    for (const id of ["slHead", "slBody", "slTicks", "slFoot", "slLeave", "slPSay"]) put(id, "");
    Object.assign(T, { open: null, leave: null, msg: null });
  }

  function place(next) {   /* next, or nothing, in place of what is open */
    const was = T.open, x = next && next.name ? rowFor(next.name) : null;
    shut();
    if (next && next.name && !x) next = null;
    T.open = next;
    if (next && (next.kind === "fill" || next.kind === "remove")) next.at = sentAt(x);
    if (next && next.kind === "fill") {
      const s = standing(x.entry);
      next.form = form($("#slForm", H.pane), { hours: s.held ? s.held.hours : { two: false, week: {}, dates: {} }, two: H.data.two, term: H.data.terms.find(q => q.id === cur()), name: x.name, button: "Save", onChange() { hush(); paint(); } });
    }
    settle(); paint();
    if (!next) { if (was) focusLine(was); return; }
    const el = $(next.foot === "back" ? '[data-sl="note"]' : next.kind === "ask" ? '[data-sl="find"]' : "#slTitle", H.pane);
    if (el) el.focus({ preventScroll: true });
    (next.foot === "back" && el ? el : $("#slPanel", H.pane)).scrollIntoView({ block: "nearest" });
  }

  function focusLine(p) {   /* back to where it was opened from, when nothing has the focus */
    const own = [...H.pane.querySelectorAll("button[data-sl]")].filter(b => (p.name ? b.dataset.name === p.name : b.dataset.sl === `${p.kind}-box`));
    const a = document.activeElement, el = own[0] || $("#shHead", H.pane);
    if (!a || a === document.body) el.focus({ preventScroll: true });
  }

  function show(next) {   /* asks first when something typed would be lost */
    if (!unsent()) { place(next); return; }
    T.leave = { next }; paint();
    const b = $('[data-sl="stay"]', H.pane) || $('#slFoot [data-sl="leave"]', H.pane);
    if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: "nearest" }); }
  }

  function settle() {   /* what is open, held against the list as it is now: the hours shown and the stamp that is posted always come from the same line */
    const p = T.open, x = p && rowFor(p.name), because = text => { if (!T.msg || T.msg.seen) T.msg = { text, bad: true, seen: true }; };   /* a step just done, or refused, says it already */
    if (!p) return;
    if (p.kind === "ask") { const can = new Set(offered().map(q => q.name)); for (const n of p.picked) if (!can.has(n)) p.picked.delete(n); }
    if (p.name && !x) {
      if (unsent()) return;
      because(`${p.name} is not on the list any more.`);
      const m = T.msg; shut(); T.msg = Object.assign(m, { list: true });
      return;
    }
    if (p.kind !== "see") return;
    const at = live(x) ? x.entry.sent.at : "", of = at ? `sent ${at}` : inForce(x) ? `confirmed ${x.entry.confirmed.at}` : "", was = p.of;
    if (p.at && p.at !== at) because(at ? "These hours have changed since you opened them. Check them again." : "These hours are not waiting for you any more.");
    if (!at && !p.note.trim()) p.foot = "confirm";
    p.at = at; p.of = of;
    if (of && (was !== of || (!p.look && !p.err && !p.reading))) look();
  }

  async function look(keep) {   /* what the hours shown change and leave out; Confirm waits for it. keep: the last answer stays on the page meanwhile */
    const p = T.open, seq = ++p.seq, x = rowFor(p.name);
    Object.assign(p, { look: keep ? p.look : null, err: null, reading: true }); paint();
    const r = await post("look", Object.assign({ term: cur(), name: p.name }, inForce(x) ? { hours: x.entry.confirmed.hours } : {}));
    if (T.open !== p || seq !== p.seq) return;
    p.reading = false; p.look = null;
    if (r.ok) p.look = r.data; else p.err = { text: r.error, bad: true, status: r.status };
    paint();
    if (!H.busy && (r.status === 400 || r.status === 403)) load(cur());
  }

  async function needed(b) {   /* Ask for relief anyway on a lesson that has none because the teacher is there, whoever's request it is in; then the lines are read again */
    const p = T.open, x = p.look.shared[Number(b.dataset.v)];
    H.seq++; H.busy = "needed"; T.msg = null; paint();
    const r = await R.api(`/api/relief/absences/${encodeURIComponent(x.id)}/lessons/${encodeURIComponent(x.key)}/needed`, R.json("POST", {}));
    H.busy = "";
    T.msg = r.ok ? { text: `Relief asked for: ${RF.title(x)} on ${day(x.date)}, for ${x.absent}.`, bad: false } : { text: r.error, bad: true, status: r.status };
    if (r.ok || [400, 403, 404].includes(r.status)) await look(true); else paint();
    if (T.open === p) focusOn(...(r.ok ? [] : [`[data-sl="needed"][data-v="${b.dataset.v}"]`]), '[data-sl="needed"]', "#slTitle");
  }

  function seeHTML(p, x) {
    const e = x.entry, c = e.confirmed, held = standing(e).held, lead = [];
    if (e.sent) lead.push(`${e.sent.by === x.name ? "Sent" : `Filled in by ${e.sent.by}`} on ${day(e.sent.at)}.`); else if (c) lead.push(`Confirmed by ${c.by} on ${day(c.at)}. These hours apply.`);
    if (e.back) lead.push(`Sent back by ${e.back.by} on ${day(e.back.at)}: “${e.back.note}”`); else if (e.opened) lead.push(`Opened for changes on ${day(e.opened.at)}.`);
    return `<p>${esc(lead.join(" "))}</p>${held ? hoursRead(held.hours) : ""}${p.of ? lookHTML(p, c, live(x)) : ""}`;
  }

  function lookHTML(p, c, waits) {   /* waits: they are to be confirmed; else they are in force */
    if (p.err) return `<p>${say(p.err)} ${sl("look", "Try again")}</p>`;
    if (!p.look) return `<p class="muted">Reading what these hours ${waits ? "change" : "leave out"}…</p>`;
    const l = p.look, STATE = { waiting: "waiting for you", approved: "approved", acknowledged: "acknowledged", change: "asked to change" };
    const lesson = more => (x, i) => `<li>${esc(`${day(x.date)}, ${x.periods}${x.time ? `, ${x.time}` : ""}: ${RF.title(x)}, for ${x.absent}`)}${x.new_pick || STATE[x.state] ? ` <span class="muted">(${x.new_pick ? "new pick, waiting for you" : STATE[x.state]})</span>` : ""}
      ${more ? more(x, i) : ""}${sl("request", "Open the request", "linkish", ` data-id="${esc(x.id)}" aria-label="${esc(`Open the request of ${x.absent}, ${day(x.date)}`)}"`)}</li>`;
    const anyway = (x, i) => `${sl("needed", "Ask for relief anyway", "small", ` data-v="${i}" aria-label="${esc(`Ask for relief anyway: ${RF.title(x)}, ${day(x.date)}, for ${x.absent}`)}"`)} `;
    return `${waits ? `<h3>What changes from ${c ? "the hours in force" : "school hours"}</h3>${listHTML(l.changes.map(x => `<li>${esc(`${x.day}: was ${x.was}, now ${x.now}`)}</li>`))}` : ""}
      <h3>Lessons these hours leave out</h3>${listHTML(l.lessons.map(x => `<li>${esc(x)}</li>`))}${l.lessons.length ? `<p class="small muted">The lessons stay with the teacher.</p>` : ""}
      <h3>Reliefs these hours leave out</h3>${listHTML(l.reliefs.map(lesson()))}${l.reliefs.length ? `<p class="small muted">${waits ? "After you confirm, one" : "One"} waiting for you, a new pick too, is picked again. One approved stays with them until you change it on Today's Relief Assignments.</p>` : ""}
      <h3>Lessons with no relief because they are there</h3>${listHTML(l.shared.map(lesson(anyway)))}${l.shared.length ? `<p class="small muted">By these hours they are not in school then. Press Ask for relief anyway if the lesson needs relief: it is then on Today's Relief Assignments.${waits ? " After you confirm, See the hours shows these again." : ""}</p>` : ""}`;
  }

  const tick = (name, more) => `<label class="sl-tick"><input type="checkbox" data-sl="tick" data-name="${esc(name)}"> <span>${esc(name)}${more ? ` <span class="small muted">${esc(more)}</span>` : ""}</span></label>`;
  function askHTML(p) {
    const words = p.find.trim().toLowerCase().split(/\s+/).filter(Boolean), all = offered(), fit = all.filter(x => words.every(w => [x.name].concat(x.depts || []).join(" ").toLowerCase().includes(w)));
    return fit.length ? `<div class="sl-ticks">${fit.map(x => tick(x.name, (x.depts || []).join(", "))).join("")}</div>` : `<p class="muted">${all.length ? `No teacher matches “${esc(p.find.trim())}”.` : "Everyone on the timetable has been asked."}</p>`;
  }

  const sentAt = x => (x.entry.sent ? x.entry.sent.at : null);   /* the stamp of the sent hours; null: none */
  const cameIn = (e, sent, none) => (e.sent ? `<p class="notice">Hours have come in since you opened this. ${sent}</p>${hoursRead(e.sent.hours)}`   /* shown, since a step here replaces or removes only sent hours that were */
    : `<p class="notice">${e.confirmed ? "The hours sent have been confirmed since you opened this." : "The hours sent have been taken off since you opened this."} ${none}</p>`);

  /* the parts of the panel: its title, what it says, its ticks, and its buttons */
  function parts(p) {
    const x = rowFor(p.name), busy = act => H.busy === act, back = sl("close", "Close");
    if (stuck(p)) return [p.name, "", "", `<p class="notice">${esc(`What you typed cannot be sent now${p.kind === "see" ? `: “${p.note.trim()}”` : "."}`)}</p>${sl("leave", "Leave what I typed")}`];
    switch (p.kind) {
      case "see": return [`${p.name}'s hours`, seeHTML(p, x), "", !live(x) ? `<div class="bar">${back}</div>`
        : p.foot === "back" ? `<div class="ab-ask"><label for="slNote">What should they change? The teacher reads this.</label>
          <input id="slNote" data-sl="note" maxlength="300" autocomplete="off">${sl("back-go", "Send back", "primary")}${sl("back-off", "Back")}</div>`
        : `<div class="bar"><b>Has the HOD verified these hours?</b>${sl("confirm-go", busy("confirm") ? "Confirming…" : "Confirm", "primary")}
          ${sl("back", "Send back", "", ` data-name="${esc(p.name)}"`)}${back}</div>`];
      case "fill": return [`Fill in for ${p.name}`, `<p>What you save waits for Confirm like any other, so that the HOD can verify it first.</p>
        ${sentAt(x) !== p.at ? cameIn(x.entry, "What you save takes their place.", "What you save waits for Confirm.") : ""}`, "",
        `<div class="bar">${sl("fill-go", busy("send") ? "Saving…" : "Save", "primary")}${back}</div>`];
      case "remove": return [`Remove ${p.name}`, `<p>${esc(`Take ${p.name} off the list for ${termName(cur())}? `)}${esc(standing(x.entry).held ? "Their hours for the term go too, and school hours apply again." : "School hours apply.")}</p>${sentAt(x) !== p.at ? cameIn(x.entry, "They go too.", x.entry.confirmed ? "They go too." : "") : ""}`, "",
        `<div class="bar">${sl("remove-go", "Take them off", "danger")}${sl("close", "Keep them on the list")}</div>`];
      case "ask": { const n = p.picked.size, every = everyone().length ? `<p>${sl("every", `Every ${H.data.fat_role}`)}</p>` : ""; return [`Ask for hours for ${termName(cur())}`, `${every}<label for="slFind">Find a teacher: a name or a department</label> <input type="search" id="slFind" data-sl="find" autocomplete="off">`, askHTML(p),
        `${n ? `<p class="small">${esc(`Ticked: ${[...p.picked].join(", ")}`)}</p>` : ""}<div class="bar">${sl("ask-go", n ? `Ask ${R.plural(n, "teacher")}` : "Ask", "primary")}${sl("close", "Back")}</div>`]; }
      default: { const list = reported(); return ["The report for HODs", `<p>One PDF of the teachers ticked, each department on its own pages. The app does not send it: send it to the HODs yourself.</p>`,
        list.length ? `<div class="sl-ticks">${list.map(q => tick(q.name, live(q) ? "waiting" : `confirmed ${short(q.entry.confirmed.at)}`)).join("")}</div>` : `<p class="muted">No hours are waiting or confirmed yet.</p>`,
        `<div class="bar"><label for="slDept">Department</label><select id="slDept" data-sl="dept"><option value="">All departments</option>
          ${deptsOf(ticked(p)).map(d => `<option value="${esc(d)}">${esc(d)}</option>`).join("")}</select>${sl("report-go", busy("report.pdf") ? "Making the file…" : "Download the PDF", "primary")}${back}</div>`]; }
    }
  }

  function paintTeam() {
    const d = H.data, on = isTeam(d), p = on ? T.open : null, m = on ? T.msg : null, list = on ? [...d.list].sort((a, b) => asks(b) - asks(a)) : [];
    put("slTop", !on ? "" : `<h3>Teachers asked</h3>${!d.term ? `<p class="muted">Add the term in Relief settings first.</p>` : list.length ? "" : `<p class="muted">Nobody has been asked for their hours here yet.</p>`}`);
    put("slSay", m && (m.list || !p) ? say(m) : "");
    put("slList", list.length ? `<div role="list">${list.map(lineHTML).join("")}</div>` : "");
    put("slActs", on && d.term ? `${sl("ask-box", "+ Ask a teacher")}${list.length ? sl("report-box", "Download the report for HODs") : ""}` : "");
    $("#slPanel", H.pane).hidden = !p;
    if (p && p.kind === "report" && !deptsOf(ticked(p)).includes(p.dept)) p.dept = "";
    const [title, body, ticks, foot] = p ? parts(p) : ["", "", "", ""];
    put("slHead", title ? `<h3 id="slTitle" tabindex="-1">${esc(title)}</h3>` : "");
    if (put("slBody", body) && $("#slFind", H.pane)) $("#slFind", H.pane).value = p.find;
    $("#slForm", H.pane).hidden = !p || p.kind !== "fill";
    put("slTicks", ticks);
    for (const b of H.pane.querySelectorAll('[data-sl="tick"]')) b.checked = p.kind === "ask" ? p.picked.has(b.dataset.name) : isTicked(p, rowFor(b.dataset.name));
    if (put("slFoot", foot) && $("#slNote", H.pane)) $("#slNote", H.pane).value = p.note;
    if ($("#slDept", H.pane)) $("#slDept", H.pane).value = p.dept;
    const left = p && (p.kind === "ask" ? "The teachers you ticked have not been asked." : `What you typed for ${p.name} has not been sent.`);
    put("slLeave", p && T.leave && !stuck(p) ? `<div class="ab-ask" role="group" aria-label="Leave what you typed?"><span class="q">${esc(left)}</span>${sl("leave", "Leave it")}${sl("stay", "Stay")}</div>` : "");
    put("slPSay", p && m && !m.list ? say(m) : "");
    const off = { "confirm-go": () => !p.look || p.reading, needed: () => p.reading, "fill-go": () => p.form.reading(), "ask-go": () => !p.picked.size, "report-go": () => !ticked(p).length };
    for (const b of H.pane.querySelectorAll('button[data-sl],select[data-sl],[data-sl="tick"]')) b.disabled = !!H.busy || !!(off[b.dataset.sl] && off[b.dataset.sl]());
    for (const el of H.pane.querySelectorAll('[data-sl="note"],[data-sl="find"]')) el.readOnly = !!H.busy;
  }

  /* ---------------------------------------------------------------- the team's steps */
  const hush = () => { if (!H.busy && T.msg && T.msg.bad) T.msg = null; };   /* what was refused is being put right */
  const wrong = text => { T.msg = { text, bad: true }; paint(); };

  function teamStep(path, body, said, close) {   /* close: what is open is done with, once it is saved */
    const line = body.name ? { name: body.name } : { kind: "ask" }, p = T.open;
    return step(path, body, said, {
      form: () => (close && p ? p.form : null), say: m => { T.msg = Object.assign(m, { list: !close || !m.bad }); },
      done() { if (close && T.open === p) place(null); }, focus: ok => (ok || !close ? focusLine(line) : focusOn("#slNote", "#slFoot button")),
    });
  }

  async function report() {
    const p = T.open;
    H.busy = "report.pdf"; T.msg = null; paint();
    const m = await save("report.pdf", Object.assign({ term: cur(), names: ticked(p) }, p.dept ? { dept: p.dept } : {}), "scheduled hours.pdf");
    H.busy = ""; T.msg = m; paint(); focusOn('[data-sl="report-go"]');
    if (m && (m.status === 400 || m.status === 403)) await load(cur());
  }

  function sendBack() {
    const p = T.open, note = p.note.trim();
    if (!note) { wrong("Say what to change."); $("#slNote", H.pane).focus(); return; }
    teamStep("send-back", { name: p.name, sent_at: p.at, note }, `Sent back to ${p.name}.`, true);
  }

  function fillIn() {
    const p = T.open, no = p.form.why();
    if (no) { wrong(no); return; }
    teamStep("send", { name: p.name, hours: p.form.hours(), sent_at: sentAt(rowFor(p.name)) }, `${p.name}'s hours are saved. They wait for Confirm.`, true);
  }

  function teamClick(b) {
    const p = T.open, name = b.dataset.name, here = p && p.kind === "see" && p.name === name;
    switch (b.dataset.sl) {
      case "see": case "confirm": show(see(name, "confirm")); return;
      case "back":
        if (!here || unsent()) { show(see(name, "back")); return; }
        p.foot = "back"; T.msg = null; paint(); if ($("#slNote", H.pane)) $("#slNote", H.pane).focus(); return;
      case "open": teamStep("open", { name }, `${name} can change their hours now.`); return;
      case "keep": teamStep("keep", { name }, `${name}'s hours stay as they are.`); return;
      case "fill": show({ kind: "fill", name }); return;
      case "remove": show({ kind: "remove", name }); return;
      case "ask-box": show({ kind: "ask", picked: new Set(), find: "" }); return;
      case "report-box": show({ kind: "report", ticks: new Map(), dept: "" }); return;
      case "close": show(null); return;
      case "back-off": show(see(p.name, "confirm")); return;
      case "leave": place(T.leave ? T.leave.next : null); return;
      case "stay": T.leave = null; paint(); focusOn("#slNote", "#slFind", "#slTitle"); return;
      case "look": look(); return;
      case "needed": needed(b); return;
      case "request": R.showRequest(b.dataset.id); return;
      case "every": hush(); everyone().forEach(x => p.picked.add(x.name)); paint(); return;
      case "confirm-go": teamStep("confirm", { name: p.name, sent_at: p.at }, `${p.name}'s hours are confirmed.`, true); return;
      case "back-go": sendBack(); return;
      case "fill-go": fillIn(); return;
      case "remove-go": teamStep("remove", { name: p.name, sent_at: sentAt(rowFor(p.name)) }, `${p.name} is off the list.`, true); return;
      case "ask-go": teamStep("ask", { names: [...p.picked] }, `Asked ${R.plural(p.picked.size, "teacher")}.`, true); return;
      case "report-go": report(); return;
    }
  }

  function teamTyped(el) {   /* a tick, a choice or a box of the panel */
    const p = T.open;
    if (!p || H.busy) return;
    hush();
    if (el.dataset.sl === "note") p.note = el.value;
    if (el.dataset.sl === "find") p.find = el.value;
    if (el.dataset.sl === "dept") p.dept = el.value;
    if (el.dataset.sl === "tick") { const n = el.dataset.name; if (p.kind === "report") p.ticks.set(n, el.checked); else if (el.checked) p.picked.add(n); else p.picked.delete(n); }
    paint();
  }

  /* ================================================================ events */
  function onClick(e) {
    const b = e.target.closest("button[data-ho],button[data-sl]");
    if (!b || b.disabled) return;
    if (b.dataset.sl) { teamClick(b); return; }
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
    if (e.target.dataset.sl) { teamTyped(e.target); return; }
    if (e.target.dataset.ho !== "term") return;
    const id = e.target.value;
    if (H.busy || dirty()) { H.leave = !H.busy && id !== cur() ? id : null; paint(); return; }   /* paint puts the choice back */
    openTerm(id);
  }

  function onKey(e) {
    if (e.target.dataset.sl === "note" && !H.busy) {
      if (e.key === "Enter") { e.preventDefault(); sendBack(); }
      if (e.key === "Escape") { e.preventDefault(); show(see(T.open.name, "confirm")); }
      return;
    }
    if (e.target.dataset.ho !== "note" || H.busy) return;
    if (e.key === "Enter") { e.preventDefault(); askChange(); }
    if (e.key === "Escape") { e.preventDefault(); asking(false); }
  }

  R.tab("hours", {
    init(pane) {
      H.pane = pane;
      pane.innerHTML = `<div class="card sh"><div class="ab-top"><h2 id="shHead" tabindex="-1">Scheduled hours</h2><div id="shTerm"></div></div><div id="shLeave"></div><div id="shErr"></div><div id="shState" class="sh-note"></div>
        <div id="shForm"></div><div id="shRead" class="sh-note"></div><div id="shAct"></div><div id="shSay" class="bar" aria-live="polite"></div>
        <div id="slTop"></div><div id="slSay" class="sh-note" aria-live="polite"></div><div id="slList"></div><div id="slActs" class="bar"></div>
        <div id="slPanel" class="sl-panel" hidden><div id="slHead"></div><div id="slBody" class="sh-note"></div><div id="slForm"></div><div id="slTicks"></div><div id="slFoot"></div><div id="slLeave"></div><div id="slPSay" class="bar" aria-live="polite"></div></div></div>`;
      pane.addEventListener("click", onClick);
      pane.addEventListener("change", onChange);
      pane.addEventListener("input", e => { if (e.target.dataset.sl === "note" || e.target.dataset.sl === "find") { teamTyped(e.target); return; } if (e.target.dataset.ho !== "note") return; H.note = e.target.value; if (H.msg && !H.busy) { H.msg = null; paint(); } });
      pane.addEventListener("keydown", onKey);
      paint(); load("");
    },
    shown() {
      if (H.busy) return;
      if (H.msg && !H.msg.bad) H.msg = null;
      if (T.msg && !T.msg.bad) T.msg = null;
      if (T.open && T.open.kind === "see") Object.assign(T.open, { look: null, err: null, reading: false, seq: T.open.seq + 1 });   /* asked again after the reading: a relief may have been changed meanwhile */
      paint();
      load(cur());
    },
    dirty,
  });
})();
