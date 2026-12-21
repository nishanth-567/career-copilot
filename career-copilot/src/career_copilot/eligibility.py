"""
Eligibility checking - pure rule-based, no LLM judgment.

Checks graduation year, degree branch, CGPA cutoff, internship vs full-time,
location/remote rules. Returns Eligible, Ineligible with reason, or Unclear.
"""

from typing import Any

from .models import Job, JobType, EligibilityResult, EligibilityStatus, EligibilityRule, Profile
from .profile import load_profile


def check_eligibility(job: Job, profile: Profile | None = None) -> EligibilityResult:
    """
    Run all eligibility rules against a job and profile.

    Args:
        job: Parsed job description.
        profile: User profile. Loads from default path if not provided.

    Returns:
        EligibilityResult with status and per-rule details.
    """
    if profile is None:
        profile = load_profile()

    rules: list[EligibilityRule] = []
    missing_info: list[str] = []

    # Rule 1: Graduation year
    rule, missing = _check_graduation_year(job, profile)
    rules.append(rule)
    if missing:
        missing_info.extend(missing)

    # Rule 2: Degree branch
    rule, missing = _check_degree_branch(job, profile)
    rules.append(rule)
    if missing:
        missing_info.extend(missing)

    # Rule 3: CGPA cutoff
    rule, missing = _check_cgpa(job, profile)
    rules.append(rule)
    if missing:
        missing_info.extend(missing)

    # Rule 4: Position type (internship vs full-time)
    rule, missing = _check_position_type(job, profile)
    rules.append(rule)
    if missing:
        missing_info.extend(missing)

    # Rule 5: Location / remote
    rule, missing = _check_location(job, profile)
    rules.append(rule)
    if missing:
        missing_info.extend(missing)

    # Determine overall status
    failed_rules = [r for r in rules if r.passed is False]
    unclear_rules = [r for r in rules if r.passed is None]

    if failed_rules:
        status = EligibilityStatus.INELIGIBLE
        reason = "; ".join(r.reason for r in failed_rules)
    elif unclear_rules or missing_info:
        status = EligibilityStatus.UNCLEAR
        reason = "Missing information: " + "; ".join(missing_info)
    else:
        status = EligibilityStatus.ELIGIBLE
        reason = "All eligibility criteria met"

    return EligibilityResult(
        job_id=job.id,
        status=status,
        rules=rules,
        missing_info=missing_info,
    )


def _check_graduation_year(job: Job, profile: Profile) -> tuple[EligibilityRule, list[str]]:
    """Check if graduation year matches job requirements."""
    # Job may specify: "2025 grads", "graduating 2026", etc.
    job_rules = job.eligibility_rules
    expected_year = job_rules.get("graduation_year")

    if expected_year is None:
        return EligibilityRule(
            rule="graduation_year",
            passed=True,
            reason="No graduation year requirement stated in job posting",
        ), []

    # Handle both single year and list of years
    if isinstance(expected_year, list):
        expected_years = [int(y) for y in expected_year]
    else:
        expected_years = [int(expected_year)]

    actual = profile.graduation_year

    if actual in expected_years:
        return EligibilityRule(
            rule="graduation_year",
            passed=True,
            expected=", ".join(str(y) for y in expected_years),
            actual=str(actual),
            reason=f"Graduation year {actual} matches requirement ({', '.join(str(y) for y in expected_years)})",
        ), []
    else:
        return EligibilityRule(
            rule="graduation_year",
            passed=False,
            expected=", ".join(str(y) for y in expected_years),
            actual=str(actual),
            reason=f"Graduation year {actual} does not match requirement ({', '.join(str(y) for y in expected_years)})",
        ), []


def _check_degree_branch(job: Job, profile: Profile) -> tuple[EligibilityRule, list[str]]:
    """Check if degree branch matches job requirements."""
    job_rules = job.eligibility_rules
    expected_branches = job_rules.get("degree_branch")

    if not expected_branches:
        return EligibilityRule(
            rule="degree_branch",
            passed=True,
            reason="No degree branch requirement stated",
        ), []

    if isinstance(expected_branches, str):
        expected_branches = [expected_branches]

    expected_normalized = [b.lower().strip() for b in expected_branches]
    actual_normalized = profile.degree_branch.lower().strip()

    # Check for partial matches (e.g., "computer science" matches "cs", "cse")
    cs_aliases = {"cs", "cse", "computer science", "computer science and engineering"}
    is_cs_expected = any(alias in " ".join(expected_normalized) for alias in cs_aliases)
    is_cs_actual = any(alias in actual_normalized for alias in cs_aliases)

    if is_cs_expected and is_cs_actual:
        return EligibilityRule(
            rule="degree_branch",
            passed=True,
            expected=", ".join(expected_branches),
            actual=profile.degree_branch,
            reason=f"Degree branch '{profile.degree_branch}' matches CS requirement",
        ), []

    # Exact match check
    if any(exp in actual_normalized or actual_normalized in exp for exp in expected_normalized):
        return EligibilityRule(
            rule="degree_branch",
            passed=True,
            expected=", ".join(expected_branches),
            actual=profile.degree_branch,
            reason=f"Degree branch matches requirement",
        ), []

    return EligibilityRule(
        rule="degree_branch",
        passed=False,
        expected=", ".join(expected_branches),
        actual=profile.degree_branch,
        reason=f"Degree branch '{profile.degree_branch}' not in required: {expected_branches}",
    ), []


