"""Maker-checker.

Tindakan terkendali didaftarkan dengan @register. Setiap fungsi apply menerima
(db, user, payload), melakukan perubahan + audit TANPA commit, dan mengembalikan
Outcome. Saat persetujuan diwajibkan, fungsi yang sama dijalankan dua kali:
sekali sebagai uji coba (di-rollback) saat diajukan, sekali saat disetujui.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..models import ChangeRequest, User
from . import notify


@dataclass
class Outcome:
    result: Any
    summary: str
    changes: dict | None = None


@dataclass
class Action:
    label: str
    roles: tuple[str, ...]
    apply: Callable[[Session, User, dict], Outcome]


REGISTRY: dict[str, Action] = {}


def register(name: str, label: str, roles: tuple[str, ...]):
    def deco(fn: Callable[[Session, User, dict], Outcome]):
        REGISTRY[name] = Action(label, roles, fn)
        return fn

    return deco


def make_patch(current: dict, proposed: dict) -> dict:
    """Payload pengajuan: hanya kolom yang berubah (`changes`) dan nilainya saat diajukan (`base`)."""
    changed = {k: v for k, v in proposed.items() if current.get(k) != v}
    return {"changes": changed, "base": {k: current.get(k) for k in changed}}


def merge_patch(current: dict, payload: dict, label: str) -> dict:
    """Terapkan patch ke data TERKINI. Kolom lain yang berubah setelah pengajuan dipertahankan;
    bila kolom yang diajukan sendiri sudah diubah pihak lain, pengajuan ditolak sebagai basi."""
    cur = jsonable(current)
    stale = [k for k, v in payload.get("base", {}).items() if cur.get(k) != v]
    if stale:
        raise ValueError(f"{label}: {', '.join(stale)} sudah berubah sejak pengajuan dibuat")
    return {**current, **payload["changes"]}


def jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def create_request(db: Session, user: User, action: str, payload: dict, summary: str, changes: dict | None) -> dict:
    cr = ChangeRequest(action=action, payload=jsonable(payload), summary=summary, changes=jsonable(changes) if changes else None,
                       requested_by=user.email)
    db.add(cr)
    db.flush()
    audit.record(db, user, "request", "change_request", cr.id, f"Diajukan: {REGISTRY[action].label} · {summary}")
    db.commit()
    reviewers = [u.email for u in db.query(User).filter(User.is_active.is_(True), User.role.in_(REGISTRY[action].roles)) if u.email != user.email]
    notify.send(reviewers, "Pengajuan menunggu persetujuan Anda",
                f"{user.full_name} mengajukan: {REGISTRY[action].label}\n{summary}")
    return {"pending": True, "request_id": cr.id,
            "message": "Perubahan diajukan dan menunggu persetujuan pengguna lain yang berwenang."}


def execute(db: Session, user: User, action: str, payload: dict) -> tuple[Any, JSONResponse | None]:
    """Jalankan tindakan terkendali. -> (hasil, None) bila langsung berlaku, atau
    (None, respons 202) bila diajukan untuk persetujuan."""
    email = user.email
    try:
        out = REGISTRY[action].apply(db, user, payload)
        db.flush()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    if not get_settings().approval_required:
        db.commit()
        return out.result, None
    db.rollback()  # uji coba berhasil; perubahan baru berlaku setelah disetujui
    maker = db.query(User).filter(User.email == email).one()
    return None, JSONResponse(status_code=202, content=create_request(db, maker, action, payload, out.summary, out.changes))
