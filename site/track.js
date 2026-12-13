// A few actions that page views cannot show: which install route a visitor takes, whether the
// start page gets as far as results, which links are followed off an organization page, which
// pages send visitors to the start page or a video, whether a video gets played, and whether the
// organization filters get used.
// Each name answers one question listed in CONTRIBUTING.md ("Measuring the site"). Nothing a
// visitor typed is ever sent.
(function () {
  function count(name) {
    // count.js loads async; a click before it arrives is dropped, not queued.
    if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: name, event: true });
  }
  document.addEventListener("click", function (event) {
    var hit = event.target.closest ? event.target.closest("a[href], button[data-copy]") : null;
    if (!hit) return;
    if (hit.hasAttribute("data-copy")) {
      var term = hit.closest(".term");
      var shown = term && term.querySelector("pre:not([hidden])");
      count("copy/" + (shown && shown.id ? shown.id.replace("panel-", "") : "setup"));
      return;
    }
    var out = hit.getAttribute("data-out");
    if (out) count(out);
    else if (hit.host && hit.host !== location.host) count("out/" + hit.host.replace(/^www\./, ""));
    else if (/\/start\/$/.test(hit.pathname)) count("to-start/" + where());
    else if (/^\/videos\//.test(hit.pathname) && !/^\/videos\//.test(location.pathname)) count("to-video/" + where());
  });
  // The page's kind, not its address: 180 organization pages would be 180 names.
  function where() {
    var path = location.pathname;
    if (path === "/") return "home";
    if (path === "/orgs/") return "orgs";
    if (path.indexOf("/orgs/") === 0) return "org";
    if (path.indexOf("/docs/") === 0) return "docs";
    if (path.indexOf("/videos/") === 0) return "video";
    return "other";
  }
  var filtered = false;
  function filterUsed() { if (!filtered) { filtered = true; count("orgs/filter"); } }
  var search = document.getElementById("org-search");
  if (search) search.addEventListener("input", filterUsed);
  // The categories are the buttons beside the wall of doors. This used to look for a
  // select with the id org-category, which no page has, so choosing a category sent nothing.
  document.querySelectorAll("[data-tech-chip], .lane .cat").forEach(function (button) { button.addEventListener("click", filterUsed); });
  // The home page's first question is a form, not a link, so the click handler above never saw it.
  var ask = document.querySelector("form.ask");
  // Once: Enter pressed again while the door opens is the same visit to the start page.
  if (ask) ask.addEventListener("submit", function () { count("to-start/" + where()); }, { once: true });
  // The videos index's question box: whether people search at all, once a visit. The words
  // stay in the browser; which answer they open is counted by its link (video/ask).
  var moments = document.querySelector("form.find-moment input");
  if (moments) moments.addEventListener("input", function () { count("videos/search"); }, { once: true });
  // The start page says when the visitor starts a run with answers and when that run shows
  // organizations (scripts/build_site.py), so results divided by submits is how often a run
  // finishes. Counting the form's own submit event also counted presses with nothing filled
  // in, and results were counted once per visit however many runs there were.
  var form = document.getElementById("start-form");
  if (form) {
    form.addEventListener("gig-run", function () { count("start/submit"); });
    form.addEventListener("gig-results", function () { count("start/results"); });
  }
})();
