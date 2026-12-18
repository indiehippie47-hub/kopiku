import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import require_merchant
from ..models import (
    Facility, Favorite, MenuImage, MenuItem, MenuPriceHistory, Notification, OwnershipClaim, 
    OwnershipClaimStatus, Role, User, VerifStatus, Warkop,
)
from ..schemas import (MenuImageOut, MenuItemCreate, MenuItemOut, MenuItemUpdate, MenuPriceHistoryOut,
                       OwnershipClaimCreate, OwnershipClaimOut,
                       ReservasiSettingIn, StatsOut, WarkopCreate, WarkopOut, WarkopUpdate)
from ..services import serialize
from ..uploads import delete_file, save_image

router = APIRouter(prefix="/api/merchant", tags=["Merchant"])


def _facilities(db: Session, slugs: list[str]) -> list[Facility]:
    slugs = sorted({s.strip().lower() for s in slugs})
    found = db.scalars(select(Facility).where(Facility.slug.in_(slugs))).all() if slugs else []
    missing = set(slugs) - {f.slug for f in found}
    if missing:
        raise HTTPException(422, f"Fasilitas tidak dikenal: {', '.join(sorted(missing))}")
    return list(found)


def _own(db: Session, warkop_id: int, user: User) -> Warkop:
    w = db.scalar(select(Warkop).where(Warkop.id == warkop_id).options(selectinload(Warkop.fasilitas)))
    if not w or (user.role != Role.admin and w.owner_id != user.id):
        raise HTTPException(404, "Warkop tidak ditemukan")  # 404 agar tidak membocorkan keberadaan
    return w


def _create_notification(db: Session, user_id: int, title: str, message: str,
                         type: str = "info", reference_type: str | None = None, reference_id: int | None = None):
    """Helper untuk membuat notifikasi."""
    from ..models import Notification
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type,
        reference_type=reference_type,
        reference_id=reference_id,
    )
    db.add(notif)


@router.get("/warkop", response_model=list[WarkopOut])
def my_warkop(user: User = Depends(require_merchant), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Warkop).where(Warkop.owner_id == user.id).options(selectinload(Warkop.fasilitas))
        .order_by(Warkop.created_at.desc())
    ).all()
    return [serialize(w) for w in rows]


@router.get("/available-warkop", response_model=list[WarkopOut])
def available_warkop(
    q: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_merchant),
    db: Session = Depends(get_db),
):
    """Tempat yang bisa diklaim: belum bertuan atau hanya dikelola admin (mis. hasil impor OSM)."""
    merchant_owned = (
        select(Warkop.id)
        .join(User, Warkop.owner_id == User.id)
        .where(User.role == Role.merchant)
    )
    stmt = (
        select(Warkop)
        .where(
            Warkop.status_verifikasi == VerifStatus.approved,
            or_(Warkop.owner_id.is_(None), Warkop.id.not_in(merchant_owned)),
        )
        .options(selectinload(Warkop.fasilitas))
        .order_by(Warkop.nama)
    )
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Warkop.nama).like(like),
                func.lower(Warkop.alamat).like(like),
                func.lower(Warkop.kota).like(like),
            )
        )
    rows = db.scalars(stmt.limit(limit)).all()
    return [serialize(w) for w in rows]


@router.post("/warkop", response_model=WarkopOut, status_code=201)
def create_warkop(body: WarkopCreate, user: User = Depends(require_merchant), db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"fasilitas"})
    w = Warkop(**data, owner_id=user.id, status_verifikasi=VerifStatus.pending)
    w.fasilitas = _facilities(db, body.fasilitas)
    db.add(w)
    db.commit()
    return serialize(w)


@router.put("/warkop/{warkop_id}", response_model=WarkopOut)
def update_warkop(
    warkop_id: int, body: WarkopUpdate, user: User = Depends(require_merchant), db: Session = Depends(get_db)
):
    w = _own(db, warkop_id, user)
    data = body.model_dump(exclude_unset=True)
    slugs = data.pop("fasilitas", None)
    for k, v in data.items():
        if v is None and k in {"nama", "kota", "alamat", "latitude", "longitude", "jam_buka", "jam_tutup",
                               "buka_24_jam", "harga_min", "harga_max"}:
            continue  # kolom wajib tidak boleh dikosongkan
        setattr(w, k, v)
    if w.harga_max < w.harga_min:
        raise HTTPException(422, "harga_max tidak boleh lebih kecil dari harga_min")
    if slugs is not None:
        w.fasilitas = _facilities(db, slugs)
    # Harga adalah data operasional milik pemilik warkop: mengubahnya tidak perlu
    # menunggu verifikasi ulang, agar tempat tidak hilang dari publik setiap kali harga diubah.
    if user.role != Role.admin and (slugs is not None or set(data) - {"harga_min", "harga_max"}):
        w.status_verifikasi = VerifStatus.pending  # perubahan lain oleh merchant perlu diverifikasi ulang
    db.commit()
    return serialize(w)