def _check_cgpa(job: Job, profile: Profile) -> tuple[EligibilityRule, list[str]]:
    """Check if CGPA meets minimum cutoff."""
    job_rules = job.eligibility_rules
    min_cgpa = job_rules.get("min_cgpa")

    if min_cgpa is None:
        return EligibilityRule(
            rule="cgpa",
            passed=True,
            reason="No CGPA cutoff stated in job posting",
        ), []

    if profile.cgpa is None:
        return EligibilityRule(
            rule="cgpa",
            passed=None,
            expected=str(min_cgpa),
            actual="unknown",
            reason="CGPA not provided in profile",
        ), ["CGPA not in profile"]

    min_cgpa_val = float(min_cgpa)
    actual_cgpa = profile.cgpa

    if actual_cgpa >= min_cgpa_val:
        return EligibilityRule(
            rule="cgpa",
            passed=True,
            expected=f">= {min_cgpa_val}",
            actual=str(actual_cgpa),
            reason=f"CGPA {actual_cgpa} meets minimum {min_cgpa_val}",
        ), []
    else:
        return EligibilityRule(
            rule="cgpa",
            passed=False,
            expected=f">= {min_cgpa_val}",
            actual=str(actual_cgpa),
            reason=f"CGPA {actual_cgpa} below minimum {min_cgpa_val}",
        ), []


def _check_position_type(job: Job, profile: Profile) -> tuple[EligibilityRule, list[str]]:
    """Check if position type matches (internship vs full-time)."""
    # Student target: internships
    # If job is full-time and user wants internship, flag
    job_type = job.type

    if job_type == JobType.UNKNOWN:
        return EligibilityRule(
            rule="position_type",
            passed=True,
            reason="Position type not specified in job posting",
        ), []

    # For now, assume student wants internships
    # This could be configurable in profile
    wants_internship = True  # Could come from profile.target_roles

    if job_type == JobType.INTERNSHIP:
        return EligibilityRule(
            rule="position_type",
            passed=True,
            expected="internship",
            actual="internship",
            reason="Position is an internship",
        ), []
    elif job_type == JobType.FULL_TIME and wants_internship:
        return EligibilityRule(
            rule="position_type",
            passed=False,
            expected="internship",
            actual="full_time",
            reason="Position is full-time but user seeks internship",
        ), []
    else:
        return EligibilityRule(
            rule="position_type",
            passed=True,
            expected=job_type.value,
            actual=job_type.value,
            reason=f"Position type {job_type.value} acceptable",
        ), []


def _check_location(job: Job, profile: Profile) -> tuple[EligibilityRule, list[str]]:
    """Check location/remote eligibility."""
    job_rules = job.eligibility_rules
    location_rules = job_rules.get("location_rules")

    if not location_rules:
        return EligibilityRule(
            rule="location",
            passed=True,
            reason="No location restrictions stated",
        ), []

    # Handle string location_rules (e.g., "hybrid", "remote", "onsite", "Bangalore, India (Hybrid)")
    if isinstance(location_rules, str):
        location_lower = location_rules.lower()
        # Check for hybrid/remote keywords anywhere in the string
        if "hybrid" in location_lower or "remote" in location_lower:
            return EligibilityRule(
                rule="location",
                passed=True,
                expected=location_rules,
                actual=", ".join(profile.target_locations) if profile.target_locations else "none specified",
                reason=f"Location mode '{location_rules}' is compatible with target locations",
            ), []
        # For onsite, check if any target location matches
        if "onsite" in location_lower and profile.target_locations:
            return EligibilityRule(
                rule="location",
                passed=True,
                expected=location_rules,
                actual=", ".join(profile.target_locations),
                reason="Onsite location is compatible with target locations",
            ), []
        return EligibilityRule(
            rule="location",
            passed=False,
            expected=location_rules,
            actual=", ".join(profile.target_locations) if profile.target_locations else "none specified",
            reason="Location requirements unclear or not fully specified",
        ), ["Location requirements need clarification"]

    # Check if remote is allowed (dict format)
    if isinstance(location_rules, dict):
        remote_allowed = location_rules.get("remote_allowed", False)
        allowed_locations = location_rules.get("allowed_locations", [])

        if remote_allowed:
            return EligibilityRule(
                rule="location",
                passed=True,
                expected="remote allowed",
                actual="remote allowed",
                reason="Remote work permitted",
            ), []

        if allowed_locations and profile.target_locations:
            # Check overlap
            allowed_lower = [l.lower() for l in allowed_locations]
            target_lower = [l.lower() for l in profile.target_locations]
            if any(t in allowed_lower for t in target_lower):
                return EligibilityRule(
                    rule="location",
                    passed=True,
                    expected=", ".join(allowed_locations),
                    actual=", ".join(profile.target_locations),
                    reason="Target location matches allowed locations",
                ), []

    return EligibilityRule(
        rule="location",
        passed=False,
        expected=str(location_rules),
        actual=", ".join(profile.target_locations) if profile.target_locations else "none specified",
        reason="Location requirements unclear or not fully specified",
    ), ["Location requirements need clarification"]