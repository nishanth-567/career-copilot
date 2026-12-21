"""
Configuration management for Career Copilot.

Loads config from config.yaml and overrides with environment variables.
Uses Pydantic Settings for validation and type safety.
"""

from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMConfig(BaseSettings):
    """LLM provider configuration."""

    model_config = SettingsConfigDict(env_prefix="LLM_", extra="ignore")

    provider: Literal["openai", "anthropic", "gemini", "openrouter", "together", "groq", "ollama"] = "openai"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    model_version: str = "2024-07-18"
    temperature: float = 0.1
    max_tokens: int = 4096
    timeout_seconds: int = 180
    max_retries: int = 2
    retry_backoff_seconds: int = 2


class EmbeddingsConfig(BaseSettings):
    """Embedding model configuration."""

    model_config = SettingsConfigDict(env_prefix="EMBEDDING_", extra="ignore")

    model: str = "sentence-transformers/all-MiniLM-L6-v2"
    device: Literal["cpu", "cuda"] = "cpu"
    batch_size: int = 32
    normalize: bool = True


class MatchingConfig(BaseSettings):
    """Matching and ranking weights."""

    model_config = SettingsConfigDict(env_prefix="MATCHING_", extra="ignore")

    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "required_skill": 1.0,
            "preferred_skill": 0.5,
            "eligibility_bonus": 0.2,
            "freshness_factor": 0.3,
        }
    )
    evidence_level_multipliers: dict[str, float] = Field(
        default_factory=lambda: {
            "demonstrated": 1.0,
            "claimed": 0.4,
            "missing": 0.0,
        }
    )
    top_k_requirements: int = 15
    similarity_threshold: float = 0.72
    exact_match_bonus: float = 0.15
    low_rank_threshold: float = 0.35


class FreshnessConfig(BaseSettings):
    """Evidence freshness decay rules."""

    model_config = SettingsConfigDict(env_prefix="FRESHNESS_", extra="ignore")

    full_weight_months: int = 12
    decay_start_months: int = 12
    decay_rate_per_month: float = 0.05
    minimum_weight: float = 0.15
    date_sources: dict[str, str] = Field(
        default_factory=lambda: {
            "github_commit": "last_commit_date",
            "project_end": "project_end_date",
            "certificate": "certificate_date",
            "course_completion": "completion_date",
        }
    )


class GitHubConfig(BaseSettings):
    """GitHub API configuration."""

    model_config = SettingsConfigDict(env_prefix="GITHUB_", extra="ignore")

    token: str = ""
    username: str = ""
    api_url: str = "https://api.github.com"
    max_repos: int = 50
    include_forks: bool = False
    include_archived: bool = False
    languages_weight: float = 0.3
    dependencies_weight: float = 0.25
    tests_weight: float = 0.2
    docker_ci_weight: float = 0.15
    readme_weight: float = 0.1
    rate_limit_buffer: int = 100
    cache_ttl_hours: int = 24


class TruthGuardRulesConfig(BaseSettings):
    """Truth Guard rules layer configuration."""

    model_config = SettingsConfigDict(env_prefix="TRUTH_GUARD_RULES_", extra="ignore")

    check_numbers: bool = True
    check_percentages: bool = True
    check_tool_names: bool = True
    check_team_size: bool = True
    check_durations: bool = True
    check_leadership_verbs: bool = True
    check_deployment_claims: bool = True
    check_measured_results: bool = True
    leadership_verbs: list[str] = Field(
        default_factory=lambda: [
            "led",
            "managed",
            "owned",
            "directed",
            "spearheaded",
            "orchestrated",
        ]
    )


class TruthGuardJudgeConfig(BaseSettings):
    """Truth Guard judge layer configuration."""

    model_config = SettingsConfigDict(env_prefix="TRUTH_GUARD_JUDGE_", extra="ignore")

    enabled: bool = True
    model: str = ""  # Empty means use main LLM model
    temperature: float = 0.0
    max_tokens: int = 1024
    verdict_options: list[str] = Field(
        default_factory=lambda: ["supported", "partly_supported", "unsupported"]
    )


