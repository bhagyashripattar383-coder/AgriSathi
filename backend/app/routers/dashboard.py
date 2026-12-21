"""Module 2: Farmer Dashboard summary API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_farmer
from app.db.database import get_db
from app.db.models import (
    AssistantMessage,
    CropGuide,
    CropPrediction,
    DiseaseCheck,
    Farmer,
    Fertilizer,
    Scheme,
)
from app.schemas.agriculture import (
    DashboardSummaryOut,
    RecentDiseaseSummary,
    RecentPredictionSummary,
)
from app.services.crop_ml import is_model_ready

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> DashboardSummaryOut:
    """Return personalized farm counts, recent activity, and service readiness status."""
    location_parts = [p for p in [current_farmer.village, current_farmer.district, current_farmer.state] if p]
    location_label = ", ".join(location_parts) if location_parts else "Location not set"

    total_recs = db.query(CropPrediction).filter(CropPrediction.farmer_id == current_farmer.id).count()
    total_disease = db.query(DiseaseCheck).filter(DiseaseCheck.farmer_id == current_farmer.id).count()
    total_messages = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.farmer_id == current_farmer.id, AssistantMessage.role == "user")
        .count()
    )

    recent_preds = (
        db.query(CropPrediction)
        .filter(CropPrediction.farmer_id == current_farmer.id)
        .order_by(CropPrediction.created_at.desc())
        .limit(5)
        .all()
    )
    recent_checks = (
        db.query(DiseaseCheck)
        .filter(DiseaseCheck.farmer_id == current_farmer.id)
        .order_by(DiseaseCheck.created_at.desc())
        .limit(5)
        .all()
    )

    ai_provider = settings.active_ai_provider()

    return DashboardSummaryOut(
        farmer_name=current_farmer.full_name,
        location_label=location_label,
        farm_size_acres=current_farmer.farm_size_acres,
        primary_soil_type=current_farmer.primary_soil_type,
        total_recommendations=total_recs,
        total_disease_checks=total_disease,
        total_assistant_messages=total_messages,
        total_crops_in_library=db.query(CropGuide).count(),
        total_fertilizers_in_library=db.query(Fertilizer).count(),
        total_schemes=db.query(Scheme).count(),
        recent_predictions=[
            RecentPredictionSummary(
                id=p.id,
                recommended_crop=p.recommended_crop,
                confidence=p.confidence,
                created_at=p.created_at,
            )
            for p in recent_preds
        ],
        recent_disease_checks=[
            RecentDiseaseSummary(
                id=c.id,
                crop_name=c.crop_name,
                condition_name=c.condition_name,
                severity=c.severity,
                created_at=c.created_at,
            )
            for c in recent_checks
        ],
        weather_provider=(
            "OpenWeatherMap"
            if settings.WEATHER_PROVIDER == "openweathermap" and settings.OPENWEATHER_API_KEY
            else "Open-Meteo (Live)"
        ),
        ai_configured=ai_provider is not None,
        ai_provider=ai_provider,
        model_ready=is_model_ready(),
    )
