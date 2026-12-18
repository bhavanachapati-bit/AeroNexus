# AeroNexus – AI-Powered Airport Disruption Management & Recovery Platform

AeroNexus is a full-stack Generative AI airport operations control center (OCC) platform built with **Flask**, **SQLAlchemy**, **LangGraph**, **Groq Llama 3.3**, **Bootstrap 5**, and **Chart.js**. It monitors and manages disruptions across **Rajiv Gandhi International Airport (HYD)**, **Chhatrapati Shivaji Maharaj International Airport (BOM)**, and **Visakhapatnam International Airport (VTZ)**.

## Key Features

- **Six-Agent LangGraph Sequential Workflow** (`Flight Delay → Passenger → Gate → Baggage → Crew → Resolution`):
  1. **Flight Delay Agent**: Evaluates schedule delays, weather severity, and OpenSky ADS-B holding telemetry.
  2. **Passenger Agent**: Prioritizes Medical, VIP, Elderly, and tight-connection passengers, recommends alternative flights, and prepares WhatsApp QR check-in alerts.
  3. **Gate Management Agent**: Deterministically detects turnaround overlaps and recommends compatible available gates.
  4. **Baggage Management Agent**: Tracks transfer/origin bags and aligns priority ramp reroutes with passenger rebookings.
  5. **Crew Management Agent**: Enforces DGCA/FDTL duty-time and rest limits deterministically—never allowing AI recommendations to bypass safety limits.
  6. **Resolution Agent**: Synthesizes all five agent outputs into a Pydantic-validated JSON recovery plan requiring authorized human sign-off.
- **Airport Digital Twin**: Realistic datasets for **HYD**, **BOM**, and **VTZ** with Simulation Mode and Live API adapters (OpenSky Network, AviationStack, OpenWeatherMap).
- **WhatsApp Cloud API & Express QR Check-In**: Generates scannable QR codes (`qrcode` + `pillow`) and dispatches notifications (with clearly labelled Simulation Mode when credentials are absent).
- **PDF & CSV Audit Reports**: Downloadable compliance reports via `ReportLab` and CSV exports, backed by an immutable `AuditLog`.
- **RBAC & Security**: Werkzeug password hashing, session auth, Admin vs Station Operator roles, and dark/light OCC theme support.

## Project Structure

```text
AeroNexus/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── Procfile
├── render.yaml
├── agents/
│   ├── flight_delay_agent.py
│   ├── passenger_agent.py
│   ├── gate_agent.py
│   ├── baggage_agent.py
│   ├── crew_agent.py
│   └── resolution_agent.py
├── workflows/
│   ├── state.py
│   └── airport_workflow.py
├── models/
│   ├── user.py
│   ├── airport_models.py
│   ├── disruption.py
│   └── notification.py
├── routes/
│   ├── auth_routes.py
│   ├── dashboard_routes.py
│   ├── disruption_routes.py
│   ├── passenger_routes.py
│   └── report_routes.py
├── services/
│   ├── groq_service.py
│   ├── opensky_service.py
│   ├── aviation_service.py
│   ├── weather_service.py
│   ├── whatsapp_service.py
│   ├── notification_service.py
│   └── report_service.py
├── database/
│   ├── db.py
│   └── seed.py
├── templates/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── utils/
└── tests/
```

## Quick Start (Local Development)

```bash
cd AeroNexus
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Demo Accounts
| Username | Password | Role | Station |
|---|---|---|---|
| `admin` | `Admin@123` | Admin | ALL |
| `hyd_ops` | `Ops@123` | Operator | HYD |
| `bom_ops` | `Ops@123` | Operator | BOM |
| `vtz_ops` | `Ops@123` | Operator | VTZ |

## Running Automated Tests

```bash
pytest -v
```

## Deployment (Render / Railway / Gunicorn)

1. Set environment variables (`FLASK_ENV=production`, `SECRET_KEY`, `DATABASE_URL` for PostgreSQL, and optional `GROQ_API_KEY`, `AVIATIONSTACK_API_KEY`, `OPENWEATHER_API_KEY`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`).
2. Start with Gunicorn:
   ```bash
   gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
   ```
3. On **Render**, use the included `render.yaml` Blueprint (provisions web service + managed PostgreSQL). On **Railway**, `Procfile` is automatically detected.
