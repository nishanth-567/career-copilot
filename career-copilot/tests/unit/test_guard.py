"""
Unit tests for Truth Guard.
"""

import pytest
from career_copilot.models import Profile, Fact, FactType, ProjectFact, GuardLayer, GuardVerdict
from career_copilot.guard import TruthGuard


class TestTruthGuard:
    """Test Truth Guard verification."""

    @pytest.fixture
    def profile_facts(self):
        return [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day with 99.9% uptime.",
                tags=["python", "fastapi", "postgresql", "rest api"],
                source="https://github.com/test/api",
                date="2026-06",
                tools=["FastAPI", "PostgreSQL", "Docker"],
                outcome="10k req/day, 99.9% uptime",
                your_role="Solo developer",
                repo_url="https://github.com/test/api",
            ),
            ProjectFact(
                id="proj.test.02",
                type=FactType.PROJECT,
                text="Developed a machine learning pipeline with PyTorch, achieving 92% accuracy on test set.",
                tags=["python", "pytorch", "machine learning"],
                source="https://github.com/test/ml",
                date="2026-08",
                tools=["PyTorch", "Python"],
                outcome="92% accuracy",
                your_role="Solo developer",
            ),
        ]

    @pytest.fixture
    def guard(self, profile_facts):
        return TruthGuard(profile_facts)

    def test_structure_layer_passes_with_valid_fact_ids(self, guard):
        result = guard.verify(
            "Built a REST API with FastAPI",
            ["proj.test.01"],
            "bullet",
        )
        assert result.layer_results[GuardLayer.STRUCTURE] == GuardVerdict.PASSED

    def test_structure_layer_fails_with_no_fact_ids(self, guard):
        result = guard.verify(
            "Built a REST API with FastAPI",
            [],
            "bullet",
        )
        assert result.layer_results[GuardLayer.STRUCTURE] == GuardVerdict.FAILED
        assert result.final_status == "rejected"

    def test_structure_layer_fails_with_invalid_fact_id(self, guard):
        result = guard.verify(
            "Built a REST API",
            ["proj.fake.99"],
            "bullet",
        )
        assert result.layer_results[GuardLayer.STRUCTURE] == GuardVerdict.FAILED

    def test_rules_layer_catches_inflated_number(self, guard):
        # Fact says 10k req/day, bullet says 100k
        result = guard.verify(
            "Built a REST API handling 100k requests/day",
            ["proj.test.01"],
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.FAILED
        assert "100k" in (result.unsupported_phrase or "")

    def test_rules_layer_catches_fake_tool(self, guard):
        result = guard.verify(
            "Built a REST API using Kubernetes",
            ["proj.test.01"],  # Fact doesn't mention Kubernetes
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.FAILED

    def test_rules_layer_catches_leadership_verb(self, guard):
        result = guard.verify(
            "Led the development of a REST API",
            ["proj.test.01"],  # Fact says "Solo developer", not "Led"
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.FAILED
        assert "led" in (result.unsupported_phrase or "").lower()

    def test_rules_layer_catches_team_size(self, guard):
        result = guard.verify(
            "Built a REST API in a team of 5",
            ["proj.test.01"],  # Fact says "Solo developer"
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.FAILED

    def test_rules_layer_catches_deployment_claim(self, guard):
        result = guard.verify(
            "Deployed the REST API to production",
            ["proj.test.01"],  # Fact doesn't mention deployment
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.FAILED

    def test_rules_layer_passes_valid_bullet(self, guard):
        result = guard.verify(
            "Built a REST API using FastAPI and PostgreSQL",
            ["proj.test.01"],
            "bullet",
        )
        assert result.layer_results[GuardLayer.RULES] == GuardVerdict.PASSED

    def test_combined_verdict_rejected_on_any_fail(self, guard):
        result = guard.verify(
            "Led a team of 10 to build a Kubernetes system with 99.99% uptime",
            ["proj.test.01"],
            "bullet",
        )
        assert result.final_status == "rejected"
        assert result.failed_layer is not None

    def test_ledger_entry_creation(self, guard, profile_facts):
        profile = Profile(facts=profile_facts, graduation_year=2026, graduation_month=5, degree_branch="CS")
        result = guard.verify("Built a REST API with FastAPI", ["proj.test.01"], "bullet")
        entry = guard.create_ledger_entry(result, profile.compute_profile_hash(), "job_test")

        assert entry.id.startswith("le_")
        assert entry.item_text == "Built a REST API with FastAPI"
        assert entry.fact_ids == ["proj.test.01"]
        assert entry.final_status == result.final_status
        assert entry.profile_hash == profile.compute_profile_hash()