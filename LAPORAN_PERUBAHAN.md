# Laporan Perubahan — KopiKu

**Tanggal:** 16 Desember 2026
**Cakupan:** Dashboard Super Admin, dashboard pemilik warkop (`/kelola`), API backend, dan navigasi.

---

## 1. Ringkasan

Tiga pekerjaan utama yang diselesaikan:

1. **Harga warkop menjadi wewenang pemilik warkop**, bukan Super Admin.
2. **Akun merchant/pemilik punya pintu masuk langsung** ke dashboard tempat (`/kelola`).
3. **Halaman Pengguna di dashboard admin diperbaiki** dan dilengkapi:
   - daftar pengguna yang benar-benar terisi,
   - ubah peran & aktif/nonaktif akun,
   - **assign warkop ke pengguna lewat dropdown** (Super Admin),
   - **klaim warkop oleh merchant** dengan status *pending* sampai disetujui Super Admin.

---

## 2. Masalah yang Ditemukan

| Masalah | Penyebab |
|---|---|
| Harga menu diinput Super Admin | Tab "Menu & Harga" hanya ada di dashboard admin; endpoint tulis menu hanya untuk admin |
| Halaman **Pengguna** kosong padahal sudah ada akun terdaftar | Frontend memanggil `GET /api/admin/users` yang **belum ada** → selalu 404 |
| Tidak ada cara assign warkop dari UI | Belum ada endpoint/komponen untuk menetapkan pemilik |
| Merchant tidak bisa mengklaim tempat yang sudah ada di peta | Tidak ada UI klaim; endpoint klaim hanya bisa dipakai lewat API |
| Simpan item menu selalu gagal | Body dikirim `JSON.stringify()` dua kali (API client sudah men-stringify objek) |
| Tombol "Nonaktifkan" tidak bisa mengaktifkan lagi | Endpoint lama hanya bisa menonaktifkan |

---

## 3. Perubahan Backend

### 3.1 Harga & menu

| Endpoint | Perubahan |
|---|---|
| `POST/PUT/DELETE /api/admin/warkop/{id}/menu` | **Dihapus** → sekarang `405 Method Not Allowed` |
| `GET /api/admin/warkop/{id}/menu` | Tetap ada, hanya untuk melihat/moderasi |
| `PUT /api/admin/warkop/{id}` | Menolak perubahan `harga_min`/`harga_max` → `422` dengan pesan agar harga diisi pemilik lewat `/kelola` |
| `PUT /api/merchant/warkop/{id}` | Perubahan **hanya harga** tidak lagi mengubah `status_verifikasi` menjadi `pending`, sehingga warkop tidak hilang dari halaman publik setiap kali harga diubah |

### 3.2 Manajemen pengguna (baru)

| Endpoint | Akses | Fungsi |
|---|---|---|
| `GET /api/admin/users` | Admin / Super Admin | Daftar pengguna + pencarian (`q`), filter `role`, `is_active`, pagination; menyertakan `jumlah_warkop` dan daftar `warkops` |
| `PUT /api/admin/users/{id}/role` | Super Admin | Ubah peran `user` / `merchant` / `admin` |
| `PUT /api/admin/users/{id}/status` | Super Admin | Aktifkan / nonaktifkan akun (dua arah) |
| `PUT /api/admin/users/{id}/warkop/{warkop_id}` | Super Admin | Tetapkan warkop ke pengguna; dicatat di riwayat kepemilikan + notifikasi |
| `DELETE /api/admin/warkop/{warkop_id}/owner` | Super Admin | Lepas kepemilikan warkop |
| `GET /api/admin/warkop/all` | Admin / Super Admin | Sekarang menyertakan `owner_id` dan `owner_nama` |

Perubahan peran, assign/lepas warkop, dan aktif/nonaktif akun semuanya dicatat di **audit log** dan mengirim **notifikasi** ke pengguna terkait.

### 3.3 Klaim oleh merchant

| Endpoint | Fungsi |
|---|---|
| `GET /api/merchant/available-warkop` | Tempat yang bisa diklaim: belum bertuan **atau** hanya dikelola admin (mis. hasil impor OSM) |
| `POST /api/merchant/ownership-claims` | Ajukan klaim → status `pending` |
| `GET /api/merchant/ownership-claims/my` | Daftar klaim milik merchant beserta statusnya |

Alur persetujuan: klaim `pending` → Super Admin **approve** → `warkop.owner_id` diisi, riwayat kepemilikan dicatat, merchant mendapat notifikasi. Sebelum disetujui, kepemilikan **belum** berpindah.

### 3.4 Berkas yang diubah

- `backend/app/routers/admin_management.py`
- `backend/app/routers/merchant.py`
- `backend/app/schemas.py` (`AdminUserOut`, `UserWarkopOut`, `UserPage`, `UserRoleIn`, `UserStatusIn`, `AdminWarkopOut`)

---

## 4. Perubahan Frontend

