"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { assetUrl } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtTgl, STATUS } from "../lib/res";
import { Plus, Edit, Trash2, History, DollarSign, Tag, Coffee, Utensils, Image as ImageIcon, CheckCircle, XCircle, ArrowUp, ArrowDown } from "../components/Icons";

const VERIF = { pending: "Menunggu verifikasi admin", approved: "Tampil di publik", rejected: "Ditolak admin" };

function CreateShop({ onDone }) {
  const { call } = useAuth();
  const [f, setF] = useState({ nama: "", kota: "Banda Aceh", alamat: "", latitude: "", longitude: "", jam_buka: "08:00", jam_tutup: "22:00", harga_min: "", harga_max: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await call("/api/merchant/warkop", {
        method: "POST",
        body: {
          ...f,
          latitude: Number(f.latitude),
          longitude: Number(f.longitude),
          harga_min: Number(f.harga_min) || 0,
          harga_max: Number(f.harga_max) || 0,
        },
      });
      onDone();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="form-grid panel" onSubmit={submit}>
      <h2>Daftarkan tempat</h2>
      <div className="field"><label htmlFor="n">Nama tempat</label><input id="n" value={f.nama} onChange={set("nama")} required minLength={2} /></div>
      <div className="field"><label htmlFor="k">Kota</label>
        <select id="k" value={f.kota} onChange={set("kota")}><option>Banda Aceh</option><option>Aceh Besar</option></select></div>
      <div className="field"><label htmlFor="a">Alamat</label><input id="a" value={f.alamat} onChange={set("alamat")} required minLength={3} /></div>
      <div className="two">
        <div className="field"><label htmlFor="la">Latitude</label><input id="la" inputMode="decimal" value={f.latitude} onChange={set("latitude")} placeholder="5.5483" required /></div>
        <div className="field"><label htmlFor="lo">Longitude</label><input id="lo" inputMode="decimal" value={f.longitude} onChange={set("longitude")} placeholder="95.3238" required /></div>
      </div>
      <div className="two">
        <div className="field"><label htmlFor="b">Buka</label><input id="b" type="time" value={f.jam_buka} onChange={set("jam_buka")} required /></div>
        <div className="field"><label htmlFor="t">Tutup</label><input id="t" type="time" value={f.jam_tutup} onChange={set("jam_tutup")} required /></div>
      </div>
      <div className="two">
        <div className="field"><label htmlFor="hmin">Harga menu terendah (Rp)</label><input id="hmin" type="number" min={0} value={f.harga_min} onChange={set("harga_min")} placeholder="10000" /></div>
        <div className="field"><label htmlFor="hmax">Harga menu tertinggi (Rp)</label><input id="hmax" type="number" min={0} value={f.harga_max} onChange={set("harga_max")} placeholder="50000" /></div>
      </div>
      <p className="hint">Koordinat bisa disalin dari Google Maps (klik kanan pada lokasi). Harga diisi pemilik warkop dan dipakai untuk filter harga di beranda. Tempat baru tampil di publik setelah diverifikasi admin.</p>
      {error && <div className="error-box" role="alert">{error}</div>}
      <button className="btn" disabled={busy}>{busy ? "Menyimpan..." : "Daftarkan"}</button>
    </form>
  );
}

function Settings({ shop, reload }) {
  const { call } = useAuth();
  const [on, setOn] = useState(shop.terima_reservasi);
  const [meja, setMeja] = useState(shop.jumlah_meja);
  const [msg, setMsg] = useState("");
  async function save(e) {
    e.preventDefault();
    setMsg("");
    try {
      await call(`/api/merchant/warkop/${shop.id}/reservasi`, { method: "PUT", body: { terima_reservasi: on, jumlah_meja: Number(meja) } });
      setMsg("Tersimpan.");
      reload();
    } catch (err) {
      setMsg(err.message);
    }
  }
  return (
    <form className="panel form-grid" onSubmit={save}>
      <h2>Pengaturan reservasi</h2>
      <label className="check"><input type="checkbox" checked={on} onChange={(e) => setOn(e.target.checked)} /> Terima reservasi meja</label>
      <div className="field">
        <label htmlFor="meja">Jumlah meja yang bisa dipesan bersamaan</label>
        <input id="meja" type="number" min={0} max={200} value={meja} onChange={(e) => setMeja(e.target.value)} />
        <p className="hint">Setiap reservasi menahan satu meja selama 2 jam. Jika 0, reservasi tidak muncul di publik.</p>
      </div>
      <button className="btn">Simpan</button>
      {msg && <p className="hint" role="status">{msg}</p>}
    </form>
  );
}

function PricePanel({ shop, reload }) {
  const { call } = useAuth();
  const [min, setMin] = useState(String(shop.harga_min ?? 0));
  const [max, setMax] = useState(String(shop.harga_max ?? 0));
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(e) {
    e.preventDefault();
    setMsg("");
    setError("");
    const hmin = Number(min) || 0;
    const hmax = Number(max) || 0;
    if (hmax < hmin) {
      setError("Harga tertinggi tidak boleh lebih kecil dari harga terendah.");
      return;
    }
    setBusy(true);
    try {
      await call(`/api/merchant/warkop/${shop.id}`, { method: "PUT", body: { harga_min: hmin, harga_max: hmax } });
      setMsg("Harga tersimpan dan langsung tampil di halaman publik.");
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="panel form-grid" onSubmit={save}>
      <h2>Harga tempat</h2>
      <p className="hint" style={{ margin: 0 }}>
        Isi rentang harga menu di tempat Anda. Nilai ini dipakai filter harga di beranda dan tidak perlu verifikasi ulang.
      </p>
      <div className="two">
        <div className="field">
          <label htmlFor="harga-min">Harga terendah (Rp)</label>
          <input id="harga-min" type="number" min={0} value={min} onChange={(e) => setMin(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="harga-max">Harga tertinggi (Rp)</label>
          <input id="harga-max" type="number" min={0} value={max} onChange={(e) => setMax(e.target.value)} />
        </div>
      </div>
      {error && <div className="error-box" role="alert">{error}</div>}
      <button className="btn" disabled={busy}>{busy ? "Menyimpan..." : "Simpan harga"}</button>
      {msg && <p className="hint" role="status">{msg}</p>}
    </form>
  );
}

function MenuItems({ shop, reload }) {
  const { call } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({ nama: "", deskripsi: "", kategori: "", harga: 0, harga_promo: "", is_active: true, urutan: 0, foto_url: "" });
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await call(`/api/merchant/warkop/${shop.id}/menu-items`);
      setItems(data.items || data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [call, shop.id]);

  useEffect(() => { load(); }, [load]);

  async function saveItem() {
    setError("");
    const payload = {
      ...formData,
      harga: Number(formData.harga) || 0,
      harga_promo: formData.harga_promo === "" || formData.harga_promo === null ? null : Number(formData.harga_promo),
      foto_url: formData.foto_url.trim() || null,
    };
    try {
      if (editingId) {
        await call(`/api/merchant/warkop/${shop.id}/menu-items/${editingId}`, {
          method: "PUT",
          body: payload
        });
      } else {
        await call(`/api/merchant/warkop/${shop.id}/menu-items`, {
          method: "POST",
          body: payload
        });
      }
      setShowForm(false);
      setEditingId(null);
      setFormData({ nama: "", deskripsi: "", kategori: "", harga: 0, harga_promo: "", is_active: true, urutan: 0, foto_url: "" });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  async function deleteItem(id) {
    if (!confirm("Hapus item menu ini?")) return;
    try {
      await call(`/api/merchant/warkop/${shop.id}/menu-items/${id}`, { method: "DELETE" });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  function editItem(item) {
    setEditingId(item.id);
    setFormData({
      nama: item.nama,
      deskripsi: item.deskripsi || "",
      kategori: item.kategori || "",
      harga: item.harga,
      harga_promo: item.harga_promo || "",
      is_active: item.is_active,
      urutan: item.urutan,
      foto_url: item.foto_url || ""
    });
    setShowForm(true);
  }

  function newItem() {
    setEditingId(null);
    setFormData({ nama: "", deskripsi: "", kategori: "", harga: 0, harga_promo: "", is_active: true, urutan: 0, foto_url: "" });
    setShowForm(true);
  }

  return (
    <section className="panel">
      <div className="section-header-row">
        <h2>Menu & Harga (Item)</h2>
        <button className="btn primary" onClick={newItem}>
          <Plus width={16} height={16} />
          Tambah Item
        </button>
      </div>

      {showForm && (
        <div className="form-overlay panel">
          <h3>{editingId ? "Edit Item" : "Item Baru"}</h3>
          <form className="form-grid" onSubmit={e => { e.preventDefault(); saveItem(); }}>
            <div className="field"><label htmlFor="mi-nama">Nama Item *</label><input id="mi-nama" value={formData.nama} onChange={e => setFormData({...formData, nama: e.target.value})} required /></div>
            <div className="field"><label htmlFor="mi-deskripsi">Deskripsi</label><textarea id="mi-deskripsi" value={formData.deskripsi} onChange={e => setFormData({...formData, deskripsi: e.target.value})} rows={3} /></div>
            <div className="two">
              <div className="field"><label htmlFor="mi-kategori">Kategori</label><input id="mi-kategori" value={formData.kategori} onChange={e => setFormData({...formData, kategori: e.target.value})} placeholder="Minuman, Makanan, Snack" /></div>
              <div className="field"><label htmlFor="mi-urutan">Urutan</label><input id="mi-urutan" type="number" value={formData.urutan} onChange={e => setFormData({...formData, urutan: Number(e.target.value)})} min={0} /></div>
            </div>
            <div className="two">
              <div className="field"><label htmlFor="mi-harga">Harga (Rp) *</label><input id="mi-harga" type="number" value={formData.harga} onChange={e => setFormData({...formData, harga: Number(e.target.value)})} required min={0} /></div>
              <div className="field"><label htmlFor="mi-harga-promo">Harga Promo (Rp)</label><input id="mi-harga-promo" type="number" value={formData.harga_promo} onChange={e => setFormData({...formData, harga_promo: e.target.value ? Number(e.target.value) : ""})} min={0} placeholder="Kosongkan jika tidak ada promo" /></div>
            </div>
            <div className="field"><label htmlFor="mi-foto">URL Foto</label><input id="mi-foto" value={formData.foto_url} onChange={e => setFormData({...formData, foto_url: e.target.value})} placeholder="https://..." /></div>
            <label className="check"><input type="checkbox" checked={formData.is_active} onChange={e => setFormData({...formData, is_active: e.target.checked})} /> Aktif</label>
            {error && <div className="error-box" style={{ gridColumn: "1 / -1" }}>{error}</div>}
            <div className="form-actions">
              <button type="button" className="btn ghost" onClick={() => { setShowForm(false); setEditingId(null); }}>Batal</button>
              <button type="button" className="btn primary" onClick={saveItem}>{editingId ? "Update" : "Buat"}</button>
            </div>
          </form>
        </div>
      )}

      <div className="table-wrapper">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Nama</th>
              <th>Kategori</th>
              <th>Harga</th>
              <th>Promo</th>
              <th>Status</th>
              <th>Urutan</th>
              <th>Aksi</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>
                  <strong>{item.nama}</strong>
                  {item.deskripsi && (<> <br /> <small>{item.deskripsi}</small> </>)}
                </td>
                <td>{item.kategori || "-"}</td>
                <td>Rp {item.harga.toLocaleString("id-ID")}</td>
                <td>{item.harga_promo ? `Rp ${item.harga_promo.toLocaleString("id-ID")}` : "-"}</td>
                <td><span className={`status-badge ${item.is_active ? "success" : "muted"}`}>{item.is_active ? "Aktif" : "Nonaktif"}</span></td>
                <td>{item.urutan}</td>
                <td>
                  <div className="action-buttons">
                    <button className="btn-icon" onClick={() => editItem(item)} title="Edit"><Edit width={16} height={16} /></button>
                    <button className="btn-icon danger" onClick={() => { if (confirm("Hapus item ini?")) { call(`/api/merchant/warkop/${shop.id}/menu-items/${item.id}`, { method: "DELETE" }).then(load).catch(e => alert(e.message)); } }} title="Hapus"><Trash2 width={16} height={16} /></button>
                    <button className="btn-icon" onClick={() => alert(JSON.stringify(item, null, 2))} title="Riwayat Harga"><History width={16} height={16} /></button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Uploads({ shop, reload }) {
  const { call } = useAuth();
  const [menu, setMenu] = useState([]);
  const [file, setFile] = useState(null);
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => call(`/api/merchant/warkop/${shop.id}/menu`).then(setMenu).catch(() => {}), [call, shop.id]);
  useEffect(() => { load(); }, [load]);

  async function post(path, f, extra = {}) {
    const fd = new FormData();
    fd.append("file", f);
    Object.entries(extra).forEach(([k, v]) => fd.append(k, v));
    setBusy(true);
    setError("");
    try {
      await call(path, { method: "POST", body: fd });
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  async function addMenu(e) {
    e.preventDefault();
    if (!file) return;
    if (await post(`/api/merchant/warkop/${shop.id}/menu`, file, { caption })) {
      setFile(null);
      setCaption("");
      e.target.reset();
      load();
    }
  }
  async function cover(e) {
    const f = e.target.files?.[0];
    if (f && (await post(`/api/merchant/warkop/${shop.id}/cover`, f))) reload();
    e.target.value = "";
  }
  async function del(id) {
    if (!confirm("Hapus gambar menu ini?")) return;
    try {
      await call(`/api/merchant/warkop/${shop.id}/menu/${id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <section className="panel">
      <h2>Menu dan foto (Gambar)</h2>
      <p className="hint">Unggah foto atau hasil scan daftar menu beserta harganya. Format JPG, PNG, atau WebP, maksimal 5 MB, hingga 10 gambar.</p>
      {error && <div className="error-box" role="alert" style={{ margin: "8px 0" }}>{error}</div>}
      <div className="menu-grid" style={{ margin: "12px 0" }}>
        {menu.map((m) => (
          <div key={m.id} className="menu-thumb">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={assetUrl(m.url)} alt={m.caption || "Menu"} />
            {m.caption && <span>{m.caption}</span>}
            <button type="button" className="link-btn" onClick={() => del(m.id)}>Hapus</button>
          </div>
        ))}
        {menu.length === 0 && <p className="hint">Belum ada gambar menu.</p>}
      </div>
      <form className="form-grid" onSubmit={addMenu}>
        <div className="field"><label htmlFor="mf">Gambar menu</label>
          <input id="mf" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files?.[0] || null)} required /></div>
        <div className="field"><label htmlFor="mc">Keterangan (opsional)</label>
          <input id="mc" value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={100} placeholder="Mis. Kopi dan minuman" /></div>
        <button className="btn" disabled={busy || !file}>{busy ? "Mengunggah..." : "Unggah menu"}</button>
      </form>
      <div className="field" style={{ marginTop: 16 }}>
        <label htmlFor="cv">Ganti foto sampul</label>
        <input id="cv" type="file" accept="image/jpeg,image/png,image/webp" onChange={cover} disabled={busy} />
        {shop.foto_utama && <p className="hint">Sampul saat ini sudah ada.</p>}
      </div>
    </section>
  );
}

function Incoming({ shop }) {
  const { call } = useAuth();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(
    () => call("/api/merchant/reservations", { params: { warkop_id: shop.id } }).then(setRows).catch((e) => setError(e.message)),
    [call, shop.id]
  );
  useEffect(() => { load(); }, [load]);

  async function decide(id, status) {
    try {
      await call(`/api/merchant/reservations/${id}/status`, { method: "POST", body: { status } });
      load();
    } catch (e) {
      setError(e.message);
    }
  }
  const today = new Date().toISOString().slice(0, 10);
  const list = (rows || []).filter((r) => r.tanggal >= today || r.status === "pending");
  return (
    <section className="panel">
      <h2>Reservasi masuk</h2>
      {error && <div className="error-box" role="alert">{error}</div>}
      {rows === null ? <div className="skeleton" style={{ height: 60 }} /> : list.length === 0 ? (
        <p className="hint">Belum ada reservasi mendatang.</p>
      ) : (
        <div className="res-list">
          {list.map((r) => (
            <article key={r.id} className="res-card">
              <div>
                <h3>{r.user_nama} · {r.jumlah_orang} orang</h3>
                <p>{fmtTgl(r.tanggal)}, {r.jam.replace(":", ".")} WIB</p>
                {r.catatan && <p className="hint">Catatan: {r.catatan}</p>}
              </div>
              <div className="res-side">
                <span className={`pill ${STATUS[r.status][1]}`}>{STATUS[r.status][0]}</span>
                {(r.status === "pending" || r.status === "confirmed") && (
                  <div style={{ display: "flex", gap: 6 }}>
                    {r.status === "pending" && <button className="btn" style={{ height: 36 }} onClick={() => decide(r.id, "confirmed")}>Terima</button>}
                    <button className="btn ghost" style={{ height: 36 }} onClick={() => decide(r.id, "rejected")}>Tolak</button>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

const CLAIM_LABEL = {
  pending: "Menunggu persetujuan Super Admin",
  under_review: "Sedang ditinjau",
  approved: "Disetujui",
  rejected: "Ditolak",
  cancelled: "Dibatalkan",
  disputed: "Disengketakan",
};

function ClaimPanel({ onDone }) {
  const { call, user } = useAuth();
  const [shops, setShops] = useState([]);
  const [claims, setClaims] = useState([]);
  const [q, setQ] = useState("");
  const [f, setF] = useState({
    warkop_id: "",
    nama_lengkap: user?.name || "",
    nomor_telepon: "",
    alamat_bisnis: "",
    hubungan_bisnis: "Pemilik",
    catatan_tambahan: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const loadShops = useCallback(
    () => call("/api/merchant/available-warkop", { params: { q, limit: 100 } }).then(setShops).catch((e) => setError(e.message)),
    [call, q]
  );
  const loadClaims = useCallback(
    () => call("/api/merchant/ownership-claims/my").then(setClaims).catch(() => {}),
    [call]
  );
  useEffect(() => { loadClaims(); }, [loadClaims]);
  useEffect(() => { loadShops(); }, [loadShops]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    setBusy(true);
    try {
      await call("/api/merchant/ownership-claims", {
        method: "POST",
        body: {
          warkop_id: Number(f.warkop_id),
          nama_lengkap: f.nama_lengkap,
          nomor_telepon: f.nomor_telepon,
          alamat_bisnis: f.alamat_bisnis,
          hubungan_bisnis: f.hubungan_bisnis,
          bukti_kepemilikan: [],
          catatan_tambahan: f.catatan_tambahan.trim() || null,
        },
      });
      setMsg("Klaim terkirim. Kepemilikan baru aktif setelah disetujui Super Admin.");
      setF({ ...f, warkop_id: "", nomor_telepon: "", alamat_bisnis: "", catatan_tambahan: "" });
      loadClaims();
      loadShops();
      onDone?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const chosen = shops.find((s) => s.id === Number(f.warkop_id));

  return (
    <section className="panel form-grid">
      <h2>Klaim tempat yang sudah terdaftar</h2>
      <p className="hint" style={{ margin: 0 }}>
        Pilih warkop yang sudah ada di peta (termasuk hasil impor OSM yang belum punya pemilik merchant) lalu ajukan
        klaim. Status klaim tetap <strong>menunggu</strong> sampai Super Admin menyetujui; setelah disetujui, tempat
        masuk ke dashboard Anda. Jika tempat belum ada sama sekali, gunakan form pendaftaran di bawah.
      </p>

      <div className="field">
        <label htmlFor="cari-warkop">Cari tempat</label>
        <input id="cari-warkop" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nama, alamat, atau kota" />
      </div>

      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label htmlFor="klaim-warkop">Tempat yang diklaim</label>
          <select id="klaim-warkop" value={f.warkop_id} onChange={set("warkop_id")} required>
            <option value="">— Pilih tempat —</option>
            {shops.map((s) => (
              <option key={s.id} value={s.id}>{s.nama} · {s.kota}</option>
            ))}
          </select>
          {shops.length === 0 && <p className="hint">Tidak ada tempat tanpa pemilik yang cocok. Jika tempat belum ada, daftarkan lewat form di bawah.</p>}
          {chosen && <p className="hint">{chosen.alamat}</p>}
        </div>
        <div className="two">
          <div className="field"><label htmlFor="kn">Nama lengkap</label><input id="kn" value={f.nama_lengkap} onChange={set("nama_lengkap")} required minLength={2} /></div>
          <div className="field"><label htmlFor="kt">Nomor telepon</label><input id="kt" value={f.nomor_telepon} onChange={set("nomor_telepon")} required minLength={5} placeholder="08xx" /></div>
        </div>
        <div className="field"><label htmlFor="ka">Alamat bisnis</label><input id="ka" value={f.alamat_bisnis} onChange={set("alamat_bisnis")} required minLength={5} /></div>
        <div className="field"><label htmlFor="kh">Hubungan dengan tempat</label><input id="kh" value={f.hubungan_bisnis} onChange={set("hubungan_bisnis")} required minLength={2} placeholder="Pemilik, pengelola, keluarga pemilik…" /></div>
        <div className="field"><label htmlFor="kc">Catatan tambahan (opsional)</label><textarea id="kc" value={f.catatan_tambahan} onChange={set("catatan_tambahan")} rows={3} maxLength={1000} /></div>
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="btn" disabled={busy || !f.warkop_id}>{busy ? "Mengirim..." : "Ajukan klaim"}</button>
        {msg && <p className="hint" role="status">{msg}</p>}
      </form>

      {claims.length > 0 && (
        <div style={{ marginTop: 12 }}>
          <h3 style={{ fontSize: 15, marginBottom: 8 }}>Klaim saya</h3>
          <ul style={{ display: "grid", gap: 6, listStyle: "none", padding: 0 }}>
            {claims.map((c) => (
              <li key={c.id} className="hint">
                <strong>{c.warkop_nama || `Warkop #${c.warkop_id}`}</strong> — {CLAIM_LABEL[c.status] || c.status}
                {c.alasan_penolakan ? ` (${c.alasan_penolakan})` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}


export default function Kelola() {
  const { user, ready, call } = useAuth();
  const router = useRouter();
  const [shops, setShops] = useState(null);
  const [sel, setSel] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(
    () => call("/api/merchant/warkop").then((r) => { setShops(r); setSel((s) => s ?? r[0]?.id ?? null); }).catch((e) => setError(e.message)),
    [call]
  );
  useEffect(() => {
    if (!ready) return;
    if (!user) return router.replace("/masuk?next=/kelola");
    if (user.role === "user") return router.replace("/profil");
    load();
  }, [ready, user, router, load]);

  if (!user || user.role === "user") return <div className="page" />;
  const shop = shops?.find((s) => s.id === sel);

  return (
    <div className="page">
      <h1 className="page-title">Kelola tempat</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      {shops === null ? <div className="skeleton" style={{ height: 120 }} /> : shops.length === 0 ? (
        <>
          <p className="notice" style={{ marginBottom: 16 }}>Anda belum punya tempat. Daftarkan tempat baru atau klaim tempat yang sudah terdaftar di bawah ini.</p>
          <CreateShop onDone={load} />
          <ClaimPanel onDone={load} />
        </>
      ) : (
        <>
          {shops.length > 1 && (
            <div className="field" style={{ maxWidth: 360, marginBottom: 12 }}>
              <label htmlFor="pilih">Tempat</label>
              <select id="pilih" value={sel ?? ""} onChange={(e) => setSel(Number(e.target.value))}>
                {shops.map((s) => <option key={s.id} value={s.id}>{s.nama}</option>)}
              </select>
            </div>
          )}
          {shop && (
            <div className="detail-grid" key={shop.id}>
              <div>
                <section className="panel">
                  <h2>{shop.nama}</h2>
                  <p className="hint">{VERIF[shop.status_verifikasi]}</p>
                  {shop.status_verifikasi === "approved" && <Link className="btn ghost" style={{ marginTop: 10 }} href={`/kopi/${shop.id}`}>Lihat halaman publik</Link>}
                </section>
                <Settings shop={shop} reload={load} />
                <PricePanel shop={shop} reload={load} />
                <MenuItems shop={shop} reload={load} />
                <Uploads shop={shop} reload={load} />
              </div>
              <div><Incoming shop={shop} /></div>
            </div>
          )}
          <details style={{ marginTop: 16 }}><summary className="link-btn">Daftarkan tempat lain</summary><CreateShop onDone={load} /></details>
          <details style={{ marginTop: 16 }}><summary className="link-btn">Klaim tempat yang sudah terdaftar</summary><ClaimPanel onDone={load} /></details>
        </>
      )}
    </div>
  );
}
