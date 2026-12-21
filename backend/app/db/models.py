"""
SQLAlchemy ORM models for AgriSathi.
Covers farmers, crops, fertilizers, government schemes, prediction logs,
disease analysis logs, and AI assistant conversation messages.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Farmer(Base):
    __tablename__ = "farmers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    state: Mapped[str | None] = mapped_column(String(80), nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), nullable=True)
    village: Mapped[str | None] = mapped_column(String(100), nullable=True)
    farm_size_acres: Mapped[float | None] = mapped_column(Float, nullable=True)
    primary_soil_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(30), default="English", nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    crop_predictions: Mapped[list["CropPrediction"]] = relationship(
        back_populates="farmer", cascade="all, delete-orphan"
    )
    disease_checks: Mapped[list["DiseaseCheck"]] = relationship(
        back_populates="farmer", cascade="all, delete-orphan"
    )
    assistant_messages: Mapped[list["AssistantMessage"]] = relationship(
        back_populates="farmer", cascade="all, delete-orphan"
    )


class CropGuide(Base):
    __tablename__ = "crop_guides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    scientific_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # Cereal, Pulse, Cash Crop, Fruit, Oilseed
    season: Mapped[str] = mapped_column(String(60), nullable=False)    # Kharif, Rabi, Zaid, Year-round
    soil_type: Mapped[str] = mapped_column(String(160), nullable=False)
    ideal_ph: Mapped[str] = mapped_column(String(40), nullable=False)
    temperature_range: Mapped[str] = mapped_column(String(50), nullable=False)
    rainfall_range: Mapped[str] = mapped_column(String(60), nullable=False)
    water_requirement: Mapped[str] = mapped_column(String(40), nullable=False)  # Low, Moderate, High
    duration_days: Mapped[str] = mapped_column(String(50), nullable=False)
    sowing_method: Mapped[str] = mapped_column(Text, nullable=False)
    fertilizer_plan: Mapped[str] = mapped_column(Text, nullable=False)
    irrigation_schedule: Mapped[str] = mapped_column(Text, nullable=False)
    pest_management: Mapped[str] = mapped_column(Text, nullable=False)
    harvesting_tips: Mapped[str] = mapped_column(Text, nullable=False)
    expected_yield: Mapped[str] = mapped_column(String(100), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)


class Fertilizer(Base):
    __tablename__ = "fertilizers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # Nitrogenous, Phosphatic, Potassic, Complex, Organic, Bio-fertilizer
    npk_ratio: Mapped[str] = mapped_column(String(40), nullable=False)
    primary_nutrient: Mapped[str] = mapped_column(String(80), nullable=False)
    suitable_crops: Mapped[str] = mapped_column(String(220), nullable=False)
    recommended_dosage: Mapped[str] = mapped_column(String(200), nullable=False)
    application_timing: Mapped[str] = mapped_column(Text, nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    precautions: Mapped[str] = mapped_column(Text, nullable=False)
    soil_suitability: Mapped[str] = mapped_column(String(160), nullable=False)
    is_organic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Scheme(Base):
    __tablename__ = "schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False)  # Income Support, Insurance, Credit, Irrigation, Soil Health, Market, Organic
    level: Mapped[str] = mapped_column(String(40), nullable=False)     # Central, State
    ministry: Mapped[str] = mapped_column(String(160), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility: Mapped[str] = mapped_column(Text, nullable=False)
    documents_required: Mapped[str] = mapped_column(Text, nullable=False)
    how_to_apply: Mapped[str] = mapped_column(Text, nullable=False)
    official_url: Mapped[str] = mapped_column(String(255), nullable=False)


class CropPrediction(Base):
    __tablename__ = "crop_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    nitrogen: Mapped[float] = mapped_column(Float, nullable=False)
    phosphorus: Mapped[float] = mapped_column(Float, nullable=False)
    potassium: Mapped[float] = mapped_column(Float, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[float] = mapped_column(Float, nullable=False)
    ph: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_crop: Mapped[str] = mapped_column(String(80), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    top_alternatives_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    farmer: Mapped["Farmer"] = relationship(back_populates="crop_predictions")


class DiseaseCheck(Base):
    __tablename__ = "disease_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    image_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(60), nullable=False)
    condition_name: Mapped[str] = mapped_column(String(180), nullable=False)
    severity: Mapped[str] = mapped_column(String(40), nullable=False)
    confidence_note: Mapped[str] = mapped_column(String(80), nullable=False)
    analysis_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    farmer: Mapped["Farmer"] = relationship(back_populates="disease_checks")


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user, assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    farmer: Mapped["Farmer"] = relationship(back_populates="assistant_messages")
