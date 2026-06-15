from __future__ import annotations

from enum import StrEnum
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from jobpilot_browser_agent.safety import is_allowed_url


class ExtractionStrategy(StrEnum):
    BILIBILI_TEXT = "bilibili_text"
    GENERIC_LLM = "generic_llm"
    MANUAL_REVIEW = "manual_review"


class PortalConfig(BaseModel):
    name: str
    company: str
    allowed_domains: list[str]
    list_url: str
    strategy: ExtractionStrategy = ExtractionStrategy.GENERIC_LLM
    list_card_hint: str = ""
    detail_hint: str = ""
    risk_terms: list[str] = Field(default_factory=lambda: ["投递", "提交", "立即投递", "apply", "submit"])


DEFAULT_PORTALS: dict[str, PortalConfig] = {
    "bilibili": PortalConfig(
        name="bilibili",
        company="哔哩哔哩",
        allowed_domains=["jobs.bilibili.com"],
        list_url="https://jobs.bilibili.com/campus/positions?type=0",
        strategy=ExtractionStrategy.BILIBILI_TEXT,
        list_card_hint=".bili-item-card",
        detail_hint="工作职责 / 工作要求 / 网申须知",
    ),
    "bytedance": PortalConfig(
        name="bytedance",
        company="字节跳动",
        allowed_domains=["jobs.bytedance.com"],
        list_url="https://jobs.bytedance.com/campus/position",
        strategy=ExtractionStrategy.GENERIC_LLM,
        list_card_hint="职位卡片、职位 ID、工作城市、职位类型",
        detail_hint="职位描述 / 职位要求",
    ),
    "meituan": PortalConfig(
        name="meituan",
        company="美团",
        allowed_domains=["zhaopin.meituan.com"],
        list_url="https://zhaopin.meituan.com/web/campus",
        strategy=ExtractionStrategy.GENERIC_LLM,
        list_card_hint="岗位名称、工作地点、部门",
        detail_hint="岗位职责 / 岗位基本要求 / 岗位亮点",
    ),
}


def get_portal_config(name: str) -> PortalConfig:
    try:
        return DEFAULT_PORTALS[name]
    except KeyError as exc:
        raise KeyError(f"unknown portal: {name}") from exc


def infer_portal_config(url: str) -> PortalConfig | None:
    host = urlparse(url).netloc.lower()
    for portal in DEFAULT_PORTALS.values():
        if any(host == domain or host.endswith(f".{domain}") for domain in portal.allowed_domains):
            return portal
    return None


def assert_portal_url_allowed(url: str, portal: PortalConfig | None = None) -> None:
    if portal:
        host = urlparse(url).netloc.lower()
        if not any(host == domain or host.endswith(f".{domain}") for domain in portal.allowed_domains):
            raise ValueError(f"url host {host} is not allowed for portal {portal.name}")
        return
    if not is_allowed_url(url):
        raise ValueError(f"blocked by domain allowlist: {url}")
