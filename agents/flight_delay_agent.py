"""Agent 1: Flight Delay Agent."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from workflows.state import AeroNexusState


def calculate_disruption_severity(
    disruption_type: str,
    delay_minutes: int,
    weather_severity: str,
    holding_count: int,
) -> tuple[str, int]:
    """Deterministic severity rating and numeric impact score (0-100)."""
    score = min(60, int(delay_minutes * 0.45))
    dtype = disruption_type.lower()
    if "cancel" in dtype:
        score = max(score, 85)
    elif "divert" in dtype:
        score = max(score, 80)
    elif "weather" in dtype:
        score += 15

    w_map = {"Low": 0, "Moderate": 8, "High": 15, "Severe": 25}
    score += w_map.get(weather_severity, 5)
    score += min(10, holding_count * 5)
    score = min(100, score)

    if score >= 80:
        return "Critical", score
    if score >= 60:
        return "High", score
    if score >= 35:
        return "Medium", score
    return "Low", score


def run_flight_delay_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Evaluate flight status, weather, telemetry, and disruption severity."""
    groq_client = groq or GroqService()
    flight = state.get("flight") or {}
    weather = state.get("weather") or {}
    telemetry = state.get("telemetry") or []
    disruption_type = state.get("disruption_type", "Delay")
    delay_minutes = int(state.get("delay_minutes", flight.get("delay_minutes", 0)))

    holding_aircraft = [t for t in telemetry if str(t.get("phase", "")).lower() == "holding"]
    severity, impact_score = calculate_disruption_severity(
        disruption_type=disruption_type,
        delay_minutes=delay_minutes,
        weather_severity=weather.get("severity", "Low"),
        holding_count=len(holding_aircraft),
    )

    def _deterministic() -> dict[str, Any]:
        return {
            "agent": "FlightDelayAgent",
            "flight_number": state.get("flight_number"),
            "airport_code": state.get("airport_code"),
            "disruption_type": disruption_type,
            "delay_minutes": delay_minutes,
            "severity": severity,
            "impact_score": impact_score,
            "weather_condition": weather.get("condition", "Unknown"),
            "weather_severity": weather.get("severity", "Low"),
            "telemetry_holding_detected": len(holding_aircraft) > 0,
            "recommended_schedule_action": (
                "Full cancellation recovery & passenger reaccommodation"
                if "cancel" in disruption_type.lower()
                else "Diversion slot coordination & turnaround reset"
                if "divert" in disruption_type.lower()
                else f"Absorb {delay_minutes}m delay and protect downstream rotation"
            ),
            "summary": (
                f"Flight {state.get('flight_number')} at {state.get('airport_code')} classified as "
                f"{severity} severity (score {impact_score}/100) due to {disruption_type} "
                f"({delay_minutes} min delay, weather: {weather.get('condition', 'N/A')})."
            ),
        }

    system_prompt = (
        "You are AeroNexus Flight Delay Agent. Analyze flight telemetry, weather, and disruption "
        "details. Return JSON with keys: severity, impact_score, recommended_schedule_action, summary. "
        "Respect the deterministic severity floor."
    )
    llm_result, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "flight": flight,
            "weather": weather,
            "telemetry": telemetry,
            "disruption_type": disruption_type,
            "delay_minutes": delay_minutes,
            "deterministic_baseline": _deterministic(),
        },
        fallback_fn=_deterministic,
    )

    output = _deterministic()
    if provider != "deterministic-fallback":
        output["recommended_schedule_action"] = llm_result.get(
            "recommended_schedule_action", output["recommended_schedule_action"]
        )
        output["summary"] = llm_result.get("summary", output["summary"])
    output["provider"] = provider

    trace = list(state.get("execution_trace") or [])
    trace.append(
        {
            "step": 1,
            "agent": "Flight Delay Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": f"Severity: {severity} ({impact_score}/100)",
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "flight_delay_output": output,
        "execution_trace": trace,
        "llm_providers": providers,
    }
