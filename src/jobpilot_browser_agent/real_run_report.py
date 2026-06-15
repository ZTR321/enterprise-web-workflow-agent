from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_real_detail_run_report(run_dir: Path, output_dir: Path | None = None) -> dict[str, str]:
    observation = _read_json(run_dir / "observation.json")
    trace = _read_json(run_dir / "trace.json")
    job = _read_json(run_dir / "detail_job.json")
    fit_score = _read_optional_json(run_dir / "fit_score.json")

    output_dir = output_dir or run_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "real_detail_run_report.json"
    markdown_path = output_dir / "real_detail_run_report.md"
    payload = {
        "run_dir": str(run_dir),
        "observation": observation,
        "job": job,
        "fit_score": fit_score,
        "safety": {
            "blocked_actions": trace.get("blocked_actions", []),
            "risky_terms": observation.get("risky_terms", []),
        },
        "steps": trace.get("steps", []),
        "artifacts": observation.get("artifacts", {}),
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(_render_real_detail_markdown(payload), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(markdown_path)}


def _render_real_detail_markdown(payload: dict[str, Any]) -> str:
    observation = payload["observation"]
    job = payload["job"]
    fit_score = payload.get("fit_score") or {}
    safety = payload["safety"]
    artifacts = payload["artifacts"]
    steps = payload["steps"]

    lines = [
        "# 真实详情页运行报告",
        "",
        f"- Run Dir: `{payload['run_dir']}`",
        f"- Task: `{observation.get('task', '-')}`",
        f"- Source URL: `{observation.get('source_url', '-')}`",
        f"- Detail URL: `{observation.get('detail_url', '-')}`",
        f"- Keyword: `{observation.get('keyword', '-')}`",
        f"- List Status: `{observation.get('list_status', '-')}`",
        "",
        "## 抽取结果",
        "",
        f"- Title: {job.get('title', '-')}",
        f"- Company: {job.get('company', '-')}",
        f"- Location: {job.get('location', '-')}",
        f"- Score: `{fit_score.get('score', '-')}`",
        f"- Recommendation: `{fit_score.get('recommendation', '-')}`",
        "",
        "## 安全检查",
        "",
        f"- Risky Terms: {_join_or_dash(safety.get('risky_terms', []))}",
        f"- Blocked Actions: {_join_or_dash(safety.get('blocked_actions', []))}",
        "",
        "## 执行步骤",
        "",
        "| Step | Phase | Risk | Action | Observation |",
        "| ---: | --- | --- | --- | --- |",
    ]
    for step in steps:
        lines.append(
            "| {step} | {phase} | {risk} | {action} | {observation} |".format(
                step=step.get("step", "-"),
                phase=_md_escape(str(step.get("phase", "-"))),
                risk=_md_escape(str(step.get("risk", "-"))),
                action=_md_escape(str(step.get("action", "-"))),
                observation=_md_escape(str(step.get("observation", "-"))),
            )
        )

    lines.extend(
        [
            "",
            "## 产物",
            "",
            "| Name | File |",
            "| --- | --- |",
        ]
    )
    for name, file_name in artifacts.items():
        lines.append(f"| {_md_escape(str(name))} | `{_md_escape(str(file_name))}` |")

    lines.extend(
        [
            "",
            "## 面试解释",
            "",
            "这次真实运行只点击岗位卡片进入详情页，不点击投递或提交类按钮。系统保存了截图、HTML、可见文本、结构化岗位、评分结果、trace 和安全拦截信息，因此可以复盘真实网页上的一次 Agent 运行。",
            "",
        ]
    )
    return "\n".join(lines)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"required run artifact is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _read_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _join_or_dash(values: list[Any]) -> str:
    return ", ".join(str(value) for value in values) or "-"


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")
