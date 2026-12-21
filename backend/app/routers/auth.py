"""Module 1: Farmer Registration, Login, and Profile Management API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, get_current_farmer, hash_password, verify_password
from app.db.database import get_db
from app.db.models import Farmer
from app.schemas.auth import (
    FarmerLoginRequest,
    FarmerOut,
    FarmerProfileUpdate,
    FarmerRegisterRequest,
    TokenResponse,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_farmer(payload: FarmerRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a new farmer account with bcrypt-hashed password and return a JWT."""
    normalized_email = payload.email.strip().lower()
    existing = db.query(Farmer).filter(Farmer.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please log in.",
        )

    farmer = Farmer(
        full_name=payload.full_name,
        email=normalized_email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        state=payload.state.strip() if payload.state else None,
        district=payload.district.strip() if payload.district else None,
        village=payload.village.strip() if payload.village else None,
        farm_size_acres=payload.farm_size_acres,
        primary_soil_type=payload.primary_soil_type.strip() if payload.primary_soil_type else None,
        preferred_language=payload.preferred_language.strip() or "English",
    )
    db.add(farmer)
    db.commit()
    db.refresh(farmer)

    token, expires_in = create_access_token(farmer.id, {"email": farmer.email})
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        farmer=FarmerOut.model_validate(farmer),
    )


@router.post("/login", response_model=TokenResponse)
def login_farmer(payload: FarmerLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Verify farmer credentials securely and issue a signed JWT access token."""
    normalized_email = payload.email.strip().lower()
    farmer = db.query(Farmer).filter(Farmer.email == normalized_email).first()
    if not farmer or not verify_password(payload.password, farmer.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not farmer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    token, expires_in = create_access_token(farmer.id, {"email": farmer.email})
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        farmer=FarmerOut.model_validate(farmer),
    )


@router.get("/me", response_model=FarmerOut)
def get_profile(current_farmer: Farmer = Depends(get_current_farmer)) -> FarmerOut:
    """Return the authenticated farmer's profile."""
    return FarmerOut.model_validate(current_farmer)


@router.put("/me", response_model=FarmerOut)
def update_profile(
    payload: FarmerProfileUpdate,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> FarmerOut:
    """Update editable fields on the authenticated farmer's profile."""
    data = payload.model_dump(exclude_unset=True)
    for field_name, value in data.items():
        if isinstance(value, str):
            value = value.strip() or None
        if field_name == "full_name" and value is None:
            continue
        if field_name == "preferred_language" and value is None:
            value = "English"
        setattr(current_farmer, field_name, value)

    db.add(current_farmer)
    db.commit()
    db.refresh(current_farmer)
    return FarmerOut.model_validate(current_farmer)
