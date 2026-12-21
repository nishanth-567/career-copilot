"""
Evidence Engine - determines skill levels (Demonstrated/Claimed/Missing)
using profile facts + GitHub analysis + freshness decay.
"""

from datetime import datetime, timedelta
from typing import Any
from collections import defaultdict

from .config import get_config
from .models import Profile, SkillEvidence, SkillLevel, Fact, FactType
from .profile import load_profile


# Skill normalization mapping (canonical skill -> aliases)
# Order matters: first match wins. Put more specific categories first.
SKILL_ALIASES: dict[str, list[str]] = {
    "machine learning": ["machine learning", "ml", "deep learning", "dl", "pytorch", "tensorflow", "keras", "sklearn", "scikit-learn"],
    "deep learning": ["deep learning", "dl", "pytorch", "tensorflow", "keras"],
    "llm": ["llm", "large language model", "gpt", "bert", "llama"],
    "rag": ["rag", "retrieval augmented generation"],
    "fine-tuning": ["fine-tuning", "finetuning", "lora", "qlora"],
    "nlp": ["nlp", "natural language processing", "transformers", "huggingface"],
    "data structures": ["data structures", "algorithms", "dsa"],
    "sql": ["sql", "postgresql", "mysql", "sqlite", "postgres"],
    "postgresql": ["postgresql", "postgres", "psql"],
    "mongodb": ["mongodb", "mongo", "nosql"],
    "redis": ["redis", "caching"],
    "elasticsearch": ["elasticsearch", "elastic search"],
    "kafka": ["kafka", "apache kafka", "message queue"],
    "rabbitmq": ["rabbitmq", "message broker"],
    "git": ["git", "github", "version control"],
    "docker": ["docker", "containerization", "containers"],
    "kubernetes": ["kubernetes", "k8s", "container orchestration"],
    "aws": ["aws", "amazon web services", "ec2", "s3", "lambda"],
    "gcp": ["gcp", "google cloud", "cloud run", "bigquery"],
    "azure": ["azure", "microsoft azure"],
    "linux": ["linux", "unix", "bash", "shell scripting"],
    "rest api": ["rest", "rest api", "restful", "api design"],
    "graphql": ["graphql"],
    "react": ["react", "reactjs", "react.js"],
    "node.js": ["node", "nodejs", "node.js", "express"],
    "typescript": ["typescript", "ts"],
    "java": ["java", "spring", "spring boot"],
    "c++": ["c++", "cpp", "c plus plus"],
    "cpp": ["c++", "cpp"],
    "go": ["go", "golang"],
    "rust": ["rust"],
    "python": ["python", "py", "python3"],
    "pandas": ["pandas", "dataframe"],
    "numpy": ["numpy", "np"],
    "matplotlib": ["matplotlib", "plotting"],
    "opencv": ["opencv", "cv2", "computer vision"],
    "mlops": ["mlops", "mlflow", "kubeflow", "model deployment"],
    "ci/cd": ["ci/cd", "ci cd", "github actions", "gitlab ci", "jenkins"],
    "testing": ["testing", "pytest", "unit testing", "integration testing", "tdd"],
    "system design": ["system design", "distributed systems", "scalability"],
    "microservices": ["microservices", "service mesh", "grpc"],
}


def normalize_skill(skill: str) -> str:
    """Normalize skill to canonical form."""
    skill_lower = skill.lower().strip()
    for canonical, aliases in SKILL_ALIASES.items():
        if skill_lower in aliases or any(alias in skill_lower for alias in aliases):
            return canonical
    return skill_lower


def get_canonical_skills(profile: Profile) -> list[str]:
    """Get deduplicated canonical skills from profile."""
    canonical = set()
    for skill in profile.skills:
        canonical.add(normalize_skill(skill))
    return sorted(canonical)


