"""Alert rules CRUD endpoints scoped to the authenticated advertiser."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_advertiser
from app.database import get_db
from app.models import Advertiser, AlertRule
from app.schemas import AlertRuleCreate, AlertRuleOut, AlertRuleUpdate

router = APIRouter(prefix="/api/rules", tags=["Alert Rules"])


@router.get("", response_model=list[AlertRuleOut])
def list_rules(
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> list[AlertRule]:
    """List all alert rules belonging to the authenticated advertiser."""
    return list(
        db.scalars(
            select(AlertRule)
            .where(AlertRule.advertiser_id == advertiser.id)
            .order_by(AlertRule.id.desc())
        ).all()
    )


@router.post("", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: AlertRuleCreate,
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> AlertRule:
    """Create a new structured JSON alert rule for the authenticated advertiser."""
    rule = AlertRule(
        advertiser_id=advertiser.id,
        name=payload.name,
        description=payload.description,
        severity=payload.severity,
        is_active=payload.is_active,
        conditions=payload.conditions.model_dump(exclude_none=True),
        recommended_action=payload.recommended_action,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/{rule_id}", response_model=AlertRuleOut)
def update_rule(
    rule_id: int,
    payload: AlertRuleUpdate,
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> AlertRule:
    """Update or toggle an existing alert rule owned by the authenticated advertiser."""
    rule = db.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id,
            AlertRule.advertiser_id == advertiser.id,
        )
    )
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found.")

    if payload.name is not None:
        rule.name = payload.name
    if payload.description is not None:
        rule.description = payload.description
    if payload.severity is not None:
        rule.severity = payload.severity
    if payload.is_active is not None:
        rule.is_active = payload.is_active
    if payload.conditions is not None:
        rule.conditions = payload.conditions.model_dump(exclude_none=True)
    if payload.recommended_action is not None:
        rule.recommended_action = payload.recommended_action

    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: int,
    advertiser: Advertiser = Depends(get_current_advertiser),
    db: Session = Depends(get_db),
) -> None:
    """Delete an alert rule owned by the authenticated advertiser."""
    rule = db.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id,
            AlertRule.advertiser_id == advertiser.id,
        )
    )
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found.")

    db.delete(rule)
    db.commit()
