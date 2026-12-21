"""
Tracker models - application tracking, consistency ledger, autofill runs.
"""

from datetime import datetime
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field


class ApplicationStatus(str, Enum):
    """Application status values."""

    SAVED = "saved"
    APPLIED = "applied"
    ASSESSMENT = "assessment"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    NO_RESPONSE = "no_response"


class Application(BaseModel):
    """Single application record."""

    id: str = Field(description="Unique application ID")
    job_id: str
    date_applied: datetime = Field(default_factory=datetime.utcnow)
    resume_file: str | None = Field(default=None)
    resume_version: str | None = Field(default=None)
    job_type: str | None = Field(default=None)
    status: ApplicationStatus = ApplicationStatus.SAVED
    notes: str = Field(default="")
    ledger_ids: list[str] = Field(default_factory=list, description="Claim ledger entry IDs")
    portal: str | None = Field(default=None)
    autofill_run_id: str | None = Field(default=None)


class CanonicalAnswer(BaseModel):
    """Canonical answer for a repeated form question."""

    key: str = Field(description="Canonical question key, e.g., 'graduation_year'")
    value: str = Field(description="The answer you provided")
    source_application: str = Field(description="Application ID where this was first used")
    date: datetime = Field(default_factory=datetime.utcnow)
    verified: bool = Field(default=False, description="You confirmed this is correct")


class FormSnapshot(BaseModel):
    """Snapshot of a portal form structure for drift detection."""

    id: str
    portal: str
    form_id: str = Field(description="Portal-specific form identifier")
    fields: list[dict] = Field(
        default_factory=list,
        description="List of field dicts: label, type, name, required, options",
    )
    captured_at: datetime = Field(default_factory=datetime.utcnow)
    url: str
    page_hash: str = Field(description="Hash of form structure for comparison")


class AutofillRun(BaseModel):
    """Record of an autofill attempt."""

    id: str
    job_id: str
    portal: str
    fields_filled: list[dict] = Field(
        default_factory=list,
        description="Fields successfully filled: {label, value, confidence, fact_ids}",
    )
    fields_skipped: list[dict] = Field(
        default_factory=list,
        description="Fields not filled: {label, reason, confidence}",
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Overall confidence")
    screenshot_path: str | None = Field(default=None)
    approved: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    ledger_ids: list[str] = Field(default_factory=list)


class DefenseCard(BaseModel):
    """Interview defense pack for a résumé bullet."""

    bullet_id: str
    questions: list[str] = Field(default_factory=list)
    draft_answers: dict[str, str] = Field(default_factory=dict)
    thin_facts: list[str] = Field(default_factory=list)