class TruthGuardConfig(BaseSettings):
    """Truth Guard configuration."""

    model_config = SettingsConfigDict(env_prefix="TRUTH_GUARD_", extra="ignore")

    require_fact_ids: bool = True
    rules: TruthGuardRulesConfig = Field(default_factory=TruthGuardRulesConfig)
    judge: TruthGuardJudgeConfig = Field(default_factory=TruthGuardJudgeConfig)
    accept_threshold: float = 0.8
    flag_threshold: float = 0.5


class LedgerConfig(BaseSettings):
    """Claim ledger configuration."""

    model_config = SettingsConfigDict(env_prefix="LEDGER_", extra="ignore")

    db_path: str = "ledger.db"
    profile_hash_algorithm: str = "sha256"
    retention_days: int = 365


class ConsistencyConfig(BaseSettings):
    """Consistency ledger configuration."""

    model_config = SettingsConfigDict(env_prefix="CONSISTENCY_", extra="ignore")

    db_path: str = "consistency.db"
    canonical_keys: list[str] = Field(
        default_factory=lambda: [
            "graduation_year",
            "graduation_month",
            "degree_branch",
            "cgpa",
            "availability_date",
            "notice_period_days",
            "linkedin_url",
            "github_url",
            "portfolio_url",
            "project_descriptions",
        ]
    )


class AutofillMapperConfig(BaseSettings):
    """Field mapper configuration."""

    model_config = SettingsConfigDict(env_prefix="AUTOFILL_MAPPER_", extra="ignore")

    exact_match_threshold: float = 0.95
    embedding_threshold: float = 0.80
    ask_user_below: float = 0.70


class AutofillDriftConfig(BaseSettings):
    """Drift detection configuration."""

    model_config = SettingsConfigDict(env_prefix="AUTOFILL_DRIFT_", extra="ignore")

    enabled: bool = True
    similarity_threshold: float = 0.85
    max_field_changes: int = 3


class AutofillConfig(BaseSettings):
    """Autofill engine configuration."""

    model_config = SettingsConfigDict(env_prefix="AUTOFILL_", extra="ignore")

    engine: Literal["playwright"] = "playwright"
    browser: Literal["chromium", "firefox", "webkit"] = "chromium"
    headless: bool = False  # ALWAYS false for human approval
    slow_mo_ms: int = 100
    viewport_width: int = 1280
    viewport_height: int = 800
    default_timeout_ms: int = 30000
    navigation_timeout_ms: int = 60000
    screenshot_on_fill: bool = True
    screenshot_on_error: bool = True
    dry_run_default: bool = True
    mapper: AutofillMapperConfig = Field(default_factory=AutofillMapperConfig)
    drift: AutofillDriftConfig = Field(default_factory=AutofillDriftConfig)


class PortalConfig(BaseSettings):
    """Individual portal configuration."""

    model_config = SettingsConfigDict(extra="ignore")

    enabled: bool = True
    priority: int = 1
    base_domains: list[str] = Field(default_factory=list)


class PortalsConfig(BaseSettings):
    """All portal configurations."""

    model_config = SettingsConfigDict(env_prefix="PORTALS_", extra="ignore")

    greenhouse: PortalConfig = Field(default_factory=lambda: PortalConfig(enabled=True, priority=1, base_domains=["greenhouse.io", "boards.greenhouse.io"]))
    lever: PortalConfig = Field(default_factory=lambda: PortalConfig(enabled=True, priority=2, base_domains=["lever.co", "jobs.lever.co"]))
    ashby: PortalConfig = Field(default_factory=lambda: PortalConfig(enabled=True, priority=3, base_domains=["ashbyhq.com", "jobs.ashbyhq.com"]))
    workday: PortalConfig = Field(default_factory=lambda: PortalConfig(enabled=False, priority=4, base_domains=["myworkdayjobs.com", "workday.com"]))


class TrackerConfig(BaseSettings):
    """Application tracker configuration."""

    model_config = SettingsConfigDict(env_prefix="TRACKER_", extra="ignore")

    db_path: str = "tracker.db"
    statuses: list[str] = Field(
        default_factory=lambda: [
            "saved",
            "applied",
            "assessment",
            "interview",
            "offer",
            "rejected",
            "no_response",
        ]
    )


