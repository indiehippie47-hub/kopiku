"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useLocation } from "../lib/geo";
import ShopRow from "../components/ShopRow";
import { Close, Locate } from "../components/Icons";

const MapView = dynamic(() => import("../components/MapView"), {
  ssr: false,
  loading: () => <div className="map" aria-busy="true" />,
});

const keyOf = (w) => `${w.osm_type}/${w.osm_id}`;

function hoursLabel(w) {
  if (w.buka_24_jam) return "Buka 24 jam";
  if (w.opening_hours) return w.opening_hours;
  return `${w.jam_buka}–${w.jam_tutup}`;
}

function DiscoveryList({ data, activeKey, onSelect, onClose }) {
  return (
    <div className="discovery-sheet">
      <div className="discovery-head">
        <div>
          <b>{data.items.length} kafe di area ini</b>
          <small>OpenStreetMap{data.cached ? " · dari cache" : ""}</small>
        </div>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Tutup hasil penemuan">
          <Close width={18} height={18} />
        </button>
      </div>
      <p className="discovery-note">
        Ini masih pratinjau. Tambahkan tempat ke KopiKu agar bisa dicari di beranda.
      </p>
      {data.items.length ? (
        <ul className="discovery-list">
          {data.items.map((item) => {
            const key = keyOf(item);
            return (
              <li key={key} className={`discovery-item ${key === activeKey ? "is-active" : ""}`}>
                <button type="button" className="discovery-main" onClick={() => onSelect(key)}>
                  <b>{item.nama}</b>
                  <span>{item.alamat}</span>
                  <small>{hoursLabel(item)}</small>
                </button>
                {item.sudah_ada ? <span className="badge ok">Sudah ada</span> : <span className="badge osm">OSM</span>}
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="empty">
          <h3>Tidak ada kafe ditemukan</h3>
          <p>Coba perbesar area peta atau geser ke kawasan lain.</p>
        </div>
      )}
    </div>
  );
}

function DiscoveryDetail({ item, importing, user, onImport, onClose }) {
  return (
    <div className="discovery-sheet">
      <div className="discovery-head">
        <div>
          <b>Detail OpenStreetMap</b>
          <small>{item.sudah_ada ? "Sudah terdaftar di KopiKu" : "Belum ada di KopiKu"}</small>
        </div>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Tutup detail">
          <Close width={18} height={18} />
        </button>
      </div>
      <div className="discovery-detail">
        <h3>{item.nama}</h3>
        <p className="muted">{item.alamat}</p>
        <dl className="discovery-facts">
          <div>
            <dt>Jam buka</dt>
            <dd>{hoursLabel(item)}</dd>
          </div>
          {item.telepon && (
            <div>
              <dt>Telepon</dt>
              <dd><a href={`tel:${item.telepon}`}>{item.telepon}</a></dd>
            </div>
          )}
          {item.website && (
            <div>
              <dt>Situs web</dt>
              <dd>
                <a href={item.website} target="_blank" rel="noreferrer">{item.website}</a>
              </dd>
            </div>
          )}
          <div>
            <dt>Koordinat</dt>
            <dd>{item.latitude.toFixed(5)}, {item.longitude.toFixed(5)}</dd>
          </div>
        </dl>
        {item.sudah_ada ? (
          <p className="notice">Tempat ini sudah ada di KopiKu dan tidak perlu ditambahkan lagi.</p>
        ) : !user ? (
          <Link className="btn block" href="/masuk">Masuk untuk menambahkan</Link>
        ) : (
          <button type="button" className="btn amber block" onClick={() => onImport(item)} disabled={importing}>
            {importing ? "Menambahkan…" : "Tambahkan ke KopiKu"}
          </button>
        )}
        <p className="hint">
          Sumber: OpenStreetMap. Data belum terverifikasi; impor langsung tampil di pencarian.
        </p>
      </div>
    </div>
  );
}

export default function PetaPage() {
  const { pos, status, request } = useLocation();
  const { user, call } = useAuth();
  const [items, setItems] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const [bounds, setBounds] = useState(null);
  const [discoveryMode, setDiscoveryMode] = useState(false);
  const [discovery, setDiscovery] = useState(null);
  const [discLoading, setDiscLoading] = useState(false);
  const [discError, setDiscError] = useState("");
  const [discActiveKey, setDiscActiveKey] = useState(null);
  const [importingKey, setImportingKey] = useState(null);
  const [notice, setNotice] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    api("/api/warkop", { params: { limit: 100, lat: pos?.lat, lng: pos?.lng, sort_by: pos ? "distance" : "rating" } })
      .then((d) => setItems(d.items))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [pos]);

  useEffect(() => {
    load();
  }, [load]);

  const discover = useCallback(() => {
    if (!bounds) {
      setDiscError("Peta belum siap. Geser peta sedikit lalu coba lagi.");
      return;
    }
    setDiscLoading(true);
    setDiscError("");
    setNotice("");
    setDiscActiveKey(null);
    api("/api/discovery/nearby", {
      params: { south: bounds.south, west: bounds.west, north: bounds.north, east: bounds.east },
      timeout: 150000,
    })
      .then((d) => setDiscovery(d))
      .catch((e) => setDiscError(e.message))
      .finally(() => setDiscLoading(false));
  }, [bounds]);

  async function importPlace(item) {
    const key = keyOf(item);
    if (!user) {
      setDiscError("Silakan masuk terlebih dahulu untuk menambahkan tempat.");
      return;
    }
    setImportingKey(key);
    setDiscError("");
    setNotice("");
    try {
      const res = await call("/api/discovery/import", {
        method: "POST",
        body: {
          osm_type: item.osm_type,
          osm_id: item.osm_id,
          nama: item.nama,
          latitude: item.latitude,
          longitude: item.longitude,
          alamat: item.alamat,
          kota: item.kota,
          area: item.area,
          opening_hours: item.opening_hours,
          website: item.website,
          telepon: item.telepon,
          cuisine: item.cuisine,
        },
      });
        setNotice(`${res.message} Langsung bisa dicari di beranda.`);
      setDiscovery((prev) =>
        prev && {
          ...prev,
          items: prev.items.map((x) =>
            keyOf(x) === key ? { ...x, sudah_ada: true, warkop_id: res.warkop.id } : x
          ),
        }
      );
      load();
    } catch (e) {
      setDiscError(e.message);
    } finally {
      setImportingKey(null);
    }
  }

  const selected = items.find((w) => w.id === activeId);
  const discItems = useMemo(
    () => (discoveryMode ? discovery?.items || [] : []),
    [discoveryMode, discovery]
  );
  const discSelected = discItems.find((w) => keyOf(w) === discActiveKey);
  const flash = discError || error;
  const flashIsDisc = Boolean(discError);

  function toggleDiscovery() {
    setDiscoveryMode((v) => !v);
    setDiscActiveKey(null);
    setDiscError("");
  }

  function closeDiscovery() {
    setDiscovery(null);
    setDiscActiveKey(null);
    setDiscError("");
  }

  return (
    <div className="map-page">
      <MapView
        items={items}
        pos={pos}
        activeId={activeId}
        onSelect={setActiveId}
        onBoundsChange={setBounds}
        discoveryItems={discItems}
        discoveryActiveKey={discActiveKey}
        onSelectDiscovery={setDiscActiveKey}
      />

      <div className="map-controls">
        <div className="segmented" role="group" aria-label="Sumber data peta">
          <button type="button" aria-pressed={!discoveryMode} onClick={() => setDiscoveryMode(false)}>
            KopiKu
          </button>
          <button type="button" aria-pressed={discoveryMode} onClick={toggleDiscovery}>
            OpenStreetMap
          </button>
        </div>
        {discoveryMode && (
          <>
            <button type="button" className="btn amber" onClick={discover} disabled={discLoading || !bounds}>
              {discLoading ? "Mencari kafe…" : "Cari di area ini"}
            </button>
            {!discovery && !discLoading && (
              <span className="map-tip">Geser peta, lalu cari kafe OSM di area yang terlihat.</span>
            )}
          </>
        )}
        {(loading || notice) && !flash && (
          <div className="notice map-flash" role="status">
            {notice || "Memuat data tempat…"}
          </div>
        )}
        {flash && (
          <div className="error-box map-flash" role="alert">
            <p style={{ margin: "0 0 8px" }}>{flash}</p>
            <button type="button" className="btn ghost" onClick={flashIsDisc ? discover : load}>
              Coba lagi
            </button>
          </div>
        )}
      </div>

      {!pos && status !== "denied" && !discoveryMode && (
        <button className="btn amber map-locate" onClick={request}>
          <Locate width={18} height={18} /> Lokasi saya
        </button>
      )}

      {discoveryMode && discSelected ? (
        <DiscoveryDetail
          item={discSelected}
          importing={importingKey === keyOf(discSelected)}
          user={user}
          onImport={importPlace}
          onClose={() => setDiscActiveKey(null)}
        />
      ) : discoveryMode && discovery ? (
        <DiscoveryList
          data={discovery}
          activeKey={discActiveKey}
          onSelect={setDiscActiveKey}
          onClose={closeDiscovery}
        />
      ) : selected ? (
        <ul className="map-sheet">
          <ShopRow shop={selected} />
        </ul>
      ) : null}
    </div>
  );
}
