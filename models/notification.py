"""Passenger notification log model."""

from datetime import datetime, timezone

from database import db


class NotificationLog(db.Model):
    """Tracks passenger WhatsApp / check-in QR alerts."""

    __tablename__ = "notification_logs"

    id = db.Column(db.Integer, primary_key=True)
    passenger_pnr = db.Column(db.String(16), nullable=False, index=True)
    passenger_name = db.Column(db.String(120), nullable=False)
    flight_number = db.Column(db.String(16), nullable=False, index=True)
    phone = db.Column(db.String(32), nullable=False)
    channel = db.Column(db.String(24), nullable=False, default="WhatsApp")
    template_name = db.Column(db.String(64), nullable=False)
    message_body = db.Column(db.Text, nullable=False)
    qr_link = db.Column(db.String(256), nullable=True)
    qr_image_url = db.Column(db.String(256), nullable=True)
    status = db.Column(db.String(24), nullable=False, default="Simulated")
    mode = db.Column(db.String(24), nullable=False, default="simulation")
    provider_message_id = db.Column(db.String(128), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "passenger_pnr": self.passenger_pnr,
            "passenger_name": self.passenger_name,
            "flight_number": self.flight_number,
            "phone": self.phone,
            "channel": self.channel,
            "template_name": self.template_name,
            "message_body": self.message_body,
            "qr_link": self.qr_link,
            "qr_image_url": self.qr_image_url,
            "status": self.status,
            "mode": self.mode,
            "provider_message_id": self.provider_message_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
