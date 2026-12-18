"""Airport digital twin ORM models."""

from datetime import datetime, timezone

from database import db


class Flight(db.Model):
    """Flight schedule and live operational status."""

    __tablename__ = "flights"

    id = db.Column(db.Integer, primary_key=True)
    flight_number = db.Column(db.String(16), unique=True, nullable=False, index=True)
    airline = db.Column(db.String(64), nullable=False)
    origin = db.Column(db.String(8), nullable=False)
    destination = db.Column(db.String(8), nullable=False)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    aircraft_type = db.Column(db.String(32), nullable=False, default="A320neo")
    aircraft_size = db.Column(db.String(16), nullable=False, default="Narrowbody")
    status = db.Column(db.String(24), nullable=False, default="On-Time")
    scheduled_departure = db.Column(db.String(16), nullable=False)
    estimated_departure = db.Column(db.String(16), nullable=False)
    scheduled_arrival = db.Column(db.String(16), nullable=False)
    estimated_arrival = db.Column(db.String(16), nullable=False)
    delay_minutes = db.Column(db.Integer, nullable=False, default=0)
    gate_code = db.Column(db.String(16), nullable=True)
    passengers_count = db.Column(db.Integer, nullable=False, default=150)
    data_source = db.Column(db.String(24), nullable=False, default="simulation")
    updated_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "flight_number": self.flight_number,
            "airline": self.airline,
            "origin": self.origin,
            "destination": self.destination,
            "airport_code": self.airport_code,
            "aircraft_type": self.aircraft_type,
            "aircraft_size": self.aircraft_size,
            "status": self.status,
            "scheduled_departure": self.scheduled_departure,
            "estimated_departure": self.estimated_departure,
            "scheduled_arrival": self.scheduled_arrival,
            "estimated_arrival": self.estimated_arrival,
            "delay_minutes": self.delay_minutes,
            "gate_code": self.gate_code,
            "passengers_count": self.passengers_count,
            "data_source": self.data_source,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Passenger(db.Model):
    """Passenger manifest, connection, and rebooking status."""

    __tablename__ = "passengers"

    id = db.Column(db.Integer, primary_key=True)
    pnr = db.Column(db.String(16), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(32), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    flight_number = db.Column(db.String(16), nullable=False, index=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    origin = db.Column(db.String(8), nullable=False)
    destination = db.Column(db.String(8), nullable=False)
    connection_flight = db.Column(db.String(16), nullable=True)
    connection_time_minutes = db.Column(db.Integer, nullable=True)
    priority_tier = db.Column(db.String(24), nullable=False, default="Standard")
    booking_status = db.Column(db.String(32), nullable=False, default="Confirmed")
    rebooked_flight = db.Column(db.String(16), nullable=True)
    seat_number = db.Column(db.String(8), nullable=True)
    checkin_token = db.Column(db.String(64), nullable=True)
    qr_code_path = db.Column(db.String(256), nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pnr": self.pnr,
            "full_name": self.full_name,
            "phone": self.phone,
            "email": self.email,
            "flight_number": self.flight_number,
            "airport_code": self.airport_code,
            "origin": self.origin,
            "destination": self.destination,
            "connection_flight": self.connection_flight,
            "connection_time_minutes": self.connection_time_minutes,
            "priority_tier": self.priority_tier,
            "booking_status": self.booking_status,
            "rebooked_flight": self.rebooked_flight,
            "seat_number": self.seat_number,
            "checkin_token": self.checkin_token,
            "qr_code_path": self.qr_code_path,
        }


class Gate(db.Model):
    """Airport terminal gate resource and turnaround schedule."""

    __tablename__ = "gates"

    id = db.Column(db.Integer, primary_key=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    gate_code = db.Column(db.String(16), nullable=False)
    terminal = db.Column(db.String(16), nullable=False, default="T1")
    status = db.Column(db.String(24), nullable=False, default="Available")
    aircraft_size = db.Column(db.String(16), nullable=False, default="All")
    current_flight = db.Column(db.String(16), nullable=True)
    next_flight = db.Column(db.String(16), nullable=True)
    occupied_until = db.Column(db.String(16), nullable=True)
    next_scheduled_time = db.Column(db.String(16), nullable=True)
    turnaround_minutes = db.Column(db.Integer, nullable=False, default=45)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint("airport_code", "gate_code", name="uq_airport_gate"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "airport_code": self.airport_code,
            "gate_code": self.gate_code,
            "terminal": self.terminal,
            "status": self.status,
            "aircraft_size": self.aircraft_size,
            "current_flight": self.current_flight,
            "next_flight": self.next_flight,
            "occupied_until": self.occupied_until,
            "next_scheduled_time": self.next_scheduled_time,
            "turnaround_minutes": self.turnaround_minutes,
        }


class Baggage(db.Model):
    """Checked and transfer baggage tracking record."""

    __tablename__ = "baggage"

    id = db.Column(db.Integer, primary_key=True)
    bag_tag = db.Column(db.String(24), unique=True, nullable=False, index=True)
    passenger_pnr = db.Column(db.String(16), nullable=False, index=True)
    flight_number = db.Column(db.String(16), nullable=False, index=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    destination = db.Column(db.String(8), nullable=False)
    bag_type = db.Column(db.String(16), nullable=False, default="Origin")
    priority = db.Column(db.String(16), nullable=False, default="Normal")
    weight_kg = db.Column(db.Float, nullable=False, default=18.5)
    status = db.Column(db.String(32), nullable=False, default="Loaded")
    reroute_flight = db.Column(db.String(16), nullable=True)
    notes = db.Column(db.String(256), nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "bag_tag": self.bag_tag,
            "passenger_pnr": self.passenger_pnr,
            "flight_number": self.flight_number,
            "airport_code": self.airport_code,
            "destination": self.destination,
            "bag_type": self.bag_type,
            "priority": self.priority,
            "weight_kg": self.weight_kg,
            "status": self.status,
            "reroute_flight": self.reroute_flight,
            "notes": self.notes,
        }


class CrewMember(db.Model):
    """Flight and cabin crew duty-time and qualification record."""

    __tablename__ = "crew_members"

    id = db.Column(db.Integer, primary_key=True)
    crew_code = db.Column(db.String(16), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(32), nullable=False)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    assigned_flight = db.Column(db.String(16), nullable=True, index=True)
    aircraft_qualification = db.Column(db.String(32), nullable=False, default="A320neo")
    duty_hours_used = db.Column(db.Float, nullable=False, default=4.0)
    max_duty_hours = db.Column(db.Float, nullable=False, default=10.0)
    rest_hours_completed = db.Column(db.Float, nullable=False, default=14.0)
    min_rest_hours = db.Column(db.Float, nullable=False, default=12.0)
    status = db.Column(db.String(24), nullable=False, default="Available")
    updated_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def remaining_duty_hours(self) -> float:
        return round(max(0.0, self.max_duty_hours - self.duty_hours_used), 2)

    def is_legally_available(self, additional_hours: float = 2.0) -> bool:
        return (
            self.rest_hours_completed >= self.min_rest_hours
            and (self.duty_hours_used + additional_hours) <= self.max_duty_hours
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "crew_code": self.crew_code,
            "full_name": self.full_name,
            "role": self.role,
            "airport_code": self.airport_code,
            "assigned_flight": self.assigned_flight,
            "aircraft_qualification": self.aircraft_qualification,
            "duty_hours_used": self.duty_hours_used,
            "max_duty_hours": self.max_duty_hours,
            "remaining_duty_hours": self.remaining_duty_hours(),
            "rest_hours_completed": self.rest_hours_completed,
            "min_rest_hours": self.min_rest_hours,
            "status": self.status,
            "legally_available": self.is_legally_available(),
        }


class WeatherReport(db.Model):
    """Airport weather observations."""

    __tablename__ = "weather_reports"

    id = db.Column(db.Integer, primary_key=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    condition = db.Column(db.String(64), nullable=False)
    temperature_c = db.Column(db.Float, nullable=False)
    wind_speed_kts = db.Column(db.Float, nullable=False)
    visibility_km = db.Column(db.Float, nullable=False)
    severity = db.Column(db.String(16), nullable=False, default="Low")
    advisory = db.Column(db.String(256), nullable=True)
    data_source = db.Column(db.String(24), nullable=False, default="simulation")
    observed_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "airport_code": self.airport_code,
            "condition": self.condition,
            "temperature_c": self.temperature_c,
            "wind_speed_kts": self.wind_speed_kts,
            "visibility_km": self.visibility_km,
            "severity": self.severity,
            "advisory": self.advisory,
            "data_source": self.data_source,
            "observed_at": self.observed_at.isoformat() if self.observed_at else None,
        }


class TelemetrySnapshot(db.Model):
    """Aircraft ADS-B / OpenSky telemetry snapshot."""

    __tablename__ = "telemetry_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    callsign = db.Column(db.String(16), nullable=False, index=True)
    flight_number = db.Column(db.String(16), nullable=False, index=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    icao24 = db.Column(db.String(16), nullable=False)
    altitude_ft = db.Column(db.Integer, nullable=False)
    velocity_kts = db.Column(db.Integer, nullable=False)
    heading = db.Column(db.Integer, nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    phase = db.Column(db.String(24), nullable=False)
    data_source = db.Column(db.String(24), nullable=False, default="simulation")
    captured_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "callsign": self.callsign,
            "flight_number": self.flight_number,
            "airport_code": self.airport_code,
            "icao24": self.icao24,
            "altitude_ft": self.altitude_ft,
            "velocity_kts": self.velocity_kts,
            "heading": self.heading,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "phase": self.phase,
            "data_source": self.data_source,
            "captured_at": self.captured_at.isoformat() if self.captured_at else None,
        }
