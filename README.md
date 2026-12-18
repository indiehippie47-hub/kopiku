# KopiKu

Pencarian warkop dan kafe terdekat di Banda Aceh dan Aceh Besar. Next.js (frontend) + FastAPI (backend) + PostgreSQL 18.

## Status Proyek

✅ **PostgreSQL sudah terpasang dan berjalan** (versi 18.1 portable di `.postgres/`).  
✅ **Migrasi data dari SQLite ke PostgreSQL sudah selesai** — 10 warkop, 6 fasilitas, 2 user (admin + 1 user), 1 reservasi, 33 relasi warkop-fasilitas.  
✅ **Seed data lengkap** — `python -m app.seed --demo-reviews` menambahkan 6 user demo + 29 ulasan dengan rating terkomputasi otomatis.  
✅ **Penemuan kafe OpenStreetMap** — cari kafe di area peta, cek duplikat, lalu impor ke KopiKu (`/peta` → mode OpenStreetMap).  
✅ **Semua tes backend lolos** (35 tes).  
✅ **Frontend build produksi berhasil**.

## Menjalankan Cepat (Development)

### 1. Nyalakan PostgreSQL (Portable)

```powershell
cd backend
.\db.ps1 start      # nyalakan server (port 5432)
.\db.ps1 status     # cek status
```

Kredensial: user `kopiku`, password `kopiku`, database `kopiku`.  
Server hanya mendengarkan `localhost`. Data tersimpan di `.postgres/data`.

### 2. Jalankan Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\activate
# Wajib --host 0.0.0.0 agar bisa diakses perangkat lain (Tailscale/LAN)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# atau cukup:
.\run.ps1
```

- API lokal: http://127.0.0.1:8000
- API jaringan/Tailscale: http://100.116.202.35:8000
- Docs (Swagger): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health (juga `/health`)

`.\run.ps1` sekarang menyalakan PostgreSQL otomatis bila port database belum
terbuka, dan menunggu database siap sebelum uvicorn start. Tanpa ini, backend
bisa berhenti dengan `Application startup failed. Exiting.` ketika komputer
baru boot sehingga daftar warkop kosong di browser. Kalau port API sudah
dipakai, script memberi pesan jelas alih-alih error uvicorn.

### 3. Jalankan Frontend (Next.js)

```powershell
cd frontend
copy .env.local.example .env.local   # lalu sesuaikan NEXT_PUBLIC_API_URL
npm install
npm run dev
```

- App lokal: http://localhost:3000
- App jaringan/Tailscale: http://100.116.202.35:3000

`NEXT_PUBLIC_API_URL` adalah alamat **yang dipakai browser**. Untuk akses dari
perangkat lain, isi dengan alamat backend yang bisa dijangkau perangkat itu,
mis. `http://100.116.202.35:8000` (bukan `localhost`). Jika dibiarkan kosong,
frontend mendeteksi otomatis dari hostname halaman + port 8000.

> Setelah mengubah `.env.local`, **restart** `npm run dev` / `npm start`.

---

## Akses dari Perangkat Lain (Tailscale/LAN)

Tiga hal harus benar bersamaan:

1. **Backend mendengarkan semua interface** — jalankan dengan `--host 0.0.0.0`
   (atau `.\run.ps1`). Default uvicorn (`127.0.0.1`) tidak bisa diakses perangkat lain.
2. **Browser memakai alamat backend yang bisa dijangkau** — isi
   `frontend/.env.local`:
   ```env
   NEXT_PUBLIC_API_URL=http://100.116.202.35:8000
   ```
   Lalu restart frontend. Nilai `localhost` di sini akan gagal karena mengarah ke
   perangkat pengguna, bukan server.
3. **CORS mengizinkan origin frontend** — `backend/.env`:
   ```env
   CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://100.116.202.35:3000
   ```
   Alamat LAN/Tailscale/mDNS (`192.168.*`, `10.*`, `172.16–31.*`, `100.*`,
   `*.local`, `*.ts.net`) sudah diizinkan otomatis lewat `CORS_ORIGIN_REGEX`
   bawaan, jadi tidak perlu menambah IP baru setiap kali jaringan berubah.
   Lalu restart backend.

Cek cepat:

