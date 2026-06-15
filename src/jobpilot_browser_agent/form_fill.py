from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path

from jobpilot_browser_agent.action_policy import classify_action
from jobpilot_browser_agent.models import CandidateProfile, FormField, FormFillDraft, FormFillPlan


class FormHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.fields: list[FormField] = []
        self.actions: list[str] = []
        self._labels_by_for: dict[str, str] = {}
        self._label_target: str | None = None
        self._label_buffer: list[str] = []
        self._current_select: dict[str, object] | None = None
        self._option_buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key.lower(): value or "" for key, value in attrs}
        if tag == "label":
            self._label_target = attr.get("for") or None
            self._label_buffer = []
            return

        if tag in {"input", "textarea", "select"}:
            field = self._field_from_attrs(tag, attr)
            if tag == "select":
                self._current_select = field.model_dump()
            else:
                self.fields.append(field)
            return

        if tag == "option" and self._current_select is not None:
            self._option_buffer = []
            return

        if tag == "button" or attr.get("data-action"):
            text = attr.get("data-action") or attr.get("aria-label") or attr.get("title")
            if text:
                self.actions.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag == "label" and self._label_target:
            text = _compact(" ".join(self._label_buffer))
            if text:
                self._labels_by_for[self._label_target] = text
                self._sync_label(self._label_target, text)
            self._label_target = None
            self._label_buffer = []
            return

        if tag == "option" and self._current_select is not None:
            text = _compact(" ".join(self._option_buffer))
            if text:
                self._current_select.setdefault("options", []).append(text)
            self._option_buffer = []
            return

        if tag == "select" and self._current_select is not None:
            self.fields.append(FormField.model_validate(self._current_select))
            self._current_select = None

    def handle_data(self, data: str) -> None:
        if self._label_target:
            self._label_buffer.append(data)
        if self._current_select is not None:
            self._option_buffer.append(data)

    def _field_from_attrs(self, tag: str, attr: dict[str, str]) -> FormField:
        field_id = attr.get("id") or attr.get("name") or attr.get("placeholder") or f"{tag}_{len(self.fields) + 1}"
        label = attr.get("aria-label") or attr.get("placeholder") or attr.get("name") or field_id
        if field_id in self._labels_by_for:
            label = self._labels_by_for[field_id]
        return FormField(
            field_id=field_id,
            label=label,
            name=attr.get("name", ""),
            input_type=attr.get("type") or tag,
            placeholder=attr.get("placeholder", ""),
            required="required" in attr,
            options=[],
        )

    def _sync_label(self, field_id: str, label: str) -> None:
        for index, field in enumerate(self.fields):
            if field.field_id == field_id:
                self.fields[index] = field.model_copy(update={"label": label})
                return


def extract_form_fields_from_html(html: str) -> tuple[list[FormField], list[str]]:
    parser = FormHTMLParser()
    parser.feed(html)
    return _dedupe_fields(parser.fields), parser.actions


def build_form_fill_plan_from_html(
    html: str,
    profile: CandidateProfile,
    *,
    source: str,
) -> FormFillPlan:
    fields, actions = extract_form_fields_from_html(html)
    drafts = [draft_value_for_field(field, profile) for field in fields]
    missing_required = [
        draft.field.label
        for draft in drafts
        if draft.field.required and not draft.proposed_value and not draft.requires_human_confirmation
    ]
    manual_review = [
        draft.field.label
        for draft in drafts
        if draft.requires_human_confirmation or draft.confidence < 0.75
    ]
    blocked_actions = [decision for decision in (classify_action(action) for action in actions) if decision.requires_confirmation]
    return FormFillPlan(
        source=source,
        drafts=drafts,
        missing_required_fields=missing_required,
        manual_review_fields=manual_review,
        blocked_actions=blocked_actions,
    )


def build_form_fill_plan_from_file(path: Path, profile: CandidateProfile) -> FormFillPlan:
    return build_form_fill_plan_from_html(path.read_text(encoding="utf-8"), profile, source=str(path))


