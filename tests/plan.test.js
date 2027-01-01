// Plain-assert tests for the small parts of static/plan.js (the Exam planner page; the page itself: plan_page.test.js): run with `node tests/plan.test.js`.
// The page is one closure, so each pure helper is cut out of the file by its braces and run on its own. Made-up names only.
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const SRC = fs.readFileSync(path.join(__dirname, "..", "static", "plan.js"), "utf8");
const LINES = fs.readFileSync(path.join(__dirname, "..", "static", "talk-lines.js"), "utf8");
function cut(name) {
  const at = SRC.indexOf(`function ${name}(`); assert(at >= 0, name);
  let i = SRC.indexOf("{", at), depth = 0;
  for (; i < SRC.length; i++) { if (SRC[i] === "{") depth++; else if (SRC[i] === "}" && --depth === 0) break; }
  return SRC.slice(at, i + 1);
}
const HELPERS = ["bootChoice", "checklistHtml", "summaryText", "counterText"], L = require("../static/talk-lines.js");      // the talk's lines: the same for the special timetable planner's chat
const H = Object.assign({}, L, new Function("esc", "linkHtml", `${HELPERS.map(cut).join("\n")}\nreturn { ${HELPERS.join(", ")} };`)(L.esc, L.linkHtml));
const { esc, isLocal, linkHtml, bootChoice, lineHtml, fileProblem, checklistHtml, readAsTable, nextWait, sizeText, summaryText, mergeLines, counterText } = H;

let n = 0; const t = (name, f) => { f(); n++; };
const BAD = `<script>alert("x")</script>`;
const line = o => Object.assign({ n: 1, kind: "me", text: "", step: null, undo: null, buttons: [], table: null, quick: [] }, o);
const noScript = (html, what) => assert(!html.includes("<script"), what + ": a script tag got through");

t("esc escapes the five characters and turns null into nothing", () => {
  assert.strictEqual(esc(`<a href="x">'&'</a>`), "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;");
  assert.strictEqual(esc(null), ""); assert.strictEqual(esc(undefined), ""); assert.strictEqual(esc(3), "3");
});

t("each kind of line is drawn, with a script tag in every text field escaped", () => {
  for (const kind of ["me", "ai", "did", "sys", "list", "ask", "unused"]) {
    const html = lineHtml(line({ kind, text: BAD + " words", step: kind === "did" ? BAD : null, undo: kind === "did" ? true : null,
      quick: kind === "ai" ? [BAD] : [], buttons: kind === "list" || kind === "ask" ? [BAD, BAD] : [], ask: kind === "list" || kind === "ask" ? BAD : null,
      table: kind === "list" ? { head: [BAD], rows: [[BAD]] } : null, left: kind === "unused" ? [{ line: BAD, text: BAD, why: BAD, open: true }, { line: 2, text: BAD, why: BAD, open: false }] : [] }), true, false);
    noScript(html, kind);
    assert(html.includes("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; words"), kind + ": the text is there, escaped");
    assert(html.includes(`class="ln ${kind}"`), kind + ": its class");
    assert(html.includes('data-n="1"'), kind + ": its n");
  }
});

t("a me line is only the person's words; an unknown kind is drawn as a quiet line", () => {
  const html = lineHtml(line({ kind: "me", text: "Sec 3 whole day" }), true, false);
  assert(html.includes(">Sec 3 whole day<")); assert(!html.includes("<button"));
  assert(lineHtml(line({ kind: "odd", text: "x" }), true, false).includes('class="ln sys"'));
});

