from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import reservations as svc
from ..database import get_db
from ..deps import get_current_user, require_merchant
from ..models import MenuImage, Reservation, ResStatus, Role, User, VerifStatus, Warkop
from ..schemas import MenuImageOut, ReservationCreate, ReservationOut, ReservationStatusIn, SlotOut

router = APIRouter(tags=["Menu & Reservasi"])


def _public(db: Session, warkop_id: int) -> Warkop:
    w = db.scalar(select(Warkop).where(Warkop.id == warkop_id, Warkop.status_verifikasi == VerifStatus.approved))
    if not w:
        raise HTTPException(404, "Warkop tidak ditemukan")
    return w


@router.get("/api/warkop/{warkop_id}/menu", response_model=list[MenuImageOut])
def menu(warkop_id: int, db: Session = Depends(get_db)):
    _public(db, warkop_id)
    return db.scalars(select(MenuImage).where(MenuImage.warkop_id == warkop_id).order_by(MenuImage.id)).all()


@router.get("/api/warkop/{warkop_id}/slots", response_model=list[SlotOut])
def slots(warkop_id: int, tanggal: date = Query(...), db: Session = Depends(get_db)):
    return svc.daftar_slot(db, _public(db, warkop_id), tanggal)


@router.post("/api/warkop/{warkop_id}/reservations", response_model=ReservationOut, status_code=201)
def create(warkop_id: int, body: ReservationCreate, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    w = _public(db, warkop_id)
    r = svc.buat(db, w, user.id, body.tanggal, body.jam, body.jumlah_orang, body.catatan)
    return svc.serialize_res(r)


@router.get("/api/users/me/reservations", response_model=list[ReservationOut])
def mine(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Reservation).where(Reservation.user_id == user.id)
        .order_by(Reservation.tanggal.desc(), Reservation.jam.desc())
    ).all()
    return [svc.serialize_res(r) for r in rows]


@router.post("/api/reservations/{res_id}/cancel", response_model=ReservationOut)
def cancel(res_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Reservation, res_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Reservasi tidak ditemukan")
    if r.status not in svc.AKTIF:
        raise HTTPException(409, "Reservasi ini sudah tidak aktif")
    r.status = ResStatus.cancelled
    db.commit()
    return svc.serialize_res(r)


@router.get("/api/merchant/reservations", response_model=list[ReservationOut])
def incoming(
    warkop_id: int | None = None, status: str | None = None,
    user: User = Depends(require_merchant), db: Session = Depends(get_db),
):
    q = select(Reservation).join(Warkop, Warkop.id == Reservation.warkop_id)
    if user.role != Role.admin:
        q = q.where(Warkop.owner_id == user.id)
    if warkop_id:
        q = q.where(Reservation.warkop_id == warkop_id)
    if status:
        try:
            q = q.where(Reservation.status == ResStatus(status))
        except ValueError:
            raise HTTPException(422, "Status tidak valid")
    rows = db.scalars(q.order_by(Reservation.tanggal, Reservation.jam).limit(300)).unique().all()
    return [svc.serialize_res(r) for r in rows]


@router.post("/api/merchant/reservations/{res_id}/status", response_model=ReservationOut)
def decide(res_id: int, body: ReservationStatusIn, user: User = Depends(require_merchant),
           db: Session = Depends(get_db)):
    r = db.get(Reservation, res_id)
    if not r or (user.role not in (Role.admin, Role.super_admin) and r.warkop.owner_id != user.id):
        raise HTTPException(404, "Reservasi tidak ditemukan")
    if r.status not in svc.AKTIF:
        raise HTTPException(409, "Reservasi ini sudah tidak aktif")
    r.status = ResStatus(body.status)
    db.commit()
    return svc.serialize_res(r)
