from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response

from .. import audit
from ..models import User
from ..security import DB, ROLE_ADMIN, ROLE_PORTFOLIO, CurrentUser, can_view_investor, require_roles
from ..config import get_settings
from ..services import approvals, importer, reports, workbook

router = APIRouter(prefix="/api", tags=["reports & import"])
Editor = Annotated[User, Depends(require_roles(*ROLE_PORTFOLIO))]
Admin = Annotated[User, Depends(require_roles(*ROLE_ADMIN))]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


@router.get("/reports/esg-summary")
def esg_summary(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    """Pratinjau isi laporan (JSON) sebelum diunduh."""
    d = reports.build_data(db, year)
    return {
        "year": d["year"],
        "years": d["dash"]["years"],
        "kpis": [{"label": n, "value": v, "unit": u, "digits": dg} for n, v, u, dg in d["kpis"]],
        "unverified_factors": d["totals"]["unverified_factors"],
        "locked": d["locked"],
    }


@router.get("/reports/esg.pdf")
def esg_pdf(db: DB, user: CurrentUser, year: int | None = None) -> Response:
    data = reports.build_pdf(db, year)
    audit.record(db, user, "export", "report", "pdf", f"Ringkasan ESG PDF {year or 'tahun terakhir'}")
    db.commit()
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="ringkasan-esg-pln-nr-{year or "terbaru"}.pdf"'})


@router.get("/reports/esg.xlsx")
def esg_xlsx(db: DB, user: CurrentUser, year: int | None = None) -> Response:
    data = reports.build_xlsx(db, year, include_investor=can_view_investor(user))
    audit.record(db, user, "export", "report", "xlsx", f"Ringkasan ESG Excel {year or 'tahun terakhir'}")
    db.commit()
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="ringkasan-esg-pln-nr-{year or "terbaru"}.xlsx"'})


@router.get("/imports/template/workbook")
def workbook_template(_: CurrentUser) -> Response:
    """Templat pengisian awal multi-sheet (JVC, Proyek, Produksi, Finansial, FaktorEmisi, Risiko)."""
    return Response(workbook.build_template(), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="templat-pengisian-awal-pln-nr.xlsx"'})


@router.post("/imports/workbook")
async def run_workbook_import(db: DB, user: Admin, file: Annotated[UploadFile, File()], dry_run: bool = True) -> dict:
    """Pengisian awal lintas modul; menyentuh data semua peran sehingga khusus Admin."""
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(422, "Pengisian awal memerlukan berkas .xlsx dari templat")
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Ukuran berkas melebihi 5 MB")
    try:
        result = workbook.import_workbook(db, content, dry_run, assessor=user.full_name)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, f"Berkas tidak dapat dibaca: {exc}") from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(422, "Berkas tidak dapat dibaca. Gunakan templat .xlsx yang diunduh dari aplikasi.") from exc
    if result["committed"]:
        audit.record(db, user, "import", "workbook", file.filename or "",
                     "Pengisian awal: " + ", ".join(f"{s['sheet']} {s['created']} baru/{s['updated']} diperbarui" for s in result["sheets"]))
        db.commit()
    return result


@router.get("/imports/template/{kind}")
def template(kind: str, _: CurrentUser) -> Response:
    if kind not in importer.TEMPLATES:
        raise HTTPException(404, "Templat tidak ditemukan")
    return Response("﻿" + importer.template_csv(kind), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="templat-{kind}.csv"'})


@router.post("/imports/{kind}")
async def run_import(kind: str, db: DB, user: Editor, file: Annotated[UploadFile, File()], dry_run: bool = True) -> dict:
    if kind not in importer.TEMPLATES:
        raise HTTPException(404, "Jenis impor tidak dikenal")
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Ukuran berkas melebihi 5 MB")
    try:
        rows = importer.parse_file(file.filename or "", content)
        if not dry_run and get_settings().approval_required:
            # validasi penuh dulu (tanpa menyimpan); bila bersih, ajukan untuk persetujuan
            validate = importer.import_projects if kind == "projects" else importer.import_production
            result = validate(db, rows, dry_run=True)
            if not result["errors"]:
                label = "proyek" if kind == "projects" else "produksi"
                req = approvals.create_request(
                    db, user, "project.import" if kind == "projects" else "production.import", {"filename": file.filename or "", "rows": rows},
                    f"Impor {label} {file.filename}: {result['created']} baru, {result['updated']} diperbarui",
                    {"baris": {"dari": None, "ke": result["total_rows"]}})
                return {**result, "dry_run": False, **req}
            return result
        fn = importer.import_projects if kind == "projects" else importer.import_production
        result = fn(db, rows, dry_run)
    except (ValueError, UnicodeDecodeError) as exc:
        db.rollback()
        raise HTTPException(422, f"Berkas tidak dapat dibaca: {exc}") from exc
    except Exception as exc:  # berkas Excel rusak, dsb.
        db.rollback()
        raise HTTPException(422, "Berkas tidak dapat dibaca. Periksa format dan isinya.") from exc
    if result["committed"]:
        audit.record(db, user, "import", kind, file.filename or "",
                     f"Impor {kind}: {result['created']} baru, {result['updated']} diperbarui")
        db.commit()
    return result
