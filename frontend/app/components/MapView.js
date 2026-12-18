"use client";

import { useEffect, useRef } from "react";
import "leaflet/dist/leaflet.css";

const BANDA = [5.5483, 95.3238];

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function osmKey(w) {
  return `${w.osm_type}/${w.osm_id}`;
}

/**
 * Peta Leaflet + OpenStreetMap.
 * `items` = warkop KopiKu, `discoveryItems` = hasil penemuan OSM (opsional).
 * `onBoundsChange` menerima bbox area yang sedang terlihat.
 */
export default function MapView({
  items,
  pos,
  activeId,
  onSelect,
  className = "",
  discoveryItems = [],
  discoveryActiveKey = null,
  onSelectDiscovery,
  onBoundsChange,
}) {
  const el = useRef(null);
  const state = useRef({
    map: null,
    L: null,
    layer: null,
    discLayer: null,
    markers: new Map(),
    discMarkers: new Map(),
    me: null,
  });
  const fitted = useRef("");
  const onBoundsRef = useRef(onBoundsChange);
  onBoundsRef.current = onBoundsChange;

  // buat peta sekali
  useEffect(() => {
    let cancelled = false;
    import("leaflet").then((mod) => {
      if (cancelled || !el.current || state.current.map) return;
      const L = mod.default || mod;
      const map = L.map(el.current, { zoomControl: false, attributionControl: true }).setView(BANDA, 12);
      L.control.zoom({ position: "bottomright" }).addTo(map);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(map);

      const emitBounds = () => {
        const b = map.getBounds();
        onBoundsRef.current?.({
          south: b.getSouth(),
          west: b.getWest(),
          north: b.getNorth(),
          east: b.getEast(),
        });
      };
      map.on("moveend", emitBounds);

      state.current = {
        ...state.current,
        map,
        L,
        layer: L.layerGroup().addTo(map),
        discLayer: L.layerGroup().addTo(map),
      };
      setTimeout(() => {
        map.invalidateSize();
        emitBounds();
      }, 50);
      render();
    });
    return () => {
      cancelled = true;
      state.current.map?.remove();
      state.current = {
        map: null,
        L: null,
        layer: null,
        discLayer: null,
        markers: new Map(),
        discMarkers: new Map(),
        me: null,
      };
      fitted.current = "";
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function render() {
    const { map, L, layer, discLayer } = state.current;
    if (!map) return;
    layer.clearLayers();
    discLayer.clearLayers();
    state.current.markers = new Map();
    state.current.discMarkers = new Map();

    items.forEach((w) => {
      const icon = L.divIcon({
        className: "pin-wrap",
        html: `<span class="pin ${w.status_buka ? "" : "pin-closed"}" data-id="${w.id}"><i></i><em>${esc(w.nama)}</em></span>`,
        iconSize: [0, 0],
      });
      const m = L.marker([w.latitude, w.longitude], { icon, keyboard: true, title: w.nama }).addTo(layer);
      m.on("click", () => onSelect?.(w.id));
      state.current.markers.set(w.id, m);
    });

    discoveryItems.forEach((w) => {
      const key = osmKey(w);
      const icon = L.divIcon({
        className: "pin-wrap",
        html: `<span class="pin pin-osm ${w.sudah_ada ? "pin-existing" : ""}" data-key="${esc(key)}"><i></i><em>${esc(w.nama)}</em></span>`,
        iconSize: [0, 0],
      });
      const m = L.marker([w.latitude, w.longitude], {
        icon,
        keyboard: true,
        title: `${w.nama} (OpenStreetMap)`,
      }).addTo(discLayer);
      m.on("click", () => onSelectDiscovery?.(key));
      state.current.discMarkers.set(key, m);
    });

    if (pos) {
      state.current.me?.remove();
      state.current.me = L.circleMarker([pos.lat, pos.lng], {
        radius: 8, color: "#fff", weight: 3, fillColor: "#1d5c55", fillOpacity: 1,
      }).addTo(map);
    }
    const key = items.map((w) => w.id).join(",") + (pos ? "p" : "");
    if (key !== fitted.current && items.length) {
      fitted.current = key;
      const pts = items.map((w) => [w.latitude, w.longitude]);
      if (pos) pts.push([pos.lat, pos.lng]);
      map.fitBounds(pts, { padding: [40, 40], maxZoom: 15 });
    }
  }

  useEffect(render, [items, pos, discoveryItems]); // eslint-disable-line react-hooks/exhaustive-deps

  // sorot pin aktif
  useEffect(() => {
    state.current.markers.forEach((m, id) => {
      const node = m.getElement?.()?.querySelector(".pin");
      node?.classList.toggle("pin-active", id === activeId);
      m.setZIndexOffset(id === activeId ? 1000 : 0);
    });
  }, [activeId, items]);

  // sorot hasil OSM yang dipilih
  useEffect(() => {
    state.current.discMarkers.forEach((m, key) => {
      const node = m.getElement?.()?.querySelector(".pin");
      node?.classList.toggle("pin-active", key === discoveryActiveKey);
      m.setZIndexOffset(key === discoveryActiveKey ? 1000 : 0);
    });
  }, [discoveryActiveKey, discoveryItems]);

  return <div ref={el} className={`map ${className}`} role="application" aria-label="Peta warkop" />;
}
