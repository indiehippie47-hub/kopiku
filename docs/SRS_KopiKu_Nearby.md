# Software Requirements Specification (SRS)

## Judul Project: **KopiKu — Platform Pencarian Warkop & Cafe Terdekat**

**Versi Dokumen:** 1.0
**Tanggal:** 24 September 2026
**Status:** Draft
**Tech Stack:** Next.js (Frontend) · FastAPI (Backend) · PostgreSQL/MySQL (Database)

---

## 0. Judul Project & Justifikasi

### 0.1 Judul yang Diajukan
**"KopiKu: Aplikasi Pencarian Warung Kopi dan Cafe Terdekat Berbasis Web dengan Fitur Filterisasi Fasilitas dan Rating"**

### 0.2 Justifikasi Pemilihan Judul
1. **Relevansi lokal & budaya** — Warkop adalah bagian penting dari kehidupan sosial masyarakat Aceh dan Indonesia pada umumnya, dijadikan tempat belajar, kerja, dan berkumpul. Namun belum ada platform khusus yang memetakan warkop secara lengkap dengan fasilitas spesifik (Wi-Fi, colokan, dll) seperti yang tersedia untuk restoran umum di aplikasi besar (Google Maps, Zomato).
2. **Kesenjangan (gap) pada aplikasi sejenis** — Google Maps menampilkan lokasi & rating umum, tapi tidak punya filter spesifik untuk kebutuhan nongkrong (misalnya "warkop dengan colokan dan Wi-Fi kencang di bawah Rp20.000"). KopiKu mengisi celah ini dengan filterisasi yang lebih detail dan kontekstual.
3. **Nilai praktis bagi pengguna** — Membantu mahasiswa, pekerja lepas (freelancer), dan masyarakat umum menemukan tempat kerja/nongkrong yang sesuai kebutuhan spesifik secara efisien, tanpa harus survei manual.
4. **Peluang bagi pelaku UMKM lokal** — Memberi ruang promosi digital gratis/berbayar bagi pemilik warkop kecil-menengah yang biasanya belum terjangkau strategi pemasaran digital.
5. **Kesesuaian dengan scope tugas fullstack** — Kompleksitas fitur (peta, filter, autentikasi, CRUD tempat usaha, rating) cukup untuk mendemonstrasikan kemampuan integrasi frontend-backend-database secara menyeluruh, sesuai dengan stack yang diminta (Next.js, FastAPI, PostgreSQL).

---

## 1. Pendahuluan

### 1.1 Tujuan Dokumen
Dokumen ini mendefinisikan kebutuhan fungsional dan non-fungsional dari aplikasi **KopiKu**, sebagai acuan pengembangan bagi tim frontend dan backend.

### 1.2 Ruang Lingkup
Aplikasi mencakup: pencarian & peta interaktif, filterisasi warkop, detail tempat, sistem rating/ulasan, manajemen akun pengguna, serta dashboard untuk pemilik warkop dan admin.

Di luar scope versi awal: pemesanan online, pembayaran digital, reservasi meja.

### 1.3 Definisi & Akronim
| Istilah | Keterangan |
|---|---|
| Warkop | Warung kopi |
| POI | Point of Interest |
| JWT | JSON Web Token, untuk autentikasi |
| ORM | Object Relational Mapping |
| API | Application Programming Interface |
| SSR | Server-Side Rendering (fitur Next.js) |

### 1.4 Gambaran Dokumen
Dokumen terdiri dari deskripsi umum sistem, arsitektur & tech stack, kebutuhan fungsional, non-fungsional, desain data, serta use case.

---

## 2. Deskripsi Umum Sistem

### 2.1 Perspektif Produk
KopiKu adalah aplikasi web fullstack dengan arsitektur **client-server terpisah (decoupled)**: frontend Next.js mengonsumsi REST API yang disediakan backend FastAPI, dengan PostgreSQL sebagai basis data utama.

