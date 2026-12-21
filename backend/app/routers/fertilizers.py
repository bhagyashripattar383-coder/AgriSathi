"""Module 5: Fertilizer Information API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Fertilizer
from app.schemas.agriculture import FertilizerOut

router = APIRouter(prefix="/api/fertilizers", tags=["Fertilizer Information"])


@router.get("", response_model=list[FertilizerOut])
def list_fertilizers(
    search: str | None = Query(default=None, max_length=80),
    category: str | None = Query(default=None, max_length=50),
    organic_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[FertilizerOut]:
    """List fertilizer reference cards with optional filtering."""
    query = db.query(Fertilizer)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Fertilizer.name.ilike(term),
                Fertilizer.primary_nutrient.ilike(term),
                Fertilizer.suitable_crops.ilike(term),
                Fertilizer.npk_ratio.ilike(term),
            )
        )
    if category and category.strip() and category.strip().lower() != "all":
        query = query.filter(Fertilizer.category.ilike(category.strip()))
    if organic_only:
        query = query.filter(Fertilizer.is_organic.is_(True))

    items = query.order_by(Fertilizer.is_organic.asc(), Fertilizer.name.asc()).all()
    return [FertilizerOut.model_validate(item) for item in items]


@router.get("/{fertilizer_id}", response_model=FertilizerOut)
def get_fertilizer_detail(fertilizer_id: int, db: Session = Depends(get_db)) -> FertilizerOut:
    """Return full details for a specific fertilizer."""
    item = db.query(Fertilizer).filter(Fertilizer.id == fertilizer_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fertilizer not found.",
        )
    return FertilizerOut.model_validate(item)