```powershell
# dari perangkat lain / server
Invoke-WebRequest http://100.116.202.35:8000/api/health
Invoke-WebRequest "http://100.116.202.35:8000/api/warkop?limit=2"
Invoke-WebRequest http://100.116.202.35:3000/
```

Buka `http://100.116.202.35:3000` — daftar kafe, peta, pencarian, filter,
favorit, reservasi, login, dan ulasan harus memuat. Jika backend tidak bisa
dijangkau, UI sekarang menampilkan pesan error + tombol **Coba lagi** (bukan
macet di "Memuat...").

---

## Penemuan Kafe dari OpenStreetMap

Halaman **Peta** (`/peta`) punya dua mode: **KopiKu** (data sendiri) dan
**OpenStreetMap**. Di mode OSM:

1. Geser/zoom peta ke area yang ingin dicari.
2. Klik **Cari di area ini**. Frontend mengirim bbox peta ke
   `GET /api/discovery/nearby`.
3. Hasil muncul sebagai pin kuning (belum ada) atau hijau (sudah terdaftar).
   Klik pin/daftar untuk melihat alamat, jam buka, telepon, dan situs web.
4. Login lalu klik **Tambahkan ke KopiKu** (`POST /api/discovery/import`).
   Impor oleh pengguna biasa masuk antrean verifikasi (`pending`); impor oleh
   admin langsung `approved`.

Catatan teknis:

- Sumber: Overpass API (`amenity=cafe` dan `shop=coffee`). Jika server utama
  sibuk/429/502, mirror di `OVERPASS_FALLBACK_URLS` dicoba otomatis.
- Hasil per area di-cache selama `OVERPASS_CACHE_TTL_SECONDS` (default 15 menit)
  dan permintaan dibatasi `OVERPASS_MIN_INTERVAL_SECONDS` agar sopan ke server
  publik. Area lebih dari `DISCOVERY_MAX_BBOX_KM2` ditolak.
- Duplikat dideteksi lewat `osm_type` + `osm_id`, lalu fallback ke
  nama + jarak (`DISCOVERY_DEDUP_RADIUS_M`, default 60 m). Ini juga menangkap
  tempat yang sudah diinput manual sebelum fitur ini ada.
- Data OSM disimpan di tabel `warkop` yang sama (kolom `website`, `sumber`,
  `osm_type`, `osm_id`). PostgreSQL dan arsitektur peta tidak berubah.

---

## Perintah Berguna

| Kebutuhan | Perintah |
|---|---|
| Isi ulasan demo | `cd backend && .\.venv\Scripts\python.exe -m app.seed --demo-reviews` |
| Jalankan tes API | `cd backend && .\.venv\Scripts\python.exe -m pytest tests/ -v` |
| Build frontend produksi | `cd frontend && npm run build` |
| Matikan PostgreSQL | `cd backend && .\db.ps1 stop` |
| Cek status PostgreSQL | `cd backend && .\db.ps1 status` |

---

## Konfigurasi Backend (Environment Variable)

File: `backend/.env` (sudah ada, dibaca otomatis via `python-dotenv`).

| Variabel | Nilai Saat Ini | Keterangan |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://kopiku:kopiku@localhost:5432/kopiku` | **PostgreSQL 18 wajib**. SQLite sudah tidak dipakai. |
| `SECRET_KEY` | `dev-only-secret-change-me-before-deploying-0123456789` | **Wajib diganti** sebelum deploy. |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://100.116.202.35:3000` | Pisahkan dengan koma. Wajib memuat alamat frontend yang dipakai browser. |
| `CORS_ORIGIN_REGEX` | regex bawaan (LAN/Tailscale/mDNS) | Origin jaringan privat yang diizinkan otomatis. Kosongkan untuk menonaktifkan. |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@kopiku.local` / `ChangeMe-Admin-123` | Akun admin awal. **Ganti** sebelum deploy. |
| `AUTO_SEED` | `true` | Isi data awal saat startup (idempotent). |
| `OVERPASS_URL` | `https://overpass-api.de/api/interpreter` | Endpoint Overpass untuk penemuan kafe OSM. |
| `OVERPASS_FALLBACK_URLS` | mirror mail.ru | Mirror cadangan (pisahkan koma), dicoba otomatis bila server utama 429/502. |
| `OVERPASS_TOTAL_TIMEOUT_SECONDS` | `110` | Batas total satu pencarian untuk semua mirror. Frontend menunggu lebih lama dari ini. |
| `OVERPASS_CACHE_TTL_SECONDS` | `900` | Lama cache hasil per area (detik). |
| `OVERPASS_MIN_INTERVAL_SECONDS` | `1.0` | Jeda minimum antar permintaan ke Overpass. |
| `DISCOVERY_MAX_BBOX_KM2` | `400` | Luas area maksimum satu pencarian. |
| `DISCOVERY_MAX_RESULTS` | `300` | Jumlah hasil maksimum yang dikembalikan. |
| `DISCOVERY_DEDUP_RADIUS_M` | `60` | Radius pencocokan duplikat nama + lokasi (meter). |

