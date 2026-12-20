// The map page (#29): a pin for every place, each linking to its post.
// With ?article=<slug> (#42) or ?line=<key> (#43) only those places are shown.
// Place data is written into the page by the build; tiles come from OpenStreetMap.
(function () {
  "use strict";
  var element = document.getElementById("map");
  var data = document.getElementById("places");
  if (!element || !data || typeof L === "undefined") {
    return;
  }
  var places = JSON.parse(data.textContent);
  // A page links here with ?article=<slug> or ?line=<key> to show only that article's
  // or that line's places.
  var query = new URLSearchParams(location.search);
  var article = query.get("article");
  var line = query.get("line");
  var lineNames = JSON.parse(element.dataset.lines || "{}");
  var chosen = places.filter(function (place) {
    return (article && place.slug === article) || (line && place.lines.indexOf(line) !== -1);
  });
  if (chosen.length) {
    places = chosen;
    var note = document.createElement("p");
    note.className = "map-filter";
    note.append("מוצגים רק המקומות של ", article ? places[0].post : lineNames[line] || line, ". ");
    var all = document.createElement("a");
    all.href = location.pathname;
    all.textContent = "כל המקומות";
    note.append(all);
    element.before(note);
  }
  var accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();

  var map = L.map(element, { scrollWheelZoom: false });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);

  var bounds = [];
  places.forEach(function (place) {
    var popup = document.createElement("div");
    popup.className = "map-popup";
    popup.dir = "rtl";
    var name = document.createElement("strong");
    name.dir = "ltr";
    name.textContent = place.name;
    var link = document.createElement("a");
    link.href = place.href;
    link.textContent = place.post;
    popup.append(name, document.createElement("br"), link);

    L.circleMarker([place.lat, place.lon], {
      radius: 8,
      color: "#ffffff",
      weight: 2,
      fillColor: accent || "#b3261e",
      fillOpacity: 1,
    })
      .bindPopup(popup)
      .addTo(map);
    bounds.push([place.lat, place.lon]);
  });
  map.fitBounds(bounds, { padding: [24, 24], maxZoom: 16 });
})();
