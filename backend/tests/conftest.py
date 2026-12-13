"""Pytest fixtures for AdPulse backend tests."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app
from app.models import Advertiser, AlertRule, Campaign


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def seeded_tenants(db_session: Session) -> dict[str, Advertiser]:
    acme = Advertiser(name="Acme Test", slug="acme-test", api_key="key-acme-123")
    nova = Advertiser(name="Nova Test", slug="nova-test", api_key="key-nova-456")
    db_session.add_all([acme, nova])
    db_session.flush()

    db_session.add_all(
        [
            Campaign(
                advertiser_id=acme.id,
                external_id="ext-acme-1",
                name="Acme Campaign 1",
                channel="search",
                status="active",
                daily_budget=1000.0,
                target_cpa=20.0,
                baseline_ctr=0.05,
            ),
            Campaign(
                advertiser_id=nova.id,
                external_id="ext-nova-1",
                name="Nova Campaign 1",
                channel="display",
                status="active",
                daily_budget=2000.0,
                target_cpa=50.0,
                baseline_ctr=0.03,
            ),
        ]
    )
    db_session.add(
        AlertRule(
            advertiser_id=acme.id,
            name="Acme Budget Rule",
            description="Test rule",
            severity="critical",
            is_active=True,
            conditions={"logic": "OR", "budget_pacing_gt": {"threshold": 0.8}},
            recommended_action="Lower bids",
        )
    )
    db_session.commit()
    return {"acme": acme, "nova": nova}


@pytest.fixture()
def client(db_session: Session, seeded_tenants: dict[str, Advertiser]) -> TestClient:
    app = create_app()
    # Override lifespan DB dependency
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)
