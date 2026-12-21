"""Module 9: Government Agricultural Schemes API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Scheme
from app.schemas.agriculture import SchemeOut

router = APIRouter(prefix="/api/schemes", tags=["Government Schemes"])


@router.get("", response_model=list[SchemeOut])
def list_schemes(
    search: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=60),
    db: Session = Depends(get_db),
) -> list[SchemeOut]:
    """List verified Indian government agricultural schemes with search & category filter."""
    query = db.query(Scheme)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Scheme.title.ilike(term),
                Scheme.code.ilike(term),
                Scheme.summary.ilike(term),
                Scheme.benefits.ilike(term),
                Scheme.eligibility.ilike(term),
            )
        )
    if category and category.strip() and category.strip().lower() != "all":
        query = query.filter(Scheme.category.ilike(category.strip()))

    schemes = query.order_by(Scheme.title.asc()).all()
    return [SchemeOut.model_validate(s) for s in schemes]


@router.get("/{scheme_id}", response_model=SchemeOut)
def get_scheme_detail(scheme_id: int, db: Session = Depends(get_db)) -> SchemeOut:
    """Return full details for one government agricultural scheme."""
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found.")
    return SchemeOut.model_validate(scheme)
