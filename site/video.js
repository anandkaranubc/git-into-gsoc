// The video pages (scripts/build_videos.py). Every link here works without this script: a
// thumbnail, chapter or transcript time opens YouTube at that second. With it:
// - pressing the picture swaps in YouTube's player, so nothing loads from YouTube until the
//   visitor asks for the video (docs/privacy.md);
// - a chapter or transcript time starts the player there, or seeks it if it is playing;
// - while it plays, the current chapter and transcript paragraph are marked;
// - a link with ?t=160 (search results, shared links) or #t-160 starts at 2:40;
// - chapter links and code blocks can be copied, and the transcript searched;
// - on the videos index, the question box finds the chapter or Short that answers it.
(function () {
  if (typeof document === "undefined") {
    // Under Node, for the parity test: only the ranking, no page.
    module.exports = { ranker: ranker };
    return;
  }
  var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var PLAYER = "https://www.youtube-nocookie.com";

  function plain(event) {
    return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
  }
  function stamp(at) {
    var h = Math.floor(at / 3600), m = Math.floor((at % 3600) / 60), s = String(at % 60).padStart(2, "0");
    return h ? h + ":" + String(m).padStart(2, "0") + ":" + s : m + ":" + s;
  }
  // A button's changing text is not read out, so a status line says what happened.
  var said = document.createElement("p");
  said.className = "visually-hidden";
  said.setAttribute("role", "status");
  document.body.append(said);
  function copy(text, button, done) {
    // Kept once: a second press within the reset time took "copied" for the button's own name.
    var old = button._name = button._name || button.textContent;
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(
      function () {
        button.textContent = done;
        said.textContent = "";
        setTimeout(function () { said.textContent = button.hasAttribute("data-share") ? "Link copied" : "Copied"; }, 50);
      },
      function () { button.textContent = "press ctrl+c"; window.prompt("Copy this link", text); }
    ).then(function () { setTimeout(function () { button.textContent = old; }, 1600); });
  }

  // Copy buttons: a code block's command, or a link to one chapter.
  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-copy-code], [data-share]");
    if (!button) return;
    if (button.hasAttribute("data-copy-code")) {
      copy(button.nextElementSibling.textContent.trim(), button, "copied");
    } else {
      // The chapter's name travels with the link: a shared page preview shows only the video's title.
      var name = button.parentNode.querySelector(".name");
      var at = button.parentNode.querySelector("a.at");
      copy((name ? name.textContent + " (" + at.firstChild.textContent + "): " : "") +
        location.origin + location.pathname + "?t=" + button.getAttribute("data-share"), button, "copied");
    }
  });

  // On a narrow page the chapters would push the notes far down: they start folded there.
  // Beside the notes (under the picture, in the column that stays put) they stay open, and
  // open again when a window is widened into that layout. Without this script they are open.
  var list = document.querySelector("details.chapters-box");
  function beside() { return getComputedStyle(list.parentNode).position === "sticky"; }
  if (list && !beside()) list.open = false;
  if (list) list.addEventListener("toggle", function () { if (!list.open && beside()) list.open = true; });
  if (list) window.addEventListener("resize", function () { if (!list.open && beside()) list.open = true; });
  var box = document.querySelector(".player[data-video]");
  if (box) player(box);
  var moments = document.getElementById("moments");
  if (moments) ask(JSON.parse(moments.textContent));
  var finder = document.querySelector("[data-find]");
  if (finder) find(finder);

  function player(box) {
    var id = box.getAttribute("data-video");
    var frame = null;
    var marks = Array.prototype.slice.call(document.querySelectorAll("[data-at]"));

    // YouTube drops a command sent before its player is ready, so a chapter pressed just after
    // Play was lost and the video ran from the start. The last one waits for the first answer.
    var ready = false, wanted = null, pressed = null;
    function play(at) {
      if (frame) {
        closed = false;
        idle = false;
        settle();
        if (!ready) { wanted = at; return; }
        // Already playing: move the player instead of reloading it.
        send("seekTo", [at, true]);
        send("playVideo", []);
        return;
      }
      frame = document.createElement("iframe");
      // youtube-nocookie.com is YouTube's privacy-enhanced embed. The player refuses to start
      // (error 153) without a Referer, so the policy names the one browsers send by default.
      // enablejsapi lets the page read the time to mark the current chapter, with no extra script.
      frame.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0&playsinline=1&enablejsapi=1" +
        "&origin=" + encodeURIComponent(location.origin) + (at ? "&start=" + at : "");
      frame.title = box.getAttribute("data-title");
      frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
      frame.referrerPolicy = "strict-origin-when-cross-origin";
      frame.allowFullscreen = true;
      frame.addEventListener("load", function () {
        // Asks the player to post its state; without this it says nothing to the page.
        frame.contentWindow.postMessage(JSON.stringify({ event: "listening", id: 1, channel: "widget" }), PLAYER);
      });
      box.replaceChildren(frame);
      box.classList.add("playing");
      frame.focus();
      dock();
    }
    // While it plays and its place has scrolled away, the player docks in a corner, so a time
    // clicked deep in the notes seeks it there instead of jumping the reader back up the page.
    // It docks only while it plays. A player paused in its place, or one YouTube has not
    // started, stays there: docked, it followed the reader down the page and covered a third
    // of a phone's screen. One paused in its corner stays in the corner, to be played again.
    var docked = false, away = false, closed = false, idle = false;
    function settle() {
      var was = docked;
      docked = away && !closed && (was || !idle);
      box.classList.toggle("docked", docked);
      if (!docked || was) return;
      uncover();
      // A smooth scroll is still on its way to the link when the player docks.
      window.addEventListener("scrollend", uncover, { once: true });
    }
    // The room kept clear for the player starts when it docks. One key press can jump to the
    // footer first, and the player then landed on the link that had just been focused.
    function uncover() {
      var link = document.activeElement;
      if (!docked || !link || box.contains(link)) return;
      var a = link.getBoundingClientRect(), b = frame.getBoundingClientRect();
      var top = box.querySelector(".undock").getBoundingClientRect().top;
      if (a.width && a.right > b.left && a.bottom > top && a.top < innerHeight) link.scrollIntoView({ block: "nearest" });
    }
    function dock() {
      if (!window.IntersectionObserver || box.classList.contains("vertical")) return;
      var undock = document.createElement("div");
      undock.className = "undock";
      function tool(text, act) {
        var button = document.createElement("button");
        button.type = "button";
        button.textContent = text;
        button.addEventListener("click", act);
        undock.append(button);
      }
      tool("back to the player", function () {
        box.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "center" });
      });
      // Closed until its place is back in view, or a time in the notes is pressed.
      tool("pause and close", function () {
        send("pauseVideo", []);
        wanted = null;
        closed = true;
        // The pressed button is about to vanish, and focus would fall back to the page's top.
        (pressed || frame).focus({ preventScroll: true });
        settle();
      });
      box.append(undock);
      new IntersectionObserver(function (entries) {
        // The newest: a jump up and back down between two frames brings both changes at once,
        // and read from the older one the player stayed out of its corner.
        away = !entries[entries.length - 1].isIntersecting;
        if (!away) closed = false;
        settle();
      }, { threshold: 0.25 }).observe(box);
    }
    function send(func, args) {
      frame.contentWindow.postMessage(JSON.stringify({ event: "command", func: func, args: args }), PLAYER);
    }

    var last = -1;
    window.addEventListener("message", function (event) {
      if (!frame || event.source !== frame.contentWindow) return;
      var data;
      try { data = JSON.parse(event.data); } catch (e) { return; }
      if (!ready && data && (data.event === "onReady" || data.info)) {
        ready = true;
        if (closed) send("pauseVideo", []);
        else if (wanted !== null) play(wanted);
      }
      // YouTube's states: -1 not started, 0 ended, 1 playing, 2 paused, 3 buffering, 5 cued.
      var state = data && data.info && data.info.playerState;
      if (typeof state === "number") {
        var rest = state !== 1 && state !== 3;
        if (rest !== idle) {
          idle = rest;
          if (!idle) settle();
        }
      }
      var time = data && data.info && data.info.currentTime;
      if (typeof time !== "number") return;
      var now = Math.floor(time);
      if (now === last) return;
      last = now;
      mark(now);
    });
    // On a wide page the chapters scroll inside their own box beside the notes: the playing
    // chapter is brought to its middle, or its lime mark was out of sight after the third row.
    function reveal(row) {
      var list = row.closest(".chapters-box");
      if (!list || list.scrollHeight <= list.clientHeight + 1) return;
      list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top - (list.clientHeight - row.offsetHeight) / 2;
    }
    function mark(now) {
      // The last chapter row and the last transcript paragraph that started before now.
      var current = {};
      marks.forEach(function (el) {
        var group = el.tagName;
        if (Number(el.getAttribute("data-at")) <= now) current[group] = el;
      });
      marks.forEach(function (el) {
        var on = current[el.tagName] === el;
        if (on && !el.classList.contains("now") && el.tagName === "LI") reveal(el);
        el.classList.toggle("now", on);
        var link = el.tagName === "LI" ? el.querySelector("a.at") : null;
        if (link && on) link.setAttribute("aria-current", "true");
        else if (link) link.removeAttribute("aria-current");
      });
    }

    // A deep link: ?t=160 (Google's key moments, shared chapter links) or #t-160 (Shorts' links).
    // Whole seconds only: "?t=-5" or "?t=12.5" from a hand-edited link starts at the beginning.
    var query = /^\d+$/.test(new URLSearchParams(location.search).get("t") || "") ? Number(new URLSearchParams(location.search).get("t")) : 0;
    var start = query || Number((/^#t-(\d+)$/.exec(location.hash) || [])[1]) || 0;
    if (start) {
      var facade = box.querySelector(".facade");
      facade.href += (facade.href.indexOf("?") > -1 ? "&" : "?") + "t=" + start + "s";
      facade.querySelector(".play small").textContent = "from " + stamp(start);
      var spoken = facade.querySelector(".visually-hidden");
      spoken.textContent = spoken.textContent.replace(/^Play [\d:]+(?=: )/, "Play from " + stamp(start));
      mark(start);
      var row = document.querySelector("li.now[data-at]");
      if (row) row.classList.add("linked");
    }

    box.addEventListener("click", function (event) {
      if (!plain(event) || !event.target.closest(".facade")) return;
      event.preventDefault();
      play(start);
    });

    document.addEventListener("click", function (event) {
      var link = event.target.closest ? event.target.closest("a[data-seek]") : null;
      if (!link || !plain(event)) return;
      event.preventDefault();
      pressed = link;
      play(Number(link.getAttribute("data-seek")) || 0);
      if (!docked) box.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest" });
    });
  }

  function find(input) {
    var holder = input.closest(".find");
    var details = input.closest("details");
    var found = holder.querySelector(".found");
    var rows = Array.prototype.slice.call(details.querySelectorAll("h3, p[data-at]"));
    holder.hidden = false;
    var wait;
    input.addEventListener("input", function () {
      clearTimeout(wait);
      wait = setTimeout(filter, 300);
    });
    function filter() {
      var q = input.value.trim().toLowerCase();
      var shown = 0, heading = null;
      rows.forEach(function (row) {
        // A heading shows with the first match under it: all 14 once stayed and hid the match.
        if (row.tagName === "H3") { heading = row; row.hidden = !!q; return; }
        var hit = !q || row.textContent.toLowerCase().indexOf(q) > -1;
        row.hidden = !hit;
        if (hit) shown++;
        if (hit && heading) heading.hidden = false;
      });
      found.textContent = q ? shown + (shown === 1 ? " paragraph" : " paragraphs") : "";
    }
  }

  // The question box on the videos index. It ranks as `git-into-gsoc videos` does
  // (src/git_into_gsoc/videos.py), with the same word tables, which the build writes into
  // the page: the share of the question's words a moment's title or questions contain, ties
  // going to the closest single title or question, the rarer words, then a video's chapter.
  // Pure ranking, shared by the question box and the parity test (tests/unit/test_build_videos.py).
  function ranker(data) {
    var items = data.items;
    var stop = {};
    data.stop.forEach(function (w) { stop[w] = true; });
    var same = data.same;
    var has = Object.prototype.hasOwnProperty;
    function words(text) {
      var out = Object.create(null);
      (text.toLowerCase().match(/[a-z0-9]+/g) || []).forEach(function (w) {
        if (has.call(stop, w) || w.length < 2) return;
        if (has.call(same, w)) { out[same[w]] = 1; return; }
        if (/ies$/.test(w) && w.length > 4) w = w.slice(0, -3) + "y";
        else if (/ing$/.test(w) && w.length > 5) w = w.slice(0, -3);
        else if (/s$/.test(w) && !/ss$/.test(w) && w.length > 3) w = w.slice(0, -1);
        out[has.call(same, w) ? same[w] : w] = 1;
      });
      return out;
    }
    var known = {}, keys = {}, df = {};
    items.forEach(function (item) {
      item.p = item.t.map(words);
      item.k = Object.assign.apply(null, [Object.create(null)].concat(item.p));
      (item.t.join(" ").toLowerCase().match(/[a-z0-9]+/g) || []).forEach(function (w) { known[w] = true; });
      Object.keys(item.k).forEach(function (w) { keys[w] = true; df[w] = (df[w] || 0) + 1; });
    });
    Object.keys(same).forEach(function (w) { known[w] = true; });
    function near(a, b) {
      if (a === b || Math.abs(a.length - b.length) > 1) return false;
      if (a.length === b.length) {
        var diff = [];
        for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) diff.push(i);
        return diff.length === 1 || (diff.length === 2 && diff[1] === diff[0] + 1 && a[diff[0]] === b[diff[1]] && a[diff[1]] === b[diff[0]]);
      }
      var short = a.length < b.length ? a : b, long = a.length < b.length ? b : a;
      for (var j = 0; j < long.length; j++) if (long.slice(0, j) + long.slice(j + 1) === short) return true;
      return false;
    }
    // A mistyped word of six letters or more that matches nothing, one edit from words that
    // all mean the same thing, is read as that word ("orgnization", "propsal").
    function spell(text) {
      return (text.toLowerCase().match(/[a-z0-9]+/g) || []).map(function (w) {
        if (w.length < 6 || has.call(known, w) || Object.keys(words(w)).some(function (k) { return keys[k]; })) return w;
        var close = Object.keys(known).filter(function (v) { return near(w, v); }).sort();
        var meanings = {};
        close.forEach(function (v) { meanings[Object.keys(words(v)).sort().join(" ")] = 1; });
        return close.length && Object.keys(meanings).length === 1 ? close[0] : w;
      }).join(" ");
    }
    function rank(question) {
      var asked = Object.keys(words(spell(question)));
      if (!asked.length) return [];
      var scored = [];
      items.forEach(function (item) {
        var hits = asked.filter(function (w) { return item.k[w]; });
        var share = hits.length / asked.length;
        var weight = hits.reduce(function (sum, w) { return sum + Math.log(items.length / df[w]); }, 0);
        if (share < 0.5) return;
        var close = Math.max.apply(null, item.p.map(function (phrase) {
          var both = hits.filter(function (w) { return phrase[w]; }).length;
          return both / (Object.keys(phrase).length + hits.length - both);
        }));
        scored.push([share, close, weight, item.v === "Short" ? 0 : 1, item]);
      });
      scored.sort(function (a, b) { return b[0] - a[0] || b[1] - a[1] || b[2] - a[2] || b[3] - a[3]; });
      return scored.map(function (row) { return row[4]; });
    }
    return { rank: rank };
  }

  function ask(data) {
    var rank = ranker(data).rank;
    var form = document.querySelector("form.find-moment");
    var input = form.querySelector("input");
    var list = form.querySelector(".answers");
    // One short status for screen readers, instead of re-reading every answer on each keystroke.
    var status = form.querySelector("[data-count]");
    form.hidden = false;
    form.addEventListener("submit", function (event) { event.preventDefault(); });
    form.querySelectorAll("[data-try]").forEach(function (button) {
      button.addEventListener("click", function () {
        input.value = button.textContent;
        run();
        input.focus();
      });
    });
    var timer;
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(run, 120);
    });
    function run() {
      var found = input.value.trim() ? rank(input.value) : [];
      list.replaceChildren();
      status.textContent = "";
      if (!input.value.trim()) return;
      if (!found.length) {
        var none = document.createElement("li");
        none.className = "none";
        none.append("No chapter answers that yet. ");
        var guide = document.createElement("a");
        guide.href = "../docs/";
        guide.textContent = "Try the written guide";
        none.append(guide, ", or ask under a video on YouTube.");
        list.append(none);
        status.textContent = "No chapter answers that yet.";
        // Counted once a visit, never with the words: which questions the videos miss.
        if (!run.missed && window.goatcounter && window.goatcounter.count) {
          run.missed = true;
          window.goatcounter.count({ path: "videos/none", event: true });
        }
        return;
      }
      var shown = Math.min(found.length, 5);
      status.textContent = shown + (shown === 1 ? " answer" : " answers");
      found.slice(0, 5).forEach(function (item) {
        var li = document.createElement("li");
        var a = document.createElement("a");
        a.href = item.u;
        a.setAttribute("data-out", "video/ask");
        if (item.s) {
          a.setAttribute("data-short", item.s);
          a.setAttribute("data-title", item.n);
          a.setAttribute("data-full", item.u);
          a.setAttribute("aria-haspopup", "dialog");
        }
        var time = document.createElement("span");
        time.className = "at";
        time.textContent = item.a || "short";
        var name = document.createElement("span");
        name.className = "name";
        name.textContent = item.n;
        var where = document.createElement("small");
        where.textContent = item.v === "Short" ? "Short, " + item.l : item.v + ", " + item.l;
        a.append(time, name, where);
        li.append(a);
        list.append(li);
      });
    }
  }
})();
