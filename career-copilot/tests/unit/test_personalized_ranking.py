import copy
import json
import tempfile
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from career_copilot.cli import app
from career_copilot.personalized_ranking import (
    MINIMUM_TEST_GROUPS_PER_CLASS,
    InsufficientRankingData,
    load_ranking_examples,
    make_holdout_split,
    train_and_evaluate_ranker,
)

SYNTHETIC_JOB_COUNT = 50
SYNTHETIC_TEST_JOB_COUNT = MINIMUM_TEST_GROUPS_PER_CLASS * 5
SYNTHETIC_RELEVANCE_MAX = 3
TOP_K = 5


def _synthetic_labels(count=SYNTHETIC_JOB_COUNT):
    """Create synthetic mechanics-only labels, never product evaluation data."""
    records = {}
    for index in range(count):
        relevance = index % 4
        evidence = ("missing", "claimed", "demonstrated", "demonstrated")[relevance]
        records[f"synthetic_job_{index}"] = {
            "job_title": f"Software Engineer Intern {index}",
            "company": f"Synthetic Company {index}",
            "required_skills": {"Python": evidence, "SQL": evidence},
            "preferred_skills": {
                "Docker": "demonstrated"
                if relevance == SYNTHETIC_RELEVANCE_MAX
                else "missing"
            },
            "eligibility": "eligible",
            "relevance": relevance,
        }
    return records


def _write_labels(path, records):
    path.write_text(yaml.safe_dump(records, sort_keys=False), encoding="utf-8")


def test_current_four_identical_relevance_labels_are_insufficient():
    records = _synthetic_labels(4)
    for record in records.values():
        record["relevance"] = 3
    with pytest.raises(InsufficientRankingData) as error:
        make_holdout_split(
            load_ranking_examples_from_mapping(records),
            seed=42,
        )

    assert "found 4" in str(error.value)
    assert "no variation" in str(error.value)


def test_class_imbalance_is_reported_as_insufficient():
    records = _synthetic_labels()
    for index in range(2, 50):
        records[f"synthetic_job_{index}"]["relevance"] = 3

    with pytest.raises(InsufficientRankingData, match="not relevant \\(0-1\\)"):
        make_holdout_split(load_ranking_examples_from_mapping(records), seed=42)


def test_split_is_deterministic_and_keeps_duplicate_postings_together(tmp_path):
    records = _synthetic_labels()
    duplicate = copy.deepcopy(records["synthetic_job_0"])
    duplicate["job_title"] = "Software Engineer Intern 0 Summer 2028"
    records["synthetic_job_50"] = duplicate
    records["_ranking"] = ["synthetic_job_0", "synthetic_job_1"]
    labels_path = tmp_path / "labels.yaml"
    _write_labels(labels_path, records)

    examples = load_ranking_examples(labels_path)
    train, test = make_holdout_split(examples, seed=7)
    train_again, test_again = make_holdout_split(examples, seed=7)
    assert [row.job_id for row in train] == [row.job_id for row in train_again]
    assert [row.job_id for row in test] == [row.job_id for row in test_again]
    assert {row.group_id for row in train}.isdisjoint({row.group_id for row in test})
    assert ("synthetic_job_0" in {row.job_id for row in train}) == (
        "synthetic_job_50" in {row.job_id for row in train}
    )

    records["_ranking"] = list(reversed(records["_ranking"]))
    _write_labels(labels_path, records)
    examples_after_order_change = load_ranking_examples(labels_path)
    split_after_order_change = make_holdout_split(examples_after_order_change, seed=7)
    assert [row.job_id for row in split_after_order_change[0]] == [
        row.job_id for row in train
    ]
    assert [row.job_id for row in split_after_order_change[1]] == [
        row.job_id for row in test
    ]


def test_synthetic_training_reports_metrics_and_feature_explanations():
    examples = load_ranking_examples_from_mapping(_synthetic_labels())
    baseline_order = sorted(
        examples,
        key=lambda row: (-row.features["required_mean_evidence"], row.job_id),
    )

    report = train_and_evaluate_ranker(
        examples,
        [row.job_id for row in baseline_order],
        k=TOP_K,
        seed=42,
    )

    assert set(report["split"]["train_job_ids"]).isdisjoint(
        report["split"]["test_job_ids"]
    )
    assert len(report["split"]["test_job_ids"]) >= SYNTHETIC_TEST_JOB_COUNT
    for metric_set in (report["baseline_metrics"], report["learned_metrics"]):
        assert 0.0 <= metric_set[f"ndcg@{TOP_K}"] <= 1.0
        assert 0.0 <= metric_set[f"precision@{TOP_K}"] <= 1.0
        assert metric_set["labeled_candidates"] >= SYNTHETIC_TEST_JOB_COUNT
    assert report["test_predictions"]
    assert report["test_predictions"][0]["feature_contributions"]
    assert report["eligibility_used"] is False
    assert report["application_action"] is False
    assert report["evaluation_only"] is True


def test_cli_saves_synthetic_holdout_report_without_touching_production_ranking(
    tmp_path,
):
    examples = load_ranking_examples_from_mapping(_synthetic_labels())
    labels_path = tmp_path / "synthetic-labels.yaml"
    baseline_path = tmp_path / "synthetic-baseline.json"
    output_path = tmp_path / "synthetic-report.json"
    _write_labels(labels_path, _synthetic_labels())
    baseline_path.write_text(
        json.dumps([example.job_id for example in examples]),
        encoding="utf-8",
    )

    result = CliRunner().invoke(
        app,
        [
            "ranking-train",
            "--labels",
            str(labels_path),
            "--baseline-ranking",
            str(baseline_path),
            "--output",
            str(output_path),
            "--seed",
            "42",
        ],
    )

    assert result.exit_code == 0, result.output
    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert report["evaluation_only"] is True
    assert report["baseline_metrics"]["labeled_candidates"] == SYNTHETIC_TEST_JOB_COUNT
    assert report["learned_metrics"]["labeled_candidates"] == SYNTHETIC_TEST_JOB_COUNT


def test_ineligible_job_is_excluded_and_baseline_must_cover_test_candidates(tmp_path):
    records = _synthetic_labels()
    records["synthetic_ineligible"] = {
        **copy.deepcopy(records["synthetic_job_0"]),
        "company": "Synthetic Company Ineligible",
        "eligibility": "ineligible",
        "relevance": 3,
    }
    labels_path = tmp_path / "labels.yaml"
    _write_labels(labels_path, records)
    examples = load_ranking_examples(labels_path)

    assert len(examples) == SYNTHETIC_JOB_COUNT
    assert "synthetic_ineligible" not in {row.job_id for row in examples}
    with pytest.raises(ValueError, match="missing held-out job IDs"):
        train_and_evaluate_ranker(examples, ["synthetic_job_0"], seed=42)


def load_ranking_examples_from_mapping(records):
    """Use a temporary YAML file to exercise the production label loader."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "synthetic-labels.yaml"
        _write_labels(path, records)
        return load_ranking_examples(path)
