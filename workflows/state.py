"""Shared LangGraph workflow state schema for AeroNexus six-agent orchestration."""

from typing import Any, TypedDict


class AeroNexusState(TypedDict, total=False):
    """Typed shared state passed sequentially across all six AeroNexus agents."""

    # Input disruption parameters
    airport_code: str
    flight_number: str
    disruption_type: str
    delay_minutes: int
    description: str
    reported_by: str

    # Operational context snapshot (Digital Twin + external feeds)
    flight: dict[str, Any]
    alternative_flights: list[dict[str, Any]]
    passengers: list[dict[str, Any]]
    gates: list[dict[str, Any]]
    baggage: list[dict[str, Any]]
    crew: list[dict[str, Any]]
    weather: dict[str, Any]
    telemetry: list[dict[str, Any]]

    # Individual agent structured outputs
    flight_delay_output: dict[str, Any]
    passenger_output: dict[str, Any]
    gate_output: dict[str, Any]
    baggage_output: dict[str, Any]
    crew_output: dict[str, Any]
    resolution_output: dict[str, Any]

    # Workflow execution tracking
    execution_trace: list[dict[str, Any]]
    llm_providers: list[str]
    errors: list[str]
