"""Klien OpenStreetMap/Overpass untuk menemukan kafe di area peta.

Modul ini sengaja hanya mengambil data mentah dari Overpass lalu menormalkannya
ke bentuk yang dipakai KopiKu. Pencocokan duplikat dan penyimpanan ada di
`app.discovery` / router discovery.
"""
import logging
logger = logging.getLogger(__name__)

from __future__ import annotations

import math
import re
import threading
import time
from dataclasses import dataclass

import httpx

from . import config


class OsmError(RuntimeError):
    """Gagal mengambil data dari Overpass; pesannya aman ditampilkan ke pengguna."""


@dataclass(frozen=True)
class BBox:
    """Kotak pembatas peta (derajat desimal)."""

    south: float
    west: float
    north: float
    east: float

    def validate(self) -> None:
        if not (-90 <= self.south < self.north <= 90):
            raise ValueError("Koordinat lintang tidak valid (selatan harus lebih kecil dari utara).")
        if not (-180 <= self.west < self.east <= 180):
            raise ValueError("Koordinat bujur tidak valid (barat harus lebih kecil dari timur).")
        area = bbox_area_km2(self)
        # Allow small epsilon for floating-point precision differences between frontend/backend
        epsilon = 0.5  # km² tolerance
        if area > config.DISCOVERY_MAX_BBOX_KM2 + epsilon:
            raise ValueError(
                f"Area terlalu luas ({area:.0f} km²). Maksimal {config.DISCOVERY_MAX_BBOX_KM2:.0f} km²; "
                "perbesar zoom peta lalu coba lagi."
            )

    @property
    def key(self) -> str:
        # Dibulatkan ~11 m agar pergeseran peta kecil tetap memakai cache yang sama.
        return f"{self.south:.4f},{self.west:.4f},{self.north:.4f},{self.east:.4f}"

    def overpass(self) -> str:
        return f"{self.south:.6f},{self.west:.6f},{self.north:.6f},{self.east:.6f}"


def bbox_area_km2(b: BBox) -> float:
    mid_lat = (b.south + b.north) / 2
    height = abs(b.north - b.south) * 111.0
    width = abs(b.east - b.west) * 111.0 * max(math.cos(math.radians(mid_lat)), 0.01)
    return height * width


# ---------- cache & rate limit (in-process) ----------
# Cukup untuk satu proses uvicorn. Untuk beberapa worker, cache ini terpisah
# per worker; Overpass tetap aman karena permintaan dibatasi.
_CACHE_MAX_ENTRIES = 64
_cache: dict[str, tuple[float, list[dict]]] = {}
_cache_lock = threading.Lock()
_rate_lock = threading.Lock()
_last_request_at = 0.0


def _cache_get(key: str) -> list[dict] | None:
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if not hit:
            return None
        expires, items = hit
        if expires <= now:
            _cache.pop(key, None)
            return None
        return [dict(item) for item in items]


def _cache_put(key: str, items: list[dict]) -> None:
    expires = time.monotonic() + max(0, config.OVERPASS_CACHE_TTL_SECONDS)
    with _cache_lock:
        _cache[key] = (expires, [dict(item) for item in items])
        while len(_cache) > _CACHE_MAX_ENTRIES:  # buang yang paling lama disimpan
            _cache.pop(next(iter(_cache)))


def _wait_for_rate_limit() -> None:
    global _last_request_at
    interval = max(0.0, config.OVERPASS_MIN_INTERVAL_SECONDS)
    with _rate_lock:
        wait = interval - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


# ---------- query & parsing ----------
def _query(b: BBox) -> str:
    bbox = b.overpass()
    # nwr = node + way + relation. Kafe biasanya `amenity=cafe`; sebagian
    # coffee shop di Indonesia dipetakan sebagai `shop=coffee`.
    return (
        f"[out:json][timeout:{max(5, config.OVERPASS_TIMEOUT_SECONDS)}];\n"
        "(\n"
        f'  nwr["amenity"="cafe"]({bbox});\n'
        f'  nwr["shop"="coffee"]({bbox});\n'
        ");\n"
        "out center tags;"
    )


_HHMM_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
_RANGE_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\s*-\s*([01]?\d|2[0-3]):([0-5]\d)\b")


def _hhmm(hour: str, minute: str) -> str:
    return f"{int(hour):02d}:{int(minute):02d}"


def parse_opening_hours(raw: str | None) -> tuple[str, str, bool]:
    """Ubah `opening_hours` OSM sederhana menjadi jam buka/tutup KopiKu.

    Format OSM lengkap (mis. `Mo-Fr 08:00-22:00; Sa 09:00-23:00`) terlalu
    kompleks; kita ambil rentang pertama dan menyimpan teks aslinya juga.
    """
    text = (raw or "").strip()
    if not text:
        return "08:00", "22:00", False
    if "24/7" in text:
        return "00:00", "00:00", True
    m = _RANGE_RE.search(text)
    if m:
        return _hhmm(m.group(1), m.group(2)), _hhmm(m.group(3), m.group(4)), False
    return "08:00", "22:00", False


def _clean(value: object, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split()).strip()
    return value[:limit] or None


def clean_website(value: object) -> str | None:
    url = _clean(value, 500)
    if not url:
        return None
    if not re.match(r"^https?://", url, re.I):
        # OSM kadang menulis "www.contoh.com" atau domain tanpa skema.
        if re.match(r"^[\w.-]+\.[a-z]{2,}(/.*)?$", url, re.I):
            url = "https://" + url
        else:
            return None
    return url


