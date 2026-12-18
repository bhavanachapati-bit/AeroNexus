"""Agent 4: Baggage Management Agent."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from workflows.state import AeroNexusState


def run_baggage_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Track disrupted baggage, transfer risk, and re-routing priorities."""
    groq_client = groq or GroqService()
    bags = list(state.get("baggage") or [])
    pax_output = state.get("passenger_output") or {}
    recommended_alt = pax_output.get("recommended_alternative_flight")
    disruption_type = state.get("disruption_type", "Delay")
    is_cancelled_or_diverted = any(
        k in disruption_type.lower() for k in ("cancel", "divert")
    )

    pax_rebook_map = {
        item["pnr"]: item.get("recommended_flight")
        for item in pax_output.get("passenger_actions", [])
    }

    bag_actions: list[dict[str, Any]] = []
    reroute_count = 0
    transfer_count = 0

    for bag in bags:
        is_transfer = bag.get("bag_type") == "Transfer"
        if is_transfer:
            transfer_count += 1
        target_flight = pax_rebook_map.get(bag.get("passenger_pnr")) or recommended_alt
        needs_reroute = bool(
            target_flight
            and (is_cancelled_or_diverted or is_transfer or bag.get("status") in ("Reroute Required", "Offloaded"))
        )
        if needs_reroute:
            reroute_count += 1

        bag_actions.append(
            {
                "bag_tag": bag.get("bag_tag"),
                "passenger_pnr": bag.get("passenger_pnr"),
                "bag_type": bag.get("bag_type"),
                "priority": bag.get("priority"),
                "current_status": bag.get("status"),
                "recommended_action": (
                    f"Expedite priority ramp transfer to {target_flight}"
                    if needs_reroute
                    else "Retain in baggage hold / monitor gate change"
                ),
                "reroute_flight": target_flight if needs_reroute else None,
            }
        )

    def _deterministic() -> dict[str, Any]:
        return {
            "agent": "BaggageAgent",
            "total_bags_tracked": len(bags),
            "transfer_bags_at_risk": transfer_count,
            "reroute_count": reroute_count,
            "baggage_actions": bag_actions,
            "summary": (
                f"Tracked {len(bags)} baggage tags ({transfer_count} transfer bags). "
                f"{reroute_count} tags flagged for priority ramp transfer"
                + (f" to {recommended_alt}." if recommended_alt else ".")
            ),
        }

    system_prompt = (
        "You are AeroNexus Baggage Management Agent. Ensure passenger-baggage reconciliation "
        "and prioritize tight transfer bags. Return JSON with key: summary."
    )
    llm_result, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "passenger_output": pax_output,
            "gate_output": state.get("gate_output"),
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
            "step": 4,
            "agent": "Baggage Management Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": f"Tracked: {len(bags)} | Reroute: {reroute_count}",
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "baggage_output": output,
        "execution_trace": trace,
        "llm_providers": providers,
    }
