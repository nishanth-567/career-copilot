"""
Pydantic models for Career Copitol data contracts.

These models define the schema for data flowing between pipeline stages.
Each stage validates its input and output against these models.
"""

from .profile import (
    Fact,
    FactType,
    ProjectFact,
    SkillFact,
    EducationFact,
    AchievementFact,
    Profile,
    SkillEvidence,
    SkillLevel,
    EvidenceSource,
)
from .job import (
    Job,
    JobType,
    EligibilityStatus,
    EligibilityResult,
    EligibilityRule,
    MatchResult,
    RequirementMatch,
)
from .tailoring import (
    Bullet,
    CoverLetter,
    TailoredResume,
)
from .guard import (
    GuardLayer,
    GuardVerdict,
    GuardResult,
    LedgerEntry,
)
from .tracker import (
    Application,
    ApplicationStatus,
    CanonicalAnswer,
    FormSnapshot,
    AutofillRun,
    DefenseCard,
)

__all__ = [
    # Profile
    "Fact",
    "FactType",
    "ProjectFact",
    "SkillFact",
    "EducationFact",
    "AchievementFact",
    "Profile",
    "SkillEvidence",
    "SkillLevel",
    "EvidenceSource",
    # Job
    "Job",
    "JobType",
    "EligibilityStatus",
    "EligibilityResult",
    "EligibilityRule",
    "MatchResult",
    "RequirementMatch",
    # Tailoring
    "Bullet",
    "CoverLetter",
    "TailoredResume",
    # Guard
    "GuardLayer",
    "GuardVerdict",
    "GuardResult",
    "LedgerEntry",
    # Tracker
    "Application",
    "ApplicationStatus",
    "CanonicalAnswer",
    "FormSnapshot",
    "AutofillRun",
    "DefenseCard",
]