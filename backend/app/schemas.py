"""Skema Pydantic: validasi input dan bentuk respons API."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Role = Literal["admin", "portfolio_manager", "esg_analyst", "viewer"]
Technology = Literal[
    "Solar PV", "Floating Solar", "Hydro", "Mini Hydro", "Wind", "Geothermal", "Biomass"
]
# Archived = proyek dilepas/dihentikan; riwayatnya dipertahankan, tidak dihitung di KPI portofolio
ProjectStatus = Literal["Development", "Construction", "Operation", "Archived"]
ChecklistStatus = Literal["full", "partial", "none", "na"]

TECHNOLOGIES: tuple[str, ...] = Technology.__args__  # type: ignore[attr-defined]
STATUSES: tuple[str, ...] = ProjectStatus.__args__  # type: ignore[attr-defined]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & users -----------------------------------------------------------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    can_view_investor: bool = False


class UserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "viewer"


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: Role | None = None
    is_active: bool | None = None


# --- JVC --------------------------------------------------------------------
class JVCBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    partner: str = Field(default="", max_length=255)
    established_year: int | None = Field(default=None, ge=1990, le=2100)
    description: str = ""


class JVCOut(JVCBase, ORM):
    id: int
    project_count: int = 0
    total_capacity_mw: float = 0.0


# --- Project ----------------------------------------------------------------
class ProjectBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    jvc_id: int
    province: str = Field(min_length=2, max_length=120)
    regency: str = Field(default="", max_length=120)
    latitude: float | None = Field(default=None, ge=-11.5, le=6.5)
    longitude: float | None = Field(default=None, ge=94.5, le=141.5)
    technology: Technology
    capacity_mw: float = Field(gt=0, le=5000)
    status: ProjectStatus
    cod_date: date | None = None
    cod_baseline_date: date | None = None
    ppa_tariff_usd_cent_kwh: float | None = Field(default=None, ge=0, le=100)
    ppa_tariff_idr_kwh: float | None = Field(default=None, ge=0, le=100000)
    source_ref: str = ""
    equity_share_pct: float = Field(default=51.0, ge=0, le=100)
    grid_system: str = Field(default="Nasional", min_length=2, max_length=60)
    es_category: Literal["A", "B", "C"] | None = None

    @field_validator("name", "province", "regency", "grid_system")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class ProjectUpdate(ProjectBase):
    pass


class ProjectOut(ProjectBase, ORM):
    id: int
    jvc_name: str = ""
    net_capacity_mw: float = 0.0
    updated_at: datetime | None = None


# --- Financial --------------------------------------------------------------
class FinancialIn(BaseModel):
    capex_usd_million: float | None = Field(default=None, ge=0)
    opex_usd_million_per_year: float | None = Field(default=None, ge=0)
    project_irr_pct: float | None = Field(default=None, ge=-50, le=100)
    equity_irr_pct: float | None = Field(default=None, ge=-50, le=100)
    lcoe_usd_cent_kwh: float | None = Field(default=None, ge=0, le=100)
    irr_basis: Literal["aktual", "estimasi"] = "estimasi"
    as_of: date | None = None
    notes: str = ""
    source_ref: str = ""


class FinancialOut(FinancialIn, ORM):
    project_id: int


# --- Production -------------------------------------------------------------
class ProductionIn(BaseModel):
    project_id: int
    period_year: int = Field(ge=2000, le=2100)
    period_month: int = Field(default=0, ge=0, le=12, description="0 = catatan tahunan")
    gwh: float = Field(ge=0)
    availability_pct: float | None = Field(default=None, ge=0, le=100)
    source_ref: str | None = None  # None = pertahankan nilai lama


class ProductionOut(ORM):
    id: int
    project_id: int
    project_name: str = ""
    period_year: int
    period_month: int
    gwh: float
    capacity_factor: float | None
    availability_pct: float | None = None
    source_ref: str = ""


# --- Emission factors -------------------------------------------------------
class EmissionFactorIn(BaseModel):
    grid_system: str = Field(min_length=2, max_length=60)
    year: int = Field(ge=2000, le=2100)
    factor_tco2_per_mwh: float = Field(ge=0, le=2.5)
    source: str = ""
    is_verified: bool = False


class EmissionFactorOut(EmissionFactorIn, ORM):
    id: int


class ScopeAssumptionIn(BaseModel):
    scope1_tco2e_per_gwh: float = Field(ge=0, le=1000)
    aux_import_pct: float = Field(ge=0, le=20)
    scope3_tco2e_per_gwh: float = Field(ge=0, le=1000)
    note: str = ""


class ScopeAssumptionOut(ScopeAssumptionIn, ORM):
    id: int
    technology: str


# --- Risk -------------------------------------------------------------------
class RiskIn(BaseModel):
    project_id: int
    assessed_on: date
    hazards: dict[str, int]
    notes: str = ""
    source_ref: str = ""

    @field_validator("hazards")
    @classmethod
    def _check_hazards(cls, v: dict[str, int]) -> dict[str, int]:
        from .services.risk import HAZARDS

        unknown = set(v) - set(HAZARDS)
        if unknown:
            raise ValueError(f"Kode bahaya tidak dikenal: {', '.join(sorted(unknown))}")
        if not v:
            raise ValueError("Minimal satu bahaya harus dinilai")
        if any(s not in (1, 2, 3) for s in v.values()):
            raise ValueError("Skor bahaya harus 1 (rendah), 2 (sedang) atau 3 (tinggi)")
        return v


class RiskOut(ORM):
    id: int
    project_id: int
    project_name: str = ""
    assessed_on: date
    hazards: dict[str, int]
    score: float
    level: str
    notes: str
    assessor: str


class ChecklistItemIn(BaseModel):
    code: str
    status: ChecklistStatus
    evidence: str = ""


class ChecklistUpdate(BaseModel):
    es_category: Literal["A", "B", "C"] | None = None
    items: list[ChecklistItemIn]


class AuditOut(ORM):
    id: int
    timestamp: datetime
    user_email: str
    action: str
    entity: str
    entity_id: str
    summary: str
    changes: dict | None


# --- Pengayaan: target, investor, metrik S dan G ----------------------------
Year = Field(ge=2000, le=2100)
NonNeg = Field(default=None, ge=0)


class TargetIn(BaseModel):
    project_id: int
    year: int = Year
    target_gwh_rkap: float | None = NonNeg
    p50_gwh: float | None = NonNeg
    p90_gwh: float | None = NonNeg
    target_availability_pct: float | None = Field(default=None, ge=0, le=100)
    monthly_gwh: list[float] | None = None
    source_ref: str = ""

    @field_validator("monthly_gwh")
    @classmethod
    def _twelve(cls, v: list[float] | None, info) -> list[float] | None:
        if v is None:
            return None
        if len(v) != 12 or any(x is None or x < 0 for x in v):
            raise ValueError("Target bulanan harus 12 angka tidak negatif (Jan-Des) atau dikosongkan seluruhnya")
        basis = info.data.get("target_gwh_rkap") or info.data.get("p50_gwh")
        if basis and abs(sum(v) - basis) > 0.05 * basis:
            raise ValueError(f"Jumlah target bulanan ({sum(v):.1f} GWh) berbeda lebih dari 5% dari target setahun ({basis:.1f} GWh)")
        return v

    @field_validator("p90_gwh")
    @classmethod
    def _p90_le_p50(cls, v: float | None, info) -> float | None:
        p50 = info.data.get("p50_gwh")
        if v is not None and p50 is not None and v > p50:
            raise ValueError("P90 tidak boleh lebih besar dari P50")
        return v


class JVCFinancialIn(BaseModel):
    jvc_id: int
    year: int = Year
    equity_paid_usd_million: float | None = NonNeg
    equity_unpaid_commitment_usd_million: float | None = NonNeg
    dividends_received_usd_million: float | None = NonNeg
    total_debt_usd_million: float | None = NonNeg
    dscr_actual: float | None = Field(default=None, ge=0, le=20)
    dscr_covenant_min: float | None = Field(default=None, ge=0, le=20)
    covenant_notes: str = ""
    source_ref: str = ""


class ESGMetricIn(BaseModel):
    project_id: int
    year: int = Year
    work_hours: float | None = NonNeg
    lti_count: int | None = NonNeg
    fatalities: int | None = NonNeg
    workforce_total: int | None = NonNeg
    workforce_local: int | None = NonNeg
    workforce_female: int | None = NonNeg
    grievances_received: int | None = NonNeg
    grievances_resolved: int | None = NonNeg
    land_acquired_ha: float | None = NonNeg
    households_affected: int | None = NonNeg
    water_m3: float | None = NonNeg
    hazardous_waste_ton: float | None = NonNeg
    environmental_incidents: int | None = NonNeg
    csr_idr_million: float | None = NonNeg
    tkdn_pct: float | None = Field(default=None, ge=0, le=100)
    source_ref: str = ""

    @field_validator("workforce_local", "workforce_female")
    @classmethod
    def _le_total(cls, v: int | None, info) -> int | None:
        total = info.data.get("workforce_total")
        if v is not None and total is not None and v > total:
            raise ValueError("tidak boleh melebihi workforce_total")
        return v


class LockIn(BaseModel):
    note: str = Field(default="", max_length=500)


class ReviewIn(BaseModel):
    note: str = Field(default="", max_length=500)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ExchangeRateIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    usd_idr: float = Field(gt=1000, lt=100000)
    source_ref: str = ""


class GovernanceIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    directors_total: int | None = Field(default=None, ge=0)
    directors_female: int | None = Field(default=None, ge=0)
    commissioners_total: int | None = Field(default=None, ge=0)
    commissioners_independent: int | None = Field(default=None, ge=0)
    anticorruption_training_pct: float | None = Field(default=None, ge=0, le=100)
    code_of_conduct_signed_pct: float | None = Field(default=None, ge=0, le=100)
    whistleblower_reports_received: int | None = Field(default=None, ge=0)
    whistleblower_reports_resolved: int | None = Field(default=None, ge=0)
    corruption_cases: int | None = Field(default=None, ge=0)
    regulatory_sanctions: int | None = Field(default=None, ge=0)
    source_ref: str = ""

    @field_validator("directors_female")
    @classmethod
    def _d(cls, v, info):
        t = info.data.get("directors_total")
        if v is not None and t is not None and v > t:
            raise ValueError("tidak boleh melebihi directors_total")
        return v

    @field_validator("commissioners_independent")
    @classmethod
    def _c(cls, v, info):
        t = info.data.get("commissioners_total")
        if v is not None and t is not None and v > t:
            raise ValueError("tidak boleh melebihi commissioners_total")
        return v
