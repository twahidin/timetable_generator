// Plain-assert tests for Singapore's school terms and holidays (static/sgcalendar.js): run with `node tests/sgcalendar.test.js`.
const assert = require("assert"), fs = require("fs"), path = require("path"), vm = require("vm");
const ctx = vm.createContext({}); vm.runInContext(fs.readFileSync(path.join(__dirname, "../static/sgcalendar.js"), "utf8"), ctx);
const Sg = ctx.SgCalendar, same = (a, b, m) => assert.deepStrictEqual(JSON.parse(JSON.stringify(a)), b, m);
const day = iso => new Date(iso + "T00:00:00Z").getUTCDay(), empty = { terms: [], holidays: [] };

/* every year kept: terms run Monday to Friday, in order, none over another; holidays are inside the year and in order */
for (const [y, c] of Object.entries(Sg.YEARS)) {
  assert.strictEqual(c.terms.length, 4);
  c.terms.forEach(([a, b], i) => { assert.ok(a.startsWith(y) && b.startsWith(y) && a < b && day(a) === 1 && day(b) === 5, a); if (i) assert.ok(a > c.terms[i - 1][1]); });
  c.holidays.forEach(([n, a, b], i) => { assert.ok(n && a.startsWith(y) && a <= (b || a), n); if (i) assert.ok(a > c.holidays[i - 1][1], n); });
}
/* 2027, day by day, as MOE's release of 14 Jul 2026 gives it: the school days lost inside the terms of a secondary school */
let r = Sg.fill(empty, 2027, false);
same(r.terms.map(t => [t.name, t.start, t.end, t.starts_as, t.open, t.id]), [["Term 1", "2027-01-04", "2027-03-12", null, false, null], ["Term 2", "2027-03-22", "2027-05-28", null, false, null], ["Term 3", "2027-06-28", "2027-09-03", null, false, null], ["Term 4", "2027-09-13", "2027-11-19", null, false, null]]);
const off = cal => { const out = []; for (let d = new Date("2027-01-01T00:00:00Z"); d.getUTCFullYear() === 2027; d.setUTCDate(d.getUTCDate() + 1)) { const x = d.toISOString().slice(0, 10); if (![0, 6].includes(d.getUTCDay()) && cal.terms.some(t => t.start <= x && x <= t.end) && cal.holidays.some(h => h.start <= x && x <= h.end)) out.push(x.slice(5)); } return out; };
const SEC = ["02-08", "02-09", "03-10", "03-26", "05-03", "05-17", "05-20", "07-05", "08-09", "08-10", "09-03", "10-28"];
same(off(r), SEC); same(off(Sg.fill(empty, 2027, true)), SEC.slice(0, 11).concat("10-08", "10-28"), "Children's Day is for primary schools");
same([r.addedTerms, r.addedHolidays], [4, r.holidays.length]);

/* what is there stays as it is: a term over the same dates and a holiday already there are left out, and pressing twice adds nothing */
const mine = { terms: [{ name: "Sem 1", start: "2027-01-05", end: "2027-03-12", starts_as: "Odd", open: true, id: "a" }, { name: "", start: "", end: "" }], holidays: [{ name: "Good Friday (school)", start: "2027-03-25", end: "2027-03-26" }, { name: "Labour", start: "2027-05-01", end: "" }] };
const was = JSON.stringify(mine); r = Sg.fill(mine, 2027, false);
assert.strictEqual(JSON.stringify(mine), was, "the caller's own rows are not changed"); same(r.terms.slice(0, 2), mine.terms); same(r.holidays.slice(0, 2), mine.holidays);
same([r.addedTerms, r.holidays.some(h => h.name === "Good Friday"), r.holidays.some(h => h.name === "Labour Day")], [3, false, false]);
const again = Sg.fill(r, 2027, false); same([again.addedTerms, again.addedHolidays], [0, 0]);

/* the years offered: those known that have not ended */
same(Sg.years("2026-12-24"), [2027]); same(Sg.years("2027-12-31"), [2027]); same(Sg.years("2028-01-01"), []); same(Sg.years(""), []);
console.log("sgcalendar: passed");
