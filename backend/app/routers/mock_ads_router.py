"""Mock Ads API router simulating external ad platform endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.mock_ads import SIMULATED_CAMPAIGNS, WEBHOOK_LOG, simulate_hourly_metric

router = APIRouter(prefix="/mock-ads", tags=["Mock Ads API (Simulation)"])


class WebhookPayload(BaseModel):
    alert_id: int
    advertiser_id: int
    advertiser_slug: str
    campaign_id: int
    campaign_external_id: str
    campaign_name: str
    severity: str
    message: str
    recommended_action: str
    metric_snapshot: dict
    triggered_at: str


@router.get("/campaigns")
def list_mock_campaigns(advertiser_slug: str | None = Query(default=None)) -> dict:
    """Return simulated campaigns (simulation only, not the real Google Ads API)."""
    items = SIMULATED_CAMPAIGNS
    if advertiser_slug:
        items = [c for c in items if c["advertiser_slug"] == advertiser_slug]
    return {
        "source": "mock-ads-simulator",
        "note": "Simulated Ads API data — not connected to the real Google Ads API.",
        "campaigns": items,
    }


@router.get("/metrics/hourly")
def get_mock_hourly_metrics(
    timestamp: datetime | None = Query(default=None),
    advertiser_slug: str | None = Query(default=None),
) -> dict:
    """Stream simulated hourly impressions, clicks, conversions, spend, and pacing."""
    ts = timestamp or datetime.now(UTC)
    campaigns = SIMULATED_CAMPAIGNS
    if advertiser_slug:
        campaigns = [c for c in campaigns if c["advertiser_slug"] == advertiser_slug]

    metrics = [simulate_hourly_metric(c, ts) for c in campaigns]
    return {
        "source": "mock-ads-simulator",
        "timestamp": ts.astimezone(UTC).replace(minute=0, second=0, microsecond=0).isoformat(),
        "metrics": metrics,
    }


@router.post("/alerts/webhook")
def receive_mock_webhook(payload: WebhookPayload) -> dict:
    """Receive simulated alert webhook notifications."""
    entry = payload.model_dump()
    WEBHOOK_LOG.append(entry)
    if len(WEBHOOK_LOG) > 100:
        del WEBHOOK_LOG[: len(WEBHOOK_LOG) - 100]
    return {"status": "received", "total_logged": len(WEBHOOK_LOG)}


@router.get("/alerts/webhook/log")
def list_mock_webhooks() -> dict:
    """Inspect recently dispatched mock webhook payloads."""
    return {"count": len(WEBHOOK_LOG), "webhooks": list(reversed(WEBHOOK_LOG))}
