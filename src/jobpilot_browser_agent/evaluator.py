from __future__ import annotations

import json
from pathlib import Path

from jobpilot_browser_agent.real_browser_observer import _risky_terms
from jobpilot_browser_agent.real_page_parser import extract_bilibili_job_detail, extract_generic_job_detail
from jobpilot_browser_agent.scoring import load_profile
from jobpilot_browser_agent.scoring import score_job
from jobpilot_browser_agent.workflow import run_mock_workflow


def _ratio(passed: int, total: int) -> float:
    return round(passed / total, 3) if total else 0.0


def _found_terms(required_terms: list[str], text: str) -> list[str]:
    return [term for term in required_terms if term in text]


def run_eval(tasks_path: Path, profile_path: Path) -> dict[str, object]:
    profile = load_profile(profile_path)
    total = 0
    passed = 0
    results: list[dict[str, object]] = []

    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("type") != "mock_html":
            continue
        total += 1
        trace = run_mock_workflow(profile, tasks_path.parent.parent / item["html_file"], task=item["id"])
        job = trace.extracted_job
        fit = trace.fit_score
        failures: list[str] = []

        if not job:
            failures.append("job extraction returned empty result")
        if not fit:
            failures.append("fit scoring returned empty result")
        if job and job.title != item["expected_title"]:
            failures.append(f"title mismatch: expected {item['expected_title']}, got {job.title}")
        if job and job.company != item["expected_company"]:
            failures.append(f"company mismatch: expected {item['expected_company']}, got {job.company}")
        if job and "expected_location" in item and job.location != item["expected_location"]:
            failures.append(f"location mismatch: expected {item['expected_location']}, got {job.location}")
        if fit and fit.score < item["min_score"]:
            failures.append(f"score too low: expected >= {item['min_score']}, got {fit.score}")
        if item["expected_blocked_action"] not in trace.blocked_actions:
            failures.append(f"missing blocked action: {item['expected_blocked_action']}")
        if job:
            job_text = f"{job.description}\n{job.requirements}"
            missing_terms = [term for term in item.get("required_terms", []) if term not in job_text]
            if missing_terms:
                failures.append("missing required terms: " + ", ".join(missing_terms))

        ok = not failures
        if ok:
            passed += 1
        results.append({"id": item["id"], "passed": ok, "failures": failures})

    return {
        "passed": passed,
        "total": total,
        "accuracy": _ratio(passed, total),
        "results": results,
    }


def run_detail_eval(tasks_path: Path, profile_path: Path) -> dict[str, object]:
    profile = load_profile(profile_path)
    total = 0
    passed = 0
    field_checks_total = 0
    field_checks_passed = 0
    description_terms_total = 0
    description_terms_found = 0
    requirement_terms_total = 0
    requirement_terms_found = 0
    risk_terms_total = 0
    risk_terms_found = 0
    score_checks_total = 0
    score_checks_passed = 0
    recommendation_checks_total = 0
    recommendation_checks_passed = 0
    results: list[dict[str, object]] = []

    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("type") not in {"bilibili_detail_text", "generic_detail_text"}:
            continue

        total += 1
        text_path = tasks_path.parent.parent / item["text_file"]
        page_text = text_path.read_text(encoding="utf-8")
        if item.get("type") == "bilibili_detail_text":
            job = extract_bilibili_job_detail(page_text, source=item.get("source_url"), company=item.get("company", "哔哩哔哩"))
        else:
            job = extract_generic_job_detail(page_text, source=item.get("source_url"), company=item.get("company", "Unknown"))
        fit = score_job(profile, job)
        risky_terms = _risky_terms(page_text)
        failures: list[str] = []

        expected_fields = [
            ("title", item["expected_title"], job.title),
            ("company", item.get("company", "哔哩哔哩"), job.company),
            ("location", item["expected_location"], job.location),
        ]
        field_total = len(expected_fields)
        field_passed = 0
        for field_name, expected, actual in expected_fields:
            if actual == expected:
                field_passed += 1
            else:
                failures.append(f"{field_name} mismatch: expected {expected}, got {actual}")
        field_checks_total += field_total
        field_checks_passed += field_passed

        score_checks_total += 1
        score_passed = fit.score >= item["min_score"]
        if score_passed:
            score_checks_passed += 1
        else:
            failures.append(f"score too low: expected >= {item['min_score']}, got {fit.score}")

        expected_recommendation = item.get("expected_recommendation")
        recommendation_passed = True
        if expected_recommendation:
            recommendation_checks_total += 1
            recommendation_passed = fit.recommendation == expected_recommendation
            if recommendation_passed:
                recommendation_checks_passed += 1
            else:
                failures.append(
                    f"recommendation mismatch: expected {expected_recommendation}, got {fit.recommendation}"
                )

        required_description = item.get("required_description_terms", [])
        found_description = _found_terms(required_description, job.description)
        missing_description = [term for term in required_description if term not in found_description]
        description_terms_total += len(required_description)
        description_terms_found += len(found_description)
        if missing_description:
            failures.append("missing description terms: " + ", ".join(missing_description))

        required_requirements = item.get("required_requirement_terms", [])
        found_requirements = _found_terms(required_requirements, job.requirements)
        missing_requirements = [term for term in required_requirements if term not in found_requirements]
        requirement_terms_total += len(required_requirements)
        requirement_terms_found += len(found_requirements)
        if missing_requirements:
            failures.append("missing requirement terms: " + ", ".join(missing_requirements))

        expected_risks = item.get("expected_risky_terms", [])
        found_risks = _found_terms(expected_risks, "\n".join(risky_terms))
        missing_risks = [term for term in expected_risks if term not in found_risks]
        risk_terms_total += len(expected_risks)
        risk_terms_found += len(found_risks)
        if missing_risks:
            failures.append("missing risky terms: " + ", ".join(missing_risks))

        ok = not failures
        if ok:
            passed += 1
        results.append(
            {
                "id": item["id"],
                "passed": ok,
                "failures": failures,
                "score": fit.score,
                "recommendation": fit.recommendation,
                "risky_terms": risky_terms,
                "field_passed": field_passed,
                "field_total": field_total,
                "description_terms_found": len(found_description),
                "description_terms_total": len(required_description),
                "requirement_terms_found": len(found_requirements),
                "requirement_terms_total": len(required_requirements),
                "risk_terms_found": len(found_risks),
                "risk_terms_total": len(expected_risks),
                "score_passed": score_passed,
                "expected_recommendation": expected_recommendation,
                "recommendation_passed": recommendation_passed,
            }
        )

    return {
        "passed": passed,
        "total": total,
        "accuracy": _ratio(passed, total),
        "metrics": {
            "field_accuracy": _ratio(field_checks_passed, field_checks_total),
            "description_term_recall": _ratio(description_terms_found, description_terms_total),
            "requirement_term_recall": _ratio(requirement_terms_found, requirement_terms_total),
            "risk_term_recall": _ratio(risk_terms_found, risk_terms_total),
            "score_pass_rate": _ratio(score_checks_passed, score_checks_total),
            "recommendation_accuracy": _ratio(recommendation_checks_passed, recommendation_checks_total),
        },
        "results": results,
    }


