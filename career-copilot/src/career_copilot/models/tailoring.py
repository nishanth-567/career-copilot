"""
Tailoring models - generated résumé bullets, cover letters, and tailored résumés.
Every generated item MUST cite fact IDs for Truth Guard verification.
"""

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class Bullet(BaseModel):
    """A single résumé bullet with fact citations."""

    text: str = Field(min_length=1, description="The bullet text")
    fact_ids: list[str] = Field(
        min_length=1,
        description="Fact IDs from profile that support this bullet (required for Truth Guard)",
    )
    requirement_matched: str | None = Field(default=None, description="Job requirement this addresses")
    evidence_level: Literal["demonstrated", "claimed"] = "demonstrated"

    @field_validator("fact_ids")
    @classmethod
    def _validate_fact_ids_not_empty(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("Every bullet must cite at least one fact ID")
        return v


class CoverLetter(BaseModel):
    """A tailored cover letter."""

    paragraphs: list[str] = Field(min_length=1)
    fact_ids: list[str] = Field(
        min_length=1,
        description="All fact IDs cited across paragraphs",
    )
    job_id: str


class TailoredResume(BaseModel):
    """Complete tailored résumé for a job."""

    job_id: str
    professional_summary: str | None = Field(default=None)
    bullets: list[Bullet] = Field(min_length=1)
    skills_section: list[str] = Field(default_factory=list)
    all_fact_ids: list[str] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        # Collect all unique fact IDs
        all_ids = set()
        for bullet in self.bullets:
            all_ids.update(bullet.fact_ids)
        self.all_fact_ids = sorted(all_ids)