t("a did line: a tick, Take it back while it can be, Taken back once it is, neither without a step", () => {
  const can = lineHtml(line({ kind: "did", text: "Put 31 papers in the draft", step: "ab12cd34", undo: true }), false, false);
  assert(can.includes("✓ Put 31 papers in the draft"));
  assert(/<button type="button"[^>]*data-act="undo" data-a="ab12cd34"[^>]*>Take it back<\/button>/.test(can), can);
  assert(!can.includes("Taken back"));
  const done = lineHtml(line({ kind: "did", text: "Put 31 papers in the draft", step: "ab12cd34", undo: false }), false, false);
  assert(done.includes("Taken back")); assert(!done.includes("<button"));
  const plain = lineHtml(line({ kind: "did", text: "Taken back: Put 31 papers in the draft", step: null, undo: false }), true, false);
  assert(plain.includes("✓ Taken back: Put 31 papers")); assert(!plain.includes("<button")); assert(!/>Taken back</.test(plain));
  const busy = lineHtml(line({ kind: "did", text: "x", step: "s1", undo: true }), false, true);
  assert(/data-act="undo"[^>]* disabled/.test(busy), "Take it back waits while the AI works");
});

t("quick answers are drawn only on the last line and not while working, at most four", () => {
  const ai = line({ kind: "ai", text: "Do their lessons stop for the whole day?", quick: ["Whole day", "Part of the day", "Different by level", "Ask me later", "A fifth"] });
  const last = lineHtml(ai, true, false);
  for (const q of ["Whole day", "Part of the day", "Different by level", "Ask me later"])
    assert(last.includes(`<button type="button" data-act="pick" data-a="${q}">${q}</button>`), q);
  assert(!last.includes("A fifth"));
  assert(!lineHtml(ai, false, false).includes("<button"), "not on an earlier line");
  assert(!lineHtml(ai, true, true).includes("<button"), "not while working");
  assert(!lineHtml(line({ kind: "me", quick: ["Whole day"] }), true, false).includes("<button"), "only an ai line has them");
});

t("a list line: its text, its table and its two buttons", () => {
  const l = line({ kind: "list", n: 7, text: "26 papers are in. 1 line needs a yes.",
    table: { head: ["As written", "Read as", "Date", "Start"], rows: [["Sec 3 Maths Paper 1", "Mathematics G2, Mathematics G3", "Wed 7 Oct", "10:00"]] },
    buttons: ["Yes, all", "Not now"], ask: "0123456789ab" });
  const html = lineHtml(l, false, false);
  assert(html.includes("26 papers are in."));
  assert(html.includes('<th scope="col">As written</th>') && html.includes("<td>Mathematics G2, Mathematics G3</td>"));
  assert(html.includes(`data-act="ask" data-a="0123456789ab" data-b="yes">Yes, all</button>`));
  assert(html.includes(`data-act="ask" data-a="0123456789ab" data-b="no">Not now</button>`));
  const answered = lineHtml(Object.assign({}, l, { buttons: [], ask: null }), true, false);
  assert(!answered.includes("<button") && answered.includes("<table"), "once answered the table stays and the buttons go");
  assert(/data-act="ask"[^>]* disabled/.test(lineHtml(l, true, true)), "the buttons wait while the AI works");
  assert(!lineHtml(Object.assign({}, l, { ask: null }), true, false).includes("<button"), "no id, no buttons");
});

t("a question of the document: its table or none, its buttons, and none for the lengths, which are typed", () => {
  const html = lineHtml(line({ kind: "ask", q: "dates", ask: "ab12", text: "Are those settled, or may they move?", buttons: ["Settled", "They may move"] }), false, false);
  assert(html.includes('class="ln ask"') && html.includes("Are those settled, or may they move?") && !html.includes("<table"));
  assert(html.includes('data-act="ask" data-a="ab12" data-b="yes">Settled</button>') && html.includes('data-act="ask" data-a="ab12" data-b="no">They may move</button>'));
  assert(lineHtml(line({ kind: "ask", q: "change", ask: "ab12", text: "Change them?", table: { head: ["Paper", "In the exam", "In the document"], rows: [["Sec 3 Art", "Mon 5 Oct", "Tue 6 Oct"]] }, buttons: ["Change them", "Keep them"] }), false, false).includes("<td>Tue 6 Oct</td>"));
  assert(!lineHtml(line({ kind: "ask", q: "lengths", ask: "ab12", text: "How long is each?" }), true, false).includes("<button"));
  assert(!lineHtml(line({ kind: "ai", ask: "ab12", buttons: ["Settled", "They may move"] }), true, false).includes("<button"), "the AI's own line has no buttons of the app");
});

