"""AI Disruption Management & six-agent LangGraph execution routes."""

import json
import uuid
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, render_template, request

from agents.flight_delay_agent import calculate_disruption_severity
from database import db
from models.airport_models import CrewMember, Flight, Gate, Passenger
from models.disruption import AuditLog, DisruptionEvent, RecoveryPlan
from services.groq_service import GroqService
from utils.auth import get_current_user, login_required
from workflows.airport_workflow import run_recovery_workflow

disruption_bp = Blueprint("disruptions", __name__)


@disruption_bp.route("/disruptions")
@login_required
def disruptions_page():
    """Render AI Disruption Management console."""
    flights = Flight.query.order_by(Flight.airport_code.asc(), Flight.flight_number.asc()).all()
    events = DisruptionEvent.query.order_by(DisruptionEvent.created_at.desc()).limit(15).all()
    return render_template(
        "disruptions.html",
        current_user=get_current_user(),
        airports=current_app.config["SUPPORTED_AIRPORTS"],
        flights=[f.to_dict() for f in flights],
        events=events,
    )


@disruption_bp.route("/api/disruptions", methods=["GET"])
@login_required
def list_disruptions_api():
    """List disruption events and their latest recovery plans."""
    events = DisruptionEvent.query.order_by(DisruptionEvent.created_at.desc()).all()
    results = []
    for ev in events:
        item = ev.to_dict()
        latest_plan = ev.recovery_plans[-1] if ev.recovery_plans else None
        item["recovery_plan"] = latest_plan.to_dict() if latest_plan else None
        results.append(item)
    return jsonify({"disruptions": results})


@disruption_bp.route("/api/disruptions/analyze", methods=["POST"])
@login_required
def analyze_disruption_api():
    """Report a disruption and execute the sequential six-agent LangGraph workflow."""
    data = request.get_json(silent=True) or {}
    airport_code = (data.get("airport_code") or "").upper().strip()
    flight_number = (data.get("flight_number") or "").upper().strip()
    disruption_type = (data.get("disruption_type") or "Delay").strip()
    delay_minutes = int(data.get("delay_minutes") or 0)
    description = (data.get("description") or "").strip()

    if airport_code not in current_app.config["SUPPORTED_AIRPORTS"]:
        return jsonify({"error": "Invalid or unsupported airport_code (use HYD, BOM, or VTZ)."}), 400
    if not flight_number:
        return jsonify({"error": "flight_number is required."}), 400
    if not description:
        description = f"{disruption_type} reported on {flight_number} at {airport_code} ({delay_minutes} min)."

    user = get_current_user()
    actor = user.username if user else "operator"

    # Update target flight operational status for realistic Digital Twin sync
    flight = Flight.query.filter_by(flight_number=flight_number).first()
    if flight:
        if "cancel" in disruption_type.lower():
            flight.status = "Cancelled"
            flight.delay_minutes = max(delay_minutes, 180)
        elif "divert" in disruption_type.lower():
            flight.status = "Diverted"
            flight.delay_minutes = max(delay_minutes, 90)
        else:
            flight.status = "Delayed" if delay_minutes > 0 else flight.status
            flight.delay_minutes = delay_minutes
        db.session.commit()

    groq_svc = GroqService(
        api_key=current_app.config.get("GROQ_API_KEY", ""),
        model=current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
        timeout=current_app.config.get("GROQ_TIMEOUT_SECONDS", 25),
    )

    final_state = run_recovery_workflow(
        airport_code=airport_code,
        flight_number=flight_number,
        disruption_type=disruption_type,
        delay_minutes=delay_minutes,
        description=description,
        reported_by=actor,
        groq_service=groq_svc,
    )

    resolution = final_state.get("resolution_output") or {}
    delay_out = final_state.get("flight_delay_output") or {}
    severity = delay_out.get("severity") or calculate_disruption_severity(
        disruption_type, delay_minutes, "Moderate", 0
    )[0]

    event_code = f"DIS-{airport_code}-{uuid.uuid4().hex[:6].upper()}"
    event = DisruptionEvent(
        event_code=event_code,
        airport_code=airport_code,
        flight_number=flight_number,
        disruption_type=disruption_type,
        delay_minutes=delay_minutes,
        severity=severity,
        description=description,
        reported_by=actor,
        status="Pending Approval",
    )
    db.session.add(event)
    db.session.flush()

    provider_used = resolution.get("provider", "deterministic-fallback")
    plan = RecoveryPlan(
        disruption_id=event.id,
        plan_json=json.dumps(resolution),
        summary=resolution.get("disruption_summary", description),
        confidence_score=0.93 if "groq" in provider_used else 0.89,
        requires_human_approval=True,
        approval_status="Pending",
        execution_status="Proposed",
        llm_provider=provider_used,
    )
    db.session.add(plan)

    db.session.add(
        AuditLog(
            event_type="AI_RECOVERY_GENERATED",
            actor=actor,
            airport_code=airport_code,
            details_json=json.dumps(
                {
                    "event_code": event_code,
                    "flight_number": flight_number,
                    "severity": severity,
                    "provider": provider_used,
                }
            ),
        )
    )
    db.session.commit()

    return jsonify(
        {
            "event": event.to_dict(),
            "recovery_plan": plan.to_dict(),
            "execution_trace": final_state.get("execution_trace", []),
            "agent_outputs": {
                "flight_delay_agent": final_state.get("flight_delay_output"),
                "passenger_agent": final_state.get("passenger_output"),
                "gate_agent": final_state.get("gate_output"),
                "baggage_agent": final_state.get("baggage_output"),
                "crew_agent": final_state.get("crew_output"),
                "resolution_agent": resolution,
            },
        }
    ), 201


