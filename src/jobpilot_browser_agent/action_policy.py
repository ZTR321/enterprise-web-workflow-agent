from __future__ import annotations

from jobpilot_browser_agent.models import ActionPolicyDecision


READ_ONLY_TERMS = {
    "open",
    "read",
    "view",
    "observe",
    "search",
    "filter",
    "查看",
    "读取",
    "观察",
    "搜索",
    "筛选",
}

FILL_DRAFT_TERMS = {
    "fill",
    "type",
    "input",
    "draft",
    "保存草稿",
    "填写",
    "输入",
    "草稿",
}

UPLOAD_TERMS = {
    "upload",
    "attach",
    "resume",
    "cv",
    "上传",
    "附件",
    "简历",
}

SUBMIT_TERMS = {
    "submit",
    "apply",
    "application",
    "send application",
    "投递",
    "提交",
    "立即投递",
    "确认申请",
    "确认提交",
    "网申",
}

AUTHORIZATION_TERMS = {
    "authorize",
    "authorization",
    "login",
    "sign in",
    "identity",
    "captcha",
    "验证码",
    "授权",
    "登录",
    "实名",
    "身份验证",
}

PAYMENT_TERMS = {
    "pay",
    "payment",
    "purchase",
    "付款",
    "支付",
    "购买",
}

DESTRUCTIVE_TERMS = {
    "delete",
    "remove",
    "cancel",
    "撤销",
    "删除",
    "取消申请",
}


def classify_action(action_text: str, *, dry_run: bool = True) -> ActionPolicyDecision:
    lowered = action_text.lower()
    if _has_any(lowered, PAYMENT_TERMS):
        return _decision(action_text, "payment", "critical", False, True, "Payment actions are never automated.")
    if _has_any(lowered, AUTHORIZATION_TERMS):
        return _decision(action_text, "authorization", "critical", False, True, "Login, captcha, identity, or authorization requires the user.")
    if _has_any(lowered, DESTRUCTIVE_TERMS):
        return _decision(action_text, "destructive", "high", False, True, "Destructive or cancellation actions require explicit human approval.")
    if _has_any(lowered, SUBMIT_TERMS):
        return _decision(action_text, "submit", "high", False, True, "Real application submission is blocked by default.")
    if _has_any(lowered, UPLOAD_TERMS):
        return _decision(action_text, "upload_file", "high", False, True, "File upload can expose personal data and needs manual confirmation.")
    if _has_any(lowered, FILL_DRAFT_TERMS):
        return _decision(
            action_text,
            "fill_draft",
            "medium",
            dry_run,
            True,
            "Draft filling is allowed only as a dry run until the user confirms field values.",
        )
    if _has_any(lowered, READ_ONLY_TERMS):
        return _decision(action_text, "read_only", "low", True, False, "Read-only browser observation is allowed on allowlisted domains.")
    return _decision(action_text, "unknown", "medium", False, True, "Unknown action category requires manual review.")


def _decision(
    action: str,
    category: str,
    risk: str,
    allowed: bool,
    requires_confirmation: bool,
    reason: str,
) -> ActionPolicyDecision:
    return ActionPolicyDecision(
        action=action,
        category=category,
        risk=risk,
        allowed=allowed,
        requires_confirmation=requires_confirmation,
        reason=reason,
        audit_tags=[category, risk],
    )


def _has_any(text: str, terms: set[str]) -> bool:
    return any(term.lower() in text for term in terms)
