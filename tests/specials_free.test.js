// node tests/specials_free.test.js : who is free, against the cases tests/test_specials_people.py asks too
const assert = require("assert"), F = require("../static/specials-free.js"), cases = require("./free_vectors.json");
for (const c of cases) assert.strictEqual(F.whyNot(c.person, c.name, c.blocks, c.i, c.parents, c.empty), c.why, c.say);
const me = (levels, main = [], off = []) => ({ levels, main, other: [], off }), L = (p, c) => ({ p, n: 2, classes: [c], subject: "English" });
const people = { Zed: me(["Sec 3"]), Ann: me(["Sec 4"]), Bob: me(["Sec 3"], [L(2, "3A")]), Cat: me(["Sec 4"]), Dan: me(["Sec 4"], [L(2, "4A")]), Eve: me([]), Fay: me(["Sec 3"], [], [2]) };
const got = F.freeList(people, [{ name: "Talk", p: 2, n: 2, classes: ["3A"], teachers: ["Eve"], cps: false, kind: "" }], 0, { "3A": ["Ann", "Gone"] }, { "3A": "Sec 3", "4A": "Sec 4" }, {});
assert.deepStrictEqual(got.groups.map(g => [g.title, g.people.map(x => x.name + (x.freed ? "*" : ""))]), [["Class Parents", ["Ann"]], ["Teachers of Sec 3", ["Bob*", "Zed"]], ["Other teachers", ["Cat", "Eve"]]]);
assert.deepStrictEqual(got.not, [{ name: "Dan", why: "teaching 4A English" }, { name: "Fay", why: "not available" }]);
console.log(`${cases.length + 2} who is free tests passed`);