def extract_skills_from_facts(profile: Profile) -> dict[str, list[str]]:
    """Extract skill -> fact_id mapping from profile facts."""
    skill_to_facts: dict[str, list[str]] = defaultdict(list)

    for fact in profile.facts:
        if fact.type == FactType.SKILL:
            canonical = normalize_skill(fact.text)
            skill_to_facts[canonical].append(fact.id)
        elif fact.type == FactType.PROJECT:
            # Extract skills from project tags
            for tag in fact.tags:
                canonical = normalize_skill(tag)
                skill_to_facts[canonical].append(fact.id)

    return dict(skill_to_facts)


def compute_freshness_weight(last_date_str: str | None) -> float:
    """Compute freshness weight based on last evidence date."""
    config = get_config()
    freshness = config.freshness

    if not last_date_str:
        return freshness.minimum_weight

    try:
        # Parse YYYY-MM or YYYY-MM-DD
        parts = last_date_str.split("-")
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 else 1
        last_date = datetime(year, month, 1)
    except (ValueError, IndexError):
        return freshness.minimum_weight

    now = datetime.now()
    months_diff = (now.year - last_date.year) * 12 + (now.month - last_date.month)

    if months_diff <= freshness.full_weight_months:
        return 1.0
    elif months_diff <= freshness.decay_start_months:
        return 1.0
    else:
        decay_months = months_diff - freshness.decay_start_months
        weight = 1.0 - (decay_months * freshness.decay_rate_per_month)
        return max(weight, freshness.minimum_weight)


async def analyze_github_repos(profile: Profile) -> dict[str, dict[str, Any]]:
    """
    Analyze GitHub repositories for skill signals.

    Returns: skill -> {languages, dependencies, tests, docker, ci, readme_quality, last_commit}
    """
    config = get_config()
    github_config = config.github

    if not github_config.token or not github_config.username:
        return {}

    # Import here to avoid circular imports
    from .github_client import GitHubClient

    client = GitHubClient(github_config.token)

    try:
        repos = await client.get_user_repos(
            github_config.username,
            max_repos=github_config.max_repos,
            include_forks=github_config.include_forks,
            include_archived=github_config.include_archived,
        )

        skill_signals: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "languages": {},
            "dependencies": [],
            "has_tests": False,
            "has_docker": False,
            "has_ci": False,
            "readme_quality": 0.0,
            "last_commit": None,
            "repo_count": 0,
        })

        for repo in repos:
            # Get languages
            languages = await client.get_repo_languages(repo.full_name)

            # Get repo contents for signals
            contents = await client.get_repo_contents(repo.full_name)

            # Analyze for skill signals
            signals = _analyze_repo_contents(contents, languages)

            # Map signals to skills
            for skill, weight in signals.items():
                canonical = normalize_skill(skill)
                skill_signals[canonical]["languages"].update(languages)
                skill_signals[canonical]["dependencies"].extend(signals.get("dependencies", []))
                if signals.get("has_tests"):
                    skill_signals[canonical]["has_tests"] = True
                if signals.get("has_docker"):
                    skill_signals[canonical]["has_docker"] = True
                if signals.get("has_ci"):
                    skill_signals[canonical]["has_ci"] = True
                skill_signals[canonical]["readme_quality"] = max(
                    skill_signals[canonical]["readme_quality"],
                    signals.get("readme_quality", 0.0)
                )
                if repo.pushed_at:
                    pushed = datetime.fromisoformat(repo.pushed_at.replace("Z", "+00:00"))
                    if not skill_signals[canonical]["last_commit"] or pushed > skill_signals[canonical]["last_commit"]:
                        skill_signals[canonical]["last_commit"] = pushed
                skill_signals[canonical]["repo_count"] += 1

        return dict(skill_signals)

    except Exception as e:
        # Log error but don't fail - GitHub is supplementary evidence
        print(f"Warning: GitHub analysis failed: {e}")
        return {}


