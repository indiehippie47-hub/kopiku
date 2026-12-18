import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError

from . import config
from .database import Base, SessionLocal, engine
from .migrate import ensure_columns
from .routers import admin, admin_management, auth, discovery, merchant, reservations, reviews, users, warkop
from .seed import seed

logger = logging.getLogger("kopiku")


async def init_database() -> None:
    """Buat tabel + migrasi kolom, dengan retry saat database belum siap.

    Backend sering dijalankan bersamaan dengan PostgreSQL portable. Kalau
    koneksi pertama gagal, uvicorn dulu langsung berhenti ("Application
    startup failed. Exiting.") sehingga halaman warkop kosong sampai backend
    direstart manual. Sekarang backend menunggu sebentar lalu mencoba lagi.
    """
    attempts = max(1, config.DB_STARTUP_RETRIES)
    delay = max(0.0, config.DB_STARTUP_RETRY_DELAY_SECONDS)
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(engine)
            ensure_columns(engine)
            return
        except OperationalError as exc:
            if attempt == attempts:
                logger.error(
                    "Database masih tidak bisa dihubungi setelah %s percobaan. "
                    "Jalankan `.\\db.ps1 start` lalu ulangi `.\\.\\run.ps1`.",
                    attempts,
                )
                raise
            logger.warning(
                "Database belum siap (percobaan %s/%s), mencoba lagi dalam %ss: %s",
                attempt,
                attempts,
                delay,
                exc.orig,
            )
            await asyncio.sleep(delay)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_database()
    if config.AUTO_SEED:
        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(
    title="KopiKu API",
    description="Backend pencarian warkop & cafe terdekat (Banda Aceh & Aceh Besar).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_origin_regex=config.CORS_ORIGIN_REGEX,
    allow_credentials=config.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(config.UPLOAD_DIR, exist_ok=True)
# Gambar unggahan disajikan statis; nama file acak (UUID) dan hanya JPG/PNG/WebP yang lolos validasi.
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")

for r in (auth, warkop, reviews, users, merchant, reservations, admin, discovery, admin_management):
    app.include_router(r.router)


@app.get("/", tags=["Sistem"])
def root():
    return {"app": "KopiKu API", "docs": "/docs", "versi": app.version}


@app.get("/api/health", tags=["Sistem"])
def health():
    return {"status": "ok"}


# Alias tanpa prefix. Banyak tool monitor/uptime memeriksa `/health`; tanpa
# alias ini pemeriksaan tersebut selalu 404 dan terlihat seperti backend mati.
@app.get("/health", include_in_schema=False)
def health_alias():
    return {"status": "ok"}