t("Not used: the likely lines are in sight with their reason, the rest in a fold that is closed", () => {
  const left = [{ line: 7, text: "Sec 3 Musik P1 1h", why: "Sec 3 has no subject called Musik.", open: true }, { line: 9, text: "Art, hall", why: "", open: true }, { line: 1, text: "Draft 2, for discussion", why: "", open: false }, { line: 2, text: "Page 1", why: "", open: false }];
  const html = lineHtml(line({ kind: "unused", text: "Not used (4 lines)", left }), false, false), [seen, folded] = html.split("<details>");
  assert(seen.includes("Not used (4 lines)") && seen.includes("Sec 3 Musik P1 1h") && seen.includes("Sec 3 has no subject called Musik.") && seen.includes("Art, hall") && !seen.includes("Page 1"));
  assert(folded.startsWith("<summary>The other 2 lines</summary>") && folded.includes("Draft 2, for discussion") && folded.includes("Page 1"));
  assert(!lineHtml(line({ kind: "unused", text: "Not used (1 line)", left: left.slice(0, 1) }), false, false).includes("<details"));
  const none = lineHtml(line({ kind: "unused", text: "Not used (1 line)", left: left.slice(3) }), false, false); assert(none.includes("<details><summary>Show the line</summary>") && !none.split("<details>")[0].includes("Page 1"));
});

t("a file of a wrong kind or size is said before anything is sent", () => {
  const MB = 1024 * 1024;
  for (const name of ["a.pdf", "A.PDF", "a.docx", "a.xlsx", "my.list.pdf"]) assert.strictEqual(fileProblem(name, 9), "", name);
  for (const name of ["a.jpg", "a.doc", "a.xls", "pdf", "a.pdf.exe", ""]) assert.strictEqual(fileProblem(name, 9), "Give a PDF, Word or Excel file, or paste the list.", name);
  assert.strictEqual(fileProblem("a.pdf", 5 * MB), ""); assert.strictEqual(fileProblem("a.pdf", 5 * MB + 1), "Give a PDF of at most 20 pages and 5 MB.");
  assert.strictEqual(fileProblem("a.docx", 5 * MB + 1), "Give a PDF, Word or Excel file, or paste the list."); assert(fileProblem("a.pdf", 0));
});

t("readAsTable: a real table with the head it gives, nothing without rows", () => {
  const html = readAsTable({ head: ["As written", "Read as"], rows: [["Sec 1 MT P2", "Chinese, Malay, Tamil"], ["Sec 2 Maths", BAD]] });
  assert(html.startsWith('<div class="tablewrap pl-table"><table><thead><tr><th scope="col">As written</th><th scope="col">Read as</th></tr></thead><tbody>'));
  assert.strictEqual((html.match(/<tr>/g) || []).length, 3);
  noScript(html, "table");
  assert.strictEqual(readAsTable(null), ""); assert.strictEqual(readAsTable({ head: ["A"], rows: [] }), ""); assert.strictEqual(readAsTable({}), "");
});

t("checklistHtml: a mark and words by state, the title, the text and Open only for a link of the app's own", () => {
  const items = [
    { key: "what", title: "Exam, levels, dates", state: "done", text: "End-of-Year, Mon 5 Oct to Fri 16 Oct", link: "/exams/ab12#when" },
    { key: "papers", title: "Papers and times", state: "check", text: "33, 1 to check", link: "/exams/ab12#papers" },
    { key: "suggested", title: "Suggested times", state: "todo", text: "None suggested.", link: "" },
    { key: "times", title: "Report time and breaks", state: "last", text: "As last time: 07:30", link: "/exams/ab12#when" },
    { key: "access", title: "Extra time, own room", state: "form", text: "Added in the form on the exam page.", link: "/exams/ab12#access" }];
  const html = checklistHtml(items);
  const lis = html.split("<li").slice(1);
  assert.strictEqual(lis.length, 5);
  assert(lis[0].includes("✓") && lis[0].includes("Done"), "done: a tick");
  assert(lis[1].includes(">To check<")); assert(lis[2].includes(">Still to do<")); assert(lis[3].includes(">As last time<")); assert(lis[4].includes(">On the exam page<"));
  items.forEach((x, i) => { assert(lis[i].includes(x.title), x.key); assert(lis[i].includes(esc(x.text)), x.key + " text"); });
  assert(lis[0].includes('<a href="/exams/ab12#when" target="_blank" rel="noopener">Open</a>'), "in a new tab: the talk stays open");
  assert(!lis[2].includes("Open"), "no link, no Open");
  const odd = checklistHtml([{ title: BAD, state: "done", text: BAD, link: "javascript:alert(1)" }, { title: "x", state: "todo", text: "y", link: "//elsewhere.example/x" },
    { title: "x", state: "todo", text: "y", link: "https://elsewhere.example/x" }]);
  noScript(odd, "checklist");
  assert(!odd.includes("<a "), "a link that does not start with one / is never a link");
  assert(!odd.includes("javascript:") && !odd.includes("elsewhere.example"));
});

