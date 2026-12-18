"""Endpoint manajemen administratif lengkap untuk Super Admin dan Admin."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_admin, require_super_admin, require_merchant
from ..models import (
    Facility, MenuItem, MenuPriceHistory, OwnershipClaim, OwnershipClaimStatus, OwnershipHistory,
    Role, User, VerifStatus, Warkop, AdminAuditLog, Notification,
)
from ..schemas import (
    AdminAuditLogPage, AdminAuditLogOut, AdminDashboardStatsOut, AdminUserOut, AdminWarkopOut,
    MenuItemOut, MenuItemPage, MenuPriceHistoryOut, NotificationMarkRead, NotificationOut,
    NotificationPage, OwnershipClaimCreate, OwnershipClaimOut, OwnershipClaimPage,
    OwnershipClaimReview, OwnershipHistoryOut, OwnershipHistoryPage, UserPage, UserRoleIn,
    UserStatusIn, UserWarkopOut, VerifyIn, WarkopCreate, WarkopOut, WarkopUpdate,
)
from ..services import serialize

router = APIRouter(prefix="/api/admin", tags=["Admin Management"], dependencies=[Depends(require_admin)])


def _log_audit(db: Session, user: User, action: str, entity_type: str, entity_id: int | None,
               old_values: dict | None, new_values: dict | None, description: str, request: Request | None = None):
    """Helper untuk mencatat audit log."""
    import json
    log = AdminAuditLog(
        user_id=user.id,
        user_role=user.role.value,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_values=json.dumps(old_values) if old_values else None,
        new_values=json.dumps(new_values) if new_values else None,
        description=description,
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent") if request else None,
    )
    db.add(log)


def _create_notification(db: Session, user_id: int, title: str, message: str,
                         type: str = "info", reference_type: str | None = None, reference_id: int | None = None):
    """Helper untuk membuat notifikasi."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type,
        reference_type=reference_type,
        reference_id=reference_id,
    )
    db.add(notif)


