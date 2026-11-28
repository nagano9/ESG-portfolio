"""Lampiran bukti, kurs, metrik tata kelola korporat, dan kelengkapan data produksi."""
import calendar
from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from .. import audit
from ..models import JVC, Attachment, ExchangeRate, GovernanceMetric, ProductionRecord, Project, User
from ..schemas import ExchangeRateIn, GovernanceIn
from ..security import DB, ROLE_DATA, ROLE_ESG, ROLE_PORTFOLIO, CurrentUser, require_roles
from ..services.periods import assert_open, locked_years

router = APIRouter(prefix="/api", tags=["evidence"])
Staff = Annotated[User, Depends(require_roles(*ROLE_DATA))]
Editor = Annotated[User, Depends(require_roles(*ROLE_PORTFOLIO))]
EsgEditor = Annotated[User, Depends(require_roles(*ROLE_ESG))]

# --- Lampiran ---------------------------------------------------------------
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".xlsx", ".xls", ".csv", ".docx", ".doc", ".pptx", ".png", ".jpg", ".jpeg", ".txt"}
ENTITIES = {"project": Project, "jvc": JVC, "corporate": None}


def _meta(a: Attachment) -> dict:
    return {"id": a.id, "entity": a.entity, "entity_id": a.entity_id, "filename": a.filename, "size": a.size,
            "note": a.note, "uploaded_by": a.uploaded_by, "uploaded_at": a.uploaded_at}


@router.get("/attachments")
def list_attachments(db: DB, _: CurrentUser, entity: str, entity_id: int = 0) -> list[dict]:
    q = (select(Attachment).options(defer(Attachment.data))
         .where(Attachment.entity == entity, Attachment.entity_id == entity_id).order_by(Attachment.uploaded_at.desc()))
    return [_meta(a) for a in db.scalars(q)]


@router.post("/attachments", status_code=201)
async def upload_attachment(db: DB, user: Staff, file: Annotated[UploadFile, File()], entity: Annotated[str, Form()],
                            entity_id: Annotated[int, Form()] = 0, note: Annotated[str, Form()] = "") -> dict:
    if entity not in ENTITIES:
        raise HTTPException(422, "Jenis entitas tidak dikenal")
    model = ENTITIES[entity]
    if model is not None and db.get(model, entity_id) is None:
        raise HTTPException(404, "Entitas tidak ditemukan")
    name = (file.filename or "").replace("\\", "/").split("/")[-1].strip()
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if not name or ext not in ALLOWED_EXT:
        raise HTTPException(422, "Jenis berkas tidak diizinkan. Gunakan: " + ", ".join(sorted(ALLOWED_EXT)))
    data = await file.read()
    if not data:
        raise HTTPException(422, "Berkas kosong")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(413, "Ukuran berkas melebihi 10 MB")
    a = Attachment(entity=entity, entity_id=entity_id if model is not None else 0, filename=name[:255],
                   content_type=file.content_type or "application/octet-stream", size=len(data), note=note.strip()[:500],
                   uploaded_by=user.email, data=data)
    db.add(a)
    db.flush()
    audit.record(db, user, "create", "attachment", a.id, f"{entity} {entity_id}: {a.filename}")
    db.commit()
    return _meta(a)


@router.get("/attachments/{attachment_id}")
def download_attachment(attachment_id: int, db: DB, _: CurrentUser) -> Response:
    a = db.get(Attachment, attachment_id)
    if a is None:
        raise HTTPException(404, "Lampiran tidak ditemukan")
    # selalu sebagai unduhan dengan tipe netral: berkas unggahan tidak pernah dirender di origin aplikasi
    return Response(a.data, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(a.filename)}", "X-Content-Type-Options": "nosniff"})


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(attachment_id: int, db: DB, user: Staff) -> None:
    a = db.get(Attachment, attachment_id)
    if a is None:
        raise HTTPException(404, "Lampiran tidak ditemukan")
    if user.role != "admin" and a.uploaded_by != user.email:
        raise HTTPException(403, "Hanya pengunggah atau Admin yang dapat menghapus lampiran")
    audit.record(db, user, "delete", "attachment", a.id, f"{a.entity} {a.entity_id}: {a.filename}")
    db.delete(a)
    db.commit()


# --- Kurs -------------------------------------------------------------------
@router.get("/exchange-rates")
def list_rates(db: DB, _: CurrentUser) -> list[dict]:
    return [{"id": r.id, "year": r.year, "usd_idr": r.usd_idr, "source_ref": r.source_ref}
            for r in db.scalars(select(ExchangeRate).order_by(ExchangeRate.year.desc()))]


@router.put("/exchange-rates")
def save_rate(body: ExchangeRateIn, db: DB, user: Editor) -> dict:
    r = db.scalar(select(ExchangeRate).where(ExchangeRate.year == body.year))
    old = r.usd_idr if r else None
    if r is None:
        r = ExchangeRate(year=body.year)
        db.add(r)
    r.usd_idr, r.source_ref = body.usd_idr, body.source_ref.strip()
    db.flush()
    audit.record(db, user, "update" if old else "create", "exchange_rate", r.id, f"Kurs USD/IDR {body.year}", {"usd_idr": {"dari": old, "ke": body.usd_idr}})
    db.commit()
    return {"id": r.id, **body.model_dump()}


