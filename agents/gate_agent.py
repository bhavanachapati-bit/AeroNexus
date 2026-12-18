"""Agent 3: Gate Management Agent with deterministic turnaround conflict detection."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from utils.validators import time_to_minutes
from workflows.state import AeroNexusState


def detect_gate_conflict(
    flight: dict[str, Any],
    gate: dict[str, Any] | None,
    delay_minutes: int,
    min_turnaround: int = 45,
) -> tuple[bool, str]:
    """Deterministically check if a delayed flight overlaps the gate's next scheduled flight."""
    if not gate:
        return False, "No gate currently assigned."
    if gate.get("status") == "Conflict":
        return True, f"Gate {gate.get('gate_code')} already flagged in Conflict with next flight {gate.get('next_flight')}."

    est_dep = time_to_minutes(flight.get("estimated_departure"))
    sched_dep = time_to_minutes(flight.get("scheduled_departure"))
    next_sched = time_to_minutes(gate.get("next_scheduled_time"))

    projected_clear = est_dep if est_dep is not None else (
        (sched_dep + delay_minutes) if sched_dep is not None else None
    )
    if projected_clear is not None and next_sched is not None:
        buffer_mins = next_sched - projected_clear
        if buffer_mins < min_turnaround:
            return (
                True,
                f"Turnaround overlap at Gate {gate.get('gate_code')}: clears at +{projected_clear}m, "
                f"next flight {gate.get('next_flight')} needs {min_turnaround}m buffer (only {buffer_mins}m).",
            )
    return False, f"Gate {gate.get('gate_code')} turnaround buffer intact."


def run_gate_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Monitor gate availability, detect scheduling conflicts, and assign compatible gates."""
    groq_client = groq or GroqService()
    flight = state.get("flight") or {}
    gates = list(state.get("gates") or [])
    delay_minutes = int(state.get("delay_minutes", 0))
    aircraft_size = flight.get("aircraft_size", "Narrowbody")
    current_gate_code = flight.get("gate_code")

    current_gate = next((g for g in gates if g.get("gate_code") == current_gate_code), None)
    has_conflict, conflict_reason = detect_gate_conflict(flight, current_gate, delay_minutes)

    compatible_available = [
        g
        for g in gates
        if g.get("status") == "Available"
        and g.get("aircraft_size") in ("All", aircraft_size)
        and g.get("gate_code") != current_gate_code
    ]
    recommended_gate = compatible_available[0] if (has_conflict and compatible_available) else None

    def _deterministic() -> dict[str, Any]:
        return {
            "agent": "GateAgent",
            "current_gate": current_gate_code,
            "conflict_detected": has_conflict,
            "conflict_reason": conflict_reason,
            "available_gates_count": len([g for g in gates if g.get("status") == "Available"]),
            "compatible_gates": [g.get("gate_code") for g in compatible_available],
            "recommended_gate": recommended_gate.get("gate_code") if recommended_gate else current_gate_code,
            "reassignment_required": has_conflict,
            "summary": (
                f"Conflict detected at Gate {current_gate_code}: {conflict_reason} "
                + (
                    f"Recommend moving {flight.get('flight_number')} to compatible Gate {recommended_gate.get('gate_code')} ({recommended_gate.get('terminal')})."
                    if recommended_gate
                    else "No compatible free gate available; hold aircraft at remote stand."
                    if has_conflict
                    else ""
                )
                if has_conflict
                else f"No gate overlap at {current_gate_code}. Maintain current gate allocation."
            ),
        }

    system_prompt = (
        "You are AeroNexus Gate Management Agent. Prevent gate overlaps and respect aircraft size "
        "compatibility. Return JSON with key: summary."
    )
    llm_result, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "flight": flight,
            "current_gate": current_gate,
            "compatible_gates": compatible_available,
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
            "step": 3,
            "agent": "Gate Management Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": (
                f"Reassign {current_gate_code} -> {output['recommended_gate']}"
                if has_conflict
                else f"Gate {current_gate_code} Clear"
            ),
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "gate_output": output,
        "execution_trace": trace,
        "llm_providers": providers,
    }
