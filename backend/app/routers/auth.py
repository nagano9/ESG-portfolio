from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from .. import audit
from ..models import AuditLog, User
from ..config import get_settings
from ..schemas import AuditOut, PasswordChange, Token, UserCreate, UserOut, UserUpdate
from ..security import (
    DB,
    ROLE_ADMIN,
    CurrentUser,
    can_view_investor,
    create_access_token,
    hash_password,
    require_roles,
    verify_password,
)

router = APIRouter(prefix="/api", tags=["auth"])
Admin = Annotated[User, Depends(require_roles(*ROLE_ADMIN))]


# Pembatasan percobaan login per email. Disimpan di memori proses: cukup untuk satu
# instans; untuk beberapa instans pindahkan ke Redis atau serahkan ke SSO.
# Kunci dihitung per (email, alamat klien), sehingga pihak lain tidak bisa mengunci akun
# seseorang dari jarak jauh hanya dengan mengetahui emailnya.
_FAILS: dict[tuple[str, str], tuple[int, datetime | None]] = {}


@router.post("/auth/login", response_model=Token)
def login(request: Request, form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB) -> Token:
    s, email, now = get_settings(), form.username.strip().lower(), datetime.now(timezone.utc)
    key = (email, request.client.host if request.client else "")
    count, until = _FAILS.get(key, (0, None))
    if until and now < until:
        raise HTTPException(429, f"Terlalu banyak percobaan gagal. Coba lagi dalam {int((until - now).total_seconds() // 60) + 1} menit.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(form.password, user.hashed_password):
        count = 1 if until else count + 1
        locked = count >= s.login_max_failures
        _FAILS[key] = (count, now + timedelta(minutes=s.login_lockout_minutes) if locked else None)
        if locked and user:
            audit.record(db, user, "lockout", "user", user.id, f"Akun dikunci {s.login_lockout_minutes} menit setelah {count} percobaan gagal")
            db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau kata sandi tidak sesuai")
    _FAILS.pop(key, None)
    audit.record(db, user, "login", "user", user.id, "Masuk ke aplikasi")
    db.commit()
    return Token(access_token=create_access_token(user.email))


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    out = UserOut.model_validate(user)
    out.can_view_investor = can_view_investor(user)
    return out


@router.post("/auth/change-password", response_model=Token)
def change_password(body: PasswordChange, db: DB, user: CurrentUser) -> Token:
    if not verify_password(body.current_password, user.hashed_password):
        raise HTTPException(422, "Kata sandi saat ini tidak sesuai")
    if body.new_password == body.current_password:
        raise HTTPException(422, "Kata sandi baru harus berbeda dari yang lama")
    user.hashed_password = hash_password(body.new_password)
    user.password_changed_at = datetime.now(timezone.utc).replace(microsecond=0)
    audit.record(db, user, "update", "user", user.id, "Mengganti kata sandi sendiri; sesi lain diakhiri")
    db.commit()
    return Token(access_token=create_access_token(user.email))  # sesi ini lanjut dengan token baru


@router.get("/users", response_model=list[UserOut])
def list_users(db: DB, _: Admin) -> list[User]:
    return list(db.scalars(select(User).order_by(User.full_name)))


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: DB, admin: Admin) -> User:
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email sudah terdaftar")
    user = User(
        email=email,
        full_name=body.full_name,
        role=body.role,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    db.flush()
    audit.record(db, admin, "create", "user", user.id, f"Pengguna {email} ({body.role})")
    db.commit()
    return user


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: DB, admin: Admin) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if user.id == admin.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "Admin tidak dapat menonaktifkan atau menurunkan perannya sendiri")
    before = {"full_name": user.full_name, "role": user.role, "is_active": user.is_active}
    data = body.model_dump(exclude_unset=True, exclude={"password"})
    for k, v in data.items():
        if v is not None:
            setattr(user, k, v)
    if body.password:
        user.hashed_password = hash_password(body.password)
        user.password_changed_at = datetime.now(timezone.utc).replace(microsecond=0)
    changes = audit.diff(before, {k: getattr(user, k) for k in before})
    if body.password:
        changes["password"] = {"dari": "***", "ke": "*** (diganti)"}
    audit.record(db, admin, "update", "user", user.id, f"Pengguna {user.email}", changes)
    db.commit()
    return user


@router.get("/audit-logs", response_model=list[AuditOut])
def audit_logs(
    db: DB, _: Admin, entity: str | None = None, limit: int = 200
) -> list[AuditLog]:
    q = select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(min(limit, 1000))
    if entity:
        q = q.where(AuditLog.entity == entity)
    return list(db.scalars(q))
