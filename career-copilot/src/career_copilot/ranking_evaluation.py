"""Relevance-label loading and holdout ranking metrics."""

import math
import random
from collections.abc import Mapping
from pathlib import Path

import yaml

MIN_RELEVANCE = 0
MAX_RELEVANCE = 3


def load_relevance_labels(path: Path) -> dict[str, int]:
    """Load optional 0-3 job relevance labels from the existing labels YAML."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"Invalid labels YAML: {error}") from error
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Labels file must contain a YAML mapping.")

    labels: dict[str, int] = {}
    for job_id, entry in data.items():
        if not isinstance(job_id, str):
            raise ValueError("Every label key must be a string.")
        if job_id.startswith("_"):
            continue
        if not isinstance(entry, dict):
            raise ValueError(f"Labels for {job_id} must be a mapping.")
        if "relevance" not in entry:
            continue
        if entry.get("eligibility") == "ineligible":
            continue

        relevance = entry["relevance"]
        if isinstance(relevance, bool) or not isinstance(relevance, int):
            raise ValueError(f"Relevance for {job_id} must be an integer from 0 to 3.")
        if not MIN_RELEVANCE <= relevance <= MAX_RELEVANCE:
            raise ValueError(f"Relevance for {job_id} must be between 0 and 3.")
        labels[job_id] = relevance
    return labels


def split_relevance_labels(
    labels: Mapping[str, int],
    test_fraction: float = 0.2,
    seed: int = 42,
) -> tuple[dict[str, int], dict[str, int]]:
    """Create a stable job-level train/test split before any ranker is fitted."""
    _validate_relevance_labels(labels)
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1.")
    if len(labels) < 2:
        raise ValueError("At least two relevance-labeled jobs are needed for a split.")

    job_ids = sorted(labels)
    random.Random(seed).shuffle(job_ids)
    test_count = min(len(job_ids) - 1, max(1, math.ceil(len(job_ids) * test_fraction)))
    test_ids = set(job_ids[:test_count])
    train = {job_id: labels[job_id] for job_id in sorted(labels) if job_id not in test_ids}
    test = {job_id: labels[job_id] for job_id in sorted(test_ids)}
    return train, test


def evaluate_ranking(
    ranked_job_ids: list[str],
    relevance_by_job: Mapping[str, int],
    k: int = 10,
    relevant_threshold: int = 2,
) -> dict[str, float | int]:
    """Compute NDCG@k and Precision@k over labeled candidate jobs."""
    _validate_relevance_labels(relevance_by_job)
    if k < 1:
        raise ValueError("k must be at least 1.")
    if not MIN_RELEVANCE <= relevant_threshold <= MAX_RELEVANCE:
        raise ValueError("relevant_threshold must be between 0 and 3.")
    if not all(isinstance(job_id, str) for job_id in ranked_job_ids):
        raise ValueError("Ranked job IDs must all be strings.")
    if len(ranked_job_ids) != len(set(ranked_job_ids)):
        raise ValueError("Ranked job IDs must not contain duplicates.")

    # Unlabeled candidates are unknown, not negative examples.
    ranked_labeled = [job_id for job_id in ranked_job_ids if job_id in relevance_by_job]
    top_k = ranked_labeled[:k]
    precision_denominator = min(k, len(relevance_by_job))
    precision = (
        sum(relevance_by_job[job_id] >= relevant_threshold for job_id in top_k)
        / precision_denominator
        if precision_denominator
        else 0.0
    )

    def gain(relevance: int) -> float:
        return (2**relevance) - 1

    dcg = sum(
        gain(relevance_by_job[job_id]) / math.log2(rank + 2)
        for rank, job_id in enumerate(top_k)
    )
    ideal_relevance = sorted(relevance_by_job.values(), reverse=True)[:k]
    ideal_dcg = sum(
        gain(relevance) / math.log2(rank + 2)
        for rank, relevance in enumerate(ideal_relevance)
    )
    ndcg = dcg / ideal_dcg if ideal_dcg else 0.0

    return {
        f"ndcg@{k}": ndcg,
        f"precision@{k}": precision,
        "labeled_candidates": len(relevance_by_job),
    }


def _validate_relevance_labels(labels: Mapping[str, int]) -> None:
    for job_id, relevance in labels.items():
        if not isinstance(job_id, str) or not job_id:
            raise ValueError("Relevance label job IDs must be non-empty strings.")
        if isinstance(relevance, bool) or not isinstance(relevance, int):
            raise ValueError(f"Relevance for {job_id} must be an integer from 0 to 3.")
        if not MIN_RELEVANCE <= relevance <= MAX_RELEVANCE:
            raise ValueError(f"Relevance for {job_id} must be between 0 and 3.")
