"""Simulated external Ads API (Mock Google Ads / Meta Ads feed for AdPulse)."""

import hashlib
import math
from datetime import UTC, datetime
from typing import Any

# Simulated campaign catalog mapped by advertiser slug
SIMULATED_CAMPAIGNS: list[dict[str, Any]] = [
    {
        "advertiser_slug": "acme-retail",
        "external_id": "gads-acme-101",
        "name": "Acme - Brand Search Exact",
        "channel": "search",
        "status": "active",
        "daily_budget": 1200.0,
        "target_cpa": 22.0,
        "baseline_ctr": 0.052,
        "anomaly_profile": "normal",
    },
    {
        "advertiser_slug": "acme-retail",
        "external_id": "gads-acme-102",
        "name": "Acme - Summer Footwear PMax",
        "channel": "pmax",
        "status": "active",
        "daily_budget": 2500.0,
        "target_cpa": 30.0,
        "baseline_ctr": 0.031,
        "anomaly_profile": "budget_burn",
    },
    {
        "advertiser_slug": "acme-retail",
        "external_id": "gads-acme-103",
        "name": "Acme - Retargeting Display",
        "channel": "display",
        "status": "active",
        "daily_budget": 800.0,
        "target_cpa": 18.0,
        "baseline_ctr": 0.024,
        "anomaly_profile": "ctr_drop",
    },
    {
        "advertiser_slug": "nova-saas",
        "external_id": "gads-nova-201",
        "name": "Nova - Enterprise Demo Search",
        "channel": "search",
        "status": "active",
        "daily_budget": 3000.0,
        "target_cpa": 85.0,
        "baseline_ctr": 0.044,
        "anomaly_profile": "cpa_spike",
    },
    {
        "advertiser_slug": "nova-saas",
        "external_id": "gads-nova-202",
        "name": "Nova - Competitor Comparison",
        "channel": "search",
        "status": "active",
        "daily_budget": 1500.0,
        "target_cpa": 65.0,
        "baseline_ctr": 0.038,
        "anomaly_profile": "normal",
    },
]

WEBHOOK_LOG: list[dict[str, Any]] = []


def _deterministic_jitter(key: str, low: float = 0.9, high: float = 1.1) -> float:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    ratio = int(digest[:8], 16) / 0xFFFFFFFF
    return low + (high - low) * ratio


def simulate_hourly_metric(campaign: dict[str, Any], ts: datetime) -> dict[str, Any]:
    """Generate deterministic-yet-realistic hourly metrics for a simulated campaign."""
    ts_hour = ts.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    hour = ts_hour.hour
    key = f"{campaign['external_id']}:{ts_hour.isoformat()}"
    jitter = _deterministic_jitter(key, 0.88, 1.12)

    daily_budget = campaign["daily_budget"]
    base_hourly_spend = (daily_budget / 24.0) * jitter
    profile = campaign.get("anomaly_profile", "normal")

    # Diurnal traffic curve (higher during 09:00-20:00 UTC)
    diurnal = 0.65 + 0.55 * max(0.0, math.sin((hour - 6) * math.pi / 14.0))
    spend = round(base_hourly_spend * diurnal, 2)

    # Compute cumulative daily spend up to this hour
    cumulative = 0.0
    for h in range(hour + 1):
        h_ts = ts_hour.replace(hour=h)
        h_key = f"{campaign['external_id']}:{h_ts.isoformat()}"
        h_jitter = _deterministic_jitter(h_key, 0.88, 1.12)
        h_diurnal = 0.65 + 0.55 * max(0.0, math.sin((h - 6) * math.pi / 14.0))
        h_spend = (daily_budget / 24.0) * h_jitter * h_diurnal
        if profile == "budget_burn" and h >= 7:
            h_spend *= 2.35
        cumulative += h_spend

    if profile == "budget_burn" and hour >= 7:
        spend = round(spend * 2.35, 2)

    cumulative_daily_spend = round(min(cumulative, daily_budget * 1.18), 2)

    # Impressions & CTR
    cpc = max(0.45, campaign["target_cpa"] * 0.08 * jitter)
    impressions = max(500, int((spend / cpc) / max(campaign["baseline_ctr"], 0.005)))
    ctr = campaign["baseline_ctr"] * _deterministic_jitter(key + ":ctr", 0.92, 1.08)

    if profile == "ctr_drop" and hour >= 10:
        ctr *= 0.52  # ~48% CTR drop to trigger CTR drop rules

    clicks = max(1, int(round(impressions * ctr)))
    actual_ctr = round(clicks / impressions, 5)

    # Conversions & CPA
    cvr = 0.085 * _deterministic_jitter(key + ":cvr", 0.85, 1.15)
    if profile == "cpa_spike":
        cvr *= 0.48  # Fewer conversions -> higher CPA

    conversions = max(0, int(round(clicks * cvr)))
    cpa = round(spend / conversions, 2) if conversions > 0 else round(spend * 1.5, 2)

    return {
        "campaign_external_id": campaign["external_id"],
        "advertiser_slug": campaign["advertiser_slug"],
        "timestamp": ts_hour.isoformat(),
        "impressions": impressions,
        "clicks": clicks,
        "conversions": conversions,
        "spend": spend,
        "cumulative_daily_spend": cumulative_daily_spend,
        "ctr": actual_ctr,
        "cpa": cpa,
        "daily_budget": daily_budget,
    }
