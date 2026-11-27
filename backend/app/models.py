"""Model data inti: Users, JVCs, Projects, ProductionRecords, EmissionFactors,
RiskAssessments — ditambah tabel pendukung (finansial, asumsi scope, checklist, audit)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    LargeBinary,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Token yang diterbitkan sebelum waktu ini ditolak (ganti/reset kata sandi)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JVC(Base):
    __tablename__ = "jvcs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    partner: Mapped[str] = mapped_column(String(255), default="")
    established_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    projects: Mapped[list[Project]] = relationship(back_populates="jvc")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    jvc_id: Mapped[int] = mapped_column(ForeignKey("jvcs.id"), index=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    province: Mapped[str] = mapped_column(String(120))
    regency: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    technology: Mapped[str] = mapped_column(String(40), index=True)
    capacity_mw: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), index=True)
    cod_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Rencana COD awal (baseline FID/RKAP) untuk mengukur pergeseran jadwal
    cod_baseline_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ppa_tariff_usd_cent_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    # PPA berdenominasi Rupiah: isi tarif Rp/kWh; konversi memakai tabel kurs tahunan
    ppa_tariff_idr_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")
    equity_share_pct: Mapped[float] = mapped_column(Float, default=51.0)
    grid_system: Mapped[str] = mapped_column(String(60), default="Nasional")
    es_category: Mapped[str | None] = mapped_column(String(1), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    jvc: Mapped[JVC] = relationship(back_populates="projects")
    production: Mapped[list[ProductionRecord]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    financial: Mapped[FinancialSnapshot | None] = relationship(
        back_populates="project", cascade="all, delete-orphan", uselist=False
    )
    risks: Mapped[list[RiskAssessment]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    checklist: Mapped[list[ChecklistItem]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProductionRecord(Base):
    """Produksi per periode. period_month = 0 berarti catatan tahunan."""

    __tablename__ = "production_records"
    __table_args__ = (
        UniqueConstraint("project_id", "period_year", "period_month", name="uq_production_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    period_year: Mapped[int] = mapped_column(Integer, index=True)
    period_month: Mapped[int] = mapped_column(Integer, default=0)
    gwh: Mapped[float] = mapped_column(Float)
    capacity_factor: Mapped[float | None] = mapped_column(Float, nullable=True)
    availability_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped[Project] = relationship(back_populates="production")


class EmissionFactor(Base):
    """Faktor emisi grid (tCO2/MWh) per sistem ketenagalistrikan dan tahun."""

    __tablename__ = "emission_factors"
    __table_args__ = (UniqueConstraint("grid_system", "year", name="uq_factor_grid_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    grid_system: Mapped[str] = mapped_column(String(60), index=True)
    year: Mapped[int] = mapped_column(Integer)
    factor_tco2_per_mwh: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(Text, default="")
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class ScopeAssumption(Base):
    """Asumsi sederhana emisi proyek (Scope 1/2/3) per teknologi."""

    __tablename__ = "scope_assumptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    technology: Mapped[str] = mapped_column(String(40), unique=True)
    scope1_tco2e_per_gwh: Mapped[float] = mapped_column(Float, default=0.0)
    aux_import_pct: Mapped[float] = mapped_column(Float, default=0.0)
    scope3_tco2e_per_gwh: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[str] = mapped_column(Text, default="")


class FinancialSnapshot(Base):
    __tablename__ = "financial_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), unique=True)
    capex_usd_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    opex_usd_million_per_year: Mapped[float | None] = mapped_column(Float, nullable=True)
    project_irr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    equity_irr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    lcoe_usd_cent_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    irr_basis: Mapped[str] = mapped_column(String(12), default="estimasi")
    as_of: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")

    project: Mapped[Project] = relationship(back_populates="financial")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    assessed_on: Mapped[date] = mapped_column(Date)
    hazards: Mapped[dict] = mapped_column(JSON)  # {kode_bahaya: skor 1-3}
    score: Mapped[float] = mapped_column(Float)
    level: Mapped[str] = mapped_column(String(10))  # Low / Medium / High
    notes: Mapped[str] = mapped_column(Text, default="")
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")
    assessor: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped[Project] = relationship(back_populates="risks")


class ChecklistItem(Base):
    """Checklist uji tuntas ESG berbasis Equator Principles (EP4), input manual."""

    __tablename__ = "checklist_items"
    __table_args__ = (UniqueConstraint("project_id", "code", name="uq_checklist_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    code: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(10), default="none")  # full/partial/none/na
    evidence: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    project: Mapped[Project] = relationship(back_populates="checklist")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_email: Mapped[str] = mapped_column(String(255), default="system")
    action: Mapped[str] = mapped_column(String(20))  # create / update / delete / import / login
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ProjectTarget(Base):
    """Target produksi tahunan: RKAP dan hasil studi energy yield (P50/P90)."""

    __tablename__ = "project_targets"
    __table_args__ = (UniqueConstraint("project_id", "year", name="uq_target_project_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    target_gwh_rkap: Mapped[float | None] = mapped_column(Float, nullable=True)
    p50_gwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    p90_gwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_availability_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 12 angka target bulanan (GWh), opsional; bila ada, dipakai untuk target prorata
    monthly_gwh: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")


class JVCFinancial(Base):
    """Sudut pandang investor per JVC per tahun: ekuitas, dividen, utang, kovenan."""

    __tablename__ = "jvc_financials"
    __table_args__ = (UniqueConstraint("jvc_id", "year", name="uq_jvcfin_jvc_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    jvc_id: Mapped[int] = mapped_column(ForeignKey("jvcs.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    equity_paid_usd_million: Mapped[float | None] = mapped_column(Float, nullable=True)  # kumulatif s.d. akhir tahun
    equity_unpaid_commitment_usd_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    dividends_received_usd_million: Mapped[float | None] = mapped_column(Float, nullable=True)  # dalam tahun itu
    total_debt_usd_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    dscr_actual: Mapped[float | None] = mapped_column(Float, nullable=True)
    dscr_covenant_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    covenant_notes: Mapped[str] = mapped_column(Text, default="")
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")


class ESGMetric(Base):
    """Metrik sosial, lingkungan non-karbon, dan tata kelola per proyek per tahun."""

    __tablename__ = "esg_metrics"
    __table_args__ = (UniqueConstraint("project_id", "year", name="uq_esgmetric_project_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    work_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    lti_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fatalities: Mapped[int | None] = mapped_column(Integer, nullable=True)
    workforce_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    workforce_local: Mapped[int | None] = mapped_column(Integer, nullable=True)
    workforce_female: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grievances_received: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grievances_resolved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    land_acquired_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    households_affected: Mapped[int | None] = mapped_column(Integer, nullable=True)
    water_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    hazardous_waste_ton: Mapped[float | None] = mapped_column(Float, nullable=True)
    environmental_incidents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    csr_idr_million: Mapped[float | None] = mapped_column(Float, nullable=True)
    tkdn_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Jejak bukti: nama berkas / tautan / halaman asal angka
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")


class ReportingPeriod(Base):
    """Periode pelaporan yang dikunci. Snapshot menyimpan angka emisi saat dikunci,
    sehingga perubahan faktor emisi atau data sesudahnya tidak mengubah angka terlapor."""

    __tablename__ = "reporting_periods"

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer, unique=True)
    locked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locked_by: Mapped[str] = mapped_column(String(255))
    note: Mapped[str] = mapped_column(Text, default="")
    snapshot: Mapped[dict] = mapped_column(JSON)


class ChangeRequest(Base):
    """Maker-checker: perubahan yang diajukan dan menunggu persetujuan pengguna lain."""

    __tablename__ = "change_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[str] = mapped_column(Text, default="")
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending/approved/rejected/cancelled
    requested_by: Mapped[str] = mapped_column(String(255))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default="")


class FinancialHistory(Base):
    """Nilai ringkasan finansial sebelum setiap perubahan (jejak versi)."""

    __tablename__ = "financial_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    recorded_by: Mapped[str] = mapped_column(String(255))
    values: Mapped[dict] = mapped_column(JSON)


class Attachment(Base):
    """Dokumen bukti. Disimpan di basis data agar ikut tercadangkan bersama datanya."""

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(40), index=True)   # project / jvc / corporate
    entity_id: Mapped[int] = mapped_column(Integer, index=True)   # 0 untuk corporate
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(Text, default="")
    uploaded_by: Mapped[str] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    data: Mapped[bytes] = mapped_column(LargeBinary)


class ExchangeRate(Base):
    """Kurs rata-rata tahunan USD/IDR untuk konversi tarif PPA Rupiah."""

    __tablename__ = "exchange_rates"

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer, unique=True)
    usd_idr: Mapped[float] = mapped_column(Float)
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")


class GovernanceMetric(Base):
    """Metrik tata kelola tingkat korporat (PLN NR), satu baris per tahun."""

    __tablename__ = "governance_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(Integer, unique=True)
    directors_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    directors_female: Mapped[int | None] = mapped_column(Integer, nullable=True)
    commissioners_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    commissioners_independent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    anticorruption_training_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    code_of_conduct_signed_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    whistleblower_reports_received: Mapped[int | None] = mapped_column(Integer, nullable=True)
    whistleblower_reports_resolved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    corruption_cases: Mapped[int | None] = mapped_column(Integer, nullable=True)
    regulatory_sanctions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_ref: Mapped[str] = mapped_column(Text, default="", server_default="")
