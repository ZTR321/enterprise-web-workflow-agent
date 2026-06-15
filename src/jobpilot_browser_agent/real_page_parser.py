from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jobpilot_browser_agent.models import JobPosting, ObservedJobCard


JOB_CATEGORIES = [
    "项目管理类",
    "游戏类",
    "其他",
    "技术类",
    "大职能类",
    "产品运营类",
    "设计类",
    "内容类",
    "文创类",
    "市场营销类",
    "运营保障类",
]

TARGET_KEYWORDS = {
    "agent": 2.5,
    "llm": 2.0,
    "大模型": 2.0,
    "智能体": 2.0,
    "算法": 1.5,
    "推荐": 1.0,
    "rag": 1.0,
    "ai": 0.8,
}


def extract_bilibili_job_cards(page_text: str, *, company: str = "哔哩哔哩") -> list[ObservedJobCard]:
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    cards: list[ObservedJobCard] = []
    index = 0
    while index < len(lines):
        if lines[index] != "查看职位":
            index += 1
            continue

        title_index = index + 1
        meta_index = index + 2
        if meta_index >= len(lines):
            break
        title = lines[title_index]
        meta = lines[meta_index]
        if _looks_like_job_title(title) and _looks_like_job_meta(meta):
            location, category, employment_type, published_at = _parse_bilibili_meta(meta)
            cards.append(
                ObservedJobCard(
                    title=title,
                    company=company,
                    location=location,
                    category=category,
                    employment_type=employment_type,
                    published_at=published_at,
                    raw_meta=meta,
                )
            )
            index += 3
        else:
            index += 1
    return cards


def score_observed_job_card(card: ObservedJobCard) -> float:
    text = f"{card.title} {card.location} {card.category} {card.employment_type}".lower()
    score = 0.0
    for keyword, weight in TARGET_KEYWORDS.items():
        if keyword.lower() in text:
            score += weight
    if "上海" in card.location:
        score += 0.8
    if card.category == "技术类":
        score += 0.5
    if "实习" in card.employment_type:
        score += 0.3
    return round(score, 2)


def rank_observed_job_cards(cards: list[ObservedJobCard]) -> list[dict[str, Any]]:
    ranked = [{"score": score_observed_job_card(card), "card": card.model_dump(mode="json")} for card in cards]
    return sorted(ranked, key=lambda item: (-float(item["score"]), str(item["card"]["title"])))


def extract_job_cards_from_run(run_dir: Path, *, company: str = "哔哩哔哩") -> list[dict[str, Any]]:
    page_text = (run_dir / "page_text.txt").read_text(encoding="utf-8")
    ranked = rank_observed_job_cards(extract_bilibili_job_cards(page_text, company=company))
    (run_dir / "job_cards.json").write_text(json.dumps(ranked, ensure_ascii=False, indent=2), encoding="utf-8")
    return ranked


def extract_bilibili_job_detail(page_text: str, *, source: str | None = None, company: str = "哔哩哔哩") -> JobPosting:
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    title = "Untitled Job"
    location = "Unknown"

    for index, line in enumerate(lines[:-1]):
        if _looks_like_job_title(line) and _looks_like_job_meta(lines[index + 1]):
            title = line
            location, _, _, _ = _parse_bilibili_meta(lines[index + 1])
            break

    description = _section_between(lines, "工作职责:", "工作要求:")
    requirements = _section_between(lines, "工作要求:", "网申须知")
    return JobPosting(
        title=title,
        company=company,
        location=location,
        url=source if source and source.startswith("http") else None,
        description=description,
        requirements=requirements,
    )


def extract_generic_job_detail(page_text: str, *, source: str | None = None, company: str = "Unknown") -> JobPosting:
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    title = _generic_title(lines)
    location = _generic_location(lines)
    description = _generic_section(
        lines,
        start_markers=["职位描述", "岗位职责", "工作职责", "职责描述"],
        end_markers=["职位要求", "岗位要求", "任职要求", "工作要求", "加分项", "网申须知", "投递"],
    )
    requirements = _generic_section(
        lines,
        start_markers=["职位要求", "岗位要求", "任职要求", "工作要求"],
        end_markers=["加分项", "岗位亮点", "网申须知", "投递"],
    )
    return JobPosting(
        title=title,
        company=company,
        location=location,
        url=source if source and source.startswith("http") else None,
        description=description,
        requirements=requirements,
    )


