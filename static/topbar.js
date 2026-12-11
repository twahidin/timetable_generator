/* TopBar: the one bar at the top of every signed-in page. The drawing is pure: functions from the plain object GET /api/topbar
   sends (and the page's area and page) to HTML text, so Node can test them. mount() is the only part that touches the page.
   Every text from the answer goes through esc(): a name such as O'Neil <Lab> & Co is shown as text, never as markup.
   The server decides what a person can open; this only draws it. */
var TopBar = (function () {
  "use strict";

  var REFRESH_MS = 30000;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // "Exam Timetable · 2 waiting": waiting holds a count by tab key (exams, specials); a tab shows its own, only while something waits
  function tabLabel(item, waiting) {
    var label = item && item.label != null ? String(item.label) : "";
    var n = item && waiting && Object.prototype.hasOwnProperty.call(waiting, item.key) ? waiting[item.key] : 0;
    return n > 0 ? label + " · " + n + " waiting" : label;
  }

  // when the tabs do not fit on one line the bar steps down, fewest steps first (topbar.css): the school's name goes,
  // then the person's name gives way to the initials, last the tabs fold into one Menu button as on a phone
  var FIT = [[], ["tb-s1"], ["tb-s1", "tb-s2"], ["tb-s1", "tb-fold"]];
  var FIT_ALL = ["tb-s1", "tb-s2", "tb-fold"];
  // apply(classes) puts a step's classes on the bar, fits() measures; stops at the first step that fits and returns it
  function fit(apply, fits) {
    for (var i = 0; i < FIT.length - 1; i++) { apply(FIT[i]); if (fits()) return FIT[i]; }
    apply(FIT[FIT.length - 1]);
    return FIT[FIT.length - 1];
  }

  function isMore(ans, area) {
    return ((ans && ans.more) || []).some(function (m) { return m.key === area; });
  }

  // the name of the area the page belongs to, for the phone's bar
  function areaName(ans, here) {
    var found = "";
    ((ans && ans.tabs) || []).forEach(function (it) { if (it.key === here.area) found = tabLabel(it, ans.waiting); });
    return found || (isMore(ans, here.area) ? "More" : "");
  }

  // one link of the bar, the phone panel or the More menu; lit when it is the page's area (and not greyed)
  function link(it, cls, here) {
    var lit = it.key === here.area && !it.grey;
    return '<a class="' + cls + (lit ? " on" : "") + (it.grey ? " grey" : "") + '" href="' + esc(it.href) + '"' +
      (lit ? ' aria-current="page"' : "") + (it.grey ? ' title="' + esc(it.grey) + '"' : "") + ">";
  }

  function logo(ans) {
    var inner = '<span class="tb-mark" aria-hidden="true">▦</span><span class="tb-school">' + esc(ans && ans.school) + "</span>";
    return ans && ans.home ? '<a class="tb-logo" href="' + esc(ans.home) + '" aria-label="Home">' + inner + "</a>"
                           : '<span class="tb-logo">' + inner + "</span>";
  }

  function moreHtml(ans, here, open) {
    if (!ans.more || !ans.more.length) return "";
    var isOpen = open === "more";
    var h = '<span class="tb-pop"><button class="tb-tab' + (isMore(ans, here.area) ? " on" : "") +
      '" type="button" data-tb="more" aria-haspopup="true" aria-expanded="' + isOpen + '">More ▾</button>';
    if (isOpen) {
      h += '<div class="tb-dd tb-left">';
      ans.more.forEach(function (m) { h += link(m, "tb-item", here) + esc(m.label) + "</a>"; });
      h += "</div>";
    }
    return h + "</span>";
  }

  function whoLines(me) {
    return '<div class="tb-who"><span class="tb-who-name">' + esc(me.name) + "</span>" +
      (me.line ? '<span class="tb-who-line">' + esc(me.line) + "</span>" : "") +
      (me.via ? '<span class="tb-who-line">' + esc(me.via) + "</span>" : "") + "</div>";
  }

  function meHtml(ans, open) {
    if (ans.me) {
      var isOpen = open === "me";
      var h = '<span class="tb-pop"><button class="tb-chip" type="button" data-tb="me" aria-haspopup="true" aria-expanded="' + isOpen + '">' +
        '<span class="tb-av" aria-hidden="true">' + esc(ans.me.initials || "?") + '</span><span class="tb-name">' + esc(ans.me.name) + "</span></button>";
      if (isOpen) {
        h += '<div class="tb-dd">' + whoLines(ans.me) +
          (ans.me.password ? '<hr><a class="tb-item" href="/account/password">Change password</a>' : "") + "</div>";
      }
      return h + "</span>";
    }
    return ans.badge ? '<span class="tb-badge">' + esc(ans.badge) + "</span>" : "";
  }

  // the phone's panel: every tab, the More items under a heading, the person, Change password, Sign out
  function sheetHtml(ans, here) {
    var h = '<div class="tb-sheet" role="dialog" aria-label="Menu">';
    (ans.tabs || []).forEach(function (it) { h += link(it, "tb-tab", here) + esc(tabLabel(it, ans.waiting)) + "</a>"; });
    if (ans.more && ans.more.length) {
      h += '<div class="tb-lbl">More</div>';
      ans.more.forEach(function (m) { h += link(m, "tb-tab", here) + esc(m.label) + "</a>"; });
    }
    if (ans.me) {
      h += "<hr>" + whoLines(ans.me) + (ans.me.password ? '<a class="tb-tab" href="/account/password">Change password</a>' : "");
    } else if (ans.badge) {
      h += '<hr><div class="tb-who"><span class="tb-who-name">' + esc(ans.badge) + "</span></div>";
    }
    return h + '<hr><a class="tb-tab" href="/logout">Sign out</a></div>';
  }

  // the bar's inner HTML; here = {area, page}; open = "more" | "me" | "menu" | null
  function bar(ans, here, open) {
    here = here || {}; open = open || null;
    var h = logo(ans) + '<nav class="tb-tabs" aria-label="Main">';
    (ans.tabs || []).forEach(function (it) { h += link(it, "tb-tab", here) + esc(tabLabel(it, ans.waiting)) + "</a>"; });
    h += moreHtml(ans, here, open) + "</nav>";
    h += '<span class="tb-area">' + esc(areaName(ans, here)) + "</span>";
    h += '<span class="tb-right">' + meHtml(ans, open) + '<a class="tb-out" href="/logout">Sign out</a></span>';
    var menuOpen = open === "menu";
    h += '<button class="tb-burger" type="button" data-tb="menu" aria-expanded="' + menuOpen + '">' + (menuOpen ? "✕ Close" : "☰ Menu") + "</button>";
    return h + (menuOpen ? sheetHtml(ans, here) : "");
  }

  // the area's switch under the page title: links, only when the area has two or more pages the person can open
  function switchHtml(ans, here) {
    var pages = ans && ans.subs && here ? ans.subs[here.area] : null;
    if (!pages || pages.length < 2) return "";
    return pages.map(function (p) {
      var on = p.key === here.page;
      return '<a class="tb-sw' + (on ? " on" : "") + '" href="' + esc(p.href) + '"' + (on ? ' aria-current="page"' : "") + ">" + esc(p.label) + "</a>";
    }).join("");
  }

  // what the bar shows while the answer has not come, or cannot: the logo and a way out (a way in after a 401)
  function fallback(status) {
    return logo(null) + '<span class="tb-right">' +
      (status === 401 ? '<a class="tb-out" href="/login">Sign in</a>' : '<a class="tb-out" href="/logout">Sign out</a>') + "</span>";
  }

  // what a 30-second refresh does with its answer: a menu that is open is never redrawn under the person's hand
  function afterRefresh(open, status) {
    if (status === 401) return "signin";
    if (status !== 200) return "wait";
    return open ? "wait" : "redraw";
  }

  function mount() {
    var el = document.getElementById("topbar");
    if (!el) return;
    var here = { area: el.getAttribute("data-area") || "", page: el.getAttribute("data-page") || "" };
    var sw = document.getElementById("tbswitch");
    var st = { ans: null, open: null, timer: null, sig: null };
    var SW_NAMES = { relief: "Relief pages", exams: "Exams pages" };

    // measured on the page, so any tab names and any screen fit; a stand-in page without classList is left alone
    function refit() {
      if (!el.classList || !el.querySelector) return;
      fit(function (on) { FIT_ALL.forEach(function (c) { if (on.indexOf(c) >= 0) el.classList.add(c); else el.classList.remove(c); }); },
          function () {
            var nav = el.querySelector(".tb-tabs"), last = nav && nav.lastElementChild;
            return !last || last.getBoundingClientRect().right <= nav.getBoundingClientRect().right + 1;
          });
    }
    function layout() {
      var phone = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width:900px)").matches;
      return el.className + (phone ? " phone" : "");
    }

    function drawSwitch() {
      if (!sw) return;
      var h = st.ans ? switchHtml(st.ans, here) : "";
      sw.innerHTML = h;
      if (SW_NAMES[here.area]) sw.setAttribute("aria-label", SW_NAMES[here.area]);   /* the switch is a nav: it needs a name */
      if (h) sw.removeAttribute("hidden"); else sw.setAttribute("hidden", "");
    }
    // redraws the whole bar; keeps the keyboard where it was: on the toggle just used (focusKey), or on what had it inside the bar
    function draw(focusKey) {
      if (!st.ans) return;
      var a = document.activeElement, key = focusKey || null, href = null;
      if (!key && a && a !== el && el.contains(a)) {
        key = a.getAttribute("data-tb");
        if (!key) href = a.getAttribute("href");
      }
      el.innerHTML = bar(st.ans, here, st.open);
      refit();   /* before the focus goes back: a step tried on the way may hide the button that had it */
      var target = key ? el.querySelector('[data-tb="' + key + '"]') : null;
      if (!target && href) {
        var links = el.querySelectorAll("a");
        for (var i = 0; i < links.length; i++) if (links[i].getAttribute("href") === href) { target = links[i]; break; }
      }
      if (target) target.focus();
    }
    function failed(status) {
      st.ans = null; st.open = null; st.sig = null;
      el.innerHTML = fallback(status);
      refit();
      drawSwitch();
    }
    function ask(first) {
      return fetch("/api/topbar", { credentials: "same-origin", cache: "no-store" }).then(function (r) {
        if (!r.ok) return { status: r.status };
        return r.json().then(function (j) { return { status: 200, ans: j }; }, function () { return { status: 0 }; });
      }, function () { return { status: 0 }; }).then(function (res) {
        if (first) {
          if (res.status !== 200) return failed(res.status);
          st.ans = res.ans; st.sig = JSON.stringify(res.ans); draw(); drawSwitch();
          if (st.ans.waiting !== null) st.timer = setInterval(function () { ask(false); }, REFRESH_MS);
          return;
        }
        var what = afterRefresh(st.open, res.status);
        if (what === "signin") { clearInterval(st.timer); failed(401); }
        else if (what === "redraw") {
          var sig = JSON.stringify(res.ans);
          if (sig === st.sig) return;   /* nothing changed: no redraw, so a click between mousedown and mouseup is not lost */
          st.ans = res.ans; st.sig = sig; draw();
        }
      });
    }

    el.innerHTML = fallback(0);
    refit();
    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("resize", function () {   /* resize comes at most once a frame: measured at once */
        var was = layout();
        refit();
        if (st.open && layout() !== was) { st.open = null; draw(); }   /* a menu of the other layout would stay open out of sight */
      });
    }
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) document.fonts.ready.then(refit);   /* a late font changes the widths */
    el.addEventListener("click", function (e) {
      e.tbHandled = true;   /* the redraw below detaches the clicked element: the document's handler must not take it for a click outside */
      var tog = e.target.closest ? e.target.closest("[data-tb]") : null;
      if (tog && st.ans) {
        var which = tog.getAttribute("data-tb");
        st.open = st.open === which ? null : which;
        draw(which);
        return;
      }
      var a = e.target.closest ? e.target.closest("a") : null;
      if (a && st.open) { st.open = null; draw(); }
    });
    document.addEventListener("click", function (e) {
      if (e.tbHandled) return;
      if (st.open && !el.contains(e.target)) { st.open = null; draw(); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape" || !st.open) return;
      var was = st.open;
      st.open = null; draw(was);
    });
    ask(true);
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
  }

  return { esc: esc, bar: bar, switchHtml: switchHtml, fallback: fallback, tabLabel: tabLabel, afterRefresh: afterRefresh, fit: fit, mount: mount };
})();
if (typeof module !== "undefined") module.exports = TopBar;
