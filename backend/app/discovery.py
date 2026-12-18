"""Pencocokan duplikat + impor tempat OpenStreetMap menjadi Warkop.

Deteksi duplikat memakai dua lapis:
1. ID OSM (`osm_type` + `osm_id`) — paling akurat untuk impor ulang.
2. Lokasi + nama — menangkap tempat yang sudah diinput manual sebelum fitur
   penemuan ada.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import OsmImportLog, OsmImportStatus, User, VerifStatus, Warkop
from .osm import clean_website, parse_opening_hours
from .services import haversine_km

_NAME_NOISE = re.compile(r"\b(warkop|warung|kopi|coffee|kafe|cafe|kedai|the)\b", re.I)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_name(name: str | None) -> str:
    """Normalkan nama untuk perbandingan: buang kata umum & tanda baca."""
    text = _NAME_NOISE.sub(" ", name or "").lower()
    return _NON_ALNUM.sub(" ", text).strip()


def _is_unnamed(name: str | None) -> bool:
    return normalize_name(name) in {"", "tanpa nama"}


def _names_match(a: str | None, b: str | None) -> bool:
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if len(na) >= 4 and len(nb) >= 4 and (na in nb or nb in na):
        return True
    return SequenceMatcher(None, na, nb).ratio() >= 0.72


def _nearby(db: Session, lat: float, lng: float, radius_m: float) -> list[Warkop]:
    dlat = radius_m / 111_000.0
    dlng = radius_m / (111_000.0 * max(math.cos(math.radians(lat)), 0.01))
    return list(
        db.scalars(
            select(Warkop).where(
                Warkop.latitude.between(lat - dlat, lat + dlat),
                Warkop.longitude.between(lng - dlng, lng + dlng),
            )
        ).all()
    )


def find_duplicate(db: Session, candidate: dict) -> tuple[Warkop | None, str | None]:
    """Cari Warkop yang kemungkinan sama dengan kandidat OSM.

    Returns:
        `(warkop, alasan)` atau `(None, None)`.
    """
    osm_id = candidate.get("osm_id")
    osm_type = candidate.get("osm_type")
    if osm_id and osm_type:
        w = db.scalar(
            select(Warkop).where(Warkop.osm_id == int(osm_id), Warkop.osm_type == osm_type)
        )
        if w:
            return w, "osm_id"

    try:
        lat, lng = float(candidate["latitude"]), float(candidate["longitude"])
    except (KeyError, TypeError, ValueError):
        return None, None

    radius = max(10.0, config.DISCOVERY_DEDUP_RADIUS_M)
    unnamed = _is_unnamed(candidate.get("nama"))
    # Tempat tanpa nama butuh kedekatan lebih ketat agar tidak salah cocok.
    limit = min(radius, 25.0) if unnamed else radius

    best: tuple[Warkop, float] | None = None
    for w in _nearby(db, lat, lng, limit):
        if not w.latitude or not w.longitude:
            continue
        distance_m = haversine_km(lat, lng, w.latitude, w.longitude) * 1000
        if distance_m > limit:
            continue
        if unnamed or _names_match(candidate.get("nama"), w.nama):
            if best is None or distance_m < best[1]:
                best = (w, distance_m)
    if best:
        return best[0], "nama+lokasi"
    return None, None


def build_warkop(candidate: dict, user: User) -> Warkop:
    """Buat entitas Warkop baru dari kandidat OSM.

    User login langsung mendapat status `approved` (tampil di pencarian),
    tapi `data_terverifikasi=False` agar ditandai belum diverifikasi manual.
    """
    jam_buka, jam_tutup, buka_24_jam = parse_opening_hours(candidate.get("opening_hours"))
    nama = " ".join((candidate.get("nama") or "").split()).strip()[:120] or "Kafe tanpa nama"
    alamat = (candidate.get("alamat") or "").strip()[:255] or "Alamat belum tersedia (OpenStreetMap)"
    kota = (candidate.get("kota") or "").strip()[:60] or "Banda Aceh"
    area = (candidate.get("area") or "").strip()[:80]
    telepon = (candidate.get("telepon") or "").strip()[:30] or None
    cuisine = (candidate.get("cuisine") or "").strip()
    tag = cuisine[:40].upper() or None

    w = Warkop(
        owner_id=user.id,
        nama=nama,
        deskripsi="Diimpor dari OpenStreetMap. Data belum diverifikasi di lokasi.",
        kota=kota,
        area=area,
        alamat=alamat,
        latitude=float(candidate["latitude"]),
        longitude=float(candidate["longitude"]),
        jam_buka=jam_buka,
        jam_tutup=jam_tutup,
        buka_24_jam=buka_24_jam,
        harga_min=0,
        harga_max=0,
        telepon=telepon,
        website=clean_website(candidate.get("website")),
        tag=tag,
        status_verifikasi=VerifStatus.approved,
        data_terverifikasi=False,
        sumber="osm",
        osm_type=candidate["osm_type"],
        osm_id=int(candidate["osm_id"]),
    )
    w.fasilitas = []
    return w


# ---------- Automatic Import & Sync Functions ----------

def _get_or_create_import_log(db: Session, candidate: dict) -> OsmImportLog:
    """Get existing import log or create new one for candidate."""
    log = db.scalar(
        select(OsmImportLog).where(
            OsmImportLog.osm_type == candidate["osm_type"],
            OsmImportLog.osm_id == int(candidate["osm_id"])
        )
    )
    if log:
        return log
    log = OsmImportLog(
        osm_type=candidate["osm_type"],
        osm_id=int(candidate["osm_id"]),
        nama=candidate.get("nama", "Unknown")[:120],
        latitude=float(candidate["latitude"]),
        longitude=float(candidate["longitude"]),
        status=OsmImportStatus.pending,
    )
    db.add(log)
    db.flush()
    return log


def _update_import_log(db: Session, log: OsmImportLog, status: OsmImportStatus,
                       warkop_id: int | None = None, error: str | None = None,
                       increment_retry: bool = False) -> None:
    """Update import log with new status."""
    log.status = status
    if warkop_id is not None:
        log.warkop_id = warkop_id
    if error is not None:
        log.error_message = error
    if increment_retry:
        log.retry_count += 1
        log.last_retry_at = datetime.now(timezone.utc)
    db.flush()


def _should_update_osm_field(warkop: Warkop, field: str) -> bool:
    """Check if an OSM-sourced field should be updated.
    
    Don't overwrite fields that may have been manually edited by merchant/admin.
    """
    # Fields that are safe to update from OSM (purely OSM-derived)
    safe_fields = {
        "alamat", "jam_buka", "jam_tutup", "buka_24_jam", "telepon", 
        "website", "kota", "area", "tag"
    }
    # Fields that should NEVER be auto-updated (user/merchant managed)
    protected_fields = {
        "nama", "deskripsi", "harga_min", "harga_max", "foto_utama",
        "fasilitas", "status_verifikasi", "data_terverifikasi",
        "terima_reservasi", "jumlah_meja", "owner_id"
    }
    if field in protected_fields:
        return False
    if field in safe_fields:
        return True
    return False  # default: don't update unknown fields


def update_warkop_from_osm(db: Session, warkop: Warkop, candidate: dict) -> tuple[bool, list[str]]:
    """Update existing OSM-sourced warkop with fresh OSM data.
    
    Returns:
        (updated, changed_fields) - updated is True if any field changed
    """
    if warkop.sumber != "osm":
        return False, ["not_osm_source"]
    
    jam_buka, jam_tutup, buka_24_jam = parse_opening_hours(candidate.get("opening_hours"))
    changed = []
    
    # Fields to potentially update from OSM
    new_values = {
        "alamat": (candidate.get("alamat") or "").strip()[:255] or "Alamat belum tersedia (OpenStreetMap)",
        "jam_buka": jam_buka,
        "jam_tutup": jam_tutup,
        "buka_24_jam": buka_24_jam,
        "telepon": (candidate.get("telepon") or "").strip()[:30] or None,
        "website": clean_website(candidate.get("website")),
        "kota": (candidate.get("kota") or "").strip()[:60] or "Banda Aceh",
        "area": (candidate.get("area") or "").strip()[:80],
        "tag": (candidate.get("cuisine") or "").strip()[:40].upper() or None,
    }
    
    for field, new_value in new_values.items():
        if _should_update_osm_field(warkop, field):
            current_value = getattr(warkop, field)
            if current_value != new_value:
                setattr(warkop, field, new_value)
                changed.append(field)
    
    # Mark as needing re-verification if OSM data changed significantly
    if changed and warkop.data_terverifikasi:
        warkop.data_terverifikasi = False
        changed.append("data_terverifikasi")
    
    return len(changed) > 0, changed


def auto_import_candidates(
    db: Session,
    candidates: list[dict],
    system_user: User,
    max_batch: int = 50
) -> dict:
    """Automatically import new OSM candidates that aren't duplicates.
    
    Args:
        db: Database session
        candidates: List of OSM candidate dicts
        system_user: User to assign as owner (system/admin user)
        max_batch: Maximum candidates to process in one batch
    
    Returns:
        Dict with counts: imported, updated, duplicate, skipped, failed
    """
    from datetime import datetime, timezone
    
    results = {
        "imported": 0,
        "updated": 0,
        "duplicate": 0,
        "skipped": 0,
        "failed": 0,
        "details": []
    }
    
    processed = 0
    for candidate in candidates:
        if processed >= max_batch:
            results["skipped"] += len(candidates) - processed
            break
        
        log = _get_or_create_import_log(db, candidate)
        
        try:
            # Check for duplicate
            duplicate, reason = find_duplicate(db, candidate)
            
            if duplicate:
                # Check if it's an OSM-sourced record that needs updating
                if duplicate.sumber == "osm" and duplicate.osm_type == candidate["osm_type"] and duplicate.osm_id == int(candidate["osm_id"]):
                    updated, changed_fields = update_warkop_from_osm(db, duplicate, candidate)
                    if updated:
                        _update_import_log(db, log, OsmImportStatus.updated, duplicate.id)
                        results["updated"] += 1
                        results["details"].append({
                            "osm_id": candidate["osm_id"],
                            "osm_type": candidate["osm_type"],
                            "status": "updated",
                            "warkop_id": duplicate.id,
                            "changed_fields": changed_fields
                        })
                    else:
                        _update_import_log(db, log, OsmImportStatus.duplicate, duplicate.id)
                        results["duplicate"] += 1
                        results["details"].append({
                            "osm_id": candidate["osm_id"],
                            "osm_type": candidate["osm_type"],
                            "status": "duplicate",
                            "warkop_id": duplicate.id,
                            "reason": reason
                        })
                else:
                    # Manual or merchant record - preserve it
                    _update_import_log(db, log, OsmImportStatus.skipped, duplicate.id)
                    results["skipped"] += 1
                    results["details"].append({
                        "osm_id": candidate["osm_id"],
                        "osm_type": candidate["osm_type"],
                        "status": "skipped",
                        "warkop_id": duplicate.id,
                        "reason": f"manual/merchant record ({reason})"
                    })
            else:
                # New record - import it
                w = build_warkop(candidate, system_user)
                db.add(w)
                db.flush()
                _update_import_log(db, log, OsmImportStatus.imported, w.id)
                results["imported"] += 1
                results["details"].append({
                    "osm_id": candidate["osm_id"],
                    "osm_type": candidate["osm_type"],
                    "status": "imported",
                    "warkop_id": w.id
                })
            
            db.commit()
            
        except Exception as e:
            db.rollback()
            _update_import_log(db, log, OsmImportStatus.failed, error=str(e), increment_retry=True)
            results["failed"] += 1
            results["details"].append({
                "osm_id": candidate["osm_id"],
                "osm_type": candidate["osm_type"],
                "status": "failed",
                "error": str(e)
            })
        
        processed += 1
    
    return results


def retry_failed_imports(db: Session, system_user: User, max_retries: int = 3) -> dict:
    """Retry failed OSM imports that haven't exceeded max retries."""
    from datetime import datetime, timezone
    
    failed_logs = db.scalars(
        select(OsmImportLog).where(
            OsmImportLog.status == OsmImportStatus.failed,
            OsmImportLog.retry_count < max_retries
        ).order_by(OsmImportLog.last_retry_at.is_(None), OsmImportLog.last_retry_at)
    ).all()
    
    results = {"retried": 0, "succeeded": 0, "still_failed": 0}
    
    for log in failed_logs:
        # Reconstruct candidate from log
        candidate = {
            "osm_type": log.osm_type,
            "osm_id": log.osm_id,
            "nama": log.nama,
            "latitude": log.latitude,
            "longitude": log.longitude,
        }
        # We'd need to re-fetch from OSM for full data - for now just skip
        # In production, you'd call Overpass API here
        log.status = OsmImportStatus.pending
        log.retry_count += 1
        log.last_retry_at = datetime.now(timezone.utc)
        results["retried"] += 1
    
    db.commit()
    return results
