"""Seed 100,000+ hourly_metrics rows and benchmark queries WITH vs WITHOUT composite index."""

import os
import statistics
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, desc, func, select, text
from sqlalchemy.orm import Session

# Allow running from repo root or backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base  # noqa: E402
from app.models import Advertiser, AlertRule, Campaign, HourlyMetric  # noqa: E402
from app.rule_engine import evaluate_rule_for_campaign  # noqa: E402


def seed_bulk_metrics(
    db: Session, num_campaigns: int = 50, hours_per_campaign: int = 2000
) -> list[int]:
    """Seed 100,000+ hourly_metrics rows using bulk insert."""
    adv = Advertiser(
        name="Benchmark Advertiser",
        slug="benchmark-adv",
        api_key="benchmark-api-key",
    )
    db.add(adv)
    db.flush()

    campaigns = []
    for i in range(num_campaigns):
        campaigns.append(
            Campaign(
                advertiser_id=adv.id,
                external_id=f"bench-camp-{i:03d}",
                name=f"Benchmark Campaign {i:03d}",
                channel="search",
                status="active",
                daily_budget=1500.0,
                target_cpa=30.0,
                baseline_ctr=0.04,
            )
        )
    db.add_all(campaigns)
    db.flush()

    rule = AlertRule(
        advertiser_id=adv.id,
        name="Benchmark CTR + Pacing Rule",
        description="Composite benchmark rule",
        severity="warning",
        is_active=True,
        conditions={
            "logic": "OR",
            "budget_pacing_gt": {"threshold": 0.85, "before_hour_utc": 18},
            "ctr_drop_pct": {"drop_pct": 25.0, "lookback_hours": 6},
        },
        recommended_action="Adjust bids",
    )
    db.add(rule)
    db.commit()

    start_ts = datetime(2026, 9, 1, 0, 0, tzinfo=UTC)
    batch: list[dict] = []
    batch_size = 5000

    for camp in campaigns:
        for h in range(hours_per_campaign):
            ts = start_ts + timedelta(hours=h)
            batch.append(
                {
                    "campaign_id": camp.id,
                    "timestamp": ts,
                    "impressions": 4000 + (h % 500),
                    "clicks": 160 + (h % 20),
                    "conversions": 8,
                    "spend": 60.0,
                    "cumulative_daily_spend": 60.0 * ((h % 24) + 1),
                    "ctr": 0.04,
                    "cpa": 7.5,
                }
            )
            if len(batch) >= batch_size:
                db.execute(HourlyMetric.__table__.insert(), batch)
                db.commit()
                batch.clear()

    if batch:
        db.execute(HourlyMetric.__table__.insert(), batch)
        db.commit()

    return [c.id for c in campaigns]


def benchmark_queries(db: Session, campaign_ids: list[int], runs: int = 3) -> dict[str, float]:
    """Measure dashboard latest-metric lookup + rule evaluation latency."""
    rule = db.scalar(select(AlertRule).limit(1))
    assert rule is not None

    dashboard_times_ms: list[float] = []
    rule_eval_times_ms: list[float] = []

    for _ in range(runs):
        t0 = time.perf_counter()
        latest_rows: list[tuple[Campaign, HourlyMetric]] = []
        for cid in campaign_ids:
            camp = db.scalar(select(Campaign).where(Campaign.id == cid))
            latest = db.scalar(
                select(HourlyMetric)
                .where(HourlyMetric.campaign_id == cid)
                .order_by(desc(HourlyMetric.timestamp))
                .limit(1)
            )
            if camp is not None and latest is not None:
                latest_rows.append((camp, latest))
        t1 = time.perf_counter()
        dashboard_times_ms.append((t1 - t0) * 1000.0)

        t2 = time.perf_counter()
        for camp, latest in latest_rows:
            evaluate_rule_for_campaign(db, rule, camp, latest)
        t3 = time.perf_counter()
        rule_eval_times_ms.append((t3 - t2) * 1000.0)

    return {
        "dashboard_median_ms": round(statistics.median(dashboard_times_ms), 2),
        "rule_eval_median_ms": round(statistics.median(rule_eval_times_ms), 2),
        "total_median_ms": round(
            statistics.median(dashboard_times_ms) + statistics.median(rule_eval_times_ms), 2
        ),
    }


