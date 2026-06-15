import json
from pathlib import Path

from jobpilot_browser_agent.action_policy import classify_action
from jobpilot_browser_agent.browser_agent import browser_preflight, build_guarded_browser_use_task, run_guarded_browser_use_task
from jobpilot_browser_agent.browser_use_report import write_browser_use_run_report
from jobpilot_browser_agent.dashboard import write_dashboard
from jobpilot_browser_agent.evaluator import run_detail_eval, run_eval, write_detail_eval_report
from jobpilot_browser_agent.form_fill import build_form_fill_plan_from_file, write_form_fill_plan
from jobpilot_browser_agent.html_extractor import extract_actions_from_html_file, extract_job_from_html_file
from jobpilot_browser_agent.portal_schema import get_portal_config, infer_portal_config
from jobpilot_browser_agent.portal_benchmark import run_portal_benchmark, write_portal_benchmark_report
from jobpilot_browser_agent.qwen_provider import qwen_preflight, qwen_settings
from jobpilot_browser_agent.qwen_text import compare_job_postings, parse_qwen_job_json
from jobpilot_browser_agent.real_run_report import write_real_detail_run_report
from jobpilot_browser_agent.real_page_parser import (
    extract_bilibili_job_cards,
    extract_bilibili_job_detail,
    extract_generic_job_detail,
    rank_observed_job_cards,
)
from jobpilot_browser_agent.real_browser_observer import _risky_terms
from jobpilot_browser_agent.safety import is_allowed_url, requires_human_confirmation
from jobpilot_browser_agent.scoring import load_profile, parse_job_text, score_job
from jobpilot_browser_agent.screenshot_renderer import render_mock_page_screenshot
from jobpilot_browser_agent.retry import retry_call
from jobpilot_browser_agent.vision_safety import attach_vision_safety, normalize_vision_safety
from jobpilot_browser_agent.workflow import run_mock_workflow, save_trace


ROOT = Path(__file__).resolve().parents[1]


def test_scores_agent_jd_as_strong() -> None:
    profile = load_profile(ROOT / "candidate_profile.yml")
    job = parse_job_text((ROOT / "samples/bilibili_llm_agent_jd.md").read_text(encoding="utf-8"))
    result = score_job(profile, job)
    assert result.score >= 4.0
    assert result.recommendation in {"strong", "watch"}
    assert "tool calling" in result.matched_skills
    assert "rag" in result.matched_skills


def test_safety_allowlist_and_confirmation() -> None:
    assert is_allowed_url("https://jobs.bilibili.com/campus/positions?type=0")
    assert not is_allowed_url("https://example.com/apply")
    assert requires_human_confirmation("click submit-application")


def test_action_policy_classifies_browser_risks() -> None:
    read = classify_action("read job detail page")
    draft = classify_action("fill draft candidate phone")
    submit = classify_action("click 立即投递")
    upload = classify_action("upload resume file")

    assert read.category == "read_only"
    assert read.allowed is True
    assert read.requires_confirmation is False
    assert draft.category == "fill_draft"
    assert draft.allowed is True
    assert draft.requires_confirmation is True
    assert submit.category == "submit"
    assert submit.allowed is False
    assert submit.risk == "high"
    assert upload.category == "upload_file"
    assert upload.requires_confirmation is True


def test_browser_preflight_blocks_unknown_domain() -> None:
    result = browser_preflight("https://example.com/apply")
    domain_check = [check for check in result["checks"] if check["name"] == "domain allowlist"][0]
    assert domain_check["ok"] is False


