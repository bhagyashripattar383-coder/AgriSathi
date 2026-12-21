"""Module 4: Crop Information and Cultivation Guidance API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import CropGuide
from app.schemas.agriculture import CropGuideOut

router = APIRouter(prefix="/api/crops", tags=["Crop Information"])


@router.get("", response_model=list[CropGuideOut])
def list_crops(
    search: str | None = Query(default=None, max_length=80),
    season: str | None = Query(default=None, max_length=40),
    category: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
) -> list[CropGuideOut]:
    """List crop cultivation guides with optional search, season, and category filters."""
    query = db.query(CropGuide)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                CropGuide.name.ilike(term),
                CropGuide.scientific_name.ilike(term),
                CropGuide.summary.ilike(term),
                CropGuide.soil_type.ilike(term),
            )
        )
    if season and season.strip() and season.strip().lower() != "all":
        query = query.filter(CropGuide.season.ilike(season.strip()))
    if category and category.strip() and category.strip().lower() != "all":
        query = query.filter(CropGuide.category.ilike(category.strip()))

    crops = query.order_by(CropGuide.name.asc()).all()
    return [CropGuideOut.model_validate(c) for c in crops]


@router.get("/{slug}", response_model=CropGuideOut)
def get_crop_detail(slug: str, db: Session = Depends(get_db)) -> CropGuideOut:
    """Return full cultivation guidance for a specific crop slug."""
    crop = db.query(CropGuide).filter(CropGuide.slug == slug.strip().lower()).first()
    if not crop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crop guide '{slug}' not found.",
        )
    return CropGuideOut.model_validate(crop)
