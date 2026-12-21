"""
Module 6: Live Weather Service.
Uses real weather data only — never fabricates weather values.
- Default provider: Open-Meteo (free live forecast + geocoding, no API key required).
- Optional provider: OpenWeatherMap (enabled with WEATHER_PROVIDER=openweathermap and OPENWEATHER_API_KEY).
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.services import DailyForecastItem, WeatherResponse

WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def build_farming_advisories(
    temp_c: float,
    humidity_pct: int,
    precip_mm: float,
    wind_kmh: float,
    forecast: list[DailyForecastItem],
) -> list[str]:
    """Generate practical agronomic advisories derived directly from the real weather data."""
    tips: list[str] = []
    upcoming_rain = sum(d.precipitation_mm for d in forecast[:3])
    max_prob = max((d.precipitation_prob or 0 for d in forecast[:3]), default=0)

    if precip_mm >= 5 or upcoming_rain >= 15 or max_prob >= 70:
        tips.append("Significant rain expected soon — postpone foliar fertilizer or pesticide spraying and clear field drainage channels.")
    elif upcoming_rain < 2 and temp_c >= 30:
        tips.append("Dry and warm conditions ahead — schedule light irrigation during early morning or late evening to reduce evaporation.")

    if humidity_pct >= 80:
        tips.append("High humidity elevates fungal disease risk (blast, blight, mildew). Ensure good airflow and inspect lower leaves.")
    elif humidity_pct <= 30:
        tips.append("Low humidity increases moisture loss — consider mulching around young seedlings and orchards.")

    if wind_kmh >= 22:
        tips.append("Strong winds detected — avoid spraying agrochemicals to prevent drift and provide staking for tall or young crops.")

    if temp_c >= 37:
        tips.append("Heat stress alert — protect nursery beds with shade net and keep soil evenly moist.")
    elif temp_c <= 8:
        tips.append("Cool/frost risk — protect tender vegetable seedlings with mulch or light evening irrigation.")

    if not tips:
        tips.append("Weather conditions are generally favorable for routine field scouting, weeding, and balanced irrigation.")
    return tips


async def _fetch_open_meteo(
    city: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> WeatherResponse:
    timeout = httpx.Timeout(10.0, connect=6.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            location_name = ""
            region = None
            country = None

            if latitude is None or longitude is None:
                if not city or not city.strip():
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Please enter a city/district name or provide latitude & longitude.",
                    )
                geo_resp = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": city.strip(), "count": 1, "language": "en", "format": "json"},
                )
                geo_resp.raise_for_status()
                geo_data = geo_resp.json()
                results = geo_data.get("results") or []
                if not results:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Could not find location '{city.strip()}'. Try a nearby city or district.",
                    )
                top = results[0]
                latitude = float(top["latitude"])
                longitude = float(top["longitude"])
                location_name = str(top.get("name") or city.strip())
                region = top.get("admin1")
                country = top.get("country")
            else:
                location_name = city.strip() if city and city.strip() else f"{latitude:.3f}, {longitude:.3f}"

            wx_resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max",
                    "timezone": "auto",
                    "forecast_days": 7,
                },
            )
            wx_resp.raise_for_status()
            wx = wx_resp.json()
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Live weather service is currently unreachable: {exc.__class__.__name__}. Check your internet connection.",
        ) from exc

    current = wx.get("current") or {}
    daily = wx.get("daily") or {}

    dates = daily.get("time") or []
    codes = daily.get("weather_code") or []
    t_max = daily.get("temperature_2m_max") or []
    t_min = daily.get("temperature_2m_min") or []
    rain = daily.get("precipitation_sum") or []
    rain_prob = daily.get("precipitation_probability_max") or []
    wind_max = daily.get("wind_speed_10m_max") or []

    forecast: list[DailyForecastItem] = []
    for idx, dt_str in enumerate(dates):
        code = int(codes[idx]) if idx < len(codes) and codes[idx] is not None else 0
        forecast.append(
            DailyForecastItem(
                date=str(dt_str),
                condition=WMO_CODES.get(code, "Variable"),
                temp_max_c=round(float(t_max[idx]), 1) if idx < len(t_max) and t_max[idx] is not None else 0.0,
                temp_min_c=round(float(t_min[idx]), 1) if idx < len(t_min) and t_min[idx] is not None else 0.0,
                precipitation_mm=round(float(rain[idx]), 1) if idx < len(rain) and rain[idx] is not None else 0.0,
                precipitation_prob=int(rain_prob[idx]) if idx < len(rain_prob) and rain_prob[idx] is not None else None,
                wind_max_kmh=round(float(wind_max[idx]), 1) if idx < len(wind_max) and wind_max[idx] is not None else None,
            )
        )

    cur_code = int(current.get("weather_code", 0))
    temp_c = round(float(current.get("temperature_2m", 0.0)), 1)
    feels_like = current.get("apparent_temperature")
    humidity_pct = int(current.get("relative_humidity_2m", 0))
    precip_mm = round(float(current.get("precipitation", 0.0)), 1)
    wind_kmh = round(float(current.get("wind_speed_10m", 0.0)), 1)

    return WeatherResponse(
        provider="Open-Meteo",
        location_name=location_name,
        region=region,
        country=country,
        latitude=round(latitude, 4),
        longitude=round(longitude, 4),
        observed_at=str(current.get("time") or datetime.now(timezone.utc).isoformat()),
        temperature_c=temp_c,
        feels_like_c=round(float(feels_like), 1) if feels_like is not None else None,
        humidity_pct=humidity_pct,
        precipitation_mm=precip_mm,
        wind_speed_kmh=wind_kmh,
        condition=WMO_CODES.get(cur_code, "Variable"),
        forecast=forecast,
        farming_advisories=build_farming_advisories(temp_c, humidity_pct, precip_mm, wind_kmh, forecast),
    )


async def _fetch_openweathermap(
    city: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> WeatherResponse:
    if not settings.OPENWEATHER_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OPENWEATHER_API_KEY is missing in .env. Set WEATHER_PROVIDER=open-meteo or provide a valid OpenWeatherMap key.",
        )

    params: dict[str, str | float] = {"appid": settings.OPENWEATHER_API_KEY, "units": "metric"}
    if latitude is not None and longitude is not None:
        params["lat"] = latitude
        params["lon"] = longitude
    elif city and city.strip():
        params["q"] = city.strip()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide a city name or coordinates.",
        )

    timeout = httpx.Timeout(10.0, connect=6.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            cur_resp = await client.get("https://api.openweathermap.org/data/2.5/weather", params=params)
            if cur_resp.status_code == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"City '{city}' not found.")
            cur_resp.raise_for_status()
            cur = cur_resp.json()

            lat = float(cur["coord"]["lat"])
            lon = float(cur["coord"]["lon"])
            fc_resp = await client.get(
                "https://api.openweathermap.org/data/2.5/forecast",
                params={"lat": lat, "lon": lon, "appid": settings.OPENWEATHER_API_KEY, "units": "metric"},
            )
            fc_resp.raise_for_status()
            fc = fc_resp.json()
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"OpenWeatherMap request failed: {exc.__class__.__name__}.",
        ) from exc

    # Group 3-hour forecast entries into daily summaries
    buckets: dict[str, list[dict]] = {}
    for entry in fc.get("list") or []:
        day = str(entry.get("dt_txt", ""))[:10]
        if day:
            buckets.setdefault(day, []).append(entry)

    forecast: list[DailyForecastItem] = []
    for day, entries in sorted(buckets.items())[:7]:
        temps_max = [float(e["main"]["temp_max"]) for e in entries]
        temps_min = [float(e["main"]["temp_min"]) for e in entries]
        rain_sum = sum(float((e.get("rain") or {}).get("3h", 0.0)) for e in entries)
        pop_max = int(max((float(e.get("pop", 0.0)) * 100 for e in entries), default=0))
        wind_max = max((float((e.get("wind") or {}).get("speed", 0.0)) * 3.6 for e in entries), default=0.0)
        cond = str(entries[len(entries) // 2]["weather"][0]["description"]).capitalize()
        forecast.append(
            DailyForecastItem(
                date=day,
                condition=cond,
                temp_max_c=round(max(temps_max), 1),
                temp_min_c=round(min(temps_min), 1),
                precipitation_mm=round(rain_sum, 1),
                precipitation_prob=pop_max,
                wind_max_kmh=round(wind_max, 1),
            )
        )

    temp_c = round(float(cur["main"]["temp"]), 1)
    feels_like = round(float(cur["main"].get("feels_like", temp_c)), 1)
    humidity_pct = int(cur["main"]["humidity"])
    precip_mm = round(float((cur.get("rain") or {}).get("1h", 0.0)), 1)
    wind_kmh = round(float((cur.get("wind") or {}).get("speed", 0.0)) * 3.6, 1)
    condition = str(cur["weather"][0]["description"]).capitalize()

    return WeatherResponse(
        provider="OpenWeatherMap",
        location_name=str(cur.get("name") or city or ""),
        region=None,
        country=(cur.get("sys") or {}).get("country"),
        latitude=round(lat, 4),
        longitude=round(lon, 4),
        observed_at=datetime.now(timezone.utc).isoformat(),
        temperature_c=temp_c,
        feels_like_c=feels_like,
        humidity_pct=humidity_pct,
        precipitation_mm=precip_mm,
        wind_speed_kmh=wind_kmh,
        condition=condition,
        forecast=forecast,
        farming_advisories=build_farming_advisories(temp_c, humidity_pct, precip_mm, wind_kmh, forecast),
    )


async def get_live_weather(
    city: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> WeatherResponse:
    if settings.WEATHER_PROVIDER == "openweathermap" and settings.OPENWEATHER_API_KEY:
        return await _fetch_openweathermap(city=city, latitude=latitude, longitude=longitude)
    return await _fetch_open_meteo(city=city, latitude=latitude, longitude=longitude)
