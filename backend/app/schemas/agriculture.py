"""Pydantic schemas for crops, fertilizers, schemes, and farmer dashboard."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class CropGuideOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    scientific_name: str
    category: str
    season: str
    soil_type: str
    ideal_ph: str
    temperature_range: str
    rainfall_range: str
    water_requirement: str
    duration_days: str
    sowing_method: str
    fertilizer_plan: str
    irrigation_schedule: str
    pest_management: str
    harvesting_tips: str
    expected_yield: str
    summary: str


class FertilizerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    npk_ratio: str
    primary_nutrient: str
    suitable_crops: str
    recommended_dosage: str
    application_timing: str
    benefits: str
    precautions: str
    soil_suitability: str
    is_organic: bool


class SchemeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    category: str
    level: str
    ministry: str
    summary: str
    benefits: str
    eligibility: str
    documents_required: str
    how_to_apply: str
    official_url: str


class RecentPredictionSummary(BaseModel):
    id: int
    recommended_crop: str
    confidence: float
    created_at: datetime


class RecentDiseaseSummary(BaseModel):
    id: int
    crop_name: str | None
    condition_name: str
    severity: str
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    farmer_name: str
    location_label: str
    farm_size_acres: float | None
    primary_soil_type: str | None
    total_recommendations: int
    total_disease_checks: int
    total_assistant_messages: int
    total_crops_in_library: int
    total_fertilizers_in_library: int
    total_schemes: int
    recent_predictions: list[RecentPredictionSummary]
    recent_disease_checks: list[RecentDiseaseSummary]
    weather_provider: str
    ai_configured: bool
    ai_provider: str | None
    model_ready: bool
