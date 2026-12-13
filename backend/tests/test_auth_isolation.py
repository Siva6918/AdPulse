"""Tests for X-API-Key authentication and strict per-advertiser data isolation."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AlertRule, Campaign


def test_missing_api_key_returns_401(client: TestClient) -> None:
    resp = client.get("/api/campaigns")
    assert resp.status_code == 401
    assert "Missing X-API-Key" in resp.json()["detail"]


def test_invalid_api_key_returns_401(client: TestClient) -> None:
    resp = client.get("/api/campaigns", headers={"X-API-Key": "wrong-key"})
    assert resp.status_code == 401
    assert "Invalid X-API-Key" in resp.json()["detail"]


def test_advertiser_campaign_isolation(client: TestClient, db_session: Session) -> None:
    acme_resp = client.get("/api/campaigns", headers={"X-API-Key": "key-acme-123"})
    assert acme_resp.status_code == 200
    acme_campaigns = acme_resp.json()
    assert len(acme_campaigns) == 1
    assert acme_campaigns[0]["external_id"] == "ext-acme-1"

    nova_camp = db_session.scalar(select(Campaign).where(Campaign.external_id == "ext-nova-1"))
    assert nova_camp is not None

    # Acme cannot read Nova's campaign metrics
    forbidden = client.get(
        f"/api/campaigns/{nova_camp.id}/metrics",
        headers={"X-API-Key": "key-acme-123"},
    )
    assert forbidden.status_code == 404


def test_advertiser_rule_isolation(client: TestClient, db_session: Session) -> None:
    acme_rule = db_session.scalar(select(AlertRule).where(AlertRule.name == "Acme Budget Rule"))
    assert acme_rule is not None

    # Nova sees 0 rules
    nova_rules = client.get("/api/rules", headers={"X-API-Key": "key-nova-456"})
    assert nova_rules.status_code == 200
    assert nova_rules.json() == []

    # Nova cannot toggle or delete Acme's rule
    patch_resp = client.patch(
        f"/api/rules/{acme_rule.id}",
        headers={"X-API-Key": "key-nova-456"},
        json={"is_active": False},
    )
    assert patch_resp.status_code == 404

    del_resp = client.delete(
        f"/api/rules/{acme_rule.id}",
        headers={"X-API-Key": "key-nova-456"},
    )
    assert del_resp.status_code == 404
