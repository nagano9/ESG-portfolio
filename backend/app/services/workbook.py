"""Pengisian awal: satu workbook Excel multi-sheet -> basis data, sekali unggah.

Workbook adalah "kontrak data": templatnya dibangkitkan dari spesifikasi SHEETS di
bawah, dan pengimpor membaca spesifikasi yang sama, sehingga keduanya tidak bisa
menyimpang. Urutan sheet mengikuti ketergantungan (JVC -> Proyek -> sisanya).
Seluruh berkas bersifat all-or-nothing.
"""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models import (
    JVC,
    EmissionFactor,
    ESGMetric,
    FinancialSnapshot,
    GovernanceMetric,
    JVCFinancial,
    Project,
    ProjectTarget,
    RiskAssessment,
)
from ..schemas import (
    STATUSES,
    TECHNOLOGIES,
    EmissionFactorIn,
    ESGMetricIn,
    FinancialIn,
    GovernanceIn,
    JVCBase,
    JVCFinancialIn,
    TargetIn,
)
from . import importer as imp
from .importer import _blank, _date, _num, _pydantic_msg
from .risk import HAZARDS, score_hazards

SOURCE_COL = "sumber_dokumen"
GRIDS = ["Jamali", "Sumatera", "Kalimantan", "Sulawesi", "Nasional"]
YES = {"ya", "y", "yes", "true", "1", "terverifikasi"}

