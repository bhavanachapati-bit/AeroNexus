"""Deterministic validation and Pydantic schemas for AI outputs and safety rules."""

import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError


class PrioritizedAction(BaseModel):
    """Single prioritized operational recovery action."""

    priority: int = Field(ge=1, le=10)
    department: str
    action: str
    rationale: str = ""
    requires_human_approval: bool = True


class RecoveryPlanSchema(BaseModel):
    """Strict schema for Resolution Agent JSON output."""

    disruption_summary: str
    overall_severity: str
    prioritized_actions: list[PrioritizedAction] = Field(default_factory=list)
    conflicts_resolved: list[str] = Field(default_factory=list)
    estimated_recovery_minutes: int = Field(ge=0, le=1440)
    requires_human_approval: bool = True
    safety_compliance_status: str = "PASS"
    execution_status: str = "Proposed"


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse the first valid JSON object from LLM text output."""
    if not raw_text:
        raise ValueError("Empty response text")
    cleaned = raw_text.strip()
    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object")
    return parsed


def validate_recovery_plan(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate recovery plan against Pydantic schema and enforce human approval."""
    try:
        validated = RecoveryPlanSchema(**payload)
        data = validated.model_dump()
    except ValidationError as exc:
        raise ValueError(f"Recovery plan validation failed: {exc}") from exc

    # Aviation safety guardrail: AI recommendations NEVER auto-execute without human approval
    data["requires_human_approval"] = True
    for action in data["prioritized_actions"]:
        action["requires_human_approval"] = True
    return data


def time_to_minutes(hhmm: str | None) -> int | None:
    """Convert HH:MM 24h string to minutes since midnight."""
    if not hhmm or ":" not in hhmm:
        return None
    try:
        hours, mins = hhmm.strip().split(":", 1)
        return int(hours) * 60 + int(mins)
    except ValueError:
        return None
