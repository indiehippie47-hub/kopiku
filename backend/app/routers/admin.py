from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import require_admin
from ..models import (
    Facility, ReportStatus, Review, ReviewReport, Role, User, VerifStatus, Warkop,
)
from ..schemas import (
    FacilityIn, FacilityOut, ReportOut, ReportResolveIn, UserOut, VerifyIn, WarkopOut,
)
from ..services import recompute_rating, serialize

router = APIRouter(prefix="/api/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


# ---------- verifikasi warkop (F-31) ----------
@router.get("/warkop", response_model=list[WarkopOut])
def list_by_status(
    status: Literal["pending", "approved", "rejected"] = "pending", db: Session = Depends(get_db)
):
    rows = db.scalars(
        select(Warkop).where(Warkop.status_verifikasi == VerifStatus(status))
        .options(selectinload(Warkop.fasilitas)).order_by(Warkop.created_at)
    ).all()
    return [serialize(w) for w in rows]


@router.put("/warkop/{warkop_id}/verify", response_model=WarkopOut)
def verify(warkop_id: int, body: VerifyIn, db: Session = Depends(get_db)):
    w = db.get(Warkop, warkop_id)
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    w.status_verifikasi = VerifStatus(body.status)
    db.commit()
    return serialize(w)


# ---------- moderasi ulasan (F-32) ----------
@router.get("/reports", response_model=list[ReportOut])
def list_reports(
    status: Literal["open", "resolved", "dismissed"] = "open", db: Session = Depends(get_db)
):
    rows = db.execute(
        select(ReviewReport, Review.komentar).join(Review, Review.id == ReviewReport.review_id)
        .where(ReviewReport.status == ReportStatus(status)).order_by(ReviewReport.created_at)
    ).all()
    return [
        {
            "id": rep.id, "review_id": rep.review_id, "review_komentar": komentar,
            "alasan": rep.alasan, "status": rep.status.value, "created_at": rep.created_at,
        }
        for rep, komentar in rows
    ]


@router.put("/reports/{report_id}", response_model=ReportOut)
def resolve_report(report_id: int, body: ReportResolveIn, db: Session = Depends(get_db)):
    rep = db.get(ReviewReport, report_id)
    if not rep:
        raise HTTPException(404, "Laporan tidak ditemukan")
    review = db.get(Review, rep.review_id)
    if body.action == "hide":
        review.is_hidden = True
        rep.status = ReportStatus.resolved
        db.flush()
        recompute_rating(db, review.warkop_id)  # ulasan tersembunyi tidak dihitung
    else:
        rep.status = ReportStatus.dismissed
    db.commit()
    return {
        "id": rep.id, "review_id": rep.review_id, "review_komentar": review.komentar,
        "alasan": rep.alasan, "status": rep.status.value, "created_at": rep.created_at,
    }


# ---------- kategori fasilitas (F-33) ----------
@router.get("/facilities", response_model=list[FacilityOut])
def list_facilities(db: Session = Depends(get_db)):
    return db.scalars(select(Facility).order_by(Facility.id)).all()


@router.post("/facilities", response_model=FacilityOut, status_code=201)
def create_facility(body: FacilityIn, db: Session = Depends(get_db)):
    f = Facility(slug=body.slug, nama=body.nama.strip())
    db.add(f)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Slug fasilitas sudah dipakai")
    return f


@router.put("/facilities/{facility_id}", response_model=FacilityOut)
def update_facility(facility_id: int, body: FacilityIn, db: Session = Depends(get_db)):
    f = db.get(Facility, facility_id)
    if not f:
        raise HTTPException(404, "Fasilitas tidak ditemukan")
    f.slug, f.nama = body.slug, body.nama.strip()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Slug fasilitas sudah dipakai")
    return f


@router.delete("/facilities/{facility_id}", status_code=204)
def delete_facility(facility_id: int, db: Session = Depends(get_db)):
    f = db.get(Facility, facility_id)
    if not f:
        raise HTTPException(404, "Fasilitas tidak ditemukan")
    db.delete(f)
    db.commit()


# ---------- nonaktifkan akun (F-34) ----------
@router.put("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if u.id == admin.id or u.role == Role.admin:
        raise HTTPException(422, "Akun admin tidak bisa dinonaktifkan lewat endpoint ini")
    u.is_active = False
    db.commit()
    return u
