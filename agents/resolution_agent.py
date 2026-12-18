"""Agent 6: Resolution Agent synthesizing all five specialized agent outputs."""

from datetime import datetime, timezone
from typing import Any

from services.groq_service import GroqService
from utils.validators import validate_recovery_plan
from workflows.state import AeroNexusState


def run_resolution_agent(state: AeroNexusState, groq: GroqService | None = None) -> AeroNexusState:
    """Coordinate all agent outputs, resolve dependencies, and produce validated recovery plan."""
    groq_client = groq or GroqService()
    delay_out = state.get("flight_delay_output") or {}
    pax_out = state.get("passenger_output") or {}
    gate_out = state.get("gate_output") or {}
    bag_out = state.get("baggage_output") or {}
    crew_out = state.get("crew_output") or {}

    severity = delay_out.get("severity", "Medium")
    flight_number = state.get("flight_number", "UNKNOWN")
    airport_code = state.get("airport_code", "HYD")

    def _build_deterministic_plan() -> dict[str, Any]:
        actions: list[dict[str, Any]] = []
        conflicts_resolved: list[str] = []
        priority_idx = 1

        if crew_out.get("conflicts_detected", 0) > 0:
            reassignments = crew_out.get("legal_reassignments") or []
            if reassignments:
                for swap in reassignments:
                    actions.append(
                        {
                            "priority": priority_idx,
                            "department": "Crew",
                            "action": (
                                f"Swap {swap.get('full_name')} ({', '.join(swap.get('violations', []))}) "
                                f"with legal standby {swap.get('replacement_name')} ({swap.get('replacement_crew_code')})."
                            ),
                            "rationale": "Prevents DGCA FDTL duty/rest violation prior to pushback.",
                            "requires_human_approval": True,
                        }
                    )
                    priority_idx += 1
                conflicts_resolved.append(
                    f"Crew FDTL breach prevented via {len(reassignments)} compliant standby replacement(s)."
                )
            else:
                actions.append(
                    {
                        "priority": priority_idx,
                        "department": "Crew",
                        "action": f"HOLD DISPATCH for {flight_number}: escalate to Chief Pilot / Crew Control for emergency reserve.",
                        "rationale": "No legal standby crew available under FDTL constraints.",
                        "requires_human_approval": True,
                    }
                )
                priority_idx += 1
                conflicts_resolved.append("Safety hold enforced due to unresolved crew FDTL limit.")

        if gate_out.get("conflict_detected"):
            actions.append(
                {
                    "priority": priority_idx,
                    "department": "Gate",
                    "action": (
                        f"Reassign {flight_number} from Gate {gate_out.get('current_gate')} "
                        f"to compatible Gate {gate_out.get('recommended_gate')}."
                    ),
                    "rationale": gate_out.get("conflict_reason", "Resolves gate turnaround overlap."),
                    "requires_human_approval": True,
                }
            )
            priority_idx += 1
            conflicts_resolved.append(
                f"Gate overlap at {gate_out.get('current_gate')} resolved by reassigning to {gate_out.get('recommended_gate')}."
            )

        if pax_out.get("rebooking_required_count", 0) > 0:
            alt_flight = pax_out.get("recommended_alternative_flight")
            actions.append(
                {
                    "priority": priority_idx,
                    "department": "Passenger",
                    "action": (
                        f"Rebook {pax_out.get('rebooking_required_count')} priority passengers onto "
                        f"{alt_flight or 'next available sector'} and send WhatsApp QR check-in alerts."
                    ),
                    "rationale": f"Protects {pax_out.get('missed_connection_risk_count', 0)} tight connections and Medical/VIP tiers.",
                    "requires_human_approval": True,
                }
            )
            priority_idx += 1

        if bag_out.get("reroute_count", 0) > 0:
            actions.append(
                {
                    "priority": priority_idx,
                    "department": "Baggage",
                    "action": (
                        f"Priority-transfer {bag_out.get('reroute_count')} baggage tags in alignment with "
                        f"passenger rebookings ({pax_out.get('recommended_alternative_flight') or 'hold bay'})."
                    ),
                    "rationale": "Maintains passenger-baggage reconciliation and protects transfer bags.",
                    "requires_human_approval": True,
                }
            )
            priority_idx += 1
            conflicts_resolved.append("Baggage routing synchronized with Passenger Agent rebooking flight.")

        if not actions:
            actions.append(
                {
                    "priority": 1,
                    "department": "Flight Operations",
                    "action": f"Continue monitoring {flight_number} at {airport_code}; maintain current gate and crew plan.",
                    "rationale": "No cross-department safety or turnaround conflicts detected.",
                    "requires_human_approval": True,
                }
            )

        est_recovery = 20 + (15 * len(actions))
        return {
            "disruption_summary": (
                f"{flight_number} ({airport_code}) {state.get('disruption_type', 'Delay')} "
                f"[{severity}]: {delay_out.get('summary', '')}"
            ).strip(),
            "overall_severity": severity,
            "prioritized_actions": actions,
            "conflicts_resolved": conflicts_resolved or ["No inter-agent resource conflicts identified."],
            "estimated_recovery_minutes": min(240, est_recovery),
            "requires_human_approval": True,
            "safety_compliance_status": (
                "ESCALATE - Crew safety hold required"
                if crew_out.get("human_escalation_required") and not crew_out.get("legal_reassignments")
                else "PASS - DGCA FDTL and minimum turnaround rules verified"
            ),
            "execution_status": "Proposed",
        }

    deterministic_plan = _build_deterministic_plan()
    system_prompt = (
        "You are AeroNexus Resolution Agent (Chief OCC Coordinator). Synthesize all 5 specialist "
        "agent outputs into a cohesive JSON recovery plan with keys: disruption_summary, "
        "overall_severity, prioritized_actions (list of {priority, department, action, rationale, "
        "requires_human_approval}), conflicts_resolved (list of strings), "
        "estimated_recovery_minutes (int), requires_human_approval (true), "
        "safety_compliance_status, execution_status ('Proposed'). Never bypass crew FDTL safety rules."
    )

    llm_raw, provider = groq_client.generate_structured_json(
        system_prompt=system_prompt,
        user_payload={
            "flight_delay_output": delay_out,
            "passenger_output": pax_out,
            "gate_output": gate_out,
            "baggage_output": bag_out,
            "crew_output": crew_out,
            "deterministic_baseline": deterministic_plan,
        },
        fallback_fn=_build_deterministic_plan,
    )

    try:
        validated_plan = validate_recovery_plan(llm_raw)
    except ValueError:
        validated_plan = validate_recovery_plan(deterministic_plan)
        provider = "deterministic-fallback"

    validated_plan["agent_outputs"] = {
        "flight_delay_agent": delay_out,
        "passenger_agent": pax_out,
        "gate_agent": gate_out,
        "baggage_agent": bag_out,
        "crew_agent": crew_out,
    }
    validated_plan["provider"] = provider

    trace = list(state.get("execution_trace") or [])
    trace.append(
        {
            "step": 6,
            "agent": "Resolution Agent",
            "status": "completed",
            "provider": provider,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "highlight": f"{len(validated_plan['prioritized_actions'])} prioritized actions ready for approval",
        }
    )
    providers = list(state.get("llm_providers") or [])
    providers.append(provider)

    return {
        **state,
        "resolution_output": validated_plan,
        "execution_trace": trace,
        "llm_providers": providers,
    }