# ---------- Dashboard Overview ----------
@router.get("/dashboard/stats", response_model=AdminDashboardStatsOut, summary="Statistik dashboard admin")
def dashboard_stats(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Statistik ringkasan untuk dashboard admin."""
    total_warkop = db.scalar(select(func.count()).select_from(Warkop))
    manual_warkop = db.scalar(select(func.count()).select_from(Warkop).where(Warkop.sumber == "manual"))
    osm_warkop = db.scalar(select(func.count()).select_from(Warkop).where(Warkop.sumber == "osm"))
    verified_warkop = db.scalar(select(func.count()).select_from(Warkop).where(Warkop.status_verifikasi == VerifStatus.approved))
    unverified_warkop = db.scalar(select(func.count()).select_from(Warkop).where(Warkop.status_verifikasi != VerifStatus.approved))
    total_users = db.scalar(select(func.count()).select_from(User).where(User.role == Role.user))
    total_merchants = db.scalar(select(func.count()).select_from(User).where(User.role == Role.merchant))
    
    pending_claims = db.scalar(select(func.count()).select_from(OwnershipClaim).where(OwnershipClaim.status == OwnershipClaimStatus.pending))
    approved_claims = db.scalar(select(func.count()).select_from(OwnershipClaim).where(OwnershipClaim.status == OwnershipClaimStatus.approved))
    rejected_claims = db.scalar(select(func.count()).select_from(OwnershipClaim).where(OwnershipClaim.status == OwnershipClaimStatus.rejected))
    
    total_menu_items = db.scalar(select(func.count()).select_from(MenuItem))
    
    # Import stats
    from ..models import OsmImportLog, OsmImportStatus
    recent_imports = db.scalar(select(func.count()).select_from(OsmImportLog).where(OsmImportLog.status == OsmImportStatus.imported))
    failed_imports = db.scalar(select(func.count()).select_from(OsmImportLog).where(OsmImportLog.status == OsmImportStatus.failed))

    return AdminDashboardStatsOut(
        total_warkop=total_warkop or 0,
        manual_warkop=manual_warkop or 0,
        osm_warkop=osm_warkop or 0,
        verified_warkop=verified_warkop or 0,
        unverified_warkop=unverified_warkop or 0,
        total_users=total_users or 0,
        total_merchants=total_merchants or 0,
        pending_claims=pending_claims or 0,
        approved_claims=approved_claims or 0,
        rejected_claims=rejected_claims or 0,
        total_menu_items=total_menu_items or 0,
        recent_imports=recent_imports or 0,
        failed_imports=failed_imports or 0,
    )


# ---------- Warkop Management (Full CRUD for Admin) ----------
@router.get("/warkop/all", response_model=list[AdminWarkopOut], summary="Semua warkop (admin)")
def list_all_warkop(
    status: str | None = Query(None, description="Filter by verification status"),
    source: str | None = Query(None, description="Filter by source: manual, osm"),
    has_owner: bool | None = Query(None, description="Filter by ownership"),
    q: str | None = Query(None, max_length=100, description="Search query"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    stmt = select(Warkop).options(selectinload(Warkop.fasilitas)).order_by(Warkop.created_at.desc())
    
    if status:
        stmt = stmt.where(Warkop.status_verifikasi == VerifStatus(status))
    if source:
        stmt = stmt.where(Warkop.sumber == source)
    if has_owner is not None:
        if has_owner:
            stmt = stmt.where(Warkop.owner_id.is_not(None))
        else:
            stmt = stmt.where(Warkop.owner_id.is_(None))
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Warkop.nama).like(like),
                func.lower(Warkop.alamat).like(like),
                func.lower(Warkop.area).like(like),
            )
        )
    
    stmt = stmt.offset(offset).limit(limit)
    rows = db.scalars(stmt).all()
    owner_ids = {w.owner_id for w in rows if w.owner_id}
    owners = {}
    if owner_ids:
        owners = {u.id: u for u in db.scalars(select(User).where(User.id.in_(owner_ids))).all()}
    return [
        AdminWarkopOut(
            **serialize(w),
            owner_id=w.owner_id,
            owner_nama=owners[w.owner_id].name if w.owner_id in owners else None,
        )
        for w in rows
    ]


@router.post("/warkop", response_model=WarkopOut, status_code=201, summary="Buat warkop manual (admin)")
def create_warkop_admin(
    body: WarkopCreate,  # Using existing schema but without owner restriction
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    request: Request = None,
):
    from ..models import Facility
    data = body.model_dump(exclude={"fasilitas"})
    w = Warkop(**data, owner_id=None, status_verifikasi=VerifStatus.approved, sumber="admin")
    w.fasilitas = db.scalars(select(Facility).where(Facility.slug.in_(body.fasilitas))).all() if body.fasilitas else []
    db.add(w)
    db.flush()
    _log_audit(db, admin, "create_warkop", "warkop", w.id, None, {"nama": w.nama, "sumber": "admin"}, 
               f"Admin {admin.name} membuat warkop manual: {w.nama}", request)
    db.commit()
    return serialize(w)


@router.put("/warkop/{warkop_id}", response_model=WarkopOut, summary="Update warkop (admin)")
def update_warkop_admin(
    warkop_id: int,
    body: WarkopUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    from ..models import Facility
    old_values = {"nama": w.nama, "deskripsi": w.deskripsi, "alamat": w.alamat, 
                  "latitude": w.latitude, "longitude": w.longitude, "harga_min": w.harga_min, 
                  "harga_max": w.harga_max, "jam_buka": w.jam_buka, "jam_tutup": w.jam_tutup}
    
    data = body.model_dump(exclude_unset=True)
    if "harga_min" in data or "harga_max" in data:
        raise HTTPException(
            422, "Harga hanya boleh diisi pemilik warkop lewat dashboard /kelola (API /api/merchant/warkop/{id})"
        )
    slugs = data.pop("fasilitas", None)
    for k, v in data.items():
        if v is None and k in {"nama", "kota", "alamat", "latitude", "longitude", "jam_buka", "jam_tutup",
                               "buka_24_jam", "harga_min", "harga_max"}:
            continue
        setattr(w, k, v)
    if w.harga_max < w.harga_min:
        raise HTTPException(422, "harga_max tidak boleh lebih kecil dari harga_min")
    if slugs is not None:
        w.fasilitas = db.scalars(select(Facility).where(Facility.slug.in_(slugs))).all()
    
    new_values = {"nama": w.nama, "deskripsi": w.deskripsi, "alamat": w.alamat,
                  "latitude": w.latitude, "longitude": w.longitude, "harga_min": w.harga_min,
                  "harga_max": w.harga_max, "jam_buka": w.jam_buka, "jam_tutup": w.jam_tutup}
    
    _log_audit(db, admin, "update_warkop", "warkop", w.id, old_values, new_values,
               f"Admin {admin.name} memperbarui warkop: {w.nama}", request)
    db.commit()
    return serialize(w)


@router.put("/warkop/{warkop_id}/archive", response_model=WarkopOut, summary="Arsipkan warkop (admin)")
def archive_warkop(
    warkop_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    old_status = w.status_verifikasi
    w.status_verifikasi = VerifStatus.rejected
    _log_audit(db, admin, "archive_warkop", "warkop", w.id, 
               {"status_verifikasi": old_status.value}, {"status_verifikasi": "rejected"},
               f"Admin {admin.name} mengarsipkan warkop: {w.nama}", request)
    db.commit()
    return serialize(w)


@router.put("/warkop/{warkop_id}/restore", response_model=WarkopOut, summary="Pulihkan warkop (admin)")
def restore_warkop(
    warkop_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    old_status = w.status_verifikasi
    w.status_verifikasi = VerifStatus.approved
    _log_audit(db, admin, "restore_warkop", "warkop", w.id,
               {"status_verifikasi": old_status.value}, {"status_verifikasi": "approved"},
               f"Admin {admin.name} memulihkan warkop: {w.nama}", request)
    db.commit()
    return serialize(w)


# ---------- Menu & Price Management ----------
@router.get("/warkop/{warkop_id}/menu", response_model=MenuItemPage, summary="Daftar menu item warkop (admin)")
def list_menu_items(
    warkop_id: int,
    is_active: bool | None = Query(None),
    kategori: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    stmt = select(MenuItem).where(MenuItem.warkop_id == warkop_id).order_by(MenuItem.urutan, MenuItem.id)
    if is_active is not None:
        stmt = stmt.where(MenuItem.is_active == is_active)
    if kategori:
        stmt = stmt.where(MenuItem.kategori == kategori)
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.offset(offset).limit(limit)).all()
    return MenuItemPage(total=total or 0, items=items)


# Catatan: Super Admin/Admin hanya boleh MELIHAT menu (audit & moderasi).
# Penambahan/ubah/hapus item menu beserta harga adalah wewenang pemilik warkop
# lewat endpoint /api/merchant/warkop/{id}/menu-items.

@router.get("/warkop/{warkop_id}/menu/{menu_id}/price-history", response_model=list[MenuPriceHistoryOut], summary="Riwayat harga menu")
def get_menu_price_history(
    warkop_id: int,
    menu_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    item = db.get(MenuItem, menu_id)
    if not item or item.warkop_id != warkop_id:
        raise HTTPException(404, "Menu item tidak ditemukan")
    
    history = db.scalars(
        select(MenuPriceHistory)
        .where(MenuPriceHistory.menu_item_id == menu_id)
        .options(selectinload(MenuPriceHistory.changer))
        .order_by(MenuPriceHistory.created_at.desc())
    ).all()
    return history


# ---------- Ownership Claims (Super Admin) ----------
@router.get("/ownership-claims", response_model=OwnershipClaimPage, summary="Daftar klaim kepemilikan (super admin)")
def list_ownership_claims(
    status: str | None = Query(None),
    warkop_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
):
    stmt = select(OwnershipClaim).options(
        selectinload(OwnershipClaim.warkop),
        selectinload(OwnershipClaim.user),
        selectinload(OwnershipClaim.reviewer)
    ).order_by(OwnershipClaim.created_at.desc())
    
    if status:
        stmt = stmt.where(OwnershipClaim.status == OwnershipClaimStatus(status))
    if warkop_id:
        stmt = stmt.where(OwnershipClaim.warkop_id == warkop_id)
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    claims = db.scalars(stmt.offset(offset).limit(limit)).all()
    
    items = []
    for c in claims:
        items.append(OwnershipClaimOut(
            id=c.id,
            warkop_id=c.warkop_id,
            warkop_nama=c.warkop.nama if c.warkop else None,
            user_id=c.user_id,
            user_nama=c.user.name if c.user else None,
            user_email=c.user.email if c.user else None,
            status=c.status.value,
            nama_lengkap=c.nama_lengkap,
            nomor_telepon=c.nomor_telepon,
            alamat_bisnis=c.alamat_bisnis,
            hubungan_bisnis=c.hubungan_bisnis,
            bukti_kepemilikan=eval(c.bukti_kepemilikan) if c.bukti_kepemilikan else [],
            catatan_tambahan=c.catatan_tambahan,
            reviewed_by=c.reviewed_by,
            reviewer_nama=c.reviewer.name if c.reviewer else None,
            reviewed_at=c.reviewed_at,
            alasan_penolakan=c.alasan_penolakan,
            catatan_admin=c.catatan_admin,
            created_at=c.created_at,
            updated_at=c.updated_at,
        ))
    
    return OwnershipClaimPage(total=total or 0, items=items)


@router.put("/ownership-claims/{claim_id}/review", response_model=OwnershipClaimOut, summary="Review klaim (super admin)")
def review_ownership_claim(
    claim_id: int,
    body: OwnershipClaimReview,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    claim = db.get(OwnershipClaim, claim_id)
    if not claim:
        raise HTTPException(404, "Klaim tidak ditemukan")
    
    if claim.status not in [OwnershipClaimStatus.pending, OwnershipClaimStatus.under_review]:
        raise HTTPException(422, "Klaim sudah diproses")
    
    w = db.get(Warkop, claim.warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    old_status = claim.status
    
    if body.action == "approve":
        # Check if another merchant already owns this warkop
        if w.owner_id and w.owner_id != claim.user_id:
            existing_owner = db.get(User, w.owner_id)
            if existing_owner and existing_owner.role == Role.merchant:
                raise HTTPException(409, f"Warkop sudah dimiliki merchant lain: {existing_owner.name}")
        
        claim.status = OwnershipClaimStatus.approved
        claim.reviewed_by = admin.id
        claim.reviewed_at = datetime.now(timezone.utc)
        claim.catatan_admin = body.catatan_admin
        
        # Update warkop ownership
        previous_owner_id = w.owner_id
        w.owner_id = claim.user_id
        
        # Record ownership history
        history = OwnershipHistory(
            warkop_id=w.id,
            previous_owner_id=previous_owner_id,
            new_owner_id=claim.user_id,
            changed_by=admin.id,
            alasan=f"Klaim kepemilikan disetujui oleh Super Admin {admin.name}",
            approved_by=admin.id,
        )
        db.add(history)
        
        _create_notification(db, claim.user_id, "Klaim Disetujui",
                             f"Klaim kepemilikan Anda untuk '{w.nama}' telah disetujui.",
                             "success", "ownership_claim", claim.id)
        
    elif body.action == "reject":
        claim.status = OwnershipClaimStatus.rejected
        claim.reviewed_by = admin.id
        claim.reviewed_at = datetime.now(timezone.utc)
        claim.alasan_penolakan = body.alasan_penolakan or "Tidak memenuhi syarat"
        claim.catatan_admin = body.catatan_admin
        
        _create_notification(db, claim.user_id, "Klaim Ditolak",
                             f"Klaim kepemilikan untuk '{w.nama}' ditolak: {claim.alasan_penolakan}",
                             "error", "ownership_claim", claim.id)
        
    elif body.action == "request_more_info":
        claim.status = OwnershipClaimStatus.under_review
        claim.reviewed_by = admin.id
        claim.reviewed_at = datetime.now(timezone.utc)
        claim.catatan_admin = body.catatan_admin or "Butuh informasi tambahan"
        
        _create_notification(db, claim.user_id, "Klaim Butuh Info Tambahan",
                             f"Super Admin meminta info tambahan untuk klaim '{w.nama}'",
                             "warning", "ownership_claim", claim.id)
    
    _log_audit(db, admin, f"ownership_claim_{body.action}", "ownership_claim", claim.id,
               {"status": old_status.value}, {"status": claim.status.value},
               f"Super Admin {admin.name} {body.action} klaim kepemilikan untuk '{w.nama}'", request)
    
    db.commit()
    
    # Return properly formatted response
    import json
    bukti = eval(claim.bukti_kepemilikan) if claim.bukti_kepemilikan else []
    reviewer = db.get(User, claim.reviewed_by) if claim.reviewed_by else None
    return OwnershipClaimOut(
        id=claim.id,
        warkop_id=claim.warkop_id,
        warkop_nama=w.nama if w else None,
        user_id=claim.user_id,
        user_nama=claim.user.name if claim.user else None,
        user_email=claim.user.email if claim.user else None,
        status=claim.status.value,
        nama_lengkap=claim.nama_lengkap,
        nomor_telepon=claim.nomor_telepon,
        alamat_bisnis=claim.alamat_bisnis,
        hubungan_bisnis=claim.hubungan_bisnis,
        bukti_kepemilikan=bukti,
        catatan_tambahan=claim.catatan_tambahan,
        reviewed_by=claim.reviewed_by,
        reviewer_nama=reviewer.name if reviewer else None,
        reviewed_at=claim.reviewed_at,
        alasan_penolakan=claim.alasan_penolakan,
        catatan_admin=claim.catatan_admin,
        created_at=claim.created_at,
        updated_at=claim.updated_at,
    )


# ---------- Ownership History ----------
@router.get("/warkop/{warkop_id}/ownership-history", response_model=OwnershipHistoryPage, summary="Riwayat kepemilikan warkop")
def get_ownership_history(
    warkop_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    history = db.scalars(
        select(OwnershipHistory)
        .where(OwnershipHistory.warkop_id == warkop_id)
        .options(
            selectinload(OwnershipHistory.previous_owner),
            selectinload(OwnershipHistory.new_owner),
            selectinload(OwnershipHistory.changer),
            selectinload(OwnershipHistory.approver)
        )
        .order_by(OwnershipHistory.created_at.desc())
    ).all()
    
    total = len(history)
    items = [
        OwnershipHistoryOut(
            id=h.id,
            warkop_id=h.warkop_id,
            previous_owner_id=h.previous_owner_id,
            previous_owner_nama=h.previous_owner.name if h.previous_owner else None,
            new_owner_id=h.new_owner_id,
            new_owner_nama=h.new_owner.name if h.new_owner else None,
            changed_by=h.changed_by,
            changer_nama=h.changer.name if h.changer else None,
            approver_id=h.approved_by,
            approver_nama=h.approver.name if h.approver else None,
            alasan=h.alasan,
            created_at=h.created_at,
        )
        for h in history
    ]
    
    return OwnershipHistoryPage(total=total, items=items)


# ---------- Ownership Transfer & Disputes (Super Admin) ----------
@router.post("/ownership/transfer", summary="Transfer kepemilikan (super admin)")
def transfer_ownership(
    warkop_id: int = Query(ge=1),
    new_owner_id: int = Query(ge=1),
    alasan: str = Query(min_length=10, max_length=500),
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    new_owner = db.get(User, new_owner_id)
    if not new_owner or new_owner.role != Role.merchant:
        raise HTTPException(422, "Pengguna bukan merchant yang valid")
    
    if w.owner_id == new_owner_id:
        raise HTTPException(422, "Merchant sudah memiliki warkop ini")
    
    previous_owner_id = w.owner_id
    previous_owner = db.get(User, previous_owner_id) if previous_owner_id else None
    
    # Create ownership history
    history = OwnershipHistory(
        warkop_id=w.id,
        previous_owner_id=previous_owner_id,
        new_owner_id=new_owner_id,
        changed_by=admin.id,
        alasan=f"Transfer kepemilikan oleh Super Admin {admin.name}: {alasan}",
        approved_by=admin.id,
    )
    db.add(history)
    
    # Update ownership
    w.owner_id = new_owner_id
    
    # Notify affected parties
    if previous_owner:
        _create_notification(db, previous_owner.id, "Kepemilikan Ditarik",
                             f"Kepemilikan '{w.nama}' ditarik oleh Super Admin: {alasan}",
                             "warning", "warkop", w.id)
    
    _create_notification(db, new_owner_id, "Kepemilikan Baru",
                         f"Anda mendapat kepemilikan '{w.nama}' melalui transfer oleh Super Admin.",
                         "success", "warkop", w.id)
    
    _log_audit(db, admin, "transfer_ownership", "warkop", w.id,
               {"owner_id": previous_owner_id}, {"owner_id": new_owner_id},
               f"Super Admin {admin.name} mentransfer kepemilikan '{w.nama}' ke {new_owner.name}: {alasan}", request)
    
    db.commit()
    return {"message": "Kepemilikan berhasil ditransfer", "warkop_id": w.id, "new_owner_id": new_owner_id}


@router.post("/ownership/dispute", summary="Ajukan sengketa kepemilikan (super admin)")
def raise_ownership_dispute(
    warkop_id: int = Query(ge=1),
    claimant_user_id: int = Query(ge=1, description="User yang mengklaim kepemilikan"),
    alasan: str = Query(min_length=10, max_length=500),
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    claimant = db.get(User, claimant_user_id)
    if not claimant:
        raise HTTPException(422, "User tidak ditemukan")
    
    # Check if there's an existing owner
    if not w.owner_id:
        raise HTTPException(422, "Warkop belum memiliki pemilik untuk disengketakan")
    
    current_owner = db.get(User, w.owner_id)
    
    # Create a disputed claim
    claim = OwnershipClaim(
        warkop_id=w.id,
        user_id=claimant_user_id,
        status=OwnershipClaimStatus.disputed,
        nama_lengkap=claimant.name,
        nomor_telepon="",
        alamat_bisnis="",
        hubungan_bisnis="dispute",
        catatan_tambahan=f"Sengketa diajukan oleh Super Admin {admin.name}: {alasan}",
    )
    db.add(claim)
    db.flush()
    
    _create_notification(db, w.owner_id, "Sengketa Kepemilikan",
                         f"Sengketa kepemilikan untuk '{w.nama}' diajukan oleh {claimant.name}: {alasan}",
                         "warning", "ownership_claim", claim.id)
    
    _create_notification(db, claimant_user_id, "Sengketa Diajukan",
                         f"Super Admin telah mengajukan sengketa kepemilikan untuk '{w.nama}' atas nama Anda.",
                         "info", "ownership_claim", claim.id)
    
    _log_audit(db, admin, "raise_dispute", "ownership_claim", claim.id, None,
               {"warkop_id": w.id, "claimant_id": claimant_user_id, "alasan": alasan},
               f"Super Admin {admin.name} mengajukan sengketa kepemilikan untuk '{w.nama}'", request)
    
    db.commit()
    return {"message": "Sengketa kepemilikan diajukan", "claim_id": claim.id}


# ---------- Manajemen Pengguna ----------
def _admin_user_out(u: User, jumlah_warkop: int, warkops: list[Warkop] | None = None) -> AdminUserOut:
    return AdminUserOut(
        id=u.id,
        name=u.name,
        email=u.email,
        role=u.role.value,
        is_active=u.is_active,
        created_at=u.created_at,
        jumlah_warkop=jumlah_warkop,
        warkops=[
            UserWarkopOut(id=w.id, nama=w.nama, kota=w.kota, status_verifikasi=w.status_verifikasi.value)
            for w in (warkops or [])
        ],
    )


def _jumlah_warkop(db: Session, user_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Warkop).where(Warkop.owner_id == user_id)) or 0


def _warkop_owned_by(db: Session, user_id: int) -> list[Warkop]:
    return list(db.scalars(select(Warkop).where(Warkop.owner_id == user_id).order_by(Warkop.nama)).all())


@router.get("/users", response_model=UserPage, summary="Daftar pengguna (admin)")
def list_users(
    q: str | None = Query(None, max_length=100, description="Cari nama atau email"),
    role: Literal["user", "merchant", "admin", "super_admin"] | None = Query(None),
    is_active: bool | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    stmt = select(User).order_by(User.created_at.desc())
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(User.name).like(like), func.lower(User.email).like(like)))
    if role:
        stmt = stmt.where(User.role == Role(role))
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.offset(offset).limit(limit)).all()

    ids = [u.id for u in rows]
    counts: dict[int, int] = {}
    owned: dict[int, list[Warkop]] = {}
    if ids:
        counts = dict(
            db.execute(
                select(Warkop.owner_id, func.count())
                .where(Warkop.owner_id.in_(ids))
                .group_by(Warkop.owner_id)
            ).all()
        )
        for w in db.scalars(
            select(Warkop).where(Warkop.owner_id.in_(ids)).order_by(Warkop.nama)
        ).all():
            owned.setdefault(w.owner_id, []).append(w)
    return UserPage(
        total=total,
        items=[_admin_user_out(u, counts.get(u.id, 0), owned.get(u.id, [])) for u in rows],
    )


@router.put("/users/{user_id}/role", response_model=AdminUserOut, summary="Ubah peran pengguna (super admin)")
def set_user_role(
    user_id: int,
    body: UserRoleIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if u.role == Role.super_admin:
        raise HTTPException(422, "Peran Super Admin tidak bisa diubah dari sini")
    if u.id == admin.id:
        raise HTTPException(422, "Tidak bisa mengubah peran akun sendiri")

    old_role = u.role.value
    if old_role != body.role:
        u.role = Role(body.role)
        label = {"user": "Pengguna", "merchant": "Merchant", "admin": "Admin"}[body.role]
        _create_notification(
            db, u.id, "Peran Akun Diperbarui",
            f"Peran akun Anda diubah menjadi {label} oleh Super Admin {admin.name}.",
            "info", "user", u.id,
        )
        _log_audit(
            db, admin, "update_user_role", "user", u.id,
            {"role": old_role}, {"role": body.role},
            f"Super Admin {admin.name} mengubah peran {u.name} dari {old_role} menjadi {body.role}",
            request,
        )
        db.commit()
    return _admin_user_out(u, _jumlah_warkop(db, u.id), _warkop_owned_by(db, u.id))


@router.put("/users/{user_id}/status", response_model=AdminUserOut, summary="Aktif/nonaktifkan pengguna (super admin)")
def set_user_status(
    user_id: int,
    body: UserStatusIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if u.role == Role.super_admin:
        raise HTTPException(422, "Akun Super Admin tidak bisa dinonaktifkan")
    if u.id == admin.id:
        raise HTTPException(422, "Tidak bisa menonaktifkan akun sendiri")

    if u.is_active != body.is_active:
        u.is_active = body.is_active
        _log_audit(
            db, admin, "activate_user" if body.is_active else "deactivate_user", "user", u.id,
            {"is_active": not body.is_active}, {"is_active": body.is_active},
            f"Super Admin {admin.name} {'mengaktifkan' if body.is_active else 'menonaktifkan'} akun {u.name}",
            request,
        )
        db.commit()
    return _admin_user_out(u, _jumlah_warkop(db, u.id), _warkop_owned_by(db, u.id))


@router.put("/users/{user_id}/warkop/{warkop_id}", response_model=AdminWarkopOut, summary="Tetapkan warkop ke pengguna (super admin)")
def assign_warkop_to_user(
    user_id: int,
    warkop_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if u.role == Role.user:
        raise HTTPException(422, "Ubah peran pengguna menjadi merchant terlebih dahulu")
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    if w.owner_id == user_id:
        raise HTTPException(422, "Pengguna sudah memiliki warkop ini")

    previous_owner_id = w.owner_id
    previous_owner = db.get(User, previous_owner_id) if previous_owner_id else None
    w.owner_id = user_id

    db.add(OwnershipHistory(
        warkop_id=w.id,
        previous_owner_id=previous_owner_id,
        new_owner_id=user_id,
        changed_by=admin.id,
        alasan=f"Penetapan pemilik oleh Super Admin {admin.name}",
        approved_by=admin.id,
    ))
    if previous_owner:
        _create_notification(
            db, previous_owner.id, "Kepemilikan Warkop Dipindahkan",
            f"Kepemilikan '{w.nama}' dipindahkan oleh Super Admin {admin.name}.",
            "warning", "warkop", w.id,
        )
    _create_notification(
        db, user_id, "Kepemilikan Warkop Ditetapkan",
        f"Super Admin {admin.name} menetapkan Anda sebagai pemilik '{w.nama}'.",
        "success", "warkop", w.id,
    )
    _log_audit(
        db, admin, "assign_warkop", "warkop", w.id,
        {"owner_id": previous_owner_id}, {"owner_id": user_id},
        f"Super Admin {admin.name} menetapkan '{w.nama}' kepada {u.name}", request,
    )
    db.commit()
    return AdminWarkopOut(**serialize(w), owner_id=u.id, owner_nama=u.name)


@router.delete("/warkop/{warkop_id}/owner", response_model=AdminWarkopOut, summary="Lepas kepemilikan warkop (super admin)")
def unassign_warkop_owner(
    warkop_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
    request: Request = None,
):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    if not w.owner_id:
        raise HTTPException(422, "Warkop ini belum memiliki pemilik")

    previous_owner_id = w.owner_id
    previous_owner = db.get(User, previous_owner_id)
    w.owner_id = None
    db.add(OwnershipHistory(
        warkop_id=w.id,
        previous_owner_id=previous_owner_id,
        new_owner_id=None,
        changed_by=admin.id,
        alasan=f"Kepemilikan dilepas oleh Super Admin {admin.name}",
        approved_by=admin.id,
    ))
    if previous_owner:
        _create_notification(
            db, previous_owner.id, "Kepemilikan Warkop Dilepas",
            f"Kepemilikan '{w.nama}' dilepas oleh Super Admin {admin.name}.",
            "warning", "warkop", w.id,
        )
    _log_audit(
        db, admin, "unassign_warkop", "warkop", w.id,
        {"owner_id": previous_owner_id}, {"owner_id": None},
        f"Super Admin {admin.name} melepas kepemilikan '{w.nama}'", request,
    )
    db.commit()
    return AdminWarkopOut(**serialize(w), owner_id=None, owner_nama=None)


# ---------- Audit Logs ----------
@router.get("/audit-logs", response_model=AdminAuditLogPage, summary="Log audit administratif (super admin)")
def get_audit_logs(
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    user_id: int | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
):
    stmt = select(AdminAuditLog).options(selectinload(AdminAuditLog.user)).order_by(AdminAuditLog.created_at.desc())
    
    if action:
        stmt = stmt.where(AdminAuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        stmt = stmt.where(AdminAuditLog.entity_type == entity_type)
    if user_id:
        stmt = stmt.where(AdminAuditLog.user_id == user_id)
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    logs = db.scalars(stmt.offset(offset).limit(limit)).all()
    
    items = [
        AdminAuditLogOut(
            id=l.id,
            user_id=l.user_id,
            user_nama=l.user.name if l.user else None,
            user_role=l.user_role,
            action=l.action,
            entity_type=l.entity_type,
            entity_id=l.entity_id,
            old_values=l.old_values,
            new_values=l.new_values,
            description=l.description,
            ip_address=l.ip_address,
            user_agent=l.user_agent,
            created_at=l.created_at,
        )
        for l in logs
    ]
    
    return AdminAuditLogPage(total=total or 0, items=items)


# ---------- Notifications ----------
@router.get("/notifications", response_model=NotificationPage, summary="Notifikasi pengguna")
def get_notifications(
    is_read: bool | None = Query(None),
    type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc())
    if is_read is not None:
        stmt = stmt.where(Notification.is_read == is_read)
    if type:
        stmt = stmt.where(Notification.type == type)
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.offset(offset).limit(limit)).all()
    return NotificationPage(total=total or 0, items=items)


@router.post("/notifications/mark-read", summary="Tandai notifikasi dibaca")
def mark_notifications_read(
    body: NotificationMarkRead,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notifications = db.scalars(
        select(Notification).where(Notification.id.in_(body.notification_ids), Notification.user_id == user.id)
    ).all()
    
    for n in notifications:
        n.is_read = True
        n.read_at = datetime.now(timezone.utc)
    
    db.commit()
    return {"message": f"{len(notifications)} notifikasi ditandai dibaca"}


# Need to import get_current_user for notifications
from ..deps import get_current_user