### 2.2 Arsitektur & Tech Stack

| Layer | Teknologi | Keterangan |
|---|---|---|
| **Frontend** | Next.js (React, App Router) | SSR/CSR untuk performa & SEO, konsumsi REST API |
| **Peta** | Leaflet.js + OpenStreetMap (atau Google Maps API) | Integrasi peta interaktif di sisi client |
| **Backend** | FastAPI (Python) | REST API, validasi data otomatis via Pydantic, async support |
| **Database** | PostgreSQL (utama) / MySQL (alternatif) | Menyimpan data warkop, user, rating, ulasan |
| **ORM** | SQLAlchemy / SQLModel | Mapping Python object ke tabel database |
| **Autentikasi** | JWT (OAuth2PasswordBearer via FastAPI) | Token-based auth untuk user, merchant, admin |
| **Penyimpanan File** | Local storage / Cloud (Cloudinary, S3-compatible) | Untuk foto warkop & ulasan |
| **Deployment (opsional)** | Docker, Vercel (frontend), Railway/VPS (backend) | Containerisasi & hosting |

**Alur arsitektur singkat:**
```
[ Next.js Frontend ]  <--REST API (JSON/HTTPS)-->  [ FastAPI Backend ]  <--ORM-->  [ PostgreSQL/MySQL ]
        |
        └── Leaflet.js / Google Maps API (client-side rendering peta)
```

### 2.3 Karakteristik Pengguna
| Jenis Pengguna | Deskripsi |
|---|---|
| **User (Pengunjung)** | Mencari warkop, memberi rating & ulasan |
| **Merchant (Pemilik Warkop)** | Mendaftarkan & mengelola profil warkop |
| **Admin** | Verifikasi tempat, moderasi ulasan, manajemen sistem |

### 2.4 Batasan & Asumsi
- Backend FastAPI berjalan sebagai REST API stateless, komunikasi via JSON
- Autentikasi menggunakan JWT yang disimpan di client (cookie httpOnly disarankan untuk keamanan)
- Data spasial (lat/long) disimpan sebagai tipe data `FLOAT`/`DECIMAL` atau ekstensi `PostGIS` (jika pakai PostgreSQL) untuk query jarak yang lebih akurat
- Tim diasumsikan memiliki environment Python 3.10+ dan Node.js 18+

---

## 3. Kebutuhan Fungsional

### 3.1 Modul Pencarian & Peta
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-01 | Sistem mendeteksi lokasi pengguna otomatis (geolocation browser) | — (client-side) |
| F-02 | Menampilkan daftar warkop terdekat berdasarkan jarak | `GET /api/warkop/nearby?lat=&lng=&radius=` |
| F-03 | Menampilkan pin warkop pada peta interaktif | — (frontend, konsumsi data dari API) |
| F-04 | Pencarian warkop berdasarkan nama/kata kunci | `GET /api/warkop/search?q=` |
| F-05 | Estimasi jarak & waktu tempuh | Dihitung di frontend via Leaflet/Google Maps Directions API |

### 3.2 Modul Filterisasi
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-06 | Filter berdasarkan fasilitas (Wi-Fi, colokan, parkir, mushola, AC, outdoor) | `GET /api/warkop?facilities=wifi,colokan` |
| F-07 | Filter berdasarkan rentang harga | `GET /api/warkop?price_min=&price_max=` |
| F-08 | Filter berdasarkan rating minimum | `GET /api/warkop?min_rating=4` |
| F-09 | Filter berdasarkan jarak maksimum | `GET /api/warkop?max_distance=` |
| F-10 | Filter status buka saat ini | `GET /api/warkop?open_now=true` |
| F-11 | Kombinasi multi-filter dalam satu request | Query params digabung |
| F-12 | Pengurutan hasil (terdekat/rating/harga) | `GET /api/warkop?sort_by=distance` |

