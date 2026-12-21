"""
Unit tests for eligibility checking.
"""

import pytest
from career_copilot.models import Job, JobType, Profile
from career_copilot.eligibility import check_eligibility


class TestEligibility:
    """Test eligibility checking logic."""

    @pytest.fixture
    def sample_profile(self):
        return Profile(
            facts=[],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="Computer Science",
            cgpa=8.5,
            notice_period_days=0,
            availability_date="2026-06-01",
            target_locations=["India", "Remote"],
        )

    @pytest.fixture
    def eligible_job(self):
        return Job(
            id="job_eligible",
            title="SDE Intern",
            company="TestCo",
            location="Bangalore",
            type=JobType.INTERNSHIP,
            required_skills=["Python", "SQL"],
            preferred_skills=["AWS"],
            eligibility_rules={
                "graduation_year": 2026,
                "degree_branch": "Computer Science",
                "min_cgpa": 7.0,
            },
            raw_text="Test job",
        )

    @pytest.fixture
    def ineligible_job_cgpa(self):
        return Job(
            id="job_ineligible_cgpa",
            title="SDE Intern",
            company="TestCo",
            type=JobType.INTERNSHIP,
            required_skills=["Python"],
            eligibility_rules={"min_cgpa": 9.0},  # Higher than profile
            raw_text="Test job",
        )

    @pytest.fixture
    def ineligible_job_graduation(self):
        return Job(
            id="job_ineligible_grad",
            title="SDE Intern",
            company="TestCo",
            type=JobType.INTERNSHIP,
            required_skills=["Python"],
            eligibility_rules={"graduation_year": 2025},  # Different year
            raw_text="Test job",
        )

    def test_eligible_job(self, sample_profile, eligible_job):
        result = check_eligibility(eligible_job, sample_profile)
        assert result.status.value == "eligible"
        assert all(r.passed for r in result.rules)

    def test_ineligible_cgpa(self, sample_profile, ineligible_job_cgpa):
        result = check_eligibility(ineligible_job_cgpa, sample_profile)
        assert result.status.value == "ineligible"
        failed = [r for r in result.rules if not r.passed]
        assert any(r.rule == "cgpa" for r in failed)

    def test_ineligible_graduation_year(self, sample_profile, ineligible_job_graduation):
        result = check_eligibility(ineligible_job_graduation, sample_profile)
        assert result.status.value == "ineligible"
        failed = [r for r in result.rules if not r.passed]
        assert any(r.rule == "graduation_year" for r in failed)

    def test_unclear_missing_cgpa(self):
        profile = Profile(
            facts=[],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="Computer Science",
            cgpa=None,  # Missing
            target_locations=["India"],
        )
        job = Job(
            id="job_unclear",
            title="Test",
            company="Test",
            type=JobType.INTERNSHIP,
            required_skills=["Python"],
            eligibility_rules={"min_cgpa": 7.0},
            raw_text="Test",
        )
        result = check_eligibility(job, profile)
        assert result.status.value == "unclear"
        assert "CGPA not in profile" in result.missing_info

    def test_full_time_vs_internship(self, sample_profile):
        job = Job(
            id="job_fulltime",
            title="SDE",
            company="Test",
            type=JobType.FULL_TIME,
            required_skills=["Python"],
            raw_text="Test",
        )
        result = check_eligibility(job, sample_profile)
        # Should be ineligible because profile wants internship
        assert result.status.value == "ineligible"
        failed = [r for r in result.rules if not r.passed]
        assert any(r.rule == "position_type" for r in failed)