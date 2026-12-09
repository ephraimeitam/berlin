// The map page (#29): a pin for every place, each linking to its post.
// Place data is written into the page by the build; tiles come from OpenStreetMap.
(function () {
  "use strict";
  var element = document.getElementById("map");
  var data = document.getElementById("places");
  if (!element || !data || typeof L === "undefined") {
    return;
  }
  var places = JSON.parse(data.textContent);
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
  map.fitBounds(bounds, { padding: [24, 24] });
})();
