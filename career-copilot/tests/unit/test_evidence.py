"""
Unit tests for evidence engine.
"""

import pytest
from career_copilot.models import Profile, SkillLevel, Fact, FactType, ProjectFact, SkillFact, EducationFact
from career_copilot.evidence import (
    normalize_skill, get_canonical_skills, extract_skills_from_facts,
    compute_freshness_weight, build_skill_evidence,
)


class TestSkillNormalization:
    """Test skill normalization."""

    def test_normalize_known_skills(self):
        assert normalize_skill("Python") == "python"
        assert normalize_skill("PyTorch") == "machine learning"
        assert normalize_skill("TensorFlow") == "machine learning"
        assert normalize_skill("PostgreSQL") == "sql"
        assert normalize_skill("AWS") == "aws"
        assert normalize_skill("Docker") == "docker"

    def test_normalize_unknown_skill(self):
        assert normalize_skill("UnknownSkill") == "unknownskill"

    def test_normalize_case_insensitive(self):
        assert normalize_skill("PYTHON") == "python"
        assert normalize_skill("python") == "python"


class TestCanonicalSkills:
    """Test canonical skill extraction."""

    @pytest.fixture
    def profile(self):
        return Profile(
            facts=[],
            skills=["Python", "Machine Learning", "SQL", "Docker"],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="CS",
        )

    def test_get_canonical_skills(self, profile):
        canonical = get_canonical_skills(profile)
        assert "python" in canonical
        assert "machine learning" in canonical
        assert "sql" in canonical
        assert "docker" in canonical


class TestExtractSkillsFromFacts:
    """Test skill extraction from profile facts."""

    @pytest.fixture
    def profile_with_facts(self):
        facts = [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built API with FastAPI",
                tags=["python", "fastapi", "rest api"],
                source="github",
                date="2026-06",
            ),
            SkillFact(
                id="skill.sql.01",
                type=FactType.SKILL,
                text="SQL - 2 years",
                tags=["sql"],
                source="projects",
                date="2026-06",
                proficiency="Daily use",
                evidence_fact_ids=["proj.test.01"],
            ),
        ]
        return Profile(
            facts=facts,
            skills=["python", "sql"],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="CS",
        )

    def test_extract_from_project_tags(self, profile_with_facts):
        skills = extract_skills_from_facts(profile_with_facts)
        assert "python" in skills
        assert "fastapi" in skills
        assert "rest api" in skills
        assert "sql" in skills

    def test_fact_ids_mapped(self, profile_with_facts):
        skills = extract_skills_from_facts(profile_with_facts)
        assert "proj.test.01" in skills.get("python", [])
        assert "proj.test.01" in skills.get("fastapi", [])
        assert "skill.sql.01" in skills.get("sql", [])


class TestFreshnessWeight:
    """Test freshness weight computation."""

    def test_recent_evidence_full_weight(self):
        # Within 12 months
        weight = compute_freshness_weight("2026-06")
        assert weight == 1.0

    def test_old_evidence_decayed(self):
        # More than 12 months ago
        weight = compute_freshness_weight("2024-01")
        assert weight < 1.0
        assert weight >= 0.15  # Minimum weight

    def test_no_date_minimum_weight(self):
        weight = compute_freshness_weight(None)
        assert weight == 0.15

    def test_invalid_date_minimum_weight(self):
        weight = compute_freshness_weight("invalid")
        assert weight == 0.15


class TestBuildSkillEvidence:
    """Test skill evidence building."""

    @pytest.fixture
    def profile(self):
        facts = [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built REST API with FastAPI and PostgreSQL",
                tags=["python", "fastapi", "postgresql", "rest api", "sql"],
                source="github",
                date="2026-06",
            ),
        ]
        return Profile(
            facts=facts,
            skills=["python", "fastapi", "postgresql", "sql", "docker"],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="CS",
        )

    def test_demonstrated_from_facts(self, profile):
        evidence = build_skill_evidence(
            profile,
            job_required_skills=["Python", "FastAPI", "PostgreSQL"],
            job_preferred_skills=["SQL"],
            github_signals={},
        )
        python_ev = next(e for e in evidence if e.skill == "python")
        assert python_ev.level == SkillLevel.DEMONSTRATED
        assert "proj.test.01" in python_ev.fact_ids

    def test_claimed_from_profile_only(self, profile):
        # Skill in profile but not in facts
        evidence = build_skill_evidence(
            profile,
            job_required_skills=["Docker"],  # Not in facts
            job_preferred_skills=[],
            github_signals={},
        )
        docker_ev = next(e for e in evidence if e.skill == "docker")
        assert docker_ev.level == SkillLevel.CLAIMED

    def test_missing_from_job_only(self, profile):
        evidence = build_skill_evidence(
            profile,
            job_required_skills=["Kubernetes"],  # Not in profile at all
            job_preferred_skills=[],
            github_signals={},
        )
        k8s_ev = next(e for e in evidence if e.skill == "kubernetes")
        assert k8s_ev.level == SkillLevel.MISSING