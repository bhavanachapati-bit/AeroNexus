"""Disruption events, AI recovery plans, and operational audit trail."""

import json
from datetime import datetime, timezone

from database import db


class DisruptionEvent(db.Model):
    """Reported or detected airport disruption event."""

    __tablename__ = "disruption_events"

    id = db.Column(db.Integer, primary_key=True)
    event_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    airport_code = db.Column(db.String(8), nullable=False, index=True)
    flight_number = db.Column(db.String(16), nullable=False, index=True)
    disruption_type = db.Column(db.String(32), nullable=False)
    delay_minutes = db.Column(db.Integer, nullable=False, default=0)
    severity = db.Column(db.String(16), nullable=False, default="Medium")
    description = db.Column(db.Text, nullable=False)
    reported_by = db.Column(db.String(64), nullable=False, default="operator")
    status = db.Column(db.String(32), nullable=False, default="Reported")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    recovery_plans = db.relationship(
        "RecoveryPlan", backref="disruption", lazy=True, cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_code": self.event_code,
            "airport_code": self.airport_code,
            "flight_number": self.flight_number,
            "disruption_type": self.disruption_type,
            "delay_minutes": self.delay_minutes,
            "severity": self.severity,
            "description": self.description,
            "reported_by": self.reported_by,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RecoveryPlan(db.Model):
    """Structured multi-agent AI recovery strategy and approval state."""

    __tablename__ = "recovery_plans"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(
        db.Integer, db.ForeignKey("disruption_events.id"), nullable=False, index=True
    )
    plan_json = db.Column(db.Text, nullable=False)
    summary = db.Column(db.Text, nullable=False)
    confidence_score = db.Column(db.Float, nullable=False, default=0.88)
    requires_human_approval = db.Column(db.Boolean, nullable=False, default=True)
    approval_status = db.Column(db.String(24), nullable=False, default="Pending")
    approved_by = db.Column(db.String(64), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    execution_status = db.Column(db.String(24), nullable=False, default="Proposed")
    llm_provider = db.Column(db.String(64), nullable=False, default="deterministic-fallback")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def parsed_plan(self) -> dict:
        try:
            return json.loads(self.plan_json)
        except Exception:
            return {}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "plan": self.parsed_plan(),
            "summary": self.summary,
            "confidence_score": self.confidence_score,
            "requires_human_approval": self.requires_human_approval,
            "approval_status": self.approval_status,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "execution_status": self.execution_status,
            "llm_provider": self.llm_provider,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AuditLog(db.Model):
    """Operational and AI decision audit trail."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(48), nullable=False, index=True)
    actor = db.Column(db.String(64), nullable=False)
    airport_code = db.Column(db.String(8), nullable=True, index=True)
    details_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        try:
            details = json.loads(self.details_json)
        except Exception:
            details = {"raw": self.details_json}
        return {
            "id": self.id,
            "event_type": self.event_type,
            "actor": self.actor,
            "airport_code": self.airport_code,
            "details": details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
