"""
Profile models - the verified facts that are the single source of truth.

Only the user edits profile.yaml. No model writes to it.
Every fact has a stable ID (e.g., proj.example.01) for traceability.
"""

from datetime import date
from enum import Enum
from typing import Annotated, Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.types import StringConstraints


class FactType(str, Enum):
    """Types of facts in the profile."""

    PROJECT = "project"
    SKILL = "skill"
    EDUCATION = "education"
    ACHIEVEMENT = "achievement"
    WORK = "work"
    CERTIFICATION = "certification"
    COURSE = "course"


class EvidenceSource(str, Enum):
    """Source of evidence for a skill."""

    GITHUB = "github"
    PROJECT = "project"
    CERTIFICATE = "certificate"
    COURSE = "course"
    WORK = "work"
    MANUAL = "manual"


class SkillLevel(str, Enum):
    """Evidence level for a skill."""

    DEMONSTRATED = "demonstrated"
    CLAIMED = "claimed"
    MISSING = "missing"


class FactBase(BaseModel):
    """Base fields for all facts."""

    id: Annotated[str, StringConstraints(pattern=r"^[a-z]+\.[a-z0-9_]+\.\d+$")] = Field(
        description="Stable fact ID, e.g., proj.example.01, skill.python.03"
    )
    type: FactType
    text: str = Field(min_length=1, description="Human-readable fact statement")
    tags: list[str] = Field(default_factory=list, description="Searchable tags")
    source: str = Field(description="Where this fact can be verified (repo link, doc, etc.)")
    date: str = Field(description="ISO date (YYYY-MM) or year when fact was true/achieved")


class ProjectFact(FactBase):
    """A project you built with verifiable outcomes."""

    type: Literal[FactType.PROJECT] = FactType.PROJECT
    tools: list[str] = Field(default_factory=list, description="Tools/technologies used")
    outcome: str = Field(default="", description="Measured outcome you can defend")
    team_size: int | None = Field(default=None, ge=1, description="Team size if applicable")
    your_role: str = Field(default="", description="Your specific role")
    repo_url: str | None = Field(default=None, description="GitHub/GitLab repository URL")
    demo_url: str | None = Field(default=None, description="Live demo URL if any")


class SkillFact(FactBase):
    """A skill you claim with evidence reference."""

    type: Literal[FactType.SKILL] = FactType.SKILL
    proficiency: str = Field(default="", description="e.g., 'built 3 projects', 'daily use for 2 years'")
    evidence_fact_ids: list[str] = Field(default_factory=list, description="Fact IDs that demonstrate this skill")


class EducationFact(FactBase):
    """Education entry with eligibility-relevant fields."""

    type: Literal[FactType.EDUCATION] = FactType.EDUCATION
    institution: str
    degree: str
    branch: str = Field(description="Major/specialization, e.g., 'Computer Science'")
    graduation_year: int = Field(ge=2020, le=2030)
    graduation_month: int = Field(ge=1, le=12)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    location: str = Field(default="")


class AchievementFact(FactBase):
    """Award, publication, competition result, etc."""

    type: Literal[FactType.ACHIEVEMENT] = FactType.ACHIEVEMENT
    title: str
    issuer: str = Field(description="Organization that granted it")
    rank: str | None = Field(default=None, description="e.g., '1st place', 'top 5%'")
    metric: str | None = Field(default=None, description="Quantifiable metric if any")


class WorkFact(FactBase):
    """Work experience (internship, part-time, etc.)."""

    type: Literal[FactType.WORK] = FactType.WORK
    company: str
    role: str
    start_date: str = Field(description="YYYY-MM")
    end_date: str | None = Field(default=None, description="YYYY-MM or 'present'")
    description: str = Field(default="")
    tools: list[str] = Field(default_factory=list)


class CertificationFact(FactBase):
    """Certification with expiry tracking."""

    type: Literal[FactType.CERTIFICATION] = FactType.CERTIFICATION
    name: str
    issuer: str
    credential_id: str | None = Field(default=None)
    expiry_date: str | None = Field(default=None, description="YYYY-MM if expires")


class CourseFact(FactBase):
    """Course completion with verification."""

    type: Literal[FactType.COURSE] = FactType.COURSE
    name: str
    platform: str = Field(description="Coursera, edX, NPTEL, etc.")
    certificate_url: str | None = Field(default=None)
    skills_covered: list[str] = Field(default_factory=list)


# Union type for all facts
Fact = Annotated[
    ProjectFact
    | SkillFact
    | EducationFact
    | AchievementFact
    | WorkFact
    | CertificationFact
    | CourseFact,
    Field(discriminator="type"),
]


class SkillEvidence(BaseModel):
    """Evidence assessment for a single skill."""

    skill: str = Field(description="Canonical skill name")
    level: SkillLevel
    fact_ids: list[str] = Field(default_factory=list, description="Supporting fact IDs")
    repo_signals: dict[str, Any] = Field(
        default_factory=dict,
        description="GitHub signals: languages, deps, tests, etc.",
    )
    last_evidence_date: str | None = Field(default=None, description="ISO date of latest evidence")
    freshness_weight: float = Field(default=1.0, ge=0.0, le=1.0)


class PersonalInfo(BaseModel):
    """Contact details, used only to fill application forms."""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    first_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None


class Profile(BaseModel):
    """Complete user profile - the single source of truth."""

    personal: PersonalInfo = Field(default_factory=PersonalInfo)
    facts: list[Fact] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list, description="Canonical skill names you claim")
    target_roles: list[str] = Field(
        default_factory=list,
        description="Roles you're applying for (AI/ML, SDE, etc.)",
    )
    target_locations: list[str] = Field(default_factory=list)
    graduation_year: int = Field(ge=2020, le=2030)
    graduation_month: int = Field(ge=1, le=12)
    degree_branch: str
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    notice_period_days: int = Field(default=0, ge=0)
    availability_date: str | None = Field(default=None, description="YYYY-MM-DD")
    linkedin_url: str | None = Field(default=None)
    github_url: str | None = Field(default=None)
    portfolio_url: str | None = Field(default=None)

    @field_validator("facts", mode="before")
    @classmethod
    def _validate_fact_ids_unique(cls, v: list[Any]) -> list[Any]:
        ids = []
        for f in v:
            if isinstance(f, dict):
                ids.append(f.get("id"))
            elif hasattr(f, "id"):
                ids.append(f.id)
        if len(ids) != len(set(ids)):
            raise ValueError("Fact IDs must be unique")
        return v

    def get_fact(self, fact_id: str) -> Fact | None:
        """Retrieve a fact by ID."""
        for fact in self.facts:
            if fact.id == fact_id:
                return fact
        return None

    def get_facts_by_type(self, fact_type: FactType) -> list[Fact]:
        """Get all facts of a given type."""
        return [f for f in self.facts if f.type == fact_type]

    def get_facts_by_tag(self, tag: str) -> list[Fact]:
        """Get all facts containing a tag."""
        return [f for f in self.facts if tag in f.tags]

    def compute_profile_hash(self) -> str:
        """Compute deterministic hash of profile for ledger integrity."""
        import hashlib
        import json

        # Sort facts by ID for deterministic serialization
        sorted_facts = sorted([f.model_dump() for f in self.facts], key=lambda x: x["id"])
        data = json.dumps(sorted_facts, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(data.encode()).hexdigest()[:16]


