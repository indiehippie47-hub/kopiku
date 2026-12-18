"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./lib/api";
import { useLocation } from "./lib/geo";
import ShopRow from "./components/ShopRow";
import { FACILITY_ICONS, Locate, Search, MapPin, AlertCircle, RefreshCw } from "./components/Icons";

const MapView = dynamic(() => import("./components/MapView"), {
  ssr: false,
  loading: () => <div className="map" aria-busy="true" />,
});

const KOTA = [
  { v: "", label: "Semua" },
  { v: "Banda Aceh", label: "Banda Aceh" },
  { v: "Aceh Besar", label: "Aceh Besar" },
];
const FALLBACK_FACS = [
  { slug: "wifi", nama: "Wi-Fi" },
  { slug: "colokan", nama: "Colokan" },
  { slug: "ac", nama: "AC" },
  { slug: "parkir", nama: "Parkir" },
  { slug: "mushola", nama: "Mushola" },
  { slug: "outdoor", nama: "Outdoor" },
];

// 400 km² maximum search area (SRS requirement)
const MAX_SEARCH_AREA_KM2 = 400;

/** Calculate geographical area of a bounding box in km² */
function calculateBBoxAreaKm2(bbox) {
  if (!bbox) return 0;
  const { south, west, north, east } = bbox;
  const midLat = (south + north) / 2;
  const heightKm = Math.abs(north - south) * 111.0;
  const widthKm = Math.abs(east - west) * 111.0 * Math.max(Math.cos(midLat * Math.PI / 180), 0.01);
  return heightKm * widthKm;
}

/** Constrain bounding box to maximum area while preserving center */
function constrainBBox(bbox, maxAreaKm2 = MAX_SEARCH_AREA_KM2) {
  const area = calculateBBoxAreaKm2(bbox);
  // Use slightly smaller target (399.5) to account for floating-point precision differences
  const targetArea = maxAreaKm2 - 0.5;
  if (area <= targetArea) return { ...bbox, constrained: false };
  
  const { south, west, north, east } = bbox;
  const centerLat = (south + north) / 2;
  const centerLng = (west + east) / 2;
  const currentHeightKm = Math.abs(north - south) * 111.0;
  const currentWidthKm = Math.abs(east - west) * 111.0 * Math.max(Math.cos(centerLat * Math.PI / 180), 0.01);
  
  // Scale both dimensions proportionally to fit target area
  const scale = Math.sqrt(targetArea / area);
  const newHeightKm = currentHeightKm * scale;
  const newWidthKm = currentWidthKm * scale;
  
  const newLatDelta = newHeightKm / 111.0;
  const newLngDelta = newWidthKm / (111.0 * Math.max(Math.cos(centerLat * Math.PI / 180), 0.01));
  
  return {
    south: centerLat - newLatDelta / 2,
    north: centerLat + newLatDelta / 2,
    west: centerLng - newLngDelta / 2,
    east: centerLng + newLngDelta / 2,
    constrained: true,
    originalArea: area,
    constrainedArea: maxAreaKm2,
  };
}

