"""Module 3: ML Crop Recommendation API."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_farmer
from app.db.database import get_db
from app.db.models import CropGuide, CropPrediction, Farmer
from app.schemas.ml import (
    CropPredictionHistoryItem,
    CropProbability,
    CropRecommendRequest,
    CropRecommendResponse,
)
from app.services.crop_ml import get_model_metrics, predict_crop

router = APIRouter(prefix="/api/crop-recommend", tags=["Crop Recommendation"])


@router.get("/model-info")
def model_info() -> dict:
    """Return real cross-validated metrics and comparison table for the trained model."""
    return get_model_metrics()


@router.post("", response_model=CropRecommendResponse, status_code=status.HTTP_201_CREATED)
def recommend_crop(
    payload: CropRecommendRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> CropRecommendResponse:
    """Predict the best crop from soil & climate values and log to SQLite."""
    result = predict_crop(
        nitrogen=payload.nitrogen,
        phosphorus=payload.phosphorus,
        potassium=payload.potassium,
        temperature=payload.temperature,
        humidity=payload.humidity,
        ph=payload.ph,
        rainfall=payload.rainfall,
    )

    guide = (
        db.query(CropGuide)
        .filter(CropGuide.slug == result["recommended_crop"].strip().lower())
        .first()
    )

    record = CropPrediction(
        farmer_id=current_farmer.id,
        nitrogen=payload.nitrogen,
        phosphorus=payload.phosphorus,
        potassium=payload.potassium,
        temperature=payload.temperature,
        humidity=payload.humidity,
        ph=payload.ph,
        rainfall=payload.rainfall,
        recommended_crop=result["recommended_crop"],
        confidence=result["confidence"],
        top_alternatives_json=json.dumps(result["top_alternatives"]),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return CropRecommendResponse(
        id=record.id,
        recommended_crop=record.recommended_crop,
        confidence=record.confidence,
        top_alternatives=[CropProbability(**item) for item in result["top_alternatives"]],
        inputs=payload,
        crop_guide_slug=guide.slug if guide else None,
        model_name=result["model_name"],
        model_accuracy=result["model_accuracy"],
        created_at=record.created_at,
    )


@router.get("/history", response_model=list[CropPredictionHistoryItem])
def prediction_history(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> list[CropPredictionHistoryItem]:
    """Return the logged-in farmer's previous crop recommendations."""
    rows = (
        db.query(CropPrediction)
        .filter(CropPrediction.farmer_id == current_farmer.id)
        .order_by(CropPrediction.created_at.desc())
        .limit(20)
        .all()
    )
    items: list[CropPredictionHistoryItem] = []
    for row in rows:
        try:
            alts = [CropProbability(**a) for a in json.loads(row.top_alternatives_json)]
        except (ValueError, TypeError):
            alts = []
        items.append(
            CropPredictionHistoryItem(
                id=row.id,
                nitrogen=row.nitrogen,
                phosphorus=row.phosphorus,
                potassium=row.potassium,
                temperature=row.temperature,
                humidity=row.humidity,
                ph=row.ph,
                rainfall=row.rainfall,
                recommended_crop=row.recommended_crop,
                confidence=row.confidence,
                top_alternatives=alts,
                created_at=row.created_at,
            )
        )
    return items


@router.delete("/history/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prediction(
    prediction_id: int,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> None:
    """Allow a farmer to remove one of their own recommendation history entries."""
    row = (
        db.query(CropPrediction)
        .filter(CropPrediction.id == prediction_id, CropPrediction.farmer_id == current_farmer.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction record not found.")
    db.delete(row)
    db.commit()