@router.get("/warkop/{warkop_id}/stats", response_model=StatsOut)
def stats(warkop_id: int, user: User = Depends(require_merchant), db: Session = Depends(get_db)):
    w = _own(db, warkop_id, user)
    favs = db.scalar(select(func.count()).select_from(Favorite).where(Favorite.warkop_id == w.id)) or 0
    return {"views": w.views, "rating": w.rating_avg, "jumlah_ulasan": w.rating_count, "jumlah_favorit": favs}


# ---------- menu (gambar), foto sampul, pengaturan reservasi ----------
MAX_MENU = 10


@router.put("/warkop/{warkop_id}/reservasi", response_model=WarkopOut)
def set_reservasi(warkop_id: int, body: ReservasiSettingIn, user: User = Depends(require_merchant),
                  db: Session = Depends(get_db)):
    # Pengaturan operasional: tidak mereset status verifikasi (bukan data publik yang perlu diverifikasi).
    w = _own(db, warkop_id, user)
    w.terima_reservasi, w.jumlah_meja = body.terima_reservasi, body.jumlah_meja
    db.commit()
    return serialize(w)


@router.get("/warkop/{warkop_id}/menu", response_model=list[MenuImageOut])
def my_menu(warkop_id: int, user: User = Depends(require_merchant), db: Session = Depends(get_db)):
    _own(db, warkop_id, user)
    return db.scalars(select(MenuImage).where(MenuImage.warkop_id == warkop_id).order_by(MenuImage.id)).all()


@router.post("/warkop/{warkop_id}/menu", response_model=MenuImageOut, status_code=201)
def upload_menu(
    warkop_id: int, file: UploadFile = File(...), caption: str = Form("", max_length=100),
    user: User = Depends(require_merchant), db: Session = Depends(get_db),
):
    _own(db, warkop_id, user)
    n = db.scalar(select(func.count()).select_from(MenuImage).where(MenuImage.warkop_id == warkop_id)) or 0
    if n >= MAX_MENU:
        raise HTTPException(409, f"Maksimal {MAX_MENU} gambar menu")
    m = MenuImage(warkop_id=warkop_id, url=save_image(file), caption=caption.strip())
    db.add(m)
    db.commit()
    return m


@router.delete("/warkop/{warkop_id}/menu/{menu_id}", status_code=204)
def delete_menu(warkop_id: int, menu_id: int, user: User = Depends(require_merchant),
                db: Session = Depends(get_db)):
    _own(db, warkop_id, user)
    m = db.get(MenuImage, menu_id)
    if not m or m.warkop_id != warkop_id:
        raise HTTPException(404, "Gambar tidak ditemukan")
    url = m.url
    db.delete(m)
    db.commit()
    delete_file(url)


@router.post("/warkop/{warkop_id}/cover", response_model=WarkopOut)
def upload_cover(warkop_id: int, file: UploadFile = File(...), user: User = Depends(require_merchant),
                 db: Session = Depends(get_db)):
    w = _own(db, warkop_id, user)
    old = w.foto_utama
    w.foto_utama = save_image(file)
    db.commit()
    delete_file(old)
    return serialize(w)


# ---------- Menu Items (makanan/minuman dengan harga) ----------
MAX_MENU_ITEMS = 50


