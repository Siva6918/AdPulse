"""Spend pacing overview and manual ingestion trigger endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_advertiser
from app.database import get_db
from app.ingestion import run_ingestion_cycle
from app.models import Advertiser, Campaign, HourlyMetric
from app.schemas import IngestionRunOut, PacingOverviewOut, PacingPoint

router = APIRouter(prefix="/api", tags=["Metrics & Ingestion"])


@router.get("/metrics/pacing", response_model=PacingOverviewOut)
def get_spend_pacing(
    campaign_id: int | None = Query(default=None),
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> PacingOverviewOut:
    """Compute actual vs ideal cumulative spend pacing for the authenticated advertiser."""
    camp_stmt = select(Campaign).where(Campaign.advertiser_id == advertiser.id)
    if campaign_id is not None:
        camp_stmt = camp_stmt.where(Campaign.id == campaign_id)
    campaigns = list(db.scalars(camp_stmt).all())

    if not campaigns:
        return PacingOverviewOut(
            advertiser_id=advertiser.id,
            total_daily_budget=0.0,
            total_actual_spend=0.0,
            pacing_ratio=0.0,
            points=[],
        )

    total_budget = sum(c.daily_budget for c in campaigns)
    camp_ids = [c.id for c in campaigns]

    now_utc = datetime.now(UTC)
    day_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)

    metrics = list(
        db.scalars(
            select(HourlyMetric)
            .where(
                HourlyMetric.campaign_id.in_(camp_ids),
                HourlyMetric.timestamp >= day_start,
            )
            .order_by(HourlyMetric.timestamp)
        ).all()
    )

    # Fallback: if no metrics for today yet, use the latest 24h window
    if not metrics:
        metrics = list(
            db.scalars(
                select(HourlyMetric)
                .where(HourlyMetric.campaign_id.in_(camp_ids))
                .order_by(desc(HourlyMetric.timestamp))
                .limit(len(camp_ids) * 24)
            ).all()
        )
        metrics.reverse()

    by_ts: dict[datetime, float] = {}
    for m in metrics:
        ts_key = m.timestamp
        by_ts[ts_key] = by_ts.get(ts_key, 0.0) + m.cumulative_daily_spend

    points: list[PacingPoint] = []
    for ts_key in sorted(by_ts.keys()):
        hour_utc = ts_key.hour
        ideal_spend = round(total_budget * ((hour_utc + 1) / 24.0), 2)
        points.append(
            PacingPoint(
                hour_utc=hour_utc,
                timestamp=ts_key,
                actual_cumulative_spend=round(by_ts[ts_key], 2),
                ideal_cumulative_spend=ideal_spend,
                daily_budget=round(total_budget, 2),
            )
        )

    latest_actual = points[-1].actual_cumulative_spend if points else 0.0
    pacing_ratio = round(latest_actual / total_budget, 4) if total_budget > 0 else 0.0

    return PacingOverviewOut(
        advertiser_id=advertiser.id,
        total_daily_budget=round(total_budget, 2),
        total_actual_spend=latest_actual,
        pacing_ratio=pacing_ratio,
        points=points,
    )


@router.post("/ingest/run", response_model=IngestionRunOut)
def trigger_ingestion(
    _advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> IngestionRunOut:
    """Trigger an immediate idempotent ingestion and rule evaluation cycle."""
    ingested, alerts = run_ingestion_cycle(db, dispatch_webhooks=False)
    return IngestionRunOut(
        ingested_records=ingested,
        alerts_triggered=alerts,
        timestamp=datetime.now(UTC),
    )
