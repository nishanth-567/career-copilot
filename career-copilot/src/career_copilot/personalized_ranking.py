"""Offline supervised ranking experiments over explicitly labeled job features."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from .ranking_evaluation import evaluate_ranking, load_relevance_labels

MINIMUM_JOB_GROUPS = 30
MINIMUM_GROUPS_PER_CLASS = 10
MINIMUM_TEST_GROUPS_PER_CLASS = 2
MINIMUM_RELEVANCE_LEVELS = 2
RELEVANT_THRESHOLD = 2
RIDGE_ALPHA = 1.0
FEATURE_NAMES = (
    "required_mean_evidence",
    "preferred_mean_evidence",
    "required_demonstrated_rate",
    "required_claimed_rate",
    "preferred_demonstrated_rate",
    "preferred_claimed_rate",
    "required_skill_count",
    "preferred_skill_count",
)
EVIDENCE_STRENGTH = {"missing": 0.0, "claimed": 0.4, "demonstrated": 1.0}


class InsufficientRankingData(ValueError):
    """Raised when labels cannot support an informative held-out experiment."""


@dataclass(frozen=True)
class RankingExample:
    job_id: str
    relevance: int
    features: dict[str, float]
    group_id: str


def load_ranking_examples(path: Path) -> list[RankingExample]:
    """Load preference labels and skill-evidence features; ignore ordering metadata."""
    relevance_labels = load_relevance_labels(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"Invalid labels YAML: {error}") from error
    if not isinstance(data, dict):
        raise TypeError("Labels file must contain a YAML mapping.")

    examples = []
    for job_id, relevance in relevance_labels.items():
        entry = data[job_id]
        required = _read_skill_levels(entry, job_id, "required_skills")
        preferred = _read_skill_levels(entry, job_id, "preferred_skills")
        if not required and not preferred:
            raise ValueError(f"Job {job_id} has no skill-evidence features.")
        group_id = _job_group_id(entry, required, preferred, job_id)
        examples.append(
            RankingExample(
                job_id=job_id,
                relevance=relevance,
                features=_features_for(required, preferred),
                group_id=group_id,
            )
        )
    return examples


def make_holdout_split(
    examples: list[RankingExample],
    seed: int = 42,
) -> tuple[list[RankingExample], list[RankingExample]]:
    """Build a reproducible group-stratified split without duplicate-job leakage."""
    reasons = _insufficiency_reasons(examples)
    if reasons:
        raise InsufficientRankingData(" ".join(reasons))

    from sklearn.model_selection import StratifiedGroupKFold  # type: ignore[import-untyped]  # noqa: PLC0415

    groups = [example.group_id for example in examples]
    binary_labels = [
        int(example.relevance >= RELEVANT_THRESHOLD) for example in examples
    ]
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    all_indices = np.arange(len(examples))
    candidates = []
    for train_indices, test_indices in splitter.split(
        all_indices, binary_labels, groups
    ):
        train = [examples[index] for index in train_indices]
        test = [examples[index] for index in test_indices]
        test_group_counts = _group_class_counts(test)
        train_group_counts = _group_class_counts(train)
        if all(
            test_group_counts[label] >= MINIMUM_TEST_GROUPS_PER_CLASS
            for label in (0, 1)
        ) and all(
            train_group_counts[label]
            >= MINIMUM_GROUPS_PER_CLASS - MINIMUM_TEST_GROUPS_PER_CLASS
            for label in (0, 1)
        ):
            target_test_counts = {
                label: _group_class_counts(examples)[label] / 5 for label in (0, 1)
            }
            balance_error = sum(
                abs(test_group_counts[label] - target_test_counts[label])
                for label in (0, 1)
            )
            candidates.append((balance_error, test_group_counts, train, test))

    if not candidates:
        raise InsufficientRankingData(
            "Could not make a held-out split with at least two distinct "
            "job groups from each relevance class in the test set. "
            "Add more varied labels."
        )
    _, _, train, test = min(candidates, key=lambda candidate: candidate[0])
    return train, test


def train_and_evaluate_ranker(
    examples: list[RankingExample],
    baseline_ranking: list[str],
    k: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    """Fit a scaled ridge model and compare rankings on held-out jobs."""
    if k < 1:
        raise ValueError("k must be at least 1.")
    if len(baseline_ranking) != len(set(baseline_ranking)):
        raise ValueError("Baseline ranking must not contain duplicate job IDs.")

    train, test = make_holdout_split(examples, seed)
    test_ids = {example.job_id for example in test}
    if not test_ids.issubset(baseline_ranking):
        missing = sorted(test_ids.difference(baseline_ranking))
        raise ValueError(
            f"Baseline ranking is missing held-out job IDs: {', '.join(missing)}"
        )

    from sklearn.linear_model import Ridge  # type: ignore[import-untyped]  # noqa: PLC0415
    from sklearn.pipeline import make_pipeline  # type: ignore[import-untyped]  # noqa: PLC0415
    from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]  # noqa: PLC0415

    def matrix(rows: list[RankingExample]) -> np.ndarray:
        return np.asarray(
            [[row.features[name] for name in FEATURE_NAMES] for row in rows],
            dtype=float,
        )

    model = make_pipeline(StandardScaler(), Ridge(alpha=RIDGE_ALPHA))
    model.fit(matrix(train), np.asarray([row.relevance for row in train], dtype=float))
    test_predictions = model.predict(matrix(test))
    learned_order = [
        row.job_id
        for row, _ in sorted(
            zip(test, test_predictions, strict=True),
            key=lambda item: (-float(item[1]), item[0].job_id),
        )
    ]
    heldout_labels = {row.job_id: row.relevance for row in test}
    baseline_metrics = evaluate_ranking(baseline_ranking, heldout_labels, k=k)
    learned_metrics = evaluate_ranking(learned_order, heldout_labels, k=k)

    scaler = model.named_steps["standardscaler"]
    regression = model.named_steps["ridge"]
    contributions = (matrix(test) - scaler.mean_) / scaler.scale_ * regression.coef_
    explanations = []
    for row, prediction, row_contributions in zip(
        test, test_predictions, contributions, strict=True
    ):
        impacts = [
            (name, float(contribution))
            for name, contribution in zip(FEATURE_NAMES, row_contributions, strict=True)
        ]
        impacts.sort(key=lambda impact: (-abs(impact[1]), impact[0]))
        feature_impacts = [
            {"feature": name, "contribution": contribution}
            for name, contribution in impacts
        ]
        explanations.append(
            {
                "job_id": row.job_id,
                "predicted_relevance": float(prediction),
                "feature_contributions": feature_impacts,
            }
        )

    return {
        "evaluation_only": True,
        "eligibility_used": False,
        "application_action": False,
        "split": {
            "strategy": "stratified 80/20 job-content groups",
            "seed": seed,
            "train_job_ids": sorted(row.job_id for row in train),
            "test_job_ids": sorted(test_ids),
        },
        "k": k,
        "baseline_metrics": baseline_metrics,
        "learned_metrics": learned_metrics,
        "test_predictions": explanations,
        "model": {
            "type": "standardized ridge regression",
            "alpha": RIDGE_ALPHA,
            "feature_names": list(FEATURE_NAMES),
            "scaler_mean": [float(value) for value in scaler.mean_],
            "scaler_scale": [float(value) for value in scaler.scale_],
            "intercept": float(regression.intercept_),
            "coefficients": [float(value) for value in regression.coef_],
        },
    }


def _read_skill_levels(
    entry: dict[str, Any], job_id: str, field: str
) -> dict[str, str]:
    levels = entry.get(field)
    if not isinstance(levels, dict):
        raise TypeError(
            f"{field} for {job_id} must be a mapping of skill names to evidence levels."
        )
    for skill, level in levels.items():
        if not isinstance(skill, str) or not skill:
            raise ValueError(
                f"Skill names in {field} for {job_id} must be non-empty strings."
            )
        if not isinstance(level, str) or level not in EVIDENCE_STRENGTH:
            raise ValueError(
                f"Evidence level for {skill} in {job_id} must be "
                "demonstrated, claimed, or missing."
            )
    return levels


def _features_for(
    required: dict[str, str], preferred: dict[str, str]
) -> dict[str, float]:
    def rate(levels: dict[str, str], level: str) -> float:
        return (
            sum(value == level for value in levels.values()) / len(levels)
            if levels
            else 0.0
        )

    def mean_strength(levels: dict[str, str]) -> float:
        return (
            sum(EVIDENCE_STRENGTH[value] for value in levels.values()) / len(levels)
            if levels
            else 0.0
        )

    return {
        "required_mean_evidence": mean_strength(required),
        "preferred_mean_evidence": mean_strength(preferred),
        "required_demonstrated_rate": rate(required, "demonstrated"),
        "required_claimed_rate": rate(required, "claimed"),
        "preferred_demonstrated_rate": rate(preferred, "demonstrated"),
        "preferred_claimed_rate": rate(preferred, "claimed"),
        "required_skill_count": float(len(required)),
        "preferred_skill_count": float(len(preferred)),
    }


def _job_group_id(
    entry: dict[str, Any],
    required: dict[str, str],
    preferred: dict[str, str],
    job_id: str,
) -> str:
    company = entry.get("company")
    title = entry.get("job_title")
    if not isinstance(company, str) or not company.strip():
        raise ValueError(
            f"Company is required to identify duplicate postings for {job_id}."
        )
    if not isinstance(title, str) or not title.strip():
        raise ValueError(
            f"Job title is required to identify duplicate postings for {job_id}."
        )

    def normalize_title(text: str) -> str:
        text = re.sub(
            r"\b(?:spring|summer|fall|winter)\s+20\d{2}\b", " ", text.casefold()
        )
        text = re.sub(r"\b20\d{2}\b", " ", text)
        return " ".join(re.findall(r"[a-z0-9]+", text))

    identity = {
        "company": normalize_title(company),
        "title": normalize_title(title),
        "required_skills": sorted(normalize_title(skill) for skill in required),
        "preferred_skills": sorted(normalize_title(skill) for skill in preferred),
    }
    return hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _group_class_counts(examples: list[RankingExample]) -> Counter[int]:
    class_by_group: dict[str, int] = {}
    for example in examples:
        label = int(example.relevance >= RELEVANT_THRESHOLD)
        prior_label = class_by_group.setdefault(example.group_id, label)
        if prior_label != label:
            raise ValueError(
                "Duplicate job postings have conflicting relevance classes."
            )
    return Counter(class_by_group.values())


def _insufficiency_reasons(examples: list[RankingExample]) -> list[str]:
    groups: dict[str, set[int]] = defaultdict(set)
    relevance_counts = Counter(example.relevance for example in examples)
    for example in examples:
        groups[example.group_id].add(example.relevance)
    if any(len(values) > 1 for values in groups.values()):
        raise ValueError("Duplicate job postings have conflicting relevance labels.")

    group_count = len(groups)
    reasons = []
    if group_count < MINIMUM_JOB_GROUPS:
        reasons.append(
            f"Need at least {MINIMUM_JOB_GROUPS} distinct job groups; "
            f"found {group_count}."
        )
    if len(relevance_counts) < MINIMUM_RELEVANCE_LEVELS:
        label_summary = (
            ", ".join(
                f"{count} labeled {relevance}"
                for relevance, count in sorted(relevance_counts.items())
            )
            or "no relevance labels"
        )
        reasons.append(
            f"Relevance has no variation ({label_summary}); "
            "add multiple relevance values."
        )

    class_counts = _group_class_counts(examples)
    for label, description in ((0, "not relevant (0-1)"), (1, "relevant (2-3)")):
        if class_counts[label] < MINIMUM_GROUPS_PER_CLASS:
            reasons.append(
                f"Need at least {MINIMUM_GROUPS_PER_CLASS} distinct groups labeled "
                f"{description}; "
                f"found {class_counts[label]}."
            )
    if not class_counts[0] or not class_counts[1]:
        reasons.append(
            "Both relevance classes are required for informative Precision@k."
        )
    return reasons
