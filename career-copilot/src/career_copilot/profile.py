"""
Profile loading and validation.

Loads profile.yaml, validates against Pydantic models, computes profile hash.
This is the ONLY source of truth - no model ever writes to it.
"""

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .config import get_config
from .models import Profile, Fact, FactType


class ProfileLoadError(Exception):
    """Raised when profile.yaml cannot be loaded or validated."""

    pass


def load_profile(path: str | Path | None = None) -> Profile:
    """
    Load and validate profile from YAML file.

    Args:
        path: Path to profile.yaml. Defaults to config.paths.profile.

    Returns:
        Validated Profile instance.

    Raises:
        ProfileLoadError: If file not found, invalid YAML, or validation fails.
    """
    config = get_config()
    profile_path = Path(path or config.paths.profile)

    if not profile_path.exists():
        raise ProfileLoadError(
            f"Profile not found at {profile_path}. "
            f"Copy {config.paths.sample_profile} to {profile_path} and fill in your facts."
        )

    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            raw_data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ProfileLoadError(f"Invalid YAML in {profile_path}: {e}") from e

    if not raw_data:
        raise ProfileLoadError(f"Profile file {profile_path} is empty")

    try:
        profile = Profile(**raw_data)
    except ValidationError as e:
        errors = []
        for error in e.errors():
            loc = " -> ".join(str(x) for x in error["loc"])
            errors.append(f"  {loc}: {error['msg']}")
        raise ProfileLoadError(
            f"Profile validation failed:\n" + "\n".join(errors)
        ) from e

    return profile


def load_sample_profile() -> Profile:
    """Load the sample profile for reference."""
    config = get_config()
    return load_profile(config.paths.sample_profile)


def validate_profile_data(data: dict[str, Any]) -> Profile:
    """Validate raw profile data without loading from file."""
    try:
        return Profile(**data)
    except ValidationError as e:
        errors = []
        for error in e.errors():
            loc = " -> ".join(str(x) for x in error["loc"])
            errors.append(f"  {loc}: {error['msg']}")
        raise ProfileLoadError(
            f"Profile validation failed:\n" + "\n".join(errors)
        ) from e


def get_profile_hash(profile: Profile) -> str:
    """Get the profile hash for ledger integrity."""
    return profile.compute_profile_hash()


def list_fact_ids(profile: Profile) -> list[str]:
    """Get all fact IDs from profile."""
    return [fact.id for fact in profile.facts]


def get_facts_by_type(profile: Profile, fact_type: FactType) -> list[Fact]:
    """Get all facts of a specific type."""
    return profile.get_facts_by_type(fact_type)


def get_facts_by_tag(profile: Profile, tag: str) -> list[Fact]:
    """Get all facts containing a tag."""
    return profile.get_facts_by_tag(tag)