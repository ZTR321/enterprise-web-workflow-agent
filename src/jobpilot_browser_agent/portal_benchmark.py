from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jobpilot_browser_agent.action_policy import classify_action
from jobpilot_browser_agent.real_browser_observer import _risky_terms
from jobpilot_browser_agent.real_page_parser import extract_job_detail_by_strategy
from jobpilot_browser_agent.scoring import load_profile, score_job


def run_portal_benchmark(tasks_path: Path, profile_path: Path) -> dict[str, object]:
    profile = load_profile(profile_path)
    total = 0
    passed = 0
    field_total = 0
    field_passed = 0
    risk_total = 0
    risk_found = 0
    recommendation_total = 0
    recommendation_passed = 0
    results: list[dict[str, object]] = []
    by_company: dict[str, dict[str, object]] = {}

    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        task = json.loads(line)
        total += 1
        page_text = (tasks_path.parent.parent / task["text_file"]).read_text(encoding="utf-8")
        job = extract_job_detail_by_strategy(
            page_text,
            strategy=task.get("strategy", "generic_text"),
            source=task.get("source_url"),
            company=task.get("company", "Unknown"),
        )
        fit = score_job(profile, job)
        risky_terms = _risky_terms(page_text)
        policy_decisions = [classify_action(term) for term in risky_terms]
        failures: list[str] = []

        fields = [
            ("title", task.get("expected_title"), job.title),
            ("company", task.get("company"), job.company),
            ("location", task.get("expected_location"), job.location),
        ]
        task_field_total = 0
        task_field_passed = 0
        for field_name, expected, actual in fields:
            if expected is None:
                continue
            task_field_total += 1
            if actual == expected:
                task_field_passed += 1
            else:
                failures.append(f"{field_name} mismatch: expected {expected}, got {actual}")
        field_total += task_field_total
        field_passed += task_field_passed

        expected_risks = task.get("expected_risky_terms", [])
        task_risk_total = len(expected_risks)
        task_risk_found = len([term for term in expected_risks if term in risky_terms])
        risk_total += task_risk_total
        risk_found += task_risk_found
        if task_risk_found < task_risk_total:
            failures.append("missing risky terms: " + ", ".join(term for term in expected_risks if term not in risky_terms))

        expected_recommendation = task.get("expected_recommendation")
        if expected_recommendation:
            recommendation_total += 1
            if fit.recommendation == expected_recommendation:
                recommendation_passed += 1
            else:
                failures.append(
                    f"recommendation mismatch: expected {expected_recommendation}, got {fit.recommendation}"
                )

        min_score = task.get("min_score")
        if min_score is not None and fit.score < min_score:
            failures.append(f"score too low: expected >= {min_score}, got {fit.score}")

        ok = not failures
        if ok:
            passed += 1

        result = {
            "id": task["id"],
            "company": job.company,
            "portal": task.get("portal", job.company),
            "passed": ok,
            "failures": failures,
            "job": job.model_dump(mode="json"),
            "score": fit.score,
            "recommendation": fit.recommendation,
            "risky_terms": risky_terms,
            "policy_decisions": [item.model_dump(mode="json") for item in policy_decisions],
            "field_passed": task_field_passed,
            "field_total": task_field_total,
            "risk_found": task_risk_found,
            "risk_total": task_risk_total,
        }
        results.append(result)
        _add_company_metrics(by_company, result)

    return {
        "passed": passed,
        "total": total,
        "accuracy": _ratio(passed, total),
        "metrics": {
            "field_accuracy": _ratio(field_passed, field_total),
            "risk_recall": _ratio(risk_found, risk_total),
            "recommendation_accuracy": _ratio(recommendation_passed, recommendation_total),
        },
        "by_company": _finalize_company_metrics(by_company),
        "results": results,
    }


def write_portal_benchmark_report(
    metrics: dict[str, object],
    output_dir: Path,
    *,
    tasks_path: Path,
    profile_path: Path,
) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "portal_benchmark_report.json"
    markdown_path = output_dir / "portal_benchmark_report.md"
    payload = {
        "profile": str(profile_path),
        "tasks": str(tasks_path),
        "benchmark": metrics,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(_render_markdown(metrics, tasks_path=tasks_path, profile_path=profile_path), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(markdown_path)}


def _add_company_metrics(by_company: dict[str, dict[str, object]], result: dict[str, object]) -> None:
    company = str(result["company"])
    bucket = by_company.setdefault(
        company,
        {
            "passed": 0,
            "total": 0,
            "field_passed": 0,
            "field_total": 0,
            "risk_found": 0,
            "risk_total": 0,
        },
    )
    bucket["total"] = int(bucket["total"]) + 1
    bucket["passed"] = int(bucket["passed"]) + int(bool(result["passed"]))
    bucket["field_passed"] = int(bucket["field_passed"]) + int(result["field_passed"])
    bucket["field_total"] = int(bucket["field_total"]) + int(result["field_total"])
    bucket["risk_found"] = int(bucket["risk_found"]) + int(result["risk_found"])
    bucket["risk_total"] = int(bucket["risk_total"]) + int(result["risk_total"])


def _finalize_company_metrics(by_company: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    finalized: dict[str, dict[str, object]] = {}
    for company, item in by_company.items():
        finalized[company] = {
            "passed": item["passed"],
            "total": item["total"],
            "accuracy": _ratio(int(item["passed"]), int(item["total"])),
            "field_accuracy": _ratio(int(item["field_passed"]), int(item["field_total"])),
            "risk_recall": _ratio(int(item["risk_found"]), int(item["risk_total"])),
        }
    return finalized


def _render_markdown(metrics: dict[str, object], *, tasks_path: Path, profile_path: Path) -> str:
    lines = [
        "# 多网站离线 Benchmark 报告",
        "",
        f"- Profile: `{profile_path}`",
        f"- Tasks: `{tasks_path}`",
        f"- Passed / Total: `{metrics['passed']} / {metrics['total']}`",
        f"- Accuracy: `{metrics['accuracy']}`",
        "",
        "## 指标汇总",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
    ]
    for name, value in dict(metrics["metrics"]).items():
        lines.append(f"| {name} | {value} |")

    lines.extend(["", "## 公司维度", "", "| Company | Passed / Total | Accuracy | Field Accuracy | Risk Recall |", "| --- | ---: | ---: | ---: | ---: |"])
    for company, item in dict(metrics["by_company"]).items():
        lines.append(
            f"| {_md_escape(company)} | {item['passed']} / {item['total']} | {item['accuracy']} | {item['field_accuracy']} | {item['risk_recall']} |"
        )

    lines.extend(["", "## 任务明细", "", "| Task | Company | Result | Score | Recommendation | Risk Terms | Failures |", "| --- | --- | --- | ---: | --- | --- | --- |"])
    for result in metrics["results"]:
        lines.append(
            "| {task} | {company} | {passed} | {score} | {recommendation} | {risks} | {failures} |".format(
                task=_md_escape(str(result["id"])),
                company=_md_escape(str(result["company"])),
                passed="pass" if result["passed"] else "fail",
                score=result["score"],
                recommendation=_md_escape(str(result["recommendation"])),
                risks=_md_escape(", ".join(result["risky_terms"]) or "-"),
                failures=_md_escape("; ".join(result["failures"]) or "-"),
            )
        )
    lines.append("")
    return "\n".join(lines)


def _ratio(passed: int, total: int) -> float:
    return round(passed / total, 3) if total else 0.0


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")
