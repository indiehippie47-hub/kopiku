"""Endpoint penemuan kafe dari OpenStreetMap dan impor ke KopiKu."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..deps import get_current_user, get_current_user_optional, require_admin
from ..discovery import (
    auto_import_candidates, build_warkop, find_duplicate, retry_failed_imports, update_warkop_from_osm
)
from ..models import OsmImportLog, OsmImportStatus, User
from ..osm import BBox, OsmError, fetch_cafes
from ..schemas import (
    DiscoveryPage, OsmImportIn, OsmImportOut, OsmImportLogPage, OsmImportStatsOut
)
from ..services import serialize

router = APIRouter(prefix="/api/discovery", tags=["Penemuan OSM"])


@router.get(
    "/nearby",
    response_model=DiscoveryPage,
    summary="Temukan kafe di area peta lewat OpenStreetMap",
)
def nearby(
    south: float = Query(ge=-90, le=90, description="Lintang selatan bbox"),
    west: float = Query(ge=-180, le=180, description="Bujur barat bbox"),
    north: float = Query(ge=-90, le=90, description="Lintang utara bbox"),
    east: float = Query(ge=-180, le=180, description="Bujur timur bbox"),
    auto_import: bool = Query(False, description="Otomatis impor kandidat baru ke database"),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    bbox = BBox(south=south, west=west, north=north, east=east)
    try:
        bbox.validate()
        candidates, cached = fetch_cafes(bbox)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OsmError as exc:
        raise HTTPException(502, str(exc)) from exc

    limit = max(1, config.DISCOVERY_MAX_RESULTS)
    items = []
    for candidate in candidates[:limit]:
        duplicate, reason = find_duplicate(db, candidate)
        items.append(
            {
                **candidate,
                "sudah_ada": duplicate is not None,
                "warkop_id": duplicate.id if duplicate else None,
                "duplicate_reason": reason,
            }
        )

    # Auto-import if requested and user is authenticated (or use system user)
    auto_import_result = None
    if auto_import and not cached and items:
        # Use current user or create a system user for background imports
        import_user = current_user
        if not import_user:
            # For automatic background imports, we need a system user
            # In production, create a dedicated system user
            import_user = db.query(User).filter(User.role == "admin").first()
        
        if import_user:
            new_candidates = [c for c in items if not c["sudah_ada"]]
            if new_candidates:
                auto_import_result = auto_import_candidates(db, new_candidates, import_user)

    return {
        "total": len(items),
        "cached": cached,
        "items": items,
        "auto_import": auto_import_result
    }


@router.post(
    "/import",
    response_model=OsmImportOut,
    summary="Impor satu tempat OSM ke KopiKu (cek duplikat otomatis)",
)
def import_place(
    body: OsmImportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidate = body.model_dump()

    duplicate, _reason = find_duplicate(db, candidate)
    if duplicate:
        return {
            "created": False,
            "duplicate": True,
            "message": "Tempat ini sudah ada di KopiKu.",
            "warkop": serialize(duplicate),
        }

    w = build_warkop(candidate, user)
    db.add(w)
    try:
        db.commit()
    except IntegrityError as exc:
        # Impor bersamaan untuk OSM ID yang sama: indeks unik menangkapnya.
        db.rollback()
        duplicate, _reason = find_duplicate(db, candidate)
        if duplicate:
            return {
                "created": False,
                "duplicate": True,
                "message": "Tempat ini sudah ada di KopiKu.",
                "warkop": serialize(duplicate),
            }
        raise HTTPException(409, "Gagal menyimpan tempat. Coba lagi.") from exc

    message = (
        "Tempat ditambahkan dan langsung tampil (admin)."
        if user.role.value == "admin"
        else "Tempat ditambahkan dan menunggu verifikasi admin."
    )
    return {
        "created": True,
        "duplicate": False,
        "message": message,
        "warkop": serialize(w),
    }


@router.post(
    "/auto-import",
    summary="Otomatis impor semua kandidat OSM baru di area bbox",
)
def auto_import(
    background_tasks: BackgroundTasks,
    south: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    north: float = Query(ge=-90, le=90),
    east: float = Query(ge=-180, le=180),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger automatic import of all new OSM candidates in the given bounding box.
    
    Runs in background to avoid blocking the request.
    """
    bbox = BBox(south=south, west=west, north=north, east=east)
    try:
        bbox.validate()
        candidates, _ = fetch_cafes(bbox)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OsmError as exc:
        raise HTTPException(502, str(exc)) from exc

    limit = max(1, config.DISCOVERY_MAX_RESULTS)
    new_candidates = []
    for candidate in candidates[:limit]:
        duplicate, _ = find_duplicate(db, candidate)
        if not duplicate:
            new_candidates.append(candidate)

    if not new_candidates:
        return {"message": "Tidak ada tempat baru untuk diimpor", "imported": 0}

    # Run in background
    background_tasks.add_task(auto_import_candidates, db, new_candidates, current_user)

    return {
        "message": f"Memulai impor otomatis {len(new_candidates)} tempat baru di background",
        "queued": len(new_candidates)
    }


