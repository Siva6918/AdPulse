"""Alerts listing and status management endpoints scoped to the authenticated advertiser."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_advertiser
from app.database import get_db
from app.models import Advertiser, Alert, AlertRule, Campaign
from app.schemas import AlertOut, AlertStatusUpdate

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertOut])
def list_alerts(
    alert_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> list[AlertOut]:
    """List alerts for the authenticated advertiser."""
    stmt = select(Alert).where(Alert.advertiser_id == advertiser.id)
    if alert_status:
        stmt = stmt.where(Alert.status == alert_status)
    stmt = stmt.order_by(desc(Alert.triggered_at)).limit(limit)
    alerts = list(db.scalars(stmt).all())

    camp_names = {
        c.id: c.name
        for c in db.scalars(select(Campaign).where(Campaign.advertiser_id == advertiser.id)).all()
    }
    rule_names = {
        r.id: r.name
        for r in db.scalars(select(AlertRule).where(AlertRule.advertiser_id == advertiser.id)).all()
    }

    return [
        AlertOut(
            id=a.id,
            advertiser_id=a.advertiser_id,
            campaign_id=a.campaign_id,
            campaign_name=camp_names.get(a.campaign_id),
            rule_id=a.rule_id,
            rule_name=rule_names.get(a.rule_id),
            severity=a.severity,
            status=a.status,
            metric_snapshot=a.metric_snapshot,
            message=a.message,
            recommended_action=a.recommended_action,
            webhook_dispatched=a.webhook_dispatched,
            triggered_at=a.triggered_at,
        )
        for a in alerts
    ]


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert_status(
    alert_id: int,
    payload: AlertStatusUpdate,
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> AlertOut:
    """Update alert status (open, acknowledged, resolved) for the authenticated advertiser."""
    alert = db.scalar(
        select(Alert).where(
            Alert.id == alert_id,
            Alert.advertiser_id == advertiser.id,
        )
    )
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")

    alert.status = payload.status
    db.commit()
    db.refresh(alert)

    campaign = db.scalar(select(Campaign).where(Campaign.id == alert.campaign_id))
    rule = db.scalar(select(AlertRule).where(AlertRule.id == alert.rule_id))

    return AlertOut(
        id=alert.id,
        advertiser_id=alert.advertiser_id,
        campaign_id=alert.campaign_id,
        campaign_name=campaign.name if campaign else None,
        rule_id=alert.rule_id,
        rule_name=rule.name if rule else None,
        severity=alert.severity,
        status=alert.status,
        metric_snapshot=alert.metric_snapshot,
        message=alert.message,
        recommended_action=alert.recommended_action,
        webhook_dispatched=alert.webhook_dispatched,
        triggered_at=alert.triggered_at,
    )
