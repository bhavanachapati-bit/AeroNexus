"""Comprehensive tests for AeroNexus agents, LangGraph workflow, APIs, DB, and fallbacks."""

import json
from unittest.mock import patch

import pytest

from agents.crew_agent import validate_crew_legality
from agents.flight_delay_agent import calculate_disruption_severity
from agents.gate_agent import detect_gate_conflict
from app import create_app
from database import db
from database.seed import seed_database
from models.airport_models import Flight, Passenger
from models.disruption import DisruptionEvent, RecoveryPlan
from services.aviation_service import fetch_flight_schedules
from services.groq_service import GroqService
from services.opensky_service import fetch_aircraft_telemetry
from services.weather_service import fetch_airport_weather
from workflows.airport_workflow import run_recovery_workflow


@pytest.fixture
def app():
    """Create isolated in-memory Flask application for testing."""
    application = create_app("testing")
    with application.app_context():
        seed_database(force=True)
        yield application
        db.session.remove()


@pytest.fixture
def client(app):
    """Provide authenticated Flask test client."""
    return app.test_client()


def login_as(client, username: str, password: str):
    return client.post(
        "/login",
        json={"username": username, "password": password},
    )


def test_health_and_airports(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["status"] == "healthy"
    assert set(payload["supported_airports"]) == {"HYD", "BOM", "VTZ"}


def test_flight_disruption_severity_calculation():
    sev_crit, score_crit = calculate_disruption_severity("Cancellation", 180, "Severe", 1)
    assert sev_crit == "Critical"
    assert score_crit >= 85

    sev_low, score_low = calculate_disruption_severity("Delay", 15, "Low", 0)
    assert sev_low == "Low"
    assert score_low < 35


def test_gate_conflict_detection():
    flight = {"flight_number": "6E-412", "estimated_departure": "10:05", "scheduled_departure": "08:30"}
    gate = {"gate_code": "G04", "status": "Occupied", "next_flight": "UK-890", "next_scheduled_time": "10:30"}
    conflict, reason = detect_gate_conflict(flight, gate, delay_minutes=95, min_turnaround=45)
    assert conflict is True
    assert "G04" in reason


def test_crew_duty_time_fdtl_validation():
    overworked = {
        "crew_code": "CRW-HYD-01",
        "duty_hours_used": 9.1,
        "max_duty_hours": 10.0,
        "rest_hours_completed": 14.0,
        "min_rest_hours": 12.0,
        "aircraft_qualification": "A320neo",
    }
    legal, violations = validate_crew_legality(overworked, additional_duty_hours=2.5, required_aircraft="A320neo")
    assert legal is False
    assert any("FDTL" in v for v in violations)

    standby = {
        "crew_code": "CRW-HYD-03",
        "duty_hours_used": 2.0,
        "max_duty_hours": 10.0,
        "rest_hours_completed": 16.0,
        "min_rest_hours": 12.0,
        "aircraft_qualification": "A320neo",
    }
    legal_ok, violations_ok = validate_crew_legality(standby, additional_duty_hours=2.5, required_aircraft="A320neo")
    assert legal_ok is True
    assert violations_ok == []


def test_langgraph_six_agent_workflow_execution(app):
    with app.app_context():
        state = run_recovery_workflow(
            airport_code="HYD",
            flight_number="6E-412",
            disruption_type="Weather",
            delay_minutes=95,
            description="Thunderstorm squall delaying 6E-412",
            reported_by="hyd_ops",
            groq_service=GroqService(api_key=""),
        )
        assert len(state["execution_trace"]) == 6
        assert [t["agent"] for t in state["execution_trace"]] == [
            "Flight Delay Agent",
            "Passenger Agent",
            "Gate Management Agent",
            "Baggage Management Agent",
            "Crew Management Agent",
            "Resolution Agent",
        ]
        assert state["passenger_output"]["recommended_alternative_flight"] == "AI-542"
        assert state["gate_output"]["conflict_detected"] is True
        assert state["gate_output"]["recommended_gate"] in {"G05", "G07", "G08"}
        assert state["baggage_output"]["reroute_count"] >= 2
        assert state["crew_output"]["conflicts_detected"] >= 1
        assert state["crew_output"]["requires_human_approval"] is True
        assert state["resolution_output"]["requires_human_approval"] is True
        assert len(state["resolution_output"]["prioritized_actions"]) >= 3


def test_groq_api_failure_uses_deterministic_fallback():
    svc = GroqService(api_key="fake-invalid-key")
    with patch("groq.Groq", side_effect=RuntimeError("API Timeout")):
        result, provider = svc.generate_structured_json(
            system_prompt="Return JSON",
            user_payload={"flight": "6E-412"},
            fallback_fn=lambda: {"status": "fallback-ok"},
            max_retries=1,
        )
    assert result == {"status": "fallback-ok"}
    assert provider == "deterministic-fallback"


def test_external_api_failure_fallbacks(app):
    with app.app_context():
        with patch("services.opensky_service.requests.get", side_effect=ConnectionError("offline")):
            tel = fetch_aircraft_telemetry("HYD", use_live=True)
            assert tel["data_source"] == "simulation"
            assert len(tel["aircraft"]) > 0

        with patch("services.weather_service.requests.get", side_effect=ConnectionError("offline")):
            weather = fetch_airport_weather("BOM", use_live=True)
            assert weather["data_source"] == "simulation"
            assert weather["airport_code"] == "BOM"

        with patch("services.aviation_service.requests.get", side_effect=ConnectionError("offline")):
            sched = fetch_flight_schedules("VTZ", use_live=True)
            assert sched["data_source"] == "simulation"
            assert len(sched["flights"]) > 0


def test_auth_rbac_disruption_approval_notifications_and_reports(client, app):
    # Unauthenticated API returns 401
    assert client.get("/api/dashboard/summary").status_code == 401

    # Register & login as operator -> admin route should forbid (403)
    reg = client.post(
        "/register",
        json={
            "username": "new_vtz_op",
            "email": "newop@aeronexus.in",
            "full_name": "New VTZ Operator",
            "password": "Password123",
            "assigned_airport": "VTZ",
        },
    )
    assert reg.status_code == 201
    assert login_as(client, "new_vtz_op", "Password123").status_code == 200
    assert client.get("/api/admin/users").status_code == 403

    # Login as admin
    client.get("/logout")
    assert login_as(client, "admin", "Admin@123").status_code == 200
    assert client.get("/api/admin/users").status_code == 200

    # Dashboard KPIs
    dash = client.get("/api/dashboard/summary?airport=HYD")
    assert dash.status_code == 200
    assert dash.get_json()["kpis"]["total_flights"] >= 6

    # Analyze disruption via API
    analyze = client.post(
        "/api/disruptions/analyze",
        json={
            "airport_code": "BOM",
            "flight_number": "AI-605",
            "disruption_type": "Weather",
            "delay_minutes": 120,
            "description": "Heavy monsoon Cat-II delay at BOM",
        },
    )
    assert analyze.status_code == 201
    payload = analyze.get_json()
    plan_id = payload["recovery_plan"]["id"]
    event_id = payload["event"]["id"]
    assert payload["recovery_plan"]["approval_status"] == "Pending"

    # Human approval applies changes
    approve = client.post(f"/api/disruptions/plans/{plan_id}/decision", json={"decision": "approve"})
    assert approve.status_code == 200
    assert approve.get_json()["recovery_plan"]["approval_status"] == "Approved"
    assert approve.get_json()["recovery_plan"]["execution_status"] == "Executed"

    # Passenger WhatsApp simulation + QR check-in
    notif = client.post(
        "/api/passengers/notify",
        json={"pnr": "PNR7X91A", "rebooked_flight": "AI-542"},
    )
    assert notif.status_code == 201
    notif_data = notif.get_json()["notifications"][0]
    assert notif_data["mode"] == "simulation"
    assert notif_data["qr_link"].startswith("/api/passengers/checkin/PNR7X91A")

    checkin = client.get(notif_data["qr_link"])
    assert checkin.status_code == 200
    assert checkin.get_json()["status"] == "Checked-In"

    # CSV and PDF report downloads
    csv_resp = client.get("/api/reports/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"AI-605" in csv_resp.data

    pdf_resp = client.get(f"/api/reports/{event_id}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content_type == "application/pdf"
    assert pdf_resp.data[:4] == b"%PDF"


def test_all_html_pages_render(client):
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200
    assert login_as(client, "admin", "Admin@123").status_code == 200
    for route in ("/", "/digital-twin", "/disruptions", "/passengers", "/reports", "/admin"):
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} failed with {resp.status_code}"
        assert b"Aero" in resp.data

