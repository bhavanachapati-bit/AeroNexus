"""OpenSky Network telemetry adapter with simulation fallback."""

import os
from datetime import datetime, timezone

import requests

from config import SUPPORTED_AIRPORTS
from models.airport_models import TelemetrySnapshot
from utils.logger import get_logger

logger = get_logger("aeronexus.opensky")


def fetch_aircraft_telemetry(airport_code: str, use_live: bool = False) -> dict:
    """Fetch live ADS-B telemetry near an airport or return simulated snapshots."""
    code = airport_code.upper()
    airport = SUPPORTED_AIRPORTS.get(code)
    if not airport:
        return {"airport_code": code, "data_source": "simulation", "aircraft": [], "error": "Unknown airport"}

    if use_live:
        lat, lon = airport["lat"], airport["lon"]
        params = {
            "lamin": round(lat - 1.2, 4),
            "lamax": round(lat + 1.2, 4),
            "lomin": round(lon - 1.2, 4),
            "lomax": round(lon + 1.2, 4),
        }
        auth = None
        user = os.getenv("OPENSKY_USERNAME", "").strip()
        pwd = os.getenv("OPENSKY_PASSWORD", "").strip()
        if user and pwd:
            auth = (user, pwd)
        try:
            resp = requests.get(
                "https://opensky-network.org/api/states/all",
                params=params,
                auth=auth,
                timeout=8,
            )
            resp.raise_for_status()
            payload = resp.json()
            states = payload.get("states") or []
            aircraft = []
            for s in states[:12]:
                aircraft.append(
                    {
                        "icao24": s[0],
                        "callsign": (s[1] or "UNKNOWN").strip(),
                        "flight_number": (s[1] or "UNKNOWN").strip(),
                        "airport_code": code,
                        "longitude": s[5],
                        "latitude": s[6],
                        "altitude_ft": int((s[7] or 0) * 3.28084),
                        "velocity_kts": int((s[9] or 0) * 1.94384),
                        "heading": int(s[10] or 0),
                        "phase": "Ground" if s[8] else "Airborne",
                        "data_source": "live_api",
                    }
                )
            return {
                "airport_code": code,
                "data_source": "live_api",
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "aircraft": aircraft,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("OpenSky live fetch failed for %s (%s); falling back to simulation.", code, exc)

    snapshots = TelemetrySnapshot.query.filter_by(airport_code=code).all()
    return {
        "airport_code": code,
        "data_source": "simulation",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "aircraft": [snap.to_dict() for snap in snapshots],
    }
