"""Passenger notification and QR code check-in assistance service."""

import uuid
from pathlib import Path

import qrcode
from flask import current_app

from database import db
from models.airport_models import Passenger
from models.notification import NotificationLog
from services.whatsapp_service import send_whatsapp_message


def generate_checkin_qr(pnr: str, checkin_url: str, output_dir: Path | None = None) -> str:
    """Generate a PNG QR code for passenger express check-in and return relative static path."""
    target_dir = output_dir or Path(current_app.config["GENERATED_QR_DIR"])
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"qr_{pnr.upper()}.png"
    file_path = target_dir / filename

    qr = qrcode.QRCode(version=1, box_size=8, border=3)
    qr.add_data(checkin_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0a1628", back_color="#ffffff")
    img.save(file_path)
    return f"/static/images/qr/{filename}"


def notify_passenger(
    passenger: Passenger,
    custom_message: str | None = None,
    rebooked_flight: str | None = None,
    base_url: str = "",
    use_live: bool = False,
) -> NotificationLog:
    """Generate check-in QR code, send WhatsApp alert, and log notification history."""
    if not passenger.checkin_token:
        passenger.checkin_token = uuid.uuid4().hex[:12].upper()

    if rebooked_flight:
        passenger.rebooked_flight = rebooked_flight
        passenger.booking_status = "Rebooked"

    checkin_path = f"/api/passengers/checkin/{passenger.pnr}?token={passenger.checkin_token}"
    full_checkin_url = f"{base_url.rstrip('/')}{checkin_path}" if base_url else checkin_path

    qr_url = generate_checkin_qr(passenger.pnr, full_checkin_url)
    passenger.qr_code_path = qr_url

    target_flight = passenger.rebooked_flight or passenger.flight_number
    if custom_message:
        body = custom_message
    else:
        body = (
            f"AeroNexus Operations Alert: Dear {passenger.full_name} (PNR {passenger.pnr}), "
            f"your flight {passenger.flight_number} ({passenger.origin}->{passenger.destination}) "
            f"has a schedule update. Assigned flight: {target_flight}. "
            f"Express Check-In QR Link: {full_checkin_url}"
        )

    template_name = current_app.config.get("WHATSAPP_TEMPLATE_NAME", "flight_disruption_update")
    delivery = send_whatsapp_message(
        phone=passenger.phone,
        message_body=body,
        template_name=template_name,
        template_params=[
            passenger.full_name,
            passenger.pnr,
            passenger.flight_number,
            target_flight,
        ],
        use_live=use_live,
    )

    log = NotificationLog(
        passenger_pnr=passenger.pnr,
        passenger_name=passenger.full_name,
        flight_number=passenger.flight_number,
        phone=passenger.phone,
        channel="WhatsApp",
        template_name=template_name,
        message_body=body if delivery["mode"] == "live_api" else f"[SIMULATED] {body}",
        qr_link=checkin_path,
        qr_image_url=qr_url,
        status=delivery["status"],
        mode=delivery["mode"],
        provider_message_id=delivery["provider_message_id"],
    )
    db.session.add(log)
    db.session.commit()
    return log