---

## Cakupan terhadap SRS

| Modul SRS | Status |
|---|---|
| Pencarian, terdekat, filter (fasilitas, harga, rating, jarak, buka sekarang, urutan) F-01 sampai F-12 | ✅ Backend + UI |
| Detail, foto, status buka real-time, favorit, bagikan F-13 sampai F-17 | ✅ Backend + UI |
| Ulasan, rata-rata rating otomatis, balasan merchant, laporan F-18, F-20 sampai F-22 | ✅ Backend + UI (balasan lewat API) |
| Foto ulasan F-19 | ✅ Backend (lewat URL, belum ada upload file) |
| Registrasi, login, JWT access + refresh, profil, reset password F-23 sampai F-26 | ✅ Backend; UI untuk daftar, masuk, profil |
| Merchant: daftar/ubah warkop, verifikasi, statistik F-27 sampai F-30 | ✅ Backend + UI (`/kelola`) |
| Admin: verifikasi, moderasi, fasilitas, nonaktifkan akun F-31 sampai F-34 | ✅ Backend + UI (`/admin`) |

Dashboard merchant tersedia di `/kelola` (login sebagai merchant). Dashboard admin tersedia di `/admin` (login sebagai admin/super admin); endpoint yang belum punya UI tetap dapat dicoba lewat Swagger `/docs` dengan tombol **Authorize**.

Penyimpangan dari SRS: favorit memakai `/api/users/me/favorites` (bukan `/{id}/favorites`) agar pengguna tidak bisa mengakses favorit orang lain.

---

## Soal Data Tempat

Nama, kawasan, dan alamat sebagian tempat berasal dari sumber publik, tetapi **koordinat bersifat perkiraan**, sedangkan **fasilitas, harga, dan jam buka adalah nilai contoh**. Semua ditandai `data_terverifikasi = false` dan halaman detail menampilkan peringatan. Tiga entri bertanda "(contoh)" hanyalah placeholder. Tidak ada foto bawaan; tempat tanpa foto memakai sampul pola tegel.

Ganti data lewat endpoint merchant/admin, atau edit `backend/app/seed.py` lalu jalankan seed ulang.

---

## Struktur Proyek