| Berkas | Perubahan |
|---|---|
| `frontend/app/admin/page.js` | Tab "Menu & Harga" dihapus; tab **Pengguna** dirombak (tabel, dropdown peran, toggle aktif, chip tempat + tombol lepas, dropdown assign warkop); perbaikan body JSON ganda pada review klaim & pengaturan |
| `frontend/app/kelola/page.js` | Panel **"Harga tempat"** (`harga_min`/`harga_max`); kolom harga di form daftar tempat; panel **"Klaim tempat yang sudah terdaftar"** + daftar "Klaim saya"; perbaikan body JSON ganda pada simpan item menu |
| `frontend/app/components/Nav.js` | Menu **Kelola** muncul untuk `merchant`/`admin`/`super_admin`; kolom bottom-nav menyesuaikan jumlah item |
| `frontend/app/globals.css` | Gaya kontrol (select/input) di tabel & toolbar admin |

---

## 5. Alur Baru

### Pemilik warkop (merchant)

1. Masuk → menu **Kelola** tersedia di navigasi atas/bawah.
2. **Klaim tempat:** pilih warkop yang sudah terdaftar → isi data → status **pending** sampai disetujui Super Admin.
3. **Daftarkan tempat baru:** tempat dibuat dengan status **pending** (belum tampil publik sampai diverifikasi admin).
4. Setelah memiliki tempat: atur **harga tempat**, item menu + riwayat harga, foto menu, dan reservasi.

### Super Admin

1. Buka **Pengguna** → cari/filter akun.
2. Ubah peran lewat dropdown; aktif/nonaktifkan akun.
3. Pada kolom "Tempat yang dikelola":
   - pilih **＋ Tetapkan tempat…** untuk assign warkop,
   - klik **×** pada chip untuk melepas kepemilikan.
4. Klaim merchant diproses di tab **Klaim Kepemilikan**.

---

## 6. Hasil Pengujian

| Pengujian | Hasil |
|---|---|
| `POST /api/admin/warkop/13/menu` | ✅ 405 ditolak |
| `PUT /api/admin/warkop/13` dengan harga | ✅ 422 "Harga hanya boleh diisi pemilik…" |
| `PUT /api/merchant/warkop/13` harga 12.000–45.000 | ✅ 200, status tetap `approved` |
| Tambah/ubah item menu + riwayat harga | ✅ 201/200, history `source=merchant` |
| `GET /api/admin/users` | ✅ 200, 20 akun + jumlah/nama tempat |
| Ubah peran user → merchant | ✅ 200 |
| Assign warkop ke pengguna | ✅ owner berubah, tampil di kolom tempat |
| Lepas kepemilikan | ✅ owner kembali kosong |
| Nonaktifkan → aktifkan akun | ✅ 200 dua arah |
| Klaim merchant → pending | ✅ 201, status `pending` |
| Super Admin approve klaim | ✅ `approved`, warkop masuk dashboard merchant |
| Halaman `/`, `/admin`, `/kelola`, `/profil` | ✅ 200 |
| `next build` | ✅ sukses (10 route) |
| Pytest backend | ✅ 34 lulus, 1 gagal tidak terkait (`test_overpass_falls_back_to_mirror`, karena `OVERPASS_URL` di `.env` memakai mirror kumi.systems) |

Seluruh akun/data uji sementara (QA user, klaim, riwayat kepemilikan, notifikasi, audit log) sudah dihapus kembali.

---

## 7. Statistik Data Saat Ini

| Data | Jumlah |
|---|---|
| Pengguna | 20 |
| Warkop | 71 |
| Warkop tanpa pemilik | 9 |
| Klaim kepemilikan | 2 |
| Item menu | 0 |
| Ulasan | 43 |

---

## 8. Catatan & Temuan Tambahan

1. **Sebagian besar warkop hasil impor OSM dimiliki `admin@kopiku.local`.** Merchant tetap bisa mengklaimnya (sudah masuk daftar `available-warkop`), tetapi kepemilikan baru berpindah setelah Super Admin menyetujui klaim.
2. **`GET /api/admin/settings` belum ada (404).** Tab "Pengaturan" di dashboard admin akan menampilkan error. Ini temuan lama, belum diperbaiki.
3. **Next.js 16.4.3 memiliki advisory keamanan.** CLI build/dev menyarankan upgrade (`next upgrade --agent=security`). Folder ini bukan repo Git, jadi upgrade akan berjalan langsung di tempat.
4. **Port frontend = 3000.** Backend hanya mengizinkan CORS untuk origin port 3000 (`localhost`, `127.0.0.1`, `100.116.202.35`). Jika dev server pindah ke 3001, request API akan gagal CORS.
5. **Registrasi publik mengizinkan peran `merchant`.** Ini disengaja agar pemilik bisa mendaftar, tetapi akses ke tempat tetap menunggu persetujuan klaim/verifikasi admin.
6. Dropdown assign memuat maksimal 200 warkop; bila data tumbuh melebihi itu, perlu pencarian/pagination.

---

## 9. Rekomendasi Lanjutan

- Hubungkan endpoint `/api/admin/settings` (atau hapus tab tersebut) agar tidak menampilkan error.
- Tambahkan test otomatis untuk alur assign/klaim kepemilikan.
- Pertimbangkan rate limit pada registrasi publik.
- Simpan konfigurasi port frontend di satu tempat (mis. `next.config.mjs`) dan sinkronkan dengan `CORS_ORIGINS`.
