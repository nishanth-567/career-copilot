"""
Skill Gaps and Gap-to-Proof Loop.

Identifies missing/claimed skills required by shortlisted jobs,
generates project briefs with finish lines, and supports re-verification
after publishing.
"""

from typing import Any
from collections import Counter
from .config import get_config
from .models import SkillEvidence, SkillLevel, Job, MatchResult


def analyze_skill_gaps(
    jobs: list[Job],
    match_results: list[MatchResult],
    skill_evidence: list[SkillEvidence],
    min_jobs_requiring: int = 2,
) -> list[dict[str, Any]]:
    """
    Analyze skill gaps across shortlisted jobs.

    Returns list of gaps with job count and suggested project briefs.
    """
    # Count how many jobs require each missing/claimed skill
    gap_counter: Counter[str] = Counter()

    for match in match_results:
        for req in match.per_requirement:
            if req.evidence_level in ("missing", "claimed"):
                gap_counter[req.requirement] += 1

    # Filter by minimum job count
    significant_gaps = [
        {"skill": skill, "job_count": count}
        for skill, count in gap_counter.items()
        if count >= min_jobs_requiring
    ]

    # Sort by job count descending
    significant_gaps.sort(key=lambda x: x["job_count"], reverse=True)

    # Generate project briefs
    for gap in significant_gaps:
        gap["project_brief"] = generate_project_brief(gap["skill"], skill_evidence)

    return significant_gaps


def generate_project_brief(skill: str, skill_evidence: list[SkillEvidence]) -> dict[str, Any]:
    """
    Generate a project brief with a finish line for a missing skill.

    Finish line: Build → Test → Deploy → Document
    """
    # Find similar demonstrated skills for reference
    similar_skills = [
        se.skill for se in skill_evidence
        if se.level == SkillLevel.DEMONSTRATED
    ]

    brief = {
        "skill": skill,
        "objective": f"Demonstrate {skill} with a verifiable project",
        "finish_line": {
            "build": f"Create a project that uses {skill} substantively",
            "test": "Add automated tests (unit + integration)",
            "deploy": "Deploy to a public URL (Cloud Run, Vercel, Fly.io, etc.)",
            "document": "Write README with architecture, setup, and results",
        },
        "suggested_scope": _suggest_scope(skill),
        "verification": {
            "github_signals_to_expect": _expected_github_signals(skill),
            "profile_facts_to_add": [
                f"proj.{skill.replace(' ', '_')}.01: Built X using {skill} with measurable outcome",
            ],
        },
        "similar_demonstrated_skills": similar_skills[:3],
    }

    return brief


def _suggest_scope(skill: str) -> str:
    """Suggest project scope for a skill."""
    scopes = {
        "machine learning": "Train and deploy a model (classification/regression) with metrics",
        "deep learning": "Build a neural net for a specific task (NLP/CV) with eval",
        "llm": "Fine-tune or RAG pipeline with evaluation harness",
        "docker": "Multi-container app with Docker Compose, health checks",
        "kubernetes": "Deploy to K8s (kind/minikube/GKE) with manifests, HPA",
        "aws": "Serverless app (Lambda + API Gateway + DynamoDB) with IaC",
        "gcp": "Cloud Run service with Cloud SQL, Secret Manager, CI/CD",
        "sql": "Design schema, write migrations, optimize queries with EXPLAIN",
        "redis": "Caching layer with TTL, pub/sub, or rate limiting",
        "kafka": "Event-driven microservice with producer/consumer",
        "graphql": "Schema with queries/mutations/subscriptions, DataLoader",
        "ci/cd": "GitHub Actions pipeline: test → build → deploy → notify",
        "testing": "Test suite with pytest: unit, integration, contract, e2e",
        "system design": "Design doc for scalable system with tradeoffs",
        "microservices": "2-3 services with API gateway, service discovery",
    }

    skill_lower = skill.lower()
    for key, scope in scopes.items():
        if key in skill_lower:
            return scope

    return f"Build a project showcasing {skill} with measurable results"


def _expected_github_signals(skill: str) -> list[str]:
    """Expected GitHub signals after completing the project."""
    skill_lower = skill.lower()

    signals = ["repo with meaningful commits", "README with setup/usage"]

    if any(k in skill_lower for k in ["ml", "machine learning", "deep learning", "llm"]):
        signals.extend(["requirements.txt/pyproject.toml", "training script", "eval script", "model card"])
    if "docker" in skill_lower:
        signals.extend(["Dockerfile", "docker-compose.yml", "multi-stage build"])
    if "kubernetes" in skill_lower or "k8s" in skill_lower:
        signals.extend(["k8s manifests", "Helm chart", "HPA config"])
    if any(k in skill_lower for k in ["aws", "gcp", "azure"]):
        signals.extend(["IaC (Terraform/CDK)", "CI/CD pipeline"])
    if "sql" in skill_lower or "postgresql" in skill_lower:
        signals.extend(["migration scripts", "schema diagram", "query optimization notes"])
    if "testing" in skill_lower or "pytest" in skill_lower:
        signals.extend(["pytest.ini", "coverage config", "test fixtures"])
    if "ci/cd" in skill_lower:
        signals.extend([".github/workflows/", "build, test, deploy jobs"])

    return signals


def reverify_skill_after_project(
    skill: str,
    profile_facts: list[Any],
    github_signals: dict[str, Any],
) -> tuple[SkillLevel, list[str]]:
    """
    Re-verify a skill after user publishes a project.

    Returns new level and supporting fact IDs.
    """
    # This would integrate with evidence engine
    # For now, return the logic structure
    new_facts = [
        f for f in profile_facts
        if skill.lower() in f.text.lower() or skill.lower() in [t.lower() for t in f.tags]
    ]

    if new_facts:
        return SkillLevel.DEMONSTRATED, [f.id for f in new_facts]

    # Check GitHub signals
    if github_signals.get("repo_count", 0) > 0:
        return SkillLevel.DEMONSTRATED, []

    return SkillLevel.CLAIMED, []


def track_gap_closure(
    skill: str,
    old_level: SkillLevel,
    new_level: SkillLevel,
    trigger: str,
) -> dict[str, Any]:
    """Record a gap closure event for the ledger."""
    from datetime import datetime

    return {
        "skill": skill,
        "old_level": old_level.value,
        "new_level": new_level.value,
        "trigger": trigger,  # "project_published", "certificate_earned", etc.
        "timestamp": datetime.utcnow().isoformat(),
        "closed": new_level == SkillLevel.DEMONSTRATED and old_level != SkillLevel.DEMONSTRATED,
    }