def main() -> None:
    db_url = os.environ.get("BENCHMARK_DATABASE_URL", "sqlite:///./benchmark_adpulse.db")
    if db_url.startswith("sqlite:///./"):
        db_file = BACKEND_DIR / db_url.replace("sqlite:///./", "")
        if db_file.exists():
            db_file.unlink()
        db_url = f"sqlite:///{db_file.as_posix()}"

    engine = create_engine(db_url)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        campaign_ids = seed_bulk_metrics(db, num_campaigns=50, hours_per_campaign=2000)
        total_rows = db.scalar(select(func.count()).select_from(HourlyMetric))
        print(f"Database dialect: {engine.dialect.name}")
        print(f"Seeded hourly_metrics rows: {total_rows:,}")

        # 1. Benchmark WITH composite index
        if engine.dialect.name in ("sqlite", "postgresql"):
            db.execute(text("ANALYZE"))
            db.commit()
        with_idx = benchmark_queries(db, campaign_ids)
        print(f"WITH composite index (campaign_id, timestamp DESC): {with_idx}")

        # 2. Drop composite index and benchmark WITHOUT it
        # Note: SQLite also uses the UNIQUE constraint's autoindex on (campaign_id, timestamp)
        # unless we benchmark a non-indexed scan or drop the unique constraint; we drop both
        # ix_hourly_metrics_campaign_ts_desc and uq_hourly_metrics_campaign_ts for an accurate
        # unindexed baseline, then restore them.
        if engine.dialect.name == "sqlite":
            db.execute(text("DROP INDEX IF EXISTS ix_hourly_metrics_campaign_ts_desc"))
            # Recreate table without unique index to measure true unindexed scan
            db.execute(text("ALTER TABLE hourly_metrics RENAME TO hourly_metrics_old"))
            db.execute(
                text(
                    """
                    CREATE TABLE hourly_metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        campaign_id INTEGER NOT NULL,
                        timestamp DATETIME NOT NULL,
                        impressions INTEGER NOT NULL,
                        clicks INTEGER NOT NULL,
                        conversions INTEGER NOT NULL,
                        spend FLOAT NOT NULL,
                        cumulative_daily_spend FLOAT NOT NULL,
                        ctr FLOAT NOT NULL,
                        cpa FLOAT NOT NULL
                    )
                    """
                )
            )
            db.execute(text("INSERT INTO hourly_metrics SELECT * FROM hourly_metrics_old"))
            db.execute(text("DROP TABLE hourly_metrics_old"))
            db.execute(text("ANALYZE"))
            db.commit()
        else:
            db.execute(text("DROP INDEX IF EXISTS ix_hourly_metrics_campaign_ts_desc"))
            db.execute(
                text(
                    "ALTER TABLE hourly_metrics "
                    "DROP CONSTRAINT IF EXISTS uq_hourly_metrics_campaign_ts"
                )
            )
            db.execute(text("ANALYZE"))
            db.commit()

        without_idx = benchmark_queries(db, campaign_ids)
        print(f"WITHOUT composite index: {without_idx}")

        # 3. Restore composite index
        db.execute(
            text(
                "CREATE INDEX ix_hourly_metrics_campaign_ts_desc "
                "ON hourly_metrics (campaign_id, timestamp DESC)"
            )
        )
        db.commit()

        speedup = round(without_idx["total_median_ms"] / max(with_idx["total_median_ms"], 0.01), 2)
        print(f"Speedup with composite index: {speedup}x")

    engine.dispose()
    if db_url.startswith("sqlite:///"):
        path = Path(db_url.replace("sqlite:///", ""))
        if path.exists():
            path.unlink()


if __name__ == "__main__":
    main()
