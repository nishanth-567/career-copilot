"""
Truth Guard models - verification results and claim ledger entries.
"""

from datetime import datetime
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field


class GuardLayer(str, Enum):
    """Truth Guard verification layers."""

    STRUCTURE = "structure"      # Layer 1: cites fact ID
    RULES = "rules"              # Layer 2: numbers, tools, verbs in facts
    JUDGE = "judge"              # Layer 3: LLM judge verdict


class GuardVerdict(str, Enum):
    """Verdict from a guard layer."""

    PASSED = "passed"
    FLAGGED = "flagged"
    FAILED = "failed"


class GuardResult(BaseModel):
    """Result of Truth Guard verification for one item."""

    item_text: str = Field(description="The text that was verified")
    item_type: Literal["bullet", "cover_letter", "form_answer", "defense_answer"] = "bullet"
    fact_ids: list[str] = Field(default_factory=list)
    layer_results: dict[GuardLayer, GuardVerdict] = Field(default_factory=dict)
    failed_layer: GuardLayer | None = Field(default=None)
    unsupported_phrase: str | None = Field(default=None)
    judge_reasoning: str | None = Field(default=None)
    final_status: Literal["accepted", "flagged", "rejected"] = "accepted"
    model_name: str | None = Field(default=None)
    model_version: str | None = Field(default=None)

    @property
    def passed(self) -> bool:
        return self.final_status == "accepted"

    @property
    def needs_review(self) -> bool:
        return self.final_status == "flagged"


class LedgerEntry(BaseModel):
    """Append-only claim ledger entry for audit trail."""

    id: str = Field(description="Unique entry ID (timestamp + hash)")
    item_text: str
    item_type: Literal["bullet", "cover_letter", "form_answer", "defense_answer"]
    fact_ids: list[str]
    layer_verdicts: dict[str, str] = Field(
        description="Verdict from each layer: structure, rules, judge"
    )
    final_status: Literal["accepted", "flagged", "rejected"]
    model_name: str
    model_version: str
    profile_hash: str = Field(description="Hash of profile.yaml at generation time")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    job_id: str | None = Field(default=None)
    portal: str | None = Field(default=None)

    def to_dict(self) -> dict:
        """Serialize for SQLite storage."""
        return {
            "id": self.id,
            "item_text": self.item_text,
            "item_type": self.item_type,
            "fact_ids": ",".join(self.fact_ids),
            "layer_verdicts": str(self.layer_verdicts),
            "final_status": self.final_status,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "profile_hash": self.profile_hash,
            "created_at": self.created_at.isoformat(),
            "job_id": self.job_id,
            "portal": self.portal,
        }