from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select

from ..models import EmissionFactor, Project, ScopeAssumption, User
from ..schemas import (
    EmissionFactorIn,
    EmissionFactorOut,
    ScopeAssumptionIn,
    ScopeAssumptionOut,
)
from ..security import DB, ROLE_ESG, CurrentUser, require_roles
from ..services import approvals, controlled  # noqa: F401  (controlled mendaftarkan tindakan)
from ..services import emissions as em

router = APIRouter(prefix="/api", tags=["emissions"])
EsgEditor = Annotated[User, Depends(require_roles(*ROLE_ESG))]


# --- Faktor emisi (configurable) -------------------------------------------
@router.get("/emission-factors", response_model=list[EmissionFactorOut])
def list_factors(db: DB, _: CurrentUser) -> list[EmissionFactor]:
    return list(db.scalars(select(EmissionFactor).order_by(EmissionFactor.grid_system, EmissionFactor.year.desc())))


@router.post("/emission-factors", response_model=EmissionFactorOut, status_code=201)
def create_factor(body: EmissionFactorIn, db: DB, user: EsgEditor):
    result, pending = approvals.execute(db, user, "emission_factor.save", {"changes": body.model_dump(), "base": {}})
    return pending or result


@router.put("/emission-factors/{factor_id}", response_model=EmissionFactorOut)
def update_factor(factor_id: int, body: EmissionFactorIn, db: DB, user: EsgEditor):
    f = db.get(EmissionFactor, factor_id)
    if f is None:
        raise HTTPException(404, "Faktor emisi tidak ditemukan")
    patch = approvals.make_patch({k: getattr(f, k) for k in EmissionFactorIn.model_fields}, body.model_dump())
    result, pending = approvals.execute(db, user, "emission_factor.save", {"id": factor_id, **patch})
    return pending or result


@router.delete("/emission-factors/{factor_id}", status_code=204)
def delete_factor(factor_id: int, db: DB, user: EsgEditor):
    _, pending = approvals.execute(db, user, "emission_factor.delete", {"id": factor_id})
    return pending or Response(status_code=204)


@router.get("/scope-assumptions", response_model=list[ScopeAssumptionOut])
def list_scopes(db: DB, _: CurrentUser) -> list[ScopeAssumption]:
    return list(db.scalars(select(ScopeAssumption).order_by(ScopeAssumption.technology)))


@router.put("/scope-assumptions/{scope_id}", response_model=ScopeAssumptionOut)
def update_scope(scope_id: int, body: ScopeAssumptionIn, db: DB, user: EsgEditor):
    s = db.get(ScopeAssumption, scope_id)
    if s is None:
        raise HTTPException(404, "Asumsi tidak ditemukan")
    patch = approvals.make_patch({k: getattr(s, k) for k in ScopeAssumptionIn.model_fields}, body.model_dump())
    result, pending = approvals.execute(db, user, "scope_assumption.update", {"id": scope_id, **patch})
    return pending or result


# --- Hasil perhitungan ------------------------------------------------------
@router.get("/emissions/summary")
def summary(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    all_rows = em.compute_rows(db)
    years = sorted({r.year for r in all_rows})
    sel = year if year in years else (years[-1] if years else None)
    rows = [r for r in all_rows if r.year == sel]

    by_year: dict[int, list[em.EmissionRow]] = defaultdict(list)
    for r in all_rows:
        by_year[r.year].append(r)
    cumulative, series = 0.0, []
    for y in years:
        s = em.summarize(by_year[y])
        cumulative += s["avoided_tco2e"]
        series.append({"year": y, **s, "cumulative_avoided_tco2e": round(cumulative, 1)})

    operating_mw = sum(p.capacity_mw for p in db.scalars(select(Project).where(Project.status == "Operation")))
    totals = em.summarize(rows)
    from ..services.periods import locked_years

    return {
        "years": years,
        "selected_year": sel,
        "locked": sel in locked_years(db),
        "totals": totals,
        "cumulative_avoided_tco2e": next((s["cumulative_avoided_tco2e"] for s in series if s["year"] == sel), 0.0),
        "cumulative_all_years_tco2e": round(cumulative, 1),
        "avoided_per_mw": round(totals["avoided_tco2e"] / operating_mw, 1) if operating_mw else None,
        "by_project": [r.dict() for r in sorted(rows, key=lambda r: -r.avoided_tco2e)],
        "by_year": series,
    }


@router.get("/emissions/rows")
def rows(db: DB, _: CurrentUser, project_id: int | None = None, year: int | None = None) -> list[dict]:
    """Baris emisi per proyek-tahun (untuk halaman detail proyek dan ekspor)."""
    return [r.dict() for r in em.compute_rows(db, year) if project_id is None or r.project_id == project_id]


@router.get("/emissions/methodology")
def methodology(db: DB, _: CurrentUser) -> dict:
    """Contoh perhitungan transparan memakai data aktual proyek terbesar tahun terakhir."""
    rows = em.compute_rows(db)
    example = None
    if rows:
        last = max(r.year for r in rows)
        r = max((x for x in rows if x.year == last), key=lambda x: x.gwh)
        sc = db.scalar(select(ScopeAssumption).where(ScopeAssumption.technology == r.technology))
        example = {
            **r.dict(),
            "scope1_tco2e_per_gwh": sc.scope1_tco2e_per_gwh if sc else 0,
            "aux_import_pct": sc.aux_import_pct if sc else 0,
            "scope3_tco2e_per_gwh": sc.scope3_tco2e_per_gwh if sc else 0,
        }
    return {
        "example": example,
        "factors": [EmissionFactorOut.model_validate(f).model_dump() for f in list_factors(db, None)],  # type: ignore[arg-type]
        "scopes": [ScopeAssumptionOut.model_validate(s).model_dump() for s in list_scopes(db, None)],  # type: ignore[arg-type]
    }
