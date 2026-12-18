"""Hash password (bcrypt) dan pembuatan/validasi JWT."""
import base64
import hashlib
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException, status

from . import config


def _prehash(password: str) -> bytes:
    # bcrypt hanya membaca 72 byte pertama; pre-hash SHA-256 menghindari pemotongan diam-diam.
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode())
    except ValueError:
        return False


def create_token(user_id: int, token_type: str, expires: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "type": token_type, "iat": now, "exp": now + expires}
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.ALGORITHM)


def access_token(user_id: int) -> str:
    return create_token(user_id, "access", timedelta(minutes=config.ACCESS_TOKEN_MINUTES))


def refresh_token(user_id: int) -> str:
    return create_token(user_id, "refresh", timedelta(days=config.REFRESH_TOKEN_DAYS))


def reset_token(user_id: int) -> str:
    return create_token(user_id, "reset", timedelta(minutes=config.RESET_TOKEN_MINUTES))


def decode_token(token: str, expected_type: str) -> int:
    """Mengembalikan user_id, atau melempar 401 jika token tidak valid / salah jenis."""
    err = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token tidak valid atau kedaluwarsa",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.ALGORITHM])
    except jwt.PyJWTError:
        raise err
    if payload.get("type") != expected_type:
        raise err
    try:
        return int(payload["sub"])
    except (KeyError, ValueError):
        raise err
