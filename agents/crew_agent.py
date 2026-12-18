"""Agent 5: Crew Management Agent with deterministic DGCA/FDTL safety validation."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from workflows.state import AeroNexusState


def validate_crew_legality(
    crew_member: dict[str, Any],
    additional_duty_hours: float,
    required_aircraft: str,
) -> tuple[bool, list[str]]:
    """Deterministic FDTL duty-time, rest, and type-rating check.

    Never allows LLM overrides of aviation safety limits.
    """
    violations: list[str] = []
    used = float(crew_member.get("duty_hours_used", 0.0))
    max_duty = float(crew_member.get("max_duty_hours", 10.0))
    rest_done = float(crew_member.get("rest_hours_completed", 0.0))
    min_rest = float(crew_member.get("min_rest_hours", 12.0))
    qual = crew_member.get("aircraft_qualification", "")

    if rest_done < min_rest:
        violations.append(f"Insufficient rest ({rest_done}h < {min_rest}h min)")
    if (used + additional_duty_hours) > max_duty:
        violations.append(
            f"FDTL duty breach ({used + additional_duty_hours:.1f}h > {max_duty:.1f}h max)"
        )
    if required_aircraft and qual and qual != required_aircraft:
        violations.append(f"Type rating mismatch ({qual} != {required_aircraft})")

    return len(violations) == 0, violations


def run_crew_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Validate crew duty limits, detect conflicts, and propose legal standby replacements."""
    groq_client = groq or GroqService()
    flight = state.get("flight") or {}
    crew_list = list(state.get("crew") or [])
    delay_minutes = int(state.get("delay_minutes", 0))
    flight_number = state.get("flight_number")
    required_aircraft = flight.get("aircraft_type", "A320neo")

    # Assume standard sector + turnaround needs at least 2.0h + delay hours
    projected_extra_hours = round(2.0 + (delay_minutes / 60.0), 2)

    assigned_crew = [c for c in crew_list if c.get("assigned_flight") == flight_number]
    standby_crew = [c for c in crew_list if not c.get("assigned_flight") and c.get("status") == "Available"]

    crew_conflicts: list[dict[str, Any]] = []
    reassignments: list[dict[str, Any]] = []
    used_standby_codes: set[str] = set()
    unresolved_escalation = False

    for member in assigned_crew:
        is_legal, reasons = validate_crew_legality(
            member, projected_extra_hours, required_aircraft
        )
        if not is_legal or member.get("status") in ("Conflict", "Rest Required"):
            if not reasons:
                reasons = [f"Crew flagged {member.get('status')}"]
            replacement = None
            for cand in standby_crew:
                if cand.get("crew_code") in used_standby_codes:
                    continue
                if cand.get("role") != member.get("role"):
                    continue
                cand_legal, _ = validate_crew_legality(cand, projected_extra_hours, required_aircraft)
                if cand_legal:
                    replacement = cand
                    used_standby_codes.add(cand.get("crew_code"))
                    break

            if not replacement:
                unresolved_escalation = True

            conflict_entry = {
                "crew_code": member.get("crew_code"),
                "full_name": member.get("full_name"),
                "role": member.get("role"),
                "violations": reasons,
                "replacement_crew_code": replacement.get("crew_code") if replacement else None,
                "replacement_name": replacement.get("full_name") if replacement else None,
                "requires_human_approval": True,
            }
            crew_conflicts.append(conflict_entry)
            if replacement:
                reassignments.append(conflict_entry)

    def _deterministic() -> dict[str, Any]:
        return {
            "agent": "CrewAgent",
            "assigned_crew_count": len(assigned_crew),
            "conflicts_detected": len(crew_conflicts),
            "legal_reassignments": reassignments,
            "crew_conflicts": crew_conflicts,
            "requires_human_approval": True,
            "human_escalation_required": unresolved_escalation or len(crew_conflicts) > 0,
            "regulatory_compliance": "ENFORCED (DGCA FDTL deterministic check)",
            "summary": (
                f"Crew FDTL audit flagged {len(crew_conflicts)} conflict(s) for {flight_number}. "
                + (
                    f"Proposed {len(reassignments)} legally compliant standby replacement(s) pending Crew Scheduling approval."
                    if reassignments
                    else "No legal standby crew available for missing role; mandatory human escalation required."
                    if unresolved_escalation
                    else "All assigned crew remain within legal FDTL duty and rest limits."
                )
            ),
        }

    system_prompt = (
        "You are AeroNexus Crew Management Agent. NEVER recommend bypassing FDTL duty-time or "
        "rest limits. Return JSON with key: summary."
    )
    llm_result, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "flight": flight,
            "projected_extra_hours": projected_extra_hours,
            "deterministic_baseline": _deterministic(),
        },
        fallback_fn=_deterministic,
    )

    output = _deterministic()
    if provider != "deterministic-fallback":
        output["summary"] = llm_result.get("summary", output["summary"])
    output["requires_human_approval"] = True
    output["provider"] = provider

    trace = list(state.get("execution_trace") or [])
    trace.append(
        {
            "step": 5,
            "agent": "Crew Management Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": (
                f"Conflicts: {len(crew_conflicts)} | Legal Swaps: {len(reassignments)}"
            ),
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "crew_output": output,
        "execution_trace": trace,
        "llm_providers": providers,
    }
