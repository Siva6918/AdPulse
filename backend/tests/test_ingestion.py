"""Tests for idempotent hourly_metrics ingestion."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion import run_ingestion_cycle, upsert_hourly_metric
from app.models import Campaign, HourlyMetric


def test_upsert_hourly_metric_is_idempotent(
    db_session: Session, seeded_tenants: dict
) -> None:
    camp = db_session.scalar(select(Campaign).where(Campaign.external_id == "ext-acme-1"))
    assert camp is not None

    ts = datetime(2026, 12, 13, 10, 15, 30, tzinfo=UTC)
    upsert_hourly_metric(
        db_session,
        campaign_id=camp.id,
        timestamp=ts,
        impressions=1000,
        clicks=50,
        conversions=5,
        spend=40.0,
        cumulative_daily_spend=200.0,
        ctr=0.05,
        cpa=8.0,
    )
    # Second upsert at same hour should update, not insert duplicate
    upsert_hourly_metric(
        db_session,
        campaign_id=camp.id,
        timestamp=ts,
        impressions=1200,
        clicks=60,
        conversions=6,
        spend=48.0,
        cumulative_daily_spend=208.0,
        ctr=0.05,
        cpa=8.0,
    )
    db_session.commit()

    count = db_session.scalar(
        select(func.count()).select_from(HourlyMetric).where(HourlyMetric.campaign_id == camp.id)
    )
    assert count == 1
    row = db_session.scalar(select(HourlyMetric).where(HourlyMetric.campaign_id == camp.id))
    assert row is not None
    assert row.impressions == 1200
    assert row.spend == 48.0


def test_run_ingestion_cycle_twice_produces_no_duplicates(
    db_session: Session, seeded_tenants: dict
) -> None:
    ts = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    ingested_1, _ = run_ingestion_cycle(db_session, target_timestamp=ts, dispatch_webhooks=False)
    ingested_2, _ = run_ingestion_cycle(db_session, target_timestamp=ts, dispatch_webhooks=False)
    assert ingested_1 == 2
    assert ingested_2 == 2

    total = db_session.scalar(select(func.count()).select_from(HourlyMetric))
    assert total == 2