### 3.3 Modul Detail Warkop
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-13 | Detail lengkap warkop | `GET /api/warkop/{id}` |
| F-14 | Galeri foto warkop | `GET /api/warkop/{id}/photos` |
| F-15 | Status buka/tutup real-time (dihitung dari jam operasional) | Logic di backend/service layer |
| F-16 | Simpan warkop favorit | `POST /api/users/{id}/favorites` |
| F-17 | Share lokasi warkop | — (client-side, generate link) |

### 3.4 Modul Rating & Ulasan
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-18 | Beri rating & ulasan | `POST /api/warkop/{id}/reviews` |
| F-19 | Upload foto pada ulasan | `POST /api/reviews/{id}/photos` |
| F-20 | Hitung rata-rata rating otomatis | Trigger/computed field di backend |
| F-21 | Merchant membalas ulasan | `POST /api/reviews/{id}/reply` |
| F-22 | Laporkan ulasan tidak pantas | `POST /api/reviews/{id}/report` |

### 3.5 Modul Akun Pengguna & Autentikasi
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-23 | Registrasi & login (email/password, opsional Google OAuth) | `POST /api/auth/register`, `POST /api/auth/login` |
| F-24 | Autentikasi berbasis JWT | `POST /api/auth/refresh` |
| F-25 | Kelola profil pengguna | `GET/PUT /api/users/me` |
| F-26 | Reset password | `POST /api/auth/forgot-password` |

### 3.6 Modul Merchant (Pemilik Warkop)
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-27 | Daftarkan warkop baru | `POST /api/merchant/warkop` |
| F-28 | Update info warkop | `PUT /api/merchant/warkop/{id}` |
| F-29 | Status verifikasi admin sebelum tampil publik | Field `status: pending/approved/rejected` |
| F-30 | Statistik sederhana (views, rating rata-rata) | `GET /api/merchant/warkop/{id}/stats` |

### 3.7 Modul Admin
| ID | Kebutuhan | Endpoint (contoh) |
|---|---|---|
| F-31 | Verifikasi/tolak pendaftaran warkop | `PUT /api/admin/warkop/{id}/verify` |
| F-32 | Moderasi ulasan yang dilaporkan | `GET /api/admin/reports`, `PUT /api/admin/reports/{id}` |
| F-33 | Kelola kategori fasilitas | `CRUD /api/admin/facilities` |
| F-34 | Nonaktifkan akun/tempat melanggar | `PUT /api/admin/users/{id}/deactivate` |

---

## 4. Kebutuhan Non-Fungsional

| Kategori | Kebutuhan |
|---|---|
| **Performa** | Response API rata-rata < 500ms; pemuatan peta & hasil pencarian ≤ 3 detik pada 4G |
| **Skalabilitas** | Backend FastAPI (async) harus mampu menangani request concurrent tinggi; database diindeks pada kolom lokasi & filter yang sering diakses |
| **Keamanan** | Password di-hash (bcrypt/argon2), JWT dengan expiry & refresh token, validasi input otomatis via Pydantic schema, proteksi endpoint sesuai role (user/merchant/admin) |
| **Usability** | UI responsif (mobile-first), Bahasa Indonesia sebagai bahasa utama |
| **Ketersediaan** | Target uptime ≥ 99% |
| **Portabilitas Database** | Skema dirancang agar kompatibel PostgreSQL maupun MySQL (hindari fitur spesifik PostgreSQL kecuali menggunakan PostGIS untuk fitur geospasial lanjutan) |
| **Maintainability** | Struktur backend modular (routers, services, schemas, models terpisah sesuai konvensi FastAPI); frontend menggunakan struktur folder Next.js App Router yang konsisten |
| **Dokumentasi API** | Backend otomatis menghasilkan dokumentasi interaktif via Swagger UI/OpenAPI (`/docs`) bawaan FastAPI |

---

## 5. Desain Data (Skema Awal Database)

### 5.1 Tabel Utama

