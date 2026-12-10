"""
KisanAI - phone and PIN sign-in helpers

A PIN has only 10,000 values, so the hash alone does not protect it.
The real protection is the lockout in the login route.
"""

import hashlib
import hmac
import secrets
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.models import Farmer, FarmerSession

_ITERATIONS = 200_000
bearer = HTTPBearer(auto_error=False)


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, _ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def check_pin(pin: str, stored: Optional[str]) -> bool:
    if not stored or "$" not in stored:
        return False
    salt_hex, digest_hex = stored.split("$", 1)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), _ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: AsyncSession, farmer: Farmer) -> str:
    """Store a new session for the farmer and return the token for the browser."""
    token = secrets.token_urlsafe(32)
    db.add(FarmerSession(farmer_id=farmer.id, token_hash=hash_token(token)))
    return token


async def optional_farmer(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> Optional[Farmer]:
    """The signed-in farmer, or None when there is no valid token."""
    if not creds:
        return None
    query = (
        select(Farmer)
        .join(FarmerSession, FarmerSession.farmer_id == Farmer.id)
        .where(FarmerSession.token_hash == hash_token(creds.credentials))
    )
    return (await db.execute(query)).scalar_one_or_none()


async def current_farmer(farmer: Optional[Farmer] = Depends(optional_farmer)) -> Farmer:
    if farmer is None:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return farmer
