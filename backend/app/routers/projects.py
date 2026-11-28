import csv
import io
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit
from ..models import JVC, FinancialHistory, FinancialSnapshot, Project, User
from ..services import approvals
from ..services.controlled import SENSITIVE_PROJECT_FIELDS, project_update, validate_project
from ..schemas import (
    FinancialIn,
    FinancialOut,
    JVCBase,
    JVCOut,
    ProjectBase,
    ProjectOut,
    ProjectUpdate,
)
from ..security import DB, ROLE_PORTFOLIO, CurrentUser, require_roles

router = APIRouter(prefix="/api", tags=["portfolio"])
Editor = Annotated[User, Depends(require_roles(*ROLE_PORTFOLIO))]

PROJECT_FIELDS = list(ProjectBase.model_fields)


def project_out(p: Project) -> ProjectOut:
    out = ProjectOut.model_validate(p)
    out.jvc_name = p.jvc.name if p.jvc else ""
    out.net_capacity_mw = round(p.capacity_mw * p.equity_share_pct / 100, 2)
    return out


def _snapshot(p: Project) -> dict:
    return {f: getattr(p, f) for f in PROJECT_FIELDS}


# --- JVC --------------------------------------------------------------------
def _jvc_out(j: JVC) -> JVCOut:
    out = JVCOut.model_validate(j)
    out.project_count = len(j.projects)
    out.total_capacity_mw = round(sum(p.capacity_mw for p in j.projects), 2)
    return out


@router.get("/jvcs", response_model=list[JVCOut])
def list_jvcs(db: DB, _: CurrentUser) -> list[JVCOut]:
    q = select(JVC).options(selectinload(JVC.projects)).order_by(JVC.name)
    return [_jvc_out(j) for j in db.scalars(q)]


@router.post("/jvcs", response_model=JVCOut, status_code=201)
def create_jvc(body: JVCBase, db: DB, user: Editor) -> JVCOut:
    if db.scalar(select(JVC).where(func.lower(JVC.name) == body.name.strip().lower())):
        raise HTTPException(409, "Nama JVC sudah digunakan")
    j = JVC(**body.model_dump())
    db.add(j)
    db.flush()
    audit.record(db, user, "create", "jvc", j.id, j.name)
    db.commit()
    return _jvc_out(j)


@router.put("/jvcs/{jvc_id}", response_model=JVCOut)
def update_jvc(jvc_id: int, body: JVCBase, db: DB, user: Editor) -> JVCOut:
    j = db.get(JVC, jvc_id)
    if j is None:
        raise HTTPException(404, "JVC tidak ditemukan")
    dup = db.scalar(select(JVC).where(func.lower(JVC.name) == body.name.strip().lower(), JVC.id != jvc_id))
    if dup:
        raise HTTPException(409, "Nama JVC sudah digunakan")
    before = {k: getattr(j, k) for k in JVCBase.model_fields}
    for k, v in body.model_dump().items():
        setattr(j, k, v)
    audit.record(db, user, "update", "jvc", j.id, j.name, audit.diff(before, body.model_dump()))
    db.commit()
    return _jvc_out(j)


@router.delete("/jvcs/{jvc_id}", status_code=204)
def delete_jvc(jvc_id: int, db: DB, user: Editor) -> None:
    j = db.get(JVC, jvc_id)
    if j is None:
        raise HTTPException(404, "JVC tidak ditemukan")
    if j.projects:
        raise HTTPException(409, "JVC masih memiliki proyek; pindahkan atau hapus proyeknya terlebih dahulu")
    audit.record(db, user, "delete", "jvc", j.id, j.name)
    db.delete(j)
    db.commit()


# --- Project ----------------------------------------------------------------
def _query(technology: str | None, status: str | None, jvc_id: int | None, q: str | None):
    stmt = select(Project).options(selectinload(Project.jvc)).order_by(Project.name)
    if technology:
        stmt = stmt.where(Project.technology == technology)
    if status:
        stmt = stmt.where(Project.status == status)
    if jvc_id:
        stmt = stmt.where(Project.jvc_id == jvc_id)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            func.lower(Project.name).like(like) | func.lower(Project.province).like(like)
        )
    return stmt


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(
    db: DB,
    _: CurrentUser,
    technology: str | None = None,
    status: str | None = None,
    jvc_id: int | None = None,
    q: str | None = None,
) -> list[ProjectOut]:
    return [project_out(p) for p in db.scalars(_query(technology, status, jvc_id, q))]


@router.get("/projects/export.csv")
def export_projects(
    db: DB,
    _: CurrentUser,
    technology: str | None = None,
    status: str | None = None,
    jvc_id: int | None = None,
    q: str | None = None,
) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["name", "jvc_name", *[f for f in PROJECT_FIELDS if f not in ("name", "jvc_id")]])
    for p in db.scalars(_query(technology, status, jvc_id, q)):
        w.writerow(
            [p.name, p.jvc.name, *[getattr(p, f) if getattr(p, f) is not None else "" for f in PROJECT_FIELDS if f not in ("name", "jvc_id")]]
        )
    return Response(
        "﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="proyek-pln-nr.csv"'},
    )


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectBase, db: DB, user: Editor) -> ProjectOut:
    try:
        validate_project(db, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    p = Project(**body.model_dump())
    db.add(p)
    db.flush()
    audit.record(db, user, "create", "project", p.id, p.name)
    db.commit()
    db.refresh(p)
    return project_out(p)


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: DB, _: CurrentUser) -> ProjectOut:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    return project_out(p)