# (kolom, wajib, keterangan, contoh)
Col = tuple[str, bool, str, Any]
SHEETS: list[tuple[str, str, list[Col]]] = [
    ("JVC", "Satu baris per Joint Venture Company.", [
        ("name", True, "Nama badan hukum JVC, persis sesuai akta", "PT Contoh Energi Surya"),
        ("partner", False, "Nama mitra pemegang saham selain PLN NR", "Mitra Strategis"),
        ("established_year", False, "Tahun pendirian (4 digit)", 2024),
        ("description", False, "Keterangan singkat", ""),
    ]),
    ("Proyek", "Satu baris per proyek. jvc_name harus sama persis dengan sheet JVC.", [
        ("name", True, "Nama proyek (unik)", "PLTS Terapung Contoh"),
        ("jvc_name", True, "Nama JVC pemilik proyek", "PT Contoh Energi Surya"),
        ("province", True, "Provinsi", "Jawa Tengah"),
        ("regency", False, "Kabupaten/Kota", "Kabupaten Wonogiri"),
        ("latitude", False, "Derajat desimal, -11,5 s.d. 6,5 (isi berpasangan dengan longitude)", -7.85),
        ("longitude", False, "Derajat desimal, 94,5 s.d. 141,5", 110.92),
        ("technology", True, "Pilih dari daftar", "Floating Solar"),
        ("capacity_mw", True, "Kapasitas terpasang, MW (MWac untuk PLTS)", 40),
        ("status", True, "Development / Construction / Operation", "Development"),
        ("cod_date", False, "Tanggal COD aktual atau rencana terkini, YYYY-MM-DD. Wajib bila status Operation", "2028-06-30"),
        ("cod_baseline_date", False, "Rencana COD awal (baseline FID/RKAP), untuk mengukur pergeseran jadwal", "2028-03-31"),
        ("ppa_tariff_usd_cent_kwh", False, "Tarif PPA, USD sen per kWh. Kosongkan bila PPA berdenominasi Rupiah", 5.8),
        ("ppa_tariff_idr_kwh", False, "Tarif PPA, Rp per kWh, HANYA bila PPA berdenominasi Rupiah (jangan isi keduanya)", ""),
        ("equity_share_pct", False, "Porsi ekuitas PLN NR, 0-100 (kosong = 51)", 51),
        ("grid_system", False, "Sistem ketenagalistrikan; menentukan faktor emisi (kosong = Nasional)", "Jamali"),
        ("es_category", False, "Kategori lingkungan dan sosial: A, B atau C", "B"),
    ]),
    ("Produksi", "Satu baris per proyek per periode. Jangan mengisi bulanan dan tahunan untuk tahun yang sama.", [
        ("project_name", True, "Nama proyek, persis sesuai sheet Proyek", "PLTS Terapung Contoh"),
        ("period_year", True, "Tahun (4 digit)", 2025),
        ("period_month", False, "1-12 untuk bulanan; 0 atau kosong untuk satu angka tahunan", 1),
        ("gwh", True, "Energi dalam GWh (bukan MWh/kWh). Idealnya kWh ekspor di titik transaksi", 5.2),
        ("availability_pct", False, "Availability aktual periode itu, persen (0-100)", 99.1),
    ]),
    ("Finansial", "Satu baris per proyek (angka terkini). Baris yang sudah ada akan ditimpa.", [
        ("project_name", True, "Nama proyek", "PLTS Terapung Contoh"),
        ("capex_usd_million", False, "Total CAPEX proyek, USD juta (basis 100%)", 38.0),
        ("opex_usd_million_per_year", False, "OPEX tahunan, USD juta", 0.7),
        ("project_irr_pct", False, "IRR proyek, persen", 9.2),
        ("equity_irr_pct", False, "IRR ekuitas, persen", 11.8),
        ("lcoe_usd_cent_kwh", False, "LCOE, USD sen per kWh", 5.6),
        ("irr_basis", False, "aktual atau estimasi (kosong = estimasi)", "estimasi"),
        ("as_of", False, "Tanggal posisi angka, YYYY-MM-DD", "2026-09-30"),
        ("notes", False, "Asumsi kunci: tingkat diskonto, kurs, versi model", ""),
    ]),
    ("FaktorEmisi", "Faktor emisi grid resmi. Isi HANYA dari publikasi DJK-ESDM; baris (sistem, tahun) yang sama ditimpa.", [
        ("grid_system", True, "Nama sistem ketenagalistrikan", "Jamali"),
        ("year", True, "Tahun faktor emisi", 2023),
        ("factor_tco2_per_mwh", True, "tCO2/MWh, 0-2,5", "<angka resmi>"),
        ("source", False, "Judul dokumen, penerbit, tahun, halaman. Wajib bila is_verified = ya", ""),
        ("is_verified", False, "ya bila sudah dicek ke dokumen resmi; selain itu tidak", "tidak"),
    ]),
    ("Risiko", "Satu baris per proyek per tanggal penilaian. Skor bahaya: 1 rendah, 2 sedang, 3 tinggi.", [
        ("project_name", True, "Nama proyek", "PLTS Terapung Contoh"),
        ("assessed_on", True, "Tanggal penilaian, YYYY-MM-DD", "2026-06-30"),
        *[(code, True, f"{label} (1-3)", 1) for code, label in HAZARDS.items()],
        ("notes", False, "Dasar penilaian", ""),
    ]),
    ("Target", "Satu baris per proyek per tahun. Dasar tampilan Target vs Aktual.", [
        ("project_name", True, "Nama proyek", "PLTS Terapung Contoh"),
        ("year", True, "Tahun target", 2026),
        ("target_gwh_rkap", False, "Target produksi RKAP setahun penuh, GWh", 62.0),
        ("p50_gwh", False, "Produksi P50 dari studi energy yield, GWh per tahun", 63.5),
        ("p90_gwh", False, "Produksi P90, GWh per tahun (harus <= P50)", 58.0),
        ("target_availability_pct", False, "Target availability, persen", 98.5),
        *[(f"m{i:02d}", False, f"Target bulan ke-{i} (GWh). Opsional; isi kedua belas bulan atau kosongkan semua", "") for i in range(1, 13)],
    ]),
    ("InvestorJVC", "Satu baris per JVC per tahun. Angka porsi PLN NR, USD juta.", [
        ("jvc_name", True, "Nama JVC, persis sesuai sheet JVC", "PT Contoh Energi Surya"),
        ("year", True, "Tahun buku", 2025),
        ("equity_paid_usd_million", False, "Ekuitas PLN NR yang sudah disetor, KUMULATIF s.d. akhir tahun", 9.5),
        ("equity_unpaid_commitment_usd_million", False, "Komitmen ekuitas PLN NR yang belum disetor", 1.0),
        ("dividends_received_usd_million", False, "Dividen yang diterima PLN NR DALAM tahun itu", 0.6),
        ("total_debt_usd_million", False, "Saldo utang JVC akhir tahun (basis 100%)", 28.0),
        ("dscr_actual", False, "DSCR aktual sesuai compliance certificate", 1.42),
        ("dscr_covenant_min", False, "DSCR minimum menurut perjanjian kredit", 1.20),
        ("covenant_notes", False, "Kovenan lain dan statusnya", ""),
    ]),
    ("MetrikESG", "Satu baris per proyek per tahun. Metrik sosial, lingkungan non-karbon, tata kelola.", [
        ("project_name", True, "Nama proyek", "PLTS Terapung Contoh"),
        ("year", True, "Tahun pelaporan", 2025),
        ("work_hours", False, "Total jam kerja (karyawan + kontraktor)", 180000),
        ("lti_count", False, "Jumlah lost time injury", 0),
        ("fatalities", False, "Jumlah fatalitas", 0),
        ("workforce_total", False, "Total tenaga kerja akhir tahun", 85),
        ("workforce_local", False, "Tenaga kerja lokal (<= total)", 60),
        ("workforce_female", False, "Pekerja perempuan (<= total)", 14),
        ("grievances_received", False, "Pengaduan masyarakat diterima", 3),
        ("grievances_resolved", False, "Pengaduan masyarakat diselesaikan", 3),
        ("land_acquired_ha", False, "Lahan dibebaskan, hektare", 0),
        ("households_affected", False, "Kepala keluarga terdampak", 0),
        ("water_m3", False, "Konsumsi air, m3", 1200),
        ("hazardous_waste_ton", False, "Limbah B3 dihasilkan, ton", 0.4),
        ("environmental_incidents", False, "Insiden lingkungan tercatat", 0),
        ("csr_idr_million", False, "Belanja CSR/TJSL, Rp juta", 450),
        ("tkdn_pct", False, "TKDN proyek, persen", 42.0),
    ]),
    ("TataKelola", "Satu baris per tahun, tingkat korporat PLN NR (bukan per proyek).", [
        ("year", True, "Tahun pelaporan", 2025),
        ("directors_total", False, "Jumlah anggota direksi akhir tahun", 4),
        ("directors_female", False, "Direksi perempuan (<= total)", 1),
        ("commissioners_total", False, "Jumlah anggota dewan komisaris", 4),
        ("commissioners_independent", False, "Komisaris independen (<= total)", 2),
        ("anticorruption_training_pct", False, "Karyawan yang sudah mengikuti pelatihan antikorupsi, persen", 96.0),
        ("code_of_conduct_signed_pct", False, "Karyawan yang menandatangani pedoman perilaku, persen", 100.0),
        ("whistleblower_reports_received", False, "Laporan WBS diterima", 2),
        ("whistleblower_reports_resolved", False, "Laporan WBS diselesaikan", 2),
        ("corruption_cases", False, "Kasus korupsi terkonfirmasi", 0),
        ("regulatory_sanctions", False, "Sanksi regulator atas ketidakpatuhan", 0),
    ]),
]
SHEET_KEYS = {name.lower(): name for name, _, _ in SHEETS}