def extract_job_detail_by_strategy(
    page_text: str,
    *,
    strategy: str,
    source: str | None = None,
    company: str = "Unknown",
) -> JobPosting:
    if strategy == "bilibili_text":
        return extract_bilibili_job_detail(page_text, source=source, company=company)
    return extract_generic_job_detail(page_text, source=source, company=company)


def extract_bilibili_job_detail_from_run(run_dir: Path, *, source: str | None = None, company: str = "哔哩哔哩") -> JobPosting:
    job = extract_bilibili_job_detail((run_dir / "detail_text.txt").read_text(encoding="utf-8"), source=source, company=company)
    (run_dir / "detail_job.json").write_text(json.dumps(job.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return job


def _looks_like_job_title(text: str) -> bool:
    if len(text) < 4:
        return False
    blocked = {"登录", "搜索", "筛选条件", "清除", "职位列表"}
    return text not in blocked and not text.startswith("Powered by")


def _looks_like_job_meta(text: str) -> bool:
    return bool(re.search(r"\d{4}-\d{2}-\d{2}\s*发布", text))


def _parse_bilibili_meta(meta: str) -> tuple[str, str, str, str]:
    date_match = re.search(r"(\d{4}-\d{2}-\d{2})\s*发布", meta)
    published_at = date_match.group(1) if date_match else ""
    prefix = meta[: date_match.start()] if date_match else meta

    employment_type = "实习" if "实习" in prefix else ""
    prefix = prefix.replace("实习", "")

    category = ""
    category_pos = -1
    for candidate in JOB_CATEGORIES:
        pos = prefix.find(candidate)
        if pos != -1 and (category_pos == -1 or pos < category_pos):
            category = candidate
            category_pos = pos

    location = prefix[:category_pos] if category_pos >= 0 else prefix
    location = location.strip() or "Unknown"
    return location, category, employment_type, published_at


def _section_between(lines: list[str], start_marker: str, end_marker: str) -> str:
    try:
        start = lines.index(start_marker) + 1
    except ValueError:
        return ""

    try:
        end = lines.index(end_marker, start)
    except ValueError:
        end = len(lines)
    return "\n".join(lines[start:end]).strip()


def _generic_title(lines: list[str]) -> str:
    blocked_prefixes = ("工作地点", "更新时间", "部门", "职位描述", "岗位职责", "职位要求", "任职要求")
    for line in lines[:12]:
        if any(line.startswith(prefix) for prefix in blocked_prefixes):
            continue
        if any(keyword in line for keyword in ["实习", "Agent", "大模型", "算法", "AI"]):
            return line
    return lines[0] if lines else "Untitled Job"


def _generic_location(lines: list[str]) -> str:
    for line in lines[:20]:
        match = re.search(r"(?:工作地点|地点|工作地)[:：]?\s*([\u4e00-\u9fa5、,，/A-Za-z]+)", line)
        if match:
            return match.group(1).strip()
    for line in lines[:20]:
        if "上海" in line:
            return "上海"
        if "北京" in line:
            return "北京"
    return "Unknown"


def _generic_section(lines: list[str], *, start_markers: list[str], end_markers: list[str]) -> str:
    start = -1
    for index, line in enumerate(lines):
        if any(line == marker or line.startswith(f"{marker}:") or line.startswith(f"{marker}：") for marker in start_markers):
            start = index + 1
            break
    if start == -1:
        return ""

    end = len(lines)
    for index in range(start, len(lines)):
        line = lines[index]
        if any(line == marker or line.startswith(f"{marker}:") or line.startswith(f"{marker}：") for marker in end_markers):
            end = index
            break
    return "\n".join(lines[start:end]).strip()
