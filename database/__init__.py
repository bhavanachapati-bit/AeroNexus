"""Database extension instance and initialization helpers for AeroNexus."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def init_db(app) -> None:
    """Bind SQLAlchemy to Flask app and create all tables."""
    db.init_app(app)
    with app.app_context():
        from models import (  # noqa: F401
            airport_models,
            disruption,
            notification,
            user,
        )

        db.create_all()
