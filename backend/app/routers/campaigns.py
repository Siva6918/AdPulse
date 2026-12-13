"""Campaign and per-campaign hourly metrics endpoints with strict tenant isolation."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_advertiser
from app.database import get_db
from app.models import Advertiser, Campaign, HourlyMetric
from app.schemas import CampaignWithLatestMetric, HourlyMetricOut

router = APIRouter(prefix="/api/campaigns", tags=["Campaigns"])


@router.get("", response_model=list[CampaignWithLatestMetric])
def list_campaigns(
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> list[CampaignWithLatestMetric]:
    """List all campaigns for the authenticated advertiser with latest metric summary."""
    campaigns = list(
        db.scalars(
            select(Campaign)
            .where(Campaign.advertiser_id == advertiser.id)
            .order_by(Campaign.id)
        ).all()
    )
    results: list[CampaignWithLatestMetric] = []
    for camp in campaigns:
        latest = db.scalar(
            select(HourlyMetric)
            .where(HourlyMetric.campaign_id == camp.id)
            .order_by(desc(HourlyMetric.timestamp))
            .limit(1)
        )
        pacing = (
            round(latest.cumulative_daily_spend / camp.daily_budget, 4)
            if latest and camp.daily_budget > 0
            else 0.0
        )
        results.append(
            CampaignWithLatestMetric(
                id=camp.id,
                advertiser_id=camp.advertiser_id,
                external_id=camp.external_id,
                name=camp.name,
                channel=camp.channel,
                status=camp.status,
                daily_budget=camp.daily_budget,
                target_cpa=camp.target_cpa,
                baseline_ctr=camp.baseline_ctr,
                created_at=camp.created_at,
                latest_spend=latest.spend if latest else 0.0,
                latest_cumulative_spend=latest.cumulative_daily_spend if latest else 0.0,
                latest_ctr=latest.ctr if latest else 0.0,
                latest_cpa=latest.cpa if latest else 0.0,
                pacing_ratio=pacing,
                last_updated=latest.timestamp if latest else None,
            )
        )
    return results


@router.get("/{campaign_id}/metrics", response_model=list[HourlyMetricOut])
def get_campaign_metrics(
    campaign_id: int,
    limit: int = Query(default=24, ge=1, le=240),
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> list[HourlyMetric]:
    """Return hourly metrics for a campaign owned by the authenticated advertiser."""
    campaign = db.scalar(
        select(Campaign).where(
            Campaign.id == campaign_id,
            Campaign.advertiser_id == advertiser.id,
        )
    )
    if campaign is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found.",
        )

    metrics = list(
        db.scalars(
            select(HourlyMetric)
            .where(HourlyMetric.campaign_id == campaign.id)
            .order_by(desc(HourlyMetric.timestamp))
            .limit(limit)
        ).all()
    )
    return list(reversed(metrics))
