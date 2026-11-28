"""Data contoh. SELURUH angka di sini ilustratif — terinspirasi portofolio PLN NR,
bukan data resmi perusahaan. Ganti dengan data aktual sebelum dipakai untuk pelaporan."""
from __future__ import annotations

import math
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import (
    JVC,
    ChecklistItem,
    EmissionFactor,
    ESGMetric,
    ExchangeRate,
    GovernanceMetric,
    FinancialSnapshot,
    JVCFinancial,
    Project,
    ProjectTarget,
    ProductionRecord,
    RiskAssessment,
    ScopeAssumption,
    User,
)
from .security import hash_password
from .services.emissions import capacity_factor, period_hours
from .services.risk import EQUATOR_PRINCIPLES, score_hazards

EF_SOURCE = (
    "Nilai awal (placeholder), belum diverifikasi. Rujukan yang harus dipakai: Faktor Emisi GRK "
    "Sistem Ketenagalistrikan, Ditjen Ketenagalistrikan Kementerian ESDM, edisi terbaru."
)
# (sistem grid, tahun, tCO2/MWh) — placeholder, wajib diverifikasi oleh ESG Analyst.
EMISSION_FACTORS = [
    ("Jamali", 2019, 0.87),
    ("Sumatera", 2019, 0.79),
    ("Kalimantan", 2019, 1.10),
    ("Sulawesi", 2019, 0.60),
    ("Nasional", 2019, 0.85),
]
S3 = "Scope 3: median emisi siklus hidup IPCC AR5 WG3 Annex III (gCO2e/kWh), dipakai sebagai proksi."
ILL = " Scope 1 dan impor listrik pemakaian sendiri: asumsi ilustratif, ganti dengan data aktual."
# (teknologi, scope1 tCO2e/GWh, impor pemakaian sendiri %, scope3 tCO2e/GWh)
SCOPES = [
    ("Solar PV", 0.3, 0.5, 48.0),
    ("Floating Solar", 0.3, 0.5, 48.0),
    ("Hydro", 0.5, 0.3, 24.0),
    ("Mini Hydro", 0.5, 0.3, 24.0),
    ("Wind", 0.3, 0.5, 11.0),
    ("Geothermal", 0.0, 0.5, 38.0),
    ("Biomass", 0.0, 1.0, 230.0),
]
USERS = [
    ("admin@plnnr.example", "Administrator Sistem", "admin"),
    ("pm@plnnr.example", "Portfolio Manager", "portfolio_manager"),
    ("esg@plnnr.example", "ESG Analyst", "esg_analyst"),
    ("viewer@plnnr.example", "Manajemen (Viewer)", "viewer"),
]
JVCS = [
    ("PT Pembangkitan Jawa Bali Masdar Solar Energi", "Masdar", 2020),
    ("PT Nusantara Sembcorp Solar Energi", "Sembcorp", 2023),
    ("PT Nusantara Surya Terapung Jawa", "Mitra strategis (contoh)", 2024),
    ("PT Nusantara Surya Terapung Sumatera", "ACWA Power", 2024),
    ("PT Nusantara Hidro Sumatera", "Mitra strategis (contoh)", 2019),
    ("PT Nusantara Bayu Kalimantan", "Mitra strategis (contoh)", 2025),
]
# nama, jvc idx, provinsi, kabupaten, lat, lon, teknologi, MW, status, COD, tarif, ekuitas, grid, kategori L&S,
# finansial (capex, opex, IRR proyek, IRR ekuitas, LCOE, basis), CF dasar, bahaya
PROJECTS = [
    ("PLTS Terapung Cirata", 0, "Jawa Barat", "Kabupaten Purwakarta", -6.700, 107.330, "Floating Solar", 145.0,
     "Operation", date(2023, 11, 9), 5.82, 51.0, "Jamali", "B", (143.0, 2.4, 9.8, 12.6, 5.6, "aktual"), 0.192,
     {"banjir": 1, "kekeringan": 2, "longsor": 1, "panas": 1, "angin": 2, "pesisir": 1, "gempa": 2}),
    ("PLTS IKN Nusantara", 1, "Kalimantan Timur", "Kabupaten Penajam Paser Utara", -0.972, 116.708, "Solar PV", 50.0,
     "Operation", date(2024, 12, 1), 6.90, 51.0, "Kalimantan", "B", (62.0, 1.1, 9.1, 11.8, 6.8, "estimasi"), 0.168,
     {"banjir": 2, "kekeringan": 1, "longsor": 2, "panas": 2, "angin": 1, "pesisir": 1, "gempa": 1}),
    ("PLTM Batang Sangir", 4, "Sumatera Barat", "Kabupaten Solok Selatan", -1.553, 101.268, "Mini Hydro", 10.0,
     "Operation", date(2021, 6, 15), 7.60, 60.0, "Sumatera", "B", (26.0, 0.6, 10.4, 13.2, 6.1, "aktual"), 0.56,
     {"banjir": 3, "kekeringan": 2, "longsor": 3, "panas": 1, "angin": 1, "pesisir": 1, "gempa": 3}),
    ("PLTS Terapung Karangkates", 2, "Jawa Timur", "Kabupaten Malang", -8.160, 112.452, "Floating Solar", 100.0,
     "Construction", date(2027, 6, 30), 5.60, 51.0, "Jamali", "B", (98.0, 1.7, 9.4, 12.1, 5.5, "estimasi"), None,
     {"banjir": 1, "kekeringan": 2, "longsor": 2, "panas": 1, "angin": 1, "pesisir": 1, "gempa": 2}),
    ("PLTS Terapung Saguling", 3, "Jawa Barat", "Kabupaten Bandung Barat", -6.913, 107.367, "Floating Solar", 60.0,
     "Development", date(2028, 3, 31), 5.70, 51.0, "Jamali", "B", (61.0, 1.0, 9.0, 11.5, 5.7, "estimasi"), None,
     {"banjir": 1, "kekeringan": 2, "longsor": 2, "panas": 1, "angin": 1, "pesisir": 1, "gempa": 2}),
    ("PLTS Terapung Singkarak", 3, "Sumatera Barat", "Kabupaten Solok", -0.620, 100.540, "Floating Solar", 50.0,
     "Development", date(2028, 9, 30), 6.20, 51.0, "Sumatera", "A", (55.0, 0.9, 9.2, 11.9, 6.0, "estimasi"), None,
     {"banjir": 2, "kekeringan": 2, "longsor": 2, "panas": 1, "angin": 2, "pesisir": 1, "gempa": 3}),
    ("PLTA Kumbih", 4, "Aceh", "Kota Subulussalam", 2.640, 98.000, "Hydro", 45.0,
     "Construction", date(2028, 12, 31), 7.10, 51.0, "Sumatera", "A", (118.0, 1.9, 10.1, 13.0, 6.4, "estimasi"), None,
     {"banjir": 3, "kekeringan": 2, "longsor": 3, "panas": 1, "angin": 1, "pesisir": 1, "gempa": 2}),
    ("PLTB Tanah Laut", 5, "Kalimantan Selatan", "Kabupaten Tanah Laut", -3.950, 114.700, "Wind", 70.0,
     "Development", date(2029, 6, 30), 6.50, 51.0, "Kalimantan", "B", (150.0, 3.2, 9.3, 12.0, 6.3, "estimasi"), None,
     {"banjir": 2, "kekeringan": 1, "longsor": 1, "panas": 2, "angin": 3, "pesisir": 2, "gempa": 1}),
]
LAST_PERIOD = (2026, 10)  # data contoh berakhir Oktober 2026
# Pergeseran COD terhadap rencana awal (hari) — ilustratif
COD_SLIP_DAYS = {"PLTS Terapung Cirata": 130, "PLTS IKN Nusantara": 45, "PLTS Terapung Karangkates": 180,
                 "PLTA Kumbih": 365, "PLTS Terapung Singkarak": 0, "PLTB Tanah Laut": 90}
