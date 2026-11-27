"""Penguncian periode pelaporan."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ReportingPeriod


def locked_years(db: Session) -> set[int]:
    return set(db.scalars(select(ReportingPeriod.year)))


def assert_open(db: Session, year: int) -> None:
    """ValueError bila tahun sudah dikunci — dipakai semua jalur tulis (form, API, impor)."""
    if year in locked_years(db):
        raise ValueError(
            f"Periode {year} sudah dikunci untuk pelaporan. Minta Admin membuka kuncinya sebelum mengubah data tahun ini"
        )