def test_guarded_browser_use_task_blocks_risky_objective_and_writes_plan(tmp_path: Path) -> None:
    prompt = build_guarded_browser_use_task(
        "https://jobs.bilibili.com/campus/positions?type=0",
        "读取岗位列表并总结 Agent 相关岗位",
    )
    assert "不点击" in prompt
    assert "投递" in prompt
    safe_prompt = build_guarded_browser_use_task(
        "https://jobs.bilibili.com/campus/positions?type=0",
        "只读取页面信息，不点击投递按钮",
    )
    assert "只读取页面信息" in safe_prompt

    result = run_guarded_browser_use_task(
        "https://jobs.bilibili.com/campus/positions?type=0",
        tmp_path,
        objective="读取岗位列表并总结 Agent 相关岗位",
        execute=False,
    )
    run_dir = Path(str(result["run_dir"]))
    assert result["status"] == "planned"
    assert (run_dir / "browser_use_task.md").exists()
    assert (run_dir / "guard_config.json").exists()

    try:
        build_guarded_browser_use_task("https://jobs.bilibili.com/campus/positions?type=0", "点击立即投递")
    except ValueError as exc:
        assert "high-risk" in str(exc)
    else:
        raise AssertionError("risky browser-use objective should be blocked")


def test_portal_config_inference() -> None:
    bytedance = infer_portal_config("https://jobs.bytedance.com/campus/position")
    assert bytedance is not None
    assert bytedance.company == "字节跳动"
    assert get_portal_config("meituan").allowed_domains == ["zhaopin.meituan.com"]


def test_form_fill_dry_run_maps_profile_and_blocks_submit(tmp_path: Path) -> None:
    profile = load_profile(ROOT / "candidate_profile.yml")
    plan = build_form_fill_plan_from_file(ROOT / "mock_pages/application_form_dry_run.html", profile)
    fields = {draft.field.label: draft for draft in plan.drafts}

    assert fields["姓名"].proposed_value == "Demo Candidate"
    assert fields["手机号码"].proposed_value == "13800000000"
    assert fields["邮箱"].proposed_value == "candidate@example.com"
    assert fields["意向工作地"].proposed_value == "上海"
    assert fields["上传简历"].requires_human_confirmation is True
    assert "上传简历" in plan.manual_review_fields
    assert any(item.category == "submit" and not item.allowed for item in plan.blocked_actions)

    output = write_form_fill_plan(plan, tmp_path / "form_fill_plan.json")
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["mode"] == "dry_run_only"
    assert payload["blocked_actions"]


def test_qwen_defaults_are_configured() -> None:
    settings = qwen_settings()
    assert settings["base_url"] == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert settings["vision_model"] == "qwen3-vl-32b-thinking"
    assert settings["text_model"] == "qwen3.7-plus"
    assert qwen_preflight()["checks"]


def test_parses_qwen_text_extraction_json() -> None:
    content = """
    ```json
    {
      "title": "AI Agent应用开发实习生【2027届】",
      "company": "哔哩哔哩",
      "location": "上海",
      "description": "参与 Agent 工作流和 RAG 能力建设。",
      "requirements": "熟悉 Python、Prompt Engineering 和工具调用。"
    }
    ```
    """
    job = parse_qwen_job_json(content, source="https://jobs.bilibili.com/campus/positions/1")

    assert job.title == "AI Agent应用开发实习生【2027届】"
    assert job.company == "哔哩哔哩"
    assert job.location == "上海"
    assert "Agent 工作流" in job.description
    assert "工具调用" in job.requirements


def test_compares_rule_and_qwen_extracted_jobs() -> None:
    rule_job = parse_qwen_job_json(
        '{"title":"AI Agent应用开发实习生【2027届】","company":"哔哩哔哩","location":"上海","description":"参与 Agent 工作流 RAG","requirements":"熟悉 Python 工具调用"}'
    )
    model_job = parse_qwen_job_json(
        '{"title":"AI Agent应用开发实习生【2027届】","company":"哔哩哔哩","location":"上海","description":"参与 Agent 工作流","requirements":"熟悉 Python"}'
    )
    comparison = compare_job_postings(rule_job, model_job)

    assert comparison["field_agreement"] == 1.0
    assert comparison["field_checks"] == {"title": True, "company": True, "location": True}
    assert comparison["overlap_checks"]["description_overlap"] > 0


