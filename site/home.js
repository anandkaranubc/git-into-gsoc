// The home page's own behaviour: typing walks the visitor through the door, and Enter steps in.
// An enhancement: without it the form still goes to the start page.
(function () {
  "use strict";
  var ask = document.querySelector(".ask");
  var STEPS_TO_DOOR = 12;   // characters typed before the cursor reaches the threshold
  if (!ask) return;
  var input = ask.elements.know;
  input.addEventListener("input", function () {
    if (window.gigScene) window.gigScene.walk(input.value.trim().length / STEPS_TO_DOOR);
  });
  // The first answer travels in the URL fragment, which browsers never send to a
  // server, so "your answers stay on your computer" holds. Without JavaScript the
  // form falls back to a query string.
  ask.addEventListener("submit", function (e) {
    e.preventDefault();
    var v = input.value.trim();
    var href = ask.getAttribute("action") + (v ? "#know=" + encodeURIComponent(v) : "");
    var go = function () { location.href = href; };
    if (window.gigScene) window.gigScene.enter(go); else go();
  });
})();
