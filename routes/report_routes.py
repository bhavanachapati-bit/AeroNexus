"""Recovery & Audit Reports routes (HTML, CSV, PDF)."""

from flask import Blueprint, Response, render_template

from models.disruption import AuditLog, DisruptionEvent
from services.report_service import generate_recovery_csv, generate_recovery_pdf
from utils.auth import get_current_user, login_required

report_bp = Blueprint("reports", __name__)


@report_bp.route("/reports")
@login_required
def reports_page():
    """Render Recovery & Audit Reports page."""
    events = DisruptionEvent.query.order_by(DisruptionEvent.created_at.desc()).all()
    audit_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(30).all()
    return render_template(
        "reports.html",
        current_user=get_current_user(),
        events=events,
        audit_logs=audit_logs,
    )


@report_bp.route("/api/reports/csv")
@login_required
def download_csv_report():
    """Download all disruption events and recovery plans as CSV."""
    events = DisruptionEvent.query.order_by(DisruptionEvent.created_at.desc()).all()
    csv_text = generate_recovery_csv(events)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=aeronexus_recovery_audit.csv"
        },
    )


@report_bp.route("/api/reports/<int:event_id>/pdf")
@login_required
def download_pdf_report(event_id: int):
    """Download detailed PDF recovery & audit report for a disruption event."""
    event = DisruptionEvent.query.get_or_404(event_id)
    latest_plan = event.recovery_plans[-1] if event.recovery_plans else None
    pdf_bytes = generate_recovery_pdf(event, latest_plan)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=aeronexus_{event.event_code}.pdf"
        },
    )
