# AdPulse Design Decisions & Trade-offs

## 1. Why a Structured JSON Rule Engine Instead of `eval()`?
- **Decision**: Rules are validated via Pydantic (`RuleConditions`) and evaluated by typed Python functions (`budget_pacing_gt`, `cpa_gt_target_mult`, `ctr_drop_pct`).
- **Trade-off**: Less arbitrary expression flexibility than raw Python/JS strings, but eliminates code-injection vulnerabilities, guarantees schema validation at write time (HTTP 422 on invalid rules), and makes rule conditions easy to render and edit in Angular reactive forms.

## 2. Why Idempotent Upserts on `(campaign_id, timestamp)`?
- **Decision**: `hourly_metrics` has a unique constraint on `(campaign_id, timestamp)` and uses dialect-native `ON CONFLICT DO UPDATE` (`postgresql` / `sqlite`).
- **Trade-off**: Slightly more complex SQL than plain `INSERT`, but guarantees that scheduler retries, overlapping runs, or manual `/api/ingest/run` triggers never double-count impressions or spend.

## 3. Why a Composite Index on `(campaign_id, timestamp DESC)`?
- **Decision**: Both the dashboard (`LIMIT 1` latest metric per campaign) and the rule engine (rolling `lookback_hours` CTR baseline) query by `campaign_id` ordered by `timestamp DESC`.
- **Trade-off**: Minimal extra write overhead during hourly ingestion in exchange for avoiding full table scans as `hourly_metrics` grows past 100k+ rows.

## 4. Why `X-API-Key` Header Isolation Instead of Full OAuth2?
- **Decision**: Every `/api/*` request resolves `Advertiser` from `X-API-Key` and filters all queries by `advertiser_id`.
- **Trade-off**: Simpler than JWT/OAuth2 flows for a monitoring platform and directly supports programmatic API clients and instant tenant switching in the demo UI.

## 5. Why RxJS Polling (`interval` + `switchMap` + `shareReplay`) Instead of WebSockets?
- **Decision**: Metrics arrive on a 5-minute ingestion cadence, so 15-second RxJS polling with `switchMap` (cancelling stale in-flight requests) and `shareReplay(1)` (deduplicating subscriptions) is simpler, stateless behind load balancers/Vercel, and resilient to transient disconnects.
