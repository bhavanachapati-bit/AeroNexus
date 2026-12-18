"""Realistic digital twin seed data for HYD, BOM, and VTZ airports."""

import json
import uuid
from datetime import datetime, timezone

from database import db
from models.airport_models import (
    Baggage,
    CrewMember,
    Flight,
    Gate,
    Passenger,
    TelemetrySnapshot,
    WeatherReport,
)
from models.disruption import AuditLog, DisruptionEvent, RecoveryPlan
from models.notification import NotificationLog
from models.user import User


def seed_database(force: bool = False) -> dict:
    """Populate database with realistic sample data if empty (or when forced)."""
    if not force and Flight.query.first() is not None:
        return {"seeded": False, "reason": "Database already contains operational data."}

    if force:
        for model in (
            NotificationLog,
            RecoveryPlan,
            DisruptionEvent,
            AuditLog,
            TelemetrySnapshot,
            WeatherReport,
            CrewMember,
            Baggage,
            Gate,
            Passenger,
            Flight,
            User,
        ):
            db.session.query(model).delete()
        db.session.commit()

    # 1. Users (admin + station operators)
    users_spec = [
        ("admin", "admin@aeronexus.in", "Aarav Sharma (OCC Director)", "Admin@123", "admin", "ALL"),
        ("hyd_ops", "hyd.ops@aeronexus.in", "Priya Reddy (HYD Duty Manager)", "Ops@123", "operator", "HYD"),
        ("bom_ops", "bom.ops@aeronexus.in", "Rohan Kulkarni (BOM Duty Manager)", "Ops@123", "operator", "BOM"),
        ("vtz_ops", "vtz.ops@aeronexus.in", "Ananya Rao (VTZ Duty Manager)", "Ops@123", "operator", "VTZ"),
    ]
    for username, email, full_name, pwd, role, airport in users_spec:
        u = User(
            username=username,
            email=email,
            full_name=full_name,
            role=role,
            assigned_airport=airport,
        )
        u.set_password(pwd)
        db.session.add(u)

    # 2. Flights across HYD, BOM, VTZ
    flights_data = [
        # HYD
        ("6E-412", "IndiGo", "HYD", "DEL", "HYD", "A320neo", "Narrowbody", "Delayed", "08:30", "10:05", "10:45", "12:20", 95, "G04", 174),
        ("AI-542", "Air India", "HYD", "DEL", "HYD", "A321neo", "Narrowbody", "On-Time", "11:15", "11:15", "13:30", "13:30", 0, "G02", 142),
        ("UK-876", "Air India Express", "HYD", "BOM", "HYD", "B737-800", "Narrowbody", "On-Time", "09:40", "09:40", "11:05", "11:05", 0, "G01", 156),
        ("SG-214", "SpiceJet", "HYD", "BLR", "HYD", "B737 MAX", "Narrowbody", "Cancelled", "09:00", "09:00", "10:15", "10:15", 180, "G05", 138),
        ("6E-631", "IndiGo", "HYD", "BLR", "HYD", "A320neo", "Narrowbody", "On-Time", "11:30", "11:30", "12:45", "12:45", 0, "G06", 120),
        ("AI-840", "Air India", "HYD", "MAA", "HYD", "A320neo", "Narrowbody", "On-Time", "10:20", "10:20", "11:35", "11:35", 0, "G03", 132),
        # BOM
        ("AI-605", "Air India", "BOM", "HYD", "BOM", "B787-8", "Widebody", "Delayed", "07:45", "09:45", "09:15", "11:15", 120, "B12", 224),
        ("6E-519", "IndiGo", "BOM", "HYD", "BOM", "A321neo", "Narrowbody", "On-Time", "10:40", "10:40", "12:05", "12:05", 0, "B04", 160),
        ("UK-954", "Air India", "BOM", "DEL", "BOM", "A320neo", "Narrowbody", "Diverted", "08:10", "09:55", "10:25", "12:10", 105, "B08", 168),
        ("6E-188", "IndiGo", "BOM", "DEL", "BOM", "A320neo", "Narrowbody", "On-Time", "11:20", "11:20", "13:35", "13:35", 0, "B02", 148),
        ("SG-309", "SpiceJet", "BOM", "VTZ", "BOM", "B737-800", "Narrowbody", "On-Time", "10:00", "10:00", "11:55", "11:55", 0, "B06", 144),
        ("QP-112", "Akasa Air", "BOM", "BLR", "BOM", "B737 MAX", "Narrowbody", "On-Time", "09:25", "09:25", "11:00", "11:00", 0, "B10", 152),
        # VTZ
        ("6E-723", "IndiGo", "VTZ", "HYD", "VTZ", "A320neo", "Narrowbody", "Delayed", "08:50", "09:55", "10:05", "11:10", 65, "V02", 162),
        ("AI-952", "Air India", "VTZ", "HYD", "VTZ", "A320neo", "Narrowbody", "On-Time", "11:10", "11:10", "12:25", "12:25", 0, "V01", 118),
        ("SG-441", "SpiceJet", "VTZ", "BLR", "VTZ", "Q400", "Narrowbody", "On-Time", "09:30", "09:30", "11:15", "11:15", 0, "V03", 72),
        ("6E-809", "IndiGo", "VTZ", "BOM", "VTZ", "A320neo", "Narrowbody", "Cancelled", "08:00", "08:00", "10:05", "10:05", 180, "V04", 154),
        ("AI-672", "Air India", "VTZ", "BOM", "VTZ", "A320neo", "Narrowbody", "On-Time", "11:45", "11:45", "13:50", "13:50", 0, "V05", 110),
    ]
    for f in flights_data:
        db.session.add(
            Flight(
                flight_number=f[0],
                airline=f[1],
                origin=f[2],
                destination=f[3],
                airport_code=f[4],
                aircraft_type=f[5],
                aircraft_size=f[6],
                status=f[7],
                scheduled_departure=f[8],
                estimated_departure=f[9],
                scheduled_arrival=f[10],
                estimated_arrival=f[11],
                delay_minutes=f[12],
                gate_code=f[13],
                passengers_count=f[14],
                data_source="simulation",
            )
        )

    # 3. Gates
    gates_data = [
        # HYD
        ("HYD", "G01", "T1", "Occupied", "All", "UK-876", "AI-840", "10:00", "11:00", 45),
        ("HYD", "G02", "T1", "Occupied", "All", "AI-542", None, "11:30", None, 45),
        ("HYD", "G03", "T1", "Occupied", "Narrowbody", "AI-840", None, "10:35", None, 45),
        ("HYD", "G04", "T1", "Conflict", "Narrowbody", "6E-412", "UK-890", "10:20", "10:30", 45),
        ("HYD", "G05", "T1", "Available", "Narrowbody", None, None, None, None, 45),
        ("HYD", "G06", "T1", "Occupied", "Narrowbody", "6E-631", None, "11:45", None, 45),
        ("HYD", "G07", "T1", "Available", "All", None, None, None, None, 45),
        ("HYD", "G08", "T1", "Available", "Narrowbody", None, None, None, None, 45),
        # BOM
        ("BOM", "B02", "T2", "Occupied", "Narrowbody", "6E-188", None, "11:35", None, 45),
        ("BOM", "B04", "T2", "Occupied", "Narrowbody", "6E-519", None, "10:55", None, 45),
        ("BOM", "B06", "T1", "Occupied", "Narrowbody", "SG-309", None, "10:15", None, 45),
        ("BOM", "B08", "T2", "Conflict", "All", "UK-954", "AI-688", "10:10", "10:25", 50),
        ("BOM", "B10", "T1", "Occupied", "Narrowbody", "QP-112", None, "09:40", None, 45),
        ("BOM", "B12", "T2", "Conflict", "Widebody", "AI-605", "AI-101", "10:05", "10:20", 60),
        ("BOM", "B14", "T2", "Available", "Widebody", None, None, None, None, 60),
        ("BOM", "B16", "T2", "Available", "All", None, None, None, None, 45),
        # VTZ
        ("VTZ", "V01", "T1", "Occupied", "Narrowbody", "AI-952", None, "11:25", None, 45),
        ("VTZ", "V02", "T1", "Conflict", "Narrowbody", "6E-723", "SG-490", "10:10", "10:20", 45),
        ("VTZ", "V03", "T1", "Occupied", "Narrowbody", "SG-441", None, "09:45", None, 40),
        ("VTZ", "V04", "T1", "Available", "Narrowbody", None, None, None, None, 45),
        ("VTZ", "V05", "T1", "Occupied", "Narrowbody", "AI-672", None, "12:00", None, 45),
        ("VTZ", "V06", "T1", "Available", "All", None, None, None, None, 45),
    ]
    for g in gates_data:
        db.session.add(
            Gate(
                airport_code=g[0],
                gate_code=g[1],
                terminal=g[2],
                status=g[3],
                aircraft_size=g[4],
                current_flight=g[5],
                next_flight=g[6],
                occupied_until=g[7],
                next_scheduled_time=g[8],
                turnaround_minutes=g[9],
            )
        )

    # 4. Passengers
    passengers_data = [
        ("PNR7X91A", "Vikramaditya Nair", "+919849011223", "vikram.nair@example.in", "6E-412", "HYD", "HYD", "DEL", "AI-161", 40, "VIP", "Rebooking Required", None, "02A"),
        ("PNR7X92B", "Meenakshi Iyer", "+919849044556", "meenakshi.iyer@example.in", "6E-412", "HYD", "HYD", "DEL", None, None, "Medical", "Rebooking Required", None, "04C"),
        ("PNR7X93C", "Karthikeya Varma", "+919849077889", "karthik.varma@example.in", "6E-412", "HYD", "HYD", "DEL", "UK-017", 55, "Connecting", "Rebooking Required", None, "11F"),
        ("PNR7X94D", "Suhana Begum", "+919849099001", "suhana.b@example.in", "SG-214", "HYD", "HYD", "BLR", "6E-912", 45, "Elderly", "Rebooking Required", None, "06A"),
        ("PNR7X95E", "Arjun Deshmukh", "+919849022334", "arjun.d@example.in", "SG-214", "HYD", "HYD", "BLR", None, None, "Standard", "Rebooking Required", None, "18D"),
        ("PNR8M11F", "Siddharth Malhotra", "+919820111222", "siddharth.m@example.in", "AI-605", "BOM", "BOM", "HYD", "6E-771", 35, "Connecting", "Rebooking Required", None, "03A"),
        ("PNR8M12G", "Kavita Joshi", "+919820333444", "kavita.j@example.in", "AI-605", "BOM", "BOM", "HYD", None, None, "VIP", "Rebooking Required", None, "01F"),
        ("PNR8M13H", "Nikhil Kamath", "+919820555666", "nikhil.k@example.in", "UK-954", "BOM", "BOM", "DEL", "AI-127", 50, "Connecting", "Rebooking Required", None, "09B"),
        ("PNR9V21J", "Lakshmi Narayana", "+919866123456", "lakshmi.n@example.in", "6E-723", "VTZ", "VTZ", "HYD", "AI-542", 30, "Connecting", "Rebooking Required", None, "05A"),
        ("PNR9V22K", "Divya Sree", "+919866654321", "divya.s@example.in", "6E-809", "VTZ", "VTZ", "BOM", None, None, "Elderly", "Rebooking Required", None, "07C"),
        ("PNR9V23L", "Pranav Teja", "+919866987654", "pranav.t@example.in", "AI-952", "VTZ", "VTZ", "HYD", None, None, "Standard", "Confirmed", None, "14B"),
    ]
    for p in passengers_data:
        db.session.add(
            Passenger(
                pnr=p[0],
                full_name=p[1],
                phone=p[2],
                email=p[3],
                flight_number=p[4],
                airport_code=p[5],
                origin=p[6],
                destination=p[7],
                connection_flight=p[8],
                connection_time_minutes=p[9],
                priority_tier=p[10],
                booking_status=p[11],
                rebooked_flight=p[12],
                seat_number=p[13],
                checkin_token=uuid.uuid4().hex[:12].upper(),
            )
        )

    # 5. Baggage
    baggage_data = [
        ("BAG-HYD-1001", "PNR7X91A", "6E-412", "HYD", "DEL", "Transfer", "High", 22.0, "Reroute Required", None, "Tight intl connection AI-161"),
        ("BAG-HYD-1002", "PNR7X92B", "6E-412", "HYD", "DEL", "Origin", "High", 19.5, "Hold", None, "Medical priority passenger"),
        ("BAG-HYD-1003", "PNR7X93C", "6E-412", "HYD", "DEL", "Transfer", "High", 20.0, "Reroute Required", None, "Transfer to UK-017"),
        ("BAG-HYD-1004", "PNR7X94D", "SG-214", "HYD", "BLR", "Transfer", "High", 17.5, "Offloaded", None, "Flight cancelled - transfer to 6E-631"),
        ("BAG-HYD-1005", "PNR7X95E", "SG-214", "HYD", "BLR", "Origin", "Normal", 16.0, "Offloaded", None, "Flight cancelled"),
        ("BAG-BOM-2001", "PNR8M11F", "AI-605", "BOM", "HYD", "Transfer", "High", 23.0, "Reroute Required", None, "Transfer to 6E-771 at risk"),
        ("BAG-BOM-2002", "PNR8M12G", "AI-605", "BOM", "HYD", "Origin", "High", 21.0, "Hold", None, "VIP Priority"),
        ("BAG-BOM-2003", "PNR8M13H", "UK-954", "BOM", "DEL", "Transfer", "High", 24.5, "Reroute Required", None, "Diverted flight baggage recovery"),
        ("BAG-VTZ-3001", "PNR9V21J", "6E-723", "VTZ", "HYD", "Transfer", "High", 18.0, "Reroute Required", None, "Tight connection AI-542"),
        ("BAG-VTZ-3002", "PNR9V22K", "6E-809", "VTZ", "BOM", "Origin", "Normal", 19.0, "Offloaded", None, "Flight cancelled - move to AI-672"),
    ]
    for b in baggage_data:
        db.session.add(
            Baggage(
                bag_tag=b[0],
                passenger_pnr=b[1],
                flight_number=b[2],
                airport_code=b[3],
                destination=b[4],
                bag_type=b[5],
                priority=b[6],
                weight_kg=b[7],
                status=b[8],
                reroute_flight=b[9],
                notes=b[10],
            )
        )

    # 6. Crew Members
    crew_data = [
        # HYD (includes near-FDTL captain + legally available standby crew)
        ("CRW-HYD-01", "Capt. Rajesh Khanna", "Captain", "HYD", "6E-412", "A320neo", 9.1, 10.0, 14.0, 12.0, "Conflict"),
        ("CRW-HYD-02", "FO Neha Kapoor", "First Officer", "HYD", "6E-412", "A320neo", 6.5, 10.0, 14.0, 12.0, "Assigned"),
        ("CRW-HYD-03", "Capt. Suresh Babu", "Captain", "HYD", None, "A320neo", 2.0, 10.0, 16.0, 12.0, "Available"),
        ("CRW-HYD-04", "FO Aditya Menon", "First Officer", "HYD", None, "A320neo", 1.5, 10.0, 15.0, 12.0, "Available"),
        ("CRW-HYD-05", "CC Pallavi Rao", "Cabin Lead", "HYD", None, "A320neo", 3.0, 10.0, 14.0, 12.0, "Available"),
        ("CRW-HYD-06", "Capt. Vivek Oberoi", "Captain", "HYD", "SG-214", "B737 MAX", 8.8, 10.0, 10.5, 12.0, "Rest Required"),
        # BOM
        ("CRW-BOM-01", "Capt. Farhan Akhtar", "Captain", "BOM", "AI-605", "B787-8", 8.9, 10.0, 13.0, 12.0, "Conflict"),
        ("CRW-BOM-02", "Capt. Meera Deshpande", "Captain", "BOM", None, "B787-8", 1.0, 10.0, 18.0, 12.0, "Available"),
        ("CRW-BOM-03", "Capt. Devendra Patil", "Captain", "BOM", "UK-954", "A320neo", 9.4, 10.0, 12.5, 12.0, "Conflict"),
        ("CRW-BOM-04", "Capt. Shreya Ghoshal", "Captain", "BOM", None, "A320neo", 2.5, 10.0, 16.0, 12.0, "Available"),
        ("CRW-BOM-05", "FO Kunal Verma", "First Officer", "BOM", None, "B787-8", 2.0, 10.0, 15.0, 12.0, "Available"),
        # VTZ
        ("CRW-VTZ-01", "Capt. Srinivas Rao", "Captain", "VTZ", "6E-723", "A320neo", 8.7, 10.0, 12.5, 12.0, "Conflict"),
        ("CRW-VTZ-02", "Capt. Harika Devi", "Captain", "VTZ", None, "A320neo", 1.5, 10.0, 17.0, 12.0, "Available"),
        ("CRW-VTZ-03", "FO Sai Kiran", "First Officer", "VTZ", None, "A320neo", 2.0, 10.0, 15.0, 12.0, "Available"),
    ]
    for c in crew_data:
        db.session.add(
            CrewMember(
                crew_code=c[0],
                full_name=c[1],
                role=c[2],
                airport_code=c[3],
                assigned_flight=c[4],
                aircraft_qualification=c[5],
                duty_hours_used=c[6],
                max_duty_hours=c[7],
                rest_hours_completed=c[8],
                min_rest_hours=c[9],
                status=c[10],
            )
        )

    # 7. Weather Reports
    weather_data = [
        ("HYD", "Thunderstorm Squall", 27.4, 24.0, 3.2, "High", "Crosswind gusts on RWY 09L/27R; arrival spacing +15 min."),
        ("BOM", "Heavy Monsoon Rain", 26.1, 28.5, 2.4, "Severe", "Low visibility Cat-II procedures active; holding delays expected."),
        ("VTZ", "Coastal Mist & Moderate Wind", 29.0, 14.0, 6.5, "Moderate", "Minor coastal wind shear advisory below 1500 ft."),
    ]
    for w in weather_data:
        db.session.add(
            WeatherReport(
                airport_code=w[0],
                condition=w[1],
                temperature_c=w[2],
                wind_speed_kts=w[3],
                visibility_km=w[4],
                severity=w[5],
                advisory=w[6],
                data_source="simulation",
            )
        )

    # 8. Telemetry Snapshots
    telemetry_data = [
        ("IGO412", "6E-412", "HYD", "800a12", 11200, 265, 272, 17.31, 78.56, "Holding"),
        ("AIC542", "AI-542", "HYD", "800b44", 0, 0, 90, 17.24, 78.43, "Ground"),
        ("AIC605", "AI-605", "BOM", "800c91", 8400, 240, 145, 19.16, 72.79, "Holding"),
        ("VTI954", "UK-954", "BOM", "800d55", 14500, 310, 315, 19.42, 72.91, "Approach"),
        ("IGO723", "6E-723", "VTZ", "800e20", 4200, 210, 230, 17.75, 83.29, "Approach"),
    ]
    for t in telemetry_data:
        db.session.add(
            TelemetrySnapshot(
                callsign=t[0],
                flight_number=t[1],
                airport_code=t[2],
                icao24=t[3],
                altitude_ft=t[4],
                velocity_kts=t[5],
                heading=t[6],
                latitude=t[7],
                longitude=t[8],
                phase=t[9],
                data_source="simulation",
            )
        )

    # 9. Initial sample disruption + recovery plan + audit + notification
    sample_event = DisruptionEvent(
        event_code="DIS-HYD-2026-001",
        airport_code="HYD",
        flight_number="6E-412",
        disruption_type="Weather",
        delay_minutes=95,
        severity="High",
        description="Severe convective thunderstorm cell at HYD caused 95-min departure hold, Gate G04 turnaround overlap with UK-890, and Captain FDTL threshold breach.",
        reported_by="hyd_ops",
        status="Pending Approval",
    )
    db.session.add(sample_event)
    db.session.flush()

    sample_plan = {
        "disruption_summary": "Flight 6E-412 (HYD -> DEL) delayed 95 min due to thunderstorm squall, triggering gate conflict at G04, 3 high-priority passenger rebookings, 3 priority bag reroutes, and Captain FDTL breach.",
        "overall_severity": "High",
        "prioritized_actions": [
            {"priority": 1, "department": "Crew", "action": "Replace Capt. Rajesh Khanna (9.1h duty used; would exceed 10.0h DGCA limit) with standby Capt. Suresh Babu (2.0h used).", "requires_human_approval": True},
            {"priority": 2, "department": "Gate", "action": "Reassign 6E-412 from conflicted Gate G04 to available Gate G05 to protect UK-890 turnaround.", "requires_human_approval": True},
            {"priority": 3, "department": "Passenger", "action": "Rebook 3 priority passengers (VIP/Medical/Connecting) onto AI-542 (11:15 HYD->DEL) and dispatch WhatsApp QR check-in alerts.", "requires_human_approval": True},
            {"priority": 4, "department": "Baggage", "action": "Priority-tag and reroute 2 transfer bags (BAG-HYD-1001, BAG-HYD-1003) onto AI-542.", "requires_human_approval": True},
        ],
        "conflicts_resolved": [
            "Gate G04 turnaround overlap resolved by moving 6E-412 to Gate G05.",
            "Captain FDTL legal violation prevented by mandatory standby crew swap before dispatch.",
        ],
        "estimated_recovery_minutes": 45,
        "requires_human_approval": True,
        "safety_compliance_status": "PASS - All DGCA FDTL and minimum turnaround rules enforced.",
    }
    db.session.add(
        RecoveryPlan(
            disruption_id=sample_event.id,
            plan_json=json.dumps(sample_plan),
            summary=sample_plan["disruption_summary"],
            confidence_score=0.92,
            requires_human_approval=True,
            approval_status="Pending",
            execution_status="Proposed",
            llm_provider="deterministic-simulation",
        )
    )

    db.session.add(
        AuditLog(
            event_type="SYSTEM_SEED",
            actor="system",
            airport_code="ALL",
            details_json=json.dumps(
                {
                    "message": "AeroNexus Digital Twin initialized for HYD, BOM, VTZ.",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ),
        )
    )

    db.session.add(
        NotificationLog(
            passenger_pnr="PNR7X91A",
            passenger_name="Vikramaditya Nair",
            flight_number="6E-412",
            phone="+919849011223",
            channel="WhatsApp",
            template_name="flight_disruption_update",
            message_body="[SIMULATED] AeroNexus Alert: Dear Vikramaditya Nair (PNR7X91A), flight 6E-412 is delayed 95 mins. Recommended rebooking: AI-542 departing 11:15. Use your QR link for express check-in.",
            qr_link="/api/passengers/checkin/PNR7X91A",
            qr_image_url="",
            status="Simulated",
            mode="simulation",
            provider_message_id="sim-init-001",
        )
    )

    db.session.commit()
    return {"seeded": True, "flights": len(flights_data), "airports": ["HYD", "BOM", "VTZ"]}