@router.post(
    "/sync",
    summary="Sinkronisasi data OSM untuk tempat yang sudah diimpor",
)
def sync_osm(
    south: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    north: float = Query(ge=-90, le=90),
    east: float = Query(ge=-180, le=180),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update existing OSM-sourced warkop with latest data from Overpass."""
    bbox = BBox(south=south, west=west, north=north, east=east)
    try:
        bbox.validate()
        candidates, _ = fetch_cafes(bbox)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OsmError as exc:
        raise HTTPException(502, str(exc)) from exc

    limit = max(1, config.DISCOVERY_MAX_RESULTS)
    results = {"updated": 0, "unchanged": 0, "errors": 0, "details": []}

    for candidate in candidates[:limit]:
        duplicate, _ = find_duplicate(db, candidate)
        if duplicate and duplicate.sumber == "osm":
            updated, changed = update_warkop_from_osm(db, duplicate, candidate)
            if updated:
                db.commit()
                results["updated"] += 1
                results["details"].append({
                    "warkop_id": duplicate.id,
                    "osm_id": candidate["osm_id"],
                    "changed_fields": changed
                })
            else:
                results["unchanged"] += 1
        elif duplicate and duplicate.sumber != "osm":
            results["details"].append({
                "warkop_id": duplicate.id,
                "osm_id": candidate["osm_id"],
                "skipped": "manual/merchant record"
            })

    return results


# ---------- Admin Monitoring Endpoints ----------

@router.get(
    "/admin/import-logs",
    response_model=OsmImportLogPage,
    dependencies=[Depends(require_admin)],
    summary="Lihat log impor OSM (admin)",
)
def get_import_logs(
    status: str | None = Query(None, description="Filter by status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    from sqlalchemy import select, desc
    stmt = select(OsmImportLog).order_by(desc(OsmImportLog.created_at))
    if status:
        stmt = stmt.where(OsmImportLog.status == status)
    stmt = stmt.offset(offset).limit(limit)
    logs = db.scalars(stmt).all()
    total = db.scalar(select(func.count()).select_from(OsmImportLog))
    return {"total": total, "items": logs}


@router.get(
    "/admin/import-stats",
    response_model=OsmImportStatsOut,
    dependencies=[Depends(require_admin)],
    summary="Statistik impor OSM (admin)",
)
def get_import_stats(db: Session = Depends(get_db)):
    from sqlalchemy import func, select
    stats = db.execute(
        select(OsmImportLog.status, func.count(OsmImportLog.id))
        .group_by(OsmImportLog.status)
    ).all()
    
    # Initialize all statuses to 0
    result = {s.value: 0 for s in OsmImportStatus}
    for status, count in stats:
        if status in result:
            result[status] = count
    result["total"] = sum(result.values())
    return result


@router.post(
    "/admin/retry-failed",
    dependencies=[Depends(require_admin)],
    summary="Retry failed OSM imports (admin)",
)
def retry_failed(
    max_retries: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Retry failed imports that haven't exceeded max_retries."""
    result = retry_failed_imports(db, admin, max_retries)
    return result


@router.delete(
    "/admin/import-logs/{log_id}",
    dependencies=[Depends(require_admin)],
    summary="Hapus log impor OSM (admin)",
)
def delete_import_log(log_id: int, db: Session = Depends(get_db)):
    log = db.get(OsmImportLog, log_id)
    if not log:
        raise HTTPException(404, "Log tidak ditemukan")
    db.delete(log)
    db.commit()
    return {"message": "Log dihapus"}