@disruption_bp.route("/api/disruptions/plans/<int:plan_id>/decision", methods=["POST"])
@login_required
def plan_decision_api(plan_id: int):
    """Approve or Reject an AI-generated recovery plan (human-in-the-loop gate)."""
    plan = RecoveryPlan.query.get_or_404(plan_id)
    event = DisruptionEvent.query.get_or_404(plan.disruption_id)
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip().lower()

    if decision not in {"approve", "reject"}:
        return jsonify({"error": "decision must be 'approve' or 'reject'"}), 400

    user = get_current_user()
    actor = user.username if user else "operator"
    plan.approved_by = actor
    plan.approved_at = datetime.now(timezone.utc)

    if decision == "approve":
        plan.approval_status = "Approved"
        plan.execution_status = "Executed"
        event.status = "Approved"
        _apply_approved_recovery_changes(event, plan)
    else:
        plan.approval_status = "Rejected"
        plan.execution_status = "Cancelled"
        event.status = "Rejected"

    db.session.add(
        AuditLog(
            event_type=f"RECOVERY_PLAN_{plan.approval_status.upper()}",
            actor=actor,
            airport_code=event.airport_code,
            details_json=json.dumps(
                {"event_code": event.event_code, "plan_id": plan.id, "decision": decision}
            ),
        )
    )
    db.session.commit()
    return jsonify({"event": event.to_dict(), "recovery_plan": plan.to_dict()})


def _apply_approved_recovery_changes(event: DisruptionEvent, plan: RecoveryPlan) -> None:
    """Safely commit approved gate, crew, and passenger changes to the Digital Twin."""
    parsed = plan.parsed_plan()
    agents = parsed.get("agent_outputs") or {}

    # 1. Gate reassignment
    gate_out = agents.get("gate_agent") or {}
    if gate_out.get("reassignment_required") and gate_out.get("recommended_gate"):
        old_gate = Gate.query.filter_by(
            airport_code=event.airport_code, gate_code=gate_out.get("current_gate")
        ).first()
        new_gate = Gate.query.filter_by(
            airport_code=event.airport_code, gate_code=gate_out.get("recommended_gate")
        ).first()
        flight = Flight.query.filter_by(flight_number=event.flight_number).first()
        if new_gate and new_gate.status == "Available":
            if old_gate:
                old_gate.status = "Available"
                old_gate.current_flight = None
            new_gate.status = "Occupied"
            new_gate.current_flight = event.flight_number
            if flight:
                flight.gate_code = new_gate.gate_code

    # 2. Crew legal swap
    crew_out = agents.get("crew_agent") or {}
    for swap in crew_out.get("legal_reassignments") or []:
        old_crew = CrewMember.query.filter_by(crew_code=swap.get("crew_code")).first()
        new_crew = CrewMember.query.filter_by(crew_code=swap.get("replacement_crew_code")).first()
        if old_crew and new_crew and new_crew.is_legally_available():
            old_crew.assigned_flight = None
            old_crew.status = "Rest Required"
            new_crew.assigned_flight = event.flight_number
            new_crew.status = "Assigned"

    # 3. Passenger recommended rebooking
    pax_out = agents.get("passenger_agent") or {}
    for item in pax_out.get("passenger_actions") or []:
        if item.get("needs_rebooking") and item.get("recommended_flight"):
            pax = Passenger.query.filter_by(pnr=item.get("pnr")).first()
            if pax:
                pax.rebooked_flight = item["recommended_flight"]
                pax.booking_status = "Rebooked"
