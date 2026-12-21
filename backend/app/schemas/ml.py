"""Pydantic schemas for ML Crop Recommendation and Plant Disease Detection."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field


class CropRecommendRequest(BaseModel):
    nitrogen: float = Field(..., ge=0, le=200, description="Soil Nitrogen (N) in mg/kg or kg/ha")
    phosphorus: float = Field(..., ge=0, le=200, description="Soil Phosphorus (P) in mg/kg or kg/ha")
    potassium: float = Field(..., ge=0, le=250, description="Soil Potassium (K) in mg/kg or kg/ha")
    temperature: float = Field(..., ge=-5, le=55, description="Temperature in °C")
    humidity: float = Field(..., ge=0, le=100, description="Relative humidity in %")
    ph: float = Field(..., ge=0, le=14, description="Soil pH (0–14)")
    rainfall: float = Field(..., ge=0, le=500, description="Rainfall in mm")


class CropProbability(BaseModel):
    crop: str
    probability: float


class CropRecommendResponse(BaseModel):
    id: int
    recommended_crop: str
    confidence: float
    top_alternatives: list[CropProbability]
    inputs: CropRecommendRequest
    crop_guide_slug: str | None = None
    model_name: str
    model_accuracy: float
    created_at: datetime


class CropPredictionHistoryItem(BaseModel):
    id: int
    nitrogen: float
    phosphorus: float
    potassium: float
    temperature: float
    humidity: float
    ph: float
    rainfall: float
    recommended_crop: str
    confidence: float
    top_alternatives: list[CropProbability]
    created_at: datetime


class DiseaseServiceStatus(BaseModel):
    configured: bool
    provider: str | None
    model: str | None
    message: str


class DiseaseAnalysisResult(BaseModel):
    id: int
    crop_name: str | None
    image_filename: str
    provider: str
    is_healthy: bool
    condition_name: str
    severity: str
    confidence_note: str
    observed_symptoms: list[str]
    likely_causes: list[str]
    treatment_steps: list[str]
    prevention_tips: list[str]
    disclaimer: str
    created_at: datetime


class DiseaseHistoryItem(BaseModel):
    id: int
    crop_name: str | None
    image_filename: str
    provider: str
    condition_name: str
    severity: str
    confidence_note: str
    created_at: datetime
