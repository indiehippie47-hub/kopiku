from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import (
    Review, ReviewPhoto, ReviewReport, Role, User, VerifStatus, Warkop,
)
from ..schemas import (
    ReplyIn, ReportIn, ReviewCreate, ReviewOut, ReviewPage, ReviewPhotoIn,
)
from ..services import recompute_rating

router = APIRouter(prefix="/api", tags=["Ulasan"])
MAX_PHOTOS_PER_REVIEW = 4


def review_out(r: Review) -> dict:
    return {
        "id": r.id,
        "warkop_id": r.warkop_id,
        "user_nama": r.user.name,
        "rating": r.rating,
        "komentar": r.komentar,
        "balasan": r.balasan,
        "balasan_at": r.balasan_at,
        "created_at": r.created_at,
        "foto": [p.url_foto for p in r.photos],
    }


def _public_warkop(db: Session, warkop_id: int) -> Warkop:
    w = db.get(Warkop, warkop_id)
    if not w or w.status_verifikasi != VerifStatus.approved:
        raise HTTPException(404, "Warkop tidak ditemukan")
    return w


def _get_review(db: Session, review_id: int) -> Review:
    r = db.get(Review, review_id)
    if not r or r.is_hidden:
        raise HTTPException(404, "Ulasan tidak ditemukan")
    return r


@router.get("/warkop/{warkop_id}/reviews", response_model=ReviewPage)
def list_reviews(
    warkop_id: int,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    w = _public_warkop(db, warkop_id)
    base = (Review.warkop_id == warkop_id, Review.is_hidden.is_(False))
    items = db.scalars(
        select(Review).where(*base).order_by(Review.created_at.desc(), Review.id.desc())
        .limit(limit).offset(offset)
    ).unique().all()
    counts = dict(
        db.execute(select(Review.rating, func.count()).where(*base).group_by(Review.rating)).all()
    )
    return {
        "total": w.rating_count,
        "rata_rata": w.rating_avg,
        "distribusi": {str(i): int(counts.get(i, 0)) for i in range(5, 0, -1)},
        "items": [review_out(r) for r in items],
    }


@router.post("/warkop/{warkop_id}/reviews", response_model=ReviewOut)
def upsert_review(
    warkop_id: int,
    body: ReviewCreate,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Satu pengguna = satu ulasan per warkop. Mengirim lagi akan memperbarui ulasan lama."""
    _public_warkop(db, warkop_id)
    review = db.scalar(select(Review).where(Review.warkop_id == warkop_id, Review.user_id == user.id))
    if review:
        review.rating, review.komentar, review.is_hidden = body.rating, body.komentar.strip(), False
        response.status_code = 200
    else:
        review = Review(
            warkop_id=warkop_id, user_id=user.id, rating=body.rating, komentar=body.komentar.strip()
        )
        db.add(review)
        response.status_code = 201
    try:
        db.flush()
        recompute_rating(db, warkop_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ulasan sudah ada, coba lagi")
    db.refresh(review)
    return review_out(review)


@router.post("/reviews/{review_id}/photos", response_model=ReviewOut, status_code=201)
def add_review_photo(
    review_id: int,
    body: ReviewPhotoIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = _get_review(db, review_id)
    if r.user_id != user.id:
        raise HTTPException(403, "Hanya penulis ulasan yang bisa menambah foto")
    if len(r.photos) >= MAX_PHOTOS_PER_REVIEW:
        raise HTTPException(422, f"Maksimal {MAX_PHOTOS_PER_REVIEW} foto per ulasan")
    r.photos.append(ReviewPhoto(url_foto=body.url))
    db.commit()
    db.refresh(r)
    return review_out(r)


@router.post("/reviews/{review_id}/reply", response_model=ReviewOut)
def reply_review(
    review_id: int,
    body: ReplyIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = _get_review(db, review_id)
    w = db.get(Warkop, r.warkop_id)
    if user.role != Role.admin and not (user.role == Role.merchant and w.owner_id == user.id):
        raise HTTPException(403, "Hanya pemilik warkop yang bisa membalas ulasan")
    r.balasan = body.balasan.strip()
    r.balasan_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(r)
    return review_out(r)


@router.post("/reviews/{review_id}/report", status_code=201)
def report_review(
    review_id: int,
    body: ReportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = _get_review(db, review_id)
    if r.user_id == user.id:
        raise HTTPException(422, "Anda tidak bisa melaporkan ulasan sendiri")
    if db.scalar(select(ReviewReport.id).where(ReviewReport.review_id == r.id, ReviewReport.user_id == user.id)):
        raise HTTPException(409, "Anda sudah melaporkan ulasan ini")
    db.add(ReviewReport(review_id=r.id, user_id=user.id, alasan=body.alasan.strip()))
    db.commit()
    return {"message": "Laporan diterima. Terima kasih."}
