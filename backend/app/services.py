"""Logika bisnis: jarak, status buka, pencarian + filter, agregasi rating."""
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .models import Facility, Review, VerifStatus, Warkop

WIB = timezone(timedelta(hours=7))


def now_wib() -> datetime:
    return datetime.now(WIB)


# ---------- jarak ----------
def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# ---------- jam buka (F-15) ----------
def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def is_open(w: Warkop, now: datetime | None = None) -> bool:
    if w.buka_24_jam:
        return True
    now = now or now_wib()
    cur = now.hour * 60 + now.minute
    o, c = _minutes(w.jam_buka), _minutes(w.jam_tutup)
    if o == c:
        return False
    if o < c:
        return o <= cur < c
    return cur >= o or cur < c  # buka melewati tengah malam


def jam_label(w: Warkop, now: datetime | None = None) -> str:
    if w.buka_24_jam:
        return "Buka 24 Jam"
    if is_open(w, now):
        return f"Buka hingga {w.jam_tutup.replace(':', '.')}"
    return f"Tutup · buka {w.jam_buka.replace(':', '.')}"


# ---------- serialisasi ----------
def serialize(w: Warkop, jarak: float | None = None, now: datetime | None = None) -> dict:
    return {
        "id": w.id,
        "nama": w.nama,
        "deskripsi": w.deskripsi,
        "kota": w.kota,
        "area": w.area,
        "alamat": w.alamat,
        "latitude": w.latitude,
        "longitude": w.longitude,
        "jam_buka": w.jam_buka,
        "jam_tutup": w.jam_tutup,
        "buka_24_jam": w.buka_24_jam,
        "jam_label": jam_label(w, now),
        "status_buka": is_open(w, now),
        "harga_min": w.harga_min,
        "harga_max": w.harga_max,
        "telepon": w.telepon,
        "tag": w.tag,
        "foto_utama": w.foto_utama,
        "website": w.website,
        "sumber": w.sumber or "manual",
        "osm_type": w.osm_type,
        "osm_id": w.osm_id,
        "fasilitas": [{"id": f.id, "slug": f.slug, "nama": f.nama} for f in w.fasilitas],
        "rating": w.rating_avg,
        "jumlah_ulasan": w.rating_count,
        "jarak_km": round(jarak, 2) if jarak is not None else None,
        "views": w.views,
        "data_terverifikasi": w.data_terverifikasi,
        "status_verifikasi": w.status_verifikasi.value,
        "terima_reservasi": bool(w.terima_reservasi and w.jumlah_meja > 0),
        "jumlah_meja": w.jumlah_meja,
    }


# ---------- pencarian & filter (F-02, F-04, F-06..F-12) ----------
def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_warkop(
    db: Session,
    *,
    q: str | None = None,
    kota: str | None = None,
    facilities: list[str] | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    min_rating: float | None = None,
    max_distance: float | None = None,
    open_now: bool | None = None,
    lat: float | None = None,
    lng: float | None = None,
    sort_by: str = "rating",
) -> list[tuple[Warkop, float | None]]:
    stmt = (
        select(Warkop)
        .where(Warkop.status_verifikasi == VerifStatus.approved)
        .options(selectinload(Warkop.fasilitas))
    )
    if q and q.strip():
        like = f"%{_escape_like(q.strip().lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(Warkop.nama).like(like, escape="\\"),
                func.lower(Warkop.alamat).like(like, escape="\\"),
                func.lower(Warkop.area).like(like, escape="\\"),
                func.lower(Warkop.kota).like(like, escape="\\"),
                func.lower(Warkop.tag).like(like, escape="\\"),
            )
        )
    if kota:
        stmt = stmt.where(func.lower(Warkop.kota) == kota.strip().lower())
    for slug in facilities or []:  # semua fasilitas terpilih harus dimiliki (AND)
        stmt = stmt.where(Warkop.fasilitas.any(Facility.slug == slug))
    if price_max is not None:  # harga termurah warkop <= batas anggaran
        stmt = stmt.where(Warkop.harga_min <= price_max)
    if price_min is not None:
        stmt = stmt.where(Warkop.harga_max >= price_min)
    if min_rating is not None:
        stmt = stmt.where(Warkop.rating_avg >= min_rating)

    have_pos = lat is not None and lng is not None
    if max_distance is not None and have_pos:  # bounding box dulu supaya query ringan
        dlat = max_distance / 111.0
        dlng = max_distance / (111.0 * max(math.cos(math.radians(lat)), 0.01))
        stmt = stmt.where(
            Warkop.latitude.between(lat - dlat, lat + dlat),
            Warkop.longitude.between(lng - dlng, lng + dlng),
        )

    now = now_wib()
    rows: list[tuple[Warkop, float | None]] = []
    for w in db.scalars(stmt).all():
        d = haversine_km(lat, lng, w.latitude, w.longitude) if have_pos else None
        if max_distance is not None and d is not None and d > max_distance:
            continue
        if open_now and not is_open(w, now):
            continue
        rows.append((w, d))

    if sort_by == "distance":
        rows.sort(key=lambda r: (r[1] is None, r[1] if r[1] is not None else 0))
    elif sort_by == "price":
        rows.sort(key=lambda r: (r[0].harga_min, -r[0].rating_avg))
    elif sort_by == "popular":
        rows.sort(key=lambda r: (-r[0].views, -r[0].rating_count))
    else:  # rating
        rows.sort(key=lambda r: (-r[0].rating_avg, -r[0].rating_count, r[0].nama))
    return rows


# ---------- rating otomatis (F-20) ----------
def recompute_rating(db: Session, warkop_id: int) -> None:
    avg, count = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(
            Review.warkop_id == warkop_id, Review.is_hidden.is_(False)
        )
    ).one()
    w = db.get(Warkop, warkop_id)
    if w:
        w.rating_avg = round(float(avg), 1) if avg else 0.0
        w.rating_count = int(count or 0)
