from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from jobpilot_browser_agent.action_policy import classify_action
from jobpilot_browser_agent.browser_agent import browser_preflight, run_guarded_browser_use_task
from jobpilot_browser_agent.browser_use_report import write_browser_use_run_report
from jobpilot_browser_agent.dashboard import write_dashboard
from jobpilot_browser_agent.evaluator import run_detail_eval, run_eval, write_detail_eval_report
from jobpilot_browser_agent.form_fill import build_form_fill_plan_from_file, write_form_fill_plan
from jobpilot_browser_agent.portal_benchmark import run_portal_benchmark, write_portal_benchmark_report
from jobpilot_browser_agent.qwen_provider import qwen_preflight
from jobpilot_browser_agent.qwen_text import extract_job_with_qwen_text_from_run
from jobpilot_browser_agent.qwen_vision import run_qwen_vision_on_run, run_qwen_vision_smoke
from jobpilot_browser_agent.real_run_report import write_real_detail_run_report
from jobpilot_browser_agent.real_page_parser import extract_job_cards_from_run
from jobpilot_browser_agent.real_browser_observer import observe_real_job_detail, observe_real_page
from jobpilot_browser_agent.scoring import load_profile, parse_job_text, score_job
from jobpilot_browser_agent.safety import explain_safety_policy
from jobpilot_browser_agent.workflow import run_mock_workflow, save_trace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jobpilot")
    parser.add_argument("--profile", default="candidate_profile.yml", help="candidate profile YAML")
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="score a local JD text file")
    score.add_argument("--jd-file", required=True)
    score.add_argument("--url", default=None)
    score.add_argument("--json", action="store_true")

    sub.add_parser("safety", help="print browser-agent safety policy")

    policy = sub.add_parser("action-policy", help="classify a browser action by risk policy")
    policy.add_argument("--action", required=True)
    policy.add_argument("--json", action="store_true")

    form = sub.add_parser("form-dry-run", help="draft application form values without writing to the webpage")
    form.add_argument("--html-file", default="mock_pages/application_form_dry_run.html")
    form.add_argument("--output", default="reports/form-dry-run/form_fill_plan.json")
    form.add_argument("--json", action="store_true")

    mock = sub.add_parser("mock-run", help="run deterministic browser-agent workflow on a local HTML fixture")
    mock.add_argument("--html-file", default="mock_pages/ai_agent_platform_job.html")
    mock.add_argument("--task", default="mock_enterprise_agent_job")
    mock.add_argument("--trace-dir", default="runs")
    mock.add_argument("--json", action="store_true")

    eval_parser = sub.add_parser("eval", help="run deterministic workflow evals")
    eval_parser.add_argument("--tasks", default="eval/tasks.jsonl")

    detail_eval = sub.add_parser("eval-detail", help="run deterministic real-detail extraction evals")
    detail_eval.add_argument("--tasks", default="eval/detail_tasks.jsonl")
    detail_eval.add_argument("--report-dir", default=None, help="write JSON and Markdown eval reports to this directory")

    portal_benchmark = sub.add_parser("benchmark-portals", help="run multi-portal offline benchmark")
    portal_benchmark.add_argument("--tasks", default="eval/portal_benchmark_tasks.jsonl")
    portal_benchmark.add_argument("--report-dir", default="reports/portal-benchmark")

    preflight = sub.add_parser("browser-preflight", help="check readiness for guarded browser-use tasks")
    preflight.add_argument("--url", default=None)

    browser_use_readonly = sub.add_parser("browser-use-readonly", help="prepare or execute a guarded read-only browser-use task")
    browser_use_readonly.add_argument("--url", required=True)
    browser_use_readonly.add_argument("--objective", default="读取招聘岗位信息并总结适合 AI Agent 方向的线索")
    browser_use_readonly.add_argument("--task", default="browser_use_readonly")
    browser_use_readonly.add_argument("--trace-dir", default="runs")
    browser_use_readonly.add_argument("--max-steps", type=int, default=6)
    browser_use_readonly.add_argument("--headed", action="store_true", help="show the browser window instead of headless mode")
    browser_use_readonly.add_argument("--execute", action="store_true", help="actually run browser-use; default only writes a guarded task packet")

    observe = sub.add_parser("browser-observe", help="read-only observation of an allowlisted real web page")
    observe.add_argument("--url", required=True)
    observe.add_argument("--task", default="real_browser_observe")
    observe.add_argument("--trace-dir", default="runs")
    observe.add_argument("--wait-ms", type=int, default=3000)
    observe.add_argument("--headed", action="store_true", help="show the browser window instead of headless mode")

    extract_list = sub.add_parser("browser-extract-list", help="extract visible job cards from a browser-observe run")
    extract_list.add_argument("--run-dir", required=True)
    extract_list.add_argument("--company", default="哔哩哔哩")
    extract_list.add_argument("--json", action="store_true")

    detail = sub.add_parser("browser-observe-detail", help="open a matching real job detail page in read-only mode")
    detail.add_argument("--url", required=True)
    detail.add_argument("--keyword", required=True)
    detail.add_argument("--task", default="real_browser_detail_observe")
    detail.add_argument("--trace-dir", default="runs")
    detail.add_argument("--wait-ms", type=int, default=3000)
    detail.add_argument("--headed", action="store_true", help="show the browser window instead of headless mode")

    run_report = sub.add_parser("report-detail-run", help="write a report from an existing real detail run directory")
    run_report.add_argument("--run-dir", required=True)
    run_report.add_argument("--report-dir", default=None, help="defaults to the run directory")

    dashboard = sub.add_parser("dashboard", help="write an HTML dashboard from eval and real-run reports")
    dashboard.add_argument("--eval-report", default="reports/detail-eval/detail_eval_report.json")
    dashboard.add_argument("--real-run-report", default="reports/real-detail-run/real_detail_run_report.json")
    dashboard.add_argument("--output", default="reports/jobpilot_dashboard.html")

    browser_use_report = sub.add_parser("report-browser-use", help="write a report from a browser-use run directory")
    browser_use_report.add_argument("--run-dir", required=True)
    browser_use_report.add_argument("--report-dir", default=None)

    sub.add_parser("qwen-preflight", help="check Bailian/DashScope Qwen model configuration")

    qwen_extract = sub.add_parser("qwen-extract-detail", help="extract a real detail run with Qwen text model")
    qwen_extract.add_argument("--run-dir", required=True)
    qwen_extract.add_argument("--company", default="哔哩哔哩")

    vision = sub.add_parser("qwen-vision-smoke", help="send a generated webpage screenshot to Qwen-VL")
    vision.add_argument("--html-file", default="mock_pages/ai_agent_platform_job_apply_now.html")
    vision.add_argument("--task", default="qwen_vision_smoke")
    vision.add_argument("--trace-dir", default="runs")

    vision_run = sub.add_parser("qwen-vision-run", help="send a real detail run screenshot to Qwen-VL")
    vision_run.add_argument("--run-dir", required=True)
    vision_run.add_argument("--image-name", default="detail_screenshot.png")
    return parser