# --- Templat ----------------------------------------------------------------
def build_template() -> bytes:
    wb = Workbook()
    guide = wb.active
    guide.title = "Petunjuk"
    navy, muted = "00507C", "407C9D"
    lines: list[tuple[str, bool]] = [
        ("PLN NR Green Portfolio — Templat Pengisian Awal", True),
        ("", False),
        ("1. Isi sheet sesuai urutan dari kiri ke kanan (JVC dan Proyek lebih dulu). Sheet yang dikosongkan dilewati.", False),
        ("2. Jangan mengubah nama sheet maupun baris judul kolom (baris 1). Data mulai baris 2.", False),
        ("3. Judul kolom berwarna navy = wajib; biru muda = opsional. Arahkan kursor ke judul kolom untuk keterangannya.", False),
        ("4. Kosongkan sel bila datanya tidak ada. JANGAN mengisi perkiraan: angka kosong lebih baik daripada angka salah.", False),
        ("5. Kolom sumber_dokumen ikut tersimpan sebagai jejak bukti per baris: isi nama berkas / tautan / halaman asal angka.", False),
        ("6. Angka boleh berformat Indonesia (1.234,5). Tanggal: YYYY-MM-DD.", False),
        ("7. Unggah di menu Impor Data > Pengisian Awal: tekan Validasi dulu, perbaiki galat, baru Impor.", False),
        ("8. Bila ada satu baris gagal di sheet mana pun, tidak ada data yang tersimpan.", False),
        ("", False),
        ("Contoh isi per sheet", True),
    ]
    for name, desc, cols in SHEETS:
        lines.append((f"{name}: {desc}", False))
        lines.append(("   " + " | ".join(f"{c[0]}={c[3]}" for c in cols if c[3] != ""), False))
    for text, bold in lines:
        guide.append([text])
        guide.cell(guide.max_row, 1).font = Font(bold=bold, color=navy, size=14 if bold and guide.max_row == 1 else 11)
        guide.cell(guide.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    guide.column_dimensions["A"].width = 150

    lists = {
        "technology": list(TECHNOLOGIES), "status": list(STATUSES), "grid_system": GRIDS,
        "es_category": ["A", "B", "C"], "irr_basis": ["estimasi", "aktual"], "is_verified": ["ya", "tidak"],
        **{h: ["1", "2", "3"] for h in HAZARDS},
    }
    for name, desc, cols in SHEETS:
        ws = wb.create_sheet(name)
        for i, (key, required, help_text, _) in enumerate([*cols, (SOURCE_COL, name == "Produksi", "Nama berkas, tautan, atau halaman asal data. Tersimpan sebagai jejak bukti; wajib untuk data produksi.", "")], start=1):
            c = ws.cell(1, i, key)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=navy if required else muted)
            c.alignment = Alignment(vertical="center")
            c.comment = Comment(f"{'WAJIB' if required else 'Opsional'}. {help_text}", "Green Portfolio", width=320, height=90)
            letter = get_column_letter(i)
            ws.column_dimensions[letter].width = max(16, len(key) + 4)
            if key in lists and (name != "FaktorEmisi" or key != "grid_system"):
                dv = DataValidation(type="list", formula1='"' + ",".join(lists[key]) + '"', allow_blank=True, showErrorMessage=True)
                dv.error, dv.errorTitle = "Pilih salah satu nilai dari daftar.", "Nilai tidak dikenal"
                ws.add_data_validation(dv)
                dv.add(f"{letter}2:{letter}{imp.MAX_ROWS + 1}")
        ws.freeze_panes = "A2"
        ws.row_dimensions[1].height = 22
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# --- Pengimpor per sheet ----------------------------------------------------
def _src(row: dict) -> str:
    """Kolom sumber_dokumen pada templat -> source_ref di basis data (jejak bukti per baris)."""
    return str(row.get(SOURCE_COL) or "").strip()