```
users {
  id (PK)
  name
  email (unique)
  password_hash
  role (enum: user, merchant, admin)
  created_at
}

warkop {
  id (PK)
  owner_id (FK -> users.id)
  nama
  alamat
  latitude (FLOAT)
  longitude (FLOAT)
  jam_buka
  jam_tutup
  harga_min
  harga_max
  status_verifikasi (enum: pending, approved, rejected)
  created_at
}

facilities {
  id (PK)
  nama_fasilitas   -- wifi, colokan, parkir, mushola, ac, outdoor, dll
}

warkop_facilities {
  warkop_id (FK -> warkop.id)
  facility_id (FK -> facilities.id)
}

reviews {
  id (PK)
  warkop_id (FK -> warkop.id)
  user_id (FK -> users.id)
  rating (INT, 1-5)
  komentar (TEXT)
  created_at
}

review_photos {
  id (PK)
  review_id (FK -> reviews.id)
  url_foto
}

favorites {
  user_id (FK -> users.id)
  warkop_id (FK -> warkop.id)
}
```

### 5.2 Relasi Singkat
- `users` 1—N `warkop` (satu merchant bisa punya beberapa warkop)
- `warkop` N—N `facilities` (melalui `warkop_facilities`)
- `warkop` 1—N `reviews`
- `reviews` 1—N `review_photos`
- `users` N—N `warkop` (melalui `favorites`)

---

## 6. Kebutuhan Antarmuka

### 6.1 Antarmuka Pengguna (Frontend — Next.js)
- Halaman Beranda: peta + kolom pencarian + filter
- Halaman Daftar & Detail Warkop
- Halaman Autentikasi (login/register)
- Dashboard Merchant (kelola warkop)
- Dashboard Admin (verifikasi & moderasi)

### 6.2 Antarmuka Backend (FastAPI)
- REST API dengan format response JSON konsisten
- Dokumentasi otomatis via `/docs` (Swagger) dan `/redoc`
- Middleware CORS untuk komunikasi dengan frontend Next.js (domain berbeda saat development)

### 6.3 Antarmuka Database
- PostgreSQL/MySQL diakses melalui ORM (SQLAlchemy/SQLModel), migrasi skema menggunakan Alembic

---

## 7. Contoh Use Case

### UC-01: Mencari Warkop dengan Wi-Fi & Colokan Terdekat
1. User membuka aplikasi → Next.js frontend memanggil geolocation browser
2. Frontend request `GET /api/warkop/nearby?lat=&lng=`
3. User menekan filter → pilih "Wi-Fi" dan "Colokan"
4. Frontend request ulang: `GET /api/warkop?facilities=wifi,colokan&lat=&lng=&sort_by=distance`
5. FastAPI query ke PostgreSQL, mengembalikan daftar warkop sesuai kriteria
6. Frontend menampilkan hasil pada peta (Leaflet) dan list view

### UC-02: Merchant Mendaftarkan Warkop Baru
1. Merchant login → dashboard merchant (Next.js)
2. Isi form pendaftaran warkop, submit ke `POST /api/merchant/warkop`
3. FastAPI simpan data dengan `status_verifikasi = pending`
4. Admin membuka dashboard admin, melihat daftar pending via `GET /api/admin/warkop?status=pending`
5. Admin approve → `PUT /api/admin/warkop/{id}/verify`
6. Warkop otomatis tampil di pencarian publik

---

## 8. Pengembangan Lanjutan (Future Scope)
- Pre-order & integrasi pembayaran digital (QRIS)
- Sistem reservasi meja
- Rekomendasi personalisasi (berbasis riwayat pencarian/rating)
- Notifikasi push (promo, event warkop)
- Fitur geospasial lanjutan menggunakan ekstensi PostGIS untuk query radius yang lebih presisi

---

*Dokumen ini merupakan draft SRS untuk keperluan tugas mata kuliah Fullstack, dapat disesuaikan lebih lanjut sesuai arahan dosen.*
