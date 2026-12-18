"""Weather API adapter (OpenWeatherMap) with simulation fallback."""

import os
from datetime import datetime, timezone

import requests

from config import SUPPORTED_AIRPORTS
from models.airport_models import WeatherReport
from utils.logger import get_logger

logger = get_logger("aeronexus.weather")


def fetch_airport_weather(airport_code: str, use_live: bool = False) -> dict:
    """Fetch live OpenWeatherMap conditions or return simulated airport weather."""
    code = airport_code.upper()
    airport = SUPPORTED_AIRPORTS.get(code)
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()

    if use_live and api_key and airport:
        try:
            resp = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={
                    "lat": airport["lat"],
                    "lon": airport["lon"],
                    "appid": api_key,
                    "units": "metric",
                },
                timeout=8,
            )
            resp.raise_for_status()
            payload = resp.json()
            wind_kts = round((payload.get("wind", {}).get("speed", 0) * 1.94384), 1)
            vis_km = round((payload.get("visibility", 10000) / 1000.0), 1)
            main_cond = (payload.get("weather") or [{}])[0].get("description", "Clear").title()
            severity = "Low"
            if vis_km < 2.5 or wind_kts > 25:
                severity = "Severe"
            elif vis_km < 5.0 or wind_kts > 18 or "storm" in main_cond.lower():
                severity = "High"
            elif wind_kts > 12 or "rain" in main_cond.lower():
                severity = "Moderate"

            return {
                "airport_code": code,
                "condition": main_cond,
                "temperature_c": payload.get("main", {}).get("temp", 28.0),
                "wind_speed_kts": wind_kts,
                "visibility_km": vis_km,
                "severity": severity,
                "advisory": f"Live METAR-derived condition: {main_cond}, wind {wind_kts} kts, vis {vis_km} km.",
                "data_source": "live_api",
                "observed_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Weather API failed for %s (%s); falling back to simulation.", code, exc)

    report = (
        WeatherReport.query.filter_by(airport_code=code)
        .order_by(WeatherReport.observed_at.desc())
        .first()
    )
    if report:
        return report.to_dict()
    return {
        "airport_code": code,
        "condition": "Clear Skies",
        "temperature_c": 29.0,
        "wind_speed_kts": 8.0,
        "visibility_km": 10.0,
        "severity": "Low",
        "advisory": "Normal VFR/IFR operations.",
        "data_source": "simulation",
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }
