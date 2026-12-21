"""
Unit tests for matching and ranking.
"""

import pytest
from career_copilot.models import Job, JobType, SkillEvidence, SkillLevel, MatchResult, RequirementMatch
from career_copilot.match import Matcher, match_job


class TestMatcher:
    """Test matching logic."""

    @pytest.fixture
    def job(self):
        return Job(
            id="job_test",
            title="SDE Intern",
            company="TestCo",
            type=JobType.INTERNSHIP,
            required_skills=["Python", "SQL", "REST APIs"],
            preferred_skills=["FastAPI", "PostgreSQL", "Docker"],
            raw_text="Test job",
        )

    @pytest.fixture
    def skill_evidence(self):
        return [
            SkillEvidence(
                skill="python",
                level=SkillLevel.DEMONSTRATED,
                fact_ids=["proj.01"],
                freshness_weight=1.0,
            ),
            SkillEvidence(
                skill="sql",
                level=SkillLevel.DEMONSTRATED,
                fact_ids=["proj.01"],
                freshness_weight=1.0,
            ),
            SkillEvidence(
                skill="rest api",
                level=SkillLevel.CLAIMED,
                fact_ids=[],
                freshness_weight=1.0,
            ),
            SkillEvidence(
                skill="fastapi",
                level=SkillLevel.MISSING,
                fact_ids=[],
                freshness_weight=0.0,
            ),
            SkillEvidence(
                skill="postgresql",
                level=SkillLevel.MISSING,
                fact_ids=[],
                freshness_weight=0.0,
            ),
            SkillEvidence(
                skill="docker",
                level=SkillLevel.MISSING,
                fact_ids=[],
                freshness_weight=0.0,
            ),
        ]

    def test_match_job_structure(self, job, skill_evidence):
        result = match_job(job, skill_evidence)
        assert isinstance(result, MatchResult)
        assert result.job_id == "job_test"
        assert 0 <= result.score <= 1
        assert len(result.per_requirement) == 6  # 3 required + 3 preferred

    def test_requirement_match_structure(self, job, skill_evidence):
        result = match_job(job, skill_evidence)
        for rm in result.per_requirement:
            assert isinstance(rm, RequirementMatch)
            assert rm.requirement in job.required_skills + job.preferred_skills
            assert rm.evidence_level in ("demonstrated", "claimed", "missing")
            assert 0 <= rm.similarity_score <= 1
            assert 0 <= rm.freshness_weight <= 1
            assert rm.weighted_score >= 0
            assert len(rm.reason) > 0

    def test_demonstrated_skills_score_higher(self, job, skill_evidence):
        result = match_job(job, skill_evidence)
        python_match = next(rm for rm in result.per_requirement if rm.requirement == "Python")
        fastapi_match = next(rm for rm in result.per_requirement if rm.requirement == "FastAPI")

        assert python_match.evidence_level == "demonstrated"
        assert fastapi_match.evidence_level == "missing"
        assert python_match.weighted_score > fastapi_match.weighted_score

    def test_exact_match_bonus(self, job, skill_evidence):
        # Python should get exact match bonus
        result = match_job(job, skill_evidence)
        python_match = next(rm for rm in result.per_requirement if rm.requirement == "Python")
        assert python_match.exact_match is True

    def test_why_not_for_low_score(self, job, skill_evidence):
        # Create evidence with mostly missing skills
        low_evidence = [
            SkillEvidence(skill="python", level=SkillLevel.MISSING, fact_ids=[], freshness_weight=0.0),
            SkillEvidence(skill="sql", level=SkillLevel.MISSING, fact_ids=[], freshness_weight=0.0),
        ]
        result = match_job(job, low_evidence)
        assert result.why_not is not None
        assert "Missing required skills" in result.why_not