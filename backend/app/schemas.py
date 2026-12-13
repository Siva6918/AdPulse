"""Pydantic v2 request and response schemas for AdPulse."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BudgetPacingCondition(BaseModel):
    """Trigger when cumulative_daily_spend / daily_budget > threshold."""

    threshold: float = Field(..., gt=0.0, le=5.0, description="Ratio of daily budget (e.g. 0.85)")
    before_hour_utc: int | None = Field(
        default=None, ge=0, le=23, description="Optional UTC hour cutoff (0-23)"
    )


class CpaMultiplierCondition(BaseModel):
    """Trigger when CPA > multiplier * campaign.target_cpa."""

    multiplier: float = Field(
        ..., gt=0.1, le=20.0, description="Multiplier on target_cpa (e.g. 1.3)"
    )


class CtrDropCondition(BaseModel):
    """Trigger when latest CTR drops > drop_pct % below rolling baseline CTR."""

    drop_pct: float = Field(..., gt=0.0, le=100.0, description="Percentage drop (e.g. 25.0)")
    lookback_hours: int = Field(default=6, ge=1, le=168, description="Rolling baseline window")


class RuleConditions(BaseModel):
    """Structured JSON rule conditions evaluated safely without eval."""

    logic: Literal["AND", "OR"] = "OR"
    budget_pacing_gt: BudgetPacingCondition | None = None
    cpa_gt_target_mult: CpaMultiplierCondition | None = None
    ctr_drop_pct: CtrDropCondition | None = None

    @model_validator(mode="after")
    def at_least_one_condition(self) -> "RuleConditions":
        if (
            self.budget_pacing_gt is None
            and self.cpa_gt_target_mult is None
            and self.ctr_drop_pct is None
        ):
            raise ValueError(
                "At least one condition (budget_pacing_gt, cpa_gt_target_mult, or ctr_drop_pct) "
                "must be provided."
            )
        return self


class AdvertiserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    webhook_url: str | None = None
    created_at: datetime


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    advertiser_id: int
    external_id: str
    name: str
    channel: str
    status: str
    daily_budget: float
    target_cpa: float
    baseline_ctr: float
    created_at: datetime


class CampaignWithLatestMetric(CampaignOut):
    latest_spend: float = 0.0
    latest_cumulative_spend: float = 0.0
    latest_ctr: float = 0.0
    latest_cpa: float = 0.0
    pacing_ratio: float = 0.0
    last_updated: datetime | None = None


class HourlyMetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    campaign_id: int
    timestamp: datetime
    impressions: int
    clicks: int
    conversions: int
    spend: float
    cumulative_daily_spend: float
    ctr: float
    cpa: float


class PacingPoint(BaseModel):
    hour_utc: int
    timestamp: datetime
    actual_cumulative_spend: float
    ideal_cumulative_spend: float
    daily_budget: float


class PacingOverviewOut(BaseModel):
    advertiser_id: int
    total_daily_budget: float
    total_actual_spend: float
    pacing_ratio: float
    points: list[PacingPoint]


class AlertRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    severity: Literal["info", "warning", "critical"] = "warning"
    is_active: bool = True
    conditions: RuleConditions
    recommended_action: str = Field(..., min_length=3, max_length=1000)


class AlertRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    severity: Literal["info", "warning", "critical"] | None = None
    is_active: bool | None = None
    conditions: RuleConditions | None = None
    recommended_action: str | None = Field(default=None, min_length=3, max_length=1000)


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    advertiser_id: int
    name: str
    description: str
    severity: str
    is_active: bool
    conditions: dict
    recommended_action: str
    created_at: datetime
    updated_at: datetime


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    advertiser_id: int
    campaign_id: int
    campaign_name: str | None = None
    rule_id: int
    rule_name: str | None = None
    severity: str
    status: str
    metric_snapshot: dict
    message: str
    recommended_action: str
    webhook_dispatched: bool
    triggered_at: datetime


class AlertStatusUpdate(BaseModel):
    status: Literal["open", "acknowledged", "resolved"]


class IngestionRunOut(BaseModel):
    ingested_records: int
    alerts_triggered: int
    timestamp: datetime
