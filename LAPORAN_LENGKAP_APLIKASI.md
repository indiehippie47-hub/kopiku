# Laporan Lengkap Aplikasi KopiKu

**Jenis dokumen:** Laporan teknis aplikasi (arsitektur, fitur, API, keamanan, pengujian, akses jaringan)
**Tanggal penyusunan:** 18 Desember 2026
**Sumber data:** kode sumber di repositori, OpenAPI runtime (`/openapi.json`), database PostgreSQL yang sedang berjalan, hasil `pytest`, dan hasil `next build`
**Status aplikasi:** berjalan di lingkungan development (backend `:8000`, frontend `:3000`, PostgreSQL `:5432`) dan **dapat diakses dari perangkat lain melalui LAN/Tailscale**

---

## Daftar Isi

1. [Ringkasan Eksekutif](#1-ringkasan-eksekutif)
2. [Latar Belakang dan Tujuan](#2-latar-belakang-dan-tujuan)
3. [Arsitektur dan Tech Stack](#3-arsitektur-dan-tech-stack)
4. [Struktur Repositori](#4-struktur-repositori)
5. [Model Data](#5-model-data)
6. [Peran dan Hak Akses](#6-peran-dan-hak-akses)
7. [Fitur per Modul](#7-fitur-per-modul)
8. [Alur Bisnis Penting](#8-alur-bisnis-penting)
9. [Permukaan API](#9-permukaan-api)
10. [Keamanan](#10-keamanan)
11. [Konfigurasi dan Cara Menjalankan](#11-konfigurasi-dan-cara-menjalankan)
12. [Pengujian dan Build](#12-pengujian-dan-build)
13. [Data Saat Ini](#13-data-saat-ini)
14. [Keterbatasan dan Temuan](#14-keterbatasan-dan-temuan)
15. [Rekomendasi Lanjutan](#15-rekomendasi-lanjutan)
16. [Lampiran A — Daftar Lengkap Endpoint (87)](#16-lampiran-a--daftar-lengkap-endpoint-87)
17. [Lampiran B — Berkas Utama dan Tanggung Jawab](#17-lampiran-b--berkas-utama-dan-tanggung-jawab)
18. [Riwayat Perubahan](#18-riwayat-perubahan)
19. [Penutup](#19-penutup)

---

## 1. Ringkasan Eksekutif

**KopiKu** adalah aplikasi web fullstack untuk mencari warkop dan kafe terdekat di **Banda Aceh dan Aceh Besar**, dengan filter yang lebih spesifik daripada aplikasi peta umum: fasilitas (Wi-Fi, colokan, AC, parkir, mushola, outdoor), rentang harga, rating, jarak, dan status buka.

Aplikasi terdiri dari beberapa bagian terpisah:

| Bagian | Teknologi | Alamat |
|---|---|---|
| Frontend | Next.js 16.4.3 (App Router), React 19, Leaflet | `http://localhost:3000` |
| Backend | FastAPI 1.0.0, SQLAlchemy 2, Pydantic 2 | `http://localhost:8000` |
| Database | PostgreSQL 18.1 portable | `localhost:5432` |
| Berkas unggahan | Folder lokal `backend/uploads` | `/uploads/...` |

Angka kunci saat laporan ini diperbarui:

- **87 endpoint API** dalam **10 grup** (77 path unik).
- **9 halaman** frontend yang dapat diakses pengguna (beranda, peta, detail, favorit, reservasi, masuk, profil, kelola, admin) + route `/_not-found`.
- **17 tabel** database.
- **35 tes backend**, **seluruhnya lulus** (`35 passed`).
- **Build produksi frontend berhasil** (10 route, termasuk `/_not-found`).
- Data aktif: 71 warkop, 21 pengguna, 43 ulasan, 60 log impor OSM, 6 reservasi, 3 klaim kepemilikan.
- **Akses jaringan sudah diverifikasi** untuk `localhost`, IP LAN (`192.168.200.131`), Tailscale (`100.116.202.35`), mDNS (`.local`), dan MagicDNS (`*.ts.net`).

Fitur utama yang sudah berjalan: pencarian & filter, peta interaktif, detail tempat, ulasan & rating otomatis, favorit, reservasi meja berbasis slot, dashboard merchant (`/kelola`), dashboard admin (`/admin`), penemuan & impor kafe dari OpenStreetMap, klaim kepemilikan warkop, serta audit log dan notifikasi.

**Perubahan terbaru (17–18 Desember 2026):** perbaikan akses jaringan (CORS backend + `allowedDevOrigins` Next.js), perbaikan pencarian OSM saat peta belum berukuran, pembaruan dokumentasi, dan verifikasi ulang tes serta build. Rincian ada di [§18](#18-riwayat-perubahan).

---

## 2. Latar Belakang dan Tujuan

Berdasarkan SRS (`docs/SRS_KopiKu_Nearby.md`), aplikasi ini dibuat karena:

1. **Warkop adalah bagian penting budaya Aceh**, tetapi belum ada platform yang memetakan warkop secara lengkap dengan fasilitas spesifik.
2. **Aplikasi peta umum tidak punya filter kontekstual** seperti "warkop dengan colokan dan Wi-Fi di bawah Rp20.000".
3. **Memberi ruang digital bagi UMKM lokal** yang belum terjangkau pemasaran digital.
4. **Menjadi proyek fullstack** yang mendemonstrasikan integrasi frontend–backend–database.

Ruang lingkup awal mencakup pencarian, peta, filter, detail tempat, rating/ulasan, akun, serta dashboard merchant dan admin. Sejumlah fitur yang semula "di luar scope" (reservasi meja) akhirnya ikut diimplementasikan.

---

## 3. Arsitektur dan Tech Stack

### 3.1 Diagram sederhana

```
┌─────────────────────────────┐        REST/JSON + JWT        ┌──────────────────────────┐
│  Next.js (App Router)       │  ───────────────────────────▶  │  FastAPI                 │
│  React 19 + Leaflet         │  ◀───────────────────────────  │  SQLAlchemy 2 + Pydantic │
│  CSS custom (globals.css)   │                                │  JWT + bcrypt            │
└──────────────┬──────────────┘                                └────────────┬─────────────┘
               │                                                            │
               │ tile & marker (client-side)                                 │ ORM
               ▼                                                            ▼
      OpenStreetMap tiles                                        ┌──────────────────────────┐
      + Overpass API (discovery)                                 │  PostgreSQL 18.1         │
                                                                 │  + folder uploads/       │
                                                                 └──────────────────────────┘
```

Tidak ada proxy API di Next.js: browser memanggil backend langsung. Karena itu alamat backend yang dipakai browser ditentukan oleh `frontend/app/lib/api.js` (lihat [§11.6](#116-akses-dari-perangkat-lain-lantailscale)).

### 3.2 Stack detail

| Layer | Teknologi | Catatan |
|---|---|---|
| Frontend | Next.js 16.4.3, React 19.3.1 | App Router, komponen client (`"use client"`) |
| Peta | Leaflet 1.9.4 + OpenStreetMap | Dimuat dinamis (`import("leaflet")`) agar aman di SSR |
| Styling | CSS custom (`app/globals.css`, ±35 KB) | Design system berbasis CSS variable, tanpa framework UI |
| Backend | FastAPI ≥0.115, Uvicorn | Dokumentasi otomatis di `/docs` |
| ORM/validasi | SQLAlchemy ≥2.0, Pydantic ≥2.7 | Model deklaratif + skema request/response |
| Autentikasi | PyJWT + bcrypt | Access token, refresh token, reset token |
| Database | PostgreSQL 18.1 (portable di `.postgres/`) | SQLite `kopiku.db` hanya backup referensi |
| Upload | Penyimpanan lokal `backend/uploads` | Validasi magic bytes, UUID, maks. 5 MB |
| Integrasi eksternal | Overpass API (OSM) | Cache per area, rate limit, mirror cadangan |

### 3.3 Pola arsitektur

- **Decoupled**: frontend hanya mengonsumsi REST API; tidak ada akses langsung ke database.
- **Stateless auth**: JWT dikirim via header `Authorization: Bearer`.
- **Client-side session**: token disimpan di `localStorage` (`kopiku.session`) dan di-refresh otomatis sekali saat mendapat 401.
- **Idempotent startup**: `Base.metadata.create_all`, migrasi kolom ringan (`ensure_columns`), lalu seed data bila `AUTO_SEED=true`.
- **Validasi berlapis**: Pydantic di boundary API, pengecekan peran di dependency, pengecekan kepemilikan di router.
- **Konfigurasi jaringan terpusat**: CORS backend memakai daftar origin eksplisit + regex jaringan privat; Next.js dev memakai `allowedDevOrigins` dengan wildcard IP privat. Detail di [§11.6](#116-akses-dari-perangkat-lain-lantailscale).

---

## 4. Struktur Repositori

```
kopiku/
├── backend/
│   ├── app/
│   │   ├── main.py              # Inisialisasi FastAPI, CORS, static uploads, lifespan
│   │   ├── config.py            # Semua environment variable (termasuk CORS_ORIGIN_REGEX)
│   │   ├── database.py          # Engine + SessionLocal + get_db
│   │   ├── models.py            # 17 tabel SQLAlchemy + enum
│   │   ├── schemas.py           # Skema Pydantic request/response
│   │   ├── security.py          # Hash password, pembuatan/validasi JWT
│   │   ├── deps.py              # Dependency auth & role
│   │   ├── services.py          # Pencarian, haversine, status buka, rating
│   │   ├── osm.py               # Klien Overpass (bbox, cache, rate limit, parser)
│   │   ├── discovery.py         # Deteksi duplikat & pembuatan warkop dari OSM
│   │   ├── reservations.py      # Logika slot & kapasitas reservasi
│   │   ├── uploads.py           # Simpan/hapus gambar dengan validasi
│   │   ├── seed.py              # Data awal + akun admin + demo review
│   │   ├── migrate.py           # ALTER TABLE ringan
│   │   ├── migrate_to_postgres.py
│   │   └── routers/
│   │       ├── auth.py          # Register, login, refresh, reset password
│   │       ├── warkop.py        # Daftar, detail, pencarian, nearby, fasilitas
│   │       ├── reviews.py       # Ulasan, balasan, laporan, foto
│   │       ├── users.py         # Profil, favorit
│   │       ├── merchant.py      # Dashboard pemilik warkop + klaim
│   │       ├── reservations.py  # Menu gambar + reservasi
│   │       ├── admin.py         # Verifikasi, moderasi, fasilitas, nonaktifkan
│   │       ├── discovery.py     # Endpoint OSM & log impor
│   │       └── admin_management.py # Dashboard admin lengkap (21 endpoint)
│   ├── tests/                   # 35 tes (API, booking, discovery)
│   ├── db.ps1 / run.ps1         # Kontrol PostgreSQL & jalankan API
│   ├── .env / .env.example
│   └── uploads/
├── frontend/
│   ├── app/
│   │   ├── layout.js, page.js   # Shell + beranda
│   │   ├── kopi/[id]/page.js    # Detail tempat
│   │   ├── peta/page.js         # Peta + mode OpenStreetMap
│   │   ├── favorit/page.js
│   │   ├── reservasi/page.js
│   │   ├── masuk/page.js        # Login/daftar
│   │   ├── profil/page.js
│   │   ├── kelola/page.js       # Dashboard merchant
│   │   ├── admin/page.js        # Dashboard admin
│   │   ├── components/          # Nav, MapView, ShopRow, Stars, dll.
│   │   ├── lib/                 # api, auth, geo, haversine, res
│   │   └── globals.css
│   ├── next.config.mjs          # allowedDevOrigins (LAN/Tailscale/mDNS)
│   ├── .env.local / .env.local.example
│   └── package.json
├── docs/SRS_KopiKu_Nearby.md
├── .postgres/                   # PostgreSQL portable
├── docker-compose.yml           # Alternatif PostgreSQL via Docker
├── README.md
├── LAPORAN_LENGKAP_APLIKASI.md  # Dokumen ini
└── LAPORAN_PERUBAHAN.md         # Catatan perubahan 16 Des 2026 (admin/merchant)
```

---

## 5. Model Data

Database memiliki **17 tabel**:

| Tabel | Fungsi | Kolom penting |
|---|---|---|
| `users` | Akun semua peran | `email` unik, `password_hash`, `role`, `is_active` |
| `facilities` | Master fasilitas | `slug` unik, `nama` |
| `warkop` | Data tempat | `owner_id`, koordinat, jam buka, `harga_min/max`, `sumber`, `osm_type/osm_id`, `status_verifikasi`, rating agregat, `terima_reservasi`, `jumlah_meja` |
| `warkop_photos` | Galeri foto tempat | `warkop_id`, `url` |
| `reviews` | Ulasan & balasan | `rating` 1–5, `komentar`, `balasan`, `is_hidden` |
| `review_photos` | Foto dalam ulasan | `review_id`, `url_foto` |
| `review_reports` | Laporan ulasan | `alasan`, `status` |
| `favorites` | Favorit pengguna | PK gabungan `user_id + warkop_id` |
| `menu_images` | Gambar/scan menu | `url`, `caption` |
| `reservations` | Reservasi meja | `tanggal`, `jam`, `jumlah_orang`, `status` |
| `osm_import_log` | Riwayat impor OSM | `status`, `error_message`, `retry_count` |
| `ownership_claims` | Klaim kepemilikan | data pemohon, `status`, `reviewed_by`, alasan penolakan |
| `ownership_history` | Riwayat pemilik | pemilik lama/baru, `changed_by`, `approved_by`, alasan |
| `menu_items` | Item menu terstruktur | `nama`, `harga`, `harga_promo`, `kategori`, `is_active`, `urutan` |
| `menu_price_history` | Riwayat perubahan harga item | harga lama/baru, `changed_by`, `change_source` |
| `admin_audit_logs` | Jejak aksi admin | `action`, `entity_type/id`, nilai lama/baru, IP, user agent |
| `notifications` | Notifikasi pengguna | `title`, `message`, `type`, referensi, `is_read` |

### 5.1 Enum

| Enum | Nilai |
|---|---|
| `Role` | `user`, `merchant`, `admin`, `super_admin` |
| `VerifStatus` | `pending`, `approved`, `rejected` |
| `ResStatus` | `pending`, `confirmed`, `rejected`, `cancelled` |
| `ReportStatus` | `open`, `resolved`, `dismissed` |
| `OsmImportStatus` | `pending`, `imported`, `updated`, `duplicate`, `skipped`, `failed` |
| `OwnershipClaimStatus` | `pending`, `under_review`, `approved`, `rejected`, `cancelled`, `disputed` |

Catatan: "arsip" warkop diimplementasikan dengan mengubah `status_verifikasi` menjadi `rejected`, bukan tabel terpisah.

---

## 6. Peran dan Hak Akses

Sistem memakai empat peran. Pembatasan dilakukan lewat dependency `require_roles` di backend dan pengecekan kepemilikan (`owner_id`) untuk operasi merchant.

| Kemampuan | Publik | User | Merchant | Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|
| Cari/lihat warkop & ulasan | ✅ | ✅ | ✅ | ✅ | ✅ |
| Registrasi & login | ✅ | ✅ | ✅ | ✅ | ✅ |
| Favorit, ulasan, reservasi | — | ✅ | ✅ | ✅ | ✅ |
| Kelola profil sendiri | — | ✅ | ✅ | ✅ | ✅ |
| Daftarkan tempat baru | — | — | ✅ | ✅ | ✅ |
| Kelola tempat miliknya (harga, menu, foto, reservasi) | — | — | ✅ | ✅* | ✅* |
| Ajukan klaim kepemilikan | — | — | ✅ | ✅ | ✅ |
| Verifikasi/arsip warkop, moderasi ulasan, CRUD fasilitas | — | — | — | ✅ | ✅ |
| Lihat menu (read-only) | — | — | — | ✅ | ✅ |
| Daftar & filter pengguna | — | — | — | ✅ | ✅ |
| Ubah peran pengguna | — | — | — | — | ✅ |
| Aktif/nonaktifkan akun | — | — | — | — | ✅ |
| Assign/lepas kepemilikan warkop | — | — | — | — | ✅ |
| Review klaim kepemilikan | — | — | — | — | ✅ |
| Transfer/sengketa kepemilikan | — | — | — | — | ✅ |
| Audit log | — | — | — | — | ✅ |

\* Admin/Super Admin bisa mengelola warkop lewat endpoint merchant hanya bila ia pemilik warkop tersebut; `Role.admin` juga diizinkan oleh helper `_own` untuk warkop yang dimiliki.

---

## 7. Fitur per Modul

### 7.1 Pencarian dan Filter (Beranda)

`GET /api/warkop` mendukung kombinasi:

| Parameter | Keterangan |
|---|---|
| `q` | Cari nama, kawasan, alamat |
| `kota` | `Banda Aceh` / `Aceh Besar` |
| `facilities` | Daftar slug dipisah koma; harus cocok **semua** |
| `price_min`, `price_max` | Rentang harga; `price_max` mencocokkan harga termurah |
| `min_rating` | Rating minimum 0–5 |
| `max_distance` | Radius km (butuh `lat`/`lng`) |
| `open_now` | Hanya yang sedang buka |
| `lat`, `lng` | Titik acuan jarak |
| `sort_by` | `distance`, `rating`, `price`, `popular` |
| `limit`, `offset` | Pagination (1–100) |

Hanya warkop `status_verifikasi=approved` yang tampil publik. UI beranda menyediakan pencarian, chip fasilitas, filter "buka sekarang", "rating 4+", "hemat < Rp15.000", "dekat < 5 km", serta toggle tampilan daftar/peta.

### 7.2 Peta dan Penemuan OpenStreetMap

- `/peta` memiliki dua mode: data KopiKu dan OpenStreetMap.
- Mode OSM memanggil `GET /api/discovery/nearby` dengan bbox peta.
- Hasil diberi penanda: sudah terdaftar / belum.
- Pengguna login dapat mengimpor (`POST /api/discovery/import`); admin juga bisa `auto-import`, `sync`, `retry-failed`, dan melihat log.
- Overpass diakses dengan cache per area (15 menit), jeda minimum 1 detik, batas luas bbox 400 km², dan mirror cadangan.
- **Perbaikan 18 Des 2026:** frontend tidak lagi memanggil discovery saat peta melaporkan bbox tanpa luas (mis. tab "Daftar" di layar kecil atau peta yang belum selesai ditata). Sebelumnya permintaan seperti itu ditolak backend dengan `422` dan memunculkan banner *"Penemuan OSM gagal: Koordinat lintang tidak valid"*.

### 7.3 Detail Tempat

Halaman `/kopi/[id]` menampilkan:

- informasi tempat, status buka real-time, alamat, koordinat, kontak/website;
- galeri foto dan gambar menu;
- item menu terstruktur (bila ada) beserta harga/promo;
- rating agregat dan daftar ulasan;
- tombol favorit dan bagikan;
- form reservasi bila merchant mengaktifkannya;
- penghitung `views` bertambah setiap detail dibuka.

### 7.4 Ulasan, Rating, dan Moderasi

- Satu pengguna hanya punya satu ulasan per warkop (operasi *upsert*).
- Rating rata-rata (`rating_avg`, `rating_count`) dihitung ulang otomatis.
- Merchant dapat membalas ulasan; pengguna dapat melaporkan ulasan.
- Admin dapat menyembunyikan ulasan (`is_hidden`) dan menyelesaikan laporan.
- Foto ulasan didukung lewat URL (belum ada unggah file khusus ulasan).

### 7.5 Favorit

- Disimpan di tabel `favorites` (PK gabungan).
- Endpoint memakai pola `/api/users/me/favorites` agar pengguna tidak bisa membaca favorit orang lain.
- Frontend menyimpan cache ID favorit di context auth untuk umpan balik instan.

### 7.6 Reservasi Meja

Aturan yang diterapkan (`backend/app/reservations.py`):

| Aturan | Nilai |
|---|---|
| Langkah slot | 30 menit |
| Durasi menahan meja | 120 menit |
| Slot terakhir | 60 menit sebelum tutup |
| Pemesanan tercepat | 30 menit ke depan |
| Horizon | 30 hari |
| Maksimum reservasi aktif per pengguna | 5 |
| Kapasitas | `jumlah_meja` warkop |
| Status aktif menahan meja | `pending`, `confirmed` |

Merchant dapat menerima/menolak reservasi; pengguna dapat membatalkan. Reservasi hanya tersedia bila `terima_reservasi=true` dan `jumlah_meja > 0`.

### 7.7 Autentikasi dan Akun

| Fitur | Detail |
|---|---|
| Registrasi | Peran dibatasi `user` atau `merchant` (tidak bisa mendaftar sebagai admin) |
| Login | Email + password, respons berisi access & refresh token |
| Access token | JWT, default 30 menit |
| Refresh token | JWT, default 14 hari, dipakai otomatis sekali saat 401 |
| Lupa password | Membuat token reset (30 menit); di development token ditulis ke log server |
| Reset password | Validasi token reset, lalu simpan hash baru |
| Profil | `GET/PUT /api/users/me` |

### 7.8 Dashboard Merchant (`/kelola`)

Tersedia untuk `merchant`, `admin`, dan `super_admin`:

- **Daftarkan tempat** (langsung menjadi milik merchant, status `pending`).
- **Harga tempat**: isi `harga_min`/`harga_max`; perubahan harga **tidak** menurunkan status verifikasi.
- **Item menu**: tambah/ubah/hapus, termasuk harga promo dan riwayat harga.
- **Gambar menu & sampul**: unggah/hapus gambar (JPG/PNG/WebP, maks. 5 MB).
- **Pengaturan reservasi**: aktif/nonaktif dan jumlah meja.
- **Reservasi masuk**: terima/tolak.
- **Klaim tempat terdaftar**: pilih warkop dari daftar, isi data klaim, status tetap `pending` sampai Super Admin menyetujui.
- **Statistik tempat**: jumlah views dan ringkasan lain.

### 7.9 Dashboard Admin (`/admin`)

| Tab | Fungsi |
|---|---|
| Ringkasan | Statistik platform + klaim terbaru + impor OSM terbaru |
| Kelola Warkop | Filter status/sumber/kepemilikan, verifikasi, arsip, pulihkan |
| Klaim Kepemilikan | Review klaim: setujui, tolak, minta info tambahan |
| Pengguna | Cari/filter akun, ubah peran, aktif/nonaktifkan, assign/lepas warkop lewat dropdown |
| Log Audit | Jejak aksi administratif |
| Pengaturan | Form pengaturan (endpoint backend-nya belum tersedia — lihat [§14](#14-keterbatasan-dan-temuan)) |

### 7.10 Notifikasi dan Audit

- Notifikasi dibuat otomatis untuk perubahan peran, kepemilikan, klaim, dan transfer.
- Tersedia `GET /api/admin/notifications` dan `POST /api/admin/notifications/mark-read` (berlaku untuk pengguna yang login).
- Semua aksi administratif penting dicatat di `admin_audit_logs` (aksi, entitas, nilai lama/baru, deskripsi, IP, user agent).

---

## 8. Alur Bisnis Penting

### 8.1 Verifikasi Tempat

```
Merchant daftarkan tempat ──▶ status pending ──▶ (tidak tampil publik)
                                   │
                     Admin verifikasi (approved) ──▶ tampil publik
                                   │
                          Admin tolak/arsip (rejected)
```

- Merchant yang mengubah data tempat (selain harga dan pengaturan reservasi) akan mengembalikan status ke `pending` untuk verifikasi ulang.
- Perubahan **harga** dan **pengaturan reservasi** tidak memicu verifikasi ulang, agar tempat tidak hilang dari publik.

### 8.2 Kepemilikan Warkop

Ada tiga jalur:

1. **Daftar tempat baru** → `owner_id` langsung merchant, status `pending`.
2. **Klaim tempat yang sudah ada** → `ownership_claims` berstatus `pending`; kepemilikan **belum** berpindah sampai Super Admin menyetujui. Setelah disetujui, `owner_id` diubah, riwayat dicatat, dan notifikasi dikirim.
3. **Assign langsung oleh Super Admin** lewat dropdown Pengguna → kepemilikan langsung berpindah, riwayat + notifikasi dibuat. Kepemilikan juga bisa dilepas.

Tempat hasil impor OSM yang dipegang akun admin tetap bisa diklaim merchant (muncul di `available-warkop`) dan baru berpindah setelah persetujuan.

### 8.3 Menu dan Harga

- Harga rentang tempat (`harga_min`/`harga_max`) **hanya** dapat diubah pemilik lewat `/api/merchant/warkop/{id}`.
- Endpoint admin menolak perubahan harga (`422`).
- Endpoint tulis menu untuk admin sudah dihapus (`405`); admin hanya bisa membaca.
- Setiap perubahan harga item menu dicatat di `menu_price_history` (harga lama, harga baru, promo, pelaku, sumber).

### 8.4 Impor OSM

```
Peta mode OSM ──▶ GET /api/discovery/nearby (bbox)
                         │
             cek duplikat (osm id, atau nama + ≤60 m)
                         │
        ┌────────────────┴────────────────┐
   sudah ada                        belum ada
   (tidak diimpor)          user import → pending
                            admin import → approved
```

Tersedia pula auto-import seluruh kandidat, sinkronisasi data OSM untuk tempat yang sudah diimpor, retry impor gagal, statistik, dan penghapusan log.

### 8.5 Reservasi

```
Pengguna pilih tanggal ──▶ GET slots ──▶ pilih slot ──▶ POST reservations (pending)
                                                              │
                                              Merchant terima (confirmed) / tolak
                                                              │
                                                 Pengguna bisa batalkan (cancelled)
```

---

## 9. Permukaan API

**Total: 87 endpoint pada 77 path unik.**

| Grup | Jumlah | Cakupan |
|---|---:|---|
| Auth | 6 | register, login, token Swagger, refresh, forgot/reset password |
| Warkop (publik) | 6 | daftar+filter, detail, nearby, search, foto, fasilitas |
| Ulasan | 5 | daftar, upsert ulasan, balas, lapor, foto |
| Pengguna | 6 | profil, favorit (list/add/remove/ids) |
| Merchant | 17 | tempat, harga, menu item + riwayat, gambar menu, sampul, reservasi, statistik, klaim |
| Menu & Reservasi | 7 | gambar menu publik, slot, buat/batalkan/daftar reservasi, keputusan merchant |
| Admin | 9 | verifikasi, arsip/pulihkan, laporan ulasan, fasilitas, nonaktifkan akun |
| Admin Management | 21 | dashboard, pengguna, peran/status, assign/lepas warkop, assign/transfer, klaim, audit, notifikasi |
| Penemuan OSM | 8 | nearby, import, auto-import, sync, log, statistik, retry, hapus log |
| Sistem | 2 | root, health |

Angka ini diambil langsung dari OpenAPI runtime (`GET /openapi.json`) pada 18 Desember 2026. Daftar lengkap ada di **Lampiran A**.

---

## 10. Keamanan

### 10.1 Yang sudah diterapkan

| Aspek | Implementasi |
|---|---|
| Password | bcrypt + pre-hash SHA-256 (menghindari pemotongan 72 byte bcrypt) |
| Login | Dummy hash untuk menyamakan waktu respons (mengurangi enumerasi email) |
| Token | JWT bertipe (`access`/`refresh`/`reset`), validasi tipe saat decode |
| Otorisasi | Dependency peran (`require_admin`, `require_super_admin`, `require_merchant`) + cek kepemilikan |
| IDOR | Merchant mengakses warkop orang lain → `404` (tidak membocorkan keberadaan) |
| Upload | Deteksi tipe dari magic bytes, tolak SVG, nama UUID, batas 5 MB, baca bertahap |
| CORS | Origin eksplisit + regex jaringan privat (LAN/Tailscale/mDNS); domain publik tetap ditolak |
| Audit | Aksi admin tercatat lengkap dengan IP dan user agent |
| Reset password | Token berumur pendek (30 menit) dan hanya untuk akun aktif |
| Dev origin | Next.js `allowedDevOrigins` membatasi host yang boleh memuat aset dev; wildcard hanya untuk alamat privat |

Catatan CORS (perubahan 17 Des 2026):

- `allow_origins` tetap memakai daftar eksplisit dari `CORS_ORIGINS`.
- `allow_origin_regex` menambahkan alamat privat tanpa perlu mendaftarkan tiap IP: `10.*`, `192.168.*`, `172.16–31.*`, `100.*` (Tailscale), `169.254.*`, `*.local`, dan `*.ts.net`, pada port berapa pun.
- Saat `allow_credentials=True`, Starlette mengembalikan origin spesifik (bukan `*`), sehingga token Bearer dan preflight tetap bekerja.
- Regex ini **aktif secara default untuk kenyamanan development**. Untuk produksi, batasi `CORS_ORIGINS` ke domain nyata dan set `CORS_ORIGIN_REGEX=` (kosong) untuk menonaktifkannya.

### 10.2 Catatan risiko (lingkungan development)

1. **Token disimpan di `localStorage`** — rentan XSS; untuk produksi sebaiknya refresh token di cookie `httpOnly`.
2. **Token reset password ditulis ke log server** saat development.
3. **`SECRET_KEY` dan password admin default** masih nilai dev; wajib diganti sebelum deploy.
4. **Registrasi merchant terbuka** untuk umum (klaim tetap harus disetujui).
5. **Belum ada rate limiting** pada login/registrasi/forgot-password.
6. **Lock kapasitas reservasi** hanya `threading.Lock` per proses; untuk multi-worker perlu row lock/transaksi serializable.
7. **Next.js 16.4.3** ditandai memiliki advisory keamanan oleh CLI.
8. **Regex CORS jaringan privat** sengaja longgar untuk development; jangan dipakai apa adanya di produksi.
9. **Backend mendengarkan `0.0.0.0`** agar bisa diakses perangkat lain; pastikan firewall/Tailscale ACL sesuai kebutuhan.

---

## 11. Konfigurasi dan Cara Menjalankan

### 11.1 Prasyarat

- Windows + PowerShell (proyek menyertakan PostgreSQL portable).
- Python 3.x dengan virtualenv di `backend/.venv`.
- Node.js + npm.
- Untuk akses antar perangkat: Tailscale aktif di kedua perangkat **atau** berada di LAN yang sama, dan firewall mengizinkan port 3000/8000.

### 11.2 Langkah menjalankan

```powershell
# 1) Database
cd backend
.\db.ps1 start
.\db.ps1 status

# 2) Backend (terminal terpisah)
cd backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# atau: .\run.ps1

# 3) Frontend (terminal terpisah)
cd frontend
npm install
npm run dev
```

Alamat:

| Layanan | Lokal | Jaringan/Tailscale |
|---|---|---|
| Frontend | http://localhost:3000 | http://100.116.202.35:3000 |
| Backend | http://127.0.0.1:8000 | http://100.116.202.35:8000 |
| Swagger | http://127.0.0.1:8000/docs | http://100.116.202.35:8000/docs |
| Health | http://127.0.0.1:8000/api/health | http://100.116.202.35:8000/api/health |

Frontend juga dapat dibuka lewat IP LAN mesin ini, mis. `http://192.168.200.131:3000`, tanpa mengubah konfigurasi.

### 11.3 Environment backend (`backend/.env`)

| Variabel | Default/aktif | Keterangan |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://kopiku:kopiku@localhost:5432/kopiku` | Koneksi utama |
| `SECRET_KEY` | nilai dev | **Ganti sebelum deploy** |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | 30 / 14 | Umur token |
| `CORS_ORIGINS` | `localhost:3000`, `127.0.0.1:3000`, `100.116.202.35:3000` | Origin frontend eksplisit |
| `CORS_ORIGIN_REGEX` | regex bawaan jaringan privat | Origin LAN/Tailscale/mDNS otomatis; kosongkan untuk menonaktifkan |
| `UPLOAD_DIR` / `MAX_UPLOAD_MB` | `backend/uploads` / 5 | Penyimpanan gambar |
| `AUTO_SEED` | `true` | Seed idempotent saat startup |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@kopiku.local` / `ChangeMe-Admin-123` | Akun admin awal |
| `OVERPASS_URL` | endpoint publik | Sumber data OSM |
| `OVERPASS_FALLBACK_URLS` | mirror mail.ru | Dicoba saat server utama gagal |
| `OVERPASS_CACHE_TTL_SECONDS` | 900 | Cache per area |
| `OVERPASS_MIN_INTERVAL_SECONDS` | 1.0 | Jeda antar permintaan |
| `DISCOVERY_MAX_BBOX_KM2` / `DISCOVERY_MAX_RESULTS` | 400 / 300 | Batas pencarian |
| `DISCOVERY_DEDUP_RADIUS_M` | 60 | Radius deteksi duplikat |

Nilai bawaan `CORS_ORIGIN_REGEX` (dapat dioverride lewat env):

```regex
^https?://(?:localhost|127\.0\.0\.1|\[::1\]|
10(?:\.\d{1,3}){3}|
192\.168(?:\.\d{1,3}){2}|
172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|
100(?:\.\d{1,3}){3}|
169\.254(?:\.\d{1,3}){2}|
[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:local|ts\.net))(?::\d+)?$
```

### 11.4 Environment frontend (`frontend/.env.local`)

| Variabel | Nilai aktif | Keterangan |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | kosong | Jika kosong, alamat backend dideteksi dari hostname halaman |
| `NEXT_PUBLIC_API_PORT` | 8000 | Port backend untuk auto-detect |
| `NEXT_PUBLIC_API_TIMEOUT_MS` | 15000 | Timeout request |

### 11.5 Script dan konfigurasi lain

- `backend/run.ps1` — menjalankan Uvicorn di `0.0.0.0` (opsi `-Port`, `-NoReload`).
- `backend/db.ps1` — `start`/`stop`/`status`/`restart` PostgreSQL portable.
- `docker-compose.yml` — alternatif PostgreSQL 18 (tidak dipakai sehari-hari).
- `frontend/next.config.mjs` — `allowedDevOrigins` untuk akses LAN/Tailscale/mDNS. Entri berupa hostname tanpa skema/port; `*` mencocokkan satu label, `**` satu atau lebih label.

### 11.6 Akses dari Perangkat Lain (LAN/Tailscale)

Tiga hal harus benar bersamaan:

1. **Backend mendengarkan semua interface** — jalankan lewat `.\run.ps1` (default `--host 0.0.0.0`). Uvicorn default `127.0.0.1` tidak bisa diakses perangkat lain.
2. **Frontend dapat dijangkau** — `next dev` mencetak alamat **Network** (mis. `http://100.116.202.35:3000`). Pastikan firewall mengizinkan port 3000 dan 8000.
3. **Origin diizinkan** — CORS backend mengizinkan IP privat lewat `CORS_ORIGIN_REGEX`, dan Next.js dev mengizinkan aset `/_next/*` serta HMR lewat `allowedDevOrigins`.

`frontend/app/lib/api.js` menentukan alamat backend sebagai berikut:

| Kondisi halaman | Alamat backend yang dipakai |
|---|---|
| `NEXT_PUBLIC_API_URL` kosong, halaman `localhost` | `http://localhost:8000` |
| `NEXT_PUBLIC_API_URL` kosong, halaman IP host lain | `http://<host-halaman>:8000` |
| `NEXT_PUBLIC_API_URL` diisi alamat jaringan, halaman `localhost` | tetap `http://localhost:8000` (agar dev lokal tidak bergantung jaringan) |
| `NEXT_PUBLIC_API_URL` berisi `localhost` tetapi halaman dibuka dari perangkat lain | otomatis diganti ke `<host-halaman>:<port>` |

Tabel origin yang diuji pada 18 Desember 2026:

| Origin | Backend (CORS) | Aset `/_next/*` |
|---|---|---|
| `http://localhost:3000` | ✅ | ✅ |
| `http://100.116.202.35:3000` | ✅ | ✅ |
| `http://192.168.200.131:3000` | ✅ | ✅ |
| `http://10.1.2.3:3000` | ✅ | ✅ |
| `http://172.20.5.9:3000` | ✅ | ✅ |
| `http://desktop-abc.local:3000` | ✅ | ✅ |
| `http://myhost.tailnet.ts.net:3000` | ✅ | ✅ |
| `https://evil.example.com` | ❌ ditolak | ❌ 403 |

Pemeriksaan cepat:

```powershell
# Backend dari mesin ini / perangkat lain
Invoke-WebRequest http://100.116.202.35:8000/api/health
Invoke-WebRequest "http://100.116.202.35:8000/api/warkop?limit=2"

# Frontend
Invoke-WebRequest http://100.116.202.35:3000/
```

Pemecahan masalah umum:

| Gejala | Penyebab | Solusi |
|---|---|---|
| Halaman terbuka tetapi berhenti di "Memuat..." | Origin perangkat tidak diizinkan backend | Pastikan `CORS_ORIGIN_REGEX` tidak dikosongkan; restart backend |
| Console: `403` pada `/_next/...` atau HMR gagal | Host tidak ada di `allowedDevOrigins` | Tambahkan pola host, restart `npm run dev` |
| "Tidak bisa menghubungi server" | Backend hanya bind `127.0.0.1`, atau firewall menutup port 8000 | Jalankan `.\run.ps1`, buka firewall |
| Halaman tidak terbuka sama sekali | Perangkat tidak satu jaringan/Tailscale, atau firewall port 3000 | Cek Tailscale/LAN dan firewall |
| Data mengarah ke `localhost` dari HP | `NEXT_PUBLIC_API_URL` berisi `localhost` | Kosongkan atau isi IP yang dapat dijangkau; restart frontend |

---

## 12. Pengujian dan Build

### 12.1 Tes backend

Tiga berkas, **35 tes**:

| Berkas | Fokus |
|---|---|
| `tests/test_api.py` | Pencarian, filter, detail, auth, favorit, ulasan, merchant, admin, seed |
| `tests/test_booking.py` | Slot, validasi, kapasitas, keputusan merchant, upload menu |
| `tests/test_discovery.py` | Bbox, cache/parsing Overpass, fallback mirror, impor OSM |

Hasil terakhir (18 Desember 2026):

```text
35 passed, 1 warning in 179.03s
```

Seluruh tes lulus. Kegagalan `test_overpass_falls_back_to_mirror` yang tercatat pada laporan sebelumnya tidak lagi terjadi pada eksekusi ini.

Cara menjalankan:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

Catatan: jalankan `pytest tests`, bukan `pytest` di root `backend/`. File `backend/test_superadmin.py` adalah skrip smoke-test manual yang memanggil server hidup; bila `pytest` dijalankan tanpa argumen, file itu ikut ter-collect dan gagal pada tahap import.

### 12.2 Build frontend

`next build` berhasil (setelah perintah diulang sekali karena CLI Next.js menghentikan build untuk menampilkan peringatan keamanan):

```text
Route (app)
┌ ○ /
├ ○ /_not-found
├ ○ /admin
├ ○ /favorit
├ ○ /kelola
├ ƒ /kopi/[id]
├ ○ /masuk
├ ○ /peta
├ ○ /profil
└ ○ /reservasi

○  (Static)   prerendered as static content
ƒ  (Dynamic)  server-rendered on demand
```

- 9 halaman pengguna berhasil dibangun.
- `/kopi/[id]` bersifat dinamis; sisanya statis.
- TypeScript check selesai tanpa error.

### 12.3 Verifikasi browser (akses jaringan)

Pengujian dilakukan dengan Chrome headless melalui protokol CDP terhadap build dev:

| URL | Hasil |
|---|---|
| `http://localhost:3000/` | 71 tempat tampil, tanpa error CORS |
| `http://100.116.202.35:3000/` | 71 tempat tampil, tanpa error CORS |
| `http://192.168.200.131:3000/` | 71 tempat tampil, tanpa error CORS |
| `http://192.168.200.131:3000/peta` | Peta Leaflet + hasil OSM tampil |
| `http://192.168.200.131:3000/admin` | Redirect ke `/masuk?next=/admin` (sesuai) |

Satu-satunya 404 yang tersisa adalah `favicon.ico` (lihat [§14](#14-keterbatasan-dan-temuan)).

---

## 13. Data Saat Ini

Diambil langsung dari database PostgreSQL pada 18 Desember 2026:

| Tabel/Entitas | Jumlah |
|---|---:|
| Pengguna | 21 |
| Fasilitas | 6 |
| Warkop | 71 |
| — tanpa pemilik | 9 |
| Foto warkop | 0 |
| Ulasan | 43 |
| Foto ulasan | 0 |
| Laporan ulasan | 0 |
| Favorit | 1 |
| Gambar menu | 1 |
| Item menu | 0 |
| Riwayat harga menu | 0 |
| Reservasi | 6 |
| Klaim kepemilikan | 3 |
| Riwayat kepemilikan | 5 |
| Audit log | 7 |
| Notifikasi | 13 |
| Log impor OSM | 60 |

Interpretasi:

- Sebagian besar warkop berasal dari impor OSM dan verifikasi awal.
- Fitur item menu terstruktur sudah tersedia tetapi belum dipakai pada data nyata (0 item).
- Reservasi, favorit, klaim, dan audit sudah pernah dipakai.
- Angka dapat berubah setiap kali tes atau penggunaan manual dijalankan.

---

## 14. Keterbatasan dan Temuan

| No | Temuan | Dampak | Status |
|---|---|---|---|
| 1 | `GET /api/admin/settings` belum ada (404) | Tab "Pengaturan" di `/admin` menampilkan error | Terbuka |
| 2 | Next.js 16.4.3 memiliki advisory keamanan | CLI menyarankan upgrade; build pertama berhenti | Terbuka |
| 3 | CORS hanya mengizinkan port 3000 | Frontend di port lain gagal memuat data | **Selesai 17 Des 2026** — regex jaringan privat, port bebas |
| 4 | `test_overpass_falls_back_to_mirror` gagal | Suite tes tidak 100% hijau | **Selesai 18 Des 2026** — 35/35 lulus |
| 5 | Token sesi di `localStorage` | Risiko XSS | Rekomendasi produksi |
| 6 | Reset password lewat log server | Tidak ada pengiriman email | Rekomendasi produksi |
| 7 | Belum ada rate limiting | Rentan brute force/spam | Terbuka |
| 8 | Sebagian besar warkop dimiliki akun admin | Merchant harus klaim/assign dulu | Sesuai alur baru |
| 9 | Item menu 0 di data nyata | Fitur harga menu belum teruji di produksi | Perlu pengisian data |
| 10 | `README.md` menyebut dashboard admin hanya lewat Swagger | Informasi usang | **Selesai 18 Des 2026** — README diperbarui |
| 11 | Data OSM bertanda belum terverifikasi | Koordinat/fasilitas bisa tidak akurat | Ditampilkan peringatan di UI |
| 12 | Lock reservasi hanya per proses | Race condition pada multi-worker | Catatan teknis |
| 13 | `pytest` tanpa argumen ikut men-collect `test_superadmin.py` | Gagal pada tahap import | Terbuka — jalankan `pytest tests` atau pindahkan skrip |
| 14 | Tidak ada `favicon.ico` | Console mencatat `404` (tidak mengganggu fungsi) | Terbuka (minor) |
| 15 | Discovery OSM dipanggil dengan bbox tanpa luas | Muncul error 422 + banner di beranda | **Selesai 18 Des 2026** — guard bbox di frontend |

---

## 15. Rekomendasi Lanjutan

### Jangka pendek

1. Implementasikan `GET/PUT /api/admin/settings` atau hapus tab Pengaturan dari `/admin`.
2. Pindahkan `backend/test_superadmin.py` ke folder `scripts/` (atau set `testpaths` di `pytest.ini`) agar `pytest` polos tidak gagal.
3. Tambahkan `app/icon.svg` atau `public/favicon.ico` untuk menghilangkan 404.
4. Isi data item menu/harga untuk tempat nyata agar filter harga akurat.
5. Tambahkan tes regresi untuk akses jaringan: preflight CORS dari origin LAN dan penolakan origin publik, serta guard bbox discovery.
6. Tambahkan tes untuk alur kepemilikan (klaim, approve, assign, lepas, transfer).

### Jangka menengah

7. Rate limiting pada login, registrasi, dan forgot-password.
8. Kirim token reset lewat email; hentikan pencatatan token di log produksi.
9. Pindahkan refresh token ke cookie `httpOnly` + CSRF protection.
10. Pagination/pencarian pada dropdown assign warkop (saat data >200).
11. Ganti `threading.Lock` reservasi dengan row lock PostgreSQL untuk multi-worker.
12. Batasi `CORS_ORIGIN_REGEX` (atau kosongkan) dan `allowedDevOrigins` saat menyiapkan lingkungan staging/produksi.

### Jangka panjang

13. Upgrade Next.js ke versi aman dan pasang CI (lint + test + build).
14. Tambahkan observability (structured logging, metrics) dan backup database terjadwal.
15. Siapkan konfigurasi deployment produksi (secret manager, HTTPS/reverse proxy, object storage untuk gambar, firewall).

---

## 16. Lampiran A — Daftar Lengkap Endpoint (87)

### Auth (6)

| Metode | Path | Ringkasan |
|---|---|---|
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/token` | Login form untuk Swagger |
| POST | `/api/auth/refresh` | Refresh token |
| POST | `/api/auth/forgot-password` | Minta reset |
| POST | `/api/auth/reset-password` | Reset password |

### Warkop Publik (6)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/warkop` | Daftar + semua filter |
| GET | `/api/warkop/{warkop_id}` | Detail |
| GET | `/api/warkop/nearby` | Terdekat |
| GET | `/api/warkop/search` | Cari kata kunci |
| GET | `/api/warkop/{warkop_id}/photos` | Foto |
| GET | `/api/facilities` | Daftar fasilitas |

### Ulasan (5)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/warkop/{warkop_id}/reviews` | Daftar ulasan |
| POST | `/api/warkop/{warkop_id}/reviews` | Upsert ulasan |
| POST | `/api/reviews/{review_id}/reply` | Balas ulasan |
| POST | `/api/reviews/{review_id}/report` | Lapor ulasan |
| POST | `/api/reviews/{review_id}/photos` | Tambah foto ulasan |

### Pengguna (6)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/users/me` | Profil |
| PUT | `/api/users/me` | Ubah profil |
| GET | `/api/users/me/favorites` | Daftar favorit |
| PUT | `/api/users/me/favorites/{warkop_id}` | Tambah favorit |
| DELETE | `/api/users/me/favorites/{warkop_id}` | Hapus favorit |
| GET | `/api/users/me/favorites/ids` | ID favorit |

### Merchant (17)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/merchant/warkop` | Tempat milik saya |
| POST | `/api/merchant/warkop` | Daftarkan tempat |
| PUT | `/api/merchant/warkop/{warkop_id}` | Ubah tempat/harga |
| GET | `/api/merchant/warkop/{warkop_id}/stats` | Statistik |
| PUT | `/api/merchant/warkop/{warkop_id}/reservasi` | Pengaturan reservasi |
| GET | `/api/merchant/warkop/{warkop_id}/menu` | Gambar menu |
| POST | `/api/merchant/warkop/{warkop_id}/menu` | Unggah gambar menu |
| DELETE | `/api/merchant/warkop/{warkop_id}/menu/{menu_id}` | Hapus gambar menu |
| POST | `/api/merchant/warkop/{warkop_id}/cover` | Unggah sampul |
| GET | `/api/merchant/warkop/{warkop_id}/menu-items` | Item menu |
| POST | `/api/merchant/warkop/{warkop_id}/menu-items` | Tambah item |
| PUT | `/api/merchant/warkop/{warkop_id}/menu-items/{menu_id}` | Ubah item |
| DELETE | `/api/merchant/warkop/{warkop_id}/menu-items/{menu_id}` | Hapus item |
| GET | `/api/merchant/warkop/{warkop_id}/menu-items/{menu_id}/price-history` | Riwayat harga |
| GET | `/api/merchant/available-warkop` | Tempat yang bisa diklaim |
| POST | `/api/merchant/ownership-claims` | Ajukan klaim |
| GET | `/api/merchant/ownership-claims/my` | Klaim saya |

### Menu & Reservasi (7)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/warkop/{warkop_id}/menu` | Gambar menu publik |
| GET | `/api/warkop/{warkop_id}/slots` | Slot tersedia |
| POST | `/api/warkop/{warkop_id}/reservations` | Buat reservasi |
| GET | `/api/users/me/reservations` | Reservasi saya |
| POST | `/api/reservations/{res_id}/cancel` | Batalkan |
| GET | `/api/merchant/reservations` | Reservasi masuk |
| POST | `/api/merchant/reservations/{res_id}/status` | Terima/tolak |

### Admin (9)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/admin/warkop` | Daftar per status verifikasi |
| PUT | `/api/admin/warkop/{warkop_id}/verify` | Verifikasi |
| GET | `/api/admin/reports` | Daftar laporan ulasan |
| PUT | `/api/admin/reports/{report_id}` | Selesaikan laporan |
| GET | `/api/admin/facilities` | Fasilitas |
| POST | `/api/admin/facilities` | Tambah fasilitas |
| PUT | `/api/admin/facilities/{facility_id}` | Ubah fasilitas |
| DELETE | `/api/admin/facilities/{facility_id}` | Hapus fasilitas |
| PUT | `/api/admin/users/{user_id}/deactivate` | Nonaktifkan akun (endpoint lama) |

### Admin Management (21)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/admin/dashboard/stats` | Statistik dashboard |
| GET | `/api/admin/warkop/all` | Semua warkop + pemilik |
| POST | `/api/admin/warkop` | Buat warkop manual |
| PUT | `/api/admin/warkop/{warkop_id}` | Ubah warkop (harga ditolak) |
| PUT | `/api/admin/warkop/{warkop_id}/archive` | Arsipkan |
| PUT | `/api/admin/warkop/{warkop_id}/restore` | Pulihkan |
| GET | `/api/admin/warkop/{warkop_id}/menu` | Lihat menu (read-only) |
| GET | `/api/admin/warkop/{warkop_id}/menu/{menu_id}/price-history` | Riwayat harga |
| GET | `/api/admin/warkop/{warkop_id}/ownership-history` | Riwayat kepemilikan |
| DELETE | `/api/admin/warkop/{warkop_id}/owner` | Lepas kepemilikan |
| GET | `/api/admin/ownership-claims` | Daftar klaim |
| PUT | `/api/admin/ownership-claims/{claim_id}/review` | Review klaim |
| POST | `/api/admin/ownership/transfer` | Transfer kepemilikan |
| POST | `/api/admin/ownership/dispute` | Sengketa kepemilikan |
| GET | `/api/admin/users` | Daftar pengguna |
| PUT | `/api/admin/users/{user_id}/role` | Ubah peran |
| PUT | `/api/admin/users/{user_id}/status` | Aktif/nonaktif |
| PUT | `/api/admin/users/{user_id}/warkop/{warkop_id}` | Assign warkop |
| GET | `/api/admin/audit-logs` | Log audit |
| GET | `/api/admin/notifications` | Notifikasi |
| POST | `/api/admin/notifications/mark-read` | Tandai dibaca |

### Penemuan OSM (8)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/api/discovery/nearby` | Kafe di bbox via Overpass |
| POST | `/api/discovery/import` | Impor satu tempat |
| POST | `/api/discovery/auto-import` | Impor semua kandidat baru |
| POST | `/api/discovery/sync` | Sinkronisasi data OSM |
| GET | `/api/discovery/admin/import-logs` | Log impor |
| DELETE | `/api/discovery/admin/import-logs/{log_id}` | Hapus log |
| GET | `/api/discovery/admin/import-stats` | Statistik impor |
| POST | `/api/discovery/admin/retry-failed` | Retry impor gagal |

### Sistem (2)

| Metode | Path | Ringkasan |
|---|---|---|
| GET | `/` | Info aplikasi & tautan docs |
| GET | `/api/health` | Health check |

---

## 17. Lampiran B — Berkas Utama dan Tanggung Jawab

### Backend

| Berkas | Tanggung jawab |
|---|---|
| `app/main.py` | Membuat app, CORS (origin + regex), static uploads, lifespan, registrasi router |
| `app/config.py` | Semua konfigurasi env, termasuk normalisasi `DATABASE_URL` dan `CORS_ORIGIN_REGEX` |
| `app/database.py` | Engine, session, dependency `get_db` |
| `app/models.py` | 17 model + enum |
| `app/schemas.py` | Skema Pydantic (validasi + response) |
| `app/security.py` | Hash password (bcrypt+SHA-256) dan JWT |
| `app/deps.py` | Auth user, role guard |
| `app/services.py` | Pencarian, jarak, status buka, agregasi rating |
| `app/osm.py` | Klien Overpass: bbox, cache, rate limit, parsing |
| `app/discovery.py` | Deduplikasi, pembuatan/pembaruan warkop dari OSM |
| `app/reservations.py` | Slot, kapasitas, aturan booking |
| `app/uploads.py` | Validasi & penyimpanan gambar |
| `app/seed.py` | Data awal + sistem user + demo review |
| `app/migrate.py` | Penambahan kolom ringan saat startup |
| `app/routers/*.py` | Definisi endpoint per domain |

### Frontend

| Berkas | Tanggung jawab |
|---|---|
| `app/layout.js` | Shell HTML, font, provider auth, navigasi |
| `app/page.js` | Beranda: pencarian, filter, daftar/peta, guard bbox discovery |
| `app/peta/page.js` | Peta penuh + mode OpenStreetMap |
| `app/kopi/[id]/page.js` | Detail tempat, ulasan, reservasi |
| `app/favorit/page.js` | Daftar favorit |
| `app/reservasi/page.js` | Reservasi pengguna |
| `app/masuk/page.js` | Login & registrasi |
| `app/profil/page.js` | Profil + tautan dashboard |
| `app/kelola/page.js` | Dashboard merchant |
| `app/admin/page.js` | Dashboard admin |
| `app/components/*` | Nav, MapView, ShopRow, Cover, Stars, FavButton, MenuSection, ReservationForm, Icons |
| `app/lib/api.js` | Klien HTTP, timeout, auto-detect base URL (termasuk akses jaringan) |
| `app/lib/auth.js` | Context sesi, refresh otomatis, favorit |
| `app/lib/geo.js`, `haversine.js`, `res.js` | Lokasi, jarak, format tanggal/status |
| `app/globals.css` | Design system & layout responsif |
| `next.config.mjs` | `allowedDevOrigins` (LAN/Tailscale/mDNS) |
| `.env.local` | `NEXT_PUBLIC_API_URL`, port, timeout |

---

## 18. Riwayat Perubahan

### 16 Desember 2026 — Dashboard admin, merchant, dan kepemilikan

Ringkasan (detail lengkap ada di `LAPORAN_PERUBAHAN.md`):

- Harga warkop menjadi wewenang pemilik (`/kelola`); endpoint admin menolak perubahan harga.
- Dibuat alur klaim kepemilikan warkop dan assign/lepas oleh Super Admin.
- Halaman **Pengguna** di dashboard admin dilengkapi (daftar, peran, status, assign warkop).
- Endpoint `GET /api/admin/users`, `PUT .../role`, `PUT .../status`, `PUT .../warkop/{id}` ditambahkan.
- Perbaikan bug simpan item menu (body ter-stringify dua kali) dan tombol aktif/nonaktif akun.
- Audit log dan notifikasi untuk aksi kepemilikan/peran.

### 17 Desember 2026 — Perbaikan akses jaringan (LAN/Tailscale)

Masalah: aplikasi berjalan di `localhost:3000`, tetapi saat dibuka dari perangkat lain melalui IP LAN (mis. `http://192.168.200.131:3000`):

- halaman berhenti di **"Memuat..."** karena backend tidak mengirim `Access-Control-Allow-Origin` untuk origin tersebut;
- aset `/_next/*` dan websocket HMR ditolak **403** oleh Next.js dev.

Perbaikan:

| Berkas | Perubahan |
|---|---|
| `backend/app/config.py` | Menambah `CORS_ORIGIN_REGEX` (dapat dioverride env) untuk alamat privat: `10.*`, `192.168.*`, `172.16–31.*`, `100.*` (Tailscale), `169.254.*`, `*.local`, `*.ts.net`, port bebas |
| `backend/app/main.py` | Meneruskan `allow_origin_regex` ke `CORSMiddleware` |
| `backend/.env`, `.env.example` | Dokumentasi variabel baru; kosongkan untuk menonaktifkan |
| `frontend/next.config.mjs` | `allowedDevOrigins` memakai wildcard IP privat, `*.local`, dan `**.ts.net` |
| `README.md` | Menjelaskan bahwa IP LAN/Tailscale/mDNS sudah diizinkan otomatis |

Verifikasi:

- CORS mengembalikan origin untuk LAN, Tailscale, `10.*`, `172.20.*`, `.local`, `.ts.net`; `evil.example.com` tetap ditolak.
- Aset dev memberi `200` untuk origin privat dan `403` untuk origin publik.
- Chrome headless dari `http://192.168.200.131:3000/` menampilkan 71 tempat tanpa error CORS.

### 18 Desember 2026 — Stabilisasi, verifikasi, dan dokumentasi

- **Guard bbox discovery** di `frontend/app/page.js`: permintaan OSM dilewati bila bbox tidak memiliki luas, menghilangkan error `422` dan banner "Penemuan OSM gagal" saat peta tersembunyi/belum siap.
- **Tes backend dijalankan ulang:** `35 passed`.
- **Build produksi diverifikasi:** 10 route berhasil dibangun (TypeScript tanpa error).
- **Uji browser ulang** untuk `localhost`, IP Tailscale, dan IP LAN; hanya `favicon.ico` yang masih 404.
- **README diperbarui:** dashboard admin di `/admin` (bukan hanya Swagger).
- **Laporan ini diperbarui** dengan angka endpoint, data, hasil tes, hasil build, dan bagian akses jaringan.

### 18 Desember 2026 — Startup backend tahan database belum siap

Masalah: backend kadang berhenti dengan `ERROR: Application startup failed. Exiting.` karena PostgreSQL portable belum siap saat uvicorn dijalankan. Akibatnya halaman beranda menampilkan daftar kosong ("tidak bisa memuat") baik di `localhost` maupun lewat jaringan, sampai backend dijalankan ulang manual.

Perbaikan:

| Berkas | Perubahan |
|---|---|
| `backend/app/config.py` | Environment baru `DB_STARTUP_RETRIES` (default 10) dan `DB_STARTUP_RETRY_DELAY_SECONDS` (default 1,5) |
| `backend/app/main.py` | `init_database()` mencoba ulang `create_all` + migrasi saat `OperationalError`, dengan log per percobaan; kegagalan total tetap dilaporkan dengan pesan yang jelas |
| `backend/run.ps1` | Preflight: menolak start bila port API sudah dipakai (pesan jelas, bukan traceback), dan menyalakan PostgreSQL otomatis bila port database belum terbuka |
| `backend/.env.example` | Dokumentasi variabel retry |
| `backend/app/main.py` | Alias `GET /health` (selain `/api/health`) agar pemeriksaan uptime tidak 404 |

Verifikasi:

- Database dimatikan, uvicorn dijalankan: log menampilkan `Database belum siap (percobaan 1..3/10)`, lalu `Application startup complete` setelah database hidup — tanpa restart manual.
- `.\run.ps1` dari kondisi database mati: PostgreSQL dinyalakan otomatis, backend siap, `GET /health` → `200`.
- Menjalankan `.\run.ps1` saat backend sudah aktif: pesan `Port 8000 sudah dipakai (PID ...)` dan exit code 1.
- Chrome headless di `localhost`, `100.116.202.35`, dan `192.168.200.131` menampilkan **71 tempat**; `35 passed` pada `pytest`.

### 18 Desember 2026 — Statistik dashboard admin tampil kembali

Masalah: tab **Ringkasan** di `/admin` menampilkan kartu statistik kosong (tanpa angka), karena `loadDashboard` memanggil endpoint yang tidak ada:

- `GET /api/admin/import-logs` → **404** (endpoint sebenarnya `GET /api/discovery/admin/import-logs`);
- ketiga permintaan dijalankan dengan `Promise.all`, sehingga satu 404 membatalkan semuanya dan `setStats` tidak pernah dipanggil.

Perbaikan (`frontend/app/admin/page.js`):

- Path import log diperbaiki ke `/api/discovery/admin/import-logs?status=imported&limit=5`.
- `Promise.all` diganti `Promise.allSettled`: statistik tetap tampil walau daftar klaim/import gagal.
- Kartu menampilkan `–` bila nilai belum tersedia, dan pesan error ditampilkan lewat `.error-box` (tidak lagi gagal senyap).
- Statistik diperbarui otomatis tiap **30 detik** dan menampilkan waktu "diperbarui HH.MM.SS".

Verifikasi (Chrome headless, login Super Admin): `localhost:3000/admin` dan `100.116.202.35:3000/admin` menampilkan Total Warkop **71**, Manual **10**, OSM **61**, Terverifikasi **71**, Pengguna **13**, Merchant **6**, Klaim Pending **2**, Klaim Disetujui **1**, Menu Items **0**, Import Baru **59**, Import Gagal **0**, plus daftar klaim dan import terbaru, tanpa error konsol.

---

## 19. Penutup

KopiKu sudah berada pada tahap **aplikasi fullstack yang berfungsi end-to-end**: pengunjung dapat mencari dan menjelajah tempat, pengguna dapat memberi ulasan/favorit/reservasi, pemilik dapat mengelola tempat dan harga, serta admin dapat memverifikasi, memoderasi, dan mengatur kepemilikan.

Aplikasi juga sudah **dapat diakses dari perangkat lain** melalui LAN, Tailscale, atau mDNS tanpa menambah konfigurasi per IP, dengan tetap menolak origin publik. Seluruh 35 tes backend lulus dan build produksi frontend berhasil.

Kesiapan produksi masih membutuhkan perbaikan pada konfigurasi keamanan (secret, cookie, rate limiting, pembatasan CORS privat), endpoint pengaturan yang hilang, pengiriman email reset, pengisian data menu, dan upgrade dependensi Next.js.

Dokumen ini dapat diperbarui bila ada perubahan fitur, konfigurasi, atau data.
