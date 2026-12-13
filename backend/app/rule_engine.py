"""Safe, typed JSON rule engine for AdPulse (no eval)."""

import logging
from dataclasses import dataclass
from datetime import timedelta

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Advertiser, Alert, AlertRule, Campaign, HourlyMetric
from app.schemas import RuleConditions

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EvaluationOutcome:
    """Result of evaluating a single AlertRule against a campaign's latest metrics."""

    triggered: bool
    reasons: list[str]
    metric_snapshot: dict


def evaluate_rule_for_campaign(
    db: Session,
    rule: AlertRule,
    campaign: Campaign,
    latest: HourlyMetric,
) -> EvaluationOutcome:
    """Evaluate a structured AlertRule against a campaign's latest HourlyMetric without eval."""
    parsed = RuleConditions.model_validate(rule.conditions)
    checks: list[bool] = []
    reasons: list[str] = []

    pacing_ratio = (
        latest.cumulative_daily_spend / campaign.daily_budget if campaign.daily_budget > 0 else 0.0
    )

    if parsed.budget_pacing_gt is not None:
        cond = parsed.budget_pacing_gt
        hour_ok = (
            True if cond.before_hour_utc is None else latest.timestamp.hour < cond.before_hour_utc
        )
        matched = hour_ok and pacing_ratio > cond.threshold
        checks.append(matched)
        if matched:
            hour_note = (
                f" before {cond.before_hour_utc:02d}:00 UTC"
                if cond.before_hour_utc is not None
                else ""
            )
            reasons.append(
                f"Budget pacing {pacing_ratio:.1%} exceeded {cond.threshold:.1%}{hour_note}"
            )

    if parsed.cpa_gt_target_mult is not None:
        cond = parsed.cpa_gt_target_mult
        threshold_cpa = cond.multiplier * campaign.target_cpa
        matched = campaign.target_cpa > 0 and latest.cpa > threshold_cpa
        checks.append(matched)
        if matched:
            reasons.append(
                f"CPA ${latest.cpa:.2f} exceeded {cond.multiplier:.2f}x target "
                f"(${threshold_cpa:.2f})"
            )

    baseline_ctr = campaign.baseline_ctr
    if parsed.ctr_drop_pct is not None:
        cond = parsed.ctr_drop_pct
        window_start = latest.timestamp - timedelta(hours=cond.lookback_hours)
        prior_stmt = (
            select(HourlyMetric.ctr)
            .where(
                HourlyMetric.campaign_id == campaign.id,
                HourlyMetric.timestamp >= window_start,
                HourlyMetric.timestamp < latest.timestamp,
            )
            .order_by(desc(HourlyMetric.timestamp))
        )
        prior_ctrs = list(db.scalars(prior_stmt).all())
        if prior_ctrs:
            baseline_ctr = sum(prior_ctrs) / len(prior_ctrs)

        drop_pct = ((baseline_ctr - latest.ctr) / baseline_ctr) * 100.0 if baseline_ctr > 0 else 0.0
        matched = baseline_ctr > 0 and drop_pct > cond.drop_pct
        checks.append(matched)
        if matched:
            reasons.append(
                f"CTR dropped {drop_pct:.1f}% (current {latest.ctr:.2%} vs "
                f"baseline {baseline_ctr:.2%})"
            )

    triggered = all(checks) if parsed.logic == "AND" else any(checks)
    snapshot = {
        "timestamp": latest.timestamp.isoformat(),
        "impressions": latest.impressions,
        "clicks": latest.clicks,
        "conversions": latest.conversions,
        "spend": round(latest.spend, 2),
        "cumulative_daily_spend": round(latest.cumulative_daily_spend, 2),
        "daily_budget": round(campaign.daily_budget, 2),
        "pacing_ratio": round(pacing_ratio, 4),
        "ctr": round(latest.ctr, 5),
        "baseline_ctr": round(baseline_ctr, 5),
        "cpa": round(latest.cpa, 2),
        "target_cpa": round(campaign.target_cpa, 2),
    }
    return EvaluationOutcome(triggered=triggered, reasons=reasons, metric_snapshot=snapshot)


def dispatch_alert_webhook(advertiser: Advertiser, alert: Alert, campaign: Campaign) -> bool:
    """Send alert payload to the advertiser's configured webhook URL or mock webhook."""
    settings = get_settings()
    target_url = advertiser.webhook_url or f"{settings.mock_ads_base_url}/alerts/webhook"
    payload = {
        "alert_id": alert.id,
        "advertiser_id": advertiser.id,
        "advertiser_slug": advertiser.slug,
        "campaign_id": campaign.id,
        "campaign_external_id": campaign.external_id,
        "campaign_name": campaign.name,
        "severity": alert.severity,
        "message": alert.message,
        "recommended_action": alert.recommended_action,
        "metric_snapshot": alert.metric_snapshot,
        "triggered_at": alert.triggered_at.isoformat(),
    }
    try:
        with httpx.Client(timeout=settings.webhook_timeout_seconds) as client:
            resp = client.post(target_url, json=payload)
            return 200 <= resp.status_code < 300
    except httpx.HTTPError as exc:
        logger.warning("Webhook dispatch failed for alert %s: %s", alert.id, exc)
        return False


def evaluate_all_rules_for_campaign(
    db: Session,
    advertiser: Advertiser,
    campaign: Campaign,
    latest: HourlyMetric,
    dispatch_webhooks: bool = True,
) -> list[Alert]:
    """Evaluate all active AlertRules for an advertiser against a campaign's latest metric."""
    rules_stmt = select(AlertRule).where(
        AlertRule.advertiser_id == advertiser.id,
        AlertRule.is_active.is_(True),
    )
    rules = list(db.scalars(rules_stmt).all())
    created_alerts: list[Alert] = []

    for rule in rules:
        outcome = evaluate_rule_for_campaign(db, rule, campaign, latest)
        if not outcome.triggered:
            continue

        # Avoid duplicate open alerts for the same rule, campaign, and metric timestamp
        existing_stmt = select(Alert).where(
            Alert.advertiser_id == advertiser.id,
            Alert.campaign_id == campaign.id,
            Alert.rule_id == rule.id,
            Alert.status == "open",
        )
        existing_open = db.scalar(existing_stmt)
        if existing_open is not None:
            continue

        message = f"[{campaign.name}] {rule.name}: " + "; ".join(outcome.reasons)
        alert = Alert(
            advertiser_id=advertiser.id,
            campaign_id=campaign.id,
            rule_id=rule.id,
            severity=rule.severity,
            status="open",
            metric_snapshot=outcome.metric_snapshot,
            message=message,
            recommended_action=rule.recommended_action,
            webhook_dispatched=False,
        )
        db.add(alert)
        db.flush()

        if dispatch_webhooks:
            alert.webhook_dispatched = dispatch_alert_webhook(advertiser, alert, campaign)

        created_alerts.append(alert)

    return created_alerts
