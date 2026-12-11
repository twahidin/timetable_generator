const assert = require("assert");
const TopBar = require("../static/topbar.js");
let n = 0; const t = (name, f) => { f(); n++; };

/* made-up answers, in the shape GET /api/topbar sends */
const I = (key, label, href, grey) => ({ key, label, href, grey: grey || null });
const TO_PASSWORD = "Sign in with your password to open this.";
const LEAD = {
  school: "Test School", home: "/home",
  tabs: [I("home", "Home", "/home"), I("committee", "Committee", "/"), I("timetable", "Timetable", "/timetable"),
         I("relief", "Relief", "/relief"), I("exams", "Exams", "/exams"), I("admin", "Admin", "/admin"), I("history", "History", "/history")],
  more: [I("codes", "Student codes", "/student-codes"), I("reset", "Reset a password", "/staff-reset")],
  subs: { relief: [{ key: "relief", label: "Relief", href: "/relief" }, { key: "rsettings", label: "Relief settings", href: "/relief/settings" }],
          exams: [{ key: "exams", label: "Exams and events", href: "/exams" }, { key: "plan", label: "Plan with AI", href: "/plan" },
                  { key: "esettings", label: "Exam settings", href: "/exams/settings" }] },
  me: { name: "Ada Koh", initials: "AK", line: "SH · Timetable committee, Admin", via: "Signed in with your password", password: true },
  badge: null, waiting: { exams: 2 } };
const here = (area, page) => ({ area, page: page || area });
const onTabs = html => (html.match(/<a class="[^"]*\bon\b[^"]*"[^>]*>/g) || []);

