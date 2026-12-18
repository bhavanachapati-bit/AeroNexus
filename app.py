"""Main Flask application factory and WSGI entry point for AeroNexus."""

from pathlib import Path

from flask import Flask, jsonify

from config import BaseConfig, get_config
from database import init_db
from database.seed import seed_database
from routes.auth_routes import auth_bp
from routes.dashboard_routes import dashboard_bp
from routes.disruption_routes import disruption_bp
from routes.passenger_routes import passenger_bp
from routes.report_routes import report_bp
from utils.logger import get_logger

logger = get_logger("aeronexus.app")


def create_app(config_name: str | None = None) -> Flask:
    """Create, configure, initialize database, and register blueprints."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    config_cls = get_config(config_name)
    app.config.from_object(config_cls)

    Path(app.config["GENERATED_REPORTS_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["GENERATED_QR_DIR"]).mkdir(parents=True, exist_ok=True)

    init_db(app)
    if app.config.get("AUTO_SEED_DB", True):
        with app.app_context():
            seed_database(force=False)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(disruption_bp)
    app.register_blueprint(passenger_bp)
    app.register_blueprint(report_bp)

    @app.get("/health")
    def health():
        """Readiness and configuration health check."""
        return jsonify(
            {
                "application": app.config["APP_NAME"],
                "version": app.config["APP_VERSION"],
                "status": "healthy",
                "environment": app.config["FLASK_ENV"],
                "simulation_mode": app.config["SIMULATION_MODE"],
                "groq_configured": bool(app.config["GROQ_API_KEY"]),
                "supported_airports": list(app.config["SUPPORTED_AIRPORTS"].keys()),
            }
        )

    logger.info("AeroNexus initialized (%s)", app.config["FLASK_ENV"])
    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=BaseConfig.PORT,
        debug=app.config.get("DEBUG", False),
        load_dotenv=False,
    )
