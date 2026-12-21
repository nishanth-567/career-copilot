"""
Unit tests for field mapper.
"""

import numpy as np
import pytest

from career_copilot.autofill.adapters.base import FormField
from career_copilot.autofill.mapper import FieldMapper


class TestFieldMapper:
    """Test field mapping logic."""

    @pytest.fixture
    def mapper(self):
        return FieldMapper()

    @pytest.fixture
    def profile_data(self):
        return {
            "full_name": "Test User",
            "email": "test@example.com",
            "phone": "+91-9876543210",
            "linkedin_url": "https://linkedin.com/in/test",
            "github_url": "https://github.com/test",
            "university": "IIIT Hyderabad",
            "degree": "B.Tech",
            "degree_branch": "Computer Science",
            "graduation_year": "2026",
            "cgpa": "8.5",
            "notice_period_days": "0",
            "availability_date": "2026-06-01",
        }

    def test_exact_match_name(self, mapper, profile_data):
        field = FormField(
            name="full_name", label="Full Name", field_type="text", required=True
        )
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["full_name"]["value"] == "Test User"
        assert mappings["full_name"]["confidence"] >= 0.95
        assert mappings["full_name"]["source"] == "exact_rule"

    def test_exact_match_email(self, mapper, profile_data):
        field = FormField(name="email", label="Email Address", field_type="email", required=True)
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["email"]["value"] == "test@example.com"
        assert mappings["email"]["source"] == "exact_rule"

    def test_exact_match_linkedin(self, mapper, profile_data):
        field = FormField(name="linkedin", label="LinkedIn Profile", field_type="url", required=False)
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["linkedin"]["value"] == "https://linkedin.com/in/test"
        assert mappings["linkedin"]["source"] == "exact_rule"

    def test_exact_match_graduation_year(self, mapper, profile_data):
        field = FormField(name="grad_year", label="Graduation Year", field_type="number", required=True)
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["grad_year"]["value"] == "2026"

    def test_exact_match_cgpa(self, mapper, profile_data):
        field = FormField(name="cgpa", label="CGPA", field_type="number", required=True)
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["cgpa"]["value"] == "8.5"

    def test_no_match_low_confidence(self, mapper, profile_data):
        field = FormField(name="unknown", label="Random Field", field_type="text", required=False)
        mappings = mapper.map_fields([field], profile_data)
        assert mappings["unknown"]["value"] is None
        assert mappings["unknown"]["source"] in ("no_match", "needs_review")

    @pytest.mark.parametrize(
        "label",
        [
            "I certify that my answers are true",
            "Work authorization",
            "Gender",
            "Disability self-identification",
            "CAPTCHA verification",
        ],
    )
    def test_attestation_sensitive_and_challenge_fields_are_manual(self, mapper, profile_data, label):
        profile_data.update({
            "work_authorization": "authorized",
            "gender": "unspecified",
            "captcha": "token",
        })
        field = FormField(name="screening", label=label, field_type="text", required=True)

        mapping = mapper._map_single_field(field, profile_data, list(profile_data), np.array([]))

        assert mapping["value"] is None
        assert mapping["source"] == "manual_review"
