"""Konfigurasi aplikasi, dibaca dari environment variable.

Nilai bisa ditaruh di `backend/.env` (lihat `.env.example`). File `.env` hanya
dipakai jika `python-dotenv` terpasang; tanpa itu, environment variable biasa
tetap bekerja seperti sebelumnya.
"""
import os
from pathlib import Path

try:  # python-dotenv opsional
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False


BASE_DIR = Path(__file__).resolve().parent.parent  # folder `backend/`
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(url: str) -> str:
    """Pastikan URL PostgreSQL memakai driver `psycopg` (v3).

    SQLAlchemy memetakan `postgresql://` ke psycopg2. Proyek ini memakai
    `psycopg` v3, jadi drivernya ditulis eksplisit. URL gaya Heroku
    (`postgres://...`) juga ikut dinormalkan.
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me-before-deploying-0123456789")
ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "30"))
REFRESH_TOKEN_DAYS = int(os.getenv("REFRESH_TOKEN_DAYS", "14"))
RESET_TOKEN_MINUTES = 30

# SQLite untuk development. Contoh PostgreSQL:
#   postgresql+psycopg://user:pass@localhost:5432/kopiku
# `postgresql://` dan `postgres://` otomatis diarahkan ke driver psycopg.
DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./kopiku.db"))

# PostgreSQL portable di folder `.postgres/` kadang belum siap saat backend
# dijalankan (terutama setelah komputer baru boot). Tanpa retry, uvicorn
# langsung berhenti dengan "Application startup failed. Exiting." dan halaman
# warkop tidak bisa memuat data sampai backend dijalankan ulang manual.
# Backend menunggu maksimal RETRIES x DELAY detik (default 15 detik).
DB_STARTUP_RETRIES = int(os.getenv("DB_STARTUP_RETRIES", "10"))
DB_STARTUP_RETRY_DELAY_SECONDS = float(os.getenv("DB_STARTUP_RETRY_DELAY_SECONDS", "1.5"))

# CORS: supports "*" for development (allows any origin, no credentials)
# For production, set explicit origins: "http://localhost:3000,https://yourdomain.com"
# Include the address other devices use to open the frontend (Tailscale/LAN).
_raw_cors = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://100.116.202.35:3000",
)
CORS_ORIGINS = [
    o.strip()
    for o in _raw_cors.split(",")
    if o.strip()
]
CORS_ALLOW_CREDENTIALS = "*" not in CORS_ORIGINS
if "*" in CORS_ORIGINS:
    CORS_ORIGINS = ["*"]

# Selain daftar di atas, izinkan frontend yang dibuka lewat alamat jaringan
# (IP LAN, Tailscale, mDNS) tanpa perlu mendaftarkan tiap IP satu per satu.
# Hanya alamat jaringan privat yang cocok, jadi domain publik tidak ikut
# diizinkan. Set `CORS_ORIGIN_REGEX=` (kosong) untuk menonaktifkan.
CORS_ORIGIN_REGEX = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"^https?://(?:"
    r"localhost|127\.0\.0\.1|\[::1\]|"
    r"10(?:\.\d{1,3}){3}|"
    r"192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|"
    r"100(?:\.\d{1,3}){3}|"
    r"169\.254(?:\.\d{1,3}){2}|"
    r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:local|ts\.net)"
    r")(?::\d+)?$",
).strip() or None

# Folder penyimpanan gambar unggahan (menu dan foto tempat)
UPLOAD_DIR = os.getenv(
    "UPLOAD_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))

AUTO_SEED = os.getenv("AUTO_SEED", "true").lower() == "true"
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@kopiku.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "ChangeMe-Admin-123")

# ---------- OpenStreetMap / Overpass (penemuan kafe otomatis) ----------
# Endpoint publik Overpass. Bisa diganti dengan mirror (mis. kumi.systems) bila
# server utama sedang sibuk.
OVERPASS_URL = os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
# Mirror cadangan (dipisah koma). Dipakai hanya jika server utama gagal/sibuk.
OVERPASS_FALLBACK_URLS = [
    item.strip()
    for item in os.getenv(
        "OVERPASS_FALLBACK_URLS",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ).split(",")
    if item.strip()
]
OVERPASS_TIMEOUT_SECONDS = int(os.getenv("OVERPASS_TIMEOUT_SECONDS", "30"))
# Batas total satu pencarian (detik) termasuk semua mirror. Tanpa ini, empat
# mirror × timeout masing-masing bisa membuat permintaan menggantung beberapa
# menit dan frontend menyerah lebih dulu.
OVERPASS_TOTAL_TIMEOUT_SECONDS = int(os.getenv("OVERPASS_TOTAL_TIMEOUT_SECONDS", "110"))
# Hasil area yang sama dipakai ulang selama TTL agar tidak membebani Overpass.
OVERPASS_CACHE_TTL_SECONDS = int(os.getenv("OVERPASS_CACHE_TTL_SECONDS", "900"))
# Jeda minimum antar permintaan ke Overpass (rate limit sopan).
OVERPASS_MIN_INTERVAL_SECONDS = float(os.getenv("OVERPASS_MIN_INTERVAL_SECONDS", "1.0"))
OVERPASS_USER_AGENT = os.getenv("OVERPASS_USER_AGENT", "KopiKu/1.0 (warkop discovery)")
# Batas area yang boleh dicari dalam satu permintaan (km persegi).
DISCOVERY_MAX_BBOX_KM2 = float(os.getenv("DISCOVERY_MAX_BBOX_KM2", "400"))
DISCOVERY_MAX_RESULTS = int(os.getenv("DISCOVERY_MAX_RESULTS", "300"))
# Dua tempat dianggap duplikat bila berjarak <= radius ini dan namanya mirip.
DISCOVERY_DEDUP_RADIUS_M = float(os.getenv("DISCOVERY_DEDUP_RADIUS_M", "60"))
