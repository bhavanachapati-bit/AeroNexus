"""AviationStack flight schedule adapter with simulation fallback."""

import os
from datetime import datetime, timezone

import requests

from models.airport_models import Flight
from utils.logger import get_logger

logger = get_logger("aeronexus.aviation")


def fetch_flight_schedules(airport_code: str, use_live: bool = False) -> dict:
    """Fetch flight schedules from AviationStack or simulated Digital Twin."""
    code = airport_code.upper()
    api_key = os.getenv("AVIATIONSTACK_API_KEY", "").strip()

    if use_live and api_key:
        try:
            resp = requests.get(
                "http://api.aviationstack.com/v1/flights",
                params={"access_key": api_key, "dep_iata": code, "limit": 15},
                timeout=8,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            flights = []
            for item in data:
                dep = item.get("departure") or {}
                arr = item.get("arrival") or {}
                flight_info = item.get("flight") or {}
                airline_info = item.get("airline") or {}
                delay = dep.get("delay") or 0
                raw_status = (item.get("flight_status") or "scheduled").lower()
                status_map = {
                    "cancelled": "Cancelled",
                    "diverted": "Diverted",
                    "active": "Delayed" if delay >= 15 else "On-Time",
                    "landed": "On-Time",
                    "scheduled": "Delayed" if delay >= 15 else "On-Time",
                }
                flights.append(
                    {
                        "flight_number": flight_info.get("iata") or flight_info.get("number") or "N/A",
                        "airline": airline_info.get("name") or "Unknown",
                        "origin": dep.get("iata") or code,
                        "destination": arr.get("iata") or "N/A",
                        "airport_code": code,
                        "status": status_map.get(raw_status, "On-Time"),
                        "scheduled_departure": (dep.get("scheduled") or "")[11:16] or "00:00",
                        "estimated_departure": (dep.get("estimated") or dep.get("scheduled") or "")[11:16] or "00:00",
                        "delay_minutes": int(delay),
                        "gate_code": dep.get("gate") or "TBD",
                        "data_source": "live_api",
                    }
                )
            return {
                "airport_code": code,
                "data_source": "live_api",
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "flights": flights,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("AviationStack live fetch failed for %s (%s); using simulation.", code, exc)

    rows = Flight.query.filter_by(airport_code=code).order_by(Flight.scheduled_departure.asc()).all()
    return {
        "airport_code": code,
        "data_source": "simulation",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "flights": [r.to_dict() for r in rows],
    }
