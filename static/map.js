/* CivicPulse report map: marker and heat-map modes. */
(function () {
  "use strict";
  const mapElement = document.getElementById("issueMap");
  if (!mapElement) return;
  const markerButton = document.getElementById("markersMode");
  const heatButton = document.getElementById("heatMode");
  const expandButton = document.getElementById("expandMap");
  const countElement = document.getElementById("mapCount");
  const dataElement = document.getElementById("civicpulse-map-data");
  const showMessage = (message) => { mapElement.innerHTML = `<div class="map-load-message">${message}</div>`; };
  if (!window.L) { showMessage("Map library unavailable. Check your internet connection and refresh."); return; }

  let reports;
  try { reports = JSON.parse(dataElement ? dataElement.textContent : "[]"); }
  catch (error) { console.error("Could not parse CivicPulse map data", error); showMessage("Map data could not be read. Refresh the dashboard."); return; }

  reports = reports.filter((item) => Number.isFinite(Number(item.lat)) && Number.isFinite(Number(item.lng))
    && Number(item.lat) >= -90 && Number(item.lat) <= 90
    && Number(item.lng) >= -180 && Number(item.lng) <= 180);
  if (countElement) countElement.textContent = `${reports.length} GEO-LOCATED REPORTS`;

  const map = L.map(mapElement).setView([22.7196, 75.8577], 12);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: "© OpenStreetMap contributors"
  }).addTo(map);

  const colours = { "Pending": "#f3a63b", "In Progress": "#6178ff", "Resolved": "#37b98a" };
  const markers = L.layerGroup().addTo(map);
  let heat = null;
  const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);

  reports.forEach((report) => {
    const icon = L.divIcon({ className: "", html: `<div class="map-marker" style="--marker:${colours[report.status] || "#8b95a5"}"></div>`, iconSize: [20, 20], iconAnchor: [10, 10] });
    const popup = `<div class="map-popup"><small>REPORT #${escapeHtml(report.id)}</small><b>${escapeHtml(report.category)}</b><span>${escapeHtml(report.location)}</span><p>${escapeHtml(report.description)}</p><em>${escapeHtml(report.status)} · Priority ${escapeHtml(report.priority)}</em></div>`;
    L.marker([Number(report.lat), Number(report.lng)], { icon }).bindPopup(popup).addTo(markers);
  });

  if (reports.length) {
    map.fitBounds(L.latLngBounds(reports.map((item) => [Number(item.lat), Number(item.lng)])), { padding: [25, 25], maxZoom: 15 });
  } else {
    console.info("CivicPulse: no reports currently have valid map coordinates.");
  }

  function setActive(mode) {
    markerButton?.classList.toggle("active", mode === "pins");
    heatButton?.classList.toggle("active", mode === "heat");
  }
  function showPins() {
    if (heat && map.hasLayer(heat)) map.removeLayer(heat);
    if (!map.hasLayer(markers)) markers.addTo(map);
    setActive("pins");
  }
  function showHeat() {
    if (typeof L.heatLayer !== "function") {
      console.error("Leaflet.heat plugin did not load.");
      showPins();
      return;
    }
    if (map.hasLayer(markers)) map.removeLayer(markers);
    if (!heat) {
      const points = reports.map((item) => [Number(item.lat), Number(item.lng), Math.max(0.2, Math.min(1, Number(item.priority || 20) / 100))]);
      heat = L.heatLayer(points, { radius: 32, blur: 22, maxZoom: 16, minOpacity: 0.35 });
    }
    heat.addTo(map);
    setActive("heat");
  }
  markerButton?.addEventListener("click", showPins);
  heatButton?.addEventListener("click", showHeat);
  expandButton?.addEventListener("click", () => {
    document.querySelector(".map-dashboard")?.classList.toggle("map-expanded");
    window.setTimeout(() => map.invalidateSize(), 300);
  });
  window.setTimeout(() => map.invalidateSize(), 350);
})();
