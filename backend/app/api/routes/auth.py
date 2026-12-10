"""
KisanAI - farmer accounts

POST /auth/register   name, phone, 4-digit PIN and profile; returns a token
POST /auth/login      phone and PIN; returns a token
POST /auth/logout     ends this browser's session
GET  /me              profile
PUT  /me              change profile
GET  /me/summary      number of checks and how they were answered
"""

import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.models import CropVariety, Diagnosis, District, Farmer, FarmerSession, Feedback, Submission, utcnow
from app.schemas.schemas import (
    AuthResponse, CheckSummary, FarmerProfile, LoginRequest, ProfileFields, RegisterRequest,
)
from app.services.auth import bearer, check_pin, current_farmer, hash_pin, hash_token, start_session

router = APIRouter()

MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15


async def _check_profile_ids(db: AsyncSession, fields: ProfileFields):
    if fields.district_id is not None and not await db.get(District, fields.district_id):
        raise HTTPException(status_code=400, detail="Unknown district.")
    if fields.crop_variety_id is not None and not await db.get(CropVariety, fields.crop_variety_id):
        raise HTTPException(status_code=400, detail="Unknown crop.")


async def _profile(db: AsyncSession, farmer: Farmer) -> FarmerProfile:
    district = await db.get(District, farmer.district_id) if farmer.district_id else None
    crop = await db.get(CropVariety, farmer.crop_variety_id) if farmer.crop_variety_id else None
    return FarmerProfile(
        id=farmer.id,
        phone=farmer.phone,
        name=farmer.name or "",
        village=farmer.village,
        district_id=farmer.district_id,
        crop_variety_id=farmer.crop_variety_id,
        district_name=district.name if district else None,
        crop_name=crop.name if crop else None,
        created_at=farmer.created_at,
    )


@router.post("/auth/register", response_model=AuthResponse)
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    await _check_profile_ids(db, request)
    exists = await db.execute(select(Farmer.id).where(Farmer.phone == request.phone))
    if exists.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="This phone number already has an account. Sign in instead.")

    farmer = Farmer(
        phone=request.phone,
        name=request.name.strip(),
        village=(request.village or "").strip() or None,
        district_id=request.district_id,
        crop_variety_id=request.crop_variety_id,
        pin_hash=hash_pin(request.pin),
    )
    db.add(farmer)
    await db.flush()
    token = start_session(db, farmer)
    await db.commit()
    return AuthResponse(token=token, farmer=await _profile(db, farmer))


@router.post("/auth/login", response_model=AuthResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    farmer = (await db.execute(select(Farmer).where(Farmer.phone == request.phone))).scalar_one_or_none()
    wrong = HTTPException(status_code=401, detail="Phone number or PIN is wrong.")
    if farmer is None or farmer.pin_hash is None:
        raise wrong

    # Count the attempt in one UPDATE before checking the PIN, so requests sent at the
    # same moment cannot all read the old count and get more than MAX_FAILED_LOGINS tries.
    now = utcnow()
    tries = func.coalesce(Farmer.failed_logins, 0)
    allowed = await db.execute(
        update(Farmer)
        .where(
            Farmer.id == farmer.id,
            or_(Farmer.locked_until.is_(None), Farmer.locked_until <= now),
            tries < MAX_FAILED_LOGINS,
        )
        .values(failed_logins=tries + 1)
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    if allowed.rowcount == 0:
        raise HTTPException(status_code=429, detail="Too many wrong PINs. Try again in 15 minutes.")

    if not check_pin(request.pin, farmer.pin_hash):
        await db.execute(
            update(Farmer)
            .where(Farmer.id == farmer.id, tries >= MAX_FAILED_LOGINS)
            .values(failed_logins=0, locked_until=now + datetime.timedelta(minutes=LOCK_MINUTES))
            .execution_options(synchronize_session=False)
        )
        await db.commit()
        raise wrong

    await db.execute(
        update(Farmer)
        .where(Farmer.id == farmer.id)
        .values(failed_logins=0, locked_until=None)
        .execution_options(synchronize_session=False)
    )
    token = start_session(db, farmer)
    await db.commit()
    return AuthResponse(token=token, farmer=await _profile(db, farmer))


@router.post("/auth/logout")
async def logout(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: AsyncSession = Depends(get_db),
):
    if creds:
        await db.execute(delete(FarmerSession).where(FarmerSession.token_hash == hash_token(creds.credentials)))
        await db.commit()
    return {"ok": True}


@router.get("/me", response_model=FarmerProfile)
async def get_me(farmer: Farmer = Depends(current_farmer), db: AsyncSession = Depends(get_db)):
    return await _profile(db, farmer)


@router.put("/me", response_model=FarmerProfile)
async def update_me(
    request: ProfileFields,
    farmer: Farmer = Depends(current_farmer),
    db: AsyncSession = Depends(get_db),
):
    await _check_profile_ids(db, request)
    farmer.name = request.name.strip()
    farmer.village = (request.village or "").strip() or None
    farmer.district_id = request.district_id
    farmer.crop_variety_id = request.crop_variety_id
    await db.commit()
    return await _profile(db, farmer)


@router.get("/me/summary", response_model=CheckSummary)
async def my_summary(farmer: Farmer = Depends(current_farmer), db: AsyncSession = Depends(get_db)):
    total, last = (await db.execute(
        select(func.count(Submission.id), func.max(Submission.created_at))
        .where(Submission.farmer_id == farmer.id)
    )).one()
    answers = dict((await db.execute(
        select(Feedback.is_correct, func.count(Feedback.id))
        .join(Diagnosis, Diagnosis.id == Feedback.diagnosis_id)
        .join(Submission, Submission.id == Diagnosis.submission_id)
        .where(Submission.farmer_id == farmer.id)
        .group_by(Feedback.is_correct)
    )).all())
    return CheckSummary(
        total_checks=total or 0,
        confirmed_right=answers.get(True, 0),
        marked_wrong=answers.get(False, 0),
        last_check_at=last,
    )
