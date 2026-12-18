"""Passenger notification, rebooking, and QR check-in routes."""

from flask import Blueprint, current_app, jsonify, render_template, request

from database import db
from models.airport_models import Flight, Passenger
from models.notification import NotificationLog
from services.notification_service import notify_passenger
from utils.auth import get_current_user, login_required

passenger_bp = Blueprint("passengers", __name__)


@passenger_bp.route("/passengers")
@login_required
def passengers_page():
    """Render Passenger Support & WhatsApp Communication hub."""
    passengers = Passenger.query.order_by(Passenger.airport_code.asc(), Passenger.pnr.asc()).all()
    logs = NotificationLog.query.order_by(NotificationLog.created_at.desc()).limit(25).all()
    flights = Flight.query.order_by(Flight.flight_number.asc()).all()
    return render_template(
        "passengers.html",
        current_user=get_current_user(),
        passengers=[p.to_dict() for p in passengers],
        logs=[l.to_dict() for l in logs],
        flights=[f.to_dict() for f in flights],
    )


@passenger_bp.route("/api/passengers", methods=["GET"])
@login_required
def list_passengers_api():
    """Return passenger list and notification history."""
    airport = request.args.get("airport", "ALL").upper()
    query = Passenger.query
    if airport in current_app.config["SUPPORTED_AIRPORTS"]:
        query = query.filter_by(airport_code=airport)
    passengers = [p.to_dict() for p in query.all()]
    logs = [
        l.to_dict()
        for l in NotificationLog.query.order_by(NotificationLog.created_at.desc()).limit(40).all()
    ]
    return jsonify({"passengers": passengers, "notifications": logs})


@passenger_bp.route("/api/passengers/notify", methods=["POST"])
@login_required
def notify_passenger_api():
    """Send WhatsApp alert + QR check-in link for a passenger PNR or flight."""
    data = request.get_json(silent=True) or {}
    pnr = (data.get("pnr") or "").upper().strip()
    flight_number = (data.get("flight_number") or "").upper().strip()
    rebooked_flight = (data.get("rebooked_flight") or "").upper().strip() or None
    custom_message = (data.get("message") or "").strip() or None
    use_live = bool(data.get("use_live", False)) and not current_app.config["SIMULATION_MODE"]

    base_url = request.host_url.rstrip("/")
    created_logs = []

    if pnr:
        pax = Passenger.query.filter_by(pnr=pnr).first()
        if not pax:
            return jsonify({"error": f"Passenger PNR {pnr} not found."}), 404
        log = notify_passenger(
            pax,
            custom_message=custom_message,
            rebooked_flight=rebooked_flight,
            base_url=base_url,
            use_live=use_live,
        )
        created_logs.append(log.to_dict())
    elif flight_number:
        pax_list = Passenger.query.filter_by(flight_number=flight_number).all()
        if not pax_list:
            return jsonify({"error": f"No passengers found for flight {flight_number}."}), 404
        for pax in pax_list:
            log = notify_passenger(
                pax,
                custom_message=custom_message,
                rebooked_flight=rebooked_flight,
                base_url=base_url,
                use_live=use_live,
            )
            created_logs.append(log.to_dict())
    else:
        return jsonify({"error": "Provide either pnr or flight_number."}), 400

    return jsonify({"sent_count": len(created_logs), "notifications": created_logs}), 201


@passenger_bp.route("/api/passengers/checkin/<pnr>", methods=["GET", "POST"])
def qr_checkin_api(pnr: str):
    """Express QR Check-In confirmation endpoint."""
    pax = Passenger.query.filter_by(pnr=pnr.upper()).first()
    if not pax:
        return jsonify({"error": "PNR not found"}), 404

    token = request.args.get("token")
    if pax.checkin_token and token and token != pax.checkin_token:
        return jsonify({"error": "Invalid check-in token"}), 403

    pax.booking_status = "Checked-In"
    db.session.commit()
    return jsonify(
        {
            "status": "Checked-In",
            "pnr": pax.pnr,
            "passenger": pax.full_name,
            "active_flight": pax.rebooked_flight or pax.flight_number,
            "seat": pax.seat_number or "12A",
            "message": f"Express QR check-in complete for {pax.full_name} ({pax.pnr}).",
        }
    )