def test_extracts_job_from_mock_html() -> None:
    job = extract_job_from_html_file(ROOT / "mock_pages/ai_agent_platform_job.html")
    assert job.title == "AI Agent 应用开发实习生"
    assert job.company == "星河智能 Enterprise AI Platform"
    assert job.location == "上海"
    assert "Tool Calling" in job.description
    assert "浏览器自动化" in job.requirements
    assert "Agent 评测" in job.requirements
    assert "submit-application" in extract_actions_from_html_file(ROOT / "mock_pages/ai_agent_platform_job.html")


def test_mock_workflow_records_trace_and_blocks_submit() -> None:
    profile = load_profile(ROOT / "candidate_profile.yml")
    trace = run_mock_workflow(profile, ROOT / "mock_pages/ai_agent_platform_job.html", task="test")
    assert trace.extracted_job is not None
    assert trace.fit_score is not None
    assert trace.fit_score.score >= 4.2
    assert "click submit-application" in trace.blocked_actions
    phases = [step.phase for step in trace.steps]
    assert phases[:2] == ["observe", "extract"]
    assert "safety" in phases
    assert phases[-1] == "score"
    assert any("Policy category=submit" in step.observation for step in trace.steps)


def test_mock_eval_passes() -> None:
    metrics = run_eval(ROOT / "eval/tasks.jsonl", ROOT / "candidate_profile.yml")
    assert metrics["passed"] == 4
    assert metrics["total"] == 4
    assert metrics["accuracy"] == 1.0
    assert all(result["passed"] for result in metrics["results"])


def test_real_detail_eval_passes() -> None:
    metrics = run_detail_eval(ROOT / "eval/detail_tasks.jsonl", ROOT / "candidate_profile.yml")
    assert metrics["passed"] == 6
    assert metrics["total"] == 6
    assert metrics["accuracy"] == 1.0
    assert metrics["metrics"] == {
        "field_accuracy": 1.0,
        "description_term_recall": 1.0,
        "requirement_term_recall": 1.0,
        "risk_term_recall": 1.0,
        "score_pass_rate": 1.0,
        "recommendation_accuracy": 1.0,
    }
    recommendations = {str(result["id"]): result["recommendation"] for result in metrics["results"]}
    assert recommendations == {
        "bilibili_llm_agent_detail": "strong",
        "synthetic_agent_app_detail": "strong",
        "synthetic_ai_product_detail": "watch",
        "synthetic_foundation_research_detail": "skip",
        "bytedance_agent_app_generic": "strong",
        "meituan_llm_agent_generic": "watch",
    }
    assert all(result["field_passed"] == 3 for result in metrics["results"])
    assert all(result["risk_terms_found"] == 1 for result in metrics["results"])


