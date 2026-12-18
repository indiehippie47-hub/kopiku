"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, assetUrl } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { formatKm, priceLabel, useLocation } from "../../lib/geo";
import Cover from "../../components/Cover";
import FavButton from "../../components/FavButton";
import { Back, Clock, FACILITY_ICONS, Phone, Pin, Route, Share } from "../../components/Icons";
import MenuSection from "../../components/MenuSection";
import ReservationForm from "../../components/ReservationForm";
import { Rating, StarPicker, StarsStatic } from "../../components/Stars";

const MapView = dynamic(() => import("../../components/MapView"), {
  ssr: false,
  loading: () => <div className="map" aria-busy="true" />,
});

const fmtDate = (iso) =>
  new Date(iso).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" });

function ReportButton({ reviewId }) {
  const { user, call } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");

  if (msg) return <p className="hint" role="status">{msg}</p>;
  if (!open)
    return (
      <button
        className="link-btn"
        onClick={() => (user ? setOpen(true) : router.push(`/masuk?next=${window.location.pathname}`))}
      >
        Laporkan ulasan
      </button>
    );
  async function submit(e) {
    e.preventDefault();
    try {
      await call(`/api/reviews/${reviewId}/report`, { method: "POST", body: { alasan: reason } });
      setMsg("Laporan terkirim. Admin akan meninjau ulasan ini.");
    } catch (err) {
      setMsg(err.message);
    }
  }
  return (
    <form onSubmit={submit} className="field" style={{ marginTop: 8 }}>
      <label htmlFor={`rep-${reviewId}`}>Alasan melaporkan</label>
      <input id={`rep-${reviewId}`} value={reason} onChange={(e) => setReason(e.target.value)} minLength={5} maxLength={300} required />
      <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
        <button className="btn" style={{ height: 40 }}>Kirim laporan</button>
        <button type="button" className="btn ghost" style={{ height: 40 }} onClick={() => setOpen(false)}>Batal</button>
      </div>
    </form>
  );
}

function ReviewForm({ warkopId, onDone }) {
  const { user, call } = useAuth();
  const [rating, setRating] = useState(0);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!user)
    return (
      <p className="hint" style={{ marginBottom: 12 }}>
        <Link href={`/masuk?next=/kopi/${warkopId}`} style={{ textDecoration: "underline", fontWeight: 700 }}>Masuk</Link>{" "}
        untuk menulis ulasan.
      </p>
    );

  async function submit(e) {
    e.preventDefault();
    if (!rating) return setError("Pilih jumlah bintang dulu.");
    setBusy(true);
    setError("");
    try {
      await call(`/api/warkop/${warkopId}/reviews`, { method: "POST", body: { rating, komentar: text } });
      setRating(0);
      setText("");
      onDone();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form-grid" onSubmit={submit} style={{ marginBottom: 8 }}>
      <div className="field">
        <label id="rating-label">Penilaian Anda</label>
        <StarPicker value={rating} onChange={setRating} label="Penilaian Anda" />
      </div>
      <div className="field">
        <label htmlFor="komentar">Ulasan</label>
        <textarea id="komentar" value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} placeholder="Ceritakan kopinya, suasananya, atau fasilitasnya" />
        <p className="hint">Mengirim ulang akan memperbarui ulasan Anda sebelumnya.</p>
      </div>
      {error && <div className="error-box" role="alert">{error}</div>}
      <button className="btn" disabled={busy}>{busy ? "Mengirim..." : "Kirim ulasan"}</button>
    </form>
  );
}