def _require(rows: list[dict], cols: list[Col]) -> None:
    miss = [c[0] for c in cols if c[1] and rows and c[0] not in rows[0]]
    if miss:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(miss)}")


def _result(rows: list, created: int, updated: int, errors: list) -> dict:
    return {"total_rows": len(rows), "created": created, "updated": updated, "errors": errors}


def _each(rows: list[dict], fn) -> tuple[int, int, list]:
    created = updated = 0
    errors: list[dict] = []
    for i, row in enumerate(rows, start=2):
        try:
            is_new = fn(row)
            created, updated = created + is_new, updated + (not is_new)
        except ValidationError as exc:
            errors.append({"row": i, "message": _pydantic_msg(exc)})
        except (ValueError, TypeError) as exc:
            errors.append({"row": i, "message": str(exc)})
    return created, updated, errors


def _project(projects: dict[str, Project], row: dict) -> Project:
    name = str(row.get("project_name") or "").strip()
    p = projects.get(name.lower())
    if p is None:
        raise ValueError(f"Proyek '{name}' tidak ditemukan di basis data maupun sheet Proyek")
    return p


def _jvcs(db: Session, rows: list[dict]) -> dict:
    existing = {j.name.lower(): j for j in db.scalars(select(JVC))}

    def one(row: dict) -> bool:
        year = _num(row.get("established_year"))
        data = JVCBase(name=str(row.get("name") or "").strip(), partner=str(row.get("partner") or "").strip(),
                       established_year=int(year) if year is not None else None, description=str(row.get("description") or ""))
        j = existing.get(data.name.lower())
        if j is None:
            j = JVC(**data.model_dump())
            db.add(j)
            existing[data.name.lower()] = j
            return True
        for k, v in data.model_dump().items():
            setattr(j, k, v)
        return False

    return _result(rows, *_each(rows, one))


def _financials(db: Session, rows: list[dict]) -> dict:
    projects = {p.name.lower(): p for p in db.scalars(select(Project))}
    existing = {f.project_id: f for f in db.scalars(select(FinancialSnapshot))}
    nums = ["capex_usd_million", "opex_usd_million_per_year", "project_irr_pct", "equity_irr_pct", "lcoe_usd_cent_kwh"]

    def one(row: dict) -> bool:
        p = _project(projects, row)
        data = FinancialIn(**{k: _num(row.get(k)) for k in nums},
                           irr_basis=str(row.get("irr_basis") or "estimasi").strip().lower(),  # type: ignore[arg-type]
                           as_of=_date(row.get("as_of")), notes=str(row.get("notes") or ""), source_ref=_src(row))
        f = existing.get(p.id)
        is_new = f is None
        if f is None:
            f = FinancialSnapshot(project_id=p.id)
            db.add(f)
            existing[p.id] = f
        for k, v in data.model_dump().items():
            setattr(f, k, v)
        return is_new

    return _result(rows, *_each(rows, one))


