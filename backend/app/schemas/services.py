"""Pydantic schemas for Weather Information and AI Farming Assistant."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DailyForecastItem(BaseModel):
    date: str
    condition: str
    temp_max_c: float
    temp_min_c: float
    precipitation_mm: float
    precipitation_prob: int | None = None
    wind_max_kmh: float | None = None


class WeatherResponse(BaseModel):
    provider: str
    location_name: str
    region: str | None = None
    country: str | None = None
    latitude: float
    longitude: float
    observed_at: str
    temperature_c: float
    feels_like_c: float | None = None
    humidity_pct: int
    precipitation_mm: float
    wind_speed_kmh: float
    condition: str
    forecast: list[DailyForecastItem]
    farming_advisories: list[str]


class AssistantStatus(BaseModel):
    configured: bool
    provider: str | None
    model: str | None
    message: str


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=2000)


class AssistantMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    provider: str | None = None
    created_at: datetime


class AssistantChatResponse(BaseModel):
    user_message: AssistantMessageOut
    assistant_message: AssistantMessageOut
