import pytest

from career_copilot.ranking_evaluation import (
    evaluate_ranking,
    load_relevance_labels,
    split_relevance_labels,
)


def test_load_relevance_labels_ignores_existing_label_fields(tmp_path):
    labels_path = tmp_path / "labels.yaml"
    labels_path.write_text(
        "_ranking: [job_a]\n"
        "job_a:\n"
        "  eligibility: eligible\n"
        "  relevance: 3\n"
        "job_ineligible:\n"
        "  eligibility: ineligible\n"
        "  relevance: 2\n"
        "job_b:\n"
        "  required_skills:\n"
        "    Python: demonstrated\n",
        encoding="utf-8",
    )

    assert load_relevance_labels(labels_path) == {"job_a": 3}


@pytest.mark.parametrize("value", [True, "2", -1, 4])
def test_load_relevance_labels_rejects_invalid_values(tmp_path, value):
    labels_path = tmp_path / "labels.yaml"
    labels_path.write_text(f"job_a:\n  relevance: {value!r}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Relevance"):
        load_relevance_labels(labels_path)


def test_split_is_reproducible_disjoint_and_preserves_every_label():
    labels = {f"job_{index}": index % 4 for index in range(10)}

    train, test = split_relevance_labels(labels, test_fraction=0.2, seed=7)
    train_again, test_again = split_relevance_labels(labels, test_fraction=0.2, seed=7)

    assert (train, test) == (train_again, test_again)
    assert set(train).isdisjoint(test)
    assert set(train) | set(test) == set(labels)
    assert len(test) == 2


def test_split_rejects_too_few_labels():
    with pytest.raises(ValueError, match="At least two"):
        split_relevance_labels({"job_a": 3})


def test_evaluate_ranking_computes_graded_ndcg_and_threshold_precision():
    metrics = evaluate_ranking(
        ["unlabeled_job", "job_c", "job_a", "job_b"],
        {"job_a": 3, "job_b": 2, "job_c": 1, "job_d": 0},
        k=2,
    )

    assert metrics["precision@2"] == 0.5
    assert 0 < metrics["ndcg@2"] < 1
    assert metrics["labeled_candidates"] == 4


def test_evaluate_ranking_rejects_duplicates_and_invalid_cutoffs():
    labels = {"job_a": 3, "job_b": 0}
    with pytest.raises(ValueError, match="duplicates"):
        evaluate_ranking(["job_a", "job_a"], labels)
    with pytest.raises(ValueError, match="k must"):
        evaluate_ranking(["job_a"], labels, k=0)
    with pytest.raises(ValueError, match="must all be strings"):
        evaluate_ranking([1], labels)  # type: ignore[list-item]
