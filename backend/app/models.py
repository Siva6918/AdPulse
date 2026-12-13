"""SQLAlchemy ORM models for AdPulse."""

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Advertiser(Base):
    """Multi-tenant advertiser account with API key authentication."""

    __tablename__ = "advertisers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    api_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    webhook_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    campaigns: Mapped[list["Campaign"]] = relationship(
        back_populates="advertiser", cascade="all, delete-orphan"
    )
    alert_rules: Mapped[list["AlertRule"]] = relationship(
        back_populates="advertiser", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="advertiser", cascade="all, delete-orphan"
    )


class Campaign(Base):
    """Advertising campaign owned by an advertiser."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertiser_id: Mapped[int] = mapped_column(
        ForeignKey("advertisers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False, default="search")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    daily_budget: Mapped[float] = mapped_column(Float, nullable=False)
    target_cpa: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    baseline_ctr: Mapped[float] = mapped_column(Float, nullable=False, default=0.035)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    advertiser: Mapped["Advertiser"] = relationship(back_populates="campaigns")
    hourly_metrics: Mapped[list["HourlyMetric"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class HourlyMetric(Base):
    """Hourly performance snapshot for a campaign, idempotent on (campaign_id, timestamp)."""

    __tablename__ = "hourly_metrics"
    __table_args__ = (
        UniqueConstraint("campaign_id", "timestamp", name="uq_hourly_metrics_campaign_ts"),
        Index("ix_hourly_metrics_campaign_ts_desc", "campaign_id", desc("timestamp")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    spend: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cumulative_daily_spend: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ctr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cpa: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    campaign: Mapped["Campaign"] = relationship(back_populates="hourly_metrics")


class AlertRule(Base):
    """Configurable JSON monitoring rule scoped to an advertiser."""

    __tablename__ = "alert_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertiser_id: Mapped[int] = mapped_column(
        ForeignKey("advertisers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="warning")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    conditions: Mapped[dict] = mapped_column(JSON, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    advertiser: Mapped["Advertiser"] = relationship(back_populates="alert_rules")
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan"
    )


class Alert(Base):
    """Triggered alert emitted by the rule engine for a specific campaign and rule."""

    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_advertiser_triggered_desc", "advertiser_id", desc("triggered_at")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertiser_id: Mapped[int] = mapped_column(
        ForeignKey("advertisers.id", ondelete="CASCADE"), nullable=False
    )
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("alert_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="warning")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    metric_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    webhook_dispatched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    advertiser: Mapped["Advertiser"] = relationship(back_populates="alerts")
    campaign: Mapped["Campaign"] = relationship(back_populates="alerts")
    rule: Mapped["AlertRule"] = relationship(back_populates="alerts")
