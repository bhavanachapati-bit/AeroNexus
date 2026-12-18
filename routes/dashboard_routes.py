"""Main operational dashboard and Airport Digital Twin routes."""

from flask import Blueprint, current_app, jsonify, render_template, request

from models.airport_models import Baggage, CrewMember, Flight, Gate, Passenger
from models.disruption import AuditLog, DisruptionEvent, RecoveryPlan
from services.aviation_service import fetch_flight_schedules
from services.opensky_service import fetch_aircraft_telemetry
from services.weather_service import fetch_airport_weather
from utils.auth import get_current_user, login_required

dashboard_bp = Blueprint("dashboard", __name__)


def _build_dashboard_payload(airport_filter: str = "ALL", use_live: bool = False) -> dict:
    airport_filter = (airport_filter or "ALL").upper()
    airports_cfg = current_app.config["SUPPORTED_AIRPORTS"]

    flight_query = Flight.query
    gate_query = Gate.query
    crew_query = CrewMember.query
    pax_query = Passenger.query

    if airport_filter in airports_cfg:
        flight_query = flight_query.filter_by(airport_code=airport_filter)
        gate_query = gate_query.filter_by(airport_code=airport_filter)
        crew_query = crew_query.filter_by(airport_code=airport_filter)
        pax_query = pax_query.filter_by(airport_code=airport_filter)

    flights = flight_query.order_by(Flight.scheduled_departure.asc()).all()
    gates = gate_query.all()
    crew = crew_query.all()
    passengers = pax_query.all()

    total_flights = len(flights)
    on_time = sum(1 for f in flights if f.status == "On-Time")
    delayed = sum(1 for f in flights if f.status == "Delayed")
    cancelled = sum(1 for f in flights if f.status == "Cancelled")
    diverted = sum(1 for f in flights if f.status == "Diverted")

    disrupted_flight_nums = {
        f.flight_number for f in flights if f.status in {"Delayed", "Cancelled", "Diverted"}
    }
    affected_passengers = sum(
        f.passengers_count for f in flights if f.flight_number in disrupted_flight_nums
    )
    available_gates = sum(1 for g in gates if g.status == "Available")
    available_crew = sum(1 for c in crew if c.status == "Available" and c.is_legally_available())

    # Airport-wise breakdown
    airport_overview = []
    for code, meta in airports_cfg.items():
        ap_flights = Flight.query.filter_by(airport_code=code).all()
        ap_gates = Gate.query.filter_by(airport_code=code).all()
        ap_crew = CrewMember.query.filter_by(airport_code=code).all()
        weather = fetch_airport_weather(code, use_live=use_live)
        airport_overview.append(
            {
                "code": code,
                "name": meta["name"],
                "city": meta["city"],
                "total_flights": len(ap_flights),
                "delayed_or_disrupted": sum(1 for f in ap_flights if f.status != "On-Time"),
                "available_gates": sum(1 for g in ap_gates if g.status == "Available"),
                "total_gates": len(ap_gates),
                "available_crew": sum(1 for c in ap_crew if c.status == "Available"),
                "weather": weather,
            }
        )

    recent_activities = [
        log.to_dict()
        for log in AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()
    ]
    recent_plans = [
        p.to_dict()
        for p in RecoveryPlan.query.order_by(RecoveryPlan.created_at.desc()).limit(4).all()
    ]
    active_disruptions = [
        d.to_dict()
        for d in DisruptionEvent.query.order_by(DisruptionEvent.created_at.desc()).limit(5).all()
    ]

    return {
        "airport_filter": airport_filter,
        "simulation_mode": current_app.config["SIMULATION_MODE"] and not use_live,
        "kpis": {
            "total_flights": total_flights,
            "on_time_flights": on_time,
            "delayed_flights": delayed,
            "cancelled_flights": cancelled,
            "diverted_flights": diverted,
            "affected_passengers": affected_passengers,
            "manifest_passengers_tracked": len(passengers),
            "available_gates": available_gates,
            "total_gates": len(gates),
            "available_crew": available_crew,
            "total_crew": len(crew),
        },
        "flights": [f.to_dict() for f in flights],
        "airport_overview": airport_overview,
        "recent_activities": recent_activities,
        "ai_recommendations": recent_plans,
        "active_disruptions": active_disruptions,
    }


@dashboard_bp.route("/")
@login_required
def index():
    """Render main AeroNexus Operations Control Center dashboard."""
    airport = request.args.get("airport", "ALL").upper()
    summary = _build_dashboard_payload(airport_filter=airport)
    return render_template(
        "dashboard.html",
        current_user=get_current_user(),
        summary=summary,
        airports=current_app.config["SUPPORTED_AIRPORTS"],
    )


@dashboard_bp.route("/digital-twin")
@login_required
def digital_twin_page():
    """Render multi-airport Digital Twin explorer page."""
    airport = request.args.get("airport", "HYD").upper()
    if airport not in current_app.config["SUPPORTED_AIRPORTS"]:
        airport = "HYD"
    return render_template(
        "digital_twin.html",
        current_user=get_current_user(),
        selected_airport=airport,
        airports=current_app.config["SUPPORTED_AIRPORTS"],
    )


@dashboard_bp.route("/api/dashboard/summary")
@login_required
def dashboard_summary_api():
    """Return real-time operational KPIs, flights, weather, and AI recommendations."""
    airport = request.args.get("airport", "ALL").upper()
    use_live = request.args.get("live", "false").lower() == "true"
    return jsonify(_build_dashboard_payload(airport_filter=airport, use_live=use_live))


@dashboard_bp.route("/api/digital-twin")
@login_required
def digital_twin_api():
    """Return full Digital Twin operational slice for an airport."""
    airport = request.args.get("airport", "HYD").upper()
    use_live = request.args.get("live", "false").lower() == "true"
    if airport not in current_app.config["SUPPORTED_AIRPORTS"]:
        return jsonify({"error": f"Unsupported airport: {airport}"}), 400

    schedules = fetch_flight_schedules(airport, use_live=use_live)
    telemetry = fetch_aircraft_telemetry(airport, use_live=use_live)
    weather = fetch_airport_weather(airport, use_live=use_live)

    passengers = [p.to_dict() for p in Passenger.query.filter_by(airport_code=airport).all()]
    gates = [g.to_dict() for g in Gate.query.filter_by(airport_code=airport).all()]
    baggage = [b.to_dict() for b in Baggage.query.filter_by(airport_code=airport).all()]
    crew = [c.to_dict() for c in CrewMember.query.filter_by(airport_code=airport).all()]

    return jsonify(
        {
            "airport": current_app.config["SUPPORTED_AIRPORTS"][airport],
            "data_mode": "live_api" if use_live else "simulation",
            "flights": schedules["flights"],
            "flights_source": schedules["data_source"],
            "weather": weather,
            "telemetry": telemetry,
            "passengers": passengers,
            "gates": gates,
            "baggage": baggage,
            "crew": crew,
        }
    )
