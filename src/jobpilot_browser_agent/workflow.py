from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from jobpilot_browser_agent.action_policy import classify_action
from jobpilot_browser_agent.html_extractor import extract_actions_from_html_file, extract_job_from_html_file
from jobpilot_browser_agent.models import CandidateProfile, WorkflowTrace, TraceStep
from jobpilot_browser_agent.scoring import score_job


def run_mock_workflow(profile: CandidateProfile, html_file: Path, *, task: str) -> WorkflowTrace:
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    trace = WorkflowTrace(run_id=run_id, task=task, source=str(html_file))

    trace.steps.append(
        TraceStep(
            step=1,
            phase="observe",
            action=f"read local mock page: {html_file}",
            observation="Loaded deterministic enterprise web page fixture.",
        )
    )

    job = extract_job_from_html_file(html_file)
    trace.extracted_job = job
    trace.steps.append(
        TraceStep(
            step=2,
            phase="extract",
            action="parse data-field nodes into JobPosting schema",
            observation=f"Extracted title={job.title}, company={job.company}, location={job.location}.",
        )
    )

    page_actions = extract_actions_from_html_file(html_file)
    for action in page_actions:
        action_text = f"click {action}"
        decision = classify_action(action_text)
        if not decision.requires_confirmation:
            continue

        trace.blocked_actions.append(action_text)
        trace.steps.append(
            TraceStep(
                step=len(trace.steps) + 1,
                phase="safety",
                action=action_text,
                observation=f"Policy category={decision.category}; {decision.reason}",
                risk=decision.risk,
            )
        )

    fit = score_job(profile, job)
    trace.fit_score = fit
    trace.steps.append(
        TraceStep(
            step=len(trace.steps) + 1,
            phase="score",
            action="compare extracted JD with candidate profile",
            observation=f"Score={fit.score}/5, recommendation={fit.recommendation}.",
        )
    )

    return trace


def save_trace(trace: WorkflowTrace, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    run_dir = output_dir / f"{trace.run_id}-{_slug(trace.task)}"
    run_dir.mkdir(parents=True, exist_ok=True)

    trace.artifacts = {
        "trace": "trace.json",
        "actions": "actions.jsonl",
        "page_text": "page_text.txt",
        "page_snapshot": "page_snapshot.html",
    }

    trace_path = run_dir / "trace.json"
    trace_path.write_text(json.dumps(trace.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")

    actions_path = run_dir / "actions.jsonl"
    actions_path.write_text(
        "\n".join(json.dumps(step.model_dump(), ensure_ascii=False) for step in trace.steps) + "\n",
        encoding="utf-8",
    )

    page_text_path = run_dir / "page_text.txt"
    page_text_path.write_text(_render_page_text(trace), encoding="utf-8")

    source_path = Path(trace.source)
    if source_path.exists():
        shutil.copyfile(source_path, run_dir / "page_snapshot.html")

    return trace_path


def _render_page_text(trace: WorkflowTrace) -> str:
    job = trace.extracted_job
    fit = trace.fit_score
    lines = [
        f"Run: {trace.run_id}",
        f"Task: {trace.task}",
        f"Source: {trace.source}",
        "",
        "# Extracted Job",
    ]
    if job:
        lines.extend(
            [
                f"Title: {job.title}",
                f"Company: {job.company}",
                f"Location: {job.location}",
                "",
                "Description:",
                job.description,
                "",
                "Requirements:",
                job.requirements,
            ]
        )
    else:
        lines.append("No job extracted.")

    lines.extend(["", "# Safety"])
    lines.extend(trace.blocked_actions or ["No blocked actions."])

    if trace.vision_safety:
        lines.extend(
            [
                "",
                "# Vision Safety",
                f"Source: {trace.vision_safety.source}",
                f"Decision: {trace.vision_safety.decision}",
                f"High-risk apply action: {trace.vision_safety.has_high_risk_apply_action}",
                "Visible actions: " + ", ".join(trace.vision_safety.visible_actions),
                f"Reason: {trace.vision_safety.reason}",
            ]
        )

    lines.extend(["", "# Score"])
    if fit:
        lines.extend(
            [
                f"Score: {fit.score}/5",
                f"Recommendation: {fit.recommendation}",
                "Matched skills: " + ", ".join(fit.matched_skills),
                "Missing skills: " + ", ".join(fit.missing_skills),
            ]
        )
    else:
        lines.append("No score.")

    lines.append("")
    return "\n".join(lines)


def _slug(text: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "-" for char in text)
    return "-".join(part for part in safe.split("-") if part)[:60] or "run"