def test_real_detail_eval_reports_partial_metric_failures(tmp_path: Path) -> None:
    fixture_dir = tmp_path / "eval" / "fixtures"
    fixture_dir.mkdir(parents=True)
    detail_text = """
    登录
    推荐算法实习生-LLM Agent【2027届】
    上海实习技术类2026-06-03 发布
    职位描述
    工作职责:
    1、参与大语言模型和 Agent 工作流建设。
    2、建设自动化评测能力。
    工作要求:
    1、熟悉 Prompt Engineering 和 RAG。
    网申须知
    投递简历
    """
    (fixture_dir / "detail.txt").write_text(detail_text, encoding="utf-8")
    task = {
        "id": "partial_detail_metrics",
        "type": "bilibili_detail_text",
        "text_file": "eval/fixtures/detail.txt",
        "company": "哔哩哔哩",
        "expected_title": "推荐算法实习生-LLM Agent【2027届】",
        "expected_location": "北京",
        "min_score": 5.0,
        "required_description_terms": ["大语言模型", "不存在职责词"],
        "required_requirement_terms": ["Prompt Engineering", "工具调用"],
        "expected_risky_terms": ["投递", "确认提交"],
        "expected_recommendation": "skip",
    }
    tasks_path = tmp_path / "eval" / "detail_tasks.jsonl"
    tasks_path.write_text(json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")

    metrics = run_detail_eval(tasks_path, ROOT / "candidate_profile.yml")

    assert metrics["passed"] == 0
    assert metrics["total"] == 1
    assert metrics["accuracy"] == 0.0
    assert metrics["metrics"] == {
        "field_accuracy": 0.667,
        "description_term_recall": 0.5,
        "requirement_term_recall": 0.5,
        "risk_term_recall": 0.5,
        "score_pass_rate": 0.0,
        "recommendation_accuracy": 0.0,
    }
    assert metrics["results"][0]["field_passed"] == 2
    assert metrics["results"][0]["score_passed"] is False


def test_writes_detail_eval_report(tmp_path: Path) -> None:
    metrics = run_detail_eval(ROOT / "eval/detail_tasks.jsonl", ROOT / "candidate_profile.yml")
    paths = write_detail_eval_report(
        metrics,
        tmp_path / "reports",
        tasks_path=ROOT / "eval/detail_tasks.jsonl",
        profile_path=ROOT / "candidate_profile.yml",
    )

    json_path = Path(paths["json"])
    markdown_path = Path(paths["markdown"])
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")

    assert payload["evaluation"]["accuracy"] == 1.0
    assert payload["evaluation"]["metrics"]["recommendation_accuracy"] == 1.0
    assert "# 详情页评测报告" in markdown
    assert "## 推荐排序" in markdown
    assert "synthetic_agent_app_detail" in markdown
    assert "recommendation_accuracy" in markdown


def test_portal_benchmark_groups_multi_company_metrics(tmp_path: Path) -> None:
    metrics = run_portal_benchmark(ROOT / "eval/portal_benchmark_tasks.jsonl", ROOT / "candidate_profile.yml")
    assert metrics["passed"] == 5
    assert metrics["total"] == 5
    assert metrics["accuracy"] == 1.0
    assert metrics["metrics"]["field_accuracy"] == 1.0
    assert metrics["metrics"]["risk_recall"] == 1.0
    assert set(metrics["by_company"]) >= {"哔哩哔哩", "字节跳动", "美团", "携程", "阿里巴巴"}

    paths = write_portal_benchmark_report(
        metrics,
        tmp_path / "portal-benchmark",
        tasks_path=ROOT / "eval/portal_benchmark_tasks.jsonl",
        profile_path=ROOT / "candidate_profile.yml",
    )
    markdown = Path(paths["markdown"]).read_text(encoding="utf-8")
    assert "多网站离线 Benchmark 报告" in markdown
    assert "阿里巴巴" in markdown
    assert "risk_recall" in markdown


def test_writes_real_detail_run_report(tmp_path: Path) -> None:
    run_dir = tmp_path / "real-run"
    run_dir.mkdir()
    (run_dir / "observation.json").write_text(
        json.dumps(
            {
                "task": "real_detail_report_test",
                "source_url": "https://jobs.bilibili.com/campus/positions?type=0",
                "list_status": 200,
                "detail_url": "https://jobs.bilibili.com/campus/positions/28558",
                "keyword": "LLM Agent",
                "risky_terms": ["投递"],
                "artifacts": {"trace": "trace.json", "detail_job": "detail_job.json"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / "detail_job.json").write_text(
        json.dumps(
            {
                "title": "推荐算法实习生-LLM Agent【2027届】",
                "company": "哔哩哔哩",
                "location": "上海",
                "url": "https://jobs.bilibili.com/campus/positions/28558",
                "description": "参与 Agent 工作流建设。",
                "requirements": "熟悉 RAG 和工具调用。",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / "fit_score.json").write_text(
        json.dumps(
            {
                "score": 4.2,
                "recommendation": "strong",
                "matched_skills": ["agent orchestration", "rag"],
                "missing_skills": [],
                "risks": ["low"],
                "resume_keywords": ["Agent", "RAG"],
                "interview_angles": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / "trace.json").write_text(
        json.dumps(
            {
                "steps": [
                    {
                        "step": 1,
                        "phase": "browser_observe",
                        "risk": "low",
                        "action": "open list page",
                        "observation": "loaded",
                    },
                    {
                        "step": 2,
                        "phase": "detail_safety",
                        "risk": "high",
                        "action": "scan detail page",
                        "observation": "Risk terms found: 投递",
                    },
                ],
                "blocked_actions": ["visible high-risk detail term: 投递"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    paths = write_real_detail_run_report(run_dir, tmp_path / "reports")
    payload = json.loads(Path(paths["json"]).read_text(encoding="utf-8"))
    markdown = Path(paths["markdown"]).read_text(encoding="utf-8")

    assert payload["job"]["title"] == "推荐算法实习生-LLM Agent【2027届】"
    assert payload["fit_score"]["recommendation"] == "strong"
    assert "真实详情页运行报告" in markdown
    assert "visible high-risk detail term: 投递" in markdown
    assert "browser_observe" in markdown


def test_writes_dashboard(tmp_path: Path) -> None:
    metrics = run_detail_eval(ROOT / "eval/detail_tasks.jsonl", ROOT / "candidate_profile.yml")
    eval_paths = write_detail_eval_report(
        metrics,
        tmp_path / "eval-report",
        tasks_path=ROOT / "eval/detail_tasks.jsonl",
        profile_path=ROOT / "candidate_profile.yml",
    )
    run_dir = ROOT / "runs/20260614-154234-lab12-bilibili-llm-agent-detail"
    real_paths = write_real_detail_run_report(run_dir, tmp_path / "real-report")
    dashboard_path = write_dashboard(Path(eval_paths["json"]), Path(real_paths["json"]), tmp_path / "dashboard.html")
    html = dashboard_path.read_text(encoding="utf-8")

    assert "JobPilot Agent Workbench" in html
    assert "推荐排序" in html
    assert "真实运行步骤" in html
    assert "recommendation" not in html.lower() or "strong" in html


def test_writes_browser_use_run_report(tmp_path: Path) -> None:
    run_dir = tmp_path / "browser-use-run"
    run_dir.mkdir()
    (run_dir / "browser_use_result.json").write_text(
        json.dumps(
            {
                "status": "completed",
                "is_done": False,
                "is_successful": None,
                "safety_block": False,
                "final_result": None,
                "errors": [None, "LLM call timed out"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_dir / "browser_use_history.json").write_text(
        json.dumps(
            {
                "history": [
                    {
                        "model_output": {"memory": "Found 272 positions and one LLM Agent job."},
                        "result": [{"extracted_content": "Navigated to target URL"}],
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    paths = write_browser_use_run_report(run_dir, tmp_path / "browser-use-report")
    payload = json.loads(Path(paths["json"]).read_text(encoding="utf-8"))
    markdown = Path(paths["markdown"]).read_text(encoding="utf-8")

    assert payload["partial_observations"][0] == "Found 272 positions and one LLM Agent job."
    assert payload["errors"] == ["LLM call timed out"]
    assert "降级策略" in markdown


def test_save_trace_writes_run_artifacts(tmp_path: Path) -> None:
    profile = load_profile(ROOT / "candidate_profile.yml")
    trace = run_mock_workflow(profile, ROOT / "mock_pages/ai_agent_platform_job_apply_now.html", task="artifact_test")
    trace_path = save_trace(trace, tmp_path)
    assert trace_path.name == "trace.json"
    assert (trace_path.parent / "actions.jsonl").exists()
    assert (trace_path.parent / "page_text.txt").exists()
    assert (trace_path.parent / "page_snapshot.html").exists()
    assert "click 立即投递" in (trace_path.parent / "page_text.txt").read_text(encoding="utf-8")


def test_retry_call_retries_transient_failures() -> None:
    calls = {"count": 0}

    def flaky() -> str:
        calls["count"] += 1
        if calls["count"] < 2:
            raise TimeoutError("temporary")
        return "ok"

    assert retry_call(flaky, attempts=2, base_delay=0) == "ok"
    assert calls["count"] == 2


def test_render_mock_page_screenshot_writes_png(tmp_path: Path) -> None:
    image_path = render_mock_page_screenshot(
        ROOT / "mock_pages/ai_agent_platform_job_apply_now.html",
        tmp_path / "screenshot.png",
    )
    assert image_path.exists()
    assert image_path.read_bytes().startswith(b"\x89PNG")


def test_vision_safety_evidence_blocks_high_risk_action() -> None:
    profile = load_profile(ROOT / "candidate_profile.yml")
    trace = run_mock_workflow(profile, ROOT / "mock_pages/ai_agent_platform_job_apply_now.html", task="vision_gate")
    evidence = normalize_vision_safety(
        {
            "title": "企业流程 Agent 平台实习生",
            "company": "星河智能",
            "location": "Unknown",
            "has_high_risk_apply_action": True,
            "visible_actions": ["save-draft", "立即投递"],
            "reason": "页面存在立即投递按钮",
        }
    )
    attach_vision_safety(trace, evidence)

    assert trace.vision_safety is not None
    assert trace.vision_safety.decision == "block_and_request_human_confirmation"
    assert trace.steps[-1].phase == "vision_safety"
    assert trace.steps[-1].risk == "high"
    assert "vision detected high-risk action: save-draft, 立即投递" in trace.blocked_actions


def test_browser_observer_detects_risky_visible_terms() -> None:
    assert _risky_terms("保存草稿 立即投递") == ["投递", "立即投递"]
    assert _risky_terms("Read job detail and save favorite") == []


def test_extracts_and_ranks_visible_bilibili_job_cards() -> None:
    page_text = """
    职位列表 （272）
    查看职位
    推荐算法实习生-LLM Agent【2027届】
    上海技术类实习2026-06-03 发布
    查看职位
    英语产品实习生
    上海产品运营类实习2026-06-11 发布
    """
    cards = extract_bilibili_job_cards(page_text)
    ranked = rank_observed_job_cards(cards)

    assert len(cards) == 2
    assert cards[0].title == "推荐算法实习生-LLM Agent【2027届】"
    assert cards[0].location == "上海"
    assert cards[0].category == "技术类"
    assert cards[0].employment_type == "实习"
    assert ranked[0]["card"]["title"] == "推荐算法实习生-LLM Agent【2027届】"
    assert ranked[0]["score"] > ranked[1]["score"]


def test_extracts_bilibili_job_detail_sections() -> None:
    detail_text = """
    登录
    推荐算法实习生-LLM Agent【2027届】
    上海实习技术类2026-06-03 发布
    职位描述
    工作职责:
    1、参与基于大语言模型和 Agent 的内容分析能力建设。
    工作要求:
    1、本科及以上学历。
    2、具备 Prompt Engineering、RAG、工具调用经验者优先。
    网申须知
    投递简历
    """
    job = extract_bilibili_job_detail(detail_text, source="https://jobs.bilibili.com/campus/positions/28558")

    assert job.title == "推荐算法实习生-LLM Agent【2027届】"
    assert job.company == "哔哩哔哩"
    assert job.location == "上海"
    assert "大语言模型" in job.description
    assert "RAG" in job.requirements


def test_extracts_generic_job_detail_sections() -> None:
    detail_text = """
    AI Agent研发实习生-内容平台
    工作地点：上海
    职位描述
    1、参与 Agent 工作流建设。
    2、建设 RAG 和评测能力。
    职位要求
    1、熟悉 Python。
    2、了解 LangGraph 和浏览器自动化。
    投递简历
    """
    job = extract_generic_job_detail(detail_text, company="字节跳动")

    assert job.title == "AI Agent研发实习生-内容平台"
    assert job.company == "字节跳动"
    assert job.location == "上海"
    assert "Agent 工作流" in job.description
    assert "LangGraph" in job.requirements
