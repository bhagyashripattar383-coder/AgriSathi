"""Module 6: Live Weather Information API."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas.services import WeatherResponse
from app.services.weather_service import get_live_weather

router = APIRouter(prefix="/api/weather", tags=["Weather"])


@router.get("", response_model=WeatherResponse)
async def fetch_weather(
    city: str | None = Query(default=None, max_length=120, description="City or district name"),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
) -> WeatherResponse:
    """Return real live weather conditions, 7-day forecast, and farming advisories."""
    return await get_live_weather(city=city, latitude=lat, longitude=lon)
