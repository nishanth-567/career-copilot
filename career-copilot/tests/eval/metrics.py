"""
Evaluation metrics computation for Career Copilot.

Produces the numbers that go into the README.
"""

from typing import Any
from collections import Counter
import numpy as np
from sklearn.metrics import precision_recall_fscore_support


def compute_requirement_extraction_pr(
    predicted: list[list[str]],
    gold: list[list[str]],
) -> dict[str, float]:
    """
    Compute precision/recall for requirement extraction.

    Args:
        predicted: List of predicted required skills per job
        gold: List of gold required skills per job

    Returns:
        Dict with precision, recall, f1
    """
    all_pred = set()
    all_gold = set()
    for p, g in zip(predicted, gold):
        all_pred.update(p)
        all_gold.update(g)

    # Per-job metrics
    precisions = []
    recalls = []
    for p, g in zip(predicted, gold):
        p_set = set(p)
        g_set = set(g)
        if len(p_set) == 0:
            precisions.append(1.0 if len(g_set) == 0 else 0.0)
        else:
            precisions.append(len(p_set & g_set) / len(p_set))
        if len(g_set) == 0:
            recalls.append(1.0)
        else:
            recalls.append(len(p_set & g_set) / len(g_set))

    return {
        "macro_precision": float(np.mean(precisions)) if precisions else 0.0,
        "macro_recall": float(np.mean(recalls)) if recalls else 0.0,
        "macro_f1": float(np.mean([
            2 * p * r / (p + r) if (p + r) > 0 else 0.0
            for p, r in zip(precisions, recalls)
        ])) if precisions else 0.0,
    }


def compute_eligibility_accuracy(
    predicted: list[str],
    gold: list[str],
) -> dict[str, Any]:
    """Compute eligibility classification accuracy."""
    correct = sum(1 for p, g in zip(predicted, gold) if p == g)
    total = len(predicted)

    # Per-class
    classes = ["eligible", "ineligible", "unclear"]
    per_class = {}
    for cls in classes:
        cls_gold = [i for i, g in enumerate(gold) if g == cls]
        if cls_gold:
            cls_correct = sum(1 for i in cls_gold if predicted[i] == cls)
            per_class[cls] = {
                "accuracy": cls_correct / len(cls_gold),
                "support": len(cls_gold),
            }

    return {
        "overall_accuracy": correct / total if total > 0 else 0.0,
        "per_class": per_class,
        "total": total,
    }


def compute_evidence_level_accuracy(
    predicted: list[list[str]],
    gold: list[list[str]],
    skill_names: list[list[str]],
) -> dict[str, float]:
    """
    Compute evidence level accuracy (demonstrated/claimed/missing).

    Args:
        predicted: List of predicted levels per skill per job
        gold: List of gold levels per skill per job
        skill_names: List of skill names per job (for alignment)

    Returns:
        Accuracy metrics
    """
    # Flatten
    flat_pred = []
    flat_gold = []
    for p_job, g_job, s_job in zip(predicted, gold, skill_names):
        for skill, p_level, g_level in zip(s_job, p_job, g_job):
            flat_pred.append(p_level)
            flat_gold.append(g_level)

    precision, recall, f1, _ = precision_recall_fscore_support(
        flat_gold, flat_pred, average="macro", zero_division=0
    )

    # Per-level
    levels = ["demonstrated", "claimed", "missing"]
    per_level = {}
    for level in levels:
        level_gold = [i for i, g in enumerate(flat_gold) if g == level]
        if level_gold:
            level_correct = sum(1 for i in level_gold if flat_pred[i] == level)
            per_level[level] = {
                "accuracy": level_correct / len(level_gold),
                "support": len(level_gold),
            }

    return {
        "macro_precision": float(precision),
        "macro_recall": float(recall),
        "macro_f1": float(f1),
        "per_level": per_level,
    }


def compute_match_ranking_quality(
    system_rankings: list[list[str]],
    gold_rankings: list[list[str]],
    k: int = 10,
) -> dict[str, float]:
    """
    Compute overlap of system top-k with gold top-k.

    Args:
        system_rankings: List of job IDs ranked by system (per user)
        gold_rankings: List of job IDs ranked by user (per user)
        k: Top-k to consider

    Returns:
        Overlap metrics
    """
    overlaps = []
    for sys_rank, gold_rank in zip(system_rankings, gold_rankings):
        sys_topk = set(sys_rank[:k])
        gold_topk = set(gold_rank[:k])
        overlap = len(sys_topk & gold_topk) / len(gold_topk) if gold_topk else 0.0
        overlaps.append(overlap)

    return {
        f"top_{k}_overlap_mean": float(np.mean(overlaps)) if overlaps else 0.0,
        f"top_{k}_overlap_std": float(np.std(overlaps)) if overlaps else 0.0,
        "per_user": overlaps,
    }


def compute_truth_guard_catch_rate(
    mutation_results: dict[str, dict[str, int]],
) -> dict[str, float]:
    """Compute catch rate per mutation type."""
    return {
        mut_type: data["catch_rate"]
        for mut_type, data in mutation_results.items()
    }


def compute_truth_guard_false_block_rate(
    false_block_result: dict[str, float],
) -> float:
    """Get false-block rate."""
    return false_block_result.get("false_block_rate", 0.0)


def compute_ledger_completeness(
    total_items_sent: int,
    items_with_ledger_entry: int,
) -> float:
    """Compute share of outgoing items with ledger entry."""
    if total_items_sent == 0:
        return 1.0
    return items_with_ledger_entry / total_items_sent


def compute_consistency_detection(
    seeded_contradictions: int,
    detected_contradictions: int,
) -> float:
    """Compute contradiction detection rate."""
    if seeded_contradictions == 0:
        return 1.0
    return detected_contradictions / seeded_contradictions


def compute_drift_detection(
    altered_fixtures: int,
    flagged_fixtures: int,
) -> float:
    """Compute drift detection rate."""
    if altered_fixtures == 0:
        return 1.0
    return flagged_fixtures / altered_fixtures


def compute_autofill_accuracy(
    fields_filled_correct: int,
    total_fields: int,
    runs_completed_unassisted: int,
    total_runs: int,
) -> dict[str, float]:
    """Compute autofill field accuracy and unassisted completion rate."""
    return {
        "field_accuracy": fields_filled_correct / total_fields if total_fields > 0 else 0.0,
        "unassisted_completion_rate": runs_completed_unassisted / total_runs if total_runs > 0 else 0.0,
    }


def compute_defense_pack_usefulness(
    honest_ratings: list[bool],
) -> float:
    """Compute share of defense answers rated 'could say honestly'."""
    if not honest_ratings:
        return 0.0
    return sum(honest_ratings) / len(honest_ratings)