t("isLocal: only a path of the app's own, with no space or control character in it", () => {
  for (const h of ["/exams/ab12#papers", "/exams/settings", "/", "/relief/settings?x=1"]) assert.strictEqual(isLocal(h), true, h);
  for (const h of ["//host/x", "/\\host", "/\t/host", "/\n/host", "/ex ams", "/a\u0000b", "/a\u007fb", "https://host/x", "javascript:alert(1)", "exams", "", null, 3, undefined])
    assert.strictEqual(isLocal(h), false, JSON.stringify(h));
});

t("linkHtml: a link that leaves the page opens in a new tab; anything else is plain text", () => {
  assert.strictEqual(linkHtml("/exams/ab12#when", "Open"), '<a href="/exams/ab12#when" target="_blank" rel="noopener">Open</a>');
  assert.strictEqual(linkHtml("/exams/a\"b", "x"), '<a href="/exams/a&quot;b" target="_blank" rel="noopener">x</a>');
  assert.strictEqual(linkHtml("https://host/x", BAD), esc(BAD));
  assert.strictEqual(linkHtml("", "Open"), ""); assert.strictEqual(linkHtml(null, "Open"), "");
});

t("the start: the calendar of the exam the address names with this tab's talk on it, else a talk with no exam yet, else the start screen", () => {
  const kept = (id, exam) => JSON.stringify({ id, exam });
  assert.deepStrictEqual(bootChoice("?exam=ab12", kept("T1", "ab12")), { how: "exam", exam: "ab12", talk: "T1" });
  assert.deepStrictEqual(bootChoice("?exam=ab12", kept("T1", "other")), { how: "exam", exam: "ab12", talk: null }, "a talk about another exam stays closed");
  assert.deepStrictEqual(bootChoice("?exam=ab12", null), { how: "exam", exam: "ab12", talk: null });
  assert.deepStrictEqual(bootChoice("", kept("T1", null)), { how: "reopen", id: "T1" });
  assert.deepStrictEqual(bootChoice("", kept("T1", "ab12")), { how: "start" });
  for (const odd of [null, "", "T1", "{", "[]", "3", "null", '{"id":3}']) assert.deepStrictEqual(bootChoice("", odd), { how: "start" }, String(odd));
});

t("a done step has See it to the exam page in a new tab, from the exam's own link only", () => {
  const did = line({ kind: "did", text: "Put 31 papers in the draft", step: "s1", undo: true });
  const html = lineHtml(did, false, false, "/exams/ab12");
  assert(/<a href="\/exams\/ab12" target="_blank" rel="noopener">See it<\/a> · <button[^>]*data-act="undo"/.test(html), html);
  assert(lineHtml(Object.assign({}, did, { undo: false }), false, false, "/exams/ab12").includes('rel="noopener">See it</a> · <span class="muted small">Taken back</span>'));
  assert(!lineHtml(did, false, false, null).includes("See it"), "no exam link, no See it");
  assert(/href="\/exams\/settings"[^>]*>See it/.test(lineHtml(Object.assign({}, did, { link: "/exams/settings" }), false, false, "/exams/ab12")), "a line with a place of its own leads there");
  const made = lineHtml(line({ kind: "did", text: "Seats and duties made.\n60 seats given.", link: "/exams/ab12#schedule" }), false, false, "/exams/ab12"); assert(made.includes(`href="/exams/ab12#schedule"`) && !made.includes("Take it back") && made.includes("\n60 seats"), made);
  assert(!lineHtml(Object.assign({}, did, { link: "//host/x" }), false, false, null).includes("host"), "not the app's own");
  assert(!lineHtml(did, false, false, "https://host/x").includes("See it"), "not the app's own");
  assert(!lineHtml(did, false, false, "//host/x").includes("<a "));
  assert(!lineHtml(line({ kind: "did", text: "Taken back: x", step: null, undo: false }), false, false, "/exams/ab12").includes("See it"), "a line with no step");
  assert(!lineHtml(line({ kind: "ai", text: "/exams/zz" }), true, false, "/exams/ab12").includes("<a "), "words never become a link");
});

