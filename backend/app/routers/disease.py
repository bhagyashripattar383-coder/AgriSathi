"""Module 7: Plant Disease Detection API."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.security import get_current_farmer
from app.db.database import get_db
from app.db.models import DiseaseCheck, Farmer
from app.schemas.ml import DiseaseAnalysisResult, DiseaseHistoryItem, DiseaseServiceStatus
from app.services.disease_service import analyze_plant_image, get_disease_status

router = APIRouter(prefix="/api/disease", tags=["Plant Disease Detection"])


@router.get("/status", response_model=DiseaseServiceStatus)
def disease_status() -> DiseaseServiceStatus:
    """Report whether a real Vision AI provider is configured in environment variables."""
    return DiseaseServiceStatus(**get_disease_status())


@router.post("/analyze", response_model=DiseaseAnalysisResult, status_code=status.HTTP_201_CREATED)
async def analyze_leaf(
    image: UploadFile = File(...),
    crop_name: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> DiseaseAnalysisResult:
    """Upload a plant leaf photo for real Vision AI screening and log the result."""
    raw_bytes = await image.read()
    safe_name = (image.filename or "leaf.jpg")[:255]

    result = await analyze_plant_image(
        raw_bytes=raw_bytes,
        content_type=image.content_type,
        crop_name=crop_name,
        notes=notes,
    )

    record = DiseaseCheck(
        farmer_id=current_farmer.id,
        crop_name=crop_name.strip() if crop_name and crop_name.strip() else None,
        image_filename=safe_name,
        provider=result["provider"],
        condition_name=result["condition_name"],
        severity=result["severity"],
        confidence_note=result["confidence_note"],
        analysis_json=json.dumps(result),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return DiseaseAnalysisResult(
        id=record.id,
        crop_name=record.crop_name,
        image_filename=record.image_filename,
        created_at=record.created_at,
        **result,
    )


@router.get("/history", response_model=list[DiseaseHistoryItem])
def disease_history(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> list[DiseaseHistoryItem]:
    """Return past disease checks for the logged-in farmer."""
    rows = (
        db.query(DiseaseCheck)
        .filter(DiseaseCheck.farmer_id == current_farmer.id)
        .order_by(DiseaseCheck.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        DiseaseHistoryItem(
            id=r.id,
            crop_name=r.crop_name,
            image_filename=r.image_filename,
            provider=r.provider,
            condition_name=r.condition_name,
            severity=r.severity,
            confidence_note=r.confidence_note,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/history/{check_id}", response_model=DiseaseAnalysisResult)
def disease_detail(
    check_id: int,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> DiseaseAnalysisResult:
    """Return saved analysis details for one previous check."""
    record = (
        db.query(DiseaseCheck)
        .filter(DiseaseCheck.id == check_id, DiseaseCheck.farmer_id == current_farmer.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disease check not found.")
    payload = json.loads(record.analysis_json)
    return DiseaseAnalysisResult(
        id=record.id,
        crop_name=record.crop_name,
        image_filename=record.image_filename,
        created_at=record.created_at,
        **payload,
    )
