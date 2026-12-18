"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth } from "../lib/auth";
import { useLocation } from "../lib/geo";
import { haversine } from "../lib/haversine";
import ShopRow from "../components/ShopRow";

export default function Favorit() {
  const { user, ready, call, favIds } = useAuth();
  const { pos } = useLocation();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    call("/api/users/me/favorites")
      .then(setItems)
      .catch((e) => setError(e.message));
  }, [user, call]);

  if (!ready) return <div className="page" />;
  if (!user)
    return (
      <div className="page">
        <h1 className="page-title">Favorit</h1>
        <div className="rows">
          <div className="empty">
            <h3>Masuk untuk menyimpan favorit</h3>
            <p>Simpan warkop langganan supaya mudah ditemukan lagi.</p>
            <Link className="btn" href="/masuk?next=/favorit">Masuk</Link>
          </div>
        </div>
      </div>
    );

  const shown = (items || [])
    .filter((w) => favIds.has(w.id))
    .map((w) => (pos ? { ...w, jarak_km: haversine(pos, w) } : w));

  return (
    <div className="page">
      <h1 className="page-title">Favorit</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      {items === null && !error ? (
        <div className="rows"><div className="skeleton" /><div className="skeleton" /></div>
      ) : shown.length ? (
        <ul className="rows">{shown.map((w) => <ShopRow key={w.id} shop={w} />)}</ul>
      ) : (
        <div className="rows">
          <div className="empty">
            <h3>Belum ada favorit</h3>
            <p>Ketuk ikon hati di tiap tempat untuk menyimpannya di sini.</p>
            <Link className="btn" href="/">Cari warkop</Link>
          </div>
        </div>
      )}
    </div>
  );
}
