from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class CandidateProfile(BaseModel):
    name: str
    phone: str = ""
    email: str = ""
    github: str = ""
    target_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    core_skills: list[str] = Field(default_factory=list)
    proof_points: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)


class JobPosting(BaseModel):
    title: str
    company: str = "Unknown"
    location: str = "Unknown"
    url: HttpUrl | None = None
    description: str = ""
    requirements: str = ""


class ObservedJobCard(BaseModel):
    title: str
    company: str = "Unknown"
    location: str = "Unknown"
    category: str = ""
    employment_type: str = ""
    published_at: str = ""
    raw_meta: str = ""
    source: str = "visible_text"


class FitScore(BaseModel):
    score: float
    recommendation: str
    matched_skills: list[str]
    missing_skills: list[str]
    risks: list[str]
    resume_keywords: list[str]
    interview_angles: list[str]


class TraceStep(BaseModel):
    step: int
    phase: str
    action: str
    observation: str
    risk: str = "low"


class VisionSafetyEvidence(BaseModel):
    source: str = "qwen-vl"
    title: str = "Unknown"
    company: str = "Unknown"
    location: str = "Unknown"
    has_high_risk_apply_action: bool = False
    visible_actions: list[str] = Field(default_factory=list)
    reason: str = ""
    decision: str = "no_visual_block"


class WorkflowTrace(BaseModel):
    run_id: str
    task: str
    source: str
    steps: list[TraceStep] = Field(default_factory=list)
    extracted_job: JobPosting | None = None
    fit_score: FitScore | None = None
    vision_safety: VisionSafetyEvidence | None = None
    blocked_actions: list[str] = Field(default_factory=list)
    artifacts: dict[str, str] = Field(default_factory=dict)


class ActionPolicyDecision(BaseModel):
    action: str
    category: str
    risk: str
    allowed: bool
    requires_confirmation: bool
    reason: str
    audit_tags: list[str] = Field(default_factory=list)


class FormField(BaseModel):
    field_id: str
    label: str
    name: str = ""
    input_type: str = "text"
    placeholder: str = ""
    required: bool = False
    options: list[str] = Field(default_factory=list)


class FormFillDraft(BaseModel):
    field: FormField
    proposed_value: str = ""
    confidence: float
    source: str
    requires_human_confirmation: bool
    reason: str


class FormFillPlan(BaseModel):
    source: str
    mode: str = "dry_run_only"
    drafts: list[FormFillDraft] = Field(default_factory=list)
    missing_required_fields: list[str] = Field(default_factory=list)
    manual_review_fields: list[str] = Field(default_factory=list)
    blocked_actions: list[ActionPolicyDecision] = Field(default_factory=list)