@router.get("/warkop/{warkop_id}/menu-items", response_model=list[MenuItemOut])
def my_menu_items(
    warkop_id: int,
    is_active: bool | None = Query(None),
    kategori: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    _own(db, warkop_id, user)
    stmt = select(MenuItem).where(MenuItem.warkop_id == warkop_id).order_by(MenuItem.urutan, MenuItem.id)
    if is_active is not None:
        stmt = stmt.where(MenuItem.is_active == is_active)
    if kategori:
        stmt = stmt.where(MenuItem.kategori == kategori)
    return db.scalars(stmt).all()


@router.post("/warkop/{warkop_id}/menu-items", response_model=MenuItemOut, status_code=201)
def create_menu_item(
    warkop_id: int,
    body: MenuItemCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    w = _own(db, warkop_id, user)
    n = db.scalar(select(func.count()).select_from(MenuItem).where(MenuItem.warkop_id == warkop_id)) or 0
    if n >= MAX_MENU_ITEMS:
        raise HTTPException(409, f"Maksimal {MAX_MENU_ITEMS} item menu")
    
    item = MenuItem(**body.model_dump(), warkop_id=warkop_id, created_by=user.id)
    db.add(item)
    db.commit()
    return item


@router.put("/warkop/{warkop_id}/menu-items/{menu_id}", response_model=MenuItemOut)
def update_menu_item(
    warkop_id: int,
    menu_id: int,
    body: MenuItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    w = _own(db, warkop_id, user)
    item = db.get(MenuItem, menu_id)
    if not item or item.warkop_id != warkop_id:
        raise HTTPException(404, "Menu item tidak ditemukan")
    
    data = body.model_dump(exclude_unset=True)
    
    # Track price changes for history
    if "harga" in data and data["harga"] != item.harga:
        history = MenuPriceHistory(
            menu_item_id=item.id,
            harga_lama=item.harga,
            harga_baru=data["harga"],
            harga_promo_lama=item.harga_promo,
            harga_promo_baru=data.get("harga_promo", item.harga_promo),
            changed_by=user.id,
            change_source="merchant",
            catatan=f"Diubah oleh merchant {user.name}",
        )
        db.add(history)
    elif "harga_promo" in data and data["harga_promo"] != item.harga_promo:
        history = MenuPriceHistory(
            menu_item_id=item.id,
            harga_lama=item.harga,
            harga_baru=item.harga,
            harga_promo_lama=item.harga_promo,
            harga_promo_baru=data["harga_promo"],
            changed_by=user.id,
            change_source="merchant",
            catatan=f"Diubah oleh merchant {user.name}",
        )
        db.add(history)
    
    for k, v in data.items():
        setattr(item, k, v)
    item.updated_by = user.id
    
    db.commit()
    return item


@router.delete("/warkop/{warkop_id}/menu-items/{menu_id}", status_code=204)
def delete_menu_item(
    warkop_id: int,
    menu_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    w = _own(db, warkop_id, user)
    item = db.get(MenuItem, menu_id)
    if not item or item.warkop_id != warkop_id:
        raise HTTPException(404, "Menu item tidak ditemukan")
    db.delete(item)
    db.commit()


@router.get("/warkop/{warkop_id}/menu-items/{menu_id}/price-history", response_model=list[MenuPriceHistoryOut])
def get_menu_item_price_history(
    warkop_id: int,
    menu_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    w = _own(db, warkop_id, user)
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


# ---------- Ownership Claims (Merchant) ----------
@router.post("/ownership-claims", response_model=OwnershipClaimOut, status_code=201)
def submit_ownership_claim(
    body: OwnershipClaimCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    # Check if warkop exists
    w = db.get(Warkop, body.warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    
    # Check if already owned by another verified merchant
    if w.owner_id and w.owner_id != user.id:
        existing_owner = db.get(User, w.owner_id)
        if existing_owner and existing_owner.role == Role.merchant:
            raise HTTPException(409, f"Warkop ini sudah dimiliki oleh merchant lain: {existing_owner.name}")
    
    # Check for existing pending claim by same user
    existing_claim = db.scalar(
        select(OwnershipClaim).where(
            OwnershipClaim.warkop_id == body.warkop_id,
            OwnershipClaim.user_id == user.id,
            OwnershipClaim.status.in_([OwnershipClaimStatus.pending, OwnershipClaimStatus.under_review])
        )
    )
    if existing_claim:
        raise HTTPException(409, "Anda sudah mengajukan klaim untuk warkop ini yang masih diproses")
    
    import json
    claim = OwnershipClaim(
        warkop_id=body.warkop_id,
        user_id=user.id,
        nama_lengkap=body.nama_lengkap.strip(),
        nomor_telepon=body.nomor_telepon.strip(),
        alamat_bisnis=body.alamat_bisnis.strip(),
        hubungan_bisnis=body.hubungan_bisnis.strip(),
        bukti_kepemilikan=json.dumps(body.bukti_kepemilikan) if body.bukti_kepemilikan else None,
        catatan_tambahan=body.catatan_tambahan.strip() if body.catatan_tambahan else None,
    )
    db.add(claim)
    db.flush()
    
    # Notify super admins
    super_admins = db.scalars(select(User).where(User.role == Role.super_admin, User.is_active == True)).all()
    for sa in super_admins:
        _create_notification(db, sa.id, "Klaim Kepemilikan Baru", 
                             f"{user.name} mengajukan klaim kepemilikan untuk '{w.nama}'",
                             "claim_update", "ownership_claim", claim.id)
    
    db.commit()
    
    # Return properly formatted response
    return OwnershipClaimOut(
        id=claim.id,
        warkop_id=claim.warkop_id,
        warkop_nama=w.nama if w else None,
        user_id=claim.user_id,
        user_nama=user.name,
        user_email=user.email,
        status=claim.status.value,
        nama_lengkap=claim.nama_lengkap,
        nomor_telepon=claim.nomor_telepon,
        alamat_bisnis=claim.alamat_bisnis,
        hubungan_bisnis=claim.hubungan_bisnis,
        bukti_kepemilikan=body.bukti_kepemilikan or [],
        catatan_tambahan=claim.catatan_tambahan,
        reviewed_by=claim.reviewed_by,
        reviewer_nama=None,
        reviewed_at=claim.reviewed_at,
        alasan_penolakan=claim.alasan_penolakan,
        catatan_admin=claim.catatan_admin,
        created_at=claim.created_at,
        updated_at=claim.updated_at,
    )


@router.get("/ownership-claims/my", response_model=list[OwnershipClaimOut])
def my_ownership_claims(
    db: Session = Depends(get_db),
    user: User = Depends(require_merchant),
):
    claims = db.scalars(
        select(OwnershipClaim)
        .where(OwnershipClaim.user_id == user.id)
        .options(selectinload(OwnershipClaim.warkop), selectinload(OwnershipClaim.reviewer))
        .order_by(OwnershipClaim.created_at.desc())
    ).all()
    
    return [
        OwnershipClaimOut(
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
        )
        for c in claims
    ]
