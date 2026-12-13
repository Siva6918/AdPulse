# AdPulse Architecture & API Integration Guide

## System Architecture

```mermaid
flowchart LR
    MockAds["Mock Ads API (/mock-ads)\nSimulated Campaigns & Hourly Metrics"] -->|"Every INGEST_INTERVAL_SECONDS (300s)"| Scheduler["APScheduler Ingestion Job"]
    Scheduler -->|"Idempotent Upsert (campaign_id, timestamp)"| DB[(PostgreSQL / SQLite)]
    Scheduler -->|"Evaluate Active Rules"| RuleEngine["Typed JSON Rule Engine (no eval)"]
    RuleEngine -->|"Insert Alert"| DB
    RuleEngine -->|"Optional Webhook POST"| Webhook["Advertiser Webhook / Mock Receiver"]
    Angular["Angular 19 Dashboard\n(RxJS 15s Polling + SVG Pacing Chart)"] -->|"X-API-Key Header"| FastAPI["FastAPI REST API"]
    FastAPI -->|"Tenant-Isolated Queries"| DB
```

## Database Schema & Indexing

- **`advertisers`**: Multi-tenant accounts with unique `slug` and `api_key`.
- **`campaigns`**: Owned by `advertiser_id`, with `daily_budget`, `target_cpa`, and `baseline_ctr`.
- **`hourly_metrics`**:
  - `UNIQUE (campaign_id, timestamp)` enforces idempotent upserts when ingestion retries or re-runs.
  - Composite index `ix_hourly_metrics_campaign_ts_desc (campaign_id, timestamp DESC)` accelerates both dashboard latest-metric lookups and rolling CTR lookback queries.
- **`alert_rules`**: Stores structured JSON `conditions` (`budget_pacing_gt`, `cpa_gt_target_mult`, `ctr_drop_pct`, `logic`), `severity`, `is_active`, and `recommended_action`.
- **`alerts`**: Records triggered alerts, metric snapshot at trigger time, status (`open`, `acknowledged`, `resolved`), and `webhook_dispatched`.

## API Integration Guide

All `/api/*` endpoints (except `/api/advertisers/demo-accounts` and `/health`) require the `X-API-Key` header:

```bash
curl -H "X-API-Key: adpulse_acme_demo_key_2026" http://localhost:8000/api/campaigns
```

### Key Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check |
| `GET` | `/api/advertisers/me` | Authenticated advertiser profile |
| `GET` | `/api/campaigns` | Campaigns with latest spend, pacing, CTR, CPA |
| `GET` | `/api/campaigns/{id}/metrics` | Hourly metrics for a campaign |
| `GET` | `/api/metrics/pacing` | Actual vs ideal cumulative spend pacing series |
| `GET` | `/api/rules` | List advertiser's alert rules |
| `POST` | `/api/rules` | Create structured JSON alert rule |
| `PATCH` | `/api/rules/{id}` | Update or toggle rule |
| `DELETE` | `/api/rules/{id}` | Delete rule |
| `GET` | `/api/alerts` | List triggered alerts |
| `PATCH` | `/api/alerts/{id}` | Acknowledge or resolve alert |
| `POST` | `/api/ingest/run` | Trigger immediate ingestion + rule evaluation |
| `GET` | `/mock-ads/campaigns` | Simulated external campaigns (Mock Ads API) |
| `GET` | `/mock-ads/metrics/hourly` | Simulated hourly metrics stream |
| `POST` | `/mock-ads/alerts/webhook` | Mock webhook receiver |
