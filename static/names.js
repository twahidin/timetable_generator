/* A room, class or teacher name on two or more rows of step 1, 2 or 4. The same check and the same words as
   names_twice in ttgen/spec.py, so the page and the server say the same thing (tests/names.test.js is the twin of
   tests/test_names_twice.py). */
var Names = (function () {
  /* a name as typed, with runs of spaces made one and the ends trimmed (clean_name) */
  function cleanName(s) { return String(s == null ? "" : s).split(/\s+/).filter(function (x) { return x !== ""; }).join(" "); }
  function isObj(v) { return !!v && typeof v === "object" && !Array.isArray(v); }

  /* where a venue row is: building and level, then the seats (only when all digits and not zero) */
  function venueWhere(r) {
    var floor = cleanName(r.floor), cap = cleanName(r.capacity);
    var place = [cleanName(r.building), floor ? "level " + floor : ""].filter(function (x) { return x; }).join(" ");
    if (/^[0-9]+$/.test(cap) && /[1-9]/.test(cap)) place += (place ? ", " : "") + cap + " seats";
    return place;
  }

  var LISTS = [
    { list: "venues", key: "room", step: "1 (Venues)", word: "room", where: venueWhere },
    { list: "classes", key: "class", step: "2 (Classes)", word: "class", where: function (r) { return cleanName(r.level); } },
    { list: "teachers", key: "name", step: "4 (Teachers)", word: "teacher", where: function (r) { return cleanName(r.dept); } }
  ];

  /* [{list, rows (0-based, in row order), name (as the first row wrote it), text}], venues, then classes, then teachers,
     each by the first row of its name; a blank name is never compared */
  function twice(spec) {
    var out = [];
    LISTS.forEach(function (L) {
      var src = isObj(spec) && Array.isArray(spec[L.list]) ? spec[L.list] : [];
      var rows = src.map(function (r) { return isObj(r) ? r : {}; });
      var seen = new Map();
      rows.forEach(function (r, i) {
        var nm = cleanName(r[L.key]);
        if (!nm) return;
        var k = nm.toLowerCase();
        if (!seen.has(k)) seen.set(k, []);
        seen.get(k).push(i);
      });
      Array.from(seen.values()).filter(function (v) { return v.length > 1; }).sort(function (a, b) { return a[0] - b[0]; }).forEach(function (idx) {
        var wheres = idx.map(function (i) { return L.where(rows[i]) || "row " + (i + 1); });
        var nm = cleanName(rows[idx[0]][L.key]);
        out.push({ list: L.list, rows: idx, name: nm, text: nm + " is on " + idx.length + " rows of step " + L.step + ": " + wheres.join("; ") +
          ". Each " + L.word + " needs its own name: rename or delete all but one." });
      });
    });
    return out;
  }

  return { twice: twice, cleanName: cleanName };
})();
if (typeof module !== "undefined") module.exports = Names;
