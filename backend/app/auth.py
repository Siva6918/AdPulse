"""API key authentication and strict per-advertiser tenant isolation."""

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Advertiser


def get_current_advertiser(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Advertiser:
    """Resolve and authenticate the current advertiser from the X-API-Key header."""
    if not x_api_key or not x_api_key.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header.",
        )

    stmt = select(Advertiser).where(Advertiser.api_key == x_api_key.strip())
    advertiser = db.scalar(stmt)
    if advertiser is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-API-Key.",
        )
    return advertiser