t("the lead's bar: tabs in order, only the area's tab is lit, More is a closed button", () => {
  const h = TopBar.bar(LEAD, here("relief"), null);
  const order = ["Home", "Committee", "Timetable", "Relief", "Exams · 2 waiting", "Admin", "History", "More"].map(s => h.indexOf(">" + s));
  assert.ok(order.every(i => i >= 0), String(order));
  assert.deepStrictEqual(order.slice().sort((a, b) => a - b), order);
  const lit = onTabs(h);
  assert.strictEqual(lit.length, 1);
  assert.ok(lit[0].includes('href="/relief"') && lit[0].includes('aria-current="page"'));
  assert.strictEqual((h.match(/aria-current="page"/g) || []).length, 1);
  assert.ok(/<button[^>]*aria-expanded="false"[^>]*>More/.test(h));
  assert.ok(h.includes("Sign out") && h.includes('href="/logout"'));
});
t("the codes area lights More; with More open the Student codes item is marked", () => {
  const closed = TopBar.bar(LEAD, here("codes"), null);
  assert.ok(/<button class="[^"]*\bon\b[^"]*"[^>]*aria-expanded="false"[^>]*>More/.test(closed));
  assert.strictEqual(onTabs(closed).length, 0);
  assert.ok(!closed.includes("Student codes"));
  const h = TopBar.bar(LEAD, here("codes"), "more");
  assert.ok(/aria-expanded="true"[^>]*>More/.test(h));
  assert.ok(/<a class="[^"]*\bon\b[^"]*" href="\/student-codes" aria-current="page"[^>]*>Student codes/.test(h));
  assert.ok(h.includes("Reset a password") && !/\bon\b[^>]*href="\/staff-reset"/.test(h));
});
t("a greyed item goes to the password sign-in with the words as its tooltip", () => {
  const ans = JSON.parse(JSON.stringify(LEAD));
  ans.tabs[1] = I("committee", "Committee", "/login/password", TO_PASSWORD);
  const h = TopBar.bar(ans, here("timetable"), null);
  assert.ok(/<a class="[^"]*\bgrey\b[^"]*" href="\/login\/password" title="Sign in with your password to open this\."[^>]*>Committee/.test(h));
  assert.ok(!h.includes('href="/"'));
});
t("tabLabel: each tab shows its own waiting count, and no other's", () => {
  const E = I("exams", "Exam Timetable", "/exams"), S = I("specials", "Special Timetable", "/specials"), both = { exams: 2, specials: 1 };
  assert.strictEqual(TopBar.tabLabel(E, both), "Exam Timetable · 2 waiting");
  assert.strictEqual(TopBar.tabLabel(S, both), "Special Timetable · 1 waiting");
  assert.strictEqual(TopBar.tabLabel(E, { specials: 3 }), "Exam Timetable");
  assert.strictEqual(TopBar.tabLabel(S, { exams: 3 }), "Special Timetable");
  assert.strictEqual(TopBar.tabLabel(E, { exams: 0 }), "Exam Timetable");
  assert.strictEqual(TopBar.tabLabel(E, null), "Exam Timetable");
  assert.strictEqual(TopBar.tabLabel(I("relief", "Relief", "/relief"), both), "Relief");
  assert.strictEqual(TopBar.tabLabel(I("constructor", "Odd", "/x"), both), "Odd");
});
t("a shared code: logo is not a link, the badge shows, no person button", () => {
  const ans = { school: "Test School", home: null, tabs: [I("timetable", "Timetable", "/timetable")], more: [], subs: { relief: [], exams: [] },
                me: null, badge: "Shared committee code", waiting: null };
  const h = TopBar.bar(ans, here("timetable"), null);
  assert.ok(h.includes("Shared committee code"));
  assert.ok(!/<a[^>]*class="tb-logo"/.test(h) && h.includes('class="tb-logo"'));
  assert.ok(!h.includes("tb-chip"));
  assert.ok(!h.includes(">More"));
});
const NASTY = "O'Neil <Lab> & Co", NASTY_ESC = "O&#39;Neil &lt;Lab&gt; &amp; Co";
t("every text from the answer is escaped: bar, person menu and phone panel", () => {
  const ans = JSON.parse(JSON.stringify(LEAD));
  ans.school = NASTY; ans.me.name = NASTY; ans.me.line = NASTY; ans.badge = NASTY;
  ans.tabs[2].label = NASTY; ans.more[0].label = NASTY; ans.me.initials = "<b>";
  ans.subs.relief[1].label = NASTY;
  [null, "me", "menu", "more"].forEach(open => {
    const h = TopBar.bar(ans, here("home"), open);
    assert.ok(h.includes(NASTY_ESC), String(open));
    assert.ok(!h.includes("<Lab>") && !h.includes("<b>") && !h.includes("O'Neil"), String(open));
  });
  assert.ok(TopBar.switchHtml(ans, here("relief", "rsettings")).includes(NASTY_ESC));
  assert.strictEqual(TopBar.esc(`"x"`), "&quot;x&quot;");
  assert.strictEqual(TopBar.esc(null), "");
});
t("the person menu: line, how they signed in, Change password only for a password session", () => {
  const h = TopBar.bar(LEAD, here("home"), "me");
  assert.ok(h.includes("SH · Timetable committee, Admin") && h.includes("Signed in with your password"));
  assert.ok(h.includes("Change password") && h.includes('href="/account/password"'));
  const ans = JSON.parse(JSON.stringify(LEAD)); ans.me.password = false; ans.me.via = "Signed in with your code";
  const h2 = TopBar.bar(ans, here("home"), "me");
  assert.ok(h2.includes("Signed in with your code") && !h2.includes("Change password"));
  assert.ok(!TopBar.bar(LEAD, here("home"), null).includes("Signed in with your password"));
});
t("the phone panel: tabs, More under a heading, the person's line, Change password, Sign out", () => {
  const h = TopBar.bar(LEAD, here("exams", "exams"), "menu");
  const p = h.slice(h.indexOf('class="tb-sheet"'));
  assert.ok(p.length > 0 && h.includes('class="tb-sheet"'));
  const at = ["Home", "Committee", "Timetable", "Relief", "Exams · 2 waiting", "Admin", "History", "More", "Student codes", "Reset a password",
              "SH · Timetable committee, Admin", "Signed in with your password", "Change password", "Sign out"].map(s => p.indexOf(s));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepStrictEqual(at.slice().sort((a, b) => a - b), at);
  assert.ok(/aria-expanded="true"[^>]*>[^<]*Close/.test(h));
  assert.ok(/<a class="[^"]*\bon\b[^"]*" href="\/exams"/.test(p));
  assert.ok(/aria-expanded="false"[^>]*>[^<]*Menu/.test(TopBar.bar(LEAD, here("exams"), null)));
});
t("the area's name is in the bar for the phone", () => {
  assert.ok(TopBar.bar(LEAD, here("exams"), null).includes('<span class="tb-area">Exams · 2 waiting</span>'));
  assert.ok(TopBar.bar(LEAD, here("codes"), null).includes('<span class="tb-area">More</span>'));
});
t("switchHtml: two pages give two links, the page's marked; one page gives nothing", () => {
  const h = TopBar.switchHtml(LEAD, here("relief", "rsettings"));
  assert.strictEqual((h.match(/<a /g) || []).length, 2);
  assert.strictEqual((h.match(/aria-current="page"/g) || []).length, 1);
  assert.ok(/<a class="[^"]*\bon\b[^"]*" href="\/relief\/settings" aria-current="page">Relief settings/.test(h));
  const one = JSON.parse(JSON.stringify(LEAD)); one.subs.relief.pop();
  assert.strictEqual(TopBar.switchHtml(one, here("relief")), "");
  assert.strictEqual(TopBar.switchHtml(LEAD, here("history")), "");
  assert.strictEqual(TopBar.switchHtml(null, here("relief")), "");
});
t("fallback: Sign out, and Sign in after a 401", () => {
  assert.ok(TopBar.fallback(401).includes('href="/login"') && TopBar.fallback(401).includes("Sign in") && !TopBar.fallback(401).includes("Sign out"));
  [500, 403, 0].forEach(s => assert.ok(TopBar.fallback(s).includes('href="/logout"') && TopBar.fallback(s).includes("Sign out")));
  assert.ok(TopBar.fallback(0).includes("tb-logo"));
});
t("afterRefresh: a menu that is open is left alone, a 401 turns to Sign in", () => {
  assert.strictEqual(TopBar.afterRefresh(null, 200), "redraw");
  assert.strictEqual(TopBar.afterRefresh("me", 200), "wait");
  assert.strictEqual(TopBar.afterRefresh("menu", 200), "wait");
  assert.strictEqual(TopBar.afterRefresh("more", 200), "wait");
  assert.strictEqual(TopBar.afterRefresh(null, 401), "signin");
  assert.strictEqual(TopBar.afterRefresh("more", 401), "signin");
  assert.strictEqual(TopBar.afterRefresh(null, 500), "wait");
  assert.strictEqual(TopBar.afterRefresh(null, 0), "wait");
});
t("fit: the bar steps down only as far as it must, the Menu button last", () => {
  const run = fitsAt => { const seen = []; const got = TopBar.fit(c => seen.push(c.join(" ")), () => seen.length > fitsAt); return [got.join(" "), seen]; };
  assert.deepStrictEqual(run(0), ["", [""]]);
  assert.deepStrictEqual(run(1), ["tb-s1", ["", "tb-s1"]]);
  assert.deepStrictEqual(run(2), ["tb-s1 tb-s2", ["", "tb-s1", "tb-s1 tb-s2"]]);
  assert.deepStrictEqual(run(9), ["tb-s1 tb-fold", ["", "tb-s1", "tb-s1 tb-s2", "tb-s1 tb-fold"]], "nothing fits: the Menu button");
});
t("the school's name sits next to the logo, escaped", () => {
  const ans = JSON.parse(JSON.stringify(LEAD)); ans.school = "CTSS & Co <x>";
  const h = TopBar.bar(ans, here("home"), null);
  assert.ok(/class="tb-logo"[^>]*>.*<span class="tb-mark"[^>]*>▦<\/span><span class="tb-school">CTSS &amp; Co &lt;x&gt;<\/span>/.test(h));
});


