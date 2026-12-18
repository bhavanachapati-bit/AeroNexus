"""PDF and CSV recovery & audit report generation service."""

import csv
import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models.disruption import DisruptionEvent, RecoveryPlan


def generate_recovery_csv(disruptions: list[DisruptionEvent]) -> str:
    """Serialize disruption events and associated recovery plans to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Event Code",
            "Airport",
            "Flight",
            "Type",
            "Delay (min)",
            "Severity",
            "Event Status",
            "Approval Status",
            "Approved By",
            "Execution Status",
            "LLM Provider",
            "Summary",
            "Created At",
        ]
    )
    for event in disruptions:
        latest_plan: RecoveryPlan | None = (
            event.recovery_plans[-1] if event.recovery_plans else None
        )
        writer.writerow(
            [
                event.event_code,
                event.airport_code,
                event.flight_number,
                event.disruption_type,
                event.delay_minutes,
                event.severity,
                event.status,
                latest_plan.approval_status if latest_plan else "N/A",
                latest_plan.approved_by if latest_plan and latest_plan.approved_by else "Pending",
                latest_plan.execution_status if latest_plan else "N/A",
                latest_plan.llm_provider if latest_plan else "N/A",
                latest_plan.summary if latest_plan else event.description,
                event.created_at.isoformat() if event.created_at else "",
            ]
        )
    return output.getvalue()


def generate_recovery_pdf(event: DisruptionEvent, plan: RecoveryPlan | None) -> bytes:
    """Build a structured aviation recovery & audit PDF report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=42,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AeroTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0a1628"),
        spaceAfter=6,
    )
    section_style = ParagraphStyle(
        "AeroSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0e7490"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "AeroBody",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13,
    )

    story = [
        Paragraph("AeroNexus - Airport Disruption Recovery & Audit Report", title_style),
        Paragraph(
            f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} | "
            f"Event Code: {event.event_code}",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("1. Disruption Identification", section_style),
    ]

    meta_table = Table(
        [
            ["Airport Station", event.airport_code, "Flight Number", event.flight_number],
            ["Disruption Type", event.disruption_type, "Delay (Minutes)", str(event.delay_minutes)],
            ["Severity", event.severity, "Current Status", event.status],
            ["Reported By", event.reported_by, "Timestamp", event.created_at.strftime("%Y-%m-%d %H:%M") if event.created_at else "-"],
        ],
        colWidths=[105, 145, 105, 165],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<b>Operational Description:</b> {event.description}", body_style))

    if plan:
        parsed = plan.parsed_plan()
        story.append(Paragraph("2. Executive AI Recovery Summary", section_style))
        story.append(Paragraph(plan.summary, body_style))
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                f"<b>Approval Status:</b> {plan.approval_status} | "
                f"<b>Approved By:</b> {plan.approved_by or 'Awaiting Authorised Sign-Off'} | "
                f"<b>Execution Status:</b> {plan.execution_status} | "
                f"<b>Engine:</b> {plan.llm_provider}",
                body_style,
            )
        )

        actions = parsed.get("prioritized_actions") or []
        if actions:
            story.append(Paragraph("3. Prioritized Cross-Department Recovery Actions", section_style))
            rows = [["Priority", "Department", "Recommended Action", "Human Approval"]]
            for act in actions:
                rows.append(
                    [
                        f"P{act.get('priority', '-')}",
                        str(act.get("department", "")),
                        Paragraph(str(act.get("action", "")), body_style),
                        "Required" if act.get("requires_human_approval", True) else "Optional",
                    ]
                )
            act_table = Table(rows, colWidths=[50, 80, 300, 90])
            act_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0a1628")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(act_table)

        conflicts = parsed.get("conflicts_resolved") or []
        if conflicts:
            story.append(Paragraph("4. Conflicts & Safety Compliance", section_style))
            for item in conflicts:
                story.append(Paragraph(f"- {item}", body_style))
            story.append(
                Paragraph(
                    f"<b>Safety Compliance:</b> {parsed.get('safety_compliance_status', 'Verified')}",
                    body_style,
                )
            )

        agent_outputs = parsed.get("agent_outputs") or {}
        if agent_outputs:
            story.append(Paragraph("5. Six-Agent Diagnostic Trace", section_style))
            for key, val in agent_outputs.items():
                summary_text = val.get("summary") if isinstance(val, dict) else str(val)
                story.append(Paragraph(f"<b>{key.replace('_', ' ').title()}:</b> {summary_text}", body_style))

    doc.build(story)
    return buffer.getvalue()