# jvc idx -> (ekuitas disetor kumulatif 2024, 2025; belum disetor; dividen 2024, 2025; utang; DSCR 2024, 2025; kovenan)
INVESTOR = {
    0: ((36.0, 36.5), 0.0, (2.1, 3.4), 98.0, (1.38, 1.46), 1.20),
    1: ((9.0, 9.5), 0.5, (0.0, 0.4), 43.0, (None, 1.27), 1.20),
    4: ((16.0, 22.0), 14.0, (0.5, 0.6), 60.0, (1.31, 1.12), 1.15),
}


def _seasonal(technology: str, month: int) -> float:
    """Profil musiman deterministik: surya puncak di kemarau (Agu-Sep), hidro di musim hujan."""
    phase = 8.5 if "Solar" in technology else 1.5
    amp = 0.14 if "Solar" in technology else 0.22
    return 1 + amp * math.cos(2 * math.pi * (month - phase) / 12)


def seed(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return
    pw = hash_password(get_settings().seed_user_password)
    db.add_all(User(email=e, full_name=n, role=r, hashed_password=pw) for e, n, r in USERS)
    db.add_all(
        ScopeAssumption(technology=t, scope1_tco2e_per_gwh=s1, aux_import_pct=aux, scope3_tco2e_per_gwh=s3, note=S3 + ILL)
        for t, s1, aux, s3 in SCOPES
    )
    if not get_settings().seed_demo_data:
        # Pemakaian nyata: hanya akun awal dan asumsi scope. Proyek, produksi, dan faktor emisi
        # diisi lewat Impor Data > Pengisian Awal; tidak ada angka contoh yang ikut tercampur.
        db.commit()
        return
    db.add_all(
        EmissionFactor(grid_system=g, year=y, factor_tco2_per_mwh=f, source=EF_SOURCE, is_verified=False)
        for g, y, f in EMISSION_FACTORS
    )
    jvcs = [JVC(name=n, partner=p, established_year=y, description="Data contoh") for n, p, y in JVCS]
    db.add_all(jvcs)
    db.flush()

    for (name, j, prov, reg, lat, lon, tech, mw, status, cod, tariff, eq, grid, cat, fin, cf, hazards) in PROJECTS:
        p = Project(
            name=name, jvc_id=jvcs[j].id, province=prov, regency=reg, latitude=lat, longitude=lon,
            technology=tech, capacity_mw=mw, status=status, cod_date=cod, ppa_tariff_usd_cent_kwh=tariff,
            equity_share_pct=eq, grid_system=grid, es_category=cat,
        )
        db.add(p)
        db.flush()
        capex, opex, irr, eirr, lcoe, basis = fin
        db.add(FinancialSnapshot(
            project_id=p.id, capex_usd_million=capex, opex_usd_million_per_year=opex, project_irr_pct=irr,
            equity_irr_pct=eirr, lcoe_usd_cent_kwh=lcoe, irr_basis=basis, as_of=date(2026, 9, 30), notes="Data contoh",
        ))
        score, level = score_hazards(hazards)
        db.add(RiskAssessment(
            project_id=p.id, assessed_on=date(2026, 6, 30), hazards=hazards, score=score, level=level,
            notes="Penilaian contoh", assessor="ESG Analyst",
        ))
        done = {"Operation": 10, "Construction": 6, "Development": 3}[status]
        for i, (code, _t, _d) in enumerate(EQUATOR_PRINCIPLES):
            st = "full" if i < done else "partial" if i < done + 2 else "none"
            db.add(ChecklistItem(project_id=p.id, code=code, status=st, evidence="Contoh" if st != "none" else ""))
        db.add(p)
        if name == "PLTM Batang Sangir":  # contoh PPA berdenominasi Rupiah
            p.ppa_tariff_usd_cent_kwh, p.ppa_tariff_idr_kwh = None, 1180.0
        p.cod_baseline_date = cod - timedelta(days=COD_SLIP_DAYS.get(name, 0)) if name in COD_SLIP_DAYS else None
        if cf is None:
            continue
        # Target, P50/P90 dan metrik S&G hanya untuk proyek beroperasi (ilustratif)
        p50 = round(mw * 8760 * cf * 1.03 / 1000, 1)
        for ty in (2025, 2026):
            if ty >= cod.year + (1 if cod.month > 6 else 0):
                db.add(ProjectTarget(project_id=p.id, year=ty, target_gwh_rkap=round(p50 * 0.99, 1), p50_gwh=p50,
                                     p90_gwh=round(p50 * 0.92, 1), target_availability_pct=98.5 if "Solar" in tech else 95.0))
                staff = max(12, int(mw * 0.45))
                db.add(ESGMetric(project_id=p.id, year=ty, work_hours=staff * 2080.0, lti_count=1 if (tech == "Mini Hydro" and ty == 2025) else 0,
                                 fatalities=0, workforce_total=staff, workforce_local=int(staff * 0.7), workforce_female=int(staff * 0.18),
                                 grievances_received=3 if tech == "Mini Hydro" else 1, grievances_resolved=2 if tech == "Mini Hydro" else 1,
                                 land_acquired_ha=0.0, households_affected=0, water_m3=round(mw * 18.0, 0), hazardous_waste_ton=round(mw * 0.004, 2),
                                 environmental_incidents=0, csr_idr_million=round(mw * 9.0, 0), tkdn_pct=41.0 if "Solar" in tech else 68.0))
        y, m = cod.year, cod.month + 1  # produksi mulai bulan setelah COD
        while (y, m) <= LAST_PERIOD:
            if m > 12:
                y, m = y + 1, 1
                continue
            hours = period_hours(y, m)
            gwh = round(mw * hours * cf * _seasonal(tech, m) / 1000, 3)
            db.add(ProductionRecord(project_id=p.id, period_year=y, period_month=m, gwh=gwh,
                                    capacity_factor=capacity_factor(gwh, mw, y, m),
                                    availability_pct=round(98.6 - (m % 4) * 0.4 if "Solar" in tech else 94.0 + (m % 3) * 0.8, 1),
                                    source_ref="Data contoh"))
            m += 1
    for yr, rate in ((2024, 15850.0), (2025, 16300.0), (2026, 16500.0)):
        db.add(ExchangeRate(year=yr, usd_idr=rate, source_ref="Angka contoh, bukan kurs resmi"))
    for yr in (2024, 2025):
        db.add(GovernanceMetric(year=yr, directors_total=4, directors_female=1, commissioners_total=4, commissioners_independent=2,
                                anticorruption_training_pct=92.0 + (yr - 2024) * 4, code_of_conduct_signed_pct=100.0,
                                whistleblower_reports_received=2, whistleblower_reports_resolved=2 if yr == 2024 else 1,
                                corruption_cases=0, regulatory_sanctions=0, source_ref="Data contoh"))
    for j, (paid, unpaid, div, debt, dscr, cov) in INVESTOR.items():
        for i, yr in enumerate((2024, 2025)):
            db.add(JVCFinancial(jvc_id=jvcs[j].id, year=yr, equity_paid_usd_million=paid[i], equity_unpaid_commitment_usd_million=unpaid,
                                dividends_received_usd_million=div[i], total_debt_usd_million=debt, dscr_actual=dscr[i],
                                dscr_covenant_min=cov, covenant_notes="Data contoh"))
    db.commit()