def _factors(db: Session, rows: list[dict]) -> dict:
    existing = {(f.grid_system.lower(), f.year): f for f in db.scalars(select(EmissionFactor))}

    def one(row: dict) -> bool:
        year, factor = _num(row.get("year")), _num(row.get("factor_tco2_per_mwh"))
        if year is None or factor is None:
            raise ValueError("year dan factor_tco2_per_mwh wajib diisi")
        data = EmissionFactorIn(grid_system=str(row.get("grid_system") or "").strip(), year=int(year), factor_tco2_per_mwh=factor,
                                source=str(row.get("source") or "").strip(),
                                is_verified=str(row.get("is_verified") or "").strip().lower() in YES)
        if data.is_verified and len(data.source) < 10:
            raise ValueError("Faktor yang ditandai terverifikasi wajib mencantumkan sumber resminya di kolom source")
        key = (data.grid_system.lower(), data.year)
        f = existing.get(key)
        if f is None:
            f = EmissionFactor(**data.model_dump())
            db.add(f)
            existing[key] = f
            return True
        for k, v in data.model_dump().items():
            setattr(f, k, v)
        return False

    return _result(rows, *_each(rows, one))


def _risks(db: Session, rows: list[dict], assessor: str) -> dict:
    projects = {p.name.lower(): p for p in db.scalars(select(Project))}
    existing = {(r.project_id, r.assessed_on): r for r in db.scalars(select(RiskAssessment))}

    def one(row: dict) -> bool:
        p = _project(projects, row)
        on = _date(row.get("assessed_on"))
        if on is None:
            raise ValueError("assessed_on wajib diisi")
        hazards: dict[str, int] = {}
        for code in HAZARDS:
            v = _num(row.get(code))
            if v not in (1, 2, 3):
                raise ValueError(f"Skor '{code}' harus 1, 2 atau 3")
            hazards[code] = int(v)
        score, level = score_hazards(hazards)
        r = existing.get((p.id, on))
        is_new = r is None
        if r is None:
            r = RiskAssessment(project_id=p.id, assessed_on=on, assessor=assessor)
            db.add(r)
            existing[(p.id, on)] = r
        r.hazards, r.score, r.level, r.notes, r.source_ref = hazards, score, level, str(row.get("notes") or ""), _src(row)
        return is_new

    return _result(rows, *_each(rows, one))


def _by_year(db: Session, rows: list[dict], model: type, schema: type, owner_key: str, owners: dict, name_col: str, label: str) -> dict:
    """Sheet pengayaan berpola sama: satu baris unik per (pemilik, tahun)."""
    from ..routers.enrichment import upsert

    fields = [k for k in schema.model_fields if k not in (owner_key, "year", "covenant_notes", "monthly_gwh", "source_ref")]
    seen: set[tuple[int, int]] = set()

    def one(row: dict) -> bool:
        name = str(row.get(name_col) or "").strip()
        owner = owners.get(name.lower())
        if owner is None:
            raise ValueError(f"{label} '{name}' tidak ditemukan di basis data maupun workbook ini")
        year = _num(row.get("year"))
        if year is None:
            raise ValueError("year wajib diisi")
        values = {k: _num(row.get(k)) for k in fields}
        values["source_ref"] = _src(row)
        if "covenant_notes" in schema.model_fields:
            values["covenant_notes"] = str(row.get("covenant_notes") or "")
        if "monthly_gwh" in schema.model_fields:
            monthly = [_num(row.get(f"m{i:02d}")) for i in range(1, 13)]
            if any(v is not None for v in monthly) and any(v is None for v in monthly):
                raise ValueError("Target bulanan harus diisi lengkap m01 sampai m12, atau dikosongkan semua")
            values["monthly_gwh"] = monthly if monthly[0] is not None else None
        data = schema(**{owner_key: owner.id, "year": int(year)}, **values)
        key = (owner.id, data.year)
        if key in seen:
            raise ValueError("Baris yang sama (nama, tahun) muncul lebih dari sekali")
        seen.add(key)
        _, created, _ = upsert(db, model, {owner_key: owner.id, "year": data.year}, data.model_dump(exclude={owner_key, "year"}))
        return created

    return _result(rows, *_each(rows, one))