def _analyze_repo_contents(contents: list[dict], languages: dict[str, int]) -> dict[str, Any]:
    """Analyze repository contents for skill signals."""
    signals = {
        "dependencies": [],
        "has_tests": False,
        "has_docker": False,
        "has_ci": False,
        "readme_quality": 0.0,
    }

    file_names = [c["name"].lower() for c in contents if c["type"] == "file"]

    # Check for key files
    if any(f in file_names for f in ["dockerfile", "dockerfile.prod", "dockerfile.dev"]):
        signals["has_docker"] = True

    if any(f in file_names for f in [".github/workflows", ".gitlab-ci.yml", "jenkinsfile", ".circleci"]):
        signals["has_ci"] = True

    if any(f.startswith("test") or f.endswith("_test.py") or f.startswith("spec") for f in file_names):
        signals["has_tests"] = True

    # Dependencies from common files
    dep_files = {
        "requirements.txt": "python",
        "pyproject.toml": "python",
        "package.json": "javascript",
        "go.mod": "go",
        "cargo.toml": "rust",
        "pom.xml": "java",
        "build.gradle": "java",
    }

    for dep_file, lang in dep_files.items():
        if dep_file in file_names:
            signals["dependencies"].append(lang)

    # README quality (simple heuristic)
    readme_files = [f for f in file_names if f.startswith("readme")]
    if readme_files:
        signals["readme_quality"] = 0.5  # Base score for having README

    return signals


def build_skill_evidence(
    profile: Profile,
    job_required_skills: list[str],
    job_preferred_skills: list[str],
    github_signals: dict[str, dict[str, Any]] | None = None,
) -> list[SkillEvidence]:
    """
    Build complete skill evidence for a job.

    Determines level: Demonstrated (profile fact + GitHub), Claimed (profile only), Missing (job requires, not in profile).
    """
    if github_signals is None:
        github_signals = {}

    # Get skills from profile facts
    fact_skills = extract_skills_from_facts(profile)
    canonical_profile_skills = get_canonical_skills(profile)

    # All skills to evaluate
    all_skills = set()
    all_skills.update(normalize_skill(s) for s in job_required_skills)
    all_skills.update(normalize_skill(s) for s in job_preferred_skills)
    all_skills.update(canonical_profile_skills)
    all_skills.update(github_signals.keys())

    evidence_list: list[SkillEvidence] = []

    for skill in sorted(all_skills):
        # Determine level
        in_profile = skill in canonical_profile_skills
        in_github = skill in github_signals
        in_facts = skill in fact_skills

        if in_facts or in_github:
            level = SkillLevel.DEMONSTRATED
            fact_ids = fact_skills.get(skill, [])
            repo_signals = github_signals.get(skill, {})
            last_date = repo_signals.get("last_commit")
            last_date_str = last_date.isoformat() if last_date else None
        elif in_profile:
            level = SkillLevel.CLAIMED
            fact_ids = []
            repo_signals = {}
            last_date_str = None
        else:
            level = SkillLevel.MISSING
            fact_ids = []
            repo_signals = {}
            last_date_str = None

        freshness = compute_freshness_weight(last_date_str)

        evidence_list.append(SkillEvidence(
            skill=skill,
            level=level,
            fact_ids=fact_ids,
            repo_signals=repo_signals,
            last_evidence_date=last_date_str,
            freshness_weight=freshness,
        ))

    return evidence_list


def get_skill_evidence_for_job(
    job_id: str,
    profile: Profile | None = None,
) -> list[SkillEvidence]:
    """Convenience function to get skill evidence for a job."""
    if profile is None:
        profile = load_profile()

    # This would typically be called after job parsing
    # For now, return empty - actual implementation integrates with match.py
    return []


# Sync wrapper for GitHub analysis (for CLI use)
def analyze_github_repos_sync(profile: Profile) -> dict[str, dict[str, Any]]:
    """Synchronous wrapper for GitHub analysis."""
    import asyncio
    return asyncio.run(analyze_github_repos(profile))