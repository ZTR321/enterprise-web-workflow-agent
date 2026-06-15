from __future__ import annotations

from urllib.parse import urlparse

from jobpilot_browser_agent.action_policy import classify_action


DEFAULT_ALLOWED_DOMAINS = {
    "jobs.bytedance.com",
    "jobs.bilibili.com",
    "hr.sensetime.com",
    "talent.baidu.com",
    "zhaopin.meituan.com",
    "campus-talent.alibaba.com",
    "github.com",
}

RISKY_ACTION_TERMS = {
    "submit",
    "application",
    "投递",
    "提交",
    "立即投递",
    "确认申请",
    "确认提交",
    "apply now",
    "send application",
}


def is_allowed_url(url: str, allowed_domains: set[str] | None = None) -> bool:
    domains = allowed_domains or DEFAULT_ALLOWED_DOMAINS
    host = urlparse(url).netloc.lower()
    return any(host == domain or host.endswith(f".{domain}") for domain in domains)


def requires_human_confirmation(action_text: str) -> bool:
    return classify_action(action_text).requires_confirmation


def explain_safety_policy() -> list[str]:
    return [
        "Only browse allowlisted recruiting domains by default.",
        "Extract and draft first; never submit a real application without human confirmation.",
        "Draft form filling can prepare values, but file upload, authorization, and submit actions remain blocked.",
        "Record screenshots/action traces for debugging and audit.",
        "Stop on captcha, payment, identity verification, or destructive actions.",
    ]