def _kota(tags: dict) -> str:
    raw = _clean(tags.get("addr:city"), 60) or ""
    low = raw.lower()
    if "banda aceh" in low:
        return "Banda Aceh"
    if "aceh besar" in low:
        return "Aceh Besar"
    return raw or "Banda Aceh"


def _alamat(tags: dict) -> str:
    street = _clean(tags.get("addr:street"), 160)
    number = _clean(tags.get("addr:housenumber"), 30)
    parts: list[str] = []
    if street:
        parts.append(f"{street} No. {number}" if number else street)
    elif number:
        parts.append(f"No. {number}")
    for key in ("addr:suburb", "addr:district", "addr:city"):
        value = _clean(tags.get(key), 80)
        if value and value not in parts:
            parts.append(value)
    return ", ".join(parts) or "Alamat belum tersedia (OpenStreetMap)"


def _candidate(element: dict) -> dict | None:
    tags = element.get("tags") or {}
    if not isinstance(tags, dict):
        tags = {}
    if element.get("type") == "node":
        lat, lon = element.get("lat"), element.get("lon")
    else:
        center = element.get("center") or {}
        lat, lon = center.get("lat"), center.get("lon")
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None

    osm_type = element.get("type")
    try:
        osm_id = int(element.get("id"))
    except (TypeError, ValueError):
        return None
    if osm_type not in {"node", "way", "relation"} or osm_id <= 0:
        return None

    nama = _clean(tags.get("name") or tags.get("brand"), 120) or "Kafe tanpa nama"
    opening_hours = _clean(tags.get("opening_hours"), 200)
    jam_buka, jam_tutup, buka_24_jam = parse_opening_hours(opening_hours)
    telepon = _clean(tags.get("phone") or tags.get("contact:phone"), 30)
    cuisine = _clean(tags.get("cuisine"), 80)

    return {
        "osm_type": osm_type,
        "osm_id": osm_id,
        "nama": nama,
        "latitude": lat,
        "longitude": lon,
        "alamat": _alamat(tags),
        "kota": _kota(tags),
        "area": _clean(tags.get("addr:suburb") or tags.get("addr:district"), 80) or "",
        "opening_hours": opening_hours,
        "jam_buka": jam_buka,
        "jam_tutup": jam_tutup,
        "buka_24_jam": buka_24_jam,
        "website": clean_website(tags.get("website") or tags.get("contact:website")),
        "telepon": telepon,
        "cuisine": cuisine,
    }


def _parse(payload: dict) -> list[dict]:
    items: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for element in payload.get("elements") or []:
        if not isinstance(element, dict):
            continue
        item = _candidate(element)
        if not item:
            continue
        key = (item["osm_type"], item["osm_id"])
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    items.sort(key=lambda x: (x["nama"].lower(), x["osm_id"]))
    return items


def overpass_urls() -> list[str]:
    """Daftar endpoint yang dicoba berurutan (utama + mirror cadangan)."""
    urls: list[str] = []
    for url in [config.OVERPASS_URL, *config.OVERPASS_FALLBACK_URLS]:
        url = (url or "").strip()
        if url and url not in urls:
            urls.append(url)
    return urls


def fetch_cafes(bbox: BBox) -> tuple[list[dict], bool]:
    """Ambil kafe di dalam bbox. Mengembalikan `(items, dari_cache)`.

    Bila server Overpass utama sibuk/error, mirror cadangan dicoba otomatis.

    Raises:
        OsmError: bila semua endpoint gagal.
    """
    bbox.validate()
    key = bbox.key
    cached = _cache_get(key)
    if cached is not None:
        return cached, True

    query = _query(bbox)
    timeout = max(5, config.OVERPASS_TIMEOUT_SECONDS) + 5
    total_budget = max(timeout, config.OVERPASS_TOTAL_TIMEOUT_SECONDS)
    deadline = time.monotonic() + total_budget
    errors: list[str] = []
    for url in overpass_urls():
        _wait_for_rate_limit()
        remaining = deadline - time.monotonic()
        if remaining <= 1:
            errors.append("waktu pencarian habis")
            break
        try:
            response = httpx.post(
                url,
                data={"data": query},
                headers={
                    "User-Agent": config.OVERPASS_USER_AGENT,
                    "Accept": "application/json",
                },
                timeout=min(timeout, remaining),
            )
        except httpx.TimeoutException:
            errors.append(f"{url}: timeout")
            continue
        except httpx.HTTPError:
            errors.append(f"{url}: tidak terhubung")
            continue

        if response.status_code == 429:
            errors.append(f"{url}: rate limit")
            continue
        if response.status_code >= 400:
            errors.append(f"{url}: HTTP {response.status_code}")
            continue
        ctype = response.headers.get("content-type", "")
        if "application/json" not in ctype:
            errors.append(f"{url}: bukan JSON ({ctype[:50]})")
            continue
        try:
            payload = response.json()
        except ValueError:
            errors.append(f"{url}: balasan bukan JSON valid")
            continue
        if not isinstance(payload, dict):
            errors.append(f"{url}: balasan tidak valid")
            continue
        remark = payload.get("remark")
        if isinstance(remark, str) and "error" in remark.lower():
            errors.append(f"{url}: {remark[:120]}")
            continue

        items = _parse(payload)
        _cache_put(key, items)
        return items, False

        logger.error(
        "Semua endpoint Overpass gagal. Detail: %s",
        " | ".join(errors) if errors else "Tidak ada detail error"
    )

    if any("rate limit" in e for e in errors):
        raise OsmError("Overpass sedang membatasi permintaan (rate limit). Coba lagi sebentar.")

    raise OsmError(
        "Server Overpass sedang sibuk atau tidak bisa dihubungi. "
        "Coba lagi beberapa menit lagi."
    )