from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..models import ProductionRecord, Project, User
from ..schemas import ProductionIn, ProductionOut
from ..security import DB, ROLE_PORTFOLIO, CurrentUser, require_roles
from ..services import approvals
from ..services.controlled import upsert_record  # noqa: F401  (diekspor ulang)
from ..services.emissions import annual_production, period_hours

router = APIRouter(prefix="/api/production", tags=["production"])
Editor = Annotated[User, Depends(require_roles(*ROLE_PORTFOLIO))]


def _out(r: ProductionRecord) -> ProductionOut:
    out = ProductionOut.model_validate(r)
    out.project_name = r.project.name
    return out


@router.get("", response_model=list[ProductionOut])
def list_production(
    db: DB, _: CurrentUser, project_id: int | None = None, year: int | None = None
) -> list[ProductionOut]:
    q = (
        select(ProductionRecord)
        .options(selectinload(ProductionRecord.project))
        .order_by(ProductionRecord.period_year.desc(), ProductionRecord.period_month.desc())
    )
    if project_id:
        q = q.where(ProductionRecord.project_id == project_id)
    if year:
        q = q.where(ProductionRecord.period_year == year)
    return [_out(r) for r in db.scalars(q)]


@router.post("", response_model=ProductionOut)
def save_production(body: ProductionIn, db: DB, user: Editor):
    rec, pending = approvals.execute(db, user, "production.save", body.model_dump())
    if pending:
        return pending
    db.refresh(rec)
    return _out(rec)


@router.delete("/{record_id}", status_code=204)
def delete_production(record_id: int, db: DB, user: Editor):
    _, pending = approvals.execute(db, user, "production.delete", {"id": record_id})
    return pending or Response(status_code=204)


def _revenue(p: Project, gwh: float, usd_idr: float | None) -> dict:
    """Estimasi pendapatan PPA = produksi x tarif. Tarif Rupiah dikonversi dengan kurs tahun itu."""
    if p.ppa_tariff_usd_cent_kwh is not None:
        return {"revenue_usd_million": round(gwh * p.ppa_tariff_usd_cent_kwh / 100, 3), "revenue_idr_billion": None, "tariff_currency": "USD"}
    if p.ppa_tariff_idr_kwh is not None:
        idr = gwh * p.ppa_tariff_idr_kwh / 1000  # GWh x Rp/kWh = Rp juta; / 1000 = Rp miliar
        return {"revenue_usd_million": round(idr * 1000 / usd_idr, 3) if usd_idr else None, "revenue_idr_billion": round(idr, 2), "tariff_currency": "IDR"}
    return {"revenue_usd_million": None, "revenue_idr_billion": None, "tariff_currency": None}


@router.get("/trend")
def trend(db: DB, _: CurrentUser, project_id: int | None = None, year: int | None = None) -> dict:
    """Tren produksi: total tahunan, profil bulanan tahun terpilih, dan CF per proyek."""
    projects = {p.id: p for p in db.scalars(select(Project))}
    annual = {k: v for k, v in annual_production(db).items() if not project_id or k[0] == project_id}
    by_year: dict[int, float] = defaultdict(float)
    for (_pid, y), gwh in annual.items():
        by_year[y] += gwh
    years = sorted(by_year)
    sel = year if year in by_year else (years[-1] if years else None)

    monthly = [0.0] * 12
    q = select(ProductionRecord).where(ProductionRecord.period_month > 0)
    if sel:
        q = q.where(ProductionRecord.period_year == sel)
    if project_id:
        q = q.where(ProductionRecord.project_id == project_id)
    months_with_data: set[int] = set()
    for r in db.scalars(q):
        monthly[r.period_month - 1] += r.gwh
        months_with_data.add(r.period_month)

    from ..models import ExchangeRate, ProjectTarget

    rate = db.scalar(select(ExchangeRate.usd_idr).where(ExchangeRate.year == sel)) if sel else None
    avail_target = {t.project_id: t.target_availability_pct for t in db.scalars(select(ProjectTarget).where(ProjectTarget.year == sel))} if sel else {}
    by_project = []
    for (pid, y), gwh in sorted(annual.items()):
        if y != sel or pid not in projects:
            continue
        p = projects[pid]
        # CF atas periode yang benar-benar tercatat (bulanan) atau setahun penuh (tahunan)
        recs = [r for r in p.production if r.period_year == y and r.period_month > 0]
        hours = sum(period_hours(y, r.period_month) for r in recs) or period_hours(y)
        by_project.append(
            {
                "project_id": pid,
                "project_name": p.name,
                "technology": p.technology,
                "capacity_mw": p.capacity_mw,
                "gwh": round(gwh, 3),
                "capacity_factor": round(gwh * 1000 / (p.capacity_mw * hours), 4),
                "months_reported": len(recs) or 12,
                **_revenue(p, gwh, rate),
                "availability_pct": (lambda a: round(sum(a) / len(a), 2) if a else None)([r.availability_pct for r in recs if r.availability_pct is not None]),
                "target_availability_pct": avail_target.get(pid),
            }
        )
    return {
        "years": years,
        "selected_year": sel,
        "annual": [{"year": y, "gwh": round(by_year[y], 3)} for y in years],
        "monthly": [
            {"month": i + 1, "gwh": round(v, 3) if (i + 1) in months_with_data else None}
            for i, v in enumerate(monthly)
        ],
        "by_project": sorted(by_project, key=lambda r: -r["gwh"]),
        "usd_idr": rate,
        "revenue_usd_million": round(sum(r["revenue_usd_million"] or 0 for r in by_project), 2),
        "revenue_missing": [r["project_name"] for r in by_project if r["revenue_usd_million"] is None],
    }