function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export default function Home() {
  const { pos, status, request } = useLocation();
  const [facilities, setFacilities] = useState(FALLBACK_FACS);
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [openNow, setOpenNow] = useState(false);
  const [facs, setFacs] = useState([]);
  const [top, setTop] = useState(false);
  const [cheap, setCheap] = useState(false);
  const [near, setNear] = useState(false);
  const [kota, setKota] = useState("");
  const [sortChoice, setSortChoice] = useState(null);
  const [view, setView] = useState("list");
  const [activeId, setActiveId] = useState(null);

  // Discovery/OSM state
  const [discoveryData, setDiscoveryData] = useState({ total: 0, items: [] });
  const [discoveryLoading, setDiscoveryLoading] = useState(false);
  const [discoveryError, setDiscoveryError] = useState("");
  const [discoveryBBox, setDiscoveryBBox] = useState(null);
  const [discoveryActiveKey, setDiscoveryActiveKey] = useState(null);
  const [mapBounds, setMapBounds] = useState(null);
  const [areaWarning, setAreaWarning] = useState(null);

  // Discovery OSM lambat saat cache backend kosong (Overpass bisa 40-60 detik).
  // Beri waktu jauh lebih longgar daripada default 15 detik, dan batalkan
  // permintaan lama supaya pergeseran peta tidak menumpuk antrean Overpass.
  const discoveryCtl = useRef(null);
  const discoveryTimer = useRef(null);

  const [data, setData] = useState({ total: 0, items: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  const sort = sortChoice ?? (pos ? "distance" : "rating");

  useEffect(() => {
    api("/api/facilities").then((f) => f.length && setFacilities(f)).catch(() => {});
  }, []);

  const params = useMemo(
    () => ({
      q: dq.trim(),
      kota,
      facilities: facs.join(","),
      open_now: openNow,
      min_rating: top ? 4 : undefined,
      price_max: cheap ? 15000 : undefined,
      max_distance: near && pos ? 5 : undefined,
      lat: pos?.lat,
      lng: pos?.lng,
      sort_by: sort === "distance" && !pos ? "rating" : sort,
      limit: 100,
    }),
    [dq, kota, facs, openNow, top, cheap, near, pos, sort]
  );

  useEffect(() => {
    const ctl = new AbortController();
    setLoading(true);
    setError("");
    api("/api/warkop", { params, signal: ctl.signal })
      .then((d) => {
        setData(d);
        setLoading(false);
      })
      .catch((e) => {
        if (e.name === "AbortError") return;
        setError(e.message);
        setLoading(false);
      });
    return () => ctl.abort();
  }, [params, reloadKey]);

  // Handle map bounds change - trigger discovery with 400 km² enforcement
  const handleBoundsChange = useCallback((bbox) => {
    setMapBounds(bbox);
    const constrained = constrainBBox(bbox);
    setDiscoveryBBox(constrained);
    
    if (constrained.constrained) {
      setAreaWarning({
        message: `Area pencarian dibatasi ke ${MAX_SEARCH_AREA_KM2} km² (dari ${constrained.originalArea.toFixed(0)} km²)`,
        originalArea: constrained.originalArea,
        constrainedArea: constrained.constrainedArea,
      });
    } else {
      setAreaWarning(null);
    }
    
    // Trigger discovery with constrained bounds. A map that is hidden (e.g. the
    // "Daftar" tab on mobile) or not laid out yet reports a zero-area bbox;
    // skip it so the backend does not reject the request with 422.
    const hasArea =
      Number.isFinite(constrained.south) &&
      Number.isFinite(constrained.west) &&
      Number.isFinite(constrained.north) &&
      Number.isFinite(constrained.east) &&
      constrained.north > constrained.south &&
      constrained.east > constrained.west;

    if (hasArea) {
      clearTimeout(discoveryTimer.current);
      discoveryTimer.current = setTimeout(() => {
        // Area yang berubah cepat: hentikan permintaan lama agar tidak
        // menumpuk di antrean Overpass (backend membatasi laju permintaan).
        discoveryCtl.current?.abort();
        const ctl = new AbortController();
        discoveryCtl.current = ctl;

        setDiscoveryLoading(true);
        setDiscoveryError("");
        api("/api/discovery/nearby", {
          params: {
            south: constrained.south,
            west: constrained.west,
            north: constrained.north,
            east: constrained.east,
            auto_import: true, // Enable automatic import
          },
          signal: ctl.signal,
          timeout: 150000, // Overpass bisa butuh 40-60 detik saat cache kosong
        })
          .then((d) => {
            if (ctl.signal.aborted) return;
            setDiscoveryData(d);
            setDiscoveryLoading(false);
            setDiscoveryError("");
          })
          .catch((e) => {
            if (e.name === "AbortError" || ctl.signal.aborted) return;
            setDiscoveryError(e.message);
            setDiscoveryLoading(false);
          });
      }, 400);
    }
  }, []);

  // Hentikan timer/permintaan discovery saat komponen dilepas.
  useEffect(
    () => () => {
      clearTimeout(discoveryTimer.current);
      discoveryCtl.current?.abort();
    },
    []
  );

  // Handle discovery item click
  const handleSelectDiscovery = useCallback((key) => {
    setDiscoveryActiveKey(key);
  }, []);

  const toggleFac = (slug) => setFacs((s) => (s.includes(slug) ? s.filter((x) => x !== slug) : [...s, slug]));
  const anyFilter = q || openNow || facs.length || top || cheap || near || kota;
  const reset = () => {
    setQ(""); setOpenNow(false); setFacs([]); setTop(false); setCheap(false); setNear(false); setKota("");
  };

  function selectOnMap(id) {
    setActiveId(id);
    document.getElementById(`shop-${id}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  const selected = data.items.find((w) => w.id === activeId);

  return (
    <>
      <section className="hero">
        <div className="hero-inner">
          <h1>Ngopi di mana hari ini?</h1>
          <p className="lead">Warkop dan kafe di Banda Aceh dan Aceh Besar, lengkap dengan fasilitas dan jam bukanya.</p>
          <form className="searchbar" role="search" onSubmit={(e) => e.preventDefault()}>
            <label className="search">
              <Search width={20} height={20} />
              <span className="sr-only">Cari warkop</span>
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Cari nama, kawasan, atau jalan"
              />
            </label>
            {!pos && (
              <button type="button" className="btn amber locate" onClick={request} disabled={status === "loading"}>
                <Locate width={18} height={18} />
                {status === "loading" ? "Mencari..." : "Lokasi saya"}
              </button>
            )}
          </form>
          {status === "denied" && (
            <p className="locate-note">Izin lokasi ditolak. Aktifkan lewat pengaturan browser untuk melihat jarak ke tiap tempat.</p>
          )}
          {status === "unavailable" && (
            <p className="locate-note">Lokasi tidak bisa dibaca. Daftar diurutkan berdasarkan rating.</p>
          )}
        </div>
      </section>

      <div className="page">
        <div className="filters">
          <div className="chips" role="group" aria-label="Filter cepat">
            <button className="chip" aria-pressed={openNow} onClick={() => setOpenNow((v) => !v)}>Buka sekarang</button>
            {facilities.map((f) => {
              const Icon = FACILITY_ICONS[f.slug];
              return (
                <button key={f.slug} className="chip" aria-pressed={facs.includes(f.slug)} onClick={() => toggleFac(f.slug)}>
                  {Icon && <Icon width={16} height={16} />}
                  {f.nama}
                </button>
              );
            })}
            <button className="chip" aria-pressed={top} onClick={() => setTop((v) => !v)}>Rating 4 ke atas</button>
            <button className="chip" aria-pressed={cheap} onClick={() => setCheap((v) => !v)}>Mulai di bawah Rp15rb</button>
            {pos && <button className="chip" aria-pressed={near} onClick={() => setNear((v) => !v)}>Dalam 5 km</button>}
          </div>
        </div>

        <div className="toolbar">
          <h2 aria-live="polite">
            {loading ? "Memuat..." : `${data.total} tempat`}
          </h2>
          <div className="opts">
            <div className="segmented" role="group" aria-label="Wilayah">
              {KOTA.map((k) => (
                <button key={k.v} aria-pressed={kota === k.v} onClick={() => setKota(k.v)}>{k.label}</button>
              ))}
            </div>
            <label>
              <span className="sr-only">Urutkan</span>
              <select className="select" value={sort} onChange={(e) => setSortChoice(e.target.value)}>
                <option value="distance" disabled={!pos}>Terdekat</option>
                <option value="rating">Rating tertinggi</option>
                <option value="price">Termurah</option>
                <option value="popular">Paling dilihat</option>
              </select>
            </label>
            <div className="segmented view-toggle" role="group" aria-label="Tampilan">
              <button aria-pressed={view === "list"} onClick={() => setView("list")}>Daftar</button>
              <button aria-pressed={view === "map"} onClick={() => setView("map")}>Peta</button>
            </div>
          </div>
        </div>

        {error && (
          <div className="error-box" role="alert">
            <p style={{ margin: "0 0 8px" }}>{error}</p>
            <button type="button" className="btn ghost" onClick={() => setReloadKey((n) => n + 1)}>
              Coba lagi
            </button>
          </div>
        )}

        {areaWarning && (
          <div className="area-warning" role="alert">
            <AlertCircle width={18} height={18} />
            <span>{areaWarning.message}</span>
          </div>
        )}

        {discoveryLoading && (
          <div className="discovery-loading" role="status" aria-live="polite">
            <RefreshCw width={18} height={18} className="spin" />
            <span>Mencari kafe baru dari OpenStreetMap... (area baru bisa 30–60 detik)</span>
          </div>
        )}

        {discoveryError && (
          <div className="error-box" role="alert">
            <p style={{ margin: "0 0 8px" }}>Penemuan OSM gagal: {discoveryError}</p>
          </div>
        )}

        <div className={`split ${view === "map" ? "show-map" : ""}`}>
          <div className="list-col">
            {loading && !data.items.length ? (
              <div className="rows" aria-busy="true">
                {[0, 1, 2, 3].map((i) => <div key={i} className="skeleton" />)}
              </div>
            ) : data.items.length ? (
              <ul className="rows">
                {data.items.map((w) => (
                  <ShopRow key={w.id} shop={w} active={w.id === activeId} onHover={setActiveId} />
                ))}
              </ul>
            ) : !error ? (
              <div className="rows">
                <div className="empty">
                  <h3>Belum ada yang cocok</h3>
                  <p>Coba kurangi filter atau ganti kata kunci.</p>
                  {anyFilter && <button className="btn" onClick={reset}>Hapus semua filter</button>}
                </div>
              </div>
            ) : null}
            
            {/* Discovery/OSM Results Section */}
            {discoveryData.items.length > 0 && (
              <div className="discovery-section">
                <h3>Ditemukan dari OpenStreetMap ({discoveryData.total})</h3>
                <ul className="rows">
                  {discoveryData.items.map((item) => (
                    <li key={`${item.osm_type}-${item.osm_id}`} className={`discovery-item ${item.sudah_ada ? "existing" : "new"}`}>
                      <div className="discovery-info">
                        <h4>{item.nama}</h4>
                        <p className="discovery-meta">
                          <MapPin width={14} height={14} /> {item.alamat}, {item.kota}
                          {item.area && `, ${item.area}`}
                        </p>
                        {item.jam_buka && item.jam_tutup && !item.buka_24_jam && (
                          <p className="discovery-hours">🕐 {item.jam_buka} - {item.jam_tutup}</p>
                        )}
                        {item.buka_24_jam && <p className="discovery-hours">🕐 Buka 24 Jam</p>}
                      </div>
                      <div className="discovery-status">
                        {item.sudah_ada ? (
                          <span className="badge existing">Sudah ada di KopiKu</span>
                        ) : (
                          <span className="badge new">Baru - Akan diimpor otomatis</span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          <div className="map-col">
            <MapView
              items={data.items}
              pos={pos}
              activeId={activeId}
              onSelect={selectOnMap}
              discoveryItems={discoveryData.items}
              discoveryActiveKey={discoveryActiveKey}
              onSelectDiscovery={handleSelectDiscovery}
              onBoundsChange={handleBoundsChange}
            />
            {view === "map" && selected && (
              <ul className="rows" style={{ marginTop: 12 }}>
                <ShopRow shop={selected} />
              </ul>
            )}
          </div>
        </div>
      </div>
    </>
  );
}