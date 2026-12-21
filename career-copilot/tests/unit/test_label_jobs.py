from types import SimpleNamespace

import yaml

from scripts import label_jobs

SAVED_RELEVANCE = 2


def test_existing_relevance_label_gets_missing_skill_evidence_without_overwrite(
    tmp_path,
    monkeypatch,
):
    jobs_dir = tmp_path / "data" / "jobs"
    jobs_dir.mkdir(parents=True)
    labels_path = tmp_path / "data" / "labels.yaml"
    labels_path.write_text(
        yaml.safe_dump(
            {
                "job_saved": {
                    "relevance": SAVED_RELEVANCE,
                    "required_skills": {"Python": "demonstrated"},
                }
            }
        ),
        encoding="utf-8",
    )
    (jobs_dir / "job_saved.txt").write_text(
        "Synthetic job description", encoding="utf-8"
    )
    job = SimpleNamespace(
        id="job_saved",
        title="Synthetic Engineer Intern",
        company="Synthetic Company",
        type=SimpleNamespace(value="internship"),
        required_skills=["Python", "SQL"],
        preferred_skills=["Docker"],
        eligibility_rules={},
        raw_text="Synthetic job description",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(label_jobs, "parse_job_file", lambda _path: job)

    def no_profile():
        raise RuntimeError("No test profile")

    monkeypatch.setattr(label_jobs, "load_profile", no_profile)
    answers = iter(["claimed", "missing", "eligible", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    label_jobs.main()

    saved = yaml.safe_load(labels_path.read_text(encoding="utf-8"))["job_saved"]
    assert saved["required_skills"] == {"Python": "demonstrated", "SQL": "claimed"}
    assert saved["preferred_skills"] == {"Docker": "missing"}
    assert saved["relevance"] == SAVED_RELEVANCE
    assert saved["eligibility"] == "eligible"
