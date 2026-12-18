"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Calendar } from "./Icons";

const iso = (d) => {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
};

export default function ReservationForm({ shop }) {
  const { user, call } = useAuth();
  const days = useMemo(() => {
    const out = [];
    const base = new Date();
    for (let i = 0; i < 14; i++) {
      const d = new Date(base.getFullYear(), base.getMonth(), base.getDate() + i);
      out.push({
        value: iso(d),
        dow: d.toLocaleDateString("id-ID", { weekday: "short" }),
        day: d.getDate(),
        mon: d.toLocaleDateString("id-ID", { month: "short" }),
      });
    }
    return out;
  }, []);
  const [tanggal, setTanggal] = useState(days[0].value);
  const [slots, setSlots] = useState(null);
  const [jam, setJam] = useState("");
  const [orang, setOrang] = useState(2);
  const [catatan, setCatatan] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);

  function loadSlots() {
    setSlots(null);
    api(`/api/warkop/${shop.id}/slots`, { params: { tanggal } })
      .then((s) => setSlots(s))
      .catch((e) => {
        setSlots([]);
        setError(e.message);
      });
  }
  useEffect(() => {
    setJam("");
    setError("");
    loadSlots();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tanggal, shop.id]);

  async function submit(e) {
    e.preventDefault();
    if (!jam) return setError("Pilih jam dulu.");
    setBusy(true);
    setError("");
    try {
      const r = await call(`/api/warkop/${shop.id}/reservations`, {
        method: "POST",
        body: { tanggal, jam, jumlah_orang: Number(orang), catatan },
      });
      setDone(r);
    } catch (err) {
      setError(err.message);
      loadSlots();
    } finally {
      setBusy(false);
    }
  }

  if (done)
    return (
      <section className="panel" aria-live="polite">
        <h2>Permintaan terkirim</h2>
        <p className="about">
          {shop.nama} menerima permintaan Anda untuk {done.jumlah_orang} orang pada {done.tanggal} pukul {done.jam.replace(":", ".")} WIB.
          Statusnya menunggu konfirmasi pemilik.
        </p>
        <Link className="btn" href="/reservasi" style={{ marginTop: 12 }}>Lihat reservasi saya</Link>
      </section>
    );

  return (
    <section className="panel" aria-labelledby="res-h">
      <h2 id="res-h"><Calendar width={18} height={18} style={{ verticalAlign: "-3px", marginRight: 6 }} />Pesan meja</h2>
      {!user ? (
        <p className="hint">
          <Link href={`/masuk?next=/kopi/${shop.id}`} style={{ textDecoration: "underline", fontWeight: 700 }}>Masuk</Link>{" "}
          untuk memesan meja.
        </p>
      ) : (
        <form className="form-grid" onSubmit={submit}>
          <div className="field">
            <label id="tgl-l">Tanggal</label>
            <div className="days" role="radiogroup" aria-labelledby="tgl-l">
              {days.map((d) => (
                <button type="button" key={d.value} role="radio" aria-checked={tanggal === d.value}
                  className={`day ${tanggal === d.value ? "on" : ""}`} onClick={() => setTanggal(d.value)}>
                  <small>{d.dow}</small><b>{d.day}</b><small>{d.mon}</small>
                </button>
              ))}
            </div>
          </div>
          <div className="field">
            <label id="jam-l">Jam (WIB), meja ditahan 2 jam</label>
            {slots === null ? (
              <div className="skeleton" style={{ height: 80 }} />
            ) : slots.length === 0 ? (
              <p className="hint">Tidak ada slot pada tanggal ini.</p>
            ) : (
              <div className="slots" role="radiogroup" aria-labelledby="jam-l">
                {slots.map((s) => (
                  <button type="button" key={s.jam} role="radio" aria-checked={jam === s.jam} disabled={!s.tersedia}
                    className={`slot ${jam === s.jam ? "on" : ""}`} onClick={() => setJam(s.jam)}
                    title={s.tersedia ? `${s.sisa} meja tersisa` : "Tidak tersedia"}>
                    {s.jam.replace(":", ".")}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="field">
            <label htmlFor="orang">Jumlah orang</label>
            <input id="orang" type="number" min={1} max={20} value={orang} onChange={(e) => setOrang(e.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="cat">Catatan (opsional)</label>
            <input id="cat" value={catatan} onChange={(e) => setCatatan(e.target.value)} maxLength={300} placeholder="Mis. dekat colokan, area outdoor" />
          </div>
          {error && <div className="error-box" role="alert">{error}</div>}
          <button className="btn" disabled={busy || !jam}>{busy ? "Mengirim..." : "Kirim permintaan"}</button>
          <p className="hint">Pemilik akan mengonfirmasi permintaan Anda. Pembayaran dilakukan langsung di tempat.</p>
        </form>
      )}
    </section>
  );
}
