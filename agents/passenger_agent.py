"""Agent 2: Passenger Management & Rebooking Agent."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from workflows.state import AeroNexusState

PRIORITY_RANK = {
    "Medical": 1,
    "VIP": 2,
    "Elderly": 3,
    "Connecting": 4,
    "Standard": 5,
}


def run_passenger_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Identify affected passengers, assess connection risk, and recommend rebookings."""
    groq_client = groq or GroqService()
    passengers = list(state.get("passengers") or [])
    alt_flights = list(state.get("alternative_flights") or [])
    delay_minutes = int(state.get("delay_minutes", 0))
    disruption_type = state.get("disruption_type", "Delay")
    is_cancelled_or_diverted = any(
        k in disruption_type.lower() for k in ("cancel", "divert")
    )

    sorted_pax = sorted(
        passengers,
        key=lambda p: PRIORITY_RANK.get(p.get("priority_tier", "Standard"), 5),
    )

    best_alt = alt_flights[0] if alt_flights else None
    rebooking_plan: list[dict[str, Any]] = []
    at_risk_connections = 0

    for pax in sorted_pax:
        conn_mins = pax.get("connection_time_minutes")
        missed_conn = bool(
            pax.get("connection_flight")
            and (is_cancelled_or_diverted or (conn_mins is not None and (conn_mins - delay_minutes) < 35))
        )
        if missed_conn:
            at_risk_connections += 1

        needs_rebooking = is_cancelled_or_diverted or delay_minutes >= 60 or missed_conn
        recommended_flight = best_alt.get("flight_number") if (needs_rebooking and best_alt) else None
        pnr = pax.get("pnr")

        rebooking_plan.append(
            {
                "pnr": pnr,
                "full_name": pax.get("full_name"),
                "priority_tier": pax.get("priority_tier"),
                "connection_flight": pax.get("connection_flight"),
                "missed_connection_risk": missed_conn,
                "needs_rebooking": needs_rebooking,
                "recommended_flight": recommended_flight,
                "qr_checkin_endpoint": f"/api/passengers/checkin/{pnr}",
                "notification_preview": (
                    f"Dear {pax.get('full_name')} ({pnr}), flight {state.get('flight_number')} is "
                    f"{disruption_type.lower()}. "
                    + (
                        f"Recommended rebooking: {recommended_flight}. Express QR check-in ready."
                        if recommended_flight
                        else "Please monitor gate updates; express QR check-in ready."
                    )
                ),
            }
        )

    def _deterministic() -> dict[str, Any]:
        return {
            "agent": "PassengerAgent",
            "affected_count": len(sorted_pax),
            "rebooking_required_count": sum(1 for r in rebooking_plan if r["needs_rebooking"]),
            "missed_connection_risk_count": at_risk_connections,
            "recommended_alternative_flight": best_alt.get("flight_number") if best_alt else None,
            "passenger_actions": rebooking_plan,
            "whatsapp_ready": True,
            "summary": (
                f"Identified {len(sorted_pax)} manifest passengers ({at_risk_connections} connection risks). "
                + (
                    f"Prioritized VIP/Medical/Elderly rebooking onto {best_alt.get('flight_number')} with WhatsApp QR check-in."
                    if best_alt
                    else "No same-day alternative flight open; standby waitlist & lounge care recommended."
                )
            ),
        }

    system_prompt = (
        "You are AeroNexus Passenger Agent. Prioritize Medical, VIP, Elderly, and tight-connection "
        "passengers. Return JSON with keys: summary, communication_tone."
    )
    llm_result, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "flight_delay_output": state.get("flight_delay_output"),
            "alternative_flights": alt_flights,
            "deterministic_baseline": _deterministic(),
        },
        fallback_fn=_deterministic,
    )

    output = _deterministic()
    if provider != "deterministic-fallback":
        output["summary"] = llm_result.get("summary", output["summary"])
    output["provider"] = provider

    trace = list(state.get("execution_trace") or [])
    trace.append(
        {
            "step": 2,
            "agent": "Passenger Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": f"Affected: {len(sorted_pax)} | Rebook: {output['rebooking_required_count']}",
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "passenger_output": output,
        "execution_trace": trace,
        "llm_providers": providers,
    }
