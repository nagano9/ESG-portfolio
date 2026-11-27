from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .. import audit
from ..models import ChecklistItem, Project, RiskAssessment, User
from ..schemas import ChecklistUpdate, RiskIn, RiskOut
from ..security import DB, ROLE_ESG, CurrentUser, require_roles
from ..services.risk import EP_CODES, EQUATOR_PRINCIPLES, HAZARDS, score_hazards

router = APIRouter(prefix="/api/risk", tags=["risk"])
EsgEditor = Annotated[User, Depends(require_roles(*ROLE_ESG))]


def _out(r: RiskAssessment) -> RiskOut:
    out = RiskOut.model_validate(r)
    out.project_name = r.project.name
    return out


@router.get("/hazards")
def hazards(_: CurrentUser) -> dict:
    return {"hazards": HAZARDS, "principles": [{"code": c, "title": t, "description": d} for c, t, d in EQUATOR_PRINCIPLES]}


@router.get("/assessments", response_model=list[RiskOut])
def list_assessments(db: DB, _: CurrentUser, project_id: int | None = None) -> list[RiskOut]:
    q = (
        select(RiskAssessment)
        .options(selectinload(RiskAssessment.project))
        .order_by(RiskAssessment.assessed_on.desc(), RiskAssessment.id.desc())
    )
    if project_id:
        q = q.where(RiskAssessment.project_id == project_id)
    return [_out(r) for r in db.scalars(q)]


@router.post("/assessments", response_model=RiskOut, status_code=201)
def create_assessment(body: RiskIn, db: DB, user: EsgEditor) -> RiskOut:
    project = db.get(Project, body.project_id)
    if project is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    score, level = score_hazards(body.hazards)
    r = RiskAssessment(**body.model_dump(), score=score, level=level, assessor=user.full_name)
    db.add(r)
    db.flush()
    audit.record(db, user, "create", "risk_assessment", r.id, f"{project.name} · {level} ({score})")
    db.commit()
    db.refresh(r)
    return _out(r)


@router.get("/overview")
def overview(db: DB, _: CurrentUser) -> list[dict]:
    """Per proyek: penilaian risiko terbaru dan kemajuan checklist uji tuntas."""
    out = []
    q = select(Project).options(selectinload(Project.risks), selectinload(Project.checklist)).order_by(Project.name)
    for p in db.scalars(q):
        latest = max(p.risks, key=lambda r: (r.assessed_on, r.id), default=None)
        applicable = [c for c in p.checklist if c.status != "na"]
        n_app = len(EQUATOR_PRINCIPLES) - sum(1 for c in p.checklist if c.status == "na")
        out.append(
            {
                "project_id": p.id,
                "project_name": p.name,
                "technology": p.technology,
                "status": p.status,
                "es_category": p.es_category,
                "risk_level": latest.level if latest else None,
                "risk_score": latest.score if latest else None,
                "assessed_on": latest.assessed_on if latest else None,
                "hazards": latest.hazards if latest else None,
                "checklist_full": sum(1 for c in applicable if c.status == "full"),
                "checklist_partial": sum(1 for c in applicable if c.status == "partial"),
                "checklist_applicable": n_app,
            }
        )
    return out


@router.get("/checklist/{project_id}")
def get_checklist(project_id: int, db: DB, _: CurrentUser) -> dict:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    saved = {c.code: c for c in p.checklist}
    return {
        "project_id": p.id,
        "project_name": p.name,
        "es_category": p.es_category,
        "items": [
            {
                "code": code,
                "title": title,
                "description": desc,
                "status": saved[code].status if code in saved else "none",
                "evidence": saved[code].evidence if code in saved else "",
            }
            for code, title, desc in EQUATOR_PRINCIPLES
        ],
    }


@router.put("/checklist/{project_id}")
def put_checklist(project_id: int, body: ChecklistUpdate, db: DB, user: EsgEditor) -> dict:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Proyek tidak ditemukan")
    unknown = {i.code for i in body.items} - EP_CODES
    if unknown:
        raise HTTPException(422, f"Kode prinsip tidak dikenal: {', '.join(sorted(unknown))}")
    saved = {c.code: c for c in p.checklist}
    changes: dict = {}
    if p.es_category != body.es_category:
        changes["es_category"] = {"dari": p.es_category, "ke": body.es_category}
        p.es_category = body.es_category
    for item in body.items:
        c = saved.get(item.code)
        old = c.status if c else "none"
        if c is None:
            c = ChecklistItem(project_id=p.id, code=item.code)
            db.add(c)
        c.status, c.evidence = item.status, item.evidence.strip()
        if old != item.status:
            changes[item.code] = {"dari": old, "ke": item.status}
    audit.record(db, user, "update", "esg_checklist", p.id, p.name, changes)
    db.commit()
    db.refresh(p)
    return get_checklist(project_id, db, user)
