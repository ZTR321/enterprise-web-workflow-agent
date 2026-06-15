from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from jobpilot_browser_agent.models import CandidateProfile, FitScore, JobPosting


AGENT_SKILL_GROUPS: dict[str, list[str]] = {
    "agent orchestration": ["agent", "智能体", "langgraph", "workflow", "工作流", "多智能体", "multi-agent"],
    "tool calling": ["tool calling", "function calling", "工具调用", "api", "mcp", "skill"],
    "rag": ["rag", "检索增强", "知识库", "embedding", "向量", "召回", "rerank"],
    "memory": ["memory", "记忆", "长期记忆", "agent memory", "上下文工程", "context engineering"],
    "evaluation": ["评测", "evaluation", "benchmark", "测试", "质量", "成功率", "回归"],
    "browser automation": ["browser", "浏览器", "playwright", "selenium", "网页", "表单", "自动化"],
    "llm engineering": ["大模型", "llm", "prompt", "sft", "lora", "微调", "qwen", "deepseek"],
    "python engineering": ["python", "fastapi", "streamlit", "pydantic", "sqlite", "docker"],
}

HARD_GATES = ["博士", "顶会", "acl", "neurips", "iclr", "cvpr", "cuda", "triton", "c++"]


def _lower_join(values: list[str] | tuple[str, ...]) -> str:
    return "\n".join(str(v) for v in values if v).lower()


def load_profile(path: Path) -> CandidateProfile:
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return CandidateProfile.model_validate(data)


def parse_job_text(text: str, *, url: str | None = None) -> JobPosting:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = lines[0] if lines else "Untitled Job"
    company = "Unknown"
    location = "Unknown"
    for line in lines[:10]:
        if line.lower().startswith("company:"):
            company = line.split(":", 1)[1].strip() or company
        if line.lower().startswith("location:"):
            location = line.split(":", 1)[1].strip() or location
    return JobPosting(
        title=title,
        company=company,
        location=location,
        url=url,
        description=text,
        requirements=text,
    )


def score_job(profile: CandidateProfile, job: JobPosting) -> FitScore:
    job_text = _lower_join([job.title, job.company, job.location, job.description, job.requirements])
    profile_text = _lower_join(profile.core_skills + profile.proof_points + profile.target_roles)

    matched_groups: list[str] = []
    missing_groups: list[str] = []
    resume_keywords: list[str] = []

    for group, keywords in AGENT_SKILL_GROUPS.items():
        job_hits = [kw for kw in keywords if kw.lower() in job_text]
        profile_hits = [kw for kw in keywords if kw.lower() in profile_text]
        if job_hits and profile_hits:
            matched_groups.append(group)
            resume_keywords.extend(job_hits[:3])
        elif job_hits:
            missing_groups.append(group)
            resume_keywords.extend(job_hits[:2])

    score = 2.2 + min(1.7, len(matched_groups) * 0.28) - min(1.0, len(missing_groups) * 0.16)
    risks: list[str] = []

    if any(loc.lower() in job.location.lower() or loc.lower() in job_text for loc in profile.preferred_locations):
        score += 0.45
    else:
        risks.append(f"location mismatch or unclear: {job.location}")

    if "实习" in job_text or "intern" in job_text:
        score += 0.35
    else:
        risks.append("internship attribute is unclear")

    hard_gates = [gate for gate in HARD_GATES if gate in job_text]
    if hard_gates:
        score -= min(0.8, 0.16 * len(hard_gates))
        risks.append("hard gates: " + "/".join(hard_gates[:5]))

    score = round(max(1.0, min(5.0, score)), 1)
    if score >= 4.2:
        recommendation = "strong"
    elif score >= 3.6:
        recommendation = "watch"
    else:
        recommendation = "skip"

    return FitScore(
        score=score,
        recommendation=recommendation,
        matched_skills=matched_groups,
        missing_skills=missing_groups,
        risks=risks or ["low"],
        resume_keywords=sorted(set(resume_keywords))[:12],
        interview_angles=[
            "Explain the agent state, tools, and recovery path.",
            "Show how safety gates prevent accidental application submission.",
            "Discuss evaluation: success rate, latency, and manual intervention count.",
        ],
    )
