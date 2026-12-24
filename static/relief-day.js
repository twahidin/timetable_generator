"use strict";
/* Their day: a free teacher's date with this relief marked in it, for the "free then" list (Relief.freeList). The free
   routes answer day = {periods: [{p, start, end}], people: {name: [block]}} (relief/day.py), or null when it could not be
   worked out: everything here is then "". scale: the period marks above the strips; strip: the thin line beside a name, a
   button (data-pl="their-day") that opens full, the day in words. extra: more blocks for this person (Relief Planning's
   own choices, which are not saved yet). */
(function () {
  const R = window.Relief, RF = window.ReliefForm, esc = RF.esc;
  const KIND = { lesson: "their lesson", relief: "another relief", duty: "exam duty or event", staff: "teacher-only period", off: "not available", away: "away", notin: "not in", now: "this relief" };
  const read = d => !!d && Array.isArray(d.periods) && d.periods.length > 0 && !!d.people;
  const size = (d, x) => Math.max(d.periods.length, Number(x.p) + Number(x.n || 1));
  const pc = v => `${+(v * 100).toFixed(3)}%`;
  const has = (d, name) => read(d) && Array.isArray(d.people[name]);

  function text(b) {
    if (b.kind === "lesson" || b.kind === "now") return RF.title(b);
    if (b.kind === "relief") return `Relief: ${RF.title(b)}${b.who ? `, for ${b.who}` : ""}`;
    return b.title || (b.kind === "away" ? "Away" : b.kind === "notin" ? "Not in school" : "Not available");
  }

  function blocks(d, name, x, extra) {   /* the day's blocks, the planner's own choices and this relief, by time */
    const at = b => b.p === null || b.p === undefined ? b.start || "" : (d.periods[b.p] || {}).start || "";
    const span = b => Object.assign({ start: at(b), end: (d.periods[b.p + b.n - 1] || {}).end || "" }, b);
    const more = (extra || []).map(b => span({ kind: "relief", p: b.p, n: b.n || 1, classes: b.classes, subject: b.subject, group: b.group, room: b.room }));
    const now = span({ kind: "now", p: Number(x.p), n: Number(x.n || 1), classes: x.classes, subject: x.subject, group: x.group, room: x.room });
    return d.people[name].concat(more, [now]).sort((a, b) => (a.start || "").localeCompare(b.start || ""));
  }

  const place = b => `left:${pc(b.p / b.np)};width:${pc(b.n / b.np)}`;

  function scale(d, x) {   /* every third period's number, over the strips */
    if (!read(d)) return "";
    const np = size(d, x), marks = [];
    for (let p = 0; p < np; p += 3) marks.push(`<i style="left:${pc(p / np)}">P${p + 1}</i>`);
    return `<div class="cand day-scale" aria-hidden="true"><div class="day-ticks">${marks.join("")}</div></div>`;
  }

  function strip(d, name, x, extra, open) {
    if (!has(d, name)) return "";
    const np = size(d, x);
    const bars = blocks(d, name, x, extra).filter(b => b.n > 0).map(b => `<i class="day-b k-${b.kind}" style="${place(Object.assign({ np }, b))}" title="${esc(`${b.kind === "now" ? "This relief: " : ""}${text(b)}, ${RF.periods(b)}`)}"></i>`);
    return `<button type="button" class="day-strip" data-pl="their-day" data-name="${esc(name)}" aria-expanded="${open ? "true" : "false"}" aria-label="${esc(`${name}'s day`)}">${bars.join("")}</button>`;
  }

  function full(d, name, x, extra, foot, left) {   /* left: a line on their periods left */
    if (!has(d, name)) return "";
    const all = blocks(d, name, x, extra), np = size(d, x), taken = new Set();
    all.forEach(b => { for (let p = b.p; p < b.p + b.n; p++) taken.add(p); });
    for (let p = 0; p < np; p++) {   /* the gaps, one line each */
      if (taken.has(p)) continue;
      let q = p;
      while (q + 1 < np && !taken.has(q + 1)) q++;
      all.push({ kind: "free", p, n: q - p + 1, start: (d.periods[p] || {}).start || "", end: (d.periods[q] || {}).end || "" });
      p = q;
    }
    all.sort((a, b) => (a.start || "").localeCompare(b.start || ""));
    const sum = k => all.reduce((n, b) => n + (b.kind === k ? b.n : 0), 0), duties = all.filter(b => b.kind === "duty").length;
    const facts = [`${R.plural(sum("lesson"), "period")} teaching`, `${sum("relief") + sum("now")} relief (${sum("relief") ? `${sum("now")} of them this one` : "this one"})`];
    if (duties) facts.push(`${duties} exam ${duties === 1 ? "duty or event" : "duties or events"}`);
    const line = b => `<li class="k-${b.kind}"><span class="day-t">${esc(RF.time(b))}</span><span class="day-p">${b.n ? esc(RF.periods(b)) : ""}</span><span class="day-w">${b.kind === "free" ? "free" : esc(text(b))}${b.room ? ` <span class="muted">· ${esc(b.room)}</span>` : ""}${b.kind === "now" ? ` <b class="day-now">This relief</b>` : ""}</span></li>`;
    return `<div class="day-full" role="group" aria-label="${esc(`${name}'s day`)}"><div><b>${esc(name)} on ${esc(RF.day(x.date))}</b> <span class="small muted">${esc(facts.join(" · "))}</span>${left ? `<div class="small muted">${esc(left)}</div>` : ""}</div>
      <ul>${all.map(line).join("")}</ul>
      <div class="bar">${foot || ""}<a class="ghost filebtn small" data-pl="timetable" href="/timetable#teachers/${encodeURIComponent(name)}" target="_blank" rel="noopener">Their timetable ↗</a></div></div>`;
  }

  /* what the colours are: only the kinds on this list */
  function key(d, x, mine) {
    if (!read(d)) return "";
    const on = new Set(["lesson", "now"]);
    Object.values(d.people).forEach(v => v.forEach(b => { if (b.n) on.add(b.kind); }));
    if (mine && mine.size) on.add("relief");
    return `<div class="small muted day-key">${Object.keys(KIND).filter(k => on.has(k)).map(k => `<span><i class="day-b k-${k}"></i>${KIND[k]}</span>`).join("")}<span>blank: free. Press a line to see the day.</span></div>`;
  }

  const sel = name => `.day-strip[data-name="${String(name).replace(/["\\]/g, "\\$&")}"]`;
  R.day = { scale, strip, full, key, sel, has };
})();
