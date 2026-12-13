// A link to a video moment plays it over the page instead of leaving it, so a visitor reading
// the steps keeps their place. Two kinds of link, both written by scripts/build_site.py and
// scripts/build_videos.py:
// - data-short="ID": a Short, played upright;
// - data-clip="ID" data-start="160": a chapter of a long video, played from that second.
// Nothing loads from YouTube until the click (docs/privacy.md). Under the player, one link
// opens the full page at that moment (data-full). Without this script, or in a browser
// without <dialog>, the link itself opens that page.
(function () {
  if (!window.HTMLDialogElement) return;
  var dialog, box, more, close, opener;

  function build() {
    dialog = document.createElement("dialog");
    dialog.className = "short-player";
    box = document.createElement("div");
    box.className = "frame";
    var bar = document.createElement("p");
    bar.className = "bar";
    more = document.createElement("a");
    more.setAttribute("data-out", "short/full");
    close = document.createElement("button");
    close.type = "button";
    close.textContent = "close";
    close.addEventListener("click", function () { dialog.close(); });
    bar.append(more, close);
    dialog.append(box, bar);
    // The dialog is exactly the size of its contents, so a click on the dialog itself is a
    // click on the dimmed page around it.
    dialog.addEventListener("click", function (event) { if (event.target === dialog) dialog.close(); });
    // Removing the player is what stops the sound.
    dialog.addEventListener("close", function () {
      box.replaceChildren();
      // Back to the link that opened it, so a keyboard user keeps their place in the page.
      if (opener && document.contains(opener)) opener.focus();
    });
    document.body.append(dialog);
  }

  function stamp(at) {
    return Math.floor(at / 60) + ":" + String(at % 60).padStart(2, "0");
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest ? event.target.closest("a[data-short], a[data-clip]") : null;
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    // On a video's own page a chapter of that same video seeks its player instead (video.js).
    var here = document.querySelector(".player[data-video]");
    if (here && here.getAttribute("data-video") === link.getAttribute("data-clip")) return;
    event.preventDefault();
    if (!dialog) build();
    opener = link;
    // One voice at a time: the home page film stops if it was playing.
    document.querySelectorAll("video").forEach(function (video) { video.pause(); });
    document.querySelectorAll(".player iframe").forEach(function (frame) {
      frame.contentWindow.postMessage(JSON.stringify({ event: "command", func: "pauseVideo", args: [] }), "https://www.youtube-nocookie.com");
    });
    var clip = link.getAttribute("data-clip");
    var start = Number(link.getAttribute("data-start")) || 0;
    var frame = document.createElement("iframe");
    // The same privacy-enhanced embed and Referer policy as site/video.js (error 153 without it).
    frame.src = "https://www.youtube-nocookie.com/embed/" + (clip || link.getAttribute("data-short")) +
      "?autoplay=1&rel=0&playsinline=1" + (start ? "&start=" + start : "");
    frame.title = link.getAttribute("data-title");
    frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    frame.allowFullscreen = true;
    box.replaceChildren(frame);
    dialog.classList.toggle("wide", Boolean(clip));
    var full = link.getAttribute("data-full");
    var at = Number((/[?&]t=(\d+)|#t-(\d+)/.exec(full) || []).slice(1).join("")) || 0;
    more.href = full;
    // A chapter links to its page with the chapters and notes; a Short to the longer video
    // that goes deeper, at the moment, or else to its own page.
    if (clip) more.textContent = "Chapters, notes and transcript";
    else more.textContent = at ? "Go deeper: the full video from " + stamp(at) : "Read the answer";
    dialog.setAttribute("aria-label", frame.title);
    dialog.showModal();
    // Not the player: keys pressed inside YouTube's frame never reach this page, so Escape
    // would stop closing the dialog. The player is one Tab away.
    close.focus();
  });
})();
