"""Pydantic schemas for Farmer registration, authentication, and profile updates."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class FarmerRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120, description="Farmer full name")
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    state: str | None = Field(default=None, max_length=80)
    district: str | None = Field(default=None, max_length=80)
    village: str | None = Field(default=None, max_length=100)
    farm_size_acres: float | None = Field(default=None, ge=0.0, le=10000.0)
    primary_soil_type: str | None = Field(default=None, max_length=60)
    preferred_language: str = Field(default="English", max_length=30)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        digits = [ch for ch in cleaned if ch.isdigit()]
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Please enter a valid phone number (7–15 digits).")
        return cleaned

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError("Password must include at least one letter and one number.")
        return value


class FarmerLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class FarmerProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    state: str | None = Field(default=None, max_length=80)
    district: str | None = Field(default=None, max_length=80)
    village: str | None = Field(default=None, max_length=100)
    farm_size_acres: float | None = Field(default=None, ge=0.0, le=10000.0)
    primary_soil_type: str | None = Field(default=None, max_length=60)
    preferred_language: str | None = Field(default=None, max_length=30)


class FarmerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str | None = None
    state: str | None = None
    district: str | None = None
    village: str | None = None
    farm_size_acres: float | None = None
    primary_soil_type: str | None = None
    preferred_language: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    farmer: FarmerOut
