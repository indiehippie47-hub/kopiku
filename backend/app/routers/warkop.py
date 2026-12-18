from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import Facility, VerifStatus, Warkop
from ..schemas import FacilityOut, PhotoOut, WarkopOut, WarkopPage
from ..services import search_warkop, serialize

router = APIRouter(prefix="/api", tags=["Warkop"])

SortBy = Literal["distance", "rating", "price", "popular"]


def _parse_facilities(raw: str | None) -> list[str]:
    return [s.strip().lower() for s in (raw or "").split(",") if s.strip()]


def _need_position(lat, lng, what: str):
    if lat is None or lng is None:
        raise HTTPException(422, f"lat dan lng wajib diisi untuk {what}")


@router.get("/facilities", response_model=list[FacilityOut])
def list_facilities(db: Session = Depends(get_db)):
    return db.scalars(select(Facility).order_by(Facility.id)).all()


@router.get("/warkop", response_model=WarkopPage, summary="Daftar warkop + semua filter")
def list_warkop(
    q: str | None = Query(None, max_length=100),
    kota: str | None = Query(None, description="Banda Aceh / Aceh Besar"),
    facilities: str | None = Query(None, description="Pisahkan koma, mis. wifi,colokan"),
    price_min: int | None = Query(None, ge=0),
    price_max: int | None = Query(None, ge=0, description="Anggaran maksimal; cocokkan harga termurah"),
    min_rating: float | None = Query(None, ge=0, le=5),
    max_distance: float | None = Query(None, gt=0, le=200, description="km, butuh lat & lng"),
    open_now: bool | None = None,
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    sort_by: SortBy = "rating",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    if sort_by == "distance":
        _need_position(lat, lng, "sort_by=distance")
    if max_distance is not None:
        _need_position(lat, lng, "max_distance")
    rows = search_warkop(
        db, q=q, kota=kota, facilities=_parse_facilities(facilities), price_min=price_min,
        price_max=price_max, min_rating=min_rating, max_distance=max_distance,
        open_now=open_now, lat=lat, lng=lng, sort_by=sort_by,
    )
    page = rows[offset : offset + limit]
    return {"total": len(rows), "items": [serialize(w, d) for w, d in page]}


@router.get("/warkop/nearby", response_model=WarkopPage, summary="Warkop terdekat")
def nearby(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius: float = Query(5, gt=0, le=200, description="km"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = search_warkop(db, lat=lat, lng=lng, max_distance=radius, sort_by="distance")
    return {"total": len(rows), "items": [serialize(w, d) for w, d in rows[:limit]]}


@router.get("/warkop/search", response_model=list[WarkopOut], summary="Cari berdasarkan kata kunci")
def search(
    q: str = Query(min_length=1, max_length=100),
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    rows = search_warkop(db, q=q, lat=lat, lng=lng, sort_by="rating")
    return [serialize(w, d) for w, d in rows[:limit]]


def _get_public(db: Session, warkop_id: int) -> Warkop:
    w = db.scalar(
        select(Warkop)
        .where(Warkop.id == warkop_id, Warkop.status_verifikasi == VerifStatus.approved)
        .options(selectinload(Warkop.photos))
    )
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    return w


@router.get("/warkop/{warkop_id}", response_model=WarkopOut)
def detail(
    warkop_id: int,
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    db: Session = Depends(get_db),
):
    from ..services import haversine_km

    w = _get_public(db, warkop_id)
    w.views += 1
    db.commit()
    d = haversine_km(lat, lng, w.latitude, w.longitude) if lat is not None and lng is not None else None
    return serialize(w, d)


@router.get("/warkop/{warkop_id}/photos", response_model=list[PhotoOut])
def photos(warkop_id: int, db: Session = Depends(get_db)):
    return _get_public(db, warkop_id).photos
