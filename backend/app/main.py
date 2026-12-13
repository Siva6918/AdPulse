"""AdPulse FastAPI application entrypoint with APScheduler background ingestion."""

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.ingestion import scheduled_ingestion_job
from app.routers import advertisers, alerts, campaigns, metrics, mock_ads_router, rules
from app.seed import seed_demo_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize schema/seed data on startup and run APScheduler ingestion loop."""
    settings = get_settings()
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()

    scheduler: BackgroundScheduler | None = None
    if settings.enable_scheduler:
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(
            scheduled_ingestion_job,
            trigger="interval",
            seconds=settings.ingest_interval_seconds,
            id="adpulse_hourly_ingest",
            replace_existing=True,
        )
        scheduler.start()
        logger.info(
            "APScheduler started with interval=%ds", settings.ingest_interval_seconds
        )

    yield

    if scheduler is not None:
        scheduler.shutdown(wait=False)
        logger.info("APScheduler shut down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AdPulse API",
        description="Multi-client campaign monitoring, budget pacing, and rule-based alerting.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(advertisers.router)
    app.include_router(campaigns.router)
    app.include_router(metrics.router)
    app.include_router(rules.router)
    app.include_router(alerts.router)
    app.include_router(mock_ads_router.router)

    @app.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "adpulse-api"}

    return app


app = create_app()
