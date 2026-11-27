"""Perhitungan produksi, capacity factor, dan emisi dihindari.

Rumus inti (lihat halaman Metodologi):
    Emisi dihindari (tCO2e) = Produksi (GWh) x 1.000 x Faktor emisi grid (tCO2/MWh)
    Capacity factor         = Produksi (MWh) / (Kapasitas (MW) x jam dalam periode)
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import EmissionFactor, ProductionRecord, Project, ReportingPeriod, ScopeAssumption

NATIONAL_GRID = "Nasional"


# --- Fungsi murni -----------------------------------------------------------
def period_hours(year: int, month: int = 0) -> int:
    """Jumlah jam dalam periode. month = 0 berarti satu tahun penuh."""
    if month == 0:
        return (366 if calendar.isleap(year) else 365) * 24
    return calendar.monthrange(year, month)[1] * 24


def capacity_factor(gwh: float, capacity_mw: float, year: int, month: int = 0) -> float | None:
    """Capacity factor sebagai pecahan 0-1; None bila kapasitas tidak valid."""
    if capacity_mw <= 0:
        return None
    return round(gwh * 1000 / (capacity_mw * period_hours(year, month)), 4)


def avoided_emissions(gwh: float, factor_tco2_per_mwh: float) -> float:
    """tCO2e dihindari = GWh x 1.000 (MWh/GWh) x faktor emisi grid (tCO2/MWh)."""
    return gwh * 1000 * factor_tco2_per_mwh


def scope_emissions(
    gwh: float,
    factor_tco2_per_mwh: float,
    scope1_tco2e_per_gwh: float,
    aux_import_pct: float,
    scope3_tco2e_per_gwh: float,
) -> tuple[float, float, float]:
    """Emisi proyek sederhana (Scope 1, 2, 3) dalam tCO2e."""
    s1 = gwh * scope1_tco2e_per_gwh
    s2 = gwh * 1000 * (aux_import_pct / 100) * factor_tco2_per_mwh
    s3 = gwh * scope3_tco2e_per_gwh
    return s1, s2, s3


# --- Akses data -------------------------------------------------------------
def annual_production(db: Session) -> dict[tuple[int, int], float]:
    """Produksi tahunan per (project_id, tahun).

    Bila suatu proyek-tahun memiliki catatan bulanan, jumlah bulanan dipakai dan
    catatan tahunan diabaikan agar tidak terjadi penghitungan ganda.
    """
    annual: dict[tuple[int, int], float] = {}
    monthly: dict[tuple[int, int], float] = defaultdict(float)
    for r in db.scalars(select(ProductionRecord)):
        key = (r.project_id, r.period_year)
        if r.period_month == 0:
            annual[key] = r.gwh
        else:
            monthly[key] += r.gwh
    return {**annual, **monthly}


class FactorResolver:
    """Memilih faktor emisi: sistem grid proyek, tahun terbaru <= tahun produksi;
    bila tidak ada, tahun paling awal sistem itu; lalu sistem 'Nasional'; lalu fallback."""

    def __init__(self, db: Session) -> None:
        self._by_grid: dict[str, list[EmissionFactor]] = defaultdict(list)
        for f in db.scalars(select(EmissionFactor).order_by(EmissionFactor.year)):
            self._by_grid[f.grid_system].append(f)

    def resolve(self, grid_system: str, year: int) -> tuple[float, str, int | None, bool]:
        """-> (faktor, sistem grid yang dipakai, tahun faktor, terverifikasi)."""
        for grid in (grid_system, NATIONAL_GRID):
            factors = self._by_grid.get(grid)
            if not factors:
                continue
            eligible = [f for f in factors if f.year <= year]
            f = eligible[-1] if eligible else factors[0]
            return f.factor_tco2_per_mwh, grid, f.year, f.is_verified
        return get_settings().fallback_emission_factor, "Fallback", None, False


@dataclass
class EmissionRow:
    project_id: int
    project_name: str
    technology: str
    grid_system: str
    year: int
    gwh: float
    equity_share_pct: float
    factor: float
    factor_grid: str
    factor_year: int | None
    factor_verified: bool
    avoided_tco2e: float
    scope1_tco2e: float
    scope2_tco2e: float
    scope3_tco2e: float
    net_avoided_tco2e: float
    avoided_equity_tco2e: float

    def dict(self) -> dict:
        return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in asdict(self).items()}


def compute_rows(db: Session, year: int | None = None) -> list[EmissionRow]:
    """Baris emisi per proyek-tahun, basis 100% proyek dan basis porsi ekuitas."""
    projects = {p.id: p for p in db.scalars(select(Project))}
    scopes = {s.technology: s for s in db.scalars(select(ScopeAssumption))}
    resolver = FactorResolver(db)
    rows: list[EmissionRow] = []
    # Tahun terkunci: angka diambil dari snapshot saat dikunci, tidak dihitung ulang.
    locked = {rp.year: rp.snapshot for rp in db.scalars(select(ReportingPeriod))}
    for yr, snap in locked.items():
        if year is None or yr == year:
            rows += [EmissionRow(**r) for r in snap.get("rows", [])]
    for (pid, yr), gwh in sorted(annual_production(db).items(), key=lambda kv: (kv[0][1], kv[0][0])):
        p = projects.get(pid)
        if p is None or yr in locked or (year is not None and yr != year):
            continue
        factor, grid, fyear, verified = resolver.resolve(p.grid_system, yr)
        sc = scopes.get(p.technology)
        s1, s2, s3 = scope_emissions(
            gwh,
            factor,
            sc.scope1_tco2e_per_gwh if sc else 0.0,
            sc.aux_import_pct if sc else 0.0,
            sc.scope3_tco2e_per_gwh if sc else 0.0,
        )
        avoided = avoided_emissions(gwh, factor)
        rows.append(
            EmissionRow(
                project_id=pid,
                project_name=p.name,
                technology=p.technology,
                grid_system=p.grid_system,
                year=yr,
                gwh=gwh,
                equity_share_pct=p.equity_share_pct,
                factor=factor,
                factor_grid=grid,
                factor_year=fyear,
                factor_verified=verified,
                avoided_tco2e=avoided,
                scope1_tco2e=s1,
                scope2_tco2e=s2,
                scope3_tco2e=s3,
                net_avoided_tco2e=avoided - (s1 + s2 + s3),
                avoided_equity_tco2e=avoided * p.equity_share_pct / 100,
            )
        )
    rows.sort(key=lambda r: (r.year, r.project_id))
    return rows


def summarize(rows: list[EmissionRow]) -> dict:
    gwh = sum(r.gwh for r in rows)
    avoided = sum(r.avoided_tco2e for r in rows)
    s1 = sum(r.scope1_tco2e for r in rows)
    s2 = sum(r.scope2_tco2e for r in rows)
    s3 = sum(r.scope3_tco2e for r in rows)
    return {
        "gwh": round(gwh, 3),
        "avoided_tco2e": round(avoided, 1),
        "avoided_equity_tco2e": round(sum(r.avoided_equity_tco2e for r in rows), 1),
        "scope1_tco2e": round(s1, 1),
        "scope2_tco2e": round(s2, 1),
        "scope3_tco2e": round(s3, 1),
        "net_avoided_tco2e": round(avoided - s1 - s2 - s3, 1),
        # Intensitas emisi operasional (Scope 1+2) per GWh yang diproduksi
        "intensity_tco2e_per_gwh": round((s1 + s2) / gwh, 2) if gwh else None,
        # Emisi dihindari per GWh = faktor emisi grid rata-rata tertimbang x 1.000
        "avoided_per_gwh": round(avoided / gwh, 1) if gwh else None,
        "unverified_factors": any(not r.factor_verified for r in rows),
    }


def latest_year(db: Session) -> int | None:
    years = [y for (_, y) in annual_production(db)]
    return max(years) if years else None
