"""Impor massal CSV / Excel untuk proyek dan data produksi.

Setiap baris divalidasi satu per satu; baris bermasalah dilaporkan dengan nomor
barisnya. Bila ada satu saja baris gagal, tidak ada data yang disimpan (all-or-nothing).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import JVC, Project
from .controlled import upsert_record
from ..schemas import ProjectBase

PROJECT_COLUMNS = [
    "name", "jvc_name", "province", "regency", "latitude", "longitude", "technology",
    "capacity_mw", "status", "cod_date", "cod_baseline_date", "ppa_tariff_usd_cent_kwh", "equity_share_pct", "grid_system",
    "sumber_dokumen",
]
PRODUCTION_COLUMNS = ["project_name", "period_year", "period_month", "gwh", "availability_pct", "sumber_dokumen"]
TEMPLATES: dict[str, tuple[list[str], list[list]]] = {
    "projects": (
        PROJECT_COLUMNS,
        [["PLTS Contoh 1", "PT Contoh Energi Surya", "Jawa Tengah", "Kabupaten Wonogiri", -7.85, 110.92,
          "Floating Solar", 40, "Development", "2028-06-30", "2028-03-31", 5.8, 51, "Jamali", "Profil proyek 2026.pdf hlm 2"]],
    ),
    "production": (PRODUCTION_COLUMNS, [["PLTS Terapung Cirata", 2026, 11, 20.5, 99.1, "Laporan operasi Nov 2026.pdf hlm 3"],
                                     ["PLTS Terapung Cirata", 2023, 0, 30.2, "", "Laporan tahunan 2023.pdf hlm 12"]]),
}
MAX_ROWS = 5000


def parse_file(filename: str, content: bytes) -> list[dict[str, Any]]:
    """-> daftar baris {kolom: nilai}; header dinormalkan ke huruf kecil."""
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm")):
        ws = load_workbook(io.BytesIO(content), read_only=True, data_only=True).active
        raw = [list(r) for r in ws.iter_rows(values_only=True)]
    elif name.endswith(".csv"):
        text = content.decode("utf-8-sig")
        try:
            dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        raw = list(csv.reader(io.StringIO(text), dialect))
    else:
        raise ValueError("Format berkas tidak didukung. Gunakan .csv atau .xlsx")
    raw = [r for r in raw if any(c not in (None, "") for c in r)]
    if not raw:
        raise ValueError("Berkas kosong")
    header = [str(h or "").strip().lower() for h in raw[0]]
    if len(raw) - 1 > MAX_ROWS:
        raise ValueError(f"Maksimal {MAX_ROWS} baris per berkas")
    return [dict(zip(header, r)) for r in raw[1:]]


def _blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _num(v: Any) -> float | None:
    """Menerima angka berformat Indonesia ('1.234,5') maupun internasional."""
    if _blank(v):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s)


def _date(v: Any) -> date | None:
    if _blank(v):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    if len(s) > 10 and s[10] in " T":  # "2028-06-30 00:00:00" dari Excel
        s = s[:10]
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Tanggal '{s}' tidak dikenali (gunakan YYYY-MM-DD)")


def _missing(rows: list[dict], required: list[str]) -> list[str]:
    return [c for c in required if rows and c not in rows[0]]


def _pydantic_msg(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors())


def import_projects(db: Session, rows: list[dict], dry_run: bool, defer: bool = False) -> dict:
    miss = _missing(rows, ["name", "jvc_name", "province", "technology", "capacity_mw", "status"])
    if miss:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(miss)}")
    jvcs = {j.name.lower(): j for j in db.scalars(select(JVC))}
    existing = {p.name.lower(): p for p in db.scalars(select(Project))}
    errors, created, updated, new_jvcs, seen = [], 0, 0, [], set()
    for i, row in enumerate(rows, start=2):
        try:
            jvc_name = str(row.get("jvc_name") or "").strip()
            if not jvc_name:
                raise ValueError("jvc_name wajib diisi")
            jvc = jvcs.get(jvc_name.lower())
            if jvc is None:
                jvc = JVC(name=jvc_name, partner="", description="Dibuat otomatis dari impor")
                db.add(jvc)
                db.flush()
                jvcs[jvc_name.lower()] = jvc
                new_jvcs.append(jvc_name)
            data = ProjectBase(
                name=str(row.get("name") or ""),
                jvc_id=jvc.id,
                province=str(row.get("province") or ""),
                regency=str(row.get("regency") or ""),
                latitude=_num(row.get("latitude")),
                longitude=_num(row.get("longitude")),
                technology=str(row.get("technology") or "").strip(),  # type: ignore[arg-type]
                capacity_mw=_num(row.get("capacity_mw")) or 0,
                status=str(row.get("status") or "").strip().capitalize(),  # type: ignore[arg-type]
                cod_date=_date(row.get("cod_date")),
                cod_baseline_date=_date(row.get("cod_baseline_date")),
                ppa_tariff_usd_cent_kwh=_num(row.get("ppa_tariff_usd_cent_kwh")),
                ppa_tariff_idr_kwh=_num(row.get("ppa_tariff_idr_kwh")),
                source_ref=str(row.get("sumber_dokumen") or "").strip(),
                equity_share_pct=_num(row.get("equity_share_pct")) if not _blank(row.get("equity_share_pct")) else 51.0,
                grid_system=str(row.get("grid_system") or "Nasional"),
                es_category=(str(row.get("es_category")).strip().upper() if not _blank(row.get("es_category")) else None),  # type: ignore[arg-type]
            )
            key = data.name.lower()
            if key in seen:
                raise ValueError("Nama proyek muncul lebih dari sekali dalam berkas")
            seen.add(key)
            if data.status == "Operation" and data.cod_date is None:
                raise ValueError("Proyek berstatus Operation wajib memiliki cod_date")
            if data.ppa_tariff_usd_cent_kwh is not None and data.ppa_tariff_idr_kwh is not None:
                raise ValueError("Isi tarif PPA dalam USD atau Rupiah, tidak keduanya")
            p = existing.get(key)
            if p is None:
                db.add(Project(**data.model_dump()))
                created += 1
            else:
                keep = {k for k in ("es_category", "cod_baseline_date", "ppa_tariff_idr_kwh") if k not in row}
                if "sumber_dokumen" not in row:
                    keep.add("source_ref")
                for k, v in data.model_dump(exclude=keep).items():
                    setattr(p, k, v)
                updated += 1
        except ValidationError as exc:
            errors.append({"row": i, "message": _pydantic_msg(exc)})
        except (ValueError, TypeError) as exc:
            errors.append({"row": i, "message": str(exc)})
    return _finish(db, dry_run, len(rows), created, updated, errors, {"new_jvcs": new_jvcs}, defer)


def import_production(db: Session, rows: list[dict], dry_run: bool, defer: bool = False) -> dict:
    miss = _missing(rows, ["project_name", "period_year", "gwh"])
    if miss:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(miss)}")
    projects = {p.name.lower(): p for p in db.scalars(select(Project))}
    errors, created, updated, seen = [], 0, 0, set()
    for i, row in enumerate(rows, start=2):
        try:
            name = str(row.get("project_name") or "").strip()
            p = projects.get(name.lower())
            if p is None:
                raise ValueError(f"Proyek '{name}' tidak ditemukan")
            year, month, gwh = _num(row.get("period_year")), _num(row.get("period_month")) or 0, _num(row.get("gwh"))
            if year is None or gwh is None:
                raise ValueError("period_year dan gwh wajib diisi")
            year, month = int(year), int(month)
            if not 2000 <= year <= 2100 or not 0 <= month <= 12:
                raise ValueError("period_year harus 2000-2100 dan period_month 0-12 (0 = tahunan)")
            if gwh < 0:
                raise ValueError("gwh tidak boleh negatif")
            if (p.id, year, month) in seen:
                raise ValueError("Periode yang sama muncul lebih dari sekali dalam berkas")
            seen.add((p.id, year, month))
            extra: dict = {}
            if "availability_pct" in row:
                extra["availability_pct"] = _num(row.get("availability_pct"))
            if "sumber_dokumen" in row:
                extra["source_ref"] = str(row.get("sumber_dokumen") or "").strip()
            _, is_new = upsert_record(db, p, year, month, gwh, extra)
            created, updated = created + is_new, updated + (not is_new)
        except (ValueError, TypeError) as exc:
            errors.append({"row": i, "message": str(exc)})
    return _finish(db, dry_run, len(rows), created, updated, errors, {}, defer)


def _finish(db: Session, dry_run: bool, total: int, created: int, updated: int, errors: list, extra: dict, defer: bool = False) -> dict:
    """defer=True: pemanggil (impor workbook) yang memutuskan rollback/commit seluruh berkas."""
    committed = not dry_run and not errors and not defer
    if not committed and not defer:
        db.rollback()
    return {"total_rows": total, "created": created, "updated": updated, "errors": errors,
            "dry_run": dry_run, "committed": committed, **extra}


def template_csv(kind: str) -> str:
    header, samples = TEMPLATES[kind]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(samples)
    return buf.getvalue()

