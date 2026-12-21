"""
Unit tests for job parsing and models.
"""

import pytest
from pydantic import ValidationError

from career_copilot.models import Job, JobType, EligibilityStatus, EligibilityResult, EligibilityRule


class TestJobModels:
    """Test Pydantic job models."""

    def test_valid_job(self, sample_job_data):
        job = Job(**sample_job_data)
        assert job.id == "job_test_company_sde_001"
        assert job.title == "Software Development Engineer Intern"
        assert job.type == JobType.INTERNSHIP
        assert len(job.required_skills) == 4

    def test_job_type_enum(self):
        job = Job(
            id="job_test",
            title="Test",
            company="Test",
            raw_text="Test",
            type=JobType.FULL_TIME,
        )
        assert job.type == JobType.FULL_TIME

    def test_job_unknown_fields_null(self):
        job = Job(
            id="job_test",
            title="Test",
            company="Test",
            raw_text="Test",
        )
        assert job.location is None
        assert job.deadline is None
        assert job.stipend is None

    def test_eligibility_rule(self):
        rule = EligibilityRule(
            rule="graduation_year",
            passed=True,
            expected="2026",
            actual="2026",
            reason="Graduation year matches",
        )
        assert rule.passed is True

    def test_eligibility_result(self):
        result = EligibilityResult(
            job_id="job_test",
            status=EligibilityStatus.ELIGIBLE,
            rules=[],
            missing_info=[],
        )
        assert result.is_eligible is True
        assert result.is_ineligible is False

    def test_eligibility_result_unclear(self):
        result = EligibilityResult(
            job_id="job_test",
            status=EligibilityStatus.UNCLEAR,
            rules=[],
            missing_info=["CGPA not provided"],
        )
        assert result.is_eligible is False
        assert result.is_ineligible is False