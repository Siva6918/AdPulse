"""Initial AdPulse schema with composite index on hourly_metrics (campaign_id, timestamp DESC).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-13 00:00:00
"""

from collections.abc import Sequence
from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "advertisers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("api_key", sa.String(length=128), nullable=False),
        sa.Column("webhook_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_advertisers_slug", "advertisers", ["slug"], unique=True)
    op.create_index("ix_advertisers_api_key", "advertisers", ["api_key"], unique=True)

    op.create_table(
        "campaigns",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("advertiser_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("daily_budget", sa.Float(), nullable=False),
        sa.Column("target_cpa", sa.Float(), nullable=False),
        sa.Column("baseline_ctr", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["advertiser_id"], ["advertisers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_campaigns_advertiser_id", "campaigns", ["advertiser_id"], unique=False)
    op.create_index("ix_campaigns_external_id", "campaigns", ["external_id"], unique=True)

    op.create_table(
        "hourly_metrics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("conversions", sa.Integer(), nullable=False),
        sa.Column("spend", sa.Float(), nullable=False),
        sa.Column("cumulative_daily_spend", sa.Float(), nullable=False),
        sa.Column("ctr", sa.Float(), nullable=False),
        sa.Column("cpa", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "timestamp", name="uq_hourly_metrics_campaign_ts"),
    )
    op.create_index(
        "ix_hourly_metrics_campaign_ts_desc",
        "hourly_metrics",
        ["campaign_id", sa.text("timestamp DESC")],
        unique=False,
    )

    op.create_table(
        "alert_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("advertiser_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["advertiser_id"], ["advertisers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alert_rules_advertiser_id", "alert_rules", ["advertiser_id"], unique=False)

    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("advertiser_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("metric_snapshot", sa.JSON(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("webhook_dispatched", sa.Boolean(), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["advertiser_id"], ["advertisers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["alert_rules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alerts_campaign_id", "alerts", ["campaign_id"], unique=False)
    op.create_index("ix_alerts_rule_id", "alerts", ["rule_id"], unique=False)
    op.create_index(
        "ix_alerts_advertiser_triggered_desc",
        "alerts",
        ["advertiser_id", sa.text("triggered_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_alerts_advertiser_triggered_desc", table_name="alerts")
    op.drop_index("ix_alerts_rule_id", table_name="alerts")
    op.drop_index("ix_alerts_campaign_id", table_name="alerts")
    op.drop_table("alerts")
    op.drop_index("ix_alert_rules_advertiser_id", table_name="alert_rules")
    op.drop_table("alert_rules")
    op.drop_index("ix_hourly_metrics_campaign_ts_desc", table_name="hourly_metrics")
    op.drop_table("hourly_metrics")
    op.drop_index("ix_campaigns_external_id", table_name="campaigns")
    op.drop_index("ix_campaigns_advertiser_id", table_name="campaigns")
    op.drop_table("campaigns")
    op.drop_index("ix_advertisers_api_key", table_name="advertisers")
    op.drop_index("ix_advertisers_slug", table_name="advertisers")
    op.drop_table("advertisers")
