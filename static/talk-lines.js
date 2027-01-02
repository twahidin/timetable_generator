"use strict";
/* The lines of a talk with the AI, for both planners' chats (plan.js, special-chat.js): each kind of line as HTML, its links and what was not
   used of a document, the lines kept in order, and how long to wait before asking again. Every text of the server goes through esc; nothing of
   it is put in as HTML, and a link is a link only when it is one of the app's own ("/..."). No talk is kept here. */
const TalkLines = (function () {
  const BAD_FILE = "Give a PDF, Word or Excel file, or paste the list.";       /* as plan/listread.py and docread.py say it */
  const BIG_PDF = "Give a PDF of at most 20 pages and 5 MB.";
  const MOST_BYTES = 5 * 1024 * 1024;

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

  /* the talk's lines in order by n: a later copy of a line replaces it; full: the reply holds the whole talk */
  function mergeLines(old, incoming, full) {
    const by = new Map();
    if (!full) (old || []).forEach(l => by.set(l.n, l));
    (Array.isArray(incoming) ? incoming : []).forEach(l => { if (l && Number.isInteger(l.n)) by.set(l.n, l); });
    return Array.from(by.values()).sort((a, b) => a.n - b.n);
  }

  /* the lines in the log: only what changed is drawn again, so the log's reader does not say a line twice. drawn: a WeakMap, line -> its HTML */
  function fromHtml(html) { const d = document.createElement("div"); d.innerHTML = html; return d.firstElementChild; }
  function drawLines(log, lines, working, link, drawn) {
    const have = new Map();
    Array.from(log.children).forEach(el => have.set(el.dataset.n, el));
    lines.forEach((l, i) => {
      const html = lineHtml(l, i === lines.length - 1, working, link);
      let el = have.get(String(l.n));
      have.delete(String(l.n));
      if (!el) { el = fromHtml(html); drawn.set(el, html); }
      else if (drawn.get(el) !== html) {
        const nu = fromHtml(html);
        if (el.className !== nu.className) { el.replaceWith(nu); el = nu; }
        else {                                  /* the same line: only its parts that changed (Taken back, quick answers coming or going) */
          const parts = Array.from(nu.children);
          parts.forEach((c, k) => { const old = el.children[k]; if (!old) el.appendChild(c); else if (old.outerHTML !== c.outerHTML) old.replaceWith(c); });
          while (el.children.length > parts.length) el.lastElementChild.remove();
        }
        drawn.set(el, html);
      }
      if (log.children[i] !== el) log.insertBefore(el, log.children[i] || null);
    });
    have.forEach(el => el.remove());
  }

  return { esc, isLocal, linkHtml, readAsTable, notUsedHtml, fileProblem, lineHtml, nextWait, sizeText, mergeLines, drawLines };
})();
if (typeof module !== "undefined") module.exports = TalkLines;