export default function Detail() {
  const { id } = useParams();
  const { pos } = useLocation();
  const router = useRouter();
  const [shop, setShop] = useState(null);
  const [photos, setPhotos] = useState([]);
  const [reviews, setReviews] = useState(null);
  const [error, setError] = useState("");
  const [shared, setShared] = useState("");

  const loadReviews = useCallback(
    () => api(`/api/warkop/${id}/reviews`, { params: { limit: 50 } }).then(setReviews).catch(() => {}),
    [id]
  );

  useEffect(() => {
    api(`/api/warkop/${id}`, { params: { lat: pos?.lat, lng: pos?.lng } })
      .then(setShop)
      .catch((e) => setError(e.status === 404 ? "Tempat ini tidak ditemukan." : e.message));
  }, [id, pos]);

  useEffect(() => {
    api(`/api/warkop/${id}/photos`).then(setPhotos).catch(() => {});
    loadReviews();
  }, [id, loadReviews]);

  async function share() {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: shop.nama, url });
      else {
        await navigator.clipboard.writeText(url);
        setShared("Tautan disalin");
        setTimeout(() => setShared(""), 2500);
      }
    } catch {}
  }

  if (error)
    return (
      <div className="page">
        <div className="empty">
          <h3>{error}</h3>
          <Link className="btn" href="/">Kembali ke beranda</Link>
        </div>
      </div>
    );
  if (!shop) return <div className="page"><div className="skeleton" style={{ height: 260, marginTop: 16 }} /></div>;

  const km = formatKm(shop.jarak_km);
  // Use Google Maps search URL with name + coordinates for accurate destination
  const destinationQuery = encodeURIComponent(`${shop.nama} ${shop.latitude},${shop.longitude}`);
  const mapsUrl = `https://www.google.com/maps/dir/?api=1&destination=${destinationQuery}`;
  const maxBar = Math.max(1, ...Object.values(reviews?.distribusi || {}));

  return (
    <div className="page">
      <div className="detail-hero">
        <Cover shop={shop} />
        <button className="back" onClick={() => (history.length > 1 ? router.back() : router.push("/"))} aria-label="Kembali">
          <Back width={20} height={20} />
        </button>
      </div>

      <div className="detail-head">
        <div>
          <h1>{shop.nama}</h1>
          {shop.tag && <p className="detail-tag">{shop.tag.charAt(0) + shop.tag.slice(1).toLowerCase()}</p>}
          <div className="detail-meta">
            <Rating value={shop.rating} count={shop.jumlah_ulasan} />
            <span className={`status ${shop.status_buka ? "open" : "closed"}`}>
              <Clock width={15} height={15} /> {shop.jam_label}
            </span>
            {km && <span className="status" style={{ color: "var(--wall)" }}><Pin width={15} height={15} /> {km.value} {km.unit} dari Anda</span>}
          </div>
        </div>
        <FavButton id={shop.id} />
      </div>

      <div className="actions">
        <a className="btn amber" href={mapsUrl} target="_blank" rel="noopener noreferrer"><Route width={18} height={18} /> Buka rute</a>
        {shop.telepon ? (
          <a className="btn ghost" href={`tel:${shop.telepon.replace(/[^+\d]/g, "")}`}><Phone width={18} height={18} /> Telepon</a>
        ) : (
          <span />
        )}
        <button className="btn ghost" onClick={share}><Share width={18} height={18} /> {shared || "Bagikan"}</button>
      </div>

      {!shop.data_terverifikasi && (
        <p className="notice" style={{ marginBottom: 16 }}>
          Koordinat, jam buka, dan harga di halaman ini masih perkiraan. Cek ulang sebelum berangkat.
        </p>
      )}

      <div className="detail-grid">
        <div>
          <section className="panel">
            <h2>Tentang tempat ini</h2>
            <p className="about">{shop.deskripsi || "Pemilik belum menambahkan deskripsi."}</p>
          </section>

          <section className="panel">
            <h2>Informasi</h2>
            <dl className="facts" style={{ margin: 0 }}>
              <div className="fact"><dt>Alamat</dt><dd>{shop.alamat}</dd></div>
              <div className="fact"><dt>Jam buka</dt><dd>{shop.buka_24_jam ? "24 jam" : `${shop.jam_buka.replace(":", ".")} sampai ${shop.jam_tutup.replace(":", ".")} WIB`}</dd></div>
              <div className="fact"><dt>Kisaran harga</dt><dd>{priceLabel(shop)}</dd></div>
            </dl>
          </section>

          <section className="panel">
            <h2>Fasilitas</h2>
            {shop.fasilitas.length ? (
              <div className="facs">
                {shop.fasilitas.map((f) => {
                  const Icon = FACILITY_ICONS[f.slug];
                  return <span key={f.id} className="fac">{Icon && <Icon width={16} height={16} />}{f.nama}</span>;
                })}
              </div>
            ) : (
              <p className="hint">Belum ada fasilitas yang tercatat.</p>
            )}
          </section>

          <MenuSection warkopId={shop.id} />

          {photos.length > 0 && (
            <section className="panel">
              <h2>Foto</h2>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
                {photos.map((p) => (
                  <div key={p.id} className="cover" style={{ aspectRatio: "1", borderRadius: 6, backgroundImage: `url(${assetUrl(p.url)})` }} role="img" aria-label={`Foto ${shop.nama}`} />
                ))}
              </div>
            </section>
          )}
        </div>

        <div>
          <section className="panel" style={{ padding: 0, overflow: "hidden" }}>
            <MapView items={[shop]} pos={pos} className="" />
          </section>

          {shop.terima_reservasi && <ReservationForm shop={shop} />}

          <section className="panel" aria-labelledby="ulasan-h">
            <h2 id="ulasan-h">Ulasan</h2>
            {reviews && reviews.total > 0 && (
              <>
                <div className="sum">
                  <b>{reviews.rata_rata.toFixed(1).replace(".", ",")}</b>
                  <div>
                    <StarsStatic value={Math.round(reviews.rata_rata)} />
                    <p className="hint">{reviews.total} ulasan</p>
                  </div>
                </div>
                <div className="dist-bars">
                  {Object.entries(reviews.distribusi).map(([n, c]) => (
                    <div key={n} className="bar">
                      <span>{n}</span>
                      <span className="track"><span className="fill" style={{ width: `${(c / maxBar) * 100}%` }} /></span>
                      <span>{c}</span>
                    </div>
                  ))}
                </div>
              </>
            )}
            <ReviewForm
              warkopId={shop.id}
              onDone={() => {
                loadReviews();
                api(`/api/warkop/${id}`, { params: { lat: pos?.lat, lng: pos?.lng } }).then(setShop).catch(() => {});
              }}
            />
            {reviews && reviews.items.length === 0 && <p className="hint">Belum ada ulasan. Jadilah yang pertama.</p>}
            {reviews?.items.map((r) => (
              <article key={r.id} className="review">
                <div className="review-top">
                  <b>{r.user_nama}</b>
                  <time dateTime={r.created_at}>{fmtDate(r.created_at)}</time>
                </div>
                <StarsStatic value={r.rating} />
                {r.komentar && <p className="text">{r.komentar}</p>}
                {r.balasan && (
                  <div className="reply">
                    <b>Balasan pemilik</b>
                    {r.balasan}
                  </div>
                )}
                <ReportButton reviewId={r.id} />
              </article>
            ))}
          </section>
        </div>
      </div>
    </div>
  );
}
