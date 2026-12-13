"""Demo data seeder for AdPulse advertisers, campaigns, rules, and 24h metrics."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ingestion import run_ingestion_cycle
from app.mock_ads import SIMULATED_CAMPAIGNS
from app.models import Advertiser, AlertRule, Campaign


def seed_demo_data(db: Session) -> dict[str, int]:
    """Idempotently seed demo advertisers, campaigns, alert rules, and 24h history."""
    settings = get_settings()

    advertiser_specs = [
        {
            "name": "Acme Retail",
            "slug": "acme-retail",
            "api_key": settings.demo_api_key_acme,
        },
        {
            "name": "Nova SaaS",
            "slug": "nova-saas",
            "api_key": settings.demo_api_key_nova,
        },
    ]

    adv_map: dict[str, Advertiser] = {}
    for spec in advertiser_specs:
        adv = db.scalar(select(Advertiser).where(Advertiser.slug == spec["slug"]))
        if adv is None:
            adv = Advertiser(**spec)
            db.add(adv)
            db.flush()
        adv_map[spec["slug"]] = adv

    for c_spec in SIMULATED_CAMPAIGNS:
        adv = adv_map[c_spec["advertiser_slug"]]
        existing = db.scalar(
            select(Campaign).where(Campaign.external_id == c_spec["external_id"])
        )
        if existing is None:
            db.add(
                Campaign(
                    advertiser_id=adv.id,
                    external_id=c_spec["external_id"],
                    name=c_spec["name"],
                    channel=c_spec["channel"],
                    status=c_spec["status"],
                    daily_budget=c_spec["daily_budget"],
                    target_cpa=c_spec["target_cpa"],
                    baseline_ctr=c_spec["baseline_ctr"],
                )
            )
    db.flush()

    default_rules = [
        {
            "advertiser_slug": "acme-retail",
            "name": "Early Daily Budget Burn (>85% before 18:00 UTC)",
            "description": "Detects campaigns exhausting daily budget too early in the day.",
            "severity": "critical",
            "conditions": {
                "logic": "AND",
                "budget_pacing_gt": {"threshold": 0.85, "before_hour_utc": 18},
            },
            "recommended_action": "Reduce bids by 15% or shift to standard ad delivery pacing.",
        },
        {
            "advertiser_slug": "acme-retail",
            "name": "Severe CTR Drop (>30% vs 6h baseline)",
            "description": "Detects sudden click-through-rate degradation indicating ad fatigue.",
            "severity": "warning",
            "conditions": {
                "logic": "OR",
                "ctr_drop_pct": {"drop_pct": 30.0, "lookback_hours": 6},
            },
            "recommended_action": "Rotate ad creatives and audit top search terms for irrelevance.",
        },
        {
            "advertiser_slug": "nova-saas",
            "name": "CPA Spike (>1.3x Target CPA)",
            "description": "Flags campaigns whose cost per acquisition exceeds 130% of target.",
            "severity": "critical",
            "conditions": {
                "logic": "OR",
                "cpa_gt_target_mult": {"multiplier": 1.3},
            },
            "recommended_action": (
                "Pause underperforming ad groups and tighten keyword match types."
            ),
        },
        {
            "advertiser_slug": "nova-saas",
            "name": "High Budget Pacing (>90%)",
            "description": "Alerts when cumulative spend approaches daily cap.",
            "severity": "warning",
            "conditions": {
                "logic": "OR",
                "budget_pacing_gt": {"threshold": 0.90, "before_hour_utc": None},
            },
            "recommended_action": "Review bid caps or reallocate budget from lower-ROAS campaigns.",
        },
    ]

    for r_spec in default_rules:
        adv = adv_map[r_spec["advertiser_slug"]]
        existing_rule = db.scalar(
            select(AlertRule).where(
                AlertRule.advertiser_id == adv.id,
                AlertRule.name == r_spec["name"],
            )
        )
        if existing_rule is None:
            db.add(
                AlertRule(
                    advertiser_id=adv.id,
                    name=r_spec["name"],
                    description=r_spec["description"],
                    severity=r_spec["severity"],
                    is_active=True,
                    conditions=r_spec["conditions"],
                    recommended_action=r_spec["recommended_action"],
                )
            )
    db.commit()

    # Backfill last 16 hours of today + current hour so pacing chart & rolling CTR are populated
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    total_ingested = 0
    total_alerts = 0
    for offset in range(15, -1, -1):
        ts = now - timedelta(hours=offset)
        ingested, alerts = run_ingestion_cycle(
            db, target_timestamp=ts, dispatch_webhooks=False
        )
        total_ingested += ingested
        total_alerts += alerts

    return {
        "advertisers": len(adv_map),
        "ingested_metrics": total_ingested,
        "alerts_triggered": total_alerts,
    }
