"""Advertiser profile and demo switcher endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_advertiser
from app.database import get_db
from app.models import Advertiser
from app.schemas import AdvertiserOut

router = APIRouter(prefix="/api/advertisers", tags=["Advertisers"])


@router.get("/me", response_model=AdvertiserOut)
def get_my_advertiser(advertiser: Advertiser = Depends(get_current_advertiser)) -> Advertiser:
    """Return the authenticated advertiser profile."""
    return advertiser


@router.get("/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)) -> list[dict]:
    """List seeded demo accounts for the frontend advertiser switcher."""
    advertisers = list(db.scalars(select(Advertiser).order_by(Advertiser.id)).all())
    return [
        {
            "id": adv.id,
            "name": adv.name,
            "slug": adv.slug,
            "api_key": adv.api_key,
        }
        for adv in advertisers
    ]
