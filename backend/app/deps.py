"""Dependency FastAPI: user saat ini dan proteksi berdasarkan role."""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import Role, User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def get_current_user(token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    if not token:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Silakan masuk terlebih dahulu",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.get(User, decode_token(token, "access"))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Akun tidak ditemukan atau dinonaktifkan")
    return user


def get_current_user_optional(token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> User | None:
    """Optional version of get_current_user - returns None if no valid token."""
    if not token:
        return None
    try:
        user_id = decode_token(token, "access")
        user = db.get(User, user_id)
        if not user or not user.is_active:
            return None
        return user
    except HTTPException:
        return None


def require_roles(*roles: Role):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Anda tidak punya akses ke fitur ini")
        return user

    return checker


require_merchant = require_roles(Role.merchant, Role.admin, Role.super_admin)
require_admin = require_roles(Role.admin, Role.super_admin)
require_super_admin = require_roles(Role.super_admin)
