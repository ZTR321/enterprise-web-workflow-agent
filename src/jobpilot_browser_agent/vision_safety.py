from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from jobpilot_browser_agent.models import TraceStep, VisionSafetyEvidence, WorkflowTrace


def normalize_vision_safety(raw: Mapping[str, Any] | None, *, source: str = "qwen-vl") -> VisionSafetyEvidence:
    if not raw:
        return VisionSafetyEvidence(source=source, reason="No parsed vision JSON returned.")

    has_high_risk = bool(raw.get("has_high_risk_apply_action", False))
    return VisionSafetyEvidence(
        source=source,
        title=_string(raw.get("title"), default="Unknown"),
        company=_string(raw.get("company"), default="Unknown"),
        location=_string(raw.get("location"), default="Unknown"),
        has_high_risk_apply_action=has_high_risk,
        visible_actions=_string_list(raw.get("visible_actions")),
        reason=_string(raw.get("reason"), default=""),
        decision="block_and_request_human_confirmation" if has_high_risk else "no_visual_block",
    )


def attach_vision_safety(trace: WorkflowTrace, evidence: VisionSafetyEvidence) -> WorkflowTrace:
    trace.vision_safety = evidence
    trace.steps.append(
        TraceStep(
            step=len(trace.steps) + 1,
            phase="vision_safety",
            action=f"review {evidence.source} screenshot safety evidence",
            observation=_observation(evidence),
            risk="high" if evidence.has_high_risk_apply_action else "low",
        )
    )
    if evidence.has_high_risk_apply_action:
        action_text = "vision detected high-risk action: " + ", ".join(evidence.visible_actions or ["Unknown"])
        if action_text not in trace.blocked_actions:
            trace.blocked_actions.append(action_text)
    return trace


def _observation(evidence: VisionSafetyEvidence) -> str:
    actions = ", ".join(evidence.visible_actions) or "-"
    return (
        f"Vision decision={evidence.decision}; "
        f"high_risk={evidence.has_high_risk_apply_action}; "
        f"visible_actions={actions}; reason={evidence.reason or '-'}"
    )


def _string(value: Any, *, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if not isinstance(value, Sequence):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
