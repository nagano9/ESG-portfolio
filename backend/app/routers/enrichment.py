"""Pengayaan: target vs aktual, sudut pandang investor (JVC), metrik S dan G,
serta penguncian periode pelaporan."""
from collections import defaultdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..models import JVC, ESGMetric, JVCFinancial, ProductionRecord, Project, ProjectTarget, ReportingPeriod, User
from ..schemas import ESGMetricIn, JVCFinancialIn, LockIn, TargetIn
from ..security import DB, ROLE_ADMIN, ROLE_ESG, ROLE_PORTFOLIO, CurrentUser, can_view_investor, require_roles
from ..services import emissions as em
from ..services import reports
from ..services.periods import assert_open, locked_years

router = APIRouter(prefix="/api", tags=["enrichment"])
Editor = Annotated[User, Depends(require_roles(*ROLE_PORTFOLIO))]
EsgEditor = Annotated[User, Depends(require_roles(*ROLE_ESG))]
Admin = Annotated[User, Depends(require_roles(*ROLE_ADMIN))]

OK_AT, WATCH_AT = 1.0, 0.9          # capaian terhadap target prorata
DSCR_WATCH_HEADROOM = 0.15          # headroom DSCR di bawah ini = pantau


def upsert(db: Session, model: type, keys: dict[str, Any], values: dict[str, Any]) -> tuple[Any, bool, dict]:
    """Simpan baris unik per (entitas, tahun). -> (objek, baru?, perubahan)."""
    assert_open(db, keys["year"])
    obj = db.scalar(select(model).filter_by(**keys))
    created = obj is None
    before = {} if created else {k: getattr(obj, k) for k in values}
    if obj is None:
        obj = model(**keys)
        db.add(obj)
    for k, v in values.items():
        setattr(obj, k, v)
    return obj, created, audit.diff(before, values)


def _save(db: Session, user: User, model: type, entity: str, label: str, keys: dict, values: dict) -> dict:
    try:
        obj, created, changes = upsert(db, model, keys, values)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.flush()
    audit.record(db, user, "create" if created else "update", entity, obj.id, f"{label} · {keys['year']}", changes)
    db.commit()
    return {"id": obj.id, **keys, **values}


def months_reported(db: Session) -> dict[tuple[int, int], set[int]]:
    """(project_id, tahun) -> himpunan bulan yang tercatat; catatan tahunan = 12 bulan."""
    monthly: dict[tuple[int, int], set[int]] = defaultdict(set)
    annual: set[tuple[int, int]] = set()
    for r in db.scalars(select(ProductionRecord)):
        key = (r.project_id, r.period_year)
        if r.period_month == 0:
            annual.add(key)
        else:
            monthly[key].add(r.period_month)
    # data bulanan diutamakan (sama dengan aturan agregasi produksi)
    return {**{k: set(range(1, 13)) for k in annual}, **monthly}


