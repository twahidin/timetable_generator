/* What publishing shows, as HTML text: the draft about to be published (its critical mistakes, warnings and changes, and the renamed teachers)
   and what is published now with its downloads and codes. Plain functions over what the server gives, no page access, so they run under Node
   (tests/publishview.test.js). In a page, static/draft.js and static/renames.js come before it. */
var PublishView = (function (Draft, Renames) {
  "use strict";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function draftHead(j) { return `<h3 style="margin-top:14px">${esc(j.school)} · ${esc(j.timetable)}</h3><p class="muted small">${j.lessons} lessons · ${j.classes} classes · ${j.teachers} teachers · ${j.students} students</p>`; }
  function warnHead(w) {   // a warning's first lines, the same on step 8 and where it is published: its critical kind (unless the sentence starts with it), the sentence, then strength, the two sides and where
    const side = Draft.sideText(w), where = Draft.whereText(w).map(x => ` · ${esc(x)}`).join(""), kind = w.crit ? Draft.critWord(w.crit) : "";
    return `<div class="wt">${kind && String(w.text || "").indexOf(kind + ":") !== 0 ? `<span class="chip pbmark">${esc(kind)}</span>` : ""}${esc(w.text)}</div><div class="muted small">${esc(w.strength)}${side ? ` · ${esc(side)}` : ""}${where}</div>`;
  }
  const fixList = (fl, newest) => `<ol class="fxlist"${newest ? " reversed" : ""}>${(newest ? Draft.batches(fl).reverse() : Draft.batches(fl)).map(b => `<li>${b.items.map(x => `<div>${esc(x.text)}</div>`).join("")}<span class="muted small">${esc(b.items[b.items.length - 1].at)}</span></li>`).join("")}</ol>`;
  const otherSchool = j => j.other_school ? `<p class="issue">This timetable is for <b>${esc(j.file_school)}</b>, but the setup saved in the app is for <b>${esc(j.school)}</b>. Check it is the right file.</p>` : "";
  /* which configuration (the workbook's id) the timetable was made from, against the setup's version now */
  function configLine(j, link) {
    const id = esc(j.config_id), now = esc(j.setup_version);
    return { same: `<p class="okmsg">Made from this configuration (${id}).</p>`,
      older: `<p class="issue">Made from configuration ${id}; the setup is now ${now}. Changes since then are not in this timetable.${link && j.refit ? ` <button class="rflink" id="rfCfg" data-rfopen="cfg">Re-fit to the setup</button>` : ""}</p>`,
      unsaved: `<p class="issue">Made from a workbook that was downloaded with unsaved changes (${id}), so it may not match the setup saved here (${now}).</p>`,
      unknown: `<p class="muted small">The timetable does not say which configuration it was made from (an older workbook).</p>`,
      newer: `<p class="issue">The timetable's configuration ${id} is newer than this setup's ${now}: it was made from another copy.</p>` }[j.config_state] || "";
  }
  /* the Choices used list that came back (first or second choice for each item on the give-way list), and what is wrong with it */
  function choicesUsedHTML(used, problems, n) {
    if (!used.length && !n) return "";
    const lc = t => t ? t[0].toLowerCase() + t.slice(1) : "", bad = problems.map(x => `<p class="issue">${esc(x)}</p>`).join("");
    if (!used.length) return `<h3 style="margin-top:14px">Choices used</h3><p class="issue">No Choices used list came back. The setup has ${n} second choice${n === 1 ? "" : "s"}; the timetable was checked against the first choices.</p>${bad}`;
    return `<h3 style="margin-top:14px">Choices used</h3><ul class="fitlist">${used.map(u => `<li>${esc(u.item)}: ${esc(String(u.used || "").toLowerCase())}${u.how ? `, ${esc(lc(String(u.how)))}` : ""}</li>`).join("")}</ul>${bad}`;
  }
  /* the agent's rule report (one line per typed rule: Met, Partly, Not met and how), and whether it matches the setup's typed rules */
  function ruleReportHTML(report, typed) {
    if (!report.length && !typed) return "";
    const cls = r => ({ Met: "met", Partly: "partly", "Not met": "notmet" }[r.result] || "");
    const note = !report.length ? `<p class="issue">No rule report came back. The setup has ${typed} typed rule${typed === 1 ? "" : "s"}; ask the agent for the Rule report sheet.</p>`
      : typed && report.length !== typed ? `<p class="issue">The setup has ${typed} typed rule${typed === 1 ? "" : "s"}; the report has ${report.length}.</p>` : "";
    const rows = report.map(r => `<tr><td>${esc(r.no ?? "")}</td><td>${esc(r.strength)}</td><td>${esc(r.applies)}</td><td>${esc(r.rule)}</td><td class="${cls(r)}">${esc(r.result || "?")}</td><td>${esc(r.how)}</td></tr>`).join("");
    return `<h3 style="margin-top:14px">Rule report</h3>${note}${report.length ? `<div class="tablewrap" style="max-height:none"><table class="rr"><tr><th>No.</th><th>Must / Prefer</th><th>Applies to</th><th>Rule</th><th>Result</th><th>How</th></tr>${rows}</table></div>` : ""}`;
  }
  const renamedHTML = xs => (Array.isArray(xs) ? xs : []).map(x => `<p class="muted small">${esc(x)}</p>`).join("");   // what followed each renamed teacher, a line each
  function publishedMsg(j) {   // what shows once the draft is published
    return draftHead(j) + `<div class="okmsg">Published. Teachers and students now see this timetable.</div>${renamedHTML(j.renamed)}
      <div class="row" style="margin-top:8px"><a href="/timetable" target="_blank"><button class="primary">Open the timetable</button></a></div>`;
  }

  /* what will be published, read-only: every critical mistake with a way to where it is mended, every other open warning, the fixes, and the
     Publish button (off while a critical mistake remains; the server refuses as well). o = {published: what is published now or null,
     pairs, picks: the renamed teachers and the person's choices, stepBtn(w): a critical line's button, hold: a sentence that keeps Publish
     off too, said when nothing critical or renamed is, now: what is published, as HTML just before the buttons (it takes the place of the
     sentence that says so), after: HTML in place of the buttons} */
  function draftHTML(j, o) {
    const ws = j.warnings || [], crit = Draft.critical(ws), nc = j.critical ?? crit.length, fl = j.fixes || [], pub = o.published, gate = Draft.gateText(nc, ws);
    const rg = Renames.gate(o.pairs, o.picks), why = nc ? gate : rg || o.hold;   // the renamed teachers' gate, after the critical one
    const row = (w, show) => `<li class="warn ${w.strength === "Prefer" ? "prefer" : ""}">${warnHead(w)}
        ${show ? `<div class="row warnbtns">${o.stepBtn(w)}</div>` : ""}</li>`;
    const groups = Draft.group(ws.filter(w => !w.crit), "open"), nw = groups.reduce((a, k) => a + k.groups.reduce((b, g) => b + g.items.length, 0), 0);
    const kinds = groups.map(k => { const m = k.groups.reduce((a, g) => a + g.items.length, 0);
      return `<details ${m > 20 ? "" : "open"} class="warnkind"><summary class="sev">${esc(k.title)} · ${m}</summary>${k.groups.map(g => `<h4>${esc(g.name)}</h4><ul class="warnlist">${g.items.map(w => row(w, false)).join("")}</ul>`).join("")}</details>`; }).join("");
    return draftHead(j) + otherSchool(j) + configLine(j)
      + `<h3 class="sev ${nc ? "crit" : ""}" style="margin-top:14px">Critical mistakes · ${nc}</h3>`
      + (nc ? `<ul class="warnlist">${crit.map(w => row(w, true)).join("")}</ul>` : `<p class="okmsg">Nothing critical.</p>`)
      + `<h3 class="sev">Warnings · ${nw}</h3>` + (kinds || `<p class="muted small">No open warnings.</p>`)
      + `<h3 class="sev">Changes made in the app · ${fl.length}</h3>` + (fl.length ? fixList(fl) : `<p class="muted small">No fixes have been made in the app.</p>`)
      + (nc ? `<p class="issue crit" style="margin-top:12px">${esc(gate)}</p>`
          : o.now ? "" : `<p class="muted small" style="margin-top:12px">${pub ? `Publishing replaces the timetable published ${esc(pub.at)}${pub.source ? ` (from ${esc(pub.source)})` : ""}.` : "Nothing is published yet."}</p>`)
      + Renames.card(o.pairs, o.picks, esc) + (rg ? `<p class="issue crit" style="margin-top:12px" id="pbRenames">${esc(rg)}</p>` : "")
      + (!why || nc || rg ? "" : `<p class="issue" style="margin-top:12px" id="pbHold">${esc(why)}</p>`)
      + (o.now || "") + (o.after || `<div class="row"><button class="primary" id="pbPublish"${why ? ` disabled title="${esc(why)}"` : ""}>Publish this timetable</button><a href="/draft/preview" target="_blank" rel="noopener" title="Opens in a new tab: the timetable as teachers and students would see it, from the draft as it is now. Nothing is published."><button>Preview as it will be published</button></a></div>`);
  }

  /* what teachers and students see now, the downloads and the codes. p: /api/status's published, or null; o = {status, filesBehind: the files
     are behind a student change, typed, choices: the setup's typed rules and valid second choices, counted} */
  function publishedHTML(p, o) {
    const st = o.status, f = p ? p.files || {} : {};
    return (p ? `<p class="${p.ok ? "okmsg" : "issue"}">Published ${esc(p.at)}${p.source ? ` from ${esc(p.source)}` : ""} · ${p.classes} classes · ${p.students} students${p.after ? ` · ${p.after} after school` : ""}</p>${renamedHTML(p.renamed)}
        ${o.filesBehind ? `<p class="muted small">The files to download are being refreshed after a student change.</p>` : ""}
        ${p.config_id ? `<p class="muted small">Made from configuration ${esc(p.config_id)}.</p>` : ""}${p.compared_v ? `<p class="muted small">Checked against the setup at ${esc(p.compared_v)}</p>` : ""}${p.compared_v ? ((p.left || []).length || p.open ? `<details><summary>${p.open || p.left.length} warning${(p.open || p.left.length) === 1 ? " was" : "s were"} open when it was published</summary><ul>${(p.left || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : `<p class="muted small">0 warnings were open when it was published</p>`) : ""}${p.compared_v ? ((p.fixes || []).length ? `<details><summary>${p.fixes.length} fix${p.fixes.length === 1 ? "" : "es"} made in the app</summary><ol class="fxlist">${p.fixes.map(x => `<li>${esc(x)}</li>`).join("")}</ol></details>` : `<p class="muted small">No fixes were made in the app.</p>`) : ""}${ruleReportHTML(p.rule_report || [], o.typed)}${choicesUsedHTML(p.choices_used || [], p.choice_problems || [], o.choices)}
        <h3>Downloads</h3><div class="links"><a href="/files/excel">Excel, every timetable</a><a href="/files/zip">PDFs, one per class, teacher, room and student (zip)</a>${f.html ? `<a href="/files/html" title="One file: open it in any browser. Search, filters, and every class's, teacher's, room's and student's timetable.">Timetable as a web page, works without internet (.html)</a>` : ""}${f.db ? `<a href="/files/db" title="Every lesson, class, teacher and room as a SQLite database, for other systems to import. It also holds the setup, so Make printouts can rebuild everything from it.">Timetable database (.sqlite), for other systems</a>` : ""}
        ${Object.keys(f.books || {}).map(k => `<a href="/files/book/${k}">${k[0].toUpperCase() + k.slice(1)}: all in one PDF</a>`).join("")}</div>
        ${f.html ? `<p class="muted small">The Excel file, the web page and the database also hold the student list and teachers' loads: think before passing them on. The class and teacher PDFs do not.</p>` : ""}
        <h3>Personal student codes</h3>${p.students && !p.personal ? `<p class="issue">Personal codes are off until SECRET_KEY is set in Railway variables: without it, anyone who knows a Student ID could work out that student's code.</p>` : p.students ? `<div class="links"><a href="/api/code-slips.pdf">Code slips to print, by class (PDF)</a><a href="/api/codes.csv">Code list (CSV)</a></div>` : `<p class="muted small">Add students on the Students step to give each one a personal code.</p>`}`
      : `<p class="muted">Nothing published yet. Teachers and students see a "not published yet" page.</p>`) +
      `<h3>Access codes</h3><ul class="codes">${[["committee", "Committee"], ["teacher", "Teachers"], ["student", "Students"]].map(([k, t]) => `<li>${t}: ${st.codes && st.codes[k] ? "set" : "<b>not set</b>"}</li>`).join("")}<li>Department heads: ${st.codes && st.codes.head ? "set" : "not set (no heads' sign-in)"}</li></ul>
      ${(st.code_problems || []).map(x => `<p class="issue">${esc(x)}</p>`).join("")}${st.volume ? "" : `<p class="issue">No Railway volume: the published timetable will be lost on the next deploy. Add a volume (see README).</p>`}`;
  }

  /* ---- the terms a timetable covers. terms: the saved ones, [{name, start, end}] with ISO dates; today: an ISO date, the server's */
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const dayOf = iso => { const [y, m, d] = iso.split("-").map(Number); return { y, text: `${d} ${MONTHS[m - 1]}` }; };
  const fullDay = iso => { const d = dayOf(iso); return `${d.text} ${d.y}`; };
  const daysTo = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);

  /* {names, line, warn}: the terms that have not ended, in date order, and what to say when no later term is there: with no term running, or
     from four weeks before the running one ends */
  function covers(terms, today) {
    const all = (terms || []).filter(t => t.start && t.end).sort((a, b) => a.start < b.start ? -1 : a.start > b.start ? 1 : 0), left = all.filter(t => t.end >= today);
    const span = t => `${dayOf(t.start).y === dayOf(t.end).y ? dayOf(t.start).text : fullDay(t.start)} to ${fullDay(t.end)}`;
    const last = all.reduce((m, t) => t.end > m ? t.end : m, ""), now = left.filter(t => t.start <= today), next = left.some(t => t.start > today);
    const ends = now.reduce((m, t) => t.end > m ? t.end : m, "");
    return { names: left.map(t => t.name), line: left.length ? `Covers: ${left.map(t => `${t.name}, ${span(t)}`).join("; ")}` : "Covers no dates yet.",
      warn: !all.length ? "No terms yet. Dates are not school days until you add one."
        : !next && (!ends || daysTo(today, ends) <= 28) ? `No term after ${fullDay(last)}. Later dates are not school days until you add one.` : "" };
  }

  function sure(names) {   /* the question before a publish */
    const list = names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names[0];
    return `Publish this timetable? Teachers and students will see it straight away, in place of what they see now.${names.length ? ` It covers ${list}.` : ""}`;
  }

  return { esc, covers, sure, draftHead, warnHead, fixList, otherSchool, configLine, choicesUsedHTML, ruleReportHTML, renamedHTML, publishedMsg, draftHTML, publishedHTML };
})(typeof Draft !== "undefined" ? Draft : require("./draft.js"), typeof Renames !== "undefined" ? Renames : require("./renames.js"));
if (typeof module !== "undefined") module.exports = PublishView;
