"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../lib/auth";
import { fmtTgl, STATUS } from "../lib/res";

export default function ReservasiSaya() {
  const { user, ready, call } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(() => call("/api/users/me/reservations").then(setRows).catch((e) => setError(e.message)), [call]);

  useEffect(() => {
    if (!ready) return;
    if (!user) return router.replace("/masuk?next=/reservasi");
    load();
  }, [ready, user, router, load]);

  async function cancel(id) {
    if (!confirm("Batalkan reservasi ini?")) return;
    try {
      await call(`/api/reservations/${id}/cancel`, { method: "POST" });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  if (!user) return <div className="page" />;
  return (
    <div className="page">
      <h1 className="page-title">Reservasi saya</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      {rows === null ? (
        <div className="skeleton" style={{ height: 120 }} />
      ) : rows.length === 0 ? (
        <div className="empty">
          <h3>Belum ada reservasi</h3>
          <p>Buka halaman sebuah tempat dan pilih "Pesan meja".</p>
          <Link className="btn" href="/">Cari tempat</Link>
        </div>
      ) : (
        <div className="res-list">
          {rows.map((r) => (
            <article key={r.id} className="res-card">
              <div>
                <Link href={`/kopi/${r.warkop_id}`}><h3>{r.warkop_nama}</h3></Link>
                <p>{fmtTgl(r.tanggal)}, {r.jam.replace(":", ".")} WIB · {r.jumlah_orang} orang</p>
                {r.catatan && <p className="hint">Catatan: {r.catatan}</p>}
              </div>
              <div className="res-side">
                <span className={`pill ${STATUS[r.status][1]}`}>{STATUS[r.status][0]}</span>
                {(r.status === "pending" || r.status === "confirmed") && (
                  <button className="link-btn" onClick={() => cancel(r.id)}>Batalkan</button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
