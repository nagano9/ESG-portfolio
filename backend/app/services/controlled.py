"""Tindakan terkendali (wajib maker-checker bila APPROVAL_REQUIRED aktif).

Dipilih karena langsung menggerakkan angka terlapor atau tidak dapat dibatalkan:
faktor emisi, asumsi scope, data produksi, dan penghapusan proyek.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from sqlalchemy import func

from ..models import JVC, EmissionFactor, ProductionRecord, Project, ScopeAssumption, User
from ..schemas import EmissionFactorIn, ProductionIn, ProjectBase, ScopeAssumptionIn
from ..security import ROLE_ESG, ROLE_PORTFOLIO
from .approvals import Outcome, merge_patch, register
from .emissions import capacity_factor, period_hours
from .periods import assert_open, locked_years


def _period(year: int, month: int) -> str:
    return f"{year}" + (f"-{month:02d}" if month else " (tahunan)")


# --- Faktor emisi dan asumsi scope ------------------------------------------
@register("emission_factor.save", "Faktor emisi grid", ROLE_ESG)
def factor_save(db: Session, user: User, p: dict) -> Outcome:
    fid = p.get("id")
    f = db.get(EmissionFactor, fid) if fid else None
    if fid and f is None:
        raise ValueError("Faktor emisi tidak ditemukan")
    current = {k: getattr(f, k) for k in EmissionFactorIn.model_fields} if f else {}
    body = EmissionFactorIn(**(merge_patch(current, p, "Faktor emisi") if f else p["changes"]))
    dup = select(EmissionFactor).where(EmissionFactor.grid_system == body.grid_system, EmissionFactor.year == body.year)
    if fid:
        dup = dup.where(EmissionFactor.id != fid)
    if db.scalar(dup):
        raise ValueError("Faktor emisi untuk sistem dan tahun tersebut sudah ada")
    label = f"{body.grid_system} {body.year}"
    if f:
        changes = audit.diff(current, body.model_dump())
        for k, v in body.model_dump().items():
            setattr(f, k, v)
        audit.record(db, user, "update", "emission_factor", f.id, label, changes)
    else:
        f = EmissionFactor(**body.model_dump())
        db.add(f)
        db.flush()
        changes = {"factor_tco2_per_mwh": {"dari": None, "ke": f.factor_tco2_per_mwh}, "is_verified": {"dari": None, "ke": f.is_verified}}
        audit.record(db, user, "create", "emission_factor", f.id, label, changes)
    return Outcome(f, f"{'Ubah' if fid else 'Tambah'} faktor emisi {label}", changes)


@register("emission_factor.delete", "Hapus faktor emisi", ROLE_ESG)
def factor_delete(db: Session, user: User, p: dict) -> Outcome:
    f = db.get(EmissionFactor, p["id"])
    if f is None:
        raise ValueError("Faktor emisi tidak ditemukan")
    label, changes = f"{f.grid_system} {f.year}", {"factor_tco2_per_mwh": {"dari": f.factor_tco2_per_mwh, "ke": None}}
    audit.record(db, user, "delete", "emission_factor", f.id, label, changes)
    db.delete(f)
    return Outcome(None, f"Hapus faktor emisi {label}", changes)


@register("scope_assumption.update", "Asumsi emisi proyek", ROLE_ESG)
def scope_update(db: Session, user: User, p: dict) -> Outcome:
    s = db.get(ScopeAssumption, p["id"])
    if s is None:
        raise ValueError("Asumsi tidak ditemukan")
    current = {k: getattr(s, k) for k in ScopeAssumptionIn.model_fields}
    body = ScopeAssumptionIn(**merge_patch(current, p, "Asumsi scope"))
    changes = audit.diff(current, body.model_dump())
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    audit.record(db, user, "update", "scope_assumption", s.id, s.technology, changes)
    return Outcome(s, f"Ubah asumsi Scope 1/2/3 {s.technology}", changes)


# --- Produksi ---------------------------------------------------------------
def upsert_record(db: Session, project: Project, year: int, month: int, gwh: float, extra: dict | None = None) -> tuple[ProductionRecord, bool]:
    """Validasi + simpan satu catatan produksi. Mengembalikan (record, baru?).
    extra: kolom opsional (availability_pct, source_ref) — hanya kunci yang ada yang ditulis."""
    assert_open(db, year)
    cf = capacity_factor(gwh, project.capacity_mw, year, month)
    if cf is not None and cf > 1.0:
        max_gwh = project.capacity_mw * period_hours(year, month) / 1000
        raise ValueError(
            f"Produksi {gwh:g} GWh melampaui batas fisik {max_gwh:.2f} GWh untuk kapasitas "
            f"{project.capacity_mw:g} MW pada periode ini (capacity factor > 100%)"
        )
    if project.cod_date and year < project.cod_date.year:
        raise ValueError(f"Periode {year} mendahului tahun COD proyek ({project.cod_date.year})")
    rec = db.scalar(
        select(ProductionRecord).where(
            ProductionRecord.project_id == project.id,
            ProductionRecord.period_year == year,
            ProductionRecord.period_month == month,
        )
    )
    created = rec is None
    if rec is None:
        rec = ProductionRecord(project_id=project.id, period_year=year, period_month=month, gwh=gwh)
        db.add(rec)
    rec.gwh = gwh
    rec.capacity_factor = cf
    for k, v in (extra or {}).items():
        if k == "availability_pct" and v is not None and not 0 <= v <= 100:
            raise ValueError("availability_pct harus antara 0 dan 100")
        setattr(rec, k, v if v is not None or k != "source_ref" else "")
    if not (rec.source_ref or "").strip():
        raise ValueError("Sumber dokumen wajib diisi untuk setiap catatan produksi (kolom sumber_dokumen / source_ref)")
    return rec, created


@register("production.save", "Data produksi", ROLE_PORTFOLIO)
def production_save(db: Session, user: User, p: dict) -> Outcome:
    body = ProductionIn(**p)
    project = db.get(Project, body.project_id)
    if project is None:
        raise ValueError("Proyek tidak ditemukan")
    old = db.scalar(select(ProductionRecord.gwh).where(
        ProductionRecord.project_id == body.project_id, ProductionRecord.period_year == body.period_year,
        ProductionRecord.period_month == body.period_month))
    extra: dict = {"availability_pct": body.availability_pct}
    if body.source_ref is not None:
        extra["source_ref"] = body.source_ref.strip()
    rec, created = upsert_record(db, project, body.period_year, body.period_month, body.gwh, extra)
    db.flush()
    label, changes = f"{project.name} · {_period(body.period_year, body.period_month)}", {"gwh": {"dari": old, "ke": body.gwh}}
    if body.source_ref:
        changes["sumber"] = {"dari": None, "ke": body.source_ref.strip()}
    audit.record(db, user, "create" if created else "update", "production", rec.id, label, changes)
    return Outcome(rec, f"Produksi {label}", changes)


@register("production.delete", "Hapus data produksi", ROLE_PORTFOLIO)
def production_delete(db: Session, user: User, p: dict) -> Outcome:
    rec = db.get(ProductionRecord, p["id"])
    if rec is None:
        raise ValueError("Catatan produksi tidak ditemukan")
    assert_open(db, rec.period_year)
    label, changes = f"{rec.project.name} · {_period(rec.period_year, rec.period_month)}", {"gwh": {"dari": rec.gwh, "ke": None}}
    audit.record(db, user, "delete", "production", rec.id, label, changes)
    db.delete(rec)
    return Outcome(None, f"Hapus produksi {label}", changes)


@register("production.import", "Impor data produksi", ROLE_PORTFOLIO)
def production_import(db: Session, user: User, p: dict) -> Outcome:
    from . import importer

    res = importer.import_production(db, p["rows"], dry_run=False, defer=True)
    if res["errors"]:
        first = res["errors"][0]
        raise ValueError(f"{len(res['errors'])} baris tidak lagi valid; baris {first['row']}: {first['message']}")
    summary = f"Impor produksi {p.get('filename', '')}: {res['created']} baru, {res['updated']} diperbarui"
    audit.record(db, user, "import", "production", p.get("filename", ""), summary)
    return Outcome(res, summary, {"baris": {"dari": None, "ke": res["total_rows"]}})


# --- Proyek -----------------------------------------------------------------
@register("project.delete", "Hapus proyek", ROLE_PORTFOLIO)
def project_delete(db: Session, user: User, p: dict) -> Outcome:
    project = db.get(Project, p["id"])
    if project is None:
        raise ValueError("Proyek tidak ditemukan")
    frozen = sorted({r.period_year for r in project.production} & locked_years(db))
    if frozen:
        raise ValueError(
            f"Proyek memiliki data produksi pada periode terkunci ({', '.join(map(str, frozen))}) sehingga tidak dapat dihapus. "
            "Ubah statusnya menjadi Diarsipkan agar riwayatnya tetap utuh")
    n = len(project.production)
    summary = f"Hapus proyek {project.name} beserta {n} catatan produksi, data finansial, dan risikonya"
    audit.record(db, user, "delete", "project", project.id, project.name, {"capacity_mw": {"dari": project.capacity_mw, "ke": None}})
    db.delete(project)
    return Outcome(None, summary, {"catatan_produksi": {"dari": n, "ke": 0}})


# Field proyek yang langsung menggerakkan angka terlapor: sistem grid menentukan faktor emisi,
# porsi ekuitas menentukan emisi atribusi PLN NR, kapasitas menentukan capacity factor.
SENSITIVE_PROJECT_FIELDS = ("grid_system", "equity_share_pct", "capacity_mw")
PROJECT_FIELDS = list(ProjectBase.model_fields)


def validate_project(db: Session, body: ProjectBase, project_id: int | None = None) -> None:
    if db.get(JVC, body.jvc_id) is None:
        raise ValueError("JVC tidak ditemukan")
    dup = select(Project).where(func.lower(Project.name) == body.name.lower())
    if project_id:
        dup = dup.where(Project.id != project_id)
    if db.scalar(dup):
        raise ValueError("Nama proyek sudah digunakan")
    if body.status == "Operation" and body.cod_date is None:
        raise ValueError("Proyek berstatus Operation wajib memiliki tanggal COD")
    if (body.latitude is None) != (body.longitude is None):
        raise ValueError("Latitude dan longitude harus diisi berpasangan")
    if body.ppa_tariff_usd_cent_kwh is not None and body.ppa_tariff_idr_kwh is not None:
        raise ValueError("Isi tarif PPA dalam USD atau Rupiah, tidak keduanya")


@register("project.update", "Ubah data proyek yang memengaruhi angka terlapor", ROLE_PORTFOLIO)
def project_update(db: Session, user: User, p: dict) -> Outcome:
    project = db.get(Project, p["id"])
    if project is None:
        raise ValueError("Proyek tidak ditemukan")
    before = {f: getattr(project, f) for f in PROJECT_FIELDS}
    body = ProjectBase(**merge_patch(before, p, project.name))
    validate_project(db, body, project.id)
    for k, v in body.model_dump().items():
        setattr(project, k, v)
    if before["capacity_mw"] != body.capacity_mw:  # capacity factor mengikuti kapasitas baru, kecuali tahun terkunci
        frozen = locked_years(db)
        for r in (x for x in project.production if x.period_year not in frozen):
            r.capacity_factor = capacity_factor(r.gwh, project.capacity_mw, r.period_year, r.period_month)
    changes = audit.diff(before, body.model_dump())
    audit.record(db, user, "update", "project", project.id, project.name, changes)
    touched = [f for f in SENSITIVE_PROJECT_FIELDS if f in changes]
    return Outcome(project, f"Ubah {project.name}: {', '.join(touched) or 'data proyek'}", changes)


@register("project.import", "Impor data proyek", ROLE_PORTFOLIO)
def project_import(db: Session, user: User, p: dict) -> Outcome:
    from . import importer

    res = importer.import_projects(db, p["rows"], dry_run=False, defer=True)
    if res["errors"]:
        first = res["errors"][0]
        raise ValueError(f"{len(res['errors'])} baris tidak lagi valid; baris {first['row']}: {first['message']}")
    summary = f"Impor proyek {p.get('filename', '')}: {res['created']} baru, {res['updated']} diperbarui"
    audit.record(db, user, "import", "projects", p.get("filename", ""), summary)
    return Outcome(res, summary, {"baris": {"dari": None, "ke": res["total_rows"]}})
