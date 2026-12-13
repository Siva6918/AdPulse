"""End-to-end API tests for rules CRUD, pacing, alerts, and mock-ads."""

from fastapi.testclient import TestClient


def test_health_and_mock_ads(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    mock_campaigns = client.get("/mock-ads/campaigns")
    assert mock_campaigns.status_code == 200
    assert len(mock_campaigns.json()["campaigns"]) >= 4

    mock_metrics = client.get("/mock-ads/metrics/hourly")
    assert mock_metrics.status_code == 200
    assert len(mock_metrics.json()["metrics"]) >= 4


def test_rule_crud_and_validation(client: TestClient) -> None:
    headers = {"X-API-Key": "key-acme-123"}

    # Reject empty conditions
    bad_resp = client.post(
        "/api/rules",
        headers=headers,
        json={
            "name": "Invalid Rule",
            "severity": "warning",
            "conditions": {"logic": "OR"},
            "recommended_action": "None",
        },
    )
    assert bad_resp.status_code == 422

    # Create valid rule
    create_resp = client.post(
        "/api/rules",
        headers=headers,
        json={
            "name": "CTR Drop > 25%",
            "description": "Watch CTR",
            "severity": "warning",
            "is_active": True,
            "conditions": {
                "logic": "OR",
                "ctr_drop_pct": {"drop_pct": 25.0, "lookback_hours": 6},
            },
            "recommended_action": "Refresh creative",
        },
    )
    assert create_resp.status_code == 201
    rule_id = create_resp.json()["id"]

    # Toggle inactive
    patch_resp = client.patch(
        f"/api/rules/{rule_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_active"] is False

    # Trigger ingestion and check pacing
    ingest_resp = client.post("/api/ingest/run", headers=headers)
    assert ingest_resp.status_code == 200
    assert ingest_resp.json()["ingested_records"] == 2

    pacing_resp = client.get("/api/metrics/pacing", headers=headers)
    assert pacing_resp.status_code == 200
    assert pacing_resp.json()["total_daily_budget"] == 1000.0
