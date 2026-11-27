"""Antrean persetujuan (maker-checker)."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from .. import audit
from ..config import get_settings
from ..models import ChangeRequest, User
from ..schemas import ReviewIn
from typing import Annotated

from fastapi import Depends

from ..security import DB, ROLE_DATA, CurrentUser, require_roles
from ..services import controlled  # noqa: F401  (mendaftarkan tindakan)
from ..services import notify
from ..services.approvals import REGISTRY

router = APIRouter(prefix="/api/approvals", tags=["approvals"])
# Antrean memuat rincian perubahan data; Viewer tidak membacanya
Staff = Annotated[User, Depends(require_roles(*ROLE_DATA))]


def _can_review(cr: ChangeRequest, user: User) -> bool:
    act = REGISTRY.get(cr.action)
    return bool(act) and cr.status == "pending" and user.role in act.roles and user.email != cr.requested_by


def _out(cr: ChangeRequest, user: User) -> dict:
    act = REGISTRY.get(cr.action)
    return {
        "id": cr.id, "action": cr.action, "action_label": act.label if act else cr.action, "summary": cr.summary,
        "changes": cr.changes, "status": cr.status, "requested_by": cr.requested_by, "requested_at": cr.requested_at,
        "reviewed_by": cr.reviewed_by, "reviewed_at": cr.reviewed_at, "review_note": cr.review_note,
        "can_review": _can_review(cr, user), "can_cancel": cr.status == "pending" and cr.requested_by == user.email,
        "reviewer_roles": list(act.roles) if act else [],
    }


@router.get("")
def list_requests(db: DB, user: Staff, status: str = "pending") -> dict:
    q = select(ChangeRequest).order_by(ChangeRequest.requested_at.desc()).limit(300)
    if status != "all":
        q = q.where(ChangeRequest.status == status)
    items = [_out(cr, user) for cr in db.scalars(q)]
    pending = list(db.scalars(select(ChangeRequest).where(ChangeRequest.status == "pending")))
    return {
        "approval_required": get_settings().approval_required, "items": items,
        "pending_total": len(pending), "pending_for_me": sum(1 for cr in pending if _can_review(cr, user)),
    }


def _get_pending(db, request_id: int) -> ChangeRequest:
    cr = db.get(ChangeRequest, request_id)
    if cr is None:
        raise HTTPException(404, "Pengajuan tidak ditemukan")
    if cr.status != "pending":
        raise HTTPException(409, "Pengajuan ini sudah diproses")
    return cr


def _close(db, cr: ChangeRequest, user: User, status: str, note: str, verb: str) -> dict:
    cr.status, cr.reviewed_by, cr.review_note = status, user.email, note.strip()
    cr.reviewed_at = datetime.now(timezone.utc)
    audit.record(db, user, verb, "change_request", cr.id, f"{REGISTRY[cr.action].label} · {cr.summary}" + (f" · {note.strip()}" if note.strip() else ""))
    db.commit()
    if cr.requested_by != user.email:
        label = {"approved": "disetujui", "rejected": "ditolak"}.get(status, status)
        notify.send([cr.requested_by], f"Pengajuan Anda {label}",
                    f"{REGISTRY[cr.action].label}\n{cr.summary}\nOleh: {user.full_name}" + (f"\nCatatan: {cr.review_note}" if cr.review_note else ""))
    return _out(cr, user)


@router.post("/{request_id}/approve")
def approve(request_id: int, body: ReviewIn, db: DB, user: CurrentUser) -> dict:
    cr = _get_pending(db, request_id)
    if user.email == cr.requested_by:
        raise HTTPException(403, "Pengaju tidak boleh menyetujui pengajuannya sendiri")
    if not _can_review(cr, user):
        raise HTTPException(403, "Peran Anda tidak berwenang menyetujui pengajuan ini")
    reviewer_email = user.email
    maker = db.scalar(select(User).where(User.email == cr.requested_by)) or user
    try:
        REGISTRY[cr.action].apply(db, maker, cr.payload)  # audit dicatat atas nama pengaju
        db.flush()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, f"Pengajuan tidak dapat diterapkan pada data saat ini: {exc}. Tolak pengajuan ini atau minta pengaju mengajukan ulang.") from exc
    reviewer = db.scalar(select(User).where(User.email == reviewer_email))
    return _close(db, cr, reviewer, "approved", body.note, "approve")


@router.post("/{request_id}/reject")
def reject(request_id: int, body: ReviewIn, db: DB, user: CurrentUser) -> dict:
    cr = _get_pending(db, request_id)
    if not _can_review(cr, user):
        raise HTTPException(403, "Peran Anda tidak berwenang menolak pengajuan ini")
    if len(body.note.strip()) < 5:
        raise HTTPException(422, "Alasan penolakan wajib diisi")
    return _close(db, cr, user, "rejected", body.note, "reject")


@router.post("/{request_id}/cancel")
def cancel(request_id: int, db: DB, user: CurrentUser) -> dict:
    cr = _get_pending(db, request_id)
    if cr.requested_by != user.email:
        raise HTTPException(403, "Hanya pengaju yang dapat membatalkan pengajuannya")
    return _close(db, cr, user, "cancelled", "", "cancel")
