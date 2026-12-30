/* Who is free for an activity: the twin of specials/people.py why_not. tests/free_vectors.json holds the cases both must answer the same.
   person: {levels, main: [{p, n, classes, subject}], other: [{p, n, name}], off: [periods]}; blocks: the date's activities; parents: {class: [names]};
   empty: {class: [periods]} with no lesson then. */
(function (root) {
  "use strict";
  const meet = (a, b) => a.p < b.p + b.n && b.p < a.p + a.n;

  function outside(person, blocks, empty, b) {
    for (const x of person.main)
      for (let q = Math.max(x.p, b.p); q < Math.min(x.p + x.n, b.p + b.n); q++)
        if (!x.classes.every(c => (empty[c] || []).includes(q) || blocks.some(y => y.classes.includes(c) && y.p <= q && q < y.p + y.n)))
          return "teaching " + x.classes.slice(0, 3).join(", ") + (x.classes.length > 3 ? " and others" : "") + " " + x.subject;
    for (const x of person.other) if (meet(x, b)) return "at " + x.name;
    return person.off.some(q => b.p <= q && q < b.p + b.n) ? "not available" : "";
  }

  function whyNot(person, name, blocks, i, parents, empty) {
    const b = blocks[i]; empty = empty || {};
    const out = outside(person, blocks, empty, b);
    if (out) return out;
    const isParent = x => !!x.cps && x.classes.some(c => (parents[c] || []).includes(name));
    for (let j = 0; j < blocks.length; j++) {
      const x = blocks[j];
      if (j === i || x.kind || !meet(x, b)) continue;
      if (x.teachers.includes(name)) return "at " + x.name;
      if (isParent(x) && !(isParent(b) && i < j) && !outside(person, blocks, empty, x)) return "at " + x.name;
    }
    return "";
  }

  /* the list for blocks[i]: Class Parents, then teachers of its levels, then the rest, only the free, those it frees first in each
     -> {groups: [{title, people: [{name, freed}]}], not: [{name, why}]}; people: {name: person}; levelOf: {class: level} */
  function freeList(people, blocks, i, parents, levelOf, empty) {
    const b = blocks[i], levels = new Set(b.classes.map(c => levelOf[c])), groups = [[], [], []], not = [];
    const cps = [...new Set(b.classes.flatMap(c => parents[c] || []))];
    for (const name of [...cps.filter(n => people[n]), ...Object.keys(people).filter(n => !cps.includes(n)).sort((x, y) => x.localeCompare(y))]) {
      const me = people[name], why = whyNot(me, name, blocks, i, parents, empty);
      if (why) { not.push({ name, why }); continue; }
      groups[cps.includes(name) ? 0 : me.levels.some(l => levels.has(l)) ? 1 : 2].push({ name, freed: me.main.some(x => meet(x, b)) });
    }
    const first = g => [...g.filter(x => x.freed), ...g.filter(x => !x.freed)];
    return { groups: [["Class Parents", first(groups[0])], ["Teachers of " + [...levels].join(", "), first(groups[1])], ["Other teachers", first(groups[2])]].filter(g => g[1].length).map(([title, people]) => ({ title, people })), not };
  }

  const api = { whyNot, freeList, meet };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.SpecialsFree = api;
})(typeof window !== "undefined" ? window : this);
