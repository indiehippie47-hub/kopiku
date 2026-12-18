"use client";

import { useEffect, useState } from "react";
import { api, assetUrl } from "../lib/api";
import { Close } from "./Icons";

/** Menu dan harga: gambar yang diunggah pemilik. Klik untuk memperbesar. */
export default function MenuSection({ warkopId }) {
  const [items, setItems] = useState(null);
  const [big, setBig] = useState(null);

  useEffect(() => {
    api(`/api/warkop/${warkopId}/menu`).then(setItems).catch(() => setItems([]));
  }, [warkopId]);

  useEffect(() => {
    if (!big) return;
    const onKey = (e) => e.key === "Escape" && setBig(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [big]);

  if (items === null) return null;
  return (
    <section className="panel" aria-labelledby="menu-h">
      <h2 id="menu-h">Menu dan harga</h2>
      {items.length === 0 ? (
        <p className="hint">Pemilik belum mengunggah menu.</p>
      ) : (
        <div className="menu-grid">
          {items.map((m) => (
            <button key={m.id} className="menu-thumb" onClick={() => setBig(m)} aria-label={`Perbesar menu ${m.caption || ""}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={assetUrl(m.url)} alt={m.caption || "Menu"} loading="lazy" />
              {m.caption && <span>{m.caption}</span>}
            </button>
          ))}
        </div>
      )}
      {big && (
        <div className="lightbox" role="dialog" aria-modal="true" aria-label="Menu" onClick={() => setBig(null)}>
          <button className="lightbox-close" onClick={() => setBig(null)} aria-label="Tutup"><Close width={22} height={22} /></button>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={assetUrl(big.url)} alt={big.caption || "Menu"} onClick={(e) => e.stopPropagation()} />
        </div>
      )}
    </section>
  );
}
