// Search on its own page, /search/ (#30, #44). Pagefind's UI and index are written into
// pagefind/ by the build; the UI takes its Hebrew text and right-to-left layout
// from <html lang="he">, and its links follow wherever pagefind/ is served.
(function () {
  "use strict";
  var element = document.getElementById("search");
  if (!element || typeof PagefindUI === "undefined") {
    return;
  }
  new PagefindUI({
    element: element,
    showImages: false,
    showSubResults: false,
    excerptLength: 20,
  });
})();
