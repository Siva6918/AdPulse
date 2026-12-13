# AdPulse — Multi-Client Campaign Pacing & Alerting Platform

AdPulse is a configurable multi-client ad monitoring platform that tracks hourly campaign performance, detects early daily budget burn, CPA spikes, and CTR drops, and dispatches actionable alerts with strict per-advertiser data isolation.

> **Simulation Notice:** The `/mock-ads` endpoints and ingestion feed in this project are a **local simulation** (`app/mock_ads.py`) of an external ad platform (impressions, clicks, conversions, spend, and budget cap). AdPulse is **not** connected to the real Google Ads API.

## Architecture

```mermaid
flowchart LR
    MockAds["Mock Ads API (/mock-ads)\nSimulated Campaigns & Hourly Metrics"] -->|"APScheduler (300s)"| Ingest["Idempotent Ingestion Job"]
    Ingest -->|"Upsert (campaign_id, timestamp)"| DB[(PostgreSQL / SQLite)]
    Ingest -->|"Evaluate JSON Rules"| Engine["Typed Rule Engine (no eval)"]
    Engine -->|"Emit Alert + Action"| DB
    Engine -->|"Webhook POST"| Webhook["Webhook Receiver"]
    UI["Angular 19 Dashboard\n(RxJS 15s Polling + SVG Pacing Chart)"] -->|"X-API-Key"| API["FastAPI REST API"]
    API -->|"Advertiser-Scoped Queries"| DB
```

## Key Features

- **Multi-Tenant Isolation (`X-API-Key`)**: Every `/api/*` endpoint authenticates the advertiser via `X-API-Key` and scopes all campaigns, metrics, rules, and alerts to that advertiser.
- **Mock Ads API (`/mock-ads`)**: Simulates `/mock-ads/campaigns`, `/mock-ads/metrics/hourly`, and `/mock-ads/alerts/webhook` with realistic diurnal traffic and anomaly profiles (`budget_burn`, `ctr_drop`, `cpa_spike`).
- **Idempotent Ingestion (APScheduler)**: Runs every `INGEST_INTERVAL_SECONDS` (default `300`s) using dialect-native `ON CONFLICT DO UPDATE` on `(campaign_id, timestamp)`.
- **Safe JSON Rule Engine (No `eval`)**: Evaluates structured Pydantic-validated JSON conditions:
  - `budget_pacing_gt` (e.g. `cumulative_daily_spend / daily_budget > 0.85` before a UTC hour)
  - `cpa_gt_target_mult` (e.g. `cpa > 1.3 * target_cpa`)
  - `ctr_drop_pct` (e.g. CTR dropped `> X%` vs rolling `lookback_hours` baseline)
- **Angular 19 + RxJS Dashboard**:
  - Advertiser context switcher
  - Reactive forms to create, edit, and toggle JSON alert rules with live JSON preview
  - Live updates via RxJS `interval` + `switchMap` + `shareReplay`
  - SVG Actual vs Ideal Spend Pacing chart
  - Alert feed with severity, metric snapshot, recommended action, and Acknowledge/Resolve controls

## Quick Start

### Option 1: Docker Compose (PostgreSQL + FastAPI + Angular)
```bash
docker compose up --build
```
- Frontend: `http://localhost:4200`
- Backend API & Swagger: `http://localhost:8000/docs`

### Option 2: Local Development (SQLite + Python + Angular)

**Backend:**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm start
```

### Demo Advertiser API Keys
- **Acme Retail** (`acme-retail`): `adpulse_acme_demo_key_2026`
- **Nova SaaS** (`nova-saas`): `adpulse_nova_demo_key_2026`

## 100,000-Row Index Benchmark

Measured using `python backend/scripts/seed_and_benchmark.py` (100,000 `hourly_metrics` rows across 50 campaigns on SQLite):

| Configuration | Dashboard Query (50 campaigns) | Rule Evaluation (50 campaigns) | Total Median | Speedup |
| :--- | :---: | :---: | :---: | :---: |
| **WITHOUT** composite index | 2,369.26 ms | 2,178.18 ms | 4,547.44 ms | 1.00x |
| **WITH** `(campaign_id, timestamp DESC)` | 247.63 ms | 169.18 ms | 416.81 ms | **10.91x** |

## Documentation

- [Architecture & API Integration Guide](docs/ARCHITECTURE.md)
- [Design Decisions & Trade-offs](docs/INTERVIEW.md)
- [Manual Deployment Steps (Railway + Vercel)](MANUAL_STEPS.md)

## Limitations

- Uses a simulated Mock Ads feed (`/mock-ads`) rather than live Google Ads / Meta Ads OAuth integrations.
- Local benchmark ran on SQLite because Docker daemon was not running in the local environment; PostgreSQL 16 is configured in `docker-compose.yml` and Alembic migrations.
