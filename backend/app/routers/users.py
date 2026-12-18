from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Favorite, User, VerifStatus, Warkop
from ..schemas import UserOut, UserUpdate, WarkopOut
from ..security import hash_password
from ..services import serialize

router = APIRouter(prefix="/api/users/me", tags=["Pengguna"])


@router.get("", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.put("", response_model=UserOut)
def update_me(body: UserUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.name is not None:
        user.name = body.name.strip()
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    db.commit()
    return user


# Catatan: SRS menulis /api/users/{id}/favorites. Memakai "me" mencegah pengguna
# membaca/mengubah favorit orang lain (IDOR), karena id diambil dari token.
@router.get("/favorites", response_model=list[WarkopOut])
def list_favorites(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Warkop)
        .join(Favorite, Favorite.warkop_id == Warkop.id)
        .where(Favorite.user_id == user.id, Warkop.status_verifikasi == VerifStatus.approved)
        .options(selectinload(Warkop.fasilitas))
        .order_by(Favorite.created_at.desc())
    ).all()
    return [serialize(w) for w in rows]


@router.get("/favorites/ids", response_model=list[int])
def favorite_ids(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Favorite.warkop_id).where(Favorite.user_id == user.id)).all())


@router.put("/favorites/{warkop_id}", status_code=204)
def add_favorite(warkop_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    w = db.get(Warkop, warkop_id)
    if not w or w.status_verifikasi != VerifStatus.approved:
        raise HTTPException(404, "Warkop tidak ditemukan")
    if not db.get(Favorite, (user.id, warkop_id)):
        db.add(Favorite(user_id=user.id, warkop_id=warkop_id))
        db.commit()


@router.delete("/favorites/{warkop_id}", status_code=204)
def remove_favorite(warkop_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    fav = db.get(Favorite, (user.id, warkop_id))
    if fav:
        db.delete(fav)
        db.commit()
