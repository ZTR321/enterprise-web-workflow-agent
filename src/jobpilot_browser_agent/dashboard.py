from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def write_dashboard(eval_report: Path, real_run_report: Path, output_path: Path) -> Path:
    eval_payload = json.loads(eval_report.read_text(encoding="utf-8"))
    real_payload = json.loads(real_run_report.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_render_dashboard(eval_payload, real_payload), encoding="utf-8")
    return output_path


def _render_dashboard(eval_payload: dict[str, Any], real_payload: dict[str, Any]) -> str:
    evaluation = eval_payload["evaluation"]
    metrics = evaluation["metrics"]
    results = sorted(evaluation["results"], key=lambda item: (-float(item.get("score", 0)), str(item["id"])))
    real_job = real_payload["job"]
    safety = real_payload["safety"]
    steps = real_payload["steps"]

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>JobPilot Agent Workbench</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --ink: #1f2933;
      --muted: #637083;
      --line: #d8dee8;
      --accent: #0f766e;
      --risk: #b42318;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
    }}
    header {{
      padding: 22px 28px 16px;
      background: #ffffff;
      border-bottom: 1px solid var(--line);
    }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    h2 {{ margin: 0 0 12px; font-size: 17px; }}
    main {{ padding: 20px 28px 32px; display: grid; gap: 18px; }}
    section {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
    }}
    .grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }}
    .metric {{ border: 1px solid var(--line); border-radius: 6px; padding: 12px; }}
    .metric span {{ display: block; color: var(--muted); font-size: 12px; }}
    .metric strong {{ display: block; margin-top: 6px; font-size: 22px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 8px; text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; }}
    .tag {{ display: inline-block; border-radius: 999px; padding: 2px 8px; font-size: 12px; background: #e6f4f1; color: var(--accent); }}
    .risk {{ color: var(--risk); font-weight: 600; }}
    @media (max-width: 900px) {{ .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
    @media (max-width: 560px) {{ main, header {{ padding-left: 14px; padding-right: 14px; }} .grid {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <header>
    <h1>JobPilot Agent Workbench</h1>
    <div>企业招聘网页 Agent：真实运行、评测、推荐排序、安全拦截</div>
  </header>
  <main>
    <section>
      <h2>评测指标</h2>
      <div class="grid">
        {_metric_card("任务通过率", f"{evaluation['passed']} / {evaluation['total']}")}
        {_metric_card("字段准确率", metrics["field_accuracy"])}
        {_metric_card("风险召回率", metrics["risk_term_recall"])}
        {_metric_card("推荐分层准确率", metrics["recommendation_accuracy"])}
      </div>
    </section>
    <section>
      <h2>推荐排序</h2>
      <table>
        <thead><tr><th>#</th><th>任务</th><th>分数</th><th>推荐</th><th>结果</th></tr></thead>
        <tbody>
          {''.join(_result_row(index, item) for index, item in enumerate(results, start=1))}
        </tbody>
      </table>
    </section>
    <section>
      <h2>真实运行摘要</h2>
      <div class="grid">
        {_metric_card("岗位", real_job.get("title", "-"))}
        {_metric_card("地点", real_job.get("location", "-"))}
        {_metric_card("推荐", (real_payload.get("fit_score") or {}).get("recommendation", "-"))}
        {_metric_card("安全词", ", ".join(safety.get("risky_terms", [])) or "-")}
      </div>
    </section>
    <section>
      <h2>真实运行步骤</h2>
      <table>
        <thead><tr><th>Step</th><th>Phase</th><th>Risk</th><th>Observation</th></tr></thead>
        <tbody>
          {''.join(_step_row(step) for step in steps)}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""


def _metric_card(name: str, value: object) -> str:
    return f'<div class="metric"><span>{html.escape(str(name))}</span><strong>{html.escape(str(value))}</strong></div>'


def _result_row(index: int, item: dict[str, Any]) -> str:
    return (
        "<tr>"
        f"<td>{index}</td>"
        f"<td>{html.escape(str(item['id']))}</td>"
        f"<td>{html.escape(str(item.get('score', '-')))}</td>"
        f"<td><span class=\"tag\">{html.escape(str(item.get('recommendation', '-')))}</span></td>"
        f"<td>{'pass' if item.get('passed') else 'fail'}</td>"
        "</tr>"
    )


def _step_row(step: dict[str, Any]) -> str:
    risk = str(step.get("risk", "-"))
    risk_class = "risk" if risk == "high" else ""
    return (
        "<tr>"
        f"<td>{html.escape(str(step.get('step', '-')))}</td>"
        f"<td>{html.escape(str(step.get('phase', '-')))}</td>"
        f"<td class=\"{risk_class}\">{html.escape(risk)}</td>"
        f"<td>{html.escape(str(step.get('observation', '-')))}</td>"
        "</tr>"
    )
