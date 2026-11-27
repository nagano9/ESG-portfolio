from collections import defaultdict

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..models import JVC, ProductionRecord, Project, RiskAssessment
from ..security import DB, CurrentUser
from ..services import emissions as em

router = APIRouter(prefix="/api", tags=["dashboard"])


def latest_risks(db) -> dict[int, RiskAssessment]:
    latest: dict[int, RiskAssessment] = {}
    for r in db.scalars(select(RiskAssessment).order_by(RiskAssessment.assessed_on, RiskAssessment.id)):
        latest[r.project_id] = r
    return latest


def build_dashboard(db, year: int | None = None) -> dict:
    # Proyek diarsipkan tetap ada di riwayat produksi/emisi, tetapi keluar dari KPI, peta, dan komposisi
    projects = list(db.scalars(select(Project).options(selectinload(Project.jvc)).where(Project.status != "Archived").order_by(Project.name)))
    rows = em.compute_rows(db)
    years = sorted({r.year for r in rows})
    sel = year if year in years else (years[-1] if years else None)
    year_rows = [r for r in rows if r.year == sel]
    totals = em.summarize(year_rows)
    risks = latest_risks(db)

    def mw(status: str | None = None, net: bool = False) -> float:
        return round(
            sum(
                p.capacity_mw * (p.equity_share_pct / 100 if net else 1)
                for p in projects
                if status is None or p.status == status
            ),
            2,
        )

    tech: dict[str, dict] = defaultdict(lambda: {"capacity_mw": 0.0, "count": 0})
    stat: dict[str, dict] = defaultdict(lambda: {"capacity_mw": 0.0, "count": 0})
    for p in projects:
        for bucket, key in ((tech, p.technology), (stat, p.status)):
            bucket[key]["capacity_mw"] += p.capacity_mw
            bucket[key]["count"] += 1

    gwh_by_project = {r.project_id: r for r in year_rows}

    # Tahun berjalan belum 12 bulan: bandingkan dengan periode yang sama tahun sebelumnya,
    # hanya untuk pasangan (proyek, bulan) yang ada di KEDUA tahun.
    cur: dict[tuple[int, int], float] = {}
    prev: dict[tuple[int, int], float] = {}
    if sel:
        q = select(ProductionRecord).where(ProductionRecord.period_month > 0, ProductionRecord.period_year.in_((sel, sel - 1)))
        for r in db.scalars(q):
            (cur if r.period_year == sel else prev)[(r.project_id, r.period_month)] = r.gwh
    cur_months = sorted({m for _, m in cur})
    common = cur.keys() & prev.keys()
    like_cur, like_prev = sum(cur[k] for k in common), sum(prev[k] for k in common)
    return {
        "years": years,
        "selected_year": sel,
        "kpis": {
            "operational_mw": mw("Operation"),
            "construction_mw": mw("Construction"),
            "development_mw": mw("Development"),
            "pipeline_mw": round(mw("Construction") + mw("Development"), 2),
            "total_mw": mw(),
            "net_equity_mw": mw(net=True),
            "project_count": len(projects),
            "jvc_count": db.scalar(select(func.count(JVC.id))) or 0,
            "production_gwh": totals["gwh"],
            "avoided_tco2e": totals["avoided_tco2e"],
            "avoided_equity_tco2e": totals["avoided_equity_tco2e"],
            "cumulative_avoided_tco2e": round(sum(r.avoided_tco2e for r in rows if sel and r.year <= sel), 1),
            "unverified_factors": totals["unverified_factors"],
            # 0 = hanya catatan tahunan; < 12 = tahun berjalan / tahun COD
            "months_reported": len(cur_months),
            "last_month": cur_months[-1] if cur_months else 0,
            "like_for_like_gwh": round(like_cur, 2),
            "prior_like_for_like_gwh": round(like_prev, 2),
            "yoy_like_for_like_pct": round((like_cur / like_prev - 1) * 100, 1) if like_prev else None,
        },
        "by_technology": sorted(
            ({"label": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in tech.items()),
            key=lambda x: -x["capacity_mw"],
        ),
        "by_status": [
            {"label": s, "capacity_mw": round(stat[s]["capacity_mw"], 2), "count": stat[s]["count"]}
            for s in ("Operation", "Construction", "Development")
        ],
        "annual": [
            {
                "year": y,
                "gwh": round(sum(r.gwh for r in rows if r.year == y), 2),
                "avoided_tco2e": round(sum(r.avoided_tco2e for r in rows if r.year == y), 1),
            }
            for y in years
        ],
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "jvc_name": p.jvc.name,
                "technology": p.technology,
                "status": p.status,
                "province": p.province,
                "regency": p.regency,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "capacity_mw": p.capacity_mw,
                "equity_share_pct": p.equity_share_pct,
                "gwh": round(gwh_by_project[p.id].gwh, 2) if p.id in gwh_by_project else None,
                "avoided_tco2e": round(gwh_by_project[p.id].avoided_tco2e, 1) if p.id in gwh_by_project else None,
                "risk_level": risks[p.id].level if p.id in risks else None,
            }
            for p in projects
        ],
    }


@router.get("/dashboard")
def dashboard(db: DB, _: CurrentUser, year: int | None = None) -> dict:
    return build_dashboard(db, year)
