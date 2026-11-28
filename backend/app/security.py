"""Autentikasi JWT dan kontrol akses berbasis peran (RBAC)."""
from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import User

ALGORITHM = "HS256"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Matriks peran. Viewer hanya membaca; setiap peran tulis disebut eksplisit.
ROLE_ADMIN = ("admin",)
ROLE_PORTFOLIO = ("admin", "portfolio_manager")
ROLE_ESG = ("admin", "esg_analyst")
ROLE_DATA = ("admin", "portfolio_manager", "esg_analyst")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def create_access_token(subject: str) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": subject, "exp": exp, "iat": int(now.timestamp())}, s.secret_key, algorithm=ALGORITHM)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: Annotated[Session, Depends(get_db)]
) -> User:
    err = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Sesi tidak valid atau telah berakhir",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise err from exc
    user = db.scalar(select(User).where(User.email == payload.get("sub")))
    if user is None or not user.is_active:
        raise err
    changed = user.password_changed_at
    if changed is not None:
        if changed.tzinfo is None:  # SQLite menyimpan tanpa zona waktu
            changed = changed.replace(tzinfo=timezone.utc)
        if payload.get("iat", 0) < int(changed.timestamp()):
            raise err  # sesi lama tidak berlaku setelah kata sandi diganti
    return user


def require_roles(*roles: str):
    def checker(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Peran Anda tidak memiliki akses untuk tindakan ini"
            )
        return user

    return checker


def can_view_investor(user: User) -> bool:
    return user.role in {r.strip() for r in get_settings().investor_view_roles.split(",")}


CurrentUser = Annotated[User, Depends(get_current_user)]
DB = Annotated[Session, Depends(get_db)]