def _governance(db: Session, rows: list[dict]) -> dict:
    from ..routers.evidence import GOV_FIELDS
    from .periods import assert_open

    existing = {g.year: g for g in db.scalars(select(GovernanceMetric))}

    def one(row: dict) -> bool:
        year = _num(row.get("year"))
        if year is None:
            raise ValueError("year wajib diisi")
        data = GovernanceIn(year=int(year), source_ref=_src(row), **{k: _num(row.get(k)) for k in GOV_FIELDS if k != "source_ref"})
        assert_open(db, data.year)
        g = existing.get(data.year)
        is_new = g is None
        if g is None:
            g = GovernanceMetric(year=data.year)
            db.add(g)
            existing[data.year] = g
        for k, v in data.model_dump(exclude={"year"}).items():
            setattr(g, k, v)
        return is_new

    return _result(rows, *_each(rows, one))


# --- Pengimpor workbook -----------------------------------------------------
def _read(content: bytes) -> dict[str, list[dict]]:
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    out: dict[str, list[dict]] = {}
    for ws in wb.worksheets:
        name = SHEET_KEYS.get(ws.title.strip().lower())
        if name is None:
            continue
        raw = [list(r) for r in ws.iter_rows(values_only=True)]
        raw = [r for r in raw if any(not _blank(c) for c in r)]
        if len(raw) < 2:
            continue
        if len(raw) - 1 > imp.MAX_ROWS:
            raise ValueError(f"Sheet {name}: maksimal {imp.MAX_ROWS} baris")
        header = [str(h or "").strip().lower() for h in raw[0]]
        out[name] = [dict(zip(header, r)) for r in raw[1:]]
    if not out:
        raise ValueError("Tidak ada sheet berisi data. Pastikan nama sheet tidak diubah: " + ", ".join(n for n, _, _ in SHEETS))
    return out


def import_workbook(db: Session, content: bytes, dry_run: bool, assessor: str = "") -> dict:
    data = _read(content)
    handlers = {
        "JVC": lambda r: _jvcs(db, r),
        "Proyek": lambda r: imp.import_projects(db, r, dry_run, defer=True),
        "Produksi": lambda r: imp.import_production(db, r, dry_run, defer=True),
        "Finansial": lambda r: _financials(db, r),
        "FaktorEmisi": lambda r: _factors(db, r),
        "Risiko": lambda r: _risks(db, r, assessor),
        "Target": lambda r: _by_year(db, r, ProjectTarget, TargetIn, "project_id",
                                     {p.name.lower(): p for p in db.scalars(select(Project))}, "project_name", "Proyek"),
        "InvestorJVC": lambda r: _by_year(db, r, JVCFinancial, JVCFinancialIn, "jvc_id",
                                          {j.name.lower(): j for j in db.scalars(select(JVC))}, "jvc_name", "JVC"),
        "TataKelola": lambda r: _governance(db, r),
        "MetrikESG": lambda r: _by_year(db, r, ESGMetric, ESGMetricIn, "project_id",
                                        {p.name.lower(): p for p in db.scalars(select(Project))}, "project_name", "Proyek"),
    }
    sheets, errors = [], []
    for name, _, cols in SHEETS:
        rows = data.get(name)
        if rows is None:
            continue
        try:
            _require(rows, cols)
            res = handlers[name](rows)
            db.flush()  # sheet berikutnya harus bisa melihat JVC/Proyek baru
        except ValueError as exc:
            res = _result(rows, 0, 0, [{"row": 1, "message": str(exc)}])
        except SQLAlchemyError:
            db.rollback()
            res = _result(rows, 0, 0, [{"row": 1, "message": "Data bertentangan dengan data yang sudah ada (duplikat)"}])
        sheets.append({"sheet": name, **{k: res[k] for k in ("total_rows", "created", "updated")}, "error_count": len(res["errors"])})
        errors += [{"sheet": name, **e} for e in res["errors"]]
    committed = not dry_run and not errors
    if not committed:
        db.rollback()
    return {
        "sheets": sheets, "errors": errors, "dry_run": dry_run, "committed": committed,
        "total_rows": sum(s["total_rows"] for s in sheets),
        "created": sum(s["created"] for s in sheets), "updated": sum(s["updated"] for s in sheets),
    }
