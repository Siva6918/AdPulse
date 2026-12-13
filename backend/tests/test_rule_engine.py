"""Unit tests for the safe JSON rule engine (no eval)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Advertiser, AlertRule, Campaign, HourlyMetric
from app.rule_engine import evaluate_all_rules_for_campaign, evaluate_rule_for_campaign


def test_budget_pacing_before_hour_triggers(
    db_session: Session, seeded_tenants: dict[str, Advertiser]
) -> None:
    acme = seeded_tenants["acme"]
    camp = db_session.scalar(select(Campaign).where(Campaign.advertiser_id == acme.id))
    assert camp is not None

    rule = AlertRule(
        advertiser_id=acme.id,
        name="Early Burn",
        description=">85% before 14:00",
        severity="critical",
        is_active=True,
        conditions={
            "logic": "AND",
            "budget_pacing_gt": {"threshold": 0.85, "before_hour_utc": 14},
        },
        recommended_action="Throttle bids",
    )
    db_session.add(rule)
    db_session.flush()

    metric_early = HourlyMetric(
        campaign_id=camp.id,
        timestamp=datetime(2026, 12, 13, 11, 0, tzinfo=UTC),
        impressions=10000,
        clicks=500,
        conversions=25,
        spend=150.0,
        cumulative_daily_spend=900.0,  # 90% of 1000
        ctr=0.05,
        cpa=6.0,
    )
    db_session.add(metric_early)
    db_session.flush()

    outcome = evaluate_rule_for_campaign(db_session, rule, camp, metric_early)
    assert outcome.triggered is True
    assert "90.0%" in outcome.reasons[0]

    # After 14:00 UTC, same spend should NOT trigger
    metric_late = HourlyMetric(
        campaign_id=camp.id,
        timestamp=datetime(2026, 12, 13, 16, 0, tzinfo=UTC),
        impressions=10000,
        clicks=500,
        conversions=25,
        spend=50.0,
        cumulative_daily_spend=900.0,
        ctr=0.05,
        cpa=2.0,
    )
    db_session.add(metric_late)
    db_session.flush()

    outcome_late = evaluate_rule_for_campaign(db_session, rule, camp, metric_late)
    assert outcome_late.triggered is False


def test_cpa_multiplier_and_ctr_drop_rules(
    db_session: Session, seeded_tenants: dict[str, Advertiser]
) -> None:
    nova = seeded_tenants["nova"]
    camp = db_session.scalar(select(Campaign).where(Campaign.advertiser_id == nova.id))
    assert camp is not None  # target_cpa=50, baseline_ctr=0.03

    base_ts = datetime(2026, 12, 13, 8, 0, tzinfo=UTC)
    for h in range(4):
        db_session.add(
            HourlyMetric(
                campaign_id=camp.id,
                timestamp=base_ts + timedelta(hours=h),
                impressions=5000,
                clicks=150,
                conversions=3,
                spend=120.0,
                cumulative_daily_spend=120.0 * (h + 1),
                ctr=0.03,
                cpa=40.0,
            )
        )

    spike_ts = base_ts + timedelta(hours=4)
    latest = HourlyMetric(
        campaign_id=camp.id,
        timestamp=spike_ts,
        impressions=5000,
        clicks=75,  # CTR = 0.015 (50% drop)
        conversions=1,
        spend=80.0,
        cumulative_daily_spend=560.0,
        ctr=0.015,
        cpa=80.0,  # 1.6x target_cpa (50)
    )
    db_session.add(latest)

    rule = AlertRule(
        advertiser_id=nova.id,
        name="CPA + CTR Combined",
        description="Both CPA spike and CTR drop",
        severity="critical",
        is_active=True,
        conditions={
            "logic": "AND",
            "cpa_gt_target_mult": {"multiplier": 1.3},
            "ctr_drop_pct": {"drop_pct": 30.0, "lookback_hours": 6},
        },
        recommended_action="Refresh creatives and lower max CPA bid",
    )
    db_session.add(rule)
    db_session.commit()

    alerts = evaluate_all_rules_for_campaign(
        db_session, nova, camp, latest, dispatch_webhooks=False
    )
    assert len(alerts) == 1
    assert alerts[0].severity == "critical"
    assert "CPA" in alerts[0].message
    assert "CTR dropped" in alerts[0].message