t("the poll waits a second while working, not at all when done, 3 s after a failure, and gives up after 5", () => {
  assert.strictEqual(nextWait(true, 0), 1000);
  assert.strictEqual(nextWait(false, 0), null);
  for (const f of [1, 2, 3, 4, 5]) assert.strictEqual(nextWait(true, f), 3000, "failure " + f);
  assert.strictEqual(nextWait(true, 6), null);
  assert.strictEqual(nextWait(false, 6), null);
});

t("the size text", () => {
  assert.strictEqual(sizeText(512), "512 B");
  assert.strictEqual(sizeText(0), "0 B");
  assert.strictEqual(sizeText(48 * 1024), "48 KB");
  assert.strictEqual(sizeText(1.2 * 1024 * 1024), "1.2 MB");
  assert.strictEqual(sizeText(5 * 1024 * 1024), "5.0 MB");
});

t("the summary of Still to do counts the lines that are not done", () => {
  const items = ["done", "done", "check", "done", "todo", "last", "last", "done", "last", "form"].map(state => ({ state }));
  assert.strictEqual(summaryText(items), "Still to do: 6 of 10");
  assert.strictEqual(summaryText([]), "Still to do");
  assert.strictEqual(summaryText(null), "Still to do");
});

t("lines are kept in order by n; a later copy of a line replaces it; a whole read replaces them all", () => {
  const a = [{ n: 1, text: "a" }, { n: 2, text: "b", undo: true }];
  const m = mergeLines(a, [{ n: 3, text: "c" }, { n: 2, text: "b", undo: false }], false);
  assert.deepStrictEqual(m.map(x => [x.n, x.undo]), [[1, undefined], [2, false], [3, undefined]]);
  assert.deepStrictEqual(mergeLines(a, [{ n: 2, text: "b" }], true).map(x => x.n), [2]);
  assert.deepStrictEqual(mergeLines(a, null, false).map(x => x.n), [1, 2]);
});

t("the counter shows how many characters of 2,000", () => {
  assert.strictEqual(counterText(1850), "1,850 of 2,000 characters");
});

t("the fixed sentences are on the page, and no em dash in any of its words", () => {
  for (const s of ["Teachers go as codes. A name the app does not know is sent as typed.", "Plan with AI is not set up on this server.",
    "The page lost touch with the app. Reload to carry on.", "Give a PDF, Word or Excel file, or paste the list.", "PDF, Word or Excel. Not a photo or a scan.", ">Start from a document<", ">Choose a file<", ">Paste the text<",
    "Start a new talk? The exam stays as it is.", ">Answer a few questions<", ">Fill it in myself<", ">Carry on<", ">Plan an exam<", ">Plan a common test<",
    ">Paste a list<", ">Add a file<", ">Read the list<", ">Back<", ">New talk<", ">Stop<", ">Send<", 'role="log"', 'aria-live="polite"', 'role="status"', 'role="alert"'])
    assert((SRC + LINES).includes(s), s);
  const html = fs.readFileSync(path.join(__dirname, "..", "static", "plan.html"), "utf8");
  assert(!(SRC + LINES).includes("—") && !html.includes("—"), "an em dash");
  assert(!/innerHTML\s*=\s*[a-z]+\.j\b/.test(SRC), "nothing of a reply is put in as HTML whole");
});

