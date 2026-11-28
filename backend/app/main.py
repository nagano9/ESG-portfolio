import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import approvals, auth, dashboard, emissions, enrichment, evidence, production, projects, reports, risk

log = logging.getLogger("plnnr")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.assert_safe()
    if settings.auto_create_schema:  # produksi: skema dikelola Alembic (alembic upgrade head)
        Base.metadata.create_all(engine)
    if settings.seed_on_startup:
        from .seed import seed

        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(IntegrityError)
async def integrity_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    log.warning("Integrity error: %s", exc.orig)
    return JSONResponse(status_code=409, content={"detail": "Data bertentangan dengan data yang sudah ada"})


for r in (approvals, auth, evidence, projects, production, emissions, dashboard, risk, reports, enrichment):
    app.include_router(r.router)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "app": settings.app_name}
