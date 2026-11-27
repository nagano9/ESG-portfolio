"""Audit log sederhana untuk perubahan data penting."""
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from .models import AuditLog, User


def _plain(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (date, datetime)) else v


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Hanya field yang berubah: {field: {"dari": x, "ke": y}}."""
    return {
        k: {"dari": _plain(before.get(k)), "ke": _plain(v)}
        for k, v in after.items()
        if before.get(k) != v
    }


def record(
    db: Session,
    user: User | None,
    action: str,
    entity: str,
    entity_id: Any = "",
    summary: str = "",
    changes: dict | None = None,
) -> None:
    """Menambahkan entri audit ke sesi; commit dilakukan oleh pemanggil."""
    db.add(
        AuditLog(
            user_email=user.email if user else "system",
            action=action,
            entity=entity,
            entity_id=str(entity_id),
            summary=summary,
            changes=changes or None,
        )
    )