@router.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectUpdate, db: DB, user: Editor):
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    current = approvals.jsonable({f: getattr(p, f) for f in PROJECT_FIELDS})
    payload = {"id": project_id, **approvals.make_patch(current, body.model_dump(mode="json"))}
    if any(f in payload["changes"] for f in SENSITIVE_PROJECT_FIELDS):
        # sistem grid, porsi ekuitas, kapasitas: wajib maker-checker
        result, pending = approvals.execute(db, user, "project.update", payload)
        if pending:
            return pending
    else:
        try:
            result = project_update(db, user, payload).result
            db.commit()
        except ValueError as exc:
            db.rollback()
            raise HTTPException(422, str(exc)) from exc
    db.refresh(result)
    return project_out(result)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: int, db: DB, user: Editor):
    _, pending = approvals.execute(db, user, "project.delete", {"id": project_id})
    return pending or Response(status_code=204)


# --- Financial snapshot -----------------------------------------------------
@router.get("/projects/{project_id}/financial", response_model=FinancialOut | None)
def get_financial(project_id: int, db: DB, _: CurrentUser) -> FinancialSnapshot | None:
    return db.scalar(select(FinancialSnapshot).where(FinancialSnapshot.project_id == project_id))


@router.put("/projects/{project_id}/financial", response_model=FinancialOut)
def put_financial(project_id: int, body: FinancialIn, db: DB, user: Editor) -> FinancialSnapshot:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    f = db.scalar(select(FinancialSnapshot).where(FinancialSnapshot.project_id == project_id))
    before = {k: getattr(f, k) for k in FinancialIn.model_fields} if f else {}
    if f is not None and audit.diff(before, body.model_dump()):
        # simpan versi sebelumnya agar perubahan angka finansial dapat ditelusuri
        db.add(FinancialHistory(project_id=project_id, recorded_by=user.email,
                                values={k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in before.items()}))
    if f is None:
        f = FinancialSnapshot(project_id=project_id)
        db.add(f)
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    audit.record(db, user, "update", "financial", project_id, p.name, audit.diff(before, body.model_dump()))
    db.commit()
    return f


@router.get("/projects/{project_id}/financial/history")
def financial_history(project_id: int, db: DB, _: CurrentUser) -> list[dict]:
    q = select(FinancialHistory).where(FinancialHistory.project_id == project_id).order_by(FinancialHistory.recorded_at.desc())
    return [{"id": h.id, "recorded_at": h.recorded_at, "recorded_by": h.recorded_by, "values": h.values} for h in db.scalars(q)]


@router.get("/financials")
def financial_overview(db: DB, _: CurrentUser) -> dict:
    """Ringkasan finansial portofolio; rata-rata IRR dan LCOE tertimbang kapasitas."""
    rows = []
    q = select(Project).options(selectinload(Project.financial), selectinload(Project.jvc)).order_by(Project.name)
    for p in db.scalars(q):
        f = p.financial
        rows.append(
            {
                "project_id": p.id,
                "project_name": p.name,
                "technology": p.technology,
                "status": p.status,
                "capacity_mw": p.capacity_mw,
                "equity_share_pct": p.equity_share_pct,
                "ppa_tariff_usd_cent_kwh": p.ppa_tariff_usd_cent_kwh,
                **({k: getattr(f, k) for k in FinancialIn.model_fields} if f else {k: None for k in FinancialIn.model_fields}),
            }
        )

    def weighted(key: str) -> float | None:
        pairs = [(r[key], r["capacity_mw"]) for r in rows if r[key] is not None]
        total = sum(w for _, w in pairs)
        return round(sum(v * w for v, w in pairs) / total, 2) if total else None

    capex = [r for r in rows if r["capex_usd_million"] is not None]
    total_capex = sum(r["capex_usd_million"] for r in capex)
    capex_mw = sum(r["capacity_mw"] for r in capex)
    return {
        "rows": rows,
        "summary": {
            "total_capex_usd_million": round(total_capex, 1),
            "equity_capex_usd_million": round(sum(r["capex_usd_million"] * r["equity_share_pct"] / 100 for r in capex), 1),
            "total_opex_usd_million_per_year": round(sum(r["opex_usd_million_per_year"] or 0 for r in rows), 2),
            "capex_per_mw_usd_million": round(total_capex / capex_mw, 2) if capex_mw else None,
            "weighted_project_irr_pct": weighted("project_irr_pct"),
            "weighted_equity_irr_pct": weighted("equity_irr_pct"),
            "weighted_lcoe_usd_cent_kwh": weighted("lcoe_usd_cent_kwh"),
            "coverage": f"{len(capex)} dari {len(rows)} proyek",
        },
    }
