"""
Unit tests for profile models and loading.
"""

import pytest
from pydantic import ValidationError

from career_copilot.models import (
    Profile, ProjectFact, SkillFact, EducationFact,
    FactType, SkillLevel, SkillEvidence,
)
from career_copilot.profile import load_profile, validate_profile_data, ProfileLoadError


class TestProfileModels:
    """Test Pydantic profile models."""

    def test_valid_project_fact(self):
        fact = ProjectFact(
            id="proj.test.01",
            type=FactType.PROJECT,
            text="Built X using Y with Z outcome.",
            tags=["python", "api"],
            source="https://github.com/test",
            date="2026-06",
            tools=["Python", "FastAPI"],
            outcome="10k req/day",
            your_role="Solo",
            repo_url="https://github.com/test",
        )
        assert fact.id == "proj.test.01"
        assert fact.type == FactType.PROJECT

    def test_invalid_fact_id_format(self):
        with pytest.raises(ValidationError):
            ProjectFact(
                id="invalid-id",  # Must match pattern
                type=FactType.PROJECT,
                text="Test",
                tags=[],
                source="test",
                date="2026-06",
            )

    def test_valid_education_fact(self):
        fact = EducationFact(
            id="edu.test.01",
            type=FactType.EDUCATION,
            text="B.Tech CS",
            tags=["education"],
            source="University",
            date="2026-05",
            institution="Test Uni",
            degree="B.Tech",
            branch="Computer Science",
            graduation_year=2026,
            graduation_month=5,
            cgpa=8.5,
        )
        assert fact.graduation_year == 2026
        assert fact.cgpa == 8.5

    def test_cgpa_bounds(self):
        with pytest.raises(ValidationError):
            EducationFact(
                id="edu.test.01",
                type=FactType.EDUCATION,
                text="B.Tech CS",
                tags=[],
                source="test",
                date="2026-05",
                institution="Test",
                degree="B.Tech",
                branch="CS",
                graduation_year=2026,
                graduation_month=5,
                cgpa=11.0,  # Invalid > 10
            )

    def test_profile_with_duplicate_fact_ids(self):
        with pytest.raises(ValidationError):
            Profile(
                facts=[
                    ProjectFact(
                        id="proj.test.01",
                        type=FactType.PROJECT,
                        text="Project 1",
                        tags=[], source="test", date="2026-06",
                    ),
                    ProjectFact(
                        id="proj.test.01",  # Duplicate
                        type=FactType.PROJECT,
                        text="Project 2",
                        tags=[], source="test", date="2026-06",
                    ),
                ],
                graduation_year=2026,
                graduation_month=5,
                degree_branch="CS",
            )

    def test_profile_hash_deterministic(self):
        profile = Profile(
            facts=[
                ProjectFact(
                    id="proj.test.01",
                    type=FactType.PROJECT,
                    text="Project 1",
                    tags=[], source="test", date="2026-06",
                ),
            ],
            graduation_year=2026,
            graduation_month=5,
            degree_branch="CS",
        )
        hash1 = profile.compute_profile_hash()
        hash2 = profile.compute_profile_hash()
        assert hash1 == hash2
        assert len(hash1) == 16  # SHA256 truncated to 16 chars


class TestProfileLoading:
    """Test profile loading from YAML."""

    def test_load_valid_profile(self, tmp_path, sample_profile_data):
        import yaml
        profile_file = tmp_path / "profile.yaml"
        profile_file.write_text(yaml.dump(sample_profile_data))

        profile = load_profile(profile_file)
        assert profile.graduation_year == 2026
        assert len(profile.facts) == 3

    def test_load_missing_profile(self, tmp_path):
        with pytest.raises(ProfileLoadError):
            load_profile(tmp_path / "nonexistent.yaml")

    def test_load_invalid_yaml(self, tmp_path):
        profile_file = tmp_path / "profile.yaml"
        profile_file.write_text("invalid: yaml: [")
        with pytest.raises(ProfileLoadError):
            load_profile(profile_file)

    def test_validate_profile_data(self, sample_profile_data):
        profile = validate_profile_data(sample_profile_data)
        assert isinstance(profile, Profile)


class TestSkillEvidence:
    """Test skill evidence model."""

    def test_skill_evidence_creation(self):
        evidence = SkillEvidence(
            skill="python",
            level=SkillLevel.DEMONSTRATED,
            fact_ids=["proj.test.01"],
            repo_signals={"languages": {"Python": 5000}},
            last_evidence_date="2026-06",
            freshness_weight=1.0,
        )
        assert evidence.level == SkillLevel.DEMONSTRATED
        assert evidence.freshness_weight == 1.0