/* ---- mount(): the wiring, on a small stand-in for the page. A redraw makes the old elements detached, as in a browser. ---- */
const tick = () => new Promise(r => setImmediate(r));
function page(answers, area) {
  const doc = { activeElement: null, docL: {}, readyState: "complete" };
  const el = { gen: 0, html: "", attrs: { "data-area": area || "exams", "data-page": area || "exams" }, L: {}, nodes: [] };
  el.getAttribute = k => (k in el.attrs ? el.attrs[k] : null);
  el.addEventListener = (k, f) => { el.L[k] = f; };
  Object.defineProperty(el, "innerHTML", { get: () => el.html, set: h => {
    el.html = h; el.gen++; el.nodes = [];
    const mk = (tag, attrs) => { const nd = { tag, gen: el.gen, attrs };
      nd.getAttribute = k => (k in attrs ? attrs[k] : null); nd.focus = () => { doc.activeElement = nd; };
      nd.closest = sel => (sel === "[data-tb]" && "data-tb" in attrs) || (sel === "a" && tag === "a") ? nd : null; el.nodes.push(nd); return nd; };
    (h.match(/<(button|a)\b[^>]*>/g) || []).forEach(m => { const at = {}; m.replace(/([\w-]+)="([^"]*)"/g, (_, k, v) => { at[k] = v; }); mk(m.slice(1).split(/[\s>]/)[0], at); });
  } });
  el.contains = nd => !!nd && nd.gen === el.gen;
  el.querySelector = sel => { const k = /data-tb="(\w+)"/.exec(sel)[1]; return el.nodes.find(nd => nd.attrs["data-tb"] === k) || null; };
  el.querySelectorAll = () => el.nodes.filter(nd => nd.tag === "a");
  const sw = { html: "", attrs: {}, hidden: true };
  sw.setAttribute = (k, v) => { sw.attrs[k] = v; if (k === "hidden") sw.hidden = true; }; sw.removeAttribute = k => { delete sw.attrs[k]; if (k === "hidden") sw.hidden = false; };
  Object.defineProperty(sw, "innerHTML", { get: () => sw.html, set: h => { sw.html = h; } });
  doc.getElementById = id => (id === "topbar" ? el : id === "tbswitch" ? sw : null);
  doc.addEventListener = (k, f) => { (doc.docL[k] = doc.docL[k] || []).push(f); };
  let call = 0, timer = null;
  global.document = doc;
  global.setInterval = f => { timer = f; return 1; }; global.clearInterval = () => { timer = null; };
  global.fetch = () => { const a = answers[Math.min(call++, answers.length - 1)];
    return Promise.resolve(typeof a === "number" ? { ok: false, status: a } : { ok: true, status: 200, json: () => Promise.resolve(a) }); };
  delete require.cache[require.resolve("../static/topbar.js")];
  require("../static/topbar.js");
  const fire = (type, ev) => { if (type === "click" && ev.inBar !== false) el.L.click(ev); (doc.docL[type] || []).forEach(f => f(ev)); };
  const node = k => el.querySelector(`[data-tb="${k}"]`);
  const click = nd => { const ev = { type: "click", target: nd }; if (el.contains(nd)) el.L.click(ev); (doc.docL.click || []).forEach(f => f(ev)); };
  return { doc, el, sw, node, click, refresh: () => timer(), hasTimer: () => !!timer, key: k => (doc.docL.keydown || []).forEach(f => f({ key: k })) };
}
const state = pg => ["more", "me", "menu"].filter(k => pg.node(k) && pg.node(k).attrs["aria-expanded"] === "true");

(async () => {
  const ANS = JSON.parse(JSON.stringify(LEAD));
  let pg = page([ANS]); await tick(); await tick();
  assert.ok(pg.el.html.includes("tb-tabs"), "the answer is drawn");
  for (const k of ["more", "me", "menu"]) {
    pg.click(pg.node(k)); assert.deepStrictEqual(state(pg), [k], k + " stays open after its click");
    assert.strictEqual(pg.doc.activeElement, pg.node(k), k + " keeps the focus");
    pg.click(pg.node(k)); assert.deepStrictEqual(state(pg), [], k + " closes on a second click");
  }
  n++;
  pg.click(pg.node("more")); pg.click(pg.node("me"));
  assert.deepStrictEqual(state(pg), ["me"], "switching from one menu to another"); n++;
  pg.key("Escape");
  assert.deepStrictEqual(state(pg), []); assert.strictEqual(pg.doc.activeElement, pg.node("me"), "Escape puts the focus back on its button"); n++;
  pg.click(pg.node("more")); pg.click({ outside: true });
  assert.deepStrictEqual(state(pg), [], "a click outside closes"); n++;
  pg.click(pg.node("menu")); const link = pg.el.nodes.find(nd => nd.tag === "a" && nd.attrs.href === "/exams");
  pg.click(link); assert.deepStrictEqual(state(pg), [], "a link in the phone panel closes it"); n++;

  /* a refresh with a menu open leaves it alone; with none open it redraws and keeps the focus in the bar */
  assert.ok(pg.hasTimer());
  const fresh = JSON.parse(JSON.stringify(ANS)); fresh.waiting = { exams: 7 };
  pg = page([ANS, fresh, fresh]); await tick(); await tick();
  pg.click(pg.node("me")); const before = pg.el.html, g = pg.el.gen;
  pg.refresh(); await tick(); await tick();
  assert.strictEqual(pg.el.gen, g); assert.strictEqual(pg.el.html, before); assert.deepStrictEqual(state(pg), ["me"], "an open menu is not redrawn"); n++;
  pg.click(pg.node("me")); pg.doc.activeElement = pg.node("more");
  pg.refresh(); await tick(); await tick();
  assert.ok(pg.el.html.includes("Exams · 7 waiting"), "a closed bar takes the new count");
  assert.strictEqual(pg.doc.activeElement, pg.node("more"), "the refresh keeps the focus in the bar"); n++;

  /* a refresh with the same answer does not redraw the bar (a click between mousedown and mouseup would be lost) */
  pg = page([ANS, JSON.parse(JSON.stringify(ANS)), fresh]); await tick(); await tick();
  const g2 = pg.el.gen, h2 = pg.el.html;
  pg.refresh(); await tick(); await tick();
  assert.strictEqual(pg.el.gen, g2, "an identical answer does not redraw"); assert.strictEqual(pg.el.html, h2); n++;
  pg.refresh(); await tick(); await tick();
  assert.ok(pg.el.gen > g2 && pg.el.html.includes("Exams · 7 waiting"), "a changed waiting count redraws"); n++;

  /* the switch names itself for a screen reader */
  pg = page([ANS], "relief"); await tick(); await tick();
  assert.strictEqual(pg.sw.attrs["aria-label"], "Relief pages"); n++;
  pg = page([ANS], "exams"); await tick(); await tick();
  assert.strictEqual(pg.sw.attrs["aria-label"], "Exams pages"); n++;

  /* the session ended: the refresh turns Sign out into Sign in and stops asking */
  pg = page([ANS, 401]); await tick(); await tick();
  pg.refresh(); await tick(); await tick();
  assert.ok(pg.el.html.includes('href="/login"') && pg.el.html.includes("Sign in") && !pg.el.html.includes("Sign out"));
  assert.ok(!pg.hasTimer()); n++;

  /* the answer never comes: the bar keeps the logo and Sign out (Sign in after a 401) */
  pg = page([500]); await tick(); await tick();
  assert.ok(pg.el.html.includes("Sign out") && !pg.hasTimer()); n++;
  pg = page([401]); await tick(); await tick();
  assert.ok(pg.el.html.includes("Sign in")); n++;

  console.log(`topbar: ${n} passed`);
})().catch(e => { console.error(e); process.exit(1); });