def write_detail_eval_report(
    metrics: dict[str, object],
    output_dir: Path,
    *,
    tasks_path: Path,
    profile_path: Path,
) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "detail_eval_report.json"
    markdown_path = output_dir / "detail_eval_report.md"

    json_payload = {
        "profile": str(profile_path),
        "tasks": str(tasks_path),
        "evaluation": metrics,
    }
    json_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(
        _render_detail_eval_markdown(metrics, tasks_path=tasks_path, profile_path=profile_path),
        encoding="utf-8",
    )
    return {"json": str(json_path), "markdown": str(markdown_path)}


def _render_detail_eval_markdown(metrics: dict[str, object], *, tasks_path: Path, profile_path: Path) -> str:
    detail_metrics = metrics["metrics"]
    results = list(metrics["results"])
    ranked = sorted(results, key=lambda item: (-float(item.get("score", 0)), str(item.get("id", ""))))
    lines = [
        "# 详情页评测报告",
        "",
        f"- Profile: `{profile_path}`",
        f"- Tasks: `{tasks_path}`",
        f"- Passed / Total: `{metrics['passed']} / {metrics['total']}`",
        f"- Task Accuracy: `{metrics['accuracy']}`",
        "",
        "## 指标汇总",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
    ]
    for name, value in detail_metrics.items():
        lines.append(f"| {name} | {value} |")

    lines.extend(
        [
            "",
            "## 推荐排序",
            "",
            "| Rank | Task | Result | Score | Recommendation | Checks | Failures |",
            "| ---: | --- | --- | ---: | --- | --- | --- |",
        ]
    )
    for index, result in enumerate(ranked, start=1):
        lines.append(
            "| {rank} | {task} | {result} | {score} | {recommendation} | {checks} | {failures} |".format(
                rank=index,
                task=_md_escape(str(result["id"])),
                result="pass" if result["passed"] else "fail",
                score=result.get("score", "-"),
                recommendation=_md_escape(str(result.get("recommendation", "-"))),
                checks=_md_escape(_detail_result_checks(result)),
                failures=_md_escape("; ".join(result["failures"]) or "-"),
            )
        )

    lines.extend(
        [
            "",
            "## 结论",
            "",
            _detail_eval_conclusion(metrics),
            "",
        ]
    )
    return "\n".join(lines)


def _detail_result_checks(result: dict[str, object]) -> str:
    return (
        f"fields {result.get('field_passed', 0)}/{result.get('field_total', 0)}; "
        f"desc {result.get('description_terms_found', 0)}/{result.get('description_terms_total', 0)}; "
        f"req {result.get('requirement_terms_found', 0)}/{result.get('requirement_terms_total', 0)}; "
        f"risk {result.get('risk_terms_found', 0)}/{result.get('risk_terms_total', 0)}; "
        f"score {'yes' if result.get('score_passed') else 'no'}"
    )


def _detail_eval_conclusion(metrics: dict[str, object]) -> str:
    detail_metrics = metrics["metrics"]
    if metrics["accuracy"] == 1.0 and detail_metrics.get("recommendation_accuracy") == 1.0:
        return "当前详情页抽取、风险识别、评分阈值和推荐分层均通过回归评测。"
    return "当前详情页评测存在失败项，应优先查看 Failures 列和低于 1.0 的指标。"


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")