/* the answer's life: the real schedule, poll, apply, act and send, with a made-up fetch and made-up timers */
const LIFE = ["api", "talkUrl", "ended", "stopPoll", "schedule", "poll", "apply", "act", "send", "mergeLines", "nextWait"];
async function life() {
  let now = 0, seq = 0, timers = [];
  const setT = (fn, ms) => { const id = ++seq; timers.push({ id, at: now + ms, fn }); return id; };
  const clearT = id => { timers = timers.filter(x => x.id !== id); };
  const settle = () => new Promise(r => setImmediate(r));
  const advance = async ms => {
    const end = now + ms;
    for (let k = 0; ; k++) {
      assert(k < 100, "the page keeps asking");
      timers.sort((a, b) => a.at - b.at); const x = timers[0]; if (!x || x.at > end) break; timers.shift(); now = x.at; x.fn(); await settle();
    }
    now = end;
  };
  const calls = []; let polls = 0;
  const view = (o) => Object.assign({ lines: [], working: false, progress: "", exam: null, checklist: [], missing: [], can: { say: true, list: true, stop: false, why: "" }, last: 1 }, o);
  const fetch = async (url, o) => {
    calls.push([now, o.method, url]);
    let body;
    if (o.method === "POST") body = view({ lines: [{ n: 1, kind: "me", text: "Plan Sec 3" }], working: true, progress: "Thinking", last: 1 });
    else if (url.endsWith("after=0")) body = view({ lines: [{ n: 1, kind: "me", text: "Plan Sec 3" }, { n: 2, kind: "ai", text: "Which dates?" }], last: 2 });
    else { polls++; body = polls < 3 ? view({ working: true, progress: "Thinking" }) : view({ lines: [{ n: 2, kind: "ai", text: "Which dates?" }], last: 2 }); }
    return { ok: true, status: 200, json: async () => body };
  };
  const P = { start: null, id: "T1", lines: [], view: view({ last: 0 }), last: 0, tok: 0, timer: null, fails: 0, needFull: false, sending: false, alert: "", file: "", touch: false };
  const box = { value: "Plan Sec 3", disabled: false };
  const no = () => {};
  const f = new Function("P", "$", "fetch", "location", "WRONG", "NO_SERVER", "paint", "paintControls", "focusBox", "setAlert", "paintCount", "drawOff", "lost", "openTalk", "begin", "follow", "setTimeout", "clearTimeout", "L",
    `const { mergeLines, nextWait } = L;\n${LIFE.filter(x => !(x in L)).map(x => (SRC.slice(SRC.indexOf(`function ${x}(`) - 6, SRC.indexOf(`function ${x}(`)) === "async " ? "async " : "") + cut(x)).join("\n")}\nreturn { send, schedule };`)(
    P, sel => sel === "#box" ? box : null, fetch, { href: "/plan" }, "Wrong.", "No server.", no, no, no, no, no, no, no, no, no, no, setT, clearT, L);
  f.send(); f.send();                                       /* a second Send while the first is on its way */
  await settle();
  assert.deepStrictEqual(calls.map(c => c.slice(1)), [["POST", "/api/plan/talks/T1/say"]], "one POST only");
  assert.strictEqual(box.value, "", "the box is emptied once it is sent");
  await advance(20000);
  assert.deepStrictEqual(calls.slice(1), [[1000, "GET", "/api/plan/talks/T1?after=1"], [2000, "GET", "/api/plan/talks/T1?after=1"], [3000, "GET", "/api/plan/talks/T1?after=1"],
    [3000, "GET", "/api/plan/talks/T1?after=0"]], "a poll a second while working, then ONE whole read");
  assert.deepStrictEqual(timers, [], "then nothing more is asked");
  assert.deepStrictEqual([P.lines.map(l => l.n), P.last, P.view.working, P.needFull], [[1, 2], 2, false, false]);
}

life().then(() => { n += 1; console.log(`${n} plan page tests passed`); }).catch(e => { console.error(e); process.exit(1); });