# --- Target vs aktual -------------------------------------------------------
@router.put("/targets")
def save_target(body: TargetIn, db: DB, user: Editor) -> dict:
    p = db.get(Project, body.project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    return _save(db, user, ProjectTarget, "target", p.name, {"project_id": p.id, "year": body.year},
                 body.model_dump(exclude={"project_id", "year"}))


def build_performance(db: Session, year: int | None) -> dict:
    projects = list(db.scalars(select(Project).order_by(Project.name)))
    annual = em.annual_production(db)
    targets = {(t.project_id, t.year): t for t in db.scalars(select(ProjectTarget))}
    months = months_reported(db)
    by_month: dict[tuple[int, int], dict[int, float]] = defaultdict(dict)
    for r in db.scalars(select(ProductionRecord).where(ProductionRecord.period_month > 0)):
        by_month[(r.project_id, r.period_year)][r.period_month] = r.gwh

    def profile(pid: int, before: int) -> tuple[int, dict[int, float]] | None:
        """Porsi produksi per bulan dari tahun penuh terakhir proyek itu sendiri."""
        for y in sorted((y for (p_, y) in by_month if p_ == pid and y < before), reverse=True):
            m = by_month[(pid, y)]
            if len(m) == 12 and sum(m.values()) > 0:
                return y, {k: v / sum(m.values()) for k, v in m.items()}
        return None

    years = sorted({y for _, y in annual} | {y for _, y in targets})
    sel = year if year in years else (max((y for _, y in annual), default=None) or (years[-1] if years else None))
    rows = []
    for p in projects:
        actual, t = annual.get((p.id, sel)), targets.get((p.id, sel))
        if actual is None and t is None:
            continue
        reported = months.get((p.id, sel), set()) or (set(range(1, 13)) if actual is not None else set())
        n = len(reported)
        basis = "RKAP" if t and t.target_gwh_rkap is not None else "P50" if t and t.p50_gwh is not None else None
        target = (t.target_gwh_rkap if basis == "RKAP" else t.p50_gwh) if t and basis else None
        # Porsi tahun yang sudah berjalan: target bulanan > profil musiman proyek > linier
        prof = profile(p.id, sel) if sel else None
        if t and t.monthly_gwh and sum(t.monthly_gwh) > 0:
            share, method = sum(t.monthly_gwh[m - 1] for m in reported) / sum(t.monthly_gwh), "target bulanan"
            if target is None:
                basis, target = "Bulanan", sum(t.monthly_gwh)
        elif prof and n < 12:
            share, method = sum(prof[1].get(m, 0) for m in reported), f"profil musiman {prof[0]}"
        else:
            share, method = n / 12, "linier" if n < 12 else "setahun penuh"
        prorata = target * share if target is not None and share else None
        ach = (actual or 0) / prorata if prorata else None
        annualized = actual / share if actual is not None and share else None
        rows.append({
            "project_id": p.id, "project_name": p.name, "technology": p.technology, "status": p.status,
            "months_reported": n, "prorata_method": method if n else None, "has_monthly_target": bool(t and t.monthly_gwh),
            "monthly_gwh": t.monthly_gwh if t else None, "actual_gwh": round(actual, 3) if actual is not None else None,
            "annualized_gwh": round(annualized, 2) if annualized is not None else None,
            "target_basis": basis, "target_gwh": target, "prorata_target_gwh": round(prorata, 3) if prorata else None,
            "target_gwh_rkap": t.target_gwh_rkap if t else None, "p50_gwh": t.p50_gwh if t else None,
            "p90_gwh": t.p90_gwh if t else None, "target_availability_pct": t.target_availability_pct if t else None,
            "achievement": round(ach, 4) if ach is not None else None,
            "gap_gwh": round((actual or 0) - prorata, 2) if prorata else None,
            "status_flag": None if ach is None else "ok" if ach >= OK_AT else "watch" if ach >= WATCH_AT else "act",
            "below_p90": bool(t and t.p90_gwh is not None and annualized is not None and annualized < t.p90_gwh),
        })
    with_target = [r for r in rows if r["prorata_target_gwh"]]
    tot_actual = sum(r["actual_gwh"] or 0 for r in with_target)
    tot_target = sum(r["prorata_target_gwh"] for r in with_target)
    schedule = [
        {"project_id": p.id, "project_name": p.name, "status": p.status, "cod_baseline_date": p.cod_baseline_date,
         "cod_date": p.cod_date, "slip_days": (p.cod_date - p.cod_baseline_date).days}
        for p in projects if p.cod_date and p.cod_baseline_date
    ]
    return {
        "years": years, "selected_year": sel, "locked": sel in locked_years(db), "rows": rows,
        "summary": {
            "actual_gwh": round(tot_actual, 2), "prorata_target_gwh": round(tot_target, 2),
            "achievement": round(tot_actual / tot_target, 4) if tot_target else None,
            "projects_with_target": len(with_target), "projects_behind": sum(1 for r in rows if r["status_flag"] == "act"),
            "projects_below_p90": sum(1 for r in rows if r["below_p90"]),
        },
        "schedule": sorted(schedule, key=lambda s: -s["slip_days"]),
    }


@router.get("/performance")
def performance(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    return build_performance(db, year)


# --- Investor (JVC) ---------------------------------------------------------
INVESTOR_FIELDS = [k for k in JVCFinancialIn.model_fields if k not in ("jvc_id", "year")]


@router.put("/investor")
def save_investor(body: JVCFinancialIn, db: DB, user: Editor) -> dict:
    j = db.get(JVC, body.jvc_id)
    if j is None:
        raise HTTPException(404, "JVC tidak ditemukan")
    return _save(db, user, JVCFinancial, "jvc_financial", j.name, {"jvc_id": j.id, "year": body.year},
                 body.model_dump(exclude={"jvc_id", "year"}))


def build_investor(db: Session, year: int | None) -> dict:
    jvcs = list(db.scalars(select(JVC).options(selectinload(JVC.projects)).order_by(JVC.name)))
    recs = list(db.scalars(select(JVCFinancial)))
    years = sorted({r.year for r in recs})
    sel = year if year in years else (years[-1] if years else None)
    by = {(r.jvc_id, r.year): r for r in recs}
    cum_div: dict[int, float] = defaultdict(float)
    for r in recs:
        if sel is not None and r.year <= sel:
            cum_div[r.jvc_id] += r.dividends_received_usd_million or 0
    rows = []
    for j in jvcs:
        r = by.get((j.id, sel))
        base: dict[str, Any] = {"jvc_id": j.id, "jvc_name": j.name, "partner": j.partner,
                                "capacity_mw": round(sum(p.capacity_mw for p in j.projects), 1), "has_data": r is not None}
        for k in INVESTOR_FIELDS:
            base[k] = getattr(r, k) if r else None
        headroom = r.dscr_actual - r.dscr_covenant_min if r and r.dscr_actual is not None and r.dscr_covenant_min is not None else None
        paid = r.equity_paid_usd_million if r else None
        base.update({
            "dscr_headroom": round(headroom, 3) if headroom is not None else None,
            "dscr_flag": None if headroom is None else "act" if headroom < 0 else "watch" if headroom < DSCR_WATCH_HEADROOM else "ok",
            "cumulative_dividends_usd_million": round(cum_div[j.id], 2),
            "cash_yield_pct": round((r.dividends_received_usd_million or 0) / paid * 100, 2) if r and paid else None,
            "dpi": round(cum_div[j.id] / paid, 3) if paid else None,
        })
        rows.append(base)
    paid = sum(r["equity_paid_usd_million"] or 0 for r in rows)
    div = sum(r["dividends_received_usd_million"] or 0 for r in rows)
    cum = sum(r["cumulative_dividends_usd_million"] for r in rows if r["has_data"])
    return {
        "years": years, "selected_year": sel, "locked": sel in locked_years(db), "rows": rows,
        "summary": {
            "equity_paid_usd_million": round(paid, 2),
            "equity_unpaid_commitment_usd_million": round(sum(r["equity_unpaid_commitment_usd_million"] or 0 for r in rows), 2),
            "dividends_received_usd_million": round(div, 2),
            "cumulative_dividends_usd_million": round(cum, 2),
            "cash_yield_pct": round(div / paid * 100, 2) if paid else None,
            "dpi": round(cum / paid, 3) if paid else None,
            "covenant_breaches": sum(1 for r in rows if r["dscr_flag"] == "act"),
            "covenant_watch": sum(1 for r in rows if r["dscr_flag"] == "watch"),
            "coverage": f"{sum(1 for r in rows if r['has_data'])} dari {len(rows)} JVC",
        },
    }


@router.get("/investor")
def investor(db: DB, user: CurrentUser, year: int | None = None) -> dict:
    if not can_view_investor(user):
        raise HTTPException(403, "Peran Anda tidak memiliki akses ke data investor")
    return build_investor(db, year)


# --- Metrik S dan G ---------------------------------------------------------
METRIC_FIELDS = [k for k in ESGMetricIn.model_fields if k not in ("project_id", "year")]
# Rujukan indikatif ke GRI Standards; wajib dikonfirmasi tim pelaporan. POJK 51 belum dipetakan.
GRI_MAP = [
    ("LTIFR dan fatalitas", "GRI 403-9", "LTI x 1.000.000 / jam kerja"),
    ("Tenaga kerja lokal dan perempuan", "GRI 405-1, 413-1", "Persentase terhadap total tenaga kerja"),
    ("Pengaduan masyarakat", "GRI 2-25, 413-1", "Pengaduan selesai / diterima"),
    ("Lahan dan KK terdampak", "GRI 413-2", "Hektare dibebaskan; kepala keluarga terdampak"),
    ("Konsumsi air", "GRI 303-5", "m3"),
    ("Limbah B3", "GRI 306-3", "ton"),
    ("Insiden lingkungan", "GRI 2-27", "Jumlah kejadian"),
    ("Belanja CSR", "GRI 203-1", "Rp juta"),
    ("TKDN", "GRI 204-1", "Persen; proksi belanja pemasok lokal"),
    ("Emisi GRK Scope 1, 2, 3", "GRI 305-1, 305-2, 305-3", "tCO2e; lihat menu Emisi Dihindari"),
]


@router.put("/esg-metrics")
def save_metric(body: ESGMetricIn, db: DB, user: EsgEditor) -> dict:
    p = db.get(Project, body.project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    return _save(db, user, ESGMetric, "esg_metric", p.name, {"project_id": p.id, "year": body.year},
                 body.model_dump(exclude={"project_id", "year"}))


def build_esg_metrics(db: Session, year: int | None) -> dict:
    names = {p.id: p.name for p in db.scalars(select(Project))}
    recs = [r for r in db.scalars(select(ESGMetric)) if r.project_id in names]
    years = sorted({r.year for r in recs})
    sel = year if year in years else (years[-1] if years else None)
    cur = sorted((r for r in recs if r.year == sel), key=lambda r: names[r.project_id])

    def total(key: str, among: list | None = None) -> float | None:
        vals = [getattr(r, key) for r in (among if among is not None else cur) if getattr(r, key) is not None]
        return sum(vals) if vals else None

    def ratio(num: str, den: str, scale: float = 100) -> float | None:
        # hanya baris yang mengisi KEDUA angka, agar pembilang dan penyebut sebanding
        both = [r for r in cur if getattr(r, num) is not None and getattr(r, den)]
        n, d = total(num, both), total(den, both)
        return round(n / d * scale, 2) if n is not None and d else None

    rows = []
    for r in cur:
        row: dict[str, Any] = {"project_id": r.project_id, "project_name": names[r.project_id], "year": r.year}
        row.update({k: getattr(r, k) for k in METRIC_FIELDS})
        row["ltifr"] = round(r.lti_count * 1_000_000 / r.work_hours, 2) if r.lti_count is not None and r.work_hours else None
        rows.append(row)
    return {
        "years": years, "selected_year": sel, "locked": sel in locked_years(db), "rows": rows,
        "summary": {
            "ltifr": ratio("lti_count", "work_hours", 1_000_000),
            "fatalities": total("fatalities"), "lti_count": total("lti_count"), "work_hours": total("work_hours"),
            "workforce_total": total("workforce_total"),
            "local_pct": ratio("workforce_local", "workforce_total"),
            "female_pct": ratio("workforce_female", "workforce_total"),
            "grievances_received": total("grievances_received"),
            "grievance_resolution_pct": ratio("grievances_resolved", "grievances_received"),
            "environmental_incidents": total("environmental_incidents"),
            "water_m3": total("water_m3"), "hazardous_waste_ton": total("hazardous_waste_ton"),
            "csr_idr_million": total("csr_idr_million"), "land_acquired_ha": total("land_acquired_ha"),
            "households_affected": total("households_affected"),
            "coverage": f"{len(cur)} dari {len(names)} proyek",
        },
        "gri_map": [{"metric": m, "reference": ref, "definition": d} for m, ref, d in GRI_MAP],
    }


@router.get("/esg-metrics")
def esg_metrics(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    return build_esg_metrics(db, year)


# --- Penguncian periode -----------------------------------------------------
@router.get("/periods")
def periods(db: DB, _: CurrentUser) -> dict:
    locked = {p.year: p for p in db.scalars(select(ReportingPeriod))}
    rows = em.compute_rows(db)
    out = []
    for y in sorted({r.year for r in rows} | set(locked), reverse=True):
        yr = [r for r in rows if r.year == y]
        p = locked.get(y)
        out.append({
            "year": y, "locked": p is not None, "locked_at": p.locked_at if p else None, "locked_by": p.locked_by if p else None,
            "note": p.note if p else "", "avoided_tco2e": em.summarize(yr)["avoided_tco2e"], "gwh": em.summarize(yr)["gwh"],
            "unverified_factors": any(not r.factor_verified for r in yr),
        })
    return {"periods": out}


@router.post("/periods/{year}/lock")
def lock_period(year: int, body: LockIn, db: DB, user: Admin) -> dict:
    if db.scalar(select(ReportingPeriod).where(ReportingPeriod.year == year)):
        raise HTTPException(409, f"Periode {year} sudah dikunci")
    rows = em.compute_rows(db, year)
    if not rows:
        raise HTTPException(422, f"Tidak ada data produksi tahun {year} untuk dikunci")
    unverified = sorted({f"{r.factor_grid} {r.factor_year}" for r in rows if not r.factor_verified})
    if unverified:
        raise HTTPException(422, "Periode tidak dapat dikunci: faktor emisi belum diverifikasi (" + ", ".join(unverified) + ")")
    totals = em.summarize(rows)
    db.add(ReportingPeriod(year=year, locked_by=user.email, note=body.note,
                           snapshot={"rows": [r.dict() for r in rows], "totals": totals,
                                     # seluruh isi laporan dibekukan: kapasitas, daftar proyek, risiko, target, investor, metrik
                                     "report": reports.freeze(reports.build_data(db, year))}))
    audit.record(db, user, "lock", "reporting_period", year, f"Kunci periode {year}: {totals['avoided_tco2e']} tCO2e dihindari")
    db.commit()
    return {"year": year, "locked": True, "totals": totals}


@router.post("/periods/{year}/unlock")
def unlock_period(year: int, body: LockIn, db: DB, user: Admin) -> dict:
    p = db.scalar(select(ReportingPeriod).where(ReportingPeriod.year == year))
    if p is None:
        raise HTTPException(404, f"Periode {year} tidak terkunci")
    if len(body.note.strip()) < 10:
        raise HTTPException(422, "Alasan membuka kunci wajib diisi (minimal 10 karakter)")
    audit.record(db, user, "unlock", "reporting_period", year, f"Buka kunci periode {year}: {body.note.strip()}",
                 {"avoided_tco2e_terkunci": {"dari": p.snapshot.get("totals", {}).get("avoided_tco2e"), "ke": "dihitung ulang"}})
    db.delete(p)
    db.commit()
    return {"year": year, "locked": False}


# --- Peringatan -------------------------------------------------------------
@router.get("/alerts")
def alerts(db: DB, user: CurrentUser) -> dict:
    """Hal yang perlu perhatian manajemen, dihitung dari data terkini (bukan disimpan)."""
    from ..models import ChangeRequest, RiskAssessment
    from ..services.approvals import REGISTRY

    out: list[dict] = []

    def _n(v: float, d: int) -> str:
        return f"{v:,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")

    def add(severity: str, category: str, title: str, detail: str, href: str) -> None:
        out.append({"severity": severity, "category": category, "title": title, "detail": detail, "href": href})

    perf = build_performance(db, None)
    y = perf["selected_year"]
    for r in perf["rows"]:
        if r["status_flag"] == "act":
            add("act", "Produksi", f"{r['project_name']} tertinggal dari target {y}",
                f"Capaian {_n(r['achievement'] * 100, 1)}% terhadap target prorata ({r['prorata_method']}), selisih {_n(r['gap_gwh'], 1)} GWh", "/performance")
        elif r["below_p90"]:
            add("watch", "Produksi", f"{r['project_name']} di bawah P90",
                f"Produksi disetahunkan {_n(r['annualized_gwh'], 1)} GWh terhadap P90 {_n(r['p90_gwh'], 1)} GWh", "/performance")
    for s in perf["schedule"]:
        if s["status"] != "Operation" and s["slip_days"] > 90:
            add("act" if s["slip_days"] > 180 else "watch", "Jadwal", f"COD {s['project_name']} mundur {s['slip_days']} hari",
                f"Rencana awal {s['cod_baseline_date']:%d-%m-%Y}, terkini {s['cod_date']:%d-%m-%Y}", "/performance")
    inv = build_investor(db, None)
    for r in inv["rows"] if can_view_investor(user) else []:
        if r["dscr_flag"] in ("act", "watch"):
            add(r["dscr_flag"], "Kovenan", f"DSCR {r['jvc_name']} {'di bawah kovenan' if r['dscr_flag'] == 'act' else 'mendekati kovenan'}",
                f"{_n(r['dscr_actual'], 2)}x terhadap minimum {_n(r['dscr_covenant_min'], 2)}x ({inv['selected_year']})", "/investor")
    esg = build_esg_metrics(db, None)
    for r in esg["rows"]:
        if r["fatalities"]:
            add("act", "K3", f"{r['fatalities']} fatalitas di {r['project_name']}", f"Tahun {r['year']}", "/esg-metrics")
        if r["grievances_received"] and (r["grievances_resolved"] or 0) < r["grievances_received"]:
            add("watch", "Sosial", f"Pengaduan belum selesai di {r['project_name']}",
                f"{r['grievances_received'] - (r['grievances_resolved'] or 0)} dari {r['grievances_received']} pengaduan masih terbuka ({r['year']})", "/esg-metrics")
    latest: dict[int, RiskAssessment] = {}
    for ra in db.scalars(select(RiskAssessment).order_by(RiskAssessment.assessed_on, RiskAssessment.id)):
        latest[ra.project_id] = ra
    names = {p.id: p.name for p in db.scalars(select(Project))}
    for pid, ra in latest.items():
        if ra.level == "High" and pid in names:
            add("watch", "Risiko iklim", f"Risiko fisik tinggi: {names[pid]}", f"Skor {_n(ra.score, 2)}, dinilai {ra.assessed_on:%d-%m-%Y}", "/risk")
    rows = em.compute_rows(db)
    unverified = sorted({r.year for r in rows if not r.factor_verified})
    if unverified:
        add("act", "Integritas data", "Faktor emisi belum diverifikasi",
            f"Dipakai untuk tahun {', '.join(map(str, unverified))}; angka emisi indikatif dan periode tidak dapat dikunci", "/emissions")
    last_full = [yr for yr in sorted({r.year for r in rows}) if yr < (max((r.year for r in rows), default=0))]
    open_years = [yr for yr in last_full if yr not in locked_years(db)]
    if open_years:
        add("watch", "Integritas data", "Periode lampau belum dikunci", f"Tahun {', '.join(map(str, open_years))} masih dapat berubah", "/admin")
    from .evidence import build_completeness

    comp = build_completeness(db, None)
    late = [r for r in comp["rows"] if r["missing"]]
    if late:
        add("act" if any(r["missing"] >= 2 for r in late) else "watch", "Kelengkapan data", f"{comp['missing_total']} laporan produksi bulanan belum masuk",
            "; ".join(f"{r['project_name']} ({r['missing']} bulan)" for r in late[:4]), "/production")
    pending = list(db.scalars(select(ChangeRequest).where(ChangeRequest.status == "pending")))
    mine = sum(1 for c in pending if c.action in REGISTRY and user.role in REGISTRY[c.action].roles and c.requested_by != user.email)
    if pending:
        add("watch", "Persetujuan", f"{len(pending)} pengajuan menunggu persetujuan",
            f"{mine} dapat Anda proses" if mine else "Menunggu pengguna lain yang berwenang", "/approvals")
    out.sort(key=lambda a: (a["severity"] != "act", a["category"]))
    return {"alerts": out, "act": sum(1 for a in out if a["severity"] == "act"), "watch": sum(1 for a in out if a["severity"] == "watch")}
