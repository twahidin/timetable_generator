/* The exam planner's calendar as HTML, and its sums, with nothing of the page in them: Node tests them (tests/exam_board.test.js).
   A view is what GET /api/plan/exams/<id>/board answers (plan/board.py). Every text of the server goes through esc. */
(function (root) {
  "use strict";
  const Time = typeof module !== "undefined" && module.exports ? require("./schooltime.js") : SchoolTime;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const D3 = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], M3 = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  /* a sentence of the server as the school writes it: its times 1.00, its dates Tue 6 Oct */
  const words = s => Time.text(String(s == null ? "" : s).replace(/\b\d{4}-\d\d-\d\d\b/g, iso => { const d = new Date(iso + "T00:00:00Z"); return isNaN(d) ? iso : `${D3[d.getUTCDay()]} ${d.getUTCDate()} ${M3[d.getUTCMonth()]}`; }));
  const say = s => esc(words(s));
  const WORD = { green: "Fits", amber: "Warning", red: "Clash" };
  const WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
  const count = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const timed = p => !!(p.date && p.start);
  const nameOf = p => [p.subject, p.paper].filter(Boolean).join(" ");
  const lasts = m => { const h = Math.floor(m / 60), r = m % 60; return [h ? `${h} h` : "", r ? `${r} min` : ""].filter(Boolean).join(" ") || "0 min"; };
  const find = (view, id) => view.papers.find(p => p.id === id) || null;
  const button = (act, text, more) => `<button type="button" data-eb="${act}"${more || ""}>${text}</button>`;
  const link = (view, hash, text, cls) => /^\/exams\/[\w-]+$/.test(view.exam.link || "") ? `<a${cls ? ` class="${cls}"` : ""} href="${esc(view.exam.link)}${hash}">${text}</a>` : "";

  /* a paper as a card. where: "tray" for one with no place on the calendar, whose level is not said by its column */
  function cardHTML(p, picked, where, why) {
    const cls = ["eb-p", p.suggested ? "s" : "", p.colour || "", picked === p.id ? "on" : ""].filter(Boolean).join(" ");
    const facts = [timed(p) && p.end ? `${Time.text(p.start)} to ${Time.text(p.end)}` : lasts(p.minutes), p.suggested ? "suggested" : "", p.makeup ? "make-up" : "", p.together ? "sits together" : ""].filter(Boolean).join(" · ");
    const reason = p.why ? `${WORD[p.colour] || ""}: ${p.why}` : why || "";
    return `<button type="button" class="${cls}" data-p="${esc(p.id)}" data-k="p ${esc(p.id)}" aria-pressed="${picked === p.id}"><b>${esc(where === "tray" ? p.label : nameOf(p))}</b><span>${esc(facts)}</span>${reason ? `<em>${say(reason)}</em>` : ""}</button>`;
  }
  const rough = p => p.rough ? `${p.rough}.` : "";       /* "The document says Tue 6 Oct, 8.00", while its time may move */
  const waits = (view, id) => { const w = (view.waiting || {})[id]; return w ? [w.why, w.help].filter(Boolean).join(" ") : ""; };

  /* the rows a paper may be put in: every start of every school day of the exam its level sits */
  function targets(view, p) {
    return view.days.filter(d => d.school && !d.outside && (p.makeup || d.levels.includes(p.level))).flatMap(d => d.starts.map(s => ({ date: d.date, start: s, nice: d.nice })));
  }

  function spotHTML(p, t, spots) {
    const s = (spots || []).find(x => x.date === t.date && x.start === t.start), word = s ? WORD[s.colour] || "" : "Put it here", why = s && s.why ? s.why : "";
    const said = `${p.label}, ${t.nice}, ${Time.text(t.start)}: ${word}${why ? `. ${words(why)}` : ""}`;
    return `<button type="button" class="spot ${s ? esc(s.colour) : "wait"}" data-spot="${esc(t.date)}|${esc(t.start)}" data-k="s ${esc(t.date)}|${esc(t.start)}" aria-label="${esc(said)}"><b>${word}</b>${why ? `<span>${say(why)}</span>` : ""}</button>`;
  }

  /* the calendar. picked: the id of the chosen card, or null; spots: its places' colours, or null while they are on their way.
     The places are drawn only when picked may be moved: the page passes null otherwise */
  function gridHTML(view, picked, spots, still) {
    const levels = view.levels, mine = picked && !still ? find(view, picked) : null, to = mine ? targets(view, mine) : [];
    if (!view.days.length) return "";
    const cell = (d, start, level) => {
      const here = view.papers.filter(p => p.date === d.date && p.level === level && (start ? p.start === start : !p.start));
      const t = start && mine && mine.level === level && !here.some(p => p.id === mine.id) ? to.find(x => x.date === d.date && x.start === start) : null;
      return `<td${d.levels.includes(level) ? "" : ` class="off"`} data-date="${esc(d.date)}"${start ? ` data-start="${esc(start)}"` : ""} data-level="${esc(level)}">${here.map(p => cardHTML(p, picked, "", start ? "" : waits(view, p.id))).join("")}${t ? spotHTML(mine, t, spots) : ""}</td>`;
    };
    const rows = view.days.map(d => {
      const loose = view.papers.some(p => p.date === d.date && !p.start), when = d.starts.map(s => [s, esc(Time.text(s))]).concat(loose ? [["", "No start yet"]] : []);
      const head = `${esc(d.nice)}${d.outside ? `<small>after the exam</small>` : d.whole ? "" : `<small>${esc(Time.text(d.window[0]))} to ${esc(Time.text(d.window[1]))}</small>`}`;
      if (!d.school && !when.length) return `<tr class="day none"><th scope="row">${head}</th><td colspan="${levels.length + 1}">No school</td></tr>`;
      if (!when.length) return `<tr class="day"><th scope="row">${head}</th><td class="t">No start times yet</td>${levels.map(l => cell(d, "", l)).join("")}</tr>`;
      return when.map(([s, text], i) => `<tr${i ? "" : ` class="day"`}>${i ? "" : `<th scope="row" rowspan="${when.length}">${head}</th>`}<td class="t">${text}</td>${levels.map(l => cell(d, s, l)).join("")}</tr>`).join("");
    }).join("");
    return `<table class="eb-cal"><thead><tr><th scope="col" class="d">Day</th><th scope="col" class="t">Start</th>${levels.map(l => `<th scope="col">${esc(l)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
  }

  /* the papers with neither a date nor a start, level by level */
  function waitingHTML(view, picked, off) {
    if (!view.papers.length) return `<div class="eb-tray"><h2>No papers yet</h2>${view.can.change ? `<div class="eb-row">${button("fill", "Fill from the subjects", ` class="primary"${off ? " disabled" : ""}`)}${link(view, "#papers", "Upload or paste a list")}</div><p class="muted">Fill adds one paper for every subject. Change their names and lengths in All details.</p>` : ""}</div>`;
    const left = view.papers.filter(p => !p.date), levels = [...new Set(left.map(p => p.level))];
    if (!left.length) return "";
    return `<div class="eb-tray"><h2>No time yet (${left.length})</h2>${levels.map(l => `<div class="eb-row">${left.filter(p => p.level === l).map(p => cardHTML(p, picked, "tray", [waits(view, p.id), rough(p)].filter(Boolean).join(" "))).join("")}</div>`).join("")}</div>`;
  }

  function checksHTML(view) {
    const e = view.checks.errors, w = view.checks.warnings, list = xs => `<ul>${xs.slice(0, 30).map(x => `<li>${say(x)}</li>`).join("")}${xs.length > 30 ? `<li>and ${xs.length - 30} more</li>` : ""}</ul>`;
    if (!e.length && !w.length) return view.papers.some(timed) ? `<p class="eb-ok">No clashes.</p>` : "";
    return (e.length ? `<details class="eb-no"><summary>${count(e.length, "thing", "things")} to sort out before Make</summary>${list(e)}</details>` : "") + (w.length ? `<details class="eb-hm"><summary>${count(w.length, "warning", "warnings")}: Make still works</summary>${list(w)}</details>` : "");
  }

  /* the bar over the calendar. now: {busy, working, note, bad} */
  function barHTML(view, now) {
    const x = view.exam, can = view.can, off = now.busy || now.working, again = view.draft.state === "done" && view.papers.some(p => p.suggested);
    const acts = can.change ? button("undo", "Undo", ` title="${say(view.undo || "Nothing to undo")}"${view.undo && !off ? "" : " disabled"}`) + (again ? button("another", "Try another", off || !can.draft ? " disabled" : "") : "") + button("draft", "Draft the rest", ` class="primary"${can.draft && !off ? "" : " disabled"}`) : "";
    const says = now.working ? `<p class="eb-say" role="status">Working out the times… ${button("stop", "Stop")}</p>` : now.note ? `<p class="eb-say${now.bad ? " bad" : ""}" role="${now.bad ? "alert" : "status"}">${say(now.note)}</p>` : "";
    const why = !can.change ? can.why_change : can.draft ? "" : can.why_draft;
    return `<div class="eb-bar"><div><h2>${esc(x.name)} <span class="chip">${esc(x.status)}</span></h2><p class="muted">${view.days.length ? `${esc(niceOf(view, x.start))} to ${esc(niceOf(view, x.end))}` : ""}</p></div><div class="eb-acts">${acts}${can.change ? button("make", "Make seats and duties", off || !view.papers.length ? " disabled" : "") : ""}${link(view, "", "All details", "btn")}</div></div>${why ? `<p class="muted eb-why">${say(why)}</p>` : ""}${says}`;
  }

  /* seats and duties, under the bar. came: what came out of the last Make ({lines}), or what stands in the way ({stop, missing}), or null */
  function madeHTML(view, came, off) {
    const m = view.made || {}, near = h => /^\/(?![/\\])[\w/#-]*$/.test(h || ""), list = xs => `<ul>${xs.join("")}</ul>`, card = (title, act, text, body) => `<div class="eb-made"><div class="eb-head"><h2>${title}</h2>${button(act, text, ` class="small"${off && act === "cameout" ? " disabled" : ""}`)}</div>${body}</div>`;
    if (came && came.stop) return card("Before seats and duties", "camehide", "Hide", list(came.missing.map(x => `<li>${say(x.text)}${near(x.link) ? ` <a href="${esc(x.link)}">Open</a>` : ""}</li>`)));
    if (m.state !== "made" && m.state !== "stale") return "";
    const on = [link(view, "#schedule", "Seating plans and duties"), m.state === "made" && view.can.change ? link(view, "#approval", "Send for approval") : ""].filter(Boolean).join(" · ");
    const body = came ? list(came.lines.map(l => `<li>${say(l)}</li>`)) : `<p>${m.state === "made" ? "Seats and duties are made." : `The exam changed since seats and duties were made${view.can.change ? ": press Make again" : ""}.`}</p>`;
    return card("Seats and duties", came ? "camehide" : "cameout", came ? "Hide" : "What came out", `${body}${on ? `<p>${on}</p>` : ""}`);
  }
  const niceOf = (view, iso) => (view.days.find(d => d.date === iso) || { nice: iso }).nice;

  /* what stands beside the calendar: the usual starts, the wishes, what sits together, the papers */
  function sideHTML(view, off) {
    const ro = !view.can.change, dis = off ? " disabled" : "", x = (act, a, what) => ro ? "" : button(act, "✕", ` class="eb-x" data-a="${esc(a)}" aria-label="${esc(what)}"${dis}`);
    const marks = w => [w.none ? "no such paper now" : "", w.broken ? "not kept now" : ""].filter(Boolean).map(t => ` <span class="chip">${t}</span>`).join("");
    return `<h2>Usual start times</h2><div class="eb-row">${view.starts.map(s => `<span class="chip">${esc(Time.text(s))}${x("startout", s, `Take out ${Time.text(s)}`)}</span>`).join("") || `<span class="muted">None yet: papers can only be placed at a start time.</span>`}</div>`
      + (ro ? "" : `<div class="eb-row"><input type="time" id="eb-newstart" aria-label="Another start time"${dis}>${button("startadd", "Add", dis)}</div>`)
      + `<h2>Wishes</h2>${view.wishes.length + view.together.length ? `<ul class="eb-list">${view.wishes.map(w => `<li><span>${say(w.text)}${marks(w)}</span>${x("wishout", w.id, `Take out: ${words(w.text)}`)}</li>`).join("")}${view.together.map(g => `<li><span>${say(g.text)}</span>${x("apart", g.name, `No longer together: ${g.text}`)}</li>`).join("")}</ul>` : `<p class="muted">What the times should keep to, such as Art early in the exam.</p>`}`
      + (ro ? "" : button("wishopen", "Add a wish", dis))
      + `<h2>Papers</h2>${ro ? "" : `<div class="eb-row">${button("fill", "Fill from the subjects", dis)}</div>`}<p class="muted">${[link(view, "#papers", "Change or upload the list of papers"), link(view, "#when", "Set the days")].filter(Boolean).join(" · ")}</p>`;
  }

  /* the chosen card */
  function panelHTML(view, id, off) {
    const p = find(view, id); if (!p) return "";
    const ro = !view.can.change, dis = off ? " disabled" : "", why = p.why ? `${WORD[p.colour] || ""}: ${p.why}` : waits(view, p.id), with_ = p.together ? view.papers.filter(q => q.together === p.together && q.id !== p.id).map(q => q.label) : [];
    const days = view.days.filter(d => d.school && (d.date === p.date || (!d.outside && (p.makeup || d.levels.includes(p.level)))));
    return `<div class="eb-panel"><div class="eb-head"><h2>${esc(p.label)}</h2>${button("letgo", "✕", ` class="eb-x" aria-label="Let go of ${esc(p.label)}"`)}</div><p>${esc([count(p.count, "student", "students"), lasts(p.minutes), p.makeup ? "make-up" : "", p.suggested ? "suggested" : ""].filter(Boolean).join(" · "))}</p>`
      + (why ? `<p class="eb-reason ${esc(p.colour)}">${say(why)}</p>` : "") + (p.rough ? `<p>${say(rough(p))}</p>` : "") + (with_.length ? `<p>Sits with ${esc(with_.join(", "))}: they move together.</p>` : "")
      + (ro ? "" : `<div class="eb-row"><label>Date <select id="eb-date"${dis}><option value="">No date</option>${days.map(d => `<option value="${esc(d.date)}"${d.date === p.date ? " selected" : ""}>${esc(d.nice)}</option>`).join("")}</select></label><label>Start <input type="time" id="eb-start" value="${esc(p.start || "")}"${dis}></label></div>
      <div class="eb-row">${button("putthere", "Put it there", dis)}${p.suggested ? button("agree", "Agreed", ` class="primary"${dis}`) : ""}${p.date || p.start ? button("takeout", "Take out", dis) : ""}${p.together ? button("apart", "No longer together", ` data-a="${esc(p.together)}"${dis}`) : ""}</div><p class="muted">Or press a place on the calendar, or drag the card. Its length is changed in ${link(view, "#papers", "All details") || "All details"}.</p>`) + `</div>`;
  }

  /* ---------------------------------------------------------------- the wish form */
  const KINDS = [["notdays", "Not on some days"], ["onlydays", "Only on some days"], ["before", "Before a date"], ["after", "After a date"], ["early", "Early in the exam"], ["morning", "In the morning"], ["afternoon", "In the afternoon"], ["at", "At one start time"],
    ["from", "At a time or later"], ["sameday", "Not on the same day as"], ["apart", "Days between it and"], ["together", "Sit together"]];
  /* what a wish can be for: each level, subject, subject of a level, and each paper when a subject has more than one */
  function whos(view) {
    const ps = view.papers.filter(p => !p.makeup), out = [], seen = new Set();
    const add = (label, level, subject, paper) => { const k = [level, subject, paper].join("\n"); if (!seen.has(k)) { seen.add(k); out.push({ label, key: JSON.stringify([level, subject, paper]), who: { level, subject, paper } }); } };
    ps.forEach(p => add(p.level, p.level, "", "")); [...new Set(ps.map(p => p.subject))].sort().forEach(s => add(s, "", s, ""));
    ps.forEach(p => add(`${p.level} ${p.subject}`, p.level, p.subject, "")); ps.filter(p => p.paper).forEach(p => add(`${p.level} ${p.subject} ${p.paper}`, p.level, p.subject, p.paper));
    return out;
  }
  /* the one chosen, by its key, which stays the same when papers come or go; the first when nothing was chosen yet */
  const chosen = (all, key) => key === undefined ? all[0] : all.find(x => x.key === key);
  /* the form's values -> {path, body} for its route, or {error} */
  function wishBody(f, view) {
    if (f.kind === "together") return f.ids.length < 2 ? { error: "Tick at least two papers." } : { path: "together", body: { ids: f.ids } };
    const all = whos(view), who = (chosen(all, f.who) || {}).who, other = (chosen(all, f.other) || {}).who; if (!who) return { error: "Say which papers this is for." };
    const w = { kind: f.kind, must: !!f.must, who };
    if (f.kind === "notdays" || f.kind === "onlydays") { if (!f.dates.length && !f.weekdays.length) return { error: "Tick at least one day." }; Object.assign(w, { kind: "days", only: f.kind === "onlydays", dates: f.dates, weekdays: f.weekdays }); }
    else if (f.kind === "before" || f.kind === "after") { if (!f.date) return { error: "Choose a date." }; w.date = f.date; }
    else if (["morning", "afternoon", "at", "from"].includes(f.kind)) { Object.assign(w, { kind: "start", rule: f.kind }); if (f.kind === "at" || f.kind === "from") { if (!f.time) return { error: "Give a time." }; w.time = f.time; } }
    else if (f.kind === "apart" || f.kind === "sameday") {
      if (!other) return { error: "Say which other papers." };
      if (f.kind === "apart" && !(Number.isInteger(f.days) && f.days >= 1 && f.days <= 14)) return { error: "Give a number of days from 1 to 14." };
      Object.assign(w, { kind: "apart", other, days: f.kind === "sameday" ? 0 : f.days });
    }
    return { path: "wishes", body: { add: [w] } };
  }
  /* f: what was chosen so far, {kind, who, other, must, error, ...} */
  function formHTML(view, f, off) {
    const k = f.kind, all = whos(view), dis = off ? " disabled" : "", days = view.days.filter(d => d.school && !d.outside);
    const pick = (id, label, key) => { const at = chosen(all, key); return `<label>${label} <select id="${id}">${at ? "" : `<option value="" selected>Choose</option>`}${all.map(x => `<option value="${esc(x.key)}"${x === at ? " selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>`; };
    const tick = (name, value, label, on) => `<label class="eb-tick"><input type="checkbox" name="${name}" value="${esc(value)}"${on ? " checked" : ""}> ${esc(label)}</label>`;
    const extra = k === "notdays" || k === "onlydays" ? `<div class="eb-ticks">${WEEK.map((w, i) => tick("eb-wd", i, `Every ${w}`, (f.weekdays || []).includes(i))).join("")}${days.map(d => tick("eb-dt", d.date, d.nice, (f.dates || []).includes(d.date))).join("")}</div>`
      : k === "before" || k === "after" ? `<label>Date <select id="eb-wdate">${days.map(d => `<option value="${esc(d.date)}"${d.date === f.date ? " selected" : ""}>${esc(d.nice)}</option>`).join("")}</select></label>`
      : k === "at" || k === "from" ? `<label>Time <input type="time" id="eb-time" value="${esc(f.time || "")}"></label>`
      : k === "sameday" ? pick("eb-other", "Other papers", f.other) : k === "apart" ? pick("eb-other", "Other papers", f.other) + `<label>Whole days between, at least <input type="number" id="eb-days" min="1" max="14" value="${esc(f.days || 1)}"></label>`
      : k === "together" ? `<div class="eb-ticks">${view.papers.map(p => tick("eb-tg", p.id, p.label, (f.ids || []).includes(p.id))).join("")}</div>` : "";
    return `<div class="eb-form"><h2>Add a wish</h2><label>What <select id="eb-kind">${KINDS.map(([v, l]) => `<option value="${v}"${v === k ? " selected" : ""}>${l}</option>`).join("")}</select></label>${k === "together" ? "" : pick("eb-who", "Papers", f.who)}${extra}
      ${k === "together" ? `<p class="muted">Papers that sit together always start at the same time.</p>` : `<label>How strongly <select id="eb-must"><option value="">If possible</option><option value="1"${f.must ? " selected" : ""}>Must</option></select></label>`}
      ${f.error ? `<p class="eb-say bad" role="alert">${say(f.error)}</p>` : ""}<div class="eb-row">${button("wishadd", "Add it", ` class="primary"${dis}`)}${button("wishclose", "Cancel")}</div></div>`;
  }

  const api = { esc, words, WORD, KINDS, find, timed, targets, cardHTML, gridHTML, waitingHTML, checksHTML, barHTML, madeHTML, sideHTML, panelHTML, formHTML, whos, wishBody };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ExamBoardCore = api;
})(globalThis);