def write_form_fill_plan(plan: FormFillPlan, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return output


def draft_value_for_field(field: FormField, profile: CandidateProfile) -> FormFillDraft:
    text = _field_text(field)
    value, source, confidence, reason = _profile_value_for_text(text, profile)
    requires_review = confidence < 0.75 or field.input_type in {"file", "password"} or _contains_any(text, ["简历", "resume", "cv", "附件", "upload", "上传"])
    if field.options and value:
        value, confidence, reason = _fit_option(value, field.options, confidence, reason)
    return FormFillDraft(
        field=field,
        proposed_value=value,
        confidence=round(confidence, 2),
        source=source,
        requires_human_confirmation=requires_review,
        reason=reason,
    )


def _profile_value_for_text(text: str, profile: CandidateProfile) -> tuple[str, str, float, str]:
    if _contains_any(text, ["姓名", "name", "full name"]):
        return profile.name, "profile.name", 0.98, "matched name field"
    if _contains_any(text, ["手机", "电话", "mobile", "phone", "tel"]):
        return profile.phone, "profile.phone", 0.96 if profile.phone else 0.2, "matched phone field"
    if _contains_any(text, ["邮箱", "邮件", "email", "mail"]):
        return profile.email, "profile.email", 0.96 if profile.email else 0.2, "matched email field"
    if _contains_any(text, ["github", "代码", "主页", "portfolio"]):
        return profile.github, "profile.github", 0.88 if profile.github else 0.35, "matched portfolio field"
    if _contains_any(text, ["城市", "地点", "工作地", "location", "city"]):
        return _first(profile.preferred_locations), "profile.preferred_locations", 0.9, "matched preferred location field"
    if _contains_any(text, ["岗位", "意向", "职位", "target", "position", "role"]):
        return _first(profile.target_roles), "profile.target_roles", 0.86, "matched target role field"
    if _contains_any(text, ["到岗", "入职", "start", "available", "availability"]):
        value = _first_matching(profile.constraints, ["到岗", "available"]) or _first(profile.constraints)
        return value, "profile.constraints", 0.82 if value else 0.25, "matched availability field"
    if _contains_any(text, ["每周", "出勤", "实习天数", "days", "week"]):
        value = _first_matching(profile.constraints, ["每周", "5 天", "5天"]) or _first(profile.constraints)
        return value, "profile.constraints", 0.82 if value else 0.25, "matched weekly attendance field"
    if _contains_any(text, ["技能", "skill", "技术栈"]):
        return "、".join(profile.core_skills[:8]), "profile.core_skills", 0.78, "matched skills field"
    if _contains_any(text, ["项目", "经历", "亮点", "proof", "experience"]):
        return "；".join(profile.proof_points[:2]), "profile.proof_points", 0.72, "matched experience field; needs wording review"
    if _contains_any(text, ["简历", "resume", "cv", "附件", "upload", "上传"]):
        return "", "manual.upload", 0.0, "file upload is blocked in dry-run mode"
    return "", "manual", 0.0, "unknown field; requires manual review"


def _fit_option(value: str, options: list[str], confidence: float, reason: str) -> tuple[str, float, str]:
    for option in options:
        if value and (value in option or option in value):
            return option, min(0.98, confidence + 0.04), reason + "; matched select option"
    if options:
        return value, min(confidence, 0.65), reason + "; no exact select option match"
    return value, confidence, reason


def _field_text(field: FormField) -> str:
    return " ".join([field.label, field.name, field.placeholder, field.input_type]).lower()


def _contains_any(text: str, terms: list[str]) -> bool:
    return any(term.lower() in text for term in terms)


def _first(values: list[str]) -> str:
    return values[0] if values else ""


def _first_matching(values: list[str], terms: list[str]) -> str:
    for value in values:
        if _contains_any(value, terms):
            return value
    return ""


def _compact(text: str) -> str:
    return " ".join(text.split())


def _dedupe_fields(fields: list[FormField]) -> list[FormField]:
    seen: set[str] = set()
    result: list[FormField] = []
    for field in fields:
        key = field.field_id + "|" + field.name + "|" + field.label
        if key in seen:
            continue
        seen.add(key)
        result.append(field)
    return result
