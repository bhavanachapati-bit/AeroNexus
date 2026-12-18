"""Sequential LangGraph six-agent workflow for airport disruption recovery."""

from typing import Any

from langgraph.graph import END, START, StateGraph

from agents.baggage_agent import run_baggage_agent
from agents.crew_agent import run_crew_agent
from agents.flight_delay_agent import run_flight_delay_agent
from agents.gate_agent import run_gate_agent
from agents.passenger_agent import run_passenger_agent
from agents.resolution_agent import run_resolution_agent
from models.airport_models import (
    Baggage,
    CrewMember,
    Flight,
    Gate,
    Passenger,
    TelemetrySnapshot,
    WeatherReport,
)
from services.groq_service import GroqService
from workflows.state import AeroNexusState


def build_airport_workflow(groq_service: GroqService | None = None):
    """Compile the sequential six-agent LangGraph StateGraph."""
    groq = groq_service or GroqService()
    graph = StateGraph(AeroNexusState)

    graph.add_node("flight_delay_agent", lambda s: run_flight_delay_agent(s, groq))
    graph.add_node("passenger_agent", lambda s: run_passenger_agent(s, groq))
    graph.add_node("gate_agent", lambda s: run_gate_agent(s, groq))
    graph.add_node("baggage_agent", lambda s: run_baggage_agent(s, groq))
    graph.add_node("crew_agent", lambda s: run_crew_agent(s, groq))
    graph.add_node("resolution_agent", lambda s: run_resolution_agent(s, groq))

    graph.add_edge(START, "flight_delay_agent")
    graph.add_edge("flight_delay_agent", "passenger_agent")
    graph.add_edge("passenger_agent", "gate_agent")
    graph.add_edge("gate_agent", "baggage_agent")
    graph.add_edge("baggage_agent", "crew_agent")
    graph.add_edge("crew_agent", "resolution_agent")
    graph.add_edge("resolution_agent", END)

    return graph.compile()


def load_operational_context(airport_code: str, flight_number: str) -> dict[str, Any]:
    """Gather Digital Twin state from database for a given airport and flight."""
    code = airport_code.upper()
    flight_obj = Flight.query.filter_by(flight_number=flight_number).first()
    flight_dict = flight_obj.to_dict() if flight_obj else {
        "flight_number": flight_number,
        "airport_code": code,
        "origin": code,
        "destination": "DEL",
        "aircraft_type": "A320neo",
        "aircraft_size": "Narrowbody",
        "status": "Delayed",
        "delay_minutes": 60,
        "gate_code": None,
    }

    alt_flights = (
        Flight.query.filter(
            Flight.origin == flight_dict.get("origin"),
            Flight.destination == flight_dict.get("destination"),
            Flight.flight_number != flight_number,
            Flight.status == "On-Time",
        )
        .order_by(Flight.scheduled_departure.asc())
        .all()
    )

    passengers = Passenger.query.filter_by(flight_number=flight_number).all()
    gates = Gate.query.filter_by(airport_code=code).all()
    baggage = Baggage.query.filter_by(flight_number=flight_number).all()
    crew = CrewMember.query.filter_by(airport_code=code).all()
    weather = (
        WeatherReport.query.filter_by(airport_code=code)
        .order_by(WeatherReport.observed_at.desc())
        .first()
    )
    telemetry = TelemetrySnapshot.query.filter_by(airport_code=code).all()

    return {
        "flight": flight_dict,
        "alternative_flights": [f.to_dict() for f in alt_flights],
        "passengers": [p.to_dict() for p in passengers],
        "gates": [g.to_dict() for g in gates],
        "baggage": [b.to_dict() for b in baggage],
        "crew": [c.to_dict() for c in crew],
        "weather": weather.to_dict() if weather else {"airport_code": code, "condition": "Clear", "severity": "Low"},
        "telemetry": [t.to_dict() for t in telemetry],
    }


def run_recovery_workflow(
    airport_code: str,
    flight_number: str,
    disruption_type: str,
    delay_minutes: int,
    description: str,
    reported_by: str = "operator",
    groq_service: GroqService | None = None,
) -> AeroNexusState:
    """Execute the full six-agent LangGraph recovery pipeline."""
    context = load_operational_context(airport_code, flight_number)
    initial_state: AeroNexusState = {
        "airport_code": airport_code.upper(),
        "flight_number": flight_number,
        "disruption_type": disruption_type,
        "delay_minutes": delay_minutes,
        "description": description,
        "reported_by": reported_by,
        **context,
        "execution_trace": [],
        "llm_providers": [],
        "errors": [],
    }
    compiled = build_airport_workflow(groq_service=groq_service)
    return compiled.invoke(initial_state)
