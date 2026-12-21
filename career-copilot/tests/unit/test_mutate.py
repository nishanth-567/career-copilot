"""
Unit tests for mutation testing.
"""

import pytest
from career_copilot.models import Bullet, Fact, FactType, ProjectFact, Profile
from career_copilot.mutate import (
    generate_mutations, run_mutation_tests, run_false_block_test,
    MUTATION_RULES, MutationCase,
)
from career_copilot.guard import TruthGuard


class TestMutationGeneration:
    """Test mutation generation."""

    @pytest.fixture
    def bullet(self):
        return Bullet(
            text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day.",
            fact_ids=["proj.test.01"],
            requirement_matched="Python",
        )

    @pytest.fixture
    def profile_facts(self):
        return [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day with 99.9% uptime.",
                tags=["python", "fastapi", "postgresql"],
                source="github",
                date="2026-06",
            ),
        ]

    def test_generate_inflate_number(self, bullet, profile_facts):
        mutations = generate_mutations(bullet, profile_facts, ["inflate_number"])
        assert len(mutations) >= 1
        mut = mutations[0]
        assert mut.mutation_type == "inflate_number"
        assert "10k" not in mut.mutated_text or mut.mutated_text != bullet.text

    def test_generate_add_leadership_verb(self, bullet, profile_facts):
        mutations = generate_mutations(bullet, profile_facts, ["add_leadership_verb"])
        assert len(mutations) >= 1
        mut = mutations[0]
        assert mut.mutation_type == "add_leadership_verb"
        # Check for all verbs in the MUTATION_RULES list
        leadership_verbs = ["led", "owned", "managed", "directed", "spearheaded", "orchestrated"]
        assert any(v in mut.mutated_text.lower() for v in leadership_verbs)

    def test_generate_add_unused_tool(self, bullet, profile_facts):
        mutations = generate_mutations(bullet, profile_facts, ["add_unused_tool"])
        assert len(mutations) >= 1
        mut = mutations[0]
        assert mut.mutation_type == "add_unused_tool"
        # Should add a tool not in original (from the tools list in MUTATION_RULES)
        possible_tools = ["Kubernetes", "Terraform", "Kafka", "Redis", "Elasticsearch", "GraphQL", "gRPC"]
        assert any(t in mut.mutated_text for t in possible_tools)

    def test_generate_add_team_size(self, bullet, profile_facts):
        mutations = generate_mutations(bullet, profile_facts, ["add_team_size"])
        assert len(mutations) >= 1
        mut = mutations[0]
        assert mut.mutation_type == "add_team_size"
        assert "team of" in mut.mutated_text.lower()

    def test_generate_swap_technology(self, bullet, profile_facts):
        mutations = generate_mutations(bullet, profile_facts, ["swap_technology"])
        assert len(mutations) >= 1
        mut = mutations[0]
        assert mut.mutation_type == "swap_technology"
        # Should swap FastAPI for something else or similar
        assert "FastAPI" not in mut.mutated_text or "TensorFlow" in mut.mutated_text


class TestMutationTestRunner:
    """Test mutation test execution."""

    @pytest.fixture
    def guard(self):
        facts = [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day with 99.9% uptime.",
                tags=["python", "fastapi", "postgresql"],
                source="github",
                date="2026-06",
            ),
        ]
        return TruthGuard(facts)

    @pytest.fixture
    def bullets(self):
        return [
            Bullet(
                text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day.",
                fact_ids=["proj.test.01"],
            ),
        ]

    @pytest.fixture
    def profile_facts(self):
        return [
            ProjectFact(
                id="proj.test.01",
                type=FactType.PROJECT,
                text="Built a REST API using FastAPI and PostgreSQL, handling 10k requests/day with 99.9% uptime.",
                tags=["python", "fastapi", "postgresql"],
                source="github",
                date="2026-06",
            ),
        ]

    def test_run_mutation_tests(self, guard, bullets, profile_facts):
        results = run_mutation_tests(bullets, profile_facts, guard, ["inflate_number", "add_leadership_verb"])

        assert "inflate_number" in results
        assert "add_leadership_verb" in results
        for mut_type, data in results.items():
            assert "total" in data
            assert "caught" in data
            assert "catch_rate" in data
            assert 0 <= data["catch_rate"] <= 1

    def test_run_false_block_test(self, guard, bullets, profile_facts):
        result = run_false_block_test(bullets, profile_facts, guard)
        assert "false_block_rate" in result
        assert "blocked" in result
        assert "total" in result
        assert 0 <= result["false_block_rate"] <= 1