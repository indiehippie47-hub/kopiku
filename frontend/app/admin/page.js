"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "../lib/auth";
import { assetUrl } from "../lib/api";
import { Home, Users, Store, ClipboardList, Menu, Settings, AlertCircle, CheckCircle, XCircle, Clock, Trash2, Search, Filter, ChevronDown, ChevronUp, Download, Upload, Eye, Shield, Crown, MapPin, DollarSign, Coffee, FileText, History, Bell, LogOut, ArrowLeft } from "../components/Icons";

const ROLE_LABEL = { super_admin: "Super Admin", admin: "Admin", merchant: "Merchant", user: "Pengguna" };
const VERIF_LABEL = { pending: "Menunggu", approved: "Disetujui", rejected: "Ditolak" };
const VERIF_COLOR = { pending: "warning", approved: "success", rejected: "danger" };
const CLAIM_STATUS = { pending: "Menunggu", under_review: "Ditinjau", approved: "Disetujui", rejected: "Ditolak", cancelled: "Dibatalkan", disputed: "Disput" };
const STATUS_COLOR = { pending: "warning", under_review: "info", approved: "success", rejected: "danger", cancelled: "muted", disputed: "warning" };

function AdminNav({ active, onChange }) {
  const items = [
    { key: "overview", label: "Ringkasan", Icon: Home },
    { key: "warkop", label: "Kelola Warkop", Icon: Store },
    { key: "claims", label: "Klaim Kepemilikan", Icon: ClipboardList },
    { key: "users", label: "Pengguna", Icon: Users },
    { key: "audit", label: "Log Audit", Icon: History },
    { key: "settings", label: "Pengaturan", Icon: Settings },
  ];
  return (
    <nav className="admin-sidenav" aria-label="Navigasi admin">
      <div className="sidenav-header">
        <Link href="/admin" className="brand">
          <Shield width={24} height={24} />
          <span>KopiKu Admin</span>
        </Link>
        <p className="sidenav-role">Panel Administrasi</p>
      </div>
      <ul className="sidenav-list" role="navigation" aria-label="Menu admin">
        {items.map(({ key, label, Icon }) => (
          <li key={key}>
            <button
              className={`sidenav-item ${active === key ? "active" : ""}`}
              onClick={() => onChange(key)}
              aria-current={active === key ? "page" : undefined}
            >
              <Icon width={20} height={20} />
              <span>{label}</span>
            </button>
          </li>
        ))}
      </ul>
      <div className="sidenav-footer">
        <Link href="/" className="sidenav-item">
          <ArrowLeft width={20} height={20} />
          <span>Kembali ke Situs</span>
        </Link>
      </div>
    </nav>
  );
}

function StatCard({ label, value, Icon, color = "primary", trend }) {
  return (
    <article className={`stat-card ${color}`}>
      <div className="stat-icon"><Icon width={24} height={24} /></div>
      <div className="stat-content">
        <p className="stat-label">{label}</p>
        <p className="stat-value">{value ?? "–"}</p>
        {trend && <span className={`stat-trend ${trend.up ? "up" : "down"}`}>{trend.label}</span>}
      </div>
    </article>
  );
}