```
backend/
├── app/
│   ├── routers/        # auth, warkop, reviews, users, merchant, reservations, admin, discovery
│   ├── main.py         # FastAPI app + lifespan
│   ├── models.py       # SQLAlchemy models
│   ├── schemas.py      # Pydantic schemas
│   ├── services.py     # Business logic (search, haversine, open status, rating)
│   ├── osm.py          # Klien Overpass: bbox, cache, rate limit, parsed OSM tags
│   ├── discovery.py    # Deteksi duplikat + pembuatan Warkop dari data OSM
│   ├── security.py     # JWT + bcrypt + SHA-256 pre-hash
│   ├── deps.py         # FastAPI dependencies (auth, roles)
│   ├── seed.py         # Seed data (10 warkop, 6 facilities, admin, demo reviews)
│   ├── uploads.py      # Secure image upload (magic bytes, UUID, 5MB limit)
│   ├── migrate.py      # Lightweight ALTER TABLE for new columns
│   ├── migrate_to_postgres.py  # SQLite → PostgreSQL migration (done)
│   ├── config.py       # Environment config
│   └── database.py     # SQLAlchemy engine + session
├── requirements.txt
├── kopiku.db           # SQLite backup (read-only reference)
├── .env                # PostgreSQL config (active)
├── .env.example        # Template config
├── db.ps1              # PostgreSQL portable control script
├── run.ps1             # Jalankan FastAPI di 0.0.0.0:8000 (akses jaringan)
└── .postgres/          # PostgreSQL 18.1 portable (bin + data)

frontend/
├── app/
│   ├── page.js         # Beranda: search + filter + list/map
│   ├── kopi/[id]/page.js   # Detail warkop + reviews + reservation
│   ├── peta/page.js    # Full-screen map + mode OpenStreetMap (cari & impor kafe)
│   ├── favorit/page.js # User favorites
│   ├── profil/page.js  # Account info
│   ├── masuk/page.js   # Login / Register
│   ├── reservasi/page.js  # My reservations
│   ├── kelola/page.js  # Merchant dashboard
│   ├── components/     # Nav, ShopRow, MapView, Cover, FavButton, Stars, Icons, etc.
│   └── lib/            # api.js, auth.js, geo.js, haversine.js, res.js
├── globals.css         # Design system (CSS variables, responsive)
├── package.json
├── next.config.mjs
└── .env.local          # NEXT_PUBLIC_API_URL=http://100.116.202.35:8000

docs/
└── SRS_KopiKu_Nearby.md   # Software Requirements Specification

docker-compose.yml    # PostgreSQL 16 (reference, not used)
README.md             # This file
```

## Konfigurasi backend (environment variable)

| Variabel | Default | Keterangan |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./kopiku.db` | PostgreSQL: `postgresql+psycopg://user:pass@localhost/kopiku` (atau `postgresql://`, otomatis ke psycopg) |
| `SECRET_KEY` | nilai dev | **Wajib diganti** sebelum deploy |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://100.116.202.35:3000` | Pisahkan dengan koma |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@kopiku.local` / `ChangeMe-Admin-123` | Akun admin awal. **Ganti** sebelum deploy |
| `AUTO_SEED` | `true` | Isi data awal saat startup |

## Cakupan terhadap SRS

| Modul SRS | Status |
|---|---|
| Pencarian, terdekat, filter (fasilitas, harga, rating, jarak, buka sekarang, urutan) F-01 sampai F-12 | Backend + UI |
| Detail, foto, status buka real-time, favorit, bagikan F-13 sampai F-17 | Backend + UI |
| Ulasan, rata-rata rating otomatis, balasan merchant, laporan F-18, F-20 sampai F-22 | Backend + UI (balasan lewat API) |
| Foto ulasan F-19 | Backend (lewat URL, belum ada upload file) |
| Registrasi, login, JWT access + refresh, profil, reset password F-23 sampai F-26 | Backend; UI untuk daftar, masuk, profil |
| Merchant: daftar/ubah warkop, verifikasi, statistik F-27 sampai F-30 | Backend saja |
| Admin: verifikasi, moderasi, fasilitas, nonaktifkan akun F-31 sampai F-34 | Backend saja |

Dashboard merchant dan admin belum punya antarmuka. Pakai Swagger di `/docs` (tombol Authorize) untuk sementara.

Penyimpangan dari SRS: favorit memakai `/api/users/me/favorites` (bukan `/{id}/favorites`) agar pengguna tidak bisa mengakses favorit orang lain.

## Soal data tempat

Nama, kawasan, dan alamat sebagian tempat berasal dari sumber publik, tetapi **koordinat bersifat perkiraan**, sedangkan **fasilitas, harga, dan jam buka adalah nilai contoh**. Semua ditandai `data_terverifikasi = false` dan halaman detail menampilkan peringatan. Tiga entri bertanda "(contoh)" hanyalah placeholder. Tidak ada foto bawaan; tempat tanpa foto memakai sampul pola tegel.

Ganti data lewat endpoint merchant/admin, atau edit `backend/app/seed.py` lalu hapus `kopiku.db`.

## Struktur

```
backend/app/   main, config, database, models, schemas, security, deps, services, seed, routers/
backend/tests/ test_api.py
frontend/app/  layout, page (beranda), kopi/[id], peta, favorit, masuk, profil, components/, lib/
```
