from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_browser_use_run_report(run_dir: Path, output_dir: Path | None = None) -> dict[str, str]:
    result = _read_json(run_dir / "browser_use_result.json")
    history = _read_json(run_dir / "browser_use_history.json")
    output_dir = output_dir or run_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    observations = _partial_observations(history)
    errors = [error for error in result.get("errors", []) if error]
    payload = {
        "run_dir": str(run_dir),
        "status": result.get("status"),
        "is_done": result.get("is_done"),
        "is_successful": result.get("is_successful"),
        "safety_block": result.get("safety_block"),
        "final_result": result.get("final_result"),
        "partial_observations": observations,
        "errors": errors,
        "fallback": "Use deterministic Playwright extraction or reduce browser-use task scope when model timeout/JSON errors occur.",
    }
    json_path = output_dir / "browser_use_run_report.json"
    markdown_path = output_dir / "browser_use_run_report.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(_render_markdown(payload), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(markdown_path)}


def _partial_observations(history: dict[str, Any]) -> list[str]:
    observations: list[str] = []
    for item in history.get("history", []):
        output = item.get("model_output") or {}
        memory = output.get("memory")
        if memory:
            observations.append(str(memory))
        for result in item.get("result", []):
            content = result.get("extracted_content")
            if content:
                observations.append(str(content))
    return observations


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Browser-use 只读运行报告",
        "",
        f"- Run Dir: `{payload['run_dir']}`",
        f"- Status: `{payload.get('status')}`",
        f"- Done: `{payload.get('is_done')}`",
        f"- Successful: `{payload.get('is_successful')}`",
        f"- Safety Block: `{payload.get('safety_block')}`",
        "",
        "## 部分观察",
        "",
    ]
    if payload["partial_observations"]:
        lines.extend(f"- {item}" for item in payload["partial_observations"])
    else:
        lines.append("- -")

    lines.extend(["", "## 错误", ""])
    if payload["errors"]:
        lines.extend(f"- {item}" for item in payload["errors"])
    else:
        lines.append("- -")

    lines.extend(
        [
            "",
            "## 降级策略",
            "",
            payload["fallback"],
            "",
        ]
    )
    return "\n".join(lines)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"required browser-use artifact is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))