# --- Tata kelola korporat ---------------------------------------------------
GOV_FIELDS = [k for k in GovernanceIn.model_fields if k != "year"]
GOV_GRI = [
    ("Keberagaman direksi dan dewan komisaris", "GRI 405-1, 2-9", "Perempuan di direksi; komisaris independen"),
    ("Pelatihan antikorupsi", "GRI 205-2", "Persen karyawan yang telah dilatih"),
    ("Kasus korupsi terkonfirmasi", "GRI 205-3", "Jumlah kasus"),
    ("Sistem pelaporan pelanggaran (WBS)", "GRI 2-26", "Laporan diterima dan diselesaikan"),
    ("Sanksi regulator", "GRI 2-27", "Jumlah sanksi atas ketidakpatuhan"),
]


def _pct(n: int | None, d: int | None) -> float | None:
    return round(n / d * 100, 1) if n is not None and d else None


def build_governance(db: Session, year: int | None) -> dict:
    recs = {g.year: g for g in db.scalars(select(GovernanceMetric))}
    years = sorted(recs)
    sel = year if year in recs else (years[-1] if years else None)
    g = recs.get(sel) if sel else None
    return {
        "years": years, "selected_year": sel, "locked": sel in locked_years(db),
        "row": ({"year": g.year, **{k: getattr(g, k) for k in GOV_FIELDS}} if g else None),
        "derived": {
            "directors_female_pct": _pct(g.directors_female, g.directors_total),
            "commissioners_independent_pct": _pct(g.commissioners_independent, g.commissioners_total),
            "whistleblower_resolution_pct": _pct(g.whistleblower_reports_resolved, g.whistleblower_reports_received),
        } if g else None,
        "gri_map": [{"metric": m, "reference": r, "definition": d} for m, r, d in GOV_GRI],
    }


@router.get("/governance")
def governance(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    return build_governance(db, year)


@router.put("/governance")
def save_governance(body: GovernanceIn, db: DB, user: EsgEditor) -> dict:
    try:
        assert_open(db, body.year)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    g = db.scalar(select(GovernanceMetric).where(GovernanceMetric.year == body.year))
    values = body.model_dump(exclude={"year"})
    before = {k: getattr(g, k) for k in values} if g else {}
    if g is None:
        g = GovernanceMetric(year=body.year)
        db.add(g)
    for k, v in values.items():
        setattr(g, k, v)
    db.flush()
    audit.record(db, user, "update" if before else "create", "governance", g.id, f"Tata kelola {body.year}", audit.diff(before, values))
    db.commit()
    return {"year": body.year, **values}


# --- Kelengkapan data produksi ---------------------------------------------
def build_completeness(db: Session, year: int | None, today: date | None = None) -> dict:
    """Per proyek beroperasi: bulan mana yang sudah dilaporkan, belum, atau belum jatuh tempo.
    Sebuah bulan jatuh tempo setelah bulan itu berakhir dan proyek sudah COD sebelum bulan itu."""
    today = today or date.today()
    year = year or today.year
    recs: dict[int, dict[int, ProductionRecord]] = {}
    for r in db.scalars(select(ProductionRecord).where(ProductionRecord.period_year == year)):
        recs.setdefault(r.project_id, {})[r.period_month] = r
    rows, missing_total = [], 0
    for p in db.scalars(select(Project).order_by(Project.name)):
        mine = recs.get(p.id, {})
        if p.status != "Operation" and not mine:
            continue
        cells = []
        for m in range(1, 13):
            ended = date(year, m, calendar.monthrange(year, m)[1]) < today
            after_cod = p.cod_date is not None and (year, m) > (p.cod_date.year, p.cod_date.month)
            if m in mine:
                state = "reported"
            elif 0 in mine:
                state = "annual"
            elif p.status == "Operation" and ended and after_cod:
                state = "missing"
            else:
                state = "not_due"
            cells.append({"month": m, "state": state, "gwh": mine[m].gwh if m in mine else None,
                          "has_source": bool(mine[m].source_ref) if m in mine else None})
        missing = sum(1 for c in cells if c["state"] == "missing")
        missing_total += missing
        rows.append({"project_id": p.id, "project_name": p.name, "cells": cells, "missing": missing,
                     "reported": sum(1 for c in cells if c["state"] == "reported"),
                     "without_source": sum(1 for c in cells if c["has_source"] is False)})
    due = sum(1 for r in rows for c in r["cells"] if c["state"] in ("reported", "missing"))
    return {"year": year, "rows": rows, "missing_total": missing_total, "locked": year in locked_years(db),
            "without_source_total": sum(r["without_source"] for r in rows),
            "completeness_pct": round((due - missing_total) / due * 100, 1) if due else None}


@router.get("/production-completeness")
def completeness(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    return build_completeness(db, year)