function Overview({ stats, recentClaims, recentImports, error, updatedAt }) {
  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Ringkasan Platform</h2>
        <p className="section-desc">
          Statistik real-time dari database KopiKu
          {updatedAt ? ` • diperbarui ${updatedAt.toLocaleTimeString("id-ID")}` : ""}
        </p>
      </header>
      {error && <p className="error-box">{error}</p>}
      <div className="stats-grid">
        <StatCard label="Total Warkop" value={stats.total_warkop} Icon={Store} />
        <StatCard label="Manual" value={stats.manual_warkop} Icon={MapPin} color="secondary" />
        <StatCard label="OSM Import" value={stats.osm_warkop} Icon={Download} color="accent" />
        <StatCard label="Terverifikasi" value={stats.verified_warkop} Icon={CheckCircle} color="success" />
        <StatCard label="Pengguna" value={stats.total_users} Icon={Users} />
        <StatCard label="Merchant" value={stats.total_merchants} Icon={Crown} color="warning" />
        <StatCard label="Klaim Pending" value={stats.pending_claims} Icon={Clock} color="warning" />
        <StatCard label="Klaim Disetujui" value={stats.approved_claims} Icon={CheckCircle} color="success" />
        <StatCard label="Menu Items" value={stats.total_menu_items} Icon={Menu} color="accent" />
        <StatCard label="Import Baru" value={stats.recent_imports} Icon={Download} color="info" />
        <StatCard label="Import Gagal" value={stats.failed_imports} Icon={XCircle} color={stats.failed_imports > 0 ? "danger" : "success"} />
      </div>

      <div className="overview-cards">
        <section className="panel">
          <h3>Klaim Kepemilikan Terbaru</h3>
          {recentClaims.length === 0 ? (
            <p className="hint">Belum ada klaim baru.</p>
          ) : (
            <div className="claim-list">
              {recentClaims.map((c) => (
                <article key={c.id} className="claim-item">
                  <div className="claim-info">
                    <h4>{c.warkop_nama || `Warkop #${c.warkop_id}`}</h4>
                    <p className="claim-meta">{c.user_nama} ({c.user_email}) • {c.hubungan_bisnis}</p>
                  </div>
                  <span className={`badge ${STATUS_COLOR[c.status] || "muted"}`}>{CLAIM_STATUS[c.status] || c.status}</span>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <h3>Import OSM Terbaru</h3>
          {recentImports.length === 0 ? (
            <p className="hint">Belum ada aktivitas import.</p>
          ) : (
            <div className="import-list">
              {recentImports.map((i) => (
                <article key={i.id} className="import-item">
                  <div className="import-info">
                    <h4>{i.nama}</h4>
                    <p className="import-meta">{i.osm_type}/{i.osm_id} • {new Date(i.created_at).toLocaleString("id-ID")}</p>
                  </div>
                  <span className={`badge ${i.status === "imported" ? "success" : i.status === "failed" ? "danger" : i.status === "updated" ? "info" : "warning"}`}>{i.status}</span>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </section>
  );
}

function WarkopManagement({ call }) {
  const [shops, setShops] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({ status: "", source: "", search: "", page: 1 });
  const [pagination, setPagination] = useState({ total: 0, page: 1, limit: 20 });

  useEffect(() => {
    load();
  }, [filters]);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (filters.status) params.set("status", filters.status);
      if (filters.source) params.set("source", filters.source);
      if (filters.search) params.set("search", filters.search);
      params.set("page", filters.page);
      params.set("limit", pagination.limit);

      const data = await call(`/api/admin/warkop/all?${params.toString()}`);
      setShops(data.items || data);
      setPagination(prev => ({ ...prev, total: data.total || data.length }));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function updateStatus(id, status) {
    try {
      await call(`/api/admin/warkop/${id}/verify`, { method: "PUT", body: { status } });
      load();
    } catch (e) {
      alert(e.message);
    }
  }

  async function archive(id) {
    if (!confirm("Arsipkan warkop ini?")) return;
    try {
      await call(`/api/admin/warkop/${id}/archive`, { method: "PUT" });
      load();
    } catch (e) {
      alert(e.message);
    }
  }

  if (loading) return <div className="skeleton" style={{ height: 200 }} />;

  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Kelola Warkop</h2>
        <p className="section-desc">Kelola semua warkop (manual, OSM, admin)</p>
      </header>

      <div className="filters-bar">
        <div className="filter-group">
          <select value={filters.status} onChange={e => setFilters({...filters, status: e.target.value, page: 1})}>
            <option value="">Semua Status</option>
            <option value="pending">Pending</option>
            <option value="approved">Disetujui</option>
            <option value="rejected">Ditolak</option>
          </select>
          <select value={filters.source} onChange={e => setFilters({...filters, source: e.target.value, page: 1})}>
            <option value="">Semua Sumber</option>
            <option value="manual">Manual</option>
            <option value="osm">OSM</option>
            <option value="admin">Admin</option>
          </select>
          <input
            type="search"
            placeholder="Cari nama, alamat..."
            value={filters.search}
            onChange={e => setFilters({...filters, search: e.target.value, page: 1})}
            className="search-input"
          />
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="table-wrapper">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Nama</th>
              <th>Sumber</th>
              <th>Kota</th>
              <th>Status</th>
              <th>Pemilik</th>
              <th>Aksi</th>
            </tr>
          </thead>
          <tbody>
            {shops.map((s) => (
              <tr key={s.id}>
                <td>
                  <strong>{s.nama}</strong>
                  <br />
                  <small>{s.alamat}</small>
                </td>
                <td>
                  <span className={`source-badge ${s.sumber}`}>{s.sumber.toUpperCase()}</span>
                  {s.osm_id && <small>OSM: {s.osm_type}/{s.osm_id}</small>}
                </td>
                <td>{s.kota} {s.area && `(${s.area})`}</td>
                <td>
                  <span className={`status-badge ${VERIF_COLOR[s.status_verifikasi]}`}>{VERIF_LABEL[s.status_verifikasi]}</span>
                </td>
                <td>
                  {s.owner_id ? (
                    <>
                      <span>User #{s.owner_id}</span>
                      {s.owner_nama && (<> <br /> <small>{s.owner_nama}</small> </>)}
                    </>
                  ) : (
                    <span className="muted">Belum ada pemilik</span>
                  )}
                </td>
                <td>
                  <div className="action-buttons">
                    <button className="btn-icon" onClick={() => updateStatus(s.id, s.status_verifikasi === "approved" ? "pending" : "approved")} title={s.status_verifikasi === "approved" ? "Set pending" : "Setujui"}>
                      {s.status_verifikasi === "approved" ? <Clock width={16} height={16} /> : <CheckCircle width={16} height={16} />}
                    </button>
                    <button className="btn-icon danger" onClick={() => updateStatus(s.id, "rejected")} title="Tolak">
                      <XCircle width={16} height={16} />
                    </button>
                    <button className="btn-icon warning" onClick={() => archive(s.id)} title="Arsipkan">
                      <Trash2 width={16} height={16} />
                    </button>
                    <Link href={`/kopi/${s.id}`} target="_blank" className="btn-icon" title="Lihat publik">
                      <Eye width={16} height={16} />
                    </Link>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <button disabled={filters.page === 1} onClick={() => setFilters({...filters, page: filters.page - 1})}>Sebelumnya</button>
        <span>Halaman {filters.page} dari {Math.ceil(pagination.total / pagination.limit)}</span>
        <button disabled={filters.page >= Math.ceil(pagination.total / pagination.limit)} onClick={() => setFilters({...filters, page: filters.page + 1})}>Selanjutnya</button>
      </div>
    </section>
  );
}

function ClaimsManagement({ call }) {
  const [claims, setClaims] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    load();
  }, [statusFilter]);

  async function load() {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      params.set("limit", 50);
      const data = await call(`/api/admin/ownership-claims?${params.toString()}`);
      setClaims(data.items || data);
    } catch (e) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function review(claimId, action) {
    const reason = action === "reject" ? prompt("Alasan penolakan:") : undefined;
    if (action === "reject" && !reason) return;
    try {
      await call(`/api/admin/ownership-claims/${claimId}/review`, {
        method: "PUT",
        body: { action, alasan_penolakan: reason }
      });
      load();
    } catch (e) {
      alert(e.message);
    }
  }

  if (loading) return <div className="skeleton" style={{ height: 200 }} />;

  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Klaim Kepemilikan</h2>
        <p className="section-desc">Review dan kelola klaim kepemilikan warkop oleh merchant</p>
      </header>

      <div className="filters-bar">
        <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          <option value="">Semua Status</option>
          <option value="pending">Pending</option>
          <option value="under_review">Ditinjau</option>
          <option value="approved">Disetujui</option>
          <option value="rejected">Ditolak</option>
          <option value="disputed">Disput</option>
        </select>
      </div>

      <div className="table-wrapper">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Warkop</th>
              <th>Pemohon</th>
              <th>Hubungan</th>
              <th>Telepon</th>
              <th>Status</th>
              <th>Tanggal</th>
              <th>Aksi</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((c) => (
              <tr key={c.id}>
                <td>
                  <strong>{c.warkop_nama || `Warkop #${c.warkop_id}`}</strong>
                </td>
                <td>
                  <strong>{c.user_nama}</strong>
                  <br />
                  <small>{c.user_email}</small>
                </td>
                <td>{c.hubungan_bisnis}</td>
                <td>{c.nomor_telepon}</td>
                <td>
                  <span className={`status-badge ${STATUS_COLOR[c.status] || "muted"}`}>{CLAIM_STATUS[c.status] || c.status}</span>
                </td>
                <td>{new Date(c.created_at).toLocaleDateString("id-ID")}</td>
                <td>
                  <div className="action-buttons">
                    {c.status === "pending" || c.status === "under_review" ? (
                      <>
                        <button className="btn-icon success" onClick={() => review(c.id, "approve")} title="Setujui">
                          <CheckCircle width={16} height={16} />
                        </button>
                        <button className="btn-icon danger" onClick={() => review(c.id, "reject")} title="Tolak">
                          <XCircle width={16} height={16} />
                        </button>
                        <button className="btn-icon info" onClick={() => review(c.id, "request_more_info")} title="Minta Info">
                          <AlertCircle width={16} height={16} />
                        </button>
                      </>
                    ) : (
                      <span className="muted">Selesai</span>
                    )}
                    <button className="btn-icon" onClick={() => alert(JSON.stringify(c, null, 2))} title="Detail">
                      <Eye width={16} height={16} />
                    </button>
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

function UsersManagement({ call, currentUser }) {
  const isSuper = currentUser?.role === "super_admin";
  const [data, setData] = useState({ total: 0, items: [] });
  const [warkops, setWarkops] = useState([]);
  const [q, setQ] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "200" });
      if (q.trim()) params.set("q", q.trim());
      if (roleFilter) params.set("role", roleFilter);
      const res = await call(`/api/admin/users?${params.toString()}`);
      setData({ total: res.total ?? 0, items: res.items || [] });
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [call, q, roleFilter]);

  useEffect(() => { load(); }, [load]);

  async function loadWarkops() {
    try {
      setWarkops(await call("/api/admin/warkop/all?limit=200"));
    } catch {
      /* daftar tempat gagal dimuat; dropdown tetap kosong */
    }
  }

  useEffect(() => {
    if (isSuper) loadWarkops();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isSuper, call]);

  async function act(id, fn, successMessage) {
    setBusyId(id);
    setError("");
    setMsg("");
    try {
      await fn();
      setMsg(successMessage);
      await load();
      if (isSuper) await loadWarkops();
    } catch (e) {
      setError(e.message);
      alert(e.message);
    } finally {
      setBusyId(null);
    }
  }

  function changeRole(u, role) {
    if (role === u.role) return;
    if (!confirm(`Ubah peran ${u.name} menjadi ${ROLE_LABEL[role]}?`)) return;
    act(u.id, () => call(`/api/admin/users/${u.id}/role`, { method: "PUT", body: { role } }),
      `Peran ${u.name} diubah menjadi ${ROLE_LABEL[role]}.`);
  }

  function toggleActive(u) {
    const next = !u.is_active;
    if (!confirm(`${next ? "Aktifkan" : "Nonaktifkan"} akun ${u.name}?`)) return;
    act(u.id, () => call(`/api/admin/users/${u.id}/status`, { method: "PUT", body: { is_active: next } }),
      `Akun ${u.name} ${next ? "diaktifkan" : "dinonaktifkan"}.`);
  }

  function assignWarkop(u, warkopId) {
    if (!warkopId) return;
    const w = warkops.find((x) => x.id === Number(warkopId));
    const label = w ? w.nama : `#${warkopId}`;
    if (!confirm(`Tetapkan '${label}' sebagai milik ${u.name}?`)) return;
    act(u.id, () => call(`/api/admin/users/${u.id}/warkop/${warkopId}`, { method: "PUT" }),
      `'${label}' kini menjadi milik ${u.name}.`);
  }

  function releaseWarkop(u, w) {
    if (!confirm(`Lepas kepemilikan '${w.nama}' dari ${u.name}?`)) return;
    act(u.id, () => call(`/api/admin/warkop/${w.id}/owner`, { method: "DELETE" }),
      `Kepemilikan '${w.nama}' dilepas.`);
  }

  const canManage = (u) => isSuper && u.role !== "super_admin" && u.id !== currentUser?.id;

  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Manajemen Pengguna</h2>
        <p className="section-desc">
          {data.total} akun terdaftar. Ubah peran, aktifkan/nonaktifkan akun, dan tetapkan warkop lewat dropdown.
        </p>
      </header>

      <form
        className="admin-toolbar"
        style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}
        onSubmit={(e) => { e.preventDefault(); load(); }}
      >
        <input
          className="input"
          style={{ maxWidth: 260 }}
          placeholder="Cari nama atau email…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select className="input" style={{ maxWidth: 180 }} value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
          <option value="">Semua peran</option>
          <option value="user">Pengguna</option>
          <option value="merchant">Merchant</option>
          <option value="admin">Admin</option>
          <option value="super_admin">Super Admin</option>
        </select>
        <button className="btn" type="submit">Cari</button>
      </form>

      {error && <div className="error-box" role="alert" style={{ marginBottom: 10 }}>{error}</div>}
      {msg && <p className="hint" role="status" style={{ marginBottom: 10 }}>{msg}</p>}

      {loading ? (
        <div className="skeleton" style={{ height: 200 }} />
      ) : data.items.length === 0 ? (
        <p className="hint">Tidak ada pengguna yang cocok.</p>
      ) : (
        <div className="table-wrapper">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Nama</th>
                <th>Email</th>
                <th>Peran</th>
                <th>Tempat yang dikelola</th>
                <th>Status</th>
                <th>Dibuat</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => {
                const assignable = warkops.filter((w) => w.owner_id !== u.id);
                const disabled = busyId === u.id || !canManage(u);
                return (
                  <tr key={u.id}>
                    <td>{u.name}</td>
                    <td>{u.email}</td>
                    <td>
                      {isSuper && u.role !== "super_admin" && u.id !== currentUser?.id ? (
                        <select
                          className="input"
                          style={{ minWidth: 130 }}
                          value={u.role}
                          disabled={disabled}
                          onChange={(e) => changeRole(u, e.target.value)}
                          aria-label={`Peran ${u.name}`}
                        >
                          <option value="user">Pengguna</option>
                          <option value="merchant">Merchant</option>
                          <option value="admin">Admin</option>
                        </select>
                      ) : (
                        <span className={`role-badge ${u.role === "super_admin" ? "warning" : u.role === "admin" ? "info" : u.role === "merchant" ? "success" : "muted"}`}>
                          {ROLE_LABEL[u.role] || u.role}
                        </span>
                      )}
                    </td>
                    <td style={{ minWidth: 220 }}>
                      {u.warkops.length === 0 ? (
                        <span className="hint">Belum ada</span>
                      ) : (
                        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                          {u.warkops.map((w) => (
                            <span key={w.id} className="status-badge info" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                              {w.nama}
                              {isSuper && (
                                <button
                                  type="button"
                                  className="link-btn"
                                  disabled={disabled}
                                  title="Lepas kepemilikan"
                                  onClick={() => releaseWarkop(u, w)}
                                  style={{ lineHeight: 1 }}
                                >
                                  ×
                                </button>
                              )}
                            </span>
                          ))}
                        </div>
                      )}
                      {isSuper && u.role !== "user" && u.role !== "super_admin" && (
                        <select
                          className="input"
                          style={{ marginTop: 6, minWidth: 220 }}
                          value=""
                          disabled={disabled}
                          onChange={(e) => assignWarkop(u, e.target.value)}
                          aria-label={`Tetapkan warkop untuk ${u.name}`}
                        >
                          <option value="">＋ Tetapkan tempat…</option>
                          {assignable.map((w) => (
                            <option key={w.id} value={w.id}>
                              {w.nama}{w.owner_id ? ` — milik ${w.owner_nama || "pengguna lain"}` : " — tanpa pemilik"}
                            </option>
                          ))}
                        </select>
                      )}
                    </td>
                    <td>
                      <span className={`status-badge ${u.is_active ? "success" : "danger"}`}>
                        {u.is_active ? "Aktif" : "Nonaktif"}
                      </span>
                    </td>
                    <td>{new Date(u.created_at).toLocaleDateString("id-ID")}</td>
                    <td>
                      <div className="action-buttons">
                        {canManage(u) && (
                          <button
                            className={`btn-icon ${u.is_active ? "warning" : ""}`}
                            onClick={() => toggleActive(u)}
                            disabled={busyId === u.id}
                            title={u.is_active ? "Nonaktifkan" : "Aktifkan"}
                          >
                            {u.is_active ? <XCircle width={16} height={16} /> : <CheckCircle width={16} height={16} />}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function AuditLogs({ call }) {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await call("/api/admin/audit-logs?limit=100");
      setLogs(data.items || data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  if (loading) return <div className="skeleton" style={{ height: 200 }} />;

  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Log Audit</h2>
        <p className="section-desc">Riwayat tindakan administratif penting</p>
      </header>
      <div className="table-wrapper">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Waktu</th>
              <th>Aktor</th>
              <th>Aksi</th>
              <th>Entitas</th>
              <th>Deskripsi</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td>{new Date(l.created_at).toLocaleString("id-ID")}</td>
                <td>{l.user_nama} ({l.user_role})</td>
                <td><code>{l.action}</code></td>
                <td>{l.entity_type} #{l.entity_id}</td>
                <td>{l.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function AdminSettings({ call }) {
  const [settings, setSettings] = useState({});
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await call("/api/admin/settings");
      setSettings(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function save() {
    try {
      await call("/api/admin/settings", { method: "PUT", body: settings });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (e) {
      alert(e.message);
    }
  }

  return (
    <section className="admin-section">
      <header className="section-header">
        <h2>Pengaturan Platform</h2>
        <p className="section-desc">Konfigurasi sistem KopiKu</p>
      </header>
      <form className="panel form-grid" onSubmit={e => { e.preventDefault(); save(); }}>
        <div className="field"><label>Nama Platform</label><input value={settings.app_name || "KopiKu"} onChange={e => setSettings({...settings, app_name: e.target.value})} /></div>
        <div className="field"><label>Email Admin</label><input value={settings.admin_email || "admin@kopiku.local"} onChange={e => setSettings({...settings, admin_email: e.target.value})} /></div>
        <div className="field"><label>Max Area Discovery (km²)</label><input type="number" value={settings.max_discovery_area || 400} onChange={e => setSettings({...settings, max_discovery_area: Number(e.target.value)})} /></div>
        <div className="field"><label>Default Radius Dedup (m)</label><input type="number" value={settings.dedup_radius || 60} onChange={e => setSettings({...settings, dedup_radius: Number(e.target.value)})} /></div>
        <label className="check"><input type="checkbox" checked={settings.auto_import || false} onChange={e => setSettings({...settings, auto_import: e.target.checked})} /> Auto-import OSM saat discovery</label>
        <label className="check"><input type="checkbox" checked={settings.require_claim_approval || true} onChange={e => setSettings({...settings, require_claim_approval: e.target.checked})} /> Klaim merchant butuh persetujuan Super Admin</label>
        <div className="form-actions">
          <button type="submit" className="btn primary" disabled={saved}>{saved ? "Tersimpan!" : "Simpan Pengaturan"}</button>
        </div>
      </form>
    </section>
  );
}

export default function AdminDashboard() {
  const { user, ready, call } = useAuth();
  const router = useRouter();
  const [activeTab, setActiveTab] = useState("overview");
  const [stats, setStats] = useState({});
  const [recentClaims, setRecentClaims] = useState([]);
  const [recentImports, setRecentImports] = useState([]);
  const [dashError, setDashError] = useState("");
  const [updatedAt, setUpdatedAt] = useState(null);

  useEffect(() => {
    if (!ready) return;
    if (!user) return router.replace("/masuk?next=/admin");
    if (user.role !== "super_admin" && user.role !== "admin") return router.replace("/");

    let cancelled = false;

    async function load() {
      // allSettled: satu endpoint gagal tidak boleh mengosongkan seluruh kartu.
      const [statsRes, claimsRes, importsRes] = await Promise.allSettled([
        call("/api/admin/dashboard/stats"),
        call("/api/admin/ownership-claims?status=pending&limit=5"),
        call("/api/discovery/admin/import-logs?status=imported&limit=5"),
      ]);
      if (cancelled) return;

      if (statsRes.status === "fulfilled") {
        setStats(statsRes.value || {});
        setDashError("");
        setUpdatedAt(new Date());
      } else {
        setDashError(statsRes.reason?.message || "Gagal memuat statistik dashboard.");
      }
      if (claimsRes.status === "fulfilled") {
        const v = claimsRes.value;
        setRecentClaims(v.items || v || []);
      }
      if (importsRes.status === "fulfilled") {
        const v = importsRes.value;
        setRecentImports(v.items || v || []);
      }
    }

    load();
    // Angka "real-time" ikut diperbarui tanpa reload halaman.
    const timer = setInterval(load, 30000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [ready, user, router, call]);

  if (!user || (user.role !== "super_admin" && user.role !== "admin")) return <div className="page" />;
  if (!ready) return <div className="skeleton" style={{ height: 200 }} />;

  const tabs = [
    { key: "overview", label: "Ringkasan", Icon: Home, component: <Overview stats={stats} recentClaims={recentClaims} recentImports={recentImports} error={dashError} updatedAt={updatedAt} /> },
    { key: "warkop", label: "Kelola Warkop", Icon: Store, component: <WarkopManagement call={call} /> },
    { key: "claims", label: "Klaim Kepemilikan", Icon: ClipboardList, component: <ClaimsManagement call={call} /> },
    { key: "users", label: "Pengguna", Icon: Users, component: <UsersManagement call={call} currentUser={user} /> },
    { key: "audit", label: "Log Audit", Icon: History, component: <AuditLogs call={call} /> },
    { key: "settings", label: "Pengaturan", Icon: Settings, component: <AdminSettings call={call} /> },
  ];

  const filteredTabs = tabs.filter(t => user.role === "super_admin" || t.key !== "users" && t.key !== "settings" && t.key !== "audit");

  return (
    <div className="admin-layout">
      <AdminNav active={activeTab} onChange={setActiveTab} />
      <main className="admin-main" role="main">
        <header className="admin-topbar">
          <div className="topbar-left">
            <h1>{filteredTabs.find(t => t.key === activeTab)?.label || "Admin"}</h1>
            <span className="role-badge">{ROLE_LABEL[user.role]}</span>
          </div>
          <div className="topbar-right">
            <span className="user-info">{user.name} ({user.email})</span>
            <Link href="/" target="_blank" className="btn ghost"><Eye width={16} height={16} /> Lihat Situs</Link>
          </div>
        </header>
        <div className="admin-content">
          {filteredTabs.find(t => t.key === activeTab)?.component}
        </div>
      </main>
    </div>
  );
}