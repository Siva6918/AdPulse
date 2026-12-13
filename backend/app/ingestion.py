"""Idempotent hourly metrics ingestion and APScheduler background job."""

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.mock_ads import SIMULATED_CAMPAIGNS, simulate_hourly_metric
from app.models import Advertiser, Campaign, HourlyMetric
from app.rule_engine import evaluate_all_rules_for_campaign

logger = logging.getLogger(__name__)


def upsert_hourly_metric(
    db: Session,
    *,
    campaign_id: int,
    timestamp: datetime,
    impressions: int,
    clicks: int,
    conversions: int,
    spend: float,
    cumulative_daily_spend: float,
    ctr: float,
    cpa: float,
) -> HourlyMetric:
    """Idempotently upsert an HourlyMetric keyed by (campaign_id, timestamp)."""
    ts_utc = timestamp.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    values = {
        "campaign_id": campaign_id,
        "timestamp": ts_utc,
        "impressions": impressions,
        "clicks": clicks,
        "conversions": conversions,
        "spend": spend,
        "cumulative_daily_spend": cumulative_daily_spend,
        "ctr": ctr,
        "cpa": cpa,
    }
    update_cols = {
        "impressions": impressions,
        "clicks": clicks,
        "conversions": conversions,
        "spend": spend,
        "cumulative_daily_spend": cumulative_daily_spend,
        "ctr": ctr,
        "cpa": cpa,
    }

    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect_name == "postgresql":
        stmt = (
            pg_insert(HourlyMetric)
            .values(**values)
            .on_conflict_do_update(
                constraint="uq_hourly_metrics_campaign_ts",
                set_=update_cols,
            )
        )
        db.execute(stmt)
    elif dialect_name == "sqlite":
        stmt = (
            sqlite_insert(HourlyMetric)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["campaign_id", "timestamp"],
                set_=update_cols,
            )
        )
        db.execute(stmt)
    else:
        existing = db.scalar(
            select(HourlyMetric).where(
                HourlyMetric.campaign_id == campaign_id,
                HourlyMetric.timestamp == ts_utc,
            )
        )
        if existing is None:
            db.add(HourlyMetric(**values))
        else:
            for k, v in update_cols.items():
                setattr(existing, k, v)

    db.flush()
    metric = db.scalar(
        select(HourlyMetric).where(
            HourlyMetric.campaign_id == campaign_id,
            HourlyMetric.timestamp == ts_utc,
        )
    )
    assert metric is not None
    return metric


def run_ingestion_cycle(
    db: Session,
    target_timestamp: datetime | None = None,
    dispatch_webhooks: bool = True,
) -> tuple[int, int]:
    """Ingest hourly metrics for all campaigns and evaluate alert rules."""
    ts = (target_timestamp or datetime.now(UTC)).astimezone(UTC).replace(
        minute=0, second=0, microsecond=0
    )
    sim_by_ext_id = {c["external_id"]: c for c in SIMULATED_CAMPAIGNS}

    campaigns = list(db.scalars(select(Campaign).where(Campaign.status == "active")).all())
    advertisers_by_id = {
        adv.id: adv for adv in db.scalars(select(Advertiser)).all()
    }

    ingested_count = 0
    alerts_count = 0

    for campaign in campaigns:
        sim_cfg = sim_by_ext_id.get(campaign.external_id)
        if sim_cfg is None:
            sim_cfg = {
                "external_id": campaign.external_id,
                "advertiser_slug": "custom",
                "daily_budget": campaign.daily_budget,
                "target_cpa": campaign.target_cpa,
                "baseline_ctr": campaign.baseline_ctr,
                "anomaly_profile": "normal",
            }

        sim_data = simulate_hourly_metric(sim_cfg, ts)
        metric = upsert_hourly_metric(
            db,
            campaign_id=campaign.id,
            timestamp=ts,
            impressions=sim_data["impressions"],
            clicks=sim_data["clicks"],
            conversions=sim_data["conversions"],
            spend=sim_data["spend"],
            cumulative_daily_spend=sim_data["cumulative_daily_spend"],
            ctr=sim_data["ctr"],
            cpa=sim_data["cpa"],
        )
        ingested_count += 1

        advertiser = advertisers_by_id.get(campaign.advertiser_id)
        if advertiser is not None:
            created = evaluate_all_rules_for_campaign(
                db,
                advertiser=advertiser,
                campaign=campaign,
                latest=metric,
                dispatch_webhooks=dispatch_webhooks,
            )
            alerts_count += len(created)

    db.commit()
    logger.info(
        "Ingestion cycle complete at %s: %d metrics upserted, %d alerts triggered",
        ts.isoformat(),
        ingested_count,
        alerts_count,
    )
    return ingested_count, alerts_count


def scheduled_ingestion_job() -> None:
    """APScheduler entrypoint creating a scoped DB session per run."""
    db = SessionLocal()
    try:
        run_ingestion_cycle(db, dispatch_webhooks=False)
    except Exception:
        db.rollback()
        logger.exception("Scheduled ingestion job failed")
    finally:
        db.close()
