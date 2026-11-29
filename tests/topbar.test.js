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
  badge: null, waiting: 2 };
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
t("tabLabel: the waiting count shows on Exams only", () => {
  assert.strictEqual(TopBar.tabLabel(I("exams", "Exams", "/exams"), 2), "Exams · 2 waiting");
  assert.strictEqual(TopBar.tabLabel(I("exams", "Exams", "/exams"), 0), "Exams");
  assert.strictEqual(TopBar.tabLabel(I("exams", "Exams", "/exams"), null), "Exams");
  assert.strictEqual(TopBar.tabLabel(I("exams", "Exam duties", "/exams"), 3), "Exam duties · 3 waiting");
  assert.strictEqual(TopBar.tabLabel(I("relief", "Relief", "/relief"), 5), "Relief");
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
t("the school's name sits next to the logo, escaped", () => {
  const ans = JSON.parse(JSON.stringify(LEAD)); ans.school = "CTSS & Co <x>";
  const h = TopBar.bar(ans, here("home"), null);
  assert.ok(/class="tb-logo"[^>]*>.*<span class="tb-mark"[^>]*>▦<\/span><span class="tb-school">CTSS &amp; Co &lt;x&gt;<\/span>/.test(h));
});

console.log(`topbar: ${n} passed`);