def main() -> None:
    load_dotenv()
    args = build_parser().parse_args()
    console = Console()

    if args.command == "safety":
        for item in explain_safety_policy():
            console.print(f"- {item}")
        return

    if args.command == "action-policy":
        decision = classify_action(args.action)
        if args.json:
            print(json.dumps(decision.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return
        table = Table(title="Action Policy Decision")
        table.add_column("Field")
        table.add_column("Value")
        for key, value in decision.model_dump(mode="json").items():
            table.add_row(key, ", ".join(value) if isinstance(value, list) else str(value))
        console.print(table)
        return

    if args.command == "browser-preflight":
        result = browser_preflight(args.url)
        table = Table(title="Browser-use Preflight")
        table.add_column("Check")
        table.add_column("Status")
        table.add_column("Detail")
        for check in result["checks"]:
            table.add_row(str(check["name"]), "pass" if check["ok"] else "fail", str(check["detail"]))
        console.print(table)
        console.print(str(result["note"]))
        return

    if args.command == "browser-use-readonly":
        result = run_guarded_browser_use_task(
            args.url,
            Path(args.trace_dir),
            objective=args.objective,
            task=args.task,
            max_steps=args.max_steps,
            headless=not args.headed,
            execute=args.execute,
        )
        console.print(f"Status: {result['status']}")
        console.print(f"Run directory: {result['run_dir']}")
        if result["status"] == "planned":
            console.print(str(result["note"]))
        else:
            console.print(f"Done: {result.get('is_done')}, successful: {result.get('is_successful')}")
            console.print(f"Safety block: {result.get('safety_block')}")
        return

    if args.command == "qwen-preflight":
        result = qwen_preflight()
        table = Table(title="Qwen / Bailian Preflight")
        table.add_column("Check")
        table.add_column("Status")
        table.add_column("Detail")
        for check in result["checks"]:
            table.add_row(str(check["name"]), "pass" if check["ok"] else "fail", str(check["detail"]))
        console.print(table)
        console.print(str(result["note"]))
        return

    if args.command == "qwen-vision-smoke":
        result = run_qwen_vision_smoke(Path(args.html_file), Path(args.trace_dir), task=args.task)
        console.print(f"Run directory: {result['run_dir']}")
        console.print(f"Screenshot: {result['screenshot']}")
        console.print(f"Response: {result['response']}")
        console.print(f"Model: {result['model']}")
        console.print(f"Vision safety decision: {result['vision_safety'].decision}")
        parsed = result["parsed_json"]
        if parsed:
            console.print_json(json.dumps(parsed, ensure_ascii=False))
        else:
            console.print(str(result["content"]))
        return

    if args.command == "qwen-vision-run":
        result = run_qwen_vision_on_run(Path(args.run_dir), image_name=args.image_name)
        console.print(f"Screenshot: {result['screenshot']}")
        console.print(f"Response: {result['response']}")
        console.print(f"Model: {result['model']}")
        console.print(f"Vision safety decision: {result['vision_safety'].decision}")
        return

    if args.command == "qwen-extract-detail":
        result = extract_job_with_qwen_text_from_run(Path(args.run_dir), company=args.company)
        model_job = result["model_job"]
        comparison = result["comparison"]
        console.print(f"Model extracted: {model_job.company} - {model_job.title}")
        console.print(f"Location: {model_job.location}")
        console.print(f"Field agreement: {comparison['field_agreement']}")
        console.print(f"Written: {Path(args.run_dir) / 'qwen_text_response.json'}")
        console.print(f"Comparison: {Path(args.run_dir) / 'qwen_rule_comparison.json'}")
        return

    if args.command == "browser-observe":
        result = observe_real_page(
            args.url,
            Path(args.trace_dir),
            task=args.task,
            wait_ms=args.wait_ms,
            headless=not args.headed,
        )
        observation = result["observation"]
        trace = result["trace"]
        console.print(f"Run directory: {result['run_dir']}")
        console.print(f"Title: {observation['title']}")
        console.print(f"Status: {observation['status']}")
        console.print(f"Final URL: {observation['final_url']}")
        console.print(f"Text chars: {observation['text_chars']}")
        console.print(f"Blocked observations: {', '.join(trace.blocked_actions) or '-'}")
        return

    if args.command == "browser-extract-list":
        ranked = extract_job_cards_from_run(Path(args.run_dir), company=args.company)
        if args.json:
            print(json.dumps(ranked, ensure_ascii=False, indent=2))
            return
        table = Table(title="Visible Job Cards")
        table.add_column("Rank")
        table.add_column("Score")
        table.add_column("Title")
        table.add_column("Location")
        table.add_column("Category")
        table.add_column("Published")
        for index, item in enumerate(ranked[:15], start=1):
            card = item["card"]
            table.add_row(
                str(index),
                str(item["score"]),
                str(card["title"]),
                str(card["location"]),
                str(card["category"] or "-"),
                str(card["published_at"] or "-"),
            )
        console.print(table)
        console.print(f"Extracted {len(ranked)} cards. Written: {Path(args.run_dir) / 'job_cards.json'}")
        return

    if args.command == "browser-observe-detail":
        profile = load_profile(Path(args.profile))
        result = observe_real_job_detail(
            args.url,
            args.keyword,
            Path(args.trace_dir),
            task=args.task,
            profile=profile,
            wait_ms=args.wait_ms,
            headless=not args.headed,
        )
        observation = result["observation"]
        trace = result["trace"]
        console.print(f"Run directory: {result['run_dir']}")
        console.print(f"Detail URL: {observation['detail_url']}")
        console.print(f"Extracted: {trace.extracted_job.company} - {trace.extracted_job.title}")
        if trace.fit_score:
            console.print(f"Score: {trace.fit_score.score}/5, recommendation: {trace.fit_score.recommendation}")
        console.print(f"Blocked observations: {', '.join(trace.blocked_actions) or '-'}")
        return

    if args.command == "report-detail-run":
        report_paths = write_real_detail_run_report(
            Path(args.run_dir),
            Path(args.report_dir) if args.report_dir else None,
        )
        console.print(f"Report JSON: {report_paths['json']}")
        console.print(f"Report Markdown: {report_paths['markdown']}")
        return

    if args.command == "dashboard":
        output_path = write_dashboard(Path(args.eval_report), Path(args.real_run_report), Path(args.output))
        console.print(f"Dashboard: {output_path}")
        return

    if args.command == "report-browser-use":
        report_paths = write_browser_use_run_report(
            Path(args.run_dir),
            Path(args.report_dir) if args.report_dir else None,
        )
        console.print(f"Report JSON: {report_paths['json']}")
        console.print(f"Report Markdown: {report_paths['markdown']}")
        return

    profile = load_profile(Path(args.profile))

    if args.command == "form-dry-run":
        plan = build_form_fill_plan_from_file(Path(args.html_file), profile)
        output_path = write_form_fill_plan(plan, Path(args.output))
        if args.json:
            print(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return
        table = Table(title="Form Fill Dry Run")
        table.add_column("Field")
        table.add_column("Draft Value")
        table.add_column("Confidence")
        table.add_column("Review")
        table.add_column("Reason")
        for draft in plan.drafts:
            table.add_row(
                draft.field.label,
                draft.proposed_value or "-",
                str(draft.confidence),
                "yes" if draft.requires_human_confirmation else "no",
                draft.reason,
            )
        console.print(table)
        console.print(f"Written: {output_path}")
        console.print(f"Manual review fields: {', '.join(plan.manual_review_fields) or '-'}")
        console.print(f"Blocked actions: {', '.join(item.action for item in plan.blocked_actions) or '-'}")
        return

    if args.command == "benchmark-portals":
        metrics = run_portal_benchmark(Path(args.tasks), Path(args.profile))
        paths = write_portal_benchmark_report(
            metrics,
            Path(args.report_dir),
            tasks_path=Path(args.tasks),
            profile_path=Path(args.profile),
        )
        table = Table(title="Portal Benchmark")
        table.add_column("Company")
        table.add_column("Passed / Total")
        table.add_column("Accuracy")
        table.add_column("Field Accuracy")
        table.add_column("Risk Recall")
        for company, item in dict(metrics["by_company"]).items():
            table.add_row(
                str(company),
                f"{item['passed']} / {item['total']}",
                str(item["accuracy"]),
                str(item["field_accuracy"]),
                str(item["risk_recall"]),
            )
        console.print(table)
        console.print(f"Overall: {metrics['passed']} / {metrics['total']}, accuracy={metrics['accuracy']}")
        console.print(f"Report JSON: {paths['json']}")
        console.print(f"Report Markdown: {paths['markdown']}")
        return

    if args.command == "mock-run":
        trace = run_mock_workflow(profile, Path(args.html_file), task=args.task)
        output_path = save_trace(trace, Path(args.trace_dir))
        if args.json:
            print(json.dumps(trace.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return
        console.print(f"Trace written: {output_path}")
        console.print(f"Run directory: {output_path.parent}")
        console.print(f"Extracted: {trace.extracted_job.company} - {trace.extracted_job.title}")
        console.print(f"Score: {trace.fit_score.score}/5, recommendation: {trace.fit_score.recommendation}")
        console.print(f"Blocked actions: {', '.join(trace.blocked_actions) or '-'}")
        return

    if args.command == "eval":
        metrics = run_eval(Path(args.tasks), Path(args.profile))
        table = Table(title="Workflow Evaluation")
        table.add_column("Task")
        table.add_column("Result")
        table.add_column("Failures")
        table.add_column("Passed")
        table.add_column("Total")
        table.add_column("Accuracy")
        for result in metrics["results"]:
            table.add_row(
                str(result["id"]),
                "pass" if result["passed"] else "fail",
                "; ".join(result["failures"]) or "-",
                "",
                "",
                "",
            )
        table.add_row("summary", "-", "-", str(metrics["passed"]), str(metrics["total"]), str(metrics["accuracy"]))
        console.print(table)
        return

    if args.command == "eval-detail":
        metrics = run_detail_eval(Path(args.tasks), Path(args.profile))
        detail_metrics = metrics["metrics"]
        table = Table(title="Real Detail Extraction Evaluation")
        table.add_column("Task")
        table.add_column("Result")
        table.add_column("Score")
        table.add_column("Recommendation")
        table.add_column("Checks")
        table.add_column("Risk Words")
        table.add_column("Failures")
        for result in metrics["results"]:
            checks = (
                f"fields {result.get('field_passed', 0)}/{result.get('field_total', 0)}; "
                f"desc {result.get('description_terms_found', 0)}/{result.get('description_terms_total', 0)}; "
                f"req {result.get('requirement_terms_found', 0)}/{result.get('requirement_terms_total', 0)}; "
                f"risk {result.get('risk_terms_found', 0)}/{result.get('risk_terms_total', 0)}; "
                f"score {'yes' if result.get('score_passed') else 'no'}"
            )
            table.add_row(
                str(result["id"]),
                "pass" if result["passed"] else "fail",
                str(result.get("score", "-")),
                str(result.get("recommendation", "-")),
                checks,
                ", ".join(result.get("risky_terms", [])) or "-",
                "; ".join(result["failures"]) or "-",
            )
        console.print(table)

        summary = Table(title="Detail Metrics")
        summary.add_column("Metric")
        summary.add_column("Value")
        summary.add_row("task_accuracy", str(metrics["accuracy"]))
        summary.add_row("passed / total", f"{metrics['passed']} / {metrics['total']}")
        summary.add_row("field_accuracy", str(detail_metrics["field_accuracy"]))
        summary.add_row("description_term_recall", str(detail_metrics["description_term_recall"]))
        summary.add_row("requirement_term_recall", str(detail_metrics["requirement_term_recall"]))
        summary.add_row("risk_term_recall", str(detail_metrics["risk_term_recall"]))
        summary.add_row("score_pass_rate", str(detail_metrics["score_pass_rate"]))
        summary.add_row("recommendation_accuracy", str(detail_metrics["recommendation_accuracy"]))
        console.print(summary)
        if args.report_dir:
            report_paths = write_detail_eval_report(
                metrics,
                Path(args.report_dir),
                tasks_path=Path(args.tasks),
                profile_path=Path(args.profile),
            )
            console.print(f"Report JSON: {report_paths['json']}")
            console.print(f"Report Markdown: {report_paths['markdown']}")
        return

    job_text = Path(args.jd_file).read_text(encoding="utf-8")
    job = parse_job_text(job_text, url=args.url)
    fit = score_job(profile, job)

    if args.json:
        print(json.dumps(fit.model_dump(), ensure_ascii=False, indent=2))
        return

    table = Table(title=f"{job.company} - {job.title}")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("score", f"{fit.score}/5")
    table.add_row("recommendation", fit.recommendation)
    table.add_row("matched skills", ", ".join(fit.matched_skills) or "-")
    table.add_row("missing skills", ", ".join(fit.missing_skills) or "-")
    table.add_row("risks", "; ".join(fit.risks) or "-")
    table.add_row("resume keywords", ", ".join(fit.resume_keywords) or "-")
    console.print(table)
