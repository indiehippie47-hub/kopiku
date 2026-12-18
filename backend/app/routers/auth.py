import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Role, User
from ..schemas import ForgotIn, LoginIn, RefreshIn, ResetIn, TokenPair, UserCreate, UserOut
from ..security import (
    access_token, decode_token, hash_password, refresh_token, reset_token, verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])
log = logging.getLogger("kopiku.auth")

# Hash palsu supaya waktu respons login tidak membocorkan apakah email terdaftar.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def _pair(user: User) -> TokenPair:
    return TokenPair(
        access_token=access_token(user.id),
        refresh_token=refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


def _authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau kata sandi salah")
    return user


@router.post("/register", response_model=TokenPair, status_code=201)
def register(body: UserCreate, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email sudah terdaftar")
    user = User(
        name=body.name, email=body.email, password_hash=hash_password(body.password),
        role=Role(body.role),
    )
    db.add(user)
    db.commit()
    return _pair(user)


@router.post("/login", response_model=TokenPair)
def login(body: LoginIn, db: Session = Depends(get_db)):
    return _pair(_authenticate(db, body.email, body.password))


@router.post("/token", include_in_schema=True, summary="Login form (untuk tombol Authorize di Swagger)")
def token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = _authenticate(db, form.username.strip().lower(), form.password)
    return {"access_token": access_token(user.id), "token_type": "bearer"}


@router.post("/refresh", response_model=TokenPair)
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    user = db.get(User, decode_token(body.refresh_token, "refresh"))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Akun tidak ditemukan atau dinonaktifkan")
    return _pair(user)


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user and user.is_active:
        # Produksi: kirim token ini lewat email. Di development cukup dicatat di log server.
        log.warning("Token reset password untuk %s: %s", user.email, reset_token(user.id))
    return {"message": "Jika email terdaftar, instruksi reset telah dikirim."}


@router.post("/reset-password")
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    user = db.get(User, decode_token(body.token, "reset"))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Token tidak valid")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "Kata sandi berhasil diubah."}