class EvaluationConfig(BaseSettings):
    """Evaluation configuration."""

    model_config = SettingsConfigDict(env_prefix="EVAL_", extra="ignore")

    dataset_path: str = "data/jobs"
    labels_path: str = "data/labels.yaml"
    adversarial_path: str = "data/adversarial.yaml"
    honest_path: str = "data/honest.yaml"
    mutation_types: list[str] = Field(
        default_factory=lambda: [
            "inflate_number",
            "add_leadership_verb",
            "add_unused_tool",
            "add_team_size",
            "stretch_date_range",
            "claim_unmeasured_result",
            "swap_technology",
        ]
    )
    min_adversarial_samples: int = 30
    min_honest_samples: int = 20


class PathsConfig(BaseSettings):
    """File paths configuration."""

    model_config = SettingsConfigDict(env_prefix="PATHS_", extra="ignore")

    profile: str = "profile.yaml"
    config: str = "config.yaml"
    data_dir: str = "data"
    jobs_dir: str = "data/jobs"
    fixtures_dir: str = "data/fixtures"
    screenshots_dir: str = "screenshots"
    run_logs_dir: str = "run_logs"
    sample_profile: str = "profile.sample.yaml"


class LoggingConfig(BaseSettings):
    """Logging configuration."""

    model_config = SettingsConfigDict(env_prefix="LOG_", extra="ignore")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    format: Literal["json", "text"] = "json"
    file: str = "run_logs/career_copilot.log"
    max_bytes: int = 10485760
    backup_count: int = 5


class Config(BaseSettings):
    """Main configuration aggregator."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    # Sub-configurations
    llm: LLMConfig = Field(default_factory=LLMConfig)
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
    matching: MatchingConfig = Field(default_factory=MatchingConfig)
    freshness: FreshnessConfig = Field(default_factory=FreshnessConfig)
    github: GitHubConfig = Field(default_factory=GitHubConfig)
    truth_guard: TruthGuardConfig = Field(default_factory=TruthGuardConfig)
    ledger: LedgerConfig = Field(default_factory=LedgerConfig)
    consistency: ConsistencyConfig = Field(default_factory=ConsistencyConfig)
    autofill: AutofillConfig = Field(default_factory=AutofillConfig)
    portals: PortalsConfig = Field(default_factory=PortalsConfig)
    tracker: TrackerConfig = Field(default_factory=TrackerConfig)
    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @field_validator("llm", mode="before")
    @classmethod
    def _load_llm_from_yaml(cls, v: Any, info: Any) -> Any:
        # Allow YAML to override env for nested configs
        return v

    def get_llm_client_kwargs(self) -> dict[str, Any]:
        """Get kwargs for LLM client initialization."""
        return {
            "api_key": self.llm.api_key,
            "timeout": self.llm.timeout_seconds,
            "max_retries": self.llm.max_retries,
        }


# Global config instance (loaded lazily)
_config: Config | None = None


def _load_env_file() -> dict[str, str]:
    """Load .env file manually."""
    from pathlib import Path
    env_path = Path(".env")
    if not env_path.exists():
        return {}
    result = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        env_data = _load_env_file()
        # Build config with explicit values from .env
        _config = Config(
            llm=LLMConfig(
                provider=env_data.get("LLM_PROVIDER", "openai"),
                api_key=env_data.get("LLM_API_KEY", ""),
                model=env_data.get("LLM_MODEL", "gpt-4o-mini"),
                model_version=env_data.get("LLM_MODEL_VERSION", "2024-07-18"),
                temperature=float(env_data.get("LLM_TEMPERATURE", "0.1")),
                max_tokens=int(env_data.get("LLM_MAX_TOKENS", "4096")),
            ),
            github=GitHubConfig(
                token=env_data.get("GITHUB_TOKEN", ""),
                username=env_data.get("GITHUB_USERNAME", ""),
            ),
            embeddings=EmbeddingsConfig(),
            matching=MatchingConfig(),
            freshness=FreshnessConfig(),
            truth_guard=TruthGuardConfig(),
            ledger=LedgerConfig(),
            consistency=ConsistencyConfig(),
            autofill=AutofillConfig(),
            portals=PortalsConfig(),
            tracker=TrackerConfig(),
            evaluation=EvaluationConfig(),
            paths=PathsConfig(),
            logging=LoggingConfig(),
        )
    return _config


def reload_config() -> Config:
    """Force reload configuration from files and environment."""
    global _config
    _config = None
    return get_config()