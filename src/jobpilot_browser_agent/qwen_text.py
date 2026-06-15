from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jobpilot_browser_agent.models import JobPosting
from jobpilot_browser_agent.qwen_provider import qwen_api_key, qwen_settings
from jobpilot_browser_agent.real_page_parser import extract_bilibili_job_detail
from jobpilot_browser_agent.retry import retry_call


JOB_EXTRACTION_PROMPT = """你是企业招聘网页 Agent 的岗位抽取器。

请从用户提供的招聘详情页可见文本中，抽取岗位信息，并严格输出 JSON。

输出 JSON schema:
{
  "title": "岗位标题",
  "company": "公司名",
  "location": "工作地点",
  "description": "岗位职责，保留关键条目",
  "requirements": "岗位要求，保留关键条目"
}

约束：
1. 只根据输入文本抽取，不要编造。
2. 如果字段缺失，用 "Unknown"。
3. 不要输出 Markdown，不要输出解释文字。
"""


def extract_job_with_qwen_text(
    page_text: str,
    *,
    source: str | None = None,
    company: str = "Unknown",
) -> dict[str, Any]:
    api_key = qwen_api_key()
    if not api_key:
        raise RuntimeError("Missing DASHSCOPE_API_KEY or BAILIAN_API_KEY in .env")

    settings = qwen_settings()
    prompt = build_job_extraction_prompt(page_text, company=company)
    response = retry_call(
        lambda: _call_qwen_text(
            api_key=api_key,
            base_url=str(settings["base_url"]),
            model=str(settings["text_model"]),
            prompt=prompt,
        ),
        attempts=3,
        retry_exceptions=(Exception,),
    )
    content = _message_content(response)
    parsed = parse_qwen_job_json(content, source=source, default_company=company)
    return {
        "model": str(settings["text_model"]),
        "base_url": str(settings["base_url"]),
        "prompt": prompt,
        "content": content,
        "job": parsed,
        "raw_response": _dump_response(response),
    }


def extract_job_with_qwen_text_from_run(run_dir: Path, *, company: str = "哔哩哔哩") -> dict[str, Any]:
    observation = json.loads((run_dir / "observation.json").read_text(encoding="utf-8"))
    detail_text = (run_dir / "detail_text.txt").read_text(encoding="utf-8")
    source = observation.get("detail_url")
    rule_job = extract_bilibili_job_detail(detail_text, source=source, company=company)
    result = extract_job_with_qwen_text(detail_text, source=source, company=company)
    model_job = result["job"]
    comparison = compare_job_postings(rule_job, model_job)

    (run_dir / "qwen_text_prompt.txt").write_text(result["prompt"], encoding="utf-8")
    (run_dir / "qwen_text_response.json").write_text(
        json.dumps(
            {
                "model": result["model"],
                "base_url": result["base_url"],
                "content": result["content"],
                "job": model_job.model_dump(mode="json"),
                "raw_response": result["raw_response"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (run_dir / "qwen_rule_comparison.json").write_text(
        json.dumps(comparison, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {"rule_job": rule_job, "model_job": model_job, "comparison": comparison, "run_dir": run_dir}


def build_job_extraction_prompt(page_text: str, *, company: str = "Unknown") -> str:
    trimmed = page_text[:12000]
    return f"{JOB_EXTRACTION_PROMPT}\n\n默认公司名：{company}\n\n招聘详情页文本：\n{trimmed}"


def parse_qwen_job_json(content: str, *, source: str | None = None, default_company: str = "Unknown") -> JobPosting:
    parsed = _best_effort_json(content)
    if not isinstance(parsed, dict):
        raise ValueError("Qwen text response did not contain a JSON object")

    return JobPosting(
        title=str(parsed.get("title") or "Unknown").strip() or "Unknown",
        company=str(parsed.get("company") or default_company).strip() or default_company,
        location=str(parsed.get("location") or "Unknown").strip() or "Unknown",
        url=source if source and source.startswith("http") else None,
        description=str(parsed.get("description") or "").strip(),
        requirements=str(parsed.get("requirements") or "").strip(),
    )


def compare_job_postings(rule_job: JobPosting, model_job: JobPosting) -> dict[str, Any]:
    field_checks = {
        "title": rule_job.title == model_job.title,
        "company": rule_job.company == model_job.company,
        "location": rule_job.location == model_job.location,
    }
    overlap_checks = {
        "description_overlap": _term_overlap(rule_job.description, model_job.description),
        "requirements_overlap": _term_overlap(rule_job.requirements, model_job.requirements),
    }
    return {
        "field_checks": field_checks,
        "field_agreement": round(sum(field_checks.values()) / len(field_checks), 3),
        "overlap_checks": overlap_checks,
        "rule_job": rule_job.model_dump(mode="json"),
        "model_job": model_job.model_dump(mode="json"),
    }


def _call_qwen_text(*, api_key: str, base_url: str, model: str, prompt: str) -> Any:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url)
    return client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )


def _message_content(response: Any) -> str:
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError):
        return str(response)
    return str(content).strip()


def _best_effort_json(content: str) -> Any:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.removeprefix("json").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end >= start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _dump_response(response: Any) -> Any:
    if hasattr(response, "model_dump"):
        try:
            return response.model_dump(mode="json")
        except TypeError:
            return response.model_dump()
    return str(response)


def _term_overlap(left: str, right: str) -> float:
    left_terms = {term for term in _split_terms(left) if len(term) >= 2}
    right_terms = {term for term in _split_terms(right) if len(term) >= 2}
    if not left_terms:
        return 0.0
    return round(len(left_terms & right_terms) / len(left_terms), 3)


def _split_terms(text: str) -> list[str]:
    normalized = text.replace("，", " ").replace("。", " ").replace("、", " ").replace("\n", " ")
    return [part.strip().lower() for part in normalized.split() if part.strip()]
