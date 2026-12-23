"""The rule layer matches whole words and whole numbers."""

import pytest

from career_copilot.guard import TruthGuard
from career_copilot.models import FactType, ProjectFact

TEXT = (
    "Handled 100 requests with 99.9% uptime and 10,000 users. Delivered a GitHub tool "
    "on PostgreSQL."
)


def _check(claim):
    fact = ProjectFact(
        id="proj.api.01", type=FactType.PROJECT, text=TEXT, tags=[], source="x", date="2026-06"
    )
    return TruthGuard([fact])._check_rules(claim, ["proj.api.01"])[0].value


@pytest.mark.parametrize(
    "claim",
    [
        "Led the API work",
        "Handled 10 requests",
        "Handled 100k requests",
        "Reached 9% uptime",
        "Used Git",
        "Took the tool live",
    ],
)
def test_partial_matches_are_rejected(claim):
    assert _check(claim) == "failed"


@pytest.mark.parametrize(
    "claim",
    [
        "Handled 100 requests",
        "Kept 99.9% uptime",
        "Served 10000 users",
        "Built on GitHub and PostgreSQL",
        "Wrote SQL",
    ],
)
def test_supported_claims_pass(claim):
    assert _check(claim) == "passed"
