"use strict";
/* Relief Planning (/relief#plan), for the relief team, a reporting officer among the heads (me.reports), and a head with a request
   they entered still to come (me.can_plan). The form, for the relief team and a reporting officer, asks relief for a colleague:
   the dates, the absent teacher, the whole day or some periods, a reason and remarks for the relief team; then that
   teacher's lessons, each with its work box (optional here: the absent teacher is asked to set it) and "Choose a relief
   teacher", which opens that lesson's "free then" list from /api/relief/free. Choosing fills the lesson; a lesson left
   open goes to the two heads of the department, then the AI and the relief team. A relief teacher is offered only for a teacher
   whose heads include this person (me.heads_for), before the day itself, or to the relief team. Planned by me lists what this person planned; Open shows an absence as the same card as
   My absences (R.absences), with Choose on its open lessons, and Download gives the relief sheet for a range of dates.
   The form is kept in P and the lessons' work by ReliefForm; the "free then" lists are kept in F. A refusal shows the
   server's sentence and keeps everything typed and chosen. The list itself is drawn by Relief.freeList, which Today's Relief Assignments'
   Change (relief-today.js) uses too. */
(function () {
  const R = window.Relief, RF = window.ReliefForm, esc = RF.esc, day = RF.day, enc = encodeURIComponent, say = R.say;
  const $ = (s, el = document) => el.querySelector(s);
  const P = { pane: null, day: "today", picked: [], teacher: "", people: null, perr: null, away: "whole", from: null, to: null,
              reason: "", text: "", remarks: "", periods: [], readFor: "", lessons: [], lerr: null, loading: false, seq: 0,
              chosen: new Map(), both: new Map(), alone: new Set(), busy: false, msg: null, dirty: false, label: "" };
  /* P.both: a chosen name who teaches another class then (chosen key -> that class and its room, in words); P.alone: the lessons the class
     works through on its own, with no relief teacher (chosen keys) */
  /* "free then" lists, one open at a time: in the form the list of "new\n{absent}\n{lesson key}", on an opened absence
     "{id}\n{lesson key}"; st holds each list's answer, msg a refused choice on an opened absence.
     A list whose st says combine is of who teaches another class then, and could take this one in with it (Relief.combineList) */
  const F = { open: null, st: new Map(), msg: new Map() };
  const Pl = { open: null, msg: null, dl: null };   /* Planned by me: the absence opened, a line about opening it, the download's line */

  const team = () => !!R.me.can_team;
  const mayAsk = () => team() || (R.me.reports || []).length > 0;
  /* the relief teacher of name's lessons is this person's to choose, on some day */
  const assigns = name => team() || ((P.people || []).find(p => p.name === name) || { depts: [] }).depts.some(d => (R.me.heads_for || []).includes(d));
  const who = n => n === R.me.name ? "you" : n;
  const hasWork = x => { const w = x.work || {}; return !!(w.text || w.link || (w.files || []).length); };
  const chosenKey = key => P.teacher + "\n" + key;
  const formCtx = key => "new\n" + P.teacher + "\n" + key;
  const cardCtx = (id, key) => id + "\n" + key;
  const listEl = () => $("#plLessonList", P.pane);

  /* ---------------------------------------------------------------- Planned by me: the absence cards */
  const view = R.absences({
    load: () => R.api("/api/relief/absences/planned").then(r => r.ok ? { ok: true, status: r.status, data: r.data.absences || [] } : r),
    show: r => r.id === Pl.open,
    empty: "",
    side: (r, x) => mayChoose(x) ? sideHTML(cardCtx(r.id, x.key), x.planned || "", bothOf(x), stateOf(x)) : plainSide(x),
    extra: (r, x) => mayChoose(x) ? `<div class="pl-free">${freeArea(cardCtx(r.id, x.key))}</div>` : "",
    painted: paintPlanned,
  });

  /* a lesson gone from the timetable, stopped by an exam or event, or past, keeps what it has; a lesson with a cover approved, or split, is the relief team's, unless it is still this head's own choice; the server's may_choose (also false once the lesson has started) decides when it is sent */
  const mayChoose = x => !x.changed && !x.stopped && x.date >= RF.today() && (typeof x.may_choose === "boolean" ? x.may_choose : !R.approvedOf(x).length) && (x.covers || []).length < 2;
  const bothOf = x => ((x.covers || [])[0] || {}).combined || "";
  const stateOf = x => ((x.covers || [])[0] || {}).state || "";
  const plainSide = x => R.reliefLines(x);

  /* ---------------------------------------------------------------- the "free then" list */
  function info(ctx) {   /* -> {x: the lesson, absent, chosen (a name or ""), r: the absence when it is saved} or null */
    if (!ctx) return null;
    const parts = ctx.split("\n");
    if (parts[0] === "new") {
      const key = parts.slice(2).join("\n"), x = parts[1] === P.teacher ? P.lessons.find(l => l.key === key) : null;
      return x ? { x, absent: P.teacher, chosen: P.chosen.get(chosenKey(key)) || "", both: P.both.get(chosenKey(key)) || "", r: null } : null;
    }
    const r = view.find(parts[0]), key = parts.slice(1).join("\n"), x = r && (r.lessons || []).find(l => l.key === key);
    return x ? { x, absent: r.teacher, chosen: x.planned || "", both: bothOf(x), state: stateOf(x), r } : null;
  }

  function ctxOf(el) {   /* the list an element belongs to: by its lesson row, and the absence card around it */
    const row = el && el.closest(".rl"), card = row && row.closest(".ab");
    if (!row) return null;
    return card ? cardCtx(card.dataset.id, row.dataset.key) : formCtx(row.dataset.key);
  }

  const rowOf = ctx => [...P.pane.querySelectorAll(".rl")].find(r => ctxOf(r) === ctx) || null;

  function sideHTML(ctx, chosen, both, state) {   /* state: a saved cover's: a head's own choice is approved at once, one from before that waits for the relief team */
    const st = F.st.get(ctx) || {}, combine = F.open === ctx && !!st.combine, on = F.open === ctx && !combine, busy = !!st.busy, off = busy ? " disabled" : "";
    if (P.alone.has(aloneKey(ctx))) return `<span class="chip st-off">${esc(R.SELF_STUDY)}</span> <button type="button" class="small" data-pl="alone-off">Relief needed after all</button>`;
    const toggle = `<button type="button" class="small" data-pl="${on ? "close" : "free"}" aria-expanded="${on ? "true" : "false"}">${on ? "Close the list" : chosen ? "Change" : "Choose a relief teacher"}</button>`
      + ` <button type="button" class="small" data-pl="${combine ? "close" : "combine"}" aria-expanded="${combine ? "true" : "false"}">${combine ? "Close the list" : "Combine with another class"}</button>`;
    if (!chosen) return `${toggle} <button type="button" class="small" data-pl="alone" title="The class works on its own, with no relief teacher"${off}>Self-study</button>`;
    const lead = ctx.startsWith("new\n") ? "Relief:" : "Planned:";
    return `${lead} <span class="chip st-ok pl-chosen">${esc(chosen)}<button type="button" data-pl="clear" title="Take ${esc(chosen)} off" aria-label="Take ${esc(chosen)} off" ${busy ? "disabled" : ""}>✕</button></span>${both ? ` <span class="small">combined with ${esc(both)}</span>` : ""}${lead === "Planned:" ? ` <span class="small muted">${state === "acknowledged" ? "acknowledged" : state === "approved" ? "not acknowledged yet" : state === "change" ? "asked to change" : "waiting for the relief team"}</span>` : ""} ${toggle}`;
  }

  const aloneKey = ctx => (ctx.startsWith("new\n") ? ctx.slice(4) : "");   /* a form lesson's key in P.alone (as chosenKey makes it); a saved one's is not there */

  function alsoChosen(x) {   /* in the form: who is chosen for another lesson that day -> that lesson's name */
    const list = listEl(), m = new Map();
    for (const o of P.lessons) {
      if (o.key === x.key || o.date !== x.date || !RF.needed(list, o.key)) continue;
      const name = P.chosen.get(chosenKey(o.key));
      if (name && !m.has(name)) m.set(name, RF.title(o));
    }
    return m;
  }

  function mineThen(x) {   /* in the form: who is chosen for other lessons that day -> those lessons, for their day's strip (nothing is saved yet) */
    const list = listEl(), m = new Map();
    for (const o of P.lessons) {
      const name = o.key !== x.key && o.date === x.date && !P.both.has(chosenKey(o.key)) && RF.needed(list, o.key) ? P.chosen.get(chosenKey(o.key)) : "";
      if (name) m.set(name, (m.get(name) || []).concat([o]));
    }
    return m;
  }

  function freeArea(ctx) {
    const m = F.msg.get(ctx);
    return (m ? `<p class="pl-msg">${say(m)}</p>` : "") + freeHTML(ctx);
  }

  function freeHTML(ctx) {
    const inf = info(ctx);
    if (F.open !== ctx || !inf) return "";
    const s = F.st.get(ctx) || {}, x = inf.x, close = `<button type="button" class="small" data-pl="close">Close the list</button>`;
    if (s.loading) return `<div class="pl-list"><p class="small muted">${s.combine ? "Finding who teaches then…" : "Finding who is free…"}</p></div>`;
    if (s.err) return `<div class="pl-list"><p>${say(s.err)}</p><div class="bar"><button type="button" class="small" data-pl="${s.combine ? "combine" : "free"}">Try again</button>${close}</div></div>`;
    if (s.combine) return combineList({ data: s.data, x, chosen: inf.both ? inf.chosen : "", busy: s.busy });
    return freeList(freeOpts(inf, s));
  }

  const freeOpts = ({ x, chosen, r }, s) => ({ data: s.data, x, chosen, also: r ? new Map() : alsoChosen(x), mine: r ? null : mineThen(x), their: s.their, find: s.find, busy: s.busy, teaching: s.teaching, duty: s.duty });

  /* the "free then" list as HTML, from a free route's answer; Today's Relief Assignments' Change (relief-today.js) draws the same list through
     Relief.freeList. o: data ({groups, teaching}), x (the lesson, or a cover with its date: classes, subject, group, p, n,
     date), chosen (the name chosen now, or ""), also (Map: name -> the lesson they are chosen for here), busy (Choose
     disabled), teaching (the names teaching then shown), mark (the chosen person's chip, "Chosen" when left out),
     their (whose day is open), mine (Map: name -> lessons they are chosen for here, for the strip). data.day draws each
     person's day (relief-day.js); find: what is typed in the search box (its input: data-pl="find"), and as it is typed the
     caller calls Relief.freeTyped(input, o), which draws only the people under the box again; without it the list is as it was. Its buttons carry data-pl: "choose" and "their-day"
     with data-name, "teaching", "duty" and "close". data.hours_unread: the scheduled hours could not be read, which the list says first. */
  const listOf = v => (Array.isArray(v) ? v : []);
  const countOf = d => listOf(d.groups).reduce((a, g) => a + (g.people || []).length, 0);

  /* a person's periods left for relief these two weeks (relief/left.py): the bar is full at FULL or more, so that the usual differences show */
  const FULL = 30;
  const leftWords = l => !l ? "no allowance set" : l.left < 0 ? `over by ${-l.left}` : `${l.left} left`;
  function leftSum(l) {
    if (!l) return "No allowance is set for them on step 4 of the setup, so the periods left are not known.";
    const less = [[l.lessons, "lessons"], [l.other, "other duties"], [l.relief, "relief"], [l.exams, "exams and events"]].filter(([n], i) => n || i === 0 || i === 2);
    return `${l.left < 0 ? `Over by ${R.plural(-l.left, "period")}` : `${R.plural(l.left, "period")} left`} these two weeks: allowance ${l.allowance}${less.map(([n, w]) => n < 0 ? ` + ${-n} ${w}` : ` − ${n} ${w}`).join("")}`;
  }
  const leftBar = l => `<span class="small cand-n cand-left${l && l.left <= 0 ? " none" : ""}" title="${esc(leftSum(l))}">${l ? `<i class="left-bar" aria-hidden="true"><i style="width:${Math.round(100 * Math.min(Math.max(l.left, 0), FULL) / FULL)}%"></i></i>` : ""}${esc(leftWords(l))}</span>`;

  function freeFound(o) {   /* the people of the list whom the search fits (every word in their name, department or subjects); then those it fits who are not free, and why */
    const d = o.data || {}, x = o.x, groups = listOf(d.groups), n = countOf(d), also = o.also || new Map(), D = R.day && d.day && n ? R.day : null;
    const words = String(o.find || "").trim().toLowerCase().split(/\s+/).filter(Boolean), fits = (...t) => words.every(w => t.flat().join(" ").toLowerCase().includes(w));
    const lead = groups.length && (groups[0].people || []).length && !groups[0].people[0].over ? groups[0].people[0].name : "";
    const person = p => {
      const what = [(p.depts || []).join(", "), (p.subjects || []).join(", ")].filter(Boolean).join(": ");
      const marks = (p.marks || []).concat(also.has(p.name) ? [`chosen for ${also.get(p.name)} here`] : []);
      const on = !!o.chosen && p.name === o.chosen;
      const pick = on ? `<span class="chip st-ok">${esc(o.mark || "Chosen")}</span>`
        : `<button type="button" class="small${p.name === lead ? " primary" : ""}" data-pl="choose" data-name="${esc(p.name)}" ${o.busy ? "disabled" : ""}>Choose</button>`;
      const extra = o.mine && o.mine.get(p.name), open = !!D && o.their === p.name && D.has(d.day, p.name);
      return `<div class="cand${D ? " has-day" : ""}${p.over ? " dim" : ""}${on ? " on" : ""}"><div class="cand-who"><b>${esc(p.name)}</b>${p.fat ? ` <span class="fat">Flexi Adjunct</span>` : ""}${what ? ` <span class="why">${esc(what)}</span>` : ""}${marks.map(t => ` <span class="mark">${esc(t)}</span>`).join("")}</div>${D ? D.strip(d.day, p.name, x, extra, open) || "<span></span>" : ""}
        ${leftBar(p.load)}<span class="small muted cand-n">${esc(p.today)} relief today</span>${pick}${open ? D.full(d.day, p.name, x, extra, on ? "" : pick, leftSum(p.load)) : ""}</div>`;
    };
    if (!n && !words.length) return `<p class="small muted">No one is free then.</p>`;
    const found = groups.map(g => Object.assign({}, g, { people: (g.people || []).filter(p => fits(p.name, p.depts || [], p.subjects || [])) })).filter(g => g.people.length);
    const shown = found.map(g => `<div class="tier">${esc(g.title)}</div>${g.people.map(person).join("")}`).join("");
    if (!words.length) return shown;
    const not = listOf(d.teaching).filter(t => fits(t)).map(t => `${t}: teaching then`).concat(listOf(d.busy).filter(b => fits(b.name)).map(b => `${b.name}: ${b.why}`));
    return (shown || `<p class="small pl-none">No free teacher matches “${esc(String(o.find).trim())}”.${not.length ? "" : " A teacher you typed by name may be away, not available then, already on another relief, or never given relief. A department or subject finds only those who are free."}</p>`)
      + (not.length ? `<div class="small pl-not"><b>Not free then:</b> ${not.map(esc).join(" · ")}</div>` : "");
  }
  function freeTyped(el, o) {   /* the box keeps its focus; how many are left is said, not the whole list */
    const list = el.closest(".pl-list"), box = list.querySelector(".pl-found");
    box.innerHTML = freeFound(o);
    list.querySelector(".pl-said").textContent = String(o.find || "").trim() ? R.plural(box.querySelectorAll(".cand").length, "free teacher") + " found" : "";
  }
  R.freeTyped = freeTyped;

  R.freeEscape = el => {   /* Escape with something typed in the search clears it; true when it did (else the caller closes the list) */
    if (!el.dataset || el.dataset.pl !== "find" || !el.value) return false;
    el.value = ""; return true;
  };

  function freeList(o) {
    const d = o.data || {}, x = o.x, teaching = listOf(d.teaching), onDuty = listOf(d.busy), n = countOf(d), D = R.day && d.day && n ? R.day : null, close = `<button type="button" class="small" data-pl="close">Close the list</button>`;
    const fold = teaching.length ? ` · <button type="button" class="linkish" data-pl="teaching" aria-expanded="${o.teaching ? "true" : "false"}">${o.teaching ? "Hide" : "Show"} the ${teaching.length} teaching then</button>` : "";
    const dutyFold = onDuty.length ? ` · <button type="button" class="linkish" data-pl="duty" aria-expanded="${o.duty ? "true" : "false"}">${o.duty ? "Hide" : "Show"} the ${onDuty.length} busy then (an exam duty, an event, a teacher-only period or not in school)</button>` : "";
    return `<div class="pl-list" role="group" aria-label="${esc(`Who is free for ${RF.title(x)}`)}">${d.hours_unread ? `<p class="notice">${esc(R.HOURS_UNREAD)}</p>` : ""}
      <div class="small muted">Free at ${esc(RF.periods(x))} on ${esc(day(x.date))}: ${esc(R.plural(n, "teacher"))}${fold}${dutyFold}</div>
      ${o.teaching && teaching.length ? `<div class="small pl-teaching">${esc(teaching.join(", "))}</div>` : ""}
      ${o.duty && onDuty.length ? `<div class="small pl-teaching">${esc(onDuty.map(b => `${b.name} (${b.why})`).join(", "))}</div>` : ""}
      ${n || teaching.length || onDuty.length ? `<input type="search" class="pl-find" data-pl="find" value="${esc(o.find || "")}" placeholder="Find a teacher: type a name, department or subject" autocomplete="off" aria-label="Find a teacher on this list">` : ""}
      ${D ? D.key(d.day, x, o.mine) + D.scale(d.day, x) : ""}
      <span class="vh pl-said" aria-live="polite"></span><div class="pl-found">${freeFound(o)}</div>
      <div class="small muted pl-foot">The bar is how many periods of relief a teacher has left: their allowance less their lessons, other duties and relief in the two weeks (an Odd week and the Even week after it). Most left first in each group; a full bar is ${FULL} or more. A dimmed teacher is over a limit and can still be chosen.</div>
      <div class="bar">${close}</div></div>`;
  }
  R.freeList = freeList;

  /* who teaches another class through all of the lesson's periods and could take it in with theirs, as HTML, from a combine route's answer
     (combine.then): o: data ({groups, left}), x, chosen, busy. Its Choose carries data-pl="choose" with data-name and data-both, as the free list's */
  const className = p => RF.title(p) + (p.room ? `, ${p.room}` : "");
  function combineList(o) {
    const d = o.data || {}, x = o.x, groups = listOf(d.groups), left = listOf(d.left), n = countOf(d);
    const room = p => !p.students ? (p.seats ? `${p.seats} seats` : "") : p.seats ? `${p.students} students, ${p.seats} seats` : `${p.students} students together`;
    const person = p => {
      const on = !!o.chosen && p.name === o.chosen;
      return `<div class="cand${on ? " on" : ""}"><div class="cand-who"><b>${esc(p.name)}</b> <span class="why">teaching ${esc(className(p))}</span></div>
        <span class="small ${p.full ? "td-warn" : "muted"} cand-n">${esc(room(p))}${p.full ? ": they may not all fit" : ""}</span>${on ? `<span class="chip st-ok">Chosen</span>`
        : `<button type="button" class="small" data-pl="choose" data-name="${esc(p.name)}" data-both="${esc(className(p))}" ${o.busy ? "disabled" : ""}>Choose</button>`}</div>`;
    };
    return `<div class="pl-list pl-both" role="group" aria-label="${esc(`Who could take ${RF.title(x)} in with their own class`)}">
      <div class="small muted">Teaching at ${esc(RF.periods(x))} on ${esc(day(x.date))}: ${esc(R.plural(n, "teacher"))} who could take ${esc(RF.title(x))} in with their own class</div>
      ${groups.map(g => `<div class="tier">${esc(g.title)}</div>${g.people.map(person).join("")}`).join("") || `<p class="small muted">Nobody teaches another class through the whole of ${esc(RF.periods(x))}.</p>`}
      ${left.length ? `<div class="small pl-not"><b>Not on the list:</b> ${left.map(q => esc(`${q.name}: ${q.why}`)).join(" · ")}</div>` : ""}
      <div class="small muted pl-foot">The class goes to that teacher's room. It does not add to the teacher's relief count. Only teachers whose own lesson runs through all of these periods are listed.</div>
      <div class="bar"><button type="button" class="small" data-pl="close">Close the list</button></div></div>`;
  }
  R.combineList = combineList;

  function repaint(ctx, withSide = true) {   /* one lesson's choice and list, in place: what is being typed elsewhere keeps its place */
    const row = rowOf(ctx), inf = info(ctx);
    if (!row || !inf) return;
    const side = row.querySelector(".rf-side"), area = row.querySelector(".pl-free");
    if (withSide && side) side.innerHTML = sideHTML(ctx, inf.chosen, inf.both, inf.state);
    if (area) area.innerHTML = freeArea(ctx);
  }

  function focusIn(ctx, sel) { const row = rowOf(ctx), el = row && row.querySelector(sel); if (el) el.focus(); }

  async function openFree(ctx, combine) {   /* combine: who teaches then, in place of who is free */
    const inf = info(ctx);
    if (!inf) return;
    const was = F.open, s = { loading: true, err: null, data: null, teaching: false, busy: false, combine: !!combine };
    F.open = ctx; F.st.set(ctx, s); F.msg.delete(ctx);
    if (was && was !== ctx) repaint(was);
    repaint(ctx);
    focusIn(ctx, '.rf-side [data-pl="close"]');
    const r = await R.api(`/api/relief/${combine ? "combine" : "free"}?absent=${enc(inf.absent)}&key=${enc(inf.x.key)}`);
    if (F.st.get(ctx) !== s) return;   /* opened again since */
    s.loading = false;
    if (r.ok) s.data = r.data; else s.err = { text: r.error, bad: true, status: r.status };
    repaint(ctx, false);
  }

  function closeFree() {
    const ctx = F.open;
    F.open = null;
    if (ctx) { repaint(ctx); focusIn(ctx, `.rf-side [data-pl="${(F.st.get(ctx) || {}).combine ? "combine" : "free"}"]`); }
  }

  function setAlone(ctx, on) {   /* Self-study in the form, kept here until Send */
    const k = aloneKey(ctx);
    if (on) { P.alone.add(k); P.chosen.delete(k); P.both.delete(k); } else P.alone.delete(k);
    if (F.open === ctx) F.open = null;
    changed(); repaint(ctx); paintSend();
    focusIn(ctx, `.rf-side [data-pl="${on ? "alone-off" : "free"}"]`);
  }

  async function saveAlone(ctx) {   /* on a saved absence: at once; its card then says so, with Relief needed after all */
    const inf = info(ctx), s = F.st.get(ctx) || {};
    if (!inf || !inf.r || s.busy) return;
    F.st.set(ctx, s);
    s.busy = true; F.msg.delete(ctx); repaint(ctx);
    const res = await R.api(`/api/relief/absences/${enc(inf.r.id)}/lessons/${enc(inf.x.key)}/self-study`, R.json("POST", {}));
    s.busy = false;
    if (!res.ok) { F.msg.set(ctx, { text: res.error, bad: true, status: res.status }); repaint(ctx); return; }
    view.put(res.data);
    if (F.open === ctx) F.open = null;
    view.paint(inf.r.id);
    focusIn(ctx, '[data-act="needed"]');
  }

  async function choose(ctx, name, both) {   /* name "" takes the choice off; both: they teach that class then and take this one in with it */
    const inf = info(ctx);
    if (!inf) return;
    if (!inf.r) {   /* the form: kept here until Send */
      const key = inf.x.key;
      if (name) P.chosen.set(chosenKey(key), name); else P.chosen.delete(chosenKey(key));
      if (name && both) P.both.set(chosenKey(key), both); else P.both.delete(chosenKey(key));
      F.open = null; changed(); repaint(ctx); paintSend();
      focusIn(ctx, '.rf-side [data-pl="free"]');
      return;
    }
    const s = F.st.get(ctx) || {};
    F.st.set(ctx, s);
    s.busy = true; F.msg.delete(ctx); repaint(ctx);
    const res = await R.api(`/api/relief/absences/${enc(inf.r.id)}/lessons/${enc(inf.x.key)}/relief`, R.json("PUT", name && both ? { relief: name, combine: true } : { relief: name || null }));
    s.busy = false;
    if (!res.ok) { F.msg.set(ctx, { text: res.error, bad: true, status: res.status }); repaint(ctx); return; }
    view.put(res.data);
    if (F.open === ctx) F.open = null;
    view.paint(inf.r.id);
    focusIn(ctx, '.rf-side [data-pl="free"]');
  }

  /* ---------------------------------------------------------------- the form */
  function dates() {
    const t = RF.today();
    if (P.day === "today") return [t];
    if (P.day === "tomorrow") return [RF.addDays(t, 1)];
    return P.picked.slice().sort();
  }

  const someWaiting = () => P.away === "some" && (P.from === null || P.to === null);

  function planBlock() {   /* why Send cannot be pressed yet, in a line; "" when it can */
    if (!dates().length) return "Choose the dates first.";
    if (!P.teacher) return "Choose the absent teacher first.";
    if (someWaiting()) return "Choose the periods first: from and to.";
    if (P.lerr) return "Nothing can be sent until the lessons are read.";
    return "";
  }

  function counts() {   /* [chosen, for the relief team, self-study] over the listed lessons to cover */
    const list = listEl();
    let k = 0, m = 0, s = 0;
    if (P.loading || P.lerr) return [0, 0, 0];
    for (const x of P.lessons) {
      if (!RF.needed(list, x.key)) continue;
      if (P.alone.has(chosenKey(x.key))) s++; else if (P.chosen.get(chosenKey(x.key))) k++; else m++;
    }
    return [k, m, s];
  }

  const sendLabel = () => { const [k, m, s] = counts(); return P.teacher && !assigns(P.teacher) ? `Send: ${R.plural(m, "lesson")}` : `Send: ${k} chosen, ${m} ${team() ? "for the relief team" : "still to assign"}${s ? `, ${s} self-study` : ""}`; };

  const segBtn = (what, v, on, label) => `<button type="button" data-pl="${what}" data-v="${esc(v)}" class="${on ? "on" : ""}" aria-pressed="${on ? "true" : "false"}">${esc(label)}</button>`;

  function paintDay() {   /* Pick dates is the calendar (relief-dates.js), which draws itself again on each change */
    const t = RF.today(), box = $("#plDay", P.pane);
    let under;
    if (P.day === "today") under = `<div class="small muted under">${esc(day(t))}</div>`;
    else if (P.day === "tomorrow") under = `<div class="small muted under">${esc(day(RF.addDays(t, 1)))}</div>`;
    else under = `<div class="rd-box"></div>`;
    box.innerHTML = `<div class="seg" role="group" aria-label="Which day">${segBtn("day", "today", P.day === "today", "Today")}${segBtn("day", "tomorrow", P.day === "tomorrow", "Tomorrow")}${segBtn("day", "pick", P.day === "pick", "Pick dates")}</div>${under}`;
    if (P.day === "pick") window.ReliefDates.mount($(".rd-box", box), { key: "plan", picked: P.picked, max: 20, onChange: list => { P.picked = list; changed(); reread(); } });
  }

  /* the published page's teacher view, both weeks, in a new tab; not for staff added only in the accounts (no timetable) */
  function theirTimetable(name) {
    const x = (P.people || []).find(q => q.name === name);
    if (x && x.staff_only) return "";
    return `<a class="ghost filebtn small" href="/timetable#teachers/${enc(name)}" target="_blank" rel="noopener">Their timetable ↗</a>`;
  }

  function paintWho() {
    const box = $("#plWho", P.pane);
    if (!P.people) { box.innerHTML = P.perr ? `${say(P.perr)} <button type="button" class="small" data-pl="people">Try again</button>` : `<span class="small muted">Loading…</span>`; return; }
    RF.person(box, { people: team() ? P.people : P.people.filter(p => (R.me.reports || []).includes(p.name)), value: P.teacher, exclude: [R.me.name], label: "Find the absent teacher", onPick: pickTeacher, after: theirTimetable });
  }

  function pickTeacher(name) {
    if (name === P.teacher) return;
    if (F.open && F.open.startsWith("new\n")) F.open = null;
    P.teacher = name;
    changed(); paintLessonsLabel(); reread();
  }

  function paintAway() {
    const box = $("#plAway", P.pane);
    let under = "";
    if (P.away === "some") {
      if (!P.teacher) under = `<div class="small muted under">Choose the absent teacher first.</div>`;
      else if (!dates().length) under = `<div class="small muted under">Choose the dates first.</div>`;
      else if (P.periods.length) under = RF.periodSelects("pl", P.periods, P.from, P.to);
      else if (P.loading) under = `<div class="small muted under">Reading the periods…</div>`;
      else if (!P.lerr) under = `<div class="small muted under">The published timetable has no periods to choose.</div>`;
    }
    const had = box.contains(document.activeElement) ? document.activeElement.dataset.per : "";   /* the selects are drawn again when the lessons come back */
    box.innerHTML = `<div class="seg" role="group" aria-label="Away for">${segBtn("away", "whole", P.away === "whole", "Whole day")}${segBtn("away", "some", P.away === "some", "Some periods")}</div>${under}`;
    if (had) { const el = $(`[data-per="${had}"]`, box); if (el) el.focus(); }
  }

  function paintReason() {
    $("#plReason", P.pane).innerHTML = RF.reasonField("pl", P.reason, P.text);
  }

  function pickReason(v) {   /* drawn again for the line to type, which then has the focus; else the list keeps it */
    P.reason = v; changed(); paintReason();
    $(v === "Other" ? "#plWhy" : "#plReasonPick", P.pane).focus();
  }

  /* as on Ask for relief: nothing of it needs covering, and no lesson was asked for all the same */
  const nothing = () => !!P.nothing && !P.lerr && !P.loading && !P.lessons.some(x => RF.needed(listEl(), x.key));

  function paintLessonsLabel() {
    $("#plLessonsLabel", P.pane).textContent = P.teacher ? `${P.teacher}'s lessons then, from the published timetable` : "The lessons then, from the published timetable";
  }

  function paintLessons() {
    const sayBox = $("#plLessonsSay", P.pane), list = listEl();
    const empty = P.loading || P.lerr ? "" : !P.teacher ? "Choose the absent teacher first." : !dates().length ? "Choose the dates first."
      : someWaiting() ? "Choose the periods first." : `${P.teacher} has no lessons then${P.nothing ? ", so no relief will be arranged" : ""}.`;
    sayBox.innerHTML = P.lerr ? `<p>${say(P.lerr)}${P.lerr.status === 0 ? ` <button type="button" class="small" data-pl="reread">Try again</button>` : ""}</p>` : P.loading ? `<p class="small muted">Reading the lessons…</p>` : P.teacher && !assigns(P.teacher) ? `<p class="small muted">Before the day, the heads chosen for their department assign the relief teacher. On the day, the relief team does.</p>` : "";
    const chooses = x => assigns(P.teacher) && (team() || x.date > RF.today()) && RF.needed(list, x.key);
    const shown = P.lerr ? [] : P.lessons, stopped = shown.filter(x => x.stopped), duties = P.lerr ? {} : P.duties || {};
    const lines = Object.keys(duties).sort().flatMap(d => (duties[d] || []).map(u => `<p class="small">${esc(`${day(d)}: ${u.what}, ${u.start}–${u.end}: ${u.replaces} replaces them.`)}</p>`));
    $("#plStopped", P.pane).innerHTML = stopped.map(x => `<p class="small muted"><b>${esc(RF.title(x))}</b> · ${esc(RF.when(x))}: ${esc("Not happening: " + x.stopped + " · no relief needed")}</p>`).join("") + lines.join("");
    RF.lessons(list, shown.filter(x => !x.stopped), {   /* with a refusal, nothing is listed (and nothing is sent), but what was typed is kept */
      empty: stopped.length || lines.length ? "" : empty, workLabel: `Work for this lesson (optional: ${P.teacher || "the absent teacher"} is asked to set it)`, onChange: lessonEdited,
      side: x => chooses(x) ? sideHTML(formCtx(x.key), P.chosen.get(chosenKey(x.key)) || "", P.both.get(chosenKey(x.key)) || "")
        : assigns(P.teacher) && RF.needed(list, x.key) ? `<span class="small muted">On the day itself, the relief team assigns.</span>` : "",
      extra: x => chooses(x) ? `<div class="pl-free">${freeArea(formCtx(x.key))}</div>` : "",
    });
  }

  function paintSend() {
    const box = $("#plSend", P.pane), why = P.busy || P.loading ? "" : planBlock(), line = P.msg && !P.msg.bad ? "" : why;   /* beside "Sent.", no reason line */
    P.label = sendLabel();
    const sent = P.msg && P.msg.sent ? ` <button type="button" class="small" data-pl="open" data-id="${esc(P.msg.sent)}">Open it</button>` : "";
    box.innerHTML = `<div class="bar"><button type="button" class="primary" data-pl="send" ${P.busy || P.loading || why ? "disabled" : ""}>${esc(P.busy ? "Sending…" : P.label)}</button>${line ? `<span class="small muted">${esc(line)}</span>` : ""}${say(P.msg)}${sent}</div>
      ${P.msg && P.msg.files ? `<div class="bar">${say(P.msg.files)}</div>` : ""}
      ${P.teacher && nothing() ? `<div class="note">No lesson needs covering then, so no relief will be arranged.</div>` : P.teacher ? `<div class="note">${esc(P.teacher)} will see this in their Relief page and is asked to set work.</div>` : ""}`;
  }

  function changed() {
    P.dirty = true;
    if (P.msg && !P.busy) { P.msg = null; paintSend(); }
  }

  function lessonEdited() {   /* ReliefForm: typing, files, or "Ask for cover anyway" / "No relief needed", which change the counts */
    changed();
    if (!P.busy && sendLabel() !== P.label) paintSend();
  }

  async function reread() {
    const ds = dates(), key = P.teacher + "\n" + ds.join(","), seq = ++P.seq, some = P.away === "some", both = P.from !== null && P.to !== null;
    if (!P.teacher || !ds.length) {
      P.readFor = ""; P.lessons = []; P.nothing = false; P.lerr = null; P.loading = false;
      paintAway(); paintLessons(); paintSend(); return;
    }
    P.loading = true; P.lerr = null;
    if (P.readFor !== key) P.lessons = [];   /* another teacher or other dates: the old lessons are not shown while the new ones are read */
    paintAway(); paintLessons(); paintSend();
    const r = await R.api(`/api/relief/lessons?teacher=${enc(P.teacher)}&dates=${enc(ds.join(","))}${some && both ? `&from=${P.from}&to=${P.to}` : ""}`);
    if (seq !== P.seq) return;
    P.loading = false;
    if (!r.ok) { P.readFor = ""; P.lessons = []; P.lerr = { text: r.error, bad: true, status: r.status }; paintAway(); paintLessons(); paintSend(); return; }
    if (Array.isArray(r.data.periods)) P.periods = r.data.periods;
    P.readFor = key;
    P.duties = r.data.duties || {}; P.nothing = !!r.data.nothing && (!some || both);
    P.lessons = some && !both ? [] : r.data.lessons || [];   /* "Some periods" lists nothing until from and to are chosen */
    paintAway(); paintLessons(); paintSend();
  }

  async function loadPeople() {
    P.perr = null; paintWho();
    const r = await R.people();
    if (!r.ok) { P.perr = { text: r.error, bad: true, status: r.status }; paintWho(); return; }
    P.people = r.data || [];
    paintWho();
  }

  async function send() {
    if (P.busy || P.loading || planBlock()) return;
    const list = listEl(), teacher = P.teacher;
    P.busy = true; P.msg = null; paintSend();
    const lessons = RF.read(list).map(l => {
      if (RF.needed(list, l.key) && P.alone.has(chosenKey(l.key))) return Object.assign(l, { self_study: true });
      const name = RF.needed(list, l.key) ? P.chosen.get(chosenKey(l.key)) : "";
      return name ? Object.assign(l, { relief: name }, P.both.has(chosenKey(l.key)) ? { combine: true } : {}) : l;
    });
    const body = { teacher, dates: dates(), periods: P.away === "some" ? [P.from, P.to] : null, reason: P.reason,
                   reason_text: P.reason === "Other" ? P.text.trim() : "", remarks: P.remarks.trim(), reporting_officer: "", lessons };
    const none = nothing(), res = await R.api(none ? "/api/relief/away" : "/api/relief/absences", R.json("POST", none ? Object.assign(body, { lessons: undefined }) : body));
    if (!res.ok) { P.busy = false; P.msg = { text: res.error, bad: true, status: res.status }; paintSend(); return; }
    const failed = none ? [] : await R.attach(res.data, list);
    window.ReliefDates.forget("plan");   /* Pick dates opens on the first school day's month again */
    Object.assign(P, { day: "today", picked: [], teacher: "", away: "whole", from: null, to: null, reason: "", text: "", remarks: "",
                       readFor: "", lessons: [], lerr: null, busy: false, dirty: false });
    P.chosen.clear(); P.both.clear(); P.alone.clear();
    for (const k of [...F.st.keys()]) if (k.startsWith("new\n")) F.st.delete(k);
    if (F.open && F.open.startsWith("new\n")) F.open = null;
    P.msg = { text: none ? "Sent. No relief will be arranged." + (res.data.officer_not_told ? " " + res.data.officer_not_told : "") : `Sent. It is in Planned by me, below.`, bad: false, sent: none ? "" : res.data.id,
              files: failed.length ? { text: `Not added: ${failed.join(" ")} Add them when you open it.`, bad: true } : null };
    RF.reset(list);
    $("#plRemarks", P.pane).value = "";
    paintDay(); paintWho(); paintAway(); paintReason(); paintLessonsLabel(); paintLessons(); paintSend();
    if (none) return;   /* it is with the absences that need no relief, not here */
    view.put(res.data); paintPlanned();
    view.load();
  }

  /* ---------------------------------------------------------------- Planned by me */
  function plannedRow(r) {
    const cover = (r.lessons || []).filter(x => x.needed && !x.stopped), k = cover.filter(x => R.approvedOf(x).length || (x.covers || []).some(c => c.planned)).length;
    const changedNow = !r.cancelled && (r.lessons || []).some(x => x.changed && !x.stopped && x.date >= RF.today());   /* a lesson that made way wholly is not happening, not changed (R30) */
    let chip;
    if (r.cancelled) chip = `<span class="chip st-off">${esc(`Cancelled${r.cancelled.by === "app" ? "" : ` by ${who(r.cancelled.by)}`}${R.cancelledWhy(r.cancelled)}`)}</span>`;
    else if (!cover.length) chip = `<span class="muted">no work to set</span>`;
    else if (cover.every(hasWork)) chip = `<span class="chip st-ok">✓ work set</span>`;
    else chip = `<span class="chip st-amber">work set for ${cover.filter(hasWork).length} of ${cover.length}</span>`;
    return `<tr class="${r.cancelled ? "off" : ""}">
      <td><b>${esc(RF.dayRuns(r.dates))}</b><div class="small muted">${esc(R.span(r))}</div></td>
      <td>${esc(r.teacher)}<div class="small muted">${esc(R.reason(r))}</div></td>
      <td>${cover.length ? esc(`${k} chosen · ${cover.length - k} open`) : `<span class="muted">none to cover</span>`}${changedNow ? `<div class="small pl-changed">A lesson has changed since this was planned</div>` : ""}</td>
      <td>${chip}</td>
      <td class="act"><button type="button" class="small" data-pl="open" data-id="${esc(r.id)}" aria-label="Open the absence of ${esc(r.teacher)}">Open</button></td></tr>`;
  }

  function paintPlanned() {
    if (!P.pane) return;
    const list = view.list(), err = view.error(), box = $("#plPlannedList", P.pane), one = $("#plPlannedOne", P.pane), detail = $("#plDetail", P.pane);
    const opened = !!(Pl.open && list && list.some(r => r.id === Pl.open));
    box.hidden = opened; one.hidden = !opened; detail.hidden = !opened;
    $("#plOneMsg", P.pane).innerHTML = opened ? say(Pl.msg) : "";
    if (opened) return;
    if (!list) {
      box.innerHTML = err ? `<p>${say(err)} <button type="button" class="small" data-pl="replanned">Try again</button></p>` : `<p class="muted small">Loading…</p>`;
      return;
    }
    const top = (err ? `<p>${say(err)}</p>` : "") + (Pl.msg ? `<p>${say(Pl.msg)}</p>` : "");
    box.innerHTML = top + (list.length
      ? `<div class="tablewrap"><table class="rtable"><thead><tr><th>Date</th><th>For</th><th>Lessons</th><th>Absent teacher</th><th><span class="vh">Open</span></th></tr></thead><tbody>${list.map(plannedRow).join("")}</tbody></table></div>`
      : `<p class="muted small">Nothing planned by you yet. What you send above shows here.</p>`);
  }

  async function openOne(id) {
    if (!id) return;
    Pl.open = id; Pl.msg = null;
    if (F.open && !F.open.startsWith("new\n")) F.open = null;
    const r = await R.api(`/api/relief/absences/${enc(id)}`);   /* the absence as it is now */
    if (Pl.open !== id) return;
    if (r.ok) view.put(r.data);
    else if (view.find(id)) Pl.msg = { text: r.error, bad: true, status: r.status };   /* shown as last read */
    else { Pl.open = null; Pl.msg = { text: r.error, bad: true, status: r.status }; }
    view.paintAll();
    const card = $("#plPlanned", P.pane);
    if (card) card.scrollIntoView({ block: "start", behavior: "smooth" });
    const back = $("#plBack", P.pane); if (back && Pl.open) back.focus({ preventScroll: true });
  }

  function back() {
    const id = Pl.open;
    Pl.open = null; Pl.msg = null;
    if (F.open && !F.open.startsWith("new\n")) F.open = null;
    view.paintAll();
    const b = [...P.pane.querySelectorAll('#plPlannedList [data-pl="open"]')].find(x => x.dataset.id === id);
    if (b) b.focus();
  }

  function paintDl() {
    const m = Pl.dl, el = $("#plDlMsg", P.pane);
    if (el) el.innerHTML = !m ? "" : m.wait ? `<span class="small muted">${esc(m.text)}</span>` : say(m);
  }

  async function download() {
    const a = $("#plDlFrom", P.pane).value, b = $("#plDlTo", P.pane).value || a;
    if (!a || b < a) { Pl.dl = { text: "Choose the dates again.", bad: true }; paintDl(); return; }
    Pl.dl = { text: "Making the file…", wait: true }; paintDl();
    let r;
    try { r = await fetch(`/api/relief/planned.csv?start=${enc(a)}&end=${enc(b)}`, { cache: "no-store" }); }
    catch (e) { Pl.dl = { text: "Could not reach the server. Check the connection and try again.", bad: true }; paintDl(); return; }
    if (!r.ok) {
      const j = await r.json().catch(() => ({}));
      Pl.dl = { text: (j && j.error) || "The file could not be made.", bad: true, status: r.status }; paintDl(); return;
    }
    const blob = await r.blob(), cd = r.headers.get("Content-Disposition") || "", m = /filename="?([^";]+)"?/.exec(cd);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob); link.download = m ? m[1] : `planned relief ${a}.csv`;
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    Pl.dl = null; paintDl();
  }

  /* ---------------------------------------------------------------- events */
  function onClick(e) {
    const b = e.target.closest("button[data-pl]");
    if (!b || b.disabled) return;
    const a = b.dataset.pl, v = b.dataset.v;
    switch (a) {
      case "day": if (v !== P.day) { P.day = v; changed(); paintDay(); reread(); if (v === "pick") window.ReliefDates.focusFirst($("#plDay .rd-box", P.pane)); } return;
      case "away": if (v !== P.away) { P.away = v; changed(); paintAway(); reread(); } return;
      case "people": loadPeople(); return;
      case "reread": reread(); return;
      case "send": send(); return;
      case "free": { const c = ctxOf(b); if (c) openFree(c); return; }
      case "combine": { const c = ctxOf(b); if (c) openFree(c, true); return; }
      case "alone": { const c = ctxOf(b); if (c && c.startsWith("new\n")) setAlone(c, true); else if (c) saveAlone(c); return; }
      case "alone-off": { const c = ctxOf(b); if (c) setAlone(c, false); return; }
      case "close": closeFree(); return;
      case "teaching": {
        const c = ctxOf(b), s = c && F.st.get(c);
        if (s) { s.teaching = !s.teaching; repaint(c, false); focusIn(c, '[data-pl="teaching"]'); }
        return;
      }
      case "duty": {
        const c = ctxOf(b), s = c && F.st.get(c);
        if (s) { s.duty = !s.duty; repaint(c, false); focusIn(c, '[data-pl="duty"]'); }
        return;
      }
      case "their-day": {
        const c = ctxOf(b), s = c && F.st.get(c), name = b.dataset.name || "";
        if (s) { s.their = s.their === name ? "" : name; repaint(c, false); focusIn(c, R.day.sel(name)); }
        return;
      }
      case "choose": { const c = ctxOf(b); if (c) choose(c, b.dataset.name || "", b.dataset.both || ""); return; }
      case "clear": { const c = ctxOf(b); if (c) choose(c, ""); return; }
      case "open": openOne(b.dataset.id); return;
      case "back": back(); return;
      case "replanned": view.load(); return;
      case "download": download(); return;
    }
  }

  function findTyped(el) {   /* the list's search: only the people under it are drawn again, so the box keeps its focus */
    const c = ctxOf(el), s = c && F.st.get(c), inf = c && info(c);
    if (s && inf && s.data) { s.find = el.value; freeTyped(el, freeOpts(inf, s)); }
  }

  function onInput(e) {
    const id = e.target.id;
    if (e.target.dataset && e.target.dataset.pl === "find") { findTyped(e.target); return; }
    if (id === "plWhy") { P.text = e.target.value; changed(); }
    else if (id === "plRemarks") { P.remarks = e.target.value; changed(); }
  }

  function onChange(e) {
    if (e.target.id === "plReasonPick") { pickReason(e.target.value); return; }
    const per = e.target.dataset.per;
    if ((per !== "from" && per !== "to") || !e.target.closest("#plAway")) return;
    const v = e.target.value === "" ? null : Number(e.target.value);
    if (per === "from") { P.from = v; if (P.from !== null && P.to !== null && P.to < P.from) P.to = null; }
    else P.to = v;
    changed(); paintAway(); reread();
  }

  function onKey(e) {
    if (e.key === "Escape" && F.open && e.target.closest && e.target.closest(".pl-list")) { e.preventDefault(); if (R.freeEscape(e.target)) findTyped(e.target); else closeFree(); }
  }

  R.tab("plan", {
    init(pane) {
      P.pane = pane;
      const t = RF.today();
      pane.innerHTML = `<div class="card" id="plNone" ${mayAsk() ? "hidden" : ""}><h2>Relief Planning</h2><p class="muted">You ask for relief for the staff you are the reporting officer of. Nobody has you as theirs yet.</p></div>
        <div class="card" id="plForm" ${mayAsk() ? "" : "hidden"}><h2>Plan relief for a colleague</h2>
        <div class="field"><div class="flabel">Which day?</div><div id="plDay"></div></div>
        <div class="field"><div class="flabel">Absent teacher</div><div id="plWho"></div></div>
        <div class="field"><div class="flabel">Away for</div><div id="plAway"></div></div>
        <div class="field"><div class="flabel">Reason</div><div id="plReason"></div></div>
        <div class="field"><label class="flabel" for="plRemarks">Remarks for the relief team</label><input id="plRemarks" class="reason-line" maxlength="300" placeholder="e.g. Worksheets are on the desk" autocomplete="off"></div>
        <div class="field"><div class="flabel" id="plLessonsLabel"></div><div id="plLessonsSay"></div><div id="plStopped"></div><div id="plLessonList"></div></div>
        <div id="plSend"></div></div>
        <div class="card" id="plPlanned"><div class="ab-top"><h2>Planned by me</h2></div>
          <div class="pl-dl"><span class="flabel">Download the relief sheet</span>
            <div class="line"><label for="plDlFrom">from</label><input type="date" id="plDlFrom" value="${esc(t)}"><label for="plDlTo">to</label><input type="date" id="plDlTo" value="${esc(t)}">
              <button type="button" class="small" data-pl="download">Download</button><span id="plDlMsg"></span></div>
            <div class="small muted under">Every absence with lessons on those dates, as a spreadsheet: the lessons, the relief teacher, the remarks you may read and who set it. Never the reason.</div></div>
          <div id="plPlannedList"></div>
          <div id="plPlannedOne" class="bar" hidden><button type="button" class="small" id="plBack" data-pl="back">← All planned by me</button><span id="plOneMsg"></span></div></div>
        <div id="plDetail" hidden></div>`;
      pane.addEventListener("click", onClick);
      pane.addEventListener("input", onInput);
      pane.addEventListener("change", onChange);
      pane.addEventListener("keydown", onKey);
      view.mount($("#plDetail", pane));
      paintDay(); paintWho(); paintAway(); paintReason(); paintLessonsLabel(); paintLessons(); paintSend();
      if (mayAsk()) loadPeople();
      view.load();
    },
    shown() { view.load(); },
    dirty() { return P.dirty || P.busy || view.dirty(); },
  });
})();
